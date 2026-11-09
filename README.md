# 城市无人机飞行表演空域管理系统

面向城市无人机编队表演的空域申请与审核系统。核心能力：空域/禁飞区管理、
飞行申请提交、规则化冲突检测、审核批复与全流程操作留痕。

## 目录结构

```text
drone-airspace-system/
├── backend/                     # Django 6.1 后端（容器内运行）
│   ├── airshow/                 # 配置：settings / urls / fields / permissions
│   │   ├── fields.py            # GeoJSON <-> GEOSGeometry 适配（WGS84）
│   │   └── urls.py              # /admin/ 与 /api/ 路由总入口
│   ├── accounts/                # 自定义用户：申请者 / 审核人员 / 管理员
│   ├── airspace/                # 空域分区、禁飞区（PostGIS 几何字段）
│   │   ├── serializers.py       # 边界以 GeoJSON 读写
│   │   └── views.py             # 读开放、写限审核人员
│   ├── applications/            # 飞行申请、机型、附件、审核记录
│   │   ├── serializers.py       # 申请单读写（含机型嵌套写入）
│   │   ├── views.py             # CRUD / 预检 / 提交 / 审核台
│   │   ├── tests.py             # 接口层单测（17 项）
│   │   ├── services/
│   │   │   ├── conflict.py      # 冲突检测 C-01 ~ C-08（纯读，可单测）
│   │   │   └── transition.py    # 状态机 + 受理编号生成
│   │   └── management/commands/
│   │       ├── seed_demo.py     # 演示数据
│   │       ├── verify_demo.py   # 模型层验收（14 项）
│   │       └── verify_api.py    # 接口层验收（20 项）
│   ├── audit/                   # 操作日志（只增不改不删）+ 中间件
│   ├── Dockerfile               # python:3.12-slim + GDAL/GEOS/PROJ
│   └── requirements.txt
├── frontend/                    # Vite 前端工程（区域登记工作台）
│   ├── src/api/                 # HTTP 客户端、JWT、空域 CRUD 与载荷转换
│   ├── src/geo/                 # GCJ-02<->WGS84、GeoJSON 几何工具（纯函数）
│   ├── src/map/                 # 高德地图 / 无底图画板双适配器
│   ├── src/views/               # 登录视图、区域登记工作台
│   ├── tests/ scripts/          # 19 项单测 + HTTP / UI 闭环验证
│   └── legacy/                  # 归档的单文件原型（仅供参考）
├── docker-compose.yml           # postgis + backend 两个服务
└── start-db.bat                 # 数据库一键启动（Windows）
```

## 快速开始

前置：Docker Desktop 已启动。

```bash
# 1. 启动数据库与后端（首次会构建镜像，需要几分钟）
docker compose up -d

# 2. 生成并执行迁移
docker compose exec backend python manage.py makemigrations accounts airspace applications audit
docker compose exec backend python manage.py migrate

# 3. 导入演示数据（3 个空域 + 3 个禁飞区 + 4 个测试账号）
docker compose exec backend python manage.py seed_demo

# 4. 建立后台管理员（若需要独立于 seed 数据的账号）
docker compose exec backend python manage.py createsuperuser

# 5. 启动前端（另开一个终端）
cd frontend && npm install && npm run dev
```

访问：

| 入口 | 地址 |
|---|---|
| 前端区域登记工作台 | http://127.0.0.1:5173/ |
| Django 后台 | http://localhost:8000/admin/ |
| API 根路径 | http://localhost:8000/api/ |
| 数据库 | `localhost:5432` / `work_db` / `gaussdb` / `dev_pass` |

前端用 `reviewer01 / rev123456` 或 `admin01 / adm123456` 登录才能写入区域；申请者账号只读。

### 演示账号

| 账号 | 密码 | 角色 |
|---|---|---|
| `applicant01` | `app123456` | 申请者（个人） |
| `org01` | `org123456` | 申请者（单位） |
| `reviewer01` | `rev123456` | 审核人员 |
| `admin01` | `adm123456` | 管理员（含后台权限） |

> 演示数据中的几何坐标为虚构值，仅用于本地开发与验收。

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
| GET / POST | `/api/zones/` | 空域分区列表 / 新增 | 读登录，写审核员 |
| GET / PUT / PATCH / DELETE | `/api/zones/{id}/` | 空域分区维护 | 写审核员 |
| GET / POST | `/api/no-fly-zones/` | 禁飞区列表 / 新增 | 读登录，写审核员 |
| GET / PUT / PATCH / DELETE | `/api/no-fly-zones/{id}/` | 禁飞区维护 | 写审核员 |
| GET / POST | `/api/applications/` | 申请列表 / 新建草稿 | 登录；申请者只见本人 |
| GET / PUT / PATCH / DELETE | `/api/applications/{id}/` | 详情 / 修改 / 删除（仅草稿） | 本人或管理员 |
| GET | `/api/applications/{id}/conflicts/` | 冲突预检（纯读、不落库） | 登录 |
| POST | `/api/applications/{id}/submit/` | 提交；阻断级冲突返回 409 + 判定明细 | 本人 |
| POST | `/api/applications/{id}/approve/` | 批复，`opinion` 必填 | 审核员 |
| POST | `/api/applications/{id}/reject/` | 驳回，`opinion` 必填 | 审核员 |
| POST | `/api/applications/{id}/cancel/` | 取消 | 本人 |
| POST | `/api/applications/{id}/revise/` | 已驳回退回草稿 | 本人 |
| POST | `/api/applications/{id}/attachments/` | 上传附件（multipart，≤10MB） | 本人，仅草稿 |
| GET | `/api/applications/review-queue/` | 待审核队列 | 审核员 |
| GET | `/api/operation-logs/` | 操作日志 | 审核员 |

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

