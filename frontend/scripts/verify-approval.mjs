/**
 * 系统管理员预审通过的端到端验收（真实后端 + 真实浏览器）。
 *
 * 1. 以申请者身份通过 API 创建并提交一份测试申请；
 * 2. 浏览器登录 admin01，进入预审中心，选中该申请并点击「预审通过」；
 * 3. 回读服务端确认状态为 approved 且预审记录归属系统管理员。
 *
 * 会在开发库留下 1 份预审通过的演示申请（与 verify_reference 行为一致）。
 * 用法：npm run verify:approval
 */
import { spawn } from 'node:child_process';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '..');
const API = (process.env.API_BASE || 'http://127.0.0.1:8000/api').replace(/\/+$/, '');
const DEV_PORT = Number(process.env.APPROVAL_DEV_PORT || 5202);
const DEV_URL = `http://127.0.0.1:${DEV_PORT}/`;
const CDP_PORT = Number(process.env.APPROVAL_CDP_PORT || 9344);
const EDGE = process.env.EDGE_PATH
  || 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const sleep = ms => new Promise(r => setTimeout(r, ms));

let pass = 0;
const failures = [];
function check(name, fn) {
  try { fn(); pass += 1; console.log(`  [OK]   ${name}`); }
  catch (err) { failures.push(`${name}: ${err.message}`); console.log(`  [FAIL] ${name}: ${err.message}`); }
}

