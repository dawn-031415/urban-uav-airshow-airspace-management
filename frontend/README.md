# 前端工程 · 内部工作台 + 申请者服务门户（双入口）

前端提供**两套完全独立的界面**，共用同一套 API 客户端与角色判定：

| 入口 | 地址 | 面向角色 | 视图 |
|---|---|---|---|
| 内部工作台 | `/`（`index.html`） | 内部预审员 / 系统管理员 | 运行概览、区域登记、预审中心、指挥中心 |
| 申请者服务门户 | `/applicant.html` | 个人 / 单位申请者 | 我的申请、新建申请、合规预检 |

登录时按 `/api/auth/me/` 的 `is_reviewer` / `is_admin` 自动分流：申请者进入内部工作台会被
送回服务门户，内部人员进入服务门户会被送回工作台。申请者门户**不含**预审队列、预审按钮、
规则配置与指挥大屏；预审中心保留预审通过 / 附条件预审 / 退回补充 / 退回四种决定。

把原先的单文件原型 `legacy/airspace-register.html` 迁入 Vite 工程，并真正对接后端：
**JWT 登录 → 读取服务端图层 → 绘制 / 编辑 → 提交 `/api/zones/` 或 `/api/no-fly-zones/` → 回读刷新 → 删除**。
内部工作台顶栏共四个视图：运行概览（登录后默认）、区域登记、预审中心、指挥中心。
预审流程覆盖 **草稿 → 合规预检 → 提交申报 → 预审通过 / 附条件预审 / 退回补充 / 退回 → 结果归档**。

技术栈：Vite 7 + 原生 ES Modules（无前端框架依赖），Node 22 内置 `node:test` 做单测，
`jsdom` 仅用于 UI 层自动化验证。

## 快速开始

```bash
cd frontend
npm install                 # 国内环境如拉不动可用 --registry=https://registry.npmmirror.com
npm run dev                 # 内部工作台 http://127.0.0.1:5173/
                            # 申请者门户 http://127.0.0.1:5173/applicant.html
# 或者：npm start           # 等价于 vite --open，启动后自动打开内部工作台
# Windows：双击项目根目录的 start-frontend.bat 也可以
```

后端需先启动（`docker compose up -d` 并 `seed_demo`）。Vite 通过 `vite.config.js` 把
`/api` 代理到 `http://localhost:8000`，因此开发期无需处理 CORS。后端不在 8000 端口时
设置 `VITE_PROXY_TARGET`。

> **必须经 Vite 服务访问，不要双击 `index.html` 或 `applicant.html`。** `index.html` 用
> `<script type="module" src="/src/main.js">` 作为入口，CSS 由模块导入，`/api` 依赖 Vite 代理；
> `file://` 下模块脚本会被浏览器拦截，表现为「样式全丢、登录按钮点了没反应」。
> 现在页面内置了不依赖 Vite 的启动兜底：会盖住残页、给出启动命令，并**每 2 秒自动探测**
> 5173（最多 5 分钟）；先开着这页再启动 Vite，服务就绪后会自动跳转，无需刷新或点击。
> 端口不同可用 `index.html?dev=http://127.0.0.1:5174/` 指定目标。

| 命令 | 作用 |
|---|---|
| `npm run dev` | 开发服务器（5173，含 API 代理） |
| `npm start` | 同上，启动后自动打开浏览器 |
| `npm run build` | 产出 `dist/` |
| `npm run preview` | 预览构建产物（4173） |
| `npm test` | 61 项纯函数 / 源码级单测（坐标 / 几何 / 载荷 / HTTP 客户端 / 申请单 / 双门户路由 / 四类错误提示 / 注册与预审端点 / FR-030 预审与表单保留） |
| `npm run verify:closure` | 32 项真实 HTTP 闭环（需后端运行） |
| `npm run verify:ui` | 18 项 jsdom UI 交互闭环（需后端运行） |
| `npm run verify:flow` | 20 项申请主流程 UI 闭环（内存后端，不写库） |
| `npm run verify:boot` | 8 项启动方式浏览器回归（file:// 兜底、自动跳转、登录后启动，不写库） |
| `npm run verify:console` | 20 项四视图 + 双门户浏览器回归（需后端；概览 / 预审 / 大屏 / 角色守卫 / 申请者门户），并实拍预览图到 `output/界面预览/` |
| `npm run verify:portals` | 10 项双门户结构与系统管理员权限验收（jsdom + 真实后端只读探测） |
| `npm run verify:approval` | 6 项系统管理员预审通过端到端验收（真实浏览器点击「预审通过」，需后端，会留 1 份预审通过演示申请） |
| `npm run capture:flow` | Edge headless 实拍内部预审流程预览（需 dev server + 后端） |
| `npm run verify:precheck-form` | 8 项浏览器实测：预审结果原位展开、状态栏不被覆盖、切视图/刷新保留表单、显式清空、宽松预审（补充回归，不计入 14 条门禁） |

