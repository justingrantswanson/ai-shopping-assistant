"""Knowledge Navigator: a small, inspectable content + product discovery demo."""
import json
import os
import re
from pathlib import Path
import pandas as pd
import streamlit as st
from navigator.config import Config
from navigator.catalog import read_csv
from navigator.schema import Filters, CATEGORIES, SIZES
from navigator.experience import (STARTERS, product_name, product_price, ordered_variants,
                                  shopper_answer, result_overview, guide_text, follow_up_filters,
                                  guide_action_excerpts)

COMPARE = st.query_params.get("view", "") in {"compare", "compare-notebooks"}
CRADLE = st.query_params.get("view", "") == "cradle"
VERSION_NAME = "Cradle" if CRADLE else "Shopping Assistant 2.0" if COMPARE else "Shopping Assistant 1.0"
FEATURE_NAME = "Garment Care & Condition History" if CRADLE else "Find & Compare Products" if COMPARE else "Find Products & Get Style Advice"

st.set_page_config(page_title=VERSION_NAME+" — "+FEATURE_NAME, page_icon="✳", layout="wide")
CONFIG = Config()
ROOT = CONFIG.root

# Load only named private app settings; never display API keys.
try:
    for key in ("OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_JUDGE_MODEL", "OPENAI_REASONING_EFFORT", "ENABLE_OPENAI",
                "OPENAI_INPUT_USD_PER_MILLION", "OPENAI_OUTPUT_USD_PER_MILLION",
                "JUDGE_INPUT_USD_PER_MILLION", "JUDGE_OUTPUT_USD_PER_MILLION", "ENABLE_LIVE_EVALUATION"):
        if key in st.secrets:
            os.environ[key] = str(st.secrets[key])
except FileNotFoundError:
    pass


@st.cache_resource(show_spinner=False)
def engine():
    from navigator.retrieval import Retrieval
    from navigator.pipeline import Pipeline
    return Pipeline(Retrieval(CONFIG).prepare(), CONFIG)


def linked_document(text, source_path):
    """Keep repository-relative documentation links usable in the embedded reader."""
    def replace(match):
        target = match.group(1)
        if target.startswith(('#', '/', 'https://', 'http://', 'mailto:')):
            return match.group(0)
        file_part, separator, anchor = target.partition('#')
        try:
            relative = (source_path.parent / file_part).resolve().relative_to(ROOT.resolve())
        except ValueError:
            return match.group(0)
        url = 'https://github.com/justingrantswanson/ai-shopping-assistant/blob/main/' + relative.as_posix()
        return '](' + url + (separator + anchor if separator else '') + ')'
    return re.sub(r'\]\(([^)]+)\)', replace, text)


def show_notebook(filename):
    path = ROOT / "notebooks" / filename
    notebook = json.loads(path.read_text())
    st.caption("An executed walkthrough with saved outputs. Reading this page makes no model calls.")
    st.download_button("Download notebook", path.read_bytes(), filename, "application/x-ipynb+json")
    show_code = st.toggle("Show Python code", value=False, key='code-'+filename)
    for cell in notebook["cells"]:
        content = "".join(cell["source"])
        if cell["cell_type"] == "markdown":
            st.markdown(linked_document(content, path))
        elif cell["cell_type"] == "code":
            if show_code:
                st.code(content, language="python")
            for output in cell.get("outputs", []):
                if output.get("output_type") == "stream":
                    st.text("".join(output.get("text", [])))
                elif "text/html" in output.get("data", {}):
                    st.html("".join(output["data"]["text/html"]))
                elif "text/plain" in output.get("data", {}):
                    st.text("".join(output["data"]["text/plain"]))


