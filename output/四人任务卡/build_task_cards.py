# -*- coding: utf-8 -*-
"""生成 4 份「可直接照做」的开发任务卡 docx + 1 页索引看板。

复用 output/软件开发文档/build_docx.py 的字体与底纹实现，版式对齐
output/软件工程全套文档/ 下的正式报告（封面 / 文档信息 / 修订记录 / 页眉页脚）。

用法：python build_task_cards.py
产物：output/四人任务卡/ 下 5 份 docx（不改动 11 份交付文档与 V1.1 总控）
"""
import os
import sys

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "软件开发文档"))
from build_docx import (  # noqa: E402
    BODY_FONT, HEAD_FONT, ASCII_FONT, ASCII_HEAD, ACCENT, HEADER_FILL,
    CODE_FILL, set_run_font, style_font, shading, para_shading, add_field,
    add_body_paragraph, add_code_block,
)

PROJECT = "城市无人机飞行表演空域管理系统"
UNIT = "城市无人机飞行表演空域管理系统项目组"
VERSION = "V1.1"
DATE = "2026-11-24"
SECRET = "内部公开"
MASTER = "output/四人开发任务书_20261120.md（V1.1 阶段驱动版，总控，不随本卡分发）"


# ---------------------------------------------------------------- 通用渲染

def setup(doc, landscape=False):
    sec = doc.sections[0]
    if landscape:
        sec.page_width, sec.page_height = Cm(29.7), Cm(21)
        sec.left_margin = sec.right_margin = Cm(1.5)
        sec.top_margin = Cm(1.4)
        sec.bottom_margin = Cm(1.2)
    else:
        sec.page_width, sec.page_height = Cm(21), Cm(29.7)
        sec.left_margin, sec.right_margin = Cm(2.4), Cm(2.2)
        sec.top_margin, sec.bottom_margin = Cm(2.2), Cm(2.0)
    sec.header_distance = Cm(1.0)
    sec.footer_distance = Cm(1.0)
    sec.different_first_page_header_footer = True
    normal = doc.styles["Normal"]
    style_font(normal, 10.5, BODY_FONT, ASCII_FONT)
    normal.paragraph_format.line_spacing = 1.32
    normal.paragraph_format.space_after = Pt(4)
    for lvl, size in ((1, 15), (2, 12.5), (3, 11.5), (4, 11)):
        st = doc.styles[f"Heading {lvl}"]
        style_font(st, size, HEAD_FONT, ASCII_HEAD, bold=True,
                   color=ACCENT if lvl <= 2 else None)
        st.paragraph_format.space_before = Pt(12 if lvl == 1 else 9 if lvl == 2 else 7)
        st.paragraph_format.space_after = Pt(5)
        st.paragraph_format.keep_with_next = True
        st.paragraph_format.first_line_indent = Pt(0)
    return sec


def header_footer(sec, text):
    hp = sec.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    set_run_font(hp.add_run(f"{PROJECT} · {text}"), size=8.5,
                 east=BODY_FONT, color=RGBColor(0x66, 0x66, 0x66))
    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(fp.add_run("内部执行件 · 第 "), size=8.5, east=BODY_FONT)
    add_field(fp, "PAGE", "1")
    set_run_font(fp.add_run(" 页 / 共 "), size=8.5, east=BODY_FONT)
    add_field(fp, "NUMPAGES", "1")
    set_run_font(fp.add_run(" 页"), size=8.5, east=BODY_FONT)


def h(doc, text, level=1):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.add_run(text)
    return p


def para(doc, text, *, indent=False, size=10.5, bold=False):
    return add_body_paragraph(doc, text, indent=indent, size=size)


def label(doc, name, text, size=10.5):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.3
    set_run_font(p.add_run(name), size=size, bold=True, east=HEAD_FONT)
    set_run_font(p.add_run(text), size=size, east=BODY_FONT)
    return p


def grid(doc, rows, *, header=True, widths=None, size=9, fill_first_col=False):
    ncols = max(len(r) for r in rows)
    t = doc.add_table(rows=len(rows), cols=ncols)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = True
    if widths:
        for j, w in enumerate(widths):
            t.columns[j].width = Cm(w)
    for i, row in enumerate(rows):
        for j in range(ncols):
            cell = t.cell(i, j)
            p = cell.paragraphs[0]
            p.text = ""
            pf = p.paragraph_format
            pf.line_spacing = 1.0 if size <= 8 else 1.12
            pf.space_after = Pt(1)
            pf.space_before = Pt(1)
            pf.first_line_indent = Pt(0)
            is_head = header and i == 0
            set_run_font(p.add_run(str(row[j]) if j < len(row) else ""),
                         size=size, bold=is_head or (fill_first_col and j == 0),
                         east=HEAD_FONT if is_head or (fill_first_col and j == 0) else BODY_FONT)
            if is_head:
                shading(cell._tc, HEADER_FILL)
        if header and i == 0:
            trPr = t.rows[0]._tr.get_or_add_trPr()
            th = OxmlElement("w:tblHeader")
            th.set(qn("w:val"), "true")
            trPr.append(th)
    doc.add_paragraph().paragraph_format.space_after = Pt(1)
    return t


def code(doc, lines):
    add_code_block(doc, lines)


