# Methodology

## Synthetic dataset

The generator uses a fixed random seed and creates:

- 5,000 users by default
- a configurable signup period
- signup, activation, engagement, and purchase events
- balanced control and treatment assignment
- positive simulated treatment lift for activated, engaged, and purchased events

## Funnel

A user enters each funnel stage only after completing the preceding stage. Event timestamps determine order. Conversion from start divides the stage count by the first-stage count. Conversion from previous divides the stage count by the preceding-stage count.

## Retention

The cohort week starts on Monday. Cohort size is the number of users who signed up in that week. Week N is the percentage of the original cohort with at least one `engaged` event between N and N + 1 weeks after signup.

The CLI reports up to eight weeks. Reported cohorts can be immature: only include complete cohort windows in a launch decision.

## Experiment evaluation

The primary metric is purchase conversion:

```text
purchase_rate = purchased_users / assigned_users
```

Only purchase events at or after the assignment timestamp count as conversions.

The Python implementation uses:

- pooled conversion rate under the null hypothesis
- pooled standard error
- a two-sided normal approximation p-value
- a 95% confidence interval for treatment minus control

The default decision rule is `SHIP` only when the p-value is below 0.05 and the absolute lift is positive. Otherwise it reports `DO NOT SHIP`. This is an educational decision rule, not a replacement for pre-registration, SRM checks, exposure instrumentation, or guardrail analysis.

## Experiment quality checks

Before interpreting lift, check:

- **Exposure balance:** assignment ratios should match the intended split. The CLI reports a chi-square-style sample ratio mismatch p-value for a 50/50 experiment.
- **Cohort maturity:** only compare conversion results for users who have completed the full observation window.
- **Guardrails:** monitor purchase revenue, cancel/refund behavior, latency, errors, and any segments affected by the checkout change.
- **Decision validation:** confirm the minimum detectable effect and sample size before launch, rather than after seeing the result.
