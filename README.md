# 城市无人机飞行表演空域管理系统

面向城市无人机编队表演的空域申请与预审系统。核心能力：空域/禁飞区管理、
飞行申请提交、规则化冲突检测、内部预审与全流程操作留痕。

2026-11-11 起按《江西低空运行平台》参考源码补齐合规规则引擎（CMP-* 判定、
风险评分、M01~M09 材料、申报路径、时间槽容量、地形高程、站内通知、运行时配置），
并新增运行概览、独立合规预审报告与指挥中心大屏；原有能力全部保留兼容。
详见「参考平台能力移植（2026-11-11）」一章。

## 目录结构

```text
drone-airspace-system/
├── backend/                     # Django 6.1 后端（容器内运行）
│   ├── airshow/                 # 配置：settings / urls / fields / permissions
│   │   ├── fields.py            # GeoJSON <-> GEOSGeometry 适配（WGS84）
│   │   └── urls.py              # /admin/ 与 /api/ 路由总入口
│   ├── accounts/                # 自定义用户：申请者 / 内部预审员 / 系统管理员
│   ├── airspace/                # 空域分区、禁飞区（PostGIS 几何字段）
│   │   ├── serializers.py       # 边界以 GeoJSON 读写
│   │   └── views.py             # 读开放、写限内部预审员
│   ├── applications/            # 飞行申请、机型、附件、预审记录
│   │   ├── serializers.py       # 申请单读写（含机型嵌套写入）
│   │   ├── views.py             # CRUD / 预检 / 提交 / 预审台
│   │   ├── tests.py             # 接口层单测（17 项）
│   │   ├── services/
│   │   │   ├── conflict.py      # 冲突检测 C-01 ~ C-08（纯读，可单测）
│   │   │   └── transition.py    # 状态机 + 申报编号生成
│   │   └── management/commands/
│   │       ├── seed_demo.py     # 演示数据
│   │       ├── verify_demo.py   # 模型层验收（14 项）
│   │       └── verify_api.py    # 接口层验收（20 项）
│   ├── compliance/              # 合规规则引擎（移植参考 db.js / geometry.js / rules.js）
│   │   ├── geometry.py          # GeoJSON 几何、时间/高度重叠、空域筛选、机型分类（纯函数）
│   │   ├── rules.py             # CMP-* 规则、风险评分、材料清单、申报路径、预审、槽位容量
│   │   ├── models.py            # Notification / RuntimeSetting / MaterialFile / TerrainSample
│   │   ├── services.py          # ORM <-> 规则引擎适配、预检落库、KPI / 分析 / 大屏聚合
│   │   ├── views.py             # rules / precheck / dashboard / analytics / command-center 等
│   │   ├── tests.py             # 规则引擎纯函数单测（18 项）
│   │   └── management/commands/
│   │       ├── seed_reference.py    # 参考平台演示数据（默认不生成申请单）
│   │       └── verify_reference.py # 参考能力接口验收（35 项，事务回滚）
│   ├── audit/                   # 操作日志（只增不改不删）+ 中间件
│   ├── Dockerfile               # python:3.12-slim + GDAL/GEOS/PROJ
│   └── requirements.txt
├── frontend/                    # Vite 前端工程（双入口：内部工作台 + 申请者服务门户）
│   ├── index.html               # 内部工作台（概览 / 区域登记 / 预审中心 / 指挥中心）
│   ├── applicant.html           # 申请者服务门户（我的申请 / 新建申请 / 合规预检）
│   ├── src/applicant-main.js    # 申请者门户入口；src/applicant.css 独立视觉
│   ├── src/roles.js             # 双门户角色分流（纯函数）
│   ├── src/api/                 # HTTP 客户端、JWT、空域、申请单、合规规则服务
│   ├── src/geo/                 # GCJ-02<->WGS84、GeoJSON 几何工具（纯函数）
│   ├── src/map/                 # 高德地图 / 无底图画板双适配器 + 飞行区域选区画板
│   ├── src/views/               # 登录、工作台、申请流程、运行概览、指挥中心
│   ├── src/console.css          # 概览 / 预审报告 / 指挥大屏样式
│   ├── tests/ scripts/          # 51 项单测 + HTTP / UI / 主流程 / 四视图浏览器回归
│   └── legacy/                  # 归档的单文件原型（仅供参考）
├── docker-compose.yml           # postgis + backend 两个服务
├── start-db.bat                 # 数据库一键启动（Windows）
└── start-frontend.bat           # 前端一键启动（Windows，自动打开浏览器）
```

## 版本库与协作

本项目托管在 GitHub 私有仓库：

```text
https://github.com/dawn-031415/urban-uav-airshow-airspace-management
```

仓库为 **Private**，需要先被邀请为 Collaborator（Write 权限）才能 clone 与 push。
其他人从 clone、本地启动、建分支、提交到发起 Pull Request 的完整步骤，以及所有者
邀请协作者与设置 `main` 分支保护的操作，见 [CONTRIBUTING.md](CONTRIBUTING.md)。

> 本 README 中提到的 `output/界面预览/`、`output/高德地图接入验证.png`、
> 软件工程 docx 与团队交付压缩包都是**本地生成物**，按 `.gitignore` 不纳入版本库，
> clone 后这些路径不存在；需要文档与预览图请向仓库所有者索取交付包。

## 快速开始

前置：Docker Desktop 已启动。

