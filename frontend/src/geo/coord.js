/**
 * 坐标系转换：GCJ-02 <-> WGS84。
 *
 * 高德地图（以及腾讯地图）取点为 GCJ-02；后端 PostGIS 只存 WGS84（EPSG:4326）。
 * 官方 Web 服务只提供 WGS84 -> GCJ-02 单向转换，反向用公开偏移算法迭代求解。
 *
 * 本模块为纯函数，可在浏览器与 Node 下直接运行（单测见 tests/coord.test.js）。
 */
const PI = 3.1415926535897932384626;
const AXIS = 6378245.0;
const EE = 0.00669342162296594323;

export const outOfChina = (lng, lat) =>
  (lng < 72.004 || lng > 137.8347 || lat < 0.8293 || lat > 55.8271);

function transformLat(x, y) {
  let r = -100 + 2 * x + 3 * y + 0.2 * y * y + 0.1 * x * y
    + 0.2 * Math.sqrt(Math.abs(x));
  r += (20 * Math.sin(6 * x * PI) + 20 * Math.sin(2 * x * PI)) * 2 / 3;
  r += (20 * Math.sin(y * PI) + 40 * Math.sin(y / 3 * PI)) * 2 / 3;
  r += (160 * Math.sin(y / 12 * PI) + 320 * Math.sin(y * PI / 30)) * 2 / 3;
  return r;
}

function transformLng(x, y) {
  let r = 300 + x + 2 * y + 0.1 * x * x + 0.1 * x * y
    + 0.1 * Math.sqrt(Math.abs(x));
  r += (20 * Math.sin(6 * x * PI) + 20 * Math.sin(2 * x * PI)) * 2 / 3;
  r += (20 * Math.sin(x * PI) + 40 * Math.sin(x / 3 * PI)) * 2 / 3;
  r += (150 * Math.sin(x / 12 * PI) + 300 * Math.sin(x / 30 * PI)) * 2 / 3;
  return r;
}

function delta(lng, lat) {
  let dLat = transformLat(lng - 105, lat - 35);
  let dLng = transformLng(lng - 105, lat - 35);
  const rad = lat / 180 * PI;
  const magic = 1 - EE * Math.sin(rad) * Math.sin(rad);
  const sqrtMagic = Math.sqrt(magic);
  dLat = (dLat * 180) / ((AXIS * (1 - EE)) / (magic * sqrtMagic) * PI);
  dLng = (dLng * 180) / (AXIS / sqrtMagic * Math.cos(rad) * PI);
  return [dLng, dLat];
}

/** WGS84 -> GCJ-02（地图展示用）。 */
export function wgs84ToGcj02(lng, lat) {
  if (outOfChina(lng, lat)) return [lng, lat];
  const [dl, dt] = delta(lng, lat);
  return [lng + dl, lat + dt];
}

/** GCJ-02 -> WGS84（落库用），6 次迭代收敛到约 1e-9 度。 */
export function gcj02ToWgs84(lng, lat) {
  if (outOfChina(lng, lat)) return [lng, lat];
  let wl = lng, wt = lat;
  for (let i = 0; i < 6; i++) {
    const [gl, gt] = wgs84ToGcj02(wl, wt);
    wl += lng - gl;
    wt += lat - gt;
  }
  return [wl, wt];
}

export const toWgs84Path = path => path.map(p => gcj02ToWgs84(p[0], p[1]));
export const toGcj02Path = path => path.map(p => wgs84ToGcj02(p[0], p[1]));
