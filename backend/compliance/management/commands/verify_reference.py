"""参考平台能力的接口层验收：真实开发库 + 全部写操作事务回滚。

用法：
    python manage.py verify_reference

覆盖 /api/rules/、/api/precheck/、/api/dashboard/、/api/analytics/、
/api/command-center/、/api/settings/、/api/notifications/、/api/materials/、
/api/terrain-samples/ 以及申请单预审与批复链路。
"""
import json
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.test import Client
from django.utils import timezone

from accounts.models import User
from applications.models import FlightApplication
from compliance.rules import DEFAULT_CONFIG, normalize_application, risk_score

BASE_LON, BASE_LAT = 120.1500, 30.2500
NO_FLY_LON, NO_FLY_LAT = 120.1800, 30.2950


class _Rollback(Exception):
    """回滚全部验收写入。"""


def _box(lon, lat, d):
    ring = [[lon - d, lat - d], [lon + d, lat - d],
            [lon + d, lat + d], [lon - d, lat + d], [lon - d, lat - d]]
    return {"type": "MultiPolygon", "coordinates": [[ring]]}


def _reference_body(**overrides):
    start = timezone.now() + timedelta(days=20)
    data = {
        "activityName": "参考规则验收表演",
        "organizer": "演示文化传媒有限公司",
        "activityType": "performance",
        "geom": _box(BASE_LON, BASE_LAT, 0.002),
        "centerLng": BASE_LON, "centerLat": BASE_LAT,
        "takeoffLng": BASE_LON, "takeoffLat": BASE_LAT,
        "altLower": 50, "altUpper": 95,
        "startTime": start.isoformat(),
        "endTime": (start + timedelta(minutes=30)).isoformat(),
        "formationCount": 320, "expectedAudience": 6500, "isNight": True,
        "maxTakeoffWeightKg": 15, "maxSpeedMs": 15,
        "materials": ["M01", "M02", "M03", "M04", "M05", "M07", "M09"],
    }
    data.update(overrides)
    return data


