"""导入演示用种子数据：3 个空域分区 + 3 个禁飞区 + 四类测试账号。

⚠️ 几何坐标均为虚构演示数据，仅用于本地开发与验收，不代表真实城市空域。
   坐标系 WGS84（EPSG:4326）。

用法：
    python manage.py seed_demo            # 幂等导入（已存在则跳过）
    python manage.py seed_demo --reset    # 先清空再导入（仅限开发环境）
"""

from django.contrib.auth import get_user_model
from django.contrib.gis.geos import MultiPolygon, Polygon
from django.core.management.base import BaseCommand
from django.db import transaction

from airspace.models import AirspaceZone, NoFlyZone

User = get_user_model()

# 演示区域基准点（虚构城市中心）
BASE_LON, BASE_LAT = 120.1500, 30.2500

# 1 度纬度 ≈ 111 km；该纬度上 1 度经度 ≈ 96 km
ZONES = [
    {
        "code": "ZONE-A",
        "name": "中心表演核心区",
        "zone_type": AirspaceZone.ZoneType.FREE,
        "center": (BASE_LON, BASE_LAT),
        "half": (0.020, 0.023),          # 约 ±2 km
        "min_altitude_m": 30,
        "max_altitude_m": 120,
        "description": "城市核心区，允许商业表演，真高 30-120 米。",
    },
    {
        "code": "ZONE-B",
        "name": "东侧滨江表演区",
        "zone_type": AirspaceZone.ZoneType.FREE,
        "center": (BASE_LON + 0.050, BASE_LAT + 0.005),
        "half": (0.018, 0.020),
        "min_altitude_m": 30,
        "max_altitude_m": 150,
        "description": "滨江开阔地带，可放宽至 150 米。",
    },
    {
        "code": "ZONE-C",
        "name": "西侧临时管控区",
        "zone_type": AirspaceZone.ZoneType.CONTROLLED,
        "center": (BASE_LON - 0.048, BASE_LAT - 0.004),
        "half": (0.016, 0.018),
        "min_altitude_m": 0,
        "max_altitude_m": 60,
        "description": "常态化管控区，需专项审批后方可飞行。",
    },
]

NO_FLY_ZONES = [
    {
        "name": "演示机场净空保护区",
        "category": NoFlyZone.Category.AIRPORT,
        "center": (BASE_LON + 0.030, BASE_LAT + 0.045),
        "half": (0.012, 0.010),
        "buffer_m": 3000,
        "legal_basis": "民用机场净空保护相关规定（演示）",
        "remark": "半径缓冲 3000 米内禁止飞行。",
    },
    {
        "name": "演示军事管理区",
        "category": NoFlyZone.Category.MILITARY,
        "center": (BASE_LON - 0.012, BASE_LAT + 0.038),
        "half": (0.010, 0.008),
        "buffer_m": 1000,
        "legal_basis": "军事设施保护相关规定（演示）",
        "remark": "缓冲 1000 米。",
    },
    {
        "name": "演示大型群众性活动场所",
        "category": NoFlyZone.Category.CROWD,
        "center": (BASE_LON + 0.004, BASE_LAT - 0.030),
        "half": (0.006, 0.005),
        "buffer_m": 500,
        "legal_basis": "大型群众性活动安全管理相关规定（演示）",
        "remark": "活动期间临时管制。",
    },
]

ACCOUNTS = [
    {
        "username": "applicant01", "password": "app123456",
        "real_name": "张三", "role": User.Role.APPLICANT,
        "user_type": User.UserType.PERSONAL, "phone": "13800000001",
    },
    {
        "username": "org01", "password": "org123456",
        "real_name": "李四", "role": User.Role.APPLICANT,
        "user_type": User.UserType.ORGANIZATION,
        "org_name": "演示文化传媒有限公司",
        "credit_code": "91330100MA2DEMO01X", "phone": "13800000002",
    },
    {
        "username": "reviewer01", "password": "rev123456",
        "real_name": "王五", "role": User.Role.REVIEWER,
        "user_type": User.UserType.ORGANIZATION,
        "org_name": "演示市空域管理机构", "phone": "13800000003",
    },
    {
        "username": "admin01", "password": "adm123456",
        "real_name": "赵六", "role": User.Role.ADMIN,
        "user_type": User.UserType.ORGANIZATION,
        "org_name": "演示市空域管理机构", "phone": "13800000004",
        "is_staff": True, "is_superuser": True,
    },
]


def _square(center, half):
    """由中心点和半宽生成约略矩形的 MultiPolygon（WGS84）。"""
    lon, lat = center
    dlon, dlat = half
    ring = (
        (lon - dlon, lat - dlat),
        (lon + dlon, lat - dlat),
        (lon + dlon, lat + dlat),
        (lon - dlon, lat + dlat),
        (lon - dlon, lat - dlat),
    )
    return MultiPolygon(Polygon(ring), srid=4326)


class Command(BaseCommand):
    help = "导入演示用空域、禁飞区与测试账号"

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset", action="store_true",
            help="导入前清空空域/禁飞区/账号（仅限开发环境）",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options["reset"]:
            self.stdout.write(self.style.WARNING("清空既有演示数据…"))
            NoFlyZone.objects.all().delete()
            AirspaceZone.objects.all().delete()
            User.objects.filter(username__in=[a["username"] for a in ACCOUNTS]).delete()

        for spec in ZONES:
            obj, created = AirspaceZone.objects.get_or_create(
                code=spec["code"],
                defaults={
                    "name": spec["name"],
                    "zone_type": spec["zone_type"],
                    "boundary": _square(spec["center"], spec["half"]),
                    "min_altitude_m": spec["min_altitude_m"],
                    "max_altitude_m": spec["max_altitude_m"],
                    "description": spec["description"],
                    "is_active": True,
                },
            )
            self._report("空域", obj, created)

        for spec in NO_FLY_ZONES:
            obj, created = NoFlyZone.objects.get_or_create(
                name=spec["name"],
                defaults={
                    "category": spec["category"],
                    "boundary": _square(spec["center"], spec["half"]),
                    "buffer_m": spec["buffer_m"],
                    "legal_basis": spec["legal_basis"],
                    "remark": spec["remark"],
                    "is_active": True,
                },
            )
            self._report("禁飞区", obj, created)

        for spec in ACCOUNTS:
            data = dict(spec)
            username = data.pop("username")
            password = data.pop("password")
            # 用 update_or_create 纠正历史账号：此前用 createsuperuser 建的
            # admin01 可能停留在默认 role=applicant，导致审批被判为申请者。
            data.setdefault("is_staff", False)
            data.setdefault("is_superuser", False)
            user, created = User.objects.update_or_create(
                username=username, defaults=data)
            user.set_password(password)
            user.save(update_fields=["password"])
            self.stdout.write(f"[{'新建' if created else '已校正'}] 账号：{user}")

        self.stdout.write(self.style.SUCCESS("\n种子数据导入完成。测试账号："))
        for spec in ACCOUNTS:
            self.stdout.write(
                f"  {spec['username']:<12} / {spec['password']:<10} "
                f"角色={spec['role']}")

    def _report(self, label, obj, created):
        mark = "新建" if created else "跳过"
        self.stdout.write(f"[{mark}] {label}：{obj}")
