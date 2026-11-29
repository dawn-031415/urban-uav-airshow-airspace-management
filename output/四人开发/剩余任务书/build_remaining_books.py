# -*- coding: utf-8 -*-
"""生成 4 份按责任划分的剩余任务书 + 1 份派工总览。

编制口径：2026-11-29 main @ 7720852 实测（333/333，历史快照）；最新口径 main @ eb8750f 实测 14 条 339/339，D-R02 的 verify:amap-modes 为条件脚本不入门禁。
用户决策：4 份独立 docx；applications 附件做 API 流式下载；HSTS 暂不启用。
版式：复用 output/四人任务卡/build_task_cards.py 的字体 / 表格 / 页眉页脚。

用法：python output/四人开发/剩余任务书/build_remaining_books.py
"""
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "四人任务卡"))
from build_task_cards import (  # noqa: E402
    HEAD_FONT, BODY_FONT, ASCII_HEAD, ACCENT, set_run_font,
    setup, header_footer, h, para, label, grid, PROJECT, UNIT,
)

VERSION = "V1.0"
DATE = "2026-11-29"
SECRET = "内部公开"
BASELINE = ("main @ eb8750f（D-R02 返工合入后统一回归 339/339 全绿）："
            "后端 test 93/93、verify_demo 14/14、verify_api 20/20、verify_reference 43/43；"
            "前端 npm test 51/51、closure 32/32、ui 18/18、flow 20/20、boot 8/8、"
            "console 18/18、portals 10/10、approval 6/6、live-check 6/6、build 成功。"
            "verify:amap-modes 为 D-R02 条件脚本（6/6，依赖本地高德 Key），不纳入 14 条门禁。")
MASTER = "output/四人开发/A复核_C四块改动.md（2026-11-29 A 复核结论与剩余项）"

REDLINES = [
    "唯一合规判定真源是 backend/compliance/rules.py，不得新增第二套判定入口；前端只做归一化与展示。",
    "状态只允许经 applications.services.transition.transition() 变更，禁止 queryset.update(status=...)。",
    "全库 WGS84 / EPSG:4326；高德取点必须经 gcj02ToWgs84() 转换后再提交；USE_TZ=True。",
    "SECRET_KEY、高德 Key、证书私钥只走环境变量 / .env.local，不入库、不进交付包。",
    "不引入 Vue / Element Plus / Pinia；不写 mock 接口与假 token 进产品代码。",
    "不重写已冻结的 11 份交付文档；不运行 cleanup.py / build_all.py；产物只写 output/四人开发/。",
    "指挥中心只自绘经纬度网格，不加底图 / 国界 / 行政区划；演示数据一律虚构坐标。",
    "队员分支先 git pull --rebase origin main，从 main 开 feature 分支，走 A 评审后合入，不对 main 强推。",
]

START_STEPS = [
    ["#", "命令 / 动作", "预期输出与判断"],
    ["1", "确认 Docker Desktop 已启动；docker compose -f docker-compose.yml ps",
     "postgis / backend 容器处于 Up（后端命令一律在容器内跑，本机直跑缺 GDAL）"],
    ["2", "git checkout main && git pull --rebase origin main",
     "本地 main 与 origin/main 一致（应为 eb8750f 或更新）"],
    ["3", "git checkout -b feature/<本块短名>", "新分支就绪、工作区干净；每块一个分支"],
    ["4", "通读本任务书红线与附录 A 14 条回归命令", "明确不可碰的文件与验收顺序"],
    ["5", "在 output/四人开发/ 下建本块完成记录文件", "产物路径与各块「产物存放」一致"],
]

REGRESSION = [
    ["#", "命令", "当前基线"],
    ["B1", "docker compose exec -T backend python manage.py test compliance applications -v 1", "93/93"],
    ["B2", "docker compose exec -T backend python manage.py verify_demo", "14/14"],
    ["B3", "docker compose exec -T backend python manage.py verify_api", "20/20"],
    ["B4", "docker compose exec -T backend python manage.py verify_reference", "43/43"],
    ["F1", "npm test（frontend/）", "51/51"],
    ["F2", "npm run build（frontend/）", "构建成功"],
    ["F3", "npm run verify:closure", "32/32"],
    ["F4", "npm run verify:ui", "18/18"],
    ["F5", "npm run verify:flow", "20/20"],
    ["F6", "npm run verify:boot", "8/8"],
    ["F7", "npm run verify:console", "18/18"],
    ["F8", "npm run verify:portals", "10/10"],
    ["F9", "npm run verify:approval", "6/6"],
    ["F10", "npm run verify:live-check（需先起 Vite 5173）", "6/6"],
]

REGRESSION_ORDER = ("固定执行顺序：后端 B1~B4（脚本会清空申请）→ 前端 F1 / F3~F6 / F8 → "
                    "F9 approval（留下演示申请）→ F7 console → F10 live-check（先起 Vite dev server）→ F2 build。"
                    "任一条失败不得提交完成记录；F9 残留申请按日期隔离或事后清理并复测 B2/B3。")

CONDITIONAL_NOTE = (
    "条件脚本（不入门禁）：npm run verify:amap-modes（D-R02 高德 Key 双模式，6/6）依赖 D 本地 "
    ".env.local 的有效 Web 端 Key + jscode，A 已于 2026-11-29 独立复跑；无 Key 环境必失败，"
    "因此不计入上述 14 条统一回归，339/339 基线不变。详见 output/四人开发/A复核_D_R02返工.md。")

FILL = {
    "A-R01 / B2-04": ("2026-11-29", "方案入库 8a2a16e；契约 §6.2.2，映射 31 行", "A 队长（待签署）"),
    "A-R02": ("2026-11-29", "20261130 新包重跑并核验，旧包保留；见交付清单", "A 队长（待签署）"),
    "A-R03": ("2026-11-29", "统一 339/339 口径，C 任务书入库，历史记录加作废提示", "A 队长（待签署）"),
    "A-R04": ("2026-11-29", "A 应签 11 处已签；B/C/D 栏未代签", "A 队长（待签署）"),
    "B-R01": ("2026-11-29", "附件 API 流式下载合入；迁移 0005、test 93/93", "A 队长（待签署）"),
    "C-R01": ("2026-11-29", "C 本人会签行已合入；本人签字栏经用户授权由 A 代签", "A 队长（待签署）"),
    "D-R01": ("2026-11-29", "D 本人会签行已摘取合入，四人会签齐", "A 队长（待签署）"),
    "D-R02": ("2026-11-29", "返工分支复核并实跑 6/6，合入 eb8750f；条件脚本不入门禁", "A 队长（待签署）"),
}

