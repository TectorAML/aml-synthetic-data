"""Normal customer behaviour by segment."""
from __future__ import annotations

import calendar
import datetime as dt

from .world import CURRENCY_OF, SENDER_COUNTRIES, World, lognormal


def _months(w: World):
    d = w.cfg.start
    for _ in range(w.cfg.months):
        yield d, calendar.monthrange(d.year, d.month)[1]
        d = (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1)


def _weekday(day: dt.date) -> dt.date:
    while day.weekday() >= 5:
        day += dt.timedelta(days=1)
    return day


def _day(w: World, first: dt.date, ndays: int, lo: int = 1, hi: int | None = None) -> dt.date:
    d = first + dt.timedelta(days=w.rng.randint(lo, hi or ndays) - 1)
    return min(_weekday(d), w.cfg.end)


def generate_baseline(w: World) -> None:
    rng, cfg = w.rng, w.cfg
    individuals = [c for c in w.customers if c["customer_type"] == "individual" and not c["dormant"]]
    for c in w.customers:
        favourites = [f"EXT{rng.randint(10000, 99999)}" for _ in range(rng.randint(1, 4))]
        senders = [(f"EXTS{rng.randint(10000, 99999)}", rng.choice(SENDER_COUNTRIES)) for _ in range(rng.randint(1, 3))]
        seg, exp = c["segment"], c["expected_monthly_amd"]
        for idx, (first, nd) in enumerate(_months(w)):
            if c["dormant"] and idx >= 2:
                break
            december = first.month == 12
            if seg == "pensioner":
                w.add(_day(w, first, nd, 5, 12), c, "pension_payout", "in", exp * rng.uniform(0.95, 1.05), cp_id="PENSION-FUND")
                for _ in range(rng.randint(1, 3)):
                    w.add(_day(w, first, nd), c, "utility_payment", "out", lognormal(rng, 12_000, 0.5), cp_id="UTILITY-CO")
                for _ in range(rng.randint(0, 2)):
                    w.add(_day(w, first, nd), c, "cash_withdrawal", "out", lognormal(rng, 30_000, 0.5))
            elif seg == "salaried":
                channel = "mobile" if rng.random() < 0.4 else "counter"
                w.add(_day(w, first, nd, 1, 5), c, "domestic_transfer", "in", exp * rng.uniform(0.9, 1.1), channel=channel, cp_id=rng.choice(favourites))
                for _ in range(rng.randint(1, 3)):
                    w.add(_day(w, first, nd), c, "utility_payment", "out", lognormal(rng, 15_000, 0.5), cp_id="UTILITY-CO")
                for _ in range(rng.randint(2, 5)):
                    w.add(_day(w, first, nd), c, "cash_withdrawal", "out", lognormal(rng, 40_000, 0.6))
                for _ in range(rng.randint(0, 3)):
                    amount = lognormal(rng, 40_000, 0.7)
                    if rng.random() < 0.25:
                        w.transfer(_day(w, first, nd), c, rng.choice(individuals), amount, channel=channel)
                    else:
                        w.add(_day(w, first, nd), c, "domestic_transfer", "out", amount, channel=channel, cp_id=rng.choice(favourites))
            elif seg == "migrant_family":
                for _ in range(rng.randint(1, 3) + (1 if december and rng.random() < 0.5 else 0)):
                    sid, country = rng.choice(senders)
                    amount = lognormal(rng, exp / 1.8, 0.4) * (1.25 if december else 1.0)
                    w.add(_day(w, first, nd), c, "international_transfer", "in", amount, cp_id=sid, cp_country=country, currency=CURRENCY_OF[country])
                for _ in range(rng.randint(1, 2)):
                    w.add(_day(w, first, nd), c, "utility_payment", "out", lognormal(rng, 18_000, 0.5), cp_id="UTILITY-CO")
                for _ in range(rng.randint(2, 4)):
                    w.add(_day(w, first, nd), c, "cash_withdrawal", "out", lognormal(rng, 60_000, 0.6))
            elif seg == "small_business":
                cap = 0.9 * cfg.threshold_amd
                for _ in range(rng.randint(4, 12)):
                    w.add(_day(w, first, nd), c, "cash_deposit", "in", min(lognormal(rng, 350_000, 0.6) * (1.2 if december else 1.0), cap))
                for _ in range(rng.randint(2, 6)):
                    w.add(_day(w, first, nd), c, "domestic_transfer", "out", lognormal(rng, 500_000, 0.6), channel="mobile" if rng.random() < 0.5 else "counter", cp_id=rng.choice(favourites))
                for _ in range(rng.randint(1, 2)):
                    w.add(_day(w, first, nd), c, "utility_payment", "out", lognormal(rng, 60_000, 0.5), cp_id="UTILITY-CO")
                for _ in range(rng.randint(1, 3)):
                    w.add(_day(w, first, nd), c, "cash_withdrawal", "out", lognormal(rng, 200_000, 0.6))
            else:  # student
                channel = "mobile" if rng.random() < 0.5 else "counter"
                w.add(_day(w, first, nd, 1, 8), c, "domestic_transfer", "in", exp * rng.uniform(0.8, 1.2), channel=channel, cp_id=rng.choice(favourites))
                for _ in range(rng.randint(1, 4)):
                    w.add(_day(w, first, nd), c, "cash_withdrawal", "out", lognormal(rng, 8_000, 0.5))
                for _ in range(rng.randint(0, 1)):
                    w.add(_day(w, first, nd), c, "utility_payment", "out", lognormal(rng, 6_000, 0.5), cp_id="UTILITY-CO")
