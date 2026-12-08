"""飞行申请单的读写序列化。

几何字段用 GeoJSON 表达（WGS84）；草稿不必提供受理编号。
"""
from django.contrib.gis.geos import MultiPolygon, Point
from rest_framework import serializers

from airshow.fields import GeometryField
from .models import (Attachment, CredentialInfo, DroneInfo, FlightApplication,
                     ReviewRecord)


class CredentialInfoSerializer(serializers.ModelSerializer):
    """常用证件信息：owner 由视图注入，用户不可在请求里指定归属。"""
    class Meta:
        model = CredentialInfo
        fields = ["id", "label", "credential_no", "valid_until", "remark",
                  "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class DroneInfoSerializer(serializers.ModelSerializer):
    class Meta:
        model = DroneInfo
        fields = [
            "id", "model_name", "quantity", "max_takeoff_weight_g",
            "operator_name", "operator_license_no", "operator_phone", "remark",
        ]
        read_only_fields = ["id"]


class AttachmentSerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(
        source="get_category_display", read_only=True)
    url = serializers.CharField(read_only=True)

    class Meta:
        model = Attachment
        fields = [
            "id", "category", "category_display", "file", "url",
            "original_name", "size_bytes", "mime_type", "sha256",
            "uploaded_at",
        ]
        # B-R01：出参不再暴露 django-storages 对象直链，下载统一走 API。
        # file 设为 write_only（不可同时进 read_only_fields）。
        read_only_fields = [f for f in fields if f != "file"]
        extra_kwargs = {"file": {"write_only": True}}


class ReviewRecordSerializer(serializers.ModelSerializer):
    reviewer_name = serializers.CharField(source="reviewer.real_name", read_only=True)
    action_display = serializers.CharField(
        source="get_action_display", read_only=True)

    class Meta:
        model = ReviewRecord
        fields = [
            "id", "action", "action_display", "opinion", "reviewer",
            "reviewer_name", "status_before", "status_after", "decided_at",
        ]
        read_only_fields = fields


class FlightApplicationSerializer(serializers.ModelSerializer):
    flight_area = GeometryField(expected=MultiPolygon, required=False,
                                allow_null=True)
    center_point = GeometryField(expected=Point, required=False,
                                 allow_null=True)
    drones = DroneInfoSerializer(many=True, required=False)
    attachments = AttachmentSerializer(many=True, read_only=True)
    reviews = ReviewRecordSerializer(many=True, read_only=True)
    applicant = serializers.PrimaryKeyRelatedField(read_only=True)
    applicant_info = serializers.SerializerMethodField()
    zone_info = serializers.SerializerMethodField()
    status_display = serializers.CharField(
        source="get_status_display", read_only=True)
    purpose_display = serializers.CharField(
        source="get_purpose_display", read_only=True)
    risk_level_display = serializers.CharField(
        source="get_risk_level_display", read_only=True)
    # 12-04 自检提示：读既有 route/precheck 快照计算，不重跑规则、不改判定
    deadline_hint = serializers.SerializerMethodField()
    jurisdiction_hint = serializers.SerializerMethodField()
    # P07 补齐：selfcheck_warnings 另三条文案的 API 出口（FR-035/040）
    declaration_hint = serializers.SerializerMethodField()
    ground_safety_hint = serializers.SerializerMethodField()
    attachment_hint = serializers.SerializerMethodField()

    # 申报要素文本字段（K-23 自检清单）；ground_safety_confirmed 走独立出口
    DECLARATION_FIELDS = (
        "takeoff_site", "comm_contact", "freq_band",
        "surveillance", "emergency_plan", "special_support",
    )

    class Meta:
        model = FlightApplication
        fields = [
            "id", "application_no", "title", "purpose", "purpose_display",
            "description", "applicant", "applicant_info", "zone", "zone_info",
            "flight_area", "center_point", "radius_m",
            "start_time", "end_time", "max_altitude_m", "drone_total",
            "is_night", "expected_audience",
            # 参考平台 applications 列
            "organizer", "activity_type", "takeoff_lng", "takeoff_lat",
            "center_lng", "center_lat", "alt_lower_m",
            "takeoff_ground_elevation", "terrain_elevation",
            "alt_lower_agl", "alt_upper_agl",
            "max_takeoff_weight_kg", "max_speed_ms", "uav_category",
            "materials_json", "precheck_json", "approval_route_json",
            "conditions_json", "filing_no", "decision_note",
            "lock_expire_at", "notes", "reviewer", "reviewer_name",
            # 12-04 申报要素选填字段
            "takeoff_site", "comm_contact", "freq_band", "surveillance",
            "emergency_plan", "special_support", "ground_safety_confirmed",
            "deadline_hint", "jurisdiction_hint",
            "declaration_hint", "ground_safety_hint", "attachment_hint",
            "status", "status_display", "conflict_level", "conflict_snapshot",
            "risk_score", "risk_level", "risk_level_display", "risk_factors",
            "submitted_at", "decided_at", "created_at", "updated_at",
            "drones", "attachments", "reviews",
        ]
        read_only_fields = [
            "id", "application_no", "applicant", "status", "conflict_level",
            "conflict_snapshot", "risk_score", "risk_level", "risk_factors",
            "alt_lower_agl", "alt_upper_agl", "uav_category",
            "materials_json", "precheck_json", "approval_route_json",
            "filing_no", "decision_note", "reviewer", "reviewer_name",
            "submitted_at", "decided_at", "created_at", "updated_at",
        ]

    def get_applicant_info(self, obj):
        user = obj.applicant
        if user is None:
            return None
        return {"id": user.pk, "username": user.username,
                "real_name": user.real_name, "role": user.role}

    def get_zone_info(self, obj):
        if obj.zone_id is None:
            return None
        return {"id": obj.zone_id, "code": obj.zone.code, "name": obj.zone.name}

    def get_deadline_hint(self, obj):
        """时限提醒：只从既有 precheck / route 快照读取，UTC 存储、本地展示。"""
        from compliance.rules import selfcheck_warnings
        precheck = obj.precheck_json or {}
        findings = precheck.get("findings") or []
        near = any(
            str(f.get("ruleId", "")).startswith("CMP-TIME")
            and f.get("level") == "WARN" for f in findings
            if isinstance(f, dict))
        warnings = selfcheck_warnings(deadline_near=near)
        return {
            "level": "WARN",
            "message": warnings[0]["message"] if warnings else "申报时限无异常提示",
            "legal_deadline": (precheck.get("computed") or {}).get("legalDeadline"),
        }

    def get_jurisdiction_hint(self, obj):
        """分级路径提示：读既有 approval_route_json，不改 route 计算。"""
        from compliance.rules import selfcheck_warnings
        route = obj.approval_route_json or {}
        path_name = route.get("pathName") or ""
        warnings = selfcheck_warnings(
            path_name=path_name,
            sla_working_days=route.get("slaWorkingDays"))
        return {
            "level": "WARN" if path_name else "INFO",
            "message": warnings[0]["message"] if warnings else "暂无分级路径建议",
            "path_name": path_name,
            "sla_working_days": route.get("slaWorkingDays"),
        }

    # ---- P07：selfcheck_warnings 另三条文案的 API 出口（FR-035/040）----
    # 只从实例现有字段/关联只读推导，不重跑规则、不写库、不产生 BLOCK。
    #文案逐字取自 rules.selfcheck_warnings()，避免与 C 会签表漂移。
    @staticmethod
    def _warn_or_info(condition, flag_key, message, **extra):
        from compliance.rules import selfcheck_warnings
        warnings = selfcheck_warnings(**{flag_key: bool(condition)})
        if warnings:
            w = warnings[0]
            return {"code": w["code"], "level": w["level"],
                    "message": w["message"], **extra}
        return {"code": None, "level": "INFO", "message": message, **extra}

    def get_declaration_hint(self, obj):
        """申报要素缺项自检（FR-035）：六项选填要素有空即提示，不阻断。"""
        missing = [f for f in self.DECLARATION_FIELDS
                   if not str(getattr(obj, f, "") or "").strip()]
        return self._warn_or_info(
            bool(missing), "missing_fields",
            "申报要素已填写完整", missing_fields=missing,
            filled_count=len(self.DECLARATION_FIELDS) - len(missing))

    def get_ground_safety_hint(self, obj):
        """地面安全自检（FR-040）：未勾选确认即提示，勾选不改预审结论。"""
        confirmed = bool(getattr(obj, "ground_safety_confirmed", False))
        return self._warn_or_info(
            not confirmed, "ground_safety_unconfirmed",
            "地面安全事项已确认", confirmed=confirmed)

    def get_attachment_hint(self, obj):
        """附件留档提示（FR-035/036）：有附件时提示仅留档、不参与预审。"""
        count = obj.attachments.count() if obj.pk else 0
        return self._warn_or_info(
            count > 0, "attachment_uploaded",
            "暂无上传附件，无需留档提示", attachment_count=count)

    def _effective(self, attrs, key):
        """局部更新时，未提交的字段回退到实例上的原值。"""
        if key in attrs:
            return attrs[key]
        return getattr(self.instance, key, None) if self.instance else None

    def validate(self, attrs):
        start = self._effective(attrs, "start_time")
        end = self._effective(attrs, "end_time")
        if start and end and end <= start:
            raise serializers.ValidationError(
                {"end_time": "结束时间必须晚于起飞时间"})

        altitude = self._effective(attrs, "max_altitude_m")
        if altitude is not None and altitude <= 0:
            raise serializers.ValidationError(
                {"max_altitude_m": "最高真高必须大于 0 米"})

        area = self._effective(attrs, "flight_area")
        center = self._effective(attrs, "center_point")
        radius = self._effective(attrs, "radius_m")
        has_area = area is not None
        has_circle = center is not None and (radius or 0) > 0
        if not has_area and not has_circle:
            raise serializers.ValidationError(
                {"flight_area": "需提供 flight_area，或同时提供 center_point 与 radius_m"})

        # FR-031 / K-16：drone_total 手填，但必须与各行架数合计一致（API 层不被绕过）。
        # 局部更新未提供 drones 时，用实例已存的机型行计算合计，避免误判。
        if "drones" in attrs:
            drones = attrs["drones"] or []
        elif self.instance is not None:
            drones = [{"quantity": d.quantity}
                      for d in self.instance.drones.all()]
        else:
            drones = []
        total = self._effective(attrs, "drone_total")
        if total is not None and drones:
            drone_sum = sum(int(d.get("quantity", 0) or 0) for d in drones)
            if int(total) != drone_sum:
                raise serializers.ValidationError(
                    {"drone_total": f"总架数 {total} 与机型行合计 {drone_sum} 不一致"})
        return attrs

    def create(self, validated_data):
        drones = validated_data.pop("drones", [])
        application = FlightApplication.objects.create(**validated_data)
        for item in drones:
            DroneInfo.objects.create(application=application, **item)
        return application

    def update(self, instance, validated_data):
        drones = validated_data.pop("drones", None)
        for key, value in validated_data.items():
            setattr(instance, key, value)
        instance.save()
        if drones is not None:
            # 草稿阶段的机型资料按提交内容全量替换
            instance.drones.all().delete()
            for item in drones:
                DroneInfo.objects.create(application=instance, **item)
        return instance
