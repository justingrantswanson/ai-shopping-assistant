import json
from navigator.config import ROOT
from streamlit.testing.v1 import AppTest


def test_live_trace_waits_then_shows_record_and_resets(monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    monkeypatch.setenv('ENABLE_OPENAI', 'false')
    app = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=30)
    app.query_params['view'] = 'live-notebooks'
    app.run()
    assert not app.exception
    assert [s.value for s in app.subheader] == ['Understand']
    assert not any(b.key == 'evaluate-response' for b in app.button)
    record = json.loads((ROOT / 'results/portfolio/acceptance.json').read_text())['records'][0]
    app.session_state['last_result'] = record
    app.session_state['turns'] = [record]
    app.run()
    assert not app.exception
    content = '\n'.join(m.value for m in app.markdown)
    assert '**Results for:** ' + record['query'] in content
    assert not any('**Evaluating:**' in m.value for m in app.markdown)
    assert any('candidate_rows(record)' in c.value for c in app.code)
    assert any('Traceability & debugging' in c.value for c in app.caption)
    app.button(key='reset-chat').click().run()
    assert not app.exception
    assert 'last_result' not in app.session_state
    assert not any('**Results for:**' in m.value for m in app.markdown)


def test_no_answer_still_has_request_trace(monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    app = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=30)
    app.query_params['view'] = 'live-notebooks'
    record = json.loads((ROOT / 'results/portfolio/acceptance.json').read_text())['records'][0]
    record.update(answer=None, products=[], articles=[], status='no_matches', answer_status='no_matches')
    app.session_state['last_result'] = record
    app.run()
    assert not app.exception
    assert [s.value for s in app.subheader] == ['Understand']
    assert any('**Results for:**' in m.value for m in app.markdown)
    assert not any('Groundedness:' in m.value for m in app.markdown)
    assert not any(b.key == 'evaluate-response' for b in app.button)
