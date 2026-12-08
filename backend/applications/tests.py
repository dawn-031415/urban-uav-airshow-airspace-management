"""接口层验收测试：JWT、角色隔离、冲突预检、提交与审核留痕。

运行：
    python manage.py test applications -v 2
"""
import os
import shutil
import tempfile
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


class CancelHardTests(APITestCase):
    """K-01~K-06：硬删除取消接口 cancel-hard。

    测试自建申请 / 附件 / 审核记录，测后由 Django TestCase 事务回滚 + 临时
    MEDIA_ROOT 清理，不依赖 F9 残留申请，不污染 verify_demo / verify_api。
    """
    @classmethod
    def setUpTestData(cls):
        cls.applicant = User.objects.create_user(
            username="ch_applicant", password="app123456",
            real_name="取消申请者", role=User.Role.APPLICANT,
            phone="13700000001")
        cls.other = User.objects.create_user(
            username="ch_other", password="app123456",
            real_name="他人申请者", role=User.Role.APPLICANT,
            phone="13700000002")
        cls.reviewer = User.objects.create_user(
            username="ch_reviewer", password="rev123456",
            real_name="取消审核员", role=User.Role.REVIEWER,
            phone="13700000003")
        cls.admin = User.objects.create_user(
            username="ch_admin", password="adm123456",
            real_name="取消管理员", role=User.Role.ADMIN,
            phone="13700000004", is_staff=True, is_superuser=True)

    def setUp(self):
        self._media = tempfile.mkdtemp(prefix="cancel-hard-")

    def tearDown(self):
        shutil.rmtree(self._media, ignore_errors=True)

    def _auth(self, username, password=None):
        self.client.force_authenticate(User.objects.get(username=username))

    def _payload(self, **overrides):
        now = timezone.now() + timedelta(days=5)
        payload = {
            "title": "硬删除取消测试",
            "flight_area": _geojson_box(BASE_LON, BASE_LAT, 0.001),
            "start_time": now.isoformat(),
            "end_time": (now + timedelta(hours=1)).isoformat(),
            "max_altitude_m": 80,
            "drone_total": 2,
            "drones": [{"model_name": "M300", "quantity": 2,
                        "operator_name": "操作员"}],
        }
        payload.update(overrides)
        return payload

    def _create(self, status="draft"):
        # 建数据时以申请人身份；后续测试各自 _auth 切换调用者
        self.client.force_authenticate(self.applicant)
        resp = self.client.post("/api/applications/", self._payload(),
                                format="json")
        self.assertEqual(resp.status_code, 201, resp.data)
        app = FlightApplication.objects.get(pk=resp.data["id"])
        if status != "draft":
            app.status = status
            app.application_no = f"FA-TEST-{app.pk:04d}"
            app.save(update_fields=["status", "application_no"])
        return app

    def _attach(self, app, name="plan.pdf"):
        with override_settings(MEDIA_ROOT=self._media):
            return Attachment.objects.create(
                application=app, uploader=self.applicant,
                category=Attachment.Category.PLAN,
                file=SimpleUploadedFile(name, b"%PDF-1.4 test",
                                        content_type="application/pdf"),
                original_name=name, size_bytes=13,
                mime_type="application/pdf", sha256="a" * 64)

    def _cancel(self, app, reason="时间冲突，主动取消", user=None):
        with override_settings(MEDIA_ROOT=self._media):
            if user:
                self.client.force_authenticate(user)
            return self.client.post(
                f"/api/applications/{app.pk}/cancel-hard/",
                {"cancel_reason": reason}, format="json")

    # ---------- 权限与入参 ----------

    def test_unauthenticated_401(self):
        app = self._create("submitted")
        self.client.force_authenticate(user=None)
        resp = self.client.post(
            f"/api/applications/{app.pk}/cancel-hard/",
            {"cancel_reason": "x"}, format="json")
        self.assertEqual(resp.status_code, 401)

    def test_missing_reason_400(self):
        app = self._create("submitted")
        self._auth("ch_applicant", "app123456")
        resp = self.client.post(
            f"/api/applications/{app.pk}/cancel-hard/", {}, format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertIn("cancel_reason", resp.data)

    def test_blank_reason_400(self):
        app = self._create("submitted")
        self._auth("ch_applicant", "app123456")
        resp = self.client.post(
            f"/api/applications/{app.pk}/cancel-hard/",
            {"cancel_reason": "   "}, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_draft_400(self):
        app = self._create("draft")
        self._auth("ch_applicant", "app123456")
        resp = self._cancel(app)
        self.assertEqual(resp.status_code, 400)
        self.assertTrue(FlightApplication.objects.filter(pk=app.pk).exists())

    def test_foreign_application_403(self):
        app = self._create("submitted")
        self._auth("ch_other", "app123456")
        resp = self._cancel(app)
        self.assertEqual(resp.status_code, 403)

    def test_reviewer_403(self):
        app = self._create("submitted")
        self._auth("ch_reviewer", "rev123456")
        resp = self._cancel(app)
        self.assertEqual(resp.status_code, 403)

    def test_nonexistent_404(self):
        self._auth("ch_applicant", "app123456")
        resp = self.client.post("/api/applications/999999/cancel-hard/",
                                {"cancel_reason": "x"}, format="json")
        self.assertEqual(resp.status_code, 404)

    # ---------- 五态可取消 ----------

    def test_five_states_can_cancel_hard(self):
        for state in ("submitted", "approved", "rejected",
                      "returned", "expired"):
            with self.subTest(state=state):
                app = self._create(state)
                self._auth("ch_applicant", "app123456")
                resp = self._cancel(app)
                self.assertEqual(resp.status_code, 200, resp.data)
                self.assertFalse(
                    FlightApplication.objects.filter(pk=app.pk).exists())

    # ---------- 删除与留痕 ----------

    def test_deletes_application_attachment_review_and_file(self):
        with override_settings(MEDIA_ROOT=self._media):
            app = self._create("submitted")
            att = self._attach(app)
            file_path = att.file.path
            self.assertTrue(os.path.exists(file_path))
            # 造一条 ReviewRecord
            ReviewRecord.objects.create(
                application=app, reviewer=self.reviewer,
                action=ReviewRecord.Action.APPROVE, opinion="同意",
                status_before="submitted", status_after="approved")
            self._auth("ch_applicant", "app123456")
            resp = self._cancel(app)
            self.assertEqual(resp.status_code, 200, resp.data)
            self.assertFalse(FlightApplication.objects.filter(pk=app.pk).exists())
            self.assertFalse(Attachment.objects.filter(application_id=app.pk).exists())
            self.assertFalse(ReviewRecord.objects.filter(application_id=app.pk).exists())
            self.assertFalse(os.path.exists(file_path))

    def test_operation_log_persists_with_detail(self):
        from audit.models import OperationLog
        app = self._create("approved")
        att = self._attach(app)
        self._auth("ch_applicant", "app123456")
        resp = self._cancel(app, reason="主动取消")
        self.assertEqual(resp.status_code, 200, resp.data)
        log = OperationLog.objects.get(
            action="application.cancel_hard",
            target_type="applications.flightapplication",
            target_id=str(app.pk))
        self.assertEqual(log.detail["cancel_reason"], "主动取消")
        self.assertEqual(log.detail["status_before"], "approved")
        self.assertEqual(log.detail["application_no"], app.application_no)
        self.assertEqual(log.detail["title"], app.title)
        self.assertEqual(log.detail["operator_role"], User.Role.APPLICANT)
        self.assertEqual(len(log.detail["attachments"]), 1)
        self.assertEqual(log.detail["attachments"][0]["sha256"], "a" * 64)
        self.assertEqual(log.detail["operator_username"], "ch_applicant")

    def test_response_fields(self):
        app = self._create("submitted")
        self._auth("ch_applicant", "app123456")
        resp = self._cancel(app)
        self.assertEqual(resp.status_code, 200, resp.data)
        for key in ("detail", "id", "application_no",
                    "status_before", "cancelled_at"):
            self.assertIn(key, resp.data)
        self.assertEqual(resp.data["id"], app.pk)
        self.assertEqual(resp.data["status_before"], "submitted")

    # ---------- 通知 ----------

    def test_owner_cancel_notifies_reviewers_and_admins(self):
        from compliance.models import Notification
        app = self._create("submitted")
        self._auth("ch_applicant", "app123456")
        resp = self._cancel(app)
        self.assertEqual(resp.status_code, 200, resp.data)
        # 管理员与审核人员各收到一条 WARN
        self.assertTrue(Notification.objects.filter(
            user=self.admin, level=Notification.Level.WARN,
            title__contains=app.title).exists())
        self.assertTrue(Notification.objects.filter(
            user=self.reviewer, level=Notification.Level.WARN).exists())
        # 本人不收到（本人取消通知管理员+审核人员）
        self.assertFalse(Notification.objects.filter(
            user=self.applicant, title__contains=app.title).exists())

    def test_admin_cancel_notifies_applicant(self):
        from compliance.models import Notification
        app = self._create("submitted")
        self._auth("ch_admin", "adm123456")
        resp = self._cancel(app, reason="管理员代取消")
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertTrue(Notification.objects.filter(
            user=self.applicant, level=Notification.Level.WARN,
            title__contains=app.title).exists())

    def test_actor_deleted_log_survives(self):
        from audit.models import OperationLog
        app = self._create("submitted")
        self._auth("ch_applicant", "app123456")
        resp = self._cancel(app)
        self.assertEqual(resp.status_code, 200, resp.data)
        log = OperationLog.objects.get(
            action="application.cancel_hard", target_id=str(app.pk))
        self.applicant.delete()  # SET_NULL：日志保留
        log.refresh_from_db()
        self.assertIsNone(log.actor)


class DroneTotalAndCategoryTests(APITestCase):
    """FR-031/032（K-15~K-20）：总架数一致性 + 两类申报附件类别。"""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="fr31_applicant", password="app123456",
            real_name="多机型测试", role=User.Role.APPLICANT,
            phone="13500000001")

    def setUp(self):
        self._media = tempfile.mkdtemp(prefix="fr31-")
        self.client.force_authenticate(self.user)

    def tearDown(self):
        shutil.rmtree(self._media, ignore_errors=True)

    def _payload(self, **overrides):
        now = timezone.now() + timedelta(days=4)
        payload = {
            "title": "多机型测试",
            "flight_area": _geojson_box(BASE_LON, BASE_LAT, 0.001),
            "start_time": now.isoformat(),
            "end_time": (now + timedelta(hours=1)).isoformat(),
            "max_altitude_m": 90,
            "drone_total": 3,
            "drones": [
                {"model_name": "M300", "quantity": 2, "operator_name": "甲"},
                {"model_name": "M30", "quantity": 1, "operator_name": "乙"},
            ],
        }
        payload.update(overrides)
        return payload

    def _create(self, **overrides):
        return self.client.post("/api/applications/", self._payload(**overrides),
                                format="json")

    # ---------- 合计校验 ----------

    def test_matching_total_creates_multiple_drones(self):
        resp = self._create()
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(
            FlightApplication.objects.get(pk=resp.data["id"]).drones.count(), 2)

    def test_mismatched_total_returns_400(self):
        resp = self._create(drone_total=99)
        self.assertEqual(resp.status_code, 400)
        self.assertIn("drone_total", resp.data)
        self.assertIn("99", str(resp.data))

    def test_full_update_replaces_drones_and_rechecks_total(self):
        created = self._create()
        pk = created.data["id"]
        # 更新为单行合计 5
        ok = self.client.put(
            f"/api/applications/{pk}/",
            self._payload(drone_total=5, drones=[
                {"model_name": "M350", "quantity": 5, "operator_name": "丙"}]),
            format="json")
        self.assertEqual(ok.status_code, 200, ok.data)
        app = FlightApplication.objects.get(pk=pk)
        self.assertEqual(app.drones.count(), 1)
        self.assertEqual(app.drones.first().model_name, "M350")
        # 更新合计不一致 → 400
        bad = self.client.put(
            f"/api/applications/{pk}/",
            self._payload(drone_total=8, drones=[
                {"model_name": "M350", "quantity": 5, "operator_name": "丙"}]),
            format="json")
        self.assertEqual(bad.status_code, 400)

    # ---------- 附件类别 ----------

    def test_new_categories_upload_and_download(self):
        created = self._create()
        pk = created.data["id"]
        for category in ("pilot_license", "uav_license"):
            with self.subTest(category=category):
                with override_settings(MEDIA_ROOT=self._media):
                    resp = self.client.post(
                        f"/api/applications/{pk}/attachments/",
                        {"file": SimpleUploadedFile(
                            f"{category}.pdf", b"%PDF-1.4 x",
                            content_type="application/pdf"),
                         "category": category},
                        format="multipart")
                self.assertEqual(resp.status_code, 201, resp.data)
                self.assertEqual(resp.data["category"], category)
                self.assertTrue(resp.data["sha256"])
                # 下载走既有端点（同一 MEDIA_ROOT 上下文内）
                with override_settings(MEDIA_ROOT=self._media):
                    dl = self.client.get(resp.data["url"])
                self.assertEqual(dl.status_code, 200)

    def test_new_categories_not_in_material_mapping(self):
        from compliance.services import ATTACHMENT_TO_MATERIAL
        self.assertNotIn("pilot_license", ATTACHMENT_TO_MATERIAL)
        self.assertNotIn("uav_license", ATTACHMENT_TO_MATERIAL)

    def test_invalid_category_400(self):
        created = self._create()
        pk = created.data["id"]
        with override_settings(MEDIA_ROOT=self._media):
            resp = self.client.post(
                f"/api/applications/{pk}/attachments/",
                {"file": SimpleUploadedFile(
                    "x.pdf", b"%PDF", content_type="application/pdf"),
                 "category": "not_a_category"},
                format="multipart")
        self.assertEqual(resp.status_code, 400)


class ExportPackageTests(APITestCase):
    """K-24：申报包 PDF 导出（辅助工具声明 + 附件 SHA-256 索引，无 ZIP）。"""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="exp_user", password="app123456", real_name="导出用户",
            role=User.Role.APPLICANT, phone="13400000001")
        cls.other = User.objects.create_user(
            username="exp_other", password="app123456", real_name="他人",
            role=User.Role.APPLICANT, phone="13400000002")
        cls.admin = User.objects.create_user(
            username="exp_admin", password="adm123456", real_name="管理员",
            role=User.Role.ADMIN, phone="13400000003",
            is_staff=True, is_superuser=True)

    def setUp(self):
        self._media = tempfile.mkdtemp(prefix="export-")
        self.client.force_authenticate(self.user)

    def tearDown(self):
        shutil.rmtree(self._media, ignore_errors=True)

    def _create(self):
        now = timezone.now() + timedelta(days=3)
        resp = self.client.post("/api/applications/", {
            "title": "导出测试表演",
            "flight_area": _geojson_box(BASE_LON, BASE_LAT, 0.001),
            "start_time": now.isoformat(),
            "end_time": (now + timedelta(hours=1)).isoformat(),
            "max_altitude_m": 100, "drone_total": 2,
            "drones": [{"model_name": "M300", "quantity": 2,
                        "operator_name": "操作员"}],
        }, format="json")
        self.assertEqual(resp.status_code, 201, resp.data)
        app = FlightApplication.objects.get(pk=resp.data["id"])
        app.status = "submitted"
        app.application_no = f"FA-EXP-{app.pk:04d}"
        app.save(update_fields=["status", "application_no"])
        return app

    def test_owner_can_export_pdf(self):
        app = self._create()
        resp = self.client.get(f"/api/applications/{app.pk}/export-package/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")
        self.assertIn("application/pdf", resp.get("Content-Type", ""))
        self.assertTrue(resp.content.startswith(b"%PDF"))
        self.assertIn(app.application_no, resp["Content-Disposition"])

    def test_admin_can_export(self):
        app = self._create()
        self.client.force_authenticate(self.admin)
        resp = self.client.get(f"/api/applications/{app.pk}/export-package/")
        self.assertEqual(resp.status_code, 200)

    def test_other_forbidden_and_anonymous_unauthorized(self):
        app = self._create()
        self.client.force_authenticate(self.other)
        self.assertEqual(
            self.client.get(
                f"/api/applications/{app.pk}/export-package/").status_code, 403)
        self.client.force_authenticate(user=None)
        self.assertEqual(
            self.client.get(
                f"/api/applications/{app.pk}/export-package/").status_code, 401)

    def test_pdf_contains_declaration_and_attachment_sha256(self):
        from applications.services.export_service import (
            FOOTER_DECLARATION, build_package_pdf)
        app = self._create()
        with override_settings(MEDIA_ROOT=self._media):
            Attachment.objects.create(
                application=app, uploader=self.user,
                category=Attachment.Category.PLAN,
                file=SimpleUploadedFile("plan.pdf", b"%PDF-1.4 x",
                                        content_type="application/pdf"),
                original_name="plan.pdf", size_bytes=10,
                mime_type="application/pdf", sha256="deadbeef" * 8)
        pdf = build_package_pdf(app)
        self.assertTrue(pdf.startswith(b"%PDF"))
        # PDF 内嵌中文声明以 CID 编码，这里检查服务导出的文案常量逐字固定
        self.assertEqual(FOOTER_DECLARATION,
                         "辅助工具，不产生行政许可；正式审批以官方渠道为准")
        # reportlab 默认压缩内容流，解压后应能检索到 ASCII 的 SHA-256
        import base64
        import re
        import zlib
        streams = re.findall(rb"stream\r?\n(.*?)endstream", pdf, re.S)
        decoded = b""
        for stream in streams:
            try:
                s = stream.strip()
                if s.endswith(b"~>"):
                    s = s[:-2]
                decoded += zlib.decompress(base64.a85decode(s, adobe=False))
            except Exception:
                continue
        # CID 字体把 ASCII 编成 UTF-16BE，NUL 以字面八进制转义 \\000 写出
        compact = decoded.replace(b"\\000", b"")
        self.assertIn(b"deadbeef" * 8, compact)

    def test_no_zip_endpoint_and_no_license_wording_in_declaration(self):
        from applications.services.export_service import (
            COVER_TITLE, FOOTER_DECLARATION)
        self.assertIn("辅助工具", COVER_TITLE)
        self.assertIn("非行政许可", COVER_TITLE)
        self.assertNotIn("许可证", FOOTER_DECLARATION)
        self.assertNotIn("批准飞行", FOOTER_DECLARATION)


