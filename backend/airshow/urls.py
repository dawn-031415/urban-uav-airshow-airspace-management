"""URL configuration for airshow project.

统一入口：
- /admin/                       Django 后台
- /api/auth/token/              JWT 登录
- /api/auth/token/refresh/      JWT 刷新
- /api/auth/me/                 当前用户
- /api/                         DRF 路由根目录
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import (TokenObtainPairView,
                                            TokenRefreshView)

from accounts.views import MeView
from airspace.views import AirspaceZoneViewSet, NoFlyZoneViewSet
from applications.views import FlightApplicationViewSet
from audit.views import OperationLogViewSet

router = DefaultRouter()
router.register("zones", AirspaceZoneViewSet, basename="zone")
router.register("no-fly-zones", NoFlyZoneViewSet, basename="noflyzone")
router.register("applications", FlightApplicationViewSet,
                basename="application")
router.register("operation-logs", OperationLogViewSet,
                basename="operationlog")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/token/", TokenObtainPairView.as_view(),
         name="token_obtain_pair"),
    path("api/auth/token/refresh/", TokenRefreshView.as_view(),
         name="token_refresh"),
    path("api/auth/me/", MeView.as_view(), name="me"),
    path("api/", include(router.urls)),
]

# 开发期由 runserver 直接提供上传附件的访问（生产应交给 Nginx / 对象存储）
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL,
                          document_root=settings.MEDIA_ROOT)
