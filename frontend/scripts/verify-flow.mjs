/**
 * 主业务流程 UI 闭环验证（jsdom + 内存后端）。
 *
 * 不连真实数据库，用内存 mock 复刻 DRF 的响应结构（含 409 阻断明细），
 * 在真实 DOM 上跑完整链路：
 *   申请者：草稿 -> 合规预检（C-01~C-08 + CMP-*） -> 提交申报 -> 阻断级冲突被拒
 *   内部预审员：队列 -> 预审意见校验 -> 退回 -> 留痕
 *   申请者：退回修改 -> 编辑 -> 重新提交
 *   内部预审员：预审通过 -> 归档
 *
 * 用法：npm run verify:flow
 */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { JSDOM } from 'jsdom';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '..');
const html = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf-8')
  .replace(/<script type="module"[^>]*><\/script>/g, '');

const { createHttpClient, makeMemoryStore } = await import('../src/api/http.js');
const { createApplicationService } = await import('../src/api/applications.js');
const { mountFlow } = await import('../src/views/flow.js');

const ME = {
  applicant: { id: 1, username: 'applicant01', real_name: '张三', role: 'applicant',
    role_display: '申请者', is_reviewer: false, is_admin: false },
  reviewer: { id: 2, username: 'reviewer01', real_name: '王五', role: 'reviewer',
    role_display: '内部预审员', is_reviewer: true, is_admin: false },
};

const ZONE_RING = [
  [120.13, 30.227], [120.17, 30.227], [120.17, 30.273], [120.13, 30.273], [120.13, 30.227],
];
const NOFLY_RING = [
  [120.176, 30.285], [120.184, 30.285], [120.184, 30.295], [120.176, 30.295], [120.176, 30.285],
];

