"""接口层验收测试：JWT、角色隔离、冲突预检、提交与审核留痕。

运行：
    python manage.py test applications -v 2
"""
from datetime import timedelta

from django.contrib.gis.geos import MultiPolygon, Polygon
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import User
from airspace.models import AirspaceZone, NoFlyZone
from .models import Attachment, FlightApplication, ReviewRecord

BASE_LON, BASE_LAT = 120.1500, 30.2500
NO_FLY_LON, NO_FLY_LAT = 120.2200, 30.3100


def _square(lon, lat, dx, dy):
    ring = ((lon - dx, lat - dy), (lon + dx, lat - dy),
            (lon + dx, lat + dy), (lon - dx, lat + dy),
            (lon - dx, lat - dy))
    return MultiPolygon(Polygon(ring), srid=4326)


def _geojson_box(lon, lat, d):
    ring = [[lon - d, lat - d], [lon + d, lat - d],
            [lon + d, lat + d], [lon - d, lat + d],
            [lon - d, lat - d]]
    return {"type": "MultiPolygon", "coordinates": [[ring]]}


class ApplicationAPITests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.applicant = User.objects.create_user(
            username="api_applicant", password="app123456",
            real_name="申请者甲", role=User.Role.APPLICANT,
            user_type=User.UserType.PERSONAL)
        cls.other = User.objects.create_user(
            username="api_applicant2", password="app123456",
            real_name="申请者乙", role=User.Role.APPLICANT,
            user_type=User.UserType.PERSONAL, phone="13900000009")
        cls.reviewer = User.objects.create_user(
            username="api_reviewer", password="rev123456",
            real_name="审核员", role=User.Role.REVIEWER,
            user_type=User.UserType.ORGANIZATION,
            org_name="演示空域管理机构", phone="13900000008")
        cls.admin = User.objects.create_user(
            username="api_admin", password="adm123456",
            real_name="管理员", role=User.Role.ADMIN,
            user_type=User.UserType.ORGANIZATION,
            org_name="演示空域管理机构", phone="13900000007",
            is_staff=True, is_superuser=True)
        # createsuperuser 建的账号默认 role=applicant，仍应拥有内部人员权限
        cls.superuser_default_role = User.objects.create_user(
            username="api_superuser", password="sup123456",
            real_name="超级用户", user_type=User.UserType.PERSONAL,
            phone="13900000006", is_staff=True, is_superuser=True)

        AirspaceZone.objects.create(
            code="API-ZONE-A", name="测试可申请区",
            zone_type=AirspaceZone.ZoneType.FREE,
            boundary=_square(BASE_LON, BASE_LAT, 0.030, 0.030),
            min_altitude_m=0, max_altitude_m=120, is_active=True)
        NoFlyZone.objects.create(
            name="测试机场净空区", category=NoFlyZone.Category.AIRPORT,
            boundary=_square(NO_FLY_LON, NO_FLY_LAT, 0.010, 0.008),
            buffer_m=500, is_active=True)

    # ---------- 工具 ----------

    def _auth(self, username, password):
        resp = self.client.post(
            "/api/auth/token/",
            {"username": username, "password": password}, format="json")
        self.assertEqual(resp.status_code, 200, resp.data)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {resp.data['access']}")

    def _payload(self, **overrides):
        now = timezone.now() + timedelta(days=3)
        payload = {
            "title": "测试飞行表演",
            "purpose": "performance",
            "description": "接口层自动化测试",
            "flight_area": _geojson_box(BASE_LON, BASE_LAT, 0.001),
            "start_time": now.isoformat(),
            "end_time": (now + timedelta(hours=2)).isoformat(),
            "max_altitude_m": 100,
            "drone_total": 10,
            "drones": [{"model_name": "M300", "quantity": 10,
                        "operator_name": "操作员甲"}],
        }
        payload.update(overrides)
        return payload

    def _create(self, **overrides):
        resp = self.client.post("/api/applications/", self._payload(**overrides),
                                format="json")
        self.assertEqual(resp.status_code, 201, resp.data)
        return resp.data["id"]

    # ---------- 认证与基础数据 ----------

    def test_unauthenticated_rejected(self):
        resp = self.client.get("/api/applications/", HTTP_ACCEPT="application/json")
        self.assertEqual(resp.status_code, 401)

    def test_me_returns_role(self):
        self._auth("api_applicant", "app123456")
        resp = self.client.get("/api/auth/me/", HTTP_ACCEPT="application/json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["role"], "applicant")
        self.assertFalse(resp.data["is_reviewer"])

    def test_zones_return_wgs84_geojson(self):
        self._auth("api_applicant", "app123456")
        resp = self.client.get("/api/zones/?is_active=true",
                               HTTP_ACCEPT="application/json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["count"], 1)
        self.assertEqual(resp.data["results"][0]["boundary"]["type"],
                         "MultiPolygon")

    def test_reviewer_can_write_geojson_from_map_prototype(self):
        """地图登记原型导出的 WGS84 MultiPolygon 可直接落库并回读。"""
        self._auth("api_reviewer", "rev123456")
        zone = self.client.post("/api/zones/", {
            "code": "API-ZONE-B", "name": "原型登记区", "zone_type": "free",
            "boundary": _geojson_box(120.30, 30.40, 0.01),
            "min_altitude_m": 0, "max_altitude_m": 100, "is_active": True,
            "description": "由地图原型导出",
        }, format="json", HTTP_ACCEPT="application/json")
        self.assertEqual(zone.status_code, 201, zone.data)
        obj = AirspaceZone.objects.get(code="API-ZONE-B")
        self.assertEqual(obj.boundary.geom_type, "MultiPolygon")
        self.assertEqual(obj.boundary.srid, 4326)
        back = self.client.get(f"/api/zones/{obj.pk}/",
                               HTTP_ACCEPT="application/json")
        self.assertEqual(back.data["boundary"]["type"], "MultiPolygon")

        nofly = self.client.post("/api/no-fly-zones/", {
            "name": "原型禁飞区", "category": "crowd",
            "boundary": _geojson_box(120.30, 30.40, 0.005),
            "buffer_m": 300, "is_active": True,
        }, format="json", HTTP_ACCEPT="application/json")
        self.assertEqual(nofly.status_code, 201, nofly.data)
        self.assertEqual(NoFlyZone.objects.get(name="原型禁飞区").boundary.srid,
                         4326)

    def test_applicant_cannot_write_zone(self):
        self._auth("api_applicant", "app123456")
        resp = self.client.post("/api/zones/", {
            "code": "API-ZONE-C", "name": "越权登记", "zone_type": "free",
            "boundary": _geojson_box(120.30, 30.40, 0.01),
            "max_altitude_m": 100,
        }, format="json", HTTP_ACCEPT="application/json")
        self.assertEqual(resp.status_code, 403)

    # ---------- 草稿与隔离 ----------

    def test_two_drafts_can_coexist_without_application_no(self):
        """草稿不占用正式受理编号：unique 字段允许多行 NULL。"""
        self._auth("api_applicant", "app123456")
        first = self._create(title="草稿一")
        second = self._create(title="草稿二")
        self.assertNotEqual(first, second)
        for pk in (first, second):
            resp = self.client.get(f"/api/applications/{pk}/",
                                   HTTP_ACCEPT="application/json")
            self.assertIsNone(resp.data["application_no"])
            self.assertEqual(resp.data["status"], "draft")
            self.assertEqual(len(resp.data["drones"]), 1)

    def test_applicant_only_sees_own_applications(self):
        self._auth("api_applicant", "app123456")
        pk = self._create()
        self._auth("api_applicant2", "app123456")
        listing = self.client.get("/api/applications/",
                                  HTTP_ACCEPT="application/json")
        self.assertEqual(listing.data["count"], 0)
        detail = self.client.get(f"/api/applications/{pk}/",
                                 HTTP_ACCEPT="application/json")
        self.assertEqual(detail.status_code, 404)

    def test_invalid_geometry_and_time_rejected(self):
        self._auth("api_applicant", "app123456")
        bad_geo = self.client.post(
            "/api/applications/", self._payload(flight_area={"type": "Point",
                                                             "coordinates": [120.15, 30.25]}),
            format="json")
        self.assertEqual(bad_geo.status_code, 400)
        bad_time = self.client.post(
            "/api/applications/",
            self._payload(end_time=(timezone.now() + timedelta(days=1)).isoformat()),
            format="json")
        self.assertEqual(bad_time.status_code, 400)

    # ---------- 冲突检测 ----------

    def test_conflicts_precheck_is_read_only(self):
        self._auth("api_applicant", "app123456")
        pk = self._create()
        ok = self.client.get(f"/api/applications/{pk}/conflicts/",
                             HTTP_ACCEPT="application/json")
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.data["level"], "none")

        blocked_pk = self._create(
            flight_area=_geojson_box(NO_FLY_LON, NO_FLY_LAT, 0.010))
        hit = self.client.get(f"/api/applications/{blocked_pk}/conflicts/",
                              HTTP_ACCEPT="application/json")
        self.assertEqual(hit.status_code, 200)
        self.assertTrue(hit.data["blocked"])
        self.assertIn("C-01", [i["code"] for i in hit.data["items"]])

        # 预检不应改状态、不写快照
        detail = self.client.get(f"/api/applications/{blocked_pk}/",
                                 HTTP_ACCEPT="application/json")
        self.assertEqual(detail.data["status"], "draft")
        self.assertIsNone(detail.data["conflict_snapshot"])

    # ---------- 提交 ----------

    def test_submit_persists_number_and_snapshot(self):
        """骨架原缺陷：transition.save 漏字段会让编号只活在内存里。"""
        self._auth("api_applicant", "app123456")
        pk = self._create()
        resp = self.client.post(f"/api/applications/{pk}/submit/", {},
                                format="json", HTTP_ACCEPT="application/json")
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data["status"], "submitted")
        self.assertTrue(resp.data["application_no"].startswith("FA"))

        obj = FlightApplication.objects.get(pk=pk)
        self.assertTrue(obj.application_no.startswith("FA"))
        self.assertIsNotNone(obj.conflict_snapshot)
        self.assertEqual(obj.conflict_snapshot["rule_version"], "v1")
        self.assertIsNotNone(obj.submitted_at)

    def test_submit_blocked_by_nofly_zone(self):
        self._auth("api_applicant", "app123456")
        pk = self._create(
            flight_area=_geojson_box(NO_FLY_LON, NO_FLY_LAT, 0.010))
        resp = self.client.post(f"/api/applications/{pk}/submit/", {},
                                format="json", HTTP_ACCEPT="application/json")
        self.assertEqual(resp.status_code, 409)
        self.assertIn("C-01", [i["code"] for i in resp.data["items"]])
        self.assertEqual(FlightApplication.objects.get(pk=pk).status, "draft")

    def test_second_submit_rejected(self):
        self._auth("api_applicant", "app123456")
        pk = self._create()
        self.client.post(f"/api/applications/{pk}/submit/", {}, format="json")
        again = self.client.post(f"/api/applications/{pk}/submit/", {},
                                 format="json", HTTP_ACCEPT="application/json")
        self.assertEqual(again.status_code, 409)

    def test_submitted_application_cannot_be_edited(self):
        self._auth("api_applicant", "app123456")
        pk = self._create()
        self.client.post(f"/api/applications/{pk}/submit/", {}, format="json")
        resp = self.client.patch(f"/api/applications/{pk}/",
                                 {"title": "想偷偷改"}, format="json",
                                 HTTP_ACCEPT="application/json")
        self.assertEqual(resp.status_code, 409)

    # ---------- 审核 ----------

    def test_applicant_cannot_approve(self):
        self._auth("api_applicant", "app123456")
        pk = self._create()
        self.client.post(f"/api/applications/{pk}/submit/", {}, format="json")
        resp = self.client.post(f"/api/applications/{pk}/approve/",
                                {"opinion": "自批"}, format="json",
                                HTTP_ACCEPT="application/json")
        self.assertEqual(resp.status_code, 403)

    def test_review_requires_opinion_and_leaves_record(self):
        self._auth("api_applicant", "app123456")
        pk = self._create()
        self.client.post(f"/api/applications/{pk}/submit/", {}, format="json")

        self._auth("api_reviewer", "rev123456")
        empty = self.client.post(f"/api/applications/{pk}/approve/", {},
                                 format="json", HTTP_ACCEPT="application/json")
        self.assertEqual(empty.status_code, 400)

        queue = self.client.get("/api/applications/review-queue/",
                                HTTP_ACCEPT="application/json")
        self.assertEqual(queue.data["count"], 1)

        approved = self.client.post(f"/api/applications/{pk}/approve/",
                                    {"opinion": "同意，注意风力影响。"},
                                    format="json",
                                    HTTP_ACCEPT="application/json")
        self.assertEqual(approved.status_code, 200, approved.data)
        self.assertEqual(approved.data["status"], "approved")
        self.assertEqual(len(approved.data["reviews"]), 1)
        self.assertEqual(ReviewRecord.objects.filter(application_id=pk).count(), 1)

    def test_admin_can_approve_application(self):
        """管理员必须能查看待审队列并批复通过（不能只剩审核人员可操作）。"""
        self._auth("api_applicant", "app123456")
        pk = self._create()
        self.client.post(f"/api/applications/{pk}/submit/", {}, format="json")

        self._auth("api_admin", "adm123456")
        me = self.client.get("/api/auth/me/", HTTP_ACCEPT="application/json")
        self.assertTrue(me.data["is_reviewer"])
        self.assertTrue(me.data["is_admin"])
        queue = self.client.get("/api/applications/review-queue/",
                                HTTP_ACCEPT="application/json")
        self.assertEqual(queue.data["count"], 1)
        approved = self.client.post(f"/api/applications/{pk}/approve/",
                                    {"opinion": "管理员同意，按批复要求组织飞行。"},
                                    format="json",
                                    HTTP_ACCEPT="application/json")
        self.assertEqual(approved.status_code, 200, approved.data)
        self.assertEqual(approved.data["status"], "approved")
        self.assertEqual(approved.data["reviews"][0]["action"], "approve")

    def test_createsuperuser_with_default_role_can_review(self):
        """用 createsuperuser 建的账号即使 role 仍是 applicant 也不应被 403 拦截。"""
        self._auth("api_applicant", "app123456")
        pk = self._create()
        self.client.post(f"/api/applications/{pk}/submit/", {}, format="json")

        self._auth("api_superuser", "sup123456")
        me = self.client.get("/api/auth/me/", HTTP_ACCEPT="application/json")
        self.assertTrue(me.data["is_reviewer"])
        approved = self.client.post(f"/api/applications/{pk}/approve/",
                                    {"opinion": "同意"}, format="json",
                                    HTTP_ACCEPT="application/json")
        self.assertEqual(approved.status_code, 200, approved.data)
        self.assertEqual(approved.data["status"], "approved")

    def test_reject_then_revise(self):
        self._auth("api_applicant", "app123456")
        pk = self._create()
        self.client.post(f"/api/applications/{pk}/submit/", {}, format="json")
        self._auth("api_reviewer", "rev123456")
        rejected = self.client.post(f"/api/applications/{pk}/reject/",
                                    {"opinion": "材料不全"}, format="json",
                                    HTTP_ACCEPT="application/json")
        self.assertEqual(rejected.data["status"], "rejected")

        self._auth("api_applicant", "app123456")
        revised = self.client.post(f"/api/applications/{pk}/revise/", {},
                                   format="json", HTTP_ACCEPT="application/json")
        self.assertEqual(revised.status_code, 200, revised.data)
        self.assertEqual(revised.data["status"], "draft")

    def test_operation_logs_visible_to_reviewer(self):
        self._auth("api_applicant", "app123456")
        pk = self._create()
        self.client.post(f"/api/applications/{pk}/submit/", {}, format="json")
        self._auth("api_reviewer", "rev123456")
        logs = self.client.get("/api/operation-logs/?action=application.submit",
                               HTTP_ACCEPT="application/json")
        self.assertEqual(logs.status_code, 200)
        self.assertGreaterEqual(logs.data["count"], 1)


