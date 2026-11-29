/** JWT 登录 / 当前用户 / 登出。 */

export function createAuthService(client, storage) {
  return {
    async login(username, password) {
      const data = await client.post('/auth/token/',
        { username, password }, { auth: false });
      if (!data?.access) throw new Error('登录响应缺少 access token');
      storage.setPair(data.access, data.refresh);
      return data;
    },
    me() { return client.get('/auth/me/'); },
    register(payload) {
      return client.post('/auth/register/', payload, { auth: false });
    },
    registrationStatus(username) {
      return client.post('/auth/registration-status/', { username }, { auth: false });
    },
    registrationList() { return client.get('/auth/registrations/'); },
    reviewRegistration(id, action, reason = '') {
      return client.post(`/auth/registrations/${id}/review/`, { action, reason });
    },
    logout() { storage.clear(); },
    isLoggedIn() { return Boolean(storage.getAccess()); },
  };
}
