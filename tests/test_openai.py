"""Exercise the actual SDK serialization with an in-memory HTTP transport; no paid calls."""
import json
from types import SimpleNamespace
import httpx
import pytest
from openai import OpenAI
from navigator.config import Config
from navigator.generation import OpenAIModel, ModelUnavailable
from navigator.schema import Answer


def sdk_response(text, *, status='completed', refusal=False):
    content = [{'type':'refusal','refusal':'Test refusal'}] if refusal else [
        {'type':'output_text','text':text,'annotations':[]}]
    return {'id':'resp_test', 'object':'response', 'created_at':0, 'status':status,
            'model':'gpt-6.1-terra', 'output':[{'id':'msg_test', 'type':'message',
             'role':'assistant','status':'completed','content':content}],
            'usage':{'input_tokens':100,'output_tokens':20,'total_tokens':120},
            'error':None, 'incomplete_details':{'reason':'max_output_tokens'} if status=='incomplete' else None}


def sdk_client(payload, seen):
    def respond(request):
        seen.append(json.loads(request.content))
        assert str(request.url) == 'https://api.openai.com/v1/responses'
        return httpx.Response(200, json=payload)
    return OpenAI(api_key='test-only-no-live-key', max_retries=0,
                  http_client=httpx.Client(transport=httpx.MockTransport(respond)))


def test_structured_answer_and_transport():
    seen=[]
    answer={'answer':'Pack three tops [A01].','citation_ids':['A01'],'product_ids':[], 'insufficient_evidence':False}
    model=OpenAIModel(Config(), client=sdk_client(sdk_response(json.dumps(answer)),seen))
    result=model.answer('What should I pack?', [{'article_id':'A01','text':'Pack three tops.'}],[],[])
    assert result.answer == answer['answer']
    request=seen[0]
    assert request['store'] is False and request['reasoning']=={'effort':'none'}
    assert request['max_output_tokens']==4096 and 'temperature' not in request
    fmt=request['text']['format']
    assert fmt['strict'] and fmt['schema']['additionalProperties'] is False
    assert set(fmt['schema']['required'])==set(Answer.model_fields)
    assert model.usage()=={'input_tokens':100,'output_tokens':20}


@pytest.mark.parametrize('status,refusal', [('incomplete',False),('completed',True)])
def test_refused_or_incomplete_output_is_withheld_but_usage_counted(status, refusal):
    seen=[]
    model=OpenAIModel(Config(),client=sdk_client(sdk_response('{}',status=status,refusal=refusal),seen))
    with pytest.raises(ModelUnavailable): model.answer('Question',[],[],[])
    assert model.usage()['output_tokens']==20


def test_invalid_answer_ids_are_withheld_but_usage_counted():
    model=OpenAIModel(Config(),client=sdk_client(sdk_response(json.dumps({
        'answer':'Use this [A99].','citation_ids':['A99']})),[]))
    with pytest.raises(ValueError): model.answer('Question',[{'article_id':'A01'}],[],[])
    assert model.usage()['input_tokens']==100


def test_answer_contract_uses_guide_ids_not_retrieval_node_ids():
    from jsonschema import validate, ValidationError
    seen=[]
    answer={'answer':'Check the care label.','citation_ids':['A06'],
            'product_ids':[],'follow_up_ids':[],'insufficient_evidence':False}
    model=OpenAIModel(Config(),client=sdk_client(sdk_response(json.dumps(answer)),seen))
    articles=[{'node_id':'content_basic:00015','article_id':'A06',
               'title':'Reading a garment care label','text':'Check the label.','score':.8},
              {'node_id':'content_basic:00029','article_id':'A06',
               'title':'Reading a garment care label','text':'Follow its instructions.'}]
    model.answer('Care advice?',articles,[],[])
    request=seen[0]
    schema=request['text']['format']['schema']
    assert schema['properties']['citation_ids']['items']['enum']==['A06']
    payload=json.loads(request['input'][1]['content'])
    assert all(set(a)=={'article_id','title','text'} for a in payload['articles'])
    validate(answer,schema)
    for bad in ('content_basic:00015','A99'):
        with pytest.raises(ValidationError):validate({**answer,'citation_ids':[bad]},schema)
    for field in ('product_ids','follow_up_ids'):
        with pytest.raises(ValidationError):validate({**answer,field:['invented']},schema)


