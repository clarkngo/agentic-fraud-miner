"""Data loading for agentic-fraud-miner.

Two sources share one schema (the PaySim schema of Lopez-Rojas et al., 2016):

* ``generate_synthetic`` - a small, seeded PaySim-style simulator used for the
  prototype, CI, and the public dashboard. No real customer data is involved.
* ``load_paysim`` - the real Kaggle PaySim CSV, if you have downloaded it to
  ``data/raw/`` (see ``data/README.md``).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

PAYSIM_COLUMNS = [
    "step", "type", "amount", "nameOrig", "oldbalanceOrg", "newbalanceOrig",
    "nameDest", "oldbalanceDest", "newbalanceDest", "isFraud",
]

TXN_TYPES = ["PAYMENT", "TRANSFER", "CASH_OUT", "CASH_IN", "DEBIT"]
TYPE_PROBS = [0.40, 0.10, 0.30, 0.17, 0.03]


def generate_synthetic(
    n_customers: int = 2500,
    n_steps: int = 720,
    fraud_accounts: int = 60,
    seed: int = 42,
) -> pd.DataFrame:
    """Simulate ~30 days (720 hourly steps) of mobile-money transactions.

    Legitimate behaviour: each customer transacts at a personal rate with a
    lognormal amount profile. Fraud behaviour mirrors the PaySim typology: an
    account is taken over, its balance is TRANSFERred to a mule, and the mule
    immediately CASH_OUTs. Some fraud is deliberately subtle (partial drains)
    so the task is not trivially separable.
    """
    rng = np.random.default_rng(seed)
    cust = [f"C{100000 + i}" for i in range(n_customers)]
    merchants = [f"M{200000 + i}" for i in range(400)]
    mules = [f"C{900000 + i}" for i in range(25)]
    agents = [f"C{800000 + i}" for i in range(50)]  # cash-out agents

    balance = dict(zip(cust, rng.lognormal(8.5, 1.2, n_customers)))
    balance.update({m: 0.0 for m in mules})
    rate = dict(zip(cust, rng.gamma(1.5, 0.012, n_customers)))  # txns / hour
    scale = dict(zip(cust, rng.lognormal(4.8, 0.9, n_customers)))

    rows: list[list] = []

    def record(step, ttype, amount, orig, dest, fraud):
        ob_o = balance.get(orig, 0.0)
        is_merchant = dest.startswith("M")
        if ttype == "CASH_IN":
            nb_o = ob_o + amount
        else:
            amount = min(amount, ob_o) if ttype in ("TRANSFER", "CASH_OUT") and not fraud else amount
            nb_o = max(ob_o - amount, 0.0)
        balance[orig] = nb_o
        ob_d = 0.0 if is_merchant else balance.get(dest, 0.0)
        nb_d = 0.0 if is_merchant else ob_d + (amount if ttype != "CASH_IN" else 0.0)
        if not is_merchant:
            balance[dest] = nb_d
        rows.append([step, ttype, round(amount, 2), orig, round(ob_o, 2), round(nb_o, 2),
                     dest, round(ob_d, 2), round(nb_d, 2), int(fraud)])

    # Legitimate traffic
    for step in range(n_steps):
        hour = step % 24
        diurnal = 0.35 if hour < 6 else 1.0
        active = [c for c in cust if rng.random() < rate[c] * diurnal]
        for c in active:
            ttype = rng.choice(TXN_TYPES, p=TYPE_PROBS)
            amt = float(rng.lognormal(np.log(scale[c]), 0.6))
            if ttype in ("PAYMENT", "DEBIT"):
                dest = merchants[rng.integers(len(merchants))]
            else:
                dest = cust[rng.integers(n_customers)]
                if dest == c:
                    continue
            record(step, ttype, amt, c, dest, False)

    # Fraud campaigns (account takeover -> transfer to mule -> cash out)
    victims = rng.choice(cust, fraud_accounts, replace=False)
    for v in victims:
        step = int(rng.integers(24, n_steps - 2))
        mule = mules[rng.integers(len(mules))]
        drain = 1.0 if rng.random() < 0.7 else float(rng.uniform(0.35, 0.8))
        n_bursts = 1 if rng.random() < 0.6 else int(rng.integers(2, 4))
        for b in range(n_bursts):
            amt = balance[v] * drain / (n_bursts - b) if drain < 1 else balance[v] / (n_bursts - b)
            if amt < 1:
                break
            record(step + b // 2, "TRANSFER", amt, v, mule, True)
            record(step + b // 2, "CASH_OUT", amt, mule, agents[rng.integers(len(agents))], True)

    df = pd.DataFrame(rows, columns=PAYSIM_COLUMNS)
    return df.sort_values(["step"], kind="stable").reset_index(drop=True)


def load_paysim(path: str | Path, nrows: int | None = None) -> pd.DataFrame:
    """Load the Kaggle PaySim CSV (``PS_20174392719_1491204439457_log.csv``)."""
    df = pd.read_csv(path, nrows=nrows)
    return df[PAYSIM_COLUMNS]


def load_dataset(source: str = "synthetic", path: str | None = None, **kw) -> pd.DataFrame:
    if source == "synthetic":
        return generate_synthetic(**kw)
    if source == "paysim":
        if not path:
            raise ValueError("--data-path is required for source=paysim")
        return load_paysim(path, nrows=kw.get("nrows"))
    raise ValueError(f"unknown source {source!r}")
