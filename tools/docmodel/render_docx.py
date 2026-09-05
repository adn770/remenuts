"""DOCX renderer for the document model (python-docx, no pandoc).

Walks the model and applies the Remenuts theme (see theme.py): A4 page with the
print margins, Crimson Text body, Mystery Quest blue headings, blue PNJ names,
the three callout boxes as shaded left-bar paragraphs with the emoji marker in
the top-right corner (as in print), booktabs-style tables with a blue header,
floor plans as embedded PNG, and character-sheet ASCII in a monospace card.
Aimed at a review document for Google Docs.
"""
import os

from docx import Document as DocxDocument
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt, RGBColor

from .model import (
    Text, Bold, Italic, Styled, LineBreak,
    Heading, Paragraph, ListItem, ListBlock, Table, Callout, Planol, Fitxa,
    CodeBlock, Image, PageBreak, ColumnBreak, ParSkip, ZineMode, ColumnSection,
    Columns,
)
from .naming import fitxa_slug
from .theme import (apply_theme, CALLOUTS, CALLOUT_STYLE, FITXA_STYLE, BLAU,
                    PNJ_BLAU, DISPLAY_FONT)

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PLANOLS_PNG = os.path.join(ROOT, "build", "planols")
FITXES_PNG = os.path.join(ROOT, "build", "fitxes")

CIRCLED = {i: chr(0x2460 + i - 1) for i in range(1, 21)}
HEADING_STYLE = {1: "Title", 2: "Heading 1", 3: "Heading 2", 4: "Heading 3"}
TABLE_RULE = "BACCE7"   # ~30% tint of the title blue, matching the print rules


# --- inline ----------------------------------------------------------------
def _add_runs(paragraph, runs, bold=False, italic=False, char_style=None,
              color=None, font_name=None):
    for r in runs:
        if isinstance(r, Text):
            run = paragraph.add_run(r.text)
            if bold:
                run.bold = True
            if italic:
                run.italic = True
            if char_style:
                run.style = char_style
            if color:
                run.font.color.rgb = RGBColor.from_string(color)
            if font_name:
                run.font.name = font_name
            if _ZINE[0] and run.font.size is None:
                run.font.size = Pt(ZINE_PT)
        elif isinstance(r, Bold):
            _add_runs(paragraph, r.children, True, italic, char_style, color,
                      font_name)
        elif isinstance(r, Italic):
            # zine mode renders \emph blue (see cls/remenuts-zine.sty), unless
            # the run already carries a colour (e.g. a PNJ name inside emphasis)
            ic = BLAU if (_ZINE[0] and not color) else color
            _add_runs(paragraph, r.children, bold, True, char_style, ic,
                      font_name)
        elif isinstance(r, Styled) and r.name == "display":
            # blue Mystery Quest display runs: the zine feristela D-values and
            # equipament group titles (see cls/remenuts-reglament.sty)
            _add_runs(paragraph, r.children, bold, italic, None, BLAU,
                      DISPLAY_FONT)
        elif isinstance(r, Styled):
            # PNJ names: DIRECT bold+blue, not a character style. Google Docs
            # drops custom character styles on import, so direct formatting is
            # what survives the upload.
            _add_runs(paragraph, r.children, True, italic, None, PNJ_BLAU)
        elif isinstance(r, LineBreak):
            paragraph.add_run().add_break(WD_BREAK.LINE)


# --- keep a block on one page without dragging the next block ---------------
def _bind(paras):
    """Keep a block's paragraphs together on a page: glue each to the next
    EXCEPT the last (so the block jumps whole if it does not fit, but does not
    drag the following content), and keep each paragraph's own lines together."""
    for p in paras:
        p.paragraph_format.keep_together = True
    for p in paras[:-1]:
        p.paragraph_format.keep_with_next = True


