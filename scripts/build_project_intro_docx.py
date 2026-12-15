# -*- coding: utf-8 -*-
"""生成《LabPilot 智实验 · 项目介绍与海报设计需求》Word 文档。

用途：把项目介绍给外部协作方（做海报的设计同学），一份文档里既有项目信息，
也有可以直接执行的海报需求、可复制文案与素材清单。

运行：
    .venv\\Scripts\\python scripts\\build_project_intro_docx.py
输出：
    docs\\LabPilot项目介绍与海报设计需求.docx
"""

from __future__ import annotations

import datetime as _dt
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "LabPilot项目介绍与海报设计需求.docx"

# ---------------------------------------------------------------- 品牌色
BLUE = "1D4ED8"       # 主色（产品 UI 主色）
NAVY = "17243A"       # 正文/深色
DEEP = "183B77"       # 次级深蓝
TEAL = "0F766E"       # 通过 / 正向
AMBER = "A65A0A"      # 警告 / 进行中
RED = "B0392F"        # 未通过
MINT = "80F0D2"       # 点缀
LIGHT = "F6F8FB"      # 浅底
LIGHT2 = "EDF3FB"     # 浅蓝底
GRAY = "5A6D84"       # 次级文字
LINE = "D8E2EE"       # 分割线
CODEBG = "142033"     # 代码块底

CJK = "微软雅黑"
MONO = "Consolas"

CONTENT_W = Cm(16.6)  # A4 减左右页边距后的可用宽度


# ---------------------------------------------------------------- schema 顺序
# 自定义 OOXML 节点必须按 schema 子元素顺序插入，否则 Word 可能提示「内容有问题」。
TC_ORDER = [
    "w:tcW", "w:gridSpan", "w:hMerge", "w:vMerge", "w:tcBorders", "w:shd",
    "w:noWrap", "w:tcMar", "w:textDirection", "w:tcFitText", "w:vAlign",
    "w:hideMark", "w:headers", "w:cellIns", "w:cellDel", "w:cellMerge",
]
TBL_ORDER = [
    "w:tblStyle", "w:tblpPr", "w:tblOverlap", "w:bidiVisual",
    "w:tblStyleRowBandSize", "w:tblStyleColBandSize", "w:tblW", "w:jc",
    "w:tblCellSpacing", "w:tblInd", "w:tblBorders", "w:shd", "w:tblLayout",
    "w:tblCellMar", "w:tblLook", "w:tblCaption", "w:tblDescription",
]
PPR_ORDER = [
    "w:pStyle", "w:keepNext", "w:keepLines", "w:pageBreakBefore", "w:framePr",
    "w:widowControl", "w:numPr", "w:suppressLineNumbers", "w:pBdr", "w:shd",
    "w:tabs", "w:suppressAutoHyphens", "w:kinsoku", "w:wordWrap",
    "w:overflowPunct", "w:topLinePunct", "w:autoSpaceDE", "w:autoSpaceDN",
    "w:bidi", "w:adjustRightInd", "w:snapToGrid", "w:spacing", "w:ind",
    "w:contextualSpacing", "w:mirrorIndents", "w:suppressOverlap", "w:jc",
    "w:textDirection", "w:textAlignment", "w:textboxTightWrap", "w:outlineLvl",
    "w:divId", "w:cnfStyle", "w:rPr", "w:sectPr", "w:pPrChange",
]
TR_ORDER = [
    "w:cnfStyle", "w:divId", "w:gridBefore", "w:gridAfter", "w:wBefore",
    "w:wAfter", "w:cantSplit", "w:trHeight", "w:tblHeader", "w:tblCellSpacing",
    "w:jc", "w:hidden",
]


def _ordered_insert(parent, element, order):
    idx = order.index(element.tag) if element.tag in order else len(order)
    for child in list(parent):
        try:
            cidx = order.index(child.tag)
        except ValueError:
            continue
        if cidx > idx:
            child.addprevious(element)
            return element
    parent.append(element)
    return element


# ---------------------------------------------------------------- 底层工具
def _set_run_font(run, name=CJK, size=None, bold=None, color=None, italic=None):
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.append(rf)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(attr), name)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    if color is not None:
        run.font.color.rgb = RGBColor.from_string(color)


def _shade(cell_or_par, color, kind="cell"):
    if kind == "cell":
        pr = cell_or_par._tc.get_or_add_tcPr()
        order = TC_ORDER
    else:
        pr = cell_or_par._p.get_or_add_pPr()
        order = PPR_ORDER
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    _ordered_insert(pr, shd, order)


def _cell_margins(cell, top=60, bottom=60, left=110, right=110):
    tcPr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for name, val in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        el = OxmlElement(f"w:{name}")
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    _ordered_insert(tcPr, mar, TC_ORDER)


def _table_borders(table, color=LINE, size=4, inside=True):
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    edges = ["top", "left", "bottom", "right"]
    if inside:
        edges += ["insideH", "insideV"]
    for edge in edges:
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(size))
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
        borders.append(el)
    _ordered_insert(tblPr, borders, TBL_ORDER)


def _no_borders(table):
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "nil")
        borders.append(el)
    _ordered_insert(tblPr, borders, TBL_ORDER)


def _cell_left_accent(cell, color=BLUE, size=24):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    el = OxmlElement("w:left")
    el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), str(size))
    el.set(qn("w:space"), "0")
    el.set(qn("w:color"), color)
    borders.append(el)
    _ordered_insert(tcPr, borders, TC_ORDER)


def _apply_widths(table, widths_cm):
    """让 tblGrid / tcW / tblW 三者一致，避免 Word 按等宽网格渲染。"""
    tbl = table._tbl
    grid = tbl.find(qn("w:tblGrid"))
    if grid is not None:
        for col, w in zip(grid.findall(qn("w:gridCol")), widths_cm):
            col.set(qn("w:w"), str(int(Cm(w).twips)))
    total = int(sum(Cm(w).twips for w in widths_cm))
    tblPr = tbl.tblPr
    tw = tblPr.find(qn("w:tblW"))
    if tw is None:
        tw = _ordered_insert(tblPr, OxmlElement("w:tblW"), TBL_ORDER)
    tw.set(qn("w:type"), "dxa")
    tw.set(qn("w:w"), str(total))
    for row in table.rows:
        for i, cell in enumerate(row.cells):
            if i < len(widths_cm):
                cell.width = Cm(widths_cm[i])


def _repeat_header(row):
    trPr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    _ordered_insert(trPr, el, TR_ORDER)


def _keep_row_together(row):
    trPr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:cantSplit")
    el.set(qn("w:val"), "true")
    _ordered_insert(trPr, el, TR_ORDER)


def _title_bottom_border(par, color=LINE, size=6):
    pPr = par._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), "6")
    bottom.set(qn("w:color"), color)
    pBdr.append(bottom)
    _ordered_insert(pPr, pBdr, PPR_ORDER)


def _page_field(par):
    run = par.add_run()
    f1 = OxmlElement("w:fldChar")
    f1.set(qn("w:fldCharType"), "begin")
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = "PAGE"
    f2 = OxmlElement("w:fldChar")
    f2.set(qn("w:fldCharType"), "end")
    run._r.append(f1)
    run._r.append(it)
    run._r.append(f2)
    _set_run_font(run, size=9, color=GRAY)


# ---------------------------------------------------------------- 内容构件
def h1(doc, text, kicker=None):
    if kicker:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(14)
        p.paragraph_format.space_after = Pt(1)
        r = p.add_run(kicker)
        _set_run_font(r, size=9, bold=True, color=BLUE)
    p = doc.add_paragraph(style="Heading 1")
    r = p.add_run(text)
    _set_run_font(r, size=17, bold=True, color=NAVY)
    p.paragraph_format.space_before = Pt(4 if kicker else 18)
    p.paragraph_format.space_after = Pt(10)
    _title_bottom_border(p, color=BLUE, size=8)
    return p


def h2(doc, text, color=BLUE):
    p = doc.add_paragraph(style="Heading 2")
    r = p.add_run(text)
    _set_run_font(r, size=12.5, bold=True, color=color)
    p.paragraph_format.space_before = Pt(13)
    p.paragraph_format.space_after = Pt(5)
    return p


