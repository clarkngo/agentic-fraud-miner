"""End-to-end experiment: data -> features -> anomaly mining -> agentic audit -> results.json.

    python -m src.pipeline                       # synthetic data, qwen2.5:7b, 16 audited cases
    python -m src.pipeline --no-llm              # heuristic agent only (CI-safe)
    python -m src.pipeline --source paysim --data-path data/raw/paysim.csv --nrows 300000

The JSON written to ``docs/data/results.json`` drives the GitHub Pages
dashboard, the HTML slides, and the local DOCX/PPTX builders.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

import numpy as np

from src import models as M
from src.agent import DEFAULT_MODEL, FraudAuditAgent
from src.data import load_dataset
from src.features import FEATURE_DESCRIPTIONS, FEATURES, build_features, time_split

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "data" / "results.json"


def prf(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    tp = int(((y_pred == 1) & (y_true == 1)).sum())
    fp = int(((y_pred == 1) & (y_true == 0)).sum())
    fn = int(((y_pred == 0) & (y_true == 1)).sum())
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {"precision": p, "recall": r, "f1": 2 * p * r / (p + r) if p + r else 0.0, "tp": tp, "fp": fp, "fn": fn}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="synthetic", choices=["synthetic", "paysim"])
    ap.add_argument("--data-path")
    ap.add_argument("--nrows", type=int)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--review", type=int, default=16, help="cases the agent audits")
    ap.add_argument("--flag-rate", type=float, default=0.01, help="top-k alert budget as share of test set")
    ap.add_argument("--no-llm", action="store_true")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)

    print("[1/5] loading data")
    raw = load_dataset(a.source, a.data_path, **({"nrows": a.nrows} if a.nrows else {}))
    df = build_features(raw)
    train, test = time_split(df)
    ytr, yte = train["isFraud"].to_numpy(), test["isFraud"].to_numpy()
    Xtr, Xte = M.scale(train, test, FEATURES)
    contamination = max(float(ytr.mean()), 0.001)
    print(f"      {len(df):,} txns | fraud rate {df.isFraud.mean():.3%} | train {len(train):,} / test {len(test):,}")

    print("[2/5] mining anomalies")
    results = [
        M.run_isolation_forest(Xtr, Xte, contamination),
        M.run_lof(Xtr, Xte, contamination),
        M.run_gbdt(Xtr, ytr, Xte),
    ]
    rn = {r.name: M.rank_normalise(r.scores) for r in results}
    # Label-free ensemble: what an organisation without fraud labels would deploy.
    ens = (rn["Isolation Forest"] + rn["Local Outlier Factor"]) / 2
    results.append(M.ModelResult("IF + LOF ensemble", "unsupervised", ens, 0.0, 0.0))

    bench = []
    for r in results:
        row = {"name": r.name, "kind": r.kind, **M.evaluate(yte, r.scores, a.flag_rate),
               "fit_seconds": round(r.fit_seconds, 3), "score_ms_per_1k": round(r.score_ms_per_1k, 3)}
        bench.append(row)
        print(f"      {r.name:<24} PR-AUC {row['pr_auc']:.3f}  F1@{a.flag_rate:.0%} {row['f1']:.3f}")

    # The alert queue comes from Isolation Forest: label-free (deployable without
    # fraud labels) and the strongest unsupervised detector in our benchmark.
    print(f"[3/5] agentic audit of top {a.review} Isolation Forest candidates")
    test = test.assign(queue_score=rn["Isolation Forest"], **{f"score_{k}": v for k, v in rn.items()})
    queue = test.sort_values("queue_score", ascending=False).head(max(a.review, 40))
    med = train[FEATURES].median()
    iqr = (train[FEATURES].quantile(0.75) - train[FEATURES].quantile(0.25)).replace(0, 1)

    heur = FraudAuditAgent(df, use_llm=False)
    llm = None if a.no_llm else FraudAuditAgent(df, model=a.model, use_llm=True)
    if llm:
        llm.pseudo = heur.pseudo  # same pseudonyms across engines

    cases = []
    for rank, (_, row) in enumerate(queue.iterrows(), start=1):
        dev = ((row[FEATURES] - med) / iqr).abs().sort_values(ascending=False)
        signals = {f: float(row[f]) for f in dev.index[:4]}
        scores = {k: float(row[f"score_{k}"]) for k in rn}
        case = heur.make_case(row, scores, signals)
        entry = {"rank": rank, "case": case.model_dump(), "is_fraud": int(row["isFraud"]),
                 "queue_score": round(float(row["queue_score"]), 4)}
        if rank <= a.review:
            entry["heuristic"] = heur.audit(case).model_dump()
            if llm:
                res = llm.audit(case)
                entry["llm"] = res.model_dump()
                print(f"      #{rank:<2} {case.case_id} truth={entry['is_fraud']} "
                      f"llm={res.report.verdict:<10} ({res.latency_s:.1f}s)")
        cases.append(entry)

    print("[4/5] scoring the review queue")
    reviewed = [c for c in cases if "heuristic" in c]
    y_q = np.array([c["is_fraud"] for c in reviewed])
    queue_eval = {"n": len(reviewed), "positives": int(y_q.sum()),
                  "detector_only": prf(y_q, np.ones_like(y_q))}
    for eng in ("heuristic", "llm"):
        if reviewed and eng in reviewed[0]:
            # Positive = verdict FRAUD. SUSPICIOUS cases are routed to a human
            # analyst and counted separately as escalations.
            verdicts = [c[eng]["report"]["verdict"] for c in reviewed]
            pred = np.array([v == "FRAUD" for v in verdicts]).astype(int)
            queue_eval[eng] = {**prf(y_q, pred),
                               "escalated": verdicts.count("SUSPICIOUS"),
                               "lenient_fraud_or_suspicious": prf(y_q, np.array([v != "LEGITIMATE" for v in verdicts]).astype(int)),
                               "mean_latency_s": float(np.mean([c[eng]["latency_s"] for c in reviewed])),
                               "mean_tool_calls": float(np.mean([len(c[eng]["tool_trace"]) for c in reviewed]))}

    print("[5/5] writing", a.out)
    payload = {
        "meta": {
            "title": "Agentic Fraud Mining",
            "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
            "source": a.source, "n_txns": int(len(df)), "fraud_rate": float(df.isFraud.mean()),
            "n_train": int(len(train)), "n_test": int(len(test)), "test_frauds": int(yte.sum()),
            "flag_rate": a.flag_rate, "llm_model": None if a.no_llm else a.model,
            "gbdt_backend": "xgboost" if M.HAS_XGB else "sklearn-hgb",
        },
        "features": [{"name": f, "description": FEATURE_DESCRIPTIONS.get(f, "one-hot transaction type")} for f in FEATURES],
        "benchmarks": bench,
        "pr_curves": {r.name: M.pr_curve_points(yte, r.scores) for r in results},
        "review_queue": queue_eval,
        "cases": cases,
    }
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(payload, indent=1, default=float))
    print(json.dumps(queue_eval, indent=1, default=float))


if __name__ == "__main__":
    main()
