# D 完成记录 · 草稿态附件上传区（§2.6 / FR-032）

- 分支：`feature/d-cancel-reviewers`；日期：2026-12-10

| 判据 | 结果 | 证据 |
|---|---|---|
| 上传区 | ✅ | `applicant.html` `#apAttachmentSection`，类别下拉含 `pilot_license`/`uav_license`；未保存草稿隐藏 |
| 时机 | ✅ | 保存草稿后解锁并提示「可继续上传附件」；提交后隐藏；上传复用既有 `appSvc.upload(id, file, category)` |
| 附件列表 | ✅ | 详情与草稿区展示类别 / 文件名 / 大小 / SHA-256 摘要与 API 流式下载按钮；本期不实现删除，不虚构接口 |
| 边界 | ✅ | 提示「仅作留档，不参与预审、不映射 M01~M09」；上传后不重跑预审 |
| 错误文案 | ✅ | 400/413/类型不支持均有明确提示，无 undefined |
| 实测 | ✅ | API 上传 `pilot_license` 返回 201，SHA-256 写入；`npm test` 71/71、`verify:console` 23/23 |

- 截图：`output/界面预览/35_自检与证件复用.png`（含申报材料区上下文）

签署：D（待签署） / A（待签署）
