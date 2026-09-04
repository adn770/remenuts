% remenuts.cls — document class for the Remenuts book line.
%
% Single LaTeX source of truth (inspired by BeB). Builds the print PDF with
% LuaLaTeX; the Markdown/ODF derivations are produced by tools/tex2md.py from
% the same content fragments. Look: Crimson Text body + Mystery Quest blue
% display headings (shared with remenuts-minuscul), blue/teal/green callouts
% marked by corner emoji, hand-drawn SVG planols.
%
% Class options:
%   compacte   — build the "for players who already know the game" variant:
%                whole sections are dropped by the book master, and inline
%                novice aids wrapped in \ajudanovell / the ajudanovell env
%                vanish. Default (no option) is the full book.
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{remenuts}[2026/09/03 Remenuts book class]

\newif\ifcompacte
\DeclareOption{compacte}{\compactetrue}
\DeclareOption*{\PassOptionsToClass{\CurrentOption}{article}}
\ProcessOptions\relax

\LoadClass[10pt,a4paper]{article}

% --- Engine-native Unicode + fonts -----------------------------------------
\RequirePackage{fontspec}
\RequirePackage{microtype}
% Crimson Text body + Mystery Quest display headings (blue), sharing the look of
% the remenuts-minuscul zine edition. OFL fonts vendored in fonts/.
\setmainfont{CrimsonText}[
  Path = fonts/crimson-text/, Extension = .ttf,
  UprightFont = *-Regular, BoldFont = *-Bold,
  ItalicFont = *-Italic, BoldItalicFont = *-BoldItalic ]
