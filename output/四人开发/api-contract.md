# 接口契约（内部执行 · V1.5）

> T-A02 骨架 → T-A04 部分评审 → T-A04 收尾定稿。输入：`backend/airshow/urls.py`、README「REST 接口」端点表、
> `00_阶段计划与红线.md`、C 的 `真源对照表.md`（T-C02）、B 的 `契约入出参_B.md`（T-B04）、
> 以及 `compliance/` 与 `applications/` 代码实测（C 侧字段）。
> 逐条登记 method / path / 权限 / 成功码 / 错误码；**V1.0 入参与出参已全部填实**，字段明细见第 6 节。
> 口径：以 `urls.py` 注册数为准（V1.1~V1.4 为 7 auth + 5 APIView + 8 router = 20 条；
> **V1.5 为 9 auth + 5 APIView + 9 router = 23 条**，新增 R21/R22 审核员管理 auth 路径与 R23 常用证件 router；
> cancel-hard / export-package 为 R11 ViewSet 的 `@action` 子动作，不单列主表注册行；V1.0 历史口径为 16 条），
> 另附 41 行端点映射（V1.0 为 30 行 + E31 附件下载 + E32~E35 注册审核 + E36~E41 V1.5 增量），无虚构端点；
> 实测发现的 3 处方法登记差异（R13/R14/R16）已在第 4 节变更记录与第 6.4 节更正。
>
> 版本沿革：V0.1（T-A02 骨架）→ V0.9（T-A04 部分评审：并入 C 真源对照、状态码语义核对、409 detail 实测）
> → V1.0（T-A04 收尾：并入 B 侧全部入出参与 C 侧字段明细，状态机统一为 7 状态 / 9 条 ALLOWED）
> → V1.1（2026-11-29 增量：新增 FR-027 申请者注册与管理员审核激活，4 条 auth 端点；原判定与状态机不变）
> → V1.1 交互补充（2026-12-01 FR-030：预审结果原位展示与表单会话保留；**不新增接口**，端点表与主表行数不变）
> → V1.2（2026-12-01：登记 cancel-hard 与审核员管理两组**规划端点**，尚未注册，见 §7）
> → V1.3（2026-12-02：补 §6.2.5 多机型动态行与草稿附件交互条款，**不新增已注册端点**）
> → V1.4（2026-12-04：定位改为主办方申报辅助工具，补 §6.2.6 自检 WARN 边界与申报包条款，登记 PDF 导出**规划端点**，见 §7）
> → **V1.5（2026-12-08：B 侧 `feature/cxl-b-backend` 已实现并合入 main；主表按 `urls.py` 实测 20→23 条、映射 35→40 行，§7 原规划端点除 3 条 WARN 文案缺口外均已转入主表）**。
>
> **重要口径**：自 V1.5 起，第 1/2 节主表以 `urls.py` 实际注册为准（**23 条 / 41 行**）。§7 保留为历史冻结口径与缺口追踪，原 P01~P05 已落地并迁入主表；P06 `drone_total` 一致性校验复用既有申请端点，同样已落地。未落地项仅在 §7 明确标注，不得据此宣称代码已覆盖。

---

## 1. 主表：urls.py 注册清单（23 条）

| # | 注册类型 | View / ViewSet | Method | Path | 权限 | 成功码 | 错误码 | 入参（摘要） | 出参（摘要） |
|---|---|---|---|---|---|---|---|---|---|
| R01 | auth path | TokenObtainPairView | POST | `/api/auth/token/` | 公开 | 200 | 400 / 401 | `username`,`password` | `access`,`refresh` |
| R02 | auth path | TokenRefreshView | POST | `/api/auth/token/refresh/` | 公开 | 200 | 400 / 401 | `refresh` | `access` |
| R03 | auth path | MeView | GET | `/api/auth/me/` | 登录 | 200 | 401 | 无请求体 | 用户全字段（见 §6.1） |
| R04 | APIView | RulesMetadataView | GET | `/api/rules/` | 登录 | 200 | 401 | 无请求体 | `version`,`config`,`materials`,`riskWeights`,`ruleCatalog`,`textGap` 等 |
| R05 | APIView | PrecheckView | POST | `/api/precheck/` | 登录 | 200 | 400 / 401 | `organizer`,`title`,时间,`geom`（见 §6.2） | `findings`,`overallLevel`,`hasBlock`,`hasWarn`,`slot` 等 |
| R06 | APIView | DashboardView | GET | `/api/dashboard/` | 登录 | 200 | 401 | 无请求体 | `generatedAt`,`kpis`,`statusDistribution`,`upcoming` |
| R07 | APIView | AnalyticsView | GET | `/api/analytics/` | 登录 | 200 | 401 | 无请求体 | `trend`,`riskDistribution`,`airspaceUtilization`,`heatmap` |
| R08 | APIView | CommandCenterView | GET | `/api/command-center/` | 登录 | 200 | 401 | 无请求体 | `kpis`,`markers`,`flights`,`tasks`,`analytics` |
| R09 | router | AirspaceZoneViewSet | GET / POST / PUT / PATCH / DELETE | `/api/zones/`、`/api/zones/{id}/` | 读登录；写审核员 | 200 / 201 / 204 | 400 / 401 / 403 / 404 | `code`,`name`,`max_altitude_m`,`boundary` + 选填（见 §6.1） | 分页对象 / 单条全字段 |
| R10 | router | NoFlyZoneViewSet | GET / POST / PUT / PATCH / DELETE | `/api/no-fly-zones/`、`/api/no-fly-zones/{id}/` | 读登录；写审核员 | 200 / 201 / 204 | 400 / 401 / 403 / 404 | `name`,`category`,`boundary` + 选填（见 §6.1） | 分页对象 / 单条全字段 |
| R11 | router | FlightApplicationViewSet | GET / POST / PUT / PATCH / DELETE + actions | `/api/applications/`、`/api/applications/{id}/` 及其子动作 | 登录；申请者只见本人；写仅草稿 | 200 / 201 / 204 | 400 / 401 / 403 / 404 / 409 | 见 §6.1 / §6.2 | 序列化器全字段 |
| R12 | router | OperationLogViewSet | GET | `/api/operation-logs/` | 审核员 | 200 | 401 / 403 | 无请求体 | 分页对象（见 §6.1） |
| R13 | router | RuntimeSettingViewSet | GET / PUT / PATCH（**无 POST / DELETE**） | `/api/settings/`、`/api/settings/{key}/` | 读登录；写审核员 | 200 | 400 / 401 / 403 / 405 | `key`,`value_json`（见 §6.2） | 裸数组 / `{key,value_json,updated_at,updated_by}` |
| R14 | router | NotificationViewSet | GET / POST / PATCH + `read`/`read-all`（**无 DELETE**） | `/api/notifications/`、`/api/notifications/{id}/` | 本人；建通知仅审核员 | 200 / 201 | 400 / 401 / 403 / 404 / 405 | `title`,`content`,`level`（见 §6.2） | 分页对象 / 单条 / `{updated}` |
| R15 | router | MaterialFileViewSet | GET / POST / DELETE | `/api/materials/`、`/api/materials/{id}/` | 登录；非 reviewer 仅本人 | 200 / 201 / 204 | 400 / 401 / 404 | multipart `file`,`code`（见 §6.2） | 分页对象 / 单条含 `sha256` |
| R16 | router | TerrainSampleViewSet | GET / POST / DELETE + `/estimate/` | `/api/terrain-samples/`、`/api/terrain-samples/{id}/`、`/api/terrain-samples/estimate/` | 读登录；写审核员 | 200 / 201 / 204 | 400 / 401 / 403 / 404 | `lng`,`lat`,`elevation_m`（见 §6.2） | 分页对象 / 单条 / 高程估算 |
| R17 | auth path | RegisterView | POST | `/api/auth/register/` | 公开 | 201 | 400 | `username`,`password`,`real_name`,`user_type`,`org_name`（见 §6.2.3） | `detail`,`username`,`registration_status` |
| R18 | auth path | RegistrationStatusView | POST | `/api/auth/registration-status/` | 公开 | 200 | 400 | `username` | `status`,`status_display`,`is_active` |
| R19 | auth path | RegistrationAdminView | GET | `/api/auth/registrations/` | 管理员 | 200 | 401 / 403 | 无请求体 | 待审核 / 已驳回账号数组 |
| R20 | auth path | RegistrationReviewView | POST | `/api/auth/registrations/{id}/review/` | 管理员 | 200 | 400 / 401 / 403 / 404 | `action`=`approve`\|`reject`,`reason`（驳回选填） | `detail`,`id`,`username`,`registration_status`,`is_active` |
| R21 | auth path | ReviewerView | GET / POST | `/api/auth/reviewers/` | 管理员（IsAdmin） | 200 / 201 | 400 / 401 / 403 | GET 无；POST `username`,`password`,`real_name` | GET 审核员数组（最多 100 条，`password` 不出参）；POST `id`,`username`,`real_name`,`role=reviewer`,`is_active`,`registration_status=approved` |
| R22 | auth path | ReviewerStatusView | POST | `/api/auth/reviewers/{id}/activate\|deactivate/` | 管理员（IsAdmin） | 200 | 400 / 401 / 403 / 404 | 无（路径 id + action） | `detail`,`id`,`is_active`（重复启停 400） |
| R23 | router | CredentialInfoViewSet | GET / POST / PUT / PATCH / DELETE | `/api/credentials/`、`/api/credentials/{id}/` | 登录；owner 隔离（仅本人） | 200 / 201 / 204 | 400 / 401 / 404 | `label`,`credential_no`,`valid_until`（选填）,`remark`（选填）；`owner` 服务端注入 | 分页对象 / 单条全字段（含 `owner`）；过期证件不阻断提交 |

