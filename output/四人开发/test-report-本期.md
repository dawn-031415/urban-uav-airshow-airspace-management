# 本期测试报告（正式执行版 · G5）

- 报告编号：DAS-DEV-007（内部执行版，不替换 11 份交付文档中的 `07_测试报告.docx`）
- 起草人：A 队长；模板建立：2026-11-28；**正式全量回归执行：2026-11-28**
- 状态：✅ **正式执行完成，14 条命令全绿（最新 418/418，2026-12-08 P07 WARN 出口合入后实测），G5 判据满足**
- 依据：README「验收命令」13 条；任务卡第 5.1 节「全量 12 条门禁」（条数口径差异见下）

> 本报告为 T-A09 产出物，G3 阶段已回填实测基线，G5 正式执行后填入「最终执行结果」与签署。
> **本期不触碰 `output/软件工程全套文档/`，未运行 cleanup.py / build_all.py。**
>
> **2026-11-29 A-R03 更新**：§3 表格保留 11-28 首轮与 11-29 上午二次回归的历史执行记录；最新基线为 `main @ 02bb740` 的 14 条 **339/339**（B-R01 新增 6 条附件下载单测，test 93/93）。历史 310/333 数字作废但保留原记录，最新实测见 §7。

## 1. 报告信息

| 项 | 值 |
|---|---|
| 执行人 | A 队长（集成分支统一执行）；B/C/D 原始输出见各自联调记录 |
| 执行日期 | 2026-11-28（首轮）；**2026-11-29（第2批集成后二次回归，本节为准）** |
| 基线提交 | 首轮 `e7d6f2`；上午二次回归 `aef7690`；**最新 `02bb740`（main，含 B-R01/C-R01 与 D 有效改动）** |
| 执行环境 | Docker Desktop + PostGIS 15 + Django 6.1 容器；Node ≥20.19；Vite dev server 127.0.0.1:5173 |
| 结论 | ✅ **全绿**：后端 170/170 + 前端 169/169 = **339/339**，build 双入口成功；14 条命令含 `verify:live-check` 6/6 |

> **2026-11-29 二次回归说明**：B2-01/02/07/09、DAS-MAP-001（含实时提示补充）、DAS-MAP-002 全部合入 main 后，
> 在统一基线 `aef7690` 重跑 13 条命令并新增实时提示验证。此前 B/C/D 各分支自报基线分裂（77 / 69 / 37 单测）
> 已统一为 **test 77/77、verify_reference 36/36**——以本轮 main 实测为准，分支自报数字作废。
> 合并 5 条分支均 `ort` 自动完成、零冲突；`manage.py check` 无 issue、`makemigrations --check` 无变更。

## 2. 命令条数口径说明（避免与任务卡 12 条混淆）

- 任务卡写「12 条门禁」；README 早期实测为 13 条；**11-29 最新为 14 条**：后端 4 + 前端 10（`npm test` / `build` / `verify:closure` / `verify:ui` / `verify:flow` / `verify:boot` / `verify:console` / `verify:portals` / `verify:approval` / `verify:live-check`）。
- README / 任务书早期段落仍有「33 项 / 12 项 / 13 条 / 310」旧数字，以本节与 §7 的最新口径为准。
- 本报告按 14 条列全，`verify:portals` / `verify:approval` / `verify:live-check` 为后补门禁，一并执行不删条目。

## 3. 全量命令结果表（正式执行）

### 3.1 后端（4 条）

| # | 命令 | 基线项数 | 正式执行结果 | 输出摘要 |
|---|---|---|---|---|
| B1 | `manage.py test compliance applications -v 1` | 93（最新） | ✅ **93/93 通过**（历史 77/77、87/87） | Ran 93 tests — OK；B-R01 新增 6 条附件下载用例 |
| B2 | `manage.py verify_demo` | 14 | ✅ **14/14 通过** | 结果：14/14 通过，0 失败 |
| B3 | `manage.py verify_api` | 20 | ✅ **20/20 通过** | 结果：20/20 通过，0 失败 |
| B4 | `manage.py verify_reference` | 36 | ✅ **36/36 通过** | 含 FR-021 `airspaceUtilization` 独立断言 |
| 环境 | `manage.py migrate --check` | — | ✅ 退出码 0 | 无待应用迁移 |

