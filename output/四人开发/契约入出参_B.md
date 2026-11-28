# 契约入出参补充（T-B04 · S2）

| 项 | 内容 |
|---|---|
| 任务块 | T-B04｜S2·0.5d｜依赖 T-A02、T-B01｜契约入出参 + 权限 / 状态机核对 |
| 执行人 | cfr11223（B 后端接口） |
| 执行日期 | 2026-11-28 |
| 基线分支 | `feature/B-contract-params`（基于 `main@dff9c00`） |
| 对接对象 | A 队长，用于把 `api-contract.md` 由 V0.9 升 V1.0（T-A08） |
| 边界 | 只填 M01 / M02 / M03 / M07 的入参、出参、错误码与权限 / 状态机结论；不改 A 的 `api-contract.md`，不改 C 的 `compliance/` 与 `conflict.py` |

> 按 A 的《B / D 队员催办与交接说明》「B04 协作方式适配」，本文件作为独立交付件，
> 按 `api-contract.md` 主表编号（R01~R03、R09~R12）与端点映射编号（E01~E09、E11~E18、E20~E21）
> 逐条填写。A 负责把内容并入 V0.9 契约，避免双方改同一文件产生冲突。

---

## 1　通用口径（适用于本文件全部端点）

| 项 | 口径 |
|---|---|
| 认证 | 除 R01 / R02 外，全部要求 `Authorization: Bearer <access_token>`；JWT access 2h / refresh 7d |
| 权限 | 默认 `IsAuthenticated`；写空域 / 禁飞区、审核四动作、审核队列、操作日志要求 `is_reviewer=True`（审核员 / 管理员） |
| 分页 | `PageNumberPagination`，`PAGE_SIZE=20`；列表顶层固定 `count` / `next` / `previous` / `results` |
| 几何 | 入参为 GeoJSON 对象（`MultiPolygon` / `Polygon` / `Point`），WGS84 / EPSG:4326；`Polygon` 在期望 `MultiPolygon` 时自动包装；支持 `Feature` 包裹与 JSON 字符串；出参为 GeoJSON dict |
| 时间 | `USE_TZ=True`，库内 UTC 存储；`start_time` / `end_time` / `effective_from` / `effective_to` 用 ISO 8601 带时区字符串 |
| 状态 | 只能经 `applications.services.transition.transition()` 变更；提交 / 审核在 `transaction.atomic()` + `pg_advisory_xact_lock` 内 |
| 错误码 | 400 请求体校验失败；401 未认证 / token 失效；403 已认证但无权限；404 资源不存在；409 业务状态或规则冲突 |
| 409 两类 detail | 非法状态迁移：`当前状态不允许该操作` 或具体迁移描述；阻断级冲突： `{level, blocked, checked_at, items[], rule_version}`（C-01~C-08 判定明细） |

---

## 2　主表逐条填写（R01~R03、R09~R12）

### R01 / E01　`POST /api/auth/token/`（JWT 登录，public）

- 入参：`username`（string，必填）、`password`（string，必填），JSON body。
- 出参 200：`{"access": "<jwt>", "refresh": "<jwt>"}`；access 有效期 2h，refresh 7d。
- 错误：400 缺字段 / 请求体非 JSON；401 用户名或密码错误。
- 实现落点：`rest_framework_simplejwt.views.TokenObtainPairView`。

### R02 / E02　`POST /api/auth/token/refresh/`（刷新 access，public）

- 入参：`refresh`（string，必填），JSON body。
- 出参 200：`{"access": "<new jwt>"}`。
- 错误：400 缺 `refresh`；401 refresh 无效或过期。
- 实现落点：`rest_framework_simplejwt.views.TokenRefreshView`。

### R03 / E03　`GET /api/auth/me/`（当前用户与角色）

- 入参：无请求体；仅需 Bearer token。
- 出参 200（全部只读）：`id`、`username`、`real_name`、`role`、`role_display`、`user_type`、`user_type_display`、`org_name`、`phone`、`is_reviewer`、`is_admin`、`is_staff`、`date_joined`。
- 错误：401 未认证 / token 失效。
- 实现落点：`accounts.views.MeView` + `accounts.serializers.UserSerializer`。

