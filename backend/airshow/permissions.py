"""跨应用复用的 DRF 权限类。"""
from rest_framework import permissions


class IsReviewer(permissions.BasePermission):
    """审核人员 / 管理员（accounts.User.is_reviewer）。"""

    message = "仅审核人员或管理员可执行此操作"

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated
                    and getattr(user, "is_reviewer", False))