def test_reference_allowlists_are_per_request_and_support_product_only():
    from jsonschema import validate, ValidationError
    seen=[]
    answer={'answer':'Explore these shirts.','citation_ids':[], 'product_ids':['P001'],
            'follow_up_ids':['category-shirts'],'insufficient_evidence':False}
    model=OpenAIModel(Config(),client=sdk_client(sdk_response(json.dumps(answer)),seen))
    product={'product_id':'P001','category':'shirts','material':'cotton'}
    model.answer('Shirts',[],[product],[],[{'id':'category-shirts'}])
    schema=seen[0]['text']['format']['schema']
    validate(answer,schema)
    assert schema['properties']['citation_ids']['maxItems']==0
    assert schema['properties']['product_ids']['items']['enum']==['P001']
    assert schema['properties']['follow_up_ids']['items']['enum']==['category-shirts']
    for field,value in [('citation_ids','A06'),('product_ids','P002'),('follow_up_ids','invented')]:
        with pytest.raises(ValidationError):validate({**answer,field:[value]},schema)
    # A subsequent request must not inherit identifiers from the first one.
    answer2={**answer,'answer':'No matching pieces.','product_ids':[],
             'follow_up_ids':[],'insufficient_evidence':True}
    model.client=sdk_client(sdk_response(json.dumps(answer2)),seen)
    model.answer('Nothing matches',[],[],[])
    schema2=seen[1]['text']['format']['schema']
    validate(answer2,schema2)
    assert all(schema2['properties'][f]['maxItems']==0 for f in ('citation_ids','product_ids','follow_up_ids'))


def test_intent_nullable_filters_are_required_in_api_schema():
    seen=[]
    intent={'route':'products','resolved_request':'linen shirts under $80 size M','clarification_question':None,'content_query':'linen shirts','product_query':'linen shirts','filters':{
        'max_price':79.99,'size':'M','category':'shirts','in_stock':True}}
    model=OpenAIModel(Config(),client=sdk_client(sdk_response(json.dumps(intent)),seen))
    result=model.interpret('linen shirts under $80 size M',[])
    assert result.filters.max_price==79.99
    schema=seen[0]['text']['format']['schema']['$defs']['Filters']
    assert set(schema['required'])=={'max_price','size','category','in_stock'}
    assert all('default' not in x for x in schema['properties'].values())


def test_missing_key_is_actionable_and_no_client_created(monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY',raising=False)
    with pytest.raises(ModelUnavailable,match='OPENAI_API_KEY'):
        OpenAIModel(Config()).interpret('shirts',[])


def test_trulens_provider_uses_bounded_responses_transport():
    from navigator.judge_provider import ResponsesJudgeProvider
    from trulens.feedback.output_schemas import BaseFeedbackResponse
    seen=[]
    provider=ResponsesJudgeProvider(model_engine='gpt-6.1-terra',
        client=sdk_client(sdk_response('{"score": 2}'),seen))
    # This is the real TruLens provider plus OpenAI SDK, not a replacement for the provider.
    result=provider._create_chat_completion(prompt='Score evidence',response_format=BaseFeedbackResponse,
                                            temperature=0,seed=123,max_tokens=999999)
    assert result.score==2
    assert seen[0]['max_output_tokens']==4096
    assert 'seed' not in seen[0] and 'temperature' not in seen[0] and 'max_tokens' not in seen[0]
    assert provider.token_usage()=={'input_tokens':100,'output_tokens':20}


def test_judge_preserves_partial_scores_and_spent_tokens():
    from navigator.evaluation import OpenAIJudge
    class Provider:
        calls=0
        def token_usage(self):return {'input_tokens':self.calls*10,'output_tokens':self.calls*5}
        def context_relevance_with_cot_reasons(self,*args):self.calls+=1;return 1.0,{'reason':'test'}
        def groundedness_measure_with_cot_reasons(self,*args):self.calls+=1;raise ValueError('test')
        def relevance_with_cot_reasons(self,*args):self.calls+=1;return .5,{'reason':'test'}
    result=OpenAIJudge(Config(),provider=Provider()).score({'query':'test',
        'articles':[{'text':'test'}],'products':[],'answer':{'answer':'test'}})
    assert result['context_relevance']==1 and result['groundedness'] is None
    assert result['answer_relevance']==.5 and result['judge_status']=='partial_failure'
    assert result['judge_usage']=={'input_tokens':30,'output_tokens':15}
