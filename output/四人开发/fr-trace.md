# FR 需求追踪表（内部执行 · V0.1）

> T-A03 产出。输入：`output/软件工程全套文档/content/02_软件需求规格说明书.md` 第 3.1 节（FR-001~FR-026 共 26 条）、`content/05_详细设计说明书.md`、`api-contract.md`（T-A02）。
> 2026-11-29 新增 FR-027（申请者注册与管理员审核激活，V1.1 增量），不在原始 02 号需求说明书内，属于本轮用户确认的需求追加。
> 2026-12-01 新增 FR-030（预审结果与表单修复，交互层增量）；FR-028/029 对应取消申请与审核员管理，2026-12-04 正式启用为待补行。
> 2026-12-02 追加 FR-031/032（多机型 / 草稿附件）；2026-12-04 追加 FR-033~040（申报辅助工具九项），均为待实施增量，详见 `_事实基线.md` §6。
> 状态列只有三值：**已覆盖 / 待补 / 范围外**。
> 判据（用户确认）：**「已覆盖」= 有明确代码落点 + 有能实际执行到的验收命令**；只有落点而验证命令缺失或只做 DOM 存在性检查的，记「待补」并写清缺口。
> 不修改 02 号需求规格说明书本身；本表只作内部追踪。

---

## 1. 追踪矩阵（40 行：FR-001~040，其中 FR-028/029/031~040 为待实施增量）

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

