# B / D 队员催办与交接说明

- 起草人：A 队长
- 起草日期：2026-11-28
- 依据：B / D 任务卡原文（`output/四人任务卡/B_后端接口_任务卡.docx`、`D_前端全端_任务卡.docx`）、
  索引看板、`01_队员Clone与开工指引.docx`、CONTRIBUTING.md 第 4/5 节
- 用途：明确 B / D 各自要交什么、交给谁、准出判据，解锁 A 的后续块（T-A05/A07/A08/A09/A10）

---

## 0. 当前全局状态（为什么现在催）

| 成员 | 可见产出 | 分支 |
|---|---|---|
| A 队长 | T-A01/A02/A03/A06 + T-A04（部分评审 V0.9） | `feature/A-T-A01` |
| C 后端规则 | T-C01 算法基线、T-C02 真源对照表、22 条单测（已验证 59 项全绿） | `feature/C-setup` |
| **B 后端接口** | **无** | **无分支** |
| **D 前端全端** | **无** | **无分支** |

**G2 准出目前只差 B、D**：后端单测 59 项已达标（≥40），契约 C 侧已并入 V0.9。
B、D 的 S1/S2 块一交，A 就能走 T-A05 全链路联调 → G3。

> 团队基线口径提醒：任务卡里的验收数字（如 npm test 33、verify:console 12、单测 35→40、
> 状态迁移 10 条）是旧基线。
> **以代码实测为准**：当前 `npm test` 37、`verify:console` 18，后端单测 59（C 补测后），
> 状态机为 7 个状态 / 9 条 `ALLOWED` 迁移（任务卡与旧催办中的 10 条已更正为 9 条）。
> 各块的 DoD 判据不变，只是项数按实测填，不要照抄旧数字。

---

## 第一部分：B 后端接口

### B 当前要做：S1 + S2 四块（G1 / G2）

#### T-B01｜S1｜环境与模型核对（无依赖，最先做）
- 输入：已 clone 的仓库；5 个业务 app 的 `models.py`
- 步骤：
  1. `docker compose exec -T backend python manage.py makemigrations --check --dry-run` → 输出 `No changes detected`
  2. 逐个读 `backend/{accounts,airspace,applications,compliance,...}` 的 `models.py`（注意：**没有第 6 个**，airshow 只放 settings/urls/fields/permissions）
  3. 对照 `content/02_软件需求规格说明书.md` 核对 12 个核心实体 × 字段
- **产出**：`output/四人开发/模型字段核对表.md` → 交给 A 填 `fr-trace.md` 代码落点列
- **DoD**：12 个实体全覆盖，缺失项明确写「无」或列出待补字段
- 注意：若 `makemigrations` 报变更，先 `git status` 看是否有人改了 models，别急着生成迁移

#### T-B02｜S1｜接口冒烟基线（依赖 B01）
- 步骤：
  1. `verify_demo` → 14/14；2. `verify_api` → 20/20（事务回滚，不写脏数据）
  3. `curl -X POST /api/auth/token/` → 返回含 access / refresh
  4. 带 token 请求列表 → 分页结构 `count` / `next` / `previous` / `results`
- **产出**：`output/四人开发/接口冒烟记录.md`（34 项结果 + 3 条 curl 摘要）
- **DoD**：34 项验收全绿、分页结构正确
- 注意：token 401 先确认 `seed_demo` 已跑；返回 HTML 可浏览页则补 `Accept: application/json`

#### T-B03｜S2｜R04 后台底图合规整改（依赖 B01）
- 把 `backend/airspace/admin.py` 里 GISModelAdmin 默认 `OSMWidget`（不在合规白名单）改只读或合规底图
- **产出**：`admin.py` 改动 + 截图存 `output/界面预览/`；R04 状态在 `联调问题清单.md` 更新
- **DoD**：后台不再加载 OSM 瓦片、`verify_reference` 35/35 仍全绿
- 注意：admin 字段不可编辑是预期（写入统一走前端/API），别顺手改 `models.py`

#### T-B04｜S2｜契约入出参 + 权限/状态机核对（依赖 A02、B01）——**解锁 A 的关键**
- 步骤：
  1. 填 M01/02/03/07 段落的入参、出参、错误码（覆盖 `opinion` 必填、非草稿不可改删、申请者只见本人）
  2. 读 `transition.py` 的 `ALLOWED` 与 `Status` 定义 → 确认 **7 个状态 / 9 条迁移**（以代码实测为准；任务书与旧任务卡的 10 条为旧口径，不是原表说的 21 种）
  3. `manage.py check` → 无 issue
- **产出**：M01/02/03/07 段落的入出参内容 → **交给 A 评审**
- **DoD**：四模块段落无 TODO，状态数与 `Status` 定义一致

> ⚠️ **B04 协作方式适配（重要）**：任务卡原文写"直接在 `api-contract.md` 填"，但该文件在 A 的
> `feature/A-T-A01` 分支、且已由 A 升到 V0.9；B 从 main 开分支看不到它。为不覆盖 A 的改动，
> **B 不要直接改 A 分支的契约文件**，改为二选一（你定其一即可，A 都可接受）：
> - **方式一（推荐）**：B 在 `output/四人开发/契约入出参_B.md` 独立文件中，按 `api-contract.md` 的
>   主表编号（R01~R03、R09~R12）逐条写 入参/出参/错误码 + 权限与 7 状态/9 迁移核对结论，推分支交给 A 合并；
> - **方式二**：B 在自己的 `feature/B-*` 分支上基于最新 main 新建 `api-contract.md` 副本填写，
>   PR 时 A 负责把内容并入 V0.9（可能产生冲突，需 A 协调）。
> 无论哪种，**不要改 `conflict.py` 或 `compliance/`**（那是 C 的独占文件），发现契约有 `urls.py` 不存在的端点就标出来交给 A，不要自己编字段。