# ---------------------------------------------------------------- A 侧

A_TASKS = [
    dict(
        no="A-R01 / B2-04", name="外部对接预留方案（公安报备 / 跨区会签）",
        effort="1d", deps="无；建议在交付包重跑前完成", prio="中",
        one="输出只做预留的对接方案与字段映射表，明确「未实现真实政务对接」，不写任何落地承诺。",
        info=[
            ["任务编号", "A-R01（沿用 B2-04 / DAS-TC2-04）"],
            ["阶段 / 工作量", "P2-S1 · 1d（参考值，不排日历）"],
            ["主责人", "A（组长 · 架构 / 集成 / 文档 / 门禁）"],
            ["协作者", "B（接口字段）、C（材料与判定口径）会签"],
            ["来源 / 产物", "R03 外部对接预留；output/四人开发/B2-04_外部对接预留方案.md"],
            ["硬约束", "只做预留与字段映射，不实现真实政务对接、不新增端点、不改 rules.py"],
        ],
        inputs=[
            "output/四人开发/第2批任务卡/B2-04_A_DAS-TC2-04_任务卡.docx（原准出判据）。",
            "output/四人开发/第2批任务清单.md §2 B2-04 行与 §3 明确不做。",
            "契约 V1.0 §6.1 / §6.2：申请载荷、materials、route.countersignDepts、checklist。",
            "M09 大型群众性活动公安报备（materialLimitMb / MATERIALS 常量）。",
        ],
        align=[
            "与 B 确认接口字段扩展位如何落进现有 serializer 而不破坏兼容。",
            "与 C 确认 M09 与跨区会签是否会触碰判定真源（本块不得触碰）。",
        ],
        steps=[
            ["1", "通读 B2-04 任务卡与第2批任务清单 R03 行，列出「明确不做」边界",
             "确认只写预留方案，不写真实对接实现。"],
            ["2", "列出现有可扩展点：organizer / materials / route.countersignDepts / checklist / zone.region",
             "每项给出当前字段路径与数据类型。"],
            ["3", "写公安报备字段映射表：M09 → 报备字段（活动名称 / 时间 / 区域 / 规模 / 材料 SHA-256）",
             "至少 5 行映射，标注「预留位，未实现上报」。"],
            ["4", "写跨区会签扩展位：zone.region → 会签单位列表，说明如何平滑追加而不改判定结构",
             "给出扩展示例 JSON，不改 rules.py。"],
            ["5", "在方案 md 中写明「未实现真实政务对接，不虚假承诺」，并交 B/C 会签",
             "文档含声明、映射表、扩展示例、会签栏。"],
            ["6", "在契约 §6.2 追加预留说明（不改主表 16 条 / 映射 30 行）；跑 14 条回归",
             "契约主表结构不变；14 条全绿。"],
        ],
        dod=[
            "□ 字段映射表覆盖公安报备与跨区会签两类扩展位，逐项标注为预留。",
            "□ 文档含显著声明「未实现真实政务对接」；无落地承诺、无新增端点。",
            "□ 契约主表 16 条与映射 30 行未改；B/C 会签栏留痕。",
            "□ 附录 A 14 条回归全绿。",
        ],
        trouble=[
            "有人要求顺手实现上报：回复本块只做预留，真实对接属于明确不做。",
            "字段映射牵扯判定口径：停在映射层，找 C 确认后写边界说明，不改 rules.py。",
            "契约表格被误改：git diff 核对主表与映射行数，超限即回退。",
        ],
        handoff="产出 B2-04_外部对接预留方案.md；B/C 会签后由 A 归档，作为后续真实对接的技术预留基线。",
        artifact="output/四人开发/B2-04_外部对接预留方案.md",
    ),
    dict(
        no="A-R02", name="交付包重跑（含全部第2批与地图选区成果）",
        effort="0.5d", deps="A-R01 / A-R03 完成后执行", prio="高",
        one="用仓库内脚本重生成源码包与文档包，确保队员拿到的包含本轮全部最新代码与文档。",
        info=[
            ["任务编号", "A-R02（交付收尾，无原任务卡编号）"],
            ["阶段 / 工作量", "P2-S3 · 0.5d"],
            ["主责人", "A（组长 · 交付包）"],
            ["协作者", "B（运维视角抽检）、D（前端包抽检）"],
            ["产物", "output/团队交付/ 下源码 zip + 文档 zip + 带 SHA256 的交付清单"],
            ["硬约束", "必须保留全部 migrations 与未提交的最新代码；排除 .env.local / node_modules / .git"],
        ],
        inputs=[
            "output/团队交付/_build_delivery.py（已入库、相对 Path(__file__) 定位）。",
            "现有 20261117 交付包与其清单，用于对照差异。",
            "本轮成果：实时提示、第2批任务卡、C 四块记录、A 复核文档、剩余任务书。",
        ],
        align=[
            "与 B/D 对齐抽检项：migrations 完整、start-*.bat 可用、前端 dist 不需要入库。",
            "与用户确认交付包覆盖日期与命名（沿用 YYYYMMDD 规则）。",
        ],
        steps=[
            ["1", "git status 确认工作区干净；确认 _build_delivery.py 的 .gitignore 白名单仍放行 output/四人开发/",
             "四人开发目录与 _build_delivery.py 均可入库。"],
            ["2", "python output/团队交付/_build_delivery.py", "两包与清单生成，退出码 0。"],
            ["3", "unzip -l 源码包 | grep -E 'migrations|verify-live-check|A复核|C任务书|剩余任务书'",
             "关键成果全部在包内；migrations 无缺失。"],
            ["4", "unzip -l 源码包 | grep -E '.env.local|node_modules|.git/|*.zip'.env.local",
             "命中 NONE（无敏感信息、无冗余目录）。"],
            ["5", "解压到临时目录，检查 start-db.bat / start-frontend.bat 为纯 ASCII + CRLF + %~dp0 相对路径",
             "无 chcp 65001、无硬编码本机路径。"],
            ["6", "按清单逐项计算 SHA256 并核对；写交付清单",
             "哈希一致；清单记录包名、大小、SHA256、生成时间。"],
        ],
        dod=[
            "□ 源码包 / 文档包 / 带 SHA256 清单三件齐全，哈希核对一致。",
            "□ 关键成果（实时提示、第2批卡、C 四块、A 复核、剩余任务书）全部在包内。",
            "□ .env.local / node_modules / .git / zip 命中 NONE；migrations 全部保留。",
            "□ 启动脚本纯 ASCII + CRLF；包解压到任意目录可启动。",
        ],
        trouble=[
            "包内没有 output/四人开发/：检查 .gitignore 白名单三行规则是否被改动。",
            "路径报错：确认脚本用 Path(__file__) 相对定位，不要硬编码 D:/ 或 C:/。",
            "包过大：检查是否误纳入 frontend/dist、node_modules 或旧 zip。",
        ],
        handoff="产出新交付包与 SHA256 清单，交用户确认后替换旧包；旧包仅在用户确认后归档，不擅自删除。",
        artifact="output/团队交付/（源码 zip + 文档 zip + 交付清单）",
    ),
    dict(
        no="A-R03", name="文档库同步与过期口径纠正",
        effort="0.5d", deps="无；建议先于 A-R02 / A-R04", prio="高",
        one="把库内仍写「C 未完成 / T-C07 待决策 / 310 基线」的过期段落改成 11-29 实测口径。",
        info=[
            ["任务编号", "A-R03（文档收尾）"],
            ["阶段 / 工作量", "P2-S3 · 0.5d"],
            ["主责人", "A（组长 · 文档 / 门禁）"],
            ["产物", "未完成任务分析.md、test-report-本期.md、C任务书目录入库提交"],
            ["硬约束", "不改 11 份冻结文档；不改业务代码；只按实测回填"],
        ],
        inputs=[
            "output/四人开发/未完成任务分析.md §6.2（仍写 C 1/4、B2-03/05/08 未完成、T-C07 待排期）。",
            "output/四人开发/test-report-本期.md（旧 310/310 基线）。",
            "output/四人开发/A复核_C四块改动.md（333 项实测与四块复核结论）。",
            "未跟踪目录 output/四人开发/C任务书/（任务书与生成脚本）。",
        ],
        align=[
            "与用户确认：C 任务书目录是否入库（本任务书按「入库归档」编排，未获确认前先不提交该目录）。",
            "与 B/C/D 对齐：会签栏只能本人填，A 不代签。",
        ],
        steps=[
            ["1", "grep -rn 'C 仅 1/4\\|B2-03/05/08.*未完成\\|待排期\\|310/310' output/四人开发/*.md",
             "列出全部过期表述与行号。"],
            ["2", "更新未完成任务分析.md §6.2：C 4/4 完成、T-C07 已决策方案 B、333 项基线",
             "旧结论改为已结案，保留历史段落并注明 11-29 更新。"],
            ["3", "更新 test-report-本期.md 的基线与命令清单（增加 verify:live-check，共 14 条）",
             "数字与 A 复核文档一致。"],
            ["4", "若用户确认，git add output/四人开发/C任务书/ 并提交推送",
             "C 任务书目录与 build 脚本入库；未确认则保留未跟踪并在记录中说明。"],
            ["5", "git status --short 与 git log -2 核对", "无意外改动；提交已推送 origin/main。"],
        ],
        dod=[
            "□ 库内不再出现与 333 项基线冲突的过期结论（或已注明历史作废）。",
            "□ 未完成任务分析 §6.2 与 test-report 的数字、完成度、T-C07 决策均与实测一致。",
            "□ C 任务书目录按用户确认结果处理；A 未代签 B/C/D。",
            "□ 改动提交并推送，工作区干净（未跟踪项除外）。",
        ],
        trouble=[
            "历史段落要不要删：不删，保留原记录并加「11-29 已更新」指引。",
            "数字仍有分裂：以 main @ 7720852 实测 333 项为唯一口径。",
            "提交时误加 .env.local 或 zip：git status 逐项确认后再 add。",
        ],
        handoff="产出文档更新提交；作为 A-R02 交付包的内容基线，交用户抽验。",
        artifact="output/四人开发/未完成任务分析.md、test-report-本期.md",
    ),
    dict(
        no="A-R04", name="A 侧签署与复核收尾（本人签字）",
        effort="0.5d", deps="A-R01~A-R03 完成后", prio="中",
        one="把属于 A 的复核 / 代 QA 签署栏补完，绝不代 B/C/D 签字。",
        info=[
            ["任务编号", "A-R04（签署收尾）"],
            ["阶段 / 工作量", "P2-S3 · 0.5d"],
            ["主责人", "A（本人，不可代签）"],
            ["产物", "A 复核文档、T-C07 评估、B/C 各验证记录的 A 复核栏"],
            ["硬约束", "只签 A 的栏；B/C/D 栏留空由本人签；签署用岗位代号 +（待签署）口径"],
        ],
        inputs=[
            "output/四人开发/A复核_C四块改动.md §5 签署栏（A 复核待签）。",
            "output/四人开发/T-C07_影响评估.md §7 A 复核（代 QA 门禁）栏。",
            "T-B2-01 / T-B2-02 / T-B2-09 验证记录与 C 四份记录中的 A 复核栏。",
        ],
        align=[
            "与用户确认签署形式：岗位代号 +（待签署），不写真名 / 日期可填 2026-11-29。",
            "与 B/C/D 确认各自会签由本人完成（C-R01 / D-R01）。",
        ],
        steps=[
            ["1", "grep -rn 'A 复核\\|代 QA' output/四人开发/*.md | head -40",
             "列出全部待签栏与文件行号。"],
            ["2", "在 A复核_C四块改动.md §5 与 T-C07_影响评估.md §7 填 A 复核签署",
             "只填 A 栏；T-C07 决策 B 已回填，不重复改。"],
            ["3", "在 B 的三份验证记录与 C 的四份记录中填 A 代 QA 复核栏",
             "逐份确认未改动业务结论与数字。"],
            ["4", "git diff 逐行核对，提交推送", "diff 仅涉及签署栏；无代签他人。"],
        ],
        dod=[
            "□ 所有 A 应签栏已签；B/C/D 栏保持空白由本人签。",
            "□ git diff 仅改签署栏，未改判定结论、数字与业务代码。",
            "□ 提交已推送；签署日期与 11-29 口径一致。",
        ],
        trouble=[
            "找不到签署栏：用 grep '复核' 定位，注意 md / docx 两种载体。",
            "有人请 A 代签会签：拒绝，L-04 只能本人填。",
        ],
        handoff="签署完成后通知 B/C/D 各自补签；A 侧收尾结束。",
        artifact="output/四人开发/（各验证记录与复核文档的签署栏）",
    ),
]

