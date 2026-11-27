"""Regression: duplicate-category saturation and a packing chip that lost products."""
from navigator.retrieval import category_diverse_candidates
from navigator.pipeline import Pipeline
from navigator.schema import Filters
from navigator.catalog import products_satisfy_filters
from navigator.experience import PACKING_CHECKLIST_QUERY, follow_up_candidates, follow_up_filters
from test_core import config, SearchDouble
from test_relevance import ModelDouble


def test_duplicate_category_flood_does_not_hide_deeper_candidates():
    rows=[{'product_id':f'S{i}','category':'shorts','score':1-i*.01,'variants':[{'size':'M'}]} for i in range(10)]
    rows += [{'product_id':'T','category':'tops','score':.8},
             {'product_id':'J','category':'jackets','score':.7},
             {'product_id':'B','category':'trousers','score':.6},
             {'product_id':'H','category':'shirts','score':.5},
             {'product_id':'K','category':'knitwear','score':.4}]
    chosen=category_diverse_candidates(rows,5)
    assert [r['product_id'] for r in chosen]==['S0','T','J','B','H']
    assert chosen[0] is rows[0]  # Keep original facts, variants and ranking.


def test_single_category_fills_available_slots_without_duplicates():
    rows=[{'product_id':str(i),'category':'shorts'} for i in range(8)]
    assert category_diverse_candidates(rows,5)==rows[:5]
    assert category_diverse_candidates(rows,0)==[]
    assert category_diverse_candidates([],5)==[]


class SearchSpy(SearchDouble):
    def __init__(self): self.searches=[]
    def products(self,query,eligible,*,diversify=False):
        self.searches.append((eligible,diversify))
        return category_diverse_candidates(eligible,5) if diversify else eligible[:5]


def run(config,query,*,mode='all',previous=None,source_action=None,action_filters=None,keep=True):
    model=ModelDouble(config); model.keep_products=keep
    search=SearchSpy()
    r=Pipeline(search,config,lambda _:model).run(query,use_llm=True,mode=mode,
        previous_filters=previous,source_action=source_action,action_filters=action_filters)
    return r,model,search


def test_broad_requests_diversify_before_relevance_but_category_filter_is_preserved(config):
    r,m,s=run(config,'What should I pack for a weekend away?',previous={'size':'M','max_price':80})
    assert s.searches[0][1] and len({p['category'] for p in r['products']})>1
    assert r['product_selection']['strategy']=='category_coverage_v1'
    assert len(r['retrieved_products'])<=5 and len(m.answer_input[1])<=5
    assert products_satisfy_filters(r['products'],Filters(size='M',max_price=80))
    r,m,s=run(config,'What should I pack for a weekend away?',previous={'category':'shorts','size':'M'})
    assert not s.searches[0][1] and {p['category'] for p in r['products']}=={'shorts'}


def test_packing_chip_searches_both_and_obeys_current_mode_and_filters(config):
    action=next(a for a in follow_up_candidates('weekend',[],[],Filters(),'all') if a['id']=='packing')
    assert action['query']==PACKING_CHECKLIST_QUERY
    current={'size':'M','max_price':80}
    r,m,s=run(config,action['query'],source_action={'id':'packing'},action_filters=follow_up_filters(action,current))
    assert r['route']=='both' and r['intent_strategy']=='server_action'
    assert r['products'] and r['articles'] and m.calls==['relevance','generation']
    assert products_satisfy_filters(r['products'],Filters(size='M',max_price=80))
    r,m,s=run(config,action['query'],mode='content',source_action={'id':'packing'})
    assert r['articles'] and not r['products'] and not s.searches


def test_diversity_never_backfills_relevance_rejects_or_relaxes_budget(config):
    r,m,s=run(config,'What should I pack for a weekend away?',keep=False)
    assert r['retrieved_products'] and not r['products'] and not m.answer_input[1]
    r,m,s=run(config,PACKING_CHECKLIST_QUERY,previous={'max_price':1})
    assert not s.searches and not r['products'] and r['filters']['max_price']==1


def test_care_still_does_not_search_for_products(config):
    r,m,s=run(config,'How should I care for knitwear?')
    assert r['route']=='guides' and not s.searches and not r['products']
