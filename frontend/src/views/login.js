/** 登录视图：JWT 登录，成功后把用户资料交给工作台。 */
import { $, setBusy } from '../ui.js';

export function mountLogin({ auth, onSuccess }) {
  const form = $('loginForm');
  const errorBox = $('loginError');
  const button = $('btnLogin');

  function showError(message) {
    errorBox.textContent = message || '';
    errorBox.hidden = !message;
  }

  // 演示账号一键填入（仅本地演示环境使用）
  document.querySelectorAll('.demo-chip').forEach(chip => {
    chip.addEventListener('click', () => {
      $('loginUsername').value = chip.dataset.user || '';
      $('loginPassword').value = chip.dataset.pass || '';
      document.querySelectorAll('.demo-chip').forEach(c => c.classList.remove('active'));
      chip.classList.add('active');
      showError('');
      $('loginPassword').focus();
    });
  });

  // 密码显隐
  const toggle = $('btnTogglePwd');
  const pwd = $('loginPassword');
  toggle?.addEventListener('click', () => {
    const show = pwd.type === 'password';
    pwd.type = show ? 'text' : 'password';
    toggle.textContent = show ? '隐藏' : '显示';
    toggle.setAttribute('aria-label', show ? '隐藏密码' : '显示密码');
  });

  form.addEventListener('submit', async ev => {
    ev.preventDefault();
    const username = $('loginUsername').value.trim();
    const password = $('loginPassword').value;
    if (!username || !password) {
      showError('请输入账号与密码');
      return;
    }
    showError('');
    setBusy(button, true, '登录中…');
    try {
      await auth.login(username, password);
      const me = await auth.me();
      $('loginPassword').value = '';
      if (pwd.type !== 'password') {
        pwd.type = 'password';
        if (toggle) toggle.textContent = '显示';
      }
      await onSuccess(me);
    } catch (err) {
      showError(err?.message || '登录失败，请检查账号密码与后端服务');
    } finally {
      setBusy(button, false);
    }
  });

  return {
    showError,
    focus() { $('loginUsername').focus(); },
  };
}
