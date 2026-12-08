# B 侧交接说明 · DAS-CXL-002（12-04 申报辅助工具）

- 分支：`feature/cxl-b-backend`（基于 main @ 7d83fed，8 次功能提交）
- 状态：8 块任务全部完成，本地自测通过，交 A 评审；**本分支不自行合入 main**
- 预检：`git merge-tree --write-tree HEAD origin/main` 返回 tree hash，无冲突

## 一、交付清单（8 块）

| 任务 | 提交 | 核心产物 |
|---|---|---|
| 2.1 cancel-hard | `8e0752d` | POST /api/applications/{id}/cancel-hard/，五态硬删除+独立审计+两类通知（14 测试） |
| 2.2 审核员管理 | `4c76d3f` | GET/POST /api/auth/reviewers/ + activate/deactivate（9 测试） |
| 2.3 取消/审核员测试 | `14e283d` | 完成记录，B1 123/123 |
| 2.4 FR-030 兼容 | `f10a4cd` | 宽松载荷实测 200，后端零改动（3 测试） |
| 2.5 合计+附件类别 | `841ffdf` | drone_total 校验 + pilot_license/uav_license + 0006 迁移（6 测试） |
| 2.6 申报包导出 | `80353fc` | GET export-package/ → PDF + SHA-256 索引，reportlab（5 测试） |
| 2.7 要素/证件/WARN | `6417e97`+`d0a2fda` | 7 选填字段 + CredentialInfo + 0007 迁移 + WARN 文案（9 测试） |
| 2.8 增量测试 | `dd7fb8a` | 完成记录，全量门禁 |

## 二、新增端点（需 A 升契约 V1.5 主表）

1. `POST /api/applications/{id}/cancel-hard/` — 硬删除取消，body `cancel_reason`(必填≤200)
2. `GET/POST /api/auth/reviewers/` — 审核员列表/创建
3. `POST /api/auth/reviewers/{id}/activate|deactivate/` — 停用/启用
4. `GET /api/applications/{id}/export-package/` — 申报包 PDF
5. `GET/POST/PUT/PATCH/DELETE /api/credentials/` — 常用证件（owner 隔离）

新增字段：`pilot_license`/`uav_license` 附件类别；Application 7 个申报要素选填字段 + `deadline_hint`/`jurisdiction_hint` 计算字段。

## 三、门禁实测（A 复核基线）

```
B1 test accounts compliance applications : 146/146 OK（基线 100 + 新增 46）
B2 verify_demo                            : 14/14
B3 verify_api                             : 20/20
B4 verify_reference                       : 43/43
残留检查                                   : apps/attachments/credentials/测试账号 全 0
```

## 四、红线遵守

- rules.py 既有判定分支、75/55/30 阈值、maxFormationCount=1500 **零 diff**（git diff 已验证），仅追加 selfcheck_warnings() 纯文案函数。
- ATTACHMENT_TO_MATERIAL 零改动；新附件类别不映射 M 编码。
- 所有自检项只 WARN 不 BLOCK；无 ZIP、无许可表述、无模拟许可文件。
- 取消走 transaction+advisory lock+独立 OperationLog；既有 /cancel/ 软标记接口未动。
- 审核员创建不复用 RegisterSerializer，密码 write_only 不出参。
- 测试全部自建数据、tearDown 清理，不依赖 F9 残留、不污染 verify_demo/verify_api。

## 五、需 A 处理

1. 契约升 V1.5：登记上述 5 组端点、错误码（cancel-hard 400/401/403/404/409）、字段与枚举定名、FR-033~040 覆盖。
2. 门禁数字统一更新（本侧新增 46 项后端断言，最终以 A 全量回归为准）。
3. 评审通过后由 A 合入 main 并推送 origin/main（B 不自行合入）。
4. C 侧会签 §2.3「B 已确认」栏可按本说明+各完成记录勾选；WARN 文案已逐字对齐。

## 六、D 侧联调要点

- `export-package/` 返回 `application/pdf`，文件名=申报编号；下载按钮用既有 GET。
- 附件目录表字段：original_name / category_display / sha256（来自附件详情，下载走既有端点）。
- `deadline_hint`/`jurisdiction_hint` 在申请详情 GET 中返回，含 level/message。
- 两个新附件类别下拉值：`pilot_license` / `uav_license`。
- 取消按钮字段名 `cancel_reason`（必填≤200）；审核员卡片字段 username/password/real_name。

签署：B（待签署） / A（待签署）
