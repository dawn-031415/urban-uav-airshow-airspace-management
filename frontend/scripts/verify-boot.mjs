/**
 * 启动方式回归验证（Edge headless + CDP，真实浏览器）。
 *
 * 场景 A：用 file:// 直接打开 index.html 且本地服务不可达
 *         -> 必须显示自包含的启动指引，盖住无样式残页，不再出现「登录按钮无反应」。
 * 场景 B：用 file:// 打开但指定 ?dev=临时 Vite 地址
 *         -> 必须自动跳转到 Vite 页面，兜底提示消失，登录可用。
 * 场景 C：兜底页先开着（服务未启动），随后启动 Vite
 *         -> 每 2 秒自动轮询，服务就绪后无需点击即可跳转。
 *
 * 不写数据库：场景 B 只做登录，不创建任何业务数据。
 * 用法：npm run verify:boot
 */
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import assert from 'node:assert/strict';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '..');
const ENTRY = pathToFileURL(path.join(ROOT, 'index.html')).href;
const DEV_PORT = Number(process.env.BOOT_DEV_PORT || 5198);
const ALT_PORT = Number(process.env.BOOT_ALT_PORT || 5199);
const DEV_URL = `http://127.0.0.1:${DEV_PORT}/`;
const ALT_URL = `http://127.0.0.1:${ALT_PORT}/`;
const CDP_PORT = Number(process.env.BOOT_CDP_PORT || 9337);
const EDGE = process.env.EDGE_PATH
  || 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';

const sleep = ms => new Promise(r => setTimeout(r, ms));
let pass = 0;
const failures = [];
function check(name, fn) {
  try { fn(); pass += 1; console.log(`  [OK]   ${name}`); }
  catch (err) { failures.push(`${name}: ${err.message}`); console.log(`  [FAIL] ${name}: ${err.message}`); }
}

/* ---------- 按需启动临时 Vite 服务（不占用常用 5173） ---------- */
const viteBin = path.join(ROOT, 'node_modules', 'vite', 'bin', 'vite.js');
assert.ok(fs.existsSync(viteBin), '未找到 vite，请先执行 npm install');
const viteChildren = [];
function startVite(port) {
  const child = spawn(process.execPath,
    [viteBin, '--host', '127.0.0.1', '--port', String(port), '--strictPort'],
    { cwd: ROOT, stdio: 'ignore' });
  viteChildren.push(child);
  return child;
}

async function waitHttp(url, label, timeout = 20000) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    try { if ((await fetch(url)).ok) return; } catch { /* 尚未就绪 */ }
    await sleep(200);
  }
  throw new Error(`${label} 未就绪：${url}`);
}

/* ---------- 启动 Edge headless ---------- */
const profile = path.join(os.tmpdir(), `wb-boot-cdp-${Date.now()}`);
const edge = spawn(EDGE, [
  '--headless=new', '--disable-gpu', '--no-sandbox',
  `--remote-debugging-port=${CDP_PORT}`, `--user-data-dir=${profile}`,
  '--window-size=1280,800', '--hide-scrollbars',
  '--no-first-run', '--no-default-browser-check', 'about:blank',
], { stdio: 'ignore' });

function shutdown() {
  try { edge.kill(); } catch { /* 已退出 */ }
  viteChildren.forEach(c => { try { c.kill(); } catch { /* 已退出 */ } });
  try { fs.rmSync(profile, { recursive: true, force: true }); } catch { /* 临时目录 */ }
}
process.on('exit', shutdown);

