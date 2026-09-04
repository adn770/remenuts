% remenuts-minuscul.cls — the two-column "zine" edition of the ruleset, a faithful
% recreation of the original Google Docs one-sheet: Crimson Text body, Mystery
% Quest display headings, a blue accent, and the Trets/Equipament/Feristeles
% grids. It renders the SAME shared content (content/shared/reglament/) as the
% plain remenuts book — only the presentation differs, driven by \rmntminuscultrue
% and the semantic macros in remenuts-reglament.sty.
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{remenuts-minuscul}[2026/09/03 Remenuts zine ruleset]
\LoadClass[10pt,a4paper]{article}

% --- Fonts: vendored OFL families (Crimson Text body, Mystery Quest display) --
\RequirePackage{fontspec}
\RequirePackage{microtype}
\setmainfont{CrimsonText}[
  Path = fonts/crimson-text/, Extension = .ttf,
  UprightFont = *-Regular, BoldFont = *-Bold,
  ItalicFont = *-Italic, BoldItalicFont = *-BoldItalic ]
% Mystery Quest is the display face for the title and the section headings.
% Define it BEFORE loading remenuts-reglament (whose \providecommand then skips).
\newfontfamily\rmntdisplayfont{MysteryQuest}[
  Path = fonts/mystery-quest/, Extension = .ttf, UprightFont = *-Regular,
  BoldFont = *-Regular, ItalicFont = *-Regular, BoldItalicFont = *-Regular ]

% --- Colours, geometry, structure ------------------------------------------
\RequirePackage{xcolor}
\input{remenuts-tokens.tex}
\RequirePackage[a4paper,top=12mm,bottom=12mm,left=12mm,right=12mm]{geometry}
\RequirePackage[most]{tcolorbox}
% The shared two-column zine presentation (grids on, denser body, blue emphasis,
% centred blue headings, the Exemple box).
\RequirePackage{remenuts-zine}
\rmntzinemode
\AtBeginDocument{\normalsize\color{rmntInk}}

% --- Blue lists (Mystery Quest numerals) -----------------------------------
% List markers in blue.
\setlist{nosep,leftmargin=5.5mm,topsep=2pt}
% List numbers use the Mystery Quest display face, in blue (as the original).
\setlist[enumerate]{label=\textcolor{rmntBlau}{\rmntdisplayfont\arabic*.}}
\setlist[itemize]{label=\textcolor{rmntBlau}{\textbullet}}
% d66 trait table: two-digit code as a blue Mystery Quest label.
\newlist{trets}{description}{1}
\setlist[trets]{font=\color{rmntBlau}\rmntdisplayfont, style=sameline, labelsep=1.5mm,
  leftmargin=7mm, itemsep=1.4pt, topsep=2pt}

% Headings (\reglaseccio) come from \rmntzinemode (remenuts-zine.sty).

% Document title (full width, before the columns): a deeper blue than the
% section headings, underlined by a full-width rule.
\newcommand{\rmnttitle}[2]{%
  {\centering\rmntdisplayfont\fontsize{27}{31}\selectfont\color{rmntBlauTitol}#1\par}%
  \ifx\relax#2\relax\else{\centering\color{rmntSubtitol}#2\par}\fi
  \vspace{1.4mm}%
  {\color{rmntBlauTitol}\rule{\linewidth}{1pt}}\par
  \vspace{2mm}}

% The Exemple box (rmntexemplebox) comes from remenuts-zine.sty.

\pagestyle{empty}
