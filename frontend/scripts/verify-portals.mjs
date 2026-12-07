/**
 * 双门户结构与角色路由验收（jsdom + 真实后端只读探测）。
 *
 * 验证三件事：
 * 1. index.html 只保留内部工作台结构（预审控件 + 内部演示账号）；
 * 2. applicant.html 是独立前端（独立视觉 / 导航 / 账号，且无预审控件）；
 * 3. 角色守卫与后端系统管理员权限一致：admin01 属于内部人员且能读取待预审队列。
 *
 * 不创建 / 修改任何业务数据。用法：npm run verify:portals
 */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { JSDOM } from 'jsdom';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '..');
const read = name => fs.readFileSync(path.join(ROOT, name), 'utf-8');

let pass = 0;
const failures = [];
function check(name, fn) {
  try { fn(); pass += 1; console.log(`  [OK]   ${name}`); }
  catch (err) { failures.push(`${name}: ${err.message}`); console.log(`  [FAIL] ${name}: ${err.message}`); }
}

const internalHtml = read('index.html');
const applicantHtml = read('applicant.html');
const internal = new JSDOM(internalHtml).window.document;
const applicant = new JSDOM(applicantHtml).window.document;

console.log('内部工作台 / 申请者服务门户结构检查\n');

check('内部工作台保留完整预审控件与四个视图', () => {
  for (const id of ['btnApprove', 'btnApproveConditional', 'btnReturn',
    'btnReject', 'reviewCard', 'queueCard', 'flowPanel']) {
    assert.ok(internal.getElementById(id), `内部工作台缺少 #${id}`);
  }
  const views = [...internal.querySelectorAll('.nav-tab')].map(b => b.dataset.view);
  assert.deepEqual(views, ['console', 'areas', 'flow', 'command']);
  assert.match(internal.querySelector('#navFlow').textContent, /预审中心/);
});

check('内部工作台只暴露内部预审员 / 系统管理员演示账号', () => {
  const users = [...internal.querySelectorAll('.demo-chip')].map(c => c.dataset.user).sort();
  assert.deepEqual(users, ['admin01', 'reviewer01']);
  assert.ok(internal.querySelector('.portal-switch[href="./applicant.html"]'));
});

check('申请者门户是独立页面，导航不含内部视图', () => {
  assert.match(applicant.title, /申请者服务门户/);
  const views = [...applicant.querySelectorAll('.ap-nav-tab')].map(b => b.dataset.view);
  assert.deepEqual(views, ['mine', 'new', 'precheck']);
  for (const id of ['consolePanel', 'areaPanel', 'flowPanel', 'commandPanel']) {
    assert.equal(applicant.getElementById(id), null, `申请者门户不应出现 #${id}`);
  }
  assert.ok(applicant.getElementById('apMap'), '申请者新建页应有飞行区域画板 #apMap');
  for (const id of ['apBtnDraw', 'apBtnFinishDraw', 'apBtnClearRing',
    'apBtnFitRing', 'apBtnApplyZone', 'apBtnPasteRing']) {
    assert.ok(applicant.getElementById(id), `画板工具栏缺少 #${id}`);
  }
  const ring = applicant.getElementById('apRing');
  assert.ok(ring?.closest('details'), '手动坐标 textarea 应收进折叠区');
  assert.equal(ring.closest('details').open, false, '折叠区默认收起');
});

check('申请者门户没有任何预审 / 规则配置 / 指挥中心控件', () => {
  for (const id of ['btnApprove', 'btnReject', 'reviewCard', 'queueCard',
    'cConfig', 'cCommandGrid', 'map']) {
    assert.equal(applicant.getElementById(id), null, `申请者门户不应出现 #${id}`);
  }
  const users = [...applicant.querySelectorAll('.ap-demo-chip')].map(c => c.dataset.user).sort();
  assert.deepEqual(users, ['applicant01', 'org01']);
});

