import test from 'node:test';
import assert from 'node:assert/strict';
import {
  toServerPayload, fromServerArea, validateArea, createAreaService,
  toIso, toLocalInput,
} from '../src/api/areas.js';
import { formatError, createHttpClient, makeMemoryStore, ApiError } from '../src/api/http.js';
import { toMultiPolygon, closeRing } from '../src/geo/geometry.js';

const SQUARE = [[120.14, 30.24], [120.16, 30.24], [120.16, 30.26], [120.14, 30.26]];

const zoneArea = () => ({
  kind: 'zone', ring: SQUARE,
  attrs: {
    name: '前端登记演示区', code: 'ZONE-FE-001', zone_type: 'controlled',
    min_altitude_m: 30, max_altitude_m: 120, is_active: true, description: '演示说明',
  },
});

const noflyArea = () => ({
  kind: 'nofly', ring: SQUARE,
  attrs: {
    name: '前端登记演示禁飞区', category: 'airport', buffer_m: 500,
    is_active: true, description: '演示备注', legal_basis: '演示依据',
    effective_from: '', effective_to: '',
  },
});

test('空域分区载荷字段与后端 serializer 对齐', () => {
  const p = toServerPayload(zoneArea());
  assert.equal(p.code, 'ZONE-FE-001');
  assert.equal(p.zone_type, 'controlled');
  assert.equal(p.max_altitude_m, 120);
  assert.equal(p.description, '演示说明');
  assert.equal(p.boundary.type, 'MultiPolygon');
  assert.deepEqual(p.boundary.coordinates[0][0], closeRing(SQUARE));
  assert.ok(!('remark' in p));
});

test('禁飞区载荷把表单 description 映射为后端 remark（原型字段错位修正）', () => {
  const p = toServerPayload(noflyArea());
  assert.equal(p.remark, '演示备注');
  assert.equal(p.legal_basis, '演示依据');
  assert.equal(p.category, 'airport');
  assert.equal(p.buffer_m, 500);
  assert.ok(!('description' in p), 'description 不是 NoFlyZone 的字段');
  assert.ok(!('effective_from' in p), '空时间不应提交');
});

test('生效时间被转换为带时区的 ISO8601', () => {
  const a = noflyArea();
  a.attrs.effective_from = '2026-11-13T10:00';
  const p = toServerPayload(a);
  assert.match(p.effective_from, /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}/);
  assert.ok(p.effective_from.endsWith('Z') || /[+-]\d{2}:\d{2}$/.test(p.effective_from));
  assert.equal(toLocalInput(p.effective_from).slice(0, 16), '2026-11-13T10:00');
  assert.equal(toIso(''), '');
});

test('fromServerArea 把服务端字段还原为表单结构', () => {
  const obj = {
    id: 42, name: '服务端禁飞区', category: 'crowd', buffer_m: 300,
    boundary: toMultiPolygon(SQUARE), is_active: true,
    remark: '服务端备注', legal_basis: '依据',
    effective_from: null, effective_to: null,
  };
  const a = fromServerArea(obj, 'nofly');
  assert.equal(a.serverId, 42);
  assert.equal(a.kind, 'nofly');
  assert.equal(a.attrs.description, '服务端备注');
  assert.deepEqual(a.ring, SQUARE);
  assert.equal(validateArea(a).ok, true);
});

test('validateArea 拦截缺编号、高度倒置与缺类别', () => {
  const a = zoneArea();
  assert.equal(validateArea(a).ok, true);
  a.attrs.code = '';
  assert.match(validateArea(a).reason, /code/);
  a.attrs.code = 'ZONE-FE-001';
  a.attrs.max_altitude_m = 10;
  assert.match(validateArea(a).reason, /真高/);
  const n = noflyArea();
  n.attrs.category = '';
  assert.match(validateArea(n).reason, /类别/);
});

test('createAreaService 跟随分页并正确路由增删改', async () => {
  const calls = [];
  const zoneObj = {
    id: 1, name: 'Z', code: 'Z1', zone_type: 'free',
    boundary: toMultiPolygon(SQUARE), min_altitude_m: 0, max_altitude_m: 120,
    is_active: true, description: '',
  };
  const client = {
    get: async url => {
      calls.push(['GET', url]);
      if (url === '/zones/') {
        return { count: 2, next: 'http://localhost:8000/api/zones/?page=2', results: [zoneObj] };
      }
      if (url === '/zones/?page=2') {
        return { count: 2, next: null, results: [{ ...zoneObj, id: 2, code: 'Z2' }] };
      }
      if (url === '/no-fly-zones/') return { count: 0, next: null, results: [] };
      throw new Error('unexpected url ' + url);
    },
    post: async (url, body) => { calls.push(['POST', url, body]); return { id: 9 }; },
    put: async (url, body) => { calls.push(['PUT', url, body]); return { id: 9 }; },
    del: async url => { calls.push(['DELETE', url]); return null; },
  };
  const svc = createAreaService(client, '/api');
  const all = await svc.listAll();
  assert.equal(all.length, 2);
  assert.equal(calls[2][1], '/zones/?page=2', 'next 绝对地址应归一化成相对路径');

  const a = zoneArea();
  await svc.create(a);
  assert.equal(calls.at(-1)[1], '/zones/');
  assert.equal(calls.at(-1)[2].boundary.type, 'MultiPolygon');

  a.serverId = 9;
  await svc.update(a);
  assert.equal(calls.at(-1)[1], '/zones/9/');
  await svc.remove({ ...noflyArea(), serverId: 7 });
  assert.equal(calls.at(-1)[1], '/no-fly-zones/7/');
});

test('HTTP 客户端注入 Bearer 并在 401 后自动刷新重试', async () => {
  const store = makeMemoryStore({ access: 'old', refresh: 'refresh-token' });
  const seen = [];
  let attempts = 0;
  const fetchImpl = async (url, init) => {
    seen.push({ url, auth: init.headers.Authorization, method: init.method });
    if (url.endsWith('/auth/token/refresh/')) {
      return new Response(JSON.stringify({ access: 'new' }), {
        status: 200, headers: { 'Content-Type': 'application/json' },
      });
    }
    attempts += 1;
    if (attempts === 1) {
      return new Response(JSON.stringify({ detail: 'Token 已过期' }), {
        status: 401, headers: { 'Content-Type': 'application/json' },
      });
    }
    return new Response(JSON.stringify({ ok: true }), {
      status: 200, headers: { 'Content-Type': 'application/json' },
    });
  };
  const client = createHttpClient({ baseUrl: '/api', storage: store, fetchImpl });
  const data = await client.get('/auth/me/');
  assert.deepEqual(data, { ok: true });
  assert.equal(seen[0].auth, 'Bearer old');
  assert.ok(seen.some(s => s.url.endsWith('/auth/token/refresh/')));
  assert.equal(seen.at(-1).auth, 'Bearer new');
  assert.equal(store.getAccess(), 'new');
});

test('错误响应被归一化为中文 ApiError', async () => {
  assert.match(formatError(403, { detail: 'x' }), /内部预审员/);
  assert.match(formatError(401, null), /重新登录/);
  assert.match(formatError(400, { code: ['该字段不能为空'] }), /code/);
  const client = createHttpClient({
    baseUrl: '/api', storage: makeMemoryStore(),
    fetchImpl: async () => new Response('{"detail":"nope"}', { status: 403 }),
  });
  await assert.rejects(() => client.get('/zones/'), err =>
    err instanceof ApiError && err.status === 403);
});
