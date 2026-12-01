# FR 需求追踪表（内部执行 · V0.1）

> T-A03 产出。输入：`output/软件工程全套文档/content/02_软件需求规格说明书.md` 第 3.1 节（FR-001~FR-026 共 26 条）、`content/05_详细设计说明书.md`、`api-contract.md`（T-A02）。
> 2026-11-29 新增 FR-027（申请者注册与管理员审核激活，V1.1 增量），不在原始 02 号需求说明书内，属于本轮用户确认的需求追加。
> 2026-12-01 新增 FR-030（预审结果与表单修复，交互层增量）；FR-028/029 预留给取消申请与审核员管理任务书，待队员实现后登记。
> 状态列只有三值：**已覆盖 / 待补 / 范围外**。
> 判据（用户确认）：**「已覆盖」= 有明确代码落点 + 有能实际执行到的验收命令**；只有落点而验证命令缺失或只做 DOM 存在性检查的，记「待补」并写清缺口。
> 不修改 02 号需求规格说明书本身；本表只作内部追踪。

---

## 1. 追踪矩阵（28 行：FR-001~027 + FR-030）

| FR | 需求名 | M模块 | 代码落点 | 验收命令（可覆盖） | 状态 | 缺口 / 备注 | 责任人 |
|---|---|---|---|---|---|---|---|
| FR-001 | JWT 登录与令牌刷新 | M01 | `backend/airshow/urls.py` TokenObtainPairView/TokenRefreshView；`backend/accounts/views.py` MeView；`backend/airshow/settings.py` SIMPLE_JWT；`frontend/src/api/http.js` 401 刷新重试 | `verify_api`、`verify:closure`、`verify:portals`、`npm test` | 已覆盖 | — | — |
| FR-002 | 当前用户与角色隔离 | M01 | `backend/accounts/models.py` User.is_reviewer/is_admin；`backend/applications/views.py` get_queryset/_ensure_editable；`backend/airshow/permissions.py`；`frontend/src/roles.js` | `test compliance applications`、`verify_api`、`verify:closure`、`verify:console`、`verify:portals` | 已覆盖 | — | — |
| FR-003 | 空域分区维护 | M02 | `backend/airspace/models.py` AirspaceZone；`backend/airspace/views.py` AirspaceZoneViewSet；`backend/airspace/serializers.py`；`frontend/src/api/areas.js` | `verify_api`、`verify_demo`、`test applications`、`npm test`、`verify:closure` | 已覆盖 | — | — |
| FR-004 | 禁飞区维护 | M02 | `backend/airspace/models.py` NoFlyZone/active_at；`backend/airspace/views.py` NoFlyZoneViewSet；`backend/airspace/serializers.py` | `verify_api`、`verify_demo`、`test applications`、`verify:closure` | 已覆盖 | — | — |
| FR-005 | 申请草稿 CRUD | M03 | `backend/applications/models.py` FlightApplication/DroneInfo；`backend/applications/serializers.py`；`backend/applications/views.py`；`frontend/src/views/flow.js` saveDraft | `verify_api`、`verify_reference`、`test applications`、`npm test`、`verify:flow` | 已覆盖 | — | — |
| FR-006 | 申请提交与受理编号 | M03 | `backend/applications/views.py` submit（advisory lock）；`backend/applications/services/transition.py` next_application_no | `verify_api`、`verify_demo`、`test applications`、`verify:flow`、`verify:approval` | 已覆盖 | — | — |
| FR-007 | 申请取消与修订 | M03 | `backend/applications/views.py` cancel/revise/_owner_action；`backend/applications/services/transition.py` ALLOWED | `test applications`、`verify_demo`、`npm test`、`verify:flow` | 已覆盖 | — | — |
| FR-008 | 空间冲突预检 C-01~C-08 | M04 | `backend/applications/services/conflict.py` check_conflicts；`backend/applications/views.py` conflicts；`frontend/src/api/applications.js` normalizeConflicts | `verify_api`、`verify_demo`、`test applications`、`verify_reference`、`verify:flow` | 已覆盖 | — | — |
| FR-009 | 冲突快照写入 | M04 | `backend/applications/services/conflict.py` to_snapshot/apply_check_result；`backend/applications/models.py` conflict_snapshot | `verify_api`、`verify_reference`、`test applications`、`verify:flow` | 已覆盖 | — | — |
| FR-010 | 规则目录与运行时配置 | M05 | `backend/compliance/views.py` RulesMetadataView/RuntimeSettingViewSet；`backend/compliance/rules.py` DEFAULT_CONFIG/RULE_CATALOG；`frontend/src/views/console.js` renderConfig | `verify_reference`、`test compliance`、`verify:console` | 已覆盖 | — | — |
| FR-011 | 独立合规预审 `/api/precheck/` | M05 | `backend/compliance/views.py` PrecheckView；`backend/compliance/services.py` precheck_payload；`backend/compliance/rules.py` precheck | `verify_reference`、`test compliance`、`verify:console` | 已覆盖 | — | — |
| FR-012 | 申请级预审与 `precheck_json` | M05 | `backend/applications/views.py` precheck；`backend/compliance/services.py` precheck_application/apply_precheck_result | `verify_reference` | 已覆盖 | — | — |
| FR-013 | 材料库与 SHA-256 核验 | M06 | `backend/compliance/models.py` MaterialFile.sha256；`backend/compliance/services.py` sha256_of；`backend/compliance/views.py` MaterialFileViewSet | `verify_reference`、`test compliance`、`verify:console` | 已覆盖 | — | — |
| FR-014 | 地形高程样本 | M06 | `backend/compliance/models.py` TerrainSample；`backend/compliance/views.py` TerrainSampleViewSet/estimate；`backend/compliance/services.py` estimate_terrain | `verify_reference`、`test compliance` | 已覆盖 | — | — |
| FR-015 | 站内通知与 mark-read | M06 | `backend/compliance/models.py` Notification/notify；`backend/compliance/views.py` mark_read/mark_all_read | `verify_reference` | 已覆盖 | — | — |
| FR-016 | 待审核队列 | M07 | `backend/applications/views.py` review_queue；`frontend/src/views/flow.js` refreshQueue/renderQueue | `verify_api`、`test applications`、`verify:flow`、`verify:portals`、`verify:console`、`verify:approval` | 已覆盖 | — | — |
| FR-017 | 审核四种决定 | M07 | `backend/applications/views.py` approve/approve_with_conditions/reject/return_for_supplement；`backend/applications/services/transition.py` REVIEW_ACTION | `test applications`（B 分支 `applications/tests.py`）、`verify_api` | **已覆盖** | B 分支补四决定与 409 重复审核执行断言（GAP-01 已核销） | B |
| FR-018 | 申请附件上传 | M07 | `backend/applications/views.py` add_attachment；`backend/applications/models.py` Attachment；`frontend/src/views/flow.js` btnUpload | `test applications`（B 分支 `applications/tests.py:518`） | **已覆盖** | B 分支补上传 201/持久化 + 校验断言（GAP-02 已核销） | B |
| FR-019 | 流程记录与操作日志 | M07 | `backend/applications/models.py` ReviewRecord；`backend/audit/models.py` OperationLog；`backend/audit/services.py` log_action；`backend/audit/middleware.py` | `verify_api`、`verify_demo`、`test applications`、`verify:flow` | 已覆盖 | — | — |
| FR-020 | 运行概览 KPI | M08 | `backend/compliance/services.py` dashboard_stats；`backend/compliance/views.py` DashboardView；`frontend/src/views/console.js` renderKpis | `verify_reference`、`verify:console` | 已覆盖 | — | — |
| FR-021 | 趋势与空域利用率 | M08 | `backend/compliance/services.py` analytics；`backend/compliance/views.py` AnalyticsView；`frontend/src/views/console.js` renderTrend/renderZones | `verify_reference`（C 分支 `verify_reference.py:176`） | **已覆盖** | C 分支补 `airspaceUtilization` 字段独立断言（GAP-03 已核销） | C |
| FR-022 | 指挥中心大屏 | M09 | `backend/compliance/views.py` CommandCenterView；`backend/compliance/services.py` flight_markers；`frontend/src/views/command.js` drawGrid | `verify_reference`、`verify:console` | 已覆盖 | — | — |
| FR-023 | 独立合规预审报告页 | M09 | `frontend/src/views/console.js` renderPrecheckReport；`frontend/src/views/applicant-portal.js` renderReport；后端 PrecheckView | `verify:console` | 已覆盖 | — | — |
| FR-024 | 四视图框架与 JWT 会话 | M10 | `frontend/src/main.js` VIEWS/PANEL_IDS/setView；`frontend/src/api/http.js` Bearer/401 refresh；`frontend/src/roles.js` | `verify:portals`、`verify:console`、`npm test`、`verify:boot` | 已覆盖 | — | — |
| FR-025 | 双模式地图适配 | M10 | `frontend/src/map/adapter.js` initAdapter；`frontend/src/map/amap.js`；`frontend/src/map/grid.js`；`frontend/src/geo/coord.js` gcj02ToWgs84 | `npm test`（D 分支 `boundary.test.js:194` mock adapter） | **已覆盖** | D 分支用 mock adapter 补 amap/grid 模式切换断言（GAP-04 已核销） | D |
| FR-026 | 区域登记选区画板 + 申请者选区交互 | M10 | `frontend/src/map/area-picker.js`；`frontend/src/views/flow.js` createAreaPicker；`frontend/src/views/applicant-portal.js`（applyRing / scheduleLiveCheck / runLiveCheck / renderLiveFindings）；`frontend/src/map/adapter.js` + `grid.js` + `amap.js`（三入口 / 参考图层 / 无 Key 降级）；`frontend/src/geo/coord.js`；`frontend/src/api/applications.js` parseRingInput / precheck；后端判定真源 `backend/compliance/rules.py`（前端只归一化展示） | `npm test`、`test applications`、`verify:closure`、`verify:ui`、`verify:live-check`、`verify:console`、`verify:portals` | 已覆盖 | 2026-11-29 补申请者门户交互：几何变化后 400ms 防抖调 `POST /api/precheck/`，按 `findings[].level` 红/黄/绿展示；`verify:live-check` 6/6 实测；判定仍走后端唯一真源，不复制规则 | A / D |
| FR-027 | 申请者自助注册与管理员审核激活 | M01 / M08 | `backend/accounts/models.py`（registration_status）、`serializers.py`（RegisterSerializer）、`views.py`（RegisterView / RegistrationStatusView / RegistrationAdminView / RegistrationReviewView）、`backend/airshow/urls.py`（R17~R20）、`backend/airshow/permissions.py` IsAdmin；`frontend/applicant.html` + `src/views/applicant-portal.js`（注册表单 / 状态提示）、`frontend/src/views/account-review.js` + `index.html`（管理员审核卡片）、`frontend/src/api/auth.js` | `test accounts`（7/7）、`test compliance applications`、`npm test`、`verify:console`、`verify:portals`、后台 HTTP 实测 | 已覆盖 | 2026-11-29 用户确认追加：最小字段、角色固定 applicant、默认停用；仅管理员可激活/驳回，结果写站内通知；Vite 后台常驻脚本另见 README | A |
| FR-030 | 预审结果可见与申请表单保留 | M10 | `frontend/applicant.html`（`apBtnClearForm`、结果框移入 form 并紧随预审按钮）；`src/views/applicant-portal.js`（`collectFormLoose` / `formSnapshot` / `saveFormCache` / `restoreFormCache` / `clearFormCache` / `statusLockUntil` / `renderReport` 滚动高亮）；`src/applicant.css`（`ap-result-flash`）；后端仍走既有 `POST /api/precheck/` 与 `backend/compliance/rules.py` 唯一真源 | `npm test`（FR-030 6 项）、`npm run verify:precheck-form`（8/8）、`npm run build`、`verify:live-check`、`verify:console` | 已覆盖 | 2026-12-01 用户反馈「结果看不到 / 预审清空表单」后追加：结果原位展开+高亮、状态栏锁定 8 秒、切视图/刷新保留、显式清空、宽松预审且不强制提交；不新增后端端点 | A / D |

