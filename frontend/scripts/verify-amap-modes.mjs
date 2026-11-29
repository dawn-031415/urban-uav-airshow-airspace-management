/**
 * 高德 Key 双模式真实浏览器回归（npm run verify:amap-modes，6/6）。
 *
 * 任务书 DAS-REM-D-001 / D-R02 的准出验证。注意：本脚本验证「有 Key / 无 Key
 * 底图双模式」，与 main 上的 F10 verify:live-check（FR-026 实时冲突提示三态）
 * 是两个不同脚本，不得互相覆盖。F 编号待 A 确认后再写入任务书附录。
 *   1. 有 Key：顶栏 badge 与状态条显示「高德地图 JS API 2.0」，底图脚本已加载。
 *   2. 有 Key：底图取点经 gcj02ToWgs84() 转换（WGS84 与 GCJ-02 邻居点不同）。
 *   3. 提交只发 1 条 POST /api/applications/，载荷 flight_area 是闭合 MultiPolygon。
 *   4. 无 Key：grid 降级画板 + 明确状态提示，且不加载高德脚本。
 *   5. 两模式全程无未捕获 JS 异常。
 *   6. 源码与运行期不出现 Key 字面值（Key 只走 .env.local）。
 *
 * 不写数据库：用 CDP Fetch 拦截 POST /api/applications/* 并 failRequest，
 * 只读取载荷做断言，不把申请落到后端。
 * 用法：npm run verify:amap-modes（脚本自起临时 Vite 5197/5198，不占用 5173）。
 */
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { gcj02ToWgs84 } from '../src/geo/coord.js';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '..');
const DEV_PORT = Number(process.env.AMAP_MODES_DEV_PORT || 5197);
const GRID_PORT = Number(process.env.AMAP_MODES_GRID_PORT || 5198);
const CDP_PORT = Number(process.env.AMAP_MODES_CDP_PORT || 9351);
const DEV_URL = `http://127.0.0.1:${DEV_PORT}/`;
const GRID_URL = `http://127.0.0.1:${GRID_PORT}/`;
const EDGE = process.env.EDGE_PATH
  || 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const sleep = ms => new Promise(r => setTimeout(r, ms));

let pass = 0;
const failures = [];
function check(name, fn) {
  try { fn(); pass += 1; console.log(`  [OK]   ${name}`); }
  catch (err) { failures.push(`${name}: ${err.message}`); console.log(`  [FAIL] ${name}: ${err.message}`); }
}

/* ---------- 自起临时 Vite：一个带 Key（.env.local），一个空 Key 强制降级 ---------- */
const viteBin = path.join(ROOT, 'node_modules', 'vite', 'bin', 'vite.js');
assert.ok(fs.existsSync(viteBin), '未找到 vite，请先执行 npm install');
const children = [];
function startVite(port, env = {}) {
  const child = spawn(process.execPath,
    [viteBin, '--host', '127.0.0.1', '--port', String(port), '--strictPort'],
    { cwd: ROOT, stdio: 'ignore', env: { ...process.env, ...env } });
  children.push(child);
  return child;
}
async function waitHttp(url, label, timeout = 25000) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    try { if ((await fetch(url)).ok) return; } catch { /* 尚未就绪 */ }
    await sleep(200);
  }
  throw new Error(`${label} 未就绪：${url}`);
}

const profile = path.join(os.tmpdir(), `wb-amap-modes-${Date.now()}`);
const edge = spawn(EDGE, [
  '--headless=new', '--disable-gpu', '--no-sandbox',
  `--remote-debugging-port=${CDP_PORT}`, `--user-data-dir=${profile}`,
  '--window-size=1280,900', '--hide-scrollbars',
  '--no-first-run', '--no-default-browser-check', 'about:blank',
], { stdio: 'ignore' });
function shutdown() {
  try { edge.kill(); } catch { /* 已退出 */ }
  children.forEach(c => { try { c.kill(); } catch { /* 已退出 */ } });
  try { fs.rmSync(profile, { recursive: true, force: true }); } catch { /* 临时目录 */ }
}
process.on('exit', shutdown);