% DejaVu Sans Mono for the ASCII art / character sheets; the widest planol is
% 94 columns, so the fitxa environment scales to fit the text block.
\setmonofont{DejaVu Sans Mono}[Scale=MatchLowercase]
% Mystery Quest, the display face for the title and section headings. Defined
% here (before remenuts-reglament) so its \providecommand skips.
% Mystery Quest ships only a Regular; map bold/italic to it so emphasis inside a
% heading (e.g. Annex B's "(personatge del narrador)") renders without warnings.
\newfontfamily\rmntdisplayfont{MysteryQuest}[
  Path = fonts/mystery-quest/, Extension = .ttf, UprightFont = *-Regular,
  BoldFont = *-Regular, ItalicFont = *-Regular, BoldItalicFont = *-Regular ]

% Glyph fallbacks: XCharter lacks the circled cue-numbers and the decorative
% emoji used in the "La nit condensada" cross-references. The source keeps the
% literal characters (so Markdown/ODF carry them); here we only fix PRINT
% rendering. Both fallback faces are vendored OFL Noto fonts (fonts/), so the
% build needs nothing installed system-wide: circled numbers borrow Noto Sans
% Symbols, the emoji use the monochrome Noto Emoji.
\RequirePackage{newunicodechar}
\newfontfamily\rmntsymbols{NotoSansSymbols}[
  Path = fonts/noto-sans-symbols/, Extension = .ttf, UprightFont = *-Regular ]
\newfontfamily\rmntemoji{NotoEmoji}[
  Path = fonts/noto-emoji/, Extension = .ttf, UprightFont = *-Regular,
  Scale = MatchLowercase ]
\newunicodechar{①}{{\rmntsymbols ①}}\newunicodechar{②}{{\rmntsymbols ②}}
\newunicodechar{③}{{\rmntsymbols ③}}\newunicodechar{④}{{\rmntsymbols ④}}
\newunicodechar{⑤}{{\rmntsymbols ⑤}}\newunicodechar{⑥}{{\rmntsymbols ⑥}}
\newunicodechar{⑦}{{\rmntsymbols ⑦}}\newunicodechar{⑧}{{\rmntsymbols ⑧}}
\newunicodechar{⑨}{{\rmntsymbols ⑨}}\newunicodechar{⑩}{{\rmntsymbols ⑩}}
\newunicodechar{⑪}{{\rmntsymbols ⑪}}\newunicodechar{⑫}{{\rmntsymbols ⑫}}
\newunicodechar{💬}{{\rmntemoji 💬}}\newunicodechar{🕐}{{\rmntemoji 🕐}}
\newunicodechar{💡}{{\rmntemoji 💡}}

% --- Colours, geometry, structure ------------------------------------------
\RequirePackage{xcolor}
\input{remenuts-tokens.tex}
\RequirePackage[a4paper,top=18mm,bottom=16mm,left=17mm,right=17mm]{geometry}
\RequirePackage{graphicx}
\RequirePackage{needspace}
\RequirePackage{enumitem}
\setlist{nosep,leftmargin=6mm,topsep=2pt}
% List numbers/bullets in blue Mystery Quest, matching the zine edition.
\setlist[enumerate]{label=\textcolor{rmntBlau}{\rmntdisplayfont\arabic*.}}
\setlist[itemize]{label=\textcolor{rmntBlau}{\textbullet}}
% d66 trait table (Trets característics): the two-digit code is the item label.
\newlist{trets}{description}{1}
\setlist[trets]{font=\color{rmntBlau}\rmntdisplayfont, style=sameline, labelsep=1.5mm,
  leftmargin=7mm, itemsep=1.2pt, topsep=2pt}
\RequirePackage{booktabs}
\RequirePackage{array}
\RequirePackage{colortbl}   % \arrayrulecolor for the adventure's blue table rules
% Adventure tables (content/far/*.tex) echo the reglament's grid: thin blue
% rules and blue Mystery Quest headers, matching the section headings and list
% markers. The rule colour is the document default; the reglament annex sets and
% resets its own locally. \rmntth styles a table header cell.
\arrayrulecolor{rmntFiletTaula}
\setlength{\tabcolsep}{4pt}   % tighter than the 6pt default so wide p{} tables fit
% Ragged-right paragraph column: dense multi-column tables read better and avoid
% overfull lines when narrow cells can't be justified cleanly.
\newcolumntype{L}[1]{>{\raggedright\arraybackslash}p{#1}}
\newcommand{\rmntth}[1]{{\rmntdisplayfont\color{rmntBlau}#1}}

% (The pregenerated character sheets are the typeset `fitxa` card from
% remenuts-fitxa.sty, loaded further down.)

% --- Base body: 10.5/15.75, Charter, ragged-ish justified ------------------
\renewcommand{\normalsize}{\fontsize{\rmntBodySize}{\rmntBodyLeading}\selectfont}
\AtBeginDocument{\normalsize\color{rmntInk}}
\setlength{\parindent}{0pt}
\setlength{\parskip}{2.4mm plus 0.4mm minus 0.4mm}
% Forbid orphan/widow lines (a lone first/last line stranded at a page break);
% raggedbottom lets the reclaimed line leave harmless whitespace at the foot.
\raggedbottom
\clubpenalty=4000
\widowpenalty=4000
\displaywidowpenalty=4000

% --- Section formatting (titlesec): Mystery Quest blue, left-aligned ---------
\RequirePackage{titlesec}
% h2 = \section : blue display, underlined by a lighter-blue full-width rule
% sitting 3pt below the title baseline (descenders cross it; the darker letters
% read over the lighter rule). Drawn zero-width before the title so it underlays.
\titleformat{\section}
  {\rmntdisplayfont\color{rmntBlau}\fontsize{15}{17}\selectfont}
  {}{0pt}
  {\rlap{\raisebox{-3pt}{\textcolor{rmntBlauFilet}{\rule{\linewidth}{0.8pt}}}}}
\titlespacing*{\section}{0pt}{7mm}{2.4mm}
% h3 = \subsection : blue display, smaller.
% Asymmetric spacing: keep the space above, tighten the space below (~2/3) so the
% heading binds to the text that follows. The below gap floors at \parskip
% (titlesec maxes the afterskip with it), so a negative afterskip pulls it under.
\titleformat{\subsection}
  {\rmntdisplayfont\color{rmntBlau}\fontsize{12.5}{14.5}\selectfont}
  {}{0pt}{}
\titlespacing*{\subsection}{0pt}{4.5mm}{-1.5mm}
% h4 = \subsubsection : blue display, near body size. Asymmetric like h3 (space
% above kept, space below pulled under \parskip) for consistency if ever used.
\titleformat{\subsubsection}
  {\rmntdisplayfont\color{rmntBlau}\fontsize{11}{13}\selectfont}{}{0pt}{}
\titlespacing*{\subsubsection}{0pt}{3.5mm}{-1.5mm}
% Keep headings with the content that follows.
\RequirePackage[document]{ragged2e}

% Don't strand a heading near the bottom of a page: reserve a few lines after it,
% else it (and the short section it opens) moves whole to the next page. Tune the
% reserves here.
\RequirePackage{etoolbox}
\pretocmd{\section}{\needspace{4\baselineskip}}{}{}
\pretocmd{\subsection}{\needspace{4\baselineskip}}{}{}
\pretocmd{\subsubsection}{\needspace{3\baselineskip}}{}{}

% --- Big-section variant: start on a fresh page ----------------------------
% Semantic marker for the sections the sample opens on a new page (El problema,
% La cuina, each Escena, the Annexos). Flattens to a plain h2 in Markdown.
\newcommand{\secciogran}[1]{\clearpage\section{#1}}

% --- Document title block ---------------------------------------------------
% \rmnttitle{Main title}{subtitle line}
% The title is underlined like the h2 headings: a full-width rule 3pt below its
% baseline. Deep blue (\rmntBlauTitol) — the title has no descenders, so nothing
% crosses it. \smash keeps the rule out of the line box so it doesn't push the
% subtitle down. The subtitle sits below, with no separate rule.
\newcommand{\rmnttitle}[2]{%
  {\rmntdisplayfont\fontsize{\rmntTitleSize}{\rmntTitleLeading}\selectfont
   \color{rmntBlauTitol}%
   \smash{\rlap{\raisebox{-3pt}{\rule{\linewidth}{\rmntTitleRule}}}}#1\par}%
  \vspace{2.5mm}%
  {\fontsize{\rmntSubtitleSize}{\rmntSubtitleSize}\selectfont
   \color{rmntSubtitol}#2\par}%
  \vspace{7mm}%
}

% --- Profile switch: novice aids -------------------------------------------
% Inline: \anovell{...}  ·  block: \begin{ajudanovell}...\end{ajudanovell}
% Both vanish entirely in the compacte variant.
\newcommand{\anovell}[1]{\ifcompacte\else#1\fi}
\NewDocumentEnvironment{ajudanovell}{+b}{\ifcompacte\else#1\fi}{}

% --- Shared reglament heading level (context-dependent) --------------------
% The ruleset fragment (content/shared/reglament/) is a top-level chapter in the
% standalone "remenuts" book but an Annex D subsection inside "far-complet". Its
% topic headings use \reglaseccio, which each master binds to the right depth:
%   remenuts    → \let\reglaseccio\section     (default)
%   far-complet → \let\reglaseccio\subsection  (nested under the Annex D title)
\newcommand{\reglaseccio}[1]{\section{#1}}

% --- Semantic inline markup (shared by PDF + the tex2md converter) ----------
\newcommand{\terme}[1]{\textbf{#1}}   % bold lead-in / key term
% (\pnj — a blue character name — lives in remenuts-reglament.sty so both the
% adventure class and remenuts-minuscul share it. Emphasis uses plain \emph /
% \textbf so pandoc-style conversion is trivial.)

% --- Load the callout boxes and the planol figure macro --------------------
\RequirePackage{remenuts-callouts}
\RequirePackage{remenuts-planol}
\RequirePackage{remenuts-reglament}
\RequirePackage{remenuts-zine}   % \rmntzinemode + the Exemple box (Annex D)
\RequirePackage{remenuts-fitxa}

% Reserve space before a callout box so a short one doesn't strand its label at a
% page foot or split across the boundary; a box taller than the reserve still
% breaks. (etoolbox \BeforeBeginEnvironment — the boxes exist by now.)
\BeforeBeginEnvironment{veualta}{\needspace{4\baselineskip}}
\BeforeBeginEnvironment{apuntador}{\needspace{4\baselineskip}}
\BeforeBeginEnvironment{cita}{\needspace{3\baselineskip}}

% --- Running footer: "<book>  ·  <version>"  left, page number right --------
\RequirePackage{fancyhdr}
\pagestyle{fancy}
\fancyhf{}
\renewcommand{\headrulewidth}{0pt}
\newcommand{\rmntpeu}[1]{\fancyfoot[L]{\footnotesize\color{rmntSubtitol}#1}%
  \fancyfoot[R]{\footnotesize\color{rmntSubtitol}\thepage}}
