/**
 * 运行概览 / 独立合规预审 / 指挥中心 真实浏览器回归（Edge headless + CDP）。
 *
 * 与 verify:flow（内存后端）互补：这里连真实 Vite dev server + 真实 Django / PostGIS，
 * 检查新增视图在浏览器里是否真的渲染出数据、预审报告是否出 CMP 判定、
 * 指挥中心网格是否为自绘经纬度网格，以及有没有未捕获的 JS 异常 / 横向溢出。
 *
 * 只读：登录用页面上的演示账号 chip，预审走 /api/precheck/（纯读、不落库），
 * 不创建任何申请单或区域。
 *
 * 用法：npm run verify:console（需后端 8000 已启动）
 */
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '..');
const DEV_PORT = Number(process.env.CONSOLE_DEV_PORT || 5197);
const DEV_URL = `http://127.0.0.1:${DEV_PORT}/`;
const CDP_PORT = Number(process.env.CONSOLE_CDP_PORT || 9340);
const EDGE = process.env.EDGE_PATH
  || 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';

const sleep = ms => new Promise(r => setTimeout(r, ms));
let pass = 0;
const failures = [];
function check(name, fn) {
  try { fn(); pass += 1; console.log(`  [OK]   ${name}`); }
  catch (err) { failures.push(`${name}: ${err.message}`); console.log(`  [FAIL] ${name}: ${err.message}`); }
}

const viteBin = path.join(ROOT, 'node_modules', 'vite', 'bin', 'vite.js');
assert.ok(fs.existsSync(viteBin), '未找到 vite，请先执行 npm install');

let backendUp = false;
try {
  const r = await fetch('http://127.0.0.1:8000/api/');
  backendUp = r.status === 401 || r.status === 200 || r.status === 403;
} catch { /* 后端未启动 */ }
assert.ok(backendUp, '后端 8000 未启动，verify:console 需要真实后端');

const vite = spawn(process.execPath,
  [viteBin, '--host', '127.0.0.1', '--port', String(DEV_PORT), '--strictPort'],
  { cwd: ROOT, stdio: 'ignore' });
const profile = path.join(os.tmpdir(), `wb-console-cdp-${Date.now()}`);
const edge = spawn(EDGE, [
  '--headless=new', '--disable-gpu', '--no-sandbox',
  `--remote-debugging-port=${CDP_PORT}`, `--user-data-dir=${profile}`,
  '--window-size=1600,900', '--hide-scrollbars',
  '--no-first-run', '--no-default-browser-check', 'about:blank',
], { stdio: 'ignore' });

function shutdown() {
  try { edge.kill(); } catch { /* 已退出 */ }
  try { vite.kill(); } catch { /* 已退出 */ }
  try { fs.rmSync(profile, { recursive: true, force: true }); } catch { /* 临时目录 */ }
}
process.on('exit', shutdown);

async function waitHttp(url, label, timeout = 20000) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    try { if ((await fetch(url)).ok) return; } catch { /* 尚未就绪 */ }
    await sleep(200);
  }
  throw new Error(`${label} 未就绪：${url}`);
}

