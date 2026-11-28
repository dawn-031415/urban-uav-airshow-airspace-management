# -*- coding: utf-8 -*-
"""生成「申请者门户地图选区改造」可直接发给 D / C 的自包含执行文档。

产物（本目录）：
  00_申请者地图选区改造_方案总览.docx
  01_D_前端实施卡.docx
  02_C_预检评审配合卡.docx

口径：用户已确认的 6 项决策 + 代码实测接口（2026-11-28）。
版式：复用一期 build_task_cards.py 的字体 / 表格 / 页眉页脚实现。

用法：python output/四人开发/地图选区改造/build_map_picker_docs.py
"""
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "四人任务卡"))
from build_task_cards import (  # noqa: E402
    BODY_FONT, HEAD_FONT, ASCII_HEAD, ACCENT, set_run_font,
    setup, header_footer, h, para, label, grid, code, PROJECT, UNIT,
)

VERSION = "V1.0"
DATE = "2026-11-28"
SECRET_LEVEL = "内部公开"
BASELINE = "main 收官基线：本期 T-A01~T-A10 已合入，G1~G5 全绿，13 条回归 310/310"
SOURCE_DOC = "用户确认的 6 项需求决策 + frontend/src 代码实测接口（2026-11-28）"

# ---------- 用户已确认的决策 ----------
DECISIONS = [
    ["D1", "选择方式", "三种都要：一键套用现有空域 + 画板点选顶点绘制 + 文本粘贴坐标", "D"],
    ["D2", "参考图层", "叠加空域（蓝）+ 禁飞区（红）边界，后端 GET 接口已具备", "D（B 零改动）"],
    ["D3", "常驻文本框", "移除截图里的常驻 textarea#apRing；文本入口改为画板工具栏「粘贴坐标」按钮", "D"],
    ["D4", "实时冲突提示", "几何变化后即时标红/黄；判定必须走后端 /api/precheck/，前端不重复实现规则", "D + C"],
    ["D5", "底图形态", "高德底图 + 无 Key 自动降级经纬网（FR-025 双模式），复用现成 initAdapter", "D"],
    ["D6", "坐标口径", "全库 WGS84；高德取点经 gcj02ToWgs84() 转换后入库，画板回调已是 WGS84", "D（红线）"],
]

# ---------- 成员分工 ----------
ROLES = [
    ["D", "前端主责", "申请者门户接入双模式地图、参考层、三种录入、实时提示展示、样式与浏览器回归",
     "applicant.html / src/views/applicant-portal.js / src/applicant.css；必要时给 adapter 补 getRing", "是"],
    ["C", "条件配合",
     "评审现有 /api/precheck/ 的 findings / slot.conflicts / spatialConflict 是否覆盖「绘制中」场景；够用则零代码只评审，不够才加轻量端点",
     "backend/compliance/ 下确认；不新增第二套规则判定", "视评审"],
    ["B", "零改动", "GET /api/zones/、/api/no-fly-zones/、POST /api/precheck/、flight_area 字段均已具备（R09/R10/R05/R11）",
     "无需改动", "否"],
    ["A", "文档与回归", "契约 V1.0 补 FR-026 申请者交互说明、fr-trace 回填、联调清单、13 条回归复核",
     "output/四人开发/ 文档", "否（文档）"],
]

