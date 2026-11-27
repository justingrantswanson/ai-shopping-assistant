from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, StrictBool

CATEGORIES = ("tops", "shirts", "trousers", "shorts", "knitwear", "jackets")
SIZES = ("XS", "S", "M", "L", "XL")


class Filters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    max_price: float | None = Field(default=None, ge=0, le=100000)
    size: Literal["XS", "S", "M", "L", "XL"] | None = None
    # A requested category may be absent from the catalog. Keep it so SQL can
    # report that honestly instead of silently inheriting the previous category.
    category: str | None = Field(default=None, max_length=60, pattern=r"^[a-z]+(?:[ -][a-z]+)*$")
    in_stock: bool = True


class Intent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    route: Literal["products", "guides", "both", "clarify", "out_of_scope"]
    resolved_request: str = Field(min_length=1, max_length=1500)
    content_query: str = Field(min_length=1, max_length=1500)
    product_query: str = Field(min_length=1, max_length=1500)
    filters: Filters = Field(default_factory=Filters)
    category_action: Literal["preserve", "replace", "clear"] = "preserve"
    companion_categories: list[Literal["tops", "shirts", "trousers", "shorts", "knitwear", "jackets"]] = Field(default_factory=list, max_length=2)
    clarification_question: str | None = Field(default=None, max_length=240)


class RelevanceDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    candidate_id: str = Field(min_length=1, max_length=160)
    keep: StrictBool
    reason: str = Field(min_length=1, max_length=240)


class RelevanceResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decisions: list[RelevanceDecision] = Field(max_length=10)


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: str = Field(min_length=1, max_length=6000)
    citation_ids: list[str] = Field(default_factory=list, max_length=10)
    product_ids: list[str] = Field(default_factory=list, max_length=10)
    insufficient_evidence: bool = False
    follow_up_ids: list[str] = Field(default_factory=list, max_length=3)

