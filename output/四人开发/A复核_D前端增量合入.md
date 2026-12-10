# A 复核记录 · D 前端增量合入（DAS-CXL-004 · 2026-12-10）

- 复核人：A 组长；对象：队友 D 分支 `feature/d-cancel-reviewers`（基于 main @ 13bd74c，1 提交 / 22 文件 / +1059 -62）
- 合入方式：`git merge --no-ff`，零冲突（A 侧先合入 C 补签 2295f00，双方改动文件不重叠）
- 依据：D 任务书 §2.1/2.2/2.3/2.5/2.6/2.8/2.9、契约 V1.5、`_事实基线.md` K-01~K-30、七份 D 完成记录

## 1. 七块逐项复核

| 任务块 | D 交付 | A 复核结论 | 证据 |
|---|---|---|---|
| §2.1 取消申请（FR-028） | `cancelHard` 服务 + `canCancelHard` 动作 + 原因弹窗 | ✅ 通过 | 与 B 的 `cancel-hard` 端点对齐；WARN 不 BLOCK；`verify:console` 23/23 含取消弹窗断言 |
| §2.2 审核员管理（FR-029） | 管理员卡片，创建/停用/启用闭环 | ✅ 通过 | 仅 admin 可见，角色守卫实测（`verify:console` 申请者无法进内部工作台）；复用 B 的 reviewers 三端点 |
| §2.3 测试与截图 | F1 71/71、F7 23/23 | ✅ 通过（以 A 全量实测为准） | A 复跑 F1 71/71、F7 23/23，与 D 自测一致 |
| §2.5 多机型动态行（FR-031） | 1~10 行 + 合计一致性校验 + 详情全机型展示 | ✅ 通过 | 与 B 的 `drone_total` 校验一致；`verify:console` 含动态行断言 |
| §2.6 草稿附件（FR-032） | `pilot_license`/`uav_license` 上传区，提交后只读 | ✅ 通过 | 类别与 B 迁移 0006 对齐；附件仅留档、不映射 M 编码 |
| §2.8 申报包与自检（FR-034~036） | PDF blob 下载 + 附件目录 + 自检区 + 材料清单对照表 | ✅ 通过 | `http.js:getBlob` 正确处理二进制（不误走 JSON）；`materialChecklistHTML` 按已上传/建议补充只读展示、不显示「材料已核验」→ FR-036 核销；API 实测 `GET /export-package/` 200 + `application/pdf` |
| §2.9 证件复用与 WARN（FR-037~040） | `credentials.js` 证件回填 + 五类 hint 展示 | ✅ 通过 | `hintsHTML` 直接读 `declaration_hint`/`ground_safety_hint`/`attachment_hint`/`deadline_hint`/`jurisdiction_hint` 五个服务端字段，前端不复制文案；WARN/INFO 不产 BLOCK |

## 2. 红线复核

| 红线 | 结果 |
|---|---|
| `git diff 13bd74c..HEAD -- backend/` 与 `backend/compliance/rules.py` | **零 diff**（D 只改前端与文档） |
| 前端复制 75/55/30 / maxFormationCount=1500 阈值 | 无（grep 仅命中 `URL.revokeObjectURL` 的 1500ms 延时，非阈值） |
| WARN 判定 / BLOCK | 前端只做 `level`/`message` 归一化展示，不新增 BLOCK、不改预审结论 |
| 附件与材料清单 | 只读展示 + SHA-256 摘要，上传不参与预审、不显示「材料已核验」 |
| 角色 / 状态机 / 权限 | `verify:console` 角色守卫与 `verify:portals` 管理员权限实测通过，未绕过 |

## 3. 门禁实测（A 按固定顺序全量复跑，与 D 自测一致）

| 门禁 | 命令 | 实测 |
|---|---|---|
| B1 | `test accounts compliance applications` | 157/157 |
| B2 | `verify_demo` | 14/14 |
| B3 | `verify_api` | 20/20 |
| B4 | `verify_reference` | 43/43 |
| F1 | `npm test` | **71/71**（D 新增 7 项） |
| F3 | `verify:closure` | 32/32 |
| F4 | `verify:ui` | 18/18 |
| F5 | `verify:flow` | 20/20 |
| F6 | `verify:boot` | 8/8 |
| F7 | `verify:console`（CONSOLE_SHOTS=0） | **23/23**（20→23） |
| F8 | `verify:portals` | 10/10 |
| F9 | `verify:approval` | 6/6 |
| F10 | `verify:live-check` | 6/6 |
| F2 | `npm run build` | 成功（双入口） |

14 条合计 **428/428**（后端 234 + 前端 194）；F11 `verify:precheck-form` 8/8 为补充回归，不入门禁。
清理：F9 生成的申请 #413 已硬删除；复测 B2 14/14、B3 20/20；库内保留 4 演示账号与 #330/#331 两份历史演示申请，credentials / attachments 均为 0。

## 4. FR 核销与文档同步

- **FR-036（附件与材料清单联动）**：具备代码落点（`materialChecklistHTML` / `attachmentListHTML`）与可执行验收命令（`npm test` 71/71、`verify:console` 23/23、API 实测）→ 由「待补」转「已覆盖」。
- `fr-trace.md`：**40 条全部已覆盖 / 0 待补**（40/0），门禁口径行补齐 418→428 演进。
- `README.md`：门禁 428/428、FR 40/0；补齐命令注释 `npm test` 71、`verify:console` 23。
- `test-report-本期.md` §13.5：完整实测记录；§13.1~§13.4 历史结论保留原文。
- 四份既有 A 复核记录：当前基线口径更新至 428/428、40/0；各自时点的实测数字保留原文并加「本轮时点」注记。
- D 完成记录 §2.9 中「C 补签仍待回填」为分支基于 13bd74c 的信息滞后，A 已校正（C 实为 12-09 已补签合入）。

## 5. 状态与后续

- **40 条 FR 已全部覆盖**，14 条门禁 428/428 全绿；12-04 派工九项（P0~P2）前后端全部落地。
- 截图：D 记录列出的 22~25 / 33~35 等为 D 本地产物，按 `.gitignore` `/output/*` 规则不入库（仓库内截图数为 0，含历史截图），不影响门禁；如需归档须由 D 另行交付。
- C 补签已闭合（12-09），PDF 页脚按 C 初稿逐字执行，双门户声明采用 D 实现文案。
- 门禁基线以本次实测 428/428 为准；后续任何新增测试继续按实测重设并同步 README、手册、测试报告、覆盖矩阵与 FR 追踪。

签署：A 组长（待签署） / D（待签署）
