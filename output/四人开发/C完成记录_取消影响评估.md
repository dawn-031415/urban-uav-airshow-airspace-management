# C 完成记录 · 取消硬删除对合规统计与冲突检测的影响评估

- 任务块：C 任务书 §2.1
- 分支：`feature/c-12-04-signoff`（基于 `origin/main` `ad3dd3c`）
- 执行日期：2026-12-07
- 角色：C（合规｜规则真源 / 影响评估 / 会签）
- 约束：本块**只评估与记录**，`backend/compliance/rules.py` 零改动，不新增第二判定入口
- 前提口径：`_事实基线.md` K-02 / K-03（硬删除 + 独立审计）、K-22（辅助工具定位）、K-26

---

## 1. 开工前核对

| 项 | 结果 |
|---|---|
| 基线 | `git checkout -b feature/c-12-04-signoff origin/main`；起点 `ad3dd3c`（2026-12-07 A 侧文档交付与门禁复核） |
| 任务书基线 | `3e7f8ce` 存在于本分支历史（2026-12-01），本块结论在 `ad3dd3c` 代码上实测 |
| 工作区 | 建分支时干净；`rules.py` 执行前后均无 unstaged 改动 |
| 只读文件 | `backend/compliance/services.py`、`backend/compliance/rules.py`、`frontend/src/views/console.js`、`backend/applications/services/conflict.py` |
| 门禁基线 | 本批会签时为 14 条 **358/358**（后端 177 + 前端 181）；A 于 2026-12-07 合入 D 的 FR-033 后按实测重设为 **361/361**（前端 184），本批 C 侧零业务代码改动，不改变该结论 |

## 2. 影响面清单（逐项「需改 / 无需改」结论与依据）

### 2.1 直接查询 `FlightApplication` 的统计（硬删除后自动排除）

| # | 数据项 | 代码落点 | 查询方式 | 结论 | 依据 |
|---|---|---|---|---|---|
| 1 | 工作台 KPI 总数 / 待审 / 已批复 / 退回 / 高风险 / 平均风险 | `compliance/services.py:211-259` `dashboard_stats()` | `qs = _scoped_queryset(user)` → `FlightApplication.objects.all()` 上做 `Counter(values_list("status"))`、`exclude(risk_score__isnull=True)` | **无需改** | 全部由实时 queryset 计算，无缓存表、无物化快照；行被物理删除后聚合自然不含该申请 |
| 2 | 近 7 日趋势 | `compliance/services.py:265-271` `analytics()` | `FlightApplication.objects.filter(created_at__date=day).count()` | **无需改** | 按当前表逐日 count，删除后该日计数自动 -1 |
| 3 | 风险分布 | `compliance/services.py:272-274` `analytics()`；`dashboard_stats:216-217` | `FlightApplication.objects.exclude(risk_level="unrated")` | **无需改** | 实时 queryset，无独立统计表 |
| 4 | 空域利用率 | `compliance/services.py:275-284` | `FlightApplication.objects.filter(zone=zone).count()` | **无需改** | 直接查表，删除后占用数自动下降 |
| 5 | 未来 7 日起飞计划 | `compliance/services.py:219-222` + `analytics:285-299` 热力图 | `start_time__gte/lte` + status 过滤 | **无需改** | 时间窗过滤在实时 queryset 上；硬删除行不再命中 |
| 6 | 待审队列 | `applications/views.py` review-queue；`dashboard_stats` pending | `status=SUBMITTED` 过滤 | **无需改** | 同上 |
| 7 | 指挥中心地图标记 | `compliance/services.py:309-332` `flight_markers()` | `FlightApplication.objects.filter(...)` | **无需改** | 实时 queryset，无缓存 |
| 8 | 时间槽容量存量 | `compliance/services.py:103-122` `_slot_competitors()` | `status__in=[SUBMITTED, APPROVED]` + `exclude(pk=self)` | **无需改** | 已删申请不再作为存量竞争者，符合「删除即退出所有占用」语义 |
| 9 | 前端 KPI 展示 | `frontend/src/views/console.js:25-30` `KPI_DEFS`、`:142-183` | 只消费 `/dashboard/`、`/analytics/` 返回，不自行聚合 | **无需改** | 前端无本地统计口径，数据消失是后端实时查询的自然结果 |

### 2.2 冲突 / 风险 / 预检快照

