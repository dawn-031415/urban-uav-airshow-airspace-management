/**
 * 运行概览工作台（参考平台 CSS 的 workspace / KPI / report-summary / tables）。
 *
 * 数据全部来自服务端规则引擎与聚合端点，本视图只负责展示：
 * - 4 张 KPI 卡 + 待办 / 通知 / 风险分布 / 7 日趋势 / 材料库 / 规则配置
 * - 独立「合规预审」：对任意载荷调用 /api/precheck/（纯读、不落库），
 *   按 CMP-* findings、风险评分环、M01~M09 清单、申报路径渲染报告。
 */
import { $, toast, setStatus } from '../ui.js';
import {
  createComplianceService, normalizeComplianceResult, normalizeDashboard,
  normalizeAnalytics, trendBars, riskDistributionRows, riskMeta,
  FINDING_TONE, FINDING_LABEL,
} from '../api/compliance.js';

const el = (tag, cls = '', text = '') => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== '' && text != null) n.textContent = String(text);
  return n;
};
const str = v => (v == null ? '' : String(v));
const num = (v, d = 0) => (Number.isFinite(Number(v)) ? Number(v) : d);

const KPI_DEFS = [
  { key: 'total', label: '申请总量', unit: '件', tone: 'blue' },
  { key: 'pending', label: '待预审', unit: '件', tone: 'amber' },
  { key: 'highRisk', label: '高 / 极高风险', unit: '件', tone: 'red' },
  { key: 'averageRisk', label: '平均风险分', unit: '分', tone: 'green' },
  { key: 'upcoming7d', label: '未来 7 日起飞', unit: '场', tone: 'blue' },
  { key: 'zones', label: '在册空域', unit: '个', tone: 'green' },
  { key: 'unreadNotifications', label: '未读通知', unit: '条', tone: 'amber' },
  { key: 'materials', label: '材料库文件', unit: '份', tone: 'green' },
];

function emptyBox(text) {
  return el('div', 'empty-state small', text);
}

/** 预检报告：评分环 + 高度对照 + 申报路径 + 判定清单 + 材料清单。 */
export function renderPrecheckReport(box, raw) {
  box.replaceChildren();
  if (!raw) {
    box.append(emptyBox('填写参数后运行合规预审，结果将在此展示（不落库、不改变申请状态）'));
    return box;
  }
  const vm = normalizeComplianceResult(raw);
  const summary = el('div', 'report-summary');
  const ring = el('div', 'score-ring');
  const risk = vm.risk;
  const score = risk ? num(risk.score) : 0;
  const tone = risk ? riskMeta(risk.level).tone : 'slate';
  ring.style.setProperty('--score', String(score));
  ring.style.setProperty('--ring-color', `var(--tone-${tone})`);
  ring.append(el('div', 'score-ring-inner'));
  ring.firstChild.append(el('b', '', String(score)),
    el('span', '', risk ? risk.levelName : '未评级'));
  const head = el('div');
  head.append(
    el('h3', '', vm.blocked ? '存在阻断项，不可提交'
      : vm.level === 'warning' ? '存在提示项，可提交' : '合规预审通过'),
    el('p', '', `规则版本 ${vm.ruleVersion} · ${vm.findings.length} 条判定 · `
      + `综合结论 ${vm.overallLevel}`
      + (vm.slot && vm.slot.capacity != null
        ? ` · 时段容量 ${vm.slot.available}/${vm.slot.capacity}` : '')),
  );
  summary.append(ring, head);
  box.append(summary);

  const height = (vm.computed.height || {});
  if (Object.keys(height).length) {
    const pair = el('div', 'height-pair');
    for (const [label, value] of [
      ['最低离地高 AGL', height.altLowerAgl],
      ['最高离地高 AGL', height.altUpperAgl],
      ['起降点真高', height.altUpperByTakeoff],
      ['地形高差修正', height.groundOffset],
    ]) {
      const cell = el('div', 'height-box');
      cell.append(el('span', '', label),
        el('b', '', `${Number(value || 0).toFixed(1)} m`));
      pair.append(cell);
    }
    box.append(pair);
  }

  const route = vm.route;
  if (route.pathName) {
    const rec = el('div', 'rec-grid');
    rec.append(el('div', 'rec-line', `申报路径：${route.pathName}`),
      el('div', 'rec-line', `建议 SLA：${route.slaWorkingDays} 个工作日`),
      el('div', 'rec-line', `会签：${route.countersignDepts.join(' / ') || '—'}`),
      el('div', 'rec-line', route.needOnsiteInspection ? '需现场核查' : '无需现场核查'));
    box.append(rec);
  }

  const findingList = el('div', 'finding-list');
  if (!vm.findings.length) findingList.append(emptyBox('未产生合规判定'));
  for (const f of vm.findings) {
    const item = el('div', `finding-item ${f.level}`);
    const icon = el('div', 'finding-icon', FINDING_LABEL[f.level] || '—');
    const copy = el('div', 'finding-copy');
    copy.append(el('b', '', `${f.ruleId} · ${f.title}`));
    if (f.advice) copy.append(el('p', '', f.advice));
    if (f.legalBasis) copy.append(el('small', '', `依据：${f.legalBasis}`));
    item.append(icon, copy);
    item.style.setProperty('--finding-tone', `var(--tone-${FINDING_TONE[f.level]})`);
    findingList.append(item);
  }
  box.append(el('div', 'section-label', '合规判定（CMP 规则）'), findingList);

  const checklist = el('div', 'checklist');
  if (!vm.checklist.length) checklist.append(emptyBox('无需额外材料'));
  for (const m of vm.checklist) {
    checklist.append(el('span', m.uploaded ? 'ok' : 'missing',
      `${m.code} ${m.name}${m.uploaded ? ' ✓' : ' · 待上传'}`));
  }
  box.append(el('div', 'section-label', '材料清单（M01~M09）'), checklist);
  return box;
}

