# D 分支返工说明 · DAS-REM-D-001

- 编制：A 队长（集成门禁）　日期：2026-11-29
- 收件人：D（前端全端）
- 依据：用户对两条 D 分支的处置决策——**先摘取有效改动合并，再打回说明必须重做的地方**
- 性质：返工指引，不是代做；D 的签署栏仍由 D 本人完成

## 1 现状盘点

| 分支 | 提交 | 与 main 的 merge-base | 整支合并的后果 |
|---|---|---|---|
| `feature/d-l04-sign` | `cfed593` | `14b0e55`（旧执行文档提交） | 相对 main 出现 59 文件 / -5016 行，会删掉 C 四块记录、剩余任务书、交付脚本等 |
| `feature/d-amap-key-verify` | `8b82a05` | `7ceaa50`（旧画板提交） | 相对 main 出现 97 文件 / -11103 行，会删掉 `output/四人开发/` 几乎全部文档 |

结论：两条分支**都从旧基线切出**，不能整支合并；按验收口径以 `origin/main` 为唯一基线重做。

## 2 A 已摘取并合入的内容（D 不必重做）

| 项 | 来源 | 合入位置 | 说明 |
|---|---|---|---|
| L-04 S1 会签 | `feature/d-l04-sign` 的本人签字行 | `output/四人开发/00_阶段计划与红线.md` §0 | 已改为「D 已确认（2026-11-29）」，与 C 的本人会签并列保留 |
| 高德双模式验证记录 | `feature/d-amap-key-verify` 的 `03_D_高德Key双模式验证.md` | `output/四人开发/地图选区改造/` | 原样归档并加 A 复核批注；有 Key / 无 Key 结论为 D 自报，未独立复跑 |

**未摘取**：`frontend/scripts/verify-live-check.mjs` 与 `package.json` 脚本注册。原因见 R3。

## 3 必须重做的地方

### R1 从最新 main 重切分支，禁止从旧分支继续提交
```bash
git fetch origin
git checkout -b feature/<新短名> origin/main
git status --short          # 起点必须是最新 main，工作区干净
git diff --stat origin/main # 结束时应只有本任务应改的文件
```
不要把 `feature/d-l04-sign` / `feature/d-amap-key-verify` 直接 merge 或 rebase 到 main；旧基线中的删除会被带进新分支。

### R2 会签行不要重复改、也不要回退
`00_阶段计划与红线.md` §0 现为 `A 已确认 … B 已确认 C 已确认（2026-11-29） D 已确认（2026-11-29）`。新分支必须保留这一行；若从旧快照恢复文件导致 D 变回 `____`，视为回归缺陷。

### R3 `verify:live-check` 不得覆盖主线脚本
- `main` 上已有 `frontend/scripts/verify-live-check.mjs`，验证的是 FR-026 申请者选区**实时冲突提示**（合法 / 越界 / 禁飞区三态、CMP 规则编号、红黄绿展示），实测 6/6，并注册为 F10。
- D 旧分支的同名脚本验证的是**高德 Key 双模式**，与主线脚本同名但断言完全不同；整支合并会把 FR-026 的 6 项断言删掉。
- 要保留双模式自动化，请在新分支上**另起脚本名**（例如 `verify:amap-modes`，新增 `npm run verify:amap-modes`），复用现有 CDP 框架但不改动、不替换 `verify-live-check.mjs`；脚本名与 F10/F11 编号先报 A 确认后写入任务书附录。

### R4 重写 `03_D_高德Key双模式验证.md` 的口径
1. 删除「仓库所有分支原先均无该脚本」这一不实表述；改为说明主线已有 F10 实时提示脚本，本任务新增的是双模式验证。
2. 删除或标注 37/37、35/35 的分支局部数字；统一基线以最新 `origin/main` 合并后实测为准（B-R01 已使后端 test 从 87 增至 93）。
3. 保留 Key 不外泄的声明；只写 `.env.local` 存在与 `git check-ignore` 结果，不写 Key / jscode 字面值。
4. 文末 A 复核栏留空，由 A 签；不得代签。

### R5 回归与交接
- 按任务书附录 A 的固定顺序跑 14 条：B1~B4 → F1 / F3~F6 / F8 → F9 approval（留演示申请）→ F7 console → F10 live-check（需先起 Vite 5173）→ F2 build。
- F9 产生的申请须按日期隔离或事后清理并复测 B2/B3；提交前 `git status --short` 不得出现 `.env.local`、zip、node_modules。
- 完成后推分支并通知 A 复核；只交「新分支链接 + 改动清单 + 14 条实测摘要」，不要把旧分支再次推送给 A。

## 4 A 门禁判据

- [ ] 新分支基于最新 `origin/main`，`git diff --stat origin/main` 仅含本任务文件。
- [ ] `00_阶段计划与红线.md` §0 四人会签行完整，D 为已确认状态。
- [ ] `verify-live-check.mjs` 与 F10 注册未被改动或覆盖。
- [ ] D-R02 文档口径已纠正，A 复核栏留空。
- [ ] 14 条回归全绿，无敏感信息、无库残留。

## 5 签署

- D 本人：____________　日期：____________
- A 复核（代 QA 门禁）：A 队长（待签署）　日期：2026-11-29
