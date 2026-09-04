"""Tests for the DOCX renderer (python-docx output, the Google-Docs review doc).

These pin the OOXML quirks that Google Docs forced on us, so a refactor cannot
silently reintroduce a known-bad layout.
"""
import os
import tempfile

from docx import Document as DocxDocument
from docx.oxml.ns import qn

from docx.shared import Pt

from tools.docmodel import (
    Callout, Paragraph, Text, Bold, Italic, Styled, Heading, ColumnBreak,
    ColumnSection, Columns, Document, Table, ListBlock, ListItem, ParSkip,
    ZineMode,
)
from tools.docmodel.render_docx import (
    render_docx, CALLOUT_TBL_IND, COMPACT_PT, TEXT_WIDTH_CM, ZINE_PT,
)
from tools.docmodel.theme import BLAU, DISPLAY_FONT


def _render(document):
    fd, path = tempfile.mkstemp(suffix=".docx")
    os.close(fd)
    render_docx(document, path)
    try:
        return DocxDocument(path)
    finally:
        os.unlink(path)


def test_callout_table_is_pinned_to_the_left_margin():
    """Google Docs applies an implicit negative w:tblInd, so a callout table's
    left border hangs into the page margin. The renderer must pin it to 0 so the
    box aligns with the body text."""
    doc = _render(Document([Callout("apuntador", [Paragraph([Text("Res.")])])]))
    assert len(doc.tables) == 1
    ind = doc.tables[0]._tbl.tblPr.find(qn("w:tblInd"))
    assert ind is not None, "callout table must set an explicit w:tblInd"
    assert ind.get(qn("w:w")) == str(CALLOUT_TBL_IND)
    assert ind.get(qn("w:type")) == "dxa"


def test_column_break_is_dropped():
    """`\\reglacolbreak` is a print-only column-balancing hint (render_md drops
    it too). Honouring it in the DOCX forced a heading to a new column with a big
    gap below in Google Docs, so render_docx must not emit a hard column break."""
    doc = _render(Document([ColumnSection(
        ncols=2,
        blocks=[Paragraph([Text("a")]), ColumnBreak(), Paragraph([Text("b")])],
    )]))
    breaks = doc.element.body.findall(".//" + qn("w:br"))
    assert not any(b.get(qn("w:type")) == "column" for b in breaks), \
        "a print-only column break must not survive into the DOCX"


def test_table_header_is_mystic_blue_display():
    """The header row is the print \\rmntth look: Mystery Quest, blue."""
    doc = _render(Document([Table(
        rows=[[[Text("Cap")]], [[Text("dada")]]], widths=[None])]))
    run = doc.tables[0].rows[0].cells[0].paragraphs[0].runs[0]
    assert run.font.name == DISPLAY_FONT
    assert str(run.font.color.rgb) == BLAU
    body = doc.tables[0].rows[1].cells[0].paragraphs[0].runs[0]
    assert body.font.name != DISPLAY_FONT     # body rows keep the body font


def test_enumeration_number_is_mystic_blue_display():
    """Ordered-list numbers match the print label: blue Mystery Quest."""
    doc = _render(Document([ListBlock(
        ordered=True, items=[ListItem([Paragraph([Text("un")])])])]))
    num = doc.paragraphs[0].runs[0]
    assert num.text == "1. "
    assert num.font.name == DISPLAY_FONT
    assert str(num.font.color.rgb) == BLAU


def test_parskip_tightens_following_paragraphs_then_restores():
    """A ParSkip mirrors \\setlength{\\parskip}: it sets the space below the
    following paragraphs; the book default (2.4mm) maps back to the style."""
    doc = _render(Document([
        ParSkip(1.6), Paragraph([Text("tight")]),
        ParSkip(2.4), Paragraph([Text("normal")]),
    ]))
    tight, normal = doc.paragraphs[0], doc.paragraphs[1]
    # Word stores spacing in twentieths of a point, so compare with tolerance
    assert abs(tight.paragraph_format.space_after.pt - 1.6 * 72 / 25.4) < 0.05
    assert tight.paragraph_format.space_after < Pt(6)    # tighter than default
    assert normal.paragraph_format.space_after is None   # style default


