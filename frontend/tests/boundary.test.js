/**
 * T-D04 边界用例 + GAP-04（FR-025 双模式地图）mock adapter 断言。
 *
 * 覆盖四类边界：401 刷新失败、409 解包边界、网络错误提示、四视图互斥；
 * 另以最小 DOM stub 验证 initAdapter 的 amap / grid 两种模式与降级路径。
 * 全部为纯 ES Modules，不依赖真实后端、不引入 Vue/Pinia/Element Plus。
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  createHttpClient, makeMemoryStore, ApiError, formatError,
} from '../src/api/http.js';
import { conflictFromError } from '../src/api/applications.js';

// ---------------------------------------------------------------------------
// 1. 401 刷新重试边界
// ---------------------------------------------------------------------------

test('401 刷新失败：只刷新一次，抛 401，token 不被覆盖', async () => {
  const store = makeMemoryStore({ access: 'old', refresh: 'bad-refresh' });
  let meAttempts = 0;
  let refreshAttempts = 0;
  const fetchImpl = async url => {
    if (url.endsWith('/auth/token/refresh/')) {
      refreshAttempts += 1;
      return new Response(JSON.stringify({ detail: 'refresh 已过期' }), {
        status: 401, headers: { 'Content-Type': 'application/json' },
      });
    }
    meAttempts += 1;
    return new Response(JSON.stringify({ detail: 'Token 已过期' }), {
      status: 401, headers: { 'Content-Type': 'application/json' },
    });
  };
  const client = createHttpClient({ baseUrl: '/api', storage: store, fetchImpl });
  await assert.rejects(() => client.get('/auth/me/'), err =>
    err instanceof ApiError && err.status === 401);
  assert.equal(meAttempts, 1, '原请求不重复发起');
  assert.equal(refreshAttempts, 1, '刷新只尝试一次');
  assert.equal(store.getAccess(), 'old', '失败时 access 保持不变');
  assert.equal(store.getRefresh(), 'bad-refresh', '失败时 refresh 保持不变');
});

test('401 无 refresh token：直接失败且不发刷新请求', async () => {
  const store = makeMemoryStore({ access: 'expired' });
  const seen = [];
  const fetchImpl = async url => {
    seen.push(url);
    return new Response(JSON.stringify({ detail: 'Token 已过期' }), {
      status: 401, headers: { 'Content-Type': 'application/json' },
    });
  };
  const client = createHttpClient({ baseUrl: '/api', storage: store, fetchImpl });
  await assert.rejects(() => client.get('/zones/'), err =>
    err instanceof ApiError && err.status === 401);
  assert.equal(seen.length, 1);
  assert.equal(seen.some(u => u.includes('refresh')), false);
});

// ---------------------------------------------------------------------------
// 2. 409 conflictFromError 解包边界
// ---------------------------------------------------------------------------

test('409 解包：warning 级不被误判为阻断，items 分级完整', () => {
  const payload = { detail: {
    level: 'warning', blocked: false,
    items: [
      { code: 'C-08', level: 'warning', message: '接近限高' },
      { code: 'C-03', level: 'warning', message: '与既有申请重叠' },
    ],
    checked_at: '2026-11-28T00:00:00Z', rule_version: 'v2',
  } };
  const c = conflictFromError({ status: 409, payload });
  assert.equal(c.blocked, false);
  assert.equal(c.level, 'warning');
  assert.equal(c.blocking.length, 0);
  assert.equal(c.warning.length, 2);
  assert.equal(c.ruleVersion, 'v2');
  assert.equal(c.items[0].ruleName.length > 0, true, '规则名被翻译');
});

test('409 解包：非 409 或非法 detail 返回 null，不抛异常', () => {
  assert.equal(conflictFromError({ status: 500, payload: { detail: { items: [] } } }), null);
  assert.equal(conflictFromError({ status: 409, payload: { detail: '非法状态迁移' } }), null);
  assert.equal(conflictFromError({ status: 409, payload: null }), null);
  assert.equal(conflictFromError(null), null);
});

// ---------------------------------------------------------------------------
// 3. 网络错误 / 后端异常提示
// ---------------------------------------------------------------------------

test('网络异常：归一化为 status 0 且中文提示含 baseUrl', async () => {
  const client = createHttpClient({
    baseUrl: '/api', storage: makeMemoryStore(),
    fetchImpl: async () => { throw new TypeError('fetch failed'); },
  });
  await assert.rejects(() => client.get('/zones/'), err =>
    err instanceof ApiError
    && err.status === 0
    && /无法连接后端/.test(err.message)
    && /\/api/.test(err.message));
});

test('后端异常文案：formatError 覆盖 401/403/404/字段错误/兜底', () => {
  assert.match(formatError(401, null), /重新登录/);
  assert.match(formatError(403, null), /无权限/);
  assert.match(formatError(404, null), /不存在/);
  assert.match(formatError(400, { code: ['该字段不能为空'] }), /code/);
  assert.match(formatError(500, null), /500/);
});

// ---------------------------------------------------------------------------
// 4. 四视图互斥（PANEL_IDS 显式映射 + 互斥逻辑）
// ---------------------------------------------------------------------------

const mainSource = readFileSync(new URL('../src/main.js', import.meta.url), 'utf8');

test('四视图：PANEL_IDS 显式映射，areas 对应 areaPanel 单数', () => {
  const match = mainSource.match(/const PANEL_IDS\s*=\s*\{([\s\S]*?)\};/);
  assert.ok(match, 'main.js 中存在 PANEL_IDS 常量');
  assert.match(match[1], /areas:\s*'areaPanel'/, 'areas 映射为 areaPanel（单数）');
  const codeLines = mainSource.split('\n')
    .filter(line => !/^\s*(\/\/|\*|\/\*)/.test(line)).join('\n');
  assert.doesNotMatch(codeLines, /\$\{view\}Panel/, '代码中不得使用字符串拼接（注释说明不算）');
  const pairs = [...match[1].matchAll(/(\w+):\s*'([^']+)'/g)].map(m => [m[1], m[2]]);
  assert.equal(pairs.length, 4, '四个视图都有显式面板 id');
  assert.equal(new Set(pairs.map(p => p[1])).size, 4, '面板 id 互不重复');

  const VIEWS = ['console', 'areas', 'flow', 'command'];
  const map = Object.fromEntries(pairs);
  for (const active of VIEWS) {
    const panels = Object.fromEntries(VIEWS.map(v => [map[v], { hidden: v !== active }]));
    assert.equal(Object.values(panels).filter(p => !p.hidden).length, 1,
      `切换到 ${active} 时恰好一个面板可见`);
    assert.equal(panels[map[active]].hidden, false);
  }
});

// ---------------------------------------------------------------------------
// 5. GAP-04：FR-025 双模式地图 mock adapter 断言
// ---------------------------------------------------------------------------

function makeElement(tag) {
  return {
    tagName: tag, style: {}, children: [], attrs: {}, dataset: {},
    className: '', innerHTML: '', textContent: '', hidden: false,
    clientWidth: 800, clientHeight: 600, parentNode: null,
    classList: { toggle() {}, add() {}, remove() {}, contains() { return false; } },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return this.attrs[k]; },
    appendChild(c) { this.children.push(c); c.parentNode = this; return c; },
    replaceChildren(...cs) { this.children = cs; cs.forEach(c => { c.parentNode = this; }); },
    removeChild(c) { this.children = this.children.filter(x => x !== c); },
    remove() { if (this.parentNode) this.parentNode.removeChild(this); },
    addEventListener() {}, removeEventListener() {},
    getBoundingClientRect() { return { left: 0, top: 0, width: 800, height: 600 }; },
    querySelector() { return null; }, querySelectorAll() { return []; },
  };
}

function withDom(fn) {
  const savedDoc = globalThis.document;
  const savedWin = globalThis.window;
  const container = makeElement('main');
  globalThis.document = {
    createElement: makeElement,
    createElementNS: (_ns, tag) => makeElement(tag),
    head: makeElement('head'),
    body: makeElement('body'),
    querySelector: () => null,
    querySelectorAll: () => [],
  };
  globalThis.window = {
    addEventListener() {}, removeEventListener() {},
    _AMapSecurityConfig: null, AMapLoader: null,
  };
  return Promise.resolve()
    .then(() => fn(container))
    .finally(() => {
      if (savedDoc === undefined) delete globalThis.document;
      else globalThis.document = savedDoc;
      if (savedWin === undefined) delete globalThis.window;
      else globalThis.window = savedWin;
    });
}

const adapterOpts = (container, mode, credentials, callbacks = {}) => ({
  container, mode, credentials, callbacks,
  center: [120.15, 30.25], span: 0.04,
});

test('FR-025 模式切换：有效 Key 时进入 amap，中心点转为 GCJ-02', async () => {
  await withDom(async container => {
    let mapOpts = null;
    class FakeMap { constructor(_div, opts) { mapOpts = opts; } destroy() {} }
    class FakeMouseTool { on() {} }
    class FakePolygon { setOptions() {} }
    globalThis.window.AMapLoader = {
      load: async () => ({ Map: FakeMap, MouseTool: FakeMouseTool, Polygon: FakePolygon }),
    };
    const { initAdapter } = await import('../src/map/adapter.js');
    const { adapter, mode, fallbackReason } = await initAdapter(adapterOpts(
      container, 'amap', { key: 'mock-key', securityCode: 'mock-code' }));
    assert.equal(mode, 'amap');
    assert.equal(adapter.mode, 'amap');
    assert.equal(fallbackReason, null);
    assert.ok(mapOpts, '高德地图被初始化');
    assert.notDeepEqual(mapOpts.center, [120.15, 30.25], 'WGS84 中心点已转 GCJ-02');
    assert.equal(globalThis.window._AMapSecurityConfig.securityJsCode, 'mock-code');
    adapter.destroy();
  });
});

test('FR-025 降级：amap 加载失败时回退 grid 并触发 onError', async () => {
  await withDom(async container => {
    globalThis.window.AMapLoader = {
      load: async () => { throw new Error('模拟加载失败'); },
    };
    const errors = [];
    const { initAdapter } = await import('../src/map/adapter.js');
    const { adapter, mode, fallbackReason } = await initAdapter(adapterOpts(
      container, 'amap', { key: 'mock-key', securityCode: 'mock-code' },
      { onError: msg => errors.push(msg) }));
    assert.equal(mode, 'grid');
    assert.equal(adapter.mode, 'grid');
    assert.match(fallbackReason, /模拟加载失败/);
    assert.equal(errors.length, 1);
    assert.match(errors[0], /降级为无底图坐标画板/);
    adapter.destroy();
  });
});

test('FR-025 无 Key：mode=grid 直接降级，不加载高德脚本', async () => {
  await withDom(async container => {
    const errors = [];
    const { initAdapter } = await import('../src/map/adapter.js');
    const { adapter, mode, fallbackReason } = await initAdapter(adapterOpts(
      container, 'grid', {}, { onError: msg => errors.push(msg) }));
    assert.equal(mode, 'grid');
    assert.equal(adapter.mode, 'grid');
    assert.match(fallbackReason, /未配置高德 Key/);
    assert.equal(errors.length, 0, 'grid 是预期路径，不触发错误回调');
    adapter.destroy();
  });
});
