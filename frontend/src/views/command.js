/**
 * 低空运行指挥中心大屏（参考平台 CSS 的 .command-deck / .hud-panel）。
 *
 * 合规约定：中央画布只绘制经纬度网格与业务标记点，不含底图瓦片、国界、
 * 行政区划或地名，不是地图产品。数据来自 /api/command-center/。
 */
import { $, toast, setStatus } from '../ui.js';
import {
  createComplianceService, normalizeCommand, riskDistributionRows,
  riskMeta, trendBars,
} from '../api/compliance.js';

const el = (tag, cls = '', text = '') => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== '' && text != null) n.textContent = String(text);
  return n;
};
const str = v => (v == null ? '' : String(v));
const num = (v, d = 0) => (Number.isFinite(Number(v)) ? Number(v) : d);

const SVG_NS = 'http://www.w3.org/2000/svg';
const svgEl = (tag, attrs = {}) => {
  const n = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, String(v));
  return n;
};

const MARKER_COLORS = {
  low: '#4fd1a5', medium: '#ffd166', high: '#ff8a6b',
  critical: '#ff5f5f', unrated: '#79b6c9',
};

/** 把 WGS84 标记投影到 1000×600 的自绘坐标网格（无底图）。 */
export function projectMarkers(markers, width = 1000, height = 600) {
  const pts = (markers || []).filter(m =>
    Number.isFinite(Number(m.lng)) && Number.isFinite(Number(m.lat)));
  if (!pts.length) return [];
  const lngs = pts.map(m => Number(m.lng));
  const lats = pts.map(m => Number(m.lat));
  const minLng = Math.min(...lngs), maxLng = Math.max(...lngs);
  const minLat = Math.min(...lats), maxLat = Math.max(...lats);
  const spanLng = Math.max(0.02, (maxLng - minLng) * 1.3);
  const spanLat = Math.max(0.02, (maxLat - minLat) * 1.3);
  const midLng = (minLng + maxLng) / 2, midLat = (minLat + maxLat) / 2;
  return pts.map(m => ({
    ...m,
    x: width / 2 + (Number(m.lng) - midLng) / spanLng * width * 0.86,
    y: height / 2 - (Number(m.lat) - midLat) / spanLat * height * 0.86,
    color: MARKER_COLORS[str(m.riskLevel).toLowerCase()] || MARKER_COLORS.unrated,
  }));
}

