"""风险评估引擎（参考《江西低空运行平台》rules.js 的 riskScore / computeHeight /
classifyUav / 材料清单，适配本项目的 Django 数据模型）。

设计约定：
- 全部为纯函数，不触碰数据库，可独立单元测试；
- 风险评分 0~100，因子权重与阈值与参考实现保持一致；
- 敏感度（sensitivity）取自覆盖申请区域的最严空域 strictness（0~5）；
- 本项目 max_altitude_m 即「真高 / AGL」，故高度因子直接以真高参与计算。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Sequence


# ---- 空域严格度（与参考实现一致：禁飞最高、可申请最低） ----
STRICTNESS = {
    "free": 1,         # 可申请区
    "temporary": 2,    # 临时管制区
    "controlled": 3,   # 管控区
    "nofly": 5,        # 禁飞区
}
NO_FLY_STRICTNESS = 5
CONTROLLED_STRICTNESS = 3


# ---- 风险因子权重（scale/audience/altitude/night/sensitivity） ----
RISK_WEIGHTS = {
    "scale": 0.30,
    "audience": 0.30,
    "altitude": 0.15,
    "night": 0.15,
    "sensitivity": 0.10,
}

# 风险评分阈值（与参考实现保持一致）
RISK_THRESHOLDS = {
    "critical": 75,
    "high": 55,
    "medium": 30,
}

# 材料清单：MUST 为必备，CONDITIONAL 为条件触发
MATERIALS = {
    "M01": {"name": "飞行计划书", "level": "MUST"},
    "M02": {"name": "驾驶员执照", "level": "MUST"},
    "M03": {"name": "无人机登记/适航证明", "level": "MUST"},
    "M04": {"name": "第三者责任险", "level": "MUST"},
    "M05": {"name": "空域使用许可申请", "level": "MUST"},
    "M06": {"name": "安保方案", "level": "CONDITIONAL"},
    "M07": {"name": "夜间飞行专项方案", "level": "CONDITIONAL"},
    "M08": {"name": "空域协调/管制申请", "level": "CONDITIONAL"},
    "M09": {"name": "大型活动公安报备", "level": "CONDITIONAL"},
}

# 预审默认配置（可由 settings / 管理端覆盖）
DEFAULT_CONFIG = {
    "legalCutoffHour": 12,          # 法定申报截止时刻（起飞前 1 日 12:00）
    "recommendedLeadWorkingDays": [7, 15],
    "maxFormationCount": 1500,      # 编队架数硬上限
    "maxAudience": 50000,           # 观众人数硬上限
    "vlosMaxAltitudeM": 120,        # VLOS 真高上限（米）
    "minLeadHours": 24,             # 最短提前申报时长（小时）
    "maxDurationHours": 4,          # 单次飞行最长时段（小时）
}


def strictness_of_zone(zone_type: str) -> int:
    return STRICTNESS.get(zone_type, 0)


@dataclass(frozen=True)
class RiskResult:
    score: int
    level: str                 # low | medium | high | critical
    factors: dict = field(default_factory=dict)

    @property
    def level_label(self) -> str:
        return {
            "low": "低", "medium": "中", "high": "高", "critical": "极高",
        }.get(self.level, self.level)


def score_to_level(score: int) -> str:
    if score >= RISK_THRESHOLDS["critical"]:
        return "critical"
    if score >= RISK_THRESHOLDS["high"]:
        return "high"
    if score >= RISK_THRESHOLDS["medium"]:
        return "medium"
    return "low"


def assess_risk(*, formation_count: int, expected_audience: int,
                alt_upper_agl: float, is_night: bool,
                strictest_strictness: int) -> RiskResult:
    """计算风险评分与等级。

    :param alt_upper_agl: 最高真高（米），即相对于起降点的离地高度。
    :param strictest_strictness: 覆盖申请区域最严空域的严格度（0~5）。
    """
    scale = min(1.0, max(0.0, (formation_count or 0) / 1000.0))
    audience = min(1.0, max(0.0, (expected_audience or 0) / 25_000.0))
    altitude = min(1.0, max(0.0, ((alt_upper_agl or 0) - 80) / 220.0))
    night = 1.0 if is_night else 0.0
    sensitivity = min(1.0, max(0.0, (strictest_strictness or 0) / 5.0))

    weighted = (
        scale * RISK_WEIGHTS["scale"]
        + audience * RISK_WEIGHTS["audience"]
        + altitude * RISK_WEIGHTS["altitude"]
        + night * RISK_WEIGHTS["night"]
        + sensitivity * RISK_WEIGHTS["sensitivity"]
    )
    score = min(100, round(weighted * 92))
    level = score_to_level(score)
    factors = {
        "scale": round(scale * 100),
        "audience": round(audience * 100),
        "altitude": round(altitude * 100),
        "night": round(night * 100),
        "sensitivity": round(sensitivity * 100),
    }
    return RiskResult(score=score, level=level, factors=factors)


def compute_height(max_altitude_m: float, *, takeoff_ground_elevation: float = 0.0,
                   terrain_elevation: float = 0.0) -> dict:
    """把「真高」与起降点 / 地形高程换算为离地高度明细。

    本项目 max_altitude_m 已是真高（AGL），groundOffset 默认 0；
    若日后接入地形数据，可传入起降点地面高程与地形高程做修正。
    """
    ground_offset = takeoff_ground_elevation - terrain_elevation
    alt_upper_agl = (max_altitude_m or 0) + ground_offset
    return {
        "alt_lower_agl": ground_offset,
        "alt_upper_agl": alt_upper_agl,
        "alt_upper_by_takeoff": max_altitude_m or 0,
        "ground_offset": round(ground_offset, 2),
    }


def classify_uav(*, max_takeoff_weight_kg: float, max_speed_ms: float = 0.0,
                 max_altitude_agl: float = 0.0) -> dict:
    """按最大起飞重量归类无人机（微型/轻型/小型/中型/大型）。"""
    weight = float(max_takeoff_weight_kg or 0)
    if weight > 150:
        category = "大型"
    elif weight > 15:
        category = "中型"
    elif weight > 4:
        category = "小型"
    elif weight > 0.25:
        category = "轻型"
    else:
        category = "微型"
    special = (max_altitude_agl or 0) > DEFAULT_CONFIG["vlosMaxAltitudeM"] or (
        max_speed_ms or 0) > 100
    return {"category": category, "needs_special_approval": bool(special)}


def required_material_codes(*, formation_count: int, expected_audience: int,
                            alt_upper_agl: float, is_night: bool,
                            zone_strictnesses: Iterable[int]) -> list[str]:
    """根据飞行参数推导应当提交的电子材料清单。"""
    codes = ["M01", "M02", "M03", "M04", "M05"]
    if (formation_count or 0) > 500 or (expected_audience or 0) > 8000:
        codes.append("M09")
    if is_night:
        codes.append("M07")
    if (alt_upper_agl or 0) > DEFAULT_CONFIG["vlosMaxAltitudeM"] or any(
            s >= CONTROLLED_STRICTNESS for s in (zone_strictnesses or [])
    ):
        codes.extend(["M08", "M06"])
    return list(dict.fromkeys(codes))


def recommendation_for_risk(level: str, *, expected_audience: int,
                           is_night: bool, strictest_strictness: int,
                           config: dict | None = None) -> dict:
    """给出审批路径建议：SLA 工作日、会签部门、是否需现场核查。"""
    cfg = {**DEFAULT_CONFIG, **(config or {})}
    sla = {"critical": 15, "high": 10, "medium": 7, "low": 5}.get(level, 5)
    depts = ["空域管理"]
    if strictest_strictness >= CONTROLLED_STRICTNESS:
        depts.append("军民航管制")
    if (expected_audience or 0) > 10_000:
        depts.append("公安")
    if (expected_audience or 0) > 20_000:
        depts.append("文旅/应急管理")
    if level == "critical":
        depts.append("政府专题协调")
    need_onsite = level in ("high", "critical")
    path_name = {
        "low": "常规审批", "medium": "标准审批",
        "high": "重点审批", "critical": "重大活动审批",
    }.get(level, "常规审批")
    return {
        "sla_working_days": max(5, sla),
        "countersign_depts": list(dict.fromkeys(depts)),
        "need_onsite_inspection": need_onsite,
        "path_name": path_name,
    }
