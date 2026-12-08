"""Command line entry point: `meeting-agent agenda|extract|track ...`."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import fetch
from .llm import DEFAULT_MODEL, DEFAULT_WORKER_MODEL, Worker


def _client():
    import anthropic
    return anthropic.Anthropic()


def cmd_agenda(a) -> int:
    from .agent import run_agent
    parts = [f"Previous meeting: {a.prev}"]
    if a.next:
        parts.append(f"Next meeting (already held): {a.next}")
    elif a.index:
        parts.append(f"The next meeting is not given. Find it on this index page: {a.index}")
    else:
        print("give --next or --index", file=sys.stderr)
        return 2
    if a.team:
        parts.append(f"Team: {a.team}")
    parts.append("Build the agenda for the meeting after the next one.")
    client = _client()
    worker = Worker(client=client, model=a.worker_model, use_fallbacks=not a.no_fallbacks)
    ws = run_agent("\n".join(parts), Path(a.out), client=client, model=a.model, worker=worker,
                   effort=a.effort, max_turns=a.max_turns, use_fallbacks=not a.no_fallbacks)
    print(f"\nOutputs in {a.out}/ (agenda.md, nudges.md, extractions.json, followups.json, trace.jsonl)")
    return 0 if ws.agenda_path else 1


def cmd_extract(a) -> int:
    text, origin = fetch.load_text(a.source)
    w = Worker(client=_client(), model=a.worker_model, use_fallbacks=not a.no_fallbacks)
    res = w.extract(text, a.date or fetch.guess_date(text, origin))
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


def cmd_track(a) -> int:
    items = json.loads(Path(a.items).read_text())
    items = items.get("items") or items.get("action_items") or items
    for i, it in enumerate(items, 1):
        it.setdefault("id", f"A{i}")
        it.setdefault("source_quote", (it.get("source") or {}).get("quote"))
    text, _ = fetch.load_text(a.next)
    w = Worker(client=_client(), model=a.worker_model, use_fallbacks=not a.no_fallbacks)
    print(json.dumps(w.track(items, a.prev_label, a.next, text), indent=2, ensure_ascii=False))
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="meeting-agent", description="Meeting follow-up agent built on the Claude API")
    p.add_argument("--worker-model", default=DEFAULT_WORKER_MODEL, help="model for the extract/track calls")
    p.add_argument("--no-fallbacks", action="store_true", help="do not send the server-side refusal fallback option")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("agenda", help="run the agent: previous meeting -> follow-ups -> next agenda + reminder drafts")
    s.add_argument("--prev", required=True, help="previous meeting: file path or URL")
    s.add_argument("--next", help="next meeting (already held): file path or URL")
    s.add_argument("--index", help="index page of the meeting series, to let the agent find the next meeting itself")
    s.add_argument("--team", help="team or series name, to help the agent pick the right logs")
    s.add_argument("--out", default="out")
    s.add_argument("--model", default=DEFAULT_MODEL, help="model that runs the agent loop")
    s.add_argument("--effort", default="medium", choices=["low", "medium", "high", "xhigh", "max"])
    s.add_argument("--max-turns", type=int, default=30)
    s.set_defaults(fn=cmd_agenda)

    s = sub.add_parser("extract", help="one-shot: extract decisions and action items from one meeting")
    s.add_argument("source")
    s.add_argument("--date")
    s.set_defaults(fn=cmd_extract)

    s = sub.add_parser("track", help="one-shot: label each item's status in the next meeting")
    s.add_argument("--items", required=True, help="JSON file with action items (output of extract, or a list)")
    s.add_argument("--next", required=True)
    s.add_argument("--prev-label", default="previous meeting")
    s.set_defaults(fn=cmd_track)

    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
