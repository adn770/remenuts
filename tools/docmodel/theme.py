"""Theme for the DOCX renderer: the Remenuts look as named Word styles.

Colours mirror cls/remenuts-tokens.tex; fonts are Google Fonts (Crimson Text
body, Mystery Quest display, Roboto Mono for the character-sheet ASCII), so they
survive the upload to Google Docs. Kept separate from the renderer so another
project can supply its own palette.
"""
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

# --- palette (from cls/remenuts-tokens.tex) --------------------------------
INK = "1A1A1A"
BLAU_TITOL = "1A56B0"     # the main title: a deep blue
BLAU = "4A86E8"           # section headings / accents (distinct from the title)
PNJ_BLAU = "0C447C"
CALLOUTS = {              # kind -> (fill, border)
    "veualta": ("EEF3F9", "3A6EA8"),
    "apuntador": ("E8EAF6", "3F51B5"),   # indigo (distinct from the veualta blue)
    "cita": ("E0F1EE", "1E8A80"),        # teal (the former apuntador colour)
    "exemple": ("EAF1FC", "A9C6F2"),
}
MONO_FONS = "FBFAF7"

BODY_FONT = "Crimson Text"
DISPLAY_FONT = "Mystery Quest"
MONO_FONT = "Roboto Mono"

# model Callout.kind -> Word style name
CALLOUT_STYLE = {"veualta": "VeuAlta", "apuntador": "Apuntador",
                 "cita": "Cita", "exemple": "Exemple"}
FITXA_STYLE = "Fitxa"


# --- low-level helpers ------------------------------------------------------
def _set_font(style, name=None, size=None, color=None, bold=None, italic=None):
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


def _set_shading(style, fill_hex):
    pPr = style.element.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex)
    pPr.append(shd)


def _set_left_border(style, color_hex, sz=24, space=10):
    """A single accent bar on the left edge (not a full box)."""
    pPr = style.element.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    el = OxmlElement("w:left")
    el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), str(sz))       # eighths of a point
    el.set(qn("w:space"), str(space))  # padding, points
    el.set(qn("w:color"), color_hex)
    pBdr.append(el)
    pPr.append(pBdr)


def _ensure(doc, name, kind):
    """Return an existing style or create it."""
    if name in doc.styles:
        return doc.styles[name]
    return doc.styles.add_style(name, kind)


# --- entry point ------------------------------------------------------------
def apply_theme(doc):
    """Define/override the named styles the renderer uses on a fresh docx."""
    _set_font(doc.styles["Normal"], name=BODY_FONT, size=10.5, color=INK)
    # tighten paragraph spacing toward the print density (parskip 2.4mm, no
    # first-line indent) so sections do not overflow onto near-empty pages
    normal = doc.styles["Normal"].paragraph_format
    normal.space_before = Pt(0)
    normal.space_after = Pt(6)

    for name, size, color in (("Title", 28, BLAU_TITOL),
                              ("Heading 1", 18, BLAU),
                              ("Heading 2", 14, BLAU),
                              ("Heading 3", 12, BLAU)):
        if name in doc.styles:
            _set_font(doc.styles[name], name=DISPLAY_FONT, size=size,
                      color=color)

    pnj = _ensure(doc, "PNJ", WD_STYLE_TYPE.CHARACTER)
    _set_font(pnj, name=BODY_FONT, color=PNJ_BLAU, bold=True)

    for kind, style_name in CALLOUT_STYLE.items():
        fill, border = CALLOUTS[kind]
        st = _ensure(doc, style_name, WD_STYLE_TYPE.PARAGRAPH)
        st.base_style = doc.styles["Normal"]
        st.paragraph_format.space_before = Pt(3)
        st.paragraph_format.space_after = Pt(3)
        st.paragraph_format.left_indent = Pt(10)
        _set_shading(st, fill)
        _set_left_border(st, border)

    fitxa = _ensure(doc, FITXA_STYLE, WD_STYLE_TYPE.PARAGRAPH)
    fitxa.base_style = doc.styles["Normal"]
    _set_font(fitxa, name=MONO_FONT, size=9, color=INK)
    _set_shading(fitxa, MONO_FONS)
