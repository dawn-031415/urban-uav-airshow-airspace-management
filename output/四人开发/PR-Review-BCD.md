# PR Review 结论（B / C / D 三条分支 · T-A07 / G4）
> 历史记录：文中 310/310（及 333/333）为当时基线，2026-11-29 统一口径为 **339/339**（14 条命令，`main @ 02bb740`），见 `test-report-本期.md` §7 与 `未完成任务分析.md` §6.3；T-C07 已决策采纳方案 B。


- 评审人：A 队长
- 评审日期：2026-11-28
- 评审基线：`main@dff9c00` → `origin/feature/*`（`git fetch --all` 后取最新）
- 评审依据：A 任务卡 T-A07（6 项检查）、`00_阶段计划与红线.md` 8 条技术红线、四人独占边界
- 结论：**三条分支全部「通过」，打回项 0 项**

---

## 1. 六项检查口径与汇总

| # | 检查项 | B | C | D |
|---|---|---|---|---|
| 1 | 是否绕过 `transition()` 直改状态 | ✅ 无 | ✅ 无（7 处 `status=` 均在 `tests_conflicts.py` 测试构造，业务代码 0 处） | ✅ 无（`status=0` 是 ApiError 网络标记，非状态机） |
| 2 | 是否新增 `.vue` / mock 接口 | ✅ 无 | ✅ 无 | ✅ 无（新增 `*.test.js` 测试文件，非产品 mock） |
| 3 | 迁移是否随模型提交 | ✅ 未改 models.py（不适用） | ✅ 未改 models.py（不适用） | ✅ 无后端模型改动（不适用） |
| 4 | 是否夹带 `.env.local` / 有效 Key | ✅ 无 | ✅ 无 | ✅ 无（仅文档说明 `.env.local` 未入库） |
| 5 | `PANEL_IDS` 是否被改回 `${view}Panel` 拼接 | ✅ 未触碰前端 | ✅ 未触碰前端 | ✅ 未改 `main.js`；新增测试反而锁定显式映射 |
| 6 | `start-*.bat` 编码是否变化 | ✅ 未改 bat | ✅ 未改 bat | ✅ 未改 bat |

## 2. 分分支结论

### 2.1 `feature/B-contract-params` — ✅ 通过

- 提交 4 条：`8f7e6bc`（B01/B02 文档）、`2180e6f`（B03 R04 整改）、`c7eecfb`（B04 入出参）、`8184bd8`（B06/B07 断言）。
- 改动 5 files，+928/-4：`backend/airspace/admin.py`、`backend/applications/tests.py` + 3 份内部文档。
- **R04 整改复核**：`ReadOnlyBoundaryGISModelAdmin` 将 `boundary` 设为只读、禁 add、以 GeoJSON 文本展示，移除 `GISModelAdmin` 默认的 OSM 底图组件；符合红线 8「不含底图」与「区域写入统一走前端 / API」。
- 6 项检查全通过，无打回项。
- 备注：B04 文档落在 A 独占目录，按 A 的 `B_D_催办与交接说明.md` 约定为「独立文件交 A 合并」，已合入集成分支，**不判越界**。

### 2.2 `feature/C-setup` — ✅ 通过

- 提交 3 条：`6d3c7bf`（22 条冲突单测）、`a83773d`（算法基线 + 真源对照）、`1013edd`（边界单测 + FR-021 核销）。
- 改动 5 files，+661/-1：`applications/tests_conflicts.py`、`compliance/tests.py`、`verify_reference.py` + 2 份文档。
- **红线 2 专项复核**：`grep 'status=FlightApplication.Status'` 命中 7 处，**全部位于 `applications/tests_conflicts.py`**，是测试数据构造；`compliance/tests.py` 与 `verify_reference.py` 命中 0 处。业务代码未绕过 `transition()`。
- **FR-021 核销复核**：`verify_reference.py:176` 新增 `airspaceUtilization` 独立断言，校验字段齐全、类型为 int、percent 在 0~100 且与 used/capacity 一致。
- 6 项检查全通过，无打回项。

### 2.3 `feature/D-frontend-baseline` — ✅ 通过

- 提交 5 条：`338d4ac`（D03/D04）、`d735268`（GAP-03 同步）、`22b8458`（D05）、`53b49b3`（D06）、`2493c9f`（D07/D08）。
- 改动 9 files，+1031/-11：`.gitignore`、`frontend/README.md`、`frontend/src/api/http.js`、2 个测试文件 + 4 份内部文档。
- **`.gitignore` 复核**：`output/` → `/output/*` + `!/output/四人开发/`，与 A 分支 `aaf9116` 的放行规则一致，属必要同步，未放行 `.env.local`。
- **`http.js` 复核**：仅将网络异常提示补为「请检查后端服务是否已启动，或代理配置是否正确」，`ApiError status=0` 语义不变，未引入 mock 接口或假 token。
- **红线 5 专项复核**：未改 `frontend/src/main.js`；新增 `boundary.test.js` 中反而加入显式断言「PANEL_IDS 显式映射、areas→areaPanel 单数、非 `${view}Panel` 拼接」。
- 6 项检查全通过，无打回项。

## 3. 独占边界复核

| 规则 | 结果 |
|---|---|
| B 不动 `conflict.py` / `compliance/` | ✅ B 分支 diff 无上述路径 |
| C 不动 `applications/tests.py` | ✅ C 分支只新增 `tests_conflicts.py`，未改 B 的 `tests.py` |
| D 不动后端 | ✅ D 分支 diff 无 `backend/` 路径 |
| 文档交 A 合并 | ✅ B/C/D 的内部文档均已随集成分支合入 |

## 4. 合并后验证（集成证据）

三条分支与 A 分支已全部合入 `feature/integration`，无冲突。合并后实测：
- 后端 **147/147**、前端 **163/163**、全项目 **310/310**；
- T-A05 一条申请走完 draft→submitted→approved，七状态九迁移通过（G3 ✅）；
- 13 条验收命令无红项。

## 5. 结论

- **B / C / D 三条分支：全部通过，无打回项。**
- G4 判据「三条分支 Review 完毕 + 问题清单关闭 + 内部文档数值一致」中的「Review 完毕」已满足；
  问题清单 0 产品缺陷、10 项非缺陷全部闭环；内部文档数值已与实测对齐（见 `test-report-本期.md`）。
- 本结论已同步写入 `联调问题清单.md` 第 7 节。