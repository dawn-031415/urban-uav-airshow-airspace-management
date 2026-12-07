/**
 * 运行概览内的「注册账号预审」卡片。
 *
 * 只调用服务端 /api/auth/registrations*，前端不自行决定权限：
 * 后端已限制仅系统管理员访问，这里只按 /api/auth/me/ 的 is_admin 控制可见性。
 */
import { $, toast } from '../ui.js';

const el = (tag, cls = '', text = '') => {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== '' && text != null) node.textContent = String(text);
  return node;
};

const dateText = value => {
  if (!value) return '—';
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? String(value) : d.toLocaleString('zh-CN');
};

export function mountAccountReview({ client }) {
  let me = null;

  function canReview() {
    return Boolean(me?.is_admin || me?.is_staff || me?.role === 'admin');
  }

  function render(rows) {
    const box = $('cRegistrationList');
    if (!box) return;
    box.replaceChildren();
    if (!Array.isArray(rows) || !rows.length) {
      box.append(el('div', 'empty-state small', '当前没有待预审的注册申请'));
      return;
    }
    for (const row of rows) {
      const item = el('div', 'reg-review-row');
      const meta = el('div', 'reg-review-meta');
      meta.append(
        el('b', '', `${row.real_name || row.username} · @${row.username}`),
        el('span', '', `${row.user_type_display || row.user_type || '申请者'}`
          + `${row.org_name ? ` · ${row.org_name}` : ''}`),
        el('small', '', `提交于 ${dateText(row.date_joined)} · `
          + `${row.registration_status_display || row.registration_status}`),
      );
      const actions = el('div', 'reg-review-actions');
      const approve = el('button', 'primary', '激活');
      approve.type = 'button';
      approve.dataset.action = 'approve';
      approve.dataset.id = String(row.id);
      const reject = el('button', 'ghost', '退回');
      reject.type = 'button';
      reject.dataset.action = 'reject';
      reject.dataset.id = String(row.id);
      actions.append(approve, reject);
      item.append(meta, actions);
      box.append(item);
    }
  }

  async function refresh() {
    const panel = $('cRegistrationPanel');
    if (!panel) return;
    panel.hidden = !canReview();
    if (!canReview()) return;
    try {
      render(await client.get('/auth/registrations/'));
    } catch (err) {
      render([]);
      toast(`注册预审列表加载失败：${err.message || err}`);
    }
  }

  async function review(id, action) {
    let reason = '';
    if (action === 'reject') {
      reason = window.prompt('请输入退回原因', '请补充注册资料后重新申请') || '';
      if (!reason.trim()) return;
    }
    try {
      const result = await client.post(`/auth/registrations/${id}/review/`,
        { action, reason: reason.trim() });
      toast(result?.detail || (action === 'approve' ? '已激活' : '退回补正'));
      await refresh();
    } catch (err) {
      toast(`操作失败：${err.message || err}`);
    }
  }

  $('cRegistrationList')?.addEventListener('click', ev => {
    const btn = ev.target.closest('button[data-action]');
    if (!btn || btn.disabled) return;
    review(btn.dataset.id, btn.dataset.action);
  });

  return {
    enter(user) { me = user; return refresh(); },
    activate() { return refresh(); },
    refresh,
    leave() {
      me = null;
      const panel = $('cRegistrationPanel');
      if (panel) panel.hidden = true;
    },
  };
}
