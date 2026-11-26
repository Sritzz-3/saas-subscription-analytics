# SaaS Subscription Analytics | SQL, Cohort Analysis & Business Metrics

The seeded simulation contains 12,000 customers and 36,865 subscription periods. Latest MRR is $2,643,496.52 (ARR $31,721,958.24); NRR is 101.5%, GRR is 99.7%, and monthly logo churn is 0.0%.

> **Simulated data:** all records are generated. Business assumptions live in `config.yaml`; these results demonstrate methods, not a real company.

## Data model and definitions

`customers` describe accounts, `subscription_periods` contain continuous plan/price intervals, and `monthly_usage`, `payments`, and `marketing_spend` provide monthly signals. MRR sums active monthly-equivalent subscription revenue; ARR is MRR × 12; ARPA is MRR per active customer; NRR includes expansion and contraction for the opening cohort; GRR excludes expansion; CAC is spend per acquired customer; LTV uses ARPA × gross margin / revenue churn.

## Method

```mermaid
flowchart LR
A[Simulation] --> B[SQLite] --> C[SQL metrics] --> D[Pandas reconciliation] --> E[Cohorts] --> F[Survival] --> G[Churn model] --> H[Dashboard and Power BI]
```

## Results

| Metric | Value |
|---|---:|
| MRR | $2,643,496.52 |
| ARR | $31,721,958.24 |
| NRR | 101.49% |
| GRR | 99.72% |
| Monthly logo churn | 0.00% |
| LTV:CAC proxy | 1.20 |

## Dashboard and Power BI

[Dashboard preview](dashboard/index.html) is rendered from the same generated data. A `.pbix` file is **not included**; see the [Power BI build guide](powerbi/BUILD_GUIDE.md).

## Limitations

The data is simulated. Churn is modeled at subscription-period level; this implementation does not yet provide survival analysis or predictive churn estimates. Gross margin is an assumption, cost-to-serve is not modeled, and SQLite SQL may need syntax changes when ported.

## Run

Use `make setup` and `make all`. Default seed: 42.