```bash
# 1. 启动数据库与后端（首次会构建镜像，需要几分钟）
docker compose up -d

# 2. 生成并执行迁移
docker compose exec backend python manage.py makemigrations accounts airspace applications audit compliance
docker compose exec backend python manage.py migrate

# 3. 导入演示数据（3 个空域 + 3 个禁飞区 + 4 个测试账号）
docker compose exec backend python manage.py seed_demo

# 3b. 导入参考平台演示数据：规则配置 / 地形高程 / 材料库 / 六级空域 / 站内通知
#     默认不生成申请单，避免干扰 C-01~C-08 冲突验收；加 --with-applications 可生成 3 条
docker compose exec backend python manage.py seed_reference

# 4. 建立后台系统管理员（若需要独立于 seed 数据的账号）
docker compose exec backend python manage.py createsuperuser

# 5. 启动前端（另开一个终端）
cd frontend && npm install && npm run dev

# Windows 两种启动方式：
#   start-frontend.bat            前台窗口；关闭该窗口会停止 Vite
#   start-frontend-background.bat 后台常驻；关闭命令行后 Vite 继续运行
# 后台方式用 stop-frontend-background.bat 停止，日志在 frontend/.vite-bg.log
```

访问：

| 入口 | 地址 |
|---|---|
| 前端（运行概览 / 区域登记 / 申请预审 / 指挥中心） | http://127.0.0.1:5173/ ，登录后默认进入运行概览，由顶栏四个导航切换 |
| Django 后台 | http://localhost:8000/admin/ |
| API 根路径 | http://localhost:8000/api/ |
| 数据库 | `localhost:5432` / `work_db` / `gaussdb` / `dev_pass` |

> **不要双击 `frontend/index.html` 打开系统。** 它是 Vite 入口，`styles.css` / `flow.css`
> 由 `src/main.js` 的 ES Module 导入，`/api` 由 Vite 代理转发；用 `file://` 直接打开时
> 浏览器会拦截模块脚本，页面变成无样式残页且登录按钮无响应。现在遇到这种情况会自动
> 显示启动指引，并**每 2 秒自动重试**（最多 5 分钟）：先开着这个页面，再启动前端服务，
> 服务就绪后会自动跳转到登录页，无需手动刷新或点按钮。
> 若 Vite 换了端口，可用 `index.html?dev=http://127.0.0.1:5174/` 指定跳转目标。

> **页面能显示但登录报「无法连接后端（/api）：Failed to fetch」**：浏览器显示的是缓存页面，
> 而 Vite 代理进程已退出。先双击 `start-frontend-background.bat`（或 `start-frontend.bat`）
> 并刷新页面；若后端容器也停了，先执行 `docker compose up -d`。

> **Windows 一键启动脚本 `start-frontend.bat` 必须保持纯 ASCII + CRLF 编码，且不要加 `chcp 65001`。**
> cmd.exe 解析 UTF-8 批处理时会在多字节字符处错位，把 `echo` / `cd` 等行切碎成 `'ho'`、`'ompose'`
> 之类的无效命令，导致 `cd` 不生效、`npm start` 在项目根目录执行并报
> `ENOENT ... package.json`。脚本内提示一律用英文；如需无界面启动可设 `WB_NO_BROWSER=1`。

前端用 `reviewer01 / rev123456` 或 `admin01 / adm123456` 登录才能写入区域；申请者账号只读。

### 演示账号

| 账号 | 密码 | 角色 |
|---|---|---|
| `applicant01` | `app123456` | 申请者（个人） |
| `org01` | `org123456` | 申请者（单位） |
| `reviewer01` | `rev123456` | 内部预审员 |
| `admin01` | `adm123456` | 系统管理员（含后台权限） |

> 演示数据中的几何坐标为虚构值，仅用于本地开发与验收。

### 申请者注册与预审（2026-11-29 新增）

1. 在申请者服务门户 `/applicant.html` 点击「还没有账号？注册申请者账号」，填写账号、密码（≥8 位）、
   姓名、主体类型；单位申请者必须填写单位名称。
2. 注册成功后账号状态为「待预审」，`is_active=False`，不能登录；登录页会提示「账号待系统管理员预审激活」。
3. 系统管理员用 `admin01` 登录内部工作台，在「运行概览 → 注册账号预审」中激活或退回；
   预审结果会以站内通知写入该账号。
4. 内部预审员（reviewer）无激活权限；若需退回原因，请在系统管理员点击「退回」时填写。

## REST 接口（2026-11-09 完成）

全部接口需 `Authorization: Bearer <access_token>`（登录与刷新除外）。
列表接口统一分页（`count / next / previous / results`），加
`Accept: application/json` 可避开 DRF 的可浏览页面。

### 端点清单