def shopper_styles():
    st.html("""<style>
    .stMainBlockContainer {max-width:1040px;padding-top:7rem;padding-bottom:5rem;}
    [data-testid="stBottomBlockContainer"] {max-width:1040px;margin-inline:auto;}
    [data-testid="stHeader"] {display:none;}
    .st-key-shopper-header {position:fixed;top:0;left:0;right:0;width:100%;z-index:999;
        box-sizing:border-box;min-height:80px;padding:.85rem max(1rem,calc((100vw - 944px)/2));
        background:#ffffff;border-bottom:1px solid #e8ecf2;}
    .shopper-brand {display:flex;align-items:center;gap:.75rem;line-height:1.3;}
    .shopper-mark {display:grid;place-items:center;width:42px;height:42px;border-radius:13px;
        color:#2563eb;background:#eff5ff;border:1px solid #dce8fc;flex-shrink:0;font-size:1.4rem;}
    .shopper-brand strong {display:block;font-size:1.1rem;font-weight:650;letter-spacing:-.02em;color:#233044;}
    .shopper-brand small {display:block;font-size:.78rem;color:#748094;margin-top:.15rem;}
    .st-key-reset-chat button {width:44px;height:44px;border:0;background:transparent;color:#64748b;}
    .st-key-reset-chat button:hover {background:#f1f5fb;color:#2563eb;}
    .st-key-reset-chat button p {position:absolute;width:1px;height:1px;overflow:hidden;
        clip:rect(0,0,0,0);white-space:nowrap;}
    [data-testid="stSidebar"] {margin-top:80px;height:calc(100% - 80px);}
    h1,h2,h3 {font-family:inherit!important;letter-spacing:-.025em;color:#233044;}
    [data-testid="stChatMessage"] {background:transparent;padding:.5rem 0;gap:0;}
    [data-testid="stChatMessageAvatarUser"], [data-testid="stChatMessageAvatarAssistant"],
        [data-testid="stChatMessageAvatarCustom"], [data-testid="stChatMessage"] > [aria-hidden="true"] {display:none;}
    [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
        background:#eff5ff;border:1px solid #dce8fc;border-radius:20px 20px 5px 20px;
        padding:.85rem 1.1rem;max-width:85%;width:fit-content;margin-left:auto;}
    .shopper-welcome, [class*="st-key-answer-copy-"] {background:#fff;border:1px solid #e8ecf2;
        border-radius:20px;padding:1.1rem 1.25rem;box-shadow:0 2px 6px #23304405;}
    .shopper-welcome {font-size:1.05rem;line-height:1.65;color:#516075;margin-bottom:.35rem;}
    [class*="st-key-answer-copy-"] {gap:.35rem;}
    [data-testid="stButton"] button {border-radius:12px;min-height:44px;}
    .st-key-starters {padding:.4rem 0 1rem;}
    .st-key-starters button, .st-key-followups button {text-align:left;background:#fff;
        border:1px solid #dfe5ee;border-radius:999px;justify-content:flex-start;padding:.55rem 1rem;
        color:#516075;box-shadow:0 1px 2px #23304406;}
    .st-key-starters button:hover, .st-key-followups button:hover {border-color:#a5bffa;
        background:#f6f9ff;color:#1d4ed8;}
    [data-testid="stButton"] button:focus-visible {outline:2px solid #2563eb;outline-offset:3px;}
    [data-testid="stExpander"] {border-color:#e8ecf2;border-radius:14px;}
    [data-testid="stExpander"] summary p {font-size:.85rem;color:#64748b;}
    [class*="st-key-product-card-"] [data-testid="stImage"] img {border-radius:12px;
        height:176px;width:100%;object-fit:contain;background:#f5f6f8;}
    [class*="st-key-product-card-"] [data-testid="stMarkdown"] p {font-size:.94rem;line-height:1.35;}
    [class*="st-key-product-card-"] [data-testid="stMarkdown"]:has(strong) p {
        height:2.6em;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;}
    [class*="st-key-source-citations-"] {gap:0;}
    [class*="st-key-citation-row-"] button {padding:.2rem 0;background:transparent;border:0;
        justify-content:flex-start;color:#748094;text-align:left;}
    [class*="st-key-citation-row-"] button p {font-size:.85rem;line-height:1.55;white-space:normal;}
    [class*="st-key-citation-row-"] button em {font-style:normal;color:#2563eb;
        text-decoration:underline;text-underline-offset:3px;text-decoration-color:#b4c9f4;}
    [class*="st-key-product-tray-"] {scroll-snap-type:x proximity;}
    [class*="st-key-product-card-"] {scroll-snap-align:start;}
    [data-testid="stChatMessage"] h3 {font-size:1.15rem;font-weight:600;margin-top:.4rem;}
    [data-testid="stChatInput"] {border-radius:24px;border:1px solid #dfe5ee;background:#fff;
        box-shadow:0 3px 16px #23304408;}
    [data-testid="stChatInput"] > div {border-radius:inherit;background:#fff;}
    @media(max-width:640px){.stMainBlockContainer{padding:6.25rem 1rem 5rem;}
        [data-testid="stBottomBlockContainer"]{padding-inline:1rem;}
        .st-key-shopper-header{padding:.7rem 1rem;}.shopper-brand small{font-size:.72rem;}
        .shopper-welcome,[class*="st-key-answer-copy-"]{padding:.9rem 1rem;border-radius:16px;}
        .st-key-starters button,.st-key-followups button{padding:.5rem .85rem;}
        .st-key-starters button p,.st-key-followups button p{font-size:.9rem;}}
    </style>""")


@st.dialog("A closer look", width="large")
def product_details(product, run_id):
    left, right = st.columns([1,1])
    with left:
        st.image(str(ROOT / 'assets' / (product['category']+'.webp')), width='stretch')
    with right:
        st.subheader(product_name(product))
        st.write(product['description'])
        st.write(f"{product['color'].title()} · {product['material'].title()}")
        variants = ordered_variants(product)
        selected = st.selectbox('Size', range(len(variants)),
            format_func=lambda i:variants[i]['size'], key='detail-'+run_id+product['product_id'])
        variant = variants[selected]
        st.markdown(f"### ${variant['price_cents']/100:.2f}")
        st.write('Available' if variant['stock'] > 0 else 'Unavailable')


@st.dialog("Wardrobe guide", width="large")
def article_details(article, excerpts):
    # Read only manifest-owned files; no generated URLs or arbitrary file paths.
    source = next((s for s in read_csv(ROOT / 'data' / 'sources.csv')
                   if s['article_id'] == article['article_id']), None)
    if source:
        path = (ROOT / 'data' / source['path']).resolve()
        if path.is_relative_to((ROOT / 'data').resolve()) and path.is_file():
            st.markdown(guide_text(path.read_text()))
            return
    st.subheader(article['title'])
    for excerpt in excerpts:
        st.write(guide_text(excerpt['text']))


