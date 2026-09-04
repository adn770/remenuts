"""Unit tests for the LaTeX -> Markdown converter (tools/tex2md.py).

Fast and self-contained: no LaTeX, no pandoc. They pin the conversion of every
construct in the controlled macro vocabulary so a regression in the converter
fails the build. The planol test relies on the real assets/planols/*.txt.
"""
import os

from tools.tex2md import Conv, inline, strip_comment

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ------------------------------------------------------------- inline ------
def test_bold_and_italic():
    assert inline(r"\textbf{Far} i \emph{cera}") == "**Far** i *cera*"


def test_nested_and_escapes():
    assert inline(r"\textbf{un \emph{tap} d'aigua}") == "**un *tap* d'aigua**"
    assert inline(r"2 \& 2 \% \#1") == "2 & 2 % #1"


def test_unknown_macro_dropped_but_text_kept():
    assert inline(r"abans \relax després") == "abans després"


def test_strip_comment_keeps_escaped_percent():
    assert strip_comment(r"100\% segur % nota") == r"100\% segur"


# ------------------------------------------------------------- blocks ------
def blocks(text, **kw):
    return Conv(**kw).convert_fragment(text)


def test_section_levels():
    out = blocks(r"\secciogran{A}" "\n\n" r"\subsection{B}" "\n\n"
                 r"\subsubsection{C}")
    assert out == ["## A", "### B", "#### C"]


def test_reglaseccio_binding():
    conv = Conv()
    assert conv.convert_fragment(r"\reglaseccio{X}", reglaseccio="###") == ["### X"]


def test_veualta_reconstructs_numbered_label():
    out = blocks("\\begin{veualta}[4]\nText.\n\\end{veualta}")
    # label, then a blank quote line, then the body paragraph
    assert out[0] == "> **💬 En veu alta ④**\n>\n> Text."


def test_veualta_separates_body_paragraphs():
    out = blocks("\\begin{veualta}\nUn.\n\nDos.\n\\end{veualta}")[0]
    assert out == "> **💬 En veu alta**\n>\n> Un.\n>\n> Dos."


def test_apuntador_label_and_cita_has_none():
    ap = blocks("\\begin{apuntador}\nConsell.\n\\end{apuntador}")[0]
    assert ap == "> **L'apuntador**\n>\n> Consell."
    ci = blocks("\\begin{cita}\nDiàleg.\n\\end{cita}")[0]
    assert ci == "> Diàleg."


def test_veualtamini_same_label_as_veualta():
    # The compact annex variant renders identically to veualta in Markdown: the
    # print-only compactness has no textual counterpart.
    out = blocks("\\begin{veualtamini}[3]\nText.\n\\end{veualtamini}")
    assert out[0] == "> **💬 En veu alta ③**\n>\n> Text."


def test_veualtamini_carries_the_compact_flag():
    # In the model the mini variant is a veualta Callout marked compact, so the
    # DOCX can render it denser; plain veualta is not compact.
    mini = Conv().parse_fragment(
        "\\begin{veualtamini}[3]\nText.\n\\end{veualtamini}")[0]
    full = Conv().parse_fragment(
        "\\begin{veualta}[3]\nText.\n\\end{veualta}")[0]
    assert mini.kind == "veualta" and mini.compact is True
    assert full.compact is False


def test_vertical_space_fillers_leave_no_empty_paragraph():
    # \medskip / \smallskip on their own line are print-only spacing; they must
    # not become stray empty paragraphs (which pushed the Annex C tables down).
    from tools.docmodel import Paragraph
    nodes = Conv().parse_fragment("Un.\n\n\\medskip\n\n\\smallskip\n\nDos.")
    paras = [n for n in nodes if isinstance(n, Paragraph)]
    assert len(paras) == 2                       # only "Un." and "Dos."


