from django.contrib import admin
from django.contrib.gis.admin import GISModelAdmin

from .models import AirspaceZone, NoFlyZone


@admin.register(AirspaceZone)
class AirspaceZoneAdmin(GISModelAdmin):
    list_display = ("code", "name", "zone_type", "min_altitude_m",
                    "max_altitude_m", "is_active", "updated_at")
    list_filter = ("zone_type", "is_active")
    search_fields = ("code", "name")
    readonly_fields = ("created_at", "updated_at")


@admin.register(NoFlyZone)
class NoFlyZoneAdmin(GISModelAdmin):
    list_display = ("name", "category", "buffer_m", "effective_from",
                    "effective_to", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("name", "legal_basis")
