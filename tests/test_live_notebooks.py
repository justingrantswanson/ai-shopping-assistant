import copy
import json
from types import SimpleNamespace
import pytest
from navigator.config import Config, ROOT
from navigator.live_notebooks import (candidate_rows, check_response, evaluate_once,
    judge_input, previous_evaluation)


@pytest.fixture
def record():
    return copy.deepcopy(json.loads((ROOT / 'results/portfolio/acceptance.json').read_text())['records'][0])


def statuses(record):
    return {r['Check']: r['Result'] for r in check_response(record, ROOT)}


def test_empty_results_are_not_vacuous_constraint_passes(record):
    record.update(products=[], articles=[], answer=None, status='no_matches', answer_status='no_matches')
    checked = statuses(record)
    assert checked['Applied product constraints'] == 'Not applicable'
    assert checked['Guide citations'] == 'Not applicable'
    assert checked['Request completed without service failure'] == 'Pass'
    record.update(status='relevance_unavailable', answer_status='unavailable')
    assert statuses(record)['Request completed without service failure'] == 'Fail'


def test_catalog_mutation_and_invented_references_fail(record):
    record['products'][0]['variants'][0]['price_cents'] = 1
    record['answer']['product_ids'] = ['DOES-NOT-EXIST']
    record['answer']['citation_ids'] = ['A999']
    checked = statuses(record)
    assert checked['Catalog facts and variants'] == 'Fail'
    assert checked['Answer product references'] == 'Fail'
    assert checked['Guide citations'] == 'Fail'


def test_applied_constraints_fail_for_wrong_size(record):
    record['product_search_filters']['size'] = 'XXL'
    # Unsupported schema is rejected, rather than shown as a successful check.
    with pytest.raises(ValueError):
        check_response(record, ROOT)
    record['product_search_filters']['size'] = 'XS'
    assert statuses(record)['Applied product constraints'] == 'Fail'


def test_companions_checked_against_companion_categories(record):
    record['products'] = record['products'][:1]
    record['filters']['category'] = 'dresses'
    record['product_search_filters']['category'] = None
    record['fulfillment'] = {'product_kind': 'companions', 'companion_categories': ['shorts']}
    assert statuses(record)['Applied product constraints'] == 'Pass'
    record['fulfillment']['companion_categories'] = ['jackets']
    assert statuses(record)['Applied product constraints'] == 'Fail'


def test_candidates_include_rejections_and_unknown_decisions(record):
    record['relevance']['decisions'][0]['keep'] = False
    rows = candidate_rows(record)
    assert rows[0]['Decision'] == 'Remove'
    record['relevance']['decisions'] = []
    assert all(r['Decision'] == 'Not checked' for r in candidate_rows(record))


def test_judge_uses_resolved_request_and_does_not_mutate_record(record):
    old = copy.deepcopy(record)
    record['resolved_request'] = 'A self-contained question from the conversation'
    record['missing_catalog_category'] = 'dresses'
    judged = judge_input(record)
    assert judged['query'] == record['resolved_request']
    assert judged['answer']['answer'].startswith("I don't have dresses")
    assert record['answer'] == old['answer']


def test_one_paid_attempt_per_record_and_session_isolation(record):
    calls = []
    def factory(config):
        return SimpleNamespace(score=lambda r: calls.append(r) or {'judge_status': 'measured', 'groundedness': .5})
    session = {}
    first = evaluate_once(record, Config(), session, enabled=True, judge_factory=factory, reserve=lambda: True)
    again = evaluate_once(record, Config(), session, enabled=True, judge_factory=factory, reserve=lambda: True)
    assert first == again and len(calls) == 1
    assert previous_evaluation(record, {}) is None
    other = copy.deepcopy(record); other['run_id'] = 'new'
    assert previous_evaluation(other, session) is None
    record['answer']['answer'] += ' Updated.'
    assert previous_evaluation(record, session) is None


def test_errors_cached_without_secret_output_or_automatic_retry(record):
    calls = []
    def factory(config):
        calls.append(1)
        raise RuntimeError('private request details must not be displayed')
    state = {}
    for _ in range(2):
        result = evaluate_once(record, Config(), state, enabled=True, judge_factory=factory, reserve=lambda: True)
    assert len(calls) == 1
    assert result['judge_status'] == 'failed'
    assert 'private request' not in json.dumps(result)


def test_paid_gate_no_answer_and_allowances(record):
    def never(config):
        raise AssertionError('Must not invoke judge')
    assert evaluate_once(record, Config(), {}, enabled=False, judge_factory=never)['judge_status'] == 'disabled'
    assert evaluate_once(record, Config(), {}, enabled=True, judge_factory=never, reserve=lambda: False)['judge_status'] == 'limited'
    record['answer'] = None
    assert evaluate_once(record, Config(), {}, enabled=True, judge_factory=never)['judge_status'] == 'not_applicable'


def test_session_allowance_survives_new_runs(record):
    state = {}
    factory = lambda c: SimpleNamespace(score=lambda r: {'judge_status': 'measured'})
    for i in range(3):
        record['run_id'] = str(i)
        assert evaluate_once(record, Config(), state, enabled=True, judge_factory=factory, reserve=lambda: True)['judge_status'] == 'measured'
    record['run_id'] = 'fourth'
    assert evaluate_once(record, Config(), state, enabled=True, judge_factory=factory, reserve=lambda: True)['judge_status'] == 'limited'
