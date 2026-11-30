# Cradle — garment care and condition history

Cradle extends the shopping assistants' inspectable Python application with image/label extraction, an editable garment record, dated condition history, and confirmed tool actions. This version does **not** predict remaining garment life, manufacturing age, health percentages, environmental savings, or years added.

## Working experience

1. Start in **Wardrobe** with a prominent **Book a pickup** shortcut. Standard booking needs cleaning services and pickup details only; saving garments, photos and AI chat are optional. The plus button adds a garment by camera, upload or manual entry when the customer wants personalized care or history. Review extracted facts and confirm the label before saving.
2. Each garment has **Add to cart**, **Care guide**, and **Ask Cradle**. Ask Cradle attaches that garment as conversation context and immediately submits a visible opening prompt to summarize its saved details and suggest next steps. The general Ask Cradle navigation opens chat without submitting a prompt; its Wardrobe selector otherwise defaults to All. The garment's edit menu holds label/photos, details, care entries, scoped care guides and reminders.
3. **Book a pickup** opens **Cart** inside the Appointments tab with bottom navigation visible, not in a modal. **Cart** offers wash & fold, dry cleaning, wash & press, or cleaner review without requiring any garment records. Saved garments can be selected optionally with their own services. General service selections cover clothes not individually listed; the two types are shown separately in the summary.
4. **Checkout** combines pickup date, preferred window, sample location, notes and an editable order summary on one screen. The flow is just **Cart → Checkout**; no extra review screen. **Confirm demo pickup** saves a local demo appointment, clears only its selected cart services/items, and contacts no provider or payment service. A back link returns to the saved appointments list.
5. **Order again** in Cart and **Book again** in Appointments reuse a saved booking. The deterministic `reuse_appointment` action merges its services and garments into the current cart, deduplicates them and preserves existing garment service choices. Saved window/location/notes fill missing draft details; pickup date is cleared and must be selected again. Reusing an order never books it. Cart and editable pickup details persist in IndexedDB across tab changes/reloads; Edit cart retains the entered details. Successful confirmation clears the draft. Demo cancellation/return cannot add a real cleaning event.
6. Keep care entries and the last explicitly recorded cleaning. Repairs, spot treatments, unspecified historical care and demo appointments do not reset that clock. Calendar reminders remain secondary under Appointments and garment details.

Ask Cradle uses a sparkle icon, violet accent and visible AI label. Its navigation button stays unfilled when inactive; only the active destination has a filled background. The chat includes action pills. It can retrieve care evidence and prepare care, cart or demo-pickup proposals, each requiring explicit confirmation. Live human support is not connected; the care-expert option says so instead of fabricating a handoff.

The starter garments and their histories are synthetic. Their images are illustrations. No real pickup, price, provider availability or payment is claimed.

## Components and responsibilities

| Component | System | Responsibility |
|---|---|---|
| Interface | Streamlit custom component, HTML/CSS/JavaScript | Chat, camera/file upload, editable fields, wardrobe, cart, appointments, Ask Cradle, timeline, trace panel |
| Image processing | Pillow; OpenAI Responses API | Validate actual image bytes, bound dimensions, normalize orientation, strip metadata before sending; structured visible observations and label transcription |
| Typed records | Python / Pydantic | Validate garment, typed care event, cart, demo appointment, reminder and uploaded-guide schemas; enforce referential integrity and bounds |
| Shared care retrieval | LlamaIndex; BAAI/bge-small-en-v1.5 | Sentence retrieval with two adjacent sentences of context, reused from the earlier assistants' pattern |
| Uploaded-guide retrieval | Python lexical overlap | Search small user-supplied text/Markdown guides separately; identify these as unverified uploads; do not add private text to a shared persisted vector index |
| Agent | OpenAI Responses API | At most four tool rounds plus a structured final response; allowlisted tools, strict argument schemas, source-ID checks |
| Exact measures | Isolated in-memory SQLite + Python | Parameterized care counts and last typed cleaning date; days since cleaning. Legacy wear/ownership fields remain import-compatible but are absent from the customer UI and agent metrics |
| Actions | Python | Prepare on a copy; validate; require explicit confirmation; deduplicate repeated confirmation using action IDs |
| Personal record storage | Browser IndexedDB | Save records, photos and the current pickup draft on this browser; JSON import/export enables manual portability |
| Reminder delivery | Downloadable iCalendar file | All-day calendar event with alarm; delivery depends on the calendar's settings. No background notification service runs in Cradle |
| Debugging | Understand panel; JSON request export | Extracted fields, actual tool inputs/results, sources, SQL, model ID, timing and tokens. Does not expose hidden model reasoning |

