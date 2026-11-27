# Personal Shopper evaluation plan

## Purpose and scope

Evaluate the finished prototype before adding features. This plan separates software behavior, a controlled retrieval experiment and human usefulness. It does not use business-performance data, personalization or live retailer inventory.

| Work | Systems | Evidence |
| --- | --- | --- |
| Functional regression | pytest, Python, simulated SDK transport | Routes, filters, state, IDs, chips and failure contracts |
| Shopper acceptance | Actual BGE/LlamaIndex, SQLite and OpenAI pipeline | 13 saved requests: seven reused flow-v4 runs and six new edge cases |
| Retrieval comparison | LlamaIndex basic/window indexes, BGE, OpenAI answers | Six pre-existing content questions × two methods, one run each |
| Answer scoring | TruLens rubrics, configured OpenAI evaluator | Context relevance, groundedness and answer relevance; reasons and token usage |
| Human review | Markdown evidence packet, request and candidate CSVs | Explicit reviewer judgments kept separate from automated results |
| Walkthrough and display | Jupyter, GitHub, Streamlit | Executed notebooks, downloadable traces and evaluation tables |

## Controlled retrieval comparison

Use Q01–Q06 from the pre-existing `data/evaluation_questions.csv`: packing quantities, linen-shirt selection, size uncertainty, office layers, waterproofing uncertainty and garment-care labels. These cases were selected before running the experiment. Their expected article IDs are AI-assisted drafts, not independently validated ground truth.

Both methods receive the same original request, empty history, output mode, source data, BGE model, answer model, evidence cap and product pipeline. Alternate method order by question. Index/model initialization is excluded from request latency. Intent rewriting and live relevance filtering are deliberately disabled for this controlled baseline; results must not be presented as an end-to-end shopper benchmark. The separate acceptance runs exercise that flow.

Record per-question scores and score coverage, draft expected-source recall, valid citations, application latency, application/evaluator token usage, model IDs, dataset version and code commit. Missing scores remain null. Judge time is separate from application time. Do not claim significance, production latency, whole-catalog recall or human accuracy from six questions and one repetition. A model's judgment is not proof of correctness.

## Shopper acceptance and human review

Reuse the seven actual packing/checklist/filter/care runs in `results/packing-coverage-smoke.json`, retaining their timestamps, run IDs and source commit. Add the six specifications in `evaluation/acceptance_cases.json`: linen/size/budget, broad cold-weather shirts, explicit shirt-to-dress correction with companions, exact-only dresses, required sleeve evidence and an unrelated request. The latter specs are outside `data/` so they do not invalidate the content index.

Automatic pass/fail checks compare the response with the specification, not just the filters inferred by the model. Product usefulness and factual interpretation still require review. No-match and API-failure outcomes are distinct. A check cannot pass simply because a failed service hid every candidate.

1. Read `results/portfolio/review-packet.md`: actual responses, catalog facts, variant details and approved source excerpts.
2. In `request-review.csv`, enter `pass`, `fail` or `na` for task success, product usefulness, answer support and citation usefulness; add your name and notes. Blank means unreviewed.
3. For candidate precision and false rejection, inspect both retained and rejected candidates in `candidate-review.csv`. Enter `true` or `false` in `human_relevant` and your name in `reviewer` only after review.
4. Overall chat approvals use `overall_review` and `review_scope`, with run IDs preserved in `human-review.json`. They do not populate granular rubric fields or candidate relevance labels. New run IDs require fresh review; request-sheet regeneration preserves existing judgments only for the same run.
5. Keep human judgments separate from the model-generated reasons. Never turn a passing automated assertion into a human label.

## Run and reproduce

```bash
python -m pytest -q -m 'not integration'
python scripts/run_portfolio_evaluation.py --with-llm
```

The paid runner adds six shopper cases and runs 12 answer generations plus three TruLens metric evaluations per generated answer. Transport retries and TruLens internals can cause additional API requests. It reuses seven saved shopper cases without another call. Private credentials must already be configured; never commit them. Choose `--phase acceptance` or `--phase comparison` to limit a rerun. Existing portfolio outputs for that phase are overwritten; historical baseline files remain unchanged. The runner checkpoints comparison records to protect completed work.

Models and services are unchanged. Monetary estimates remain unknown unless per-token rates are configured; token usage is recorded from responses received. Execute the notebooks to read saved results without paid API calls. Build notebook execution can download BGE if it is not cached.

## Completion and release

Save test output, full reports, review files and executed notebooks in GitHub. Display measured results with their limitations on the Evaluation page. Record the retrieval decision in `docs/evaluation-results.md`. Human review and a stable public deployment are separate readiness items; a Codespace preview is not the final public hosting environment.

**Current handoff:** saved testing and overall review are complete to the scope described in the findings. This pass refreshes notebook outputs and organizes evidence without another paid evaluation. Detailed candidate labeling is future research. The assistant was subsequently deployed publicly. The Pocket portfolio presentation remains an unpublished draft; source preparation adds no new paid evaluation.


## Sleeve follow-up

Example 12 now expects long-sleeve shirts because the current sample catalog explicitly records that specification. Earlier no-match traces remain historical. `scripts/check_sleeve_catalog.py --with-llm` checks the exact example, broad long-sleeve garments, an unrecorded 34-inch sleeve requirement, and size-M/under-$80 shirts. It writes a separate `results/portfolio/sleeve-regression.json` with new run IDs and dataset hashes. It does not rerun the paid TruLens comparison or turn automated results into human approval.


## Live notebook views

See [live-notebooks.md](live-notebooks.md) for the shared-session Understand/Evaluate views, sourced methodology, evaluation opt-in, notebook reproducibility, dependencies and limitations. Saved benchmark results remain distinct from visitor requests.
