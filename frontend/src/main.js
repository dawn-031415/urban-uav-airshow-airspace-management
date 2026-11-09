/**
 * 应用入口：组装 API 客户端、登录视图与区域登记工作台。
 *
 * 后端默认通过 Vite 代理访问（/api -> http://localhost:8000）。
 */
import './styles.css';
import { config, MAP_MODE } from './config.js';
import { createHttpClient, makeLocalStorageStore } from './api/http.js';
import { createAuthService } from './api/auth.js';
import { createAreaService } from './api/areas.js';
import { mountLogin } from './views/login.js';
import { mountWorkbench } from './views/workbench.js';
import { $, setStatus } from './ui.js';

const storage = makeLocalStorageStore();
const client = createHttpClient({ baseUrl: config.apiBase, storage });
const auth = createAuthService(client, storage);
const areaService = createAreaService(client, config.apiBase);

function showLogin() {
  $('workbenchView').hidden = true;
  $('loginView').hidden = false;
}

const workbench = mountWorkbench({
  auth,
  areaService,
  config,
  mapMode: MAP_MODE,
  onLogout: () => {
    showLogin();
    login.focus();
    setStatus('已退出登录');
  },
});

const login = mountLogin({
  auth,
  onSuccess: async me => {
    try {
      await workbench.enter(me);
    } catch (err) {
      workbench.leave();
      showLogin();
      throw err;   // 交给登录视图展示错误
    }
  },
});

async function boot() {
  if (auth.isLoggedIn()) {
    try {
      const me = await auth.me();
      await workbench.enter(me);
      return;
    } catch (err) {
      auth.logout();
      login.showError(`登录状态已失效：${err.message}，请重新登录`);
    }
  }
  showLogin();
  login.focus();
}

boot();
