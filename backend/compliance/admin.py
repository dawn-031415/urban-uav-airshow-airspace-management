from django.contrib import admin

from .models import MaterialFile, Notification, RuntimeSetting, TerrainSample


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ["id", "title", "level", "user", "is_read", "created_at"]
    list_filter = ["level", "read_at"]
    search_fields = ["title", "content"]


@admin.register(RuntimeSetting)
class RuntimeSettingAdmin(admin.ModelAdmin):
    list_display = ["key", "updated_at"]
    readonly_fields = ["updated_at"]


@admin.register(MaterialFile)
class MaterialFileAdmin(admin.ModelAdmin):
    list_display = ["id", "code", "original_name", "user", "size_bytes", "created_at"]
    list_filter = ["code"]
    search_fields = ["original_name", "sha256"]


@admin.register(TerrainSample)
class TerrainSampleAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "lng", "lat", "elevation_m", "source"]
    search_fields = ["name"]