**统计**：已覆盖 28 条 / 待补 0 条 / 范围外 0 条；28 条均有明确代码落点。FR-028/029 为任务书预留号，当前不占追踪行。
> 2026-11-28 更新：原 4 条待补（FR-017/018/021/025）已由 B/C/D 分支补测核销，详见第 2 节缺口清单。

---

## 2. FR 缺口清单（原待补项，已全部核销）

| 编号 | FR | 原缺口 | 补测方式（已执行） | 责任人 | 核销状态 |
|---|---|---|---|---|---|
| GAP-01 | FR-017 | 附条件批复、退回补充无执行断言 | B 在 `applications/tests.py` 补四决定与 409 重复审核断言 | B | ✅ 已核销 |
| GAP-02 | FR-018 | 附件上传无任何有效断言 | B 在 `applications/tests.py:518` 补上传 201/持久化 + 校验断言 | B | ✅ 已核销 |
| GAP-03 | FR-021 | `airspaceUtilization` 无独立断言 | C 在 `verify_reference.py:176` 补字段独立断言 | C | ✅ 已核销 |
| GAP-04 | FR-025 | 高德 Key 模式无真实断言 | D 在 `boundary.test.js:194` 用 mock adapter 补模式切换断言 | D | ✅ 已核销 |

> 责任人已按逐条确认结果回填：GAP-01 / GAP-02 → B，GAP-03 → C，GAP-04 → D。
> **2026-11-28 核销状态：4 项全部完成** —— B 在 `feature/B-contract-params` 补四决定与附件上传断言；
> C 在 `feature/C-setup` 的 `verify_reference.py:176` 补 `airspaceUtilization` 独立断言；
> D 在 `feature/D-frontend-baseline` 的 `boundary.test.js:194` 用 mock adapter 补双模式切换断言。
> 补测代码均在各自独占目录；G5 需在集成分支复测确认全绿。