class DeclarationFieldsAndCredentialsTests(APITestCase):
    """K-22~K-28：申报要素选填字段、证件复用、WARN 提示（不新增 BLOCK）。"""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="decl_user", password="app123456", real_name="申报用户",
            role=User.Role.APPLICANT, phone="13300000001")
        cls.other = User.objects.create_user(
            username="decl_other", password="app123456", real_name="他人",
            role=User.Role.APPLICANT, phone="13300000002")

    def setUp(self):
        self.client.force_authenticate(self.user)

    def _payload(self, **overrides):
        now = timezone.now() + timedelta(days=3)
        payload = {
            "title": "申报要素测试",
            "flight_area": _geojson_box(BASE_LON, BASE_LAT, 0.001),
            "start_time": now.isoformat(),
            "end_time": (now + timedelta(hours=1)).isoformat(),
            "max_altitude_m": 100, "drone_total": 2,
            "drones": [{"model_name": "M300", "quantity": 2,
                        "operator_name": "操作员"}],
        }
        payload.update(overrides)
        return payload

    def _create(self, **overrides):
        resp = self.client.post("/api/applications/", self._payload(**overrides),
                                format="json")
        self.assertEqual(resp.status_code, 201, resp.data)
        return FlightApplication.objects.get(pk=resp.data["id"])

    # ---------- 申报要素选填字段 ----------

    def test_optional_fields_empty_can_submit(self):
        app = self._create()  # 全部选填字段留空
        for field in ("takeoff_site", "comm_contact", "freq_band",
                      "surveillance", "emergency_plan", "special_support"):
            self.assertEqual(getattr(app, field), "")
        self.assertFalse(app.ground_safety_confirmed)

    def test_filled_fields_in_serializer_and_pdf(self):
        app = self._create(
            takeoff_site="滨江起降点", comm_contact="13800000000",
            freq_band="2400-2483MHz", emergency_plan="备降方案A")
        resp = self.client.get(f"/api/applications/{app.pk}/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["takeoff_site"], "滨江起降点")
        self.assertEqual(resp.data["emergency_plan"], "备降方案A")
        # PDF 包含已填字段（解压后检索中文以 CID 编码，这里验证 PDF 可生成且非空）
        pdf = self.client.get(f"/api/applications/{app.pk}/export-package/")
        self.assertEqual(pdf.status_code, 200)
        self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_ground_safety_confirm_does_not_change_precheck(self):
        from compliance.services import precheck_payload
        from datetime import timedelta as _td
        start = (timezone.now() + _td(days=3)).isoformat()
        # 规则载荷（camelCase），与 application API 载荷分开
        payload = {
            "activityName": "申报要素测试", "organizer": "演示文化传媒有限公司",
            "activityType": "performance",
            "geom": _geojson_box(BASE_LON, BASE_LAT, 0.001),
            "centerLng": BASE_LON, "centerLat": BASE_LAT,
            "takeoffLng": BASE_LON, "takeoffLat": BASE_LAT,
            "altLower": 60, "altUpper": 100,
            "startTime": start,
            "endTime": (timezone.now() + _td(days=3, hours=1)).isoformat(),
            "formationCount": 2, "expectedAudience": 100, "isNight": False,
            "materials": [],
        }
        before = precheck_payload(payload, user=self.user)
        app = self._create(ground_safety_confirmed=True)
        # 勾选只写展示字段；规则入参不含该字段，判定不变
        self.assertTrue(app.ground_safety_confirmed)
        self.assertEqual(before["overallLevel"], precheck_payload(
            payload, user=self.user)["overallLevel"])

    # ---------- WARN 提示字段 ----------

    def test_deadline_and_jurisdiction_hints_are_warn_only(self):
        app = self._create()
        resp = self.client.get(f"/api/applications/{app.pk}/")
        self.assertIn("deadline_hint", resp.data)
        self.assertIn("jurisdiction_hint", resp.data)
        self.assertIn("level", resp.data["deadline_hint"])
        self.assertIn("message", resp.data["jurisdiction_hint"])

    def test_selfcheck_warnings_no_block(self):
        from compliance.rules import selfcheck_warnings, BLOCK
        warnings = selfcheck_warnings(
            missing_fields=True, deadline_near=True, path_name="常规审批",
            sla_working_days=5, ground_safety_unconfirmed=True,
            attachment_uploaded=True)
        self.assertEqual(len(warnings), 5)
        self.assertTrue(all(w["level"] != BLOCK for w in warnings))
        self.assertIn("不影响提交", warnings[0]["message"])

    def test_threshold_boundaries_unchanged(self):
        # 人数 1000/5000、架次 1000 边界仍由既有规则处理，不新增 BLOCK
        from compliance.services import precheck_payload
        from compliance.rules import DEFAULT_CONFIG
        from datetime import timedelta as _td
        self.assertEqual(DEFAULT_CONFIG["maxFormationCount"], 1500)
        start = (timezone.now() + _td(days=3)).isoformat()
        for audience in (1000, 5000):
            for count in (1000, 1500):
                payload = {
                    "activityName": "边界测试", "organizer": "演示文化传媒有限公司",
                    "geom": _geojson_box(BASE_LON, BASE_LAT, 0.001),
                    "centerLng": BASE_LON, "centerLat": BASE_LAT,
                    "takeoffLng": BASE_LON, "takeoffLat": BASE_LAT,
                    "altLower": 60, "altUpper": 100,
                    "startTime": start,
                    "endTime": (timezone.now() + _td(days=3, hours=1)).isoformat(),
                    "formationCount": count, "expectedAudience": audience,
                    "materials": [],
                }
                result = precheck_payload(payload, user=self.user)
                self.assertIn("overallLevel", result)

    # ---------- 证件复用 ----------

    def test_credential_crud_owner_isolated(self):
        resp = self.client.post("/api/credentials/", {
            "label": "无人机驾驶员执照", "credential_no": "UAV-12345",
            "valid_until": "2030-01-01", "remark": "常用",
        }, format="json")
        self.assertEqual(resp.status_code, 201, resp.data)
        cid = resp.data["id"]
        # 本人可见（DRF 默认分页，取 results）
        listing = self.client.get("/api/credentials/").data
        rows = listing["results"] if isinstance(listing, dict) else listing
        self.assertEqual(rows[0]["id"], cid)
        # 他人不可见
        self.client.force_authenticate(self.other)
        other_list = self.client.get("/api/credentials/").data
        other_rows = other_list["results"] if isinstance(other_list, dict) else other_list
        self.assertEqual(other_rows, [])
        # 他人直接访问详情 → 404（queryset 已按 owner 过滤）
        self.assertEqual(self.client.get(f"/api/credentials/{cid}/").status_code, 404)

    def test_expired_credential_does_not_block(self):
        from datetime import date
        cred = self.client.post("/api/credentials/", {
            "label": "过期证件", "credential_no": "EXP-1",
            "valid_until": "2020-01-01",
        }, format="json")
        self.assertEqual(cred.status_code, 201)
        # 过期证件可存在、可被引用；不阻断提交
        app = self._create(title="引用过期证件")
        self.assertEqual(app.status, "draft")

    def test_credential_cannot_set_owner(self):
        resp = self.client.post("/api/credentials/", {
            "label": "测试", "credential_no": "X", "owner": self.other.pk,
        }, format="json")
        self.assertEqual(resp.status_code, 201)
        from applications.models import CredentialInfo
        self.assertEqual(
            CredentialInfo.objects.get(pk=resp.data["id"]).owner_id, self.user.pk)


class WarnApiExitTests(APITestCase):
    """P07（FR-035/040）：selfcheck_warnings 三条文案的 API 出口。

    验收命令：
        docker compose exec backend python manage.py test \
            applications.tests.WarnApiExitTests -v 2
    断言语气全部为 WARN / INFO，不产生 BLOCK；文案逐字取自 rules.selfcheck_warnings()。
    """

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="warn_exit_user", password="app123456", real_name="WARN出口用户",
            role=User.Role.APPLICANT, phone="13200000001")

    def setUp(self):
        self._media = tempfile.mkdtemp(prefix="warn-exit-")
        self.client.force_authenticate(self.user)

    def tearDown(self):
        shutil.rmtree(self._media, ignore_errors=True)

    def _payload(self, **overrides):
        now = timezone.now() + timedelta(days=3)
        payload = {
            "title": "WARN 出口测试",
            "flight_area": _geojson_box(BASE_LON, BASE_LAT, 0.001),
            "start_time": now.isoformat(),
            "end_time": (now + timedelta(hours=1)).isoformat(),
            "max_altitude_m": 100, "drone_total": 1,
            "drones": [{"model_name": "M300", "quantity": 1,
                        "operator_name": "操作员"}],
        }
        payload.update(overrides)
        return payload

    def _create(self, **overrides):
        resp = self.client.post("/api/applications/", self._payload(**overrides),
                                format="json")
        self.assertEqual(resp.status_code, 201, resp.data)
        return FlightApplication.objects.get(pk=resp.data["id"])

    def _detail(self, app):
        resp = self.client.get(f"/api/applications/{app.pk}/")
        self.assertEqual(resp.status_code, 200, resp.data)
        return resp.data

    def _attach(self, app, name="plan.pdf"):
        with override_settings(MEDIA_ROOT=self._media):
            return Attachment.objects.create(
                application=app, uploader=self.user,
                category=Attachment.Category.PLAN,
                file=SimpleUploadedFile(name, b"%PDF-1.4 x",
                                        content_type="application/pdf"),
                original_name=name, size_bytes=10,
                mime_type="application/pdf", sha256="b" * 64)

    # ---------- 出口存在性 ----------

    def test_three_hints_exist_in_detail_response(self):
        app = self._create()
        data = self._detail(app)
        for key in ("declaration_hint", "ground_safety_hint", "attachment_hint"):
            self.assertIn(key, data, key)
            self.assertIn("level", data[key])
            self.assertIn("message", data[key])

    # ---------- 申报要素缺项（FR-035） ----------

    def test_declaration_hint_warn_when_missing(self):
        app = self._create()  # 六项选填要素全空
        hint = self._detail(app)["declaration_hint"]
        self.assertEqual(hint["level"], "WARN")
        self.assertEqual(hint["code"], "DECLARATION_INCOMPLETE")
        self.assertEqual(
            hint["message"], "申报要素尚有缺项，建议补全后再提交；本提示不影响提交。")
        self.assertEqual(len(hint["missing_fields"]), 6)
        self.assertEqual(hint["filled_count"], 0)

    def test_declaration_hint_info_when_all_filled(self):
        app = self._create(
            takeoff_site="滨江起降点", comm_contact="13800000000",
            freq_band="2400-2483MHz", surveillance="雷达监视",
            emergency_plan="备降方案A", special_support="夜间照明")
        hint = self._detail(app)["declaration_hint"]
        self.assertEqual(hint["level"], "INFO")
        self.assertIsNone(hint["code"])
        self.assertEqual(hint["missing_fields"], [])
        self.assertEqual(hint["filled_count"], 6)

    def test_declaration_hint_partial_missing(self):
        app = self._create(takeoff_site="滨江起降点", comm_contact="13800000000")
        hint = self._detail(app)["declaration_hint"]
        self.assertEqual(hint["level"], "WARN")
        self.assertEqual(hint["filled_count"], 2)
        self.assertEqual(len(hint["missing_fields"]), 4)
        self.assertNotIn("takeoff_site", hint["missing_fields"])

    # ---------- 地面安全（FR-040） ----------

    def test_ground_safety_hint_warn_when_unconfirmed(self):
        app = self._create()
        hint = self._detail(app)["ground_safety_hint"]
        self.assertEqual(hint["level"], "WARN")
        self.assertEqual(hint["code"], "GROUND_SAFETY_UNCONFIRMED")
        self.assertEqual(
            hint["message"], "地面安全事项尚未确认，请线下核实；本提示不影响提交。")
        self.assertFalse(hint["confirmed"])

    def test_ground_safety_hint_info_when_confirmed(self):
        app = self._create(ground_safety_confirmed=True)
        hint = self._detail(app)["ground_safety_hint"]
        self.assertEqual(hint["level"], "INFO")
        self.assertTrue(hint["confirmed"])
        self.assertIsNone(hint["code"])

    # ---------- 附件留档 ----------

    def test_attachment_hint_info_when_no_attachment(self):
        app = self._create()
        hint = self._detail(app)["attachment_hint"]
        self.assertEqual(hint["level"], "INFO")
        self.assertEqual(hint["attachment_count"], 0)

    def test_attachment_hint_warn_when_uploaded(self):
        app = self._create()
        self._attach(app)
        hint = self._detail(app)["attachment_hint"]
        self.assertEqual(hint["level"], "WARN")
        self.assertEqual(hint["code"], "ATTACHMENT_ARCHIVED")
        self.assertEqual(
            hint["message"],
            "上传文件仅作留档，不参与预审；如仍需 M02/M03，请通过材料清单提交。")
        self.assertEqual(hint["attachment_count"], 1)

    # ---------- 红线与共存 ----------

    def test_no_block_level_anywhere(self):
        app = self._create()
        self._attach(app)
        data = self._detail(app)
        for key in ("declaration_hint", "ground_safety_hint", "attachment_hint",
                    "deadline_hint", "jurisdiction_hint"):
            self.assertNotEqual(data[key]["level"], "BLOCK", key)

    def test_three_hints_coexist_with_existing_hints(self):
        app = self._create()
        data = self._detail(app)
        # 既有两条出口仍在，新增三条不覆盖
        for key in ("deadline_hint", "jurisdiction_hint",
                    "declaration_hint", "ground_safety_hint", "attachment_hint"):
            self.assertIn(key, data)

    def test_messages_verbatim_match_rules_source(self):
        from compliance.rules import selfcheck_warnings
        app = self._create()
        self._attach(app)
        data = self._detail(app)
        # 三条文案逐字取自 rules 源，不做二次改写
        self.assertEqual(
            data["declaration_hint"]["message"],
            selfcheck_warnings(missing_fields=True)[0]["message"])
        self.assertEqual(
            data["ground_safety_hint"]["message"],
            selfcheck_warnings(ground_safety_unconfirmed=True)[0]["message"])
        self.assertEqual(
            data["attachment_hint"]["message"],
            selfcheck_warnings(attachment_uploaded=True)[0]["message"])
