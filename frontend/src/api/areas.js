/**
 * 空域分区 / 禁飞区的载荷转换与服务端读写。
 *
 * 表单统一用 `description` 表示「说明 / 备注」；提交禁飞区时映射到后端
 * 实际字段 `remark`（旧原型直接发 description，会被 DRF 忽略）。
 * 这也是原型迁入工程时需要修正的字段错位。
 */
import { firstRing, toMultiPolygon, validateRing } from '../geo/geometry.js';

export const ZONE_PATH = '/zones/';
export const NOFLY_PATH = '/no-fly-zones/';

const endpoint = kind => (kind === 'nofly' ? NOFLY_PATH : ZONE_PATH);
const str = v => (v == null ? '' : String(v).trim());
const num = (v, fallback = 0) => {
  const n = Number(v);
  return Number.isFinite(n) ? n : fallback;
};

/** datetime-local / ISO -> 后端可接受的 ISO8601（带时区）。 */
export function toIso(value) {
  if (!value) return '';
  if (/[zZ]$|[+-]\d{2}:\d{2}$/.test(value)) return value;
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? '' : d.toISOString();
}

/** 后端 UTC ISO -> <input type="datetime-local"> 的本地值。 */
export function toLocalInput(value) {
  if (!value) return '';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return '';
  const p = n => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
    + `T${p(d.getHours())}:${p(d.getMinutes())}`;
}

/** 区域对象 -> 后端请求体。area = { kind, ring(WGS84), attrs } */
export function toServerPayload(area) {
  const a = area.attrs || {};
  const boundary = toMultiPolygon(area.ring);
  if (area.kind === 'nofly') {
    const payload = {
      name: str(a.name),
      category: str(a.category) || 'other',
      boundary,
      buffer_m: num(a.buffer_m, 0),
      is_active: a.is_active !== false,
      remark: str(a.description ?? a.remark),
      legal_basis: str(a.legal_basis),
    };
    const from = toIso(a.effective_from);
    const to = toIso(a.effective_to);
    if (from) payload.effective_from = from;
    if (to) payload.effective_to = to;
    return payload;
  }
  return {
    code: str(a.code),
    name: str(a.name),
    zone_type: str(a.zone_type) || 'free',
    boundary,
    min_altitude_m: num(a.min_altitude_m, 0),
    max_altitude_m: num(a.max_altitude_m, 120),
    is_active: a.is_active !== false,
    description: str(a.description ?? a.remark),
  };
}

/** 后端对象 -> 前端统一区域对象（标记 serverId，表示已落库）。 */
export function fromServerArea(obj, kind) {
  const base = {
    key: `s-${kind}-${obj.id}`,
    kind,
    serverId: obj.id,
    ring: firstRing(obj.boundary),
    attrs: {
      name: obj.name || '',
      is_active: obj.is_active !== false,
      description: kind === 'nofly' ? (obj.remark || '') : (obj.description || ''),
    },
  };
  if (kind === 'nofly') {
    Object.assign(base.attrs, {
      category: obj.category || 'other',
      buffer_m: obj.buffer_m ?? 0,
      legal_basis: obj.legal_basis || '',
      effective_from: toLocalInput(obj.effective_from),
      effective_to: toLocalInput(obj.effective_to),
    });
  } else {
    Object.assign(base.attrs, {
      code: obj.code || '',
      zone_type: obj.zone_type || 'free',
      min_altitude_m: obj.min_altitude_m ?? 0,
      max_altitude_m: obj.max_altitude_m ?? 120,
    });
  }
  return base;
}

/** 提交前校验（几何 + 业务必填），返回 { ok, reason }。 */
export function validateArea(area) {
  if (!area || !['zone', 'nofly'].includes(area.kind)) {
    return { ok: false, reason: '请选择登记类别' };
  }
  const geo = validateRing(area.ring);
  if (!geo.ok) return geo;
  const a = area.attrs || {};
  if (!str(a.name)) return { ok: false, reason: '名称必填' };
  if (area.kind === 'zone') {
    if (!str(a.code)) return { ok: false, reason: '分区编号 code 必填且唯一' };
    const lo = num(a.min_altitude_m, 0), hi = num(a.max_altitude_m, 0);
    if (hi <= 0) return { ok: false, reason: '最高真高必须大于 0' };
    if (hi < lo) return { ok: false, reason: '最高真高不能低于最低真高' };
  } else if (!str(a.category)) {
    return { ok: false, reason: '禁飞区类别必填' };
  }
  return { ok: true, reason: '' };
}

/** 把分页 next 的绝对 URL 归一化成相对 baseUrl 的路径。 */
export function normalizeNext(next, baseUrl) {
  if (!next) return null;
  try {
    const u = new URL(next, 'http://proxy.invalid');
    let basePath;
    try { basePath = new URL(baseUrl, 'http://proxy.invalid').pathname; }
    catch { basePath = baseUrl; }
    let p = u.pathname + u.search;
    if (basePath && basePath !== '/' && p.startsWith(basePath)) {
      p = p.slice(basePath.length);
    }
    return p || null;
  } catch {
    return next;
  }
}

/** 跟随 DRF 分页 next 拉取全部结果；申请单视图复用同一实现。 */
export async function listPaged(client, path, baseUrl) {
  const out = [];
  let url = path;
  let guard = 0;
  while (url && guard++ < 50) {
    const data = await client.get(url);
    if (Array.isArray(data)) { out.push(...data); break; }
    out.push(...(data?.results || []));
    url = normalizeNext(data?.next, baseUrl);
  }
  return out;
}

/** 依赖注入的 API 服务，浏览器与 Node 闭环脚本共用。 */
export function createAreaService(client, baseUrl = '/api') {
  return {
    async listAll() {
      const [zones, nofly] = await Promise.all([
        listPaged(client, ZONE_PATH, baseUrl),
        listPaged(client, NOFLY_PATH, baseUrl),
      ]);
      return [
        ...zones.map(o => fromServerArea(o, 'zone')),
        ...nofly.map(o => fromServerArea(o, 'nofly')),
      ];
    },
    create(area) { return client.post(endpoint(area.kind), toServerPayload(area)); },
    update(area) {
      return client.put(`${endpoint(area.kind)}${area.serverId}/`,
        toServerPayload(area));
    },
    remove(area) { return client.del(`${endpoint(area.kind)}${area.serverId}/`); },
    pathFor: endpoint,
  };
}
