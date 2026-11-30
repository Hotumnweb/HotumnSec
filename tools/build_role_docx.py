# -*- coding: utf-8 -*-
"""把四份逐字稿 Markdown 转成便于打印的 DOCX。"""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

DOCS_DIR = Path(__file__).resolve().parent.parent / "docs"

ROLES = [
    ("逐字稿_A_主讲.md", "逐字稿_A_主讲.docx", "A 主讲", "赛场演示 · 主讲人"),
    ("逐字稿_B_算力.md", "逐字稿_B_算力.docx", "B 算力中心", "Node2 算力平台"),
    ("逐字稿_C_总控.md", "逐字稿_C_总控.docx", "C 总控平台", "Node1 总控平台"),
    ("逐字稿_D_图数据.md", "逐字稿_D_图数据.docx", "D 图数据", "Node3 图分析平台"),
]

FONT = "Microsoft YaHei"
NAVY = RGBColor(0x0B, 0x24, 0x44)
BLUE = RGBColor(0x0E, 0x74, 0xB5)
GRAY = RGBColor(0x5B, 0x67, 0x78)
LIGHT = RGBColor(0xE8, 0xF2, 0xFA)


def set_east_asia(run_or_style, font_name: str = FONT) -> None:
    if hasattr(run_or_style, "font"):
        run_or_style.font.name = font_name
    rpr = run_or_style._element.get_or_add_rPr() if hasattr(run_or_style, "_element") else None
    if rpr is None:
        return
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), font_name)
    rfonts.set(qn("w:hAnsi"), font_name)
    rfonts.set(qn("w:eastAsia"), font_name)


def set_run_font(run, size=None, bold=None, color=None, italic=None) -> None:
    run.font.name = FONT
    r = run._element
    rpr = r.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), FONT)
    rfonts.set(qn("w:hAnsi"), FONT)
    rfonts.set(qn("w:eastAsia"), FONT)
    if size:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    if color:
        run.font.color.rgb = color


def add_page_number(paragraph) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("第 ")
    set_run_font(run, 8.5, color=GRAY)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    r = paragraph.add_run()
    r._r.append(fld_begin)
    r._r.append(instr)
    r._r.append(fld_end)
    run2 = paragraph.add_run(" 页")
    set_run_font(run2, 8.5, color=GRAY)


def add_inline(paragraph, text: str, base_size=11, color=None) -> None:
    """处理 **加粗** 与 `代码`，尽量保留可读性。"""
    text = text.replace("`", "")
    parts = re.split(r"(\*\*.+?\*\*)", text)
    for part in parts:
        if not part:
            continue
        bold = part.startswith("**") and part.endswith("**") and len(part) > 4
        value = part[2:-2] if bold else part
        run = paragraph.add_run(value)
        set_run_font(run, base_size, bold=bold, color=color)


def add_cover(doc: Document, title: str, role: str, subtitle: str, index: int) -> None:
    section = doc.sections[0]
    section.top_margin = Cm(2.2)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.4)
    section.right_margin = Cm(2.4)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    r = p.add_run("警链智析 · 三平台协同")
    set_run_font(r, 11, bold=True, color=BLUE)

    p = doc.add_paragraph()
    p.space_before = Pt(70)
    r = p.add_run(title)
    set_run_font(r, 30, bold=True, color=NAVY)

    p = doc.add_paragraph()
    r = p.add_run(role)
    set_run_font(r, 20, bold=True, color=BLUE)

    p = doc.add_paragraph()
    r = p.add_run(subtitle)
    set_run_font(r, 12, color=GRAY)

    p = doc.add_paragraph()
    p.space_before = Pt(45)
    r = p.add_run("35–40 分钟赛场演示  |  Node1 8501 · Node2 8502 · Node3 8503")
    set_run_font(r, 10.5, color=GRAY)

    p = doc.add_paragraph()
    r = p.add_run("数据口径：42,175 条 / 3,492 账户 / 93 可疑账户")
    set_run_font(r, 10.5, color=GRAY)

    p = doc.add_paragraph()
    r = p.add_run("版本：2026-11-30 初稿")
    set_run_font(r, 10, color=GRAY)
    doc.add_page_break()


def build_docx(md_path: Path, docx_path: Path, role: str, subtitle: str, index: int) -> None:
    lines = md_path.read_text(encoding="utf-8").splitlines()
    doc = Document()

    # 默认字体与正文格式
    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(11)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    normal.paragraph_format.line_spacing = 1.25
    normal.paragraph_format.space_after = Pt(4)

    for style_name, size, color in [
        ("Heading 1", 16, BLUE),
        ("Heading 2", 13, NAVY),
        ("Heading 3", 11.5, BLUE),
    ]:
        style = doc.styles[style_name]
        style.font.name = FONT
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = color
        style._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        style.paragraph_format.space_before = Pt(12)
        style.paragraph_format.space_after = Pt(4)

    # 页眉页脚
    section = doc.sections[0]
    header = section.header.paragraphs[0]
    header.text = ""
    r = header.add_run(f"警链智析 · {role}逐字稿")
    set_run_font(r, 8.5, color=GRAY)
    footer = section.footer.paragraphs[0]
    add_page_number(footer)

    title = role + " 逐字稿"
    add_cover(doc, "三平台协同研判演示", role, subtitle, index)

    in_quote = False
    paragraph_buffer: list[str] = []

    def flush_paragraphs() -> None:
        nonlocal paragraph_buffer
        if not paragraph_buffer:
            return
        text = " ".join(s.strip() for s in paragraph_buffer)
        p = doc.add_paragraph()
        add_inline(p, text, 11)
        paragraph_buffer = []

    for raw in lines:
        line = raw.rstrip()
        if not line.strip() or line.strip() == "---":
            flush_paragraphs()
            in_quote = False
            continue

        if line.startswith("# "):
            flush_paragraphs()
            # 文档 H1 已由封面承担，正文不重复
            continue

        m = re.match(r"^(##|###)\s+(.*)$", line)
        if m:
            flush_paragraphs()
            level = 1 if m.group(1) == "##" else 2
            p = doc.add_heading(level=level)
            add_inline(p, m.group(2), 16 if level == 1 else 13)
            for run in p.runs:
                set_run_font(run, 16 if level == 1 else 13, bold=True, color=BLUE if level == 1 else NAVY)
            continue

        if line.startswith(">"):
            flush_paragraphs()
            text = line.lstrip(">").strip()
            if not text:
                continue
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.5)
            p.paragraph_format.right_indent = Cm(0.2)
            p.paragraph_format.space_after = Pt(3)
            add_inline(p, text, 10.5, GRAY)
            continue

        if line.startswith("- "):
            flush_paragraphs()
            p = doc.add_paragraph(style="List Bullet")
            add_inline(p, line[2:].strip(), 10.5)
            continue

        m = re.match(r"^(\d+)\.\s+(.*)$", line)
        if m:
            flush_paragraphs()
            p = doc.add_paragraph()
            r = p.add_run(f"{m.group(1)}. ")
            set_run_font(r, 10.5, bold=True, color=BLUE)
            add_inline(p, m.group(2), 10.5)
            continue

        paragraph_buffer.append(line)

    flush_paragraphs()
    doc.save(docx_path)


def main() -> None:
    for idx, (src, dst, role, subtitle) in enumerate(ROLES, start=1):
        md_path = DOCS_DIR / src
        docx_path = DOCS_DIR / dst
        if not md_path.exists():
            raise FileNotFoundError(md_path)
        build_docx(md_path, docx_path, role, subtitle, idx)
        print(docx_path)


if __name__ == "__main__":
    main()