def test_multicols_transparent():
    # \begin{multicols}{N} is a print-only two-column layout; it must vanish in
    # Markdown, leaving the inner blocks intact and no wrapper leftovers.
    src = ("\\begin{multicols}{2}\n"
           "\\begin{veualtamini}[1]\nUn.\n\\end{veualtamini}\n"
           "\\begin{veualtamini}[2]\nDos.\n\\end{veualtamini}\n"
           "\\end{multicols}")
    out = blocks(src)
    joined = "\n".join(out)
    assert out[0] == "> **💬 En veu alta ①**\n>\n> Un."
    assert out[1] == "> **💬 En veu alta ②**\n>\n> Dos."
    assert "multicols" not in joined


def test_planol_emits_ascii_asset():
    md = blocks(r"\planol{cuina-zenital}")[0]
    assert md.startswith("```") and md.endswith("```")
    assert "TAULA CENTRAL" in md


def test_fitxa_card_to_markdown():
    src = ("\\begin{fitxa}{Aïda Setrill}\n"
           "\\stats{1}{2}{3}\n"
           "\\vitals{10}{8}{0}\n"
           "\\fitxaseccio{Tret característic}\n"
           "\\tret{Nas de xef}{endevina.}\n"
           "\\fitxaseccio{Equipament}\n"
           "\\begin{equipfitxa}\n\\item Ham\n\\item Daga\n\\end{equipfitxa}\n"
           "\\tirada\n"
           "\\end{fitxa}")
    md = blocks(src)
    assert md[0] == "**Aïda Setrill**"
    assert md[1] == ("Força 1 · Seny 2 · Enginy 3 · "
                     "Punts de vida 10 · Capacitat 8 · Nivell 0")
    assert "**Tret característic**" in md
    assert "- **Nas de xef** endevina." in md
    assert any("1. Ham" in b for b in md)
    assert md[-1].startswith("*2d6")


def test_fitxa_optional_heading_becomes_subsection():
    src = ("\\begin{fitxa}[Rosella \\emph{(del narrador)}]{Rosella}\n"
           "\\stats{1}{2}{0}\n"
           "\\vitals{10}{8}{0}\n"
           "\\end{fitxa}")
    md = blocks(src)
    assert md[0] == "### Rosella *(del narrador)*"
    assert md[1] == "**Rosella**"


def test_nested_list_indents_and_no_env_leak():
    src = ("\\begin{enumerate}\n"
           "\\item Un\n"
           "\\item Dos\n"
           "  \\begin{itemize}\n"
           "  \\item \\emph{a}\n"
           "  \\item b\n"
           "  \\end{itemize}\n"
           "\\end{enumerate}")
    md = blocks(src)[0]
    assert "1. Un" in md and "2. Dos" in md
    assert "  - *a*" in md and "  - b" in md
    assert "itemize" not in md


def test_table_to_pipes_handles_pcolumn_preamble():
    src = ("\\begin{tabular}{@{}p{0.3\\linewidth}p{0.6\\linewidth}@{}}\n"
           "\\toprule\n Zona & Com és \\\\\n \\midrule\n"
           " El terra & Fred \\\\\n \\bottomrule\n\\end{tabular}")
    md = blocks(src)[0]
    lines = md.splitlines()
    assert lines[0] == "| Zona | Com és |"
    assert lines[1] == "|---|---|"
    assert lines[2] == "| El terra | Fred |"
    assert "p{" not in md and "linewidth" not in md


def test_table_header_macro_flattens():
    # \rmntth is a print-only header style (blue Mystery Quest); it must vanish
    # in Markdown, leaving the plain header text.
    assert inline(r"\rmntth{Escena}") == "Escena"
    src = ("\\begin{tabular}{@{}cc@{}}\n"
           "\\toprule \\rmntth{Fàcil} & \\rmntth{Normal} \\\\ \\midrule\n"
           "6 & 8 \\\\\n\\bottomrule\n\\end{tabular}")
    md = blocks(src)[0]
    lines = md.splitlines()
    assert lines[0] == "| Fàcil | Normal |"
    assert lines[2] == "| 6 | 8 |"
    assert "rmntth" not in md


