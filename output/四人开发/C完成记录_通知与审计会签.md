# C 完成记录 · 站内通知文案与审计明细字段会签

- 任务块：C 任务书 §2.2
- 分支：`feature/c-12-04-signoff`（基于 `origin/main` `ad3dd3c`）
- 执行日期：2026-12-07
- 角色：C（合规｜规则真源 / 影响评估 / 会签）
- 口径来源：`_事实基线.md` K-03 / K-04、C 任务书 §0 需求口径、`backend/compliance/models.py`

---

## 1. 会签前置核对

| 项 | 结果 |
|---|---|
| 通知载体 | `compliance/models.py:14-44` `Notification`，`Level.Level.WARN = "WARN"` 已存在；`:126-130` `notify(user, title, content, level)` 为统一入口 |
| 全员广播能力 | `Notification.user` 可为 `null`（注释明确「user 为空表示全员广播」）；定向通知按 target user 逐条创建 |
| 审计载体 | `audit/models.py:6-25` `OperationLog`，`actor` 为 `SET_NULL`；`detail` 为 JSONField；`target_type` / `target_id` 为字符串字段 |
| 审计写入口 | `audit/services.py:12-35` `log_action(*, action, actor, target, target_type, target_id, detail, request)` 支持显式字符串 target 与 detail 字典 |
| `rules.py` | 本块不触碰，零 diff |

## 2. 通知文案表（定稿，供 B 实现、D 对齐）

调用统一走 `notify(user, title, content, level=Notification.Level.WARN)`。

### 2.1 本人取消（`applicant` 或 `org` 取消自己的申请）

| 项 | 定稿内容 |
|---|---|
| 通知对象 | 全体管理员（`role=admin`）+ 全体审核人员（`role=reviewer`，含 staff / superuser 中按 reviewer 权限判定者） |
| level | `WARN` |
| title | `申请已取消：{application_no}` |
| content | `申请「{title}」（申报编号 {application_no}）已由申请者本人取消。取消原因：{cancel_reason}。原状态：{status_before}。该申请及其附件、审核记录已删除，操作记录已留存。` |
| 变量 | `application_no` / `title` / `cancel_reason` / `status_before` 全部取取消接口入参与删除前快照；不得为空字符串 |

### 2.2 管理员代取消（管理员取消他人申请）

| 项 | 定稿内容 |
|---|---|
| 通知对象 | 申请者本人（`applicant`）+ 全体管理员（`role=admin`） |
| level | `WARN` |
| title | `申请已被管理员取消：{application_no}` |
| content | `申请「{title}」（申报编号 {application_no}）已由管理员取消。取消原因：{cancel_reason}。原状态：{status_before}。该申请及其附件、审核记录已删除，操作记录已留存。如对取消有疑问，请联系管理员。` |
| 变量 | 同上；管理员本人也在「全体管理员」中，若与申请者重合，需去重，只发一条 |

### 2.3 停用审核员（基线 §4 待确认项 2，本块会签结论）

| 项 | 定稿内容 |
|---|---|
| 通知对象 | 被停用的审核员本人 |
| level | `WARN` |
| title | `账号已停用` |
| content | `您的预审员账号已由管理员停用，将无法登录。如有疑问请联系管理员。` |
| 结论 | **建议发 WARN 通知**（沿用基线默认口径），不新增通知类型、不改 `Notification.Level` 枚举 |

文案约束：禁止出现「行政许可」「批准」「许可」等越权表述；申报编号统一称「申报编号」，不称「批复编号 / 备案编号」。

## 3. OperationLog.detail 字段会签表

`action = application.cancel_hard`（固定值，不复用 `application.cancel`）。
`target_type` / `target_id`：用显式字符串，因申请行会被删除，不能传 `target` 实例（否则级联风险 + 目标信息丢失）。建议 `target_type="applications.flightapplication"`，`target_id=str(application.pk)`（删除前取）。

| 字段 | 类型 | 来源 | 会签结论 | 依据 |
|---|---|---|---|---|
| `cancel_reason` | str | 请求体 `cancel_reason`，strip 后非空、≤200 | **必填** | K-05；缺省 400 |
| `status_before` | str | 删除前 `application.status` | **必填** | K-03；用于还原取消前状态 |
| `application_no` | str | 删除前 `application.application_no` | **必填** | K-03；审计可检索主键 |
| `title` | str | 删除前 `application.title` | **必填** | K-03；人工可读标识 |
| `attachments` | list[dict] | 删除前遍历 `application.attachments.all()` | **必填** | K-03；物理文件删除前先记录 SHA-256 |
| `attachments[].id` | int | `attachment.pk` | **必填** | 附件标识 |
| `attachments[].original_name` | str | `attachment.original_name` | **必填** | 与模型字段名一致（任务书 §0 简写为 `name`，以事实基线 K-03 的 `original_name` 为准） |
| `attachments[].sha256` | str | `attachment.sha256` | **必填** | K-02 / §红线 5；删物理文件前留存 |
| `operator_role` | str | 操作人角色判定：`is_admin` → `admin`，否则 `applicant` | **必填** | K-03；区分本人取消与代取消 |
| `operator_username` | str | `request.user.username` | **必填** | K-03（事实基线 §3 增补字段）；任务书 §2.2 列为会签项 |

字段集共 10 项（7 个顶层 + 3 个 attachments 子字段），与 B 实现对照表逐项核对；不得漏 `operator_username`，不得把 `original_name` 写成 `name`。

## 4. 审计与通知不参与合规判定（复核确认）

| 项 | 结论 | 依据 |
|---|---|---|
| `Notification` 是否进入 `rules.precheck()` | 否 | `rules.py` 为纯函数，入参仅 payload + context（zones/config/verifiedMaterialCodes），无通知入参 |
| `OperationLog` 是否进入统计 / 判定 | 否 | 仅 `dashboard_stats:223-225` 计 `unread` 用于前端红点展示，不产生 CMP / 风险分 |
| 删除申请是否会删日志 | 否 | `OperationLog` 无 FK 指向申请；`actor=SET_NULL` 保证账号删除也保留 |

## 5. 跨成员对齐（待确认，不代签）

| 对象 | 需确认内容 | 状态 |
|---|---|---|
| B | 按 §2 文案表实现 `notify`，按 §3 字段表写 `detail`，字段名逐字一致 | 待 B 确认 |
| D | 前端展示文案与 §2 一致，不另写一套 | 待 D 确认 |
| A | 基线 §4 待确认项 2（停用通知）结论回填 | 待 A 回填 |

## 6. 验收判据自检

- [x] 文案表 3 类（本人取消 / 管理员代取消 / 停用审核员），含标题、正文模板、level、对象。
- [x] 字段表 10 项齐全，与 `log_action` 的 `detail` 形参及 K-03 一致。
- [x] 无越权表述，通知与审计不参与判定的复核结论已写明。
- [ ] B / D 已按此实现或确认一致 —— **待 B、D 会签**（C 不代签）。

## 7. 签字栏

- C（主责）：C（待签署）
- A（评审）：A（待签署）