> R13/R14/R16 的 Method 已按代码实测更正，原 README/骨架登记的差异见第 4 节。
> `admin/` 为 Django 后台，不计入本契约的 23 条注册（V1.0 历史口径为 16 条）。
> **R11 子动作（不单列注册行）**：`POST /api/applications/{id}/cancel-hard/`（`cancel_reason` 必填 ≤200，五态可取消、draft 400，硬删除 + 独立 OperationLog + 两类通知；400/401/403/404/409）、
> `GET /api/applications/{id}/export-package/`（本人或管理员，`application/pdf`，PDF 含辅助工具声明 / 申请信息 / 自检结果 / 材料清单 / 附件索引与 SHA-256；400/401/403/404），
> 以及既有 `submit`/`approve`/`reject`/`return`/`revise`/`conflicts`/`precheck`/`review-queue`/`attachments` 等动作。

---

## 2. 附：端点映射（41 行）

| # | 对应注册 | 方法 | 路径 | 说明 | 权限 | 成功码 | 错误码 | 入参（摘要） | 出参（摘要） |
|---|---|---|---|---|---|---|---|---|---|
| E01 | R01 | POST | `/api/auth/token/` | JWT 登录（access 2h / refresh 7d） | 公开 | 200 | 400 / 401 | `username`,`password` | `access`,`refresh` |
| E02 | R02 | POST | `/api/auth/token/refresh/` | 刷新 access | 公开 | 200 | 400 / 401 | `refresh` | `access` |
| E03 | R03 | GET | `/api/auth/me/` | 当前用户与角色 | 登录 | 200 | 401 | 无 | 用户全字段 |
| E04 | R09 | GET / POST | `/api/zones/` | 空域分区列表 / 新增 | 读登录，写审核员 | 200 / 201 | 400 / 401 / 403 | `code`,`name`,`max_altitude_m`,`boundary` | 分页 / 单条 |
| E05 | R09 | GET / PUT / PATCH / DELETE | `/api/zones/{id}/` | 空域分区维护 | 写审核员 | 200 / 204 | 400 / 401 / 403 / 404 | 同上任意子集 | 单条 / 204 |
| E06 | R10 | GET / POST | `/api/no-fly-zones/` | 禁飞区列表 / 新增 | 读登录，写审核员 | 200 / 201 | 400 / 401 / 403 | `name`,`category`,`boundary` | 分页 / 单条 |
| E07 | R10 | GET / PUT / PATCH / DELETE | `/api/no-fly-zones/{id}/` | 禁飞区维护 | 写审核员 | 200 / 204 | 400 / 401 / 403 / 404 | 同上任意子集 | 单条 / 204 |
| E08 | R11 | GET / POST | `/api/applications/` | 申请列表 / 新建草稿 | 登录；申请者只见本人 | 200 / 201 | 400 / 401 / 403 | 列表 query + 申请字段（§6.1） | 分页 / 单条 |
| E09 | R11 | GET / PUT / PATCH / DELETE | `/api/applications/{id}/` | 详情 / 修改 / 删除（仅草稿） | 本人或管理员 | 200 / 204 | 400 / 401 / 403 / 404 / 409 | 任意子集（仅草稿可改删） | 单条 / 204 |
| E10 | R11 | GET | `/api/applications/{id}/conflicts/` | 空间冲突预检（纯读、不落库） | 登录 | 200 | 400 / 401 / 404 | 路径 `id` | `level`,`blocked`,`items`(C-01~C-08),`rule_version` |
| E11 | R11 | POST | `/api/applications/{id}/submit/` | 提交；阻断级冲突 409 + 判定明细 | 本人 | 200 | 400 / 401 / 403 / 404 / 409 | 无请求体 | 完整申请对象（`submitted`） |
| E12 | R11 | POST | `/api/applications/{id}/approve/` | 批复，`opinion` 必填 | 审核员 | 200 | 400 / 401 / 403 / 404 / 409 | `opinion` | 完整申请对象 |
| E13 | R11 | POST | `/api/applications/{id}/reject/` | 驳回，`opinion` 必填 | 审核员 | 200 | 400 / 401 / 403 / 404 / 409 | `opinion` | 完整申请对象 |
| E14 | R11 | POST | `/api/applications/{id}/cancel/` | 取消 | 本人 | 200 | 401 / 403 / 404 / 409 | 无请求体 | 完整申请对象 |
| E15 | R11 | POST | `/api/applications/{id}/revise/` | 已驳回 / 已退回补充 → 草稿 | 本人 | 200 | 401 / 403 / 404 / 409 | 无请求体 | 完整申请对象 |
| E16 | R11 | POST | `/api/applications/{id}/attachments/` | 上传附件（multipart，≤10MB） | 本人，仅草稿 | 201 | 400 / 401 / 403 / 404 / 409 | multipart `file`,`category` | 附件对象（§6.1） |
| E31 | R11 | GET | `/api/applications/{id}/attachments/{attachmentId}/download/` | 附件流式下载（B-R01，不返回对象直链） | 本人或审核员 | 200 | 401 / 404 | 路径 `id`,`attachmentId` | 文件二进制流 + `X-File-Sha256`（§6.1） |
| E32 | R17 | POST | `/api/auth/register/` | 申请者自助注册，默认待审核 | 公开 | 201 | 400 | 最小字段（§6.2.3） | `detail`,`username`,`registration_status` |
| E33 | R18 | POST | `/api/auth/registration-status/` | 按账号查询审核进度 | 公开 | 200 | 400 | `username` | `status`,`status_display`,`is_active` |
| E34 | R19 | GET | `/api/auth/registrations/` | 待审核 / 已驳回账号列表 | 管理员 | 200 | 401 / 403 | 无 | 账号数组（最多 100 条） |
| E35 | R20 | POST | `/api/auth/registrations/{id}/review/` | 管理员激活 / 驳回注册 | 管理员 | 200 | 400 / 401 / 403 / 404 | `action`,`reason` | 审核结果与账号状态 |
| E36 | R11 | POST | `/api/applications/{id}/cancel-hard/` | 硬删除取消（K-01~K-06），独立审计 + 两类通知 | 本人或管理员；reviewer 403 | 200 | 400 / 401 / 403 / 404 / 409 | `cancel_reason`（必填 ≤200） | `detail`,`id`,`application_no`,`status_before`,`cancelled_at` |
| E37 | R21 | GET | `/api/auth/reviewers/` | 审核员列表（最多 100 条） | 管理员 | 200 | 401 / 403 | 无 | 审核员数组（`password` 不出参） |
| E38 | R21 | POST | `/api/auth/reviewers/` | 创建审核员（固定 role/is_active/registration_status） | 管理员 | 201 | 400 / 401 / 403 | `username`,`password`,`real_name` | `id`,`username`,`real_name`,`role`,`is_active`,`registration_status` |
| E39 | R22 | POST | `/api/auth/reviewers/{id}/activate\|deactivate/` | 启用 / 停用审核员（不改 registration_status） | 管理员 | 200 | 400 / 401 / 403 / 404 | 无 | `detail`,`id`,`is_active` |
| E40 | R23 | GET / POST / PUT / PATCH / DELETE | `/api/credentials/`、`/api/credentials/{id}/` | 常用证件信息复用（owner 隔离，过期不阻断） | 登录；仅本人 | 200 / 201 / 204 | 400 / 401 / 404 | `label`,`credential_no`,`valid_until`,`remark` | 分页对象 / 单条（含 `owner`） |
| E41 | R11 | GET | `/api/applications/{id}/export-package/` | 申报包 PDF 导出（含声明 / 申请信息 / 附件 SHA-256 索引） | 本人或管理员 | 200 | 400 / 401 / 403 / 404 | 无（路径 id） | `application/pdf` + `Content-Disposition` |