def show_result(record, *, latest=False):
    with st.container(key='answer-copy-'+record['run_id'], gap='small'):
        if record.get('response_message'):
            st.write(record['response_message'])
        elif record['answer']:
            notice = f"I don't have {record['missing_catalog_category']} in this catalog. " if record.get('missing_catalog_category') else ''
            st.markdown(notice + shopper_answer(record['answer']['answer'], record['articles'], record['products']))
        else:
            if record.get('missing_catalog_category'):
                st.write(f"I don't have {record['missing_catalog_category']} in this catalog.")
            st.write(result_overview(record['articles'], record['products'], record['mode']))
            if record['products'] and record['answer_status'] not in {'disabled','generated'}:
                st.caption('The written answer is temporarily unavailable. You can still explore the checked matches.')
        cited = set(record.get('comparison_guide_ids', (record.get('answer') or {}).get('citation_ids', [])))
        grouped = {}
        for article in record['articles']:
            if article['article_id'] in cited:
                grouped.setdefault(article['article_id'], []).append(article)
        if grouped:
            with st.container(key='source-citations-'+record['run_id'], gap=None):
                for aid, excerpts in grouped.items():
                    with st.container(key='citation-row-'+record['run_id']+aid, gap=None):
                        title = re.sub(r'([\\`*_{}\[\]()<>#!|])', r'\\\1', excerpts[0]['title'])
                        if st.button('Read the guide: *'+title+'*', key='citation-'+record['run_id']+aid,
                                     type='tertiary', help='Read '+excerpts[0]['title']):
                            article_details(excerpts[0], excerpts)
    if record.get('sql_result') and st.query_params.get("view") != "compare-notebooks":
        from navigator.comparison_response import visible_output
        from navigator.compare_view import table_rows
        with st.expander("See the calculation"):
            rows = table_rows(visible_output(record['sql_result']))
            if rows:
                st.dataframe(rows, hide_index=True)
            else:
                st.write("No matching rows.")
    if record['products']:
        if record.get('budget_comparison'):
            st.subheader('Newly available' if record['budget_comparison']['added'] else 'Outside the new budget')
        elif record.get('catalog_comparison'):
            st.subheader('Matching pieces to explore')
        else:
            st.subheader('Pieces to pair with it' if record.get('fulfillment',{}).get('product_kind')=='companions' else 'Pieces to explore')
        with st.container(key='product-tray-'+record['run_id'], horizontal=True, wrap=False, gap='medium'):
            for i, product in enumerate(record['products']):
                with st.container(width=210, gap='small', key='product-card-'+record['run_id']+str(i)):
                    st.image(str(ROOT / 'assets' / (product['category']+'.webp')), width='stretch')
                    st.markdown('**'+product_name(product)+'**')
                    st.caption(product['color'].title()+' · '+product['material'].title())
                    st.write(product_price(product))
                    if st.button('View details', key='product-'+record['run_id']+product['product_id'], width='stretch'):
                        product_details(product, record['run_id'])
    if latest and record.get('follow_ups'):
        st.caption('Keep exploring')
        with st.container(key='followups', horizontal=True, gap='small'):
            for action in record['follow_ups']:
                if st.button(action['label'], key='follow-'+record['run_id']+action['id']):
                    excerpts = guide_action_excerpts(action, record['articles'])
                    if excerpts:
                        article_details(excerpts[0], excerpts)
                    elif not action['id'].startswith('guide-'):
                        st.session_state['pending_action'] = {**action, 'parent_run_id':record['run_id']}
                        st.rerun()


def reset_conversation():
    for key in ('turns','history','active_filters','last_result','pending_action','filter_revision','output_mode'):
        st.session_state.pop(key, None)


def execute_request(query, action=None):
    try:
        with st.spinner('Finding guidance and pieces for you…'):
            allow_paid = os.getenv('ENABLE_OPENAI','false').lower() == 'true' and CONFIG.api_key_configured
            pipeline = engine()
            previous = st.session_state.get('active_filters', {})
            history = st.session_state.get('history', [])
            mode = st.session_state.get('output_mode', 'all')
            enabled = allow_paid and st.session_state.get('use_answers', True)
            record = None
            if COMPARE and enabled and not action and query not in STARTERS:
                from navigator.catalog_comparisons import CatalogModel, compare_request
                record = compare_request(query, previous, history, st.session_state.get('turns', []),
                                         CONFIG, CatalogModel(CONFIG), pipeline.retrieval.version, mode,
                                         retrieval=pipeline.retrieval, method=st.session_state.get('retrieval_method', 'basic'))
            if record is None:
                record = pipeline.run(query, method=st.session_state.get('retrieval_method','basic'),
                    mode=mode, previous_filters=previous,
                    action_filters=follow_up_filters(action,previous) if action else None,
                    history=history, use_llm=enabled, interpret_request=True, relevance_filter=True,
                    source_action={'id':action['id'],'parent_run_id':action['parent_run_id']} if action else None)
        record['display_query'] = action['label'] if action else query
        st.session_state['last_result'] = record
        st.session_state['turns'] = (st.session_state.get('turns',[]) + [record])[-8:]
        st.session_state['active_filters'] = record['filters']
        st.session_state['filter_revision'] = st.session_state.get('filter_revision',0)+1
        history = st.session_state.get('history',[]) + [{'role':'user','content':query}]
        if record['answer']:
            history.append({'role':'assistant','content':record['answer']['answer']})
        elif record.get('response_message'):
            history.append({'role':'assistant','content':record['response_message']})
        st.session_state['history'] = history[-6:]
    except Exception as error:
        st.error('The search could not finish. Please try again or start a new conversation.')
        import logging
        logging.exception('Search failed: %s', type(error).__name__)
        return False
    return True