| 方法 | 路径 | 说明 | 权限 |
|---|---|---|---|
| POST | `/api/auth/token/` | JWT 登录（access 2h / refresh 7d） | 公开 |
| POST | `/api/auth/token/refresh/` | 刷新 access | 公开 |
| GET | `/api/auth/me/` | 当前用户与角色 | 登录 |
| POST | `/api/auth/register/` | 申请者自助注册（默认待预审，不返回令牌） | 公开 |
| POST | `/api/auth/registration-status/` | 按账号查询注册预审进度 | 公开 |
| GET | `/api/auth/registrations/` | 待预审 / 退回补正账号列表 | 系统管理员 |
| POST | `/api/auth/registrations/{id}/review/` | 激活或退回注册账号（`action=approve\|reject`） | 系统管理员 |
| GET / POST | `/api/zones/` | 空域分区列表 / 新增 | 读登录，写内部预审员 |
| GET / PUT / PATCH / DELETE | `/api/zones/{id}/` | 空域分区维护 | 写内部预审员 |
| GET / POST | `/api/no-fly-zones/` | 禁飞区列表 / 新增 | 读登录，写内部预审员 |
| GET / PUT / PATCH / DELETE | `/api/no-fly-zones/{id}/` | 禁飞区维护 | 写内部预审员 |
| GET / POST | `/api/applications/` | 申请列表 / 新建草稿 | 登录；申请者只见本人 |
| GET / PUT / PATCH / DELETE | `/api/applications/{id}/` | 详情 / 修改 / 删除（仅草稿） | 本人或系统管理员 |
| GET | `/api/applications/{id}/conflicts/` | 冲突预检（纯读、不落库） | 登录 |
| POST | `/api/applications/{id}/submit/` | 提交；阻断级冲突返回 409 + 判定明细 | 本人 |
| POST | `/api/applications/{id}/approve/` | 预审，`opinion` 必填 | 内部预审员 |
| POST | `/api/applications/{id}/reject/` | 退回，`opinion` 必填 | 内部预审员 |
| POST | `/api/applications/{id}/cancel/` | 取消 | 本人 |
| POST | `/api/applications/{id}/revise/` | 退回补正 / 已退回补充 → 草稿 | 本人 |
| POST | `/api/applications/{id}/attachments/` | 上传附件（multipart，≤10MB） | 本人，仅草稿 |
| GET | `/api/applications/review-queue/` | 待预审队列 | 内部预审员 |
| GET | `/api/operation-logs/` | 操作日志 | 内部预审员 |
| GET | `/api/applications/{id}/precheck/` | 合规预审（CMP-* + C-01~C-08 快照，纯读） | 登录 |
| POST | `/api/applications/{id}/approve-with-conditions/` | 附条件预审，`opinion` + `conditions` | 内部预审员 |
| POST | `/api/applications/{id}/return/` | 退回补充，状态 → `returned` | 内部预审员 |
| GET | `/api/rules/` | 规则目录、阈值、材料、空域分级、文本缺口说明 | 登录 |
| POST | `/api/precheck/` | 独立合规预审（任意载荷，纯读、不落库、不改状态） | 登录 |
| GET | `/api/dashboard/` | 运行概览 KPI / 风险分布 / 未来 7 日计划 | 登录 |
| GET | `/api/analytics/` | 近 7 日趋势、空域利用率 | 登录 |
| GET | `/api/command-center/` | 指挥中心：飞行标记、待预审任务、风险分布 | 登录 |
| GET / POST / PUT / PATCH / DELETE | `/api/settings/` | 运行时规则配置（`settings` 表覆盖 `DEFAULT_CONFIG`） | 读登录 / 写内部预审员 |
| GET / POST / PATCH / DELETE | `/api/notifications/` | 站内通知（含 `mark-read`） | 本人 |
| GET / POST / DELETE | `/api/materials/` | 材料库（上传后记录 SHA-256，参与 CMP-MAT 核验） | 登录 |
| GET / POST / DELETE | `/api/terrain-samples/` | 地形高程样本（AGL 修正插值） | 登录 |

查询参数：`zones` 支持 `is_active`、`zone_type`；`no-fly-zones` 支持
`is_active`、`category`；`applications` 支持 `status`、`purpose`、
`start_from`、`start_to`、`ordering`。

### 调用示例

```bash
# 登录取 token
TOKEN=$(curl -s -X POST http://localhost:8000/api/auth/token/ \
  -H "Content-Type: application/json" \
  -d '{"username":"applicant01","password":"app123456"}' \
  | python -c "import sys,json;print(json.load(sys.stdin)['access'])")

# 读取空域图层（boundary 为 WGS84 GeoJSON MultiPolygon）
curl -H "Authorization: Bearer $TOKEN" -H "Accept: application/json" \
  http://localhost:8000/api/zones/?is_active=true

# 新建申请草稿（flight_area 接受 Polygon，会自动包装为 MultiPolygon）
curl -X POST http://localhost:8000/api/applications/ \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{
    "title": "滨江灯光表演",
    "purpose": "performance",
    "flight_area": {"type":"MultiPolygon","coordinates":[[[[120.149,30.249],[120.151,30.249],[120.151,30.251],[120.149,30.251],[120.149,30.249]]]]},
    "start_time": "2026-11-13T10:00:00+08:00",
    "end_time": "2026-11-13T12:00:00+08:00",
    "max_altitude_m": 100,
    "drone_total": 8,
    "drones": [{"model_name":"M300","quantity":8,"operator_name":"操作员"}]
  }'

# 预检 → 提交 → 内部预审员预审
curl -H "Authorization: Bearer $TOKEN" .../api/applications/1/conflicts/
curl -X POST -H "Authorization: Bearer $TOKEN" .../api/applications/1/submit/
```

### 关键行为约定

- **草稿无申报编号**：`application_no` 为 `NULL`（PostgreSQL 下 unique 允许多个
  NULL），提交时才生成 `FA + yyyyMMdd + 四位流水`。
- **提交**：事务内先取申请单级 advisory lock，跑 `check_conflicts()`；
  `blocking` 直接 409 且不落库，`warning` 允许提交并把快照写入
  `conflict_snapshot`。编号生成另有一把全局锁防撞号。
- **合规预审**：`POST /api/precheck/` 与 `GET .../precheck/` 都是纯读，不落库、
  不改状态；输出 `CMP-*` 判定、风险分、AGL 高度对照、M01~M09 清单、申报路径与
  时间槽容量。提交时服务端会重跑一次并写入 `precheck_json`，前端展示不作为准入依据。