# ---------------------------------------------------------------- B 侧

B_TASKS = [
    dict(
        no="B-R01", name="applications 附件改为 API 流式下载（A 已决策：做）",
        effort="0.5d", deps="无；基于 main @ 7720852", prio="中",
        one="把 attachment 的下载也走 API 流式返回，消除 s3 模式下 django-storages 生成的对象直链。",
        info=[
            ["任务编号", "B-R01（接续 B2-02；原待 A 定夺项①）"],
            ["阶段 / 工作量", "P2-S2 · 0.5d"],
            ["主责人", "B（后端 · 接口与数据 / 运维）"],
            ["协作者", "A（契约与接口集合核对）"],
            ["决策状态", "A 已确认：做，统一流式；不再等待"],
            ["产物", "output/四人开发/T-B-R01_附件流式下载验证记录.md；分支 feature/b-r01-attachment-download"],
        ],
        inputs=[
            "output/四人开发/B2_B侧三分支交接说明.md §2 与 §6 第 1 条（原待定夺说明）。",
            "existing material 下载实现：backend/compliance/views.py 的 download action。",
            "backend/compliance/services.py 的 validate_upload（MIME + 扩展名双白名单）。",
            "backend/applications/views.py 的 add_attachment 与 Attachment 模型。",
        ],
        align=[
            "与 A 确认越权语义：仅草稿本人或 reviewer 可下载，越权 404、匿名 401（与 material 对齐）。",
            "与 A 确认契约更新范围：接口映射表加一行，主表 16 条注册端点不变。",
        ],
        steps=[
            ["1", "docker compose exec -T backend python manage.py test applications -v 1 2>&1 | tail -4",
             "起点 87/87（含 C 的四块新增用例），作为回归基准。"],
            ["2", "在 backend/applications/views.py 增加 download action，参照 material 实现流式返回",
             "响应体为文件二进制，不再返回对象 URL；无 Content-Disposition 直链。"],
            ["3", "复用 validate_upload 做 MIME / 扩展名白名单与 10MB 上限校验",
             "非法 evil.exe + application/x-msdownload → 400。"],
            ["4", "补单测：上传 201、下载 200 且 SHA256 与落库一致、越权 404、匿名 401、s3 模式跨容器重建后同 id 下载 200",
             "新增用例全绿；既有断言不删不改；test 项数 > 87。"],
            ["5", "同步更新契约 §6.1 E16 说明与 output/四人开发/api-collection.json",
             "集合可直接导入；映射表与 urls.py 注册数一致。"],
            ["6", "local 与 s3 两种 STORAGE_BACKEND 各跑一遍下载；密钥用测试值且事后清理",
             "双模式一致；仓库 / 验证记录无真实 Key 字面值。"],
            ["7", "重跑附录 A 14 条回归，写 T-B-R01_附件流式下载验证记录.md 并提交 PR",
             "14 条全绿；记录含命令、输出摘要、哈希对照。"],
        ],
        dod=[
            "□ attachment 下载不再返回 django-storages 对象直链，material 与 attachment 走同一口径。",
            "□ local / s3 双模式下载 200 且 SHA256 一致；越权 404 / 匿名 401 / 非法文件 400。",
            "□ test 项数 > 87 且全绿；14 条回归全绿；既有断言未弱化。",
            "□ 契约映射表与 api-collection.json 已同步；无真实 Key / 证书入库。",
        ],
        trouble=[
            "s3 主机名报错：botocore 不接受下划线，网络别名用 minio，不用 drone_minio_prod。",
            "越权返回 403 而非 404：按 material 现有口径统一为 404，避免枚举。",
            "verify:console 16/18：空库导致，先跑 F9 approval 留申请再跑 F7。",
            "上传 400 合法文件：核对 MIME + 扩展名双白名单与 settings 10MB 上限。",
        ],
        handoff="产出下载 action + 单测 + 验证记录 + 契约 / 接口集合更新；交 A 复核后合入 main。",
        artifact="output/四人开发/T-B-R01_附件流式下载验证记录.md",
    ),
]

