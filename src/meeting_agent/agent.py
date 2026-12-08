"""The agent loop: Claude decides which tool to call next until the agenda is written."""
from __future__ import annotations

import datetime as dt
import json
import time
from pathlib import Path
from typing import Callable

import anthropic

from .llm import DEFAULT_MODEL, FALLBACK_BETA, Worker
from .tools import TOOLS, Workspace, run_tool, save_outputs

SYSTEM = """You are a meeting follow-up agent working for a program manager. Your job: prepare the agenda for a team's
upcoming meeting from the record of its recent meetings, so that nothing promised in a meeting is silently forgotten.

You have tools to load public meeting records, find the next meeting in a series, extract action items with a tested
prompt, check each item's status in the following meeting, and save reminder drafts and the agenda.

How to work:
1. Load the meetings you are given. If you were given only the previous meeting and an index page, use
   list_meeting_logs to find the first meeting of the same series held after it, then load that one. Check from the
   first lines that it is the same team's meeting; if a page holds several teams' meetings, say which part you used.
2. Extract action items from the previous meeting. Every item comes with a source quote that is checked against the
   transcript. If any quote fails, retry once with feedback naming the failed items; never invent or repair a quote yourself.
   If quotes still fail, keep going but mark those items "unverified" in the agenda.
3. Track the previous meeting's items in the next meeting. Treat a status whose evidence is unverified as unconfirmed.
4. Extract the next meeting's own new action items too, since the agenda is for the meeting after it.
5. Decide who needs a nudge. Draft one reminder per owner (not per item) when they own an item that slipped, or that was
   not mentioned and is past its deadline or was due "by next meeting". Do not nudge for done or dropped items, or for
   items with no owner. Keep each reminder short, friendly and specific, and quote the commitment.
6. Write the agenda with write_agenda, in Markdown, with these sections:
   - Title line with team, the upcoming meeting and the two meetings it is based on (with their source links)
   - "Carried over": open items from the previous meeting (slipped, in_progress, not_mentioned) with owner, status and
     the evidence quote and time
   - "Done since last time": completed items, one line each
   - "New from the last meeting": the next meeting's own action items, with owner and deadline
   - "Decisions to note": decisions from the last meeting
   - "Needs a decision": items that were dropped without a clear reason, or have no owner
   - A short "How this was made" note: tools used, retries, anything unverified
Keep the agenda tight: one line per item. Never send anything to anyone; reminders are drafts.
When the agenda is saved, reply with a two-sentence summary."""


def _block_to_log(b) -> dict:
    if b.type == "text":
        return {"type": "text", "text": b.text}
    if b.type == "tool_use":
        return {"type": "tool_use", "name": b.name, "input": b.input}
    return {"type": b.type}


def run_agent(task: str, out_dir: Path, client: anthropic.Anthropic | None = None, model: str = DEFAULT_MODEL,
              worker: Worker | None = None, effort: str = "medium", max_turns: int = 30,
              use_fallbacks: bool = True, on_event: Callable[[str], None] = print) -> Workspace:
    client = client or anthropic.Anthropic()
    worker = worker or Worker(client=client, use_fallbacks=use_fallbacks)
    ws = Workspace(worker=worker, out_dir=out_dir)
    today = dt.date.today().isoformat()
    messages: list[dict] = [{"role": "user", "content": f"Today is {today}.\n\n{task}"}]
    usage = {"input_tokens": 0, "output_tokens": 0}

    for turn in range(1, max_turns + 1):
        kwargs = dict(model=model, max_tokens=16000, system=SYSTEM, tools=TOOLS, messages=messages,
                      output_config={"effort": effort}, cache_control={"type": "ephemeral"})
        if use_fallbacks:
            kwargs.update(betas=[FALLBACK_BETA], fallbacks="default")
        t0 = time.time()
        resp = client.beta.messages.create(**kwargs)
        usage["input_tokens"] += getattr(resp.usage, "input_tokens", 0) or 0
        usage["output_tokens"] += getattr(resp.usage, "output_tokens", 0) or 0
        ws.log.append({"turn": turn, "stop_reason": resp.stop_reason, "seconds": round(time.time() - t0, 1),
                       "content": [_block_to_log(b) for b in resp.content]})
        for b in resp.content:
            if b.type == "text" and b.text.strip():
                on_event(f"[agent] {b.text.strip()}")
        messages.append({"role": "assistant", "content": resp.content})

        if resp.stop_reason == "refusal":
            on_event("[agent] the model declined to continue")
            break
        if resp.stop_reason == "pause_turn":
            continue
        if resp.stop_reason == "max_tokens":
            messages.append({"role": "user", "content": "Your last reply was cut off. Continue, more briefly."})
            continue
        tool_uses = [b for b in resp.content if b.type == "tool_use"]
        if not tool_uses:
            if ws.agenda_path is None and turn < max_turns:
                messages.append({"role": "user", "content": "The agenda has not been saved yet. Finish the work and call write_agenda."})
                continue
            break

        results = []
        for tu in tool_uses:
            on_event(f"[tool] {tu.name}({_short(tu.input)})")
            t0 = time.time()
            text, is_error = run_tool(ws, tu.name, dict(tu.input))
            ws.log.append({"turn": turn, "tool": tu.name, "input": tu.input, "is_error": is_error,
                           "seconds": round(time.time() - t0, 1), "result": json.loads(text)})
            if is_error:
                on_event(f"[tool] {tu.name} failed: {text[:200]}")
            results.append({"type": "tool_result", "tool_use_id": tu.id, "content": text, "is_error": is_error})
        messages.append({"role": "user", "content": results})
    else:
        on_event(f"[agent] stopped after {max_turns} turns")

    ws.log.append({"usage": {"agent": usage, "workers": worker.usage}})
    save_outputs(ws)
    return ws


def _short(args: dict) -> str:
    parts = []
    for k, v in args.items():
        s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
        parts.append(f"{k}={s[:60] + '...' if len(s) > 60 else s}")
    return ", ".join(parts)
