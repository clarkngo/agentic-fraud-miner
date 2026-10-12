"""Local LLM fraud-audit agent (Ollama + Pydantic structured tool calling).

The agent receives one anomaly candidate surfaced by the mining layer, inspects
the surrounding transaction history through a small *allow-listed* set of
Pandas tools, and returns an ``AuditReport`` whose JSON shape is enforced by
Ollama's constrained decoding (``format=<json schema>``) and then re-validated
by Pydantic.

Privacy design
--------------
* Inference runs on a local Ollama server - no transaction data leaves the host.
* Account identifiers are pseudonymised (keyed BLAKE2 hash) before they enter
  the prompt, tool results, or the published audit report. Tools accept the
  pseudonyms and resolve them internally.
* The model never executes arbitrary code: each tool is a fixed Pandas query
  with Pydantic-validated arguments, and results are capped in size.
* Tools only see transactions up to ``case.step + review_delay`` (an analyst
  reviewing an alert a few hours after it fired), never the full future.

Usage::

    ollama pull qwen2.5:7b
    python -m src.agent --demo            # audit the top 3 candidates
    python -m src.agent --demo --no-llm   # deterministic heuristic fallback
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from typing import Any, Callable, Literal

import pandas as pd
from pydantic import BaseModel, Field, ValidationError

DEFAULT_MODEL = "qwen2.5:7b"

# --------------------------------------------------------------------------
# Schemas
# --------------------------------------------------------------------------


class AnomalyCase(BaseModel):
    """A flagged transaction handed from the mining layer to the agent."""

    case_id: str
    txn_id: int
    step: int
    type: str
    amount: float
    origin: str = Field(description="pseudonymised origin account")
    destination: str = Field(description="pseudonymised destination account")
    origin_balance_before: float
    origin_balance_after: float
    model_scores: dict[str, float] = Field(description="0-1 rank-normalised scores per detector")
    top_signals: dict[str, float] = Field(description="most anomalous engineered features")


class GetAccountHistoryArgs(BaseModel):
    """Return the most recent transactions where the account is origin or destination."""

    account_id: str = Field(description="pseudonymised account id, e.g. acct_1a2b3c4d")
    last_n: int = Field(default=12, ge=1, le=40)


class GetAccountProfileArgs(BaseModel):
    """Summarise an account's prior behaviour: volume, typical amount, balance, types used."""

    account_id: str


class GetCounterpartyFlowArgs(BaseModel):
    """For a receiving account, report fan-in and whether funds were moved onward quickly
    (pass-through / mule behaviour)."""

    account_id: str
    window_steps: int = Field(default=6, ge=1, le=48)


class AggregateTransactionsArgs(BaseModel):
    """Allow-listed Pandas group-by over an account's outgoing transactions."""

    account_id: str
    group_by: Literal["type", "hour_of_day", "counterparty"]
    metric: Literal["count", "sum", "mean", "max"] = "sum"


class Evidence(BaseModel):
    signal: str = Field(description="feature name or tool used")
    observation: str = Field(description="concrete fact with numbers")
    weight: Literal["strong", "moderate", "weak"]


class AuditReport(BaseModel):
    case_id: str
    verdict: Literal["FRAUD", "SUSPICIOUS", "LEGITIMATE"]
    confidence: float = Field(ge=0.0, le=1.0)
    typology: Literal[
        "ACCOUNT_TAKEOVER_DRAIN", "MULE_CASH_OUT", "VELOCITY_BURST",
        "LEDGER_INCONSISTENCY", "UNUSUAL_AMOUNT", "NONE",
    ]
    summary: str = Field(description="two or three sentence plain-English explanation", max_length=600)
    evidence: list[Evidence] = Field(min_length=1, max_length=6)
    recommended_action: Literal["BLOCK_AND_ESCALATE", "REQUEST_HUMAN_REVIEW", "MONITOR", "CLEAR"]


class AuditResult(BaseModel):
    """AuditReport plus run metadata that the LLM does not control."""

    report: AuditReport
    engine: Literal["ollama", "heuristic"]
    model: str | None
    tool_trace: list[dict[str, Any]]
    latency_s: float
    validation_retries: int = 0


# --------------------------------------------------------------------------
# Tools
# --------------------------------------------------------------------------


class Pseudonymizer:
    def __init__(self, key: bytes = b"afm-local-salt"):
        self._key = key
        self._rev: dict[str, str] = {}

    def __call__(self, account: str) -> str:
        h = hashlib.blake2b(account.encode(), key=self._key, digest_size=4).hexdigest()
        alias = f"acct_{h}"
        self._rev[alias] = account
        return alias

    def resolve(self, alias: str) -> str:
        if alias not in self._rev:
            raise KeyError(f"unknown account id {alias!r}")
        return self._rev[alias]


