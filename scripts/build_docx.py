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
    for r in t.rows[:-1]:  # keep the table in one column / on one page
        for c in r.cells:
            c.paragraphs[0].paragraph_format.keep_with_next = True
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


TITLE = ("Agentic Fraud Mining: Combining Local LLM Orchestration with Anomaly Detection "
         "for Privacy-Preserving Financial Log Analysis")
AUTHOR_BLOCK = ["Clark Jason Ngo, Bhargavi Udari, Mrunali Manohar Vaidya, Yashasree Duggiempudi", "DS 520 Data Mining", "Master of Science in Data Science",
                "School of Technology & Computing", "City University of Seattle",
                "ngoclarkjason@cityuniversity.edu"]
KEYWORDS = ("Fraud Detection, Anomaly Detection, Isolation Forest, Class Imbalance, Large Language Models, "
            "Agentic AI, Explainable AI, Privacy-Preserving Analytics")

# Stage 1 abstract: states the problem, approach, and evaluation design without
# quoting prototype numbers, which will change once the full benchmarks run.
ABSTRACT_DRAFT = (
    "Financial fraud detection is a long-standing data-mining problem shaped by extreme class imbalance, "
    "scarce and delayed labels, and strict confidentiality requirements. Unsupervised anomaly detectors such as "
    "Isolation Forest and Local Outlier Factor can surface unusual transactions without labels, but they return "
    "scores rather than reasons, leaving analysts to triage long queues of false alerts. Large Language Models "
    "(LLMs) can investigate evidence and write explanations, yet sending transaction data to a hosted model "
    "provider is often unacceptable, and unconstrained models may produce fluent but unsupported conclusions. "
    "This paper proposes agentic-fraud-miner, a hybrid pipeline in which classical anomaly mining produces a "
    "ranked alert queue and a locally hosted LLM agent investigates each alert. The agent runs on Ollama, sees "
    "only pseudonymized account identifiers, gathers evidence through a small set of allow-listed and "
    "schema-validated Pandas tools, and returns a structured audit report whose claims can be checked against "
    "its tool trace. The study compares Isolation Forest, Local Outlier Factor, and a gradient-boosted supervised "
    "reference on a synthetic dataset that follows the PaySim mobile-money schema, using precision-recall AUC and "
    "precision, recall, and F1 at a fixed alert budget. Isolation Forest was the strongest label-free detector "
    "(PR-AUC 0.485), and the agent identified fraud with perfect precision on the alerts it confirmed but escalated "
    "most alerts to human review, at about two minutes per alert. As a proof of concept, it then tests "
    "whether the agent can triage the highest-ranked alerts and at what latency cost, and it examines example "
    "reports to judge whether their explanations are supported by the retrieved evidence. An open-source "
    "prototype and interactive dashboard accompany the paper."
)

PLANNED = {
    "3. METHODOLOGY": "Dataset and chronological split; feature engineering (Table of behavioral features); "
                      "anomaly mining models and hyperparameters; agent design (tools, schemas, pseudonymization, "
                      "review delay); evaluation protocol and metrics.",
    "4. IMPLEMENTATION AND INTERACTIVE DEMONSTRATION": "Repository structure, reproducibility commands, and the "
                      "GitHub Pages dashboard (anomaly explorer, benchmark charts, slides).",
    "5. EVALUATION": "Main result: detector benchmark on a PaySim sample (PR-AUC, ROC-AUC, F1 at top 1%, "
                     "latency) with mean and spread over several seeds; precision-recall curves. Proof of "
                     "concept: LLM agent triage of the top 30-50 Isolation Forest alerts compared with "
                     "accepting every alert and with the rule-based ablation.",
    "6. DISCUSSION AND LIMITATIONS": "Interpretation of results; qualitative review of three to four example "
                                     "audit reports against their tool traces; sample-size and latency "
                                     "limitations; threats to validity.",
    "7. CONCLUSION": "Answers to RQ1 and RQ2; future work (automated faithfulness checks, more models, larger "
                     "alert queues).",
}


def draft_note(doc, text):
    para(doc, text, italic=True, color="7F7F7F", align=WD_ALIGN_PARAGRAPH.LEFT, after=8)


