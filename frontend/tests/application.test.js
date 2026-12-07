/**
 * 主业务流程 API 层单测：表单模型、载荷转换、冲突归一化与动作可用性。
 * 纯函数，不依赖后端与 DOM。
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import {
  STATUS, STATUS_META, FLOW_STEPS, defaultApplicationForm, defaultRing,
  shrinkRing, parseRingInput, toApplicationPayload, fromServerApplication,
  validateApplicationForm, normalizeConflicts, conflictFromError,
  availableActions, applicationSummary, formatBytes, formatArea,
} from '../src/api/applications.js';

const now = new Date('2026-11-09T10:00:00+08:00');
const baseForm = () => defaultApplicationForm({ now, center: [120.15, 30.25] });

function filled(extra = {}) {
  return {
    ...baseForm(),
    title: '滨江之夜灯光表演',
    drones: [{ model_name: 'M300', quantity: 8, operator_name: '张三' }],
    ...extra,
  };
}

test('默认表单：3 天后起飞、2 小时窗口、合法矩形环', () => {
  const f = baseForm();
  assert.equal(f.startLocal, '2026-11-12T10:00');
  assert.equal(f.endLocal, '2026-11-12T12:00');
  assert.equal(f.ring.length, 4);
  assert.ok(validateApplicationForm(filled()).ok);
  assert.match(f.startLocal, /^2026-11-12/);
});

test('defaultRing：围绕中心生成未闭合的 WGS84 顶点环', () => {
  const ring = defaultRing([100, 20], 0.01);
  assert.deepEqual(ring, [[99.99, 19.99], [100.01, 19.99], [100.01, 20.01], [99.99, 20.01]]);
  assert.equal(ring.length, 4);   // 未闭合
});

test('shrinkRing：向质心收缩且顶点数不变', () => {
  const ring = [[0, 0], [10, 0], [10, 10], [0, 10]];
  assert.deepEqual(shrinkRing(ring, 0.5), [[2.5, 2.5], [7.5, 2.5], [7.5, 7.5], [2.5, 7.5]]);
  assert.deepEqual(shrinkRing(ring, 1), ring);
  assert.deepEqual(shrinkRing([], 0.5), []);
});

test('parseRingInput：顶点数组 / GeoJSON MultiPolygon / 导出结构', () => {
  const ring = [[120.1, 30.2], [120.2, 30.2], [120.2, 30.3]];
  assert.deepEqual(parseRingInput(JSON.stringify(ring)), ring);
  assert.deepEqual(parseRingInput(JSON.stringify({
    type: 'MultiPolygon', coordinates: [[[...ring, ring[0]]]],
  })), ring);
  assert.deepEqual(parseRingInput(JSON.stringify({
    areas: [{ boundary: { type: 'Polygon', coordinates: [[...ring, ring[0]]] } }],
  })), ring);
  // 闭合末点自动去掉
  assert.deepEqual(parseRingInput(JSON.stringify([...ring, ring[0]])), ring);
});

test('parseRingInput：非法输入给出可读错误', () => {
  assert.throws(() => parseRingInput(''), /内容为空/);
  assert.throws(() => parseRingInput('not json'), /不是合法 JSON/);
  assert.throws(() => parseRingInput('{"foo":1}'), /缺少 coordinates/);
  assert.throws(() => parseRingInput('[[1,"x"]]'), /非法坐标/);
});

test('toApplicationPayload：字段映射与 GeoJSON 闭合', () => {
  const p = toApplicationPayload(filled());
  assert.equal(p.title, '滨江之夜灯光表演');
  assert.equal(p.purpose, 'performance');
  assert.equal(p.max_altitude_m, 100);
  assert.equal(p.drone_total, 8);
  assert.equal(p.flight_area.type, 'MultiPolygon');
  const outer = p.flight_area.coordinates[0][0];
  assert.equal(outer.length, 5);                       // 闭合后 5 点
  assert.deepEqual(outer[0], outer[outer.length - 1]);
  assert.ok(p.start_time.endsWith('Z'));
  assert.equal(p.drones.length, 1);
  assert.equal(p.drones[0].operator_name, '张三');
  assert.ok(!('status' in p));                        // 状态只能由状态机改
  assert.ok(!('application_no' in p));
});

test('toApplicationPayload：空机型行被过滤', () => {
  const p = toApplicationPayload(filled({
    drones: [{ model_name: '', quantity: 0, operator_name: '' },
      { model_name: 'M300', quantity: 2, operator_name: '李四' }],
  }));
  assert.equal(p.drones.length, 1);
  assert.equal(p.drones[0].quantity, 2);
});

test('fromServerApplication：后端详情往返还原表单', () => {
  const server = {
    title: '测试表演', purpose: 'training', description: '说明',
    start_time: '2026-11-13T02:00:00Z', end_time: '2026-11-13T04:00:00Z',
    max_altitude_m: 90, drone_total: 4,
    flight_area: { type: 'MultiPolygon', coordinates: [[[
      [120.1, 30.2], [120.2, 30.2], [120.2, 30.3], [120.1, 30.2],
    ]]] },
    drones: [{ model_name: 'M30', quantity: 4, operator_name: '王五' }],
  };
  const f = fromServerApplication(server);
  assert.equal(f.title, '测试表演');
  assert.equal(f.ring.length, 3);
  assert.equal(f.maxAltitudeM, 90);
  assert.equal(f.drones[0].model_name, 'M30');
  assert.ok(f.startLocal.startsWith('2026-11-13T'));
  const p = toApplicationPayload(f);
  assert.equal(p.max_altitude_m, 90);
  assert.equal(p.flight_area.coordinates[0][0].length, 4);
});

test('validateApplicationForm：必填与业务规则逐项拦截', () => {
  assert.equal(validateApplicationForm(filled({ title: '  ' })).field, 'appTitle');
  assert.equal(validateApplicationForm(filled({ endLocal: '2026-11-12T09:00' })).field, 'appEnd');
  assert.equal(validateApplicationForm(filled({ maxAltitudeM: 0 })).field, 'appAltitude');
  assert.equal(validateApplicationForm(filled({ droneTotal: 0 })).field, 'appDroneTotal');
  assert.equal(validateApplicationForm(filled({ ring: [[1, 2], [2, 3]] })).field, 'appRing');
  assert.equal(validateApplicationForm(filled({
    drones: [{ model_name: '', operator_name: '张三', quantity: 1 }],
  })).field, 'appDrones');
});

test('validateApplicationForm：C-08 属于提示级冲突，不硬阻断', () => {
  const r = validateApplicationForm(filled({ endLocal: '2026-11-12T18:00' }));
  assert.equal(r.ok, true);
  assert.ok(r.warnings.some(w => w.includes('4 小时')));
  const r2 = validateApplicationForm(filled({ startLocal: '2026-11-09T12:00' }));
  assert.equal(r2.ok, true);
  assert.ok(r2.warnings.some(w => w.includes('24 小时')));
});

test('normalizeConflicts：分级统计与规则名称翻译', () => {
  const raw = {
    level: 'blocking', blocked: true, checked_at: '2026-11-09T10:00:00Z',
    rule_version: 'v1',
    items: [
      { code: 'C-01', level: 'blocking', message: '与禁飞区重叠', ref_name: '演示机场' },
      { code: 'C-08', level: 'warning', message: '距起飞不足 24 小时', ref_name: '' },
    ],
  };
  const c = normalizeConflicts(raw);
  assert.equal(c.level, 'blocking');
  assert.equal(c.blocking.length, 1);
  assert.equal(c.warning.length, 1);
  assert.equal(c.items[0].ruleName, '禁飞区重叠');
  assert.equal(c.ruleVersion, 'v1');
  assert.equal(normalizeConflicts({ detail: raw }).level, 'blocking');
  assert.equal(normalizeConflicts(null), null);
  assert.equal(normalizeConflicts({ level: 'none', items: [] }).level, 'none');
});

test('conflictFromError：只解析 409 的阻断明细', () => {
  const payload = { detail: { level: 'blocking', items: [
    { code: 'C-05', level: 'blocking', message: '超出可飞空域' },
  ] } };
  assert.equal(conflictFromError({ status: 409, payload }).blocking.length, 1);
  assert.equal(conflictFromError({ status: 400, payload }), null);
  assert.equal(conflictFromError({ status: 409, payload: { detail: '非法状态迁移' } }), null);
});

test('availableActions：申请者 / 内部预审员 / 状态矩阵', () => {
  const applicant = { id: 1, is_reviewer: false, is_admin: false };
  const reviewer = { id: 2, is_reviewer: true, is_admin: false };
  const draft = { id: 9, status: STATUS.DRAFT, applicant_info: { id: 1 } };
  const submitted = { ...draft, status: STATUS.SUBMITTED };
  const rejected = { ...draft, status: STATUS.REJECTED };

  const a1 = availableActions(draft, applicant);
  assert.equal(a1.canEdit, true);
  assert.equal(a1.canSubmit, true);
  assert.equal(a1.canReview, false);

  assert.equal(availableActions(draft, reviewer).canEdit, false);
  assert.equal(availableActions(submitted, reviewer).canReview, true);
  assert.equal(availableActions(submitted, applicant).canCancel, true);
  assert.equal(availableActions(submitted, applicant).canReview, false);
  assert.equal(availableActions(rejected, applicant).canRevise, true);
  assert.equal(availableActions(rejected, reviewer).canRevise, false);
  assert.equal(availableActions(submitted, { id: 3, is_admin: true }).canReview, true);
});

test('applicationSummary / formatBytes / formatArea / 元数据完整', () => {
  const s = applicationSummary({
    id: 3, title: '演示', status: STATUS.SUBMITTED,
    application_no: 'FA202611090001', purpose_display: '商业表演',
    start_time: '2026-11-13T02:00:00Z', end_time: '2026-11-13T04:00:00Z',
    applicant_info: { real_name: '张三' }, conflict_level: 'none',
  });
  assert.equal(s.statusLabel, '待预审');
  assert.equal(s.no, 'FA202611090001');
  assert.equal(s.tone, 'blue');
  assert.ok(s.window.includes('→'));
  assert.equal(applicationSummary({ status: STATUS.DRAFT }).no, '草稿 · 无申报编号');
  assert.equal(formatBytes(512), '512 B');
  assert.equal(formatBytes(2048), '2.0 KB');
  assert.equal(formatArea([]), '—');
  assert.equal(FLOW_STEPS.length, 5);
  assert.equal(STATUS_META.approved.step, 5);
});
