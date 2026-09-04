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
    Callout, Paragraph, Text, ColumnBreak, ColumnSection, Document,
    Table, ListBlock, ListItem, ParSkip,
)
from tools.docmodel.render_docx import render_docx, CALLOUT_TBL_IND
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