> E36~E41 为 V1.5 增量（B 侧已实现并实测）；映射表 35→41 行，此处以实际列出为准，差异说明见第 4 节。
| E17 | R11 | GET | `/api/applications/review-queue/` | 待审核队列 | 审核员 | 200 | 401 / 403 | 列表 query | 分页对象（仅 `submitted`） |
| E18 | R12 | GET | `/api/operation-logs/` | 操作日志 | 审核员 | 200 | 401 / 403 | `action`（包含匹配） | 分页对象 |
| E19 | R11 | GET | `/api/applications/{id}/precheck/` | 合规预审（CMP-* + C-01~C-08 快照，纯读） | 登录 | 200 | 400 / 401 / 404 | 路径 `id` | 合规 + 空间双快照（§6.2） |
| E20 | R11 | POST | `/api/applications/{id}/approve-with-conditions/` | 附条件批复，`opinion` + `conditions` | 审核员 | 200 | 400 / 401 / 403 / 404 / 409 | `opinion`,`conditions` | 完整申请对象 |
| E21 | R11 | POST | `/api/applications/{id}/return/` | 退回补充 → `returned` | 审核员 | 200 | 400 / 401 / 403 / 404 / 409 | `opinion` | 完整申请对象 |
| E22 | R04 | GET | `/api/rules/` | 规则目录、阈值、材料、空域分级、textGap | 登录 | 200 | 401 | 无 | §6.2 |
| E23 | R05 | POST | `/api/precheck/` | 独立合规预审（任意载荷，纯读） | 登录 | 200 | 400 / 401 | §6.2（几何字段 `geom`） | §6.2（双别名兼容） |
| E24 | R06 | GET | `/api/dashboard/` | 运行概览 KPI / 风险分布 / 未来 7 日 | 登录 | 200 | 401 | 无 | §6.2 |
| E25 | R07 | GET | `/api/analytics/` | 近 7 日趋势、空域利用率 | 登录 | 200 | 401 | 无 | §6.2（含 `airspaceUtilization`） |
| E26 | R08 | GET | `/api/command-center/` | 指挥中心：飞行标记、待审任务、风险分布 | 登录 | 200 | 401 | 无 | §6.2 |
| E27 | R13 | GET / PUT / PATCH | `/api/settings/`、`/api/settings/{key}/` | 运行时规则配置覆盖 `DEFAULT_CONFIG`（**无 POST / DELETE**） | 读登录 / 写审核员 | 200 | 400 / 401 / 403 / 405 | `key`,`value_json` | §6.2 |
| E28 | R14 | GET / POST / PATCH + `read`/`read-all` | `/api/notifications/` | 站内通知（**无 DELETE**） | 本人 | 200 / 201 | 400 / 401 / 403 / 404 / 405 | `title`,`content`,`level` | §6.2 |
| E29 | R15 | GET / POST / DELETE | `/api/materials/` | 材料库（SHA-256 核验） | 登录 | 200 / 201 / 204 | 400 / 401 / 404 | multipart `file`,`code` | §6.2 |
| E30 | R16 | GET / POST / DELETE + `/estimate/` | `/api/terrain-samples/` | 地形高程样本（AGL 插值） | 登录；写审核员 | 200 / 201 / 204 | 400 / 401 / 403 / 404 | `lng`,`lat`,`elevation_m` | §6.2 |

查询参数：`zones` 支持 `is_active` / `zone_type`；`no-fly-zones` 支持 `is_active` / `category`；
`applications` 支持 `status` / `purpose` / `start_from` / `start_to` / `ordering`（只允许 `start_time` / `-start_time` / `created_at` / `-created_at` / `submitted_at` / `-submitted_at`，默认 `-created_at`）；
`operation-logs` 支持 `action`（包含匹配，忽略大小写）。

---

## 3. 字段来源（V1.0 已全部填实）

| 归属 | 覆盖注册 | 字段来源 |
|---|---|---|
| B（M01/02/03/07） | R01~R03、R09、R10、R11、R12 | B 的 `契约入出参_B.md`（T-B04，2026-11-28），逐条并入 §6.1 |
| C（M04/05/06/08/09） | R04~R08、R13~R16，以及 E10/E19 | T-C02 真源对照（判定口径，§5.2）+ `compliance/` 代码实测（字段明细，§6.2） |
| A（FR-027 增量） | R17~R20、E32~E35 | `backend/accounts/{models,serializers,views}.py`、`backend/airshow/urls.py`（字段明细 §6.2.3） |

> §6.3 统一状态机口径为 7 状态 / 9 条 ALLOWED，与 `transition.py` 代码一致；
> B 文档第 4 节所列 5 项差异已在第 4 节变更记录逐项处理。

## 4. 变更记录

