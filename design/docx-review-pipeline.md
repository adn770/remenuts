# DOCX review pipeline — orientation & handoff

Read this first when picking up the "editable DOCX for Google-Docs review" work.
It is the single entry point: goal, architecture, how to run and VERIFY, the hard
lessons, the current state, and the open issues to start from.

## Goal

Josep wants to collaborate with non-technical friends on reviewing (and maybe
self-publishing) *El Far de la Cuina*. They live in Word/Google Docs, so we
generate an **on-brand, editable DOCX** from the LaTeX source, upload it to
Google Drive, open it as a Google Doc, and collect **comments/suggestions**.

- **One-way flow.** The LaTeX under `content/*.tex` stays the single source of
  truth. Comments are folded back into the `.tex` by hand; the DOCX is
  regenerated each round. Never re-import Google Docs edits.
- **Target fidelity.** The DOCX should look as close to the print PDF as a
  *flowing* word-processor document can. It will NOT be page-identical (see the
  splits-vs-gaps tension below), but colours, fonts, callout boxes, tables,
  multi-column grids, character-sheet cards and a page-number footer should all
  match.

## Architecture (no pandoc)

We abandoned pandoc and build our own generators from a shared model. Everything
lives under `tools/`:

```
LaTeX (content/*.tex, books/*.tex)
   │  tools/tex2md.py            ← the LaTeX FRONTEND: parses the Remenuts
   │                               controlled macro vocabulary into the model
   ▼
docmodel (tools/docmodel/)       ← a format-agnostic typed document MODEL
   ├── model.py                    (Text/Bold/Italic/Styled/LineBreak runs;
   │                                Heading/Paragraph/List/Table/Callout/Planol/
   │                                Fitxa/CodeBlock/Image/PageBreak/ColumnBreak/
   │                                ColumnSection/Columns/Document)
   ├── render_md.py             ← Markdown renderer (the plain md/odf output)
   ├── render_docx.py           ← DOCX renderer (python-docx) — the review doc
   ├── theme.py                 ← the Remenuts look: colours (from
   │                                cls/remenuts-tokens.tex), Google Fonts,
   │                                callout palette
   └── naming.py                ← fitxa_slug() shared by the fitxa image build
tools/render_fitxes.py          ← compiles each character-sheet card (and the
                                   blank template) as standalone LaTeX -> PNG
```

- The **frontend** (`tex2md.py`) is the only Remenuts-specific part: it maps
  `\secciogran`, `\reglaseccio`, `\pnj`, the callout envs, `\planol`, `fitxa`,
  `graella{N}`, `equipament`, `feristeles`, `exemple`, `minipage`, `multicols`,
  tabular, lists, etc. to model nodes. `book_document()` assembles a whole book.
- The **model** is agnostic and small; extend it only when a real need appears.
- **render_md** reproduces the long-standing plain-Markdown conventions (the
  34 converter tests pin these). **render_docx** produces the styled review doc.
- ODF still goes through pandoc for now (`--format odf`); a `render_odf.py` with
  **odfpy** is the last renderer to write, after which pandoc leaves entirely.

## How to run and VERIFY

```
make bootstrap   # brew (pandoc, librsvg, poppler; MacTeX) + .venv (pytest,
                 #   python-docx). Also: LibreOffice is installed as a cask.
make test        # 51 pytest tests (frontend + model + md renderer)
make docx        # build/far-complet.docx  (also far-compacte)
make far-complet # the print PDF (the GOLD reference), build/far-complet.pdf
```

**Verification loop (use it every change):**

1. `make docx`.
2. Render the DOCX to PDF LOCALLY with LibreOffice, which is a good (not perfect)
   proxy for Google Docs:
   ```
   /Applications/LibreOffice.app/Contents/MacOS/soffice \
     --headless --convert-to pdf --outdir debug build/far-complet.docx
   ```
   Then `pdftoppm -png -f <page> -l <page> -r 150 debug/far-complet.pdf out` and
   Read the image. Compare against `pdftoppm` of `build/far-complet.pdf` (print).
3. **Ground truth is Google Docs.** LibreOffice ≠ Google Docs; some defects only
   show after Josep uploads the DOCX to Drive and re-exports a PDF (he drops it
   in `~/src/remenuts/debug/far-complet.docx.pdf`). Use subagents to compare that
   export against the print page-by-page (see below).

