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
VENV_PY  := .venv/bin/python
REQS     := requirements-dev.txt

# Books that derive Markdown/ODF (prose single source).
DERIVED  := far-complet far-compacte
# All print targets, incl. the two-column zine edition of the rules (PDF only).
BOOKS    := $(DERIVED) remenuts-minuscul
PLANOLS  := $(patsubst assets/planols/%.svg,build/planols/%.pdf,$(wildcard assets/planols/*.svg))
# PNG twins of the planols, embedded in the DOCX review document.
PLANOLS_PNG := $(patsubst assets/planols/%.svg,build/planols/%.png,$(wildcard assets/planols/*.svg))

.PHONY: all md odf docx test planols bootstrap brew-deps venv \
        clean realclean help $(BOOKS)

all: $(BOOKS)                           ## build every book PDF

# --- Bootstrap: make the repo self-contained --------------------------------
bootstrap: brew-deps venv               ## one-shot setup: system tools + Python venv
	@echo "Bootstrap complete: brew tools and .venv are ready."

# System tools via Homebrew, skipping anything already on PATH (e.g. a MacTeX
# installed outside brew). librsvg provides rsvg-convert; MacTeX provides
# latexmk / lualatex / pdfcrop.
brew-deps:                              ## install missing system tools via Homebrew
	@command -v brew >/dev/null || { echo "Homebrew required: https://brew.sh"; exit 1; }
	@command -v pandoc       >/dev/null || brew install pandoc
	@command -v rsvg-convert >/dev/null || brew install librsvg
	@command -v latexmk      >/dev/null || brew install --cask mactex-no-gui

# --- Planol assets: SVG -> PDF (rsvg-convert; no inkscape needed) -----------
planols: $(PLANOLS)                     ## convert the SVG planols to build/planols/*.pdf

build/planols/%.pdf: assets/planols/%.svg
	@mkdir -p build/planols
	$(RSVG) -f pdf -o $@.tmp $<
	$(PDFCROP) --margins 1 $@.tmp $@ >/dev/null
	@rm -f $@.tmp

build/planols/%.png: assets/planols/%.svg
	@mkdir -p build/planols
	$(RSVG) -f png -w 1200 -a -o $@ $<

# --- Book PDFs (need MacTeX; config in latexmkrc) ---------------------------
$(BOOKS): planols
	$(LATEXMK) books/$@.tex

# --- Derived formats --------------------------------------------------------
md: planols venv                        ## derive Markdown (ASCII planols) for every book
	$(VENV_PY) tools/tex2md.py --all --format md

odf: md                                 ## derive ODF for every book (via pandoc)
	$(VENV_PY) tools/tex2md.py --all --format odf

build/reference.docx: tools/build_reference_docx.py $(REQS) | venv
	@mkdir -p build
	$(VENV_PY) tools/build_reference_docx.py $@

docx: md $(PLANOLS_PNG) build/reference.docx  ## derive styled DOCX for review (pandoc + build/reference.docx)
	$(VENV_PY) tools/tex2md.py --all --format docx

# --- Tests ------------------------------------------------------------------
venv: .venv/.install-stamp              ## create .venv and install Python deps
.venv/.install-stamp: $(REQS)
	$(PY) -m venv .venv
	.venv/bin/pip install --quiet --upgrade pip
	.venv/bin/pip install --quiet -r $(REQS)
	@touch $@

test: venv                              ## run the pytest suite (converter unit tests)
	$(VENV_PY) -m pytest

# --- Cleaning ---------------------------------------------------------------
clean:                                  ## remove LaTeX aux but keep PDFs
	$(LATEXMK) -c
	rm -f debug/*.png debug/*.log

realclean:                              ## wipe build/ entirely
	rm -rf build
	@mkdir -p build

help:
	@grep -E '^[a-zA-Z_-]+:.*?##' $(MAKEFILE_LIST) | sed 's/:.*##/\t/' | sort
