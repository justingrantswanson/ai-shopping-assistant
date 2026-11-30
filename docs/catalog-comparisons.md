# Catalog comparisons in the AI Shopping Assistant

[Open the assistant](https://knowledge-navigator-zka6lg8b384rwspaxhsa5y.streamlit.app/?view=compare) · [Inspect the live trace](https://knowledge-navigator-zka6lg8b384rwspaxhsa5y.streamlit.app/?view=compare-notebooks) · [Original product discovery](https://knowledge-navigator-zka6lg8b384rwspaxhsa5y.streamlit.app/?view=live-notebooks)

I added catalog comparisons to the assistant’s original product and guide discovery experience. The feature keeps the shopper’s size and category when a budget changes and checks what becomes available across 60 fictional apparel styles and 300 size variants. The examples below use the bundled catalog, in-stock options, and USD.

| Shopper question | Catalog result |
| --- | --- |
| Do I have more choices in medium shirts or trousers under $80? | Six shirts and four trousers. |
| If my medium-shirt budget rises from under $70 to under $85, what do I gain? | Four styles become seven. Three additional shirts have medium prices of $73, $78, and $83. |
| Which category has the greatest share of styles with an available size under $80? | Tops. Ten of ten qualify. |
| What is the average starting price of linen shirts? | $60.50, using each style's cheapest in-stock size. |

## What happens on a turn

1. The configured OpenAI model receives the question, active preferences, recent conversation and the most recently displayed products. It selects shopping, an analytical query, a two-budget comparison, clarification, or an unsupported-data response.
2. For a comparison of named categories with size, stock or price constraints, a parameterized query counts distinct styles per category, including categories with zero matches. The same query returns the matching product IDs. For an open-ended analytical question, the model writes SQLite SELECT and supplies its parameters. The application executes it on a read-only catalog connection. Two catalog views expose one row per style or per size. A column allowlist is represented by the view definitions, and SQLite authorizes reads and a bounded set of functions. Execution time and result size are limited.
3. For a budget change, Python resolves the two inclusive price ceilings from the plan and prior filters. One parameterized query finds the starting price of each eligible product in the relevant size. Python compares the two sets of product IDs, reports the counts and displays cards for the difference. A strict budget of “under $70” includes prices up to $69.99.
4. OpenAI writes a shopper-facing explanation using references to the measured values. For two category counts, a verified lead states which category has more choices or whether they tie. Product examples are drawn from IDs returned by SQLite and hydrated with eligible variants. A relevant guide can be retrieved from the original guide index and linked when selected from that evidence. A pure statistic can be answered in prose alone. If explanation generation fails validation or is unavailable, the verified result is still shown.
5. **Understand — Traceability & debugging** shows the question, SQL, parameters, rows and downloadable request record. It reads the recorded output without executing the query again. Product and styling requests show the discovery trace. Query replay remains available through `run_select` and regression tests; reproducing a query cannot establish that it interpreted a question correctly.

Stock and prices describe a fictional snapshot. Sales history, returns, revenues and past inventory are outside the dataset. The model can choose incorrect filters, grouping or units. A failed query displays an explicit failure. Fixed example results are separate from live answers.

## Source and checks

- [Read-only query execution and budget calculations](../navigator/catalog_comparisons.py)
- [Comparison trace view](../navigator/compare_view.py)
- [Catalog regression tests](../tests/test_catalog_comparisons.py)
- [IBM's natural-language SQL lab](https://www.coursera.org/learn/fundamentals-of-building-ai-agents/ungradedLti/Um679/lab-build-a-natural-language-sql-agent). IBM uses LangChain and MySQL. This project uses the existing OpenAI client and SQLite.