# ---------- 关键接口速查（代码实测） ----------
INTERFACES = [
    ["initAdapter(options)", "src/map/adapter.js",
     "Promise<{adapter, mode, fallbackReason}>；mode='amap' 无 Key/初始化失败自动降级 grid",
     "申请者门户创建地图的唯一入口，workbench.js:484 有完整范例"],
    ["options 参数", "src/map/adapter.js",
     "{mode, container, center, span, credentials:{key,securityCode}, callbacks:{onDraw,onSelect,onPathChange,onError}}",
     "mode 取 config.MAP_MODE；container 传画板 div；credentials 取 config.amapKey/amapSecurityCode"],
    ["adapter 接口", "grid.js:264 / amap.js:158",
     "{mode, init, render(areas,activeKey), startDraw, finishDraw, startEdit, finishEdit, fitView, destroy, isDrawing, isEditing}",
     "注意：没有 getRing/setRing！当前 ring 由 onDraw/onPathChange 回调捕获后自行维护"],
    ["callbacks.onDraw(ring)", "grid.js:212 / amap.js:71",
     "回传 WGS84 顶点环 [[lng,lat],...]（amap 内部已 toWgs84Path 转换）",
     "直接作为 currentRing 与提交载荷，不要再转换"],
    ["callbacks.onPathChange(key,ring)", "grid.js:238 / amap.js:137",
     "编辑已有区域后回传新环", "申请者只维护 1 个草稿区域，可据此更新 currentRing"],
    ["createAreaService(client).listAll()", "src/api/areas.js",
     "Promise<[{key,kind:'zone'|'nofly',ring(WGS84),attrs},...]>，已含 firstRing() 转换",
     "参考层数据源：结果可直接喂 adapter.render(areas)，无需再做几何转换"],
    ["config.MAP_MODE / config.*", "src/config.js:16-35",
     "MAP_MODE / amapKey / amapSecurityCode / mapCenter([120.15,30.25]) / mapSpan(0.24)",
     "hasAmapCredentials() 已排除占位符 Key；不要自己判断 Key 有效性"],
    ["parseRingInput(text)", "src/views/applicant-portal.js",
     "解析 JSON / GeoJSON 文本为 WGS84 环，已校验", "「粘贴坐标」入口复用，不重写解析"],
    ["shrinkRing(ring)", "src/api/applications.js",
     "把空域环内缩为可申请子区域", "「一键套用空域」入口复用"],
    ["toPrecheckPayload(form)", "src/views/applicant-portal.js:170",
     "组装 /api/precheck/ 载荷，含 centroid / organizer / altLower / formationCount",
     "实时提示直接调用；form.ring 需先有值、时间与标题必填，否则报错"],
    ["normalizeComplianceResult(raw)", "src/api/compliance.js:94",
     "{level:'pass'|'warning'|'blocking', findings:[{ruleId,level:'pass'|'warn'|'block',title,advice,evidence}], slot:{}, spatialConflict, ...}",
     "实时提示按 findings[].level 标红/黄；判定逻辑在后端，前端只映射展示"],
]

REDLINES = [
    "合规判定唯一真源是 backend/compliance/rules.py；实时提示必须走 POST /api/precheck/，前端不得复制任何判定规则。",
    "全库 WGS84 / EPSG:4326；高德取点必须经 gcj02ToWgs84() 转换；画板 onDraw 回调已是 WGS84，勿二次转换。",
    "状态只允许经 applications.services.transition.transition() 变更，禁止 queryset.update(status=...)（本需求不涉及状态）。",
    "高德 Key / SECRET_KEY 只走 .env.local 与环境变量，不入库、不进交付包；无 Key 自动降级网格是设计行为。",
    "复用现成 initAdapter / area service，不要在申请者门户另写一套高德接入或几何转换。",
    "不许引入 Vue / Element Plus / Pinia，不许把 mock 接口与假 token 写进产品代码。",
    "不改写 11 份冻结交付文档与契约 V1.0 主表结构；只补 FR-026 交互说明与 fr-trace 回填。",
    "回归基线 13 条命令 310/310 必须保持全绿；浏览器验证会造临时申请，结束前清理。",
]

REGRESSION = [
    ["#", "命令", "基线", "本需求关注点"],
    ["B1", "docker compose exec -T backend python manage.py test compliance applications -v 1", "77/77", "C 若加端点须补测试"],
    ["B2", "docker compose exec -T backend python manage.py verify_demo", "14/14", "—"],
    ["B3", "docker compose exec -T backend python manage.py verify_api", "20/20", "precheck 契约不变"],
    ["B4", "docker compose exec -T backend python manage.py verify_reference", "36/36", "—"],
    ["F1", "npm test", "51/51", "几何/归一化单测"],
    ["F2", "npm run build", "构建成功", "新增 import 能打包"],
    ["F3", "npm run verify:closure", "32/32", "—"],
    ["F4", "npm run verify:ui", "18/18", "需加画板节点断言"],
    ["F5", "npm run verify:flow", "20/20", "—"],
    ["F6", "npm run verify:boot", "8/8", "双门户启动"],
    ["F7", "npm run verify:console", "18/18", "—"],
    ["F8", "npm run verify:portals", "10/10", "需加申请者画板断言"],
    ["F9", "npm run verify:approval（放最后，跑完清理残留申请）", "6/6", "—"],
]


