"""The document model: format-agnostic typed nodes.

Two layers: inline *runs* (spans of text with styling) and block-level *nodes*.
A Document is an ordered list of blocks. Renderers pattern-match on these types,
so keep them plain data (dataclasses, no rendering logic here).

The set is Remenuts-driven: it covers exactly the constructs the books use
(prose, headings, the three callout boxes, lists, small tables, floor plans,
character-sheet verbatim, and the layout primitives needed for a print-faithful
DOCX/ODF: page/column breaks and multi-column sections). Add nodes when a real
need appears.
"""
from dataclasses import dataclass, field
from typing import List, Optional


# --- inline runs -----------------------------------------------------------
@dataclass
class Text:
    text: str


@dataclass
class Bold:
    children: List["object"]


@dataclass
class Italic:
    children: List["object"]


@dataclass
class Styled:
    """A named character style (e.g. "PNJ" for a character name)."""
    name: str
    children: List["object"]


@dataclass
class LineBreak:
    """A hard line break inside a paragraph (LaTeX \\\\)."""
    pass


# --- block nodes -----------------------------------------------------------
@dataclass
class Heading:
    level: int          # 1 = book title, 2 = section, 3/4 = deeper
    runs: List[object]
    page_break_before: bool = False   # \secciogran starts a new page


@dataclass
class Paragraph:
    runs: List[object]
    align: Optional[str] = None    # None | "center" (the zine colophon)


@dataclass
class ListItem:
    blocks: List[object]        # Paragraph and/or nested ListBlock
    label: Optional[str] = None  # description-list label (the "trets" style)


@dataclass
class ListBlock:
    ordered: bool
    items: List[ListItem]


@dataclass
class Table:
    rows: List[List[List[object]]]   # rows of cells of runs; rows[0] is header
    widths: Optional[List[float]] = None   # column widths as fractions of text



@dataclass
class Callout:
    kind: str                   # "veualta" | "apuntador" | "cita"
    blocks: List[object]
    number: Optional[int] = None  # the circled index on a veualta box
    compact: bool = False       # the veualtamini reprint: denser body + spacing


@dataclass
class Planol:
    """A floor plan, twinned assets/planols/<name>.{txt,svg}. The renderer
    chooses the representation (ASCII for Markdown, image for DOCX/ODF)."""
    name: str


@dataclass
class Fitxa:
    """A pregenerated character-sheet card. Markdown/ODF render the fallback
    blocks (heading + text); the DOCX embeds the card rendered from LaTeX."""
    name: str
    blocks: List[object]


@dataclass
class CodeBlock:
    text: str


@dataclass
class Image:
    path: str
    width_cm: Optional[float] = None


@dataclass
class PageBreak:
    pass


@dataclass
class ColumnBreak:
    pass


@dataclass
class ParSkip:
    """A change to the inter-paragraph spacing, mirroring the LaTeX
    `\\setlength{\\parskip}{<mm>mm}` in the source (Annex C tightens it to fit a
    dense reference on one opening, then restores the book default). Print-only
    renderers drop it; the DOCX renderer applies it to following paragraphs."""
    mm: float


@dataclass
class ZineMode:
    """Toggle the dense "zine" presentation of the shared ruleset (Annex D and
    the standalone minuscul edition): a smaller body, tight inter-paragraph
    spacing and centred section headings, mirroring `\\rmntzinemode` in print.
    Print-only renderers drop it; the DOCX renderer honours it so the reglament
    holds on the same two pages as print."""
    on: bool


@dataclass
class ColumnSection:
    """A region typeset in `ncols` newspaper columns (the zine reglament). The
    graella grids (Trets, Feristeles) set `ruled` for a thin rule between the
    columns; the flowing prose reglament leaves it off."""
    ncols: int
    blocks: List[object]
    ruled: bool = False


@dataclass
class Columns:
    """A fixed grid in `ncols` columns: each cell is a list of blocks. Used for
    side-by-side tables and the reglament grids; renders as a table in DOCX and
    stacks its cells in Markdown. `column_major` fills down each column (the
    Trets/Feristeles grids, matching the print multicols reading order) instead
    of row by row."""
    ncols: int
    cells: List[List[object]]
    column_major: bool = False
    row_rule: bool = False    # a horizontal rule between rows (the equipament
    #                           groups); the Trets/Feristeles grids rule columns only


@dataclass
class Document:
    blocks: List[object] = field(default_factory=list)
    footer: str = ""        # running-footer text (book title), page number added
