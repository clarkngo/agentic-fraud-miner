"""Anomaly mining baselines: Isolation Forest, LOF, and a gradient-boosted
supervised reference (XGBoost, falling back to sklearn's HistGradientBoosting
when the XGBoost native library cannot load)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, IsolationForest
from sklearn.metrics import (
    average_precision_score,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.neighbors import LocalOutlierFactor
from sklearn.preprocessing import RobustScaler

try:  # libomp is required on macOS; keep the pipeline runnable without it
    from xgboost import XGBClassifier

    HAS_XGB = True
except Exception:  # noqa: BLE001 - any load failure means "not available"
    HAS_XGB = False


@dataclass
class ModelResult:
    name: str
    kind: str  # "unsupervised" | "supervised" | "hybrid"
    scores: np.ndarray = field(repr=False)
    fit_seconds: float
    score_ms_per_1k: float


def _timed(fn):
    t = time.perf_counter()
    out = fn()
    return out, time.perf_counter() - t


def run_isolation_forest(Xtr, Xte, contamination: float, seed: int = 42) -> ModelResult:
    model = IsolationForest(n_estimators=300, contamination=contamination, random_state=seed, n_jobs=-1)
    _, fit_s = _timed(lambda: model.fit(Xtr))
    scores, sc_s = _timed(lambda: -model.score_samples(Xte))
    return ModelResult("Isolation Forest", "unsupervised", scores, fit_s, sc_s / len(Xte) * 1e6)


def run_lof(Xtr, Xte, contamination: float) -> ModelResult:
    model = LocalOutlierFactor(n_neighbors=35, contamination=contamination, novelty=True, n_jobs=-1)
    _, fit_s = _timed(lambda: model.fit(Xtr))
    scores, sc_s = _timed(lambda: -model.score_samples(Xte))
    return ModelResult("Local Outlier Factor", "unsupervised", scores, fit_s, sc_s / len(Xte) * 1e6)


def run_gbdt(Xtr, ytr, Xte, seed: int = 42) -> ModelResult:
    pos_weight = float((ytr == 0).sum() / max((ytr == 1).sum(), 1))
    if HAS_XGB:
        name = "XGBoost"
        model = XGBClassifier(
            n_estimators=300, max_depth=4, learning_rate=0.08, subsample=0.9,
            scale_pos_weight=pos_weight, eval_metric="aucpr", random_state=seed, n_jobs=-1,
        )
    else:
        name = "HistGradientBoosting"
        model = HistGradientBoostingClassifier(
            max_iter=300, max_depth=4, learning_rate=0.08, class_weight="balanced", random_state=seed,
        )
    _, fit_s = _timed(lambda: model.fit(Xtr, ytr))
    scores, sc_s = _timed(lambda: model.predict_proba(Xte)[:, 1])
    return ModelResult(name, "supervised", scores, fit_s, sc_s / len(Xte) * 1e6)


def rank_normalise(s: np.ndarray) -> np.ndarray:
    return s.argsort().argsort() / max(len(s) - 1, 1)


def evaluate(y, scores, flag_rate: float) -> dict:
    """Threshold-free (PR-AUC, ROC-AUC) plus top-k metrics where k = flag_rate * n."""
    k = max(1, int(round(flag_rate * len(scores))))
    thresh = np.sort(scores)[-k]
    pred = (scores >= thresh).astype(int)
    return {
        "pr_auc": float(average_precision_score(y, scores)),
        "roc_auc": float(roc_auc_score(y, scores)),
        "precision": float(precision_score(y, pred, zero_division=0)),
        "recall": float(recall_score(y, pred, zero_division=0)),
        "f1": float(f1_score(y, pred, zero_division=0)),
        "flagged": int(pred.sum()),
    }


def pr_curve_points(y, scores, n: int = 60) -> list[dict]:
    p, r, _ = precision_recall_curve(y, scores)
    idx = np.unique(np.linspace(0, len(p) - 1, n).astype(int))
    return [{"recall": round(float(r[i]), 4), "precision": round(float(p[i]), 4)} for i in idx]


def scale(train, test, cols):
    sc = RobustScaler().fit(train[cols])
    return sc.transform(train[cols]), sc.transform(test[cols])
