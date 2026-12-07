# D 完成记录 · 双门户定位文案与角色语义（DAS-CXL-004 §2.7 / FR-033）

- 主责：D（前端）　日期：2026-12-07
- 分支：`feature/d-fr030-positioning`（基于 `origin/main @ ad3dd3c`）
- 口径：\_事实基线.md K-22~K-25 / K-33 对应 FR-033；用户已选「全量重命名」范围。

## 逐项回填

| 判据 | 结果 | 实测 |
|---|---|---|
| 双门户首屏可见「申报辅助工具，不产生行政许可」声明 | ✅ | `index.html` / `applicant.html` 首屏 `.tool-disclaimer` 节点；浏览器截图 `31_申报辅助工具声明_内部工作台.png`、`32_申报辅助工具声明_申请者门户.png` |
| 角色显示名：审核人员 → 内部预审员；管理员 → 系统管理员 | ✅ | 登录页 chip、权限提示、README 全部切换 |
| 状态与编号文案：approved → 预审通过、rejected → 退回补正、filing_no → 申报编号 | ✅ | `STATUS_META` / `FLOW_STEPS` / 双门户筛选与详情全部切换 |
| 文案全局一致，无「审核人员 / 批复 / 许可证 / 审批 / 受理编号 / 待审核 / 已驳回」残留 | ✅ | 前端源码 + 双 README grep 命中 0；`tests/positioning.test.js` 源码级断言 |
| reviewer/admin 权限与 7 态迁移未改 | ✅ | `roles.js` 权限判断原样保留，测试断言 `is_reviewer/is_admin/is_staff`、`role==='reviewer'||'admin'`；状态七态键未改 |
| 双入口与角色守卫未回归 | ✅ | `verify:portals` 10/10、`verify:console` 20/20、`verify:flow` 20/20、`verify:approval` 6/6、`verify:live-check` 6/6 |
| 前端单测 | ✅ | `npm test` 64/64（基线 61 + FR-033 新增 3） |
| 构建 | ✅ | `npm run build` 双入口成功 |
| 全量门禁（B1~B4 + F1~F10） | ✅ | B1 100/100、B2 14/14、B3 20/20、B4 43/43；F1 64/64、F3 32/32、F4 18/18、F5 20/20、F6 8/8、F7 20/20、F8 10/10、F9 6/6、F10 6/6、F2 build 成功；补充 F11 8/8 |

## 实施说明

- 采用全量重命名：除任务书点名四类词外，把「审批中心 → 预审中心」「待审核 → 待预审」「审核意见 / 审核记录 → 预审意见 / 预审记录」「提交受理 → 提交申报」等一并统一，彻底去掉审批机关语义。
- 门禁脚本断言同步更新（`verify-closure/ui/flow/approval/console/portals/live-check`、`capture-flow`、`capture-manual-shots`），**通过条数不变**；未改任何后端文件、`rules.py` 零 diff。
- 新增 `frontend/tests/positioning.test.js`（3 项源码断言）锁定声明节点、禁用词清单、角色显示名与权限判断不变。
- 截图落盘：`output/界面预览/31_申报辅助工具声明_内部工作台.png`、`32_申报辅助工具声明_申请者门户.png`。
- F9 留下演示申请 #62，按任务书清理后复测 B2 14/14、B3 20/20，最终库内 0 条申请；无临时账号残留。

## 待 C 会签 / 后续任务

- C 侧 WARN 边界与 PDF 声明会签仍待回填（本任务只覆盖双门户声明，不含 PDF 页脚）。
- §2.8/§2.9 依赖 B 的 `export-package`、附件类别、证件复用与 hint 字段，按用户决策等 B 接口实测后再写。

## 签署

- D（主责）：D（已完成，2026-12-07）
- C（声明会签）：C（待签署）
- A（评审）：A 队长（待签署）
