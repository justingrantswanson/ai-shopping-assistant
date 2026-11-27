"""Offline review exports. Model outputs never become human review labels."""
import csv
import json
from pathlib import Path
from .catalog import products_satisfy_filters
from .schema import Filters


def acceptance_checks(record, case):
    products, articles = record['products'], record['articles']
    checks = {
        'route': record['route'] == case['expected_route'],
        'outcome': record['status'] == case['expected_status'],
        'expected_constraints': products_satisfy_filters(products, Filters.model_validate(case.get('filters', {}))),
        'no_service_failure': record['answer_status'] not in {'unavailable', 'validation_failed'},
    }
    if record['answer']:
        checks['citation_ids'] = set(record['answer']['citation_ids']).issubset({a['article_id'] for a in articles})
        checks['product_ids'] = set(record['answer']['product_ids']).issubset({p['product_id'] for p in products})
    if 'expected_products' in case:
        checks['product_presence'] = bool(products) == case['expected_products']
    if 'expected_category' in case:
        checks['category'] = bool(products) and all(p['category'] == case['expected_category'] for p in products)
    if 'required_material' in case:
        checks['material'] = bool(products) and all(p['material'].lower() == case['required_material'] for p in products)
    if 'required_product_phrase' in case:
        checks['recorded_attribute'] = bool(products) and all(
            case['required_product_phrase'].lower() in p.get('description', '').lower() for p in products)
    if 'expected_kind' in case:
        checks['fulfillment'] = bool(products) and record['fulfillment']['product_kind'] == case['expected_kind']
    if 'expected_requested_category' in case:
        checks['requested_category'] = record['filters']['category'] == case['expected_requested_category']
    return checks


def write_request_review(path, records):
    fields = ['run_id','case_id','request','expected_behavior','actual_outcome','answer',
              'product_categories','product_ids','guide_ids','automated_checks',
              'task_success','product_usefulness','answer_supported','citation_usefulness',
              'reviewer','notes','overall_review','reviewed_at','review_scope']
    human_fields = fields[10:]
    existing = {}
    if Path(path).exists():
        with Path(path).open(newline='', encoding='utf-8') as f:
            existing = {row['run_id']:row for row in csv.DictReader(f)}
    with Path(path).open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fields); writer.writeheader()
        for r in records:
            writer.writerow({
                'run_id':r['run_id'], 'case_id':r['case_id'], 'request':r['query'],
                'expected_behavior':r.get('expected_behavior','Review the request, constraints and supplied evidence.'),
                'actual_outcome':r['status'], 'answer':(r.get('answer') or {}).get('answer') or r.get('response_message',''),
                'product_categories':'|'.join(dict.fromkeys(p['category'] for p in r['products'])),
                'product_ids':'|'.join(p['product_id'] for p in r['products']),
                'guide_ids':'|'.join(dict.fromkeys(a['article_id'] for a in r['articles'])),
                'automated_checks':json.dumps(r.get('acceptance_checks',{})),
                **{k:existing.get(r['run_id'], {}).get(k, '') for k in human_fields},
            })


def write_review_packet(path, records):
    lines = ['# Personal Shopper quality review',
        '', 'These are actual saved runs, not example answers. Expectations are AI-assisted test specifications, not human labels.',
        'Review usefulness and grounding yourself. In `request-review.csv`, enter pass/fail/na plus your name and notes. Leave uncertain judgments blank.',
        'Inspect retained and rejected candidates in `candidate-review.csv` before claiming retrieval precision. Passing software checks does not establish semantic accuracy.', '']
    for r in records:
        lines += [f"## {r['case_id']}", '', f"**Request:** {r['query']}", '',
            f"**Expected:** {r.get('expected_behavior','Review request fit and constraints.')}", '',
            f"**Observed:** {r['route']} / {r['status']} · {r['latency_ms']/1000:.2f} s · {r.get('evidence_origin','new run')}", '',
            '**Response**', '', (r.get('answer') or {}).get('answer') or r.get('response_message',''), '',
            '**Products and recorded facts**', '']
        if not r['products']: lines += ['No product cards.', '']
        for p in r['products']:
            variants = '; '.join(f"{v['size']}: {v['price_cents']/100:.2f} {v['currency']}, stock {v['stock']}" for v in p['variants'])
            lines += [f"- **{p['product_id']} · {p['name']}** — {p['category']}; {p['material']}; {p['color']}. {p['description']} Variants: {variants}"]
        lines += ['', '**Approved guide evidence**', '']
        cited = set((r.get('answer') or {}).get('citation_ids',[]))
        if not r['articles']: lines += ['No guide evidence.', '']
        for a in r['articles']:
            lines += [f"**{a['article_id']} · {a['title']}** ({'cited' if a['article_id'] in cited else 'not cited'})", '', a['text'], '']
        lines += ['**Your review:** task success ___ · product usefulness ___ · answer supported ___ · citation usefulness ___', '', 'Reviewer / notes: ___', '']
    Path(path).write_text('\n'.join(lines), encoding='utf-8')

