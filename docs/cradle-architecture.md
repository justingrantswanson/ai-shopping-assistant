# Cradle — garment care and condition history

Cradle extends the shopping assistants' inspectable Python application with image/label extraction, an editable garment record, dated condition history, and confirmed tool actions. This version does **not** predict remaining garment life, manufacturing age, health percentages, environmental savings, or years added.

## Working experience

1. Photograph or upload a garment or label, or enter its details manually.
2. Review the model's visible observations, label transcription, and uncertainty. Confirm the label before using it as garment-specific guidance. A label photo can be attached to an existing garment.
3. Ask a care question. The model can read the selected garment and history, retrieve care evidence, and prepare a requested action.
4. Review a proposed reminder or history entry before committing it. Manual forms use the same validated mutation functions.
5. Inspect condition photos and dated notes, recorded wears and care events, and optional cost per recorded wear. Download a calendar event or export the wardrobe to another device.

The three starter garments and their histories are synthetic. Their clothing images are illustrations, not evidence that a vision model inspected those garments. The cleaning-provider action creates an explicitly simulated handoff. No service is booked or paid for.

## Components and responsibilities

| Component | System | Responsibility |
|---|---|---|
| Interface | Streamlit custom component, HTML/CSS/JavaScript | Chat, camera/file upload, editable fields, wardrobe, timeline, care plan, trace panel |
| Image processing | Pillow; OpenAI Responses API | Validate actual image bytes, bound dimensions, normalize orientation, strip metadata before sending; structured visible observations and label transcription |
| Typed records | Python / Pydantic | Validate garment, event, reminder and uploaded-guide schemas; enforce referential integrity and bounds |
| Shared care retrieval | LlamaIndex; BAAI/bge-small-en-v1.5 | Sentence retrieval with two adjacent sentences of context, reused from the earlier assistants' pattern |
| Uploaded-guide retrieval | Python lexical overlap | Search small user-supplied text/Markdown guides separately; identify these as unverified uploads; do not add private text to a shared persisted vector index |
| Agent | OpenAI Responses API | At most four tool rounds plus a structured final response; allowlisted tools, strict argument schemas, source-ID checks |
| Exact measures | Isolated in-memory SQLite + Python | Parameterized counts; recorded wears and care entries; time owned from supplied purchase date; price divided by recorded wears |
| Actions | Python | Prepare on a copy; validate; require explicit confirmation; deduplicate repeated confirmation using action IDs |
| Personal record storage | Browser IndexedDB | Save records and photos on this browser; JSON import/export enables manual portability |
| Reminder delivery | Downloadable iCalendar file | All-day calendar event with alarm; delivery depends on the calendar's settings. No background notification service runs in Cradle |
| Debugging | Understand panel; JSON request export | Extracted fields, actual tool inputs/results, sources, SQL, model ID, timing and tokens. Does not expose hidden model reasoning |

## Actual tool contract

`read_wardrobe(garment_id)` returns known records and exact measures. A null ID asks for the whole wardrobe. It does not fetch another user's records or query an external provider.

`retrieve_care_guides(query, garment_id)` explicitly includes the recorded label, plus retrieved guide evidence. Label provenance identifies synthetic examples, user-confirmed text, or an unconfirmed transcription. A material name alone never authorizes a washing method.

`prepare_action(kind, garment_id, date, title, note, condition)` can propose a wear log, care log, condition update, or reminder. The proposal is validated against a copy of the state and tagged with its fingerprint. Confirmation rejects stale proposals. It cannot delete records, purchase supplies, book a cleaner, or send messages. The UI has a separate explicit delete flow.

The API key is read only by the Python server from private host settings. Model calls use `store=false`. Requests and uploaded images still go to the model provider; this setting is not a claim of zero provider retention. The actual selected model ID appears in each trace. The same current private Streamlit host settings are used by the existing shopper application.

## Data boundaries and limitations