def test_table_without_widths_is_content_sized():
    """A print @{}cccc@{} / @{}lc@{} table (no column fractions) stays compact,
    not stretched to fill the width."""
    doc = _render(Document([Table(
        rows=[[[Text("F")], [Text("N")]], [[Text("6")], [Text("8")]]],
        widths=[None, None])]))
    grid = doc.tables[0]._tbl.tblGrid.findall(qn("w:gridCol"))
    total_cm = sum(int(g.get(qn("w:w"))) for g in grid) / 567
    assert total_cm < 5      # a couple of one-char columns, nowhere near 17.6 cm


def test_compact_callout_shrinks_the_body():
    """A compact (veualtamini) box uses the smaller display size on its body."""
    doc = _render(Document([Callout(
        "veualta", [Paragraph([Text("Tira.")])], number=1, compact=True)]))
    cell = doc.tables[0].cell(0, 0)
    body = [r for p in cell.paragraphs for r in p.runs if r.text.strip()
            and "💬" not in r.text]
    assert body and all(r.font.size == Pt(COMPACT_PT) for r in body)


def test_adjacent_compact_boxes_are_separated():
    """Two stacked compact boxes must have a paragraph between them: adjacent
    w:tbl merge into one on import (Google Docs), which glued the veualtamini
    reprints into a single block."""
    doc = _render(Document([ColumnSection(ncols=2, blocks=[
        Callout("veualta", [Paragraph([Text("un")])], number=1, compact=True),
        Callout("veualta", [Paragraph([Text("dos")])], number=2, compact=True),
    ])]))
    body = doc.element.body
    kids = [c.tag for c in body.iterchildren()]
    tbl, p = qn("w:tbl"), qn("w:p")
    for i, tag in enumerate(kids[:-1]):
        if tag == tbl and kids[i + 1] == tbl:
            raise AssertionError("compact boxes must not be adjacent tables")
    assert kids.count(tbl) == 2      # both boxes still rendered


def test_column_section_sizes_boxes_to_one_column():
    """A callout inside a two-column section is sized to a single column, not the
    full page width, so it does not overrun the gutter into the other column."""
    doc = _render(Document([ColumnSection(
        ncols=2,
        blocks=[Callout("veualta", [Paragraph([Text("x")])], compact=True)])]))
    grid = doc.tables[0]._tbl.tblGrid.findall(qn("w:gridCol"))
    width_cm = sum(int(g.get(qn("w:w"))) for g in grid) / 567
    assert width_cm < TEXT_WIDTH_CM / 2 + 1      # about one column wide


def test_no_blank_paragraph_between_a_cell_table_and_its_text():
    """python-docx appends an empty paragraph after a nested table; when more
    content follows (the difficulty table's modificadors line) it must be
    dropped so no blank line opens up."""
    doc = _render(Document([Columns(ncols=2, cells=[
        [Table(rows=[[[Text("F")]], [[Text("6")]]], widths=[None])],
        [Table(rows=[[[Text("D")]], [[Text("1")]]], widths=[None]),
         Paragraph([Text("modificadors")])],
    ])]))
    outer = doc.tables[0]
    cell = outer.rows[0].cells[1]._tc
    kids = list(cell.iterchildren())
    for idx, ch in enumerate(kids[:-1]):
        if ch.tag == qn("w:tbl"):
            nxt = kids[idx + 1]
            assert not (nxt.tag == qn("w:p")
                        and not "".join(nxt.itertext()).strip()), \
                "a blank paragraph must not sit between the table and its text"


def test_zine_mode_shrinks_body_and_centres_headings():
    """Zine mode (Annex D) renders a smaller body and centres the reglaseccio
    headings, mirroring \\rmntzinemode in print."""
    doc = _render(Document([
        ZineMode(True),
        Heading(3, [Text("Trets")]),
        Paragraph([Text("Modifica la llista.")]),
        ZineMode(False),
        Paragraph([Text("fora del zine")]),
    ]))
    zine_p = doc.paragraphs[1]
    assert zine_p.runs[0].font.size == Pt(ZINE_PT)
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    assert doc.paragraphs[0].alignment == WD_ALIGN_PARAGRAPH.CENTER
    # the paragraph after ZineMode(False) is back to the default body size
    assert doc.paragraphs[2].runs[0].font.size is None


def test_display_run_is_blue_mystery_quest():
    """A "display" styled run (feristela D-value, equipament group title) is
    rendered in blue Mystery Quest."""
    doc = _render(Document([Paragraph(
        [Text("Aranya "), Styled("display", [Text("D6")])])]))
    run = doc.paragraphs[0].runs[-1]
    assert run.text == "D6"
    assert run.font.name == DISPLAY_FONT
    assert str(run.font.color.rgb) == BLAU


