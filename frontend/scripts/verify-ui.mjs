/**
 * UI 层闭环验证（jsdom + 真实后端）。
 *
 * 在模拟浏览器 DOM 中加载 index.html 与工作台视图，强制执行无底图降级模式，
 * 模拟「点击画布绘制 -> 双击结束 -> 填写表单 -> 点击提交」，
 * 再查真实数据库确认落库、图层回读，最后清理自己创建的数据。
 *
 * 用法：npm run verify:ui （需后端已启动）
 */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { JSDOM } from 'jsdom';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '..');
const API_BASE = (process.env.API_BASE || 'http://localhost:8000/api').replace(/\/+$/, '');

const html = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf-8')
  // jsdom 不执行 module script，这里移除以免产生无效资源请求
  .replace(/<script type="module"[^>]*><\/script>/g, '');
const applicantHtml = fs.readFileSync(path.join(ROOT, 'applicant.html'), 'utf-8');
const applicantDom = new JSDOM(applicantHtml);

const dom = new JSDOM(html, { url: 'http://127.0.0.1:5173/', pretendToBeVisual: true });
const { window } = dom;
globalThis.window = window;
globalThis.document = window.document;
globalThis.localStorage = window.localStorage;
globalThis.MouseEvent = window.MouseEvent;
globalThis.Event = window.Event;
window.confirm = () => true;
globalThis.confirm = () => true;

// 动态 import，确保 DOM 全局就绪后再加载视图模块
const { createHttpClient, makeLocalStorageStore } = await import('../src/api/http.js');
const { createAuthService } = await import('../src/api/auth.js');
const { createAreaService } = await import('../src/api/areas.js');
const { mountWorkbench } = await import('../src/views/workbench.js');
const { mountLogin } = await import('../src/views/login.js');
const { closeRing } = await import('../src/geo/geometry.js');

const $ = id => window.document.getElementById(id);
const sleep = ms => new Promise(r => setTimeout(r, ms));

let pass = 0, fail = 0;
const failures = [];
function check(name, fn) {
  try { fn(); pass += 1; console.log(`  [OK]   ${name}`); }
  catch (err) {
    fail += 1; failures.push(`${name}: ${err.message}`);
    console.log(`  [FAIL] ${name}: ${err.message}`);
  }
}
async function waitFor(predicate, timeout = 10000) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    if (predicate()) return true;
    await sleep(60);
  }
  return false;
}
const click = (node, x = 0, y = 0, type = 'click') =>
  node.dispatchEvent(new window.MouseEvent(type, {
    bubbles: true, cancelable: true, clientX: x, clientY: y,
  }));
function setVal(id, value) {
  const node = $(id);
  node.value = value;
  node.dispatchEvent(new window.Event('input', { bubbles: true }));
  node.dispatchEvent(new window.Event('change', { bubbles: true }));
}

const storage = makeLocalStorageStore();
const client = createHttpClient({ baseUrl: API_BASE, storage });
const auth = createAuthService(client, storage);
const areas = createAreaService(client, API_BASE);

const stamp = Date.now().toString().slice(-9);
const zoneCode = `ZONE-UI-${stamp}`;
const zoneName = `UI 闭环验证 ${stamp}`;
let createdId = null;
let initialCount = 0;

const workbench = mountWorkbench({
  auth,
  areaService: areas,
  config: {
    mapCenter: [120.15, 30.25], mapSpan: 0.24,
    amapKey: '', amapSecurityCode: '',
  },
  mapMode: 'grid',       // 强制降级，验证无 Key 也能完成闭环
  onLogout: () => workbench.leave(),
});
const login = mountLogin({ auth, onSuccess: async () => {} });

