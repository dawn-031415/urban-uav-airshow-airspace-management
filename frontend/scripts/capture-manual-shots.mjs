/**
 * 为《用户使用手册（2026-11-30 新版）》补拍两张关键截图：
 * 1) 申请者门户注册表单；2) 系统管理员运行概览的注册账号预审卡片。
 *
 * 用法：node scripts/capture-manual-shots.mjs（需后端 8000 已启动）
 * 会临时注册一个测试账号，截图后由外部命令清理；脚本本身不访问项目共享盘。
 */
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '..');
const DEV_PORT = 5201;
const CDP_PORT = 9343;
const DEV_URL = `http://127.0.0.1:${DEV_PORT}/`;
const SHOT_DIR = path.resolve(ROOT, '../output/界面预览');
const TEST_USER = 'manualshot20261130';
const EDGE = process.env.EDGE_PATH
  || 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const sleep = ms => new Promise(r => setTimeout(r, ms));

const viteBin = path.join(ROOT, 'node_modules', 'vite', 'bin', 'vite.js');
assert.ok(fs.existsSync(viteBin), '未找到 vite');

let backendUp = false;
try { const r = await fetch('http://127.0.0.1:8000/api/'); backendUp = r.status !== 0; }
catch { /* no backend */ }
assert.ok(backendUp, '后端 8000 未启动');

// 临时注册账号，让系统管理员预审卡片有真实待预审数据
const reg = await fetch('http://127.0.0.1:8000/api/auth/register/', {
  method: 'POST', headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    username: TEST_USER, password: 'ManualShot123', real_name: '截图演示申请者',
    user_type: 'personal', org_name: '',
  }),
});
console.log('临时注册账号 ->', reg.status);

const vite = spawn(process.execPath,
  [viteBin, '--host', '127.0.0.1', '--port', String(DEV_PORT), '--strictPort'],
  { cwd: ROOT, stdio: 'ignore' });
const profile = path.join(os.tmpdir(), `wb-manual-cdp-${Date.now()}`);
const edge = spawn(EDGE, [
  '--headless=new', '--disable-gpu', '--no-sandbox',
  `--remote-debugging-port=${CDP_PORT}`, `--user-data-dir=${profile}`,
  '--window-size=1600,900', '--hide-scrollbars',
  '--no-first-run', '--no-default-browser-check', 'about:blank',
], { stdio: 'ignore' });

function shutdown() {
  try { edge.kill(); } catch { /* noop */ }
  try { vite.kill(); } catch { /* noop */ }
  try { fs.rmSync(profile, { recursive: true, force: true }); } catch { /* noop */ }
}
process.on('exit', shutdown);

async function waitHttp(url, label, timeout = 20000) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    try { if ((await fetch(url)).ok) return; } catch { /* waiting */ }
    await sleep(200);
  }
  throw new Error(`${label} 未就绪：${url}`);
}

let ws;
try {
  await waitHttp(DEV_URL, '临时 Vite');
  await waitHttp(`http://127.0.0.1:${CDP_PORT}/json/version`, 'Edge 调试端口');
  const targets = await (await fetch(`http://127.0.0.1:${CDP_PORT}/json/list`)).json();
  const target = targets.find(t => t.type === 'page');
  assert.ok(target, '未找到页面');
  ws = new WebSocket(target.webSocketDebuggerUrl);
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
  const evalJs = async expression => {
    const r = await cmd('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || '页面脚本异常');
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
  const shot = async name => {
    await cmd('Emulation.setDeviceMetricsOverride',
      { width: 1600, height: 900, deviceScaleFactor: 1, mobile: false });
    await sleep(250);
    fs.mkdirSync(SHOT_DIR, { recursive: true });
    const r = await cmd('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false });
    const p = path.join(SHOT_DIR, name);
    fs.writeFileSync(p, Buffer.from(r.data, 'base64'));
    console.log('已保存', name, fs.statSync(p).size, 'bytes');
  };

  await cmd('Page.enable');
  await cmd('Runtime.enable');

  // 1) 申请者注册表单
  await cmd('Page.navigate', { url: DEV_URL + 'applicant.html' });
  await until('document.readyState === "complete" && window.__APPLICANT_BOOTED__ === true', '申请者门户启动');
  await sleep(400);
  assert.ok(await evalJs('document.getElementById("apBtnShowRegister").click(); true'), '注册入口可点击');
  await until('!document.getElementById("apRegisterForm").hidden', '注册表单展开');
  await evalJs('document.querySelector(".ap-login-card").scrollIntoView({block:"start"}); true');
  await shot('29_申请者注册表单.png');

  // 2) 系统管理员注册预审卡片
  await cmd('Page.navigate', { url: DEV_URL });
  await until('document.readyState === "complete" && window.__APP_BOOTED__ === true', '内部工作台启动');
  await sleep(400);
  assert.ok(await evalJs('document.querySelector(".demo-chip[data-user=\\"admin01\\"]").click(); true'),
    '系统管理员 chip 可点击');
  await sleep(120);
  assert.ok(await evalJs('document.getElementById("btnLogin").click(); true'), '登录按钮可点击');
  await until('!document.getElementById("workbenchView").hidden '
    + '&& !!document.getElementById("cRegistrationList")', '系统管理员登录完成', 20000);
  await until('document.querySelectorAll("#cRegistrationList .reg-review-row").length > 0',
    '注册预审列表渲染', 20000);
  await evalJs('document.getElementById("cRegistrationPanel").scrollIntoView({block:"center"}); true');
  await sleep(350);
  await shot('30_系统管理员注册预审卡片.png');
} finally {
  try { ws?.close(); } catch { /* noop */ }
  shutdown();
}
console.log('补拍完成；测试账号', TEST_USER, '需外部清理');
