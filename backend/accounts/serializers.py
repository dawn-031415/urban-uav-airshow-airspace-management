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


class RegisterSerializer(serializers.ModelSerializer):
    """申请者自助注册：最小字段，角色固定 applicant，必须管理员审核后激活。"""

    password = serializers.CharField(
        write_only=True, min_length=8, trim_whitespace=False,
        help_text="密码至少 8 位",
    )

    class Meta:
        model = User
        fields = ["username", "password", "real_name", "user_type", "org_name"]
        extra_kwargs = {
            "real_name": {"required": True, "allow_blank": False},
            "user_type": {"required": True},
        }

    def validate(self, attrs):
        if attrs.get("user_type") == User.UserType.ORGANIZATION:
            if not str(attrs.get("org_name") or "").strip():
                raise serializers.ValidationError(
                    {"org_name": "单位申请者必须填写单位名称"})
        else:
            attrs["org_name"] = ""
        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        user = User(
            **validated_data,
            role=User.Role.APPLICANT,
            is_active=False,
            registration_status=User.RegistrationStatus.PENDING,
        )
        user.set_password(password)
        user.save()
        return user


class RegistrationAdminSerializer(serializers.ModelSerializer):
    """管理员审核列表：只暴露审核所需字段，不返回敏感信息。"""

    user_type_display = serializers.CharField(
        source="get_user_type_display", read_only=True)
    registration_status_display = serializers.CharField(
        source="get_registration_status_display", read_only=True)

    class Meta:
        model = User
        fields = [
            "id", "username", "real_name", "user_type", "user_type_display",
            "org_name", "date_joined", "registration_status",
            "registration_status_display", "is_active",
        ]
        read_only_fields = fields
