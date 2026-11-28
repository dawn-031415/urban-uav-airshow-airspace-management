from django.contrib import admin
from django.contrib.gis.admin import GISModelAdmin

from .models import AirspaceZone, NoFlyZone


class ReadOnlyBoundaryGISModelAdmin(GISModelAdmin):
    """几何字段只读展示，避免 GISModelAdmin 默认 OSMWidget 加载不合规底图。

    区域写入统一走前端 / API；后台保留列表、筛选和详情查看。
    """

    readonly_fields = ("boundary",)

    def has_add_permission(self, request):
        return False

    @admin.display(description="边界（WGS84 GeoJSON，只读）")
    def boundary(self, obj):
        if not obj or not obj.boundary:
            return "—"
        return obj.boundary.geojson


@admin.register(AirspaceZone)
class AirspaceZoneAdmin(ReadOnlyBoundaryGISModelAdmin):
    list_display = ("code", "name", "zone_type", "min_altitude_m",
                    "max_altitude_m", "is_active", "updated_at")
    list_filter = ("zone_type", "is_active")
    search_fields = ("code", "name")
    readonly_fields = ("boundary", "created_at", "updated_at")


@admin.register(NoFlyZone)
class NoFlyZoneAdmin(ReadOnlyBoundaryGISModelAdmin):
    list_display = ("name", "category", "buffer_m", "effective_from",
                    "effective_to", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("name", "legal_basis")
