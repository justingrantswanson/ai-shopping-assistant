"""Streamlit inspection for catalog answers."""
import json
import sqlite3
import streamlit as st
from .catalog_comparisons import run_select
from .notebook_view import cell
from .comparison_response import visible_output


def table_rows(result):
    return [dict(zip(result["columns"], row)) for row in result["rows"]]


def comparison_notebooks(config, record):
    with st.container(border=True, key="live-understand"):
        st.subheader("01 · Understand")
        if not record:
            st.caption("Notebook preview · Ask a question to see which route runs.")
            st.markdown("**Inspect a catalog comparison**")
            cell('sql = record["sql"]\nparameters = record["parameters"]\nrows = record["sql_result"]["rows"]',
                 "After a comparison, inspect the executed query, its bound values and the returned catalog rows.")
            with st.expander("Product and styling questions"):
                cell("from navigator.live_notebooks import request_summary, candidate_rows\nrequest_summary(record)\ncandidate_rows(record)",
                     "A discovery request opens the same filters, products, guides and relevance decisions as version 1.0.")
        else:
            st.write(record["resolved_request"])
            st.caption(f"Catalog {record['dataset_version']} · {record['latency_ms']/1000:.2f}s · {record['model_id']}")
            if record.get("sql"):
                st.caption("Budget comparison query" if record.get("budget_comparison") else "Category count and product evidence query" if record.get("route") == "catalog_category_counts" else "Model-generated catalog query")
                st.code(record["sql"], language="sql", wrap_lines=True)
                st.caption("Bound values in query order")
                st.code(json.dumps(record["parameters"]), language="json")
                if record.get("budget_comparison"):
                    st.json(record["budget_comparison"], expanded=True)
                rows = table_rows(visible_output(record["sql_result"]))
                if rows:
                    st.dataframe(rows, hide_index=True)
                else:
                    st.write("The query returned zero rows.")
                if record.get("summary_source"):
                    st.caption("Shopper summary: " + record["summary_source"])
                    if record.get("summary_error"):
                        st.caption("Explanation unavailable: " + record.get("summary_validation", record["summary_error"]))
                    if record.get("example_product_ids"):
                        st.caption("Product cards: " + ", ".join(record["example_product_ids"]))
                    if record.get("comparison_guide_ids"):
                        st.caption("Guide sources: " + ", ".join(record["comparison_guide_ids"]))
            elif record.get("query_error"):
                st.write(record["query_error"])
            st.download_button("Download comparison record", json.dumps(record, indent=2),
                               file_name="catalog-comparison.json", mime="application/json")
    with st.container(border=True, key="live-evaluate"):
        st.subheader("02 · Evaluate")
        if not record:
            st.caption("Notebook preview · No checks have run.")
            st.markdown("**Replay the catalog query**")
            cell('from navigator.catalog_comparisons import run_select\nreplayed = run_select(config.database, record["sql"], record["parameters"])\nreplayed == record["sql_result"]',
                 "After a comparison, SQLite runs the query again and checks whether the rows match.")
            with st.expander("Product and styling checks"):
                cell("from navigator.live_notebooks import check_response\ncheck_response(record, config.root)",
                     "For discovery requests, the notebook checks catalog facts, filters and guide references.")
        elif record.get("sql"):
            try:
                actual = run_select(config.database, record["sql"], record["parameters"])
                if actual == record["sql_result"]:
                    count = len(actual["rows"])
                    match = "row matches" if count == 1 else "rows match"
                    st.success(f"Replayed successfully · {count} {match} the recorded result.")
                else:
                    st.warning("The replay differs from the recorded result.")
            except (ValueError, sqlite3.Error):
                st.warning("The query could not be replayed.")
            st.caption("Replay checks reproducibility. Read the query and scope to judge whether they answer the shopper's question.")
        else:
            st.caption("Waiting for a completed catalog query. Product and style requests use the discovery checks.")