**Subagent review pattern** (works well, but VERIFY its claims — reviewers have
repeatedly misread the decorative Mystery Quest digits, e.g. "3" as "4", and
called pale fills "missing"): render all pages of both PDFs to
`debug/cmp/full-{print,drive}-pNN.png`, launch 2–3 general-purpose agents over
page ranges, tell each what is ALREADY known-good so it does not re-report it,
and ask for a prioritised, verified list.

## Hard lessons about Google Docs .docx import (critical)

Google Docs is lossy on import and this drove most of the rework:

- It **drops paragraph shading and borders defined in a paragraph STYLE**, and
  **drops custom character styles**. So the book look must be applied as
  **direct formatting**, not via named styles: PNJ names are direct bold+blue
  runs; headings/body use BUILT-IN styles (Title/Heading 1–3/Normal), which ARE
  honoured (Mystery Quest + colours survive).
- Direct paragraph shading on an INDENTED paragraph is dropped if `w:shd`/`w:pBdr`
  are appended after `w:ind` — OOXML child order matters. (This bit the list
  items inside callouts.)
- Per-paragraph shading renders as **separate bands with white gaps** between
  paragraphs. So **callouts are now one-cell borderless TABLES**: the cell holds
  the fill + left accent bar + padding, giving one continuous box that also
  splits across pages as continuous fill. See `_render_callout` / `_cell_box`.
- Multi-column **sections** (`w:cols`) DO survive Google Docs (the Annex D
  two-column reglament works). Fonts Crimson Text and Mystery Quest are Google
  Fonts, so they render for real.
- Fitxa cards and planols are embedded as **PNG images** (rendered from LaTeX /
  SVG), because a flowing doc can't reproduce those layouts.

## The splits-vs-gaps tension (accepted, keep balanced)

A flowing document can't both keep a block whole AND avoid blank gaps AND match
the print page count. Current balance in `render_docx.py`:

- Headings: `keep_with_next` (never orphaned); `\secciogran` sets
  `page_break_before` (each major section on a new page, like print).
- A subsection's **lead paragraph** (right after a heading) gets `keep_together`
  so a one-paragraph section like "La tirada" isn't split from its heading.
