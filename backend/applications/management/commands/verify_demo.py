"""数据模型与业务规则的端到端自测（对应设计说明书 8.3 节验收清单）。

用法：
    python manage.py verify_demo

所有测试数据都在事务内创建并回滚，不会污染数据库。
"""

from datetime import timedelta

from django.contrib.gis.geos import MultiPolygon, Polygon
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from airspace.models import AirspaceZone, NoFlyZone
from applications.models import FlightApplication
from applications.services.conflict import check_conflicts
from applications.services.transition import transition


class _Rollback(Exception):
    """用于回滚验证数据。"""


def _box(lon: float, lat: float, d: float) -> MultiPolygon:
    return MultiPolygon(
        Polygon(((lon - d, lat - d), (lon + d, lat - d),
                 (lon + d, lat + d), (lon - d, lat + d),
                 (lon - d, lat - d))),
        srid=4326,
    )


class Command(BaseCommand):
    help = "验证数据模型、冲突检测与状态机是否按设计工作"

    def handle(self, *args, **options):
        self.passed = 0
        self.failed = 0

        self._check_fixtures()

        try:
            with transaction.atomic():
                self._check_rules()
                raise _Rollback
        except _Rollback:
            pass

        total = self.passed + self.failed
        style = self.style.SUCCESS if self.failed == 0 else self.style.ERROR
        self.stdout.write(style(f"\n结果：{self.passed}/{total} 通过，{self.failed} 失败"))
        if self.failed:
            raise SystemExit(1)

    # ---------- 基础数据 ----------

    def _check_fixtures(self):
        zones = AirspaceZone.objects.filter(is_active=True).count()
        nofly = NoFlyZone.objects.filter(is_active=True).count()
        users = User.objects.count()
        self._expect("空域分区已导入（≥3）", zones >= 3, f"实际 {zones} 个")
        self._expect("禁飞区已导入（≥3）", nofly >= 3, f"实际 {nofly} 个")
        self._expect("测试账号已导入（≥4）", users >= 4, f"实际 {users} 个")

    # ---------- 冲突规则 ----------

    def _check_rules(self):
        applicant = User.objects.filter(username="applicant01").first()
        reviewer = User.objects.filter(username="reviewer01").first()
        if not applicant or not reviewer:
            self._expect("测试账号可用", False, "缺少 applicant01 / reviewer01")
            return

        now = timezone.now()
        zone_a = AirspaceZone.objects.filter(code="ZONE-A").first()
        if not zone_a:
            return

        # 场景 A：ZONE-A 中心、3 天后、100 米高 → 无冲突
        ok = self._new_app(applicant, zone_a, _box(120.1500, 30.2500, 0.001),
                           now + timedelta(days=3), now + timedelta(days=3, hours=2),
                           altitude=100, no="TMP-A")
        result = check_conflicts(ok)
        self._expect("场景A 合规申请无冲突", result.level == "none",
                     f"实际 {result.level}: {[i.code for i in result.items]}")

        # 场景 B：区域覆盖机场净空禁飞区 → C-01 阻断
        bad = self._new_app(applicant, None, _box(120.1800, 30.2950, 0.006),
                            now + timedelta(days=3), now + timedelta(days=3, hours=2),
                            altitude=100, no="TMP-B")
        result = check_conflicts(bad)
        codes = {i.code for i in result.items}
        self._expect("场景B 命中禁飞区 C-01", "C-01" in codes, f"命中规则 {sorted(codes)}")
        self._expect("场景B 判定为阻断", result.level == "blocking", f"实际 {result.level}")

        # 场景 C：距起飞不足 24 小时 → C-08 提示
        late = self._new_app(applicant, zone_a, _box(120.1500, 30.2500, 0.001),
                             now + timedelta(hours=2), now + timedelta(hours=3),
                             altitude=100, no="TMP-C")
        result = check_conflicts(late)
        codes = {i.code for i in result.items}
        self._expect("场景C 触发申报时限 C-08", "C-08" in codes, f"命中规则 {sorted(codes)}")

        # 场景 D：超出空域高度上限 → C-06 提示
        high = self._new_app(applicant, zone_a, _box(120.1500, 30.2500, 0.001),
                             now + timedelta(days=3), now + timedelta(days=3, hours=2),
                             altitude=200, no="TMP-D")
        result = check_conflicts(high)
        codes = {i.code for i in result.items}
        self._expect("场景D 超出高度 C-06", "C-06" in codes, f"命中规则 {sorted(codes)}")

        # 状态机：draft -submit-> submitted
        app = self._new_app(applicant, zone_a, _box(120.1500, 30.2500, 0.001),
                            now + timedelta(days=3), now + timedelta(days=3, hours=2),
                            altitude=100, no="")
        transition(app, "submit", actor=applicant)
        self._expect("状态机 draft → submitted",
                     app.status == FlightApplication.Status.SUBMITTED, app.status)
        self._expect("提交时自动生成受理编号",
                     bool(app.application_no) and app.application_no.startswith("FA"),
                     app.application_no)

        # 状态机：审核不填意见应被拒绝
        try:
            transition(app, "approve", actor=reviewer, opinion="")
            self._expect("审核意见必填", False, "未填意见却通过")
        except ValidationError:
            self._expect("审核意见必填", True, "")

        # 状态机：合法批复并留痕
        transition(app, "approve", actor=reviewer, opinion="同意，注意风力影响。")
        self._expect("状态机 submitted → approved",
                     app.status == FlightApplication.Status.APPROVED, app.status)
        self._expect("批复生成审核记录", app.reviews.count() == 1,
                     f"记录数 {app.reviews.count()}")

        # 状态机：非法迁移应被拒绝
        try:
            transition(app, "submit", actor=applicant)
            self._expect("非法迁移被拒绝", False, "approved 状态下 submit 未报错")
        except ValidationError:
            self._expect("非法迁移被拒绝", True, "")

    # ---------- 工具 ----------

    def _new_app(self, applicant, zone, area, start, end, *, altitude, no):
        return FlightApplication.objects.create(
            application_no=no or None,
            applicant=applicant,
            title="自测申请",
            zone=zone,
            flight_area=area,
            start_time=start,
            end_time=end,
            max_altitude_m=altitude,
            drone_total=10,
        )

    def _expect(self, name, ok, detail=""):
        if ok:
            self.passed += 1
            self.stdout.write(self.style.SUCCESS(f"  [通过] {name}"))
        else:
            self.failed += 1
            self.stdout.write(self.style.ERROR(f"  [失败] {name} {detail}"))