def assistant():
    shopper_styles()
    with st.container(key='shopper-header', horizontal=True, wrap=False, horizontal_alignment='distribute', vertical_alignment='center'):
        st.html(f'''<div class="shopper-brand"><span class="shopper-mark" aria-hidden="true">✦</span>
            <div><small>{VERSION_NAME}</small><strong>{FEATURE_NAME.replace('&', '&amp;')}</strong></div></div>''', width='content')
        st.button('Start over', icon=':material/refresh:', key='reset-chat', type='tertiary',
                  help='Start a new conversation', on_click=reset_conversation)
    action = st.session_state.pop('pending_action',None)
    if action:
        execute_request(action['query'],action)
    turns = st.session_state.get('turns',[])
    if not turns:
        welcome = ('Find pieces, compare prices, or see how many options fit your size and budget. What would you like to compare?' if COMPARE else 'I can recommend clothing, explain product details, and share styling and care guidance. What are you looking for today?')
        st.html(f'<div class="shopper-welcome">{welcome}</div>')
        from navigator.catalog_comparisons import STARTERS as compare_starters
        with st.container(key='starters', horizontal=True, gap='small'):
            for i, prompt in enumerate(compare_starters if COMPARE else STARTERS):
                if st.button(prompt, key='starter-'+str(i)):
                    if execute_request(prompt): st.rerun()
    current = Filters.model_validate(st.session_state.get('active_filters',{}))
    summary = [current.size and 'Size '+current.size, current.category and current.category.title(),
               current.max_price is not None and f'Up to ${current.max_price:g}']
    label = 'Refine your search' + (' · '+ ' · '.join(str(x) for x in summary if x) if any(summary) else '')
    with st.expander(label):
        revision = st.session_state.get('filter_revision',0)
        with st.form('filters-'+str(revision)):
            cols=st.columns(3)
            size=cols[0].selectbox('Size',['Any',*SIZES],index=0 if not current.size else SIZES.index(current.size)+1)
            category_options=['Any',*CATEGORIES]
            if current.category and current.category not in CATEGORIES:
                category_options.append(current.category)
            category=cols[1].selectbox('Category',category_options,
                index=category_options.index(current.category or 'Any'),
                format_func=lambda c:c.title() + (' — not in this catalog' if c != 'Any' and c not in CATEGORIES else ''))
            budget=cols[2].number_input('Maximum price per item (USD)', min_value=0.0, value=float(current.max_price or 0),step=5.0,help='Use 0 for no price limit.')
            mode=st.selectbox('Explore',['all','content','products'],index=['all','content','products'].index(st.session_state.get('output_mode','all')),
                              format_func=lambda x:{'all':'Guides, answers & pieces','content':'Guides & answers','products':'Pieces only'}[x])
            stock=st.checkbox('Available sizes only',value=current.in_stock)
            if st.form_submit_button('Apply filters'):
                st.session_state['active_filters']=Filters(size=None if size=='Any' else size,
                    category=None if category=='Any' else category,max_price=budget if budget else None,in_stock=stock).model_dump()
                st.session_state['output_mode']=mode
                st.session_state['filter_revision']=revision+1
                st.rerun()
        st.caption('Your result selection applies to typed questions and prompt suggestions. Filters apply to your next request; a message or suggestion with a specific size, price or category updates that preference. Start over clears everything.')
    for i, record in enumerate(turns):
        with st.chat_message('user'):
            st.write(record.get('display_query',record['query']))
        with st.chat_message('assistant',avatar='✳'):
            show_result(record,latest=i==len(turns)-1)
    if not (os.getenv('ENABLE_OPENAI','false').lower() == 'true' and CONFIG.api_key_configured):
        st.caption('The assistant is temporarily unavailable. Please try again later.')
    prompt = st.chat_input('Ask about a product or compare options…' if COMPARE else 'Ask about a product, outfit, or occasion…',max_chars=1500)
    if prompt:
        if execute_request(prompt): st.rerun()


