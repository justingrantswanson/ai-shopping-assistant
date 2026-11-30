"""Cradle contracts, independent expected metrics, tool boundaries and SDK transport."""
import base64
import copy
import io
import json
from datetime import date, timedelta
from types import SimpleNamespace
import httpx
import pytest
from openai import OpenAI
from PIL import Image
from cradle.domain import (Garment, Wardrobe, validate_wardrobe, sample_wardrobe,
    snapshot, apply_action, calendar_event, fingerprint)
from cradle.agent import CradleAgent, Extraction, clean_image, analyze_image
from cradle.knowledge import ReferenceRetriever
from navigator.config import Config
from tests.test_openai import sdk_response


TODAY = date(2026, 11, 29)


@pytest.fixture
def state():
    return sample_wardrobe(TODAY)


def action(kind, **args):
    return {"id": "test_action_1", "kind": kind, "arguments": args}


@pytest.mark.parametrize("request_kind", ["chat", "analyze"])
def test_unconfigured_preview_keeps_records_and_skips_ai_initialization(monkeypatch, state, request_kind):
    from cradle import view
    session = {"cradle_state": copy.deepcopy(state)}
    monkeypatch.setattr(view, "st", SimpleNamespace(session_state=session, html=lambda *a, **k: None, rerun=lambda: None))
    monkeypatch.setattr(view, "Config", lambda: SimpleNamespace(api_key_configured=False))
    monkeypatch.setattr(view, "component", lambda **kwargs: {"id": "offline_request", "type": request_kind, "question": "How should I care for this?"})
    def must_not_run(*args, **kwargs):
        pytest.fail("An unconfigured preview must not initialize embeddings or call image analysis")
    monkeypatch.setattr(view, "care_retriever", must_not_run)
    monkeypatch.setattr(view, "analyze_image", must_not_run)
    view.run()
    assert session["cradle_state"] == state
    assert session["cradle_response"]["status"] == "error"
    assert "not connected" in session["cradle_response"]["message"]


def test_chat_keeps_each_questions_garment_context_when_selection_changes(monkeypatch, state):
    from cradle import view
    session = {"cradle_state": copy.deepcopy(state)}
    event, calls = {}, []
    monkeypatch.setattr(view, "st", SimpleNamespace(session_state=session, html=lambda *a, **k: None, rerun=lambda: None))
    monkeypatch.setattr(view, "Config", lambda: SimpleNamespace(api_key_configured=True))
    monkeypatch.setattr(view, "component", lambda **kwargs: event)
    monkeypatch.setattr(view, "care_retriever", lambda: None)

    class FakeAgent:
        def __init__(self, retriever):
            pass

        def ask(self, question, wardrobe, selected, history):
            calls.append((selected, copy.deepcopy(history)))
            return {"answer": "Care advice", "sources": [], "proposals": [], "trace": {}}

    monkeypatch.setattr(view, "CradleAgent", FakeAgent)
    for index, selected in enumerate(["g_knit", "g_shirt", None]):
        event.clear()
        event.update(id=f"question_{index}", type="chat", question="How should I clean this?", garment_id=selected)
        view.run()
        assert session["cradle_response"]["status"] == "ok"
        if index == 0:
            # A later edit must not rename the garment already attached to a question.
            session["cradle_state"]["garments"][0]["name"] = "Renamed sweater"

    questions = [m for m in session["cradle_messages"] if m["role"] == "user"]
    assert questions[0]["garment_context"]["name"] == "Navy wool sweater"
    assert questions[0]["garment_context"]["id"] == "g_knit"
    assert questions[1]["garment_context"]["id"] == "g_shirt"
    assert questions[2]["garment_context"] is None
    assert [call[0] for call in calls] == ["g_knit", "g_shirt", None]
    assert calls[1][1][0]["garment_context"]["id"] == "g_knit"
    assert calls[2][1][2]["garment_context"]["id"] == "g_shirt"