- Records persist in the visitor's browser. This is not a cloud account, authenticated customer database, or automatic cross-device sync. Clearing browser data removes the local record. Export before moving devices.
- The server receives the state needed for an interaction in a temporary Streamlit session. Photos are sent for analysis only after the visitor selects Analyze. Raw image data is omitted from trace exports; wardrobe exports include photos.
- Care recommendations use supplied evidence. A citation validates its identity, not the truth or safety of every generated sentence. Human-reviewed image and care datasets and adversarial model runs remain necessary.
- A reminder is a planned check, not a scientifically determined wash interval. No automatic cleaning is scheduled.
- Days owned is calculated from a user-supplied purchase date. Recorded wear counts are incomplete unless the user logs all wears. Missing price/date values remain unknown. Sample provider events are excluded from actual cleaning counts.
- The public prototype has per-request bounds but no durable global spend quota or production abuse protection. Production hosting needs identity, isolation, quotas and operational monitoring.

## Academic origin and independent extension

Cradle originated as the owner's University of Illinois **MBA 565: Infonomics** academic project in 2025. The earlier academic prototype used Amazon Bedrock. This independently built extension uses the existing Python/Streamlit/OpenAI portfolio application. These are distinct implementations.

The strategic hypothesis is that a useful, maintained garment record can reduce repeated information entry and improve the continuity of care and service coordination. This prototype demonstrates that information flow. It does not establish retention gains, garment-life extension, or a profitable cleaning business.

## Future production architecture

The production path would replace browser-only storage with authenticated records, private image storage, explicit access grants, deletion/export controls, a background scheduler and provider event ingestion. External assistants could use the same service APIs, potentially through MCP. Those integrations are not implemented. Cradle's own interface would remain useful for visual review, correction and history.

## References and what was adapted

| Reference | Contribution and scope |
|---|---|
| [Illinois MBA 565 Infonomics](https://courses.illinois.edu/schedule/2025/summer/MBA/565) | Academic origin; information as a managed business asset |
| [IBM Build Multimodal Generative AI Applications](https://www.coursera.org/learn/build-multimodal-generative-ai-applications) | Combining image and language inputs |
| [IBM RAG and Agentic AI Capstone](https://www.coursera.org/learn/rag-and-agentic-ai-capstone-project) | Structured extraction from multimodal/unstructured inputs; the Cradle schema and implementation are project-specific |
| [Microsoft Applied Skills: Develop an agent with integrated tools](https://learn.microsoft.com/en-us/credentials/applied-skills/develop-an-agent-with-integrated-tools/) | Tool-integration pattern; this project does not run Azure Foundry or Azure Functions |
| [DeepLearning.AI Building and Evaluating Advanced RAG](https://www.deeplearning.ai/short-courses/building-evaluating-advanced-rag/) | Shared LlamaIndex retrieval/context-expansion lineage. This release does not benchmark all three taught retrieval methods |
| [TruLens RAG Triad](https://www.trulens.org/getting_started/core_concepts/rag_triad/) | Context relevance, groundedness and answer relevance; retained evaluation reference, not a completed Cradle score |
| [LangSmith evaluation](https://docs.langchain.com/langsmith/evaluation) | Organizing datasets, evaluators, experiments and regression checks. LangSmith does not execute the saved offline tests in this release |
| [CS50P Week 5](https://cs50.harvard.edu/python/weeks/5/) | Python unit testing and pytest |
| [IBM natural-language SQL agent lab](https://www.coursera.org/learn/fundamentals-of-building-ai-agents/ungradedLti/Um679/lab-build-a-natural-language-sql-agent) | Preserved Shopping Assistant 2.0 lineage. Cradle uses fixed parameterized SQL, not model-written write queries |
| [IBM Build AI Agents using MCP](https://www.coursera.org/learn/build-ai-agents-using-mcp) | Future external-assistant integration reference; no MCP endpoint in this release |

The care-evidence manifest lives in [knowledge.py](../cradle/knowledge.py). It distinguishes original application guides, short attributed Woolmark paraphrases, and user-supplied material. A general guide never substitutes for the specific garment label.