def cover(doc, role, meta):
    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run(PROJECT), size=18, bold=True,
                 east=HEAD_FONT, ascii_font=ASCII_HEAD, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(14)
    set_run_font(p.add_run("4 人开发任务卡"), size=27, bold=True,
                 east=HEAD_FONT, ascii_font=ASCII_HEAD, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    set_run_font(p.add_run(f"{role['code']} · {role['name']}｜{role['duty']}"),
                 size=14, bold=True, east=HEAD_FONT, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    set_run_font(p.add_run("自包含执行件 · 无需阅读其他文件即可开工"), size=10.5,
                 east=BODY_FONT, color=RGBColor(0x55, 0x55, 0x55))
    for _ in range(2):
        doc.add_paragraph()
    info = [
        ["项目", "内容"],
        ["文档编号", meta["doc_no"]],
        ["文档名称", f"4 人开发任务卡 · {role['code']} {role['name']}"],
        ["版本 / 编制日期", f"{VERSION} / {DATE}"],
        ["密级 / 状态", f"{SECRET} / 内部执行，待签署"],
        ["编制单位", UNIT],
        ["适用对象", f"{role['code']} {role['name']}（1 人）"],
        ["依据", "README.md、_事实基线.md、V1.1 四人开发任务书"],
        ["总控文件", MASTER],
    ]
    grid(doc, info, size=9.5, fill_first_col=True)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(10)
    set_run_font(p.add_run("— 本卡为阶段驱动执行件，无日历排期；闸门通过才进入下一阶段 —"),
                 size=9, east=BODY_FONT, color=RGBColor(0x88, 0x88, 0x88))
    doc.add_page_break()


def control_page(doc, meta):
    h(doc, "文档信息与修订记录", 1)
    grid(doc, [
        ["项目", "内容"],
        ["文档编号", meta["doc_no"]],
        ["编制 / 审核", f"{meta['author']} / PM（待签署）"],
        ["版本", f"{VERSION}（阶段驱动版，替换 V1.0 的 5 天固定工期版）"],
        ["编制日期", DATE],
        ["密级", SECRET],
        ["适用范围", "本期内部开发执行；不入库、不并入 11 份软件工程交付文档"],
    ], size=9.5, fill_first_col=True)
    grid(doc, [
        ["版本", "日期", "修订说明", "编制", "审核"],
        [VERSION, DATE,
         "按「4 人分工」四项确认口径拆分为 4 份自包含任务卡；采用新手级逐步说明，"
         "逐块标注输入 / 产出 / 对齐点与勾选回填位；工期改为阶段 + 准出闸门。",
         meta["author"], "PM（待签署）"],
    ], size=9)
    para(doc, "使用说明：本卡每个任务块标题前的 □ 为勾选位；做完请填写块末的"
              "「实际完成日期 / 执行结果 / 备注」三栏，并在第 8 节总表同步勾选。"
              "任何命令报错先查第 7 节「常见报错速查」，仍无法解决记入"
              " `output/四人开发/联调问题清单.md` 并在阶段对齐会提出。", indent=False, size=10)
    doc.add_page_break()


# ---------------------------------------------------------------- 公共内容

ENV_STEPS = [
    ["1", "确认 Docker Desktop 已启动（托盘鲸鱼图标为 Running）",
     "后续所有 docker 命令才不会报 cannot connect to the Docker daemon"],
    ["2", "在你 clone 的项目根目录执行：git switch main && git pull --rebase origin main",
     "Already up to date，或列出拉取到的新提交；先同步再建自己的分支"],
    ["3", "git switch -c feature/<你的代号>-简述（如 feature/B-r04-admin）",
     "Switched to a new branch；禁止直接在 main 上改"],
    ["4", "docker compose up -d",
     "drone_postgis 与 drone_backend 两个容器 Started；首次构建镜像需数分钟"],
    ["5", "docker compose exec -T backend python manage.py migrate --check",
     "无输出、退出码 0 表示迁移已齐；若提示有未应用迁移，先跑 migrate"],
    ["6", "docker compose exec -T backend python manage.py seed_demo",
     "导入 3 个空域 + 3 个禁飞区 + 4 个演示账号，无 Traceback"],
    ["7", "docker compose exec -T backend python manage.py seed_reference",
     "导入规则 / 地形 / 材料 / 六级空域 / 通知；默认不生成申请单，避免干扰冲突验收"],
    ["8", "cd frontend && npm install && npm run dev",
     "终端出现 Local: http://127.0.0.1:5173/；D 必做，其余人需要看页面时也照做"],
    ["9", "浏览器打开 http://127.0.0.1:5173/ ，用 reviewer01 / rev123456 登录",
     "进入「运行概览」，顶栏可见四个导航；不要用 file:// 直接打开 index.html"],
    ["10", "（可选）cp frontend/.env.example frontend/.env.local",
     "不填高德 Key 会自动降级为无底图画板，绘制→提交→回读链路仍可用"],
]

ACCOUNTS = [
    ["账号", "密码", "角色", "什么时候用"],
    ["applicant01", "app123456", "申请者（个人）", "测申请草稿、提交、只读越权"],
    ["org01", "org123456", "申请者（单位）", "测第二类申请者数据隔离"],
    ["reviewer01", "rev123456", "审核人员", "日常登录、区域登记写入、四种审核决定"],
    ["admin01", "adm123456", "管理员", "Django 后台、全量日志、规则配置"],
]

ENTRIES = [
    ["入口", "地址 / 参数", "备注"],
    ["前端", "http://127.0.0.1:5173/", "必须走 Vite dev server"],
    ["Django 后台", "http://localhost:8000/admin/", "admin01 登录"],
    ["API 根", "http://localhost:8000/api/", "除登录/刷新外需 Bearer token"],
    ["数据库", "localhost:5432 / work_db / gaussdb / dev_pass", "DBeaver 可选，不作为准出条件"],
]

REDLINES = [
    "全库 WGS84（EPSG:4326）；高德取点先经 `src/geo/coord.js` 的 `gcj02ToWgs84()` 转换再提交；`USE_TZ=True`，UTC 存储、展示层转本地时区。",
    "状态只能经 `applications.services.transition.transition()` 变更，禁止 `queryset.update(status=...)`；提交 / 审核必须在 `transaction.atomic()` + `pg_advisory_xact_lock` 内。",
    "合规判定唯一真源是 `backend/compliance/rules.py`；旧 `applications/services/precheck.py` 的 `run()` 已退出主流程，不要复活，也不要新增第二套判定入口。",
    "`POST /api/precheck/`、`GET .../precheck/`、`GET .../conflicts/` 均为纯读，不落库、不改状态；提交时服务端会重跑一次。",
    "四视图面板 id 由 `frontend/src/main.js` 的 `PANEL_IDS` 显式映射（区域登记是 `areaPanel` 单数），不得改回 `${view}Panel` 拼接；`toast(message, ms)` 第二参是毫秒数。",
    "模型改动必须同步提交 `*/migrations/*.py`；`frontend/.env.local` 与任何有效 Key 不入库；`start-*.bat` 保持纯 ASCII + CRLF；`output/` 不入库。",
    "参考 PDF 中文文案缺口以 `REFERENCE_TEXT_GAP` 与 `/api/rules/` 的 `textGap` 标注，不冒充原文；本期不修改 `output/软件工程全套文档/` 下任何文件。",
    "演示坐标一律虚构；指挥中心只画经纬度网格，不含底图 / 国界 / 行政区划，不是地图产品；不采集个人信息。",
]

ERRORS = [
    ["现象", "原因", "处理"],
    ["manage.py 报找不到 GDAL / GEOS", "在 Windows 本机直接跑了后端命令",
     "一律改走 `docker compose exec -T backend python manage.py ...`"],
    ["前端无样式、登录按钮无响应", "用 file:// 双击打开了 index.html",
     "关闭该页，改在 frontend 目录执行 `npm run dev`"],
    ["bat 报 'ho' is not recognized", "start-*.bat 被转成 LF 或含非 ASCII",
     "`git checkout -- start-db.bat start-frontend.bat`，或重新 clone（.gitattributes 会强制 CRLF）"],
    ["! [rejected] (fetch first)", "本地落后于远端 main",
     "先 `git pull --rebase origin main` 再 push；绝不对 main 强推"],
    ["Repository not found / clone 403", "未被邀请为私有仓库 Collaborator",
     "让仓库所有者在 Settings → Collaborators 发邀请并给 Write"],
    ["地图一片空白", "未配置高德 Key 或加载失败",
     "正常降级为无底图坐标画板，绘制→提交→回读照常可用，不是故障"],
    ["USERKEY_PLAT_NOMATCH", "高德 Key 类型选错（选成了 Web 服务）",
     "必须申请「Web 端 JS API」Key，且与 32 位 jscode 配对，只存 .env.local"],
    ["提交申请返回 409", "命中阻断级冲突（如 C-01 禁飞区）",
     "正常行为；读响应 `detail` 里的 C-xx 明细，申请保持草稿且不生成受理编号"],
    ["两个面板叠在一起显示", "`PANEL_IDS` 被改成字符串拼接",
     "改回显式映射，注意 `areas → areaPanel`（单数），并跑 `npm run verify:console`"],
    ["区域登记面板找不到", "拼成了 areasPanel",
     "历史 id 是 `areaPanel`，见 `frontend/src/main.js`"],
    ["401 后请求仍失败", "refresh 换 access 失败或过期",
     "重新走 `POST /api/auth/token/` 登录；前端拦截器只自动重试一次"],
]

GATES = [
    ["闸门", "阶段", "准出条件（全部满足才算过）", "谁来判"],
    ["G1", "S1 基线", "4 人环境全通；227 项基线结果有记录；契约 URL 数与 urls.py 一致；模型核对表 12 实体齐全", "A"],
    ["G2", "S2 补齐", "单测 ≥40 项且全绿；R04 整改完成；契约 V0.9 无 TODO；前端边界用例并入", "A + C"],
    ["G3", "S3 联调", "一条申请走完草稿→批复；409 阻断与四种审核决定均有响应与留痕；问题清单每条有责任人", "A"],
    ["G4", "S4 修复", "3 条分支 Review 完毕；问题清单关闭；内部文档定稿且与代码数值一致", "A"],
    ["G5", "S5 交付", "12 条验收命令全绿；交付包 SHA256 可核；演示完成；后续批次清单出具", "A"],
]

ALL_CHECKS = [
    ["#", "全量验收命令（改动后应全绿）", "基线项数", "主跑"],
    ["1", "docker compose exec backend python manage.py test compliance applications -v 1", "35 → ≥40", "C"],
    ["2", "... manage.py verify_demo", "14", "B"],
    ["3", "... manage.py verify_api", "20", "B"],
    ["4", "... manage.py verify_reference", "35", "C"],
    ["5", "cd frontend && npm test", "33 → 增加", "D"],
    ["6", "npm run verify:flow（内存后端，不写库）", "20", "D"],
    ["7", "npm run verify:ui", "18", "D"],
    ["8", "npm run verify:closure", "32", "D"],
    ["9", "npm run verify:boot（Edge headless）", "8", "D"],
    ["10", "npm run verify:console（CONSOLE_SHOTS=0 可关截图）", "12", "D"],
    ["11", "npm run build", "—", "D"],
    ["12", "python manage.py migrate --check", "—", "A"],
]

GLOSSARY = [
    ["术语", "含义（本卡口径）"],
    ["WGS84 / EPSG:4326", "全库统一坐标系；几何字段、GeoJSON 都用它"],
    ["GCJ-02", "高德地图取点坐标系；前端转成 WGS84 后才发给后端"],
    ["C-01 ~ C-08", "空间冲突检测规则，实现在 `applications/services/conflict.py`，分 blocking / warning"],
    ["CMP-*", "合规规则引擎判定项（空域 / 高度 / 时限 / 规模 / 材料 / 机型），真源 `compliance/rules.py`"],
    ["FR-001 ~ FR-026", "本项目功能需求编号，共 26 条，见 `content/02_软件需求规格说明书.md`"],
    ["M01 ~ M10", "模块编号，见 `_事实基线.md` 第 3 节模块责任矩阵"],
    ["R01 / R04 / R05", "遗留风险：规则级单测待补 / 后台 OSM 底图不合规 / 生产化未实施"],
    ["transition()", "唯一允许改申请状态的入口，配合事务与 advisory lock"],
    ["PANEL_IDS", "前端四视图面板 id 显式映射表，不能用字符串拼接"],
    ["DoD", "完成判据（Definition of Done），没达到就不算这块做完"],
    ["闸门 G1~G5", "阶段准出检查点；不固定工期下用它代替日历"],
]


def B(bid, stage, effort, dep, title, inp, align, what, cmds, trouble, handoff, dod, shots="—"):
    return dict(id=bid, stage=stage, effort=effort, dep=dep, title=title, inp=inp,
                align=align, what=what, cmds=cmds, trouble=trouble,
                handoff=handoff, dod=dod, shots=shots)


# ---------------------------------------------------------------- A 队长

A = dict(
    code="A", name="队长", duty="架构 / 集成 / 文档 / 门禁", doc_no="DAS-TC-A", author="PM",
    oneline="你不写业务代码，负责把大家的产出对齐、卡质量、出内部文档和交付包。",
    own=["output/四人开发/ 下全部内部文档", "api-contract.md（接口契约）",
         "fr-trace.md（需求追踪）", "联调问题清单.md", "test-report-本期.md",
         "第2批任务清单.md", "docker-compose.yml / backend/.env.example（仅 P1，自己的分支）"],
    notown=["accounts/ airspace/ applications/ audit/ 的业务代码（B）",
            "compliance/ 与 conflict.py（C）", "frontend/src/ 与 tests/（D）",
            "output/软件工程全套文档/ 下任何文件（本期零改动）"],
    checks=[
        ["python manage.py migrate --check", "退出码 0，无待应用迁移", "A"],
        ["汇总 B/C/D 的 11 条验收输出", "12 条命令全绿、数值一致", "A"],
        ["npm run build（D 执行，A 收结果）", "构建成功，体积记录一致", "A + D"],
    ],
    blocks=[
        B("T-A01", "S1", "0.5d", "无", "启动与基线冻结",
          "无；需 4 人各自确认 Docker Desktop 已启动、已 clone 仓库",
          "阶段开始 15 min 对齐会，A 主持，4 人全部参加",
          "讲清 P0/P1/不做三档、四人边界、8 条技术红线；建立本期内部文档目录与阶段计划。",
          [("mkdir -p output/四人开发", "目录建成，可用 `ls output/四人开发` 看到空目录"),
           ("docker compose up -d", "两个容器 Started，后端 /api/ 返回 200"),
           ("docker compose exec -T backend python manage.py migrate --check", "无输出、退出码 0"),
           ("把 README「验收命令」12 条抄进 output/四人开发/00_阶段计划与红线.md",
            "文件含 S1~S5、G1~G5、红线 8 条，且不出现任何日历日期")],
          ["若容器起不来：先 `docker compose ps -a` 看状态，再 `docker compose logs backend` 找报错",
           "若有人登录不了：确认 seed_demo 已跑、5173 与 8000 端口未被占用"],
          "产出 00_阶段计划与红线.md，4 人共用；对齐会纪要追加在同文件末尾",
          "4 人都能用 reviewer01 登录 5173、后端 /api/ 返回 200、纪要有分支名与红线 8 条"),
        B("T-A02", "S1", "0.5d", "T-A01", "接口契约骨架",
          "T-A01 的阶段计划；`backend/airshow/urls.py` 与 README「REST 接口」表",
          "不需要等 B/C，先建骨架；S2 开始时把 TODO 分派给 B、C",
          "建立 api-contract.md，逐条登记 method / path / 权限 / 成功码 / 错误码，入出参先留 TODO。",
          [("打开 backend/airshow/urls.py，数出 3 个 auth + 5 个 APIView + 8 个 router 注册",
            "数得 3 / 5 / 8，与 README 端点表约 30 条对应"),
           ("在 output/四人开发/api-contract.md 建表：method｜path｜权限｜成功码｜错误码｜入参｜出参",
            "每个端点一行，入参 / 出参列写 TODO(B) 或 TODO(C)")],
          ["若发现 README 与 urls.py 条数不一致：以 urls.py 为准，差异记入契约变更记录.md",
           "不要自己补业务字段，留给 B/C 填，避免与代码脱节"],
          "产出 api-contract.md 骨架，S2 对齐会发给 B（M01/02/03/07）与 C（M04/05/06/08/09）",
          "URL 数量与 urls.py 注册数一致，无虚构端点"),
        B("T-A03", "S2", "0.5d", "T-A02", "需求追踪矩阵",
          "content/02_软件需求规格说明书.md 第 3.1 节、content/05_详细设计说明书.md",
          "S2 期间与 B 的模型核对表（T-B01）交叉核对一次",
          "逐条填 FR 编号 → 模块 M0x → 代码落点 → 验证命令 → 状态，找出无验证命令覆盖的需求。",
          [("读 content/02_软件需求规格说明书.md 的 3.1 功能需求清单",
            "确认是 FR-001~FR-026 共 26 条，不是原表的 FR-01~FR-38"),
           ("在 output/四人开发/fr-trace.md 建 26 行表并逐条填列",
            "26 行齐全，状态列只有「已覆盖 / 待补 / 范围外」三种值"),
           ("把「待补」行按 M 模块分给 B / C / D",
            "每条待补项有责任人和补测方式")],
          ["若某 FR 在代码里找不到落点：先问对应模块负责人，不要直接标「未实现」",
           "不要改动 02 号需求规格说明书本身，只写内部追踪表"],
          "产出 fr-trace.md；待补项清单在 S2 对齐会交给 B/C/D",
          "26 条全覆盖，无「无主」待补项"),
        B("T-A04", "S2", "0.5d", "T-B04、T-C02", "契约评审 V0.9",
          "B 填好的 M01/02/03/07 入出参（T-B04）、C 的真源对照表（T-C02）",
          "S2 结束前与 B 逐条过状态码；C 只在 CMP 相关段落参与",
          "并入 B/C 的入出参，统一状态码口径，形成契约 V0.9。",
          [("逐条核对 200 / 201 / 400 / 401 / 403 / 404 / 409 的语义",
            "409 明确覆盖：阻断级冲突、非法状态迁移、重复审核"),
           ("用 curl 提交一条命中禁飞区的申请，确认响应体 detail 结构",
            "返回 409 且 detail 内含 C-01 等判定明细"),
           ("把契约与 README 端点表的差异记入 output/四人开发/契约变更记录.md",
            "差异条目有「以代码为准」结论，不直接改 README")],
          ["若 B/C 还没交：先评审已交部分，把缺口列为 G2 阻塞项，不要空等",
           "本期不改 README 也不改交付文档，避免触发 7 人口径变化"],
          "产出 api-contract.md V0.9 与契约变更记录.md，作为 G2 检查材料",
          "每条端点四要素齐全、无 TODO"),
        B("T-A05", "S3", "1d", "G2", "全链路联调指挥",
          "G2 通过；B/C/D 各自完成 S3 前置块",
          "S3 中点，A 召集 B/C/D 一起跑，逐站确认",
          "拉通「真页面 → 真接口 → 真算法 → 真库」，记录每个失败点。",
          [("按登录→草稿→预检→409 阻断→提交→四种审核→日志的时序组织 4 人各跑一段",
            "每站都有响应体或数据库状态记录"),
           ("失败点写入 output/四人开发/联调问题清单.md（BUG-01…）",
            "每条含现象、复现步骤、责任人、状态、修复分支")],
          ["若某站卡住超过半小时：记为 BUG 并让被阻塞者转做无依赖块，不空等",
           "不要把「跑不通」写成「已完成」，闸门 G3 会复核"],
          "产出联调问题清单.md，责任人当场认领；G3 由 A 判定",
          "一条申请走完全状态；问题清单无「无人认领」项"),
        B("T-A06", "S3", "0.5d", "可与 T-A05 并行（P1，可顺延）", "生产化 P1 起步",
          "自己的 feature/A-* 分支；`backend/airshow/settings.py`",
          "不与任何人联调；容量紧张时整体顺延，不影响 G3",
          "处理 R05 的一半：补 .env.example、把 SECRET_KEY 改为环境变量强校验，gunicorn 只写提案。",
          [("新建 backend/.env.example，填 SECRET_KEY / DJANGO_DEBUG / DB_* 占位符",
            "文件存在且不含任何真实密钥"),
           ("在 settings.py 把 SECRET_KEY 改为读取环境变量、生产缺值即报错",
            "DJANGO_DEBUG=1 的本地容器仍能启动，`manage.py check` 通过"),
           ("写 output/四人开发/生产化提案.md（gunicorn + nginx 方案）",
            "提案明确标注「本期不实施，列后续批次」")],
          ["若改完 check 报错：检查是否误把 DEBUG 模式的默认值也删了",
           "不要动 docker-compose.yml 的 main 分支版本，避免影响其他人环境"],
          "产出 .env.example 与生产化提案.md；仅留在 A 自己的分支",
          "`docker compose up -d` 后仍能登录、manage.py check 通过"),
        B("T-A07", "S4", "0.5d", "T-A05", "PR Review 门禁",
          "B/C/D 三条 feature 分支的 PR 与 `git diff --stat` 输出",
          "S4 开始，A 逐条评审并给出结论",
          "按 6 项红线审查所有分支，打回项须在 G4 前闭环。",
          [("git fetch --all && git log --oneline origin/feature-B-* -5",
            "能看到对应分支的提交与任务块编号（如 T-B03）"),
           ("逐条查：是否绕过 transition()、是否新增 .vue / mock、迁移是否随模型提交、"
            "是否夹带 .env.local 或 Key、PANEL_IDS 是否被改拼接、bat 编码是否变化",
            "6 项全部有明确结论，问题写成评论")],
          ["若分支互相依赖：先合并被依赖方，再评审依赖方",
           "不要直接替队员改代码，写清打回理由让其自修"],
          "产出三条 PR 的「通过 / 打回 + 理由」结论，写入联调问题清单.md",
          "3 条分支全部评审完，打回项在 G4 前闭环"),
        B("T-A08", "S4", "0.5d", "T-A07", "内部文档定稿（不重排 11 份 docx）",
          "契约 V0.9、fr-trace.md、B/C/D 的产出清单",
          "S4 结束前与 C、D 核对数值一次",
          "只定稿 output/四人开发/ 内部文档；本期不触碰 output/软件工程全套文档/。",
          [("把 api-contract.md 升为 V1.0，补齐 fr-trace.md 状态列",
            "契约无 TODO，26 条 FR 状态与实测一致"),
           ("建 test-report-本期.md 模板与第2批任务清单.md 草案",
            "模板含 12 条命令、执行人、实际完成日期、输出摘要栏"),
           ("git status 检查 output/软件工程全套文档/",
            "该目录零改动（无 modified / untracked）")],
          ["若发现 227 项数值与实测不符：只改内部记录，不改 11 份 docx",
           "不要运行 cleanup.py / build_all.py，那会重排交付文档"],
          "产出内部文档定稿；G4 由 A 判定",
          "内部文档数值自洽，交付文档目录零改动"),
        B("T-A09", "S5", "0.5d", "G4", "全量回归门禁",
          "B/C/D 交来的 11 条命令原始输出",
          "G5 前，A 汇总并判定；任一不绿退回 S4",
          "收齐 12 条验收命令结果，写进 test-report-本期.md。",
          [("逐条核对 12 条命令的输出与项数（后端 104 项 + 前端 123 项 = 227 项基线）",
            "每条全绿；C 补测后单测项数 ≥40，按实测更新内部记录"),
           ("把结果贴进 output/四人开发/test-report-本期.md",
            "报告含实际完成日期、执行人、命令输出摘要")],
          ["若某条不绿：不要放行演示，退回 S4 修复后重跑该条",
           "verify:closure / verify:ui 会自建自清记录，重复跑是安全的"],
          "产出 test-report-本期.md，作为 G5 判定依据",
          "12 条命令全绿 + npm run build 成功"),
        B("T-A10", "S5", "1d", "T-A09", "演示与交付",
          "G5 通过；4 人各自演示材料；output/团队交付/_build_delivery.py",
          "S5 结束，A 主持 30 min 演示，全员参加",
          "主持周演示，生成源码/文档交付包与 SHA256 清单，写后续批次清单。",
          [("按 A→B→C→D 顺序各演示 5-7 分钟，录屏或截图存 output/界面预览/",
            "四视图、主流程、冲突 409、四种审核决定均被覆盖"),
           ("python output/团队交付/_build_delivery.py",
            "产出源码 zip、文档 zip、接手说明、带 SHA256 的清单；先展示清单再交付"),
           ("写 output/四人开发/第2批任务清单.md",
            "每条有责任人与准出判据，含 R05 生产化与剩余单测")],
          ["若打包脚本报错：检查是否排除了 node_modules / output / .env.local，"
           "并确认保留全部 migrations 与未提交的最新代码",
           "不要把含真实高德 Key 的 .env.local 打进包"],
          "产出四类交付物与第2批任务清单.md；G5 由 A 宣布通过",
          "交付物齐全、SHA256 可核对、后续清单有主"),
    ],
)

# ---------------------------------------------------------------- B 后端接口

B_ROLE = dict(
    code="B", name="后端接口", duty="数据 / 接口 / 状态机 / 权限", doc_no="DAS-TC-B", author="BE-A",
    oneline="你决定「这条数据怎么存、怎么流转」——申请单能不能正确提交和批复。",
    own=["accounts/、airspace/（含 admin.py）", "applications/ 的 models / serializers / views / tests.py / services/transition.py",
         "audit/ 全部", "output/四人开发/模型字段核对表.md、接口冒烟记录.md"],
    notown=["applications/services/conflict.py 与 tests_conflicts.py（C）",
            "compliance/ 全部（C）", "frontend/ 全部（D）", "api-contract.md 的最终定稿（A，你只填入出参）"],
    checks=[
        ["python manage.py test compliance applications -v 1", "≥40 项全绿（含 C 的新单测）", "C 主跑，B 复核"],
        ["python manage.py verify_demo", "14 / 14", "B"],
        ["python manage.py verify_api", "20 / 20", "B"],
        ["python manage.py verify_reference", "35 / 35", "C 主跑，B 复核"],
        ["python manage.py makemigrations --check --dry-run", "No changes detected", "B"],
    ],
    blocks=[
        B("T-B01", "S1", "0.5d", "无", "环境与模型核对",
          "已 clone 的仓库；5 个业务 app 的 models.py",
          "S1 对齐会把结果与 A（fr-trace）、C（算法基线）对一次数字",
          "确认 5 个业务 app 的 models.py 完整、与迁移一致，产出模型字段核对表。",
          [("docker compose exec -T backend python manage.py makemigrations --check --dry-run",
            "输出 No changes detected；若有变更，先确认是不是别人未提交的模型改动"),
           ("逐个读 backend/{accounts,airspace,applications,compliance,audit}/models.py",
            "5 个文件都在；第 6 个目录 airshow 是配置包，没有 models.py"),
           ("对照 content/02_软件需求规格说明书.md 的 FR-001~FR-026，写模型字段核对表.md",
            "12 个核心实体 × 字段名 / 类型 / 约束 / 对应 FR 齐全")],
          ["若 makemigrations 报变更：不要急着生成，先 `git status` 看是否有人改了 models",
           "别虚构第 6 个 models.py；airshow 只放 settings / urls / fields / permissions"],
          "产出 output/四人开发/模型字段核对表.md，交给 A 填 fr-trace.md 的代码落点列",
          "12 个实体全覆盖，缺失项明确写「无」或列出待补字段"),
        B("T-B02", "S1", "0.5d", "T-B01", "接口冒烟基线",
          "T-B01 的模型核对结论；4 个演示账号",
          "S1 结束前把 34 项结果交给 A 汇总 G1",
          "跑模型层与接口层验收，并用真实 JWT 走一遍登录 → me → 列表。",
          [("docker compose exec -T backend python manage.py verify_demo",
            "14 / 14 全通过"),
           ("docker compose exec -T backend python manage.py verify_api",
            "20 / 20 全通过（事务回滚，不污染库）"),
           ('curl -s -X POST http://localhost:8000/api/auth/token/ -H "Content-Type: application/json" -d \'{"username":"applicant01","password":"app123456"}\'',
            "返回 JSON 含 access 与 refresh 两个字段"),
           ('curl -H "Authorization: Bearer <access>" -H "Accept: application/json" http://localhost:8000/api/applications/',
            "返回分页结构 count / next / previous / results")],
          ["若 token 请求 401：确认 seed_demo 已执行、账号密码无空格",
           "若返回 DRF 可浏览页面 HTML：补 `Accept: application/json` 请求头"],
          "产出 output/四人开发/接口冒烟记录.md，含 34 项结果与 3 条 curl 摘要",
          "34 项验收全绿、分页结构正确"),
        B("T-B03", "S2", "0.5d", "T-B01", "R04 后台底图合规整改",
          "backend/airspace/admin.py",
          "S2 内独立完成；改完在对齐会告诉 A 已 closure R04",
          "把 GISModelAdmin 默认 OSMWidget（不在合规白名单）改为只读或合规底图。",
          [("打开 backend/airspace/admin.py，定位 GISModelAdmin 的几何控件",
            "能看到默认使用 OSMWidget"),
           ("改为只读展示（或替换为合规底图适配器），保留列表与筛选",
            "打开 /admin/ 空域编辑页不再加载 OSM 瓦片，列表仍可筛选"),
           ("docker compose exec -T backend python manage.py test compliance applications -v 1",
            "35 / 35（C 补测前基线）全绿，未破坏既有行为")],
          ["若改后 admin 页面报字段不可编辑：这是预期（区域写入统一走前端 / API），"
           "确认列表与详情仍可查看即可",
           "不要顺手改 models.py；一旦改了必须同步 migrations"],
          "产出 admin.py 改动 + 截图存 output/界面预览/；R04 状态在联调问题清单.md 更新",
          "后台不再加载 OSM 瓦片、单测仍全绿"),
        B("T-B04", "S2", "0.5d", "T-A02、T-B01", "契约入出参 + 权限 / 状态机核对",
          "A 的 api-contract.md 骨架；backend/airshow/permissions.py；services/transition.py",
          "S2 结束前与 A 逐条过状态码（T-A04）",
          "给 M01/M02/M03/M07 端点补请求体、响应体、错误码，核对角色隔离与状态机。",
          [("在 api-contract.md 填 M01/02/03/07 段落的入参、出参、错误码",
            "覆盖 opinion 必填、非草稿不可改删、申请者只见本人"),
           ("读 transition.py 的 ALLOWED 与 Status 定义",
            "确认是 7 个状态 / 9 条迁移（以代码实测为准；旧口径 10 条已更正，不是原表说的 21 种）"),
           ("docker compose exec -T backend python manage.py check",
            "无 System check identified issues")],
          ["若契约里出现 urls.py 没有的端点：标出来交给 A，不要自己编字段",
           "不要改 conflict.py 或 compliance/，那是 C 的独占文件"],
          "产出 api-contract.md 中 M01/02/03/07 段落，交给 A 评审",
          "四模块段落无 TODO，状态数与 Status 定义一致"),
        B("T-B05", "S3", "1d", "T-B04、T-D03", "与 D 的真实草稿联调",
          "D 的前端提交链路（T-D05）；applicant01 账号；airshow/fields.py",
          "S3 与 D 同步进行，两人同时在线",
          "验证前端提交的闭合 WGS84 MultiPolygon 能被 GeometryField 接收，409 能被正确解包。",
          [("让 D 用 applicant01 从前端提交一条真实草稿，你同时看后端日志",
            "请求体 flight_area 是闭合的 MultiPolygon、坐标为 WGS84"),
           ("用命中禁飞区的坐标再提交一次，观察 POST /api/applications/{id}/submit/",
            "返回 409，detail 内含 C-01 判定明细；申请仍为 draft、application_no 为 NULL"),
           ("docker compose exec -T backend python manage.py shell -c \"from applications.models import FlightApplication; print(list(FlightApplication.objects.values('id','status','application_no')))\"",
            "阻断的那条 status=draft、application_no=None")],
          ["若返回 400 而不是 409：多半是几何没闭合或坐标系不对，让 D 检查 toApplicationPayload()",
           "若坐标系出现 GCJ-02 偏移：转换应在前端完成，后端不负责转换"],
          "产出 output/四人开发/接口冒烟记录.md 追加联调段落，含请求体片段与 409 响应",
          "提交成功一次、阻断一次，数据库状态符合预期"),
        B("T-B06", "S3", "0.5d", "T-B05", "审核四种决定与留痕",
          "reviewer01 账号；一条 submitted 状态的申请",
          "S3 与 D 的 E2E（T-D06）配合，D 从界面看结果",
          "依次走 approve / approve-with-conditions / return / reject，核对记录、通知与日志。",
          [('curl -X POST -H "Authorization: Bearer <reviewer_token>" -H "Content-Type: application/json" -d \'{"opinion":"同意"}\' http://localhost:8000/api/applications/<id>/approve/',
            "返回 200 且状态变为 approved；缺 opinion 应返回 400"),
           ("对另一条申请分别调 approve-with-conditions（带 conditions）、return、reject",
            "四种决定各成功一次，状态与 ReviewRecord.Action 对应"),
           ("对同一条申请重复 approve",
            "返回 409 非法状态迁移；不是 200"),
           ('curl -H "Authorization: Bearer <reviewer_token>" http://localhost:8000/api/operation-logs/',
            "能看到对应业务动作日志，log_action() 与中间件兜底不重复不缺失")],
          ["若某种决定 405：检查 URL 末尾斜杠与 method 是否为 POST",
           "若日志缺失：确认 audit 中间件在 INSTALLED_APPS / MIDDLEWARE 中启用"],
          "产出四种决定的响应记录，追加到接口冒烟记录.md；交给 D 核对流程记录页",
          "四种决定各一条通过记录、重复审核 409、日志齐全"),
        B("T-B07", "S4", "0.5d", "T-A05", "修 BUG + 补接口层用例",
          "A 的联调问题清单.md 中属于 B 的条目",
          "S4 开始，修完交给 A 走 PR Review（T-A07）",
          "修字段 / 状态码问题，并在 applications/tests.py 新增 3 类接口层用例。",
          [("按问题清单逐条修 B 侧缺陷，提交信息带任务块编号（如 fix: T-B07 字段名对齐）",
            "清单中 B 负责项状态改为已修复"),
           ("在 backend/applications/tests.py 新增：重复审核 409、非草稿修改/删除被拒、申请者越权 403",
            "三类用例各至少 1 条，全部断言状态码"),
           ("docker compose exec -T backend python manage.py test applications -v 1",
            "新增用例全绿")],
          ["不要动 conflict.py 或 tests_conflicts.py，C 正在那边补测",
           "若新增用例需要造几何数据，复用 seed_demo 的数据或 fixtures，别改库里已有记录"],
          "产出 tests.py 改动与修复提交，交给 A 评审",
          "新增用例全绿，未改动 C 的独占文件"),
        B("T-B08", "S4", "0.5d", "T-B07、T-A08", "契约 V1.0 与生产化影响核对",
          "A 的契约 V1.0 与 .env.example / SECRET_KEY 改动（T-A06，若已做）",
          "S4 结束前与 A 对一次",
          "确认契约定稿，且 A 的生产化改动不影响本地容器启动。",
          [("把 A 评审后的 api-contract.md 标段升为 V1.0，确认 M01/02/03/07 段落无 TODO",
            "契约四要素齐全"),
           ("docker compose exec -T backend python manage.py check",
            "无 System check identified issues；DJANGO_DEBUG=1 下仍可启动"),
           ("把契约与代码的差异汇总给 A 记入契约变更记录.md",
            "差异条目有结论，无需再改 README")],
          ["若 A 的 SECRET_KEY 强校验导致本地起不来：让 A 在 DEBUG 模式保留开发默认值",
           "本期不改 README，避免与交付文档口径冲突"],
          "产出核对结论，交给 A 归档",
          "check 通过、契约 V1.0 无 TODO"),
        B("T-B09", "S5", "0.5d", "G4", "后端门禁",
          "G4 通过；A 的回归收集通知",
          "G5 前把输出交给 A（T-A09）",
          "执行后端 4 条验收命令并贴原始输出。",
          [("docker compose exec -T backend python manage.py test compliance applications -v 1",
            "≥40 项全绿（含 C 新增的冲突单测）"),
           ("依次跑 verify_demo / verify_api / verify_reference",
            "14 / 20 / 35 全通过，后两条事务回滚不污染库")],
          ["若 verify_api 失败：先确认数据库是否被 capture:flow 留下的演示申请干扰",
           "verify_reference 依赖 seed_reference，缺数据会失败，先补种子"],
          "产出四条命令输出，贴给 A 汇总 test-report-本期.md",
          "4 条命令全绿，项数与 A 报告一致"),
        B("T-B10", "S5", "0.5d", "T-A09", "后端演示与交付配合",
          "G5 通过；A 的演示安排",
          "S5 演示环节，紧接 D 的前端演示",
          "演示后端链路，并确认交付包包含全部 migrations。",
          [("演示登录→草稿→预检→409 阻断→提交生成 FA+日期+流水→四种审核→操作日志",
            "每步有响应或库状态可展示"),
           ("git status 与交付清单核对 */migrations/*.py 是否齐全",
            "所有模型改动对应的迁移文件都在包内")],
          ["若演示数据与 seed_reference 冲突：说明默认不生成申请单的原因即可",
           "不要为演示临时改代码"],
          "产出演示记录；向 A 确认交付包完整",
          "演示完成、迁移文件齐全"),
    ],
)

# ---------------------------------------------------------------- C 后端规则

C_ROLE = dict(
    code="C", name="后端规则", duty="合规判定 / 空间 / 阈值", doc_no="DAS-TC-C", author="BE-B",
    oneline="你决定「这条申请合不合规」——判定、阈值、评分、材料清单。",
    own=["compliance/ 全部（rules.py / geometry.py / services.py / models.py / tests.py）",
         "applications/services/conflict.py", "新建 applications/tests_conflicts.py",
         "output/四人开发/算法基线.md、真源对照表.md、算法说明.md"],
    notown=["applications/models.py / views.py / serializers.py / tests.py（B）",
            "airspace/、accounts/、audit/（B）", "frontend/ 全部（D）", "api-contract.md 定稿（A）"],
    checks=[
        ["python manage.py test compliance applications -v 1", "≥40 项全绿（含你新增 ≥5 条）", "C"],
        ["python manage.py verify_reference", "35 / 35", "C"],
        ["python manage.py verify_demo", "14 / 14（含 C-01 / C-06 / C-08 场景）", "B 主跑，C 复核"],
    ],
    blocks=[
        B("T-C01", "S1", "0.5d", "无", "PostGIS 与算法基线",
          "运行中的 PostGIS；airspace/models.py 的几何字段",
          "S1 对齐会把 35 项基线与 B 的模型核对表、A 的 fr-trace 对一次数字",
          "验证空间查询可用，记录 35 项单测基线与 C-01~C-08 / CMP-* 清单。",
          [("docker compose exec -T backend python manage.py shell -c \"from airspace.models import NoFlyZone; from django.contrib.gis.geos import GEOSGeometry; poly=GEOSGeometry('POLYGON((120.14 30.24,120.16 30.24,120.16 30.26,120.14 30.26,120.14 30.24))', srid=4326); print(NoFlyZone.objects.filter(area__intersects=poly).count())\"",
            "打印一个数字（0 也正常，说明查询链路通），无 GDAL / GEOS 报错"),
           ("docker compose exec -T backend python manage.py test compliance applications -v 1",
            "35 / 35 全绿，记下项数作为基线"),
           ("写 output/四人开发/算法基线.md：C-01~C-08 的 code / level / 触发条件 / 输出格式 + CMP-* 清单",
            "每条规则一行，level 只有 blocking 或 warning")],
          ["若 shell 命令报 GEOSException：确认坐标环闭合（首尾点相同）且 srid=4326",
           "若 35 项基线就失败：先修环境，不要进 S2"],
          "产出算法基线.md，交给 A 汇总 G1",
          "空间查询可执行、35 项基线有记录"),
        B("T-C02", "S1", "0.5d", "T-C01", "判定唯一真源核对",
          "compliance/rules.py、geometry.py、services.py；/api/rules/ 响应",
          "S1 结束前把结论交给 A（T-A04 契约评审需要）",
          "确认判定只走 rules.py，旧 precheck.run() 已退出主流程，运行时配置覆盖链正常。",
          [("读 compliance/rules.py 的 RULE_CATALOG / DEFAULT_CONFIG / REFERENCE_TEXT_GAP",
            "阈值与 README「规则引擎要点」一致"),
           ("确认 applications/services/precheck.py 的 run() 没有被任何视图调用",
            "grep 结果为空或仅有定义与注释"),
           ('curl -H "Authorization: Bearer <token>" http://localhost:8000/api/rules/',
            "返回含 RULE_CATALOG、DEFAULT_CONFIG 与 textGap 字段")],
          ["若发现两处都在跑判定：立刻记入联调问题清单.md 并告知 A，不要自行删代码",
           "中文文案缺口必须保留 REFERENCE_TEXT_GAP 标注，不冒充原文"],
          "产出 output/四人开发/真源对照表.md，明确写「判定只走 rules.py」",
          "无第二套判定入口，/api/rules/ 有 textGap"),
        B("T-C03", "S2", "1d", "T-C01", "R01 单测补齐（本期最硬的产出）",
          "算法基线.md；conflict.py 的 check_conflicts() 签名",
          "S2 内独立完成；完成后在对齐会告诉 B「可以联调了」",
          "为 C-02、C-03、C-04、C-05、C-07 各写至少 1 个规则级场景。",
          [("新建 backend/applications/tests_conflicts.py（不要动 B 的 tests.py）",
            "文件名以 test 开头，Django discovery 能发现"),
           ("构造 5 个场景：时空双重叠→C-02 blocking；仅时段→C-03 warning；"
            "仅空间→C-04 warning；超出可飞空域→C-05 blocking；缓冲区接近→C-07 warning",
            "每个场景断言返回的 code 与 level"),
           ("docker compose exec -T backend python manage.py test compliance applications -v 1",
            "项数由 35 升至 ≥40，且全绿")],
          ["若几何构造报 GEOSException：检查顶点环是否闭合、坐标是否在演示空域范围内",
           "若与 B 的 tests.py 冲突：坚持用独立文件，别合并",
           "单测不要依赖真实库里已有的申请单；用 setUp 自己造数据"],
          "产出 tests_conflicts.py，交给 A 汇总 G2；并在对齐会通知 B / D 可进 S3",
          "≥40 项全绿、5 条规则各有断言、不依赖脏数据"),
        B("T-C04", "S2", "0.5d", "T-C02", "A10 等价算法说明（120 m / AGL）",
          "compliance/rules.py 的 DEFAULT_CONFIG 与 CMP-ALT-* 实现",
          "S2 结束前交给 A 更新契约文档；演示时由 C 讲解",
          "写清真高 / AGL 换算与 120 m VLOS 上限取严逻辑、风险评分、材料条件、法定时限。",
          [("写 output/四人开发/算法说明.md，逐项抄 DEFAULT_CONFIG 阈值并标注来源行",
            "阈值与代码逐项一致：timeSlotMinutes 15、legalLeadHours 24、maxFormationCount 1500 等"),
           ("附 2 个 POST /api/precheck/ 的真实载荷与响应片段",
            "示例可直接 curl 复现，含评分环与 M01~M09 材料清单"),
           ("在文档末尾标注 REFERENCE_TEXT_GAP 与已覆盖 / 未覆盖规则",
            "明确不冒充参考 PDF 原文")],
          ["若阈值与代码不一致：以代码为准改文档，不要改代码去迁就文档",
           "中文展示文案按语义补全即可，必须带缺口标注"],
          "产出算法说明.md，交给 A；G2 检查项之一",
          "阈值一致、示例可复现、缺口已标注"),
        B("T-C05", "S3", "1d", "T-C03、T-B05", "与 B 的判定集成联调",
          "B 的提交链路（T-B05）；conflict.py 的 ConflictItem 结构；compliance/services.py",
          "S3 与 B、D 同时在线；A 在联调问题清单记录",
          "核对冲突输出与规则归一化不冲突，验证阻断不落库、提示级写快照、提交时重跑预审。",
          [("核对 check_conflicts() 返回的 code / level / reason 与 services.py 归一化字段",
            "无重复判定入口，字段命名一致"),
           ("用阻断级坐标走 submit，随后查库",
            "409、不落库、application_no 仍为 NULL"),
           ("用提示级坐标走 submit，再读 conflict_snapshot 与 precheck_json",
            "允许提交，快照与重跑后的预审 JSON 均已写入")],
          ["若前端显示的级别与后端不一致：找 D 核 normalizePrecheck()，不要改后端去将就",
           "若阻断级仍生成了编号：检查是否绕过 transition()，立即告知 B"],
          "产出三种情形（通过 / 提示 / 阻断）的响应与库状态记录，交给 A 汇总 G3",
          "三情形各有记录，阻断不落库"),
        B("T-C06", "S3", "0.5d", "可与 T-C05 并行", "边界与异常输入",
          "backend/compliance/tests.py",
          "S3 内独立完成；结果并入 G3",
          "补空几何、非法坐标、自交多边形、时区边界等材料缺失用例，确保不出现 500。",
          [("在 compliance/tests.py 补边界用例：空几何、非法经纬度、自交、顶点不足、"
            "超长时间窗、UTC/本地边界、材料缺失、formationCount>1500",
            "每类至少 1 条断言"),
           ("docker compose exec -T backend python manage.py test compliance -v 1",
            "全部通过；接口返回 400 或明确 WARN / BLOCK，无 500"),
           ("docker compose exec -T backend python manage.py verify_reference",
            "仍 35 / 35")],
          ["若某输入直接抛异常 500：在规则入口加防御性校验并返回 400，别在视图层兜",
           "不要因为边界用例改动正常场景的阈值"],
          "产出 compliance/tests.py 改动，交给 A 汇总 G3",
          "边界用例全绿、verify_reference 仍 35/35"),
        B("T-C07", "S4", "0.5d", "T-A05、T-D05", "修算法 BUG + 与 D 对齐双别名",
          "A 的联调问题清单.md 中属于 C 的条目；D 的预审报告页",
          "S4 开始，与 D 同时在场核一次三处展示",
          "修 C 侧缺陷，核对 camelCase / PASS|WARN|BLOCK 与 snake_case 双别名兼容。",
          [("按清单修 C 侧缺陷，提交信息带 T-C07",
            "清单中 C 负责项状态改为已修复"),
           ("与 D 一起核对后端输出与 normalizePrecheck() / normalizeComplianceResult()",
            "预审报告页、运行概览、冲突面板三处数值一致"),
           ("docker compose exec -T backend python manage.py test compliance applications -v 1",
            "≥40 项全绿")],
          ["若 D 的归一化函数需要改：让 D 改前端，不要新增第三套后端格式",
           "不要复活 precheck.run()"],
          "产出修复提交与三处一致性截图（交 D 存 output/界面预览/）",
          "三处展示一致、无第三套格式"),
        B("T-C08", "S4", "0.5d", "T-C07", "算法说明终稿 + 性能抽查",
          "seed_reference 数据；算法说明.md 草稿",
          "S4 结束前把已覆盖 / 未覆盖结论交给 A（T-A08）",
          "观测较大多边形预检响应时间，定稿算法说明。",
          [("用 seed_reference 数据构造较大多边形调 /api/precheck/，记录响应时间",
            "只做观测记录，不做压测、不写性能承诺"),
           ("把输入输出示例、阈值表、边界行为、R02 未完成项写进算法说明.md 终稿",
            "文档与代码数值一致"),
           ("把 CMP 段落的措辞同步给 A 更新 api-contract.md",
            "契约文档无与算法说明冲突的描述")],
          ["若响应时间明显偏长：记为后续批次优化项，本期不改架构",
           "不要在文档里写「已通过性能测试」"],
          "产出算法说明.md 终稿，交给 A 归档 G4",
          "文档自洽、未完成项如实标注"),
        B("T-C09", "S5", "0.5d", "G4", "规则门禁",
          "G4 通过；A 的回归收集通知",
          "G5 前把输出交给 A（T-A09）",
          "执行规则侧验收命令，确认新增单测被发现。",
          [("docker compose exec -T backend python manage.py verify_reference",
            "35 / 35"),
           ("docker compose exec -T backend python manage.py test compliance applications -v 1",
            "输出里能看到 ≥40 项，含 tests_conflicts.py 的 5 条")],
          ["若项数没增加：确认文件名是 tests_conflicts.py（以 test 开头）且在被扫描的包内"],
          "产出两条命令输出，贴给 A 汇总",
          "全绿且新增单测可见"),
        B("T-C10", "S5", "0.5d", "T-A09", "规则演示",
          "G5 通过；A 的演示安排",
          "S5 演示环节",
          "演示独立预审与提交重跑，并说明 R02 / R03 边界。",
          [("演示 /api/precheck/ 任意载荷 → 评分环 / AGL 对照 / 材料 / 审批路径 / 时段容量",
            "界面与响应数值一致"),
           ("演示提交时服务端重跑 → 流程记录中的风险报告",
            "precheck_json 与预审报告一致")],
          ["不要说「已对接公安报备」；R03 只输出规则判定与建议",
           "参考 PDF 中文文案缺口如实说明"],
          "产出演示记录；R02 / R03 边界写入第2批任务清单.md",
          "演示完成、边界表述准确"),
    ],
)

# ---------------------------------------------------------------- D 前端

D_ROLE = dict(
    code="D", name="前端全端", duty="界面 / 交互 / 端到端回归", doc_no="DAS-TC-D", author="FE-A",
    oneline="你决定「用户点下去看到什么」——四视图、地图适配与整条流程能否跑通。",
    own=["frontend/src/（api / geo / map / views / main.js / ui.js）", "frontend/tests/、frontend/scripts/",
         "frontend/vite.config.js、package.json、frontend/README.md", ".env.local（不入库）",
         "output/四人开发/前端基线.md、前端覆盖矩阵.md、演示脚本.md"],
    notown=["backend/ 全部（B / C）", "api-contract.md 定稿（A）",
            "output/软件工程全套文档/（本期零改动）", "content/09_用户手册.md（本期不改）"],
    checks=[
        ["npm test", "33 项 → 含你新增用例后更多，全绿", "D"],
        ["npm run verify:flow", "20 / 20（内存后端，不写库）", "D"],
        ["npm run verify:ui", "18 / 18", "D"],
        ["npm run verify:closure", "32 / 32", "D"],
        ["npm run verify:boot", "8 / 8（Edge headless）", "D"],
        ["npm run verify:console", "12 / 12（CONSOLE_SHOTS=0 可关截图）", "D"],
        ["npm run build", "构建成功，记录 JS / CSS 体积", "D"],
    ],
    blocks=[
        B("T-D01", "S1", "0.5d", "无", "前端基线",
          "Node.js ≥20.19；frontend/ 工程",
          "S1 对齐会报构建体积与四视图状态",
          "装依赖、跑单测与构建、启动 dev server，确认代理配置。",
          [("cd frontend && npm install", "node_modules 就绪，无 ERESOLVE 冲突"),
           ("npm test", "33 / 33 全绿（node --test 扫描 tests/*.test.js）"),
           ("npm run build", "构建成功，终端列出模块数与 JS / CSS 体积，记下来"),
           ("npm run dev", "Local: http://127.0.0.1:5173/，/api 由 Vite 代理到 8000"),
           ("检查 vite.config.js 的 /api 与 /media 代理；git status 确认 .env.local 不被跟踪",
            "两条代理规则在；.env.local 不出现在 git status")],
          ["若 npm install 报 engine 不支持：确认 node -v ≥20.19",
           "若 /api 404：确认后端容器已起且 8000 端口未被占用"],
          "产出 output/四人开发/前端基线.md（含构建体积），交给 A 汇总 G1",
          "33 项单测通过、构建成功、四视图可切换"),
        B("T-D02", "S1", "0.5d", "T-D01", "四视图实拍与易错点核对",
          "运行中的 dev server 与后端",
          "S1 结束前把 20 项结果交给 A 汇总 G1",
          "跑浏览器回归，核对 PANEL_IDS、toast 参数与 bat 编码。",
          [("npm run verify:console", "12 / 12，四视图互斥，实拍图写入 output/界面预览/"),
           ("npm run verify:boot", "8 / 8，覆盖 file:// 兜底、自动跳转、登录后启动"),
           ("打开 frontend/src/main.js 确认 PANEL_IDS 显式映射，areas 对应 areaPanel（单数）",
            "不是 `${view}Panel` 拼接"),
           ("确认 src/ui.js 的 toast(message, ms) 第二参是毫秒、setStatus(message, kind) 第二参是 CSS 类",
            "两处调用语义正确"),
           ("检查 start-db.bat / start-frontend.bat 仍为纯 ASCII + CRLF",
            "无 chcp 65001，无中文提示")],
          ["若出现两个面板叠加：几乎一定是 PANEL_IDS 被改成拼接，改回显式映射",
           "若 bat 报 'ho' is not recognized：见第 7 节速查，重新 checkout"],
          "产出截图与易错点清单，追加到前端基线.md，交给 A",
          "20 项浏览器回归全绿、四个易错点均核对"),
        B("T-D03", "S2", "0.5d", "T-D01", "回归脚本盘点",
          "frontend/scripts/ 下 6 个验证脚本",
          "S2 与 B 的契约入参（T-B04）对齐字段命名",
          "跑全部前端回归，列出覆盖的 FR 与缺口。",
          [("依次跑 npm test / verify:flow / verify:ui / verify:closure",
            "33 / 20 / 18 / 32 全通过；verify:flow 用内存后端不写库"),
           ("写 output/四人开发/前端覆盖矩阵.md，标注每条脚本覆盖的 FR 与是否需后端",
            "103 项回归的覆盖范围与缺口清晰")],
          ["verify:ui / verify:closure 需要后端：先确认 8000 端口可用",
           "verify:closure / verify:ui 会自建自清记录，重复跑安全"],
          "产出前端覆盖矩阵.md，缺口项在 S2 对齐会交给 A 记入 fr-trace.md",
          "103 项回归全绿、覆盖矩阵完整"),
        B("T-D04", "S2", "0.5d", "T-D03", "补边界用例（纯 ES Modules）",
          "frontend/tests/ 现有 4 个 *.test.js",
          "S2 内独立完成；完成后通知 B / A 可进 S3",
          "新增 401 刷新重试、409 解包、网络错误提示、四视图互斥四类用例。",
          [("在 frontend/tests/ 新增或扩写用例，覆盖 401 refresh 重试一次、"
            "409 的 conflictFromError() 解包、网络错误/后端异常提示、四视图互斥",
            "四类各至少 1 条断言"),
           ("npm test", "项数增加且全绿"),
           ("npm run verify:console", "仍 12 / 12")],
          ["不要引入 Vue / Pinia / Element Plus；本项目是原生 ES Modules",
           "若 401 用例需要 mock fetch：沿用现有脚本的内存后端写法，别真打后端"],
          "产出测试用例改动，交给 A 汇总 G2；通知 B 可进 S3 联调",
          "新增用例全绿、verify:console 不回归"),
        B("T-D05", "S3", "1d", "T-D04、T-B04", "与 B 的提交链路联调",
          "B 在后端同步看日志；applicant01 账号",
          "S3 与 B（T-B05）同时在线，A 记录问题",
          "真实走登录→填表→画区→预检→提交，确认坐标在前端已转 WGS84。",
          [("用 applicant01 登录，走基本信息 → 画区 / 文本坐标 → 预检 → 提交",
            "两种录入方式各成功一次；有 Key 与无 Key 降级模式各试一次"),
           ("打开 DevTools Network 看 POST /api/applications/ 的 flight_area",
            "是闭合的 WGS84 MultiPolygon，不是 GCJ-02 坐标"),
           ("读 src/geo/coord.js 的 gcj02ToWgs84() 与 src/geo/geometry.js 的 toApplicationPayload()",
            "内部用未闭合顶点环，只有生成请求体时才闭合")],
          ["若后端返回 400：先查几何是否闭合，再查坐标是否误传 GCJ-02（转换应在前端完成）",
           "若无底图模式画不出：确认降级适配器已清理高德容器，见 src/map/amap.js"],
          "产出提交链路记录（请求体片段 + 截图），交给 A 汇总 G3",
          "两种地图模式各提交成功一次，后端收到 WGS84"),
        B("T-D06", "S3", "0.5d", "T-D05、T-B06", "全链路 E2E + UI 缺陷记录",
          "B 的四种审核结果（T-B06）；reviewer01 账号",
          "S3 与 B 同步；发现的缺陷写入 A 的联调问题清单.md",
          "从申请者提交到审核四种决定，核对四视图数据一致性。",
          [("applicant01 提交 → reviewer01 依次执行四种审核决定",
            "一条申请走完草稿→批复全状态，流程记录页有时间线"),
           ("核对运行概览 / 独立预审报告 / 指挥中心 / 冲突面板四处 KPI 与判定数值",
            "四处数值一致，无「界面一份、服务端一份」"),
           ("把 UI 缺陷连同截图与复现步骤写入 output/四人开发/联调问题清单.md",
            "每条有编号、截图路径、复现步骤")],
          ["若提交后列表没刷新：检查是否重新拉取了服务端数据（历史真实缺陷）",
           "审核意见为空时前端应拦截，服务端 transition() 再校验一次"],
          "产出 E2E 记录与 UI 缺陷清单，交给 A 汇总 G3",
          "一条申请走完全状态、四视图数值一致"),
        B("T-D07", "S4", "0.5d", "T-A05", "修 UI BUG + 错误处理",
          "A 的联调问题清单.md 中属于 D 的条目",
          "S4 开始，修完交给 A 走 PR Review（T-A07）",
          "修前端问题，完善网络错误、刷新失败、409 明细与空数据提示。",
          [("按清单逐条修 D 侧缺陷，提交信息带 T-D07",
            "清单中 D 负责项状态改为已修复"),
           ("补四类提示：网络错误、401 刷新失败、409 判定明细、空数据",
            "每种都有用户可见文案，不出现空白面板"),
           ("npm test && npm run verify:flow && npm run verify:ui",
            "三条回归全绿")],
          ["不要改 PANEL_IDS 的映射方式；要改只能改映射表本身",
           "不要顺手引入框架依赖"],
          "产出修复提交与 frontend/README.md 说明更新，交给 A 评审",
          "D 侧问题清零、三条回归全绿"),
        B("T-D08", "S4", "0.5d", "T-D07", "演示脚本与演示数据",
          "4 个演示账号；seed_demo / seed_reference；output/界面预览/",
          "S4 结束前把脚本交给 A（T-A10 演示要用）",
          "写可照着复现的演示脚本，准备演示数据；本期不改用户手册。",
          [("写 output/四人开发/演示脚本.md：账号、顺序、预期画面、无 Key 降级备用方案",
            "A 照脚本能独立走完演示"),
           ("docker compose exec -T backend python manage.py seed_reference（确认默认不建申请单）",
            "审核队列若需内容，用 npm run capture:flow 造 1 条并注明会留库"),
           ("把四视图与主流程截图归档到 output/界面预览/",
            "截图文件名与演示脚本步骤对应")],
          ["不要修改 content/09_用户手册.md（本期交付文档零改动）",
           "capture:flow 会在本地库留 1 条演示申请，冲突验收前按需清理"],
          "产出演示脚本.md 与截图，交给 A；G4 检查项之一",
          "脚本可复现、截图齐全"),
        B("T-D09", "S5", "0.5d", "G4", "前端门禁",
          "G4 通过；A 的回归收集通知",
          "G5 前把输出交给 A（T-A09）",
          "执行 7 条前端命令并贴原始输出。",
          [("依次跑 npm test / verify:flow / verify:ui / verify:closure / verify:boot / verify:console",
            "33+ / 20 / 18 / 32 / 8 / 12 全绿；CONSOLE_SHOTS=0 可关闭截图"),
           ("npm run build", "构建成功，体积与 T-D01 基线记录一致或说明差异")],
          ["verify:console 需要后端与 Edge headless；若浏览器缺失先看第 7 节排错",
           "若 verify:closure 失败：确认没有残留的演示申请干扰"],
          "产出 7 条命令输出，贴给 A 汇总 test-report-本期.md",
          "123 项前端验证全绿 + 构建成功"),
        B("T-D10", "S5", "0.5d", "T-A09", "前端演示",
          "G5 通过；A 的演示安排",
          "S5 演示环节，通常第一个出场",
          "演示四视图、主流程、双模式地图降级与 409 阻断提示。",
          [("依次演示四视图切换 → 登录 → 填表 → 画区 → 预检 → 409 阻断 → 审核结果",
            "每步界面有明确反馈"),
           ("切换为无 Key 降级模式再走一次绘制→提交→回读",
            "证明无底图画板链路完整可用")],
          ["演示坐标必须虚构，不展示任何真实敏感坐标",
           "指挥中心需说明「仅自绘网格，不是地图产品」"],
          "产出演示记录，配合 A 完成交付包",
          "演示完成、降级模式可用"),
    ],
)

ROLES = [A, B_ROLE, C_ROLE, D_ROLE]


# ---------------------------------------------------------------- 生成每份卡

def build_card(role):
    doc = Document()
    sec = setup(doc)
    header_footer(sec, f"{role['code']} {role['name']}任务卡 · {role['doc_no']}")
    cover(doc, role, role)
    control_page(doc, role)

    h(doc, "1　你的角色（30 秒版）", 1)
    label(doc, "一句话：", role["oneline"])
    para(doc, "判断口诀：字段接口状态找 B，判定阈值评分找 C，界面交互截图找 D，"
              "对齐文档交付找 A。B 与 C 的分界最容易混——B 决定「这条数据怎么存、怎么流转」，"
              "C 决定「这条数据合不合规」。", indent=False)
    h(doc, "1.1　你独占的文件（别人不会动）", 2)
    for x in role["own"]:
        para(doc, f"· {x}", indent=False, size=10)
    h(doc, "1.2　不归你管（不要顺手改）", 2)
    for x in role["notown"]:
        para(doc, f"· {x}", indent=False, size=10)
    para(doc, "两人都要改同一目录时，先在阶段对齐会口头认领，再各推各的 feature 分支。", indent=False)

    h(doc, "2　开工前：一次性把环境准备好", 1)
    para(doc, "以下命令一律在**你 clone 的项目根目录**执行；后端命令一律走容器，"
              "Windows 本机直接跑 manage.py 会因缺少 GDAL 失败。按顺序做完再开始第 4 节。", indent=False)
    grid(doc, [["#", "命令 / 动作", "预期输出与判断"]] + ENV_STEPS,
         widths=[0.9, 8.2, 7.3], size=8.8)
    label(doc, "截图存放：", "环境就绪截图（可选）存 `output/界面预览/`；命令输出摘要写进第 8 节总表备注。")
    label(doc, "失败排查：", "Docker 未启动 → 先开 Docker Desktop；端口 5432 / 8000 / 5173 被占用 → "
                          "`docker compose ps` 与 `netstat -ano | findstr :8000` 查占用进程；仍不行记入联调问题清单。")

    h(doc, "3　账号、入口与红线", 1)
    h(doc, "3.1　演示账号（仅本地开发）", 2)
    grid(doc, ACCOUNTS, size=9)
    h(doc, "3.2　访问入口", 2)
    grid(doc, ENTRIES, size=9)
    h(doc, "3.3　技术红线（改代码前必读）", 2)
    for i, x in enumerate(REDLINES, 1):
        para(doc, f"{i}. {x}", indent=False, size=10)

    h(doc, "4　你的 10 个任务块（按阶段顺序做）", 1)
    para(doc, "不固定工期：做完一块就勾选并 push，做完整个阶段由 A 开准出闸门会。"
              "每块的「先拿什么 / 做完交给谁 / 何时对齐」是硬要求，避免 4 人互相干等。", indent=False)
    for b in role["blocks"]:
        h(doc, f"□ {b['id']}｜{b['stage']} · {b['effort']} · 依赖 {b['dep']}｜{b['title']}", 3)
        grid(doc, [
            ["先拿什么（输入）", b["inp"]],
            ["何时与谁对齐", b["align"]],
            ["做完交给谁（产出）", b["handoff"]],
        ], header=False, widths=[3.6, 12.8], size=9, fill_first_col=True)
        label(doc, "做什么：", b["what"])
        grid(doc, [["#", "按步骤操作（命令 / 动作）", "预期输出与判断"]] +
             [[str(i + 1), c, e] for i, (c, e) in enumerate(b["cmds"])],
             widths=[0.8, 8.6, 7.0], size=8.6)
        default_dir = "output/界面预览/" if role["code"] == "D" else "output/四人开发/"
        shots_text = (b["shots"] if b["shots"] != "—"
                      else f"本块无强制截图；命令输出摘要填入下表「执行结果」，相关材料统一放 {default_dir}。")
        label(doc, "截图 / 产物存放：", shots_text, size=10)
        label(doc, "失败排查：", "；".join(b["trouble"]), size=10)
        label(doc, "完成判据（DoD）：", b["dod"], size=10)
        grid(doc, [["□ 已完成", "实际完成日期", "执行结果 / 命令输出摘要", "备注"],
                   ["", "", "", ""]], size=9)
    h(doc, "5　验收命令", 1)
    h(doc, "5.1　全量 12 条门禁（本卡自包含，无需查总控文件）", 2)
    grid(doc, ALL_CHECKS, widths=[0.8, 11.4, 2.2, 2.0], size=8.5)
    h(doc, f"5.2　与 {role['code']} {role['name']} 直接相关的部分", 2)
    grid(doc, [["命令", "预期结果", "执行人"]] + role["checks"],
         widths=[9.4, 5.4, 1.6], size=8.8)
    para(doc, "后端小计 104 项、前端小计 123 项，合计 227 项基线（C 补测后按实测更新内部记录）。"
              "verify:closure / verify:ui 会自建自清记录；verify:flow 不写库；"
              "verify:console 只登录 + 纯读预审。任何一条不绿不要申请 G5。", indent=False, size=10)

    h(doc, "6　阶段与准出闸门（不固定工期的主控）", 1)
    grid(doc, GATES, widths=[1.4, 2.0, 10.6, 2.4], size=8.8)
    para(doc, "闸门是硬约束，日期不是。任一闸门通过后可整体暂停，恢复时从该闸门记录继续；"
              "闸门记录写实际完成日期、执行人、命令输出摘要，不预排日历。", indent=False)

    h(doc, "7　常见报错速查", 1)
    grid(doc, ERRORS, widths=[4.4, 5.4, 6.6], size=8.5)
    para(doc, "仍解决不了：记入 `output/四人开发/联调问题清单.md`，在阶段对齐会提出，"
              "不要自己硬改公共配置。", indent=False, size=10)

    h(doc, "8　完成清单总表（做完逐行勾选）", 1)
    rows = [["□", "编号", "阶段", "任务块", "工作量", "实际完成日期", "结果 / 备注"]]
    for b in role["blocks"]:
        rows.append(["□", b["id"], b["stage"], b["title"], b["effort"], "", ""])
    grid(doc, rows, widths=[0.8, 1.8, 1.2, 6.4, 1.4, 2.4, 2.4], size=9)
    label(doc, "本人签字：", "________________　　日期：____________")
    label(doc, "闸门确认（A 填）：", "G1 ___　G2 ___　G3 ___　G4 ___　G5 ___")

    h(doc, "附录　术语表", 1)
    grid(doc, GLOSSARY, widths=[4.2, 12.2], size=9, fill_first_col=True)
    para(doc, "本卡为自包含执行件。口径冲突时以 `README.md`、`_事实基线.md` 与"
              " V1.1 四人开发任务书为准；本卡不改写 11 份软件工程交付文档。", indent=False, size=9.5)

    out = os.path.join(ROOT, f"{role['code']}_{role['name']}_任务卡.docx")
    doc.save(out)
    return out


def build_board():
    doc = Document()
    sec = setup(doc, landscape=True)
    header_footer(sec, "四人任务索引看板 · DAS-TC-000")
    p = doc.add_paragraph()
    set_run_font(p.add_run("四人任务索引看板 · 40 个任务块"),
                 size=15, bold=True, east=HEAD_FONT, ascii_font=ASCII_HEAD, color=ACCENT)
    p = doc.add_paragraph()
    set_run_font(p.add_run("阶段驱动 · 不固定工期｜闸门通过才进下一列｜打印后可贴墙逐行勾选"),
                 size=9, east=BODY_FONT, color=RGBColor(0x66, 0x66, 0x66))
    p = doc.add_paragraph()
    set_run_font(p.add_run("A 队长（集成/文档/门禁）｜B 后端接口（数据/状态/权限）｜"
                          "C 后端规则（判定/阈值/评分）｜D 前端全端（界面/交互/E2E）"),
                 size=8.5, east=BODY_FONT)

    gate_of = {"S1": "G1", "S2": "G2", "S3": "G3", "S4": "G4", "S5": "G5"}
    rows = [["□", "编号", "阶段", "闸门", "负责人", "任务块", "依赖", "工作量"]]
    for role in ROLES:
        for b in role["blocks"]:
            rows.append(["□", b["id"], b["stage"], gate_of[b["stage"]],
                         f"{role['code']} {role['name']}", b["title"], b["dep"], b["effort"]])
    grid(doc, rows, widths=[0.8, 1.8, 1.2, 1.2, 2.6, 11.4, 5.4, 1.3], size=8)
    p = doc.add_paragraph()
    set_run_font(p.add_run("口诀：字段接口状态找 B　判定阈值评分找 C　界面交互截图找 D　对齐文档交付找 A"),
                 size=9, bold=True, east=HEAD_FONT, color=ACCENT)
    p = doc.add_paragraph()
    set_run_font(p.add_run("总控：output/四人开发任务书_20261120.md（V1.1）｜本看板不改写 11 份交付文档"),
                 size=8, east=BODY_FONT, color=RGBColor(0x77, 0x77, 0x77))
    out = os.path.join(ROOT, "00_四人任务索引看板.docx")
    doc.save(out)
    return out


def verify(paths):
    from docx import Document as D
    for p in paths:
        d = D(p)
        text = "\n".join(x.text for x in d.paragraphs)
        text += "\n" + "\n".join(c.text for t in d.tables for r in t.rows for c in r.cells)
        print(f"{os.path.basename(p)}: 段落 {len(d.paragraphs)}, 表格 {len(d.tables)}, "
              f"字符 {len(text)}, 勾选位 {text.count('□')}")
        if "索引看板" in os.path.basename(p):
            for role in ROLES:
                for b in role["blocks"]:
                    assert b["id"] in text, f"看板缺 {b['id']}"
        else:
            assert "完成判据" in text and "失败排查" in text and "预期输出与判断" in text
            assert "实际完成日期" in text and "先拿什么" in text and "做完交给谁" in text


def main():
    paths = [build_board()] + [build_card(r) for r in ROLES]
    verify(paths)
    print("生成完毕：", ROOT)


if __name__ == "__main__":
    main()
