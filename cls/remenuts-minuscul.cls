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
\RequirePackage{array}
\RequirePackage{colortbl}   % \arrayrulecolor for the blue table rules
\RequirePackage{remenuts-reglament}
\rmntminuscultrue

% --- Body layout: dense, blue-accented -------------------------------------
\renewcommand{\normalsize}{\fontsize{10}{12.6}\selectfont}
\AtBeginDocument{\normalsize\color{rmntInk}}
\setlength{\parindent}{0pt}
\setlength{\parskip}{1.1mm plus 0.3mm minus 0.3mm}
\setlength{\columnsep}{5.5mm}
% Emphasis becomes blue italic — recreates the original's blue inline accents
% without marking up the shared content.
\DeclareTextFontCommand{\emph}{\itshape\color{rmntBlau}}
% List markers in blue.
\setlist{nosep,leftmargin=5.5mm,topsep=2pt}
% List numbers use the Mystery Quest display face, in blue (as the original).
\setlist[enumerate]{label=\textcolor{rmntBlau}{\rmntdisplayfont\arabic*.}}
\setlist[itemize]{label=\textcolor{rmntBlau}{\textbullet}}
% d66 trait table: two-digit code as a blue Mystery Quest label.
\newlist{trets}{description}{1}
\setlist[trets]{font=\color{rmntBlau}\rmntdisplayfont, style=sameline, labelsep=1.5mm,
  leftmargin=7mm, itemsep=1.4pt, topsep=2pt}

% --- Headings: centred Mystery Quest, blue ---------------------------------
\newcommand{\reglaseccio}[1]{%
  \par\addvspace{1.3mm}%
  {\centering\rmntdisplayfont\fontsize{13}{15}\selectfont\color{rmntBlau}#1\par}%
  \nopagebreak\vspace{0.4mm}}

% Document title (full width, before the columns): a deeper blue than the
% section headings, underlined by a full-width rule.
\newcommand{\rmnttitle}[2]{%
  {\centering\rmntdisplayfont\fontsize{27}{31}\selectfont\color{rmntBlauTitol}#1\par}%
  \ifx\relax#2\relax\else{\centering\color{rmntSubtitol}#2\par}\fi
  \vspace{1.4mm}%
  {\color{rmntBlauTitol}\rule{\linewidth}{1pt}}\par
  \vspace{2mm}}

% --- The Exemple box (blue tint) -------------------------------------------
\newtcolorbox{rmntexemplebox}{%
  breakable, enhanced,
  colback=rmntExempleFons, colframe=rmntExempleVora,
  boxrule=0.6pt, arc=1mm, boxsep=0pt,
  left=3mm, right=3mm, top=2.5mm, bottom=2.5mm,
  before skip=2mm, after skip=2mm }

\pagestyle{empty}
