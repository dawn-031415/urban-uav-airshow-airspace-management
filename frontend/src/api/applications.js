/**
 * 飞行申请主业务流程：表单模型、载荷转换、状态机展示规则与 REST 服务。
 *
 * 这一层刻意不依赖 DOM，浏览器、node:test 单测与 jsdom 流程验证共用同一份实现。
 * 后端字段与状态定义见 backend/applications/models.py、services/transition.py。
 */
import {
  listPaged, toIso, toLocalInput,
} from './areas.js';
import {
  firstRing, toMultiPolygon, validateRing, ringAreaM2, round,
} from '../geo/geometry.js';

export const STATUS = Object.freeze({
  DRAFT: 'draft',
  SUBMITTED: 'submitted',
  APPROVED: 'approved',
  REJECTED: 'rejected',
  RETURNED: 'returned',
  CANCELLED: 'cancelled',
  EXPIRED: 'expired',
});

export const STATUS_META = Object.freeze({
  draft: { label: '草稿', tone: 'slate', step: 1, hint: '补充申请信息后保存草稿，随时可修改' },
  submitted: { label: '待预审', tone: 'blue', step: 4, hint: '已生成申报编号，等待内部预审员预审' },
  approved: { label: '预审通过', tone: 'green', step: 5, hint: '申请已通过，请按预审意见组织飞行' },
  rejected: { label: '退回补正', tone: 'red', step: 5, hint: '可退回草稿修改后重新提交' },
  returned: { label: '退回补充', tone: 'amber', step: 3, hint: '按预审意见补充材料后退回草稿重新提交' },
  cancelled: { label: '已取消', tone: 'slate', step: 5, hint: '申请已由申请人取消' },
  expired: { label: '已过期', tone: 'slate', step: 5, hint: '申请已过期归档' },
});

/** 主业务流程步骤条（与状态机的合法迁移一一对应）。 */
export const FLOW_STEPS = Object.freeze([
  { key: 'draft', no: '01', label: '填写草稿', desc: '申请信息 / 飞行区域 / 机型' },
  { key: 'precheck', no: '02', label: '合规预检', desc: 'C-01~C-08 + CMP-* 规则判定' },
  { key: 'submit', no: '03', label: '提交申报', desc: '生成申报编号与冲突快照' },
  { key: 'review', no: '04', label: '内部预审', desc: '意见必填、全程留痕' },
  { key: 'result', no: '05', label: '结果归档', desc: '预审通过 / 退回补正 / 退回修改' },
]);

export const PURPOSES = Object.freeze([
  { value: 'performance', label: '商业表演' },
  { value: 'publicity', label: '公益宣传' },
  { value: 'training', label: '训练' },
  { value: 'other', label: '其他' },
]);

export const ATTACHMENT_CATEGORIES = Object.freeze([
  { value: 'plan', label: '飞行计划书' },
  { value: 'license', label: '执照' },
  { value: 'pilot_license', label: '飞行员资格证' },
  { value: 'uav_license', label: '无人机适航证明' },
  { value: 'insurance', label: '保险' },
  { value: 'other', label: '其他' },
]);

/** 申报要素自检项（后端 DECLARATION_FIELDS 一一对应，均为选填、只 WARN）。 */
export const DECLARATION_FIELDS = Object.freeze([
  { key: 'takeoffSite', server: 'takeoff_site', label: '起降场地' },
  { key: 'commContact', server: 'comm_contact', label: '通信联络' },
  { key: 'freqBand', server: 'freq_band', label: '频率带宽' },
  { key: 'surveillance', server: 'surveillance', label: '监视保障' },
  { key: 'emergencyPlan', server: 'emergency_plan', label: '应急处置' },
  { key: 'specialSupport', server: 'special_support', label: '特殊保障' },
]);

/** 统一三类 WARN 提示的展示模型；level 只透传，不复制规则判定。 */
export function normalizeHint(raw) {
  const h = raw || {};
  return {
    code: h.code || '',
    level: String(h.level || 'INFO').toUpperCase(),
    message: String(h.message || ''),
    missingFields: Array.isArray(h.missing_fields) ? h.missing_fields : [],
    filledCount: Number(h.filled_count) || 0,
    attachmentCount: Number(h.attachment_count) || 0,
    confirmed: Boolean(h.confirmed),
  };
}

