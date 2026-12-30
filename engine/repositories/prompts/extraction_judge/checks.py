"""The rules a judge's answer must follow, one rule per check (spec 0011.03, 0011.05).

Moved from notebook 16, which tested them on the pilot. Each passes when an earlier one already
fails, so a failure names only what is wrong.

`checks_for` closes them over `case_of`, because they judge the answer against the label: the
prompt's user turn -> its label, anything with `case_id`, `passage` and `claims` of `claim_id`,
`kind` and `text`. It is passed in because a repository cannot import a service's `SheetCase`.
"""

from __future__ import annotations

from typing import get_args

from engine.models.base_model import Check, Prompt
from engine.repositories.dsld.runs.schema import ActualKind, Faithful, Kind
from engine.repositories.prompts.extraction_judge.parse import parse

CONFIDENCE = ("high", "medium", "low")


def checks_for(case_of: dict) -> tuple[Check, ...]:
    """The eight checks, for prompts whose user turns are the keys of `case_of`."""

    def judged_labels(prompt: Prompt, generation) -> list[tuple]:
        """Each of the prompt's labels with its verdict, for the labels the answer gives exactly once."""
        out = parse(generation.text)
        if out is None:
            return []
        given = [v.get("case_id") for v in out["labels"]]
        return [(c, out["labels"][given.index(c.case_id)])
                for c in [case_of[prompt.user]] if given.count(c.case_id) == 1]

    def is_json(prompt, generation):
        return parse(generation.text) is not None

    def labels_once(prompt, generation):
        out = parse(generation.text)
        return out is None or (sorted(str(v.get("case_id")) for v in out["labels"])
                               == sorted(c.case_id for c in [case_of[prompt.user]]))

    def claims_once(prompt, generation):
        return all(sorted(str(x.get("claim_id")) for x in v["claims"]) == sorted(x.claim_id for x in c.claims)
                   for c, v in judged_labels(prompt, generation))

    def fields_closed(prompt, generation):
        for _, v in judged_labels(prompt, generation):
            for x in v["claims"]:
                if (x.get("faithful") not in get_args(Faithful)
                        or x.get("confidence") not in CONFIDENCE
                        or not all(isinstance(x.get(f), str) for f in ("rule", "evidence", "reason"))):
                    return False
                if x["faithful"] == "invented":
                    if x.get("actual_kind") is not None:
                        return False
                elif x.get("actual_kind") not in get_args(ActualKind):
                    return False
            for m in v["missed"]:
                if (not isinstance(m.get("quote"), str) or m.get("kind") not in get_args(Kind)
                        or not isinstance(m.get("rule"), str) or m.get("confidence") not in CONFIDENCE):
                    return False
        return True

    def note_given(prompt, generation):
        for c, v in judged_labels(prompt, generation):
            kinds = {x.claim_id: x.kind for x in c.claims}
            for x in v["claims"]:
                correct = x.get("faithful") == "yes" and x.get("actual_kind") == kinds.get(x.get("claim_id"))
                if not correct and not (str(x.get("rule", "")).strip() and str(x.get("reason", "")).strip()):
                    return False
        return True

    def evidence_in_passage(prompt, generation):
        return all(not (isinstance(e := x.get("evidence"), str) and e.strip()) or e in c.passage
                   for c, v in judged_labels(prompt, generation) for x in v["claims"])

    def missed_in_passage(prompt, generation):
        return all(not isinstance(q := m.get("quote"), str) or (q.strip() and q in c.passage)
                   for c, v in judged_labels(prompt, generation) for m in v["missed"])

    def missed_not_claimed(prompt, generation):
        """No missed quote sits on a claim: compared by place on the label, not by text.

        A label can repeat a phrase on another line, and a short quote can match a claim's words by
        chance, so a quote fails only when every place it appears overlaps a place a claim was taken
        from. A stitched claim, not on the label as one piece, has no place and covers nothing.
        """
        for c, v in judged_labels(prompt, generation):
            # Every place each claim's text appears on the label, as (start, end).
            claimed = []
            for x in c.claims:
                i = c.passage.find(x.text) if x.text else -1
                while i != -1:
                    claimed.append((i, i + len(x.text)))
                    i = c.passage.find(x.text, i + 1)
            for m in v["missed"]:
                q = m.get("quote")
                if not (isinstance(q, str) and q.strip()):
                    continue
                # Every place the quote appears; one not in the passage is missed_in_passage's to fail.
                places = []
                i = c.passage.find(q)
                while i != -1:
                    places.append((i, i + len(q)))
                    i = c.passage.find(q, i + 1)
                if places and all(any(s < ce and cs < e for cs, ce in claimed) for s, e in places):
                    return False
        return True

    return (
        Check("is_json", is_json,
              'Answer with one JSON object {"labels": [...]} and nothing else; each label has "case_id", '
              'a "claims" list and a "missed" list of objects.'),
        Check("labels_once", labels_once,
              'Give exactly one entry per label given, with its case_id exactly as given, prefix included, e.g. "label:62375".'),
        Check("claims_once", claims_once, "Give every claim of a label exactly once, with its claim_id as given, and no other."),
        Check("fields_closed", fields_closed,
              'Fill every field with one of its values: faithful "yes"/"invented"/"meaning_changed"; actual_kind '
              '"purpose"/"risk"/"neither"/"both", null exactly when invented; confidence '
              '"high"/"medium"/"low"; rule, evidence, reason and quote as strings; missed kind "purpose"/"risk".'),
        Check("note_given", note_given,
              "Give rule and reason for every claim that is not faithful yes and of the kind it was extracted as."),
        Check("evidence_in_passage", evidence_in_passage,
              "Copy evidence from the label's own text exactly, character for character, as one continuous piece of "
              "one line: for a stitched claim, the line it comes from, never the claim reworded. Or leave it empty."),
        Check("missed_in_passage", missed_in_passage,
              "Copy every missed quote from the label's own text exactly, character for character, as one continuous "
              "piece of one line. Never reword a quote to split it: where a split needs words the label does not "
              "repeat, quote the whole piece once."),
        Check("missed_not_claimed", missed_not_claimed,
              "Do not list as missed a quote that overlaps an extracted claim: a second claim inside a claim is "
              "part of that claim, and a claim already extracted is not missed."),
    )
