from __future__ import annotations
import sqlite3
from pathlib import Path
import pandas as pd

def load_tables(tables, config, db_path='data/warehouse/saas.db'):
    if sqlite3.sqlite_version_info < (3,25,0): raise RuntimeError('SQLite >= 3.25 is required for window functions')
    path=Path(db_path); path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists(): path.unlink()
    con=sqlite3.connect(path)
    for name,df in tables.items(): df.to_sql(name,con,index=False,if_exists='replace')
    months=pd.period_range(config['start'],periods=int(config['months']),freq='M')
    pd.DataFrame({'month':months.astype(str),'month_start':[str(m.start_time.date()) for m in months],'month_index':range(len(months))}).to_sql('calendar',con,index=False,if_exists='replace')
    con.execute('CREATE TABLE assumptions(key TEXT PRIMARY KEY,value REAL NOT NULL)'); con.execute('INSERT INTO assumptions VALUES (?,?)',('gross_margin',float(config['gross_margin'])))
    con.executescript(Path('sql/00_schema.sql').read_text()); con.commit()
    con.executescript('CREATE UNIQUE INDEX idx_customers_pk ON customers(customer_id); CREATE UNIQUE INDEX idx_subscription_periods_pk ON subscription_periods(period_id); CREATE UNIQUE INDEX idx_monthly_usage_pk ON monthly_usage(customer_id,month); CREATE UNIQUE INDEX idx_payments_pk ON payments(customer_id,month); CREATE UNIQUE INDEX idx_marketing_spend_pk ON marketing_spend(month,channel); CREATE UNIQUE INDEX idx_calendar_pk ON calendar(month);')
    outputs={}
    for i in range(1,9):
        name=Path('sql')/('{:02d}_'.format(i)+['','mrr_monthly','mrr_movements','retention_nrr_grr','churn_rates','arpa_ltv','cac_ltv_cac','cohort_retention','segment_breakdowns'][i]+'.sql')
        df=pd.read_sql_query(name.read_text(),con); df.to_csv(Path('outputs/tables')/(name.stem+'.csv'),index=False); outputs[name.stem]=df
    con.close(); return outputs
