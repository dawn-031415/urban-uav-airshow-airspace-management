# B 侧第 2 批三分支交接说明（B → A）
> 历史记录：文中 310/310（及 333/333）为当时基线，2026-11-29 统一口径为 **339/339**（14 条命令，`main @ 02bb740`），见 `test-report-本期.md` §7 与 `未完成任务分析.md` §6.3；T-C07 已决策采纳方案 B。


- 起草人：B　起草日期：2026-11-28
- 收件人：A 队长（PR Review / G4 门禁复核 / 汇总交付）
- 依据：第 2 批任务卡 DAS-TC2-01 / 02 / 09；三份验证记录 `T-B2-01_验证记录.md`、`T-B2-02_验证记录.md`、`T-B2-09_安全验证记录.md`
- 基线：`origin/main` 97486cf（B2 三分支共同基线）；本说明基于最新 `origin/main` 14b0e55 起草（新增的地图选区改造文档明确 B 零改动，与本批无冲突）
- 用途：一次说清三条分支的提交、改动、验证、注意事项与合并顺序，供 A 复核后合入

---

## 0. 一句话结论

B 主责的第 2 批四块（B2-01 / 02 / 07 / 09）全部完成并推送，各自 13 条回归 310/310 全绿。
**本次交接的三条分支是线性叠加关系：`B2-01 → B2-02 → B2-09`**（B2-09 已包含前两块全部提交）；
B2-07 接口集合为独立分支（基于同一基线 97486cf，此前已单独推送）。

| 分支 | 提交（新→旧） | 任务 | 状态 |
|---|---|---|---|
| `feature/B2-01-prod-deploy` | `06379ee` | B2-01 生产化部署 | 待 A 复核合入 |
| `feature/B2-02-object-storage` | `f2e9a7b` `7af0489` `06379ee` | B2-02 附件对象化 | 待 A 复核合入 |
| `feature/B2-09-security` | `d1d9673` `f2e9a7b` `7af0489` `06379ee` | B2-09 安全收尾 | 待 A 复核合入 |
| `feature/B2-07-api-collection` | `7b0be07` `89adc9d` | B2-07 接口集合 + L-04 会签 | 待 A 复核合入（独立分支） |

**合并建议**：优先直接合 `feature/B2-09-security`（它已含 B2-01 + B2-02 全部代码改动与三份验证记录），
再合独立的 `feature/B2-07-api-collection`。若要逐块合并，顺序必须为 B2-01 → B2-02 → B2-09。
B2-07 与其余三条同基线、改动文件不重叠，先后合均无冲突。

---

## 1. B2-01 生产化部署（`feature/B2-01-prod-deploy` @ `06379ee`）

**交付**：gunicorn 替代 runserver + Nginx 反代/静态 + `docker-compose.prod.yml`；`DEBUG=0` 时 `ALLOWED_HOSTS` 从 `DJANGO_ALLOWED_HOSTS` 读取，不再为空。
**改动文件**（8 个）：`backend/requirements.txt`、`backend/airshow/settings.py`、`backend/.env.example`、`.gitignore`、`docker-compose.prod.yml`（新）、`nginx/default.conf.template`（新）、`nginx/certs/.gitkeep`（新）、`T-B2-01_验证记录.md`。

**关键实测**
- 镜像内 `gunicorn 23.0.0`；compose config 无 warning；backend 仅 `expose 8000`、无对外 ports 映射。
- `DEBUG=0` 注入主机后 `ALLOWED_HOSTS=['airshow.example.com','127.0.0.1']`；占位密钥 `REPLACE_WITH_...` 按预期抛 `RuntimeError`；生产分支无 `*` 通配符。
- 临时自签证书（仅语法校验、验证后删除）跑 `nginx -t` 通过；`git check-ignore` 命中 `.gitignore:27`，仓库无证书/私钥内容。
- 13 条回归在 `DEBUG=0` + 强随机 SECRET_KEY + 主机注入下重跑 **310/310**（详见 `T-B2-01_验证记录.md` §3）。

**注意事项 / 口径**
- 按用户决策「**只写配置不验握手**」：未启动完整生产栈、未做 `curl -I https`；待运维提供证书后由 `docker compose -f docker-compose.prod.yml up -d` + `curl -I https://` 验证。
- gunicorn `worker=2 / timeout=60 / graceful-timeout=30`，与 `生产化提案.md` §2 一致；调 worker 数先同步 C 再改 compose。
- HSTS 与生产 CORS/CSRF 本卡未做，顺延 B2-09（已落实）。

