# D 完成记录 · 内部预审员管理卡片（§2.2 / FR-029）

- 分支：`feature/d-cancel-reviewers`；日期：2026-12-10

| 判据 | 结果 | 证据 |
|---|---|---|
| 卡片落点 | ✅ | `index.html` `#cReviewerPanel` 挂在 `consolePanel`，表单字段 username/password/real_name |
| 视图模块 | ✅ | 新增 `src/views/reviewer-management.js` `mountReviewerManagement({ client })`，创建 / 停用 / 启用三动作 |
| 角色守卫 | ✅ | 仅 `is_admin/is_staff/role=admin` 显示；后端 IsAdmin 兜底；reviewer 登录卡片隐藏 |
| main.js 挂载 | ✅ | `PANEL_IDS` 显式映射未改；`activate/leave/enter` 均接入，视图切换无叠加 |
| 单测 / 浏览器 | ✅ | `npm test` 71/71；`verify:console` 23/23 含「reviewer 隐藏」+「admin 可见」 |
| 临时账号 | ✅ | API 联调创建 `d_temp_reviewer`，启停实测后已删除；库内无残留 |

- 截图：`output/界面预览/22_内部预审员管理卡片.png`
- 说明：按 FR-033 口径，界面文案统一为「内部预审员」，未残留审批机关语义。

签署：D（待签署） / A（待签署）
