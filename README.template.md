# SaaS Subscription Analytics | SQL, Cohort Analysis & Business Metrics

{{badges}}

{{summary}}

> **Simulated data:** all records are seeded simulations. Business assumptions live in `config.yaml`; these results demonstrate analytics methods and do not describe a real company.

## Audit and diagnosis

{{diagnosis}}

## Data model and metric definitions

`customers` contain account attributes, `subscription_periods` are exclusive date intervals, `monthly_usage` and `payments` hold monthly signals, and `marketing_spend` supplies acquisition costs. Churn occurs in the first inactive month; `end_date` is exclusive, and accounts active at the horizon are right-censored.

| Metric | Definition |
|---|---|
| MRR / ARR | Sum of active monthly-equivalent subscription revenue / MRR × 12 |
| ARPA | Monthly MRR / active customers |
| Monthly logo churn | Prior-month active accounts absent this month / prior-month active accounts |
| Monthly revenue churn | MRR lost from the prior active cohort / prior MRR |
| Annualized churn | 1 − (1 − monthly churn)¹² |
| Monthly NRR / GRR | Current revenue from prior-month active cohort / prior MRR; GRR caps each account at its prior revenue |
| Trailing-12-month NRR / GRR | Current revenue from the fixed cohort active 12 months earlier / that cohort's opening MRR; GRR excludes expansion |
| Formula LTV | ARPA × configured gross margin / monthly revenue churn |
| CAC | Monthly marketing spend by channel / new signups by channel; channel LTV:CAC and payback use this CAC |

## Method

```mermaid
flowchart LR
A[Seeded simulation] --> B[SQLite warehouse] --> C[SQL metrics] --> D[Pandas implementation and reconciliation] --> E[Cohort retention] --> F[Dashboard and Power BI exports]
```

## Results

{{headline}}

### MRR bridge: latest twelve months

{{bridge}}

### Monthly and trailing-12-month retention and churn

{{retention}}

### LTV, CAC, LTV:CAC, and payback by channel

{{channels}}

### Latest segment breakdowns

{{segments}}

### SQL and Pandas reconciliation

{{reconciliation}}

### Cohort retention highlights

Signup-month logo and net revenue retention matrices are in `outputs/tables/cohort_retention_monthly.csv`; signup-quarter heatmaps are shown below.

{{figures}}

## Dashboard and Power BI

[Open the standalone dashboard](dashboard/index.html). A `.pbix` file is **not included**; the preview and Power BI CSV model use the same simulated outputs. Follow [the Power BI build guide](powerbi/BUILD_GUIDE.md).

## Limitations

This project uses simulated data. Retention is measured at month-start intervals, churn is the first inactive month after the last active month, and post-horizon outcomes are censored. Reactivation is recorded as a new active spell after an inactive gap. LTV uses the configured gross margin and does not include customer-specific service costs. No churn prediction or survival model is claimed by this pipeline.

## Reproducibility and structure

Python {{python_version}}, seed {{seed}}. Measured pipeline runtime: {{runtime}} seconds. Run `make setup` followed by `make all`.

```text
{{structure}}
```
