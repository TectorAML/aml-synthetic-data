"""Consistency checks on a generated dataset (also usable on edited copies)."""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

from .generate import BRANCH_FIELDS, CUSTOMER_FIELDS, SCENARIO_FIELDS, TXN_FIELDS


def _read(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def validate(directory: str | Path) -> list[str]:
    d = Path(directory)
    issues: list[str] = []
    needed = {"customers.csv": CUSTOMER_FIELDS, "branches.csv": BRANCH_FIELDS,
              "transactions.csv": TXN_FIELDS, "scenarios.csv": SCENARIO_FIELDS}
    data = {}
    for fname, fields in needed.items():
        path = d / fname
        if not path.exists():
            issues.append(f"missing file {fname}")
            continue
        rows = _read(path)
        missing = [f for f in fields if rows and f not in rows[0]]
        if missing:
            issues.append(f"{fname}: missing columns {missing}")
        data[fname] = rows
    if issues:
        return issues
    manifest = json.loads((d / "manifest.json").read_text(encoding="utf-8")) if (d / "manifest.json").exists() else {}
    start = manifest.get("config", {}).get("start", "0000-00-00")
    end = manifest.get("config", {}).get("end", "9999-99-99")

    customers = {c["customer_id"] for c in data["customers.csv"]}
    branches = {b["branch_id"] for b in data["branches.csv"]}
    if len(customers) != len(data["customers.csv"]):
        issues.append("duplicate customer_id")
    txns = data["transactions.csv"]
    ids = [t["txn_id"] for t in txns]
    if len(set(ids)) != len(ids):
        issues.append("duplicate txn_id")
    legs = defaultdict(list)
    by_scenario = defaultdict(list)
    scenario_ids = {s["scenario_id"]: s for s in data["scenarios.csv"]}
    for t in txns:
        if t["customer_id"] not in customers:
            issues.append(f"{t['txn_id']}: unknown customer {t['customer_id']}")
        if t["branch_id"] not in branches:
            issues.append(f"{t['txn_id']}: unknown branch {t['branch_id']}")
        if int(t["amount_amd"]) <= 0:
            issues.append(f"{t['txn_id']}: non-positive amount")
        if t["direction"] not in ("in", "out"):
            issues.append(f"{t['txn_id']}: bad direction")
        day = t["timestamp"][:10]
        if not (start <= day <= end):
            issues.append(f"{t['txn_id']}: {day} outside {start}..{end}")
        if t["is_suspicious"] == "1":
            if not t["typology"] or not t["scenario_id"].startswith("S"):
                issues.append(f"{t['txn_id']}: suspicious row without typology / S-scenario")
        elif t["typology"]:
            issues.append(f"{t['txn_id']}: typology set on a non-suspicious row")
        if t["scenario_id"]:
            if t["scenario_id"] not in scenario_ids:
                issues.append(f"{t['txn_id']}: unknown scenario {t['scenario_id']}")
            by_scenario[t["scenario_id"]].append(t)
        if t["transfer_id"]:
            legs[t["transfer_id"]].append(t)
    for tid, rows in legs.items():
        if len(rows) != 2 or {r["direction"] for r in rows} != {"in", "out"} or len({r["amount_amd"] for r in rows}) != 1:
            issues.append(f"{tid}: transfer legs are inconsistent")
    for sid, sc in scenario_ids.items():
        rows = by_scenario.get(sid, [])
        if not rows:
            issues.append(f"{sid}: scenario has no transactions")
            continue
        if len(rows) != int(sc["txn_count"]):
            issues.append(f"{sid}: txn_count {sc['txn_count']} != {len(rows)}")
        for cid in sc["customer_ids"].split(";"):
            if cid not in customers:
                issues.append(f"{sid}: unknown participant {cid}")
        flagged = {r["is_suspicious"] for r in rows}
        if sc["kind"] == "suspicious" and flagged != {"1"}:
            issues.append(f"{sid}: suspicious scenario with unlabelled rows")
        if sc["kind"] == "lookalike" and flagged != {"0"}:
            issues.append(f"{sid}: look-alike scenario with suspicious labels")
    return issues
