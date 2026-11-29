"""跨应用复用的 DRF 权限类。"""
from rest_framework import permissions


class IsReviewer(permissions.BasePermission):
    """审核人员 / 管理员（accounts.User.is_reviewer）。"""

    message = "仅审核人员或管理员可执行此操作"

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated
                    and getattr(user, "is_reviewer", False))


class IsAdmin(permissions.BasePermission):
    """管理员（角色 admin 或 Django 超级用户）。注册审核不接受审核员代签。"""

    message = "仅管理员可执行此操作"

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated
                    and getattr(user, "is_admin", False))
