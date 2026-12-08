"""Final verdicts (spec 0011.05): one record per label that counts, per field.

What is pinned: elsewhere than a reviewed label, a field stands only where the judges agree and neither
is `low`, per field; agreeing on `invented` leaves the kind empty; a missed item needs both judges, one
kind and no `low`; overlapping quotes are one item; a quote inside a claim is dropped and counted; a label
not reached is left out, and one given up on is kept with everything `unresolved`; on a reviewed label the
decision beats the blind verdict, and a judge's quote with no decision is not a missed claim; and the set's
human files are not the pilot's.
"""

from __future__ import annotations

import json

import pytest

from engine.repositories.dsld.labels import loader as label_loader
from engine.repositories.dsld.labels import paths as label_paths
from engine.repositories.dsld.labels import store as label_store
from engine.repositories.dsld.runs import loader as runs
from engine.repositories.dsld.runs import paths as run_paths
from engine.repositories.dsld.runs import store as run_store
from engine.repositories.dsld.runs.schema import STRATA, Adjudication, ClaimVerdict, HumanVerdict, MissedClaim
from engine.services.extraction_eval.final import final_verdicts
from engine.services.extraction_eval.profile import build_profile
from engine.services.extraction_eval.sample import build_evaluation_set, build_pilot
from engine.services.extraction_eval.schema import Quota

PASSAGE = "do not take if pregnant\nsupports healthy joints and eases stiffness\nkeep out of reach of children"
ROWS = [
    *({"dsld_id": i, "status": "ok", "purpose": [{"text": "supports healthy joints"}],
       "risk": [{"text": "do not take if pregnant"}]} for i in range(1, 9)),
    *({"dsld_id": i, "status": "ok", "purpose": [], "risk": []} for i in range(9, 13)),
]
QUOTAS = {s: Quota(0, 0, 0, 0) for s in STRATA}
QUOTAS[("both", "verbatim")] = Quota(2, 1, 6, 2)
QUOTAS[("neither", None)] = Quota(1, 0, 3, 1)


@pytest.fixture
def run(tmp_path, monkeypatch):
    """A profiled run over label set `tiny`, with its pilot and evaluation set drawn."""
    monkeypatch.setattr(label_paths, "LABELS_ROOT", tmp_path / "labels")
    monkeypatch.setattr(run_paths, "RUNS_ROOT", tmp_path / "runs")
    label_loader.reset()
    ids = [r["dsld_id"] for r in ROWS]
    sha = label_store.write_label_set(
        "tiny", [{"dsld_id": i, "name": f"label {i}", "passage": PASSAGE} for i in ids], {}
    )
    d = run_store.new_run("tiny", ids, {"label_set": "tiny", "passages_sha": sha, "config_hash": "abc"})
    run_paths.rows_path(d).write_text("".join(json.dumps(r) + "\n" for r in ROWS))
    build_profile(d)
    build_pilot(d, QUOTAS, 7)
    build_evaluation_set(d, QUOTAS, 7)
    yield d
    label_loader.reset()


@pytest.fixture
def label(run):
    """A label of the set with claims, as (case_id, dsld_id)."""
    c = next(c for c in runs.read_evaluation_set(run) if c.purpose)
    return c.label.case_id, c.label.dsld_id


def save_judge(run, label, judge, first=None, missed=(), **rest):
    """Store `judge`'s verdict on `label`: `first` over a correct purpose claim, the risk claim correct."""
    case_id, dsld_id = label
    run_store.save_judge_verdict(run, "evaluation_set", judge, {
        "case_id": case_id, "dsld_id": dsld_id, "prompt_sha": "abc", "model": "m", "effort": "medium",
        "call_tokens": [1, 1],
        "claims": [
            {"claim_id": f"claim:{dsld_id}:purpose:0", "faithful": "yes", "actual_kind": "purpose",
             "confidence": "high", "rule": "", "evidence": "", "reason": "", **(first or {})},
            {"claim_id": f"claim:{dsld_id}:risk:0", "faithful": "yes", "actual_kind": "risk",
             "confidence": "high", "rule": "", "evidence": "", "reason": ""},
        ],
        "missed": [{"quote": q, "kind": k, "rule": "def.purpose", "confidence": c} for q, k, c in missed],
        **rest,
    })