| 项 | 结论 |
|---|---|
| README 端点表 30 行 vs `urls.py` 16 条注册（V1.0 历史口径） | 30 行是当时 16 条注册（含 `@action` 子动作）的展开，未发现虚构端点；V1.1 增加 E31~E35 与 R17~R20 |
| V0.9 → V1.0 | 并入 B 侧入出参与 C 侧字段明细，状态机统一 7 状态/9 条，全部主表与映射表字段不再留空 |
| 状态码口径 | V0.9 已核对完毕（§5.1）；409 覆盖阻断级冲突、非法状态迁移、重复审核三类 |
| C 真源对照 | V0.9 已并入 §5.2（来源：`真源对照表.md` / T-C02） |
| B 侧入出参 | V1.0 已并入 §6.1（来源：`契约入出参_B.md` / T-B04） |
| 状态口径差异（B 文档 §4-1） | B 催办稿曾写「7 状态 / 10 条」；以代码 `transition.py` 为准统一为 **7 状态 / 9 条 ALLOWED**，A 分支 `a0976dc` 已同口径 |
| 实体命名差异（B 文档 §4-2） | 契约统一用代码类名 `FlightApplication` / `DroneInfo`；需求书 `Application` / `DroneModel` 为设计期命名，`fr-trace.md` 定稿时注明映射 |
| 测试基线（B 文档 §4-3） | G2 单测以合并后基线填写：C 分支实测 59/59（37 基础 + 22 冲突）；B 新增断言见 `applications/tests.py`；前端基线见 D 分支 `前端基线.md` |
| 独立预审几何字段（B 文档 §4-4） | `POST /api/precheck/` 用 `geom`（GeoJSON），`flight_area` 为兼容别名；申请侧用 `flight_area`，二者按端点区分（§6.2） |
| B03 验收命令（B 文档 §4-5） | `manage.py test compliance applications` 与 `verify_reference` 两条均已执行，G2 记录以合并后全量命令为准 |
| **方法登记差异 R13** | 骨架登记 GET/POST/PUT/PATCH/DELETE → 代码实际 GET/PUT/PATCH；`POST /api/settings/` 与 `DELETE /api/settings/{key}/` 均返回 405，已更正 |
| **方法登记差异 R14** | 骨架登记含 DELETE → 代码实际无 DELETE（405），另有 `/{id}/read/`、`/read-all/` 子动作，已更正 |
| **方法登记差异 R16** | 骨架漏列 `/api/terrain-samples/estimate/`（GET/POST），已补充 |
| 附加发现 R13 列表 | `GET /api/settings/` 返回裸数组，不走全局分页；其余列表均用 `count/next/previous/results` |
| FR-026 申请者交互（2026-11-29，V1.0 历史） | 新增 §6.2.1 交互补充条款（选区三入口 / WGS84 口径 / 400ms 防抖实时预检 / 红黄绿展示映射），当时不改主表 16 条与映射 30 行；`fr-trace.md` 同日回填 |
| T-C07 决策（2026-11-29） | A 采纳方案 B：判定维持 75/55/30；`highRiskThreshold` / `mediumRiskThreshold` 标为展示/预留键，见 §6.2 R04/E22；`rules.py` 判定逻辑零改动 |
| **V1.0 → V1.1（2026-11-29）** | 新增 FR-027 申请者自助注册与管理员审核激活：主表 16→20 条（R17~R20），映射 31→35 行（E32~E35）；判定口径、状态机、既有 16 条端点均不变 |
| FR-030 交互补充（2026-12-01） | 申请者门户预审结果移到按钮下方原位展开、表单切视图/刷新保留、宽松预审载荷与显式清空；**不新增端点、不改 §6.2 入出参与判定真源**；`fr-trace.md` 同日回填 |
| **V1.1 → V1.2（2026-12-01，待实施）** | 追加 FR-028 取消申请（`/api/applications/{id}/cancel-hard/`）与 FR-029 审核员管理（`/api/auth/reviewers/` 及 activate/deactivate）两组**规划端点**；沿用现有 7 态状态机，`/cancel/` 软撤销保留并存；B 尚未实现，端点未进 `urls.py`，详见 §7 |
| **V1.2 → V1.3（2026-12-02，待实施）** | 补 §6.2.5 FR-031 多机型动态行（默认 1 行 / 上限 10 行 / 每行机型·架数·操作员·执照编号 / `drone_total` 手填且与行合计一致，前后端校验）与 FR-032 草稿附件（先存草稿再上传、`pilot_license`/`uav_license` 选填仅留档、不映射 M 编码、不参与预审）；**不新增端点** |
| **V1.3 → V1.4（2026-12-04，待实施）** | 定位改为主办方申报辅助工具；补 §6.2.6 自检 WARN 边界与申报包口径；新增 `GET /api/applications/{id}/export-package/` **规划端点**（PDF + 附件目录，附件仍走既有着录接口）；角色与 7 态状态机不变，只改展示文案；附件目录复用既有下载接口；B 尚未实现，端点未进 `urls.py`，详见 §7 |
| **V1.4 → V1.5（2026-12-08，B 已合入）** | B 侧 `feature/cxl-b-backend` 合入 main，原 §7 规划端点落地：主表 20→23 条（R21/R22 审核员管理、R23 常用证件 router），映射 35→41 行（E36~E41）；R11 增加 `cancel-hard` / `export-package` 两个 `@action` 子动作；新增 `pilot_license`/`uav_license` 附件类别、7 个申报要素选填字段与 `deadline_hint`/`jurisdiction_hint` 计算字段（迁移 0006/0007）；`reportlab>=4.2,<5` 入 requirements。**WARN 缺口**：`selfcheck_warnings()` 的 `missing_fields`/`ground_safety_unconfirmed`/`attachment_uploaded` 三条仅函数定义 + 单测直调，未接入任何 API 出口，FR-035/040 仍标待补；判定真源 `rules.py` 既有分支与 75/55/30 / maxFormationCount=1500 零改动 |
| **V1.5 P07 补齐（2026-12-08 晚，B 已合入）** | B 侧 `feature/b-warn-api-exit` 合入 main：申请详情新增 `declaration_hint`/`ground_safety_hint`/`attachment_hint` 三个只读计算字段，把上述三条 WARN 接入 API（11 项测试，文案逐字取自 `rules.selfcheck_warnings()`，WARN/INFO 不产 BLOCK，`rules.py` 零 diff）。非新端点，主表 23 条 / 映射 41 行不变；FR-035/040 转已覆盖，仅 FR-036 前端对照表待 D。门禁 407/407 → **418/418**（后端 223→234） |

---

## 5. V0.9 评审并入（T-A04，2026-11-28）

### 5.1 状态码语义核对（步骤 1 / 2）

| 码 | 语义（统一口径） | 覆盖场景 / 证据 |
|---|---|---|
| 200 | 读操作与幂等动作成功 | GET 列表/详情、`submit`、各 `@action` |
| 201 | 新建资源成功 | 草稿创建、附件上传（E16）、配置/材料/地形新增 |
| 400 | 请求体校验失败 | 缺 `opinion`（approve/reject/附条件/退回）、非法时间、几何格式错误（实测：缺 organizer → 400「组织单位至少 2 个字符」） |
| 401 | 未认证 / token 失效 | 全部需登录端点 |
| 403 | 已认证无权限 | 非审核员写、非本人操作 |
| 404 | 资源不存在 | `{id}` 未命中 |
| 409 | 业务状态/规则冲突，不落库 | ①阻断级合规/冲突（CMP-*、C-01/02/05）；②非法状态迁移；③重复审核。**实测**见下 |

**409 detail 实测**（步骤 2，curl 提交命中禁飞区的载荷到 `POST /api/precheck/`）：
- 载荷：`geom` 用 GeoJSON Polygon（字段是 `geom` 或 `flight_area`，后者须为 GeoJSON 对象；传 WKT 字符串会 500）、
  必填 `organizer` / `title` / `start_time` / `end_time`。
- 返回：`overallLevel=BLOCK`、`hasBlock=true`、`hasWarn=true`、`findings` 6 条。
- 阻断级 finding 结构（判定明细，即 409 响应体的 detail 依据）：
  `{"ruleId":"CMP-ZONE-002","category":"zone","level":"BLOCK","title":"申请区域涉及禁飞空域",
  "legalBasis":"无人驾驶航空器飞行管理暂行条例·管制空域","advice":"禁止在「演示机场净空保护区」内开展表演活动。",
  "evidence":{"zoneCode":"NF-0001","zoneName":"演示机场净空保护区"}}`
- 结论：409 的 detail 内含 `ruleId` + `evidence` 判定明细，**符合任务卡预期**「返回含 C-01 等判定明细」的语义
  （合规侧为 `CMP-ZONE-002`，空间冲突侧为 `C-01~C-08`，同一 detail 结构）。

### 5.2 C 侧判定真源并入（来源：T-C02 `真源对照表.md`）

| 核对项 | 结论 | 契约影响端点 |
|---|---|---|
| CMP-* 合规判定唯一真源 | `backend/compliance/rules.py` 的 `precheck()`，无第二套入口 | E19 / E23 / E11（提交）出参判定明细 |
| 空间冲突判定真源 | `backend/applications/services/conflict.py` 的 `check_conflicts()`（C-01~C-08） | E10 conflicts / E11 submit 409 detail |
| 旧 `applications/services/precheck.py:run()` | 仍存在但无调用方，未进主流程；按红线不删不改 | 无（历史遗留，不影响契约） |
| `/api/rules/` 含 `textGap` | 成立（中文文案缺口以 `REFERENCE_TEXT_GAP` 标注，不冒充原文） | E22 出参含 `textGap` 字段 |
| 规则目录条数 | 16 条（CMP-ZONE-001 ~ CMP-UAV-001） | E22 出参 ruleCatalog |
| 运行时配置覆盖链 | `RuntimeSetting` → `runtime_config()` → `build_context()` → `rules.precheck()` 正常 | E27 配置覆盖影响 E19/E23 判定 |
| 阈值 | `DEFAULT_CONFIG` 12 键，以代码为准（如 highRiskThreshold=70、mediumRiskThreshold=45、materialLimitMb=20） | E22 / E27 |

---

## 6. V1.0 字段明细并入（T-A04 收尾，2026-11-28）

