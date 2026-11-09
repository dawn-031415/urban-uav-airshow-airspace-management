"""applications 应用：飞行申请、机型资料、附件与审核记录。"""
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

    status = models.CharField("状态", max_length=16,
                              choices=Status.choices, default=Status.DRAFT)
    conflict_level = models.CharField("冲突级别", max_length=16, default="unchecked")
    conflict_snapshot = models.JSONField("冲突快照", null=True, blank=True)
    submitted_at = models.DateTimeField("提交时间", null=True, blank=True)
    decided_at = models.DateTimeField("批复时间", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "applications_flightapplication"
        indexes = [
            models.Index(fields=["status", "start_time"]),
            models.Index(fields=["applicant", "-created_at"]),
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
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "applications_attachment"


class ReviewRecord(models.Model):
    class Action(models.TextChoices):
        APPROVE = "approve", "批复"
        REJECT = "reject", "驳回"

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