def test_setlength_layout_directive_dropped():
    # \setlength is a print-only spacing knob; it must not leak into Markdown.
    out = blocks(r"\setlength{\parskip}{1.6mm plus 0.3mm}" "\n\n" "Un paràgraf.")
    assert out == ["Un paràgraf."]


def test_parskip_becomes_a_node_other_setlength_dropped():
    # \parskip is kept as a ParSkip node (the DOCX honours it, like print); any
    # other \setlength is print-only layout and vanishes.
    from tools.docmodel import ParSkip
    nodes = Conv().parse_fragment(
        r"\setlength{\parskip}{1.6mm plus 0.3mm minus 0.3mm}" "\n\n" "Text."
        "\n\n" r"\setlength{\textwidth}{10cm}")
    skips = [n for n in nodes if isinstance(n, ParSkip)]
    assert len(skips) == 1 and skips[0].mm == 1.6
    # only the ParSkip and the paragraph survive; the \textwidth one is dropped
    assert [type(n).__name__ for n in nodes] == ["ParSkip", "Paragraph"]


def test_minipage_side_by_side_tables_unwrapped():
    # Side-by-side minipages are a print-only layout; the converter unwraps them
    # so the tables inside still convert (stacked), with no wrapper leftovers.
    src = ("\\noindent\n"
           "\\begin{minipage}[t]{0.6\\linewidth}\n"
           "\\textbf{Les bestioles}\n\n"
           "\\begin{tabular}{@{}lc@{}}\n"
           "\\rmntth{Bestiola} & \\rmntth{D} \\\\ \\midrule\n"
           "Aranya & D6 \\\\\n\\bottomrule\n\\end{tabular}\n"
           "\\end{minipage}\\hfill\n"
           "\\begin{minipage}[t]{0.34\\linewidth}\n"
           "\\textbf{Escala}\n\n"
           "\\begin{tabular}{@{}lc@{}}\n"
           "\\rmntth{Situació} & \\rmntth{Dificultat} \\\\ \\midrule\n"
           "Fàcil & 6 \\\\\n\\bottomrule\n\\end{tabular}\n"
           "\\end{minipage}")
    out = blocks(src)
    joined = "\n".join(out)
    assert "**Les bestioles**" in out
    assert "**Escala**" in out
    assert "| Bestiola | D |" in joined
    assert "| Situació | Dificultat |" in joined
    assert "minipage" not in joined and "hfill" not in joined
    assert "noindent" not in joined


def test_trets_list_labels():
    src = ("\\begin{trets}\n"
           "\\item[11] \\textbf{Artista:} dibuixa.\n"
           "\\end{trets}")
    assert blocks(src)[0] == "- **11 ·** **Artista:** dibuixa."


# ------------------------------------------------------------- reglament ---
def test_equipgrup_to_numbered_prose():
    src = r"\equipgrup{1}{Armes}{\eq{espasa}\eq{maça}\eq{daga}}"
    assert blocks(src)[0] == "**1 · Armes:** 1 espasa · 2 maça · 3 daga."


def test_equipgrup_spanning_multiple_lines():
    src = ("\\equipgrup{2}{Vestits}{\n"
           "  \\eq{casc}\\eq{escut}\n"
           "  \\eq{abric}}")
    assert blocks(src)[0] == "**2 · Vestits:** 1 casc · 2 escut · 3 abric."


def test_feristeles_flow_per_entry():
    # zine: one creature per line, flowing in 5 columns; the Markdown unwraps
    # the column section to one entry per block
    src = ("\\begin{feristeles}\n"
           "\\feristela{Aranya}{D6}\\feristela{Gat}{D28}\n"
           "\\feristela{Vespa}{D10}\n"
           "\\end{feristeles}")
    assert blocks(src) == ["Aranya D6", "Gat D28", "Vespa D10"]


def test_graella_is_transparent():
    src = ("\\begin{graella}{3}\n"
           "\\equipgrup{1}{X}{\\eq{a}\\eq{b}}\n"
           "\\end{graella}")
    assert blocks(src)[0] == "**1 · X:** 1 a · 2 b."


