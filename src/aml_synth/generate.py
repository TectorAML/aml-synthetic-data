"""Orchestration: build the world, plant scenarios, write the dataset."""
from __future__ import annotations

import csv
import json
import math
import random
from pathlib import Path

from . import __version__
from .baseline import generate_baseline
from .typologies import TYPOLOGIES
from .world import GenConfig, World, build_world

CUSTOMER_FIELDS = ["customer_id", "name", "name_hy", "customer_type", "segment", "region", "home_branch_id",
                   "onboarding_date", "expected_monthly_amd", "risk_rating"]
BRANCH_FIELDS = ["branch_id", "region", "branch_type"]
TXN_FIELDS = ["txn_id", "timestamp", "customer_id", "branch_id", "channel", "product", "direction", "amount_amd",
              "currency", "counterparty_id", "counterparty_country", "transfer_id",
              "is_suspicious", "typology", "lookalike", "scenario_id"]
SCENARIO_FIELDS = ["scenario_id", "kind", "typology", "customer_ids", "start", "end", "txn_count", "total_amount_amd", "description"]


def generate(cfg: GenConfig | None = None) -> World:
    cfg = cfg or GenConfig()
    rng = random.Random(cfg.seed)
    w = build_world(cfg, rng)
    generate_baseline(w)
    n_susp = cfg.per_typology
    n_look = math.ceil(n_susp * cfg.lookalikes_per_scenario)
    for name, (suspicious, lookalike) in TYPOLOGIES.items():
        for _ in range(n_susp):
            suspicious(w)
        for _ in range(n_look):
            lookalike(w)
    w.txns.sort(key=lambda t: (t["timestamp"], t["customer_id"], t["product"]))
    for i, t in enumerate(w.txns, 1):
        t["txn_id"] = f"TX{i:08d}"
    w.finish_scenarios()
    return w


def _write(path: Path, fields: list[str], rows) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_dataset(w: World, out: str | Path) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    _write(out / "customers.csv", CUSTOMER_FIELDS, w.customers)
    _write(out / "branches.csv", BRANCH_FIELDS, w.branches)
    _write(out / "transactions.csv", TXN_FIELDS, w.txns)
    _write(out / "scenarios.csv", SCENARIO_FIELDS, w.scenarios)
    suspicious = [s for s in w.scenarios if s["kind"] == "suspicious"]
    manifest = {
        "generator": "aml-synthetic-data", "version": __version__, "synthetic": True,
        "config": {"customers": w.cfg.customers, "months": w.cfg.months, "start": w.cfg.start.isoformat(),
                   "end": w.cfg.end.isoformat(), "seed": w.cfg.seed, "branches": w.cfg.branches,
                   "threshold_amd": w.cfg.threshold_amd, "scenarios_per_typology": w.cfg.per_typology,
                   "lookalikes_per_scenario": w.cfg.lookalikes_per_scenario},
        "counts": {"customers": len(w.customers), "transactions": len(w.txns),
                   "suspicious_transactions": sum(t["is_suspicious"] for t in w.txns),
                   "suspicious_scenarios": len(suspicious), "lookalike_scenarios": len(w.scenarios) - len(suspicious)},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (out / "DATA_DICTIONARY.md").write_text(DATA_DICTIONARY, encoding="utf-8")
    return manifest


DATA_DICTIONARY = """# Data dictionary

All data is **synthetic**. Names are random combinations of common given names and surnames; any resemblance to a real person
or company is coincidental. Amounts are in Armenian dram (AMD). Money values are integers.

## customers.csv
| Column | Meaning |
|---|---|
| customer_id | `C00001` ... |
| name, name_hy | Name in Latin and Armenian script (individuals and fictional companies) |
| customer_type | `individual` or `legal_entity` |
| segment | `pensioner`, `salaried`, `migrant_family`, `small_business`, `student` |
| region, home_branch_id | Region (marz) and the branch where the customer was onboarded |
| onboarding_date | Date the relationship started |
| expected_monthly_amd | Expected monthly turnover declared at onboarding (the customer profile) |
| risk_rating | `low` / `medium` from the segment |

## branches.csv
`branch_id`, `region`, `branch_type` (`urban` / `rural`).

## transactions.csv
One row per customer **side** of a transaction. A transfer between two customers appears twice (one `out`, one `in`) with the same `transfer_id`.

| Column | Meaning |
|---|---|
| txn_id, timestamp | Unique id; local time `YYYY-MM-DD HH:MM:SS` |
| customer_id, branch_id, channel | Customer, branch where the operation took place, `counter` or `mobile` |
| product | `pension_payout`, `utility_payment`, `utility_refund`, `cash_deposit`, `cash_withdrawal`, `domestic_transfer`, `international_transfer` |
| direction | `in` (money to the customer) or `out` |
| amount_amd, currency | Amount in AMD; `currency` is the original currency label for international transfers |
| counterparty_id, counterparty_country | Other side: a customer id, an external id (`EXT...`, `EXTS...`, `EXTR...`) or an institution (`PENSION-FUND`, `UTILITY-CO`) |
| transfer_id | Links the two legs of a transfer between customers |
| is_suspicious | **Ground truth.** 1 if the row belongs to a planted suspicious scenario |
| typology | Typology of the planted scenario (empty when `is_suspicious` = 0) |
| lookalike | Typology a benign look-alike resembles (empty otherwise) |
| scenario_id | `S....` planted suspicious scenario, `L....` benign look-alike, empty for normal activity |

## scenarios.csv
`scenario_id`, `kind` (`suspicious` / `lookalike`), `typology`, `customer_ids` (`;` separated, every participant), `start`, `end`,
`txn_count`, `total_amount_amd`, `description`.

## Typologies
`structuring`, `fan_in_mule`, `fan_out`, `pass_through`, `dormant_wakeup`, `branch_hopping` (postal: the same pension paid at several regions' counters within hours),
`circular`, `overpayment_refund` (postal: large utility payment then refund), `profile_mismatch`.

## Notes
- The reporting threshold (`threshold_amd`) is **illustrative** and configurable; it is not a statement of any legal limit.
- Labels describe planted scenarios, not legal conclusions. Normal activity is `is_suspicious = 0` even if a rule would alert on it.
"""