### 6.1 B 侧（M01/02/03/07，来源 `契约入出参_B.md` / T-B04）

**通用口径**：除 R01/R02 外全部 `Authorization: Bearer <access_token>`；access 2h / refresh 7d；
分页 `PAGE_SIZE=20`，顶层 `count`/`next`/`previous`/`results`；几何入参为 WGS84 / EPSG:4326 GeoJSON
（`Polygon` 在期望 `MultiPolygon` 时自动包装，支持 `Feature` 包裹与 JSON 字符串，出参为 GeoJSON dict）；
`USE_TZ=True` 库内 UTC；状态只能经 `transition.transition()` 在 `transaction.atomic()` + advisory lock 内变更。

- **R01 / E01**：入 `username`,`password`；出 200 `{access,refresh}`；错 400 缺字段、401 账密错。
- **R02 / E02**：入 `refresh`；出 200 `{access}`；错 400 缺字段、401 无效/过期。
- **R03 / E03**：无请求体；出 200 `id`,`username`,`real_name`,`role`,`role_display`,`user_type`,`user_type_display`,`org_name`,`phone`,`is_reviewer`,`is_admin`,`is_staff`,`date_joined`（只读）；错 401。
- **R09 / E04~E05**：读登录 / 写审核员；query `is_active`,`zone_type`（六值 `free`/`performance`/`restricted`/`controlled`/`temporary`/`no_fly`），默认按 `code` 升序。POST 必填 `code`(≤32,唯一),`name`(≤100),`max_altitude_m`,`boundary`；选填 `zone_type`(默认 free),`min_altitude_m`(0),`strictness`(0~5),`capacity`(2),`effective_from/to`,`rule_text`,`source`,`color`,`version`,`is_active`,`description`。出参加 `id`,`zone_type_display`,`reference_zone_type`,`created_at`,`updated_at`；DELETE 204。副作用写 `audit.OperationLog`。错 400 几何非法/类型不符/`code` 重复、401/403/404。
- **R10 / E06~E07**：同 R09 权限；query `category`（`airport`/`military`/`government`/`crowd`/`other`），默认按 `id` 升序。POST 必填 `name`,`category`,`boundary`；选填 `buffer_m`(0),`effective_from/to`,`legal_basis`,`is_active`,`remark`。出参加 `id`,`category_display`,`effective_now`；DELETE 204。错 400 几何非法/枚举非法、401/403/404。
- **R11 基础 CRUD / E08~E09**：列表 query `status`,`purpose`,`start_from`,`start_to`,`ordering`；申请者只见本人，审核员/管理员见全部。POST 必填 `title`,`purpose`,`start_time`,`end_time`(晚于 start),`max_altitude_m`(>0)，且须有 `flight_area`（GeoJSON）**或** `center_point`(Point)+`radius_m`(>0)；选填 `description`,`zone`,`radius_m`,`drone_total`,`is_night`,`expected_audience`,`organizer`(≤200),`activity_type`,起降点/中心点坐标,`alt_lower_m`,`takeoff_ground_elevation`,`terrain_elevation`,`max_takeoff_weight_kg`,`max_speed_ms`,`notes`,`drones`[]。只读字段（传入无效）：`id`,`application_no`,`applicant`,`status`,`conflict_*`,`risk_*`,`alt_lower_agl`,`alt_upper_agl`,`uav_category`,`materials_json`,`precheck_json`,`approval_route_json`,`filing_no`,`decision_note`,`reviewer*`,`submitted_at`,`decided_at`,`created_at`/`updated_at`,`attachments`,`reviews`。出参含 `applicant_info`,`zone_info`,`status_display`,`purpose_display`,`risk_level_display`,`drones`,`attachments`,`reviews`。PUT/PATCH 仅草稿（改删非草稿 409）。提交阶段活动名称/组织单位不足 2 字符 → 400（错误挂 `flight_area`）。
- **E10 / E19**：归 C，见 §6.2。
- **E11 submit**：无请求体；`transaction.atomic()` + advisory lock（`8_000_000 + pk`）→ 重跑 C-01~C-08 与 CMP-* → 写快照 → 全局锁 `7_000_001` 生成 `FA+yyyyMMdd+4位流水` → `transition("submit")`。出 200 完整对象（`submitted`，编号已生成）；错 409 阻断级冲突（保持 `draft` 且编号为空）/ 非草稿重复提交。
- **E12/E13/E20/E21 四决定**：`approve`/`reject`/`return` 必填 `opinion`（非空字符串），`approve-with-conditions` 另需 `conditions`（字符串或字符串数组→`conditions_json`）；权限审核员/管理员；advisory lock → 写 `decision_note`/`reviewer`/`reviewer_name` → 附条件写 `conditions_json` → 批复/附条件批复生成 `filing_no` → `transition()` 落 `ReviewRecord` → `log_action()` → 站内通知。出 200 完整对象（`reviews` 含本次）；错 400 空 `opinion`、403 非审核员、409 非 `submitted` 或重复审核。
- **E14/E15**：无请求体；`revise` 仅 `rejected`/`returned` 可用回到 `draft`；错 401/403 非本人、404、409 非法迁移。
- **E16 附件**：multipart `file` 必填（≤10MB）、`category` 选填（`plan`/`license`/`insurance`/`other`，默认 other）；仅草稿本人；出 201 `{id,category,category_display,url,original_name,size_bytes,mime_type,sha256,uploaded_at}`——`file` 为 write_only 不再回显对象直链，`url` 指向 E31 下载端点（B-R01，与 material 同口径）；错 400 缺文件/超限/枚举非法、409 非草稿；副作用写 `application.attachment` 日志。
- **E31 附件下载**：`GET /api/applications/{id}/attachments/{attachmentId}/download/`，路径参数 `id`=申请单、`attachmentId`=附件；权限本人或审核员，越权/跨申请均 404（避免枚举）、匿名 401；出文件二进制流（`Content-Disposition: attachment`）+ 响应头 `X-File-Sha256`（与落库 `sha256` 一致，`local`/`s3` 双模式同口径）；错 401 / 404。
- **E17 审核队列**：无请求体；仅 `status=submitted`，按 `submitted_at` 升序分页；错 401/403。
- **R12 / E18**：审核员；query `action`（包含匹配，忽略大小写），按 `created_at` 倒序分页；出字段 `id`,`actor`,`actor_name`,`action`,`target_type`,`target_id`,`detail`,`ip`,`created_at`；只读，无写接口。

### 6.2 C 侧（M04/05/06/08/09，来源 T-C02 + `compliance/` 代码实测）

