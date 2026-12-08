# B 完成记录 · P07 WARN 三条文案 API 出口（FR-035 / FR-040）

- 任务来源：A 复核记录 `A复核_B侧后端合入.md` §3、§6.1（最高优先级）；契约 `api-contract.md` V1.5 §7 P07
- 分支：`feature/b-warn-api-exit`（基于 `main @ e999012`）
- 执行日期：2026-12-08
- 角色：B（后端接口）
- 口径：`_事实基线.md` K-27、C 会签 `C完成记录_辅助工具WARN边界.md` §2.3 文案表

## 1. 缺口回顾

A 复核发现 `selfcheck_warnings()` 五条文案中仅两条真接 API：

| 文案 | 原状态 | 本轮处置 |
|---|---|---|
| `deadline_near` / `path_name` | 已接入 `deadline_hint` / `jurisdiction_hint` | 不动 |
| `missing_fields` | 仅函数定义 + 单测直调 | ✅ 本轮接入 `declaration_hint` |
| `ground_safety_unconfirmed` | 仅函数定义 + 单测直调 | ✅ 本轮接入 `ground_safety_hint` |
| `attachment_uploaded` | 仅函数定义 + 单测直调 | ✅ 本轮接入 `attachment_hint` |

## 2. 实现落点

文件：`backend/applications/serializers.py` — `FlightApplicationSerializer`

新增三个 `SerializerMethodField`，已加入 `fields`：

| 字段 | 触发条件（从实例只读推导） | level | code | 附加信息 |
|---|---|---|---|---|
| `declaration_hint` | 六项选填要素任一为空 | WARN | `DECLARATION_INCOMPLETE` | `missing_fields` 列表、`filled_count` |
| `ground_safety_hint` | `ground_safety_confirmed=False` | WARN | `GROUND_SAFETY_UNCONFIRMED` | `confirmed` |
| `attachment_hint` | 申请有附件 | WARN | `ATTACHMENT_ARCHIVED` | `attachment_count` |

未触发时统一返回 `level=INFO`、`code=null` 与中性文案（例如「申报要素已填写完整」「地面安全事项已确认」「暂无上传附件，无需留档提示」），不返回空对象，便于前端稳定渲染。

关键实现约束：
- 文案**逐字取自** `compliance.rules.selfcheck_warnings()` 的返回值（`_warn_or_info` 辅助方法只做 flag 传参与 INFO 降级，不改写 message），杜绝与 C 会签表漂移。
- 触发条件只读实例字段与关联（`obj.attachments.count()`），**不重跑规则、不写库、不改判定**。
- 六项要素字段清单固定为 `DECLARATION_FIELDS`（takeoff_site / comm_contact / freq_band / surveillance / emergency_plan / special_support），`ground_safety_confirmed` 走独立出口。

## 3. 红线核查（git diff 实测）

| 红线 | 结果 |
|---|---|
| `backend/compliance/rules.py` 既有判定分支 | **零改动**（`git diff --stat` 输出为空） |
| 75 / 55 / 30 阈值、maxFormationCount=1500 | 零改动 |
| 新增 BLOCK 规则 | 无；全部 WARN/INFO |
| 改变既有预审结论 | 无；出口只读快照，不写 `precheck_json` |
| 用户勾选/上传改变判定 | 无；附件只留档，勾选地面安全不进规则入参 |

## 4. 测试与验收命令

新增 `applications/tests.py:WarnApiExitTests` 共 11 项：

- 三条出口在申请详情 GET 存在
- 申报要素：全空 WARN / 全填 INFO / 部分缺失 WARN（含缺项字段清单）
- 地面安全：未确认 WARN / 已确认 INFO
- 附件：无附件 INFO / 有附件 WARN（含计数）
- 五条提示（含既有两条）均非 BLOCK
- 三条出口与既有 `deadline_hint` / `jurisdiction_hint` 共存
- 三条文案逐字匹配 `rules.selfcheck_warnings()` 源

**可执行验收命令（供 A 核销 FR-035/040）**：

```bash
docker compose exec -T backend python manage.py test applications.tests.WarnApiExitTests -v 2
```

实测：**11/11 OK**（0.945s）。

## 5. 门禁实测（2026-12-08）

| 门禁 | 命令 | 实测 |
|---|---|---|
| B1 | `test accounts compliance applications` | **157/157**（参考基线 146 + 本轮 11） |
| B2 | `verify_demo` | 14/14 |
| B3 | `verify_api` | 20/20 |
| B4 | `verify_reference` | 43/43 |

环境：重建 backend 镜像（reportlab 依赖已在 requirements），`migrate` 无新迁移。
清理：临时 MEDIA_ROOT 由测试 tearDown 删除；DB 实测 `apps / attachments / credentials / warn_exit 测试用户` 均为 **0 残留**。

## 6. 交 A 核销事项

1. FR-035 / FR-040 现具备「代码落点 + 可执行验收命令」，请按 §4 命令复跑后转「已覆盖」。
2. 契约 V1.5 §6.2.6 / §7 P07 的「三条文案未接 API 出口」备注可更新为已接入；主表 23 条 / 映射 41 行不变（本次为既有端点的出参字段扩展，非新端点）。
3. FR-036 材料清单对照表为纯前端，仍属 D；本轮未触碰。
4. D 前端自检区可直接读取 `GET /api/applications/{id}/` 的三个新字段渲染 WARN 提示，无需再复制文案。
5. 门禁数字：后端 B1 由 146 增至 157（+11），A 全量复跑后按实测重设统一门禁并同步 README / 测试报告 / 覆盖矩阵。