def h3(doc, text):
    p = doc.add_paragraph()
    r = p.add_run(text)
    _set_run_font(r, size=10.5, bold=True, color=DEEP)
    p.paragraph_format.space_before = Pt(9)
    p.paragraph_format.space_after = Pt(3)
    return p


def para(doc, text="", size=10.5, color=NAVY, bold=False, space_after=6, indent=0.0,
         align=None, line=1.55):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    pf.line_spacing = line
    pf.first_line_indent = Cm(indent)
    if align is not None:
        p.alignment = align
    if text:
        r = p.add_run(text)
        _set_run_font(r, size=size, bold=bold, color=color)
    return p


def rich(doc, chunks, size=10.5, line=1.55, space_after=6, bullet=False, indent=0.6):
    """chunks: [(text, {bold/color/size}), ...]"""
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    pf.line_spacing = line
    if bullet:
        pf.left_indent = Cm(indent)
        pf.first_line_indent = Cm(-0.42)
    for text, style in chunks:
        style = style or {}
        r = p.add_run(text)
        _set_run_font(
            r,
            size=style.get("size", size),
            bold=style.get("bold"),
            color=style.get("color", NAVY),
            italic=style.get("italic"),
        )
    return p


def bullet(doc, text, color=NAVY, size=10.5, mark="·", mark_color=BLUE, space_after=4):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.62)
    pf.first_line_indent = Cm(-0.42)
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    pf.line_spacing = 1.5
    r = p.add_run(f"{mark} ")
    _set_run_font(r, size=size, bold=True, color=mark_color)
    r2 = p.add_run(text)
    _set_run_font(r2, size=size, color=color)
    return p


def numbered(doc, n, title, text, size=10.5):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.95)
    pf.first_line_indent = Cm(-0.95)
    pf.space_before = Pt(0)
    pf.space_after = Pt(5)
    pf.line_spacing = 1.5
    r = p.add_run(f"{n:02d}  ")
    _set_run_font(r, size=size + 0.5, bold=True, color=BLUE)
    if title:
        r2 = p.add_run(title)
        _set_run_font(r2, size=size, bold=True, color=NAVY)
    if text:
        r3 = p.add_run(text)
        _set_run_font(r3, size=size, color=GRAY if title else NAVY)
    return p


def spacer(doc, pt=6):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1
    r = p.add_run("")
    _set_run_font(r, size=max(pt / 2, 1))
    return p


def table(doc, headers, rows, widths, header_bg=BLUE, font=9, header_font=9,
          align_center=None, first_col_bold=False, zebra=True):
    """widths: 每列宽度（cm），长度需与列数一致。"""
    ncol = len(headers) if headers else len(rows[0])
    t = doc.add_table(rows=0, cols=ncol)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    _table_borders(t)
    align_center = align_center or []

    def fill_row(values, is_header=False):
        row = t.add_row()
        _keep_row_together(row)
        for i, val in enumerate(values):
            cell = row.cells[i]
            cell.width = Cm(widths[i])
            _cell_margins(cell)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.28
            if is_header or i in align_center:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            lines = str(val).split("\n")
            for k, line in enumerate(lines):
                if k:
                    p = cell.add_paragraph()
                    p.paragraph_format.space_before = Pt(0)
                    p.paragraph_format.space_after = Pt(2)
                    p.paragraph_format.line_spacing = 1.28
                    if is_header or i in align_center:
                        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                r = p.add_run(line)
                _set_run_font(
                    r,
                    size=header_font if is_header else font,
                    bold=True if (is_header or (first_col_bold and i == 0)) else None,
                    color="FFFFFF" if is_header else NAVY,
                )
            if is_header:
                _shade(cell, header_bg)
            elif zebra and len(t.rows) % 2 == 0:
                _shade(cell, LIGHT)

    if headers:
        fill_row(headers, is_header=True)
        _repeat_header(t.rows[0])
    for values in rows:
        fill_row(values)
    _apply_widths(t, widths)
    return t


def callout(doc, title, lines, accent=BLUE, bg=LIGHT2, title_color=None):
    t = doc.add_table(rows=1, cols=1)
    t.autofit = False
    _no_borders(t)
    cell = t.rows[0].cells[0]
    cell.width = CONTENT_W
    _shade(cell, bg)
    _cell_margins(cell, top=150, bottom=150, left=230, right=200)
    _cell_left_accent(cell, accent, size=28)
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.4
    r = p.add_run(title)
    _set_run_font(r, size=10.5, bold=True, color=title_color or accent)
    for i, line in enumerate(lines):
        p2 = cell.add_paragraph()
        p2.paragraph_format.space_before = Pt(0)
        p2.paragraph_format.space_after = Pt(0 if i == len(lines) - 1 else 3)
        p2.paragraph_format.line_spacing = 1.5
        bold = False
        color = NAVY
        if isinstance(line, tuple):
            line, opts = line
            bold = opts.get("bold", False)
            color = opts.get("color", NAVY)
        r2 = p2.add_run(line)
        _set_run_font(r2, size=10, bold=bold, color=color)
    _apply_widths(t, [16.6])
    spacer(doc, 8)
    return t


def code_block(doc, text, bg=CODEBG, fg="E8EFF7"):
    t = doc.add_table(rows=1, cols=1)
    t.autofit = False
    _no_borders(t)
    cell = t.rows[0].cells[0]
    cell.width = CONTENT_W
    _shade(cell, bg)
    _cell_margins(cell, top=140, bottom=140, left=200, right=200)
    lines = text.split("\n")
    p = cell.paragraphs[0]
    for i, line in enumerate(lines):
        if i:
            p = cell.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.35
        r = p.add_run(line if line else " ")
        _set_run_font(r, name=MONO, size=8.8, color=fg)
    _apply_widths(t, [16.6])
    spacer(doc, 8)
    return t


# ---------------------------------------------------------------- 文档骨架
def setup():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.0)
    sec.bottom_margin = Cm(1.9)
    sec.left_margin = Cm(2.2)
    sec.right_margin = Cm(2.2)
    sec.header_distance = Cm(1.2)
    sec.footer_distance = Cm(1.1)

    normal = doc.styles["Normal"]
    normal.font.name = CJK
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = RGBColor.from_string(NAVY)
    rpr = normal.element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.append(rf)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(attr), CJK)
    normal.paragraph_format.line_spacing = 1.55

    for name in ("Heading 1", "Heading 2", "Heading 3"):
        st = doc.styles[name]
        st.font.name = CJK
        st.font.color.rgb = RGBColor.from_string(NAVY)
        st.font.bold = True
        rpr2 = st.element.get_or_add_rPr()
        rf2 = rpr2.find(qn("w:rFonts"))
        if rf2 is None:
            rf2 = OxmlElement("w:rFonts")
            rpr2.append(rf2)
        for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            rf2.set(qn(attr), CJK)

    # 页脚
    footer = sec.footer
    fp = footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = fp.add_run("LabPilot 智实验 ｜ 项目介绍 · 海报设计需求　—　")
    _set_run_font(r, size=9, color=GRAY)
    _page_field(fp)

    props = doc.core_properties
    props.title = "LabPilot 智实验 · 项目介绍与海报设计需求"
    props.subject = "iCAN 2026 AI 应用创新挑战赛 · 软件赛道 · 教育科研"
    props.author = "LabPilot 团队"
    props.keywords = "LabPilot;可审计;实验过程;断言;证据链;海报设计"
    props.comments = "项目介绍 + 海报设计需求书（外部协作版）"
    return doc