def save_human(run, label, faithful="yes", actual_kind="purpose", missed=()):
    """Store the human's blind verdict on `label` in the human set: their value on the purpose claim."""
    case_id, dsld_id = label
    run_store.save_human_verdict(run, HumanVerdict(
        case_id, dsld_id,
        [ClaimVerdict(f"claim:{dsld_id}:purpose:0", faithful, actual_kind, False, ""),
         ClaimVerdict(f"claim:{dsld_id}:risk:0", "yes", "risk", False, "")],
        [MissedClaim(q, k, False, "") for q, k in missed],
        "t0", "t1", 5,
    ), "evaluation_set")


def decide(run, label, kind, item, final):
    run_store.save_adjudication(
        run, Adjudication(label[0], label[1], kind, item, "x", final, "", "abc", "t2"), "evaluation_set"
    )


def final_of(run, label):
    return next(x for x in final_verdicts(run).labels if x.case_id == label[0])


# --- Other labels: claims ------------------------------------------------------


def test_a_field_stands_where_the_judges_agree(run, label):
    save_judge(run, label, "claude")
    save_judge(run, label, "codex")
    got = final_of(run, label)
    assert not got.reviewed
    assert [(x.kind, x.faithful, x.actual_kind, x.source) for x in got.claims] == [
        ("purpose", "yes", "purpose", "judges"), ("risk", "yes", "risk", "judges"),
    ]


def test_a_disagreement_opens_only_its_own_field(run, label):
    save_judge(run, label, "claude", {"actual_kind": "neither"})
    save_judge(run, label, "codex")
    x = final_of(run, label).claims[0]
    assert (x.faithful, x.actual_kind) == ("yes", "unresolved")

    save_judge(run, label, "claude", {"faithful": "meaning_changed"})
    x = final_of(run, label).claims[0]
    assert (x.faithful, x.actual_kind) == ("unresolved", "purpose")


def test_agreeing_on_a_low_verdict_is_unresolved(run, label):
    save_judge(run, label, "claude", {"confidence": "low"})
    save_judge(run, label, "codex")
    x = final_of(run, label).claims[0]
    assert (x.faithful, x.actual_kind) == ("unresolved", "unresolved")


def test_agreeing_on_invented_leaves_the_kind_empty(run, label):
    for judge in ("claude", "codex"):
        save_judge(run, label, judge, {"faithful": "invented", "actual_kind": None})
    x = final_of(run, label).claims[0]
    assert (x.faithful, x.actual_kind) == ("invented", None)


def test_invented_against_a_kind_opens_both_fields(run, label):
    save_judge(run, label, "claude", {"faithful": "invented", "actual_kind": None})
    save_judge(run, label, "codex")
    x = final_of(run, label).claims[0]
    assert (x.faithful, x.actual_kind) == ("unresolved", "unresolved")


# --- Other labels: missed ------------------------------------------------------


@pytest.mark.parametrize("claude, codex, kind, unresolved", [
    ([("eases stiffness", "purpose", "high")], [("eases stiffness", "purpose", "medium")], "purpose", False),
    ([("eases stiffness", "purpose", "high")], [], "purpose", True),
    ([("eases stiffness", "purpose", "high")], [("eases stiffness", "risk", "high")], None, True),
    ([("eases stiffness", "purpose", "low")], [("eases stiffness", "purpose", "high")], "purpose", True),
])
def test_a_missed_item_needs_both_judges_one_kind_and_no_low(run, label, claude, codex, kind, unresolved):
    save_judge(run, label, "claude", missed=claude)
    save_judge(run, label, "codex", missed=codex)
    [m] = final_of(run, label).missed
    assert (m.quote, m.kind, m.unresolved, m.source) == ("eases stiffness", kind, unresolved, "judges")


def test_overlapping_quotes_are_one_item(run, label):
    save_judge(run, label, "claude", missed=[("eases stiffness", "purpose", "high")])
    save_judge(run, label, "codex", missed=[("and eases stiffness", "purpose", "high")])
    [m] = final_of(run, label).missed
    assert (m.quote, m.unresolved) == ("and eases stiffness | eases stiffness", False)


def test_a_quote_inside_a_claim_is_dropped_and_counted(run, label):
    repeat = ("healthy joints", "purpose", "high")
    save_judge(run, label, "claude", missed=[repeat])
    save_judge(run, label, "codex", missed=[repeat, ("eases stiffness", "purpose", "high")])
    final = final_verdicts(run)
    assert final.repeats_dropped == 2
    assert [m.quote for m in final_of(run, label).missed] == ["eases stiffness"]


