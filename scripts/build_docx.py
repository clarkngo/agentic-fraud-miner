"""Build the research paper (DOCX) from docs/data/results.json.

Layout follows the DS 522 paper template: US Letter, Verdana, centred title
block, single-column abstract, two-column body with centred numbered section
headings, APA-style tables/figures, and a single-column appendix.

    python scripts/make_figures.py && python scripts/build_docx.py
"""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "reports" / "figures"
OUT = ROOT / "paper" / "ngo-2026-agentic-fraud-mining.docx"
FONT = "Verdana"
REPO = "https://github.com/clarkngo/agentic-fraud-miner"
SITE = "https://clarkngo.github.io/agentic-fraud-miner/"

# --------------------------------------------------------------------------
# formatting helpers
# --------------------------------------------------------------------------


def set_cols(section, n: int, space_twips: int = 432):
    sectPr = section._sectPr
    cols = sectPr.find(qn("w:cols"))
    if cols is None:
        cols = OxmlElement("w:cols")
        sectPr.append(cols)
    cols.set(qn("w:num"), str(n))
    cols.set(qn("w:space"), str(space_twips))


def base_styles(doc: Document):
    st = doc.styles["Normal"]
    st.font.name = FONT
    st.font.size = Pt(9.5)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    pf = st.paragraph_format
    pf.space_after = Pt(6)
    pf.line_spacing = 1.08
    for s in doc.sections:
        s.page_width, s.page_height = Inches(8.5), Inches(11)
        s.left_margin = s.right_margin = Inches(0.9)
        s.top_margin = s.bottom_margin = Inches(0.9)


def para(doc, text="", *, bold=False, italic=False, size=None, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
         after=6, before=0, color=None):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.space_before = Pt(before)
    if text:
        add_runs(p, text, bold=bold, italic=italic, size=size, color=color)
    return p


def add_runs(p, text, *, bold=False, italic=False, size=None, color=None):
    """Supports **bold** and *italic* inline markers."""
    import re

    for tok in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*)", text):
        if not tok:
            continue
        b, i = bold, italic
        if tok.startswith("**"):
            tok, b = tok[2:-2], True
        elif tok.startswith("*"):
            tok, i = tok[1:-1], True
        r = p.add_run(tok)
        r.bold, r.italic = b, i
        r.font.name = FONT
        if size:
            r.font.size = Pt(size)
        if color:
            r.font.color.rgb = RGBColor.from_string(color)
    return p


def heading(doc, text):
    para(doc, text, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, before=10, after=8, size=10)


def subheading(doc, text):
    p = para(doc, text, bold=True, align=WD_ALIGN_PARAGRAPH.LEFT, before=6, after=4)
    p.paragraph_format.keep_with_next = True


def bullets(doc, items):
    for it in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(3)
        add_runs(p, it)


def caption(doc, label, title):
    p = para(doc, label, bold=True, align=WD_ALIGN_PARAGRAPH.LEFT, after=0, before=6)
    p.paragraph_format.keep_with_next = True
    p = para(doc, title, italic=True, align=WD_ALIGN_PARAGRAPH.LEFT, after=4)
    p.paragraph_format.keep_with_next = True


def table(doc, header, rows, widths=None, size=7.5):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for c, h in zip(t.rows[0].cells, header):
        c.text = ""
        add_runs(c.paragraphs[0], h, bold=True, size=size)
    for row in rows:
        cells = t.add_row().cells
        for c, v in zip(cells, row):
            c.text = ""
            add_runs(c.paragraphs[0], str(v), size=size)
    for r in t.rows:
        for i, c in enumerate(r.cells):
            c.paragraphs[0].paragraph_format.space_after = Pt(1)
            c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
            if widths:
                c.width = Inches(widths[i])
    para(doc, "", after=4)
    return t


def figure(doc, label, title, path, width=3.2):
    caption(doc, label, title)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(path), width=Inches(width))


def reference(doc, text):
    p = para(doc, text, align=WD_ALIGN_PARAGRAPH.LEFT, after=5)
    p.paragraph_format.left_indent = Inches(0.3)
    p.paragraph_format.first_line_indent = Inches(-0.3)


# --------------------------------------------------------------------------
# content
# --------------------------------------------------------------------------