let ws;
try {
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
  const until = async (expression, label, timeout = 12000) => {
    const start = Date.now();
    while (Date.now() - start < timeout) {
      if (await evalJs(expression)) return true;
      await sleep(120);
    }
    throw new Error(`等待超时：${label}`);
  };
  const goto = async url => {
    await cmd('Page.navigate', { url });
    await until('document.readyState === "complete"', '页面加载完成');
    await sleep(500);
  };
  const SHOTS = process.env.BOOT_SHOTS === '1';
  const SHOT_DIR = path.resolve(ROOT, '../output/界面预览');
  const shot = async name => {
    if (!SHOTS) return;
    fs.mkdirSync(SHOT_DIR, { recursive: true });
    const r = await cmd('Page.captureScreenshot',
      { format: 'png', captureBeyondViewport: false });
    const p = path.join(SHOT_DIR, name);
    fs.writeFileSync(p, Buffer.from(r.data, 'base64'));
    console.log('  已保存', name, fs.statSync(p).size, 'bytes');
  };
  const click = sel => evalJs(`(() => {
    const el = document.querySelector(${JSON.stringify(sel)});
    if (!el) return false; el.click(); return true;
  })()`);

  await cmd('Page.enable');
  await cmd('Runtime.enable');
  await cmd('Network.enable');

  /* ---------- 场景 A：file:// + 服务不可达 ---------- */
  /* 用 CDP 临时屏蔽 5173 探测，让截图展示真实的默认地址而非测试端口。 */
  console.log('\n场景 A：file:// 直接打开，本地服务不可达');
  await cmd('Network.setBlockedURLs', { urls: ['*127.0.0.1:5173*'] });
  await goto(ENTRY);
  await until('document.getElementById("bootGuideStatus").textContent.includes("未检测到")',
    '兜底页完成服务探测');
  const a = await evalJs(`(() => {
    const g = document.getElementById('bootGuide');
    return {
      guideHidden: g.hidden,
      masked: document.documentElement.classList.contains('boot-guide-on'),
      loginDisplay: getComputedStyle(document.getElementById('loginView')).display,
      reason: document.getElementById('bootGuideReason').textContent,
      status: document.getElementById('bootGuideStatus').textContent,
      link: document.getElementById('bootGuideLink').getAttribute('href'),
      retry: !!document.getElementById('bootGuideRetry'),
    };
  })()`);
  console.log('  ', JSON.stringify(a));
  check('兜底指引显示，且盖住未样式化的残页', () => {
    assert.equal(a.guideHidden, false);
    assert.equal(a.masked, true);
    assert.equal(a.loginDisplay, 'none');
  });
  check('说明明确指出 file:// 导致模块脚本被拦截', () => {
    assert.match(a.reason, /file:\/\//);
    assert.match(a.reason, /登录按钮/);
  });
  check('给出启动指引、重检按钮与手动入口', () => {
    assert.match(a.status, /未检测到/);
    assert.match(a.status, /自动重试/);
    assert.ok(a.retry);
    assert.equal(a.link, 'http://127.0.0.1:5173/');
  });
  await shot('13_启动方式兜底提示.png');
  await cmd('Network.setBlockedURLs', { urls: [] });

  /* ---------- 场景 B：file:// + 服务就绪自动跳转 ---------- */
  console.log('\n场景 B：file:// 打开，Vite 服务已启动');
  startVite(DEV_PORT);
  await waitHttp(DEV_URL, '临时 Vite 服务');
  await goto(`${ENTRY}?dev=${encodeURIComponent(DEV_URL)}`);
  await until(`location.href.startsWith(${JSON.stringify(DEV_URL)})`, '自动跳转到 Vite 服务');
  const b = await evalJs(`(() => ({
    url: location.href,
    protocol: location.protocol,
    guideHidden: document.getElementById('bootGuide').hidden,
    booted: window.__APP_BOOTED__,
    loginVisible: getComputedStyle(document.getElementById('loginView')).display,
    styled: getComputedStyle(document.body).backgroundColor,
    chips: document.querySelectorAll('.demo-chip').length,
  }))()`);
  console.log('  ', JSON.stringify(b));
  check('已跳转到 http 开发服务，兜底提示自动隐藏', () => {
    assert.ok(b.url.startsWith(DEV_URL));
    assert.equal(b.protocol, 'http:');
    assert.equal(b.guideHidden, true);
    assert.equal(b.booted, true);
  });
  check('内部工作台登录页样式与内部演示账号正常渲染', () => {
    assert.notEqual(b.loginVisible, 'none');
    assert.equal(b.chips, 2);
  });
  await shot('14_登录页_修复后.png');

  let backendUp = false;
  try { await fetch('http://127.0.0.1:8000/api/'); backendUp = true; } catch { /* 后端未启动 */ }
  if (backendUp) {
    assert.ok(await click('.demo-chip[data-user="reviewer01"]'), '内部演示账号 chip 可点击');
    await sleep(120);
    assert.ok(await click('#btnLogin'), '登录按钮可点击');
    await until('!document.getElementById("workbenchView").hidden', '登录后进入工作台', 15000);
    const c = await evalJs(`(() => ({
      workbench: !document.getElementById('workbenchView').hidden,
      user: document.getElementById('statusBar').textContent,
      nav: document.querySelectorAll('.nav-tab').length,
      navIds: [...document.querySelectorAll('.nav-tab')].map(el => el.id),
      activeView: document.querySelector('.nav-tab.active')?.dataset.view,
    }))()`);
    console.log('  ', JSON.stringify(c));
    check('真实后端下登录闭环成功', () => {
      assert.equal(c.workbench, true);
      assert.equal(c.nav, 4);
      assert.deepEqual(c.navIds,
        ['navConsole', 'navAreas', 'navFlow', 'navCommand']);
      assert.equal(c.activeView, 'console');
    });
  } else {
    console.log('  [SKIP] 后端 8000 未启动，跳过登录闭环（不影响前两项）');
  }

  /* ---------- 场景 C：兜底页常开，服务随后才启动 ---------- */
  console.log('\n场景 C：兜底页先开着，随后启动 Vite');
  await goto(`${ENTRY}?dev=${encodeURIComponent(ALT_URL)}`);
  await until('document.getElementById("bootGuideStatus").textContent.includes("未检测到")',
    '兜底页进入自动重试');
  const beforeC = await evalJs('document.getElementById("bootGuideStatus").textContent');
  console.log('  ', beforeC);
  check('服务未启动时明确提示正在自动重试', () => {
    assert.match(beforeC, /自动重试/);
  });
  startVite(ALT_PORT);
  await waitHttp(ALT_URL, '场景 C 临时 Vite 服务');
  await until(`location.href.startsWith(${JSON.stringify(ALT_URL)})`,
    '服务启动后自动跳转', 15000);
  await until('window.__APP_BOOTED__ === true', '场景 C 入口脚本启动', 15000);
  const d = await evalJs(`(() => ({
    url: location.href,
    guideHidden: document.getElementById('bootGuide').hidden,
    booted: window.__APP_BOOTED__,
    loginVisible: getComputedStyle(document.getElementById('loginView')).display,
  }))()`);
  console.log('  ', JSON.stringify(d));
  check('服务就绪后无需点击即自动跳转到登录页', () => {
    assert.ok(d.url.startsWith(ALT_URL));
    assert.equal(d.guideHidden, true);
    assert.equal(d.booted, true);
    assert.notEqual(d.loginVisible, 'none');
  });

  console.log(`\n结果：${pass} 项通过，${failures.length} 项失败`);
  if (failures.length) {
    failures.forEach(f => console.log('  -', f));
    process.exitCode = 1;
  }
} catch (err) {
  console.error('验证异常：', err.message);
  process.exitCode = 1;
} finally {
  try { ws?.close(); } catch { /* 已关闭 */ }
  shutdown();
}
