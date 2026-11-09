/**
 * 几何工具：内部统一用「未闭合的 WGS84 顶点数组」表示单个面，
 * 只有生成 GeoJSON 请求体时才闭合成 MultiPolygon。
 *
 * 约定：ring = [[lng, lat], ...]，坐标一律 WGS84；GCJ-02 只存在于地图适配层。
 */
const R_EARTH = 6371008.8;
const PI = Math.PI;

export const round = (n, digits = 7) => {
  const f = 10 ** digits;
  return Math.round(n * f) / f;
};

/** 闭合环并保证首尾一致；同时把精度收敛到 1e-7 度（约 1 cm）。 */
export function closeRing(ring) {
  const r = ring.map(p => [round(p[0]), round(p[1])]);
  if (!r.length) return r;
  const first = r[0], last = r[r.length - 1];
  if (first[0] !== last[0] || first[1] !== last[1]) r.push([first[0], first[1]]);
  return r;
}

/** 单个面 -> GeoJSON MultiPolygon，后端 MultiPolygonField 直接接收。 */
export function toMultiPolygon(ring) {
  return { type: 'MultiPolygon', coordinates: [[closeRing(ring)]] };
}

/** 从后端返回的 GeoJSON / Feature 中取出第一个面的外环（未闭合）。 */
export function firstRing(boundary) {
  let geom = boundary;
  if (typeof geom === 'string') geom = JSON.parse(geom);
  if (geom?.type === 'Feature') geom = geom.geometry;
  if (!geom || !Array.isArray(geom.coordinates)) {
    throw new Error('无效的 GeoJSON 几何对象');
  }
  let ring;
  if (geom.type === 'MultiPolygon') ring = geom.coordinates?.[0]?.[0];
  else if (geom.type === 'Polygon') ring = geom.coordinates?.[0];
  if (!Array.isArray(ring)) throw new Error('几何对象缺少外环坐标');
  const pts = ring.map(p => [Number(p[0]), Number(p[1])]);
  // 去掉闭合末点，回到内部「未闭合」表示
  if (pts.length > 1) {
    const a = pts[0], b = pts[pts.length - 1];
    if (a[0] === b[0] && a[1] === b[1]) pts.pop();
  }
  return pts;
}

/** 球面近似面积，平方米。 */
export function ringAreaM2(ring) {
  let sum = 0;
  for (let i = 0; i < ring.length; i++) {
    const [l1, a1] = ring[i];
    const [l2, a2] = ring[(i + 1) % ring.length];
    sum += (l2 - l1) * PI / 180
      * (2 + Math.sin(a1 * PI / 180) + Math.sin(a2 * PI / 180));
  }
  return Math.abs(sum * R_EARTH * R_EARTH / 2);
}

export const formatAreaKm2 = ring => (ringAreaM2(ring) / 1e6).toFixed(3);

/** 提交前的几何校验，返回 { ok, reason }。 */
export function validateRing(ring) {
  if (!Array.isArray(ring) || ring.length < 3) {
    return { ok: false, reason: '至少需要 3 个顶点' };
  }
  for (const p of ring) {
    if (!Array.isArray(p) || p.length < 2
      || !Number.isFinite(p[0]) || !Number.isFinite(p[1])) {
      return { ok: false, reason: '存在非法坐标' };
    }
    const [lng, lat] = p;
    if (lng < -180 || lng > 180 || lat < -90 || lat > 90) {
      return { ok: false, reason: '经纬度超出范围' };
    }
  }
  if (ringAreaM2(ring) < 1) return { ok: false, reason: '面积过小或边界自相交' };
  return { ok: true, reason: '' };
}

/** 解析原型导出的 JSON（数组或 { areas: [...] }），转成统一区域对象。 */
export function parseExportedAreas(data) {
  const list = Array.isArray(data) ? data : data?.areas;
  if (!Array.isArray(list)) {
    throw new Error('JSON 格式不符：应为数组或含 areas 数组的对象');
  }
  return list.map((item, index) => {
    if (!item || !item.boundary) throw new Error(`第 ${index + 1} 项缺少 boundary`);
    const ring = firstRing(item.boundary);
    const check = validateRing(ring);
    if (!check.ok) throw new Error(`第 ${index + 1} 项几何无效：${check.reason}`);
    return {
      kind: String(item.model || '').includes('NoFlyZone') ? 'nofly' : 'zone',
      ring,
      attrs: item.attributes || {},
    };
  });
}

/** 导出为原型兼容的 WGS84 结构，便于复核与迁移。 */
export function buildExportedPayload(areas) {
  return {
    srid: 4326,
    coordinate_system: 'WGS84',
    note: '由区域登记工作台导出，供后端 MultiPolygonField(srid=4326) 使用',
    generated_at: new Date().toISOString(),
    areas: areas.map(a => ({
      model: a.kind === 'nofly' ? 'airspace.NoFlyZone' : 'airspace.AirspaceZone',
      attributes: a.attrs,
      boundary: toMultiPolygon(a.ring),
    })),
  };
}
