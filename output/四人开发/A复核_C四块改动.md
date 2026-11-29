# A 复核｜C 侧第2批四块改动（T-C07 / B2-03 / B2-05 / B2-08）

> **历史快照（2026-11-29）**：本文结论与第 6 节遗留清单为复核当时状态；其中「T-C07 待拍板 / 会签空缺 / C 任务书未入库 / 交付包过期 / B2-04 未完成 / FR-026 待补 / B 两项待定夺」均已完成闭环。最新口径以 `未完成任务分析.md` §6.3 与 `test-report-本期.md` §7 为准。正文按原样保留。

- 复核角色：A 队长（代 QA 门禁）
- 复核日期：2026-11-29
- 复核基线：本地 `main` 快进对齐远端 `0de1232`（C 的 4 个 merge 提交，13 文件 / +956 行）
- 复核方式：`git diff 467a7f7..0de1232` 逐行审阅 + 合并后统一重跑附录 A 全部验收命令
- 结论：**四块均通过复核，可保持在 `main`**；T-C07 的 A 决策仍需队长本人拍板。

---

## 1 统一重跑结果（以本次实测为准）

C 三个分支分别自报 310 / 326 / 311，数字来自各自基线，合并后未统一重跑。本次在 `0de1232` 上实测如下：

| 编号 | 命令 | 实测 | 结果 |
|---|---|---|---|
| B1 | `python manage.py test compliance applications -v 1` | Ran 87 tests | OK（87/87） |
| B2 | `python manage.py verify_demo` | 14/14 | 通过 |
| B3 | `python manage.py verify_api` | 20/20 | 通过 |
| B4 | `python manage.py verify_reference` | 43/43 | 通过 |
| F1 | `npm test` | 51/51 | 通过 |
| F2 | `npm run build` | 双入口构建成功 | 通过 |
| F3 | `npm run verify:closure` | 32/32 | 通过 |
| F4 | `npm run verify:ui` | 18/18 | 通过 |
| F5 | `npm run verify:flow` | 20/20 | 通过 |
| F6 | `npm run verify:boot` | 8/8 | 通过 |
| F7 | `npm run verify:console` | 18/18 | 通过（见 2.1） |
| F8 | `npm run verify:portals` | 10/10 | 通过 |
| F9 | `npm run verify:approval` | 6/6 | 通过 |
| F10 | `npm run verify:live-check` | 6/6 | 通过（见 2.2） |

合计：后端 164 项 + 前端 169 项 = **333 项，0 失败**。
数字差异说明：B1 由 C 自报的 86 增为 87，是 B2-08 新增的等价性护栏用例在合并后同时生效；其余与 C 的自报一致。

---

## 2 实测过程中的两项环境性发现（非代码缺陷）

### 2.1 `verify:console` 首次 16/18：验收脚本存在数据顺序依赖

首次执行时两项失败：「申请总量应来自真实后端且大于 0」「申请者应能看到自己的申请」。查询演示库确认 `FlightApplication.objects.count() == 0`：B2/B3/B4 三个后端脚本自身会清理其创建的申请，导致随后运行的工作台验证取到空库。

处理：先执行 `npm run verify:approval`（留下一份已批复演示申请），再执行 `verify:console`，结果 18/18。**判定为脚本执行顺序问题，不是前端或后端缺陷**。建议验收说明固定顺序：后端 B1~B4 → 前端 F1/F3~F6/F8 → F9 approval → F7 console → F10 live-check → F2 build。

### 2.2 `verify:live-check` 需要外部 Vite dev server

脚本默认访问 `http://127.0.0.1:5173/applicant.html`，自身不启动 Vite；未启动时报「等待超时：申请者工作台显示」。补起 `npm run dev -- --host 127.0.0.1 --port 5173 --strictPort` 后 6/6 通过。属于脚本前置条件，非功能回归。

---

## 3 分块复核意见

### 3.1 T-C07 风险阈值缺陷影响评估 —— 通过（待 A 决策）

- 硬约束遵守：`git diff` 显示判定真源 `rules.py` 本次唯一改动在 `check_slot_capacity()` 的候选筛选（B2-08），与阈值无关；`risk_score()` 的 75/55/30 未动。
- 证据充分：读取点核查、10 个 score 样本新旧对照、受影响文件/用例/文档清单、方案 A/B 成本对比均给出可复查的路径与行号。
- 方案 B（判定不变，两个配置键标为展示/预留）与当前冻结口径及 333 项实测一致，复核人认同 C 的推荐。
- **决策状态：A 队长已于 2026-11-29 确认采纳方案 B，并回填 `T-C07_影响评估.md` 第 162 行；本复核签署栏已于 A-R04 完成签署。**