- **R04 / E22 `GET /api/rules/`**：无请求体；出 `version`,`config`（12 键，含 `timeSlotMinutes`,`slotSoftLockMinutes`,`timeSafetyBufferMinutes`,`verticalSafetyBufferMeters`,`legalLeadHours`,`legalCutoffHour`,`recommendedLeadWorkingDays`,`highRiskThreshold`,`mediumRiskThreshold`,`maxFormationCount`,`maxAudience`,`materialLimitMb`）,`materials`（9 项 `{code,name,level}`）,`riskWeights`{scale,audience,altitude,night,sensitivity},`strictness`,`zoneLabels`,`legacyZoneTypeMap`,`ruleCatalog`（16 项 `{ruleId,category,title}`）,`textGap`；错 401。**T-C07 方案 B（A 决策 2026-11-29）**：`highRiskThreshold` / `mediumRiskThreshold` 为**展示/预留键**，当前不参与风险分级；分级维持 `risk_score()` 的 `CRITICAL ≥75 / HIGH ≥55 / MEDIUM ≥30`。
- **R05 / E23 `POST /api/precheck/`**：JSON 对象（或包在 `payload` 键下）；**必填** `organizer`/`organization`(≥2 字符)、`title`/`activityName`(≥2 字符)、`startTime`/`start_time`、`endTime`/`end_time`；选填 `geom`（GeoJSON Polygon/MultiPolygon，兼容 `flight_area`；缺省按 `centerLng`/`centerLat`+`widthLng`/`heightLat` 生成矩形）,`centerLng/Lat`,`altLower/altUpper`,`takeoffGroundElevation`,`terrainElevation`,`formationCount`,`expectedAudience`,`isNight`,`takeoffLng/Lat`,`uavCategory`,`maxTakeoffWeightKg`,`maxSpeedMs`,`materials[]`,`notes`。出参 `normalized`,`computed`{center,areaM2,height,altitudeRange,strictestZone,strictness,takeoffZones,areaZones,allZones,inferredCategory,effectiveCategory,legalDeadline,leadHours,hoursToDeadline},`risk`{score,level,levelName,factors},`route`{slaWorkingDays,countersignDepts,needOnsiteInspection,pathName},`findings`[{ruleId,category,level,title,legalBasis,advice,evidence}],`checklist`,`overallLevel`(BLOCK/WARN/PASS),`hasBlock`,`hasWarn`,`ruleVersion`,`elapsedMs`,`slot`{capacity,occupied,available,blocked,conflicts[]}；错 400 非 JSON/字段校验，401。
- **R06 / E24 `GET /api/dashboard/`**：无入参（非 reviewer 仅本人数据）；出 `generatedAt`,`kpis`{total,pending,approved,returned,highRisk,averageRisk,upcoming7d,zones,noFlyZones,unreadNotifications,materials,terrainSamples},`statusDistribution`,`riskDistribution`,`upcoming`[{id,title,applicationNo,startTime,status,riskLevel,riskScore}],`approvalRate`；错 401。
- **R07 / E25 `GET /api/analytics/`**：无入参；出 `trend`[{date,count}],`riskDistribution`,`airspaceUtilization`[{code,name,used,capacity,percent,color}]（**FR-021 独立断言点**，见 C 分支 `verify_reference.py:176`）,`heatmap`[{date,cells}],`generatedAt`；错 401。
- **R08 / E26 `GET /api/command-center/`**：无入参；出 `generatedAt`,`kpis`,`riskDistribution`,`analytics`（同 R07 全字段）,`markers`[{id,title,applicationNo,lng,lat,status,riskLevel,riskScore,startTime}],`flights`（=dashboard.upcoming）,`tasks`（最多 12 条 `submitted`）；错 401。
- **R13 / E27 `/api/settings/`**：GET list 返回**裸数组**（不走分页）[{key,value_json}]；GET `/{key}/` 返回 `{key,value_json}`（不存在 key → 200 空 `{}`，`runtime` → `DEFAULT_CONFIG`）；PUT/PATCH `/{key}/`：路径 `key` 仅允许 `runtime`，`value_json`（dict，键须 ∈ `DEFAULT_CONFIG`）或整个请求体作配置；出 `{key,value_json,updated_at,updated_by}`。**POST /api/settings/ 与 DELETE /api/settings/{key}/ 均为 405**；错 400（value_json 非 dict/未知配置项/key≠runtime）、401、403、405。
- **R14 / E28 `/api/notifications/`**：GET list query `page`,`page_size` → 分页对象[{id,user,title,content,level,read_at,is_read,created_at}]；POST 必填 `title`,`content`，选填 `level`(INFO/SUCCESS/WARN/ERROR，默认 INFO)，仅 reviewer 可建；PATCH `/{id}/` 部分字段；`POST /{id}/read/`、`POST /read-all/` 无入参（后者出 `{updated:int}`）；**DELETE 为 405**；错 400/401/403/404/405。
- **R15 / E29 `/api/materials/`**：GET list query `page`,`page_size`（非 reviewer 仅本人）→ 分页对象[{id,code,material_name,material_level,original_name,url,mime_type,size_bytes,sha256,created_at}]（`file` write_only）；POST multipart 必填 `file`（≤ `materialLimitMb`，默认 20MB）、`code`(M01~M09)，出 201 单条；DELETE `/{id}/` → 204；错 400 缺文件/超限/code 非法、401、404。
- **R16 / E30 `/api/terrain-samples/`**：GET list query `page`,`page_size` → 分页对象[{id,name,lng,lat,elevation_m,source,created_at}]；POST 必填 `lng`,`lat`,`elevation_m`，选填 `name`,`source`（写需 reviewer）→ 201；DELETE `/{id}/`（reviewer）→ 204；`GET|POST /estimate/` 必填 `lng`,`lat`(float) → `{lng,lat,elevationM,source,samples,nearest?}`（无样本时 `elevationM=0.0`,`source="DEFAULT"`,`samples=0`）；错 400/401/403/404。
- **E10 `GET /api/applications/{id}/conflicts/`**：路径 `id`（按权限过滤），无 query；出 `level`("none"/"warning"/"blocking"),`blocked`,`checked_at`(ISO/null),`items`[{code:C-01~C-08,level,message,ref_type:`nofly_zone`/`application`/`airspace_zone`,ref_id,ref_name}],`rule_version`("v1")；错 400 缺 `flight_area`、401、404。
- **E19 `GET /api/applications/{id}/precheck/`**：路径 `id`；出 E10 全部字段 + `normalized`,`computed`,`risk`,`route`,`findings`,`checklist`,`overallLevel`,`hasBlock`,`hasWarn`,`ruleVersion`,`elapsedMs`,`slot`,`applicationId`,`applicationNo`,`spatialConflict`；兼容别名 `level`(pass/warning/blocking),`blocked`,`checked_at`,`rule_version`,`materials`(=checklist),`recommendation`{sla_working_days,...},`conflict`(=spatialConflict)；错 400/401/404。

### 6.2.1 FR-026 申请者选区交互（V1.0 补充，2026-11-29）

本小节为 V1.0 交互层补充条款，**当时不改主表 16 条、端点映射 30 行（B-R01 新增 E31 后为 31 行），也未改 §6.2 各端点的入出参定义**；V1.1 新增的 R17~R20 / E32~E35 见 §6.2.3。

- **入口**：申请者服务门户 `/applicant.html` 的「新建申请」面板提供三种选区入口——默认矩形环、画板逐点绘制（单击加点 / 双击结束）、粘贴 GeoJSON 顶点环；可叠加参考图层（空域分区、禁飞区）辅助定位。内部工作台的区域登记画板（FR-026 原范围）保持不变。
- **坐标口径**：提交给后端的 `geom` 一律为 WGS84 / EPSG:4326 的 Polygon/MultiPolygon；高德模式下选区坐标先经 GCJ-02 → WGS84 转换，无 Key 时降级为自绘经纬度坐标画板（grid），不加载外部底图。
- **实时提示链路**：选区几何或表单变化后 400ms 防抖调用 **R05 / E23 `POST /api/precheck/`**；前端 `normalizeComplianceResult()` 读取 `overallLevel` 与 `findings[].level`（`PASS` / `WARN` / `BLOCK`），映射为绿/黄/红提示。判定唯一真源是 `backend/compliance/rules.py`，前端只做归一化与展示，不复制任何 CMP 规则。
- **边界**：`POST /api/precheck/` 按设计不返回 `spatialConflict`（仅 E19 申请级预检返回），绘制中不使用该字段；`slot.conflicts` 无 `level`/`advice`，不对容量临近显示黄色，也不以 `slot.blocked` 标色（用户 2026-11-28 确认）。实时提示全程不落库、不改变申请状态。
- **验收**：`verify:live-check`（6/6，ZONE-A 合法 / 越界 CMP-ZONE-001 / 禁飞区 CMP-ZONE-002 / 清空隐藏）、`verify:console`（18/18）、`verify:portals`（10/10）、`npm test`（51/51）。详见 `fr-trace.md` 的 FR-026 行与 `地图选区改造/01_D_实时提示完成记录.md`。

### 6.2.2 B2-04 外部对接预留（V1.0 补充，2026-11-29）

公安报备（M09）与跨区会签目前只输出 `checklist` / `route.countersignDepts` 等规则建议，**未实现真实政务对接、不新增端点**。字段映射与扩展位见 `output/四人开发/B2-04_外部对接预留方案.md`；本补充条款不改 V1.0 主表 16 条与映射 31 行，不改判定真源 `backend/compliance/rules.py` 与 7 状态 / 9 条迁移；`filing_no` 仅为本项目内部备案编号，不代表外部报备回执。

