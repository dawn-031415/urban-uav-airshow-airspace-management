# -*- coding: utf-8 -*-
"""生成 4 份任务书（A/B/C/D）+ 1 份派工总览。

需求：申请者/管理员取消申请（硬删除 + 原因 + 通知 + 独立审计）；
      管理员在前端添加审核员并支持停用/启用。
口径：用户 2026-12-01 两轮问答确认；复用 output/四人任务卡 的排版函数。

用法：python output/四人开发/取消申请与审核员管理_任务书_20261201/build_books.py
"""
import sys
from pathlib import Path

from docx import Document

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "四人任务卡"))
from build_task_cards import (  # noqa: E402
    PROJECT, UNIT, setup, header_footer, h, para, label, grid, cover,
)

VERSION = "V1.0"
DATE = "2026-12-01"
SECRET = "内部公开"
DOC_PREFIX = "DAS-CXL"
BASELINE = ("以 main @ 3e7f8ce 为基础，叠加 2026-12-01 FR-030 预审/表单修复（工作区实测）；"
            "统一门禁 358/358（后端 177 + 前端 181，npm test 61/61）；"
            "补充回归 verify:precheck-form 8/8；E2E 13/13；契约 V1.1 / FR-027 已入库。")
MASTER = "output/四人开发/取消申请与审核员管理_任务书_20261201/00_派工总览.docx"

# ---------------------------------------------------------------- 共享内容

REDLINES = [
    "唯一判定真源是 backend/compliance/rules.py；新增取消/建号流程不得复制或改写判定逻辑，前端只归一化与展示。",
    "状态变更一律经 applications.services.transition.transition()；取消采用「硬删除 + 独立审计」，不新增cancelled 之外的状态迁移，禁止 queryset.update(status=...)。",
    "取消必须写独立 OperationLog（复用 audit.OperationLog，action=application.cancel_hard），删除申请单时不得连带删除该日志；actor 用 SET_NULL 保证账号删除后日志仍在。",
    "取消操作必须在 transaction.atomic() + advisory lock 内完成（沿用 applications.views._advisory_lock 与 LOCK_APPLICATION），防止与提交/审核并发交叉。",
    "全库 WGS84 / EPSG:4326；USE_TZ=True；附件 SHA-256 保留到审计明细，删除物理文件前先记录 SHA-256。",
    "管理员创建审核员必须走 IsAdmin（仅 role=admin 或超级用户），reviewer 无权；新账号 role 固定 reviewer、is_active=True、registration_status=approved，最小字段。",
    "不引入 Vue / Element Plus / Pinia；不写 mock 接口与假 token 进产品代码。",
    "队员从 main 开 feature 分支（先 git pull --rebase origin main），经 A 评审后合入，不对 main 强推。",
]

DEMO_DATA = [
    ["账号", "角色", "用途（本轮）"],
    ["applicant01 / app123456", "申请者", "验证本人取消自己的申请、被拒后取消"],
    ["org01 / org123456", "申请者（单位）", "验证单位申请取消与附件清理"],
    ["reviewer01 / rev123456", "审核人员", "验证 reviewer 不能建审核员、不能代取消他人申请"],
    ["admin01 / adm123456", "管理员", "验证管理员代取消、建审核员、停用/启用"],
]

REGRESSION = [
    ["#", "命令", "基线"],
    ["B1", "docker compose exec -T backend python manage.py test accounts compliance applications -v 1", "100/100"],
    ["B2", "docker compose exec -T backend python manage.py verify_demo", "14/14"],
    ["B3", "docker compose exec -T backend python manage.py verify_api", "20/20"],
    ["B4", "docker compose exec -T backend python manage.py verify_reference", "43/43"],
    ["F1", "npm test（frontend/）", "61/61"],
    ["F3", "npm run verify:closure", "32/32"],
    ["F4", "npm run verify:ui", "18/18"],
    ["F5", "npm run verify:flow", "20/20"],
    ["F6", "npm run verify:boot", "8/8"],
    ["F7", "npm run verify:console（需 Vite + 后端）", "20/20"],
    ["F8", "npm run verify:portals（需 Vite + 后端）", "10/10"],
    ["F9", "npm run verify:approval（需 Vite + 后端，留演示申请）", "6/6"],
    ["F10", "npm run verify:live-check（需 Vite 5173）", "6/6"],
    ["F2", "npm run build", "构建成功"],
    ["F11", "npm run verify:precheck-form（补充回归，非 14 条门禁）", "8/8"],
]

REG_ORDER = ("固定顺序：后端 B1~B4（脚本会清空申请）→ F1/F3~F6/F8 → F9 approval（留下演示申请）→ "
             "F7 console → F10 live-check（先起 Vite）→ F11 precheck-form（可选补充）→ F2 build。"
             "F9 残留申请按日期隔离或事后清理并复测 B2/B3。新增取消接口测试须自行建数据、测后清理，"
             "不得依赖 F9 残留；建号测试账号须在测试末尾删除。")


