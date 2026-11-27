import json
import pytest
from navigator.schema import Filters, Answer, Intent, RelevanceResult, RelevanceDecision
from navigator.experience import (follow_up_candidates, select_follow_ups, conversation_filters,
                                  shopper_answer, product_price, product_name, follow_up_filters)
from navigator.pipeline import Pipeline
from test_core import config, SearchDouble


def test_refinement_preserves_then_replaces_constraints():
    old={'size':'M','max_price':80,'category':'shirts','in_stock':True}
    assert conversation_filters(old,Filters(),Filters()) == Filters(**old)
    new=conversation_filters(old,Filters(size='M'),Filters(size='L',max_price=50))
    assert new.size=='L' and new.max_price==50 and new.category=='shirts'


def test_no_result_action_clears_budget_only_on_click(config):
    pipeline=Pipeline(SearchDouble(),config)
    r=pipeline.run('jackets under $5 size M')
    assert not r['products'] and r['filters']['max_price']==4.99
    action=next(a for a in r['follow_ups'] if a['id']=='clear-budget')
    filters=follow_up_filters(action,r['filters'])
    assert filters=={'max_price':None,'size':'M','category':'jackets','in_stock':True}
    next_run=pipeline.run(action['query'],mode=r['mode'],action_filters=filters,interpret_request=False)
    assert next_run['products'] and next_run['filters']['max_price'] is None
    assert all(v['size']=='M' for p in next_run['products'] for v in p['variants'])


def test_untrusted_suggestion_ids_are_filtered_and_fallback_is_contextual(config):
    r=Pipeline(SearchDouble(),config).run('shirts under $80 size M')
    choices=follow_up_candidates(r['query'],r['articles'],r['products'],Filters(**r['filters']),'all')
    selected,source=select_follow_ups(choices,['invented','category-shirts','category-shirts'])
    assert source=='model_selected' and len(selected)==1
    filters=follow_up_filters(selected[0],r['filters'])
    assert filters['size']=='M' and filters['max_price']==79.99
    selected,source=select_follow_ups(choices,['invented'])
    assert source=='rules_fallback' and selected
    assert all(c['id'] in {x['id'] for x in choices} for c in selected)


def test_chips_share_the_same_routing_relevance_answer_flow(config):
    calls=[]
    class Model:
        def __init__(self,cfg): pass
        def interpret(self,q,h):
            calls.append('interpret')
            return Intent(route='both',resolved_request=q,content_query=q,product_query=q)
        def filter_relevance(self,q,c,f,fulfillment=None):
            calls.append('relevance')
            return RelevanceResult(decisions=[RelevanceDecision(candidate_id=x['candidate_id'],keep=True,reason='test') for x in c])
        def answer(self,q,a,p,h,candidates=None, fulfillment=None):
            calls.append('answer')
            return Answer(answer='Pack from the guide [A01].',citation_ids=['A01'],
                          follow_up_ids=[candidates[0]['id']])
        def usage(self):return {'input_tokens':10,'output_tokens':10}
    engine=Pipeline(SearchDouble(),config,Model)
    r=engine.run('weekend packing size M',use_llm=True)
    assert calls==['interpret','relevance','answer'] and r['suggestion_source']=='model_selected'
    action=r['follow_ups'][0]
    next_run=engine.run(action['query'],mode=r['mode'],action_filters=follow_up_filters(action,r['filters']),
               use_llm=True,interpret_request=False,source_action={'id':action['id']})
    assert calls==['interpret','relevance','answer','relevance','answer']
    assert next_run['intent_strategy']=='server_action' and next_run['route']=='both'
    assert action['id']=='packing' and next_run['articles'] and next_run['products']


def test_presentation_hides_ids_and_prices_only_eligible_variants(config):
    r=Pipeline(SearchDouble(),config).run('shirts under $80 size M')
    product=r['products'][0]
    answer=shopper_answer('Read [A01] and see '+product['product_id'],
        [{'article_id':'A01','title':'Weekend packing'}],[product])
    assert 'A01' not in answer and product['product_id'] not in answer
    assert 'Weekend packing' not in answer and product_name(product) in answer
    assert product_price(product)==f"${product['variants'][0]['price_cents']/100:.2f}"


