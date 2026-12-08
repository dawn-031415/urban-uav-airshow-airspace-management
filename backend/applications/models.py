"""applications 应用：飞行申请、机型资料、附件与审核记录。"""
import json
import math

from django.conf import settings
from django.contrib.gis.db import models as gis_models
from django.db import models
from django.db.models import Q


class FlightApplication(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "草稿"
        SUBMITTED = "submitted", "待审核"
        APPROVED = "approved", "已批复"
        REJECTED = "rejected", "已驳回"
        RETURNED = "returned", "退回补充"
        CANCELLED = "cancelled", "已取消"
        EXPIRED = "expired", "已过期"

    class Purpose(models.TextChoices):
        PERFORMANCE = "performance", "商业表演"
        PUBLICITY = "publicity", "公益宣传"
        TRAINING = "training", "训练"
        OTHER = "other", "其他"

    # 草稿阶段不占用正式受理编号：PostgreSQL 下 unique 允许多个 NULL，
    # 提交时由 transition 生成 FA+日期+流水号后回填。
    application_no = models.CharField("受理编号", max_length=24, unique=True,
                                      null=True, blank=True)
    applicant = models.ForeignKey(settings.AUTH_USER_MODEL,
                                  on_delete=models.PROTECT,
                                  related_name="applications")
    title = models.CharField("表演名称", max_length=128)
    purpose = models.CharField("用途", max_length=16,
                               choices=Purpose.choices, default=Purpose.PERFORMANCE)
    description = models.TextField("活动内容", blank=True)
    zone = models.ForeignKey("airspace.AirspaceZone", null=True, blank=True,
                             on_delete=models.PROTECT, related_name="applications",
                             verbose_name="所属空域")
    flight_area = gis_models.MultiPolygonField("飞行区域", srid=4326,
                                               null=True, blank=True)
    center_point = gis_models.PointField("圆心", srid=4326,
                                         null=True, blank=True)
    radius_m = models.IntegerField("半径(米)", null=True, blank=True)
    start_time = models.DateTimeField("起飞时间")
    end_time = models.DateTimeField("结束时间")
    max_altitude_m = models.IntegerField("最高真高(米)")
    drone_total = models.IntegerField("无人机总架数", default=1)
    is_night = models.BooleanField("是否夜间飞行", default=False)
    expected_audience = models.IntegerField("预计观众人数", default=0,
                                           help_text="用于风险评分与材料核验，0 表示未采集")

    # ---- 参考 db.js 的 applications 列（在本项目字段之上补齐） ----
    organizer = models.CharField("主办 / 组织单位", max_length=200, blank=True)
    activity_type = models.CharField("活动类型", max_length=32, blank=True)
    takeoff_lng = models.FloatField("起降点经度", null=True, blank=True)
    takeoff_lat = models.FloatField("起降点纬度", null=True, blank=True)
    center_lng = models.FloatField("区域中心经度", null=True, blank=True)
    center_lat = models.FloatField("区域中心纬度", null=True, blank=True)
    alt_lower_m = models.IntegerField("最低真高(米)", default=0)
    takeoff_ground_elevation = models.FloatField("起降点地面高程(米)", default=0)
    terrain_elevation = models.FloatField("区域地形高程(米)", default=0)
    alt_lower_agl = models.FloatField("最低离地高 AGL(米)", null=True, blank=True)
    alt_upper_agl = models.FloatField("最高离地高 AGL(米)", null=True, blank=True)
    max_takeoff_weight_kg = models.FloatField("最大起飞重量(kg)", default=15)
    max_speed_ms = models.FloatField("最大飞行速度(m/s)", default=15)
    uav_category = models.CharField("无人机类别", max_length=32, blank=True)
    materials_json = models.JSONField("已核验材料编码", default=list, blank=True)
    precheck_json = models.JSONField("合规预审快照", null=True, blank=True)
    approval_route_json = models.JSONField("审批路径建议", null=True, blank=True)
    conditions_json = models.JSONField("批复附加条件", default=list, blank=True)
    filing_no = models.CharField("备案编号", max_length=64, unique=True,
                                 null=True, blank=True)
    decision_note = models.TextField("审核决定说明", blank=True)
    lock_expire_at = models.DateTimeField("审核锁定到期", null=True, blank=True)
    notes = models.TextField("备注", blank=True)
    # 12-04 申报要素选填字段（K-23/K-27）：均选填、不参与判定、不阻断提交、进入申报包
    takeoff_site = models.CharField("起降场地", max_length=200, blank=True)
    comm_contact = models.CharField("通信联络", max_length=200, blank=True)
    freq_band = models.CharField("频率带宽", max_length=100, blank=True)
    surveillance = models.CharField("监视保障", max_length=200, blank=True)
    emergency_plan = models.TextField("应急处置", blank=True)
    special_support = models.TextField("特殊保障", blank=True)
    ground_safety_confirmed = models.BooleanField("地面安全已线下确认", default=False)
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                 on_delete=models.PROTECT,
                                 related_name="decided_applications",
                                 verbose_name="审核人")
    reviewer_name = models.CharField("审核人姓名", max_length=64, blank=True)

    class RiskLevel(models.TextChoices):
        UNRATED = "unrated", "未评级"
        LOW = "low", "低"
        MEDIUM = "medium", "中"
        HIGH = "high", "高"
        CRITICAL = "critical", "极高"

    status = models.CharField("状态", max_length=16,
                              choices=Status.choices, default=Status.DRAFT)
    conflict_level = models.CharField("冲突级别", max_length=16, default="unchecked")
    conflict_snapshot = models.JSONField("冲突快照", null=True, blank=True)
    # 风险评分引擎输出（参考江西低空运行平台 riskScore 算法）
    risk_score = models.IntegerField("风险评分", null=True, blank=True)
    risk_level = models.CharField("风险等级", max_length=16,
                                 choices=RiskLevel.choices,
                                 default=RiskLevel.UNRATED)
    risk_factors = models.JSONField("风险因子明细", null=True, blank=True)
    submitted_at = models.DateTimeField("提交时间", null=True, blank=True)
    decided_at = models.DateTimeField("批复时间", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "applications_flightapplication"
        indexes = [
            models.Index(fields=["status", "start_time"]),
            models.Index(fields=["applicant", "-created_at"]),
            models.Index(fields=["start_time", "end_time"],
                         name="idx_app_time_window"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(end_time__gt=models.F("start_time")),
                                   name="ck_app_time_order"),
            models.CheckConstraint(condition=Q(max_altitude_m__gt=0),
                                   name="ck_app_altitude_positive"),
            models.CheckConstraint(
                condition=(Q(flight_area__isnull=False)
                       | (Q(center_point__isnull=False) & Q(radius_m__gt=0))),
                name="ck_app_area_required",
            ),
        ]

    def __str__(self):
        return f"{self.application_no} {self.title}"

    def as_reference_payload(self) -> dict:
        """把申请单转换为参考 rules.precheck() 接受的载荷。"""
        geom = None
        if self.flight_area is not None:
            geom = json.loads(self.flight_area.geojson)
        elif self.center_point is not None and self.radius_m:
            delta_lng = self.radius_m / (111_320 * max(0.1, math.cos(
                math.radians(self.center_point.y))))
            delta_lat = self.radius_m / 110_540
            x, y = self.center_point.x, self.center_point.y
            geom = {"type": "MultiPolygon", "coordinates": [[[
                [x - delta_lng, y - delta_lat], [x + delta_lng, y - delta_lat],
                [x + delta_lng, y + delta_lat], [x - delta_lng, y + delta_lat],
                [x - delta_lng, y - delta_lat],
            ]]]}

        heaviest_g = max((d.max_takeoff_weight_g or 0 for d in self.drones.all()),
                         default=0)
        center_lng = self.center_lng or (self.center_point.x if self.center_point else self.takeoff_lng)
        center_lat = self.center_lat or (self.center_point.y if self.center_point else self.takeoff_lat)
        return {
            "activityName": self.title,
            "organizer": self.organizer or self.applicant.real_name or "演示申请者",
            "activityType": self.activity_type or self.purpose,
            "geom": geom,
            "centerLng": center_lng,
            "centerLat": center_lat,
            "takeoffLng": self.takeoff_lng or center_lng,
            "takeoffLat": self.takeoff_lat or center_lat,
            "altLower": self.alt_lower_m,
            "altUpper": self.max_altitude_m,
            "takeoffGroundElevation": self.takeoff_ground_elevation,
            "terrainElevation": self.terrain_elevation,
            "formationCount": self.drone_total,
            "expectedAudience": self.expected_audience,
            "isNight": self.is_night,
            "startTime": self.start_time.isoformat(),
            "endTime": self.end_time.isoformat(),
            "uavCategory": self.uav_category,
            "maxTakeoffWeightKg": self.max_takeoff_weight_kg
                                  or (heaviest_g / 1000 if heaviest_g else 15),
            "maxSpeedMs": self.max_speed_ms,
            "materials": self.materials_json
                         or [a.category for a in self.attachments.all()],
            "notes": self.notes or self.description,
        }


class DroneInfo(models.Model):
    application = models.ForeignKey(FlightApplication, on_delete=models.CASCADE,
                                    related_name="drones")
    model_name = models.CharField("机型", max_length=64)
    quantity = models.IntegerField("架数", default=1)
    max_takeoff_weight_g = models.IntegerField("最大起飞重量(克)",
                                               null=True, blank=True)
    operator_name = models.CharField("操作员", max_length=50)
    operator_license_no = models.CharField("执照编号", max_length=32, blank=True)
    operator_phone = models.CharField("联系电话", max_length=20, blank=True)
    remark = models.CharField("备注", max_length=200, blank=True)

    class Meta:
        db_table = "applications_droneinfo"
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gt=0), name="ck_drone_qty")
        ]