`verify:closure` / `verify:ui` 只删除自己本次创建的记录，可重复运行；
`verify:flow` 使用内存后端、不写库；`verify:console` 只做登录与纯读预审，不写业务数据；
`verify:precheck-form` 使用登录态做纯读预审与本地表单缓存检查，不写库，需先起 Vite 5173；
`API_BASE` 可覆盖后端地址，`CONSOLE_SHOTS=0` 可关闭 `verify:console` 的截图。

## 配置高德 Key（可选）

```bash
cp .env.example .env.local
```

在[高德开放平台控制台](https://console.amap.com/dev/index)创建 **Web 端（JS API）** Key，
把 Key 与配对的安全密钥 `jscode` 填入 `.env.local` 的 `VITE_AMAP_KEY` /
`VITE_AMAP_SECURITY_CODE`，并为 Key 配置 Referer 域名白名单（`localhost` / `127.0.0.1`）。

> **Key 类型必须选「Web端」**：控制台的「Web服务」Key 只能调 REST 接口，用在 JS API 上
> 会返回 `USERKEY_PLAT_NOMATCH` 并触发降级；Key 与 `jscode` 均为 32 位十六进制且必须配对。
> 2026-11-10 已按此方式完成本地接入（凭据只存于 `.env.local`，未入库），真实浏览器
> 验证：底图瓦片与 `jscode` 校验请求全部 200，业务图层与底图正确叠加。

> 仓库内**不得提交有效 Key**，`.env.local` 已被 `.gitignore` 排除。生产环境的
> 安全密钥应由后端代理签发，不要明文放在前端 JS 中。

**不配置也能完整使用**：未检测到有效 Key 时自动降级为「无底图坐标画板」，
绘制、编辑、提交、回读、删除全部可用，适合本地开发与自动化验证。
高德 Key 无效或 Loader 加载失败时也会自动降级，降级原因挂在模式徽标的
`title` 上便于排查。

## 两种地图模式

| 模式 | 触发条件 | 坐标链路 | 说明 |
|---|---|---|---|
| `amap` | 已配置有效 Key + 安全密钥 | 取点 GCJ-02 → `gcj02ToWgs84()` → 落库 WGS84；回读后再转 GCJ-02 显示 | 高德地图 JS API 2.0，`MouseTool` 绘制、`PolygonEditor` 编辑 |
| `grid` | 未配置 / 加载失败 | 直接按 WGS84 录入 | 自绘经纬度网格，**不含底图瓦片、国界、行政区划或地名，不是地图产品** |

两者实现同一套适配器接口（`src/map/`），上层视图不感知差异。底图服务商仅限合规白名单，
本项目使用高德地图；演示坐标一律为虚构值，禁止录入真实军事禁区、涉密单位或未公开敏感坐标。

> **容器约定**：`index.html` 的 `#map` 是 `<main>`，而高德 JS API 要求容器必须是
> `div`，直接传会抛 `Map container div not exist`。`src/map/amap.js` 在适配器内部
> 创建一层绝对定位的 `div` 作为真正的地图容器，并在 `destroy()` 时移除，
> 因此降级到 grid 时不会残留空白节点。改动地图初始化逻辑时请勿省略这一层。

## 目录结构

```text
frontend/
├── index.html                     # 登录视图 + 工作台 DOM 骨架
├── vite.config.js                 # dev/preview 的 /api 代理
├── .env.example                   # Key 与 API 地址模板（不含有效值）
├── src/
│   ├── main.js                    # 入口：组装客户端、四视图导航（PANEL_IDS）、会话恢复
│   ├── config.js                  # VITE_ 环境读取与地图模式判定
│   ├── styles.css                 # 通用样式与区域登记工作台
│   ├── flow.css                   # 申请预审主流程视图样式
│   ├── console.css                # 运行概览 / 预审报告 / 指挥大屏样式
│   ├── ui.js                      # toast / 状态栏 / 下载 / busy
│   ├── api/
│   │   ├── http.js                # fetch 封装：Bearer、401 自动刷新、DRF 错误中文化
│   │   ├── auth.js                # 登录 / me / 登出
│   │   ├── areas.js               # 载荷转换 + zones / no-fly-zones CRUD + 分页工具
│   │   ├── applications.js        # 申请单表单模型、状态动作、双结构预检归一化与 REST 服务
│   │   └── compliance.js          # 规则目录 / 预审 / 概览 / 分析 / 大屏 / 通知 / 材料 / 配置
│   ├── geo/
│   │   ├── coord.js               # GCJ-02 <-> WGS84（纯函数）
│   │   └── geometry.js            # 闭合环、MultiPolygon、面积、校验、导入导出
│   ├── map/
│   │   ├── adapter.js             # 工厂 + 失败降级
│   │   ├── amap.js                # 高德适配器
│   │   ├── grid.js                # 无底图坐标画板适配器
│   │   └── area-picker.js         # 飞行区域选区画板（叠加空域 / 禁飞区参考图层）
│   └── views/
│       ├── login.js               # JWT 登录
│       ├── workbench.js           # 区域登记闭环主逻辑
│       ├── flow.js                # 申请预审主流程视图（含四种预审决定）
│       ├── console.js             # 运行概览 + 独立合规预审报告
│       └── command.js             # 指挥中心大屏（自绘经纬度网格，非地图产品）
├── tests/                         # 61 项 node:test 单测（含 T-D04 边界、T-D07 提示、注册预审与 FR-030 断言）
├── scripts/
│   ├── verify-closure.mjs         # 真实 HTTP 闭环
│   ├── verify-ui.mjs              # jsdom UI 交互闭环
│   ├── verify-flow.mjs            # 主流程 UI 闭环（内存后端）
│   ├── verify-boot.mjs            # 启动方式浏览器回归
│   ├── verify-console.mjs         # 四视图真实浏览器回归 + 实拍预览
│   ├── verify-portals.mjs         # 双门户结构与系统管理员权限验收
│   ├── verify-approval.mjs        # 系统管理员预审通过端到端验收（会留 1 份申请）
│   └── capture-flow.mjs           # Edge headless 界面预览（会留 1 份申请）
└── legacy/airspace-register.html  # 归档的单文件原型（仅作参考，不再维护）
```

## 闭环流程

1. `POST /api/auth/token/` 登录，token 存 `localStorage`；`GET /api/auth/me/` 取角色。
2. 并发读取 `/api/zones/` 与 `/api/no-fly-zones/`（自动跟随分页 `next`），
   归一化后渲染成图层，虚线标识已落库区域。
3. 绘制 / 编辑产生「本地草稿」；表单字段实时写入草稿对象。
4. 点击提交：`POST` 新建或 `PUT` 更新，成功后移除本地草稿并**重新拉取服务端图层**，
   避免出现「服务端一份 + 草稿一份」的重复图层。
5. 删除草稿只改本地；删除已落库区域走 `DELETE` 并二次确认。
6. 401 自动用 refresh 换 access 并重试原请求；403 提示「仅内部预审员 / 系统管理员可写入」。

申请者账号可登录、可查看图层，但写入按钮禁用；服务端仍会返回 403 兜底。

## 字段对齐（原型迁入时修正）

| 表单 | 空域分区 `AirspaceZone` | 禁飞区 `NoFlyZone` |
|---|---|---|
| 名称 | `name` | `name` |
| 说明 / 备注 | `description` | **`remark`** |
| 编号 / 类别 | `code`（唯一）、`zone_type` | `category` |
| 高度 / 缓冲 | `min_altitude_m`、`max_altitude_m` | `buffer_m`、`legal_basis`、`effective_from/to` |
| 边界 | `boundary`（WGS84 MultiPolygon GeoJSON） | 同左 |

旧原型把禁飞区备注也写成 `description`，后端 serializer 没有该字段会被静默忽略；
工程化后统一映射为 `remark`，并补上了 `legal_basis` 与生效时间输入。禁飞区时间用
`datetime-local` 录入，提交时转带时区的 ISO8601，回读时再转回本地时间。

## 申请预审主流程视图

`src/views/flow.js` 与 `src/api/applications.js` 组成申请预审视图，通过顶栏
「申请预审流程」进入。四个视图共用 `#workbenchView` 的顶栏与状态栏，区域登记 DOM 契约保持不变
（`verify-ui.mjs` 依赖的 ID / 类名 / `[data-only]` 隐藏规则均未改动）。

| 板块 | 实现 |
|---|---|
| 步骤条 | `FLOW_STEPS` 5 步，按 `STATUS_META[status].step` 高亮；预检完成后草稿推进到第 2 步 |
| 申请单列表 | `/api/applications/` 分页跟随 + 状态筛选；内部预审员额外展示 `review-queue` |
| 表单 | 基本信息 / 飞行区域 / 机型与附件 / 流程记录四个页签，状态非草稿时整体只读 |
| 动作条 | `availableActions(app, user)` 推导保存、预检、提交、取消、退回修改、删除 |
| 合规预检 | `normalizePrecheck()` 同时兼容参考 `CMP-*` 结构与旧 `C-01~C-08` 结构；`conflictFromError()` 解包 409 `detail`；风险报告增加 AGL 对照与时间槽容量 |
| 预审决定 | 意见必填 → `approve` / `approveWithConditions` / `returnForSupplement` / `reject`；预审记录、冲突快照、操作日志在「流程记录」页留痕 |

`src/map/area-picker.js` 是独立的轻量选区画板：叠加可申请空域 / 禁飞区参考轮廓，
支持画板绘制、套用空域边界（内缩 40%）与文本坐标导入三种录入方式，输出统一的
WGS84 未闭合顶点环，再由 `toApplicationPayload()` 闭合为 `MultiPolygon`。

`scripts/verify-flow.mjs` 用内存 mock 复刻 DRF 响应（含 409 阻断明细），在 jsdom 中
跑完「申请者提交 → 内部预审员退回 → 退回修改 → 重新提交 → 预审通过」四个会话，
**不写真实数据库**。`scripts/capture-flow.mjs` 用 Edge headless + CDP 实拍
1600 / 900 界面预览到 `output/界面预览/`，登录走页面上的演示账号 chip，脚本内不含凭据。

## 申请者飞行区域选区画板（DAS-MAP-001）

申请者服务门户的「新建申请」页不再常驻 JSON textarea，而是把手动入口收进
「高级 / 手动输入坐标」折叠区，默认展示 `#apMap` 选区画板与 6 个工具栏按钮
（开始绘制 / 结束绘制 / 清空 / 适应视野 / 套用空域 / 粘贴坐标）。

- **三种录入**：画板逐点绘制并双击成环；从下拉空域一键套用（`shrinkRing()` 内缩）；粘贴 / 手动输入 GeoJSON 后点击「粘贴坐标」应用。
- **参考层**：`createAreaService(client).listAll()` 一次拉取空域与禁飞区，直接交给 `initAdapter()` 的适配器渲染：蓝 = 空域，红 = 禁飞区。
- **单一数据源**：画板、套用、粘贴与草稿回读都写入 `currentRing`；`collectForm()` 直接取它生成 `flight_area`，避免「画板一份、提交一份」。
- **双模式**：复用 `config.MAP_MODE` 与 `initAdapter()`，有高德 Key 用底图，无 Key / 加载失败自动降级为无底图网格并在状态条显示原因。Key 只放 `.env.local`，不入库。
- **坐标口径**：画板回调已是 WGS84，不再二次转换；高德原始取点在 `amap.js` 内部转换。
- **实时冲突提示**：待 C 对 `/api/precheck/` 覆盖面评审后补；当前仍可用「先做合规预检」按钮，前端不复制任何判定规则。

浏览器手测截图见 `output/界面预览/22~25_申请者选区_*`；实施记录见
`output/四人开发/地图选区改造/01_D_完成记录.md`。

## 运行概览 / 合规预审 / 指挥中心（2026-11-11）

新增两个视图与一个数据层，按《江西低空运行平台》参考源码的 CSS 版式实现，
判定逻辑全部在后端 `compliance` app，前端**只做归一化与展示，不重复实现规则**。

| 模块 | 职责 |
|---|---|
| `src/api/compliance.js` | `createComplianceService()` 封装 `/rules/`、`/precheck/`、`/dashboard/`、`/analytics/`、`/command-center/`、`/notifications/`、`/materials/`、`/settings/`；`normalizeComplianceResult()` 兼容参考 camelCase 结构与旧 snake_case 结构 |
| `src/views/console.js` | 8 张 KPI、7 日趋势、风险分布、通知、起飞计划、M01~M09 材料库与上传、运行时规则配置、空域利用率、CMP 规则目录；`renderPrecheckReport()` 渲染评分环、AGL 高度对照、申报路径、`CMP-*` 判定与材料清单 |
| `src/views/command.js` | 自绘 SVG 经纬度网格 + 风险色标记、KPI、飞行列表、趋势、风险环、待预审任务、空域利用率与搜索 |
| `src/console.css` | 概览 / 报告 / 大屏样式，沿用 `--primary` / `--panel` 等既有设计令牌，含响应式断点 |

**视图互斥约定**：`main.js` 用 `PANEL_IDS` 显式把视图名映射到面板 id ——
`areas` 对应的是历史 id `areaPanel`（单数）。**不要用 `${view}Panel` 拼接**：
会拼出并不存在的 `areasPanel`，导致区域登记面板永远无法隐藏、与运行概览叠在一起。
`verify-console.mjs` 已把「四视图互斥」「切回区域登记后地图容器尺寸恢复」纳入回归。

**合规约定**：指挥中心中央画布仅绘制经纬度网格与业务标记点，不含底图瓦片、国界、
行政区划或地名，不是地图产品；界面与 `aria-label` 均已标注。材料上传由后端记录
SHA-256，运行时规则配置仅内部预审员 / 系统管理员可写，申请者看到的输入框为只读。

`verify-console.mjs` 用 Edge headless + CDP 连真实 Vite / Django，覆盖：登录默认进入
运行概览、KPI 来自真实后端、CMP 规则目录与 M01~M09 材料库、配置只读、独立预审报告
（评分环 / AGL / CMP 判定 / 申报路径）、指挥中心网格与声明、无横向溢出、四视图互斥、
区域登记地图恢复、无未捕获 JS 异常。除登录与纯读预审外不写库。

## 验收结果（2026-12-01 FR-030 增量更新）

| 项目 | 结果 |
|---|---|
| `npm test` | 61 / 61（33 基线 → 37 → 47 T-D04 → 51 T-D07 → 55 注册预审 → 61 FR-030） |
| `npm run verify:closure` | 32 / 32（登录、读取、新增、修改、权限 403、刷新、删除、无残留） |
| `npm run verify:ui` | 18 / 18（jsdom 模拟绘制 → 填表 → 提交 → 真实落库 → 回读渲染 → 登出；自建自清） |
| `npm run verify:flow` | 20 / 20（申请主流程全链路，含 409 阻断与预审意见校验） |
| `npm run verify:boot` | 8 / 8（真实浏览器：file:// 兜底、自动跳转、登录后启动、四导航登录闭环） |
| `npm run verify:console` | 20 / 20（四视图真实浏览器：概览 / 预审 / 大屏 / 视图互斥 / 地图恢复 / 双门户；`CONSOLE_SHOTS=0` 可关截图） |
| `npm run verify:portals` | 10 / 10（双门户结构与系统管理员权限） |
| `npm run verify:approval` | 6 / 6（系统管理员预审端到端，会留 1 份演示申请） |
| `npm run verify:precheck-form` | 8 / 8（FR-030 预审结果与表单保留，补充回归） |
| `npm run build` | T-D01 基线：成功、双入口产出、31 模块；T-D09 待 G4 后统一重跑 |
| Vite dev + 代理 | 首页 200、`main.js` 200、`flow.css` / `console.css` 200、未认证 401、登录后各 API 200 |
| 真实浏览器 | Edge headless 实拍 1600 / 900，主流程与四视图链路实际跑通、无横向溢出；预览图见 `output/界面预览/` |

## 常见问题：登录按钮没反应 / 页面没有样式

| 现象 | 原因 | 处理 |
|---|---|---|
| 图标变成巨大的黑色图形、表单裸露、点「登录」无反应 | 直接双击 `index.html`，地址栏是 `file://` | 启动 Vite 后访问 `http://127.0.0.1:5173/`；兜底页会在服务就绪时自动跳转 |
| 浏览器打不开 `127.0.0.1:5173` | 前端服务没启动 | `npm run dev` / `npm start`，或双击 `start-frontend.bat` |
| 页面正常但登录报网络错误 | 后端 8000 没启动，或代理目标不对 | `docker compose up -d`；后端不在本机 8000 时设置 `VITE_PROXY_TARGET` |
| 用 `python -m http.server` 之类的静态服务托管 `frontend/` | 普通静态服务不解析 CSS/ES Module 导入 | 必须用 `npm run dev` 或 `npm run preview` |
| 双击 `start-frontend.bat` 后满屏乱码，出现 `'ho'`、`'ompose'` 不是内部或外部命令，最后 `npm error ENOENT ... package.json` | 批处理被存成 UTF-8（或加了 `chcp 65001`），cmd.exe 在多字节处解析错位，`cd` 没生效 | 该脚本已改为**纯 ASCII + CRLF**，直接重新双击即可；以后编辑时不要写中文、不要加 `chcp` |
| 只想启动服务、不想自动弹浏览器 | 默认 `npm start` 使用 `vite --open` | 先设环境变量 `WB_NO_BROWSER=1` 再运行脚本，或直接用 `npm run dev` |

兜底页由 `index.html` 内的普通 `<script>` 与内联 `<style>` 实现，不加载任何外部资源；
`src/main.js` 成功启动后会把它隐藏，因此正常访问时完全看不到。自动轮询在跳转成功后即停止。

## 错误与空数据提示（T-D07）

四类用户可见提示已覆盖两个门户，并由 `tests/error-hints.test.js` 锁定文案落点：

| 场景 | 用户可见文案 | 落点 |
|---|---|---|
| 网络错误 | `无法连接后端（/api）：…。请检查后端服务是否已启动，或代理配置是否正确` | `src/api/http.js` 抛 `ApiError(status=0)`，登录页另有「请检查账号密码与后端服务」兜底 |
| 401 刷新失败 | `登录状态已失效：…，请重新登录` | `src/main.js` / `src/applicant-main.js` 启动恢复；刷新只尝试一次且失败不覆盖原 token |
| 409 判定明细 | `提交被阻断：请查看右侧判定依据` / `请按冲突明细修改后重试` | `conflictFromError()` 解封 `level / blocked / items[] / rule_version`，内部工作台与申请者门户均渲染冲突卡 |
| 空数据 | `服务端暂无区域`、`暂无趋势数据`、`暂无近期飞行`、`暂无申请单`、`暂无符合条件的申请` | 区域登记、运行概览、指挥中心、预审中心、申请者门户各自的空状态节点 |

回归命令：`npm test && npm run verify:flow && npm run verify:ui`（前两条不写库，`verify:ui` 自建自清）。

## 已知限制

- 飞行区域选区画板与区域登记工作台一样只支持**单个外环**（无内环 / 多面），
  与 `MultiPolygon` 的单个面一一对应。
- 地图绘制目前只支持单个外环（无内环 / 多面），与 `MultiPolygon` 的单个面一一对应。
- 生产部署需把 `dist/` 交给 Nginx 等静态服务，并把后端 `runserver` 换成 gunicorn。
