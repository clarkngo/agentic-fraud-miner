"""Behavioural feature engineering over PaySim-schema transactions.

All rolling features are computed strictly from an account's *prior*
transactions (``closed='left'`` windows / shifted expanding stats), so no
feature leaks information from the future of the row being scored.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

TYPE_DUMMIES = ["type_TRANSFER", "type_CASH_OUT", "type_PAYMENT", "type_CASH_IN", "type_DEBIT"]

FEATURES = [
    "log_amount",
    "balance_drain_ratio",
    "orig_zeroed",
    "orig_balance_error",
    "dest_balance_error",
    "dest_was_empty",
    "velocity_24h",
    "amount_zscore",
    "dest_fan_in_24h",
    "hour_of_day",
    *TYPE_DUMMIES,
]

FEATURE_DESCRIPTIONS = {
    "log_amount": "log(1 + amount)",
    "balance_drain_ratio": "amount / origin balance before the transaction (clipped to 0-1.5)",
    "orig_zeroed": "1 if the origin balance is emptied by this transaction",
    "orig_balance_error": "signed-log of (old - amount - new) origin balance; non-zero = ledger mismatch",
    "dest_balance_error": "signed-log of (old + amount - new) destination balance",
    "dest_was_empty": "1 if a non-merchant destination had zero balance before receipt",
    "velocity_24h": "number of transactions by the origin in the preceding 24 steps",
    "amount_zscore": "amount vs the origin's own prior mean/std (expanding window)",
    "dest_fan_in_24h": "transactions received by the destination in the preceding 24 steps",
    "hour_of_day": "step mod 24",
}


def _slog(x: pd.Series) -> pd.Series:
    return np.sign(x) * np.log1p(np.abs(x))


def _rolling_count(df: pd.DataFrame, key: str, window: int = 24) -> pd.Series:
    """Count of prior rows for the same ``key`` within ``window`` steps."""
    out = np.zeros(len(df), dtype=np.int32)
    for _, idx in df.groupby(key, sort=False).indices.items():
        steps = df["step"].to_numpy()[idx]
        lo = np.searchsorted(steps, steps - window, side="left")
        out[idx] = np.arange(len(idx)) - lo
    return pd.Series(out, index=df.index)


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.sort_values("step", kind="stable").reset_index(drop=True).copy()
    df["txn_id"] = np.arange(len(df))

    amt = df["amount"]
    df["log_amount"] = np.log1p(amt)
    df["balance_drain_ratio"] = (amt / (df["oldbalanceOrg"] + 1.0)).clip(0, 1.5)
    df["orig_zeroed"] = ((df["oldbalanceOrg"] > 0) & (df["newbalanceOrig"] <= 0.01)).astype(int)
    df["orig_balance_error"] = _slog(df["oldbalanceOrg"] - amt - df["newbalanceOrig"])
    is_merchant = df["nameDest"].str.startswith("M")
    df["dest_balance_error"] = _slog(
        np.where(is_merchant, 0.0, df["oldbalanceDest"] + amt - df["newbalanceDest"])
    )
    df["dest_was_empty"] = ((~is_merchant) & (df["oldbalanceDest"] <= 0.01)).astype(int)

    df["velocity_24h"] = _rolling_count(df, "nameOrig")
    df["dest_fan_in_24h"] = _rolling_count(df, "nameDest")

    g = df.groupby("nameOrig", sort=False)["amount"]
    prior_mean = g.transform(lambda s: s.shift().expanding().mean())
    prior_std = g.transform(lambda s: s.shift().expanding().std())
    df["amount_zscore"] = ((amt - prior_mean) / (prior_std + 1.0)).fillna(0.0).clip(-10, 50)

    df["hour_of_day"] = df["step"] % 24
    for t in TYPE_DUMMIES:
        df[t] = (df["type"] == t.removeprefix("type_")).astype(int)
    return df


def time_split(df: pd.DataFrame, train_frac: float = 0.7):
    """Chronological split: train on early steps, evaluate on later steps."""
    cut = df["step"].quantile(train_frac)
    return df[df["step"] <= cut].copy(), df[df["step"] > cut].copy()
