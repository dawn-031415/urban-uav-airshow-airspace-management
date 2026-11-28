"""合规引擎 REST 接口。

端点（均需 Bearer Token）：
  GET  /api/rules/                 规则目录 / 阈值 / 材料 / 空域分级
  POST /api/precheck/              对任意载荷运行参考规则预审（纯读）
  GET  /api/dashboard/             工作台 KPI
  GET  /api/analytics/             趋势 / 风险分布 / 空域利用率 / 热力图
  GET  /api/command-center/        指挥中心大屏聚合数据
  GET/PUT /api/settings/           运行时规则配置（写限审核员）
  GET/POST /api/notifications/     站内通知 + 已读动作
  GET/POST/DELETE /api/materials/  申报材料（SHA-256 校验）
  GET/POST /api/terrain-samples/   地形样本 + GET .../estimate/
"""
from __future__ import annotations

from django.db.models import Q
from django.http import FileResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from airshow.permissions import IsReviewer
from applications.models import FlightApplication
from audit.services import log_action

from . import services
from .models import MaterialFile, Notification, RuntimeSetting, TerrainSample
from .rules import DEFAULT_CONFIG
from .serializers import (MaterialFileSerializer, NotificationSerializer,
                          RuntimeSettingSerializer, TerrainEstimateSerializer,
                          TerrainSampleSerializer, rules_metadata)


class RulesMetadataView(APIView):
    """规则目录：把参考源码中的常量暴露给前端，避免前后端各写一份阈值。"""

    def get(self, request):
        return Response(rules_metadata())


class PrecheckView(APIView):
    """参考 rules.js precheck() 的 HTTP 入口：纯读、不落库、不改状态。"""

    def post(self, request):
        data = request.data
        body = data.get("payload") if isinstance(data, dict) and "payload" in data else data
        if not isinstance(body, dict):
            raise ValidationError({"detail": "申请载荷必须是 JSON 对象"})
        try:
            result = services.precheck_payload(body, user=request.user)
        except (ValueError, KeyError, TypeError) as exc:
            raise ValidationError({"detail": str(exc)})
        return Response(result)

    def get(self, request):
        return Response({
            "detail": "请 POST 申请载荷到本端点，或 GET /api/rules/ 查看规则目录",
            "config": DEFAULT_CONFIG,
        })


class DashboardView(APIView):
    def get(self, request):
        return Response(services.dashboard_stats(request.user))


class AnalyticsView(APIView):
    def get(self, request):
        return Response(services.analytics())


class CommandCenterView(APIView):
    """指挥中心大屏聚合：KPI + 分析 + 实时飞行标记 + 待审任务。"""

    def get(self, request):
        stats = services.dashboard_stats(request.user)
        upcoming = stats["upcoming"]
        return Response({
            "generatedAt": stats["generatedAt"],
            "kpis": stats["kpis"],
            "riskDistribution": stats["riskDistribution"],
            "analytics": services.analytics(),
            "markers": services.flight_markers(),
            "flights": upcoming,
            "tasks": [
                {"id": a.pk, "title": a.title,
                 "applicationNo": a.application_no,
                 "riskLevel": a.risk_level, "riskScore": a.risk_score,
                 "startTime": a.start_time.isoformat()}
                for a in FlightApplication.objects.filter(
                            status=FlightApplication.Status.SUBMITTED
                        ).order_by("submitted_at")[:12]
            ],
        })


