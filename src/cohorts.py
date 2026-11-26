from __future__ import annotations
import pandas as pd

def build_cohorts(results):
    df=results['cohort'].copy(); df['signup_quarter']=pd.PeriodIndex(df.signup_month,freq='M').asfreq('Q').astype(str)
    quarterly=df.groupby(['signup_quarter','months_since_signup'],as_index=False).agg(logo_retention=('logo_retention','mean'),nrr=('nrr','mean'),cohorts=('signup_month','nunique'))
    cm=results['customers'][['customer_id','signup_date','initial_plan','acquisition_channel']].copy(); cm['signup_month']=pd.to_datetime(cm.signup_date).dt.to_period('M').astype(str)
    signup_index=cm.set_index('customer_id').signup_month.map(lambda x:results['months'].get_loc(pd.Period(x,freq='M'))); curves={}
    for field in ['initial_plan','acquisition_channel']:
        records=[]
        for label,grp in cm.groupby(field):
            ids=grp.customer_id.to_numpy(); start_i=signup_index.loc[ids].to_numpy(dtype=int)
            for age in range(len(results['months'])):
                eligible=start_i+age<len(results['months'])
                if not eligible.any(): continue
                pairs=[(results['panel'].loc[cid].iloc[si],results['panel'].loc[cid].iloc[si+age]) for cid,si in zip(ids[eligible],start_i[eligible])]
                base=sum(v[0] for v in pairs); current=sum(v[1] for v in pairs)
                records.append({field:label,'months_since_signup':age,'logo_retention':sum(v[1]>0 for v in pairs)/len(pairs),'nrr':current/base if base else float('nan')})
        curves[field]=pd.DataFrame(records)
    return df,quarterly,curves['initial_plan'],curves['acquisition_channel']

def segment_breakdowns(active, customers, panel, months):
    data=active.merge(customers[['customer_id','acquisition_channel','company_size']],on='customer_id',suffixes=('','_dim'))
    records=[]
    for i,mo in enumerate(months):
        current=data[data.month.eq(str(mo))]
        previous=data[data.month.eq(str(months[i-1]))] if i else data.iloc[0:0]
        current_mrr=panel.iloc[:,i]
        for field in ['plan','acquisition_channel','company_size','billing_cycle']:
            cur=current.groupby(field).agg(mrr=('mrr','sum'),active_customers=('customer_id','nunique'))
            if i:
                prev=previous.copy(); prev['current_mrr']=prev.customer_id.map(current_mrr).fillna(0)
                prior=prev.groupby(field).agg(opening_mrr=('mrr','sum'),ending_mrr=('current_mrr','sum'),opening_logos=('customer_id','nunique'),churned_logos=('current_mrr',lambda v:int((v==0).sum())))
                merged=cur.join(prior,how='outer').fillna(0)
                merged['nrr_monthly']=merged.ending_mrr.div(merged.opening_mrr.where(merged.opening_mrr.ne(0)))
                merged['logo_churn']=merged.churned_logos.div(merged.opening_logos.where(merged.opening_logos.ne(0)))
            else:
                merged=cur.copy(); merged['nrr_monthly']=float('nan'); merged['logo_churn']=float('nan')
            for label,row in merged.iterrows():
                segment_type='channel' if field=='acquisition_channel' else field
                records.append({'month':str(mo),'segment_type':segment_type,'segment':label,'mrr':float(row.get('mrr',0)),'active_customers':int(row.get('active_customers',0)),'nrr_monthly':row.get('nrr_monthly',float('nan')),'logo_churn':row.get('logo_churn',float('nan'))})
    return pd.DataFrame(records)