def build_doc(role, blocks, doc_no, author):
    doc = Document()
    setup(doc, landscape=False)
    header_footer(doc.sections[0], f"{role['code']} 任务书 · {doc_no}")
    cover(doc, role, {"doc_no": doc_no})
    h(doc, "文档信息与修订记录", 1)
    grid(doc, [
        ["项目", "内容"],
        ["文档编号", doc_no],
        ["文档名称", f"{role['code']} 侧任务书 · {role['name']}"],
        ["版本 / 日期", f"{VERSION} / {DATE}"],
        ["主责人", f"{role['code']}（{role['name']}，{role['duty']}）"],
        ["编制 / 审核", f"{author} / A 组长（待签署）"],
        ["密级", SECRET],
        ["验收基线", BASELINE],
        ["总控文件", MASTER],
    ], size=9.5, fill_first_col=True)
    grid(doc, [
        ["版本", "日期", "修订说明", "编制", "审核"],
        [VERSION, DATE, "按 2026-12-01 两项新需求拆分为 4 份自包含任务书", author, "A 组长（待签署）"],
    ], size=9)

    h(doc, "0. 需求口径（四份共同，必读）", 1)
    para(doc, "本轮两项新需求已由用户拍板，任何人不得擅自改口径；如有异议先找 A 汇总后向用户确认。")
    grid(doc, [
        ["需求", "确认口径"],
        ["取消申请-范围", "已上交的申请均可取消；终态含 approved（已批复）也允许取消。draft 草稿不在此需求内（保留原删除草稿行为）。"],
        ["取消申请-行为", "硬删除申请单及其附件、审核记录、冲突/风险/预检快照等关联数据；物理附件文件一并删除。"],
        ["取消申请-留痕", "删除前写一条独立 OperationLog（不随申请删除）：action=application.cancel_hard，detail JSON 含 cancel_reason / status_before / application_no / title / attachments[{id,name,sha256}] / operator_role。"],
        ["取消申请-通知", "发站内通知：本人取消→通知全体管理员与审核人员；管理员代取消→通知申请者本人 + 全体管理员；level=WARN。"],
        ["取消申请-原因", "cancel_reason 必填，非空，长度 ≤ 200；缺省返回 400。管理员代取消同样必填。"],
        ["取消申请-权限", "申请者仅可取消本人申请；管理员（IsAdmin）可取消任意符合范围的申请；审核人员无权取消（403）。"],
        ["审核员管理-创建", "管理员在前端填最小字段（用户名 / 密码 / 姓名）直接创建 role=reviewer 账号；不走注册审核；is_active=True、registration_status=approved。"],
        ["审核员管理-停用", "管理员可停用/启用审核员（is_active=False/True）；停用后该账号无法登录；不提供删除与改密（本期明确不做）。"],
        ["审计载体", "复用 audit.OperationLog；不新建模型、不加迁移；actor 用 SET_NULL，删除账号后日志保留。"],
        ["现有功能边界", "现有 /cancel/（submitted→cancelled 软标记）保留不动；新需求新增 /cancel-hard/ 接口，二者并存、语义不同，前端按钮分别标注「撤销申请」与「取消申请（删除）」。"],
    ], size=9, fill_first_col=True)
    para(doc, "注意：现有状态机中已有 cancelled 状态与 (submitted, cancel) 迁移，新接口不复用该迁移，"
              "不走 transition()（因为记录被物理删除，不存在目标状态）。")
    para(doc, "演示账号：")
    grid(doc, DEMO_DATA, size=9)

    h(doc, "0.1 FR-030 预审结果与表单修复（2026-12-01 追加）", 1)
    para(doc, "来源：用户反馈「预审结果不显示」「点先做合规预检后填写的信息被清空」。"
              "用户四项选择：结果在按钮下方原位展开；切视图/刷新保留表单；宽松预审但不强制提交；"
              "把分工追加进这四份任务书。下述为基础实现现状，队员负责复核与扩展，不得重复实现。")
    grid(doc, [
        ["项", "已落地口径"],
        ["结果展示", "结果框移到「先做合规预检」按钮正下方（form 内），展开后自动滚动定位并高亮 1.2 秒；状态栏成功/错误锁定 8 秒，地图提示在锁定期内不再覆盖结论。"],
        ["表单保留", "切视图不再 resetForm；输入/选区变更 200ms 防抖写入 sessionStorage 键 das.applicant.form.v1；登录进入时优先恢复；编辑草稿时不写缓存；保存草稿或提交后清缓存；新增「清空表单」按钮连选区一起清空。"],
        ["预审门槛", "预审用 collectFormLoose()：必填缺失时用合法占位，只让几何/时段规则生效；保存草稿与提交仍走严格 collectForm()。判定真源仍是 backend/compliance/rules.py。"],
        ["验证现状", "npm test 61/61；npm run verify:precheck-form 8/8（浏览器实测 8 项）；npm run build 双入口成功；补充回归不计入 14 条固定门禁。"],
    ], size=9, fill_first_col=True)

    h(doc, "1. 红线与开发约定", 1)
    for i, r in enumerate(REDLINES, 1):
        para(doc, f"{i}. {r}")

    h(doc, "2. 本块任务", 1)
    for i, blk in enumerate(blocks, 1):
        h(doc, f"2.{i} □ {blk['title']}", 2)
        label(doc, "目的：", blk["goal"])
        label(doc, "输入 / 参考：", "；".join(blk["inputs"]))
        grid(doc, [["步骤", "操作", "产出 / 判断"]] + blk["steps"], size=8.5)
        label(doc, "验收判据：", "")
        for d in blk["dod"]:
            para(doc, "  □ " + d, size=9.5)
        if blk.get("code"):
            label(doc, "关键代码 / 字段：", "")
            grid(doc, [["位置", "要点"]] + blk["code"], size=8.5)
        if blk.get("align"):
            label(doc, "跨成员对齐：", "")
            for a in blk["align"]:
                para(doc, "  - " + a, size=9.5)
        if blk.get("pitfalls"):
            label(doc, "易踩坑：", "")
            for p in blk["pitfalls"]:
                para(doc, "  - " + p, size=9.5)
        label(doc, "产物路径：", blk["artifact"])

    h(doc, "3. 准出与验收", 1)
    grid(doc, [["#", "命令", "基线"]] + REGRESSION, size=8.5)
    para(doc, REG_ORDER)
    h(doc, "4. 交付与流转", 1)
    label(doc, "完成记录：", "在 output/四人开发/ 下建本侧完成记录 md，逐项回填勾选与实测数字，不写「已完成」空话。")
    label(doc, "提交流程：", "feature 分支 → 本地自测 → A 评审 → 合入 main → 推送 origin/main。")
    label(doc, "会签：", "任务书末尾签字栏用岗位代号 +（待签署），不写真实姓名。")
    doc.add_paragraph()
    grid(doc, [
        ["角色", "签名", "日期", "结论"],
        [f"{role['code']}（主责）", "（待签署）", "", ""],
        ["A（评审）", "（待签署）", "", ""],
    ], size=9)
    out = ROOT / f"{role['code']}_任务书_{doc_no}.docx"
    doc.save(out)
    print("saved", out.name)
    return out


