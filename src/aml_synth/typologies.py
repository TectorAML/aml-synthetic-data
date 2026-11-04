"""Planted money-laundering typologies and their benign look-alikes.

Every ``*_suspicious`` function plants one labelled scenario. Every ``*_lookalike`` function
plants a *legitimate* scenario that resembles it on the surface, because a monitoring rule that
cannot tell them apart produces false alerts, and that is what tuning is about.
"""
from __future__ import annotations

import datetime as dt

from .world import CURRENCY_OF, World

U = "suspicious"
L = "lookalike"


def _off(w: World, span: int) -> int:
    return w.rng.randint(30, max(31, w.cfg.days - span - 3))


def _wd(day: dt.date) -> dt.date:
    while day.weekday() >= 5:
        day += dt.timedelta(days=1)
    return day


def _at(w: World, offset: int) -> dt.date:
    return min(_wd(w.date_at(offset)), w.cfg.end)


def _k(amount: float) -> float:
    return round(amount, -3)


# ------------------------------------------------------------------ structuring
def structuring_suspicious(w: World) -> bool:
    rng, T = w.rng, w.cfg.threshold_amd
    (c,) = w.pick(["small_business", "salaried"], 1)
    sc = w.new_scenario(U, "structuring", [c], "Repeated cash deposits just below the reporting threshold over a few days, spread over several branches.")
    n, span = rng.randint(5, 9), rng.randint(3, 10)
    off = _off(w, span)
    branches = [c["home_branch_id"]] + [w.branch_in(c["region"]) for _ in range(rng.randint(0, 2))]
    for _ in range(n):
        w.add(_at(w, off + rng.randint(0, span)), c, "cash_deposit", "in", _k(T * rng.uniform(0.85, 0.99)),
              branch=rng.choice(branches), scenario=sc, kind=U)
    return True


def structuring_lookalike(w: World) -> bool:
    rng, T = w.rng, w.cfg.threshold_amd
    (c,) = w.pick(["small_business"], 1)
    sc = w.new_scenario(L, "structuring", [c], "Shop takings deposited several times a week, often close to (never above) the threshold; steady for months.")
    weeks = rng.randint(6, 10)
    off = _off(w, weeks * 7)
    for wk in range(weeks):
        for _ in range(rng.randint(2, 4)):
            w.add(_at(w, off + wk * 7 + rng.randint(0, 4)), c, "cash_deposit", "in", _k(T * rng.uniform(0.55, 0.97)), scenario=sc, kind=L)
    return True


# ---------------------------------------------------------------------- fan-in
def fan_in_mule_suspicious(w: World) -> bool:
    rng = w.rng
    (mule,) = w.pick(["salaried", "student", "migrant_family"], 1)
    senders = w.others(rng.randint(8, 15), {mule["customer_id"]})
    sc = w.new_scenario(U, "fan_in_mule", [mule] + senders, "Many unrelated customers send to one account within days; the balance is withdrawn in cash almost at once.")
    off = _off(w, 7)
    total = 0.0
    for s in senders:
        amount = _k(rng.uniform(50_000, 300_000))
        total += amount
        w.transfer(_at(w, off + rng.randint(0, 4)), s, mule, amount, scenario=sc, kind=U, channel=rng.choice(["counter", "mobile"]))
    remaining = total * rng.uniform(0.88, 0.97)
    for i in range(rng.randint(2, 3)):
        part = remaining / 3 if i < 2 else remaining - 2 * (remaining / 3)
        w.add(_at(w, off + 5 + i), mule, "cash_withdrawal", "out", _k(part), branch=w.branch_in(mule["region"]), scenario=sc, kind=U)
    return True


def fan_in_mule_lookalike(w: World) -> bool:
    rng = w.rng
    (c,) = w.pick(["salaried"], 1)
    givers = w.others(rng.randint(8, 14), {c["customer_id"]})
    sc = w.new_scenario(L, "fan_in_mule", [c] + givers, "Family and friends contribute to a wedding or a fundraiser; only a small part is withdrawn over the next weeks.")
    off = _off(w, 30)
    total = 0.0
    for g in givers:
        amount = _k(rng.uniform(50_000, 200_000))
        total += amount
        w.transfer(_at(w, off + rng.randint(0, 2)), g, c, amount, scenario=sc, kind=L, channel=rng.choice(["counter", "mobile"]))
    for i in range(rng.randint(2, 4)):
        w.add(_at(w, off + 4 + i * 6), c, "cash_withdrawal", "out", _k(total * rng.uniform(0.04, 0.1)), scenario=sc, kind=L)
    return True


