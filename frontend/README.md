# 前端工程 · 空域区域登记工作台

把原先的单文件原型 `legacy/airspace-register.html` 迁入 Vite 工程，并真正对接后端：
**JWT 登录 → 读取服务端图层 → 绘制 / 编辑 → 提交 `/api/zones/` 或 `/api/no-fly-zones/` → 回读刷新 → 删除**。

技术栈：Vite 7 + 原生 ES Modules（无前端框架依赖），Node 22 内置 `node:test` 做单测，
`jsdom` 仅用于 UI 层自动化验证。

## 快速开始

```bash
cd frontend
npm install                 # 国内环境如拉不动可用 --registry=https://registry.npmmirror.com
npm run dev                 # http://127.0.0.1:5173/
```

后端需先启动（`docker compose up -d` 并 `seed_demo`）。Vite 通过 `vite.config.js` 把
`/api` 代理到 `http://localhost:8000`，因此开发期无需处理 CORS。后端不在 8000 端口时
设置 `VITE_PROXY_TARGET`。

| 命令 | 作用 |
|---|---|
| `npm run dev` | 开发服务器（5173，含 API 代理） |
| `npm run build` | 产出 `dist/` |
| `npm run preview` | 预览构建产物（4173） |
| `npm test` | 19 项纯函数单测（坐标 / 几何 / 载荷 / HTTP 客户端） |
| `npm run verify:closure` | 32 项真实 HTTP 闭环（需后端运行） |
| `npm run verify:ui` | 18 项 jsdom UI 交互闭环（需后端运行） |

两个验证脚本都只删除自己本次创建的记录，可重复运行；`API_BASE` 可覆盖后端地址。

## 配置高德 Key（可选）

```bash
cp .env.example .env.local
```

在[高德开放平台控制台](https://console.amap.com/dev/index)创建 **Web 端（JS API）** Key，
把 Key 与配对的安全密钥 `jscode` 填入 `.env.local` 的 `VITE_AMAP_KEY` /
`VITE_AMAP_SECURITY_CODE`，并为 Key 配置 Referer 域名白名单（`localhost` / `127.0.0.1`）。

> 仓库内**不得提交有效 Key**，`.env.local` 已被 `.gitignore` 排除。生产环境的
> 安全密钥应由后端代理签发，不要明文放在前端 JS 中。

**不配置也能完整使用**：未检测到有效 Key 时自动降级为「无底图坐标画板」，
绘制、编辑、提交、回读、删除全部可用，适合本地开发与自动化验证。
高德 Key 无效或 Loader 加载失败时也会自动降级。

## 两种地图模式

| 模式 | 触发条件 | 坐标链路 | 说明 |
|---|---|---|---|
| `amap` | 已配置有效 Key + 安全密钥 | 取点 GCJ-02 → `gcj02ToWgs84()` → 落库 WGS84；回读后再转 GCJ-02 显示 | 高德地图 JS API 2.0，`MouseTool` 绘制、`PolygonEditor` 编辑 |
| `grid` | 未配置 / 加载失败 | 直接按 WGS84 录入 | 自绘经纬度网格，**不含底图瓦片、国界、行政区划或地名，不是地图产品** |

两者实现同一套适配器接口（`src/map/`），上层视图不感知差异。底图服务商仅限合规白名单，
本项目使用高德地图；演示坐标一律为虚构值，禁止录入真实军事禁区、涉密单位或未公开敏感坐标。

## 目录结构

```text
frontend/
├── index.html                     # 登录视图 + 工作台 DOM 骨架
├── vite.config.js                 # dev/preview 的 /api 代理
├── .env.example                   # Key 与 API 地址模板（不含有效值）
├── src/
│   ├── main.js                    # 入口：组装客户端、视图切换、会话恢复
│   ├── config.js                  # VITE_ 环境读取与地图模式判定
│   ├── styles.css                 # 全部样式
│   ├── ui.js                      # toast / 状态栏 / 下载
│   ├── api/
│   │   ├── http.js                # fetch 封装：Bearer、401 自动刷新、DRF 错误中文化
│   │   ├── auth.js                # 登录 / me / 登出
│   │   └── areas.js               # 载荷转换 + zones / no-fly-zones CRUD
│   ├── geo/
│   │   ├── coord.js               # GCJ-02 <-> WGS84（纯函数）
│   │   └── geometry.js            # 闭合环、MultiPolygon、面积、校验、导入导出
│   ├── map/
│   │   ├── adapter.js             # 工厂 + 失败降级
│   │   ├── amap.js                # 高德适配器
│   │   └── grid.js                # 无底图坐标画板适配器
│   └── views/
│       ├── login.js               # JWT 登录
│       └── workbench.js           # 区域登记闭环主逻辑
├── tests/                         # 19 项 node:test 单测
├── scripts/
│   ├── verify-closure.mjs         # 真实 HTTP 闭环
│   └── verify-ui.mjs              # jsdom UI 交互闭环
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
6. 401 自动用 refresh 换 access 并重试原请求；403 提示「仅审核人员 / 管理员可写入」。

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

## 验收结果（2026-11-09）

| 项目 | 结果 |
|---|---|
| `npm test` | 19 / 19 |
| `npm run verify:closure` | 32 / 32（登录、读取、新增、修改、权限 403、刷新、删除、无残留） |
| `npm run verify:ui` | 18 / 18（jsdom 模拟绘制 → 填表 → 提交 → 真实落库 → 回读渲染 → 登出） |
| `npm run build` | 通过，16 模块 / 28.84 KB JS / 7.36 KB CSS |
| Vite dev + 代理 | 首页 200、`main.js` 200、未认证 401、登录后 `zones` 200 |

## 已知限制

- 当前工作台只覆盖**空域 / 禁飞区登记**；飞行申请的提交、冲突预检与审核台尚无前端页面，
  需继续对接 `/api/applications/`。
- 地图绘制目前只支持单个外环（无内环 / 多面），与 `MultiPolygon` 的单个面一一对应。
- 生产部署需把 `dist/` 交给 Nginx 等静态服务，并把后端 `runserver` 换成 gunicorn。