async function api(pathname, { token, method = 'GET', body } = {}) {
  const res = await fetch(`${API}${pathname}`, {
    method,
    headers: {
      Accept: 'application/json', 'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  return { status: res.status, data };
}

const applicantLogin = await api('/auth/token/', {
  method: 'POST',
  body: { username: process.env.APPLICANT_USER || 'applicant01',
    password: process.env.APPLICANT_PASS || 'app123456' },
});
assert.equal(applicantLogin.status, 200, '申请者登录失败');
const applicantToken = applicantLogin.data.access;

const start = new Date(Date.now() + 3 * 24 * 3600 * 1000);
const end = new Date(start.getTime() + 2 * 3600 * 1000);
const title = `系统管理员预审验收 ${new Date().toISOString().slice(11, 19)}`;
const ring = [
  [120.146, 30.246], [120.154, 30.246], [120.154, 30.254], [120.146, 30.254],
  [120.146, 30.246],
];
const created = await api('/applications/', {
  token: applicantToken, method: 'POST',
  body: {
    title, purpose: 'performance', description: '系统管理员预审通过端到端验收',
    flight_area: { type: 'MultiPolygon', coordinates: [[ring]] },
    start_time: start.toISOString(), end_time: end.toISOString(),
    max_altitude_m: 100, drone_total: 8, expected_audience: 100, is_night: false,
    drones: [{ model_name: 'M300', quantity: 8, operator_name: '演示操作员' }],
  },
});
assert.equal(created.status, 201, JSON.stringify(created.data));
const appId = created.data.id;
const submitted = await api(`/applications/${appId}/submit/`, {
  token: applicantToken, method: 'POST', body: {},
});
assert.equal(submitted.status, 200, JSON.stringify(submitted.data));
check('申请者已创建并提交待预审申请', () => {
  assert.equal(submitted.data.status, 'submitted');
});

const vite = spawn(process.execPath, [path.join(ROOT, 'node_modules/vite/bin/vite.js'),
  '--host', '127.0.0.1', '--port', String(DEV_PORT), '--strictPort'],
{ cwd: ROOT, stdio: 'ignore' });
const profile = path.join(os.tmpdir(), `wb-approval-cdp-${Date.now()}`);
const edge = spawn(EDGE, [
  '--headless=new', '--disable-gpu', '--no-sandbox',
  `--remote-debugging-port=${CDP_PORT}`, `--user-data-dir=${profile}`,
  '--no-first-run', '--no-default-browser-check', 'about:blank',
], { stdio: 'ignore' });
function shutdown() {
  try { edge.kill(); } catch {}
  try { vite.kill(); } catch {}
  try { fs.rmSync(profile, { recursive: true, force: true }); } catch {}
}
process.on('exit', shutdown);

try {
  for (let i = 0; i < 120; i++) {
    try { if ((await fetch(DEV_URL)).ok) break; } catch {}
    await sleep(150);
  }
  for (let i = 0; i < 120; i++) {
    try { if ((await fetch(`http://127.0.0.1:${CDP_PORT}/json/version`)).ok) break; } catch {}
    await sleep(150);
  }
  const targets = await (await fetch(`http://127.0.0.1:${CDP_PORT}/json/list`)).json();
  const ws = new WebSocket(targets.find(t => t.type === 'page').webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  let seq = 0;
  const pending = new Map();
  const pageErrors = [];
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    if (m.id && pending.has(m.id)) {
      const p = pending.get(m.id); pending.delete(m.id); p(m.result); return;
    }
    if (m.method === 'Runtime.exceptionThrown') {
      pageErrors.push(m.params.exceptionDetails?.exception?.description || m.params.exceptionDetails?.text);
    }
  };
  const cmd = (method, params = {}) => new Promise(resolve => {
    const id = ++seq; pending.set(id, resolve); ws.send(JSON.stringify({ id, method, params }));
  });
  const ev = async expression => {
    const r = await cmd('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || '页面脚本异常');
    return r.result?.value;
  };
  const until = async (expression, label, timeout = 20000) => {
    const t0 = Date.now();
    while (Date.now() - t0 < timeout) {
      if (await ev(expression)) return true;
      await sleep(150);
    }
    throw new Error(`等待超时：${label}`);
  };
  const click = sel => ev(`(() => { const e = document.querySelector(${JSON.stringify(sel)});
    if (!e) return false; e.click(); return true; })()`);

  await cmd('Page.enable'); await cmd('Runtime.enable');
  await cmd('Emulation.setDeviceMetricsOverride',
    { width: 1600, height: 900, deviceScaleFactor: 1, mobile: false });
  await cmd('Page.navigate', { url: DEV_URL });
  await until('document.readyState === "complete" && window.__APP_BOOTED__ === true', '工作台启动');

  assert.ok(await click('.demo-chip[data-user="admin01"]'), '系统管理员演示账号可点击');
  assert.ok(await click('#btnLogin'), '登录按钮可点击');
  await until('!document.getElementById("workbenchView").hidden', '系统管理员登录成功', 20000);
  const me = await api('/auth/me/', {
    token: (await ev('JSON.parse(localStorage.getItem("airspace.auth")).access')),
  });
  check('浏览器会话中的系统管理员被后端识别为内部人员', () => {
    assert.equal(me.data.is_reviewer, true);
    assert.equal(me.data.is_admin, true);
  });

  assert.ok(await click('#navFlow'), '预审中心导航可点击');
  await until('document.getElementById("navFlow").classList.contains("active") '
    + '&& !document.getElementById("flowPanel").hidden', '预审中心面板显示');
  const queueSelector = `#queueList .queue-item[data-id="${appId}"]`;
  await until(`!!document.querySelector(${JSON.stringify(queueSelector)})`, '待预审队列出现测试申请', 20000);
  check('系统管理员预审中心可见待预审申请', () => true);

  assert.ok(await click(queueSelector), '可打开测试申请');
  await until('document.getElementById("appStatusPill").textContent === "待预审" '
    + '&& !document.getElementById("btnApprove").disabled', '预审决定区可用');
  await ev(`(() => { const o = document.getElementById('reviewOpinion');
    o.value = '系统管理员验收：材料齐全，同意按计划实施。'; return true; })()`);
  assert.ok(await click('#btnApprove'), '预审通过按钮可点击');
  await until('document.getElementById("appStatusPill").textContent === "预审通过"',
    '状态更新为预审通过', 20000);
  check('点击「预审通过」后界面状态变为预审通过', () => true);

  const adminLogin = await api('/auth/token/', {
    method: 'POST',
    body: { username: process.env.ADMIN_USER || 'admin01',
      password: process.env.ADMIN_PASS || 'adm123456' },
  });
  const detail = await api(`/applications/${appId}/`,
    { token: adminLogin.data.access });
  check('服务端确认状态为 approved 且预审记录归属系统管理员', () => {
    assert.equal(detail.status, 200);
    assert.equal(detail.data.status, 'approved');
    const review = (detail.data.reviews || []).find(r => r.action === 'approve');
    assert.ok(review, '缺少预审预审记录');
    assert.equal(review.reviewer_name || '', '赵六');
    assert.match(review.opinion || '', /系统管理员验收/);
  });
  check('预审过程无未捕获 JS 异常', () => {
    assert.deepEqual(pageErrors, []);
  });
  ws.close();
} catch (err) {
  failures.push(`执行异常：${err.message}`);
  console.error('验证异常：', err.message);
  process.exitCode = 1;
} finally {
  shutdown();
}

console.log(`\n结果：${pass} 项通过，${failures.length} 项失败（测试申请 #${appId}）`);
if (failures.length) {
  failures.forEach(f => console.log('  -', f));
  process.exitCode = 1;
}
