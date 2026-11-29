"""C-02 ~ C-05 / C-07 规则级单测（T-C03，L1 + L2）。

约定：
- 只用 check_conflicts() 纯读函数，不经过 view，不依赖脏库；
- 每个用例自造空域 / 禁飞区 / 已批复申请，TestCase 事务隔离；
- 不修改 B 的 applications/tests.py，本文件独立被发现（tests_conflicts.py 以 test 开头）。
"""
from datetime import timedelta
from uuid import uuid4

from django.contrib.gis.geos import MultiPolygon, Polygon
from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from airspace.models import AirspaceZone, NoFlyZone

from .models import FlightApplication
from .services.conflict import (
    BLOCKING, WARNING, ConflictItem, check_conflicts, apply_check_result,
)

BASE_LON, BASE_LAT = 120.1500, 30.2500
NOFLY_LON, NOFLY_LAT = 120.2200, 30.3100
BUFFER_LON, BUFFER_LAT = 120.2240, 30.3100
NEAR_BUFFER_LON, NEAR_BUFFER_LAT = 120.2280, 30.3100
FAR_LON, FAR_LAT = 120.9000, 30.9000


def _square(lon, lat, dx, dy=None):
    dy = dx if dy is None else dy
    ring = ((lon - dx, lat - dy), (lon + dx, lat - dy),
            (lon + dx, lat + dy), (lon - dx, lat + dy),
            (lon - dx, lat - dy))
    return MultiPolygon(Polygon(ring), srid=4326)


def _multi_square(lon1, lat1, lon2, lat2, dx=0.001):
    def ring(lon, lat):
        return ((lon - dx, lat - dx), (lon + dx, lat - dx),
                (lon + dx, lat + dx), (lon - dx, lat + dx),
                (lon - dx, lat - dx))
    return MultiPolygon(Polygon(ring(lon1, lat1)),
                        Polygon(ring(lon2, lat2)), srid=4326)


