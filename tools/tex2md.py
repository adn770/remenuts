#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tex2md — derive Markdown (and, via pandoc, ODF/DOCX) from the LaTeX source.

The Remenuts books are authored ONCE as semantic LaTeX (content/*.tex, assembled
by books/<name>.tex). This tool reads a book master, follows its \\input list in
order, and converts the CONTROLLED macro vocabulary to Markdown:

    \\section / \\secciogran      -> ##          (h2)
    \\subsection                 -> ###
    \\subsubsection              -> ####
    \\reglaseccio                -> ## or ###    (per master binding)
    \\textbf{x} / \\emph{x}       -> **x** / *x*
    veualta[N] / apuntador / cita-> block-quotes (labels reconstructed)
    \\planol{name}               -> fenced ASCII block from assets/planols/name.txt
    fitxa (Verbatim)            -> fenced code block (verbatim)
    itemize / enumerate / trets  -> Markdown lists
    tabular                     -> Markdown pipe table

The compact edition drops whole fragments at the MASTER level (its \\input list
is shorter); inline \\anovell / ajudanovell are honoured here from the class
option. ODF/DOCX are produced by handing the generated Markdown to pandoc.

The DOCX target (format docx, Conv(rich=True)) is a styled review document for
Google Docs: character names and callout boxes are emitted as pandoc
custom-style spans/divs that assets/reference.docx maps to the book look. The
plain md/odf output is unchanged.

Usage:
    tex2md.py books/far-complet.tex --format md   [-o build/far-complet.md]
    tex2md.py --all --format md|odf|docx
"""

import argparse
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLANOLS = os.path.join(ROOT, "assets", "planols")

BOOKS = ["far-complet", "far-compacte"]

CIRCLED = {i: chr(0x2460 + i - 1) for i in range(1, 21)}  # 1 -> ①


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


def inline(s, rich=False):
    """Convert inline LaTeX markup in a run of text to Markdown.

    With rich=True (the DOCX pipeline), \\pnj{X} becomes a pandoc custom-style
    span so the reference.docx can colour character names; otherwise it stays
    bold, keeping the plain Markdown/ODF output unchanged.
    """
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\":
            m = re.match(r"\\(textbf|emph|textit|textsl|term|pnj)\b\s*", s[i:])
            if m and i + m.end() < len(s) and s[i + m.end()] == "{":
                cmd = m.group(1)
                inner, nxt = _group(s, i + m.end())
                if cmd == "pnj" and rich:
                    out.append('[' + inline(inner, rich) + ']{custom-style="PNJ"}')
                else:
                    wrap = "**" if cmd in ("textbf", "term", "pnj") else "*"
                    out.append(wrap + inline(inner, rich) + wrap)
                i = nxt
                continue
            for tok, rep in _SIMPLE.items():
                if s.startswith(tok, i):
                    out.append(rep)
                    i += len(tok)
                    break
            else:
                if s.startswith(r"\\", i):        # explicit line break
                    out.append("  \n")
                    i += 2
                else:                              # unknown control word: drop it
                    m2 = re.match(r"\\[a-zA-Z]+\s*", s[i:])
                    i += m2.end() if m2 else 1
        elif c == "~":
            out.append(" ")
            i += 1
        elif c == "{" or c == "}":
            i += 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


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
class Conv:
    def __init__(self, compacte=False, year="2022", rich=False):
        self.compacte = compacte
        self.year = year
        self.rich = rich

    def _in(self, s):
        """inline() bound to this converter's rich flag."""
        return inline(s, self.rich)

    def planol(self, name):
        if self.rich:
            # the DOCX embeds the vector floor plan rendered to PNG (Makefile
            # rule build/planols/%.png); pandoc --resource-path=ROOT resolves it
            return "![](build/planols/%s.png)" % name
        path = os.path.join(PLANOLS, name + ".txt")
        art = open(path, encoding="utf-8").read().rstrip("\n")
        return "```\n" + art + "\n```"

    def convert_fragment(self, text, reglaseccio="##"):
        """Convert one fragment's body text to a list of Markdown blocks."""
        text = text.replace(r"\rmntany", self.year)
        # drop layout-only directives that carry a braced argument
        text = re.sub(r"\\needspace\*?\{[^}]*\}\s*", "", text)
        text = re.sub(r"\\setlength\{[^}]*\}\{[^}]*\}\s*", "", text)
        # side-by-side layout is print-only: unwrap the minipages so the tables
        # inside still convert (stacked in Markdown), and drop the fillers.
        text = re.sub(r"\\begin\{minipage\}(\[[^\]]*\])?\{[^}]*\}\s*", "", text)
        text = re.sub(r"\\end\{minipage\}", "", text)
        # the two-column annex layout is print-only: unwrap it so the inner
        # blocks still convert (stacked), with no wrapper leftovers.
        text = re.sub(r"\\begin\{multicols\}\{[^}]*\}\s*", "", text)
        text = re.sub(r"\\end\{multicols\}", "", text)
        text = re.sub(r"\\(hfill|noindent)\b\s*", "", text)
        text = re.sub(r"\\hspace\*?\{[^}]*\}\s*", "", text)
        lines = text.split("\n")
        out, i = [], 0
        buf = []  # accumulating paragraph lines

        def flush():
            if buf:
                para = " ".join(x.strip() for x in buf if x.strip())
                if para:
                    out.append(self._in(para))
                buf.clear()

        while i < len(lines):
            raw = lines[i]
            line = strip_comment(raw)
            st = line.strip()

            if st == "":
                flush()
                i += 1
                continue

            # sectioning
            m = re.match(r"\\(secciogran|section|subsection|subsubsection"
                         r"|reglaseccio)\*?\s*\{", st)
            if m:
                flush()
                inner, _ = _group(st, m.end() - 1)
                lvl = {"secciogran": "##", "section": "##", "subsection": "###",
                       "subsubsection": "####", "reglaseccio": reglaseccio}[m.group(1)]
                out.append(lvl + " " + self._in(inner))
                i += 1
                continue

            # nested \input: follow into the referenced fragment
            mi = re.match(r"\\input\{([^}]+)\}", st)
            if mi:
                flush()
                frag = os.path.join(ROOT, "content", mi.group(1) + ".tex")
                if not os.path.exists(frag):
                    frag = os.path.join(ROOT, mi.group(1) + ".tex")
                out.extend(self.convert_fragment(
                    open(frag, encoding="utf-8").read(), reglaseccio))
                i += 1
                continue

            # profile: inline/block novice aids
            if st.startswith(r"\begin{ajudanovell}"):
                j = self._find_end(lines, i, "ajudanovell")
                if not self.compacte:
                    inner = "\n".join(lines[i + 1 : j])
                    out.extend(self.convert_fragment(inner, reglaseccio))
                i = j + 1
                continue

            # callout environments
            env = re.match(r"\\begin\{(veualta|veualtamini|apuntador|cita)\}(?:\[(\d+)\])?", st)
            if env:
                flush()
                name = env.group(1)
                num = env.group(2)
                j = self._find_end(lines, i, name)
                body_blocks = self.convert_fragment("\n".join(lines[i + 1 : j]),
                                                    reglaseccio)
                label = None
                if name in ("veualta", "veualtamini"):
                    tag = "💬 En veu alta"
                    if num:
                        tag += " " + CIRCLED[int(num)]
                    label = "**" + tag + "**"
                elif name == "apuntador":
                    label = "**L'apuntador**"
                quote = ([label] if label else []) + body_blocks
                if self.rich:
                    # a pandoc fenced Div carries the reference.docx paragraph
                    # style, turning the callout into a shaded, coloured box
                    style = {"veualta": "VeuAlta", "veualtamini": "VeuAlta",
                             "apuntador": "Apuntador", "cita": "Cita"}[name]
                    out.append('::: {custom-style="' + style + '"}\n'
                               + "\n\n".join(quote) + "\n:::")
                else:
                    # a blank "> " line between blocks keeps the label and each
                    # body paragraph separate when the Markdown is rendered
                    out.append("\n>\n".join("> " + b.replace("\n", "\n> ")
                                            for b in quote))
                i = j + 1
                continue

            # character sheet card -> a clean Markdown block. An optional
            # [heading] means the card owns its subsection (### in Markdown).
            mf = re.match(r"\\begin\{fitxa\}(?:\[(.*?)\])?\{(.*)\}", st)
            if mf:
                flush()
                if mf.group(1):
                    out.append("### " + self._in(mf.group(1)))
                j = self._find_end(lines, i, "fitxa")
                out.extend(self._fitxa(mf.group(2), "\n".join(lines[i + 1 : j])))
                i = j + 1
                continue

            # sheet section label / trait / roll reminder
            ms = re.match(r"\\fitxaseccio\{([^}]*)\}", st)
            if ms:
                flush()
                out.append("**" + self._in(ms.group(1)) + "**")
                i += 1
                continue
            mt = re.match(r"\\tret\{(.*?)\}\{(.*)\}", st)
            if mt:
                flush()
                out.append("- **" + self._in(mt.group(1)) + "** " + self._in(mt.group(2)))
                i += 1
                continue
            if st == r"\tirada":
                flush()
                out.append("*2d6 + característica + 1 per cada objecte, tret o aliat "
                           "que hi ajudi. 6 fàcil · 8 normal · 10 difícil · 12+ molt "
                           "difícil*")
                i += 1
                continue
            if st == r"\fitxabuida":
                flush()
                out += ["**Fitxa en blanc**",
                        "Nom: …",
                        "Força … · Seny … · Enginy … · Punts de vida 10 · "
                        "Capacitat 8 · Nivell 0",
                        "**Tret característic:** …",
                        "**Equipament:** 1. … · 2. … · 3. …",
                        "*2d6 + característica + 1 per cada objecte, tret o aliat que "
                        "hi ajudi. 6 fàcil · 8 normal · 10 difícil · 12+ molt difícil*",
                        "*Reparteix 3 punts entre Força, Seny i Enginy. Tria un tret "
                        "característic. Tria o inventa tres objectes.*"]
                i += 1
                continue

            # planol
            mp = re.match(r"\\planol\{([^}]+)\}", st)
            if mp:
                flush()
                out.append(self.planol(mp.group(1)))
                i += 1
                continue

            # graella / equipament / colofo are transparent wrappers
            mw = re.match(r"\\begin\{(graella|equipament|colofo)\}", st)
            if mw:
                flush()
                j = self._find_end(lines, i, mw.group(1))
                out.extend(self.convert_fragment("\n".join(lines[i + 1 : j]),
                                                 reglaseccio))
                i = j + 1
                continue

            # exemple owns its heading, then wraps the example prose
            if st.startswith(r"\begin{exemple}"):
                flush()
                j = self._find_end(lines, i, "exemple")
                out.append(reglaseccio + " Exemple")
                out.extend(self.convert_fragment("\n".join(lines[i + 1 : j]),
                                                 reglaseccio))
                i = j + 1
                continue

            # feristeles: collect every \feristela{name}{Dnn} into one line
            if st.startswith(r"\begin{feristeles}"):
                flush()
                j = self._find_end(lines, i, "feristeles")
                inner = "\n".join(lines[i + 1 : j])
                ent = re.findall(r"\\feristela\{([^}]*)\}\{([^}]*)\}", inner)
                out.append(self._in(" · ".join(f"{a} {b}" for a, b in ent)))
                i = j + 1
                continue

            # equipament group: **N · Títol:** 1 a · 2 b · … .
            if st.startswith(r"\equipgrup"):
                flush()
                text, end = self._accumulate(lines, i)
                out.append(self._equipgrup(text))
                i = end + 1
                continue

            # lists
            if re.match(r"\\begin\{(itemize|enumerate|trets|equipfitxa)\}", st):
                flush()
                envn = re.match(r"\\begin\{(\w+)\}", st).group(1)
                j = self._find_end(lines, i, envn)
                out.append(self._list("\n".join(lines[i + 1 : j]), envn,
                                      reglaseccio))
                i = j + 1
                continue

            # tabular
            if re.search(r"\\begin\{tabular\}", st):
                flush()
                j = self._find_end(lines, i, "tabular")
                out.append(self._table("\n".join(lines[i : j + 1])))
                i = j + 1
                continue

            # grouping braces used for \let\reglaseccio ... \input (handled by
            # the master walker) — ignore stray { } lines
            if st in ("{", "}"):
                i += 1
                continue

            buf.append(line)
            i += 1

        flush()
        return out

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
            items.append(self._in(item.strip()))
        joined = " · ".join(f"{n} {it}" for n, it in enumerate(items, 1))
        return f"**{self._in(num)} · {self._in(titol)}:** {joined}."

    def _fitxa(self, name, inner):
        out = ["**" + self._in(name) + "**"]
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
            out.append(" · ".join(stat))
        # the rest (fitxaseccio / tret / equipfitxa / tirada) in source order
        body = re.sub(r"\\(stats|vitals)\{.*?\}\{.*?\}\{.*?\}\s*", "", inner)
        out.extend(self.convert_fragment(body))
        return out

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

    def _list(self, text, env, reglaseccio, indent=0):
        """Convert one list body to Markdown, recursing into nested lists."""
        lines = text.split("\n")
        out, i, n = [], 0, 0
        pad = "  " * indent
        while i < len(lines):
            mi = re.match(r"\\item(?:\[([^\]]*)\])?\s*(.*)", lines[i].strip())
            if not mi:
                i += 1
                continue
            n += 1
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
                                             mb.group(1), reglaseccio, indent + 1))
                    i = j + 1
                    continue
                parts.append(s2)
                i += 1
            body = self._in(" ".join(p for p in parts if p))
            if env in ("enumerate", "equipfitxa"):
                out.append(f"{pad}{n}. {body}")
            elif env == "trets":
                out.append(f"{pad}- **{lbl} ·** {body}" if lbl else f"{pad}- {body}")
            else:
                out.append(f"{pad}- {body}")
            out.extend(nested)
        return "\n".join(out)

    def _table(self, text):
        m = re.search(r"\\begin\{tabular\}\s*", text)
        # the column preamble is a balanced { ... } group (contains p{..} etc.)
        _, after = _group(text, text.index("{", m.end() - 1))
        body = text[after : text.index(r"\end{tabular}")]
        body = re.sub(r"\\(top|mid|bottom)rule", "", body)
        rows = []
        for chunk in body.split(r"\\"):
            chunk = chunk.strip()
            if not chunk:
                continue
            cells = [self._in(c.strip()) for c in chunk.split("&")]
            rows.append(cells)
        if not rows:
            return ""
        ncol = max(len(r) for r in rows)
        rows = [r + [""] * (ncol - len(r)) for r in rows]
        md = ["| " + " | ".join(rows[0]) + " |",
              "|" + "|".join(["---"] * ncol) + "|"]
        for r in rows[1:]:
            md.append("| " + " | ".join(r) + " |")
        return "\n".join(md)


# --------------------------------------------------------------- master ----
def read_master(path):
    """Return (compacte, title, subtitle, directives) from a book master.

    directives is an ordered list of ('input', relpath, reglaseccio) or
    ('section', level, title) or ('para', text)."""
    text = open(path, encoding="utf-8").read()
    compacte = bool(re.search(r"\\documentclass\[[^]]*\bcompacte\b[^]]*\]", text))
    my = re.search(r"\\renewcommand\{\\rmntany\}\{(\d+)\}", text)
    year = my.group(1) if my else "2022"
    title = subtitle = ""
    mt = re.search(r"\\rmnttitle\{", text)
    if mt:
        title, nxt = _group(text, mt.end() - 1)
        m2 = re.match(r"%?\s*\{", text[nxt:])
        if m2:
            subtitle, _ = _group(text, nxt + m2.end() - 1)

    body = text[text.find(r"\begin{document}"):]
    directives, reglvl, zine_reglvl = [], "##", None
    for raw in body.split("\n"):
        line = strip_comment(raw)
        st = line.strip()
        # \rmntzinemode (Annex D) nests the shared ruleset one level deeper for
        # every input that follows, until end of document; \let is the older
        # per-input binding kept for completeness.
        if r"\rmntzinemode" in st:
            zine_reglvl = "###"
        if r"\let\reglaseccio\subsection" in st:
            reglvl = "###"
        mi = re.search(r"\\input\{([^}]+)\}", st)
        if mi:
            directives.append(("input", mi.group(1), zine_reglvl or reglvl))
            reglvl = "##"  # binding applies only to the grouped input
            continue
        ms = re.match(r"\\(secciogran|section)\{", st)
        if ms and r"\rmnttitle" not in st:
            inner, _ = _group(st, ms.end() - 1)
            directives.append(("section", "##", inner))
            continue
        me = re.match(r"\\emph\{", st)
        if me:
            directives.append(("para", st, None))
    return compacte, title, subtitle, directives, year


def convert_book(master_path, rich=False):
    compacte, title, subtitle, directives, year = read_master(master_path)
    conv = Conv(compacte=compacte, year=year, rich=rich)
    blocks = []
    if title:
        blocks.append("# " + inline(title))
    if subtitle:
        blocks.append(inline(subtitle))
    for kind, a, b in directives:
        if kind == "input":
            frag = os.path.join(ROOT, "content", a + ".tex")
            if not os.path.exists(frag):
                frag = os.path.join(ROOT, a + ".tex")
            text = open(frag, encoding="utf-8").read()
            blocks.extend(conv.convert_fragment(text, reglaseccio=b))
        elif kind == "section":
            blocks.append(a + " " + inline(b))  # a = level "##", b = title
        elif kind == "para":
            blocks.append(inline(a))
    return "\n\n".join(x for x in blocks if x.strip()) + "\n"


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

    ref = os.path.join(ROOT, "assets", "reference.docx")
    for master in targets:
        name = os.path.splitext(os.path.basename(master))[0]
        rich = args.format == "docx"
        md = convert_book(master, rich=rich)

        if args.format == "md":
            md_path = args.out if (args.out and not args.all) else \
                os.path.join(outdir, name + ".md")
            with open(md_path, "w", encoding="utf-8") as f:
                f.write(md)
            print("wrote", md_path)
            continue

        # odf / docx: write the intermediate Markdown, then hand it to pandoc.
        # docx keeps a SEPARATE rich intermediate so the clean build/<name>.md
        # (plain Markdown/ODF) is never clobbered by the custom-style markup.
        inter = os.path.join(outdir, name + (".docx.md" if rich else ".md"))
        with open(inter, "w", encoding="utf-8") as f:
            f.write(md)

        if args.format == "odf":
            out = args.out if (args.out and not args.all) else \
                os.path.join(outdir, name + ".odt")
            subprocess.run(["pandoc", "-f", "markdown", "-t", "odt",
                            "-o", out, inter], check=True)
        else:  # docx
            out = args.out if (args.out and not args.all) else \
                os.path.join(outdir, name + ".docx")
            cmd = ["pandoc", "-f", "markdown", "-t", "docx", "-o", out,
                   inter, "--resource-path", ROOT]
            if os.path.exists(ref):
                cmd += ["--reference-doc", ref]
            subprocess.run(cmd, check=True)
        print("wrote", out)


if __name__ == "__main__":
    main()
