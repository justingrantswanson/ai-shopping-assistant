import sqlite3
from types import SimpleNamespace
import pytest
from navigator.catalog import build_catalog
from navigator.catalog_comparisons import CatalogPlan, budget_result, compare_request, run_select, summarize_table
from navigator.config import ROOT
from navigator.schema import Filters


@pytest.fixture
def config(tmp_path):
    path = tmp_path / "catalog.sqlite"
    build_catalog(ROOT, path)
    return SimpleNamespace(database=path, model_id="test")


def plan(task="budgets", **update):
    return CatalogPlan.model_validate(dict({"task":task, "filters":Filters(size="M",category="shirts"),
        "resolved":"Compare the options", "sql":"", "parameters":[],
        "old_max_cents":None,"new_max_cents":None,"budget_delta_cents":None}, **update))


def test_two_budgets(config):
    sql, params, rows, _, products, counts, filters = budget_result(
        config, plan(old_max_cents=6999,new_max_cents=8499), {})
    assert [counts["first_count"],counts["second_count"]] == [4,7]
    assert [p["product_id"] for p in products] == ["P016","P017","P018"]
    assert all(v["size"] == "M" and v["stock"] > 0 for p in products for v in p["variants"])
    assert filters.max_price == 84.99 and run_select(config.database, sql, params) == rows


def test_relative_and_downward_budgets(config):
    *_, counts, _ = budget_result(config, plan(budget_delta_cents=1500), {"max_price":69.99})
    assert counts["added"] == ["P016","P017","P018"]
    *_, counts, _ = budget_result(config, plan(budget_delta_cents=-1500), {"max_price":84.99})
    assert counts["removed"] == ["P016","P017","P018"]
    with pytest.raises(ValueError):
        budget_result(config, plan(budget_delta_cents=1500), {})


def test_database_group_comparison(config):
    sql = """SELECT category, COUNT(DISTINCT product_id) AS products FROM sizes
             WHERE size=? AND stock>0 AND price_cents<? AND category IN (?,?)
             GROUP BY category ORDER BY products DESC"""
    output = run_select(config.database, sql, ["M",8000,"shirts","trousers"])
    assert output["rows"] == [["shirts",6],["trousers",4]]


def test_share_uses_full_denominator(config):
    sql = """SELECT category, COUNT(*) AS total, SUM(CASE WHEN price_cents<? THEN 1 ELSE 0 END) AS affordable
             FROM styles GROUP BY category ORDER BY affordable DESC"""
    rows = run_select(config.database, sql, [8000])["rows"]
    assert rows[0] == ["tops",10,10]
    assert ["shirts",10,7] in rows and ["jackets",10,0] in rows


@pytest.mark.parametrize("sql",[
    "DELETE FROM products", "SELECT name FROM sqlite_master", "SELECT 123",
    "PRAGMA database_list", "SELECT name FROM products", "SELECT load_extension('x') FROM styles",
    "SELECT * FROM styles; SELECT * FROM styles",
    "WITH all_rows AS (SELECT * FROM sizes) SELECT a.name FROM all_rows a CROSS JOIN all_rows b",
])
def test_query_constraints(config,sql):
    with pytest.raises((ValueError,sqlite3.Error)):
        run_select(config.database, sql, [])
    assert run_select(config.database,"SELECT count(*) AS products FROM styles",[])["rows"] == [[60]]


def test_unseen_freeform_plan_executes_and_is_auditable(config):
    query = "What's the average starting price of linen shirts?"
    sql = "SELECT ROUND(AVG(price_cents)/100.0,2) AS average_price_usd FROM styles WHERE category=? AND material=?"
    class Model:
        def catalog_plan(self, instruction, payload):
            assert payload["question"] == query
            return plan("query", sql=sql, parameters=["shirts","linen"])
        def usage(self): return {"input_tokens":100, "output_tokens":25}
    record = compare_request(query, {}, [], [], config, Model(), "demo")
    assert record["status"] == "completed" and record["sql"] == sql
    assert record["sql_result"]["rows"] == [[60.5]]
    assert "$60.50" in record["response_message"]


def test_sql_failure_and_unsupported_history_never_report_numeric_answer(config):
    class Model:
        def __init__(self, result): self.result = result
        def catalog_plan(self, instruction, payload): return self.result
        def usage(self): return {}
    def run(p): return compare_request("question", {}, [], [], config, Model(p), "demo")
    assert run(plan("query",sql="SELECT * FROM orders"))["status"] == "query_failed"
    assert run(plan("unavailable",resolved="Sales history is unavailable."))["status"] == "unavailable"
    assert run(plan("shop")) is None