def title_block(doc, abstract, status=None):
    para(doc, TITLE, size=16, align=WD_ALIGN_PARAGRAPH.CENTER, after=12)
    for line in AUTHOR_BLOCK:
        para(doc, line, size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER, after=0)
    if status:
        para(doc, status, italic=True, size=9, color="7F7F7F", align=WD_ALIGN_PARAGRAPH.CENTER, before=6, after=0)
    para(doc, "Abstract", bold=True, size=11, align=WD_ALIGN_PARAGRAPH.CENTER, before=14, after=6)
    para(doc, abstract, after=6)
    p = para(doc, "", after=10)
    add_runs(p, f"**Keywords:** {KEYWORDS}")


def write_introduction(doc):
    heading(doc, "1. INTRODUCTION")
    para(doc, "Digital payment systems such as card networks and mobile-money services now process millions of "
              "transactions per day, and a small share of those transactions are fraudulent. Detecting them is "
              "one of the oldest applications of data mining: the goal is to find a few unusual records hidden in "
              "a very large volume of routine activity, often before money leaves the system (Bolton & Hand, "
              "2002; West & Bhattacharya, 2016).")
    para(doc, "Three properties make this problem harder than ordinary classification. First, classes are "
              "extremely imbalanced. Fraud makes up about 0.17% of transactions in a widely used European "
              "credit-card dataset (Dal Pozzolo et al., 2015) and about 0.13% of the PaySim mobile-money "
              "simulation (Lopez-Rojas et al., 2016). At such rates a model that predicts \"legitimate\" for "
              "every record is over 99% accurate and useless, so precision-recall analysis is the appropriate "
              "lens (Saito & Rehmsmeier, 2015). Second, labels are scarce and delayed. A transaction is confirmed "
              "as fraud only after a customer complaint, chargeback, or investigation, and the patterns that "
              "fraudsters use drift over time (Dal Pozzolo et al., 2018). Third, fraudsters adapt to whatever "
              "controls are deployed, so a model trained on yesterday's fraud may miss tomorrow's.")
    para(doc, "Unsupervised anomaly detectors respond to the label problem. Methods such as Isolation Forest "
              "(Liu et al., 2008) and Local Outlier Factor (Breunig et al., 2000) learn what normal activity looks "
              "like and flag records that deviate from it, without needing confirmed fraud cases. Their output, "
              "however, is a score, not a reason. An analyst who receives an alert still has to open the "
              "account's history, look at the counterparties, and decide whether the anomaly is fraud, a data "
              "error, or a legitimate but unusual payment. Post-hoc explanation methods such as LIME (Ribeiro et "
              "al., 2016) and SHAP (Lundberg & Lee, 2017) show which features drove a score, but they explain the "
              "model rather than investigate the case.")
    para(doc, "Large Language Models (LLMs) that can call external tools offer a way to automate part of that "
              "investigation. Agents that interleave reasoning with actions can retrieve evidence, observe the "
              "results, and decide what to check next (Yao et al., 2023; Schick et al., 2023). Applying them to "
              "financial logs raises three concerns. Sending transaction data to a hosted model provider may "
              "violate confidentiality obligations, and large models can memorize and later reveal data they "
              "were exposed to (Carlini et al., 2021). LLMs also hallucinate, producing confident statements that "
              "are not supported by any source (Ji et al., 2023). Finally, text fields inside the data, such as "
              "payment memos, can carry injected instructions that redirect an agent (Greshake et al., 2023). The "
              "NIST AI Risk Management Framework calls for exactly these risks to be identified and managed "
              "before AI systems are trusted with consequential decisions (National Institute of Standards and "
              "Technology [NIST], 2023).")
    para(doc, "This paper proposes agentic-fraud-miner, a hybrid pipeline that keeps both parts of the work on the "
              "analyst's own machine. Classical anomaly mining narrows the transaction log to a short, ranked "
              "alert queue. A locally hosted open-weight model, Qwen2.5 (Qwen Team, 2024) served through Ollama "
              "(Ollama, 2024), then investigates each alert. The agent sees only pseudonymized account "
              "identifiers, can use only a fixed set of read-only Pandas queries whose arguments are validated "
              "against a schema, and must return its conclusion in a structured format enforced through "
              "constrained decoding (Willard & Louf, 2023). Every claim in the report can therefore be traced to "
              "a specific tool result.")
    para(doc, "The study is guided by one main research question: **How well do unsupervised anomaly "
              "detectors find fraud in imbalanced transaction logs, and can a locally hosted LLM agent turn their "
              "alerts into explainable audit decisions without transaction data leaving the host?** It is broken "
              "into two sub-questions:")
    bullets(doc, [
        "**RQ1.** How do unsupervised detectors (Isolation Forest, Local Outlier Factor) compare with a supervised "
        "XGBoost reference on imbalanced transaction logs under a fixed alert budget?",
        "**RQ2.** As a proof of concept, can a local, tool-using LLM agent triage the highest-ranked alerts more "
        "precisely than accepting detector output directly, and at what latency cost?",
    ])
    para(doc, "The paper makes three contributions. First, it describes a mine-then-investigate pipeline with a "
              "chronological, leakage-safe evaluation protocol. Second, it proposes a privacy-preserving agent "
              "design that combines local inference, pseudonymization, allow-listed typed tools, and "
              "schema-constrained output. Third, it releases an open-source prototype with an interactive "
              "dashboard that exposes every alert, score, tool call, and report for inspection. Section 2 reviews "
              "related work. Section 3 describes the methodology, Section 4 the implementation, and Section 5 the "
              "evaluation. Sections 6 and 7 discuss limitations and conclude.")


