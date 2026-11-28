# 接口契约（内部执行 · V0.9 部分评审）

> T-A02 骨架 + T-A04 部分评审产出。输入：`backend/airshow/urls.py`、README「REST 接口」端点表、
> `00_阶段计划与红线.md`、C 的 `真源对照表.md`（T-C02）。
> 逐条登记 method / path / 权限 / 成功码 / 错误码。**入参、出参仍为 TODO(B)/TODO(C)**：
> C 侧（M04/05/06/08/09）判定口径已由 T-C02 真源对照表确认并入第 5 节；B 侧（M01/02/03/07）
> 的 T-B04 尚未交付，相关入出参待补，这是 G2 的阻塞项，详见「契约变更记录.md」。
> 口径：以 `urls.py` 注册数为准（3 auth + 5 APIView + 8 router = 16 条），另附 README 30 行端点映射，二者不冲突、无虚构端点。
>
> 版本沿革：V0.1（T-A02 骨架）→ V0.9（T-A04 部分评审，并入 C 真源对照、状态码语义核对、409 detail 实测）；
> V1.0 待 B 交 T-B04、G4 通过后由 T-A08 定稿。

---

## 1. 主表：urls.py 注册清单（16 条）

| # | 注册类型 | View / ViewSet | Method | Path | 权限 | 成功码 | 错误码 | 入参 | 出参 |
|---|---|---|---|---|---|---|---|---|---|
| R01 | auth path | TokenObtainPairView | POST | `/api/auth/token/` | 公开 | 200 | 400 / 401 | TODO(B) | TODO(B) |
| R02 | auth path | TokenRefreshView | POST | `/api/auth/token/refresh/` | 公开 | 200 | 401 | TODO(B) | TODO(B) |
| R03 | auth path | MeView | GET | `/api/auth/me/` | 登录 | 200 | 401 | TODO(B) | TODO(B) |
| R04 | APIView | RulesMetadataView | GET | `/api/rules/` | 登录 | 200 | 401 | TODO(C) | TODO(C) |
| R05 | APIView | PrecheckView | POST | `/api/precheck/` | 登录 | 200 | 400 / 401 | TODO(C) | TODO(C) |
| R06 | APIView | DashboardView | GET | `/api/dashboard/` | 登录 | 200 | 401 | TODO(C) | TODO(C) |
| R07 | APIView | AnalyticsView | GET | `/api/analytics/` | 登录 | 200 | 401 | TODO(C) | TODO(C) |
| R08 | APIView | CommandCenterView | GET | `/api/command-center/` | 登录 | 200 | 401 | TODO(C) | TODO(C) |
| R09 | router | AirspaceZoneViewSet | GET / POST | `/api/zones/`、`/api/zones/{id}/` | 读登录；写审核员 | 200 / 201 / 204 | 400 / 401 / 403 / 404 | TODO(B) | TODO(B) |
| R10 | router | NoFlyZoneViewSet | GET / POST / PUT / PATCH / DELETE | `/api/no-fly-zones/`、`/api/no-fly-zones/{id}/` | 读登录；写审核员 | 200 / 201 / 204 | 400 / 401 / 403 / 404 | TODO(B) | TODO(B) |
| R11 | router | FlightApplicationViewSet | GET / POST / PUT / PATCH / DELETE + actions | `/api/applications/`、`/api/applications/{id}/` 及其子动作 | 登录；申请者只见本人；写仅草稿 | 200 / 201 / 204 | 400 / 401 / 403 / 404 / 409 | TODO(B) / TODO(C) | TODO(B) / TODO(C) |
| R12 | router | OperationLogViewSet | GET | `/api/operation-logs/` | 审核员 | 200 | 401 / 403 | TODO(B) | TODO(B) |
| R13 | router | RuntimeSettingViewSet | GET / POST / PUT / PATCH / DELETE | `/api/settings/` | 读登录；写审核员 | 200 / 201 / 204 | 400 / 401 / 403 / 404 | TODO(C) | TODO(C) |
| R14 | router | NotificationViewSet | GET / POST / PATCH / DELETE | `/api/notifications/`（含 `mark-read`） | 本人 | 200 / 201 / 204 | 400 / 401 / 403 / 404 | TODO(C) | TODO(C) |
| R15 | router | MaterialFileViewSet | GET / POST / DELETE | `/api/materials/` | 登录 | 200 / 201 / 204 | 400 / 401 / 403 | TODO(C) | TODO(C) |
| R16 | router | TerrainSampleViewSet | GET / POST / DELETE | `/api/terrain-samples/` | 登录 | 200 / 201 / 204 | 400 / 401 / 403 | TODO(C) | TODO(C) |

