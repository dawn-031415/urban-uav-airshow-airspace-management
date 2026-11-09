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
├── frontend/                    # 前端：airspace-register.html（高德地图区域登记原型，单文件）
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
```

访问：

| 入口 | 地址 |
|---|---|
| Django 后台 | http://localhost:8000/admin/ |
| API 根路径 | http://localhost:8000/api/ |
| 地图区域登记原型 | 直接用浏览器打开 `frontend/airspace-register.html`，无需构建 |
| 数据库 | `localhost:5432` / `work_db` / `gaussdb` / `dev_pass` |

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
```

## 地图区域登记原型（2026-11-09 新增）

项目已在 `frontend/airspace-register.html` 落地单文件原型，基于高德地图 JS API 2.0
实现空域分区 / 禁飞区的可视化登记，无需构建工具，浏览器直接打开即可。

### 启用步骤

1. 在[高德开放平台控制台](https://console.amap.com/dev/index)创建应用，添加 **Web 端（JS API）** 类型的 Key；
   2021-12-02 之后申请的 Key 会同时生成安全密钥 `jscode`，两者必须配对使用。
2. 为该 Key 配置域名白名单（本地开发可填 `localhost` / `127.0.0.1`）。
3. 替换文件顶部 JS 中的 `AMAP_KEY` 与 `AMAP_SECURITY_CODE` 两个占位符，刷新页面。
   未替换时页面只显示"地图待加载"提示，不会发起地图请求。

> 仓库内**不得提交有效 Key**。正式环境须配置 Referer 域名白名单；
> 商用场景的安全密钥应由后端代理签发，不要明文放在前端 JS 中。

### 原型能力

| 能力 | 说明 |
|---|---|
| 绘制与编辑 | `MouseTool` 点选绘制多边形，`PolygonEditor` 拖动顶点调整边界 |
| 区域登记 | 左侧表单字段对齐 `AirspaceZone` / `NoFlyZone`：编号、名称、类型、高度区间、缓冲区、启用状态等，支持多区域列表管理 |
| 导出 | 导出 WGS84（EPSG:4326）`MultiPolygon` GeoJSON，可直接作为接口层请求体 |
| 回导 | 导入上述 JSON，转换回 GCJ-02 后在地图上复现，便于复核边界 |

### 与后端的衔接与限制

- **坐标链路**：高德取点为 GCJ-02 → 前端 `gcj02ToWgs84()` 迭代反算 → 导出 WGS84；
  后端 `MultiPolygonField(srid=4326)` 只接收 WGS84。高德官方 Web 服务只提供
  WGS84 → GCJ-02 单向转换，反向由本原型自行实现，已用 `116.3912, 39.9075`
  验证可精确往返（误差 0）。
- **落库通道已打通**：接口层提供 `/api/zones/` 与 `/api/no-fly-zones/` 的写入端点，
  边界字段直接接收原型导出的 GeoJSON；写操作限审核人员 / 管理员。
  原型目前仍是纯静态页面，尚未发起这些请求，接入工作属于前端工程阶段。
- **后台控件合规隐患**：`backend/airspace/admin.py` 两个 Admin 继承 `GISModelAdmin`，
  Django 默认配 `OSMWidget`，底图为 OpenStreetMap 瓦片，**不在国内地图合规白名单内**。
  区域登记请统一走本原型或 API；后台这两个控件后续改为只读或替换为合规底图。

### 地图合规约定

- 底图服务商仅限合规白名单（腾讯地图、高德地图、百度地图、天地图）；本项目选用高德地图。
- 不内置任何有效 Key；Key 与安全密钥由使用者自行申请并替换占位符。
- 演示坐标一律为虚构值，禁止录入真实军事禁区、涉密单位或未公开敏感坐标。
- 涉及个人信息的位置数据不得采集、存储或公开发布。

## 开发约定（改代码前必读）

- **坐标系**：全库 WGS84（EPSG:4326）。前端高德地图是 GCJ-02，
  取点后必须转 WGS84 再提交；后端只接收 WGS84。转换实现见 `frontend/airspace-register.html`。
  接口层通过 `airshow.fields.GeometryField` 统一做 GeoJSON 读写。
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
- [ ] 补齐 C-02 ~ C-05、C-07 的规则级单元测试
- [ ] 前端工程：把 `frontend/airspace-register.html` 迁入 Vite 工程，调用登录与
      `/api/zones/`、`/api/no-fly-zones/` 写入端点完成真正落库
- [ ] `backend/airspace/admin.py` 的 `GISModelAdmin` 默认 `OSMWidget` 底图不合规，
      改为只读或替换为合规底图
- [ ] `docker-compose.yml` 中 `backend` 的启动命令改为 gunicorn（生产）
- [ ] 补充 `.env.example` 并把 `SECRET_KEY` 从代码默认值改为环境变量强校验
