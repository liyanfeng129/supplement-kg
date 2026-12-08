"""Read the attribution check's one-line answer (spec 0014)."""

from __future__ import annotations

import re

ANSWER = re.compile(r"\s*`?(main|about)\s*:\s*(yes|no|unsure|ingredient|other)`?\s*\.?\s*", re.IGNORECASE)


def parse(text: str) -> dict | None:
    """`{"question": "main" | "about", "answer": ...}`, or None unless the text is one answer line."""
    lines = [x for x in text.splitlines() if x.strip()]
    m = ANSWER.fullmatch(lines[0]) if len(lines) == 1 else None
    if not m:
        return None
    return {"question": m.group(1).lower(), "answer": m.group(2).lower()}
