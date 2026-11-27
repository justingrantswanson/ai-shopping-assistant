"""Explicit paid smoke checks for varied product candidates and packing follow-ups."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from navigator.config import Config
from navigator.catalog import eligible_products, products_satisfy_filters
from navigator.schema import Filters
from navigator.retrieval import Retrieval
from navigator.pipeline import Pipeline
from navigator.experience import PACKING_CHECKLIST_QUERY


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--with-llm',action='store_true')
    p.add_argument('--output',default='results/packing-coverage-smoke.json')
    args=p.parse_args()
    if not args.with_llm:p.error('--with-llm explicitly enables paid requests')
    cfg=Config();retrieval=Retrieval(cfg).prepare();engine=Pipeline(retrieval,cfg)
    query='What should I pack for a weekend away?'
    eligible=eligible_products(cfg.database,Filters())
    baseline=retrieval.products(query,eligible)
    records=[]
    def run(case,q,**kwargs):
        r=engine.run(q,use_llm=True,**kwargs);r['case_id']=case;records.append(r)
        print(case,r['route'],r['status'],[p['category'] for p in r['products']],r['stage_calls'],r['latency_ms'],flush=True)
        return r
    starter=run('packing-starter',query)
    history=[{'role':'user','content':query},{'role':'assistant','content':(starter['answer'] or {}).get('answer','')}]
    chip=run('packing-chip',PACKING_CHECKLIST_QUERY,history=history,
             action_filters=starter['filters'],source_action={'id':'packing','parent_run_id':starter['run_id']})
    typed=run('typed-checklist','Make a packing checklist',history=history)
    shorts=run('shorts-only','Show me only shorts for a weekend away')
    filtered=run('packing-budget-size',query,previous_filters={'size':'M','max_price':80})
    content=run('content-only',PACKING_CHECKLIST_QUERY,mode='content',source_action={'id':'packing'})
    care=run('care','How should I care for knitwear?')
    def categories(r):return {p['category'] for p in r['products']}
    checks={
      'starter_covers_top_bottom_and_jacket':bool(categories(starter)&{'tops','shirts','knitwear'}) and bool(categories(starter)&{'shorts','trousers'}) and 'jackets' in categories(starter),
      'packing_chip_keeps_both_branches':chip['route']=='both' and bool(chip['articles']) and len(categories(chip))>=3,
      'packing_chip_uses_only_two_calls':chip['stage_calls']=={'relevance':1,'generation':1},
      'typed_checklist_keeps_both_branches':typed['route']=='both' and bool(typed['articles']) and len(categories(typed))>=3,
      'category_specific_request_stays_focused':categories(shorts)=={'shorts'} and shorts['product_selection']['strategy']=='similarity_top_k',
      'hard_filters_preserved':bool(filtered['products']) and products_satisfy_filters(filtered['products'],Filters(size='M',max_price=80)),
      'content_only_respected':not content['branches']['products'] and not content['products'] and bool(content['articles']),
      'care_has_no_product_search':not care['branches']['products'] and not care['products'] and bool(care['answer']),
      'no_unavailable_answers':all(r['answer'] and r['answer_status'] in {'generated','insufficient_evidence'} for r in records),
      'same_candidate_cap':all(len(r['retrieved_products'])<=5 and r['relevance']['candidate_count']<=10 for r in records),
    }
    try:commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    except subprocess.CalledProcessError:commit=None
    report={'description':'Live functional regression for category coverage and checklist routing; not independently labelled relevance accuracy.',
      'timing_note':'One run per case with warm indexes; initialization excluded. API timing varies.',
      'code_commit':commit,'baseline_product_ids':[p['product_id'] for p in baseline],
      'baseline_categories':[p['category'] for p in baseline],'records':records,'checks':checks}
    target=Path(args.output);target.parent.mkdir(exist_ok=True,parents=True);target.write_text(json.dumps(report,indent=2))
    print(json.dumps(checks),flush=True)
    if not all(checks.values()):raise SystemExit('Inspect the saved failed checks')

if __name__=='__main__':main()