class TransactionTools:
    """Fixed Pandas queries exposed to the agent. Every method returns JSON-able data."""

    MAX_ROWS = 40

    def __init__(self, txns: pd.DataFrame, pseudo: Pseudonymizer, as_of_step: int):
        self.df = txns[txns["step"] <= as_of_step]
        self.p = pseudo
        self.specs: dict[str, tuple[type[BaseModel], Callable[..., Any]]] = {
            "get_account_history": (GetAccountHistoryArgs, self.get_account_history),
            "get_account_profile": (GetAccountProfileArgs, self.get_account_profile),
            "get_counterparty_flow": (GetCounterpartyFlowArgs, self.get_counterparty_flow),
            "aggregate_transactions": (AggregateTransactionsArgs, self.aggregate_transactions),
        }

    # -- schema for the LLM ------------------------------------------------
    def ollama_tools(self) -> list[dict]:
        out = []
        for name, (schema, _) in self.specs.items():
            params = schema.model_json_schema()
            params.pop("title", None)
            out.append({
                "type": "function",
                "function": {"name": name, "description": schema.__doc__.strip(), "parameters": params},
            })
        return out

    def dispatch(self, name: str, raw_args: dict | str) -> Any:
        if name not in self.specs:
            return {"error": f"tool {name!r} is not allow-listed"}
        schema, fn = self.specs[name]
        try:
            args = schema.model_validate_json(raw_args) if isinstance(raw_args, str) else schema.model_validate(raw_args)
            return fn(args)
        except (ValidationError, KeyError) as e:
            return {"error": str(e)[:300]}

    # -- implementations ---------------------------------------------------
    def _rows(self, acct: str) -> pd.DataFrame:
        return self.df[(self.df["nameOrig"] == acct) | (self.df["nameDest"] == acct)]

    def get_account_history(self, a: GetAccountHistoryArgs):
        acct = self.p.resolve(a.account_id)
        rows = self._rows(acct).tail(min(a.last_n, self.MAX_ROWS))
        return [{
            "step": int(r.step), "type": r.type, "amount": round(r.amount, 2),
            "direction": "out" if r.nameOrig == acct else "in",
            "counterparty": self.p(r.nameDest if r.nameOrig == acct else r.nameOrig),
            "balance_before": round(r.oldbalanceOrg if r.nameOrig == acct else r.oldbalanceDest, 2),
            "balance_after": round(r.newbalanceOrig if r.nameOrig == acct else r.newbalanceDest, 2),
        } for r in rows.itertuples()]

    def get_account_profile(self, a: GetAccountProfileArgs):
        acct = self.p.resolve(a.account_id)
        out = self.df[self.df["nameOrig"] == acct]
        inn = self.df[self.df["nameDest"] == acct]
        if out.empty and inn.empty:
            return {"account_id": a.account_id, "note": "no history"}
        prior = out.iloc[:-1] if len(out) > 1 else out.iloc[:0]
        return {
            "account_id": a.account_id,
            "outgoing_txns": int(len(out)),
            "incoming_txns": int(len(inn)),
            "first_seen_step": int(min(out["step"].min() if len(out) else 1e9, inn["step"].min() if len(inn) else 1e9)),
            "prior_mean_amount": round(float(prior["amount"].mean()), 2) if len(prior) else None,
            "prior_max_amount": round(float(prior["amount"].max()), 2) if len(prior) else None,
            "types_used": out["type"].value_counts().to_dict(),
            "latest_balance": round(float(out["newbalanceOrig"].iloc[-1]), 2) if len(out) else None,
        }

    def get_counterparty_flow(self, a: GetCounterpartyFlowArgs):
        acct = self.p.resolve(a.account_id)
        inn = self.df[self.df["nameDest"] == acct]
        out = self.df[self.df["nameOrig"] == acct]
        onward = []
        for r in inn.itertuples():
            nxt = out[(out["step"] >= r.step) & (out["step"] <= r.step + a.window_steps)]
            if len(nxt):
                onward.append(round(float(nxt["amount"].sum() / max(r.amount, 1.0)), 3))
        return {
            "account_id": a.account_id,
            "incoming_txns": int(len(inn)),
            "distinct_senders": int(inn["nameOrig"].nunique()),
            "outgoing_types": out["type"].value_counts().to_dict(),
            "share_of_receipts_moved_onward_within_window": round(len(onward) / max(len(inn), 1), 3),
            "median_onward_ratio": float(pd.Series(onward).median()) if onward else 0.0,
        }

    def aggregate_transactions(self, a: AggregateTransactionsArgs):
        acct = self.p.resolve(a.account_id)
        out = self.df[self.df["nameOrig"] == acct].assign(hour_of_day=lambda d: d["step"] % 24)
        if out.empty:
            return {}
        key = {"type": "type", "hour_of_day": "hour_of_day", "counterparty": "nameDest"}[a.group_by]
        agg = out.groupby(key)["amount"].agg(a.metric).sort_values(ascending=False).head(10)
        if a.group_by == "counterparty":
            agg.index = [self.p(i) for i in agg.index]
        return {str(k): round(float(v), 2) for k, v in agg.items()}