def test_compare_trace_renders_record_without_replaying(monkeypatch, config):
    from streamlit.testing.v1 import AppTest
    from navigator.config import Config
    monkeypatch.setattr(Config, "database", property(lambda self: config.database))
    app = AppTest.from_file(str(ROOT / "app.py"))
    app.query_params["view"] = "compare-notebooks"
    app.run()
    assert not app.exception and app.button(key="starter-0").label.startswith("I wear medium")
    assert any('record["sql_result"]["rows"]' in cell.value for cell in app.code)
    assert [s.value for s in app.subheader] == ['Understand']
    assert any('Traceability & debugging' in c.value for c in app.caption)
    assert not app.success and "last_result" not in app.session_state
    sql = "SELECT COUNT(*) AS styles FROM styles"
    result = run_select(config.database, sql, [])
    record = {"run_id":"demo", "created_at":"demo", "query":"Count all styles", "resolved_request":"Count all styles",
              "route":"catalog_query","filters":{}, "answer":None,"products":[],"articles":[],
              "catalog_comparison":True,"dataset_version":"demo","model_id":"test","status":"completed",
              "response_message":"60 styles","sql":sql,"parameters":[],"sql_result":result,"latency_ms":5}
    def unexpected_replay(*args, **kwargs):
        raise AssertionError("Reading the trace must not execute the catalog query again")
    monkeypatch.setattr("navigator.catalog_comparisons.run_select", unexpected_replay)
    app.session_state["last_result"] = record
    app.session_state["turns"] = [record]
    app.run()
    assert not app.exception
    assert any(sql == c.value for c in app.code)
    assert app.dataframe[0].value.to_dict("records") == [{"styles": 60}]
    assert not app.success
    app.button(key="reset-chat").click().run()
    assert not app.exception and "last_result" not in app.session_state


def test_plain_language_comparisons():
    counts = {"columns":["category","products"],"rows":[["shirts",6],["trousers",4]]}
    assert "6 shirts, 4 trousers" in summarize_table(counts,"Which has more?")
    shares = {"columns":["category","percent","qualifying_products","total_products"],
              "rows":[["tops",100.0,10,10],["shirts",70.0,7,10]]}
    assert summarize_table(shares,"Highest share?") == "Tops: 100% (10 of 10 styles)."


def test_compare_view_switches_to_discovery_notebooks_and_back(monkeypatch):
    from streamlit.testing.v1 import AppTest
    import json
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    app = AppTest.from_file(str(ROOT / "app.py"))
    app.query_params["view"] = "compare-notebooks"
    record = json.loads((ROOT / "results/portfolio/acceptance.json").read_text())["records"][0]
    app.session_state["last_result"] = record
    app.session_state["turns"] = [record]
    app.run()
    assert not app.exception
    assert "Understand" in [s.value for s in app.subheader]
    assert not any("Evaluate" in s.value for s in app.subheader)
    assert not any(b.key == "evaluate-response" for b in app.button)
    assert any("candidate_rows(record)" in code.value for code in app.code)
    app.button(key="reset-chat").click().run()
    assert any('record["sql_result"]["rows"]' in code.value for code in app.code)
    assert [s.value for s in app.subheader] == ['Understand']
    assert not app.success


def test_count_question_combines_verified_totals_cards_guides_and_summary(config):
    from navigator.comparison_response import ComparisonReply
    from navigator.catalog import products_satisfy_filters
    query = "Under $80 in medium, do I have more choices in shirts or trousers?"
    filters = Filters(size="M", max_price=79.99)
    guide = {"article_id":"A03", "title":"How to check a trouser fit", "text":"Check the waistband."}
    class Retrieval:
        def content(self, query, method):
            assert query == "checking trouser fit" and method == "window"
            return [guide]
    class Model:
        def catalog_plan(self, _, payload):
            return plan("category_counts", categories=["shirts","trousers"], filters=filters,
                        guide_query="checking trouser fit")
        def comparison_reply(self, _, payload):
            assert len(payload["examples"]) == 4
            assert "6 shirts and 4 trousers" in payload["verified_lead"]
            return ComparisonReply(text="[[result]] Check the waistband when weighing the trouser options.",
                                   guide_ids=["A03"])
        def usage(self): return {}
    record = compare_request(query, {}, [], [], config, Model(), "demo", retrieval=Retrieval(), method="window")
    assert record["status"] == "completed" and record["summary_source"] == "OpenAI"
    assert "2 more styles" in record["response_message"] and "waistband" in record["response_message"]
    assert [p["category"] for p in record["products"]] == ["shirts","trousers","shirts","trousers"]
    assert products_satisfy_filters(record["products"], filters)
    evidence_ids = {pid for _, _, ids in record["sql_result"]["rows"] for pid in ids.split(",")}
    assert set(record["example_product_ids"]) <= evidence_ids
    assert record["articles"] == [guide] and record["comparison_guide_ids"] == ["A03"]
    assert run_select(config.database, record["sql"], record["parameters"]) == record["sql_result"]