> R09 的 `PUT / PATCH / DELETE` 仅审核员，单列在下方端点映射第 5 行；R11 的 `@action` 子动作见端点映射第 10~21 行。
> `admin/` 为 Django 后台，不计入本契约的 16 条注册。

---

## 2. 附：README 端点映射（30 行）

| # | 对应注册 | 方法 | 路径 | 说明 | 权限 | 成功码 | 错误码 | 入参 | 出参 |
|---|---|---|---|---|---|---|---|---|---|
| E01 | R01 | POST | `/api/auth/token/` | JWT 登录（access 2h / refresh 7d） | 公开 | 200 | 400 / 401 | TODO(B) | TODO(B) |
| E02 | R02 | POST | `/api/auth/token/refresh/` | 刷新 access | 公开 | 200 | 401 | TODO(B) | TODO(B) |
| E03 | R03 | GET | `/api/auth/me/` | 当前用户与角色 | 登录 | 200 | 401 | TODO(B) | TODO(B) |
| E04 | R09 | GET / POST | `/api/zones/` | 空域分区列表 / 新增 | 读登录，写审核员 | 200 / 201 | 400 / 401 / 403 | TODO(B) | TODO(B) |
| E05 | R09 | GET / PUT / PATCH / DELETE | `/api/zones/{id}/` | 空域分区维护 | 写审核员 | 200 / 204 | 400 / 401 / 403 / 404 | TODO(B) | TODO(B) |
| E06 | R10 | GET / POST | `/api/no-fly-zones/` | 禁飞区列表 / 新增 | 读登录，写审核员 | 200 / 201 | 400 / 401 / 403 | TODO(B) | TODO(B) |
| E07 | R10 | GET / PUT / PATCH / DELETE | `/api/no-fly-zones/{id}/` | 禁飞区维护 | 写审核员 | 200 / 204 | 400 / 401 / 403 / 404 | TODO(B) | TODO(B) |
| E08 | R11 | GET / POST | `/api/applications/` | 申请列表 / 新建草稿 | 登录；申请者只见本人 | 200 / 201 | 400 / 401 / 403 | TODO(B) | TODO(B) |
| E09 | R11 | GET / PUT / PATCH / DELETE | `/api/applications/{id}/` | 详情 / 修改 / 删除（仅草稿） | 本人或管理员 | 200 / 204 | 400 / 401 / 403 / 404 / 409 | TODO(B) | TODO(B) |
| E10 | R11 | GET | `/api/applications/{id}/conflicts/` | 冲突预检（纯读、不落库） | 登录 | 200 | 401 / 404 | TODO(C) | TODO(C) |
| E11 | R11 | POST | `/api/applications/{id}/submit/` | 提交；阻断级冲突 409 + 判定明细 | 本人 | 200 | 400 / 401 / 403 / 404 / 409 | TODO(B) | TODO(B) |
| E12 | R11 | POST | `/api/applications/{id}/approve/` | 批复，`opinion` 必填 | 审核员 | 200 | 400 / 401 / 403 / 404 / 409 | TODO(B) | TODO(B) |
| E13 | R11 | POST | `/api/applications/{id}/reject/` | 驳回，`opinion` 必填 | 审核员 | 200 | 400 / 401 / 403 / 404 / 409 | TODO(B) | TODO(B) |
| E14 | R11 | POST | `/api/applications/{id}/cancel/` | 取消 | 本人 | 200 | 401 / 403 / 404 / 409 | TODO(B) | TODO(B) |
| E15 | R11 | POST | `/api/applications/{id}/revise/` | 已驳回 / 已退回补充 → 草稿 | 本人 | 200 | 401 / 403 / 404 / 409 | TODO(B) | TODO(B) |
| E16 | R11 | POST | `/api/applications/{id}/attachments/` | 上传附件（multipart，≤10MB） | 本人，仅草稿 | 201 | 400 / 401 / 403 / 404 | TODO(B) | TODO(B) |
| E17 | R11 | GET | `/api/applications/review-queue/` | 待审核队列 | 审核员 | 200 | 401 / 403 | TODO(B) | TODO(B) |
| E18 | R12 | GET | `/api/operation-logs/` | 操作日志 | 审核员 | 200 | 401 / 403 | TODO(B) | TODO(B) |
| E19 | R11 | GET | `/api/applications/{id}/precheck/` | 合规预审（CMP-* + C-01~C-08 快照，纯读） | 登录 | 200 | 401 / 404 | TODO(C) | TODO(C) |
| E20 | R11 | POST | `/api/applications/{id}/approve-with-conditions/` | 附条件批复，`opinion` + `conditions` 必填 | 审核员 | 200 | 400 / 401 / 403 / 404 / 409 | TODO(B) | TODO(B) |
| E21 | R11 | POST | `/api/applications/{id}/return/` | 退回补充 → `returned` | 审核员 | 200 | 400 / 401 / 403 / 404 / 409 | TODO(B) | TODO(B) |
| E22 | R04 | GET | `/api/rules/` | 规则目录、阈值、材料、空域分级、textGap | 登录 | 200 | 401 | TODO(C) | TODO(C) |
| E23 | R05 | POST | `/api/precheck/` | 独立合规预审（任意载荷，纯读） | 登录 | 200 | 400 / 401 | TODO(C) | TODO(C) |
| E24 | R06 | GET | `/api/dashboard/` | 运行概览 KPI / 风险分布 / 未来 7 日 | 登录 | 200 | 401 | TODO(C) | TODO(C) |
| E25 | R07 | GET | `/api/analytics/` | 近 7 日趋势、空域利用率 | 登录 | 200 | 401 | TODO(C) | TODO(C) |
| E26 | R08 | GET | `/api/command-center/` | 指挥中心：飞行标记、待审任务、风险分布 | 登录 | 200 | 401 | TODO(C) | TODO(C) |
| E27 | R13 | GET / POST / PUT / PATCH / DELETE | `/api/settings/` | 运行时规则配置覆盖 `DEFAULT_CONFIG` | 读登录 / 写审核员 | 200 / 201 / 204 | 400 / 401 / 403 / 404 | TODO(C) | TODO(C) |
| E28 | R14 | GET / POST / PATCH / DELETE | `/api/notifications/` | 站内通知（含 `mark-read`） | 本人 | 200 / 201 / 204 | 400 / 401 / 403 / 404 | TODO(C) | TODO(C) |
| E29 | R15 | GET / POST / DELETE | `/api/materials/` | 材料库（SHA-256 核验） | 登录 | 200 / 201 / 204 | 400 / 401 / 403 | TODO(C) | TODO(C) |
| E30 | R16 | GET / POST / DELETE | `/api/terrain-samples/` | 地形高程样本（AGL 插值） | 登录 | 200 / 201 / 204 | 400 / 401 / 403 | TODO(C) | TODO(C) |

