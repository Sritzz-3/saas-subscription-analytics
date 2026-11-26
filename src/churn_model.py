from __future__ import annotations
import logging
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss, roc_curve, precision_recall_curve
from sklearn.calibration import calibration_curve
from sklearn.inspection import permutation_importance
from lifelines import CoxPHFitter
from src.survival import build_survival_table, encode_covariates
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE_CATS=['plan','billing_cycle','acquisition_channel','company_size']
BASE_NUMS=['seats','mrr','discount_flag']
EXTRA_NUMS=['tenure_months','cohort_historical_retention','km_hazard','cox_risk_score','usage_trend_3m','payment_failures_3m','recent_expansion_flag','recent_contraction_flag']


def history_asof_features(customer_id, snapshot_month, usage, payments, mrr_history):
    """History-only signals. All input rows after snapshot_month are discarded before aggregation."""
    snap=pd.Period(snapshot_month,freq='M')
    u=usage[(usage.customer_id==customer_id) & (pd.PeriodIndex(usage.month,freq='M')<=snap) & (pd.PeriodIndex(usage.month,freq='M')>=snap-2)].sort_values('month')
    p=payments[(payments.customer_id==customer_id) & (pd.PeriodIndex(payments.month,freq='M')<=snap) & (pd.PeriodIndex(payments.month,freq='M')>=snap-2)]
    vals=u.key_actions.to_numpy(dtype=float); trend=float((vals[-1]-vals[0])/max(1,len(vals)-1)) if len(vals)>1 else 0.0
    mv=mrr_history.loc[:str(snap)] if hasattr(mrr_history,'loc') else pd.Series(dtype=float)
    d=mv.diff().dropna().tail(3)
    return {'usage_trend_3m':trend,'payment_failures_3m':int(p.payment_failed.sum()) if len(p) else 0,'recent_expansion_flag':int((d>0).any()),'recent_contraction_flag':int((d<0).any())}


def _snapshot_splits(config):
    model=config['churn_model']; return {k:pd.Period(model[k],freq='M') for k in ['train_snapshot_end','validation_start','validation_end','test_start','test_end']}