> 后端合计 **170/170**（最新；历史 147/147、164/164）。

### 3.2 前端（9 条）

| # | 命令 | 基线项数 | 正式执行结果 | 输出摘要 |
|---|---|---|---|---|
| F1 | `npm test` | 51 | ✅ **51/51 通过** | tests 51 / pass 51 / fail 0 |
| F2 | `npm run build` | 双入口 | ✅ **成功** | built in 948ms，index.html + applicant.html |
| F3 | `npm run verify:closure` | 32 | ✅ **32/32 通过** | 自建自清记录 |
| F4 | `npm run verify:ui` | 18 | ✅ **18/18 通过** | 自建区域已清理 |
| F5 | `npm run verify:flow` | 20 | ✅ **20/20 通过** | 内存后端，不写库 |
| F6 | `npm run verify:boot` | 8 | ✅ **8/8 通过** | Edge headless |
| F7 | `npm run verify:console` | 18 | ✅ **18/18 通过** | 四视图 + 双门户，无 JS 异常 |
| F8 | `npm run verify:portals` | 10 | ✅ **10/10 通过** | 角色分流 + 管理员权限 |
| F9 | `npm run verify:approval` | 6 | ✅ **6/6 通过** | 测试申请 #158，批复后已清理 |
| F10 | `npm run verify:live-check` | 6 | ✅ **6/6 通过** | 需先起 Vite 5173；本轮申请 #222 已清理并复测 |

> 前端合计 **169/169**；全项目 **339/339**（最新口径；历史 163/163、310/310）。

### 3.3 执行顺序与残留处置

- F9（`verify:approval`）按约定排在最后；首轮留存已批复申请 **#158**、二次回归留存 **#186**（均已删除，级联附件与审核记录）。
- 二次回归额外跑 `verify:live-check`（**6/6**）：ZONE-A 提示级、越界/禁飞区阻断（含 CMP-ZONE-001/002）、清空后隐藏、零落库。
- 清理前库内共 3 条申请（approve 验证 + 实时提示登录过程），全部删除后 `FlightApplication.objects.count()==0`。
- 清理后复测 B2 **14/14**、B3 **20/20**，确认环境回到干净基线。
- 这是 S-07 问题的标准处置流程，详见 `联调问题清单.md`。

## 4. 闸门判定

| 闸门 | 判据 | 结果 |
|---|---|---|
| G1 | check 过、4 人登录、Bearer /api/ 200、8 条红线 | ✅ 达成 |
| G2 | 单测 ≥40、契约无 TODO、FR 覆盖 | ✅ 最新 93/93、契约 V1.0 无 TODO、FR 26/0/0 |
| G3 | 一条申请走完草稿→批复 | ✅ #141 走完 draft→approved，七状态九迁移通过 |
| G4 | 三条分支评审闭环 | ✅ T-A07 六项检查全通过、打回 0 项 |
| G5 | 14 条全绿 + 交付物齐全 | ✅ **14 条全绿 339/339**；20261129 交付包由 A-R02 重跑 |

## 5. 缺陷与残留（全部闭环）

| 编号 | 现象 | 归属 | 状态 |
|---|---|---|---|
| GAP-01 | FR-017 审核四种决定 | B（T-B06） | ✅ 已核销 |
| GAP-02 | FR-018 附件上传 | B（T-B07） | ✅ 已核销 |
| GAP-03 | FR-021 空域利用率 | C（T-C04） | ✅ 已核销 |
| GAP-04 | FR-025 高德 Key 模式 | D（T-D04） | ✅ 已核销 |
| S-06 | `{id}/precheck/` 方法标注 | A（契约 V1.0 E19 GET） | ✅ 已闭环 |
| S-07 | `verify:approval` 留申请触发 C-04 | 环境残留 | ✅ F9 排最后 + 清理 #158 + 复测全绿 |
| — | G5 期间新发现缺陷 | — | **0 项** |

## 6. 结论与签署

