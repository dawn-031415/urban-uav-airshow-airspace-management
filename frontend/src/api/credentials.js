/**
 * 常用证件信息（FR-037）：轻量 CRUD，仅本人可见。
 *
 * 证件只做文本回填，不校验、不阻断提交；过期证件仍可引用。
 * 所有请求走统一 HttpClient，后端负责 owner 注入与隔离。
 */

export function createCredentialService(client) {
  const ROOT = '/credentials/';
  const path = id => `${ROOT}${id}/`;
  return {
    list: async () => {
      const data = await client.get(ROOT);
      return Array.isArray(data) ? data : (data?.results || []);
    },
    create: payload => client.post(ROOT, {
      label: String(payload.label || '').trim(),
      credential_no: String(payload.credentialNo || '').trim(),
      ...(payload.validUntil ? { valid_until: payload.validUntil } : {}),
      ...(payload.remark ? { remark: String(payload.remark).trim() } : {}),
    }),
    remove: id => client.del(path(id)),
    /** 仅回填文本，不参与任何判定。 */
    fillTarget(target, credential) {
      if (!target) return null;
      const value = String(credential?.credential_no || '');
      target.value = value;
      target.dispatchEvent(new Event('input', { bubbles: true }));
      return value;
    },
    isExpired(credential, now = new Date()) {
      if (!credential?.valid_until) return false;
      const date = new Date(`${credential.valid_until}T23:59:59`);
      return !Number.isNaN(date.getTime()) && date.getTime() < now.getTime();
    },
  };
}
