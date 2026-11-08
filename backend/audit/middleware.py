"""操作日志兜底中间件。

只记录「写请求 + 响应成功」的情况，避免把浏览行为灌进日志表。
业务语义更强的动作（如 application.submit）应由视图调用
audit.services.log_action() 显式记录。
"""

from .models import OperationLog
from .services import _client_ip

SAFE_METHODS = {"GET", "HEAD", "OPTIONS", "TRACE"}

SKIP_PREFIXES = (
    "/static/",
    "/media/",
    "/admin/jsi18n/",
    "/favicon.ico",
)


class OperationLogMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        self._record(request, response)
        return response

    def _record(self, request, response):
        if request.method in SAFE_METHODS:
            return
        if any(request.path.startswith(p) for p in SKIP_PREFIXES):
            return
        if response.status_code >= 400:
            return

        user = getattr(request, "user", None)
        actor = user if (user is not None and user.is_authenticated) else None

        try:
            OperationLog.objects.create(
                actor=actor,
                action=f"http.{request.method.lower()}",
                target_type="http",
                target_id=request.path[:32],
                detail={"path": request.path, "status": response.status_code},
                ip=_client_ip(request),
            )
        except Exception:  # noqa: BLE001 - 日志失败不得影响正常请求
            pass
