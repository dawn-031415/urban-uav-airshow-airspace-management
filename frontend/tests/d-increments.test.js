/**
 * D 侧 12-04 增量的纯函数与源码级断言（任务书 §2.1/2.2/2.5/2.6/2.8/2.9）。
 * 不依赖浏览器，也不复制后端规则判定。
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  ATTACHMENT_CATEGORIES, STATUS, availableActions, createApplicationService,
  defaultApplicationForm, normalizeHint, toApplicationPayload, validateApplicationForm,
} from '../src/api/applications.js';
import { createCredentialService } from '../src/api/credentials.js';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = p => fs.readFileSync(path.join(ROOT, p), 'utf8');

test('canCancelHard：非草稿五态可见，草稿 / 内部预审员不出现', () => {
  const applicant = { id: 1, is_reviewer: false };
  const reviewer = { id: 2, is_reviewer: true };
  for (const status of [STATUS.SUBMITTED, STATUS.APPROVED, STATUS.REJECTED,
    STATUS.RETURNED, STATUS.CANCELLED, STATUS.EXPIRED]) {
    const app = { id: 9, status, applicant_info: { id: 1 } };
    const expected = ![STATUS.CANCELLED, STATUS.EXPIRED].includes(status);
    assert.equal(availableActions(app, applicant).canCancelHard, expected, status);
  }
  assert.equal(availableActions({ id: 9, status: STATUS.DRAFT, applicant_info: { id: 1 } }, applicant).canCancelHard, false);
  assert.equal(availableActions({ id: 9, status: STATUS.SUBMITTED, applicant_info: { id: 1 } }, reviewer).canCancelHard, false);
  assert.equal(availableActions({ id: 9, status: STATUS.SUBMITTED, applicant_info: { id: 1 } }, { id: 3, is_admin: true }).canCancelHard, true);
});

test('附件类别与硬删除 / 导出 / 附件下载服务方法已接入', async () => {
  assert.ok(ATTACHMENT_CATEGORIES.some(c => c.value === 'pilot_license'));
  assert.ok(ATTACHMENT_CATEGORIES.some(c => c.value === 'uav_license'));
  const calls = [];
  const client = {
    post: async (p, b) => { calls.push(['POST', p, b]); return { ok: true }; },
    getBlob: async p => { calls.push(['BLOB', p]); return new Blob(['%PDF']); },
    get: async () => [],
    del: async () => null,
  };
  const svc = createApplicationService(client);
  await svc.cancelHard(7, '  活动取消  ');
  await svc.exportPackage(7);
  await svc.downloadAttachment(7, 11);
  assert.deepEqual(calls[0], ['POST', '/applications/7/cancel-hard/', { cancel_reason: '活动取消' }]);
  assert.deepEqual(calls[1], ['BLOB', '/applications/7/export-package/']);
  assert.deepEqual(calls[2], ['BLOB', '/applications/7/attachments/11/download/']);
});

test('http 客户端支持二进制响应，错误仍归一化', async () => {
  const { createHttpClient, makeMemoryStore } = await import('../src/api/http.js');
  const store = makeMemoryStore({ access: 'a' });
  const client = createHttpClient({
    baseUrl: '/api', storage: store,
    fetchImpl: async (url, opts) => {
      if (opts.method === 'GET' && !String(url).includes('/applications/2/')) {
        return { status: 200, ok: true, blob: async () => 'PDF-BYTES', text: async () => '' };
      }
      return { status: 403, ok: false, text: async () => JSON.stringify({ detail: '无权限' }) };
    },
  });
  assert.equal(await client.getBlob('/applications/1/export-package/'), 'PDF-BYTES');
  await assert.rejects(() => client.getBlob('/applications/2/export-package/'), /无权限/);
});

test('多机型合计校验与申报要素载荷不阻断提交', () => {
  const form = defaultApplicationForm();
  form.title = '演示表演';
  form.drones = [
    { model_name: 'M300', quantity: 3, operator_name: '甲', operator_license_no: 'A1' },
    { model_name: 'M30', quantity: 5, operator_name: '乙', operator_license_no: '' },
  ];
  form.droneTotal = 8;
  form.takeoffSite = '滨江起降点';
  form.groundSafetyConfirmed = true;
  assert.equal(validateApplicationForm(form).ok, true);
  const payload = toApplicationPayload(form);
  assert.equal(payload.drones.length, 2);
  assert.equal(payload.takeoff_site, '滨江起降点');
  assert.equal(payload.ground_safety_confirmed, true);

  const mismatch = validateApplicationForm({ ...form, droneTotal: 9 });
  assert.equal(mismatch.ok, false);
  assert.equal(mismatch.field, 'apDroneTotal');
  assert.match(mismatch.reason, /各行合计 8/);
});

test('WARN 提示归一化只透传服务端级别', () => {
  assert.equal(normalizeHint({ level: 'WARN', message: '建议补充', missing_fields: ['freq_band'] }).level, 'WARN');
  assert.equal(normalizeHint({ level: 'INFO', message: '已完整' }).missingFields.length, 0);
  assert.equal(normalizeHint(null).message, '');
});

test('常用证件只回填文本，过期不阻断', () => {
  const target = { value: '', dispatchEvent() {} };
  const svc = createCredentialService({ get: async () => [], post: async () => ({}), del: async () => null });
  assert.equal(svc.fillTarget(target, { credential_no: 'C-123' }), 'C-123');
  assert.equal(target.value, 'C-123');
  assert.equal(svc.isExpired({ valid_until: '2020-01-01' }, new Date('2026-01-01')), true);
  assert.equal(svc.isExpired({ valid_until: '' }), false);
});

test('前端落点齐全：取消弹窗 / 审核员卡片 / 动态行 / 附件区 / 二进制下载', () => {
  const html = read('applicant.html');
  for (const id of ['apCancelModal', 'apCancelReason', 'apBtnCancelConfirm',
    'apDrones', 'apBtnAddDrone', 'apAttachmentSection', 'apBtnUploadAttach',
    'apSelfCheckHints', 'apCredentialSelect', 'apGroundSafety']) {
    assert.match(html, new RegExp(`id="${id}"`), `applicant.html 缺少 #${id}`);
  }
  const internal = read('index.html');
  assert.match(internal, /id="cReviewerPanel"/);
  assert.match(internal, /id="cBtnCreateReviewer"/);
  const reviewer = read('src/views/reviewer-management.js');
  assert.match(reviewer, /\/auth\/reviewers\//);
  assert.match(reviewer, /'deactivate'/);
  assert.match(read('src/api/http.js'), /getBlob/);
  assert.match(read('frontend/src/main.js'.replace('frontend/', '')), /reviewerManagement\.activate\(\)/);
});
