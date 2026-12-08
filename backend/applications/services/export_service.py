"""申报包 PDF 生成（主办方申报辅助工具，K-22~K-27）。

只把既有申请数据与 compliance 预审结论排版成 PDF，不重复计算规则判定、
不新增 BLOCK、不出具任何许可表述。声明文案逐字对齐 C 侧会签（§2.1）。
"""
from __future__ import annotations

from io import BytesIO

from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import (Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

from applications.models import FlightApplication

# 内置 CID 中文字体，无需随镜像附带字体文件；注册失败时退化为 Helvetica
# （仅影响中文显示，不影响 PDF 结构与下载）。
try:
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    CJK_FONT = "STSong-Light"
except Exception:  # pragma: no cover
    CJK_FONT = "Helvetica"

# 逐字固定（C 会签 §2.1）
COVER_TITLE = "主办方申报辅助工具 · 申报包（非行政许可文件）"
FOOTER_DECLARATION = "辅助工具，不产生行政许可；正式审批以官方渠道为准"
SELFCHECK_NOTICE = "以下为辅助自检提示，仅供主办方参考，不构成审批结论"
MATERIAL_NOTICE = "材料清单为线下准备对照，上传附件不参与预审判定"
ATTACHMENT_NOTICE = "仅用于材料完整性核对，不参与合规判定"

_STATUS_LABEL = dict(FlightApplication.Status.choices)


def _styles():
    ss = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "pkg_title", parent=ss["Title"], fontName=CJK_FONT, fontSize=16, leading=22,
            alignment=TA_CENTER, spaceAfter=6),
        "decl": ParagraphStyle(
            "pkg_decl", parent=ss["Normal"], fontName=CJK_FONT, fontSize=9, leading=13,
            textColor=colors.HexColor("#8a1f1f"), alignment=TA_CENTER),
        "h2": ParagraphStyle(
            "pkg_h2", parent=ss["Heading2"], fontName=CJK_FONT, fontSize=12, leading=16,
            spaceBefore=10, spaceAfter=4),
        "body": ParagraphStyle(
            "pkg_body", parent=ss["Normal"], fontName=CJK_FONT, fontSize=9, leading=13),
        "small": ParagraphStyle(
            "pkg_small", parent=ss["Normal"], fontName=CJK_FONT, fontSize=8, leading=11,
            textColor=colors.HexColor("#555555")),
    }


def _kv_table(rows, widths=(38 * mm, 130 * mm), styles=None):
    table = Table(rows, colWidths=widths, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), CJK_FONT),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef2f7")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d2dd")),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return table


def _footer(canvas, doc):
    """每页页脚固定声明（逐字）。"""
    canvas.saveState()
    canvas.setFont(CJK_FONT, 8)
    canvas.setFillColor(colors.HexColor("#8a1f1f"))
    canvas.drawCentredString(A4[0] / 2, 12 * mm, FOOTER_DECLARATION)
    canvas.restoreState()


