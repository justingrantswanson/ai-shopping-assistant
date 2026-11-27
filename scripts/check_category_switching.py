"""Small paid regression: category corrections, companion matches and latency."""
import argparse
import json
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from navigator.config import Config
from navigator.pipeline import Pipeline
from navigator.retrieval import Retrieval


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--with-llm',action='store_true')
    parser.add_argument('--output',default='results/category-final-smoke.json')
    args=parser.parse_args()
    if not args.with_llm:
        parser.error('--with-llm explicitly enables paid requests')
    config=Config()
    pipeline=Pipeline(Retrieval(config).prepare(),config)
    records=[]
    def run(case,query,previous=None,history=None,effort='none'):
        os.environ['OPENAI_REASONING_EFFORT']=effort
        r=pipeline.run(query,use_llm=True,previous_filters=previous,history=history)
        r['case_id']=case
        records.append(r)
        print(case,r['status'],r['filters']['category'],r['fulfillment']['product_kind'],
              [p['product_id'] for p in r['products']],r['stage_calls'],r['latency_ms'],flush=True)
        return r
    # Same current code, prompts and model; small paired timing observations.
    for case,q in [('cold','help me find a shirt for cold weather'),('care','How should I care for knitwear?')]:
        run(case+'-low',q,{'category':'shirts'},effort='low')
    cold=run('cold-none','help me find a shirt for cold weather',{'category':'shirts'})
    history=[{'role':'user','content':cold['query']},{'role':'assistant','content':(cold.get('answer') or {}).get('answer','')}]
    dress=run('shirt-to-dress','help me find a dress to wear',cold['filters'],history)
    correction=run('correction','i was asking for a dress not a shirt',{'category':'shirts'},history)
    only=run('no-alternatives','Only dresses, no alternatives please',{'category':'shirts'})
    budget=run('companion-budget','Find a dress under $5 in size M',{'category':'shirts'})
    sleeves=run('explicit-sleeves','Find a long-sleeve shirt. Long sleeves are required.',{'category':'shirts'})
    care=run('care-none','How should I care for knitwear?',{'category':'shirts'})
    checks={
        'cold_shirt_still_returns_supported_option':bool(cold['products']) and all(p['category']=='shirts' for p in cold['products']),
        'dress_replaces_shirt':dress['filters']['category']=='dresses' and dress['missing_catalog_category']=='dresses',
        'dress_companions_are_labelled':dress['fulfillment']['product_kind']=='companions' and bool(dress['products']) and bool(dress['answer']) and dress['answer_status'] in {'generated','insufficient_evidence'},
        'correction_does_not_restore_shirts':correction['filters']['category']=='dresses' and all(p['category']!='shirts' for p in correction['products']),
        'only_dresses_does_not_offer_companions':only['status']=='no_matches' and only['stage_calls']=={'interpret':1} and not only['products'],
        'budget_not_relaxed':budget['filters']['max_price']==4.99 and budget['filters']['size']=='M' and not budget['products'] and budget['stage_calls']=={'interpret':1},
        'recorded_long_sleeves_found':sleeves['status']=='results' and bool(sleeves['products']) and all(p['category']=='shirts' and 'long sleeves' in p['description'].lower() for p in sleeves['products']),
        'care_has_answer_and_no_product_search':care['answer_status']=='generated' and not care['branches']['products'] and 'interpret' not in care['stage_calls'],
    }
    report={'description':'Functional smoke checks, not independently labelled relevance accuracy.',
        'timing_note':'One observation per case/setting; same model/current code, warm indexes, initialization excluded. API timing varies; not a production benchmark.',
        'records':records,'checks':checks}
    path=Path(args.output);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(report,indent=2))
    print(json.dumps(checks),flush=True)
    if not all(checks.values()):raise SystemExit('Inspect failed checks in saved report')


if __name__=='__main__':main()

