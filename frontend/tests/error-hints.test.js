/**
 * T-D07 错误处理提示回归断言。
 *
 * T-D07 要求四类提示均有用户可见文案、不出现空白面板：
 *   1. 网络错误；2. 401 刷新失败；3. 409 判定明细；4. 空数据。
 * 这里用源码级断言锁定两个门户与各视图的可见文案落点，
 * 与 boundary.test.js 的运行时断言（ApiError / conflictFromError）互补。
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const src = rel => readFileSync(new URL(rel, import.meta.url), 'utf8');

const http = src('../src/api/http.js');
const main = src('../src/main.js');
const applicantMain = src('../src/applicant-main.js');
const login = src('../src/views/login.js');
const flow = src('../src/views/flow.js');
const applicantPortal = src('../src/views/applicant-portal.js');
const workbench = src('../src/views/workbench.js');
const consoleView = src('../src/views/console.js');
const command = src('../src/views/command.js');

test('T-D07 网络错误：客户端给出排查动作，登录页保留兜底文案', () => {
  assert.ok(http.includes('无法连接后端（${baseUrl}）'));
  assert.ok(http.includes('请检查后端服务是否已启动，或代理配置是否正确'));
  assert.ok(login.includes('登录失败，请检查账号密码与后端服务'));
});

test('T-D07 401 刷新失败：两个门户均给出重新登录提示', () => {
  assert.ok(http.includes('登录已过期或凭据无效，请重新登录'));
  assert.ok(main.includes('登录状态已失效：${err.message}，请重新登录'));
  assert.ok(applicantMain.includes('登录状态已失效：${err.message}，请重新登录'));
});

test('T-D07 409 判定明细：提交受阻时渲染冲突卡并给出修改指引', () => {
  assert.ok(flow.includes('conflictFromError(err)'));
  assert.ok(flow.includes('提交被阻断：请查看右侧判定依据'));
  assert.ok(applicantPortal.includes("renderConflict(box, conflict, '提交被冲突判定阻断')"));
  assert.ok(applicantPortal.includes('请按冲突明细修改后重试'));
});

test('T-D07 空数据：五处视图均有可见文案，不出现空白面板', () => {
  assert.ok(workbench.includes('服务端暂无区域'));
  assert.ok(consoleView.includes('暂无趋势数据'));
  assert.ok(command.includes('暂无近期飞行'));
  assert.ok(flow.includes('暂无申请单'));
  assert.ok(applicantPortal.includes('暂无符合条件的申请'));
});
