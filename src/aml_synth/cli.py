"""Command-line interface: generate, validate, describe."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import sys
from collections import Counter
from pathlib import Path

from .generate import DATA_DICTIONARY, generate, write_dataset
from .validate import validate
from .world import GenConfig


def _cmd_generate(args) -> int:
    cfg = GenConfig(customers=args.customers, months=args.months, seed=args.seed, branches=args.branches,
                    start=dt.date.fromisoformat(args.start), threshold_amd=args.threshold,
                    scenarios_per_typology=args.scenarios, lookalikes_per_scenario=args.lookalikes)
    try:
        world = generate(cfg)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    manifest = write_dataset(world, args.out)
    c = manifest["counts"]
    print(f"Wrote {args.out}: {c['customers']} customers, {c['transactions']} transactions, "
          f"{c['suspicious_scenarios']} suspicious scenarios ({c['suspicious_transactions']} labelled rows), "
          f"{c['lookalike_scenarios']} benign look-alikes")
    return 0


def _cmd_validate(args) -> int:
    issues = validate(args.directory)
    if issues:
        print(f"{len(issues)} issue(s):")
        for issue in issues[:50]:
            print("  -", issue)
        return 1
    print("OK: dataset is consistent")
    return 0


def _cmd_describe(args) -> int:
    d = Path(args.directory)
    with open(d / "transactions.csv", newline="", encoding="utf-8") as fh:
        txns = list(csv.DictReader(fh))
    with open(d / "scenarios.csv", newline="", encoding="utf-8") as fh:
        scenarios = list(csv.DictReader(fh))
    products = Counter(t["product"] for t in txns)
    print(f"{len(txns)} transactions")
    for product, n in products.most_common():
        print(f"  {product:22} {n}")
    print("scenarios by typology (suspicious / look-alike):")
    typ = Counter((s["typology"], s["kind"]) for s in scenarios)
    for name in sorted({s["typology"] for s in scenarios}):
        print(f"  {name:22} {typ[(name, 'suspicious')]:3} / {typ[(name, 'lookalike')]:3}")
    return 0


def _cmd_dictionary(args) -> int:
    print(DATA_DICTIONARY)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="aml-synth", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("generate", help="generate a dataset")
    p.add_argument("--customers", type=int, default=2000)
    p.add_argument("--months", type=int, default=12)
    p.add_argument("--start", default="2025-01-01", help="first day (YYYY-MM-DD)")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--branches", type=int, default=60)
    p.add_argument("--threshold", type=int, default=2_000_000, help="illustrative single-transaction threshold, AMD")
    p.add_argument("--scenarios", type=int, default=None, help="planted scenarios per typology (default: ~0.4%% of customers)")
    p.add_argument("--lookalikes", type=float, default=3.0, help="benign look-alikes per planted scenario")
    p.add_argument("--out", default="data")
    p.set_defaults(func=_cmd_generate)
    p = sub.add_parser("validate", help="check a dataset directory for consistency")
    p.add_argument("directory")
    p.set_defaults(func=_cmd_validate)
    p = sub.add_parser("describe", help="summarise a dataset directory")
    p.add_argument("directory")
    p.set_defaults(func=_cmd_describe)
    p = sub.add_parser("dictionary", help="print the data dictionary")
    p.set_defaults(func=_cmd_dictionary)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
