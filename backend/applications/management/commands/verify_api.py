"""接口层端到端验收：跑真实开发库（含 seed 数据），全部操作事务回滚。

与 `manage.py test applications` 的区别：单测跑独立测试库，本命令跑运行中的
开发库，用于确认演示数据与接口层配合无误。

用法：
    python manage.py verify_api
"""
import json
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.test import Client
from django.utils import timezone

from accounts.models import User
from applications.models import FlightApplication, ReviewRecord
from audit.models import OperationLog

BASE_LON, BASE_LAT = 120.1500, 30.2500
NO_FLY_LON, NO_FLY_LAT = 120.1800, 30.2950


class _Rollback(Exception):
    """用于回滚全部验收数据。"""


def _box(lon, lat, d):
    ring = [[lon - d, lat - d], [lon + d, lat - d],
            [lon + d, lat + d], [lon - d, lat + d],
            [lon - d, lat - d]]
    return {"type": "MultiPolygon", "coordinates": [[ring]]}


def _payload(**overrides):
    start = timezone.now() + timedelta(days=3)
    data = {
        "title": "接口验收申请",
        "purpose": "performance",
        "description": "verify_api 自动创建，事务回滚后不存在",
        "flight_area": _box(BASE_LON, BASE_LAT, 0.001),
        "start_time": start.isoformat(),
        "end_time": (start + timedelta(hours=2)).isoformat(),
        "max_altitude_m": 100,
        "drone_total": 8,
        "drones": [{"model_name": "M300", "quantity": 8,
                    "operator_name": "演示操作员"}],
    }
    data.update(overrides)
    return data


class Command(BaseCommand):
    help = "验证 REST 接口全链路（事务回滚，不污染开发库）"

    def handle(self, *args, **options):
        self.passed = 0
        self.failed = 0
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

    # ---------- 工具 ----------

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
        token = resp.json()["access"]
        self.client.defaults["HTTP_AUTHORIZATION"] = f"Bearer {token}"
        self.client.defaults["HTTP_ACCEPT"] = "application/json"

    def _get(self, path):
        return self.client.get(path)

    def _post(self, path, payload=None):
        return self.client.post(
            path, data=json.dumps(payload or {}),
            content_type="application/json")

    def _new(self, **overrides):
        resp = self._post("/api/applications/", _payload(**overrides))
        return resp, (resp.json().get("id") if resp.status_code == 201 else None)

    # ---------- 主流程 ----------

    def _run(self):
        if not (User.objects.filter(username="applicant01").exists()
                and User.objects.filter(username="reviewer01").exists()):
            raise RuntimeError("缺少演示账号，请先执行 python manage.py seed_demo")

        self._login("applicant01", "app123456")
        me = self._get("/api/auth/me/")
        self._expect("JWT 登录并读取当前用户", me.status_code == 200
                     and me.json()["role"] == "applicant")

        zones = self._get("/api/zones/?is_active=true").json()
        nofly = self._get("/api/no-fly-zones/?is_active=true").json()
        self._expect("空域分区返回 GeoJSON（≥3）",
                     zones["count"] >= 3
                     and zones["results"][0]["boundary"]["type"] == "MultiPolygon",
                     f"实际 {zones['count']} 个")
        self._expect("禁飞区图层可读（≥3）", nofly["count"] >= 3,
                     f"实际 {nofly['count']} 个")

        first, pk = self._new()
        second, pk2 = self._new(title="第二份草稿")
        self._expect("可连续创建两份草稿（编号留空）",
                     first.status_code == 201 and second.status_code == 201
                     and pk and pk2 and pk != pk2)
        self._expect("草稿 application_no 为 null",
                     first.json().get("application_no") is None)
        self._expect("机型资料嵌套写入成功",
                     len(first.json().get("drones", [])) == 1)

        pre = self._get(f"/api/applications/{pk}/conflicts/")
        self._expect("冲突预检为无冲突且不落库",
                     pre.status_code == 200 and pre.json()["level"] == "none"
                     and pre.json()["blocked"] is False)
        self._expect("预检后仍为草稿",
                     self._get(f"/api/applications/{pk}/").json()["status"] == "draft")

        blocked, bpk = self._new(
            title="禁飞区阻断申请",
            flight_area=_box(NO_FLY_LON, NO_FLY_LAT, 0.006))
        blocked_pre = self._get(f"/api/applications/{bpk}/conflicts/")
        self._expect("禁飞区申请预检命中 C-01",
                     blocked_pre.status_code == 200
                     and "C-01" in [i["code"] for i in blocked_pre.json()["items"]])
        blocked_submit = self._post(f"/api/applications/{bpk}/submit/")
        self._expect("阻断级冲突拒绝提交（409）",
                     blocked_submit.status_code == 409,
                     f"实际 {blocked_submit.status_code}")
        self._expect("被拒申请保持草稿状态",
                     FlightApplication.objects.get(pk=bpk).status == "draft")

        submit = self._post(f"/api/applications/{pk}/submit/")
        body = submit.json() if submit.status_code == 200 else {}
        self._expect("合规申请提交成功", submit.status_code == 200
                     and body.get("status") == "submitted",
                     f"实际 {submit.status_code} {str(submit.content[:160])}")
        obj = FlightApplication.objects.get(pk=pk)
        self._expect("受理编号与冲突快照已落库",
                     bool(obj.application_no and obj.application_no.startswith("FA"))
                     and bool(obj.conflict_snapshot),
                     f"编号={obj.application_no} 快照={bool(obj.conflict_snapshot)}")
        self._expect("重复提交被拒绝（409）",
                     self._post(f"/api/applications/{pk}/submit/").status_code == 409)

        self._login("applicant01", "app123456")
        self._expect("申请者无权批复（403）",
                     self._post(f"/api/applications/{pk}/approve/",
                                {"opinion": "自批"}).status_code == 403)

        self._login("reviewer01", "rev123456")
        queue = self._get("/api/applications/review-queue/").json()
        self._expect("审核队列可见待审核申请", queue["count"] >= 1,
                     f"实际 {queue['count']} 条")
        self._expect("审核意见必填（400）",
                     self._post(f"/api/applications/{pk}/approve/").status_code == 400)

        approved = self._post(f"/api/applications/{pk}/approve/",
                              {"opinion": "同意，注意风力影响。"})
        self._expect("批复通过并留痕",
                     approved.status_code == 200
                     and approved.json().get("status") == "approved"
                     and ReviewRecord.objects.filter(application_id=pk).count() == 1,
                     f"实际 {approved.status_code}")

        logs = self._get("/api/operation-logs/?action=application.submit").json()
        self._expect("提交动作写入操作日志", logs["count"] >= 1,
                     f"实际 {logs['count']} 条")
        self._expect("日志总数增长",
                     OperationLog.objects.filter(action="application.approve").count() >= 1)
