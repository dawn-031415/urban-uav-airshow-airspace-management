/**
 * FR-030 申请者预审结果与表单保留的源码级断言。
 * 不写库、不依赖浏览器；真实浏览器行为由 verify-precheck-form.mjs 覆盖。
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const html = fs.readFileSync(path.join(ROOT, 'applicant.html'), 'utf8');
const js = fs.readFileSync(path.join(ROOT, 'src/views/applicant-portal.js'), 'utf8');
const css = fs.readFileSync(path.join(ROOT, 'src/applicant.css'), 'utf8');

test('预审结果框紧贴操作按钮，且提供显式清空按钮', () => {
  const preIdx = html.indexOf('id="apBtnPrecheckForm"');
  const clearIdx = html.indexOf('id="apBtnClearForm"');
  const resultIdx = html.indexOf('id="apFormResult" class="ap-result" hidden');
  const formEnd = html.indexOf('</form>', resultIdx);
  assert.ok(preIdx > 0 && clearIdx > preIdx && resultIdx > clearIdx && formEnd > resultIdx,
    '结果框应在操作按钮之后、表单结束之前');
});

test('切换视图不再清空表单（setView 内无 resetForm）', () => {
  const body = js.match(/function setView\(name\) \{([\s\S]*?)\n  \}/)[1];
  assert.doesNotMatch(body, /resetForm\(\)/);
  assert.match(body, /ensureMapReady\(\)/);
});

test('预审走宽松表单，提交与草稿仍走严格校验', () => {
  assert.match(js, /addEventListener\('click', \(\) => \{\s*try \{ runPrecheck\(collectFormLoose\(\)\)/);
  assert.match(js, /function collectFormLoose\(\)/);
  assert.match(js, /addEventListener\('click', \(\) => \{\s*try \{ saveDraft\(collectForm\(\)\)/);
  assert.match(js, /addEventListener\('click', \(\) => \{\s*try \{ submitForm\(collectForm\(\)\)/);
});

test('表单会话缓存：保存 / 恢复 / 清空路径齐全', () => {
  assert.match(js, /FORM_CACHE_KEY = 'das\.applicant\.form\.v1'/);
  for (const fn of ['formSnapshot', 'saveFormCache', 'scheduleFormCache', 'clearFormCache', 'restoreFormCache']) {
    assert.match(js, new RegExp(`function ${fn}\\(\\)`), `缺少 ${fn}`);
  }
  assert.match(js, /sessionStorage\.setItem\(FORM_CACHE_KEY/);
  assert.match(js, /sessionStorage\.getItem\(FORM_CACHE_KEY/);
  assert.match(js, /sessionStorage\.removeItem\(FORM_CACHE_KEY/);
  assert.ok(js.includes("if (!$('apRing').value && !restoreFormCache()) resetForm();"));
});

test('状态栏锁定 8 秒，地图状态不覆盖预审结果', () => {
  assert.match(js, /let statusLockUntil = 0;/);
  assert.match(js, /statusLockUntil = Date\.now\(\) \+ 8000;/);
  const fn = js.match(/function setMapStatus\(text, kind = ''\) \{([\s\S]*?)\n  \}/)[1];
  assert.match(fn, /Date\.now\(\) >= statusLockUntil/);
});

test('结果展开后自动滚动并高亮', () => {
  const fn = js.match(/function renderReport\(container, raw, heading\) \{([\s\S]*?)\n  \}/)[1];
  assert.match(fn, /scrollIntoView\(\{ behavior: 'smooth', block: 'nearest' \}\)/);
  assert.match(fn, /ap-result-flash/);
  assert.match(css, /@keyframes ap-result-flash/);
});
