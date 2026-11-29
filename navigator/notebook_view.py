"""Streamlit presentation of shared, executable notebook cells."""
import json
from pathlib import Path
import streamlit as st
from .live_notebooks import request_summary, candidate_rows, response_summary


def cell(code, explanation):
    st.code(code, language='python', wrap_lines=True)
    st.caption(explanation)


def notebook_views(config):
    record = st.session_state.get('last_result')
    with st.container(border=True, key='live-understand'):
        st.subheader('Understand')
        st.caption('Traceability & debugging · Inspect how the question was interpreted, filters were applied, and products and source guides were selected.')
        st.caption('These cells read the completed request record without rerunning the search or making additional model calls.')
        if record:
            st.markdown('**Results for:** ' + record.get('display_query', record['query']))
            st.caption(f"Run {record['run_id'][:8]} · {record['created_at']}")
        else:
            st.info('Ask the shopper a question. This notebook will display that request’s actual outputs.')
        st.markdown('**Interpret the request**')
        cell('from navigator.live_notebooks import request_summary\nrequest_summary(record)',
             'Reads the intent, resolved request and filters recorded by the application.')
        if record:
            summary = request_summary(record)
            st.markdown('**Resolved request:** ' + str(summary['resolved_request']))
            st.table([
                {'Output': 'Route', 'Value': str(summary['route'])},
                {'Output': 'Active filters', 'Value': json.dumps(summary['applied_filters'])},
                {'Output': 'Product search filters', 'Value': json.dumps(summary['product_search_filters'])},
                {'Output': 'Category / fulfillment', 'Value': str(summary['category_action']) + ' / ' + str((summary['fulfillment'] or {}).get('product_kind'))},
                {'Output': 'Retrieval / intent', 'Value': str(summary['retrieval_method']) + ' / ' + str(summary['intent_strategy'])},
            ])
        st.markdown('**Retrieve and check relevance**')
        cell('from navigator.live_notebooks import candidate_rows\ncandidate_rows(record)',
             'Candidates and recorded model decisions. Similarity is a ranking signal, not a probability or evaluation score.')
        if record:
            rows = candidate_rows(record)
            if rows:
                for row in rows:
                    st.markdown('**' + row['Decision'] + ' · ' + row['Candidate'] + '**')
                    st.caption(f"{row['Type']} · {row['ID']} · similarity {row['Similarity'] if row['Similarity'] is not None else 'not recorded'}")
                    st.write(row['Recorded reason'])
            else:
                st.write('No retrieval candidates for this request. Outcome: ' + record['status'])
        st.markdown('**Evidence and execution**')
        cell('from navigator.live_notebooks import response_summary\nresponse_summary(record)',
             'Shows supplied evidence IDs and recorded operational measurements; retries may add underlying API attempts.')
        if record:
            result = response_summary(record)
            st.caption('Guide evidence: ' + (', '.join(result['guide_ids']) or 'None') +
                       ' · Products: ' + (', '.join(result['product_ids']) or 'None'))
            st.table([{'Stage': k.replace('_', ' '), 'Time (ms)': v}
                      for k, v in result['stage_ms'].items()] or [{'Stage': 'No timed stages', 'Time (ms)': 0}])
            st.write(f"Pipeline: {(result['total_ms'] or 0)/1000:.2f}s · Input tokens: {result['tokens'].get('input_tokens', 0)} · Output tokens: {result['tokens'].get('output_tokens', 0)}")
            st.caption('Pipeline timing excludes app startup, model/index initialization and browser rendering. A cold start can take longer.')
            st.caption('Model: ' + str(result['model']) + ' · Application calls: ' + json.dumps(result['application_calls']))
            st.download_button('Download this request record', json.dumps(record, indent=2),
                               file_name='request.json', mime='application/json')

    st.markdown('[Trace implementations](https://github.com/justingrantswanson/ai-shopping-assistant/blob/main/navigator/live_notebooks.py)')


