"""Finding what each claim text is about: `find_targets`, then `apply_target_rules` (spec 0015)."""

from __future__ import annotations

import re
from dataclasses import replace
from typing import Mapping, Sequence

from engine.controllers.gliner_controller import GlinerController
from engine.models.base_model import ProgressFn
from engine.repositories.prompts.loader import load_gliner_labels
from engine.services.claim_targets.schema import TargetMention, TargetText, TargetType

# Every mention the model scores at least this is returned; those below their type's threshold as not `confident`.
FLOOR = 0.05

# The wording rules (spec 0015, "Wording rules"), for purpose texts only.
_ADDED = (                                              # rule, type, wording to mark
    ("good_health", "F", re.compile(r"\bgood\s+health\b", re.I)),
    ("free_radical_damage", "C", re.compile(
        r"\bfree[- ]radicals?\s+damage\b|\bdamage\s+(?:caused\s+)?(?:by|from)\s+free[- ]radicals\b", re.I)),
)
_AGING = re.compile(r"(?:\w+ )?age?ing(?: process)?", re.I)
_HEALTHY_BEFORE = re.compile(r"\bhealthy\s+$", re.I)
_ACID = re.compile(
    r"(?:(?:excess|excessive|existing|stomach|gastric|muscle|intracellular) )*"
    r"(?:acidity|lactic acid|lactate|(?:stomach|gastric|muscle) acid)(?: levels| build ?up| in (?:the )?muscles?)?", re.I)
# A verb that fights what follows it, with at most two words between.
_FOUGHT_BEFORE = re.compile(
    r"\b(?:fight|combat|battle|reduc|lower|decreas|prevent|delay|slow|counter|against|neutrali[sz]|buffer|inhibit|"
    r"minimi[sz]|eliminat|relie[fv])\w*\s+(?:(?!healthy|normal|and\b|or\b)\w+\s+){0,2}$", re.I)
# "Without reducing", "does not affect or reduce"; "not only reduces" still fights.
_NEGATED_BEFORE = re.compile(r"\b(?:without|not(?!\s+only\b))\s+(?:\w+\s+){0,6}$", re.I)


def find_targets(
    texts: Sequence[TargetText],
    controller: GlinerController,
    thresholds: Mapping[TargetType, float],
    on_progress: ProgressFn | None = None,
) -> list[list[TargetMention]]:
    """The targets of each text, in input order and by position. Saves nothing.

    The caller passes each distinct (source, section, text) once and joins the result back to its claims.
    A substance found in a purpose text is dropped: there it is the product or its ingredient.
    `apply_target_rules` has the last word.
    """
    types = {wording: type_ for type_, wording in load_gliner_labels("claim_targets").items()}
    spans = controller.run([t.text for t in texts], list(types), FLOOR, on_progress)
    mentions = [
        [
            TargetMention(types[s.label], s.start, s.end, t.text[s.start:s.end], s.score, s.score >= thresholds[types[s.label]])
            for s in found
            if types[s.label] != "S" or t.section == "risk"
        ]
        for t, found in zip(texts, spans, strict=True)
    ]
    return apply_target_rules(texts, mentions)


def apply_target_rules(
    texts: Sequence[TargetText], mentions: Sequence[Sequence[TargetMention]]
) -> list[list[TargetMention]]:
    """The mentions with the wording rules applied; needs no model, so it also runs on saved mentions.

    Purpose texts only. Every mention a rule adds or changes names it in `rule`; all others come back as they were.
    Running it twice gives the same as once.
    """
    out = []
    for t, found in zip(texts, mentions, strict=True):
        if t.section != "purpose":
            out.append(list(found))
            continue
        kept = []
        for m in found:
            before = t.text[:m.start]
            healthy = _HEALTHY_BEFORE.search(before)
            # "healthy aging" is kept whole: "supports aging" says something else.
            if m.confident and m.type == "F" and healthy and _AGING.fullmatch(m.text):
                m = replace(m, start=healthy.start(), text=t.text[healthy.start():m.end], rule="healthy_aging")
            # Acidity or aging that the claim fights is a condition.
            elif (m.confident and m.type == "F" and _FOUGHT_BEFORE.search(before) and not _NEGATED_BEFORE.search(before)
                  and not m.text.lower().startswith("healthy")
                  and (_ACID.fullmatch(m.text) or (_AGING.fullmatch(m.text) and not m.text.lower().startswith("anti")))):
                m = replace(m, type="C", rule="fought")
            kept.append(m)
        # Fixed wordings the model was taught to leave out, unless a confident mention is there already.
        for rule, type_, wording in _ADDED:
            for hit in wording.finditer(t.text):
                if any(m.confident and m.start < hit.end() and hit.start() < m.end for m in kept):
                    continue
                kept = [m for m in kept if (m.type, m.start, m.end) != (type_, *hit.span())]
                kept.append(TargetMention(type_, *hit.span(), hit.group(), 1.0, True, rule))
        out.append(sorted(kept, key=lambda m: m.start))
    return out
