# Historical retrieval-only baseline

`latest.json` contains **50 real retrieval runs**: 25 draft requests, evaluated once with basic retrieval and once with sentence-window retrieval. BGE ran locally on CPU. OpenAI generation and TruLens judging were disabled; all triad scores remain null.

| Check | Basic | Sentence window |
| --- | ---: | ---: |
| Mean draft expected-source recall (18 cases) | 94.4% | 80.6% |
| Product constraints satisfied (9 cases) | 9/9 | 9/9 |
| Expected presence / absence of products (9 cases) | 9/9 | 9/9 |

Source recall is averaged per question, including questions with multiple expected sources. Some questions have no expected content source and are excluded from that metric. The product pipeline is identical, so those checks are not an independent advantage of either content method.

**Decision for this starter dataset:** keep basic retrieval as the default while reviewing the missed sources. Sentence windows are available for inspection, not presumed superior. Both approaches missed some expected sources on unsupported medical/live-retailer questions. This is a retrieval observation, not an answer-quality or safety result: no generated answers were measured.

**Limits:** artificial content and AI-assisted draft labels, one repeat, no independent human review, no real shoppers, no paid-model test, no load test. Latency is specific to the build environment and excludes model/index initialization. It should not be presented as deployed performance. The full JSON has the actual per-run values, configurations and evidence.

After the OpenAI migration, validation covered 30 ordinary tests, a real BGE integration test, a real search through Streamlit's AppTest, and sequential execution of all 15 notebook code cells. The build environment blocks Jupyter kernel startup, so the notebook cells were verified in Python and their real outputs saved; that was an earlier verification method. Both current notebooks were subsequently executed through real Jupyter kernels in Codespaces with saved outputs; see the portfolio evaluation below.

## Targeted relevance-v2 regression

`cold-weather-smoke.json` contains four real live cases plus two previously captured v1 traces. All functional checks passed: a supported merino layering shirt is returned for a broad cold-weather goal; unrecorded required long sleeves and waterproof certification are rejected; the care starter skips interpretation and product search. These are observed cases, not human-labelled precision/recall. Care latency changed from 11.03 s to 7.56 s in these individual runs; this is not a controlled latency benchmark. Model/index startup is excluded.

## Category switching and companion retrieval (v3)

`category-final-smoke.json` is the historical v3 nine-case report. All eight functional assertions passed with the keyed relevance-response contract. It tests category replacement/correction, clearly labelled companion results, exact-only requests, budget preservation, explicit sleeve evidence and guide-only care. 83 offline tests also passed, excluding the separate embedding integration test.

| Warm request, Luna / none | Observed total | Result |
| --- | ---: | --- |
| Cold-weather shirt | 3.75 s | Recorded merino layering shirt; no warmth guarantee |
| Switch from shirt to dress | 4.13 s | Existing knitwear labelled as companions; no dresses invented |
| Correct “dress, not shirt” | 4.11 s | Dresses retained as requested category; companion pieces |
| Only dresses | 1.12 s | No matches; one intent call |
| Dress under $5, size M | 1.36 s | No matches; hard budget and size preserved |
| Required long sleeves | 3.10 s | No matches; sleeve data unavailable |
| Knitwear care | 3.54 s | Answer and cited guides; no product search |

Low-effort comparison cases in the same final report took 4.95 s for the shirt and 4.04 s for care. Each setting/request was observed once; API variability and changes in returned candidates prevent a controlled speed or quality claim. Model/index initialization is excluded.

Earlier `category-switch-smoke.json` (Terra) and `category-luna-smoke.json` (initial Luna) are retained as development evidence. Their dress assertion was initially too strict: it rejected an honest companion answer marked `insufficient_evidence` for the absent dress. The initial Luna care case also failed schema validation and withheld results. The final contract keys decisions by required original candidate IDs; the final care check passed. These historical failures are not erased or counted as successes.

The interactive default is now `gpt-6-luna` with no reasoning effort. The offline TruLens judge remains `gpt-6.1-terra` with low effort. Costs remain unknown unless configured rates are provided.

## Packing coverage and checklist routing · flow v4

`results/packing-coverage-smoke.json` records seven live requests with ten passing functional checks. The same-query baseline returned five shorts; the updated starter returned shorts, tops, jackets, trousers and shirts. Its packing-checklist action retained both branches and returned five categories with two logical model calls. Typed checklists, category-specific shorts, size/budget constraints, content-only mode and care-only requests were also checked.

Broad checked searches select across categories from up to 60 eligible products before sending at most five to the existing relevance check. No products, dependencies, extra API calls or larger model-evidence cap were added. The saved run observed 5.98 s for the starter and 4.60 s for the checklist action with warm indexes; these are functional observations, not independent relevance scores or a latency benchmark. The historical unfiltered product baseline is unchanged. Repeat with `python scripts/check_packing_coverage.py --with-llm`. See [the exact flow](../docs/relevance-filtering.md) in the repository documentation.

**Flow v4 validation:** 89 offline tests passed (the separate embedding integration test was excluded). The Evaluation view rendered the saved seven-case report without exceptions. Live checks above used the actual BGE index and OpenAI responses.

## Measured portfolio evaluation · November 27, 2026

`portfolio/retrieval-comparison.json` contains six paired questions and 12 real OpenAI answers with all three TruLens scores measured. It disables intent and live relevance filtering for a controlled retrieval comparison. `portfolio/acceptance.json` separately records six new full-flow edge cases and seven reused flow-v4 requests. All six new cases passed their automated checks. Regression and embedding test logs are saved alongside them.

The notebooks were executed and saved with actual outputs. `portfolio/review-packet.md` includes the 13 responses and evidence. `request-review.csv` and `candidate-review.csv` contain blank human-review fields (13 requests, 75 selected candidates). Do not treat these drafts as human annotations or report precision before review. Read [findings and the decision to keep basic retrieval](../docs/evaluation-results.md) and [the reproduction plan](../docs/evaluation-plan.md).
