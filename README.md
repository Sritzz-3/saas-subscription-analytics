# SaaS Subscription Analytics | SQL, Cohort Analysis & Business Metrics

![MIT](https://img.shields.io/badge/License-MIT-green.svg) ![CI](https://github.com/Sritzz-3/saas-subscription-analytics/actions/workflows/ci.yml/badge.svg)

This run contains 12,000 simulated customers and 20,788 subscription periods. Latest MRR is $2,116,530.05 and ARR is $25,398,360.60; trailing-12-month NRR is 77.33%, GRR is 72.78%, and monthly logo churn is 2.32%. Mean channel LTV:CAC is 40.13. Held-out ROC-AUC was 0.587 for the baseline and 0.594 for improved logistic regression (+1.24% relative change); average signup-cohort relative AUC change was +1.02%.

> **Simulated data:** all records are seeded simulations. Business assumptions live in `config.yaml`; these results demonstrate analytics methods and do not describe a real company.

## Audit and diagnosis

```text
Pre-fix diagnosis
a) The former simulator drew one terminal churn outcome rather than a monthly hazard. It could label a terminal period as churn while leaving end_date NULL; churn therefore had no observable first-inactive month and was treated as censored. In the pre-fix raw period file, 3,161 terminal rows were labeled churn, all with NULL end_date.
b) The old end_date was an exclusive boundary for closed plan periods, but the terminal-churn branch set it to NULL. The old report used adjacent MRR changes and showed 0.00% latest logo churn because no next-month absence was recorded for those accounts. The horizon itself must be censored: no churn after the final observed month is inferred.
c) The old config had no monthly churn hazard; a 58% terminal draw was not a monthly rate. Corrected configured baseline monthly hazards before modifiers are SMB 3.20%, mid-market 2.20%, enterprise 1.20%; annual multiplier 0.55; early tenure multiplier 1.75 decaying over 6.0 months toward 0.65. Realized churn by first-inactive month follows:
d) The old NRR/GRR labels used a one-month adjacent ratio and were not trailing-12-month cohort metrics. Corrected monthly NRR/GRR use the prior active cohort; trailing-12-month NRR/GRR hold fixed customers active 12 months earlier and compare their current revenue with opening revenue. New customer revenue is excluded.
  2023-01: NA (no opening base)
  2023-02: 0.000%
  2023-03: 0.000%
  2023-04: 1.653%
  2023-05: 2.094%
  2023-06: 1.748%
  2023-07: 3.061%
  2023-08: 2.682%
  2023-09: 2.446%
  2023-10: 2.036%
  2023-11: 2.967%
  2023-12: 2.467%
  2024-01: 2.429%
  2024-02: 2.768%
  2024-03: 2.297%
  2024-04: 2.060%
  2024-05: 2.153%
  2024-06: 2.763%
  2024-07: 2.825%
  2024-08: 2.586%
  2024-09: 2.473%
  2024-10: 3.039%
  2024-11: 2.783%
  2024-12: 2.564%
  2025-01: 2.446%
  2025-02: 2.548%
  2025-03: 2.349%
  2025-04: 2.512%
  2025-05: 2.609%
  2025-06: 2.494%
  2025-07: 2.195%
  2025-08: 2.509%
  2025-09: 2.145%
  2025-10: 2.417%
  2025-11: 2.712%
  2025-12: 2.318%
```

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
| Empirical cohort LTV | Sum of observed gross-margin revenue per signup-cohort customer over fully observed 12- and 24-month windows |
| CAC | Monthly marketing spend by channel / new signups by channel; channel LTV:CAC and payback use this CAC |

## Method

```mermaid
flowchart LR
A[Seeded simulation] --> B[SQLite warehouse] --> C[SQL metrics and Pandas reconciliation] --> D[Cohort retention] --> E[Survival analysis] --> F[Time-split churn models] --> G[Dashboard and Power BI exports]
```

## Results

| Metric | Value |
| --- | --- |
| Latest MRR | $2,116,530.05 |
| Latest ARR | $25,398,360.60 |
| Trailing-12-month NRR | 77.33% |
| Trailing-12-month GRR | 72.78% |
| Monthly NRR | 98.08% |
| Monthly GRR | 97.35% |
| Monthly logo churn | 2.32% |
| Monthly revenue churn | 1.91% |
| ARPA | $231.26 |
| Formula LTV | $9,451.44 |
| Mean channel LTV:CAC | 40.13 |

### MRR bridge: latest twelve months

| Month | Opening | New | Expansion | Reactivation | Contraction | Churned | Closing |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2025-01 | $1,030,394 | $90,116 | $8,724 | $1,790 | $8,311 | $21,678 | $1,101,035 |
| 2025-02 | $1,101,035 | $121,000 | $8,429 | $245 | $6,817 | $27,230 | $1,196,662 |
| 2025-03 | $1,196,662 | $126,274 | $8,763 | $965 | $9,424 | $26,821 | $1,296,420 |
| 2025-04 | $1,296,420 | $139,456 | $9,711 | $309 | $10,246 | $31,044 | $1,404,606 |
| 2025-05 | $1,404,606 | $131,945 | $12,119 | $412 | $11,267 | $31,053 | $1,506,762 |
| 2025-06 | $1,506,762 | $124,975 | $10,810 | $349 | $11,667 | $38,630 | $1,592,600 |
| 2025-07 | $1,592,600 | $118,102 | $10,086 | $1,660 | $10,884 | $31,082 | $1,680,483 |
| 2025-08 | $1,680,483 | $125,984 | $12,504 | $395 | $12,385 | $37,036 | $1,769,945 |
| 2025-09 | $1,769,945 | $117,260 | $13,046 | $60 | $14,627 | $33,864 | $1,851,820 |
| 2025-10 | $1,851,820 | $125,214 | $12,287 | $251 | $12,499 | $40,377 | $1,936,696 |
| 2025-11 | $1,936,696 | $127,097 | $12,510 | $520 | $12,138 | $44,242 | $2,020,443 |
| 2025-12 | $2,020,443 | $133,794 | $14,742 | $1,004 | $14,892 | $38,561 | $2,116,530 |

### Monthly and trailing-12-month retention and churn

| Month | Monthly NRR | Monthly GRR | T12 NRR | T12 GRR | Logo churn | Annualized logo churn | Revenue churn | Annualized revenue churn |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2025-01 | 97.94% | 97.09% | 81.27% | 74.44% | 2.45% | 25.70% | 2.10% | 22.52% |
| 2025-02 | 97.67% | 96.91% | 79.65% | 72.97% | 2.55% | 26.64% | 2.47% | 25.96% |
| 2025-03 | 97.70% | 96.97% | 79.99% | 73.42% | 2.35% | 24.82% | 2.24% | 23.82% |
| 2025-04 | 97.56% | 96.82% | 79.07% | 72.83% | 2.51% | 26.31% | 2.39% | 25.24% |
| 2025-05 | 97.85% | 96.99% | 78.89% | 72.67% | 2.61% | 27.18% | 2.21% | 23.53% |
| 2025-06 | 97.38% | 96.66% | 77.96% | 71.90% | 2.49% | 26.15% | 2.56% | 26.78% |
| 2025-07 | 98.00% | 97.36% | 76.04% | 71.22% | 2.20% | 23.38% | 1.95% | 21.06% |
| 2025-08 | 97.80% | 97.06% | 75.72% | 71.07% | 2.51% | 26.28% | 2.20% | 23.47% |
| 2025-09 | 98.00% | 97.26% | 75.96% | 71.26% | 2.14% | 22.91% | 1.91% | 20.69% |
| 2025-10 | 97.81% | 97.14% | 76.51% | 71.96% | 2.42% | 25.44% | 2.18% | 23.24% |
| 2025-11 | 97.73% | 97.09% | 77.27% | 72.67% | 2.71% | 28.10% | 2.28% | 24.22% |
| 2025-12 | 98.08% | 97.35% | 77.33% | 72.78% | 2.32% | 24.53% | 1.91% | 20.65% |

### LTV, CAC, LTV:CAC, and payback by channel

| Channel | ARPA | Revenue churn | Formula LTV | CAC | LTV:CAC | Payback months |
| --- | --- | --- | --- | --- | --- | --- |
| organic | $227.97 | 1.88% | $9,461.24 | $117.74 | 80.36 | 0.7 |
| outbound | $222.66 | 2.24% | $7,747.58 | $248.33 | 31.20 | 1.4 |
| paid_search | $235.84 | 2.08% | $8,844.24 | $233.85 | 37.82 | 1.3 |
| partner | $242.04 | 1.59% | $11,885.82 | $379.08 | 31.35 | 2.0 |
| referral | $227.82 | 2.10% | $8,455.28 | $424.70 | 19.91 | 2.4 |

Empirical gross-margin LTV is cumulative realized gross-margin revenue per signup-cohort customer for fully observed 12- and 24-month cohorts.

| Observed horizon (months) | Mean empirical cohort LTV |
| --- | --- |
| 12 | $1,840.75 |
| 24 | $3,356.07 |

### Latest segment breakdowns

| Dimension | Segment | MRR | Active customers | Monthly NRR | Logo churn |
| --- | --- | --- | --- | --- | --- |
| plan | basic | $174,564 | 2694 | 98.73% | 2.73% |
| plan | enterprise | $1,336,336 | 2949 | 97.38% | 2.13% |
| plan | pro | $605,629 | 3509 | 99.46% | 2.15% |
| channel | organic | $829,484 | 3593 | 98.71% | 2.12% |
| channel | outbound | $351,291 | 1544 | 97.59% | 2.59% |
| channel | paid_search | $434,505 | 1865 | 97.47% | 2.46% |
| channel | partner | $267,761 | 1154 | 98.22% | 2.00% |
| channel | referral | $233,488 | 996 | 97.64% | 2.72% |
| company_size | enterprise | $469,550 | 745 | 98.60% | 1.00% |
| company_size | mid | $586,535 | 2465 | 98.50% | 1.37% |
| company_size | smb | $1,060,446 | 5942 | 97.63% | 2.87% |
| billing_cycle | annual | $599,395 | 2485 | 98.75% | 1.41% |
| billing_cycle | monthly | $1,517,135 | 6667 | 97.83% | 2.65% |

### SQL and Pandas reconciliation

Max absolute difference: **3.73e-09**. Max relative difference: **4.93e-15** (required limit: 1e-6).

### Cohort retention highlights

Signup-month logo and net revenue retention matrices are in `outputs/tables/cohort_retention_monthly.csv`; signup-quarter heatmaps are shown below.

![Mrr Trend](outputs/figures/mrr_trend.png)

![Mrr Movements](outputs/figures/mrr_movements.png)

![Retention Trend](outputs/figures/retention_trend.png)

![Churn Trend](outputs/figures/churn_trend.png)

![Cohort Logo Heatmap](outputs/figures/cohort_logo_heatmap.png)

![Cohort Nrr Heatmap](outputs/figures/cohort_nrr_heatmap.png)

![Ltv Cac Channel](outputs/figures/ltv_cac_channel.png)

## Survival analysis

Duration is measured from signup to the first churn event; customers active at the horizon are right-censored. If a customer reactivates after churn, survival uses the first churn event only. Log-rank p-values are shown with Holm and Bonferroni adjustments for the full set of pairwise comparisons.

Overall Kaplan–Meier median survival: **not reached months**. Held-out time-split Cox concordance: **0.603**. The Cox PH check flagged **0 of 12** coefficients at the 0.05 level.

#### Median survival by group

| Dimension | Group | Customers | Churn events | Median survival (months) | Median defined |
| --- | --- | --- | --- | --- | --- |
| initial_plan | basic | 5639 | 1412 | Not reached | No |
| initial_plan | enterprise | 1330 | 275 | Not reached | No |
| initial_plan | pro | 5031 | 1209 | Not reached | No |
| billing_cycle | annual | 2935 | 457 | Not reached | No |
| billing_cycle | monthly | 9065 | 2439 | 32.0 | Yes |
| channel | organic | 4668 | 1086 | Not reached | No |
| channel | outbound | 2069 | 533 | 34.0 | Yes |
| channel | paid_search | 2452 | 599 | Not reached | No |
| channel | partner | 1474 | 331 | Not reached | No |
| channel | referral | 1337 | 347 | Not reached | No |
| company_size | enterprise | 836 | 92 | Not reached | No |
| company_size | mid | 3083 | 632 | Not reached | No |
| company_size | smb | 8081 | 2172 | 32.0 | Yes |

#### Pairwise log-rank tests

Showing the 20 smallest Holm-adjusted p-values; the complete set is in `outputs/tables/survival_logrank.csv`.

| Dimension | Group A | Group B | Raw p-value | Holm adjusted p-value | Bonferroni adjusted p-value |
| --- | --- | --- | --- | --- | --- |
| billing_cycle | annual | monthly | <0.001 | <0.001 | <0.001 |
| company_size | enterprise | smb | <0.001 | <0.001 | <0.001 |
| company_size | mid | smb | <0.001 | <0.001 | <0.001 |
| company_size | enterprise | mid | <0.001 | <0.001 | <0.001 |
| initial_plan | basic | enterprise | <0.001 | 0.008 | 0.010 |
| initial_plan | enterprise | pro | 0.008 | 0.094 | 0.133 |
| channel | outbound | partner | 0.011 | 0.124 | 0.192 |
| channel | partner | referral | 0.030 | 0.304 | 0.517 |
| channel | organic | paid_search | 0.858 | 1.000 | 1.000 |
| channel | organic | partner | 0.127 | 1.000 | 1.000 |
| channel | organic | referral | 0.251 | 1.000 | 1.000 |
| channel | outbound | referral | 0.840 | 1.000 | 1.000 |
| channel | paid_search | partner | 0.208 | 1.000 | 1.000 |
| channel | paid_search | referral | 0.242 | 1.000 | 1.000 |
| initial_plan | basic | pro | 0.225 | 1.000 | 1.000 |
| channel | organic | outbound | 0.117 | 1.000 | 1.000 |
| channel | outbound | paid_search | 0.119 | 1.000 | 1.000 |

#### Cox hazard ratios

| Feature | Hazard ratio | 95% CI lower | 95% CI upper | p-value |
| --- | --- | --- | --- | --- |
| billing_cycle_monthly | 1.729 | 1.552 | 1.925 | <0.001 |
| company_size_smb | 1.670 | 1.427 | 1.954 | <0.001 |
| company_size_mid | 1.283 | 1.087 | 1.515 | 0.003 |
| channel_partner | 0.898 | 0.785 | 1.028 | 0.118 |
| channel_outbound | 1.105 | 0.986 | 1.239 | 0.084 |
| initial_plan_enterprise | 0.926 | 0.799 | 1.072 | 0.302 |
| discount_flag | 1.062 | 0.973 | 1.158 | 0.177 |
| channel_referral | 1.033 | 0.902 | 1.184 | 0.636 |
| initial_plan_pro | 1.020 | 0.936 | 1.112 | 0.649 |
| initial_seats | 1.006 | 0.999 | 1.014 | 0.087 |

![Km By Initial Plan](outputs/figures/km_by_initial_plan.png)

![Km By Channel](outputs/figures/km_by_channel.png)

![Cox Hazard Ratios](outputs/figures/cox_hazard_ratios.png)

## Churn prediction: baseline and improved features

Snapshots are split by calendar time and signup cohort. Customer IDs occur in exactly one split. Training labels mature before validation starts; validation labels mature before test starts. Final model settings are selected on validation and refit on train plus validation. The test block is evaluated after selection. Cox risk scores for training rows are out-of-fold by customer; validation and test scores use Cox models fitted only on the training period. The 90-day label requires three fully observed future months. Confidence intervals resample customers 200 times.

| Model | Metric | Test value | 95% CI lower | 95% CI upper |
| --- | --- | --- | --- | --- |
| baseline_logistic | roc_auc | 0.5872 | 0.5668 | 0.6034 |
| baseline_logistic | pr_auc | 0.1078 | 0.0988 | 0.1186 |
| baseline_logistic | brier | 0.2421 | 0.2398 | 0.2444 |
| baseline_logistic | top_decile_lift | 1.3572 | 1.1135 | 1.5332 |
| improved_logistic | roc_auc | 0.5945 | 0.5755 | 0.6124 |
| improved_logistic | pr_auc | 0.1119 | 0.1020 | 0.1234 |
| improved_logistic | brier | 0.2357 | 0.2326 | 0.2380 |
| improved_logistic | top_decile_lift | 1.4806 | 1.2928 | 1.6496 |
| improved_gradient_boosting | roc_auc | 0.5915 | 0.5716 | 0.6088 |
| improved_gradient_boosting | pr_auc | 0.1124 | 0.1038 | 0.1250 |
| improved_gradient_boosting | brier | 0.2361 | 0.2336 | 0.2388 |
| improved_gradient_boosting | top_decile_lift | 1.4806 | 1.2868 | 1.6642 |

| Improved model | Metric | Baseline value | Improved value | Relative improvement | Improvement CI lower | Improvement CI upper |
| --- | --- | --- | --- | --- | --- | --- |
| improved_logistic | roc_auc | 0.5872 | 0.5945 | 1.24% | -0.59% | 3.47% |
| improved_logistic | pr_auc | 0.1078 | 0.1119 | 3.81% | -1.83% | 10.84% |
| improved_logistic | brier | 0.2421 | 0.2357 | 2.66% | 2.24% | 3.05% |
| improved_logistic | top_decile_lift | 1.3572 | 1.4806 | 9.09% | -4.92% | 30.78% |
| improved_gradient_boosting | roc_auc | 0.5872 | 0.5915 | 0.73% | -1.94% | 3.22% |
| improved_gradient_boosting | pr_auc | 0.1078 | 0.1124 | 4.31% | -4.53% | 13.09% |
| improved_gradient_boosting | brier | 0.2421 | 0.2361 | 2.49% | 1.86% | 3.16% |
| improved_gradient_boosting | top_decile_lift | 1.3572 | 1.4806 | 9.09% | -6.52% | 29.02% |

| Signup cohort | Customers | Snapshots | Baseline AUC | Improved logistic AUC | Logistic relative AUC change | Improved gradient boosting AUC | Gradient boosting relative AUC change |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2025Q1 | 1503 | 10943 | 0.5924 | 0.6027 | 1.73% | 0.5974 | 0.83% |
| 2025Q2 | 1764 | 8473 | 0.5846 | 0.5824 | -0.38% | 0.5803 | -0.74% |
| 2025Q3 | 1637 | 3282 | 0.5720 | 0.5819 | 1.72% | 0.5929 | 3.65% |

Average relative AUC change across scoreable signup quarters: logistic **1.02%**, gradient boosting **1.25%**.

| Feature | Validation permutation importance | Standard deviation |
| --- | --- | --- |
| company_size | 0.05395 | 0.00688 |
| billing_cycle | 0.05028 | 0.01524 |
| cox_risk_score | 0.02698 | 0.00577 |
| acquisition_channel | 0.01055 | 0.00399 |
| payment_failures_3m | 0.00870 | 0.00298 |
| seats | 0.00428 | 0.00433 |
| tenure_months | 0.00123 | 0.00072 |
| km_hazard | 0.00115 | 0.00618 |
| recent_contraction_flag | 0.00069 | 0.00045 |
| recent_expansion_flag | 0.00000 | 0.00000 |
| discount_flag | -0.00001 | 0.00011 |
| cohort_historical_retention | -0.00035 | 0.00068 |
| usage_trend_3m | -0.00044 | 0.00139 |
| mrr | -0.00391 | 0.01179 |
| plan | -0.00892 | 0.00777 |

In this run, the improved logistic model had point estimates improved for all four reported metrics: roc_auc, pr_auc, brier, top_decile_lift; Bootstrap improvement intervals included zero for roc_auc, pr_auc, top_decile_lift. Its average signup-quarter AUC change was 1.02%; gradient boosting averaged 1.25%. Logistic AUC improved in 2 of 3 scored test signup quarters, and the remaining quarter did not improve. The leading validation permutation feature was `company_size`. Cox associations were strongest for billing_cycle_monthly (1.73), company_size_smb (1.67), company_size_mid (1.28). The simulator explicitly changes churn hazard with tenure, plan, billing cycle, company size, usage, discounts, and payment failures, so these are properties of the simulation and not evidence about a real company. Improvements are simulation-specific and can vary across metrics and signup cohorts.

![Churn Roc](outputs/figures/churn_roc.png)

![Churn Precision Recall](outputs/figures/churn_precision_recall.png)

![Churn Calibration](outputs/figures/churn_calibration.png)

![Churn Cohort Auc](outputs/figures/churn_cohort_auc.png)

## Dashboard and Power BI

[Open the standalone dashboard](dashboard/index.html). A `.pbix` file is **not included**; the preview and Power BI CSV model use the same simulated outputs. Follow [the Power BI build guide](powerbi/BUILD_GUIDE.md).

## Limitations

This project uses simulated data; survival and churn-model results describe only this simulator and are not real-company estimates. Retention is measured at month-start intervals, churn is the first inactive month after the last active month, and post-horizon outcomes are censored. Reactivation is recorded as a new active spell after an inactive gap. LTV uses the configured gross margin and does not include customer-specific service costs. Model improvement can vary by metric and signup cohort; no outcome was tuned toward a target.

## Reproducibility and structure

Python 3.11.18, seed 42. Measured pipeline runtime: 74.27 seconds. Run `make setup` followed by `make all`.

```text
.github/workflows/ci.yml
.gitignore
LICENSE
Makefile
README.md
README.template.md
config.yaml
dashboard/index.html
data/raw/.gitkeep
data/warehouse/.gitkeep
notebooks/01_walkthrough.ipynb
outputs/figures/arpa_trend.png
outputs/figures/churn_calibration.png
outputs/figures/churn_cohort_auc.png
outputs/figures/churn_precision_recall.png
outputs/figures/churn_roc.png
outputs/figures/churn_trend.png
outputs/figures/cohort_logo_heatmap.png
outputs/figures/cohort_nrr_heatmap.png
outputs/figures/cox_hazard_ratios.png
outputs/figures/km_by_channel.png
outputs/figures/km_by_initial_plan.png
outputs/figures/ltv_cac_channel.png
outputs/figures/mrr_movements.png
outputs/figures/mrr_trend.png
outputs/figures/retention_trend.png
outputs/results.json
outputs/tables/01_mrr_monthly.csv
outputs/tables/02_mrr_movements.csv
outputs/tables/03_retention_nrr_grr.csv
outputs/tables/04_churn_rates.csv
outputs/tables/05_arpa_ltv.csv
outputs/tables/06_cac_ltv_cac.csv
outputs/tables/07_cohort_retention.csv
outputs/tables/08_segment_breakdowns.csv
outputs/tables/audit.txt
outputs/tables/cac_by_channel_month.csv
outputs/tables/churn_calibration.csv
outputs/tables/churn_feature_importance.csv
outputs/tables/churn_model_by_cohort.csv
outputs/tables/churn_model_comparison.csv
outputs/tables/churn_model_metrics.csv
outputs/tables/churn_model_test_predictions.csv
outputs/tables/churn_risk_panel.csv
outputs/tables/cohort_retention_monthly.csv
outputs/tables/cohort_retention_quarterly.csv
outputs/tables/cox_hazard_ratios.csv
outputs/tables/cox_ph_check.csv
outputs/tables/diagnosis.txt
outputs/tables/empirical_cohort_ltv.csv
outputs/tables/km_billing_cycle.csv
outputs/tables/km_channel.csv
outputs/tables/km_company_size.csv
outputs/tables/km_initial_plan.csv
outputs/tables/logo_retention_matrix.csv
outputs/tables/ltv_cac_by_channel.csv
outputs/tables/mrr_monthly.csv
outputs/tables/mrr_movements.csv
outputs/tables/mrr_movements_pandas.csv
outputs/tables/nrr_matrix.csv
outputs/tables/reconciliation.csv
outputs/tables/retention_by_channel.csv
outputs/tables/retention_by_plan.csv
outputs/tables/retention_churn.csv
outputs/tables/segment_breakdowns.csv
outputs/tables/survival_concordance.csv
outputs/tables/survival_customers.csv
outputs/tables/survival_logrank.csv
outputs/tables/survival_summary.csv
powerbi/BUILD_GUIDE.md
powerbi/data/dim_channel.csv
powerbi/data/dim_customer.csv
powerbi/data/dim_date.csv
powerbi/data/dim_plan.csv
powerbi/data/fact_cac_channel_month.csv
powerbi/data/fact_churn_risk.csv
powerbi/data/fact_cohort_retention.csv
powerbi/data/fact_mrr_monthly.csv
powerbi/data/fact_mrr_movements.csv
powerbi/data/fact_segments.csv
powerbi/data/fact_survival_customer.csv
powerbi/measures.dax
pytest.ini
requirements.txt
sql/00_schema.sql
sql/01_mrr_monthly.sql
sql/02_mrr_movements.sql
sql/03_retention_nrr_grr.sql
sql/04_churn_rates.sql
sql/05_arpa_ltv.sql
sql/06_cac_ltv_cac.sql
sql/07_cohort_retention.sql
sql/08_segment_breakdowns.sql
src/__init__.py
src/churn_model.py
src/cohorts.py
src/metrics_pandas.py
src/reconcile.py
src/report.py
src/run_pipeline.py
src/simulator.py
src/survival.py
src/warehouse.py
tests/__init__.py
tests/conftest.py
tests/test_churn_model.py
tests/test_cohorts_survival.py
tests/test_reconcile.py
tests/test_report.py
tests/test_simulator.py
tests/test_sql_metrics.py
```