class ReviewDecisionAndAttachmentTests(APITestCase):
    """FR-017 四种决定 + FR-018 附件上传的执行断言（T-B06 / T-B07）。"""

    @classmethod
    def setUpTestData(cls):
        cls.applicant = User.objects.create_user(
            username="dec_applicant", password="app123456",
            real_name="表演申请方", role=User.Role.APPLICANT,
            user_type=User.UserType.ORGANIZATION, org_name="演示表演单位")
        cls.other = User.objects.create_user(
            username="dec_other", password="app123456",
            real_name="另一位申请者", role=User.Role.APPLICANT,
            user_type=User.UserType.PERSONAL)
        cls.reviewer = User.objects.create_user(
            username="dec_reviewer", password="rev123456",
            real_name="审核员", role=User.Role.REVIEWER,
            user_type=User.UserType.ORGANIZATION, org_name="演示空域管理机构")
        AirspaceZone.objects.create(
            code="DEC-ZONE", name="测试可申请区",
            zone_type=AirspaceZone.ZoneType.FREE,
            boundary=_square(BASE_LON, BASE_LAT, 0.030, 0.030),
            min_altitude_m=0, max_altitude_m=120, is_active=True)

    # ---------- 工具 ----------

    def _auth(self, username, password):
        resp = self.client.post(
            "/api/auth/token/",
            {"username": username, "password": password}, format="json")
        self.assertEqual(resp.status_code, 200, resp.data)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {resp.data['access']}")

    def _payload(self, **overrides):
        now = timezone.now() + timedelta(days=3)
        payload = {
            "title": "四种决定验收表演",
            "purpose": "performance",
            "organizer": "演示表演单位",
            "flight_area": _geojson_box(BASE_LON, BASE_LAT, 0.001),
            "start_time": now.isoformat(),
            "end_time": (now + timedelta(hours=2)).isoformat(),
            "max_altitude_m": 100,
            "drone_total": 10,
        }
        payload.update(overrides)
        return payload

    def _create(self, **overrides):
        resp = self.client.post("/api/applications/", self._payload(**overrides),
                                format="json")
        self.assertEqual(resp.status_code, 201, resp.data)
        return resp.data["id"]

    def _submit(self, pk):
        resp = self.client.post(f"/api/applications/{pk}/submit/", {},
                                format="json",
                                HTTP_ACCEPT="application/json")
        self.assertEqual(resp.status_code, 200, resp.data)
        return resp

    def _submitted_application(self, **overrides):
        self._auth("dec_applicant", "app123456")
        pk = self._create(**overrides)
        self._submit(pk)
        return pk

    # ---------- FR-017：四种决定执行断言 ----------

    def test_four_decisions_persist_status_and_review_record(self):
        """approve / conditional / reject / return 四种决定各有落库断言。"""
        cases = (
            ("approve", {"opinion": "同意"}, "approved", "approve", True),
            ("approve-with-conditions",
             {"opinion": "同意，附加条件", "conditions": ["限高 100 米", "避开人群"]},
             "approved", "conditional", True),
            ("reject", {"opinion": "材料不全"}, "rejected", "reject", False),
            ("return", {"opinion": "请补充飞行计划"}, "returned", "return", False),
        )
        for index, (path, body, expected_status, action, has_filing_no) in enumerate(cases):
            with self.subTest(decision=path):
                start = timezone.now() + timedelta(days=3 + index)
                pk = self._submitted_application(
                    start_time=start.isoformat(),
                    end_time=(start + timedelta(hours=2)).isoformat())
                self._auth("dec_reviewer", "rev123456")
                resp = self.client.post(
                    f"/api/applications/{pk}/{path}/", body,
                    format="json", HTTP_ACCEPT="application/json")
                self.assertEqual(resp.status_code, 200, resp.data)
                self.assertEqual(resp.data["status"], expected_status)
                self.assertEqual(resp.data["decision_note"], body["opinion"])
                self.assertEqual(resp.data["reviews"][0]["action"], action)

                obj = FlightApplication.objects.get(pk=pk)
                self.assertEqual(obj.status, expected_status)
                self.assertEqual(obj.decision_note, body["opinion"])
                self.assertEqual(bool(obj.filing_no), has_filing_no)
                if action == "conditional":
                    self.assertEqual(obj.conditions_json,
                                     ["限高 100 米", "避开人群"])

                record = ReviewRecord.objects.get(application_id=pk)
                self.assertEqual(record.action, action)
                self.assertEqual(record.opinion, body["opinion"])
                self.assertEqual(record.status_before, "submitted")
                self.assertEqual(record.status_after, expected_status)

    def test_decision_without_opinion_rejected_for_all_four(self):
        pk = self._submitted_application()
        self._auth("dec_reviewer", "rev123456")
        for path in ("approve", "approve-with-conditions", "reject", "return"):
            with self.subTest(decision=path):
                resp = self.client.post(f"/api/applications/{pk}/{path}/", {},
                                        format="json",
                                        HTTP_ACCEPT="application/json")
                self.assertEqual(resp.status_code, 400)
                self.assertIn("opinion", resp.data)
        self.assertFalse(ReviewRecord.objects.filter(application_id=pk).exists())

    def test_repeat_decision_rejected_with_409(self):
        pk = self._submitted_application()
        self._auth("dec_reviewer", "rev123456")
        first = self.client.post(f"/api/applications/{pk}/approve/",
                                 {"opinion": "同意"}, format="json")
        self.assertEqual(first.status_code, 200, first.data)
        again = self.client.post(f"/api/applications/{pk}/approve/",
                                 {"opinion": "再批一次"}, format="json",
                                 HTTP_ACCEPT="application/json")
        self.assertEqual(again.status_code, 409)
        self.assertEqual(ReviewRecord.objects.filter(application_id=pk).count(), 1)

    def test_operation_logs_record_decisions(self):
        pk = self._submitted_application()
        self._auth("dec_reviewer", "rev123456")
        resp = self.client.post(f"/api/applications/{pk}/approve-with-conditions/",
                                {"opinion": "同意并附加条件",
                                 "conditions": ["限高 100 米"]}, format="json")
        self.assertEqual(resp.status_code, 200, resp.data)
        logs = self.client.get(
            "/api/operation-logs/?action=application.conditional",
            HTTP_ACCEPT="application/json")
        self.assertEqual(logs.status_code, 200)
        self.assertGreaterEqual(logs.data["count"], 1)
        self.assertEqual(logs.data["results"][0]["action"],
                         "application.conditional")

    # ---------- FR-018：附件上传执行断言 ----------

    def test_attachment_upload_returns_201_and_persists(self):
        self._auth("dec_applicant", "app123456")
        pk = self._create()
        resp = self.client.post(
            f"/api/applications/{pk}/attachments/",
            {"file": SimpleUploadedFile("plan.txt", b"flight plan",
                                        content_type="text/plain"),
             "category": "plan"},
            format="multipart", HTTP_ACCEPT="application/json")
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data["original_name"], "plan.txt")
        self.assertEqual(resp.data["size_bytes"], len(b"flight plan"))
        self.assertEqual(resp.data["category"], "plan")
        self.assertEqual(Attachment.objects.filter(application_id=pk).count(), 1)
        detail = self.client.get(f"/api/applications/{pk}/",
                                 HTTP_ACCEPT="application/json")
        self.assertEqual(len(detail.data["attachments"]), 1)

    def test_attachment_upload_validation(self):
        self._auth("dec_applicant", "app123456")
        pk = self._create()
        url = f"/api/applications/{pk}/attachments/"

        missing = self.client.post(url, {"category": "plan"},
                                   format="multipart")
        self.assertEqual(missing.status_code, 400)
        self.assertIn("file", missing.data)

        bad_category = self.client.post(url, {
            "file": SimpleUploadedFile("a.txt", b"a", content_type="text/plain"),
            "category": "unknown"}, format="multipart")
        self.assertEqual(bad_category.status_code, 400)
        self.assertIn("category", bad_category.data)

        with override_settings(FILE_UPLOAD_MAX_MEMORY_SIZE=10):
            oversize = self.client.post(url, {
                "file": SimpleUploadedFile("big.txt", b"x" * 11,
                                          content_type="text/plain"),
                "category": "plan"}, format="multipart")
        self.assertEqual(oversize.status_code, 400)
        self.assertIn("file", oversize.data)
        self.assertEqual(Attachment.objects.filter(application_id=pk).count(), 0)

        # B2-09：非白名单 MIME + 扩展名返回 400。
        bad_type = self.client.post(url, {
            "file": SimpleUploadedFile("evil.exe", b"MZ",
                                       content_type="application/x-msdownload"),
            "category": "plan"}, format="multipart")
        self.assertEqual(bad_type.status_code, 400)
        self.assertIn("file", bad_type.data)
        self.assertEqual(Attachment.objects.filter(application_id=pk).count(), 0)

    def test_attachment_upload_rejected_after_submit(self):
        pk = self._submitted_application()
        resp = self.client.post(
            f"/api/applications/{pk}/attachments/",
            {"file": SimpleUploadedFile("late.txt", b"late",
                                        content_type="text/plain")},
            format="multipart", HTTP_ACCEPT="application/json")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(Attachment.objects.filter(application_id=pk).count(), 0)

    def test_other_applicant_cannot_upload_to_draft(self):
        self._auth("dec_applicant", "app123456")
        pk = self._create()
        self._auth("dec_other", "app123456")
        resp = self.client.post(
            f"/api/applications/{pk}/attachments/",
            {"file": SimpleUploadedFile("other.txt", b"other",
                                        content_type="text/plain")},
            format="multipart", HTTP_ACCEPT="application/json")
        # 列表 queryset 已按申请人过滤，他人草稿不可见（404 而非 403）
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(Attachment.objects.filter(application_id=pk).count(), 0)