查询参数：`zones` 支持 `is_active` / `zone_type`；`no-fly-zones` 支持 `is_active` / `category`；`applications` 支持 `status` / `purpose` / `start_from` / `start_to` / `ordering`（TODO(B) 补充完整定义）。

---

## 3. TODO 分派（S2 对齐会发给 B / C）

| 归属 | 覆盖注册 | 需要填写的内容 | 状态 |
|---|---|---|---|
| B（M01/02/03/07） | R01~R03、R09、R10、R11、R12 | 登录/用户/空域/禁飞区/申请/日志相关端点的入参与出参 | TODO(B) |
| C（M04/05/06/08/09） | R04~R08、R13~R16，以及 E10/E19 | 规则、预审、配置、通知、材料、地形、大屏相关端点的入参与出参 | TODO(C) |

## 4. 变更记录

| 项 | 结论 |
|---|---|
| README 端点表 30 行 vs `urls.py` 16 条注册 | 30 行是 16 条注册（含 `@action` 子动作）的展开，未发现虚构端点；本文件两表一一映射 |
| 与 README 条数差异 | 无；T-A02 只建骨架，不修改 README 与业务代码 |
| 状态码口径 | V0.9 已核对完毕，见第 5.1 节；409 覆盖阻断级冲突、非法状态迁移、重复审核三类 |
| C 真源对照 | V0.9 已并入第 5.2 节（来源：`真源对照表.md` / T-C02） |
| B 侧入出参 | **未并入**，T-B04 未交付，G2 阻塞项；V1.0 前必须补齐 |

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

> 契约字段口径提示（实测更正）：独立预审 `POST /api/precheck/` 的几何字段名为 `geom`（GeoJSON Polygon/MultiPolygon），
> 非 WKT；`flight_area` 兼容别名但同样要求 GeoJSON 对象。E23 入参 TODO(C) 填写时需按此写，避免踩坑。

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

> C 侧入出参（E04~E08、E10、E19、E22~E30 中归属 C 的部分）仍标 TODO(C) 属**字段明细**未填；
> 本节点确认的是**判定口径与真源**，不代 C 填字段定义。C 的 T-C02 DoD 已达成（见其对照表第 5 节）。

### 5.3 待补（G2 阻塞项）

- **B / T-B04**：R01~R03、R09~R12 的入参与出参全部待填；状态迁移与权限口径待 B 确认。
- **B / T-B06**：四种审核决定的执行断言（FR-017 GAP-01）缺失。
- V1.0 定稿条件：B 交齐入出参 + G4 通过 → T-A08 执行。
