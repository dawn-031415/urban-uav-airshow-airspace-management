import test from 'node:test';
import assert from 'node:assert/strict';
import {
  closeRing, toMultiPolygon, firstRing, ringAreaM2, validateRing,
  buildExportedPayload, parseExportedAreas,
} from '../src/geo/geometry.js';

const SQUARE = [[120.14, 30.24], [120.16, 30.24], [120.16, 30.26], [120.14, 30.26]];

test('closeRing 补齐闭合点并收敛精度', () => {
  const r = closeRing(SQUARE);
  assert.equal(r.length, 5);
  assert.deepEqual(r[0], r[r.length - 1]);
  assert.deepEqual(closeRing(r), r, '重复闭合不应再追加');
});

test('toMultiPolygon 输出后端可接收的 GeoJSON 结构', () => {
  const g = toMultiPolygon(SQUARE);
  assert.equal(g.type, 'MultiPolygon');
  assert.equal(g.coordinates.length, 1);
  assert.equal(g.coordinates[0].length, 1);
  assert.equal(g.coordinates[0][0].length, 5);
});

test('firstRing 从 MultiPolygon / Polygon / Feature 取回未闭合环', () => {
  const mp = toMultiPolygon(SQUARE);
  assert.deepEqual(firstRing(mp), SQUARE);
  assert.deepEqual(firstRing({ type: 'Polygon', coordinates: [closeRing(SQUARE)] }), SQUARE);
  assert.deepEqual(firstRing({ type: 'Feature', geometry: mp }), SQUARE);
  assert.deepEqual(firstRing(JSON.stringify(mp)), SQUARE);
});

test('面积计算量级正确（约 0.02° × 0.02° ≈ 4 km²）', () => {
  const km2 = ringAreaM2(SQUARE) / 1e6;
  assert.ok(km2 > 3.5 && km2 < 4.5, `实际 ${km2}`);
});

test('validateRing 拒绝非法几何', () => {
  assert.equal(validateRing([[120.1, 30.2], [120.2, 30.2]]).ok, false);
  assert.equal(validateRing([[120.1, 30.2], [120.2, 30.2], [999, 30.3]]).ok, false);
  assert.equal(validateRing([[120.1, 30.2], [120.1, 30.2], [120.1, 30.2]]).ok, false);
  assert.equal(validateRing(SQUARE).ok, true);
});

test('导出 -> 导入往返保持类别、属性与几何', () => {
  const areas = [
    { kind: 'zone', ring: SQUARE, attrs: { name: '演示区', code: 'ZONE-T1', zone_type: 'free' } },
    {
      kind: 'nofly',
      ring: SQUARE.map(([x, y]) => [x + 0.03, y + 0.03]),
      attrs: { name: '演示禁飞区', category: 'airport' },
    },
  ];
  const payload = buildExportedPayload(areas);
  assert.equal(payload.srid, 4326);
  assert.equal(payload.coordinate_system, 'WGS84');
  const parsed = parseExportedAreas(payload);
  assert.equal(parsed.length, 2);
  assert.equal(parsed[0].kind, 'zone');
  assert.equal(parsed[1].kind, 'nofly');
  assert.equal(parsed[0].attrs.code, 'ZONE-T1');
  // 导出时坐标收敛到 1e-7 度，浮点尾差应被规范化
  const expected = areas[1].ring.map(p => p.map(v => Math.round(v * 1e7) / 1e7));
  assert.deepEqual(parsed[1].ring, expected);
});

test('parseExportedAreas 拒绝格式不符的数据', () => {
  assert.throws(() => parseExportedAreas({ foo: 1 }), /格式不符/);
  assert.throws(() => parseExportedAreas([{ attributes: {} }]), /缺少 boundary/);
});
