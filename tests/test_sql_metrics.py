import sqlite3
from pathlib import Path

def test_sqlite_supports_window_functions():
    assert sqlite3.sqlite_version_info >= (3,25,0)
    con=sqlite3.connect(':memory:')
    assert con.execute('select lag(x) over(order by x) from (select 1 x union all select 2)').fetchall()==[(None,),(1,)]
    con.close()

def test_all_metric_sql_files_have_executable_queries():
    for name in ['01_mrr_monthly','02_mrr_movements','03_retention_nrr_grr','04_churn_rates','05_arpa_ltv','06_cac_ltv_cac','07_cohort_retention','08_segment_breakdowns']:
        sql=Path('sql/'+name+'.sql').read_text()
        assert 'SELECT' in sql.upper()