## Actual tool contract

`read_wardrobe(garment_id)` returns known records and exact measures. A null ID asks for the whole wardrobe. It does not fetch another user's records or query an external provider.

`retrieve_care_guides(query, garment_id)` explicitly includes the recorded label, plus retrieved guide evidence. Label provenance identifies synthetic examples, user-confirmed text, or an unconfirmed transcription. A material name alone never authorizes a washing method.

`prepare_action(kind, garment_id, date, title, note, condition, care_type)` proposes a care log, condition update or reminder. `prepare_hamper(garment_id, service)` proposes a cart item. `prepare_pickup(items, services, pickup_date, pickup_window, location, notes)` proposes a demo appointment only after the required details are supplied. A service-only pickup has an empty `items` array and one or more validated `services`; an empty order is rejected. Each validates against a copy, carries a state fingerprint, and waits for confirmation; stale proposals are rejected. No tool books a real cleaner, charges a payment or sends a message.

Uploaded guides can be scoped to one garment. Retrieval excludes another garment's attached guides. A version-1 browser/export record migrates to version 2 without fabricating cleaning types for historical care events. Existing photos, history and reminders are retained. Cart and appointment references are validated and included in JSON portability. Optional `hamper_services` and appointment `services` fields default to empty lists on existing v2 imports. Service-only bookings never create placeholder garments or cleaning events.


The API key is read only by the Python server from private host settings. Model calls use `store=false`. Requests and uploaded images still go to the model provider; this setting is not a claim of zero provider retention. The actual selected model ID appears in each trace. The same current private Streamlit host settings are used by the existing shopper application.

## Data boundaries and limitations

- Records persist in the visitor's browser. This is not a cloud account, authenticated customer database, or automatic cross-device sync. Clearing browser data removes the local record. Export before moving devices.
- The server receives the state needed for an interaction in a temporary Streamlit session. Photos are sent for analysis only after the visitor selects Analyze. Raw image data is omitted from trace exports; wardrobe exports include photos.
- Care recommendations use supplied evidence. A citation validates its identity, not the truth or safety of every generated sentence. Human-reviewed image and care datasets and adversarial model runs remain necessary.
- A reminder is a planned check, not a scientifically determined wash interval. No automatic cleaning is scheduled.
- Last cleaning requires a typed wash or dry-clean entry. Missing cleaning dates show Not recorded; elapsed days alone never establish that cleaning is due. Demo bookings, simulated returns and provider examples are excluded from actual cleaning counts.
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

Customer wording uses **Cart**. Existing `hamper` schema keys and `prepare_hamper` tool identifiers remain stable for compatibility with saved records. The UI-only pickup draft is local to the current browser; JSON wardrobe export contains validated cart contents, not the unconfirmed pickup fields.

Assistant replies render a restricted, escaped Markdown subset (bold, paragraphs, lists, headings and inline code). Supported source markers are collected behind one **View sources** link per answer, keeping the prose clear. It opens an accessible source popover with recorded excerpts; original URLs must be valid HTTPS without embedded credentials. Unsupported HTML and citation IDs cannot create executable markup or fabricated source controls. The raw cited answer and evidence remain available in Understand. Response prompts prioritize brief, conversational advice and practical care steps over record summaries.

Each user question stores a server-derived garment snapshot (identity, name, category, condition and photo reference). Its card appears with that question in the conversation. Choosing a different garment places a pending card at the end of the thread, preserves any typed draft and does not submit a prompt until Send. The wardrobe's **Ask Cradle** action still submits a care question immediately. The assistant banner can be dismissed without leaving chat or changing its context. Selection is disabled during an in-flight request; errors restore the unsent draft.
