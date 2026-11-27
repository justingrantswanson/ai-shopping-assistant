"""Contracts, failure handling and routing: deterministic tests, not quality scores."""
import json
import pytest
from navigator.pipeline import Pipeline
from navigator.filters import explicit_filters
from navigator.schema import Intent, Answer, RelevanceResult, RelevanceDecision, Filters
from navigator.relevance import candidate_records, validate_decisions
from navigator.generation import OpenAIModel
from test_core import config, SearchDouble
from test_openai import sdk_client, sdk_response


class ModelDouble:
    route = 'both'
    keep_products = True
    keep_guides = True
    def __init__(self, config):
        self.calls = []
        self.answer_input = None
    def interpret(self, query, history):
        self.calls.append('interpret')
        return Intent(route=self.route,resolved_request=query,content_query=query,product_query=query,
                      filters=explicit_filters(query),
                      clarification_question='Which item do you mean?' if self.route=='clarify' else None)
    def filter_relevance(self, request, candidates, filters, fulfillment=None):
        self.calls.append('relevance')
        return RelevanceResult(decisions=[RelevanceDecision(candidate_id=c['candidate_id'],
            keep=self.keep_products if c['kind']=='product' else self.keep_guides, reason='Test classification') for c in candidates])
    def answer(self, query, articles, products, history, candidates=None, fulfillment=None):
        self.calls.append('generation')
        self.answer_input=(articles,products,candidates)
        return Answer(answer='Checked matches.',citation_ids=[a['article_id'] for a in articles],
                      product_ids=[p['product_id'] for p in products])
    def usage(self):
        return {'input_tokens':100*len(self.calls),'output_tokens':20*len(self.calls)}


def engine(config, **attributes):
    model = ModelDouble(config)
    for k,v in attributes.items():setattr(model,k,v)
    return Pipeline(SearchDouble(),config,lambda _:model), model


@pytest.mark.parametrize('route,mode,guides,products',[
    ('guides','all',True,False),('products','all',False,True),('both','all',True,True),
    ('both','content',True,False),('both','products',False,True),
    ('guides','products',False,False),('products','content',False,False),
])
def test_routes_intersect_user_mode(config,route,mode,guides,products):
    pipeline,model=engine(config,route=route)
    result=pipeline.run('Show shirts',mode=mode,use_llm=True)
    assert bool(result['articles'])==guides and bool(result['products'])==products
    if not guides and not products:
        assert result['status']=='mode_excluded' and model.calls==['interpret']
    else:
        assert model.calls==['interpret','relevance','generation']


@pytest.mark.parametrize('route',['clarify','out_of_scope'])
def test_non_search_routes_make_no_search_or_answer_call(config,route):
    pipeline,model=engine(config,route=route)
    result=pipeline.run('Question',use_llm=True)
    assert result['status']==route and result['response_message']
    assert not result['articles'] and not result['products'] and not result['follow_ups']
    assert model.calls==['interpret']


@pytest.mark.parametrize('products,guides',[(True,False),(False,True),(False,False)])
def test_rejects_never_reach_answer_cards_or_chips(config,products,guides):
    pipeline,model=engine(config,keep_products=products,keep_guides=guides)
    result=pipeline.run('Find shirts and guidance',use_llm=True)
    assert result['retrieved_products'] and result['retrieved_articles']
    assert bool(result['products'])==products and bool(result['articles'])==guides
    if products or guides:
        a,p,actions=model.answer_input
        assert a==result['articles'] and p==result['products']
        if not products:assert not any(c['id'].startswith('category-') for c in actions)
        if not guides:assert not any(c['id'].startswith('guide-') for c in actions)
    else:
        assert model.answer_input is None and result['status']=='no_matches'
        assert result['answer_status']=='no_matches' and not result['follow_ups']


def test_sql_empty_skips_relevance_and_generation_and_preserves_filters(config):
    pipeline,model=engine(config,route='products')
    result=pipeline.run('jackets under $5 size M',use_llm=True)
    assert result['status']=='no_matches' and result['relevance']['status']=='no_candidates'
    assert result['filters']['max_price']==4.99 and result['filters']['size']=='M'
    assert model.calls==['interpret']
    assert [a['id'] for a in result['follow_ups']]==['clear-budget']


@pytest.mark.parametrize('failure',['raise','missing','duplicate','unknown'])
def test_failed_or_invalid_check_withholds_candidates_and_generation(config,failure):
    pipeline,model=engine(config)
    def broken(q,c,f,fulfillment=None):
        model.calls.append('relevance')
        if failure=='raise':raise RuntimeError('unavailable')
        ids=[x['candidate_id'] for x in c]
        ids=ids[:-1] if failure=='missing' else ids+[ids[0]] if failure=='duplicate' else ids[:-1]+['product:P999']
        return RelevanceResult(decisions=[RelevanceDecision(candidate_id=i,keep=True,reason='test') for i in ids])
    model.filter_relevance=broken
    result=pipeline.run('shirts',use_llm=True)
    assert result['status']=='relevance_unavailable'
    assert result['relevance']['status']=='unavailable'
    assert result['retrieved_products'] and not result['products'] and not result['articles']
    assert not result['answer'] and not result['follow_ups'] and model.answer_input is None
    assert 'try again' in result['response_message'].lower()
    assert result['usage']['input_tokens']==200


