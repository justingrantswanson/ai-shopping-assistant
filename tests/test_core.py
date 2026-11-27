import json
import shutil
from pathlib import Path
from types import SimpleNamespace
import pytest
from navigator.catalog import build_catalog, eligible_products, products_satisfy_filters
from navigator.config import Config, ROOT
from navigator.schema import Filters, Answer
from navigator.filters import explicit_filters, merge_filters
from navigator.generation import validate_answer, estimate_cost, OpenAIModel
from navigator.pipeline import Pipeline
from navigator.evaluation import deterministic_metrics, run_evaluation


@pytest.fixture
def config(tmp_path):
    shutil.copytree(ROOT / "data", tmp_path / "data")
    cfg = Config(root=tmp_path)
    build_catalog(cfg.root, cfg.database)
    return cfg


@pytest.mark.parametrize("query,category,size,price", [
    ("t-shirts under $40 in size M", "tops", "M", 39.99),
    ("shirts up to $80 size small", "shirts", "S", 80),
    ("jackets below $5", "jackets", None, 4.99),
    ("pants size XL", "trousers", "XL", None),
])
def test_explicit_filters(query, category, size, price):
    actual = explicit_filters(query)
    assert (actual.category, actual.size, actual.max_price) == (category, size, price)


def test_ui_choices_take_precedence():
    result = merge_filters(Filters(max_price=40, size="S", category="shirts"), Filters(size="M"))
    assert result == Filters(max_price=40, size="M", category="shirts")


def test_filters_apply_to_same_variant(config):
    import sqlite3
    # A cheap S and expensive XL must not jointly satisfy cheap XL.
    with sqlite3.connect(config.database) as con:
        con.execute("DELETE FROM variants WHERE product_id='P001'")
        con.executemany("INSERT INTO variants VALUES(?,?,?,?,?,?)", [
            ("TEST-S", "P001", "S", 1000, "USD", 8),
            ("TEST-XL", "P001", "XL", 9000, "USD", 4)])
    rows = eligible_products(config.database, Filters(size="XL", max_price=20))
    assert "P001" not in {p["product_id"] for p in rows}


def test_stock_and_empty_results(config):
    filters = Filters(size="M", max_price=80, category="shirts")
    rows = eligible_products(config.database, filters)
    assert rows and products_satisfy_filters(rows, filters)
    assert all(v["stock"] > 0 and v["size"] == "M" for p in rows for v in p["variants"])
    assert eligible_products(config.database, Filters(category="jackets", max_price=5)) == []


def test_empty_allowlist_never_searches():
    from navigator.retrieval import Retrieval
    # An unprepared retriever must return immediately, not attempt unrestricted search.
    retrieval = object.__new__(Retrieval)
    assert retrieval.products("anything", []) == []


def test_sentence_splitting_needs_no_downloaded_corpus(monkeypatch, config):
    import nltk
    from llama_index.core import Document
    from llama_index.core.node_parser import SentenceSplitter, SentenceWindowNodeParser
    from navigator.retrieval import split_sentences
    def fail(*args, **kwargs):
        raise AssertionError("Corpus downloads must not be required for splitting")
    monkeypatch.setattr(nltk, "download", fail)
    from llama_index.core.utils import globals_helper
    monkeypatch.setattr(globals_helper, "_punkt_tokenizer", None)
    monkeypatch.setattr(globals_helper, "wait_for_nltk_check", fail)
    text = "Pack three tops. Add two bottoms. Bring one jacket."
    assert len(split_sentences(text)) == 3
    docs = [Document(text=text)]
    basic = SentenceSplitter(chunk_size=12, chunk_overlap=0, tokenizer=str.split,
                             chunking_tokenizer_fn=split_sentences).get_nodes_from_documents(docs)
    window = SentenceWindowNodeParser.from_defaults(sentence_splitter=split_sentences).get_nodes_from_documents(docs)
    assert basic and len(window) == 3
    from llama_index.core.embeddings import MockEmbedding
    from navigator.retrieval import Retrieval
    prepared = Retrieval(config, embed_model=MockEmbedding(embed_dim=8)).prepare()
    assert len(prepared.indexes["products"].docstore.docs) == 60


@pytest.mark.parametrize("bad", [
    {"answer":"See [A99]", "citation_ids":["A99"]},
    {"answer":"Try P999", "citation_ids":["A01"]},
    {"answer":"See https://invented.example", "citation_ids":["A01"]},
    {"answer":"Costs $12", "citation_ids":["A01"]},
    {"answer":"A definite answer"},
])
def test_generated_claim_validation(bad):
    with pytest.raises(ValueError):
        validate_answer(Answer(**bad), [{"article_id":"A01"}], [])