export function mountCommand({ client }) {
  const api = createComplianceService(client);
  let me = null;
  let data = null;
  let busy = false;
  let loaded = false;

  function drawGrid() {
    const svg = $('cCommandGrid');
    if (!svg) return;
    svg.replaceChildren();
    const defs = svgEl('defs');
    const pattern = svgEl('pattern', {
      id: 'commandGridPattern', width: 50, height: 50, patternUnits: 'userSpaceOnUse',
    });
    pattern.append(svgEl('path', {
      d: 'M 50 0 L 0 0 0 50', fill: 'none',
      stroke: 'rgba(109,146,151,.16)', 'stroke-width': 1,
    }));
    defs.append(pattern);
    svg.append(defs, svgEl('rect', {
      x: 0, y: 0, width: 1000, height: 600, fill: 'url(#commandGridPattern)',
    }));
    for (const marker of projectMarkers(data?.markers || [])) {
      const group = svgEl('g', { class: 'command-marker' });
      group.append(
        svgEl('circle', { cx: marker.x, cy: marker.y, r: 15,
          fill: marker.color, 'fill-opacity': 0.12 }),
        svgEl('circle', { cx: marker.x, cy: marker.y, r: 6,
          fill: marker.color, stroke: '#dffaff', 'stroke-width': 1.6 }),
      );
      const label = svgEl('text', {
        x: marker.x + 11, y: marker.y - 8, fill: '#9fe0e9', 'font-size': 11,
      });
      label.textContent = str(marker.applicationNo || marker.title).slice(0, 18);
      group.append(label);
      const title = svgEl('title');
      title.textContent = `${marker.title} · ${riskMeta(marker.riskLevel).label}`;
      group.append(title);
      svg.append(group);
    }
    if (!(data?.markers || []).length) {
      const text = svgEl('text', {
        x: 500, y: 300, 'text-anchor': 'middle', fill: '#4f8793', 'font-size': 14,
      });
      text.textContent = '当前时段无在途飞行标记（坐标网格 · 非地图产品）';
      svg.append(text);
    }
  }

  function renderKpis() {
    const box = $('cCommandKpis');
    if (!box) return;
    box.replaceChildren();
    const k = data?.kpis || {};
    for (const [label, value, unit] of [
      ['在途 / 近期飞行', num(k.upcoming7d), '场'],
      ['待预审任务', num(k.pending), '件'],
      ['高 / 极高风险', num(k.highRisk), '件'],
      ['平均风险分', num(k.averageRisk), '分'],
    ]) {
      const cell = el('div');
      cell.append(el('span', '', label));
      const b = el('b', '', String(value));
      b.append(el('small', '', ` ${unit}`));
      cell.append(b);
      box.append(cell);
    }
  }

  function renderFlights(filter = '') {
    const box = $('cCommandFlights');
    if (!box) return;
    box.replaceChildren();
    const key = filter.trim().toLowerCase();
    const list = (data?.flights || []).filter(f =>
      !key || str(f.title).toLowerCase().includes(key)
      || str(f.applicationNo).toLowerCase().includes(key));
    if (!list.length) {
      box.append(el('div', 'command-empty', key ? '无匹配结果' : '暂无近期飞行'));
      return;
    }
    list.forEach((f, i) => {
      const row = el('button', 'command-flight-row');
      row.type = 'button';
      row.append(el('span', 'command-flight-index', String(i + 1).padStart(2, '0')));
      const copy = el('div', 'command-flight-copy');
      copy.append(el('b', '', str(f.title)),
        el('small', '', `${str(f.applicationNo || '草稿')} · ${riskMeta(f.riskLevel).label}`));
      const risk = el('span', 'command-flight-risk', `${num(f.riskScore)} 分`);
      const meta = riskMeta(f.riskLevel);
      risk.style.setProperty('--risk', MARKER_COLORS[meta.tone === 'green' ? 'low'
        : meta.tone === 'amber' ? 'medium' : 'high'] || MARKER_COLORS.unrated);
      row.append(copy, risk);
      box.append(row);
    });
  }

  function renderTasks() {
    const box = $('cCommandTasks');
    if (!box) return;
    box.replaceChildren();
    const list = data?.tasks || [];
    if (!list.length) { box.append(el('div', 'command-empty', '预审队列为空')); return; }
    for (const t of list) {
      const row = el('div', 'command-task-row');
      row.append(el('i', 'command-pulse'), el('span'));
      const copy = el('span');
      copy.append(el('b', '', str(t.title)),
        el('small', '', `${str(t.applicationNo || '草稿')} · ${riskMeta(t.riskLevel).label}`));
      row.replaceChild(copy, row.children[1]);
      row.append(el('em', '', `${num(t.riskScore)} 分`));
      box.append(row);
    }
  }

  function renderRisk() {
    const box = $('cCommandRisk');
    const scoreBox = $('cCommandScore');
    if (box) box.replaceChildren();
    if (scoreBox) scoreBox.replaceChildren();
    const rows = riskDistributionRows(data?.riskDistribution);
    const total = rows.reduce((s, r) => s + r.count, 0);
    const avg = num(data?.kpis?.averageRisk);
    if (scoreBox) {
      const ring = el('div', 'command-score-ring');
      ring.style.setProperty('--risk-value', String(avg));
      const inner = el('div');
      inner.append(el('b', '', String(avg)), el('span', '', '平均风险分'));
      ring.append(inner);
      scoreBox.append(ring);
    }
    if (box) {
      for (const r of rows) {
        const wrap = el('div');
        const head = el('div', 'risk-bar-head');
        head.append(el('span', '', r.label),
          el('b', '', total ? `${Math.round(r.count / total * 100)}%` : '0%'));
        const line = el('div', 'progress-line');
        const fill = el('span');
        fill.style.width = `${total ? Math.round(r.count / total * 100) : 0}%`;
        fill.style.setProperty('--bar-color', r.color);
        line.append(fill);
        wrap.append(head, line);
        box.append(wrap);
      }
    }
  }

  function renderUtil() {
    const box = $('cCommandUtil');
    if (!box) return;
    box.replaceChildren();
    const rows = data?.analytics?.airspaceUtilization || [];
    if (!rows.length) { box.append(el('div', 'command-empty', '暂无空域数据')); return; }
    for (const u of rows.slice(0, 6)) {
      const row = el('div', 'command-util-row');
      row.append(el('span', '', u.name || u.code));
      const track = el('div', 'command-util-track');
      const fill = el('i');
      fill.style.width = `${u.percent}%`;
      fill.style.setProperty('--util', u.color || '#54a37f');
      track.append(fill);
      row.append(track, el('b', '', `${u.used}/${u.capacity}`));
      box.append(row);
    }
  }

  function renderTrend() {
    const box = $('cCommandTrend');
    if (!box) return;
    box.replaceChildren();
    const bars = trendBars(data?.analytics?.trend || []);
    const chart = el('div', 'chart-bars');
    for (const b of bars) {
      const bar = el('div', 'chart-bar');
      bar.style.height = `${b.height}%`;
      bar.append(el('span', '', b.date.slice(5)));
      chart.append(bar);
    }
    box.append(chart);
  }

  function renderAll() {
    renderKpis(); drawGrid(); renderFlights($('cCommandSearch')?.value || '');
    renderTasks(); renderRisk(); renderUtil(); renderTrend();
    $('cCommandUpdated').textContent = data?.generatedAt
      ? `更新于 ${new Date(data.generatedAt).toLocaleTimeString('zh-CN')}` : '';
  }

  async function refresh(quiet = false) {
    if (busy) return;
    busy = true;
    try {
      data = normalizeCommand(await api.commandCenter());
      loaded = true;
      renderAll();
      if (!quiet) setStatus('指挥中心数据已刷新', 'ok');
    } catch (err) {
      setStatus(`指挥中心加载失败：${err.message}`, 'error');
    } finally { busy = false; }
  }

  function bind() {
    const search = $('cCommandSearch');
    if (search && !search.dataset.bound) {
      search.dataset.bound = '1';
      search.addEventListener('input', () => renderFlights(search.value));
    }
    const btn = $('cCommandRefresh');
    if (btn && !btn.dataset.bound) {
      btn.dataset.bound = '1';
      btn.addEventListener('click', () => refresh());
    }
    const back = $('cCommandBack');
    if (back && !back.dataset.bound) {
      back.dataset.bound = '1';
      back.addEventListener('click', () => {
        document.querySelector('.nav-tab[data-view="console"]')?.click();
      });
    }
  }

  return {
    async enter(user) {
      me = user;
      bind();
      await refresh(true);
    },
    activate() {
      bind();
      if (!loaded) refresh(true);
    },
    leave() { /* 保留数据，切回秒开 */ },
  };
}
