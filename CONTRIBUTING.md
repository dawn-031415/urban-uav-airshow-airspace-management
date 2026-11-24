# 协作指南：clone 本仓库并参与修改

本仓库是 **GitHub 私有仓库（Private）**：

```
https://github.com/dawn-031415/urban-uav-airshow-airspace-management
```

私有仓库**只有被邀请为协作者的人才能 clone 和 push**。下面第 1 节是仓库所有者要做的操作，
第 2 节起是协作者要做的操作。只想快速跑起来看系统，先看 [README.md](README.md) 的「快速开始」。

---

## 1. 所有者：邀请协作者（只需做一次）

> **当前状态（2026-11-24）**：仓库为 Private，`cfr11223`、`haitianyimeng`、`MyAan10`
> 三位协作者均已接受邀请并拥有 **Write** 权限，可以直接 clone / push，无需重复邀请。
> 以下流程仅在新增成员时使用。

1. 打开 <https://github.com/dawn-031415/urban-uav-airshow-airspace-management/settings/access>。
2. **Collaborators → Add people**，输入对方的 GitHub 用户名或邮箱，发送邀请。
3. 权限选 **Write**（能 clone、建分支、push、提 PR；**不要给 Admin**）。对方在邮箱或
   GitHub 通知里点 **Accept invitation** 后生效。可在同一页面移除协作者。
4. 可选但推荐：**Settings → Branches → Add branch ruleset**，对 `main` 勾选
   *Require a pull request before merging*，避免有人直接把未评审的代码推到主分支。
5. 若对方用 HTTPS 推送，让他用**自己**的 GitHub 账号在 Git Credential Manager 弹窗里登录；
   不要共用你的账号或密码。

> 仓库保持私有即可，无需改成 Public。若以后要接收外部贡献，再让对方 Fork → 提 PR，
> 流程与下面第 4 节相同，只是对方的 `origin` 指向自己的 Fork，另加一个 `upstream` 指向本仓库。

---

## 2. 协作者：clone 并配置身份

```bash
# HTTPS（推荐，Windows / macOS 用 Git Credential Manager 浏览器登录）
git clone https://github.com/dawn-031415/urban-uav-airshow-airspace-management.git
cd urban-uav-airshow-airspace-management

# 或 SSH（需先把本机 ~/.ssh/id_ed25519.pub 加到 GitHub → Settings → SSH and GPG keys）
# git clone git@github.com:dawn-031415/urban-uav-airshow-airspace-management.git

# 首次提交前配置身份，邮箱建议与 GitHub 账号绑定邮箱一致
git config user.name  "你的名字"
git config user.email "你的GitHub绑定邮箱"
```

检查是否成功：`git remote -v` 应指向上面的地址，`git log --oneline -3` 能看到提交历史。

---

## 3. 本地跑起来（改代码前先验证基线）

前置：Docker Desktop 已启动、Node.js **>= 20.19**（Vite 7 要求，见 `frontend/package.json` 的 `engines`）、npm。

```bash
docker compose up -d                                      # PostGIS + Django 后端
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py seed_demo
docker compose exec backend python manage.py seed_reference
cd frontend && npm install && npm run dev                 # http://127.0.0.1:5173/
```

- 两个入口：`index.html` 是内部工作台（`reviewer01 / rev123456`、`admin01 / adm123456` 可写），
  `applicant.html` 是申请者服务门户（`applicant01 / app123456`）。登录后的角色路由会自动把用户
  送到对应门户；完整账号表见 README。
- 地图 Key **不是必需的**：复制 `frontend/.env.example` 为 `frontend/.env.local` 后保持占位符，
  系统会自动降级为无底图坐标画板，绘制 → 提交 → 回读闭环照常可用。要用高德底图，请自行
  申请 Web 端 JS API Key 与安全密钥并填入 `.env.local`。
- **`.env.local` 已被 .gitignore 排除，任何有效 Key 都不要提交。**
- 不要双击 `frontend/index.html`，必须走 Vite；`start-frontend.bat` 保持纯 ASCII + CRLF。
- Windows 本机缺 GDAL/GEOS/PROJ，后端命令一律在容器内执行。

