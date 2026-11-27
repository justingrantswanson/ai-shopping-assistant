"""Small explicit filter parser for search when model interpretation is disabled.

It is not a general intent model. Unsupported complex constraints need clarification.
"""
import re
from .schema import Filters

ALIASES = {
    "tops": r"\b(?:tee|tees|t-shirt|t-shirts|top|tops)\b",
    "shirts": r"(?<!t-)\b(?:shirt|shirts|button-down|button-up)\b",
    "trousers": r"\b(?:trousers|pants|chinos)\b",
    "shorts": r"\bshorts\b",
    "knitwear": r"\b(?:sweater|sweaters|knitwear|cardigan)\b",
    "jackets": r"\b(?:jacket|jackets|overshirt|outerwear)\b",
}


def explicit_filters(query: str) -> Filters:
    values = {}
    prices = re.findall(r"(?:under|below|up to|at most|max(?:imum)?|less than)\s*\$?\s*(\d+(?:\.\d{1,2})?)", query, re.I)
    if prices:
        values["max_price"] = min(float(p) for p in prices)
        # UI labels max price as inclusive. Strict 'under/below' excludes equality.
        if re.search(r"\b(?:under|below|less than)\b", query, re.I):
            values["max_price"] = max(0, values["max_price"] - .01)
    size = re.search(r"\bsize\s+(XS|XL|S|M|L|extra small|extra large|small|medium|large)\b", query, re.I)
    if size:
        word = size.group(1).upper()
        values["size"] = {"EXTRA SMALL":"XS", "SMALL":"S", "MEDIUM":"M", "LARGE":"L", "EXTRA LARGE":"XL"}.get(word, word)
    matches = [category for category, pattern in ALIASES.items() if re.search(pattern, query, re.I)]
    if len(matches) == 1:
        values["category"] = matches[0]
    return Filters(**values)


def merge_filters(inferred: Filters, controls: Filters) -> Filters:
    """Explicit current UI choices take precedence; null controls preserve query constraints."""
    result = inferred.model_dump()
    result.update({k:v for k,v in controls.model_dump().items() if v is not None})
    return Filters(**result)

