"""参考平台 ``src/geometry.js`` 的 Python 移植（纯函数，零 Django 依赖）。

覆盖参考源码中的全部几何能力：GeoJSON 归一化、点面关系、外接矩形、
球面近似面积、扫描线求多边形相交面积、边界相交、质心 / 距离、
时间区间与高度区间重叠、按严格度筛选空域、无人机分类。

坐标约定：全部为 WGS84 经纬度（度）；面积用等距圆柱投影近似为平方米。

注：PDF 的文本层丢失了中文字符串字面量，本模块中 ``ZONE_LABELS`` 与
``classify_uav`` 的类别名按规则语义补全，其余常量 / 阈值 / 算法与源码一致。
"""
from __future__ import annotations

import math
from datetime import datetime, timezone as _tz
from typing import Any, Iterable, Sequence

EARTH_RADIUS_M = 6_371_008.8

# 参考 geometry.js：严格度越高越敏感
STRICTNESS = {
    "SUITABLE": 0,       # 适飞区
    "PERFORMANCE": 1,    # 表演区
    "RESTRICTED": 2,     # 限制区
    "CONTROLLED": 3,     # 管控区
    "TEMP_CONTROL": 4,   # 临时管制区
    "NO_FLY": 5,         # 禁飞区
}

ZONE_LABELS = {
    "SUITABLE": "适飞空域",
    "PERFORMANCE": "表演空域",
    "RESTRICTED": "限制空域",
    "CONTROLLED": "管控空域",
    "TEMP_CONTROL": "临时管制空域",
    "NO_FLY": "禁飞空域",
}

# 本项目既有 zone_type 取值 -> 参考平台 zone_type 取值（严格度对齐）
LEGACY_ZONE_TYPE_MAP = {
    "free": "SUITABLE",
    "performance": "PERFORMANCE",
    "restricted": "RESTRICTED",
    "controlled": "CONTROLLED",
    "temporary": "TEMP_CONTROL",
    "no_fly": "NO_FLY",
}


def rectangle(lng: float, lat: float, width_lng: float = 0.012,
              height_lat: float = 0.008) -> dict:
    """以 (lng, lat) 为中心生成闭合的 Polygon（参考 rectangle()）。"""
    half_lng = width_lng / 2
    half_lat = height_lat / 2
    return {
        "type": "Polygon",
        "coordinates": [[
            [lng - half_lng, lat - half_lat],
            [lng + half_lng, lat - half_lat],
            [lng + half_lng, lat + half_lat],
            [lng - half_lng, lat + half_lat],
            [lng - half_lng, lat - half_lat],
        ]],
    }


def normalize_geometry(geometry: dict | None) -> dict:
    """仅接受合法 Polygon / MultiPolygon（参考 normalizeGeometry()）。"""
    if not geometry or geometry.get("type") not in ("Polygon", "MultiPolygon"):
        raise ValueError("仅支持 GeoJSON Polygon 或 MultiPolygon")
    if geometry["type"] == "Polygon":
        ring = (geometry.get("coordinates") or [None])[0]
        if not isinstance(ring, list) or len(ring) < 4:
            raise ValueError("Polygon 外环至少需要 4 个顶点")
        return geometry
    coords = geometry.get("coordinates")
    if not isinstance(coords, list) or not coords:
        raise ValueError("MultiPolygon 不能为空")
    return geometry


def polygons_of(geometry: dict | None) -> list:
    if not geometry:
        return []
    if geometry.get("type") == "Polygon":
        return [geometry.get("coordinates") or []]
    if geometry.get("type") == "MultiPolygon":
        return geometry.get("coordinates") or []
    return []


def outer_rings(geometry: dict | None) -> list:
    return [poly[0] for poly in polygons_of(geometry) if poly and poly[0]]