def cover(doc):
    strip = doc.add_table(rows=1, cols=1)
    _no_borders(strip)
    c = strip.rows[0].cells[0]
    c.width = CONTENT_W
    _shade(c, BLUE)
    _cell_margins(c, top=40, bottom=40, left=0, right=0)
    p = c.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run(" ")
    _set_run_font(r, size=2, color="FFFFFF")
    _apply_widths(strip, [16.6])

    spacer(doc, 26)

    logo = ROOT / "logo.png"
    if logo.exists():
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_after = Pt(14)
        p.add_run().add_picture(str(logo), width=Cm(3.1))

    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run("LabPilot 智实验")
    _set_run_font(r, size=34, bold=True, color=NAVY)

    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(14)
    r = p.add_run("可审计的实验过程智能体")
    _set_run_font(r, size=17, bold=True, color=BLUE)

    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run("让「我改好了」变成可复现的运行证据")
    _set_run_font(r, size=13, bold=True, color=DEEP)

    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(22)
    r = p.add_run("AI 不做裁判，只做解释者")
    _set_run_font(r, size=11, color=GRAY)

    table(
        doc,
        ["项目", "说明"],
        [
            ["文档用途", "① 让外部协作方 30 分钟内看懂项目；② 提供可直接执行的海报设计需求"],
            ["赛事", "2026 年 iCAN 大学生创新创业大赛 · AI 应用创新挑战赛（已进入全国总决赛）"],
            ["赛道", "软件赛道 · 教育科研"],
            ["作品形态", "Web 应用：React 19 + TypeScript 前端，FastAPI + Python 后端，单进程可本地离线运行"],
            ["代码规模", "前端 5 个页面；后端 11 个接口（含 SSE 流式轨迹与沙箱证据执行）；27 项自动化测试"],
            ["版本", f"v1.0　·　{_dt.date.today().isoformat()}"],
            ["团队 / 联系人", "【待填写：团队名称、成员、指导教师、联系方式】"],
        ],
        widths=[3.2, 13.4],
        font=9.2,
        first_col_bold=True,
    )

    spacer(doc, 16)
    callout(
        doc,
        "给做海报的同学：怎么用这份文档",
        [
            "① 只想快速理解项目 → 看第 1、3 章（5 分钟）",
            "② 明确要画什么 → 直接看第 9 章「海报设计需求」，这是硬约束",
            "③ 要现成文字 → 第 10 章可直接复制，不需要自己改口吻",
            "④ 要图/图标/截图 → 第 11 章有素材路径和需要补拍清单",
            "⑤ 不确定某个说法能不能上墙 → 第 12 章是官方口径",
        ],
        accent=MINT,
        bg="F2FBF8",
        title_color=TEAL,
    )

    doc.add_page_break()


def toc(doc):
    h1(doc, "文档地图", kicker="CONTENTS")
    para(
        doc,
        "本文件既是项目介绍，也是交付给设计方的需求书。第 1–8 章回答「这是什么、为什么值得做」，"
        "第 9、10 章回答「海报上放什么、怎么放」。所有数字与说法都可追溯到仓库内文档，"
        "第 12 章附统一口径，避免不同材料之间数字打架。",
        color=GRAY,
        space_after=10,
    )
    rows = [
        ["1", "一页看懂", "30 秒版本：定位、问题、做法、差异、状态", "必读"],
        ["2", "问题从哪里来", "学生 / 教师 / 通用 AI 三个真实场景", "讲故事的素材"],
        ["3", "核心做法：证据链", "执行 → 采集 → 断言 → 诊断 → 修正，全流程", "核心，海报主视觉来源"],
        ["4", "产品全景与功能", "主流程、5 个页面、6 项功能", "功能条 / 图标设计"],
        ["5", "技术架构与安全边界", "架构图、三层降级、沙箱隔离", "技术角标可选用"],
        ["6", "AI 到底用在哪", "AI 负责什么、非 AI 判据负责什么", "回应「是不是套壳」"],
        ["7", "实测数据", "可上墙的数字及口径", "数据条的来源"],
        ["8", "价值、前景与边界", "三类角色、可迁移课程、商业模式、诚实边界", "结尾与落款"],
        ["9", "海报设计需求", "尺寸、信息层级、主视觉、配色、版式、避坑、验收", "必读，硬约束"],
        ["10", "可直接使用的文案", "主标题、副标题、卖点、数据条、落款，复制即用", "必读"],
        ["11", "素材清单", "已有素材路径 + 需要补拍的截图", "开工前先对齐"],
        ["12", "口径问答", "被问到怎么答；术语表；数字口径统一", "改稿时的裁判"],
    ]
    table(doc, ["章", "标题", "内容", "对海报的用处"], rows,
          widths=[1.0, 4.0, 7.4, 4.2], font=9, align_center=[0], first_col_bold=True)
    spacer(doc, 10)
    callout(
        doc,
        "一句话记住这个项目",
        [
            ("别人家的 AI 助教在「讲题」，我们在「验货」——学生提交的不是一句「我改好了」，"
             "而是一次真实执行留下的退出码、输出和产物；对错由断言判定，AI 只负责解释。", {"bold": False}),
        ],
        accent=BLUE,
    )
    doc.add_page_break()


# ---------------------------------------------------------------- 正文
def chapter_1(doc):
    h1(doc, "一页看懂", kicker="第 1 章 · 30 秒版本")
    rows = [
        ["项目名称", "LabPilot 智实验（LabPilot）"],
        ["一句话定位", "一个可审计的实验过程智能体：把「我改好了」换成可复现的运行证据"],
        ["面向对象", "高校实验课学生（主）；实验课教师、实验中心（次）"],
        ["解决的问题", "学生卡在报错前无法自助；教师无法逐一核对过程；通用大模型无法确认「是否真的运行过」"],
        ["核心做法", "代码在受控沙箱里真实执行 → 采集退出码 / 标准输出 / 产物文件 → 断言逐条判定 →\nAgent 只在证据上做诊断与分级提示"],
        ["关键差异", "判定不靠模型印象，靠可复现证据；模型从「裁判」降级为「解释者」"],
        ["当前状态", "完整可运行原型：指导书解析、分步导航、沙箱证据核验、分级提示、学习分析、教师视图"],
        ["演示形态", "全程本机离线可跑（本地模型 + 规则兜底），判定标准与云端一致"],
    ]
    table(doc, ["项目", "内容"], rows, widths=[3.0, 13.6], font=9.4, first_col_bold=True)

    h2(doc, "三种长度的一句话（按场合挑一句）")
    bullet(doc, "海报 / 展板：让「我改好了」，变成可复现的证据", size=10.5)
    bullet(doc, "口头介绍：「别人让 AI 判断对错，我们让 AI 在可复现的证据上做审计。」")
    bullet(doc, "产品语境：「让每一步实验，都有清晰的下一步。」（产品首页原句，语气最温和）")
    spacer(doc, 4)
    para(
        doc,
        "注意：这三句不是同义改写，语气强度依次递减。海报主标题建议用第一句；"
        "如果投放场合是学院/教务（偏保守），用第三句；答辩口播用第二句。",
        size=9.5,
        color=GRAY,
    )


def chapter_2(doc):
    h1(doc, "问题从哪里来：三个真实场景", kicker="第 2 章 · 痛点")
    para(
        doc,
        "实验课的真实困境不是「没人讲原理」，而是「没人核对过程」。三方的困境环环相扣：",
        color=GRAY,
        space_after=8,
    )
    table(
        doc,
        ["角色", "现场是什么样", "后果"],
        [
            ["学生",
             "实验课代码报错，面对一屏 Traceback 无从下手；网上搜到的答案与本节课指导书要求不匹配，越改越偏。",
             "卡住的时间远超写代码的时间，最后靠抄或在群里等回复。"],
            ["教师",
             "一个班 40–120 人，无法逐行看代码；批改时只能看到「交没交」，看不到「错在哪、错了几次、是否自己改对」。",
             "过程性评价缺数据，只能给结果分。"],
            ["通用 AI 助教",
             "大模型很会讲原理，但无法确认学生是否真的运行过。学生把「输出尺寸 480×320」直接打进输入框，模型就认为「已完成」。",
             "「看起来对」被当成「确实对」，反而掩盖了真实错误。"],
        ],
        widths=[2.6, 8.8, 5.2],
        font=9.2,
        first_col_bold=True,
        align_center=[0],
    )
    spacer(doc, 8)
    callout(
        doc,
        "所以缺的不是「会讲题的 AI」，而是「能核对过程的判据」",
        [
            "这句话是整个项目的起点，也是海报最该传达的意思。设计上可以把它做成一句短的对比句：",
            ("会讲题的 AI 很多　→　能核对过程的判据很少", {"bold": True, "color": DEEP}),
        ],
        accent=AMBER,
        bg="FFF9F2",
        title_color=AMBER,
    )


