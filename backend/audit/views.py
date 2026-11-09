"""操作日志只读接口（仅审核人员 / 管理员）。"""
from rest_framework import serializers, viewsets

from airshow.permissions import IsReviewer
from .models import OperationLog


class OperationLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = OperationLog
        fields = [
            "id", "actor", "actor_name", "action", "target_type",
            "target_id", "detail", "ip", "created_at",
        ]

    def get_actor_name(self, obj):
        return obj.actor.real_name if obj.actor else None


class OperationLogViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /api/operation-logs/ —— 只增不改不删。"""

    serializer_class = OperationLogSerializer
    permission_classes = [IsReviewer]

    def get_queryset(self):
        qs = OperationLog.objects.select_related("actor")
        action = self.request.query_params.get("action")
        if action:
            qs = qs.filter(action__icontains=action)
        return qs.order_by("-created_at")
