# SaaS Subscription Analytics | SQL, Cohort Analysis & Business Metrics

{{summary}}

> **Simulated data:** all records are generated. Business assumptions live in `config.yaml`; these results demonstrate methods, not a real company.

## Data model and definitions

`customers` describe accounts, `subscription_periods` contain continuous plan/price intervals, and `monthly_usage`, `payments`, and `marketing_spend` provide monthly signals. MRR sums active monthly-equivalent subscription revenue; ARR is MRR × 12; ARPA is MRR per active customer; NRR includes expansion and contraction for the opening cohort; GRR excludes expansion; CAC is spend per acquired customer; LTV uses ARPA × gross margin / revenue churn.

## Method

```mermaid
flowchart LR
A[Simulation] --> B[SQLite] --> C[SQL metrics] --> D[Pandas reconciliation] --> E[Cohorts] --> F[Survival] --> G[Churn model] --> H[Dashboard and Power BI]
```

## Results

{{results}}

## Dashboard and Power BI

[Dashboard preview](dashboard/index.html) is rendered from the same generated data. A `.pbix` file is **not included**; see the [Power BI build guide](powerbi/BUILD_GUIDE.md).

## Limitations

The data is simulated. Churn is modeled at subscription-period level; this implementation does not yet provide survival analysis or predictive churn estimates. Gross margin is an assumption, cost-to-serve is not modeled, and SQLite SQL may need syntax changes when ported.

## Run

Use `make setup` and `make all`. Default seed: 42.