def chapter_3(doc):
    h1(doc, "核心做法：把「我改好了」换成可复现的证据", kicker="第 3 章 · 核心创新")
    para(
        doc,
        "学生点一次「运行并核验断言」，系统做六件事。这就是海报主视觉最该画的那条链路：",
        color=GRAY,
        space_after=8,
    )
    steps = [
        ("提交", "　学生提交当前代码（或直接粘贴报错文本）。"),
        ("沙箱执行", "　后端在独立工作目录、独立进程里真实运行代码，超时强杀，最小环境变量，输入输出白名单。"),
        ("采集证据", "　退出码、标准输出、产物文件（含图像宽高与 sha256）、耗时、隔离级别。"),
        ("断言判定", "　按指导书验收标准生成的断言逐条核验，输出「本步验收 N/M 通过」。"),
        ("诊断解释", "　仅当断言未通过时，Agent 引用失败断言给出问题位置、原因、第一步该查什么。"),
        ("学生改对", "　提示分三级收敛范围，不直接给答案；改完再跑一次，通过才解锁下一步。"),
    ]
    for i, (title, text) in enumerate(steps, 1):
        numbered(doc, i, title, text, size=10.2)

    h2(doc, "证据里到底有什么")
    table(
        doc,
        ["证据项", "说明", "示例"],
        [
            ["退出码", "进程真实返回值，非 0 即失败", "exit_code = 0"],
            ["标准输出", "程序打印内容，可做包含 / 排除 / 正则断言", "output_shape = (320, 480, 3)"],
            ["产物文件", "真实落盘的文件，可校验存在性、体积、图像宽高", "demo_result_fixed.png　480×320"],
            ["文件指纹", "产物 sha256，保证「这份产物就是这次运行产生的」", "sha256: f5940f33…"],
            ["耗时", "执行耗时，超时即判失败", "216 ms"],
            ["隔离级别", "本次执行用的是进程级还是容器级隔离，如实写进响应", "process / container"],
        ],
        widths=[2.6, 9.6, 4.4],
        font=9.2,
        first_col_bold=True,
    )

    h2(doc, "断言库：判定只用这些，不用模型的感觉")
    table(
        doc,
        ["断言", "判定内容", "典型用途"],
        [
            ["exit_code", "进程退出码是否为 0", "「跑通了没有」"],
            ["stdout_contains", "标准输出是否包含指定片段", "「打印了目标尺寸吗」"],
            ["stdout_absent", "标准输出是否不含某些报错文本", "「没有 Traceback 吧」"],
            ["stdout_regex", "标准输出是否匹配正则", "「尺寸格式对不对」"],
            ["artifact_exists", "产物文件是否存在", "「结果图存了吗」"],
            ["artifact_size", "产物图像的宽高是否等于目标尺寸", "「是不是真的 480×320」"],
            ["artifact_bytes_gt", "产物体积是否大于阈值", "「是不是一张全黑的空图」"],
        ],
        widths=[3.6, 7.6, 5.4],
        font=9.2,
    )

    spacer(doc, 6)
    callout(
        doc,
        "三条不能破的规矩（也是海报最值得强调的价值观）",
        [
            ("1. 模型不能推翻执行结果。", {"bold": True, "color": DEEP}),
            "　断言说没过，就是没过；模型的解释只能引用失败项。",
            ("2. 未通过的断言原样进反馈。", {"bold": True, "color": DEEP}),
            "　不美化、不概括，学生看到的就是系统看到的。",
            ("3. 隔离级别如实写进响应。", {"bold": True, "color": DEEP}),
            "　现场被问「安全吗」，答案是打开响应字段给对方看。",
        ],
        accent=TEAL,
        bg="F2FBF8",
        title_color=TEAL,
    )
    para(
        doc,
        "主动说明的边界（不回避，反而加分）：断言是必要非充分——它能证明「跑通了、产物对」，"
        "不能完全证明「图像内容在语义上正确」，后者由 Agent 的代码审查补位。这句话适合放在海报底部小字或展板说明里。",
        size=9.5,
        color=GRAY,
    )


def chapter_4(doc):
    h1(doc, "产品全景与功能", kicker="第 4 章 · 功能")
    h2(doc, "主流程（适合做海报上的横向流程条）")
    code_block(
        doc,
        "上传指导书  →  结构化确认  →  分步工作台（写代码 / 运行 / 诊断 / 提示 / 验收）  →  学习分析",
        bg=LIGHT2,
        fg=NAVY,
    )
    para(doc, "页面共 5 屏：首页 · 新建实验 · 确认要求 · 实验工作台 · 学习分析（另有教师视图）。",
         color=GRAY, space_after=8)

    h2(doc, "六项功能")
    table(
        doc,
        ["#", "功能", "输入 → 输出", "设计要点（做图标时的抓手）"],
        [
            ["①", "指导书解析", "PDF / DOCX / TXT（≤10 MB）→ 实验目标、环境要求、分步任务（每步含完成标准与提交物）、提交清单",
             "扫描版 PDF 明确提示不做 OCR，不假装成功；解析结果可人工核对再开跑"],
            ["②", "步骤导航与解锁", "上一步验收结果 → 当前步「进行中」、后续步「完成前置步骤后解锁」",
             "不跳步、不静默失败；锁定态要设计得清楚而不用大红叉"],
            ["③", "错误诊断", "代码 / 报错文本（可上传 .py/.txt/.log ≤100 KB）→ 结构化诊断卡：问题位置、类型、严重度、可能原因、第一步查什么、下一步动作",
             "模型不许编造行号，不确定时给「证据不足」"],
            ["④", "分级提示", "提示请求次数 → L1 只给方向、L2 缩小到位置、L3 解释并建议局部改法，不给完整答案",
             "提示次数计入学习分析，形成「提示依赖度」"],
            ["⑤", "证据核验（核心）", "学生代码 → 沙箱执行证据 + 断言清单 N/M + 产物对比图",
             "海报主视觉就是这个：绿通过的断言 + 红未通过的断言 + 产物图"],
            ["⑥", "学习分析", "本次会话真实操作 → 完成度、诊断次数、提示次数、成功修复次数、错误类型分布、下一步建议",
             "数据全部来自真实操作，不做假数据填充"],
        ],
        widths=[0.9, 3.0, 7.3, 5.4],
        font=9.0,
        align_center=[0],
    )
    spacer(doc, 6)
    para(
        doc,
        "教师视图（次要，海报不必突出）：会话数、证据通过率、常见问题分布、最近活跃会话、"
        "单会话时间线——只看过程指纹，不存学生代码正文。",
        size=9.5,
        color=GRAY,
    )


def chapter_5(doc):
    h1(doc, "技术架构与安全边界", kicker="第 5 章 · 技术")
    h2(doc, "架构（可画成方框图）")
    code_block(
        doc,
        "浏览器（React 19 + Vite）\n"
        "   │  同源 /api/v1（含 SSE 流式过程轨迹）\n"
        "FastAPI 单进程\n"
        "   ├── AgentService   候选模型链 + 结构化校验 + 兜底\n"
        "   │      ├── 云端 OpenAI 兼容（qwen-plus / qwen-vl-plus）\n"
        "   │      └── 本地 Ollama（qwen3.5:2b / qwen2.5vl:3b）\n"
        "   ├── Executor       受控执行 + 断言判定 + 产物解析\n"
        "   ├── Store          过程留痕（SQLite，只存指纹不存代码正文）\n"
        "   └── 静态托管 frontend/dist（单进程即可跑整站）",
    )
    bullet(doc, "前端产物由后端托管，一条命令起服务，同源访问无 CORS 问题。")
    bullet(doc, "模型调用全部发生在服务端，浏览器不接触任何 AI 密钥。")
    bullet(doc, "过程可追溯：SSE 推送「读上下文 → 选模型 → 调用 → 校验 → 结果」的实时轨迹。")

    h2(doc, "三层降级链：模型挂了，判定标准不降级")
    code_block(
        doc,
        "云端模型  →  本地模型（Ollama）  →  规则兜底\n"
        "   任一环节失败，自动降级，并在响应里标明来源：source = \"fallback\"\n"
        "   验收结论始终来自断言（退出码 / 输出 / 产物），不受降级影响",
        bg=LIGHT2,
        fg=NAVY,
    )

    h2(doc, "沙箱隔离：如实分级的边界")
    table(
        doc,
        ["级别", "隔离内容", "适用场景"],
        [
            ["process（默认）", "独立临时目录、独立进程、超时强杀、最小环境变量、输入扩展名白名单、输出截断",
             "本地演示、课程内网"],
            ["container", "在 process 基础上再加 --network none / --memory 256m / --cpus 1 / --pids-limit 64",
             "生产 / 公网"],
            ["路线图", "gVisor / Firecracker / judge0 等专用沙箱", "后续版本"],
        ],
        widths=[3.4, 9.4, 3.8],
        font=9.2,
        first_col_bold=True,
    )