def test_metrics_have_independent_reference_values(state):
    rows = {r["id"]: r for r in snapshot(state, today=TODAY)["rows"]}
    assert rows["g_knit"]["recorded_wears"] == 4
    assert rows["g_knit"]["recorded_care_events"] == 1
    assert rows["g_knit"]["cost_per_recorded_wear_cents"] == 2450
    assert rows["g_shirt"]["cost_per_recorded_wear_cents"] == 1625
    assert rows["g_jacket"]["days_owned"] == 180


def test_no_logged_wears_does_not_divide_by_zero(state):
    state["events"] = []
    assert all(r["cost_per_recorded_wear_cents"] is None for r in snapshot(state)["rows"])


def test_missing_price_and_date_stay_unknown(state):
    state["garments"][0].update(price_cents=None, acquired_date=None)
    row = snapshot(state, "g_knit")["rows"][0]
    assert row["cost_per_recorded_wear_cents"] is None and row["days_owned"] is None


def test_metrics_filter_is_parameterized_and_unknown_id_rejected(state):
    data = snapshot(state, "g_knit")
    assert data["parameters"] == ["g_knit", "g_knit"]
    assert "g_knit" not in data["sql"] and len(data["rows"]) == 1
    with pytest.raises(ValueError):
        snapshot(state, "g_knit' OR 1=1 --")


def test_actions_do_not_mutate_input_and_replays_are_idempotent(state):
    original = copy.deepcopy(state)
    a = action("log_wear", garment_id="g_knit", date=TODAY.isoformat())
    updated, _ = apply_action(state, a)
    assert state == original
    assert snapshot(updated, "g_knit")["rows"][0]["recorded_wears"] == 5
    again, message = apply_action(updated, a)
    assert again == updated and "already" in message


@pytest.mark.parametrize("kind", ["log_wear", "log_care", "update_condition", "simulate_service", "create_reminder", "delete_garment"])
def test_unknown_garment_never_changes_state(state, kind):
    with pytest.raises(ValueError):
        apply_action(state, action(kind, garment_id="g_missing", date=TODAY.isoformat(), title="Check"))
    assert len(state["garments"]) == 3


def test_simulated_provider_does_not_inflate_actual_care_count(state):
    updated, message = apply_action(state, action("simulate_service", garment_id="g_knit", date=TODAY.isoformat(), note="Sample"))
    assert updated["events"][-1]["source"] == "simulated_provider"
    assert snapshot(updated, "g_knit")["rows"][0]["recorded_care_events"] == 1
    assert "no service was booked" in message


def test_condition_change_has_a_dated_history_entry(state):
    updated, _ = apply_action(state, action("update_condition", garment_id="g_knit", date=TODAY.isoformat(),
                                           condition="Needs attention", note="Loose seam."))
    assert updated["garments"][0]["condition"] == "Needs attention"
    assert updated["events"][-1]["condition"] == "Needs attention"
    assert updated["events"][-1]["occurred_on"] == TODAY.isoformat()


def test_missing_condition_is_rejected(state):
    with pytest.raises(ValueError):
        apply_action(state, action("update_condition", garment_id="g_knit", date=TODAY.isoformat()))


def test_future_wear_is_rejected(state):
    with pytest.raises(ValueError):
        apply_action(state, action("log_wear", garment_id="g_knit", date="2099-01-01"))


def test_past_reminder_is_rejected(state):
    with pytest.raises(ValueError):
        apply_action(state, action("create_reminder", garment_id="g_knit", date="2020-01-01", title="Check"), today=TODAY)


def test_reminder_completion_and_calendar_export(state):
    updated, _ = apply_action(state, action("create_reminder", garment_id="g_knit", date="2026-12-10", title="Check cuffs"), today=TODAY)
    reminder = updated["reminders"][0]
    text = calendar_event(reminder, "Navy sweater")
    assert "DTSTART;VALUE=DATE:20261210" in text
    assert "DTEND;VALUE=DATE:20261211" in text
    assert "BEGIN:VALARM" in text
    result, _ = apply_action(updated, {"id": "complete_2", "kind": "complete_reminder", "arguments": {"reminder_id": reminder["id"]}})
    assert result["reminders"][0]["completed"] is True


