# D 完成记录 · 申报包下载、附件目录与自检区（§2.8 / FR-034~036）

- 分支：`feature/d-cancel-reviewers`；日期：2026-12-10

| 判据 | 结果 | 证据 |
|---|---|---|
| PDF 下载 | ✅ | `http.js` 新增 `getBlob`（二进制响应不再走 JSON 解析）；`applicationService.exportPackage(id)`；申请者详情与内部工作台 `flow.js` 均有「导出申报包（PDF）」按钮 |
| 文件名 / 错误 | ✅ | 以申报编号命名，无「许可」字样；400/403/404 由统一 `ApiError` 归一化 |
| 附件目录 | ✅ | `attachmentListHTML` 展示类别 / 文件名 / 大小 / SHA-256 摘要 / 下载按钮，复用 `downloadAttachment` |
| 申报要素自检 | ✅ | `#apSelfCheckSection` 六项选填字段 + `declaration_hint` 缺项 WARN 展示；缺项不阻断提交 |
| 材料清单对照 | ✅ | `materialChecklistHTML` 按已上传 / 建议补充展示两类基本文件；不显示「材料已核验」；FR-036 核销 |
| 不打包 ZIP | ✅ | 仅 PDF + 附件目录，无 ZIP 按钮 |
| 单测 / API | ✅ | `npm test` 71/71；API 实测 `GET /export-package/` 200 + `application/pdf` + `%PDF-` 头；附 `attachment_hint` WARN 文案逐字来自服务端 |

- 截图：`output/界面预览/35_自检与证件复用.png`

签署：D（待签署） / A（待签署）