# ---------------------------------------------------------------- C 侧

C_TASKS = [
    dict(
        no="C-R01", name="L-04 S1 会签补签（C 本人）",
        effort="0.25d", deps="无；可与 B-R01 / D-R01 并行", prio="中",
        one="以本人账号确认 S1 对齐纪要，只补自己那一栏会签，不代签他人、不改正文。",
        info=[
            ["任务编号", "C-R01（L-04 收尾，C 侧唯一剩余项）"],
            ["阶段 / 工作量", "P2-S3 · 0.25d"],
            ["主责人", "C（本人，不可代签）"],
            ["产物", "output/四人开发/00_阶段计划与红线.md 第 0 节会签栏"],
            ["硬约束", "只把 C ____ 改为 C 已确认；A / B / D 栏与正文一字不动"],
        ],
        inputs=[
            "output/四人开发/00_阶段计划与红线.md 第 0 节：会签当前为 A 已确认 / B 已确认 / C ____ / D ____。",
            "演示账号 reviewer01 / rev123456（S1 对齐会用同一账号登录确认）。",
            "output/四人开发/未完成任务分析.md §2 L-04 行。",
        ],
        align=[
            "与 A 确认日期口径：统一写 2026-11-29。",
            "与 D 分工：各签各的栏，互不代签。",
        ],
        steps=[
            ["1", "启动 Vite（npm run dev）并确认后端容器 Up", "登录页可打开，后端 /api/auth/me/ 可达。"],
            ["2", "用 reviewer01 / rev123456 登录，确认能读取 /api/ 与待审核队列",
             "token 获取成功、无 403；把登录成功的截图或输出粘进完成记录。"],
            ["3", "编辑 00_阶段计划与红线.md 第 0 节，把 C ____ 改为 C 已确认（2026-11-29）",
             "仅该行变化。"],
            ["4", "git diff -- output/四人开发/00_阶段计划与红线.md",
             "输出只有 1 行新增 / 1 行删除；A / B / D 栏与正文未动。"],
            ["5", "提交 feature/c-l04-sign 并推远端，交 A 复核；跑 14 条回归",
             "14 条全绿；A 复核签字后合入。"],
        ],
        dod=[
            "□ C 会签栏已由本人填写，日期 2026-11-29。",
            "□ git diff 仅一行；A / B / D 栏与正文零改动；无代签。",
            "□ reviewer01 登录证据留存；14 条回归全绿。",
        ],
        trouble=[
            "登录失败：确认走 /api/auth/token/ 而不是 /api/auth/login/。",
            "改到 D 栏：立即回退，只改 C 栏。",
        ],
        handoff="产出会签补签提交；交 A 归档，L-04 待 D 完成后整体闭环。",
        artifact="output/四人开发/00_阶段计划与红线.md §0 会签栏",
    ),
]

