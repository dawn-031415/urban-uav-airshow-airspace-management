"""申请者注册与管理员审核激活的接口测试。"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from compliance.models import Notification

User = get_user_model()


class RegistrationFlowTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            username="admin_test", password="adm123456", real_name="管理员",
            role=User.Role.ADMIN, is_active=True)
        self.reviewer = User.objects.create_user(
            username="reviewer_test", password="rev123456", real_name="审核员",
            role=User.Role.REVIEWER, is_active=True)

    def register(self, **overrides):
        payload = {
            "username": "new_applicant",
            "password": "pass123456",
            "real_name": "新申请者",
            "user_type": User.UserType.PERSONAL,
            "org_name": "",
        }
        payload.update(overrides)
        return self.client.post("/api/auth/register/", payload, format="json")

    def test_register_personal_requires_admin_activation(self):
        response = self.register()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["registration_status"], "pending")
        user = User.objects.get(username="new_applicant")
        self.assertFalse(user.is_active)
        self.assertEqual(user.role, User.Role.APPLICANT)
        self.assertEqual(user.registration_status, User.RegistrationStatus.PENDING)

    def test_register_organization_requires_org_name(self):
        response = self.register(user_type=User.UserType.ORGANIZATION,
                                 org_name="  ")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("org_name", response.data)

    def test_register_rejects_duplicate_username_and_short_password(self):
        self.register()
        duplicate = self.register()
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)
        short = self.register(username="short_pwd", password="123")
        self.assertEqual(short.status_code, status.HTTP_400_BAD_REQUEST)

    def test_pending_user_cannot_obtain_token(self):
        self.register()
        response = self.client.post("/api/auth/token/", {
            "username": "new_applicant", "password": "pass123456",
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_status_endpoint_reports_registration_progress(self):
        self.register()
        pending = self.client.post("/api/auth/registration-status/",
                                   {"username": "new_applicant"}, format="json")
        self.assertEqual(pending.data["status"], "pending")

        user = User.objects.get(username="new_applicant")
        user.is_active = True
        user.registration_status = User.RegistrationStatus.APPROVED
        user.save(update_fields=["is_active", "registration_status"])
        approved = self.client.post("/api/auth/registration-status/",
                                    {"username": "new_applicant"}, format="json")
        self.assertEqual(approved.data["status"], "approved")
        self.assertTrue(approved.data["is_active"])

        unknown = self.client.post("/api/auth/registration-status/",
                                   {"username": "no_such_user"}, format="json")
        self.assertEqual(unknown.data["status"], "unknown")

    def test_admin_can_approve_and_user_can_login(self):
        self.register()
        user = User.objects.get(username="new_applicant")

        self.client.force_authenticate(self.reviewer)
        forbidden = self.client.get("/api/auth/registrations/")
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(self.admin)
        listing = self.client.get("/api/auth/registrations/")
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual([row["username"] for row in listing.data],
                         ["new_applicant"])

        approved = self.client.post(
            f"/api/auth/registrations/{user.id}/review/",
            {"action": "approve"}, format="json")
        self.assertEqual(approved.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertEqual(user.registration_status, User.RegistrationStatus.APPROVED)
        self.assertTrue(Notification.objects.filter(
            user=user, title="账号已激活").exists())

        self.client.force_authenticate(user=None)
        login = self.client.post("/api/auth/token/", {
            "username": "new_applicant", "password": "pass123456",
        }, format="json")
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        self.assertIn("access", login.data)

    def test_admin_can_reject_with_reason_notification(self):
        self.register()
        user = User.objects.get(username="new_applicant")
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            f"/api/auth/registrations/{user.id}/review/",
            {"action": "reject", "reason": "单位信息需补充"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertFalse(user.is_active)
        self.assertEqual(user.registration_status, User.RegistrationStatus.REJECTED)
        note = Notification.objects.get(user=user, title="注册申请未通过")
        self.assertIn("单位信息需补充", note.content)


class ReviewerManagementTests(TestCase):
    """K-07~K-09：管理员创建 / 停用 / 启用审核员。"""

    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            username="mgr_admin", password="adm123456", real_name="管理员",
            role=User.Role.ADMIN, is_active=True, phone="13600000001")
        self.reviewer = User.objects.create_user(
            username="mgr_reviewer", password="rev123456", real_name="审核员",
            role=User.Role.REVIEWER, is_active=True, phone="13600000002")

    def _payload(self, **overrides):
        payload = {
            "username": "new_reviewer",
            "password": "rev123456",
            "real_name": "新审核员",
        }
        payload.update(overrides)
        return payload

    def test_reviewer_cannot_list_or_create(self):
        self.client.force_authenticate(self.reviewer)
        self.assertEqual(
            self.client.get("/api/auth/reviewers/").status_code, 403)
        resp = self.client.post("/api/auth/reviewers/",
                                self._payload(), format="json")
        self.assertEqual(resp.status_code, 403)

    def test_unauthenticated_401(self):
        self.assertEqual(
            self.client.get("/api/auth/reviewers/").status_code, 401)

    def test_admin_creates_reviewer_ready_to_login(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.post("/api/auth/reviewers/",
                                self._payload(), format="json")
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        user = User.objects.get(username="new_reviewer")
        self.assertEqual(user.role, User.Role.REVIEWER)
        self.assertTrue(user.is_active)
        self.assertEqual(
            user.registration_status, User.RegistrationStatus.APPROVED)
        self.assertTrue(user.check_password("rev123456"))
        # 新账号可直接登录
        self.client.force_authenticate(user=None)
        login = self.client.post("/api/auth/token/", {
            "username": "new_reviewer", "password": "rev123456",
        }, format="json")
        self.assertEqual(login.status_code, 200)

    def test_password_never_in_response(self):
        self.client.force_authenticate(self.admin)
        created = self.client.post("/api/auth/reviewers/",
                                   self._payload(), format="json")
        self.assertNotIn("password", created.data)
        listing = self.client.get("/api/auth/reviewers/")
        self.assertEqual(listing.status_code, 200)
        for row in listing.data:
            self.assertNotIn("password", row)

    def test_duplicate_username_400(self):
        self.client.force_authenticate(self.admin)
        self.client.post("/api/auth/reviewers/", self._payload(), format="json")
        dup = self.client.post("/api/auth/reviewers/",
                               self._payload(), format="json")
        self.assertEqual(dup.status_code, 400)

    def test_deactivate_then_activate(self):
        self.client.force_authenticate(self.admin)
        created = self.client.post("/api/auth/reviewers/",
                                   self._payload(), format="json")
        uid = created.data["id"]
        off = self.client.post(
            f"/api/auth/reviewers/{uid}/deactivate/", {}, format="json")
        self.assertEqual(off.status_code, 200)
        self.assertFalse(off.data["is_active"])
        user = User.objects.get(pk=uid)
        self.assertFalse(user.is_active)
        # 停用后无法取得 token
        self.client.force_authenticate(user=None)
        denied = self.client.post("/api/auth/token/", {
            "username": "new_reviewer", "password": "rev123456",
        }, format="json")
        self.assertEqual(denied.status_code, 401)
        # 重新启用后恢复
        self.client.force_authenticate(self.admin)
        on = self.client.post(
            f"/api/auth/reviewers/{uid}/activate/", {}, format="json")
        self.assertEqual(on.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.is_active)

    def test_reviewer_cannot_deactivate_self(self):
        self.client.force_authenticate(self.reviewer)
        resp = self.client.post(
            f"/api/auth/reviewers/{self.reviewer.pk}/deactivate/",
            {}, format="json")
        self.assertEqual(resp.status_code, 403)

    def test_all_three_actions_write_operation_log(self):
        from audit.models import OperationLog
        self.client.force_authenticate(self.admin)
        created = self.client.post("/api/auth/reviewers/",
                                   self._payload(), format="json")
        uid = created.data["id"]
        self.client.post(
            f"/api/auth/reviewers/{uid}/deactivate/", {}, format="json")
        self.client.post(
            f"/api/auth/reviewers/{uid}/activate/", {}, format="json")
        for action in ("account.reviewer.create",
                       "account.reviewer.deactivate",
                       "account.reviewer.activate"):
            self.assertTrue(OperationLog.objects.filter(
                action=action, target_id=str(uid)).exists(), action)

    def test_registration_status_untouched_by_deactivate(self):
        self.client.force_authenticate(self.admin)
        created = self.client.post("/api/auth/reviewers/",
                                   self._payload(), format="json")
        uid = created.data["id"]
        self.client.post(
            f"/api/auth/reviewers/{uid}/deactivate/", {}, format="json")
        user = User.objects.get(pk=uid)
        self.assertFalse(user.is_active)
        self.assertEqual(
            user.registration_status, User.RegistrationStatus.APPROVED)
