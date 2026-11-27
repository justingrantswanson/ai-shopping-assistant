"""Paid, small regression smoke: soft weather goals, hard requirements and starter latency."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from navigator.config import Config
from navigator.pipeline import Pipeline
from navigator.retrieval import Retrieval


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--with-llm', action='store_true')
    parser.add_argument('--before', help='Optional previously captured traces for comparison')
    parser.add_argument('--output', default='results/cold-weather-smoke.json')
    args = parser.parse_args()
    if not args.with_llm:
        parser.error('Use --with-llm to explicitly permit paid API requests')
    config = Config()
    if not config.api_key_configured:
        parser.error('Configure OPENAI_API_KEY privately')
    pipeline = Pipeline(Retrieval(config).prepare(), config)
    records = []
    cases = [
        ('cold-shirt', 'find me a shirt for cold weather', {'category':'shirts'}),
        ('care-starter', 'How should I care for knitwear?', {'category':'shirts'}),
        ('explicit-sleeves', 'Find a long-sleeve shirt. Long sleeves are required.', {'category':'shirts'}),
        ('certified-waterproof', 'Find a jacket with a certified 20,000 mm waterproof rating.', {'category':'jackets'}),
    ]
    for case, query, filters in cases:
        result = pipeline.run(query, use_llm=True, previous_filters=filters)
        result['case_id'] = case
        records.append(result)
        print(case, result['status'], [p['product_id'] for p in result['products']],
              result['stage_calls'], result['latency_ms'], flush=True)
    checks = {
        'cold_weather_shirts_returned': bool(records[0]['products']) and all(p['category']=='shirts' for p in records[0]['products']),
        'care_starter_skips_interpretation': records[1]['intent_strategy']=='server_starter' and 'interpret' not in records[1]['stage_calls'],
        'care_has_answer_and_no_product_search': records[1]['answer_status']=='generated' and not records[1]['branches']['products'],
        'recorded_long_sleeves_found': records[2]['status']=='results' and bool(records[2]['products']) and all(p['category']=='shirts' and 'long sleeves' in p['description'].lower() for p in records[2]['products']),
        'unverified_certification_rejected': records[3]['status']=='no_matches' and not records[3]['products'],
    }
    report = {
        'description':'Functional regression observations; not independently labelled semantic accuracy or a latency benchmark.',
        'timing_note':'One run per case, warm model/index; initialization excluded. API timing varies.',
        'before_records':json.loads(Path(args.before).read_text()) if args.before else [],
        'records':records, 'checks':checks,
    }
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2))
    print(json.dumps(checks), flush=True)
    if not all(checks.values()):
        raise SystemExit('Regression expectation failed; inspect the saved trace.')


if __name__ == '__main__':
    main()

