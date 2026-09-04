#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_reference_docx — generate the DOCX style sheet for the review document.

pandoc renders build/<book>.docx with `--reference-doc`; this script builds that
reference from CODE (no hand-authored binary), so the repo stays self-contained.
It starts from pandoc's own default reference.docx (so every built-in style id
pandoc expects exists) and overlays the Remenuts look: Crimson Text body,
Mystery Quest blue headings, blue PNJ character names, and the three callout
boxes (VeuAlta / Apuntador / Cita) as shaded, bordered paragraphs.

Colours mirror cls/remenuts-tokens.tex. Fonts are Google Fonts, so they survive
the upload to Google Docs.

Usage:
    build_reference_docx.py build/reference.docx
"""

import io
import subprocess
import sys

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

# --- palette (from cls/remenuts-tokens.tex) --------------------------------
INK = "1A1A1A"           # body text
BLAU_TITOL = "1A56B0"    # deep blue: the main title
BLAU = "4A86E8"          # headings, accents
PNJ_BLAU = "0C447C"      # character names (rmntBlauText)
VEUALTA_FONS, VEUALTA_VORA = "EEF3F9", "3A6EA8"
APUNTADOR_FONS, APUNTADOR_VORA = "E0F1EE", "1E8A80"
CITA_FONS, CITA_VORA = "EBF3E4", "55923F"
MONO_FONS = "FBFAF7"

BODY_FONT = "Crimson Text"
DISPLAY_FONT = "Mystery Quest"
MONO_FONT = "Roboto Mono"


# --- low-level style helpers ------------------------------------------------
def set_font(style, name=None, size=None, color=None, bold=None, italic=None):
    """Set font attributes on a style, covering every script range."""
    f = style.font
    if name:
        f.name = name
        rpr = style.element.get_or_add_rPr()
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = OxmlElement("w:rFonts")
            rpr.append(rfonts)
        for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rfonts.set(qn(attr), name)
    if size is not None:
        f.size = Pt(size)
    if color is not None:
        f.color.rgb = RGBColor.from_string(color)
    if bold is not None:
        f.bold = bold
    if italic is not None:
        f.italic = italic


def set_shading(style, fill_hex):
    """Give a paragraph style a solid background fill."""
    pPr = style.element.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex)
    pPr.append(shd)


def set_box_border(style, color_hex, sz=18, space=6):
    """Draw a full border around a paragraph style (a callout box). Word merges
    identical borders on adjacent same-style paragraphs into one outer box."""
    pPr = style.element.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    for edge in ("top", "left", "bottom", "right"):
        el = OxmlElement("w:" + edge)
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(sz))       # eighths of a point
        el.set(qn("w:space"), str(space))  # padding, points
        el.set(qn("w:color"), color_hex)
        pBdr.append(el)
    pPr.append(pBdr)


def callout_style(doc, name, fill, border):
    """Create a shaded, bordered paragraph style for a callout box."""
    st = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    st.base_style = doc.styles["Normal"]
    set_font(st, name=BODY_FONT, color=INK)
    st.paragraph_format.space_before = Pt(4)
    st.paragraph_format.space_after = Pt(4)
    st.paragraph_format.left_indent = Pt(10)
    st.paragraph_format.right_indent = Pt(10)
    set_shading(st, fill)
    set_box_border(st, border)
    return st


# --- build ------------------------------------------------------------------
def build(out_path):
    base = subprocess.run(
        ["pandoc", "--print-default-data-file", "reference.docx"],
        capture_output=True, check=True).stdout
    doc = Document(io.BytesIO(base))
    styles = doc.styles

    # body
    set_font(styles["Normal"], name=BODY_FONT, size=11, color=INK)

    # headings: Mystery Quest, blue, descending sizes. In the derived Markdown
    # `#` is the book title, `##` sections, `###`/`####` deeper.
    heading_spec = {
        "Title": (DISPLAY_FONT, 30, BLAU_TITOL),
        "Heading 1": (DISPLAY_FONT, 24, BLAU_TITOL),
        "Heading 2": (DISPLAY_FONT, 18, BLAU_TITOL),
        "Heading 3": (DISPLAY_FONT, 14, BLAU),
        "Heading 4": (BODY_FONT, 12, BLAU),
    }
    for sname, (font, size, color) in heading_spec.items():
        if sname in styles:
            set_font(styles[sname], name=font, size=size, color=color,
                     bold=(font == BODY_FONT))

    # PNJ character names: bold blue
    pnj = styles.add_style("PNJ", WD_STYLE_TYPE.CHARACTER)
    set_font(pnj, name=BODY_FONT, color=PNJ_BLAU, bold=True)

    # the three callout boxes
    callout_style(doc, "VeuAlta", VEUALTA_FONS, VEUALTA_VORA)
    callout_style(doc, "Apuntador", APUNTADOR_FONS, APUNTADOR_VORA)
    callout_style(doc, "Cita", CITA_FONS, CITA_VORA)

    # character-sheet ASCII stays monospace, on a cream card
    if "Source Code" in styles:
        set_font(styles["Source Code"], name=MONO_FONT, size=9, color=INK)
        set_shading(styles["Source Code"], MONO_FONS)
    if "Verbatim Char" in styles:
        set_font(styles["Verbatim Char"], name=MONO_FONT, size=9, color=INK)

    doc.save(out_path)
    print("wrote", out_path)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "build/reference.docx")