def build_package_pdf(application: FlightApplication) -> bytes:
    """生成申报包 PDF，返回字节。所有判定数据取自既有快照，零重算。"""
    st = _styles()
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4, title=f"{application.application_no or '申报包'}",
        author="主办方申报辅助工具", leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=16 * mm, bottomMargin=20 * mm)

    story = [
        Paragraph(COVER_TITLE, st["title"]),
        Paragraph(FOOTER_DECLARATION, st["decl"]),
        Spacer(1, 6),
        Paragraph("一、申报信息", st["h2"]),
    ]
    info = [
        ["申报编号", application.application_no or "—（草稿）"],
        ["表演名称", application.title],
        ["用途", application.get_purpose_display()],
        ["主办 / 组织单位", application.organizer or "—"],
        ["状态", _STATUS_LABEL.get(application.status, application.status)],
        ["起飞时间", application.start_time.astimezone(
            timezone.get_current_timezone()).strftime("%Y-%m-%d %H:%M")
         if application.start_time else "—"],
        ["结束时间", application.end_time.astimezone(
            timezone.get_current_timezone()).strftime("%Y-%m-%d %H:%M")
         if application.end_time else "—"],
        ["最高真高(米)", str(application.max_altitude_m)],
        ["无人机总架数", str(application.drone_total)],
        ["预计观众人数", str(application.expected_audience)],
    ]
    # 12-04 申报要素选填字段：已填的进入申报包（K-27）
    for label, value in (
        ("起降场地", application.takeoff_site),
        ("通信联络", application.comm_contact),
        ("频率带宽", application.freq_band),
        ("监视保障", application.surveillance),
        ("应急处置", application.emergency_plan),
        ("特殊保障", application.special_support),
    ):
        if value:
            info.append([label, value])
    story.append(_kv_table(info))
    story.append(Spacer(1, 4))

    # 多机型清单
    story.append(Paragraph("二、机型与操作员", st["h2"]))
    drones = list(application.drones.all())
    if drones:
        d_rows = [["机型", "架数", "操作员", "执照编号"]]
        d_rows += [
            [d.model_name, str(d.quantity), d.operator_name,
             d.operator_license_no or "—"] for d in drones
        ]
        d_table = Table(d_rows, colWidths=(46 * mm, 16 * mm, 40 * mm, 66 * mm),
                        hAlign="LEFT")
        d_table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), CJK_FONT),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2f7")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d2dd")),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(d_table)
    else:
        story.append(Paragraph("未填写机型明细", st["body"]))

    # 自检结果：读既有快照，零重算
    story.append(Paragraph("三、辅助自检结果", st["h2"]))
    story.append(Paragraph(SELFCHECK_NOTICE, st["small"]))
    precheck = application.precheck_json or {}
    findings = precheck.get("findings") or []
    if findings:
        f_rows = [["规则", "级别", "说明"]]
        for f in findings:
            f_rows.append([
                str(f.get("ruleId") or f.get("code") or "—"),
                str(f.get("level") or "—"),
                str(f.get("title") or f.get("message") or "—"),
            ])
        f_table = Table(f_rows, colWidths=(34 * mm, 18 * mm, 116 * mm),
                        hAlign="LEFT")
        f_table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), CJK_FONT),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2f7")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d2dd")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ]))
        story.append(f_table)
    else:
        story.append(Paragraph("尚未运行合规预审", st["body"]))

    # 材料清单
    story.append(Paragraph("四、材料清单", st["h2"]))
    story.append(Paragraph(MATERIAL_NOTICE, st["small"]))
    checklist = precheck.get("checklist") or []
    if checklist:
        for item in checklist:
            code = item.get("code", "") if isinstance(item, dict) else ""
            name = (item.get("name") or item.get("title")
                    if isinstance(item, dict) else str(item))
            story.append(Paragraph(f"{code} · {name}", st["body"]))
    else:
        story.append(Paragraph("材料清单以线下准备为准", st["body"]))

    # 附件索引（文件名 + SHA-256）
    story.append(Paragraph("五、附件目录", st["h2"]))
    story.append(Paragraph(ATTACHMENT_NOTICE, st["small"]))
    attachments = list(application.attachments.all())
    if attachments:
        a_rows = [["文件名", "类别", "SHA-256"]]
        for a in attachments:
            a_rows.append([a.original_name, a.get_category_display(),
                           a.sha256 or "—"])
        a_table = Table(a_rows, colWidths=(64 * mm, 30 * mm, 74 * mm),
                        hAlign="LEFT")
        a_table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), CJK_FONT),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2f7")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d2dd")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ]))
        story.append(a_table)
    else:
        story.append(Paragraph("未上传附件", st["body"]))

    story.append(Spacer(1, 10))
    story.append(Paragraph(
        f"生成时间：{timezone.now().astimezone(timezone.get_current_timezone()).strftime('%Y-%m-%d %H:%M')}",
        st["small"]))

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()
