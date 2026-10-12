# Data

The prototype needs **no download**: `src/data.py` generates a seeded,
PaySim-schema synthetic ledger (~27k transactions, ~0.6% fraud) on the fly.

## Full study datasets (optional)

| Dataset | Rows | Fraud rate | Source |
|---|---|---|---|
| PaySim mobile-money simulation | 6.36M | 0.13% | https://www.kaggle.com/datasets/ealaxi/paysim1 |
| Credit Card Fraud Detection (ULB) | 284,807 | 0.17% | https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud |

With the [Kaggle CLI](https://github.com/Kaggle/kaggle-api) configured:

```bash
bash data/download.sh
python -m src.pipeline --source paysim --data-path data/raw/PS_20174392719_1491204439457_log.csv --nrows 500000
```

`data/raw/` is git-ignored. Never commit real transaction data.