---

## 2. B2-02 附件存储对象化（`feature/B2-02-object-storage` @ `7af0489` + `f2e9a7b`）

**交付**：可切换 `STORAGES`（`local` 默认 / `s3` 走 MinIO，凭据全走环境变量）；material 下载改 API 流式返回，杜绝存储直链。
**改动文件**（11 个）：在 B2-01 基础上新增/改 `backend/compliance/models.py`、`backend/compliance/views.py`、`backend/requirements.txt`（`django-storages[s3]>=1.14`，实测 storages 1.14.6 / boto3 1.44.13）、`backend/.env.example`、`docker-compose.prod.yml`（minio 服务 + `minio_data` 卷）、`T-B2-02_验证记录.md`。

**关键实测**
- 本地模式：上传 201、SHA256 一致、`url=/api/materials/{id}/download/`；越权下载 404、匿名 401。
- MinIO 模式：上传 201、文件只在桶里（本地 `backend/media/` 命中数 = 0）。
- **跨实例一致性（准出项）**：以 id=13 为对象，`--force-recreate` 重建 backend 容器后按同 id 下载 200、响应体 SHA256 与落库、上传时三者完全一致。
- 交付源码包 177 条目：`media/` / `*.pem` / 真实 `.env` 命中 **NONE**。
- 13 条回归 **310/310**；`manage.py check` 无 issue、`makemigrations` 无变更（详见 `T-B2-02_验证记录.md`）。

**注意事项 / 需 A 定夺**
- 本卡按任务卡改造的是 **material** 下载路径；`applications` 附件 `file` 字段在 s3 模式下由 django-storages 生成对象 URL，未做 API 流式包装。若 A 要求附件也走流式下载，可追加一个 `download` action（低风险，约 10 行）。
- MinIO 服务在 compose 里用 profile `minio`（默认不启动）；网络别名 `minio`——**botocore 不接受带下划线的主机名**，不能用容器名 `drone_minio_prod`。
- 切生产 S3/COS 时只改 `S3_*` 环境变量，代码无需改动；密钥验证用测试值只存在于进程环境变量，已停止容器、清理测试材料与账号，验证记录已脱敏（无 Key 字面值）。

---

## 3. B2-09 安全收尾（`feature/B2-09-security` @ `d1d9673`）

**交付**：TLS/HSTS（环境变量占位、默认关）、生产 CORS/CSRF 白名单收紧（禁 `*`）、上传 MIME + 扩展名双白名单。
**改动文件**（15 个）：含 B2-01/B2-02 全部改动，另加 `backend/airshow/settings.py`、`backend/compliance/services.py`（`validate_upload` 共享校验）、`backend/compliance/views.py`、`backend/applications/views.py`、`backend/applications/tests.py`、`nginx/default.conf.template`（`${TLS_HSTS_HEADER}`）、`docker-compose.prod.yml`、`backend/.env.example`、`T-B2-09_安全验证记录.md`。

**关键实测**（逐条配置位置 + 命令 + 结果见 `T-B2-09_安全验证记录.md` §1）
- 生产 CORS 填 `*` → 按预期 `RuntimeError: 生产环境 CORS_ALLOWED_ORIGINS 禁止使用通配符 *`。
- HSTS 开/关两种渲染 `nginx -t` 均通过；TLSv1.2/1.3、80→443 跳转、证书路径走环境变量。
- 非法 `evil.exe` + `application/x-msdownload` 上传 → 400；合法 `.txt` → 201；白名单断言并入 `test_attachment_upload_validation` 回归用例。
- 上传上限两处对齐：settings `FILE_UPLOAD_MAX_MEMORY_SIZE=10MB` 与 Nginx `client_max_body_size 10m`（material 规则侧 `materialLimitMb=20` 是独立上限，Nginx 10m 先生效）。
- 13 条回归 **310/310**；`manage.py check` 无 issue。

