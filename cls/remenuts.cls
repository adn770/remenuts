% remenuts.cls — document class for the Remenuts book line.
%
% Single LaTeX source of truth (inspired by BeB). Builds the print PDF with
% LuaLaTeX; the Markdown/ODF derivations are produced by tools/tex2md.py from
% the same content fragments. Visual target: the original wkhtmltopdf sample
% (Charter body, cream/blue callouts, hand-drawn SVG planols).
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
\setmainfont{XCharter}[
  Numbers      = OldStyle,
  Ligatures    = TeX,
]
% DejaVu Sans Mono for the ASCII art / character sheets; the widest planol is
% 94 columns, so the fitxa environment scales to fit the text block.
\setmonofont{DejaVu Sans Mono}[Scale=MatchLowercase]

% Glyph fallbacks: XCharter lacks the circled cue-numbers and the decorative
% emoji used in the "La nit condensada" cross-references. The source keeps the
% literal characters (so Markdown/ODF round-trip them); here we only fix PRINT
% rendering — circled numbers borrow DejaVu Sans, the emoji are dropped.
\RequirePackage{newunicodechar}
\newfontfamily\rmntsymbols{DejaVu Sans}
\newunicodechar{①}{{\rmntsymbols ①}}\newunicodechar{②}{{\rmntsymbols ②}}
\newunicodechar{③}{{\rmntsymbols ③}}\newunicodechar{④}{{\rmntsymbols ④}}
\newunicodechar{⑤}{{\rmntsymbols ⑤}}\newunicodechar{⑥}{{\rmntsymbols ⑥}}
\newunicodechar{⑦}{{\rmntsymbols ⑦}}\newunicodechar{⑧}{{\rmntsymbols ⑧}}
\newunicodechar{⑨}{{\rmntsymbols ⑨}}\newunicodechar{⑩}{{\rmntsymbols ⑩}}
\newunicodechar{⑪}{{\rmntsymbols ⑪}}\newunicodechar{⑫}{{\rmntsymbols ⑫}}
\newunicodechar{💬}{}\newunicodechar{🕐}{}

% --- Colours, geometry, structure ------------------------------------------
\RequirePackage{xcolor}
\input{remenuts-tokens.tex}
\RequirePackage[a4paper,top=18mm,bottom=16mm,left=17mm,right=17mm]{geometry}
\RequirePackage{graphicx}
\RequirePackage{needspace}
\RequirePackage{enumitem}
\setlist{nosep,leftmargin=6mm,topsep=2pt}
% d66 trait table (Trets característics): the two-digit code is the item label.
\newlist{trets}{description}{1}
\setlist[trets]{font=\normalfont, style=sameline, labelsep=1.5mm,
  leftmargin=7mm, itemsep=1.2pt, topsep=2pt}
\RequirePackage{booktabs}
\RequirePackage{array}

% --- Verbatim ASCII blocks (character sheets = the fitxa environment) -------
% Kept as monospace in every output (PDF + Markdown + ODF). DejaVu Sans Mono
% carries the box-drawing glyphs (─ │ □). The 4 planols do NOT use this — they
% become \planol{...} (SVG in print, ASCII in Markdown).
\RequirePackage{fancyvrb}
\DefineVerbatimEnvironment{fitxa}{Verbatim}{%
  fontsize=\footnotesize, frame=single,
  rulecolor=\color{rmntMonoVora}, framesep=3mm, samepage=true}

% --- Base body: 10.5/15.75, Charter, ragged-ish justified ------------------
\renewcommand{\normalsize}{\fontsize{\rmntBodySize}{\rmntBodyLeading}\selectfont}
\AtBeginDocument{\normalsize\color{rmntInk}}
\setlength{\parindent}{0pt}
\setlength{\parskip}{2.4mm plus 0.4mm minus 0.4mm}

% --- Section formatting (titlesec): h2 rule, sizes, keep-with-next ----------
\RequirePackage{titlesec}
% h2 = \section : 13pt bold, thin grey rule above, bound to following text.
\titleformat{\section}
  {\normalfont\bfseries\fontsize{\rmntHiiSize}{\rmntHiiSize}\selectfont}
  {}{0pt}
  {\textcolor{rmntFiletH2}{\titlerule[\rmntHiiRule]}\vspace{2mm}\\}
\titlespacing*{\section}{0pt}{7mm}{2.4mm}
% h3 = \subsection : 11pt bold.
\titleformat{\subsection}
  {\normalfont\bfseries\fontsize{\rmntHiiiSize}{\rmntHiiiSize}\selectfont}
  {}{0pt}{}
\titlespacing*{\subsection}{0pt}{4.5mm}{1.8mm}
% h4 = \subsubsection : body-size bold run-in feel, small space.
\titleformat{\subsubsection}
  {\normalfont\bfseries\normalsize}{}{0pt}{}
\titlespacing*{\subsubsection}{0pt}{3.5mm}{1.4mm}
% Keep headings with the content that follows.
\RequirePackage[document]{ragged2e}

% --- Big-section variant: start on a fresh page ----------------------------
% Semantic marker for the sections the sample opens on a new page (El problema,
% La cuina, each Escena, the Annexos). Flattens to a plain h2 in Markdown.
\newcommand{\secciogran}[1]{\clearpage\section{#1}}

% --- Document title block ---------------------------------------------------
% \rmnttitle{Main title}{subtitle line}
\newcommand{\rmnttitle}[2]{%
  {\fontsize{\rmntTitleSize}{\rmntTitleLeading}\selectfont\bfseries
   \addfontfeatures{LetterSpace=-1.0}#1\par}%
  \vspace{2mm}%
  {\fontsize{\rmntSubtitleSize}{\rmntSubtitleSize}\selectfont
   \color{rmntSubtitol}#2\par}%
  \vspace{3mm}%
  {\color{rmntInk}\rule{\linewidth}{\rmntTitleRule}}\par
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
% (emphasis uses plain \emph / \textbf so pandoc-style conversion is trivial)

% --- Load the callout boxes and the planol figure macro --------------------
\RequirePackage{remenuts-callouts}
\RequirePackage{remenuts-planol}
\RequirePackage{remenuts-reglament}

% --- Running footer: "<book>  ·  <version>"  left, page number right --------
\RequirePackage{fancyhdr}
\pagestyle{fancy}
\fancyhf{}
\renewcommand{\headrulewidth}{0pt}
\newcommand{\rmntpeu}[1]{\fancyfoot[L]{\footnotesize\color{rmntSubtitol}#1}%
  \fancyfoot[R]{\footnotesize\color{rmntSubtitol}\thepage}}
