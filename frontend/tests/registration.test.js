/** 申请者注册与管理端激活的 API / DOM 契约测试（不写真实数据库）。 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { JSDOM } from 'jsdom';
import { createAuthService } from '../src/api/auth.js';
import { createHttpClient, makeMemoryStore } from '../src/api/http.js';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

function mockAuth() {
  const calls = [];
  const storage = makeMemoryStore({ access: 'admin-token', refresh: 'refresh-token' });
  const fetchImpl = async (url, options) => {
    calls.push({ url, options });
    return {
      status: 200,
      ok: true,
      text: async () => JSON.stringify({ detail: 'ok', access: 'next' }),
    };
  };
  const client = createHttpClient({ baseUrl: '/api', storage, fetchImpl });
  return { auth: createAuthService(client, storage), calls };
}

test('注册与状态查询走公开端点，不携带 Bearer', async () => {
  const { auth, calls } = mockAuth();
  await auth.register({
    username: 'newuser', password: 'Password123', real_name: '张三', user_type: 'personal',
  });
  await auth.registrationStatus('newuser');

  assert.deepEqual(calls.map(c => c.url),
    ['/api/auth/register/', '/api/auth/registration-status/']);
  assert.equal(calls[0].options.method, 'POST');
  assert.equal(calls[0].options.headers.Authorization, undefined);
  assert.equal(calls[1].options.headers.Authorization, undefined);
  assert.match(calls[0].options.body, /"user_type":"personal"/);
});

test('管理端列表与预审动作走鉴权端点并传 action/reason', async () => {
  const { auth, calls } = mockAuth();
  await auth.registrationList();
  await auth.reviewRegistration(7, 'reject', '资料不完整');

  assert.deepEqual(calls.map(c => c.url),
    ['/api/auth/registrations/', '/api/auth/registrations/7/review/']);
  assert.equal(calls[0].options.headers.Authorization, 'Bearer admin-token');
  assert.equal(calls[1].options.method, 'POST');
  assert.equal(calls[1].options.headers.Authorization, 'Bearer admin-token');
  assert.deepEqual(JSON.parse(calls[1].options.body),
    { action: 'reject', reason: '资料不完整' });
});

test('申请者门户包含注册入口与最小字段表单', () => {
  const html = fs.readFileSync(path.join(ROOT, 'applicant.html'), 'utf-8');
  const doc = new JSDOM(html).window.document;
  for (const id of ['apBtnShowRegister', 'apRegisterForm', 'apRegUsername',
    'apRegPassword', 'apRegRealName', 'apRegUserType', 'apRegOrgRow',
    'apRegOrgName', 'apRegError', 'apBtnRegister']) {
    assert.ok(doc.getElementById(id), `缺少注册控件 #${id}`);
  }
  assert.equal(doc.getElementById('apRegisterForm').hidden, true);
  assert.equal(doc.getElementById('apRegOrgRow').hidden, true);
  assert.match(doc.querySelector('.ap-footnote').textContent, /仅面向申请者/);
});

test('内部工作台仅系统管理员可见注册预审卡片', () => {
  const html = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf-8');
  const doc = new JSDOM(html).window.document;
  const panel = doc.getElementById('cRegistrationPanel');
  assert.ok(panel, '缺少 #cRegistrationPanel');
  assert.equal(panel.hidden, true, '预审卡片默认隐藏，由 is_admin 决定可见性');
  assert.ok(doc.getElementById('cRegistrationList'));
  assert.match(panel.textContent, /仅系统管理员可激活或退回/);
});
