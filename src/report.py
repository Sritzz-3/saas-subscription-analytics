from __future__ import annotations
import json
import os
import subprocess
import sys
from pathlib import Path
import numpy as np
import pandas as pd

def _table(df, columns=None, formats=None):
    df=df.copy()
    if columns is not None: df=df[columns].copy()
    if formats:
        for col,fmt in formats.items():
            if col in df: df[col]=df[col].map(lambda x: 'NA' if pd.isna(x) else (fmt(x) if callable(fmt) else fmt.format(x)))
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

def _pvalue(value):
    if pd.isna(value): return 'NA'
    return '<0.001' if float(value)<.001 else '{:.3f}'.format(float(value))

def _fmt(value, fmt):
    return 'NA' if value is None or pd.isna(value) else fmt.format(value)

def render(root=Path('.')):
    root=Path(root); data=json.loads((root/'outputs/results.json').read_text()); template=(root/'README.template.md').read_text(); user=_user()
    badges='![MIT](https://img.shields.io/badge/License-MIT-green.svg)'
    if user: badges+=' ![CI](https://github.com/{}/saas-subscription-analytics/actions/workflows/ci.yml/badge.svg)'.format(user)
    model_rows=data['churn_test_metrics']; metric_lookup={(r['model'],r['metric']):r for r in model_rows}
    comparison_lookup={(r['model'],r['metric']):r for r in data['churn_model_comparisons']}
    base_auc=metric_lookup[('baseline_logistic','roc_auc')]['value']; improved_auc=metric_lookup[('improved_logistic','roc_auc')]['value']; auc_gain=comparison_lookup[('improved_logistic','roc_auc')]['relative_improvement']
    summary=('This run contains {:,} simulated customers and {:,} subscription periods. Latest MRR is ${:,.2f} and ARR is ${:,.2f}; trailing-12-month NRR is {:.2%}, GRR is {:.2%}, and monthly logo churn is {:.2%}. Mean channel LTV:CAC is {}. Held-out ROC-AUC was {:.3f} for the baseline and {:.3f} for improved logistic regression ({:+.2%} relative change); average signup-cohort relative AUC change was {:+.2%}.').format(data['customers'],data['subscription_periods'],data['latest_mrr'],data['latest_arr'],data['latest_nrr'],data['latest_grr'],data['monthly_logo_churn'],'{:.2f}'.format(data['ltv_cac']) if data['ltv_cac'] is not None else 'NA',base_auc,improved_auc,auc_gain,data['cohort_average_relative_improvement']['improved_logistic'])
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
    survival_summary=pd.read_csv(root/'outputs/tables/survival_summary.csv').rename(columns={'segment_type':'Dimension','segment':'Group','customers':'Customers','events':'Churn events','median_survival_months':'Median survival (months)','median_defined':'Median defined'})
    surv_head='Overall Kaplan–Meier median survival: **{} months**. Held-out time-split Cox concordance: **{}**. The Cox PH check flagged **{} of {}** coefficients at the 0.05 level.'.format('{:.1f}'.format(data['survival_median_months']) if data['survival_median_months'] is not None else 'not reached',_fmt(data['survival_test_concordance'],'{:.3f}'),data['cox_ph_violations'],len(pd.read_csv(root/'outputs/tables/cox_ph_check.csv')))
    med=survival_summary[['Dimension','Group','Customers','Churn events','Median survival (months)','Median defined']].copy()
    med['Median survival (months)']=med['Median survival (months)'].map(lambda v:'{:.1f}'.format(v) if pd.notna(v) else 'Not reached')
    med['Median defined']=med['Median defined'].map(lambda v:'Yes' if bool(v) else 'No')
    logrank=pd.read_csv(root/'outputs/tables/survival_logrank.csv')
    if len(logrank):
        logrank=logrank.sort_values('p_value_holm').head(20).rename(columns={'segment_type':'Dimension','group_a':'Group A','group_b':'Group B','p_value':'Raw p-value','p_value_holm':'Holm adjusted p-value','p_value_bonferroni':'Bonferroni adjusted p-value'})
        logmd=_table(logrank[['Dimension','Group A','Group B','Raw p-value','Holm adjusted p-value','Bonferroni adjusted p-value']],formats={'Raw p-value':_pvalue,'Holm adjusted p-value':_pvalue,'Bonferroni adjusted p-value':_pvalue})
    else: logmd='No pairwise group tests were estimable.'
    hazards=pd.read_csv(root/'outputs/tables/cox_hazard_ratios.csv'); hazards['effect']=hazards.hazard_ratio.map(lambda x:abs(np.log(x))); top=hazards.sort_values('effect',ascending=False).head(10).rename(columns={'feature':'Feature','hazard_ratio':'Hazard ratio','ci_lower':'95% CI lower','ci_upper':'95% CI upper','p_value':'p-value'})
    hazard_md=_table(top[['Feature','Hazard ratio','95% CI lower','95% CI upper','p-value']],formats={'Hazard ratio':'{:.3f}','95% CI lower':'{:.3f}','95% CI upper':'{:.3f}','p-value':_pvalue})
    survival_block=surv_head+'\n\n#### Median survival by group\n\n'+_table(med)+'\n\n#### Pairwise log-rank tests\n\nShowing the 20 smallest Holm-adjusted p-values; the complete set is in `outputs/tables/survival_logrank.csv`.\n\n'+logmd+'\n\n#### Cox hazard ratios\n\n'+hazard_md
    churn_metrics=pd.read_csv(root/'outputs/tables/churn_model_metrics.csv').rename(columns={'model':'Model','metric':'Metric','value':'Test value','ci_lower':'95% CI lower','ci_upper':'95% CI upper'})
    metric_md=_table(churn_metrics,formats={'Test value':'{:.4f}','95% CI lower':'{:.4f}','95% CI upper':'{:.4f}'})
    comparisons=pd.read_csv(root/'outputs/tables/churn_model_comparison.csv').rename(columns={'model':'Improved model','metric':'Metric','baseline':'Baseline value','model_value':'Improved value','relative_improvement':'Relative improvement','improvement_ci_lower':'Improvement CI lower','improvement_ci_upper':'Improvement CI upper'})
    comp_md=_table(comparisons,formats={'Baseline value':'{:.4f}','Improved value':'{:.4f}','Relative improvement':'{:.2%}','Improvement CI lower':'{:.2%}','Improvement CI upper':'{:.2%}'})
    cohorts=pd.read_csv(root/'outputs/tables/churn_model_by_cohort.csv').rename(columns={'signup_cohort':'Signup cohort','customers':'Customers','rows':'Snapshots','baseline_auc':'Baseline AUC','improved_logistic_auc':'Improved logistic AUC','improved_logistic_relative_improvement':'Logistic relative AUC change','improved_gradient_boosting_auc':'Improved gradient boosting AUC','improved_gradient_boosting_relative_improvement':'Gradient boosting relative AUC change'})
    cohort_md=_table(cohorts,formats={c:'{:.4f}' for c in ['Baseline AUC','Improved logistic AUC','Improved gradient boosting AUC']}|{c:'{:.2%}' for c in ['Logistic relative AUC change','Gradient boosting relative AUC change']})
    importance=pd.read_csv(root/'outputs/tables/churn_feature_importance.csv').head(15).rename(columns={'feature':'Feature','importance_mean':'Validation permutation importance','importance_std':'Standard deviation'})
    importance_md=_table(importance,formats={'Validation permutation importance':'{:.5f}','Standard deviation':'{:.5f}'})
    logistic=comparisons[comparisons['Improved model'].eq('improved_logistic')]
    gain={r['Metric']:r['Relative improvement'] for _,r in logistic.iterrows()}
    helps=[k for k,v in gain.items() if pd.notna(v) and v>0]; nothelps=[k for k,v in gain.items() if pd.notna(v) and v<=0]
    uncertain=[r['Metric'] for _,r in logistic.iterrows() if pd.notna(r['Improvement CI lower']) and r['Improvement CI lower']<=0<=r['Improvement CI upper']]
    cohort_g=cohorts['Logistic relative AUC change']; positive=int((cohort_g>0).sum()); nonpositive=int((cohort_g<=0).sum())
    top_feature=str(importance.iloc[0]['Feature']) if len(importance) else 'no positive validation importance feature'
    top_hr=', '.join('{} ({:.2f})'.format(r['Feature'],r['Hazard ratio']) for _,r in top.head(3).iterrows())
    avg= data['cohort_average_relative_improvement']
    if helps and nothelps: point_text='point estimates improved for {} and were non-positive for {}'.format(', '.join(helps),', '.join(nothelps))
    elif helps: point_text='point estimates improved for all four reported metrics: {}'.format(', '.join(helps))
    else: point_text='point estimates showed no relative improvement on the reported metrics'
    interval_text='Bootstrap improvement intervals included zero for {}'.format(', '.join(uncertain)) if uncertain else 'Bootstrap improvement intervals were above zero for all reported metrics'
    interpretation=('In this run, the improved logistic model had {}; {}. Its average signup-quarter AUC change was {:.2%}; gradient boosting averaged {:.2%}. Logistic AUC improved in {} of {} scored test signup quarters, and the remaining quarter did not improve. The leading validation permutation feature was `{}`. Cox associations were strongest for {}. The simulator explicitly changes churn hazard with tenure, plan, billing cycle, company size, usage, discounts, and payment failures, so these are properties of the simulation and not evidence about a real company. Improvements are simulation-specific and can vary across metrics and signup cohorts.').format(point_text,interval_text,avg['improved_logistic'],avg['improved_gradient_boosting'],positive,positive+nonpositive,top_feature,top_hr)
    survival_figs='\n\n'.join('![{}]({})'.format(p.stem.replace('_',' ').title(),p.as_posix()) for p in [Path('outputs/figures/km_by_initial_plan.png'),Path('outputs/figures/km_by_channel.png'),Path('outputs/figures/cox_hazard_ratios.png')])
    churn_figs='\n\n'.join('![{}]({})'.format(p.stem.replace('_',' ').title(),p.as_posix()) for p in [Path('outputs/figures/churn_roc.png'),Path('outputs/figures/churn_precision_recall.png'),Path('outputs/figures/churn_calibration.png'),Path('outputs/figures/churn_cohort_auc.png')])
    try: structure=subprocess.run(['git','ls-files'],cwd=root,capture_output=True,text=True,check=True).stdout.strip()
    except Exception: structure='(git ls-files unavailable)'
    if not structure: structure='(no tracked files yet)'
    replacements={'{{badges}}':badges,'{{summary}}':summary,'{{diagnosis}}':diag,'{{headline}}':_table(headline),'{{bridge}}':bridge_md,'{{retention}}':retention_md,'{{channels}}':channels_md+'\n\nEmpirical gross-margin LTV is cumulative realized gross-margin revenue per signup-cohort customer for fully observed 12- and 24-month cohorts.\n\n'+empirical_md,'{{segments}}':segments_md,'{{reconciliation}}':recon_md,'{{figures}}':figs,'{{survival}}':survival_block,'{{survival_figures}}':survival_figs,'{{churn_metrics}}':metric_md,'{{churn_comparison}}':comp_md,'{{churn_cohorts}}':cohort_md+'\n\nAverage relative AUC change across scoreable signup quarters: logistic **{:.2%}**, gradient boosting **{:.2%}**.'.format(avg['improved_logistic'],avg['improved_gradient_boosting']),'{{churn_importance}}':importance_md,'{{interpretation}}':interpretation,'{{churn_figures}}':churn_figs,'{{python_version}}':'.'.join(map(str,sys.version_info[:3])),'{{seed}}':str(data['seed']),'{{runtime}}':'{:.2f}'.format(data['runtime_seconds']),'{{structure}}':structure}
    text=template
    for key,val in replacements.items(): text=text.replace(key,val)
    for bad in ('{{','}}','TODO','TBD','p=0',"{'"):
        if bad in text: raise ValueError('README contains forbidden token {}'.format(bad))
    (root/'README.md').write_text(text)
