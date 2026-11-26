import numpy as np
import pandas as pd
from src.metrics_pandas import calculate

def tiny_tables():
    customers=pd.DataFrame([
      (1,'2023-01-01','organic','smb','basic'),
      (2,'2023-01-01','paid_search','mid','pro'),
      (3,'2023-02-01','organic','smb','basic')],columns=['customer_id','signup_date','acquisition_channel','company_size','initial_plan'])
    periods=pd.DataFrame([
      (1,1,'basic','monthly',1,100.,0.,'2023-01-01','2023-02-01','upgrade'),
      (2,1,'pro','monthly',1,120.,0.,'2023-02-01',None,None),
      (3,2,'pro','monthly',1,200.,0.,'2023-01-01','2023-02-01','churn'),
      (4,3,'basic','monthly',1,50.,0.,'2023-02-01',None,None)],columns=['period_id','customer_id','plan','billing_cycle','seats','mrr','discount_pct','start_date','end_date','end_reason'])
    spend=pd.DataFrame([(m,c,100.) for m in ['2023-01','2023-02'] for c in ['organic','paid_search']],columns=['month','channel','spend'])
    return {'customers':customers,'subscription_periods':periods,'marketing_spend':spend}

def test_hand_computed_three_customer_bridge_and_churn():
    r=calculate(tiny_tables(),gross_margin=.8,start='2023-01-01',n_months=2)
    jan,feb=r['movements'].iloc[0],r['movements'].iloc[1]
    assert jan.closing_mrr==300
    assert feb.opening_mrr==300
    assert feb.new_mrr==50
    assert feb.expansion_mrr==20
    assert feb.churned_mrr==200
    assert feb.closing_mrr==170
    assert np.isclose(feb.opening_mrr+feb.new_mrr+feb.expansion_mrr+feb.reactivation_mrr-feb.contraction_mrr-feb.churned_mrr,feb.closing_mrr)
    assert np.isclose(r['monthly'].iloc[1].logo_churn,.5)
    assert np.isclose(r['monthly'].iloc[1].revenue_churn,2/3)

def test_generated_months_satisfy_bridge_and_reconcile():
    movement=pd.read_csv('outputs/tables/mrr_movements_pandas.csv')
    closing=movement.opening_mrr+movement.new_mrr+movement.expansion_mrr+movement.reactivation_mrr-movement.contraction_mrr-movement.churned_mrr
    assert np.allclose(closing,movement.closing_mrr,rtol=1e-10,atol=1e-6)
    compare=pd.read_csv('outputs/tables/reconciliation.csv')
    assert compare.max_relative_difference.max() <= 1e-6