### R09 / E04~E05　空域分区 `/api/zones/`、`/api/zones/{id}/`

- 读权限：登录用户；写权限（POST / PUT / PATCH / DELETE）：审核员 / 管理员。
- 查询参数：`is_active`（`1/true/yes/on` 视为真，其余视为假）、`zone_type`（六值之一：`free` / `performance` / `restricted` / `controlled` / `temporary` / `no_fly`）；默认按 `code` 升序。
- POST 入参（geometry 为 WGS84 GeoJSON）：
  - 必填：`code`（≤32，唯一）、`name`（≤100）、`max_altitude_m`（int）、`boundary`（MultiPolygon，Polygon 自动包装）。
  - 选填：`zone_type`（默认 `free`）、`min_altitude_m`（默认 0）、`strictness`（0~5，留空按类型推导）、`capacity`（默认 2）、`effective_from`、`effective_to`、`rule_text`、`source`、`color`、`version`、`is_active`（默认 true）、`description`。
- PUT / PATCH 入参：同上任意子集（DRF 局部更新）；`boundary` 仍须为 GeoJSON。
- 出参 200 / 201：列表为分页对象；单条字段为上述入参字段 + `id`、`zone_type_display`、`reference_zone_type`、`created_at`、`updated_at`；`boundary` 出参为 GeoJSON dict。204 用于 DELETE。
- 错误：400 几何非法 / 类型不符 / `code` 重复 / 时间或高度校验失败；401 未认证；403 非审核员写入；404 id 不存在。
- 副作用：`airspace.zone.create / update / delete` 写入 `audit.OperationLog`。
- 实现落点：`airspace.views.AirspaceZoneViewSet` + `AirspaceZoneSerializer`。

### R10 / E06~E07　禁飞区 `/api/no-fly-zones/`、`/api/no-fly-zones/{id}/`

- 权限与 R09 相同；查询参数 `is_active`、`category`（`airport` / `military` / `government` / `crowd` / `other`），默认按 `id` 升序。
- POST 入参：必填 `name`（≤100）、`category`、`boundary`（MultiPolygon）；选填 `buffer_m`（默认 0）、`effective_from`、`effective_to`、`legal_basis`、`is_active`、`remark`。
- 出参 200 / 201：上述字段 + `id`、`category_display`、`effective_now`（按当前时间计算是否生效）；DELETE 204。
- 错误：400 几何非法 / `category` 非枚举值；401 / 403 / 404 同 R09。
- 副作用：`airspace.noflyzone.create / update / delete` 写入操作日志。
- 实现落点：`airspace.views.NoFlyZoneViewSet` + `NoFlyZoneSerializer`。

### R11 / E08~E09、E11~E17、E20~E21　飞行申请 `/api/applications/`

#### R11 基础 CRUD（E08 / E09）

- 列表入参（query）：`status`、`purpose`、`start_from`、`start_to`、`ordering`（只允许 `start_time` / `-start_time` / `created_at` / `-created_at` / `submitted_at` / `-submitted_at`，默认 `-created_at`）。
- 数据可见性：申请者只见 `applicant=自己`；审核员 / 管理员见全部。
- POST 入参：
  - 常用必填 / 条件必填：`title`、`purpose`、`start_time`、`end_time`（须晚于 start）、`max_altitude_m`（>0），且必须提供 `flight_area`（GeoJSON MultiPolygon / Polygon）**或**同时提供 `center_point`（Point）与 `radius_m`（>0）。
  - 选填：`description`、`zone`、`radius_m`、`drone_total`、`is_night`、`expected_audience`、`organizer`（≤200，创建时可空）、`activity_type`、`takeoff_lng` / `takeoff_lat`、`center_lng` / `center_lat`、`alt_lower_m`、`takeoff_ground_elevation`、`terrain_elevation`、`max_takeoff_weight_kg`、`max_speed_ms`、`notes`、`drones`（数组，每项 `model_name`、`quantity`、`max_takeoff_weight_g`、`operator_name`、`operator_license_no`、`operator_phone`、`remark`）。
  - 只读字段（传入无效）：`id`、`application_no`、`applicant`、`status`、`conflict_level`、`conflict_snapshot`、`risk_score`、`risk_level`、`risk_factors`、`alt_lower_agl`、`alt_upper_agl`、`uav_category`、`materials_json`、`precheck_json`、`approval_route_json`、`filing_no`、`decision_note`、`reviewer`、`reviewer_name`、`submitted_at`、`decided_at`、`created_at` / `updated_at`、`attachments`、`reviews`。
