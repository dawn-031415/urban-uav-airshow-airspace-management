/** 双门户角色路由单测（纯函数，不依赖 DOM）。 */
import test from 'node:test';
import assert from 'node:assert/strict';
import {
  PORTAL, isInternalUser, portalOf, portalUrl, guardPortal, portalLabel,
} from '../src/roles.js';

test('申请者进入申请者服务门户', () => {
  const me = { role: 'applicant', is_reviewer: false, is_admin: false };
  assert.equal(isInternalUser(me), false);
  assert.equal(portalOf(me), PORTAL.APPLICANT);
  assert.equal(guardPortal(me, PORTAL.APPLICANT), null);
  assert.equal(guardPortal(me, PORTAL.INTERNAL), './applicant.html');
  assert.equal(portalLabel(PORTAL.APPLICANT), '申请者服务门户');
});

test('内部预审员与系统管理员进入内部工作台', () => {
  for (const me of [
    { role: 'reviewer', is_reviewer: true, is_admin: false },
    { role: 'admin', is_reviewer: true, is_admin: true },
    { role: 'applicant', is_reviewer: true, is_admin: true, is_staff: true },
    { role: 'applicant', is_staff: true },
  ]) {
    assert.equal(isInternalUser(me), true);
    assert.equal(portalOf(me), PORTAL.INTERNAL);
    assert.equal(guardPortal(me, PORTAL.APPLICANT), './index.html');
    assert.equal(guardPortal(me, PORTAL.INTERNAL), null);
  }
});

test('历史 role 字段也能作为兜底判定', () => {
  assert.equal(portalOf({ role: 'reviewer' }), PORTAL.INTERNAL);
  assert.equal(portalOf({ role: 'admin' }), PORTAL.INTERNAL);
  assert.equal(portalOf({ role: 'applicant' }), PORTAL.APPLICANT);
});

test('空用户与未知门户走安全默认值', () => {
  assert.equal(isInternalUser(null), false);
  assert.equal(portalOf(undefined), PORTAL.APPLICANT);
  assert.equal(portalUrl('unknown'), './applicant.html');
  assert.equal(portalUrl(PORTAL.INTERNAL), './index.html');
});
