from __future__ import annotations
import json
import os
import subprocess
import sys
from pathlib import Path
import pandas as pd

def _table(df, columns=None, formats=None):
    df=df.copy()
    if columns is not None: df=df[columns].copy()
    if formats:
        for col,fmt in formats.items():
            if col in df: df[col]=df[col].map(lambda x: 'NA' if pd.isna(x) else fmt.format(x))
    heads=[str(x) for x in df.columns]
    lines=['| '+' | '.join(heads)+' |','| '+' | '.join(['---']*len(heads))+' |']
    lines.extend('| '+' | '.join('' if pd.isna(v) else str(v).replace('|','\\|') for v in row)+' |' for row in df.itertuples(index=False,name=None))
    return '\n'.join(lines)

def _user():
    repo=os.environ.get('GITHUB_REPOSITORY','')
    if '/' in repo: return repo.split('/')[0]
    try:
        p=subprocess.run(['gh','api','user','--jq','.login'],capture_output=True,text=True,timeout=8,check=True)
        return p.stdout.strip()
    except Exception:
        if '/' in repo: return repo.split('/')[0]
        try:
            remote=subprocess.run(['git','remote','get-url','origin'],capture_output=True,text=True,timeout=3,check=True).stdout.strip()
            return remote.removesuffix('.git').rstrip('/').split('/')[-2]
        except Exception: return ''

