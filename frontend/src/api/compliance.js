/**
 * 合规规则引擎的前端数据层。
 *
 * 服务端的规则实现以《江西省一体化低空运行管理服务平台》rules.js 为准：
 * CMP-* 判定、riskScore 评分、M01~M09 材料清单、申报路径建议、时间槽容量。
 * 本模块只做字段归一化与展示映射，不重复实现任何判定逻辑。
 */

const str = v => (v == null ? '' : String(v));
const num = (v, fallback = 0) => {
  const n = Number(v);
  return Number.isFinite(n) ? n : fallback;
};

/** 参考规则的 PASS / WARN / BLOCK -> 本项目 UI 的 pass / warn / block。 */
export const LEVEL_MAP = Object.freeze({
  PASS: 'pass', WARN: 'warn', BLOCK: 'block',
  pass: 'pass', warn: 'warn', block: 'block',
});

export const FINDING_TONE = Object.freeze({ pass: 'green', warn: 'amber', block: 'red' });
export const FINDING_LABEL = Object.freeze({ pass: '通过', warn: '提示', block: '阻断' });

export const RISK_META = Object.freeze({
  LOW: { label: '低风险', tone: 'green' },
  MEDIUM: { label: '中风险', tone: 'amber' },
  HIGH: { label: '高风险', tone: 'red' },
  CRITICAL: { label: '极高风险', tone: 'red' },
  low: { label: '低风险', tone: 'green' },
  medium: { label: '中风险', tone: 'amber' },
  high: { label: '高风险', tone: 'red' },
  critical: { label: '极高风险', tone: 'red' },
  unrated: { label: '未评级', tone: 'slate' },
});

export function riskMeta(level) {
  return RISK_META[level] || RISK_META.unrated;
}

export function normalizeFinding(f) {
  const item = f || {};
  return {
    ruleId: str(item.ruleId || item.code),
    code: str(item.code || item.ruleId),
    category: str(item.category),
    level: LEVEL_MAP[item.level] || 'pass',
    title: str(item.title),
    legalBasis: str(item.legalBasis || item.legal_basis),
    advice: str(item.advice),
    evidence: (item.evidence && typeof item.evidence === 'object') ? item.evidence : {},
  };
}

export function normalizeFindings(raw) {
  return Array.isArray(raw) ? raw.map(normalizeFinding) : [];
}

export function normalizeChecklist(raw) {
  const list = Array.isArray(raw) ? raw : [];
  return list.map(m => ({
    code: str(m.code),
    name: str(m.name),
    level: str(m.level || 'CONDITIONAL'),
    uploaded: Boolean(m.uploaded),
  }));
}

/** 参考结构（camelCase / 大写等级）与本项目旧结构（snake_case）统一。 */
export function normalizeRisk(raw) {
  const r = raw || {};
  if (!r || typeof r !== 'object') return null;
  const level = str(r.level || 'unrated');
  return {
    score: num(r.score, null),
    level,
    levelKey: level.toLowerCase(),
    levelName: str(r.levelName || r.level_display || riskMeta(level).label),
    factors: (r.factors && typeof r.factors === 'object') ? r.factors : {},
  };
}

export function normalizeRoute(raw) {
  const r = raw || {};
  return {
    pathName: str(r.pathName || r.path_name),
    slaWorkingDays: num(r.slaWorkingDays ?? r.sla_working_days, 0),
    countersignDepts: Array.isArray(r.countersignDepts)
      ? r.countersignDepts : (Array.isArray(r.countersign_depts) ? r.countersign_depts : []),
    needOnsiteInspection: Boolean(r.needOnsiteInspection ?? r.need_onsite_inspection),
  };
}

/** 独立预审 / 申请单预审的统一视图模型。 */
export function normalizeComplianceResult(raw) {
  const d = raw || {};
  const findings = normalizeFindings(d.findings);
  const checklist = normalizeChecklist(d.checklist || d.materials);
  const overall = str(d.overallLevel || '').toUpperCase();
  const hasBlock = Boolean(d.hasBlock) || findings.some(f => f.level === 'block');
  const hasWarn = Boolean(d.hasWarn) || findings.some(f => f.level === 'warn');
  const level = overall === 'BLOCK' || hasBlock ? 'blocking'
    : overall === 'WARN' || hasWarn ? 'warning' : 'pass';
  return {
    level,
    blocked: Boolean(d.blocked) || hasBlock,
    overallLevel: overall || (level === 'blocking' ? 'BLOCK' : level === 'warning' ? 'WARN' : 'PASS'),
    findings,
    checklist,
    risk: normalizeRisk(d.risk),
    route: normalizeRoute(d.route || d.recommendation),
    computed: (d.computed && typeof d.computed === 'object') ? d.computed : {},
    slot: (d.slot && typeof d.slot === 'object') ? d.slot : {},
    spatialConflict: d.spatialConflict || d.conflict || null,
    ruleVersion: str(d.ruleVersion || d.rule_version || 'jx-2026.11.07-r2'),
    checkedAt: str(d.checked_at || d.checkedAt),
    applicationId: d.applicationId ?? null,
  };
}