- **结论：最新 14 条验收命令全部通过，339/339 全绿，无阻断级缺陷；G5 判据满足，交付包已于 2026-11-29 重跑（A-R02）。**
- 遗留问题：无阻断项；生产化 R05、剩余单测 R01 等列 `第2批任务清单.md`。
- A 队长签字：A（电子记录）　日期：2026-11-28
- 闸门确认：G1 ✅ / G2 ✅ / G3 ✅ / G4 ✅ / G5 ✅

## 7. 2026-11-29 最新实测（A-R03 回填）

基线：`main @ 02bb740`。执行顺序固定：B1~B4 → F1 / F3~F6 / F8 → F9 approval → F7 console → F10 live-check（先起 Vite 5173）→ F2 build。

| # | 命令 | 实测 |
|---|---|---|
| B1 | `manage.py test compliance applications -v 1` | 93/93 |
| B2 | `manage.py verify_demo` | 14/14 |
| B3 | `manage.py verify_api` | 20/20 |
| B4 | `manage.py verify_reference` | 43/43 |
| F1 | `npm test` | 51/51 |
| F3 | `npm run verify:closure` | 32/32 |
| F4 | `npm run verify:ui` | 18/18 |
| F5 | `npm run verify:flow` | 20/20 |
| F6 | `npm run verify:boot` | 8/8 |
| F8 | `npm run verify:portals` | 10/10 |
| F9 | `npm run verify:approval` | 6/6（申请 #222，已清理） |
| F7 | `npm run verify:console` | 18/18 |
| F10 | `npm run verify:live-check` | 6/6 |
| F2 | `npm run build` | 双入口成功 |

> 合计后端 **170/170**、前端 **169/169**、全项目 **339/339**。后端验证脚本会清空申请，F9 会留已批复申请；本轮先清理 #204 后跑 B2/B3，再跑 F9 留下 #222，清理后复测 B2 14/14、B3 20/20，最终库内 0 条。这是 S-07 的标准处置流程。

## 8. D-R02 条件脚本：verify:amap-modes（不入门禁）

`main @ eb8750f` 合入 D 返工分支 `feature/d-amap-modes-rework` 后，前端新增
`npm run verify:amap-modes`（6 项高德 Key 双模式验证：有 Key 底图挂载 / 坐标转换 /
单次 POST / 闭合 MultiPolygon、无 Key grid 降级、无 JS 异常）。

- A 独立复跑：**6/6 全绿**；同轮 F10 `verify:live-check` 6/6、`npm test` 51/51、
  `npm run build` 双入口成功，申请库 0 条（提交被 CDP `Fetch.failRequest` 拦截）。
- **定位：条件验证脚本，不计入 14 条统一门禁，339/339 基线不变**。理由：脚本依赖 D 本地
  `.env.local` 的有效 Web 端 Key + jscode，未做无 Key 环境跳过逻辑，其他队员机器无法保证全绿。
- 断言口径提醒：最后一项 JS 异常断言实际只覆盖场景 B；Key 字面值检查仅做源码层。
  详见 `A复核_D_R02返工.md` §3~§5。

## 9. 最终端到端实测（2026-11-29）

> 历史口径：本节 339/339 为徽章修复前的实测；修复 verify:console 后最新基线为 **341/341**（见 §10）。

按用户要求做最后一次检查：14 条回归重跑 **339/339**（后端 170、前端 169，构建双入口成功），
另用虚构数据走真实 HTTP 全链路 **13/13**：登录、独立预检、草稿、E19 申请单预检、附件上传与
API 流式下载、提交、管理员队列与批复、备案编号、审核记录、操作日志、同时间同区域冲突 409。
测试申请与附件已清理，库内申请 0 条；FR-001~026 全覆盖、契约无 TODO、makemigrations 一致。
完整明细与首轮失败诊断见 `端到端功能实测_20261129.md`。


## 10. 待审批徽章缺陷修复（2026-11-29）

- **缺陷**：内部工作台顶部「待审批」徽章显示 `undefined`。根因：`frontend/src/main.js`
  的 `refreshReviewInbox()` 用 `const { count } = await applicationService.reviewQueue()`，
  但 `reviewQueue()` 经 `listPaged` 返回的是**申请数组**，无 `count` 字段 → 解构为 undefined。
