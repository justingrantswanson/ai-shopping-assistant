"""Streamlit bridge; browser-owned wardrobe and server-only model credentials."""
from __future__ import annotations
import base64
import json
import time
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components
from navigator.config import Config
from .domain import (validate_wardrobe, sample_wardrobe, snapshot, apply_action,
                     identifier, fingerprint, now_iso, calendar_event, garment_by_id)
from .agent import CradleAgent, analyze_image
from .knowledge import CareRetriever

ROOT = Path(__file__).resolve().parents[1]
component = components.declare_component("cradle_workspace", path=str(Path(__file__).with_name("frontend")))


@st.cache_resource(show_spinner=False)
def care_retriever():
    return CareRetriever()


def public_error(exc):
    # Provider error bodies can contain request details; keep them off the public UI.
    if isinstance(exc, (ValueError, KeyError)):
        return str(exc)[:300]
    return "The AI service is unavailable right now. Your saved records are unchanged. You can still enter details manually, log care, and create reminders."


def run():
    st.html("""<style>[data-testid="stHeader"]{display:none}.stMainBlockContainer{max-width:1260px;padding:.4rem .5rem 1rem!important}iframe[title="cradle.view.cradle_workspace"]{border:0} [data-testid="stStatusWidget"]{display:none}</style>""")
    state = st.session_state.setdefault("cradle_state", sample_wardrobe())
    st.session_state.setdefault("cradle_messages", [])
    st.session_state.setdefault("cradle_response", None)
    assets = {}
    for key, file in (("Knitwear", "knitwear.webp"), ("Shirt", "shirts.webp"), ("Jacket", "jackets.webp")):
        path = ROOT / "assets" / file
        if path.exists():
            assets[key] = "data:image/webp;base64,"+base64.b64encode(path.read_bytes()).decode()
    event = component(state=state, messages=st.session_state["cradle_messages"], response=st.session_state["cradle_response"],
        trace=st.session_state.get("cradle_trace"), metrics=snapshot(state)["rows"], assets=assets,
        online=Config().api_key_configured, key="cradle_workspace", default=None)
    if not event or event.get("id") == st.session_state.get("cradle_event_id"):
        return
    st.session_state["cradle_event_id"] = event.get("id")
    eid, kind = str(event.get("id", "")), event.get("type")
    response = {"event_id": eid, "status": "ok"}
    try:
        if kind == "bootstrap":
            incoming = event.get("state")
            if incoming is not None:
                state = validate_wardrobe(incoming)
                st.session_state["cradle_state"] = state
        elif kind == "chat":
            if not Config().api_key_configured:
                raise ValueError("AI is not connected in this preview. You can still add garments, record care, and create reminders manually.")
            question = str(event.get("question", ""))[:1501]
            history = [{"role": m["role"], "content": m["text"], "garment_context": m.get("garment_context")} for m in st.session_state["cradle_messages"][-6:]]
            selected_id = event.get("garment_id")
            selected_garment = garment_by_id(state, selected_id) if selected_id else None
            garment_context = ({k: selected_garment.get(k) for k in
                ("id", "name", "category", "condition", "photo_key", "synthetic")} if selected_garment else None)
            result = CradleAgent(care_retriever()).ask(question, state, selected_id, history)
            st.session_state["cradle_messages"].extend([
                {"role": "user", "text": question, "garment_context": garment_context}, {"role": "assistant", "text": result["answer"],
                    "sources": result["sources"], "proposals": result["proposals"]}])
            st.session_state["cradle_messages"] = st.session_state["cradle_messages"][-30:]
            st.session_state["cradle_trace"] = result["trace"]
            st.session_state["cradle_pending"] = {a["id"]: a for a in result["proposals"]}
        elif kind == "analyze":
            if not Config().api_key_configured:
                raise ValueError("Photo analysis is not connected in this preview. Choose Enter details manually to save the photo and garment details.")
            extracted, trace = analyze_image(event.get("image"))
            response["extraction"] = extracted
            response["photo_key"] = event.get("photo_key")
            response["target_id"] = event.get("target_id")
            response["photo_role"] = event.get("photo_role", "garment")
            st.session_state["cradle_trace"] = trace
        elif kind in {"action", "confirm"}:
            if kind == "confirm":
                action = st.session_state.get("cradle_pending", {}).get(event.get("proposal_id"))
                if action is None:
                    raise ValueError("This proposal expired. Ask again or use the care-plan form.")
                if action["state_version"] != fingerprint(state):
                    raise ValueError("The garment record changed. Review a new proposal before saving.")
            else:
                action = event.get("action", {})
                action["id"] = eid
            state, response["message"] = apply_action(state, action)
            st.session_state["cradle_state"] = state
            st.session_state["cradle_trace"] = {"run_id": identifier("run"), "created_at": now_iso(),
                "kind": "confirmed_action", "action": action, "mutation": response["message"],
                "state_version": fingerprint(state), "model": "No model call; deterministic validation and update"}
            if kind == "confirm":
                st.session_state["cradle_pending"] = {}
        elif kind == "import":
            state = validate_wardrobe(event.get("state"))
            st.session_state["cradle_state"] = state
            st.session_state["cradle_messages"] = []
            st.session_state["cradle_trace"] = None
            st.session_state["cradle_pending"] = {}
            response["message"] = "Wardrobe imported and validated."
        elif kind == "reset":
            state = sample_wardrobe() if event.get("use_examples") else validate_wardrobe({})
            st.session_state["cradle_state"] = state
            st.session_state["cradle_messages"] = []
            st.session_state["cradle_trace"] = None
            st.session_state["cradle_pending"] = {}
            response["message"] = "Example wardrobe loaded." if event.get("use_examples") else "Your demo workspace is now empty."
        elif kind == "calendar":
            reminder = next((r for r in state["reminders"] if r["id"] == event.get("reminder_id")), None)
            if not reminder:
                raise ValueError("Reminder not found.")
            response["calendar"] = calendar_event(reminder, garment_by_id(state, reminder["garment_id"])["name"])
        else:
            raise ValueError("Unsupported interface action.")
    except Exception as exc:
        response.update(status="error", message=public_error(exc))
    st.session_state["cradle_response"] = response
    st.rerun()