class Attachment(models.Model):
    class Category(models.TextChoices):
        PLAN = "plan", "飞行计划书"
        LICENSE = "license", "执照"
        INSURANCE = "insurance", "保险"
        # FR-032：草稿态上传的申报附件，仅留档、不参与预审、不映射 M 编码（K-17/K-18）
        PILOT_LICENSE = "pilot_license", "飞行员资格证"
        UAV_LICENSE = "uav_license", "无人机许可证/适航证明"
        OTHER = "other", "其他"

    application = models.ForeignKey(FlightApplication, null=True, blank=True,
                                    on_delete=models.CASCADE,
                                    related_name="attachments")
    uploader = models.ForeignKey(settings.AUTH_USER_MODEL,
                                 on_delete=models.PROTECT)
    category = models.CharField("类别", max_length=16, choices=Category.choices)
    file = models.FileField("文件", upload_to="attachments/%Y/%m/")
    original_name = models.CharField("原始文件名", max_length=255)
    size_bytes = models.BigIntegerField("大小(字节)")
    mime_type = models.CharField("MIME", max_length=100, blank=True)
    sha256 = models.CharField("SHA-256", max_length=64, blank=True, default="")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "applications_attachment"

    @property
    def url(self) -> str:
        """下载统一经 API 流式返回（B-R01），不暴露本地 media 路径或对象直链。"""
        return f"/api/applications/{self.application_id}/attachments/{self.pk}/download/"