# ---------------------------------------------------------------- A

A_BLOCKS = [
    dict(
        title="冻结口径与跨块对齐",
        goal="把两轮问答确认的口径写成唯一事实源，避免 B/C/D 各自理解偏差。",
        inputs=["本任务书 §0 需求口径", "用户 2026-12-01 两轮问答结论"],
        steps=[
            ["1", "复核 §0 口径与代码现状（现有 cancel 软标记、OperationLog 独立表、IsAdmin 权限类）",
             "确认无遗漏；有疑点先问用户再动笔"],
            ["2", "在本目录建 _事实基线.md，逐条抄录 §0 口径并列出现有代码落点",
             "基线文件可作为 B/C/D 的唯一引用来源"],
            ["3", "与 B 对齐 /cancel-hard/ 入出参、与 D 对齐前端按钮文案与弹窗字段、与 C 对齐通知与统计影响",
             "三方确认记录写入基线文件末尾"],
        ],
        dod=["□ _事实基线.md 含全部 10 条口径与三人对齐记录。", "□ 口径变更须经用户确认，不得由队员自行决定。"],
        align=["B：接口名、状态码、审计 detail 字段。", "C：站内通知对象与统计口径。", "D：按钮文案与原因输入框。"],
        artifact="output/四人开发/取消申请与审核员管理_任务书_20261201/_事实基线.md",
    ),
    dict(
        title="契约与 FR 追踪升级",
        goal="把新接口与新能力登记进契约和 FR 矩阵，保持文档与代码一致。",
        inputs=["output/四人开发/api-contract.md（V1.1）", "output/四人开发/fr-trace.md", "B 提供的入出参实测"],
        steps=[
            ["1", "契约升版 V1.2：主表新增 /cancel-hard/、/auth/reviewers/（POST/GET）、/auth/reviewers/{id}/activate|deactivate/",
             "登记 method/path/权限/成功码/错误码/入出参"],
            ["2", "端点映射表追加对应行（原 31 行 → 34 行），注明与既有 /cancel/ 并存",
             "行数与代码 urls.py 注册一致"],
            ["3", "FR 追踪新增 FR-028（取消申请）、FR-029（管理员维护审核员），回填代码落点与验证方式",
             "FR 矩阵 28 条，覆盖状态与责任标注"],
            ["4", "前端覆盖矩阵同步 FR-028/029 的 D 侧落点", "前端视角统计更新"],
        ],
        dod=["□ 契约 V1.2 无 TODO，主表与映射行数一致。", "□ FR-028/029 有代码落点与验证命令。", "□ 不改判定真源 rules.py。"],
        pitfalls=["别把新接口写成对现有 /cancel/ 的替换说明；二者并存。"],
        artifact="output/四人开发/api-contract.md（V1.2）、fr-trace.md、前端覆盖矩阵.md",
    ),
    dict(
        title="手册更新与全量门禁复核",
        goal="让最终用户看得懂新功能，并确认 352/352 基线不退化。",
        inputs=["output/用户使用手册_20261130/content/用户使用手册.md", "B/C/D 完成记录"],
        steps=[
            ["1", "手册新增「取消申请」与「审核员管理」两节，含操作步骤、权限、错误提示、截图占位",
             "内容稿更新；不重排 docx（新版手册保持独立交付）"],
            ["2", "运行 14 条门禁（按固定顺序）", "352/352 全绿；新增测试项按实际数字更新基线"],
            ["3", "做一次真实 HTTP + 浏览器闭环抽测：取消→审计→通知、建审核员→停用→登录失败",
             "抽测记录写入完成记录"],
            ["4", "汇总四人完成记录，写 A 复核结论", "复核结论 md 入库"],
        ],
        dod=["□ 手册内容稿含两节新功能。", "□ 门禁全绿且数字与文档一致。", "□ 抽测数据已清理（0 残留申请/测试账号）。"],
        artifact="output/用户使用手册_20261130/content/用户使用手册.md、output/四人开发/A复核_取消申请与审核员管理.md",
    ),
    dict(
        title="FR-030 预审修复的文档同步与门禁复核",
        goal="把已落地的预审/表单修复纳入文档与门禁口径，避免队员重复实现或照旧数字验收。",
        inputs=["frontend/applicant.html、src/views/applicant-portal.js、src/applicant.css（A 已落地）",
                "frontend/tests/precheck-form.test.js、scripts/verify-precheck-form.mjs",
                "README.md、前端 README.md、fr-trace.md、前端覆盖矩阵.md、手册内容稿"],
        steps=[
            ["1", "契约补一段 FR-030 说明：明确不新增接口，precheck 仍用既有 POST /api/precheck/，前端只做展示与表单暂存",
             "端点表与状态码不变"],
            ["2", "FR 追踪登记 FR-030；FR-028/029 继续预留给取消申请与审核员管理，不抢号",
             "当前 FR 追踪 28 条，后续新需求补齐后 30 条"],
            ["3", "前端覆盖矩阵、README、测试报告、手册内容稿同步 61/61 与 8/8、结果原位展开与表单保留行为",
             "文档数字与实测一致"],
            ["4", "按固定顺序跑 14 条门禁 + F11 补充回归，确认 358/358；抽测后清理申请与账号",
             "A 复核记录写明实测数字与残留计数"],
        ],
        dod=["□ FR-030 已登记且不伪装成后端新接口。", "□ 文档无 55/55、352/352 等旧数字。",
             "□ 14 条门禁 358/358、F11 8/8；无残留申请/测试账号。"],
        pitfalls=["不要改 rules.py 或新增第二套预审判定；FR-030 是交互/表单层修复。",
                  "verify:precheck-form 是补充回归，不挤进 14 条固定门禁。"],
        align=["B：确认宽松载荷不触发 400。", "C：确认占位值不影响 CMP-* 判定。", "D：按复核清单扩展前端回归。"],
        artifact="output/四人开发/A复核_FR-030预审修复.md",
    ),
]