@pytest.mark.parametrize('mode',['all','content','products'])
def test_chip_ui_uses_current_settings_and_reset_without_network(monkeypatch,config,mode):
    from streamlit.testing.v1 import AppTest
    from navigator.config import ROOT
    # Patch retrieval preparation to avoid external model calls in this UI test.
    import navigator.retrieval
    class UIResults(SearchDouble):
        def __init__(self,*args):pass
        def prepare(self):return self
        def content(self,q,m):return [{'node_id':'test:01','article_id':'A01','title':'Weekend wardrobe','text':'Three tops.'}]
    monkeypatch.setattr(navigator.retrieval,'Retrieval',UIResults)
    # app config uses real seeded local catalog; ensure it exists without downloading a model.
    from navigator.catalog import build_catalog
    from navigator.config import Config
    build_catalog(ROOT,Config().database)
    monkeypatch.setenv('ENABLE_OPENAI','true')
    monkeypatch.setenv('OPENAI_API_KEY','test-only-no-live-key')
    import navigator.pipeline
    class OfflineModel:
        def __init__(self,cfg):pass
        def interpret(self,q,h):return Intent(route='both',resolved_request=q,content_query=q,product_query=q)
        def filter_relevance(self,q,c,f,fulfillment=None):
            return RelevanceResult(decisions=[RelevanceDecision(candidate_id=x['candidate_id'],keep=True,reason='test') for x in c])
        def answer(self,q,a,p,h,candidates=None, fulfillment=None):
            return Answer(answer='Checked test matches.',citation_ids=[a[0]['article_id']] if a else [],
                          product_ids=[p[0]['product_id']] if p else [])
        def usage(self):return {'input_tokens':0,'output_tokens':0}
    monkeypatch.setattr(navigator.pipeline,'OpenAIModel',OfflineModel)
    import streamlit as st
    st.cache_resource.clear()
    # Private Streamlit settings may override env in a developer Codespace.
    # Keep this test offline even if that workspace contains a real API key.
    import navigator.generation
    def no_client(*args,**kwargs):raise RuntimeError('Offline UI test')
    monkeypatch.setattr(navigator.generation,'make_client',no_client)
    app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=30).run()
    assert not app.exception
    assert len([b for b in app.button if b.key and b.key.startswith('starter-')])==4
    app.button(key='starter-0').click().run()
    assert not app.exception
    # Change preferences after the suggestions were built, then use the packing chip.
    next(s for s in app.selectbox if s.label=='Explore').set_value(mode)
    next(s for s in app.selectbox if s.label=='Size').set_value('L')
    next(n for n in app.number_input if n.label=='Maximum price per item (USD)').set_value(55)
    next(b for b in app.button if b.label=='Apply filters').click().run()
    follow=next(b for b in app.button if b.key and b.key.startswith('follow-') and b.key.endswith('packing'))
    follow.click().run()
    assert not app.exception
    assert len(app.session_state['turns'])==2
    assert app.session_state['last_result']['source_action']
    result=app.session_state['last_result']
    assert result['mode']==mode and app.session_state['output_mode']==mode
    assert bool(result['articles'])==(mode!='products')
    assert bool(result['products'])==(mode!='content')
    assert result['filters']['size']=='L' and result['filters']['max_price']==55
    assert all(v['size']=='L' and v['price_cents']<=5500 for p in result['products'] for v in p['variants'])
    next(b for b in app.button if b.label=='Start over').click().run()
    assert not app.exception and 'last_result' not in app.session_state


def test_existing_session_chips_do_not_restore_old_filters():
    current=Filters(size='L',max_price=55,category='jackets').model_dump()
    old=Filters(size='M',max_price=80,category='shorts').model_dump()
    assert follow_up_filters({'id':'packing','mode':'content','filters':old},current)==current
    category=follow_up_filters({'id':'category-shorts','filters':old},current)
    assert category=={**current,'category':'shorts'}
    budget=follow_up_filters({'id':'budget','filter_patch':{'max_price':40}},current)
    assert budget=={**current,'max_price':40}


def test_product_only_gets_relevance_and_one_grounded_summary(config):
    calls=[]
    class Model:
        def __init__(self,cfg):pass
        def interpret(self,*args):raise AssertionError('Structured action must skip interpretation')
        def filter_relevance(self,q,c,f,fulfillment=None):
            return RelevanceResult(decisions=[RelevanceDecision(candidate_id=x['candidate_id'],keep=True,reason='test') for x in c])
        def answer(self,q,a,p,h,candidates=None, fulfillment=None):
            calls.append((a,p))
            return Answer(answer='These shirts offer a relaxed layer.',product_ids=[p[0]['product_id']])
        def usage(self):return {'input_tokens':30,'output_tokens':10}
    r=Pipeline(SearchDouble(),config,Model).run('Show shirts',mode='products',use_llm=True,
        interpret_request=False,action_filters=Filters(category='shirts',size='M').model_dump())
    assert len(calls)==1 and calls[0][0]==[] and calls[0][1]
    assert r['relevance']['status']=='completed'
    assert r['answer_status']=='generated' and r['answer']['product_ids']
    assert all(v['size']=='M' for p in r['products'] for v in p['variants'])


