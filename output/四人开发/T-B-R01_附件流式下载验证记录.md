# T-B-R01 附件 API 流式下载 · 验证记录

**分支**：`feature/b-r01-attachment-download`（基于 `origin/main` d5aa5fb；任务书基线 7720852 已含）
**任务书**：DAS-REM-B-001 · B-R01 · P2-S2 · 0.5d · A 已决策「做，统一流式」
**执行日期**：2026-11-29　**执行人**：B
**口径**：attachment 下载不再返回 django-storages 对象直链，material 与 attachment 统一走 API 流式；越权 404、匿名 401；HSTS 项 A 已决策暂不启用，本任务不涉及。

## 1. 交付物

| 项 | 文件 | 说明 |
|---|---|---|
| 模型 | `backend/applications/models.py` | Attachment 加 `sha256`（CharField 64，默认空）；加 `url` property → `/api/applications/{app}/attachments/{id}/download/` |
| 迁移 | `backend/applications/migrations/0005_attachment_sha256.py` | 新增 sha256 字段；`makemigrations --check` 无变更 |
| 上传 | `backend/applications/views.py` add_attachment | 上传时经 `compliance_services.sha256_of()` 落库 sha256，操作日志带 sha256 |
| 下载 | `backend/applications/views.py` download_attachment | 新增 `GET /api/applications/{id}/attachments/{attachmentId}/download/`，`FileResponse` 流式返回 + `X-File-Sha256`；权限复用申请 queryset + 附件归属过滤 |
| 序列化 | `backend/applications/serializers.py` | `file` 改 write_only 不再回显直链；出参加 `url` + `sha256` |
| 测试 | `backend/applications/tests.py` | 新增 `AttachmentDownloadTests` 6 条用例 |
| 契约 | `output/四人开发/api-contract.md` | 映射表加 E31 一行（主表 16 条不变）；§6.1 补 E16 出参变更与 E31 说明 |
| 接口集合 | `output/四人开发/api-collection.json` | 子动作 folder 加 E31 下载示例（23→24 条） |
| 本记录 | `output/四人开发/T-B-R01_附件流式下载验证记录.md` | 命令 / 输出 / 哈希对照 |

## 2. 关键实测

### 2.1 本地模式（STORAGE_BACKEND=local）

| 项 | 实测 |
|---|---|
| 上传 | POST `/api/applications/{id}/attachments/` → 201，服务端 `sha256` 与本地计算一致 |
| 出参 | 含 `url=/api/applications/{id}/attachments/{aid}/download/`；**无 `file` 直链字段** |
| 下载 | GET download → 200，响应体逐字节相等，`X-File-Sha256` 与落库一致 |
| 越权下载 | 他人申请 → **404**；匿名 → **401** |

### 2.2 MinIO 模式（STORAGE_BACKEND=s3，端点 `http://<minio-ip>:9000`，桶 `airshow-media`）

- 上传 201、SHA256 一致；对象落地 `attachments/2026/11/s3.txt`，**本地 `backend/media/` 命中数 = 0**（文件只在桶）。
- 接入凭据为一次性测试值，仅进程环境变量；验证后已停止 MinIO 容器、清理测试申请与账号，记录中无真实 Key 字面值。

### 2.3 跨实例 SHA256 一致性（任务书准出项）

以 s3 模式上传的附件 id=2（申请 id=96）为对象：

| 步骤 | 实测 |
|---|---|
| 上传后 SHA256 | `a22da6e661ebb9cd05d8e01a6c5a976835e1497fb53de8cd2b394fdaf36ef1e6` |
| 本地 media 是否命中 | 否（`local_matches=0`），只在 MinIO 桶 |
| `--force-recreate` 重建 backend 容器后按同 id 下载 | 200，长度 248B |
| 重建后响应体 SHA256 | `...a22da6e...36ef1e6`，与落库 `Attachment.sha256`、上传时三者一致 |

结论：**换实例后仍可下载、SHA256 一致**，material 与 attachment 同口径。

## 3. 单测

`AttachmentDownloadTests` 6 条（上传出参无直链、下载字节与 SHA256 头、匿名 401、他人申请 404、跨申请附件 404、审核员可下载）。
`manage.py test compliance applications`：**93/93**（基线 87 → +6，满足「> 87」），既有断言未删改。

## 4. 14 条回归（按任务书固定顺序实测）

| # | 命令 | 结果 |
|---|---|---|
| B1 | `manage.py test compliance applications` | **93/93 OK** |
| B2 | `manage.py verify_demo` | 14/14 |
| B3 | `manage.py verify_api` | 20/20 |
| B4 | `manage.py verify_reference` | 43/43 |
| F1 | `npm test` | 51/51 |
| F3 | `npm run verify:closure` | 32/32 |
| F4 | `npm run verify:ui` | 18/18 |
| F5 | `npm run verify:flow` | 20/20 |
| F6 | `npm run verify:boot` | 8/8（复跑，首次偶发退出码 1） |
| F8 | `npm run verify:portals` | 10/10 |
| F9 | `npm run verify:approval` | 6/6（测试申请 #106） |
| F7 | `npm run verify:console` | 18/18（F9 后执行） |
| F10 | `npm run verify:live-check` | 6/6（先起 Vite 5173） |
| F2 | `npm run build` | 成功（2.67s） |

合计后端 **170/170**、前端 **169/169**，全项目 **339/339**（基线 333 + 新增 6）。
`manage.py check` 无 issue；`makemigrations --check --dry-run` 无变更；F9 残留申请已清理。

## 5. 红线自查

- 未新增第二套合规判定入口；未改 `compliance/rules.py`。
- 未改任何状态迁移（新增字段与下载 action 与状态机无关）。
- 无真实 Key / 证书入库；`.env.example` 仅占位；MinIO 测试凭据已清理。
- 契约主表 16 条注册端点未变，仅映射表加 E31；接口集合可导入、无真实令牌。

## 6. 交接

- 交 A 复核后合入 main；契约 E31 与接口集合 E31 请 A 对照 `urls.py` 注册数复核。
- 下载 action 的 url_name 为 `application-download-attachment`，实际路径
  `/api/applications/{id}/attachments/{attachmentId}/download/`。
- 既有前端不依赖 attachment 的 `file` 直链（仅上传时用），出参改 write_only 不影响现有页面。

## 7. A 复核（代 QA 门禁）

- 复核结论：已核对迁移 `0005_attachment_sha256`、6 条下载用例、契约 E31 与接口集合；本轮实测 `test 93/93`、14 条合计 339/339 全绿，已整支合入 `main @ 02bb740`。
- A 复核（代 QA 门禁）：A 队长（待签署）　日期：2026-11-29
