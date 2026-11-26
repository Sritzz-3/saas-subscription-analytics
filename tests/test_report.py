import json
from pathlib import Path

def test_generated_readme_matches_results_and_has_no_template_tokens():
    results=json.loads(Path('outputs/results.json').read_text()); readme=Path('README.md').read_text()
    assert '${:,.2f}'.format(results['latest_mrr']) in readme
    assert '{:.2%}'.format(results['latest_nrr']) in readme
    assert '{:.2%}'.format(results['monthly_logo_churn']) in readme
    for token in ['{{','}}','TODO','TBD','p=0',"{'"]:
        assert token not in readme
    assert 'LTV:CAC proxy' not in readme
    assert 'Survival analysis' in readme
    assert 'Churn prediction' in readme
    assert 'no churn prediction or survival model' not in readme.lower()
    assert 'bootstrap' in readme.lower()
