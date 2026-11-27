"""Shared cells for the live inspector and downloadable notebooks.

These read a completed Pipeline record; they never repeat the shopper request.
The deterministic checks validate recorded facts, not semantic shopping success.
"""
import copy
import hashlib
import json
import threading
import time
from collections import deque
from datetime import datetime, timezone

from .catalog import read_csv, products_satisfy_filters
from .experience import product_name, shopper_answer
from .schema import Filters

METRICS = {
    'context_relevance': 'Context relevance',
    'groundedness': 'Groundedness',
    'answer_relevance': 'Answer relevance',
}
_evaluation_starts = deque()
_evaluation_lock = threading.Lock()


def request_summary(record):
    return {
        'question': record.get('query'),
        'resolved_request': record.get('resolved_request'),
        'route': record.get('route'),
        'searched_branches': record.get('branches'),
        'applied_filters': record.get('filters'),
        'product_search_filters': record.get('product_search_filters'),
        'category_action': record.get('category_action'),
        'fulfillment': record.get('fulfillment'),
        'retrieval_method': record.get('method'),
        'intent_strategy': record.get('intent_strategy'),
    }


def candidate_rows(record):
    decisions = {d['candidate_id']: d for d in record.get('relevance', {}).get('decisions', [])}
    rows = []
    for kind, items in [('guide', record.get('retrieved_articles', [])),
                        ('product', record.get('retrieved_products', []))]:
        for item in items:
            identity = item['node_id'] if kind == 'guide' else item['product_id']
            decision = decisions.get(f'{kind}:{identity}')
            rows.append({
                'Type': kind,
                'Candidate': item['title'] if kind == 'guide' else product_name(item),
                'ID': identity,
                'Similarity': round(item['score'], 3) if item.get('score') is not None else None,
                'Decision': ('Keep' if decision['keep'] else 'Remove') if decision else 'Not checked',
                'Recorded reason': decision['reason'] if decision else 'No relevance decision recorded',
            })
    return rows


def response_summary(record):
    return {
        'outcome': record.get('status'),
        'guide_ids': list(dict.fromkeys(a['article_id'] for a in record.get('articles', []))),
        'product_ids': [p['product_id'] for p in record.get('products', [])],
        'citation_ids': (record.get('answer') or {}).get('citation_ids', []),
        'model': record.get('model_id'),
        'stage_ms': record.get('stage_ms', {}),
        'application_calls': record.get('stage_calls', {}),
        'tokens': record.get('usage', {}),
        'total_ms': record.get('latency_ms'),
    }


def check_response(record, root):
    """Validate against source records and applied filters, never invent intent labels."""
    catalog = {p['product_id']: p for p in read_csv(root / 'data/products.csv')}
    variants = {v['variant_id']: v for v in read_csv(root / 'data/variants.csv')}
    sources = {s['article_id'] for s in read_csv(root / 'data/sources.csv')}
    products, articles = record.get('products', []), record.get('articles', [])
    answer = record.get('answer') or {}
    checks = []

    def add(name, passed, detail):
        checks.append({'Check': name, 'Result': 'Not applicable' if passed is None else
                       'Pass' if passed else 'Fail', 'Explanation': detail})

    pids = {p['product_id'] for p in products}
    aids = {a['article_id'] for a in articles}
    add('Product IDs', pids.issubset(catalog) if products else None,
        'Returned product IDs exist in the catalog.' if products else 'No products returned.')
    facts_ok = True
    for product in products:
        source = catalog.get(product['product_id'], {})
        facts_ok &= all(product.get(k) == source.get(k) for k in
                        ('category', 'material', 'color', 'description'))
        facts_ok &= bool(product.get('variants'))
        for variant in product.get('variants', []):
            source_variant = variants.get(variant.get('variant_id'), {})
            facts_ok &= source_variant.get('product_id') == product['product_id']
            facts_ok &= all(str(variant.get(k)) == str(source_variant.get(k)) for k in
                            ('size', 'price_cents', 'currency', 'stock'))
    add('Catalog facts and variants', facts_ok if products else None,
        'Compares recorded attributes, sizes, prices and stock with source CSVs; not live retailer inventory.')
    applied = Filters.model_validate(record.get('product_search_filters') or record.get('filters', {}))
    constraints_ok = products_satisfy_filters(products, applied)
    fulfillment = record.get('fulfillment', {})
    if fulfillment.get('product_kind') == 'companions':
        constraints_ok &= all(p['category'] in fulfillment.get('companion_categories', []) for p in products)
    add('Applied product constraints', constraints_ok if products else None,
        'Checks active size, price, stock and search category; companion categories use the recorded companion policy. Does not grade intent interpretation.')
    add('Guide IDs', aids.issubset(sources) if articles else None,
        'Retrieved guide IDs exist in the source manifest.' if articles else 'No guides returned.')
    cited = set(answer.get('citation_ids', []))
    add('Guide citations', cited.issubset(aids & sources) if cited else None,
        'Citations belong to supplied guide evidence; validity does not prove claim support.')
    named = set(answer.get('product_ids', []))
    add('Answer product references', named.issubset(pids & catalog.keys()) if named else None,
        'Answer references belong to the returned catalog products.')
    failures = {'intent_unavailable', 'relevance_unavailable'}
    service_ok = record.get('status') not in failures and record.get('answer_status') not in {'unavailable', 'validation_failed'}
    add('Request completed without service failure', service_ok,
        'A valid no-match outcome is not a service failure or proof of correct relevance.')
    return checks


