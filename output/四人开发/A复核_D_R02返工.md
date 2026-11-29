# A 复核 · D-R02 高德 Key 双模式返工分支

文档编号：DAS-REM-D-001 / A 复核记录　｜　基线：`main @ 8e1b7d9` + `feature/d-amap-modes-rework @ 7110e9b`　｜　日期：2026-11-29

## 1. 复核对象与范围

| 项 | 内容 |
|---|---|
| 分支 | `feature/d-amap-modes-rework`（唯一提交 `7110e9b`） |
| 基线 | `git merge-base main origin/feature/d-amap-modes-rework` = `8e1b7d9`，即最新 main，无旧基线删除风险 |
| 改动 | 3 文件：新增 `frontend/scripts/verify-amap-modes.mjs`（298 行）、`frontend/package.json` +1 行注册、`03_D_高德Key双模式验证.md` 重写口径（+51/-21） |
| 未改动 | `frontend/scripts/verify-live-check.mjs`（F10）、`00_阶段计划与红线.md` §0 四人会签行、判定真源 `backend/compliance/rules.py`、状态机 |

## 2. 逐行复核结论

1. **脚本命名与注册**：新增 `verify:amap-modes`，未覆盖主线 `verify:live-check`；`git diff main..HEAD -- scripts/verify-live-check.mjs` 为空，F10 注册仍在。符合返工说明 R3。
2. **环境隔离**：自起临时 Vite 5197（继承 `.env.local` 有 Key）/ 5198（空 Key 强制降级），Edge CDP 9351；与 F10 的 Vite 5173 / CDP 9341 隔离，可并行。退出时关闭 WS、Edge 与子进程并清理临时 profile。
3. **不写库**：CDP `Fetch.enable` 拦截 `POST /api/applications/*` 后 `Fetch.failRequest`，提交仅抓载荷不落库；复核前后 `FlightApplication.objects.count()` 均为 0。
4. **Key 口径**：脚本仅读 `.env.local` 的 `VITE_AMAP_KEY` 做源码字面值检查，不打印、不落盘；`git status --short` 不含 `.env.local`。
5. **断言覆盖**：6 项断言为有 Key 底图挂载、坐标转换、单次 POST、闭合 MultiPolygon 载荷、无 Key grid 降级、无 JS 异常；纯函数 `gcj02ToWgs84()` 与源码字面值检查为前置，不计入 6 项。
6. **文档口径**：旧分支的 37/37、35/35 已作废，统一为 93/93、43/43、339/339；"仓库原先无 live-check 脚本"的不实表述已纠正；补录 B-R01 迁移 0005 未跑导致 B3/B4 首轮报错的环境处置；脚本 F 编号留待 A 确认，未擅自编号。

## 3. A 侧实跑结果（2026-11-29）

| 项 | 命令 | 结果 |
|---|---|---|
| D-R02 双模式 | `npm run verify:amap-modes` | **6/6 全绿**，正常退出；场景 A `高德地图 JS API 2.0已就绪`、2 个高德脚本、6 按钮、6 参考层；场景 B 降级状态条 + grid 画板 + 0 高德脚本 |
| F10 实时提示 | `npm run verify:live-check`（先起 Vite 5173） | 6/6，未受新脚本影响 |
| 前端单测 | `npm test` | 51/51 |
| 生产构建 | `npm run build` | 双入口成功 |
| 库残留 | 后端 shell 计数 | 0 条，脚本未写库 |

> D 自报 6/6 已由 A 独立复跑确认，非仅采信自报。

## 4. 观察项（不阻塞合入，留档给 D 后续优化）

1. `jsErrors` 在进入场景 B 前被清空，最后一项「两模式全程无未捕获 JS 异常」实际只断言场景 B；场景 A 的 console error 只被收集未断言。建议 D 后续在场景 A 结束时单独断言或不清空。
2. 「源码与运行期不出现 Key 字面值」的运行期部分未直接断言 DOM/网络中的 Key 值，实际只做源码层面检查；不影响合入，但文案宜改为「源码层无 Key 字面值」。
3. 脚本未做无 Key 环境自动跳过：在无本地 `.env.local` 的机器上场景 A 必失败。据此 A 决策将其定位为**条件验证脚本**，不纳入全员统一门禁。

## 5. A 决策

- `verify:amap-modes` 定位为 **D-R02 条件验证脚本**（依赖 D 本地 Web 端 Key + jscode），在任务书和测试报告中标注环境前提；**不纳入 14 条统一回归**，全项目基线仍为 **14 条 339/339**（后端 170、前端 169）。
- D 返工分支通过复核，允许整支合入 `main`；D 原 `feature/d-amap-key-verify` / `feature/d-l04-sign` 两条旧基线分支不再使用。
- D 本人签名（文档 §8）为 D 自行填写，A 未代签；A 仅签本人复核栏。

## 6. 签署

- 执行人（A 本人）：A 队长（待签署）　日期：2026-11-29
- A 复核（代 QA 门禁）：A 队长（待签署）　日期：2026-11-29
