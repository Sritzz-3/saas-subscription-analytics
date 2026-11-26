import yaml
from src.simulator import simulate

def test_counts_dates_and_nonoverlap(tmp_path):
    data=simulate(yaml.safe_load(open('config.yaml')),tmp_path)
    customers,periods=data['customers'],data['subscription_periods']
    assert len(customers)>=12000 and len(periods)>=20000
    assert (periods.mrr>0).all()
    assert (periods.loc[periods.end_reason.eq('churn'),'end_date'].notna()).all()
    for _,g in periods.sort_values('start_date').groupby('customer_id'):
        starts=list(g.start_date); ends=list(g.end_date)
        for i in range(len(g)-1): assert ends[i] is not None and ends[i] <= starts[i+1]
