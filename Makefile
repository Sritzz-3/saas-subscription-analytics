.PHONY: setup run test verify all
setup:
	python3.11 -m venv .venv
	. .venv/bin/activate && pip install -r requirements.txt
run:
	. .venv/bin/activate && MPLBACKEND=Agg python -m src.run_pipeline
test:
	. .venv/bin/activate && MPLBACKEND=Agg pytest -q
verify: run test
	@.venv/bin/python -c "from pathlib import Path; files=['outputs/results.json','outputs/tables/reconciliation.csv','outputs/tables/diagnosis.txt','outputs/tables/cohort_retention_monthly.csv','outputs/tables/cohort_retention_quarterly.csv','outputs/tables/logo_retention_matrix.csv','outputs/tables/nrr_matrix.csv','outputs/tables/segment_breakdowns.csv','outputs/tables/ltv_cac_by_channel.csv','outputs/tables/survival_customers.csv','outputs/tables/survival_summary.csv','outputs/tables/survival_logrank.csv','outputs/tables/cox_hazard_ratios.csv','outputs/tables/cox_ph_check.csv','outputs/tables/churn_model_metrics.csv','outputs/tables/churn_model_comparison.csv','outputs/tables/churn_model_by_cohort.csv','outputs/tables/churn_feature_importance.csv','outputs/figures/km_by_initial_plan.png','outputs/figures/churn_roc.png','outputs/figures/mrr_trend.png','outputs/figures/cohort_logo_heatmap.png','dashboard/index.html','powerbi/measures.dax','powerbi/BUILD_GUIDE.md','README.md']; missing=[p for p in files if not Path(p).is_file()]; assert not missing, missing; text=Path('README.md').read_text(); bad=['{{','}}','TODO','TBD','p=0',chr(123)+chr(39)]; assert not any(x in text for x in bad), [x for x in bad if x in text]; assert all(p.stat().st_size<=5*1024*1024 for p in Path('powerbi/data').glob('*.csv'))"
all: verify