def diagnostics():
    st.title('Conversation diagnostics')
    st.caption('Developer settings and traces stay out of the shopping view. Changes apply to the next request.')
    st.selectbox('Content retrieval',['basic','window'],key='retrieval_method')
    st.checkbox('Enable OpenAI routing, relevance checks and answers',value=True,key='use_answers')
    st.caption('Paid calls require the private ENABLE_OPENAI setting and API key. General searches use intent → retrieval → relevance → answer. Exact starters and the packing-checklist action skip intent; Read-guide chips open locally. Broad product searches select across categories before relevance checking. Missing or failed checks withhold results. Raw retrieval remains available in the technical notebook and baseline benchmark.')
    record=st.session_state.get('last_result')
    if record:
        if record.get('relevance'):
            st.write('Route:',record.get('route'),' · Relevance:',record['relevance']['status'])
            if record['relevance'].get('decisions'):
                st.dataframe(pd.DataFrame(record['relevance']['decisions']),hide_index=True,width='stretch')
        st.json(record)
        st.download_button('Download response trace',json.dumps(record,indent=2),'response.json','application/json')
    else:
        st.info('Submit a request in the assistant to inspect its trace.')


def relevance_evaluation_view():
    packing_path = ROOT / 'results' / 'packing-coverage-smoke.json'
    if packing_path.exists():
        packing_report = json.loads(packing_path.read_text())
        st.subheader('Packing coverage and follow-up routing · flow v4')
        st.caption(packing_report['description'] + ' ' + packing_report['timing_note'])
        st.write(f"{sum(packing_report['checks'].values())}/{len(packing_report['checks'])} functional checks passed")
        st.caption('The same-query similarity-only baseline returned five shorts. Broad searches now select across categories from up to 60 eligible candidates, then check at most five products for relevance. No display quota or extra model call.')
        st.dataframe(pd.DataFrame([{'Case':r['case_id'], 'Route':r['route'],
            'Product categories':', '.join(dict.fromkeys(p['category'] for p in r['products'])) or 'None',
            'Products':len(r['products']), 'Guide chunks':len(r['articles']),
            'Model calls':sum(r['stage_calls'].values()),
            'Total (s)':round(r['latency_ms']/1000,2)} for r in packing_report['records']]),
            hide_index=True,width='stretch')
        with st.expander('Inspect packing coverage checks and traces'):
            st.json(packing_report)
        st.download_button('Download packing regression',packing_path.read_bytes(),
                           'packing-coverage-smoke.json','application/json')
    category_path = ROOT / 'results' / 'category-final-smoke.json'
    if category_path.exists():
        category_report = json.loads(category_path.read_text())
        st.subheader('Category switching and companion suggestions · v3')
        st.caption(category_report['description'] + ' ' + category_report['timing_note'])
        st.write(f"{sum(category_report['checks'].values())}/{len(category_report['checks'])} functional checks passed")
        st.dataframe(pd.DataFrame([{'Case':r['case_id'], 'Request':r['query'],
            'Model':r['model_id'], 'Effort':r['reasoning_effort'], 'Outcome':r['status'],
            'Product type':r['fulfillment']['product_kind'], 'Products':len(r['products']),
            'Total (s)':round(r['latency_ms']/1000,2)} for r in category_report['records']]),
            hide_index=True,width='stretch')
        with st.expander('Inspect category and companion checks'):
            st.json(category_report)
        st.download_button('Download category regression',category_path.read_bytes(),
                           'category-final-smoke.json','application/json')
    regression_path = ROOT / 'results' / 'cold-weather-smoke.json'
    if regression_path.exists():
        regression = json.loads(regression_path.read_text())
        st.subheader('Cold-weather and latency regression')
        st.caption(regression['description'] + ' ' + regression['timing_note'])
        st.dataframe(pd.DataFrame([{'Request':r['query'], 'Outcome':r['status'],
            'Products':len(r['products']), 'Guide chunks':len(r['articles']),
            'Intent':r['intent_strategy'], 'Model calls':sum(r['stage_calls'].values()),
            'Total (ms)':r['latency_ms']} for r in regression['records']]),
            hide_index=True,width='stretch')
        with st.expander('Inspect regression expectations and traces'):
            st.json(regression)
        st.download_button('Download cold-weather regression',regression_path.read_bytes(),
                           'cold-weather-smoke.json','application/json')
    st.subheader('Historical relevance-v1 smoke test')
    path = ROOT / 'results' / 'relevance-smoke.json'
    if not path.exists():
        st.info('The new relevance filter has no live evaluation export yet. The evaluation notebook explains the smoke test and human review.')
        return
    report = json.loads(path.read_text())
    st.caption(report['scope'])
    rows = [{'Request':r['query'],'Route':r['route'],'Outcome':r['status'],
        'Candidates':r['relevance']['candidate_count'],'Approved':r['relevance']['approved_count'],
        'Check (ms)':r['stage_ms'].get('relevance'),
        'Check input tokens':r.get('stage_usage',{}).get('relevance',{}).get('input_tokens'),
        'Total (ms)':r['latency_ms']} for r in report['records']]
    st.dataframe(pd.DataFrame(rows),hide_index=True,width='stretch')
    st.caption('Candidate removal counts are observed behavior, not quality scores. Review retained and removed evidence before claiming an improvement. API errors are separate outcomes.')
    st.write(report['label_status'])
    st.json(report['human_metrics'])
    st.download_button('Download relevance runs',path.read_bytes(),'relevance-runs.json','application/json')
    review_path=path.with_suffix('.review.csv')
    if review_path.exists():
        st.download_button('Download candidate review sheet',review_path.read_bytes(),'relevance-review.csv','text/csv')
    with st.expander('Inspect relevance decisions'):
        selected=st.selectbox('Relevance run',range(len(report['records'])),
            format_func=lambda i:report['records'][i]['query'])
        st.json(report['records'][selected])


