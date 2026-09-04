# Remenuts — llibres

Font única en **LaTeX** dels llibres de *Remenuts*, un joc de rol minúscul de
Josep «Jep» Torra. Del mateix codi base se'n deriven tres formats: **PDF**
d'impressió, **Markdown** (amb els plànols en art ASCII) i **ODF**.

## Llibres

- **`far-complet`** — l'aventura d'iniciació *El Far de la Cuina*, sencera. Inclou
  el reglament com a Annex D, presentat en edició «zine» de dues columnes.
- **`far-compacte`** — la mateixa aventura, edició per a qui ja sap jugar (sense
  les ajudes al director novell, l'apèndix de creació de personatge ni el
  reglament afegit).
- **`remenuts-minuscul`** — el reglament sol, en edició «zine» de dues columnes
  (Crimson Text + Mystery Quest, blau), que recrea la maqueta original amb el
  mateix contingut compartit. Només PDF.

## Requisits

- **LuaLaTeX** + **latexmk** (MacTeX / TeX Live; a `/Library/TeX/texbin`).
- **rsvg-convert** (converteix els plànols SVG a PDF).
- **pandoc** (genera l'ODF a partir del Markdown).
- **python3** (el convertidor; només fa servir la biblioteca estàndard).

Les fonts (XCharter i DejaVu venen amb TeX Live; **Crimson Text** i **Mystery
Quest**, OFL, estan vendoritzades a `fonts/`), així que no cal instal·lar res.

## Compilar

```sh
make far-complet       # PDF de l'aventura sencera  → build/far-complet.pdf
make far-compacte      # PDF de l'edició compacta
make remenuts-minuscul # PDF del reglament sol, en edició zine de dues columnes
make all               # tots els PDF

make md              # Markdown de tots els llibres (plànols en ASCII)
make odf             # ODF de tots els llibres (via pandoc)

make test            # proves del convertidor
make help            # llista els objectius
```

Les sortides van a `build/`. Els plànols es converteixen automàticament de SVG a
PDF abans de compilar.

## Com editar

- El **contingut** viu a `content/` (fragments `.tex`, un per secció). El
  reglament, compartit, és a `content/shared/reglament/`.
- La **maqueta** (colors, mides, filets) es toca a `cls/remenuts-tokens.tex`, no
  escampada pel contingut.
- Els **plànols** són a `assets/planols/`: cada diagrama té un `.svg` (imprès) i
  un `.txt` (ASCII, per al Markdown) amb el mateix nom.

Per als detalls de disseny, mira `design/architecture.md`.

## Llicència

Contingut CC BY-NC-SA 4.0. *Remenuts* és de Josep «Jep» Torra (2022), inspirat
en *Shroom Goons*.