def test_overview_does_not_claim_absent_result_types():
    from navigator.experience import result_overview,guide_preview
    guides=[{'title':'Choosing summer shirts'}]
    products=[{'category':'shirts'}]
    assert 'shirts' in result_overview(guides,products,'all')
    assert 'Choosing summer shirts' not in result_overview(guides,products,'all')
    assert 'No pieces' in result_overview(guides,[],'all')
    assert 'shirts' in result_overview([],products,'all')
    assert 'guide' not in result_overview([],products,'products')
    assert 'pieces' not in result_overview(guides,[],'content')
    assert len(guide_preview('A long sentence. '*30))<=145
    assert '\n' not in shopper_answer('- One layer.\n- Another layer.',[],[])


def test_reader_keeps_clothing_guidance_and_omits_technical_boilerplate():
    from navigator.experience import guide_text, guide_preview
    source='# Shirt guide\n\nAllow room over a tee. This demo only filters fictional inventory.\n\nCheck the garment care label. Future iterations can add exact material filters.'
    shown=guide_text(source)
    assert 'Allow room over a tee.' in shown and 'Check the garment care label.' in shown
    assert not any(w in shown.lower() for w in ['demo','fictional','future iterations'])
    assert guide_preview(source).startswith('Allow room')


def test_source_rows_show_only_cited_guides_once_and_open_reader():
    from streamlit.testing.v1 import AppTest
    from navigator.config import ROOT
    app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=30).run()
    app.session_state['turns']=[{
        'run_id':'citation-check','query':'What should I pack?', 'mode':'all',
        'answer':{'answer':'Pack three versatile tops [A01].','citation_ids':['A01','A99']},
        'answer_status':'generated','products':[], 'follow_ups':[],
        'articles':[
            {'article_id':'A01','title':'Weekend wardrobe','text':'Three tops.'},
            {'article_id':'A01','title':'Weekend wardrobe','text':'Two bottoms.'},
            {'article_id':'A02','title':'Uncited article','text':'Other guidance.'},
        ],
    }]
    app.run()
    assert not app.exception
    assert [b.label for b in app.button].count('Read the guide: *Weekend wardrobe*')==1
    assert not any('Uncited article' in b.label for b in app.button)
    assert 'Your reading list' not in [s.value for s in app.subheader]
    readers=[b for b in app.button if b.key and b.key.startswith('citation-')]
    assert len(readers)==1
    readers[0].click().run()
    assert not app.exception
    assert any('A compact weekend travel wardrobe' in m.value for m in app.markdown)


def test_read_chip_opens_parent_guide_without_new_request(monkeypatch):
    from streamlit.testing.v1 import AppTest
    from navigator.config import ROOT
    from navigator.experience import guide_action_excerpts
    import navigator.pipeline
    def forbidden(*args,**kwargs):raise AssertionError('Reading an existing guide must not run the pipeline')
    monkeypatch.setattr(navigator.pipeline.Pipeline,'run',forbidden)
    article={'article_id':'A01','title':'Weekend wardrobe','text':'Three tops.'}
    action={'id':'guide-A01','label':'Read: Weekend wardrobe','query':'Explain the advice in Weekend wardrobe.'}
    assert guide_action_excerpts({'id':'guide-A99'},[article])==[]
    assert guide_action_excerpts({'id':'budget'},[article])==[]
    app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=30).run()
    app.session_state['turns']=[{
        'run_id':'read-chip','query':'What should I pack?', 'mode':'all',
        'answer':{'answer':'Pack three versatile tops.','citation_ids':['A01']},
        'answer_status':'generated','products':[], 'follow_ups':[action], 'articles':[article],
    }]
    app.session_state['active_filters']={'category':'shirts','size':'M','in_stock':True}
    app.run()
    app.button(key='follow-read-chipguide-A01').click().run()
    assert not app.exception
    assert len(app.session_state['turns'])==1 and 'pending_action' not in app.session_state
    assert app.session_state['active_filters']['size']=='M'
    assert any('A compact weekend travel wardrobe' in m.value for m in app.markdown)