def chapter_6(doc):
    h1(doc, "AI 到底用在哪：为什么不是套壳", kicker="第 6 章 · 本质")
    para(
        doc,
        "这是评审和老师最容易问、也最容易被一句话问倒的地方。答案是一张职责切割表：",
        color=GRAY,
        space_after=8,
    )
    table(
        doc,
        ["环节", "AI 负责", "非 AI 负责（判据）"],
        [
            ["解析指导书", "抽取步骤与完成标准", "文件类型 / 大小校验、截断策略"],
            ["诊断", "解释失败原因、指出下一步", "退出码、stdout、产物尺寸断言"],
            ["提示", "按层级收敛范围", "提示次数计数、层级上限"],
            ["图片问答", "描述可见内容", "明确声明「图片不能证明实验通过」"],
            ["验收", "只解释，不判定", "断言判定（模型不可覆盖）"],
        ],
        widths=[3.2, 6.6, 6.8],
        font=9.2,
        first_col_bold=True,
    )
    spacer(doc, 8)
    h2(doc, "三条工程约束（海报上可作为小徽章 / 角标）")
    rows = [
        ["可降级", "云端 → 本地 → 规则兜底，任何一层失败都不影响验收结论"],
        ["可审计", "每次运行都有退出码、耗时、产物 hash、断言明细"],
        ["可见过程", "SSE 推送 Agent 的每一步，页面实时显示轨迹，而不是只给一个结论"],
    ]
    table(doc, ["约束", "含义"], rows, widths=[3.2, 13.4], font=9.4, first_col_bold=True)
    spacer(doc, 4)
    para(
        doc,
        "一句话口径：「大模型解决『说得像』，解决不了『判得准』。」"
        "如果海报只放一句技术向的短句，用这句；如果想更狠一点：「判定不是模型说了算，是断言说了算。」",
        size=9.8,
        color=DEEP,
        bold=False,
    )


def chapter_7(doc):
    h1(doc, "实测数据（可直接上墙的数字）", kicker="第 7 章 · 数据")
    para(
        doc,
        "下面每个数字都能在仓库中找到出处。海报只需要挑 3–4 个，不要全放。",
        color=GRAY,
        space_after=8,
    )
    table(
        doc,
        ["指标", "实测值", "口径说明"],
        [
            ["自动化用例", "27 项全通过", "backend/tests，覆盖模型调用、文件解析、结构化校验、执行沙箱、断言、留痕"],
            ["沙箱执行耗时", "200–280 ms", "OpenCV 透视变换示例，进程级隔离"],
            ["一次排错闭环", "9 秒级", "提交代码 → 执行 → 断言 → 诊断反馈的完整一轮（云端模型）"],
            ["云端诊断时延", "8.0 / 9.2 / 12.1 s", "qwen-plus，连测 3 轮"],
            ["云端提示时延", "4.8 / 4.9 / 11.2 s", "qwen-plus，连测 3 轮"],
            ["图片描述时延", "5.8 s", "qwen-vl-plus"],
            ["本地视觉模型", "44.7 s", "qwen2.5vl:3b，断网兜底用，慢但可用"],
            ["断网可用性", "可用，判定标准不变", "本地模型 + 规则兜底；验收结论仍来自断言"],
        ],
        widths=[3.4, 4.6, 8.6],
        font=9.2,
        first_col_bold=True,
    )
    spacer(doc, 8)
    callout(
        doc,
        "数据使用纪律（很重要，写错会被追问）",
        [
            "· 不要写「诊断准确率 95%」——目前还没有评测集，准确率尚未量化。",
            "· 不要写「已在 XX 门课上线」「N 名学生试用」——试点数据尚未采集，属于路线图。",
            "· 27 项 = 当前仓库实测；旧稿里的 35 项是含规划用例的口径，对外统一用 27 项。",
            "· 时延是「本机 + 指定模型的实测」，不同网络与机器会有差异，海报不必标机器，但口播要说清。",
        ],
        accent=RED,
        bg="FFF7F6",
        title_color=RED,
    )


def chapter_8(doc):
    h1(doc, "价值、前景与边界", kicker="第 8 章 · 意义")
    h2(doc, "三类角色各自得到什么")
    table(
        doc,
        ["角色", "真实诉求", "对应能力"],
        [
            ["学生", "「我现在这一步到底错在哪，下一步查什么」", "诊断卡、三级提示、断言清单"],
            ["教师", "「谁卡住了、卡在哪一类问题、要不要干预」", "学习分析、错误分布、诊断次数"],
            ["实验中心", "「过程有没有留痕，能不能复核」", "运行证据（退出码 / 产物 / 断言）、过程时间线"],
        ],
        widths=[2.6, 7.6, 6.4],
        font=9.2,
        first_col_bold=True,
        align_center=[0],
    )

    h2(doc, "为什么它能长大")
    bullet(doc, "横向：断言库可扩展，同一引擎可复用到任何「有可执行产物」的课程——计算机视觉、数据分析、"
                "嵌入式、网络、算法实验。")
    bullet(doc, "纵向：从单次实验 → 一门课程 → 专业培养方案，沉淀过程性评价数据。")
    bullet(doc, "可迁移资产：指导书解析、断言判定、证据留痕三件套，与具体学科无关。")
    bullet(doc, "商业模式：B2B2C，学院 / 实验中心按课程或席位付费，学生免费；卖的是过程留痕与验收判据，"
                "不是对话次数。")

    h2(doc, "诚实的边界（写在展板底部比藏起来更有说服力）")
    bullet(doc, "尚无登录与多租户隔离，当前是单机部署。", mark_color=AMBER)
    bullet(doc, "实验草稿存在浏览器本地存储，跨设备同步待做。", mark_color=AMBER)
    bullet(doc, "沙箱默认进程级，容器级为可选开关，专用沙箱在路线图。", mark_color=AMBER)
    bullet(doc, "诊断准确率尚未量化，评测集（30–50 条真实错误样本）是下一步。", mark_color=AMBER)


