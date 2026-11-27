import csv
from navigator.quality_review import acceptance_checks, write_request_review


def record():
    return {'run_id':'r1','case_id':'c1','query':'linen shirts under $80 in M',
        'route':'products','status':'results','answer_status':'generated',
        'products':[{'product_id':'P001','category':'shirts','material':'linen',
            'variants':[{'size':'M','price_cents':7900,'stock':1}]}],
        'articles':[],'answer':{'answer':'An eligible shirt.','citation_ids':[],'product_ids':['P001']},
        'filters':{'category':'shirts'},'fulfillment':{'product_kind':'direct'}}


def test_acceptance_checks_use_expected_constraints_and_ids():
    r=record();case={'expected_route':'products','expected_status':'results','expected_category':'shirts',
        'required_material':'linen','filters':{'category':'shirts','size':'M','max_price':79.99}}
    assert all(acceptance_checks(r,case).values())
    r['products'][0]['variants'][0]['price_cents']=9000
    r['answer']['product_ids']=['P999']
    checked=acceptance_checks(r,case)
    assert checked['expected_constraints'] is False and checked['product_ids'] is False


def test_failed_service_is_not_an_empty_success():
    r=record();r.update(products=[],status='relevance_unavailable',answer_status='unavailable',answer=None)
    checks=acceptance_checks(r,{'expected_route':'products','expected_status':'no_matches','expected_products':False})
    assert checks['product_presence'] is True
    assert checks['outcome'] is False and checks['no_service_failure'] is False


def test_human_review_fields_stay_blank(tmp_path):
    r=record();r['acceptance_checks']={'route':True}
    target=tmp_path/'review.csv';write_request_review(target,[r])
    row=list(csv.DictReader(target.open()))[0]
    assert row['answer']=='An eligible shirt.'
    for field in ('task_success','product_usefulness','answer_supported','citation_usefulness','reviewer','notes','overall_review','reviewed_at','review_scope'):
        assert row[field]==''


def test_overall_review_is_preserved_only_for_same_run(tmp_path):
    target=tmp_path/'review.csv'; r=record(); write_request_review(target,[r])
    with target.open() as f:
        reader=csv.DictReader(f); fields=reader.fieldnames; row=next(reader)
    row.update(overall_review='pass',reviewer='A human',notes='Approved example')
    with target.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerow(row)
    fresh={**r,'run_id':'r2'};write_request_review(target,[r,fresh])
    with target.open() as f: rows=list(csv.DictReader(f))
    assert rows[0]['overall_review']=='pass' and rows[0]['task_success']==''
    assert rows[1]['overall_review']=='' and rows[1]['reviewer']==''


def test_required_attribute_needs_recorded_evidence():
    r=record();case={'expected_route':'products','expected_status':'results','required_product_phrase':'long sleeves'}
    assert not acceptance_checks(r,case)['recorded_attribute']
    r['products'][0]['description']='Button-front shirt with long sleeves.'
    assert acceptance_checks(r,case)['recorded_attribute']
    r['products']=[]
    assert not acceptance_checks(r,case)['recorded_attribute']