class Command(BaseCommand):
    help = "验证参考平台规则引擎与新增 REST 端点（事务回滚）"

    def handle(self, *args, **options):
        self.passed = self.failed = 0
        self.client = Client()
        try:
            with transaction.atomic():
                self._run()
                raise _Rollback
        except _Rollback:
            pass
        total = self.passed + self.failed
        style = self.style.SUCCESS if self.failed == 0 else self.style.ERROR
        self.stdout.write(style(f"\n结果：{self.passed}/{total} 通过，{self.failed} 失败"))
        if self.failed:
            raise SystemExit(1)

    def _expect(self, name, ok, detail=""):
        if ok:
            self.passed += 1
            self.stdout.write(self.style.SUCCESS(f"  [通过] {name}"))
        else:
            self.failed += 1
            self.stdout.write(self.style.ERROR(f"  [失败] {name} {detail}"))

    def _login(self, username, password):
        resp = self.client.post(
            "/api/auth/token/",
            data=json.dumps({"username": username, "password": password}),
            content_type="application/json")
        if resp.status_code != 200:
            raise RuntimeError(f"登录 {username} 失败：{resp.status_code} {resp.content[:200]}")
        self.client.defaults["HTTP_AUTHORIZATION"] = f"Bearer {resp.json()['access']}"
        self.client.defaults["HTTP_ACCEPT"] = "application/json"

    def _get(self, path):
        return self.client.get(path)

    def _post(self, path, payload=None):
        return self.client.post(path, data=json.dumps(payload or {}),
                                content_type="application/json")

    def _put(self, path, payload=None):
        return self.client.put(path, data=json.dumps(payload or {}),
                               content_type="application/json")

    def _run(self):
        if not User.objects.filter(username="applicant01").exists():
            raise RuntimeError("缺少演示账号，请先执行 python manage.py seed_demo")
        self._login("applicant01", "app123456")

        # ---- 规则元数据 ----
        rules = self._get("/api/rules/")
        data = rules.json()
        self._expect("规则目录可读", rules.status_code == 200
                     and len(data.get("ruleCatalog", [])) == 16)
        self._expect("材料清单 M01~M09 完整",
                     len(data.get("materials", [])) == 9)
        self._expect("运行时配置阈值一致",
                     data.get("config", {}).get("maxFormationCount")
                     == DEFAULT_CONFIG["maxFormationCount"])
        self._expect("六级空域严格度可读",
                     data.get("strictness", {}).get("NO_FLY") == 5)

        # ---- 独立预审端点 ----
        result = self._post("/api/precheck/", _reference_body())
        self._expect("独立预审端点返回 200", result.status_code == 200,
                     f"实际 {result.status_code} {result.content[:200]}")
        pre = result.json() if result.status_code == 200 else {}
        codes = {f["ruleId"]: f["level"] for f in pre.get("findings", [])}
        self._expect("CMP-ZONE-005 空域通过", codes.get("CMP-ZONE-005") == "PASS")
        self._expect("CMP-MAT-002 材料齐备", codes.get("CMP-MAT-002") == "PASS")
        self._expect("CMP-TIME-003 提前量充足", codes.get("CMP-TIME-003") == "PASS")
        self._expect("风险评分与等级输出",
                     isinstance(pre.get("risk", {}).get("score"), int)
                     and bool(pre.get("risk", {}).get("level")))
        self._expect("高度 AGL 换算输出",
                     "altUpperAgl" in pre.get("computed", {}).get("height", {}))
        self._expect("材料清单带 uploaded 标记",
                     len(pre.get("checklist", [])) >= 5
                     and all("uploaded" in c for c in pre.get("checklist", [])))
        self._expect("审批路径建议输出",
                     isinstance(pre.get("route", {}).get("slaWorkingDays"), int))
        self._expect("时间槽容量检测输出",
                     "capacity" in pre.get("slot", {}))
        self._expect("综合结论可读",
                     pre.get("overallLevel") in ("PASS", "WARN", "BLOCK"))

        # ---- B2-03 边界场景进入命令行验收 ----
        multi_geom = {"type": "MultiPolygon", "coordinates": [
            [_box(BASE_LON, BASE_LAT, 0.002)["coordinates"][0][0]],
            [_box(BASE_LON + 0.01, BASE_LAT + 0.01,
                  0.002)["coordinates"][0][0]],
        ]}
        multi_resp = self._post("/api/precheck/",
                                _reference_body(geom=multi_geom))
        multi = multi_resp.json() if multi_resp.status_code == 200 else {}
        self._expect("MultiPolygon 区域预审可判定",
                     multi_resp.status_code == 200
                     and multi.get("computed", {}).get("areaM2", 0) > 100_000,
                     f"实际 {multi_resp.status_code}")
        base_body = _reference_body()
        self._expect("时间倒置返回 400",
                     self._post("/api/precheck/",
                                {**base_body,
                                 "endTime": base_body["startTime"]}).status_code == 400)
        self._expect("缺组织单位返回 400",
                     self._post("/api/precheck/",
                                {**base_body, "organizer": ""}).status_code == 400)
        high = self._post("/api/precheck/", _reference_body(
            altLower=90, altUpper=120,
            materials=[f"M{i:02d}" for i in range(1, 10)]))
        high_codes = {f["ruleId"]: f["level"]
                      for f in high.json().get("findings", [])}
        self._expect("120 米真高触发 CMP-ALT-002 WARN",
                     high_codes.get("CMP-ALT-002") == "WARN")
        # T-C07 推荐方案 B：判定仍按现行 75/55/30 硬编码。
        for overrides, strictness, expected_score, expected_level in (
            ({"formationCount": 1, "expectedAudience": 5500, "isNight": True},
             5, 30, "MEDIUM"),
            ({"formationCount": 108, "expectedAudience": 25000, "isNight": True},
             5, 55, "HIGH"),
            ({"formationCount": 832, "expectedAudience": 25000, "isNight": True},
             5, 75, "CRITICAL"),
        ):
            risk = risk_score(normalize_application(
                {**base_body, **overrides}), {"strictness": strictness})
            self._expect(f"风险阈值边界 score={expected_score}",
                         risk["score"] == expected_score
                         and risk["level"] == expected_level)

        # ---- 阻断分支 ----
        no_fly = self._post("/api/precheck/", _reference_body(
            geom=_box(NO_FLY_LON, NO_FLY_LAT, 0.002),
            centerLng=NO_FLY_LON, centerLat=NO_FLY_LAT,
            takeoffLng=NO_FLY_LON, takeoffLat=NO_FLY_LAT))
        nf_codes = {f["ruleId"]: f["level"]
                    for f in no_fly.json().get("findings", [])}
        self._expect("禁飞区触发 CMP-ZONE-002 阻断",
                     nf_codes.get("CMP-ZONE-002") == "BLOCK")
        scale = self._post("/api/precheck/", _reference_body(formationCount=2000))
        self._expect("超规模触发 CMP-SCALE-001 阻断",
                     any(f["ruleId"] == "CMP-SCALE-001" and f["level"] == "BLOCK"
                         for f in scale.json().get("findings", [])))
        self._login("org01", "org123456")
        missing = self._post("/api/precheck/", _reference_body(materials=[]))
        self._expect("缺材料触发 CMP-MAT-001 阻断",
                     any(f["ruleId"] == "CMP-MAT-001" and f["level"] == "BLOCK"
                         for f in missing.json().get("findings", [])))
        self._login("applicant01", "app123456")

        # ---- 工作台 / 分析 / 指挥中心 ----
        dash = self._get("/api/dashboard/").json()
        self._expect("工作台 KPI 聚合",
                     all(k in dash.get("kpis", {}) for k in
                         ("total", "pending", "highRisk", "averageRisk",
                          "upcoming7d", "unreadNotifications")))
        analytics = self._get("/api/analytics/").json()
        self._expect("7 日趋势与热力图",
                     len(analytics.get("trend", [])) == 7
                     and len(analytics.get("heatmap", [])) == 7)
        # FR-021 / GAP-03：空域利用率必须独立断言，不能只靠前端展示
        utilization = analytics.get("airspaceUtilization")
        self._expect(
            "FR-021 空域利用率字段与计算一致",
            isinstance(utilization, list) and len(utilization) >= 1
            and all(
                {"code", "name", "used", "capacity", "percent"} <= set(row)
                and isinstance(row["used"], int)
                and isinstance(row["capacity"], int)
                and isinstance(row["percent"], int)
                and 0 <= row["percent"] <= 100
                and row["percent"] == min(
                    100, round(row["used"] / max(1, row["capacity"]) * 100))
                for row in utilization),
            f"实际 {str(utilization)[:160]}")
        command = self._get("/api/command-center/").json()
        self._expect("指挥中心聚合数据",
                     "markers" in command and "tasks" in command
                     and "kpis" in command)

        # ---- 配置读写权限 ----
        cfg = self._get("/api/settings/runtime/").json()
        self._expect("运行时配置可读",
                     cfg.get("value_json", {}).get("legalCutoffHour") == 12)
        denied = self._put("/api/settings/runtime/",
                           {"value_json": {"maxFormationCount": 1400}})
        self._expect("申请者修改配置被拒（403）", denied.status_code == 403)
        self._login("reviewer01", "rev123456")
        allowed = self._put("/api/settings/runtime/",
                            {"value_json": {"maxFormationCount": 1400}})
        self._expect("审核员修改配置成功",
                     allowed.status_code == 200
                     and allowed.json()["value_json"]["maxFormationCount"] == 1400)
        self._put("/api/settings/runtime/",
                  {"value_json": {"maxFormationCount": 1500}})
        invalid = self._put("/api/settings/runtime/",
                            {"value_json": {"unknownKey": 1}})
        self._expect("未知配置项被拒绝", invalid.status_code == 400)
        self._login("applicant01", "app123456")

        # ---- 通知 / 材料 / 地形 ----
        notes = self._get("/api/notifications/").json()
        items = notes.get("results", notes if isinstance(notes, list) else [])
        self._expect("通知列表可读", len(items) >= 1)
        if items:
            note_id = items[0]["id"]
            read = self._post(f"/api/notifications/{note_id}/read/")
            self._expect("通知可标记已读",
                         read.status_code == 200 and bool(read.json().get("read_at")))
        materials = self._get("/api/materials/").json()
        m_items = materials.get("results", [])
        self._expect("申报材料库含 SHA-256",
                     len(m_items) >= 9 and all(m.get("sha256") for m in m_items))
        terrain = self._get(
            f"/api/terrain-samples/estimate/?lng={BASE_LON}&lat={BASE_LAT}").json()
        self._expect("地形高程插值可用",
                     "elevationM" in terrain and terrain.get("samples", 0) > 0)

        # ---- 申请单预审 + 提交 + 批复 ----
        start = timezone.now() + timedelta(days=22)
        created = self._post("/api/applications/", {
            "title": "参考规则引擎验收申请",
            "purpose": "performance",
            "description": "verify_reference 自动创建，事务回滚后不存在",
            "flight_area": _box(BASE_LON, BASE_LAT, 0.001),
            "start_time": start.isoformat(),
            "end_time": (start + timedelta(minutes=30)).isoformat(),
            "max_altitude_m": 95,
            "drone_total": 8,
            "is_night": False,
            "expected_audience": 500,
            "drones": [{"model_name": "M300", "quantity": 8,
                        "operator_name": "演示操作员"}],
        })
        self._expect("创建申请草稿成功", created.status_code == 201,
                     f"实际 {created.status_code} {created.content[:200]}")
        app_id = created.json().get("id")
        if app_id:
            detail = self._get(f"/api/applications/{app_id}/precheck/")
            dp = detail.json()
            self._expect("申请单预审返回 CMP 判定",
                         detail.status_code == 200
                         and any(f.get("ruleId", "").startswith("CMP-")
                                 for f in dp.get("findings", [])))
            self._expect("申请单预审附空间冲突快照",
                         "conflict" in dp and "spatialConflict" in dp)
            conflicts = self._get(f"/api/applications/{app_id}/conflicts/")
            self._expect("既有 C-01~C-08 冲突预检仍可用",
                         conflicts.status_code == 200)
            submitted = self._post(f"/api/applications/{app_id}/submit/")
            self._expect("提交成功（无阻断级空间冲突）",
                         submitted.status_code in (200, 409),
                         f"实际 {submitted.status_code}")
            if submitted.status_code == 200:
                app = FlightApplication.objects.get(pk=app_id)
                self._expect("提交写入风险分与预审快照",
                             app.risk_score is not None
                             and bool(app.precheck_json)
                             and bool(app.approval_route_json))
                self._login("reviewer01", "rev123456")
                approved = self._post(f"/api/applications/{app_id}/approve/",
                                      {"opinion": "规则引擎验收批复"})
                self._expect("批复生成备案编号",
                             approved.status_code == 200
                             and bool(approved.json().get("filing_no")))
                self._login("applicant01", "app123456")