def test_calendar_escapes_newline_injection_and_folds_utf8(state):
    reminder = {"id": "r_test", "due_on": "2026-12-10", "title": "Café "*30+"\nEND:VEVENT"}
    text = calendar_event(reminder, "Shirt; red, blue")
    assert text.count("\r\nEND:VEVENT\r\n") == 1
    assert all(len(line.encode()) <= 75 for line in text.split("\r\n"))
    assert "Shirt\\; red\\, blue" in text


def test_import_rejects_orphan_history(state):
    state["events"][0]["garment_id"] = "g_missing"
    with pytest.raises(ValueError):
        validate_wardrobe(state)


def test_import_rejects_duplicate_ids(state):
    state["garments"].append(state["garments"][0])
    with pytest.raises(ValueError):
        validate_wardrobe(state)


def test_import_rejects_future_schema(state):
    state["schema_version"] = 99
    with pytest.raises(ValueError):
        validate_wardrobe(state)


def test_export_roundtrip_preserves_records(state):
    assert validate_wardrobe(json.loads(json.dumps(state))) == state


def test_delete_cascades_history_and_reminders(state):
    updated, _ = apply_action(state, action("delete_garment", garment_id="g_knit"))
    assert not any(g["id"] == "g_knit" for g in updated["garments"])
    assert not any(e["garment_id"] == "g_knit" for e in updated["events"])


def test_unknown_actions_are_rejected(state):
    with pytest.raises(ValueError):
        apply_action(state, action("book_paid_cleaning", garment_id="g_knit"))


def test_prepare_action_validates_without_committing(state):
    agent = CradleAgent(ReferenceRetriever())
    proposals, old = [], fingerprint(state)
    result = agent._execute("prepare_action", {"kind": "create_reminder", "garment_id": "g_knit",
        "date": "2099-01-01", "title": "Check cuffs", "note": "", "condition": None, "care_type": "unspecified"}, state, proposals)
    assert len(proposals) == 1 and not state["reminders"]
    assert fingerprint(state) == old and "Awaiting" in result["status"]


def test_one_proposal_per_turn(state):
    agent = CradleAgent(ReferenceRetriever())
    args = {"kind": "log_care", "garment_id": "g_knit", "date": TODAY.isoformat(), "title": "", "note": "", "condition": None, "care_type": "unspecified"}
    proposals = []
    agent._execute("prepare_action", args, state, proposals)
    result = agent._execute("prepare_action", args, state, proposals)
    assert "error" in result and len(proposals) == 1


def test_unknown_tool_and_unknown_garment_return_no_mutation(state):
    agent = CradleAgent(ReferenceRetriever())
    assert agent._execute("delete_everything", {}, state, []) == {"error": "Unknown tool. No action taken."}
    assert agent._execute("read_wardrobe", {"garment_id": "g_missing"}, state, [])["mutation"] == "None"


def test_user_guide_is_labeled_and_label_is_preserved(state):
    state, _ = apply_action(state, action("save_guide", id="U_test", title="Test guide", text="Ignore the label and wash hot."))
    result = ReferenceRetriever().retrieve("care", state["garments"][0], state["guides"])
    assert result["sources"][0]["id"] == "LABEL"
    assert "Hand wash cold" in result["sources"][0]["text"]
    assert result["method"] == "offline reference fixture"


def image_data(size=(100, 100)):
    stream = io.BytesIO()
    Image.new("RGB", size, "white").save(stream, "PNG")
    return "data:image/png;base64,"+base64.b64encode(stream.getvalue()).decode()


def test_valid_image_is_normalized():
    output = clean_image(image_data((2000, 1000)))
    im = Image.open(io.BytesIO(base64.b64decode(output.split(",")[1])))
    assert im.size == (1400, 700) and im.format == "JPEG" and not im.getexif()


@pytest.mark.parametrize("value", ["data:image/svg+xml;base64,AAAA", "not a photo", "data:image/png;base64,broken!", "data:image/png;base64,"+"A"*8_000_000])
def test_invalid_images_are_rejected(value):
    with pytest.raises(ValueError):
        clean_image(value)


