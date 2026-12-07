/**
 * 区域登记工作台：把原型迁入 Vite 后真正对接后端的闭环视图。
 *
 * 闭环：登录 -> 拉取 /api/zones/ 与 /api/no-fly-zones/ -> 渲染图层
 *       -> 绘制 / 编辑 -> 提交（POST / PUT）-> 重新拉取并渲染 -> 删除（DELETE）。
 */
import { $, toast, setStatus, setBusy, downloadJson } from '../ui.js';
import { validateArea } from '../api/areas.js';
import {
  formatAreaKm2, round, buildExportedPayload, parseExportedAreas,
} from '../geo/geometry.js';
import { initAdapter } from '../map/adapter.js';

const FORM_IDS = [
  'fKind', 'fName', 'fCode', 'fZoneType', 'fMinAlt', 'fMaxAlt',
  'fCategory', 'fBuffer', 'fLegalBasis', 'fEffFrom', 'fEffTo', 'fDesc', 'fActive',
];

function defaultAttrs(kind, seq) {
  const common = { name: `未命名区域 ${seq}`, is_active: true, description: '' };
  if (kind === 'nofly') {
    return {
      ...common,
      category: 'other', buffer_m: 0, legal_basis: '',
      effective_from: '', effective_to: '',
    };
  }
  return {
    ...common,
    code: '', zone_type: 'free', min_altitude_m: 0, max_altitude_m: 120,
  };
}