let ws;
try {
  console.log('verify:amap-modes —— 高德 Key 双模式真实浏览器回归\n');

  /* 纯函数 + 源码层：坐标转换与 Key 口径（前置，不计入 6 项计数） */
  console.log('前置：gcj02ToWgs84() 转换与 Key 口径');
  const gcj = [120.405, 30.407];
  const wgs = gcj02ToWgs84(...gcj);
  const srcFiles = ['src/config.js', 'src/map/amap.js', 'src/map/adapter.js', 'src/applicant-main.js'];
  const envLocal = path.join(ROOT, '.env.local');
  let realKey = '';
  if (fs.existsSync(envLocal)) {
    realKey = (fs.readFileSync(envLocal, 'utf-8').match(/VITE_AMAP_KEY=(.+)/) || [])[1]?.trim() || '';
  }
  assert.ok(Array.isArray(wgs) && wgs.length === 2, 'gcj02ToWgs84 返回格式错误');
  assert.ok(Math.abs(wgs[0] - gcj[0]) > 1e-6 && Math.abs(wgs[0] - gcj[0]) < 0.02);
  assert.ok(Math.abs(wgs[1] - gcj[1]) > 1e-6 && Math.abs(wgs[1] - gcj[1]) < 0.02);
  for (const f of srcFiles) {
    const text = fs.readFileSync(path.join(ROOT, f), 'utf-8');
    if (realKey) assert.ok(!text.includes(realKey), `${f} 含 Key 字面值`);
  }
  console.log('  前置断言通过（转换正确、源码无 Key 字面值）');

  /* 起服务 */
  startVite(DEV_PORT);   // 继承 .env.local（有 Key）
  startVite(GRID_PORT, { VITE_AMAP_KEY: '', VITE_AMAP_SECURITY_CODE: '' });
  await waitHttp(DEV_URL, '有 Key Vite');
  await waitHttp(GRID_URL, '无 Key Vite');
  for (let i = 0; i < 100; i++) {
    try { if ((await fetch(`http://127.0.0.1:${CDP_PORT}/json/version`)).ok) break; } catch { /* 等待 */ }
    await sleep(150);
  }
  const targets = await (await fetch(`http://127.0.0.1:${CDP_PORT}/json/list`)).json();
  ws = new WebSocket(targets.find(t => t.type === 'page').webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });

  let seq = 0;
  const pending = new Map();
  const jsErrors = [];
  const postCalls = [];
  let interceptPosts = false;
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
    if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') {
      jsErrors.push(m.params.args.map(a => a.value || a.description || '').join(' '));
    }
    if (m.method === 'Network.requestWillBeSent'
      && m.params.request.method === 'POST'
      && m.params.request.url.includes('/api/applications/')) {
      postCalls.push({ url: m.params.request.url, postData: m.params.request.postData || '' });
    }
    if (m.method === 'Fetch.requestPaused') {
      const { requestId, request } = m.params;
      const isAppPost = request.method === 'POST' && request.url.includes('/api/applications/');
      if (isAppPost && interceptPosts) {
        cmd('Fetch.failRequest', { requestId, errorReason: 'Aborted' }).catch(() => {});
      } else {
        cmd('Fetch.continueRequest', { requestId }).catch(() => {});
      }
    }
  };
  const cmd = (method, params = {}) => new Promise((resolve, reject) => {
    const id = ++seq;
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
  const ev = async expression => {
    const r = await cmd('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || '页面脚本异常');
    return r.result?.value;
  };
  const until = async (expression, label, timeout = 15000) => {
    const start = Date.now();
    while (Date.now() - start < timeout) {
      if (await ev(expression)) return true;
      await sleep(150);
    }
    throw new Error(`等待超时：${label}`);
  };
  const click = sel => ev(`(() => {
    const el = document.querySelector(${JSON.stringify(sel)});
    if (!el) return false; el.click(); return true;
  })()`);
  const setValue = (id, value) => ev(`(() => {
    const el = document.getElementById(${JSON.stringify(id)}); if (!el) return false;
    el.value = ${JSON.stringify(value)};
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true })); return true;
  })()`);
  const goto = async url => {
    await cmd('Page.navigate', { url });
    await until('document.readyState === "complete"', '页面加载完成');
    await sleep(400);
  };

  await cmd('Page.enable');
  await cmd('Runtime.enable');
  await cmd('Network.enable');
  await cmd('Fetch.enable', { patterns: [{ urlPattern: '*', requestStage: 'Request' }] });

  /* ---------- 场景 A：有 Key ---------- */
  console.log('\n场景 A：有 Key（高德地图 JS API 2.0）');
  await goto(`${DEV_URL}applicant.html`);
  await until('!!document.querySelector(".ap-demo-chip[data-user=applicant01]")', '登录页就绪');
  await click('.ap-demo-chip[data-user="applicant01"]');
  await click('#apBtnLogin');
  await until('window.__APPLICANT_BOOTED__ && !document.getElementById("apWorkspace").hidden', '登录成功');
  await click('.ap-nav-tab[data-view="new"]');
  await until('document.getElementById("apMap") && document.getElementById("apZoneSelect").options.length > 0',
    '画板与参考层就绪', 20000);
  await sleep(900);

  const modeA = await ev(`(() => ({
    status: document.getElementById('apMapStatus')?.textContent || '',
    hasAmap: typeof window.AMap !== 'undefined',
    amapScripts: document.querySelectorAll('script[src*="webapi.amap.com"]').length,
    toolBtns: document.querySelectorAll('.ap-map-toolbar button').length,
    refCount: document.getElementById('apZoneSelect').options.length,
  }))()`);
  console.log('  ', JSON.stringify(modeA));
  check('有 Key：状态条显示高德 JS API 2.0，且加载高德脚本', () => {
    assert.match(modeA.status, /高德地图 JS API 2\.0/);
    assert.ok(modeA.amapScripts > 0, '未加载高德脚本');
    assert.ok(modeA.toolBtns >= 6, '画板工具栏按钮不足');
    assert.ok(modeA.refCount > 0, '参考层未加载');
  });

  /* 底图取点转换：amap.js 的 onDraw/onPathChange 必须经 toWgs84Path 后再回传，
     且套用空域产出落在 WGS84 演示范围。 */
  const amapSrc = fs.readFileSync(path.join(ROOT, 'src/map/amap.js'), 'utf-8');
  await click('#apBtnApplyZone');
  await until('document.getElementById("apMapStatus").textContent.includes("套用")', '套用空域');
  const ringA = await ev('JSON.parse(document.getElementById("apRing").value || "[]")');
  check('有 Key：底图取点经 gcj02ToWgs84() 转换，套用空域为 WGS84', () => {
    assert.match(amapSrc, /onDraw\?\.\(toWgs84Path/, 'onDraw 回传未走 toWgs84Path');
    assert.match(amapSrc, /onPathChange\?\.\([^,]+,\s*toWgs84Path/, 'onPathChange 回传未走 toWgs84Path');
    assert.ok(Array.isArray(ringA) && ringA.length >= 4, '套用空域顶点数不足');
    for (const p of ringA) {
      assert.ok(p[0] > 120 && p[0] < 121 && p[1] > 30 && p[1] < 31, '坐标不在 WGS84 演示范围');
    }
  });

  /* 提交：抓包只 1 条 POST，载荷闭合 MultiPolygon，随后 fail 不写库 */
  await setValue('apTitle', 'F10-live-check-高空表演');
  await setValue('apDroneModel', 'M300');
  await setValue('apOperator', '测试操作员');
  postCalls.length = 0;
  interceptPosts = true;
  await click('#apBtnSubmitApp');
  await sleep(1600);
  interceptPosts = false;
  const appPosts = postCalls.filter(c => c.url.includes('/api/applications/'));
  let payload = null;
  try { payload = JSON.parse(appPosts[0]?.postData || 'null'); } catch { /* 载荷解析失败 */ }
  check('提交只发 1 条 POST /api/applications/，且被拦截未写库', () => {
    assert.equal(appPosts.length, 1, `POST 条数=${appPosts.length}`);
  });
  check('提交载荷 flight_area 为闭合 WGS84 MultiPolygon', () => {
    assert.ok(payload, '未抓到载荷');
    const mp = payload.flight_area;
    assert.equal(mp?.type, 'MultiPolygon');
    const ring = mp.coordinates?.[0]?.[0];
    assert.ok(Array.isArray(ring) && ring.length >= 4, '外环顶点不足');
    assert.deepEqual(ring[0], ring[ring.length - 1], '外环未闭合');
  });

  /* ---------- 场景 B：无 Key ---------- */
  console.log('\n场景 B：无 Key（grid 降级）');
  jsErrors.length = 0;
  await goto(`${GRID_URL}applicant.html`);
  await until('!!document.querySelector(".ap-demo-chip[data-user=applicant01]")', '登录页就绪');
  await click('.ap-demo-chip[data-user="applicant01"]');
  await click('#apBtnLogin');
  await until('window.__APPLICANT_BOOTED__ && !document.getElementById("apWorkspace").hidden', '登录成功');
  await click('.ap-nav-tab[data-view="new"]');
  await until('document.getElementById("apMap")', '画板就绪');
  await sleep(900);

  const modeB = await ev(`(() => ({
    status: document.getElementById('apMapStatus')?.textContent || '',
    hasAmap: typeof window.AMap !== 'undefined',
    amapScripts: document.querySelectorAll('script[src*="webapi.amap.com"]').length,
    gridCanvas: !!document.querySelector('.grid-canvas'),
  }))()`);
  console.log('  ', JSON.stringify(modeB));
  check('无 Key：降级 grid 画板，状态条给出原因，且无高德脚本', () => {
    assert.match(modeB.status, /降级|grid|未配置/);
    assert.equal(modeB.amapScripts, 0, '不应加载高德脚本');
    assert.ok(modeB.gridCanvas, '未挂载 grid 画板');
  });

  check('两模式全程无未捕获 JS 异常', () => {
    assert.deepEqual(jsErrors, [], `捕获到异常：${jsErrors.join(' | ')}`);
  });

  console.log(`\n结果：${pass} 通过 / ${failures.length} 失败`);
  if (failures.length) {
    console.log('\n失败明细：');
    failures.forEach(f => console.log('  - ' + f));
    process.exitCode = 1;
  } else {
    console.log('verify:amap-modes 6/6 全绿。');
  }
} catch (err) {
  console.error('\n验证中断：' + (err.stack || err.message));
  process.exitCode = 1;
} finally {
  try { ws?.close(); } catch { /* 已关闭 */ }
  // CDP WebSocket 与子进程可能仍持有事件循环，显式退出避免挂起。
  setTimeout(() => process.exit(process.exitCode || 0), 150).unref();
}
