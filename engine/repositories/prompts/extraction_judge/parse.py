"""The judge's answer as the shape the checks and the verdict store read (spec 0011.05)."""

from __future__ import annotations

import json
import re


def parse(text: str) -> dict | None:
    """The judge's JSON answer, or None when it is not one of the asked shape. A code fence is tolerated."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        out = json.loads(text)
    except ValueError:
        return None
    shaped = isinstance(out, dict) and isinstance(out.get("labels"), list) and all(
        isinstance(v, dict) and isinstance(v.get("claims"), list) and isinstance(v.get("missed"), list)
        and all(isinstance(x, dict) for x in v["claims"] + v["missed"])
        for v in out["labels"]
    )
    return out if shaped else None
