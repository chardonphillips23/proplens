# ADR 0002: Judge listing prices by median price per square foot

**Status:** Accepted · 2026-12-16

## Context
Each listing shows a verdict like "4% below nearby sales". It must be fair across different home sizes and not be thrown off by one unusual sale.

## Decision
- **Comparable sales:** sold within 1 mile (1,600 m, adjustable 200–8,000 m), within the last 12 months (adjustable 1–36), and within ±25% of the listing's size. The nearest 10 are used.
- **Measure:** price per square foot, so a 1,600 and a 1,900 sq ft home compare fairly.
- **Average:** the median, not the mean, so a single teardown or luxury flip doesn't skew the result.
- **Minimum:** at least 3 comps, otherwise "Not enough nearby sales to compare".
- **Label:** within ±2% is "In line with nearby sales"; otherwise "X% below/above nearby sales".

## Consequences
- Simple to explain to users and in interviews.
- It ignores condition, lot size and features, so it's a rough guide, not an appraisal. The UI will say so.
- All thresholds are constants in `app/services/comps.py` with unit tests, so they're easy to tune.
