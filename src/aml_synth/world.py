"""World model: regions, branches, customers and the transaction builder."""
from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass, field

from . import names

REGIONS = ["Yerevan", "Aragatsotn", "Ararat", "Armavir", "Gegharkunik", "Kotayk",
           "Lori", "Shirak", "Syunik", "Tavush", "Vayots Dzor"]
REGION_WEIGHTS = [0.30, 0.04, 0.09, 0.09, 0.08, 0.09, 0.09, 0.10, 0.05, 0.04, 0.03]
SEGMENTS = ["pensioner", "salaried", "migrant_family", "small_business", "student"]
SEGMENT_WEIGHTS = [0.30, 0.28, 0.17, 0.10, 0.15]
SENDER_COUNTRIES = ["RU", "US", "FR", "DE", "AE", "GE", "GR"]
CURRENCY_OF = {"RU": "RUB", "US": "USD", "FR": "EUR", "DE": "EUR", "AE": "USD", "GE": "USD", "GR": "EUR"}
RISK_BY_SEGMENT = {"pensioner": "low", "salaried": "low", "student": "low", "migrant_family": "medium", "small_business": "medium"}


@dataclass
class GenConfig:
    customers: int = 2000
    months: int = 12
    start: dt.date = dt.date(2025, 1, 1)
    seed: int = 42
    branches: int = 60
    threshold_amd: int = 2_000_000       # illustrative single-transaction reporting threshold; set to your jurisdiction's
    scenarios_per_typology: int | None = None   # default: about 0.4% of customers
    lookalikes_per_scenario: float = 3.0         # benign look-alikes per planted scenario
    dormant_share: float = 0.03

    def validate(self) -> None:
        if self.customers < 200:
            raise ValueError("customers must be at least 200 so that every typology can find eligible customers")
        if self.months < 6:
            raise ValueError("months must be at least 6 (dormant-account scenarios need history before the burst)")
        if self.branches < len(REGIONS):
            raise ValueError(f"branches must be at least {len(REGIONS)} (one per region)")

    @property
    def end(self) -> dt.date:
        year = self.start.year + (self.start.month - 1 + self.months) // 12
        month = (self.start.month - 1 + self.months) % 12 + 1
        return dt.date(year, month, 1) - dt.timedelta(days=1)

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1

    @property
    def per_typology(self) -> int:
        return self.scenarios_per_typology or max(3, round(self.customers * 0.004))


@dataclass
class World:
    cfg: GenConfig
    rng: object
    branches: list[dict] = field(default_factory=list)
    customers: list[dict] = field(default_factory=list)
    txns: list[dict] = field(default_factory=list)
    scenarios: list[dict] = field(default_factory=list)
    _available: set = field(default_factory=set)
    _scenario_no: dict = field(default_factory=lambda: {"suspicious": 0, "lookalike": 0})
    _transfer_no: int = 0

    # ---- lookups
    def by_id(self, cid: str) -> dict:
        return self._index[cid]

    def branch_in(self, region: str, exclude: str | None = None) -> str:
        options = [b["branch_id"] for b in self.branches if b["region"] == region and b["branch_id"] != exclude]
        return self.rng.choice(options or [b["branch_id"] for b in self.branches if b["region"] == region])

    def branch_region(self, branch_id: str) -> str:
        return self._branch_region[branch_id]

    def other_region_branch(self, region: str) -> str:
        others = [b["branch_id"] for b in self.branches if b["region"] != region]
        return self.rng.choice(others)

    # ---- customer picking (principals are exclusive across scenarios)
    def pick(self, segments: list[str] | None = None, k: int = 1) -> list[dict]:
        pool = [c for c in self.customers if c["customer_id"] in self._available
                and (segments is None or c["segment"] in segments) and not c["dormant"]]
        if len(pool) < k:
            pool = [c for c in self.customers if c["customer_id"] in self._available and not c["dormant"]]
        if len(pool) < k:
            raise ValueError("not enough unused customers; raise --customers or lower scenarios per typology")
        chosen = self.rng.sample(pool, k)
        for c in chosen:
            self._available.discard(c["customer_id"])
        return chosen

    def pick_dormant(self) -> dict | None:
        pool = [c for c in self.customers if c["dormant"] and c["customer_id"] in self._available]
        if not pool:
            return None
        c = self.rng.choice(pool)
        self._available.discard(c["customer_id"])
        return c

    def others(self, k: int, exclude: set[str]) -> list[dict]:
        """Non-exclusive participants (senders, beneficiaries): any active individual."""
        pool = [c for c in self.customers if c["customer_id"] not in exclude and not c["dormant"]
                and c["customer_type"] == "individual"]
        return self.rng.sample(pool, k)

    # ---- transaction builder
    def date_at(self, offset: int) -> dt.date:
        return self.cfg.start + dt.timedelta(days=max(0, min(self.cfg.days - 1, offset)))

    def add(self, day: dt.date, customer: dict, product: str, direction: str, amount: float, *,
            hour: int | None = None, minute: int | None = None, branch: str | None = None,
            channel: str = "counter", cp_id: str = "", cp_country: str = "AM", currency: str = "AMD",
            transfer_id: str = "", scenario: dict | None = None, kind: str = "") -> dict:
        rng = self.rng
        if channel == "counter":
            hour = rng.randint(9, 17) if hour is None else hour
        else:
            hour = rng.randint(7, 23) if hour is None else hour
        stamp = dt.datetime(day.year, day.month, day.day, min(hour, 23), rng.randint(0, 59) if minute is None else minute, rng.randint(0, 59))
        row = {
            "timestamp": stamp.strftime("%Y-%m-%d %H:%M:%S"),
            "customer_id": customer["customer_id"],
            "branch_id": branch or customer["home_branch_id"],
            "channel": channel,
            "product": product,
            "direction": direction,
            "amount_amd": int(round(amount / 100.0) * 100),
            "currency": currency,
            "counterparty_id": cp_id,
            "counterparty_country": cp_country,
            "transfer_id": transfer_id,
            "is_suspicious": 1 if kind == "suspicious" else 0,
            "typology": scenario["typology"] if scenario and kind == "suspicious" else "",
            "lookalike": scenario["typology"] if scenario and kind == "lookalike" else "",
            "scenario_id": scenario["scenario_id"] if scenario else "",
        }
        self.txns.append(row)
        return row

    def transfer(self, day: dt.date, sender: dict, receiver: dict, amount: float, *, scenario=None, kind="",
                 channel: str = "counter", hour: int | None = None) -> None:
        """A domestic transfer is recorded from both customers' side, linked by transfer_id."""
        self._transfer_no += 1
        tid = f"TR{self._transfer_no:07d}"
        minute = self.rng.randint(0, 59)
        h = hour if hour is not None else (self.rng.randint(9, 17) if channel == "counter" else self.rng.randint(7, 23))
        self.add(day, sender, "domestic_transfer", "out", amount, hour=h, minute=minute, channel=channel,
                 cp_id=receiver["customer_id"], transfer_id=tid, scenario=scenario, kind=kind)
        self.add(day, receiver, "domestic_transfer", "in", amount, hour=h, minute=minute, channel="counter" if channel == "counter" else "mobile",
                 branch=receiver["home_branch_id"], cp_id=sender["customer_id"], transfer_id=tid, scenario=scenario, kind=kind)

    def new_scenario(self, kind: str, typology: str, customers: list[dict], description: str) -> dict:
        self._scenario_no[kind] += 1
        prefix = "S" if kind == "suspicious" else "L"
        sc = {"scenario_id": f"{prefix}{self._scenario_no[kind]:04d}", "kind": kind, "typology": typology,
              "customer_ids": ";".join(sorted({c["customer_id"] for c in customers})), "description": description,
              "start": "", "end": "", "txn_count": 0, "total_amount_amd": 0}
        self.scenarios.append(sc)
        return sc

    def finish_scenarios(self) -> None:
        stats: dict[str, list] = {}
        for t in self.txns:
            if t["scenario_id"]:
                stats.setdefault(t["scenario_id"], []).append(t)
        for sc in self.scenarios:
            rows = stats.get(sc["scenario_id"], [])
            if rows:
                stamps = sorted(r["timestamp"] for r in rows)
                sc["start"], sc["end"] = stamps[0][:10], stamps[-1][:10]
                sc["txn_count"] = len(rows)
                sc["total_amount_amd"] = sum(r["amount_amd"] for r in rows if r["direction"] == "out" or r["product"] in ("cash_deposit", "pension_payout", "international_transfer", "utility_refund"))