# ---------------------------------------------------------------------- fan-out
def fan_out_suspicious(w: World) -> bool:
    rng = w.rng
    (c,) = w.pick(["migrant_family", "salaried"], 1)
    big = _k(c["expected_monthly_amd"] * rng.uniform(8, 15))
    receivers = w.others(rng.randint(6, 12), {c["customer_id"]})
    sc = w.new_scenario(U, "fan_out", [c] + receivers, "A large international transfer arrives and is split among many different recipients within days.")
    off = _off(w, 5)
    country = rng.choice(["RU", "AE", "US"])
    w.add(_at(w, off), c, "international_transfer", "in", big, cp_id=f"EXTS{rng.randint(10000, 99999)}", cp_country=country, currency=CURRENCY_OF[country], scenario=sc, kind=U)
    for r in receivers:
        w.transfer(_at(w, off + rng.randint(0, 2)), c, r, _k(big * 0.95 / len(receivers) * rng.uniform(0.8, 1.2)), scenario=sc, kind=U, channel=rng.choice(["counter", "mobile"]))
    return True


def fan_out_lookalike(w: World) -> bool:
    rng, T = w.rng, w.cfg.threshold_amd
    (c,) = w.pick(["small_business"], 1)
    staff = w.others(rng.randint(6, 12), {c["customer_id"]})
    sc = w.new_scenario(L, "fan_out", [c] + staff, "Monthly payroll: the business funds its account and pays salaries to many employees on the same days.")
    off = _off(w, 100)
    for m in range(3):
        base = off + m * 30
        w.add(_at(w, base), c, "cash_deposit", "in", _k(T * rng.uniform(0.7, 0.9)), scenario=sc, kind=L)
        for s in staff:
            w.transfer(_at(w, base + rng.randint(0, 1)), c, s, _k(rng.uniform(120_000, 300_000)), scenario=sc, kind=L, channel="mobile")
    return True


# ----------------------------------------------------------------- pass-through
def pass_through_suspicious(w: World) -> bool:
    rng = w.rng
    (c,) = w.pick(["migrant_family", "salaried"], 1)
    sc = w.new_scenario(U, "pass_through", [c], "International transfers in, almost the full amount sent abroad again within one to two days, repeatedly.")
    off = _off(w, 30)
    for r in range(rng.randint(2, 3)):
        day = off + r * rng.randint(3, 10)
        amount = _k(rng.uniform(300_000, 3_000_000))
        cin, cout = rng.sample(["RU", "AE", "US", "TR", "GE"], 2)
        w.add(_at(w, day), c, "international_transfer", "in", amount, cp_id=f"EXTS{rng.randint(10000, 99999)}", cp_country=cin, currency=CURRENCY_OF.get(cin, "USD"), scenario=sc, kind=U)
        w.add(_at(w, day + rng.randint(1, 2)), c, "international_transfer", "out", _k(amount * rng.uniform(0.90, 0.98)), cp_id=f"EXTR{rng.randint(10000, 99999)}", cp_country=cout, currency=CURRENCY_OF.get(cout, "USD"), scenario=sc, kind=U)
    return True


def pass_through_lookalike(w: World) -> bool:
    rng = w.rng
    (c,) = w.pick(["migrant_family"], 1)
    (relative,) = w.others(1, {c["customer_id"]})
    sc = w.new_scenario(L, "pass_through", [c, relative], "A remittance is forwarded almost in full to a relative in another town (one-off).")
    off = _off(w, 5)
    amount = _k(rng.uniform(200_000, 600_000))
    country = rng.choice(["RU", "US", "FR"])
    w.add(_at(w, off), c, "international_transfer", "in", amount, cp_id=f"EXTS{rng.randint(10000, 99999)}", cp_country=country, currency=CURRENCY_OF[country], scenario=sc, kind=L)
    w.transfer(_at(w, off + rng.randint(1, 2)), c, relative, _k(amount * rng.uniform(0.93, 0.97)), scenario=sc, kind=L)
    return True