class ReviewRecord(models.Model):
    class Action(models.TextChoices):
        APPROVE = "approve", "批复"
        REJECT = "reject", "驳回"
        CONDITIONAL = "conditional", "附条件批复"
        RETURN = "return", "退回补充"

    application = models.ForeignKey(FlightApplication, on_delete=models.CASCADE,
                                    related_name="reviews")
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL,
                                 on_delete=models.PROTECT,
                                 related_name="reviews")
    action = models.CharField("动作", max_length=16, choices=Action.choices)
    opinion = models.TextField("审核意见")
    status_before = models.CharField("原状态", max_length=16)
    status_after = models.CharField("新状态", max_length=16)
    decided_at = models.DateTimeField("审核时间", auto_now_add=True)

    class Meta:
        db_table = "applications_reviewrecord"
        indexes = [models.Index(fields=["application", "decided_at"])]
        constraints = [
            models.CheckConstraint(
                condition=~Q(opinion=""), name="ck_review_opinion_required")
        ]


class CredentialInfo(models.Model):
    """常用证件信息（K-28）：轻量台账，仅回填文本，不校验有效期、不阻断提交。

    owner 隔离：申请者只能查看 / 维护自己的证件；引用时只把文本回填到申请，
    不绑定、不做资质校验。
    """
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                              related_name="credentials", verbose_name="归属账号")
    label = models.CharField("证件名称", max_length=64)
    credential_no = models.CharField("证号", max_length=64)
    valid_until = models.DateField("有效期至", null=True, blank=True)
    remark = models.CharField("备注", max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "applications_credentialinfo"
        indexes = [models.Index(fields=["owner", "-created_at"])]

    def __str__(self):
        return f"{self.label} · {self.credential_no}"
