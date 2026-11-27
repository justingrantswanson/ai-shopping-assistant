# Intent routing and relevance filtering

Implemented November 27, 2026. This is a request-quality change within the existing stack. It adds no business data, personalization, dependency, model download or hosting service. It does not guarantee semantic correctness.

## Numbered request flow

1. **Streamlit:** accept a typed request, starter or follow-up chip. Keep current output settings and filters. A chip may change only the filter promised by its label.
2. **Intent routing:** exact matches to the four server-authored standalone starters and the packing-checklist action use `starter_intent` without an API call. Other search requests use OpenAI Responses / `Intent` to return `route` (`products`, `guides`, `both`, `clarify`, `out_of_scope`), `resolved_request`, search queries, filters, a category update, optional companion categories and an optional clarification question. Resolve conversation references without inventing preferences. Python intersects the route with the user's Explore setting. Clarification, out-of-scope and excluded modes stop before retrieval. All enables both result types; it never forces both.
3. **Retrieve candidates:** SQLite first checks whether the requested category exists. If absent, optional intent-planned companion categories can be searched with the original price/size/stock restrictions; exact-only requests get no companions. Otherwise search the requested category. SQLite enforces price, size, category and stock on the same variant row. BGE + LlamaIndex search eligible product IDs and/or the selected basic or sentence-window content index. For a checked multi-category product search without a category constraint, rank up to 60 eligible products, choose the best member of each category, then fill to five in similarity order. Specific-category searches keep ordinary top-five similarity retrieval. Each branch still sends at most five candidates to the check. Expand sentence windows before the check. Retain the selected pre-check records and original similarity ranks for diagnostics.
4. **OpenAI Responses / `RelevanceResult`:** classify all candidates in one call using the resolved request, effective constraints, recorded product facts and actual guide text. The strict API schema requires one decision property per original candidate ID, containing `keep` and `reason`. Python converts the keyed object to the internal `{candidate_id, keep, reason}` list. A product must serve the shopping goal; a guide chunk must help answer the question or decision. Reject conflicts, missing evidence for explicit required attributes and mere topic overlap. Broad weather/occasion goals allow qualified uses supported by recorded materials or construction. For example, a merino layering shirt can be useful for cold weather without a temperature rating; unknown long sleeves or certified waterproofing cannot be asserted. Generic category/keyword overlap alone does not qualify. No minimum result count and no invented probability threshold.
5. **Python validation:** require every original candidate ID as a property in the per-request schema, with no additional properties; reject unknown, duplicate or missing decisions. Keep only approved original records, preserving their retrieval order and SQLite variants. Never backfill rejected results. Check guide chunks individually, even when they share an article ID.
6. **Answer and present:** only approved evidence reaches OpenAI's answer call, product cards, citations and follow-up candidates. Guide links appear only for approved chunks cited by the validated answer. Empty approved sets produce a specific server-written no-match message without another model call. Failed checks produce a retry message and withhold candidates; failures are not counted as no matches.

## Decision examples

| Request | Intended behavior |
| --- | --- |
| Find linen shirts under $80, size M | Product search; SQL validates price/size; relevance checks recorded material and request fit. |
| How should I wash my wool sweater? | Guidance search; no clothing recommendations merely because wool appears in product data. |
| What should I pack for a weekend? | Both branches may contribute. Each candidate must help the request. |
| Jackets under $5 | No eligible catalog variants: skip relevance and answer calls; offer explicit filter adjustment. |
| Cold-weather shirt | A recorded merino layering shirt can be offered as a layering option; do not claim long sleeves or guaranteed warmth. |
| Long-sleeved shirt, sleeves required | Missing sleeve-length data is an unverified explicit requirement; withhold those items. |
| Waterproof jacket with a certified rating | Reject items whose catalog lacks the required evidence, even if vector similarity is high. |
| Unrelated question or retailer order lookup | Out-of-scope response; no search. |

These are policy expectations, not measured quality claims. The cold-weather regression checks below record observed cases.

## API calls and failure policy

