"""The rules an attribution check answer must follow (spec 0014).

The question is read from the prompt's user turn, which starts `Question 1` or `Question 2`.
"""

from __future__ import annotations

from engine.models.base_model import Check, Generation, Prompt
from engine.repositories.prompts.attribution_check.parse import parse

_EXPECTED = {"Question 1": ("main", {"yes", "no", "unsure"}),
             "Question 2": ("about", {"ingredient", "other", "unsure"})}


def _closed(prompt: Prompt, generation: Generation) -> bool:
    return parse(generation.text) is not None


def _right_question(prompt: Prompt, generation: Generation) -> bool:
    out = parse(generation.text)
    if out is None:
        return True  # `closed` names that failure
    key, answers = _EXPECTED[prompt.user.split("\n", 1)[0].strip()]
    return out["question"] == key and out["answer"] in answers


CHECKS = (
    Check(
        name="closed",
        passes=_closed,
        message="Answer with one line only: `main: yes`, `main: no` or `main: unsure` for question 1, "
                "`about: ingredient`, `about: other` or `about: unsure` for question 2.",
    ),
    Check(
        name="right_question",
        passes=_right_question,
        message="Answer the question asked: question 1 takes `main: yes`, `main: no` or `main: unsure`; "
                "question 2 takes `about: ingredient`, `about: other` or `about: unsure`.",
    ),
)
