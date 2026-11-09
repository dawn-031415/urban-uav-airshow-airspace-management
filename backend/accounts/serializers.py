"""账号信息序列化。"""
from rest_framework import serializers

from .models import User


class UserSerializer(serializers.ModelSerializer):
    role_display = serializers.CharField(source="get_role_display", read_only=True)
    user_type_display = serializers.CharField(
        source="get_user_type_display", read_only=True)
    is_reviewer = serializers.BooleanField(read_only=True)
    is_admin = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id", "username", "real_name", "role", "role_display",
            "user_type", "user_type_display", "org_name", "phone",
            "is_reviewer", "is_admin", "is_staff", "date_joined",
        ]
        read_only_fields = fields