# ------------------------------------------------------------------ dormant
def dormant_wakeup_suspicious(w: World) -> bool:
    rng = w.rng
    c = w.pick_dormant()
    if c is None:
        return False
    sc = w.new_scenario(U, "dormant_wakeup", [c], "An account silent for many months suddenly receives and moves a large sum within days.")
    off = rng.randint(max(30, w.cfg.days - 60), w.cfg.days - 8)
    target = max(25 * c["expected_monthly_amd"], 1_500_000)
    n_in = rng.randint(2, 4)
    for i in range(n_in):
        w.add(_at(w, off + i), c, "cash_deposit", "in", _k(min(target / n_in, 0.95 * w.cfg.threshold_amd)), scenario=sc, kind=U)
    for i in range(rng.randint(2, 4)):
        w.add(_at(w, off + n_in + i), c, "cash_withdrawal", "out", _k(target * 0.9 / 3), branch=w.branch_in(c["region"]), scenario=sc, kind=U)
    return True


def dormant_wakeup_lookalike(w: World) -> bool:
    rng = w.rng
    c = w.pick_dormant()
    if c is None:
        return False
    sc = w.new_scenario(L, "dormant_wakeup", [c], "A customer back from abroad reactivates an old account with a modest deposit and bill payments.")
    off = rng.randint(max(30, w.cfg.days - 60), w.cfg.days - 8)
    w.add(_at(w, off), c, "cash_deposit", "in", _k(c["expected_monthly_amd"] * rng.uniform(1.5, 3)), scenario=sc, kind=L)
    for i in range(rng.randint(1, 2)):
        w.add(_at(w, off + 2 + i), c, "utility_payment", "out", _k(rng.uniform(8_000, 25_000)), scenario=sc, kind=L)
    return True


# ------------------------------------------------------------ branch hopping
def branch_hopping_suspicious(w: World) -> bool:
    rng = w.rng
    (c,) = w.pick(["pensioner"], 1)
    sc = w.new_scenario(U, "branch_hopping", [c], "The same pension is paid out at counters in several regions within hours (document or identity misuse).")
    for _ in range(rng.randint(2, 4)):
        day = _at(w, _off(w, 3))
        regions = rng.sample([r for r in {b["region"] for b in w.branches}], rng.randint(2, 4))
        hour = rng.randint(9, 12)
        for i, region in enumerate(regions):
            w.add(day, c, "pension_payout", "in", _k(c["expected_monthly_amd"] * rng.uniform(0.95, 1.05)), hour=hour + i, branch=w.branch_in(region), cp_id="PENSION-FUND", scenario=sc, kind=U)
    return True


def branch_hopping_lookalike(w: World) -> bool:
    rng = w.rng
    (c,) = w.pick(["pensioner"], 1)
    sc = w.new_scenario(L, "branch_hopping", [c], "A pensioner who moved collects the old month's pension at the old branch and the new month's at the new branch, on consecutive days.")
    day = _off(w, 3)
    w.add(_at(w, day), c, "pension_payout", "in", _k(c["expected_monthly_amd"]), branch=c["home_branch_id"], cp_id="PENSION-FUND", scenario=sc, kind=L)
    w.add(_at(w, day + 1), c, "pension_payout", "in", _k(c["expected_monthly_amd"]), branch=w.other_region_branch(c["region"]), cp_id="PENSION-FUND", scenario=sc, kind=L)
    return True


