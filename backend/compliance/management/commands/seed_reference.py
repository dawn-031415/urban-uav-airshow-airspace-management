"""导入参考平台的演示数据：运行时配置、地形样本、材料文件、分级空域、通知。

对应参考 ``src/db.js`` 的 seedSettings / seedTerrainSamples /
seedDemoMaterials / seedAirspace / seedApplications。

用法：
    python manage.py seed_reference
    python manage.py seed_reference --with-applications   # 额外生成 3 条演示申请

⚠️ 所有坐标与高程均为虚构演示值，仅用于本地开发与验收。
   默认不生成申请单，避免污染既有 C-01~C-08 冲突检测的存量用例。
"""
import hashlib

from django.contrib.auth import get_user_model
from django.contrib.gis.geos import MultiPolygon, Polygon
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from airspace.models import (REFERENCE_COLORS, REFERENCE_STRICTNESS,
                             REFERENCE_ZONE_TYPES, AirspaceZone)
from compliance.models import (MaterialFile, Notification, RuntimeSetting,
                               TerrainSample)
from compliance.rules import DEFAULT_CONFIG, MATERIALS
from compliance.services import apply_precheck_result, precheck_payload

User = get_user_model()

BASE_LON, BASE_LAT = 120.1500, 30.2500

# 参考 seedTerrainSamples：17 个地形采样点（本项目改为围绕演示城市的虚构值）
TERRAIN_SAMPLES = [
    ("演示城北", 0.000, 0.030, 25), ("演示城东", 0.060, 0.020, 15),
    ("演示城东北", 0.045, 0.045, 60), ("演示东郊", 0.100, 0.010, 50),
    ("演示东部山地", 0.140, 0.015, 90), ("演示东南", 0.120, -0.040, 80),
    ("演示东南高地", 0.135, -0.015, 800), ("演示南郊", 0.040, -0.035, 45),
    ("演示西南", -0.030, -0.055, 60), ("演示西部", -0.090, -0.060, 90),
    ("演示西部高地", -0.105, -0.080, 500), ("演示西北", -0.060, -0.070, 45),
    ("演示西郊", -0.145, -0.080, 120), ("演示南部", -0.020, -0.110, 70),
    ("演示西南高地", -0.100, -0.135, 700), ("演示南端", -0.030, -0.190, 110),
    ("演示南岭", -0.050, -0.280, 220),
]

# 参考 seedAirspace：补齐六级分级的后四类（前两类在 seed_demo 的 ZONE-A/B/C 中）
EXTRA_ZONES = [
    {
        "code": "JX-PF-DEMO-001", "name": "演示滨江表演空域",
        "zone_type": AirspaceZone.ZoneType.PERFORMANCE,
        "center": (BASE_LON + 0.100, BASE_LAT + 0.060), "half": (0.012, 0.010),
        "min_altitude_m": 30, "max_altitude_m": 180, "capacity": 2,
        "rule_text": "表演优先空域，真高 30-180 米，需提前 7 个工作日申报。",
        "source": "演示空域划设方案",
    },
    {
        "code": "JX-RS-DEMO-001", "name": "演示生态限制空域",
        "zone_type": AirspaceZone.ZoneType.RESTRICTED,
        "center": (BASE_LON - 0.100, BASE_LAT - 0.060), "half": (0.012, 0.010),
        "min_altitude_m": 0, "max_altitude_m": 120, "capacity": 1,
        "rule_text": "限制区：须逐案征求管理单位意见。",
        "source": "演示空域划设方案",
    },
    {
        "code": "JX-TC-DEMO-001", "name": "演示临时管制空域",
        "zone_type": AirspaceZone.ZoneType.TEMPORARY,
        "center": (BASE_LON + 0.100, BASE_LAT - 0.060), "half": (0.012, 0.010),
        "min_altitude_m": 0, "max_altitude_m": 300, "capacity": 1,
        "rule_text": "临时管制时段内禁止飞行，解除后自动恢复。",
        "source": "演示管制通告",
    },
]


def _square(center, half):
    lon, lat = center
    dlon, dlat = half
    ring = ((lon - dlon, lat - dlat), (lon + dlon, lat - dlat),
            (lon + dlon, lat + dlat), (lon - dlon, lat + dlat),
            (lon - dlon, lat - dlat))
    return MultiPolygon(Polygon(ring), srid=4326)


