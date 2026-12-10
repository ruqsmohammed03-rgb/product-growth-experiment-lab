# product-growth-experiment-lab

**Can a checkout redesign improve purchases without creating experimentation or retention risks?**

This project builds a reproducible synthetic product dataset and analyzes it as a growth team would: activation funnel, weekly retention cohorts, experiment conversion, statistical uncertainty, and sample-ratio quality checks.

## Executive summary

With 5,000 synthetic users:

- 49.0% activated after signup
- 26.6% engaged after signup
- 5.4% completed purchase
- The sample treatment result is evaluated against control with a 95% confidence interval and sample-ratio mismatch check

The result is illustrative, not a claim about a real product. It demonstrates a complete analytics workflow and a decision framework that can be applied to instrumented production data.

## Author

Created and maintained by [ruqsmohammed03-rgb](https://github.com/ruqsmohammed03-rgb).

## Business questions

1. Where do users leave the product funnel?
2. Which weekly cohorts retain users over 1, 2, 4, and 8 weeks?
3. Did the checkout treatment outperform control?
4. Is the assignment balanced before the treatment result is trusted?

## Project

- `scripts/generate_data.py` creates a reproducible synthetic dataset.
- `sql/schema.sql` documents the warehouse schema.
- `sql/funnel.sql`, `sql/retention.sql`, and `sql/experiment.sql` contain portable SQLite analyses.
- `src/growth_lab/analysis.py` implements funnel, cohort, and experiment calculations.
- `src/growth_lab/cli.py` provides a human-readable analysis report.
- `tests/test_analysis.py` verifies core behavior.

## Quick start

```bash
python3 -m pip install -e .
growth-lab generate --users 5000 --days 90 --seed 42
growth-lab analyze
```

Or run it from source:

```bash
PYTHONPATH=src python scripts/generate_data.py
PYTHONPATH=src python -m growth_lab.cli analyze
```

Example commands:

```bash
growth-lab funnel
growth-lab retention
growth-lab experiment --name checkout_redesign --target purchased
```

## Data model

| Table | Grain | Key fields |
|---|---|---|
| `users` | One row per signup | signup date, country, acquisition channel |
| `events` | One product event | user, event name, timestamp, session |
| `experiments` | One assignment per user | experiment name, variant, assignment timestamp |

The generator creates users with consistent conversion lifts for the `checkout_redesign` treatment. Data is deterministic under the same seed.

## Analysis

**Funnel:** `signup -> activated -> engaged -> purchased`, with each stage requiring a previous event in chronological order.

**Retention:** Weekly signup cohorts are grouped by Monday and measured by distinct users who produce an `engaged` event in later weeks.

**Experiment:** The report uses a two-proportion pooled z-test and a 95% confidence interval for the absolute difference. The sample size is not a substitute for guardrail and runtime monitoring in production.

See [docs/methodology.md](docs/methodology.md) for metric definitions and decision rules.

## Testing

```bash
make test
```

## Reproducing the SQL

```bash
sqlite3 data/growth.db < sql/funnel.sql
sqlite3 data/growth.db < sql/retention.sql
sqlite3 data/growth.db < sql/experiment.sql
```
