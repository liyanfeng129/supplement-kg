"""The rules a judge's batch answer must follow (spec 0014).

`checks_for` closes them over `case_of`: the prompt's user turn -> the case ids in it, each
mapped to its question ("1" or "2").
"""

from __future__ import annotations

from engine.models.base_model import Check, Prompt
from engine.repositories.prompts.attribution_check_judge.parse import parse

_ANSWERS = {"1": {"yes", "no", "unsure"}, "2": {"ingredient", "other", "unsure"}}


def checks_for(case_of: dict) -> tuple[Check, ...]:
    """Three checks, for prompts whose user turns are the keys of `case_of`."""

    def lines(prompt: Prompt, generation) -> bool:
        return parse(generation.text) is not None

    def cases_once(prompt: Prompt, generation) -> bool:
        out = parse(generation.text)
        return out is None or sorted(a["case_id"] for a in out["answers"]) == sorted(case_of[prompt.user])

    def answers_closed(prompt: Prompt, generation) -> bool:
        out = parse(generation.text)
        wanted = case_of[prompt.user]
        return out is None or all(a["answer"] in _ANSWERS[wanted[a["case_id"]]]
                                  for a in out["answers"] if a["case_id"] in wanted)

    return (
        Check("lines", lines, "Answer with one line per case, `<case id> | <answer> | <reason>`, and nothing else."),
        Check("cases_once", cases_once, "Answer every case in the batch exactly once, using its case id as given."),
        Check("answers_closed", answers_closed,
              "Question 1 takes yes, no or unsure; question 2 takes ingredient, other or unsure."),
    )
