"""Read the attribution check's one-line answer (spec 0014)."""

from __future__ import annotations

import re

ANSWER = re.compile(r"\s*`?answer\s*:\s*(yes|no|unsure)`?\s*\.?\s*", re.IGNORECASE)


def parse(text: str) -> dict | None:
    """`{"answer": "yes" | "no" | "unsure"}`, or None unless the text is one answer line."""
    lines = [x for x in text.splitlines() if x.strip()]
    m = ANSWER.fullmatch(lines[0]) if len(lines) == 1 else None
    return {"answer": m.group(1).lower()} if m else None
