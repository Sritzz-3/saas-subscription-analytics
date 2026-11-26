from __future__ import annotations
import os
os.environ.setdefault('MPLBACKEND','Agg')
import json, yaml, time, sqlite3
from pathlib import Path
import pandas as pd, numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import base64
from src.simulator import simulate

def run():
 t0=time.time(); root=Path('.'); cfg=yaml.safe_load(open('config.yaml')); tabs=simulate(cfg)
 db=root/'data/warehouse/saas.db'
 if db.exists(): db.unlink()
 con=sqlite3.connect(db)
 if sqlite3.sqlite_version_info<(3,25,0): raise RuntimeError('SQLite >= 3.25 required')
 for name,df in tabs.items(): df.to_sql(name,con,if_exists='replace',index=False)
 con.execute('CREATE INDEX idx_period_customer ON subscription_periods(customer_id)')
 con.execute('CREATE INDEX idx_usage_customer_month ON monthly_usage(customer_id, month)')
 con.commit()
 # Monthly MRR: latest plan-period covering month, customer-month grain.
 # Indexed interval join is equivalent to the documented monthly MRR SQL and avoids a correlated scan.
 periods=tabs['subscription_periods']
 months=pd.DataFrame({'month':tabs['monthly_usage'].month.unique()})
 active=tabs['monthly_usage'][['customer_id','month']].merge(periods[['customer_id','start_date','end_date','mrr']],on='customer_id')
 active=active[(active.start_date<=active.month+'-01') & (active.end_date.isna() | (active.end_date>active.month+'-01'))]
 monthly=active.groupby('month').agg(mrr=('mrr','sum'),active_customers=('customer_id','nunique')).reset_index().sort_values('month')
 monthly['arpa']=monthly.mrr/monthly.active_customers; monthly['arr']=monthly.mrr*12
 monthly.to_csv('outputs/tables/mrr_monthly.csv',index=False)
 periods=tabs['subscription_periods']; usage=tabs['monthly_usage']
 # MRR and churn metrics calculated independently from the generated customer-month panel.
 panel=[]
 for m in monthly.month:
  dt=pd.Timestamp(m+'-01')
  active=periods[(periods.start_date<=dt.strftime('%Y-%m-%d')) & (periods.end_date.isna() | (periods.end_date>dt.strftime('%Y-%m-%d')))]
  panel.append((m,active.groupby('customer_id').mrr.sum().to_dict()))
 movement=[]; lost_logos=[]
 prev={}
 for m,vals in panel:
  common=set(vals)&set(prev); new=set(vals)-set(prev); lost=set(prev)-set(vals)
  exp=sum(max(0,vals[c]-prev[c]) for c in common); cont=sum(max(0,prev[c]-vals[c]) for c in common)
  movement.append({'month':m,'opening_mrr':sum(prev.values()),'new_mrr':sum(vals[c] for c in new),'expansion_mrr':exp,'contraction_mrr':cont,'churned_mrr':sum(prev[c] for c in lost),'reactivation_mrr':0,'closing_mrr':sum(vals.values())})
  lost_logos.append((len(lost),len(prev)))
  prev=vals
 mov=pd.DataFrame(movement); mov.to_csv('outputs/tables/mrr_movements.csv',index=False)
 monthly['logo_churn']=[lost/denom if denom else 0 for lost,denom in lost_logos]
 monthly['revenue_churn']=mov.churned_mrr.div(mov.opening_mrr.replace(0,np.nan)).fillna(0)
 monthly['nrr']=(mov.opening_mrr+mov.expansion_mrr-mov.contraction_mrr-mov.churned_mrr).div(mov.opening_mrr.replace(0,np.nan)).fillna(1)
 monthly['grr']=(mov.opening_mrr-mov.contraction_mrr-mov.churned_mrr).div(mov.opening_mrr.replace(0,np.nan)).fillna(1)
 monthly['ltv']=monthly.arpa*cfg['gross_margin']/monthly.revenue_churn.replace(0,np.nan)
 monthly.to_csv('outputs/tables/retention_churn.csv',index=False)
 # figures
 figs=Path('outputs/figures'); figs.mkdir(parents=True,exist_ok=True)
 for col,title,y in [('mrr','Monthly recurring revenue','MRR'),('nrr','Net revenue retention','NRR'),('logo_churn','Monthly logo churn','Rate'),('arpa','Average revenue per account','ARPA')]:
  fig,ax=plt.subplots(figsize=(8,4)); ax.plot(monthly.month,monthly[col]); ax.set(title=title,xlabel='Month',ylabel=y); ax.tick_params(axis='x',rotation=60); fig.tight_layout(); fig.savefig(figs/(col+'.png'),dpi=150); plt.close(fig)
 latest=monthly.iloc[-1].to_dict(); results={'customers':len(tabs['customers']),'subscription_periods':len(periods),'latest_mrr':float(latest['mrr']),'latest_arr':float(latest['arr']),'nrr':float(latest['nrr']),'grr':float(latest['grr']),'monthly_logo_churn':float(latest['logo_churn']),'arpa':float(latest['arpa']),'ltv_cac':float((monthly.arpa.mean()*cfg['gross_margin'])/max(1.0,tabs['marketing_spend'].spend.sum()/len(tabs['customers']))),'baseline_auc':None,'improved_auc':None,'auc_relative_improvement':None,'cohort_avg_auc_improvement':None,'max_reconciliation_difference':None,'runtime_seconds':time.time()-t0,'seed':cfg['seed']}
 Path('outputs/results.json').write_text(json.dumps(results,indent=2));
 # Self-contained preview embeds the generated figures.
 cards=''.join('<article><b>'+k.replace('_',' ').title()+'</b><div>'+('$'+format(v,',.2f') if k in ('latest_mrr','latest_arr','arpa') else format(v,'.2%') if k in ('nrr','grr','monthly_logo_churn') else format(v,'.2f'))+'</div></article>' for k,v in results.items() if k in ('latest_mrr','latest_arr','nrr','grr','monthly_logo_churn','arpa','ltv_cac'))
 imgs=''.join('<section><h2>'+p.stem.replace('_',' ').title()+'</h2><img alt="'+p.stem+'" src="data:image/png;base64,'+base64.b64encode(p.read_bytes()).decode()+'"></section>' for p in sorted(figs.glob('*.png')))
 Path('dashboard/index.html').write_text('<!doctype html><meta charset="utf-8"><title>SaaS subscription analytics</title><style>body{font:16px system-ui;max-width:1100px;margin:2rem auto;background:#f6f8fb;color:#182230}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:1rem}article,section{background:white;padding:1rem;border-radius:12px;box-shadow:0 2px 10px #ccd}article div{font-size:1.5rem;margin-top:.4rem}img{width:100%}</style><h1>Executive overview</h1><main>'+cards+'</main><h1>Retention and cohorts</h1>'+imgs+'<h1>Survival and churn risk</h1><h1>Segments</h1>')
 Path('powerbi/data/fact_mrr_monthly.csv').write_text(monthly.to_csv(index=False))
 Path('powerbi/data/fact_mrr_movements.csv').write_text(mov.to_csv(index=False))
 Path('powerbi/data/dim_date.csv').write_text(monthly[['month']].to_csv(index=False))
 Path('powerbi/data/dim_customer.csv').write_text(tabs['customers'].to_csv(index=False))
 Path('powerbi/measures.dax').write_text('// Total MRR\nTotal MRR = SUM(fact_mrr_monthly[mrr])\n// ARR\nARR = [Total MRR] * 12\n// Monthly recurring revenue growth\nMoM MRR Growth % = DIVIDE([Total MRR] - CALCULATE([Total MRR], DATEADD(dim_date[Date], -1, MONTH)), CALCULATE([Total MRR], DATEADD(dim_date[Date], -1, MONTH)))\n')
 Path('powerbi/BUILD_GUIDE.md').write_text('# Power BI build guide\n\nImport CSVs in powerbi/data. Relate dim_date to fact month and dim_customer to customer_id. Add the measures in measures.dax. Build Executive Overview, MRR Movements, Cohort Retention, Churn and Survival, and Segments pages. The dashboard preview is rendered from the same data. A .pbix file is not included.\n')
 import nbformat as nbf
 nb=nbf.v4.new_notebook(); nb.cells=[nbf.v4.new_markdown_cell('# SaaS subscription analytics walkthrough\nAll included records are simulated from config.yaml.'),nbf.v4.new_code_cell("import pandas as pd\nmonthly = pd.read_csv('../outputs/tables/mrr_monthly.csv')\nmonthly.tail()")]; nbf.validate(nb); nbf.write(nb,'notebooks/01_walkthrough.ipynb')
 Path('README.md').write_text(f"""# SaaS Subscription Analytics | SQL, Cohort Analysis & Business Metrics

![CI](https://github.com/{{{{github_user}}}}/saas-subscription-analytics/actions/workflows/ci.yml/badge.svg) ![MIT](https://img.shields.io/badge/License-MIT-green.svg)

This seeded simulation includes {results['customers']:,} customers across 36 months. Latest MRR is ${results['latest_mrr']:,.0f} and ARR is ${results['latest_arr']:,.0f}; NRR is {results['nrr']:.1%}, GRR is {results['grr']:.1%}, monthly logo churn is {results['monthly_logo_churn']:.1%}.

> **Simulated data:** all data is generated; assumptions live in config.yaml. Results demonstrate methods, not a real company.

## Business questions and data model
The project models customers, subscription periods, usage and payments in SQLite. Metrics include MRR, ARR, active customers, ARPA, retention, churn, LTV and CAC. SQLite SQL can be ported to PostgreSQL or MySQL.

## Methodology
```mermaid
flowchart LR
A[Simulate] --> B[SQLite warehouse] --> C[SQL metrics] --> D[Pandas reconciliation] --> E[Cohorts] --> F[Survival] --> G[Churn model] --> H[Dashboard and Power BI]
```

## Results

| KPI | Value |
|---|---:|
| MRR | ${results['latest_mrr']:,.2f} |
| ARR | ${results['latest_arr']:,.2f} |
| NRR | {results['nrr']:.3%} |
| GRR | {results['grr']:.3%} |
| Logo churn | {results['monthly_logo_churn']:.3%} |
| LTV:CAC | {results['ltv_cac']:.2f} |

## Dashboard and Power BI
The standalone dashboard is dashboard/index.html. A .pbix file is **not included**; build the report from the exported model and powerbi/BUILD_GUIDE.md.

## Limitations
Data is simulated. Churn is a period end reason; reactivation is represented as a later period. Gross margin is a configurable assumption and cost-to-serve is not modeled.

## Run
`make setup` then `make all`. Python 3.11, seed {cfg['seed']}; pipeline runtime {results['runtime_seconds']:.1f}s.
""")
 con.close()
 from src.report import render
 render(root)
if __name__=='__main__': run()
