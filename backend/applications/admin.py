from django.contrib import admin
from django.contrib.gis.admin import GISModelAdmin

from .models import Attachment, DroneInfo, FlightApplication, ReviewRecord


class DroneInfoInline(admin.TabularInline):
    model = DroneInfo
    extra = 0


class AttachmentInline(admin.TabularInline):
    model = Attachment
    extra = 0
    fields = ("category", "file", "original_name", "size_bytes", "mime_type",
              "uploader", "uploaded_at")
    readonly_fields = ("uploaded_at",)


@admin.register(FlightApplication)
class FlightApplicationAdmin(GISModelAdmin):
    """状态字段只读：状态只能走 services.transition.transition() 变更。"""

    list_display = ("application_no", "title", "applicant", "zone", "status",
                    "conflict_level", "start_time", "max_altitude_m", "drone_total")
    list_filter = ("status", "conflict_level", "purpose", "zone")
    search_fields = ("application_no", "title", "applicant__username",
                     "applicant__real_name")
    date_hierarchy = "start_time"
    autocomplete_fields = ("applicant", "zone")
    inlines = (DroneInfoInline, AttachmentInline)
    readonly_fields = ("status", "application_no", "conflict_level",
                       "conflict_snapshot", "submitted_at", "decided_at",
                       "created_at", "updated_at")


@admin.register(ReviewRecord)
class ReviewRecordAdmin(admin.ModelAdmin):
    list_display = ("application", "reviewer", "action", "status_before",
                    "status_after", "decided_at")
    list_filter = ("action",)
    search_fields = ("application__application_no", "reviewer__username", "opinion")
    readonly_fields = [f.name for f in ReviewRecord._meta.fields]

    def has_add_permission(self, request):
        return False