- **修复**：改为 `const queue = ...; const count = Array.isArray(queue) ? queue.length : (queue?.count ?? 0)`，
  兼容数组与分页对象两种返回。
- **补测**：`frontend/scripts/verify-console.mjs` 采集徽章文本与横幅计数，新增 2 条断言：徽章匹配
  `^待审批 \d+$` 且数字等于页面内带 token 实读的 `/api/applications/review-queue/` 队列条数；
  横幅计数与徽章一致。`verify:console` 由 **18 → 20 项**。
- **实测**：队列 0 条显示「待审批 0」、队列 1 条显示「待审批 1」，两种场景断言均通过；
  单测 51/51、verify:flow 20/20、build 双入口成功、后端 93/14/20/43、approval 6/6（残留已清理）。
- **基线变更**：14 条由 339/339 → **341/341**（前端 169→171，console +2）；历史 339 见 §7，标注作废。

## 11. 登录常驻与申请者注册审核补充验收（2026-11-30）

> 需求来源：用户反馈「关掉终端后登录功能没用了」「缺少用户注册功能」。
> 用户拍板口径：Vite 后台常驻 + 仅申请者自助注册 + 管理员审核激活 + 最小字段。

- **运行方式**：新增 `start-frontend-background.bat` / `stop-frontend-background.bat` 与
  `frontend-bg.ps1`（纯 ASCII + CRLF），以分离进程方式运行 Vite，写 PID 与日志；
  关闭命令行后 `127.0.0.1:5173` 仍可达，停止脚本静默处理无效 PID。
- **后端**：新增 `/api/auth/register/`（最小字段、角色固定 applicant、`is_active=False`、
  `registration_status=pending`）、`/api/auth/registration-status/`、
  `/api/auth/registrations/`（管理员）、`/api/auth/registrations/{id}/review/`；
  migration `accounts/0002_user_registration_status.py`；激活/驳回均写站内通知。
- **前端**：申请者门户新增注册表单与状态提示；内部工作台「运行概览」新增仅管理员可见的
  「注册账号审核」卡片；`src/views/account-review.js` 负责列表与激活/驳回。
- **实测**：真实 HTTP 注册 → 查状态(pending) → 未激活登录 401 → 管理员列表 → 激活 →
  查状态(approved) → 登录 200 → `/auth/me/` 角色 applicant，9 步全通过；
  测试账号与通知已清理。
- **回归**：后端 `test accounts compliance applications` **100/100**、`verify_demo` 14/14、
  `verify_api` 20/20、`verify_reference` 43/43（合计 **177/177**）；前端 `npm test` **55/55**、
  `verify:flow` 20/20、`verify:ui` 18/18、`verify:closure` 32/32、`verify:boot` 8/8、
  `verify:approval` 6/6、`verify:console` 20/20、`verify:portals` 10/10、
  `verify:live-check` 6/6（合计 **175/175**），`npm run build` 双入口成功。
- **基线变更**：14 条由 341/341 → **352/352**（后端 +7 单测、前端 +4 单测）；
  历史 341（徽章修复后）与 339 均作废但保留记录。

## 12. FR-030 预审结果与表单修复补充验收（2026-12-01）

> 需求来源：用户反馈「申请者端合规预审结果没有显示」「新建申请界面点先做合规预审后会把填写信息全部删除」。
> 用户四项选择：结果在按钮下方原位展开；切视图/刷新保留表单；宽松预审、不强制提交；修订现有 4 份任务书追加分工。

- **代码修复**：`applicant.html` 将 `apFormResult` 移入 form 并紧随 `apBtnPrecheckForm`，新增 `apBtnClearForm`；
  `applicant-portal.js` 增加 `collectFormLoose()`、sessionStorage 暂存 `das.applicant.form.v1`、
  `statusLockUntil`（8 秒）、结果滚动高亮、切视图不再 `resetForm()`；`applicant.css` 增加高亮动画。
  后端接口、状态机与 `rules.py` 判定真源零改动。
