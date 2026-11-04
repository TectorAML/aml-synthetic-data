import csv
import hashlib
from collections import defaultdict

import pytest

from aml_synth import GenConfig, generate, write_dataset
from aml_synth.typologies import TYPOLOGIES
from aml_synth.validate import validate


@pytest.fixture(scope="module")
def world():
    return generate(GenConfig(customers=400, months=8, seed=11))


def test_deterministic_for_a_seed(tmp_path):
    cfg = GenConfig(customers=200, months=6, seed=5)
    digests = []
    for name in ("a", "b"):
        write_dataset(generate(cfg), tmp_path / name)
        digests.append(hashlib.sha256((tmp_path / name / "transactions.csv").read_bytes()).hexdigest())
    assert digests[0] == digests[1]
    other = tmp_path / "c"
    write_dataset(generate(GenConfig(customers=200, months=6, seed=6)), other)
    assert hashlib.sha256((other / "transactions.csv").read_bytes()).hexdigest() != digests[0]


def test_written_dataset_validates(world, tmp_path):
    write_dataset(world, tmp_path)
    assert validate(tmp_path) == []
    for name in ("customers.csv", "branches.csv", "transactions.csv", "scenarios.csv", "manifest.json", "DATA_DICTIONARY.md"):
        assert (tmp_path / name).exists()


def test_validator_catches_tampering(world, tmp_path):
    write_dataset(world, tmp_path)
    path = tmp_path / "transactions.csv"
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    rows[0]["customer_id"] = "C99999"
    rows[1]["amount_amd"] = "-5"
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    issues = validate(tmp_path)
    assert any("unknown customer" in i for i in issues)
    assert any("non-positive" in i for i in issues)


def test_every_typology_is_planted_with_lookalikes(world):
    suspicious = {s["typology"] for s in world.scenarios if s["kind"] == "suspicious"}
    lookalike = {s["typology"] for s in world.scenarios if s["kind"] == "lookalike"}
    assert suspicious == lookalike == set(TYPOLOGIES)
    n_s = sum(s["kind"] == "suspicious" for s in world.scenarios)
    n_l = len(world.scenarios) - n_s
    assert n_l == 3 * n_s


def test_labels_are_consistent(world):
    for t in world.txns:
        if t["is_suspicious"]:
            assert t["typology"] and t["scenario_id"].startswith("S") and not t["lookalike"]
        if t["lookalike"]:
            assert not t["is_suspicious"] and t["scenario_id"].startswith("L")
    share = sum(t["is_suspicious"] for t in world.txns) / len(world.txns)
    assert 0.001 < share < 0.05


def test_structuring_is_just_below_threshold(world):
    T = world.cfg.threshold_amd
    amounts = [t["amount_amd"] for t in world.txns if t["typology"] == "structuring"]
    assert amounts and all(0.84 * T <= a < T for a in amounts)


def test_branch_hopping_uses_several_regions_on_one_day(world):
    regions = {b["branch_id"]: b["region"] for b in world.branches}
    per_day = defaultdict(set)
    for t in world.txns:
        if t["typology"] == "branch_hopping":
            per_day[(t["customer_id"], t["timestamp"][:10])].add(regions[t["branch_id"]])
    assert per_day and all(len(v) >= 2 for v in per_day.values())


def test_dormant_customers_are_silent_before_the_burst(world):
    ids = {t["customer_id"] for t in world.txns if t["typology"] == "dormant_wakeup"}
    assert ids
    cutoff = world.cfg.days - 61
    start = world.cfg.start
    for cid in ids:
        late = [t for t in world.txns if t["customer_id"] == cid and t["scenario_id"] == ""]
        for t in late:
            day = (__import__("datetime").datetime.strptime(t["timestamp"][:10], "%Y-%m-%d").date() - start).days
            assert day < 62          # only the two active months at the start


def test_pass_through_returns_most_of_the_money(world):
    by_customer = defaultdict(lambda: {"in": 0, "out": 0})
    for t in world.txns:
        if t["typology"] == "pass_through":
            by_customer[t["customer_id"]][t["direction"]] += t["amount_amd"]
    assert by_customer and all(v["out"] >= 0.89 * v["in"] for v in by_customer.values())


def test_transfers_are_recorded_on_both_sides(world):
    legs = defaultdict(list)
    for t in world.txns:
        if t["transfer_id"]:
            legs[t["transfer_id"]].append(t)
    assert legs and all(len(v) == 2 for v in legs.values())


def test_rejects_unusable_configuration():
    with pytest.raises(ValueError):
        generate(GenConfig(customers=50))
    with pytest.raises(ValueError):
        generate(GenConfig(months=3))
