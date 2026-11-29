# -*- coding: utf-8 -*-
"""生成单份《C 侧剩余任务书》docx。

范围：B2-03、T-C07(只评估)、B2-05、B2-08 四块遗留。
口径：2026-11-29 仓库实测；T-C07 按用户决策「先评估影响再定」，本任务书不改 rules.py。
版式：复用一期 build_task_cards.py 的字体 / 表格 / 页眉页脚实现。

用法：python output/四人开发/C任务书/build_c_task_book.py
产物：本目录下《C侧剩余任务书_DAS-C-BOOK-001.docx》，不动任何业务代码与 11 份正式交付文档。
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

DOC_NO = "DAS-C-BOOK-001"
VERSION = "V1.0"
DATE = "2026-11-29"
SECRET = "内部公开"
TITLE = "C 侧剩余任务书"
OUT = ROOT / "C侧剩余任务书_DAS-C-BOOK-001.docx"

BASELINE = "main 合并后基线（11-29 二次回归 310/310，test 77/77、verify_reference 36/36）"
MASTER = "output/四人开发/第2批任务清单.md（已定稿）+ 第2批任务卡 + C_进度同步_20261128.md"

REDLINES = [
    "唯一合规判定真源仍是 backend/compliance/rules.py，不得新增第二套判定入口。",
    "状态只允许经 applications.services.transition.transition() 变更，禁止 queryset.update(status=...)。",
    "全库 WGS84 / EPSG:4326；高德取点必须经 gcj02ToWgs84() 转换后再入库。",
    "SECRET_KEY、高德 Key、证书私钥等敏感项只走环境变量 / .env.local，不入库、不进交付包。",
    "不许引入 Vue / Element Plus / Pinia，不许把 mock 接口与假 token 写进产品代码。",
    "不重写已冻结的 11 份交付文档；本批产物只写 output/四人开发/。",
    "指挥中心大屏只自绘经纬度网格，不加国界 / 行政区划图层。",
    "不采集真实敏感坐标与个人信息；演示数据用虚构坐标与演示账号。",
]

REGRESSION = [
    ["#", "命令", "本期基线"],
    ["B1", "docker compose exec -T backend python manage.py test compliance applications -v 1", "77/77"],
    ["B2", "docker compose exec -T backend python manage.py verify_demo", "14/14"],
    ["B3", "docker compose exec -T backend python manage.py verify_api", "20/20"],
    ["B4", "docker compose exec -T backend python manage.py verify_reference", "36/36"],
    ["F1", "npm test（frontend/）", "51/51"],
    ["F2", "npm run build（frontend/）", "构建成功"],
    ["F3", "npm run verify:closure", "32/32"],
    ["F4", "npm run verify:ui", "18/18"],
    ["F5", "npm run verify:flow", "20/20"],
    ["F6", "npm run verify:boot", "8/8"],
    ["F7", "npm run verify:console", "18/18"],
    ["F8", "npm run verify:portals", "10/10"],
    ["F9", "npm run verify:approval（放最后，跑完清理残留申请）", "6/6"],
]

START_STEPS = [
    ["#", "命令 / 动作", "预期输出与判断"],
    ["1", "确认 Docker Desktop 已启动；docker compose ps", "能看到 postgis / backend 容器处于 Up"],
    ["2", "git checkout main && git pull --rebase origin main", "本地 main 与 origin/main 一致（当前含 11-29 全部集成）"],
    ["3", "git checkout -b feature/<本块短名>", "在新分支上工作，工作区干净；每块一个分支，走 PR Review"],
    ["4", "通读本任务书第 6 节八条红线与附录 A 回归清单", "明确不可碰的文件、不可新增的第二套判定入口"],
    ["5", "在 output/四人开发/ 下建本块完成记录文件", "产物路径与第 2~5 节各块「产物存放」一致"],
]

TASKS = [
    dict(
        no="T-C07", name="风险阈值缺陷影响评估（只评估、不改代码）",
        effort="0.5d", deps="无（建议最先做）", prio="高 · 先做",
        one="先查清 70/45 两个配置键为何未生效、若生效会影响什么，给出方案建议；本块不改 rules.py。",
        info=[
            ["任务编号", "T-C07（沿用一期编号；本块仅做影响评估）"],
            ["阶段 / 工作量", "P2-S2 · 0.5d（参考值，不排日历）"],
            ["依赖 / 优先级", "无 / 高（建议最先启动，结论会影响 B2-03 的阈值用例设计）"],
            ["主责人", "C（后端规则 / 判定 / 阈值 / 评分）"],
            ["协作者", "A（决策与门禁复核）"],
            ["任务来源", "C 自报缺陷，已记入 未完成任务分析.md §6.2 与 算法说明.md §1/§9"],
            ["产物存放", "output/四人开发/T-C07_影响评估.md；分支 feature/t-c07-assessment"],
            ["硬约束", "本块禁止修改 backend/compliance/rules.py 的任何判定逻辑；A 决策后才另开实施块"],
        ],
        inputs=[
            "backend/compliance/rules.py：DEFAULT_CONFIG（第 50~58 行）、risk_score()（第 208~235 行）。",
            "output/四人开发/算法说明.md §1 阈值口径警告、§3 风险评分、§9 未覆盖项第 5 条。",
            "output/四人开发/未完成任务分析.md §6.2「仍需跟进」。",
        ],
        align=[
            "开工前与 A 确认：本块产出是「评估报告 + 决策建议」，不是代码改动；A 在报告末尾签署采纳方案。",
            "若评估中发现必须立即修的判定错误，先在联调问题清单登记，不夹带进本块。",
        ],
        steps=[
            ["1", "git checkout main && git pull --rebase origin main && git checkout -b feature/t-c07-assessment",
             "新分支就绪、工作区干净。"],
            ["2", "grep -rn \"highRiskThreshold\\|mediumRiskThreshold\" backend/ --include=*.py",
             "仅命中 rules.py 的 DEFAULT_CONFIG 定义（第 56/57 行），无任何读取点；把完整输出粘进报告。"],
            ["3", "sed -n '208,235p' backend/compliance/rules.py；再 grep -rn \"levelName\\|CRITICAL\\|HIGH\\|MEDIUM\" backend/compliance/ frontend/src/ | head -40",
             "确认现行分级硬编码 CRITICAL≥75 / HIGH≥55 / MEDIUM≥30；列出所有消费分级结果的位置。"],
            ["4", "docker compose exec -T backend python manage.py shell -c \"from compliance.rules import DEFAULT_CONFIG; print({k: DEFAULT_CONFIG[k] for k in ('highRiskThreshold','mediumRiskThreshold')})\"",
             "输出 {'highRiskThreshold': 70, 'mediumRiskThreshold': 45}，与文档标注一致。"],
            ["5", "按 score 样本 29/30/44/45/54/55/69/70/74/75 列表，分别套用「现行 75/55/30」与「若读取 70/45」两套阈值，标出分级会变化的样本",
             "至少 10 行对照表；明确哪些样本由 MEDIUM→HIGH、HIGH→CRITICAL。score 由 factors 决定，此处按分值套阈值评估即可，不必构造真实载荷。"],
            ["6", "grep -rn \"CRITICAL\\|HIGH\\|MEDIUM\\|risk\" backend/compliance/tests.py backend/compliance/management/commands/verify_reference.py | head -60；再查 api-contract.md 与 算法说明.md 的分数示例",
             "列出所有会因阈值变化而失配的单测断言、verify_reference 项、契约与文档示例，逐条给文件与行号。"],
            ["7", "对比两方案并写入 output/四人开发/T-C07_影响评估.md：A=让配置真正生效（改读取点 + 同步单测/文档/前端 + 回归成本）；B=判定不变、把两个键标为展示/预留键",
             "报告含四要素：①读取点核查证据 ②10 个样本新旧分级对照 ③受影响文件/用例/文档清单 ④推荐方案与理由。"],
            ["8", "git diff main -- backend/compliance/rules.py 确认为空；重跑附录 A 13 条回归；提交推送 feature/t-c07-assessment",
             "rules.py 零改动；13 条全绿；分支已推送，报告交 A 决策。"],
        ],
        dod=[
            "□ 评估报告含四要素且每项有命令输出或文件行号佐证；10 个 score 样本对照完整。",
            "□ `git diff main -- backend/compliance/rules.py` 输出为空（零业务代码改动、零判定口径变更）。",
            "□ 附录 A 13 条回归全绿；未改既有断言来迁就结论。",
            "□ 报告末尾留出「A 决策：采纳方案 ___ / 日期 ___」签署栏；C 不自行实施任何方案。",
        ],
        trouble=[
            "grep 找到疑似读取点：确认它是否在判定路径，还是测试、文档或展示层；结论写进报告而不是直接改。",
            "样本分级与文档描述不符：一律以 risk_score() 源码为准（红线：以代码为准改文档）。",
            "有人要求顺手改阈值：回复本块口径为「先评估」，请 A 决策后另开工单。",
            "报告写到 rules.py 里：撤回，报告只放 output/四人开发/，不改真源文件。",
        ],
        handoff="产出 T-C07_影响评估.md 交 A 决策；A 签署采纳方案后另开实施任务（不在本任务书 4 块范围内）。"
                "本块结论同时回填 联调问题清单.md 的 T-C07 条目。",
        artifact="output/四人开发/T-C07_影响评估.md",
    ),
    dict(
        no="B2-03", name="补齐剩余规则级单测：边界与异常输入纳入回归门禁",
        effort="1.5d", deps="无（建议 T-C07 评估结论出来后再定阈值用例）", prio="高",
        one="把本期 22 条之外的边界 / 异常输入补成可重复执行的单测，并逐条挂到 FR 编号；项数必须 > 77。",
        info=[
            ["任务编号", "B2-03（DAS-TC2-03）"],
            ["阶段 / 工作量", "P2-S2 · 1.5d（参考值，不排日历）"],
            ["依赖", "无；阈值边界用例建议等 T-C07 评估结论"],
            ["主责人", "C（后端规则 / 判定 / 阈值 / 评分）"],
            ["协作者", "A（代 QA 门禁复核）、B（接口侧配合）"],
            ["任务来源", "R01 测试覆盖剩余场景；11-29 复盘确认 C 仅 1/4 完成、B2-03 未达准出"],
            ["产物存放", "output/四人开发/T-B2-03_验证记录.md；测试代码走 feature/b2-03-tests 分支"],
            ["现状纠正", "C 自报 69/69 是 feature/C-setup 分支旧基线，已作废；统一以 main 合并后 77/77 为起点，准出 > 77"],
        ],
        inputs=[
            "本期合并后基线：test 77/77、verify_reference 36/36（11-29 统一实测，不是分支自报的 69/35）。",
            "output/四人开发/fr-trace.md（FR-001~FR-026 覆盖表）。",
            "backend/compliance/tests.py、backend/applications/tests_conflicts.py。",
            "T-C07 影响评估结论（若涉及阈值边界用例）。",
        ],
        align=[
            "开工前与 A 对齐要补的场景清单和 FR 对应关系（A 代 QA 记录门禁）。",
            "发现规则语义歧义时找 B 确认数据结构，不得自行改判定真源口径。",
        ],
        steps=[
            ["1", "docker compose exec -T backend python manage.py test compliance applications -v 1 2>&1 | tail -4",
             "记录起点 77/77，作为新增项数基准。"],
            ["2", "对照 fr-trace.md 列出未覆盖边界：空几何 / 自相交 / 超高度 / 时间倒置 / 多部件 MultiPolygon / 阈值恰好相等 / 缺 organizer 等，每条写一行测试计划",
             "每条都有 FR 编号与预期判定（PASS / WARN / BLOCK）；阈值相等场景等 T-C07 结论。"],
            ["3", "在 backend/compliance/tests.py 与 backend/applications/tests_conflicts.py 增加用例，注释写明 FR 编号",
             "新增用例全部通过；不修改既有断言来迁就新用例。"],
            ["4", "同步扩充 backend/compliance/management/commands/verify_reference.py 使新场景进入命令行验收",
             "verify_reference 项数从 36 上升且全绿。"],
            ["5", "重跑附录 A 13 条回归，把新增项数与 FR 对应关系写入 T-B2-03_验证记录.md",
             "test 项数 > 77 且全绿；13 条全绿；记录含逐条 FR 映射表。"],
        ],
        dod=[
            "□ 单测项数 > 77 且全绿；新增场景逐条对应 FR 编号；verify_reference 同步扩充。",
            "□ 完成记录含「新增项数 / FR 映射表 / 13 条回归输出摘要」三项。",
            "□ 无既有断言被弱化或删除来迁就新用例；无敏感信息入库。",
            "□ 在 feature 分支完成并走 PR Review，A 代 QA 复核签字。",
        ],
        trouble=[
            "几何构造报错：全程用 GeoJSON MultiPolygon，不要传 WKT 字符串。",
            "新用例与既有 C-01 时间冲突误撞：给每条用例安排不同日期。",
            "项数没涨：确认测试文件被 Django 发现（命名 test*.py 且在正确 app 下）。",
            "分数边界用例与 T-C07 冲突：先按现行 75/55/30 写，待 A 决策后统一调整。",
        ],
        handoff="产出新增单测 + verify_reference 扩充 + T-B2-03_验证记录.md（FR 对应表）；交 A 复核项数与 FR 表后合入，测试报告由 A 汇总回填。",
        artifact="output/四人开发/T-B2-03_验证记录.md",
    ),
    dict(
        no="B2-05", name="参考 PDF 中文文案补全：逐条核实 REFERENCE_TEXT_GAP",
        effort="0.5d", deps="无", prio="中",
        one="把标注项逐条核实：找到原文就替换并去标注，找不到就保留标注，绝不冒充参考 PDF 原文。",
        info=[
            ["任务编号", "B2-05（DAS-TC2-05）"],
            ["阶段 / 工作量", "P2-S2 · 0.5d（参考值，不排日历）"],
            ["依赖", "无（main 基线即可）"],
            ["主责人", "C（后端规则 / 判定 / 阈值 / 评分）"],
            ["协作者", "A（文案口径复核）"],
            ["任务来源", "R02 资料完整性；原岗位 BE-B（B）因涉及 rules.py 真源改由 C 主责"],
            ["产物存放", "output/四人开发/T-B2-05_文案核实表.md；分支 feature/b2-05-copy-verify"],
            ["核实标准", "只有参考 PDF 中可逐字定位的中文字符串才算原文；语义补全一律保留标注"],
            ["资料现状", "11-29 核查：参考 PDF 不在仓库、git 历史、交付包及本机；开工前须向 A 索取，未取得按「未找到」结案"],
        ],
        inputs=[
            "backend/compliance/rules.py：grep 命中 3 行（第 10 / 20 / 560 行），真正待核实的是第 20~23 行 REFERENCE_TEXT_GAP 常量中的文案项。",
            "GET /api/rules/ 的 textGap 字段（对外暴露该缺口）。",
            "参考材料《江西低空运行平台_源代码_前30页和后30页.pdf》（前 30 页 db.js / geometry.js / rules.js，后 30 页 CSS；文件名见 01_立项报告.md）。",
        ],
        align=[
            "开工前与 A 确认「核实」标准：逐字可定位才叫原文；B 的附件对象化改动不涉及本块。",
            "向 A 索取上述 PDF 原件（只读，不改动）。若 A 无法提供，或文本层缺中文（已知情况），结论统一写「未找到原文，保持语义补全标注」，不猜测、不编造；本块仍须产出核实表结案。",
        ],
        steps=[
            ["1", "grep -n \"REFERENCE_TEXT_GAP\" backend/compliance/rules.py",
             "列出 3 处命中及行号，区分文档字符串 / 常量定义 / 导出，记为待核实清单。"],
            ["2", "向 A 领取《江西低空运行平台_源代码_前30页和后30页.pdf》后，对常量中每一处语义补全文案逐条搜索对应段落；未取得 PDF 则直接按「未找到原文」处理。结论记入 T-B2-05_文案核实表.md",
             "每一项都有「已核实原文（含页码/段落）/ 未找到原文（保持语义补全）」结论；绝不冒充原文。"],
            ["3", "只对找到原文的条目替换字符串并移除该条标注；其余不动",
             "rules.py 改动最小；没有把语义补全文案伪装成原文；判定逻辑零变化。"],
            ["4", "docker compose exec -T backend python manage.py verify_reference；再 curl GET /api/rules/ 看 textGap",
             "verify_reference 36/36 全绿；textGap 与代码中剩余标注数量一致。"],
            ["5", "把核实表交 A 复核，更新 fr-trace.md 的 R02 说明",
             "A 复核签字（待签署）后合入；不改动 11 份正式文档。"],
        ],
        dod=[
            "□ 每个 textGap 项有「已核实原文 / 保持语义补全」结论；未核实项继续标注，不冒充原文。",
            "□ verify_reference 36/36 全绿；GET /api/rules/ 的 textGap 与代码剩余标注一致。",
            "□ rules.py 只改文案字符串，未触碰任何判定分支；13 条回归全绿。",
        ],
        trouble=[
            "PDF 提取不到中文：不要猜测，结论写「未找到」，保留标注。",
            "替换后 verify_reference 失败：检查是否误改了规则判定逻辑而不仅是文案。",
            "textGap 数量对不上：确认常量定义、__all__ 导出与文档字符串三处的语义不同。",
        ],
        handoff="产出 T-B2-05_文案核实表.md + 最小 rules.py 文案改动；交 A 复核后合入，不改动 11 份正式文档。",
        artifact="output/四人开发/T-B2-05_文案核实表.md",
    ),
    dict(
        no="B2-08", name="大量多边形性能：裁剪 / 相交批量场景优化",
        effort="2d", deps="建议 B2-03 先完成（有基准测试更易量化）", prio="低",
        one="用可复现的基准数据集量化 P95，再在保持判定结果一致的前提下优化热点。",
        info=[
            ["任务编号", "B2-08（DAS-TC2-08）"],
            ["阶段 / 工作量", "P2-S2 · 2d（参考值，不排日历）"],
            ["依赖", "建议 B2-03 先完成（边界单测作正确性护栏）"],
            ["主责人", "C（后端规则 / 判定 / 阈值 / 评分）"],
            ["协作者", "B（PostGIS / 索引配合）、A（基准数据归档）"],
            ["任务来源", "多边形裁剪与相交的性能缺口；R02 性能未做压测、不写性能承诺"],
            ["产物存放", "output/四人开发/T-B2-08_基准记录.md；虚构坐标数据可入库；分支 feature/b2-08-perf"],
        ],
        inputs=[
            "B2-03 的边界单测（若有）作为正确性护栏。",
            "backend/compliance/geometry.py 与 conflict.py 现有实现。",
            "容器内 GEOS / PostGIS 版本（先查版本再决定能否用新接口）。",
        ],
        align=[
            "与 A 确认基准数据集规模与存放位置（虚构坐标，不用真实敏感坐标）。",
            "与 B 对齐 PostGIS 空间索引是否可用于预处理。",
        ],
        steps=[
            ["1", "docker compose exec -T backend python -c \"import shapely; print(shapely.__version__)\"；并在容器内查 GEOS / PostGIS 版本",
             "记录版本，作为优化方案选型依据；不升级生产依赖。"],
            ["2", "构造 100 / 500 / 1000 个虚构多边形的基准数据集，各跑 20 次预审，记录 P95 到 T-B2-08_基准记录.md",
             "三档 P95 有明确数字，作为优化前基线；数据集可复现。"],
            ["3", "在 geometry.py / conflict.py 定位热点（prepared geometry / 向量化 / 空间索引预筛三选一），同数据集复测",
             "判定结果与优化前逐条一致；P95 下降可量化（给出百分比）。"],
            ["4", "docker compose exec -T backend python manage.py verify_reference && docker compose exec -T backend python manage.py test compliance applications -v 1",
             "verify_reference 36/36 与冲突单测全绿，无回退。"],
            ["5", "重跑附录 A 13 条回归并归档基准数据生成脚本",
             "13 条全绿；A 可独立重跑基准。"],
        ],
        dod=[
            "□ 给定基准数据集下 P95 下降可量化（给出优化前后百分比）；verify_reference 与冲突单测不回退。",
            "□ 优化前后判定结果逐条一致；基准数据生成脚本可复现。",
            "□ 13 条回归全绿；不写超出实测的性能承诺。",
        ],
        trouble=[
            "GEOS 版本不支持新接口：退回向量化 / 预筛方案，不 upgrade 生产依赖。",
            "结果不一致：先对齐坐标系（必须 WGS84）与几何有效性检查，再谈性能。",
            "P95 波动大：固定容器资源并检查是否有其他验收任务并行。",
        ],
        handoff="产出 T-B2-08_基准记录.md（优化前后 P95）+ 最小性能优化改动 + 基准数据脚本；交 A 复核量化结论后合入。",
        artifact="output/四人开发/T-B2-08_基准记录.md",
    ),
]


def front(doc):
    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run(PROJECT), size=18, bold=True,
                 east=HEAD_FONT, ascii_font=ASCII_HEAD, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(14)
    set_run_font(p.add_run(TITLE), size=27, bold=True,
                 east=HEAD_FONT, ascii_font=ASCII_HEAD, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    set_run_font(p.add_run("收件人：C ｜ 编制：A 队长 ｜ 4 块遗留 · 自包含 · 照着做即可"),
                 size=14, bold=True, east=HEAD_FONT, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    set_run_font(p.add_run("本任务书只整理 C 的待办，A 不代做；T-C07 仅评估、不改判定代码"),
                 size=10.5, east=BODY_FONT, color=RGBColor(0x55, 0x55, 0x55))
    for _ in range(2):
        doc.add_paragraph()
    grid(doc, [
        ["项目", "内容"],
        ["文档编号", DOC_NO],
        ["文档名称", f"{TITLE} · {DOC_NO}"],
        ["版本 / 编制日期", f"{VERSION} / {DATE}"],
        ["密级 / 状态", f"{SECRET} / 内部执行，待签署"],
        ["编制单位", UNIT],
        ["适用对象", "C（后端规则 / 判定 / 阈值 / 评分，1 人）"],
        ["基线", BASELINE],
        ["总控文件", MASTER],
    ], size=9.5, fill_first_col=True)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(10)
    set_run_font(p.add_run("— 本任务书为阶段驱动执行件，无日历排期；每块完成即勾选并回填完成记录 —"),
                 size=9, east=BODY_FONT, color=RGBColor(0x88, 0x88, 0x88))
    doc.add_page_break()


def build_task(doc, t, seq):
    h(doc, f"□ {seq}　{t['no']}｜{t['name']}", 1)
    label(doc, "一句话：", t["one"])
    grid(doc, t["info"], size=9, fill_first_col=True)

    h(doc, f"{seq}.1　开工前：先拿什么、和谁对齐", 2)
    h(doc, "先拿什么（输入）", 3)
    for i, x in enumerate(t["inputs"], 1):
        para(doc, f"{i}. {x}", size=10)
    h(doc, "何时与谁对齐", 3)
    for i, x in enumerate(t["align"], 1):
        para(doc, f"{i}. {x}", size=10)

    h(doc, f"{seq}.2　统一开工动作（所有块适用）", 2)
    grid(doc, START_STEPS, size=8.5)

    h(doc, f"{seq}.3　按步骤执行（命令 / 动作 → 预期输出）", 2)
    para(doc, "后端命令一律走 docker compose 容器；Windows 本机直接跑 manage.py 会因缺少 GDAL 失败。"
              "每步做完先核对「预期输出与判断」再进入下一步。", size=10)
    grid(doc, [["#", "命令 / 动作", "预期输出与判断"]] + t["steps"], size=8.5)

    h(doc, f"{seq}.4　完成判据（DoD，逐条可验证）", 2)
    for x in t["dod"]:
        para(doc, x, size=10)
    para(doc, "通用判据：改动在 feature 分支完成、走 PR Review；附录 A 13 条回归全绿；"
              "无敏感信息入库；完成记录回填到本块产物路径。", size=10)

    h(doc, f"{seq}.5　失败排查", 2)
    for i, x in enumerate(t["trouble"], 1):
        para(doc, f"{i}. {x}", size=10)

    h(doc, f"{seq}.6　做完交给谁（交接）", 2)
    para(doc, "· 产出：" + t["artifact"], size=10)
    para(doc, "· 交接：" + t["handoff"], size=10)

    h(doc, f"{seq}.7　完成回填（做完逐栏填写）", 2)
    grid(doc, [
        ["□ 已完成", "实际完成日期", "执行结果 / 命令输出摘要", "备注"],
        ["", "", "", ""],
    ], size=9)
    para(doc, "本人签字：________________　　日期：____________", size=10)
    para(doc, "A 复核（代 QA 门禁）：________________　　日期：____________", size=10)
    doc.add_page_break()


def main():
    doc = Document()
    sec = setup(doc)
    header_footer(sec, f"C 侧剩余任务书 · {DOC_NO}")
    front(doc)

    h(doc, "文档信息与修订记录", 1)
    grid(doc, [
        ["项目", "内容"],
        ["文档编号", DOC_NO],
        ["编制 / 审核", "A 队长 / PM（待签署）"],
        ["版本", f"{VERSION}（C 侧遗留任务驱动版）"],
        ["编制日期", DATE],
        ["密级", SECRET],
        ["适用范围", "C 侧 4 块遗留任务；不改写 11 份软件工程交付文档"],
    ], size=9.5, fill_first_col=True)
    grid(doc, [
        ["版本", "日期", "修订说明", "编制", "审核"],
        [VERSION, DATE, "11-29 集成复盘后，把 C 剩余 3 条第2批任务与 1 项自报缺陷整理为单份任务书；"
         "T-C07 按决策定为「先评估影响再定」，禁止改判定代码。", "A", "PM（待签署）"],
    ], size=9)

    h(doc, "0　任务书总览", 1)
    para(doc, "收件人 C：11-29 仓库实测确认你本轮完成 1/4（DAS-MAP-002 预检评审零代码完成、T-C04 算法说明补交），"
              "第2批 3 条仍未达准出；另发现一项由你自报的阈值缺陷 T-C07。本任务书把 4 块遗留整理成可直接开工的执行件，"
              "每块含输入、步骤、命令、DoD、失败排查、交接与勾选回填。", size=10)
    para(doc, "口径纠正：你此前自报的 test 69/69、verify_reference 35/35 是 feature/C-setup 分支旧基线，"
              "5 条队员分支合并进 main 后已统一为 test 77/77、verify_reference 36/36（11-29 二次回归 310/310）。"
              "本任务书所有项数与判据以 main 合并后基线为准。", size=10)
    para(doc, "已完成免做：DAS-MAP-002 评审、T-C04 算法说明、T-C06 边界与异常输入（10 项断言）均已交付，"
              "不重复列入本任务书。", size=10)
    para(doc, "资料缺口提示：B2-05 所需参考平台 PDF 未随仓库交付（11-29 全盘核查），C 开工前请向 A 索取；"
              "若无法取得，按「未找到原文、保持语义补全标注」结案，不得猜测或编造原文。", size=10)

    grid(doc, [
        ["顺序", "编号", "任务", "工作量", "依赖 / 优先级", "准出判据（可验证）"],
        ["1", "T-C07", "风险阈值缺陷影响评估（只评估）", "0.5d", "无 / 高，建议最先", "评估报告四要素齐全；rules.py 零改动；13 条全绿"],
        ["2", "B2-03", "补齐剩余规则级单测", "1.5d", "无 / 高", "单测 > 77 且全绿；逐条挂 FR；verify_reference 扩充"],
        ["3", "B2-05", "PDF 中文文案核实", "0.5d", "无 / 中", "每项有核实结论；未核实保留标注；不冒充原文"],
        ["4", "B2-08", "多边形裁剪 / 相交性能优化", "2d", "建议 B2-03 先完成 / 低", "P95 下降可量化；判定结果逐条一致；13 条全绿"],
    ], size=8.5)
    para(doc, "建议顺序：T-C07（结论会影响阈值边界用例）→ B2-03（建立正确性护栏）→ B2-05（文案）→ B2-08（性能优化）。"
              "每块一个 feature 分支、一份完成记录，做完即交 A 复核。", size=10)
    doc.add_page_break()

    for i, t in enumerate(TASKS, 1):
        build_task(doc, t, i)

    h(doc, "6　红线（改代码前必读，四块通用）", 1)
    for i, x in enumerate(REDLINES, 1):
        para(doc, f"{i}. {x}", size=10)
    para(doc, "T-C07 附加红线：本块只评估不改代码。若 A 采纳「让配置生效」，须另开实施任务并重跑全部回归，"
              "不得夹带在本评估报告分支内。", size=10)

    h(doc, "7　完成回填总表", 1)
    grid(doc, [
        ["□", "编号", "任务", "完成日期", "结果摘要", "A 复核签字"],
        ["□", "T-C07", "阈值缺陷影响评估", "", "", ""],
        ["□", "B2-03", "剩余规则级单测", "", "", ""],
        ["□", "B2-05", "PDF 文案核实", "", "", ""],
        ["□", "B2-08", "多边形性能优化", "", "", ""],
    ], size=9)

    h(doc, "附录 A　13 条回归命令（每块完成前必跑）", 1)
    grid(doc, REGRESSION, size=8.5)
    para(doc, "执行顺序：B1~B4 → F1~F8 → F9（verify:approval 放最后，跑完清理残留申请并复测 B2/B3）。"
              "任一条失败不得提交完成记录。", size=10)

    h(doc, "附录 B　口径来源与证据", 1)
    grid(doc, [
        ["来源", "用途", "位置"],
        ["第2批任务清单（已定稿）", "B2-03/05/08 的原始准出判据与责任映射", "output/四人开发/第2批任务清单.md"],
        ["第2批任务卡", "三块任务的历史步骤与命令底稿", "output/四人开发/第2批任务卡/B2-03|B2-05|B2-08_C_*.docx"],
        ["C 侧进度同步", "C 自报完成项、旧基线、T-C07 缺陷来源", "output/四人开发/C_进度同步_20261128.md"],
        ["算法说明", "阈值口径警告、risk_score 硬编码行号", "output/四人开发/算法说明.md §1/§3/§9"],
        ["未完成任务分析 §6.2", "11-29 集成后逐人完成度与待跟进项", "output/四人开发/未完成任务分析.md"],
        ["test-report-本期", "统一基线 310/310 与执行顺序", "output/四人开发/test-report-本期.md"],
        ["参考材料缺口", "《江西低空运行平台_源代码_前30页和后30页.pdf》11-29 核查不在仓库/本机，需 A 提供；文件名见立项报告", "output/软件工程全套文档/content/01_立项报告.md"],
    ], size=8.5)
    para(doc, "本任务书依据 2026-11-29 仓库实测编制；口径冲突时以 main 分支代码、README.md、"
              "第2批任务清单与契约 V1.0 为准。本文件不改写 11 份已冻结的交付文档。", size=10)

    doc.save(OUT)

    # 结构自检
    d = Document(OUT)
    text = "\n".join(p.text for p in d.paragraphs) + "\n" + "\n".join(
        c.text for t in d.tables for r in t.rows for c in r.cells)
    for key in ("T-C07", "B2-03", "B2-05", "B2-08", "零业务代码改动",
                "77/77", "36/36", "310/310", "先评估", "rules.py 零改动"):
        assert key in text, f"缺少关键内容：{key}"
    assert "document/ 下参考平台 PDF" not in text, "仍残留不存在的 document/ 路径"
    assert "江西低空运行平台_源代码_前30页和后30页.pdf" in text, "缺少参考材料准确文件名"
    assert len(d.tables) >= 23, f"表格数异常：{len(d.tables)}"
    print(f"生成成功：{OUT.name}")
    print(f"段落 {len(d.paragraphs)} / 表格 {len(d.tables)} / 关键内容校验通过")


if __name__ == "__main__":
    main()