export function normalizeDashboard(raw) {
  const d = raw || {};
  const k = d.kpis || {};
  return {
    generatedAt: str(d.generatedAt),
    kpis: {
      total: num(k.total), pending: num(k.pending), approved: num(k.approved),
      returned: num(k.returned), highRisk: num(k.highRisk),
      averageRisk: num(k.averageRisk), upcoming7d: num(k.upcoming7d),
      zones: num(k.zones), noFlyZones: num(k.noFlyZones),
      unreadNotifications: num(k.unreadNotifications),
      materials: num(k.materials), terrainSamples: num(k.terrainSamples),
    },
    statusDistribution: d.statusDistribution || {},
    riskDistribution: d.riskDistribution || {},
    upcoming: Array.isArray(d.upcoming) ? d.upcoming : [],
    approvalRate: num(d.approvalRate),
  };
}

export function normalizeAnalytics(raw) {
  const d = raw || {};
  return {
    trend: Array.isArray(d.trend) ? d.trend.map(t => ({
      date: str(t.date), count: num(t.count),
    })) : [],
    riskDistribution: d.riskDistribution || {},
    airspaceUtilization: Array.isArray(d.airspaceUtilization)
      ? d.airspaceUtilization.map(u => ({
        code: str(u.code), name: str(u.name), used: num(u.used),
        capacity: num(u.capacity, 1), percent: num(u.percent),
        color: str(u.color),
      })) : [],
    heatmap: Array.isArray(d.heatmap) ? d.heatmap : [],
  };
}

export function normalizeCommand(raw) {
  const d = raw || {};
  return {
    generatedAt: str(d.generatedAt),
    kpis: (d.kpis && typeof d.kpis === 'object') ? d.kpis : {},
    riskDistribution: d.riskDistribution || {},
    analytics: normalizeAnalytics(d.analytics),
    markers: Array.isArray(d.markers) ? d.markers.filter(m =>
      Number.isFinite(Number(m.lng)) && Number.isFinite(Number(m.lat))) : [],
    flights: Array.isArray(d.flights) ? d.flights : [],
    tasks: Array.isArray(d.tasks) ? d.tasks : [],
  };
}

/** 风险分布 -> 图例行（供环形图 / 条形图共用）。 */
export function riskDistributionRows(distribution) {
  const order = [['low', '低风险', '#3fb98c'], ['medium', '中风险', '#e0a33b'],
    ['high', '高风险', '#e2685f'], ['critical', '极高风险', '#c94a4a']];
  return order.map(([key, label, color]) => ({
    key, label, color, count: num((distribution || {})[key]),
  }));
}

/** 7 日趋势 -> 柱状图高度百分比。 */
export function trendBars(trend) {
  const list = Array.isArray(trend) ? trend : [];
  const max = Math.max(1, ...list.map(t => num(t.count)));
  return list.map(t => ({
    ...t, count: num(t.count), height: Math.max(4, Math.round(num(t.count) / max * 100)),
  }));
}

/** 依赖注入的合规服务，浏览器与验证脚本共用。 */
export function createComplianceService(client) {
  return {
    rules: () => client.get('/rules/'),
    precheck: payload => client.post('/precheck/', payload),
    dashboard: () => client.get('/dashboard/'),
    analytics: () => client.get('/analytics/'),
    commandCenter: () => client.get('/command-center/'),
    notifications: () => client.get('/notifications/'),
    markRead: id => client.post(`/notifications/${id}/read/`),
    markAllRead: () => client.post('/notifications/read-all/'),
    materials: () => client.get('/materials/'),
    uploadMaterial: (file, code) => {
      const fd = new FormData();
      fd.append('file', file);
      fd.append('code', code);
      return client.post('/materials/', fd);
    },
    settings: () => client.get('/settings/runtime/'),
    saveSettings: value => client.put('/settings/runtime/', { value_json: value }),
    terrain: () => client.get('/terrain-samples/'),
    estimateTerrain: (lng, lat) =>
      client.get(`/terrain-samples/estimate/?lng=${encodeURIComponent(lng)}&lat=${encodeURIComponent(lat)}`),
  };
}