def test_paid_access_off_does_not_display_raw_candidates_in_shopper(config):
    pipeline,model=engine(config)
    result=pipeline.run('shirts',use_llm=False,relevance_filter=True)
    assert result['status']=='unavailable' and not result['products'] and not result['articles']
    assert model.calls==[] and result['usage']['input_tokens']==0


def test_explicit_baseline_bypasses_gate_and_is_labelled(config):
    pipeline,model=engine(config)
    result=pipeline.run('shirts',use_llm=True,interpret_request=False,relevance_filter=False)
    assert result['relevance']['status']=='disabled_baseline'
    assert result['status']=='baseline' and model.calls==['generation']


def test_variant_facts_and_order_are_preserved(config):
    pipeline,model=engine(config,route='products')
    result=pipeline.run('shirts size M under $80',use_llm=True)
    assert result['products']==result['retrieved_products']
    assert all(v['size']=='M' and v['price_cents']<8000 for p in result['products'] for v in p['variants'])
    assert result['stage_calls']=={'interpret':1,'relevance':1,'generation':1}
    assert sum(x['input_tokens'] for x in result['stage_usage'].values())==result['usage']['input_tokens']


def test_guide_decisions_use_chunk_ids_and_do_not_keep_other_chunks():
    from navigator.relevance import apply_decisions
    articles=[{'node_id':'n1','article_id':'A01','title':'Guide','text':'Useful'},
              {'node_id':'n2','article_id':'A01','title':'Guide','text':'Unhelpful'}]
    result=RelevanceResult(decisions=[RelevanceDecision(candidate_id='guide:n1',keep=True,reason='answers'),
        RelevanceDecision(candidate_id='guide:n2',keep=False,reason='topic only')])
    kept,_=apply_decisions(result,articles,[])
    assert kept==articles[:1]


def test_sdk_relevance_schema_ids_are_bounded_and_request_contains_facts():
    from jsonschema import validate,ValidationError
    seen=[]
    data={'decisions':{'product:P001':{'keep':False,'reason':'Wrong material'}}}
    model=OpenAIModel(client=sdk_client(sdk_response(json.dumps(data)),seen),config=__import__('navigator.config',fromlist=['Config']).Config())
    candidates=[{'candidate_id':'product:P001','kind':'product','material':'cotton'}]
    result=model.filter_relevance('linen shirt',candidates,Filters())
    assert not result.decisions[0].keep
    schema=seen[0]['text']['format']['schema']
    validate(data,schema)
    for bad in ({'decisions':{}},{'decisions':{'product:P999':{'keep':True,'reason':'bad'}}}):
        with pytest.raises(ValidationError):validate(bad,schema)
    payload=json.loads(seen[0]['input'][1]['content'])
    assert payload['candidates'][0]['material']=='cotton'
    assert payload['resolved_request']=='linen shirt'
    assert model.usage()['input_tokens']==100


def test_human_metrics_are_not_invented_and_errors_are_excluded():
    from navigator.relevance_evaluation import labelled_metrics
    records=[{'run_id':'r','relevance':{'status':'completed','decisions':[
        {'candidate_id':'p1','keep':True},{'candidate_id':'p2','keep':False},
        {'candidate_id':'p3','keep':False}]}},
        {'run_id':'error','relevance':{'status':'unavailable','decisions':[]}}]
    empty=labelled_metrics(records,[])
    assert empty['baseline_precision'] is None and empty['approved_precision'] is None
    labels=[{'run_id':'r','candidate_id':i,'human_relevant':v,'reviewer':'Test reviewer'}
            for i,v in [('p1','true'),('p2','false'),('p3','true')]]
    actual=labelled_metrics(records,labels)
    assert actual['approved_precision']==1 and actual['baseline_precision']==pytest.approx(2/3)
    assert actual['relevant_candidate_rejection_rate']==.5 and actual['candidate_label_coverage']==1
    with pytest.raises(ValueError):labelled_metrics(records,labels+labels)


@pytest.mark.parametrize('prompt,route',[
    ('What should I pack for a weekend away?','both'),
    ('Help me dress for a casual dinner','both'),
    ('Find shirts under $80','products'),
    ('How should I care for knitwear?','guides'),
])
def test_exact_starters_skip_only_intent(config,prompt,route):
    pipeline,model=engine(config)
    result=pipeline.run(prompt,use_llm=True,previous_filters={'size':'M','category':'shirts'})
    assert result['intent_strategy']=='server_starter' and result['route']==route
    assert model.calls==['relevance','generation']
    assert result['filters']['size']=='M' and result['filters']['category']=='shirts'
    assert result['relevance']['status']=='completed'
    if route=='guides':assert not result['products']
    if route=='products':assert not result['articles'] and result['filters']['max_price']==79.99


def test_modified_starter_still_uses_model_and_starter_mode_is_respected(config):
    pipeline,model=engine(config,route='guides')
    result=pipeline.run('How should I care for knitwear? Also find me a coat.',use_llm=True)
    assert result['intent_strategy']=='openai' and model.calls[0]=='interpret'
    pipeline,model=engine(config)
    result=pipeline.run('How should I care for knitwear?',use_llm=True,mode='products')
    assert result['status']=='mode_excluded' and model.calls==[]
    pipeline,model=engine(config,keep_guides=False)
    result=pipeline.run('How should I care for knitwear?',use_llm=True)
    assert result['status']=='no_matches' and model.calls==['relevance']
