"""URL configuration for airshow project.

统一入口：
- /admin/                       Django 后台
- /api/auth/token/              JWT 登录
- /api/auth/token/refresh/      JWT 刷新
- /api/auth/me/                 当前用户
- /api/auth/register/           申请者自助注册（默认待审核）
- /api/auth/registration-status/ 注册审核进度查询
- /api/auth/registrations/      管理员查看待审核注册
- /api/auth/registrations/<id>/review/ 管理员激活 / 驳回
- /api/auth/reviewers/          管理员查看 / 创建审核员
- /api/auth/reviewers/<id>/activate|deactivate/ 管理员停用 / 启用审核员
- /api/credentials/             常用证件信息（仅本人）
- /api/                         DRF 路由根目录
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import (TokenObtainPairView,
                                            TokenRefreshView)

from accounts.views import (MeView, RegisterView, RegistrationAdminView,
                            RegistrationReviewView, RegistrationStatusView,
                            ReviewerStatusView, ReviewerView)
from airspace.views import AirspaceZoneViewSet, NoFlyZoneViewSet
from applications.views import CredentialInfoViewSet, FlightApplicationViewSet
from audit.views import OperationLogViewSet
from compliance.views import (AnalyticsView, CommandCenterView, DashboardView,
                              MaterialFileViewSet, NotificationViewSet,
                              PrecheckView, RulesMetadataView,
                              RuntimeSettingViewSet, TerrainSampleViewSet)

router = DefaultRouter()
router.register("zones", AirspaceZoneViewSet, basename="zone")
router.register("no-fly-zones", NoFlyZoneViewSet, basename="noflyzone")
router.register("applications", FlightApplicationViewSet,
                basename="application")
router.register("credentials", CredentialInfoViewSet, basename="credential")
router.register("operation-logs", OperationLogViewSet,
                basename="operationlog")
# 合规规则引擎（参考江西低空运行平台）
router.register("settings", RuntimeSettingViewSet, basename="setting")
router.register("notifications", NotificationViewSet, basename="notification")
router.register("materials", MaterialFileViewSet, basename="material")
router.register("terrain-samples", TerrainSampleViewSet,
                basename="terrainsample")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/token/", TokenObtainPairView.as_view(),
         name="token_obtain_pair"),
    path("api/auth/token/refresh/", TokenRefreshView.as_view(),
         name="token_refresh"),
    path("api/auth/me/", MeView.as_view(), name="me"),
    path("api/auth/register/", RegisterView.as_view(), name="register"),
    path("api/auth/registration-status/", RegistrationStatusView.as_view(),
         name="registration-status"),
    path("api/auth/registrations/", RegistrationAdminView.as_view(),
         name="registration-admin"),
    path("api/auth/registrations/<int:pk>/review/",
         RegistrationReviewView.as_view(), name="registration-review"),
    path("api/auth/reviewers/", ReviewerView.as_view(), name="reviewer-list"),
    path("api/auth/reviewers/<int:pk>/<str:action>/",
         ReviewerStatusView.as_view(), name="reviewer-status"),
    path("api/rules/", RulesMetadataView.as_view(), name="rules-metadata"),
    path("api/precheck/", PrecheckView.as_view(), name="precheck"),
    path("api/dashboard/", DashboardView.as_view(), name="dashboard"),
    path("api/analytics/", AnalyticsView.as_view(), name="analytics"),
    path("api/command-center/", CommandCenterView.as_view(),
         name="command-center"),
    path("api/", include(router.urls)),
]

# 开发期由 runserver 直接提供上传附件的访问（生产应交给 Nginx / 对象存储）
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL,
                          document_root=settings.MEDIA_ROOT)
