"""合规引擎相关资源的序列化。"""
from rest_framework import serializers

from .models import MaterialFile, Notification, RuntimeSetting, TerrainSample
from .rules import (DEFAULT_CONFIG, MATERIALS, REFERENCE_TEXT_GAP,
                    RISK_WEIGHTS, RULE_CATALOG)
from . import geometry as geo
from .services import sha256_of


class NotificationSerializer(serializers.ModelSerializer):
    is_read = serializers.BooleanField(read_only=True)

    class Meta:
        model = Notification
        fields = ["id", "user", "title", "content", "level", "read_at",
                  "is_read", "created_at"]
        read_only_fields = ["id", "user", "read_at", "created_at"]


class RuntimeSettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = RuntimeSetting
        fields = ["key", "value_json", "updated_at", "updated_by"]
        read_only_fields = ["updated_at", "updated_by"]


class MaterialFileSerializer(serializers.ModelSerializer):
    url = serializers.CharField(read_only=True)
    material_name = serializers.SerializerMethodField()
    material_level = serializers.SerializerMethodField()

    class Meta:
        model = MaterialFile
        fields = ["id", "code", "material_name", "material_level",
                  "original_name", "file", "url", "mime_type",
                  "size_bytes", "sha256", "created_at"]
        read_only_fields = ["id", "url", "original_name", "mime_type",
                            "size_bytes", "sha256", "created_at"]
        extra_kwargs = {"file": {"write_only": True}}

    def get_material_name(self, obj):
        return MATERIALS.get(obj.code, {}).get("name", obj.code)

    def get_material_level(self, obj):
        return MATERIALS.get(obj.code, {}).get("level", "CONDITIONAL")

    def validate_code(self, value):
        if value not in MATERIALS:
            raise serializers.ValidationError(
                f"材料编码必须是 M01~M09 之一，收到 {value}")
        return value

    def create(self, validated_data):
        uploaded = validated_data["file"]
        request = self.context.get("request")
        return MaterialFile.objects.create(
            user=request.user if request else validated_data.get("user"),
            code=validated_data["code"],
            original_name=uploaded.name,
            file=uploaded,
            mime_type=getattr(uploaded, "content_type", "") or "",
            size_bytes=uploaded.size,
            sha256=sha256_of(uploaded),
        )


class TerrainSampleSerializer(serializers.ModelSerializer):
    class Meta:
        model = TerrainSample
        fields = ["id", "name", "lng", "lat", "elevation_m", "source",
                  "created_at"]
        read_only_fields = ["id", "created_at"]


class TerrainEstimateSerializer(serializers.Serializer):
    lng = serializers.FloatField()
    lat = serializers.FloatField()


def rules_metadata() -> dict:
    """供前端展示的规则目录 / 阈值 / 材料 / 空域分级。"""
    return {
        "version": "jx-2026.11.07-r2",
        "config": DEFAULT_CONFIG,
        "materials": list(MATERIALS.values()),
        "riskWeights": RISK_WEIGHTS,
        "strictness": geo.STRICTNESS,
        "zoneLabels": geo.ZONE_LABELS,
        "legacyZoneTypeMap": geo.LEGACY_ZONE_TYPE_MAP,
        "ruleCatalog": RULE_CATALOG,
        "textGap": REFERENCE_TEXT_GAP,
    }