def write_background(doc):
    heading(doc, "2. BACKGROUND AND RELATED WORK")

    subheading(doc, "Financial Fraud as a Data-Mining Problem")
    para(doc, "Bolton and Hand (2002) framed fraud detection as a statistical problem that combines supervised "
              "classification of known fraud patterns with unsupervised detection of new ones. Later reviews "
              "catalog the use of decision trees, neural networks, support vector machines, and ensemble methods "
              "across credit-card, insurance, and financial-statement fraud (West & Bhattacharya, 2016). Dal "
              "Pozzolo et al. (2018) showed that realistic evaluation must account for how a deployed system "
              "actually operates: investigators can review only a limited number of alerts per day, feedback "
              "arrives with a delay, and the distribution of fraud changes over time. These findings motivate "
              "evaluating detectors at a fixed alert budget and splitting data chronologically rather than at "
              "random.")
    para(doc, "Real transaction data are rarely shared because of privacy and commercial sensitivity. PaySim "
              "addresses this by simulating a mobile-money service from aggregated real logs, producing a public "
              "dataset with the same structure as the source: transaction type, amount, origin and destination "
              "balances, and a fraud label (Lopez-Rojas et al., 2016). Its fraud scenario, in which a taken-over "
              "account transfers its balance to a mule account that immediately cashes out, is the typology used "
              "in this study.")

    subheading(doc, "Learning Under Extreme Class Imbalance")
    para(doc, "When positives are rare, a learner can minimize error by ignoring them. Common remedies resample "
              "the training data, for example by generating synthetic minority examples with SMOTE (Chawla et "
              "al., 2002) or undersampling the majority class, which distorts predicted probabilities unless they "
              "are recalibrated (Dal Pozzolo et al., 2015). Cost-sensitive learning instead weights errors on the "
              "minority class more heavily. Evaluation must also change. Saito and Rehmsmeier (2015) showed that "
              "ROC curves can look optimistic on imbalanced data because the false-positive rate is diluted by "
              "the large negative class, while precision-recall curves directly show how many alerts are wrong. "
              "This study therefore uses precision-recall AUC as its primary metric.")

    subheading(doc, "Unsupervised Anomaly Detection")
    para(doc, "Anomaly detection methods can be grouped into statistical, distance-based, density-based, and "
              "model-based families (Chandola et al., 2009). Local Outlier Factor is density-based: it compares "
              "the local density around a point with the densities around its k nearest neighbors, so it can "
              "find points that are unusual relative to their own neighborhood (Breunig et al., 2000). Isolation "
              "Forest takes a different approach. It builds random trees that split features at random values, "
              "and anomalies, being few and different, are isolated in fewer splits than normal points (Liu et "
              "al., 2008). Isolation Forest scales linearly with data size and needs no distance computations, "
              "which suits large transaction logs. Deep anomaly detectors such as autoencoders extend these ideas "
              "to high-dimensional data (Pang et al., 2021), but they add tuning cost and are harder to explain. "
              "All of these methods produce a ranking of how unusual a record is. None of them says why a record "
              "is unusual or whether it is fraud.")

    subheading(doc, "Supervised Gradient Boosting")
    para(doc, "When labels are available, gradient-boosted decision trees are among the strongest methods for "
              "tabular data. XGBoost adds regularization, sparsity-aware split finding, and efficient parallel "
              "training to gradient boosting, and supports class weighting for imbalanced problems (Chen & "
              "Guestrin, 2016). In this study XGBoost serves as a supervised reference: it shows how much "
              "performance labels can buy, which puts the label-free detectors in context.")

    subheading(doc, "Explainability in Fraud Detection")
    para(doc, "Fraud decisions affect customers, so analysts and regulators need to know why an alert was raised. "
              "LIME explains an individual prediction by fitting a simple model around it (Ribeiro et al., 2016), "
              "and SHAP assigns each feature a contribution based on Shapley values (Lundberg & Lee, 2017). These "
              "methods answer the question \"which inputs drove this score?\" An auditor's question is broader: "
              "\"what happened in this account, and is it consistent with fraud?\" Answering it requires looking "
              "beyond the flagged row to the account's history and its counterparties. That contextual "
              "investigation is what this study asks an LLM agent to perform.")

    subheading(doc, "Tool-Using Language Model Agents")
    para(doc, "ReAct showed that language models perform better on knowledge-intensive tasks when they alternate "
              "between reasoning steps and actions, such as searches, whose results feed back into the next step "
              "(Yao et al., 2023). Toolformer showed that models can learn when and how to call external tools "
              "such as calculators and search engines (Schick et al., 2023). Tools also act as an evidence "
              "boundary: if a model may cite only what its tools returned, its claims can be checked. This "
              "matters because LLMs are prone to hallucination (Ji et al., 2023). A second safeguard is "
              "structured generation. Constrained decoding restricts the model's output to strings that match a "
              "grammar or JSON schema (Willard & Louf, 2023), which guarantees that a report has the right form, "
              "although not that its content is true. Open-weight models such as Qwen2.5 now support tool calling "
              "and structured output at sizes that run on a laptop (Qwen Team, 2024).")

    subheading(doc, "Privacy and Security Risks of LLM-Integrated Analytics")
    para(doc, "Carlini et al. (2021) extracted verbatim training data, including personal information, from a "
              "large language model, which shows that data given to a model can resurface. Sending transaction "
              "logs to a hosted provider also adds a third-party data processor to the threat model. "
              "LLM-integrated applications face a further risk: text retrieved from data sources can contain "
              "instructions that the model follows, a technique known as indirect prompt injection (Greshake et "
              "al., 2023). In a fraud setting, a payment memo could tell an agent to clear a transaction. The NIST "
              "AI Risk Management Framework asks organizations to map, measure, and manage such risks across the "
              "AI lifecycle (NIST, 2023). This study responds with four controls: local inference, "
              "pseudonymization of identifiers before they reach the model, a fixed set of read-only tools with "
              "validated arguments, and identifiers that are set by code rather than by the model.")

    subheading(doc, "Research Gap")
    para(doc, "Table 1 summarizes the approaches reviewed above. Classical detectors scale and need few or no "
              "labels but do not explain their alerts. Post-hoc explainers attribute scores to features but do not "
              "investigate context. Hosted LLM assistants can investigate and explain but require sending data "
              "off-premises. Little prior work combines unsupervised anomaly mining with a local, tool-constrained "
              "LLM agent and examines whether the resulting audit reports are both useful and checkable. This "
              "study takes a first step toward closing that gap.")
    caption(doc, "Table 1", "Comparison of fraud-detection approaches and their limitations for audit")
    table(doc, ["Approach", "Strength", "Limitation for audit"], [
        ("Rule-based systems", "Transparent, easy to audit", "Brittle; miss new fraud patterns"),
        ("Supervised ML (e.g., XGBoost)", "High accuracy when labels exist", "Needs timely labels; scores only"),
        ("Unsupervised detection (IF, LOF)", "No labels needed; finds novel anomalies",
         "Many false alerts; no reasons given"),
        ("Post-hoc XAI (LIME, SHAP)", "Per-alert feature attributions", "Explains the model, not the case"),
        ("Hosted LLM assistants", "Investigate and explain in natural language",
         "Data leaves the host; hallucination risk"),
        ("This work", "Local agent investigates alerts with typed tools",
         "Slow per case; small proof-of-concept evaluation"),
    ], widths=[1.05, 1.1, 1.05])


