/**
 * 浏览器运行期配置。
 *
 * 只在 Vite 构建链里被 import；Node 端的单测与闭环脚本不依赖本模块
 * （它们直接把 baseUrl 注入 api/http.js），因此这里对 import.meta.env 做了兜底。
 */
const env = import.meta.env ?? {};

const str = (value, fallback = '') =>
  (typeof value === 'string' ? value.trim() : fallback);

const PLACEHOLDER_PREFIX = '请在';

export const config = Object.freeze({
  apiBase: str(env.VITE_API_BASE, '/api').replace(/\/+$/, ''),
  amapKey: str(env.VITE_AMAP_KEY),
  amapSecurityCode: str(env.VITE_AMAP_SECURITY_CODE),
  /** 演示用中心点，WGS84；与 seed_demo 的虚构基准点一致 */
  mapCenter: [120.15, 30.25],
  /** 无底图画板的默认经纬度跨度（度） */
  mapSpan: 0.24,
});

/** 是否已由使用者配置有效的高德 Key（占位符不算）。 */
export function hasAmapCredentials() {
  const { amapKey: key, amapSecurityCode: code } = config;
  return Boolean(
    key && code &&
    !key.startsWith(PLACEHOLDER_PREFIX) &&
    !code.startsWith(PLACEHOLDER_PREFIX),
  );
}

/** 'amap' = 高德底图；'grid' = 无底图坐标画板（合规降级，不含任何地理要素）。 */
export const MAP_MODE = hasAmapCredentials() ? 'amap' : 'grid';
