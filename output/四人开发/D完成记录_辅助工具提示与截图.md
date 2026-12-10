# D 完成记录 · 证件复用、时限/路径/地面安全与截图（§2.9 / FR-037~040）

- 分支：`feature/d-cancel-reviewers`；日期：2026-12-10

| 判据 | 结果 | 证据 |
|---|---|---|
| 常用证件 | ✅ | 新增 `src/api/credentials.js`；申请者表单 `#apCredentialSelect` 引用证号到当前执照行，支持新增 / 删除；过期仅提示，不阻断提交 |
| 时限提醒 | ✅ | 详情 `hintsHTML` 展示 `deadline_hint`，只 WARN，无审批计时语义 |
| 路径提示 | ✅ | 展示 `jurisdiction_hint`，文案含「以官方渠道为准」；不改 route 计算 |
| 地面安全 | ✅ | `#apGroundSafety` 勾选写入 `ground_safety_confirmed`，`ground_safety_hint` 未确认 WARN / 已确认 INFO；勾选不改预审结论 |
| WARN 边界 | ✅ | 前端只归一化展示 `level/message`，不复制 75/55/30 阈值、不新增 BLOCK；C 会签文案表逐字一致 |
| 双入口 / 守卫 | ✅ | `verify:portals` 10/10、`verify:console` 23/23、`verify:flow` 20/20；角色路由未回归 |
| 临时数据 | ✅ | 联调证件与附件已删除；库内 0 凭证 / 0 附件 / 0 临时账号 |

- 截图：`output/界面预览/33/34/35` 三张 + F7 产出的 `22_内部预审员管理卡片.png`
- 备注：C 会签记录中「D 待确认」的 WARN 边界，以上述实现确认。
- 状态更新（A 于 2026-12-10 合入时校正）：本记录原写「C 对双门户声明文案的补签仍待 C 回填」——D 分支基于 13bd74c 不知后续进展；实际上 C 已于 2026-12-09 本人补签接受 D 文案，`feature/c-disclaimer-signoff` 已合入 main（A 复核 `A复核_C补签闭合.md`）。该待办已闭合。

签署：D（待签署） / A（待签署）
