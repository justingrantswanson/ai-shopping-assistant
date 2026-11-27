# Demo dataset provenance

20 original, AI-assisted wardrobe guides; 60 fictional clothing products; 300 size variants;
25 draft evaluation requests. Created for Knowledge Navigator on 2026-11-27.
No AARP content, employer data, scraped retailer catalog or real customer data is included.

**All product names, prices and stock are fictional.** There are no purchase links.
Guide text is illustrative, unreviewed general guidance, not third-party authority.
Evaluation source labels were drafted alongside the corpus and need independent human review.
This makes the benchmark useful for development, not evidence of general-market performance.

Edit the CSVs and Markdown files to replace this collection. Keep IDs unique and preserve
provenance. `sources.csv` is the allowlist for ingestion; files not listed there are not indexed.
Add only material you have permission to use. Save the source URL and licensing information.
Run `python scripts/seed_demo.py --overwrite` only to restore the current fictional dataset.


## Sleeve specifications · November 27, 2026

The existing shirts (P011–P020), crewneck knitwear (P041–P050) and light jackets
(P051–P060) are specified as long-sleeved fictional designs. Their descriptions
now explicitly say **long sleeves**. This is authored sample-catalog metadata,
consistent with the inspected category illustrations in `assets/`, not a verified
retailer attribute or exact-variant photograph. No product or variant was added.
Sleeve measurements, insulation and temperature/waterproof ratings remain unknown.

Description text is already passed to BGE indexing, the relevance check and answer
generation. The data hash invalidates the prior index; restart the app to reload
its cached engine. No new model, service, schema or relaxed relevance rule is used.