- **Short** standalone lists (≤4 items) are bound whole (`_bind`, keep-with-next
  on all but the last item so they don't drag the next block); **long** lists may
  break between items (normal, not an ugly cut). A list is glued to the paragraph
  that introduces it and to its heading.
- Tables/`Columns` grids: rows carry `cantSplit`; a table is glued to its intro
  paragraph. Column widths come from the LaTeX `p/L/R{X\linewidth}` fractions,
  normalised to fill the width; a table inside a Columns cell sizes to the cell
  (`_AVAIL` stack), not the whole page.
- Do NOT over-glue: gluing whole boxes/lists made blocks jump with room below
  (a "broken" look) and drifted the doc ~3 pages longer. That was reverted.

## Current state (as of this handoff)

Pipeline is on the model; pandoc gone for DOCX. Whole-book Markdown is unchanged
vs the old emission except intended fixes. Subagent + local review found the
prose (print pages 1–24) essentially **faithful**, and the annexes largely so:

- Callout boxes (blue veualta / teal apuntador / green cita / blue Exemple) with
  fill + left bar + top-right emoji marker; blue PNJ names; booktabs tables;
  A4 + print margins; a small grey footer (title left, page number right).
- Annex A blank fitxa + Annex B four cards as images; Annex C wide scene table
  full width, Bestiola/Dificultat side-by-side (Columns), 9 read-aloud boxes in
  two columns; Annex D reglament in two columns, Trets 2-col, Equipament 3-col
  grid, Feristeles 5-col, Exemple as a tinted box.

A later styling round (commit "docx: match the print styling in the review
document") added: a **ParSkip** model node so `\setlength{\parskip}` is honoured
(Annex C keeps its tighter density; render_md still drops it); **table headers**
and **enumeration numbers** in the "mystic blue" display look (Mystery Quest in
`BLAU`, as in the print `\rmntth` and enumerate labels); and **content-sized
compact tables** for the `@{}cccc@{}` / `@{}lc@{}` tables (difficulty, bestiola)
via `_compact_layout` (rough per-char widths, `_CH_BODY`/`_CH_HEAD`; retune those
if a cell wraps or a table is too loose). All four verified in LibreOffice,
PENDING a Drive export.

An Annex C layout round (commit "docx: make Annex C fit two pages...") then got
La nit condensada onto **two pages with the bestiola/difficulty tables on the
first**: the veualtamini reprint now carries a **`compact` flag** on `Callout`
(smaller body, tighter padding/lines, thinner bar, smaller marker via
`_densify_box` / `COMPACT_PT`); boxes/tables inside a two-column section are
sized to **one column** (`_render_column_section` pushes the column width on
`_AVAIL`, else a full-width box overran the gutter and overlapped the neighbour);
the empty paragraph python-docx appends after a nested-cell table is dropped when
content follows (the difficulty-table modificadors gap); and the frontend strips
`\medskip`/`\smallskip`/`\bigskip`/`\vspace` (stray empty paragraphs, one of
which pushed the tables to the next page). A follow-up then **separated the
stacked compact boxes** (a thin paragraph after each: adjacent `w:tbl` MERGE on
Google-Docs import, so the nine reprints looked like one block) and set single
line spacing in table cells. CONFIRMED on a Drive export: Annex C is two pages
with the tables on the first, and the read-aloud boxes are cleanly separated.

Lesson: Google Docs backfills a table into a page's leftover space far less
readily than LibreOffice, so a table that fits locally may still float to the
next page in Docs; freeing a little more vertical room above it (here, tighter
table rows) tipped it back. And adjacent `w:tbl` with no paragraph between them
merge into one table on Docs import.

An Annex D round then mirrored print's **zine mode** so the reglament holds on
**two pages** (it ran to three) with the print styling. A `ZineMode` model node
wraps the shared ruleset (book_document tags the inputs that carry the zine
reglaseccio level); render_md drops it, render_docx renders the region dense: a
smaller body (`ZINE_PT`, applied at the `_add_runs` chokepoint), a tight parskip,
centred reglaseccio headings, and blue italic `\emph`. A new `Styled("display")`
run (blue Mystery Quest, transparent in Markdown) carries the feristela
D-values and the equipament group titles, matching the print
`\rmntdisplayfont\color{rmntBlau}` labels. Verified in LibreOffice, PENDING a
Drive export.

Recent commits (git log, newest first): Annex D zine mode (ZineMode node, display
run, dense body/headings); separate stacked compact boxes + tighten table rows;
Annex C two-page layout (compact veualtamini, one-column box sizing, cell-table
blank-paragraph drop, vspace strip); print-styling round (ParSkip, mystic-blue
headers/numbers, compact tables); drop the print-only column break; pin the
callout box indent; callout
one-cell tables; Columns row cantSplit; annex/footer fixes + Exemple box; box
shading schema order; the multi-column grids + Columns node; fitxa cards (incl.
blank) as images; two scenes to `\secciogran`; the frontend-on-model rewrite;
bootstrap.

## RESOLVED (confirmed on a Drive export)

1. **Callout boxes stuck out to the LEFT of the body text.** Fixed (commit "docx:
   pin callout box to the body-text left margin"). A word processor draws a
   table's left border left of its content by the cell margin, and Google Docs
   adds an implicit negative `w:tblInd` on top, so every callout box (a one-cell
   table) hung ~0.19-0.30 cm into the left page margin. `_render_callout` sets an
   explicit `w:tblInd` (`CALLOUT_TBL_IND`, 170 twips) via `_set_tbl_ind`, putting
   the accent bar on the body-text left margin. Confirmed aligned in Docs.
2. **"Accions perilloses i oponents" (Annex D) jumped to a new column with a
   gap** in Google Docs. Fixed (commit "docx: drop the print-only column break in
   the reglament"). The shared reglament carries one `\reglacolbreak` to balance
   the two PRINT columns; render_docx honoured it as a hard column break. It is a
   print-only hint (render_md already dropped it), so render_docx now drops
   ColumnBreak and lets the two-column section flow. Confirmed: it flows into the
   right column after "Tirades d'acció", no gap.
3. **Annex C too long / tables on the wrong page / read-aloud boxes glued.** See
   the Annex C rounds above. Confirmed on Drive: two pages, tables on the first,
   boxes cleanly separated.

## OPEN ISSUES — start here

1. Keep watching the splits-vs-gaps balance; it is a preference, not a bug.

## Interaction notes

Catalan prose, no em dashes (see memory `estil-sense-guions-llargs`). Ask
questions one at a time. Josep iterates by eye on the Drive export; pre-check
every change in LibreOffice first to save round-trips.