- **单测**：新增 `frontend/tests/precheck-form.test.js` 6 项源码级断言，`npm test` 由 55 → **61/61**。
- **浏览器实测**：新增 `frontend/scripts/verify-precheck-form.mjs`（`npm run verify:precheck-form`），
  覆盖结果原位展开、预审后表单不丢、状态栏保留结论、切视图保留、刷新恢复、显式清空、宽松预审；
  **8/8 通过**。该项为补充回归，不计入 14 条固定门禁。
- **全量回归**：后端 `test accounts compliance applications` **100/100**、`verify_demo` 14/14、
  `verify_api` 20/20、`verify_reference` 43/43（合计 **177/177**）；前端 `npm test` 61/61、
  `verify:flow` 20/20、`verify:ui` 18/18、`verify:closure` 32/32、`verify:boot` 8/8、
  `verify:approval` 6/6、`verify:console` 20/20、`verify:portals` 10/10、
  `verify:live-check` 6/6（合计 **181/181**），`npm run build` 双入口成功。
- **清理**：回归产生的申请 #329 与关联记录已删除；库内 0 申请 / 0 附件；无本轮新增测试账号残留。
- **基线变更**：14 条由 352/352 → **358/358**（前端 `npm test` +6）；历史 352/341/339 作废但保留记录。

## 13. 2026-12-04 申报辅助工具增量 · 门禁口径（含 2026-12-07 实测）

> 口径来源：`_事实基线.md` §6（K-22~K-30）、`api-contract.md` V1.4、`fr-trace.md`（40 行）。
> 本节记录 A 侧文档交付时的起算基线：当时 12 条待补、业务代码尚未实施，14 条按 **358/358** 起算，
> 不把 358/358 写成已包含新增测试的结果。2026-12-07 D 的 FR-033 合入后实测 **361/361**，
> 待补降至 11 条，详见 §13.1。

- 契约：V1.1 → V1.4，主表仍以 `urls.py` 实测 20 条 / README 映射 35 行为准；§7 的 6 条规划端点未注册。
- FR 追踪：40 行，已覆盖 28 / 待补 12；待补为 FR-028/029、FR-031~040。
- 手册：内容稿 §1.1 定位声明、§3.6 自检与材料清单、§5.4 申报包与审核员管理规划均已标注「待实施」。
- 旧「官方审批模拟平台」分析已加归档声明，不再作为实施依据。
- **实测数字（2026-12-07 A 复跑，全绿）**：
  - 后端 B1 `test accounts compliance applications` **100/100**；B2 `verify_demo` **14/14**；B3 `verify_api` **20/20**；B4 `verify_reference` **43/43**（合计 **177/177**）。
  - 前端 F1 `npm test` **61/61**；F3 `verify:closure` **32/32**；F4 `verify:ui` **18/18**；F5 `verify:flow` **20/20**；F6 `verify:boot` **8/8**；F7 `verify:console` **20/20**（截图关闭）；F8 `verify:portals` **10/10**；F9 `verify:approval` **6/6**；F10 `verify:live-check` **6/6**（合计 **181/181**）；F2 `npm run build` 双入口成功。
  - 14 条门禁实测 **358/358**（后端 177 + 前端 181），与当时基线一致；补充回归 F11 `verify:precheck-form` **8/8**，不计入门禁。
  - **清理记录**：F9 生成的申请 #341 已硬删除；残留测试账号 `123123` / `applican01`（2026-11-30 / 12-01 遗留，无关联申请）及其 2 条通知已删除；清理后仅保留 4 个演示账号与 2 份历史演示申请 #330 / #331（2026-12-01，按日期隔离保留）。清理后复测 B2 14/14、B3 20/20 全绿。
  - **结论**：本轮 A 侧文档交付未改业务代码，新增测试尚未编写；358/358 为**起算基线实测值**，不是含 FR-031/032 与 FR-033~040 新测试的数字。B/C/D 实施并追加测试后须按实测重设并同步本文档、README、手册与覆盖矩阵。

### 13.1 2026-12-07 C/D 分支合入后的全量复跑