# 预检 → 提交 → 审核员批复
curl -H "Authorization: Bearer $TOKEN" .../api/applications/1/conflicts/
curl -X POST -H "Authorization: Bearer $TOKEN" .../api/applications/1/submit/
```

### 关键行为约定

- **草稿无受理编号**：`application_no` 为 `NULL`（PostgreSQL 下 unique 允许多个
  NULL），提交时才生成 `FA + yyyyMMdd + 四位流水`。
- **提交**：事务内先取申请单级 advisory lock，跑 `check_conflicts()`；
  `blocking` 直接 409 且不落库，`warning` 允许提交并把快照写入
  `conflict_snapshot`。编号生成另有一把全局锁防撞号。
- **审核**：`approve` / `reject` 必须带 `opinion`，生成 `ReviewRecord`，
  全程只经 `transition()` 改状态；重复审核 / 非法迁移返回 409。
- **角色隔离**：申请者只能看本人单据；审核人员与管理员可见全部；
  非草稿不可修改或删除。

### 验收命令

```bash
docker compose exec backend python manage.py test applications -v 2  # 17 项单测（独立测试库）
docker compose exec backend python manage.py verify_api              # 20 项接口验收（真实库，事务回滚）
docker compose exec backend python manage.py verify_demo             # 14 项模型层验收

cd frontend
npm test                       # 19 项前端单测（纯函数，无需后端）
npm run verify:closure         # 32 项真实 HTTP 闭环（需后端运行）
npm run verify:ui              # 18 项 jsdom UI 交互闭环（需后端运行）
```

## 前端工程 · 区域登记工作台（2026-11-09 完成）

`frontend/` 已从单文件原型升级为 Vite 工程，并完成真正的落库闭环。详细文档见
[frontend/README.md](frontend/README.md)；旧原型归档在 `frontend/legacy/`，不再维护。

```bash
cd frontend
npm install
npm run dev                  # http://127.0.0.1:5173/，/api 由 Vite 代理到 8000
npm test                     # 19 项单测
npm run verify:closure       # 32 项真实 HTTP 闭环
npm run verify:ui            # 18 项 jsdom UI 交互闭环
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
   与配对的安全密钥 `jscode`，配置 Referer 域名白名单（`localhost` / `127.0.0.1`）。
2. `cp frontend/.env.example frontend/.env.local`，填入 `VITE_AMAP_KEY` 与
   `VITE_AMAP_SECURITY_CODE`。`.env.local` 已被忽略，仓库内不含任何有效 Key。
3. **不配置也能完整使用**：自动降级为无底图坐标画板（仅经纬度网格，不含底图瓦片、
   国界、行政区划或地名，不是地图产品），绘制 → 提交 → 回读链路完全可用。

> 生产环境的安全密钥应由后端代理签发，不要明文放在前端 JS 中。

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

### 验收结果

| 项目 | 结果 |
|---|---|
| `npm test` | 19 / 19 |
| `npm run verify:closure` | 32 / 32（登录、读取、新增、修改、403 权限、刷新、删除、无残留） |
| `npm run verify:ui` | 18 / 18（jsdom 模拟绘制 → 填表 → 提交 → 真实落库 → 回读渲染 → 登出） |
| `npm run build` | 16 模块，28.84 KB JS / 7.36 KB CSS |
| Vite dev + 代理 | 首页 200、未认证 401、登录后 `zones` 200 |

两个验证脚本只删除自己本次创建的记录，可重复运行；`API_BASE` 可覆盖后端地址。

## 开发约定（改代码前必读）

- **坐标系**：全库 WGS84（EPSG:4326）。前端高德地图是 GCJ-02，取点后必须转
  WGS84 再提交；转换实现见 `frontend/src/geo/coord.js`（纯函数，有单测）。
  接口层通过 `airshow.fields.GeometryField` 统一做 GeoJSON 读写；
  前端几何工具见 `frontend/src/geo/geometry.js`，内部一律用未闭合的 WGS84 顶点环。
- **状态机**：状态只能通过 `applications.services.transition.transition()` 变更，
  禁止 `queryset.update(status=...)`，后台表单中状态字段已置为只读。
- **冲突检测**：`check_conflicts()` 是纯读函数，可独立单元测试；
  `apply_check_result()` 负责把结果写回申请单。
- **提交 / 批复并发**：必须包在 `transaction.atomic()` 内，并取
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

- [x] 接口层：JWT、申请 CRUD、冲突预检与提交、审核批复、空域/禁飞区 GeoJSON 写入
- [x] `check_conflicts()` 基础单测（C-01 / C-06 / C-08 场景已覆盖）
- [x] 前端工程：原型迁入 Vite，接通 JWT 登录与 `/api/zones/`、
      `/api/no-fly-zones/` 写入，完成绘制 → 落库 → 回读闭环
- [ ] 补齐 C-02 ~ C-05、C-07 的规则级单元测试
- [ ] 前端申请单页面：对接 `/api/applications/` 的草稿、冲突预检、提交与审核台
- [ ] `backend/airspace/admin.py` 的 `GISModelAdmin` 默认 `OSMWidget` 底图不合规，
      改为只读或替换为合规底图
- [ ] `docker-compose.yml` 中 `backend` 的启动命令改为 gunicorn（生产）
- [ ] 补充 `.env.example` 并把 `SECRET_KEY` 从代码默认值改为环境变量强校验
