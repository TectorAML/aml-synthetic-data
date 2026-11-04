# aml-synthetic-data

[![CI](https://github.com/ara-avetisyan-git/aml-synthetic-data/actions/workflows/ci.yml/badge.svg)](https://github.com/ara-avetisyan-git/aml-synthetic-data/actions)

A generator of **synthetic transaction data for an AML test bench**, modelled on a postal / payments operator with a
nationwide branch network (pension payouts, utility payments, cash, domestic and international transfers).

Real transaction data cannot be published, so monitoring rules, alert-tuning methods and screening tools are usually shown on
toy data with no ground truth. This generator gives you:

- realistic **baseline behaviour** by customer segment (pensioner, salaried, migrant family, small business, student);
- **9 planted typologies** with exact labels, including two specific to a postal operator;
- for every typology, **benign look-alikes** (a shop with steady cash takings, a wedding fundraiser, payroll ...), because a rule that
  cannot tell them apart produces false alerts, which is what tuning is about;
- **ground truth** at transaction and scenario level, a data dictionary and a validator;
- fully **deterministic** output for a seed, standard library only, about 2 seconds for 160,000 transactions.

## Quick start

```bash
git clone https://github.com/ara-avetisyan-git/aml-synthetic-data.git
cd aml-synthetic-data
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest -q

aml-synth generate --customers 2000 --months 12 --seed 42 --out data
aml-synth validate data
aml-synth describe data
```

Default run (`--customers 2000 --months 12 --seed 42`): 2,000 customers, about 161,000 transactions, 72 planted suspicious scenarios
(about 840 labelled rows, 0.5% of transactions) and 216 benign look-alikes. Python 3.10+, no dependencies.

Useful options: `--scenarios N` (planted scenarios per typology), `--lookalikes X` (benign look-alikes per planted scenario),
`--threshold AMD` (illustrative single-transaction threshold used by the structuring scenarios), `--branches N`, `--start YYYY-MM-DD`.

## Typologies

| Typology | What is planted | Benign look-alike |
|---|---|---|
| `structuring` | 5-9 cash deposits at 85-99% of the threshold within days, across branches | Shop takings deposited several times a week for months, close to but under the threshold |
| `fan_in_mule` | 8-15 unrelated customers pay one account within days; cash out almost at once | Wedding or fundraiser: many contributions, little withdrawn |
| `fan_out` | A large international transfer is split among 6-12 recipients | Monthly payroll of a small business |
| `pass_through` | International transfers in, 90-98% sent abroad within 1-2 days, repeated | A remittance forwarded once to a relative |
| `dormant_wakeup` | Account silent for months receives and moves 25x its profile | Customer back from abroad: a modest deposit and bills |
| `branch_hopping` | **Postal.** The same pension paid at counters in several regions within hours | A pensioner who moved collects on consecutive days at two branches |
| `circular` | Funds go round a ring of 3-5 accounts and return, twice | A loan between relatives, repaid |
| `overpayment_refund` | **Postal.** Large cash utility payment, then refund to the customer's account | Annual prepayment and a small refund after a tariff change |
| `profile_mismatch` | Pensioner or student moves 30-80x the declared monthly volume for 2-3 months | One-off property sale proceeds |

Normal activity also contains patterns that naive rules dislike (small businesses depositing cash daily, remittances in December,
pension payouts at fixed days), so false alerts are realistic rather than zero.

## Output files

| File | Content |
|---|---|
| `customers.csv` | Profile: segment, region, home branch, onboarding date, `expected_monthly_amd` |
| `branches.csv` | Branch, region, urban / rural |
| `transactions.csv` | One row per customer side of a transaction, with ground-truth columns `is_suspicious`, `typology`, `lookalike`, `scenario_id` |
| `scenarios.csv` | Every planted scenario and look-alike: participants, dates, amount, description |
| `manifest.json` | Configuration, seed and counts |
| `DATA_DICTIONARY.md` | Column definitions (also in [docs/](docs/DATA_DICTIONARY.md)) |

A transfer between two customers appears twice (an `out` row and an `in` row) with the same `transfer_id`, so both sender-side
and beneficiary-side rules can be tested.

## Using it

```python
from aml_synth import GenConfig, generate, write_dataset

world = generate(GenConfig(customers=1000, months=6, seed=7))
write_dataset(world, "data")
```

It pairs with the other repositories in this portfolio:
[`alert-tuning-lab`](https://github.com/ara-avetisyan-git/alert-tuning-lab) tunes monitoring rules against this data, and the
customer names (Latin and Armenian script) can be fed to
[`hy-ru-en-name-matching`](https://github.com/ara-avetisyan-git/hy-ru-en-name-matching).

## Honest limitations

- **Synthetic and simplified.** Behaviour is drawn from simple distributions I chose; it is not fitted to any institution's data and
  must not be used to claim real-world detection rates.
- The reporting threshold (`--threshold`, default 2,000,000 AMD) is **illustrative**, not a statement of any legal limit. Set your own.
- Typologies are stylised illustrations of well-known patterns, not an exhaustive or authoritative catalogue.
- Labels describe planted scenarios. A real analyst's judgement, STR decisions and legal conclusions are out of scope.
- No sanctions, PEP or adverse-media exposure is planted; use the screening repositories for that.

## Project structure

```
src/aml_synth/
  world.py        regions, branches, customers, transaction builder
  baseline.py     normal behaviour by segment
  typologies.py   planted scenarios and benign look-alikes
  generate.py     orchestration and file output
  validate.py     consistency checks
  cli.py          generate / validate / describe / dictionary
tests/            pytest suite (determinism, label consistency, typology properties)
```

## License

MIT. Author: Ara Avetisyan, AML/CFT compliance - [LinkedIn](https://www.linkedin.com/in/ara-avetisyan-1795802a)
