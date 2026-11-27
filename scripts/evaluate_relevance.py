"""Small explicit paid smoke test, plus offline scoring of human review labels."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from navigator.catalog import read_csv
from navigator.config import Config
from navigator.relevance_evaluation import run_relevance_evaluation,write_review_csv,labelled_metrics

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--with-llm',action='store_true',help='Explicitly allow paid intent, relevance and answer calls')
    parser.add_argument('--limit',type=int,default=6)
    parser.add_argument('--output',default='results/relevance-smoke.json')
    parser.add_argument('--labels',help='Score an existing report using reviewed CSV labels; no API calls')
    args=parser.parse_args()
    path=Path(args.output)
    if args.labels:
        report=json.loads(path.read_text())
        report['human_metrics']=labelled_metrics(report['records'],read_csv(Path(args.labels)))
        report['label_status']='User-supplied candidate labels; see reviewer and coverage in the review CSV.'
    else:
        if not args.with_llm:parser.error('Live runs require --with-llm; they incur API usage')
        if args.limit<1:parser.error('--limit must be positive')
        config=Config()
        if not config.api_key_configured:parser.error('Configure OPENAI_API_KEY privately')
        from navigator.retrieval import Retrieval
        from navigator.pipeline import Pipeline
        report=run_relevance_evaluation(Pipeline(Retrieval(config).prepare(),config),args.limit)
        path.parent.mkdir(parents=True,exist_ok=True)
        write_review_csv(path.with_suffix('.review.csv'),report['records'])
    path.write_text(json.dumps(report,indent=2),encoding='utf-8')
    for r in report['records']:
        print(r['question_id'],r['route'],r['status'],r['relevance']['status'],
              len(r['retrieved_products']),'->',len(r['products']),'products;',
              len(r['retrieved_articles']),'->',len(r['articles']),'chunks')
    print('Saved',len(report['records']),'runs to',path)