def chapter_9(doc):
    h1(doc, "海报设计需求（硬约束）", kicker="第 9 章 · DESIGN BRIEF")
    para(
        doc,
        "本章是给设计方的执行清单。前面的章节是「素材」，本章是「规格」。有冲突时以本章为准。",
        color=GRAY,
        space_after=10,
    )

    h2(doc, "9.1 用途与尺寸")
    table(
        doc,
        ["规格", "尺寸", "分辨率 / 色彩", "用途与注意事项"],
        [
            ["主稿：A2 竖版", "420 × 594 mm（含 3 mm 出血 → 426 × 600 mm）", "300 dpi / CMYK 印刷版 + RGB 屏幕版",
             "展架、答辩现场展板。主标题字高 ≥ 40 mm，正文 ≥ 14 pt"],
            ["变体：A3 竖版", "297 × 420 mm（出血同上）", "300 dpi / CMYK",
             "物料打印、内部张贴。同一套版式等比缩小，不要重排"],
            ["变体：易拉宝", "800 × 2000 mm", "100–150 dpi / CMYK",
             "顶部 150 mm、底部 200 mm 不放关键信息（卷轴遮挡区）"],
            ["变体：微信长图", "1080 × 1920 px", "72 dpi / RGB（sRGB）",
             "线上传播。按 9 屏信息密度排，一屏一个信息点"],
            ["变体：横版 16:9", "1920 × 1080 px", "72 dpi / RGB",
             "PPT 首屏、视频片头。把竖版的上半部分重排成左右结构"],
        ],
        widths=[3.0, 4.4, 4.0, 5.2],
        font=8.8,
        first_col_bold=True,
    )
    para(doc, "优先交付 A2 竖版；其余变体在主稿确认后再做，避免四处改。", size=9.5, color=GRAY)

    h2(doc, "9.2 信息层级：一眼 / 三秒 / 走近看")
    table(
        doc,
        ["层级", "距离", "必须包含的信息", "占比建议"],
        [
            ["一级", "1 米外一眼看到",
             "① 项目名「LabPilot 智实验」　② 主标题一句话（见 10.1）　③ 主视觉（证据对比 / 断言清单）",
             "画面 40–50%"],
            ["二级", "3 秒扫过",
             "④ 一句话定位（可审计的实验过程智能体）　⑤ 三条卖点（见 10.3）　⑥ 流程条 6 个标签（见 10.5）",
             "画面 25–30%"],
            ["三级", "走近细看",
             "⑦ 3–4 个数字（见 10.4）　⑧ 技术小字：沙箱隔离 / 三层降级 / 模型不可推翻断言　⑨ 赛事、赛道、团队、二维码位",
             "画面 20–25%"],
        ],
        widths=[1.4, 3.0, 9.4, 2.8],
        font=9.0,
        align_center=[0, 1, 3],
    )
    para(
        doc,
        "硬性提醒：一级信息之外的全部内容，都是「走近才读」的。不要把技术细节塞进主标题区——"
        "评审在 1 米外只会看到字号最大的那两行。",
        size=9.5,
        color=GRAY,
    )

    h2(doc, "9.3 主视觉：三个推荐方案")
    table(
        doc,
        ["方案", "画面", "为什么推荐", "实现难度"],
        [
            ["A（首选）\n证据对比卡",
             "左右/上下对比两张图：左边「错误结果」（翻折、黑屏）配红色「✗ 断言 2/5 未通过」；"
             "右边「修正结果」配绿色「✓ 断言 5/5 通过」。中间一条箭头写「跑一次，才知道」",
             "一眼讲清「判定来自真实产物，不是模型感觉」；不依赖任何 AI 意象；评审 3 秒能读懂",
             "低：素材已有（第 11 章），需要补一张工作台截图做背景"],
            ["B\n断言清单特写",
             "放大一张断言清单：3 条红色未通过 + 2 条绿色通过，每条后面跟具体原因"
             "（如 artifact_size 期望 480×320，实际 320×480）",
             "最硬核、最有说服力；适合放在技术展板或答辩背板",
             "中：需要补拍高分辨率截图，或按截图重绘一份矢量清单（更干净）"],
            ["C\n工作台全景",
             "三栏工作台截图（步骤路径 / 代码与证据 / Agent 对话），叠加一个高亮圈标注「运行并核验断言」按钮",
             "信息量最大，能说明「这是一个真产品」；适合做大面积背景分区",
             "中：截图需要清理浏览器 chrome、隐藏个人信息"],
        ],
        widths=[2.6, 6.2, 5.4, 2.4],
        font=8.8,
        first_col_bold=True,
    )
    spacer(doc, 4)
    callout(
        doc,
        "明确不要的视觉方向",
        [
            "· 机器人头像、发光大脑、神经网络连线、蓝色科技光效——这类图会让人立刻归类为「套壳 AI」；",
            "· 满屏代码雨、绿色终端字体——暗示这是程序员工具，会削弱「教育」属性；",
            "· 「AI 生成中…」的加载动画意象——我们讲的恰恰是「不靠 AI 猜」。",
            "推荐的情绪：冷静、可信、可核对。像实验记录本与验收单，而不是科幻海报。",
        ],
        accent=AMBER,
        bg="FFF9F2",
        title_color=AMBER,
    )

    h2(doc, "9.4 配色与字体")
    para(doc, "配色取自产品真实 UI（frontend/src/styles.css），海报沿用同一套色，"
              "才能让人「看完海报打开产品」时是同一件东西。", size=9.5, color=GRAY, space_after=6)
    table(
        doc,
        ["角色", "色值", "用在哪", "占比"],
        [
            ["主色 · 蓝", "#1D4ED8", "主标题强调、关键按钮、流程箭头、图标主色", "20–25%"],
            ["深色 · 墨蓝", "#17243A", "主标题正文、深色区块底", "15%"],
            ["底色 · 浅灰蓝", "#F6F8FB / #EDF3FB", "大面积背景、信息卡底", "45–50%"],
            ["正向 · 青绿", "#0F766E", "通过项、勾选、已完成", "5–8%"],
            ["负向 · 砖红", "#B0392F", "未通过项、错误标注（只用于真错误，不要当装饰色）", "3–5%"],
            ["警告 · 琥珀", "#A65A0A", "进行中、待复验", "3%"],
            ["点缀 · 薄荷", "#80F0D2", "小面积亮点、图标细节、视觉呼吸点", "≤2%"],
        ],
        widths=[3.0, 4.4, 7.6, 1.6],
        font=9.0,
        first_col_bold=True,
        align_center=[3],
    )
    bullet(doc, "中文：思源黑体 / 微软雅黑（Bold 做大标题，Regular 做正文，不要用宋体做数字）。")
    bullet(doc, "英文与数字：Inter 或 DIN，数字建议加粗并单独调大，数据条会更有力。")
    bullet(doc, "等宽（放代码/断言片段）：JetBrains Mono 或 Consolas。")
    bullet(doc, "印刷提醒：#1D4ED8 转 CMYK 会偏紫，大面积深蓝请打样；屏幕版保持 sRGB 原值。")

    h2(doc, "9.5 版式骨架（A2 竖版，自上而下）")
    table(
        doc,
        ["区块", "高度占比", "放什么", "注意"],
        [
            ["顶部标识带", "6%", "logo（左）+ 赛事名与赛道（右，小字）", "留白，不要压图"],
            ["主标题区", "20%", "项目名 + 主标题一句话（2 行内）", "主标题字高 ≥ 40 mm；项目名字号略小于主标题"],
            ["主视觉区", "34%", "方案 A/B/C 任选其一", "整个画面唯一的「重」元素，其他都轻"],
            ["三卖点区", "14%", "三个并列小卡（图标 + 8–16 字 + 一行小字）", "三卡等宽对齐，图标风格统一"],
            ["流程条", "8%", "6 个标签 + 箭头", "横向等距，箭头不要花哨"],
            ["数据条", "8%", "3–4 个大数字 + 单位 + 一行口径", "数字最大，说明最小"],
            ["底部落款", "10%", "团队 / 单位 / 联系方式 / 二维码位 / 诚实边界一句话", "二维码如无线上链接就删掉，不要留空框"],
        ],
        widths=[2.8, 2.2, 7.4, 4.2],
        font=9.0,
        align_center=[1],
        first_col_bold=True,
    )

    h2(doc, "9.6 视觉避坑清单")
    for text in [
        "不要把示意图说成程序运行输出。demo 里的两张结果图是脚本生成的「示意图」，"
        "若上墙必须标注「示意图」，否则一旦被问「这是哪次运行的」就崩。",
        "不要出现「演示模式 / 写死 / Fallback / 假数据」等字样——这些是产品内部机制，不是卖点。",
        "不要写没有依据的数字（准确率、上线课程数、试用人数）。第 7 章给了可用与不可用清单。",
        "不要把「断网可运行」简化成「不需要 AI」——准确说法是「模型可降级，判定标准不变」。",
        "不要用未授权的第三方字体与图库素材；如需人物照片，用团队自有或明确授权素材。",
        "不要放学生真实姓名、学号、学校邮箱等个人信息（截图里也不行，需打码或裁掉）。",
    ]:
        bullet(doc, text, mark="！", mark_color=RED)

    h2(doc, "9.7 交付物与验收清单")
    table(
        doc,
        ["交付物", "要求"],
        [
            ["源文件", "AI / PSD，图层命名清晰（标题 / 主视觉 / 数据 / 落款 分组）"],
            ["印刷文件", "PDF/X-4，300 dpi，3 mm 出血，字体转曲或附字体包"],
            ["屏幕文件", "JPG / PNG（RGB，sRGB），长边 ≤ 4000 px，文件 ≤ 5 MB"],
            ["命名规范", "LabPilot_海报_A2竖版_v1_YYYYMMDD.pdf（版本号每次递增）"],
        ],
        widths=[3.2, 13.4],
        font=9.2,
        first_col_bold=True,
    )
    spacer(doc, 4)
    for i, text in enumerate([
        "打印一张 A4 缩样，举在 1 米外自测：主标题能不能读清。",
        "关键信息全部在安全区内（易拉宝上 150 mm / 下 200 mm 留空）。",
        "色值核对：主蓝 #1D4ED8、通过 #0F766E、未通过 #B0392F，与产品一致。",
        "所有数字与第 7 章口径一致；所有说法与第 12 章问答不矛盾。",
        "二维码（如有）实测可扫，落地页可打开。",
        "A3 缩版不重排、不丢信息、不出现文字压图。",
    ], 1):
        numbered(doc, i, "", text, size=10)


