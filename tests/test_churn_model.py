import numpy as np
import pandas as pd
from src.churn_model import history_asof_features, _metric_values

def test_features_are_unchanged_when_future_rows_are_removed():
    usage=pd.DataFrame({'customer_id':[1,1,1,1],'month':['2024-01','2024-02','2024-03','2024-04'],'key_actions':[2.,4.,6.,999.]})
    payments=pd.DataFrame({'customer_id':[1,1,1,1],'month':['2024-01','2024-02','2024-03','2024-04'],'payment_failed':[0,1,0,1]})
    mrr=pd.Series([10.,20.,30.,999.],index=['2024-01','2024-02','2024-03','2024-04'])
    full=history_asof_features(1,'2024-03',usage,payments,mrr)
    trimmed=history_asof_features(1,'2024-03',usage.iloc[:3],payments.iloc[:3],mrr.iloc[:3])
    assert full==trimmed

def test_model_metrics_known_values():
    m=_metric_values([0,0,1,1],[.1,.2,.8,.9])
    assert np.isclose(m['roc_auc'],1.0)
    assert np.isclose(m['pr_auc'],1.0)
    assert np.isclose(m['brier'],.025)
    assert np.isclose(m['top_decile_lift'],2.0)

def test_time_split_order_and_customer_grouping():
    panel=pd.read_csv('outputs/tables/churn_risk_panel.csv')
    dates={k:pd.to_datetime(g.month).max() for k,g in panel.groupby('split')}
    starts={k:pd.to_datetime(g.month).min() for k,g in panel.groupby('split')}
    assert dates['train'] < starts['validation'] < starts['test']
    assert panel.groupby('customer_id').split.nunique().max()==1
