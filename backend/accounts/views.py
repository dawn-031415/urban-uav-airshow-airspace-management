"""账号资料、申请者注册与管理员审核激活。"""
from django.db.models import Q
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import status as http_status
from django.shortcuts import get_object_or_404

from airshow.permissions import IsAdmin
from compliance.models import Notification, notify

from .models import User
from .serializers import (RegisterSerializer, RegistrationAdminSerializer,
                          UserSerializer)


class MeView(APIView):
    """GET /api/auth/me/ —— 由 Bearer token 解析当前用户与角色。"""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)


class RegisterView(APIView):
    """POST /api/auth/register/ —— 申请者自助注册（默待审核，不返回令牌）。"""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        admins = User.objects.filter(is_active=True).filter(
            Q(role=User.Role.ADMIN) | Q(is_superuser=True))
        for admin in admins:
            notify(admin, "新注册账号待审核",
                   f"账号 {user.username}（{user.real_name}）已提交注册，"
                   "请到内部工作台「运行概览 · 注册账号审核」处理。",
                   Notification.Level.WARN)

        return Response({
            "detail": "注册成功，请等待管理员审核激活后登录",
            "username": user.username,
            "registration_status": user.registration_status,
        }, status=http_status.HTTP_201_CREATED)


class RegistrationStatusView(APIView):
    """POST /api/auth/registration-status/ —— 按账号查询注册审核进度。"""

    permission_classes = [AllowAny]

    def post(self, request):
        username = str(request.data.get("username") or "").strip()
        if not username:
            return Response({"detail": "请提供账号"},
                            status=http_status.HTTP_400_BAD_REQUEST)
        user = User.objects.filter(username=username).first()
        if not user:
            return Response({"status": "unknown", "is_active": False})
        return Response({
            "status": user.registration_status,
            "status_display": user.get_registration_status_display(),
            "is_active": user.is_active,
        })


class RegistrationAdminView(APIView):
    """GET /api/auth/registrations/ —— 管理员查看待审核 / 已驳回注册。"""

    permission_classes = [IsAuthenticated, IsAdmin]

    def get(self, request):
        rows = User.objects.filter(
            role=User.Role.APPLICANT,
            registration_status__in=[
                User.RegistrationStatus.PENDING,
                User.RegistrationStatus.REJECTED,
            ],
        ).order_by("-date_joined")[:100]
        return Response(RegistrationAdminSerializer(rows, many=True).data)


class RegistrationReviewView(APIView):
    """POST /api/auth/registrations/<id>/review/ —— 管理员激活或驳回。"""

    permission_classes = [IsAuthenticated, IsAdmin]

    def post(self, request, pk):
        user = get_object_or_404(User, pk=pk, role=User.Role.APPLICANT)
        action = request.data.get("action")
        reason = str(request.data.get("reason") or "").strip()

        if action == "approve":
            if user.registration_status == User.RegistrationStatus.APPROVED:
                return Response({"detail": "该账号已激活，无需重复操作"},
                                status=http_status.HTTP_400_BAD_REQUEST)
            user.registration_status = User.RegistrationStatus.APPROVED
            user.is_active = True
            user.save(update_fields=["registration_status", "is_active"])
            notify(user, "账号已激活",
                   "管理员已审核通过你的注册申请，现在可以登录申请者服务门户。",
                   Notification.Level.SUCCESS)
        elif action == "reject":
            if user.registration_status == User.RegistrationStatus.REJECTED:
                return Response({"detail": "该账号已驳回，无需重复操作"},
                                status=http_status.HTTP_400_BAD_REQUEST)
            user.registration_status = User.RegistrationStatus.REJECTED
            user.is_active = False
            user.save(update_fields=["registration_status", "is_active"])
            notify(user, "注册申请未通过",
                   reason or "管理员未填写驳回原因，请联系管理员。",
                   Notification.Level.WARN)
        else:
            return Response({"detail": "action 仅支持 approve 或 reject"},
                            status=http_status.HTTP_400_BAD_REQUEST)

        return Response({
            "detail": "已激活" if action == "approve" else "已驳回",
            "id": user.id,
            "username": user.username,
            "registration_status": user.registration_status,
            "is_active": user.is_active,
        })