def test_exemple_is_a_titled_box():
    src = "\\begin{exemple}\nUn \\emph{exemple} clar.\n\\end{exemple}"
    assert blocks(src) == ["> **Exemple**\n>\n> Un *exemple* clar."]


# ------------------------------------------------------------- profile -----
def test_ajudanovell_dropped_only_in_compacte():
    src = ("Abans.\n\n"
           "\\begin{ajudanovell}\nAjuda novell.\n\\end{ajudanovell}\n\n"
           "Després.")
    full = Conv(compacte=False).convert_fragment(src)
    comp = Conv(compacte=True).convert_fragment(src)
    assert any("Ajuda novell." in b for b in full)
    assert not any("Ajuda novell." in b for b in comp)
    assert any("Després." in b for b in comp)


# ----------------------------------------------------------- pnj + model ---
# The frontend now builds the shared document model; the plain Markdown is
# rendered from it. PNJ names carry a "PNJ" character style in the model and
# flatten to bold in Markdown.
def test_pnj_plain_stays_bold():
    assert inline(r"En \pnj{Sàlvia} ho diu") == "En **Sàlvia** ho diu"


def test_pnj_builds_styled_run_in_model():
    from tools.docmodel import Styled
    nodes = Conv().parse_fragment(r"En \pnj{Cinto} arriba.")
    para = nodes[0]
    assert any(isinstance(r, Styled) and r.name == "PNJ" for r in para.runs)


def test_callouts_are_blockquotes_in_markdown():
    ap = "\\begin{apuntador}\nRes d.\n\\end{apuntador}"
    assert Conv().convert_fragment(ap) == ["> **L'apuntador**\n>\n> Res d."]


def test_callout_builds_callout_node():
    from tools.docmodel import Callout
    va = "\\begin{veualta}[2]\nTira els daus.\n\\end{veualta}"
    nodes = Conv().parse_fragment(va)
    assert isinstance(nodes[0], Callout)
    assert nodes[0].kind == "veualta" and nodes[0].number == 2


def test_one_line_callout_captures_body():
    # the Annex C mini-boxes are a single line: begin, \input, end. The body
    # must not be lost (regression: they used to render empty).
    from tools.docmodel import Callout
    src = r"\begin{veualtamini}[3]Un got d'aigua.\end{veualtamini}"
    nodes = Conv().parse_fragment(src)
    assert isinstance(nodes[0], Callout)
    assert nodes[0].blocks  # body captured, not empty
    assert nodes[0].number == 3


# ----------------------------------------------------- layout primitives ---
def test_secciogran_sets_page_break_but_section_does_not():
    assert Conv().parse_fragment(r"\secciogran{A}")[0].page_break_before is True
    assert Conv().parse_fragment(r"\section{B}")[0].page_break_before is False


def test_multicols_becomes_column_section():
    from tools.docmodel import ColumnSection
    src = "\\begin{multicols}{2}\nHola.\n\\end{multicols}"
    node = Conv().parse_fragment(src)[0]
    assert isinstance(node, ColumnSection) and node.ncols == 2


def test_reglacolbreak_becomes_column_break():
    from tools.docmodel import ColumnBreak
    nodes = Conv().parse_fragment("A.\n\\reglacolbreak\nB.")
    assert any(isinstance(n, ColumnBreak) for n in nodes)


def test_fitxa_builds_fitxa_node_with_fallback():
    from tools.docmodel import Fitxa, Heading
    src = ("\\begin{fitxa}[Aïda Setrill]{Aïda Setrill}\n"
           "\\stats{1}{1}{1}\n\\end{fitxa}")
    node = Conv().parse_fragment(src)[0]
    assert isinstance(node, Fitxa) and node.name == "Aïda Setrill"
    # fallback blocks keep the heading + text for Markdown/ODF
    assert isinstance(node.blocks[0], Heading)
