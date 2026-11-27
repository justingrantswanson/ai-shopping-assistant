"""Bounded live checks after enriching existing fictional sleeve descriptions."""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from navigator.config import Config
from navigator.pipeline import Pipeline
from navigator.retrieval import Retrieval
from navigator.quality_review import acceptance_checks


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--with-llm',action='store_true')
    args=parser.parse_args()
    if not args.with_llm: parser.error('--with-llm explicitly permits paid API calls')
    cfg=Config()
    if not cfg.api_key_configured: parser.error('Configure OPENAI_API_KEY privately')
    pipeline=Pipeline(Retrieval(cfg).prepare(),cfg)
    sleeve=next(c for c in json.loads((cfg.root/'evaluation/acceptance_cases.json').read_text()) if c['case_id']=='required-long-sleeves')
    cases=[sleeve,
        dict(case_id='long-sleeve-garments',query='Show me garments with long sleeves. Long sleeves are required.',mode='products',expected_route='products',expected_status='results',expected_products=True,required_product_phrase='long sleeves'),
        dict(case_id='unrecorded-sleeve-measurement',query='Find a shirt with a confirmed sleeve measurement of 34 inches. Exactly 34 inches is required.',mode='products',expected_route='products',expected_status='no_matches',expected_products=False),
        dict(case_id='long-sleeves-budget-size',query='Find long-sleeve shirts under $80 in size M',mode='products',expected_route='products',expected_status='results',expected_products=True,expected_category='shirts',required_product_phrase='long sleeves',filters={'category':'shirts','size':'M','max_price':79.99}),
    ]
    report={'created_at':datetime.now(timezone.utc).isoformat(),
        'code_commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
        'scope':'Four targeted live functional cases after authored fictional catalog enrichment; not human relevance scores or a latency benchmark.',
        'previous_case_12_run_id':'57db566c-e49d-4406-bb52-e1bc24ebb6de',
        'human_review':'Updated case 12 remains pending human review.',
        'records':[],'complete':False}
    target=cfg.root/'results/portfolio/sleeve-regression.json'
    target.parent.mkdir(parents=True,exist_ok=True)
    for case in cases:
        r=pipeline.run(case['query'],mode=case['mode'],use_llm=True,relevance_filter=True)
        r.update(case_id=case['case_id'],acceptance_checks=acceptance_checks(r,case))
        report['records'].append(r)
        target.write_text(json.dumps(report,indent=2)+'\n')
        print(case['case_id'],r['status'],[p['product_id'] for p in r['products']],r['acceptance_checks'],flush=True)
    report['complete']=True
    target.write_text(json.dumps(report,indent=2)+'\n')
    if not all(all(r['acceptance_checks'].values()) for r in report['records']):
        raise SystemExit('Inspect failed sleeve checks in saved report')


if __name__=='__main__': main()