# --- lists (manual numbering so each list restarts and can sit in a box) ----
def _render_list(doc, node, level=1, paras=None):
    sink = paras if paras is not None else []
    for n, item in enumerate(node.items, 1):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Mm(5 * level)
        p.paragraph_format.first_line_indent = Mm(-4)
        p.paragraph_format.space_after = Mm(0.2 if _ZINE[0] else 0.5)
        p.paragraph_format.keep_together = True   # an item never splits mid-item
        if _ZINE[0]:
            p.paragraph_format.line_spacing = 1.0
        sink.append(p)
        if item.label:                      # trets: bold label then body
            marks = [p.add_run("• "), p.add_run(item.label + " ·"),
                     p.add_run(" ")]
            marks[1].bold = True
        elif node.ordered:
            # enumeration numbers in the "mystic blue" display look, matching the
            # print label (\textcolor{rmntBlau}{\rmntdisplayfont\arabic*.})
            run = p.add_run(f"{n}. ")
            run.font.color.rgb = RGBColor.from_string(BLAU)
            run.font.name = DISPLAY_FONT
            marks = [run]
        else:
            marks = [p.add_run("• ")]
        if _ZINE[0]:                         # match the dense zine body size
            for run in marks:
                run.font.size = Pt(ZINE_PT)
        for b in item.blocks:
            if isinstance(b, Paragraph):
                _add_runs(p, b.runs)
            elif isinstance(b, ListBlock):
                _render_list(doc, b, level + 1, sink)
    # Bind a SHORT standalone list whole (it jumps together with its heading);
    # a long list may break between items (normal, not a bad "cut") to avoid
    # leaving a big gap.
    if paras is None and len(node.items) <= 4:
        _bind(sink)


# --- tables (booktabs: horizontal rules only, blue header) -----------------
def _border(tag, val, color, sz="6"):
    el = OxmlElement("w:" + tag)
    el.set(qn("w:val"), val)
    el.set(qn("w:sz"), sz)
    el.set(qn("w:space"), "0")
    el.set(qn("w:color"), color)
    return el


def _style_table(table):
    # booktabs like the print: a midrule under the header and a bottom rule,
    # but NO top rule and no vertical lines
    borders = OxmlElement("w:tblBorders")
    borders.append(_border("bottom", "single", TABLE_RULE))
    for tag in ("top", "left", "right", "insideV", "insideH"):
        borders.append(_border(tag, "none", "auto"))
    table._tbl.tblPr.append(borders)
    for cell in table.rows[0].cells:          # the midrule under the header
        tcb = OxmlElement("w:tcBorders")
        tcb.append(_border("bottom", "single", TABLE_RULE))
        cell._tc.get_or_add_tcPr().append(tcb)


TEXT_WIDTH_CM = 17.6   # A4 210mm minus the 17mm side margins
# available width (cm) for the current container; a stack so tables inside a
# Columns cell size to the cell, not the whole page
_AVAIL = [TEXT_WIDTH_CM]

BOOK_PARSKIP_MM = 2.4   # cls/remenuts.cls default; the Normal style's space_after
# the current inter-paragraph space (a ParSkip override, or None = style default)
_PARSKIP = [None]

# the dense zine presentation of the reglament (Annex D), mirroring
# cls/remenuts-zine.sty: a smaller body and a tight parskip
ZINE_PT = 10            # zine body size, matching print; single line spacing
#                         (see _render_block) is what keeps it on two pages
ZINE_PARSKIP_MM = 0.9   # a touch under the print 1.1mm to leave Docs headroom
_ZINE = [False]


def _runs_len(runs):
    """Rough character count of a cell's text, recursing into styled runs."""
    n = 0
    for r in runs:
        if isinstance(r, Text):
            n += len(r.text)
        elif isinstance(r, (Bold, Italic, Styled)):
            n += _runs_len(r.children)
    return n


# rough glyph advance (cm) at the body size: the display header font is wider
_CH_BODY = 0.20
_CH_HEAD = 0.32
_CELL_PAD_CM = 0.5    # cell horizontal padding plus a little slack


