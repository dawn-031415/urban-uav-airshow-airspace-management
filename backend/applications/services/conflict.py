"""空域冲突检测服务层（规则 + PostGIS 空间算法）。

设计约定：
- check_conflicts 是纯读函数：只查询、不写库、不发通知，可独立单元测试；
- 结果通过 apply_check_result 写回申请单，便于测试与复用分离；
- 全部几何运算下推到 PostGIS（GIST 索引），不在 Python 侧做几何计算；
- 判定全程使用 WGS84，距离类判定通过 geography 强转获得米制单位。
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from django.db import connection
from django.db.models import Q
from django.utils import timezone

from applications.models import FlightApplication
from airspace.models import AirspaceZone, NoFlyZone


def _buffer_hits(area, now):
    """返回 (NoFlyZone, 距离米) 列表：申请区域与禁飞区距离小于其 buffer_m。

    ST_DWithin / ST_Distance 在 4326 下单位是“度”，必须转 geography 才是米。
    几何参数以 EWKB 字节传入，避免 psycopg3 无法直接适配 GEOSGeometry 对象。
    """
    hits = []
    for zf in NoFlyZone.objects.filter(is_active=True, buffer_m__gt=0):
        if not zf.active_at(now):
            continue
        with connection.cursor() as cur:
            cur.execute(
                "SELECT ST_Distance("
                "         ST_GeomFromEWKB(%s)::geography,"
                "         ST_GeomFromEWKB(%s)::geography) "
                "WHERE ST_DWithin("
                "         ST_GeomFromEWKB(%s)::geography,"
                "         ST_GeomFromEWKB(%s)::geography, %s)",
                [zf.boundary.ewkb, area.ewkb,
                 zf.boundary.ewkb, area.ewkb, zf.buffer_m],
            )
            row = cur.fetchone()
        if row and row[0] is not None:
            hits.append((zf, row[0]))
    return hits

RULE_VERSION = "v1"

BLOCKING = "blocking"
WARNING = "warning"
LEVEL_ORDER = {WARNING: 1, BLOCKING: 2}

# 单次申请时段上限与最短提前申报时间
MAX_DURATION = timedelta(hours=4)
MIN_LEAD_TIME = timedelta(hours=24)


@dataclass(frozen=True)
class ConflictItem:
    """单条命中结果，可完整还原判定依据。"""

    code: str            # C-01 ~ C-08
    level: str           # blocking | warning
    message: str
    ref_type: str        # nofly_zone | application | airspace_zone
    ref_id: int | None
    ref_name: str


@dataclass(frozen=True)
class ConflictResult:
    level: str = "none"
    items: tuple[ConflictItem, ...] = field(default_factory=tuple)
    checked_at: datetime | None = None

    @property
    def blocked(self) -> bool:
        return self.level == BLOCKING

    def to_snapshot(self) -> dict:
        """序列化为 JSON，写入 FlightApplication.conflict_snapshot。"""
        return {
            "level": self.level,
            "checked_at": self.checked_at.isoformat() if self.checked_at else None,
            "items": [asdict(i) for i in self.items],
            "rule_version": RULE_VERSION,
        }


def _area_of(application: FlightApplication):
    """返回可用于几何判定的区域，无区域时抛 ValueError。"""
    if application.flight_area is not None:
        return application.flight_area
    if application.center_point is not None and application.radius_m:
        # 兜底：圆心 + 半径转为缓冲区
        return application.center_point.buffer(application.radius_m / 111_320)
    raise ValueError("申请缺少飞行区域（flight_area 或 center_point + radius_m）")


def check_conflicts(application: FlightApplication, *,
                    exclude_self: bool = True) -> ConflictResult:
    now = timezone.now()
    area = _area_of(application)
    items: list[ConflictItem] = []

    # ---- C-01 禁飞区命中（阻断） ----
    for zf in NoFlyZone.objects.filter(is_active=True, boundary__intersects=area):
        if not zf.active_at(now):
            continue
        items.append(ConflictItem(
            code="C-01", level=BLOCKING,
            message=f"申请区域与禁飞区「{zf.name}」重叠",
            ref_type="nofly_zone", ref_id=zf.pk, ref_name=zf.name))

    # ---- C-07 缓冲区接近（提示） ----
    # 距离必须按米制判定：通过 geography 强转交给 PostGIS 计算
    for zf, _dist_m in _buffer_hits(area, now):
        if not any(i.ref_id == zf.pk for i in items):
            items.append(ConflictItem(
                code="C-07", level=WARNING,
                message=f"申请区域距禁飞区「{zf.name}」不足 {zf.buffer_m} 米",
                ref_type="nofly_zone", ref_id=zf.pk, ref_name=zf.name))

    # ---- C-02 时段与空间双重重叠（阻断）/ C-04 仅空间重叠（提示） ----
    base = (FlightApplication.objects
            .filter(status=FlightApplication.Status.APPROVED)
            .exclude(Q(flight_area__isnull=True)
                     & Q(center_point__isnull=True)))
    if exclude_self and application.pk:
        base = base.exclude(pk=application.pk)
    for other in base.filter(flight_area__intersects=area):
        time_overlap = (other.start_time < application.end_time
                        and other.end_time > application.start_time)
        if time_overlap:
            items.append(ConflictItem(
                code="C-02", level=BLOCKING,
                message=(f"与已批复申请 {other.application_no}「{other.title}」"
                         "时段和区域均重叠"),
                ref_type="application", ref_id=other.pk,
                ref_name=other.application_no))
        else:
            items.append(ConflictItem(
                code="C-04", level=WARNING,
                message=f"区域与已批复申请 {other.application_no} 重叠（时段不重叠）",
                ref_type="application", ref_id=other.pk,
                ref_name=other.application_no))

    # ---- C-03 仅时段重叠（提示） ----
    time_only = (base.filter(start_time__lt=application.end_time,
                             end_time__gt=application.start_time)
                 .exclude(flight_area__intersects=area))
    for other in time_only:
        items.append(ConflictItem(
            code="C-03", level=WARNING,
            message=f"时段与已批复申请 {other.application_no} 重叠（区域不重叠）",
            ref_type="application", ref_id=other.pk,
            ref_name=other.application_no))

    # ---- C-05 超出可飞空域（阻断） / C-06 高度超限（提示） ----
    zones = list(AirspaceZone.objects.filter(is_active=True, zone_type="free"))
    if zones:
        contained = next((z for z in zones if z.boundary.covers(area)), None)
        if contained is None:
            items.append(ConflictItem(
                code="C-05", level=BLOCKING,
                message="申请区域未完全落在任一可申请空域内",
                ref_type="airspace_zone", ref_id=None, ref_name="可申请空域"))
        else:
            if (application.zone_id and application.zone_id != contained.pk):
                application.zone = contained          # 自动归属，不判冲突
            if application.max_altitude_m > contained.max_altitude_m:
                items.append(ConflictItem(
                    code="C-06", level=WARNING,
                    message=(f"申请最高真高 {application.max_altitude_m} 米超过空域"
                             f"「{contained.name}」上限 {contained.max_altitude_m} 米"),
                    ref_type="airspace_zone", ref_id=contained.pk,
                    ref_name=contained.name))

    # ---- C-08 申报时限与时段长度（提示） ----
    if application.start_time - now < MIN_LEAD_TIME:
        items.append(ConflictItem(
            code="C-08", level=WARNING,
            message="距起飞不足 24 小时，请预留审核时间",
            ref_type="application", ref_id=None, ref_name="申报时限"))
    if application.end_time - application.start_time > MAX_DURATION:
        items.append(ConflictItem(
            code="C-08", level=WARNING,
            message="单次飞行时段超过 4 小时，请拆分申请",
            ref_type="application", ref_id=None, ref_name="时段长度"))

    level = "none"
    for it in items:
        if LEVEL_ORDER.get(it.level, 0) > LEVEL_ORDER.get(level, 0):
            level = it.level
    return ConflictResult(level=level, items=tuple(items), checked_at=now)


def apply_check_result(application: FlightApplication,
                       result: ConflictResult) -> None:
    """把检测结果写回申请单（不主动 save，由调用方决定落库时机）。"""
    application.conflict_level = result.level
    application.conflict_snapshot = result.to_snapshot()
