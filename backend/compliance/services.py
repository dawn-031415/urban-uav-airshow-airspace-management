"""规则引擎与 Django ORM 之间的适配层。

纯函数（geometry.py / rules.py）不感知数据库；本模块负责：
- 把 AirspaceZone / NoFlyZone 读成参考平台 readZones() 的结构；
- 把 FlightApplication 读成参考平台 applications 行的结构；
- 读取运行时配置、已核验材料与地形样本；
- 组合预检结果并写回申请单；
- 提供工作台 KPI、分析图表与指挥中心大屏所需的数据。
"""
from __future__ import annotations

import hashlib
from collections import Counter
from datetime import timedelta
from typing import Iterable

from django.db.models import Count, Q
from django.utils import timezone

from airspace.models import AirspaceZone, NoFlyZone
from applications.models import Attachment, FlightApplication

from . import geometry as geo
from . import rules
from .models import MaterialFile, Notification, RuntimeSetting, TerrainSample

# 附件类别 -> 参考材料编码（本项目附件体系与 M01~M09 的部分对应）
ATTACHMENT_TO_MATERIAL = {
    Attachment.Category.PLAN: ["M01"],
    Attachment.Category.LICENSE: ["M02"],
    Attachment.Category.INSURANCE: ["M04"],
    Attachment.Category.OTHER: [],
}


def runtime_config() -> dict:
    return RuntimeSetting.runtime_config()


def reference_zones(*, include_no_fly: bool = True) -> list[dict]:
    """参考 db.js readZones()：按 strictness 降序（规则引擎内部还会再排一次）。"""
    zones = [z.as_reference_dict() for z in AirspaceZone.objects.filter(is_active=True)]
    if include_no_fly:
        now = timezone.now()
        zones.extend(
            z.as_reference_dict()
            for z in NoFlyZone.objects.filter(is_active=True)
            if z.active_at(now)
        )
    return sorted(zones, key=lambda z: -(z.get("strictness") or 0))


def verified_material_codes(user=None, application=None) -> list[str]:
    """已核验材料编码 = 材料库文件 + 申请单附件类别推断。"""
    codes: set[str] = set()
    if user is not None and user.is_authenticated:
        codes.update(MaterialFile.objects.filter(user=user)
                     .values_list("code", flat=True))
    if application is not None:
        codes.update(application.materials_json or [])
        for att in application.attachments.all():
            codes.update(ATTACHMENT_TO_MATERIAL.get(att.category, []))
    return sorted(codes)


def build_context(user=None, application=None, *, config=None) -> dict:
    return {
        "zones": reference_zones(),
        "config": config or runtime_config(),
        "verifiedMaterialCodes": verified_material_codes(user, application),
    }


def estimate_terrain(lng: float, lat: float) -> dict:
    """反距离加权插值地形高程（参考 terrain_samples 表的使用方式）。"""
    samples = list(TerrainSample.objects.all().values(
        "name", "lng", "lat", "elevation_m", "source")[:200])
    if not samples:
        return {"lng": lng, "lat": lat, "elevationM": 0.0,
                "source": "DEFAULT", "samples": 0}
    ranked = sorted(
        samples,
        key=lambda s: geo.distance_meters({"lng": lng, "lat": lat},
                                          {"lng": s["lng"], "lat": s["lat"]}),
    )[:5]
    numerator = denominator = 0.0
    for s in ranked:
        dist = geo.distance_meters({"lng": lng, "lat": lat},
                                   {"lng": s["lng"], "lat": s["lat"]})
        weight = 1 / max(50.0, dist) ** 2
        numerator += s["elevation_m"] * weight
        denominator += weight
    nearest = ranked[0]
    return {
        "lng": lng, "lat": lat,
        "elevationM": round(numerator / denominator, 2) if denominator else 0.0,
        "source": nearest["source"], "samples": len(ranked),
        "nearest": {"name": nearest["name"], "lng": nearest["lng"],
                    "lat": nearest["lat"]},
    }


def _slot_competitors(application=None) -> list[dict]:
    """已受理 / 已批复的申请，作为时间槽容量检测的存量。"""
    qs = FlightApplication.objects.filter(
        status__in=[FlightApplication.Status.SUBMITTED,
                    FlightApplication.Status.APPROVED]
    )
    if application is not None and application.pk:
        qs = qs.exclude(pk=application.pk)
    out = []
    for app in qs[:500]:
        out.append({
            "application_no": app.application_no,
            "start_time": app.start_time.isoformat(),
            "end_time": app.end_time.isoformat(),
            "alt_lower_agl": app.alt_lower_agl if app.alt_lower_agl is not None else 0,
            "alt_upper_agl": app.alt_upper_agl
                             if app.alt_upper_agl is not None else app.max_altitude_m,
            "max_altitude_m": app.max_altitude_m,
        })
    return out