- PUT / PATCH 入参：仅草稿允许，字段同上任意子集；`drones` 传数组时全量替换机型资料。
- 出参 200 / 201：列表为分页对象；单条为序列化器全字段（含 `applicant_info`、`zone_info`、`status_display`、`purpose_display`、`risk_level_display`、`drones`、`attachments`、`reviews`）。DELETE 成功 204。
- 错误：400 几何非法 / 时间或高度校验失败；401；403 写操作非本人（改删限草稿）；404 详情或列表对非本人申请不可见（queryset 已过滤）；409 非草稿修改 / 删除。
- 补充：提交阶段会重跑合规预审，活动名称或组织单位不足 2 字符时返回 400（错误挂在 `flight_area` 字段，判定真源在 `compliance/rules.py`）。

#### E11　`POST /api/applications/{id}/submit/`（提交）

- 入参：无请求体。仅本人（或管理员）可提交。
- 流程：`transaction.atomic()` + advisory lock（`8_000_000 + pk`）→ 重跑 C-01~C-08 与 CMP-* 判定 → 写回快照 → 全局锁 `7_000_001` 生成受理编号 `FA+yyyyMMdd+4 位流水` → `transition("submit")`。
- 出参 200：完整申请对象，状态 `submitted`，`application_no` 已生成。
- 错误：400 几何非法 / 必填字段缺失；401 / 403 非本人；404；409 ①阻断级冲突（`detail` 含 C 规则明细，申请保持 `draft` 且编号为空）②非草稿重复提交。

#### E12 / E13 / E20 / E21　四种审核决定

| 端点 | 动作 | 目标状态 | 必填入参 | 选填 |
|---|---|---|---|---|
| `/approve/` | `approve` | `approved` | `opinion`（非空字符串） | — |
| `/approve-with-conditions/` | `conditional` | `approved` | `opinion` | `conditions`（字符串或字符串数组，落 `conditions_json`） |
| `/reject/` | `reject` | `rejected` | `opinion` | — |
| `/return/` | `return` | `returned` | `opinion` | — |

- 权限：审核员 / 管理员（`IsReviewer`）。
- 流程：advisory lock → 写 `decision_note` / `reviewer` / `reviewer_name` → 附条件写 `conditions_json` → 批复或附条件批复生成 `filing_no` → `transition()` 落 `ReviewRecord` → `log_action()` → 站内通知。
- 出参 200：完整申请对象（`reviews` 含本次记录）。
- 错误：400 `opinion` 为空；401；403 非审核员；404；409 非 `submitted` 状态或重复审核。

#### E14 / E15　`cancel` / `revise`

- 入参：无请求体；仅本人（或管理员）。`revise` 仅 `rejected` / `returned` 可用，回到 `draft`。
- 出参 200：完整申请对象；错误 401 / 403 非本人 / 404 / 409 非法迁移。

#### E16　`POST /api/applications/{id}/attachments/`（附件上传）

- 入参：`multipart/form-data`；`file` 必填（≤10MB，`FILE_UPLOAD_MAX_MEMORY_SIZE`）；`category` 选填，取值 `plan` / `license` / `insurance` / `other`，默认 `other`。
- 前置：仅草稿且本人（或管理员）可上传。
- 出参 201：`{"id","category","category_display","file","original_name","size_bytes","mime_type","uploaded_at"}`。
- 错误：400 缺 `file` / 超 10MB / 非法 `category`；401 / 403 / 404；409 非草稿。
- 副作用：`application.attachment` 操作日志。

