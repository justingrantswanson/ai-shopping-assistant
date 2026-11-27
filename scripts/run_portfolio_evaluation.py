"""Bounded paid acceptance checks and six-question retrieval comparison."""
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
from navigator.evaluation import OpenAIJudge, run_evaluation
from navigator.quality_review import acceptance_checks, write_request_review, write_review_packet
from navigator.relevance_evaluation import write_review_csv


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--with-llm',action='store_true')
    parser.add_argument('--phase',choices=['acceptance','comparison','all'],default='all')
    args=parser.parse_args()
    if not args.with_llm: parser.error('--with-llm explicitly enables paid model and judge calls')
    cfg=Config()
    if not cfg.api_key_configured: parser.error('Configure the API key privately first')
    output=cfg.root/'results'/'portfolio';output.mkdir(parents=True,exist_ok=True)
    commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    pipeline=Pipeline(Retrieval(cfg).prepare(),cfg)
    if args.phase in {'acceptance','all'}:
        old=json.loads((cfg.root/'results/packing-coverage-smoke.json').read_text())
        records=old['records']
        for r in records:
            r['evidence_origin']='reused flow-v4 packing regression; original timestamp and run ID retained'
            r['source_code_commit']=old['code_commit']
        report={'created_at':datetime.now(timezone.utc).isoformat(),'code_commit':commit,
            'scope':'Shopper acceptance review: seven reused flow-v4 runs plus six additional live cases; no serving changes.',
            'label_status':'Human review pending. Expectations are AI-assisted specifications; automated checks are not relevance accuracy.',
            'reused_functional_checks':old['checks'],'records':records,'complete':False}
        target=output/'acceptance.json'
        for case in json.loads((cfg.root/'evaluation/acceptance_cases.json').read_text()):
            r=pipeline.run(case['query'],mode=case['mode'],history=case.get('history'),
                previous_filters=case.get('previous_filters'),use_llm=True,relevance_filter=True)
            r.update(case_id=case['case_id'],expected_behavior=case['expected_behavior'],
                     evidence_origin='new live run',source_code_commit=commit)
            r['acceptance_checks']=acceptance_checks(r,case)
            records.append(r)
            target.write_text(json.dumps(report,indent=2))
            print('ACCEPTANCE',case['case_id'],r['status'],r['acceptance_checks'],flush=True)
        report['complete']=True
        report['new_case_pass_count']=sum(all(r['acceptance_checks'].values()) for r in records if 'acceptance_checks' in r)
        report['new_case_count']=6
        target.write_text(json.dumps(report,indent=2))
        write_request_review(output/'request-review.csv',records)
        write_review_csv(output/'candidate-review.csv',records)
        write_review_packet(output/'review-packet.md',records)
    if args.phase in {'comparison','all'}:
        checkpoint=[]
        def save_record(r):
            checkpoint.append(r)
            (output/'comparison-progress.json').write_text(json.dumps({'complete':False,'code_commit':commit,'records':checkpoint},indent=2))
            print('PAIRED',r['question_id'],r['method'],r['answer_status'],r['judge_status'],
                {k:r[k] for k in ('context_relevance','groundedness','answer_relevance')},flush=True)
        report=run_evaluation(pipeline,use_llm=True,judge=OpenAIJudge(cfg),limit=6,repeats=1,on_record=save_record)
        report.update(code_commit=commit,complete=True,
            scope='Controlled retrieval baseline: first six pre-existing content questions, both methods, fixed original queries, relevance/intent disabled. This isolates retrieval and does not score the full shopper flow.')
        (output/'retrieval-comparison.json').write_text(json.dumps(report,indent=2))
        print('Saved complete comparison with',len(report['records']),'runs',flush=True)
    print('Reports and review files saved under results/portfolio',flush=True)


if __name__=='__main__':main()
