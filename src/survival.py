from __future__ import annotations
import itertools
import logging
from pathlib import Path
import numpy as np
import pandas as pd
from lifelines import CoxPHFitter, KaplanMeierFitter
from lifelines.statistics import logrank_test, proportional_hazard_test
from lifelines.utils import concordance_index
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def build_survival_table(tables, start, n_months):
    customers=tables['customers'].copy(); periods=tables['subscription_periods']; usage=tables['monthly_usage']
    start_p=pd.Period(start,freq='M'); horizon=start_p+n_months-1
    periods=periods.copy(); periods['end_month']=pd.to_datetime(periods.end_date,errors='coerce').dt.to_period('M')
    events=periods.loc[periods.end_reason.eq('churn') & periods.end_month.notna()].sort_values('end_month').drop_duplicates('customer_id').set_index('customer_id').end_month.to_dict()
    first=periods.sort_values('start_date').drop_duplicates('customer_id').set_index('customer_id')
    customer_index=customers.set_index('customer_id')
    early=usage.merge(customers[['customer_id','signup_date']],on='customer_id',how='left')
    early['usage_month']=pd.PeriodIndex(early.month,freq='M'); early['signup_period']=pd.PeriodIndex(early.signup_date,freq='M')
    early=early[early.usage_month<=early.signup_period+2].groupby('customer_id').key_actions.mean().to_dict()
    rows=[]
    for cid,c in customer_index.iterrows():
        signup=pd.Period(c.signup_date,freq='M'); event_month=events.get(cid,pd.NaT)
        observed=pd.notna(event_month) and event_month<=horizon
        duration=(event_month.ordinal-signup.ordinal) if observed else (horizon.ordinal-signup.ordinal+1)
        duration=max(1,int(duration))
        p=first.loc[cid]
        rows.append({'customer_id':int(cid),'signup_month':str(signup),'event_month':str(event_month) if observed else None,'duration_months':duration,'event':int(observed),'initial_plan':c.initial_plan,'billing_cycle':p.billing_cycle,'channel':c.acquisition_channel,'company_size':c.company_size,'discount_flag':int(float(p.discount_pct)>.20),'initial_seats':int(p.seats),'early_usage':float(early.get(cid,0.0))})
    return pd.DataFrame(rows)


def encode_covariates(frame):
    cats=['initial_plan','billing_cycle','channel','company_size']
    encoded=pd.get_dummies(frame[cats],drop_first=True,dtype=float)
    encoded['discount_flag']=frame.discount_flag.astype(float).to_numpy()
    encoded['initial_seats']=frame.initial_seats.astype(float).to_numpy()
    encoded['early_usage']=frame.early_usage.astype(float).to_numpy()
    encoded=encoded.loc[:,encoded.nunique()>1]
    return pd.concat([frame[['duration_months','event']].reset_index(drop=True),encoded.reset_index(drop=True)],axis=1)


