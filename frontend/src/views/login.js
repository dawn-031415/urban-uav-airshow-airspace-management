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