def build_world(cfg: GenConfig, rng) -> World:
    cfg.validate()
    w = World(cfg, rng)
    for i in range(cfg.branches):
        region = REGIONS[i] if i < len(REGIONS) else rng.choices(REGIONS, REGION_WEIGHTS)[0]
        w.branches.append({"branch_id": f"BR{i + 1:03d}", "region": region,
                           "branch_type": "urban" if region in ("Yerevan", "Kotayk") or rng.random() < 0.25 else "rural"})
    w._branch_region = {b["branch_id"]: b["region"] for b in w.branches}
    for i in range(cfg.customers):
        segment = rng.choices(SEGMENTS, SEGMENT_WEIGHTS)[0]
        region = rng.choices(REGIONS, REGION_WEIGHTS)[0]
        if segment == "small_business":
            name, name_hy = names.company(rng)
            ctype = "legal_entity" if rng.random() < 0.5 else "individual"
            if ctype == "individual":
                name, name_hy = names.person(rng)
        else:
            name, name_hy = names.person(rng)
            ctype = "individual"
        expected = {
            "pensioner": rng.uniform(70_000, 160_000),
            "salaried": rng.uniform(180_000, 600_000),
            "migrant_family": rng.uniform(150_000, 500_000),
            "small_business": rng.uniform(1_500_000, 6_000_000),
            "student": rng.uniform(30_000, 100_000),
        }[segment]
        onboarding = cfg.start - dt.timedelta(days=rng.randint(30, 3000))
        w.customers.append({
            "customer_id": f"C{i + 1:05d}", "name": name, "name_hy": name_hy, "customer_type": ctype, "segment": segment,
            "region": region, "home_branch_id": w.branch_in(region), "onboarding_date": onboarding.isoformat(),
            "expected_monthly_amd": int(round(expected, -3)), "risk_rating": RISK_BY_SEGMENT[segment],
            "dormant": False,
        })
    needed = math.ceil(cfg.per_typology * (1 + cfg.lookalikes_per_scenario)) + 2
    n_dormant = max(round(cfg.customers * cfg.dormant_share), needed)
    for c in rng.sample(w.customers, min(n_dormant, len(w.customers) // 4)):
        c["dormant"] = True
    w._index = {c["customer_id"]: c for c in w.customers}
    w._available = {c["customer_id"] for c in w.customers}
    return w


def lognormal(rng, median: float, sigma: float = 0.5) -> float:
    return rng.lognormvariate(math.log(median), sigma)