### B 后续块（S3~S5，G2 后做，此处仅列依赖）
- T-B05（1d，依赖 B04+D03）：与 D 真实草稿联调，409 detail 解包；产出追加到 `接口冒烟记录.md`
- T-B06（0.5d，依赖 B05）：审核四种决定 + 留痕（FR-017 GAP-01 补测就在这里）
- T-B07（0.5d，依赖 A05）：按联调清单修 BUG + 补接口层用例（FR-018 附件上传 GAP-02 补测）
- T-B08（0.5d，依赖 B07+A08）：契约 V1.0 与生产化影响核对
- T-B09/B10（S5）：后端门禁四条命令输出 + 演示配合

---

## 第二部分：D 前端全端

### D 当前要做：S1 + S2 四块（G1 / G2）

#### T-D01｜S1｜前端基线（无依赖，最先做）
- 步骤：`npm install` → `npm test`（实测 37/37）→ `npm run build` 成功 → `npm run dev`（127.0.0.1:5173）；
  检查 `vite.config.js` 的 `/api` 代理两条规则在、`.env.local` 不入库
- **产出**：`output/四人开发/前端基线.md`（含构建体积）→ 交给 A 汇总 G1
- **DoD**：单测全绿、构建成功、四视图可切换

#### T-D02｜S1｜四视图实拍与易错点核对（依赖 D01）
- 步骤：`npm run verify:console`（实测 18/18，四视图互斥）→ `npm run verify:boot`（8/8）；
  核对 `main.js` 的 `PANEL_IDS` 显式映射（不是 `${view}Panel` 拼接）、`ui.js` 的 `toast(msg, ms)` 第二参语义、
  `start-db.bat`/`start-frontend.bat` 纯 ASCII + CRLF 无 `chcp 65001`
- **产出**：截图与易错点清单，追加到 `前端基线.md`
- **DoD**：浏览器回归全绿、四个易错点均核对

#### T-D03｜S2｜回归脚本盘点（依赖 D01）
- 步骤：跑 `npm test` / `verify:flow` / `verify:ui` / `verify:closure` 等，列出覆盖的 FR 与缺口
- **产出**：`output/四人开发/前端覆盖矩阵.md`，缺口项在 S2 对齐会交给 A 记入 `fr-trace.md`
- **DoD**：回归全绿、覆盖矩阵完整

#### T-D04｜S2｜补边界用例（依赖 D03）——**解锁 B 联调的关键**
- 做什么：在 `frontend/tests/` 新增四类用例：**401 刷新重试、409 解包、网络错误提示、四视图互斥**（各至少 1 条断言）
- 步骤：新增用例 → `npm test` 项数增加且全绿 → `verify:console` 不回归
- **产出**：测试用例改动 → 交给 A 汇总 G2；**通知 B 可进 S3 联调**
- **DoD**：新增用例全绿、verify:console 不回归
- 备注：FR-025（高德 Key 模式，GAP-04 → D）的 mock adapter 断言也在此一并补

### D 后续块（S3~S5，G2 后做，此处仅列依赖）
- T-D05（1d，依赖 D04+B04）：与 B 提交链路联调，两种地图模式各提交一次、后端收到 WGS84
- T-D06（0.5d，依赖 D05+B06）：全链路 E2E + UI 缺陷清单
- T-D07（0.5d，依赖 A05）：修 UI BUG + 四类错误提示
- T-D08（0.5d，依赖 D07）：演示脚本.md + 截图
- T-D09/D10（S5）：7 条前端命令输出 + 演示配合

---

## 3. 提交与协作口径（通用，来自 clone 指引 / CONTRIBUTING.md）

1. **分支**：`git switch main && git pull`，再 `git switch -c feature/B-简述` 或 `feature/D-简述`
   （例：`feature/B-contract-params`、`feature/D-boundary-tests`）
2. **提交**：只提交自己分支；`git push -u origin feature/<自己>-简述`
3. **PR**：网页提 PR → A 队长 Review → Squash and merge；不对 main 强推
4. **产出文件**：内部文档统一放 `output/四人开发/`（该目录已被 `.gitignore` 放行，可入库）；
   截图放 `output/界面预览/`
5. **不要碰**：C 的 `compliance/` 与 `conflict.py`；A 的 `api-contract.md` V0.9 / `fr-trace.md`；
   `output/软件工程全套文档/`（11 份正式交付文档本期零改动，别跑 cleanup.py / build_all.py）
6. **演示账号**：`applicant01/app123456`、`org01/org123456`、`reviewer01/rev123456`、`admin01/adm123456`

## 4. A 的解锁承诺

- B/D 交齐 S1/S2 且推分支 → A 立即走 T-A05 全链路联调，产出 `联调问题清单.md`
- B04 内容到位 → A 并入 `api-contract.md` 由 V0.9 升 V1.0（T-A08）
- 四条分支齐 → A 走 T-A07 PR Review 门禁（G4）
- G4 通过 → A 收齐 12 条命令跑 T-A09 全量回归（G5）→ T-A10 演示与交付

## 5. 一句话催办

> **B**：请尽快开 `feature/B-*` 推 T-B01（模型字段核对表）、T-B02（接口冒烟记录）、T-B03（admin 底图整改）、
> T-B04（契约入出参，按上面「协作方式适配」独立文件交）。交齐后通知 A。
> **D**：请尽快开 `feature/D-*` 推 T-D01（前端基线）、T-D02（四视图实拍）、T-D03（覆盖矩阵）、
> T-D04（四类边界用例，含 FR-025 mock）。交齐后通知 A 与 B 可进 S3 联调。
