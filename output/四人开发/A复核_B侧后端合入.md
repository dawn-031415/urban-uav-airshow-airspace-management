# A 复核记录 · B 侧后端合入（DAS-CXL-002 · 2026-12-08）

- 复核人：A 组长；对象：队友 B 分支 `feature/cxl-b-backend`（基于 main @ 7d83fed，9 次提交 / 23 文件 / +1858 -6）
- 合入方式：`git merge --no-ff`，零冲突，提交 `432aa17`
- 依据：四份任务书 §2.1~2.8、`_事实基线.md` §6 K-01~K-30、`api-contract.md` V1.5、`fr-trace.md`、`B_CXL_B侧交接说明.md`
- 红线口径：判定真源唯一、`rules.py` 既有分支零改动、所有自检只 WARN 不 BLOCK、不产生行政许可

## 1. 八块逐项复核

| 任务块 | B 交付 | A 复核结论 | 证据 |
|---|---|---|---|
| 2.1 cancel-hard | POST `/api/applications/{id}/cancel-hard/`，五态可取消、draft 400、硬删除 + 独立 OperationLog + 两类通知 | ✅ 通过 | `views.py:cancel_hard` 用 `transaction.atomic()` + `_advisory_lock`，非本人明确 403（不用 `get_object()` 过滤成 404）；既有 `/cancel/` 软撤销未动；14 项测试 |
| 2.2 审核员管理 | GET/POST `/api/auth/reviewers/` + activate/deactivate | ✅ 通过 | `permission_classes=[IsAuthenticated, IsAdmin]`；ReviewerCreateSerializer 固定 role=reviewer / is_active / registration_status=approved，密码 write_only；停用只改 `is_active`；9 项测试 |
| 2.3 取消/审核员测试 | B1 123/123 | ✅ 通过（以 A 全量实测为准） | A 复跑 B1 146/146，含 B 新增 46 项 |
| 2.4 FR-030 宽松预审兼容 | 3 项测试，后端零改动 | ✅ 通过 | 宽松载荷实测 200，判定真源未变 |
| 2.5 合计 + 附件类别 | `drone_total` 一致性校验 + `pilot_license`/`uav_license` + 迁移 0006 | ✅ 通过 | 迁移 `0006_alter_attachment_category.py` 仅扩 choices；`ATTACHMENT_TO_MATERIAL` 零改动；6 项测试 |
| 2.6 PDF 导出 | GET `export-package/`，reportlab，5 项测试 | ✅ 通过 | 重建镜像装 reportlab 4.5.1；PDF 含声明 / 申请信息 / 附件 SHA-256 索引，页脚「辅助工具，不产生行政许可」；无 ZIP、无许可表述；他人 403、匿名 401 |
| 2.7 要素/证件/WARN | 7 选填字段 + CredentialInfo + 迁移 0007 + WARN 文案，9 项测试 | ⚠️ 部分通过 | 字段与证件 owner 隔离通过；**WARN 三条未接 API 出口**，见 §3 |
| 2.8 增量测试与清理 | 新增 46 项，自测零残留 | ✅ 通过 | A 复跑 B1 146/146；库内 credentials / attachments 为 0 |

## 2. 红线核查

- `git diff main...feature/cxl-b-backend -- backend/compliance/rules.py` **仅追加** `selfcheck_warnings()` 纯文案函数 + `__all__` 导出；75/55/30、`maxFormationCount=1500`、`precheck()` 既有分支零 diff。
- `ATTACHMENT_TO_MATERIAL` 零改动，新附件类别不映射 M 编码；上传不参与预审。
- 所有 WARN 用 `WARN` 常量，不产生 `BLOCK`；`test_selfcheck_warnings_no_block` 断言 5 条均非 BLOCK。
- 硬删除全程事务 + advisory lock + 独立 OperationLog；既有 `transition()` 状态机 7 态 / 9 条 ALLOWED 未变（cancel-hard 因物理删除不走状态迁移）。
- 审核员创建不走 RegisterSerializer，密码 write_only 不出参。

## 3. A 复核发现（3 条待补，不得标已覆盖）

**关键缺口：`selfcheck_warnings()` 的五条文案中，只有两条真正接入 API。**

- 已接入：`deadline_near` → `serializers.py:get_deadline_hint()`、`path_name`/`sla_working_days` → `get_jurisdiction_hint()`，均通过申请详情 GET 返回，有 `test_deadline_and_jurisdiction_hints_are_warn_only` 断言（FR-038/039 据此转已覆盖）。
- **未接入**：`missing_fields`、`ground_safety_unconfirmed`、`attachment_uploaded` 三条只在 `rules.py` 定义 + `tests.py:1263` 直接调用断言，**没有任何 Serializer / View / API 出口**。因此：
  - FR-035（申报要素自检清单）：缺「可执行验收命令」判据 → 待补；
  - FR-040（地面安全自检提示）：`ground_safety_confirmed` 字段已落库、勾选不改预审已验证，但 WARN 文案无出口 → 待补；
  - FR-036（附件与材料清单联动）：材料清单可视化对照表前端无落点 → 待补。
