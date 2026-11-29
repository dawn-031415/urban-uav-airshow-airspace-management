# D-R02 · 高德 Key 双模式条件验证（B2-06 收尾）

> **返工说明（2026-11-29）**：本记录按 `output/四人开发/D分支返工说明_DAS-REM-D-001.md` 的 R4 口径重写。原分支 `feature/d-amap-key-verify` 从旧基线切出，脚本因与 main 的 `verify:live-check` 同名（断言不同）未摘取；本次从最新 `origin/main` 重切分支，以 `verify:amap-modes` 独立脚本补齐双模式自动化，不动主线 F10。

- 任务编号：DAS-REM-D-001 / D-R02（接续 B2-06）
- 分支：`feature/d-amap-modes-rework`（从 `origin/main@8e1b7d9` 切出）
- 执行人：D 前端全端（MyAan10）
- 实际完成日期：2026-11-29
- 结案结论：**有 Key 路径已完整验证通过；无 Key 降级同步验证通过。** 非环境受限分支。

## 1. 输入与口径

| 项 | 说明 |
|---|---|
| Key 状态 | `frontend/.env.local` 存在且配置有效 Web 端 JS API Key + jscode（VITE_AMAP_KEY / VITE_AMAP_SECURITY_CODE），为 D 早期联调时用户提供并保留在本地 |
| Key 保密 | 已由 `.gitignore` 排除；`git status --short` 不出现该文件；产品源码 / 文档 / 交付包均无 Key / jscode 字面值。本记录只说明 `.env.local` 存在与 `git check-ignore` 命中结果，不写具体值 |
| 坐标口径 | 全库 WGS84 / EPSG:4326；高德取点经 `gcj02ToWgs84()` 转换后再提交，未引入第二套判定 |
| 环境 | Docker Desktop 已启动，postgis healthy / backend up；后端 API 401 为设计行为，Bearer 认证后 200 |

## 2. 有 Key 路径实测（步骤 2~4）

| 步骤 | 命令 / 动作 | 实测结果 |
|---|---|---|
| Key 配置 | `ls frontend/.env.local` + `git check-ignore -v` | 文件存在；命中 `.gitignore` 的 `.env.*` 规则；未被 git 跟踪 |
| 底图挂载 | 临时 Vite + Edge/CDP 打开 `/applicant.html`，登录 applicant01 | 状态条：`高德地图 JS API 2.0已就绪（Key 已配置）`；`window.AMap` 存在；加载 2 个 `webapi.amap.com` 脚本；6 个画板工具按钮；参考层 6 项 |
| 取点转换 | 源码级断言 `amap.js` 的 `onDraw` / `onPathChange` 回传均走 `toWgs84Path()`；纯函数验证 `gcj02ToWgs84([120.405,30.407])` 偏移合理 | 通过；套用空域产出顶点落在 WGS84 演示范围（120.x / 30.x） |
| 单次 POST | CDP `Network.requestWillBeSent` 抓 `POST /api/applications/`，`Fetch.failRequest` 拦截不写库 | 恰好 1 条 POST；载荷 `flight_area.type=MultiPolygon`，外环首尾闭合 |

> 说明：为不污染开发库，提交请求由 CDP 拦截后 fail，仅读取载荷做断言；申请库回归前后均为 0 条。

## 3. 无 Key 降级实测（步骤 5）

| 项 | 实测结果 |
|---|---|
| 启动方式 | 第二实例以 `VITE_AMAP_KEY='' VITE_AMAP_SECURITY_CODE=''` 启动（不改本地 `.env.local`） |
| 状态条 | `无底图坐标画板（降级）：未配置高德 Key，使用无底图坐标画板` |
| 脚本加载 | `window.AMap` 不存在；`webapi.amap.com` 脚本数 0 |
| 画板 | `.grid-canvas` 经纬网已挂载，可继续选区 |

## 4. 自动化回归脚本（本次重做）

**与主线脚本的关系**：main 上已有 F10 `verify:live-check`（验证 FR-026 选区**实时冲突提示**三态 + CMP 规则编号，6/6）。本次新增的 `verify:amap-modes` 验证的是**高德 Key 双模式**（有 Key / 无 Key 底图），两者断言完全不同、互不覆盖。原旧分支把双模式脚本命名为 `verify:live-check` 会覆盖主线版本，已按返工说明 R3 更名为 `verify:amap-modes`。