export function mountWorkbench({ auth, areaService, config, mapMode, onLogout }) {
  let areas = [];
  let activeKey = null;
  let seq = 0;
  let user = null;
  let adapter = null;
  let mode = mapMode;

  const active = () => areas.find(a => a.key === activeKey) || null;
  const canWrite = () => Boolean(user && (user.is_reviewer || user.is_admin));

  /* ---------------- 表单 ---------------- */

  function syncKindVisibility() {
    const kind = $('fKind').value;
    document.querySelectorAll('[data-only]').forEach(el => {
      el.hidden = el.getAttribute('data-only') !== kind;
    });
    $('fDescLabel').textContent = kind === 'nofly'
      ? '备注 remark（说明）' : '说明 description';
  }

  function formToArea(area) {
    if (!area) return;
    const kind = $('fKind').value;
    area.kind = kind;
    const a = area.attrs;
    a.name = $('fName').value.trim();
    a.is_active = $('fActive').checked;
    a.description = $('fDesc').value.trim();
    if (kind === 'zone') {
      a.code = $('fCode').value.trim();
      a.zone_type = $('fZoneType').value;
      a.min_altitude_m = Number($('fMinAlt').value || 0);
      a.max_altitude_m = Number($('fMaxAlt').value || 0);
    } else {
      a.category = $('fCategory').value;
      a.buffer_m = Number($('fBuffer').value || 0);
      a.legal_basis = $('fLegalBasis').value.trim();
      a.effective_from = $('fEffFrom').value;
      a.effective_to = $('fEffTo').value;
    }
    renderLists();
    renderCoords();
    renderMap();
  }

  function areaToForm(area) {
    if (!area) return;
    const a = area.attrs;
    $('fKind').value = area.kind;
    syncKindVisibility();
    $('fName').value = a.name || '';
    $('fActive').checked = a.is_active !== false;
    $('fDesc').value = a.description || '';
    $('fCode').value = a.code || '';
    $('fZoneType').value = a.zone_type || 'free';
    $('fMinAlt').value = a.min_altitude_m ?? 0;
    $('fMaxAlt').value = a.max_altitude_m ?? 120;
    $('fCategory').value = a.category || 'other';
    $('fBuffer').value = a.buffer_m ?? 0;
    $('fLegalBasis').value = a.legal_basis || '';
    $('fEffFrom').value = a.effective_from || '';
    $('fEffTo').value = a.effective_to || '';
  }

  /* ---------------- 渲染 ---------------- */

  function makeItem(area) {
    const item = document.createElement('div');
    item.className = 'zone-item'
      + (area.key === activeKey ? ' active' : '')
      + (area.serverId ? ' saved' : '');

    const title = document.createElement('div');
    title.className = 't';
    const tag = document.createElement('span');
    tag.className = `tag ${area.kind}`;
    tag.textContent = area.kind === 'zone' ? '空域' : '禁飞';
    const state = document.createElement('span');
    state.className = `tag state${area.serverId ? ' saved' : ''}`;
    state.textContent = area.serverId ? `#${area.serverId}` : '草稿';
    const name = document.createElement('span');
    name.className = 'zone-name';
    name.textContent = area.attrs.name || '(未命名)';
    title.append(tag, state, name);

    const meta = document.createElement('div');
    meta.className = 'm';
    const line1 = document.createElement('div');
    line1.textContent = `${area.ring.length} 个顶点 · 约 ${formatAreaKm2(area.ring)} km²`;
    const line2 = document.createElement('div');
    line2.textContent = `${area.attrs.is_active ? '启用' : '停用'} · `
      + (area.serverId ? '已落库至服务端' : '未提交，待同步');
    meta.append(line1, line2);

    item.append(title, meta);
    item.addEventListener('click', () => selectArea(area.key));
    return item;
  }

  function renderLists() {
    const drafts = areas.filter(a => !a.serverId);
    const saved = areas.filter(a => a.serverId);
    const fill = (id, list, emptyText) => {
      const box = $(id);
      box.replaceChildren();
      if (!list.length) {
        const hint = document.createElement('div');
        hint.className = 'empty-state';
        hint.textContent = emptyText;
        box.appendChild(hint);
        return;
      }
      list.forEach(a => box.appendChild(makeItem(a)));
    };
    fill('draftList', drafts, '暂无草稿，先在右侧绘制新区域。');
    fill('serverList', saved, '服务端暂无区域。');
    $('draftCount').textContent = `(${drafts.length})`;
    $('serverCount').textContent = `(${saved.length})`;
  }

  function renderCoords() {
    const el = $('coordPreview');
    const a = active();
    if (!a) { el.textContent = '尚未选中区域'; return; }
    const head = a.ring.slice(0, 3)
      .map(p => `[${round(p[0])}, ${round(p[1])}]`)
      .join(', ');
    el.textContent = `WGS84 前 3 点：${head}${a.ring.length > 3 ? ' …' : ''}\n`
      + `坐标：${a.ring.length} 点，约 ${formatAreaKm2(a.ring)} km²；`
      + (a.serverId ? `服务端 #${a.serverId}` : '本地草稿，未落库');
  }

  function renderMap() {
    if (adapter) adapter.render(areas, activeKey);
  }

  function updateButtons() {
    const a = active();
    $('btnEdit').disabled = !a || Boolean(adapter?.isEditing());
    $('btnDelete').disabled = !a;
    $('btnFinishEdit').disabled = !adapter?.isEditing();
    $('btnDraw').textContent = adapter?.isDrawing()
      ? '结束绘制（≥3 点）' : '绘制新区域';
    $('btnSubmitOne').textContent = a?.serverId
      ? '保存修改到后端' : '提交选中到后端';
    $('btnSubmitOne').disabled = !a || !canWrite();
    $('btnSubmitAll').disabled = !canWrite() || !areas.some(x => !x.serverId);
  }

  function updateStats() {
    const total = $('statTotal');
    if (!total) return;                       // 兼容精简 DOM / 测试宿主
    total.textContent = String(areas.length);
    $('statDrafts').textContent = String(areas.filter(a => !a.serverId).length);
    const a = active();
    $('statSelected').textContent = a ? (a.kind === 'zone' ? '空域' : '禁飞') : '—';
  }

  function renderUserBadge(info) {
    const badge = $('userBadge');
    if (!badge) return;
    const name = info.real_name || info.username || '用户';
    const role = info.role_display || info.role || '未分组';
    const writable = canWrite();
    const avatar = document.createElement('span');
    avatar.className = 'user-avatar';
    avatar.dataset.initial = name.slice(0, 1).toUpperCase();
    avatar.setAttribute('aria-hidden', 'true');
    const label = document.createElement('span');
    label.textContent = `${name} · ${role}${writable ? '' : '（只读）'}`;
    const chip = document.createElement('span');
    chip.className = `user-role${writable ? '' : ' ro'}`;
    chip.textContent = writable ? '可写' : '只读';
    badge.replaceChildren(avatar, label, chip);
  }

  function refreshUI() {
    renderLists();
    renderCoords();
    renderMap();
    updateButtons();
    updateStats();
  }

  /* ---------------- 服务端同步 ---------------- */

  async function reload({ quiet = false } = {}) {
    setStatus('正在同步服务端图层…');
    const serverAreas = await areaService.listAll();
    const drafts = areas.filter(a => !a.serverId);
    areas = [...serverAreas, ...drafts];
    if (activeKey && !areas.some(a => a.key === activeKey)) activeKey = null;
    refreshUI();
    setStatus(`已同步：服务端 ${serverAreas.length} 个区域，本地草稿 ${drafts.length} 个`, 'ok');
    if (!quiet) toast(`服务端图层已刷新（${serverAreas.length} 个区域）`);
    return serverAreas;
  }

  async function submitArea(area) {
    formToArea(area);
    const check = validateArea(area);
    if (!check.ok) throw new Error(check.reason);
    if (area.serverId) {
      const saved = await areaService.update(area);
      return { id: saved?.id ?? area.serverId, verb: '更新' };
    }
    const created = await areaService.create(area);
    return { id: created?.id, verb: '新增' };
  }

  async function submitOne() {
    const a = active();
    if (!a) return toast('请先选中一个区域');
    if (!canWrite()) return toast('当前账号无写入权限，请用内部预审员 / 系统管理员账号登录');
    const btn = $('btnSubmitOne');
    setBusy(btn, true, '提交中…');
    setStatus('正在提交到后端…');
    try {
      const { id, verb } = await submitArea(a);
      const newKey = a.serverId ? a.key : `s-${a.kind}-${id}`;
      // 新建成功后草稿已被服务端记录取代，必须先移除本地草稿，
      // 否则 reload 会保留它，出现「服务端一份 + 草稿一份」的重复图层。
      if (!a.serverId) areas = areas.filter(x => x.key !== a.key);
      await reload({ quiet: true });
      activeKey = newKey;
      refreshUI();
      areaToForm(active());
      setStatus(`${verb}成功：${a.attrs.name}（服务端 id=${id}），图层已回读刷新`, 'ok');
      toast(`${verb}成功，服务端 id=${id}`);
    } catch (err) {
      setStatus(`提交失败：${err.message}`, 'error');
      toast(`提交失败：${err.message}`, 5500);
    } finally {
      setBusy(btn, false);
      updateButtons();
    }
  }

  async function submitAll() {
    if (!canWrite()) return toast('当前账号无写入权限');
    const drafts = areas.filter(a => !a.serverId);
    if (!drafts.length) return toast('没有待提交的草稿');
    const btn = $('btnSubmitAll');
    setBusy(btn, true, '批量提交中…');
    let ok = 0;
    const failures = [];
    for (const draft of drafts) {
      try {
        formToArea(draft);
        const check = validateArea(draft);
        if (!check.ok) throw new Error(check.reason);
        await areaService.create(draft);
        ok += 1;
      } catch (err) {
        failures.push(`${draft.attrs.name || draft.key}：${err.message}`);
      }
    }
    areas = areas.filter(a => a.serverId);
    activeKey = null;
    try { await reload({ quiet: true }); }
    catch (err) { failures.push(`图层回读失败：${err.message}`); }
    setBusy(btn, false);
    refreshUI();
    if (failures.length) {
      setStatus(`批量提交：成功 ${ok} 个，失败 ${failures.length} 个`, 'error');
      toast(`成功 ${ok} 个；失败：${failures[0]}`, 6000);
    } else {
      setStatus(`批量提交成功：${ok} 个区域已落库并回读`, 'ok');
      toast(`已提交 ${ok} 个区域`);
    }
  }

  async function deleteActive() {
    const a = active();
    if (!a) return;
    if (a.serverId) {
      if (!canWrite()) return toast('当前账号无写入权限');
      if (!confirm(`确认删除服务端区域「${a.attrs.name}」(#${a.serverId})？`)) return;
      setStatus('正在删除服务端区域…');
      try {
        await areaService.remove(a);
        toast('服务端区域已删除');
      } catch (err) {
        setStatus(`删除失败：${err.message}`, 'error');
        return toast(`删除失败：${err.message}`, 5500);
      }
    } else if (!confirm(`确认丢弃本地草稿「${a.attrs.name}」？`)) {
      return;
    }
    areas = areas.filter(x => x.key !== a.key);
    activeKey = null;
    refreshUI();
    setStatus('已删除，图层已刷新', 'ok');
  }

  /* ---------------- 地图回调 ---------------- */

  function onDraw(ring) {
    const kind = $('fKind').value;
    const n = ++seq;
    const area = {
      key: `d-${n}`, kind, ring,
      attrs: defaultAttrs(kind, n), serverId: null,
    };
    areas.push(area);
    activeKey = area.key;
    refreshUI();
    areaToForm(area);
    toast(`已绘制 ${ring.length} 个顶点（WGS84），请填写登记信息后提交`);
    setStatus('新区域已存为本地草稿，尚未落库');
  }

  function onSelect(key) {
    activeKey = key;
    refreshUI();
    areaToForm(active());
  }

  function onPathChange(key, ring) {
    const area = areas.find(a => a.key === key);
    if (!area) return;
    area.ring = ring;
    refreshUI();
    toast(area.serverId
      ? '边界已修改，请点「保存修改到后端」'
      : '边界已更新');
  }

  function onMapError(message) {
    setStatus(message, 'error');
    toast(message, 5000);
  }

  /* ---------------- 事件绑定（只绑一次） ---------------- */

  function bindEvents() {
    FORM_IDS.forEach(id => {
      const node = $(id);
      node.addEventListener('input', () => formToArea(active()));
      node.addEventListener('change', () => formToArea(active()));
    });
    $('fKind').addEventListener('change', () => {
      const a = active();
      syncKindVisibility();
      if (a) {
        const name = $('fName').value;
        a.kind = $('fKind').value;
        a.attrs = { ...defaultAttrs(a.kind, seq), ...a.attrs, name };
      }
      formToArea(a);
    });

    $('btnDraw').addEventListener('click', () => {
      if (!adapter) return;
      if (adapter.isDrawing()) {
        adapter.finishDraw();
        toast('绘制结束');
      } else {
        adapter.startDraw();
        toast(mode === 'amap'
          ? '请在地图上逐点单击绘制，双击结束'
          : '请在网格上逐点单击，双击 / 右键 / 再次点击按钮结束');
      }
      updateButtons();
    });
    $('btnEdit').addEventListener('click', () => {
      const a = active();
      if (!a || !adapter) return;
      if (!adapter.startEdit(a.key)) return toast('无法编辑该区域');
      updateButtons();
      toast('拖动顶点调整边界，完成后点「结束编辑」');
    });
    $('btnFinishEdit').addEventListener('click', () => {
      adapter?.finishEdit();
      updateButtons();
    });
    $('btnDelete').addEventListener('click', deleteActive);

    $('btnSubmitOne').addEventListener('click', submitOne);
    $('btnSubmitAll').addEventListener('click', submitAll);
    $('btnReload').addEventListener('click', async () => {
      try { await reload(); }
      catch (err) { setStatus(`同步失败：${err.message}`, 'error'); toast(err.message); }
    });

    $('btnExport').addEventListener('click', () => {
      if (!areas.length) return toast('没有可导出的区域');
      downloadJson(`airspace-areas-wgs84-${new Date().toISOString().slice(0, 10)}.json`,
        buildExportedPayload(areas));
      toast(`已导出 ${areas.length} 个区域（WGS84）`);
    });
    $('btnImport').addEventListener('click', () => $('fileImport').click());
    $('fileImport').addEventListener('change', ev => {
      const file = ev.target.files?.[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {
        try {
          const parsed = parseExportedAreas(JSON.parse(reader.result));
          parsed.forEach(item => {
            const n = ++seq;
            areas.push({
              key: `d-${n}`, kind: item.kind, ring: item.ring,
              attrs: { ...defaultAttrs(item.kind, n), ...item.attrs },
              serverId: null,
            });
          });
          refreshUI();
          adapter?.fitView();
          toast(`已导入 ${parsed.length} 个区域（WGS84），可作为草稿提交`);
        } catch (err) {
          toast(`导入失败：${err.message}`, 5000);
        }
      };
      reader.readAsText(file);
      ev.target.value = '';
    });

    $('btnLogout').addEventListener('click', () => {
      auth.logout();
      onLogout();
    });
  }

  /* ---------------- 进入 / 退出 ---------------- */

  function applyMode(result) {
    const badge = $('mapModeBadge');
    badge.textContent = result.mode === 'amap'
      ? '高德地图 JS API 2.0' : '无底图坐标画板（降级）';
    badge.className = `badge${result.mode === 'grid' ? ' grid' : ''}`;
    // 降级原因可能被随后的只读提示覆盖，挂在徽标 title 上便于排查
    badge.title = result.fallbackReason || '';
    $('mapHint').textContent = result.mode === 'amap'
      ? '地图上逐点单击、双击结束；拖动顶点编辑。取点为 GCJ-02，提交时自动转 WGS84。'
      : '高德地图未配置或加载失败，已启用无底图坐标画板：左键逐点绘制、双击或右键结束、拖动顶点编辑；坐标直接按 WGS84 录入。';
    $('mapPlaceholder').hidden = true;
    if (result.fallbackReason) setStatus(result.fallbackReason, 'error');
  }

  async function enter(userInfo) {
    user = userInfo;
    $('loginView').hidden = true;
    $('workbenchView').hidden = false;
    renderUserBadge(userInfo);
    syncKindVisibility();

    if (!adapter) {
      const result = await initAdapter({
        mode: mapMode,
        container: $('map'),
        center: config.mapCenter,
        span: config.mapSpan,
        credentials: { key: config.amapKey, securityCode: config.amapSecurityCode },
        callbacks: { onDraw, onSelect, onPathChange, onError: onMapError },
      });
      adapter = result.adapter;
      mode = result.mode;
      applyMode(result);
    }

    await reload({ quiet: true });
    adapter.fitView();
    refreshUI();
    if (!canWrite()) {
      setStatus('当前账号为只读角色：可查看图层，写入需内部预审员 / 系统管理员账号', 'error');
    }
  }

  function leave() {
    $('workbenchView').hidden = true;
    $('loginView').hidden = false;
    areas = [];
    activeKey = null;
    user = null;
    if (adapter) { adapter.destroy(); adapter = null; }
  }

  bindEvents();
  syncKindVisibility();
  return { enter, leave };
}