- **后续**：需 B 在 Serializer 增三条计算字段出口（或在导出 PDF 的自检区输出），D 在双门户补前端自检区与材料清单对照表，A 再按判据核销。不得因「函数存在 + 单测直调」直接标已覆盖。

**前端联调待办（不影响后端判据）**：B 侧 8 条后端增量已满足「代码落点 + 验收命令」，但下列前端入口仍待 D：取消删除按钮、审核员管理卡片、多机型动态行、附件上传区、PDF 下载按钮、证件回填、WARN 提示展示。前端覆盖矩阵不计入这 8 条。

## 4. 门禁实测（A 按固定顺序全量复跑）

| 门禁 | 命令 | 实测 |
|---|---|---|
| B1 | `test accounts compliance applications` | 146/146 |
| B2 | `verify_demo` | 14/14 |
| B3 | `verify_api` | 20/20 |
| B4 | `verify_reference` | 43/43 |
| F1 | `npm test` | 64/64 |
| F3 | `verify:closure` | 32/32 |
| F4 | `verify:ui` | 18/18 |
| F5 | `verify:flow` | 20/20 |
| F6 | `verify:boot` | 8/8 |
| F7 | `verify:console`（CONSOLE_SHOTS=0） | 20/20 |
| F8 | `verify:portals` | 10/10 |
| F9 | `verify:approval` | 6/6 |
| F10 | `verify:live-check` | 6/6 |
| F2 | `npm run build` | 成功（双入口） |

14 条合计 **407/407**（后端 223 + 前端 184）；F11 补充回归 8/8，不入门禁。
环境：重建 backend 镜像安装 reportlab 4.5.1，`manage.py migrate` 应用 0006/0007 均 OK。
清理：F9 生成的申请 #377 已硬删除；库内保留 4 演示账号与 #330/#331 两份历史申请（按日期隔离），credentials / attachments 均为 0；复测 B2 14/14、B3 20/20。

## 5. 文档同步清单

- `api-contract.md` V1.4 → **V1.5**：主表 20→23 条（R21/R22/R23），映射 35→41 行（E36~E41），§7 六项规划端点转「已落地」并新增 P07 WARN 缺口追踪。
- `fr-trace.md`：FR-028/029/031/032/034/037/038/039 共 8 条转已覆盖，统计 **37 / 3**。
- `README.md`、测试报告 §13.2、前端覆盖矩阵、两份 A 复核记录：门禁数字统一 **407/407**。
- B 侧交接说明与各完成记录留在仓库，作为 B 交付原始凭证，不改写。

## 6. 风险与后续

1. **WARN 出口**（最高优先级）：FR-035/040 的三条文案需 B 补 Serializer 出口 + D 补前端自检区；FR-036 对照表纯前端。
2. **前后端联调**：D 需按 §3 列表接入 B 的 8 个后端入口，并补 `verify:console` 可见性断言。
3. **C 补签已闭合**：C 于 2026-12-09 本人补签（`feature/c-disclaimer-signoff`，A 已合入），接受 D 实现文案；PDF 页脚按 C 定稿逐字执行，`export_service.py:FOOTER_DECLARATION` 已核对一致。
4. **门禁重设**：407/407 为**本轮合入当时**的基线；P07 合入后已重设为 418/418（见 §7）；后续新增测试继续按实测重设并同步全部文档。

## 7. 后续闭合注记（2026-12-08 晚 · P07）

- 本记录 §3 的「3 条待补」是 **B 侧 `feature/cxl-b-backend` 合入当时**的复核结论，作为历史发现保留原文。
- 同日 B 追加 `feature/b-warn-api-exit`（基于 e999012，1 提交 / +338），新增 `declaration_hint` / `ground_safety_hint` / `attachment_hint` 三个只读计算字段，把 §3 未接入的三条 WARN 文案接入申请详情 API（11 项测试、`rules.py` 零 diff）。
- A 已按 §3 的可执行判据复跑 `WarnApiExitTests` 11/11 并核销：**FR-035 / FR-040 转已覆盖**，追踪统计 37/3 → **39/1**。FR-036（材料清单对照表）仍为唯一待补，属 D。
- 门禁随之由 407/407（后端 223）重设为 **418/418**（后端 234 = 157+14+20+43，前端 184 不变）。详见 `test-report-本期.md` §13.3 与 `A复核_WARN出口核销.md`。
- 后续（2026-12-10）：D 前端增量合入后门禁再重设为 **428/428**（前端 184→194，后端 234 不变），FR-036 核销、40 条全覆盖；详见 `A复核_D前端增量合入.md` 与测试报告 §13.5。

签署：A 组长（待签署） / B（待签署）
