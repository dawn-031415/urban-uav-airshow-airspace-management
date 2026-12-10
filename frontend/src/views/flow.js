/**
 * 主业务流程视图：飞行申请草稿 -> 冲突预检 -> 提交申报 -> 内部预审 -> 结果归档。
 *
 * 全部状态变更都通过后端状态机接口完成；本视图只负责展示、编辑与动作派发。
 * 与区域登记工作台共用顶栏 / 状态栏，通过 main.js 的导航切换。
 */
import { $, toast, setStatus, setBusy } from '../ui.js';
import { firstRing, validateRing } from '../geo/geometry.js';
import {
  STATUS, STATUS_META, FLOW_STEPS,
  defaultApplicationForm, fromServerApplication,
  validateApplicationForm, normalizeConflicts, conflictFromError,
  normalizePrecheck, RISK_META, FINDING_TONE, FINDING_LABEL,
  availableActions, applicationSummary, shrinkRing, parseRingInput,
  formatDateTime, formatRange, formatArea, formatBytes,
} from '../api/applications.js';
import { createAreaPicker } from '../map/area-picker.js';

const node = (tag, cls = '', text = '') => {
  const el = document.createElement(tag);
  if (cls) el.className = cls;
  if (text !== '' && text != null) el.textContent = String(text);
  return el;
};
const safeRing = boundary => {
  try { return boundary ? firstRing(boundary) : []; }
  catch { return []; }
};