# ---------------------------------------------------------------- B

B_BLOCKS = [
    dict(
        title="实现 POST /api/applications/{id}/cancel-hard/",
        goal="新增硬删除取消接口，满足原因必填、本人/管理员权限、并发安全、独立审计与通知。",
        inputs=["backend/applications/views.py（_owner_action / _advisory_lock）",
                "backend/applications/services/transition.py（现有 cancel 迁移，不复用）",
                "backend/audit/services.py（log_action）", "backend/compliance/models.py（notify）"],
        steps=[
            ["1", "在 FlightApplicationViewSet 新增 @action(detail=True, methods=['post'], url_path='cancel-hard', permission_classes=[IsAuthenticated])",
             "路由 /api/applications/{id}/cancel-hard/ 可达"],
            ["2", "权限校验：applicant_id != request.user.pk 且 not is_admin → PermissionDenied(403)；is_reviewer 但非 admin 同样 403",
             "reviewer 调用返回 403"],
            ["3", "读取 cancel_reason，strip 后为空或 >200 字 → ValidationError(400)", "无原因返回 400"],
            ["4", "范围校验：状态为 submitted/approved/rejected/returned/expired 允许；draft 返回 400 提示改用删除草稿",
             "draft 调本接口 400"],
            ["5", "在 transaction.atomic() 内取 advisory lock（LOCK_APPLICATION + pk），select_for_update 重读申请",
             "并发交叉不产生脏数据"],
            ["6", "先收集审计明细（title / application_no / status_before / attachments 列表含 sha256）与通知对象，再删除物理附件文件与 Attachment 记录、ReviewRecord、申请单",
             "库中申请与附件计数归零；磁盘文件清理"],
            ["7", "删除后 log_action(action='application.cancel_hard', actor=request.user, target_type='applications.flightapplication', target_id=str(pk), detail={...})",
             "OperationLog 新增一条且不被级联删除"],
            ["8", "发站内通知（本人取消→管理员+审核人员；管理员代取消→本人+管理员），level=WARN",
             "通知内容含标题、受理号、取消原因、操作人"],
            ["9", "返回 200 {detail, id, application_no, status_before, cancelled_at}",
             "响应可反序列化"],
        ],
        dod=["□ POST 无 cancel_reason → 400；draft → 400；reviewer → 403；他人申请 → 403。",
             "□ submitted/approved/rejected/returned/expired 五态均可取消成功。",
             "□ 申请单、附件记录、ReviewRecord 删除；磁盘附件文件删除。",
             "□ OperationLog 保留且 detail 字段齐全；通知按对象送达。",
             "□ 全程事务 + advisory lock；并发测试不产生孤儿数据。"],
        code=[
            ["detail JSON", "cancel_reason / status_before / application_no / title / attachments[{id,original_name,sha256}] / operator_role / operator_username"],
            ["错误码", "400 缺原因或草稿 / 401 未登录 / 403 非本人非管理员 / 404 不存在"],
            ["通知标题", "申请「{title}」已取消（{application_no}）"],
        ],
        pitfalls=[
            "删除物理文件用 attachment.file.delete(save=False) 前先记录 sha256 与 original_name，删库后无法再读。",
            "log_action 的 target 传实例会被级联影响；用 target_type/target_id 字符串显式传。",
            "现有 /cancel/ 软标记接口不要改，保持既有用例通过。",
        ],
        align=["A：入出参与错误码回填契约 V1.2。", "C：通知对象与统计口径。", "D：前端按钮与原因弹窗字段名。"],
        artifact="output/四人开发/B完成记录_取消申请.md",
    ),
    dict(
        title="实现管理员审核员管理接口",
        goal="仅管理员可创建审核员、停用/启用，最小字段、立即可用。",
        inputs=["backend/accounts/views.py（RegistrationAdminView 等）", "backend/airshow/permissions.py（IsAdmin）",
                "backend/accounts/serializers.py", "backend/airshow/urls.py"],
        steps=[
            ["1", "新增 ReviewerCreateSerializer：username / password / real_name，用户名唯一性校验（复用 User 模型约束），密码 write_only",
             "序列化器校验失败返回 400，密码不出参"],
            ["2", "新增 ReviewerManageView（GET 列表 / POST 创建），permission_classes=[IsAuthenticated, IsAdmin]",
             "reviewer 调用 403；admin 可创建"],
            ["3", "创建时 User.objects.create_user(..., role=reviewer, is_active=True, registration_status=approved, user_type=personal)",
             "新账号可直接登录内部工作台"],
            ["4", "新增 ReviewerStatusView（POST /auth/reviewers/{id}/activate|deactivate/），permission_classes=[IsAdmin]",
             "停用后 token 生效但接口拒绝；重新启用恢复"],
            ["5", "每次创建/停用/启用写 OperationLog（action=account.reviewer.create/deactivate/activate，detail 含目标用户名与操作）",
             "操作日志可见"],
            ["6", "在 urls.py 注册路由并更新文件头注释与契约编号",
             "路由可达；文档登记一致"],
        ],
        dod=["□ reviewer 调用 403；admin 调用成功。", "□ 创建账号 role=reviewer、is_active=True、可直接登录。",
             "□ 停用后无法登录/访问，启用后恢复。", "□ 密码字段不出现在任何响应。", "□ 三个动作均有 OperationLog。"],
        code=[
            ["端点", "GET/POST /api/auth/reviewers/；POST /api/auth/reviewers/{id}/deactivate/；POST /api/auth/reviewers/{id}/activate/"],
            ["is_admin 判定", "role=admin 或 is_superuser；is_staff 不算管理员（见 accounts.models.User.is_admin）"],
        ],
        pitfalls=[
            "不要复用 RegisterSerializer（它会强制 role=applicant、is_active=False、走注册审核）。",
            "停用用 is_active，不改 registration_status；否则会与注册审核状态混淆。",
        ],
        align=["A：契约端点表。", "D：前端表单字段与状态切换按钮。"],
        artifact="output/四人开发/B完成记录_审核员管理.md",
    ),
    dict(
        title="后端测试与数据清理",
        goal="补单测覆盖权限/状态/审计/通知/停用启用，测后无残留。",
        inputs=["backend/accounts/tests.py", "backend/applications/tests.py"],
        steps=[
            ["1", "在 accounts/tests.py 新增审核员管理测试：reviewer 403、admin 创建成功、停用/启用、密码不出参、日志落库",
             "≥6 项新断言"],
            ["2", "在 applications/tests.py 新增取消测试：五态成功、draft 400、无原因 400、他人/reviewer 403、附件与日志/通知断言",
             "≥8 项新断言"],
            ["3", "测试用 setUp/tearDown 建数据并清理，测试账号与应用不留库",
             "测试后 0 残留"],
        ],
        dod=["□ 新增断言全部通过；test accounts compliance applications 100+ 项全绿。",
             "□ 测试不依赖 F9 残留申请，不污染 verify_demo/verify_api。"],
        align=["A：门禁基线数字更新。"],
        artifact="output/四人开发/B完成记录_测试.md",
    ),
    dict(
        title="复核宽松预审载荷的后端兼容性",
        goal="确认前端 collectFormLoose() 的占位载荷能被既有 /api/precheck/ 正常受理，不复制判定逻辑。",
        inputs=["backend/compliance/views.py（PrecheckView）", "backend/compliance/serializers.py",
                "frontend/src/views/applicant-portal.js（collectFormLoose）"],
        steps=[
            ["1", "用最小占位载荷（标题「未命名表演项目」、数量/高度兜底、无机型时 drones 为空）请求 /api/precheck/",
             "返回 200 且 findings 结构完整"],
            ["2", "确认占位值只影响文案，不新增或绕过 C-xx / CMP-* 规则",
             "rules.py 零改动；错误码仍 400/401"],
            ["3", "若发现 400，只在视图/序列化器层做兼容并补 1 条测试，不放宽判定真源",
             "补测账号与申请测后清理"],
        ],
        dod=["□ 宽松载荷实测 200；结论写入 B 完成记录。", "□ rules.py 零 diff；无遗留申请。"],
        pitfalls=["不要把「宽松预审」误解为后端放宽必填校验；提交仍由前端严格校验 + 后端既有校验负责。"],
        align=["A：契约说明不新增端点。", "D：字段名与占位口径一致。"],
        artifact="output/四人开发/B完成记录_FR-030预审兼容.md",
    ),
]

