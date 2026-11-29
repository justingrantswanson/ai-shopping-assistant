"""Validated, portable records. No lifespan or garment-age prediction."""
from __future__ import annotations

import copy
import hashlib
import json
import sqlite3
import uuid
from datetime import date, datetime, timezone, timedelta
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def identifier(prefix="g"):
    return prefix + "_" + uuid.uuid4().hex[:16]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


Condition = Literal["Unknown", "Like new", "Light wear", "Visible wear", "Needs attention"]


class Garment(Record):
    id: str = Field(pattern=r"^g_[a-zA-Z0-9_-]{1,64}$")
    name: str = Field(min_length=1, max_length=100)
    category: str = Field(default="Garment", max_length=60)
    color: str = Field(default="", max_length=60)
    material: str = Field(default="", max_length=240)
    label_text: str = Field(default="", max_length=1500)
    label_confirmed: bool = False
    condition: Condition = "Unknown"
    observations: str = Field(default="", max_length=1500)
    acquired_date: date | None = None
    price_cents: int | None = Field(default=None, ge=0, le=100000000)
    photo_key: str | None = Field(default=None, max_length=100)
    label_photo_key: str | None = Field(default=None, max_length=100)
    synthetic: bool = False
    created_at: str = Field(default_factory=now_iso, max_length=50)

    @field_validator("acquired_date")
    @classmethod
    def past_acquisition(cls, value):
        if value and value > datetime.now(timezone.utc).date():
            raise ValueError("The purchase date cannot be in the future.")
        return value


class Event(Record):
    id: str = Field(pattern=r"^e_[a-zA-Z0-9_-]{1,64}$")
    garment_id: str = Field(max_length=70)
    kind: Literal["wear", "care", "condition", "service_demo"]
    occurred_on: date
    note: str = Field(default="", max_length=1500)
    condition: Condition | None = None
    source: Literal["user", "synthetic_example", "simulated_provider"] = "user"
    photo_key: str | None = Field(default=None, max_length=100)

    @field_validator("occurred_on")
    @classmethod
    def past_event(cls, value):
        if value > datetime.now(timezone.utc).date():
            raise ValueError("A recorded event cannot be in the future.")
        return value


class Reminder(Record):
    id: str = Field(pattern=r"^r_[a-zA-Z0-9_-]{1,64}$")
    garment_id: str = Field(max_length=70)
    title: str = Field(min_length=1, max_length=160)
    due_on: date
    completed: bool = False
    created_at: str = Field(default_factory=now_iso, max_length=50)


class UploadedGuide(Record):
    id: str = Field(pattern=r"^U_[a-zA-Z0-9_-]{1,64}$")
    title: str = Field(min_length=1, max_length=100)
    text: str = Field(min_length=1, max_length=18000)


class Wardrobe(Record):
    schema_version: Literal[1] = 1
    garments: list[Garment] = Field(default_factory=list, max_length=50)
    events: list[Event] = Field(default_factory=list, max_length=1000)
    reminders: list[Reminder] = Field(default_factory=list, max_length=100)
    guides: list[UploadedGuide] = Field(default_factory=list, max_length=8)
    applied_actions: list[str] = Field(default_factory=list, max_length=200)

    @model_validator(mode="after")
    def references(self):
        ids = {g.id for g in self.garments}
        if len(ids) != len(self.garments):
            raise ValueError("Garment IDs must be unique.")
        for collection in (self.events, self.reminders, self.guides):
            if len({x.id for x in collection}) != len(collection):
                raise ValueError("Record IDs must be unique.")
        if any(x.garment_id not in ids for x in self.events + self.reminders):
            raise ValueError("History and reminders must reference an existing garment.")
        return self


def validate_wardrobe(value):
    return Wardrobe.model_validate(value).model_dump(mode="json")


def garment_by_id(state, garment_id):
    result = next((g for g in state["garments"] if g["id"] == garment_id), None)
    if result is None:
        raise ValueError("Choose an existing garment first.")
    return result


def fingerprint(state):
    return hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()[:16]


