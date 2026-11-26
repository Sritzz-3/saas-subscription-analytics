from __future__ import annotations
import numpy as np
import pandas as pd


def build_panel(tables, start='2023-01-01', n_months=36):
    customers=tables['customers']; periods=tables['subscription_periods']; months=pd.period_range(start,periods=n_months,freq='M')
    chunks=[]
    for p in periods.itertuples(index=False):
        a=max(pd.Period(p.start_date,freq='M'),months[0]); b=min((pd.Period(p.end_date,freq='M')-1 if pd.notna(p.end_date) else months[-1]),months[-1])
        if a<=b:
            chunks.append(pd.DataFrame({'customer_id':p.customer_id,'month':months[a.ordinal-months[0].ordinal:b.ordinal-months[0].ordinal+1].astype(str),'mrr':p.mrr,'plan':p.plan,'billing_cycle':p.billing_cycle,'seats':p.seats,'discount_pct':p.discount_pct}))
    active=pd.concat(chunks,ignore_index=True)
    active=active.merge(customers[['customer_id','signup_date','acquisition_channel','company_size','initial_plan']],on='customer_id',how='left')
    return months,active


def calculate(tables, gross_margin=.78, start='2023-01-01', n_months=36):
    months,active=build_panel(tables,start,n_months); customers=tables['customers']; ids=customers.customer_id.to_numpy()
    mrr=active.pivot_table(index='customer_id',columns='month',values='mrr',aggfunc='sum').reindex(index=ids,columns=months.astype(str),fill_value=0).fillna(0)
    is_active=mrr.gt(0); rows=[]; movement=[]; cohort=[]
    for i,m in enumerate(months):
        cur=mrr.iloc[:,i]; prev=mrr.iloc[:,i-1] if i else pd.Series(0,index=ids,dtype=float); a=cur.gt(0); pa=prev.gt(0)
        first_seen=is_active.iloc[:,:i].any(axis=1) if i else pd.Series(False,index=ids)
        new=a & ~pa & ~first_seen; react=a & ~pa & first_seen; lost=pa & ~a; both=pa & a
        exp=float((cur[ both]-prev[both]).clip(lower=0).sum()); con=float((prev[both]-cur[both]).clip(lower=0).sum())
        opening=float(prev.sum()); closing=float(cur.sum()); new_mrr=float(cur[new].sum()); react_mrr=float(cur[react].sum()); churn_mrr=float(prev[lost].sum())
        bridge=opening+new_mrr+exp+react_mrr-con-churn_mrr
        movement.append({'month':str(m),'opening_mrr':opening,'new_mrr':new_mrr,'expansion_mrr':exp,'reactivation_mrr':react_mrr,'contraction_mrr':con,'churned_mrr':churn_mrr,'closing_mrr':closing,'bridge_difference':bridge-closing,'new_logos':int(new.sum()),'reactivated_logos':int(react.sum()),'churned_logos':int(lost.sum()),'opening_logos':int(pa.sum())})
        arpa=closing/int(a.sum()) if a.sum() else 0
        monthly_nrr=float(cur[pa].sum()/opening) if opening else np.nan
        lost_base=float((prev[pa]-cur[pa]).clip(lower=0).sum())
        monthly_grr=max(0.0,(opening-lost_base)/opening) if opening else np.nan
        revenue_churn=churn_mrr/opening if opening else np.nan
        logo_churn=float(lost.sum()/pa.sum()) if pa.sum() else np.nan
        rows.append({'month':str(m),'mrr':closing,'arr':closing*12,'active_customers':int(a.sum()),'arpa':arpa,'logo_churn':logo_churn,'logo_churn_annualized':1-(1-logo_churn)**12 if np.isfinite(logo_churn) else np.nan,'revenue_churn':revenue_churn,'revenue_churn_annualized':1-(1-revenue_churn)**12 if np.isfinite(revenue_churn) else np.nan,'nrr_monthly':monthly_nrr,'grr_monthly':monthly_grr,'ltv':arpa*gross_margin/revenue_churn if revenue_churn and revenue_churn>0 else np.nan})
        # Fixed opening cohort from exactly 12 months earlier, measured at current month.
        k=i-12
        if k>=0:
            base=mrr.iloc[:,k]; base_active=base.gt(0); current=cur.reindex(base.index).fillna(0)
            bsum=float(base[base_active].sum()); nrr=float(current[base_active].sum()/bsum) if bsum else np.nan
            gross_loss=float((base[base_active]-current[base_active]).clip(lower=0).sum())
            grr=max(0,(bsum-gross_loss)/bsum) if bsum else np.nan
        else: nrr=grr=np.nan
        rows[-1]['nrr_t12']=nrr; rows[-1]['grr_t12']=grr
    monthly=pd.DataFrame(rows); movements=pd.DataFrame(movement)
    # Monthly logo and revenue retention by signup cohort.
    cohort_rows=[]
    cust_start=pd.to_datetime(customers.signup_date).dt.to_period('M').astype(str).set_axis(customers.customer_id)
    for cohort_month,group_ids in cust_start.groupby(cust_start).groups.items():
        ids0=np.asarray(list(group_ids),dtype=int); signup_idx=months.get_loc(pd.Period(cohort_month,freq='M')); base=mrr.loc[ids0].iloc[:,0] if False else None
        # Initial cohort revenue is first-month recognized MRR; accounts that do not survive are zero in later months.
        cm=mrr.loc[ids0]
        for j in range(signup_idx,len(months)):
            age=j-signup_idx; initial=cm.iloc[:,signup_idx].sum(); current=cm.iloc[:,j].sum()
            cohort_rows.append({'signup_month':cohort_month,'month':str(months[j]),'months_since_signup':age,'cohort_customers':len(ids0),'active_customers':int(cm.iloc[:,j].gt(0).sum()),'logo_retention':float(cm.iloc[:,j].gt(0).sum()/len(ids0)),'nrr':float(current/initial) if initial else np.nan})
    cohort_df=pd.DataFrame(cohort_rows)
    # CAC by acquisition channel/month; LTV by channel uses segment revenue churn.
    acquisitions=customers.copy(); acquisitions['month']=pd.to_datetime(acquisitions.signup_date).dt.to_period('M').astype(str)
    acq=acquisitions.groupby(['month','acquisition_channel']).size().rename('new_customers').reset_index()
    cac=tables['marketing_spend'].merge(acq,left_on=['month','channel'],right_on=['month','acquisition_channel'],how='left'); cac['new_customers']=cac.new_customers.fillna(0).astype(int); cac['cac']=np.where(cac.new_customers>0,cac.spend/cac.new_customers,np.nan)
    merged=active.merge(tables['customers'][['customer_id','acquisition_channel']],on='customer_id',suffixes=('','_customer'))
    channel_rows=[]
    channel_matrix={}
    for ch,g in merged.groupby('acquisition_channel'):
        channel_matrix[ch]=g.pivot_table(index='customer_id',columns='month',values='mrr',aggfunc='sum').reindex(columns=months.astype(str),fill_value=0).fillna(0)
        cm=channel_matrix[ch]; prev=cm.shift(axis=1).fillna(0); opened=prev.sum(axis=0); lost=((prev>0)&(cm==0))*prev
        rev=lost.sum(axis=0).div(opened.replace(0,np.nan)); rc=float(rev.replace([np.inf,-np.inf],np.nan).mean())
        ar=float(cm.where(cm>0).stack().mean()) if (cm>0).any().any() else 0.0; ltv=ar*gross_margin/rc if rc and np.isfinite(rc) else np.nan
        latest_cac=cac.loc[cac.channel.eq(ch),'cac'].dropna().tail(12).mean(); channel_rows.append({'channel':ch,'arpa':ar,'monthly_revenue_churn':rc,'ltv':ltv,'cac':latest_cac,'ltv_cac':ltv/latest_cac if latest_cac and np.isfinite(ltv) else np.nan,'cac_payback_months':latest_cac/(ar*gross_margin) if ar else np.nan})
    channel_metrics=pd.DataFrame(channel_rows)
    # Empirical cohort LTV for fully observed 12/24 month windows.
    emp=[]
    for cohort_month,g in cohort_df.groupby('signup_month'):
        signup_i=months.get_loc(pd.Period(cohort_month,freq='M')); accounts=customers.loc[pd.to_datetime(customers.signup_date).dt.to_period('M').astype(str).eq(cohort_month),'customer_id'].to_numpy(); cohort_mrr=mrr.loc[accounts]
        for horizon in (12,24):
            if signup_i+horizon>=len(months): continue
            total=cohort_mrr.iloc[:,signup_i:signup_i+horizon].to_numpy().sum()*gross_margin/len(accounts)
            emp.append({'signup_month':cohort_month,'horizon_months':horizon,'gross_margin_ltv':float(total),'customers':len(accounts)})
    empirical=pd.DataFrame(emp)
    return {'monthly':monthly,'movements':movements,'cohort':cohort_df,'cac':cac,'channel':channel_metrics,'empirical_ltv':empirical,'active':active,'panel':mrr,'months':months,'customers':customers}