def build_snapshot_panel(tables, analysis, config):
    months=analysis['months']; end_idx=len(months)-1; horizon=int(config['churn_model']['label_horizon_months']); splits=_snapshot_splits(config)
    if splits['train_snapshot_end']>=splits['validation_start'] or splits['validation_start']>splits['validation_end'] or splits['validation_end']>=splits['test_start'] or splits['test_start']>splits['test_end'] or splits['test_end'].ordinal+ horizon>months[-1].ordinal:
        raise AssertionError('Train, validation, and test snapshot ranges must be strictly ordered and labels fully observed')
    idx_of={str(m):i for i,m in enumerate(months)}; signup= tables['customers'].set_index('customer_id'); signup_idx={int(cid):idx_of[str(pd.Period(row.signup_date,freq='M'))] for cid,row in signup.iterrows()}
    # First churn event is used for survival. Labels instead locate the next event after each snapshot, including after reactivation.
    per=tables['subscription_periods'].copy(); per['event_month']=pd.to_datetime(per.end_date,errors='coerce').dt.to_period('M')
    churn_events={}
    for row in per.loc[per.end_reason.eq('churn') & per.event_month.notna(),['customer_id','event_month']].itertuples(index=False):
        churn_events.setdefault(int(row.customer_id),[]).append(idx_of.get(str(row.event_month),len(months)))
    for cid in churn_events: churn_events[cid]=sorted(churn_events[cid])
    usage=tables['monthly_usage']; payments=tables['payments']; matrix=analysis['panel']; cohort=analysis['cohort'].copy()
    cohort['month_idx']=cohort.month.map(idx_of); cohort_cache={}
    for age,g in cohort.groupby('months_since_signup'):
        cohort_cache[int(age)]=g[['month_idx','logo_retention','cohort_customers']].sort_values('month_idx')
    # Select strictly separated snapshot windows and signup groups, so a customer appears in one split only.
    train_end=idx_of[str(splits['train_snapshot_end'])]; val_start=idx_of[str(splits['validation_start'])]; val_end=idx_of[str(splits['validation_end'])]; test_start=idx_of[str(splits['test_start'])]; test_end=idx_of[str(splits['test_end'])]
    usage_groups={int(k):g for k,g in usage.groupby('customer_id')}; pay_groups={int(k):g for k,g in payments.groupby('customer_id')}
    rows=[]
    for r in analysis['active'].itertuples(index=False):
        cid=int(r.customer_id); mi=idx_of[r.month]; si=signup_idx[cid]
        if mi+horizon>end_idx: continue
        if si<=train_end and mi<=train_end: split='train'
        elif val_start<=si<=val_end and val_start<=mi<=val_end: split='validation'
        elif test_start<=si<=test_end and test_start<=mi<=test_end: split='test'
        else: continue
        ev=next((e for e in churn_events.get(cid,[]) if e>mi),None); label=int(ev is not None and ev<=mi+horizon)
        hist=history_asof_features(cid,r.month,usage_groups.get(cid,usage.iloc[0:0]),pay_groups.get(cid,payments.iloc[0:0]),matrix.loc[cid])
        tenure=mi-si+1; age=tenure-1; histco=cohort_cache.get(age,pd.DataFrame(columns=['month_idx','logo_retention','cohort_customers']))
        histco=histco[histco.month_idx<mi]
        retention=float(np.average(histco.logo_retention,weights=histco.cohort_customers)) if len(histco) else 1.0
        customer=signup.loc[cid]
        rows.append({'customer_id':cid,'month':r.month,'snapshot_index':mi,'signup_month':str(pd.Period(customer.signup_date,freq='M')),'split':split,'label':label,'plan':r.plan,'billing_cycle':r.billing_cycle,'acquisition_channel':r.acquisition_channel,'company_size':r.company_size,'seats':int(r.seats),'mrr':float(r.mrr),'discount_flag':int(float(r.discount_pct)>.20),'tenure_months':tenure,'cohort_historical_retention':retention,**hist})
    panel=pd.DataFrame(rows)
    if panel.empty: raise ValueError('No customer-month rows available for churn model split')
    split_order={'train':0,'validation':1,'test':2}
    ranges={name:panel.loc[panel.split.eq(name),'snapshot_index'] for name in split_order}
    if any(not len(v) for v in ranges.values()) or not (ranges['train'].max()<ranges['validation'].min()<ranges['test'].min()): raise AssertionError('Snapshot split order train < validation < test failed')
    owners=panel.groupby('customer_id').split.nunique()
    if (owners>1).any(): raise AssertionError('A customer appears in multiple model splits')
    panel['signup_cohort']=pd.PeriodIndex(panel.signup_month,freq='M').asfreq(config['churn_model'].get('cohort_period','Q')).astype(str)
    return panel


def _truncate_survival(survival, customers, tables, config):
    months=pd.period_range(config['start'],periods=int(config['months']),freq='M'); idx={str(m):i for i,m in enumerate(months)}
    snap_end=idx[str(pd.Period(config['churn_model']['train_snapshot_end'],freq='M'))]
    cutoff=min(len(months)-1,snap_end+int(config['churn_model']['label_horizon_months']))
    sub=survival.copy(); sub['signup_index']=sub.signup_month.map(idx); sub=sub[sub.signup_index<=snap_end].copy()
    event_indices=pd.to_datetime(sub.event_month,errors='coerce').dt.to_period('M').map(lambda p:idx.get(str(p),len(months)) if pd.notna(p) else len(months))
    observed=event_indices<=cutoff
    sub['event']=observed.astype(int); sub['duration_months']=np.where(observed,np.maximum(1,event_indices-sub.signup_index),np.maximum(1,cutoff-sub.signup_index+1))
    return sub,cutoff