def chapter_10(doc):
    h1(doc, "可直接使用的文案（复制即用）", kicker="第 10 章 · 文案")
    para(doc, "下面每一行都是定稿口吻，设计同学不需要自己改语气；如需改动请走第 12 章口径。",
         color=GRAY, space_after=10)

    h2(doc, "10.1 主标题候选（选一条，不要叠用）")
    table(
        doc,
        ["#", "文案", "适合场景", "语气"],
        [
            ["1 ★推荐", "让「我改好了」，变成可复现的证据", "通用主标题，最贴项目主张", "有力、克制"],
            ["2", "AI 不做裁判，只做解释者", "技术向展板、答辩背板", "锋利"],
            ["3", "会讲题的 AI 很多，能核对过程的判据很少", "面向学院/教务的介绍", "对比式"],
            ["4", "实验课的每一步，都留下可核对的证据", "面向实验中心/管理者", "稳健"],
            ["5", "让每一步实验，都有清晰的下一步", "面向学生、招新、公众号", "温和（产品原句）"],
        ],
        widths=[1.8, 8.0, 4.6, 2.2],
        font=9.2,
        align_center=[0, 3],
    )

    h2(doc, "10.2 副标题 / 定位行")
    bullet(doc, "LabPilot 智实验 · 可审计的实验过程智能体")
    bullet(doc, "指导书解析 → 分步导航 → 沙箱执行 → 断言核验 → 分级提示 → 学习分析")
    bullet(doc, "代码真跑一遍，才对下一步说话", mark_color=TEAL)

    h2(doc, "10.3 三条卖点（每条 ≤16 字，配一个图标）")
    table(
        doc,
        ["#", "卖点（大字）", "补充小字（可选）", "图标建议"],
        [
            ["1", "代码真跑，不是「看起来对」", "受控沙箱执行，退出码与产物都留痕", "播放键 / 终端窗 / 指纹"],
            ["2", "断言判分，模型只负责解释", "模型不能推翻执行结果", "清单勾选框 / 天平"],
            ["3", "提示分级，答案留给学生", "L1 方向 → L2 位置 → L3 局部改法", "三级台阶 / 递进箭头"],
        ],
        widths=[1.0, 5.4, 6.6, 3.6],
        font=9.2,
        align_center=[0],
    )

    h2(doc, "10.4 数据条（挑 3–4 个，不要全放）")
    table(
        doc,
        ["数字（大字）", "标签（小字）"],
        [
            ["27 项", "自动化用例，含执行沙箱与降级链，全部通过"],
            ["200–280 ms", "一次沙箱执行（OpenCV 示例）"],
            ["9 秒级", "一次排错闭环：提交 → 执行 → 断言 → 诊断"],
            ["可离线", "断网也能跑：模型降级，判定标准不变"],
        ],
        widths=[4.0, 12.6],
        font=9.2,
        align_center=[0],
    )
    para(doc, "数据条不必全是数字：第 4 条用「可离线」这类标签词，比硬凑一个百分比更可信。",
         size=9.3, color=GRAY)

    h2(doc, "10.5 流程条标签（6 个，等距排列）")
    code_block(doc, "上传指导书　→　结构化确认　→　沙箱执行　→　断言核验　→　分级诊断　→　学习分析",
               bg=LIGHT2, fg=NAVY)

    h2(doc, "10.6 落款与底部信息")
    bullet(doc, "赛事：2026 年 iCAN 大学生创新创业大赛 · AI 应用创新挑战赛（全国总决赛）")
    bullet(doc, "赛道：软件赛道 · 教育科研")
    bullet(doc, "团队：【待填写团队名称 / 成员 / 指导教师】　联系方式：【待填写】")
    bullet(doc, "二维码位：如无稳定可访问的线上入口，直接删除；不要留空二维码框。")
    bullet(doc, "边界一句话（可选，小字）：断言为必要非充分条件；当前为单机部署，无多租户隔离。")

    h2(doc, "10.7 英文点缀（可选，不要机翻长句）")
    code_block(
        doc,
        "LabPilot · Auditable Experiment Agent\n"
        "Evidence over impression.   |   Rule-based verdict, AI explanations.",
        bg=LIGHT2,
        fg=NAVY,
    )


def chapter_11(doc):
    h1(doc, "素材清单与获取方式", kicker="第 11 章 · 素材")
    h2(doc, "11.1 仓库内已有素材")
    table(
        doc,
        ["素材", "路径（相对仓库根）", "规格", "海报用法"],
        [
            ["Logo", "logo.png", "180 × 180 px，实际格式为 JPEG", "顶部标识带。当前分辨率偏低，大尺寸使用需向团队索取矢量版"],
            ["输入示例图", "demo/demo_input.png", "360 × 260 px PNG", "主视觉「左边输入」"],
            ["错误结果图（示意）", "demo/demo_result_bad.png", "480 × 320 px PNG，翻折成黑块", "主视觉「断言未通过」示例。必须标注「示意图」"],
            ["正确结果图（示意）", "demo/demo_result_fixed.png", "480 × 320 px PNG，校正后的文档", "主视觉「断言通过」示例。必须标注「示意图」"],
            ["演示指导书", "demo/LabPilot_OpenCV_透视变换_演示指导书.txt", "纯文本", "不必上墙，可作背景纹理素材"],
        ],
        widths=[3.0, 5.6, 4.2, 3.8],
        font=8.8,
        first_col_bold=True,
    )
    spacer(doc, 4)
    para(doc, "下面是把这两张示意图并排放的样子（仅作对比关系的参考，正式稿请用截图或重绘）：",
         size=9.3, color=GRAY, space_after=6)

    bad = ROOT / "demo" / "demo_result_bad.png"
    good = ROOT / "demo" / "demo_result_fixed.png"
    if bad.exists() and good.exists():
        t = doc.add_table(rows=2, cols=2)
        _no_borders(t)
        t.autofit = False
        for i, (path, caption, color) in enumerate(
            [(bad, "未通过：产物翻折成黑块", RED), (good, "通过：文档区域校正完成", TEAL)]
        ):
            c_img = t.rows[0].cells[i]
            c_img.width = Cm(8.0)
            c_img.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = c_img.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(2)
            p.add_run().add_picture(str(path), width=Cm(7.4))
            c_cap = t.rows[1].cells[i]
            c_cap.width = Cm(8.0)
            p2 = c_cap.paragraphs[0]
            p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p2.paragraph_format.space_after = Pt(8)
            r = p2.add_run(caption)
            _set_run_font(r, size=9, bold=True, color=color)
        _apply_widths(t, [8.3, 8.3])
        spacer(doc, 6)

    callout(
        doc,
        "关于这些示意图（务必先看清楚）",
        [
            "demo_result_bad.png 与 demo_result_fixed.png 是脚本生成的静态示意图，"
            "不是某次代码运行的截屏。它们非常适合表达「翻折 → 校正」的对比关系，"
            "但一旦被当成运行证据就会出问题。",
            "处理办法：① 在图角标注「示意图」；② 主视觉优先用工作台的真实截图（见 11.2）；"
            "③ 如果用重绘的矢量图，反而更干净、更适合印刷。",
        ],
        accent=RED,
        bg="FFF7F6",
        title_color=RED,
    )

    h2(doc, "11.2 需要补拍的截图（设计开工前先拿到）")
    table(
        doc,
        ["截图", "怎么截", "优先度"],
        [
            ["实验工作台主界面", "工作台三栏：左侧步骤路径（含锁定态与已验收态）、中间代码 + 证据面板、右侧 Agent 面板。"
                                  "在 Step 3 点「运行并核验断言」，等断言清单出现「2/5 未通过」再截",
             "★★★ 必需"],
            ["断言清单特写", "只截证据面板：红色未通过 3 条 + 绿色通过 2 条，带具体原因文案", "★★★ 必需"],
            ["产物对比区", "「输入图像 ↔ 本次运行产物」并排区，含 480×320 标注", "★★☆ 推荐"],
            ["AGENT TRACE 轨迹面板", "SSE 过程轨迹：读上下文 → 选模型 → 调用 → 校验 → 结果，带耗时", "★★☆ 推荐"],
            ["学习分析页", "完成度环 + 错误类型分布条 + 下一步建议", "★☆☆ 可选"],
            ["确认要求页", "结构化步骤列表 + 「Agent 解析 / Fallback」来源标记", "★☆☆ 可选"],
        ],
        widths=[3.0, 11.4, 2.2],
        font=9.0,
        first_col_bold=True,
        align_center=[2],
    )
    spacer(doc, 4)
    para(doc, "截图要求：", bold=True, size=9.8, space_after=3)
    bullet(doc, "1920 × 1080 以上，浏览器缩放 100%（Ctrl+0），不要缩放后用放大截图代替。")
    bullet(doc, "裁掉浏览器标签栏与地址栏；不要出现书签、通知、个人头像与真实姓名。")
    bullet(doc, "窗口宽度 ≥ 1440 px，保证三栏都不折行。")
    bullet(doc, "同一批截图统一窗口尺寸与缩放，拼在一起才不会有「大小不一」的廉价感。")
    bullet(doc, "命名：shot_workspace_assertions.png、shot_trace.png、shot_insight.png …")