class RuntimeSettingViewSet(viewsets.ViewSet):
    """settings 表：runtime 覆盖 DEFAULT_CONFIG；写操作限审核人员。"""

    basename = "setting"

    def _check_write(self, request):
        if not (getattr(request.user, "is_reviewer", False)
                or getattr(request.user, "is_admin", False)):
            raise PermissionDenied("仅审核人员 / 管理员可修改规则配置")

    def list(self, request):
        return Response([
            {"key": "runtime", "value_json": services.runtime_config()},
            {"key": "uavThresholds", "value_json": RuntimeSetting.thresholds()},
        ])

    def retrieve(self, request, pk=None):
        key = pk or "runtime"
        row = RuntimeSetting.objects.filter(key=key).first()
        if row is None:
            value = (DEFAULT_CONFIG if key == "runtime" else {})
        else:
            value = row.value_json
        return Response({"key": key, "value_json": value})

    def update(self, request, pk=None):
        self._check_write(request)
        key = pk or "runtime"
        if key != "runtime":
            raise ValidationError({"key": "仅允许修改 runtime 配置"})
        incoming = request.data.get("value_json", request.data)
        if not isinstance(incoming, dict):
            raise ValidationError({"value_json": "必须是 JSON 对象"})
        unknown = set(incoming) - set(DEFAULT_CONFIG)
        if unknown:
            raise ValidationError({"value_json": f"未知配置项：{', '.join(sorted(unknown))}"})
        row, _ = RuntimeSetting.objects.get_or_create(key=key)
        row.value_json = {**row.value_json, **incoming}
        row.updated_by = request.user
        row.save(update_fields=["value_json", "updated_by", "updated_at"])
        log_action(action="compliance.settings.update", actor=request.user,
                   request=request, detail={"key": key, "changed": list(incoming)})
        return Response(RuntimeSettingSerializer(row).data)

    def partial_update(self, request, pk=None):
        return self.update(request, pk)


class NotificationViewSet(viewsets.ModelViewSet):
    serializer_class = NotificationSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        return Notification.objects.filter(
            Q(user=self.request.user) | Q(user__isnull=True)
        ).order_by("-created_at")

    def perform_create(self, serializer):
        if not getattr(self.request.user, "is_reviewer", False):
            raise PermissionDenied("仅审核人员可发布通知")
        serializer.save()

    @action(detail=True, methods=["post"], url_path="read")
    def mark_read(self, request, pk=None):
        obj = self.get_object()
        if obj.read_at is None:
            from django.utils import timezone
            obj.read_at = timezone.now()
            obj.save(update_fields=["read_at"])
        return Response(self.get_serializer(obj).data)

    @action(detail=False, methods=["post"], url_path="read-all")
    def mark_all_read(self, request):
        from django.utils import timezone
        qs = self.get_queryset().filter(read_at__isnull=True)
        count = qs.update(read_at=timezone.now())
        return Response({"updated": count})


class MaterialFileViewSet(viewsets.ModelViewSet):
    serializer_class = MaterialFileSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        qs = MaterialFile.objects.all()
        if not getattr(self.request.user, "is_reviewer", False):
            qs = qs.filter(user=self.request.user)
        return qs.order_by("-created_at")

    def create(self, request, *args, **kwargs):
        uploaded = request.FILES.get("file")
        if uploaded is None:
            raise ValidationError({"file": "缺少上传文件"})
        limit_mb = services.runtime_config().get("materialLimitMb", 20)
        if uploaded.size > limit_mb * 1024 * 1024:
            raise ValidationError({"file": f"文件超过 {limit_mb}MB 限制"})
        type_error = services.validate_upload(uploaded)
        if type_error:
            raise ValidationError({"file": type_error})
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
        log_action(action="compliance.material.upload", actor=request.user,
                   request=request, detail={"code": obj.code, "sha256": obj.sha256})
        return Response(self.get_serializer(obj).data,
                        status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path="download")
    def download(self, request, pk=None):
        """经 API 流式返回附件内容，避免暴露对象存储直链（B2-02）。

        权限复用 get_queryset：未登录 401，非本人且非审核员 404。
        """
        obj = self.get_object()  # 走 get_queryset 过滤，越权返回 404
        try:
            handle = obj.file.open("rb")
        except (OSError, ValueError):
            raise ValidationError({"file": "文件在存储后端不可读"})
        resp = FileResponse(
            handle,
            content_type=obj.mime_type or "application/octet-stream",
            as_attachment=True,
            filename=obj.original_name,
        )
        resp["X-File-Sha256"] = obj.sha256
        return resp


class TerrainSampleViewSet(viewsets.ModelViewSet):
    serializer_class = TerrainSampleSerializer

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsAuthenticated(), IsReviewer()]
        return [IsAuthenticated()]

    def get_queryset(self):
        return TerrainSample.objects.all().order_by("id")

    @action(detail=False, methods=["get", "post"], url_path="estimate")
    def estimate(self, request):
        payload = request.query_params if request.method == "GET" else request.data
        serializer = TerrainEstimateSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        result = services.estimate_terrain(serializer.validated_data["lng"],
                                           serializer.validated_data["lat"])
        return Response(result)
