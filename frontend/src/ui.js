/** 通用 DOM / 提示工具。 */

export const $ = id => document.getElementById(id);

let toastTimer = null;
export function toast(message, ms = 3000) {
  const node = $('toast');
  if (!node) return;
  // 保留图标节点（CSS ::before），只替换文本，避免整体重建导致闪烁
  let text = node.querySelector('.toast-text');
  if (!text) {
    text = document.createElement('span');
    text.className = 'toast-text';
    node.replaceChildren(text);
  }
  text.textContent = message;
  node.style.display = 'flex';
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { node.style.display = 'none'; }, ms);
}

export function setStatus(message, kind = '') {
  const bar = $('statusBar');
  if (!bar) return;
  // 状态点 / 右侧版本信息由 CSS 伪元素绘制，这里只承载文本，
  // 保证 textContent 始终是纯状态文本（UI 闭环验证依赖这一点）。
  let text = bar.querySelector('.status-text');
  if (!text) {
    text = document.createElement('span');
    text.className = 'status-text';
    bar.replaceChildren(text);
  }
  text.textContent = message;
  bar.className = `status-bar ${kind}`.trim();
}

export function setBusy(button, busy, busyLabel = '处理中…') {
  if (!button) return;
  if (busy) {
    button.dataset.label = button.textContent;
    // 记住进入 busy 前的禁用态：动作完成后状态可能已变化，
    // 至少不能把原本禁用的按钮重新放开。
    button.dataset.wasDisabled = button.disabled ? '1' : '0';
    button.textContent = busyLabel;
    button.disabled = true;
  } else {
    if (button.dataset.label) button.textContent = button.dataset.label;
    button.disabled = button.dataset.wasDisabled === '1';
    delete button.dataset.label;
    delete button.dataset.wasDisabled;
  }
}

export function downloadJson(filename, data) {
  const blob = new Blob([JSON.stringify(data, null, 2)],
    { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
