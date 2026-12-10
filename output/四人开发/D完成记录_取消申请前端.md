# D 完成记录 · 取消申请（硬删除）前端（§2.1 / FR-028）

- 分支：`feature/d-cancel-reviewers`（基于 `origin/main @ 13bd74c`）
- 执行日期：2026-12-10

| 判据 | 结果 | 证据 |
|---|---|---|
| 服务方法 | ✅ | `src/api/applications.js` `cancelHard(id, reason)` → `POST /api/applications/{id}/cancel-hard/`，body `cancel_reason` |
| 动作可见性 | ✅ | `availableActions().canCancelHard`：非 draft、本人或管理员可见；reviewer 不显示；原有 `canCancel` 未改 |
| 列表 / 详情按钮 | ✅ | 「撤销申请」与「取消申请（删除）」并列，页面内 modal 不使用 `window.prompt` |
| 原因必填 | ✅ | 空原因不发请求；≤200 字；警告语「删除后不可恢复，仅保留独立审计记录」 |
| 错误文案 | ✅ | 400/403 分别提示草稿与权限，无 undefined |
| 成功后闭环 | ✅ | toast「申请已取消，记录已删除…」、关闭详情、`loadMine()` 刷新 |
| 单测 | ✅ | `tests/d-increments.test.js` 动作矩阵与服务调用断言；`npm test` 71/71 |

- 截图：`output/界面预览/33_取消申请弹窗.png`
- API 实测：草稿调用返回 400「草稿请直接删除」（符合后端口径）；非草稿取消由 B 的 14 项测试覆盖。

签署：D（待签署） / A（待签署）
