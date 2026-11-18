"""airspace 应用：空域分区与禁飞区。

坐标系统一 WGS84（EPSG:4326）；GCJ-02 只在前端展示层转换，不落库。

参考《江西省一体化低空运行管理服务平台》src/db.js 的 airspace_zones 表，
补齐六级空域分级（strictness 0~5）、容量、生效期、规则文本、来源、
颜色与版本字段。旧取值 free / controlled / temporary 全部保留以兼容
既有数据与前端，新增 performance / restricted / no_fly 凑齐六级。
"""
import json

from django.contrib.gis.db import models

# 与 compliance.geometry.LEGACY_ZONE_TYPE_MAP 保持一致（此处避免循环导入）
REFERENCE_ZONE_TYPES = {
    "free": "SUITABLE",
    "performance": "PERFORMANCE",
    "restricted": "RESTRICTED",
    "controlled": "CONTROLLED",
    "temporary": "TEMP_CONTROL",
    "no_fly": "NO_FLY",
}
REFERENCE_STRICTNESS = {
    "SUITABLE": 0, "PERFORMANCE": 1, "RESTRICTED": 2,
    "CONTROLLED": 3, "TEMP_CONTROL": 4, "NO_FLY": 5,
}
REFERENCE_COLORS = {
    "free": "#54a37f", "performance": "#5d82d9", "restricted": "#9c73c9",
    "controlled": "#e28b4b", "temporary": "#d39455", "no_fly": "#ce5b5b",
}


class AirspaceZone(models.Model):
    class ZoneType(models.TextChoices):
        FREE = "free", "适飞区（可申请）"
        PERFORMANCE = "performance", "表演区"
        RESTRICTED = "restricted", "限制区"
        CONTROLLED = "controlled", "管控区"
        TEMPORARY = "temporary", "临时管制区"
        NO_FLY = "no_fly", "禁飞区"

    code = models.CharField("分区编号", max_length=32, unique=True)
    name = models.CharField("名称", max_length=100)
    zone_type = models.CharField("类型", max_length=16,
                                 choices=ZoneType.choices, default=ZoneType.FREE)
    boundary = models.MultiPolygonField("边界", srid=4326)
    min_altitude_m = models.IntegerField("最低真高(米)", default=0)
    max_altitude_m = models.IntegerField("最高真高(米)")
    # ---- 参考平台 airspace_zones 列 ----
    strictness = models.IntegerField("空域严格度 0~5", default=0)
    capacity = models.IntegerField("同时段容量", default=2)
    effective_from = models.DateTimeField("生效时间", null=True, blank=True)
    effective_to = models.DateTimeField("失效时间", null=True, blank=True)
    rule_text = models.TextField("管制规则说明", blank=True)
    source = models.CharField("划定来源", max_length=200, blank=True)
    color = models.CharField("图层颜色", max_length=16, default="#54a37f")
    version = models.CharField("数据版本", max_length=32,
                               default="jx-2026.11.07-r2")
    is_active = models.BooleanField("启用", default=True)
    description = models.TextField("说明", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "airspace_airspacezone"
        indexes = [
            models.Index(fields=["is_active", "zone_type"]),
            models.Index(fields=["effective_from", "effective_to"],
                         name="idx_zone_effective"),
        ]

    def reference_type(self) -> str:
        return REFERENCE_ZONE_TYPES.get(self.zone_type, "SUITABLE")

    def save(self, *args, **kwargs):
        # strictness / color 未显式指定时按 zone_type 推导，避免手工录入漏填
        if not self.strictness:
            self.strictness = REFERENCE_STRICTNESS[self.reference_type()]
        if self.color == "#54a37f" and self.zone_type != self.ZoneType.FREE:
            self.color = REFERENCE_COLORS.get(self.zone_type, self.color)
        super().save(*args, **kwargs)

    def as_reference_dict(self) -> dict:
        """转换为参考平台 readZones() 的结构，供规则引擎消费。"""
        return {
            "id": self.pk,
            "zone_code": self.code,
            "name": self.name,
            "zone_type": self.reference_type(),
            "legacy_zone_type": self.zone_type,
            "strictness": self.strictness,
            "geometry": json.loads(self.boundary.geojson) if self.boundary else None,
            "alt_lower": self.min_altitude_m,
            "alt_upper": self.max_altitude_m,
            "capacity": self.capacity,
            "effective_from": self.effective_from.isoformat() if self.effective_from else None,
            "effective_to": self.effective_to.isoformat() if self.effective_to else None,
            "rule_text": self.rule_text or self.description,
            "source": self.source,
            "color": self.color,
            "version": self.version,
        }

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

    def as_reference_dict(self) -> dict:
        """禁飞区映射为严格度 5 的参考空域（CMP-ZONE-002 判定依据）。"""
        return {
            "id": f"nofly-{self.pk}",
            "zone_code": f"NF-{self.pk:04d}",
            "name": self.name,
            "zone_type": "NO_FLY",
            "legacy_zone_type": "no_fly",
            "strictness": 5,
            "geometry": json.loads(self.boundary.geojson) if self.boundary else None,
            "alt_lower": 0,
            "alt_upper": 500,
            "capacity": 0,
            "effective_from": self.effective_from.isoformat() if self.effective_from else None,
            "effective_to": self.effective_to.isoformat() if self.effective_to else None,
            "rule_text": self.legal_basis or self.remark,
            "source": self.get_category_display(),
            "color": "#ce5b5b",
            "version": self.category,
        }

    def __str__(self):
        return self.name