try {
  console.log(`UI 闭环验证目标：${API_BASE}（强制无底图降级模式）\n`);

  await auth.login(
    process.env.REVIEWER_USER || 'reviewer01',
    process.env.REVIEWER_PASS || 'rev123456',
  );
  const me = await auth.me();
  const initial = await areas.listAll();
  initialCount = initial.length;

  await workbench.enter(me);

  check('未配置 Key 时自动降级为无底图坐标画板', () => {
    assert.match($('mapModeBadge').textContent, /无底图坐标画板/);
  });
  check('坐标画板 SVG 已挂载且含经纬度网格', () => {
    const svg = window.document.querySelector('.grid-canvas');
    assert.ok(svg);
    assert.ok(svg.querySelectorAll('.grid-line, .grid-axis').length > 5);
    const applicantDoc = applicantDom.window.document;
    assert.ok(applicantDoc.getElementById('apMap'), '申请者新建页缺少 #apMap');
    for (const id of ['apBtnDraw', 'apBtnFinishDraw', 'apBtnClearRing',
      'apBtnFitRing', 'apBtnApplyZone', 'apBtnPasteRing']) {
      assert.ok(applicantDoc.getElementById(id), `申请者画板工具栏缺少 #${id}`);
    }
  });
  check('登录后自动回读并渲染服务端图层', () => {
    assert.equal($('serverCount').textContent, `(${initialCount})`);
    const shapes = window.document.querySelectorAll('.area-shape');
    assert.equal(shapes.length, initialCount);
  });
  check('顶栏显示当前用户与角色', () => {
    assert.match($('userBadge').textContent, /预审|系统管理员|reviewer|admin|王五/);
  });
  check('内部预审员可写（提交按钮启用受选中态控制）', () => {
    assert.equal($('btnSubmitOne').disabled, true);   // 尚未选中区域
    assert.equal($('btnSubmitAll').disabled, true);   // 尚无草稿
  });

  // jsdom 不实现布局，给 SVG 一个确定的像素矩形供坐标反算
  const svg = window.document.querySelector('.grid-canvas');
  svg.getBoundingClientRect = () => ({
    left: 0, top: 0, width: 800, height: 600,
    right: 800, bottom: 600, x: 0, y: 0,
  });

  click($('btnDraw'));
  check('点击「绘制新区域」进入绘制态', () => {
    assert.match($('btnDraw').textContent, /结束绘制/);
  });

  [[300, 200], [420, 200], [420, 320], [300, 320]].forEach(([x, y]) => click(svg, x, y));
  check('画布单击逐点记录顶点', () => {
    assert.equal(svg.querySelectorAll('.draft-dot').length, 4);
  });

  click(svg, 0, 0, 'dblclick');
  check('双击结束后生成 1 个本地草稿', () => {
    assert.equal($('draftCount').textContent, '(1)');
    assert.equal($('draftList').querySelectorAll('.zone-item').length, 1);
  });
  check('提交前按钮已启用且回显 WGS84 坐标', () => {
    assert.equal($('btnSubmitOne').disabled, false);
    assert.match($('coordPreview').textContent, /WGS84 前 3 点/);
  });

  setVal('fName', zoneName);
  setVal('fCode', zoneCode);
  setVal('fMaxAlt', '100');
  setVal('fDesc', '由 verify-ui.mjs 创建');
  check('表单输入实时同步到草稿', () => {
    assert.ok($('draftList').textContent.includes(zoneName));
    assert.equal($('fCode').value, zoneCode);
  });

  click($('btnSubmitOne'));
  const settled = await waitFor(() =>
    /成功|失败/.test($('statusBar').textContent) && !$('btnSubmitOne').disabled);
  check('提交动作在 UI 上完成并给出结果', () => assert.equal(settled, true));
  check('状态栏回报落库成功与服务端 id', () => {
    assert.match($('statusBar').textContent, /成功/);
    assert.doesNotMatch($('statusBar').textContent, /失败/);
  });

  const after = await areas.listAll();
  const saved = after.find(a => a.attrs.code === zoneCode);
  check('真实数据库中出现该区域', () => assert.ok(saved));
  // listAll 返回的是前端归一化对象，主键字段是 serverId，不是后端原始的 id
  createdId = saved?.serverId ?? null;
  check('落库几何为 WGS84 且环已闭合', () => {
    assert.equal(saved.ring.length, 4);
    assert.ok(saved.ring.every(p => p[0] > 119 && p[0] < 121 && p[1] > 29 && p[1] < 31));
    assert.equal(closeRing(saved.ring).length, 5);
  });
  check('提交后草稿清空、服务端图层 +1', () => {
    assert.equal($('draftCount').textContent, '(0)');
    assert.equal($('serverCount').textContent, `(${initialCount + 1})`);
  });
  check('回读图层在新数据上重新渲染', () => {
    assert.equal(window.document.querySelectorAll('.area-shape').length, initialCount + 1);
  });

  // 退出登录后视图回到登录页
  click($('btnLogout'));
  check('退出登录回到登录视图', () => {
    assert.equal($('loginView').hidden, false);
    assert.equal($('workbenchView').hidden, true);
  });
  check('登出后本地令牌被清除', () => assert.equal(localStorage.getItem('airspace.auth'), null));
} catch (err) {
  fail += 1;
  failures.push(`未捕获异常：${err.stack || err.message}`);
  console.log(`\n[ERROR] ${err.message}`);
} finally {
  // 用独立会话清理，避免污染开发库
  if (createdId) {
    try {
      const clean = makeLocalStorageStore();
      const cleanClient = createHttpClient({ baseUrl: API_BASE, storage: clean });
      await createAuthService(cleanClient, clean).login(
        process.env.REVIEWER_USER || 'reviewer01',
        process.env.REVIEWER_PASS || 'rev123456',
      );
      await createAreaService(cleanClient, API_BASE)
        .remove({ kind: 'zone', serverId: createdId });
      console.log(`\n已清理本次创建的区域 id=${createdId}`);
    } catch (err) {
      console.log(`\n[WARN] 清理失败：${err.message}`);
    }
  }
  dom.window.close();
}

console.log(`\n结果：${pass} 通过 / ${fail} 失败`);
if (failures.length) failures.forEach(f => console.log(`  - ${f}`));
process.exitCode = fail ? 1 : 0;