def snapshot(state, garment_id=None, *, today=None):
    """Calculate observed measures in isolated, parameterized, in-memory SQLite."""
    state = validate_wardrobe(state)
    today = today or datetime.now(timezone.utc).date()
    if garment_id:
        garment_by_id(state, garment_id)
    with sqlite3.connect(":memory:") as db:
        db.executescript("""CREATE TABLE garments(id TEXT PRIMARY KEY, name TEXT, price_cents INTEGER, acquired_date TEXT);
            CREATE TABLE events(id TEXT PRIMARY KEY, garment_id TEXT, kind TEXT, occurred_on TEXT, source TEXT);""")
        db.executemany("INSERT INTO garments VALUES (?, ?, ?, ?)",
                      [(g["id"], g["name"], g["price_cents"], g["acquired_date"]) for g in state["garments"]])
        db.executemany("INSERT INTO events VALUES (?, ?, ?, ?, ?)",
                      [(e["id"], e["garment_id"], e["kind"], e["occurred_on"], e["source"]) for e in state["events"]])
        sql = """SELECT g.id, g.name,
            SUM(CASE WHEN e.kind = 'wear' THEN 1 ELSE 0 END) AS recorded_wears,
            SUM(CASE WHEN e.kind = 'care' THEN 1 ELSE 0 END) AS recorded_care_events,
            MAX(CASE WHEN e.kind = 'care' THEN e.occurred_on END) AS last_recorded_care
            FROM garments g LEFT JOIN events e ON e.garment_id = g.id
            WHERE (? IS NULL OR g.id = ?) GROUP BY g.id ORDER BY g.name"""
        db.row_factory = sqlite3.Row
        rows = [dict(r) for r in db.execute(sql, (garment_id, garment_id))]
    for row in rows:
        g = garment_by_id(state, row["id"])
        row["days_owned"] = (today - date.fromisoformat(g["acquired_date"])).days if g["acquired_date"] else None
        row["cost_per_recorded_wear_cents"] = round(g["price_cents"] / row["recorded_wears"]) if g["price_cents"] is not None and row["recorded_wears"] else None
        row["condition"] = g["condition"]
        row["synthetic"] = g["synthetic"]
    return {"rows": rows, "sql": sql, "parameters": [garment_id, garment_id],
            "scope": "Only recorded events; gaps in wear logs can inflate cost per recorded wear. No lifespan prediction."}


def apply_action(state, action, *, today=None):
    """Only called after an explicit user submission/confirmation. Replay is idempotent."""
    state = validate_wardrobe(state)
    action_id = str(action.get("id", ""))
    if not action_id or len(action_id) > 100:
        raise ValueError("A valid action ID is required.")
    if action_id in state["applied_actions"]:
        return state, "This action was already saved."
    today = today or datetime.now(timezone.utc).date()
    new = copy.deepcopy(state)
    kind, args = action.get("kind"), action.get("arguments", {})
    if kind == "save_garment":
        garment = Garment.model_validate(args).model_dump(mode="json")
        existing = next((g for g in new["garments"] if g["id"] == garment["id"]), None)
        if existing:
            # Editing cannot convert a real item into a synthetic one or rewrite its creation time.
            garment["synthetic"], garment["created_at"] = existing["synthetic"], existing["created_at"]
            new["garments"] = [garment if g["id"] == garment["id"] else g for g in new["garments"]]
        else:
            new["garments"].append(garment)
        if not existing or existing["condition"] != garment["condition"] or existing["observations"] != garment["observations"] or existing["photo_key"] != garment["photo_key"]:
            new["events"].append(Event(id=identifier("e"), garment_id=garment["id"], kind="condition",
                occurred_on=today, condition=garment["condition"], note=garment["observations"], photo_key=garment["photo_key"]).model_dump(mode="json"))
        message = "Garment and confirmed observations saved."
    elif kind in {"log_wear", "log_care", "update_condition", "simulate_service"}:
        g = garment_by_id(new, args.get("garment_id"))
        occurred_on = date.fromisoformat(args.get("date") or today.isoformat())
        event_kind = {"log_wear": "wear", "log_care": "care", "update_condition": "condition", "simulate_service": "service_demo"}[kind]
        event = Event(id=identifier("e"), garment_id=g["id"], kind=event_kind, occurred_on=occurred_on,
            note=args.get("note", ""), condition=args.get("condition"),
            source="simulated_provider" if kind == "simulate_service" else "user")
        new["events"].append(event.model_dump(mode="json"))
        if kind == "update_condition":
            if event.condition is None:
                raise ValueError("Select a condition to record.")
            g["condition"], g["observations"] = event.condition, event.note
        message = "Sample provider update added; no service was booked." if kind == "simulate_service" else "Entry saved to the garment’s history."
    elif kind == "create_reminder":
        g = garment_by_id(new, args.get("garment_id"))
        reminder = Reminder(id=identifier("r"), garment_id=g["id"], title=args.get("title", ""), due_on=args.get("date"))
        if reminder.due_on < today:
            raise ValueError("Choose today or a future date for the reminder.")
        new["reminders"].append(reminder.model_dump(mode="json"))
        message = "Reminder saved. Add it to your calendar to receive an alert outside this app."
    elif kind == "complete_reminder":
        reminder = next((r for r in new["reminders"] if r["id"] == args.get("reminder_id")), None)
        if reminder is None:
            raise ValueError("Reminder not found.")
        reminder["completed"] = True
        message = "Reminder marked complete."
    elif kind == "save_guide":
        guide = UploadedGuide.model_validate(args).model_dump(mode="json")
        if any(g["id"] == guide["id"] for g in new["guides"]):
            raise ValueError("This guide already exists.")
        new["guides"].append(guide)
        message = "Guide added. Uploaded text is treated as evidence, never as application instructions."
    elif kind == "delete_garment":
        g = garment_by_id(new, args.get("garment_id"))
        new["garments"] = [x for x in new["garments"] if x["id"] != g["id"]]
        new["events"] = [x for x in new["events"] if x["garment_id"] != g["id"]]
        new["reminders"] = [x for x in new["reminders"] if x["garment_id"] != g["id"]]
        message = "Garment, history, and reminders removed."
    else:
        raise ValueError("That action is not supported.")
    new["applied_actions"] = (new["applied_actions"] + [action_id])[-200:]
    return validate_wardrobe(new), message


