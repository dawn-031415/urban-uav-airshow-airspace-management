# B 完成记录 · 12-04 增量测试与数据清理（DAS-CXL-002 §2.8）

- 任务：覆盖导出、选填字段、证件 CRUD、WARN 边界，测后零残留
- 分支：feature/cxl-b-backend

## 新增断言（12-04 增量）

- ExportPackageTests（5 项）：本人/admin 导出 200、他人 403、匿名 401、PDF 头与 Content-Disposition、声明文案逐字固定 + 附件 SHA-256 入 PDF、无许可表述。
- DeclarationFieldsAndCredentialsTests（9 项）：选填字段留空可提交、已填字段进序列化器与 PDF、勾选地面安全不改预审、WARN 提示字段、五条 WARN 无 BLOCK、人数 1000/5000 + 架次 1000/1500 边界、证件 CRUD owner 隔离、过期证件不阻断、owner 不可伪造。

## 数据清理

- 所有测试类继承 APITestCase / TestCase，事务回滚，测试账号与应用不留库。
- 附件物理文件用 tempfile.mkdtemp + override_settings(MEDIA_ROOT) 隔离，tearDown 清理。
- 实测残留：apps=0、attachments=0、credentials=0、测试账号=0；verify_demo/api/reference 均自建自清。

## 全量门禁实测（本轮 8 块完成后）

```
B1: python manage.py test accounts compliance applications      → 146/146 OK（基线 100 + 新增 46）
B2: python manage.py verify_demo                                → 14/14 通过
B3: python manage.py verify_api                                 → 20/20 通过
B4: python manage.py verify_reference                           → 43/43 通过
```

门禁数字由 A 统一更新（本任务书口径 358/358 起算，A 已重设 361/361；B 新增 46 项后端测试，最终数字以 A 全量回归为准）。

签署：B（待签署） / A（待签署）