def fit_survival(tables, config, out_dir='outputs'):
    out=Path(out_dir); (out/'tables').mkdir(parents=True,exist_ok=True); (out/'figures').mkdir(parents=True,exist_ok=True)
    data=build_survival_table(tables,config['start'],int(config['months'])); data.to_csv(out/'tables/survival_customers.csv',index=False)
    overall_km=KaplanMeierFitter().fit(data.duration_months,data.event)
    overall_median=float(overall_km.median_survival_time_); overall_median=overall_median if np.isfinite(overall_median) else np.nan
    summary=[]; logrank=[]
    segment_fields=['initial_plan','billing_cycle','channel','company_size']
    for field in segment_fields:
        km_rows=[]
        for group,g in data.groupby(field,dropna=False):
            km=KaplanMeierFitter(label=str(group)); km.fit(g.duration_months,g.event)
            med=float(km.median_survival_time_); summary.append({'segment_type':field,'segment':group,'customers':len(g),'events':int(g.event.sum()),'median_survival_months':med if np.isfinite(med) else np.nan,'median_defined':bool(np.isfinite(med))})
            timeline=km.survival_function_.reset_index(); timeline.columns=['duration_months','survival']; ci=km.confidence_interval_.reset_index(); timeline['lower_ci']=ci.iloc[:,1].to_numpy(); timeline['upper_ci']=ci.iloc[:,2].to_numpy(); timeline['segment_type']=field; timeline['segment']=group; km_rows.append(timeline)
        pd.concat(km_rows,ignore_index=True).to_csv(out/'tables/km_{}.csv'.format(field),index=False)
        groups=[(label,g) for label,g in data.groupby(field) if len(g)>0]
        for (la,a),(lb,b) in itertools.combinations(groups,2):
            result=logrank_test(a.duration_months,b.duration_months,event_observed_A=a.event,event_observed_B=b.event)
            logrank.append({'segment_type':field,'group_a':la,'group_b':lb,'test':'log-rank','p_value':float(result.p_value),'test_statistic':float(result.test_statistic)})
    log=pd.DataFrame(logrank)
    if len(log):
        order=np.argsort(log.p_value.to_numpy()); adjusted=np.empty(len(log)); running=0.0; m=len(log)
        for rank,index in enumerate(order): running=max(running,min(1.0,(m-rank)*log.p_value.iloc[index])); adjusted[index]=running
        log['p_value_bonferroni']=np.minimum(1,log.p_value*m); log['p_value_holm']=adjusted
        log['multiple_comparison_note']='Holm and Bonferroni adjusted across all group-pair tests'
    log.to_csv(out/'tables/survival_logrank.csv',index=False); pd.DataFrame(summary).to_csv(out/'tables/survival_summary.csv',index=False)
    # Cox training cohorts are earlier signup months; later signup cohorts are held out for concordance.
    unique=sorted(data.signup_month.unique()); cut=unique[max(0,int(len(unique)*.70)-1)]; train=data[data.signup_month<=cut].copy(); test=data[data.signup_month>cut].copy()
    design=encode_covariates(data); train_x=encode_covariates(train); test_x=encode_covariates(test)
    common=[c for c in train_x.columns if c in test_x.columns and c not in ('duration_months','event')]
    cox=CoxPHFitter(penalizer=.03); cox.fit(train_x[['duration_months','event']+common],duration_col='duration_months',event_col='event')
    hazards=cox.summary.reset_index().rename(columns={'covariate':'feature','exp(coef)':'hazard_ratio','exp(coef) lower 95%':'ci_lower','exp(coef) upper 95%':'ci_upper','p':'p_value'})
    hazards=hazards[['feature','hazard_ratio','ci_lower','ci_upper','p_value']].sort_values('hazard_ratio',ascending=False); hazards.to_csv(out/'tables/cox_hazard_ratios.csv',index=False)
    try:
        ph=proportional_hazard_test(cox,train_x[['duration_months','event']+common],time_transform='rank').summary.reset_index().rename(columns={'index':'feature','p':'p_value','test_statistic':'test_statistic'})
        ph['ph_violation_at_0_05']=ph.p_value<.05; ph.to_csv(out/'tables/cox_ph_check.csv',index=False)
    except Exception as exc:
        pd.DataFrame([{'feature':'all_covariates','p_value':np.nan,'ph_violation_at_0_05':np.nan,'note':'PH test unavailable: {}'.format(exc)}]).to_csv(out/'tables/cox_ph_check.csv',index=False)
    concordance=np.nan
    if len(test) and test.event.nunique()>1:
        tx=encode_covariates(test); xx=tx.reindex(columns=['duration_months','event']+common,fill_value=0)
        risk=cox.predict_partial_hazard(xx[common]).to_numpy().ravel(); concordance=float(concordance_index(test.duration_months,-risk,test.event))
    pd.DataFrame([{'train_signup_through':cut,'test_signup_after':test.signup_month.min() if len(test) else None,'train_customers':len(train),'test_customers':len(test),'test_concordance_index':concordance}]).to_csv(out/'tables/survival_concordance.csv',index=False)
    for field in ['initial_plan','channel']:
        fig,ax=plt.subplots(figsize=(8,5))
        for group,g in data.groupby(field): KaplanMeierFitter(label=str(group)).fit(g.duration_months,g.event).plot_survival_function(ax=ax,ci_show=True)
        ax.set(title='Kaplan–Meier survival by {}'.format(field.replace('_',' ')),xlabel='Months since signup',ylabel='Survival probability'); ax.grid(alpha=.2); fig.tight_layout(); fig.savefig(out/'figures/km_by_{}.png'.format(field),dpi=150); plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,5)); top=hazards.reindex(hazards.hazard_ratio.sub(1).abs().sort_values(ascending=False).index).head(12).sort_values('hazard_ratio')
    ax.errorbar(top.hazard_ratio,range(len(top)),xerr=[top.hazard_ratio-top.ci_lower,top.ci_upper-top.hazard_ratio],fmt='o',color='#2878b5',capsize=3); ax.axvline(1,color='black',lw=.8); ax.set_yticks(range(len(top)),top.feature); ax.set(title='Cox proportional hazards ratios',xlabel='Hazard ratio (95% CI)'); fig.tight_layout(); fig.savefig(out/'figures/cox_hazard_ratios.png',dpi=150); plt.close(fig)
    return {'customers':data,'cox':cox,'train_signup_cutoff':cut,'test_concordance':concordance,'median_survival_months':overall_median,'hazards':hazards,'logrank':log,'ph_check':pd.read_csv(out/'tables/cox_ph_check.csv')}