def precheck_payload(body: dict, *, user=None, config=None,
                     with_slot: bool = True) -> dict:
    """对任意申请载荷做参考规则预审（不落库）。"""
    context = build_context(user=user, config=config)
    result = rules.precheck(body, context)
    if with_slot:
        payload = result["normalized"]
        result["slot"] = rules.check_slot_capacity(
            payload, _slot_competitors(), context["zones"], context["config"])
    return result


def precheck_application(application: FlightApplication,
                         *, with_spatial: bool = True) -> dict:
    """对已保存的申请单做预审，并附带既有 C-01~C-08 空间冲突结果。

    with_spatial=False 供 submit 事务使用：调用方会自己跑一次
    check_conflicts() 并持有 ConflictResult 对象写回申请单，避免重复查询。
    """
    from applications.services.conflict import check_conflicts

    body = application.as_reference_payload()
    context = build_context(user=application.applicant, application=application)
    result = rules.precheck(body, context)
    result["normalized"] = body
    result["applicationId"] = application.pk
    result["applicationNo"] = application.application_no
    result["slot"] = rules.check_slot_capacity(
        result["normalized"], _slot_competitors(application),
        context["zones"], context["config"])
    if with_spatial:
        try:
            conflict = check_conflicts(application)
            result["spatialConflict"] = conflict.to_snapshot()
        except ValueError as exc:
            result["spatialConflict"] = {"level": "none", "items": [],
                                         "error": str(exc)}
    return result


def apply_precheck_result(application: FlightApplication, result: dict) -> None:
    """把预审结论写回申请单（不主动 save，由调用方在事务内保存）。"""
    risk = result.get("risk") or {}
    computed = result.get("computed") or {}
    height = computed.get("height") or {}
    level_map = {"LOW": "low", "MEDIUM": "medium", "HIGH": "high",
                 "CRITICAL": "critical"}
    application.risk_score = risk.get("score")
    application.risk_level = level_map.get(risk.get("level"), "unrated")
    application.risk_factors = risk.get("factors") or {}
    application.precheck_json = {
        "overallLevel": result.get("overallLevel"),
        "ruleVersion": result.get("ruleVersion"),
        "checkedAt": timezone.now().isoformat(),
        "findings": result.get("findings"),
        "checklist": result.get("checklist"),
        "computed": computed,
        "slot": result.get("slot"),
    }
    application.approval_route_json = result.get("route") or {}
    application.uav_category = computed.get("effectiveCategory") or ""
    application.alt_lower_agl = height.get("altLowerAgl")
    application.alt_upper_agl = height.get("altUpperAgl")
    application.materials_json = (result.get("normalized") or {}).get("materials") or []


def next_filing_no() -> str:
    """批复备案编号：BA-年份-四位流水（参考 seed 的 BA-360100-2026-001）。"""
    year = timezone.localdate().year
    prefix = f"BA-{year}-"
    last = (FlightApplication.objects
            .filter(filing_no__startswith=prefix)
            .order_by("-filing_no")
            .values_list("filing_no", flat=True)
            .first())
    seq = int(last[-4:]) + 1 if last and last[-4:].isdigit() else 1
    return f"{prefix}{seq:04d}"


def _scoped_queryset(user=None):
    qs = FlightApplication.objects.all()
    if user is not None and user.is_authenticated and not getattr(user, "is_reviewer", False):
        qs = qs.filter(applicant=user)
    return qs


def dashboard_stats(user=None) -> dict:
    """工作台 KPI（参考 CSS 的 .kpi-grid 四卡 + 列表卡片）。"""
    qs = _scoped_queryset(user)
    now = timezone.now()
    status_counts = Counter(qs.values_list("status", flat=True))
    risk_counts = Counter(qs.exclude(risk_score__isnull=True)
                          .values_list("risk_level", flat=True))
    approved = qs.filter(status=FlightApplication.Status.APPROVED)
    upcoming = qs.filter(start_time__gte=now,
                         start_time__lte=now + timedelta(days=7),
                         status__in=[FlightApplication.Status.SUBMITTED,
                                     FlightApplication.Status.APPROVED])
    unread = Notification.objects.filter(
        Q(user=user) | Q(user__isnull=True), read_at__isnull=True
    ).count() if user is not None and user.is_authenticated else 0
    avg_risk = (round(sum(v for v in qs.exclude(risk_score__isnull=True)
                          .values_list("risk_score", flat=True)) /
                      max(1, qs.exclude(risk_score__isnull=True).count()), 1))
    return {
        "generatedAt": now.isoformat(),
        "kpis": {
            "total": qs.count(),
            "pending": status_counts.get(FlightApplication.Status.SUBMITTED, 0),
            "approved": status_counts.get(FlightApplication.Status.APPROVED, 0),
            "returned": status_counts.get(FlightApplication.Status.RETURNED, 0),
            "highRisk": risk_counts.get("high", 0) + risk_counts.get("critical", 0),
            "averageRisk": avg_risk,
            "upcoming7d": upcoming.count(),
            "zones": AirspaceZone.objects.filter(is_active=True).count(),
            "noFlyZones": NoFlyZone.objects.filter(is_active=True).count(),
            "unreadNotifications": unread,
            "materials": MaterialFile.objects.count(),
            "terrainSamples": TerrainSample.objects.count(),
        },
        "statusDistribution": dict(status_counts),
        "riskDistribution": dict(risk_counts),
        "upcoming": [
            {"id": a.pk, "title": a.title,
             "applicationNo": a.application_no,
             "startTime": a.start_time.isoformat(),
             "status": a.status, "riskLevel": a.risk_level,
             "riskScore": a.risk_score}
            for a in upcoming.order_by("start_time")[:8]
        ],
        "approvalRate": round(
            status_counts.get(FlightApplication.Status.APPROVED, 0)
            / max(1, approved.count() + status_counts.get(
                FlightApplication.Status.REJECTED, 0)) * 100, 1),
    }


