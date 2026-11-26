from __future__ import annotations
import numpy as np, pandas as pd
from pathlib import Path

def simulate(config, root=Path('.')):
    rng=np.random.default_rng(config['seed']); n=max(12000,int(config['customers']))
    months=pd.period_range(config['start'],periods=config['months'],freq='M')
    channels=['organic','paid_search','outbound','partner','referral']; plans=['basic','pro','enterprise']
    signup=rng.choice(months.to_timestamp(),n)
    cust=pd.DataFrame({'customer_id':np.arange(1,n+1),'signup_date':pd.to_datetime(signup).strftime('%Y-%m-%d'),'acquisition_channel':rng.choice(channels,n,p=[.32,.25,.18,.13,.12]),'industry':rng.choice(['technology','finance','healthcare','retail'],n),'company_size':rng.choice(['smb','mid','enterprise'],n,p=[.68,.25,.07]),'country':rng.choice(['US','GB','CA','IN','AU'],n),'initial_plan':rng.choice(plans,n,p=[.52,.40,.08])})
    periods=[]; usage=[]; payments=[]; pid=0
    for c in cust.itertuples(index=False):
        s=pd.Period(c.signup_date,freq='M'); end=min(months[-1], s+int(rng.integers(2,37)))
        # Active censored for a share; churn end is at least 2 months post-signup.
        churned=bool(end<months[-1] and rng.random()<.58)
        if not churned: end=months[-1]
        plan=c.initial_plan; base={'basic':79,'pro':249,'enterprise':999}[plan]*(1.6 if c.company_size=='enterprise' else 1)
        current=s
        while current<=end:
            length=int(rng.integers(3,10)); nxt=min(end+1,current+length)
            mrr=round(base*rng.uniform(.88,1.08),2); pid+=1
            reason='churn' if (nxt>end and churned) else ('upgrade' if nxt<=end and rng.random()<.25 else None)
            periods.append((pid,c.customer_id,plan,rng.choice(['monthly','annual'],p=[.72,.28]),int(rng.integers(1,16)),mrr,round(float(rng.uniform(0,.2)),3),str(current.start_time.date()),str(nxt.start_time.date()) if nxt<=end else None,reason))
            for mo in pd.period_range(current,min(end,nxt-1),freq='M'):
                failed=int(rng.random()<.025); payments.append((c.customer_id,str(mo),failed,int(reason=='churn' and failed)))
                usage.append((c.customer_id,str(mo),int(max(0,rng.normal(8,3))),float(max(0,rng.normal(60,22)))))
            if nxt>end: break
            current=nxt
            if rng.random()<.25: plan=plans[min(2,plans.index(plan)+1)]; base*=1.5
    pcols=['period_id','customer_id','plan','billing_cycle','seats','mrr','discount_pct','start_date','end_date','end_reason']
    tables={'customers':cust,'subscription_periods':pd.DataFrame(periods,columns=pcols),'monthly_usage':pd.DataFrame(usage,columns=['customer_id','month','active_users','key_actions']),'payments':pd.DataFrame(payments,columns=['customer_id','month','payment_failed','is_involuntary_churn'])}
    spend=[]
    for m in months:
        for ch in channels: spend.append((str(m),ch,float(rng.uniform(5000,18000))))
    tables['marketing_spend']=pd.DataFrame(spend,columns=['month','channel','spend'])
    out=Path(root)/'data/raw'; out.mkdir(parents=True,exist_ok=True)
    for k,v in tables.items(): v.to_csv(out/(k+'.csv'),index=False)
    return tables