def point_in_ring(lng: float, lat: float, ring: Sequence) -> bool:
    """射线法 + 边界判定（参考 pointInRing()）。"""
    inside = False
    n = len(ring)
    if not n:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        on_boundary = (
            (xi == lng and yi == lat)
            or (yi == yj and lat == yi and min(xi, xj) <= lng <= max(xi, xj))
            or (xi == xj and lng == xi and min(yi, yj) <= lat <= max(yi, yj))
        )
        if on_boundary:
            return True
        crosses = (yi > lat) != (yj > lat)
        if crosses and lng < ((xj - xi) * (lat - yi)) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def point_in_geometry(lng: float, lat: float, geometry: dict) -> bool:
    """点落在任一多边形内且不在其洞内（参考 pointInGeometry()）。"""
    for polygon in polygons_of(geometry):
        if not polygon or not point_in_ring(lng, lat, polygon[0]):
            continue
        if any(point_in_ring(lng, lat, hole) for hole in polygon[1:]):
            continue
        return True
    return False


def geometry_points(geometry: dict) -> list:
    return [point for ring in outer_rings(geometry) for point in ring]


def bbox_of_geometry(geometry: dict) -> dict | None:
    points = geometry_points(geometry)
    if not points:
        return None
    box = {"minLng": math.inf, "minLat": math.inf,
           "maxLng": -math.inf, "maxLat": -math.inf}
    for lng, lat in points:
        box["minLng"] = min(box["minLng"], lng)
        box["minLat"] = min(box["minLat"], lat)
        box["maxLng"] = max(box["maxLng"], lng)
        box["maxLat"] = max(box["maxLat"], lat)
    return box


def bbox_intersection(a: dict | None, b: dict | None) -> dict | None:
    if not a or not b:
        return None
    overlap = {
        "minLng": max(a["minLng"], b["minLng"]),
        "minLat": max(a["minLat"], b["minLat"]),
        "maxLng": min(a["maxLng"], b["maxLng"]),
        "maxLat": min(a["maxLat"], b["maxLat"]),
    }
    if overlap["maxLng"] <= overlap["minLng"] or overlap["maxLat"] <= overlap["minLat"]:
        return None
    return overlap


def project_area_m2(ring: Sequence, origin_lat: float) -> float:
    """等距圆柱投影下的鞋带公式面积（参考 projectAreaM2()）。"""
    if not ring or len(ring) < 3:
        return 0.0
    lat_rad = origin_lat * math.pi / 180
    lon_scale = (math.pi / 180) * EARTH_RADIUS_M * math.cos(lat_rad)
    lat_scale = (math.pi / 180) * EARTH_RADIUS_M
    area = 0.0
    for i in range(len(ring)):
        x1, y1 = ring[i][0], ring[i][1]
        x2, y2 = ring[(i + 1) % len(ring)][0], ring[(i + 1) % len(ring)][1]
        area += x1 * lon_scale * (y2 * lat_scale) - x2 * lon_scale * (y1 * lat_scale)
    return abs(area / 2)


def geometry_area_m2(geometry: dict) -> float:
    rings = outer_rings(geometry)
    if not rings:
        return 0.0
    lat = float(rings[0][0][1] or 0)
    return sum(project_area_m2(ring, lat) for ring in rings)


def bbox_overlap_area_m2(a: dict, b: dict) -> float:
    intersection = bbox_intersection(a, b)
    if not intersection:
        return 0.0
    ring = [
        [intersection["minLng"], intersection["minLat"]],
        [intersection["maxLng"], intersection["minLat"]],
        [intersection["maxLng"], intersection["maxLat"]],
        [intersection["minLng"], intersection["maxLat"]],
    ]
    return project_area_m2(ring, (intersection["minLat"] + intersection["maxLat"]) / 2)


def centroid_of_geometry(geometry: dict) -> dict:
    """参考实现取所有外环顶点的算术平均（不是面积质心）。"""
    points = geometry_points(geometry)
    if not points:
        return {"lng": 0.0, "lat": 0.0}
    return {
        "lng": sum(p[0] for p in points) / len(points),
        "lat": sum(p[1] for p in points) / len(points),
    }


