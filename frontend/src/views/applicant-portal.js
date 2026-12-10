/**
 * 申请者服务门户的业务视图。
 *
 * 与内部工作台刻意分离：这里没有预审队列、预审按钮、规则配置与指挥大屏，
 * 只有申请者自己可做的动作（草稿 / 预检 / 提交 / 撤销 / 修改重提）。
 * 判定逻辑仍以服务端为准，本模块只负责表单归一化、展示与动作派发。
 */
import {
  STATUS, STATUS_META, ATTACHMENT_CATEGORIES, DECLARATION_FIELDS,
  defaultApplicationForm, toApplicationPayload, validateApplicationForm,
  parseRingInput, shrinkRing, normalizeConflicts, conflictFromError,
  normalizePrecheck, normalizeHint, availableActions, formatDateTime,
  formatRange, formatBytes, applicationSummary,
} from '../api/applications.js';
import { createCredentialService } from '../api/credentials.js';
import { normalizeComplianceResult, FINDING_LABEL } from '../api/compliance.js';
import { initAdapter } from '../map/adapter.js';
import { createAreaService } from '../api/areas.js';
import { MAP_MODE, hasAmapCredentials } from '../config.js';

const $ = id => document.getElementById(id);
const PANELS = Object.freeze({
  mine: 'apMinePanel', new: 'apNewPanel', precheck: 'apPrecheckPanel',
});

// 新建申请表单的会话级暂存键：切视图 / 刷新不丢，提交或显式清空后移除。
const FORM_CACHE_KEY = 'das.applicant.form.v1';

const esc = value => String(value ?? '')
  .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
  .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
const num = (value, fallback = 0) => {
  const n = Number(value);
  return Number.isFinite(n) ? n : fallback;
};

function fieldIdOf(field) {
  const map = {
    appTitle: 'apTitle', appStart: 'apStart', appEnd: 'apEnd',
    appAltitude: 'apAltitude', appDroneTotal: 'apDroneTotal',
    appRing: 'apRing', appDrones: 'apDroneModel',
  };
  return map[field] || '';
}

function centroid(ring) {
  if (!Array.isArray(ring) || !ring.length) return [120.15, 30.25];
  const sum = ring.reduce((acc, p) => [acc[0] + num(p[0]), acc[1] + num(p[1])], [0, 0]);
  return [sum[0] / ring.length, sum[1] / ring.length];
}

function statusPill(status) {
  const meta = STATUS_META[status] || STATUS_META.draft;
  return `<span class="ap-status ${esc(meta.tone)}">${esc(meta.label)}</span>`;
}

/* ---------- 12-04 增量：多机型 / 提示 / 附件 / 下载 的纯展示工具 ---------- */

function droneRowHTML(row, index) {
  const d = row || {};
  const suffix = index === 1 ? '' : `_${index}`;
  return `<div class="ap-drone-item" data-drone-row="${index}">
    <label class="ap-field"><span>机型</span><input id="apDroneModel${suffix}" class="ap-input" data-f="model_name" value="${esc(d.model_name || '')}" placeholder="例如：M300"></label>
    <label class="ap-field"><span>架数</span><input id="apDroneQty${suffix}" class="ap-input" data-f="quantity" type="number" min="1" value="${num(d.quantity, 1)}"></label>
    <label class="ap-field"><span>操作员</span><input id="apOperator${suffix}" class="ap-input" data-f="operator_name" value="${esc(d.operator_name || '')}" placeholder="姓名"></label>
    <label class="ap-field"><span>执照编号</span><input id="apLicense${suffix}" class="ap-input" data-f="operator_license_no" value="${esc(d.operator_license_no || '')}" placeholder="选填，可引用常用证件"></label>
    <button type="button" class="ap-ghost" data-drone-remove="${index}" aria-label="删除第 ${index} 行">删除</button>
  </div>`;
}

function collectDroneRows() {
  const rows = Array.from(document.querySelectorAll('#apDrones .ap-drone-item') || []);
  return rows.map(row => {
    const value = key => row.querySelector(`[data-f="${key}"]`)?.value || '';
    return {
      model_name: value('model_name').trim(),
      quantity: num(value('quantity'), 1),
      operator_name: value('operator_name').trim(),
      operator_license_no: value('operator_license_no').trim(),
      operator_phone: '',
      remark: '',
    };
  });
}

const DECL_IDS = Object.freeze({
  takeoffSite: 'apTakeoffSite', commContact: 'apCommContact',
  freqBand: 'apFreqBand', surveillance: 'apSurveillance',
  emergencyPlan: 'apEmergencyPlan', specialSupport: 'apSpecialSupport',
});

function declarationSnapshot() {
  return Object.fromEntries(DECLARATION_FIELDS.map(({ key }) =>
    [key, $(DECL_IDS[key])?.value || '']));
}

function hintRow(label, raw) {
  const h = normalizeHint(raw);
  if (!h.message) return '';
  const warn = h.level === 'WARN';
  const extra = h.missingFields.length ? `（建议补充：${esc(h.missingFields.join('、'))}）` : '';
  return `<div class="ap-hint-row"><span class="ap-hint-level ${warn ? 'warn' : 'info'}">${warn ? '提示' : '已具备'}</span>
    <span><b>${esc(label)}：</b>${esc(h.message)}${extra}</span></div>`;
}

function hintsHTML(app) {
  if (!app) return '';
  return [
    hintRow('申报要素', app.declaration_hint),
    hintRow('地面安全', app.ground_safety_hint),
    hintRow('附件留档', app.attachment_hint),
    hintRow('申报时限', app.deadline_hint),
    hintRow('申报路径', app.jurisdiction_hint),
  ].join('');
}

function materialChecklistHTML(attachments) {
  const uploaded = new Set((attachments || []).map(a => a.category));
  const items = ATTACHMENT_CATEGORIES.filter(c =>
    c.value === 'pilot_license' || c.value === 'uav_license');
  return `<div class="ap-material-list">${items.map(c =>
    `<span class="${uploaded.has(c.value) ? 'uploaded' : ''}">${esc(c.label)} · ${uploaded.has(c.value) ? '已上传' : '建议补充'}</span>`
  ).join('')}</div>`;
}

function attachmentListHTML(app) {
  const list = Array.isArray(app?.attachments) ? app.attachments : [];
  if (!list.length) return '<div class="ap-section-note">暂无附件材料。</div>';
  return list.map(a => {
    const cat = ATTACHMENT_CATEGORIES.find(c => c.value === a.category);
    return `<div class="ap-attach-row">
      <b>${esc(a.original_name || '附件')}</b>
      <span>${esc(cat?.label || a.category || '其他')}</span>
      <span>${esc(formatBytes(a.size_bytes))}</span>
      <span title="${esc(a.sha256 || '')}">SHA-256 ${esc((a.sha256 || '').slice(0, 12) || '—')}</span>
      <button type="button" class="ap-ghost" data-attach-download="${a.id}" data-app-id="${app.id}">下载</button>
    </div>`;
  }).join('');
}

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}

function exportFilename(app) {
  const no = String(app?.application_no || `APP${app?.id || 0}`)
    .replace(/[^\w\u4e00-\u9fa5-]/g, '_');
  return `${no}_申报包.pdf`;
}