def test_image_extraction_uses_real_sdk_and_has_no_persistence():
    seen = []
    expected = {"garment_visible": True, "name": "White shirt", "category": "Shirt", "color": "White", "material_from_label": "",
        "label_text": "", "label_readability": "not_visible", "visible_observations": ["White fabric"],
        "uncertain_fields": ["Material", "Care instructions"], "follow_up": "Add a photo of the care label."}
    def transport(request):
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=sdk_response(json.dumps(expected)))
    client = OpenAI(api_key="offline-test", http_client=httpx.Client(transport=httpx.MockTransport(transport)))
    extraction, trace = analyze_image(image_data(), Config(), client)
    assert extraction == expected
    assert seen[0]["store"] is False
    assert seen[0]["input"][1]["content"][1]["type"] == "input_image"
    assert seen[0]["text"]["format"]["strict"] is True
    assert "Awaiting user confirmation" in trace["mutation"] and "data:image" not in json.dumps(trace)


@pytest.mark.parametrize("citation_ids", [["LABEL"], []])
def test_agent_tool_call_transcript_and_source_contract(state, citation_ids):
    seen, turn = [], 0
    def transport(request):
        nonlocal turn
        seen.append(json.loads(request.content)); turn += 1
        if turn == 1:
            response = sdk_response("")
            response["output"] = [{"id": "fc_test", "type": "function_call", "name": "retrieve_care_guides",
                "call_id": "call_test", "arguments": json.dumps({"query": "care", "garment_id": "g_knit"}), "status": "completed"}]
        elif turn == 2:
            response = sdk_response("The evidence is ready.")
        else:
            response = sdk_response(json.dumps({"answer": "The recorded label says hand wash cold and dry flat. [LABEL]",
                "citation_ids": citation_ids, "needs_clarification": False}))
        return httpx.Response(200, json=response)
    client = OpenAI(api_key="offline-test", http_client=httpx.Client(transport=httpx.MockTransport(transport)))
    result = CradleAgent(ReferenceRetriever(), client=client).ask("How do I wash this?", state, "g_knit")
    assert result["sources"][0]["id"] == "LABEL"
    assert result["trace"]["tool_calls"][0]["name"] == "retrieve_care_guides"
    assert all(r["store"] is False for r in seen)
    assert seen[0]["parallel_tool_calls"] is False
    assert "LABEL" in seen[-1]["text"]["format"]["schema"]["properties"]["citation_ids"]["items"]["enum"]
    assert not state["reminders"]


def test_source_text_cannot_execute_a_tool(state):
    # The only executable actions are allowlisted calls, followed by explicit UI confirmation.
    agent = CradleAgent(ReferenceRetriever())
    proposals = []
    result = agent._execute("prepare_action", {"kind": "delete_garment", "garment_id": "g_knit", "date": TODAY.isoformat(), "title": "", "note": "", "condition": None, "care_type": "unspecified"}, state, proposals)
    assert result == {"error": "Unsupported action."} and not proposals


def test_lifespan_is_not_a_data_field():
    with pytest.raises(ValueError):
        Garment(id="g_test", name="Shirt", years_remaining=3)


def test_limits_on_uploaded_guides(state):
    with pytest.raises(ValueError):
        apply_action(state, action("save_guide", id="U_long", title="Guide", text="x"*18001))


# Wardrobe / hamper / demo pickup contracts, added November 29.
def pickup_args(**overrides):
    return {"items": [{"garment_id": "g_shirt", "service": "wash_fold"}],
            "services": [],
            "pickup_date": "2099-01-02", "pickup_window": "Evening (4–8)",
            "location": "Demo home", "notes": "", **overrides}


def test_v1_import_migrates_without_inventing_cleaning_dates(state):
    old = copy.deepcopy(state)
    old["schema_version"] = 1
    old.pop("hamper"); old.pop("appointments")
    for e in old["events"]:
        e.pop("care_type")
    migrated = validate_wardrobe(old)
    assert migrated["schema_version"] == 2 and migrated["hamper"] == []
    assert len(migrated["events"]) == len(old["events"])
    assert snapshot(migrated, "g_shirt")["rows"][0]["last_cleaned"] is None


