# -*- coding: utf-8 -*-
"""生成第2批 9 张可执行任务卡 docx + 1 张索引看板。

口径：output/四人开发/第2批任务清单.md（已定稿，2026-11-28）
分工：按实际 4 人 A/B/C/D 派工；卡内保留「原岗位映射」列以便追溯 7 岗位口径。
版式：复用一期 build_task_cards.py 的字体 / 表格 / 页眉页脚实现。

用法：python output/四人开发/第2批任务卡/build_batch2_cards.py
产物：本目录下 10 份 docx（不改动一期任务卡与 11 份正式交付文档）
"""
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "四人任务卡"))
from build_task_cards import (  # noqa: E402
    BODY_FONT, HEAD_FONT, ASCII_HEAD, ACCENT, set_run_font,
    setup, header_footer, h, para, label, grid, PROJECT, UNIT,
)

VERSION = "V1.0"
DATE = "2026-11-28"
SECRET_LEVEL = "内部公开"
MASTER = "output/四人开发/第2批任务清单.md（已定稿，2026-11-28）"
BASELINE = "main 分支本期收官基线（T-A01~T-A10 已合入，G1~G5 全绿，310/310）"

GATE_NOTE = (
    "第2批阶段用 P2-S1（准备）→ P2-S2（实现）→ P2-S3（验收），闸门 P2-G1/G2/G3。"
    "第2批所有代码改动仍须在 feature 分支完成并走 PR Review；"
    "任何一块都不得破坏本期 13 条回归命令（见附录）。"
)

REGRESSION = [
    ["#", "命令", "本期基线"],
    ["B1", "docker compose exec -T backend python manage.py test compliance applications -v 1", "77/77"],
    ["B2", "docker compose exec -T backend python manage.py verify_demo", "14/14"],
    ["B3", "docker compose exec -T backend python manage.py verify_api", "20/20"],
    ["B4", "docker compose exec -T backend python manage.py verify_reference", "36/36"],
    ["F1", "npm test", "51/51"],
    ["F2", "npm run build", "构建成功"],
    ["F3", "npm run verify:closure", "32/32"],
    ["F4", "npm run verify:ui", "18/18"],
    ["F5", "npm run verify:flow", "20/20"],
    ["F6", "npm run verify:boot", "8/8"],
    ["F7", "npm run verify:console", "18/18"],
    ["F8", "npm run verify:portals", "10/10"],
    ["F9", "npm run verify:approval（放最后，跑完清理残留申请）", "6/6"],
]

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


def C(cid, owner, duty, doc_no, stage, effort, deps, title, source, origin,
      collab, one, inputs, align, steps, trouble, handoff, dod, artifact):
    return dict(id=cid, owner=owner, duty=duty, doc_no=doc_no, stage=stage,
                effort=effort, deps=deps, title=title, source=source, origin=origin,
                collab=collab, one=one, inputs=inputs, align=align, steps=steps,
                trouble=trouble, handoff=handoff, dod=dod, artifact=artifact)