/** 内存后端：只实现本次流程会走到的端点，响应形状与 DRF 一致。 */
function createMockBackend() {
  const state = { apps: new Map(), seq: 100, noSeq: 1, logs: [], actor: ME.applicant };
  const iso = () => new Date().toISOString();
  const paged = list => ({ count: list.length, next: null, previous: null, results: list });
  const reply = (status, data) => ({
    status, ok: status >= 200 && status < 300,
    text: async () => (data == null ? '' : JSON.stringify(data)),
  });
  const log = (action, detail) => state.logs.unshift({
    id: state.logs.length + 1, action, actor: state.actor.id,
    actor_name: state.actor.real_name, detail, created_at: iso(),
  });

  function conflictOf(app) {
    if (String(app.title).includes('BLOCK')) {
      return {
        level: 'blocking', blocked: true, checked_at: iso(), rule_version: 'v1',
        items: [{ code: 'C-05', level: 'blocking',
          message: '申请区域未完全落在任一可申请空域内',
          ref_type: 'airspace_zone', ref_id: null, ref_name: '可申请空域' }],
      };
    }
    if (String(app.title).includes('WARN')) {
      return {
        level: 'warning', blocked: false, checked_at: iso(), rule_version: 'v1',
        items: [{ code: 'C-08', level: 'warning', message: '距起飞不足 24 小时',
          ref_type: 'application', ref_id: null, ref_name: '申报时限' }],
      };
    }
    return { level: 'none', blocked: false, checked_at: iso(), rule_version: 'v1', items: [] };
  }

  const appById = m => {
    const id = Number(m[1]);
    return state.apps.get(id);
  };

  async function fetchImpl(url, opts = {}) {
    const u = new URL(url, 'http://mock.invalid');
    const p = u.pathname.replace(/^\/api/, '');
    const method = opts.method || 'GET';
    const body = typeof opts.body === 'string' ? JSON.parse(opts.body) : {};
    const all = [...state.apps.values()];

    if (p === '/auth/me/') return reply(200, state.actor);
    if (p === '/zones/' || p === '/zones') {
      return reply(200, paged([{
        id: 1, code: 'ZONE-A', name: '中心表演核心区', zone_type: 'free',
        max_altitude_m: 120, boundary: { type: 'MultiPolygon', coordinates: [[ZONE_RING]] },
      }]));
    }
    if (p === '/no-fly-zones/' || p === '/no-fly-zones') {
      return reply(200, paged([{
        id: 1, name: '演示机场净空保护区', category: 'airport',
        boundary: { type: 'MultiPolygon', coordinates: [[NOFLY_RING]] },
      }]));
    }
    if (p === '/operation-logs/' || p === '/operation-logs') {
      return reply(200, paged(state.logs.slice(0, 20)));
    }
    if (p === '/applications/review-queue/') {
      return reply(200, paged(all.filter(a => a.status === 'submitted')));
    }
    if (p === '/applications/' || p === '/applications') {
      if (method === 'GET') {
        const status = u.searchParams.get('status');
        return reply(200, paged(status ? all.filter(a => a.status === status) : all));
      }
      if (method === 'POST') {
        const id = ++state.seq;
        const app = {
          id, application_no: null, status: 'draft', conflict_level: 'unchecked',
          conflict_snapshot: null, submitted_at: null, decided_at: null,
          created_at: iso(), updated_at: iso(),
          applicant_info: { id: state.actor.id, username: state.actor.username,
            real_name: state.actor.real_name },
          zone_info: null, reviews: [], attachments: [],
          drones: (body.drones || []).map((d, i) => ({ id: i + 1, ...d })),
          purpose_display: '商业表演',
          ...body,
        };
        state.apps.set(id, app);
        log('application.create', { title: app.title });
        return reply(201, app);
      }
    }
    let m = p.match(/^\/applications\/(\d+)\/$/);
    if (m) {
      const app = appById(m);
      if (!app) return reply(404, { detail: '不存在' });
      if (method === 'GET') return reply(200, app);
      if (method === 'PUT') {
        if (app.status !== 'draft') return reply(409, { detail: '当前状态不允许该操作' });
        Object.assign(app, body, {
          drones: (body.drones || []).map((d, i) => ({ id: i + 1, ...d })),
          updated_at: iso(),
        });
        return reply(200, app);
      }
      if (method === 'DELETE') {
        if (app.status !== 'draft') return reply(409, { detail: '当前状态不允许该操作' });
        state.apps.delete(app.id);
        return reply(204, null);
      }
    }
    m = p.match(/^\/applications\/(\d+)\/(conflicts|submit|approve|reject|cancel|revise|attachments)\/$/);
    if (m) {
      const app = appById(m);
      if (!app) return reply(404, { detail: '不存在' });
      const action = m[2];
      if (action === 'conflicts') return reply(200, conflictOf(app));
      if (action === 'submit') {
        const check = conflictOf(app);
        if (check.blocked) return reply(409, { detail: check });
        app.conflict_level = check.level;
        app.conflict_snapshot = check;
        app.application_no = `FA20261109${String(state.noSeq++).padStart(4, '0')}`;
        app.submitted_at = iso();
        app.status = 'submitted';
        log('application.submit', { application_no: app.application_no });
        return reply(200, app);
      }
      if (action === 'approve' || action === 'reject') {
        if (app.status !== 'submitted') return reply(409, { detail: '当前状态不允许该操作' });
        if (!String(body.opinion || '').trim()) return reply(400, { opinion: '预审意见必填' });
        app.status = action === 'approve' ? 'approved' : 'rejected';
        app.decided_at = iso();
        app.reviews.push({
          id: app.reviews.length + 1, action, action_display: action === 'approve' ? '预审' : '退回',
          opinion: body.opinion, reviewer_name: state.actor.real_name,
          status_before: 'submitted', status_after: app.status, decided_at: app.decided_at,
        });
        log(`application.${action}`, { opinion: body.opinion });
        return reply(200, app);
      }
      if (action === 'cancel') {
        app.status = 'cancelled';
        log('application.cancel', {});
        return reply(200, app);
      }
      if (action === 'revise') {
        if (app.status !== 'rejected') return reply(409, { detail: '当前状态不允许该操作' });
        app.status = 'draft';
        app.application_no = null;
        app.submitted_at = null;
        log('application.revise', {});
        return reply(200, app);
      }
      if (action === 'attachments') return reply(201, { id: 1, original_name: 'plan.pdf' });
    }
    return reply(404, { detail: `未实现的路由 ${method} ${p}` });
  }

  return { fetchImpl, state, setActor: actor => { state.actor = actor; } };
}

