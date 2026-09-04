"""DOCX renderer for the document model (python-docx, no pandoc).

Walks the model and applies the Remenuts theme (see theme.py): Crimson Text
body, Mystery Quest blue headings, blue PNJ character names, the three callout
boxes as shaded paragraphs with a left accent bar, floor plans as embedded PNG,
and character-sheet ASCII in a monospace card. Aimed at a review document for
Google Docs.
"""
import os

from docx import Document as DocxDocument
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm

from .model import (
    Text, Bold, Italic, Styled, LineBreak,
    Heading, Paragraph, ListItem, ListBlock, Table, Callout, Planol,
    CodeBlock, Image, PageBreak, ColumnBreak, ColumnSection,
)
from .theme import apply_theme, CALLOUT_STYLE, FITXA_STYLE

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PLANOLS_PNG = os.path.join(ROOT, "build", "planols")

CIRCLED = {i: chr(0x2460 + i - 1) for i in range(1, 21)}

HEADING_STYLE = {1: "Title", 2: "Heading 1", 3: "Heading 2", 4: "Heading 3"}


# --- inline ----------------------------------------------------------------
def _add_runs(paragraph, runs, bold=False, italic=False, char_style=None):
    for r in runs:
        if isinstance(r, Text):
            run = paragraph.add_run(r.text)
            if bold:
                run.bold = True
            if italic:
                run.italic = True
            if char_style:
                run.style = char_style
        elif isinstance(r, Bold):
            _add_runs(paragraph, r.children, True, italic, char_style)
        elif isinstance(r, Italic):
            _add_runs(paragraph, r.children, bold, True, char_style)
        elif isinstance(r, Styled):
            _add_runs(paragraph, r.children, bold, italic, "PNJ")
        elif isinstance(r, LineBreak):
            paragraph.add_run().add_break(WD_BREAK.LINE)


def _callout_label(node):
    if node.kind == "veualta":
        tag = "💬 En veu alta"
        if node.number:
            tag += " " + CIRCLED[node.number]
        return tag
    if node.kind == "apuntador":
        return "L'apuntador"
    return None


# --- blocks ----------------------------------------------------------------
def _render_list(doc, node, level=1):
    base = "List Number" if node.ordered else "List Bullet"
    style = base if level == 1 else f"{base} {level}"
    if style not in doc.styles:
        style = base
    for item in node.items:
        p = doc.add_paragraph(style=style)
        if item.label:
            r = p.add_run(item.label + " ·")
            r.bold = True
            p.add_run(" ")
        for b in item.blocks:
            if isinstance(b, Paragraph):
                _add_runs(p, b.runs)
            elif isinstance(b, ListBlock):
                _render_list(doc, b, level + 1)


def _render_table(doc, node):
    ncol = max(len(r) for r in node.rows)
    table = doc.add_table(rows=len(node.rows), cols=ncol)
    if "Table Grid" in doc.styles:
        table.style = "Table Grid"
    for ri, row in enumerate(node.rows):
        for ci in range(ncol):
            cell = table.cell(ri, ci)
            para = cell.paragraphs[0]
            if ci < len(row):
                _add_runs(para, row[ci], bold=(ri == 0))


def _render_callout(doc, node):
    style = CALLOUT_STYLE[node.kind]
    label = _callout_label(node)
    if label:
        p = doc.add_paragraph(style=style)
        p.add_run(label).bold = True
    for b in node.blocks:
        if isinstance(b, Paragraph):
            p = doc.add_paragraph(style=style)
            _add_runs(p, b.runs)
        else:
            _render_block(doc, b)


def _render_code(doc, text):
    style = FITXA_STYLE if FITXA_STYLE in doc.styles else "Normal"
    p = doc.add_paragraph(style=style)
    for i, ln in enumerate(text.split("\n")):
        if i:
            p.add_run().add_break(WD_BREAK.LINE)
        p.add_run(ln)


def _render_planol(doc, name):
    png = os.path.join(PLANOLS_PNG, name + ".png")
    if os.path.exists(png):
        doc.add_picture(png, width=Cm(15))
    else:
        doc.add_paragraph("[plànol: %s]" % name)


def _render_block(doc, node):
    if isinstance(node, Heading):
        p = doc.add_paragraph(style=HEADING_STYLE.get(node.level, "Heading 3"))
        if node.page_break_before:
            p.paragraph_format.page_break_before = True
        _add_runs(p, node.runs)
    elif isinstance(node, Paragraph):
        _add_runs(doc.add_paragraph(), node.runs)
    elif isinstance(node, ListBlock):
        _render_list(doc, node)
    elif isinstance(node, Table):
        _render_table(doc, node)
    elif isinstance(node, Callout):
        _render_callout(doc, node)
    elif isinstance(node, Planol):
        _render_planol(doc, node.name)
    elif isinstance(node, CodeBlock):
        _render_code(doc, node.text)
    elif isinstance(node, Image):
        doc.add_picture(os.path.join(ROOT, node.path), width=Cm(15))
    elif isinstance(node, PageBreak):
        doc.add_page_break()
    elif isinstance(node, ColumnBreak):
        doc.add_paragraph().add_run().add_break(WD_BREAK.COLUMN)
    elif isinstance(node, ColumnSection):
        _render_column_section(doc, node)


def _set_cols(section, num):
    sectPr = section._sectPr
    cols = sectPr.find(qn("w:cols"))
    if cols is None:
        cols = OxmlElement("w:cols")
        sectPr.append(cols)
    cols.set(qn("w:num"), str(num))
    cols.set(qn("w:space"), "360")   # ~0.25in gutter


def _render_column_section(doc, node):
    """Typeset the inner blocks in N newspaper columns, bracketed by continuous
    section breaks so the surrounding text stays single-column."""
    doc.add_section(WD_SECTION.CONTINUOUS)
    _set_cols(doc.sections[-1], node.ncols)
    for b in node.blocks:
        _render_block(doc, b)
    doc.add_section(WD_SECTION.CONTINUOUS)
    _set_cols(doc.sections[-1], 1)


def render_docx(document, out_path):
    doc = DocxDocument()
    apply_theme(doc)
    for block in document.blocks:
        _render_block(doc, block)
    doc.save(out_path)
