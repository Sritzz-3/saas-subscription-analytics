from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd

CHANNELS=['organic','paid_search','outbound','partner','referral']
PLANS=['basic','pro','enterprise']
BASE={'basic':79.0,'pro':249.0,'enterprise':999.0}

def simulate(config, root=Path('.')):
    rng=np.random.default_rng(int(config['seed'])); n=max(12000,int(config['customers']))
    months=pd.period_range(config['start'],periods=int(config['months']),freq='M'); last=months[-1]
    sim=config['simulation']; haz=sim['monthly_logo_hazard']
    growth=np.arange(1,len(months)+1,dtype=float); growth*=1+.12*np.sin(np.arange(len(months))*2*np.pi/12); growth/=growth.sum()
    signup_idx=rng.choice(len(months),n,p=growth); sizes=rng.choice(['smb','mid','enterprise'],n,p=[.68,.25,.07])
    channel_mix=np.array([.32,.25,.18,.13,.12]); channels=[]
    for idx in signup_idx:
        p=channel_mix.copy(); p[0]*=1+.45*idx/max(1,len(months)-1); p[1]*=1-.2*idx/max(1,len(months)-1); p/=p.sum(); channels.append(rng.choice(CHANNELS,p=p))
    plans=[rng.choice(PLANS,p=[.56,.37,.07] if z=='smb' else ([.35,.52,.13] if z=='mid' else [.12,.43,.45])) for z in sizes]
    cust=pd.DataFrame({'customer_id':np.arange(1,n+1),'signup_date':[str(months[i].start_time.date()) for i in signup_idx], 'acquisition_channel':channels,'industry':rng.choice(['technology','finance','healthcare','retail'],n),'company_size':sizes,'country':rng.choice(['US','GB','CA','IN','AU'],n),'initial_plan':plans})
    changes=[]; use=[]; pay=[]; pid=0; price_m=pd.Period(sim['price_increase_month'],freq='M')
    for row in cust.itertuples(index=False):
        si=int(signup_idx[row.customer_id-1]); plan=PLANS.index(row.initial_plan); annual=bool(rng.random()<(.34 if row.company_size=='enterprise' else .24)); seats=int(rng.choice([1,2,5,10,20],p=[.25,.2,.28,.17,.1])); disc=float(rng.beta(2,10)); mrr=BASE[row.initial_plan]*(1.45 if row.company_size=='enterprise' else 1)*(1-disc)
        reactivated=False; tenure=0; j=si
        while j<len(months):
            tenure+=1; m=months[j]
            if m==price_m and rng.random()<float(sim['price_increase_fraction']): mrr*=1+float(sim['price_increase_pct'])
            if tenure>1 and rng.random()<float(sim['plan_change_hazard']):
                if rng.random()<.62 and plan<2: plan+=1; mrr*=1.38
                elif seats>1: seats=max(1,int(seats*.75)); mrr*=.82
            score=max(0,float(rng.normal(64-1.25*tenure,16))); failed=int(rng.random()<.027)
            rate={'smb':haz['smb_monthly'],'mid':haz['mid_monthly'],'enterprise':haz['enterprise_monthly']}[row.company_size]
            early=float(haz['early_tenure_multiplier']); decay=float(haz['tenure_decay_months']); floor=float(haz['tenure_floor_multiplier'])
            probability=rate*(floor+(early-floor)*np.exp(-(tenure-1)/decay))*(float(haz['annual_multiplier']) if annual else 1)
            probability*=1.25 if disc>.25 else 1; probability*=1.25 if failed else 1; probability*=1.2 if score<22 else .9 if score>72 else 1
            use.append((row.customer_id,str(m),max(0,int(rng.normal(seats*.75,1.3))),round(score,2)))
            pay.append((row.customer_id,str(m),failed,0))
            changes.append((row.customer_id,str(m),PLANS[plan],'annual' if annual else 'monthly',seats,round(mrr,2),disc))
            churn=(j<len(months)-1 and tenure>=2 and rng.random()<min(.25,probability))
            if churn:
                pay[-1]=(row.customer_id,str(m),failed,int(failed)); j+=1
                if reactivated or j+1>=len(months) or rng.random()>float(sim['reactivation_probability']): break
                j+=1; reactivated=True; plan=PLANS.index(row.initial_plan); mrr=BASE[row.initial_plan]*(1.45 if row.company_size=='enterprise' else 1)*(1-disc); tenure=0
            else: j+=1
    monthly=pd.DataFrame(changes,columns=['customer_id','month','plan','billing_cycle','seats','mrr','discount_pct'])
    property_cols=['plan','billing_cycle','seats','mrr','discount_pct']
    changed=pd.concat([(monthly[c]!=monthly.groupby('customer_id')[c].shift()).fillna(True) for c in property_cols],axis=1).any(axis=1)
    monthly['_month_ord']=pd.PeriodIndex(monthly.month,freq='M').astype('int64')
    prior_ord=monthly.groupby('customer_id')['_month_ord'].shift()
    new_spell=prior_ord.notna() & (monthly['_month_ord']-prior_ord>1)
    monthly['period_group']=(changed|new_spell).groupby(monthly.customer_id).cumsum()
    periods=[]
    for (cid,gid),g in monthly.groupby(['customer_id','period_group'],sort=False):
        st=pd.Period(g.month.iloc[0],freq='M'); en=pd.Period(g.month.iloc[-1],freq='M'); end_date=None; reason=None
        if en<last:
            end_date=str((en+1).start_time.date()); reason='churn' if en+1 not in set(pd.Period(x,freq='M') for x in monthly.loc[monthly.customer_id.eq(cid),'month']) else 'upgrade'
        pid+=1; periods.append((pid,int(cid),g.plan.iloc[-1],g.billing_cycle.iloc[-1],int(g.seats.iloc[-1]),float(g.mrr.iloc[-1]),float(g.discount_pct.iloc[-1]),str(st.start_time.date()),end_date,reason))
    periods=pd.DataFrame(periods,columns=['period_id','customer_id','plan','billing_cycle','seats','mrr','discount_pct','start_date','end_date','end_reason'])
    # Last active month is right-censored; churn starts the following month (exclusive end boundary).
    usage=pd.DataFrame(use,columns=['customer_id','month','active_users','key_actions']); payments=pd.DataFrame(pay,columns=['customer_id','month','payment_failed','is_involuntary_churn'])
    # Correct event reasons for any spell gap (reactivation) and merge non-churn property changes.
    spent=[]
    for j,m in enumerate(months):
        for ch in CHANNELS: spent.append((str(m),ch,float((7500+9500*(1+j/len(months)))*rng.uniform(.75,1.25))))
    tables={'customers':cust,'subscription_periods':periods,'monthly_usage':usage,'payments':payments,'marketing_spend':pd.DataFrame(spent,columns=['month','channel','spend'])}
    raw=Path(root)/'data/raw'; raw.mkdir(parents=True,exist_ok=True)
    for name,df in tables.items(): df.to_csv(raw/(name+'.csv'),index=False)
    return tables
