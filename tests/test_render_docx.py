"""Tests for the DOCX renderer (python-docx output, the Google-Docs review doc).

These pin the OOXML quirks that Google Docs forced on us, so a refactor cannot
silently reintroduce a known-bad layout.
"""
import os
import tempfile

from docx import Document as DocxDocument
from docx.oxml.ns import qn

from tools.docmodel import (
    Callout, Paragraph, Text, ColumnBreak, ColumnSection, Document,
)
from tools.docmodel.render_docx import render_docx, CALLOUT_TBL_IND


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
