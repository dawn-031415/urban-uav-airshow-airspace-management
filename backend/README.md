# 数据模型代码骨架（与《数据模型设计说明书》V1.0 配套）

本目录是可直接落进 Django 项目的模型骨架，字段定义与设计说明书第四章数据字典一一对应。

## 目录结构

```text
models_skeleton/
├── accounts/
│   ├── __init__.py
│   └── models.py            # 自定义用户（三类角色 + 个人/单位）
├── airspace/
│   ├── __init__.py
│   └── models.py            # 空域分区、禁飞区（PostGIS 几何字段）
├── applications/
│   ├── __init__.py
│   ├── models.py            # 飞行申请、机型、附件、审核记录
│   └── services/
│       ├── __init__.py
│       ├── conflict.py      # 冲突检测（C-01 ~ C-08）
│       └── transition.py    # 状态机 + 受理编号生成
├── audit/
│   ├── __init__.py
│   ├── models.py            # 操作日志（只增不改不删）
│   └── middleware.py        # 日志中间件（待实现）
└── settings_snippet.py      # settings.py 关键配置片段
```

## 落地步骤（顺序不能反）

1. 把各目录复制进项目根（audit/middleware.py 需按项目实际自行实现，日志表结构已给出）（与 `config/` 同级），在 `INSTALLED_APPS` 注册四个应用。
2. **在第一次 `migrate` 之前**设置 `AUTH_USER_MODEL = "accounts.User"`。
   库里已建过 `auth_*` 表的，需要清库重建。
3. 合并 `settings_snippet.py` 的内容到 `config/settings.py`。
4. 依次执行 `makemigrations accounts airspace applications audit`，再 `migrate`。
5. 导入种子数据：3 个空域分区 + 3 个禁飞区 + 三类测试账号。
6. 按《数据模型设计说明书》8.3 节验收清单逐条自测。

## 关键约定（改代码前先读）

- **坐标系**：全库 WGS84（EPSG:4326）。前端高德地图是 GCJ-02，取点后必须转 WGS84 再提交；
  后端只接收 WGS84，冲突检测全程在库内完成。
- **状态机**：状态只能通过 `applications.services.transition.transition()` 变更，
  禁止 `queryset.update(status=...)`。
- **冲突检测**：`conflict.check_conflicts()` 是纯读函数，可写单元测试；
  `apply_check_result()` 负责把结果写回申请单。
- **提交/批复并发**：提交与批复动作建议包在事务里，并加
  `pg_advisory_xact_lock(hashtext('flight_conflict'))`（见说明书 5.4 节）。
- **时间**：`USE_TZ = True` 不可关闭。

## 依赖

```text
Django >= 6.1
djangorestframework
djangorestframework-simplejwt
django-cors-headers
psycopg[binary]
GDAL / GEOS / PROJ 系统库（postgis/postgis:15-3.3 镜像已内置）
```