### 3.2 B2-03 规则级单测补齐 —— 通过

- 行数核验：`compliance/tests.py +80/-0`、`applications/tests_conflicts.py +36/-0`、`verify_reference.py +44/-1`；唯一的删除行是 import 扩展（`DEFAULT_CONFIG` → `DEFAULT_CONFIG, normalize_application, risk_score`），未删除或弱化任何既有断言。
- 9 条新增用例均标注 FR 编号，覆盖 MultiPolygon、时间倒置、高度边界、必填文本、score 30/55/75 边界与 C-01/C-05/C-08 冲突。
- `verify_reference` 36 → 43 全部在本次统一重跑中通过。
- 说明：B2-03 文档中的「86/86」为当时分支基线；合并后因 B2-08 的护栏用例，实测为 87/87，不构成不一致。

### 3.3 B2-05 参考 PDF 中文文案核实 —— 通过（按未取得原件结案）

- 指定原件《江西低空运行平台_源代码_前30页和后30页.pdf》确实不在仓库/历史/交付包/本机，按任务书 V1.1 的兜底口径结案正确。
- `rules.py` 文案零改动，`REFERENCE_TEXT_GAP` 与 `/api/rules/` 的 `textGap` 仍一致；明确声明另一份需求分析 PDF 不是指定原件、未作为依据，避免了冒充原文。
- 后续若取得原件，应另开逐字核对任务，不在本块夹带。

### 3.4 B2-08 大量多边形相交性能优化 —— 通过

代码改动仅三处：`geometry.py` 新增 `intersects_any()` 并导出；`intersecting_zones()` 改调布尔接口；`rules.check_slot_capacity()` 的候选筛选改调布尔接口。

语义等价性复核：

| 对比项 | `intersects()["intersects"]` | `intersects_any()` | 判定 |
|---|---|---|---|
| 整体外接框否定 | 有 | 有 | 一致 |
| 平面化基准纬度 `origin_lat` | 两 bbox 重叠区纬度中值 | 同 | 一致 |
| 面积判定 | 累加后 `> 1e-6` | 逐对累加，超阈值立即返回 | 一致（提前返回不改变布尔值） |
| 边界相交 | `boundaries_intersect` | 同 | 一致 |
| 逐环 bbox 预筛 | 无 | 有 | 只跳过 bbox 不相交的环对，其交集面积必为 0，不产生漏判 |

- 使用范围受控：只替换「仅需候选集/布尔」的两处调用；需要 `areaM2`/`overlapRatio`/`touchOnly` 的完整 `intersects()` 保持原样，没有形成第二套判定入口。
- 护栏：`GeometryTests::test_intersects_any_matches_full_intersects` 覆盖 6 组对照；C 提供的三档数据集（100/500/1000 部件）优化前后判定摘要哈希一致，P95 分别下降 53.3% / 80.0% / 82.7%（仅代表本机 20 次采样实测，不作环境承诺）。
- 未引入 Shapely 等新依赖，未升级生产依赖；合并后 333 项回归全绿。

---

## 4 遗留事项（不在本次复核范围，需后续处理）

1. **流程偏差**：C 的四个分支自行合并 `main`，未经 A 的 feature 分支评审。本次已补做合并后代码复核，建议在 `CONTRIBUTING.md` 或任务卡中重申「队员分支→A 评审→A 合入」。
2. **会签空缺**：`L-04 会签` 的 C、D 栏仍空；C 任务书目录 `output/四人开发/C任务书/` 尚未提交到仓库。
3. **交付包过期**：现有 zip 不含地图选区实时提示、第2批任务卡与 C 的四块成果，需重跑交付脚本。
4. **A 侧文档**：B2-04 外部对接预留方案未完成；契约 V1.0 与 `fr-trace.md` 待补 FR-026 申请者选区交互说明。
5. **B 的两项待定夺**：附件是否流式下载、HSTS 证书注入，仍悬而未决。

---

## 5 签署

- 复核执行：A 侧技术支持（基于仓库实测与逐行 diff）
- A 复核（代 QA 门禁）：A 队长（待签署）　　日期：2026-11-29
- T-C07 决策：A 队长 2026-11-29 确认采纳方案 B（判定维持 75/55/30，两配置键为展示/预留键），已回填 `T-C07_影响评估.md` §7