- **合入内容**：`feature/c-12-04-signoff`（C 六块会签，6 个文档 / +508 行）与 `feature/d-fr030-positioning`（D 的 FR-030 复核与 FR-033 双门户文案，33 文件 / +535 -359）均以 `--no-ff` 合并进 main，无冲突。
- **门禁实测**：后端 100 + 14 + 20 + 43 = **177/177**；前端 `npm test` **64/64**（FR-033 新增 3 项）+ 32 + 18 + 20 + 8 + 20 + 10 + 6 + 6 = **184/184**；14 条合计 **361/361** 全绿，F2 双入口构建成功，F11 补充回归 **8/8**。
- **FR 状态变更**：FR-033 由「待补」转「已覆盖」（`fr-trace.md` 统计 29 / 11）；其余 11 条仍待补。C 的会签为文档产出，不单独改变 FR 状态。
- **清理**：F9 生成的申请 #359 已硬删除，复测 B2 14/14、B3 20/20；库内保留 4 个演示账号与 #330 / #331 两份历史演示申请（按日期隔离）。
- **A 复核结论**：D 的文案改造未改 `roles.js` 权限判断与 7 态状态机，`rules.py` 零 diff；C 会签表所列双门户声明文案与 D 实现措辞不同，二者均符合 K-22，A 保留 D 实现并要求 C 补签该项；PDF 页脚仍按 C 定稿逐字执行。后续 11 条待补须由 B/D 实现后按实测重设门禁。

### 13.2 2026-12-08 B 侧后端合入后的全量复跑

- **合入内容**：`feature/cxl-b-backend`（9 次提交、23 文件 / +1858 -6）以 `--no-ff` 合并进 main，基于 7d83fed，无冲突。
- **落地功能**：cancel-hard 硬删除取消（14 测试）、审核员创建/停用/启用（9 测试）、FR-030 宽松预审载荷兼容（3 测试，后端零改动）、drone_total 一致性校验 + 两类附件类别（6 测试，迁移 0006）、申报包 PDF 导出（5 测试，reportlab 4.5.1）、申报要素 7 字段 + CredentialInfo owner 隔离 + WARN 文案（9 测试，迁移 0007）。
- **依赖与环境**：重建 backend 镜像安装 `reportlab>=4.2,<5`（实测 4.5.1）；`manage.py migrate` 应用 0006/0007 均 OK。
- **门禁实测（A 按固定顺序全量复跑，全绿）**：
  - 后端 B1 `test accounts compliance applications` **146/146**（基线 100 + B 新增 46）；B2 `verify_demo` **14/14**；B3 `verify_api` **20/20**；B4 `verify_reference` **43/43**（合计 **223/223**）。
  - 前端 F1 `npm test` **64/64**；F3 `verify:closure` **32/32**；F4 `verify:ui` **18/18**；F5 `verify:flow` **20/20**；F6 `verify:boot` **8/8**；F7 `verify:console` **20/20**（截图关闭）；F8 `verify:portals` **10/10**；F9 `verify:approval` **6/6**；F10 `verify:live-check` **6/6**（合计 **184/184**）；F2 `npm run build` 双入口成功。
  - 14 条门禁实测 **407/407**（后端 223 + 前端 184）；补充回归 F11 `verify:precheck-form` **8/8**，不入门禁。
- **清理**：F9 生成的申请 #377 已硬删除；库内保留 4 个演示账号与 #330 / #331 两份历史演示申请（按日期隔离），credentials / attachments 均为 0；清理后复测 B2 14/14、B3 20/20。
- **FR 状态变更**：FR-028/029/031/032/034/037/038/039 共 8 条转「已覆盖」（后端落点 + 46 项新增测试），追踪统计 37 / 3；契约升 V1.5（主表 23 条、映射 41 行）。
- **A 复核发现（3 条待补，不得标已覆盖）**：`selfcheck_warnings()` 的 `missing_fields` / `ground_safety_unconfirmed` / `attachment_uploaded` 三条仅在 `rules.py` 定义 + 单测直调，未接入 Serializer 计算字段或任何 API 出口 → FR-035（申报要素自检清单）、FR-040（地面安全自检提示）缺「可执行验收命令」判据；FR-036（材料清单对照表）前端无落点。需 B 补 WARN 出口、D 补前端自检区后再核销。
- **红线复核**：`git diff main...feature/cxl-b-backend -- backend/compliance/rules.py` 仅追加 `selfcheck_warnings()` 纯文案函数；75/55/30、maxFormationCount=1500、ATTACHMENT_TO_MATERIAL 零改动；所有 WARN 不进 BLOCK 分支。