def portfolio_evaluation_view():
    folder = ROOT / 'results' / 'portfolio'
    comparison_path = folder / 'retrieval-comparison.json'
    acceptance_path = folder / 'acceptance.json'
    if not comparison_path.exists() or not acceptance_path.exists():
        return False
    report = json.loads(comparison_path.read_text())
    acceptance = json.loads(acceptance_path.read_text())
    if not report.get('complete') or not acceptance.get('complete'):
        st.info('The saved evaluation is incomplete. No final comparison is shown yet.')
        return True
    human_path = folder / 'human-review.json'
    human = json.loads(human_path.read_text()) if human_path.exists() else {'decisions': []}
    reviews = {d['run_id']: d for d in human['decisions']}
    sleeve_path = folder / 'sleeve-regression.json'
    sleeve = json.loads(sleeve_path.read_text()) if sleeve_path.exists() else {'records': []}
    approved = sum(d['overall_review'] == 'pass' for d in reviews.values())
    sleeve_passed = sum(bool(r.get('acceptance_checks')) and all(r['acceptance_checks'].values()) for r in sleeve['records'])
    frame = pd.json_normalize(report['records'])
    st.info('Decision: keep basic retrieval. The small paired experiment found no clear overall advantage for sentence-window retrieval.')
    cols = st.columns(3)
    cols[0].metric('Examples approved by reviewer', f"{approved}/{len(acceptance['records'])}")
    cols[1].metric('Sleeve follow-up checks passed', f"{sleeve_passed}/{len(sleeve['records'])}")
    cols[2].metric('Answers scored by TruLens', f"{int((frame['judge_status']=='measured').sum())}/{len(frame)}")
    st.caption('Different evidence sets, not one combined accuracy score. Example 12 was corrected and technically verified; its revised output has not received human approval.')
    findings_tab, examples_tab, evidence_tab = st.tabs(['Retrieval comparison', 'Shopper examples', 'Usage & evidence'])
    with findings_tab:
        st.subheader('Same questions, two retrieval methods')
        st.write(f"{report['question_count']} fixed content questions, one answer per method. The original queries, dataset and models were held constant; intent rewriting and live relevance filtering were disabled to isolate retrieval.")
        averages = frame.groupby('method')[['expected_source_recall','context_relevance','groundedness','answer_relevance']].mean()
        summary = averages.rename(index={'basic':'Basic','window':'Sentence window'}).rename(columns={
            'expected_source_recall':'Draft expected-source recall', 'context_relevance':'Context relevance',
            'groundedness':'Groundedness', 'answer_relevance':'Answer relevance'}).T
        st.dataframe(summary.round(3), width='stretch')
        st.caption('Scores use a 0–1 scale. The three quality scores are OpenAI judgments through TruLens; expected-source labels are AI-assisted drafts. These are not human accuracy scores.')
        st.write('Both methods found the expected source in all six questions. Window scored slightly higher on groundedness; basic scored higher on answer relevance. One groundedness difference appears to be a judge segmentation artifact. This sample does not justify switching the default.')
        with st.expander('Read paired answers and judge reasons'):
            question_ids = list(dict.fromkeys(r['question_id'] for r in report['records']))
            qid = st.selectbox('Question', question_ids,
                format_func=lambda q: q+' · '+next(r['query'] for r in report['records'] if r['question_id']==q))
            for col, method in zip(st.columns(2), ('basic','window')):
                r = next(r for r in report['records'] if r['question_id']==qid and r['method']==method)
                with col:
                    st.markdown('**'+('Basic' if method=='basic' else 'Sentence window')+'**')
                    st.write((r.get('answer') or {}).get('answer') or r.get('response_message'))
                    st.caption('Sources: '+', '.join(dict.fromkeys(a['title'] for a in r['articles'])))
                    st.json({k:r.get(k) for k in ('context_relevance','groundedness','answer_relevance','judge_reasons')}, expanded=False)
        st.caption('This recorded comparison predates the sleeve-description correction. Its results are preserved; the four-case follow-up below covers the corrected catalog.')
    with examples_tab:
        st.subheader('Read the 13 shopper examples')
        st.write(f"The original set contains seven reused flow-v4 requests and six additional cases. The six new cases passed {acceptance['new_case_pass_count']}/{acceptance['new_case_count']} case checks; the reused set passed {sum(acceptance['reused_functional_checks'].values())}/{len(acceptance['reused_functional_checks'])} assertions. These counts describe functional checks, not relevance accuracy.")
        selected = st.selectbox('Shopper example', range(len(acceptance['records'])),
            format_func=lambda i:f"{i+1}. {acceptance['records'][i]['query']}")
        original = acceptance['records'][selected]
        review = reviews.get(original['run_id'], {})
        r = original
        revised = next((x for x in sleeve['records'] if x['case_id']==original['case_id']), None)
        if revised:
            st.caption('Original review: change requested. The corrected output is shown below; it remains awaiting human review.')
            r = revised
            with st.expander('Original response, before the correction'):
                st.write((original.get('answer') or {}).get('answer') or original.get('response_message'))
        else:
            st.caption('Human review: '+('Approved overall' if review.get('overall_review')=='pass' else 'Not reviewed')+'. Detailed rubric and candidate labels were not rated.')
        st.markdown('**Request**')
        st.write(r['query'])
        st.markdown('**Saved response**')
        st.write((r.get('answer') or {}).get('answer') or r.get('response_message') or 'No written answer was saved.')
        if r['products']:
            st.dataframe(pd.DataFrame([{'Product':product_name(p),'Category':p['category'].title(),
                'Material':p['material'],'Eligible price':product_price(p),
                'Eligible sizes':', '.join(dict.fromkeys(v['size'] for v in p['variants']))} for p in r['products']]),
                hide_index=True,width='stretch')
        else:
            st.caption('No products returned in this saved response.')
        cited = set((r.get('answer') or {}).get('citation_ids', []))
        titles = list(dict.fromkeys(a['title'] for a in r['articles'] if a['article_id'] in cited))
        if titles:
            st.markdown('**Cited guides:** '+ '; '.join(titles))
        st.caption(f"Recorded response time: {r['latency_ms']/1000:.2f} s · outcome: {r['status']} · run: {r['run_id']}")
        with st.expander('Filters, source evidence and trace'):
            st.json(r, expanded=False)
        st.subheader('What changed after review')
        st.write('Thirty existing fictional shirt, knitwear and jacket records now explicitly describe long sleeves. No products were added and the relevance rules were not loosened. All four targeted cases passed, including refusing an unsupported exact sleeve measurement.')
        if sleeve['records']:
            st.dataframe(pd.DataFrame([{'Request':x['query'],'Products':len(x['products']),
                'Checks':'Passed' if x.get('acceptance_checks') and all(x['acceptance_checks'].values()) else 'Failed'} for x in sleeve['records']]),hide_index=True,width='stretch')
    with evidence_tab:
        st.subheader('Response time and model usage')
        timing = frame.groupby('method')['latency_ms'].median().div(1000).rename(index={'basic':'Basic','window':'Sentence window'})
        st.dataframe(timing.rename('Median application time (s)').round(3),width='stretch')
        st.caption('Controlled comparison only: excludes startup, offline judging, intent rewriting and live relevance checks. Individual full-flow times appear in Shopper examples; no production latency guarantee is established.')
        usage_rows=[]
        for prefix,label in [('usage','Application answers'),('judge_usage','Offline TruLens evaluator')]:
            usage_rows.append({'Work':label,'Input tokens':int(frame[f'{prefix}.input_tokens'].fillna(0).sum()),
                'Output tokens':int(frame[f'{prefix}.output_tokens'].fillna(0).sum())})
        st.dataframe(pd.DataFrame(usage_rows),hide_index=True,width='stretch')
        st.caption('Measured tokens for this 12-answer experiment only. Dollar cost is unknown because rates were not configured. Evaluator work is offline, not part of every shopper request.')
        st.write('Saved verification: 94 offline checks passed after the catalog correction; 15 focused checks passed after the answer-instruction fix; 14 UI interaction checks passed after the visual refresh. These overlapping suites are not additive. The earlier real-BGE integration check is preserved separately.')
        with st.expander('Findings, limitations and provenance'):
            results_doc = ROOT / 'docs' / 'evaluation-results.md'
            if results_doc.exists(): st.markdown(linked_document(results_doc.read_text(), results_doc))
        for name,label,mime in [('retrieval-comparison.json','Download retrieval comparison','application/json'),
                ('acceptance.json','Download original shopper traces','application/json'),
                ('sleeve-regression.json','Download corrected sleeve traces','application/json'),
                ('review-packet.md','Download original evidence packet','text/markdown'),
                ('human-review.json','Download recorded human decisions','application/json'),
                ('request-review.csv','Download optional detailed review sheet','text/csv'),
                ('candidate-review.csv','Download optional candidate-label sheet','text/csv')]:
            path=folder/name
            if path.exists(): st.download_button(label,path.read_bytes(),name,mime,key='portfolio-'+name)
    return True


