"""申请状态机。

唯一授权的状态迁移定义处：新增迁移只改 ALLOWED 字典。
状态变更一律走 transition()，禁止在视图或 Admin 中直接 update(status=...)。
"""
from django.core.exceptions import ValidationError
from django.utils import timezone

from applications.models import FlightApplication, ReviewRecord

# (当前状态, 动作) -> 目标状态
ALLOWED = {
    ("draft", "submit"): FlightApplication.Status.SUBMITTED,
    ("submitted", "approve"): FlightApplication.Status.APPROVED,
    ("submitted", "conditional"): FlightApplication.Status.APPROVED,
    ("submitted", "reject"): FlightApplication.Status.REJECTED,
    ("submitted", "return"): FlightApplication.Status.RETURNED,
    ("submitted", "cancel"): FlightApplication.Status.CANCELLED,
    ("rejected", "revise"): FlightApplication.Status.DRAFT,
    ("returned", "revise"): FlightApplication.Status.DRAFT,
    ("approved", "expire"): FlightApplication.Status.EXPIRED,
}

# 动作 -> 触发角色
ACTOR_ROLE = {
    "submit": "applicant",
    "approve": "reviewer",
    "conditional": "reviewer",
    "reject": "reviewer",
    "return": "reviewer",
    "cancel": "applicant",
    "revise": "applicant",
    "expire": "system",
}

# 状态机动作 -> 审核记录动作（参考审核台 4 种决定）
REVIEW_ACTION = {
    "approve": ReviewRecord.Action.APPROVE,
    "conditional": ReviewRecord.Action.CONDITIONAL,
    "reject": ReviewRecord.Action.REJECT,
    "return": ReviewRecord.Action.RETURN,
}


def transition(application, action: str, *, actor=None, opinion: str = "",
               commit: bool = True) -> FlightApplication:
    """执行一次状态迁移，非法迁移直接抛 ValidationError。

    - approve / reject 必须提供意见（FR-12），并落一条 ReviewRecord；
    - submit 前应先跑冲突检测并写回 conflict_level / conflict_snapshot；
    - commit=False 时只改内存对象，供测试与组合事务使用。
    """
    key = (application.status, action)
    if key not in ALLOWED:
        raise ValidationError(
            f"非法状态迁移：{application.status} -/{action}-> {ALLOWED.get(key, '…')}")

    before = application.status
    target = ALLOWED[key]

    # 先完成全部校验，再变更内存状态：
    # 否则抛异常时调用方持有的对象已被改成目标状态（脏对象）。
    if action in REVIEW_ACTION and not opinion.strip():
        raise ValidationError("审核决定必须填写意见")

    application.status = target

    if action == "submit":
        application.submitted_at = timezone.now()
        if not application.application_no:
            application.application_no = _next_no()
    elif action in REVIEW_ACTION:
        application.decided_at = timezone.now()
        ReviewRecord.objects.create(
            application=application,
            reviewer=actor,
            action=REVIEW_ACTION[action],
            opinion=opinion,
            status_before=before,
            status_after=application.status,
        )
    if commit:
        # 必须包含 application_no 与预审 / 风险快照：submit 前由调用方写回
        # 内存对象，若漏掉这些字段，只会活在内存里不会落库。
        application.save(update_fields=[
            "status", "application_no", "conflict_level", "conflict_snapshot",
            "risk_score", "risk_level", "risk_factors",
            "precheck_json", "approval_route_json", "conditions_json",
            "materials_json", "alt_lower_agl", "alt_upper_agl",
            "uav_category", "filing_no", "decision_note",
            "reviewer", "reviewer_name", "lock_expire_at", "notes",
            "zone", "submitted_at", "decided_at", "updated_at",
        ])
    return application


def next_application_no(day=None) -> str:
    """生成受理编号：FA + yyyyMMdd + 四位流水。"""
    from datetime import date
    from django.db import transaction
    from applications.models import FlightApplication

    day = day or date.today()
    prefix = f"FA{day:%Y%m%d}"
    with transaction.atomic():
        last = (FlightApplication.objects
                .select_for_update()
                .filter(application_no__startswith=prefix)
                .order_by("-application_no")
                .values_list("application_no", flat=True)
                .first())
        seq = int(last[-4:]) + 1 if last else 1
        return f"{prefix}{seq:04d}"


# 统一命名，供其他模块引用
_next_no = next_application_no
