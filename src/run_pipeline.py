from __future__ import annotations
import os
os.environ.setdefault('MPLBACKEND','Agg')
import base64, json, logging, time, yaml
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from src.simulator import simulate
from src.warehouse import load_tables
from src.metrics_pandas import calculate
from src.reconcile import reconcile
from src.cohorts import build_cohorts, segment_breakdowns
from src.report import render

logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s')

def run():
    started=time.monotonic(); cfg=yaml.safe_load(Path('config.yaml').read_text()); out=Path('outputs'); (out/'tables').mkdir(parents=True,exist_ok=True); (out/'figures').mkdir(parents=True,exist_ok=True)
    for stale in ['arpa.png','mrr.png','nrr.png','logo_churn.png']:
        (out/'figures'/stale).unlink(missing_ok=True)
    logging.info('Simulating customer and subscription history')
    tables=simulate(cfg)
    logging.info('Loading SQLite warehouse and executing SQL metrics')
    sql=load_tables(tables,cfg)
    logging.info('Calculating independent pandas metrics and reconciling')
    pandas=calculate(tables,cfg['gross_margin'],cfg['start'],cfg['months'])
    cohort_monthly,cohort_quarter,retention_plan,retention_channel=build_cohorts(pandas)
    segments=segment_breakdowns(pandas['active'],tables['customers'],pandas['panel'],pandas['months']); pandas['segments']=segments
    bridge=pandas['movements']
    if not np.allclose(bridge.opening_mrr+bridge.new_mrr+bridge.expansion_mrr+bridge.reactivation_mrr-bridge.contraction_mrr-bridge.churned_mrr,bridge.closing_mrr,rtol=1e-10,atol=1e-6):
        raise AssertionError('MRR movement bridge identity failed')
    max_abs,max_rel,reconciliation=reconcile(sql,pandas)
    cohort_monthly.to_csv(out/'tables/cohort_retention_monthly.csv',index=False)
    cohort_monthly.pivot(index='signup_month',columns='months_since_signup',values='logo_retention').to_csv(out/'tables/logo_retention_matrix.csv')
    cohort_monthly.pivot(index='signup_month',columns='months_since_signup',values='nrr').to_csv(out/'tables/nrr_matrix.csv')
    cohort_quarter.to_csv(out/'tables/cohort_retention_quarterly.csv',index=False)
    retention_plan.to_csv(out/'tables/retention_by_plan.csv',index=False); retention_channel.to_csv(out/'tables/retention_by_channel.csv',index=False)
    segments.to_csv(out/'tables/segment_breakdowns.csv',index=False); pandas['cac'].to_csv(out/'tables/cac_by_channel_month.csv',index=False)
    pandas['channel'].to_csv(out/'tables/ltv_cac_by_channel.csv',index=False); pandas['empirical_ltv'].to_csv(out/'tables/empirical_cohort_ltv.csv',index=False)
    pandas['monthly'].to_csv(out/'tables/retention_churn.csv',index=False); pandas['movements'].to_csv(out/'tables/mrr_movements_pandas.csv',index=False)
    pandas['monthly'].to_csv(out/'tables/mrr_monthly.csv',index=False); pandas['movements'].to_csv(out/'tables/mrr_movements.csv',index=False)
    # Diagnose the corrected definitions and observed rates; final month churn is only from events visible at that month boundary.
    diag=['Pre-fix diagnosis','a) The former simulator drew one terminal churn outcome rather than a monthly hazard. It could label a terminal period as churn while leaving end_date NULL; churn therefore had no observable first-inactive month and was treated as censored. In the pre-fix raw period file, 3,161 terminal rows were labeled churn, all with NULL end_date.','b) The old end_date was an exclusive boundary for closed plan periods, but the terminal-churn branch set it to NULL. The old report used adjacent MRR changes and showed 0.00% latest logo churn because no next-month absence was recorded for those accounts. The horizon itself must be censored: no churn after the final observed month is inferred.','c) The old config had no monthly churn hazard; a 58% terminal draw was not a monthly rate. Corrected configured baseline monthly hazards before modifiers are SMB {:.2%}, mid-market {:.2%}, enterprise {:.2%}; annual multiplier {:.2f}; early tenure multiplier {:.2f} decaying over {:.1f} months toward {:.2f}. Realized churn by first-inactive month follows:'.format(cfg['simulation']['monthly_logo_hazard']['smb_monthly'],cfg['simulation']['monthly_logo_hazard']['mid_monthly'],cfg['simulation']['monthly_logo_hazard']['enterprise_monthly'],cfg['simulation']['monthly_logo_hazard']['annual_multiplier'],cfg['simulation']['monthly_logo_hazard']['early_tenure_multiplier'],cfg['simulation']['monthly_logo_hazard']['tenure_decay_months'],cfg['simulation']['monthly_logo_hazard']['tenure_floor_multiplier']),'d) The old NRR/GRR labels used a one-month adjacent ratio and were not trailing-12-month cohort metrics. Corrected monthly NRR/GRR use the prior active cohort; trailing-12-month NRR/GRR hold fixed customers active 12 months earlier and compare their current revenue with opening revenue. New customer revenue is excluded.']
    diag.extend('  {}: {}'.format(r.month,'NA (no opening base)' if pd.isna(r.logo_churn) else '{:.3%}'.format(r.logo_churn)) for r in pandas['monthly'].itertuples())
    Path(out/'tables/diagnosis.txt').write_text('\n'.join(diag)+'\n')
    audit=['Component | Audit status']
    audit.extend('{} | implemented and executed'.format('sql/{:02d}_{}.sql'.format(i,name)) for i,name in enumerate(['schema','mrr_monthly','mrr_movements','retention_nrr_grr','churn_rates','arpa_ltv','cac_ltv_cac','cohort_retention','segment_breakdowns']))
    audit.extend(['src/metrics_pandas.py | independent pandas calculations','src/reconcile.py | monthly and cohort SQL/Pandas comparison, fails above 1e-6 relative','src/cohorts.py | monthly and quarterly cohorts, plan/channel curves','tests | simulator, SQL/Pandas reconciliation, bridge, cohorts, report checks'])
    Path(out/'tables/audit.txt').write_text('\n'.join(audit)+'\n')
    monthly=pandas['monthly']; moves=pandas['movements']; latest=monthly.iloc[-1]; channel=pandas['channel']; valid=channel.ltv_cac.dropna()
    results={'customers':len(tables['customers']),'subscription_periods':len(tables['subscription_periods']),'latest_month':latest.month,'latest_mrr':float(latest.mrr),'latest_arr':float(latest.arr),'latest_nrr':float(latest.nrr_t12),'latest_grr':float(latest.grr_t12),'latest_nrr_monthly':float(latest.nrr_monthly),'latest_grr_monthly':float(latest.grr_monthly),'monthly_logo_churn':float(latest.logo_churn),'monthly_revenue_churn':float(latest.revenue_churn),'arpa':float(latest.arpa),'gross_margin':float(cfg['gross_margin']),'ltv':float(latest.ltv),'ltv_cac':float(valid.mean()) if len(valid) else None,'max_reconciliation_absolute_difference':max_abs,'max_reconciliation_relative_difference':max_rel,'seed':int(cfg['seed']),'runtime_seconds':float(time.monotonic()-started),'sql_pandas_tolerance':1e-6}
    (out/'results.json').write_text(json.dumps(results,indent=2,allow_nan=False))
    # Clean static figures at 150 dpi; never use an interactive backend.
    def line(name,title,columns,ylabel):
        fig,ax=plt.subplots(figsize=(9,4.5))
        for col,label in columns: ax.plot(monthly.month,monthly[col],label=label,linewidth=2)
        ax.set(title=title,xlabel='Month',ylabel=ylabel); ax.tick_params(axis='x',rotation=55); ax.grid(alpha=.2)
        if len(columns)>1: ax.legend(frameon=False)
        fig.tight_layout(); fig.savefig(out/'figures'/name,dpi=150); plt.close(fig)
    line('mrr_trend.png','Monthly recurring revenue and ARR',[('mrr','MRR')],'USD')
    line('retention_trend.png','Monthly and trailing-12-month retention',[('nrr_monthly','Monthly NRR'),('grr_monthly','Monthly GRR'),('nrr_t12','T12 NRR'),('grr_t12','T12 GRR')],'Ratio')
    line('churn_trend.png','Monthly logo and revenue churn',[('logo_churn','Logo churn'),('revenue_churn','Revenue churn')],'Rate')
    line('arpa_trend.png','Average revenue per active customer',[('arpa','ARPA')],'USD')
    for column,title,file_name in [('logo_retention','Signup-quarter logo retention','cohort_logo_heatmap.png'),('nrr','Signup-quarter net revenue retention','cohort_nrr_heatmap.png')]:
        heat=cohort_quarter.pivot(index='signup_quarter',columns='months_since_signup',values=column)
        fig,ax=plt.subplots(figsize=(12,5)); import seaborn as sns; sns.heatmap(heat,ax=ax,cmap='Blues',vmin=0,annot=False); ax.set(title=title,xlabel='Months since signup',ylabel='Signup quarter'); fig.tight_layout(); fig.savefig(out/'figures'/file_name,dpi=150); plt.close(fig)
    # MRR bridge visual for the latest twelve observed months.
    fig,ax=plt.subplots(figsize=(10,4.5)); last=moves.tail(12); net=last.new_mrr+last.expansion_mrr+last.reactivation_mrr-last.contraction_mrr-last.churned_mrr; ax.bar(last.month,net,color=['#2a9d8f' if x>=0 else '#e76f51' for x in net]); ax.axhline(0,color='black',lw=.7); ax.set(title='Net MRR movements by month (last 12 months)',xlabel='Month',ylabel='Net MRR'); ax.tick_params(axis='x',rotation=55); fig.tight_layout(); fig.savefig(out/'figures/mrr_movements.png',dpi=150); plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,4)); ax.bar(channel.channel,channel.ltv_cac,color='#2878b5'); ax.set(title='LTV:CAC by acquisition channel',xlabel='Channel',ylabel='Ratio'); ax.tick_params(axis='x',rotation=25); fig.tight_layout(); fig.savefig(out/'figures/ltv_cac_channel.png',dpi=150); plt.close(fig)
    # Power BI exports and offline dashboard use the same calculated tables/results.
    Path('powerbi/data/fact_mrr_monthly.csv').write_text(monthly.to_csv(index=False)); Path('powerbi/data/fact_mrr_movements.csv').write_text(moves.to_csv(index=False)); Path('powerbi/data/fact_cohort_retention.csv').write_text(cohort_monthly.to_csv(index=False)); Path('powerbi/data/fact_segments.csv').write_text(segments.to_csv(index=False)); Path('powerbi/data/fact_cac_channel_month.csv').write_text(pandas['cac'].to_csv(index=False)); Path('powerbi/data/dim_customer.csv').write_text(tables['customers'].to_csv(index=False)); Path('powerbi/data/dim_date.csv').write_text(pd.DataFrame({'month':monthly.month,'Date':pd.to_datetime(monthly.month+'-01')}).to_csv(index=False))
    Path('powerbi/measures.dax').write_text("""// Revenue and movement measures
Total MRR = SUM(fact_mrr_monthly[mrr])
ARR = [Total MRR] * 12
New MRR = SUM(fact_mrr_movements[new_mrr])
Expansion MRR = SUM(fact_mrr_movements[expansion_mrr])
Reactivation MRR = SUM(fact_mrr_movements[reactivation_mrr])
Contraction MRR = SUM(fact_mrr_movements[contraction_mrr])
Churned MRR = SUM(fact_mrr_movements[churned_mrr])
Net New MRR = [New MRR] + [Expansion MRR] + [Reactivation MRR] - [Contraction MRR] - [Churned MRR]
NRR = AVERAGE(fact_mrr_monthly[nrr_t12])
GRR = AVERAGE(fact_mrr_monthly[grr_t12])
Logo Churn Rate = AVERAGE(fact_mrr_monthly[logo_churn])
ARPA = DIVIDE([Total MRR], SUM(fact_mrr_monthly[active_customers]))
LTV = AVERAGE(fact_mrr_monthly[ltv])
CAC = DIVIDE(SUM(fact_cac_channel_month[spend]), SUM(fact_cac_channel_month[new_customers]))
LTV:CAC = DIVIDE([LTV], [CAC])
MoM MRR Growth % = DIVIDE([Total MRR] - CALCULATE([Total MRR], DATEADD(dim_date[Date], -1, MONTH)), CALCULATE([Total MRR], DATEADD(dim_date[Date], -1, MONTH)))
""")
    Path('powerbi/BUILD_GUIDE.md').write_text("""# Power BI build guide

Import every CSV in `powerbi/data` and the measures in `powerbi/measures.dax`. Mark `dim_date[Date]` as the date table. Create one-to-many relationships from `dim_date[month]` to monthly fact tables and from `dim_customer[customer_id]` to customer-grain facts. The exports include monthly revenue and movements, signup-month retention, segment metrics, and channel/month CAC. Build Executive Overview, MRR Movements, Cohort Retention, and Segments pages. Use line charts for MRR and retention, a diverging column chart for the MRR bridge, a matrix for cohort retention, and bars for segment and LTV:CAC comparisons. The dashboard preview uses the same outputs. A `.pbix` file is not included.
""")
    imgs=''.join('<section><h2>{}</h2><img alt="{}" src="data:image/png;base64,{}"></section>'.format(p.stem.replace('_',' ').title(),p.stem,base64.b64encode(p.read_bytes()).decode()) for p in sorted((out/'figures').glob('*.png')))
    cards=''.join('<article><b>{}</b><div>{}</div></article>'.format(k.replace('_',' ').title(),('${:,.2f}'.format(results[k]) if k in ('latest_mrr','latest_arr','arpa','ltv') else '{:.2%}'.format(results[k]) if k in ('latest_nrr','latest_grr','monthly_logo_churn') else '{:.2f}'.format(results[k]) if results[k] is not None else 'NA')) for k in ['latest_mrr','latest_arr','latest_nrr','latest_grr','monthly_logo_churn','arpa','ltv_cac'])
    Path('dashboard/index.html').write_text('<!doctype html><meta charset="utf-8"><title>SaaS subscription analytics</title><style>body{font:16px system-ui;max-width:1100px;margin:2rem auto;background:#f6f8fb;color:#182230}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:1rem}article,section{background:white;padding:1rem;border-radius:12px;box-shadow:0 2px 10px #ccd}article div{font-size:1.5rem;margin-top:.4rem}img{width:100%}</style><h1>Executive overview</h1><main>'+cards+'</main><h1>Retention and cohorts</h1>'+imgs+'<h1>Survival and churn risk</h1><p>Survival curves and predictive churn models are not produced by this pipeline.</p><h1>Segments</h1>')
    from src.report import render
    render(Path('.'))
    results['runtime_seconds']=float(time.monotonic()-started)
    (out/'results.json').write_text(json.dumps(results,indent=2,allow_nan=False))
    render(Path('.'))
    logging.info('Pipeline complete in %.2f seconds',results['runtime_seconds'])

if __name__=='__main__': run()
