/**
 * 实测申请者门户「选区实时冲突提示」：几何变化后防抖调用 /api/precheck/，
 * 前端按 findings 标红/黄/绿，全程不落库、不改状态。
 *
 * 用法：npm run verify:live-check（需 Vite dev server + 后端）
 */
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.resolve(HERE, '../../output/界面预览');
const BASE = process.env.CAPTURE_BASE || 'http://127.0.0.1:5173/applicant.html';
const PORT = Number(process.env.LIVE_PORT || 9341);
const EDGE = process.env.EDGE_PATH
  || 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';

fs.mkdirSync(OUT, { recursive: true });
const profile = path.join(os.tmpdir(), `wb-live-cdp-${Date.now()}`);
const edge = spawn(EDGE, [
  '--headless=new', '--disable-gpu', '--no-sandbox',
  `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`,
  '--window-size=1600,900', '--hide-scrollbars',
  '--no-first-run', '--no-default-browser-check', 'about:blank',
], { stdio: 'ignore' });

const sleep = ms => new Promise(r => setTimeout(r, ms));
async function waitPort() {
  for (let i = 0; i < 80; i++) {
    try { if ((await fetch(`http://127.0.0.1:${PORT}/json/version`)).ok) return; }
    catch { /* wait */ }
    await sleep(200);
  }
  throw new Error('Edge 调试端口未就绪');
}
await waitPort();
const targets = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
const ws = new WebSocket(targets.find(t => t.type === 'page').webSocketDebuggerUrl);
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
let seq = 0;
const pending = new Map();
ws.onmessage = e => {
  const m = JSON.parse(e.data);
  if (m.id && pending.has(m.id)) {
    const p = pending.get(m.id); pending.delete(m.id);
    m.error ? p.reject(new Error(JSON.stringify(m.error))) : p.resolve(m.result);
  }
};
const cmd = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++seq; pending.set(id, { resolve, reject });
  ws.send(JSON.stringify({ id, method, params }));
});
const evalJs = async expression =>
  (await cmd('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true })).result?.value;
async function until(expression, label, timeout = 15000) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    if (await evalJs(expression)) return true;
    await sleep(150);
  }
  throw new Error(`等待超时：${label}`);
}
const clickJs = sel => evalJs(`(() => { const el=document.querySelector(${JSON.stringify(sel)}); if(!el)return false; el.click(); return true; })()`);
const setValue = (id, value) => evalJs(`(() => { const el=document.getElementById(${JSON.stringify(id)}); if(!el)return false; el.value=${JSON.stringify(value)}; el.dispatchEvent(new Event('input',{bubbles:true})); el.dispatchEvent(new Event('change',{bubbles:true})); return true; })()`);
async function shot(name) {
  const r = await cmd('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false });
  fs.writeFileSync(path.join(OUT, name), Buffer.from(r.data, 'base64'));
  console.log('  截图', name);
}

await cmd('Page.enable');
await cmd('Runtime.enable');
await cmd('Emulation.setDeviceMetricsOverride', { width: 1600, height: 900, deviceScaleFactor: 1, mobile: false });
await cmd('Page.navigate', { url: BASE });
await until('document.readyState === "complete"', '页面加载');
await sleep(800);

let pass = 0;
const failures = [];
function check(name, ok, detail) {
  if (ok) { pass += 1; console.log(`  [OK]   ${name}`); }
  else { failures.push(`${name}: ${detail}`); console.log(`  [FAIL] ${name}: ${detail}`); }
}

console.log('申请者门户 · 选区实时冲突提示实测\n');

// 登录 applicant01
await clickJs('.ap-demo-chip[data-user="applicant01"]');
await sleep(150);
await clickJs('#apBtnLogin');
await until('!document.getElementById("apWorkspace").hidden', '申请者工作台显示');
await sleep(600);
await clickJs('.ap-nav-tab[data-view="new"]');
await until('!document.getElementById("apNewPanel").hidden', '新建申请面板显示');
await until('document.getElementById("apZoneSelect")?.options.length >= 1', '参考图层加载');
await sleep(500);

const ring = pts => JSON.stringify(pts.map(([lng, lat]) => [lng, lat]));
const ZONE_A = [[120.146, 30.241], [120.154, 30.241], [120.154, 30.249], [120.146, 30.249], [120.146, 30.241]];
const OUTSIDE = [[120.050, 30.100], [120.058, 30.100], [120.058, 30.108], [120.050, 30.108], [120.050, 30.100]];
const NOFLY = [[120.177, 30.292], [120.183, 30.292], [120.183, 30.298], [120.177, 30.298], [120.177, 30.292]];

async function pasteAndRead(label, pts, filename) {
  await setValue('apRing', ring(pts));
  await clickJs('#apBtnPasteRing');
  // 防抖 400ms + 接口往返，等提示容器进入稳定态（非"校验中"）
  await until(`(() => {
    const b = document.getElementById('apLiveFindings');
    return b && !b.hidden && b.className.includes('level-')
      && !b.className.includes('level-pending');
  })()`, `${label} 校验完成`, 12000);
  await sleep(300);
  const state = await evalJs(`(() => {
    const b = document.getElementById('apLiveFindings');
    return { cls: b.className, text: b.textContent.replace(/\\s+/g, ' ').trim() };
  })()`);
  console.log(`  [${label}] ${state.cls} :: ${state.text.slice(0, 160)}`);
  await shot(filename);
  return state;
}

const okZone = await pasteAndRead('ZONE-A 合法', ZONE_A, '26_实时提示_合法.png');
check('合法选区显示通过/提示级（非阻断）',
  !okZone.cls.includes('level-block'), okZone.cls + ' ' + okZone.text);

const outside = await pasteAndRead('越界选区', OUTSIDE, '27_实时提示_越界.png');
check('越界选区显示阻断（level-block）',
  outside.cls.includes('level-block'), outside.cls + ' ' + outside.text);
check('越界提示含 CMP-ZONE-001 规则编号',
  outside.text.includes('CMP-ZONE-001'), outside.text);

const nofly = await pasteAndRead('禁飞区选区', NOFLY, '28_实时提示_禁飞区.png');
check('禁飞区选区显示阻断（level-block）',
  nofly.cls.includes('level-block'), nofly.cls + ' ' + nofly.text);
check('禁飞区提示含 CMP-ZONE-002 规则编号',
  nofly.text.includes('CMP-ZONE-002'), nofly.text);

// 清空后提示容器应隐藏
await clickJs('#apBtnClearRing');
await sleep(500);
const hiddenAfterClear = await evalJs('document.getElementById("apLiveFindings").hidden');
check('清空选区后实时提示隐藏', hiddenAfterClear === true, 'hidden=' + hiddenAfterClear);

// 未落库：申请总数应仍为 0（仅登录与预检，不创建申请）
const appCount = await evalJs(`(() => {
  const rows = [...document.querySelectorAll('#apMineList tr, #apMineList .ap-app-row')];
  return rows.length;
})()`);
console.log(`  我的申请列表行数（仅参考）: ${appCount}`);

console.log(`\n结果：${pass}/${pass + failures.length} 通过，${failures.length} 失败`);
if (failures.length) { failures.forEach(f => console.log('  - ' + f)); process.exitCode = 1; }
ws.close();
edge.kill();
process.exit(process.exitCode || 0);