- **预审四种决定**：`approve`（预审通过）、`approve-with-conditions`（附条件预审，
  写 `conditions_json`）、`return`（退回补充 → `returned`）、`reject`（退回）都必须带
  `opinion`；生成 `ReviewRecord`、申报编号与站内通知，全程只经 `transition()` 改状态，
  重复预审 / 非法迁移返回 409。`returned` 可经 `revise` 回到草稿。
- **角色隔离**：申请者只能看本人单据；内部预审员与系统管理员可见全部；
  非草稿不可修改或删除；规则配置写操作仅内部预审员 / 系统管理员可用。

### 双门户改造（2026-11-20）

前端拆成两套独立界面，不再让申请者与内部人员共用同一个 DOM：

- `/`（`frontend/index.html`）：**内部工作台**，只接受内部预审员 / 系统管理员登录；
  顶栏为运行概览、区域登记、预审中心、指挥中心，概览页显示「待预审 N」待办入口。
- `/applicant.html`：**申请者服务门户**，独立浅色视觉与导航（我的申请 / 新建申请 / 合规预检），
  不含预审队列、预审按钮、规则配置与指挥大屏；支持草稿编辑、合规预检、提交申报、
  撤销与退回/退回后修改重提，并展示预审意见与预审通过条件。

角色分流由 `frontend/src/roles.js` 根据 `/api/auth/me/` 判定，双方误入都会自动回到正确门户。
后端同步修复角色脱钩：`User.is_reviewer` 现在同时认 `role` 与 Django `is_staff/is_superuser`，
`seed_demo` 改为 `update_or_create` 纠正历史账号角色，系统管理员可正常查看待预审队列并预审通过。

### 验收命令

```bash
docker compose exec backend python manage.py test accounts compliance applications -v 1  # 157 项单测（独立测试库）
docker compose exec backend python manage.py verify_api              # 20 项接口验收（真实库，事务回滚）
docker compose exec backend python manage.py verify_demo             # 14 项模型层验收
docker compose exec backend python manage.py verify_reference        # 43 项参考能力验收（真实库，事务回滚）

cd frontend
npm test                       # 71 项前端单测（纯函数 / 源码级，无需后端）
npm run verify:closure         # 32 项真实 HTTP 闭环（需后端运行）
npm run verify:ui              # 18 项 jsdom UI 交互闭环（需后端运行）
npm run verify:flow            # 20 项主流程 UI 闭环（内存后端，不写库）
npm run verify:boot            # 8 项启动方式浏览器回归（file:// 兜底、自动跳转、登录后启动）
npm run verify:console         # 23 项四视图 + 双门户浏览器回归（需后端）
npm run verify:portals         # 10 项双门户结构与系统管理员权限验收（需后端）
npm run verify:approval        # 6 项系统管理员预审通过端到端验收（真实浏览器，会留 1 份演示申请）
npm run verify:live-check      # 6 项实时冲突提示回归（先起 Vite 5173）
npm run verify:precheck-form   # 8 项预审结果与表单保留浏览器回归（补充，非 14 条门禁）
npm run build                  # 双入口生产构建（index.html + applicant.html）
```

> 统一门禁为 **14 条 428/428**（后端 234 = 157 单测 + 14 + 20 + 43；前端 194 = 71 + 23 + 18 + 32 + 8 + 10 + 6 + 6；2026-12-01 FR-030 新增 6 项、2026-12-07 FR-033 新增 3 项、2026-12-10 D 侧增量新增 7 项单测且 `verify:console` 20→23、2026-12-08 B 侧新增 46 + 11 项后端单测；历史 418/407/361/358/352/341/339 见测试报告 §13.3/§13.2/§13.1/§13/§7/§10/§12），固定执行顺序见
> `output/四人开发/test-report-本期.md` §7。另增补充回归 `npm run verify:precheck-form`（8/8，FR-030，不计入 14 条门禁）；
> 2026-12-08 B 侧 `feature/cxl-b-backend` 与 `feature/b-warn-api-exit` 后端合入：契约升 V1.5（主表 23 条 / 映射 41 行，原 §7 规划端点已迁入），
> FR 追踪 40 行中 **40 条已覆盖 / 0 条待补**。A 按固定顺序全量复跑，
> 14 条为 **428/428** 全绿（后端 234 + 前端 194；F11 补充回归 8/8）。
> **B 侧落地**：cancel-hard 硬删除取消、审核员管理、drone_total 一致性校验、申报包 PDF 导出、
> 申报要素 7 字段与证件复用 owner 隔离；P07 补齐 `declaration_hint`/`ground_safety_hint`/`attachment_hint`
> 三个 WARN 出口（11 项测试，文案逐字取自规则真源）；`rules.py` 既有判定分支与阈值零改动。
> **D 侧 12-10 联调**：取消申请（删除）弹窗、内部预审员管理卡片、多机型动态行、草稿附件上传区、
> 申报包 PDF 下载、申报要素 / 材料 / 时限 / 路径 / 地面安全自检展示、常用证件引用均已落地；
> FR-036 材料对照表核销，全表 40/0。C 侧六块会签已合入，明细与清理记录见 `test-report-本期.md` §13.3。
> 条件脚本 `npm run verify:amap-modes`
> （6 项高德 Key 双模式验证，A 于 2026-11-29 复跑全绿）：依赖 D 本地 `.env.local` 的有效
> Web 端 Key + jscode，无 Key 环境必失败，因此**不纳入统一门禁**，仅作 D-R02 条件验证。

## 前端工程 · 区域登记工作台（2026-11-09 完成）

`frontend/` 已从单文件原型升级为 Vite 工程，并完成真正的落库闭环。详细文档见
[frontend/README.md](frontend/README.md)；旧原型归档在 `frontend/legacy/`，不再维护。