#### E17　`GET /api/applications/review-queue/`（待审核队列）

- 入参：无请求体；审核员 / 管理员；复用列表分页与过滤。
- 出参 200：分页对象，仅 `status=submitted`，按 `submitted_at` 升序。
- 错误：401 / 403。

> E10（`/conflicts/`）与 E19（`/precheck/`）归属 M04 / M05，由 C 在 `api-contract.md` 的 `TODO(C)` 中填写，本文件不代填。

### R12 / E18　`GET /api/operation-logs/`（操作日志）

- 权限：审核员 / 管理员；查询参数 `action`（按包含匹配，忽略大小写）。
- 入参：无请求体；列表按 `created_at` 倒序并分页。
- 出参 200：分页对象，单条字段 `id`、`actor`、`actor_name`、`action`、`target_type`、`target_id`、`detail`、`ip`、`created_at`。
- 错误：401 未认证；403 非审核员。日志只增不改不删，无写接口。

---

## 3　权限与状态机核对结论（T-B04 步骤 2 / 3）

**7 个状态**（`FlightApplication.Status`）：`draft`、`submitted`、`approved`、`rejected`、`returned`、`cancelled`、`expired`。

**9 条 `ALLOWED` 迁移**（`backend/applications/services/transition.py`，以代码为准）：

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

- 审核意见必填校验在 `transition()` 内（`action in REVIEW_ACTION and not opinion.strip()`），视图层 `_decide()` 也做了一次前置校验，二者不冲突。
- `expire` 由系统触发，当前无对外 HTTP 端点，未计入端点映射。
- 执行 `docker compose exec -T backend python manage.py check`：`System check identified no issues`（0 silenced）。

---

## 4　待 A 确认的差异（未自行改代码）

| # | 项 | 任务卡 / A 催办口径 | 代码实际 | 本文件处理 |
|---|---|---|---|---|
| 1 | 状态迁移条数 | T-B04 与 A 催办写「7 状态 / 10 条迁移」 | `transition.py` 为 **7 状态 / 9 条 ALLOWED** | 按代码 9 条填写；请 A 统一契约与催办文档口径，**未改代码凑数** |
| 2 | 实体命名 | 需求 §6.1、事实基线 §7 写 `Application` / `DroneModel` | `FlightApplication` / `DroneInfo` | 本文件使用代码类名；与 `fr-trace.md` 命名口径请 A 定稿 |
| 3 | 测试基线 | 任务卡 35→≥40；A 报告 59（含 C 分支 22） | 当前 main 实测 37，C 分支未合并 | G2 项数请 A 按最终合并基线填写 |
| 4 | 独立预审几何字段 | A 的 V0.9 已记录 `POST /api/precheck/` 用 `geom` | `applications` 侧用 `flight_area` | 本文件仅描述申请侧字段；独立预审按 A 已记录的 `geom` 口径，不代 C 改 |
| 5 | B03 验收命令 | 任务卡写 `test compliance applications`，A 催办写 `verify_reference` | 两条均已执行：main 37/37、verify_reference 35/35 | 请 A 选定 G2 记录用哪条，两条结果均已提供 |

---

## 5　DoD 自检

- [x] R01~R03、R09~R12 入参 / 出参 / 错误码逐条填写，无 TODO(B)
- [x] E01~E09、E11~E18、E20~E21 与 R 主表一一映射，无虚构端点
- [x] 权限口径写明：申请者只见本人 / 仅草稿可改删、审核四动作仅审核员、操作日志只读
- [x] 状态机核对完成：7 状态 / 9 条迁移，差异单列第 4 节
- [x] `manage.py check` 无 issue
- [x] 未修改 A 的 `api-contract.md`、未触碰 `conflict.py` 与 `compliance/`

**实际完成日期**：2026-11-28　**结果**：T-B04 完成，交 A 并入 V0.9 契约并升 V1.0。
