/**
 * 实测申请者门户「合规预审结果可见 + 表单不丢」：
 *   结果原位展开/高亮、状态栏不被地图提示覆盖、切视图保留、
 *   刷新从 sessionStorage 恢复、显式清空、必填项为空仍可宽松预审。
 *
 * 用法：npm run verify:precheck-form（需 Vite dev server + 后端）
 * 说明：本脚本属于补充回归，不计入 14 条固定门禁。
 */
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const PORT = Number(process.env.PRECHECK_PORT || 9357);
const EDGE = process.env.EDGE_PATH
  || 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const profile = path.join(os.tmpdir(), `wb-precheck-form-${Date.now()}`);
const SHOT_DIR = process.env.PRECHECK_SHOT_DIR
  ? path.resolve(process.env.PRECHECK_SHOT_DIR) : null;
if (SHOT_DIR) fs.mkdirSync(SHOT_DIR, { recursive: true });
const edge = spawn(EDGE, [
  '--headless=new', '--disable-gpu', '--no-sandbox',
  `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`,
  '--window-size=1600,900', '--no-first-run', '--no-default-browser-check', 'about:blank',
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
const ev = async expression => {
  const r = await cmd('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
  return r.result?.value;
};
async function until(expression, timeout = 20000) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    if (await ev(expression)) return true;
    await sleep(200);
  }
  return false;
}
async function shot(name) {
  if (!SHOT_DIR) return;
  const r = await cmd('Page.captureScreenshot', { format: 'png', fromSurface: true });
  fs.writeFileSync(path.join(SHOT_DIR, name), Buffer.from(r.data, 'base64'));
  console.log(`SHOT ${name}`);
}
const snapshot = `JSON.stringify({
  title: document.getElementById('apTitle').value,
  ringLen: document.getElementById('apRing').value.length,
  resultHidden: document.getElementById('apFormResult').hidden,
  hasReport: !!document.querySelector('#apFormResult .ap-report'),
  flash: document.getElementById('apFormResult').classList.contains('ap-result-flash'),
  status: document.getElementById('apStatusBar').textContent.slice(0,80),
  cache: !!sessionStorage.getItem('das.applicant.form.v1'),
})`;
let pass = 0, fail = 0;
function check(label, ok, detail) {
  console.log(`${ok ? 'PASS' : 'FAIL'} ${label}${detail ? ' :: ' + detail : ''}`);
  ok ? pass++ : fail++;
}
try {
  await cmd('Page.navigate', { url: 'http://127.0.0.1:5173/applicant.html' });
  if (!await until('!!window.__APPLICANT_BOOTED__')) throw new Error('申请者门户未启动');
  await ev(`(() => {
    document.getElementById('apLoginUsername').value='applicant01';
    document.getElementById('apLoginPassword').value='app123456';
    document.getElementById('apBtnLogin').click(); return true;
  })()`);
  if (!await until("document.getElementById('apWorkspace') && !document.getElementById('apWorkspace').hidden")) {
    throw new Error('登录失败');
  }
  await ev("document.querySelector('[data-view=\"new\"]').click()");
  await sleep(400);

  await ev(`(() => {
    const set=(id,v)=>{const el=document.getElementById(id); el.value=v; el.dispatchEvent(new Event('input',{bubbles:true}));};
    set('apTitle','预审修复验证');
    set('apStart','2026-12-05T20:00'); set('apEnd','2026-12-05T20:30');
    set('apAltitude','120'); set('apDroneTotal','20'); set('apAudience','500');
    set('apRing', JSON.stringify([[120.15,30.25],[120.156,30.25],[120.156,30.254],[120.15,30.254],[120.15,30.25]]));
    document.getElementById('apRing').dispatchEvent(new Event('change',{bubbles:true}));
    set('apDroneModel','M300'); set('apOperator','张三');
    return true;
  })()`);
  await sleep(400);
  const before = JSON.parse(await ev(snapshot));
  check('填写后标题与选区已写入', before.title === '预审修复验证' && before.ringLen > 50);

  await ev("document.getElementById('apBtnPrecheckForm').click()");
  await sleep(2500);
  const after = JSON.parse(await ev(snapshot));
  check('预审结果原位展开并高亮', !after.resultHidden && after.hasReport && after.flash);
  check('预审后表单未被清空', after.title === before.title && after.ringLen === before.ringLen);
  check('状态栏保留预审结论', after.status.includes('合规预审完成'), after.status);
  await shot('29_FR030_预审结果原位展开.png');

  await ev("document.querySelector('[data-view=\"mine\"]').click()");
  await sleep(200);
  await ev("document.querySelector('[data-view=\"new\"]').click()");
  await sleep(300);
  const back = JSON.parse(await ev(snapshot));
  check('切换视图后表单保留', back.title === before.title && back.ringLen === before.ringLen);

  await cmd('Page.reload', { ignoreCache: false });
  await until('!!window.__APPLICANT_BOOTED__');
  await until("document.getElementById('apWorkspace') && !document.getElementById('apWorkspace').hidden");
  await ev("document.querySelector('[data-view=\"new\"]').click()");
  await sleep(500);
  const restored = JSON.parse(await ev(snapshot));
  check('刷新后从会话缓存恢复', restored.title === before.title && restored.ringLen === before.ringLen);

  await ev("document.getElementById('apBtnClearForm').click()");
  await sleep(400);
  const cleared = JSON.parse(await ev(snapshot));
  check('清空按钮清掉表单与缓存', cleared.title === '' && cleared.ringLen <= 2 && !cleared.cache);
  await shot('30_FR030_清空按钮.png');

  await ev("document.getElementById('apBtnPrecheckForm').click()");
  await sleep(2500);
  const loose = JSON.parse(await ev(snapshot));
  check('必填项为空时仍可宽松预审', !loose.resultHidden && loose.hasReport, loose.status);
} finally {
  console.log(`RESULT ${pass}/${pass + fail}`);
  if (fail) process.exitCode = 1;
  try { ws.close(); } catch { /* ignore */ }
  edge.kill();
}