check('两个页面使用不同的入口脚本与独立样式', () => {
  assert.match(internalHtml, /src="\/src\/main\.js"/);
  assert.match(applicantHtml, /src="\/src\/applicant-main\.js"/);
  assert.ok(fs.existsSync(path.join(ROOT, 'src/applicant.css')));
  assert.ok(fs.existsSync(path.join(ROOT, 'src/applicant-main.js')));
  assert.ok(!internalHtml.includes('applicant-main.js'));
});

check('Vite 构建包含双入口', () => {
  const config = read('vite.config.js');
  assert.match(config, /index\.html/);
  assert.match(config, /applicant\.html/);
});

const { PORTAL, portalOf, guardPortal, isInternalUser } = await import('../src/roles.js');
check('角色路由：申请者 / 内部预审员 / 系统管理员分流正确', () => {
  const applicantMe = { role: 'applicant', is_reviewer: false, is_admin: false };
  const reviewerMe = { role: 'reviewer', is_reviewer: true, is_admin: false };
  const adminMe = { role: 'admin', is_reviewer: true, is_admin: true };
  const superMe = { role: 'applicant', is_reviewer: true, is_admin: true, is_staff: true };
  assert.equal(portalOf(applicantMe), PORTAL.APPLICANT);
  assert.equal(portalOf(reviewerMe), PORTAL.INTERNAL);
  assert.equal(portalOf(adminMe), PORTAL.INTERNAL);
  assert.equal(portalOf(superMe), PORTAL.INTERNAL);
  assert.equal(guardPortal(applicantMe, PORTAL.INTERNAL), './applicant.html');
  assert.equal(guardPortal(adminMe, PORTAL.APPLICANT), './index.html');
  assert.equal(guardPortal(reviewerMe, PORTAL.INTERNAL), null);
  assert.equal(isInternalUser(null), false);
});

/* ---------- 后端只读探测：系统管理员确实具备预审入口权限 ---------- */
const API = (process.env.API_BASE || 'http://127.0.0.1:8000/api').replace(/\/+$/, '');
async function api(pathname, options = {}) {
  const res = await fetch(`${API}${pathname}`, {
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
      ...(options.token ? { Authorization: `Bearer ${options.token}` } : {}),
    },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  return { status: res.status, data };
}

let backendUp = true;
try { await fetch(API.replace(/\/api$/, '/')); }
catch { backendUp = false; }

if (!backendUp) {
  console.log('  [SKIP] 后端 8000 未启动，跳过系统管理员权限探测');
} else {
  const adminUser = process.env.ADMIN_USER || 'admin01';
  const adminPass = process.env.ADMIN_PASS || 'adm123456';
  const login = await api('/auth/token/', {
    method: 'POST', body: JSON.stringify({ username: adminUser, password: adminPass }),
  });
  check('系统管理员账号可登录并获取 JWT', () => {
    assert.equal(login.status, 200, JSON.stringify(login.data));
    assert.ok(login.data.access);
  });
  if (login.data.access) {
    const token = login.data.access;
    const me = await api('/auth/me/', { token });
    check('后端将系统管理员判定为内部人员（is_reviewer / is_admin 均为 true）', () => {
      assert.equal(me.status, 200);
      assert.equal(me.data.is_reviewer, true);
      assert.equal(me.data.is_admin, true);
      assert.equal(portalOf(me.data), PORTAL.INTERNAL);
    });
    const queue = await api('/applications/review-queue/', { token });
    check('系统管理员可读取待预审队列（预审入口未被 403 拦截）', () => {
      assert.equal(queue.status, 200, JSON.stringify(queue.data));
      assert.ok(Array.isArray(queue.data.results));
    });
  }
}

console.log(`\n结果：${pass} 项通过，${failures.length} 项失败`);
if (failures.length) {
  failures.forEach(f => console.log('  -', f));
  process.exitCode = 1;
}