# ---------------------------------------------------------------- C

C_BLOCKS = [
    dict(
        title="评估取消硬删除对合规统计与冲突检测的影响",
        goal="确认删除已批复申请后，KPI / 大屏 / 空域利用率 / 未来 7 日计划口径如何变化，不改判定真源。",
        inputs=["backend/compliance/services.py（KPI / analytics / command_center 聚合）",
                "backend/compliance/rules.py（判定真源，只读）",
                "frontend/src/views/console.js（KPI 展示）"],
        steps=[
            ["1", "列出所有以 applications 表为数据源的统计：近 7 日趋势、风险分布、空域利用率、未来 7 日起飞计划、待审队列",
             "清单含函数/查询位置"],
            ["2", "判定硬删除后这些统计是否自动排除该申请（直接查表则自动排除）",
             "给出结论；无需改代码则明确写「无需改动」"],
            ["3", "确认 conflict.check_conflicts() 是否会把已删除申请计入冲突：按查询逻辑应为否",
             "结论写入完成记录，若有残留缓存/快照字段需列出"],
            ["4", "确认站内通知与操作日志不参与合规判定（仅展示）",
             "结论写入完成记录"],
        ],
        dod=["□ 影响面清单完整，每项有「需改/无需改」结论与依据。",
             "□ rules.py 零改动；未新增第二套判定入口。",
             "□ 结论经 B 确认与实现一致。"],
        pitfalls=["不要借机调整风险阈值或 CMP 规则；本块只评估与记录。"],
        align=["B：确认删除后查询自动排除，无需在接口层加过滤。", "A：结论回填契约变更说明。"],
        artifact="output/四人开发/C完成记录_取消影响评估.md",
    ),
    dict(
        title="站内通知文案与审计明细字段会签",
        goal="统一通知对象、标题、等级与审计 detail 字段口径，避免 B/D 各写一套。",
        inputs=["backend/compliance/models.py（Notification / notify）",
                "本任务书 §0 需求口径"],
        steps=[
            ["1", "定稿两类通知文案（本人取消 / 管理员代取消），含标题、正文模板、level",
             "文案表写入完成记录"],
            ["2", "会签 OperationLog.detail 字段：cancel_reason / status_before / application_no / title / attachments / operator_role / operator_username",
             "字段名与 B 实现一致"],
            ["3", "会签停用审核员是否发通知给本人（建议发 WARN 通知）",
             "结论写入基线，B/D 按此实现"],
        ],
        dod=["□ 文案表与字段表齐全；B/D 已按此实现或确认一致。"],
        align=["B：按文案表实现 notify。", "D：前端展示文案与之一致。"],
        artifact="output/四人开发/C完成记录_通知与审计会签.md",
    ),
    dict(
        title="确认宽松预审不引入第二判定真源",
        goal="核验 FR-030 的占位值不改变风险分级、CMP-* 规则、KPI 与大屏统计口径。",
        inputs=["backend/compliance/rules.py（只读）", "frontend/src/views/applicant-portal.js（collectFormLoose / renderReport）"],
        steps=[
            ["1", "逐项核对占位字段（标题、数量、高度、机型缺省）进入规则后的影响",
             "结论表写明「仅文案占位 / 不影响判定」或例外"],
            ["2", "确认前端 renderReport 只归一化展示 PASS/WARN/BLOCK，不复制阈值或规则",
             "75/55/30 阈值仍只在后端规则真源"],
            ["3", "结论并入 C 完成记录，供 A 回填契约 FR-030 说明",
             "rules.py 零改动"],
        ],
        dod=["□ 结论表齐全且 B/D 已确认。", "□ 无第二判定入口；rules.py 零 diff。"],
        pitfalls=["不要借机调整 75/55/30 或 CMP-* 文案；本块只确认不回归。"],
        align=["A：回填 FR-030 说明。", "B：宽松载荷兼容结论。"],
        artifact="output/四人开发/C完成记录_FR-030真源确认.md",
    ),
]