def judge_input(record):
    """Score the resolved question and displayed answer, using approved evidence only."""
    result = copy.deepcopy(record)
    result['query'] = record.get('resolved_request') or record['query']
    if result.get('answer'):
        prefix = f"I don't have {record['missing_catalog_category']} in this catalog. " if record.get('missing_catalog_category') else ''
        result['answer']['answer'] = prefix + shopper_answer(
            record['answer']['answer'], record.get('articles', []), record.get('products', []))
    result['products'] = [{**p, 'name': product_name(p), 'display_name': product_name(p)}
                          for p in record.get('products', [])]
    return result


def _reserve_process_evaluation():
    # Best-effort single-process safeguard, not authentication or a hard spend cap.
    now = time.monotonic()
    with _evaluation_lock:
        while _evaluation_starts and now - _evaluation_starts[0] >= 3600:
            _evaluation_starts.popleft()
        if len(_evaluation_starts) >= 10:
            return False
        _evaluation_starts.append(now)
        return True


def evaluate_once(record, config, state, *, enabled, judge_factory=None, reserve=None):
    """One explicit evaluation attempt per response in this session, including failures."""
    source = judge_input(record)
    fingerprint = hashlib.sha256(json.dumps(source, sort_keys=True).encode()).hexdigest()
    key = record['run_id'] + ':' + fingerprint
    evaluations = state.setdefault('live_evaluations', {})
    if key in evaluations:
        return evaluations[key]
    if not source.get('answer'):
        return {'judge_status': 'not_applicable', 'message': 'No generated answer to evaluate.'}
    if not enabled:
        return {'judge_status': 'disabled', 'message': 'Model evaluation is disabled by the app owner.'}
    now = time.time()
    starts = [t for t in state.get('live_evaluation_starts', []) if now - t < 3600]
    if len(starts) >= 3 or not (reserve or _reserve_process_evaluation)():
        return {'judge_status': 'limited', 'message': 'Evaluation allowance reached. Basic checks remain available; try again later.'}
    state['live_evaluation_starts'] = starts + [now]
    # Reserve before calling so failures and reruns cannot cause silent repeat charges.
    evaluations[key] = {'run_id': record['run_id'], 'judge_status': 'in_progress'}
    try:
        if judge_factory is None:
            from .evaluation import OpenAIJudge
            judge_factory = OpenAIJudge
        result = judge_factory(config).score(source)
    except Exception as error:
        result = {'judge_status': 'failed', 'error_type': type(error).__name__,
                  'message': 'Evaluation could not finish. No scores were invented or automatically retried.'}
    result.update(run_id=record['run_id'], evaluated_at=datetime.now(timezone.utc).isoformat(),
                  scope='Current resolved request and displayed answer; approved guides and product facts; model judgments, not human labels.')
    evaluations[key] = result
    return result


def previous_evaluation(record, state):
    source = judge_input(record)
    digest = hashlib.sha256(json.dumps(source, sort_keys=True).encode()).hexdigest()
    return state.get('live_evaluations', {}).get(record['run_id'] + ':' + digest)