export function mountApplicantPortal({ auth, client, applicationService, complianceService, config }) {
  let me = null;
  let allApps = [];
  let editingId = null;
  let toastTimer = null;
  let formSaveTimer = null;
  let statusLockUntil = 0;
  let pendingCancelId = null;
  let credentials = [];
  let currentApp = null;

  // 选区画板状态：currentRing 是画板 / 提交 / 详情回读的单一数据源（WGS84）。
  let adapter = null;
  let currentRing = [];
  let refAreas = [];
  let mapMode = MAP_MODE;
  let pickerReady = false;
  let mapInitializing = false;
  // 实时冲突提示：几何变化后防抖调用服务端 /api/precheck/，前端只展示 findings。
  let liveTimer = null;
  let liveSeq = 0;
  const areaSvc = createAreaService(client, config.apiBase);
  const credentialSvc = createCredentialService(client);

  function setStatus(text, kind = '') {
    const bar = $('apStatusBar');
    if (!bar) return;
    bar.textContent = text;
    bar.className = `ap-status-bar ${kind}`.trim();
    // 重要结果（成功 / 错误）在状态栏保留 8 秒，不被地图就绪等提示覆盖。
    if (kind === 'success' || kind === 'error') statusLockUntil = Date.now() + 8000;
  }

  function notify(text) {
    const node = $('apToast');
    if (!node) return;
    node.textContent = text;
    node.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { node.hidden = true; }, 3800);
  }

  function setMapStatus(text, kind = '') {
    const el = $('apMapStatus');
    if (el) {
      el.textContent = text;
      el.className = `ap-map-status ${kind}`.trim();
    }
    // 地图自身已有 apMapStatus，锁定期内不再抢全局状态栏。
    if (text && Date.now() >= statusLockUntil) setStatus(text, kind);
  }

  function renderMap() {
    if (!adapter) return;
    const layers = [...refAreas];
    if (currentRing.length) {
      layers.push({
        key: 'draft', kind: 'zone', ring: currentRing,
        attrs: { name: '当前飞行区域' },
      });
    }
    adapter.render(layers, currentRing.length ? 'draft' : '');
  }

  function applyRing(ring, source) {
    currentRing = Array.isArray(ring)
      ? ring.map(p => [Number(p[0]), Number(p[1])])
      : [];
    const box = $('apRing');
    if (box) box.value = JSON.stringify(currentRing, null, 1);
    renderMap();
    setMapStatus(`已${source}：${currentRing.length} 个顶点（WGS84）`);
    scheduleFormCache();
    scheduleLiveCheck();
  }

  /** 在画板下方即时展示 /api/precheck/ 的权威判定；绘制中不落库、不改状态。 */
  function renderLiveFindings(vm) {
    const box = $('apLiveFindings');
    if (!box) return;
    const tone = vm.level === 'blocking' ? 'block'
      : vm.level === 'warning' ? 'warn' : 'pass';
    const toneLabel = { block: '阻断', warn: '提示', pass: '通过' }[tone];
    const rows = (vm.findings || [])
      .filter(f => f.level === 'block' || f.level === 'warn')
      .slice(0, 4)
      .map(f => `<div class="ap-live-row level-${esc(f.level)}">
        <span class="ap-live-code">${esc(f.ruleId || f.code || '—')}</span>
        <span class="ap-live-text">${esc(f.title || '规则判定')}${f.advice ? ` · ${esc(f.advice)}` : ''}</span>
      </div>`).join('');
    box.innerHTML = `
      <div class="ap-live-head level-${tone}">
        <b>${esc(toneLabel)}</b>
        <span>${esc(vm.overallLevel || '')} · ${rows ? '选区与规则即时校验' : '选区可行'}</span>
      </div>
      ${rows || '<div class="ap-live-row level-pass"><span class="ap-live-text">未发现阻断或提示项</span></div>'}`;
    box.hidden = false;
    box.className = `ap-live-findings level-${tone}`;
  }

  function scheduleLiveCheck() {
    clearTimeout(liveTimer);
    const box = $('apLiveFindings');
    if (currentRing.length < 3) {
      if (box) { box.hidden = true; box.replaceChildren(); }
      return;
    }
    if (box) {
      box.hidden = false;
      box.className = 'ap-live-findings level-pending';
      box.innerHTML = '<div class="ap-live-head level-pending"><b>校验中</b><span>正在即时校验选区…</span></div>';
    }
    liveTimer = setTimeout(runLiveCheck, 400);
  }

  async function runLiveCheck() {
    const seq = ++liveSeq;
    const box = $('apLiveFindings');
    try {
      // 必填项未补全时按时段/名称默认占位，仅校验几何相关规则，避免 400。
      const form = collectFormSafe();
      const raw = await complianceService.precheck(toPrecheckPayload(form));
      if (seq !== liveSeq) return;
      renderLiveFindings(normalizeComplianceResult(raw));
    } catch (err) {
      if (seq !== liveSeq) return;
      if (box) {
        box.hidden = false;
        box.className = 'ap-live-findings level-warn';
        box.innerHTML = `<div class="ap-live-head level-warn"><b>待补全</b><span>${esc(err.message || '信息不完整，暂无法即时校验')}</span></div>`;
      }
    }
  }

  /** 供实时校验用的宽松表单：几何必真，其余字段缺省时给合法占位。 */
  function collectFormSafe() {
    const start = $('apStart').value || defaultApplicationForm({ center: config.mapCenter }).startLocal;
    const end = $('apEnd').value || defaultApplicationForm({ center: config.mapCenter }).endLocal;
    return {
      title: $('apTitle').value.trim() || '未命名表演项目',
      purpose: $('apPurpose').value || 'performance',
      description: $('apDescription').value.trim(),
      startLocal: start,
      endLocal: end,
      maxAltitudeM: num($('apAltitude').value, 100),
      droneTotal: num($('apDroneTotal').value, 8),
      expectedAudience: num($('apAudience').value, 0),
      isNight: $('apNight').checked,
      ring: currentRing,
      drones: [],
    };
  }

  /** 宽松预审表单：必填项缺失时用合法占位，只让几何 / 时段规则真正生效。 */
  function collectFormLoose() {
    const form = collectFormSafe();
    form.drones = collectDroneRows().filter(d =>
      d.model_name || d.operator_name || d.operator_license_no);
    return form;
  }

  /* ---------- 表单会话暂存（切视图 / 刷新不丢） ---------- */

  function formSnapshot() {
    return {
      title: $('apTitle').value,
      purpose: $('apPurpose').value,
      description: $('apDescription').value,
      startLocal: $('apStart').value,
      endLocal: $('apEnd').value,
      maxAltitudeM: $('apAltitude').value,
      droneTotal: $('apDroneTotal').value,
      expectedAudience: $('apAudience').value,
      isNight: $('apNight').checked,
      ring: currentRing,
      drones: collectDroneRows(),
      ...declarationSnapshot(),
      groundSafetyConfirmed: Boolean($('apGroundSafety')?.checked),
    };
  }

  function saveFormCache() {
    // 编辑已有草稿时以服务端为准，避免会话缓存覆盖草稿内容。
    if (editingId) return;
    try { sessionStorage.setItem(FORM_CACHE_KEY, JSON.stringify(formSnapshot())); }
    catch { /* 隐私模式下不可写，退化为仅本次会话内存保留 */ }
  }

  function scheduleFormCache() {
    clearTimeout(formSaveTimer);
    formSaveTimer = setTimeout(saveFormCache, 200);
  }

  function clearFormCache() {
    clearTimeout(formSaveTimer);
    try { sessionStorage.removeItem(FORM_CACHE_KEY); }
    catch { /* ignore */ }
  }

  function restoreFormCache() {
    try {
      const raw = sessionStorage.getItem(FORM_CACHE_KEY);
      if (!raw) return false;
      const m = JSON.parse(raw);
      fillForm({
        title: m.title, purpose: m.purpose, description: m.description,
        startLocal: m.startLocal, endLocal: m.endLocal,
        maxAltitudeM: num(m.maxAltitudeM, 100), droneTotal: num(m.droneTotal, 8),
        expectedAudience: num(m.expectedAudience, 0), isNight: Boolean(m.isNight),
        ring: Array.isArray(m.ring) ? m.ring : [],
        drones: Array.isArray(m.drones) ? m.drones
          : (m.drone && (m.drone.model_name || m.drone.operator_name) ? [m.drone] : []),
        ...Object.fromEntries(DECLARATION_FIELDS.map(({ key }) => [key, m[key] || ''])),
        groundSafetyConfirmed: Boolean(m.groundSafetyConfirmed),
      });
      return true;
    } catch { return false; }
  }

  function populateZoneSelect() {
    const select = $('apZoneSelect');
    if (!select) return;
    const zones = refAreas.filter(a => a.kind === 'zone');
    select.innerHTML = zones.length
      ? zones.map((z, i) => `<option value="${i}">${esc(z.attrs.name || z.attrs.code || `空域 ${i + 1}`)}</option>`).join('')
      : '<option value="">暂无可申请空域</option>';
  }

  async function loadReferenceLayers() {
    try {
      refAreas = await areaSvc.listAll();
      populateZoneSelect();
      renderMap();
    } catch (err) {
      setMapStatus(`参考图层加载失败：${err.message}`, 'error');
    }
  }

  async function ensureMapReady() {
    if (pickerReady || mapInitializing) return;
    mapInitializing = true;
    try {
      const result = await initAdapter({
        mode: MAP_MODE,
        container: $('apMap'),
        center: config.mapCenter,
        span: config.mapSpan,
        credentials: {
          key: config.amapKey, securityCode: config.amapSecurityCode,
        },
        callbacks: {
          onDraw: ring => applyRing(ring, '绘制'),
          onPathChange: (_key, ring) => applyRing(ring, '调整'),
          onError: msg => setMapStatus(msg, 'error'),
        },
      });
      adapter = result.adapter;
      mapMode = result.mode;
      await loadReferenceLayers();
      pickerReady = true;
      const modeText = mapMode === 'amap'
        ? '高德地图 JS API 2.0' : '无底图坐标画板（降级）';
      setMapStatus(result.fallbackReason
        ? `${modeText}：${result.fallbackReason}`
        : `${modeText}已就绪${hasAmapCredentials() ? '（Key 已配置）' : ''}`);
    } catch (err) {
      setMapStatus(`选区画板初始化失败：${err.message}`, 'error');
    } finally {
      mapInitializing = false;
    }
  }

  function setView(name) {
    const view = PANELS[name] ? name : 'mine';
    for (const [key, id] of Object.entries(PANELS)) {
      const panel = $(id);
      if (panel) panel.hidden = key !== view;
    }
    document.querySelectorAll('.ap-nav-tab').forEach(tab => {
      const on = tab.dataset.view === view;
      tab.classList.toggle('active', on);
      if (on) tab.setAttribute('aria-current', 'page');
      else tab.removeAttribute('aria-current');
    });
    if (view === 'new') {
      // 切视图不再清空表单：已填内容由 enter() 恢复 + input/change 暂存兜底。
      ensureMapReady();
    }
    setStatus({
      mine: '我的申请：查看进度、预审意见与后续操作',
      new: '新建申请：填写 → 预检 → 保存草稿 / 提交申报',
      precheck: '合规预检：纯读校验，不落库、不改变申请状态',
    }[view]);
  }

  function showLogin() {
    // 登录表单必须在首次展示时就绑定：boot() 只调用 showLogin，
    // 不会先走 enter()，否则点击登录不会有任何反应。
    bindEvents();
    $('apWorkspace').hidden = true;
    $('apLoginView').hidden = false;
    $('apDetail').hidden = true;
  }

  function showError(message, tone = 'error') {
    const box = $('apLoginError');
    if (!box) return;
    box.textContent = message || '';
    box.hidden = !message;
    box.className = tone === 'success' ? 'ap-error ap-success' : 'ap-error';
  }

  function showRegister(visible) {
    const loginForm = $('apLoginForm');
    const registerForm = $('apRegisterForm');
    const switchButton = $('apBtnShowRegister');
    const demo = $('apLoginView')?.querySelector('.ap-demo');
    if (loginForm) loginForm.hidden = visible;
    if (registerForm) registerForm.hidden = !visible;
    if (switchButton) switchButton.hidden = visible;
    if (demo) demo.hidden = visible;
    showError('');
    if (visible) {
      const regError = $('apRegError');
      if (regError) { regError.textContent = ''; regError.hidden = true; }
      syncOrgRow();
      $('apRegUsername')?.focus();
    }
  }

  function syncOrgRow() {
    const row = $('apRegOrgRow');
    const input = $('apRegOrgName');
    const organization = $('apRegUserType')?.value === 'organization';
    if (row) row.hidden = !organization;
    if (input) {
      input.required = organization;
      if (!organization) input.value = '';
    }
  }

  async function explainLoginError(err, username) {
    if (err?.status === 401 && username) {
      try {
        const info = await auth.registrationStatus(username);
        if (info.status === 'pending') {
          showError('账号待系统管理员预审激活，请预审通过后再登录');
          return;
        }
        if (info.status === 'rejected') {
          showError('注册申请退回补正，请联系系统管理员确认原因');
          return;
        }
      } catch { /* 查询失败时退回通用错误文案 */ }
    }
    showError(err?.message || '登录失败，请检查账号密码与后端服务');
  }

  function focus() { $('apLoginUsername')?.focus(); }

  /* ---------------------- 表单 ---------------------- */

  function fillForm(model) {
    $('apTitle').value = model.title || '';
    $('apPurpose').value = model.purpose || 'performance';
    $('apDescription').value = model.description || '';
    $('apStart').value = model.startLocal || '';
    $('apEnd').value = model.endLocal || '';
    $('apAltitude').value = model.maxAltitudeM ?? 100;
    $('apDroneTotal').value = model.droneTotal ?? 8;
    $('apAudience').value = model.expectedAudience ?? 0;
    $('apNight').checked = Boolean(model.isNight);
    currentRing = Array.isArray(model.ring)
      ? model.ring.map(p => [Number(p[0]), Number(p[1])])
      : [];
    $('apRing').value = JSON.stringify(currentRing, null, 1);
    renderMap();
    if (pickerReady) {
      setMapStatus(currentRing.length
        ? `已载入 ${currentRing.length} 个顶点（WGS84）` : '尚未选择飞行区域');
    }
    renderDroneRows(model.drones);
    for (const { key } of DECLARATION_FIELDS) {
      const node = $(DECL_IDS[key]);
      if (node) node.value = model[key] || '';
    }
    const ground = $('apGroundSafety');
    if (ground) ground.checked = Boolean(model.groundSafetyConfirmed);
    updateDroneSum();
  }

  function renderDroneRows(drones) {
    const list = Array.isArray(drones) && drones.length ? drones.slice(0, 10) : [{}];
    const box = $('apDrones');
    if (box) box.innerHTML = list.map((d, i) => droneRowHTML(d, i + 1)).join('');
    updateDroneSum();
  }

  function updateDroneSum() {
    const sum = collectDroneRows()
      .filter(d => d.model_name || d.operator_name || d.operator_license_no)
      .reduce((n, d) => n + d.quantity, 0);
    const total = num($('apDroneTotal')?.value, 0);
    const label = $('apDroneSum');
    if (!label) return;
    label.textContent = `各行合计 ${sum} / 总架数 ${total}`;
    label.classList.toggle('mismatch', sum !== total);
  }

  function resetForm({ emptyRing = false } = {}) {
    editingId = null;
    const hint = $('apEditingHint');
    hint.hidden = true;
    hint.textContent = '';
    $('apFormResult').hidden = true;
    $('apFormResult').replaceChildren();
    clearFormCache();
    const model = defaultApplicationForm({ center: config.mapCenter });
    // 显式「清空表单」连选区一起清掉；首次进入仍保留默认示例选区便于快速体验。
    if (emptyRing) model.ring = [];
    fillForm(model);
  }

  function collectForm() {
    // 画板 / 套用 / 粘贴 / 手动输入都先归一到 currentRing，避免提交时再读旧 textarea。
    const ring = currentRing;
    const form = {
      title: $('apTitle').value.trim(),
      purpose: $('apPurpose').value,
      description: $('apDescription').value.trim(),
      startLocal: $('apStart').value,
      endLocal: $('apEnd').value,
      maxAltitudeM: num($('apAltitude').value, 0),
      droneTotal: num($('apDroneTotal').value, 0),
      expectedAudience: num($('apAudience').value, 0),
      isNight: $('apNight').checked,
      ring,
      drones: collectDroneRows(),
      ...declarationSnapshot(),
      groundSafetyConfirmed: Boolean($('apGroundSafety')?.checked),
    };
    const check = validateApplicationForm(form);
    if (!check.ok) {
      const field = $(fieldIdOf(check.field));
      if (field) field.focus();
      throw new Error(check.reason);
    }
    return form;
  }

  function populateAttachmentCategories() {
    const select = $('apAttachCategory');
    if (!select || select.dataset.filled) return;
    select.innerHTML = ATTACHMENT_CATEGORIES.map(c =>
      `<option value="${esc(c.value)}">${esc(c.label)}</option>`).join('');
    select.dataset.filled = '1';
  }

  async function refreshAttachmentArea() {
    if (!editingId) {
      $('apAttachmentSection').hidden = true;
      return;
    }
    try {
      currentApp = await applicationService.get(editingId);
      $('apAttachmentSection').hidden = currentApp.status !== STATUS.DRAFT;
      $('apAttachList').innerHTML = attachmentListHTML(currentApp);
      $('apSelfCheckHints').innerHTML = hintsHTML(currentApp) || '服务端暂无自检提示。';
    } catch (err) { notify(`附件列表加载失败：${err.message}`); }
  }

  async function uploadAttachment() {
    if (!editingId) { notify('请先保存草稿，再上传附件'); return; }
    const input = $('apAttachFile');
    const file = input?.files?.[0];
    if (!file) { notify('请先选择要上传的文件'); return; }
    const category = $('apAttachCategory')?.value || 'other';
    try {
      await applicationService.upload(editingId, file, category);
      input.value = '';
      notify('附件已上传（仅留档，不参与预审）');
      await refreshAttachmentArea();
      await loadMine();
    } catch (err) {
      notify(err.status === 400 ? '附件上传失败：仅草稿态可上传，或文件不符合要求'
        : `附件上传失败：${err.message}`);
    }
  }

  async function downloadAttachment(appId, attId) {
    try {
      const blob = await applicationService.downloadAttachment(appId, attId);
      downloadBlob(blob, `attachment_${attId}`);
    } catch (err) { notify(`下载失败：${err.message}`); }
  }

  async function loadCredentials() {
    try {
      credentials = await credentialSvc.list();
    } catch { credentials = []; }
    renderCredentialOptions();
  }

  function renderCredentialOptions() {
    const select = $('apCredentialSelect');
    if (!select) return;
    select.innerHTML = '<option value="">选择常用证件（仅本人）</option>'
      + credentials.map(c => `<option value="${c.id}">${esc(c.label)} · ${esc(c.credential_no)}${
        credentialSvc.isExpired(c) ? '（已过期，仍可引用）' : ''}</option>`).join('');
    const list = $('apCredentialList');
    if (!list) return;
    list.innerHTML = credentials.length
      ? `已保存 ${credentials.length} 条常用证件。`
        + credentials.map(c => `<span>${esc(c.label)} · ${esc(c.credential_no)}`
          + `<button type="button" data-credential-remove="${c.id}">删除</button></span>`).join('')
      : '暂无常用证件，可新增后引用证号。';
  }

  function applyCredential() {
    const id = Number($('apCredentialSelect')?.value);
    const item = credentials.find(c => c.id === id);
    if (!item) { notify('请先选择一条常用证件'); return; }
    const target = document.querySelector('#apDrones .ap-drone-item [data-f="operator_license_no"]');
    credentialSvc.fillTarget(target, item);
    notify(credentialSvc.isExpired(item)
      ? '已回填证号；证件已过期，但仍可提交（仅提示）'
      : '证号已回填到第一行执照编号');
  }

  async function saveCredential() {
    const payload = {
      label: $('apCredLabel')?.value,
      credentialNo: $('apCredNo')?.value,
      validUntil: $('apCredValid')?.value,
    };
    if (!payload.label || !payload.credentialNo) {
      notify('证件名称与证号为必填'); return;
    }
    try {
      await credentialSvc.create(payload);
      $('apCredLabel').value = '';
      $('apCredNo').value = '';
      $('apCredValid').value = '';
      $('apCredentialForm').hidden = true;
      notify('常用证件已保存');
      await loadCredentials();
    } catch (err) { notify(`保存证件失败：${err.message}`); }
  }

  async function removeCredential(id) {
    try {
      await credentialSvc.remove(id);
      notify('常用证件已删除');
      await loadCredentials();
    } catch (err) { notify(`删除证件失败：${err.message}`); }
  }

  /** 服务端 /api/precheck/ 的参考结构载荷（组织单位必填）。 */
  function toPrecheckPayload(form) {
    const payload = toApplicationPayload(form);
    const [lng, lat] = centroid(form.ring);
    return {
      ...payload,
      organizer: me?.org_name || (me?.real_name ? `${me.real_name}（个人）` : '个人申请者'),
      centerLng: lng,
      centerLat: lat,
      altLower: Math.max(0, Math.min(1000, num(form.maxAltitudeM, 100) - 40)),
      formationCount: num(form.droneTotal, 8),
      startTime: payload.start_time,
      endTime: payload.end_time,
    };
  }

  /* ---------------------- 报告渲染 ---------------------- */

  function renderReport(container, raw, heading) {
    const vm = normalizeComplianceResult(raw);
    const levelClass = vm.level === 'blocking' ? 'blocking'
      : vm.level === 'warning' ? 'warning' : '';
    const levelText = vm.level === 'blocking' ? '存在阻断项'
      : vm.level === 'warning' ? '存在提示项' : '通过';
    const findings = vm.findings.length
      ? vm.findings.map(f => `
        <div class="ap-finding level-${esc(f.level)}">
          <span class="ap-finding-code">${esc(f.ruleId || f.code || '—')}</span>
          <div class="ap-finding-body">
            <b>${esc(FINDING_LABEL[f.level] || f.level)} · ${esc(f.title || '规则判定')}</b>
            ${f.advice ? `<p>${esc(f.advice)}</p>` : ''}
            ${f.legalBasis ? `<p>依据：${esc(f.legalBasis)}</p>` : ''}
          </div>
        </div>`).join('')
      : '<div class="ap-finding"><span class="ap-finding-code">—</span><div class="ap-finding-body"><b>未发现规则判定项</b></div></div>';
    const tags = vm.checklist.map(m =>
      `<span>${esc(m.code)} ${esc(m.name)}${m.uploaded ? ' ✓' : ''}</span>`).join('');
    const score = vm.risk?.score == null ? '—' : esc(vm.risk.score);
    container.innerHTML = `
      <div class="ap-report">
        <div class="ap-report-head">
          <h3>${esc(heading || '合规预审报告')}</h3>
          <span class="ap-report-level ${levelClass}">${esc(vm.overallLevel)} · ${esc(levelText)}</span>
        </div>
        <div class="ap-report-score"><b>${score}</b><span>风险评分 · ${esc(vm.risk?.levelName || vm.risk?.level || '未评级')}</span></div>
        ${findings}
        ${tags ? `<div class="ap-report-tags">${tags}</div>` : ''}
        ${vm.route?.pathName ? `<p class="ap-report-note">建议申报路径：${esc(vm.route.pathName)}（${esc(vm.route.slaWorkingDays)} 个工作日）</p>` : ''}
        <p class="ap-report-note">规则版本 ${esc(vm.ruleVersion)}${vm.checkedAt ? ` · ${esc(formatDateTime(vm.checkedAt))}` : ''} · 判定以服务端为准</p>
      </div>`;
    container.hidden = false;
    // 原位展开后滚动到结果并短暂高亮，避免长表单把报告挤出视野。
    container.classList.remove('ap-result-flash');
    void container.offsetWidth;
    container.classList.add('ap-result-flash');
    if (typeof container.scrollIntoView === 'function') {
      container.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  }

  function renderConflict(container, conflict, heading) {
    if (!conflict) { notify('未获取到冲突明细，请查看提示信息'); return; }
    const items = conflict.items.map(i => `
      <div class="ap-finding level-${esc(i.level)}">
        <span class="ap-finding-code">${esc(i.code)}</span>
        <div class="ap-finding-body"><b>${esc(i.ruleName)} · ${esc(i.level === 'blocking' ? '阻断' : '提示')}</b>
        <p>${esc(i.message)}</p></div>
      </div>`).join('');
    container.innerHTML = `
      <div class="ap-report">
        <div class="ap-report-head"><h3>${esc(heading || '提交未通过')}</h3>
          <span class="ap-report-level blocking">BLOCK · 需修改后重试</span></div>
        ${items}
        <p class="ap-report-note">请调整飞行区域 / 时段 / 高度后重新提交。</p>
      </div>`;
    container.hidden = false;
  }

  /* ---------------------- 我的申请 ---------------------- */

  function renderKpis() {
    const count = status => allApps.filter(a => a.status === status).length;
    const cards = [
      { label: '全部申请', value: allApps.length, sub: '含草稿与历史申请', cls: 'slate' },
      { label: '待预审', value: count(STATUS.SUBMITTED), sub: '已提交，等待预审', cls: 'blue' },
      { label: '预审通过', value: count(STATUS.APPROVED), sub: '可按预审组织飞行', cls: 'teal' },
      { label: '需我处理', value: count(STATUS.REJECTED) + count(STATUS.RETURNED),
        sub: '退回 / 退回补充', cls: 'amber' },
    ];
    $('apKpis').innerHTML = cards.map(c => `
      <div class="ap-kpi ap-kpi-${c.cls}"><span>${esc(c.label)}</span><b>${c.value}</b><small>${esc(c.sub)}</small></div>
    `).join('');
  }

  function renderList() {
    const filter = $('apStatusFilter').value;
    const list = allApps.filter(a => !filter || a.status === filter);
    $('apAppList').innerHTML = list.length ? list.map(app => {
      const s = applicationSummary(app);
      const actions = availableActions(app, me);
      const buttons = [];
      buttons.push(`<button type="button" data-action="detail" data-id="${s.id}">查看详情</button>`);
      if (actions.canPrecheck) buttons.push(`<button type="button" data-action="precheck" data-id="${s.id}">合规预检</button>`);
      if (actions.canSubmit) buttons.push(`<button type="button" data-action="submit" data-id="${s.id}">提交申报</button>`);
      if (actions.canEdit) buttons.push(`<button type="button" data-action="edit" data-id="${s.id}">编辑草稿</button>`);
      if (actions.canRevise) buttons.push(`<button type="button" data-action="revise" data-id="${s.id}">退回草稿修改</button>`);
      if (actions.canCancel) buttons.push(`<button type="button" data-action="cancel" data-id="${s.id}">撤销申请</button>`);
      if (actions.canCancelHard) buttons.push(`<button type="button" class="ap-danger" data-action="cancel-hard" data-id="${s.id}">取消申请（删除）</button>`);
      if (actions.canDelete) buttons.push(`<button type="button" class="ap-danger" data-action="delete" data-id="${s.id}">删除草稿</button>`);
      return `
        <article class="ap-app-card">
          <div class="ap-app-top">
            <div><h4>${esc(s.title)}</h4><div class="ap-app-no">${esc(s.no)}</div></div>
            ${statusPill(s.status)}
          </div>
          <div class="ap-app-meta">
            <span>飞行时段 <b>${esc(s.window)}</b></span>
            <span>活动类型 <b>${esc(s.purpose || '—')}</b></span>
            <span>冲突等级 <b>${esc(s.conflictLevel)}</b></span>
          </div>
          <div class="ap-app-actions">${buttons.join('')}</div>
        </article>`;
    }).join('') : '<div class="ap-empty">暂无符合条件的申请。点击右上角「新建申请」开始办理。</div>';
  }

  async function loadMine() {
    try {
      const list = await applicationService.list();
      allApps = (Array.isArray(list) ? list : []).filter(a =>
        !a.applicant_info || !me?.id || a.applicant_info.id === me.id);
      renderKpis();
      renderList();
      setStatus(`已加载 ${allApps.length} 份申请`);
    } catch (err) {
      setStatus(`申请列表加载失败：${err.message}`, 'error');
      throw err;
    }
  }

  function renderDetail(app) {
    currentApp = app;
    const s = applicationSummary(app);
    const actions = availableActions(app, me);
    const reviews = (app.reviews || []).map(r => `
      <div class="ap-review-row"><b>${esc(r.action_display || r.action)}</b>
        <span>${esc(r.opinion || '—')}</span>
        <span>${esc(r.reviewer_name || '')} ${esc(formatDateTime(r.decided_at))}</span></div>`).join('');
    const conditions = Array.isArray(app.conditions_json)
      ? app.conditions_json.join('；')
      : (typeof app.conditions_json === 'string' ? app.conditions_json : '');
    const drones = (app.drones || []).map(d =>
      `${esc(d.model_name || '—')} × ${num(d.quantity, 0)} 架（${esc(d.operator_name || '操作员未填')}）`).join('；');
    const buttons = [];
    if (actions.canPrecheck) buttons.push(`<button type="button" data-action="precheck" data-id="${app.id}">合规预检</button>`);
    if (actions.canSubmit) buttons.push(`<button type="button" data-action="submit" data-id="${app.id}">提交申报</button>`);
    if (actions.canEdit) buttons.push(`<button type="button" data-action="edit" data-id="${app.id}">编辑草稿</button>`);
    if (actions.canRevise) buttons.push(`<button type="button" data-action="revise" data-id="${app.id}">退回草稿修改</button>`);
    if (actions.canCancel) buttons.push(`<button type="button" data-action="cancel" data-id="${app.id}">撤销申请</button>`);
    if (actions.canCancelHard) buttons.push(`<button type="button" class="ap-danger" data-action="cancel-hard" data-id="${app.id}">取消申请（删除）</button>`);
    if (app.id) buttons.push(`<button type="button" data-action="export" data-id="${app.id}">导出申报包（PDF）</button>`);
    $('apDetailBody').innerHTML = `
      <div class="ap-detail-grid">
        <div><span>申报编号</span><b>${esc(s.no)}</b></div>
        <div><span>当前状态</span><b>${esc(s.statusLabel)}</b></div>
        <div><span>飞行时段</span><b>${esc(s.window)}</b></div>
        <div><span>活动类型</span><b>${esc(s.purpose || '—')}</b></div>
        <div><span>机型明细</span><b>${drones || '—'}</b></div>
      </div>
      <div class="ap-block"><h4>申报要素自检（只提示，不阻断）</h4>
        ${hintsHTML(app) || '<div class="ap-section-note">暂无自检提示。</div>'}
      </div>
      <div class="ap-block"><h4>材料清单对照（留档，不代表已核验）</h4>
        ${materialChecklistHTML(app.attachments)}
      </div>
      <div class="ap-block"><h4>附件目录</h4>
        ${attachmentListHTML(app)}
      </div>
      <div class="ap-block"><h4>预审记录</h4>
        ${reviews || '<div class="ap-review-row"><b>—</b><span>尚无预审记录</span></div>'}
        ${conditions ? `<div class="ap-review-row"><b>预审通过条件</b><span>${esc(conditions)}</span></div>` : ''}
      </div>
      <div class="ap-block"><h4>可用操作</h4>
        <div class="ap-app-actions">${buttons.join('') || '<span class="ap-inline-note">当前状态无需操作</span>'}</div>
      </div>
      <div id="apDetailReport" class="ap-result" hidden></div>`;
    $('apDetail').hidden = false;
    $('apDetail').scrollIntoView({ block: 'nearest' });
  }

  async function openDetail(id) {
    try {
      renderDetail(await applicationService.get(id));
    } catch (err) { notify(err.message); }
  }

  function openCancelModal(id) {
    pendingCancelId = id;
    $('apCancelReason').value = '';
    $('apCancelError').textContent = '';
    $('apCancelModal').hidden = false;
    $('apCancelReason').focus();
  }

  function closeCancelModal() {
    pendingCancelId = null;
    $('apCancelModal').hidden = true;
  }

  async function confirmCancelHard() {
    const reason = $('apCancelReason').value.trim();
    if (!reason) {
      $('apCancelError').textContent = '请填写取消原因';
      return;
    }
    if (reason.length > 200) {
      $('apCancelError').textContent = '取消原因不能超过 200 字';
      return;
    }
    try {
      await applicationService.cancelHard(pendingCancelId, reason);
      closeCancelModal();
      $('apDetail').hidden = true;
      notify('申请已取消，记录已删除（仅保留独立审计记录）');
      await loadMine();
    } catch (err) {
      $('apCancelError').textContent = err.status === 400
        ? '请填写取消原因；草稿请使用「删除草稿」'
        : err.status === 403
          ? '只能操作本人创建的申请，或需系统管理员权限'
          : (err.message || '取消失败，请稍后重试');
    }
  }

  async function runListAction(action, id) {
    const box = $('apDetailReport');
    try {
      if (action === 'detail') return await openDetail(id);
      if (action === 'edit') {
        const app = await applicationService.get(id);
        editingId = app.id;
        currentApp = app;
        fillForm({
          title: app.title, purpose: app.purpose, description: app.description,
          startLocal: toLocalInput(app.start_time), endLocal: toLocalInput(app.end_time),
          maxAltitudeM: app.max_altitude_m, droneTotal: app.drone_total,
          expectedAudience: app.expected_audience, isNight: app.is_night,
          ring: ringOf(app.flight_area),
          drones: app.drones || [],
          ...Object.fromEntries(DECLARATION_FIELDS.map(({ key, server }) => [key, app[server] || ''])),
          groundSafetyConfirmed: Boolean(app.ground_safety_confirmed),
        });
        await refreshAttachmentArea(app);
        const hint = $('apEditingHint');
        hint.textContent = `正在编辑草稿 #${app.id}（${app.application_no || '无申报编号'}）；保存后将更新这份申请。`;
        hint.hidden = false;
        setView('new');
        return;
      }
      if (action === 'precheck') {
        const raw = await applicationService.precheck(id);
        if (box) renderReport(box, raw, '申请单合规预审报告');
        notify('合规预审完成（纯读）');
        return;
      }
      if (action === 'submit') {
        try {
          await applicationService.submit(id);
          notify('已提交申报，可在列表中查看预审进度');
          await loadMine();
          await openDetail(id);
        } catch (err) {
          const conflict = conflictFromError(err);
          if (conflict && box) renderConflict(box, conflict, '提交被冲突判定阻断');
          else throw err;
        }
        return;
      }
      if (action === 'revise') {
        await applicationService.revise(id);
        notify('已退回草稿，修改后可重新提交');
        await loadMine();
        return openDetail(id);
      }
      if (action === 'cancel') {
        if (!window.confirm('确认撤销这份申请？撤销后不可恢复。')) return;
        await applicationService.cancel(id);
        notify('申请已撤销');
        await loadMine();
        return openDetail(id);
      }
      if (action === 'cancel-hard') return openCancelModal(id);
      if (action === 'export') {
        const blob = await applicationService.exportPackage(id);
        const app = currentApp?.id === id ? currentApp : await applicationService.get(id);
        downloadBlob(blob, exportFilename(app));
        notify('申报包 PDF 已开始下载');
        return;
      }
      if (action === 'delete') {
        if (!window.confirm('确认删除这份草稿？不可恢复。')) return;
        await applicationService.remove(id);
        $('apDetail').hidden = true;
        notify('草稿已删除');
        await loadMine();
      }
    } catch (err) {
      setStatus(`操作失败：${err.message}`, 'error');
      notify(err.message);
    }
  }

  /* ---------------------- 表单动作 ---------------------- */

  async function runPrecheck(form) {
    const box = $('apFormResult');
    try {
      setStatus('正在运行合规预审…');
      const raw = await complianceService.precheck(toPrecheckPayload(form));
      renderReport(box, raw, '申报前合规预审报告');
      setStatus('合规预审完成，未改变任何申请状态', 'success');
      notify('合规预审完成（纯读，未落库）');
    } catch (err) {
      setStatus(`合规预审失败：${err.message}`, 'error');
      notify(err.message);
    }
  }

  async function saveDraft(form) {
    try {
      const app = editingId
        ? await applicationService.update(editingId, form)
        : await applicationService.create(form);
      editingId = app.id;
      const hint = $('apEditingHint');
      hint.textContent = `草稿已保存：#${app.id}。可继续修改或提交申报。`;
      hint.hidden = false;
      clearFormCache();
      notify(editingId ? '草稿已保存，可继续上传附件' : '草稿已创建，可继续上传附件');
      await loadMine();
      await refreshAttachmentArea();
    } catch (err) {
      setStatus(`保存草稿失败：${err.message}`, 'error');
      notify(err.message);
    }
  }

  async function submitForm(form) {
    const box = $('apFormResult');
    try {
      let id = editingId;
      if (id) await applicationService.update(id, form);
      else {
        const app = await applicationService.create(form);
        id = app.id;
        editingId = id;
      }
      try {
        await applicationService.submit(id);
      } catch (err) {
        const conflict = conflictFromError(err);
        if (conflict) {
          renderConflict(box, conflict, '提交被冲突判定阻断');
          setStatus('提交被阻断：请按冲突明细修改后重试', 'error');
          notify('存在阻断级冲突，请修改后重试');
          await loadMine();
          return;
        }
        throw err;
      }
      clearFormCache();
      $('apAttachmentSection').hidden = true;
      notify('申请已提交申报');
      setStatus('申请已提交，等待内部人员预审', 'success');
      await loadMine();
      setView('mine');
      await openDetail(id);
    } catch (err) {
      setStatus(`提交失败：${err.message}`, 'error');
      notify(err.message);
    }
  }

  /* ---------------------- 事件绑定 ---------------------- */

  function bindEvents() {
    if ($('apLoginView').dataset.bound) return;
    $('apLoginView').dataset.bound = '1';

    document.querySelectorAll('.ap-demo-chip').forEach(chip => {
      chip.addEventListener('click', () => {
        $('apLoginUsername').value = chip.dataset.user || '';
        $('apLoginPassword').value = chip.dataset.pass || '';
        document.querySelectorAll('.ap-demo-chip').forEach(c => c.classList.remove('active'));
        chip.classList.add('active');
        showError('');
        $('apLoginPassword').focus();
      });
    });
    $('apBtnTogglePwd')?.addEventListener('click', () => {
      const pwd = $('apLoginPassword');
      const show = pwd.type === 'password';
      pwd.type = show ? 'text' : 'password';
      $('apBtnTogglePwd').textContent = show ? '隐藏' : '显示';
    });

    $('apLoginForm').addEventListener('submit', async ev => {
      ev.preventDefault();
      const username = $('apLoginUsername').value.trim();
      const password = $('apLoginPassword').value;
      if (!username || !password) { showError('请输入账号与密码'); return; }
      showError('');
      const btn = $('apBtnLogin');
      btn.disabled = true;
      btn.textContent = '登录中…';
      try {
        await auth.login(username, password);
        const user = await auth.me();
        $('apLoginPassword').value = '';
        await enter(user);
      } catch (err) {
        await explainLoginError(err, username);
      } finally {
        btn.disabled = false;
        btn.textContent = '登录服务门户';
      }
    });

    $('apBtnShowRegister')?.addEventListener('click', () => showRegister(true));
    $('apBtnBackLogin')?.addEventListener('click', () => showRegister(false));
    $('apRegUserType')?.addEventListener('change', syncOrgRow);
    $('apRegisterForm')?.addEventListener('submit', async ev => {
      ev.preventDefault();
      const regError = $('apRegError');
      const payload = {
        username: $('apRegUsername').value.trim(),
        password: $('apRegPassword').value,
        real_name: $('apRegRealName').value.trim(),
        user_type: $('apRegUserType').value,
        org_name: $('apRegOrgName').value.trim(),
      };
      if (!payload.username || !payload.password || !payload.real_name) {
        regError.textContent = '请填写账号、密码与姓名';
        regError.hidden = false;
        return;
      }
      if (payload.password.length < 8) {
        regError.textContent = '密码至少 8 位';
        regError.hidden = false;
        return;
      }
      if (payload.user_type === 'organization' && !payload.org_name) {
        regError.textContent = '单位申请者必须填写单位名称';
        regError.hidden = false;
        return;
      }
      regError.hidden = true;
      const btn = $('apBtnRegister');
      btn.disabled = true;
      btn.textContent = '提交中…';
      try {
        const result = await auth.register(payload);
        $('apRegisterForm').reset();
        syncOrgRow();
        showRegister(false);
        $('apLoginUsername').value = payload.username;
        $('apLoginPassword').value = '';
        showError(result?.detail || '注册成功，请等待系统管理员预审激活后登录', 'success');
      } catch (err) {
        regError.textContent = err?.message || '注册失败，请稍后重试';
        regError.hidden = false;
      } finally {
        btn.disabled = false;
        btn.textContent = '提交注册';
      }
    });

    document.querySelectorAll('[data-view]').forEach(node => {
      node.addEventListener('click', () => setView(node.dataset.view));
    });
    $('apBtnCloseDetail').addEventListener('click', () => { $('apDetail').hidden = true; });
    $('apBtnRefreshList').addEventListener('click', () => loadMine().catch(() => {}));
    $('apStatusFilter').addEventListener('change', renderList);
    $('apAppList').addEventListener('click', ev => {
      const btn = ev.target.closest('button[data-action]');
      if (btn) runListAction(btn.dataset.action, Number(btn.dataset.id));
    });
    $('apDetailBody').addEventListener('click', ev => {
      const btn = ev.target.closest('button[data-action]');
      if (btn) runListAction(btn.dataset.action, Number(btn.dataset.id));
    });

    /* ---------- 12-04 增量交互 ---------- */
    populateAttachmentCategories();
    $('apDrones')?.addEventListener('click', ev => {
      const btn = ev.target.closest('button[data-drone-remove]');
      if (!btn) return;
      const rows = Array.from(document.querySelectorAll('#apDrones .ap-drone-item'));
      if (rows.length <= 1) { notify('至少保留一行机型'); return; }
      btn.closest('.ap-drone-item').remove();
      Array.from(document.querySelectorAll('#apDrones .ap-drone-item'))
        .forEach((row, i) => { row.dataset.droneRow = String(i + 1); });
      updateDroneSum();
      scheduleFormCache();
    });
    $('apBtnAddDrone')?.addEventListener('click', () => {
      const rows = Array.from(document.querySelectorAll('#apDrones .ap-drone-item'));
      if (rows.length >= 10) { notify('最多添加 10 行机型'); return; }
      const box = $('apDrones');
      box.insertAdjacentHTML('beforeend', droneRowHTML({}, rows.length + 1));
      updateDroneSum();
      scheduleFormCache();
    });
    $('apDroneTotal')?.addEventListener('input', updateDroneSum);
    $('apBtnCancelClose')?.addEventListener('click', closeCancelModal);
    $('apBtnCancelConfirm')?.addEventListener('click', () => { confirmCancelHard().catch(() => {}); });
    $('apCancelModal')?.addEventListener('click', ev => {
      if (ev.target === $('apCancelModal')) closeCancelModal();
    });
    $('apBtnUploadAttach')?.addEventListener('click', () => { uploadAttachment().catch(() => {}); });
    $('apDetailBody')?.addEventListener('click', ev => {
      const btn = ev.target.closest('button[data-attach-download]');
      if (!btn) return;
      downloadAttachment(Number(btn.dataset.appId), Number(btn.dataset.attachDownload)).catch(err => notify(err.message));
    });
    $('apCredentialSelect')?.addEventListener('change', ev => {
      const c = credentials.find(item => String(item.id) === ev.target.value);
      if (!c) return;
      const note = credentialSvc.isExpired(c)
        ? '该证件已过期，但仍可引用；不影响提交。' : '已引用证件号码';
      notify(note);
    });
    $('apBtnApplyCredential')?.addEventListener('click', () => {
      const c = credentials.find(item => String(item.id) === $('apCredentialSelect').value);
      if (!c) { notify('请先选择一条常用证件'); return; }
      const target = document.querySelector('#apDrones .ap-drone-item [data-f="operator_license_no"]');
      credentialSvc.fillTarget(target, c);
      notify(credentialSvc.isExpired(c)
        ? '已引用过期证件号码（仅文本，不阻断提交）' : '已引用证件号码');
    });
    $('apBtnAddCredential')?.addEventListener('click', () => {
      $('apCredentialForm').hidden = !$('apCredentialForm').hidden;
    });
    $('apBtnSaveCredential')?.addEventListener('click', () => { saveCredential().catch(() => {}); });
    $('apCredentialList')?.addEventListener('click', ev => {
      const btn = ev.target.closest('button[data-credential-remove]');
      if (btn) removeCredential(Number(btn.dataset.credentialRemove)).catch(() => {});
    });

    /* ---------- 飞行区域选区画板 ---------- */

    $('apRing')?.addEventListener('change', () => {
      const text = $('apRing').value.trim();
      if (!text) { applyRing([], '清空'); return; }
      try { applyRing(parseRingInput(text), '手动输入'); }
      catch (err) { setMapStatus(`手动坐标无效：${err.message}`, 'error'); }
    });

    $('apBtnDraw')?.addEventListener('click', () => {
      ensureMapReady().then(() => {
        if (!adapter) return;
        adapter.startDraw();
        setMapStatus('逐点单击绘制飞行区域，双击 / 右键 / 再次点击「结束绘制」完成');
      });
    });
    $('apBtnFinishDraw')?.addEventListener('click', () => adapter?.finishDraw());
    $('apBtnClearRing')?.addEventListener('click', () => {
      applyRing([], '清空');
      $('apRing').value = '[]';
    });
    $('apBtnFitRing')?.addEventListener('click', () => adapter?.fitView());
    $('apBtnApplyZone')?.addEventListener('click', () => {
      const select = $('apZoneSelect');
      const zones = refAreas.filter(a => a.kind === 'zone');
      const zone = zones[Number(select?.value)];
      if (!zone) { setMapStatus('请先选择一个可申请空域', 'error'); return; }
      applyRing(shrinkRing(zone.ring), `套用「${zone.attrs.name || zone.attrs.code || '空域'}」`);
    });
    $('apBtnPasteRing')?.addEventListener('click', () => {
      const details = $('apRing')?.closest('details');
      const text = $('apRing')?.value.trim();
      if (!text) {
        if (details) details.open = true;
        $('apRing')?.focus();
        setMapStatus('请在手动输入区粘贴坐标，然后再次点击「粘贴坐标」应用');
        return;
      }
      try { applyRing(parseRingInput(text), '粘贴坐标'); }
      catch (err) {
        if (details) details.open = true;
        setMapStatus(`坐标解析失败：${err.message}`, 'error');
      }
    });

    // 预审是纯读建议，不因必填项缺失而拒绝；提交仍走 collectForm() 严格校验。
    $('apBtnPrecheckForm').addEventListener('click', () => {
      try { runPrecheck(collectFormLoose()); }
      catch (err) { setStatus(err.message, 'error'); notify(err.message); }
    });
    $('apBtnClearForm')?.addEventListener('click', () => {
      resetForm({ emptyRing: true });
      setStatus('表单已清空，可重新填写', '');
    });
    $('apForm')?.addEventListener('input', scheduleFormCache);
    $('apForm')?.addEventListener('change', scheduleFormCache);
    $('apBtnSaveDraft').addEventListener('click', () => {
      try { saveDraft(collectForm()); }
      catch (err) { setStatus(err.message, 'error'); notify(err.message); }
    });
    $('apBtnSubmitApp').addEventListener('click', () => {
      try { submitForm(collectForm()); }
      catch (err) { setStatus(err.message, 'error'); notify(err.message); }
    });

    $('apPcForm').addEventListener('submit', async ev => {
      ev.preventDefault();
      const body = {
        activityName: $('apPcName').value.trim(),
        organizer: $('apPcOrganizer').value.trim(),
        activityType: $('apPcType').value,
        centerLng: num($('apPcLng').value), centerLat: num($('apPcLat').value),
        takeoffLng: num($('apPcLng').value), takeoffLat: num($('apPcLat').value),
        altLower: 60,
        altUpper: num($('apPcAlt').value, 100),
        formationCount: num($('apPcDrones').value, 100),
        expectedAudience: num($('apPcAudience').value, 0),
        isNight: $('apPcNight').checked,
        startTime: new Date($('apPcStart').value).toISOString(),
        endTime: new Date($('apPcEnd').value).toISOString(),
        maxTakeoffWeightKg: 15, maxSpeedMs: 15,
      };
      const btn = $('apBtnPrecheck');
      btn.disabled = true;
      try {
        setStatus('正在运行合规预审…');
        const raw = await complianceService.precheck(body);
        renderReport($('apPrecheckResult'), raw, '独立合规预审报告');
        setStatus('合规预审完成，未改变任何申请状态', 'success');
      } catch (err) {
        setStatus(`合规预审失败：${err.message}`, 'error');
        notify(err.message);
      } finally { btn.disabled = false; }
    });
  }

  function toLocalInput(value) {
    if (!value) return '';
    const d = new Date(value);
    if (Number.isNaN(d.getTime())) return '';
    const pad = n => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
  }

  function ringOf(geometry) {
    try {
      const coords = geometry?.coordinates;
      const ring = Array.isArray(coords) ? coords[0]?.[0] || coords[0] : null;
      return Array.isArray(ring) ? ring.map(p => [Number(p[0]), Number(p[1])]) : [];
    } catch { return []; }
  }

  async function enter(user) {
    me = user;
    $('apUserBadge').textContent = `${me.real_name || me.username} · ${me.org_name || '个人申请者'}`;
    $('apWelcomeName').textContent = me.real_name || me.username;
    $('apLoginView').hidden = true;
    $('apWorkspace').hidden = false;
    // 有会话缓存时优先恢复；否则才用默认空白表单。
    if (!$('apRing').value && !restoreFormCache()) resetForm();
    const now = new Date();
    const future = new Date(now.getTime() + 24 * 20 * 3600 * 1000);
    $('apPcStart').value = toLocalInput(future);
    $('apPcEnd').value = toLocalInput(new Date(future.getTime() + 30 * 60 * 1000));
    bindEvents();
    setView('mine');
    await loadMine();
    await loadCredentials();
  }

  return {
    enter, showLogin, showError, focus, setView,
    onLogout() {
      auth.logout();
      me = null;
      allApps = [];
      editingId = null;
      adapter?.destroy();
      adapter = null;
      pickerReady = false;
      mapInitializing = false;
      pendingCancelId = null;
      credentials = [];
      currentApp = null;
      $('apAttachmentSection').hidden = true;
      refAreas = [];
      currentRing = [];
      $('apDetail').hidden = true;
      showLogin();
      setStatus('已退出登录');
      focus();
    },
  };
}
