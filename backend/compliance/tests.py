"""参考规则引擎的纯函数单元测试（不依赖数据库 / PostGIS）。

覆盖 geometry.js 与 rules.js 移植过来的全部关键路径，特别是 CMP-* 判定的
BLOCK / WARN / PASS 分支与阈值边界。
"""
from datetime import datetime, timedelta, timezone

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from . import geometry as geo
from . import rules

UTC = timezone.utc
FUTURE_START = "2026-12-20T12:00:00Z"
FUTURE_END = "2026-12-20T13:00:00Z"


def suitable_zone(**kwargs):
    zone = {
        "id": 1,
        "zone_code": "TEST-SF-001",
        "name": "演示适飞空域",
        "zone_type": "SUITABLE",
        "strictness": geo.STRICTNESS["SUITABLE"],
        "geometry": geo.rectangle(120.15, 30.25, 1.0, 1.0),
        "alt_lower": 0,
        "alt_upper": 120,
        "capacity": 6,
        "effective_from": None,
        "effective_to": None,
    }
    zone.update(kwargs)
    return zone


def body(**kwargs):
    payload = {
        "activityName": "滨江灯光表演",
        "organizer": "演示文化传媒有限公司",
        "activityType": "performance",
        "geom": geo.rectangle(120.15, 30.25, 0.012, 0.008),
        "centerLng": 120.15, "centerLat": 30.25,
        "takeoffLng": 120.15, "takeoffLat": 30.25,
        "altLower": 50, "altUpper": 95,
        "startTime": FUTURE_START, "endTime": FUTURE_END,
        "formationCount": 320, "expectedAudience": 6500, "isNight": True,
        "maxTakeoffWeightKg": 15, "maxSpeedMs": 15,
        "materials": ["M01", "M02", "M03", "M04", "M05", "M07", "M09"],
    }
    payload.update(kwargs)
    return payload


def context(zones=None, now="2026-12-01T00:00:00Z", **kwargs):
    return {"zones": zones if zones is not None else [suitable_zone()],
            "now": now, **kwargs}


def levels(result):
    return {f["ruleId"]: f["level"] for f in result["findings"]}