def _cox_scores(survival, tables, config, panel):
    from src.survival import build_survival_table
    surv=survival.copy(); tr,cutoff=_truncate_survival(surv,None,tables,config); design=encode_covariates(surv).drop(columns=['duration_months','event']).reset_index(drop=True)
    # Customer table and encoded survival rows have the same customer order.
    ids=surv.customer_id.to_numpy(); design['customer_id']=ids
    train_ids=set(tr.customer_id.astype(int)); tr_design=design[design.customer_id.isin(train_ids)].copy().set_index('customer_id')
    tr_meta=tr.set_index('customer_id'); tr_design['duration_months']=tr_meta.duration_months; tr_design['event']=tr_meta.event
    features=[c for c in tr_design.columns if c not in ('duration_months','event')]
    train_ids_sorted=np.array(sorted(train_ids)); risk={}
    nfold=int(config['churn_model'].get('oof_folds',5))
    if len(train_ids_sorted)<nfold*10: raise ValueError('Too few training customers for requested out-of-fold Cox score')
    for fold in range(nfold):
        held=train_ids_sorted[train_ids_sorted % nfold==fold]; fit_ids=np.setdiff1d(train_ids_sorted,held)
        fit=tr_design.loc[fit_ids].dropna(); val=tr_design.loc[held]
        cph=CoxPHFitter(penalizer=.15); cph.fit(fit,duration_col='duration_months',event_col='event')
        score=cph.predict_partial_hazard(val[features]).to_numpy().ravel()
        risk.update(dict(zip(held.astype(int),score)))
    all_train=tr_design.dropna(); cph=CoxPHFitter(penalizer=.15); cph.fit(all_train,duration_col='duration_months',event_col='event')
    other=design[~design.customer_id.isin(train_ids)].set_index('customer_id'); pred=cph.predict_partial_hazard(other[features]).to_numpy().ravel(); risk.update(dict(zip(other.index.astype(int),pred)))
    panel=panel.copy(); panel['cox_risk_score']=panel.customer_id.map(risk)
    # Segment-specific discrete KM hazards estimated using training-period survival events only.
    hazard={}; global_hazard={}
    for age in range(1,int(tr.duration_months.max())+1):
        at=int((tr.duration_months>=age).sum()); events=int(((tr.duration_months==age)&(tr.event==1)).sum()); global_hazard[age]=events/at if at else 0.0
    for plan,g in tr.groupby('initial_plan'):
        for age in range(1,int(g.duration_months.max())+1):
            at=int((g.duration_months>=age).sum()); events=int(((g.duration_months==age)&(g.event==1)).sum()); hazard[(plan,age)]=events/at if at else global_hazard.get(age,0.0)
    initial_plan=tables['customers'].set_index('customer_id').initial_plan.to_dict()
    panel['km_hazard']=[hazard.get((initial_plan[int(r.customer_id)],int(r.tenure_months)+1),global_hazard.get(int(r.tenure_months)+1,0.0)) for r in panel.itertuples()]
    return panel,cph


def _metric_values(y,prob):
    y=np.asarray(y,dtype=int); prob=np.asarray(prob,dtype=float); out={}
    out['roc_auc']=float(roc_auc_score(y,prob)) if len(np.unique(y))>1 else np.nan
    out['pr_auc']=float(average_precision_score(y,prob)) if len(np.unique(y))>1 else np.nan
    out['brier']=float(brier_score_loss(y,prob)) if len(y) else np.nan
    top=max(1,int(np.ceil(.10*len(y)))); ix=np.argsort(prob)[-top:]; prevalence=float(y.mean()) if len(y) else np.nan
    out['top_decile_lift']=float(y[ix].mean()/prevalence) if prevalence and len(y) else np.nan
    return out


def _transformer(cats,nums,dense=False):
    return ColumnTransformer([('num',Pipeline([('impute',SimpleImputer(strategy='median')),('scale',StandardScaler())]),nums),('cat',OneHotEncoder(handle_unknown='ignore',sparse_output=not dense),cats)])

def _logit(cats,nums,c,seed):
    return Pipeline([('prep',_transformer(cats,nums)),('model',LogisticRegression(C=c,max_iter=800,class_weight='balanced',random_state=seed))])