# --------------------------------------------------------------------------
# Agent
# --------------------------------------------------------------------------

SYSTEM_PROMPT = """You are a financial-crime audit agent running fully on-premises.
You receive ONE transaction flagged by anomaly detectors. Investigate it with the
provided tools before deciding. Typical fraud typology in this ledger:
  * ACCOUNT_TAKEOVER_DRAIN - a TRANSFER that empties most/all of an account's balance,
    often far above that account's normal amounts.
  * MULE_CASH_OUT - a receiving account (often previously empty) that immediately
    CASH_OUTs what it received.
Normal customers make PAYMENTs and modest transfers consistent with their history.
Be evidence-driven: cite concrete numbers from tool results. Detector scores alone
are NOT proof - high scores with normal behaviour should be LEGITIMATE or SUSPICIOUS.
Account ids are pseudonyms; never try to guess real identities."""

FINAL_INSTRUCTION = """Investigation complete. Return ONLY the final audit report as JSON
matching the required schema. Use case_id "{case_id}"."""


class FraudAuditAgent:
    def __init__(
        self,
        txns: pd.DataFrame,
        model: str = DEFAULT_MODEL,
        host: str | None = None,
        max_tool_rounds: int = 4,
        review_delay_steps: int = 3,
        use_llm: bool = True,
    ):
        self.txns = txns
        self.model = model
        self.max_tool_rounds = max_tool_rounds
        self.review_delay = review_delay_steps
        self.pseudo = Pseudonymizer()
        self.use_llm = use_llm
        self.client = None
        if use_llm:
            import ollama

            self.client = ollama.Client(host=host) if host else ollama.Client()

    # -- case construction -------------------------------------------------
    def make_case(self, row: pd.Series, model_scores: dict[str, float], signals: dict[str, float]) -> AnomalyCase:
        return AnomalyCase(
            case_id=f"CASE-{int(row['txn_id']):06d}",
            txn_id=int(row["txn_id"]), step=int(row["step"]), type=row["type"],
            amount=round(float(row["amount"]), 2),
            origin=self.pseudo(row["nameOrig"]), destination=self.pseudo(row["nameDest"]),
            origin_balance_before=round(float(row["oldbalanceOrg"]), 2),
            origin_balance_after=round(float(row["newbalanceOrig"]), 2),
            model_scores={k: round(float(v), 4) for k, v in model_scores.items()},
            top_signals={k: round(float(v), 3) for k, v in signals.items()},
        )

    # -- entry point -------------------------------------------------------
    def audit(self, case: AnomalyCase) -> AuditResult:
        tools = TransactionTools(self.txns, self.pseudo, case.step + self.review_delay)
        if not self.use_llm:
            return self._heuristic(case, tools)
        return self._llm(case, tools)

    def _llm(self, case: AnomalyCase, tools: TransactionTools) -> AuditResult:
        t0 = time.perf_counter()
        trace: list[dict] = []
        messages: list[Any] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": "Flagged case:\n" + case.model_dump_json(indent=1)},
        ]
        opts = {"temperature": 0, "num_ctx": 8192}
        nudged = False
        for _ in range(self.max_tool_rounds):
            resp = self.client.chat(model=self.model, messages=messages, tools=tools.ollama_tools(), options=opts)
            msg = resp.message
            messages.append(msg)
            if not msg.tool_calls:
                if trace or nudged:
                    break
                nudged = True  # insist on at least one evidence-gathering call
                messages.append({"role": "user", "content": "Call at least one tool to gather evidence first."})
                continue
            for call in msg.tool_calls:
                name, args = call.function.name, call.function.arguments
                result = tools.dispatch(name, args)
                trace.append({"tool": name, "args": args, "result_preview": json.dumps(result)[:240]})
                messages.append({"role": "tool", "tool_name": name, "content": json.dumps(result)})

        messages.append({"role": "user", "content": FINAL_INSTRUCTION.format(case_id=case.case_id)})
        retries = 0
        while True:
            resp = self.client.chat(
                model=self.model, messages=messages, format=AuditReport.model_json_schema(), options=opts
            )
            try:
                report = AuditReport.model_validate_json(resp.message.content)
                break
            except ValidationError as e:
                retries += 1
                if retries > 2:
                    raise
                messages.append({"role": "user", "content": f"Schema validation failed: {e}. Fix and resend JSON only."})
        report.case_id = case.case_id  # never trust the model with identifiers
        return AuditResult(report=report, engine="ollama", model=self.model, tool_trace=trace,
                           latency_s=round(time.perf_counter() - t0, 2), validation_retries=retries)

    def _heuristic(self, case: AnomalyCase, tools: TransactionTools) -> AuditResult:
        """Deterministic rule-based auditor with the same tools and output schema.
        Used in CI / without Ollama, and as an ablation baseline."""
        t0 = time.perf_counter()
        trace = []

        def use(name, args):
            r = tools.dispatch(name, args)
            trace.append({"tool": name, "args": args, "result_preview": json.dumps(r)[:240]})
            return r

        prof = use("get_account_profile", {"account_id": case.origin})
        flow = use("get_counterparty_flow", {"account_id": case.destination, "window_steps": 6})
        drain = case.amount / max(case.origin_balance_before, 1.0)
        prior_max = prof.get("prior_max_amount") or 0.0
        onward = flow.get("share_of_receipts_moved_onward_within_window", 0.0)
        ev = [Evidence(signal="balance_drain_ratio", observation=f"transaction moves {drain:.0%} of the origin balance",
                       weight="strong" if drain > 0.9 else "moderate" if drain > 0.5 else "weak")]
        if prior_max:
            ev.append(Evidence(signal="get_account_profile",
                               observation=f"amount {case.amount:,.0f} vs prior max {prior_max:,.0f}",
                               weight="strong" if case.amount > 3 * prior_max else "weak"))
        ev.append(Evidence(signal="get_counterparty_flow",
                           observation=f"destination moved {onward:.0%} of receipts onward within 6 steps",
                           weight="strong" if onward > 0.6 else "weak"))
        points = (drain > 0.9) * 2 + (drain > 0.5) + (onward > 0.6) * 2 + (case.type in ("TRANSFER", "CASH_OUT"))
        if case.type == "CASH_OUT" and onward == 0 and prof.get("incoming_txns", 0) and drain > 0.9:
            points += 1  # possible mule leg
        verdict = "FRAUD" if points >= 4 else "SUSPICIOUS" if points >= 2 else "LEGITIMATE"
        typology = ("ACCOUNT_TAKEOVER_DRAIN" if case.type == "TRANSFER" and drain > 0.5 else
                    "MULE_CASH_OUT" if case.type == "CASH_OUT" and points >= 4 else
                    "UNUSUAL_AMOUNT" if verdict != "LEGITIMATE" else "NONE")
        report = AuditReport(
            case_id=case.case_id, verdict=verdict, confidence=round(min(0.95, 0.4 + 0.1 * points), 2),
            typology=typology,
            summary=f"Rule-based audit: {case.type} of {case.amount:,.0f} draining {drain:.0%} of the origin balance; "
                    f"destination pass-through rate {onward:.0%}.",
            evidence=ev,
            recommended_action={"FRAUD": "BLOCK_AND_ESCALATE", "SUSPICIOUS": "REQUEST_HUMAN_REVIEW",
                                "LEGITIMATE": "CLEAR"}[verdict],
        )
        return AuditResult(report=report, engine="heuristic", model=None, tool_trace=trace,
                           latency_s=round(time.perf_counter() - t0, 4))


def _demo(args):
    from src.data import generate_synthetic
    from src.features import build_features

    df = build_features(generate_synthetic())
    top = df.sort_values("balance_drain_ratio", ascending=False).head(args.n)
    agent = FraudAuditAgent(df, model=args.model, use_llm=not args.no_llm)
    for _, row in top.iterrows():
        case = agent.make_case(row, {"demo": 1.0}, {"balance_drain_ratio": row["balance_drain_ratio"]})
        res = agent.audit(case)
        print(res.model_dump_json(indent=2))
        print(f"ground truth isFraud={int(row['isFraud'])}\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--no-llm", action="store_true")
    a = ap.parse_args()
    if a.demo:
        _demo(a)
    else:
        ap.print_help()