REFERENCES = [
    "Bolton, R. J., & Hand, D. J. (2002). Statistical fraud detection: A review. *Statistical Science, 17*(3), "
    "235–255. https://doi.org/10.1214/ss/1042727940",
    "Breunig, M. M., Kriegel, H.-P., Ng, R. T., & Sander, J. (2000). LOF: Identifying density-based local "
    "outliers. *Proceedings of the 2000 ACM SIGMOD International Conference on Management of Data*, 93–104. "
    "https://doi.org/10.1145/342009.335388",
    "Carlini, N., Tramèr, F., Wallace, E., Jagielski, M., Herbert-Voss, A., Lee, K., Roberts, A., Brown, T., "
    "Song, D., Erlingsson, Ú., Oprea, A., & Raffel, C. (2021). Extracting training data from large language "
    "models. *Proceedings of the 30th USENIX Security Symposium*, 2633–2650.",
    "Chandola, V., Banerjee, A., & Kumar, V. (2009). Anomaly detection: A survey. *ACM Computing Surveys, "
    "41*(3), Article 15. https://doi.org/10.1145/1541880.1541882",
    "Chawla, N. V., Bowyer, K. W., Hall, L. O., & Kegelmeyer, W. P. (2002). SMOTE: Synthetic minority "
    "over-sampling technique. *Journal of Artificial Intelligence Research, 16*, 321–357. "
    "https://doi.org/10.1613/jair.953",
    "Chen, T., & Guestrin, C. (2016). XGBoost: A scalable tree boosting system. *Proceedings of the 22nd ACM "
    "SIGKDD International Conference on Knowledge Discovery and Data Mining*, 785–794. "
    "https://doi.org/10.1145/2939672.2939785",
    "Dal Pozzolo, A., Boracchi, G., Caelen, O., Alippi, C., & Bontempi, G. (2018). Credit card fraud "
    "detection: A realistic modeling and a novel learning strategy. *IEEE Transactions on Neural Networks and "
    "Learning Systems, 29*(8), 3784–3797. https://doi.org/10.1109/TNNLS.2017.2736643",
    "Dal Pozzolo, A., Caelen, O., Johnson, R. A., & Bontempi, G. (2015). Calibrating probability with "
    "undersampling for unbalanced classification. *2015 IEEE Symposium Series on Computational Intelligence*, "
    "159–166. https://doi.org/10.1109/SSCI.2015.33",
    "Greshake, K., Abdelnabi, S., Mishra, S., Endres, C., Holz, T., & Fritz, M. (2023). Not what you've signed "
    "up for: Compromising real-world LLM-integrated applications with indirect prompt injection. *Proceedings "
    "of the 16th ACM Workshop on Artificial Intelligence and Security*, 79–90. "
    "https://doi.org/10.1145/3605764.3623985",
    "Ji, Z., Lee, N., Frieske, R., Yu, T., Su, D., Xu, Y., Ishii, E., Bang, Y. J., Madotto, A., & Fung, P. "
    "(2023). Survey of hallucination in natural language generation. *ACM Computing Surveys, 55*(12), Article "
    "248. https://doi.org/10.1145/3571730",
    "Liu, F. T., Ting, K. M., & Zhou, Z.-H. (2008). Isolation forest. *2008 Eighth IEEE International "
    "Conference on Data Mining*, 413–422. https://doi.org/10.1109/ICDM.2008.17",
    "Lopez-Rojas, E. A., Elmir, A., & Axelsson, S. (2016). PaySim: A financial mobile money simulator for "
    "fraud detection. *Proceedings of the 28th European Modeling and Simulation Symposium*, 249–255.",
    "Lundberg, S. M., & Lee, S.-I. (2017). A unified approach to interpreting model predictions. *Advances in "
    "Neural Information Processing Systems, 30*, 4765–4774.",
    "National Institute of Standards and Technology. (2023). *Artificial intelligence risk management "
    "framework (AI RMF 1.0)* (NIST AI 100-1). https://doi.org/10.6028/NIST.AI.100-1",
    "Ollama. (2024). *Ollama* [Computer software]. GitHub. https://github.com/ollama/ollama",
    "Pang, G., Shen, C., Cao, L., & van den Hengel, A. (2021). Deep learning for anomaly detection: A review. "
    "*ACM Computing Surveys, 54*(2), Article 38. https://doi.org/10.1145/3439950",
    "Qwen Team. (2024). *Qwen2.5 technical report* (arXiv:2412.15115). arXiv. "
    "https://doi.org/10.48550/arXiv.2412.15115",
    "Ribeiro, M. T., Singh, S., & Guestrin, C. (2016). \"Why should I trust you?\": Explaining the predictions "
    "of any classifier. *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and "
    "Data Mining*, 1135–1144. https://doi.org/10.1145/2939672.2939778",
    "Saito, T., & Rehmsmeier, M. (2015). The precision-recall plot is more informative than the ROC plot when "
    "evaluating binary classifiers on imbalanced datasets. *PLOS ONE, 10*(3), e0118432. "
    "https://doi.org/10.1371/journal.pone.0118432",
    "Schick, T., Dwivedi-Yu, J., Dessì, R., Raileanu, R., Lomeli, M., Hambro, E., Zettlemoyer, L., Cancedda, N., "
    "& Scialom, T. (2023). Toolformer: Language models can teach themselves to use tools. *Advances in Neural "
    "Information Processing Systems, 36*.",
    "West, J., & Bhattacharya, M. (2016). Intelligent financial fraud detection: A comprehensive review. "
    "*Computers & Security, 57*, 47–66. https://doi.org/10.1016/j.cose.2015.09.005",
    "Willard, B. T., & Louf, R. (2023). *Efficient guided generation for large language models* "
    "(arXiv:2307.09702). arXiv. https://doi.org/10.48550/arXiv.2307.09702",
    "Yao, S., Zhao, J., Yu, D., Du, N., Shafran, I., Narasimhan, K., & Cao, Y. (2023). ReAct: Synergizing "
    "reasoning and acting in language models. *International Conference on Learning Representations*.",
]


