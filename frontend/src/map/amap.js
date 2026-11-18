/**
 * 高德地图 JS API 2.0 适配器。
 *
 * 合规：底图使用合规白名单内的高德地图；Key / 安全密钥由使用者自行申请，
 * 通过 VITE_ 环境变量注入，仓库内不含任何有效 Key。未配置时上层会降级到
 * grid 适配器（无底图坐标画板），本模块不会被加载。
 *
 * 适配器对外的所有几何都是 WGS84；GCJ-02 转换只发生在这一层内部。
 */
import { toGcj02Path, toWgs84Path } from '../geo/coord.js';

const LOADER_URL = 'https://webapi.amap.com/loader.js';
const COLOR = { zone: '#1565C0', nofly: '#C62828' };

function loadScript(src) {
  return new Promise((resolve, reject) => {
    const s = document.createElement('script');
    s.src = src;
    s.async = true;
    s.onload = resolve;
    s.onerror = () => reject(new Error('高德 JS API Loader 加载失败，请检查网络'));
    document.head.appendChild(s);
  });
}

export function createAmapAdapter({ container, credentials, center, callbacks }) {
  let AMap = null;
  let map = null;
  let mapDiv = null;
  let mouseTool = null;
  let editor = null;
  let polygons = new Map();   // key -> AMap.Polygon
  let areas = [];
  let activeKey = null;
  let drawing = false;
  let editingKey = null;

  const { key, securityCode } = credentials;
  if (!key || !securityCode) throw new Error('缺少高德 Key 或安全密钥');

  async function init() {
    // 安全密钥必须在 loader 之前设置
    window._AMapSecurityConfig = { securityJsCode: securityCode };
    if (!window.AMapLoader) await loadScript(LOADER_URL);
    AMap = await window.AMapLoader.load({
      key,
      version: '2.0',
      plugins: ['AMap.MouseTool', 'AMap.PolygonEditor'],
    });
    // 高德 JS API 要求地图容器必须是 div；上层传入的 #map 是 <main>，
    // 直接传会抛 "Map container div not exist" 并触发降级。这里在适配器
    // 内部铺一层填满的 div 作为真正的地图容器，页面结构保持不变。
    mapDiv = document.createElement('div');
    mapDiv.style.position = 'absolute';
    mapDiv.style.inset = '0';
    container.appendChild(mapDiv);
    map = new AMap.Map(mapDiv, {
      zoom: 11,
      center: toGcj02Path([center])[0],
      viewMode: '2D',
    });
    mouseTool = new AMap.MouseTool(map);
    mouseTool.on('draw', event => {
      const path = event.obj.getPath().map(p => [p.lng, p.lat]);
      map.remove(event.obj);
      drawing = false;
      if (path.length < 3) {
        callbacks.onError?.('至少需要 3 个顶点');
        return;
      }
      callbacks.onDraw?.(toWgs84Path(path));
    });
    return 'amap';
  }

  function styleFor(area) {
    const color = COLOR[area.kind] || COLOR.zone;
    return {
      strokeColor: color,
      strokeWeight: area.key === activeKey ? 3 : 2,
      fillColor: color,
      fillOpacity: area.serverId ? 0.16 : 0.26,
      cursor: 'pointer',
      bubble: true,
      // 已落库区域用虚线区分本地草稿
      strokeStyle: area.serverId ? 'dashed' : 'solid',
    };
  }

  function render(nextAreas, nextActiveKey = activeKey) {
    areas = nextAreas || [];
    activeKey = nextActiveKey;
    polygons.forEach(p => map.remove(p));
    polygons = new Map();
    for (const area of areas) {
      if (!area.ring || area.ring.length < 3) continue;
      const polygon = new AMap.Polygon({
        path: toGcj02Path(area.ring),
        ...styleFor(area),
      });
      polygon.on('click', () => callbacks.onSelect?.(area.key));
      map.add(polygon);
      polygons.set(area.key, polygon);
    }
  }

  function startDraw() {
    finishEdit();
    drawing = true;
    mouseTool.polygon({
      strokeColor: COLOR.zone, strokeWeight: 2,
      fillColor: COLOR.zone, fillOpacity: 0.2,
    });
  }

  function finishDraw() {
    if (!drawing) return;
    drawing = false;
    try { mouseTool.close(false); } catch { /* 某些版本无 close */ }
  }

  function startEdit(key) {
    const polygon = polygons.get(key);
    if (!polygon) return false;
    finishEdit();
    editingKey = key;
    editor = new AMap.PolygonEditor(map, polygon);
    editor.open();
    return true;
  }

  function finishEdit() {
    if (!editor) return;
    const polygon = polygons.get(editingKey);
    if (polygon) {
      const path = polygon.getPath().map(p => [p.lng, p.lat]);
      callbacks.onPathChange?.(editingKey, toWgs84Path(path));
    }
    editor.close();
    editor = null;
    editingKey = null;
  }

  function fitView() {
    if (polygons.size) map.setFitView([...polygons.values()]);
  }

  function destroy() {
    finishEdit();
    finishDraw();
    if (map) map.destroy();
    map = null;
    // 初始化失败触发降级时也必须移除，避免空 div 残留在 grid 画板里
    mapDiv?.remove();
    mapDiv = null;
  }

  return {
    mode: 'amap',
    init, render, startDraw, finishDraw, startEdit, finishEdit, fitView, destroy,
    isDrawing: () => drawing,
    isEditing: () => Boolean(editor),
  };
}