class ConflictRuleTests(TestCase):
    """L1：五条待补测规则各至少一条规则级场景。L2：边界、级别汇总与去重。"""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="tcf_applicant", password="app123456",
            real_name="冲突测试申请者", role=User.Role.APPLICANT,
            user_type=User.UserType.PERSONAL)

        cls.zone_base = AirspaceZone.objects.create(
            code="TCF-ZONE-BASE", name="测试适飞区A",
            zone_type=AirspaceZone.ZoneType.FREE,
            boundary=_square(BASE_LON, BASE_LAT, 0.030),
            min_altitude_m=0, max_altitude_m=120, is_active=True)
        cls.zone_nofly = AirspaceZone.objects.create(
            code="TCF-ZONE-NF", name="测试适飞区B",
            zone_type=AirspaceZone.ZoneType.FREE,
            boundary=_square(NOFLY_LON, NOFLY_LAT, 0.020),
            min_altitude_m=0, max_altitude_m=120, is_active=True)
        cls.zone_buffer = AirspaceZone.objects.create(
            code="TCF-ZONE-BUF", name="测试适飞区C",
            zone_type=AirspaceZone.ZoneType.FREE,
            boundary=_square(BUFFER_LON, BUFFER_LAT, 0.010),
            min_altitude_m=0, max_altitude_m=120, is_active=True)

        cls.nofly_intersect = NoFlyZone.objects.create(
            name="TCF 禁飞区A", category=NoFlyZone.Category.AIRPORT,
            boundary=_square(NOFLY_LON, NOFLY_LAT, 0.005),
            buffer_m=0, is_active=True)
        cls.nofly_buffer = NoFlyZone.objects.create(
            name="TCF 禁飞区B", category=NoFlyZone.Category.CROWD,
            boundary=_square(BUFFER_LON, BUFFER_LAT, 0.001),
            buffer_m=500, is_active=True)

    # ---------- 工具 ----------

    @staticmethod
    def _window(offset_days=3, duration_hours=2):
        start = timezone.now() + timedelta(days=offset_days)
        return start, start + timedelta(hours=duration_hours)

    def _app(self, lon, lat, start, end, *, status=FlightApplication.Status.DRAFT,
             alt=100, zone=None, dx=0.001):
        return FlightApplication.objects.create(
            application_no=f"TCF-{uuid4().hex[:10]}",
            applicant=self.user, title="冲突规则测试申请",
            flight_area=_square(lon, lat, dx),
            start_time=start, end_time=end, max_altitude_m=alt,
            zone=zone, status=status)

    @staticmethod
    def _codes(result):
        return [i.code for i in result.items]

    @staticmethod
    def _items(result, code):
        return [i for i in result.items if i.code == code]

    # ---------- L1：五条规则 ----------

    def test_c02_blocking_when_space_and_time_overlap(self):
        start, end = self._window()
        other = self._app(BASE_LON, BASE_LAT, start, end,
                          status=FlightApplication.Status.APPROVED)
        app = self._app(BASE_LON, BASE_LAT, start, end)
        result = check_conflicts(app)
        items = self._items(result, "C-02")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].level, BLOCKING)
        self.assertEqual(items[0].ref_type, "application")
        self.assertEqual(items[0].ref_id, other.pk)
        self.assertEqual(result.level, BLOCKING)
        self.assertTrue(result.blocked)

    def test_c03_warning_when_time_overlap_only(self):
        start, end = self._window()
        self._app(FAR_LON, FAR_LAT, start, end,
                  status=FlightApplication.Status.APPROVED)
        app = self._app(BASE_LON, BASE_LAT, start, end)
        result = check_conflicts(app)
        items = self._items(result, "C-03")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].level, WARNING)
        self.assertNotIn("C-02", self._codes(result))
        self.assertEqual(result.level, WARNING)

    def test_c04_warning_when_space_overlap_only(self):
        start, end = self._window()
        other_start, other_end = self._window(offset_days=6)
        other = self._app(BASE_LON, BASE_LAT, other_start, other_end,
                          status=FlightApplication.Status.APPROVED)
        app = self._app(BASE_LON, BASE_LAT, start, end)
        result = check_conflicts(app)
        items = self._items(result, "C-04")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].level, WARNING)
        self.assertEqual(items[0].ref_id, other.pk)
        self.assertNotIn("C-02", self._codes(result))
        self.assertEqual(result.level, WARNING)

    def test_c05_blocking_when_outside_all_free_zones(self):
        start, end = self._window()
        app = self._app(FAR_LON, FAR_LAT, start, end)
        result = check_conflicts(app)
        items = self._items(result, "C-05")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].level, BLOCKING)
        self.assertEqual(items[0].ref_type, "airspace_zone")
        self.assertIsNone(items[0].ref_id)
        self.assertEqual(result.level, BLOCKING)

    def test_c07_warning_when_within_buffer_but_not_intersecting(self):
        start, end = self._window()
        app = self._app(NEAR_BUFFER_LON, NEAR_BUFFER_LAT, start, end)
        result = check_conflicts(app)
        items = self._items(result, "C-07")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].level, WARNING)
        self.assertEqual(items[0].ref_id, self.nofly_buffer.pk)
        self.assertNotIn("C-01", self._codes(result))
        self.assertEqual(result.level, WARNING)

    # ---------- L2：边界、级别与去重 ----------

    def test_non_approved_applications_are_ignored(self):
        start, end = self._window()
        for status in (FlightApplication.Status.SUBMITTED,
                       FlightApplication.Status.REJECTED,
                       FlightApplication.Status.DRAFT):
            self._app(BASE_LON, BASE_LAT, start, end, status=status)
        app = self._app(BASE_LON, BASE_LAT, start, end)
        codes = self._codes(check_conflicts(app))
        self.assertNotIn("C-02", codes)
        self.assertNotIn("C-03", codes)
        self.assertNotIn("C-04", codes)

    def test_adjacent_time_boundary_is_not_c02(self):
        start, end = self._window()
        self._app(BASE_LON, BASE_LAT, start - timedelta(hours=2), start,
                  status=FlightApplication.Status.APPROVED)
        app = self._app(BASE_LON, BASE_LAT, start, end)
        codes = self._codes(check_conflicts(app))
        self.assertNotIn("C-02", codes)
        self.assertNotIn("C-03", codes)
        self.assertIn("C-04", codes)

    def test_c04_emits_one_item_per_conflicting_application(self):
        start, end = self._window()
        first_start, first_end = self._window(offset_days=6)
        second_start, second_end = self._window(offset_days=9)
        first = self._app(BASE_LON, BASE_LAT, first_start, first_end,
                          status=FlightApplication.Status.APPROVED)
        second = self._app(BASE_LON, BASE_LAT, second_start, second_end,
                           status=FlightApplication.Status.APPROVED)
        app = self._app(BASE_LON, BASE_LAT, start, end)
        items = self._items(check_conflicts(app), "C-04")
        self.assertEqual(len(items), 2)
        self.assertEqual({i.ref_id for i in items}, {first.pk, second.pk})

    def test_c01_blocking_when_intersecting_active_no_fly_zone(self):
        start, end = self._window()
        app = self._app(NOFLY_LON, NOFLY_LAT, start, end)
        result = check_conflicts(app)
        items = self._items(result, "C-01")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].level, BLOCKING)
        self.assertEqual(items[0].ref_id, self.nofly_intersect.pk)
        self.assertEqual(result.level, BLOCKING)

    def test_c01_ignores_inactive_no_fly_zone(self):
        self.nofly_intersect.is_active = False
        self.nofly_intersect.save(update_fields=["is_active"])
        start, end = self._window()
        app = self._app(NOFLY_LON, NOFLY_LAT, start, end)
        self.assertNotIn("C-01", self._codes(check_conflicts(app)))

    def test_c01_ignores_no_fly_zone_outside_effective_window(self):
        self.nofly_intersect.effective_to = timezone.now() - timedelta(days=1)
        self.nofly_intersect.save(update_fields=["effective_to"])
        start, end = self._window()
        app = self._app(NOFLY_LON, NOFLY_LAT, start, end)
        self.assertNotIn("C-01", self._codes(check_conflicts(app)))

    def test_c07_suppressed_for_same_zone_already_hit_by_c01(self):
        self.nofly_intersect.buffer_m = 500
        self.nofly_intersect.save(update_fields=["buffer_m"])
        start, end = self._window()
        app = self._app(NOFLY_LON, NOFLY_LAT, start, end)
        result = check_conflicts(app)
        self.assertIn("C-01", self._codes(result))
        self.assertFalse(any(i.code == "C-07"
                             and i.ref_id == self.nofly_intersect.pk
                             for i in result.items))

    def test_c07_ignores_inactive_buffer_zone(self):
        self.nofly_buffer.is_active = False
        self.nofly_buffer.save(update_fields=["is_active"])
        start, end = self._window()
        app = self._app(NEAR_BUFFER_LON, NEAR_BUFFER_LAT, start, end)
        self.assertNotIn("C-07", self._codes(check_conflicts(app)))

    def test_c07_ignores_zero_buffer(self):
        self.nofly_buffer.buffer_m = 0
        self.nofly_buffer.save(update_fields=["buffer_m"])
        start, end = self._window()
        app = self._app(NEAR_BUFFER_LON, NEAR_BUFFER_LAT, start, end)
        self.assertNotIn("C-07", self._codes(check_conflicts(app)))

    def test_c05_absent_when_no_active_free_zone_exists(self):
        AirspaceZone.objects.all().update(is_active=False)
        start, end = self._window()
        app = self._app(BASE_LON, BASE_LAT, start, end)
        self.assertNotIn("C-05", self._codes(check_conflicts(app)))

    def test_c05_triggered_when_covering_zone_is_inactive(self):
        self.zone_base.is_active = False
        self.zone_base.save(update_fields=["is_active"])
        start, end = self._window()
        app = self._app(BASE_LON, BASE_LAT, start, end)
        self.assertIn("C-05", self._codes(check_conflicts(app)))

    def test_c06_warning_when_altitude_exceeds_zone_limit(self):
        start, end = self._window()
        app = self._app(BASE_LON, BASE_LAT, start, end, alt=200)
        result = check_conflicts(app)
        items = self._items(result, "C-06")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].level, WARNING)
        self.assertEqual(items[0].ref_id, self.zone_base.pk)
        self.assertEqual(result.level, WARNING)

    def test_c06_auto_corrects_zone_without_conflict(self):
        start, end = self._window()
        app = self._app(BASE_LON, BASE_LAT, start, end, zone=self.zone_buffer)
        result = check_conflicts(app)
        self.assertNotIn("C-05", self._codes(result))
        self.assertEqual(app.zone_id, self.zone_base.pk)

    def test_c08_warns_for_short_lead_and_long_duration(self):
        start = timezone.now() + timedelta(hours=2)
        end = start + timedelta(hours=5)
        app = self._app(BASE_LON, BASE_LAT, start, end)
        result = check_conflicts(app)
        items = self._items(result, "C-08")
        self.assertEqual(len(items), 2)
        self.assertTrue(all(i.level == WARNING for i in items))
        self.assertEqual(result.level, WARNING)

    def test_snapshot_keeps_rule_version_and_timestamps(self):
        start, end = self._window()
        app = self._app(BASE_LON, BASE_LAT, start, end)
        result = check_conflicts(app)
        apply_check_result(app, result)
        snapshot = app.conflict_snapshot
        self.assertEqual(snapshot["rule_version"], "v1")
        self.assertIsNotNone(snapshot["checked_at"])
        self.assertEqual(snapshot["level"], "none")
        self.assertIsInstance(result.items, tuple)
        self.assertIsInstance(result.items or (), tuple)

    def test_check_conflicts_is_read_only(self):
        start, end = self._window()
        app = self._app(BASE_LON, BASE_LAT, start, end)
        before = FlightApplication.objects.count()
        check_conflicts(app)
        self.assertEqual(FlightApplication.objects.count(), before)

    def test_multipolygon_part_intersecting_no_fly_triggers_c01(self):  # FR-008 / FR-011
        start, end = self._window()
        app = self._app(BASE_LON, BASE_LAT, start, end)
        app.flight_area = _multi_square(
            BASE_LON, BASE_LAT, NOFLY_LON, NOFLY_LAT)
        app.save(update_fields=["flight_area"])
        result = check_conflicts(app)
        self.assertIn("C-01", self._codes(result))
        self.assertTrue(result.blocked)

    def test_multipolygon_part_outside_free_zone_triggers_c05(self):  # FR-008 / FR-009
        start, end = self._window()
        app = self._app(BASE_LON, BASE_LAT, start, end)
        app.flight_area = _multi_square(
            BASE_LON, BASE_LAT, FAR_LON, FAR_LAT)
        app.save(update_fields=["flight_area"])
        result = check_conflicts(app)
        self.assertIn("C-05", self._codes(result))
        self.assertTrue(result.blocked)

    def test_c08_exact_boundaries_do_not_warn(self):  # FR-008
        start = timezone.now() + timedelta(hours=24, minutes=1)
        end = start + timedelta(hours=4)
        app = self._app(BASE_LON, BASE_LAT, start, end)
        result = check_conflicts(app)
        self.assertNotIn("C-08", self._codes(result))

    def test_missing_geometry_raises_value_error(self):
        start, end = self._window()
        # 构造未落库实例即可触发几何缺失校验，避免触碰 ck_app_area_required 约束
        app = FlightApplication(
            applicant=self.user, title="无区域申请",
            start_time=start, end_time=end, max_altitude_m=100)
        with self.assertRaises(ValueError):
            check_conflicts(app)