def _compact_layout(table, ncol, rows):
    """Size each column to its widest cell (the print @{}cccc@{} / @{}lc@{}
    tables have no column fractions), left-aligned and compact, instead of
    stretching to fill the container. Capped at the available width."""
    table.autofit = False
    table.allow_autofit = False
    avail = _AVAIL[-1]
    colcm = []
    for ci in range(ncol):
        best = 0.0
        for ri, row in enumerate(rows):
            if ci < len(row):
                ch = _CH_HEAD if ri == 0 else _CH_BODY
                best = max(best, _runs_len(row[ci]) * ch)
        colcm.append(min(avail, best + _CELL_PAD_CM))
    if sum(colcm) > avail:                 # content overflows: fall back to fill
        s = sum(colcm) or 1.0
        colcm = [avail * c / s for c in colcm]
    grid = table._tbl.tblGrid.findall(qn("w:gridCol"))
    for ci in range(ncol):
        if ci < len(grid):
            grid[ci].set(qn("w:w"), str(int(colcm[ci] * 567)))
        for cell in table.columns[ci].cells:
            cell.width = Cm(colcm[ci])


def _fixed_layout(table, ncol, widths, rows):
    """Fixed column widths matching the LaTeX proportions, so wide columns do
    not collapse (which made cells wrap and the table grow tall). autofit=False
    switches the table to fixed layout, which reads the tblGrid widths."""
    fr = list(widths) if (widths and len(widths) == ncol) else [None] * ncol
    if not any(fr):
        _compact_layout(table, ncol, rows)
        return
    table.autofit = False
    table.allow_autofit = False
    known = sum(w for w in fr if w)
    miss = [i for i, w in enumerate(fr) if not w]
    for i in miss:
        fr[i] = max(0.0, 1.0 - known) / len(miss) if miss else 1.0 / ncol
    s = sum(fr) or 1.0                  # normalise so the table fills the width
    fr = [f / s for f in fr]
    avail = _AVAIL[-1]
    total = int(avail * 567)            # available width in twips (567/cm)
    grid = table._tbl.tblGrid.findall(qn("w:gridCol"))
    for ci in range(ncol):
        w = int(total * fr[ci])
        if ci < len(grid):
            grid[ci].set(qn("w:w"), str(w))
        for cell in table.columns[ci].cells:
            cell.width = Cm(avail * fr[ci])


def _render_table(doc, node):
    # glue the introducing paragraph (and thus its heading) to the table so a
    # short table is not cut from its heading
    if doc.paragraphs:
        doc.paragraphs[-1].paragraph_format.keep_with_next = True
    ncol = max(len(r) for r in node.rows)
    table = doc.add_table(rows=len(node.rows), cols=ncol)
    _style_table(table)
    _fixed_layout(table, ncol, node.widths, node.rows)
    for row in table.rows:                    # rows do not split mid-row
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    for ri, row in enumerate(node.rows):
        for ci in range(ncol):
            cell = table.cell(ri, ci)
            para = cell.paragraphs[0]
            para.paragraph_format.space_before = Pt(0)
            para.paragraph_format.space_after = Pt(0)
            para.paragraph_format.line_spacing = 1.0   # single: keep rows tight
            if ci < len(row):
                # the header row is the "mystic blue" display look: Mystery
                # Quest in blue, matching the print \rmntth headers
                _add_runs(para, row[ci], bold=(ri == 0),
                          color=BLAU if ri == 0 else None,
                          font_name=DISPLAY_FONT if ri == 0 else None)


# --- callouts (shaded left-bar box, emoji marker top-right) ----------------
def _callout_marker(node):
    if node.kind == "veualta":
        m = "💬" + (CIRCLED[node.number] if node.number else "")
        return m, CALLOUTS["veualta"][1]
    if node.kind == "apuntador":
        return "💡", CALLOUTS["apuntador"][1]
    return None, None


# cell padding (twips) for a normal box and the compact veualtamini reprint
_BOX_MAR = {"top": "80", "left": "140", "bottom": "80", "right": "120"}
_BOX_MAR_COMPACT = {"top": "60", "left": "110", "bottom": "40", "right": "90"}
COMPACT_PT = 9.5   # veualtamini body size (print matches)
MARKER_PT = 14           # the corner emoji marker (💬 / 💡), a touch above body
MARKER_PT_COMPACT = 11   # the same in a compact veualtamini box