def live_lab(assistant, config, *, comparisons=False):
    """One app session: shopper and Understand share last_result."""
    st.html('''<style>
    .stMainBlockContainer{max-width:1280px;padding:1rem 1rem 2rem!important;}
    [data-testid="stHeader"]{display:none;}
    .st-key-live-layout > [data-testid="stLayoutWrapper"] > [data-testid="stHorizontalBlock"]{gap:1.4rem;}
    @media(min-width:801px){
      .st-key-live-layout > [data-testid="stLayoutWrapper"] > [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:first-child{position:sticky;top:1rem;align-self:flex-start;}
    }
    /* Decorative device shell around the shopper only; notebook panels stay outside. */
    [data-testid="stLayoutWrapper"]:has(> .st-key-live-shopper){
        position:relative;box-sizing:border-box;width:100%;max-width:420px;margin:0 auto;
        /* Size the device from its column width, including when the notebooks stack below it. */
        flex:0 0 auto;min-height:0;aspect-ratio:1 / 2;
        border:7px solid #252a34;border-radius:42px;padding:24px 5px 15px;background:#fff;
        box-shadow:0 0 0 1px #596170,0 12px 28px rgba(28,36,52,.12);}
    [data-testid="stLayoutWrapper"]:has(> .st-key-live-shopper)::before{
        content:"";position:absolute;top:9px;left:50%;transform:translateX(-50%);
        width:62px;height:6px;border-radius:99px;background:#252a34;pointer-events:none;}
    [data-testid="stLayoutWrapper"]:has(> .st-key-live-shopper)::after{
        content:"";position:absolute;bottom:5px;left:50%;transform:translateX(-50%);
        width:88px;height:4px;border-radius:99px;background:#252a34;pointer-events:none;}
    .st-key-live-shopper{height:100%;min-height:0;overflow-y:auto;background:#fff;border:0!important;border-radius:27px;}
    .st-key-live-shopper > [data-testid="stLayoutWrapper"]:has(> .st-key-shopper-header){position:sticky;top:0;z-index:20;background:#fff;min-height:68px;}
    .st-key-live-shopper .st-key-shopper-header{position:sticky!important;top:0;left:auto;right:auto;
        width:100%;padding:.5rem 0!important;min-height:68px;z-index:10;}
    .st-key-live-shopper .shopper-brand small{font-size:.68rem;}
    .st-key-live-shopper .shopper-brand strong{font-size:1rem;}
    .st-key-live-shopper .shopper-mark{width:34px;height:34px;}
    .st-key-live-shopper .shopper-welcome{font-size:.95rem;}
    .st-key-live-shopper .st-key-starters{flex-direction:column;}
    .st-key-live-shopper [data-testid="stChatInput"]{position:sticky;bottom:0;}
    .st-key-live-understand{background:#fff;}
    .st-key-live-understand h3{font-size:1.2rem;}
    .st-key-live-understand table{font-size:.8rem;table-layout:fixed;width:100%;}
    .st-key-live-understand td{overflow-wrap:anywhere;}
    .st-key-live-understand pre{font-size:.77rem;}
    @media(max-width:800px){
      .st-key-live-layout > [data-testid="stLayoutWrapper"] > [data-testid="stHorizontalBlock"]{flex-direction:column;}
      .st-key-live-layout > [data-testid="stLayoutWrapper"] > [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]{position:static;width:100%!important;flex:1 1 100%!important;min-width:0;}
      [data-testid="stLayoutWrapper"]:has(> .st-key-live-shopper){border-width:6px;border-radius:36px;padding:22px 3px 14px;box-shadow:0 0 0 1px #596170,0 6px 14px rgba(28,36,52,.08);}
      .stMainBlockContainer{padding:.5rem!important;}
    }
    </style>''')
    with st.container(key='live-layout'):
        left, right = st.columns([.4, .6], gap='large')
        with left:
            with st.container(border=True, key='live-shopper'):
                assistant()
        with right:
            record = st.session_state.get('last_result')
            if comparisons and (not record or record.get('catalog_comparison')):
                from .compare_view import comparison_notebooks
                comparison_notebooks(config, record)
            else:
                notebook_views(config)
    # Trusted, static client code. No question, SQL or result enters this script.
    view = "compare-notebooks" if comparisons else "live-notebooks"
    bridge = Path(__file__).with_name("notebook_embed.html").read_text(encoding="utf-8")
    st.html(bridge.replace("__NOTEBOOK_VIEW__", view), unsafe_allow_javascript=True)
