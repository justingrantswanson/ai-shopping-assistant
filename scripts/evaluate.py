import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from navigator.config import Config
from navigator.retrieval import Retrieval
from navigator.pipeline import Pipeline
from navigator.evaluation import OpenAIJudge, run_evaluation

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description="Compare real retrieval; optional paid OpenAI/TruLens calls are explicit.")
    parser.add_argument("--with-llm",action="store_true",help="Enable paid OpenAI answer calls; keep query interpretation fixed across methods")
    parser.add_argument("--judge",action="store_true",help="Enable additional paid TruLens OpenAI judge calls")
    parser.add_argument("--limit",type=int)
    parser.add_argument("--repeats",type=int,default=1)
    parser.add_argument("--output",default="results/latest.json")
    args=parser.parse_args()
    if args.judge and not args.with_llm:
        parser.error("--judge requires --with-llm")
    if args.repeats < 1 or (args.limit is not None and args.limit < 1):
        parser.error("repeats and limit must be positive")
    config=Config()
    if args.with_llm and not config.api_key_configured:
        parser.error("Configure OPENAI_API_KEY privately before enabling paid calls")
    pipeline=Pipeline(Retrieval(config).prepare(),config)
    result=run_evaluation(pipeline,use_llm=args.with_llm,
        judge=OpenAIJudge(config) if args.judge else None,limit=args.limit,repeats=args.repeats)
    path=Path(args.output)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(f"Saved {len(result['records'])} measured runs to {path}. Missing judge scores remain null.")