class Command(BaseCommand):
    help = "导入参考平台的配置 / 地形 / 材料 / 分级空域 / 通知演示数据"

    def add_arguments(self, parser):
        parser.add_argument(
            "--with-applications", action="store_true",
            help="额外生成 3 条演示申请（默认不生成，避免干扰冲突检测验收）",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        self._seed_settings()
        self._seed_terrain()
        self._seed_zones()
        self._seed_materials()
        self._seed_notifications()
        if options["with_applications"]:
            self._seed_applications()
        self.stdout.write(self.style.SUCCESS("\n参考平台演示数据导入完成。"))

    # ---- settings（参考 seedSettings） ----
    def _seed_settings(self):
        RuntimeSetting.objects.get_or_create(
            key="runtime", defaults={"value_json": DEFAULT_CONFIG})
        RuntimeSetting.objects.get_or_create(
            key="uavThresholds",
            defaults={"value_json": {"microMaxKg": 0.25, "lightMaxKg": 4,
                                     "smallMaxKg": 15, "mediumMaxKg": 150,
                                     "note": "按最大起飞重量分级"}})
        self.stdout.write(self.style.SUCCESS("[OK] settings：runtime / uavThresholds"))

    # ---- terrain_samples（参考 seedTerrainSamples） ----
    def _seed_terrain(self):
        if TerrainSample.objects.exists():
            self.stdout.write("[跳过] terrain_samples 已有数据")
            return
        for name, dx, dy, elevation in TERRAIN_SAMPLES:
            TerrainSample.objects.create(
                name=name, lng=BASE_LON + dx, lat=BASE_LAT + dy,
                elevation_m=elevation, source="SERVER_TERRAIN_SAMPLE")
        self.stdout.write(self.style.SUCCESS(
            f"[OK] terrain_samples：{len(TERRAIN_SAMPLES)} 个采样点"))

    # ---- airspace_zones：参考 seedAirspace 的六级分级 ----
    def _seed_zones(self):
        for zone in AirspaceZone.objects.all():
            expected = REFERENCE_STRICTNESS[REFERENCE_ZONE_TYPES.get(
                zone.zone_type, "SUITABLE")]
            update = []
            if zone.strictness != expected:
                zone.strictness = expected
                update.append("strictness")
            if not zone.version:
                zone.version = "jx-2026.11.07-r2"
                update.append("version")
            if not zone.rule_text and zone.description:
                zone.rule_text = zone.description
                update.append("rule_text")
            if not zone.source:
                zone.source = "演示空域划设方案"
                update.append("source")
            if update:
                zone.save(update_fields=update + ["updated_at"])
        for spec in EXTRA_ZONES:
            obj, created = AirspaceZone.objects.get_or_create(
                code=spec["code"],
                defaults={
                    "name": spec["name"], "zone_type": spec["zone_type"],
                    "boundary": _square(spec["center"], spec["half"]),
                    "min_altitude_m": spec["min_altitude_m"],
                    "max_altitude_m": spec["max_altitude_m"],
                    "capacity": spec["capacity"],
                    "strictness": REFERENCE_STRICTNESS[
                        REFERENCE_ZONE_TYPES[spec["zone_type"]]],
                    "rule_text": spec["rule_text"], "source": spec["source"],
                    "color": REFERENCE_COLORS[spec["zone_type"]],
                    "version": "jx-2026.11.07-r2", "is_active": True,
                },
            )
            self.stdout.write(f"[{'新建' if created else '跳过'}] 空域：{obj}")
        self.stdout.write(self.style.SUCCESS("[OK] airspace_zones：六级分级已就绪"))

    # ---- material_files（参考 seedDemoMaterials，含 SHA-256） ----
    def _seed_materials(self):
        applicant = User.objects.filter(username="applicant01").first()
        if applicant is None:
            self.stdout.write("[跳过] material_files：请先运行 seed_demo 建账号")
            return
        if MaterialFile.objects.filter(user=applicant).exists():
            self.stdout.write("[跳过] material_files 已有数据")
            return
        for code, meta in MATERIALS.items():
            content = (f"%PDF-1.4\n% Demo evidence for {code}\n"
                       f"% {meta['name']}\n%%EOF\n").encode("utf-8")
            obj = MaterialFile(
                user=applicant, code=code,
                original_name=f"{code}_{meta['name']}.pdf",
                mime_type="application/pdf", size_bytes=len(content),
                sha256=hashlib.sha256(content).hexdigest(),
            )
            obj.file.save(f"demo/{applicant.username}/{code}.pdf",
                          ContentFile(content), save=True)
        self.stdout.write(self.style.SUCCESS(
            f"[OK] material_files：{len(MATERIALS)} 份演示材料（含 SHA-256）"))

    # ---- notifications（参考 notifications 表） ----
    def _seed_notifications(self):
        if Notification.objects.exists():
            self.stdout.write("[跳过] notifications 已有数据")
            return
        applicant = User.objects.filter(username="applicant01").first()
        Notification.objects.create(
            user=applicant, title="欢迎使用低空运行管理平台",
            content="可在「申请审核流程」中新建草稿并运行合规预审，系统会给出风险评分与材料清单。",
            level=Notification.Level.INFO)
        Notification.objects.create(
            user=None, title="规则库已更新至 jx-2026.11.07-r2",
            content="新增 CMP-ZONE / CMP-ALT / CMP-TIME / CMP-SCALE / CMP-MAT / CMP-UAV 合规判定。",
            level=Notification.Level.SUCCESS)
        Notification.objects.create(
            user=None, title="法定申报时限提醒",
            content="飞行活动申请须于起飞前 1 日 12:00 前提交，建议预留 7~15 个工作日。",
            level=Notification.Level.WARN)
        self.stdout.write(self.style.SUCCESS("[OK] notifications：3 条"))

    # ---- applications（参考 seedApplications，默认不执行） ----
    def _seed_applications(self):
        from datetime import timedelta
        from applications.models import FlightApplication

        applicant = User.objects.filter(username="applicant01").first()
        if applicant is None:
            return
        now = timezone.now()
        specs = [
            ("滨江之夜灯光表演", 320, 6500, True, 30, FlightApplication.Status.APPROVED),
            ("跨年无人机编队预演", 800, 12000, True, 31, FlightApplication.Status.SUBMITTED),
            ("城市航拍训练", 80, 300, False, 32, FlightApplication.Status.REJECTED),
        ]
        for title, formation, audience, night, offset, status in specs:
            if FlightApplication.objects.filter(title=title).exists():
                continue
            start = now + timedelta(days=offset, hours=11)
            body = {
                "activityName": title, "organizer": "演示文化传媒有限公司",
                "activityType": "performance",
                "centerLng": BASE_LON, "centerLat": BASE_LAT,
                "takeoffLng": BASE_LON, "takeoffLat": BASE_LAT,
                "altLower": 50, "altUpper": 95,
                "startTime": start.isoformat(),
                "endTime": (start + timedelta(minutes=30)).isoformat(),
                "formationCount": formation, "expectedAudience": audience,
                "isNight": night, "maxTakeoffWeightKg": 15, "maxSpeedMs": 15,
                "materials": ["M01", "M02", "M03", "M04", "M05", "M07", "M09"],
            }
            result = precheck_payload(body, user=applicant)
            app = FlightApplication(
                applicant=applicant, title=title, purpose="performance",
                organizer=body["organizer"], activity_type="performance",
                flight_area=_square((BASE_LON, BASE_LAT), (0.006, 0.004)),
                center_lng=BASE_LON, center_lat=BASE_LAT,
                takeoff_lng=BASE_LON, takeoff_lat=BASE_LAT,
                start_time=start, end_time=start + timedelta(minutes=30),
                max_altitude_m=95, alt_lower_m=50,
                drone_total=formation, expected_audience=audience,
                is_night=night, status=status,
                application_no=None if status == FlightApplication.Status.DRAFT
                else f"YS-DEMO-{formation:04d}",
                description="参考平台 seedApplications 演示数据（虚构）",
            )
            app.save()
            apply_precheck_result(app, result)
            app.save()
        self.stdout.write(self.style.SUCCESS("[OK] applications：3 条演示申请"))