```bash
cd frontend
npm install
npm run dev                  # http://127.0.0.1:5173/，/api 由 Vite 代理到 8000
npm start                    # 同上，但启动后自动打开浏览器
npm test                     # 61 项单测
npm run verify:closure       # 32 项真实 HTTP 闭环
npm run verify:ui            # 18 项 jsdom UI 交互闭环
npm run verify:flow          # 20 项主流程 UI 闭环（内存后端，不写库）
npm run verify:boot          # 8 项启动方式浏览器回归（file:// 兜底、自动跳转、登录后启动）
npm run verify:console       # 23 项四视图 + 双门户浏览器回归（需后端）
npm run verify:portals       # 10 项双门户结构与系统管理员权限（需后端）
npm run verify:approval      # 6 项系统管理员预审 E2E（需后端；会留 1 份演示申请，测后清理）
npm run capture:flow         # Edge headless 实拍界面预览（需 dev server + 后端）
```

### 闭环能力

JWT 登录 → 并发读取 `/api/zones/` 与 `/api/no-fly-zones/`（自动跟随分页）→ 渲染图层
→ 绘制 / 编辑生成草稿 → `POST` / `PUT` 提交 → 移除本地草稿并重新拉取回读
→ `DELETE` 删除。401 自动用 refresh 换 access 并重试；申请者账号只读，服务端 403 兜底。

提交成功后会**重新拉取服务端图层**，避免出现「服务端一份 + 草稿一份」的重复图层；
这条是 UI 闭环验证抓出来的真实缺陷，已修复并纳入回归。

### 双模式地图与合规

| 模式 | 触发条件 | 坐标链路 |
|---|---|---|
| 高德地图 JS API 2.0 | 配置了有效 Key + 安全密钥 | 取点 GCJ-02 → `gcj02ToWgs84()` → 落库 WGS84；回读再转 GCJ-02 显示 |
| 无底图坐标画板 | 未配置 Key 或地图加载失败 | 直接按 WGS84 录入 |