### 13.3 2026-12-08 P07 WARN 出口合入后的全量复跑

- **合入内容**：`feature/b-warn-api-exit`（1 提交、4 文件 / +338）以 `--no-ff` 合入 main，基于 e999012，零冲突；`git diff e999012..HEAD -- backend/compliance/rules.py` 输出为空。
- **落地功能**：申请详情新增 `declaration_hint` / `ground_safety_hint` / `attachment_hint` 三个只读 `SerializerMethodField`，把 `selfcheck_warnings()` 的 `missing_fields` / `ground_safety_unconfirmed` / `attachment_uploaded` 三条文案接入 API（+47 行）；未触发返回 `level=INFO` / `code=null` + 中性文案；全部 WARN/INFO 不产 BLOCK；文案逐字取自规则真源，不改写、不写库、不重跑规则。
- **核销命令（A 实测）**：`docker compose exec -T backend python manage.py test applications.tests.WarnApiExitTests -v 1` → **11/11 OK**。
- **门禁实测（A 按固定顺序全量复跑，全绿）**：
  - 后端 B1 `test accounts compliance applications` **157/157**（基线 146 + P07 的 11）；B2 `verify_demo` **14/14**；B3 `verify_api` **20/20**；B4 `verify_reference` **43/43**（合计 **234/234**）。
  - 前端 F1 `npm test` **64/64**；F3 `verify:closure` **32/32**；F4 `verify:ui` **18/18**；F5 `verify:flow` **20/20**；F6 `verify:boot` **8/8**；F7 `verify:console` **20/20**（截图关闭）；F8 `verify:portals` **10/10**；F9 `verify:approval` **6/6**；F10 `verify:live-check` **6/6**（合计 **184/184**）；F2 `npm run build` 双入口成功。
  - 14 条门禁实测 **418/418**（后端 234 + 前端 184）；补充回归 F11 `verify:precheck-form` **8/8**，不入门禁。
- **清理**：F9 生成的申请 #395 已硬删除；库内保留 4 个演示账号与 #330 / #331 两份历史演示申请（按日期隔离）；清理后复测 B2 14/14、B3 20/20。
- **FR 状态变更**：FR-035（申报要素自检清单）、FR-040（地面安全自检提示）由「待补」转「已覆盖」（代码落点 + 11 项可执行验收命令），追踪统计 37/3 → **39/1**；唯一待补 FR-036（材料清单可视化对照表）为纯前端、属 D。
- **红线复核**：`rules.py` 零 diff；75/55/30、maxFormationCount=1500、ATTACHMENT_TO_MATERIAL 零改动；三条新 WARN 不进 BLOCK 分支，附件仍只留档、勾选地面安全不进规则入参。
- **D 联调口径**：前端自检区直接读申请详情三个新字段渲染，不复制文案；附件上传不改变预审结论展示；FR-036 对照表另做。

### 13.4 2026-12-09/10 C 补签闭合（纯文档，门禁不变）

- **合入内容**：`feature/c-disclaimer-signoff`（C 本人补签，1 提交 / 1 文件 / +26 -8）以 `--no-ff` 合入 main，基于 13bd74c，零冲突。
- **闭合事项**：§13.1 A 复核结论中「待 C 补签」的双门户声明措辞差异已由 C 本人于 2026-12-09 补签——认可 D 实现文案为双门户首屏声明最终口径，§2.2 初稿不再作为逐字要求；PDF 页脚仍按 C §2.1 逐字执行。
- **代码文案核对（A 实测）**：`backend/applications/services/export_service.py` `FOOTER_DECLARATION = "辅助工具，不产生行政许可；正式审批以官方渠道为准"` 与 C §2.1 一致；`frontend/index.html` / `applicant.html` 的 `.tool-disclaimer` 文案与 C §7 记录一致。
- **引用校正**：C 记录 §7 原引用的 `A侧_*.md` 三个文件名不存在（实际为 `A复核_*.md`），A 集成复核时只校正文件名与章节号，未改动 C 的补签结论与范围。
- **门禁影响**：零。本次为纯文档补签，不触及代码、不新增测试；14 条门禁仍为 **418/418**（后端 234 + 前端 184），F11 8/8，无需重跑。
- **剩余待补**：FR-036 材料清单对照表（纯前端属 D），以及 D 前端自检区读取 P07 三个新字段、B 侧 8 个后端入口的前端联调。远端当前无 D 的新分支。

