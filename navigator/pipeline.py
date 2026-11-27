"""Intent -> eligible candidates -> relevance filtering -> grounded answer."""
import time
import uuid
from datetime import datetime, timezone
from .catalog import eligible_products, products_satisfy_filters, catalog_categories
from .config import Config
from .filters import explicit_filters
from .generation import OpenAIModel, estimate_cost, AnswerValidationError
from .schema import Filters
from .experience import conversation_filters, follow_up_candidates, select_follow_ups, starter_intent, STARTERS
from .relevance import (POLICY_VERSION, candidate_records, apply_decisions,
                        permitted_branches, empty_message)


class Pipeline:
    def __init__(self, retrieval, config: Config = Config(), model_factory=None):
        self.retrieval = retrieval
        self.config = config
        self.model_factory = model_factory or OpenAIModel

    def run(self, query: str, method="basic", mode="all", controls=None, history=None, use_llm=False,
            interpret_request=True, previous_filters=None, source_action=None, action_filters=None,
            relevance_filter=None):
        query = query.strip()
        if not query or len(query) > self.config.max_query_chars:
            raise ValueError(f"Enter a request between 1 and {self.config.max_query_chars} characters.")
        if method not in {"basic", "window"} or mode not in {"all", "content", "products"}:
            raise ValueError("Unknown retrieval configuration or output mode")
        # Offline callers retain a clearly labelled retrieval baseline. The shopper UI
        # always requests the filter, including when the API is unavailable.
        enforce = use_llm if relevance_filter is None else relevance_filter
        if source_action and enforce:
            interpret_request = True
        started = time.perf_counter()
        history = history or []
        inferred = explicit_filters(query)
        content_query = product_query = resolved_request = query
        route, clarification = "both", None
        intent_strategy = "original_query_explicit_filters"
        category_action, missing_category = "preserve", None
        companion_categories = []
        fulfillment = {"product_kind":"direct", "requested_category":None, "companion_categories":[]}
        product_filters = None
        product_selection = {"strategy":"not_run", "pool_limit":0, "selected_categories":[]}
        model = self.model_factory(self.config) if use_llm else None
        warnings, stage_ms, stage_usage, calls = [], {}, {}, {}
        filters = (Filters.model_validate(action_filters) if action_filters is not None else
                   conversation_filters(previous_filters, inferred, inferred, controls))
        branches = permitted_branches(route, mode)
        raw_articles, raw_products, articles, products = [], [], [], []
        decisions, candidates, follow_ups = [], [], []
        answer, answer_status, response_message = None, "disabled", None
        relevance_status = "not_run" if enforce else "disabled_baseline"
        status, suggestion_source = "baseline", "none"

        def invoke(name, callback):
            tick = time.perf_counter()
            before = model.usage()
            calls[name] = calls.get(name, 0) + 1
            try:
                return callback()
            finally:
                stage_ms[name] = round((time.perf_counter() - tick) * 1000, 2)
                after = model.usage()
                stage_usage[name] = {key: after.get(key, 0) - before.get(key, 0)
                                     for key in ("input_tokens", "output_tokens")}

        def finish():
            usage = model.usage() if model else {"input_tokens": 0, "output_tokens": 0}
            return {
                "schema_version": 4, "run_id": str(uuid.uuid4()),
                "created_at": datetime.now(timezone.utc).isoformat(), "query": query,
                "resolved_request": resolved_request, "route": route, "branches": branches,
                "content_query": content_query, "product_query": product_query,
                "intent_strategy": intent_strategy, "method": method, "mode": mode,
                "category_action": category_action, "missing_catalog_category": missing_category,
                "fulfillment": fulfillment,
                "product_selection":product_selection,
                "product_search_filters":product_filters.model_dump() if product_filters else None,
                "filters": filters.model_dump(), "articles": articles, "products": products,
                "answer": answer, "answer_status": answer_status, "status": status,
                "response_message": response_message, "warnings": warnings,
                "stage_ms": stage_ms, "stage_usage": stage_usage, "stage_calls": calls,
                "retrieved_articles": raw_articles, "retrieved_products": raw_products,
                "relevance": {"enabled": enforce, "policy_version": POLICY_VERSION if enforce else None,
                    "status": relevance_status, "decisions": decisions,
                    "candidate_count": len(raw_articles) + len(raw_products),
                    "approved_count": len(articles) + len(products)},
                "follow_ups": follow_ups, "suggestion_source": suggestion_source,
                "candidate_action_ids": [c["id"] for c in candidates], "source_action": source_action,
                "previous_filters": previous_filters,
                "latency_ms": round((time.perf_counter()-started)*1000, 2),
                "usage": usage, "estimated_api_cost_usd": estimate_cost(usage) if model else 0.0,
                "model_provider": "openai" if model else None,
                "model_id": self.config.model_id if model else None,
                "reasoning_effort": self.config.reasoning_effort if model else None,
                "embedding_model": self.config.embedding_model,
                "embedding_revision": self.config.embedding_revision,
                "dataset_version": self.retrieval.version,
                "settings": {"chunk_size": self.config.chunk_size, "chunk_overlap": self.config.chunk_overlap,
                    "window_size": self.config.window_size, "top_k": self.config.top_k,
                    "evidence_char_limit": self.config.evidence_chars},
            }

        if enforce and model is None:
            status = relevance_status = "unavailable"
            answer_status = "unavailable"
            response_message = "I can't check matches right now. Please try again later."
            warnings.append("Relevance filtering requires enabled OpenAI access; unreviewed matches are withheld.")
            return finish()

        if model and interpret_request:
            try:
                intent = starter_intent(query)
                intent_strategy = ("server_starter" if query in STARTERS else "server_action") if intent else "openai"
                if intent is None:
                    intent = invoke("interpret", lambda: model.interpret(query, history))
                route, resolved_request = intent.route, intent.resolved_request
                clarification = intent.clarification_question
                content_query, product_query = intent.content_query, intent.product_query
                inferred = intent.filters
                companion_categories = list(dict.fromkeys(intent.companion_categories))
                # Existing UI constraints persist. Action patches are already explicit;
                # old context text in a chip must not resurrect old filter values.
                # Model interpretation handles negations/corrections. Do not let
                # a keyword match for 'not a shirt' overwrite 'dresses'. The
                # small regex parser is only for the offline retrieval baseline.
                explicit = Filters()
                category_action = intent.category_action
                if inferred.category is not None:
                    category_action = "replace"
                if route in {"guides", "clarify", "out_of_scope"}:
                    inferred = Filters()
                    explicit = Filters()
                    category_action = "preserve"
                filters = (Filters.model_validate(action_filters) if action_filters is not None else
                           conversation_filters(previous_filters, inferred, explicit, controls,
                                                category_action=category_action))
                branches = permitted_branches(route, mode)
            except Exception as error:
                status = "intent_unavailable"
                answer_status = "unavailable"
                response_message = "I couldn't understand that request just now. Please try again."
                warnings.append(f"Intent processing failed ({type(error).__name__}); no unreviewed results are shown.")
                return finish()

        if route in {"clarify", "out_of_scope"}:
            status = route
            response_message = (clarification or "What item, occasion, or wardrobe question can I help with?") if route == "clarify" else (
                "I can help with clothing, outfits and wardrobe guides. I don't have retailer account, order or unrelated information.")
            return finish()
        if not any(branches.values()):
            status = "mode_excluded"
            response_message = "Your current Explore setting excludes the result type this request needs. Change it in Refine your search to continue."
            return finish()

        if branches["guides"]:
            tick = time.perf_counter()
            raw_articles = self.retrieval.content(content_query, method)
            stage_ms["content_retrieval"] = round((time.perf_counter()-tick)*1000, 2)
        if branches["products"]:
            tick = time.perf_counter()
            available_categories = catalog_categories(self.config.database)
            product_filters = filters
            fulfillment["requested_category"] = filters.category
            if filters.category and filters.category not in available_categories:
                missing_category = filters.category
                companions = [c for c in companion_categories if c in available_categories]
                if companions:
                    fulfillment.update(product_kind="companions", companion_categories=companions)
                    product_filters = filters.model_copy(update={"category":None})
                    product_query = f"Clothing to wear with {filters.category}: " + ", ".join(companions) + ". " + resolved_request
                    eligible = [p for p in eligible_products(self.config.database, product_filters) if p["category"] in companions]
                else:
                    eligible = []
            else:
                eligible = eligible_products(self.config.database, filters)
            diversify = bool(enforce and not product_filters.category and
                             len({p['category'] for p in eligible}) > 1)
            product_selection.update(strategy="category_coverage_v1" if diversify else "similarity_top_k",
                pool_limit=min(len(eligible), self.config.product_pool_k if diversify else self.config.top_k))
            raw_products = (self.retrieval.products(product_query, eligible, diversify=True) if diversify else
                            self.retrieval.products(product_query, eligible)) if eligible else []
            product_selection['selected_categories'] = list(dict.fromkeys(p['category'] for p in raw_products))
            stage_ms["product_retrieval"] = round((time.perf_counter()-tick)*1000, 2)
            if not products_satisfy_filters(raw_products, product_filters) or (
                fulfillment["product_kind"] == "companions" and any(p["category"] not in fulfillment["companion_categories"] for p in raw_products)
            ):
                raise ValueError("Product validation failed; refusing to display invalid matches")
        if enforce:
            if raw_articles or raw_products:
                try:
                    batch = candidate_records(raw_articles, raw_products)
                    result = invoke("relevance", lambda: model.filter_relevance(resolved_request, batch,
                                    product_filters or filters, fulfillment=fulfillment))
                    articles, products = apply_decisions(result, raw_articles, raw_products)
                    decisions = [d.model_dump() for d in result.decisions]
                    relevance_status = "completed"
                except Exception as error:
                    articles, products = [], []
                    status = "relevance_unavailable"
                    relevance_status = "unavailable"
                    answer_status = "unavailable"
                    response_message = "I couldn't check the matches just now. Please try again."
                    warnings.append(f"Relevance processing failed ({type(error).__name__}); candidates are withheld, not treated as no matches.")
                    return finish()
            else:
                relevance_status = "no_candidates"
        else:
            articles, products = raw_articles, raw_products

        effective_mode = "all" if all(branches.values()) else "content" if branches["guides"] else "products"
        if not articles and not products:
            status = answer_status = "no_matches"
            response_message = (f"I don't have {missing_category} in this catalog. You can choose another category in Refine your search."
                                if missing_category and not branches["guides"] else empty_message(branches, filters))
            # Recovery is offered only for an eligible-product search with zero SQL
            # candidates, not for arbitrary semantic rejects or service failures.
            if branches["products"] and not raw_products and not missing_category and filters.max_price is not None:
                candidates = follow_up_candidates(resolved_request, [], [], filters, "products")
                candidates = [c for c in candidates if c["id"] == "clear-budget"]
                follow_ups, suggestion_source = select_follow_ups(candidates)
            return finish()

        status = "results" if enforce else "baseline"
        candidates = follow_up_candidates(resolved_request, articles, products, filters, effective_mode)
        # Don't suggest irrelevant recovery or checklist actions from rejected evidence.
        if enforce:
            candidates = [c for c in candidates if c["id"] != "clear-budget"]
        if model:
            try:
                answer = invoke("generation", lambda: model.answer(resolved_request, articles, products, history,
                                candidates=candidates, fulfillment=fulfillment)).model_dump()
                answer_status = "insufficient_evidence" if answer["insufficient_evidence"] else "generated"
            except AnswerValidationError as error:
                answer_status = "validation_failed"
                warnings.append(f"The generated answer was withheld: {error}.")
            except ValueError:
                answer_status = "validation_failed"
                warnings.append("The generated answer failed evidence validation and was withheld.")
            except Exception as error:
                answer_status = "unavailable"
                warnings.append(f"OpenAI answering unavailable ({type(error).__name__}); approved results remain available.")
        follow_ups, suggestion_source = select_follow_ups(candidates, answer.get("follow_up_ids", []) if answer else [])
        return finish()
