# Agentic Fraud Mining

**Combining Local LLM Orchestration with Anomaly Detection for Privacy-Preserving Financial Log Analysis**

Clark Jason Ngo · Bhargavi Udari · Mrunali Manohar Vaidya · Yashasree Duggiempudi

DS 520 Data Mining · MS in Data Science, City University of Seattle

[Live dashboard](https://clarkngo.github.io/agentic-fraud-miner/) · [Slides](https://clarkngo.github.io/agentic-fraud-miner/slides.html) · [Paper (DOCX)](paper/ngo-2026-agentic-fraud-mining.docx) · [Presentation (PPTX)](paper/DS520%20TP04%20ClarkNgo%20BhargaviUdari%20MrunaliVaidya%20YashasreeDuggiempudi.pptx) · [Narrated walkthrough (3 min)](https://clarkngo.github.io/agentic-fraud-miner/assets/video/agentic-fraud-mining-walkthrough.mp4)

> **Status: course project submitted (final paper TP03, presentation TP04).** All reported results come from one run on a seeded synthetic dataset that follows the PaySim schema, with the agent auditing the top 16 Isolation Forest alerts. Evaluation on the full PaySim dataset is future work. See the [roadmap](#roadmap).

---

## Abstract

Financial fraud detection is a canonical data-mining problem defined by extreme class imbalance, scarce and delayed labels, and strict confidentiality requirements. Unsupervised anomaly detectors surface unusual transactions without labels, but they return scores rather than explanations. LLMs can reason over evidence and write explanations, but sending ledger data to hosted APIs is often unacceptable. **agentic-fraud-miner** is a hybrid pipeline. Classical anomaly mining (Isolation Forest, LOF, and a gradient-boosted supervised reference) produces a ranked alert queue. A **locally hosted LLM agent** (Ollama, `qwen2.5:7b`) then investigates each alert through a small set of **allow-listed, Pydantic-typed Pandas tools** and emits a **schema-constrained, evidence-cited audit report**. Account identifiers are pseudonymised before they reach the model, and no data leaves the host. On a synthetic PaySim-schema dataset, Isolation Forest was the strongest label-free detector (PR-AUC 0.485), and the agent identified fraud with perfect precision on the alerts it confirmed but escalated most alerts to human review, at about two minutes per alert.

**Research question:** Can a local LLM agent convert unsupervised anomaly alerts into accurate, explainable audit decisions without transaction data leaving the host?

## Pipeline

```mermaid
flowchart LR
    A[PaySim-schema ledger] --> B[Feature engineering<br/>drain ratio · 24h velocity<br/>amount z-score · fan-in]
    B --> C{Anomaly mining}
    C --> C1[Isolation Forest]
    C --> C2[Local Outlier Factor]
    C --> C3[Gradient-boosting reference]
    C1 -->|top-k alerts| D[Pseudonymise accounts]
    D --> E[Local LLM agent<br/>Ollama qwen2.5:7b]
    E <-->|Pydantic-validated<br/>tool calls| F[(Allow-listed Pandas tools)]
    E --> G[AuditReport JSON<br/>verdict · typology · evidence · action]
    G --> H[results.json]
    H --> I[GitHub Pages dashboard]
    H --> J[DOCX paper · PPTX / HTML slides]
```

| Stage | Module | Key ideas |
|---|---|---|
| Data | [`src/data.py`](src/data.py) | Seeded PaySim-schema simulator (takeover, then transfer to mule, then cash-out), or the real Kaggle CSV |
| Features | [`src/features.py`](src/features.py) | Behavioural windows computed from **prior rows only** (no temporal leakage) |
| Mining | [`src/models.py`](src/models.py) | IF / LOF (label-free) vs gradient boosting. PR-AUC, ROC-AUC, P/R/F1 at a top-1% alert budget, latency |
| Agent | [`src/agent.py`](src/agent.py) | Ollama tool-calling loop with Pydantic tool arguments, JSON-schema-constrained final report, validation retry, heuristic fallback |
| Orchestration | [`src/pipeline.py`](src/pipeline.py) | Chronological 70/30 split, review queue scoring, writes `docs/data/results.json` |

### Privacy controls in the agent

1. **Local inference.** Ollama runs on-host, with no external API.
2. **Pseudonymisation.** Account IDs become keyed BLAKE2 aliases (`acct_1a2b3c4d`) before entering prompts, tool results, or reports.
3. **No code execution.** The model can call only four fixed Pandas queries. Arguments are validated by Pydantic, and invalid calls return errors rather than executing.
4. **Time-boxed evidence.** Tools see only transactions up to the alert step plus a three-step review delay.
5. **Identifiers set by code.** `case_id` is overwritten after validation, so the model never controls identifiers.

## Results

One seeded run on the synthetic PaySim-schema ledger (27,632 transactions, 0.64% fraud, chronological 70/30 split):

| Detector | PR-AUC (test) |
|---|---|
| Isolation Forest (label-free) | **0.485** |
| Local Outlier Factor (label-free) | 0.017 |
| IF + LOF ensemble | 0.158 |
| Gradient boosting (supervised reference) | 0.957 |

Agent on the top 16 Isolation Forest alerts (12 fraud, 4 legitimate), `qwen2.5:7b`:

- 5 FRAUD verdicts, all correct (precision 1.00, recall 0.42); 11 SUSPICIOUS (escalated), including all 4 legitimate alerts; 0 LEGITIMATE
- 0 schema retries, about 3.25 tool calls per case, 104–177 s per case (mean 136 s)
- Hand review: reports were well formed and mostly grounded, but the agent sometimes contradicted its own tool output (for example, calling merchant accounts "mules", partly because pseudonymisation hides PaySim's merchant prefix)

## Quickstart

```bash
git clone https://github.com/clarkngo/agentic-fraud-miner.git
cd agentic-fraud-miner
make setup                     # python3 -m venv .venv && pip install -r requirements.txt

# Option A: full run with the local LLM agent
ollama pull qwen2.5:7b         # or llama3.1:8b, then pass --model llama3.1:8b
make results                   # ≈ 2 min per audited case on a laptop (16 cases ≈ 35 min)

# Option B: no Ollama, deterministic rule-based auditor
make results-fast

make site                      # http://localhost:8000 (dashboard + slides)
make draft1                    # paper/ngo-2026-agentic-fraud-mining-draft1.docx (Draft 1 of 3)
make paper                     # paper/ngo-2026-agentic-fraud-mining.docx (full paper with results)
make slides                    # paper/agentic-fraud-mining-slides.pptx
```

Try the agent by itself:

```bash
.venv/bin/python -m src.agent --demo --n 2
```

> **macOS note:** XGBoost needs OpenMP (`brew install libomp`). Without it, the pipeline falls back to scikit-learn's `HistGradientBoostingClassifier`, and `results.json` records which backend ran (`meta.gbdt_backend`). The submitted results used the HistGradientBoosting fallback, which is why the paper calls it the gradient-boosted reference.

### Pipeline options

```
python -m src.pipeline [--source synthetic|paysim] [--data-path CSV] [--nrows N]
                       [--model qwen2.5:7b] [--review 16] [--flag-rate 0.01] [--no-llm]
```

## Evaluation protocol

- **Split:** chronological. Fit on the first 70% of time steps and test on the rest.
- **Detector metrics:** PR-AUC (primary, per Saito & Rehmsmeier, 2015), ROC-AUC, and precision, recall, and F1 at a fixed top-1% alert budget, plus fit time and scoring ms per 1k transactions.
- **Agent metrics (review queue):** precision, recall, and F1 where *positive = verdict FRAUD*. `SUSPICIOUS` counts as an escalation to a human. Also mean latency and tool calls per case.
- **Ablation:** a deterministic rule-based auditor using the same tools. It encodes the simulator's typology, so it is an **oracle upper bound**, not a fair competitor.

## Project structure

```
agentic-fraud-miner/
├── src/                    # Python package
│   ├── data.py             # synthetic PaySim generator + Kaggle loader
│   ├── features.py         # leakage-safe behavioural features
│   ├── models.py           # IF, LOF, XGBoost/HGB + metrics
│   ├── agent.py            # Ollama + Pydantic tool-calling audit agent
│   └── pipeline.py         # end-to-end experiment -> docs/data/results.json
├── data/                   # download instructions + script (raw data git-ignored)
├── notebooks/              # EDA & benchmarking notebooks (planned)
├── scripts/
│   ├── make_figures.py     # matplotlib figures for paper/slides
│   ├── build_docx.py       # research paper (DS 522 paper format)
│   └── build_pptx.py       # PowerPoint deck mirroring docs/slides.html
├── docs/                   # GitHub Pages site
│   ├── index.html          # dashboard: summary, explorer, benchmarks
│   ├── slides.html         # HTML slide deck (← → / F)
│   └── data/results.json   # generated by src.pipeline
├── paper/                  # generated DOCX / PPTX, TP04 presentation + voice-over script
├── reports/figures/        # generated PNGs
└── .github/workflows/deploy.yml
```

## Deployment

`.github/workflows/deploy.yml` runs on every push to `main`:

1. **test**: installs requirements, runs the full pipeline with `--no-llm` as a smoke test, and validates the committed `docs/data/results.json`.
2. **build / deploy**: uploads `docs/` and publishes it with `actions/deploy-pages`.

LLM results are generated locally (CI never calls a model) and committed. Under **Settings → Pages**, the source must be **GitHub Actions**.

## Roadmap

- [x] Prototype: synthetic data, features, IF/LOF/GBDT, Ollama agent, dashboard, slides, DOCX/PPTX builders
- [x] Detector benchmark on the synthetic PaySim-schema dataset (RQ1)
- [x] Agent proof of concept on the top 16 alerts with `qwen2.5:7b` (RQ2)
- [x] Hand review of example reports against their tool traces
- [x] Draft 1, Draft 2, and final paper (TP03)
- [x] Recorded presentation (TP04)

Future work:
- [ ] Full PaySim dataset with a larger alert queue and repeated seeds
- [ ] Automatic checks that compare each claim in a report with the tool results
- [ ] Non-identifying context for the agent (for example, account type)
- [ ] Faster local models; EDA and benchmarking notebooks

## Team

| Member | Paper sections |
|---|---|
| Clark Jason Ngo | 1 Introduction, 2 Background & Related Work, 7 Conclusion; prototype and review |
| Bhargavi Udari | 3 Methodology |
| Mrunali Manohar Vaidya | 4 Implementation |
| Yashasree Duggiempudi | 5 Evaluation, 6 Discussion |

## Ethics & data

Only synthetic data is committed. The agent's verdicts are decision *support* for a human analyst, not automated adverse action. This is a research and educational proof of concept, not a production fraud system.

## References

- Breunig, M. M., Kriegel, H.-P., Ng, R. T., & Sander, J. (2000). LOF: Identifying density-based local outliers. *SIGMOD*.
- Chen, T., & Guestrin, C. (2016). XGBoost: A scalable tree boosting system. *KDD*.
- Liu, F. T., Ting, K. M., & Zhou, Z.-H. (2008). Isolation forest. *ICDM*.
- Lopez-Rojas, E. A., Elmir, A., & Axelsson, S. (2016). PaySim: A financial mobile money simulator for fraud detection. *EMSS*.
- Saito, T., & Rehmsmeier, M. (2015). The precision-recall plot is more informative than the ROC plot when evaluating binary classifiers on imbalanced datasets. *PLOS ONE*.
- Yao, S., et al. (2023). ReAct: Synergizing reasoning and acting in language models. *ICLR*.
