"""合规预审服务（参考《江西低空运行平台》rules.js 的 precheck / 材料清单）。

在既有空间冲突检测（conflict.py，C-01~C-08）之上叠加：
- 空域敏感度（管控区 / 临时管制区）提示；
- 真高超过 120m 的 VLOS 限制提示；
- 法定申报时限（起飞前 1 日 12:00）与建议提前量；
- 编队架数硬上限；
- 必备 / 条件材料清单核验；
- 无人机类别推断；
- 风险评分与审批路径建议。

设计约定：
- run() 为只读（除冲突检测内部可能写回 zone 归属外，不落库）；
- 返回 PrecheckResult，to_payload() 供 REST 接口序列化；
- 严苛的硬限制（编队上限）记为 BLOCK，其余合规项默认 WARN（与现有
  C-08 提示语义保持一致，避免误阻断提交），便于后续按需升级。
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import timedelta
from typing import Iterable, Sequence

from django.utils import timezone

from applications.models import Attachment, FlightApplication
from airspace.models import AirspaceZone, NoFlyZone
from applications.services.conflict import (
    BLOCKING, WARNING, check_conflicts, _area_of, ConflictResult,
)
from applications.services import risk as risk_mod


# 附件类别 -> 材料编码（本项目附件体系与参考 M01~M09 的部分对应）
_ATTACHMENT_TO_MATERIAL = {
    Attachment.Category.PLAN: ["M01"],
    Attachment.Category.LICENSE: ["M02"],
    Attachment.Category.INSURANCE: ["M04"],
    Attachment.Category.OTHER: [],
}

PASS = "pass"
WARN = "warn"
BLOCK = "block"

FINDING_VERSION = "v2"


@dataclass(frozen=True)
class Finding:
    code: str
    category: str
    level: str            # pass | warn | block
    title: str
    legal_basis: str
    advice: str
    evidence: dict = field(default_factory=dict)


@dataclass(frozen=True)
class PrecheckResult:
    level: str = "none"                 # none | pass | warning | blocking
    conflict: ConflictResult | None = None
    risk: risk_mod.RiskResult | None = None
    findings: tuple[Finding, ...] = field(default_factory=tuple)
    materials: tuple[dict, ...] = field(default_factory=tuple)
    recommendation: dict = field(default_factory=dict)
    checked_at = None

    @property
    def blocked(self) -> bool:
        return self.level == BLOCKING

    def to_payload(self) -> dict:
        now = self.checked_at.isoformat() if self.checked_at else None
        return {
            "level": self.level,
            "blocked": self.blocked,
            "checked_at": now,
            "rule_version": FINDING_VERSION,
            "conflict": (
                self.conflict.to_snapshot() if self.conflict else None
            ),
            "risk": (
                asdict(self.risk) if self.risk else None
            ),
            "findings": [asdict(f) for f in self.findings],
            "materials": list(self.materials),
            "recommendation": self.recommendation,
        }


def build_finding(code, category, level, title, legal_basis="",
                  advice="", evidence=None) -> Finding:
    return Finding(
        code=code, category=category, level=level, title=title,
        legal_basis=legal_basis, advice=advice,
        evidence=evidence or {},
    )


def _zone_strictnesses_for(area) -> list[int]:
    """返回与申请区域相交的空域严格度列表（含禁飞区 = 5）。"""
    strictnesses: list[int] = []
    for z in AirspaceZone.objects.filter(is_active=True, boundary__intersects=area):
        strictnesses.append(risk_mod.strictness_of_zone(z.zone_type))
    now = timezone.now()
    for z in NoFlyZone.objects.filter(is_active=True, boundary__intersects=area):
        if z.active_at(now):
            strictnesses.append(risk_mod.NO_FLY_STRICTNESS)
    return strictnesses


def _available_material_codes(application: FlightApplication) -> set[str]:
    codes: set[str] = set()
    for att in application.attachments.all():
        codes.update(_ATTACHMENT_TO_MATERIAL.get(att.category, []))
    return codes


def _legal_deadline_for_start(start, cutoff_hour: int) -> "timezone.datetime":
    from datetime import datetime
    deadline = start.astimezone(timezone.get_current_timezone())
    deadline = deadline.replace(
        day=deadline.day - 1, hour=cutoff_hour, minute=0, second=0, microsecond=0
    )
    return timezone.make_aware(deadline, timezone.get_current_timezone()) \
        if timezone.is_naive(deadline) else deadline


def run(application: FlightApplication, *,
        verified_material_codes: Iterable[str] | None = None,
        config: dict | None = None) -> PrecheckResult:
    cfg = {**risk_mod.DEFAULT_CONFIG, **(config or {})}
    now = timezone.now()
    findings: list[Finding] = []

    # ---- 空间 / 时段冲突（既有 C-01~C-08） ----
    try:
        conflict = check_conflicts(application)
    except ValueError:
        conflict = None
        findings.append(build_finding(
            "C-00", "zone", BLOCK,
            "缺少飞行区域（flight_area 或 center_point + radius_m）",
            advice="请先在飞行区域中绘制或套用空域边界后再运行预审。",
        ))

    # ---- 空域敏感度 + 高度 + 时限 + 架数 + 材料 + 机型 + 风险 ----
    try:
        area = _area_of(application)
    except ValueError:
        area = None

    strictnesses = _zone_strictnesses_for(area) if area is not None else []
    strictest = max(strictnesses) if strictnesses else 0

    height = risk_mod.compute_height(application.max_altitude_m)

    # 空域敏感度：冲突检测已对禁飞区(C-01)/越界(C-05)做阻断，这里对
    # 管控区、临时管制区给出协调提示，其余给通过。
    if strictest >= risk_mod.NO_FLY_STRICTNESS:
        pass  # 由 C-01 阻断覆盖
    elif strictest >= risk_mod.CONTROLLED_STRICTNESS:
        findings.append(build_finding(
            "P-ZONE-003", "zone", WARN,
            "区域涉及管控 / 临时管制空域，需额外协调",
            advice="建议提前与军民航管制部门协调，并补充空域协调申请（M08）。",
            evidence={"strictest": strictest},
        ))
    else:
        findings.append(build_finding(
            "P-ZONE-005", "zone", PASS,
            "区域位于常规可申请空域内",
            evidence={"strictest": strictest},
        ))

    # 真高 VLOS 限制
    if height["alt_upper_agl"] > cfg["vlosMaxAltitudeM"]:
        findings.append(build_finding(
            "P-ALT-002", "altitude", WARN,
            f"最高真高 {application.max_altitude_m} 米超过 VLOS 视距内上限 "
            f"{cfg['vlosMaxAltitudeM']} 米",
            legal_basis="《无人驾驶航空器飞行管理暂行条例》视距内运行要求",
            advice="超过 120 米真高需申请隔离空域或特殊审批，并补充 M08 材料。",
            evidence={"alt_upper_agl": round(height["alt_upper_agl"], 1),
                      "threshold": cfg["vlosMaxAltitudeM"]},
        ))
    else:
        findings.append(build_finding(
            "P-ALT-003", "altitude", PASS,
            f"最高真高 {application.max_altitude_m} 米在 VLOS 视距内上限内",
            evidence={"alt_upper_agl": round(height["alt_upper_agl"], 1)},
        ))

    # 法定申报时限
    start = application.start_time
    deadline = _legal_deadline_for_start(start, cfg["legalCutoffHour"])
    lead_hours = (start - now).total_seconds() / 3600.0
    hours_to_deadline = (deadline - now).total_seconds() / 3600.0
    if now > deadline:
        findings.append(build_finding(
            "P-TIME-001", "time", WARN,
            "已过法定申报截止时间（起飞前 1 日 12:00）",
            legal_basis="参照地方低空飞行活动申报时限",
            advice="尽快补报并说明原因，否则可能无法按期批复。",
            evidence={"lead_hours": round(lead_hours, 1),
                      "hours_to_deadline": round(hours_to_deadline, 1)},
        ))
    elif lead_hours < 7 * 24:
        findings.append(build_finding(
            "P-TIME-002", "time", WARN,
            "提前申报量不足，建议预留 7~15 个工作日",
            advice="建议至少提前 7 个工作日提交，复杂活动预留 15 个工作日。",
            evidence={"lead_hours": round(lead_hours, 1),
                      "recommended_days": cfg["recommendedLeadWorkingDays"]},
        ))
    else:
        findings.append(build_finding(
            "P-TIME-003", "time", PASS,
            "申报提前量充足",
            evidence={"lead_hours": round(lead_hours, 1)},
        ))

    # 编队架数硬上限
    if application.drone_total > cfg["maxFormationCount"]:
        findings.append(build_finding(
            "P-SCALE-001", "scale", BLOCK,
            f"编队架数 {application.drone_total} 超过系统上限 "
            f"{cfg['maxFormationCount']}",
            advice="请拆分多场申请或申请大型活动专项审批（M09）。",
            evidence={"formation_count": application.drone_total,
                      "max": cfg["maxFormationCount"]},
        ))
    else:
        findings.append(build_finding(
            "P-SCALE-002", "scale", PASS,
            f"编队架数 {application.drone_total} 在系统上限内",
            evidence={"formation_count": application.drone_total},
        ))

    # 材料清单核验
    required = risk_mod.required_material_codes(
        formation_count=application.drone_total,
        expected_audience=application.expected_audience,
        alt_upper_agl=height["alt_upper_agl"],
        is_night=application.is_night,
        zone_strictnesses=strictnesses,
    )
    if verified_material_codes is not None:
        available = set(verified_material_codes)
    else:
        available = _available_material_codes(application)
    missing = [c for c in required if c not in available]
    materials = tuple({
        "code": c,
        "name": risk_mod.MATERIALS[c]["name"],
        "level": risk_mod.MATERIALS[c]["level"],
        "uploaded": c in available,
    } for c in required)
    if missing:
        findings.append(build_finding(
            "P-MAT-001", "material", WARN,
            f"缺少建议材料：{', '.join(missing)}",
            advice="请在「机型与附件」上传对应材料，避免审核退件。",
            evidence={"required": required, "missing": missing},
        ))
    else:
        findings.append(build_finding(
            "P-MAT-002", "material", PASS,
            "必备 / 条件材料已齐备（按附件类别推断）",
            evidence={"required": required},
        ))

    # 机型类别推断（取编队中最大起飞重量）
    heaviest = max(
        (d.max_takeoff_weight_g or 0 for d in application.drones.all()),
        default=0,
    )
    uav = risk_mod.classify_uav(
        max_takeoff_weight_kg=heaviest,
        max_altitude_agl=height["alt_upper_agl"],
    )
    findings.append(build_finding(
        "P-UAV-001", "uav", PASS,
        f"推断机型类别：{uav['category']}"
        + ("（需特殊审批）" if uav["needs_special_approval"] else ""),
        evidence={"category": uav["category"],
                  "needs_special_approval": uav["needs_special_approval"]},
    ))

    # 风险评分
    risk = risk_mod.assess_risk(
        formation_count=application.drone_total,
        expected_audience=application.expected_audience,
        alt_upper_agl=height["alt_upper_agl"],
        is_night=application.is_night,
        strictest_strictness=strictest,
    )
    recommendation = risk_mod.recommendation_for_risk(
        risk.level,
        expected_audience=application.expected_audience,
        is_night=application.is_night,
        strictest_strictness=strictest,
        config=cfg,
    )

    # 综合等级
    order = {PASS: 0, WARN: 1, BLOCK: 2}
    level = "none"
    for f in findings:
        if order.get(f.level, 0) > order.get(level, 0):
            level = f.level
    if conflict is not None and conflict.blocked:
        level = BLOCKING
    elif conflict is not None and conflict.level == WARNING and level not in (BLOCKING, BLOCK):
        level = WARNING

    return PrecheckResult(
        level=level, conflict=conflict, risk=risk,
        findings=tuple(findings), materials=materials,
        recommendation=recommendation, checked_at=now,
    )