let pass = 0, fail = 0;
const failures = [];
function check(name, fn) {
  try { fn(); pass += 1; console.log(`  [OK]   ${name}`); }
  catch (err) { fail += 1; failures.push(`${name}: ${err.message}`); console.log(`  [FAIL] ${name}: ${err.message}`); }
}
const tick = (ms = 0) => new Promise(r => setTimeout(r, ms));
async function waitFor(fn, label, timeout = 3000) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    if (fn()) {
      // 后端状态变化通常先于视图渲染，补一个事件循环让 async 收尾
      await tick(30);
      return true;
    }
    await tick(20);
  }
  throw new Error(`等待超时：${label}`);
}

function setVal($, id, value) {
  const el = $(id);
  el.value = value;
  el.dispatchEvent(new window.Event('input', { bubbles: true }));
  el.dispatchEvent(new window.Event('change', { bubbles: true }));
}
const click = ($, id) => $(id).dispatchEvent(new window.MouseEvent('click', { bubbles: true, cancelable: true }));
const clickAct = ($, act) => {
  const btn = [...$('actionBtns').querySelectorAll('button')].find(b => b.dataset.act === act);
  assert.ok(btn, `操作条缺少 ${act} 按钮`);
  btn.dispatchEvent(new window.MouseEvent('click', { bubbles: true, cancelable: true }));
};

/** 每次会话重建 DOM，模拟「换一个角色重新登录」。 */
async function openSession(role, backend) {
  const dom = new JSDOM(html, {
    url: 'http://127.0.0.1:5173/', pretendToBeVisual: true,
  });
  const { window } = dom;
  Object.assign(globalThis, {
    window,
    document: window.document,
    localStorage: window.localStorage,
    MouseEvent: window.MouseEvent,
    Event: window.Event,
    confirm: () => true,
  });
  window.confirm = () => true;
  backend.setActor(ME[role]);
  const storage = makeMemoryStore({ access: 'mock-access', refresh: 'mock-refresh' });
  const client = createHttpClient({ baseUrl: '/api', storage, fetchImpl: backend.fetchImpl });
  const service = createApplicationService(client, '/api');
  const flow = mountFlow({
    service,
    config: { mapCenter: [120.15, 30.25], mapSpan: 0.24 },
  });
  await flow.enter(ME[role]);
  const $ = id => window.document.getElementById(id);
  return { $, flow, window };
}

const backend = createMockBackend();

