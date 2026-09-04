#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""render_fitxes — compile each pregenerated character-sheet card to a PNG.

The fitxa cards (content/far/18-annex-b-fitxes.tex) are typeset by
cls/remenuts-fitxa.sty. To reproduce them faithfully in the DOCX review document
they are rendered here, one standalone LaTeX card each, cropped and rasterised.
The DOCX renderer embeds build/fitxes/<slug>.png (see render_docx); if a card is
missing it falls back to the text version, so this step is best-effort.

Usage: render_fitxes.py   (writes build/fitxes/*.png)
"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tools.docmodel.naming import fitxa_slug

ANNEX_B = os.path.join(ROOT, "content", "far", "18-annex-b-fitxes.tex")
OUTDIR = os.path.join(ROOT, "build", "fitxes")

WRAPPER = r"""\documentclass{remenuts}
\pagestyle{empty}
\begin{document}
\thispagestyle{empty}
\noindent
%(content)s
\end{document}
"""

FITXA_RE = re.compile(
    r"\\begin\{fitxa\}(?:\[[^\]]*\])?\{([^}]*)\}(.*?)\\end\{fitxa\}", re.S)

# the empty template card (Annex A \fitxabuida): (slug name, LaTeX content)
BLANK = ("fitxa en blanc", r"\fitxabuida")


def _run(cmd, env=None):
    subprocess.run(cmd, cwd=ROOT, env=env, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def render_all():
    os.makedirs(OUTDIR, exist_ok=True)
    env = dict(os.environ)
    env["TEXINPUTS"] = "./cls//:./content//:./:" + env.get("TEXINPUTS", "")

    source = open(ANNEX_B, encoding="utf-8").read()
    items = [(name, "\\begin{fitxa}{%s}\n%s\n\\end{fitxa}" % (name, body.strip()))
             for name, body in FITXA_RE.findall(source)]
    items.append(BLANK)   # the empty template card (Annex A)
    for name, content in items:
        slug = fitxa_slug(name)
        base = os.path.join("build", "fitxes", slug)
        with open(os.path.join(ROOT, base + ".tex"), "w", encoding="utf-8") as f:
            f.write(WRAPPER % {"content": content})
        try:
            _run(["lualatex", "--interaction=nonstopmode", "--halt-on-error",
                  "--shell-escape", "-output-directory=build/fitxes",
                  base + ".tex"], env=env)
            _run(["pdfcrop", "--margins", "2", base + ".pdf",
                  base + "-crop.pdf"])
            _run(["pdftoppm", "-png", "-r", "200", "-singlefile",
                  base + "-crop.pdf", base])
            print("wrote", base + ".png")
        except subprocess.CalledProcessError:
            print("render_fitxes: FAILED to build %s (docx falls back to text)"
                  % slug, file=sys.stderr)


if __name__ == "__main__":
    render_all()
