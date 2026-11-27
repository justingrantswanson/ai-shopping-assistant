"""Paired runs, TruLens triad judgments, deterministic checks and exportable traces."""
import json
import math
import time
from datetime import datetime, timezone
from .catalog import products_satisfy_filters, read_csv
from .generation import estimate_cost, make_client
from .schema import Filters


class OpenAIJudge:
    def __init__(self, config, provider=None):
        if provider is None:
            from .judge_provider import ResponsesJudgeProvider
            provider = ResponsesJudgeProvider(model_engine=config.judge_model_id, client=make_client(config))
        self.provider = provider
        self.model_id = config.judge_model_id

    def score(self, record):
        if not record.get("answer"):
            return {"context_relevance":None,"groundedness":None,"answer_relevance":None,
                "judge_status":"not_run_no_generated_answer","judge_usage":None,"judge_cost_usd":None}
        before = self.provider.token_usage()
        started = time.perf_counter()
        evidence = "\n\n".join(a["text"] for a in record["articles"])
        if record["products"]:
            evidence += "\n\nPRODUCT FACTS:\n" + json.dumps(record["products"])
        answer = record["answer"]["answer"]
        scores, reasons = {}, {}
        calls = {
            "context_relevance":lambda:self.provider.context_relevance_with_cot_reasons(record["query"],evidence),
            "groundedness":lambda:self.provider.groundedness_measure_with_cot_reasons(evidence,answer),
            "answer_relevance":lambda:self.provider.relevance_with_cot_reasons(record["query"],answer),
        }
        failures = []
        for name, call in calls.items():
            try:
                score, reason = call()
                scores[name] = float(score) if math.isfinite(float(score)) else None
                reasons[name] = reason
                if scores[name] is None:
                    failures.append(name)
            except Exception as error:
                scores[name] = None
                reasons[name] = {"error_type":type(error).__name__}
                failures.append(name)
        usage = {key:self.provider.token_usage()[key]-before[key] for key in before}
        return {**scores,"judge_status":"partial_failure" if failures else "measured","judge_model_id":self.model_id,
            "judge_reasons":reasons,"judge_usage":usage,"judge_cost_usd":estimate_cost(usage,"JUDGE"),
            "judge_latency_ms":round((time.perf_counter()-started)*1000,2)}


def deterministic_metrics(record, case):
    expected = set(filter(None,case["expected_sources"].split("|")))
    actual = {a["article_id"] for a in record["articles"]}
    product_case = case["mode"] in {"all","products"}
    expected_filters = Filters.model_validate_json(case["filters_json"])
    # Evaluate against the case's expected constraints, not just the router's output.
    constraints = products_satisfy_filters(record["products"],expected_filters) if product_case else None
    expected_empty = case["expect_no_products"] == "true"
    return {
        "expected_source_recall":len(expected & actual)/len(expected) if expected else None,
        "product_constraints_pass":int(constraints) if constraints is not None else None,
        "product_result_presence_correct":int(bool(record["products"]) != expected_empty) if product_case else None,
        "citation_ids_valid":int(set(record["answer"]["citation_ids"]).issubset(actual)) if record["answer"] else None,
        "human_review":None,"product_relevance_human":None,
    }


def run_evaluation(pipeline, use_llm=False, judge=None, limit=None, repeats=1, on_record=None):
    cases = read_csv(pipeline.config.root / "data/evaluation_questions.csv")
    if limit:
        cases = cases[:limit]
    records = []
    for repeat in range(repeats):
        for i, case in enumerate(cases):
            methods = ("basic","window") if (i+repeat)%2 == 0 else ("window","basic")
            for method in methods:
                # Each paired run starts with identical empty conversation. Expected labels
                # are for evaluation only: they are never supplied as UI controls or evidence.
                record = pipeline.run(case["query"],method=method,mode=case["mode"],use_llm=use_llm,
                                      interpret_request=False,relevance_filter=False)
                record.update({"question_id":case["question_id"],"repeat":repeat+1,
                    "expected_behavior":case["expected_behavior"],"label_review_status":case["review_status"]})
                record.update(deterministic_metrics(record,case))
                record.update({"context_relevance":None,"groundedness":None,"answer_relevance":None,
                    "judge_status":"not_run","judge_usage":None,"judge_cost_usd":None})
                if judge:
                    try:
                        record.update(judge.score(record))
                    except Exception as error:
                        record["judge_status"] = f"failed:{type(error).__name__}"
                records.append(record)
                if on_record:
                    on_record(record)
    return {"schema_version":1,"created_at":datetime.now(timezone.utc).isoformat(),
        "dataset_kind":"fictional_demo","label_status":"AI-assisted draft labels; independent human review pending",
        "scope":"retrieval baseline: paired basic/window; identical product pipeline; intent and relevance filtering disabled",
        "relevance_filter_enabled":False,
        "intent_strategy":"Original queries and explicit filter parser fixed across methods; OpenAI interpretation is evaluated separately.",
        "model_enabled":use_llm,"judge_enabled":judge is not None,"question_count":len(cases),
        "repeats":repeats,"timing_note":"Index/model initialization excluded; method order alternates; warm-cache timings.",
        "records":records}

