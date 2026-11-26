import pandas as pd
from pathlib import Path
from src.metrics_pandas import calculate
from tests.test_reconcile import tiny_tables

def test_cohort_matrix_has_signup_month_and_age():
    r=calculate(tiny_tables(),.8,'2023-01-01',2)
    assert set(['signup_month','month','months_since_signup','logo_retention','nrr']).issubset(r['cohort'].columns)
    assert r['cohort'].query("signup_month == '2023-01'").iloc[0].logo_retention==1

def test_survival_outputs_include_censoring_and_checks():
    s=pd.read_csv('outputs/tables/survival_customers.csv')
    assert {'duration_months','event','event_month'}.issubset(s.columns)
    assert s.event.isin([0,1]).all()
    assert s.loc[s.event.eq(0),'event_month'].isna().all()
    assert s.duration_months.gt(0).all()
    assert pd.read_csv('outputs/tables/cox_hazard_ratios.csv').shape[0]>0
    assert Path('outputs/figures/km_by_initial_plan.png').exists()

def test_survival_uses_first_churn_and_censors_horizon():
    from src.survival import build_survival_table
    customers=pd.DataFrame([(1,'2023-01-01','organic','smb','basic'),(2,'2023-01-01','paid_search','mid','pro')],columns=['customer_id','signup_date','acquisition_channel','company_size','initial_plan'])
    periods=pd.DataFrame([(1,1,'basic','monthly',1,100.,0.,'2023-01-01','2023-02-01','churn'),(2,1,'basic','monthly',1,100.,0.,'2023-03-01','2023-04-01','churn'),(3,2,'pro','annual',2,200.,0.,'2023-01-01',None,None)],columns=['period_id','customer_id','plan','billing_cycle','seats','mrr','discount_pct','start_date','end_date','end_reason'])
    usage=pd.DataFrame(columns=['customer_id','month','active_users','key_actions'])
    result=build_survival_table({'customers':customers,'subscription_periods':periods,'monthly_usage':usage},'2023-01-01',4).set_index('customer_id')
    assert result.loc[1,'event']==1 and result.loc[1,'event_month']=='2023-02'
    assert result.loc[1,'duration_months']==1
    assert result.loc[2,'event']==0 and pd.isna(result.loc[2,'event_month'])
    assert result.loc[2,'duration_months']==4