class GeometryTests(SimpleTestCase):
    def test_rectangle_and_normalize(self):
        rect = geo.rectangle(120.15, 30.25, 0.012, 0.008)
        self.assertEqual(rect["type"], "Polygon")
        self.assertEqual(len(rect["coordinates"][0]), 5)
        self.assertIs(geo.normalize_geometry(rect), rect)
        with self.assertRaises(ValueError):
            geo.normalize_geometry({"type": "Point", "coordinates": [1, 2]})
        with self.assertRaises(ValueError):
            geo.normalize_geometry({"type": "Polygon", "coordinates": [[[1, 2]]]})

    def test_point_area_bbox_and_intersects(self):
        a = geo.rectangle(120.15, 30.25, 0.012, 0.008)
        b = geo.rectangle(120.153, 30.251, 0.012, 0.008)
        self.assertTrue(geo.point_in_geometry(120.15, 30.25, a))
        self.assertFalse(geo.point_in_geometry(121.0, 31.0, a))
        self.assertGreater(geo.geometry_area_m2(a), 1_000_000)
        self.assertEqual(geo.bbox_of_geometry(a)["minLng"], 120.144)
        hit = geo.intersects(a, b)
        self.assertTrue(hit["intersects"])
        self.assertGreater(hit["areaM2"], 0)
        self.assertLessEqual(hit["overlapRatio"], 1)
        far = geo.rectangle(121.0, 31.0, 0.01, 0.01)
        self.assertFalse(geo.intersects(a, far)["intersects"])

    def test_intersects_any_matches_full_intersects(self):  # B2-08 正确性护栏
        a = geo.rectangle(120.15, 30.25, 0.012, 0.008)
        touching = geo.rectangle(120.162, 30.25, 0.012, 0.008)
        far = geo.rectangle(121.0, 31.0, 0.01, 0.01)
        bowtie = {"type": "Polygon", "coordinates": [[
            [120.14, 30.24], [120.16, 30.26], [120.14, 30.26],
            [120.16, 30.24], [120.14, 30.24],
        ]]}
        zone = geo.rectangle(120.15, 30.25, 1.0, 1.0)
        multi = {"type": "MultiPolygon", "coordinates": [
            [geo.rectangle(120.15, 30.25, 0.008, 0.006)["coordinates"][0]],
            [geo.rectangle(120.18, 30.28, 0.008, 0.006)["coordinates"][0]],
        ]}
        for left, right in ((a, a), (a, touching), (a, far), (a, bowtie),
                            (multi, zone), (multi, far)):
            with self.subTest(left=left["type"], right=right["type"]):
                self.assertEqual(geo.intersects_any(left, right),
                                 geo.intersects(left, right)["intersects"])

    def test_distance_and_centroid(self):
        a = {"lng": 120.15, "lat": 30.25}
        b = {"lng": 120.16, "lat": 30.25}
        self.assertAlmostEqual(geo.distance_meters(a, b) / 1000, 0.96, delta=0.05)
        center = geo.centroid_of_geometry(geo.rectangle(120.15, 30.25))
        self.assertAlmostEqual(center["lng"], 120.1488, places=3)

    def test_interval_overlaps(self):
        hit = geo.interval_overlap(
            "2026-12-20T12:00:00Z", "2026-12-20T13:00:00Z",
            "2026-12-20T12:30:00Z", "2026-12-20T13:30:00Z", 30)
        self.assertTrue(hit["overlaps"])
        self.assertEqual(hit["overlapMinutes"], 60)
        miss = geo.interval_overlap(
            "2026-12-20T12:00:00Z", "2026-12-20T13:00:00Z",
            "2026-12-20T15:00:00Z", "2026-12-20T16:00:00Z", 30)
        self.assertFalse(miss["overlaps"])
        vertical = geo.numeric_interval_overlap(50, 95, 100, 150, 30)
        self.assertTrue(vertical["overlaps"])
        self.assertAlmostEqual(vertical["overlapMeters"], 25)

    def test_zone_selection_sorted_by_strictness(self):
        zones = [suitable_zone(),
                 suitable_zone(id=2, zone_code="TEST-CT-001", zone_type="CONTROLLED",
                               strictness=3)]
        at = datetime(2026, 12, 1, tzinfo=UTC)
        self.assertEqual(geo.zone_at_point(zones, 120.15, 30.25, at)[0]["id"], 2)
        self.assertEqual(len(geo.intersecting_zones(
            zones, geo.rectangle(120.15, 30.25), at)), 2)
        expired = suitable_zone(id=3, effective_to="2026-01-01T00:00:00Z")
        self.assertEqual(len(geo.zone_at_point([expired], 120.15, 30.25, at)), 0)

    def test_classify_uav_thresholds(self):
        self.assertEqual(geo.classify_uav({"maxTakeoffWeightKg": 0.2}), "微型")
        self.assertEqual(geo.classify_uav({"maxTakeoffWeightKg": 1}), "轻型")
        self.assertEqual(geo.classify_uav({"maxTakeoffWeightKg": 10}), "小型")
        self.assertEqual(geo.classify_uav({"maxTakeoffWeightKg": 20}), "中型")
        self.assertEqual(geo.classify_uav({"maxTakeoffWeightKg": 200}), "大型")
        self.assertTrue(geo.needs_special_approval({"maxSpeedMs": 120}))