def distance_meters(a: dict, b: dict) -> float:
    """Haversine 球面距离（参考 distanceMeters()）。"""
    lat1 = a["lat"] * math.pi / 180
    lat2 = b["lat"] * math.pi / 180
    d_lat = lat2 - lat1
    d_lng = (b["lng"] - a["lng"]) * math.pi / 180
    h = (math.sin(d_lat / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin(d_lng / 2) ** 2)
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(h))


def ring_to_planar(ring: Sequence, origin_lat: float) -> list:
    lon_scale = (math.pi / 180) * EARTH_RADIUS_M * math.cos(origin_lat * math.pi / 180)
    lat_scale = (math.pi / 180) * EARTH_RADIUS_M
    return [[point[0] * lon_scale, point[1] * lat_scale] for point in ring]


def x_section_intervals(ring: Sequence, x: float) -> list:
    """扫描线 x 与多边形相交的 y 区间（参考 xSectionIntervals()）。"""
    intersections = []
    for i in range(len(ring) - 1):
        x1, y1 = ring[i][0], ring[i][1]
        x2, y2 = ring[i + 1][0], ring[i + 1][1]
        if x1 == x2:
            continue
        if (x1 <= x < x2) or (x2 <= x < x1):
            intersections.append(y1 + ((x - x1) * (y2 - y1)) / (x2 - x1))
    intersections.sort()
    return [[intersections[i], intersections[i + 1]]
            for i in range(0, len(intersections) - 1, 2)]


def polygon_intersection_area_m2(ring_a: Sequence, ring_b: Sequence,
                                 origin_lat: float) -> float:
    """扫描线求两个环的重叠面积（参考 polygonIntersectionAreaM2()）。"""
    a = ring_to_planar(ring_a, origin_lat)
    b = ring_to_planar(ring_b, origin_lat)
    xs = sorted({point[0] for point in a[:-1]} | {point[0] for point in b[:-1]})
    area = 0.0
    for i in range(len(xs) - 1):
        left, right = xs[i], xs[i + 1]
        if right - left < 1e-8:
            continue
        mid = (left + right) / 2
        intervals_a = x_section_intervals(a, mid)
        intervals_b = x_section_intervals(b, mid)
        for a_low, a_high in intervals_a:
            for b_low, b_high in intervals_b:
                overlap = min(a_high, b_high) - max(a_low, b_low)
                if overlap > 0:
                    area += overlap * (right - left)
    return area


def orientation(a, b, c) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def on_segment(a, b, c) -> bool:
    return (min(a[0], c[0]) - 1e-9 <= b[0] <= max(a[0], c[0]) + 1e-9
            and min(a[1], c[1]) - 1e-9 <= b[1] <= max(a[1], c[1]) + 1e-9)


def segments_intersect(a, b, c, d) -> bool:
    o1, o2 = orientation(a, b, c), orientation(a, b, d)
    o3, o4 = orientation(c, d, a), orientation(c, d, b)
    if ((o1 > 0 > o2) or (o1 < 0 < o2)) and ((o3 > 0 > o4) or (o3 < 0 < o4)):
        return True
    if abs(o1) < 1e-9 and on_segment(a, c, b):
        return True
    if abs(o2) < 1e-9 and on_segment(a, d, b):
        return True
    if abs(o3) < 1e-9 and on_segment(c, a, d):
        return True
    if abs(o4) < 1e-9 and on_segment(c, b, d):
        return True
    return False


def boundaries_intersect(a: Sequence, b: Sequence) -> bool:
    for i in range(len(a) - 1):
        for j in range(len(b) - 1):
            if segments_intersect(a[i], a[i + 1], b[j], b[j + 1]):
                return True
    return False


