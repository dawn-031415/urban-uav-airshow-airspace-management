# -*- coding: utf-8 -*-
"""生成团队交付包：源码 zip + 软件工程文档 zip + 接手说明 + 清单。"""
from pathlib import Path
import hashlib
import os
import zipfile

# 相对脚本位置定位仓库根目录，避免硬编码本机绝对路径（队员解压到任意目录均可运行）
ROOT = Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "output" / "团队交付"
OUT.mkdir(parents=True, exist_ok=True)
# 默认生成当日新包；旧 20261117 / 20261129 包保留不覆盖，可用环境变量改日期重跑
STAMP = os.environ.get("DELIVERY_STAMP", "20261130")
SRC_ZIP = OUT / f"drone-airspace-system_源码_{STAMP}.zip"
DOC_ZIP = OUT / f"软件工程全套文档_{STAMP}.zip"
GUIDE = OUT / "团队接手与本地部署说明.md"
MANIFEST = OUT / f"交付清单_{STAMP}.md"

EXCLUDE_DIRS = {
    ".git", ".workbuddy", ".venv", "venv", "node_modules", "dist",
    "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache", ".vite",
    "media", "staticfiles", ".idea", ".vscode",
}
# output/ 不再整体排除：只放行 output/四人开发/ 的内部协作文档，
# 其余（任务卡 docx、界面预览截图、旧交付包、11 份正式 docx）不进源码包。
OUTPUT_WHITELIST = {"四人开发"}
EXCLUDE_FILES = {
    ".env.local", ".DS_Store", "Thumbs.db", "db.sqlite3",
    "城市无人机飞行表演空域管理系统_数据模型代码骨架.zip",
}
EXCLUDE_SUFFIX = {".pyc", ".pyo", ".log", ".zip", ".png", ".jpg", ".jpeg"}

# ---- 可移植版启动脚本：相对路径 + 纯 ASCII + CRLF ----
START_DB = """@echo off
setlocal
title Drone Airspace - Database / Backend Launcher

echo ==========================================
echo   Drone Airspace Management System
echo   Database + backend launcher
echo ==========================================
echo.
echo NOTE: ASCII-only on purpose. cmd.exe may mis-parse UTF-8 batch files.

cd /d "%~dp0"
if errorlevel 1 (
    echo [ERROR] Cannot enter the project directory.
    pause
    exit /b 1
)

where docker >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Docker not found. Install Docker Desktop first.
    pause
    exit /b 1
)

echo [1/2] Starting postgis + backend (first run builds the image) ...
docker compose up -d
if errorlevel 1 (
    echo [ERROR] docker compose up failed. Is Docker Desktop running?
    pause
    exit /b 1
)

echo.
echo [2/2] Current containers:
docker compose ps
echo.
echo Backend API : http://127.0.0.1:8000/api/
echo Database    : localhost:5432 / work_db / gaussdb / dev_pass
echo.
echo First run only, run these in the project root:
echo   docker compose exec backend python manage.py migrate
echo   docker compose exec backend python manage.py seed_demo
echo   docker compose exec backend python manage.py seed_reference
echo.
echo Then start the frontend: double-click start-frontend.bat
echo.
pause
""".replace("\n", "\r\n")

# 本地也同步修正（原文件含硬编码绝对路径，队员解压到任意目录都会失败）
(ROOT / "start-db.bat").write_bytes(START_DB.encode("ascii"))

