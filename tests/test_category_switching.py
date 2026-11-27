"""Conversation category state and bounded companion discovery, without API calls."""
import pytest
from navigator.catalog import catalog_categories, products_satisfy_filters
from navigator.pipeline import Pipeline
from navigator.schema import Intent, Filters
from test_core import config, SearchDouble
from test_relevance import ModelDouble


def request(config, query, *, category='dresses', action='replace', companions=(),
            previous=None, keep=True, mode='all'):
    model = ModelDouble(config)
    model.keep_products = keep
    def interpret(q, history):
        model.calls.append('interpret')
        return Intent(route='products', resolved_request='Find a dress to wear',
            content_query=q, product_query='dresses', filters=Filters(category=category),
            category_action=action, companion_categories=list(companions))
    model.interpret = interpret
    pipeline = Pipeline(SearchDouble(), config, lambda _: model)
    return pipeline.run(query, use_llm=True, mode=mode, previous_filters=previous or {
        'category':'shirts','size':'M','max_price':120,'in_stock':True}), model


@pytest.mark.parametrize('query', ['help me find a dress to wear', 'a dress, not a shirt',
                                  'i was asking for a dress not a shirt'])
def test_new_category_replaces_previous_even_when_negated_old_category_is_mentioned(config,query):
    result, model = request(config,query)
    assert result['filters'] == {'category':'dresses','size':'M','max_price':120,'in_stock':True}
    assert result['missing_catalog_category']=='dresses'
    assert result['status']=='no_matches' and not result['products']
    assert 'dresses' in result['response_message'] and 'shirts' not in result['response_message']
    assert model.calls==['interpret'] and not result['follow_ups']


def test_companions_are_separately_labelled_and_keep_variant_constraints(config):
    result, model = request(config,'Find a dress',companions=['jackets','knitwear'])
    assert 'dresses' not in catalog_categories(config.database)
    assert result['filters']['category']=='dresses'
    assert result['fulfillment']['product_kind']=='companions'
    assert result['products'] and all(p['category'] in {'jackets','knitwear'} for p in result['products'])
    assert products_satisfy_filters(result['products'],Filters(size='M',max_price=120,in_stock=True))
    assert result['stage_calls']=={'interpret':1,'relevance':1,'generation':1}
    assert result['answer_status']=='generated'


def test_companions_cannot_bypass_price_or_relevance_or_explore_mode(config):
    r, m = request(config,'Find a dress',companions=['jackets'],previous={'category':'shirts','max_price':5})
    assert not r['products'] and m.calls==['interpret'] and not r['follow_ups']
    r, m = request(config,'Find a dress',companions=['jackets'],keep=False)
    assert r['retrieved_products'] and not r['products'] and m.calls==['interpret','relevance']
    r, m = request(config,'Find a dress',companions=['jackets'],mode='content')
    assert r['status']=='mode_excluded' and m.calls==['interpret']


def test_existing_category_with_no_affordable_stock_does_not_trigger_companions(config):
    r, m = request(config,'Only shirts under $5',category='shirts',companions=['jackets'],
                   previous={'category':'shirts','max_price':5})
    assert r['fulfillment']['product_kind']=='direct' and not r['products']
    assert r['missing_catalog_category'] is None and m.calls==['interpret']


def test_preserve_and_clear_are_distinct_category_updates(config):
    r, _ = request(config,'Cheaper ones',category=None,action='preserve')
    assert r['filters']['category']=='shirts'
    r, _ = request(config,'All categories, not just shirts',category=None,action='clear')
    assert r['filters']['category'] is None and r['filters']['size']=='M' and r['filters']['max_price']==120


def test_sdk_receives_unknown_category_and_companion_contract():
    import json
    from navigator.config import Config
    from navigator.generation import OpenAIModel
    from test_openai import sdk_client, sdk_response
    from jsonschema import validate
    payload=Intent(route='products',resolved_request='Find a dress',content_query='dresses',product_query='dresses',
        filters=Filters(category='dresses'),category_action='replace',companion_categories=['jackets']).model_dump()
    seen=[]
    result=OpenAIModel(Config(),client=sdk_client(sdk_response(json.dumps(payload)),seen)).interpret('A dress, not a shirt',[])
    validate(payload,seen[0]['text']['format']['schema'])
    assert result.filters.category=='dresses' and result.companion_categories==['jackets']
    assert seen[0]['reasoning']=={'effort':'none'}


def test_unknown_category_renders_without_adding_catalog_products():
    from streamlit.testing.v1 import AppTest
    from navigator.config import ROOT
    app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=30).run()
    app.session_state['active_filters']={'category':'dresses','size':'M','in_stock':True}
    app.run()
    assert not app.exception
    select=next(s for s in app.selectbox if s.label=='Category')
    assert select.value=='dresses' and any('not in this catalog' in x for x in select.options)
