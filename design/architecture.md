# Arquitectura — línia de llibres Remenuts

Document de disseny permanent: què és aquest sistema i per què. Per a l'estat
d'execució (què queda per fer) mira el pla a `~/src/plans/`.

## Objectiu

Un sol codi font **LaTeX** com a única font de veritat, que deriva tres
sortides des del mateix contingut:

1. **PDF** de qualitat d'impressió (LuaLaTeX), fidel a la maqueta original.
2. **Markdown** amb els diagrames en **art ASCII**.
3. **ODF** (`.odt`), via pandoc a partir del Markdown generat.

El model inverteix el pipeline anterior (Markdown → HTML → wkhtmltopdf): ara
LaTeX és l'origen i Markdown/ODF en són derivats. Inspirat en `~/src/beb`.

## Multi-document i variants

Tres objectius de compilació que comparteixen `content/shared/`:

| Llibre | Màster | Contingut |
|---|---|---|
| `far-complet` | `books/far-complet.tex` | L'aventura sencera + reglament (Annex D, en edició «zine» de dues columnes). |
| `far-compacte` | `books/far-compacte.tex` | «Per qui ja sap jugar»: sense ajudes al director novell, sense Annex A ni Annex D. |
| `remenuts-minuscul` | `books/remenuts-minuscul.tex` | El reglament sol, en edició «zine» de dues columnes (recrea la maqueta original). Només PDF. |

**Variants = contingut condicional.** L'exclusió de seccions senceres es fa al
màster (la llista de `\input` del compacte és més curta). Les ajudes al director
*incrustades* dins d'una secció que sí es manté s'embolcallen amb `\anovell{…}`
(en línia) o l'entorn `ajudanovell` (bloc), que desapareixen amb l'opció de
classe `[compacte]`.

## Estructura del repositori

```
cls/        remenuts.cls · remenuts-tokens.tex · remenuts-callouts.sty · remenuts-planol.sty
books/      un màster per llibre (títol, peu, i la seqüència de \input)
content/
  far/      fragments de l'aventura, un per secció, en ordre de lectura (NN-slug.tex)
  shared/reglament/   el reglament (font única del minúscul i de l'Annex D)
assets/planols/       els 4 diagrames, agermanats: <nom>.svg + <nom>.txt
tools/      tex2md.py — el convertidor LaTeX → Markdown/ODF
tests/      proves pytest del convertidor
build/      sortides (git-ignored)
```

## Els plànols: agermanament SVG ↔ ASCII

Cada diagrama de planta és una figura amb **dos actius agermanats** per un mateix
`<nom>` a `assets/planols/`:

- `<nom>.svg` — vector dibuixat a mà → **representació d'impressió**.
- `<nom>.txt` — l'art ASCII original → **representació Markdown**.

La macro `\planol{<nom>}` els lliga:

- **PDF**: el build pre-converteix cada SVG a `build/planols/<nom>.pdf` amb
  `rsvg-convert` (sense necessitar inkscape) i `\planol` l'inclou centrat.
- **Markdown**: `tex2md.py` emet el bloc ``` amb `<nom>.txt`.

Els 4 noms: `cuina-zenital`, `cuina-tall-lateral`, `aiguera-zenital`,
`calaix-zenital`. Les **fitxes de personatge** (Annex B) són diferents: art ASCII
que es manté en monoespai a *totes* les sortides (entorn `fitxa`, verbatim).

## Requadres (callouts)

Quatre entorns `tcolorbox`, tots convertibles a blockquote de Markdown. En
imprès es distingeixen pel color de la caixa i per un emoji a la cantonada
superior dreta (no hi ha etiqueta de text); als derivats l'etiqueta viatja com a
text (l'emoji no té equivalent en Markdown):

- **`veualta[N]`** — llegir en veu alta: caixa **blava**, marcada amb 💬 i el
  número encerclat del quadre. (A la maqueta original sortien crema per un bug de
  CSS; aquí es recupera el blau previst, que distingeix llegir-en-veu-alta de
  consell.)
- **`veualtamini[N]`** — la mateixa caixa compactada (cos petit, marges justs),
  per reimprimir tots els quadres a dues columnes a l'Annex C.
- **`apuntador`** — consell al director: caixa **teal**, marcada amb 💡.
- **`cita`** — cita/diàleg sense marcador: caixa **verda**, com un blockquote
  normal.

## L'edició «zine» del reglament (una font, dues renderitzacions)

Recreació de la maqueta original de Google Docs (dues columnes, **Crimson Text**
+ **Mystery Quest** en blau, graelles). El reglament és partit en dos fragments
(`content/shared/reglament/regles.tex` prosa + `taules.tex` graelles;
`reglament.tex` els inclou tots dos) i les dades de Trets/Equipament/Feristeles
usen **macros semàntiques** (`\equipgrup`, `\eq`, `feristela`, `graella{N}`,
`exemple`) definides a `cls/remenuts-reglament.sty`. Cada macro té dues sortides,
triades pel flag `\ifrmntminuscul`:

- **pla** (per defecte) — prosa/llista, l'aspecte del manual;
- **zine** (`\ifrmntminuscul` a cert) — graelles multicolumna.

La presentació «zine» viu a `cls/remenuts-zine.sty`: `\rmntzinemode` activa les
graelles, el cos més dens, el blau a `\emph`, les capçaleres centrades en Mystery
Quest i la caixa d'Exemple. Es fa servir en dos llocs amb el **mateix** aspecte:
`remenuts-minuscul.cls` el crida a nivell de classe (el reglament sol, en PDF), i
l'Annex D de `far-complet` el crida dins d'un grup (perquè només afecti l'annex,
en dues columnes). El convertidor `tex2md.py` sempre emet la forma plana, de
manera que Markdown/ODF no depenen d'aquesta edició. Les fonts OFL viuen a
`fonts/` (Crimson Text, Mystery Quest, Noto Sans Symbols, Noto Emoji); XCharter i
DejaVu Sans Mono venen amb TeX.

## Cadena de build i tipografia

- Motor **LuaLaTeX** + `latexmk` (`latexmkrc`; sortides a `build/`, `cls/` i
  `content/` a `TEXINPUTS`). Font **XCharter** (clon de Charter) al cos i les
  capçaleres; **DejaVu Sans Mono** per l'ASCII. Els knobs (colors, mides, filets)
  viuen a `cls/remenuts-tokens.tex` — canvia la maqueta AQUÍ.
- Els números en cercle (①…) i els emoji (💬 🕐) de les referències creuades es
  mantenen literals a la font (per a la derivació Markdown); el renderitzat d'impressió els
  resol amb un *fallback* (`newunicodechar`) sobre fonts OFL Noto vendoritzades a
  `fonts/`: cercles via **Noto Sans Symbols**, emoji via la **Noto Emoji** monocroma.
  Cap font de sistema hi intervé.

## El convertidor

`tex2md.py` és un parser dirigit del vocabulari-macro **controlat** (no LaTeX
general): llegeix un màster, en segueix la llista de `\input` en ordre i emet
Markdown; després pandoc en fa l'ODF. Com que controlem el joc de macros, un
parser amb concordança de claus n'hi ha prou.

Durant el port inicial, el Markdown generat es comparava paraula a paraula amb
l'export v12 per detectar regressions (va servir per corregir requadres mal
classificats). Ara que el LaTeX és l'única font de veritat, aquesta comprovació
ja no s'aplica: la garantia són els tests unitaris del convertidor
(`tests/test_tex2md.py`, `make test`).
