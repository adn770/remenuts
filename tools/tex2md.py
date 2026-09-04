#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tex2md — the LaTeX frontend: parse the Remenuts books into the document model.

The Remenuts books are authored ONCE as semantic LaTeX (content/*.tex, assembled
by books/<name>.tex). This module reads a book master, follows its \\input list
in order, and parses the CONTROLLED macro vocabulary into the format-agnostic
model in tools/docmodel. Renderers (Markdown here, DOCX/ODF alongside) walk that
model; there is no format-specific logic in the parse.

    \\section / \\secciogran      -> Heading(2)
    \\subsection / \\subsubsection-> Heading(3) / Heading(4)
    \\reglaseccio                -> Heading(2|3) per master binding
    \\textbf / \\term             -> Bold ; \\emph / \\textit -> Italic
    \\pnj{x}                     -> Styled("PNJ", x)
    veualta[N] / apuntador / cita-> Callout
    \\planol{name}               -> Planol(name)
    fitxa / stats / vitals / tret-> character-sheet paragraphs and lists
    itemize / enumerate / trets  -> ListBlock ; tabular -> Table

The compact edition drops whole fragments at the MASTER level (its \\input list
is shorter); inline \\anovell / ajudanovell are honoured here from the class
option. The name tex2md is kept for continuity; it is now a frontend, and
convert_book() renders the model to Markdown for the plain md/odf outputs.

Usage:
    tex2md.py books/far-complet.tex --format md   [-o build/far-complet.md]
    tex2md.py --all --format md|odf
"""

import argparse
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)  # so `tools.docmodel` resolves when run as a script

from tools.docmodel import (
    Text, Bold, Italic, Styled, LineBreak,
    Heading, Paragraph, ListItem, ListBlock, Table, Callout, Planol, Fitxa,
    ColumnBreak, ParSkip, ZineMode, ColumnSection, Columns, Document,
)
from tools.docmodel.render_md import render_document

BOOKS = ["far-complet", "far-compacte"]


# --------------------------------------------------------------- inline ----
def _group(s, i):
    """s[i] == '{'; return (inner, index just past the matching '}')."""
    assert s[i] == "{"
    depth, j = 0, i
    while j < len(s):
        if s[j] == "{":
            depth += 1
        elif s[j] == "}":
            depth -= 1
            if depth == 0:
                return s[i + 1 : j], j + 1
        j += 1
    return s[i + 1 :], len(s)  # unbalanced: best effort


_SIMPLE = {
    r"\&": "&", r"\%": "%", r"\#": "#", r"\_": "_", r"\$": "$",
    r"\textasciitilde": "~", r"\textasciicircum": "^",
    r"\ldots": "…", r"\dots": "…", r"\,": " ", r"\ ": " ",
    r"\bigskip": "", r"\medskip": "", r"\smallskip": "",
    r"\textperiodcentered": "·", r"\nopagebreak": "", r"\reglacolbreak": "",
}


def parse_inline(s):
    """Parse inline LaTeX markup into a list of model runs."""
    runs, buf, i = [], [], 0

    def flush():
        if buf:
            runs.append(Text("".join(buf)))
            buf.clear()

    while i < len(s):
        c = s[i]
        if c == "\\":
            m = re.match(r"\\(textbf|emph|textit|textsl|term|pnj)\b\s*", s[i:])
            if m and i + m.end() < len(s) and s[i + m.end()] == "{":
                cmd = m.group(1)
                inner, nxt = _group(s, i + m.end())
                flush()
                child = parse_inline(inner)
                if cmd in ("textbf", "term"):
                    runs.append(Bold(child))
                elif cmd == "pnj":
                    runs.append(Styled("PNJ", child))
                else:                                  # emph / textit / textsl
                    runs.append(Italic(child))
                i = nxt
                continue
            for tok, rep in _SIMPLE.items():
                if s.startswith(tok, i):
                    buf.append(rep)
                    i += len(tok)
                    break
            else:
                if s.startswith(r"\\", i):             # explicit line break
                    flush()
                    runs.append(LineBreak())
                    i += 2
                    while i < len(s) and s[i] in " \t\n":   # eat the line's indent
                        i += 1
                else:                                  # unknown control word
                    m2 = re.match(r"\\[a-zA-Z]+\s*", s[i:])
                    i += m2.end() if m2 else 1
        elif c == "~":
            buf.append(" ")
            i += 1
        elif c == "{" or c == "}":
            i += 1
        else:
            buf.append(c)
            i += 1
    flush()
    return runs


def inline(s):
    """Back-compat helper: parse inline markup and render it to Markdown."""
    from tools.docmodel.render_md import render_runs
    return render_runs(parse_inline(s))


def strip_comment(line):
    """Drop a trailing LaTeX comment (unescaped %)."""
    out, esc = [], False
    for ch in line:
        if ch == "%" and not esc:
            break
        out.append(ch)
        esc = ch == "\\" and not esc
    return "".join(out).rstrip() if out else ""


# --------------------------------------------------------------- blocks ----
_HLEVEL = {"secciogran": 2, "section": 2, "subsection": 3, "subsubsection": 4}


class Conv:
    def __init__(self, compacte=False, year="2022"):
        self.compacte = compacte
        self.year = year

    def parse_fragment(self, text, reglaseccio="##"):
        """Parse one fragment's body text into a list of model block nodes."""
        reglvl = len(reglaseccio)
        text = text.replace(r"\rmntany", self.year)
        # drop layout-only directives that carry a braced argument
        text = re.sub(r"\\needspace\*?\{[^}]*\}\s*", "", text)
        # \parskip changes are kept as ParSkip nodes (the DOCX honours them, like
        # print); every other \setlength is print-only layout and dropped
        text = re.sub(r"\\setlength\{(?!\\parskip\})[^}]*\}\{[^}]*\}\s*", "",
                      text)
        # fillers are print-only; minipage/multicols/graella are handled as
        # layout nodes in the loop below (side-by-side / multi-column grids).
        # only horizontal space, so \end{minipage}\hfill<newline> does not merge
        # onto the next \begin{minipage} line
        text = re.sub(r"\\(hfill|noindent)\b[ \t]*", "", text)
        text = re.sub(r"\\hspace\*?\{[^}]*\}\s*", "", text)
        # vertical-space fillers are print-only; on their own line they otherwise
        # became stray empty paragraphs (spurious gaps in the DOCX/Markdown)
        text = re.sub(r"\\(medskip|smallskip|bigskip)\b[ \t]*", "", text)
        text = re.sub(r"\\vspace\*?\{[^}]*\}\s*", "", text)
        # split single-line callouts (\begin{env}[n]BODY\end{env}) onto their
        # own lines so the body parses as a block (the Annex C mini-boxes)
        text = re.sub(
            r"(\\begin\{(veualta|veualtamini|apuntador|cita)\}(?:\[\d+\])?)"
            r"(.+?)(\\end\{\2\})",
            lambda m: m.group(1) + "\n" + m.group(3) + "\n" + m.group(4), text)
        lines = text.split("\n")
        out, i = [], 0
        buf = []  # accumulating paragraph lines

        def flush():
            if buf:
                para = " ".join(x.strip() for x in buf if x.strip())
                if para:
                    out.append(Paragraph(parse_inline(para)))
                buf.clear()

        while i < len(lines):
            line = strip_comment(lines[i])
            st = line.strip()

            if st == "":
                flush()
                i += 1
                continue

            # inter-paragraph spacing (Annex C tightens it, then restores it)
            mp = re.match(r"\\setlength\{\\parskip\}\{([0-9.]+)mm", st)
            if mp:
                flush()
                out.append(ParSkip(float(mp.group(1))))
                i += 1
                continue

            # sectioning
            m = re.match(r"\\(secciogran|section|subsection|subsubsection"
                         r"|reglaseccio)\*?\s*\{", st)
            if m:
                flush()
                inner, _ = _group(st, m.end() - 1)
                lvl = reglvl if m.group(1) == "reglaseccio" else _HLEVEL[m.group(1)]
                out.append(Heading(lvl, parse_inline(inner),
                                   page_break_before=m.group(1) == "secciogran"))
                i += 1
                continue

            # nested \input: follow into the referenced fragment
            mi = re.match(r"\\input\{([^}]+)\}", st)
            if mi:
                flush()
                out.extend(self.parse_fragment(
                    open(self._frag(mi.group(1)), encoding="utf-8").read(),
                    reglaseccio))
                i += 1
                continue

            # profile: inline/block novice aids
            if st.startswith(r"\begin{ajudanovell}"):
                j = self._find_end(lines, i, "ajudanovell")
                if not self.compacte:
                    out.extend(self.parse_fragment("\n".join(lines[i + 1 : j]),
                                                   reglaseccio))
                i = j + 1
                continue

            # callout environments
            env = re.match(r"\\begin\{(veualta|veualtamini|apuntador|cita)\}"
                           r"(?:\[(\d+)\])?", st)
            if env:
                flush()
                name, num = env.group(1), env.group(2)
                j = self._find_end(lines, i, name)
                blocks = self.parse_fragment("\n".join(lines[i + 1 : j]),
                                             reglaseccio)
                kind = "veualta" if name in ("veualta", "veualtamini") else name
                out.append(Callout(kind, blocks,
                                   number=int(num) if num else None,
                                   compact=name == "veualtamini"))
                i = j + 1
                continue

            # character sheet card. An optional [heading] owns a subsection.
            mf = re.match(r"\\begin\{fitxa\}(?:\[(.*?)\])?\{(.*)\}", st)
            if mf:
                flush()
                j = self._find_end(lines, i, "fitxa")
                blocks = []
                if mf.group(1):
                    blocks.append(Heading(3, parse_inline(mf.group(1))))
                blocks.extend(self._fitxa(mf.group(2), "\n".join(lines[i + 1 : j])))
                out.append(Fitxa(mf.group(2), blocks))
                i = j + 1
                continue

            # sheet section label / trait / roll reminder
            ms = re.match(r"\\fitxaseccio\{([^}]*)\}", st)
            if ms:
                flush()
                out.append(Paragraph([Bold(parse_inline(ms.group(1)))]))
                i += 1
                continue
            mt = re.match(r"\\tret\{(.*?)\}\{(.*)\}", st)
            if mt:
                flush()
                out.append(Paragraph([Text("- "), Bold(parse_inline(mt.group(1))),
                                      Text(" ")] + parse_inline(mt.group(2))))
                i += 1
                continue
            if st == r"\tirada":
                flush()
                out.append(Paragraph([Italic([Text(
                    "2d6 + característica + 1 per cada objecte, tret o aliat "
                    "que hi ajudi. 6 fàcil · 8 normal · 10 difícil · 12+ molt "
                    "difícil")])]))
                i += 1
                continue
            if st == r"\fitxabuida":
                flush()
                out.append(Fitxa("fitxa en blanc", self._fitxabuida()))
                i += 1
                continue

            # column break inside a multi-column region (zine reglament)
            if st in (r"\columnbreak", r"\reglacolbreak"):
                flush()
                out.append(ColumnBreak())
                i += 1
                continue

            # side-by-side minipages -> a Columns grid (the Annex C table pair)
            if st.startswith(r"\begin{minipage}"):
                flush()
                cells = []
                while (i < len(lines) and strip_comment(lines[i]).strip()
                       .startswith(r"\begin{minipage}")):
                    j = self._find_end(lines, i, "minipage")
                    cells.append(self.parse_fragment(
                        "\n".join(lines[i + 1 : j]), reglaseccio))
                    i = j + 1
                    while (i < len(lines)
                           and strip_comment(lines[i]).strip() == ""):
                        i += 1
                out.append(Columns(len(cells), cells))
                continue

            # multi-column region: keep it as a ColumnSection (the Annex C
            # mini-boxes); the Markdown renderer stacks it, the DOCX columns it
            mc = re.match(r"\\begin\{multicols\}\{(\d+)\}", st)
            if mc:
                flush()
                j = self._find_end(lines, i, "multicols")
                inner = self.parse_fragment("\n".join(lines[i + 1 : j]),
                                            reglaseccio)
                out.append(ColumnSection(int(mc.group(1)), inner))
                i = j + 1
                continue

            # planol
            mp = re.match(r"\\planol\{([^}]+)\}", st)
            if mp:
                flush()
                out.append(Planol(mp.group(1)))
                i += 1
                continue

            # graella{N} -> a flowing N-column section (the zine trets grid)
            mg = re.match(r"\\begin\{graella\}\{(\d+)\}", st)
            if mg:
                flush()
                j = self._find_end(lines, i, "graella")
                inner = self.parse_fragment("\n".join(lines[i + 1 : j]),
                                            reglaseccio)
                out.append(ColumnSection(int(mg.group(1)), inner, ruled=True))
                i = j + 1
                continue

            # equipament -> a 3-column grid of the equip groups
            if st.startswith(r"\begin{equipament}"):
                flush()
                j = self._find_end(lines, i, "equipament")
                out.append(self._equipament("\n".join(lines[i + 1 : j])))
                i = j + 1
                continue

            # colofo: the closing credit lines, centred (print \centering)
            if st.startswith(r"\begin{colofo}"):
                flush()
                j = self._find_end(lines, i, "colofo")
                for b in self.parse_fragment("\n".join(lines[i + 1 : j]),
                                             reglaseccio):
                    if isinstance(b, Paragraph):
                        b.align = "center"
                    out.append(b)
                i = j + 1
                continue

            # exemple -> a tinted box titled "Exemple" (the zine example box)
            if st.startswith(r"\begin{exemple}"):
                flush()
                j = self._find_end(lines, i, "exemple")
                body = self.parse_fragment("\n".join(lines[i + 1 : j]),
                                           reglaseccio)
                out.append(Callout("exemple",
                                   [Paragraph([Bold([Text("Exemple")])])] + body))
                i = j + 1
                continue

            # feristeles: one creature per line, flowing in 5 columns (zine)
            if st.startswith(r"\begin{feristeles}"):
                flush()
                j = self._find_end(lines, i, "feristeles")
                inner = "\n".join(lines[i + 1 : j])
                ent = re.findall(r"\\feristela\{([^}]*)\}\{([^}]*)\}", inner)
                # name in the body, the Dnn difficulty as a blue display run
                cells = [Paragraph(parse_inline(a) + [Text(" "),
                         Styled("display", parse_inline(b))]) for a, b in ent]
                out.append(ColumnSection(5, cells, ruled=True))
                i = j + 1
                continue

            # equipament group: **N · Títol:** 1 a · 2 b · … .
            if st.startswith(r"\equipgrup"):
                flush()
                grup, end = self._accumulate(lines, i)
                out.append(self._equipgrup(grup))
                i = end + 1
                continue

            # lists
            if re.match(r"\\begin\{(itemize|enumerate|trets|equipfitxa)\}", st):
                flush()
                envn = re.match(r"\\begin\{(\w+)\}", st).group(1)
                j = self._find_end(lines, i, envn)
                out.append(self._list("\n".join(lines[i + 1 : j]), envn))
                i = j + 1
                continue

            # tabular
            if re.search(r"\\begin\{tabular\}", st):
                flush()
                j = self._find_end(lines, i, "tabular")
                tbl = self._table("\n".join(lines[i : j + 1]))
                if tbl is not None:
                    out.append(tbl)
                i = j + 1
                continue

            # stray grouping braces (from \let\reglaseccio ... \input groups)
            if st in ("{", "}"):
                i += 1
                continue

            buf.append(line)
            i += 1

        flush()
        return out

    # keep the historical name: parse then render to Markdown blocks
    def convert_fragment(self, text, reglaseccio="##"):
        from tools.docmodel.render_md import render_blocks
        return render_blocks(self.parse_fragment(text, reglaseccio))

    def _frag(self, rel):
        frag = os.path.join(ROOT, "content", rel + ".tex")
        return frag if os.path.exists(frag) else os.path.join(ROOT, rel + ".tex")

    def _accumulate(self, lines, i):
        """Join lines from i until braces balance (one full macro call)."""
        text, k = lines[i], i
        while text.count("{") != text.count("}") and k + 1 < len(lines):
            k += 1
            text += "\n" + lines[k]
        return text, k

    def _equipgrup(self, text):
        p = text.index("{")
        num, p = _group(text, p)
        titol, p = _group(text, text.index("{", p))
        body, _ = _group(text, text.index("{", p))
        items, pos = [], 0
        while True:
            m = re.search(r"\\eq\{", body[pos:])
            if not m:
                break
            item, pos = _group(body, pos + m.end() - 1)
            items.append(parse_inline(item.strip()))
        joined = []
        for n, it in enumerate(items, 1):
            if n > 1:
                joined.append(Text(" · "))
            joined.append(Text(f"{n} "))
            joined.extend(it)
        head = Bold(parse_inline(num) + [Text(" · ")] + parse_inline(titol)
                    + [Text(":")])
        return Paragraph([head, Text(" ")] + joined + [Text(".")])

    def _equipament(self, text):
        """The equip groups as a 3-column grid: each cell is a title plus a
        numbered list of its items."""
        cells, pos = [], 0
        while True:
            m = re.search(r"\\equipgrup\s*\{", text[pos:])
            if not m:
                break
            p = pos + m.end() - 1
            num, p = _group(text, p)
            titol, p = _group(text, text.index("{", p))
            body, pos = _group(text, text.index("{", p))
            items, bp = [], 0
            while True:
                me = re.search(r"\\eq\{", body[bp:])
                if not me:
                    break
                item, bp = _group(body, bp + me.end() - 1)
                items.append(ListItem([Paragraph(parse_inline(item.strip()))]))
            title = Paragraph([Styled("display", parse_inline(num)
                                      + [Text(" · ")] + parse_inline(titol))])
            cells.append([title, ListBlock(True, items)])
        return Columns(3, cells, row_rule=True)   # rule between the two rows

    def _fitxa(self, name, inner):
        out = [Paragraph([Bold(parse_inline(name))])]
        st = re.search(r"\\stats\{(.*?)\}\{(.*?)\}\{(.*?)\}", inner)
        vt = re.search(r"\\vitals\{(.*?)\}\{(.*?)\}\{(.*?)\}", inner)
        stat = []
        if st:
            stat += ["Força " + st.group(1), "Seny " + st.group(2),
                     "Enginy " + st.group(3)]
        if vt:
            stat += ["Punts de vida " + vt.group(1), "Capacitat " + vt.group(2),
                     "Nivell " + vt.group(3)]
        if stat:
            out.append(Paragraph([Text(" · ".join(stat))]))
        # the rest (fitxaseccio / tret / equipfitxa / tirada) in source order
        body = re.sub(r"\\(stats|vitals)\{.*?\}\{.*?\}\{.*?\}\s*", "", inner)
        out.extend(self.parse_fragment(body))
        return out

    def _fitxabuida(self):
        return [
            Paragraph([Bold([Text("Fitxa en blanc")])]),
            Paragraph([Text("Nom: …")]),
            Paragraph([Text("Força … · Seny … · Enginy … · Punts de vida 10 · "
                            "Capacitat 8 · Nivell 0")]),
            Paragraph([Bold([Text("Tret característic:")]), Text(" …")]),
            Paragraph([Bold([Text("Equipament:")]),
                       Text(" 1. … · 2. … · 3. …")]),
            Paragraph([Italic([Text(
                "2d6 + característica + 1 per cada objecte, tret o aliat que "
                "hi ajudi. 6 fàcil · 8 normal · 10 difícil · 12+ molt difícil")])]),
            Paragraph([Italic([Text(
                "Reparteix 3 punts entre Força, Seny i Enginy. Tria un tret "
                "característic. Tria o inventa tres objectes.")])]),
        ]

    def _find_end(self, lines, i, env):
        depth = 0
        for j in range(i, len(lines)):
            if re.search(r"\\begin\{" + env + r"\}", lines[j]):
                depth += 1
            if re.search(r"\\end\{" + env + r"\}", lines[j]):
                depth -= 1
                if depth == 0:
                    return j
        return len(lines) - 1

    def _list(self, text, env):
        """Parse one list body into a ListBlock, recursing into nested lists."""
        ordered = env in ("enumerate", "equipfitxa")
        lines = text.split("\n")
        items, i = [], 0
        while i < len(lines):
            mi = re.match(r"\\item(?:\[([^\]]*)\])?\s*(.*)", lines[i].strip())
            if not mi:
                i += 1
                continue
            lbl, rest = mi.group(1), mi.group(2)
            parts = [rest] if rest else []
            nested = []
            i += 1
            while i < len(lines):
                s2 = lines[i].strip()
                if re.match(r"\\item\b", s2):
                    break
                mb = re.match(r"\\begin\{(itemize|enumerate|trets)\}", s2)
                if mb:
                    j = self._find_end(lines, i, mb.group(1))
                    nested.append(self._list("\n".join(lines[i + 1 : j]),
                                             mb.group(1)))
                    i = j + 1
                    continue
                parts.append(s2)
                i += 1
            body = Paragraph(parse_inline(" ".join(p for p in parts if p)))
            label = lbl if env == "trets" else None
            items.append(ListItem([body] + nested, label=label))
        return ListBlock(ordered, items)

    def _table(self, text):
        m = re.search(r"\\begin\{tabular\}\s*", text)
        # the column preamble is a balanced { ... } group (contains p{..} etc.)
        preamble, after = _group(text, text.index("{", m.end() - 1))
        body = text[after : text.index(r"\end{tabular}")]
        body = re.sub(r"\\(top|mid|bottom)rule", "", body)
        rows = []
        for chunk in body.split(r"\\"):
            chunk = chunk.strip()
            if not chunk:
                continue
            rows.append([parse_inline(c.strip()) for c in chunk.split("&")])
        return Table(rows, self._colwidths(preamble)) if rows else None

    def _colwidths(self, preamble):
        """Column widths as fractions of the text width, from p/L/R{X\\linewidth}
        specs; l/c/r columns are None (share the remainder)."""
        spec = re.sub(r"@\{[^}]*\}", "", preamble)
        widths = []
        for _letter, brace in re.findall(r"([A-Za-z])(\{[^}]*\})?", spec):
            frac = re.search(r"([0-9.]+)\\linewidth", brace) if brace else None
            widths.append(float(frac.group(1)) if frac else None)
        return widths


# --------------------------------------------------------------- master ----
def read_master(path):
    """Return (compacte, title, subtitle, directives, year) from a book master.

    directives is an ordered list of ('input', relpath, reglaseccio) or
    ('section', level, title) or ('para', text)."""
    text = open(path, encoding="utf-8").read()
    compacte = bool(re.search(r"\\documentclass\[[^]]*\bcompacte\b[^]]*\]", text))
    my = re.search(r"\\renewcommand\{\\rmntany\}\{(\d+)\}", text)
    year = my.group(1) if my else "2022"
    mp = re.search(r"\\rmntpeu\{(.*?)\}", text)
    peu = re.sub(r"\s+", " ", mp.group(1)).strip() if mp else ""
    title = subtitle = ""
    mt = re.search(r"\\rmnttitle\{", text)
    if mt:
        title, nxt = _group(text, mt.end() - 1)
        m2 = re.match(r"%?\s*\{", text[nxt:])
        if m2:
            subtitle, _ = _group(text, nxt + m2.end() - 1)

    body = text[text.find(r"\begin{document}"):]
    directives, reglvl, zine_reglvl, cols = [], "##", None, None
    for raw in body.split("\n"):
        st = strip_comment(raw).strip()
        # \rmntzinemode (Annex D) nests the shared ruleset one level deeper for
        # every input that follows, until end of document; \let is the older
        # per-input binding kept for completeness.
        if r"\rmntzinemode" in st:
            zine_reglvl = "###"
        if r"\let\reglaseccio\subsection" in st:
            reglvl = "###"
        # a master-level \begin{multicols}{N} wraps the inputs that follow (the
        # zine reglament); remember it so those inputs become a ColumnSection
        mcb = re.search(r"\\begin\{multicols\}\{(\d+)\}", st)
        if mcb:
            cols = int(mcb.group(1))
        mi = re.search(r"\\input\{([^}]+)\}", st)
        if mi:
            directives.append(("input", mi.group(1), zine_reglvl or reglvl, cols))
            reglvl = "##"  # binding applies only to the grouped input
        ms = re.match(r"\\(secciogran|section)\{", st)
        if ms and r"\rmnttitle" not in st:
            inner, _ = _group(st, ms.end() - 1)
            directives.append(("section", 2, inner, ms.group(1) == "secciogran"))
        me = re.match(r"\\emph\{", st)
        if me:
            directives.append(("para", st, None, None))
        if r"\end{multicols}" in st:
            cols = None
    return compacte, title, subtitle, directives, year, peu


def book_document(master_path):
    """Parse a whole book master into a Document (the shared model)."""
    compacte, title, subtitle, directives, year, peu = read_master(master_path)
    conv = Conv(compacte=compacte, year=year)
    blocks = []
    if title:
        blocks.append(Heading(1, parse_inline(title)))
    if subtitle:
        blocks.append(Paragraph(parse_inline(subtitle)))
    in_zine = False
    for kind, a, b, c in directives:
        # the shared ruleset inputs carry the zine reglaseccio level ("###"); wrap
        # them so the DOCX renders them dense, like \rmntzinemode in print. Close
        # the region as soon as a non-ruleset directive follows (e.g. the trailing
        # "Aventura per a Remenuts" credit, which is plain black left-aligned).
        is_zine_input = kind == "input" and b == "###"
        if is_zine_input and not in_zine:
            blocks.append(ZineMode(True))
            in_zine = True
        elif in_zine and not is_zine_input:
            blocks.append(ZineMode(False))
            in_zine = False
        if kind == "input":
            text = open(conv._frag(a), encoding="utf-8").read()
            nodes = conv.parse_fragment(text, reglaseccio=b)
            blocks.append(ColumnSection(c, nodes)) if c else blocks.extend(nodes)
        elif kind == "section":                          # a = level, c = new page
            blocks.append(Heading(a, parse_inline(b), page_break_before=c))
        elif kind == "para":
            blocks.append(Paragraph(parse_inline(a)))
    if in_zine:
        blocks.append(ZineMode(False))
    return Document(blocks, footer=peu)


def convert_book(master_path):
    """Render a whole book to plain Markdown (for the md/odf outputs)."""
    return render_document(book_document(master_path))


# ------------------------------------------------------------------ cli ----
def main():
    ap = argparse.ArgumentParser(description="Derive Markdown/ODF from LaTeX.")
    ap.add_argument("master", nargs="?", help="books/<name>.tex")
    ap.add_argument("--all", action="store_true", help="every book")
    ap.add_argument("--format", choices=["md", "odf", "docx"], default="md")
    ap.add_argument("-o", "--out", help="output path (single book)")
    args = ap.parse_args()

    targets = ([os.path.join(ROOT, "books", b + ".tex") for b in BOOKS]
               if args.all else [args.master])
    outdir = os.path.join(ROOT, "build")
    os.makedirs(outdir, exist_ok=True)

    for master in targets:
        name = os.path.splitext(os.path.basename(master))[0]

        if args.format == "docx":
            from tools.docmodel.render_docx import render_docx
            out = args.out if (args.out and not args.all) else \
                os.path.join(outdir, name + ".docx")
            render_docx(book_document(master), out)
            print("wrote", out)
            continue

        md = convert_book(master)
        md_path = (args.out if (args.out and not args.all and args.format == "md")
                   else os.path.join(outdir, name + ".md"))
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(md)

        if args.format == "odf":
            odt = args.out if (args.out and not args.all) else \
                os.path.join(outdir, name + ".odt")
            subprocess.run(["pandoc", "-f", "markdown", "-t", "odt",
                            "-o", odt, md_path], check=True)
            print("wrote", odt)
        else:
            print("wrote", md_path)


if __name__ == "__main__":
    main()