改动后按 README「验收命令」跑一遍：后端 `test compliance applications` / `verify_demo` /
`verify_api` / `verify_reference`，前端 `npm test` / `npm run verify:flow` / `npm run verify:portals` /
`npm run verify:approval` / `npm run build`。其中 `verify:portals` 校验双门户结构与角色路由。

---

## 4. 推荐流程：分支 + Pull Request

```bash
# 每次动手前先同步主干
git switch main
git pull --rebase origin main

# 从 main 开一条自己的分支（不要直接在 main 上改）
git switch -c feature/你的名字-简述        # 例：feature/lisi-precheck-report

# 修改、自测
git status
git add -A
git commit -m "feat: 预审报告增加导出按钮"   # 用 feat / fix / docs / test / refactor / chore

# 推自己的分支（首次用 -u 建立跟踪）
git push -u origin feature/你的名字-简述
```

然后在仓库网页打开提示的 **Compare & pull request** → 填改动说明与验收结果 → 创建 PR。
所有者在网页上 Review / 讨论 / **Squash and merge** 合入 `main`，合并后可删掉该分支。

主干更新后清理本地：

```bash
git switch main && git pull --rebase origin main
git branch -d feature/你的名字-简述
git fetch --prune origin
```

### 小团队直推（不设分支保护时可用）

```bash
git switch main
git pull --rebase origin main     # 必须先拉，避免 non-fast-forward 被拒
git add -A && git commit -m "fix: ..."
git push origin main
```

### 遇到冲突 / 推送被拒

```bash
git fetch origin
git rebase origin/main            # 在自己的分支上把改动重放到最新 main 之上
# 按提示解决冲突 → git add <文件> → git rebase --continue
git push --force-with-lease origin feature/你的名字-简述   # 仅限自己未合并的分支
```

`--force-with-lease` 比 `--force` 安全；**绝不要对 main 使用强制推送**。

---

## 5. 提交规范与红线

**不要提交**（已在 `.gitignore` 中）：`node_modules/`、`dist/`、`.venv/`、`__pycache__/`、
`db.sqlite3`、`backend/media/`、`output/`、`.workbuddy/`、任何 `.env.local` 或有效密钥。
其中 `output/` 是本地生成物（界面预览截图、软件工程 docx、团队交付压缩包、参考 PDF 等），
**不在仓库内**；需要文档请向所有者单独索取交付包。

**改代码前必读** README「开发约定」：

- 全库 WGS84 / EPSG:4326，`USE_TZ=True`（UTC 存储）；
- 状态只能经 `applications.services.transition.transition()` 变更，禁止 `queryset.update(status=...)`；
- 合规判定唯一真源是 `backend/compliance/rules.py`，前端只做归一化与展示；
- 迁移文件（`*/migrations/*.py`）必须随模型改动一起提交，否则队友 migrate 后字段不一致；
- 四个视图的面板 id 由 `main.js` 的 `PANEL_IDS` 显式映射，不要改回字符串拼接；
- 角色判定统一走 `frontend/src/roles.js` 的纯函数，前端不要自行推断业务权限；
  新增入口页面必须同时更新 `vite.config.js` 的多页 `build.rollupOptions.input`。

---

## 6. 常见问题

| 现象 | 处理 |
|---|---|
| `Repository not found` / clone 403 | 未被邀请或邀请未接受；确认已登录**自己**的 GitHub 账号，让所有者重发邀请 |
| `Permission denied (publickey)` | 走 HTTPS，或把本机公钥加到 GitHub 的 SSH keys |
| `remote: Permission to ... denied` | 协作者权限是 Read；让所有者改为 Write |
| `! [rejected] (fetch first)` | 先 `git pull --rebase origin main` 再推 |
| Windows 下 `.bat` 报 `'ho' is not recognized` | 文件被转成了 LF 或非 ASCII；本仓库 `.gitattributes` 会强制 `*.bat` 用 CRLF，重新 clone 或 `git checkout -- start-*.bat` |
| 前端无样式 / 登录无响应 | 用 `file://` 打开了 `index.html`；改走 `npm run dev` |
| `manage.py` 报找不到 GDAL | 在 Windows 本机直接跑了；改用 `docker compose exec backend ...` |
