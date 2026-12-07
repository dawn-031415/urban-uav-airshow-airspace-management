/**
 * FR-033 申报辅助工具定位与角色语义的源码级断言。
 * 口径：_事实基线.md K-22~K-25 / D 任务书 §2.7。
 * 只校验展示文案与角色路由，不触碰权限模型与 7 态状态机。
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { isInternalUser, portalOf, PORTAL } from '../src/roles.js';
import { STATUS_META, FLOW_STEPS } from '../src/api/applications.js';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = p => fs.readFileSync(path.join(ROOT, p), 'utf8');

const NOTE = '本系统为主办方申报辅助工具，不产生行政许可；正式申请与大型活动安全许可须通过 UOM、公安等官方渠道办理';
const BANNED = /审核人员|审核员|批复|许可证|受理编号|审批|待审核|已驳回/;

test('双门户首屏均有申报辅助工具声明且不产生行政许可', () => {
  for (const file of ['index.html', 'applicant.html']) {
    const html = read(file);
    const note = html.match(/<div class="tool-disclaimer"[^>]*>([\s\S]*?)<\/div>/);
    assert.ok(note, `${file} 缺少 tool-disclaimer 声明节点`);
    assert.match(note[1], /申报辅助工具声明/);
    assert.ok(note[1].includes(NOTE), `${file} 声明文案与冻结口径不一致`);
    assert.match(html, /\.tool-disclaimer\s*\{[\s\S]*?position: relative/);
  }
});

test('前端可见文案无审批机关语义残留', () => {
  const files = [
    'index.html', 'applicant.html', 'README.md',
    'src/api/applications.js', 'src/api/http.js', 'src/api/compliance.js',
    'src/main.js', 'src/roles.js', 'src/applicant.css', 'src/flow.css', 'src/console.css',
    'src/views/flow.js', 'src/views/applicant-portal.js', 'src/views/console.js',
    'src/views/command.js', 'src/views/workbench.js', 'src/views/account-review.js',
  ];
  for (const file of files) {
    assert.doesNotMatch(read(file), BANNED, `${file} 仍含审批机关语义文案`);
  }
});

test('角色显示名与状态编号文案已切换，权限判断未改', () => {
  const html = read('index.html');
  assert.match(html, /内部预审员/);
  assert.match(html, /系统管理员/);
  assert.doesNotMatch(html, /<span class="chip-perm">可审批<\/span>/);
  assert.equal(STATUS_META.submitted.label, '待预审');
  assert.equal(STATUS_META.approved.label, '预审通过');
  assert.equal(STATUS_META.rejected.label, '退回补正');
  assert.equal(FLOW_STEPS.find(s => s.key === 'review').label, '内部预审');
  assert.equal(STATUS_META.draft.label, '草稿');
  assert.equal(STATUS_META.cancelled.label, '已取消');
  assert.equal(STATUS_META.expired.label, '已过期');
  const roles = read('src/roles.js');
  assert.match(roles, /me\.is_reviewer \|\| me\.is_admin \|\| me\.is_staff/);
  assert.match(roles, /me\.role === 'reviewer' \|\| me\.role === 'admin'/);
  assert.equal(isInternalUser({ is_reviewer: true }), true);
  assert.equal(isInternalUser({ is_admin: true }), true);
  assert.equal(isInternalUser({ role: 'reviewer' }), true);
  assert.equal(isInternalUser({ role: 'applicant' }), false);
  assert.equal(portalOf({ role: 'applicant' }), PORTAL.APPLICANT);
});