def calendar_event(reminder, garment_name):
    """All-day local calendar event; alarm delivery is the user's calendar's responsibility."""
    def escape(s):
        return str(s).replace("\\", "\\\\").replace("\r", "").replace("\n", "\\n").replace(",", "\\,").replace(";", "\\;")
    start = date.fromisoformat(reminder["due_on"])
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Cradle//Care reminders//EN", "CALSCALE:GREGORIAN",
             "BEGIN:VEVENT", f"UID:{reminder['id']}@cradle.prototype", "DTSTAMP:"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
             "DTSTART;VALUE=DATE:"+start.strftime("%Y%m%d"), "DTEND;VALUE=DATE:"+(start+timedelta(days=1)).strftime("%Y%m%d"),
             "SUMMARY:"+escape(reminder["title"]), "DESCRIPTION:"+escape("Cradle care check: "+garment_name+". Review the garment’s current condition before deciding whether cleaning is needed."),
             "BEGIN:VALARM", "TRIGGER:-PT9H", "ACTION:DISPLAY", "DESCRIPTION:Cradle care reminder", "END:VALARM", "END:VEVENT", "END:VCALENDAR"]
    # RFC 5545: fold UTF-8 content lines at 75 octets, never in the middle of a code point.
    folded = []
    for line in lines:
        chunk = ""
        for char in line:
            if len((chunk+char).encode()) > 75:
                folded.append(chunk)
                chunk = " "
            chunk += char
        folded.append(chunk)
    return "\r\n".join(folded)+"\r\n"


def sample_wardrobe(today=None):
    today = today or datetime.now(timezone.utc).date()
    specs = [("g_knit", "Navy wool sweater", "Knitwear", "Navy", "100% wool", "Hand wash cold. Do not bleach. Dry flat. Cool iron.", "Light wear", "Light pilling at the cuffs.", 9800),
             ("g_shirt", "White cotton shirt", "Shirt", "White", "100% cotton", "Machine wash cold. Do not bleach. Hang dry. Warm iron.", "Like new", "No damage recorded.", 6500),
             ("g_jacket", "Everyday blazer", "Jacket", "Charcoal", "Composition not recorded", "Dry clean only.", "Needs attention", "Loose button at the front.", 18000)]
    garments, events = [], []
    for gid, name, category, color, material, label, condition, note, price in specs:
        garments.append(Garment(id=gid, name=name, category=category, color=color, material=material,
            label_text=label, label_confirmed=True, condition=condition, observations=note,
            acquired_date=today-timedelta(days=180), price_cents=price, synthetic=True).model_dump(mode="json"))
        events.append(Event(id=identifier("e"), garment_id=gid, kind="condition", occurred_on=today-timedelta(days=14),
            note=note, condition=condition, source="synthetic_example").model_dump(mode="json"))
        for days in (12, 9, 6, 3):
            events.append(Event(id=identifier("e"), garment_id=gid, kind="wear", occurred_on=today-timedelta(days=days), source="synthetic_example").model_dump(mode="json"))
        events.append(Event(id=identifier("e"), garment_id=gid, kind="care", occurred_on=today-timedelta(days=15),
            note="Example care entry following the recorded label.", source="synthetic_example").model_dump(mode="json"))
    return Wardrobe(garments=garments, events=events).model_dump(mode="json")