# ---------------------------------------------------------------- D

D_BLOCKS = [
    dict(
        title="申请者门户：取消申请（硬删除）入口",
        goal="在「我的申请」列表与详情中增加取消按钮，弹窗收集原因，调用新接口。",
        inputs=["frontend/src/views/applicant-portal.js（renderList / handleAction / availableActions）",
                "frontend/src/api/applications.js（applicationService）",
                "frontend/src/api/applications.js（availableActions 函数）"],
        steps=[
            ["1", "在 api/applications.js 新增 cancelHard: (id, reason) => client.post(`${APP}${id}/cancel-hard/`, { cancel_reason: reason })",
             "服务方法可用"],
            ["2", "在 availableActions() 新增 canCancelHard：非 draft 且 isOwner（本人或管理员）为真",
             "草稿不出现该按钮"],
            ["3", "renderList 与详情操作区新增「取消申请（删除）」按钮，与现有「撤销申请」按钮并列且文案明确区分",
             "两个按钮语义不混淆"],
            ["4", "点击后弹窗：文本域必填、≤200 字、显示警告「删除后不可恢复，仅保留独立审计记录」；取消/确认两按钮",
             "空原因不能提交；提示文案齐全"],
            ["5", "提交调用 cancelHard，成功后 notify('申请已取消，记录已删除')、loadMine() 刷新、关闭详情；失败按 400/403 显示对应文案",
             "错误提示不出现 undefined"],
        ],
        dod=["□ 五态显示按钮；draft 不显示。", "□ 原因必填校验生效；空原因不发请求。",
             "□ 成功后列表刷新、详情关闭、通知文案正确。", "□ reviewer 账号看到按钮但提交返回 403 有明确提示。"],
        code=[
            ["按钮文案", "撤销申请（软标记，保留） / 取消申请（删除）本需求新增"],
            ["错误文案", "400：请填写取消原因或草稿请使用删除草稿；403：只能操作本人创建的申请或需管理员权限"],
        ],
        pitfalls=["不要改现有 canCancel（submitted 软撤销）的判断，否则破坏既有测试。",
                  "弹窗不要用 window.prompt（样式与移动端体验差），用页面内 modal 或复用现有表单样式。"],
        align=["B：字段名 cancel_reason 与状态码。", "C：通知文案一致性。"],
        artifact="output/四人开发/D完成记录_取消申请前端.md",
    ),
    dict(
        title="内部工作台：管理员审核员管理卡片",
        goal="管理员可在运行概览创建审核员、查看列表、停用/启用；非管理员不可见。",
        inputs=["frontend/index.html（运行概览面板）",
                "frontend/src/views/account-review.js（注册审核卡片，作为结构参考）",
                "frontend/src/main.js（视图挂载与 leave）", "frontend/src/console.css"],
        steps=[
            ["1", "在 index.html 运行概览新增「审核员管理」卡片，含表单（用户名/密码/姓名）、列表（用户名/姓名/状态/操作按钮）",
             "DOM 结构与注册审核卡片风格一致"],
            ["2", "新增 src/views/reviewer-management.js：mountReviewerManagement({ client, me })，仅 isAdmin 时显示与加载",
             "reviewer 登录时卡片隐藏"],
            ["3", "实现创建、停用、启用三个动作，调用 B 提供的接口；列表刷新与错误提示",
             "三步操作闭环"],
            ["4", "在 main.js 挂载并在 activate/leave 中调用（注意 PANEL_IDS 显式映射，勿用字符串拼接）",
             "切换视图无叠加/残留"],
            ["5", "补 console.css 样式，沿用现有变量与配色", "浅深主题一致"],
        ],
        dod=["□ admin 可见并可使用；reviewer 不可见。", "□ 创建/停用/启用三动作成功与失败文案明确。",
             "□ 视图切换无面板叠加；无 undefined 文本。"],
        pitfalls=["面板 id 必须用 main.js 的 PANEL_IDS 显式映射，不能用 `${view}Panel` 拼接。",
                  "不要把申请者门户 applicant.html 混入管理员卡片。"],
        align=["B：接口路径与字段。", "A：契约与手册截图。"],
        artifact="output/四人开发/D完成记录_审核员管理前端.md",
    ),
    dict(
        title="前端测试与截图",
        goal="补单测与浏览器回归，证明双入口与角色守卫未被破坏。",
        inputs=["frontend/tests/", "frontend/scripts/verify-console.mjs", "frontend/scripts/verify-portals.mjs"],
        steps=[
            ["1", "在 tests/ 新增源码级单测：cancelHard 调用参数、canCancelHard 状态覆盖、审核员表单字段与角色守卫",
             "≥6 项新断言"],
            ["2", "扩展 verify:console：admin 登录可见审核员卡片、reviewer 不可见、取消按钮文案存在",
             "断言通过"],
            ["3", "补拍两张截图到 output/界面预览/（取消弹窗、审核员管理卡片）",
             "截图清晰；临时账号测后清理"],
        ],
        dod=["□ npm test ≥61/61。", "□ verify:console ≥23/23、verify:portals 10/10。",
             "□ 临时测试数据已清理。"],
        align=["A：截图用于手册更新。"],
        artifact="output/四人开发/D完成记录_测试与截图.md",
    ),
    dict(
        title="复核并扩展 FR-030 预审/表单修复",
        goal="确认 A 已落地的前端修复在四人合并后仍成立，并补充浏览器回归与截图。",
        inputs=["frontend/applicant.html、src/applicant.css、src/views/applicant-portal.js（A 已落地）",
                "frontend/tests/precheck-form.test.js、scripts/verify-precheck-form.mjs"],
        steps=[
            ["1", "复核结果框位于 apBtnPrecheckForm 之后、form 之内，展开有滚动与高亮；状态栏 8 秒锁定",
             "README/手册描述与界面一致"],
            ["2", "复核切视图保留、sessionStorage 恢复、草稿/提交后清缓存、显式清空连选区清空；编辑草稿时缓存不覆盖服务端",
             "五条路径浏览器实测通过"],
            ["3", "复核预审走 collectFormLoose()、提交/草稿走 collectForm()，错误提示不出现 undefined",
             "宽松场景可出报告，严格提交仍拦必填"],
            ["4", "扩展 verify:precheck-form 至四人合并后的构建产物，并补两张截图（预审结果原位展开、清空按钮）到 output/界面预览/",
             "verify:precheck-form 8/8；截图清晰，临时账号清理"],
        ],
        dod=["□ npm test 61/61；verify:precheck-form 8/8；npm run build 成功。",
             "□ 截图已补且无临时账号残留。", "□ 未重复实现 A 已交付的修复，只做复核与扩展。"],
        pitfalls=["不要恢复 setView('new') 里的 resetForm()，否则表单保留回归立刻失败。",
                  "不要把 verify:precheck-form 加进 14 条门禁脚本列表。"],
        align=["A：复核结论与手册截图。", "B：宽松载荷字段。", "C：展示文案不复制判定阈值。"],
        artifact="output/四人开发/D完成记录_FR-030复核与截图.md",
    ),
]