def evaluation():
    st.title("Evaluation")
    st.write("What we measured, what changed, and why basic retrieval remains the default.")
    if portfolio_evaluation_view():
        with st.expander('Earlier development checks'):
            relevance_evaluation_view()
        with st.expander('Historical retrieval-only baseline'):
            historical_retrieval_evaluation()
    else:
        relevance_evaluation_view()
        historical_retrieval_evaluation()


def historical_retrieval_evaluation():
    st.subheader('Basic vs sentence-window retrieval baseline')
    st.write("Compare basic chunks and sentence windows on the same test requests, with a fixed product search pipeline.")
    st.caption('The historical baseline below predates intent routing and relevance filtering. It does not measure the new shopper flow.')
    path = ROOT / "results" / "latest.json"
    if not path.exists():
        st.info("No benchmark has been run yet. The evaluation notebook explains how to create a measured export.")
        return
    report = json.loads(path.read_text())
    st.caption(f"{report['question_count']} draft test requests · {report['repeats']} repeat(s) · {report['created_at']}")
    st.info("AI-assisted test labels need human review. This small synthetic benchmark is a development check, not a claim of production quality.")
    frame = pd.json_normalize(report["records"])
    metrics = ["expected_source_recall", "product_constraints_pass", "product_result_presence_correct",
               "context_relevance", "groundedness", "answer_relevance"]
    summary = frame.groupby("method")[metrics].mean(numeric_only=False)
    summary["median_latency_ms"] = frame.groupby("method")["latency_ms"].median()
    st.dataframe(summary.rename(columns={"expected_source_recall":"Draft source recall",
        "product_constraints_pass":"Product filter pass", "product_result_presence_correct":"Result presence",
        "context_relevance":"Context relevance", "groundedness":"Groundedness", "answer_relevance":"Answer relevance",
        "median_latency_ms":"Median latency (ms)"}), width="stretch")
    st.caption("Blank scores mean not measured. Source recall checks whether expected article IDs appear; it does not assess answer quality. Latency excludes model/index initialization.")
    if not report["judge_enabled"]:
        st.warning("OpenAI answers and the TruLens triad have not been evaluated in this export.")
    st.download_button("Download full benchmark", path.read_bytes(), "benchmark.json", "application/json")
    st.download_button("Download results table", frame.to_csv(index=False), "benchmark.csv", "text/csv")
    with st.expander("Inspect an individual run"):
        labels = [f"{r['question_id']} · {r['method']} · {r['query']}" for r in report["records"]]
        selected = st.selectbox("Run", range(len(labels)), format_func=lambda i:labels[i])
        st.json(report["records"][selected])
    st.caption("This earlier export is retained for provenance. The measured portfolio comparison and human-review packet are shown above when available.")


