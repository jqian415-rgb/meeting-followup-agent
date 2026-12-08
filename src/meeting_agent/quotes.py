"""Deterministic check that a quote really appears in a transcript."""
from __future__ import annotations

import re

_QUOTE_CHARS = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "—": "-", "–": "-"})


def normalize(text: str | None) -> str:
    text = (text or "").translate(_QUOTE_CHARS).lower()
    return re.sub(r"\s+", " ", text).strip()


def quote_in(quote: str | None, transcript: str, transcript_norm: str | None = None) -> bool:
    q = normalize(quote)
    if not q:
        return False
    return q in (transcript_norm if transcript_norm is not None else normalize(transcript))


def check_quotes(entries: list[dict], transcript: str) -> list[dict]:
    """entries: [{"id": ..., "quote": ...}]. Returns the entries whose quote is not found verbatim."""
    tn = normalize(transcript)
    return [e for e in entries if not quote_in(e.get("quote"), transcript, tn)]