def test_zine_emphasis_is_blue():
    """In zine mode \\emph is blue italic (the colophon, inline emphasis)."""
    doc = _render(Document([
        ZineMode(True), Paragraph([Italic([Text("Escrit per")])]),
    ]))
    run = doc.paragraphs[0].runs[0]
    assert run.italic and str(run.font.color.rgb) == BLAU


def test_new_page_heading_has_no_space_above():
    """A \\secciogran heading starts a fresh page; Google Docs does not suppress
    the style's space_before there, so the renderer zeroes it to avoid a big gap
    above the section title (and wasted page room)."""
    doc = _render(Document([Heading(2, [Text("Annex D")], page_break_before=True)]))
    assert doc.paragraphs[0].paragraph_format.space_before == Pt(0)


def test_exemple_box_title_is_centred_blue_display():
    """In zine mode the Exemple box title is centred blue Mystery Quest, as the
    print rmntexemplebox, not a left-aligned bold body line."""
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    doc = _render(Document([
        ZineMode(True),
        Callout("exemple", [Paragraph([Bold([Text("Exemple")])]),
                            Paragraph([Text("La Bruna...")])]),
    ]))
    title = doc.tables[0].cell(0, 0).paragraphs[0]
    assert title.alignment == WD_ALIGN_PARAGRAPH.CENTER
    run = title.runs[0]
    assert run.font.name == DISPLAY_FONT
    assert str(run.font.color.rgb) == BLAU
    assert not run.bold


def test_exemple_box_has_a_full_frame_in_zine():
    """The zine Exemple box is framed all round (print rmntexemplebox), not a
    single left accent bar."""
    doc = _render(Document([
        ZineMode(True),
        Callout("exemple", [Paragraph([Bold([Text("Exemple")])]),
                            Paragraph([Text("cos")])]),
    ]))
    tcBorders = doc.tables[0].cell(0, 0)._tc.get_or_add_tcPr().find(qn("w:tcBorders"))
    sides = {b.tag.split("}")[1] for b in tcBorders
             if b.get(qn("w:val")) == "single"}
    assert {"top", "left", "bottom", "right"} <= sides


def test_ruled_graella_renders_as_a_blue_ruled_table():
    """A ruled ColumnSection (Trets/Feristeles) renders as a real table so its
    column rules can be blue; the flowing prose reglament stays a column
    section with no table."""
    ruled = _render(Document([ZineMode(True), ColumnSection(
        ncols=2, blocks=[Paragraph([Text("a")]), Paragraph([Text("b")])],
        ruled=True)]))
    assert len(ruled.tables) == 1
    iv = ruled.tables[0]._tbl.tblPr.find(qn("w:tblBorders")).find(qn("w:insideV"))
    assert iv.get(qn("w:val")) == "single"
    prose = _render(Document([ZineMode(True), ColumnSection(
        ncols=2, blocks=[Paragraph([Text("a")])], ruled=False)]))
    assert not prose.tables


def test_zine_equipament_grid_has_blue_inside_rules():
    """The equipament grid (a Columns table) carries thin rules between the
    groups in zine mode; the same node outside zine stays borderless."""
    node = Columns(ncols=2, cells=[[Paragraph([Text("x")])],
                                   [Paragraph([Text("y")])]])
    zined = _render(Document([ZineMode(True), node]))
    plain = _render(Document([node]))

    def inside_v(doc):
        b = doc.tables[0]._tbl.tblPr.find(qn("w:tblBorders")).find(qn("w:insideV"))
        return b.get(qn("w:val"))
    assert inside_v(zined) == "single"
    assert inside_v(plain) == "none"


def test_adjacent_normal_callouts_are_separated():
    """A cita directly followed by an apuntador (as at "Que decideixi ella anar
    a buscar el vell") must not become one merged block in Google Docs."""
    doc = _render(Document([
        Callout("cita", [Paragraph([Text("Jo hi pujaria.")])]),
        Callout("apuntador", [Paragraph([Text("Els fets...")])]),
    ]))
    kids = [c.tag for c in doc.element.body.iterchildren()]
    tbl = qn("w:tbl")
    for i, tag in enumerate(kids[:-1]):
        assert not (tag == tbl and kids[i + 1] == tbl), \
            "adjacent callouts must have a paragraph between them"
