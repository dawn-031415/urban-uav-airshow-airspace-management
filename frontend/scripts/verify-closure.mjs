/**
 * 真实 HTTP 闭环验证：复用前端 src/ 下的 API 客户端与几何模块，
 * 对运行中的 Django 服务执行「登录 -> 读取 -> 新增 -> 回读 -> 修改 -> 权限 -> 删除」。
 *
 * 用法：
 *   npm run verify:closure
 *   API_BASE=http://localhost:8000/api node scripts/verify-closure.mjs
 *
 * 脚本只删除自己本次创建的记录，可重复运行。
 */
import assert from 'node:assert/strict';
import { createHttpClient, makeMemoryStore, ApiError } from '../src/api/http.js';
import { createAuthService } from '../src/api/auth.js';
import {
  createAreaService, toServerPayload, validateArea, fromServerArea,
} from '../src/api/areas.js';
import { toMultiPolygon, firstRing, closeRing, validateRing, round } from '../src/geo/geometry.js';

const API_BASE = (process.env.API_BASE || 'http://localhost:8000/api').replace(/\/+$/, '');
const REVIEWER = {
  username: process.env.REVIEWER_USER || 'reviewer01',
  password: process.env.REVIEWER_PASS || 'rev123456',
};
const APPLICANT = {
  username: process.env.APPLICANT_USER || 'applicant01',
  password: process.env.APPLICANT_PASS || 'app123456',
};

let pass = 0;
let fail = 0;
const failures = [];

function check(name, fn) {
  try {
    fn();
    pass += 1;
    console.log(`  [OK]   ${name}`);
  } catch (err) {
    fail += 1;
    failures.push(`${name}: ${err.message}`);
    console.log(`  [FAIL] ${name}: ${err.message}`);
  }
}

function session() {
  const storage = makeMemoryStore();
  const client = createHttpClient({ baseUrl: API_BASE, storage });
  return {
    storage, client,
    auth: createAuthService(client, storage),
    areas: createAreaService(client, API_BASE),
  };
}

/** 虚构演示坐标（WGS84），远离 seed 数据，避免与真实区域混淆。 */
function sampleRing(offset = 0) {
  return [
    [120.31 + offset, 30.31 + offset],
    [120.32 + offset, 30.31 + offset],
    [120.32 + offset, 30.32 + offset],
    [120.31 + offset, 30.32 + offset],
  ];
}

const norm = ring => ring.map(p => [round(p[0]), round(p[1])]);

