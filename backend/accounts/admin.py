from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "real_name", "role", "user_type",
                    "org_name", "phone", "is_active")
    list_filter = ("role", "user_type", "is_active", "is_staff")
    search_fields = ("username", "real_name", "org_name", "phone", "credit_code")
    ordering = ("-date_joined",)
    readonly_fields = ("last_login", "date_joined")

    fieldsets = BaseUserAdmin.fieldsets + (
        ("业务身份", {
            "fields": ("real_name", "role", "user_type",
                       "org_name", "credit_code", "phone"),
        }),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("业务身份", {
            "fields": ("real_name", "role", "user_type",
                       "org_name", "credit_code", "phone"),
        }),
    )
