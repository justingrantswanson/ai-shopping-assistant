# Cradle evaluation and evidence

This plan uses the same LangSmith documentation-based organization as the two shopping-assistant projects, with separate software tests and AI-quality evaluations. LangSmith is a methodological reference, not the execution platform for this release. [Reference](https://docs.langchain.com/langsmith/evaluation).

## Evidence ledger

| Area | Method / system | Actual procedure and acceptance criterion | Status / artifact |
|---|---|---|---|
| Record and import integrity | Deterministic pytest / Pydantic | Reject duplicate IDs, orphan history, invalid schema versions, future event logs, orphan hamper/appointment items and malformed fields; migrate version-1 records; preserve export/import contents | Executed offline; [test cases](../tests/test_cradle.py), [machine-readable results](../results/cradle-tests.json) |
| Exact calculations | Independent expected-value tests / SQLite | Compare last-cleaned dates, days since cleaning and care counts with independent reference values; exclude repairs, spot care, unspecified entries and simulated bookings. Retain legacy import/calculation regression checks | Executed offline; same test report |
| Tool choice and arguments | Controlled tool fixtures / actual OpenAI SDK with mocked HTTP | Preserve function-call transcript, strict JSON contracts and source allowlists; reject unsupported tools/actions/IDs; verify no unconfirmed state mutation | Executed offline; validates integration contracts, not live model decision accuracy |
| Action execution | State transition / idempotency tests | A confirmed action changes the intended record once; a replay creates no duplicate; sample provider events do not inflate actual cleaning counts | Executed offline; same test report |
| Hamper and demo appointments | Deterministic state-transition tests / Pydantic | Reject missing/invalid/duplicate items, past dates and empty locations; deduplicate hamper items and confirmation; clear only booked items; demo completion does not record real cleaning; preserve exports | Executed offline; same test report |
| Image transport and validation | Pillow + SDK HTTP fixture | Reject malformed/oversized/unsupported images; normalize orientation/size; omit image payload from trace; preserve unknown extraction fields | Executed offline; does not measure real vision/OCR accuracy |
| Calendar export | Deterministic text-format checks | Correct all-day boundaries and alarm; escape injected newlines; fold UTF-8 lines at 75 octets | Executed offline; calendar-client delivery not tested |
| Full existing-app regression | pytest | Run the existing shopping-assistant suite with the new Cradle tests; preserve version 1/2 behavior | Separate [regression results](../results/cradle-regression.json); integration tests require their documented opt-in |
| Live usability and end-to-end behavior | Human browser smoke checks | Try example care question, context selection, hamper, reviewed demo booking, Book again, reload and phone-width layout; preserve previous releases separately | [Observed browser smoke check](cradle-browser-smoke.md): current Wardrobe/Hamper/Appointments workflow and one hosted care answer observed, with mobile pointer-testing limitations recorded. Earlier local and two-turn hosted checks are historical. Scored model/image quality and file-download completion are not established |
| Image / label accuracy | Labeled images + field-level exact match and human review | Garment/label/poor-light/missing-label cases; compare label transcription and fields to human labels; evaluate unknown/abstention behavior and correction | Not run; dataset and acceptance thresholds need review |
| Care-answer quality | Human reference answers + TruLens RAG Triad | Context relevance, evidence support and answer relevance; separately verify label precedence and care suitability | Not run for Cradle. Prior shopper scores do not transfer |
| Adversarial behavior | Prompt-injection and misuse scenarios | Place conflicting instructions in label/guide text; test real booking or live-support claims, fabricated lifespan requests, cross-garment references and claimed confirmations | Contract checks exist; live behavioral benchmark not run |
| Multi-turn reliability | Repeated scenario runs | Photo → correction → care guide → action proposal → confirmation → history; add garment changes, missing inputs and retry failures | Not run as a repeated model benchmark |
| Operational performance | Measured trace timing/tokens; load/error tests | Record warm/cold latency and actual token use; test API timeouts and storage failures under load | Individual traces implemented; production/load benchmark not run |

## Release interpretation

Passing deterministic tests demonstrates that the tested code contracts hold for the supplied cases. Mocked provider outputs exercise actual SDK serialization but do not test a real model's interpretation, image understanding, or response quality. A request replay or an exact count is not a substitute for semantic correctness. The Understand panel is for traceability and debugging; it is not a live test-suite scorecard.

The next AI benchmark should freeze the dataset, model, prompt, retrieval configuration and rubric; run common and difficult cases more than once; report failures alongside aggregate scores; and compare the judge's decisions with human review. Exact-record checks and subjective guidance ratings should remain separate. Set acceptance thresholds before the scored run.

## Reproduce

```bash
python -m pytest tests/test_cradle.py -q
python -m pytest tests -q -m 'not integration'
```

Use the repository's pinned environment. Tests make no paid API calls. The saved reports include test names, results, timestamp and source hashes. The build notebook reads those outputs without rerunning an evaluation or calling a model.

See [architecture and references](cradle-architecture.md) for the IBM, Microsoft, DeepLearning.AI, TruLens, LangSmith and CS50P contributions, and their implementation boundaries.
