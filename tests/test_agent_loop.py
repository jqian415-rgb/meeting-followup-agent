"""Runs the whole agent loop against a scripted fake Claude client (no API key, no network).
It checks the agentic behaviours: tool dispatch, quote self-check + retry, follow-up tracking, nudges, agenda."""
import json
from pathlib import Path
from types import SimpleNamespace as NS

from meeting_agent.agent import run_agent
from meeting_agent.llm import Worker

DATA = Path(__file__).resolve().parent.parent / "eval" / "data" / "transcripts"
PREV = str(DATA / "openstack-tc-2025-04-29.txt")
NEXT = str(DATA / "openstack-tc-2025-05-06.txt")


def text(t):
    return NS(type="text", text=t)


def tool(i, name, **inp):
    return NS(type="tool_use", id=f"tu{i}", name=name, input=inp)


def msg(content, stop="tool_use"):
    return NS(content=content, stop_reason=stop, usage=NS(input_tokens=10, output_tokens=5))


GOOD_PREV = {"decisions": [{"summary": "bauzas is VMT liaison", "made_by": "gouthamr", "result": "agreed",
                            "source": {"time": "17:20:09", "quote": "okay, ty bauzas++ you're it"}}],
             "action_items": [{"task": "Bump the Skyline SBOM mailing-list thread", "owner": "gouthamr", "deadline": "2025-05-02",
                               "deadline_text": "this week", "source": {"time": "17:07:06", "quote": "i'll bump it up this week"}}]}
BAD_PREV = json.loads(json.dumps(GOOD_PREV))
BAD_PREV["action_items"][0]["source"]["quote"] = "I will bump the thread this week"  # paraphrase, not verbatim
TRACK = {"items": [{"id": "A1", "status": "slipped", "reason": "still working on it",
                    "evidence": {"time": "17:05:29", "quote": "still working on bumping the mailing list thread on Skyline SBOM"}}]}
NEXT_ITEMS = {"decisions": [], "action_items": []}


class FakeMessages:
    def __init__(self):
        self.agent_script = [
            msg([text("Loading both meetings."), tool(1, "load_meeting", source=PREV), tool(2, "load_meeting", source=NEXT)]),
            msg([tool(3, "extract_action_items", meeting_id="openstack-tc-2025-04-29")]),
            msg([text("A1's quote failed; retrying."),
                 tool(4, "extract_action_items", meeting_id="openstack-tc-2025-04-29", feedback="A1 quote not verbatim")]),
            msg([tool(5, "track_followups", prev_meeting_id="openstack-tc-2025-04-29", next_meeting_id="openstack-tc-2025-05-06"),
                 tool(6, "extract_action_items", meeting_id="openstack-tc-2025-05-06")]),
            msg([tool(7, "draft_nudge", owner="gouthamr", item_ids=["prev:A1"], why="slipped",
                      message="Hi gouthamr, a reminder about bumping the Skyline SBOM thread.")]),
            msg([tool(8, "write_agenda", markdown="# OpenStack TC agenda\n## Carried over\n- A1 gouthamr: slipped\n")]),
            msg([text("Agenda saved.")], stop="end_turn"),
        ]
        self.agent_script_copy = list(self.agent_script)
        self.worker_script = [BAD_PREV, GOOD_PREV, TRACK, NEXT_ITEMS]
        self.agent_calls, self.worker_calls = [], []

    def create(self, **kw):
        if "tools" in kw:
            last = kw["messages"][-1]
            self.agent_calls.append({**kw, "last_role": last["role"], "last_content": list(last["content"]) if isinstance(last["content"], list) else last["content"]})
            return self.agent_script.pop(0)
        self.worker_calls.append(kw)
        return msg([text(json.dumps(self.worker_script.pop(0)))], stop="end_turn")


def test_full_loop(tmp_path):
    fake = FakeMessages()
    client = NS(beta=NS(messages=fake))
    ws = run_agent("Previous: x. Next: y.", tmp_path, client=client, worker=Worker(client=client), on_event=lambda s: None)

    # quote self-check caught the paraphrase, and the retry carried the feedback
    assert "A1 quote not verbatim" in fake.worker_calls[1]["messages"][0]["content"]
    first_extract = [e for e in ws.log if e.get("tool") == "extract_action_items"][0]["result"]
    assert first_extract["quote_check"] != "all quotes found verbatim"
    assert ws.extractions["openstack-tc-2025-04-29"]["items"][0]["quote_verified"] is True
    assert ws.extractions["openstack-tc-2025-04-29"]["attempts"] == 2

    # tracker evidence verified against the next meeting
    t = ws.trackings["openstack-tc-2025-04-29->openstack-tc-2025-05-06"]["items"][0]
    assert t["status"] == "slipped" and t["evidence_verified"] is True

    # outputs written
    assert (tmp_path / "agenda.md").read_text().startswith("# OpenStack TC agenda")
    assert "gouthamr" in (tmp_path / "nudges.md").read_text()
    assert (tmp_path / "trace.jsonl").exists()

    # after every tool call turn, the next request ends with one user message holding all tool results
    for prev, call in zip(fake.agent_script_copy, fake.agent_calls[1:]):
        ids = [b.id for b in prev.content if b.type == "tool_use"]
        assert call["last_role"] == "user"
        assert [r["tool_use_id"] for r in call["last_content"]] == ids
    # request shape: structured output for workers, fallback opt-in everywhere
    assert fake.worker_calls[0]["output_config"]["format"]["type"] == "json_schema"
    assert fake.agent_calls[0]["fallbacks"] == "default"


def test_unverified_tracker_evidence_is_flagged(tmp_path):
    fake = FakeMessages()
    client = NS(beta=NS(messages=fake))
    from meeting_agent import tools
    ws = tools.Workspace(worker=Worker(client=client), out_dir=tmp_path)
    tools.load_meeting(ws, PREV)
    tools.load_meeting(ws, NEXT)
    fake.worker_script = [GOOD_PREV, {"items": [{"id": "A1", "status": "done", "reason": "x",
                                                 "evidence": {"time": "17:00", "quote": "the thread was bumped and answered"}}]}]
    tools.extract_action_items(ws, "openstack-tc-2025-04-29")
    res = tools.track_followups(ws, "openstack-tc-2025-04-29", "openstack-tc-2025-05-06")
    assert res["items"][0]["evidence_verified"] is False
    assert "warning" in res


def test_tool_errors_are_returned_not_raised(tmp_path):
    from meeting_agent import tools
    ws = tools.Workspace(worker=None, out_dir=tmp_path)
    out, is_err = tools.run_tool(ws, "track_followups", {"prev_meeting_id": "nope", "next_meeting_id": "nope"})
    assert is_err and "unknown meeting_id" in out
