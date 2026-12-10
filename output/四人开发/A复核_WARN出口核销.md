# A 复核记录 · P07 WARN 出口核销（DAS-CXL-002 · 2026-12-08 晚）

- 复核人：A 组长；对象：队友 B 分支 `feature/b-warn-api-exit`（基于 main @ e999012，1 提交 / 4 文件 / +338）
- 合入方式：`git merge --no-ff`，零冲突
- 任务来源：`A复核_B侧后端合入.md` §3（3 条待补，最高优先级）、契约 V1.5 §7 P07
- 依据：四份任务书 §2.7、`_事实基线.md` K-27、C 会签 `C完成记录_辅助工具WARN边界.md` §2.3 文案表

## 1. 缺口回顾与闭合

B 侧首次合入时发现 `selfcheck_warnings()` 五条文案仅两条接入 API。本轮闭合情况：

| 文案 | 首次合入状态 | 本轮处置 |
|---|---|---|
| `deadline_near` → `deadline_hint` | ✅ 已接入 | 不动 |
| `path_name` → `jurisdiction_hint` | ✅ 已接入 | 不动 |
| `missing_fields` → `declaration_hint` | ❌ 仅函数 + 单测直调 | ✅ 本轮接入 |
| `ground_safety_unconfirmed` → `ground_safety_hint` | ❌ 仅函数 + 单测直调 | ✅ 本轮接入 |
| `attachment_uploaded` → `attachment_hint` | ❌ 仅函数 + 单测直调 | ✅ 本轮接入 |

## 2. 三条出口逐项复核

| 出口字段（申请详情 GET） | 触发 | level / code | 未触发时 | A 复核结论 |
|---|---|---|---|---|
| `declaration_hint` | 六项选填要素任一为空 | WARN / `DECLARATION_INCOMPLETE`；附 `missing_fields` + `filled_count` | INFO「申报要素已填写完整」 | ✅ 缺项允许提交，不产 BLOCK |
| `ground_safety_hint` | `ground_safety_confirmed=False` | WARN / `GROUND_SAFETY_UNCONFIRMED`；附 `confirmed` | INFO「地面安全事项已确认」 | ✅ 勾选不进规则入参、不改预审 |
| `attachment_hint` | 申请有附件 | WARN / `ATTACHMENT_ARCHIVED`；附 `attachment_count` | INFO「暂无上传附件，无需留档提示」 | ✅ 附件只留档、不改预审结论 |

**实现质量核查**：
- 三个字段是 `SerializerMethodField`，从实例字段与关联**只读推导**，不重跑规则、不写库、不改 `precheck_json`。
- 文案在 `_warn_or_info()` 中**逐字取自** `compliance.rules.selfcheck_warnings()` 返回值，仅做 flag 传参与 INFO 降级，不改写 message，杜绝与 C 会签表漂移。
- 未触发时返回 `level=INFO` / `code=null` + 中性文案而非空对象，前端可稳定渲染。
- 非新端点：是申请详情 `GET /api/applications/{id}/` 的出参字段扩展，主表 23 条 / 映射 41 行不变。

## 3. 红线复核

| 红线 | 结果 |
|---|---|
| `git diff e999012..HEAD -- backend/compliance/rules.py` | **输出为空**（零 diff） |
| 75 / 55 / 30 阈值、maxFormationCount=1500、ATTACHMENT_TO_MATERIAL | 零改动 |
| 新增 BLOCK 规则 | 无；全部 WARN/INFO |
| 改变既有预审结论 | 无；出口只读，不写 `precheck_json` |
| 用户勾选/上传改变判定 | 无；附件只留档、地面安全勾选不进规则入参 |

## 4. 核销命令与实测

```bash
docker compose exec -T backend python manage.py test applications.tests.WarnApiExitTests -v 1
# A 实测：11/11 OK
```

覆盖：三条出口在详情 GET 存在；申报要素全空 WARN / 全填 INFO / 部分缺失含字段清单；地面安全未确认 WARN / 已确认 INFO；附件无 INFO / 有 WARN 含计数；五条提示均非 BLOCK；三条与既有两条共存；三条文案逐字匹配规则源。

## 5. 门禁实测（A 按固定顺序全量复跑）

| 门禁 | 命令 | 实测 |
|---|---|---|
| B1 | `test accounts compliance applications` | **157/157** |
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

14 条合计 **418/418**（后端 234 = 157+14+20+43 + 前端 184）；F11 `verify:precheck-form` 8/8 为补充回归，不入门禁。
清理：F9 生成的申请 #395 已硬删除；复测 B2 14/14、B3 20/20；库内保留 4 演示账号与 #330/#331 两份历史演示申请（按日期隔离）。

## 6. FR 核销与文档同步

- **FR-035（申报要素自检清单）**、**FR-040（地面安全自检提示）**：具备代码落点 + 可执行验收命令 → 由「待补」转「已覆盖」。
- `fr-trace.md`：统计 37 / 3 → **39 已覆盖 / 1 待补**（本轮时点）；唯一待补 FR-036 后于 2026-12-10 由 D 核销，统计现为 **40 / 0**。
- `api-contract.md`：§6.2.6 落地状态、§7 P07、自检表与 V1.5 版本沿革更新为「已接入」，主表/映射行数不变。
- `README.md`、`test-report-本期.md` §13.3、`前端覆盖矩阵.md`、三份既有 A 复核记录：门禁数字统一 **418/418**（本轮时点）；2026-12-10 D 增量合入后现为 **428/428**。

## 7. 剩余风险与后续

1. **FR-036 已闭合（2026-12-10）**：材料清单可视化对照表由 D 以 `materialChecklistHTML` 落地（按已上传/建议补充展示，不显示「材料已核验」），随 `feature/d-cancel-reviewers` 合入并核销，40 条 FR 全部覆盖。
2. **前端自检区已落地（2026-12-10）**：D 以 `hintsHTML` 直接读五个 hint 字段渲染，不复制文案；`verify:console` 23/23 含可见性断言。
3. **B 侧 8 个后端入口前端联调已落地（2026-12-10）**：取消删除弹窗、审核员卡片、多机型动态行、附件上传区、PDF 下载按钮、证件回填均由 D 接入。
4. **C 补签已闭合**：C 于 2026-12-09 本人补签（`feature/c-disclaimer-signoff`，A 已合入），认可 D 实现文案为双门户首屏声明最终口径；PDF 页脚仍按 C §2.1 初稿逐字执行（`export_service.py:FOOTER_DECLARATION` 已核对一致）。
5. **门禁重设**：418/418 为本轮时点基线；2026-12-10 D 增量合入后重设为 **428/428**（前端 184→194，后端 234 不变）；后续新增测试继续按实测重设并同步全部文档。

签署：A 组长（待签署） / B（待签署）