def _cell_box(cell, fill, border, compact=False, full_border=False):
    """Turn a table cell into a callout box: a solid fill and either a left accent
    bar or a full thin frame (the zine Exemple box), with a little inner padding.
    A cell fills continuously, unlike per-paragraph shading which Google Docs
    breaks into bands with gaps between paragraphs."""
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)
    borders = OxmlElement("w:tcBorders")
    if full_border:                       # a thin frame all round (print 0.6pt)
        for tag in ("top", "left", "bottom", "right"):
            borders.append(_border(tag, "single", border, sz="6"))
    else:                                 # a single left accent bar
        left = OxmlElement("w:left")
        left.set(qn("w:val"), "single")
        left.set(qn("w:sz"), "16" if compact else "24")
        left.set(qn("w:space"), "0")
        left.set(qn("w:color"), border)
        borders.append(left)
    tcPr.append(borders)
    mar = OxmlElement("w:tcMar")
    for side, w in (_BOX_MAR_COMPACT if compact else _BOX_MAR).items():
        el = OxmlElement("w:" + side)
        el.set(qn("w:w"), w)
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tcPr.append(mar)


# A word-processor draws a table's left border to the LEFT of its content by the
# cell's left margin, and Google Docs adds an implicit negative w:tblInd on top,
# so a callout box (a one-cell table) hangs into the page margin, left of the
# body text. This indent pushes the box right so its accent bar/fill left edge
# lands on the body-text left margin, like the print PDF. Measured against
# LibreOffice (the local proxy); confirm on the next Drive export.
CALLOUT_TBL_IND = 170   # twips (~0.30 cm)


def _set_tbl_ind(table, twips):
    """Pin the table's left edge to a known indent (see CALLOUT_TBL_IND)."""
    tblPr = table._tbl.tblPr
    ind = OxmlElement("w:tblInd")
    ind.set(qn("w:w"), str(twips))
    ind.set(qn("w:type"), "dxa")
    tblPr.append(ind)


def _render_callout(doc, node):
    """A callout is a one-cell borderless table so the fill is one continuous
    box (marker top-right, then the body)."""
    fill, border = CALLOUTS[node.kind]
    table = doc.add_table(rows=1, cols=1)
    table.autofit = False
    _set_tbl_ind(table, CALLOUT_TBL_IND)
    tbl_borders = OxmlElement("w:tblBorders")
    for tag in ("top", "bottom", "left", "right", "insideV", "insideH"):
        tbl_borders.append(_border(tag, "none", "auto"))
    table._tbl.tblPr.append(tbl_borders)
    # keep the box whole: a one-row table splits across a page otherwise (the
    # cita at "La porta d'en Cinto" was cut in two)
    table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    for gc in table._tbl.tblGrid.findall(qn("w:gridCol")):
        gc.set(qn("w:w"), str(int(_AVAIL[-1] * 567)))
    cell = table.cell(0, 0)
    cell.width = Cm(_AVAIL[-1])
    # the zine Exemple box is tight like print (rmntexemplebox), not a roomy
    # body, and framed all round rather than a left accent bar
    exemple_zine = node.kind == "exemple" and _ZINE[0]
    tight = node.compact or exemple_zine
    _cell_box(cell, fill, border, compact=tight, full_border=exemple_zine)
    marker, color = _callout_marker(node)
    if marker:
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        run = p.add_run(marker)
        run.font.color.rgb = RGBColor.from_string(color)
        run.font.size = Pt(MARKER_PT_COMPACT if node.compact else MARKER_PT)
    _render_blocks(cell, node.blocks)
    if not marker:                        # drop the empty leading paragraph
        first = cell.paragraphs[0]
        if not first.text and len(cell.paragraphs) > 1:
            first._p.getparent().remove(first._p)
    if node.kind == "exemple" and cell.paragraphs:
        # the "Exemple" title: centred blue Mystery Quest, as in print
        title = cell.paragraphs[0]
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        title.paragraph_format.space_after = Pt(1)
        for r in title.runs:
            r.bold = False
            r.font.name = DISPLAY_FONT
            r.font.color.rgb = RGBColor.from_string(BLAU)
            r.font.size = Pt(12)
    if node.compact:
        _densify_box(cell)