def test_scalar_summary_and_optional_stage_failure(config):
    from navigator.comparison_response import ComparisonReply
    sql = "SELECT ROUND(AVG(price_cents)/100.0,2) AS average_price_usd FROM styles WHERE category=? AND material=?"
    class Model:
        def catalog_plan(self, _, payload):
            return plan("query", sql=sql, parameters=["shirts","linen"], show_examples=False)
        def comparison_reply(self, _, payload):
            assert payload["examples"] == [] and payload["guide_candidates"] == []
            return ComparisonReply(text=self.text, guide_ids=[])
        def usage(self): return {}
    model = Model()
    model.text = "Linen shirts start at [[v1_1]] on average. That uses the lowest in-stock price for each style."
    record = compare_request("Average starting price of linen shirts?", {}, [], [], config, model, "demo")
    assert record["response_message"].startswith("Linen shirts start at $60.50 on average.")
    assert not record["products"] and not record["articles"]
    model.text = "Linen shirts start at $999."
    fallback = compare_request("Average?", {}, [], [], config, model, "demo")
    assert fallback["status"] == "completed" and fallback["summary_source"] == "catalog fallback"
    assert "999" not in fallback["response_message"] and "$60.50" in fallback["response_message"]


def test_category_no_match_tie_and_single_matching_side(config):
    from navigator.catalog_comparisons import category_result
    from navigator.comparison_response import visible_output, count_lead, example_products
    for limit, counts in [(29.99, [0,0]), (49.99, [1,0])]:
        filters = Filters(size="M", max_price=limit)
        _, _, result, _ = category_result(config.database,
            plan("category_counts", filters=filters, categories=["shirts","trousers"]))
        output = visible_output(result)
        assert [r[1] for r in output["rows"]] == counts
        assert len(example_products(result, config.database, filters)) == sum(counts)
        assert ("same number" in count_lead(output, filters)) == (counts[0] == counts[1])


def test_returned_ids_preserve_material_and_exclusions(config):
    from navigator.comparison_response import example_products
    query = "SELECT GROUP_CONCAT(DISTINCT product_id) AS matching_product_ids FROM sizes WHERE category=? AND material=? AND size=? AND stock>0 AND price_cents<? AND product_id != ?"
    result = run_select(config.database, query, ["shirts","linen","M",8000,"P012"])
    cards = example_products(result, config.database, Filters(size="M",max_price=79.99))
    assert cards and all(p["material"] == "linen" and p["product_id"] != "P012" for p in cards)


def test_embedded_chat_shows_cards_and_guide_while_rows_stay_in_notebook(config, monkeypatch):
    from streamlit.testing.v1 import AppTest
    from navigator.comparison_response import ComparisonReply
    from navigator.config import Config
    class Model:
        def catalog_plan(self, _, payload):
            return plan("category_counts", categories=["shirts", "trousers"],
                        filters=Filters(size="M", max_price=79.99), guide_query="trouser fit")
        def comparison_reply(self, _, payload):
            return ComparisonReply(text="[[result]] The fit guide explains how to check the waistband.",
                                   guide_ids=["A03"])
        def usage(self): return {}
    guide = {"article_id":"A03", "title":"How to check a trouser fit", "text":"Check the waistband."}
    record = compare_request("Which has more?", {}, [], [], config, Model(), "demo",
                             retrieval=SimpleNamespace(content=lambda *_:[guide]))
    monkeypatch.setattr(Config, "database", property(lambda self: config.database))
    app = AppTest.from_file(str(ROOT / "app.py"))
    app.query_params["view"] = "compare-notebooks"
    app.session_state["last_result"] = record
    app.session_state["turns"] = [record]
    app.run()
    assert not app.exception
    assert len([b for b in app.button if b.label == "View details"]) == 4
    assert any("Read the guide" in b.label for b in app.button)
    assert len(app.dataframe) == 1
    assert "Understand" in [s.value for s in app.subheader]
    assert not any("Evaluate" in s.value for s in app.subheader)
    assert not app.success


def test_narration_accepts_grounded_currency_and_guide_citations():
    from navigator.comparison_response import render_reply
    refs = {"v1_1":"$60.50"}
    assert "$60.50" in render_reply("The average is $60.50.", refs, scalar="v1_1")
    with pytest.raises(ValueError):
        render_reply("The average is $6.50.", refs, scalar="v1_1")
    actual = render_reply("Check the waistband [A03].", {}, lead="There are 4 trousers.", guide_ids=["A03"])
    assert actual == "There are 4 trousers. Check the waistband."
