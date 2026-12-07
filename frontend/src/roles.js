/**
 * 双门户角色路由：内部工作台（index.html）与申请者服务门户（applicant.html）。
 *
 * 判定只依赖服务端 /api/auth/me/ 返回的字段，前端不自行推断业务权限：
 * - is_reviewer / is_admin：后端依据 role + Django staff/superuser 计算
 * - role / is_staff：兼容历史响应与本地测试夹具
 *
 * 这里是纯函数，不触碰 DOM，便于 node:test 与浏览器共用。
 */
export const PORTAL = Object.freeze({
  INTERNAL: 'internal',
  APPLICANT: 'applicant',
});

export const PORTAL_URL = Object.freeze({
  [PORTAL.INTERNAL]: './index.html',
  [PORTAL.APPLICANT]: './applicant.html',
});

/** 是否内部人员（内部预审员 / 系统管理员 / Django 平台系统管理员）。 */
export function isInternalUser(me) {
  if (!me || typeof me !== 'object') return false;
  return Boolean(
    me.is_reviewer || me.is_admin || me.is_staff
    || me.role === 'reviewer' || me.role === 'admin',
  );
}

/** 用户应进入的门户。 */
export function portalOf(me) {
  return isInternalUser(me) ? PORTAL.INTERNAL : PORTAL.APPLICANT;
}

/** 门户首页相对路径。 */
export function portalUrl(portal) {
  return PORTAL_URL[portal] || PORTAL_URL[PORTAL.APPLICANT];
}

/**
 * 检查当前用户是否属于期望门户。
 * @returns {string|null} 需要跳转的 URL；null 表示匹配、无需跳转。
 */
export function guardPortal(me, expected) {
  const actual = portalOf(me);
  return actual === expected ? null : portalUrl(actual);
}

/** 门户名称，用于顶栏展示。 */
export function portalLabel(portal) {
  return portal === PORTAL.INTERNAL ? '内部工作台' : '申请者服务门户';
}
