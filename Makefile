PY ?= .venv/bin/python

.PHONY: setup results results-fast draft1 paper slides site all

setup:            ## create venv + install deps
	python3 -m venv .venv && $(PY) -m pip install -r requirements.txt

results:          ## full run with the local Ollama agent (qwen2.5:7b)
	$(PY) -m src.pipeline

results-fast:     ## heuristic agent only, no Ollama needed
	$(PY) -m src.pipeline --no-llm

draft1:           ## Draft 1 of 3: front matter, Sections 1-2, references
	$(PY) scripts/build_docx.py --stage 1

paper:            ## figures + full DOCX paper with results
	$(PY) scripts/make_figures.py && $(PY) scripts/build_docx.py --stage final

slides:           ## figures + PPTX deck
	$(PY) scripts/make_figures.py && $(PY) scripts/build_pptx.py

site:             ## serve the GitHub Pages dashboard locally
	$(PY) -m http.server 8000 -d docs

all: results paper slides
