# B 完成记录 · 申报包 PDF 导出（DAS-CXL-002 §2.6）

- 任务：GET /api/applications/{id}/export-package/ 产出 PDF + 附件 SHA-256 索引
- 基线：main @ 7d83fed
- 分支：feature/cxl-b-backend
- 口径：K-22~K-27、红线 10/11

## 实现要点

- requirements.txt 新增 reportlab>=4.2,<5（实测容器 4.5.1）。
- 新建 applications/services/export_service.py：build_package_pdf(app) 返回 PDF 字节；内置 CID 字体 STSong-Light 保证中文声明正常显示。
- PDF 章节：封面声明 / 申报信息 / 机型与操作员 / 辅助自检结果 / 材料清单 / 附件目录（文件名+类别+SHA-256）/ 生成时间。
- 声明文案逐字对齐 C 会签 §2.1：封面「主办方申报辅助工具 · 申报包（非行政许可文件）」、页脚「辅助工具，不产生行政许可；正式审批以官方渠道为准」、自检区「以下为辅助自检提示，仅供主办方参考，不构成审批结论」、材料区「材料清单为线下准备对照，上传附件不参与预审判定」、附件索引「仅用于材料完整性核对，不参与合规判定」。
- 自检结论、材料清单读 application.precheck_json 既有快照，零重算；不生成 ZIP、不出现「许可证/批准飞行」表述。
- @action(detail=True, methods=["get"], url_path="export-package")：get_object_or_404 + 本人/管理员校验（他人 403、匿名 401）；Content-Type=application/pdf；文件名用申报编号；写 OperationLog application.export_package。附件仍走既有下载端点。

## 实测

```
docker compose exec -T backend python manage.py test applications.tests.ExportPackageTests -v 1
Ran 5 tests ... OK
```

覆盖：本人导出 200/PDF 头/Content-Disposition / 管理员导出 / 他人 403+匿名 401 /
声明常量逐字固定、PDF 解压后含附件 SHA-256 / 无许可表述。

## 会签与对齐

- A：契约 V1.5 登记 §7 规划端点转正式（FR-034）。
- C：声明文案已逐字对齐 C 完成记录 §2.1。
- D：下载按钮「下载申报包（PDF）」与附件目录表位置；Content-Type=application/pdf。

签署：B（待签署） / A（待签署）
