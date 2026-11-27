# Personal Shopper: conversation experience

## Current implementation

Personal Shopper is the consumer name of Knowledge Navigator. One Streamlit application provides the assistant, notebooks, evaluation, sources and diagnostics. The fictional catalog and original AI-assisted guide/illustration provenance stay on the portfolio and technical pages.

1. **Start or refine:** type a question, choose one of four starter chips, or select a contextual follow-up. The fixed header refresh icon clears the conversation and filters.
2. **Keep current preferences:** session state holds up to eight displayed turns, six recent model messages and active filters. Explore is an allowlist of result types, not a requirement to show all of them. Changes apply to future requests.
3. **Route a search request:** exact standalone starter strings and the server-authored packing-checklist query use a server-owned route with no intent API call. Other text uses OpenAI, which returns a resolved request, route and supported constraints. Changed starter text and other search/refinement chip clicks use the model step. Packing checklists search both branches when Explore allows; explicit advice-only requests can stay guide-only. Read-guide chips open the existing guide dialog directly. Python intersects route with Explore and handles clarification/out-of-scope/excluded modes before search.
4. **Retrieve and check:** SQLite hard-filters variants first. BGE/LlamaIndex ranks up to 60 eligible products for unconstrained multi-category searches. Python selects the best member of each category, then fills to five; specific-category requests keep top-five similarity ranking. Content retrieval contributes at most five guide chunks. One batched OpenAI relevance call returns keep/reject decisions; Python requires exact unique candidate ID coverage. Only approved records continue. See [the relevance contract](relevance-filtering.md).
5. **Build allowed next steps:** Python uses approved guide titles, approved product categories and eligible prices. A budget-clearing recovery chip is allowed after a product search with no candidates, and changes the filter only when clicked. Failed checks produce no result-derived suggestions.
6. **Answer and select:** the existing structured answer call summarizes supplied evidence and chooses up to three server-defined action IDs. Unknown/duplicate action IDs are removed. No separate suggestion call is used.
7. **Present:** compact answer, horizontal product tray, product detail dialog, and cited-guide links. Only cited approved guide chunks produce Read the guide links, deduplicated by article ID. Opening a guide/product dialog uses no model call.
8. **Continue:** actions carry a query and only explicit `filter_patch` values. On click, current settings are read again. Old chips cannot restore an earlier output mode or full filter snapshot. Search/refinement requests return to step 3. A Read-guide chip resolves only against its parent turn's approved articles and opens the existing dialog without changing conversation or filters.

## Failure and empty states

Missing OpenAI access or failed intent/relevance processing withholds unchecked results. A retry message is distinct from a genuine no-match result. No-match and clarification/out-of-scope responses skip answer generation. If answer generation fails after approval, checked product cards can remain visible; guide citations require a valid answer. Technical raw retrieval remains available in the notebook and historical benchmark.

## Components and cost

No new services, dependencies or model downloads were added. Streamlit owns UI/session state; Python validates data/contracts; BGE and LlamaIndex retrieve; SQLite supplies facts; the existing OpenAI model handles routing, relevance and generation. Up to three logical calls per free-text/search-chip request; exact starters and the packing-checklist action use up to two. Read-guide chips use zero. There is no call just to select chips. SDK retries can add transport attempts; diagnostics retain received token usage and stage timing. No new spend counter, authentication, checkout or live inventory is included.

Images are static, original AI-generated category illustrations. They are shared across products rather than exact variant photos. Internal IDs and classification reasons live in technical traces, not shopper copy. The guide reader removes explicit technical boilerplate using `guide_text`; original indexed text remains in diagnostics.

## Validation and historical evidence

The November 27 presentation refresh passed all 14 existing `tests/test_experience.py` checks (chips, current filters, reset and source dialogs). Browser checks covered the narrow-screen welcome, desktop welcome, a live weekend-packing answer with a horizontal product tray, and opening the cited guide. These checks validate presentation/interactions, not a new relevance or latency benchmark.

`tests/test_experience.py`, `tests/test_relevance.py` and SDK tests cover filters, mode intersections, action allowlists, citations/dialogs, typed/chip consistency, failure isolation and rejected-candidate handling. Tests with simulated models establish application contracts, not classifier accuracy.

Earlier browser checks exercised a weekend starter, packing chip, product dialog and 390-pixel layout. Those checks predate relevance filtering. The original `results/latest.json` and `results/openai-smoke.json` remain historical retrieval and answer/judge exports.

The new `scripts/evaluate_relevance.py` records actual raw/approved sets and a blank human-review CSV. Live smoke results belong in `results/relevance-smoke.json`; candidate removal is not by itself a quality gain. Review retained and rejected candidates before measuring precision and false rejection. Full semantic, multi-turn and production reliability evaluation remains pending.

## Change history summary

- Simplified the shopper presentation: white/slate/blue theme, sans-serif headings, compact fixed header, short welcome bubble, rounded prompt chips, and compact answer bubbles. Product trays, guide links/dialogs, filters and reset remain available. The welcome names only supported services: clothing recommendations, product details, styling and care guidance. This changes presentation and copy only; it adds no system, model call, routing step or dependency.
- Added starter/follow-up chips, temporary filter memory and original illustrative assets.
- Renamed the consumer experience Personal Shopper; added the fixed reset header and compact product tray.
- Replaced the separate reading list with underlined Read the guide links opening the guide modal.
- Restricted answer/citation IDs to per-request evidence; internal node IDs no longer appear as source references.
- Made chips respect the current Explore setting and explicit filter patches.
- Added intent routing and batched relevance filtering, eliminating raw-result fallback.
- Relevance v2 distinguishes hard requirements from supported broad-use suggestions. Exact starter strings now skip only interpretation; Read-guide chips open locally. Other searches still use the complete checked flow.

## Category corrections and related pieces (v3)

A newly named category replaces the previous category even if it is absent from inventory. “A dress, not a shirt” retains Dresses as the requested category; an unavailable category remains visible in filters without adding catalog records. Unspecified size, price and stock preferences persist. Explicitly removing the category clears it. For absent categories, the same intent response may propose companion categories. Approved companion results appear under “Pieces to pair with it” with a concise availability notice. Exact-only requests and hard budget/size/stock restrictions are respected. No products were added. The current model runs interactive calls with no reasoning tokens; offline evaluation retains its original setting.

## Packing coverage and checklist follow-ups (flow v4)

Broad multi-category requests use category-aware candidate selection before the existing relevance check. A packing tray can therefore include tops, bottoms and outer layers without fabricating products or forcing irrelevant cards. Exact category requests stay focused. The packing-checklist action searches products and guides when the current Explore setting permits both, using two model calls. General typed checklists retain model interpretation. Content-only settings and explicit advice-only requests remain supported. See `results/packing-coverage-smoke.json` for seven live cases and ten passing functional checks.