/** 规则编码 -> 业务名称，用于把预检明细翻译成可阅读的判定依据。 */
export const RULE_NAMES = Object.freeze({
  'C-01': '禁飞区重叠',
  'C-02': '时段与空间双重重叠',
  'C-03': '时段重叠',
  'C-04': '空间重叠',
  'C-05': '超出可飞空域',
  'C-06': '高度超限',
  'C-07': '禁飞区缓冲区',
  'C-08': '申报时限 / 时段长度',
});

const str = v => (v == null ? '' : String(v).trim());
const num = (v, fallback = 0) => {
  const n = Number(v);
  return Number.isFinite(n) ? n : fallback;
};
const pad = n => String(n).padStart(2, '0');

export function localInputOf(date) {
  const d = date instanceof Date ? date : new Date(date);
  if (Number.isNaN(d.getTime())) return '';
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
    + `T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/** 围绕中心点生成演示用矩形环（未闭合 WGS84 顶点）。 */
export function defaultRing(center = [120.15, 30.25], half = 0.004) {
  const [lng, lat] = center;
  return [
    [round(lng - half), round(lat - half)],
    [round(lng + half), round(lat - half)],
    [round(lng + half), round(lat + half)],
    [round(lng - half), round(lat + half)],
  ];
}

/**
 * 解析「文本坐标」输入框：支持 WGS84 顶点数组、GeoJSON Polygon / MultiPolygon、
 * Feature，以及区域登记工作台导出的 { areas: [...] } 结构。
 * 统一返回未闭合的顶点环。
 */
export function parseRingInput(text) {
  const raw = String(text ?? '').trim();
  if (!raw) throw new Error('内容为空');
  let data;
  try { data = JSON.parse(raw); }
  catch { throw new Error('不是合法 JSON'); }

  if (data && typeof data === 'object' && !Array.isArray(data)) {
    if (data.coordinates) return firstRing(data);
    if (data.geometry?.coordinates) return firstRing(data.geometry);
    if (Array.isArray(data.areas) && data.areas[0]?.boundary) {
      return firstRing(data.areas[0].boundary);
    }
    throw new Error('GeoJSON 对象缺少 coordinates');
  }
  if (!Array.isArray(data)) throw new Error('应为顶点数组或 GeoJSON 对象');

  let arr = data;
  // Polygon 的 coordinates 形如 [[[lng,lat], ...]]，多剥一层
  if (arr.length && Array.isArray(arr[0]) && Array.isArray(arr[0][0])) arr = arr[0];
  const ring = arr.map((p, i) => {
    if (!Array.isArray(p) || p.length < 2) throw new Error(`第 ${i + 1} 项不是 [经度, 纬度]`);
    return [Number(p[0]), Number(p[1])];
  });
  if (!ring.every(p => Number.isFinite(p[0]) && Number.isFinite(p[1]))) {
    throw new Error('存在非法坐标');
  }
  if (ring.length > 1) {
    const a = ring[0], b = ring[ring.length - 1];
    if (a[0] === b[0] && a[1] === b[1]) ring.pop();
  }
  return ring;
}

/** 把顶点环向质心收缩，便于「套用空域边界」时避开边界线与缓冲区。 */
export function shrinkRing(ring, factor = 0.6) {
  if (!Array.isArray(ring) || ring.length < 3) return [];
  const k = Math.min(Math.max(Number(factor) || 0, 0.05), 1);
  const cx = ring.reduce((s, p) => s + p[0], 0) / ring.length;
  const cy = ring.reduce((s, p) => s + p[1], 0) / ring.length;
  return ring.map(p => [round(cx + (p[0] - cx) * k), round(cy + (p[1] - cy) * k)]);
}

/** 新建申请的本地表单初值（时间默认 3 天后、时长 2 小时，避开 C-08 提示）。 */
export function defaultApplicationForm({ now = new Date(), center } = {}) {
  const start = new Date(now.getTime() + 3 * 24 * 3600 * 1000);
  start.setMinutes(0, 0, 0);
  const end = new Date(start.getTime() + 2 * 3600 * 1000);
  return {
    title: '',
    purpose: 'performance',
    description: '',
    startLocal: localInputOf(start),
    endLocal: localInputOf(end),
    maxAltitudeM: 100,
    droneTotal: 8,
    expectedAudience: 0,
    isNight: false,
    ring: defaultRing(center),
    drones: [{ model_name: '', quantity: 8, operator_name: '', operator_license_no: '', operator_phone: '', remark: '' }],
    takeoffSite: '', commContact: '', freqBand: '',
    surveillance: '', emergencyPlan: '', specialSupport: '',
    groundSafetyConfirmed: false,
  };
}

/** 表单模型 -> POST / PUT 请求体。几何统一输出 WGS84 MultiPolygon。 */
export function toApplicationPayload(form) {
  const f = form || {};
  const drones = (Array.isArray(f.drones) ? f.drones : [])
    .filter(d => str(d.model_name) || str(d.operator_name))
    .map(d => ({
      model_name: str(d.model_name),
      quantity: num(d.quantity, 1),
      ...(str(d.max_takeoff_weight_g) ? { max_takeoff_weight_g: num(d.max_takeoff_weight_g, 0) } : {}),
      operator_name: str(d.operator_name),
      operator_license_no: str(d.operator_license_no),
      operator_phone: str(d.operator_phone),
      remark: str(d.remark),
    }));
  return {
    title: str(f.title),
    purpose: str(f.purpose) || 'performance',
    description: str(f.description),
    start_time: toIso(f.startLocal),
    end_time: toIso(f.endLocal),
    max_altitude_m: num(f.maxAltitudeM, 0),
    drone_total: num(f.droneTotal, 0),
    expected_audience: num(f.expectedAudience, 0),
    is_night: Boolean(f.isNight),
    flight_area: toMultiPolygon(f.ring || []),
    drones,
    ...Object.fromEntries(DECLARATION_FIELDS.map(({ key, server }) => [server, str(f[key])])),
    ground_safety_confirmed: Boolean(f.groundSafetyConfirmed),
  };
}

/** 后端详情 -> 表单模型（保留原始对象供状态 / 记录展示）。 */
export function fromServerApplication(obj) {
  const o = obj || {};
  let ring = [];
  try { ring = o.flight_area ? firstRing(o.flight_area) : []; }
  catch { ring = []; }
  return {
    title: o.title || '',
    purpose: o.purpose || 'performance',
    description: o.description || '',
    startLocal: toLocalInput(o.start_time),
    endLocal: toLocalInput(o.end_time),
    maxAltitudeM: o.max_altitude_m ?? 0,
    droneTotal: o.drone_total ?? 0,
    expectedAudience: o.expected_audience ?? 0,
    isNight: Boolean(o.is_night),
    ring,
    drones: (o.drones || []).map(d => ({
      model_name: d.model_name || '',
      quantity: d.quantity ?? 1,
      max_takeoff_weight_g: d.max_takeoff_weight_g ?? '',
      operator_name: d.operator_name || '',
      operator_license_no: d.operator_license_no || '',
      operator_phone: d.operator_phone || '',
      remark: d.remark || '',
    })),
    ...Object.fromEntries(DECLARATION_FIELDS.map(({ key, server }) => [key, o[server] || ''])),
    groundSafetyConfirmed: Boolean(o.ground_safety_confirmed),
    attachments: Array.isArray(o.attachments) ? o.attachments : [],
    hints: {
      deadline: o.deadline_hint || null,
      jurisdiction: o.jurisdiction_hint || null,
      declaration: o.declaration_hint || null,
      groundSafety: o.ground_safety_hint || null,
      attachment: o.attachment_hint || null,
    },
  };
}

/** 提交前的前端校验；返回 { ok, reason, field }，字段用于聚焦定位。 */
export function validateApplicationForm(form) {
  const f = form || {};
  if (!str(f.title)) return { ok: false, field: 'appTitle', reason: '表演名称必填' };
  if (!f.startLocal || !f.endLocal) return { ok: false, field: 'appStart', reason: '起飞与结束时间必填' };
  const start = new Date(f.startLocal).getTime();
  const end = new Date(f.endLocal).getTime();
  if (!Number.isFinite(start) || !Number.isFinite(end)) {
    return { ok: false, field: 'appStart', reason: '时间格式不正确' };
  }
  if (end <= start) return { ok: false, field: 'appEnd', reason: '结束时间必须晚于起飞时间' };
  if (num(f.maxAltitudeM, 0) <= 0) {
    return { ok: false, field: 'appAltitude', reason: '最高真高必须大于 0 米' };
  }
  if (num(f.droneTotal, 0) <= 0) {
    return { ok: false, field: 'appDroneTotal', reason: '无人机总架数必须大于 0' };
  }
  const geo = validateRing(f.ring);
  if (!geo.ok) return { ok: false, field: 'appRing', reason: `飞行区域无效：${geo.reason}` };
  const activeDrones = (f.drones || []).filter(d => str(d.model_name) || str(d.operator_name));
  for (const [i, d] of (f.drones || []).entries()) {
    if (!str(d.model_name) && !str(d.operator_name)) continue;
    if (!str(d.model_name)) return { ok: false, field: 'appDrones', reason: `第 ${i + 1} 行机型必填` };
    if (!str(d.operator_name)) return { ok: false, field: 'appDrones', reason: `第 ${i + 1} 行操作员必填` };
    if (num(d.quantity, 0) <= 0) return { ok: false, field: 'appDrones', reason: `第 ${i + 1} 行架数必须大于 0` };
  }
  // FR-031：手填总架数必须与各行合计一致（与后端 400 校验同口径）。
  const droneSum = activeDrones.reduce((total, d) => total + num(d.quantity, 0), 0);
  if (activeDrones.length && droneSum !== num(f.droneTotal, 0)) {
    return {
      ok: false, field: 'apDroneTotal',
      reason: `各行合计 ${droneSum} 与总架数 ${num(f.droneTotal, 0)} 不一致`,
    };
  }
  // 与后端保持一致：C-08 的申报时限 / 时段长度只是提示级冲突，不在这里硬阻断。
  const warnings = [];
  if (start - Date.now() < 24 * 3600 * 1000) {
    warnings.push('距起飞不足 24 小时，预检会给出 C-08 提示');
  }
  if (end - start > 4 * 3600 * 1000) {
    warnings.push('单次飞行时段超过 4 小时，预检会给出 C-08 提示');
  }
  return { ok: true, field: '', reason: '', warnings };
}

/**
 * 归一化冲突检测结果。
 * 预检接口直接返回 payload；提交被阻断时 DRF 把它包在 detail 里。
 */
export function normalizeConflicts(raw) {
  const data = raw?.detail && typeof raw.detail === 'object' ? raw.detail : raw;
  if (!data || typeof data !== 'object' || !Array.isArray(data.items)) return null;
  const items = data.items.map(it => ({
    code: str(it.code) || '—',
    level: it.level === 'blocking' ? 'blocking' : 'warning',
    message: str(it.message),
    ruleName: RULE_NAMES[str(it.code)] || '规则检测',
    refName: str(it.ref_name),
  }));
  const blocking = items.filter(i => i.level === 'blocking');
  const warning = items.filter(i => i.level === 'warning');
  return {
    level: data.level || (blocking.length ? 'blocking' : warning.length ? 'warning' : 'none'),
    blocked: Boolean(data.blocked) || blocking.length > 0,
    items, blocking, warning,
    checkedAt: data.checked_at || '',
    ruleVersion: data.rule_version || 'v1',
  };
}

/** 从 ApiError 中取出 409 冲突明细（阻断级提交失败时前端直接展示判定依据）。 */
export function conflictFromError(err) {
  if (!err || err.status !== 409) return null;
  return normalizeConflicts(err.payload);
}

/** 风险等级 -> 展示文案 / 色调。 */
export const RISK_META = Object.freeze({
  unrated: { label: '未评级', tone: 'slate' },
  low: { label: '低', tone: 'green' },
  medium: { label: '中', tone: 'amber' },
  high: { label: '高', tone: 'red' },
  critical: { label: '极高', tone: 'red' },
});

/** 合规预审结论级别 -> 色调 / 文案（pass/warn/block）。 */
export const FINDING_TONE = Object.freeze({ pass: 'green', warn: 'amber', block: 'red' });
export const FINDING_LABEL = Object.freeze({ pass: '通过', warn: '提示', block: '阻断' });

/**
 * 归一化合规预审 + 风险评分结果。
 *
 * 同时兼容两套服务端响应：
 * - 参考平台规则引擎（camelCase、CMP-* ruleId、PASS/WARN/BLOCK、checklist/route）
 * - 本项目早期预审（snake_case、P-* code、pass/warn/block、materials/recommendation）
 * 判定逻辑一律以服务端为准，这里只做字段与级别的展示映射。
 */
export function normalizePrecheck(raw) {
  const data = raw || {};
  const findings = Array.isArray(data.findings)
    ? data.findings.map(f => ({
      code: str(f.ruleId || f.code),
      ruleId: str(f.ruleId || f.code),
      level: (f.level === 'BLOCK' || f.level === 'block' ? 'block'
        : f.level === 'WARN' || f.level === 'warn' ? 'warn' : 'pass'),
      title: str(f.title),
      category: str(f.category),
      legalBasis: str(f.legalBasis || f.legal_basis),
      advice: str(f.advice),
      evidence: (f.evidence && typeof f.evidence === 'object') ? f.evidence : {},
    }))
    : [];
  const materials = Array.isArray(data.materials || data.checklist)
    ? (data.materials || data.checklist).map(m => ({
      code: str(m.code),
      name: str(m.name),
      level: str(m.level),
      uploaded: Boolean(m.uploaded),
    }))
    : [];
  const conflictSource = data.conflict || data.spatialConflict || null;
  const conflict = conflictSource ? normalizeConflicts(conflictSource) : null;
  const blocking = findings.filter(i => i.level === 'block');
  const warning = findings.filter(i => i.level === 'warn');
  const rawRisk = data.risk || null;
  const risk = rawRisk ? {
    ...rawRisk,
    level: str(rawRisk.level).toLowerCase() || 'unrated',
    levelName: str(rawRisk.levelName || rawRisk.level_display || ''),
  } : null;
  const route = data.route || {};
  const rec = data.recommendation || {};
  const recommendation = {
    path_name: str(route.pathName || rec.path_name),
    sla_working_days: Number(route.slaWorkingDays ?? rec.sla_working_days) || 0,
    countersign_depts: route.countersignDepts || rec.countersign_depts || [],
    need_onsite_inspection: Boolean(
      route.needOnsiteInspection ?? rec.need_onsite_inspection),
  };
  const overall = str(data.overallLevel || '').toUpperCase();
  const level = overall === 'BLOCK' || blocking.length ? 'blocking'
    : overall === 'WARN' || warning.length ? 'warning'
      : (data.level || 'none');
  return {
    level,
    blocked: Boolean(data.blocked) || data.hasBlock || blocking.length > 0,
    findings, materials, risk, conflict, recommendation,
    checkedAt: str(data.checked_at || data.checkedAt),
    ruleVersion: str(data.rule_version || data.ruleVersion || 'v2'),
    // 参考结构透传，供预检报告展示高度换算、时间槽与空间冲突快照
    overallLevel: overall,
    computed: (data.computed && typeof data.computed === 'object') ? data.computed : {},
    slot: (data.slot && typeof data.slot === 'object') ? data.slot : {},
    spatialConflict: data.spatialConflict || null,
    route,
  };
}

/** 当前状态下某用户可执行的动作（UI 仅做提示，服务端仍有权限兜底）。 */
export function availableActions(app, user) {
  const a = app || {};
  const u = user || {};
  const mine = Boolean(a.applicant_info && u.id != null
    && a.applicant_info.id === u.id);
  const isOwner = mine || Boolean(u.is_admin);
  const isReviewer = Boolean(u.is_reviewer || u.is_admin);
  const draft = a.status === STATUS.DRAFT;
  const submitted = a.status === STATUS.SUBMITTED;
  return {
    mine, isOwner, isReviewer,
    canEdit: draft && isOwner,
    canDelete: draft && isOwner && Boolean(a.id),
    canPrecheck: Boolean(a.id),
    canSubmit: draft && isOwner && Boolean(a.id),
    canCancel: submitted && isOwner,
    // K-02/K-03：除草稿外五态均可硬删除取消；reviewer 无权限由后端 403 兜底。
    canCancelHard: !draft && isOwner && Boolean(a.id)
      && a.status !== STATUS.CANCELLED && a.status !== STATUS.EXPIRED,
    canRevise: (a.status === STATUS.REJECTED || a.status === STATUS.RETURNED) && isOwner,
    canReview: submitted && isReviewer,
    canUpload: draft && isOwner && Boolean(a.id),
  };
}

export function formatDateTime(value) {
  if (!value) return '—';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return String(value);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} `
    + `${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function formatRange(start, end) {
  if (!start || !end) return '—';
  return `${formatDateTime(start)} → ${formatDateTime(end)}`;
}

export function formatArea(ring) {
  if (!Array.isArray(ring) || ring.length < 3) return '—';
  return `${(ringAreaM2(ring) / 1e6).toFixed(3)} km²`;
}

export function formatBytes(n) {
  const size = Number(n) || 0;
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / 1024 / 1024).toFixed(2)} MB`;
}