try {
  console.log('主业务流程 UI 闭环验证（jsdom + 内存后端，不写真实数据库）\n');

  /* ---------- 阶段 A：申请者 ---------- */
  console.log('阶段 A · 申请者：草稿 → 预检 → 提交 → 阻断级冲突');
  {
    const { $ } = await openSession('applicant', backend);
    check('流程步骤条渲染 5 步且停在「填写草稿」', () => {
      assert.equal($('flowSteps').querySelectorAll('.flow-step').length, 5);
      assert.match($('flowSteps').querySelector('.flow-step.current').textContent, /填写草稿/);
    });
    check('角色徽标显示申请端、预审决定区禁用', () => {
      assert.match($('flowRole').textContent, /申请端/);
      assert.equal($('btnApprove').disabled, true);
    });
    check('参考图层与空域下拉已载入', () => {
      assert.ok($('appZoneSelect').querySelectorAll('option').length >= 2);
      assert.ok($('flowMap').querySelector('svg'));
      assert.ok($('flowMap').querySelectorAll('.picker-ref').length >= 2);
    });

    click($, 'btnAppNew');
    setVal($, 'appTitle', '主流程闭环演示');
    const row = $('droneRows').querySelector('.drone-row');
    row.querySelector('[data-field="model_name"]').value = 'M300';
    row.querySelector('[data-field="model_name"]').dispatchEvent(new window.Event('input', { bubbles: true }));
    row.querySelector('[data-field="operator_name"]').value = '操作员甲';
    row.querySelector('[data-field="operator_name"]').dispatchEvent(new window.Event('input', { bubbles: true }));
    clickAct($, 'save');
    await waitFor(() => backend.state.apps.size === 1, '草稿落库');
    check('保存草稿后状态为草稿、生成列表项与操作按钮', () => {
      assert.equal($('appStatusPill').textContent, '草稿');
      assert.equal($('appList').querySelectorAll('.app-item').length, 1);
      assert.ok($('appSub').textContent.includes('草稿'));
    });
    const firstId = [...backend.state.apps.keys()][0];

    click($, 'btnPrecheck');
    await waitFor(() => $('conflictSummary').textContent.includes('未发现冲突'), '预检结果');
    check('合规预检展示「未发现冲突」并推进到步骤 2', () => {
      assert.match($('conflictSummary').textContent, /未发现冲突/);
      assert.match($('flowSteps').querySelector('.flow-step.current').textContent, /合规预检/);
    });

    clickAct($, 'submit');
    await waitFor(() => backend.state.apps.get(firstId).status === 'submitted', '提交申报');
    check('提交后状态为待预审、生成申报编号与冲突快照', () => {
      const app = backend.state.apps.get(firstId);
      assert.equal($('appStatusPill').textContent, '待预审');
      assert.match(app.application_no, /^FA\d{12}$/);
      assert.equal(app.conflict_snapshot.level, 'none');
      assert.match($('statusBar').textContent, /成功/);
      assert.ok(!$('statusBar').textContent.includes('失败'));
    });
    check('待预审时表单只读、可取消、不可再编辑', () => {
      assert.equal($('appTitle').disabled, true);
      assert.equal($('btnApprove').disabled, true);
      const acts = [...$('actionBtns').querySelectorAll('button')].map(b => b.dataset.act);
      assert.ok(acts.includes('cancel'));
      assert.ok(!acts.includes('save'));
    });

    // 第二份申请：阻断级冲突，提交应被 409 拒绝且不落状态
    click($, 'btnAppNew');
    setVal($, 'appTitle', 'BLOCK 阻断演示');
    clickAct($, 'save');
    await waitFor(() => backend.state.apps.size === 2, '第二份草稿落库');
    click($, 'btnPrecheck');
    await waitFor(() => $('conflictSummary').textContent.includes('存在阻断级冲突'), '阻断预检');
    check('阻断级冲突展示 C-05 判定依据', () => {
      assert.match($('conflictItems').textContent, /C-05/);
      assert.match($('conflictItems').textContent, /超出可飞空域/);
    });
    clickAct($, 'submit');
    await waitFor(() => $('statusBar').textContent.includes('阻断'), '409 阻断反馈');
    const blockedId = [...backend.state.apps.keys()].find(id => id !== firstId);
    check('409 阻断后申请仍为草稿、编号未生成', () => {
      const app = backend.state.apps.get(blockedId);
      assert.equal(app.status, 'draft');
      assert.equal(app.application_no, null);
      assert.equal($('appStatusPill').textContent, '草稿');
      assert.match($('conflictItems').textContent, /C-05/);
    });
  }

  /* ---------- 阶段 B：内部预审员退回 ---------- */
  console.log('\n阶段 B · 内部预审员：队列 → 意见校验 → 退回 → 留痕');
  {
    const { $ } = await openSession('reviewer', backend);
    check('预审端显示待预审队列且只含已提交申请', () => {
      assert.equal($('queueCard').hidden, false);
      assert.equal($('queueList').querySelectorAll('.queue-item').length, 1);
      assert.match($('flowRole').textContent, /预审端/);
    });
    const queueItem = $('queueList').querySelector('.queue-item');
    queueItem.dispatchEvent(new window.MouseEvent('click', { bubbles: true, cancelable: true }));
    await waitFor(() => $('appStatusPill').textContent === '待预审', '打开待预审详情');
    check('内部预审员打开待预审单：表单只读、预审卡可用', () => {
      assert.equal($('appTitle').disabled, true);
      assert.equal($('reviewOpinion').disabled, false);
      assert.equal($('btnApprove').disabled, false);
      assert.ok($('reviewCard').classList.contains('ready'));
    });

    click($, 'btnReject');
    await tick(30);
    check('空预审意见被前端拦截，状态不变', () => {
      assert.match($('toast').textContent, /预审意见必填/);
      assert.equal($('appStatusPill').textContent, '待预审');
    });

    setVal($, 'reviewOpinion', '演示退回：飞行区域需避开净空保护区，请修改后重报。');
    click($, 'btnReject');
    await waitFor(() => $('appStatusPill').textContent === '退回补正', '退回完成');
    check('退回后写入预审记录、操作日志并推进到结果归档', () => {
      assert.match($('appStatusPill').textContent, /退回补正/);
      assert.match($('flowSteps').querySelector('.flow-step.current').textContent, /结果归档/);
      assert.match($('reviewList').textContent, /演示退回/);
      assert.equal($('queueList').querySelectorAll('.queue-item').length, 0);
    });
    const tab = [...$('flowTabs').querySelectorAll('button')].find(b => b.dataset.tab === 'history');
    tab.dispatchEvent(new window.MouseEvent('click', { bubbles: true, cancelable: true }));
    await tick(30);
    check('流程记录页展示状态时间线、冲突快照与操作日志', () => {
      assert.ok($('appTimeline').querySelectorAll('.tl-item').length >= 3);
      assert.match($('snapshotBox').textContent, /规则 v1/);
      assert.match($('logList').textContent, /application\./);
    });
  }

  /* ---------- 阶段 C：申请者退回修改并重提 ---------- */
  console.log('\n阶段 C · 申请者：退回修改 → 编辑 → 重新提交');
  {
    const { $ } = await openSession('applicant', backend);
    const firstId = [...backend.state.apps.keys()][0];
    const item = [...$('appList').querySelectorAll('.app-item')]
      .find(el => Number(el.dataset.id) === firstId);
    item.dispatchEvent(new window.MouseEvent('click', { bubbles: true, cancelable: true }));
    await waitFor(() => $('appStatusPill').textContent === '退回补正', '打开退回补正申请');
    clickAct($, 'revise');
    await waitFor(() => $('appStatusPill').textContent === '草稿', '退回草稿');
    check('退回修改后恢复为可编辑草稿', () => {
      assert.equal($('appTitle').disabled, false);
      assert.equal(backend.state.apps.get(firstId).status, 'draft');
      assert.ok([...$('actionBtns').querySelectorAll('button')]
        .some(b => b.dataset.act === 'submit'));
    });
    setVal($, 'appTitle', '主流程闭环演示 · 修订版');
    clickAct($, 'save');
    await waitFor(() => backend.state.apps.get(firstId).title.includes('修订版'), '修订保存');
    check('修订内容经 PUT 写回服务端', () => {
      assert.equal(backend.state.apps.get(firstId).title, '主流程闭环演示 · 修订版');
    });
    clickAct($, 'submit');
    await waitFor(() => backend.state.apps.get(firstId).status === 'submitted', '重新提交');
    check('重新提交后再次进入待预审并生成新编号', () => {
      assert.equal($('appStatusPill').textContent, '待预审');
      assert.match(backend.state.apps.get(firstId).application_no, /^FA/);
    });
  }

  /* ---------- 阶段 D：内部预审员预审 ---------- */
  console.log('\n阶段 D · 内部预审员：预审通过 → 归档');
  {
    const { $ } = await openSession('reviewer', backend);
    const firstId = [...backend.state.apps.keys()][0];
    const queueItem = $('queueList').querySelector('.queue-item');
    queueItem.dispatchEvent(new window.MouseEvent('click', { bubbles: true, cancelable: true }));
    await waitFor(() => $('appStatusPill').textContent === '待预审', '打开待预审申请');
    setVal($, 'reviewOpinion', '材料齐全、区域与时段均无冲突，同意按计划实施。');
    click($, 'btnApprove');
    await waitFor(() => $('appStatusPill').textContent === '预审通过', '预审完成');
    check('预审后状态为预审通过、预审意见与预审时间落库', () => {
      const app = backend.state.apps.get(firstId);
      assert.equal(app.status, 'approved');
      assert.ok(app.decided_at);
      assert.equal(app.reviews.length, 2);
      assert.match($('appStatusPill').textContent, /预审通过/);
    });
    check('归档态只读且不再出现提交 / 预审动作', () => {
      const acts = [...$('actionBtns').querySelectorAll('button')].map(b => b.dataset.act);
      assert.ok(!acts.includes('submit'));
      assert.ok(!acts.includes('save'));
      assert.equal($('btnApprove').disabled, true);
      assert.equal($('appTitle').disabled, true);
    });
    check('全链路共产生 2 份申请、结束于 1 预审通过 + 1 草稿', () => {
      const states = [...backend.state.apps.values()].map(a => a.status).sort();
      assert.deepEqual(states, ['approved', 'draft']);
      assert.ok(backend.state.logs.length >= 4);
    });
  }

  console.log(`\n结果：${pass} 通过 / ${fail} 失败`);
  if (fail) {
    console.log('\n失败明细：');
    failures.forEach(f => console.log(`  - ${f}`));
    process.exitCode = 1;
  }
} catch (err) {
  console.error(`\n验证中断：${err.stack || err.message}`);
  process.exitCode = 1;
}
