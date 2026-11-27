# Live request notebooks

The portfolio embeds one Streamlit session at `?embed=true&view=live-notebooks`.
On desktop, a compact shopper sits beside **Understand** and **Evaluate**; on narrow
screens the shopper precedes both views. No separate Jupyter server, database,
browser API key, cross-origin message bridge or Microsoft service is introduced.
The shopper sits inside a decorative CSS phone frame to distinguish the customer
interface from the notebook panels. It remains the same browser application;
the frame adds no native-app runtime or system dependency.

## Source of the method

| Method | Source | Project adaptation |
| --- | --- | --- |
| RAG construction and controlled retrieval comparison | [DeepLearning.AI: Building and Evaluating Advanced RAG](https://www.deeplearning.ai/courses/building-evaluating-advanced-rag), developed with LlamaIndex and TruEra | Basic vs sentence-window comparison; auto-merging is taught in the course but is not implemented here. |
| Context relevance, groundedness, answer relevance | [TruLens RAG Triad](https://www.trulens.org/getting_started/core_concepts/rag_triad/) and [quickstart](https://www.trulens.org/getting_started/quickstarts/quickstart/) | Existing TruLens provider over OpenAI Responses; approved guide evidence and product facts. |
| Catalog, variant, ID and constraint validation | Project-specific shopping acceptance criteria | Deterministic Python checks plus human review. These are not claimed as part of the course. |
| Notebook presentation beside the assistant | Project presentation design | Shared executable helper cells and live outputs from the same session. Not a prescribed production architecture. |

## Exact runtime flow

```mermaid
flowchart TD
    A[Shopper request] --> P[Existing shopping pipeline]
    P --> R[Completed session record]
    R --> U[Understand cells]
    R --> C[Catalog and reference checks]
    R --> B[Evaluate button]
    B --> G[Allowance and cached attempt check]
    G --> J[TruLens through OpenAI]
    J --> E[Scores, reasons and evaluation usage]
```

The two views consume the same record; evaluation does not repeat retrieval or
regenerate the shopper answer. The existing pipeline remains documented in
[architecture.md](architecture.md).

1. The shopper invokes the unchanged `Pipeline.run` flow: interpretation (or a
   defined starter shortcut), eligible retrieval, model relevance selection,
   validated answer and follow-ups. A record gets a unique `run_id`.
2. `st.session_state.last_result` feeds both views after the request completes.
   **Understand** reads request interpretation, candidates with recorded decisions,
   evidence IDs, stage durations, calls and token usage. Reading cells makes no
   additional model calls. Values are recorded outputs, not hidden model reasoning.
3. **Evaluate** automatically checks IDs against the manifest/catalog, variant
   values against source CSVs, applied filters, citations and service outcomes.
   Empty product sets yield **Not applicable** for product constraints. Companion
   items are checked under their recorded companion policy, not claimed as exact
   category matches. These checks do not establish intent accuracy or usefulness.
4. **Evaluate this response** explicitly calls the existing `OpenAIJudge` through
   `evaluate_once`. It scores the resolved question and displayed answer, including
   any application-authored missing-category prefix, against approved evidence.
   The model-based scores are not the runtime keep/remove decisions. No response
   regeneration or retrieval rerun occurs. Judge tokens/time are separate from
   shopper measurements. Missing pricing yields unknown cost, not zero.
5. Every attempt, including failure, is cached for the response fingerprint in
   that session. New queries have new run IDs; opening a guide or changing filters
   does not relabel old results. Reset removes the active record; hourly evaluation
   counters survive reset. No results are shared between visitor sessions.

Before any request, the views show waiting states and no scores. A request without
a generated answer has no applicable triad evaluation. Failed metrics show
unavailable; they are never replaced by fabricated values. The UI does not offer
arbitrary code execution, file upload or access to other sessions.

## Cost and dependencies

`trulens-providers-openai==2.16.0` moves from development-only to runtime requirements
so hosted evaluations use the same pinned rubric implementation as the benchmark.
The existing private API settings apply; `ENABLE_LIVE_EVALUATION=false` disables
the new paid path. Importing a view and running deterministic cells are free of
model requests. Triad evaluation may make multiple calls, including metric-specific
work and SDK retries; do not promise exactly three API requests.

The helper permits up to three attempts per session per rolling hour and ten per
application process per rolling hour. These are memory-based safeguards; restarts,
multiple workers and new sessions mean they are not a durable user quota, bot
protection, or a hard spend cap. The existing shopping endpoint is not rate-limited
by these evaluation-only allowances.

## Notebook and evidence provenance

- `03_understand_request.ipynb` and `04_evaluate_response.ipynb` call the same
  functions in `navigator/live_notebooks.py`. Download the current request JSON
  from the app to reproduce a run's inspection locally. Paid evaluation is off
  by default in the downloadable evaluation notebook.
- Live views execute fixed reader/evaluator functions in the Streamlit process,
  not two browser-hosted Jupyter kernels. Code cells are actual callable cells;
  the complete implementations are linked and available in public source.
- The original build/evaluation notebooks and all historical benchmark outputs
  remain separate. Visitors do not alter the saved benchmark or human-review files.
- No Microsoft Foundry migration, business-ranking signals, new catalog products,
  or claims of enterprise production readiness are part of this change.

## Verification

On 2026-11-27, the offline suite passed 106 tests (one opt-in live integration
test deselected). Both new notebook files validate and their code cells execute
against a saved test request with paid evaluation disabled. A full Jupyter kernel
launch was blocked by the verification environment's socket restrictions; this
cell check does not claim a hosted Jupyter execution.

Hosted smoke verification on the same date confirmed both views received run
`089976dd` for a knitwear-care request. Pipeline time was 6.07 seconds (excluding
cold startup/model initialization). The explicit judge completed in 11.91 seconds
with context relevance 0.67, groundedness 1.00 and answer relevance 0.67. This is a
single integration check, not a benchmark or human quality endorsement. Desktop
and 390px mobile layouts were inspected; panels stack without horizontal overflow.
The embedded portfolio packing check (`9e429d9d`) returned five categories and
passed catalog, variant, filter and reference checks; its 4.93-second pipeline
time has the same startup exclusions. No additional judge run was requested.

The full diagrams in [architecture.svg](architecture.svg) and
[architecture-mobile.svg](architecture-mobile.svg) include the live notebook
branches. Regenerate them with `python scripts/architecture_svg.py`.

Regression coverage includes catalog tampering, false IDs, invalid variants,
empty results, companions, failures vs no matches, response fingerprints, repeat
clicks, per-session isolation, opt-in gating and evaluation allowances. Streamlit
AppTest verifies both views render the same request and reset clears the active
display. Saved fixture records used by tests are not injected into the public
live experience.