/** 供列表展示的一行摘要。 */
export function applicationSummary(app) {
  const a = app || {};
  const meta = STATUS_META[a.status] || STATUS_META.draft;
  return {
    id: a.id,
    title: a.title || '(未命名申请)',
    no: a.application_no || '草稿 · 无申报编号',
    status: a.status || STATUS.DRAFT,
    statusLabel: meta.label,
    tone: meta.tone,
    purpose: a.purpose_display || '',
    window: formatRange(a.start_time, a.end_time),
    applicant: a.applicant_info?.real_name || a.applicant_info?.username || '',
    conflictLevel: a.conflict_level || 'unchecked',
  };
}

/** 依赖注入的 REST 服务；浏览器与验证脚本共用。 */
export function createApplicationService(client, baseUrl = '/api') {
  const APP = '/applications/';
  const query = params => {
    const usp = new URLSearchParams();
    for (const [k, v] of Object.entries(params || {})) {
      if (v !== undefined && v !== null && v !== '') usp.set(k, String(v));
    }
    const s = usp.toString();
    return s ? `?${s}` : '';
  };
  return {
    list: (params = {}) => listPaged(client, `${APP}${query(params)}`, baseUrl),
    get: id => client.get(`${APP}${id}/`),
    create: f => client.post(APP, toApplicationPayload(f)),
    update: (id, f) => client.put(`${APP}${id}/`, toApplicationPayload(f)),
    remove: id => client.del(`${APP}${id}/`),
    conflicts: id => client.get(`${APP}${id}/conflicts/`),
    precheck: id => client.get(`${APP}${id}/precheck/`),
    submit: id => client.post(`${APP}${id}/submit/`),
    approve: (id, opinion) => client.post(`${APP}${id}/approve/`, { opinion }),
    approveWithConditions: (id, opinion, conditions = []) =>
      client.post(`${APP}${id}/approve-with-conditions/`, { opinion, conditions }),
    returnForSupplement: (id, opinion) =>
      client.post(`${APP}${id}/return/`, { opinion }),
    reject: (id, opinion) => client.post(`${APP}${id}/reject/`, { opinion }),
    cancel: id => client.post(`${APP}${id}/cancel/`),
    cancelHard: (id, reason) => client.post(`${APP}${id}/cancel-hard/`,
      { cancel_reason: String(reason || '').trim() }),
    exportPackage: id => client.getBlob(`${APP}${id}/export-package/`),
    downloadAttachment: (id, attachmentId) =>
      client.getBlob(`${APP}${id}/attachments/${attachmentId}/download/`),
    revise: id => client.post(`${APP}${id}/revise/`),
    upload: (id, file, category) => {
      const fd = new FormData();
      fd.append('file', file);
      fd.append('category', category || 'other');
      return client.post(`${APP}${id}/attachments/`, fd);
    },
    reviewQueue: () => listPaged(client, `${APP}review-queue/`, baseUrl),
    zones: () => listPaged(client, '/zones/?is_active=true', baseUrl),
    noFlyZones: () => listPaged(client, '/no-fly-zones/?is_active=true', baseUrl),
    /** 日志只取第一页，避免把整库记录拉到前端。 */
    recentLogs: async () => {
      const data = await client.get(`/operation-logs/${query({ action: 'application.' })}`);
      return Array.isArray(data) ? data.slice(0, 20) : (data?.results || []).slice(0, 20);
    },
  };
}