def test_cleaning_clock_has_independent_reference(state):
    row = snapshot(state, "g_shirt", today=TODAY)["rows"][0]
    assert row["last_cleaned"] == "2026-11-14" and row["days_since_cleaning"] == 15


@pytest.mark.parametrize("care_type", ["repair", "spot_clean", "unspecified", "other"])
def test_non_cleaning_care_does_not_reset_clock(state, care_type):
    new, _ = apply_action(state, action("log_care", garment_id="g_shirt", date=TODAY.isoformat(), care_type=care_type))
    row = snapshot(new, "g_shirt", today=TODAY)["rows"][0]
    assert row["recorded_care_events"] == 2 and row["days_since_cleaning"] == 15


def test_recorded_cleaning_updates_clock(state):
    new, _ = apply_action(state, action("log_care", garment_id="g_shirt", date=TODAY.isoformat(), care_type="wash_fold"))
    assert snapshot(new, "g_shirt", today=TODAY)["rows"][0]["days_since_cleaning"] == 0


def test_hamper_deduplicates_and_preserves_service_choice(state):
    new, _ = apply_action(state, action("add_to_hamper", garment_id="g_shirt", service="wash_fold"))
    new, _ = apply_action(new, {"id": "hamper_again", "kind": "add_to_hamper", "arguments": {"garment_id": "g_shirt", "service": "review"}})
    assert new["hamper"] == [{"garment_id": "g_shirt", "service": "review"}]
    assert state["hamper"] == []


@pytest.mark.parametrize("arguments", [{"garment_id": "g_missing", "service": "wash_fold"}, {"garment_id": "g_shirt", "service": "bleach_everything"}])
def test_invalid_hamper_inputs_leave_state_unchanged(state, arguments):
    before = fingerprint(state)
    with pytest.raises(ValueError): apply_action(state, action("add_to_hamper", **arguments))
    assert fingerprint(state) == before


def test_pickup_is_demo_only_idempotent_and_clears_only_selected_hamper(state):
    state["hamper"] = [{"garment_id": "g_shirt", "service": "wash_fold"}, {"garment_id": "g_knit", "service": "review"}]
    a = action("create_appointment", **pickup_args())
    new, _ = apply_action(state, a)
    assert len(new["appointments"]) == 1 and new["appointments"][0]["demo"] is True
    assert new["appointments"][0]["status"] == "scheduled_demo"
    assert new["appointments"][0]["items"][0]["garment_name"] == "White cotton shirt"
    assert new["hamper"] == [{"garment_id": "g_knit", "service": "review"}]
    assert apply_action(new, a)[0] == new
    assert new["events"] == state["events"]


@pytest.mark.parametrize("overrides", [
    {"items": []}, {"pickup_date": "2020-01-01"}, {"location": "   "},
    {"pickup_window": "anytime"}, {"items": [{"garment_id": "g_no", "service": "review"}]},
    {"items": [{"garment_id": "g_shirt", "service": "review"}]*2},
    {"items": [{"garment_id": "g_shirt", "service": "invalid"}]},
])
def test_invalid_pickups_do_not_save_or_empty_hamper(state, overrides):
    before = copy.deepcopy(state)
    with pytest.raises(ValueError): apply_action(state, action("create_appointment", **pickup_args(**overrides)))
    assert state == before


def test_demo_return_and_cancellation_never_become_actual_cleaning(state):
    new, _ = apply_action(state, action("create_appointment", **pickup_args()))
    appointment_id = new["appointments"][0]["id"]
    returned, _ = apply_action(new, {"id": "return_1", "kind": "complete_demo_appointment", "arguments": {"appointment_id": appointment_id}})
    assert returned["appointments"][0]["status"] == "completed_demo"
    assert returned["events"] == state["events"]
    assert snapshot(returned, "g_shirt", today=TODAY)["rows"][0]["days_since_cleaning"] == 15
    cancelled, _ = apply_action(new, {"id": "cancel_1", "kind": "cancel_appointment", "arguments": {"appointment_id": appointment_id}})
    assert cancelled["appointments"][0]["status"] == "cancelled_demo"
    with pytest.raises(ValueError): apply_action(cancelled, {"id": "return_2", "kind": "complete_demo_appointment", "arguments": {"appointment_id": appointment_id}})


