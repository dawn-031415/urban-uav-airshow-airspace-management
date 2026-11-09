import test from 'node:test';
import assert from 'node:assert/strict';
import {
  wgs84ToGcj02, gcj02ToWgs84, outOfChina, toWgs84Path, toGcj02Path,
} from '../src/geo/coord.js';

test('境内坐标 GCJ-02 -> WGS84 往返误差小于 1e-6 度', () => {
  const [lng, lat] = [116.3912, 39.9075];
  const gcj = wgs84ToGcj02(lng, lat);
  const back = gcj02ToWgs84(gcj[0], gcj[1]);
  assert.ok(Math.abs(back[0] - lng) < 1e-6, `经度误差 ${back[0] - lng}`);
  assert.ok(Math.abs(back[1] - lat) < 1e-6, `纬度误差 ${back[1] - lat}`);
});

test('多个城市点都能收敛', () => {
  const points = [[120.15, 30.25], [121.4737, 31.2304], [113.2644, 23.1291]];
  for (const [lng, lat] of points) {
    const [gl, gt] = wgs84ToGcj02(lng, lat);
    const [wl, wt] = gcj02ToWgs84(gl, gt);
    assert.ok(Math.abs(wl - lng) < 1e-6);
    assert.ok(Math.abs(wt - lat) < 1e-6);
  }
});

test('境外坐标不做偏移', () => {
  assert.equal(outOfChina(-73.9, 40.7), true);
  assert.deepEqual(wgs84ToGcj02(-73.9, 40.7), [-73.9, 40.7]);
  assert.deepEqual(gcj02ToWgs84(-73.9, 40.7), [-73.9, 40.7]);
});

test('路径批量转换与单点一致', () => {
  const path = [[120.15, 30.25], [120.16, 30.26], [120.17, 30.24]];
  const gcj = toGcj02Path(path);
  assert.equal(gcj.length, 3);
  const back = toWgs84Path(gcj);
  back.forEach((p, i) => {
    assert.ok(Math.abs(p[0] - path[i][0]) < 1e-6);
    assert.ok(Math.abs(p[1] - path[i][1]) < 1e-6);
  });
});
