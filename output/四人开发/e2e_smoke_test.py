# -*- coding: utf-8 -*-
"""端到端冒烟测试（真实 HTTP，2026-11-29）。

模拟虚构申请数据走完整链路：登录 → 独立预检 → 创建草稿 → 申请单预检
→ 提交 → 附件上传/API 流式下载 → 管理员批复 → 状态/审核/审计回读
→ 同时间同区域冲突 409 → 清理测试数据。

用法：python output/四人开发/e2e_smoke_test.py
前置：docker compose 后端在 127.0.0.1:8000，演示账号已 seed。
注意：审计日志与站内通知append-only，测试后保留；申请与附件文件会被清理。
"""
import datetime
import hashlib
import json
import subprocess
import sys
import urllib.error
import urllib.request
import uuid

BASE = "http://127.0.0.1:8000"
COMPOSE = "C:/Users/17501/drone-airspace-system/docker-compose.yml"
CHECK_IDS = []
RESULT = []


def call(method, path, data=None, token=None, raw=False, headers=None):
    url = BASE + path
    hdrs = dict(headers or {})
    body = None
    if data is not None:
        if raw:
            body, ctype = data
            hdrs["Content-Type"] = ctype
        else:
            body = json.dumps(data).encode("utf-8")
            hdrs["Content-Type"] = "application/json"
    if token:
        hdrs["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = resp.read()
            return resp.status, dict(resp.headers), payload
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


def jbody(payload):
    try:
        return json.loads(payload.decode("utf-8"))
    except Exception:
        return {}


def check(name, ok, detail=""):
    RESULT.append((name, bool(ok), detail))
    print(("  [OK]   " if ok else "  [FAIL] ") + name + (" :: " + str(detail) if detail else ""))


def login(username, password):
    status, _, body = call("POST", "/api/auth/token/",
                           {"username": username, "password": password})
    assert status == 200, (status, body[:200])
    return jbody(body)["access"]


def multipart(fields, filename, content):
    boundary = "----e2e" + uuid.uuid4().hex
    chunks = []
    for key, value in fields.items():
        chunks.append(
            ("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n"
             % (boundary, key, value)).encode("utf-8"))
    chunks.append(
        ("--%s\r\nContent-Disposition: form-data; name=\"file\"; filename=\"%s\"\r\n"
         "Content-Type: text/plain\r\n\r\n" % (boundary, filename)).encode("utf-8"))
    chunks.append(content)
    chunks.append(("\r\n--%s--\r\n" % boundary).encode("utf-8"))
    return b"".join(chunks), "multipart/form-data; boundary=" + boundary


def box(lon, lat, d):
    ring = [[lon - d, lat - d], [lon + d, lat - d], [lon + d, lat + d],
            [lon - d, lat + d], [lon - d, lat - d]]
    return {"type": "MultiPolygon", "coordinates": [[ring]]}


def cleanup():
    if not CHECK_IDS:
        return
    ids = ",".join(str(i) for i in CHECK_IDS)
    code = (
        "from applications.models import FlightApplication, Attachment\n"
        "ids = [%s]\n"
        "for att in Attachment.objects.filter(application_id__in=ids):\n"
        "    try: att.file.delete(save=False)\n"
        "    except Exception as e: print('FILE_CLEAN_ERR', e)\n"
        "print('DELETED', FlightApplication.objects.filter(id__in=ids).delete())\n"
    ) % ids
    done = subprocess.run(
        ["docker", "compose", "-f", COMPOSE, "exec", "-T", "backend",
         "python", "manage.py", "shell", "-c", code],
        capture_output=True, text=True, timeout=120)
    print("CLEANUP", done.returncode, done.stdout.strip()[-200:])


def main():
    start = (datetime.datetime.now(datetime.timezone.utc)
             + datetime.timedelta(days=12)).replace(microsecond=0)
    payload = {
        "title": "E2E-模拟数据-高空表演-%s" % uuid.uuid4().hex[:6],
        "organizer": "模拟演出单位",
        "purpose": "performance",
        "description": "端到端冒烟测试自动创建，结束时清理",
        "flight_area": box(120.1500, 30.2500, 0.001),
        "start_time": start.isoformat(),
        "end_time": (start + datetime.timedelta(hours=2)).isoformat(),
        "max_altitude_m": 100,
        "drone_total": 8,
        "drones": [{"model_name": "M300", "quantity": 8,
                    "operator_name": "演示操作员"}],
    }
    print("=== 端到端冒烟测试（真实 HTTP）===\n")

    # 1 登录与身份
    applicant = login("applicant01", "app123456")
    status, _, body = call("GET", "/api/auth/me/", token=applicant)
    me = jbody(body)
    check("申请人登录与身份", status == 200 and me.get("role") == "applicant", me.get("username"))

    # 2 独立预检（POST /api/precheck/，纯读）
    status, _, body = call("POST", "/api/precheck/", payload, token=applicant)
    pre = jbody(body)
    check("独立合规预检", status == 200 and "overallLevel" in pre,
          "http=%s level=%s findings=%s detail=%s" % (
              status, pre.get("overallLevel"), len(pre.get("findings", [])),
              str(pre.get("detail", ""))[:80]))

    # 3 创建草稿
    status, _, body = call("POST", "/api/applications/", payload, token=applicant)
    created = jbody(body)
    pk = created.get("id")
    if pk:
        CHECK_IDS.append(pk)
    check("创建申请草稿", status == 201 and bool(pk),
          "id=%s no=%s status=%s" % (pk, created.get("application_no"), created.get("status")))
    if not pk:
        print("创建失败，终止：", body[:500])
        cleanup()
        return 1

    # 4 申请单预检端点（E19，含空间冲突字段与兼容别名）
    status, _, body = call("GET", "/api/applications/%s/precheck/" % pk, token=applicant)
    detail_pre = jbody(body)
    e19_keys = [k for k in ("overallLevel", "hasBlock", "hasWarn", "findings",
                            "risk", "ruleVersion", "spatialConflict", "conflict",
                            "applicationNo", "level", "blocked") if k in detail_pre]
    check("申请单预检 E19 字段", status == 200 and len(e19_keys) >= 8, e19_keys)

    # 5 附件上传 + API 流式下载（B-R01；必须在草稿状态）
    content = ("e2e simulated material " + uuid.uuid4().hex).encode("utf-8")
    multipart_body, ctype = multipart({"category": "other"}, "e2e_material.txt", content)
    status, _, body = call("POST", "/api/applications/%s/attachments/" % pk,
                           (multipart_body, ctype), token=applicant, raw=True)
    att = jbody(body)
    aid = att.get("id")
    check("附件上传（草稿态）", status == 201 and bool(aid),
          "http=%s id=%s detail=%s" % (status, aid, str(att.get("detail", ""))[:60]))
    if aid:
        status, headers, body = call(
            "GET", "/api/applications/%s/attachments/%s/download/" % (pk, aid),
            token=applicant)
        digest = hashlib.sha256(content).hexdigest()
        check("附件 API 流式下载", status == 200 and body == content
              and headers.get("X-File-Sha256") == digest,
              "bytes=%s sha-ok=%s disposition=%s" % (
                  len(body), headers.get("X-File-Sha256") == digest,
                  headers.get("Content-Disposition", "")[:60]))

    # 6 提交申请
    status, _, body = call("POST", "/api/applications/%s/submit/" % pk, {}, token=applicant)
    submitted = jbody(body)
    check("提交申请", status in (200, 201) and submitted.get("status") == "submitted",
          "status=%s" % submitted.get("status"))

    # 7 管理员批复
    admin = login("admin01", "adm123456")
    status, _, body = call("GET", "/api/applications/review-queue/", token=admin)
    queue = jbody(body)
    in_queue = any(x.get("id") == pk for x in queue.get("results", []))
    check("管理员待审队列可见", status == 200 and in_queue,
          "count=%s" % queue.get("count"))
    status, _, body = call("POST", "/api/applications/%s/approve/" % pk,
                           {"opinion": "E2E 冒烟测试批复：材料齐全，准予表演"}, token=admin)
    approved = jbody(body)
    check("管理员批复通过", status == 200 and approved.get("status") == "approved",
          "filing_no=%s" % approved.get("filing_no"))

    # 8 状态 / 审核记录 / 审计日志回读
    status, _, body = call("GET", "/api/applications/%s/" % pk, token=applicant)
    read_back = jbody(body)
    check("状态与备案号回读", status == 200 and read_back.get("status") == "approved"
          and bool(read_back.get("filing_no")),
          "status=%s filing_no=%s" % (read_back.get("status"), read_back.get("filing_no")))
    reviews = read_back.get("reviews") or []
    check("审核记录归属管理员", any(r.get("action") == "approve" for r in reviews),
          "reviews=%s" % len(reviews))
    status, _, body = call("GET", "/api/operation-logs/?action=application.submit", token=admin)
    logs = jbody(body)
    hit = any((x.get("target_id") == pk or str(pk) in json.dumps(x, ensure_ascii=False))
              for x in logs.get("results", []))
    check("操作日志留痕", status == 200 and hit, "logs=%s" % logs.get("count"))

    # 9 同时间同空间冲突 409
    conflict_payload = dict(payload)
    conflict_payload["title"] = "E2E-冲突模拟-" + uuid.uuid4().hex[:6]
    status, _, body = call("POST", "/api/applications/", conflict_payload, token=applicant)
    second = jbody(body)
    spk = second.get("id")
    if spk:
        CHECK_IDS.append(spk)
    status_c, _, _ = call("POST", "/api/applications/%s/submit/" % spk, {}, token=applicant)
    check("同时间同区域冲突拦截", status_c == 409, "http=%s" % status_c)

    cleanup()
    passed = sum(1 for _, ok, _ in RESULT if ok)
    print("\n结果：%d 通过 / %d 失败（合计 %d）" % (passed, len(RESULT) - passed, len(RESULT)))
    return 0 if passed == len(RESULT) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print("冒烟测试中断：", repr(exc))
        cleanup()
        sys.exit(1)
