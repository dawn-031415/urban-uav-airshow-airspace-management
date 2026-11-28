/**
 * 申请者服务门户入口。
 *
 * 与内部工作台（src/main.js）完全独立：独立 HTML、独立视觉、独立导航，
 * 但共用同一套 API 客户端与角色判定，避免出现两套权限逻辑。
 */
import './applicant.css';
import { config } from './config.js';
import { createHttpClient, makeLocalStorageStore } from './api/http.js';
import { createAuthService } from './api/auth.js';
import { createApplicationService } from './api/applications.js';
import { createComplianceService } from './api/compliance.js';
import { mountApplicantPortal } from './views/applicant-portal.js';
import { PORTAL, guardPortal } from './roles.js';
import { $ } from './ui.js';

// 入口脚本执行成功：关闭 applicant.html 的启动兜底提示。
window.__APPLICANT_BOOTED__ = true;

const storage = makeLocalStorageStore();
const client = createHttpClient({ baseUrl: config.apiBase, storage });
const auth = createAuthService(client, storage);
const applicationService = createApplicationService(client, config.apiBase);
const complianceService = createComplianceService(client);

const portal = mountApplicantPortal({
  auth, client, applicationService, complianceService, config,
});

$('apBtnLogout')?.addEventListener('click', () => portal.onLogout());

async function boot() {
  if (auth.isLoggedIn()) {
    try {
      const me = await auth.me();
      // 内部人员误入申请者门户时回到工作台，避免两套界面串用。
      const target = guardPortal(me, PORTAL.APPLICANT);
      if (target) { window.location.assign(target); return; }
      await portal.enter(me);
      return;
    } catch (err) {
      auth.logout();
      portal.showError(`登录状态已失效：${err.message}，请重新登录`);
    }
  }
  portal.showLogin();
  portal.focus();
}

boot();