CARDS = [
    C(
        "B2-01", "B", "后端接口 / 数据 / 状态 / 权限（兼运维、DBA）", "DAS-TC2-01",
        "P2-S1", "2d", "本期 main 基线；output/四人开发/生产化提案.md",
        "生产化部署：gunicorn + Nginx + HTTPS + compose.prod",
        "R05 生产化缺口（P1 顺延项）", "BE-B（B）", "A（门禁复核）、C（回归配合）",
        "把开发用的 runserver 换成容器内 gunicorn + Nginx 反代，并给出可一键起停的生产 compose 文件。",
        [
            "已拉取最新 main；本机 Docker Desktop 运行中。",
            "生产化提案.md §2~§4 的进程 / 路由 / 密钥方案。",
            "backend/.env.example 已存在（仅占位符），确认无真实密钥。",
        ],
        [
            "开工前与 A 对齐分支名与闸门 P2-G1；",
            "gunicorn worker 数与超时参数定稿后同步 C，避免影响回归执行时长。",
        ],
        [
            ("git checkout main && git pull --rebase origin main && git checkout -b feature/B2-01-prod-deploy",
             "当前分支为 feature/B2-01-prod-deploy，工作区干净。"),
            ("在 backend/requirements.txt 增加 gunicorn 依赖，然后 docker compose build backend",
             "镜像构建成功；docker compose exec -T backend gunicorn --version 有版本号输出。"),
            ("同步改 backend/airshow/settings.py：DEBUG=0 时 ALLOWED_HOSTS 从 DJANGO_ALLOWED_HOSTS（逗号分隔）读取，当前代码该分支为空列表，不补会导致 400 DisallowedHost",
             "DEBUG=0 注入主机名后请求不再返回 DisallowedHost；DEBUG=1 本地行为不变。"),
            ("新增 docker-compose.prod.yml：后端 command 改为 gunicorn airshow.wsgi:application --bind 0.0.0.0:8000 --workers 2 --timeout 60 --graceful-timeout 30；环境变量设 DJANGO_DEBUG=0，DJANGO_SECRET_KEY / DJANGO_ALLOWED_HOSTS 从 env_file 注入；backend 不对外暴露 8000 端口",
             "配置文件存在；docker compose -f docker-compose.prod.yml config 正常输出且无 warning。"),
            ("新增 Nginx 服务：/api/ 反代后端，/ 托管 collectstatic 产物，client_max_body_size 与后端上传上限一致；TLS 证书路径用环境变量占位、证书不入库",
             "nginx 配置语法检查通过；仓库中 grep 不到证书私钥或真实域名密钥。"),
            ("DJANGO_DEBUG=0 且注入强随机 SECRET_KEY 后执行 docker compose -f docker-compose.prod.yml up -d",
             "容器全部 Up；curl -I https://127.0.0.1/ 返回 200；未带令牌访问 /api/ 返回 401 设计响应。"),
            ("故意请求不存在的 API 路径，检查响应体",
             "DEBUG=0 下无 Django 黄色调试页、无堆栈与 settings 泄漏。"),
            ("在生产配置下重跑附录 13 条回归，结果写入 output/四人开发/T-B2-01_验证记录.md",
             "13 条命令全绿；若有偏差先修配置再记录，不允许改断言凑数。"),
        ],
        [
            "gunicorn 启动报 SECRET_KEY 错误：生产模式必须注入强随机值，检查 env_file 是否漏挂。",
            "Nginx 502：先 docker compose logs backend 看 gunicorn 是否监听 0.0.0.0:8000，再核对 upstream 地址。",
            "静态资源 404：确认 collectstatic 已执行且 Nginx root 指向同一 volume。",
        ],
        [
            "产出：docker-compose.prod.yml、Nginx 配置、requirements 变更、T-B2-01_验证记录.md。",
            "交接：把部署命令与 13 条回归输出交 A 复核，合并走 PR（G4 口径不变）。",
        ],
        [
            "docker compose -f docker-compose.prod.yml up -d 起得来；",
            "/ 与 /api/ 经 Nginx 可达；13 条验收命令在生产配置下重跑全绿；无 DEBUG 泄漏。",
        ],
        "output/四人开发/T-B2-01_验证记录.md；配置改动走 feature/B2-01-prod-deploy 分支。",
    ),
    C(
        "B2-02", "B", "后端接口 / 数据 / 状态 / 权限（兼运维、DBA）", "DAS-TC2-02",
        "P2-S2", "1.5d", "B2-01 先完成（需在 DEBUG=0 下验证）",
        "附件存储对象化：去掉对本地 media 与 DEBUG 静态托管的依赖",
        "R05 附件存储缺口", "BE-B（B）", "A（交付包排除项复核）",
        "让上传材料在换实例后仍可下载，生产环境不再依赖 Django 托管 media。",
        [
            "B2-01 已交付，生产 compose 可用。",
            "契约 V1.0 R15：/api/materials/ 上传字段 file + code，响应含 sha256。",
            "现有上传模型字段位置（先用 grep 定位，不要凭记忆改）。",
        ],
        [
            "与 A 确认对象存储供应商与凭据注入方式；未经确认不得在代码里写任何厂商密钥。",
            "与 C 对齐：规则读取材料内容的方式不得因存储切换而改变。",
        ],
        [
            ("grep -rn \"FileField\\|MEDIA_ROOT\\|MEDIA_URL\" backend --include=*.py | grep -v .venv",
             "列出真实的上传模型字段与 settings 项，记录到验证笔记。"),
            ("在 settings 中增加可切换 STORAGES 配置：本地保留 FileSystemStorage；生产走对象存储后端，凭据全部读环境变量；新增 backend/.env.example 对应占位项",
             "DEBUG=1 本地上传下载行为不变；DEBUG=0 不需 static() 托管 media 即可访问。"),
            ("把 material 下载改为后端生成签名 URL 或经 API 流式返回，避免暴露存储桶直链",
             "未登录访问附件返回 401/403；登录用户拿到可下载内容。"),
            ("上传一个测试附件，记录 sha256；重启 / 重建 backend 容器后按同一 id 下载并比对",
             "两次 SHA256 一致；换实例后仍可下载。"),
            ("确认交付包排除项：python output/团队交付/_build_delivery.py 后检查 zip 内无 media/",
             "交付包无本地媒体目录；回归 13 条命令全绿。"),
        ],
        [
            "对象存储连不上：先检查环境变量是否注入容器，不要退回 DEBUG 静态托管。",
            "下载 403：检查签名 URL 有效期与时钟偏差；本地开发可用 API 流式返回兜底。",
        ],
        [
            "产出：可切换存储配置 + 下载路径改造 + T-B2-02_验证记录.md（含两次 SHA256）。",
            "交接：A 复核交付包无 media 目录后合入。",
        ],
        [
            "上传附件后换实例仍可下载；DEBUG=0 下附件可访问；本地媒体目录不再出现在交付包。",
        ],
        "output/四人开发/T-B2-02_验证记录.md；存储凭据仅环境变量，禁止入库。",
    ),
    C(
        "B2-03", "C", "后端规则 / 判定 / 阈值 / 评分", "DAS-TC2-03",
        "P2-S2", "1.5d", "无（可立即启动）",
        "补齐剩余规则级单测：边界与异常输入场景纳入回归门禁",
        "R01 测试覆盖剩余场景", "QA（组长）+ BE-A / C → 按 4 人口径主责 C",
        "A（代 QA 门禁复核）、B（接口侧配合）",
        "把本期 22 条之外的边界 / 异常输入补成可重复执行的单测，并逐条挂到 FR 编号。",
        [
            "本期基线：test 77/77、verify_reference 36/36。",
            "output/四人开发/fr-trace.md（FR-001~FR-026 覆盖表）。",
            "现有测试文件：backend/compliance/tests.py、backend/applications/tests_conflicts.py。",
        ],
        [
            "开工前与 A 对齐要补的场景清单和 FR 对应关系（A 代 QA 记录门禁）。",
            "发现规则语义歧义时找 B 确认数据结构，不得自行改判定真源口径。",
        ],
        [
            ("docker compose exec -T backend python manage.py test compliance applications -v 1 2>&1 | tail -4",
             "记录基线 77/77，作为新增项数的起点。"),
            ("对照 fr-trace.md 列出未覆盖边界：空几何 / 自相交 / 超高度 / 时间倒置 / 多部件 MultiPolygon / 阈值恰好相等 / 缺 organizer 等，每条写一行测试计划",
             "测试计划每条都有 FR 编号与预期判定（PASS / WARN / BLOCK）。"),
            ("在 backend/compliance/tests.py 与 backend/applications/tests_conflicts.py 增加测试用例；用例注释写明 FR 编号",
             "新增用例全部通过；不修改既有断言来迁就新用例。"),
            ("同步扩充 backend/compliance/management/commands/verify_reference.py，使新场景也进入命令行验收",
             "verify_reference 项数从 36 上升且全绿。"),
            ("重跑附录 13 条回归，把新增项数与 FR 对应关系写入 output/四人开发/T-B2-03_验证记录.md",
             "test 项数 > 77 且全绿；verify_reference 同步扩充；13 条全绿。"),
        ],
        [
            "几何构造报错：全程用 GeoJSON MultiPolygon，不要传 WKT 字符串。",
            "新用例与既有 C-01 时间冲突误撞：给每条用例安排不同日期。",
            "项数没涨：确认测试文件被 Django 发现（命名 test*.py 且在正确 app 下）。",
        ],
        [
            "产出：新增单测 + verify_reference 扩充 + T-B2-03_验证记录.md（FR 对应表）。",
            "交接：A 复核项数与 FR 表后合入；测试报告由 A 汇总回填。",
        ],
        [
            "单测项数 > 77 且全绿；新增场景逐条对应 FR 编号；verify_reference 同步扩充。",
        ],
        "output/四人开发/T-B2-03_验证记录.md；测试代码走 feature/B2-03-tests 分支。",
    ),
    C(
        "B2-04", "A", "队长 / 集成 / 文档 / 门禁", "DAS-TC2-04",
        "P2-S1", "1d", "无（本期 main 基线即可）",
        "外部对接预留：公安报备与跨区会签的接口与材料扩展位",
        "R03 外部对接预留（只做方案，不做真实政务对接）",
        "PM + PD → 按 4 人口径主责 A", "B（字段结构）、C（材料规则）会签",
        "产出可评审的对接方案与字段映射表，证明本期数据结构可平滑扩展，且不承诺任何未实现的政务对接。",
        [
            "契约 V1.0（api-contract.md）主表 16 条与 §6 字段定义。",
            "fr-trace.md 的 FR-001~FR-026 覆盖表。",
            "第2批任务清单.md §3「明确不做」口径。",
        ],
        [
            "与 B 对齐可复用字段（申请单、审核记录、材料清单）。",
            "与 C 对齐规则真源是否需要新增判定项：本批只预留，不改 rules.py。",
        ],
        [
            ("新建 output/四人开发/外部对接预留方案.md，先写范围声明：本方案只定义预留位，未实现真实政务对接",
             "文件存在；全文无「已对接」「已联通」等误导表述。"),
            ("列字段映射表：公安报备所需字段 → 现有申请单 / 审核记录字段；跨区会签所需字段 → 现有材料清单与流程字段；缺口列标注「扩展位」",
             "每个扩展位标注字段名、类型、是否必填、来源 FR 编号。"),
            ("写材料清单扩展位与触发点：哪些状态迁移时生成报备 / 会签数据（引用现有 7 状态 / 9 迁移，不新增状态）",
             "方案不引入第十种状态；不修改 transition.py。"),
            ("结构可平滑扩展自查：列出拟新增字段如何以可选字段 / 独立映射表落地，不影响现有 13 条回归",
             "自查结论写入方案 §5；回归 13 条全绿。"),
            ("把方案提交评审，B / C 会签意见记入文件末尾",
             "末尾含会签栏（B / C 各一行，待签署）；A 不自签代签。"),
        ],
        [
            "有人要求写真实接口地址或政务系统名称：按「明确不做」档拒绝，只保留字段扩展位。",
            "映射表出现无来源字段：补 FR 编号或标为待定，不写进本期数据结构。",
        ],
        [
            "产出：output/四人开发/外部对接预留方案.md（含字段映射表 + 会签栏）。",
            "交接：B / C 会签后由 A 归档；不进入代码分支。",
        ],
        [
            "输出对接方案与字段映射表；明确标注「未实现真实政务对接」；本期判定数据结构可平滑扩展。",
        ],
        "output/四人开发/外部对接预留方案.md（随内部文档入库）。",
    ),
    C(
        "B2-05", "C", "后端规则 / 判定 / 阈值 / 评分", "DAS-TC2-05",
        "P2-S2", "0.5d", "无（本期 main 基线即可）",
        "参考 PDF 中文文案补全：逐条核实 REFERENCE_TEXT_GAP",
        "R02 资料完整性", "BE-B（B）→ 按 4 人口径主责 C（textGap 属 rules.py 判定真源）",
        "A（文案口径复核）",
        "把 3 处语义补全标注逐条核实：找到原文就替换为原文并去标注，找不到就保留标注，绝不冒充原文。",
        [
            "backend/compliance/rules.py 中 3 处 REFERENCE_TEXT_GAP。",
            "GET /api/rules/ 的 textGap 字段。",
            "document/ 下参考平台 PDF（只读，不改动）。",
        ],
        [
            "开工前与 A 确认「核实」标准：只有参考 PDF 中可逐字定位的中文字符串才算原文。",
        ],
        [
            ("grep -n \"REFERENCE_TEXT_GAP\" backend/compliance/rules.py",
             "列出全部 3 处标注及其行号，记为待核实清单。"),
            ("对每一处到 document/ 下参考 PDF 搜索对应段落，记录「找到原文 / 未找到」到 output/四人开发/T-B2-05_文案核实表.md",
             "3 处都有结论；未找到的保持语义补全并继续标注。"),
            ("只对找到原文的条目替换字符串并移除该条 REFERENCE_TEXT_GAP 标注；其余不动",
             "rules.py 改动最小；没有把语义补全文案伪装成原文。"),
            ("docker compose exec -T backend python manage.py verify_reference",
             "36/36 全绿；GET /api/rules/ 的 textGap 与代码中剩余标注数量一致。"),
            ("把核实表交 A 复核，更新 fr-trace.md 的 R02 说明",
             "A 复核签字（待签署）后合入。"),
        ],
        [
            "PDF 提取不到中文：不要猜测，结论写「未找到」，保留标注。",
            "替换后 verify_reference 失败：检查是否误改了规则判定逻辑而不仅是文案。",
        ],
        [
            "产出：T-B2-05_文案核实表.md + 最小 rules.py 文案改动。",
            "交接：A 复核后合入；不改动 11 份正式文档。",
        ],
        [
            "每个 textGap 项有「已核实原文 / 保持语义补全」结论；未核实项继续标注，不冒充原文。",
        ],
        "output/四人开发/T-B2-05_文案核实表.md。",
    ),
    C(
        "B2-08", "C", "后端规则 / 判定 / 阈值 / 评分", "DAS-TC2-08",
        "P2-S2", "2d", "建议 B2-03 先完成（有基准测试更易量化）",
        "大量多边形性能：裁剪 / 相交批量场景优化",
        "多边形裁剪与相交的性能缺口", "BE-B + C → 按 4 人口径主责 C",
        "B（PostGIS / 索引配合）、A（基准数据归档）",
        "用可复现的基准数据集量化 P95，再在保持判定结果一致的前提下优化热点。",
        [
            "B2-03 的边界单测（若有）作为正确性护栏。",
            "backend/compliance/geometry.py 与 conflict.py 现有实现。",
            "容器内 GEOS / PostGIS 版本（先查版本再决定能否用新接口）。",
        ],
        [
            "与 A 确认基准数据集规模与存放位置（虚构坐标，不用真实敏感坐标）。",
            "与 B 对齐 PostGIS 空间索引是否可用于预处理。",
        ],
        [
            ("docker compose exec -T backend python -c \"import shapely, os; print(shapely.__version__, os.environ.get('LD_LIBRARY_PATH',''))\"",
             "记录 shapely / GEOS 版本，作为优化方案选型依据。"),
            ("构造基准数据集 100 / 500 / 1000 个虚构多边形，各跑 20 次预审，记录 P95 到 output/四人开发/T-B2-08_基准记录.md",
             "三档 P95 有明确数字，作为优化前基线。"),
            ("在 geometry.py / conflict.py 中定位热点（prepared geometry / 向量化 / 空间索引预筛三选一），在同一数据集上复测",
             "判定结果与优化前逐条一致；P95 下降可量化（给出百分比）。"),
            ("docker compose exec -T backend python manage.py verify_reference && docker compose exec -T backend python manage.py test compliance applications -v 1",
             "verify_reference 36/36 与冲突单测全绿，无回退。"),
            ("重跑附录 13 条回归并归档基准数据生成脚本",
             "13 条全绿；基准可复现，A 可独立重跑。"),
        ],
        [
            "GEOS 版本不支持新接口：退回向量化 / 预筛方案，不 upgrade 生产依赖。",
            "结果不一致：先对齐坐标系（必须 WGS84）与几何有效性检查，再谈性能。",
            "P95 波动大：固定容器资源并检查是否有其他验收任务并行。",
        ],
        [
            "产出：T-B2-08_基准记录.md（优化前后 P95）+ 最小性能优化改动 + 基准数据脚本。",
            "交接：A 复核量化结论后合入。",
        ],
        [
            "给定基准数据集下 P95 下降可量化；verify_reference 与冲突单测不回退。",
        ],
        "output/四人开发/T-B2-08_基准记录.md；虚构坐标数据可入库。",
    ),
    C(
        "B2-06", "D", "前端全端 / 交互 / E2E", "DAS-TC2-06",
        "P2-S2", "1d", "需用户自行申请高德 Web 端 Key + jscode（非代码依赖）",
        "高德 Key 实配与底图联调：有 / 无 Key 双模式",
        "地图合规与 UI 降级路径", "FE-A / FE-B → 按 4 人口径主责 D",
        "A（Key 不入库复核）、C（WGS84 坐标口径复核）",
        "配好真实 Key 后验证底图与取点转换；未配 Key 时确认仍能降级为无底图画板。",
        [
            "用户自行在高德开放平台申请「Web 端」Key + 安全密钥 jscode（勿用 Web 服务 Key）。",
            "frontend/.env.example 的占位说明；frontend/src/geo/coord.js:53 的 gcj02ToWgs84()。",
        ],
        [
            "开工前向用户拿到 Key（用户本人填入 .env.local，D 不代填、不外传）。",
            "与 C 对齐：入库坐标必须是 WGS84。",
        ],
        [
            ("cp frontend/.env.example frontend/.env.local 并把 VITE_AMAP_KEY / VITE_AMAP_SECURITY_CODE 填为用户提供的真实值",
             ".env.local 存在；git status 看不到该文件（已被 gitignore）。"),
            ("npm run dev -- --host 127.0.0.1 --port 5173，打开页面观察底图与 Referer 白名单",
             "底图正常加载；控制台无 USERKEY_PLAT_NOMATCH / INVALID_USER_KEY 报错。"),
            ("绘制一个点并提交预审 / 申请，检查传给后端的坐标是否经 gcj02ToWgs84() 转换",
             "请求体坐标为 WGS84；后端回读位置一致，预审不因坐标系错位误报。"),
            ("临时把 .env.local 中 Key 改回占位符并重启 dev server",
             "页面降级为无底图坐标画板；绘制 → 提交 → 回读闭环仍可用。"),
            ("git check-ignore -v frontend/.env.local 并检查交付包 zip 内无该文件",
             "Key 不入库、不进交付包；回归 13 条全绿。"),
        ],
        [
            "USERKEY_PLAT_NOMATCH：Key 绑定服务选错，需用 Web 端而非 Web 服务 Key。",
            "底图空白但无报错：检查 Referer 白名单是否包含 localhost / 127.0.0.1。",
            "坐标偏移：确认没有重复转换，gcj02ToWgs84() 只调用一次。",
        ],
        [
            "产出：T-B2-06_双模式验证记录.md（含无 Key 降级截图，存 output/界面预览/）。",
            "交接：A 复核 Key 未入库后合入；C 复核坐标口径。",
        ],
        [
            "有 Key 时底图正常且取点经 gcj02ToWgs84() 转换；无 Key 时降级为无底图画板；Key 不入库、不进交付包。",
        ],
        "output/四人开发/T-B2-06_双模式验证记录.md；截图放 output/界面预览/。",
    ),
    C(
        "B2-07", "B", "后端接口 / 数据 / 状态 / 权限（兼运维、DBA）", "DAS-TC2-07",
        "P2-S2", "0.5d", "契约 V1.0（api-contract.md，16 条主表 / 30 行映射）",
        "接口集合交付：Apifox / Postman 可直接导入运行",
        "接口契约落地痛点", "BE-A（B）", "A（契约一致性复核）、D（前端联调使用）",
        "把契约 V1.0 导出成可导入的接口集合，让队员不用手搓请求就能复现 401 / 409 示例。",
        [
            "api-contract.md 主表 16 条（R01~R16）与 §6 字段明细。",
            "演示账号 applicant01 / reviewer01 / admin01（仅本地）。",
        ],
        [
            "与 A 确认集合存放路径与命名；与 D 确认团队实际使用的工具（Apifox 或 Postman）。",
        ],
        [
            ("从 api-contract.md 主表逐条整理 R01~R16 的 method / path / 权限 / 入参 / 出参，生成 output/四人开发/api-collection.json",
             "文件可被 Postman / Apifox 导入；共 16 条端点，无遗漏。"),
            ("集合变量配置 baseUrl=http://127.0.0.1:8000、access token 从 /api/auth/token/ 登录后自动写入",
             "导入后无需手改 URL；切换环境只改变量。"),
            ("逐条跑 16 个端点，重点核对 R05 precheck 为 POST、R11 {id}/precheck/ 为 GET、R13 无 POST/DELETE、R14 无 DELETE、R16 有 /estimate/",
             "16 条可执行；方法差异与契约 V1.0 E19 一致。"),
            ("补 401（匿名）、403（越权）、409（非法状态迁移 / 冲突）三个示例请求与预期响应",
             "示例可复现：匿名 GET /api/ 返回 401，非法 draft→approve 返回 409。"),
            ("把导入与执行结果写入 output/四人开发/T-B2-07_验证记录.md",
             "A 复核逐条对齐契约；13 条回归全绿。"),
        ],
        [
            "导入失败：检查 JSON 版本（Postman v2.1）；Apifox 可直接导入 Postman 集合。",
            "401 示例拿不到：确认未带 Authorization 头；带令牌访问 /api/ 才返回 200 是设计行为。",
        ],
        [
            "产出：api-collection.json + T-B2-07_验证记录.md。",
            "交接：A 复核与契约一致后入库，D 可直接引用。",
        ],
        [
            "集合可直接导入运行；与契约 V1.0 逐条对齐；401 / 409 示例可复现。",
        ],
        "output/四人开发/api-collection.json；集合内不得写真实令牌。",
    ),
    C(
        "B2-09", "B", "后端接口 / 数据 / 状态 / 权限（兼运维、DBA）", "DAS-TC2-09",
        "P2-S3", "1d", "B2-01 + B2-02（安全配置依赖生产栈）",
        "生产化安全收尾：HTTPS / CORS-CSRF / 上传白名单",
        "生产化安全缺口", "BE-B（B）+ QA → 按 4 人口径主责 B",
        "A（代 QA 复核门禁）、C（规则侧配置配合）",
        "把生产安全的三项配置项逐条落地并给出可验证命令，确保无敏感信息入库。",
        [
            "B2-01 的 Nginx TLS 配置与 B2-02 的附件存储配置。",
            "backend/airshow/settings.py 现有 CORS_ALLOWED_ORIGINS / ALLOWED_HOSTS。",
            "契约 V1.0 R15 上传字段与本期前端上传阈值。",
        ],
        [
            "与 A 对齐安全项清单与验证命令格式（A 代 QA 记录门禁结果）。",
            "证书由用户 / 运维提供，B 只写配置占位，不生成、不提交私钥。",
        ],
        [
            ("在 Nginx 生产配置启用 TLS 与 HSTS（视部署环境），证书路径用环境变量占位；git check-ignore -v 确认证书不入库",
             "HTTPS 握手成功；仓库内无私钥文件。"),
            ("生产 settings：DJANGO_ALLOWED_HOSTS 从环境变量读取且不含 *；CORS_ALLOWED_ORIGINS 改为生产域名白名单，不用 '*'；CSRF 可信来源同步收紧",
             "grep 不到生产配置里的 ALLOWED_HOSTS = ['*']；跨域请求仅白名单来源通过。"),
            ("上传白名单：后端限制文件类型与大小，Nginx client_max_body_size 与前端提示一致",
             "超尺寸 / 非白名单类型返回 400；正常附件上传通过。"),
            ("逐条执行安全验证命令，输出写入 output/四人开发/T-B2-09_安全验证记录.md",
             "每个安全项都有「配置位置 + 验证命令 + 实测结果」三列。"),
            ("A 代 QA 复核并签字（待签署）；重跑附录 13 条回归",
             "13 条全绿；记录中无口令 / Key / 私钥等敏感值。"),
        ],
        [
            "证书路径写死导致换环境失效：一律走环境变量占位。",
            "CORS 收紧后前端开发联调失败：开发配置与生产配置分离，不把开发白名单带进生产。",
            "上传被 Nginx 提前拒绝：确认 client_max_body_size ≥ 后端上限。",
        ],
        [
            "产出：T-B2-09_安全验证记录.md（含配置与验证命令）+ 最小 settings / Nginx 改动。",
            "交接：A 代 QA 复核签字后合入。",
        ],
        [
            "安全项逐条给出配置与验证命令；无敏感信息入库。",
        ],
        "output/四人开发/T-B2-09_安全验证记录.md。",
    ),
]