# ---------------------------------------------------------------- 总览

def build_overview():
    doc = Document()
    setup(doc, landscape=False)
    header_footer(doc.sections[0], "派工总览 · 取消申请与审核员管理")
    for _ in range(2):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = 1
    from build_task_cards import set_run_font, HEAD_FONT, ASCII_HEAD, ACCENT
    set_run_font(p.add_run(PROJECT), size=18, bold=True, east=HEAD_FONT,
                 ascii_font=ASCII_HEAD, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = 1
    set_run_font(p.add_run("取消申请与审核员管理 · 4 人派工总览"), size=22, bold=True,
                 east=HEAD_FONT, ascii_font=ASCII_HEAD, color=ACCENT)
    doc.add_paragraph()
    grid(doc, [
        ["项目", "内容"],
        ["文档编号", "DAS-CXL-000"],
        ["版本 / 日期", f"{VERSION} / {DATE}"],
        ["编制单位", UNIT],
        ["密级", SECRET],
        ["验收基线", BASELINE],
    ], size=9.5, fill_first_col=True)

    h(doc, "1. 本轮需求与确认口径", 1)
    para(doc, "来源：用户 2026-12-01 提出两项新需求并经两轮问答确认。四份任务书以 §0 口径为唯一事实源。")
    grid(doc, [
        ["编号", "需求", "一句话口径"],
        ["R1", "取消申请", "已上交申请（含已批复）可取消；硬删除申请及附件，写独立 OperationLog 存原因，发站内通知，本人或管理员可操作。"],
        ["R2", "审核员管理", "管理员在前端最小字段创建审核员，并可停用/启用；reviewer 无权。"],
        ["R3", "预审结果与表单修复（FR-030）", "结果在按钮下方原位展开并高亮；切视图/刷新不丢表单；预审用宽松载荷、提交仍严格；提供显式清空。A 已落地基础修复，队员按 §6 复核与扩展。"],
    ], size=9, fill_first_col=True)

    h(doc, "2. 四人分工与依赖", 1)
    grid(doc, [
        ["成员", "职责定位", "本轮任务", "产物"],
        ["A", "组长 / 架构 / 集成 / 文档 / 门禁", "冻结口径、契约 V1.2、FR-028/029/030、手册更新、全量门禁与复核", "_事实基线.md、api-contract.md、fr-trace.md、完成记录"],
        ["B", "后端接口 / 数据库 / 测试", "/cancel-hard/、审核员 CRUD 接口、OperationLog、通知、后端测试；复核宽松预审载荷不 400", "views.py、serializers.py、urls.py、accounts/tests.py"],
        ["C", "合规规则 / 真源 / 会签", "评估硬删除影响、会签通知与审计字段；确认宽松预审不引入第二判定真源", "C 完成记录 3 份；rules.py 零改动"],
        ["D", "前端 / UI / 浏览器回归", "取消弹窗、审核员卡片、FR-030 前端修复复核与扩展、单测与截图", "applicant-portal.js、applicant.html、reviewer-management.js、tests/"],
    ], size=8.5, fill_first_col=True)
    para(doc, "依赖关系：A 冻结口径 → B/C/D 并行开工；B 接口就绪后 D 联调；C 会签结论供 B/D 对齐文案；"
              "四方完成记录齐备后 A 统一回归并合入 main。新增测试项使门禁由 352/352 上调，以实测数字为准。")

    h(doc, "3. 关键决策记录", 1)
    grid(doc, [
        ["决策点", "用户选择", "影响"],
        ["取消范围", "已上交申请均可取消（含已批复）", "五态可取消；draft 走原删除草稿"],
        ["取消行为", "删申请，留独立审计", "物理删除申请/附件/审核记录；OperationLog 保留"],
        ["留痕方式", "原因 + 通知 + 日志", "cancel_reason 必填；两类通知；detail JSON 审计"],
        ["取消权限", "本人 + 管理员", "reviewer 403"],
        ["审核员创建", "直接新建最小字段", "不走注册审核；立即可用"],
        ["审核员管理", "添加 + 停用/启用", "不提供删除/改密；停用用 is_active"],
        ["任务分工", "沿用 A/B/C/D 四人", "四份独立 docx 任务书"],
        ["FR-030 结果展示", "按钮下方原位展开 + 自动滚动高亮", "状态栏锁定 8 秒，地图提示不再覆盖预审结论"],
        ["FR-030 表单保留", "切视图不清空 + sessionStorage 恢复 + 显式清空", "提交/保存草稿后清缓存，编辑草稿时以服务端为准"],
        ["FR-030 预审门槛", "宽松预审、不强制提交", "缺失必填项用合法占位；提交仍走严格 collectForm()"],
        ["任务书更新方式", "修订现有 4 份 docx", "不另起补充册；事实基线同步追加 K-11~K-14"],
    ], size=9, fill_first_col=True)

    h(doc, "4. 红线摘要", 1)
    for i, r in enumerate(REDLINES, 1):
        para(doc, f"{i}. {r}", size=9.5)

    h(doc, "5. 验收命令（固定顺序）", 1)
    grid(doc, [["#", "命令", "基线"]] + REGRESSION, size=8)
    para(doc, REG_ORDER)

    h(doc, "6. FR-030 预审与表单修复追加分工", 1)
    grid(doc, [
        ["成员", "追加任务", "验收要点"],
        ["A", "契约 FR-030 说明、FR 追踪与覆盖矩阵、README/测试报告/手册口径、门禁基线 358/358 复核", "FR 追踪含 FR-030；文档无旧数字；14 条全绿"],
        ["B", "确认 /api/precheck/ 对宽松载荷稳定返回 200/规则结论，不新增判定入口", "后端不改 rules.py；必要时补 1 条视图测试"],
        ["C", "确认宽松占位不改变 CMP-* 判定、KPI 与大屏口径", "rules.py 零改动；结论写入 C 完成记录"],
        ["D", "复核前端修复并扩展浏览器回归、补两张截图", "verify:precheck-form 8/8；npm test 61/61"],
    ], size=8.5, fill_first_col=True)
    para(doc, "现状：A 已按用户 2026-12-01 四项选择落地代码（结果原位展开、切视图保留、宽松预审、显式清空），"
              "队员任务为复核、补充测试与文档同步，避免重复实现。")

    h(doc, "7. 交付物清单", 1)
    grid(doc, [
        ["文件", "说明"],
        ["00_派工总览.docx", "本文件"],
        ["A_任务书_DAS-CXL-001.docx", "A 侧：口径 / 契约 / FR / 手册 / 门禁"],
        ["B_任务书_DAS-CXL-002.docx", "B 侧：两个后端接口 + 测试"],
        ["C_任务书_DAS-CXL-003.docx", "C 侧：影响评估 + 文案会签"],
        ["D_任务书_DAS-CXL-004.docx", "D 侧：两处前端入口 + 测试截图"],
        ["_事实基线.md", "四份任务书共用的口径事实源"],
    ], size=9, fill_first_col=True)
    out = ROOT / "00_派工总览.docx"
    doc.save(out)
    print("saved", out.name)
    return out


def main():
    roles = [
        ("A", "组长", "架构 / 集成 / 文档 / 门禁", A_BLOCKS, "DAS-CXL-001", "A 组长"),
        ("B", "后端", "接口 / 数据库 / 测试", B_BLOCKS, "DAS-CXL-002", "A 组长"),
        ("C", "合规", "规则真源 / 影响评估 / 会签", C_BLOCKS, "DAS-CXL-003", "A 组长"),
        ("D", "前端", "双门户 UI / 浏览器回归", D_BLOCKS, "DAS-CXL-004", "A 组长"),
    ]
    paths = [build_overview()]
    for code, name, duty, blocks, no, author in roles:
        paths.append(build_doc({"code": code, "name": name, "duty": duty}, blocks, no, author))
    # 校验
    from docx import Document as D
    for p in paths:
        d = D(p)
        assert len(d.tables) >= 4, f"{p.name} 表格不足"
        assert len([x for x in d.paragraphs if x.style.name.startswith('Heading')]) >= 5
    print("OK", len(paths), "docs")


if __name__ == "__main__":
    main()
