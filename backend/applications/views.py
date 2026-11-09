"""飞行申请 REST 接口：CRUD、冲突预检、提交与审核台。

写操作统一走 transition() 状态机；提交与批复包事务并加 PostgreSQL
advisory lock，避免并发重复提交 / 重复审核 / 受理编号撞号。
"""
from __future__ import annotations

from dataclasses import asdict

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import connection, transaction
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import (APIException, PermissionDenied,
                                       ValidationError)
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from airshow.permissions import IsReviewer
from audit.services import log_action
from .models import Attachment, FlightApplication
from .serializers import (AttachmentSerializer, FlightApplicationSerializer)
from .services.conflict import (RULE_VERSION, apply_check_result,
                                check_conflicts)
from .services.transition import transition

# 事务级 advisory lock 的键空间（同一 PostgreSQL 实例内唯一）
LOCK_NO_SEQUENCE = 7_000_001       # 受理编号生成的全局锁
LOCK_APPLICATION = 8_000_000       # 申请单级锁基址，实际键 = 基址 + pk


class InvalidState(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "invalid_state"
    default_detail = "当前状态不允许该操作"


class ConflictBlocked(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "conflict_blocked"
    default_detail = "存在阻断级冲突，无法提交申请"


def _advisory_lock(key: int) -> None:
    """拿事务级咨询锁，事务结束自动释放。"""
    with connection.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(%s)", [key])


def _conflict_payload(result) -> dict:
    return {
        "level": result.level,
        "blocked": result.blocked,
        "checked_at": result.checked_at,
        "items": [asdict(item) for item in result.items],
        "rule_version": RULE_VERSION,
    }


class FlightApplicationViewSet(viewsets.ModelViewSet):
    """申请单资源。申请者只见本人单据，审核人员可见全部。"""

    serializer_class = FlightApplicationSerializer

    def get_queryset(self):
        user = self.request.user
        qs = (FlightApplication.objects
              .select_related("applicant", "zone")
              .prefetch_related("drones", "reviews", "attachments"))
        if not getattr(user, "is_reviewer", False):
            qs = qs.filter(applicant=user)

        params = self.request.query_params
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        if params.get("purpose"):
            qs = qs.filter(purpose=params["purpose"])
        if params.get("start_from"):
            qs = qs.filter(start_time__gte=params["start_from"])
        if params.get("start_to"):
            qs = qs.filter(start_time__lte=params["start_to"])

        ordering = params.get("ordering")
        allowed = {"start_time", "-start_time", "created_at", "-created_at",
                   "submitted_at", "-submitted_at"}
        return qs.order_by(ordering if ordering in allowed else "-created_at")

    def perform_create(self, serializer):
        application = serializer.save(applicant=self.request.user)
        log_action(action="application.create", actor=self.request.user,
                   target=application, request=self.request,
                   detail={"title": application.title})

    # ---------- 编辑约束 ----------

    def _ensure_editable(self, application):
        if application.status != FlightApplication.Status.DRAFT:
            raise InvalidState("只有草稿状态的申请可以修改、删除或补充附件")
        if (application.applicant_id != self.request.user.pk
                and not getattr(self.request.user, "is_admin", False)):
            raise PermissionDenied("只能操作本人创建的申请")

    def update(self, request, *args, **kwargs):
        self._ensure_editable(self.get_object())
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        self._ensure_editable(self.get_object())
        return super().destroy(request, *args, **kwargs)

    # ---------- 冲突预检（纯读） ----------

    @action(detail=True, methods=["get"], url_path="conflicts")
    def conflicts(self, request, pk=None):
        """GET /api/applications/{id}/conflicts/ —— 不写库、不改状态。"""
        application = self.get_object()
        try:
            result = check_conflicts(application)
        except ValueError as exc:
            raise ValidationError({"flight_area": str(exc)})
        return Response(_conflict_payload(result))

    # ---------- 状态迁移 ----------

    @action(detail=True, methods=["post"], url_path="submit")
    def submit(self, request, pk=None):
        application = self.get_object()
        if (application.applicant_id != request.user.pk
                and not getattr(request.user, "is_admin", False)):
            raise PermissionDenied("只能提交本人创建的申请")

        with transaction.atomic():
            _advisory_lock(LOCK_APPLICATION + application.pk)
            # 不要叠加 select_related：zone 是可空外键，会生成 LEFT OUTER JOIN，
            # PostgreSQL 不允许 FOR UPDATE 作用于外连接的可空侧。
            application = (FlightApplication.objects
                           .select_for_update()
                           .get(pk=application.pk))
            if application.status != FlightApplication.Status.DRAFT:
                raise InvalidState("申请已被处理，请刷新后重试")

            try:
                result = check_conflicts(application)
            except ValueError as exc:
                raise ValidationError({"flight_area": str(exc)})
            if result.blocked:
                # 阻断级冲突不落库，直接把判定依据返回给前端
                raise ConflictBlocked(_conflict_payload(result))

            apply_check_result(application, result)
            _advisory_lock(LOCK_NO_SEQUENCE)   # 保护受理编号流水
            try:
                application = transition(application, "submit", actor=request.user)
            except DjangoValidationError as exc:
                raise ValidationError({"detail": list(exc.messages)})

        log_action(action="application.submit", actor=request.user,
                   target=application, request=self.request,
                   detail={"application_no": application.application_no,
                           "conflict_level": application.conflict_level})
        return Response(self.get_serializer(self.get_object()).data)

    @action(detail=True, methods=["post"], url_path="approve",
            permission_classes=[IsReviewer])
    def approve(self, request, pk=None):
        return self._decide(request, pk, "approve")

    @action(detail=True, methods=["post"], url_path="reject",
            permission_classes=[IsReviewer])
    def reject(self, request, pk=None):
        return self._decide(request, pk, "reject")

    def _decide(self, request, pk, action_name):
        opinion = str(request.data.get("opinion") or "").strip()
        if not opinion:
            raise ValidationError({"opinion": "批复或驳回时审核意见必填"})

        with transaction.atomic():
            _advisory_lock(LOCK_APPLICATION + int(pk))
            application = (FlightApplication.objects
                           .select_for_update()
                           .get(pk=pk))
            try:
                application = transition(application, action_name,
                                         actor=request.user, opinion=opinion)
            except DjangoValidationError as exc:
                raise InvalidState("；".join(exc.messages))

        log_action(action=f"application.{action_name}", actor=request.user,
                   target=application, request=request,
                   detail={"opinion": opinion,
                           "application_no": application.application_no})
        return Response(self.get_serializer(self.get_object()).data)

    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, pk=None):
        return self._owner_action(request, pk, "cancel")

    @action(detail=True, methods=["post"], url_path="revise")
    def revise(self, request, pk=None):
        """已驳回 -> 草稿，允许申请者修改后重新提交。"""
        return self._owner_action(request, pk, "revise")

    def _owner_action(self, request, pk, action_name):
        application = self.get_object()
        if (application.applicant_id != request.user.pk
                and not getattr(request.user, "is_admin", False)):
            raise PermissionDenied("只能操作本人创建的申请")
        with transaction.atomic():
            _advisory_lock(LOCK_APPLICATION + application.pk)
            application = FlightApplication.objects.select_for_update().get(pk=pk)
            try:
                transition(application, action_name, actor=request.user)
            except DjangoValidationError as exc:
                raise InvalidState("；".join(exc.messages))
        log_action(action=f"application.{action_name}", actor=request.user,
                   target=application, request=request)
        return Response(self.get_serializer(self.get_object()).data)

    # ---------- 审核台 ----------

    @action(detail=False, methods=["get"], url_path="review-queue",
            permission_classes=[IsReviewer])
    def review_queue(self, request):
        qs = self.get_queryset().filter(
            status=FlightApplication.Status.SUBMITTED).order_by("submitted_at")
        page = self.paginate_queryset(qs)
        serializer = self.get_serializer(page if page is not None else qs,
                                         many=True)
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response(serializer.data)

    # ---------- 附件 ----------

    @action(detail=True, methods=["post"], url_path="attachments",
            parser_classes=[MultiPartParser, FormParser])
    def add_attachment(self, request, pk=None):
        application = self.get_object()
        self._ensure_editable(application)
        uploaded = request.FILES.get("file")
        if uploaded is None:
            raise ValidationError({"file": "缺少上传文件"})
        if uploaded.size > settings.FILE_UPLOAD_MAX_MEMORY_SIZE:
            raise ValidationError({"file": "文件超过 10MB 限制"})
        category = request.data.get("category", Attachment.Category.OTHER)
        if category not in Attachment.Category.values:
            raise ValidationError({"category": "无效的附件类别"})
        attachment = Attachment.objects.create(
            application=application, uploader=request.user,
            category=category, file=uploaded,
            original_name=uploaded.name, size_bytes=uploaded.size,
            mime_type=getattr(uploaded, "content_type", "") or "",
        )
        log_action(action="application.attachment", actor=request.user,
                   target=application, request=request,
                   detail={"file": uploaded.name, "size": uploaded.size})
        return Response(AttachmentSerializer(attachment).data,
                        status=status.HTTP_201_CREATED)
