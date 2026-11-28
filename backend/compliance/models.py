"""参考平台 ``src/db.js`` 中新增的 4 张业务表。

users / airspace_zones / applications / audit_logs 在本项目已有对应实现，
其缺失字段分别补在 accounts / airspace / applications / audit 应用中。
本模块落地：notifications、settings、material_files、terrain_samples。
"""
from django.conf import settings
from django.db import models
from django.utils import timezone

from .rules import DEFAULT_CONFIG


class Notification(models.Model):
    """站内通知（参考 notifications 表）。user 为空表示全员广播。"""

    class Level(models.TextChoices):
        INFO = "INFO", "通知"
        SUCCESS = "SUCCESS", "成功"
        WARN = "WARN", "提醒"
        ERROR = "ERROR", "告警"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                             on_delete=models.CASCADE, related_name="notifications",
                             verbose_name="接收人")
    title = models.CharField("标题", max_length=200)
    content = models.TextField("内容")
    level = models.CharField("级别", max_length=12, choices=Level.choices,
                             default=Level.INFO)
    read_at = models.DateTimeField("阅读时间", null=True, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "compliance_notification"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "read_at"],
                               name="idx_notify_user_read")]

    @property
    def is_read(self) -> bool:
        return self.read_at is not None

    def __str__(self):
        return f"[{self.level}] {self.title}"


class RuntimeSetting(models.Model):
    """运行时规则配置（参考 settings 表，value_json 可覆盖 DEFAULT_CONFIG）。"""

    key = models.CharField("配置键", max_length=64, primary_key=True)
    value_json = models.JSONField("配置值", default=dict)
    updated_at = models.DateTimeField("更新时间", auto_now=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True,
                                   blank=True, on_delete=models.SET_NULL,
                                   verbose_name="最后修改人")

    class Meta:
        db_table = "compliance_setting"

    @classmethod
    def runtime_config(cls) -> dict:
        """参考 db.js 的 readConfig()：DEFAULT_CONFIG 与库中 runtime 合并。"""
        row = cls.objects.filter(key="runtime").first()
        return {**DEFAULT_CONFIG, **(row.value_json if row else {})}

    @classmethod
    def thresholds(cls) -> dict:
        row = cls.objects.filter(key="uavThresholds").first()
        return row.value_json if row else {
            "microMaxKg": 0.25, "lightMaxKg": 4, "smallMaxKg": 15,
            "mediumMaxKg": 150, "note": "",
        }

    def __str__(self):
        return self.key


class MaterialFile(models.Model):
    """申报材料文件（参考 material_files 表，含 SHA-256 完整性校验）。"""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="material_files", verbose_name="上传人")
    code = models.CharField("材料编码 M01~M09", max_length=8)
    original_name = models.CharField("原始文件名", max_length=255)
    file = models.FileField("文件", upload_to="materials/%Y/%m/")
    mime_type = models.CharField("MIME", max_length=100, blank=True)
    size_bytes = models.BigIntegerField("大小(字节)", default=0)
    sha256 = models.CharField("SHA-256", max_length=64)
    created_at = models.DateTimeField("上传时间", auto_now_add=True)

    class Meta:
        db_table = "compliance_materialfile"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "code"],
                               name="idx_material_user_code")]

    @property
    def url(self) -> str:
        """下载统一经 API 流式返回（B2-02），不暴露本地 media 路径或存储桶直链。"""
        return f"/api/materials/{self.pk}/download/"

    def __str__(self):
        return f"{self.code} · {self.original_name}"


class TerrainSample(models.Model):
    """地形高程采样点（参考 terrain_samples 表，用于 AGL 换算 / 高程插值）。"""

    name = models.CharField("采样点名称", max_length=100, blank=True)
    lng = models.FloatField("经度")
    lat = models.FloatField("纬度")
    elevation_m = models.FloatField("高程(米)")
    source = models.CharField("数据来源", max_length=64,
                              default="SERVER_TERRAIN_SAMPLE")
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "compliance_terrainsample"
        indexes = [models.Index(fields=["lng", "lat"],
                               name="idx_terrain_location")]

    def __str__(self):
        return f"{self.name or self.pk} ({self.lng}, {self.lat}) {self.elevation_m}m"


def notify(user, title: str, content: str,
           level: str = Notification.Level.INFO) -> Notification:
    """业务动作统一入口（参考平台的通知写入点）。"""
    return Notification.objects.create(
        user=user, title=title, content=content, level=level)
