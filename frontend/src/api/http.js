/**
 * 极简 HTTP 客户端：Bearer 注入、401 自动刷新、DRF 错误归一化。
 *
 * 不依赖 window / import.meta，浏览器与 Node 脚本共用同一份实现，
 * 便于 scripts/verify-closure.mjs 复用真实请求逻辑。
 */

export class ApiError extends Error {
  constructor(message, { status = 0, payload = null } = {}) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.payload = payload;
  }
}

/** 把 DRF 的错误响应翻译成中文可读文本。 */
export function formatError(status, data) {
  const detail = data && typeof data === 'object' ? data.detail : null;
  if (status === 401) return '登录已过期或凭据无效，请重新登录';
  if (status === 403) return '无权限：写入端点仅内部预审员 / 系统管理员可用';
  if (status === 404) return '资源不存在或已被删除';
  if (detail) return typeof detail === 'string' ? detail : JSON.stringify(detail);
  if (data && typeof data === 'object') {
    const parts = [];
    for (const [field, value] of Object.entries(data)) {
      const msg = Array.isArray(value) ? value.join('；') : String(value);
      parts.push(`${field}：${msg}`);
    }
    if (parts.length) return parts.join('\n');
  }
  return `请求失败（HTTP ${status}）`;
}

export function makeMemoryStore(initial = {}) {
  let access = initial.access || null;
  let refresh = initial.refresh || null;
  return {
    getAccess: () => access,
    getRefresh: () => refresh,
    setPair: (a, r) => { access = a; refresh = r ?? refresh; },
    clear: () => { access = null; refresh = null; },
  };
}

export function makeLocalStorageStore() {
  const KEY = 'airspace.auth';
  const read = () => {
    try { return JSON.parse(localStorage.getItem(KEY) || '{}'); }
    catch { return {}; }
  };
  return {
    getAccess: () => read().access || null,
    getRefresh: () => read().refresh || null,
    setPair: (access, refresh) =>
      localStorage.setItem(KEY, JSON.stringify({ access, refresh })),
    clear: () => localStorage.removeItem(KEY),
  };
}

async function parseBody(res) {
  if (res.status === 204) return null;
  const text = await res.text();
  if (!text) return null;
  try { return JSON.parse(text); }
  catch { return text; }
}

/**
 * @param {object} options
 * @param {string} options.baseUrl  例如 '/api' 或 'http://localhost:8000/api'
 * @param {object} options.storage 见 makeMemoryStore / makeLocalStorageStore
 * @param {Function} [options.fetchImpl] 注入 fetch，便于测试
 */
export function createHttpClient({ baseUrl, storage, fetchImpl }) {
  const f = fetchImpl || ((...args) => globalThis.fetch(...args));
  const urlOf = path =>
    (/^https?:\/\//.test(path) ? path : `${baseUrl}${path.startsWith('/') ? '' : '/'}${path}`);

  async function tryRefresh() {
    const token = storage.getRefresh();
    if (!token) return false;
    try {
      const res = await f(urlOf('/auth/token/refresh/'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({ refresh: token }),
      });
      const data = await parseBody(res);
      if (!res.ok || !data?.access) return false;
      storage.setPair(data.access, data.refresh || token);
      return true;
    } catch {
      return false;
    }
  }

  async function request(path, options = {}) {
    const {
      method = 'GET', body, auth = true, retry = true,
      headers = {}, responseType = 'json',
    } = options;
    const h = { Accept: responseType === 'blob' ? '*/*' : 'application/json', ...headers };
    const isForm = typeof FormData !== 'undefined' && body instanceof FormData;
    if (body !== undefined && !isForm) h['Content-Type'] = 'application/json';
    if (auth) {
      const token = storage.getAccess();
      if (token) h.Authorization = `Bearer ${token}`;
    }
    const payload = body === undefined ? undefined
      : (isForm ? body : JSON.stringify(body));

    let res;
    try {
      res = await f(urlOf(path), { method, headers: h, body: payload });
    } catch (err) {
      throw new ApiError(
        `无法连接后端（${baseUrl}）：${err.message}。请检查后端服务是否已启动，或代理配置是否正确`,
        { status: 0 },
      );
    }

    if (res.status === 401 && auth && retry && await tryRefresh()) {
      return request(path, { ...options, retry: false });
    }

    if (!res.ok) {
      const data = await parseBody(res);
      throw new ApiError(formatError(res.status, data),
        { status: res.status, payload: data });
    }
    // PDF 等二进制响应不能走 parseBody（会把字节流当文本解析）。
    if (responseType === 'blob') return res.blob();
    return parseBody(res);
  }

  return {
    request,
    get: (path, options) => request(path, { ...options, method: 'GET' }),
    getBlob: (path, options) => request(path,
      { ...options, method: 'GET', responseType: 'blob' }),
    post: (path, body, options) => request(path, { ...options, method: 'POST', body }),
    put: (path, body, options) => request(path, { ...options, method: 'PUT', body }),
    patch: (path, body, options) => request(path, { ...options, method: 'PATCH', body }),
    del: (path, options) => request(path, { ...options, method: 'DELETE' }),
  };
}