# ---------------------------------------------------------------- circular
def circular_suspicious(w: World) -> bool:
    rng = w.rng
    ring = w.pick(None, rng.randint(3, 5))
    sc = w.new_scenario(U, "circular", ring, "Funds travel around a closed ring of accounts and come back almost unchanged, twice.")
    off = _off(w, 8)
    amount = rng.uniform(400_000, 1_500_000)
    step = 0
    for rnd in range(2):
        for i in range(len(ring)):
            w.transfer(_at(w, off + rnd * 3 + i // 2), ring[i], ring[(i + 1) % len(ring)], _k(amount * 0.985 ** step), scenario=sc, kind=U, channel=rng.choice(["counter", "mobile"]))
            step += 1
    return True


def circular_lookalike(w: World) -> bool:
    rng = w.rng
    a, b = w.pick(None, 2)
    sc = w.new_scenario(L, "circular", [a, b], "A private loan between relatives repaid in full some weeks later.")
    off = _off(w, 45)
    amount = _k(rng.uniform(300_000, 900_000))
    w.transfer(_at(w, off), a, b, amount, scenario=sc, kind=L)
    w.transfer(_at(w, off + rng.randint(15, 40)), b, a, amount, scenario=sc, kind=L)
    return True


# ------------------------------------------------------ overpayment / refund
def overpayment_refund_suspicious(w: World) -> bool:
    rng = w.rng
    (c,) = w.pick(None, 1)
    sc = w.new_scenario(U, "overpayment_refund", [c], "A large cash utility payment far above any bill is followed by a refund to the customer's account.")
    off = _off(w, 25)
    for _ in range(rng.randint(1, 2)):
        amount = _k(rng.uniform(800_000, 3_000_000))
        w.add(_at(w, off), c, "utility_payment", "out", amount, cp_id="UTILITY-CO", scenario=sc, kind=U)
        w.add(_at(w, off + rng.randint(3, 10)), c, "utility_refund", "in", _k(amount * rng.uniform(0.90, 0.99)), cp_id="UTILITY-CO", scenario=sc, kind=U)
        off += rng.randint(8, 15)
    return True


def overpayment_refund_lookalike(w: World) -> bool:
    rng = w.rng
    (c,) = w.pick(None, 1)
    sc = w.new_scenario(L, "overpayment_refund", [c], "A household pays the whole year of utilities in advance and gets a small refund after a tariff change.")
    off = _off(w, 70)
    amount = _k(rng.uniform(400_000, 1_200_000))
    w.add(_at(w, off), c, "utility_payment", "out", amount, cp_id="UTILITY-CO", scenario=sc, kind=L)
    w.add(_at(w, off + rng.randint(30, 60)), c, "utility_refund", "in", _k(amount * rng.uniform(0.10, 0.30)), cp_id="UTILITY-CO", scenario=sc, kind=L)
    return True


# ---------------------------------------------------------- profile mismatch
def profile_mismatch_suspicious(w: World) -> bool:
    rng, T = w.rng, w.cfg.threshold_amd
    (c,) = w.pick(["pensioner", "student"], 1)
    sc = w.new_scenario(U, "profile_mismatch", [c], "A pensioner or student suddenly moves tens of times their expected monthly volume for two to three months.")
    months = rng.randint(2, 3)
    off = _off(w, months * 30)
    for m in range(months):
        target = c["expected_monthly_amd"] * rng.uniform(30, 80)
        moved = 0.0
        day = off + m * 30
        while moved < target:
            amount = _k(min(rng.uniform(500_000, 1_800_000), 0.95 * T))
            if rng.random() < 0.5:
                w.add(_at(w, day), c, "cash_deposit", "in", amount, scenario=sc, kind=U)
            else:
                country = rng.choice(["RU", "AE", "US"])
                w.add(_at(w, day), c, "international_transfer", "in", amount, cp_id=f"EXTS{rng.randint(10000, 99999)}", cp_country=country, currency=CURRENCY_OF[country], scenario=sc, kind=U)
            w.add(_at(w, day + rng.randint(1, 3)), c, "domestic_transfer", "out", _k(amount * rng.uniform(0.85, 0.97)), channel="mobile", cp_id=f"EXT{rng.randint(10000, 99999)}", scenario=sc, kind=U)
            moved += amount * 2
            day += rng.randint(1, 4)
    return True


def profile_mismatch_lookalike(w: World) -> bool:
    rng = w.rng
    (c,) = w.pick(["pensioner", "student"], 1)
    sc = w.new_scenario(L, "profile_mismatch", [c], "One-off proceeds of a property sale or an inheritance, partly paid on a week later.")
    off = _off(w, 12)
    amount = _k(c["expected_monthly_amd"] * rng.uniform(20, 40))
    w.add(_at(w, off), c, "domestic_transfer", "in", amount, cp_id=f"EXT{rng.randint(10000, 99999)}", scenario=sc, kind=L)
    w.add(_at(w, off + rng.randint(5, 9)), c, "domestic_transfer", "out", _k(amount * 0.5), channel="counter", cp_id=f"EXT{rng.randint(10000, 99999)}", scenario=sc, kind=L)
    return True


TYPOLOGIES = {
    "structuring": (structuring_suspicious, structuring_lookalike),
    "fan_in_mule": (fan_in_mule_suspicious, fan_in_mule_lookalike),
    "fan_out": (fan_out_suspicious, fan_out_lookalike),
    "pass_through": (pass_through_suspicious, pass_through_lookalike),
    "dormant_wakeup": (dormant_wakeup_suspicious, dormant_wakeup_lookalike),
    "branch_hopping": (branch_hopping_suspicious, branch_hopping_lookalike),
    "circular": (circular_suspicious, circular_lookalike),
    "overpayment_refund": (overpayment_refund_suspicious, overpayment_refund_lookalike),
    "profile_mismatch": (profile_mismatch_suspicious, profile_mismatch_lookalike),
}
