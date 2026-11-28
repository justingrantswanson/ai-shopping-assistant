"""Streamlit presentation of shared, executable notebook cells."""
import json
import os
from pathlib import Path
import streamlit as st
from .live_notebooks import (METRICS, request_summary, candidate_rows, response_summary,
                             check_response, evaluate_once, previous_evaluation)


def cell(code, explanation):
    st.code(code, language='python', wrap_lines=True)
    st.caption(explanation)


def notebook_views(config):
    record = st.session_state.get('last_result')
    with st.container(border=True, key='live-understand'):
        st.subheader('01 · Understand')
        st.caption('Live notebook view · code cells read the completed request record. They do not rerun the search.')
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

    with st.container(border=True, key='live-evaluate'):
        st.subheader('02 · Evaluate')
        st.caption('Same request · automated checks plus optional TruLens model judgments. Separate from the saved benchmark below.')
        if record:
            st.markdown('**Evaluating:** ' + record.get('display_query', record['query']))
            st.caption('Run ' + record['run_id'][:8])
        st.markdown('**Check catalog and response integrity**')
        cell('from navigator.live_notebooks import check_response\ncheck_response(record, config.root)',
             'Compares results with source catalog records and applied constraints. No extra model calls.')
        if record:
            for row in check_response(record, config.root):
                st.markdown('**' + row['Result'] + ' · ' + row['Check'] + '**')
                st.caption(row['Explanation'])
        else:
            st.write('Waiting for a request. No checks have run.')
        st.caption('Intent correctness, usefulness and missing-result quality still require expected labels or human review. No overall accuracy score is inferred here.')

        st.markdown('**Assess answer quality · TruLens RAG Triad**')
        cell('from navigator.live_notebooks import evaluate_once\njudgment = evaluate_once(\n    record, config, session_state, enabled=True\n)',
             'Runs only after the button click. The helper uses the existing TruLens evaluator and caches this attempt for the response.')
        allowed = os.getenv('ENABLE_OPENAI', 'false').lower() == 'true' and config.api_key_configured and os.getenv('ENABLE_LIVE_EVALUATION', 'true').lower() == 'true'
        generated = bool(record and record.get('answer'))
        result = previous_evaluation(record, st.session_state) if record else None
        st.caption('Uses additional OpenAI API calls. Up to 3 evaluations per session per hour and 10 per app process per hour; these are best-effort allowances, not a billing cap.')
        if st.button('Evaluate this response', disabled=not generated or not allowed or result is not None,
                     key='evaluate-response', type='primary'):
            with st.spinner('Evaluating the completed response…'):
                result = evaluate_once(record, config, st.session_state, enabled=allowed)
            if result.get('run_id'):
                st.rerun()
        if not allowed:
            st.caption('Model evaluation is disabled or the private API configuration is unavailable.')
        if result and result.get('message'):
            st.info(result['message'])
        status = result.get('judge_status', 'not_run') if result else ('not_applicable' if record and not generated else 'not_run')
        for key, label in METRICS.items():
            value = result.get(key) if result else None
            display = f'{value:.2f} / 1' if isinstance(value, (int, float)) else ('Not applicable' if status == 'not_applicable' else 'Unavailable' if result and status in {'failed', 'partial_failure'} else 'Not run')
            st.markdown('**' + label + ': ' + display + '**')
            reason = (result or {}).get('judge_reasons', {}).get(key)
            if reason:
                if isinstance(reason, dict):
                    reason = reason.get('reasons') or reason.get('reason') or json.dumps(reason)
                if isinstance(reason, list):
                    for item in reason:
                        if isinstance(item, dict):
                            st.write(item.get('criteria', 'Evaluated claim'))
                            evidence = item.get('supporting_evidence', '')
                            if 'Supporting Evidence:' in evidence:
                                evidence = evidence.split('Supporting Evidence:', 1)[1].strip()
                            st.caption('Evidence: ' + evidence)
                        else:
                            st.write(str(item))
                else:
                    st.write(str(reason))
        if result and result.get('judge_model_id'):
            st.caption('Judge: ' + result['judge_model_id'] + ' · Status: ' + status +
                       ' · Evaluation time: ' + str(round(result.get('judge_latency_ms', 0)/1000, 2)) + 's')
            st.caption('Evaluation tokens: ' + json.dumps(result.get('judge_usage')) +
                       ' · Estimated cost: ' + (f"${result['judge_cost_usd']:.4f}" if result.get('judge_cost_usd') is not None else 'Not calculated — rates not configured'))
        if result and result.get('run_id'):
            st.download_button('Download evaluation', json.dumps(result, indent=2),
                               file_name='evaluation.json', mime='application/json')
        st.caption('Model judgments can be wrong. They are not human approval, conversion lift, or a benchmark for the whole application.')

    st.caption('Method: DeepLearning.AI · Building and Evaluating Advanced RAG, with LlamaIndex and TruEra. Shopping checks are a project-specific extension.')
    st.markdown('[Course](https://www.deeplearning.ai/courses/building-evaluating-advanced-rag) · [TruLens RAG Triad](https://www.trulens.org/getting_started/core_concepts/rag_triad/) · [Cell implementations](https://github.com/justingrantswanson/ai-shopping-assistant/blob/main/navigator/live_notebooks.py)')


def live_lab(assistant, config, *, comparisons=False):
    """One app session: shopper and both notebook views share last_result."""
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
    .st-key-live-understand,.st-key-live-evaluate{background:#fff;}
    .st-key-live-understand h3,.st-key-live-evaluate h3{font-size:1.2rem;}
    .st-key-live-understand table,.st-key-live-evaluate table{font-size:.8rem;table-layout:fixed;width:100%;}
    .st-key-live-understand td,.st-key-live-evaluate td{overflow-wrap:anywhere;}
    .st-key-live-understand pre,.st-key-live-evaluate pre{font-size:.77rem;}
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
