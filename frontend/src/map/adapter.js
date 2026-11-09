/**
 * 地图适配器工厂：优先高德地图，缺 Key 或初始化失败时自动降级到无底图画板。
 * 上层只依赖统一接口，不感知具体底图实现。
 */
import { createAmapAdapter } from './amap.js';
import { createGridAdapter } from './grid.js';

/**
 * @returns {Promise<{adapter: object, mode: string, fallbackReason: string|null}>}
 */
export async function initAdapter(options) {
  const { mode, callbacks, credentials } = options;
  if (mode === 'amap') {
    let amapAdapter;
    try {
      amapAdapter = createAmapAdapter(options);
      await amapAdapter.init();
      return { adapter: amapAdapter, mode: 'amap', fallbackReason: null };
    } catch (err) {
      try { amapAdapter?.destroy?.(); } catch { /* ignore */ }
      const reason = err?.message || String(err);
      callbacks.onError?.(`高德地图不可用，已降级为无底图坐标画板：${reason}`);
      const adapter = createGridAdapter(options);
      await adapter.init();
      return { adapter, mode: 'grid', fallbackReason: reason };
    }
  }
  const reason = credentials?.key ? null : '未配置高德 Key，使用无底图坐标画板';
  const adapter = createGridAdapter(options);
  await adapter.init();
  return { adapter, mode: 'grid', fallbackReason: reason };
}