# ---------------------------------------------------------------- D 侧

D_TASKS = [
    dict(
        no="D-R01", name="L-04 S1 会签补签（D 本人）",
        effort="0.25d", deps="无；可与 B-R01 / C-R01 并行", prio="中",
        one="以本人账号确认 S1 对齐纪要，只补自己那一栏会签，不代签他人、不改正文。",
        info=[
            ["任务编号", "D-R01（L-04 收尾，D 侧文档项）"],
            ["阶段 / 工作量", "P2-S3 · 0.25d"],
            ["主责人", "D（本人，不可代签）"],
            ["产物", "output/四人开发/00_阶段计划与红线.md 第 0 节会签栏"],
            ["硬约束", "只把 D ____ 改为 D 已确认；A / B / C 栏与正文一字不动"],
        ],
        inputs=[
            "output/四人开发/00_阶段计划与红线.md 第 0 节（当前 C / D 两栏仍空）。",
            "演示账号 reviewer01 / rev123456。",
        ],
        align=[
            "与 C 同步：两人各签各的栏，避免同一文件并行改冲突；若都改同一行，后改者先 pull --rebase。",
        ],
        steps=[
            ["1", "用 reviewer01 / rev123456 登录并确认 /api/auth/me/ 200",
             "登录成功证据留存。"],
            ["2", "把 D ____ 改为 D 已确认（2026-11-29）", "仅该行变化。"],
            ["3", "git diff 核对只有 D 栏一行；提交 feature/d-l04-sign",
             "A / B / C 栏未动；若 C 先提交，先 pull --rebase 再改。"],
            ["4", "跑 14 条回归并交 A 复核", "14 条全绿。"],
        ],
        dod=[
            "□ D 会签栏本人填写、日期 2026-11-29；A / B / C 栏未动。",
            "□ git diff 仅一行；无代签；14 条回归全绿。",
        ],
        trouble=[
            "与 C-R01 撞车：git pull --rebase origin main 后再改，只保留自己的行。",
        ],
        handoff="产出会签补签提交；与 C-R01 一起使 L-04 闭环。",
        artifact="output/四人开发/00_阶段计划与红线.md §0 会签栏",
    ),
    dict(
        no="D-R02", name="高德 Key 有 Key 模式条件验证（B2-06 收尾）",
        effort="0.5d", deps="前置：用户需提供 Web 端 Key + 配对 jscode；未提供则按环境受限结案",
        prio="中",
        one="若拿到 Key，验证有 Key 底图取点经 WGS84 转换且无 Key 仍能降级；拿不到就如实记录环境受限。",
        info=[
            ["任务编号", "D-R02（接续 B2-06）"],
            ["阶段 / 工作量", "P2-S2 · 0.5d"],
            ["主责人", "D（前端 · 全端 + E2E）"],
            ["协作者", "A（Key 转交与结案口径确认）"],
            ["现状", "无 Key 降级模式已由 npm test / verify:ui 覆盖；有 Key 路径仅 11-10 人工实拍过，未自动回归"],
            ["硬约束", "Key 只写本地 frontend/.env.local，不入库、不进交付包、不写进文档"],
        ],
        inputs=[
            "frontend/.env.local（当前不存在；需用户提供 Web 端 JS API Key + jscode 配对）。",
            "frontend/src/map/adapter.js / amap.js / grid.js；frontend/src/geo/coord.js gcj02ToWgs84。",
            "output/四人开发/前端基线.md §高德 Key 路径与有 Key 实拍记录。",
            "output/四人开发/地图选区改造/01_D_完成记录.md §6 双模式。",
        ],
        align=[
            "开工前向 A 索取 Key；未取得时直接走「环境受限结案」分支，不得伪造 Key 或写 mock 进产品代码。",
        ],
        steps=[
            ["1", "ls frontend/.env.local；不存在则记录「未配置 Key，按环境受限结案」，跳到第 7 步",
             "结案记录说明：无 Key 降级已覆盖，有 Key 路径待用户提供 Key 后补验。"],
            ["2", "若已取得 Key：写入 frontend/.env.local（Web 端 Key + jscode），git check-ignore 命中",
             "文件被 .gitignore 排除；git status 不出现该文件。"],
            ["3", "npm run dev -- --port 5173，Edge/CDP 打开 /applicant.html 并登录 applicant01",
             "顶栏 badge 显示「高德地图 JS API 2.0」，底图正常挂载。"],
            ["4", "绘制 / 粘贴一个虚构矩形（120.x / 30.x），提交前抓包确认只有 1 条 POST /api/applications/",
             "载荷 geom 为闭合 MultiPolygon；坐标已经 gcj02ToWgs84 转换，WGS84 落在合理范围。"],
            ["5", "以空环境变量启动第二实例（如 5174），打开 /applicant.html",
             "降级为 grid 画板、状态条显示原因、无高德脚本加载。"],
            ["6", "跑 14 条回归与 F10 verify:live-check（临时 Vite 5173）",
             "14 条 + live-check 6/6 全绿；无未捕获 JS 异常。"],
            ["7", "写 地图选区改造/03_D_高德Key双模式验证.md（含结案分支），提交推送",
             "记录只写是否存在 Key 与结论，不写 Key 字面值。"],
        ],
        dod=[
            "□ 有 Key 时底图挂载、取点转换正确、提交仅 1 条 POST；无 Key 时 grid 降级有明确提示。",
            "□ .env.local 被 git 忽略，交付包与仓库无 Key 字面值。",
            "□ 14 条回归 + verify:live-check 全绿；完成记录含结案结论。",
        ],
        trouble=[
            "画板不显示 / 报 Key 错：确认是 Web 端 Key 且 jscode 配对；类型不符会自动降级，属设计行为。",
            "用户未提供 Key：直接按环境受限结案，不得等待或伪造。",
            "坐标偏移：确认提交前调用 gcj02ToWgs84，且全库只存 WGS84。",
        ],
        handoff="产出高德双模式验证记录（或环境受限结案说明）；交 A 归档，B2-06 闭环。",
        artifact="output/四人开发/地图选区改造/03_D_高德Key双模式验证.md",
    ),
]