# --- Which labels count --------------------------------------------------------


def test_a_label_not_reached_is_left_out(run, label):
    assert final_verdicts(run).labels == []
    save_judge(run, label, "claude")
    assert final_verdicts(run).labels == []
    save_judge(run, label, "codex")
    assert [x.case_id for x in final_verdicts(run).labels] == [label[0]]


def test_one_failure_record_is_not_giving_up(run, label):
    save_judge(run, label, "claude")
    run_store.save_judge_failure(run, "evaluation_set", "codex", {"case_id": label[0]})
    assert final_verdicts(run).labels == []


def test_a_label_given_up_on_is_kept_with_everything_unresolved(run, label):
    save_judge(run, label, "claude", missed=[("eases stiffness", "purpose", "high")])
    for _ in range(2):
        run_store.save_judge_failure(run, "evaluation_set", "codex", {"case_id": label[0]})
    got = final_of(run, label)
    assert {(x.faithful, x.actual_kind) for x in got.claims} == {("unresolved", "unresolved")}
    assert [(m.kind, m.unresolved) for m in got.missed] == [("purpose", True)]


def test_a_label_both_judges_gave_up_on_is_kept(run, label):
    for judge in ("claude", "codex"):
        for _ in range(2):
            run_store.save_judge_failure(run, "evaluation_set", judge, {"case_id": label[0]})
    got = final_of(run, label)
    assert {x.faithful for x in got.claims} == {"unresolved"} and got.missed == []


# --- Reviewed labels -----------------------------------------------------------


def test_the_blind_verdict_stands_without_a_decision(run, label):
    save_human(run, label, "meaning_changed", "neither", missed=[("eases stiffness", "purpose")])
    got = final_of(run, label)
    assert got.reviewed
    x = got.claims[0]
    assert (x.faithful, x.actual_kind, x.source) == ("meaning_changed", "neither", "human")
    assert [(m.quote, m.kind, m.unresolved, m.source) for m in got.missed] == [
        ("eases stiffness", "purpose", False, "human"),
    ]


@pytest.mark.parametrize("decided, faithful, kind", [
    ("yes/risk", "yes", "risk"), ("meaning_changed/both", "meaning_changed", "both"), ("invented", "invented", None),
])
def test_a_decision_replaces_the_blind_verdict_on_a_claim(run, label, decided, faithful, kind):
    save_human(run, label)
    decide(run, label, "claim", f"claim:{label[1]}:purpose:0", decided)
    x = final_of(run, label).claims[0]
    assert (x.faithful, x.actual_kind) == (faithful, kind)


def test_a_judges_quote_with_no_decision_is_not_a_missed_claim(run, label):
    save_human(run, label)
    for judge in ("claude", "codex"):
        save_judge(run, label, judge, missed=[("eases stiffness", "purpose", "high")])
    assert final_of(run, label).missed == []


def test_a_decision_makes_or_removes_a_missed_claim(run, label):
    save_human(run, label, missed=[("keep out of reach of children", "risk")])
    decide(run, label, "missed", "keep out of reach of children", "none")
    decide(run, label, "missed", "and eases stiffness | eases stiffness", "purpose")
    assert [(m.quote, m.kind, m.source) for m in final_of(run, label).missed] == [
        ("and eases stiffness | eases stiffness", "purpose", "human"),
    ]


def test_a_decided_repeat_is_dropped_too(run, label):
    save_human(run, label)
    decide(run, label, "missed", "healthy joints", "purpose")
    decide(run, label, "missed", "eases stiffness | healthy joints", "purpose")
    assert [m.quote for m in final_of(run, label).missed] == ["eases stiffness"]


def test_the_pilots_human_file_is_not_the_human_sets(run, label):
    case_id, dsld_id = label
    run_store.save_human_verdict(run, HumanVerdict(case_id, dsld_id, [], [], "t0", "t1", 5))
    assert final_verdicts(run).labels == []
    assert run_paths.eva_path(run, run_paths.HUMAN_PILOT_NAME).exists()
    assert not run_paths.eva_path(run, run_paths.HUMAN_SET_NAME).exists()