async function main() {
  console.log(`闭环验证目标：${API_BASE}\n`);
  const stamp = Date.now().toString().slice(-9);
  const zoneCode = `ZONE-FE-${stamp}`;
  const zoneName = `前端闭环验证空域 ${stamp}`;
  const noflyName = `前端闭环验证禁飞区 ${stamp}`;

  const reviewer = session();
  const created = [];   // { kind, id }

  try {
    /* ---------- 1. 登录与身份 ---------- */
    const tokens = await reviewer.auth.login(REVIEWER.username, REVIEWER.password);
    check('JWT 登录返回 access / refresh', () => {
      assert.ok(tokens.access && tokens.refresh);
    });
    check('access token 已写入会话', () => {
      assert.equal(reviewer.storage.getAccess(), tokens.access);
    });

    const me = await reviewer.auth.me();
    check('/api/auth/me/ 返回当前用户', () => assert.equal(me.username, REVIEWER.username));
    check('当前账号具备写入权限（内部预审员）', () => assert.equal(me.is_reviewer, true));

    /* ---------- 2. 读取服务端图层 ---------- */
    const initial = await reviewer.areas.listAll();
    check('listAll 合并两类图层并返回数组', () => assert.ok(Array.isArray(initial)));
    check('种子数据可读（至少 3 空域 + 3 禁飞区）', () => assert.ok(initial.length >= 6));
    check('每个区域都被解析为 WGS84 顶点环', () => {
      for (const a of initial) assert.equal(validateRing(a.ring).ok, true);
    });
    check('服务端区域带 serverId（可区分草稿）', () => {
      for (const a of initial) assert.ok(a.serverId > 0);
    });

    /* ---------- 3. 新增空域分区 ---------- */
    const zoneDraft = {
      kind: 'zone', ring: sampleRing(),
      attrs: {
        name: zoneName, code: zoneCode, zone_type: 'free',
        min_altitude_m: 20, max_altitude_m: 110,
        is_active: true, description: '由 verify-closure.mjs 创建',
      },
    };
    check('草稿提交前通过 validateArea', () => {
      assert.equal(validateArea(zoneDraft).ok, true);
    });
    const zonePayload = toServerPayload(zoneDraft);
    check('请求体 boundary 为闭合的 MultiPolygon', () => {
      assert.equal(zonePayload.boundary.type, 'MultiPolygon');
      assert.deepEqual(zonePayload.boundary, toMultiPolygon(zoneDraft.ring));
      assert.deepEqual(zonePayload.boundary.coordinates[0][0], closeRing(zoneDraft.ring));
    });
    check('请求体字段对齐 AirspaceZone serializer', () => {
      for (const key of ['code', 'name', 'zone_type', 'boundary',
        'min_altitude_m', 'max_altitude_m', 'is_active', 'description']) {
        assert.ok(key in zonePayload, `缺少 ${key}`);
      }
    });

    const createdZone = await reviewer.areas.create(zoneDraft);
    created.push({ kind: 'zone', id: createdZone.id });
    check('POST /api/zones/ 返回新 id', () => assert.ok(createdZone.id > 0));

    const afterCreate = await reviewer.areas.listAll();
    const savedZone = afterCreate.find(a => a.kind === 'zone' && a.serverId === createdZone.id);
    check('回读图层包含新增空域', () => assert.ok(savedZone));
    check('回读几何与提交一致（WGS84）', () => {
      assert.deepEqual(norm(savedZone.ring), norm(zoneDraft.ring));
    });
    check('回读 code / name 一致', () => {
      assert.equal(savedZone.attrs.code, zoneCode);
      assert.equal(savedZone.attrs.name, zoneName);
    });

    /* ---------- 4. 修改已落库区域 ---------- */
    const editedZone = {
      ...savedZone,
      attrs: { ...savedZone.attrs, name: `${zoneName}·已修改`, max_altitude_m: 150 },
    };
    const updated = await reviewer.areas.update(editedZone);
    check('PUT /api/zones/{id}/ 成功', () => assert.ok(updated));
    const afterUpdate = await reviewer.areas.listAll();
    const reread = afterUpdate.find(a => a.kind === 'zone' && a.serverId === createdZone.id);
    check('回读反映修改后的名称与高度', () => {
      assert.equal(reread.attrs.name, `${zoneName}·已修改`);
      assert.equal(reread.attrs.max_altitude_m, 150);
    });

    /* ---------- 5. 新增禁飞区（字段错位回归） ---------- */
    const noflyDraft = {
      kind: 'nofly', ring: sampleRing(0.05),
      attrs: {
        name: noflyName, category: 'airport', buffer_m: 800,
        is_active: true, description: '由 verify-closure.mjs 创建',
        legal_basis: '验证用依据', effective_from: '', effective_to: '',
      },
    };
    const noflyPayload = toServerPayload(noflyDraft);
    check('禁飞区请求体使用 remark，不含 description', () => {
      assert.equal(noflyPayload.remark, '由 verify-closure.mjs 创建');
      assert.ok(!('description' in noflyPayload));
    });
    check('禁飞区草稿通过 validateArea', () => assert.equal(validateArea(noflyDraft).ok, true));
    const createdNofly = await reviewer.areas.create(noflyDraft);
    created.push({ kind: 'nofly', id: createdNofly.id });
    check('POST /api/no-fly-zones/ 返回新 id', () => assert.ok(createdNofly.id > 0));

    const afterNofly = await reviewer.areas.listAll();
    const savedNofly = afterNofly.find(a => a.kind === 'nofly' && a.serverId === createdNofly.id);
    check('回读禁飞区 remark 映射回表单 description', () => {
      assert.ok(savedNofly);
      assert.equal(savedNofly.attrs.description, '由 verify-closure.mjs 创建');
    });
    check('回读禁飞区 buffer_m / category 一致', () => {
      assert.equal(savedNofly.attrs.buffer_m, 800);
      assert.equal(savedNofly.attrs.category, 'airport');
    });
    check('回读几何与提交一致（WGS84）', () => {
      assert.deepEqual(norm(savedNofly.ring), norm(noflyDraft.ring));
    });
    check('fromServerArea 可再序列化为完整请求体', () => {
      const p = toServerPayload(fromServerArea({
        id: 999, ...noflyPayload, boundary: toMultiPolygon(noflyDraft.ring),
      }, 'nofly'));
      assert.equal(p.remark, noflyPayload.remark);
      assert.deepEqual(firstRing(p.boundary), norm(noflyDraft.ring));
    });

    /* ---------- 6. 角色权限 ---------- */
    let permissionOk = false;
    const applicant = session();
    try {
      await applicant.auth.login(APPLICANT.username, APPLICANT.password);
      const applicantMe = await applicant.auth.me();
      check('申请者账号可登录且非内部预审员', () => assert.equal(applicantMe.is_reviewer, false));
      await applicant.areas.listAll();
      check('申请者可读取图层', () => { permissionOk = true; });
      let rejected = false;
      try {
        await applicant.areas.create({
          ...zoneDraft,
          attrs: { ...zoneDraft.attrs, code: `${zoneCode}-NO`, name: '越权测试' },
        });
      } catch (err) {
        rejected = err instanceof ApiError && err.status === 403;
      }
      check('申请者写入被 403 拒绝', () => assert.equal(rejected, true));
    } catch (err) {
      check('申请者权限链路', () => { throw err; });
    }
    check('权限链路未误伤图层读取', () => assert.equal(permissionOk, true));

    /* ---------- 7. token 刷新 ---------- */
    const oldAccess = reviewer.storage.getAccess();
    const refreshRes = await reviewer.client.post('/auth/token/refresh/',
      { refresh: reviewer.storage.getRefresh() }, { auth: false });
    check('真实 refresh 端点可换取新 access', () => assert.ok(refreshRes.access));

    /* ---------- 8. 清理并确认无残留 ---------- */
    for (const item of created) {
      await reviewer.areas.remove({ kind: item.kind, serverId: item.id });
    }
    const finalList = await reviewer.areas.listAll();
    check('DELETE 后新建记录不再出现', () => {
      // 两张表自增 id 各自独立，必须同时比对 kind 与 id，
      // 否则会把恰好同号的种子区域误判为未删除。
      assert.equal(finalList.some(a =>
        created.some(c => c.id === a.serverId && c.kind === a.kind)), false);
    });
    check('服务端图层数量回到初始值', () => {
      assert.equal(finalList.length, initial.length);
    });
    check('清理后原有的种子区域仍在', () => {
      assert.ok(finalList.some(a => a.attrs.code === 'ZONE-A'));
    });
  } catch (err) {
    fail += 1;
    failures.push(`未捕获异常：${err.stack || err.message}`);
    console.log(`\n[ERROR] 流程中断：${err.message}`);
  } finally {
    // 异常中断时也尽力清理，避免污染开发库
    for (const item of created) {
      try {
        await reviewer.areas.remove({ kind: item.kind, serverId: item.id });
      } catch { /* 可能已在上面删除过 */ }
    }
  }

  console.log(`\n结果：${pass} 通过 / ${fail} 失败`);
  if (failures.length) {
    console.log('失败明细：');
    failures.forEach(f => console.log(`  - ${f}`));
  }
  process.exitCode = fail ? 1 : 0;
}

main();