class RulesTests(SimpleTestCase):
    def test_defaults_and_constants(self):
        self.assertEqual(rules.DEFAULT_CONFIG["maxFormationCount"], 1500)
        self.assertEqual(rules.DEFAULT_CONFIG["legalCutoffHour"], 12)
        self.assertEqual(len(rules.MATERIALS), 9)
        self.assertEqual(sum(rules.RISK_WEIGHTS.values()), 1.0)
        self.assertEqual(len(rules.RULE_CATALOG), 16)

    def test_normalize_application_validation(self):
        normalized = rules.normalize_application(body())
        self.assertEqual(normalized["formationCount"], 320)
        self.assertEqual(normalized["activityName"], "滨江灯光表演")
        with self.assertRaises(ValueError):
            rules.normalize_application(body(activityName="X"))
        with self.assertRaises(ValueError):
            rules.normalize_application(body(organizer="Y"))
        with self.assertRaises(ValueError):
            rules.normalize_application(body(endTime="2026-12-20T11:00:00Z"))
        with self.assertRaises(ValueError):
            rules.normalize_application(body(altUpper=2000))
        # 兼容本项目的 snake_case 字段
        snake = {"title": "城市灯光秀", "organization": "演示单位",
                 "drone_total": 12, "expected_audience": 500,
                 "max_altitude_m": 90, "start_time": FUTURE_START,
                 "end_time": FUTURE_END}
        self.assertEqual(rules.normalize_application(snake)["formationCount"], 12)

    def test_compute_height_with_terrain_offset(self):
        height = rules.compute_height({
            "altLower": 50, "altUpper": 95,
            "takeoffGroundElevation": 30, "terrainElevation": 10,
        })
        self.assertEqual(height["groundOffset"], 20)
        self.assertEqual(height["altLowerAgl"], 70)
        self.assertEqual(height["altUpperAgl"], 115)

    def test_risk_score_thresholds(self):
        payload = rules.normalize_application(body())
        low = rules.risk_score({**payload, "formationCount": 1,
                                "expectedAudience": 0, "isNight": False}, None)
        self.assertEqual(low["level"], "LOW")
        high = rules.risk_score({**payload, "formationCount": 1000,
                                 "expectedAudience": 25_000, "isNight": True},
                                {"strictness": 5})
        self.assertEqual(high["level"], "CRITICAL")
        self.assertLessEqual(high["score"], 100)

    def test_required_materials_conditional(self):
        payload = rules.normalize_application(body())
        height = rules.compute_height(payload)
        base = rules.required_material_codes(payload, height, [])
        self.assertIn("M07", base)          # 夜间
        self.assertNotIn("M09", base)       # 320 架 / 6500 观众均未越阈值
        large = rules.required_material_codes(
            {**payload, "expectedAudience": 9000}, height, [])
        self.assertIn("M09", large)         # >8000 观众触发大型活动报备
        controlled = rules.required_material_codes(
            payload, height, [{"strictness": 3}])
        self.assertIn("M08", controlled)
        self.assertIn("M06", controlled)
        self.assertNotIn("M08", base)

    def test_recommendation_sla_and_departments(self):
        payload = rules.normalize_application(body())
        height = rules.compute_height(payload)
        for level, sla in [("CRITICAL", 15), ("HIGH", 10),
                           ("MEDIUM", 7), ("LOW", 5)]:
            route = rules.recommendation_for_risk(
                {"level": level}, [], height, payload)
            self.assertEqual(route["slaWorkingDays"], sla)
        route = rules.recommendation_for_risk(
            {"level": "CRITICAL"}, [], height,
            {**payload, "expectedAudience": 25_000})
        self.assertIn("公安", route["countersignDepts"])
        self.assertIn("应急管理", route["countersignDepts"])
        self.assertTrue(route["needOnsiteInspection"])

    def test_precheck_all_pass(self):
        result = rules.precheck(body(), context())
        self.assertEqual(result["overallLevel"], "PASS")
        self.assertFalse(result["hasBlock"])
        self.assertEqual(result["risk"]["level"], "MEDIUM")
        self.assertEqual(len(result["checklist"]), 6)
        self.assertTrue(all(c["uploaded"] for c in result["checklist"]))
        self.assertEqual(levels(result)["CMP-ZONE-005"], "PASS")
        self.assertEqual(levels(result)["CMP-MAT-002"], "PASS")
        self.assertEqual(result["computed"]["areaM2"] > 0, True)

    def test_precheck_zone_blocks_and_warns(self):
        no_fly = suitable_zone(zone_type="NO_FLY", strictness=5, capacity=0)
        self.assertEqual(levels(rules.precheck(
            body(), context(zones=[no_fly])))["CMP-ZONE-002"], "BLOCK")
        temp = suitable_zone(zone_type="TEMP_CONTROL", strictness=4)
        self.assertEqual(levels(rules.precheck(
            body(), context(zones=[temp])))["CMP-ZONE-003"], "BLOCK")
        controlled = suitable_zone(zone_type="CONTROLLED", strictness=3)
        self.assertEqual(levels(rules.precheck(
            body(), context(zones=[controlled])))["CMP-ZONE-004"], "WARN")
        self.assertEqual(levels(rules.precheck(
            body(), context(zones=[])))["CMP-ZONE-001"], "BLOCK")

    def test_precheck_altitude_time_scale_material(self):
        self.assertEqual(levels(rules.precheck(body(altLower=100, altUpper=90),
                                               context()))["CMP-ALT-001"], "BLOCK")
        self.assertEqual(levels(rules.precheck(body(altUpper=150),
                                               context()))["CMP-ALT-002"], "WARN")
        self.assertEqual(levels(rules.precheck(body(formationCount=2000),
                                               context()))["CMP-SCALE-001"], "BLOCK")
        self.assertEqual(levels(rules.precheck(body(materials=[]),
                                               context()))["CMP-MAT-001"], "BLOCK")
        self.assertEqual(levels(rules.precheck(
            body(), context(now="2026-12-21T00:00:00Z")))["CMP-TIME-001"], "BLOCK")
        self.assertEqual(levels(rules.precheck(
            body(), context(now="2026-12-18T00:00:00Z")))["CMP-TIME-002"], "WARN")

    def test_precheck_verified_material_codes_override(self):
        result = rules.precheck(
            body(materials=[]),
            context(verifiedMaterialCodes=["M01", "M02", "M03", "M04", "M05",
                                          "M07", "M09"]))
        self.assertEqual(levels(result)["CMP-MAT-002"], "PASS")
        self.assertEqual(result["normalized"]["materials"][0], "M01")

    def test_slot_capacity(self):
        payload = rules.normalize_application(body())
        existing = [{
            "application_no": "FA0001",
            "start_time": "2026-12-20T12:20:00Z",
            "end_time": "2026-12-20T13:20:00Z",
            "alt_lower_agl": 40, "alt_upper_agl": 110,
        }] * 6
        slot = rules.check_slot_capacity(payload, existing, [suitable_zone()])
        self.assertEqual(slot["capacity"], 6)
        self.assertEqual(slot["occupied"], 6)
        self.assertTrue(slot["blocked"])
        self.assertEqual(slot["available"], 0)
        empty = rules.check_slot_capacity(payload, [], [suitable_zone()])
        self.assertFalse(empty["blocked"])

    def test_build_finding_shape(self):
        finding = rules.build_finding("CMP-X-001", "zone", "BLOCK", "标题")
        self.assertEqual(set(finding), {"ruleId", "category", "level", "title",
                                        "legalBasis", "advice", "evidence"})


