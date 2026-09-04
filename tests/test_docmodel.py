"""Tests for the format-agnostic document model and its Markdown renderer.

These pin the renderer against the plain-Markdown conventions the pipeline has
always emitted, so the model can replace the old string emission safely.
"""
from tools.docmodel import (
    Text, Bold, Italic, Styled,
    Heading, Paragraph, ListItem, ListBlock, Table, Callout, Planol,
    CodeBlock, Image, PageBreak, ColumnBreak, ParSkip, ZineMode,
    ColumnSection, Document,
)
from tools.docmodel.render_md import (
    render_runs, render_block, render_blocks, render_document,
)


# --- inline ----------------------------------------------------------------
def test_runs_bold_italic():
    runs = [Bold([Text("Far")]), Text(" i "), Italic([Text("cera")])]
    assert render_runs(runs) == "**Far** i *cera*"


def test_runs_pnj_flattens_to_bold():
    runs = [Text("En "), Styled("PNJ", [Text("Sàlvia")]), Text(" ho diu")]
    assert render_runs(runs) == "En **Sàlvia** ho diu"


def test_runs_display_is_transparent_in_markdown():
    # a "display" run is blue Mystery Quest in rich output but carries no
    # Markdown markup of its own: it keeps whatever its children have
    assert render_runs([Styled("display", [Text("D6")])]) == "D6"
    assert render_runs([Styled("display", [Bold([Text("1 · Armes")])])]) \
        == "**1 · Armes**"


def test_zine_mode_and_parskip_drop_from_markdown():
    # ZineMode and ParSkip are rich-layout only; Markdown ignores them
    doc = Document([ZineMode(True), Paragraph([Text("a")]), ParSkip(1.1),
                    ZineMode(False)])
    assert render_document(doc).strip() == "a"


def test_runs_nested():
    runs = [Bold([Text("un "), Italic([Text("tap")]), Text(" d'aigua")])]
    assert render_runs(runs) == "**un *tap* d'aigua**"


# --- blocks ----------------------------------------------------------------
def test_heading_levels():
    assert render_block(Heading(2, [Text("A")])) == "## A"
    assert render_block(Heading(4, [Text("C")])) == "#### C"


def test_paragraph():
    assert render_block(Paragraph([Text("Hola "), Bold([Text("tu")])])) \
        == "Hola **tu**"


def test_bullet_and_ordered_list():
    ul = ListBlock(False, [ListItem([Paragraph([Text("a")])]),
                           ListItem([Paragraph([Text("b")])])])
    assert render_block(ul) == "- a\n- b"
    ol = ListBlock(True, [ListItem([Paragraph([Text("un")])])])
    assert render_block(ol) == "1. un"


def test_trets_label_list():
    lst = ListBlock(False, [ListItem([Paragraph([Text("neda")])], label="Navegant")])
    assert render_block(lst) == "- **Navegant ·** neda"


def test_nested_list_indents():
    inner = ListBlock(False, [ListItem([Paragraph([Text("x")])])])
    outer = ListBlock(False, [ListItem([Paragraph([Text("a")]), inner])])
    assert render_block(outer) == "- a\n  - x"


def test_table_pipe():
    t = Table([[[Text("H1")], [Text("H2")]], [[Text("1")], [Text("2")]]])
    assert render_block(t) == "| H1 | H2 |\n|---|---|\n| 1 | 2 |"


def test_apuntador_callout():
    c = Callout("apuntador", [Paragraph([Text("Res d.")])])
    assert render_block(c) == "> **L'apuntador**\n>\n> Res d."


def test_veualta_callout_numbered():
    c = Callout("veualta", [Paragraph([Text("Tira.")])], number=2)
    assert render_block(c) == "> **💬 En veu alta ②**\n>\n> Tira."


def test_cita_callout_has_no_label():
    c = Callout("cita", [Paragraph([Text("Hola.")])])
    assert render_block(c) == "> Hola."


def test_planol_reads_ascii_twin():
    md = render_block(Planol("cuina-zenital"))
    assert md.startswith("```") and md.endswith("```")
    assert "TAULA CENTRAL" in md


def test_codeblock_and_image():
    assert render_block(CodeBlock("x\ny")) == "```\nx\ny\n```"
    assert render_block(Image("build/planols/a.png")) == "![](build/planols/a.png)"


# --- document assembly -----------------------------------------------------
def test_breaks_drop_and_columnsection_unwraps():
    doc = Document([
        Heading(2, [Text("A")]),
        PageBreak(),
        ColumnSection(2, [Paragraph([Text("u")]), ColumnBreak(),
                          Paragraph([Text("v")])]),
    ])
    assert render_blocks(doc.blocks) == ["## A", "u", "v"]


def test_render_document_joins_blocks():
    doc = Document([Paragraph([Text("a")]), Paragraph([Text("b")])])
    assert render_document(doc) == "a\n\nb\n"