def architecture():
    st.title("How Knowledge Navigator works")
    st.write("Purpose: help a visitor move from a question to useful guidance and eligible products, while making the supporting evidence inspectable.")
    st.image(str(ROOT / "docs" / "architecture.svg"))
    st.table(pd.DataFrame([
        ("Prepare content", "LlamaIndex", "Load guides; split basic chunks or individual sentences with neighboring context."),
        ("Represent meaning", "BGE small English v1.5", "Convert indexed text and each query into 384-number vectors; no training occurs."),
        ("Find evidence", "LlamaIndex SimpleVectorStore", "Compare vectors in separate basic, window and product indexes."),
        ("Enforce product constraints", "SQLite", "Filter actual variant rows for price, size and stock before ranking."),
        ("Understand intent", "Python / OpenAI Responses API", "Exact starters and the packing-checklist action use server-owned intent; other text uses the model. Read-guide chips open locally."),
        ("Cover broad requests", "LlamaIndex + Python", "Rank up to 60 eligible products; select the best per category, then fill to five before relevance checking. Category-specific searches keep top-five similarity ranking."),
        ("Check candidate relevance", "OpenAI + Python", "One batched keep/reject call; exact ID coverage; only approved evidence reaches the answer/UI."),
        ("Answer", "OpenAI Responses API", "Summarize approved results and choose allowed follow-up actions."),
        ("Inspect quality", "TruLens + Python + pytest", "Optional triad judgments, deterministic checks and exported run traces."),
        ("Present", "Streamlit", "Assistant, notebook readers and evaluation views. Public portfolio layout and hosting are pending."),
    ], columns=["Stage", "System", "Purpose"]))
    architecture_doc = ROOT / 'docs' / 'architecture.md'
    st.markdown(linked_document(architecture_doc.read_text(), architecture_doc))
    sources = read_csv(ROOT / "data" / "sources.csv")
    st.subheader("Source manifest")
    st.dataframe(pd.DataFrame(sources), hide_index=True, width="stretch")
    for source in sources:
        with st.expander(f"[{source['article_id']}] {source['title']}"):
            st.markdown((ROOT / "data" / source["path"]).read_text())
    st.subheader("Future iterations")
    st.write("Human-reviewed relevance labels and real sources; evaluate category coverage on a larger catalog; hybrid retrieval and reranking; auto-merging as another controlled experiment; persistent storage; authenticated access and rate limits for paid calls.")


views = {"assistant":assistant, "build":lambda:show_notebook("01_build.ipynb"), "evaluation":evaluation,
         "evaluate-notebook":lambda:show_notebook("02_evaluate.ipynb"), "architecture":architecture, "diagnostics":diagnostics}
from navigator.notebook_view import live_lab
views['live-notebooks'] = lambda: live_lab(assistant, CONFIG)
views['compare'] = assistant
views['compare-notebooks'] = lambda: live_lab(assistant, CONFIG, comparisons=True)
if CRADLE:
    from cradle.view import run as cradle_workspace
    views['cradle'] = cradle_workspace
requested = st.query_params.get("view", "")
if requested in views:
    views[requested]()
else:
    labels = {"Assistant":"assistant", "Build notebook":"build", "Evaluation":"evaluation",
              "Evaluation notebook":"evaluate-notebook", "Architecture & sources":"architecture", "Conversation diagnostics":"diagnostics"}
    with st.sidebar:
        st.markdown("## ✳ Knowledge Navigator")
        selected = st.radio("Explore the project", list(labels))
    views[labels[selected]]()

