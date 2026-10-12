PY ?= .venv/bin/python

.PHONY: setup results results-fast paper slides site all

setup:            ## create venv + install deps
	python3 -m venv .venv && $(PY) -m pip install -r requirements.txt

results:          ## full run with the local Ollama agent (qwen2.5:7b)
	$(PY) -m src.pipeline

results-fast:     ## heuristic agent only, no Ollama needed
	$(PY) -m src.pipeline --no-llm

paper:            ## figures + DOCX paper
	$(PY) scripts/make_figures.py && $(PY) scripts/build_docx.py

slides:           ## figures + PPTX deck
	$(PY) scripts/make_figures.py && $(PY) scripts/build_pptx.py

site:             ## serve the GitHub Pages dashboard locally
	$(PY) -m http.server 8000 -d docs

all: results paper slides