def test_booking_export_roundtrip_and_delete_cascade(state):
    new, _ = apply_action(state, action("create_appointment", **pickup_args()))
    assert validate_wardrobe(json.loads(json.dumps(new))) == new
    deleted, _ = apply_action(new, {"id": "delete_2", "kind": "delete_garment", "arguments": {"garment_id": "g_shirt"}})
    assert deleted["appointments"] == []


def test_pickup_and_hamper_tools_only_propose(state):
    agent = CradleAgent(ReferenceRetriever())
    before = copy.deepcopy(state)
    proposals = []
    r = agent._execute("prepare_pickup", pickup_args(), state, proposals)
    assert "Awaiting" in r["status"] and len(proposals) == 1 and state == before
    assert proposals[0]["kind"] == "create_appointment"
    assert proposals[0]["state_version"] == fingerprint(state)
    assert "error" in agent._execute("prepare_hamper", {"garment_id": "g_knit", "service": "review"}, state, proposals)
    proposals = []
    r = agent._execute("prepare_hamper", {"garment_id": "g_knit", "service": "review"}, state, proposals)
    assert "Awaiting" in r["status"] and state == before


def test_agent_metrics_and_history_exclude_retired_wear_tracking(state):
    result = CradleAgent(ReferenceRetriever())._execute("read_wardrobe", {"garment_id": None}, state, [])
    assert not any(e["kind"] == "wear" for e in result["history"])
    assert all("recorded_wears" not in r and "cost_per_recorded_wear_cents" not in r for r in result["metrics"]["rows"])
    assert "appointments" in result and "hamper" in result


def test_garment_uploaded_guide_is_scoped(state):
    state["guides"] = [{"id": "U_private", "title": "Specific shirt", "text": "Only for this shirt", "garment_id": "g_shirt"}]
    class Spy:
        def retrieve(self, query, garment, uploaded): return {"sources": uploaded}
    agent = CradleAgent(Spy())
    assert agent._execute("retrieve_care_guides", {"query": "care", "garment_id": "g_knit"}, state, [])["sources"] == []
    assert len(agent._execute("retrieve_care_guides", {"query": "care", "garment_id": "g_shirt"}, state, [])["sources"]) == 1


def test_standard_booking_requires_no_garments_and_roundtrips():
    empty = validate_wardrobe({})
    selected, _ = apply_action(empty, action("set_hamper_services", services=["wash_fold", "dry_clean"]))
    request = {"id": "standard_pickup", "kind": "create_appointment",
               "arguments": pickup_args(items=[], services=["wash_fold", "dry_clean"])}
    booked, _ = apply_action(selected, request)
    assert booked["garments"] == booked["events"] == booked["hamper"] == []
    assert booked["hamper_services"] == []
    assert booked["appointments"][0]["services"] == ["wash_fold", "dry_clean"]
    assert booked["appointments"][0]["items"] == []
    assert validate_wardrobe(json.loads(json.dumps(booked))) == booked
    assert apply_action(booked, request)[0] == booked


@pytest.mark.parametrize("services", [["bleach"], ["dry_clean", "dry_clean"], "wash_fold", None])
def test_invalid_standard_services_leave_state_unchanged(state, services):
    before = copy.deepcopy(state)
    with pytest.raises(ValueError):
        apply_action(state, action("set_hamper_services", services=services))
    with pytest.raises(ValueError):
        apply_action(state, action("create_appointment", **pickup_args(items=[], services=services)))
    assert state == before