1. 在[高德开放平台控制台](https://console.amap.com/dev/index)申请 **Web 端（JS API）** Key
   与配对的安全密钥 `jscode`（**不要选「Web服务」类型**，那只供 REST 接口使用，
   用于 JS API 会报 `USERKEY_PLAT_NOMATCH`），配置 Referer 域名白名单
   （`localhost` / `127.0.0.1`）。Key 与 `jscode` 均为 32 位十六进制且必须配对。
2. `cp frontend/.env.example frontend/.env.local`，填入 `VITE_AMAP_KEY` 与
   `VITE_AMAP_SECURITY_CODE`。`.env.local` 已被忽略，仓库内不含任何有效 Key。
   2026-11-10 本地已按此接入，并用 Edge headless 实拍验证：高德底图正常渲染，
   蓝虚线空域 / 红虚线禁飞区叠加且 GCJ-02 ↔ WGS84 转换对齐
   （截图 `output/高德地图接入验证.png`）。
3. **不配置也能完整使用**：自动降级为无底图坐标画板（仅经纬度网格，不含底图瓦片、
   国界、行政区划或地名，不是地图产品），绘制 → 提交 → 回读链路完全可用。
   降级原因可在地图模式徽标的 `title` 中查看。

> 生产环境的安全密钥应由后端代理签发，不要明文放在前端 JS 中。
> 高德 JS API 要求地图容器为 `div`，而页面 `#map` 是 `<main>`；`src/map/amap.js`
> 会在适配器内部铺一层 `div` 作为真正容器，降级时自动清理。

### 字段对齐（原型迁入时修正）

旧原型把禁飞区备注也写成 `description`，而 `NoFlyZone` 实际字段是 `remark`，
直接提交会被 DRF 静默忽略。工程化后统一映射为 `remark`，并补齐 `legal_basis`
与生效 / 失效时间（`datetime-local` → ISO8601）。内部几何统一用**未闭合的 WGS84
顶点环**表示，只有生成请求体时才闭合成 `MultiPolygon`。

### 地图合规约定

- 底图服务商仅限合规白名单（腾讯地图、高德地图、百度地图、天地图）；本项目选用高德地图。
- 不内置任何有效 Key；Key 与安全密钥由使用者自行申请并通过环境变量注入。
- 演示坐标一律为虚构值，禁止录入真实军事禁区、涉密单位或未公开敏感坐标。
- 涉及个人信息的位置数据不得采集、存储或公开发布。
- `backend/airspace/admin.py` 的 `GISModelAdmin` 默认 `OSMWidget` 底图**不在合规白名单内**，
  区域登记请统一走前端工作台或 API；后台控件后续改为只读或替换为合规底图。

### 验收结果（2026-11-09 基线；最新结果见「参考平台能力移植」一章）

| 项目 | 结果 |
|---|---|
| `npm test` | 33 / 33 |
| `npm run verify:closure` | 32 / 32（登录、读取、新增、修改、403 权限、刷新、删除、无残留） |
| `npm run verify:ui` | 18 / 18（jsdom 模拟绘制 → 填表 → 提交 → 真实落库 → 回读渲染 → 登出） |
| `npm run verify:flow` | 20 / 20（申请主流程 UI 全链路，见下一章） |
| `npm run verify:boot` | 8 / 8（真实浏览器：file:// 兜底、自动跳转、登录后启动、登录闭环） |
| `npm run build` | 21 模块，63.97 KB JS / 50.69 KB CSS |
| Vite dev + 代理 | 首页 200、未认证 401、登录后 `zones` 200 |

`verify:closure` / `verify:ui` 只删除自己本次创建的记录，可重复运行；`verify:flow` 使用
内存后端，`verify:boot` 只做登录不建数据，两者完全不写库；`API_BASE` 可覆盖后端地址。

## 前端工程 · 主业务流程界面（2026-11-09 完成）

顶栏现有「运行概览 / 区域登记 / 申请预审流程 / 指挥中心」四个导航，登录后默认进入
运行概览。申请预审流程把 `/api/applications/` 的完整状态机搬到图形界面：
草稿填报 → C-01 ~ C-08 + CMP-* 合规预检 → 提交申报 → 预审通过 / 附条件预审 /
退回补充 / 退回 → 结果归档。四个视图共用顶栏、JWT 会话与状态栏，互不影响。

### 界面结构

| 区域 | 内容 |
|---|---|
| 顶部流程步骤条 | 5 步（填写草稿 / 冲突预检 / 提交申报 / 内部预审 / 结果归档），按当前状态高亮，已完成的步骤打勾 |
| 左栏 | 申请单列表（状态筛选、刷新、新建）、预审端「待预审队列」 |
| 中栏 | 4 个页签：基本信息、飞行区域、机型与附件、流程记录；底部按状态与角色动态生成操作按钮 |
| 右栏 | 冲突预检（分级结论 + 逐条判定依据）、预审决定（意见必填）、流程须知 |

状态徽标、只读态与可用动作由 `availableActions()` 统一推导，服务端权限与状态机
仍是最终兜底：申请者只见本人单据，内部预审员可见全部；非草稿表单整体只读。

### 飞行区域录入

选区画板（仅经纬度网格，不含底图 / 国界 / 行政区划，不是地图产品）叠加两类
参考图层：可申请空域（蓝虚线）与禁飞区（红虚线），让 C-01 / C-05 的判定依据
可视化。三种录入方式：

1. **一键套用**：从 `/api/zones/` 选择 `zone_type=free` 的空域，取其边界向质心
   内缩 40%（`shrinkRing()`），避免贴边或压进缓冲区；
2. **画板绘制**：逐点单击、双击 / 右键结束，实时显示顶点数与球面近似面积；
3. **文本坐标**：粘贴 WGS84 顶点环或 GeoJSON Polygon / MultiPolygon，
   由 `parseRingInput()` 归一化为未闭合顶点环，也支持回显复制复核。

提交前统一由 `toApplicationPayload()` 生成闭合的 WGS84 `MultiPolygon`。

### 关键交互约定

- **预检纯读**：`GET .../conflicts/` 不改状态、不落库；未保存的草稿会先自动保存
  再预检，避免「界面一份、服务端一份」。
- **阻断级提交**：后端返回 409 且把判定明细放在 `detail` 里，前端用
  `conflictFromError()` 解包并直接渲染 C-xx 明细，申请保持草稿、不生成申报编号。
- **提示级提交**：允许提交，冲突快照写入申请单并在「流程记录」页展示。
- **预审意见必填**：前端拦截空意见，服务端 `transition()` 再校验一次；
  重复预审 / 非法迁移由 409 兜底。
- **流程记录**：状态时间线、`ReviewRecord` 预审意见、提交时的冲突快照，
  内部预审员额外可见 `/api/operation-logs/` 最近 20 条业务日志。
- **附件**：草稿阶段可上传（≤10MB），Vite 的 `/media` 代理供下载预览。

### 验收结果（2026-11-09）

| 项目 | 结果 |
|---|---|
| `npm test` | 33 / 33（新增 14 项申请单载荷、校验、冲突归一化、动作矩阵单测） |
| `npm run verify:flow` | 20 / 20（jsdom + 内存后端：草稿→预检→提交→409 阻断→退回→退回修改→预审） |
| `npm run verify:ui` | 18 / 18 回归（既有区域登记 UI 闭环未受影响） |
| `npm run verify:closure` | 32 / 32 回归（真实 HTTP 闭环未受影响） |
| `npm run verify:boot` | 8 / 8（真实浏览器：file:// 兜底、自动跳转、登录后启动、登录闭环） |
| `npm run build` | 21 模块，63.97 KB JS / 50.69 KB CSS |
| 真实浏览器 | Edge headless 实拍 1600 / 900，无横向溢出；截图见 `output/界面预览/07 ~ 12` |

`verify:flow` 使用内存 mock 后端，**不写真实数据库**；`capture:flow` 会在本地
开发库留下 1 条演示申请（申报编号 `FA202611090001`），用于让预审队列与流程记录
有真实内容，可用 Django 后台按需删除。

## 参考平台能力移植（2026-11-11）

依据用户提供的《江西低空运行平台_源代码_前30页和后30页.pdf》实现，**判定逻辑以给出的
源码为主**：前 30 页为 `src/db.js`、`src/geometry.js`、`src/rules.js`，后 30 页为
工作台 / 大屏 / 表单 / 报告 / 表格 / 通知 / 模态框等 CSS。本项目保留原有 Django +
PostGIS 架构、JWT、状态机、C-01~C-08 空间冲突检测与高德适配，新增能力作为独立
`compliance` app 接入，不改动既有接口语义。

### 源码 → 本项目对照

| 参考源码 | 本项目落点 | 实现要点 |
|---|---|---|
| `db.js` 表 `users` / `airspace_zones` / `applications` | `accounts` / `airspace` / `applications` 扩展 | 空域补 `strictness`、`capacity`、生效时段、`rule_text`、`source`、`color`、`version`；申请单补主办单位、起降点、AGL、机型分级、材料/预审/申报路径 JSON、备案号、软锁等 |
| `db.js` 表 `notifications` / `settings` / `material_files` / `terrain_samples` | `compliance/models.py` 四张新表 | 站内通知、运行时规则配置、材料文件（SHA-256）、地形高程样本；迁移 `compliance/0001_initial.py` |
| `geometry.js` | `compliance/geometry.py` | `rectangle` / `polygonsOf` / `pointInRing` / `bboxOfGeometry` / `projectAreaM2` / `polygonIntersectionAreaM2` / `segmentsIntersect` / `intersects` / `altitudeOverlaps` / `zoneAtPoint` / `intersectingZones` / `classifyUav` 等；六级严格度 `SUITABLE 0` → `NO_FLY 5` |
| `rules.js` 常量与函数 | `compliance/rules.py` | `MATERIALS` M01~M09、`RISK_WEIGHTS`、`DEFAULT_CONFIG`、`RULE_CATALOG`、风险评分、法定申报时限、材料条件、申报路径、合规预审、时间槽/容量/垂直间隔检测 |
| 规则引擎与 ORM 的粘合 | `compliance/services.py` | `readZones()` 等价结构、申请单载荷转换、预检写回、KPI / 趋势 / 空域利用率 / 大屏聚合 |
| 工作台 / 报告 / 大屏 CSS | `frontend/src/console.css`、`views/console.js`、`views/command.js`、`index.html` | 运行概览、独立预审报告、指挥中心大屏、预审台四种决定 |

### 规则引擎要点

- **判定清单**：`CMP-ZONE-001~005`（空域分级 / 禁飞区 / 管制区 / 临时管制）、
  `CMP-ALT-001~003`（真高与 AGL 换算、120 m VLOS 上限）、`CMP-TIME-001~003`
  （起飞前 1 日 12:00 法定截止、建议提前 7~15 个工作日）、`CMP-SCALE-001/002`
  （编队架数 / 观众人数）、`CMP-MAT-001/002`（材料齐备性）、`CMP-UAV-001`（机型分类）。
  每条输出 `PASS / WARN / BLOCK` + 建议 + 法律依据。
- **风险评分**：规模 30% + 观众 30% + 高度 15% + 夜间 15% + 空域敏感度 10%，
  加权后 ×92 封顶 100；`CRITICAL ≥ 75`、`HIGH ≥ 55`、`MEDIUM ≥ 30`、`LOW`。
- **材料条件**：必备 M01~M05；`isNight` → M07；`altUpperAgl > 120` 或
  `strictness ≥ CONTROLLED` → M06 + M08；`formationCount > 500` 或
  `expectedAudience > 8000` → M09。
- **运行时配置**：`timeSlotMinutes 15`、`slotSoftLockMinutes 30`、
  `timeSafetyBufferMinutes 30`、`verticalSafetyBufferMeters 30`、`legalLeadHours 24`、
  `legalCutoffHour 12`、`highRiskThreshold 70`、`mediumRiskThreshold 45`、
  `maxFormationCount 1500`、`maxAudience 50000`、`materialLimitMb 20`；
  `/api/settings/` 写入后覆盖 `DEFAULT_CONFIG`，后续预审立即生效。
  例外（T-C07 方案 B，A 决策 2026-11-29）：`highRiskThreshold` /
  `mediumRiskThreshold` 为展示/预留键，暂不参与分级；风险等级仍按上方
  `75/55/30` 硬编码口径判定。
- **纯读预审**：`POST /api/precheck/` 不落库、不改状态；提交时服务端重跑并写入
  `precheck_json`，前端只负责展示。旧 `applications.services.precheck.run()` 保留在仓库
  但已从主流程移除，避免两套规则并行。

### 前后端兼容

后端同时输出参考结构的 camelCase / `PASS|WARN|BLOCK` 级别和旧前端需要的
snake_case 别名；前端 `normalizePrecheck()` / `normalizeComplianceResult()` 双向兼容。
状态机新增 `returned` 与预审动作 `conditional` / `return`，`ReviewRecord.Action`
同步增加 `CONDITIONAL` / `RETURN`，旧状态与旧端点行为不变。

### 四个视图

| 视图 | 内容 |
|---|---|
| 运行概览（默认） | 8 张 KPI、近 7 日趋势、风险分布、站内通知、未来 7 日计划、M01~M09 材料库与上传、运行时规则配置、空域利用率、CMP 规则目录 |
| 独立合规预审 | 任意载荷调用 `/api/precheck/`，展示评分环、AGL 高度对照、申报路径建议、CMP 判定清单、材料清单、时段容量 |
| 区域登记 / 申请预审 | 原有能力；预审台扩展为「预审通过 / 附条件预审 / 退回补充 / 退回」四种决定，流程记录展示风险报告与冲突快照 |
| 指挥中心 | 自绘 SVG 经纬度网格 + 风险色标记、近期飞行、待预审任务、趋势、风险环、空域利用率与搜索 |

四个视图共用顶栏与 JWT 会话，`main.js` 的 `PANEL_IDS` 显式映射视图名到面板 id
（区域登记是历史 id `areaPanel`）。**不要改回 `${view}Panel` 拼接**，否则
`areasPanel` 拼不出实际节点，区域登记面板会和运行概览叠在一起显示；
`verify:console` 已把「四视图互斥」纳入回归。

### 合规与文本缺口

- 全库 WGS84 / EPSG:4326；高德地图仅在既有区域登记工作台内按 GCJ-02 ↔ WGS84 转换使用。
- 指挥中心中央画布**仅绘制经纬度网格与业务标记**，不含底图瓦片、国界、行政区划或
  地名，不是地图产品；界面内已显著标注。演示坐标均为虚构值。
- 参考 PDF 的文本层丢失了大部分中文字符串字面量（材料名称、规则说明、法律依据、
  建议文案等）。字段、规则 ID、阈值、算法、函数名、CSS 类名完整，因此判定逻辑按源码
  原样移植，中文展示文案按规则语义补全，并在 `compliance/rules.py` 的
  `REFERENCE_TEXT_GAP` 与 `/api/rules/` 的 `textGap` 中显式标注，**不冒充原文**。

### 本轮验收结果（2026-11-11）

| 项目 | 结果 |
|---|---|
| `python manage.py test compliance applications` | 35 / 35（独立测试库） |
| `python manage.py verify_demo` | 14 / 14 |
| `python manage.py verify_api` | 20 / 20 |
| `python manage.py verify_reference` | 35 / 35（真实库，事务回滚） |
| `npm test` | 33 / 33 |
| `npm run verify:flow` | 20 / 20 |
| `npm run verify:ui` | 18 / 18 |
| `npm run verify:closure` | 32 / 32 |
| `npm run verify:boot` | 8 / 8（四导航断言已更新） |
| `npm run verify:console` | 12 / 12（四视图真实浏览器，Edge headless + CDP） |
| `npm run build` | 25 模块，94.11 KB JS / 77.25 KB CSS（gzip 33.96 / 16.19 KB） |
| 迁移 | `compliance/0001`、`airspace/0002`、`applications/0003` + `0004` 均已落库 |

`verify:console` 会顺带实拍 4 张预览图到 `output/界面预览/`（运行概览、合规预审报告、
指挥中心、区域登记切换回归），除登录与纯读预审外不写数据库；用
`CONSOLE_SHOTS=0` 可关闭截图。前面两节表格为 2026-11-09 基线结果。

## 开发约定（改代码前必读）

- **坐标系**：全库 WGS84（EPSG:4326）。前端高德地图是 GCJ-02，取点后必须转
  WGS84 再提交；转换实现见 `frontend/src/geo/coord.js`（纯函数，有单测）。
  接口层通过 `airshow.fields.GeometryField` 统一做 GeoJSON 读写；
  前端几何工具见 `frontend/src/geo/geometry.js`，内部一律用未闭合的 WGS84 顶点环。
- **状态机**：状态只能通过 `applications.services.transition.transition()` 变更，
  禁止 `queryset.update(status=...)`，后台表单中状态字段已置为只读。
- **冲突检测**：`check_conflicts()` 是纯读函数，可独立单元测试；
  `apply_check_result()` 负责把结果写回申请单。
- **提交 / 预审并发**：必须包在 `transaction.atomic()` 内，并取
  `pg_advisory_xact_lock`（申请单级键 = `8_000_000 + pk`；编号生成全局键
  `7_000_001`）。`select_for_update()` 不要叠加 nullable FK 的
  `select_related()`，否则 PostgreSQL 报
  `FOR UPDATE cannot be applied to the nullable side of an outer join`。
- **时间**：`USE_TZ = True` 不可关闭，全部按 UTC 存储，展示层转本地时区。
- **操作日志**：`audit.OperationLog` 只增不改不删；业务动作用
  `audit.services.log_action()` 显式记录，HTTP 写请求由中间件兜底。

## 环境说明

- 后端依赖系统级 GDAL / GEOS / PROJ，**Windows 本机直接跑 `manage.py` 会因缺少
  GDAL 而失败**，因此统一在容器内运行。
- 国内网络：`docker-compose.yml` 中已通过 build args 指向镜像代理
  （`docker.1ms.run`）与阿里云 apt / PyPI 源。换到海外环境时删掉这三个 args
  即可走官方源。
- 数据库账号以 `docker-compose.yml` 为准，`backend/airshow/settings.py`
  通过环境变量读取，本机直连时回落到 `127.0.0.1` / `gaussdb`。
- `DEBUG=1` 时由 runserver 直接提供 `/media/` 上传附件；生产需交给 Nginx / 对象存储。

## 已知待办

- [x] 接口层：JWT、申请 CRUD、冲突预检与提交、内部预审、空域/禁飞区 GeoJSON 写入
- [x] `check_conflicts()` 基础单测（C-01 / C-06 / C-08 场景已覆盖）
- [x] 前端工程：原型迁入 Vite，接通 JWT 登录与 `/api/zones/`、
      `/api/no-fly-zones/` 写入，完成绘制 → 落库 → 回读闭环
- [x] 参考平台合规规则引擎：`CMP-*` 判定、风险评分、M01~M09 材料、申报路径、
      时间槽容量、地形高程、站内通知、运行时配置（2026-11-11）
- [x] 运行概览、独立合规预审报告、指挥中心大屏、预审台四种决定（2026-11-11）
- [ ] 补齐 C-02 ~ C-05、C-07 的规则级单元测试
- [ ] 参考 PDF 仅含前 30 页源码与后 30 页 CSS，服务端路由 / 前端组件源码未提供；
      中文展示文案按规则语义补全并以 `REFERENCE_TEXT_GAP` 标注，如需逐字对齐需完整源码
- [ ] 公安报备、跨区会签目前只输出规则判定与建议，未对接外部政务系统
- [ ] `backend/airspace/admin.py` 的 `GISModelAdmin` 默认 `OSMWidget` 底图不合规，
      改为只读或替换为合规底图
- [ ] `docker-compose.yml` 中 `backend` 的启动命令改为 gunicorn（生产）
- [ ] 补充 `.env.example` 并把 `SECRET_KEY` 从代码默认值改为环境变量强校验