| # | 数据项 | 代码落点 | 查询方式 | 结论 | 依据 |
|---|---|---|---|---|---|
| 10 | 空间冲突检测 `check_conflicts()` | `applications/services/conflict.py:100-195` | `base = FlightApplication.objects.filter(status=APPROVED).exclude(flight_area__isnull=True)`，再按 `flight_area__intersects` / 时段重叠过滤 | **无需改** | 基集是实时 queryset，已删申请物理不存在 → 不会被计入冲突；`exclude_self` 只排除自身，与删除无关 |
| 11 | 冲突快照字段 | `applications/models.py` `conflict_snapshot`；`conflict.py:198-202` `apply_check_result()` | 快照是**申请行自身**的 JSON 字段，随申请一同删除 | **无需改** | 不存在「申请删了、快照还残留」的路径；满足 K-02 的「冲突快照等关联数据一并删除」 |
| 12 | 风险 / 预检快照字段 | `compliance/services.py:165-188` `apply_precheck_result()` | `risk_score` / `risk_level` / `risk_factors` / `precheck_json` / `approval_route_json` 均写在申请行上 | **无需改** | 同上，随申请删除 |
| 13 | 规则判定真源 | `compliance/rules.py` `precheck()` / `risk_score()` / `required_material_codes()` | 纯函数，只读载荷与上下文，不持有申请状态 | **无需改（零 diff）** | 硬删除不改变任何规则分支；本块未触碰该文件 |

### 2.3 通知与操作日志（展示载体，不参与判定）

| # | 数据项 | 代码落点 | 结论 | 依据 |
|---|---|---|---|---|
| 14 | 站内通知 `Notification` | `compliance/models.py:14-44`、`:126-130` `notify()` | **无需改** | 通知是独立表，仅在 `dashboard_stats:223-225` 计 unread 用于展示；不进入 `rules.precheck()` 的任何入参或判定 |
| 15 | 操作日志 `OperationLog` | `audit/models.py:6-25`、`audit/services.py:12-35` `log_action()` | **无需改** | `actor` 为 `SET_NULL`，日志无 FK 指向申请（`target_type` / `target_id` 仅字符串）→ 删申请不会连带删日志，符合 K-03；日志不参与合规判定 |

### 2.4 结论汇总

- **需改代码项：0**。所有受影响统计均为实时 queryset 或直接查表，硬删除后自动排除已删申请；无独立缓存表、物化视图或跨表快照需要同步清理。
- **`rules.py`：零 diff**，未新增第二判定入口，未调整 75/55/30 阈值或 CMP-* 规则。
- **风险提示（非代码缺陷）**：`analytics()` 的趋势 / 风险分布 / 利用率是基于「当前库存量」的即时统计。删除一条已批复申请后，历史某日的趋势计数与当日利用率会随之回退。这是 K-02「硬删除」的预期语义，不是统计失真 bug；若 A 在手册中需要说明，可写「统计口径为当前库存，删除申请后历史聚合同步变化」。

## 3. 跨成员对齐（待确认，不代签）

| 对象 | 需确认内容 | 状态 |
|---|---|---|
| B | 「删除后查询自动排除，无需在接口层加过滤」与实现一致 | 待 B 确认 |
| A | 结论回填契约变更说明；可选补「统计口径为当前库存」一句 | 待 A 回填 |

## 4. 验收判据自检

- [x] 影响面清单 15 项，每项有「需改 / 无需改」结论与代码行依据。
- [x] `rules.py` 零改动；未新增第二套判定入口；阈值与 CMP 规则未动。
- [ ] 结论经 B 确认与实现一致 —— **待 B 会签**（C 不代签）。

## 5. 门禁执行状态（本批统一记录，实测）

按任务书 §3 固定顺序执行，当前环境 Docker 容器未启动（`docker ps` 为空），后端不可达（`http://localhost:8000/api` fetch failed）。本批 C 侧零业务代码改动，仅产出会签记录；以下为实测结果，**未达成 358/358，需由 A 在有后端环境统一回归**。

| 编号 | 命令 | 实测 | 结果 |
|---|---|---|---|
| F1 | `npm test` | 61/61（pass 61 / fail 0） | ✅ 通过 |
| F2 | `npm run build` | 双入口构建成功（3.61s） | ✅ 通过 |
| F3 | `npm run verify:closure` | 0 通过 / 1 失败 | ❌ 后端不可达（未启动），非代码失败 |
| F4 | `npm run verify:ui` | 0 通过 / 1 失败 | ❌ 后端不可达（未启动），非代码失败 |
| F5 | `npm run verify:flow` | 20/20 通过 | ✅ 通过 |
| F6 | `npm run verify:boot` | 6 项通过 / 1 失败 | ⚠️ 失败项为「已跳转到 http 开发服务，兜底提示自动隐藏」环境相关断言 |
| B1~B4 | `manage.py test...` / `verify_demo` / `verify_api` / `verify_reference` | 未执行 | ⏸ 需 Docker 后端容器 |
| F7 | `npm run verify:console` | 未执行 | ⏸ 需后端 |
| F8 | `npm run verify:portals` | 未执行 | ⏸ 需后端 |
| F9 | `npm run verify:approval` | 未执行 | ⏸ 需后端 |
| F10 | `npm run verify:live-check` | 未执行 | ⏸ 需后端 + Vite 5173 |
| F11 | `npm run verify:precheck-form` | 未执行 | ⏸ 补充回归，非 14 条门禁 |

结论：**本批不声明 358/358 全绿**；已在后端环境由 A 统一回归后再回填门禁数字。`rules.py` 与全部业务代码零改动，失败项均为环境依赖所致。

## 6. 签字栏

- C（主责）：C（待签署）
- A（评审）：A（待签署）
