/** 通用 DOM / 提示工具。 */

export const $ = id => document.getElementById(id);

let toastTimer = null;
export function toast(message, ms = 3000) {
  const node = $('toast');
  if (!node) return;
  node.textContent = message;
  node.style.display = 'block';
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { node.style.display = 'none'; }, ms);
}

export function setStatus(message, kind = '') {
  const bar = $('statusBar');
  if (!bar) return;
  bar.textContent = message;
  bar.className = `status-bar ${kind}`.trim();
}

export function setBusy(button, busy, busyLabel = '处理中…') {
  if (!button) return;
  if (busy) {
    button.dataset.label = button.textContent;
    button.textContent = busyLabel;
    button.disabled = true;
  } else {
    if (button.dataset.label) button.textContent = button.dataset.label;
    button.disabled = false;
    delete button.dataset.label;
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