def _add_box_separator(doc, compact):
    """A thin paragraph between two adjacent callout boxes: two adjacent w:tbl
    MERGE into one on import (Google Docs), which glued the stacked veualtamini
    reprints and a cita+apuntador pair into a single continuous block. The gap
    is the empty line's height, so size BOTH the run and the paragraph mark
    (else the mark keeps the 10.5pt Normal size and the gap stays big)."""
    pt = 4 if compact else 6
    spacer = doc.add_paragraph()
    sf = spacer.paragraph_format
    sf.space_before = Pt(0)
    sf.space_after = Pt(0)
    sf.line_spacing = 1.0
    spacer.add_run().font.size = Pt(pt)
    ppr = spacer._p.get_or_add_pPr()                    # the paragraph-mark size
    rpr = ppr.find(qn("w:rPr"))
    if rpr is None:
        rpr = OxmlElement("w:rPr")
        ppr.append(rpr)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), str(pt * 2))                    # half-points
    rpr.append(sz)


def _densify_box(cell):
    """Shrink a compact (veualtamini) box: smaller body font and tight spacing,
    so the nine Annex C read-aloud reprints fit two-up on the page as in print."""
    for p in cell.paragraphs:
        pf = p.paragraph_format
        pf.space_before = Pt(0)
        pf.space_after = Pt(1)
        pf.line_spacing = 1.0
        for run in p.runs:
            if run.font.size is None:
                run.font.size = Pt(COMPACT_PT)


# --- misc blocks -----------------------------------------------------------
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


def _render_fitxa(doc, node):
    """Embed the LaTeX-rendered card if built; otherwise fall back to text."""
    png = os.path.join(FITXES_PNG, fitxa_slug(node.name) + ".png")
    if os.path.exists(png):
        doc.add_picture(png, width=Cm(13))
    else:
        for b in node.blocks:
            _render_block(doc, b)


def _set_cols(section, num):
    sectPr = section._sectPr
    cols = sectPr.find(qn("w:cols"))
    if cols is None:
        cols = OxmlElement("w:cols")
        sectPr.append(cols)
    cols.set(qn("w:num"), str(num))
    cols.set(qn("w:space"), "360")


_COL_GUTTER_CM = 360 / 567    # the w:cols space (360 twips), matching _set_cols


def _grid_cells(blocks):
    """Flatten a ruled grid's blocks into one cell per entry: each item of a
    ListBlock (the Trets traits) or each standalone block (the Feristeles
    creatures) becomes its own cell."""
    cells = []
    for b in blocks:
        if isinstance(b, ListBlock):
            for it in b.items:
                cells.append([ListBlock(b.ordered, [it])])
        else:
            cells.append([b])
    return cells


def _render_column_section(doc, node):
    # the graella grids (Trets, Feristeles) render as a real table so their
    # column rules can be blue (a Word column-separator rule is always black);
    # cells fill column-major to keep the print reading order
    if node.ruled:
        _render_columns(doc, Columns(node.ncols, _grid_cells(node.blocks),
                                     column_major=True))
        return
    doc.add_section(WD_SECTION.CONTINUOUS)
    _set_cols(doc.sections[-1], node.ncols)
    # size boxes/tables inside to ONE column, not the full page width: a
    # full-width callout table in a multi-column section overran the gutter and
    # overlapped the other column (the Annex C read-aloud reprints)
    col_w = (_AVAIL[-1] - _COL_GUTTER_CM * (node.ncols - 1)) / node.ncols
    _AVAIL.append(col_w)
    _render_blocks(doc, node.blocks)
    _AVAIL.pop()
    doc.add_section(WD_SECTION.CONTINUOUS)
    _set_cols(doc.sections[-1], 1)


def _render_cell(cell, blocks):
    """Render blocks into a table cell, then tidy the empty paragraphs
    python-docx inserts: the leading one in a fresh cell, and the one it appends
    after a nested table (a cell must not end with a table) when more content
    follows it, which otherwise left a blank line between the difficulty table
    and its modificadors paragraph."""
    _render_blocks(cell, blocks)
    first = cell.paragraphs[0]
    if not first.text and len(cell.paragraphs) > 1:
        first._p.getparent().remove(first._p)
    children = list(cell._tc.iterchildren())
    for idx, ch in enumerate(children[:-1]):     # never the last child
        if (ch.tag == qn("w:p") and not "".join(ch.itertext()).strip()
                and idx > 0 and children[idx - 1].tag == qn("w:tbl")):
            ch.getparent().remove(ch)


