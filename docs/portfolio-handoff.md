# AI Shopping Assistant · original product discovery handoff

This handoff records the initial discovery prototype and its release planning. The same assistant now includes [catalog comparisons](catalog-comparisons.md). The two live walkthroughs are [original product discovery](https://jgrantswanson.com/work/personal-shopper) and [catalog comparisons](https://jgrantswanson.com/work/shopping-assistant-2).

### Original release notes


**Status: public Streamlit prototype and public source snapshot; Pocket portfolio draft awaiting review.** The public-source title describes the initial one-day prototype. The shopper-facing name remains Personal Shopper. Portfolio publication is separate from the already-public assistant.

## Project narrative

**Problem:** shoppers move between product search, product details and guidance to decide what fits their needs.

**Prototype:** an assistant that recommends clothing, explains recorded product facts and answers styling/care questions with inspectable sources. It combines a catalog and guide collection while supporting products-only, guidance-only and no-match outcomes.

**Implementation:** Streamlit/Python owns conversation/display; LlamaIndex and pretrained BGE build/search indexes; SQLite enforces variant facts; OpenAI handles intent, relevance and answers; TruLens supplies offline evaluation rubrics. Jupyter explains the work with saved outputs.

**Data disclosure:** 20 original AI-assisted guides, 60 fictional products, 300 variants. Shared images illustrate categories rather than exact variants. No purchases or live retailer inventory.

## Decisions supported by evidence

| Decision | Observation | Supported conclusion |
| --- | --- | --- |
| Keep basic retrieval | Six paired questions; both methods found all draft expected sources; quality scores were mixed | No clear overall benefit from switching in this small experiment |
| Add broad-request category coverage | Earlier similarity-only packing returned five shorts; checked flow-v4 packing included several categories | The rule broadened category exposure in that saved example, not a measured general relevance lift |
| Correct sleeve data | Human feedback led to enriching 30 existing descriptions; four follow-ups passed | A data correction resolved the checked cases without adding products or relaxing relevance rules |
| Compact guide citations | Short answer, product tray, inline guide links | Sources remain inspectable without a separate reading list |

| Mean model-judged score, 0–1 | Basic | Sentence window |
| --- | ---: | ---: |
| Context relevance | 1.000 | 1.000 |
| Groundedness | 0.944 | 0.972 |
| Answer relevance | 1.000 | 0.944 |

These are TruLens/OpenAI judgments on six questions per method. One difference appears to be a judge segmentation artifact. They are not human accuracy, a proven improvement or end-to-end shopper performance.

## Ready material

| Material | Location | Purpose |
| --- | --- | --- |
| Assistant | Streamlit `?view=assistant` | Product recommendations, details and source-backed guidance |
| Build walkthrough | [01_build.ipynb](../notebooks/01_build.ipynb), `?view=build` | Numbered stages with optional code display |
| Evaluation summary | `?view=evaluation` | Paired results, numbered shopper examples, usage/evidence |
| Evaluation walkthrough | [02_evaluate.ipynb](../notebooks/02_evaluate.ipynb), `?view=evaluate-notebook` | Calculations from saved results with no new model calls |
| Architecture/sources | [Architecture](architecture.md), `?view=architecture` | Component responsibilities and data provenance |
| Evidence | [Findings](evaluation-results.md), [reports](../results/portfolio/) | Original timestamps, failures, judgments and scope |

The Pocket draft places the live assistant, a separate detailed architecture asset, selected executed notebook cells and concise evaluation findings directly on the project page. Core evidence does not require dropdowns or a new tab. The companion article discusses business implications and links back to the project and public source.

## Limits to retain

- Examples 1–11 and 13 were approved overall. The revised example 12 is technically verified, with new human approval pending.
- Detailed rubric fields and 75 candidate labels remain unrated; candidate precision and false rejection are unmeasured.
- The 94-check, 15-check and 14-check suites overlap. Do not add them into an independent-test total.
- The 13 examples include seven reused runs and six later cases, not 13 newly repeated runs.
- Median controlled-comparison times: 1.490 s basic, 1.452 s window. Intent, live relevance, startup and offline judging were excluded; these are not shopper speed promises.
- Dollar cost is unknown without configured rates. Recorded tokens are not a billing reconciliation.
- No independent relevance study, production load test, live inventory, checkout or persistent personalization.

## Publication boundary

The assistant is already public. The original development repository stays private; a reviewed snapshot is published separately. The Pocket draft must not be accepted, merged or published until Justin approves its presentation. See [release provenance](public-source-release.md) and [the companion article](building-a-shopping-assistant-in-a-day.md).


## Live notebook views

See [live-notebooks.md](live-notebooks.md) for the shared-session Understand/Evaluate views, sourced methodology, evaluation opt-in, notebook reproducibility, dependencies and limitations. Saved benchmark results remain distinct from visitor requests.