### 6.2.3 FR-027 申请者注册与管理员审核激活（V1.1 增量，2026-11-29）

- **范围**：仅申请者自助注册；角色固定 `applicant`、主体类型限 `personal` / `organization`。审核人员 / 管理员仍由 `seed_demo` / Django 后台创建，公开注册不能提权。
- **最小字段（R17 / E32）**：`username`（唯一）、`password`（≥8 位，写库前 `set_password`）、`real_name`、`user_type`；`user_type=organization` 时 `org_name` 必填，个人类型强制清空 `org_name`。不采集手机号 / 信用代码 / 邮箱，不接验证码服务。
- **激活口径**：新账号 `is_active=False`、`registration_status=pending`，不返回 JWT；登录 401 时前端调用 R18 / E33 查询状态，展示「待审核」或「已驳回」。管理员经 R19 / E34 查看列表，R20 / E35 执行 `approve`（`is_active=True`、状态 `approved`）或 `reject`（保持停用、状态 `rejected`、可带 `reason`）。审核员调用 R19/R20 返回 403。
- **通知**：注册成功时向全部在册管理员写入 WARN 通知；审核完成后向申请者写入 SUCCESS / WARN 通知，走 FR-015 既有站内通知，不新增通知模型。
- **数据兼容**：`accounts.User.registration_status` 默认 `approved`，迁移 `accounts/0002_user_registration_status.py` 保证历史账号与 seed 账号无需逐条改写；不改变 FR-001 JWT 与 FR-002 角色判定。
- **验收**：`test accounts`（7/7）、`test compliance applications`（回归）、`verify:portals`、`verify:console` 与后台 HTTP 实测；前端注册表单 / 状态提示 / 管理员审核卡片均有可视落点。

### 6.2.4 FR-030 预审结果与表单修复（V1.1 交互补充，2026-12-01）

本补充为申请者门户交互层条款，**不新增接口**：预审仍调用 R05 / E23 `POST /api/precheck/`，入出参与 §6.2 完全一致；判定唯一真源仍是 `backend/compliance/rules.py`。

- **结果展示**：新建申请表单内，`apFormResult` 从表单底部移到「先做合规预检」按钮正下方；点击后自动滚动定位并以 `.ap-result-flash` 高亮 1.2 秒。状态栏成功/错误文案锁定 8 秒，地图就绪提示在锁定期内只写 `apMapStatus`，不覆盖预审结论。
- **表单保留**：切换「我的申请 / 新建申请 / 合规预检」不再 `resetForm()`；表单与选区变更 200ms 防抖写入 `sessionStorage['das.applicant.form.v1']`，登录进入时优先 `restoreFormCache()`；编辑既有草稿时不写缓存，避免覆盖服务端数据；保存草稿或提交成功后 `clearFormCache()`；新增「清空表单」按钮，显式清空表单与选区。
- **预审门槛**：预审走 `collectFormLoose()`，必填缺失时用合法占位（标题「未命名表演项目」、架数/高度兜底，无机型时 `drones` 可为空），只让几何与时段规则真正生效；保存草稿与提交仍走严格 `collectForm()`，提交不受预审 WARN 限制，BLOCK 仍按既有 409 语义处理。
- **验收**：`npm test` 61/61（其中 FR-030 6 项）、`npm run verify:precheck-form` 8/8（补充回归，不计入 14 条门禁）、`verify:live-check` 6/6、`verify:console` 20/20、`npm run build` 双入口成功。详见 `fr-trace.md` FR-030 行与 `output/四人开发/取消申请与审核员管理_任务书_20261201/`。

### 6.2.5 FR-031/032 多机型与草稿附件（V1.3 交互补充，2026-12-02；待实施）

本补充为**交互与字段口径条款，不新增端点**，预审仍走 R05 / E23 `POST /api/precheck/`，判定真源仍是 `backend/compliance/rules.py`。状态：**B/D 尚未实施**，以下为任务书冻结口径。

- **多机型动态行**：申请表单「03 · 机型与操作员」由固定单行改为动态行，默认 1 行、上限 10 行；每行独立填写机型 / 架数 / 操作员 / 执照编号（执照编号选填）。`DroneInfo` 子表与 `drones[]` 序列化已支持多行，通常无需模型迁移。
- **总架数**：保留手填 `drone_total`，**不自动汇总**；保存草稿与提交时前后端均校验 `drone_total == sum(drones[].quantity)`，不一致返回 400；前端实时显示行合计。
- **草稿附件**：先保存草稿取得 application id 后才解锁上传区；复用既有 `POST /api/applications/{id}/attachments/`，不新增批量上传端点；仅 draft 态可上传/管理，提交后只读。
- **附件类别**：新增 `pilot_license`（飞行员资格证）、`uav_license`（无人机许可证/适航证明）两个 `Attachment.Category` choices（仅 choices 变更，需生成迁移但无表结构变更）；不追加 M 编码映射，不改 `ATTACHMENT_TO_MATERIAL` 与 `rules.py`。
- **边界**：附件全部选填、仅留档、不参与合规预审；上传后仍可能提示 M02/M03 缺失，属预期行为。上传不得改变既有预审结论展示，前端不得因上传重跑或改写结论。

### 6.2.6 主办方申报辅助工具定位与自检边界（V1.4 增量，2026-12-04；V1.5 部分落地）

- **定位**：系统是主办方申报辅助工具——帮助准备材料、合规自检、进度跟踪与导出申报包；**不审批、不出具许可、不代替 UOM 与公安机关判断**。上一版「官方审批模拟平台」分析已归档为方案对比稿，不作为实施依据。
- **展示文案**：审核人员 → 内部预审员、批复 → 预审通过/建议提交、驳回 → 退回补正、`filing_no` → 申报编号；reviewer/admin 权限模型与 7 状态 / 9 条迁移及 `transition()` 守卫均不变，仅改展示层文案。
- **2026-12-07 落地状态（FR-033）**：D 分支 `feature/d-fr030-positioning` 已合入 main：双门户首屏 `.tool-disclaimer`、角色显示名（内部预审员 / 系统管理员）、状态与编号展示名（待预审 / 预审通过 / 退回补正 / 申报编号）已全量切换，`tests/positioning.test.js` 3 项源码断言锁定；`roles.js` 权限判断与状态机零改动。D 实际声明文案与 C 会签表所列定稿文案存在措辞差异，二者均符合 K-22，A 保留 D 实现并要求 C 对该项补签；PDF 页脚仍按 C 定稿「辅助工具，不产生行政许可；正式审批以官方渠道为准」逐字执行。
- **自检 WARN 边界**：申报要素、申报时限、申报路径、地面安全均为 WARN 提示，允许缺项/缺件提交；不新增 BLOCK 规则，不改 75/55/30 阈值，`backend/compliance/rules.py` 既有判定分支零改动，只追加 WARN 文案。
- **材料清单联动**：只做可视化对照；上传附件或勾选「已线下确认」不得改变既有预审结论，也不得将附件展示为「材料已核验」。
- **证件复用**：轻量「常用证件信息」表（证号 / 有效期 / 归属对象 / 备注），申请填报时可引用并回填文本；不做完整资质台账、不做绑定校验、到期不阻断提交。
- **申报包**：采用「PDF + 附件目录」，不打包 ZIP。PDF 含辅助工具声明、申请信息、自检结果、材料清单、附件索引（文件名 + SHA-256），页脚须含「辅助工具，不产生行政许可」；附件文件仍走既有下载端点，前端展示附件目录表。新增端点见 §7.P01。
- **2026-12-08 落地状态（B 侧 V1.5）**：`export-package/` 已返回 PDF（5 项测试）；申报要素 7 字段、`pilot_license`/`uav_license` 附件类别、证件 CRUD owner 隔离、`deadline_hint`/`jurisdiction_hint` 计算字段均已落地（迁移 0006/0007，9 项测试）。
- **2026-12-08 晚 P07 补齐**：申请详情 `GET /api/applications/{id}/` 新增 `declaration_hint` / `ground_safety_hint` / `attachment_hint` 三个只读计算字段，把 `selfcheck_warnings()` 的 `missing_fields` / `ground_safety_unconfirmed` / `attachment_uploaded` 三条文案接入 API 出口（11 项测试，文案逐字取自规则真源、WARN/INFO 不产 BLOCK、`rules.py` 零 diff）。FR-035/040 据此转「已覆盖」。主表 23 条 / 映射 41 行不变（既有端点出参字段扩展，非新端点）。
- **仍未闭合**：FR-036 前端材料清单可视化对照表属 D；D 前端自检区应直接读上述字段渲染，不复制文案；PDF 页脚按 C 定稿逐字执行，D 前端下载按钮待联调。