export function mountConsole({ service, config, client }) {
  const api = createComplianceService(client);
  let me = null;
  let loaded = false;
  let rulesMeta = null;
  let busy = false;

  const isReviewer = () => Boolean(me?.is_reviewer || me?.is_admin);
  const nowLocal = hours => {
    const d = new Date(Date.now() + hours * 3600_000);
    d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
    return d.toISOString().slice(0, 16);
  };

  /* ---------------- 数据加载 ---------------- */

  async function refresh(quiet = false) {
    if (busy) return;
    busy = true;
    try {
      const [dashRaw, analyticsRaw, rulesRaw, notesRaw, matsRaw, cfgRaw] =
        await Promise.all([
          api.dashboard().catch(() => null),
          api.analytics().catch(() => null),
          api.rules().catch(() => null),
          api.notifications().catch(() => null),
          api.materials().catch(() => null),
          api.settings().catch(() => null),
        ]);
      const dash = normalizeDashboard(dashRaw);
      const analytics = normalizeAnalytics(analyticsRaw);
      rulesMeta = rulesRaw || null;
      renderKpis(dash);
      renderTrend(analytics.trend);
      renderRisk(dash.riskDistribution);
      renderUpcoming(dash.upcoming);
      renderNotifications(notesRaw);
      renderMaterials(matsRaw);
      renderConfig(cfgRaw);
      renderZones(analytics.airspaceUtilization);
      renderRuleCatalog(rulesRaw);
      $('cGenerated').textContent = dash.generatedAt
        ? `数据时间 ${new Date(dash.generatedAt).toLocaleString('zh-CN')}` : '';
      loaded = true;
      if (!quiet) setStatus('运行概览已刷新');
    } catch (err) {
      setStatus(`运行概览加载失败：${err.message}`, 'error');
    } finally {
      busy = false;
    }
  }

  function renderKpis(dash) {
    const box = $('cKpiGrid');
    if (!box) return;
    box.replaceChildren();
    for (const def of KPI_DEFS) {
      const card = el('div', `kpi-card kpi-${def.tone}`);
      card.append(el('div', 'kpi-label', def.label));
      const value = el('div', 'kpi-value', String(num(dash.kpis[def.key])));
      value.append(el('small', '', ` ${def.unit}`));
      card.append(value, el('div', 'kpi-foot', def.key === 'pending'
        ? '预审台待处理' : def.key === 'highRisk' ? '需重点预审' : '实时统计'));
      box.append(card);
    }
  }

  function renderTrend(trend) {
    const box = $('cTrend');
    if (!box) return;
    box.replaceChildren();
    const bars = trendBars(trend);
    if (!bars.length) { box.append(emptyBox('暂无趋势数据')); return; }
    const chart = el('div', 'chart-bars');
    for (const b of bars) {
      const bar = el('div', 'chart-bar');
      bar.style.height = `${b.height}%`;
      bar.append(el('b', '', String(b.count)), el('span', '', b.date.slice(5)));
      bar.title = `${b.date}：${b.count} 件`;
      chart.append(bar);
    }
    box.append(chart);
  }

  function renderRisk(distribution) {
    const box = $('cRisk');
    if (!box) return;
    box.replaceChildren();
    const rows = riskDistributionRows(distribution);
    const total = rows.reduce((s, r) => s + r.count, 0);
    const grid = el('div', 'risk-bars');
    for (const r of rows) {
      const wrap = el('div');
      const head = el('div', 'risk-bar-head');
      head.append(el('span', '', r.label), el('b', '', String(r.count)));
      const line = el('div', 'progress-line');
      const fill = el('span');
      fill.style.width = `${total ? Math.round(r.count / total * 100) : 0}%`;
      fill.style.setProperty('--bar-color', r.color);
      line.append(fill);
      wrap.append(head, line);
      grid.append(wrap);
    }
    box.append(grid, el('div', 'metric-note',
      '风险分 = 规模 30% + 观众 30% + 高度 15% + 夜间 15% + 空域敏感度 10%，×92 封顶 100。'));
  }

  function renderUpcoming(list) {
    const box = $('cUpcoming');
    if (!box) return;
    box.replaceChildren();
    if (!list.length) { box.append(emptyBox('未来 7 日暂无已提交飞行')); return; }
    for (const a of list) {
      const row = el('div', 'list-row');
      row.append(el('div', 'list-badge', a.riskScore != null ? String(a.riskScore) : '—'));
      const main = el('div', 'list-main');
      main.append(el('b', '', str(a.title)),
        el('span', '', `${str(a.applicationNo || '草稿')} · ${str(a.status)}`));
      const end = el('div', 'list-end');
      end.append(el('b', '', new Date(a.startTime).toLocaleString('zh-CN', {
        month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })),
        el('span', '', riskMeta(a.riskLevel).label));
      row.append(main, end);
      box.append(row);
    }
  }

  function renderNotifications(raw) {
    const box = $('cNotifications');
    if (!box) return;
    box.replaceChildren();
    const list = Array.isArray(raw) ? raw : (raw?.results || []);
    const unread = list.filter(n => !n.read_at).length;
    const badge = $('cNotifyCount');
    if (badge) badge.textContent = String(unread);
    if (!list.length) { box.append(emptyBox('暂无通知')); return; }
    for (const n of list.slice(0, 8)) {
      const row = el('div', `notify-row ${n.read_at ? 'read' : 'unread'}`);
      const main = el('div', 'list-main');
      main.append(el('b', '', str(n.title)), el('span', '', str(n.content)));
      row.append(el('div', `list-badge level-${str(n.level).toLowerCase()}`,
        str(n.level)), main);
      if (!n.read_at) {
        const btn = el('button', 'link-button', '标为已读');
        btn.type = 'button';
        btn.addEventListener('click', async () => {
          try {
            await api.markRead(n.id);
            toast('已标记为已读');
            refresh(true);
          } catch (err) { toast(err.message, 5000); }
        });
        row.append(btn);
      }
      box.append(row);
    }
  }

  function renderMaterials(raw) {
    const box = $('cMaterials');
    if (!box) return;
    box.replaceChildren();
    const list = Array.isArray(raw) ? raw : (raw?.results || []);
    const codes = new Set(list.map(m => m.code));
    const catalog = rulesMeta?.materials || [];
    const grid = el('div', 'material-grid');
    for (const m of (catalog.length ? catalog : list)) {
      const item = el('div', 'material-item');
      const uploaded = codes.has(m.code) || Boolean(m.uploaded);
      item.append(el('div', `material-status ${uploaded ? 'verified' : 'missing'}`,
        uploaded ? '✓' : '!'));
      const copy = el('div');
      copy.append(el('b', '', `${m.code} ${str(m.name || m.original_name)}`),
        el('small', '', `${str(m.level || 'CONDITIONAL')} · ${uploaded ? '已上传' : '待上传'}`));
      item.append(copy);
      grid.append(item);
    }
    box.append(grid);
  }

  function renderConfig(raw) {
    const box = $('cConfig');
    if (!box) return;
    box.replaceChildren();
    const cfg = raw?.value_json || {};
    const keys = ['maxFormationCount', 'maxAudience', 'legalCutoffHour',
      'timeSlotMinutes', 'timeSafetyBufferMinutes',
      'verticalSafetyBufferMeters', 'materialLimitMb'];
    const grid = el('div', 'config-grid');
    for (const key of keys) {
      const field = el('label', 'form-field');
      field.append(el('span', '', key));
      const input = el('input', 'input');
      input.type = 'number';
      input.dataset.key = key;
      input.value = String(cfg[key] ?? '');
      input.disabled = !isReviewer();
      field.append(input);
      grid.append(field);
    }
    box.append(grid);
    const save = el('button', 'primary', '保存规则配置');
    save.type = 'button';
    save.disabled = !isReviewer();
    save.addEventListener('click', async () => {
      const value = {};
      box.querySelectorAll('input[data-key]').forEach(input => {
        if (input.value !== '') value[input.dataset.key] = Number(input.value);
      });
      try {
        await api.saveSettings(value);
        toast('规则配置已保存，后续预审立即生效');
        refresh(true);
      } catch (err) { toast(err.message, 5000); }
    });
    box.append(save, el('div', 'inline-hint',
      isReviewer() ? '配置写入 settings 表并覆盖 DEFAULT_CONFIG；仅内部预审员 / 系统管理员可修改。'
        : '当前账号只读；规则配置由内部预审员维护。'));
  }

  function renderZones(rows) {
    const box = $('cZones');
    if (!box) return;
    box.replaceChildren();
    if (!rows.length) { box.append(emptyBox('暂无空域利用率数据')); return; }
    for (const u of rows) {
      const row = el('div', 'util-row');
      row.append(el('span', '', `${u.code} ${u.name}`));
      const line = el('div', 'progress-line');
      const fill = el('span');
      fill.style.width = `${u.percent}%`;
      fill.style.setProperty('--bar-color', u.color || '#54a37f');
      line.append(fill);
      row.append(line, el('b', '', `${u.used}/${u.capacity}`));
      box.append(row);
    }
  }

  function renderRuleCatalog(raw) {
    const box = $('cRuleCatalog');
    if (!box) return;
    box.replaceChildren();
    const list = raw?.ruleCatalog || [];
    if (!list.length) { box.append(emptyBox('规则目录未加载')); return; }
    for (const r of list) {
      const row = el('div', 'rule-row');
      row.append(el('code', '', r.ruleId), el('span', '', r.category),
        el('b', '', r.title));
      box.append(row);
    }
    if (raw?.textGap) box.append(el('div', 'metric-note', raw.textGap));
  }

  /* ---------------- 独立合规预审 ---------------- */

  function setupPrecheckForm() {
    const form = $('cPrecheckForm');
    if (!form || form.dataset.bound) return;
    form.dataset.bound = '1';
    $('cPcStart').value = nowLocal(24 * 20);
    $('cPcEnd').value = nowLocal(24 * 20 + 0.5);
    form.addEventListener('submit', async ev => {
      ev.preventDefault();
      const btn = $('cBtnPrecheck');
      btn.disabled = true;
      setStatus('正在运行合规预审…');
      try {
        const body = {
          activityName: $('cPcName').value.trim(),
          organizer: $('cPcOrganizer').value.trim(),
          activityType: $('cPcType').value,
          centerLng: Number($('cPcLng').value),
          centerLat: Number($('cPcLat').value),
          takeoffLng: Number($('cPcLng').value),
          takeoffLat: Number($('cPcLat').value),
          altLower: Number($('cPcAltLower').value),
          altUpper: Number($('cPcAltUpper').value),
          formationCount: Number($('cPcFormation').value),
          expectedAudience: Number($('cPcAudience').value),
          isNight: $('cPcNight').checked,
          startTime: new Date($('cPcStart').value).toISOString(),
          endTime: new Date($('cPcEnd').value).toISOString(),
          maxTakeoffWeightKg: 15,
          maxSpeedMs: 15,
        };
        const raw = await api.precheck(body);
        renderPrecheckReport($('cPrecheckResult'), raw);
        const vm = normalizeComplianceResult(raw);
        setStatus(`合规预审完成：${vm.overallLevel}，风险 ${vm.risk?.score ?? '—'} 分`);
        toast('合规预审完成（纯读，未落库）');
      } catch (err) {
        setStatus(`合规预审失败：${err.message}`, 'error');
        toast(err.message, 5000);
      } finally {
        btn.disabled = false;
      }
    });
  }

  function setupMaterialUpload() {
    const btn = $('cBtnUploadMaterial');
    if (!btn || btn.dataset.bound) return;
    btn.dataset.bound = '1';
    btn.addEventListener('click', async () => {
      const file = $('cMaterialFile').files?.[0];
      const code = $('cMaterialCode').value;
      if (!file) { toast('请先选择文件', 4000); return; }
      try {
        await api.uploadMaterial(file, code);
        toast(`${code} 材料已上传并校验 SHA-256`);
        refresh(true);
      } catch (err) { toast(err.message, 5000); }
    });
    $('cBtnRefresh').addEventListener('click', () => refresh());
  }

  return {
    async enter(user) {
      me = user;
      setupPrecheckForm();
      setupMaterialUpload();
      await refresh(true);
    },
    activate() {
      setupPrecheckForm();
      setupMaterialUpload();
      if (!loaded) refresh(true);
    },
    leave() { /* 保留已加载数据，切回时无需重复请求 */ },
  };
}
