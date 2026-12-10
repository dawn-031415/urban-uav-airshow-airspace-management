/**
 * 运行概览内的「内部预审员管理」卡片（D 任务书 §2.2 / FR-029）。
 *
 * 仅系统管理员可见：创建 / 停用 / 启用内部预审员账号。
 * 权限判定同时依赖 /api/auth/me/ 的展示守卫与后端 IsAdmin 兜底；
 * 前端不做删除 / 改密 / 注册审核复用。
 */
import { $, toast } from '../ui.js';

const el = (tag, cls = '', text = '') => {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== '' && text != null) node.textContent = String(text);
  return node;
};

export function mountReviewerManagement({ client }) {
  let me = null;

  function canManage() {
    return Boolean(me?.is_admin || me?.is_staff || me?.role === 'admin');
  }

  function render(rows) {
    const box = $('cReviewerList');
    if (!box) return;
    box.replaceChildren();
    if (!Array.isArray(rows) || !rows.length) {
      box.append(el('div', 'empty-state small', '当前没有内部预审员账号'));
      return;
    }
    for (const row of rows) {
      const item = el('div', 'reg-review-row');
      const meta = el('div', 'reg-review-meta');
      meta.append(
        el('b', '', `${row.real_name || row.username} · @${row.username}`),
        el('span', '', `状态：${row.is_active ? '启用' : '停用'}`),
      );
      const actions = el('div', 'reg-review-actions');
      const toggle = el('button', row.is_active ? 'ghost' : 'primary',
        row.is_active ? '停用' : '启用');
      toggle.type = 'button';
      toggle.dataset.action = row.is_active ? 'deactivate' : 'activate';
      toggle.dataset.id = String(row.id);
      actions.append(toggle);
      item.append(meta, actions);
      box.append(item);
    }
  }

  async function refresh() {
    const panel = $('cReviewerPanel');
    if (!panel) return;
    panel.hidden = !canManage();
    if (!canManage()) return;
    try {
      render(await client.get('/auth/reviewers/'));
    } catch (err) {
      render([]);
      toast(`内部预审员列表加载失败：${err.message || err}`);
    }
  }

  async function create() {
    const username = $('cReviewerUsername')?.value.trim() || '';
    const password = $('cReviewerPassword')?.value || '';
    const realName = $('cReviewerRealName')?.value.trim() || '';
    const error = $('cReviewerError');
    if (!username || !password || !realName) {
      if (error) { error.textContent = '请填写用户名、密码与姓名'; error.hidden = false; }
      return;
    }
    if (error) error.hidden = true;
    try {
      const result = await client.post('/auth/reviewers/', {
        username, password, real_name: realName,
      });
      toast(result?.username ? `已创建内部预审员 @${result.username}` : '内部预审员已创建');
      $('cReviewerUsername').value = '';
      $('cReviewerPassword').value = '';
      $('cReviewerRealName').value = '';
      await refresh();
    } catch (err) {
      if (error) { error.textContent = err.message || '创建失败'; error.hidden = false; }
    }
  }

  async function toggle(id, action) {
    try {
      const result = await client.post(`/auth/reviewers/${id}/${action}/`, {});
      toast(result?.detail || (action === 'activate' ? '已启用' : '已停用'));
      await refresh();
    } catch (err) {
      toast(`操作失败：${err.message || err}`);
    }
  }

  $('cBtnCreateReviewer')?.addEventListener('click', () => { create().catch(() => {}); });
  $('cReviewerList')?.addEventListener('click', ev => {
    const btn = ev.target.closest('button[data-action]');
    if (!btn || btn.disabled) return;
    toggle(btn.dataset.id, btn.dataset.action).catch(() => {});
  });
  $('cReviewerForm')?.addEventListener('submit', ev => {
    ev.preventDefault();
    create().catch(() => {});
  });

  return {
    enter(user) { me = user; return refresh(); },
    activate() { return refresh(); },
    refresh,
    leave() {
      me = null;
      const panel = $('cReviewerPanel');
      if (panel) panel.hidden = true;
    },
  };
}
