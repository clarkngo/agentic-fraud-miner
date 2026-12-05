"""Build the slide deck (PPTX) mirroring docs/slides.html, from docs/data/results.json.

    python scripts/make_figures.py && python scripts/build_pptx.py
"""

from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "reports" / "figures"
OUT = ROOT / "paper" / "agentic-fraud-mining-slides.pptx"

BG, BG_SOFT, BORDER = "0F1115", "161922", "262B38"
FG, DIM, ACCENT = "E8EAF0", "9AA2B1", "5B8CFF"
LAYER = ["5B8CFF", "35C78A", "F0B429", "EF5A6F", "A078FF"]
FONT = "Calibri"
W, H = Inches(13.333), Inches(7.5)
X0 = Inches(0.9)


def rgb(h):
    return RGBColor.from_string(h)


class Deck:
    def __init__(self):
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = W, H

    def slide(self, kicker, title, *, big=False):
        s = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        s.background.fill.solid()
        s.background.fill.fore_color.rgb = rgb(BG)
        top = Inches(2.3) if big else Inches(0.75)
        self.text(s, kicker.upper(), X0, top, Inches(11), Inches(0.4), size=13, color=ACCENT, bold=True)
        self.text(s, title, X0, top + Inches(0.42), Inches(11.5), Inches(1.3 if big else 0.9),
                  size=46 if big else 32, bold=True)
        return s

    def text(self, s, txt, x, y, w, h, *, size=16, color=FG, bold=False, anchor=MSO_ANCHOR.TOP):
        tb = s.shapes.add_textbox(x, y, w, h)
        tf = tb.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = anchor
        tf.margin_left = tf.margin_right = Emu(0)
        lines = txt if isinstance(txt, list) else [txt]
        for i, line in enumerate(lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.space_after = Pt(8)
            for seg_i, seg in enumerate(line.split("**")):
                if not seg:
                    continue
                r = p.add_run()
                r.text = seg
                r.font.size, r.font.name = Pt(size), FONT
                r.font.bold = bold or seg_i % 2 == 1
                r.font.color.rgb = rgb(FG if seg_i % 2 == 1 else color)
        return tb

    def box(self, s, x, y, w, h, fill=BG_SOFT, line=BORDER):
        shp = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
        shp.adjustments[0] = 0.08
        shp.fill.solid()
        shp.fill.fore_color.rgb = rgb(fill)
        shp.line.color.rgb = rgb(line)
        shp.shadow.inherit = False
        return shp

    def cards(self, s, items, y=Inches(2.3), cols=3, h=Inches(2.1)):
        gap = Inches(0.25)
        w = (W - 2 * X0 - gap * (cols - 1)) / cols
        for i, (label, body) in enumerate(items):
            x = X0 + (w + gap) * (i % cols)
            yy = y + (h + gap) * (i // cols)
            self.box(s, x, yy, w, h)
            self.text(s, label.upper(), x + Inches(0.25), yy + Inches(0.2), w - Inches(0.5), Inches(0.3),
                      size=11, color=ACCENT, bold=True)
            self.text(s, body, x + Inches(0.25), yy + Inches(0.6), w - Inches(0.5), h - Inches(0.7),
                      size=15, color=DIM)

    def bullets(self, s, items, y=Inches(2.6)):
        self.text(s, [f"•  {it}" for it in items], X0, y, Inches(11.3), Inches(4), size=18, color=DIM)

    def table(self, s, header, rows, y=Inches(2.2), widths=None, size=14):
        n_rows, n_cols = len(rows) + 1, len(header)
        tw = W - 2 * X0
        gt = s.shapes.add_table(n_rows, n_cols, X0, y, tw, Inches(0.5) * n_rows).table
        for j, w in enumerate(widths or [1] * n_cols):
            gt.columns[j].width = int(tw * w / sum(widths or [1] * n_cols))
        for i in range(n_rows):
            for j in range(n_cols):
                c = gt.cell(i, j)
                c.fill.solid()
                c.fill.fore_color.rgb = rgb(BG if i else BG_SOFT)
                val = header[j] if i == 0 else rows[i - 1][j]
                tf = c.text_frame
                tf.text = ""
                r = tf.paragraphs[0].add_run()
                r.text = str(val).upper() if i == 0 else str(val)
                r.font.size, r.font.name = Pt(11 if i == 0 else size), FONT
                r.font.bold = i == 0 or j == 0
                r.font.color.rgb = rgb(ACCENT if i == 0 else FG if j == 0 else DIM)

    def flow(self, s, steps, y=Inches(2.4)):
        gap = Inches(0.35)
        w = (W - 2 * X0 - gap * (len(steps) - 1)) / len(steps)
        for i, st in enumerate(steps):
            x = X0 + (w + gap) * i
            b = self.box(s, x, y, w, Inches(0.8))
            tf = b.text_frame
            tf.text = st
            tf.paragraphs[0].runs[0].font.size = Pt(14)
            tf.paragraphs[0].runs[0].font.bold = True
            tf.paragraphs[0].runs[0].font.color.rgb = rgb(FG)
            if i < len(steps) - 1:
                self.text(s, "→", x + w + Inches(0.08), y + Inches(0.18), gap, Inches(0.5), size=20, color=DIM)


def build(d: dict) -> Presentation:
    m, q = d["meta"], d["review_queue"]
    k = Deck()

    s = k.slide("DS 520 — Data Mining", "Agentic Fraud Mining", big=True)
    k.text(s, "Combining local LLM orchestration with anomaly detection for privacy-preserving financial log analysis",
           X0, Inches(4.1), Inches(10.5), Inches(1), size=20, color=DIM)
    k.text(s, "**Clark Jason Ngo · Bhargavi Udari · Mrunali Manohar Vaidya · Yashasree Duggiempudi** — MS in Data Science, City University of Seattle", X0, Inches(5.4),
           Inches(10), Inches(0.5), size=16, color=DIM)

    s = k.slide("Problem", "An anomaly score is not an explanation")
    k.bullets(s, [
        "**Extreme imbalance** — accuracy is meaningless. PR-AUC and precision at a fixed alert budget are what matter",
        "**Label scarcity** — confirmed fraud labels arrive late or never, which favors unsupervised mining",
        "**Privacy** — ledger data cannot be sent to a hosted LLM API for explanation",
        "**Research question** — can a local LLM agent turn unsupervised alerts into accurate, explainable "
        "audit decisions without data leaving the host?",
    ], y=Inches(2.1))

    s = k.slide("Data", "PaySim-schema mobile-money ledger")
    k.cards(s, [
        ("Schema", "step, type, amount, origin and destination accounts with balances before and after, isFraud"),
        ("Prototype", f"Seeded simulator: {m['n_txns']:,} transactions, {m['fraud_rate']:.2%} fraud from account "
                      "takeover, transfer to mule, then cash-out"),
        ("Full study", "Kaggle PaySim, 6.3M rows and 0.13% fraud (Lopez-Rojas et al., 2016)"),
    ])
    k.text(s, "Chronological split: fit on the first 70% of time steps, evaluate on the last 30%.",
           X0, Inches(4.9), Inches(11), Inches(0.6), size=18, color=DIM)

    s = k.slide("Feature engineering", "Behavioral windows, computed only from past rows")
    k.table(s, ["Feature", "Definition", "Fraud signal"], [
        ("balance_drain_ratio", "amount ÷ origin balance before the transaction", "Takeover empties the account"),
        ("velocity_24h", "origin's transactions in the previous 24 steps", "Bursts of activity"),
        ("amount_zscore", "amount vs. the account's own expanding mean and std", "Out-of-character amounts"),
        ("dest_fan_in_24h", "transfers received by the destination in 24 steps", "Mule aggregation"),
        ("orig / dest balance error", "ledger arithmetic mismatch", "Inconsistent bookkeeping"),
    ], widths=[1.1, 1.6, 1.1])

    s = k.slide("Anomaly mining", "Three detectors, one alert budget")
    k.cards(s, [
        ("Isolation Forest", "Label-free. Anomalies isolate in fewer random splits (Liu et al., 2008). Feeds the agent's queue."),
        ("Local Outlier Factor", "Label-free. Density relative to k nearest neighbors (Breunig et al., 2000)."),
        ("Gradient boosting", "Supervised reference with class weighting (XGBoost design; scikit-learn HistGradientBoosting when libomp is missing). The ceiling when labels exist."),
    ])

    s = k.slide("Agent architecture", "Investigate before you conclude")
    k.flow(s, ["IF alert", "Pseudonymize", "qwen2.5:7b plans", "Typed Pandas tools", "Schema report"], y=Inches(2.1))
    k.cards(s, [
        ("Tools (Pydantic arguments)", "get_account_history · get_account_profile · get_counterparty_flow · aggregate_transactions"),
        ("AuditReport output", "verdict · confidence · typology · cited evidence · action. Enforced through Ollama format= and re-validated"),
    ], y=Inches(3.4), cols=2, h=Inches(1.8))

    s = k.slide("Privacy by design", "Nothing leaves the host")
    layers = [("Local inference (Ollama)", "no external API"),
              ("Keyed-hash pseudonyms", "no raw account IDs in prompts or reports"),
              ("Allow-listed tools, no code execution", "fixed Pandas queries"),
              ("Time-boxed view", "tools see data only up to alert time + review delay"),
              ("Identifiers set by code, not the model", "case_id overwritten after validation")]
    for i, (a, b) in enumerate(layers):
        y = Inches(2.0) + Inches(0.78) * i
        k.box(s, X0, y, Inches(9), Inches(0.62), fill=BG_SOFT, line=LAYER[i])
        k.text(s, f"{i + 1}   {a}", X0 + Inches(0.25), y + Inches(0.13), Inches(5), Inches(0.4), size=16, bold=True)
        k.text(s, b, X0 + Inches(5.2), y + Inches(0.15), Inches(3.7), Inches(0.4), size=13, color=DIM)

    s = k.slide("Results · prototype", "Classical anomaly mining benchmark")
    k.table(s, ["Model", "Type", "PR-AUC", "F1 @ 1%"],
            [(b["name"], b["kind"], f"{b['pr_auc']:.3f}", f"{b['f1']:.3f}") for b in d["benchmarks"]],
            y=Inches(1.9), widths=[1.4, 1, 0.6, 0.6])
    s.shapes.add_picture(str(FIG / "pr_curves.png"), Inches(8.3), Inches(4.4), height=Inches(2.9))

    s = k.slide("Results · prototype", "Hybrid agentic triage of the review queue")
    rows = [("Accept every alert", q["detector_only"], "–")]
    if "llm" in q:
        rows.append((f"LLM agent ({m['llm_model']})", q["llm"], f"{q['llm']['mean_latency_s']:.1f} s"))
    if "heuristic" in q:
        rows.append(("Rule-based (oracle ablation)", q["heuristic"], "< 0.1 s"))
    k.table(s, ["Strategy", "Precision", "Recall", "F1", "Latency / case"],
            [(n, f"{r['precision']:.2f}", f"{r['recall']:.2f}", f"{r['f1']:.2f}", lat) for n, r, lat in rows],
            widths=[1.6, 0.6, 0.6, 0.6, 0.7])
    k.text(s, f"Top {q['n']} Isolation Forest alerts, {q['positives']} of them true fraud. An agent counts as "
              "positive when its verdict is FRAUD.", X0, Inches(4.6), Inches(11), Inches(0.8), size=16, color=DIM)

    s = k.slide("Assessment", "Limitations and next steps")
    k.cards(s, [
        ("Limitations", "Synthetic data with a known typology. Small review queue. The rule-based ablation is an "
                        "oracle. 7B-model latency is seconds per case."),
        ("Future work", "Full PaySim dataset with more alerts and repeated runs. Automatic claim-vs-evidence "
                        "checks. Safe context such as account type. Faster local models."),
    ], cols=2, h=Inches(2.4))

    s = k.slide("Conclusion", "Mine broadly, explain locally")
    k.text(s, "Unsupervised mining narrows millions of transactions to a reviewable queue. A local, tool-using LLM "
              "adds the missing piece: an evidence-cited explanation that an auditor can verify, with no data "
              "leaving the host.", X0, Inches(2.3), Inches(10.5), Inches(2), size=22, color=DIM)

    s = k.slide("Resources", "Code and live demo")
    k.text(s, ["Dashboard: https://clarkngo.github.io/agentic-fraud-miner/",
               "Slides: https://clarkngo.github.io/agentic-fraud-miner/slides.html",
               "Source: https://github.com/clarkngo/agentic-fraud-miner"],
           X0, Inches(2.3), Inches(11), Inches(2), size=20, color=DIM)
    k.text(s, "Clark Jason Ngo · Bhargavi Udari · Mrunali Manohar Vaidya · Yashasree Duggiempudi · DS 520", X0, Inches(5.2), Inches(10), Inches(0.5),
           size=16, color=DIM)
    return k.prs


def main():
    d = json.loads((ROOT / "docs" / "data" / "results.json").read_text())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    build(d).save(OUT)
    print("pptx ->", OUT)


if __name__ == "__main__":
    main()
