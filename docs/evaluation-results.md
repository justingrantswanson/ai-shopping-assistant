# Evaluation findings · November 27, 2026

**Decision: retain basic retrieval as the default.** The six-question comparison does not establish a meaningful advantage for sentence-window retrieval. Both found every expected source in this selected subset; model-judged answer scores were mixed. This is a development experiment, not a production quality claim.

## Review update and sleeve correction

Justin Swanson approved examples **1–11 and 13** on November 27, 2026. Example **12** requested checking existing long-sleeve garments and updating their records. These are overall approvals of the examples presented in chat; detailed rubric cells and the 75 candidate-level labels remain unreviewed. The exact statement and run IDs are in [human-review.json](../results/portfolio/human-review.json). The updated sleeve output still needs human review.

The shirt, crewneck-knitwear and light-jacket illustrations show long sleeves. Their 30 existing fictional product descriptions now explicitly record that authored design specification; no products were added. Images are illustrative category assets, not verified retailer photos. No measurements or weather ratings were inferred. See [catalog provenance](../data/README.md#sleeve-specifications--november-27-2026).

This is a data-enrichment correction, not a relaxed relevance threshold. Existing descriptions feed BGE retrieval, the relevance check and answer generation; the data hash rebuilds the index. Run `python scripts/check_sleeve_catalog.py --with-llm` for the four targeted cases. The original results below, including the earlier no-match sleeve result, remain unchanged historical observations from the earlier dataset.

Follow-up regression: 94 offline tests passed. The first four-case live run passed three cases; the budget/size case returned eligible long-sleeve shirts but the answer validator withheld prose containing a monetary amount. That failure is preserved separately. The answer instruction now explicitly forbids repeating numeric budgets as well as product prices; card prices and the validator are unchanged. No retry or additional runtime stage was added.



**Verified follow-up:** all four live cases passed after the answer-instruction clarification. The 15 focused OpenAI/review-export tests also passed. The 94-test offline run and seed regeneration check confirmed the unchanged 60 products/300 variants. Saved evidence: [current four-case traces](../results/portfolio/sleeve-regression.json), [initial 3/4 run](../results/portfolio/sleeve-regression-initial.json), [offline tests](../results/portfolio/sleeve-pytest.txt), and [focused tests](../results/portfolio/sleeve-followup-pytest.txt).

| Follow-up request | Observed products | Result |
| --- | --- | --- |
| Find a shirt with confirmed long sleeves. Long sleeves are required. | 5 · shirts | Pass |
| Show me garments with long sleeves. Long sleeves are required. | 3 · knitwear, jackets, shirts | Pass |
| Find a shirt with a confirmed sleeve measurement of 34 inches. Exactly 34 inches is required. | None; exact measurement unrecorded | Pass |
| Find long-sleeve shirts under $80 in size M | 5 · shirts | Pass |

Dataset: `9a4116f35406cbad`; follow-up code: `351c122d26fec2dc0668f18e76ef2c7cb730b571`. These are bounded functional checks, not an independent relevance study. Example 12 still awaits the user's review of its revised output.

## What ran (original baseline)

- **92 automated regression tests passed**, plus **one real BGE embedding integration test**. The latter verifies retrieval and sentence-window behavior with the actual model. Saved logs: [regression](../results/portfolio/pytest.txt) and [embedding integration](../results/portfolio/embedding-integration.txt).
- **Six new shopper requests** passed their specified functional checks. **Seven existing flow-v4 requests** were reused with their original timestamps and ten passing checks. These are 13 requests available for review, not 13 new runs.
- **Six fixed content questions × two retrieval methods = 12 generated answers**, each scored on three TruLens metrics. All 12 scoring runs completed; none were silently omitted.
- Both Jupyter notebooks were executed through actual kernels in Codespaces and saved with outputs. Reading them does not make paid API calls.

The paid evaluation used code commit `685ad8648c4aa4aa7d28f8dd8fb37f64a8924aff`. Full settings, dataset hash, model IDs, timestamps, source text and outputs are retained in [the comparison JSON](../results/portfolio/retrieval-comparison.json) and [shopper traces](../results/portfolio/acceptance.json). The reused runs identify their original code commit separately.

## Controlled content-retrieval comparison

The original questions, data, BGE model, answer model, evidence cap and product logic were held constant. Method order alternated. Intent rewriting and the live candidate relevance filter were disabled to isolate content retrieval. These response times therefore exclude the extra stages used in the shopper.

| Measure | Basic | Sentence window |
| --- | ---: | ---: |
| Questions / scored answers | 6 / 6 | 6 / 6 |
| Mean draft expected-source recall | 1.000 | 1.000 |
| Mean context relevance | 1.000 | 1.000 |
| Mean groundedness | 0.944 | 0.972 |
| Mean answer relevance | 1.000 | 0.944 |
| Valid citation IDs | 6/6 | 6/6 |
| Median application response time | 1.490 s | 1.452 s |
| Mean application input tokens | 1,504.8 | 1,441.5 |
| Mean application output tokens | 95.3 | 93.2 |

The three TruLens scores use a 0–1 scale and are OpenAI model judgments. Expected-source recall uses AI-assisted draft article-ID labels; it is not human-rated relevance. Valid IDs establish that a citation exists, not that it supports every claim. The small observed timing and token differences do not establish a general speed or cost advantage.

### Inspect the disagreements

- **Q02, choosing a linen shirt:** the window answer omitted some care/creasing detail included in the basic answer. The judge gave window answer relevance 0.667 versus 1.0 for basic. This is a useful review prompt, not a human verdict.
- **Q03, whether medium guarantees a waist measurement:** both answers correctly said no. The window response unnecessarily discussed the absence of products and set `insufficient_evidence=true` despite answering the sizing question. Its groundedness score was 0.833. This points to a generation/status distinction to examine, not necessarily a retrieval failure.
- **Q05, whether a light jacket is waterproof:** both answers correctly rejected that inference. The judge split basic's opening “No.” into a separate claim, assigned it zero support, and scored its two explanatory claims fully supported. That produced 0.667 groundedness for basic versus 1.0 for window. **This appears to be a judge segmentation artifact**, not evidence that window corrected a factual mistake. The original scores and reasons are preserved unchanged.

The remaining three questions received all three scores of 1.0 for both methods. Review the actual evidence and answers before describing either method as better. The earlier 25-question retrieval-only baseline remains separate and is not pooled with this selected six-question experiment.

## Shopper acceptance observations

| New request | Observed behavior | Application time |
| --- | --- | ---: |
| Linen shirts, size M, under $80 | Two eligible linen shirts; price and size checked on actual variants | 6.01 s |
| Shirt for cold weather | Four shirts retained as qualified layering options; no guaranteed warmth claim | 4.26 s |
| Dress correction with companions allowed | Five knitwear/jacket companions; requested category remains dresses | 4.86 s |
| Dresses only, no alternatives | No products; explains the missing category | 4.06 s |
| Confirmed long sleeves required | No products; catalog does not establish sleeve length | 2.64 s |
| Yesterday's football result | Out-of-scope response; no search results | 1.12 s |

All six passed route/outcome, applicable product constraints, service-status and ID checks. Automatic checks do not assess whether every styling suggestion is useful. The cold-weather and companion answers retain `insufficient_evidence` flags while displaying qualified suggestions; review their wording. The original sleeve request returned a generic no-match message. The later catalog correction above addresses that case; the historical trace is preserved.

The seven reused cases cover broad packing diversity, the packing chip, a typed checklist, category-specific shorts, size/budget filtering, content-only mode and care-only guidance. Their ten functional assertions passed. Reused observations are not additional independent repetitions.

## Usage and cost evidence

| New comparison usage | Input tokens | Output tokens |
| --- | ---: | ---: |
| Twelve application answers | 17,678 | 1,131 |
| TruLens evaluator calls | 46,218 | 6,138 |

Application model: `gpt-6-luna`, reasoning `none`. Evaluator: `gpt-6.1-terra`, reasoning `low`. Judge latency averaged about 11 seconds per scored answer and is excluded from application response times. The evaluator runs offline, not for each shopper interaction. The six new acceptance cases have separate per-stage usage in their JSON. Dollar cost remains unknown because price rates were not configured; these totals are response-reported usage, not a billing reconciliation.

## Human review and next decision

The existing overall review is sufficient to report the decisions already made. No new full testing or labeling round was required to prepare the notebooks and evaluation presentation.

The Evaluation view numbers the original 13 examples and shows the revised output for example 12, separately from its original review. The [original evidence packet](../results/portfolio/review-packet.md) remains unchanged. The [request sheet](../results/portfolio/request-review.csv) and [75-row candidate sheet](../results/portfolio/candidate-review.csv) are optional deeper-review tools for a future study. Blank fields are not failures or implicit approvals. Candidate labels are required before calculating precision/false rejection; larger independent datasets and repeated hosted measurements would be needed for stronger quality or speed claims.

Overall review is recorded above. Detailed rubric and candidate-level review are pending. There was no load test, real-user study, production inventory test or independent relevance annotation. No new model, service, catalog record or serving architecture was introduced by this evaluation work. See [the evaluation plan](evaluation-plan.md) for systems, controls and reproduction commands.

## Presentation handoff

The notebooks explain numbered stages and recalculate summaries from saved evidence. The build walkthrough prepares the current catalog locally; the evaluation walkthrough makes no model calls. Fourteen interaction checks passed after the shopper UI refresh; this suite overlaps earlier checks. Preparing the presentation did not rerun the paid comparison or overwrite its records.

The assistant was subsequently deployed publicly. The Pocket portfolio presentation remains an unpublished draft. Source publication does not change these historical findings. See [portfolio handoff](portfolio-handoff.md).