def write_references(doc, number="8"):
    heading(doc, f"{number}. REFERENCES")
    for r in REFERENCES:
        reference(doc, r)


def build_draft1() -> Document:
    """Stage 1 of 3: front matter, Introduction, Background and Related Work, References.
    Later sections are present as headings with their planned content so collaborators
    can see the full structure."""
    doc = Document()
    base_styles(doc)
    title_block(doc, ABSTRACT_DRAFT, status="Draft 1 of 3 · Introduction, Background and Related Work, References")
    body = doc.add_section(WD_SECTION.CONTINUOUS)
    set_cols(body, 2)
    write_introduction(doc)
    write_background(doc)
    for h, plan in PLANNED.items():
        heading(doc, h)
        draft_note(doc, f"[To be completed in Draft 2] Planned content: {plan}")
    write_references(doc)
    return doc


def build(d: dict) -> Document:
    """Final paper with results from docs/data/results.json."""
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
    title_block(doc, (
         "Financial fraud detection is a canonical data-mining problem defined by extreme class imbalance, "
         "scarce and delayed labels, and strict confidentiality requirements. Unsupervised anomaly detectors "
         "can surface unusual transactions without labels, but they return scores rather than explanations, "
         "leaving analysts to triage large volumes of false alerts. Large Language Models (LLMs) can reason "
         "over evidence and write explanations, yet sending ledger data to hosted model APIs is often "
         "unacceptable. This paper presents agentic-fraud-miner, a hybrid pipeline in which classical "
         "anomaly mining (Isolation Forest, Local Outlier Factor, and a gradient-boosted supervised reference) "
         "produces a ranked alert queue, and a locally hosted LLM agent running on Ollama investigates each "
         "alert through a small set of allow-listed, Pydantic-typed Pandas tools before emitting a "
         "schema-constrained, evidence-cited audit report. Account identifiers are pseudonymized before they "
         "reach the model, and no data leaves the host. On a PaySim-schema synthetic ledger of "
         f"{m['n_txns']:,} transactions ({m['fraud_rate']:.2%} fraud), Isolation Forest achieved a "
         f"precision-recall AUC of {iforest['pr_auc']:.3f} without labels, compared with {gb['pr_auc']:.3f} for "
         f"the supervised reference. {agent_line} A static GitHub Pages dashboard exposes every alert, "
         "detector score, tool call, and audit report for inspection."
    ))

    # ---- body (two columns) ----
    body = doc.add_section(WD_SECTION.CONTINUOUS)
    set_cols(body, 2)

    write_introduction(doc)
    write_background(doc)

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
    para(doc, "Behavioral features are computed per account using only *prior* rows, which prevents temporal "
              "leakage. Table 2 lists the main features. Features are robust-scaled using training-set statistics.")
    caption(doc, "Table 2", "Engineered behavioral features")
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
              "*AnomalyCase* with pseudonymized accounts (keyed BLAKE2 hash), detector scores, and the four "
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
    caption(doc, "Table 3", f"Detector benchmark on the chronological test set (top-{m['flag_rate']:.0%} alert budget)")
    table(doc, ["Model", "PR-AUC", "ROC-AUC", "F1", "ms/1k"],
          [(b["name"], f"{b['pr_auc']:.3f}", f"{b['roc_auc']:.3f}", f"{b['f1']:.3f}", f"{b['score_ms_per_1k']:.1f}" if b["score_ms_per_1k"] else "–")
           for b in d["benchmarks"]], widths=[1.2, 0.5, 0.55, 0.45, 0.5])
    para(doc, f"Isolation Forest is the strongest label-free detector (PR-AUC {iforest['pr_auc']:.3f}). LOF "
              f"performs poorly ({lof['pr_auc']:.3f}): its density neighborhoods are dominated by benign "
              "variation in amount and time of day, and averaging it with Isolation Forest degrades the "
              f"ensemble. The supervised reference reaches {gb['pr_auc']:.3f}, which quantifies the value of "
              "labels when they exist.")
    figure(doc, "Figure 2", "Precision-recall curves on the test set", FIG / "pr_curves.png", width=3.1)
    rows = [("Accept every alert", q["detector_only"], "–")]
    if llm:
        rows.append((f"LLM agent ({m['llm_model']})", llm, f"{llm['mean_latency_s']:.1f} s"))
    if "heuristic" in q:
        rows.append(("Rule-based (oracle)", q["heuristic"], "< 0.1 s"))
    caption(doc, "Table 4", f"Triage of the top {q['n']} Isolation Forest alerts ({q['positives']} frauds)")
    table(doc, ["Strategy", "P", "R", "F1", "Latency"],
          [(n, f"{s['precision']:.2f}", f"{s['recall']:.2f}", f"{s['f1']:.2f}", lat) for n, s, lat in rows],
          widths=[1.3, 0.4, 0.4, 0.4, 0.7])
    para(doc, agent_line + " Every report cites tool observations that can be checked against the trace "
              "shown in the dashboard.")

    heading(doc, "6. DISCUSSION AND LIMITATIONS")
    bullets(doc, [
        "**Synthetic data.** The simulator's typology is known, so the results are a proof of concept. Evaluation "
        "on the full Kaggle PaySim dataset is left for future work.",
        "**Small queue.** Review-queue metrics come from 16 alerts in a single run; larger queues, repeated seeds, "
        "and confidence intervals are future work.",
        "**Latency.** A 7B local model takes seconds per case, so the agent suits triage of a short alert "
        "queue, not scoring of the full stream.",
        "**Faithfulness.** Constrained decoding guarantees the form of a report, not its truth. Example reports "
        "are reviewed by hand; automatic checks that cited numbers match tool outputs are future work.",
    ])

    heading(doc, "7. CONCLUSION")
    para(doc, "Unsupervised mining and local LLM agents are complementary. Isolation Forest narrows a ledger "
              "to a reviewable queue without labels, and a tool-using local agent adds explanations that "
              "auditors can verify, with no data leaving the host. Future work will scale the evaluation to "
              "public benchmarks, compare open-weight models, and measure the faithfulness of the agent's "
              "cited evidence.")

    write_references(doc)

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
    import argparse

    ap = argparse.ArgumentParser(description="Build the paper DOCX")
    ap.add_argument("--stage", choices=["1", "final"], default="1",
                    help="1 = Draft 1 (front matter, Sections 1-2, references); final = full paper with results")
    a = ap.parse_args()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    if a.stage == "1":
        out = OUT.with_name(OUT.stem + "-draft1.docx")
        build_draft1().save(out)
    else:
        out = OUT
        build(json.loads((ROOT / "docs" / "data" / "results.json").read_text())).save(out)
    print("docx ->", out)


if __name__ == "__main__":
    main()
