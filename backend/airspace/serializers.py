"""空域基础数据的只读序列化（边界以 GeoJSON 输出）。"""
from django.contrib.gis.geos import MultiPolygon
from django.utils import timezone
from rest_framework import serializers

from airshow.fields import GeometryField
from .models import AirspaceZone, NoFlyZone


class AirspaceZoneSerializer(serializers.ModelSerializer):
    boundary = GeometryField(expected=MultiPolygon)
    zone_type_display = serializers.CharField(
        source="get_zone_type_display", read_only=True)
    reference_zone_type = serializers.CharField(
        source="reference_type", read_only=True)

    class Meta:
        model = AirspaceZone
        fields = [
            "id", "code", "name", "zone_type", "zone_type_display",
            "reference_zone_type", "boundary",
            "min_altitude_m", "max_altitude_m",
            # 参考平台 airspace_zones 列
            "strictness", "capacity", "effective_from", "effective_to",
            "rule_text", "source", "color", "version",
            "is_active", "description", "created_at", "updated_at",
        ]


class NoFlyZoneSerializer(serializers.ModelSerializer):
    boundary = GeometryField(expected=MultiPolygon)
    category_display = serializers.CharField(
        source="get_category_display", read_only=True)
    effective_now = serializers.SerializerMethodField()

    class Meta:
        model = NoFlyZone
        fields = [
            "id", "name", "category", "category_display", "boundary",
            "buffer_m", "effective_from", "effective_to", "legal_basis",
            "is_active", "effective_now", "remark",
        ]

    def get_effective_now(self, obj) -> bool:
        return obj.active_at(timezone.now())