def build(d: dict) -> Document:
    m, B, q = d["meta"], {b["name"]: b for b in d["benchmarks"]}, d["review_queue"]
    gb = next(b for b in d["benchmarks"] if b["kind"] == "supervised")
    iforest, lof = B["Isolation Forest"], B["Local Outlier Factor"]
    llm = q.get("llm")
    agent_line = (
        f"On the top {q['n']} Isolation Forest alerts ({q['positives']} true frauds), the local "
        f"{m['llm_model']} agent reached precision {llm['precision']:.2f} and recall {llm['recall']:.2f} "
        f"versus {q['detector_only']['precision']:.2f} precision for accepting every alert, at "
        f"{llm['mean_latency_s']:.1f} s per case. The agent was conservative: it escalated "
        f"{llm['escalated']} of {q['n']} cases as SUSPICIOUS for human review rather than clearing or confirming them."
        if llm else "LLM-agent results are pending a local Ollama run."
    )

    doc = Document()
    base_styles(doc)

    # ---- title block (single column) ----
    para(doc, "Agentic Fraud Mining: Combining Local LLM Orchestration with Anomaly Detection "
              "for Privacy-Preserving Financial Log Analysis",
         size=16, align=WD_ALIGN_PARAGRAPH.CENTER, after=12)
    for line in ["Clark Jason Ngo", "DS 520 Data Mining", "Master of Science in Data Science",
                 "School of Technology & Computing", "City University of Seattle",
                 "ngoclarkjason@cityuniversity.edu"]:
        para(doc, line, size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER, after=0)
    para(doc, "Abstract", bold=True, size=11, align=WD_ALIGN_PARAGRAPH.CENTER, before=14, after=6)
    para(doc,
         "Financial fraud detection is a canonical data-mining problem defined by extreme class imbalance, "
         "scarce and delayed labels, and strict confidentiality requirements. Unsupervised anomaly detectors "
         "can surface unusual transactions without labels, but they return scores rather than explanations, "
         "leaving analysts to triage large volumes of false alerts. Large Language Models (LLMs) can reason "
         "over evidence and write explanations, yet sending ledger data to hosted model APIs is often "
         "unacceptable. This paper presents agentic-fraud-miner, a hybrid pipeline in which classical "
         "anomaly mining (Isolation Forest, Local Outlier Factor, and a gradient-boosted supervised reference) "
         "produces a ranked alert queue, and a locally hosted LLM agent running on Ollama investigates each "
         "alert through a small set of allow-listed, Pydantic-typed Pandas tools before emitting a "
         "schema-constrained, evidence-cited audit report. Account identifiers are pseudonymised before they "
         "reach the model, and no data leaves the host. On a PaySim-schema synthetic ledger of "
         f"{m['n_txns']:,} transactions ({m['fraud_rate']:.2%} fraud), Isolation Forest achieved a "
         f"precision-recall AUC of {iforest['pr_auc']:.3f} without labels, compared with {gb['pr_auc']:.3f} for "
         f"the supervised reference. {agent_line} A static GitHub Pages dashboard exposes every alert, "
         "detector score, tool call, and audit report for inspection.",
         after=6)
    p = para(doc, "", after=10)
    add_runs(p, "**Keywords:** Fraud Detection, Anomaly Detection, Isolation Forest, Local Large Language "
                "Models, Agentic AI, Explainable AI, Privacy-Preserving Analytics")

    # ---- body (two columns) ----
    body = doc.add_section(WD_SECTION.CONTINUOUS)
    set_cols(body, 2)

    heading(doc, "1. INTRODUCTION")
    para(doc, "Mobile-money and card networks process millions of transactions per day, of which only a small "
              "fraction is fraudulent. In the PaySim simulation of an African mobile-money service, fraud "
              "accounts for roughly 0.13% of 6.3 million transactions (Lopez-Rojas et al., 2016). At such rates "
              "accuracy is meaningless, and precision-recall analysis is the appropriate lens (Saito & "
              "Rehmsmeier, 2015).")
    para(doc, "Two practical constraints shape real deployments. First, labels are scarce and delayed: confirmed "
              "fraud is known only after investigation or chargeback, which motivates unsupervised anomaly "
              "mining. Second, every alert must eventually be explained to an analyst, an auditor, or a "
              "regulator. An anomaly score alone does not say *why* a transaction is unusual.")
    para(doc, "LLM agents that interleave reasoning with tool use (Yao et al., 2023) could fill this explanation "
              "gap, but routing confidential ledger data through a hosted API conflicts with privacy obligations. "
              "This paper asks: **can a locally hosted LLM agent convert unsupervised anomaly alerts into "
              "accurate, explainable audit decisions without transaction data leaving the host?**")
    para(doc, "The contributions are (1) a hybrid mining-then-investigation pipeline with a reproducible "
              "chronological evaluation protocol; (2) a privacy-preserving agent design built on pseudonymisation, "
              "allow-listed typed tools, and schema-constrained output; and (3) an open-source prototype with "
              "an interactive dashboard.")

    heading(doc, "2. BACKGROUND AND RELATED WORK")
    subheading(doc, "Anomaly Mining for Fraud")
    para(doc, "Isolation Forest isolates observations through random axis-parallel splits. Anomalies need fewer "
              "splits and therefore have shorter average path lengths (Liu et al., 2008). Local Outlier Factor "
              "compares the local density of a point with that of its k nearest neighbours (Breunig et al., "
              "2000). Both are label-free. When labels exist, gradient-boosted trees such as XGBoost (Chen & "
              "Guestrin, 2016) are strong tabular baselines, and class re-weighting or resampling addresses "
              "imbalance (Dal Pozzolo et al., 2015). Pang et al. (2021) review deep alternatives.")
    subheading(doc, "Tool-Using Language Model Agents")
    para(doc, "ReAct-style agents alternate between reasoning and actions whose observations ground later steps "
              "(Yao et al., 2023), and language models can learn when to call external tools (Schick et al., "
              "2023). In audit settings tools act as an evidence boundary. The model can only cite what the "
              "tools returned, which makes its claims checkable.")
    subheading(doc, "Privacy")
    para(doc, "Local inference removes third-party data processors from the threat model. Pseudonymisation "
              "further limits what appears in prompts, logs, and published reports. Constraining the agent to "
              "fixed queries, rather than arbitrary code execution, limits the damage a confused or manipulated "
              "model can do.")

    heading(doc, "3. METHODOLOGY")
    figure(doc, "Figure 1", "Agentic fraud-mining pipeline", FIG / "pipeline.png", width=3.2)
    subheading(doc, "Dataset")
    para(doc, "The prototype uses a seeded simulator that follows the PaySim schema (step, type, amount, origin "
              "and destination balances, isFraud). Legitimate customers transact at personal rates with "
              "lognormal amounts and a diurnal cycle. Fraud follows the PaySim typology: a taken-over account "
              "TRANSFERs most or all of its balance to a mule, which immediately CASH_OUTs. About 30% of "
              f"campaigns are partial drains to avoid trivially separable data. The ledger has {m['n_txns']:,} "
              f"rows with a {m['fraud_rate']:.2%} fraud rate. Data are split chronologically: the first 70% "
              f"of steps for fitting ({m['n_train']:,} rows) and the remainder for testing ({m['n_test']:,} rows, "
              f"{m['test_frauds']} frauds).")
    subheading(doc, "Feature Engineering")
    para(doc, "Behavioural features are computed per account using only *prior* rows, which prevents temporal "
              "leakage. Table 1 lists the main features. Features are robust-scaled using training-set statistics.")
    caption(doc, "Table 1", "Engineered behavioural features")
    feat_rows = [(f["name"], f["description"]) for f in d["features"] if not f["name"].startswith("type_")]
    table(doc, ["Feature", "Definition"], feat_rows, widths=[1.15, 2.05])
    subheading(doc, "Anomaly Mining Models")
    para(doc, "Isolation Forest (300 trees) and LOF (k = 35, novelty mode) are fit on training features without "
              "labels, with contamination set to the training fraud rate. A gradient-boosted classifier "
              f"({'XGBoost' if m['gbdt_backend'] == 'xgboost' else 'scikit-learn HistGradientBoosting, standing in for XGBoost'}) "
              "with class balancing serves as the supervised upper reference. A label-free IF + LOF rank-average "
              "ensemble is also reported.")
    subheading(doc, "Agentic Audit Layer")
    para(doc, "The top-ranked Isolation Forest alerts form the review queue. Each alert becomes an "
              "*AnomalyCase* with pseudonymised accounts (keyed BLAKE2 hash), detector scores, and the four "
              "most deviant features. The agent (qwen2.5:7b via Ollama, temperature 0) can call four tools: "
              "account history, account profile, counterparty pass-through flow, and an allow-listed group-by "
              "aggregate. A Pydantic model validates every tool argument. Tools see only transactions up to "
              "the alert step plus a three-step review delay. After at most four tool rounds, the final answer "
              "is decoded under the *AuditReport* JSON schema (Appendix A) and re-validated, with up to two "
              "corrective retries. The case identifier is overwritten in code so that the model never controls "
              "identifiers.")
    subheading(doc, "Evaluation Protocol")
    para(doc, "Detectors are compared on PR-AUC, ROC-AUC, and precision, recall, and F1 at a fixed alert budget "
              f"(top {m['flag_rate']:.0%} of test transactions), plus fit time and scoring latency. For the review "
              "queue, an agent's positive prediction is a FRAUD verdict, and SUSPICIOUS verdicts count as "
              "escalations to a human. A deterministic rule-based auditor that uses the same tools serves as an "
              "ablation. Because it encodes the generator's typology, it is an optimistic oracle rather than a "
              "fair baseline.")

    heading(doc, "4. IMPLEMENTATION AND INTERACTIVE DEMONSTRATION")
    para(doc, "The system is a Python package (src/) with modules for data, features, models, the agent, and "
              "pipeline orchestration. A single command reproduces every number in this paper and writes a JSON "
              "results file. A static dashboard on GitHub Pages reads that file and provides (a) a research "
              "summary and methodology diagram, (b) an anomaly explorer showing each alert's scores, deviant "
              "features, audit report, and full tool-call trace, and (c) benchmark charts. The paper and slide "
              "deck are generated from the same results file, so the artifacts cannot drift apart.")

    heading(doc, "5. EVALUATION")
    caption(doc, "Table 2", f"Detector benchmark on the chronological test set (top-{m['flag_rate']:.0%} alert budget)")
    table(doc, ["Model", "PR-AUC", "ROC-AUC", "F1", "ms/1k"],
          [(b["name"], f"{b['pr_auc']:.3f}", f"{b['roc_auc']:.3f}", f"{b['f1']:.3f}", f"{b['score_ms_per_1k']:.1f}" if b["score_ms_per_1k"] else "–")
           for b in d["benchmarks"]], widths=[1.2, 0.5, 0.55, 0.45, 0.5])
    para(doc, f"Isolation Forest is the strongest label-free detector (PR-AUC {iforest['pr_auc']:.3f}). LOF "
              f"performs poorly ({lof['pr_auc']:.3f}): its density neighbourhoods are dominated by benign "
              "variation in amount and time of day, and averaging it with Isolation Forest degrades the "
              f"ensemble. The supervised reference reaches {gb['pr_auc']:.3f}, which quantifies the value of "
              "labels when they exist.")
    figure(doc, "Figure 2", "Precision-recall curves on the test set", FIG / "pr_curves.png", width=3.1)
    rows = [("Accept every alert", q["detector_only"], "–")]
    if llm:
        rows.append((f"LLM agent ({m['llm_model']})", llm, f"{llm['mean_latency_s']:.1f} s"))
    if "heuristic" in q:
        rows.append(("Rule-based (oracle)", q["heuristic"], "< 0.1 s"))
    caption(doc, "Table 3", f"Triage of the top {q['n']} Isolation Forest alerts ({q['positives']} frauds)")
    table(doc, ["Strategy", "P", "R", "F1", "Latency"],
          [(n, f"{s['precision']:.2f}", f"{s['recall']:.2f}", f"{s['f1']:.2f}", lat) for n, s, lat in rows],
          widths=[1.3, 0.4, 0.4, 0.4, 0.7])
    para(doc, agent_line + " Every report cites tool observations that can be checked against the trace "
              "shown in the dashboard.")

    heading(doc, "6. DISCUSSION AND LIMITATIONS")
    bullets(doc, [
        "**Synthetic data.** The simulator's typology is known, so the results are a proof of concept. The full "
        "study will use the Kaggle PaySim and credit-card fraud datasets.",
        "**Small queue.** Review-queue metrics come from a small number of cases and need repeated seeds and "
        "confidence intervals.",
        "**Latency.** A 7B local model takes seconds per case, so the agent suits triage of a short alert "
        "queue, not scoring of the full stream.",
        "**Faithfulness.** Constrained decoding guarantees the form of a report, not its truth. Automatic "
        "checks that cited numbers match tool outputs are planned.",
    ])

    heading(doc, "7. CONCLUSION")
    para(doc, "Unsupervised mining and local LLM agents are complementary. Isolation Forest narrows a ledger "
              "to a reviewable queue without labels, and a tool-using local agent adds explanations that "
              "auditors can verify, with no data leaving the host. Future work will scale the evaluation to "
              "public benchmarks, compare open-weight models, and measure the faithfulness of the agent's "
              "cited evidence.")

    heading(doc, "8. REFERENCES")
    for r in [
        "Breunig, M. M., Kriegel, H.-P., Ng, R. T., & Sander, J. (2000). LOF: Identifying density-based local "
        "outliers. *Proceedings of the 2000 ACM SIGMOD International Conference on Management of Data*, 93–104. "
        "https://doi.org/10.1145/342009.335388",
        "Chen, T., & Guestrin, C. (2016). XGBoost: A scalable tree boosting system. *Proceedings of the 22nd ACM "
        "SIGKDD International Conference on Knowledge Discovery and Data Mining*, 785–794. "
        "https://doi.org/10.1145/2939672.2939785",
        "Dal Pozzolo, A., Caelen, O., Johnson, R. A., & Bontempi, G. (2015). Calibrating probability with "
        "undersampling for unbalanced classification. *2015 IEEE Symposium Series on Computational "
        "Intelligence*, 159–166. https://doi.org/10.1109/SSCI.2015.33",
        "Liu, F. T., Ting, K. M., & Zhou, Z.-H. (2008). Isolation forest. *2008 Eighth IEEE International "
        "Conference on Data Mining*, 413–422. https://doi.org/10.1109/ICDM.2008.17",
        "Lopez-Rojas, E. A., Elmir, A., & Axelsson, S. (2016). PaySim: A financial mobile money simulator for "
        "fraud detection. *Proceedings of the 28th European Modeling and Simulation Symposium*, 249–255.",
        "Pang, G., Shen, C., Cao, L., & van den Hengel, A. (2021). Deep learning for anomaly detection: A review. "
        "*ACM Computing Surveys, 54*(2), Article 38. https://doi.org/10.1145/3439950",
        "Saito, T., & Rehmsmeier, M. (2015). The precision-recall plot is more informative than the ROC plot "
        "when evaluating binary classifiers on imbalanced datasets. *PLOS ONE, 10*(3), e0118432. "
        "https://doi.org/10.1371/journal.pone.0118432",
        "Schick, T., Dwivedi-Yu, J., Dessì, R., Raileanu, R., Lomeli, M., Hambro, E., Zettlemoyer, L., "
        "Cancedda, N., & Scialom, T. (2023). Toolformer: Language models can teach themselves to use tools. "
        "*Advances in Neural Information Processing Systems, 36*.",
        "Yao, S., Zhao, J., Yu, D., Du, N., Shafran, I., Narasimhan, K., & Cao, Y. (2023). ReAct: Synergizing "
        "reasoning and acting in language models. *International Conference on Learning Representations*.",
    ]:
        reference(doc, r)

    # ---- appendix (single column, new page) ----
    app = doc.add_section(WD_SECTION.NEW_PAGE)
    set_cols(app, 1)
    para(doc, "APPENDIX A. AUDIT REPORT SCHEMA", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, after=8)
    table(doc, ["Field", "Type / allowed values", "Purpose"], [
        ("case_id", "string (set by code)", "Links report to alert; never model-controlled"),
        ("verdict", "FRAUD | SUSPICIOUS | LEGITIMATE", "Triage decision"),
        ("confidence", "float in [0, 1]", "Self-reported certainty"),
        ("typology", "ACCOUNT_TAKEOVER_DRAIN | MULE_CASH_OUT | VELOCITY_BURST | LEDGER_INCONSISTENCY | "
                     "UNUSUAL_AMOUNT | NONE", "Fraud pattern"),
        ("summary", "string ≤ 600 chars", "Plain-English explanation"),
        ("evidence", "1–6 × {signal, observation, weight}", "Cited, checkable facts"),
        ("recommended_action", "BLOCK_AND_ESCALATE | REQUEST_HUMAN_REVIEW | MONITOR | CLEAR", "Next step"),
    ], widths=[1.3, 3.0, 2.4], size=8.5)
    para(doc, "APPENDIX B. PROTOTYPE AVAILABILITY AND REPRODUCIBILITY", bold=True,
         align=WD_ALIGN_PARAGRAPH.CENTER, before=12, after=8)
    para(doc, f"Source code: {REPO}")
    para(doc, f"Interactive dashboard: {SITE}")
    para(doc, f"Slides: {SITE}slides.html")
    para(doc, "All artifacts use synthetic data and a locally hosted model. They do not access production "
              "data, credentials, or external language-model providers. They are research and educational "
              "proof-of-concept artifacts.")
    return doc


def main():
    d = json.loads((ROOT / "docs" / "data" / "results.json").read_text())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    build(d).save(OUT)
    print("docx ->", OUT)


if __name__ == "__main__":
    main()