def cover_block(doc, tag, title, doc_no, duty):
    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run(PROJECT), size=18, bold=True,
                 east=HEAD_FONT, ascii_font=ASCII_HEAD, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    set_run_font(p.add_run("申请者门户地图选区改造"), size=25, bold=True,
                 east=HEAD_FONT, ascii_font=ASCII_HEAD, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    set_run_font(p.add_run(f"{tag} · {title}"), size=14, bold=True, east=HEAD_FONT, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run("自包含执行件 · 照步骤做即可 · 做完勾选回填"), size=10.5,
                 east=BODY_FONT, color=RGBColor(0x55, 0x55, 0x55))
    for _ in range(2):
        doc.add_paragraph()
    grid(doc, [
        ["项目", "内容"],
        ["文档编号", doc_no],
        ["文档名称", f"地图选区改造 · {tag}｜{title}"],
        ["版本 / 编制日期", f"{VERSION} / {DATE}"],
        ["密级 / 状态", f"{SECRET_LEVEL} / 内部执行，待签署"],
        ["编制单位", UNIT],
        ["主责人", duty],
        ["依据", SOURCE_DOC],
        ["回归基线", BASELINE],
    ], size=9.5, fill_first_col=True)
    doc.add_page_break()


def doc_info(doc, doc_no, duty, scope):
    h(doc, "文档信息与修订记录", 1)
    grid(doc, [
        ["项目", "内容"],
        ["文档编号", doc_no],
        ["编制 / 审核", "A 队长 / PM（待签署）"],
        ["版本", f"{VERSION}（需求落地执行版）"],
        ["编制日期", DATE],
        ["密级", SECRET_LEVEL],
        ["适用范围", scope],
    ], size=9.5, fill_first_col=True)
    grid(doc, [
        ["版本", "日期", "修订说明", "编制", "审核"],
        [VERSION, DATE, "依用户确认的 6 项决策与代码实测接口，产出总览 + D 实施卡 + C 评审卡。",
         "A", "PM（待签署）"],
    ], size=9)


def common_tail(doc, owner_hint=""):
    h(doc, "红线（动手前必读）", 1)
    for i, x in enumerate(REDLINES, 1):
        para(doc, f"{i}. {x}", indent=False, size=9.5)
    h(doc, "回归命令（收工前必跑，保持 310/310）", 1)
    grid(doc, REGRESSION, widths=[0.9, 10.6, 1.6, 3.1], size=8.2)
    para(doc, "口径冲突时以 README.md、契约 V1.0 与 frontend/src 实际代码为准；"
              "本套文档不改写 11 份交付文档。", indent=False, size=9)


# ============ 00 方案总览 ============
def build_overview():
    doc = Document()
    sec = setup(doc)
    header_footer(sec, "地图选区改造 · 方案总览 · DAS-MAP-000")
    cover_block(doc, "方案总览", "成员分工 / 数据流 / 接口速查 / 验收口径",
                "DAS-MAP-000", "A 队长（编制）｜D（前端主责）｜C（条件配合）")
    doc_info(doc, "DAS-MAP-000", "A 队长", "申请者门户飞行区域选区改造；供 D / C 直接执行")

    h(doc, "1　背景与目标", 1)
    para(doc, "申请者门户（/applicant.html）新建申请页的「飞行区域顶点」目前是一个常驻 JSON textarea，"
              "申请者只能手工拼坐标，既不直观也容易填错。内部工作台 flow 视图已有成熟的双模式地图画板能力，"
              "本需求是把该能力接到申请者门户——不是从零开发。", indent=False, size=10.5)
    para(doc, "目标：申请者在地图上「看着选」飞行区域，支持套用空域 / 画板绘制 / 粘贴坐标三种入口，"
              "叠加空域与禁飞区参考边界，并在绘制后即时得到冲突提示；坐标全程 WGS84，判定全走后端。", indent=False, size=10.5)

    h(doc, "2　已确认的需求决策（6 项）", 1)
    grid(doc, [["#", "决策点", "用户确认内容", "落地方"]] + DECISIONS,
         widths=[0.9, 2.4, 10.4, 2.5], size=8.8)

    h(doc, "3　涉及哪些成员", 1)
    grid(doc, [["成员", "角色", "工作内容", "涉及文件", "动代码?"]] + ROLES,
         widths=[1.1, 2.0, 6.2, 4.7, 1.6], size=8.4)
    para(doc, "结论：D 单人可完成主体；C 视 precheck 评审结果决定是否动代码（大概率零代码只评审）；"
              "B 零改动；A 补文档与回归。后端现有接口已完全够用。", indent=False, size=10)

    h(doc, "4　数据流（一次绘制到提交）", 1)
    grid(doc, [
        ["步骤", "动作", "数据形态 / 接口", "负责人"],
        ["1", "加载参考层", "createAreaService(client).listAll() → [{key,kind,ring,attrs}]", "D"],
        ["2", "初始化地图", "initAdapter({mode,container,center,span,credentials,callbacks}) → {adapter,mode}", "D"],
        ["3", "渲染参考层", "adapter.render([...zones, ...nofly])（蓝=空域 / 红=禁飞区）", "D"],
        ["4", "用户绘制/套用/粘贴", "adapter.startDraw() / shrinkRing(zone.ring) / parseRingInput(text)", "D"],
        ["5", "捕获当前环", "onDraw(ring) / onPathChange(key,ring) → currentRing（已 WGS84）", "D"],
        ["6", "实时提示（防抖 400ms）", "补全必填 → POST /api/precheck/ → normalizeComplianceResult → findings 标色", "D + C"],
        ["7", "提交申请", "collectForm() 用 currentRing → 现有 submit 链路（R11 flight_area GeoJSON）", "D"],
        ["8", "回读草稿", "load 时 setRing/render 回填画板，保持三点一致（画板/提交/详情）", "D"],
    ], widths=[1.0, 3.4, 9.6, 1.6], size=8.4)

    h(doc, "5　关键接口速查（代码实测，勿凭记忆改）", 1)
    grid(doc, [["接口 / 标识", "位置", "签名 / 结构", "用法要点"]] + INTERFACES,
         widths=[3.9, 3.0, 5.4, 4.2], size=7.9)
    para(doc, "最容易踩的坑：adapter 没有 getRing/setRing。当前环必须通过 onDraw / onPathChange 回调捕获，"
              "在 applicant-portal.js 内用局部变量 currentRing 维护；若确需回读高亮，再给 adapter 补一个轻量 getRing()。",
         indent=False, size=10, bold=True)

    h(doc, "6　验收口径", 1)
    grid(doc, [
        ["闸门", "判据", "验证方式"],
        ["实现完成", "三种录入入口可用；参考层可见；无 Key 降级网格；坐标 WGS84", "D 浏览器手测 + 截图"],
        ["判定合规", "实时提示全部来自 /api/precheck/，前端零判定逻辑", "C 评审 + 代码检查"],
        ["回归通过", "13 条命令 310/310 全绿；verify:ui / verify:portals 增加画板断言", "A 复核"],
        ["文档闭环", "契约 V1.0 补 FR-026 交互说明、fr-trace 回填、联调清单更新", "A"],
    ], widths=[2.2, 9.4, 4.0], size=8.8)
    common_tail(doc)
    out = ROOT / "00_申请者地图选区改造_方案总览.docx"
    doc.save(out)
    return out


# ============ 01 D 前端实施卡 ============
D_STEPS = [
    ("建分支并通读范例：git checkout main && git pull --rebase origin main && "
     "git checkout -b feature/applicant-map-picker；读 workbench.js:480-500 的 initAdapter 调用与 :333-367 的回调实现。",
     "新分支工作区干净；确认 adapter 用 render(areas)+回调，不是 getRing。"),
    ("改 applicant.html:172-174：移除常驻 textarea#apRing 的 ap-span-2 字段，替换为画板容器 "
     "<div id='apMap' class='ap-map'> + 工具栏（开始绘制/结束、清空、适应视野、套用空域、粘贴坐标、状态条）；"
     "原 textarea 移入「高级 / 手动输入」<details> 折叠块，默认收起。",
     "页面渲染出画板与 6 个按钮，默认无 JSON 框；折叠区可展开看到 textarea。"),
    ("在 applicant-portal.js 顶部补 import：initAdapter(from ../map/adapter.js)、createAreaService(from ../api/areas.js)、"
     "MAP_MODE/config/hasAmapCredentials(from ../config.js)、shrinkRing(from ../api/applications.js)。"
     "注意 hasAmapCredentials/parseRingInput/shrinkRing 均已有，勿重写。",
     "npm run build 通过，无重复定义。"),
    ("加局部状态：let adapter=null, currentRing=[], refAreas=[], mapMode='grid', pickerReady=false；"
     "let areaSvc=createAreaService(applicationClient)（复用门户现有 client）。",
     "状态集中，画板与表单单一数据源 currentRing。"),
    ("门户加载飞行区域步骤时初始化：const r=await initAdapter({mode:MAP_MODE, container:$('apMap'), "
     "center:config.mapCenter, span:config.mapSpan, credentials:{key:config.amapKey,securityCode:config.amapSecurityCode}, "
     "callbacks:{onDraw, onPathChange, onError}}); adapter=r.adapter; mapMode=r.mode；按 r.fallbackReason 显示降级提示。",
     "有 Key 显示高德底图，无 Key/失败自动网格且状态条提示原因；与 workbench 行为一致。"),
    ("实现回调：function onDraw(ring){currentRing=ring; syncFormFromRing(); scheduleLiveCheck();}；"
     "function onPathChange(key,ring){currentRing=ring; syncFormFromRing(); scheduleLiveCheck();}；"
     "function onError(msg){setStatus(msg,'error');}。ring 已是 WGS84，禁止再转换。",
     "点选顶点后 currentRing 更新，工具栏状态条显示顶点数。"),
    ("加载参考层：refAreas=await areaSvc.listAll()（已含 firstRing，返回 zone/nofly 的 {key,kind,ring,attrs}）；"
     "adapter.render(refAreas)；按 kind 蓝=空域、红=禁飞区（沿用 workbench 配色）。",
     "画板叠加蓝/红两类轮廓；GET /api/zones/ 与 /api/no-fly-zones/ 各被调用一次。"),
    ("三种录入：①绘制 adapter.startDraw()/finishDraw()；②套用空域 选一个 zone → currentRing=shrinkRing(zone.ring) → "
     "在画板高亮该环（见第 11 步回读）；③粘贴坐标 读取折叠区 textarea → parseRingInput(text) → currentRing 并回填画板。",
     "三种方式都能让 currentRing 变化并在画板看到区域；粘贴非法 JSON 时给出明确错误。"),
    ("改 collectForm()：把原 parseRingInput($('apRing').value) 改为直接取 currentRing（校验≥3 点且闭合由 validateRing 负责）；"
     "草稿回读/重置时，从 model.ring 写回 currentRing 并回填画板，不再只写 textarea。",
     "提交载荷 flight_area 与画板一致；回读草稿后画板能显示原区域。"),
    ("实时提示：function scheduleLiveCheck(){clearTimeout(t); t=setTimeout(runLiveCheck,400);}；"
     "runLiveCheck 内先校验必填（title/organizer/起始结束时间/ring≥3），不全则状态条提示「先补全基本信息」并 return；"
     "否则 const vm=normalizeComplianceResult(await complianceService.precheck(toPrecheckPayload(form)))；"
     "按 vm.findings 中 level=block/warn 在图上标红/黄，展示 title+advice。",
     "画出禁飞区/冲突区域后 400ms 出现红/黄提示；表单未填完不报 400，而是友好提示。"),
    ("若需把套用空域/粘贴坐标的结果在画板高亮：优先用 adapter.render([...refAreas, {key:'draft',kind:'zone',ring:currentRing,attrs:{...}}])；"
     "只有确实需要「只读回读单个环」时才给 grid.js/amap.js/adapter.js 各补一个 getRing()/setRing()（三处接口保持一致）。",
     "三种入口的结果都能在画板可见；能不补接口就不补，补充说明写进完成记录。"),
    ("样式：在 src/applicant.css 补 .ap-map（画板容器高度/边框）、工具栏按钮、状态条（pass/warn/block 三色）、"
     "折叠区样式；沿用浅色门户风格，不引入深色内部工作台配色。",
     "申请者门户视觉与现有浅色风格一致，画板在窄屏可用。"),
    ("断言补强：在 verify:ui / verify:portals 脚本中增加申请者新建页存在 #apMap 与工具栏按钮的检查；"
     "跑前端全部 9 条回归（F1~F9），确认 163/163。",
     "两条浏览器验证含画板节点断言；13 条回归全绿。"),
    ("最划自测：applicant01 登录 → 新建 → 三种录入各试一次 → 读出实时提示 → 保存草稿 → 刷新回读 → 提交 → "
     "详情核对坐标三点一致；产生的临时申请在结束前清理，避免干扰后端基线。",
     "主流程手测通过；库内无遗留演示申请；写完成记录与截图。"),
]

D_DOD = [
    "申请者新建页不再有常驻 JSON textarea，取而代之是画板 + 工具栏 + 折叠手动入口。",
    "三种录入（套用空域 / 画板绘制 / 粘贴坐标）均可用，结果统一进 currentRing 并在画板可见。",
    "参考层显示空域（蓝）与禁飞区（红）两类边界；无高德 Key 时自动降级网格并有提示。",
    "实时冲突提示全部来自 POST /api/precheck/，前端零判定逻辑；未填完表单时友好提示而非 400。",
    "提交坐标 WGS84；画板点选 → 提交载荷 → 详情回读三点一致。",
    "verify:ui / verify:portals 增加画板断言；13 条回归 310/310 全绿；临时申请已清理。",
]

D_TROUBLE = [
    "画板不显示 / 高德报 Key 错：确认 .env.local 是 Web 端 Key + 配对 jscode；类型不符会自动降级网格，这是设计行为，不是 bug。",
    "坐标整体偏移（GCJ-02 vs WGS84）：画板 onDraw 回调已是 WGS84，勿再调用转换；只有自接高德原始取点时才需 gcj02ToWgs84()。",
    "实时提示 400：toPrecheckPayload 需要 centroid 与 organizer，form.ring 为空或时间/标题缺失会报错；按第 10 步做必填门禁。",
    "render 后自己画的环不见了：adapter.render(areas) 会重绘全部区域；套用/粘贴后要把 draft 环一并放进 render 列表。",
    "提交后详情坐标对不上：检查 collectForm 是否仍读旧 textarea；必须改为 currentRing。",
    "npm run build 报重复/未导出：确认 import 路径与导出名（initAdapter / createAreaService / shrinkRing / MAP_MODE）逐字一致。",
]


def build_d_card():
    doc = Document()
    sec = setup(doc)
    header_footer(sec, "地图选区改造 · D 前端实施卡 · DAS-MAP-001")
    cover_block(doc, "D 前端实施卡", "申请者门户接入双模式地图选区", "DAS-MAP-001", "D（前端全端 / 交互 / E2E）")
    doc_info(doc, "DAS-MAP-001", "D", "申请者门户地图选区前端实现；后端零改动")
    para(doc, "一句话：复用内部工作台现成的 initAdapter 双模式地图与 area service，"
              "在申请者新建页接入画板 + 三种录入 + 参考层 + 后端实时提示，全程不写第二套判定逻辑。",
         indent=False, size=10.5)
    grid(doc, [
        ["任务编号", "DAS-MAP-001"], ["阶段 / 工作量", "前端实现 · 参考值 1.5~2d（不排日历）"],
        ["依赖", "C 对 precheck 覆盖面的评审结论（不阻塞主体开发）"],
        ["主责人", "D"], ["协作者", "C（precheck 评审）、A（回归复核）"],
        ["产物存放", "feature/applicant-map-picker 分支 + output/四人开发/地图选区改造/ 完成记录"],
    ], header=False, widths=[3.4, 12.8], size=9, fill_first_col=True)

    h(doc, "1　开工前：先拿什么、和谁对齐", 1)
    grid(doc, [
        ["#", "输入 / 对齐", "说明"],
        ["1", "方案总览 DAS-MAP-000", "6 项需求决策、成员分工、接口速查、数据流"],
        ["2", "workbench.js:480-500 与 :333-367", "initAdapter 调用与 onDraw / onPathChange / onError 回调范例，照抄结构"],
        ["3", "applicant.html:165-176 与 applicant-portal.js", "当前 textarea 位置、collectForm / resetForm / toPrecheckPayload"],
        ["4", "map/adapter.js、grid.js、amap.js、api/areas.js", "接口实测；尤其 adapter 无 getRing，参考层直接吃 listAll() 结果"],
        ["5", "与 C 对齐一次", "确认用现有 findings / slot.conflicts 做实时提示即可，避免等新端点"],
    ], widths=[0.8, 6.0, 9.4], size=8.6)

    h(doc, "2　按步骤执行（命令 / 动作 → 预期输出）", 1)
    para(doc, "每步做完先核对「预期输出」再进入下一步；不要跳步，尤其第 4 / 6 / 10 步是三个数据源关键点。",
         indent=False, size=10)
    grid(doc, [["#", "命令 / 动作", "预期输出与判断"]] +
         [[str(i), c, e] for i, (c, e) in enumerate(D_STEPS, 1)],
         widths=[0.7, 9.0, 6.5], size=8.0)

    h(doc, "3　完成判据（DoD，逐条可验证）", 1)
    for x in D_DOD:
        para(doc, f"□ {x}", indent=False, size=10)
    para(doc, "做完填写：实际完成日期 ______　执行结果 ________________　截图路径 ________________　备注 ________________",
         indent=False, size=9.5)

    h(doc, "4　失败排查", 1)
    for i, x in enumerate(D_TROUBLE, 1):
        para(doc, f"{i}. {x}", indent=False, size=10)

    h(doc, "5　做完交给谁（交接）", 1)
    for x in [
        "给 C：说明实时提示实际使用的返回字段（findings / slot / spatialConflict），请其确认判定口径无重复实现。",
        "给 A：提交分支与截图，回填 fr-trace（FR-026 申请者角色交互）、契约 V1.0 交互说明、联调问题清单。",
        "完成记录写到 output/四人开发/地图选区改造/01_D_完成记录.md；临时申请已清理，库回干净基线。",
    ]:
        para(doc, f"· {x}", indent=False, size=10)

    h(doc, "6　完成回填（做完逐栏填写）", 1)
    grid(doc, [
        ["□ 已完成", "实际完成日期", "执行结果 / 命令输出摘要", "备注"],
        ["", "", "", ""],
    ], size=9)
    label(doc, "本人签字：", "________________　　日期：____________", size=10)
    label(doc, "A 复核（代 QA 门禁）：", "________________　　日期：____________", size=10)
    common_tail(doc)
    out = ROOT / "01_D_前端实施卡.docx"
    doc.save(out)
    return out


# ============ 02 C 预检评审配合卡 ============
C_STEPS = [
    ("建分支并通读：git checkout main && git pull --rebase origin main && git checkout -b feature/applicant-precheck-review；"
     "读 backend/compliance/rules.py 与 /api/precheck/ 的 view / serializer（R05）。",
     "新分支工作区干净；确认 precheck 是纯读、不落库、不改状态。"),
    ("确认返回字段是否覆盖「绘制中」提示：重点核对 findings[]（ruleId / level / title / advice / evidence）、"
     "overallLevel/hasBlock、slot.conflicts、spatialConflict 四类。",
     "列出每类字段在 C-01/C-04/C-05/CMP-ZONE-* 等规则下是否会产生值。"),
    ("用 curl 或 APIClient 打一个 ZONE-A 内合法载荷、一个越界载荷，比对两次返回："
     "合法应为 pass 或 warn，越界应含 block（CMP-ZONE-001）与相应 advice。",
     "两次返回结构一致，findings 的 level 可直接驱动图上红/黄标记。"),
    ("判断覆盖面：若上述字段够用 → 结论为「零代码，仅评审」，把字段映射写进评审记录并通知 D；"
     "若缺「绘制中」所需的轻量信息（如仅某条禁飞区命中的标识）→ 与 D 约定最小增量。",
     "结论二选一，写明依据；不轻易新增端点。"),
    ("若确需增量：只在现有 /api/precheck/ 返回里补字段（保持 camelCase + snake_case 双别名、PASS/WARN/BLOCK 与 pass/warn/block 双等级），"
     "判定仍复用 rules.py，禁止新建第二套规则函数；同步补单测。",
     "契约 R05 主表结构不变；旧字段不删；compliance 单测仍 77/77。"),
    ("把评审结论写入 output/四人开发/地图选区改造/02_C_评审记录.md，"
     "并在联调问题清单.md 记一条「FR-026 实时提示判定口径」闭环。",
     "文档可追溯；D 可据结论完成第 10 步。"),
]

C_DOD = [
    "已确认 findings / slot.conflicts / spatialConflict 是否覆盖「绘制中」实时提示场景，并有实测返回佐证。",
    "结论明确：够用则零代码、仅评审；不够则给出最小增量方案且判定仍走 rules.py。",
    "若动代码：契约双别名/双等级保持，compliance 单测 77/77、13 条回归 310/310 全绿。",
    "评审记录与联调清单已回填，D 可据此锁定实时提示实现。",
]

C_TROUBLE = [
    "precheck 400：确认载荷含 organizer、start/end、flight_area(GeoJSON) 与 centroid；纯读校验不落库。",
    "字段口径不一致：后端同时返回 camelCase/大写等级与 snake_case/小写等级，前端 normalizeComplianceResult 两者都吃，勿删旧别名。",
    "想加「实时」专用端点：先评估现有端点 + 400ms 防抖是否够；优先零新增，避免扩大回归面与契约变更。",
]


def build_c_card():
    doc = Document()
    sec = setup(doc)
    header_footer(sec, "地图选区改造 · C 预检评审配合卡 · DAS-MAP-002")
    cover_block(doc, "C 预检评审配合卡", "实时冲突提示的判定口径评审", "DAS-MAP-002", "C（合规规则 / 后端单测 / 数据）")
    doc_info(doc, "DAS-MAP-002", "C", "实时提示是否复用现有 /api/precheck/ 的评审与必要最小增量")
    para(doc, "一句话：实时提示必须走后端权威判定，C 只需评审现有返回字段是否够 D 画出红/黄标记——"
              "大概率零代码、只出结论；这是红旗线「前端不重复实现规则」的关键守门。",
         indent=False, size=10.5)
    grid(doc, [
        ["任务编号", "DAS-MAP-002"], ["阶段 / 工作量", "评审为主 · 参考值 0.5d（若零代码更短）"],
        ["依赖", "D 告知其实际使用的返回字段；可与 D 开发并行"],
        ["主责人", "C"], ["协作者", "D（前端展示）、A（回归复核）"],
        ["产物存放", "output/四人开发/地图选区改造/02_C_评审记录.md"],
    ], header=False, widths=[3.4, 12.8], size=9, fill_first_col=True)

    h(doc, "1　开工前：先拿什么、和谁对齐", 1)
    grid(doc, [
        ["#", "输入 / 对齐", "说明"],
        ["1", "方案总览 DAS-MAP-000", "D4 实时提示决策与红旗线"],
        ["2", "backend/compliance/rules.py", "判定唯一真源；CMP-* / C-01/C-04/C-05 规则"],
        ["3", "契约 V1.0 R05", "/api/precheck/ 载荷与返回；双别名口径"],
        ["4", "compliance.js normalizeComplianceResult", "前端只做归一化，不做判定——评审时确认这一点没被破坏"],
        ["5", "与 D 对齐", "确认其展示所需字段，避免加无人使用的端点"],
    ], widths=[0.8, 6.0, 9.4], size=8.6)

    h(doc, "2　按步骤执行（命令 / 动作 → 预期输出）", 1)
    grid(doc, [["#", "命令 / 动作", "预期输出与判断"]] +
         [[str(i), c, e] for i, (c, e) in enumerate(C_STEPS, 1)],
         widths=[0.7, 9.0, 6.5], size=8.0)

    h(doc, "3　完成判据（DoD，逐条可验证）", 1)
    for x in C_DOD:
        para(doc, f"□ {x}", indent=False, size=10)
    para(doc, "做完填写：实际完成日期 ______　评审结论（零代码 / 最小增量）________________　签字 ____________",
         indent=False, size=9.5)

    h(doc, "4　失败排查", 1)
    for i, x in enumerate(C_TROUBLE, 1):
        para(doc, f"{i}. {x}", indent=False, size=10)

    h(doc, "5　做完交给谁（交接）", 1)
    for x in [
        "给 D：字段映射结论（哪些 findings / slot / spatialConflict 对应红/黄标记），D 据此锁定第 10 步实现。",
        "给 A：评审记录路径与是否动代码的结论，便于更新 fr-trace 与联调清单。",
        "若零代码：在评审记录里明确写「复用现有 /api/precheck/，未新增端点、未改 rules.py」。",
    ]:
        para(doc, f"· {x}", indent=False, size=10)

    h(doc, "6　完成回填（做完逐栏填写）", 1)
    grid(doc, [
        ["□ 已完成", "实际完成日期", "评审结论 / 输出摘要", "备注"],
        ["", "", "", ""],
    ], size=9)
    label(doc, "本人签字：", "________________　　日期：____________", size=10)
    label(doc, "A 复核：", "________________　　日期：____________", size=10)
    common_tail(doc)
    out = ROOT / "02_C_预检评审配合卡.docx"
    doc.save(out)
    return out


def verify(paths):
    from docx import Document as D
    for p in paths:
        d = D(p)
        text = "\n".join(x.text for x in d.paragraphs)
        text += "\n" + "\n".join(c.text for t in d.tables for r in t.rows for c in r.cells)
        print(f"{p.name}: 段落 {len(d.paragraphs)}, 表格 {len(d.tables)}, "
              f"字符 {len(text)}, 勾选位 {text.count('□')}")
        required = ("红线", "回归命令", "验收口径") if p.name.startswith("00") \
            else ("红线", "回归命令", "完成判据")
        for key in required:
            assert key in text, f"{p.name} 缺少 {key}"
        assert "33 项" not in text and "227" not in text, f"{p.name} 含过期数字"


def main():
    paths = [build_overview(), build_d_card(), build_c_card()]
    verify(paths)
    print("生成完毕：", ROOT)


if __name__ == "__main__":
    main()