def render(root=Path('.')):
    root=Path(root); data=json.loads((root/'outputs/results.json').read_text()); template=(root/'README.template.md').read_text(); user=_user()
    badges='![MIT](https://img.shields.io/badge/License-MIT-green.svg)'
    if user: badges+=' ![CI](https://github.com/{}/saas-subscription-analytics/actions/workflows/ci.yml/badge.svg)'.format(user)
    summary=('This run contains {:,} simulated customers and {:,} subscription periods. Latest MRR is ${:,.2f} and ARR is ${:,.2f}; trailing-12-month NRR is {:.2%}, GRR is {:.2%}, and monthly logo churn is {:.2%}. Mean channel LTV:CAC is {}.').format(data['customers'],data['subscription_periods'],data['latest_mrr'],data['latest_arr'],data['latest_nrr'],data['latest_grr'],data['monthly_logo_churn'],'{:.2f}'.format(data['ltv_cac']) if data['ltv_cac'] is not None else 'NA')
    headline=pd.DataFrame([{'Metric':'Latest MRR','Value':'${:,.2f}'.format(data['latest_mrr'])},{'Metric':'Latest ARR','Value':'${:,.2f}'.format(data['latest_arr'])},{'Metric':'Trailing-12-month NRR','Value':'{:.2%}'.format(data['latest_nrr'])},{'Metric':'Trailing-12-month GRR','Value':'{:.2%}'.format(data['latest_grr'])},{'Metric':'Monthly NRR','Value':'{:.2%}'.format(data['latest_nrr_monthly'])},{'Metric':'Monthly GRR','Value':'{:.2%}'.format(data['latest_grr_monthly'])},{'Metric':'Monthly logo churn','Value':'{:.2%}'.format(data['monthly_logo_churn'])},{'Metric':'Monthly revenue churn','Value':'{:.2%}'.format(data['monthly_revenue_churn'])},{'Metric':'ARPA','Value':'${:,.2f}'.format(data['arpa'])},{'Metric':'Formula LTV','Value':'${:,.2f}'.format(data['ltv'])},{'Metric':'Mean channel LTV:CAC','Value':'{:.2f}'.format(data['ltv_cac']) if data['ltv_cac'] is not None else 'NA'}])
    bridge=pd.read_csv(root/'outputs/tables/mrr_movements_pandas.csv').tail(12)
    bridge_md=_table(bridge.rename(columns={'month':'Month','opening_mrr':'Opening','new_mrr':'New','expansion_mrr':'Expansion','reactivation_mrr':'Reactivation','contraction_mrr':'Contraction','churned_mrr':'Churned','closing_mrr':'Closing'})[['Month','Opening','New','Expansion','Reactivation','Contraction','Churned','Closing']],formats={x:'${:,.0f}' for x in ['Opening','New','Expansion','Reactivation','Contraction','Churned','Closing']})
    ret=pd.read_csv(root/'outputs/tables/retention_churn.csv').tail(12).rename(columns={'month':'Month','nrr_monthly':'Monthly NRR','grr_monthly':'Monthly GRR','nrr_t12':'T12 NRR','grr_t12':'T12 GRR','logo_churn':'Logo churn','logo_churn_annualized':'Annualized logo churn','revenue_churn':'Revenue churn','revenue_churn_annualized':'Annualized revenue churn'})
    retcols=['Month','Monthly NRR','Monthly GRR','T12 NRR','T12 GRR','Logo churn','Annualized logo churn','Revenue churn','Annualized revenue churn']
    retention_md=_table(ret[retcols],formats={x:'{:.2%}' for x in retcols if x!='Month'})
    channels=pd.read_csv(root/'outputs/tables/ltv_cac_by_channel.csv').rename(columns={'channel':'Channel','arpa':'ARPA','monthly_revenue_churn':'Revenue churn','ltv':'Formula LTV','cac':'CAC','ltv_cac':'LTV:CAC','cac_payback_months':'Payback months'})
    channels_md=_table(channels,formats={'ARPA':'${:,.2f}','Revenue churn':'{:.2%}','Formula LTV':'${:,.2f}','CAC':'${:,.2f}','LTV:CAC':'{:.2f}','Payback months':'{:.1f}'})
    empirical=pd.read_csv(root/'outputs/tables/empirical_cohort_ltv.csv').groupby('horizon_months').gross_margin_ltv.mean().reset_index().rename(columns={'horizon_months':'Observed horizon (months)','gross_margin_ltv':'Mean empirical cohort LTV'})
    empirical_md=_table(empirical,formats={'Mean empirical cohort LTV':'${:,.2f}'})
    seg=pd.read_csv(root/'outputs/tables/segment_breakdowns.csv'); seg=seg[seg.month.eq(seg.month.max())].rename(columns={'segment_type':'Dimension','segment':'Segment','mrr':'MRR','active_customers':'Active customers','nrr_monthly':'Monthly NRR','logo_churn':'Logo churn'})
    segments_md=_table(seg[['Dimension','Segment','MRR','Active customers','Monthly NRR','Logo churn']],formats={'MRR':'${:,.0f}','Monthly NRR':'{:.2%}','Logo churn':'{:.2%}'})
    rec=pd.read_csv(root/'outputs/tables/reconciliation.csv'); max_abs=float(rec.max_absolute_difference.max()); max_rel=float(rec.max_relative_difference.max())
    recon_md='Max absolute difference: **{:.3g}**. Max relative difference: **{:.3g}** (required limit: 1e-6).'.format(max_abs,max_rel)
    diag='```text\n'+(root/'outputs/tables/diagnosis.txt').read_text().rstrip()+'\n```'
    figs='\n\n'.join('![{}]({})'.format(p.stem.replace('_',' ').title(),p.as_posix()) for p in [Path('outputs/figures/mrr_trend.png'),Path('outputs/figures/mrr_movements.png'),Path('outputs/figures/retention_trend.png'),Path('outputs/figures/churn_trend.png'),Path('outputs/figures/cohort_logo_heatmap.png'),Path('outputs/figures/cohort_nrr_heatmap.png'),Path('outputs/figures/ltv_cac_channel.png')])
    try: structure=subprocess.run(['git','ls-files'],cwd=root,capture_output=True,text=True,check=True).stdout.strip()
    except Exception: structure='(git ls-files unavailable)'
    if not structure: structure='(no tracked files yet)'
    replacements={'{{badges}}':badges,'{{summary}}':summary,'{{diagnosis}}':diag,'{{headline}}':_table(headline),'{{bridge}}':bridge_md,'{{retention}}':retention_md,'{{channels}}':channels_md+'\n\nEmpirical gross-margin LTV is cumulative realized gross-margin revenue per signup-cohort customer for fully observed 12- and 24-month cohorts.\n\n'+empirical_md,'{{segments}}':segments_md,'{{reconciliation}}':recon_md,'{{figures}}':figs,'{{python_version}}':'.'.join(map(str,sys.version_info[:3])),'{{seed}}':str(data['seed']),'{{runtime}}':'{:.2f}'.format(data['runtime_seconds']),'{{structure}}':structure}
    text=template
    for key,val in replacements.items(): text=text.replace(key,val)
    for bad in ('{{','}}','TODO','TBD','p=0',"{'"):
        if bad in text: raise ValueError('README contains forbidden token {}'.format(bad))
    (root/'README.md').write_text(text)