class BoundaryTests(SimpleTestCase):
    """T-C06：边界与异常输入。纯函数层保证不抛未捕获异常、不出现 500 语义。"""

    def test_empty_or_invalid_geometry_rejected(self):
        with self.assertRaises(ValueError):
            geo.normalize_geometry({"type": "Polygon", "coordinates": []})
        with self.assertRaises(ValueError):
            geo.normalize_geometry({"type": "Point", "coordinates": [120.15, 30.25]})
        with self.assertRaises(ValueError):
            rules.precheck(body(geom={"type": "Polygon", "coordinates": []}), context())
        with self.assertRaises(ValueError):
            rules.precheck(body(geom={"type": "Point", "coordinates": [120.15, 30.25]}),
                           context())

    def test_too_few_vertices_rejected(self):
        ring = [[120.14, 30.24], [120.16, 30.24], [120.15, 30.26]]
        with self.assertRaises(ValueError):
            rules.precheck(body(geom={"type": "Polygon", "coordinates": [ring]}), context())

    def test_illegal_coordinates_and_numbers_rejected(self):
        with self.assertRaises(ValueError):
            rules.normalize_application(body(centerLng="abc"))
        with self.assertRaises(ValueError):
            rules.normalize_application(body(centerLat="abc"))
        with self.assertRaises(ValueError):
            rules.normalize_application(body(altLower=-10))
        with self.assertRaises(ValueError):
            rules.normalize_application(body(formationCount=5001))

    def test_self_intersecting_polygon_returns_level_not_exception(self):
        bowtie = {"type": "Polygon", "coordinates": [[
            [120.14, 30.24], [120.16, 30.26], [120.14, 30.26],
            [120.16, 30.24], [120.14, 30.24],
        ]]}
        result = rules.precheck(body(geom=bowtie), context())
        self.assertIn(result["overallLevel"], ("PASS", "WARN", "BLOCK"))
        self.assertGreaterEqual(result["computed"]["areaM2"], 0)
        self.assertEqual(len(result["findings"]), 6)

    def test_overlong_time_window_is_accepted(self):
        result = rules.precheck(body(
            startTime="2027-01-01T00:00:00Z",
            endTime="2027-03-01T00:00:00Z"),
            context(now="2026-12-01T00:00:00Z"))
        self.assertIn(result["overallLevel"], ("PASS", "WARN", "BLOCK"))
        self.assertEqual(levels(result)["CMP-TIME-003"], "PASS")
        self.assertGreater(result["computed"]["leadHours"], 24 * 30)

    def test_utc_local_deadline_boundary(self):
        deadline = rules.legal_deadline_for_start("2026-12-20T12:00:00+08:00")
        self.assertEqual(deadline, "2026-12-19T04:00:00Z")
        at_deadline = rules.precheck(body(), context(now=deadline))
        # 恰好等于截止时刻不算「已过」，但提前量不足 7 天 → WARN
        self.assertEqual(levels(at_deadline)["CMP-TIME-002"], "WARN")
        self.assertNotIn("CMP-TIME-001", levels(at_deadline))
        after = rules.precheck(body(), context(now="2026-12-19T04:00:01Z"))
        self.assertEqual(levels(after)["CMP-TIME-001"], "BLOCK")

    def test_missing_materials_block(self):
        result = rules.precheck(body(materials=["M01"]),
                                context(verifiedMaterialCodes=[]))
        self.assertEqual(levels(result)["CMP-MAT-001"], "BLOCK")
        self.assertIn("M02", result["findings"][4]["evidence"]["missing"])

    def test_formation_count_boundaries(self):
        at_limit = rules.precheck(body(formationCount=1500), context())
        over_limit = rules.precheck(body(formationCount=1501), context())
        self.assertEqual(levels(at_limit)["CMP-SCALE-002"], "PASS")
        self.assertEqual(levels(over_limit)["CMP-SCALE-001"], "BLOCK")
        with self.assertRaises(ValueError):
            rules.normalize_application(body(formationCount=5001))


    def test_multi_polygon_geometry_is_accepted(self):  # FR-011 / FR-008
        multi = {"type": "MultiPolygon", "coordinates": [
            [geo.rectangle(120.15, 30.25, 0.008, 0.006)["coordinates"][0]],
            [geo.rectangle(120.18, 30.28, 0.008, 0.006)["coordinates"][0]],
        ]}
        result = rules.precheck(body(
            geom=multi, centerLng=120.15, centerLat=30.25,
            takeoffLng=120.15, takeoffLat=30.25), context())
        self.assertEqual(result["overallLevel"], "PASS")
        self.assertEqual(levels(result)["CMP-ZONE-005"], "PASS")
        self.assertGreater(result["computed"]["areaM2"], 1_000_000)
        self.assertEqual(len(result["findings"]), 6)

    def test_inverted_time_window_rejected(self):  # FR-011
        with self.assertRaises(ValueError):
            rules.precheck(body(endTime=FUTURE_START), context())

    def test_altitude_boundaries_and_illegal_range(self):  # FR-011
        all_materials = body()["materials"] + ["M06", "M08"]
        below = rules.precheck(body(altUpper=119, materials=all_materials), context())
        at_limit = rules.precheck(body(altUpper=120, materials=all_materials), context())
        illegal = rules.precheck(body(altLower=100, altUpper=50,
                                      materials=all_materials), context())
        self.assertEqual(levels(below)["CMP-ALT-003"], "PASS")
        self.assertEqual(levels(at_limit)["CMP-ALT-002"], "WARN")
        self.assertEqual(levels(illegal)["CMP-ALT-001"], "BLOCK")
        self.assertEqual(illegal["overallLevel"], "BLOCK")

    def test_risk_score_threshold_boundaries_current_config(self):  # FR-010 / T-C07
        # T-C07 推荐方案 B：判定仍按现行硬编码 75/55/30；A 若采纳方案 A 需同步本用例。
        cases = [
            ({"formationCount": 1, "expectedAudience": 5500, "isNight": True},
             5, 30, "MEDIUM"),
            ({"formationCount": 108, "expectedAudience": 25000, "isNight": True},
             5, 55, "HIGH"),
            ({"formationCount": 832, "expectedAudience": 25000, "isNight": True},
             5, 75, "CRITICAL"),
        ]
        for overrides, strictness, expected_score, expected_level in cases:
            payload = rules.normalize_application({**body(), **overrides})
            result = rules.risk_score(payload, {"strictness": strictness})
            self.assertEqual(result["score"], expected_score)
            self.assertEqual(result["level"], expected_level)

    def test_missing_required_text_fields_rejected(self):  # FR-011
        with self.assertRaises(ValueError):
            rules.normalize_application(body(organizer=""))
        with self.assertRaises(ValueError):
            rules.normalize_application(body(activityName=""))


