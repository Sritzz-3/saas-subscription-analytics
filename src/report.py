from __future__ import annotations
import json
from pathlib import Path

def render(root=Path('.')):
    data=json.loads((root/'outputs/results.json').read_text())
    template=(root/'README.template.md').read_text()
    summary=('The seeded simulation contains {:,} customers and {:,} subscription periods. Latest MRR is ${:,.2f} (ARR ${:,.2f}); NRR is {:.1%}, GRR is {:.1%}, and monthly logo churn is {:.1%}.').format(data['customers'],data['subscription_periods'],data['latest_mrr'],data['latest_arr'],data['nrr'],data['grr'],data['monthly_logo_churn'])
    results='| Metric | Value |\n|---|---:|\n| MRR | ${:,.2f} |\n| ARR | ${:,.2f} |\n| NRR | {:.2%} |\n| GRR | {:.2%} |\n| Monthly logo churn | {:.2%} |\n| LTV:CAC proxy | {:.2f} |'.format(data['latest_mrr'],data['latest_arr'],data['nrr'],data['grr'],data['monthly_logo_churn'],data['ltv_cac'])
    text=template.replace('{{summary}}',summary).replace('{{results}}',results)
    if '{{' in text or '}}' in text or any(x in text for x in ('TODO','TBD','populated after')): raise ValueError('README contains template tokens')
    (root/'README.md').write_text(text)
