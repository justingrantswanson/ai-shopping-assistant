# Shopping Assistant 1.0 & 2.0

[Shopping Assistant 2.0 — Find & Compare Products](https://knowledge-navigator-zka6lg8b384rwspaxhsa5y.streamlit.app/?view=compare-notebooks) · [Catalog comparisons and checks](docs/catalog-comparisons.md)

[Shopping Assistant 1.0 — Find Products & Get Style Advice](https://knowledge-navigator-zka6lg8b384rwspaxhsa5y.streamlit.app/?view=assistant) · [Read the business perspective](docs/building-a-shopping-assistant-in-a-day.md)

Built by Justin Swanson with AI coding assistance. The initial working prototype was built and deployed within one day on November 27, 2026. The one-day build refers to version 1.0; presentation refinements and public-source preparation continued afterward. The original Personal Shopper prototype is now Shopping Assistant 1.0.

A conversational shopping prototype combining **product recommendations, product details, and source-backed styling/care guidance**. Shoppers can refine preferences, explore a product tray and open cited guides from the answer.

Built with **Python, Streamlit, LlamaIndex, BGE embeddings, SQLite, OpenAI and TruLens**. The dataset has **20 original AI-assisted guides, 60 fictional products and 300 size variants**. Category illustrations are shared, not exact variant photographs. No employer content, checkout or live retailer inventory is included.

## Start with the walkthroughs

| Read | What it explains |
| --- | --- |
| [Build notebook](notebooks/01_build.ipynb) | Data → chunks/embeddings → variant eligibility → candidate selection → checked answers |
| [Evaluation notebook](notebooks/02_evaluate.ipynb) | Saved checks, human review, the sleeve correction, retrieval results, time and tokens |
| [Measured findings](docs/evaluation-results.md) | Decision, evidence and limitations |
| [Architecture](docs/architecture.md) | Responsibilities, settings and branches |
| [Portfolio handoff](docs/portfolio-handoff.md) | Project narrative, presentation status and limitations |

Both notebooks include actual kernel outputs. The build notebook runs local ingestion/retrieval and reads saved shopper traces; BGE may download on first execution. The evaluation notebook reads saved reports. Neither makes OpenAI calls. Streamlit's notebook readers let visitors toggle Python code on or off.

## Evidence and decision

**Keep basic retrieval as the default.** Six fixed content questions were answered with basic and sentence-window retrieval. All 12 answers received TruLens scoring. Both methods found every draft expected source; answer-quality scores were mixed. This small experiment does not establish an overall advantage for window retrieval or production accuracy.

The shopper set contains seven reused flow-v4 requests and six later cases. Justin Swanson approved examples **1–11 and 13** overall. Example **12** led to recording long sleeves in 30 existing fictional descriptions. Four targeted follow-up cases passed; the revised output still awaits human approval. Detailed rubric fields and candidate relevance labels remain unreviewed.

Saved verification: **94 offline checks**, **15 focused checks** after the answer-instruction correction, and **14 interaction checks** after the UI refresh passed. These suites overlap and are not additive. The earlier real-BGE integration check is preserved separately. See [findings](docs/evaluation-results.md) for scope and evidence.

## How it works

1. **Interpret:** exact starters/checklists use server-owned routes; other requests use structured OpenAI intent. Python applies current preferences and allowed result types.
2. **Retrieve:** SQLite enforces size, stock and price on the same variant. LlamaIndex/BGE finds product/guide candidates. Broad product requests use bounded category coverage.
3. **Check:** one OpenAI call evaluates candidates; Python validates complete ID coverage and keeps approved evidence only.
4. **Respond:** OpenAI summarizes approved evidence and selects allowed follow-ups. Python validates references; Streamlit displays the answer, product cards and guide links.

General searches use up to three logical model calls, exact starters/checklists up to two, and opening a guide zero. SDK retries may add transport attempts. Results can include products, guides, both or neither. Missing categories may produce labeled companions when alternatives are permitted; hard constraints remain intact.

Interactive model: `gpt-6-luna`, reasoning `none`. Saved offline judge: `gpt-6.1-terra`, reasoning `low`. Embeddings: `BAAI/bge-small-en-v1.5`, pinned in configuration. Models are pretrained; runtime work is inference. TruLens evaluates offline, separately from live relevance checking. No AWS account is required.

## Run locally or in Codespaces

Use Python 3.12 for the recorded development environment. Open this repository in a Codespace (the dev container runs bootstrap automatically), or clone it locally:

```bash
git clone https://github.com/justingrantswanson/ai-shopping-assistant.git
cd ai-shopping-assistant
bash scripts/bootstrap.sh
bash scripts/start.sh
```

Open port **8501**; use the **Knowledge Navigator** kernel for notebooks. The shopper requires private OpenAI access. Raw retrieval and report readers do not. Credentials remain server-side. See [setup/hosting reference](docs/deployment.md).

Views: `?view=assistant`, `?view=build`, `?view=evaluation`, `?view=evaluate-notebook`, `?view=architecture`. Technical settings/traces are at `?view=diagnostics`.

## Reproduce deliberately

This presentation pass requires no new paid evaluation. Reports retain their original run IDs, data hashes, code commits, usage and timestamps. The paired comparison used the pre-sleeve dataset and disabled intent/relevance to isolate retrieval. Full-flow acceptance and sleeve checks are separate evidence sets.

For a future new run:

```bash
.venv/bin/python -m pytest -q -m 'not integration'
.venv/bin/python scripts/run_portfolio_evaluation.py --with-llm
```

The second command makes paid calls and overwrites corresponding exports. Add `--phase acceptance` or `--phase comparison` to limit it. Reading saved notebooks/reports incurs no API charges. Dollar cost is unknown without configured per-token rates.

References: [evaluation plan](docs/evaluation-plan.md), [relevance contract](docs/relevance-filtering.md), [conversation experience](docs/conversation-experience.md), [data provenance](data/README.md).

## Publication status

The assistant is publicly hosted on Streamlit Community Cloud. This repository is a clean public source snapshot; it does not include the private development history or credentials. The separate Pocket portfolio integration and companion article remain an unpublished draft for review. See [release provenance](docs/public-source-release.md).

The hosted UI was checked after deployment, but no additional paid response benchmark was run as part of source publication. This prototype has no application-level daily quota, durable spend cap or bot protection. Operator API usage is billable; do not treat prepaid credit or budget alerts as an application-enforced limit.

Future research can add independent relevance labels, more questions/repetitions, real sources and hosted performance measurements. Hybrid retrieval, reranking, auto-merging, business-performance ranking and persistent personalization are not implemented.


## Live traceability and debugging

The `?view=live-notebooks` (1.0) and `?view=compare-notebooks` (2.0) views pair the shopper with one **Understand** panel. It reads the completed request record without rerunning retrieval, SQL or model calls. Discovery traces show interpretation, filters, selected evidence, timing and tokens; comparison traces show SQL, parameters and results. Download the record to reproduce inspection or evaluation locally. The live Evaluate panel has been removed; evaluation helpers, notebooks, tests and saved evidence remain available separately. [Exact runtime flow, course sources, dependencies and limitations](docs/live-notebooks.md).