class PrecheckApiBoundaryTests(TestCase):
    """T-C06：接口层异常输入返回 400 / 明确判定，不出现未捕获 500。"""

    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            username="boundary-tester", password="test-pass-123",
            real_name="边界测试", role=get_user_model().Role.APPLICANT)
        self.client.force_authenticate(user=self.user)

    def test_invalid_payloads_return_400(self):
        cases = [
            body(geom={"type": "Polygon", "coordinates": []}),
            body(geom={"type": "Point", "coordinates": [120.15, 30.25]}),
            body(geom={"type": "Polygon", "coordinates": [
                [[120.14, 30.24], [120.16, 30.24], [120.15, 30.26]]]}),
            body(centerLng="abc"),
            body(altLower=-10),
            body(formationCount=5001),
        ]
        for payload in cases:
            with self.subTest(payload=payload.get("formationCount")):
                response = self.client.post("/api/precheck/", payload, format="json")
                self.assertEqual(response.status_code, 400)

    def test_missing_required_text_fields_return_400(self):  # FR-011
        payload = body()
        del payload["organizer"]
        cases = [payload, body(organizer=""), body(activityName=""),
                 body(endTime=FUTURE_START)]
        for case in cases:
            with self.subTest(case=case.get("organizer")):
                response = self.client.post("/api/precheck/", case, format="json")
                self.assertEqual(response.status_code, 400)

    def test_self_intersecting_payload_returns_200(self):
        bowtie = {"type": "Polygon", "coordinates": [[
            [120.14, 30.24], [120.16, 30.26], [120.14, 30.26],
            [120.16, 30.24], [120.14, 30.24],
        ]]}
        response = self.client.post("/api/precheck/", body(geom=bowtie), format="json")
        self.assertEqual(response.status_code, 200)
        self.assertIn(response.data["overallLevel"], ("PASS", "WARN", "BLOCK"))


