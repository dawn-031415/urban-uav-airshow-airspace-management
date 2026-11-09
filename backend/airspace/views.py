"""空域分区 / 禁飞区接口。

读对所有登录用户开放；写操作仅审核人员 / 管理员可用，供地图登记原型
（frontend/airspace-register.html）导出的 WGS84 GeoJSON 直接落库。
"""
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from airshow.permissions import IsReviewer
from audit.services import log_action
from .models import AirspaceZone, NoFlyZone
from .serializers import AirspaceZoneSerializer, NoFlyZoneSerializer


def _bool_param(params, key):
    raw = params.get(key)
    if raw is None:
        return None
    return str(raw).lower() in ("1", "true", "yes", "on")


class _MaintainableMixin:
    """读开放、写受限，并显式记录维护动作。"""

    log_label = "airspace"
    write_actions = ("create", "update", "partial_update", "destroy")

    def get_permissions(self):
        if self.action in self.write_actions:
            return [IsAuthenticated(), IsReviewer()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        obj = serializer.save()
        log_action(action=f"{self.log_label}.create", actor=self.request.user,
                   target=obj, request=self.request,
                   detail={"name": getattr(obj, "name", None)})

    def perform_update(self, serializer):
        obj = serializer.save()
        log_action(action=f"{self.log_label}.update", actor=self.request.user,
                   target=obj, request=self.request,
                   detail={"name": getattr(obj, "name", None)})

    def perform_destroy(self, instance):
        pk = instance.pk
        name = getattr(instance, "name", None)
        instance.delete()
        log_action(action=f"{self.log_label}.delete", actor=self.request.user,
                   target_type=f"{instance._meta.app_label}.{instance._meta.model_name}",
                   target_id=str(pk), request=self.request,
                   detail={"name": name})


class AirspaceZoneViewSet(_MaintainableMixin, viewsets.ModelViewSet):
    """GET /api/zones/ 读取；POST 写入（boundary 为 WGS84 GeoJSON）。"""

    serializer_class = AirspaceZoneSerializer
    log_label = "airspace.zone"

    def get_queryset(self):
        qs = AirspaceZone.objects.all()
        active = _bool_param(self.request.query_params, "is_active")
        if active is not None:
            qs = qs.filter(is_active=active)
        zone_type = self.request.query_params.get("zone_type")
        if zone_type:
            qs = qs.filter(zone_type=zone_type)
        return qs.order_by("code")


class NoFlyZoneViewSet(_MaintainableMixin, viewsets.ModelViewSet):
    """GET /api/no-fly-zones/ 读取禁飞区及其缓冲半径（米）；POST 写入。"""

    serializer_class = NoFlyZoneSerializer
    log_label = "airspace.noflyzone"

    def get_queryset(self):
        qs = NoFlyZone.objects.all()
        active = _bool_param(self.request.query_params, "is_active")
        if active is not None:
            qs = qs.filter(is_active=active)
        category = self.request.query_params.get("category")
        if category:
            qs = qs.filter(category=category)
        return qs.order_by("id")