let ws;
const jsErrors = [];
try {
  await waitHttp(DEV_URL, '临时 Vite 服务');
  await waitHttp(`http://127.0.0.1:${CDP_PORT}/json/version`, 'Edge 调试端口');
  const targets = await (await fetch(`http://127.0.0.1:${CDP_PORT}/json/list`)).json();
  const target = targets.find(t => t.type === 'page');
  assert.ok(target, '未找到可用的浏览器页面');
  ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });

  let seq = 0;
  const pending = new Map();
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    if (m.id && pending.has(m.id)) {
      const p = pending.get(m.id);
      pending.delete(m.id);
      m.error ? p.reject(new Error(JSON.stringify(m.error))) : p.resolve(m.result);
      return;
    }
    if (m.method === 'Runtime.exceptionThrown') {
      jsErrors.push(m.params.exceptionDetails?.exception?.description
        || m.params.exceptionDetails?.text || 'unknown exception');
    }
    if (m.method === 'Runtime.consoleAPICalled'
      && m.params.type === 'error') {
      jsErrors.push(m.params.args.map(a => a.value || a.description || '').join(' '));
    }
  };
  const cmd = (method, params = {}) => new Promise((resolve, reject) => {
    const id = ++seq;
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
  const evalJs = async expression => {
    const r = await cmd('Runtime.evaluate',
      { expression, returnByValue: true, awaitPromise: true });
    if (r.exceptionDetails) {
      throw new Error(r.exceptionDetails.exception?.description || '页面脚本异常');
    }
    return r.result?.value;
  };
  const until = async (expression, label, timeout = 15000) => {
    const start = Date.now();
    while (Date.now() - start < timeout) {
      if (await evalJs(expression)) return true;
      await sleep(150);
    }
    throw new Error(`等待超时：${label}`);
  };
  const clickJs = sel => evalJs(`(() => {
    const el = document.querySelector(${JSON.stringify(sel)});
    if (!el) return false; el.click(); return true;
  })()`);
  const SHOTS = process.env.CONSOLE_SHOTS !== '0';
  const SHOT_DIR = path.resolve(ROOT, '../output/界面预览');
  const shot = async name => {
    if (!SHOTS) return;
    // 操作后的 toast 会浮在画面底部，截图前先收起，避免挡住内容
    await evalJs('(() => { const t = document.getElementById("toast");'
      + ' if (t) t.style.display = "none"; return true; })()');
    await sleep(120);
    fs.mkdirSync(SHOT_DIR, { recursive: true });
    const r = await cmd('Page.captureScreenshot',
      { format: 'png', captureBeyondViewport: false });
    const p = path.join(SHOT_DIR, name);
    fs.writeFileSync(p, Buffer.from(r.data, 'base64'));
    console.log('  已保存', name, fs.statSync(p).size, 'bytes');
  };

  await cmd('Page.enable');
  await cmd('Runtime.enable');
  await cmd('Emulation.setDeviceMetricsOverride',
    { width: 1600, height: 900, deviceScaleFactor: 1, mobile: false });
  await cmd('Page.navigate', { url: DEV_URL });
  await until('document.readyState === "complete" && window.__APP_BOOTED__ === true',
    '应用入口启动');
  await sleep(500);

  /* ---------- 登录（演示账号 chip，脚本内不含凭据） ---------- */
  assert.ok(await clickJs('.demo-chip[data-user="reviewer01"]'), '内部演示账号 chip 可点击');
  await sleep(120);
  assert.ok(await clickJs('#btnLogin'), '登录按钮可点击');
  await until('!document.getElementById("workbenchView").hidden '
    + '&& document.querySelectorAll("#cKpiGrid .kpi-card").length === 8',
  '登录后运行概览 KPI 渲染完成', 20000);
  await sleep(600);

  const overview = await evalJs(`(() => ({
    active: document.querySelector('.nav-tab.active')?.dataset.view,
    kpis: [...document.querySelectorAll('#cKpiGrid .kpi-card')].map(c => ({
      label: c.querySelector('.kpi-label')?.textContent,
      value: c.querySelector('.kpi-value')?.textContent,
    })),
    rules: document.getElementById('cRuleCatalog').textContent,
    materials: document.getElementById('cMaterials').textContent,
    configKeys: [...document.querySelectorAll('#cConfig input[data-key]')]
      .map(i => i.dataset.key),
    configReadonly: [...document.querySelectorAll('#cConfig input[data-key]')]
      .every(i => i.disabled),
    visiblePanels: ['consolePanel', 'areaPanel', 'flowPanel', 'commandPanel']
      .filter(id => !document.getElementById(id).hidden),
    status: document.getElementById('statusBar').textContent,
    internalChips: [...document.querySelectorAll('.demo-chip')].map(c => c.dataset.user),
    pendingBadge: !document.getElementById('pendingReviewBadge').hidden,
    pendingBadgeText: document.getElementById('pendingReviewBadge').textContent.trim(),
    reviewBannerCount: document.querySelector('#cReviewBanner .review-banner-count')
      ?.textContent.trim(),
    reviewerPanelHidden: document.getElementById('cReviewerPanel').hidden,
    reviewerRows: document.querySelectorAll('#cReviewerList .reg-review-row').length,
  }))()`);
  // 页面内带 token 读真实预审队列条数，用于校验徽章文本（防 undefined 回归）。
  const realQueueCount = await evalJs(`(async () => {
    const token = JSON.parse(localStorage.getItem('airspace.auth') || '{}').access;
    const r = await fetch('/api/applications/review-queue/', {
      headers: { Authorization: 'Bearer ' + token },
    });
    const data = await r.json();
    return Array.isArray(data) ? data.length : (data?.count ?? 0);
  })()`);
  console.log('  概览:', JSON.stringify({
    active: overview.active, kpis: overview.kpis, status: overview.status,
    pendingBadgeText: overview.pendingBadgeText, realQueueCount,
  }));
  await shot('15_运行概览_合规预审.png');

  check('登录后默认进入运行概览，8 张 KPI 卡渲染真实统计', () => {
    assert.equal(overview.active, 'console');
    assert.equal(overview.kpis.length, 8);
    assert.ok(overview.kpis.some(k => k.label === '申请总量'
      && Number.parseInt(k.value, 10) > 0), '申请总量应来自真实后端且大于 0');
  });
  check('规则目录展示 CMP-* 规则，材料库展示 M01~M09', () => {
    assert.match(overview.rules, /CMP-ZONE-001/);
    assert.match(overview.rules, /CMP-ALT-001/);
    assert.match(overview.materials, /M01/);
    assert.match(overview.materials, /M09/);
  });
  check('规则配置按 DEFAULT_CONFIG 渲染，内部人员可操作', () => {
    for (const key of ['maxFormationCount', 'legalCutoffHour', 'timeSlotMinutes']) {
      assert.ok(overview.configKeys.includes(key), `缺少配置项 ${key}`);
    }
    assert.equal(overview.configReadonly, false);
  });
  check('内部工作台只保留预审 / 系统管理员演示账号，并显示预审待办入口', () => {
    assert.deepEqual(overview.internalChips.sort(), ['admin01', 'reviewer01']);
    assert.equal(overview.pendingBadge, true);
  });
  check('待预审徽章显示真实数字，非 undefined / NaN', () => {
    assert.match(overview.pendingBadgeText, /^待预审 \d+$/,
      `徽章文本异常：${overview.pendingBadgeText}`);
    assert.equal(Number.parseInt(overview.pendingBadgeText.replace(/\D/g, ''), 10),
      Number(realQueueCount), '徽章数字应等于真实预审队列条数');
  });
  check('预审横幅计数与徽章一致，且无 undefined', () => {
    assert.match(overview.reviewBannerCount ?? '', /^\d+$/,
      `横幅计数异常：${overview.reviewBannerCount}`);
    assert.equal(overview.reviewBannerCount, String(realQueueCount));
  });
  check('四个视图互斥：运行概览显示时其他面板全部隐藏', () => {
    assert.deepEqual(overview.visiblePanels, ['consolePanel']);
  });
  check('内部预审员登录后管理卡片隐藏（角色守卫）', () => {
    assert.equal(overview.reviewerPanelHidden, true);
    assert.equal(overview.reviewerRows, 0);
  });

  /* ---------- 独立合规预审（纯读） ---------- */
  assert.ok(await clickJs('#cBtnPrecheck'), '合规预审按钮可点击');
  await until('!!document.querySelector("#cPrecheckResult .report-summary")',
    '预审报告渲染', 20000);
  const report = await evalJs(`(() => ({
    score: document.querySelector('#cPrecheckResult .score-ring b')?.textContent,
    heading: document.querySelector('#cPrecheckResult .report-summary h3')?.textContent,
    findings: document.querySelectorAll('#cPrecheckResult .finding-item').length,
    rules: document.getElementById('cPrecheckResult').textContent,
    heightBoxes: document.querySelectorAll('#cPrecheckResult .height-box').length,
    checklist: document.querySelectorAll('#cPrecheckResult .checklist span').length,
    status: document.getElementById('statusBar').textContent,
  }))()`);
  console.log('  预审报告:', JSON.stringify(report).slice(0, 260));
  await evalJs('document.getElementById("cPrecheckResult").scrollIntoView({block:"start"}); true');
  await sleep(250);
  await shot('16_合规预审报告.png');
  check('预审报告输出评分环、AGL 高度对照与综合结论', () => {
    assert.match(report.score ?? '', /^\d+$/);
    assert.ok(report.heightBoxes >= 4);
    assert.match(report.heading ?? '', /合规预审|阻断项/);
    assert.match(report.status, /合规预审完成/);
  });
  check('预审报告包含 CMP 判定、M01~M09 清单与申报路径', () => {
    assert.ok(report.findings > 0);
    assert.match(report.rules, /CMP-/);
    assert.match(report.rules, /M01/);
    assert.match(report.rules, /申报路径/);
    assert.ok(report.checklist >= 5);
  });

  /* ---------- 指挥中心 ---------- */
  assert.ok(await clickJs('#navCommand'), '指挥中心导航可点击');
  await until('document.getElementById("navCommand").classList.contains("active") '
    + '&& document.querySelectorAll("#cCommandKpis > div").length === 4',
  '指挥中心 KPI 渲染', 20000);
  await sleep(400);
  await evalJs('window.scrollTo(0, 0); true');
  await sleep(250);
  await shot('17_指挥中心大屏.png');
  const command = await evalJs(`(() => ({
    gridRects: document.querySelectorAll('#cCommandGrid rect').length,
    gridLabel: document.getElementById('cCommandGrid').getAttribute('aria-label'),
    kpis: document.querySelectorAll('#cCommandKpis > div').length,
    compliance: document.getElementById('commandPanel').textContent,
    visiblePanels: ['consolePanel', 'areaPanel', 'flowPanel', 'commandPanel']
      .filter(id => !document.getElementById(id).hidden),
    overflow: document.documentElement.scrollWidth - window.innerWidth,
    updated: document.getElementById('cCommandUpdated')?.textContent,
  }))()`);
  console.log('  指挥中心:', JSON.stringify(command).slice(0, 260));
  check('指挥中心自绘经纬度网格且 4 项 KPI 渲染', () => {
    assert.ok(command.gridRects >= 1);
    assert.equal(command.kpis, 4);
    assert.ok(command.updated && command.updated.length > 0);
  });
  check('指挥中心明确标注无底图 / 非地图产品', () => {
    assert.match(command.gridLabel ?? '', /不含底图/);
    assert.match(command.compliance, /不是地图产品/);
  });
  check('切换到指挥中心后旧面板全部隐藏', () => {
    assert.deepEqual(command.visiblePanels, ['commandPanel']);
  });
  check('1600px 视口下无横向溢出', () => {
    assert.ok(command.overflow <= 1, `横向溢出 ${command.overflow}px`);
  });
  /* ---------- 区域登记视图从隐藏态切回的回归 ---------- */
  assert.ok(await clickJs('#navAreas'), '区域登记导航可点击');
  await until('!document.getElementById("areaPanel").hidden', '区域登记面板显示');
  await sleep(900);
  const areas = await evalJs(`(() => {
    const map = document.getElementById('map');
    const amap = document.querySelector('.amap-container');
    const svg = document.querySelector('#map svg');
    const box = n => n ? {
      w: Math.round(n.getBoundingClientRect().width),
      h: Math.round(n.getBoundingClientRect().height),
    } : null;
    return {
      visiblePanels: ['consolePanel', 'areaPanel', 'flowPanel', 'commandPanel']
        .filter(id => !document.getElementById(id).hidden),
      map: box(map), amap: box(amap), svg: box(svg),
    };
  })()`);
  console.log('  区域登记:', JSON.stringify(areas));
  check('切回区域登记时只有该面板可见，地图容器尺寸正常', () => {
    assert.deepEqual(areas.visiblePanels, ['areaPanel']);
    assert.ok(areas.map && areas.map.w > 300 && areas.map.h > 200,
      `地图容器尺寸异常：${JSON.stringify(areas.map)}`);
    if (areas.amap) {
      assert.ok(areas.amap.w > 300 && areas.amap.h > 200,
        `高德容器在隐藏后未恢复尺寸：${JSON.stringify(areas.amap)}`);
    } else if (areas.svg) {
      assert.ok(areas.svg.w > 300 && areas.svg.h > 200,
        `无底图画板尺寸异常：${JSON.stringify(areas.svg)}`);
    }
  });
  await shot('18_区域登记_切换回归.png');

  /* ---------- 系统管理员：内部预审员管理卡片可见 ---------- */
  assert.ok(await clickJs('#btnLogout'), '退出内部工作台按钮可点击');
  await until('!document.getElementById("loginView").hidden', '内部工作台已退出到登录页');
  assert.ok(await clickJs('.demo-chip[data-user="admin01"]'), '系统管理员演示账号可点击');
  assert.ok(await clickJs('#btnLogin'), '系统管理员登录按钮可点击');
  await until('!document.getElementById("workbenchView").hidden '
    + '&& document.querySelectorAll("#cKpiGrid .kpi-card").length === 8',
  '系统管理员运行概览加载完成', 20000);
  await sleep(500);
  const adminCard = await evalJs(`(() => ({
    hidden: document.getElementById('cReviewerPanel').hidden,
    rows: document.querySelectorAll('#cReviewerList .reg-review-row').length,
    createButton: !!document.getElementById('cBtnCreateReviewer'),
  }))()`);
  check('系统管理员可见内部预审员管理卡片与创建入口', () => {
    assert.equal(adminCard.hidden, false);
    assert.equal(adminCard.createButton, true);
    assert.ok(adminCard.rows >= 0);
  });
  await shot('22_内部预审员管理卡片.png');
  assert.ok(await clickJs('#btnLogout'), '系统管理员退出按钮可点击');
  await until('!document.getElementById("loginView").hidden', '内部工作台已退出到登录页');

  /* ---------- 申请者服务门户：独立前端 + 角色守卫 ---------- */
  await cmd('Page.navigate', { url: `${DEV_URL}applicant.html` });
  await until('window.__APPLICANT_BOOTED__ === true '
    + '&& !document.getElementById("apLoginView").hidden', '申请者门户入口启动');
  const portalLogin = await evalJs(`(() => ({
    chips: [...document.querySelectorAll('.ap-demo-chip')].map(c => c.dataset.user),
    reviewControls: document.querySelectorAll('#btnApprove, #btnReject, #reviewCard').length,
    title: document.title,
  }))()`);
  check('申请者门户是独立页面：无预审控件、独立演示账号', () => {
    assert.deepEqual(portalLogin.chips.sort(), ['applicant01', 'org01']);
    assert.equal(portalLogin.reviewControls, 0);
    assert.match(portalLogin.title, /申请者服务门户/);
  });
  await shot('19_申请者门户_登录.png');

  assert.ok(await clickJs('.ap-demo-chip[data-user="applicant01"]'), '申请者演示账号可点击');
  assert.ok(await clickJs('#apBtnLogin'), '申请者门户登录按钮可点击');
  await until('!document.getElementById("apWorkspace").hidden '
    + '&& document.querySelectorAll("#apKpis .ap-kpi").length === 4',
  '申请者门户我的申请加载完成', 20000);
  const portal = await evalJs(`(() => ({
    nav: [...document.querySelectorAll('.ap-nav-tab')].map(b => b.textContent.trim()),
    visible: ['apMinePanel', 'apNewPanel', 'apPrecheckPanel']
      .filter(id => !document.getElementById(id).hidden),
    kpis: [...document.querySelectorAll('#apKpis .ap-kpi')].map(k => k.querySelector('span').textContent),
    cards: document.querySelectorAll('#apAppList .ap-app-card').length,
    reviewControls: document.querySelectorAll('[id="btnApprove"], [id="btnReject"], [id="reviewCard"]').length,
    cancelModal: !!document.getElementById('apCancelModal'),
    cancelWarning: document.querySelector('#apCancelModal p')?.textContent || '',
    droneRows: document.querySelectorAll('#apDrones .ap-drone-item').length,
    overflow: document.documentElement.scrollWidth - window.innerWidth,
  }))()`);
  console.log('  申请者门户:', JSON.stringify(portal));
  check('申请者门户只显示申请相关视图与 KPI', () => {
    assert.deepEqual(portal.nav, ['我的申请', '新建申请', '合规预检']);
    assert.deepEqual(portal.visible, ['apMinePanel']);
    assert.deepEqual(portal.kpis, ['全部申请', '待预审', '预审通过', '需我处理']);
    assert.ok(portal.cards > 0, '申请者应能看到自己的申请');
  });
  check('申请者门户不出现预审 / 退回 / 队列等内部控件', () => {
    assert.equal(portal.reviewControls, 0);
    assert.ok(portal.overflow <= 1, `横向溢出 ${portal.overflow}px`);
  });
  check('取消弹窗与多机型动态行在门户中可用', () => {
    assert.equal(portal.cancelModal, true);
    assert.match(portal.cancelWarning, /不可恢复/);
    assert.equal(portal.droneRows, 1);
  });
  await evalJs('window.scrollTo(0, 0); true');
  await sleep(250);
  await shot('20_申请者门户_我的申请.png');

  assert.ok(await clickJs('.ap-nav-tab[data-view="new"]'), '新建申请导航可点击');
  await until('!document.getElementById("apNewPanel").hidden', '新建申请面板显示');
  const formState = await evalJs(`(() => ({
    ring: document.getElementById('apRing').value.length,
    title: !!document.getElementById('apTitle'),
    precheck: !!document.getElementById('apBtnPrecheckForm'),
    submit: !!document.getElementById('apBtnSubmitApp'),
  }))()`);
  check('新建申请表单可独立使用（区域 / 预检 / 提交入口齐备）', () => {
    assert.ok(formState.ring > 0);
    assert.equal(formState.title, true);
    assert.equal(formState.precheck, true);
    assert.equal(formState.submit, true);
  });
  await evalJs('window.scrollTo(0, 0); true');
  await sleep(200);
  await shot('21_申请者门户_新建申请.png');

  // 角色守卫：申请者 token 访问内部工作台应被自动送回服务门户
  await cmd('Page.navigate', { url: DEV_URL });
  await until('location.pathname.endsWith("/applicant.html") '
    + '&& !document.getElementById("apWorkspace").hidden',
  '申请者访问内部工作台后自动跳转服务门户', 20000);
  const guardedPath = await evalJs('location.pathname');
  check('角色守卫：申请者无法进入内部工作台', () => {
    assert.ok(guardedPath.endsWith('/applicant.html'), `实际停留在 ${guardedPath}`);
  });

  check('全流程无未捕获 JS 异常 / console error', () => {
    assert.deepEqual(jsErrors, []);
  });

  console.log(`\n结果：${pass} 项通过，${failures.length} 项失败`);
  if (failures.length) {
    failures.forEach(f => console.log('  -', f));
    process.exitCode = 1;
  }
} catch (err) {
  console.error('验证异常：', err.message);
  if (jsErrors.length) console.error('页面异常：', jsErrors.join('\n'));
  process.exitCode = 1;
} finally {
  try { ws?.close(); } catch { /* 已关闭 */ }
  shutdown();
}
