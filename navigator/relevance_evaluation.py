"""Compare raw and approved candidates from the SAME retrieval; labels stay external."""
import csv
from datetime import datetime, timezone
from .catalog import read_csv


def review_rows(records):
    rows=[]
    for record in records:
        decisions={d['candidate_id']:d for d in record['relevance']['decisions']}
        for kind,items,key in [('guide',record['retrieved_articles'],'node_id'),
                               ('product',record['retrieved_products'],'product_id')]:
            for item in items:
                cid=kind+':'+item[key]
                decision=decisions.get(cid)
                rows.append({'run_id':record['run_id'],'question':record['resolved_request'],
                    'candidate_id':cid,'kind':kind,'title':item.get('title',item.get('name','')),
                    'evidence':item.get('text',item.get('description','')),
                    'material':item.get('material',''),'color':item.get('color',''),
                    'kept':decision['keep'] if decision else '',
                    'reason':decision['reason'] if decision else '',
                    'human_relevant':'','reviewer':'','notes':''})
    return rows


def labelled_metrics(records, labels):
    # Only complete, valid runs can contribute to relevance quality measurements.
    # An outage must not improve precision merely by hiding every product.
    valid={r['run_id']:r for r in records if r['relevance']['status']=='completed'}
    judgments={}
    for row in labels:
        if row.get('human_relevant') not in ('true','false') or not row.get('reviewer','').strip():
            continue
        key=(row['run_id'],row['candidate_id'])
        if key in judgments:raise ValueError('Duplicate human judgment')
        judgments[key]=row['human_relevant']=='true'
    total=labelled=relevant=kept=kept_relevant=rejected_relevant=0
    for r in valid.values():
        for d in r['relevance']['decisions']:
            total+=1
            value=judgments.get((r['run_id'],d['candidate_id']))
            if value is None:continue
            labelled+=1; relevant+=int(value)
            kept+=int(d['keep']); kept_relevant+=int(d['keep'] and value)
            rejected_relevant+=int(not d['keep'] and value)
    return {'candidate_label_coverage':labelled/total if total else None,
        'labelled_candidates':labelled,
        'baseline_precision':relevant/labelled if labelled else None,
        'approved_precision':kept_relevant/kept if kept else None,
        'relevant_candidate_rejection_rate':rejected_relevant/relevant if relevant else None,
        'note':'Human-labelled candidate subset only; not whole-catalog recall. Empty denominators are null.'}


def run_relevance_evaluation(pipeline, limit=None):
    cases=read_csv(pipeline.config.root/'data/relevance_requests.csv')
    if limit:cases=cases[:limit]
    records=[]
    for case in cases:
        record=pipeline.run(case['query'],mode=case['mode'],use_llm=True,
                            interpret_request=True,relevance_filter=True)
        record['question_id']=case['question_id']
        record['draft_expected_route']=case['expected_route']
        record['draft_route_match']=record['route']==case['expected_route'] if record['intent_strategy']=='openai' else None
        records.append(record)
    return {'schema_version':1,'created_at':datetime.now(timezone.utc).isoformat(),
        'scope':'Live intent routing and relevance filtering; baseline and approved sets share retrieved candidates.',
        'label_status':'AI-assisted route expectations; human candidate relevance review pending.',
        'question_count':len(records),'records':records,'human_metrics':labelled_metrics(records,[]),
        'limitations':'No personalization or business ranking. Filtering cannot find candidates retrieval missed. Same-model generation/judging is not independent validation.'}


def write_review_csv(path,records):
    rows=review_rows(records)
    fields=list(rows[0]) if rows else ['run_id','question','candidate_id','kind','title','evidence','material','color','kept','reason','human_relevant','reviewer','notes']
    with path.open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(rows)