export function mountFlow({ service, config }) {
  let me = null;
  let apps = [];
  let queue = [];
  let zones = [];
  let nofly = [];
  let logs = [];
  let current = null;      // 服务端对象；null = 尚未保存的本地草稿
  let form = null;         // 当前表单初值（ring / drones 的权威副本）
  let dirty = false;
  let conflict = null;     // 最近一次预检 / 409 阻断明细
  let precheck = null;     // 最近一次合规预审 + 风险评分结果
  let activeTab = 'basic';
  let picker = null;
  let busy = false;

  const isReviewer = () => Boolean(me?.is_reviewer || me?.is_admin);
  const currentId = () => current?.id || null;
  const acts = () => availableActions(
    current || { status: STATUS.DRAFT, applicant_info: me ? { id: me.id } : null }, me);

  /* ---------------- 表单 ---------------- */

  function renderDroneRows() {
    const box = $('droneRows');
    box.replaceChildren();
    const list = form?.drones?.length ? form.drones : [{}];
    list.forEach((d, i) => {
      const row = node('div', 'drone-row');
      const fields = [
        ['model_name', 'text', '如 M300'],
        ['quantity', 'number', ''],
        ['operator_name', 'text', '姓名'],
        ['operator_license_no', 'text', '选填'],
      ];
      for (const [key, type, placeholder] of fields) {
        const input = node('input');
        input.type = type;
        input.dataset.field = key;
        input.placeholder = placeholder;
        if (type === 'number') { input.min = '1'; }
        input.value = d[key] ?? (key === 'quantity' ? 1 : '');
        if (key === 'quantity') input.classList.add('narrow');
        row.append(input);
      }
      const del = node('button', 'row-del', '×');
      del.type = 'button';
      del.title = `删除第 ${i + 1} 行`;
      del.dataset.index = String(i);
      row.append(del);
      box.append(row);
    });
  }

  function readDroneRows() {
    return [...$('droneRows').querySelectorAll('.drone-row')].map(row => {
      const out = {};
      row.querySelectorAll('input[data-field]').forEach(input => {
        out[input.dataset.field] = input.dataset.field === 'quantity'
          ? Number(input.value || 0) : input.value.trim();
      });
      out.max_takeoff_weight_g = '';
      out.operator_phone = '';
      out.remark = '';
      return out;
    });
  }

  function fillForm() {
    if (!form) return;
    $('appTitle').value = form.title || '';
    $('appPurpose').value = form.purpose || 'performance';
    $('appDesc').value = form.description || '';
    $('appStart').value = form.startLocal || '';
    $('appEnd').value = form.endLocal || '';
    $('appAltitude').value = form.maxAltitudeM ?? 100;
    $('appDroneTotal').value = form.droneTotal ?? 1;
    $('appAudience').value = form.expectedAudience ?? 0;
    $('appNight').checked = Boolean(form.isNight);
    $('appZone').textContent = current?.zone_info
      ? `${current.zone_info.code} · ${current.zone_info.name}`
      : '提交后由规则引擎自动归属';
    $('appRing').value = JSON.stringify(form.ring || []);
    renderDroneRows();
    picker?.setRing(form.ring || []);
  }

  function collectForm() {
    return {
      ...(form || {}),
      title: $('appTitle').value.trim(),
      purpose: $('appPurpose').value,
      description: $('appDesc').value.trim(),
      startLocal: $('appStart').value,
      endLocal: $('appEnd').value,
      maxAltitudeM: Number($('appAltitude').value || 0),
      droneTotal: Number($('appDroneTotal').value || 0),
      expectedAudience: Number($('appAudience').value || 0),
      isNight: $('appNight').checked,
      drones: readDroneRows(),
      ring: picker ? picker.getRing() : (form?.ring || []),
    };
  }

  function setFormReadonly(readonly) {
    document.querySelectorAll('#flowPanel .tab-panel input, '
      + '#flowPanel .tab-panel select, '
      + '#flowPanel .tab-panel textarea, '
      + '#flowPanel .tab-panel button').forEach(el => { el.disabled = readonly; });
    picker?.setReadonly(readonly);
    const canReview = acts().canReview;
    $('reviewOpinion').disabled = !canReview;
    if ($('reviewConditions')) $('reviewConditions').disabled = !canReview;
    ['btnApprove', 'btnApproveConditional', 'btnReturn', 'btnReject'].forEach(id => {
      if ($(id)) $(id).disabled = !canReview;
    });
    $('btnPrecheck').disabled = !currentId();
    $('btnUpload').disabled = !acts().canUpload;
    $('attachmentFile').disabled = !acts().canUpload;
    $('attachmentCategory').disabled = !acts().canUpload;
  }

  /* ---------------- 顶部流程步骤 ---------------- */

  function currentStep() {
    if (!current) return 1;
    const base = STATUS_META[current.status]?.step || 1;
    if (current.status === STATUS.DRAFT && conflict) return 2;
    if (current.status === STATUS.SUBMITTED) return 4;
    return base;
  }

  function renderSteps() {
    const ol = $('flowSteps');
    ol.replaceChildren();
    const step = currentStep();
    FLOW_STEPS.forEach((s, i) => {
      const n = i + 1;
      const li = node('li', `flow-step${n < step ? ' done' : ''}${n === step ? ' current' : ''}`);
      li.append(node('span', 'step-no', n < step ? '✓' : s.no));
      const body = node('div', 'step-body');
      body.append(node('b', '', s.label), node('small', '', s.desc));
      li.append(body);
      ol.append(li);
    });
  }

  function renderRole() {
    const box = $('flowRole');
    box.replaceChildren();
    if (!me) return;
    const role = isReviewer() ? '预审端' : '申请端';
    box.append(node('span', 'role-tag', role));
    box.append(node('b', '', me.real_name || me.username || ''));
    box.append(node('small', '', me.role_display || me.role || ''));
  }

  /* ---------------- 列表 / 队列 ---------------- */

  function renderList() {
    $('appCount').textContent = `(${apps.length})`;
    const box = $('appList');
    box.replaceChildren();
    const visible = apps.filter(a => !$('appFilter').value || a.status === $('appFilter').value);
    if (!visible.length) {
      const empty = node('div', 'empty-state');
      empty.append(node('b', '', '暂无申请单'),
        node('span', '', apps.length ? '当前筛选条件下没有记录' : '点击「新建申请」开始主流程'));
      box.append(empty);
      return;
    }
    for (const app of visible) {
      const s = applicationSummary(app);
      const item = node('button', `app-item${app.id === currentId() ? ' active' : ''}`);
      item.type = 'button';
      item.dataset.id = String(app.id);
      const top = node('div', 'app-item-top');
      top.append(node('span', `status-pill ${s.tone}`, s.statusLabel),
        node('span', 'app-no', s.no));
      const title = node('div', 'app-item-title', s.title);
      const meta = node('div', 'app-item-meta');
      meta.append(node('span', '', s.window), node('span', 'dot'),
        node('span', '', s.applicant || s.purpose));
      if (app.conflict_level && app.conflict_level !== 'unchecked') {
        meta.append(node('span', `conflict-mini ${app.conflict_level}`,
          app.conflict_level === 'blocking' ? '阻断' : app.conflict_level === 'warning' ? '提示' : '无冲突'));
      }
      item.append(top, title, meta);
      box.append(item);
    }
  }

  function renderQueue() {
    const card = $('queueCard');
    card.hidden = !isReviewer();
    if (!isReviewer()) return;
    $('queueCount').textContent = `(${queue.length})`;
    const box = $('queueList');
    box.replaceChildren();
    if (!queue.length) {
      box.append(node('div', 'queue-empty', '当前没有待预审申请'));
      return;
    }
    queue.forEach(app => {
      const s = applicationSummary(app);
      const item = node('button', 'queue-item');
      item.type = 'button';
      item.dataset.id = String(app.id);
      item.append(node('b', '', s.title), node('span', '', s.no),
        node('small', '', `提交 ${formatDateTime(app.submitted_at)} · ${s.applicant}`));
      box.append(item);
    });
  }

  /* ---------------- 详情头部 ---------------- */

  function renderHeader() {
    const pill = $('appStatusPill');
    const meta = STATUS_META[current?.status] || null;
    pill.className = `status-pill ${meta?.tone || 'slate'}`;
    pill.textContent = meta?.label || '未保存草稿';
    $('appHeading').textContent = current?.title || form?.title || '新建飞行申请';
    $('appSub').textContent = current
      ? (current.application_no
        ? `申报编号 ${current.application_no} · ${meta?.hint || ''}`
        : `本地草稿 #${current.id} · ${meta?.hint || ''}`)
      : '填写信息后保存为草稿，草稿不占用申报编号';

    const box = $('appMeta');
    box.replaceChildren();
    if (current) {
      const rows = [
        ['申报人', current.applicant_info?.real_name || current.applicant_info?.username || '—'],
        ['飞行窗口', formatRange(current.start_time, current.end_time)],
        ['冲突级别', current.conflict_level || 'unchecked'],
      ];
      if (Array.isArray(current.drones) && current.drones.length) {
        rows.push(['机型明细', current.drones.map(d =>
          `${d.model_name || '—'} × ${d.quantity ?? 0} 架`).join('；')]);
      }
      if (current.risk_level && current.risk_level !== 'unrated') {
        const rm = RISK_META[current.risk_level] || RISK_META.unrated;
        rows.push(['风险等级', `${rm.label}${current.risk_score != null ? ` · ${current.risk_score}` : ''}`]);
      }
      rows.forEach(([k, v]) => {
        const r = node('div', 'meta-row');
        r.append(node('span', '', k), node('b', '', v));
        box.append(r);
      });
    }
  }

  /* ---------------- 附件 / 机型 / 记录 ---------------- */

  function renderAttachments() {
    const box = $('attachmentList');
    box.replaceChildren();
    const list = current?.attachments || [];
    if (!list.length) {
      box.append(node('div', 'empty-state small', '暂无附件材料'));
      return;
    }
    for (const a of list) {
      const item = node('div', 'attachment-item');
      const info = node('div', 'att-info');
      info.append(node('b', '', a.original_name || '附件'),
        node('small', '', `${a.category_display || a.category} · ${formatBytes(a.size_bytes)} · ${formatDateTime(a.uploaded_at)}`));
      item.append(info);
      if (a.file) {
        const link = node('a', 'att-link', '查看');
        link.href = a.file;
        link.target = '_blank';
        link.rel = 'noopener';
        item.append(link);
      }
      box.append(item);
    }
  }

  function renderHistory() {
    const tl = $('appTimeline');
    tl.replaceChildren();
    const add = (title, time, desc, tone = '') => {
      const li = node('li', `tl-item${tone ? ` ${tone}` : ''}`);
      li.append(node('div', 'tl-dot'));
      const body = node('div', 'tl-body');
      body.append(node('b', '', title), node('small', '', time || '—'));
      if (desc) body.append(node('p', '', desc));
      li.append(body);
      tl.append(li);
    };
    if (!current) {
      add('填写申请草稿', '未保存', '保存草稿后进入冲突预检环节');
    } else {
      add('创建申请草稿', formatDateTime(current.created_at),
        `申请人 ${current.applicant_info?.real_name || current.applicant_info?.username || '—'}`);
      if (current.submitted_at) {
        add('提交申报', formatDateTime(current.submitted_at),
          `申报编号 ${current.application_no || '—'} · 冲突判定 ${current.conflict_level || 'unchecked'}`);
      }
      (current.reviews || []).forEach(r => add(
        `${r.action_display || (r.action === 'approve' ? '预审通过' : '退回补正')} · ${r.reviewer_name || ''}`,
        formatDateTime(r.decided_at), r.opinion,
        r.action === 'approve' ? 'good' : 'bad'));
      if (current.decided_at && !(current.reviews || []).length) {
        add('预审完成', formatDateTime(current.decided_at), '');
      }
      const meta = STATUS_META[current.status];
      add(`当前状态：${meta?.label || current.status}`, '', meta?.hint || '');
    }

    const reviews = $('reviewList');
    reviews.replaceChildren();
    const list = current?.reviews || [];
    if (!list.length) {
      reviews.append(node('div', 'empty-state small', '尚未产生预审意见'));
    } else {
      list.forEach(r => {
        const card = node('div', `review-item ${r.action}`);
        const head = node('div', 'review-head');
        head.append(node('b', '', r.action_display || r.action),
          node('span', '', `${r.reviewer_name || ''} · ${formatDateTime(r.decided_at)}`));
        card.append(head, node('p', '', r.opinion));
        reviews.append(card);
      });
    }

    const snapshot = $('snapshotBox');
    snapshot.replaceChildren();
    const snap = current?.conflict_snapshot;
    if (!snap) {
      snapshot.append(node('div', 'empty-state small', '草稿阶段无快照；提交成功时写入'));
    } else {
      const c = normalizeConflicts({ ...snap, items: snap.items || [] });
      snapshot.append(node('div', `snapshot-level ${c?.level || 'none'}`,
        `规则 ${snap.rule_version || 'v1'} · 判定 ${c?.level || 'none'} · ${(snap.items || []).length} 条依据`));
      (snap.items || []).forEach(it => snapshot.append(
        node('div', 'snapshot-line', `${it.code} [${it.level}] ${it.message}`)));
    }

    const showLogs = isReviewer();
    $('logTitle').hidden = !showLogs;
    $('logList').hidden = !showLogs;
    if (showLogs) {
      const box = $('logList');
      box.replaceChildren();
      if (!logs.length) box.append(node('div', 'empty-state small', '暂无操作日志'));
      logs.forEach(l => {
        const row = node('div', 'log-item');
        row.append(node('code', '', l.action || ''),
          node('span', '', `${l.actor_name || l.actor || '系统'} · ${formatDateTime(l.created_at)}`));
        const detail = l.detail && typeof l.detail === 'object'
          ? JSON.stringify(l.detail) : String(l.detail || '');
        if (detail) row.append(node('small', '', detail));
        box.append(row);
      });
    }
  }

  /* ---------------- 冲突预检 / 预审卡 ---------------- */

  function renderConflicts() {
    const summary = $('conflictSummary');
    const itemsBox = $('conflictItems');
    summary.replaceChildren();
    itemsBox.replaceChildren();
    $('ruleVersion').textContent = `规则 ${conflict?.ruleVersion || 'v1'}`;
    if (!conflict) {
      const empty = node('div', 'conflict-empty');
      empty.append(node('b', '', '尚未运行预检'),
        node('span', '', '保存草稿后点击「运行冲突预检」，服务端将返回 C-01 ~ C-08 判定依据。'));
      summary.append(empty);
      return;
    }
    const level = conflict.level || 'none';
    const badge = node('div', `conflict-level ${level}`);
    badge.append(node('b', '', level === 'blocking' ? '存在阻断级冲突'
      : level === 'warning' ? '仅提示级冲突' : '未发现冲突'),
      node('span', '', conflict.blocked
        ? '提交将被拒绝，请调整飞行区域或时段'
        : level === 'warning' ? '允许提交，判定快照会写入申请单' : '可安全提交申请'));
    summary.append(badge);
    const counts = node('div', 'conflict-counts');
    counts.append(node('span', 'blocking', `阻断 ${conflict.blocking.length}`),
      node('span', 'warning', `提示 ${conflict.warning.length}`),
      node('span', '', `检测于 ${formatDateTime(conflict.checkedAt)}`));
    summary.append(counts);
    if (!conflict.items.length) {
      itemsBox.append(node('div', 'empty-state small', '规则 C-01 ~ C-08 均未命中'));
      return;
    }
    conflict.items.forEach(it => {
      const card = node('div', `conflict-item ${it.level}`);
      const head = node('div', 'ci-head');
      head.append(node('code', '', it.code),
        node('span', 'ci-rule', it.ruleName),
        node('span', `ci-level ${it.level}`, it.level === 'blocking' ? '阻断' : '提示'));
      card.append(head, node('p', '', it.message));
      if (it.refName) card.append(node('small', '', `关联对象：${it.refName}`));
      itemsBox.append(card);
    });
  }

  function renderRisk() {
    const summary = $('riskSummary');
    const ring = $('riskRing');
    const factorsBox = $('riskFactors');
    const findingsBox = $('riskFindings');
    const matsBox = $('riskMaterials');
    const recBox = $('riskRec');
    [summary, ring, factorsBox, findingsBox, matsBox, recBox].forEach(b => b.replaceChildren());
    const computedBox = $('riskComputed');
    if (computedBox) computedBox.replaceChildren();
    $('riskVersion').textContent = `规则 ${precheck?.ruleVersion || 'v2'}`;
    if (!precheck) {
      summary.append(node('div', 'risk-empty', '尚未运行合规预审'));
      return;
    }
    // 参考 computeHeight / check_slot_capacity 的输出：AGL 换算与时段容量
    if (computedBox) {
      const h = precheck.computed?.height || {};
      const slot = precheck.slot || {};
      if (Object.keys(h).length || slot.capacity != null) {
        const pair = node('div', 'height-pair');
        for (const [label, value] of [
          ['最低 AGL', h.altLowerAgl], ['最高 AGL', h.altUpperAgl],
          ['起降点真高', h.altUpperByTakeoff], ['地形修正', h.groundOffset],
        ]) {
          const cell = node('div', 'height-box');
          cell.append(node('span', '', label),
            node('b', '', `${Number(value || 0).toFixed(1)} m`));
          pair.append(cell);
        }
        computedBox.append(pair);
        if (slot.capacity != null) {
          computedBox.append(node('div', 'inline-hint',
            `时间槽 ${slot.timeSlotMinutes || 15} 分钟 · 安全缓冲 ${slot.timeSafetyBufferMinutes || 30} 分钟 / ${slot.verticalSafetyBufferMeters || 30} 米 · 容量 ${slot.occupied || 0}/${slot.capacity}${slot.blocked ? '（已占满）' : ''}`));
        }
      }
    }
    const level = precheck.level || 'none';
    const badge = node('div', `risk-level ${level}`);
    badge.append(node('b', '', level === 'blocking' ? '存在阻断项'
      : level === 'warning' ? '存在提示项' : '未发现阻断'),
      node('span', '', precheck.blocked ? '请处理阻断项后再提交'
        : level === 'warning' ? '可提交，建议参考提示项' : '可安全提交'));
    summary.append(badge);

    const risk = precheck.risk;
    if (risk) {
      const meta = RISK_META[risk.level] || RISK_META.unrated;
      const toneVar = meta.tone === 'amber' ? 'amber'
        : meta.tone === 'red' ? 'red'
        : meta.tone === 'green' ? 'green' : 'slate';
      const ringEl = node('div', 'score-ring');
      ringEl.style.setProperty('--score', String(risk.score));
      ringEl.style.setProperty('--ring-color', `var(--risk-${toneVar})`);
      const inner = node('div', 'score-ring-inner');
      inner.append(node('b', '', String(risk.score)), node('span', '', meta.label));
      ringEl.append(inner);
      ring.append(ringEl);

      const fc = node('div', 'risk-factor-list');
      const labels = { scale: '编队规模', audience: '观众密度', altitude: '高度超限', night: '夜间飞行', sensitivity: '空域敏感度' };
      for (const [k, v] of Object.entries(risk.factors || {})) {
        const row = node('div', 'risk-factor');
        const head = node('div', 'rf-head');
        head.append(node('span', '', labels[k] || k), node('b', '', `${v}%`));
        const bar = node('div', 'rf-bar');
        const fill = node('span');
        fill.style.width = `${Math.min(100, Number(v) || 0)}%`;
        bar.append(fill);
        row.append(head, bar);
        fc.append(row);
      }
      factorsBox.append(fc);
    } else {
      ring.append(node('div', 'risk-empty', '暂无风险评分'));
    }

    if (!precheck.findings.length) {
      findingsBox.append(node('div', 'empty-state small', '未产生合规发现'));
    } else {
      precheck.findings.forEach(f => {
        const item = node('div', `finding-item ${f.level}`);
        const icon = node('div', 'fi-icon', FINDING_LABEL[f.level] || '—');
        const copy = node('div', 'fi-copy');
        copy.append(node('b', '', `${f.code} · ${f.title}`));
        if (f.advice) copy.append(node('p', '', f.advice));
        if (f.legalBasis) copy.append(node('small', '', `依据：${f.legalBasis}`));
        item.append(icon, copy);
        findingsBox.append(item);
      });
    }

    if (!precheck.materials.length) {
      matsBox.append(node('div', 'empty-state small', '无需额外材料'));
    } else {
      const wrap = node('div', 'checklist');
      precheck.materials.forEach(m => {
        wrap.append(node('span', m.uploaded ? 'ok' : 'missing', `${m.code} ${m.name}`));
      });
      matsBox.append(wrap);
    }

    const rec = precheck.recommendation || {};
    if (rec && rec.path_name) {
      recBox.append(node('div', 'rec-line', `申报路径：${rec.path_name}`));
      if (rec.sla_working_days) recBox.append(node('div', 'rec-line', `建议 SLA：${rec.sla_working_days} 个工作日`));
      if (Array.isArray(rec.countersign_depts) && rec.countersign_depts.length) {
        recBox.append(node('div', 'rec-line', `会签：${rec.countersign_depts.join(' / ')}`));
      }
      if (rec.need_onsite_inspection) recBox.append(node('div', 'rec-line', '需现场核查'));
    }
  }

  async function loadPrecheck(btn) {
    await withBusy(btn, async () => {
      if (!currentId() || dirty) await saveDraft({ quiet: true });
      const raw = await service.precheck(currentId());
      precheck = normalizePrecheck(raw);
      renderRisk();
      setStatus('合规预审完成', 'ok');
      toast('合规预审完成');
    });
  }

  function renderReviewCard() {
    const can = acts().canReview;
    $('reviewCard').classList.toggle('ready', can);
    $('reviewOpinion').disabled = !can;
    if ($('reviewConditions')) $('reviewConditions').disabled = !can;
    ['btnApprove', 'btnApproveConditional', 'btnReturn', 'btnReject'].forEach(id => {
      if ($(id)) $(id).disabled = !can;
    });
    $('btnPrecheck').disabled = !currentId();
  }

  /* ---------------- 操作条 ---------------- */

  const ACTIONS = {
    save: { label: '保存草稿', cls: '', ico: 'save' },
    precheck: { label: '冲突预检', cls: '', ico: 'scan' },
    submit: { label: '提交申报', cls: 'primary', ico: 'upload' },
    cancel: { label: '取消申请', cls: '', ico: 'close' },
    revise: { label: '退回修改', cls: '', ico: 'edit' },
    remove: { label: '删除草稿', cls: 'danger', ico: 'trash' },
    export: { label: '导出申报包（PDF）', cls: '', ico: 'download' },
  };

  function renderActions() {
    const a = acts();
    const keys = [];
    if (!current) keys.push('save');
    else if (a.canEdit) keys.push('save');
    if (currentId()) keys.push('precheck');
    if (a.canSubmit) keys.push('submit');
    if (a.canCancel) keys.push('cancel');
    if (a.canRevise) keys.push('revise');
    if (a.canDelete) keys.push('remove');
    if (currentId()) keys.push('export');

    const box = $('actionBtns');
    box.replaceChildren();
    keys.forEach(key => {
      const spec = ACTIONS[key];
      const btn = node('button', spec.cls, spec.label);
      btn.type = 'button';
      btn.dataset.act = key;
      btn.dataset.ico = spec.ico;
      box.append(btn);
    });

    const note = $('actionNote');
    const meta = STATUS_META[current?.status];
    note.replaceChildren();
    if (!current) {
      note.append(node('span', '', '本地草稿尚未保存 · 保存后才可运行冲突预检'));
    } else if (a.canReview) {
      note.append(node('span', '', '预审端：请在右侧填写预审意见后预审或退回'));
    } else if (a.canEdit) {
      note.append(node('span', '', meta?.hint || ''));
    } else if (!a.isOwner) {
      note.append(node('span', '', '只读：该申请由其他申请者创建'));
    } else {
      note.append(node('span', '', meta?.hint || '当前状态不可编辑'));
    }
  }

  /* ---------------- 参考图层 / 空域下拉 ---------------- */

  function renderZoneSelect() {
    const sel = $('appZoneSelect');
    sel.replaceChildren();
    const free = zones.filter(z => z.zone_type === 'free');
    const ph = node('option', '', free.length ? '选择可申请空域…' : '无可申请空域数据');
    ph.value = '';
    sel.append(ph);
    free.forEach(z => {
      const opt = node('option', '', `${z.code} · ${z.name}（上限 ${z.max_altitude_m} m）`);
      opt.value = String(z.id);
      sel.append(opt);
    });
  }

  function pushReferences() {
    if (!picker) return;
    const refs = [
      ...zones.filter(z => z.zone_type === 'free')
        .map(z => ({ kind: 'zone', ring: safeRing(z.boundary), name: z.name })),
      ...nofly.map(n => ({ kind: 'nofly', ring: safeRing(n.boundary), name: n.name })),
    ];
    picker.setReferences(refs);
  }

  /* ---------------- 整体渲染 ---------------- */

  function renderAll() {
    renderRole();
    renderSteps();
    renderList();
    renderQueue();
    renderHeader();
    renderAttachments();
    renderHistory();
    renderConflicts();
    renderActions();
    renderReviewCard();
    renderZoneSelect();
    const readonly = Boolean(current) && !acts().canEdit;
    setFormReadonly(readonly);
    const note = $('appFormNote');
    note.replaceChildren();
    if (!readonly && form) {
      const check = validateApplicationForm(collectForm());
      (check.warnings || []).forEach(w => note.append(node('div', 'note-line', `提示：${w}`)));
    }
  }

  /* ---------------- 数据加载 ---------------- */

  async function refreshList() {
    apps = await service.list({ ordering: '-created_at' });
  }

  async function refreshQueue() {
    queue = isReviewer() ? await service.reviewQueue() : [];
  }

  async function refreshReferences() {
    const [z, n] = await Promise.all([service.zones(), service.noFlyZones()]);
    zones = z;
    nofly = n;
    pushReferences();
  }

  async function refreshLogs() {
    logs = isReviewer() ? await service.recentLogs() : [];
  }

  async function applyServerObject(obj, { reload = true } = {}) {
    current = obj;
    form = fromServerApplication(obj);
    dirty = false;
    fillForm();
    if (reload) {
      await Promise.all([refreshList(), refreshQueue()]);
      if (isReviewer()) await refreshLogs();
    }
    renderAll();
  }

  async function openById(id, announce = true) {
    const obj = await service.get(id);
    conflict = null;
    precheck = null;
    await applyServerObject(obj, { reload: false });
    activeTab = 'basic';
    switchTab('basic');
    if (isReviewer()) {
      try { await refreshLogs(); renderHistory(); } catch { /* 日志仅内部预审员可读 */ }
    }
    if (announce) setStatus(`已打开申请 ${obj.application_no || `#${obj.id}`}`);
  }

  /* ---------------- 业务动作 ---------------- */

  async function saveDraft({ quiet = false } = {}) {
    const payload = collectForm();
    const check = validateApplicationForm(payload);
    if (!check.ok) {
      switchTab(check.field === 'appRing' ? 'area'
        : check.field === 'appDrones' ? 'drones' : 'basic');
      const field = $(check.field);
      if (field && !field.disabled) field.focus();
      toast(check.reason, 4200);
      throw new Error(check.reason);
    }
    const saved = currentId()
      ? await service.update(currentId(), payload)
      : await service.create(payload);
    await applyServerObject(saved);
    if (!quiet) toast('草稿已保存，可运行冲突预检');
    setStatus('草稿保存成功', 'ok');
    return saved;
  }

  async function withBusy(btn, fn) {
    if (busy) return;
    busy = true;
    if (btn) setBusy(btn, true, '处理中…');
    try { await fn(); }
    catch (err) {
      const msg = err?.message || '操作失败';
      setStatus(`操作失败：${msg}`, 'error');
      toast(msg, 5000);
    } finally {
      busy = false;
      if (btn) setBusy(btn, false);
      // 动作可能改变状态 / 角色可用动作，重新同步只读态，
      // 避免 setBusy 把已禁用的预审按钮重新放开。
      setFormReadonly(Boolean(current) && !acts().canEdit);
    }
  }

  async function runPrecheck(btn) {
    await withBusy(btn, async () => {
      if (!currentId() || dirty) await saveDraft({ quiet: true });
      const raw = await service.conflicts(currentId());
      conflict = normalizeConflicts(raw);
      renderSteps();
      renderConflicts();
      if (conflict?.blocked) {
        setStatus('预检发现阻断级冲突，请调整后重试', 'error');
        toast(`预检发现 ${conflict.blocking.length} 条阻断级冲突`, 5000);
      } else {
        setStatus(conflict?.warning.length
          ? '冲突预检完成，存在提示级冲突' : '冲突预检完成，未发现冲突', 'ok');
        toast(conflict?.warning.length ? '预检完成：仅提示级冲突，允许提交' : '预检完成：未发现冲突');
      }
    });
  }

  async function submitApplication(btn) {
    await withBusy(btn, async () => {
      if (!currentId() || dirty) await saveDraft({ quiet: true });
      const id = currentId();
      try {
        const saved = await service.submit(id);
        conflict = normalizeConflicts(saved?.conflict_snapshot);
        await applyServerObject(saved);
        setStatus(`提交成功，申报编号 ${saved.application_no || '—'}`, 'ok');
        toast(`提交成功：${saved.application_no || ''}`);
      } catch (err) {
        const blocked = conflictFromError(err);
        if (blocked) {
          conflict = blocked;
          renderConflicts();
          setStatus('存在阻断级冲突，提交已被拒绝', 'error');
          toast('提交被阻断：请查看右侧判定依据', 5000);
          return;
        }
        throw err;
      }
    });
  }

  async function exportPackage(btn) {
    const id = currentId();
    if (!id) return;
    await withBusy(btn, async () => {
      try {
        const blob = await service.exportPackage(id);
        const no = String(current?.application_no || `APP${id}`)
          .replace(/[^\w\u4e00-\u9fa5-]/g, '_');
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.download = `${no}_申报包.pdf`;
        document.body.appendChild(link);
        link.click();
        link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1500);
        toast('申报包 PDF 已开始下载');
      } catch (err) {
        toast(`导出失败：${err.message || err}`, 4200);
      }
    });
  }

  async function simpleAction(btn, key) {
    await withBusy(btn, async () => {
      const id = currentId();
      if (!id) return;
      if (key === 'remove') {
        if (!confirm('确定删除这份草稿？删除后不可恢复。')) return;
        await service.remove(id);
        current = null;
        form = defaultApplicationForm({ center: config.mapCenter });
        conflict = null;
        fillForm();
        await refreshList();
        renderAll();
        toast('草稿已删除');
        setStatus('草稿删除成功', 'ok');
        return;
      }
      const saved = await service[key](id);
      await applyServerObject(saved);
      const labels = { cancel: '申请已取消', revise: '已退回草稿，可继续修改' };
      setStatus(labels[key] || '操作成功', 'ok');
      toast(labels[key] || '操作成功');
    });
  }

  async function decide(btn, kind) {
    const opinion = $('reviewOpinion').value.trim();
    if (!opinion) {
      toast('预审意见必填，请填写预审或退回依据');
      $('reviewOpinion').focus();
      return;
    }
    const conditions = ($('reviewConditions')?.value || '')
      .split(/[,，、\n]/).map(s => s.trim()).filter(Boolean);
    await withBusy(btn, async () => {
      // 四种预审决定：预审 / 附条件预审 / 退回补充 / 退回（参考预审台 4 按钮）
      const saved = kind === 'approveWithConditions'
        ? await service.approveWithConditions(currentId(), opinion, conditions)
        : await service[kind](currentId(), opinion);
      $('reviewOpinion').value = '';
      if ($('reviewConditions')) $('reviewConditions').value = '';
      await applyServerObject(saved);
      const labels = {
        approve: '预审成功', approveWithConditions: '附条件预审成功',
        returnForSupplement: '已退回补充', reject: '退回成功',
      };
      const toasts = {
        approve: '申请预审通过通过', approveWithConditions: '已附条件预审并生成申报编号',
        returnForSupplement: '已退回申请者补充材料', reject: '申请退回补正',
      };
      setStatus(labels[kind] || '预审完成', 'ok');
      toast(toasts[kind] || '预审完成');
    });
  }

  /* ---------------- Tab ---------------- */

  function switchTab(name) {
    activeTab = name;
    document.querySelectorAll('#flowTabs button').forEach(b =>
      b.classList.toggle('active', b.dataset.tab === name));
    document.querySelectorAll('#flowPanel .tab-panel').forEach(p =>
      { p.hidden = p.dataset.panel !== name; });
    if (name === 'area') {
      picker?.render();
      picker?.fit();
    }
    if (name === 'history' && isReviewer() && !logs.length) {
      refreshLogs().then(renderHistory).catch(() => {});
    }
    if (name === 'risk' && currentId()) {
      loadPrecheck(null).catch(() => {});
    }
  }

  /* ---------------- 事件 ---------------- */

  function bindEvents() {
    $('btnAppNew').addEventListener('click', () => {
      current = null;
      conflict = null;
      precheck = null;
      dirty = false;
      form = defaultApplicationForm({ center: config.mapCenter });
      fillForm();
      $('appHeading').textContent = '新建飞行申请';
      switchTab('basic');
      renderAll();
      setStatus('已创建本地草稿，填写后保存');
      $('appTitle').focus();
    });

    $('btnAppReload').addEventListener('click', async () => {
      try {
        await Promise.all([refreshList(), refreshQueue(), refreshReferences()]);
        renderAll();
        toast('列表与参考图层已刷新');
      } catch (err) { toast(`刷新失败：${err.message}`); }
    });

    $('appFilter').addEventListener('change', renderList);

    $('appList').addEventListener('click', async ev => {
      const item = ev.target.closest('.app-item');
      if (!item) return;
      try { await openById(Number(item.dataset.id)); }
      catch (err) { toast(`打开失败：${err.message}`); }
    });

    $('queueList').addEventListener('click', async ev => {
      const item = ev.target.closest('.queue-item');
      if (!item) return;
      try { await openById(Number(item.dataset.id)); }
      catch (err) { toast(`打开失败：${err.message}`); }
    });

    $('flowTabs').addEventListener('click', ev => {
      const btn = ev.target.closest('button[data-tab]');
      if (btn) switchTab(btn.dataset.tab);
    });

    // 任何输入都标记为「未保存」，预检 / 提交前会自动先保存草稿
    document.querySelectorAll('#flowPanel .tab-panel').forEach(panel => {
      panel.addEventListener('input', ev => {
        if (ev.target.id === 'appRing') return;   // 文本框由「应用文本坐标」显式提交
        dirty = true;
        if (ev.target.id === 'appTitle' && !current) {
          $('appHeading').textContent = ev.target.value.trim() || '新建飞行申请';
        }
        const note = $('appFormNote');
        note.replaceChildren();
        const check = validateApplicationForm(collectForm());
        (check.warnings || []).forEach(w => note.append(node('div', 'note-line', `提示：${w}`)));
      });
      panel.addEventListener('change', () => { dirty = true; });
    });

    $('droneRows').addEventListener('click', ev => {
      const del = ev.target.closest('.row-del');
      if (!del) return;
      const list = readDroneRows();
      list.splice(Number(del.dataset.index), 1);
      form.drones = list.length ? list : [{}];
      renderDroneRows();
      dirty = true;
    });
    $('btnAddDrone').addEventListener('click', () => {
      form.drones = [...readDroneRows(), { model_name: '', quantity: 1, operator_name: '' }];
      renderDroneRows();
      dirty = true;
    });

    $('btnApplyZone').addEventListener('click', () => {
      const id = Number($('appZoneSelect').value);
      const zone = zones.find(z => z.id === id);
      if (!zone) return toast('请先选择一个可申请空域');
      const ring = shrinkRing(safeRing(zone.boundary), 0.6);
      if (!validateRing(ring).ok) return toast('该空域边界无法用于生成飞行区域');
      form.ring = ring;
      picker?.setRing(ring);
      picker?.fit();
      $('appRing').value = JSON.stringify(ring);
      dirty = true;
      renderAll();
      toast(`已套用「${zone.name}」边界（向中心内缩 40%）`);
    });

    $('btnDrawArea').addEventListener('click', () => {
      if (!picker) return;
      if (picker.isDrawing()) {
        picker.finishDraw();
        toast('绘制结束');
      } else if (picker.startDraw()) {
        toast('在画板上逐点单击，双击 / 右键 / 再次点击按钮结束');
      }
    });

    $('btnClearArea').addEventListener('click', () => {
      picker?.clear();
      toast('已清空飞行区域');
    });

    $('btnFitArea').addEventListener('click', () => picker?.fit());

    $('btnParseRing').addEventListener('click', () => {
      try {
        const ring = parseRingInput($('appRing').value);
        const check = validateRing(ring);
        if (!check.ok) throw new Error(check.reason);
        form.ring = ring;
        picker?.setRing(ring);
        picker?.fit();
        $('appRing').value = JSON.stringify(ring);
        dirty = true;
        toast(`已应用 ${ring.length} 个顶点`);
      } catch (err) { toast(`坐标解析失败：${err.message}`, 4500); }
    });

    $('btnCopyRing').addEventListener('click', async () => {
      const text = JSON.stringify(picker?.getRing() || form.ring || []);
      $('appRing').value = text;
      try { await navigator.clipboard.writeText(text); toast('已复制 WGS84 顶点环'); }
      catch { toast('已填入文本框，可手动复制'); }
    });

    $('btnUpload').addEventListener('click', async () => {
      const file = $('attachmentFile').files?.[0];
      if (!file) return toast('请先选择文件');
      if (file.size > 10 * 1024 * 1024) return toast('文件超过 10MB 限制');
      await withBusy($('btnUpload'), async () => {
        await service.upload(currentId(), file, $('attachmentCategory').value);
        const fresh = await service.get(currentId());
        await applyServerObject(fresh, { reload: false });
        $('attachmentFile').value = '';
        toast('附件已上传');
      });
    });

    $('actionBtns').addEventListener('click', ev => {
      const btn = ev.target.closest('button[data-act]');
      if (!btn) return;
      const key = btn.dataset.act;
      if (key === 'save') withBusy(btn, () => saveDraft());
      else if (key === 'precheck') runPrecheck(btn);
      else if (key === 'submit') submitApplication(btn);
      else if (key === 'export') exportPackage(btn);
      else simpleAction(btn, key);
    });

    $('btnPrecheck').addEventListener('click', ev => runPrecheck(ev.currentTarget));
    $('btnRiskRefresh').addEventListener('click', ev => loadPrecheck(ev.currentTarget));
    $('btnApprove').addEventListener('click', ev => decide(ev.currentTarget, 'approve'));
    $('btnApproveConditional').addEventListener('click',
      ev => decide(ev.currentTarget, 'approveWithConditions'));
    $('btnReturn').addEventListener('click',
      ev => decide(ev.currentTarget, 'returnForSupplement'));
    $('btnReject').addEventListener('click', ev => decide(ev.currentTarget, 'reject'));
  }

  /* ---------------- 生命周期 ---------------- */

  async function enter(userInfo) {
    me = userInfo;
    if (!picker) {
      picker = createAreaPicker({
        container: $('flowMap'),
        center: config.mapCenter,
        span: config.mapSpan ? config.mapSpan * 0.8 : 0.16,
        onChange: ring => {
          form.ring = ring;
          $('appRing').value = JSON.stringify(ring);
          dirty = true;
          renderActions();
        },
        onError: msg => toast(msg, 4000),
        onHover: pt => { $('pickerCoord').textContent = `光标 ${pt[0].toFixed(5)}°E, ${pt[1].toFixed(5)}°N`; },
        onStats: s => {
          $('pickerStats').textContent = s.drawing
            ? '绘制中…双击结束'
            : `${s.vertices} 个顶点 · ${formatArea(s.ring)}`;
        },
      });
      await picker.init();
    }
    renderRole();
    try {
      await Promise.all([refreshList(), refreshQueue(), refreshReferences()]);
    } catch (err) {
      // 参考图层 / 队列失败不应阻断申请列表
      setStatus(`部分数据加载失败：${err.message}`, 'error');
      try { await refreshList(); } catch { /* 保留上次的空列表 */ }
    }
    // 操作日志只有预审端可读，失败时静默降级为空，不影响主流程
    try { if (isReviewer()) await refreshLogs(); }
    catch { logs = []; }
    if (!current) {
      if (apps.length) {
        await openById(apps[0].id, false);
      } else {
        form = defaultApplicationForm({ center: config.mapCenter });
        fillForm();
      }
    }
    renderAll();
    picker.fit();
  }

  function activate() {
    // 隐藏时容器尺寸为 0，切回后重新测量并重绘
    if (activeTab === 'area') { picker?.render(); picker?.fit(); }
  }

  function leave() {
    picker?.destroy();
    picker = null;
    me = null;
    current = null;
    form = null;
    apps = [];
    queue = [];
    zones = [];
    nofly = [];
    logs = [];
    conflict = null;
    precheck = null;
    dirty = false;
  }

  bindEvents();
  renderSteps();
  return { enter, activate, leave, get state() { return { current, apps, queue, conflict, activeTab }; } };
}
