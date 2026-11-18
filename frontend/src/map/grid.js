/**
 * 无底图坐标画板适配器（合规降级方案）。
 *
 * 未配置高德 Key 时启用：只画经纬度网格与用户自己绘制的多边形，
 * 不含任何底图瓦片、国界、行政区划或地名，因此不是地图产品。
 * 目的是让「绘制 -> 提交 -> 回读」的闭环在没有 Key、不联网地图服务时
 * 依然可以完整运行与验证。
 *
 * 与 amap 适配器接口完全一致；对外几何一律 WGS84，无需坐标转换。
 */
import { validateRing } from '../geo/geometry.js';

const NS = 'http://www.w3.org/2000/svg';
// 深色画板底上使用高亮描边色，保证图形与网格的对比度
const COLOR = { zone: '#4DA3FF', nofly: '#FF6B6B' };

function el(tag, attrs = {}, parent = null) {
  const node = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  if (parent) parent.appendChild(node);
  return node;
}

export function createGridAdapter({ container, center, span, callbacks }) {
  let svg = null;
  let legend = null;
  let W = 800, H = 600;
  let view = null;
  let areas = [];
  let activeKey = null;
  let drawing = false;
  let draftPts = [];
  let editingKey = null;
  let editPts = [];
  let dragIndex = null;
  const state = { center: [...center], lngSpan: span };

  function measure() {
    W = Math.max(container.clientWidth || 800, 320);
    H = Math.max(container.clientHeight || 600, 240);
  }

  function resetView() {
    measure();
    const latSpan = state.lngSpan * H / W;
    view = {
      minLng: state.center[0] - state.lngSpan / 2,
      maxLng: state.center[0] + state.lngSpan / 2,
      minLat: state.center[1] - latSpan / 2,
      maxLat: state.center[1] + latSpan / 2,
    };
  }

  const project = ([lng, lat]) => [
    (lng - view.minLng) / (view.maxLng - view.minLng) * W,
    (view.maxLat - lat) / (view.maxLat - view.minLat) * H,
  ];
  const unproject = (x, y) => [
    view.minLng + x / W * (view.maxLng - view.minLng),
    view.maxLat - y / H * (view.maxLat - view.minLat),
  ];

  function localPoint(ev) {
    const rect = svg.getBoundingClientRect();
    return [
      (ev.clientX - rect.left) / rect.width * W,
      (ev.clientY - rect.top) / rect.height * H,
    ];
  }

  function drawGrid() {
    const step = (view.maxLng - view.minLng) / 12;
    const lng0 = Math.ceil(view.minLng / step) * step;
    for (let lng = lng0, i = 0; lng <= view.maxLng; lng += step, i++) {
      const x = project([lng, view.minLat])[0];
      el('line', {
        x1: x, y1: 0, x2: x, y2: H,
        class: Math.abs(lng) < step / 2 ? 'grid-axis' : 'grid-line',
      }, svg);
      if (i % 2 === 0) {
        el('text', { x: x + 4, y: 15, class: 'grid-label' }, svg)
          .textContent = `${lng.toFixed(3)}°E`;
      }
    }
    const lat0 = Math.ceil(view.minLat / step) * step;
    for (let lat = lat0, i = 0; lat <= view.maxLat; lat += step, i++) {
      const y = project([view.minLng, lat])[1];
      el('line', {
        x1: 0, y1: y, x2: W, y2: y,
        class: Math.abs(lat) < step / 2 ? 'grid-axis' : 'grid-line',
      }, svg);
      if (i % 2 === 0) {
        el('text', { x: 5, y: y - 4, class: 'grid-label' }, svg)
          .textContent = `${lat.toFixed(3)}°N`;
      }
    }
  }

  function renderAll() {
    if (!svg || !view) return;
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    svg.setAttribute('preserveAspectRatio', 'none');
    svg.replaceChildren();
    svg.setAttribute('class', `grid-canvas${drawing ? ' drawing' : ''}`);
    drawGrid();

    for (const area of areas) {
      if (!area.ring || area.ring.length < 3) continue;
      const points = area.ring.map(p => project(p).map(n => n.toFixed(1)).join(',')).join(' ');
      const color = COLOR[area.kind] || COLOR.zone;
      const cls = [
        'area-shape',
        area.key === activeKey ? 'active' : '',
        area.serverId ? 'saved' : '',
      ].filter(Boolean).join(' ');
      const shape = el('polygon', { points, class: cls, fill: color, stroke: color }, svg);
      shape.addEventListener('click', ev => {
        ev.stopPropagation();
        if (!drawing) callbacks.onSelect?.(area.key);
      });

      if (editingKey === area.key) {
        editPts.forEach((p, i) => {
          const [x, y] = project(p);
          const dot = el('circle', { cx: x, cy: y, r: 6, class: 'vertex' }, svg);
          dot.addEventListener('mousedown', ev => {
            ev.stopPropagation();
            ev.preventDefault();
            dragIndex = i;
          });
        });
      }
    }

    if (drawing && draftPts.length) {
      const pts = draftPts.map(p => project(p).map(n => n.toFixed(1)).join(',')).join(' ');
      if (draftPts.length > 1) el('polyline', { points: pts, class: 'draft-line' }, svg);
      draftPts.forEach(p => {
        const [x, y] = project(p);
        el('circle', { cx: x, cy: y, r: 3.5, class: 'draft-dot' }, svg);
      });
    }
  }

  function onSvgClick(ev) {
    if (!drawing) return;
    const [x, y] = localPoint(ev);
    draftPts.push(unproject(x, y));
    renderAll();
  }

  function onMouseMove(ev) {
    if (dragIndex === null) return;
    editPts[dragIndex] = unproject(...localPoint(ev));
    renderAll();
  }

  function onMouseUp() { dragIndex = null; }

  function onResize() {
    resetView();
    renderAll();
  }

  async function init() {
    resetView();
    svg = el('svg', { class: 'grid-canvas' }, container);
    svg.addEventListener('click', onSvgClick);
    svg.addEventListener('dblclick', ev => { ev.preventDefault(); finishDraw(); });
    svg.addEventListener('contextmenu', ev => { ev.preventDefault(); finishDraw(); });
    svg.addEventListener('mousemove', onMouseMove);
    window.addEventListener('mouseup', onMouseUp);
    window.addEventListener('resize', onResize);

    legend = document.createElement('div');
    legend.className = 'grid-legend';
    legend.innerHTML = '<b>无底图坐标画板</b><br>'
      + '仅经纬度网格，不含底图 / 国界 / 行政区划，不是地图产品。<br>'
      + '<span style="color:#4DA3FF">■</span> 空域分区　'
      + '<span style="color:#FF6B6B">■</span> 禁飞区<br>'
      + '<span style="color:#7FB4DC">虚线边框 = 已落库图层</span>';
    container.appendChild(legend);
    renderAll();
    return 'grid';
  }

  function render(nextAreas, nextActiveKey = activeKey) {
    areas = nextAreas || [];
    activeKey = nextActiveKey;
    renderAll();
  }

  function startDraw() {
    finishEdit();
    drawing = true;
    draftPts = [];
    renderAll();
  }

  function finishDraw() {
    if (!drawing) return;
    drawing = false;
    // 双击会先触发两次单击，去掉连续重复点
    const pts = draftPts.filter((p, i) =>
      i === 0 || p[0] !== draftPts[i - 1][0] || p[1] !== draftPts[i - 1][1]);
    draftPts = [];
    renderAll();
    if (!validateRing(pts).ok) {
      callbacks.onError?.('至少需要 3 个不重复的顶点');
      return;
    }
    callbacks.onDraw?.(pts);
  }

  function startEdit(key) {
    const area = areas.find(a => a.key === key);
    if (!area || !area.ring || area.ring.length < 3) return false;
    finishEdit();
    editingKey = key;
    editPts = area.ring.map(p => [...p]);
    renderAll();
    return true;
  }

  function finishEdit() {
    if (!editingKey) return;
    const ring = editPts.map(p => [...p]);
    const key = editingKey;
    editingKey = null;
    editPts = [];
    dragIndex = null;
    renderAll();
    const check = validateRing(ring);
    if (!check.ok) {
      callbacks.onError?.(`边界编辑无效：${check.reason}`);
      return;
    }
    callbacks.onPathChange?.(key, ring);
  }

  function fitView() {
    const pts = areas.flatMap(a => a.ring || []);
    if (!pts.length) return;
    const lngs = pts.map(p => p[0]), lats = pts.map(p => p[1]);
    const minLng = Math.min(...lngs), maxLng = Math.max(...lngs);
    const minLat = Math.min(...lats), maxLat = Math.max(...lats);
    state.center = [(minLng + maxLng) / 2, (minLat + maxLat) / 2];
    const lngSpan = Math.max((maxLng - minLng) * 1.3, 0.01);
    const latSpan = Math.max((maxLat - minLat) * 1.3, 0.008);
    state.lngSpan = Math.max(lngSpan, latSpan * W / H);
    resetView();
    renderAll();
  }

  function destroy() {
    window.removeEventListener('mouseup', onMouseUp);
    window.removeEventListener('resize', onResize);
    if (svg) svg.remove();
    if (legend) legend.remove();
    svg = null;
    legend = null;
  }

  return {
    mode: 'grid',
    init, render, startDraw, finishDraw, startEdit, finishEdit, fitView, destroy,
    isDrawing: () => drawing,
    isEditing: () => Boolean(editingKey),
  };
}