GUIDE_TEXT = """# 团队接手与本地部署说明

> 交付日期：2026-11-30 ｜ 版本：V1.4（对应最终检查后的 main，含第2批、地图选区、B-R01/C-R01、D-R02 返工、C 代签、14 条 339/339 与端到端 13/13 实测）
> 适用对象：需要拿到源码、在本机运行并继续修改的队员
> 本期同伴产物：`output/四人开发/` 内契约定稿、FR 追踪、联调 / PR Review / 测试报告 / 演示记录均已随包附上。

---

## 一、先读这一条

**把 `drone-airspace-system_源码_20261117.zip` 解压到任意不含中文和空格的路径**
（例如 `D:\\work\\drone-airspace-system`），解压后得到的根目录里应有
`docker-compose.yml`、`backend/`、`frontend/` 和 `start-*.bat`。
所有命令都在**这个根目录**执行。

包内**不含** `node_modules/`、`.venv/`、`frontend/.env.local`、`backend/media/`
和 `.git/`，这是刻意的：依赖由 `npm install` / Docker 镜像现场生成，
`.env.local` 含本机申请的高德地图 Key，不应在团队间流传。

包内**含** `output/四人开发/`（本期内部协作文档）与随包的 `团队接手与本地部署说明.md`；
`output/软件工程全套文档/` 的 11 份正式 docx 单独放在文档 zip，不重复进源码包。

---

## 二、前置环境

| 依赖 | 版本 / 说明 |
|---|---|
| Docker Desktop | 必须**先启动**，后端和 PostGIS 都在容器里跑 |
| Node.js | >= 20.19（Vite 7 要求），自带 npm |
| 浏览器 | Edge / Chrome，用于前端与 `verify:boot`、`verify:console` |
| Git | 可选，建议团队自行建仓做版本管理 |

> Windows 本机**不需要**装 GDAL / GEOS / PROJ：这些系统库已打进 backend 镜像，
> 所有 `python manage.py ...` 命令都要走 `docker compose exec backend`。

---

## 三、五步跑起来

在项目根目录打开终端（Windows 也可双击 `start-db.bat` / `start-frontend.bat`）：

```bash
# 1. 启动 PostGIS + Django 后端（首次构建镜像约几分钟）
docker compose up -d

# 2. 建表（包内已自带全部 migrations，直接 migrate，不要重新 makemigrations）
docker compose exec backend python manage.py migrate

# 3. 导入演示数据：3 个空域 + 3 个禁飞区 + 4 个测试账号
docker compose exec backend python manage.py seed_demo

# 3b. 导入参考平台数据：规则配置 / 地形高程 / 材料库 / 六级空域 / 站内通知
#     默认不生成申请单，避免干扰 C-01~C-08 冲突验收
docker compose exec backend python manage.py seed_reference

# 4. 启动前端（另开一个终端）
cd frontend
npm install
npm run dev
```

访问入口：

| 入口 | 地址 |
|---|---|
| 前端（运行概览 / 区域登记 / 申请审核 / 指挥中心） | http://127.0.0.1:5173/ |
| Django 后台 | http://localhost:8000/admin/ |
| API 根路径 | http://localhost:8000/api/ |
| 数据库 | `localhost:5432` / `work_db` / `gaussdb` / `dev_pass` |

演示账号：`applicant01/app123456`、`org01/org123456`、
`reviewer01/rev123456`、`admin01/adm123456`。
**只有审核员 / 管理员能写入区域**，申请者账号只读。

---

## 四、高德地图 Key（可选）

```
copy frontend\\.env.example frontend\\.env.local
```

然后自行到高德开放平台申请 **Web 端（JS API）2.0** 的 Key 和配套的
安全密钥 `jscode`，填入 `.env.local`。注意：

- 必须选「Web端」，「Web服务」类型的 Key 会报 `USERKEY_PLAT_NOMATCH`；
- 需为该 Key 配置 Referer 白名单，本地开发要包含 `localhost` / `127.0.0.1`；
- **不要把含真实 Key 的 `.env.local` 提交到仓库或发到群里**；
- 不配置也没关系，前端会自动降级为「无底图坐标画板」，
  绘制 → 提交 → 回读的闭环依然可用。

---

## 五、改代码前必读的约定

| 约定 | 说明 |
|---|---|
| 坐标系 | 全库 WGS84 / EPSG:4326；高德是 GCJ-02，取点后须转 WGS84 再提交 |
| 时区 | `USE_TZ=True`，UTC 存储、展示层转本地时区 |
| 状态机 | 状态只能经 `applications.services.transition.transition()` 变更，禁止 `queryset.update(status=...)`；提交/批复在事务 + advisory lock 内 |
| 合规规则 | 唯一真源是 `backend/compliance/rules.py`；前端只做归一化与展示，不要重复实现规则 |
| 四个视图 | `console`（默认）/ `areas` / `flow` / `command`；面板 id 用 `main.js` 的 `PANEL_IDS` 显式映射，不能用 `${view}Panel` 拼接（区域登记的历史 id 是单数 `areaPanel`） |
| 提示函数 | `ui.js` 的 `toast(message, ms)` 第二参是毫秒数；`setStatus(message, kind)` 第二参才是 CSS 类 |
| 启动方式 | **不要双击 `frontend/index.html`**，必须走 Vite；`start-*.bat` 保持纯 ASCII + CRLF，不要加 `chcp 65001` |
| 底图合规 | 指挥中心大屏仅自绘经纬度网格，不含底图 / 国界 / 行政区划，不是地图产品 |

后端响应同时提供新的 camelCase / `PASS|WARN|BLOCK` 和旧 snake_case 别名，
前端 `normalizePrecheck()` / `normalizeComplianceResult()` 双向兼容，改动时别只改一半。

---

## 六、改完跑一遍验收

```bash
# 后端（在容器里）
docker compose exec backend python manage.py test compliance applications -v 1   # 93
docker compose exec backend python manage.py verify_demo                        # 14
docker compose exec backend python manage.py verify_api                         # 20
docker compose exec backend python manage.py verify_reference                   # 43

# 前端（在 frontend 目录）
npm test                # 51
npm run verify:flow      # 20（内存后端，不写库）
npm run verify:ui        # 18
npm run verify:closure   # 32
npm run verify:boot      # 8（Edge headless）
npm run verify:portals   # 10（双门户结构与管理员权限，需后端）
npm run verify:approval  # 6（管理员批复 E2E，需后端；会留 1 份演示申请，测后清理）
npm run verify:console   # 18（须在 approval 之后跑；后端脚本会清空申请）
npm run verify:live-check # 6（先起 Vite 5173，验证 400ms 防抖实时冲突提示）
npm run build            # 双入口 index.html + applicant.html
```

`verify:closure` / `verify:ui` 会创建并清理自己的记录；`verify:flow` 不写库；
固定顺序：B1~B4 → F1/F3~F6/F8 → F9 approval → F7 console → F10 live-check → F2 build。
后端验证会清空申请，F9 会留已批复申请，清理后须复测 B2/B3；`CONSOLE_SHOTS=0` 可关闭截图。
合计 14 条命令 **339/339**（后端 170、前端 169），详见 `output/四人开发/test-report-本期.md` §7。
另：`npm run verify:amap-modes`（D-R02 高德 Key 双模式 6/6，A 已复跑）依赖本地 `.env.local`
的有效 Key + jscode，属条件验证脚本，**不纳入统一门禁**；见 `A复核_D_R02返工.md`。

---

## 七、可能卡住的地方

1. **镜像拉不下来**：`docker-compose.yml` 里 `BASE_IMAGE` 用了
   `docker.1ms.run/library/python:3.12-slim`，pip 走阿里云镜像，
   是为国内网络配的。换环境时改回官方源 / 删掉这三行 build args 即可。
2. **端口冲突**：8000（后端）、5432（PostGIS）、5173（Vite）被占用时，
   先停掉本机同端口服务，或改 `docker-compose.yml` / `vite.config.js`。
3. **登录按钮没反应 / 页面无样式**：多半是用 `file://` 直接打开了
   `index.html`，改用 `npm run dev` 启动后访问 5173。
4. **`npm install` 报引擎错误**：确认 `node -v` >= 20.19。
5. **数据想重来**：`docker compose down -v` 会**删掉数据卷**，务必确认后执行；
   之后重新 `up -d` → `migrate` → `seed_demo` → `seed_reference`。

---

## 八、随包文档

`软件工程全套文档_20261117.zip` 内含 11 份正式 docx（总览 + 立项 / 需求 /
计划 / 概要 / 详细 / 测试计划 / 测试报告 / 部署 / 用户手册 / 验收），
以及唯一事实源 `_事实基线.md`、`content/*.md` 和批量排版脚本。
需要修订文档时**先改事实基线**，再跑
`python cleanup.py && python cleanup2.py && python build_all.py`。

更细的接口清单、字段对齐、规则引擎说明见根目录 `README.md`、
`frontend/README.md` 和 `backend/README.md`。
"""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def iter_source_files():
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT)
        parts = rel.parts
        if parts[0] == "output":
            # 只放行 output/<白名单>/ 下的文件
            if len(parts) < 3 or parts[1] not in OUTPUT_WHITELIST:
                continue
        elif len(parts) > 1 and any(p in EXCLUDE_DIRS for p in parts[:-1]):
            continue
        if parts[0] in EXCLUDE_DIRS or rel.name in EXCLUDE_FILES:
            continue
        if path.suffix.lower() in EXCLUDE_SUFFIX:
            continue
        yield path, rel


