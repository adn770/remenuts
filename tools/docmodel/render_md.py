"""Markdown renderer for the document model.

Reproduces the plain-Markdown conventions the Remenuts pipeline has always used
(so it can replace the old string emission under the existing test suite): the
three callout boxes as block-quotes with a reconstructed label, floor plans as
fenced ASCII from the .txt twin, PNJ names flattened to bold. Layout primitives
(breaks, multi-column sections) are print-only and unwrap here.
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PLANOLS = os.path.join(ROOT, "assets", "planols")

CIRCLED = {i: chr(0x2460 + i - 1) for i in range(1, 21)}  # 1 -> ①

from .model import (
    Text, Bold, Italic, Styled, LineBreak,
    Heading, Paragraph, ListItem, ListBlock, Table, Callout, Planol, Fitxa,
    CodeBlock, Image, PageBreak, ColumnBreak, ParSkip, ZineMode, ColumnSection,
    Columns,
)


# --- inline ----------------------------------------------------------------
def render_runs(runs):
    out = []
    for r in runs:
        if isinstance(r, Text):
            out.append(r.text)
        elif isinstance(r, Bold):
            out.append("**" + render_runs(r.children) + "**")
        elif isinstance(r, Italic):
            out.append("*" + render_runs(r.children) + "*")
        elif isinstance(r, Styled):
            # plain Markdown has no character styles: PNJ names flatten to bold;
            # a "display" run (blue Mystery Quest in rich output) is transparent,
            # keeping whatever markup its children carry
            if r.name == "display":
                out.append(render_runs(r.children))
            else:
                out.append("**" + render_runs(r.children) + "**")
        elif isinstance(r, LineBreak):
            out.append("  \n")
        else:
            raise TypeError("not an inline run: %r" % (r,))
    return "".join(out)


# --- callout label ---------------------------------------------------------
def _callout_label(node):
    if node.kind == "veualta":
        tag = "💬 En veu alta"
        if node.number:
            tag += " " + CIRCLED[node.number]
        return "**" + tag + "**"
    if node.kind == "apuntador":
        return "**L'apuntador**"
    return None  # cita has no label


# --- lists -----------------------------------------------------------------
def _render_list(node, indent=0):
    pad = "  " * indent
    lines = []
    for n, it in enumerate(node.items, 1):
        body, nested = "", []
        for b in it.blocks:
            if isinstance(b, ListBlock):
                nested.append(_render_list(b, indent + 1))
            elif isinstance(b, Paragraph):
                body = render_runs(b.runs)
        if node.ordered:
            lines.append(f"{pad}{n}. {body}")
        elif it.label is not None:
            lines.append(f"{pad}- **{it.label} ·** {body}")
        else:
            lines.append(f"{pad}- {body}")
        lines.extend(nested)
    return "\n".join(lines)


# --- blocks ----------------------------------------------------------------
def render_block(node):
    if isinstance(node, Heading):
        return "#" * node.level + " " + render_runs(node.runs)
    if isinstance(node, Paragraph):
        return render_runs(node.runs)
    if isinstance(node, ListBlock):
        return _render_list(node)
    if isinstance(node, Table):
        return _render_table(node)
    if isinstance(node, Callout):
        parts = []
        label = _callout_label(node)
        if label:
            parts.append(label)
        parts += [render_block(b) for b in node.blocks]
        return "\n>\n".join("> " + p.replace("\n", "\n> ") for p in parts)
    if isinstance(node, Planol):
        art = open(os.path.join(PLANOLS, node.name + ".txt"),
                   encoding="utf-8").read().rstrip("\n")
        return "```\n" + art + "\n```"
    if isinstance(node, CodeBlock):
        return "```\n" + node.text + "\n```"
    if isinstance(node, Image):
        return "![](%s)" % node.path
    raise TypeError("not a renderable block: %r" % (node,))


def _render_table(node):
    ncol = max(len(r) for r in node.rows)
    rows = [[render_runs(c) for c in r] + [""] * (ncol - len(r))
            for r in node.rows]
    md = ["| " + " | ".join(rows[0]) + " |",
          "|" + "|".join(["---"] * ncol) + "|"]
    for r in rows[1:]:
        md.append("| " + " | ".join(r) + " |")
    return "\n".join(md)


def render_blocks(blocks):
    """Flatten to a list of Markdown block strings. Print-only layout nodes
    (breaks) drop out; a ColumnSection unwraps to its inner blocks stacked."""
    out = []
    for b in blocks:
        if isinstance(b, (PageBreak, ColumnBreak, ParSkip, ZineMode)):
            continue
        if isinstance(b, (ColumnSection, Fitxa)):
            out.extend(render_blocks(b.blocks))
            continue
        if isinstance(b, Columns):
            out.extend(render_blocks([blk for cell in b.cells for blk in cell]))
            continue
        s = render_block(b)
        if s.strip():
            out.append(s)
    return out


def render_document(doc):
    return "\n\n".join(render_blocks(doc.blocks)) + "\n"
