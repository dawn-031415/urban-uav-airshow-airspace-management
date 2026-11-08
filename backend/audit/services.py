"""操作日志写入服务。

业务代码应显式调用 log_action() 记录有业务语义的动作（如 application.submit），
中间件只作为兜底，记录 HTTP 层的写请求。
"""

from __future__ import annotations

from .models import OperationLog


def log_action(*, action: str, actor=None, target=None, target_type: str = "",
               target_id: str = "", detail: dict | None = None,
               request=None) -> OperationLog:
    """写一条操作日志。

    target 传入模型实例时自动取 app_label.model 与主键。
    """
    if target is not None:
        target_type = target_type or f"{target._meta.app_label}.{target._meta.model_name}"
        target_id = target_id or str(target.pk)

    ip = None
    if request is not None:
        ip = (_client_ip(request))
        if actor is None and getattr(request, "user", None) is not None:
            if request.user.is_authenticated:
                actor = request.user

    return OperationLog.objects.create(
        actor=actor,
        action=action,
        target_type=target_type[:32],
        target_id=target_id[:32],
        detail=detail,
        ip=ip,
    )


def _client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")