def build_source_zip():
    count = 0
    with zipfile.ZipFile(SRC_ZIP, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path, rel in iter_source_files():
            arc = "drone-airspace-system/" + rel.as_posix()
            if rel.as_posix() == "start-db.bat":
                z.writestr(arc, START_DB.encode("ascii"))
            else:
                z.write(path, arc)
            count += 1
        z.writestr("drone-airspace-system/团队接手与本地部署说明.md", GUIDE_TEXT.encode("utf-8"))
        count += 1
    return count


def build_doc_zip():
    doc_root = ROOT / "output" / "软件工程全套文档"
    count = 0
    with zipfile.ZipFile(DOC_ZIP, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in sorted(doc_root.rglob("*")):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            z.write(path, "软件工程全套文档/" + path.relative_to(doc_root).as_posix())
            count += 1
    return count


# 接手说明内的包名随 STAMP 同步，避免重跑后仍指向旧包
GUIDE_TEXT = GUIDE_TEXT.replace("20261117", STAMP)

GUIDE.write_text(GUIDE_TEXT, encoding="utf-8")
n_src = build_source_zip()
n_doc = build_doc_zip()

files = [GUIDE, SRC_ZIP, DOC_ZIP]
lines = [
    f"# 团队资产交付清单 · {STAMP}",
    "",
    "| 文件 | 大小 | SHA256 |",
    "|---|---|---|",
]
for p in files:
    lines.append(f"| `{p.name}` | {p.stat().st_size:,} B | `{sha256(p)}` |")
lines += [
    "",
    f"- 源码包内文件数：{n_src}（含顶层接手说明）；文档包内文件数：{n_doc}。",
    "- 源码包已排除：`.git/`、`.workbuddy/`、`backend/.venv/`、`frontend/node_modules/`、",
    "  `frontend/dist/`、`backend/media/`、`__pycache__/`、`*.pyc`、`*.log`、",
    "  `frontend/.env.local`（含真实高德 Key）、`output/` 下的任务卡 / 截图 / 旧交付包 / 正式 docx、顶层旧 zip。",
    "- 源码包**已纳入 `output/四人开发/`**（契约 V1.0、FR 追踪、联调清单、PR Review、测试报告、",
    "  第2批任务卡、剩余任务书（已回填）、C 任务书、D 分支返工说明、D-R02 返工复核、B2-04 预留方案、"
    "  C 代签说明、端到端功能实测与可复跑脚本 e2e_smoke_test.py、演示记录等内部协作文档），便于队员直接查阅本期集成结论。",
    "- 已修正 `start-db.bat`：原文件硬编码 `C:\\Users\\17501\\...` 且含中文 + `chcp 65001`，",
    "  改为 `cd /d \"%~dp0\"` 相对路径、纯 ASCII、CRLF，解压到任意目录均可运行。",
    "- 包内 `migrations/` 已完整，队员直接 `migrate`，无需 `makemigrations`。",
    "",
]
MANIFEST.write_text("\n".join(lines), encoding="utf-8")

print("=== 交付产物 ===")
for p in files + [MANIFEST]:
    print(f"{p.name}\t{p.stat().st_size:,} B")
print(f"源码包文件数={n_src}  文档包文件数={n_doc}")
