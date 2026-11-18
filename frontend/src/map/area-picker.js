/**
 * 飞行区域选区画板。
 *
 * 与区域登记工作台的双底图适配器不同，这里只做「单个飞行区域 + 参考图层」：
 * 把已登记的可申请空域 / 禁飞区画成虚线参考轮廓，让申请人直观看到
 * C-01（禁飞区）与 C-05（超出可飞空域）的判定依据。
 *
 * 不含底图瓦片、国界、行政区划或地名，仅经纬度网格，不是地图产品。
 * 对外几何一律 WGS84 未闭合顶点环（与 src/geo/geometry.js 的约定一致）。
 */
import { validateRing, ringAreaM2, round } from '../geo/geometry.js';

const NS = 'http://www.w3.org/2000/svg';
const COLOR = {
  zone: '#4DA3FF',
  nofly: '#FF6B6B',
  area: '#5EEAD4',
};

function svgEl(tag, attrs = {}, parent = null) {
  const node = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  if (parent) parent.appendChild(node);
  return node;
}

export function createAreaPicker({ container, center = [120.15, 30.25], span = 0.16,
  onChange, onError, onHover, onStats }) {
  let svg = null;
  let W = 800, H = 480;
  let view = null;
  let refs = [];
  let ring = [];
  let draftPts = [];
  let drawing = false;
  let readonly = false;
  const state = { center: [...center], lngSpan: span };

  function measure() {
    W = Math.max(container.clientWidth || 800, 320);
    H = Math.max(container.clientHeight || 480, 240);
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
    round(view.minLng + x / W * (view.maxLng - view.minLng)),
    round(view.maxLat - y / H * (view.maxLat - view.minLat)),
  ];
  const points = r => (r || [])
    .map(p => project(p).map(n => n.toFixed(1)).join(',')).join(' ');

  function localPoint(ev) {
    const rect = svg.getBoundingClientRect();
    return [
      (ev.clientX - rect.left) / rect.width * W,
      (ev.clientY - rect.top) / rect.height * H,
    ];
  }

  function drawGrid() {
    const step = (view.maxLng - view.minLng) / 10;
    const lng0 = Math.ceil(view.minLng / step) * step;
    for (let lng = lng0, i = 0; lng <= view.maxLng; lng += step, i++) {
      const x = project([lng, view.minLat])[0];
      svgEl('line', { x1: x, y1: 0, x2: x, y2: H, class: 'picker-grid' }, svg);
      if (i % 2 === 0) {
        svgEl('text', { x: x + 4, y: 15, class: 'picker-label' }, svg)
          .textContent = `${lng.toFixed(3)}°E`;
      }
    }
    const lat0 = Math.ceil(view.minLat / step) * step;
    for (let lat = lat0, i = 0; lat <= view.maxLat; lat += step, i++) {
      const y = project([view.minLng, lat])[1];
      svgEl('line', { x1: 0, y1: y, x2: W, y2: y, class: 'picker-grid' }, svg);
      if (i % 2 === 0) {
        svgEl('text', { x: 5, y: y - 4, class: 'picker-label' }, svg)
          .textContent = `${lat.toFixed(3)}°N`;
      }
    }
  }

  function renderAll() {
    if (!svg || !view) return;
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    svg.setAttribute('preserveAspectRatio', 'none');
    svg.setAttribute('class', `picker-canvas${drawing ? ' drawing' : ''}`);
    svg.replaceChildren();
    drawGrid();

    // 参考图层：可申请空域（蓝）/ 禁飞区（红），均只画轮廓，避免与选区混淆
    for (const ref of refs) {
      if (!ref.ring || ref.ring.length < 3) continue;
      const color = ref.kind === 'nofly' ? COLOR.nofly : COLOR.zone;
      svgEl('polygon', {
        points: points(ref.ring),
        class: `picker-ref ${ref.kind}`,
        fill: color, stroke: color,
      }, svg);
      const c = ref.ring.reduce((s, p) => [s[0] + p[0] / ref.ring.length,
        s[1] + p[1] / ref.ring.length], [0, 0]);
      const [tx, ty] = project(c);
      svgEl('text', { x: tx, y: ty, class: 'picker-ref-label' }, svg)
        .textContent = ref.name || '';
    }

    // 当前飞行区域
    if (ring.length >= 3) {
      svgEl('polygon', {
        points: points(ring), class: 'picker-area',
        fill: COLOR.area, stroke: COLOR.area,
      }, svg);
      ring.forEach(p => {
        const [x, y] = project(p);
        svgEl('circle', { cx: x, cy: y, r: 3.4, class: 'picker-vertex' }, svg);
      });
    }

    // 绘制中的草稿线
    if (drawing && draftPts.length) {
      if (draftPts.length > 1) {
        svgEl('polyline', { points: points(draftPts), class: 'picker-draft-line' }, svg);
      }
      draftPts.forEach(p => {
        const [x, y] = project(p);
        svgEl('circle', { cx: x, cy: y, r: 4, class: 'picker-draft-dot' }, svg);
      });
    }

    onStats?.({
      vertices: ring.length,
      ring: ring.map(p => [...p]),
      areaKm2: ring.length >= 3 ? ringAreaM2(ring) / 1e6 : 0,
      drawing: drawing,
    });
  }

  function onClick(ev) {
    if (!drawing || readonly) return;
    draftPts.push(unproject(...localPoint(ev)));
    renderAll();
  }

  function onMove(ev) {
    if (!svg || !view) return;
    const [x, y] = localPoint(ev);
    onHover?.(unproject(x, y));
  }

  function onResize() { resetView(); renderAll(); }

  async function init() {
    resetView();
    svg = svgEl('svg', { class: 'picker-canvas' }, container);
    svg.addEventListener('click', onClick);
    svg.addEventListener('mousemove', onMove);
    svg.addEventListener('dblclick', ev => { ev.preventDefault(); finishDraw(); });
    svg.addEventListener('contextmenu', ev => { ev.preventDefault(); finishDraw(); });
    window.addEventListener('resize', onResize);
    renderAll();
    return 'picker';
  }

  function setReferences(list) {
    refs = Array.isArray(list) ? list : [];
    renderAll();
  }

  function setRing(next) {
    ring = Array.isArray(next) ? next.map(p => [Number(p[0]), Number(p[1])]) : [];
    drawing = false;
    draftPts = [];
    renderAll();
  }

  function startDraw() {
    if (readonly) return false;
    drawing = true;
    draftPts = [];
    renderAll();
    return true;
  }

  function finishDraw() {
    if (!drawing) return;
    drawing = false;
    // 双击会先派发两次 click，去掉连续重复点
    const pts = draftPts.filter((p, i) =>
      i === 0 || p[0] !== draftPts[i - 1][0] || p[1] !== draftPts[i - 1][1]);
    draftPts = [];
    const check = validateRing(pts);
    if (!check.ok) {
      renderAll();
      onError?.(`至少需要 3 个不重复的顶点：${check.reason}`);
      return;
    }
    ring = pts;
    renderAll();
    onChange?.(ring.map(p => [...p]));
  }

  function clear() {
    ring = [];
    drawing = false;
    draftPts = [];
    renderAll();
    onChange?.([]);
  }

  function fit() {
    const pts = [...ring, ...refs.flatMap(r => r.ring || [])];
    if (!pts.length) { resetView(); renderAll(); return; }
    const lngs = pts.map(p => p[0]), lats = pts.map(p => p[1]);
    const minLng = Math.min(...lngs), maxLng = Math.max(...lngs);
    const minLat = Math.min(...lats), maxLat = Math.max(...lats);
    state.center = [(minLng + maxLng) / 2, (minLat + maxLat) / 2];
    const lngSpan = Math.max((maxLng - minLng) * 1.25, 0.02);
    const latSpan = Math.max((maxLat - minLat) * 1.25, 0.016);
    state.lngSpan = Math.max(lngSpan, latSpan * W / H);
    resetView();
    renderAll();
  }

  function destroy() {
    window.removeEventListener('resize', onResize);
    if (svg) svg.remove();
    svg = null;
  }

  return {
    init, render: renderAll, setReferences, setRing, getRing: () => ring.map(p => [...p]),
    startDraw, finishDraw, clear, fit, destroy,
    setReadonly: v => { readonly = Boolean(v); if (readonly && drawing) { drawing = false; draftPts = []; renderAll(); } },
    isDrawing: () => drawing,
  };
}