def intersects(a: dict, b: dict) -> dict:
    """两个 GeoJSON 面是否相交及重叠面积（参考 intersects()）。"""
    box_a, box_b = bbox_of_geometry(a), bbox_of_geometry(b)
    overlap = bbox_intersection(box_a, box_b)
    if not overlap:
        return {"intersects": False, "areaM2": 0.0, "overlapRatio": 0.0,
                "touchOnly": False}
    area_a, area_b = geometry_area_m2(a), geometry_area_m2(b)
    origin_lat = (max(box_a["minLat"], box_b["minLat"])
                  + min(box_a["maxLat"], box_b["maxLat"])) / 2
    area_m2 = 0.0
    touch_only = False
    for ring_a in outer_rings(a):
        for ring_b in outer_rings(b):
            area_m2 += polygon_intersection_area_m2(ring_a, ring_b, origin_lat)
            if not touch_only:
                planar_a = ring_to_planar(ring_a, origin_lat)
                planar_b = ring_to_planar(ring_b, origin_lat)
                touch_only = boundaries_intersect(planar_a, planar_b)
    has_intersection = area_m2 > 1e-6 or touch_only
    return {
        "intersects": has_intersection,
        "areaM2": area_m2,
        "overlapRatio": min(1.0, area_m2 / max(1.0, min(area_a, area_b))),
        "touchOnly": bool(has_intersection and area_m2 <= 1e-6),
    }


def _ring_bbox(ring: Sequence) -> dict | None:
    """单个外环的 WGS84 外接框；空环返回 None。"""
    if not ring:
        return None
    lngs = [point[0] for point in ring]
    lats = [point[1] for point in ring]
    return {"minLng": min(lngs), "maxLng": max(lngs),
            "minLat": min(lats), "maxLat": max(lats)}


def intersects_any(a: dict, b: dict) -> bool:
    """只判定两个 GeoJSON 面是否相交，命中即提前返回。

    与 ``intersects(a, b)["intersects"]`` 语义一致，但不累计完整重叠面积：
    逐对外环先做外接框预筛，面积超过 1e-6 或边界相交即返回 True。
    用于只需布尔结果的空域筛选 / 时段容量候选集，避免大量多边形部件的全量裁剪。
    """
    box_a, box_b = bbox_of_geometry(a), bbox_of_geometry(b)
    if not bbox_intersection(box_a, box_b):
        return False
    origin_lat = (max(box_a["minLat"], box_b["minLat"])
                  + min(box_a["maxLat"], box_b["maxLat"])) / 2
    area_m2 = 0.0
    rings_b = outer_rings(b)
    for ring_a in outer_rings(a):
        bbox_a = _ring_bbox(ring_a)
        for ring_b in rings_b:
            if not bbox_intersection(bbox_a, _ring_bbox(ring_b)):
                continue
            area_m2 += polygon_intersection_area_m2(ring_a, ring_b, origin_lat)
            if area_m2 > 1e-6:
                return True
            if boundaries_intersect(ring_to_planar(ring_a, origin_lat),
                                    ring_to_planar(ring_b, origin_lat)):
                return True
    return False


def _as_dt(value) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=_tz.utc)
    if isinstance(value, str):
        text = value.strip().replace("Z", "+00:00")
        parsed = datetime.fromisoformat(text)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=_tz.utc)
    raise ValueError(f"无法解析时间：{value!r}")


def interval_overlap(a_start, a_end, b_start, b_end,
                     buffer_minutes: float = 0) -> dict:
    """时间区间重叠（参考 intervalOverlap()），buffer 为双向安全缓冲分钟。"""
    buffer_ms = buffer_minutes * 60_000
    a_start_ms = _as_dt(a_start).timestamp() * 1000
    a_end_ms = _as_dt(a_end).timestamp() * 1000
    b_start_ms = _as_dt(b_start).timestamp() * 1000
    b_end_ms = _as_dt(b_end).timestamp() * 1000
    start_ms = max(a_start_ms, b_start_ms - buffer_ms)
    end_ms = min(a_end_ms, b_end_ms + buffer_ms)
    return {"overlaps": start_ms < end_ms,
            "overlapMinutes": max(0.0, (end_ms - start_ms) / 60_000)}


