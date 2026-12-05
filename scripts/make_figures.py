"""Render paper/slide figures from docs/data/results.json into reports/figures/."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "reports" / "figures"
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e2e1dc"

plt.rcParams.update({
    "font.family": "Verdana", "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
})


def pipeline_diagram(path: Path):
    steps = [("Ingest\n", "PaySim-schema\nledger"), ("Features\n", "drain ratio,\nvelocity, z-score"),
             ("Anomaly\nmining", "IF · LOF ·\nXGBoost"), ("Local LLM\nagent", "Ollama + typed\nPandas tools"),
             ("Audit\nreport", "Pydantic-\nvalidated JSON")]
    fig, ax = plt.subplots(figsize=(7.2, 1.55))
    ax.set_xlim(0, 10); ax.set_ylim(0, 2); ax.axis("off")
    w, gap = 1.65, 0.4
    for i, (t, s) in enumerate(steps):
        x = 0.05 + i * (w + gap)
        hl = i == 3
        ax.add_patch(FancyBboxPatch((x, 0.2), w, 1.6, boxstyle="round,pad=0.02,rounding_size=0.12",
                                    fc="#e9f1fb" if hl else "#f5f5f3", ec=SERIES[0] if hl else GRID, lw=1.2))
        ax.text(x + w / 2, 1.3, t.strip() if "\n" in t.strip() else t.strip(), ha="center", va="center", fontsize=8, weight="bold", color=INK)
        ax.text(x + w / 2, 0.62, s, ha="center", va="center", fontsize=6.5, color=INK2)
        if i < len(steps) - 1:
            ax.annotate("", xy=(x + w + gap - 0.04, 1.0), xytext=(x + w + 0.04, 1.0),
                        arrowprops=dict(arrowstyle="->", color=INK2, lw=1))
    fig.savefig(path, dpi=220, bbox_inches="tight"); plt.close(fig)


def pipeline_diagram_vertical(path: Path):
    """Column-width (3.2 in) version of the pipeline for the two-column paper."""
    steps = [("Ingest", "PaySim transaction log", "Data"),
             ("Feature engineering", "drain ratio, 24h velocity, fan-in, z-score", "Mining phase (RQ1)"),
             ("Anomaly mining", "Isolation Forest · LOF · XGBoost", None),
             ("Top-1% alert queue", "ranked by Isolation Forest", None),
             ("Local LLM agent", "Qwen2.5 via Ollama + read-only Pandas tools", "Investigation phase (RQ2)"),
             ("Audit report", "schema-validated JSON for the analyst", None)]
    fig, ax = plt.subplots(figsize=(3.2, 4.3))
    n = len(steps)
    ax.set_xlim(0, 10); ax.set_ylim(0, n * 1.5); ax.axis("off")
    for i, (t, s, _) in enumerate(steps):
        y = (n - 1 - i) * 1.5 + 0.3
        hl = i >= 4
        ax.add_patch(FancyBboxPatch((0.2, y), 9.6, 1.0, boxstyle="round,pad=0.02,rounding_size=0.15",
                                    fc="#e9f1fb" if hl else "#f5f5f3", ec=SERIES[0] if hl else GRID, lw=1))
        ax.text(5, y + 0.68, t, ha="center", va="center", fontsize=8, weight="bold", color=INK)
        ax.text(5, y + 0.3, s, ha="center", va="center", fontsize=6.5, color=INK2)
        if i < n - 1:
            ax.annotate("", xy=(5, y - 0.47), xytext=(5, y - 0.03),
                        arrowprops=dict(arrowstyle="->", color=INK2, lw=0.9))
    fig.savefig(path, dpi=300, bbox_inches="tight", pad_inches=0.02); plt.close(fig)


def pr_curves(d, path: Path):
    fig, ax = plt.subplots(figsize=(3.4, 2.7))
    for i, (name, pts) in enumerate(d["pr_curves"].items()):
        ax.plot([p["recall"] for p in pts], [p["precision"] for p in pts], color=SERIES[i % 4], lw=1.6, label=name)
    ax.set_xlabel("Recall"); ax.set_ylabel("Precision"); ax.set_xlim(0, 1); ax.set_ylim(0, 1.02)
    ax.grid(color=GRID, lw=0.6); ax.legend(fontsize=6.5, frameon=False, loc="upper right")
    fig.savefig(path, dpi=220, bbox_inches="tight"); plt.close(fig)


def pr_auc_bars(d, path: Path):
    b = d["benchmarks"]
    fig, ax = plt.subplots(figsize=(3.4, 2.0))
    names = [x["name"] for x in b][::-1]; vals = [x["pr_auc"] for x in b][::-1]
    ax.barh(names, vals, color=SERIES[0], height=0.5)
    for y, v in enumerate(vals):
        ax.text(v + 0.02, y, f"{v:.3f}", va="center", fontsize=7, color=INK2)
    ax.set_xlim(0, 1.12); ax.set_xlabel("PR-AUC (test)"); ax.grid(axis="x", color=GRID, lw=0.6)
    fig.savefig(path, dpi=220, bbox_inches="tight"); plt.close(fig)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    d = json.loads((ROOT / "docs" / "data" / "results.json").read_text())
    pipeline_diagram(FIG / "pipeline.png")
    pipeline_diagram_vertical(FIG / "pipeline_vertical.png")
    pr_curves(d, FIG / "pr_curves.png")
    pr_auc_bars(d, FIG / "pr_auc.png")
    print("figures ->", FIG)


if __name__ == "__main__":
    main()