OWNERS = [
    dict(key="A", file="A侧剩余任务书_DAS-REM-A-001.docx", doc_no="DAS-REM-A-001",
         title="A 侧剩余任务书", recipient="A（队长本人）", tasks=A_TASKS,
         intro="收件人 A：11-29 复核确认 C 的四块已全部完成、T-C07 已决策采纳方案 B、统一回归 333/333 全绿。"
               "本任务书只整理仍属于你的 4 块收尾：B2-04 预留方案、交付包重跑、过期文档纠正、本人签署。"
               "不得代 B/C/D 签字。",
         closed="已完成免做：T-A01~A10、G1~G5、7 分支合并、C 四块合并后复核、333 项统一回归、"
                "T-C07 决策回填、FR-026 契约回填。"),
    dict(key="B", file="B侧剩余任务书_DAS-REM-B-001.docx", doc_no="DAS-REM-B-001",
         title="B 侧剩余任务书", recipient="B（后端 · 接口 / 运维）", tasks=B_TASKS,
         intro="收件人 B：第2批 4/4 已交付并合入 main。本任务书仅剩 1 块——原交接说明中的待定夺项①，"
               "A 已明确决策「做」：把 applications 附件也改成 API 流式下载。待定夺项②（HSTS 与真实证书注入）"
               "A 已决策「暂不启用、保持默认关」，仓库只留占位配置，B 无需再做任何动作。",
         closed="已完成免做：B2-01 生产化、B2-02 附件对象化、B2-07 接口集合、B2-09 安全收尾、"
                "L-04 中 B 本人会签；四项均已有验证记录并合入 main。"),
    dict(key="C", file="C侧剩余任务书_DAS-REM-C-001.docx", doc_no="DAS-REM-C-001",
         title="C 侧剩余任务书", recipient="C（后端规则 / 判定 / 阈值 / 评分）", tasks=C_TASKS,
         intro="收件人 C：11-29 你已把 T-C07 评估、B2-03 单测、B2-05 文案核实、B2-08 性能优化全部交付并合入 main，"
               "A 复核通过（见 A复核_C四块改动.md），T-C07 已按方案 B 结案。本任务书只剩 1 块："
               "L-04 的 C 本人会签补签。不要再重复做已完成的四块。",
         closed="已完成免做：T-C07 影响评估（A 已签方案 B）、B2-03（test 87/87）、B2-05（未取得原件结案）、"
                "B2-08（P95 降 82.7%）、DAS-MAP-002 评审零代码。"),
    dict(key="D", file="D侧剩余任务书_DAS-REM-D-001.docx", doc_no="DAS-REM-D-001",
         title="D 侧剩余任务书", recipient="D（前端 · 全端 / E2E）", tasks=D_TASKS,
         intro="收件人 D：地图选区三入口、参考层、双模式降级与实时冲突提示均已交付并实测 6/6。"
               "本任务书剩 2 块：L-04 本人会签，以及 B2-06 有 Key 模式条件验证"
               "（需用户提供 Key；未取得按环境受限结案，不阻塞交付）。",
         closed="已完成免做：DAS-MAP-001 画板三入口 + 实时提示、B2-06 无 Key 降级与自动化回归、"
                "四视图与双门户结构、verify:live-check 6/6。"),
]


