/**
 * 应用入口：组装 API 客户端、登录视图与两个业务视图。
 *
 * - 区域登记工作台：空域 / 禁飞区的绘制与落库闭环
 * - 申请预审流程：草稿 -> 冲突预检 -> 提交申报 -> 内部预审 -> 归档
 *
 * 后端默认通过 Vite 代理访问（/api -> http://localhost:8000）。
 */
import './styles.css';
import './flow.css';
import './console.css';
import { config, MAP_MODE } from './config.js';
import { createHttpClient, makeLocalStorageStore } from './api/http.js';
import { createAuthService } from './api/auth.js';
import { createAreaService } from './api/areas.js';
import { createApplicationService } from './api/applications.js';
import { mountLogin } from './views/login.js';
import { mountWorkbench } from './views/workbench.js';
import { mountFlow } from './views/flow.js';
import { mountConsole } from './views/console.js';
import { mountCommand } from './views/command.js';
import { mountAccountReview } from './views/account-review.js';
import { mountReviewerManagement } from './views/reviewer-management.js';
import { $, setStatus } from './ui.js';
import { PORTAL, guardPortal, isInternalUser } from './roles.js';

// 入口脚本成功执行：关闭 index.html 里的「启动方式」兜底提示（若有）。
// 若任一 import 失败，本行不会执行，兜底看门狗会给出正确的打开方式。
window.__APP_BOOTED__ = true;
window.__hideBootGuide?.();

const storage = makeLocalStorageStore();
const client = createHttpClient({ baseUrl: config.apiBase, storage });
const auth = createAuthService(client, storage);
const areaService = createAreaService(client, config.apiBase);
const applicationService = createApplicationService(client, config.apiBase);

const VIEWS = ['console', 'areas', 'flow', 'command'];
// 区域登记面板沿用原型历史 id（areaPanel 单数），其余与视图名一致。
// 不要用 `${view}Panel` 拼接：'areas' 会拼出不存在的 areasPanel，
// 导致该面板永远无法被隐藏，与运行概览叠在一起显示。
const PANEL_IDS = {
  console: 'consolePanel',
  areas: 'areaPanel',
  flow: 'flowPanel',
  command: 'commandPanel',
};
let activeView = 'console';

/** 顶栏导航：四个视图共用同一套顶栏、JWT 会话与状态栏。 */
function setView(name) {
  activeView = VIEWS.includes(name) ? name : 'console';
  for (const view of VIEWS) {
    const panel = $(PANEL_IDS[view]);
    if (panel) panel.hidden = view !== activeView;
  }
  document.querySelectorAll('.nav-tab').forEach(tab => {
    const on = tab.dataset.view === activeView;
    tab.classList.toggle('active', on);
    if (on) tab.setAttribute('aria-current', 'page');
    else tab.removeAttribute('aria-current');
  });
  if (activeView === 'flow') {
    flow.activate();
    setStatus('主业务流程：草稿 → 合规预检 → 提交申报 → 内部预审 → 结果归档');
  } else if (activeView === 'console') {
    consoleView.activate();
    accountReview.activate();
    reviewerManagement.activate();
    setStatus('运行概览：KPI / 合规预审 / 材料核验 / 规则配置');
  } else if (activeView === 'command') {
    commandView.activate();
    setStatus('指挥中心：坐标网格与业务标记，不含地图底图');
  }
}

/** 角色守卫：申请者不得进入内部工作台，自动回到申请者服务门户。 */
function redirectIfWrongPortal(me) {
  const target = guardPortal(me, PORTAL.INTERNAL);
  if (!target) return false;
  window.location.assign(target);
  return true;
}

function clearReviewInbox() {
  const badge = $('pendingReviewBadge');
  const banner = $('cReviewBanner');
  if (badge) badge.hidden = true;
  if (banner) banner.hidden = true;
}

/** 待预审入口只对内部人员显示，数量来自真实预审队列。 */
async function refreshReviewInbox(me) {
  if (!isInternalUser(me)) { clearReviewInbox(); return; }
  try {
    // reviewQueue() 经 listPaged 返回已展开的申请数组；兼容未来若改成分页对象。
    const queue = await applicationService.reviewQueue();
    const count = Array.isArray(queue) ? queue.length : (queue?.count ?? 0);
    const badge = $('pendingReviewBadge');
    if (badge) {
      badge.textContent = `待预审 ${count}`;
      badge.hidden = false;
    }
    const banner = $('cReviewBanner');
    const counter = banner?.querySelector('.review-banner-count');
    if (banner && counter) {
      counter.textContent = String(count);
      banner.hidden = false;
    }
  } catch {
    clearReviewInbox();
  }
}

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
    flow.leave();
    consoleView.leave();
    commandView.leave();
    accountReview.leave();
    reviewerManagement.leave();
    setView('console');
    clearReviewInbox();
    showLogin();
    login.focus();
    setStatus('已退出登录');
  },
});

const flow = mountFlow({
  service: applicationService,
  config,
});

const consoleView = mountConsole({ service: applicationService, config, client });
const commandView = mountCommand({ client });
const accountReview = mountAccountReview({ client });
const reviewerManagement = mountReviewerManagement({ client });

const login = mountLogin({
  auth,
  onSuccess: async me => {
    if (redirectIfWrongPortal(me)) return;
    try {
      await workbench.enter(me);
      // 附加视图加载失败不应把已登录的用户踢回登录页
      for (const [label, view] of [
        ['申请流程', flow], ['运行概览', consoleView], ['指挥中心', commandView],
        ['注册账号预审', accountReview], ['内部预审员管理', reviewerManagement],
      ]) {
        try { await view.enter(me); }
        catch (err) { setStatus(`${label}数据加载失败：${err.message}`, 'error'); }
      }
      setView('console');
      await refreshReviewInbox(me);
    } catch (err) {
      workbench.leave();
      flow.leave();
      consoleView.leave();
      commandView.leave();
      accountReview.leave();
      reviewerManagement.leave();
      showLogin();
      throw err;   // 交给登录视图展示错误
    }
  },
});

document.querySelectorAll('.nav-tab').forEach(tab => {
  tab.addEventListener('click', () => setView(tab.dataset.view));
});
$('cBtnGoReview')?.addEventListener('click', () => setView('flow'));

async function boot() {
  if (auth.isLoggedIn()) {
    try {
      const me = await auth.me();
      if (redirectIfWrongPortal(me)) return;
      await workbench.enter(me);
      for (const [label, view] of [
        ['申请流程', flow], ['运行概览', consoleView], ['指挥中心', commandView],
        ['注册账号预审', accountReview], ['内部预审员管理', reviewerManagement],
      ]) {
        try { await view.enter(me); }
        catch (err) { setStatus(`${label}数据加载失败：${err.message}`, 'error'); }
      }
      setView('console');
      await refreshReviewInbox(me);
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
