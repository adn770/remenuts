# Remenuts book line — build the print PDFs and the derived Markdown/ODF.
#
# Single source of truth = LaTeX (content/*.tex). The print PDF is compiled with
# LuaLaTeX; Markdown (with ASCII planols) and ODF are derived by tools/tex2md.py.
#
#   make far-complet       # full adventure PDF
#   make far-compacte      # "already know the game" variant PDF
#   make remenuts-minuscul # the rules as a two-column zine (PDF only)
#   make all               # every PDF
#   make md / odf       # derived Markdown / ODF for every book
#   make docx           # styled DOCX for Google Docs review (comments only)
#   make test           # pytest suite (converter + layout)

LATEXMK  := latexmk
RSVG     := rsvg-convert
PDFCROP  := pdfcrop
PY       := python3

# Books that derive Markdown/ODF (prose single source).
DERIVED  := far-complet far-compacte
# All print targets, incl. the two-column zine edition of the rules (PDF only).
BOOKS    := $(DERIVED) remenuts-minuscul
PLANOLS  := $(patsubst assets/planols/%.svg,build/planols/%.pdf,$(wildcard assets/planols/*.svg))

.PHONY: all md odf docx test planols clean realclean help $(BOOKS)

all: $(BOOKS)                           ## build every book PDF

# --- Planol assets: SVG -> PDF (rsvg-convert; no inkscape needed) -----------
planols: $(PLANOLS)                     ## convert the SVG planols to build/planols/*.pdf

build/planols/%.pdf: assets/planols/%.svg
	@mkdir -p build/planols
	$(RSVG) -f pdf -o $@.tmp $<
	$(PDFCROP) --margins 1 $@.tmp $@ >/dev/null
	@rm -f $@.tmp

# --- Book PDFs (need MacTeX; config in latexmkrc) ---------------------------
$(BOOKS): planols
	$(LATEXMK) books/$@.tex

# --- Derived formats --------------------------------------------------------
md: planols                             ## derive Markdown (ASCII planols) for every book
	$(PY) tools/tex2md.py --all --format md

odf: md                                 ## derive ODF for every book (via pandoc)
	$(PY) tools/tex2md.py --all --format odf

docx: md                                ## derive styled DOCX for review (pandoc + assets/reference.docx)
	$(PY) tools/tex2md.py --all --format docx

# --- Tests ------------------------------------------------------------------
venv: .venv/bin/pytest                  ## create .venv and install pytest
.venv/bin/pytest:
	$(PY) -m venv .venv
	.venv/bin/pip install --quiet --upgrade pip pytest

test: venv                              ## run the pytest suite (converter unit tests)
	.venv/bin/python -m pytest

# --- Cleaning ---------------------------------------------------------------
clean:                                  ## remove LaTeX aux but keep PDFs
	$(LATEXMK) -c
	rm -f debug/*.png debug/*.log

realclean:                              ## wipe build/ entirely
	rm -rf build
	@mkdir -p build

help:
	@grep -E '^[a-zA-Z_-]+:.*?##' $(MAKEFILE_LIST) | sed 's/:.*##/\t/' | sort