def chapter_12(doc):
    h1(doc, "口径问答与术语表", kicker="第 12 章 · 口径")
    para(doc, "设计同学或评审可能问到的 8 个问题，标准答法如下。海报文案与这些回答不能互相矛盾。",
         color=GRAY, space_after=10)

    qa = [
        ("和直接问 ChatGPT 有什么不一样？",
         "判定依据不同：通用模型根据你的文字判断，我们根据真实执行留下的退出码、输出和产物断言判断。"),
        ("AI 到底用在哪？是不是套壳？",
         "AI 用在三处：解析指导书生成验收标准、诊断错误原因、生成分级提示。判定由断言完成，模型不能推翻。"),
        ("没联网/断网还能用吗？",
         "能。模型按「云端 → 本地 → 规则兜底」降级，页面照常给结论；验收标准不因降级而改变。"),
        ("学生抄作业怎么办？",
         "提示分级不给答案；证据核验要求代码真的跑通；过程留痕可追溯到每次诊断与提示。"),
        ("诊断准不准？",
         "目前还没有量化评测集，因此不宣称准确率。下一步用 30–50 条真实错误样本做评测——这也是我们主动说明的边界。"),
        ("代码在服务器上跑安全吗？",
         "默认进程级隔离：独立临时目录、独立进程、超时强杀、最小环境变量、白名单、输出截断；"
         "生产可切容器级（无网络、限内存/CPU/进程数）。隔离级别写在响应里，可现场核对。"),
        ("能用在别的实验课吗？",
         "能。断言库可扩展，指导书解析与断言生成是通用能力，凡是有可执行产物的课程都适用。"),
        ("现在做到哪一步了？",
         "完整可运行原型，可本机离线整套演示；缺的是登录与多用户、评测集、容器沙箱与可观测性。"),
    ]
    for i, (q, a) in enumerate(qa, 1):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.5
        p.paragraph_format.left_indent = Cm(0.9)
        p.paragraph_format.first_line_indent = Cm(-0.9)
        r = p.add_run(f"Q{i}  ")
        _set_run_font(r, size=10, bold=True, color=BLUE)
        r2 = p.add_run(q)
        _set_run_font(r2, size=10, bold=True, color=NAVY)
        p2 = doc.add_paragraph()
        p2.paragraph_format.left_indent = Cm(0.9)
        p2.paragraph_format.space_before = Pt(0)
        p2.paragraph_format.space_after = Pt(8)
        p2.paragraph_format.line_spacing = 1.5
        r3 = p2.add_run("A　")
        _set_run_font(r3, size=10, bold=True, color=TEAL)
        r4 = p2.add_run(a)
        _set_run_font(r4, size=10, color=GRAY)

    h2(doc, "术语小抄（写文案时别写错）")
    table(
        doc,
        ["术语", "一句话解释", "文案里怎么说"],
        [
            ["断言 / assertion", "一条可判真假的检查，如「产物图像必须是 480×320」", "验收标准 / 判定条件"],
            ["证据 / evidence", "一次真实运行留下的退出码、输出、产物与耗时", "运行证据"],
            ["沙箱 / sandbox", "隔离起来跑学生代码的环境", "受控执行环境"],
            ["降级 / fallback", "模型不可用时自动退到本地模型或规则答案", "模型可降级，判定不降级"],
            ["Agent", "在模型调用之外，还带上下文、工具调用与结果校验的程序", "实验过程智能体"],
            ["SSE 轨迹", "把 Agent 每一步实时推给页面，让人看见过程", "过程可见"],
        ],
        widths=[3.4, 8.6, 4.6],
        font=9.0,
        first_col_bold=True,
    )

    h2(doc, "数字口径统一（对外只用这套）")
    table(
        doc,
        ["说法", "统一口径", "不要再写"],
        [
            ["自动化用例", "27 项", "35 项（旧口径，含规划用例）"],
            ["上场自检", "「十余项自检脚本，覆盖依赖/产物/模型/执行器/证据链路」", "「15 项」「7 项」等具体数字"],
            ["时延", "沙箱 200–280 ms；云端诊断 8.0–12.1 s；提示 4.8–11.2 s；图片描述 5.8 s", "单一均值（易被追问）"],
            ["准确率", "暂不宣称", "「准确率 95%」等任何数字"],
            ["试点 / 上线", "尚未开展，属路线图", "「已在 N 名学生中试用」"],
            ["安全级别", "默认进程级隔离，容器级为可选开关", "「完全沙箱隔离」「绝对安全」"],
        ],
        widths=[3.0, 8.4, 5.2],
        font=9.0,
        first_col_bold=True,
    )

    spacer(doc, 12)
    t = doc.add_table(rows=1, cols=1)
    _no_borders(t)
    cell = t.rows[0].cells[0]
    cell.width = CONTENT_W
    _shade(cell, NAVY)
    _cell_margins(cell, top=220, bottom=220, left=260, right=260)
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run("最后一句")
    _set_run_font(r, size=9, bold=True, color=MINT)
    p2 = cell.add_paragraph()
    p2.paragraph_format.space_after = Pt(0)
    p2.paragraph_format.line_spacing = 1.6
    r2 = p2.add_run("我们做的不是会聊天的助教，是可审计的实验过程。")
    _set_run_font(r2, size=14, bold=True, color="FFFFFF")

    para(doc, "文档有疑问、需要补充截图或修改文案，请联系项目团队。内容以仓库内 docs/ 目录为准。",
         size=9.2, color=GRAY)


def main():
    doc = setup()
    cover(doc)
    toc(doc)
    chapter_1(doc)
    chapter_2(doc)
    chapter_3(doc)
    chapter_4(doc)
    chapter_5(doc)
    chapter_6(doc)
    chapter_7(doc)
    chapter_8(doc)
    chapter_9(doc)
    chapter_10(doc)
    chapter_11(doc)
    chapter_12(doc)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT))
    print(f"saved: {OUT}")
    print(f"paragraphs={len(doc.paragraphs)} tables={len(doc.tables)}")


if __name__ == "__main__":
    main()