def test_valid_citation_and_honest_abstention():
    assert validate_answer(Answer(answer="The guide suggests three tops [A01].", citation_ids=["A01"]),
                           [{"article_id":"A01"}], [])
    assert validate_answer(Answer(answer="No shipping policy is available.", insufficient_evidence=True), [], [])


class SearchDouble:
    version = "test-only"
    def content(self, query, method):
        return [{"node_id":"test:01", "article_id":"A01", "title":"Weekend wardrobe", "text":"Test evidence"}]
    def products(self, query, eligible, *, diversify=False):
        return eligible[:2]


def test_no_model_without_opt_in(config):
    def forbidden(*args):
        raise AssertionError("No model should be created")
    record = Pipeline(SearchDouble(), config, forbidden).run("shirts under $80 size M")
    assert record["answer"] is None and record["answer_status"] == "disabled"
    assert record["usage"] == {"input_tokens":0, "output_tokens":0}
    assert products_satisfy_filters(record["products"], Filters(size="M", max_price=79.99, category="shirts"))


def test_failed_model_withholds_unreviewed_results(config):
    class Unavailable:
        def __init__(self, config): pass
        def interpret(self, *args): raise RuntimeError("test failure")
        def usage(self): return {"input_tokens":0, "output_tokens":0}
    result = Pipeline(SearchDouble(), config, Unavailable).run("shirts", use_llm=True)
    assert not result["articles"] and not result["products"]
    assert result["status"] == "intent_unavailable"
    assert result["answer"] is None and result["answer_status"] == "unavailable"


def test_unknown_price_rates_remain_unknown(monkeypatch):
    monkeypatch.delenv("OPENAI_INPUT_USD_PER_MILLION", raising=False)
    monkeypatch.delenv("OPENAI_OUTPUT_USD_PER_MILLION", raising=False)
    assert estimate_cost({"input_tokens":100}) is None


def test_evaluation_uses_expected_constraints_not_router(config):
    record = Pipeline(SearchDouble(), config).run("shirts", mode="products")
    case = {"expected_sources":"", "mode":"products", "filters_json":'{"max_price":1}', "expect_no_products":"true"}
    scores = deterministic_metrics(record, case)
    assert scores["product_constraints_pass"] == 0
    assert scores["product_result_presence_correct"] == 0


def test_paired_eval_does_not_feed_expected_labels(config):
    class Spy(Pipeline):
        def run(self, query, **kwargs):
            assert "controls" not in kwargs and "history" not in kwargs
            assert kwargs["interpret_request"] is False
            return super().run(query, **kwargs)
    report = run_evaluation(Spy(SearchDouble(), config), limit=2)
    assert [r["method"] for r in report["records"]] == ["basic", "window", "window", "basic"]
    assert all(r["groundedness"] is None and r["judge_status"] == "not_run" for r in report["records"])


def test_notebooks_valid():
    import nbformat
    for path in (ROOT / "notebooks").glob("*.ipynb"):
        notebook = nbformat.read(path, as_version=4)
        nbformat.validate(notebook)
        for cell in notebook.cells:
            if cell.cell_type == "code":
                compile(cell.source, str(path), "exec")


def test_streamlit_navigation():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert not app.exception
    for page in ("Build notebook", "Evaluation", "Evaluation notebook", "Architecture & sources"):
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception, f"{page}: {app.exception}"


@pytest.mark.integration
def test_real_embeddings_and_windows():
    from navigator.retrieval import Retrieval
    retrieval = Retrieval().prepare()
    query = "How many tops should I pack for the weekend travel capsule?"
    original = {k:v.text for k,v in retrieval.indexes["content_window"].docstore.docs.items()}
    for method in ("basic", "window"):
        hits = retrieval.content(query, method)
        assert hits and hits[0]["article_id"] == "A01"
        assert "three tops" in hits[0]["text"].lower()
        assert all(h["article_id"] in retrieval.sources for h in hits)
    assert original == {k:v.text for k,v in retrieval.indexes["content_window"].docstore.docs.items()}
    eligible = eligible_products(retrieval.config.database, Filters(size="M", category="shirts", max_price=80))
    matches = retrieval.products("linen shirts", eligible)
    assert matches and {p["product_id"] for p in matches}.issubset({p["product_id"] for p in eligible})
    assert products_satisfy_filters(matches, Filters(size="M", category="shirts", max_price=80))
