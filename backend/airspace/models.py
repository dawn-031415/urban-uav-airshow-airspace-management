"""airspace 应用：空域分区与禁飞区。

坐标系统一 WGS84（EPSG:4326）；GCJ-02 只在前端展示层转换，不落库。
"""
from django.contrib.gis.db import models


class AirspaceZone(models.Model):
    class ZoneType(models.TextChoices):
        FREE = "free", "可申请区"
        CONTROLLED = "controlled", "管控区"
        TEMPORARY = "temporary", "临时管制区"

    code = models.CharField("分区编号", max_length=32, unique=True)
    name = models.CharField("名称", max_length=100)
    zone_type = models.CharField("类型", max_length=16,
                                 choices=ZoneType.choices, default=ZoneType.FREE)
    boundary = models.MultiPolygonField("边界", srid=4326)
    min_altitude_m = models.IntegerField("最低真高(米)", default=0)
    max_altitude_m = models.IntegerField("最高真高(米)")
    is_active = models.BooleanField("启用", default=True)
    description = models.TextField("说明", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "airspace_airspacezone"
        indexes = [models.Index(fields=["is_active", "zone_type"])]

    def __str__(self):
        return f"{self.code} {self.name}"


class NoFlyZone(models.Model):
    class Category(models.TextChoices):
        AIRPORT = "airport", "机场净空"
        MILITARY = "military", "军事"
        GOVERNMENT = "government", "党政机关"
        CROWD = "crowd", "人群密集"
        OTHER = "other", "其他"

    name = models.CharField("名称", max_length=100)
    category = models.CharField("类别", max_length=16, choices=Category.choices)
    boundary = models.MultiPolygonField("边界", srid=4326)
    buffer_m = models.IntegerField("缓冲距离(米)", default=0)
    effective_from = models.DateTimeField("生效时间", null=True, blank=True)
    effective_to = models.DateTimeField("失效时间", null=True, blank=True)
    legal_basis = models.CharField("划定依据", max_length=200, blank=True)
    is_active = models.BooleanField("启用", default=True)
    remark = models.TextField("备注", blank=True)

    class Meta:
        db_table = "airspace_noflyzone"
        indexes = [models.Index(fields=["is_active", "category"])]

    def active_at(self, now):
        """该禁飞区在 now 时刻是否生效。"""
        if not self.is_active:
            return False
        if self.effective_from and now < self.effective_from:
            return False
        if self.effective_to and now > self.effective_to:
            return False
        return True

    def __str__(self):
        return self.name