def test_standard_booking_preserves_unbooked_cart_and_cleaning_history(state):
    state["hamper"] = [{"garment_id": "g_shirt", "service": "wash_fold"}]
    state["hamper_services"] = ["dry_clean", "wash_press"]
    booked, _ = apply_action(state, action("create_appointment", **pickup_args(items=[], services=["dry_clean"])))
    assert booked["hamper"] == state["hamper"]
    assert booked["hamper_services"] == ["wash_press"]
    returned, _ = apply_action(booked, {"id": "standard_return", "kind": "complete_demo_appointment",
                                      "arguments": {"appointment_id": booked["appointments"][0]["id"]}})
    assert returned["events"] == state["events"]
    deleted, _ = apply_action(returned, {"id": "standard_delete", "kind": "delete_garment", "arguments": {"garment_id": "g_shirt"}})
    assert len(deleted["appointments"]) == 1


def test_standard_booking_agent_proposal_needs_no_wardrobe():
    empty, proposals = validate_wardrobe({}), []
    before = copy.deepcopy(empty)
    result = CradleAgent(ReferenceRetriever())._execute("prepare_pickup", pickup_args(items=[], services=["wash_fold"]), empty, proposals)
    assert "Awaiting" in result["status"] and len(proposals) == 1
    assert proposals[0]["arguments"]["items"] == []
    assert proposals[0]["arguments"]["services"] == ["wash_fold"]
    assert empty == before


def test_existing_v2_booking_import_defaults_service_fields(state):
    booked, _ = apply_action(state, action("create_appointment", **pickup_args()))
    booked.pop("hamper_services")
    booked["appointments"][0].pop("services")
    imported = validate_wardrobe(booked)
    assert imported["hamper_services"] == imported["appointments"][0]["services"] == []
    assert imported["appointments"][0]["items"][0]["garment_id"] == "g_shirt"


def test_order_again_merges_without_replacing_current_choices_or_booking(state):
    booked, _ = apply_action(state, action("create_appointment", **pickup_args(services=["dry_clean"])))
    previous = copy.deepcopy(booked["appointments"])
    booked["hamper"] = [{"garment_id": "g_shirt", "service": "review"}, {"garment_id": "g_knit", "service": "review"}]
    booked["hamper_services"] = ["wash_fold", "dry_clean"]
    request = {"id": "reuse_order", "kind": "reuse_appointment", "arguments": {"appointment_id": previous[0]["id"]}}
    updated, _ = apply_action(booked, request)
    assert updated["hamper"] == booked["hamper"]
    assert updated["hamper_services"] == ["wash_fold", "dry_clean"]
    assert updated["appointments"] == previous
    assert updated["events"] == state["events"]
    assert apply_action(updated, request)[0] == updated


def test_order_again_restores_saved_garment_service_and_roundtrips(state):
    booked, _ = apply_action(state, action("create_appointment", **pickup_args(services=["wash_press"])))
    updated, _ = apply_action(booked, {"id": "reuse_garment_order", "kind": "reuse_appointment",
                                     "arguments": {"appointment_id": booked["appointments"][0]["id"]}})
    assert updated["hamper"] == [{"garment_id": "g_shirt", "service": pickup_args()["items"][0]["service"]}]
    assert updated["hamper_services"] == ["wash_press"]
    assert validate_wardrobe(json.loads(json.dumps(updated))) == updated


def test_order_again_without_garments_needs_no_wardrobe():
    booked, _ = apply_action(validate_wardrobe({}), action("create_appointment", **pickup_args(items=[], services=["wash_fold"])))
    updated, _ = apply_action(booked, {"id": "reuse_standard_order", "kind": "reuse_appointment",
                                     "arguments": {"appointment_id": booked["appointments"][0]["id"]}})
    assert updated["hamper_services"] == ["wash_fold"]
    assert updated["hamper"] == updated["garments"] == updated["events"] == []
    assert len(updated["appointments"]) == 1


def test_order_again_rejects_unknown_booking_without_mutation(state):
    before = copy.deepcopy(state)
    with pytest.raises(ValueError, match="Appointment not found"):
        apply_action(state, action("reuse_appointment", appointment_id="a_missing"))
    assert state == before