def numeric_interval_overlap(a_low: float, a_high: float, b_low: float,
                             b_high: float, buffer: float = 0) -> dict:
    """数值区间（高度）重叠（参考 numericIntervalOverlap()）。"""
    overlap = min(a_high, b_high + buffer) - max(a_low, b_low - buffer)
    return {"overlaps": overlap > 0, "overlapMeters": max(0.0, overlap)}


def altitude_overlaps(zone: dict, altitude_range: dict | None) -> bool:
    if not altitude_range:
        return True
    lower = float(zone.get("alt_lower") or 0)
    upper = float(zone.get("alt_upper") if zone.get("alt_upper") is not None else math.inf)
    return min(upper, altitude_range["upper"]) >= max(lower, altitude_range["lower"])


def _zone_effective(zone: dict, at: datetime) -> bool:
    start = zone.get("effective_from")
    end = zone.get("effective_to")
    if start and _as_dt(start) > at:
        return False
    if end and _as_dt(end) < at:
        return False
    return True


def zone_at_point(zones: Iterable[dict], lng: float, lat: float,
                  at: datetime | None = None,
                  altitude_range: dict | None = None) -> list:
    """命中某点的空域，按严格度降序（参考 zoneAtPoint()）。"""
    at = at or datetime.now(_tz.utc)
    matched = [z for z in zones
               if _zone_effective(z, at)
               and altitude_overlaps(z, altitude_range)
               and point_in_geometry(lng, lat, z.get("geometry") or {})]
    return sorted(matched, key=lambda z: -(z.get("strictness") or 0))


def intersecting_zones(zones: Iterable[dict], geometry: dict,
                       at: datetime | None = None,
                       altitude_range: dict | None = None) -> list:
    """与申请区域相交的空域，按严格度降序（参考 intersectingZones()）。"""
    at = at or datetime.now(_tz.utc)
    matched = [z for z in zones
               if _zone_effective(z, at)
               and altitude_overlaps(z, altitude_range)
               and intersects_any(geometry, z.get("geometry") or {})]
    return sorted(matched, key=lambda z: -(z.get("strictness") or 0))


def classify_uav(payload: dict) -> str:
    """按最大起飞重量归类（参考 classifyUav()，阈值 0.25 / 4 / 15 / 150 kg）。"""
    weight = float(payload.get("maxTakeoffWeightKg") or payload.get("emptyWeightKg") or 0)
    if weight > 150:
        return "大型"
    if weight > 15:
        return "中型"
    if weight > 4:
        return "小型"
    if weight > 0.25:
        return "轻型"
    return "微型"


def needs_special_approval(payload: dict, max_altitude_agl: float = 0) -> bool:
    """参考 classifyUav() 中的附加判定：AGL > 120m 或速度 > 100m/s。"""
    return (float(max_altitude_agl or 0) > 120
            or float(payload.get("maxSpeedMs") or 0) > 100)


__all__ = [
    "EARTH_RADIUS_M", "STRICTNESS", "ZONE_LABELS", "LEGACY_ZONE_TYPE_MAP",
    "rectangle", "normalize_geometry", "polygons_of", "outer_rings",
    "point_in_ring", "point_in_geometry", "geometry_points",
    "bbox_of_geometry", "bbox_intersection", "project_area_m2",
    "geometry_area_m2", "bbox_overlap_area_m2", "centroid_of_geometry",
    "distance_meters", "ring_to_planar", "x_section_intervals",
    "polygon_intersection_area_m2", "orientation", "on_segment",
    "segments_intersect", "boundaries_intersect", "intersects", "intersects_any",
    "interval_overlap", "numeric_interval_overlap", "altitude_overlaps",
    "zone_at_point", "intersecting_zones", "classify_uav",
    "needs_special_approval",
]
