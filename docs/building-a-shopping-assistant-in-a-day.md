# What changes when you can build a shopping assistant in a day?

By Justin Swanson

**A working prototype makes an idea easier to test. The larger business decision still depends on the quality of its data, the choices it makes, and evidence that it helps shoppers.**

I built an AI shopping assistant within a day using AI coding assistance. It recommends clothing from a small catalog and answers product, styling and care questions using recorded product facts and guides. The working version includes a live interface, retrieval, source links, tests and an evaluation notebook.

“Built in 24 hours” describes the initial working prototype. It does not mean a production retail system was finished in a day. The catalog contains 60 fictional products and 20 original AI-assisted guides; it has no live inventory, checkout or customer history. Portfolio presentation and public-source preparation continued afterward.

The useful question for me is what this changes about how a business decides where to invest.

## A prototype can make the decision more concrete

A conversational shopping concept is easy to describe in a presentation. A working version exposes the decisions hidden inside it: what counts as a relevant recommendation, which filters remain active, when guidance is enough, and what the assistant should do when the requested item does not exist.

Building this version let me examine those questions directly. I could change the experience, inspect the retrieved evidence and test the result without first specifying an entire retail integration.

For a business, I would use that early prototype to narrow a pilot: choose one shopping task, define what success means and learn whether shoppers can complete it. A fast build reduces the commitment needed to explore an idea. It does not establish demand or commercial value.

## The difficult work showed up in the data and decisions

Three failures were more useful than a polished opening screen.

| Observation | Change made | Business implication |
| --- | --- | --- |
| A weekend packing request returned only shorts. | Added category coverage for broad requests before the relevance check. | Individually similar items can still make a poor overall recommendation set. |
| A dress request remained constrained by a previous shirts filter. | Made category changes explicit and allowed clearly labeled companion items when appropriate. | The system must distinguish a new need from a refinement of the previous one. |
| Long-sleeve requests returned no products because sleeve facts were missing. | Recorded long sleeves in 30 existing fictional product descriptions and ran four targeted checks. | An assistant cannot reliably answer a product question when the supporting attribute is absent. |

The sleeve correction did not require adding products or lowering the relevance standard. It required better records. In a real retailer, those facts would need verification against product specifications, with an owner for maintaining them.

These examples changed what I would prioritize next: product information, clear interaction rules and useful failure behavior. A more impressive answer model alone would not resolve those gaps.

## Evaluation should inform a decision

I compared basic retrieval with sentence-window retrieval on six fixed questions, producing 12 answers. Both methods found the expected sources in that selected set. Model-judged scores were mixed: sentence windows scored slightly higher on groundedness and lower on answer relevance.

I kept basic retrieval as the default. The comparison did not establish an overall winner, and one score difference appeared to come from how the evaluator split an answer into claims. Reviewing the answer and its evidence mattered more than treating the score as a verdict.

Separate shopper checks covered filters, missing categories, packing requests and care questions. I approved 12 of the original 13 examples overall; the remaining example prompted the sleeve correction. Four targeted follow-ups passed their technical checks, while the revised example still needs human review. Candidate-level relevance labels remain incomplete, so I cannot claim measured precision or a false-rejection rate.

That is enough to explain the decisions made during this prototype. It is not evidence of production readiness.

## Build versus buy becomes a more specific conversation

This experience would make me a better buyer as well as a better prototype builder. I can bring concrete questions to a vendor: how does it enforce size and price on the same variant, handle a category change, explain missing items, expose evidence and measure failed searches?

Owning a prototype does not remove the work of catalog integrations, permissions, monitoring, operational support and ongoing evaluation. Those are part of the build-versus-buy decision. I would compare the cost and control of maintaining those capabilities with the capabilities and constraints of a vendor, rather than extrapolating from the speed of this initial build.

## What would justify further investment?

My next step would be a narrow pilot with verified product data and realistic shopper tasks. I would measure task completion and irrelevant recommendations first, then end-to-end response time and cost per completed conversation.

Clicks and add-to-cart actions could show engagement, but they would not establish incremental sales. A later controlled experiment would be needed to assess effects on conversion or revenue. The saved notebook timings isolate retrieval and answer generation; they are not a promise about the full hosted experience.

The business value of a one-day build is the opportunity to learn sooner. The investment decision still rests on whether the assistant helps people make better shopping decisions, at a cost and level of reliability the business can support.

---

[Explore the live assistant](https://knowledge-navigator-zka6lg8b384rwspaxhsa5y.streamlit.app/?view=assistant) · [Review the evaluation](evaluation-results.md) · [Inspect the code](https://github.com/justingrantswanson/ai-shopping-assistant)
