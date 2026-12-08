"""飞行申请 REST 接口：CRUD、冲突预检、提交与审核台。

写操作统一走 transition() 状态机；提交与批复包事务并加 PostgreSQL
advisory lock，避免并发重复提交 / 重复审核 / 受理编号撞号。
"""
from __future__ import annotations

from dataclasses import asdict

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import connection, transaction
from django.utils import timezone
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import (APIException, PermissionDenied,
                                       ValidationError)
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from airshow.permissions import IsReviewer
from audit.services import log_action
from compliance import services as compliance_services
from .models import Attachment, CredentialInfo, FlightApplication
from .serializers import (AttachmentSerializer, CredentialInfoSerializer,
                          FlightApplicationSerializer)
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


def _reference_precheck_payload(result: dict, conflict_snapshot=None) -> dict:
    """参考规则引擎结果 + 既有前端所需的 snake_case 别名。

    主数据一律来自 compliance.rules.precheck()（CMP-* 判定、评分环、材料清单、
    审批路径），别名只为保证既有前端与验证脚本不因字段改名而失效。
    """
    from django.utils import timezone

    overall = result.get("overallLevel", "PASS")
    route = result.get("route") or {}
    payload = dict(result)
    payload.update({
        "level": {"BLOCK": "blocking", "WARN": "warning"}.get(overall, "pass"),
        "blocked": bool(result.get("hasBlock")),
        "checked_at": timezone.now().isoformat(),
        "rule_version": result.get("ruleVersion", "jx-2026.11.07-r2"),
        "materials": result.get("checklist", []),
        "recommendation": {
            "sla_working_days": route.get("slaWorkingDays"),
            "countersign_depts": route.get("countersignDepts", []),
            "need_onsite_inspection": route.get("needOnsiteInspection", False),
            "path_name": route.get("pathName", ""),
        },
        "conflict": conflict_snapshot or result.get("spatialConflict"),
    })
    return payload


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

    @action(detail=True, methods=["get"], url_path="export-package")
    def export_package(self, request, pk=None):
        """GET /api/applications/{id}/export-package/ —— 申报包 PDF（K-24）。

        仅本人或管理员可下载；附件目录作为 PDF 内的索引表（文件名 + SHA-256），
        附件文件仍走既有下载端点，不打包 ZIP、不出具许可表述。
        """
        from django.http import HttpResponse
        from .services.export_service import build_package_pdf

        application = get_object_or_404(FlightApplication, pk=pk)
        if (application.applicant_id != request.user.pk
                and not getattr(request.user, "is_admin", False)):
            raise PermissionDenied("只能下载本人申请的申报包")
        try:
            pdf = build_package_pdf(application)
        except (OSError, ValueError, RuntimeError) as exc:
            raise ValidationError({"detail": f"申报包生成失败：{exc}"})
        response = HttpResponse(pdf, content_type="application/pdf")
        filename = application.application_no or f"application-{application.pk}"
        response["Content-Disposition"] = (
            f'attachment; filename="{filename}.pdf"')
        log_action(action="application.export_package", actor=request.user,
                   target_type="applications.flightapplication",
                   target_id=str(application.pk), request=request,
                   detail={"application_no": application.application_no})
        return response

    @action(detail=True, methods=["get"], url_path="conflicts")
    def conflicts(self, request, pk=None):
        """GET /api/applications/{id}/conflicts/ —— 不写库、不改状态。"""
        application = self.get_object()
        try:
            result = check_conflicts(application)
        except ValueError as exc:
            raise ValidationError({"flight_area": str(exc)})
        return Response(_conflict_payload(result))

    @action(detail=True, methods=["get"], url_path="precheck")
    def precheck(self, request, pk=None):
        """GET /api/applications/{id}/precheck/ —— 参考平台合规预审（纯读）。

        主结果来自 compliance.rules.precheck()：CMP-ZONE / CMP-ALT / CMP-TIME /
        CMP-SCALE / CMP-MAT / CMP-UAV 全套判定、riskScore 风险评分、M01~M09
        材料清单、审批路径建议、时间槽容量；另附 C-01~C-08 空间冲突快照。
        """
        application = self.get_object()
        try:
            result = compliance_services.precheck_application(application)
        except (ValueError, KeyError, TypeError) as exc:
            raise ValidationError({"detail": str(exc)})
        return Response(_reference_precheck_payload(result))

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
                conflict = check_conflicts(application)
                reference = compliance_services.precheck_application(
                    application, with_spatial=False)
            except ValueError as exc:
                raise ValidationError({"flight_area": str(exc)})
            if conflict.blocked:
                # 阻断级空间冲突不落库，直接把判定依据返回给前端
                raise ConflictBlocked(_conflict_payload(conflict))

            apply_check_result(application, conflict)
            # 写回参考规则引擎的结论：风险分、CMP 判定快照、审批路径、
            # AGL 高度、机型类别与已核验材料（由 transition 一并 save）
            compliance_services.apply_precheck_result(application, reference)
            _advisory_lock(LOCK_NO_SEQUENCE)   # 保护受理编号流水
            try:
                application = transition(application, "submit", actor=request.user)
            except DjangoValidationError as exc:
                raise ValidationError({"detail": list(exc.messages)})

        log_action(action="application.submit", actor=request.user,
                   target=application, request=self.request,
                   detail={"application_no": application.application_no,
                           "conflict_level": application.conflict_level,
                           "risk_score": application.risk_score,
                           "risk_level": application.risk_level})
        from compliance.models import Notification, notify
        notify(None, "新的飞行申请待审核",
               f"{application.application_no}「{application.title}」已提交，"
               f"风险等级 {application.get_risk_level_display()}，"
               f"建议路径：{(application.approval_route_json or {}).get('pathName', '常规审批')}",
               level=Notification.Level.INFO)
        return Response(self.get_serializer(self.get_object()).data)

    @action(detail=True, methods=["post"], url_path="approve",
            permission_classes=[IsReviewer])
    def approve(self, request, pk=None):
        return self._decide(request, pk, "approve")

    @action(detail=True, methods=["post"], url_path="approve-with-conditions",
            permission_classes=[IsReviewer])
    def approve_with_conditions(self, request, pk=None):
        """附条件批复（参考 conditions_json / 审核台 4 种决定）。"""
        return self._decide(request, pk, "conditional")

    @action(detail=True, methods=["post"], url_path="reject",
            permission_classes=[IsReviewer])
    def reject(self, request, pk=None):
        return self._decide(request, pk, "reject")

    @action(detail=True, methods=["post"], url_path="return",
            permission_classes=[IsReviewer])
    def return_for_supplement(self, request, pk=None):
        """退回补充材料，申请者可用 revise 退回草稿重新提交。"""
        return self._decide(request, pk, "return")

    _DECISION_LABEL = {
        "approve": "批复通过", "conditional": "附条件批复",
        "reject": "驳回申请", "return": "退回补充",
    }

    def _decide(self, request, pk, action_name):
        opinion = str(request.data.get("opinion") or "").strip()
        if not opinion:
            raise ValidationError({"opinion": "审核决定必须填写意见"})
        raw_conditions = request.data.get("conditions") or []
        conditions = ([str(c) for c in raw_conditions]
                      if isinstance(raw_conditions, list) else [str(raw_conditions)])

        with transaction.atomic():
            _advisory_lock(LOCK_APPLICATION + int(pk))
            application = (FlightApplication.objects
                           .select_for_update()
                           .get(pk=pk))
            # 参考 applications 表的 reviewer / decision_note / conditions /
            # filing_no / lock_expire_at 列
            application.decision_note = opinion
            application.reviewer = request.user
            application.reviewer_name = (request.user.real_name
                                         or request.user.username)
            application.lock_expire_at = None
            if action_name == "conditional":
                application.conditions_json = conditions
            if action_name in ("approve", "conditional") and not application.filing_no:
                application.filing_no = compliance_services.next_filing_no()
            try:
                application = transition(application, action_name,
                                         actor=request.user, opinion=opinion)
            except DjangoValidationError as exc:
                raise InvalidState("；".join(exc.messages))

        log_action(action=f"application.{action_name}", actor=request.user,
                   target=application, request=request,
                   detail={"opinion": opinion,
                           "application_no": application.application_no,
                           "filing_no": application.filing_no})
        self._notify_decision(application, action_name, opinion)
        return Response(self.get_serializer(self.get_object()).data)

    @staticmethod
    def _notify_decision(application, action_name, opinion):
        from compliance.models import Notification, notify

        label = FlightApplicationViewSet._DECISION_LABEL.get(action_name, "状态更新")
        level = (Notification.Level.SUCCESS if action_name in ("approve", "conditional")
                 else Notification.Level.WARN)
        notify(application.applicant,
               f"申请「{application.title}」{label}",
               f"受理编号 {application.application_no or '草稿'}：{opinion}"
               + (f"；备案编号 {application.filing_no}" if application.filing_no else ""),
               level=level)

    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, pk=None):
        return self._owner_action(request, pk, "cancel")

    @action(detail=True, methods=["post"], url_path="cancel-hard")
    def cancel_hard(self, request, pk=None):
        """POST /api/applications/{id}/cancel-hard/ —— 硬删除取消（K-01~K-06）。

        已上交申请（含 approved）可取消，draft 不可。取消采用物理删除申请单
        及其附件记录 / 审核记录 / 物理文件，先写独立 OperationLog，再发站内
        通知；全程事务 + advisory lock，避免与提交 / 审核并发交叉。
        不走 transition()，因为记录被物理删除、不存在目标状态。
        """
        # 不用 self.get_object()：其 queryset 会把他人申请过滤成 404，
        # 而本接口要求非本人 / 非管理员明确返回 403。
        application = get_object_or_404(FlightApplication, pk=pk)
        user = request.user
        is_admin = getattr(user, "is_admin", False)
        if application.applicant_id != user.pk and not is_admin:
            raise PermissionDenied("只能取消本人创建的申请")

        cancel_reason = str(request.data.get("cancel_reason") or "").strip()
        if not cancel_reason:
            raise ValidationError({"cancel_reason": "取消原因必填"})
        if len(cancel_reason) > 200:
            raise ValidationError({"cancel_reason": "取消原因不得超过 200 字"})

        cancellable = {
            FlightApplication.Status.SUBMITTED,
            FlightApplication.Status.APPROVED,
            FlightApplication.Status.REJECTED,
            FlightApplication.Status.RETURNED,
            FlightApplication.Status.EXPIRED,
        }
        if application.status == FlightApplication.Status.DRAFT:
            raise ValidationError({"detail": "草稿请直接删除，无需取消"})
        if application.status not in cancellable:
            raise InvalidState("当前状态不允许取消")

        applicant = application.applicant
        with transaction.atomic():
            _advisory_lock(LOCK_APPLICATION + application.pk)
            application = (FlightApplication.objects
                           .select_for_update()
                           .get(pk=application.pk))
            if application.status not in cancellable:
                raise InvalidState("申请状态已变更，请刷新后重试")

            status_before = application.status
            application_no = application.application_no
            title = application.title
            # 删除物理文件前先留存 SHA-256 与文件名（删库后无法再读）
            attachments = list(application.attachments.all())
            attachment_detail = [
                {"id": a.pk, "original_name": a.original_name,
                 "sha256": a.sha256}
                for a in attachments
            ]
            # 独立审计：显式传 target_type / target_id，避免 target 实例被级联影响。
            # OperationLog.actor 为 SET_NULL，账号删除后日志仍保留。
            log_action(
                action="application.cancel_hard", actor=user,
                target_type="applications.flightapplication",
                target_id=str(application.pk), request=request,
                detail={
                    "cancel_reason": cancel_reason,
                    "status_before": status_before,
                    "application_no": application_no,
                    "title": title,
                    "attachments": attachment_detail,
                    "operator_role": user.role,
                    "operator_username": user.username,
                },
            )
            # 物理文件先删（save=False 避免再次写库），再级联删除记录。
            for attachment in attachments:
                try:
                    attachment.file.delete(save=False)
                except (OSError, ValueError):
                    pass
            # CASCADE 连带删除 Attachment / ReviewRecord / DroneInfo；
            # OperationLog 无 FK 指向申请，不受影响。
            application.delete()

        self._notify_cancel(title, application_no, cancel_reason,
                            applicant, user, is_admin)
        return Response({
            "detail": "申请已取消并删除",
            "id": int(pk),
            "application_no": application_no,
            "status_before": status_before,
            "cancelled_at": timezone.now().isoformat(),
        })

    @staticmethod
    def _notify_cancel(title, application_no, cancel_reason,
                       applicant, operator, is_admin):
        from compliance.models import Notification, notify
        from accounts.models import User

        notice_title = f"申请「{title}」已取消（{application_no}）"
        notice_body = (f"申报编号 {application_no or '草稿'}，取消原因：{cancel_reason}；"
                       f"操作人：{operator.real_name or operator.username}")
        if is_admin:
            # 管理员代取消 → 通知申请者本人 + 全体管理员
            recipients = [applicant] if applicant else []
            recipients += list(User.objects.filter(
                is_active=True,
                role=User.Role.ADMIN).exclude(pk=operator.pk))
        else:
            # 本人取消 → 通知全体管理员与审核人员
            recipients = list(User.objects.filter(
                is_active=True,
                role__in=[User.Role.ADMIN, User.Role.REVIEWER]))
        for recipient in recipients:
            notify(recipient, notice_title, notice_body,
                   level=Notification.Level.WARN)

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
        type_error = compliance_services.validate_upload(uploaded)
        if type_error:
            raise ValidationError({"file": type_error})
        category = request.data.get("category", Attachment.Category.OTHER)
        if category not in Attachment.Category.values:
            raise ValidationError({"category": "无效的附件类别"})
        attachment = Attachment.objects.create(
            application=application, uploader=request.user,
            category=category, file=uploaded,
            original_name=uploaded.name, size_bytes=uploaded.size,
            mime_type=getattr(uploaded, "content_type", "") or "",
            sha256=compliance_services.sha256_of(uploaded),
        )
        log_action(action="application.attachment", actor=request.user,
                   target=application, request=request,
                   detail={"file": uploaded.name, "size": uploaded.size,
                           "sha256": attachment.sha256})
        return Response(AttachmentSerializer(attachment).data,
                        status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"],
            url_path=r"attachments/(?P<attachment_pk>[^/.]+)/download")
    def download_attachment(self, request, pk=None, attachment_pk=None):
        """经 API 流式返回附件内容，避免暴露对象存储直链（B-R01）。

        权限沿用申请单 get_queryset：匿名 401；非本人且非审核员的申请 404；
        附件不属于该申请同样 404（避免枚举）。响应带 X-File-Sha256。
        """
        application = self.get_object()  # 走 get_queryset 过滤，越权 404
        attachment = get_object_or_404(
            Attachment, pk=attachment_pk, application=application)
        try:
            handle = attachment.file.open("rb")
        except (OSError, ValueError):
            raise ValidationError({"file": "文件在存储后端不可读"})
        resp = FileResponse(
            handle,
            content_type=attachment.mime_type or "application/octet-stream",
            as_attachment=True,
            filename=attachment.original_name,
        )
        resp["X-File-Sha256"] = attachment.sha256
        return resp


class CredentialInfoViewSet(viewsets.ModelViewSet):
    """常用证件信息（K-28）：仅本人可见 / 可维护，owner 由服务端注入。

    GET /api/credentials/    列表（仅本人）
    POST /api/credentials/   新建
    GET/PUT/PATCH/DELETE /api/credentials/{id}/  详情（仅本人）
    """
    serializer_class = CredentialInfoSerializer

    def get_queryset(self):
        return (CredentialInfo.objects.filter(owner=self.request.user)
                .order_by("-created_at"))

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)