def analytics() -> dict:
    """分析页 / 指挥中心：趋势、风险分布、空域利用率、时段热力图。"""
    now = timezone.now()
    days = [(now - timedelta(days=i)).date() for i in range(6, -1, -1)]
    trend = []
    for day in days:
        trend.append({
            "date": day.isoformat(),
            "count": FlightApplication.objects.filter(created_at__date=day).count(),
        })
    risk_counts = Counter(FlightApplication.objects
                          .exclude(risk_level="unrated")
                          .values_list("risk_level", flat=True))
    zones = AirspaceZone.objects.filter(is_active=True)
    utilization = []
    for zone in zones:
        used = FlightApplication.objects.filter(zone=zone).count()
        utilization.append({
            "code": zone.code, "name": zone.name, "used": used,
            "capacity": zone.capacity,
            "percent": min(100, round(used / max(1, zone.capacity) * 100)),
            "color": zone.color,
        })
    # 7 天 × 6 个时段的申请热度（参考 CSS .heatmap）
    heatmap = []
    for day in days:
        row = {"date": day.isoformat(), "cells": []}
        for slot in range(6):
            start_hour = slot * 4
            row["cells"].append({
                "slot": f"{start_hour:02d}:00-{start_hour + 4:02d}:00",
                "count": FlightApplication.objects.filter(
                    start_time__date=day,
                    start_time__hour__gte=start_hour,
                    start_time__hour__lt=start_hour + 4,
                ).count(),
            })
        heatmap.append(row)
    return {
        "trend": trend,
        "riskDistribution": dict(risk_counts),
        "airspaceUtilization": utilization,
        "heatmap": heatmap,
        "generatedAt": now.isoformat(),
    }


def flight_markers() -> list[dict]:
    """指挥中心地图标记（参考 .command-map-marker）。"""
    now = timezone.now()
    qs = FlightApplication.objects.filter(
        start_time__gte=now - timedelta(hours=2),
        start_time__lte=now + timedelta(days=1),
        status__in=[FlightApplication.Status.SUBMITTED,
                    FlightApplication.Status.APPROVED],
    ).select_related("applicant")[:60]
    markers = []
    for app in qs:
        payload = app.as_reference_payload()
        markers.append({
            "id": app.pk,
            "title": app.title,
            "applicationNo": app.application_no,
            "lng": payload.get("centerLng"),
            "lat": payload.get("centerLat"),
            "status": app.status,
            "riskLevel": app.risk_level,
            "riskScore": app.risk_score,
            "startTime": app.start_time.isoformat(),
        })
    return markers


def sha256_of(uploaded_file) -> str:
    """计算上传文件 SHA-256（参考 material_files.sha256）。"""
    digest = hashlib.sha256()
    for chunk in uploaded_file.chunks():
        digest.update(chunk)
    uploaded_file.seek(0)
    return digest.hexdigest()


def validate_upload(uploaded) -> str | None:
    """上传白名单校验（B2-09）；返回 None 表示通过，否则返回错误信息。

    MIME 与扩展名双校验，配置见 settings.UPLOAD_ALLOWED_MIME / _EXT。
    已知边界：部分浏览器会把 .docx 报成 application/octet-stream，
    此时扩展名在白名单即放行（仍由后端记录真实 mime_type）。
    """
    from django.conf import settings

    ext = (uploaded.name.rsplit(".", 1)[-1] if "." in uploaded.name else "").lower()
    mime = (getattr(uploaded, "content_type", "") or "").split(";", 1)[0].strip().lower()
    ext_ok = bool(ext) and ext in settings.UPLOAD_ALLOWED_EXT
    mime_ok = mime in settings.UPLOAD_ALLOWED_MIME
    generic = mime in ("application/octet-stream", "")
    if not ext_ok:
        return "文件扩展名不在允许列表"
    if not mime_ok and not generic:
        return "文件 MIME 类型不在允许列表"
    return None