def front(doc, owner):
    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run(PROJECT), size=18, bold=True,
                 east=HEAD_FONT, ascii_font=ASCII_HEAD, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(14)
    set_run_font(p.add_run(owner["title"]), size=27, bold=True,
                 east=HEAD_FONT, ascii_font=ASCII_HEAD, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    set_run_font(p.add_run("收件人：" + owner["recipient"] + " ｜ 编制：A 队长 ｜ "
                           + str(len(owner["tasks"])) + " 块 · 自包含 · 照着做即可"),
                 size=14, bold=True, east=HEAD_FONT, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    set_run_font(p.add_run("基线统一为 11-29 main 实测 333/333；各队员任务互不代做、互不代签"),
                 size=10.5, east=BODY_FONT, color=RGBColor(0x55, 0x55, 0x55))
    for _ in range(2):
        doc.add_paragraph()
    grid(doc, [
        ["项目", "内容"],
        ["文档编号", owner["doc_no"]],
        ["文档名称", owner["title"] + " · " + owner["doc_no"]],
        ["版本 / 编制日期", VERSION + " / " + DATE],
        ["密级 / 状态", SECRET + " / 内部执行，待签署"],
        ["编制单位", UNIT],
        ["适用对象", owner["recipient"]],
        ["基线", BASELINE],
        ["总控文件", MASTER],
    ], size=9.5, fill_first_col=True)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(10)
    set_run_font(p.add_run("— 阶段驱动执行件，无日历排期；每块完成即勾选并回填完成记录 —"),
                 size=9, east=BODY_FONT, color=RGBColor(0x88, 0x88, 0x88))
    doc.add_page_break()


def build_task(doc, t, seq):
    h(doc, "□ " + str(seq) + "　" + t["no"] + "｜" + t["name"], 1)
    label(doc, "一句话：", t["one"])
    grid(doc, t["info"], size=9, fill_first_col=True)

    h(doc, str(seq) + ".1　开工前：先拿什么、和谁对齐", 2)
    h(doc, "先拿什么（输入）", 3)
    for i, x in enumerate(t["inputs"], 1):
        para(doc, str(i) + ". " + x, size=10)
    h(doc, "何时与谁对齐", 3)
    for i, x in enumerate(t["align"], 1):
        para(doc, str(i) + ". " + x, size=10)

    h(doc, str(seq) + ".2　统一开工动作（所有块适用）", 2)
    grid(doc, START_STEPS, size=8.5)

    h(doc, str(seq) + ".3　按步骤执行（命令 / 动作 → 预期输出）", 2)
    para(doc, "后端命令一律走 docker compose 容器；Windows 本机直接跑 manage.py 会因缺少 GDAL 失败。"
              "每步做完先核对「预期输出与判断」再进入下一步。", size=10)
    grid(doc, [["#", "命令 / 动作", "预期输出与判断"]] + t["steps"], size=8.5)

    h(doc, str(seq) + ".4　完成判据（DoD，逐条可验证）", 2)
    for x in t["dod"]:
        para(doc, x, size=10)
    para(doc, "通用判据：改动在 feature 分支完成、走 A 评审；附录 A 14 条回归全绿；"
              "无敏感信息入库；完成记录回填到本块产物路径。", size=10)

    h(doc, str(seq) + ".5　失败排查", 2)
    for i, x in enumerate(t["trouble"], 1):
        para(doc, str(i) + ". " + x, size=10)

    h(doc, str(seq) + ".6　做完交给谁（交接）", 2)
    para(doc, "· 产出：" + t["artifact"], size=10)
    para(doc, "· 交接：" + t["handoff"], size=10)

    h(doc, str(seq) + ".7　完成回填（做完逐栏填写）", 2)
    grid(doc, [
        ["□ 已完成", "实际完成日期", "执行结果 / 命令输出摘要", "备注"],
        ["", "", "", ""],
    ], size=9)
    para(doc, "本人签字：________________　　日期：____________", size=10)
    para(doc, "A 复核（代 QA 门禁）：________________　　日期：____________", size=10)
    doc.add_page_break()


def tail_sections(doc, owner):
    h(doc, str(len(owner["tasks"]) + 1) + "　红线（改代码前必读，本任务书通用）", 1)
    for i, x in enumerate(REDLINES, 1):
        para(doc, str(i) + ". " + x, size=10)

    h(doc, str(len(owner["tasks"]) + 2) + "　已完成免做（勿重复）", 1)
    para(doc, owner["closed"], size=10)

    h(doc, str(len(owner["tasks"]) + 3) + "　完成回填总表", 1)
    rows = [["□", "编号", "任务", "完成日期", "结果摘要", "A 复核签字"]]
    for t in owner["tasks"]:
        rows.append(["□", t["no"], t["name"], "", "", ""])
    grid(doc, rows, size=9)

    h(doc, "附录 A　14 条回归命令（每块完成前必跑）", 1)
    grid(doc, REGRESSION, size=8.5)
    para(doc, REGRESSION_ORDER, size=10)
    para(doc, CONDITIONAL_NOTE, size=10)

    h(doc, "附录 B　口径来源与证据", 1)
    grid(doc, [
        ["来源", "用途", "位置"],
        ["A 复核结论", "四块复核意见、333 项实测、剩余项", MASTER],
        ["未完成任务分析", "L-04 会签与历史遗留", "output/四人开发/未完成任务分析.md"],
        ["第2批任务清单 / 任务卡", "B2-04 / B2-06 原准出判据", "output/四人开发/第2批任务清单.md、第2批任务卡/"],
        ["B 侧交接说明", "附件下载与 HSTS 两项待定夺的原始背景", "output/四人开发/B2_B侧三分支交接说明.md §2 / §6"],
        ["契约 V1.0 / FR 追踪", "字段口径与 FR-026 交互说明", "api-contract.md、fr-trace.md"],
        ["阶段计划与红线", "L-04 会签栏与 8 条技术红线", "output/四人开发/00_阶段计划与红线.md §0 / §3"],
        ["D-R02 返工复核", "A 独立复跑 6/6 与条件脚本定位", "output/四人开发/A复核_D_R02返工.md"],
    ], size=8.5)
    para(doc, "本任务书依据 2026-11-29 仓库实测编制；口径冲突时以 main 分支代码、README.md、"
              "契约 V1.0 与 A 复核结论为准。本文件不改写 11 份已冻结的交付文档。", size=10)


def build_book(owner):
    doc = Document()
    sec = setup(doc)
    header_footer(sec, owner["title"] + " · " + owner["doc_no"])
    front(doc, owner)

    h(doc, "文档信息与修订记录", 1)
    grid(doc, [
        ["项目", "内容"],
        ["文档编号", owner["doc_no"]],
        ["编制 / 审核", "A 队长 / PM（待签署）"],
        ["版本", VERSION + "（按责任拆分的剩余任务驱动版）"],
        ["编制日期", DATE],
        ["密级", SECRET],
        ["适用范围", owner["recipient"] + " 的剩余任务；不改写 11 份软件工程交付文档"],
    ], size=9.5, fill_first_col=True)
    grid(doc, [
        ["版本", "日期", "修订说明", "编制", "审核"],
        [VERSION, DATE, "11-29 A 复核后按责任拆分：4 份独立任务书 + 1 份派工总览；"
         "附件流式下载=做、HSTS=暂不启用已写入对应任务书。", "A", "PM（待签署）"],
    ], size=9)

    h(doc, "0　任务书总览", 1)
    para(doc, owner["intro"], size=10)
    para(doc, "基线说明：编制时基线 main @ 7720852 统一回归 333/333 为历史快照；"
              "最新口径为 main @ eb8750f 的 14 条 339/339，队员分支自报旧数字"
              "（310 / 326 / 311 / 333）一律作废。", size=10)
    rows = [["顺序", "编号", "任务", "工作量", "依赖 / 优先级", "准出判据（可验证）"]]
    for i, t in enumerate(owner["tasks"], 1):
        rows.append([str(i), t["no"], t["name"], t["effort"],
                     t["deps"] + " / " + t["prio"], t["dod"][0].replace("□ ", "")])
    grid(doc, rows, size=8.5)
    para(doc, "每块一个 feature 分支、一份完成记录，做完即交 A 复核。"
              "属于本人签字的栏位不得代签。", size=10)
    doc.add_page_break()

    for i, t in enumerate(owner["tasks"], 1):
        build_task(doc, t, i)
    tail_sections(doc, owner)
    out = ROOT / owner["file"]
    doc.save(out)
    return out


def build_overview():
    doc = Document()
    sec = setup(doc)
    header_footer(sec, "剩余任务派工总览 · DAS-REM-000")
    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run(PROJECT), size=18, bold=True,
                 east=HEAD_FONT, ascii_font=ASCII_HEAD, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(14)
    set_run_font(p.add_run("剩余任务派工总览"), size=27, bold=True,
                 east=HEAD_FONT, ascii_font=ASCII_HEAD, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    set_run_font(p.add_run("DAS-REM-000 ｜ 4 人 · 8 块 ｜ 2026-11-29 实测基线"),
                 size=13, bold=True, east=HEAD_FONT, color=ACCENT)
    for _ in range(2):
        doc.add_paragraph()
    grid(doc, [
        ["项目", "内容"],
        ["文档编号", "DAS-REM-000"],
        ["版本 / 日期", VERSION + " / " + DATE],
        ["基线", BASELINE],
        ["适用对象", "A / B / C / D 全体（每人另有独立任务书）"],
        ["总控文件", MASTER],
    ], size=9.5, fill_first_col=True)
    doc.add_page_break()

    h(doc, "1　本轮已决策事项（不再征求队员意见）", 1)
    grid(doc, [
        ["#", "事项", "决策", "落到哪份任务书"],
        ["1", "任务书形式", "4 份独立 docx + 1 份派工总览", "本目录 5 份文件"],
        ["2", "applications 附件下载", "做，统一 API 流式", "B-R01（B 侧任务书）"],
        ["3", "HSTS 与真实证书注入", "暂不启用，仓库保持默认关与占位配置", "B 侧任务书总览「已决策」段"],
        ["4", "T-C07 风险阈值缺陷", "采纳方案 B，判定维持 75/55/30", "C 侧任务书「已完成免做」"],
    ], size=9)
    para(doc, "HSTS 项说明：B 侧不再等待运维证书，也不再执行启用动作；"
              "若日后启用，须另开任务并按 T-B2-09 验证记录补注入与 curl -I 验证。", size=10)

    h(doc, "2　派工总表（8 块，唯一主责）", 1)
    rows = [["责任", "编号", "任务", "工作量", "依赖 / 优先级", "准出判据（摘要）", "独立任务书"]]
    for owner in OWNERS:
        for t in owner["tasks"]:
            rows.append([owner["key"], t["no"], t["name"], t["effort"],
                         t["deps"] + " / " + t["prio"], t["dod"][0].replace("□ ", ""),
                         owner["file"]])
    grid(doc, rows, size=8)
    para(doc, "统计：A 4 块 / B 1 块 / C 1 块 / D 2 块。"
              "C 的四块与 D 的实时提示已于 11-29 完成，不在本批重复派工。", size=10)

    h(doc, "3　建议执行顺序", 1)
    para(doc, "① C-R01 与 D-R01 可并行（各签各的 L-04 栏，注意先 pull --rebase 防同文件撞车）；"
              "B-R01 独立并行。② A-R01 / A-R03 先行，完成后 A-R02 重跑交付包。"
              "③ 会签与附件下载合入后再做 A-R04 签署收尾。④ D-R02 为条件任务，"
              "只有用户提供高德 Key 才执行真实验证，否则按环境受限结案，不阻塞交付。", size=10)

    h(doc, "4　共同红线（每份任务书第 N 节有完整版）", 1)
    for i, x in enumerate(REDLINES, 1):
        para(doc, str(i) + ". " + x, size=10)

    h(doc, "5　统一回归（14 条，B1~B4 → F9 → F7 → F10 → F2）", 1)
    grid(doc, REGRESSION, size=8.5)
    para(doc, REGRESSION_ORDER, size=10)
    para(doc, CONDITIONAL_NOTE, size=10)

    h(doc, "6　完成回填总表（2026-11-29 A 回填）", 1)
    rows = [["状态", "责任", "编号", "任务", "完成日期", "结果摘要", "A 复核签字"]]
    for owner in OWNERS:
        for t in owner["tasks"]:
            done_date, result, reviewer = FILL[t["no"]]
            rows.append(["☑", owner["key"], t["no"], t["name"],
                         done_date, result, reviewer])
    grid(doc, rows, size=8.5)
    para(doc, "本总览依据 main @ eb8750f 最新实测回填（14 条 339/339）；"
              "编制基线 7720852 / 333 为历史快照。口径冲突以代码与 A 复核结论为准；"
              "C 的本人签字栏仍由 C 本人补签，A 未代签。", size=10)
    out = ROOT / "00_剩余任务派工总览_DAS-REM-000.docx"
    doc.save(out)
    return out


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    paths = [build_overview()]
    for owner in OWNERS:
        paths.append(build_book(owner))
    for p in paths:
        d = Document(p)
        print("OK", p.name, "paras", len(d.paragraphs), "tables", len(d.tables))


if __name__ == "__main__":
    main()
