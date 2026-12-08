"""账号资料、申请者注册与管理员审核激活。"""
from django.db.models import Q
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import status as http_status
from django.shortcuts import get_object_or_404

from airshow.permissions import IsAdmin
from compliance.models import Notification, notify

from audit.services import log_action

from .models import User
from .serializers import (RegisterSerializer, RegistrationAdminSerializer,
                          ReviewerAdminSerializer, ReviewerCreateSerializer,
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


class ReviewerView(APIView):
    """GET/POST /api/auth/reviewers/ —— 管理员查看 / 创建审核员（K-07~K-09）。

    创建走最小字段，固定 role=reviewer、is_active=True、
    registration_status=approved，不走注册审核；密码 write_only 不出参。
    """
    permission_classes = [IsAuthenticated, IsAdmin]

    def get(self, request):
        rows = User.objects.filter(role=User.Role.REVIEWER).order_by("-date_joined")[:100]
        return Response(ReviewerAdminSerializer(rows, many=True).data)

    def post(self, request):
        serializer = ReviewerCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        log_action(
            action="account.reviewer.create", actor=request.user,
            target_type="accounts.user", target_id=str(user.pk),
            detail={"username": user.username, "real_name": user.real_name},
            request=request,
        )
        return Response(ReviewerAdminSerializer(user).data,
                        status=http_status.HTTP_201_CREATED)


class ReviewerStatusView(APIView):
    """POST /api/auth/reviewers/{id}/activate|deactivate/ —— 管理员停用 / 启用。

    停用用 is_active，不改 registration_status；不提供删除与改密。
    """
    permission_classes = [IsAuthenticated, IsAdmin]

    def post(self, request, pk, action):
        user = get_object_or_404(User, pk=pk, role=User.Role.REVIEWER)
        if action == "deactivate":
            if not user.is_active:
                return Response({"detail": "该审核员已停用"},
                                status=http_status.HTTP_400_BAD_REQUEST)
            user.is_active = False
            log_action_kwargs = dict(action="account.reviewer.deactivate")
        elif action == "activate":
            if user.is_active:
                return Response({"detail": "该审核员已启用"},
                                status=http_status.HTTP_400_BAD_REQUEST)
            user.is_active = True
            log_action_kwargs = dict(action="account.reviewer.activate")
        else:
            return Response({"detail": "仅支持 activate 或 deactivate"},
                            status=http_status.HTTP_400_BAD_REQUEST)
        user.save(update_fields=["is_active"])
        log_action(
            actor=request.user, target_type="accounts.user",
            target_id=str(user.pk),
            detail={"username": user.username, "is_active": user.is_active},
            request=request, **log_action_kwargs,
        )
        notify(user,
               "审核员账号已启用" if user.is_active else "审核员账号已停用",
               "管理员已更新你的审核员账号状态。",
               Notification.Level.WARN)
        return Response({
            "detail": "已启用" if user.is_active else "已停用",
            "id": user.pk, "username": user.username,
            "is_active": user.is_active,
        })