**注意事项 / 需 A 定夺**
- HSTS 是否启用、真实证书注入由运维/用户决定；仓库只放占位，无证书/私钥/密钥。B 代 QA 复核栏待 A 签字。
- `DEBUG=1` 保持 localhost 白名单与内置默认密钥，`DEBUG=0` 全部收紧。
- 排错记录：settings 中 `(os.environ.get(X) or "字面量",)` 尾逗号会把默认值变成 tuple、导致容器启动崩溃，已把默认值提为常量修复（若日后扩充白名单勿踩）。

---

## 4. 汇总验证（四分支各自独立实测，均全绿）

| 分支 | 后端 | 前端 | 合计 |
|---|---|---|---|
| B2-01（DEBUG=0 生产配置下） | 147/147（77+14+20+36） | 163/163 | **310/310** |
| B2-02（本地默认模式） | 147/147 | 163/163 | **310/310** |
| B2-09（安全改动后） | 147/147 | 163/163 | **310/310** |
| B2-07（接口集合 + L-04，见其验证记录） | — | — | **310/310** |

**已知数据前置条件（非缺陷，A 复核时注意）**
- 空库时 `verify:console` 的 KPI 断言「申请总量 > 0」会 16/18；先跑 F9（`verify:approval`）产生申请后复跑即 18/18。G5 全量回归把 F9 排最后，跑完清理残留申请。
- 清理种子材料会让 `verify_reference` 掉到 34/36；`seed_reference` + `seed_demo` 恢复后 36/36。
- 连续同空域同时间建单触发 C-01/C-02 的 409 是规则正确行为；测试数据按日期错开即可。

---

## 4.1 合并后实测（B 预检，供 A 合入参考）

B 已在本地用 `feature/B2-integration-check`（基于最新 `origin/main` 14b0e55，依次无冲突合并 B2-09 + B2-07 + 本说明分支）做过预检：

- **合并预检**：`git merge-tree` 对 main 逐一检查 4 条分支，冲突标记均为 0；三个 merge commit 用 `ort` 策略全部自动合并成功、无手工解冲突。
- **合并后 13 条回归全绿**：后端 77/77 + 14/14 + 20/20 + 36/36 = **147/147**；前端 51/51 + build + 32 + 18 + 20 + 8 + 18 + 10 + 6 = **163/163**；合计 **310/310**。
- `manage.py check` 无 issue、`makemigrations --check --dry-run` 无变更；F9 残留申请已清理，库回干净基线。
- 说明：该集成分支仅用于 B 自查，**未推送**；A 复核后按 §0 的建议顺序合入即可。

---

## 5. 敏感信息与红线自查（供 A 的 G4 六项检查对照）

- 无 `.env.local` / 真实 Key / 私钥 / 证书入库；`.env.example` 仅占位；`nginx/certs/` 被 `.gitignore` 排除。
- 未绕过 `transition()` 直改状态；未改 `models.py` 的迁移（B2-02 仅改 `MaterialFile.url` property，无字段变更，`makemigrations` 无变更）。
- 未碰 C 独占文件（`conflict.py` / `compliance/rules.py`）——B2-09 只在 `services.py` 加 `validate_upload`、在 `views.py` 调用，未改规则判定。
- 未引入 Vue / Element Plus / Pinia；未写 mock 接口或假 token 进产品代码。
- 未改 11 份冻结交付文档与契约 V1.0 主表；L-04 仅补 `00_阶段计划与红线.md` 会签栏的 B 本人确认。

---

## 6. 请 A 确认 / 决策

1. **附件下载是否也要 API 流式**（B2-02 §2 说明）：当前 material 已流式、attachment 由 django-storages 生成对象 URL。若要统一，B 可补 `download` action。
2. **HSTS 启用与证书注入**：B 只给占位，生产开/关由运维定；`T-B2-09_安全验证记录.md` 的「A 代 QA 复核」栏待签。
3. **合并顺序**：建议先合 `B2-09`（含 01+02 全部）再合 `B2-07`；如需逐块复核则按 01→02→09。
4. **生产环境变量清单**：`DJANGO_ALLOWED_HOSTS` / `DJANGO_SECRET_KEY` / `TLS_*` / `CORS_ALLOWED_ORIGINS` / `CSRF_TRUSTED_ORIGINS` / `STORAGE_BACKEND` / `S3_*` / `UPLOAD_ALLOWED_*`，均已写入 `.env.example` 占位，请 A 汇总进部署说明。

---

## 7. 实际完成日期

2026-11-28