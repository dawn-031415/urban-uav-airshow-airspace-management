/**
 * 用 Edge headless + CDP 实拍「主业务流程」界面预览。
 *
 * 登录通过页面上的演示账号 chip 完成（脚本内不含任何凭据）。
 * 会经由真实界面创建 1 条草稿并提交 1 条申请，作为演示数据留在本地开发库，
 * 目的是让审核队列 / 流程记录等截图有真实内容。
 *
 * 用法：npm run capture:flow
 */
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.resolve(HERE, '../../output/界面预览');
const BASE = process.env.CAPTURE_BASE || 'http://127.0.0.1:5173/';
const PORT = Number(process.env.CAPTURE_PORT || 9336);
const EDGE = process.env.EDGE_PATH
  || 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';

fs.mkdirSync(OUT, { recursive: true });
const profile = path.join(os.tmpdir(), `wb-flow-cdp-${Date.now()}`);
const edge = spawn(EDGE, [
  '--headless=new', '--disable-gpu', '--no-sandbox',
  `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`,
  '--window-size=1600,900', '--hide-scrollbars',
  '--no-first-run', '--no-default-browser-check', 'about:blank',
], { stdio: 'ignore' });

const sleep = ms => new Promise(r => setTimeout(r, ms));

async function waitPort() {
  for (let i = 0; i < 80; i++) {
    try {
      const r = await fetch(`http://127.0.0.1:${PORT}/json/version`);
      if (r.ok) return;
    } catch { /* 尚未就绪 */ }
    await sleep(200);
  }
  throw new Error('Edge 调试端口未就绪');
}

await waitPort();
const targets = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
const target = targets.find(t => t.type === 'page');
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });

let seq = 0;
const pending = new Map();
ws.onmessage = e => {
  const m = JSON.parse(e.data);
  if (m.id && pending.has(m.id)) {
    const p = pending.get(m.id);
    pending.delete(m.id);
    m.error ? p.reject(new Error(JSON.stringify(m.error))) : p.resolve(m.result);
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
  return r.result?.value;
};
async function until(expression, label, timeout = 15000) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    if (await evalJs(expression)) return true;
    await sleep(150);
  }
  throw new Error(`等待超时：${label}`);
}
const clickJs = sel => evalJs(`(() => {
  const el = document.querySelector(${JSON.stringify(sel)});
  if (!el) return false; el.click(); return true;
})()`);
const setValue = (id, value) => evalJs(`(() => {
  const el = document.getElementById(${JSON.stringify(id)});
  if (!el) return false;
  el.value = ${JSON.stringify(value)};
  el.dispatchEvent(new Event('input', { bubbles: true }));
  el.dispatchEvent(new Event('change', { bubbles: true }));
  return true;
})()`);
async function shot(name) {
  const r = await cmd('Page.captureScreenshot',
    { format: 'png', captureBeyondViewport: false });
  const p = path.join(OUT, name);
  fs.writeFileSync(p, Buffer.from(r.data, 'base64'));
  console.log('  已保存', name, fs.statSync(p).size, 'bytes');
}

await cmd('Page.enable');
await cmd('Runtime.enable');
await cmd('Emulation.setDeviceMetricsOverride',
  { width: 1600, height: 900, deviceScaleFactor: 1, mobile: false });

async function goto(url) {
  await cmd('Page.navigate', { url });
  await until('document.readyState === "complete"', '页面加载');
  await sleep(700);
}

async function loginAs(username) {
  await clickJs(`.demo-chip[data-user="${username}"]`);
  await sleep(120);
  await clickJs('#btnLogin');
  // 等 flow.enter 把参考图层渲染完，再等登录回调里的 setView('areas') 落地，
  // 否则随后点击 navFlow 会被 onSuccess 末尾的重置覆盖。
  await until('!document.getElementById("workbenchView").hidden '
    + '&& document.getElementById("appZoneSelect").options.length > 1',
  `${username} 登录与主流程数据就绪`);
  await sleep(700);
  await clickJs('#navFlow');
  await until('document.getElementById("navFlow").classList.contains("active") '
    + '&& !document.getElementById("flowPanel").hidden', '主流程面板显示');
  await sleep(500);
  console.log('  登录', username, '| 状态栏:', await evalJs('document.getElementById("statusBar").textContent'));
}

async function act(name) {
  return evalJs(`(() => {
    const b = [...document.querySelectorAll('#actionBtns button')]
      .find(x => x.dataset.act === ${JSON.stringify(name)});
    if (!b) return false; b.click(); return true;
  })()`);
}
const clickApp = keyword => evalJs(`(() => {
  const el = [...document.querySelectorAll('#appList .app-item')]
    .find(x => x.textContent.includes(${JSON.stringify(keyword)}));
  if (!el) return false; el.click(); return true;
})()`);

try {
  console.log('界面预览目标:', BASE);

  /* ---------- 内部审批工作台（申请者请访问 applicant.html） ---------- */
  await goto(BASE);
  await loginAs('reviewer01');
  await shot('07_主流程_申请端总览.png');

  // 已有演示数据时只做只读展示，避免每次截图都往开发库里多写一条申请
  const exists = await evalJs(`(() => [...document.querySelectorAll('#appList .app-item')]
    .some(el => el.textContent.includes('滨江之夜')))()`);
  if (!exists) {
    await clickJs('#btnAppNew');
    await setValue('appTitle', '滨江之夜 · 无人机编队表演');
    await setValue('appDesc', '城市灯光节开幕表演，8 架编队，含安全预案与应急处置流程。');
  } else {
    await clickApp('滨江之夜');
    await sleep(600);
  }

  await clickJs('#flowTabs button[data-tab="area"]');
  await sleep(400);
  await shot('08_主流程_飞行区域画板.png');

  await clickJs('#flowTabs button[data-tab="basic"]');
  if (!exists) {
    await act('save');
    await until('document.getElementById("appStatusPill").textContent === "草稿"', '草稿保存');
  }
  await clickJs('#btnPrecheck');
  await until('/未发现冲突|冲突/.test(document.getElementById("conflictSummary").textContent)', '预检结果');
  await sleep(400);
  await shot('09_主流程_冲突预检.png');

  if (!exists) {
    await act('submit');
    await until('document.getElementById("appStatusPill").textContent === "待审核"', '提交受理');
  }
  await clickJs('#flowTabs button[data-tab="history"]');
  await sleep(400);
  await shot('10_主流程_流程记录.png');
  console.log('  受理编号:', await evalJs('document.getElementById("appSub").textContent'));

  /* ---------- 审核端 ---------- */
  await clickJs('#btnLogout');
  await until('!document.getElementById("loginView").hidden', '退出登录');
  await loginAs('reviewer01');
  console.log('  待审核队列条数:',
    await evalJs('document.querySelectorAll("#queueList .queue-item").length'));
  await clickJs('#queueList .queue-item');
  await sleep(600);
  await setValue('reviewOpinion', '材料齐全，区域与时段均未命中阻断级冲突，同意按计划实施。');
  await shot('11_主流程_审核端.png');

  /* ---------- 窄屏 ---------- */
  await cmd('Emulation.setDeviceMetricsOverride',
    { width: 900, height: 1000, deviceScaleFactor: 1, mobile: false });
  await sleep(500);
  await shot('12_主流程_平板布局.png');

  console.log('\n界面预览已生成:', OUT);
} catch (err) {
  console.error('截图失败:', err.message);
  process.exitCode = 1;
} finally {
  ws.close();
  edge.kill();
}
