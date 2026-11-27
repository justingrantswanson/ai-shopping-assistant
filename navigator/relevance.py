"""Candidate contracts and deterministic enforcement around an LLM relevance filter.

The model classifies evidence; Python owns IDs, completeness and displayed records.
An embedding score is a relative ranking signal, never a relevance probability.
"""
from .schema import RelevanceResult

POLICY_VERSION = "relevance-v3"


def candidate_records(articles, products):
    records = []
    for article in articles:
        records.append({"candidate_id": "guide:" + article["node_id"], "kind": "guide",
            "article_id": article["article_id"], "title": article["title"], "text": article["text"]})
    for product in products:
        records.append({"candidate_id": "product:" + product["product_id"], "kind": "product",
            **{k: product[k] for k in ("product_id", "name", "description", "category", "material", "color", "tags", "variants") if k in product}})
    ids = [r["candidate_id"] for r in records]
    if len(ids) != len(set(ids)) or len(records) > 10:
        raise ValueError("Candidate batch must have at most ten unique IDs")
    return records


def validate_decisions(result, candidates):
    result = RelevanceResult.model_validate(result)
    actual = [d.candidate_id for d in result.decisions]
    expected = {c["candidate_id"] for c in candidates}
    if len(actual) != len(set(actual)) or set(actual) != expected:
        raise ValueError("Relevance decisions must cover every candidate exactly once")
    return result


def apply_decisions(result, articles, products):
    result = validate_decisions(result, candidate_records(articles, products))
    approved = {d.candidate_id for d in result.decisions if d.keep}
    # Preserve retrieval order, facts and variants; never use model-authored records.
    return ([a for a in articles if "guide:" + a["node_id"] in approved],
            [p for p in products if "product:" + p["product_id"] in approved])


def permitted_branches(route, mode):
    return {"guides": route in {"guides", "both"} and mode in {"all", "content"},
            "products": route in {"products", "both"} and mode in {"all", "products"}}


def empty_message(branches, filters):
    details = []
    if filters.category:
        details.append(filters.category)
    if filters.size:
        details.append("size " + filters.size)
    if filters.max_price is not None:
        details.append(f"up to ${filters.max_price:g} per item")
    if filters.in_stock:
        details.append("available sizes")
    if branches["guides"] and branches["products"]:
        message = "I couldn't find guidance or pieces that fit this request"
    elif branches["products"]:
        message = "I couldn't find pieces that fit this request"
    else:
        return "I couldn't find guidance that answers this question. Try a more specific wardrobe question."
    return message + (" with " + ", ".join(details) if details else "") + ". Try a different request or adjust your filters."
