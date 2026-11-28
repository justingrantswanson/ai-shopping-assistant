"""Streamlit inspection for catalog answers."""
import json
import sqlite3
import streamlit as st
from .catalog_comparisons import run_select


def table_rows(result):
    return [dict(zip(result["columns"], row)) for row in result["rows"]]


def comparison_notebooks(config, record):
    with st.container(border=True, key="live-understand"):
        st.subheader("01 · Understand")
        if not record:
            st.info("Ask a comparison question to see its SQL and the rows SQLite returned.")
        else:
            st.write(record["resolved_request"])
            st.caption(f"Catalog {record['dataset_version']} · {record['latency_ms']/1000:.2f}s · {record['model_id']}")
            if record.get("sql"):
                st.caption("Budget comparison query" if record.get("budget_comparison") else "Model-generated catalog query")
                st.code(record["sql"], language="sql", wrap_lines=True)
                st.caption("Bound values in query order")
                st.code(json.dumps(record["parameters"]), language="json")
                if record.get("budget_comparison"):
                    st.json(record["budget_comparison"], expanded=True)
                rows = table_rows(record["sql_result"])
                if rows:
                    st.dataframe(rows, hide_index=True)
                else:
                    st.write("The query returned zero rows.")
            elif record.get("query_error"):
                st.write(record["query_error"])
            st.download_button("Download comparison record", json.dumps(record, indent=2),
                               file_name="catalog-comparison.json", mime="application/json")
    with st.container(border=True, key="live-evaluate"):
        st.subheader("02 · Evaluate")
        if record and record.get("sql"):
            try:
                actual = run_select(config.database, record["sql"], record["parameters"])
                if actual == record["sql_result"]:
                    st.success(f"Replayed successfully · {len(actual['rows'])} rows match the recorded result.")
                else:
                    st.warning("The replay differs from the recorded result.")
            except (ValueError, sqlite3.Error):
                st.warning("The query could not be replayed.")
            st.caption("Replay checks reproducibility. Read the query and scope to judge whether they answer the shopper's question.")
        else:
            st.caption("Waiting for a completed catalog query. Product and style requests use the discovery checks.")