| FR-028 | 取消申请（硬删除 + 独立审计） | M03 / M07 | `backend/applications/views.py` `cancel_hard`（@action，五态可取消 / draft 400 / 409 并发）、`transaction.atomic()` + `_advisory_lock`、`audit.OperationLog` 独立留痕、`compliance.notify` 两类通知；既有 `/cancel/` 软撤销保留 | `test applications`（CancelHardTests 14 项，B1 146/146）、`verify_demo`、`verify_api` | 已覆盖 | 2026-12-08 B 侧 `feature/cxl-b-backend` 落地；契约 E36 / §7.P02；前端删除按钮待 D 联调，不影响后端判据 | B |
| FR-029 | 审核员创建与停用/启用 | M01 / M08 | `backend/accounts/views.py` ReviewerView / ReviewerStatusView（IsAdmin）、`backend/accounts/serializers.py` ReviewerCreateSerializer（密码 write_only）、`backend/airshow/urls.py` R21/R22 | `test accounts`（ReviewerAdminTests 9 项，B1 146/146）、`verify:portals` | 已覆盖 | 2026-12-08 B 侧落地；契约 E37~E39 / §7.P03~P05；停用仅改 is_active、不改 registration_status；前端管理卡片待 D 联调 | B |
| FR-031 | 多机型动态录入 | M03 / M10 | 后端 `backend/applications/serializers.py` `drone_total` 与 `drones[].quantity` 一致性校验（不一致 400）+ 7 个申报要素选填字段；`backend/applications/migrations/0007_...` | `test applications`（DeclarationFieldsAndCredentialsTests 6 项含合计边界，B1 146/146）、`verify_api` | 已覆盖 | 2026-12-08 B 侧落地后端校验；前端动态行 / 合计提示仍待 D（本条按后端代码落点 + 验收命令核销，前端交互另见 D 任务） | B / D |
| FR-032 | 草稿态附件上传 | M07 / M10 | `backend/applications/models.py` `Attachment.Category` 增 `pilot_license` / `uav_license`；`backend/applications/migrations/0006_alter_attachment_category.py`；既有 `add_attachment` 入口不变 | `test applications`（附件类别 + 校验断言，B1 146/146）、`verify_api` | 已覆盖 | 2026-12-08 B 侧落地两类附件枚举；不映射 M 编码、不参与预审（ATTACHMENT_TO_MATERIAL 零改动）；前端上传区待 D | B / D |
| FR-033 | 申报辅助工具定位文案 | M10 | `frontend/index.html` 与 `applicant.html` 的 `.tool-disclaimer`；`src/api/applications.js` STATUS_META / FLOW_STEPS；`src/roles.js` 与双门户 README 文案；`tests/positioning.test.js` 3 项源码断言 | `npm test` 64/64（含 FR-033 3 项）、`verify:portals` 10/10、`verify:console` 20/20、`verify:flow` 20/20、`verify:approval` 6/6、`npm run build` | 已覆盖 | 2026-12-07 D 侧 `feature/d-fr030-positioning` 已合入：双门户首屏声明、角色/状态/编号展示名全量切换，权限判断与 7 态状态机零改动；C 会签按 D 实际文案的补签见复核记录 | D |
| FR-034 | 申报包 PDF 导出 | M03 / M10 | `backend/applications/views.py` `export_package`（@action GET）；`backend/applications/services/export_service.py`（PDF 生成 + 附件 SHA-256 索引 + 声明页脚）；`backend/requirements.txt` `reportlab>=4.2,<5`（实测 4.5.1） | `test applications`（ExportPackageTests 5 项：本人/admin 200、他人 403、匿名 401、PDF 头与 Content-Disposition、声明文案 + SHA-256 + 无许可表述，B1 146/146） | 已覆盖 | 2026-12-08 B 侧落地；契约 E41 / §7.P01；不打包 ZIP；前端下载按钮待 D 联调 | B |
| FR-035 | 申报要素自检清单 | M05 / M10 | `backend/applications/serializers.py` `declaration_hint` / `attachment_hint` 两个 `SerializerMethodField`（`feature/b-warn-api-exit`，+47 行），文案**逐字取自** `rules.selfcheck_warnings()`；只读实例字段与附件关联、不重跑规则/不写库/不产 BLOCK；`rules.py` 既有分支零 diff | `docker compose exec -T backend python manage.py test applications.tests.WarnApiExitTests -v 2`（**11/11**，含全空 WARN / 全填 INFO / 部分缺失含字段清单 / 无附件 INFO / 有附件 WARN 含计数 / 五条 WARN 非 BLOCK / 文案逐字匹配源） | **已覆盖** | K-27；缺项允许提交、`rules.py` 既有分支零改动已满足；2026-12-08 P07 补齐出口并核销；前端自检清单展示区属 D（不影响后端出口判据，见 FR-036） | B / C / D |
| FR-036 | 附件与材料清单联动 | M10 | `frontend/src/views/applicant-portal.js` `materialChecklistHTML` / `attachmentListHTML` / `refreshAttachmentArea`；`src/api/applications.js` `ATTACHMENT_CATEGORIES` 与 `downloadAttachment`；`applicant.html` `#apAttachmentSection`；只读展示附件类别 / 文件名 / SHA-256 摘要 / 下载按钮，按已上传 / 建议补充对照 | `npm test` 71/71、`verify:console` 23/23、`verify:portals` 10/10、API 实测上传 `pilot_license` 返回 201 且详情 `attachment_hint.level=WARN` | **已覆盖** | 2026-12-10 D 侧联调落地：上传仅留档、不映射 M 编码、不重跑预审、不显示「材料已核验」；前端对照表为只读展示 | D |
| FR-037 | 常用证件信息复用 | M03 / M10 | `backend/applications/models.py` CredentialInfo（owner FK + 索引）；`backend/applications/views.py` CredentialInfoViewSet（owner 隔离、服务端注入、GET/POST/PUT/PATCH/DELETE）；`migrations/0007_...`；`backend/airshow/urls.py` R23 | `test applications`（DeclarationFieldsAndCredentialsTests 9 项含 owner 隔离 / 不可伪造 / 过期不阻断，B1 146/146） | 已覆盖 | 2026-12-08 B 侧落地；契约 E40 / §7 新增；不做完整台账、无绑定校验；前端申请表单回填待 D 联调 | B / D |
| FR-038 | 申报时限提醒 | M05 / M10 | `backend/applications/serializers.py` `get_deadline_hint()` → `selfcheck_warnings(deadline_near=...)`，读 `precheck_json.findings` 中 CMP-TIME WARN，不改 route 计算；申请详情 GET 返回 `deadline_hint` | `test applications`（`test_deadline_and_jurisdiction_hints_are_warn_only`，B1 146/146）；`verify_api` | 已覆盖 | 2026-12-08 B 侧落地；只 WARN 不 BLOCK、不做法定审批计时；前端提醒展示待 D 联调 | B / C / D |
| FR-039 | 申报路径提示 | M05 / M10 | `backend/applications/serializers.py` `get_jurisdiction_hint()` → `selfcheck_warnings(path_name=..., sla_working_days=...)`，读 `approval_route_json`，不改 route 计算；申请详情 GET 返回 `jurisdiction_hint` | `test applications`（`test_deadline_and_jurisdiction_hints_are_warn_only`，B1 146/146）；`verify_api` | 已覆盖 | 2026-12-08 B 侧落地；只 WARN 不 BLOCK；前端路径提示展示待 D 联调 | B / C / D |
| FR-040 | 地面安全自检提示 | M05 / M10 | `backend/applications/models.py` `ground_safety_confirmed` + `migrations/0007_...`；`serializers.py` `ground_safety_hint`（P07）把 `ground_safety_unconfirmed` WARN 接入申请详情 API，文案逐字取自 `rules.selfcheck_warnings()`；未确认 WARN / 已确认 INFO；只读不写库、不改预审判定 | `docker compose exec -T backend python manage.py test applications.tests.WarnApiExitTests -v 2`（**11/11**，含未确认 WARN / 已确认 INFO / 勾选不改预审 / 五条非 BLOCK / 文案逐字匹配） | **已覆盖** | K-27；不改 75/55/30、不改 `rules.py` 既有判定分支；2026-12-08 P07 补齐出口并核销；前端自检提示展示属 D | B / C / D |