### 13.5 2026-12-10 D 前端增量合入后的全量复跑

- **合入内容**：`feature/d-cancel-reviewers`（D 侧 12-04 前端增量七块，1 提交 / 22 文件 / +1059 -62）以 `--no-ff` 合入 main，基于 13bd74c，A 侧已先合入 C 补签（2295f00），合并预检零冲突。
- **落地功能**：§2.1 cancelHard 硬删除取消 + 原因弹窗（WARN 不 BLOCK）；§2.2 管理员内部预审员管理卡片（仅 admin 可见，创建/停用/启用闭环）；§2.5 多机型动态行 1~10 行 + 合计一致性校验；§2.6 草稿附件上传区（`pilot_license`/`uav_license`，提交后只读）；§2.8 申报包 PDF blob 下载 + 附件目录 + 自检区 + 材料清单对照表（FR-036 核销）；§2.9 证件复用 + 五个 hint 字段展示，全部 WARN 不 BLOCK。
- **依赖改动**：`http.js` 新增 `getBlob`（二进制不误走 JSON 解析）；新增 `src/api/credentials.js`、`src/views/reviewer-management.js`、`tests/d-increments.test.js`（7 项）。
- **门禁实测（A 按固定顺序全量复跑，全绿，与 D 自测一致）**：
  - 后端 B1 `test accounts compliance applications` **157/157**；B2 `verify_demo` **14/14**；B3 `verify_api` **20/20**；B4 `verify_reference` **43/43**（合计 **234/234**）。
  - 前端 F1 `npm test` **71/71**（D 新增 7 项）；F3 `verify:closure` **32/32**；F4 `verify:ui` **18/18**；F5 `verify:flow` **20/20**；F6 `verify:boot` **8/8**；F7 `verify:console` **23/23**（20→23，新增角色守卫/管理员卡片/取消弹窗与动态行断言，截图关闭）；F8 `verify:portals` **10/10**；F9 `verify:approval` **6/6**；F10 `verify:live-check` **6/6**（合计 **194/194**）；F2 `npm run build` 双入口成功。
  - 14 条门禁实测 **428/428**（后端 234 + 前端 184→194）；补充回归 F11 `verify:precheck-form` **8/8**，不入门禁。
- **清理**：F9 生成的申请 #413 已硬删除；库内保留 4 个演示账号与 #330 / #331 两份历史演示申请（按日期隔离），credentials / attachments 均为 0；复测 B2 14/14、B3 20/20。
- **FR 状态变更**：FR-036（附件与材料清单联动）由「待补」转「已覆盖」——`materialChecklistHTML` 按已上传/建议补充只读展示，不显示「材料已核验」、不参与预审；追踪统计 39/1 → **40/0，全部覆盖**。
- **红线复核**：`git diff 13bd74c..HEAD -- backend/` 与 `backend/compliance/rules.py` 零 diff；前端未复制 75/55/30、maxFormationCount 等阈值，判定真源仍唯一在 `rules.py`；WARN 字段前端只做 `level`/`message` 归一化展示，不新增 BLOCK。
- **A 集成修正**：D 分支基于 13bd74c，记录中「C 补签仍待回填」为信息滞后（C 已于 12-09 补签并合入），A 已校正；`fr-trace.md` §口径行遗漏的 418→428 演进、README 历史章节索引同步补齐。
- **截图说明**：D 记录列出的 22~25 / 33~35 等截图为 D 本地产物，按 `.gitignore` 的 `/output/*` 规则不入库（仓库内截图数为 0，含历史截图），不影响门禁；如需归档须由 D 另行交付。