OWNER_NAME = {
    "A": "A 队长（集成 / 文档 / 门禁）",
    "B": "B（后端接口 / 数据 / 状态 / 权限，兼运维 DBA）",
    "C": "C（后端规则 / 判定 / 阈值 / 评分）",
    "D": "D（前端全端 / 交互 / E2E）",
}


def front(doc, code, title, doc_no, duty):
    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run(PROJECT), size=18, bold=True,
                 east=HEAD_FONT, ascii_font=ASCII_HEAD, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    set_run_font(p.add_run("第2批可执行任务卡"), size=26, bold=True,
                 east=HEAD_FONT, ascii_font=ASCII_HEAD, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    set_run_font(p.add_run(f"{code} · {title}"), size=13, bold=True, east=HEAD_FONT, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run("自包含执行件 · 照步骤做即可 · 做完勾选回填"), size=10.5,
                 east=BODY_FONT, color=RGBColor(0x55, 0x55, 0x55))
    for _ in range(2):
        doc.add_paragraph()
    grid(doc, [
        ["项目", "内容"],
        ["文档编号", doc_no],
        ["文档名称", f"第2批任务卡 · {code}｜{title}"],
        ["版本 / 编制日期", f"{VERSION} / {DATE}"],
        ["密级 / 状态", f"{SECRET_LEVEL} / 内部执行，待签署"],
        ["编制单位", UNIT],
        ["主责人", duty],
        ["任务来源", MASTER],
        ["基线", BASELINE],
    ], size=9.5, fill_first_col=True)
    doc.add_page_break()


def build_card(card):
    doc = Document()
    sec = setup(doc)
    header_footer(sec, f"第2批任务卡 · {card['id']} · {card['doc_no']}")
    front(doc, card["id"], card["title"], card["doc_no"], OWNER_NAME[card["owner"]])

    h(doc, "文档信息与修订记录", 1)
    grid(doc, [
        ["项目", "内容"],
        ["文档编号", card["doc_no"]],
        ["编制 / 审核", f"A 队长 / PM（待签署）"],
        ["版本", f"{VERSION}（第2批阶段驱动版）"],
        ["编制日期", DATE],
        ["密级", SECRET_LEVEL],
        ["适用范围", "第2批后续任务；不改写 11 份软件工程交付文档"],
    ], size=9.5, fill_first_col=True)
    grid(doc, [
        ["版本", "日期", "修订说明", "编制", "审核"],
        [VERSION, DATE, "按已定稿的第2批任务清单拆为 9 张自包含任务卡，按 A/B/C/D 四人派工，"
         "保留原 7 岗位映射列。", "A", "PM（待签署）"],
    ], size=9)
    para(doc, "使用说明：任务块标题前的 □ 为勾选位；做完填写块末「实际完成日期 / 执行结果 / 备注」，"
              "并在索引看板同步勾选。命令报错先查第 4 节，仍解决不了记入 "
              "output/四人开发/联调问题清单.md 并在对齐会提出。", indent=False, size=10)
    doc.add_page_break()

    h(doc, f"□ {card['id']}｜{card['stage']} · {card['effort']} · 依赖 {card['deps']}｜{card['title']}", 1)
    label(doc, "一句话：", card["one"])
    grid(doc, [
        ["任务编号", card["id"]],
        ["阶段 / 工作量", f"{card['stage']} · {card['effort']}（参考值，不排日历）"],
        ["依赖", card["deps"]],
        ["主责人", OWNER_NAME[card["owner"]]],
        ["协作者", card["collab"]],
        ["任务来源", card["source"]],
        ["原岗位映射", card["origin"]],
        ["产物存放", card["artifact"]],
    ], header=False, widths=[3.4, 12.8], size=9, fill_first_col=True)

    h(doc, "1　开工前：先拿什么、和谁对齐", 1)
    h(doc, "1.1　先拿什么（输入）", 2)
    for i, x in enumerate(card["inputs"], 1):
        para(doc, f"{i}. {x}", indent=False, size=10)
    h(doc, "1.2　何时与谁对齐", 2)
    for i, x in enumerate(card["align"], 1):
        para(doc, f"{i}. {x}", indent=False, size=10)
    h(doc, "1.3　统一开工动作（所有任务卡适用）", 2)
    grid(doc, [
        ["#", "命令 / 动作", "预期输出与判断"],
        ["1", "确认 Docker Desktop 已启动", "docker compose ps 能看到 postgis / backend"],
        ["2", "git checkout main && git pull --rebase origin main", "本地 main 与 origin/main 一致"],
        ["3", f"git checkout -b feature/{card['id'].lower()}-<短名>", "在新分支上工作，工作区干净"],
        ["4", "通读第 6 节八条红线与附录回归清单", "明确不可碰的文件与命令"],
    ], widths=[0.8, 8.4, 7.0], size=8.8)

    h(doc, "2　按步骤执行（命令 / 动作 → 预期输出）", 1)
    para(doc, "后端命令一律走 docker compose 容器；Windows 本机直接跑 manage.py 会因缺少 GDAL 失败。"
              "每步做完先核对「预期输出与判断」再进入下一步。", indent=False, size=10)
    grid(doc, [["#", "命令 / 动作", "预期输出与判断"]] +
         [[str(i), c, e] for i, (c, e) in enumerate(card["steps"], 1)],
         widths=[0.7, 8.5, 7.0], size=8.4)

    h(doc, "3　完成判据（DoD，逐条可验证）", 1)
    for x in card["dod"]:
        para(doc, f"□ {x}", indent=False, size=10)
    para(doc, "第2批通用判据：改动在 feature 分支完成、走 PR Review；附录 13 条回归全绿；"
              "无敏感信息入库；完成记录回填到本卡产物路径。", indent=False, size=10)

    h(doc, "4　失败排查", 1)
    for i, x in enumerate(card["trouble"], 1):
        para(doc, f"{i}. {x}", indent=False, size=10)

    h(doc, "5　做完交给谁（交接）", 1)
    for x in card["handoff"]:
        para(doc, f"· {x}", indent=False, size=10)

    h(doc, "6　红线（改代码前必读）", 1)
    for i, x in enumerate(REDLINES, 1):
        para(doc, f"{i}. {x}", indent=False, size=9.5)

    h(doc, "7　完成回填（做完逐栏填写）", 1)
    grid(doc, [
        ["□ 已完成", "实际完成日期", "执行结果 / 命令输出摘要", "备注"],
        ["", "", "", ""],
    ], size=9)
    label(doc, "本人签字：", "________________　　日期：____________", size=10)
    label(doc, "A 复核（代 QA 门禁）：", "________________　　日期：____________", size=10)

    h(doc, "附录　第2批阶段与回归命令", 1)
    grid(doc, [
        ["阶段", "闸门", "含义"],
        ["P2-S1", "P2-G1", "准备：输入确认、分支建立、基准数据 / 环境就绪"],
        ["P2-S2", "P2-G2", "实现：按卡执行，单块完成即 push"],
        ["P2-S3", "P2-G3", "验收：13 条回归全绿 + 完成记录 + A 复核合入"],
    ], widths=[2.0, 2.0, 12.2], size=9)
    para(doc, GATE_NOTE, indent=False, size=9.5)
    grid(doc, REGRESSION, widths=[1.0, 11.6, 3.2], size=8.5)
    para(doc, "口径冲突时以 README.md、output/四人开发/第2批任务清单.md 与契约 V1.0 为准；"
              "本卡不改写 11 份交付文档。", indent=False, size=9)
    out = ROOT / f"{card['id']}_{card['owner']}_{card['doc_no']}_任务卡.docx"
    doc.save(out)
    return out


def build_board():
    doc = Document()
    sec = setup(doc, landscape=True)
    header_footer(sec, "第2批任务索引看板 · DAS-TC2-000")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run("第2批任务索引看板 · 9 张可执行任务卡"), size=16, bold=True,
                 east=HEAD_FONT, ascii_font=ASCII_HEAD, color=ACCENT)
    p = doc.add_paragraph()
    set_run_font(p.add_run("阶段驱动 · 不固定工期｜按 A/B/C/D 派工｜括号内为原 7 岗位映射｜"
                           "闸门通过才进下一列｜打印后逐行勾选"),
                 size=9, east=BODY_FONT, color=RGBColor(0x66, 0x66, 0x66))
    rows = [["□", "编号", "阶段", "闸门", "主责", "任务块", "依赖", "工作量", "DoD 摘要"]]
    for c in sorted(CARDS, key=lambda x: x["id"]):
        rows.append(["□", c["id"], c["stage"],
                     {"P2-S1": "P2-G1", "P2-S2": "P2-G2", "P2-S3": "P2-G3"}[c["stage"]],
                     f"{c['owner']}（{c['origin'].split('（')[0]}）", c["title"], c["deps"],
                     c["effort"], c["dod"][0]])
    grid(doc, rows, widths=[0.7, 1.4, 1.2, 1.2, 2.4, 7.0, 4.0, 1.3, 7.0], size=7.6)
    p = doc.add_paragraph()
    set_run_font(p.add_run("合计 9 块：A 1 块｜B 4 块｜C 3 块｜D 1 块。"
                           "B2-05 原岗位为 BE-B，因涉及 rules.py 的 textGap 改由 C 主责；"
                           "B2-04 原 PM+PD 合并由 A 主责。QA 门禁由 A 代行复核。"),
                 size=9, bold=True, east=HEAD_FONT, color=ACCENT)
    p = doc.add_paragraph()
    set_run_font(p.add_run(f"基线：{BASELINE}｜总控：{MASTER}｜本看板不改写 11 份交付文档"),
                 size=8, east=BODY_FONT, color=RGBColor(0x77, 0x77, 0x77))
    out = ROOT / "00_第2批任务索引看板.docx"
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
        if "索引看板" in p.name:
            assert all(c["id"] in text for c in CARDS), "看板缺任务编号"
        else:
            for key in ("完成判据", "失败排查", "预期输出与判断", "实际完成日期",
                        "先拿什么", "做完交给谁", "红线"):
                assert key in text, f"{p.name} 缺少 {key}"
        assert "33 项" not in text and "227" not in text, f"{p.name} 含过期基线数字"


def main():
    paths = [build_board()] + [build_card(c) for c in CARDS]
    verify(paths)
    print("生成完毕：", ROOT)


if __name__ == "__main__":
    main()
