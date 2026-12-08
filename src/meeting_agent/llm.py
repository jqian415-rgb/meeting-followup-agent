"""Thin wrapper around the Anthropic SDK for the single-purpose worker calls (extract, track)."""
from __future__ import annotations

import json
import os
from importlib import resources

import anthropic

DEFAULT_MODEL = os.environ.get("MEETING_AGENT_MODEL", "claude-opus-5-5")
DEFAULT_WORKER_MODEL = os.environ.get("MEETING_AGENT_WORKER_MODEL", DEFAULT_MODEL)
# Server-side refusal fallback: if the model declines, the API retries on a fallback model in the same call.
FALLBACK_BETA = "server-side-fallback-2026-07-01"

_SOURCE = {
    "type": "object",
    "properties": {"time": {"type": ["string", "null"]}, "quote": {"type": "string"}},
    "required": ["time", "quote"],
    "additionalProperties": False,
}
_NULLABLE_STR = {"type": ["string", "null"]}

EXTRACT_SCHEMA = {
    "type": "object",
    "properties": {
        "decisions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"summary": {"type": "string"}, "made_by": _NULLABLE_STR, "result": _NULLABLE_STR, "source": _SOURCE},
                "required": ["summary", "made_by", "result", "source"],
                "additionalProperties": False,
            },
        },
        "action_items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "task": {"type": "string"},
                    "owner": _NULLABLE_STR,
                    "deadline": _NULLABLE_STR,
                    "deadline_text": _NULLABLE_STR,
                    "source": _SOURCE,
                },
                "required": ["task", "owner", "deadline", "deadline_text", "source"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["decisions", "action_items"],
    "additionalProperties": False,
}

STATUSES = ["done", "in_progress", "slipped", "dropped", "not_mentioned"]
TRACK_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "status": {"type": "string", "enum": STATUSES},
                    "evidence": {"anyOf": [{"type": "null"}, _SOURCE]},
                    "reason": {"type": "string"},
                },
                "required": ["id", "status", "evidence", "reason"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}


def prompt_template(name: str) -> str:
    return resources.files("meeting_agent.prompts").joinpath(f"{name}.md").read_text(encoding="utf-8")


class RefusalError(RuntimeError):
    pass


class Worker:
    """Makes one structured-output call per task. The agent loop uses these as tools."""

    def __init__(self, client: anthropic.Anthropic | None = None, model: str = DEFAULT_WORKER_MODEL,
                 effort: str = "medium", use_fallbacks: bool = True):
        self.client = client or anthropic.Anthropic()
        self.model = model
        self.effort = effort
        self.use_fallbacks = use_fallbacks
        self.usage = {"input_tokens": 0, "output_tokens": 0}

    def json_call(self, prompt: str, schema: dict, max_tokens: int = 16000) -> dict:
        kwargs = dict(
            model=self.model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
            output_config={"effort": self.effort, "format": {"type": "json_schema", "schema": schema}},
        )
        if self.use_fallbacks:
            kwargs.update(betas=[FALLBACK_BETA], fallbacks="default")
        resp = self.client.beta.messages.create(**kwargs)
        self.usage["input_tokens"] += getattr(resp.usage, "input_tokens", 0) or 0
        self.usage["output_tokens"] += getattr(resp.usage, "output_tokens", 0) or 0
        if resp.stop_reason == "refusal":
            raise RefusalError("the model declined this request")
        if resp.stop_reason == "max_tokens":
            raise RuntimeError("output hit max_tokens before the JSON was complete")
        text = next(b.text for b in resp.content if b.type == "text")
        return json.loads(text)

    def extract(self, transcript: str, meeting_date: str | None, feedback: str | None = None) -> dict:
        prompt = (prompt_template("extract")
                  .replace("{{MEETING_DATE}}", meeting_date or "unknown")
                  .replace("{{TRANSCRIPT}}", transcript))
        if feedback:
            prompt += ("\n\nA checker reviewed your previous answer for this transcript and found problems. "
                       "Fix them in this answer. Every quote must be copied exactly from one transcript line.\n"
                       + feedback)
        return self.json_call(prompt, EXTRACT_SCHEMA)

    def track(self, items: list[dict], prev_label: str, next_label: str, next_transcript: str) -> dict:
        lines = [json.dumps({k: it.get(k) for k in ("id", "task", "owner", "deadline_text", "source_quote")}, ensure_ascii=False)
                 for it in items]
        prompt = (prompt_template("track")
                  .replace("{{MEETING_N}}", prev_label)
                  .replace("{{MEETING_N1}}", next_label)
                  .replace("{{ITEMS}}", "\n".join(lines))
                  .replace("{{TRANSCRIPT}}", next_transcript))
        return self.json_call(prompt, TRACK_SCHEMA)