- Free-text searches and search/refinement chips: up to one intent call, one batched relevance call (max ten candidates), and one answer call. Follow-up selection shares the answer call.
- Exact matches to the four standalone starter strings and the server-authored packing-checklist query: skip intent only, so at most two calls. Edits or extra text use model interpretation. Mode restrictions, filters and relevance checking still apply.
- Read-guide chips open the approved parent guide in the existing dialog: no search, generation, new conversation turn or API call. No reading latency claim is made beyond eliminating those calls.
- Clarification/out-of-scope/mode exclusion: intent only. Empty retrieval: no relevance or answer call. All candidates rejected: no answer call.
- The shopper UI requires the relevance check. Missing credentials, disabled paid access, interpretation failures and relevance failures do not fall back to unreviewed cards.
- A generation failure can leave approved product cards visible. It never exposes rejected candidates. Guide citations require a valid answer.
- The technical notebook and paired content benchmark explicitly preserve unfiltered retrieval as a labelled baseline. They are not the shopper UI.
- Calls use the configured `OPENAI_MODEL`, a 4,096-output-token cap and bounded request data. Existing SDK transport retries may repeat an HTTP request; stage counts are logical operations. Token counts cover responses received, not unverifiable usage during network failures. Monetary costs remain null unless current per-token rates are configured.

## Evaluation and inspection

`Conversation diagnostics` shows route, raw candidates, candidate IDs, keep/reject decisions, approved records, stage timings and stage token use. `schema_version=4` identifies this flow; the keep/reject rubric remains `policy_version=relevance-v3`. `product_selection` exposes the bounded category-coverage strategy and selected categories, while `similarity_rank` preserves each selected product's original rank. The full expanded pool is not exported.

Run a small explicit paid evaluation:

```bash
.venv/bin/python scripts/evaluate_relevance.py --with-llm --limit 6
```

It saves `results/relevance-smoke.json` plus `results/relevance-smoke.review.csv`. Raw and approved sets come from the **same retrieval**, avoiding different candidate sets in before/after comparisons. Route expectations are AI-assisted drafts. Candidate labels start blank; a person must inspect both kept and rejected candidates, enter `human_relevant` as `true`/`false`, and identify the reviewer. Then score without API calls:

```bash
.venv/bin/python scripts/evaluate_relevance.py --labels results/relevance-smoke.review.csv
```

Report label coverage, precision before/after filtering, and the fraction of relevant retrieved candidates incorrectly rejected. Empty denominators remain null. Failed checks are excluded from these quality metrics and remain visible as failure outcomes. Partial review must not be presented as full coverage. These metrics do not measure whole-catalog recall or UI clicks. TruLens separately evaluates the final answer; model self-evaluation is not independent human validation.

Offline tests verify routing/mode intersection, chip consistency, strict decision coverage, rejected evidence isolation, no-match and outage distinctions, costs/tokens, ID safety and constraint preservation. They test implementation contracts, not semantic accuracy.

## Historical v1 validation: November 27, 2026

- 68 offline regression tests passed (the separate embedding integration test was not included in this run).
- Six live requests completed without API or schema errors using the configured OpenAI model. The UI also completed a knitwear-care starter and its guide follow-up with no product tray.
- The Evaluation window reads the saved report and blank human-review sheet. These are functional observations, not a relevance-accuracy score.

| Live request | Route / outcome | Raw → approved candidates |
| --- | --- | --- |
| Wash a wool sweater | Guides / results | 5 → 1 guide chunk; no product search |
| Linen shirts under $80, size M | Products / results | 5 → 2 products; other materials rejected |
| Weekend packing | Both / results | 5 → 3 guide chunks; 5 → 5 products |
| Jackets under $5 | Products / no matches | No eligible products; no relevance or answer call |
| Certified 20,000 mm waterproof jacket | Products / no matches | 5 → 0 products; missing rating evidence |
| Yesterday's football result | Out of scope | No retrieval, relevance or answer call |

