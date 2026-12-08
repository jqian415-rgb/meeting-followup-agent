"""The agent's tools. Big objects (transcripts, item lists) stay in the Workspace and are passed by id,
so the model's context holds short summaries instead of whole transcripts."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from . import fetch
from .llm import Worker
from .quotes import normalize, quote_in

MAX_EXTRACT_ATTEMPTS = 3


@dataclass
class Meeting:
    id: str
    origin: str
    date: str | None
    text: str


@dataclass
class Workspace:
    worker: Worker
    out_dir: Path
    meetings: dict[str, Meeting] = field(default_factory=dict)
    extractions: dict[str, dict] = field(default_factory=dict)      # meeting_id -> {"attempts": n, "items": [...], "decisions": [...]}
    trackings: dict[str, dict] = field(default_factory=dict)        # "prev->next" -> {"items": [...]}
    nudges: list[dict] = field(default_factory=list)
    agenda_path: Path | None = None
    log: list[dict] = field(default_factory=list)


# ---------- tool schemas (sent to the model) ----------

TOOLS = [
    {
        "name": "load_meeting",
        "description": "Load a meeting record from a local file path or a public http(s) URL (meetbot IRC/Matrix logs, "
                       "plain-text logs or an HTML page). Returns a meeting_id plus the date and the first lines, so you can "
                       "check it is the meeting you wanted. Use the meeting_id with the other tools.",
        "input_schema": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": "Local path or http(s) URL"},
                "date": {"type": "string", "description": "Meeting date YYYY-MM-DD, if you know it better than the guess"},
            },
            "required": ["source"],
            "additionalProperties": False,
        },
    },
    {
        "name": "list_meeting_logs",
        "description": "List the links on a public index page of meeting logs (for example a meetbot directory such as "
                       "https://meetings.opendev.org/meetings/tc/2025/ or https://irclogs.ubuntu.com/2025/03/), oldest first, "
                       "each with the date found in it. Use it to find the meeting that came after a given one.",
        "input_schema": {
            "type": "object",
            "properties": {
                "index_url": {"type": "string"},
                "pattern": {"type": "string", "description": "Optional regex; keep only links whose URL or text matches, e.g. '\\.log\\.html$'"},
            },
            "required": ["index_url"],
            "additionalProperties": False,
        },
    },
    {
        "name": "extract_action_items",
        "description": "Run the tested extraction prompt on one loaded meeting. Returns its decisions and action items "
                       "(ids A1, A2, ...), each with a source quote. Quotes are checked against the transcript automatically "
                       "and failures are listed. To retry after a failed check, call again with feedback describing what to fix; "
                       "at most 3 attempts per meeting.",
        "input_schema": {
            "type": "object",
            "properties": {
                "meeting_id": {"type": "string"},
                "feedback": {"type": "string", "description": "Only on a retry: what the previous attempt got wrong"},
            },
            "required": ["meeting_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "track_followups",
        "description": "Check what happened to the previous meeting's action items in the next meeting. Labels each item "
                       "done / in_progress / slipped / dropped / not_mentioned with a supporting quote from the next meeting. "
                       "Evidence quotes are verified automatically; a status whose quote cannot be found is marked unverified.",
        "input_schema": {
            "type": "object",
            "properties": {
                "prev_meeting_id": {"type": "string"},
                "next_meeting_id": {"type": "string"},
            },
            "required": ["prev_meeting_id", "next_meeting_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "draft_nudge",
        "description": "Save a short, friendly reminder for one owner about their open items. It is only a draft for a human "
                       "to review; nothing is ever sent.",
        "input_schema": {
            "type": "object",
            "properties": {
                "owner": {"type": "string"},
                "item_ids": {"type": "array", "items": {"type": "string"}, "description": "e.g. ['prev:A2', 'next:A1']"},
                "why": {"type": "string", "description": "One line: why this owner needs a nudge"},
                "message": {"type": "string"},
            },
            "required": ["owner", "item_ids", "why", "message"],
            "additionalProperties": False,
        },
    },
    {
        "name": "write_agenda",
        "description": "Save the finished agenda for the upcoming meeting as Markdown. Call it once, at the end.",
        "input_schema": {
            "type": "object",
            "properties": {"markdown": {"type": "string"}},
            "required": ["markdown"],
            "additionalProperties": False,
        },
    },
]


# ---------- implementations ----------

def _meeting(ws: Workspace, mid: str) -> Meeting:
    if mid not in ws.meetings:
        raise KeyError(f"unknown meeting_id {mid!r}; loaded: {sorted(ws.meetings)}")
    return ws.meetings[mid]


def load_meeting(ws: Workspace, source: str, date: str | None = None) -> dict:
    text, origin = fetch.load_text(source)
    if len(text.strip()) < 200:
        raise ValueError(f"{source} returned almost no text ({len(text)} chars); is it the right page?")
    date = date or fetch.guess_date(text, origin)
    base = Path(origin.rstrip("/")).name.split("?")[0] or "meeting"
    for suffix in (".log.html", ".html", ".txt", ".log"):
        if base.endswith(suffix):
            base = base[: -len(suffix)]
    mid, n = base, 2
    while mid in ws.meetings and ws.meetings[mid].origin != origin:
        mid, n = f"{base}-{n}", n + 1
    ws.meetings[mid] = Meeting(mid, origin, date, text)
    lines = text.splitlines()
    return {"meeting_id": mid, "date": date, "origin": origin, "lines": len(lines),
            "first_lines": [ln[:200] for ln in lines[:12]]}


def list_meeting_logs(ws: Workspace, index_url: str, pattern: str | None = None) -> dict:
    links = fetch.list_links(index_url, pattern)
    return {"count": len(links), "links": links[-200:]}


def extract_action_items(ws: Workspace, meeting_id: str, feedback: str | None = None) -> dict:
    m = _meeting(ws, meeting_id)
    prev = ws.extractions.get(meeting_id)
    attempts = (prev or {}).get("attempts", 0)
    if attempts >= MAX_EXTRACT_ATTEMPTS:
        return {"error": f"already tried {attempts} times; use the best attempt so far", "result": _summary(prev)}
    raw = ws.worker.extract(m.text, m.date, feedback if attempts else None)
    tn = normalize(m.text)
    items = []
    for i, a in enumerate(raw.get("action_items", []), 1):
        q = (a.get("source") or {}).get("quote")
        items.append({"id": f"A{i}", "task": a["task"], "owner": a.get("owner"), "deadline": a.get("deadline"),
                      "deadline_text": a.get("deadline_text"), "source_time": (a.get("source") or {}).get("time"),
                      "source_quote": q, "quote_verified": quote_in(q, m.text, tn)})
    decisions = []
    for i, d in enumerate(raw.get("decisions", []), 1):
        q = (d.get("source") or {}).get("quote")
        decisions.append({"id": f"D{i}", **{k: d.get(k) for k in ("summary", "made_by", "result")},
                          "source_time": (d.get("source") or {}).get("time"), "source_quote": q,
                          "quote_verified": quote_in(q, m.text, tn)})
    record = {"attempts": attempts + 1, "items": items, "decisions": decisions}
    # keep the attempt with fewer unverified quotes
    if prev and _bad(prev) < _bad(record):
        prev["attempts"] = attempts + 1
        return {"note": "this attempt was worse than the previous one, which is kept", **_summary(prev)}
    ws.extractions[meeting_id] = record
    return _summary(record)


def _bad(rec: dict) -> int:
    return sum(not x["quote_verified"] for x in rec["items"] + rec["decisions"])


def _summary(rec: dict) -> dict:
    failed = [f"{x['id']}: {x['source_quote']!r}" for x in rec["items"] + rec["decisions"] if not x["quote_verified"]]
    return {"attempts": rec["attempts"], "action_items": rec["items"], "decisions": rec["decisions"],
            "quote_check": "all quotes found verbatim" if not failed else {"not_found_in_transcript": failed}}


def track_followups(ws: Workspace, prev_meeting_id: str, next_meeting_id: str) -> dict:
    prev, nxt = _meeting(ws, prev_meeting_id), _meeting(ws, next_meeting_id)
    ext = ws.extractions.get(prev_meeting_id)
    if not ext:
        raise ValueError(f"run extract_action_items on {prev_meeting_id} first")
    if not ext["items"]:
        return {"items": [], "note": "the previous meeting has no action items"}
    raw = ws.worker.track(ext["items"], f"{prev.id}, {prev.date}", f"{nxt.id}, {nxt.date}", nxt.text)
    by_id = {it["id"]: it for it in ext["items"]}
    out, tn = [], normalize(nxt.text)
    for r in raw.get("items", []):
        if r["id"] not in by_id:
            continue
        ev = r.get("evidence") or None
        verified = r["status"] == "not_mentioned" or (ev is not None and quote_in(ev.get("quote"), nxt.text, tn))
        out.append({**{k: by_id[r["id"]][k] for k in ("id", "task", "owner", "deadline", "deadline_text")},
                    "status": r["status"], "evidence": ev, "reason": r.get("reason"), "evidence_verified": verified})
    missing = [i for i in by_id if i not in {o["id"] for o in out}]
    ws.trackings[f"{prev_meeting_id}->{next_meeting_id}"] = {"items": out}
    res = {"items": out}
    if missing:
        res["missing_ids"] = missing
    unverified = [o["id"] for o in out if not o["evidence_verified"]]
    if unverified:
        res["warning"] = (f"evidence for {unverified} was not found verbatim in the next meeting; "
                          "treat those statuses as unconfirmed")
    return res


def draft_nudge(ws: Workspace, owner: str, item_ids: list[str], why: str, message: str) -> dict:
    ws.nudges.append({"owner": owner, "item_ids": item_ids, "why": why, "message": message})
    return {"saved": True, "drafts_so_far": len(ws.nudges)}


def write_agenda(ws: Workspace, markdown: str) -> dict:
    ws.out_dir.mkdir(parents=True, exist_ok=True)
    path = ws.out_dir / "agenda.md"
    path.write_text(markdown, encoding="utf-8")
    ws.agenda_path = path
    return {"saved": str(path)}


HANDLERS = {
    "load_meeting": load_meeting,
    "list_meeting_logs": list_meeting_logs,
    "extract_action_items": extract_action_items,
    "track_followups": track_followups,
    "draft_nudge": draft_nudge,
    "write_agenda": write_agenda,
}


def run_tool(ws: Workspace, name: str, args: dict) -> tuple[str, bool]:
    """Returns (json text for the tool_result, is_error)."""
    if name not in HANDLERS:
        return json.dumps({"error": f"unknown tool {name}"}), True
    try:
        result = HANDLERS[name](ws, **args)
        return json.dumps(result, ensure_ascii=False), False
    except Exception as e:  # report to the model so it can recover
        return json.dumps({"error": f"{type(e).__name__}: {e}"}), True


def save_outputs(ws: Workspace) -> None:
    ws.out_dir.mkdir(parents=True, exist_ok=True)
    (ws.out_dir / "extractions.json").write_text(json.dumps(ws.extractions, indent=2, ensure_ascii=False))
    (ws.out_dir / "followups.json").write_text(json.dumps(ws.trackings, indent=2, ensure_ascii=False))
    if ws.nudges:
        md = ["# Reminder drafts (not sent)", ""]
        for n in ws.nudges:
            md += [f"## To {n['owner']} ({', '.join(n['item_ids'])})", f"_Why: {n['why']}_", "", n["message"], ""]
        (ws.out_dir / "nudges.md").write_text("\n".join(md))
    with open(ws.out_dir / "trace.jsonl", "w") as f:
        for entry in ws.log:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
