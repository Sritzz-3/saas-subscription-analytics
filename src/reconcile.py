from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd


def _compare(dataset, sql_df, pandas_df, keys, columns, rows):
    merged=sql_df.merge(pandas_df,on=keys,suffixes=('_sql','_pandas'),how='outer',indicator=True)
    if (merged._merge!='both').any(): raise AssertionError('{} key mismatch: {}'.format(dataset,int((merged._merge!='both').sum())))
    for col in columns:
        a=pd.to_numeric(merged[col+'_sql'],errors='coerce').to_numpy(dtype=float); b=pd.to_numeric(merged[col+'_pandas'],errors='coerce').to_numpy(dtype=float)
        valid=np.isfinite(a)|np.isfinite(b); a=np.nan_to_num(a,nan=0); b=np.nan_to_num(b,nan=0); dif=np.abs(a-b)
        rel=dif/np.maximum(np.abs(a),1e-12)
        rows.append({'dataset':dataset,'grain':','.join(keys),'metric':col,'max_absolute_difference':float(dif[valid].max()) if valid.any() else 0.0,'max_relative_difference':float(rel[valid].max()) if valid.any() else 0.0})

def reconcile(sql, pandas_results, output='outputs/tables/reconciliation.csv', tolerance=1e-6):
    rows=[]; pm=pandas_results['monthly'];
    _compare('mrr_monthly',sql['01_mrr_monthly'],pm,['month'],['mrr','arr','active_customers','arpa'],rows)
    _compare('mrr_movements',sql['02_mrr_movements'],pandas_results['movements'],['month'],['opening_mrr','new_mrr','expansion_mrr','reactivation_mrr','contraction_mrr','churned_mrr','closing_mrr'],rows)
    _compare('retention',sql['03_retention_nrr_grr'],pm,['month'],['nrr_monthly','grr_monthly','nrr_t12','grr_t12'],rows)
    _compare('churn',sql['04_churn_rates'],pm,['month'],['logo_churn','revenue_churn','logo_churn_annualized','revenue_churn_annualized'],rows)
    _compare('ltv',sql['05_arpa_ltv'],pm,['month'],['arpa','ltv'],rows)
    _compare('cohort',sql['07_cohort_retention'],pandas_results['cohort'],['signup_month','month','months_since_signup'],['cohort_customers','active_customers','logo_retention','nrr'],rows)
    _compare('cac',sql['06_cac_ltv_cac'],pandas_results['cac'],['month','channel'],['spend','new_customers','cac'],rows)
    seg=pandas_results['segments']; seg=seg[seg.month.eq(seg.month.max())]
    _compare('segment_mrr',sql['08_segment_breakdowns'],seg,['segment_type','segment'],['active_customers','mrr','nrr_monthly','logo_churn'],rows)
    report=pd.DataFrame(rows); Path(output).parent.mkdir(parents=True,exist_ok=True); report.to_csv(output,index=False)
    max_abs=float(report.max_absolute_difference.max()) if len(report) else 0.0; max_rel=float(report.max_relative_difference.max()) if len(report) else 0.0
    if max_rel>tolerance: raise AssertionError('SQL/Pandas reconciliation relative difference {:.3g} exceeds {:.3g}'.format(max_rel,tolerance))
    return max_abs,max_rel,report