### 6.3 状态机与权限口径（7 状态 / 9 条 ALLOWED）

**7 个状态**（`FlightApplication.Status`）：`draft`、`submitted`、`approved`、`rejected`、`returned`、`cancelled`、`expired`。
**9 条迁移**（唯一授权定义处 `backend/applications/services/transition.py` 的 `ALLOWED`）：

| # | 当前状态 | 动作 | 目标状态 | 角色 |
|---|---|---|---|---|
| 1 | draft | submit | submitted | applicant |
| 2 | submitted | approve | approved | reviewer |
| 3 | submitted | conditional | approved | reviewer |
| 4 | submitted | reject | rejected | reviewer |
| 5 | submitted | return | returned | reviewer |
| 6 | submitted | cancel | cancelled | applicant |
| 7 | rejected | revise | draft | applicant |
| 8 | returned | revise | draft | applicant |
| 9 | approved | expire | expired | system |

- 审核意见必填在 `transition()` 内校验（`action in REVIEW_ACTION and not opinion.strip()`），视图 `_decide()` 也做前置校验，二者不冲突。
- `expire` 由系统触发，当前无对外 HTTP 端点，不计入 30 行端点映射。
- 非法迁移一律 409（不落库），禁止 `queryset.update(status=...)`；提交/审核在 `transaction.atomic()` + advisory lock 内。

### 6.4 字段并入完成自检

| 检查项 | 结果 |
|---|---|
| 主表 16 条入参/出参 | 全部填实（摘要列 + §6 明细），无空栏 |
| 端点映射 30 行入参/出参 | 全部填实，无空栏 |
| B 侧 R01~R03、R09~R12 与 E01~E09/E11~E18/E20~E21 | 已按 `契约入出参_B.md` 逐条并入，无 TODO(B) |
| C 侧 R04~R08、R13~R16 与 E10/E19/E22~E30 | 已按 T-C02 + 代码实测逐条并入，无 TODO(C) |
| 状态机口径 | 7 状态/9 条，与 `transition.py` 及 A 分支 `a0976dc` 一致 |
| 方法登记差异 | R13/R14/R16 三处已更正，详见第 4 节 |
| 版本 | V1.5；主表 **23 条** / 映射 **41 行**（`urls.py` 实测，B 侧已合入）；§7 为历史冻结口径与缺口追踪 |
| V1.2~V1.5 端点落地 | 原 §7 六项规划口径中，cancel-hard、reviewers 三组、export-package、`drone_total` 校验均已实现并迁入主表（R11 子动作 / R21~R23 / E36~E41）；P07 WARN 三条经 B 侧 `feature/b-warn-api-exit` 补齐为申请详情出参字段（非新端点，主表行数不变），见 §7 P07 |
| 12-04 定位与 WARN 边界 | §6.2.6 已冻结；`rules.py` 既有分支与 75/55/30 / maxFormationCount=1500 阈值零改动（git diff 仅追加 `selfcheck_warnings()` 纯文案函数）；5 条 WARN 现全部接入申请详情只读计算字段（P07 + 既有两条），全部 WARN/INFO 不产 BLOCK |

---

## 7. 规划端点落地追踪（V1.2~V1.4 冻结口径 · V1.5 迁移状态）

> 本节保留 V1.2~V1.4 的冻结字段口径作为历史追踪。B 侧 `feature/cxl-b-backend` 已实现 P01~P06 的代码落点并合入 main，A 已在 V1.5 将它们迁入第 1/2 节主表（23 条 / 41 行）。
> **WARN 出口状态（2026-12-08 晚已闭合）**：§6.2.6 的 5 条 WARN 文案现全部接入申请详情 `GET /api/applications/{id}/` 的只读计算字段——`deadline_near` / `path_name` → `deadline_hint` / `jurisdiction_hint`；`missing_fields` / `ground_safety_unconfirmed` / `attachment_uploaded` → `declaration_hint` / `ground_safety_hint` / `attachment_hint`（B 侧 P07，11 项测试）。`rules.py` 既有判定分支与阈值零 diff，全部 WARN/INFO 不产 BLOCK。前端自检区展示仍属 D；FR-036 材料清单对照表是唯一未闭合 FR。

| # | Method / Path | 规划权限 | 入参 | 成功出参 | 错误码 | V1.5 状态 |
|---|---|---|---|---|---|---|
| P01 | `GET /api/applications/{id}/export-package/` | 本人或管理员 | 无（路径 id） | `application/pdf`；PDF 含辅助工具声明 / 申请信息 / 自检结果 / 材料清单 / 附件索引（文件名 + SHA-256）；页脚「辅助工具，不产生行政许可」 | 400 / 401 / 403 / 404 | ✅ 已落地 → R11 子动作 / E41 |
| P02 | `POST /api/applications/{id}/cancel-hard/` | 本人或管理员；reviewer 403 | `cancel_reason`（必填，strip 后非空，≤200） | `detail` / `id` / `application_no` / `status_before` / `cancelled_at` | 400 / 401 / 403 / 404 | ✅ 已落地 → R11 子动作 / E36 |
| P03 | `GET /api/auth/reviewers/` | 管理员 | 无 | 审核员数组（`password` 不出参） | 401 / 403 | ✅ 已落地 → R21 / E37 |
| P04 | `POST /api/auth/reviewers/` | 管理员 | `username` / `password` / `real_name`（最小字段） | `id` / `username` / `real_name` / `role=reviewer` / `is_active=true` / `registration_status=approved` | 400 / 401 / 403 | ✅ 已落地 → R21 / E38 |
| P05 | `POST /api/auth/reviewers/{id}/activate/`、`POST /api/auth/reviewers/{id}/deactivate/` | 管理员 | 无 | `detail` / `id` / `is_active` | 401 / 403 / 404 | ✅ 已落地 → R22 / E39（实际 URL 为 `{id}/{action}/`） |
| P06 | `drone_total` 一致性校验（复用既有申请端点，非新端点） | 申请者/管理员 | `drone_total` 与 `drones[].quantity` | 不一致 400；一致则正常保存/提交 | 400 / 401 / 403 / 409 | ✅ 已落地 → R11 serializer（6 项测试） |
| P07 | WARN 文案三条（缺项 / 地面安全 / 附件留档） | 申请详情读取者（本人/审核员/管理员，随既有详情端点权限） | 无（只读实例推导） | `declaration_hint` / `ground_safety_hint` / `attachment_hint`，每条 `{code, level, message, ...extra}`；未触发时 `level=INFO` / `code=null` + 中性文案；全部 WARN/INFO 不产 BLOCK | 随既有详情端点 400/401/403/404 | ✅ 已落地（非新端点，为 R11 详情出参字段扩展）：Serializer 三个 `SerializerMethodField`（+47 行），11 项测试，`rules.py` 零 diff → FR-035/040 转已覆盖；D 前端自检区待联调 |

**P02 留痕与通知约束**：硬删除前写独立 `audit.OperationLog`（`action=application.cancel_hard`，`detail` 含 `cancel_reason` / `status_before` / `application_no` / `title` / `attachments[{id,original_name,sha256}]` / `operator_role` / `operator_username`，actor `SET_NULL`）；本人取消通知全体管理员与审核人员，管理员代取消通知申请者本人 + 全体管理员，level=WARN；全程 `transaction.atomic()` + advisory lock；既有 `/cancel/` 软撤销保留并存，按钮分别标注「撤销申请」与「取消申请（删除）」。

**P01 依赖**：后端缺 PDF 依赖时在 `requirements.txt` 增 `reportlab`；附件目录数据复用既有附件接口与下载端点，不新增 ZIP 打包。
