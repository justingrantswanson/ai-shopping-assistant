# Live traceability and debugging

The portfolio embeds one Streamlit session at `?embed=true&view=live-notebooks`
for original product discovery and `?embed=true&view=compare-notebooks` for the same assistant’s catalog comparison feature.
On desktop, a compact shopper sits beside **Understand**; on narrow screens the
trace follows the shopper. The phone frame is decorative CSS, not a native app.
Understand is a fixed reader of the completed request record, not a hosted Jupyter
kernel or an editor for executing arbitrary code.

The separate live **Evaluate** panel was removed on November 29, 2026 to distinguish
inspection of one request from evaluation of the application. Testing, saved results,
evaluation helpers and downloadable notebooks remain available separately.

## Source of the method

| Method | Source | Project adaptation |
| --- | --- | --- |
| RAG construction and controlled retrieval comparison | [DeepLearning.AI: Building and Evaluating Advanced RAG](https://www.deeplearning.ai/courses/building-evaluating-advanced-rag), developed with LlamaIndex and TruEra | Basic vs sentence-window comparison; auto-merging is taught in the course but is not implemented here. |
| Context relevance, groundedness, answer relevance | [TruLens RAG Triad](https://www.trulens.org/getting_started/core_concepts/rag_triad/) and [quickstart](https://www.trulens.org/getting_started/quickstarts/quickstart/) | Existing TruLens provider over OpenAI Responses; approved guide evidence and product facts. |
| Catalog, variant, ID and constraint validation | Project-specific shopping acceptance criteria | Deterministic Python checks plus human review. These are not claimed as part of the course. |
| Notebook presentation beside the assistant | Project presentation design | Shared executable helper cells and live outputs from the same session. Not a prescribed production architecture. |

## What Understand shows

1. The existing shopping pipeline completes a request and stores it in
   `st.session_state.last_result` with a unique `run_id`.
2. For discovery, Understand reads interpretation, filters, candidates and recorded
   relevance decisions, evidence IDs, stage durations, model calls and token usage.
3. For catalog comparisons, it reads the resolved request, SQL, bound parameters,
   budget differences, result rows and product/guide evidence identifiers. It does
   not replay the query. Discovery questions in 2.0 use the same trace as 1.0.
4. The download contains the current request record for local inspection and checks.
   Reset clears the active record. Visitor sessions do not share their traces.

Before a request, example reader code explains what will appear. Reading the trace
makes no additional model calls, reruns no search and displays no evaluation score.
These are recorded application outputs, not hidden model reasoning. A trace supports
debugging; it does not establish correctness or overall response quality.

## Evaluation and reproducibility

- `03_understand_request.ipynb` reproduces discovery inspection from a downloaded
  `request.json` using `navigator/live_notebooks.py`.
- `04_evaluate_response.ipynb` retains deterministic catalog/reference checks and
  optional TruLens evaluation for a discovery record. Paid evaluation is off by
  default. The underlying helpers and their tests remain intact.
- For a downloaded `catalog-comparison.json`, use the same catalog snapshot and
  `run_select(config.database, record["sql"], record["parameters"])` to compare the
  replay with `record["sql_result"]`. Matching output proves reproducibility, not
  that the query interpreted the question correctly.
- The build notebook, saved evaluation notebook, benchmark exports and human review
  remain separate from the live request. Inspect the portfolio's **Testing &
  evaluation** section for the methods, measured results and incomplete coverage.

The public Understand view cannot launch paid evaluation. The retained evaluation
helper uses the pinned TruLens provider and the existing private model configuration
when explicitly invoked outside the live UI. Its cached attempts and best-effort
session/process allowances remain covered by tests; they are not a durable spend
cap. This presentation change adds no package, model or runtime stage.

## Historical verification (before the live Evaluate panel was removed)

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
[architecture-mobile.svg](architecture-mobile.svg) show the current Understand trace and separate saved evaluation workflow. Regenerate them with `python scripts/architecture_svg.py`.

Regression coverage includes catalog tampering, false IDs, invalid variants,
empty results, companions, failures vs no matches, response fingerprints, repeat
clicks, per-session isolation, opt-in gating and evaluation allowances. Streamlit
AppTest now verifies that Understand reads the current record, comparison and discovery
traces switch correctly, the public Evaluate panel is absent, and reset clears the
active display. The comparison trace must not execute the SQL again. Saved fixture records used by tests are not injected into the public
live experience.