class AttachmentDownloadTests(APITestCase):
    """B-R01：附件 API 流式下载（与 material 同口径）。"""

    @classmethod
    def setUpTestData(cls):
        cls.applicant = User.objects.create_user(
            username="dl_applicant", password="app123456",
            real_name="下载申请者", role=User.Role.APPLICANT,
            user_type=User.UserType.PERSONAL)
        cls.other = User.objects.create_user(
            username="dl_other", password="app123456",
            real_name="其他申请者", role=User.Role.APPLICANT,
            user_type=User.UserType.PERSONAL, phone="13900000019")
        cls.reviewer = User.objects.create_user(
            username="dl_reviewer", password="rev123456",
            real_name="下载审核员", role=User.Role.REVIEWER,
            user_type=User.UserType.ORGANIZATION,
            org_name="演示空域管理机构", phone="13900000018")
        AirspaceZone.objects.create(
            code="DL-ZONE-A", name="下载测试可申请区",
            zone_type=AirspaceZone.ZoneType.FREE,
            boundary=_square(BASE_LON, BASE_LAT, 0.030, 0.030),
            min_altitude_m=0, max_altitude_m=120, is_active=True)

    def _auth(self, username, password):
        resp = self.client.post(
            "/api/auth/token/", {"username": username, "password": password},
            format="json")
        self.assertEqual(resp.status_code, 200, resp.data)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {resp.data['access']}")

    def _draft(self):
        now = timezone.now() + timedelta(days=5)
        payload = {
            "title": "下载测试申请", "purpose": "performance",
            "flight_area": _geojson_box(BASE_LON, BASE_LAT, 0.001),
            "start_time": now.isoformat(),
            "end_time": (now + timedelta(hours=2)).isoformat(),
            "max_altitude_m": 100,
        }
        resp = self.client.post("/api/applications/", payload, format="json")
        self.assertEqual(resp.status_code, 201, resp.data)
        return resp.data["id"]

    def _upload(self, pk, content=b"B-R01 attachment payload\n" * 4):
        import hashlib
        sha = hashlib.sha256(content).hexdigest()
        resp = self.client.post(
            f"/api/applications/{pk}/attachments/",
            {"file": SimpleUploadedFile("plan.txt", content,
                                        content_type="text/plain"),
             "category": "plan"}, format="multipart")
        self.assertEqual(resp.status_code, 201, resp.data)
        return resp.data["id"], sha, content

    def test_upload_returns_api_url_not_object_direct_link(self):
        self._auth("dl_applicant", "app123456")
        pk = self._draft()
        aid, sha, _ = self._upload(pk)
        # 出参不再含 file 直链，改为 API 下载 URL + sha256
        detail = self.client.get(f"/api/applications/{pk}/",
                                 HTTP_ACCEPT="application/json")
        att = detail.data["attachments"][0]
        self.assertNotIn("file", att)
        self.assertEqual(att["url"],
                         f"/api/applications/{pk}/attachments/{aid}/download/")
        self.assertEqual(att["sha256"], sha)

    def test_download_streams_bytes_with_sha256_header(self):
        self._auth("dl_applicant", "app123456")
        pk = self._draft()
        aid, sha, content = self._upload(pk)
        resp = self.client.get(f"/api/applications/{pk}/attachments/{aid}/download/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(b"".join(resp.streaming_content), content)
        self.assertEqual(resp["X-File-Sha256"], sha)

    def test_download_anonymous_401(self):
        self._auth("dl_applicant", "app123456")
        pk = self._draft()
        aid, _, _ = self._upload(pk)
        self.client.credentials()  # 清掉令牌
        resp = self.client.get(f"/api/applications/{pk}/attachments/{aid}/download/")
        self.assertEqual(resp.status_code, 401)

    def test_download_foreign_application_404(self):
        self._auth("dl_applicant", "app123456")
        pk = self._draft()
        aid, _, _ = self._upload(pk)
        self._auth("dl_other", "app123456")
        resp = self.client.get(f"/api/applications/{pk}/attachments/{aid}/download/")
        self.assertEqual(resp.status_code, 404)

    def test_download_foreign_attachment_404(self):
        self._auth("dl_applicant", "app123456")
        pk = self._draft()
        aid, _, _ = self._upload(pk)
        pk2 = self._draft()
        # 附件属于 pk 但请求走 pk2 的路径 → 404，避免跨申请枚举
        resp = self.client.get(f"/api/applications/{pk2}/attachments/{aid}/download/")
        self.assertEqual(resp.status_code, 404)

    def test_reviewer_can_download(self):
        self._auth("dl_applicant", "app123456")
        pk = self._draft()
        aid, sha, content = self._upload(pk)
        self._auth("dl_reviewer", "rev123456")
        resp = self.client.get(f"/api/applications/{pk}/attachments/{aid}/download/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["X-File-Sha256"], sha)
