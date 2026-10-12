# Notebooks

Planned for the full study (after the prototype is approved):

- `01_eda.ipynb`: class imbalance, transaction-type mix, balance-drain distributions, temporal patterns
- `02_benchmark.ipynb`: IF / LOF / XGBoost across seeds with bootstrap CIs, on synthetic and full PaySim data
- `03_agent_eval.ipynb`: LLM vs. heuristic triage, model comparison, faithfulness of cited evidence

All notebooks will import from `src/` so that numbers match `python -m src.pipeline`.
