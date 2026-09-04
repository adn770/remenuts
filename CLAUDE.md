# Working on the Remenuts book line

Repo instructions for Claude. Read this first. Everything is colocated here.

## What this is

The **Remenuts** RPG book line, migrated to a **single LaTeX source of truth**
that builds three targets — `far-complet` and `far-compacte` (the *El Far de la
Cuina* adventure, full and compact) and `remenuts-minuscul` (the rules as a
two-column zine) — plus derived Markdown and ODF (the zine is print-only). The
adventure carries the rules as Annex D in the same two-column zine presentation.
Inspired by `~/src/beb`. Author: Josep "Jep" Torra.

The original export lives OUTSIDE the repo at `~/src/remenuts/El_Far_de_la_Cuina_v12.md`
(the conversion source and the fidelity ground truth) with its sample PDF.

## Golden rules

- **Single source of truth = LaTeX.** Each section lives in exactly ONE fragment
  under `content/`. PDF, Markdown and ODF are DERIVED — never hand-edit a
  `build/` artifact.
- **Content is Catalan; code is English.** `content/*.tex` prose, `README.md` and
  the rendered books are Catalan. Class code, comments, `CLAUDE.md`, commit
  messages and `design/` are English. Apostrophes stay STRAIGHT (`'`) in the
  `.tex` (TeX curls them in print; the converter round-trips them back).
- **Semantic content, no layout in fragments.** `content/*.tex` holds prose +
  the semantic macros (`\textbf`, `\emph`, `\secciogran`/`\section`, `\planol`,
  the `veualta`/`apuntador`/`cita`/`fitxa`/`trets` environments). All tunable
  layout (colours, sizes, rules) lives in `cls/remenuts-tokens.tex`. Change the
  look THERE.
- **Never run `sed`/`perl`/`awk` over `.tex` content** — they corrupt multi-byte
  UTF-8. Use the Edit/Write tools.
- **TDD.** No converter change without a test in `tests/test_tex2md.py`. Run
  `make test`. Commits: GNOME/freedesktop style (`topic: summary` ≤70 chars,
  blank line, 80-col body, imperative, lowercase, no trailing period).

## Layout & build

- Engine **LuaLaTeX** via **latexmk** (`latexmkrc`, output → `build/`, `cls/` and
  `content/` on `TEXINPUTS`). MacTeX on PATH (`/Library/TeX/texbin`).
- `cls/remenuts.cls` — class; option `[compacte]` selects the compact variant.
  `cls/remenuts-tokens.tex` — all knobs. `remenuts-callouts.sty` — the three
  boxes. `remenuts-planol.sty` — `\planol`.
- Heading map: `\secciogran` (new-page h2) / `\section` (h2) → `\subsection`
  (h3) → `\subsubsection` (h4). The shared ruleset uses `\reglaseccio`; the zine
  presentation (`\rmntzinemode`) binds it to a centred blue Mystery Quest
  heading, in both the standalone zine and Annex D of `far-complet`.
- **Profiles.** Whole-section exclusion is done in the master (the compact
  `\input` list is shorter). Inline novice aids use `\anovell{…}` / the
  `ajudanovell` environment (dropped by `[compacte]`).

## The remenuts-minuscul zine edition

Same shared ruleset (`content/shared/reglament/`), a different presentation. The
reglament is split into `regles.tex` (prose) + `taules.tex` (grids); the
Trets/Equipament/Feristeles data use semantic macros (`\equipgrup`, `\eq`,
`feristela`, `graella{N}`, `exemple`) in `cls/remenuts-reglament.sty` that render
plain prose/lists by default and multi-column grids when `\ifrmntminuscul` is
true. The zine presentation is factored into `cls/remenuts-zine.sty`:
`\rmntzinemode` flips on the grids, the denser body, the blue emphasis, the
centred blue headings and the Exemple box. `remenuts-minuscul.cls` calls it at
class level; Annex D of `far-complet` calls it inside a group, so the shared
ruleset renders identically as a two-column zine in both. Keep BOTH renderings
(plain + zine) working, and add the plain form to `tex2md.py` for any new such
macro. Vendored OFL fonts (Crimson Text, Mystery Quest) live in `fonts/` and load
by Path — do NOT require them installed system-wide.

## Planols (floor plans)

Each diagram = twinned assets in `assets/planols/`, one `<name>`:
`<name>.svg` (print) + `<name>.txt` (ASCII, for Markdown). `\planol{<name>}`
binds them. `make planols` converts SVG→PDF with `rsvg-convert` (no inkscape).
The 4 names: `cuina-zenital`, `cuina-tall-lateral`, `aiguera-zenital`,
`calaix-zenital`. Character sheets (Annex B) are the `fitxa` verbatim env instead
— monospace ASCII in every output.

## Make targets

`make help` lists them. `make <book>` builds a PDF; `make all` builds all three;
`make md` / `make odf` derive Markdown / ODF for every book; `make test` runs
pytest; `make planols` converts the SVGs; `make clean` / `realclean`.

## Tools

- `tools/tex2md.py` — LaTeX → Markdown converter (then pandoc → ODF). A directed
  parser of the CONTROLLED macro vocabulary, not general LaTeX. `--all` /
  `--format {md,odf}`. Add a rule here when you add a content macro.
- **Fidelity check.** Compare the generated `build/<book>.md` against the
  original `~/src/remenuts/El_Far_de_la_Cuina_v12.md` at word level (strip
  markup, collapse whitespace). ~0.999 similarity; residual diffs are intended
  (version number, reglament list formatting). This is the safety net for the
  port — use it after any content or converter change.

## Interaction

Ask questions ONE at a time, in plain prose (the user dislikes the structured
question picker). Give room to clarify before the next question.
