"""The rule an attribution check answer must follow (spec 0014)."""

from __future__ import annotations

from engine.models.base_model import Check, Generation, Prompt
from engine.repositories.prompts.attribution_check.parse import parse


def _closed(prompt: Prompt, generation: Generation) -> bool:
    return parse(generation.text) is not None


CHECKS = (
    Check(
        name="closed",
        passes=_closed,
        message="Answer with one line only: `answer: yes`, `answer: no` or `answer: unsure`.",
    ),
)