class LoosePrecheckPayloadTests(TestCase):
    """FR-030：前端 collectFormLoose() 的占位载荷能被既有 /api/precheck/ 受理。

    宽松只在前端用合法占位补齐必填项，后端不新增判定入口、不放宽校验；
    本测试确认占位值只影响文案、不产生 400，且 findings 结构完整。
    """

    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            username="loose-tester", password="test-pass-123",
            real_name="宽松预审测试", role=get_user_model().Role.APPLICANT)
        self.client.force_authenticate(user=self.user)

    def loose_payload(self, **overrides):
        # 对齐 collectFormSafe()+collectFormLoose() 在空表单下的占位输出
        payload = body(
            activityName="未命名表演项目",     # 标题占位
            organizer="个人申请者",            # 主办方占位
            formationCount=8,                  # 总架数兜底
            expectedAudience=0,
            altLower=60, altUpper=100,         # 高度兜底
            materials=[],                      # 无机位材料
            drones=[],                         # 无机型行
        )
        payload.update(overrides)
        return payload

    def test_loose_payload_returns_200_with_complete_findings(self):
        resp = self.client.post("/api/precheck/", self.loose_payload(),
                                format="json")
        self.assertEqual(resp.status_code, 200, resp.data)
        data = resp.data
        self.assertIn("overallLevel", data)
        self.assertIn("findings", data)
        self.assertIsInstance(data["findings"], list)
        self.assertTrue(data["findings"])
        for finding in data["findings"]:
            self.assertIn("ruleId", finding)
            self.assertIn("level", finding)
            self.assertIn(finding["level"], ("PASS", "WARN", "BLOCK"))

    def test_loose_payload_endorsed_body_shape(self):
        # 直接用 body() 以外的最小键集合，确认 PrecheckView 不挑字段顺序
        minimal = self.loose_payload()
        resp = self.client.post("/api/precheck/", {"payload": minimal},
                                format="json")
        self.assertEqual(resp.status_code, 200, resp.data)

    def test_placeholder_does_not_invent_block_rule(self):
        # 占位载荷的判定仍来自 rules.precheck，规则版本不变
        resp = self.client.post("/api/precheck/", self.loose_payload(),
                                format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data.get("ruleVersion"), "jx-2026.11.07-r2")