---

## 3. 对齐与变更记录

| 项 | 结论 |
|---|---|
| 与 B 的 `T-B01` 模型核对表交叉核对 | 待 S2 对齐会执行；本版已按 `02` 号文档 3.1 节与源码落点自查 |
| FR 编号口径 | 原始需求 FR-001~FR-026（26 条）；2026-11-29 追加 FR-027、2026-12-01 追加 FR-030 后本表共 28 条；FR-028/029 预留给取消申请与审核员管理；不是旧表 FR-01~FR-38 |
| 状态口径 | 只用「已覆盖 / 待补 / 范围外」；待补项必须有缺口说明 |
| 不改动范围 | 不改 `02` 号需求规格说明书、不改 `output/软件工程全套文档/` 下任何文件 |
| FR-026 申请者交互（2026-11-29） | 已把申请者门户选区绘制/粘贴、400ms 防抖实时预检、红/黄/绿展示映射写入本表与 `api-contract.md` §6.2.1；实测 `verify:live-check` 6/6、`verify:console` 18/18；判定真源仍是 `rules.py`，前端不复制规则 |
| FR-027 注册与审核（2026-11-29） | 用户明确追加：仅申请者自助注册、最小字段、管理员审核激活；契约升 V1.1（20 条注册 / 35 行映射）；实测 `test accounts` 7/7；Vite 后台常驻脚本见 README |
| FR-030 预审与表单修复（2026-12-01） | 用户四项选择：结果按钮下方原位展开；切视图/刷新保留表单；宽松预审不强制提交；修订现有 4 份任务书追加分工。实测 `npm test` 61/61、`verify:precheck-form` 8/8；判定真源与端点表均不变 |
