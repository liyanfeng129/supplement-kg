"""What finding claim targets reads and returns (spec 0015)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

# C condition, F function, P population, S substance
TargetType = Literal["C", "F", "P", "S"]


@dataclass(frozen=True)
class TargetText:
    """One distinct claim text. `section` is where the source printed it: a substance counts only in a risk text."""

    text_id: str
    section: Literal["purpose", "risk"]
    text: str


@dataclass(frozen=True)
class TargetMention:
    """One target the model found: `text` is `TargetText.text[start:end]`, verbatim."""

    type: TargetType
    start: int
    end: int
    text: str
    score: float
    confident: bool          # the score is at or above its type's threshold
    rule: str | None = None  # the wording rule that added or changed it; None is the model's own