def _set_cell_margins(cell, **sides):
    """Set individual cell margins (twips), e.g. left=100, right=100."""
    tcPr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for side, w in sides.items():
        el = OxmlElement("w:" + side)
        el.set(qn("w:w"), str(w))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tcPr.append(mar)


def _render_columns(doc, node):
    """A fixed grid (side-by-side tables, the equipament grid): a borderless
    table filled row-major, with thin blue rules in the zine equipament grid."""
    n = node.ncols
    avail = _AVAIL[-1]
    nrows = (len(node.cells) + n - 1) // n
    table = doc.add_table(rows=nrows, cols=n)
    table.autofit = False
    # in the zine the equipament grid carries thin blue rules between the groups
    # (print: blue column rules + a rule between the two rows); elsewhere (the
    # Annex C side-by-side tables) the grid stays borderless
    ruled = _ZINE[0]
    borders = OxmlElement("w:tblBorders")
    for tag in ("top", "bottom", "left", "right"):
        borders.append(_border(tag, "none", "auto"))
    # vertical rules between columns; a horizontal rule between rows only where
    # the grid groups rows (equipament), not between every Trets/Feristeles item
    borders.append(_border("insideV", "single", TABLE_RULE) if ruled
                   else _border("insideV", "none", "auto"))
    borders.append(_border("insideH", "single", TABLE_RULE)
                   if (ruled and node.row_rule)
                   else _border("insideH", "none", "auto"))
    table._tbl.tblPr.append(borders)
    cell_w = avail / n
    for gc in table._tbl.tblGrid.findall(qn("w:gridCol")):
        gc.set(qn("w:w"), str(int(cell_w * 567)))
    for row in table.rows:                # a grid row stays whole (no mid-split)
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    for idx, cell_blocks in enumerate(node.cells):
        _AVAIL.append(cell_w)           # tables inside size to the cell
        # column-major fills down each column (Trets/Feristeles, matching the
        # print multicols reading order); otherwise row by row
        r, c = (idx % nrows, idx // nrows) if node.column_major \
            else (idx // n, idx % n)
        cell = table.cell(r, c)
        if ruled:                       # breathing room around the rules
            _set_cell_margins(cell, left=100, right=100)
        _render_cell(cell, cell_blocks)
        _AVAIL.pop()


# --- dispatch --------------------------------------------------------------
def _render_blocks(doc, blocks):
    prev = None
    for i, b in enumerate(blocks):
        _render_block(doc, b, after_heading=isinstance(prev, Heading))
        nxt = blocks[i + 1] if i + 1 < len(blocks) else None
        if isinstance(b, Callout) and isinstance(nxt, Callout):
            _add_box_separator(doc, compact=b.compact)
        prev = b


def _render_block(doc, node, after_heading=False):
    if isinstance(node, Heading):
        p = doc.add_paragraph(style=HEADING_STYLE.get(node.level, "Heading 3"))
        if node.page_break_before:
            p.paragraph_format.page_break_before = True
            # a heading at the top of a fresh page needs no space above it;
            # Word/LibreOffice suppress the style's space_before there but Google
            # Docs does not, leaving a big gap above the section title (and
            # wasting page-one room, e.g. Annex D)
            p.paragraph_format.space_before = Pt(0)
        # keep a heading glued to the text that follows so a section is never
        # cut with its heading orphaned at the foot of a page
        p.paragraph_format.keep_with_next = True
        if _ZINE[0] and node.level >= 3:
            # zine reglaseccio headings are centred (see cls/remenuts-zine.sty)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _add_runs(p, node.runs)
    elif isinstance(node, Paragraph):
        p = doc.add_paragraph()
        _add_runs(p, node.runs)
        if node.align == "center":
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if _PARSKIP[0] is not None:
            p.paragraph_format.space_after = _PARSKIP[0]
        if _ZINE[0]:
            p.paragraph_format.line_spacing = 1.0   # single: the dense zine body
        if after_heading:
            # a subsection whose body is a single paragraph (e.g. "La tirada")
            # must not split from its heading: keep the lead paragraph whole
            p.paragraph_format.keep_together = True
    elif isinstance(node, ListBlock):
        # glue the paragraph that introduces the list (and thus its heading) to
        # the list, so heading + intro + list jump together as one section
        if doc.paragraphs:
            doc.paragraphs[-1].paragraph_format.keep_with_next = True
        _render_list(doc, node)
    elif isinstance(node, Table):
        _render_table(doc, node)
    elif isinstance(node, Callout):
        _render_callout(doc, node)
    elif isinstance(node, Planol):
        _render_planol(doc, node.name)
    elif isinstance(node, Fitxa):
        _render_fitxa(doc, node)
    elif isinstance(node, CodeBlock):
        _render_code(doc, node.text)
    elif isinstance(node, Image):
        doc.add_picture(os.path.join(ROOT, node.path), width=Cm(15))
    elif isinstance(node, PageBreak):
        doc.add_page_break()
    elif isinstance(node, ColumnBreak):
        # print-only column-balancing hint (\reglacolbreak); render_md drops it
        # too. Honouring it forced a heading to a new column with a big gap below
        # in Google Docs, so let the two-column section flow naturally instead.
        pass
    elif isinstance(node, ParSkip):
        # tighten (or restore) the space below following paragraphs, mirroring
        # the LaTeX \parskip; the book default maps back to the style's spacing
        _PARSKIP[0] = (None if abs(node.mm - BOOK_PARSKIP_MM) < 0.05
                       else Pt(node.mm * 72 / 25.4))
    elif isinstance(node, ZineMode):
        # dense reglament presentation (Annex D): smaller body via _add_runs and
        # a tight parskip, mirroring \rmntzinemode in print
        _ZINE[0] = node.on
        _PARSKIP[0] = Pt(ZINE_PARSKIP_MM * 72 / 25.4) if node.on else None
    elif isinstance(node, ColumnSection):
        _render_column_section(doc, node)
    elif isinstance(node, Columns):
        _render_columns(doc, node)


def _setup_page(doc):
    """A4 with the print margins (cls/remenuts.cls geometry)."""
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.top_margin, sec.bottom_margin = Mm(18), Mm(16)
    sec.left_margin, sec.right_margin = Mm(17), Mm(17)


def _page_field():
    """A PAGE field with a small grey cached value."""
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    for tag, val in (("w:sz", "16"), ("w:color", "999999")):
        el = OxmlElement(tag)
        el.set(qn("w:val"), val)
        rpr.append(el)
    r.append(rpr)
    t = OxmlElement("w:t")
    t.text = "1"
    r.append(t)
    fld.append(r)
    return fld


def _add_footer(doc, text):
    """A running footer on every section: title left, page number right."""
    # the default Footer style has a centre tab that would catch our \t; drop it
    if "Footer" in doc.styles:
        fpPr = doc.styles["Footer"]._element.find(qn("w:pPr"))
        ftabs = fpPr.find(qn("w:tabs")) if fpPr is not None else None
        if ftabs is not None:
            fpPr.remove(ftabs)
    for section in doc.sections:
        section.footer.is_linked_to_previous = False
        p = section.footer.paragraphs[0]
        p.text = ""
        p.paragraph_format.tab_stops.add_tab_stop(Cm(TEXT_WIDTH_CM),
                                                  WD_TAB_ALIGNMENT.RIGHT)
        run = p.add_run(text + "\t")
        run.font.size = Pt(8)
        run.font.color.rgb = RGBColor.from_string("999999")
        p._p.append(_page_field())


def render_docx(document, out_path):
    doc = DocxDocument()
    apply_theme(doc)
    _setup_page(doc)
    _PARSKIP[0] = None                       # reset the inter-paragraph override
    _ZINE[0] = False
    _render_blocks(doc, document.blocks)
    if document.footer:
        _add_footer(doc, document.footer)
    doc.save(out_path)