def _gb(cats,nums,n_estimators,seed):
    return Pipeline([('prep',_transformer(cats,nums,True)),('model',GradientBoostingClassifier(n_estimators=n_estimators,max_depth=2,learning_rate=.05,subsample=.8,random_state=seed))])


def _bootstrap(panel,y,probs,n=200,seed=42):
    rng=np.random.default_rng(seed); customers=panel.customer_id.unique(); row_map={cid:np.flatnonzero(panel.customer_id.to_numpy()==cid) for cid in customers}; sampled={name:[] for name in probs}
    for _ in range(n):
        picked=rng.choice(customers,size=len(customers),replace=True); ix=np.concatenate([row_map[c] for c in picked]); yy=y[ix]
        if len(np.unique(yy))<2: continue
        for name,p in probs.items(): sampled[name].append(_metric_values(yy,p[ix]))
    return {model:{metric:(float(np.nanpercentile([x[metric] for x in vals],2.5)),float(np.nanpercentile([x[metric] for x in vals],97.5))) for metric in next(iter(vals)).keys()} for model,vals in sampled.items() if vals}


def run_churn_model(tables, analysis, survival_result, config, out_dir='outputs'):
    from src.survival import build_survival_table
    out=Path(out_dir); (out/'tables').mkdir(parents=True,exist_ok=True); (out/'figures').mkdir(parents=True,exist_ok=True)
    surv=survival_result['customers']; panel=build_snapshot_panel(tables,analysis,config)
    panel,cox=_cox_scores(surv,tables,config,panel)
    panel.to_csv(out/'tables/churn_risk_panel.csv',index=False)
    train=panel[panel.split.eq('train')].copy(); val=panel[panel.split.eq('validation')].copy(); test=panel[panel.split.eq('test')].copy()
    if train.label.nunique()<2 or val.label.nunique()<2 or test.label.nunique()<2: raise ValueError('Each time split must contain both churn outcomes')
    seed=int(config['churn_model'].get('seed',42)); basecats=BASE_CATS; basenums=BASE_NUMS; impnums=BASE_NUMS+EXTRA_NUMS
    def tune_logit(cats,nums):
        scores=[]
        for c in [.1,1.0,10.0]:
            model=_logit(cats,nums,c,seed); model.fit(train[cats+nums],train.label); prob=model.predict_proba(val[cats+nums])[:,1]; scores.append((roc_auc_score(val.label,prob),c))
        return max(scores)[1]
    c_base=tune_logit(basecats,basenums); c_imp=tune_logit(basecats,impnums)
    gb_scores=[]
    for n_est in [75,150]:
        model=_gb(basecats,impnums,n_est,seed); weights=np.where(train.label.to_numpy()==1,.5/max(1e-9,train.label.mean()),.5/max(1e-9,1-train.label.mean())); model.fit(train[basecats+impnums],train.label,model__sample_weight=weights); prob=model.predict_proba(val[basecats+impnums])[:,1]; gb_scores.append((roc_auc_score(val.label,prob),n_est))
    n_est=max(gb_scores)[1]
    validation_models={'improved_logistic':_logit(basecats,impnums,c_imp,seed),'improved_gradient_boosting':_gb(basecats,impnums,n_est,seed)}
    validation_models['improved_logistic'].fit(train[basecats+impnums],train.label)
    train_weights=np.where(train.label.to_numpy()==1,.5/max(1e-9,train.label.mean()),.5/max(1e-9,1-train.label.mean()))
    validation_models['improved_gradient_boosting'].fit(train[basecats+impnums],train.label,model__sample_weight=train_weights)
    # Once validation selects settings, refit on train+validation. The test block remains untouched until final scoring.
    fit=pd.concat([train,val],ignore_index=True); models={'baseline_logistic':_logit(basecats,basenums,c_base,seed),'improved_logistic':_logit(basecats,impnums,c_imp,seed),'improved_gradient_boosting':_gb(basecats,impnums,n_est,seed)}
    weights=np.where(fit.label.to_numpy()==1,.5/max(1e-9,fit.label.mean()),.5/max(1e-9,1-fit.label.mean()))
    probabilities={}
    for name,model in models.items():
        xcols=basecats+ (basenums if name=='baseline_logistic' else impnums)
        if name=='improved_gradient_boosting': model.fit(fit[xcols],fit.label,model__sample_weight=weights)
        else: model.fit(fit[xcols],fit.label)
        probabilities[name]=model.predict_proba(test[xcols])[:,1]
    test=test.copy()
    for name,prob in probabilities.items(): test[name+'_risk']=prob
    test.to_csv(out/'tables/churn_model_test_predictions.csv',index=False)
    y=test.label.to_numpy(dtype=int); ci=_bootstrap(test,y,probabilities,int(config['churn_model'].get('bootstrap_resamples',200)),seed)
    metric_rows=[]
    for name,prob in probabilities.items():
        vals=_metric_values(y,prob)
        for metric,value in vals.items():
            lo,hi=ci[name][metric]; metric_rows.append({'model':name,'metric':metric,'value':value,'ci_lower':lo,'ci_upper':hi})
    metrics=pd.DataFrame(metric_rows); metrics.to_csv(out/'tables/churn_model_metrics.csv',index=False)
    comparisons=[]
    for model in ['improved_logistic','improved_gradient_boosting']:
        for metric in ['roc_auc','pr_auc','brier','top_decile_lift']:
            b=_metric_values(y,probabilities['baseline_logistic'])[metric]; v=_metric_values(y,probabilities[model])[metric]; positive=(b-v)/abs(b) if metric=='brier' and b else ((v-b)/abs(b) if b else np.nan)
            rng=np.random.default_rng(seed+77); customers=test.customer_id.unique(); row_map={cid:np.flatnonzero(test.customer_id.to_numpy()==cid) for cid in customers}; gain=[]
            for _ in range(int(config['churn_model'].get('bootstrap_resamples',200))):
                pick=rng.choice(customers,size=len(customers),replace=True); ix=np.concatenate([row_map[c] for c in pick]); yy=y[ix]
                if len(np.unique(yy))<2: continue
                vb=_metric_values(yy,probabilities['baseline_logistic'][ix])[metric]; vv=_metric_values(yy,probabilities[model][ix])[metric]
                if np.isfinite(vb) and vb: gain.append((vb-vv)/abs(vb) if metric=='brier' else (vv-vb)/abs(vb))
            comparisons.append({'model':model,'metric':metric,'baseline':b,'model_value':v,'relative_improvement':positive,'improvement_ci_lower':float(np.percentile(gain,2.5)) if gain else np.nan,'improvement_ci_upper':float(np.percentile(gain,97.5)) if gain else np.nan})
    comp=pd.DataFrame(comparisons); comp.to_csv(out/'tables/churn_model_comparison.csv',index=False)
    cohort_rows=[]
    for cohort_name,g in test.groupby('signup_cohort'):
        if g.label.nunique()<2: continue
        result={'signup_cohort':cohort_name,'customers':g.customer_id.nunique(),'rows':len(g)}
        model_probs={name:model.predict_proba(g[basecats+(basenums if name=='baseline_logistic' else impnums)])[:,1] for name,model in models.items()}
        result['baseline_auc']=roc_auc_score(g.label,model_probs['baseline_logistic'])
        for name in ['improved_logistic','improved_gradient_boosting']:
            result[name+'_auc']=roc_auc_score(g.label,model_probs[name]); result[name+'_relative_improvement']=(result[name+'_auc']-result['baseline_auc'])/result['baseline_auc'] if result['baseline_auc'] else np.nan
        cohort_rows.append(result)
    cohorts=pd.DataFrame(cohort_rows); cohorts.to_csv(out/'tables/churn_model_by_cohort.csv',index=False)
    # Validation-only permutation importance for the improved model with the higher validation AUC.
    val_probs={name:model.predict_proba(val[basecats+impnums])[:,1] for name,model in validation_models.items()}
    chosen='improved_logistic' if roc_auc_score(val.label,val_probs['improved_logistic'])>=roc_auc_score(val.label,val_probs['improved_gradient_boosting']) else 'improved_gradient_boosting'
    chosen_model=validation_models[chosen]; xval=val[basecats+impnums]
    perm=permutation_importance(chosen_model,xval,val.label,n_repeats=5,random_state=seed,scoring='roc_auc',n_jobs=1)
    importance=pd.DataFrame({'feature':xval.columns,'importance_mean':perm.importances_mean,'importance_std':perm.importances_std}).sort_values('importance_mean',ascending=False); importance.to_csv(out/'tables/churn_feature_importance.csv',index=False)
    calibration=[]
    for name,prob in probabilities.items():
        frac,mean=calibration_curve(y,prob,n_bins=10,strategy='quantile')
        calibration.extend({'model':name,'mean_predicted':float(a),'observed_rate':float(b)} for a,b in zip(mean,frac))
    pd.DataFrame(calibration).to_csv(out/'tables/churn_calibration.csv',index=False)
    fig,ax=plt.subplots(figsize=(6,6)); ax.plot([0,1],[0,1],'--',color='gray')
    for name,prob in probabilities.items():
        frac,mean=calibration_curve(y,prob,n_bins=10,strategy='quantile'); ax.plot(mean,frac,marker='o',label=name)
    ax.set(title='Churn model calibration on held-out test customers',xlabel='Mean predicted risk',ylabel='Observed churn rate'); ax.legend(frameon=False); fig.tight_layout(); fig.savefig(out/'figures/churn_calibration.png',dpi=150); plt.close(fig)
    fig,ax=plt.subplots(figsize=(6,5))
    for name,prob in probabilities.items():
        fpr,tpr,_=roc_curve(y,prob); ax.plot(fpr,tpr,label='{} ({:.3f})'.format(name,roc_auc_score(y,prob)))
    ax.plot([0,1],[0,1],'--',color='gray'); ax.set(title='Churn model ROC on held-out test customers',xlabel='False positive rate',ylabel='True positive rate'); ax.legend(frameon=False); fig.tight_layout(); fig.savefig(out/'figures/churn_roc.png',dpi=150); plt.close(fig)
    fig,ax=plt.subplots(figsize=(6,5))
    for name,prob in probabilities.items():
        precision,recall,_=precision_recall_curve(y,prob); ax.plot(recall,precision,label='{} (AP {:.3f})'.format(name,average_precision_score(y,prob)))
    ax.set(title='Churn model precision-recall on held-out test customers',xlabel='Recall',ylabel='Precision'); ax.legend(frameon=False); fig.tight_layout(); fig.savefig(out/'figures/churn_precision_recall.png',dpi=150); plt.close(fig)
    fig,ax=plt.subplots(figsize=(7,4)); ax.bar(cohorts.signup_cohort,cohorts.improved_logistic_auc-cohorts.baseline_auc,label='Improved logistic'); ax.bar(cohorts.signup_cohort,cohorts.improved_gradient_boosting_auc-cohorts.baseline_auc,bottom=0,alpha=.6,label='Gradient boosting'); ax.axhline(0,color='black',lw=.8); ax.set(title='Test AUC change by signup cohort',xlabel='Signup cohort',ylabel='AUC improvement'); ax.tick_params(axis='x',rotation=35); ax.legend(frameon=False); fig.tight_layout(); fig.savefig(out/'figures/churn_cohort_auc.png',dpi=150); plt.close(fig)
    averages={name:float(cohorts[name+'_relative_improvement'].mean()) if len(cohorts) else np.nan for name in ['improved_logistic','improved_gradient_boosting']}
    return {'panel':panel,'test':test,'metrics':metrics,'comparison':comp,'cohorts':cohorts,'feature_importance':importance,'cohort_average_improvement':averages,'chosen_improved_model':chosen,'probabilities':probabilities,'models':models}