The four live relevance calls took **3.06–4.47 seconds** each and used **1,034–2,264 input tokens / 125–306 output tokens**. Total request times were **2.15–12.07 seconds**, excluding embedding/index initialization. This small, single-run sample is not a production latency estimate. Dollar estimates remain unknown without configured token rates. The packing results still contain only shorts because the upstream candidate set contains only shorts; the filter cannot fix missing category coverage.

## Limits and deliberate omissions

- Filtering cannot recover products that never entered its candidate set. Flow v4 adds category coverage before filtering, bounded by a 60-product retrieval pool and five selected records. This is not whole-catalog recall, a complete-outfit guarantee or a minimum display count.
- BGE scores remain relative similarity scores, not calibrated probabilities. No behavioral ranking or business KPI weighting was added.
- Material and color requirements are checked from catalog evidence by the relevance model; the current SQL hard filters remain size, price, category and stock.
- The relevance classifier can make mistakes. Keep prompt/model versions and manually reviewed examples before claiming gains.
- No additional model is trained. Indexes do not need rebuilding for this change.

Industry reference: Constructor documents optional [LLM filtering and burying models](https://docs.constructor.com/docs/using-the-constructor-dashboard-interact-ranking-factors-llm-filtering-and-burying-models). This prototype uses the same broad retrieve-then-filter pattern, not Constructor's proprietary ranking implementation.

## Cold-weather and latency correction (v2)

The v1 rule rejected a retrieved merino-wool layering shirt because the description did not explicitly state cold-weather suitability. Version 2 separates explicit attributes from broad use goals, allowing a supported, qualified layering suggestion. The answer prompt must not turn that suggestion into a sleeve-length or warmth guarantee. Category, size, price and stock constraints remain unchanged; no automatic switch from Shirts to jackets/knitwear occurs.

No data, index, package, service, model or business ranking was added. The new exact-starter dispatch and direct guide-reader action remove redundant work. General free-text requests still have the three-stage model path. Version 3 subsequently compares Terra and Luna and uses Luna with `none` reasoning effort for interactive calls. Streaming remains unimplemented.

Run `python scripts/check_shopper_regression.py --with-llm` for the four targeted paid checks. An optional `--before PATH` includes earlier captured traces. Results go to `results/cold-weather-smoke.json`. They cover cold-weather shirts, the care starter, an explicit long-sleeve requirement and certified waterproofing. These functional checks are not independently labelled quality metrics. Timing excludes model/index startup and is based on one run per case, not a production benchmark.

**v2 regression validation:** 74 offline tests passed; all four targeted live cases met their functional expectations. Cold-weather shirts returned P018 (recorded merino layering shirt); explicit unrecorded long sleeves and certified waterproofing returned no matches. Knitwear care used two model calls and no product search. Its single-run latency was 7.56 s versus 11.03 s in the captured v1 run; cold-weather search with an answer took 9.29 s. Timings vary and exclude initialization. Full traces: `results/cold-weather-smoke.json`. Guide-reader chips make zero API calls.

## Category state and companion retrieval (v3)

- Intent keeps unknown categories (for example `dresses`) instead of coercing them to a known category or null. `category_action` distinguishes preservation, replacement and explicit clearing. Corrections and negated old categories are interpreted semantically, without a subsequent keyword override.
- Inventory coverage comes from `SELECT DISTINCT category FROM products`, not an LLM claim. The catalog remains 60 products in six categories; there are no dresses.
- Intent may plan up to two **available companion categories** in its existing response. Only an absent requested category activates that branch. It does not backfill arbitrary low-relevance rejects, expand a tight budget, or override an exact-only request.
- Eligible companion IDs are restricted to those categories; size, stock and price still apply to the same variant. BGE ranks that bounded set, and the existing batched relevance call checks the recorded pairing evidence. Zero useful companions is valid.
- `fulfillment.product_kind=companions` tells the relevance and answer calls that products accompany, rather than replace, the requested item. The UI prepends a server-authored inventory notice and labels the tray “Pieces to pair with it.” No extra model call or product data is introduced.
- Interactive `gpt-6-luna` calls default to `reasoning.effort=none`; configure `OPENAI_REASONING_EFFORT` to compare. The offline TruLens judge retains `gpt-6.1-terra` with low effort. API errors are still distinct from no results.

Run `python scripts/check_category_switching.py --with-llm`. It records shirt-to-dress, explicit correction, exact-only, budget, sleeve-evidence and care cases, plus a small same-code low/none timing comparison. These are functional observations, not independent quality labels or a production latency benchmark.

**v3 validation:** 83 offline tests passed (embedding integration excluded). All eight functional assertions passed across nine live cases in `results/category-final-smoke.json`. With `gpt-6-luna` / effort `none`, cold-weather shirts took 3.75 s, shirt-to-dress companion suggestions 4.13 s, explicit dress correction 4.11 s and knitwear care 3.54 s. Exact-only dresses and an under-$5 dress request produced no products in 1.12 s and 1.36 s. Explicit unrecorded long sleeves remained no-match. These are single observations with warm indexes, not independent relevance scores or a production latency benchmark. No catalog data, embeddings, packages or services were added.

## Packing coverage and checklist routing (flow v4)

The same weekend request previously returned five shorts; its first ten similarity matches were all shorts. The checklist follow-up could also be routed to guides only. These were separate candidate-selection and intent-routing issues.

1. Preserve current Explore settings and price/size/stock/category constraints. SQLite selects eligible variants first.
2. For a checked product branch with no active category and multiple eligible categories, BGE/LlamaIndex ranks a bounded pool of up to 60 eligible products using the existing query embedding and index.
3. Python scans in similarity order, selects the best product from each category until five slots are filled, then fills any remaining slots from the original ranking. It returns the selected subset in similarity order. A category-specific request retains ordinary top-five retrieval.
4. Send at most five selected products plus five guide chunks to the existing single relevance call. All selected products still need approval; do not refill rejected results or promise a category quota in the displayed tray.
5. The exact server-authored packing-checklist action uses route `both` without interpretation. General typed checklist requests get the same routing instruction through the existing intent call; explicit advice-only language and content-only Explore are respected. No chip changes the output setting.
6. Generate the compact answer from approved results only. Care-only requests, absent evidence and restrictive filters can still yield one result type or none.

No extra API call, candidate payload allowance, model, package, service, product, embedding or index was added. The larger local retrieval pool and deterministic selection are the only product-search work added. The historical unfiltered retrieval benchmark retains its original top-five behavior. This heuristic increases category exposure; it is not a trained reranker, relevance-confidence threshold, whole-outfit optimizer or independent quality score.

Run `python scripts/check_packing_coverage.py --with-llm` for the seven-case paid regression. `results/packing-coverage-smoke.json` records the code commit, same-query similarity-only baseline, selected ranks/categories, complete relevance decisions, model calls and timings. All ten functional assertions passed: varied packing products, chip and typed-checklist routing, category-specific focus, hard filters, content-only mode, care-only behavior, valid answers and unchanged candidate caps. The starter returned shorts, tops, jackets, trousers and shirts. The chip returned shorts, tops, knitwear, jackets and trousers. Observed request times were 5.98 s for the starter and 4.60 s for the chip; these are single warm-index runs, not a latency guarantee. Human relevance review remains pending.

**Flow v4 validation:** 89 offline tests passed (the separate embedding integration test was excluded). The Evaluation view rendered the saved seven-case report without exceptions. Live checks above used the actual BGE index and OpenAI responses.


## Catalog evidence correction · November 27, 2026

Human review identified missing sleeve information in existing fictional designs. Thirty shirt, knitwear and jacket records now explicitly say **long sleeves** in their descriptions, consistent with the illustrative designs. This is authored fictional metadata, not retailer-verified image extraction. See [data provenance](../data/README.md).

The flow is unchanged: product description → BGE index → retrieved SQLite facts → existing relevance check → grounded answer. The changed data hash creates a new index; restart the Streamlit engine to load it. No schema, model, package, service, extra API call, product addition or relevance-rule relaxation is needed. Exact sleeve measurements and waterproof/temperature ratings remain unsupported. Earlier v2/v3 no-match observations used the older catalog; current sleeve regression expectations now require supported products.
