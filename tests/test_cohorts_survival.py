import pandas as pd
from src.metrics_pandas import calculate
from tests.test_reconcile import tiny_tables

def test_cohort_matrix_has_signup_month_and_age():
    r=calculate(tiny_tables(),.8,'2023-01-01',2)
    assert set(['signup_month','month','months_since_signup','logo_retention','nrr']).issubset(r['cohort'].columns)
    assert r['cohort'].query("signup_month == '2023-01'").iloc[0].logo_retention==1
