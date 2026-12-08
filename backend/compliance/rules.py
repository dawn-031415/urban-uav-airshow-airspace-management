"""参考平台 ``src/rules.js`` 的 Python 移植（纯函数，零 Django 依赖）。

实现参考源码中的：MATERIALS / RISK_WEIGHTS / DEFAULT_CONFIG、
legalDeadlineForStart、normalizeApplication、computeHeight、riskScore、
requiredMaterialCodes、recommendationForRisk、buildFinding 与 precheck
（CMP-ZONE / CMP-ALT / CMP-TIME / CMP-SCALE / CMP-MAT / CMP-UAV 全套判定）。

注：PDF 的文本层丢失了全部中文字符串字面量。规则 ID、级别、阈值、
公式与算法按源码逐行还原；材料名称、标签、法律依据与建议文案按
规则语义补全，并在 ``REFERENCE_TEXT_GAP`` 中标注，便于后续校对。
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone as _tz
from typing import Any, Iterable

from . import geometry as geo

REFERENCE_TEXT_GAP = (
    "PDF 源程序前 30 页的中文字符串在文本层丢失，MATERIALS 名称、"
    "ZONE_LABELS、部门名称与 legalBasis / advice 文案按规则语义补全。"
)

# ---- 材料清单：MUST 必备 / CONDITIONAL 条件触发（参考 MATERIALS） ----
MATERIALS = {
    "M01": {"code": "M01", "name": "飞行活动申请书", "level": "MUST"},
    "M02": {"code": "M02", "name": "驾驶员执照与资质证明", "level": "MUST"},
    "M03": {"code": "M03", "name": "无人驾驶航空器实名登记/适航证明", "level": "MUST"},
    "M04": {"code": "M04", "name": "第三者责任保险凭证", "level": "MUST"},
    "M05": {"code": "M05", "name": "空域使用申请表", "level": "MUST"},
    "M06": {"code": "M06", "name": "安全保卫方案", "level": "CONDITIONAL"},
    "M07": {"code": "M07", "name": "夜间飞行专项方案", "level": "CONDITIONAL"},
    "M08": {"code": "M08", "name": "空域协调/管制申请材料", "level": "CONDITIONAL"},
    "M09": {"code": "M09", "name": "大型群众性活动公安报备", "level": "CONDITIONAL"},
}

# ---- 风险因子权重（参考 RISK_WEIGHTS） ----
RISK_WEIGHTS = {
    "scale": 0.3,
    "audience": 0.3,
    "altitude": 0.15,
    "night": 0.15,
    "sensitivity": 0.1,
}

# ---- 运行时默认配置（参考 DEFAULT_CONFIG，键名保持 camelCase） ----
DEFAULT_CONFIG = {
    "timeSlotMinutes": 15,
    "slotSoftLockMinutes": 30,
    "timeSafetyBufferMinutes": 30,
    "verticalSafetyBufferMeters": 30,
    "legalLeadHours": 24,
    "legalCutoffHour": 12,
    "recommendedLeadWorkingDays": [7, 15],
    "highRiskThreshold": 70,
    "mediumRiskThreshold": 45,
    "maxFormationCount": 1500,
    "maxAudience": 50000,
    "materialLimitMb": 20,
}

# 预检规则元数据（供前端 /api/rules/ 展示，ruleId 与源码一致）
RULE_CATALOG = [
    {"ruleId": "CMP-ZONE-001", "category": "zone", "title": "未匹配到任何有效空域"},
    {"ruleId": "CMP-ZONE-002", "category": "zone", "title": "申请区域涉及禁飞空域"},
    {"ruleId": "CMP-ZONE-003", "category": "zone", "title": "申请区域涉及临时管制空域"},
    {"ruleId": "CMP-ZONE-004", "category": "zone", "title": "申请区域涉及管控空域"},
    {"ruleId": "CMP-ZONE-005", "category": "zone", "title": "空域条件符合"},
    {"ruleId": "CMP-ALT-001", "category": "altitude", "title": "高度区间非法"},
    {"ruleId": "CMP-ALT-002", "category": "altitude", "title": "超过 120 米真高 VLOS 上限"},
    {"ruleId": "CMP-ALT-003", "category": "altitude", "title": "高度符合 VLOS 要求"},
    {"ruleId": "CMP-TIME-001", "category": "time", "title": "已过法定申报截止时间"},
    {"ruleId": "CMP-TIME-002", "category": "time", "title": "提前申报量不足"},
    {"ruleId": "CMP-TIME-003", "category": "time", "title": "申报提前量充足"},
    {"ruleId": "CMP-SCALE-001", "category": "scale", "title": "编队规模超过上限"},
    {"ruleId": "CMP-SCALE-002", "category": "scale", "title": "编队规模合规"},
    {"ruleId": "CMP-MAT-001", "category": "material", "title": "必备材料缺失"},
    {"ruleId": "CMP-MAT-002", "category": "material", "title": "材料清单齐备"},
    {"ruleId": "CMP-UAV-001", "category": "uav", "title": "无人机类别推断"},
]

PASS, WARN, BLOCK = "PASS", "WARN", "BLOCK"


def _as_dt(value) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=_tz.utc)
    if isinstance(value, str):
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=_tz.utc)
    raise ValueError(f"无法解析时间：{value!r}")


def _iso(dt: datetime) -> str:
    return dt.astimezone(_tz.utc).isoformat().replace("+00:00", "Z")


def _pick(body: dict, camel: str, snake: str | None = None, default=None):
    """同时接受参考平台的 camelCase 与本项目的 snake_case 字段。"""
    if camel in body and body[camel] is not None:
        return body[camel]
    if snake and body.get(snake) is not None:
        return body[snake]
    return default


def legal_deadline_for_start(start_value,
                             cutoff_hour: int = DEFAULT_CONFIG["legalCutoffHour"]) -> str:
    """起飞前 1 日 12:00（本地时区）为法定申报截止（参考 legalDeadlineForStart）。"""
    try:
        from django.utils import timezone as dj_tz  # 纯 Python 环境下降级为 UTC
        local = dj_tz.localtime(_as_dt(start_value))
        deadline = (local - timedelta(days=1)).replace(
            hour=cutoff_hour, minute=0, second=0, microsecond=0)
        return _iso(deadline)
    except Exception:
        dt = _as_dt(start_value) - timedelta(days=1)
        return _iso(dt.replace(hour=cutoff_hour, minute=0, second=0, microsecond=0))


def parse_date(value, field_name: str) -> datetime:
    try:
        return _as_dt(value)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"{field_name} 不是合法时间") from exc


def number_in_range(value, minimum: float, maximum: float, label: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} 必须是数字") from exc
    if not (minimum <= number <= maximum):
        raise ValueError(f"{label} 必须在 {minimum} 至 {maximum} 之间")
    return number


def normalize_application(body: dict) -> dict:
    """校验并归一化申请载荷（参考 normalizeApplication()）。"""
    body = body or {}
    center_lng = float(_pick(body, "centerLng", "center_lng", 115.855)
                       or _pick(body, "takeoffLng", "takeoff_lng", 115.855))
    center_lat = float(_pick(body, "centerLat", "center_lat", 28.685)
                       or _pick(body, "takeoffLat", "takeoff_lat", 28.685))
    raw_geom = _pick(body, "geom", "flight_area")
    if raw_geom:
        geom = geo.normalize_geometry(raw_geom)
    else:
        geom = geo.rectangle(
            center_lng, center_lat,
            float(_pick(body, "widthLng", "width_lng", 0.012)),
            float(_pick(body, "heightLat", "height_lat", 0.008)),
        )
    start_time = parse_date(_pick(body, "startTime", "start_time"), "起飞时间")
    end_time = parse_date(_pick(body, "endTime", "end_time"), "结束时间")
    if end_time <= start_time:
        raise ValueError("结束时间必须晚于起飞时间")

    materials = _pick(body, "materials", "material_codes", [])
    normalized = {
        "activityName": str(_pick(body, "activityName", "title", "") or "").strip(),
        "organizer": str(_pick(body, "organizer", "organization", "") or "").strip(),
        "activityType": str(_pick(body, "activityType", "purpose", "") or ""),
        "geom": geom,
        "centerLng": center_lng,
        "centerLat": center_lat,
        "altLower": number_in_range(_pick(body, "altLower", "alt_lower_m", 60), 0, 1000, "最低真高"),
        "altUpper": number_in_range(_pick(body, "altUpper", "max_altitude_m", 100), 0, 1000, "最高真高"),
        "takeoffGroundElevation": number_in_range(
            _pick(body, "takeoffGroundElevation", "takeoff_ground_elevation", 0), 0, 5000, "起降点地面高程"),
        "terrainElevation": number_in_range(
            _pick(body, "terrainElevation", "terrain_elevation", 0), 0, 5000, "地形高程"),
        "formationCount": int(number_in_range(
            _pick(body, "formationCount", "drone_total", 100), 1, 5000, "编队架数")),
        "expectedAudience": int(number_in_range(
            _pick(body, "expectedAudience", "expected_audience", 1000), 0, 1_000_000, "预计观众人数")),
        "isNight": bool(_pick(body, "isNight", "is_night", False)),
        "startTime": _iso(start_time),
        "endTime": _iso(end_time),
        "takeoffLng": float(_pick(body, "takeoffLng", "takeoff_lng", center_lng)),
        "takeoffLat": float(_pick(body, "takeoffLat", "takeoff_lat", center_lat)),
        "uavCategory": str(_pick(body, "uavCategory", "uav_category", "") or ""),
        "maxTakeoffWeightKg": float(_pick(body, "maxTakeoffWeightKg", "max_takeoff_weight_kg", 15) or 0),
        "maxSpeedMs": float(_pick(body, "maxSpeedMs", "max_speed_ms", 15) or 0),
        "materials": list(dict.fromkeys(str(code) for code in (materials or []))),
        "notes": str(_pick(body, "notes", "description", "") or "")[:2000],
    }
    if len(normalized["activityName"]) < 2:
        raise ValueError("活动名称至少 2 个字符")
    if len(normalized["organizer"]) < 2:
        raise ValueError("组织单位至少 2 个字符")
    return normalized


def compute_height(payload: dict) -> dict:
    """AGL 换算（参考 computeHeight()）。"""
    ground_offset = (float(payload.get("takeoffGroundElevation") or 0)
                     - float(payload.get("terrainElevation") or 0))
    return {
        "altLowerAgl": float(payload["altLower"]) + ground_offset,
        "altUpperAgl": float(payload["altUpper"]) + ground_offset,
        "altUpperByTakeoff": float(payload["altUpper"]),
        "groundOffset": ground_offset,
    }


def risk_score(payload: dict, strictest_zone: dict | None) -> dict:
    """加权风险评分 0~100（参考 riskScore()）。"""
    height = compute_height(payload)
    scale = min(1.0, float(payload["formationCount"]) / 1000)
    audience = min(1.0, float(payload["expectedAudience"]) / 25_000)
    altitude = min(1.0, max(0.0, (height["altUpperAgl"] - 80) / 220))
    sensitivity = ((strictest_zone or {}).get("strictness") or 0) / 5
    weighted = (
        scale * RISK_WEIGHTS["scale"]
        + audience * RISK_WEIGHTS["audience"]
        + altitude * RISK_WEIGHTS["altitude"]
        + (1 if payload["isNight"] else 0) * RISK_WEIGHTS["night"]
        + sensitivity * RISK_WEIGHTS["sensitivity"]
    )
    score = min(100, round(weighted * 92))
    if score >= 75:
        level, level_name = "CRITICAL", "极高风险"
    elif score >= 55:
        level, level_name = "HIGH", "高风险"
    elif score >= 30:
        level, level_name = "MEDIUM", "中风险"
    else:
        level, level_name = "LOW", "低风险"
    return {
        "score": score, "level": level, "levelName": level_name,
        "factors": {
            "scale": round(scale * 100),
            "audience": round(audience * 100),
            "altitude": round(altitude * 100),
            "night": 100 if payload["isNight"] else 0,
            "sensitivity": round(sensitivity * 100),
        },
    }


def required_material_codes(payload: dict, height: dict, zones: Iterable[dict]) -> list[str]:
    """推导必备 / 条件材料（参考 requiredMaterialCodes()）。"""
    codes = ["M01", "M02", "M03", "M04", "M05"]
    if payload["formationCount"] > 500 or payload["expectedAudience"] > 8000:
        codes.append("M09")
    if payload["isNight"]:
        codes.append("M07")
    if (height["altUpperAgl"] > 120
            or any((z.get("strictness") or 0) >= geo.STRICTNESS["CONTROLLED"]
                   for z in zones)):
        codes.extend(["M08", "M06"])
    return list(dict.fromkeys(codes))


def recommendation_for_risk(risk: dict, zones: Iterable[dict], height: dict,
                            payload: dict,
                            config: dict | None = None) -> dict:
    """审批路径建议：SLA 工作日、会签部门、现场核查（参考 recommendationForRisk）。"""
    config = {**DEFAULT_CONFIG, **(config or {})}
    departments = ["空域管理", "飞行服务", "安全监管"]
    if (any((z.get("strictness") or 0) >= geo.STRICTNESS["CONTROLLED"] for z in zones)
            or height["altUpperAgl"] > 120):
        departments.insert(1, "军民航管制")
    if payload["expectedAudience"] > 10_000:
        departments.append("公安")
    if payload["expectedAudience"] > 20_000:
        departments.append("应急管理")
    if risk["level"] == "CRITICAL":
        departments.append("政府专题协调")
    sla_days = {"CRITICAL": 15, "HIGH": 10, "MEDIUM": 7}.get(risk["level"], 5)
    return {
        "slaWorkingDays": max(5, sla_days),
        "countersignDepts": list(dict.fromkeys(departments)),
        "needOnsiteInspection": risk["level"] in ("HIGH", "CRITICAL"),
        "pathName": {
            "LOW": "简易审批", "MEDIUM": "标准审批",
            "HIGH": "重点审批", "CRITICAL": "重大活动审批",
        }.get(risk["level"], "标准审批"),
    }


def build_finding(rule_id: str, category: str, level: str, title: str,
                  legal_basis: str = "", advice: str = "",
                  evidence: dict | None = None) -> dict:
    """参考 buildFinding()，键名保持 camelCase 以便前端直接消费。"""
    return {
        "ruleId": rule_id, "category": category, "level": level,
        "title": title, "legalBasis": legal_basis, "advice": advice,
        "evidence": evidence or {},
    }


def _slim_zone(zone: dict | None) -> dict | None:
    if not zone:
        return None
    return {key: zone.get(key) for key in (
        "id", "zone_code", "name", "zone_type", "strictness",
        "alt_lower", "alt_upper", "capacity", "color", "version", "rule_text",
    )}


def precheck(payload_input: dict, context: dict | None = None) -> dict:
    """合规预审主入口（参考 precheck()），纯函数、只读、不落库。

    context:
      zones                  参考 db.js readZones() 的结构化空域列表
      config                 覆盖 DEFAULT_CONFIG 的运行时配置
      verifiedMaterialCodes  已核验的材料编码；缺省时用 payload.materials
      now                    可注入的当前时间（便于单元测试）
    """
    import time
    started = time.monotonic()
    context = context or {}
    payload = normalize_application(payload_input)
    zones = list(context.get("zones") or [])
    config = {**DEFAULT_CONFIG, **(context.get("config") or {})}
    now = _as_dt(context["now"]) if context.get("now") else datetime.now(_tz.utc)

    available_codes = context.get("verifiedMaterialCodes")
    available_material_codes = (list(dict.fromkeys(str(c) for c in available_codes))
                                if available_codes is not None
                                else list(payload["materials"]))

    center = geo.centroid_of_geometry(payload["geom"])
    height = compute_height(payload)
    altitude_range = {"lower": height["altLowerAgl"], "upper": height["altUpperAgl"]}
    takeoff_zones = geo.zone_at_point(
        zones, payload["takeoffLng"], payload["takeoffLat"], now, altitude_range)
    area_zones = geo.intersecting_zones(zones, payload["geom"], now, altitude_range)

    all_zones, seen = [], set()
    for zone in [*takeoff_zones, *area_zones]:
        key = zone.get("id") or zone.get("zone_code") or id(zone)
        if key in seen:
            continue
        seen.add(key)
        all_zones.append(zone)
    all_zones.sort(key=lambda z: -(z.get("strictness") or 0))
    strictest_zone = all_zones[0] if all_zones else None

    risk = risk_score(payload, strictest_zone)
    route = recommendation_for_risk(risk, all_zones, height, payload, config)
    inferred_category = geo.classify_uav(payload)
    category = payload["uavCategory"] or inferred_category
    special = geo.needs_special_approval(payload, height["altUpperAgl"])

    legal_deadline = legal_deadline_for_start(payload["startTime"],
                                              int(config["legalCutoffHour"]))
    start_at = _as_dt(payload["startTime"])
    lead_hours = (start_at - now).total_seconds() / 3600
    hours_to_deadline = (_as_dt(legal_deadline) - now).total_seconds() / 3600

    findings: list[dict] = []

    # ---- CMP-ZONE 空域合规 ----
    if not all_zones:
        findings.append(build_finding(
            "CMP-ZONE-001", "zone", BLOCK, "申请区域未匹配到任何有效空域",
            "空域分类分级管理要求（A1 类）", "请确认飞行区域位于已公布的可申请空域内。",
            {"centerLng": center["lng"], "centerLat": center["lat"]}))
    elif any((z.get("strictness") or 0) >= geo.STRICTNESS["NO_FLY"] for z in all_zones):
        no_fly = next(z for z in all_zones
                      if (z.get("strictness") or 0) >= geo.STRICTNESS["NO_FLY"])
        findings.append(build_finding(
            "CMP-ZONE-002", "zone", BLOCK, "申请区域涉及禁飞空域",
            "无人驾驶航空器飞行管理暂行条例·管制空域",
            f"禁止在「{no_fly.get('name') or no_fly.get('zone_code')}」内开展表演活动。",
            {"zoneCode": no_fly.get("zone_code"), "zoneName": no_fly.get("name")}))
    elif any((z.get("strictness") or 0) >= geo.STRICTNESS["TEMP_CONTROL"] for z in all_zones):
        findings.append(build_finding(
            "CMP-ZONE-003", "zone", BLOCK, "申请区域涉及临时管制空域",
            "临时空域管制通告", "请等待临时管制解除或另行申请专项许可。",
            {"zones": [z.get("zone_code") for z in all_zones
                       if (z.get("strictness") or 0) >= geo.STRICTNESS["TEMP_CONTROL"]]}))
    elif any((z.get("strictness") or 0) >= geo.STRICTNESS["CONTROLLED"] for z in all_zones):
        findings.append(build_finding(
            "CMP-ZONE-004", "zone", WARN, "申请区域涉及管控空域，需额外协调",
            "管制空域使用审批要求", "建议提前与 UOM / 军民航管制单位协调并补充 M08。",
            {"zones": [z.get("zone_code") for z in all_zones
                       if (z.get("strictness") or 0) >= geo.STRICTNESS["CONTROLLED"]]}))
    else:
        findings.append(build_finding(
            "CMP-ZONE-005", "zone", PASS, "空域条件符合申请要求",
            advice="按常规审批路径办理。",
            evidence={"strictestZone": geo.ZONE_LABELS.get(
                (strictest_zone or {}).get("zone_type"), "")}))

    # ---- CMP-ALT 高度 / VLOS ----
    if payload["altUpper"] <= payload["altLower"]:
        findings.append(build_finding(
            "CMP-ALT-001", "altitude", BLOCK, "高度区间非法（上限不高于下限）",
            advice="请调整最低 / 最高真高。",
            evidence={"altLower": payload["altLower"], "altUpper": payload["altUpper"]}))
    elif height["altUpperAgl"] > 120 or height["altUpperByTakeoff"] >= 120:
        findings.append(build_finding(
            "CMP-ALT-002", "altitude", WARN, "超过 120 米真高 VLOS 上限",
            "《无人驾驶航空器飞行管理暂行条例》视距内运行要求",
            "需申请隔离空域或特殊审批，并补充 M08 空域协调材料。",
            {"altUpperAgl": round(height["altUpperAgl"], 1),
             "altUpperByTakeoff": round(height["altUpperByTakeoff"], 1),
             "threshold": 120, "reference": "120 米真高"}))
    else:
        findings.append(build_finding(
            "CMP-ALT-003", "altitude", PASS, "高度在 120 米 VLOS 上限内",
            "视距内运行要求", "AGL 真高不超过 120 米。",
            {"altUpperAgl": round(height["altUpperAgl"], 1),
             "altUpperByTakeoff": round(height["altUpperByTakeoff"], 1),
             "threshold": 120}))

    # ---- CMP-TIME 申报时限 ----
    time_evidence = {
        "leadHours": round(lead_hours, 1),
        "hoursToDeadline": round(hours_to_deadline, 1),
        "legalDeadline": legal_deadline,
        "legalCutoffHour": config["legalCutoffHour"],
    }
    if now > _as_dt(legal_deadline):
        findings.append(build_finding(
            "CMP-TIME-001", "time", BLOCK, "已过法定申报截止（起飞前 1 日 12:00）",
            "飞行活动申请须于前一日 12 时前提出",
            "请改期申报或走应急处置流程。", time_evidence))
    elif lead_hours < 7 * 24:
        findings.append(build_finding(
            "CMP-TIME-002", "time", WARN, "提前申报量不足",
            "建议预留 7~15 个工作日",
            "建议至少提前 7 个工作日提交，复杂活动预留 15 个工作日。",
            {**time_evidence, "recommendedDays": config["recommendedLeadWorkingDays"]}))
    else:
        findings.append(build_finding(
            "CMP-TIME-003", "time", PASS, "申报提前量充足",
            advice="按审批路径 SLA 推进。", evidence=time_evidence))

    # ---- CMP-SCALE 编队规模 ----
    if payload["formationCount"] > config["maxFormationCount"]:
        findings.append(build_finding(
            "CMP-SCALE-001", "scale", BLOCK, "编队架数超过系统上限定值",
            advice="请拆分多场申请或申请大型活动专项审批（M09）。",
            evidence={"formationCount": payload["formationCount"],
                      "max": config["maxFormationCount"]}))
    else:
        findings.append(build_finding(
            "CMP-SCALE-002", "scale", PASS, "编队规模在系统上限内",
            evidence={"formationCount": payload["formationCount"],
                      "max": config["maxFormationCount"]}))

    # ---- CMP-MAT 材料清单 ----
    required_codes = required_material_codes(payload, height, all_zones)
    missing = [code for code in required_codes if code not in available_material_codes]
    if missing:
        findings.append(build_finding(
            "CMP-MAT-001", "material", BLOCK,
            f"缺少必备材料：{', '.join(missing)}",
            advice="请在材料清单中上传对应文件后重新预审。",
            evidence={"required": required_codes, "missing": missing}))
    else:
        findings.append(build_finding(
            "CMP-MAT-002", "material", PASS, "必备 / 条件材料齐备",
            evidence={"required": required_codes}))

    # ---- CMP-UAV 机型类别 ----
    findings.append(build_finding(
        "CMP-UAV-001", "uav", PASS, f"推断机型类别：{category}",
        advice="超过 120 米 AGL 或 100m/s 需特殊审批。" if special else "",
        evidence={"inferredCategory": inferred_category,
                  "effectiveCategory": category,
                  "needsSpecialApproval": special,
                  "maxTakeoffWeightKg": payload["maxTakeoffWeightKg"]}))

    has_block = any(f["level"] == BLOCK for f in findings)
    has_warn = any(f["level"] == WARN for f in findings)
    checklist = [{**MATERIALS[code], "uploaded": code in available_material_codes}
                 for code in required_codes]
    payload["materials"] = available_material_codes

    return {
        "normalized": payload,
        "computed": {
            "center": center,
            "areaM2": round(geo.geometry_area_m2(payload["geom"])),
            "height": height,
            "altitudeRange": altitude_range,
            "strictestZone": _slim_zone(strictest_zone),
            "strictness": (strictest_zone or {}).get("strictness") or 0,
            "takeoffZones": [_slim_zone(z) for z in takeoff_zones],
            "areaZones": [_slim_zone(z) for z in area_zones],
            "allZones": [_slim_zone(z) for z in all_zones],
            "inferredCategory": inferred_category,
            "effectiveCategory": category,
            "legalDeadline": legal_deadline,
            "leadHours": round(lead_hours, 1),
            "hoursToDeadline": round(hours_to_deadline, 1),
        },
        "risk": risk,
        "route": route,
        "findings": findings,
        "checklist": checklist,
        "overallLevel": BLOCK if has_block else WARN if has_warn else PASS,
        "hasBlock": has_block,
        "hasWarn": has_warn,
        "ruleVersion": "jx-2026.11.07-r2",
        "elapsedMs": round((time.monotonic() - started) * 1000, 2),
    }


def check_slot_capacity(payload: dict, existing: Iterable[dict], zones: Iterable[dict],
                        config: dict | None = None) -> dict:
    """时间槽位 / 容量 / 垂直间隔冲突检测。

    PDF 前 30 页未包含参考平台的 conflict 源码，本函数依据 ``DEFAULT_CONFIG``
    中明确给出的 timeSlotMinutes / slotSoftLockMinutes /
    timeSafetyBufferMinutes / verticalSafetyBufferMeters 与空域 capacity，
    按语义补全实现：同一空域内，时段（含安全缓冲）与高度（含垂直缓冲）
    同时重叠的已受理申请数达到 capacity 即判为冲突。
    """
    cfg = {**DEFAULT_CONFIG, **(config or {})}
    height = compute_height(payload)
    candidate_zones = [z for z in (zones or [])
                       if geo.intersects_any(payload["geom"], z.get("geometry") or {})]
    capacities = [int(z.get("capacity") or 0) for z in candidate_zones]
    capacity = min([c for c in capacities if c > 0], default=cfg.get("maxFormationCount", 1500))
    hits = []
    for other in existing or []:
        time_hit = geo.interval_overlap(
            payload["startTime"], payload["endTime"],
            other.get("start_time") or other.get("startTime"),
            other.get("end_time") or other.get("endTime"),
            cfg["timeSafetyBufferMinutes"])
        if not time_hit["overlaps"]:
            continue
        other_low = float(other.get("alt_lower_agl") or other.get("altLowerAgl") or 0)
        other_high = float(other.get("alt_upper_agl") or other.get("altUpperAgl")
                           or other.get("max_altitude_m") or 0)
        vertical_hit = geo.numeric_interval_overlap(
            height["altLowerAgl"], height["altUpperAgl"], other_low, other_high,
            cfg["verticalSafetyBufferMeters"])
        if not vertical_hit["overlaps"]:
            continue
        hits.append({
            "applicationNo": other.get("application_no") or other.get("appNo"),
            "overlapMinutes": round(time_hit["overlapMinutes"], 1),
            "overlapMeters": round(vertical_hit["overlapMeters"], 1),
        })
    return {
        "timeSlotMinutes": cfg["timeSlotMinutes"],
        "slotSoftLockMinutes": cfg["slotSoftLockMinutes"],
        "timeSafetyBufferMinutes": cfg["timeSafetyBufferMinutes"],
        "verticalSafetyBufferMeters": cfg["verticalSafetyBufferMeters"],
        "capacity": capacity,
        "occupied": len(hits),
        "conflicts": hits,
        "available": max(0, capacity - len(hits)),
        "blocked": len(hits) >= capacity,
    }


def selfcheck_warnings(*, missing_fields: bool = False,
                       deadline_near: bool = False,
                       path_name: str = "", sla_working_days=None,
                       ground_safety_unconfirmed: bool = False,
                       attachment_uploaded: bool = False) -> list[dict]:
    """主办方辅助自检的 WARN 文案（K-27，2026-12-04 追加）。

    纯文案函数：只产出 WARN 提示，绝不进入 precheck() 的 BLOCK 分支、
    不改 75/55/30 阈值、不改任何既有判定。文案逐字对齐 C 会签 §2.3。
    """
    messages: list[tuple[str, str]] = []
    if missing_fields:
        messages.append(("DECLARATION_INCOMPLETE",
                         "申报要素尚有缺项，建议补全后再提交；本提示不影响提交。"))
    if deadline_near:
        messages.append(("DEADLINE_NEAR",
                         "距计划起飞时间较近，建议尽早准备申报材料。"))
    if path_name:
        days = f"{sla_working_days} 个工作日" if sla_working_days is not None else "约定时限"
        messages.append(("ROUTE_HINT",
                         f"根据当前填报，建议路径：{path_name}（{days}），请以官方渠道为准。"))
    if ground_safety_unconfirmed:
        messages.append(("GROUND_SAFETY_UNCONFIRMED",
                         "地面安全事项尚未确认，请线下核实；本提示不影响提交。"))
    if attachment_uploaded:
        messages.append(("ATTACHMENT_ARCHIVED",
                         "上传文件仅作留档，不参与预审；如仍需 M02/M03，"
                         "请通过材料清单提交。"))
    return [{"code": code, "level": WARN, "message": text}
            for code, text in messages]


__all__ = [
    "MATERIALS", "RISK_WEIGHTS", "DEFAULT_CONFIG", "RULE_CATALOG",
    "PASS", "WARN", "BLOCK", "REFERENCE_TEXT_GAP",
    "legal_deadline_for_start", "normalize_application", "compute_height",
    "risk_score", "required_material_codes", "recommendation_for_risk",
    "build_finding", "precheck", "check_slot_capacity", "selfcheck_warnings",
]
