# 城市无人机飞行表演空域管理系统

面向城市无人机编队表演的空域申请与审核系统。核心能力：空域/禁飞区管理、
飞行申请提交、规则化冲突检测、审核批复与全流程操作留痕。

## 目录结构

```text
drone-airspace-system/
├── backend/                  # Django 6.1 后端
│   ├── airshow/              # 项目配置（settings / urls / wsgi / asgi）
│   ├── accounts/             # 自定义用户：申请者 / 审核人员 / 管理员
│   ├── airspace/             # 空域分区、禁飞区（PostGIS 几何字段）
│   ├── applications/         # 飞行申请、机型、附件、审核记录
│   │   ├── services/
│   │   │   ├── conflict.py   # 冲突检测 C-01 ~ C-08（纯读，可单测）
│   │   │   └── transition.py # 状态机 + 受理编号生成
│   │   └── management/commands/seed_demo.py
│   ├── audit/                # 操作日志（只增不改不删）+ 中间件
│   ├── Dockerfile            # python:3.12-slim + GDAL/GEOS/PROJ
│   └── requirements.txt
├── frontend/                 # 前端（待建，Vite + 高德地图）
├── docker-compose.yml        # postgis + backend 两个服务
└── start-db.bat              # 数据库一键启动（Windows）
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
| 数据库 | `localhost:5432` / `work_db` / `gaussdb` / `dev_pass` |

### 演示账号

| 账号 | 密码 | 角色 |
|---|---|---|
| `applicant01` | `app123456` | 申请者（个人） |
| `org01` | `org123456` | 申请者（单位） |
| `reviewer01` | `rev123456` | 审核人员 |
| `admin01` | `adm123456` | 管理员（含后台权限） |

> 演示数据中的几何坐标为虚构值，仅用于本地开发与验收。

## 开发约定（改代码前必读）

- **坐标系**：全库 WGS84（EPSG:4326）。前端高德地图是 GCJ-02，
  取点后必须转 WGS84 再提交；后端只接收 WGS84。
- **状态机**：状态只能通过 `applications.services.transition.transition()` 变更，
  禁止 `queryset.update(status=...)`，后台表单中状态字段已置为只读。
- **冲突检测**：`check_conflicts()` 是纯读函数，可独立单元测试；
  `apply_check_result()` 负责把结果写回申请单。
- **提交 / 批复并发**：应包在事务内，并加
  `pg_advisory_xact_lock(hashtext('flight_conflict'))`。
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

## 已知待办

- [ ] 接口层：JWT 登录、申请 CRUD、提交、审核批复
- [ ] `check_conflicts()` 单元测试
- [ ] 前端工程（Vite + 高德地图 + GCJ-02 转 WGS84）
- [ ] `docker-compose.yml` 中 `backend` 的启动命令改为 gunicorn（生产）