- 新增 `frontend/scripts/verify-amap-modes.mjs`，并在 `package.json` 注册 `npm run verify:amap-modes`；**未改动、未替换** `verify-live-check.mjs` 及其 F10 注册。
- 脚本名 / F 编号：**F 编号待 A 确认后再写入任务书附录**，本记录不擅自编号。
- 自起两个临时 Vite（5197 / 5198，不占用 5173），Edge headless + CDP 真实浏览器执行，6 项断言：底图挂载、取点转换、单次 POST、闭合 MultiPolygon 载荷、无 Key 降级、无 JS 异常。
- 用 CDP Fetch 拦截提交请求，全程不写库；CDP 调试端口 9351，与 F10 的 9341 隔离，可并行不冲突。
- 实测结果：**6/6 全绿，正常退出**。

## 5. 14 条统一回归（最新 main 实测口径）

执行顺序：B1~B4 → F1 / F3~F6 / F8 → F9 approval → F7 console → F10 live-check（需先起 Vite 5173）→ F2 build。

| # | 命令 | 最新 main 基线 | 本次实测 | 结果 |
|---|---|---|---|---|
| B1 | `manage.py test compliance applications` | 93/93 | 93/93 | ✅ |
| B2 | `manage.py verify_demo` | 14/14 | 14/14 | ✅ |
| B3 | `manage.py verify_api` | 20/20 | 20/20 | ✅ |
| B4 | `manage.py verify_reference` | 43/43 | 43/43 | ✅ |
| F1 | `npm test` | 51/51 | 51/51 | ✅ |
| F2 | `npm run build` | 成功 | 成功（31 模块） | ✅ |
| F3 | `verify:closure` | 32/32 | 32/32 | ✅ |
| F4 | `verify:ui` | 18/18 | 18/18 | ✅ |
| F5 | `verify:flow` | 20/20 | 20/20 | ✅ |
| F6 | `verify:boot` | 8/8 | 8/8 | ✅ |
| F7 | `verify:console` | 18/18 | 18/18 | ✅ |
| F8 | `verify:portals` | 10/10 | 10/10 | ✅ |
| F9 | `verify:approval` | 6/6 | 6/6（申请 #53） | ✅ |
| F10 | `verify:live-check` | 6/6 | 6/6 | ✅ |

> 基线口径：以上数字与最新 `origin/main` 的 339/339 基线一致（B-R01 已使后端 test 从 87 增至 93、reference 从 35 增至 43）。旧记录中的 37/37、35/35 为旧分支局部数字，已作废。
>
> 环境处理：B3/B4 首次执行报 `applications_attachment.sha256 does not exist`，因 B-R01 合入 main 后开发库未跑结构迁移；补跑 `0005_attachment_sha256` 后全绿，与本次前端返工无关。

## 6. 失败排查与边界

- 画板不显示 / 报 Key 错：确认是 Web 端 Key 且 jscode 配对；本实例 Key 有效，未触发降级分支的异常路径。
- 坐标偏移：`gcj02ToWgs84()` 前置纯函数断言通过；`amap.js` 回传链路为源码级断言，运行期套用空域落在 WGS84 范围。
- F10 首轮失败：5173 Vite 未持续存活（后台进程随 Bash 会话退出），重启并保持 5173 后 F10 6/6 通过；与返工改动无关。
- 库残留：F9 approval 生成申请 #53，回归后已清空，最终申请库 0 条；复测 B2 14/14、B3 20/20 全绿。

## 7. 交接（按返工说明 R5）

- 新分支：`feature/d-amap-modes-rework`，基于 `origin/main@8e1b7d9`。
- 改动清单：① `frontend/scripts/verify-amap-modes.mjs`（新增双模式脚本）；② `frontend/package.json`（新增 `verify:amap-modes` 注册，未动 F10）；③ 本记录 `03_D_高德Key双模式验证.md`（按 R4 重写口径）。
- 未改动：`00_阶段计划与红线.md` §0 会签行（main 已四人全确认，按 R2 保留不动）、`verify-live-check.mjs` 与 F10 注册（按 R3 不覆盖）。
- Key 未入库、未进文档，仍只在本地 `.env.local`；提交前 `git status --short` 不含 `.env.local` / zip / node_modules。

## 8. 签署

- D 本人（完成确认）：MyAan10　日期：2026-11-29
- A 复核（代 QA 门禁）：____________　日期：____________
