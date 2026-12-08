"""Read the judge's batch answer: one `<case id> | <answer> | <reason>` line per case (spec 0014)."""

from __future__ import annotations

import re

LINE = re.compile(r"\s*`?(?P<case_id>[qQ][12]:\S+?)`?\s*\|\s*`?(?P<answer>[a-zA-Z]+)`?\s*\|\s*(?P<reason>.*?)\s*")


def parse(text: str) -> dict | None:
    """`{"answers": [{"case_id", "answer", "reason"}, ...]}`, or None if any non-blank line is not an answer line."""
    answers = []
    for line in text.strip().splitlines():
        if not line.strip() or line.strip().startswith("```"):
            continue
        m = LINE.fullmatch(line)
        if not m:
            return None
        answers.append({"case_id": m["case_id"], "answer": m["answer"].lower(), "reason": m["reason"]})
    return {"answers": answers} if answers else None
