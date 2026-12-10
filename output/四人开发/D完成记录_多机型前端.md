# D 完成记录 · 多机型动态行（§2.5 / FR-031）

- 分支：`feature/d-cancel-reviewers`；日期：2026-12-10

| 判据 | 结果 | 证据 |
|---|---|---|
| 动态行 | ✅ | `#apDrones` 行容器 + `#apBtnAddDrone`，默认 1 行、上限 10 行、可删除（至少保留 1 行）；首行保留 `apDroneModel/apDroneQty/apOperator/apLicense` ID |
| 采集与缓存 | ✅ | `collectFormLoose`、`collectForm`、`formSnapshot`、`restoreFormCache`、`fillForm` 全部改为数组；切视图 / 刷新 / 草稿编辑多行完整恢复 |
| 合计校验 | ✅ | `#apDroneSum` 实时显示「各行合计 N / 总架数 M」；不一致高亮并拦提交，聚焦 `apDroneTotal`；空行过滤规则未改 |
| 内部工作台 | ✅ | `src/views/flow.js` `renderHeader` 展示全部机型明细；`collectForm` 保留申报要素与勾选字段 |
| 空草稿兼容 | ✅ | 无有效机型行时不强制合计，避免空白新表单被拦（由必填规则先拦） |
| 单测 | ✅ | `d-increments.test.js` 合计边界；`npm test` 71/71；`verify:flow` 20/20 |

- 截图：`output/界面预览/34_多机型动态行.png`

签署：D（待签署） / A（待签署）