**统计**：全表 40 行；已覆盖 **40** 条 / 待补 **0** 条 / 范围外 0 条。2026-12-10 D 侧前端联调落地取消入口、审核员卡片、多机型、草稿附件、PDF 下载、自检 / 材料对照、证件复用与三类 WARN 展示，FR-036 核销；门禁实测 **428/428**（后端 234 = 157+14+20+43 + 前端 194 = 71+23+18+32+8+10+6+6）。
> 2026-11-28 更新：原 4 条待补（FR-017/018/021/025）已由 B/C/D 分支补测核销，详见第 2 节缺口清单。
> 2026-12-04 更新：按 `_事实基线.md` §6 K-22~K-30 追加 FR-033~040 并启用 FR-028/029 编号；契约升 V1.4，规划端点见 `api-contract.md` §7。
> 2026-12-07 更新：C 六块会签与 D 的 FR-033 文案改造已合入 main；FR-033 转已覆盖，统计 29/11。
> 2026-12-08 更新：B 侧 `feature/cxl-b-backend` 合入 main，FR-028/029/031/032/034/037/038/039 共 8 条转已覆盖（后端落点 + 46 项新增测试）；契约升 V1.5（主表 23 条 / 映射 41 行）；FR-035/040 因 WARN 三条未接 API 出口、FR-036 因前端对照表缺失保持待补，统计 37/3。
> 2026-12-08 晚更新：B 侧 `feature/b-warn-api-exit` 合入 main，`declaration_hint`/`ground_safety_hint`/`attachment_hint` 三个计算字段补齐 WARN 出口（11 项测试，`rules.py` 零 diff）；FR-035/040 转已覆盖，统计 39/1，仅 FR-036 前端对照表待 D。
> 2026-12-10 更新：D 侧 `feature/d-cancel-reviewers` 完成 §2.1/2.2/2.3/2.5/2.6/2.8/2.9 前端联调；FR-036 核销，统计 40/0；门禁按实测重设 428/428（F1 71/71、F7 23/23）。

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
| FR 编号口径 | 原始需求 FR-001~FR-026（26 条）；2026-11-29 追加 FR-027、2026-12-01 追加 FR-030；2026-12-04 启用 FR-028/029 并追加 FR-031~040，本表共 40 行；不是旧表 FR-01~FR-38 |
| 状态口径 | 只用「已覆盖 / 待补 / 范围外」；待补项必须有缺口说明 |
| 不改动范围 | 不改 `02` 号需求规格说明书、不改 `output/软件工程全套文档/` 下任何文件 |
| FR-026 申请者交互（2026-11-29） | 已把申请者门户选区绘制/粘贴、400ms 防抖实时预检、红/黄/绿展示映射写入本表与 `api-contract.md` §6.2.1；实测 `verify:live-check` 6/6、`verify:console` 18/18；判定真源仍是 `rules.py`，前端不复制规则 |
| FR-027 注册与审核（2026-11-29） | 用户明确追加：仅申请者自助注册、最小字段、管理员审核激活；契约升 V1.1（20 条注册 / 35 行映射）；实测 `test accounts` 7/7；Vite 后台常驻脚本见 README |
| FR-030 预审与表单修复（2026-12-01） | 用户四项选择：结果按钮下方原位展开；切视图/刷新保留表单；宽松预审不强制提交；修订现有 4 份任务书追加分工。实测 `npm test` 61/61、`verify:precheck-form` 8/8；判定真源与端点表均不变 |
| FR-031/032（2026-12-02） | K-15~K-21 冻结：多机型动态行（默认 1 / 上限 10）、`drone_total` 手填且前后端校验一致、草稿附件选填仅留档且不映射 M 编码。契约升 V1.3（§6.2.5）；B/D 未实现，本表标待补 | 
| FR-033~040（2026-12-04） | K-22~K-30 冻结：定位为主办方申报辅助工具，P0~P2 九项；契约升 V1.4（§6.2.6 与 §7.P01）。旧官方模拟分析已归档；WARN 边界与 `rules.py` 既有分支零改动会签待 C 回填；B/C/D 未实现，本表标待补 |
| 门禁数字口径 | 12/10 D 侧前端联调合入后实测 14 条门禁 **428/428**（后端 234 = 157+14+20+43，前端 194 = 71+23+18+32+8+10+6+6）；历史 418/407/361/358 见测试报告 §13.3/§13.2/§13.1/§13；F11 补充回归 8/8 不入门禁 |
| 2026-12-07 C 六块会签合入 | `feature/c-12-04-signoff` 经 A 合入 main：FR-030 真源、取消影响、FR-031/032 影响、通知与审计、WARN 边界、PDF 声明与角色语义逐条结论齐全；均为文档会签，不单独改变 FR 状态 |
| 2026-12-07 D FR-033 合入 | `feature/d-fr030-positioning` 经 A 合入 main：双门户声明与角色/状态/编号文案全量切换，`tests/positioning.test.js` 3 项断言；FR-033 由待补转已覆盖，`npm test` 61→64，门禁 358→361 |
| C/D 文案差异（A 复核） | C 会签表列双门户声明为「不审批、不出许可；正式审批以官方渠道为准」，D 实现为「不产生行政许可；正式申请与大型活动安全许可须通过 UOM、公安等官方渠道办理」；两者均符合 K-22，A 保留 D 实现，C 侧按 D 实际文案补签该项；PDF 页脚仍按 C 定稿逐字执行 |
