# B 完成记录 · 申报要素/证件复用/WARN 字段（DAS-CXL-002 §2.7）

- 任务：申报要素选填字段、轻量证件复用、WARN 提示数据，不新增 BLOCK
- 分支：feature/cxl-b-backend
- 口径：K-22~K-30 尤其 K-27/K-28、红线 11

## 实现要点

- FlightApplication 新增 7 个选填字段（takeoff_site / comm_contact / freq_band / surveillance / emergency_plan / special_support / ground_safety_confirmed），默认空/False、不阻断提交；生成 0007 迁移（含 CredentialInfo 建表）。已填字段进入申报包 PDF 申报信息区。
- 新增轻量 CredentialInfo 模型（label / credential_no / valid_until / remark，owner=user）+ CredentialInfoViewSet（GET/POST/PUT/PATCH/DELETE /api/credentials/）；queryset 按 owner 过滤，owner 由 perform_create 注入，用户不可指定归属；只回填文本、不校验有效期、过期不阻断。
- FlightApplicationSerializer 新增 deadline_hint / jurisdiction_hint 两个 SerializerMethodField：读既有 precheck_json / approval_route_json 快照计算，不改 route 计算、不重跑规则。
- compliance/rules.py 仅追加 selfcheck_warnings() 纯文案函数（逐字对齐 C 会签 §2.3 五条 WARN 文案），既有分支、75/55/30 阈值、maxFormationCount=1500 零 diff；__all__ 追加一项。

## 实测

```
docker compose exec -T backend python manage.py test applications.tests.DeclarationFieldsAndCredentialsTests -v 1
Ran 9 tests ... OK
git diff HEAD -- backend/compliance/rules.py  # 仅新增函数+__all__，既有分支零改动
```

覆盖：选填字段留空可提交 / 已填字段进序列化器与 PDF / 勾选地面安全不改预审 /
WARN 提示字段存在 / 五条 WARN 无一条 BLOCK / 人数1000·5000+架次1000·1500 边界 /
证件 CRUD owner 隔离（他人列表空、详情 404）/ 过期证件不阻断 / owner 不可伪造。

## 会签与对齐

- C：WARN 文案逐字对齐 C 完成记录 §2.3；rules.py 既有分支零 diff 已用 git diff 验证。
- D：deadline_hint / jurisdiction_hint 字段名与提示位；证件引用只回填文本。
- A：FR-035~FR-040 回填。

签署：B（待签署） / A（待签署）
