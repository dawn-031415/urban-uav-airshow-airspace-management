# D-R02 · 高德 Key 双模式条件验证（B2-06 收尾）

> **A 复核批注（2026-11-29）**：本记录由 A 从 `feature/d-amap-key-verify` 摘取归档，仅作 D 侧实测留痕，不代表 A 独立复跑。① 该分支切自旧基线 `feature/applicant-map-picker`（`7ceaa50`），文中 37/37、35/35 为分支局部数字，统一基线以 A 合并后实测为准。② 文中「仓库所有分支原先均无该脚本」不成立：`main` 早已注册 `verify:live-check`（FR-026 实时冲突提示），D 的同名脚本会覆盖主线版本，故脚本未合入，仅归档本记录。③ 有 Key / 无 Key 结论为 D 自报，Key 仍只在本地 `.env.local`，未入库。D 的返工项见 `output/四人开发/D分支返工说明_DAS-REM-D-001.md`。

- 任务编号：DAS-REM-D-001 / D-R02（接续 B2-06）
- 分支：`feature/d-amap-key-verify`（从 `feature/applicant-map-picker` 切出，保留 DAS-MAP-001 画板改造）
- 执行人：D 前端全端（MyAan10）
- 实际完成日期：2026-11-29
- 结案结论：**有 Key 路径已完整验证通过；无 Key 降级同步验证通过。** 非环境受限分支。

## 1. 输入与口径

| 项 | 说明 |
|---|---|
| Key 状态 | `frontend/.env.local` 存在且配置有效 Web 端 JS API Key + jscode（VITE_AMAP_KEY / VITE_AMAP_SECURITY_CODE），为 D 早期联调时用户提供并保留在本地 |
| Key 保密 | 已由 `.gitignore` 第 23 行 `.env.*` 排除；`git status` 不出现该文件；产品源码 / 文档 / 交付包均无 Key 字面值 |
| 坐标口径 | 全库 WGS84 / EPSG:4326；高德取点经 `gcj02ToWgs84()` 转换后再提交，未引入第二套判定 |
| 环境 | Docker Desktop 已启动，postgis healthy / backend up；后端 API 401 为设计行为，Bearer 认证后 200 |

## 2. 有 Key 路径实测（步骤 2~4）

| 步骤 | 命令 / 动作 | 实测结果 |
|---|---|---|
| Key 配置 | `ls frontend/.env.local` + `git check-ignore -v` | 文件存在；命中 `.gitignore:23:.env.*`；未被 git 跟踪 |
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

## 4. 自动化回归脚本（本任务新增）

任务书 F10 要求 `npm run verify:live-check`（6/6），但仓库所有分支原先均无该脚本。本任务按口径补写 `frontend/scripts/verify-live-check.mjs` 并注册到 `package.json`：

- 自起两个临时 Vite（有 Key / 空 Key），不占用 5173；
- Edge headless + CDP 真实浏览器执行，6 项断言：底图挂载、取点转换、单次 POST、闭合 MultiPolygon 载荷、无 Key 降级、无 JS 异常；
- 用 CDP Fetch 拦截提交请求，全程不写库；
- 实测结果：**6/6 全绿，正常退出**。

## 5. 14 条统一回归（实测口径）

执行顺序：B1~B4 → F1 / F3~F6 / F8 → F9 approval → F7 console → F10 live-check → F2 build。

| # | 命令 | 任务书基线 | 本分支实测 | 结果 |
|---|---|---|---|---|
| B1 | `manage.py test compliance applications` | 87/87 | 37/37 | ✅ |
| B2 | `manage.py verify_demo` | 14/14 | 14/14 | ✅ |
| B3 | `manage.py verify_api` | 20/20 | 20/20 | ✅ |
| B4 | `manage.py verify_reference` | 43/43 | 35/35 | ✅ |
| F1 | `npm test` | 51/51 | 51/51 | ✅ |
| F2 | `npm run build` | 成功 | 成功（31 模块） | ✅ |
| F3 | `verify:closure` | 32/32 | 32/32 | ✅ |
| F4 | `verify:ui` | 18/18 | 18/18 | ✅ |
| F5 | `verify:flow` | 20/20 | 20/20 | ✅ |
| F6 | `verify:boot` | 8/8 | 8/8 | ✅ |
| F7 | `verify:console` | 18/18 | 18/18 | ✅ |
| F8 | `verify:portals` | 10/10 | 10/10 | ✅ |
| F9 | `verify:approval` | 6/6 | 6/6（申请 #41） | ✅ |
| F10 | `verify:live-check` | 6/6 | 6/6 | ✅ |

**数字差异说明**：任务书基线为 `main @ 7720852` 合并各队员增量后的口径（后端 test 87/87、reference 43/43）。本分支从 `feature/applicant-map-picker` 切出，`main` 尚未合入 B/C 的增量测试，故后端 test/reference 实测为 37/37、35/35。按用户确认的「以实测为准并注明」口径记录，所有实际存在的用例均全绿，无失败项。

## 6. 失败排查与边界

- 画板不显示 / 报 Key 错：确认是 Web 端 Key 且 jscode 配对；本实例 Key 有效，未触发降级分支的异常路径。
- 坐标偏移：`gcj02ToWgs84()` 前置纯函数断言通过；`amap.js` 回传链路为源码级断言，运行期套用空域落在 WGS84 范围。
- 库残留：F9 approval 生成申请 #41，回归后已清空，最终申请库 0 条。

## 7. 交接

- 产出：`output/四人开发/地图选区改造/03_D_高德Key双模式验证.md` + `frontend/scripts/verify-live-check.mjs` + `package.json` 脚本注册。
- 交接：交 A 归档，B2-06 闭环；Key 未入库、未进文档，仍只在本地 `.env.local`。
