"""The evaluation's numbers (spec 0011.05): hand-computed, on verdicts made here.

What is pinned: each claim carries its label's weight; `best` and `worst` differ only over `unresolved`; a
missed item of no one kind counts against both kinds at `worst`; invented claims leave kind accuracy; a fixed
seed repeats; a stratum with no labels is shown, not skipped, and the overall rate says what it covers; the
recount redraws labels, not claims; agreement is on blind verdicts, not final ones; and coverage counts.
"""

from __future__ import annotations

import json
import math

import pytest

from engine.repositories.dsld.labels import loader as label_loader
from engine.repositories.dsld.labels import paths as label_paths
from engine.repositories.dsld.labels import store as label_store
from engine.repositories.dsld.runs import paths as run_paths
from engine.repositories.dsld.runs import store as run_store
from engine.repositories.dsld.runs import loader as runs
from engine.repositories.dsld.runs.schema import STRATA, ClaimVerdict, HumanVerdict
from engine.services.extraction_eval.metrics import coverage, judge_agreement, judge_rates, score
from engine.services.extraction_eval.profile import build_profile
from engine.services.extraction_eval.sample import build_evaluation_set, build_pilot
from engine.services.extraction_eval.schema import FinalClaim, FinalLabel, FinalMissed, FinalVerdicts, Quota

A, B, EMPTY = ("both", "verbatim"), ("both", "rare"), ("neither", None)
IN_RUN = {A: 100, B: 10, EMPTY: 40}
SEED = 20261020


def claim(i, faithful="yes", actual_kind="purpose", kind="purpose"):
    return FinalClaim(f"claim:1:{kind}:{i}", kind, faithful, actual_kind, "judges")


def label(n, stratum, claims=(), missed=(), reviewed=False):
    return FinalLabel(f"label:{n}", n, stratum, reviewed, list(claims), list(missed))


def row(rows, measure, kind="purpose", stratum=None, scope="large"):
    return next(r for r in rows if (r.scope, r.kind, r.stratum, r.measure) == (scope, kind, stratum, measure))


@pytest.fixture
def rows():
    """Stratum A (weight 100/2 = 50) and B (10/1 = 10), purpose claims only.

    Purpose, weighted: 4 claims × 50 + 2 × 10 = 220 in all.
      yes: 3 × 50 = 150; unresolved faithful: 1 × 10.
      kind accuracy leaves the invented one out: 210; right: 3 × 50 + 10 = 160.
      usable worst: 2 × 50 = 100; best adds the unresolved faithful of the right kind: 110.
      missed: known 10, unresolved 10.
    """
    return score(FinalVerdicts("evaluation_set", [
        label(1, A, [claim(0), claim(1)], reviewed=True),
        label(2, A, [claim(0, "yes", "risk"), claim(1, "meaning_changed", "purpose")]),
        label(3, B, [claim(0, "invented", None), claim(1, "unresolved", "purpose")],
              [FinalMissed("q", "purpose", False, "judges"), FinalMissed("r", "purpose", True, "judges")]),
    ], 0), IN_RUN, SEED, resamples=200)


@pytest.mark.parametrize("measure, best, worst", [
    ("faithfulness", 160 / 220, 150 / 220),
    ("kind_accuracy", 160 / 210, 160 / 210),
    ("usable", 110 / 220, 100 / 220),
    ("recall", 110 / 120, 100 / 120),
])
def test_weighted_rates_by_hand(rows, measure, best, worst):
    r = row(rows, measure)
    assert (r.best, r.worst) == (pytest.approx(best), pytest.approx(worst))
    assert (r.labels, r.claims) == (3, 6)


def test_a_stratum_row_is_that_strata_alone(rows):
    r = row(rows, "faithfulness", stratum=B)
    assert (r.best, r.worst) == (pytest.approx(1 / 2), pytest.approx(0))
    assert r.run_share == pytest.approx(10 / 150)


def test_a_stratum_with_no_labels_is_shown_and_the_overall_says_what_it_covers(rows):
    r = row(rows, "usable", stratum=EMPTY)
    assert math.isnan(r.best) and math.isnan(r.worst) and math.isnan(r.best_ci[0])
    assert (r.labels, r.claims, r.run_share) == (0, 0, 0)
    assert row(rows, "usable").run_share == pytest.approx(110 / 150)


def test_a_kind_with_no_claims_has_no_rate(rows):
    r = row(rows, "faithfulness", kind="risk")
    assert math.isnan(r.best) and r.claims == 0 and r.labels == 3


def test_the_human_scope_is_the_saved_labels_with_their_own_weights(rows):
    r = row(rows, "usable", scope="human_set")
    assert (r.best, r.worst, r.labels, r.claims) == (1, 1, 1, 2)
    assert r.run_share == pytest.approx(100 / 150)
    assert row(rows, "usable", stratum=B, scope="human_set").labels == 0


def test_unresolved_kind_widens_kind_accuracy_and_usable():
    rows = score(FinalVerdicts("evaluation_set", [label(1, A, [claim(0, "yes", "unresolved"), claim(1)])], 0),
                 IN_RUN, SEED, resamples=50)
    r = row(rows, "kind_accuracy")
    assert (r.best, r.worst) == (1, 0.5)
    r = row(rows, "usable")
    assert (r.best, r.worst) == (1, 0.5)


def test_a_missed_item_of_no_one_kind_counts_against_both_at_worst():
    rows = score(FinalVerdicts("evaluation_set", [
        label(1, A, [claim(0), claim(0, "yes", "risk", "risk")], [FinalMissed("q", None, True, "judges")]),
    ], 0), IN_RUN, SEED, resamples=50)
    for kind in ("purpose", "risk"):
        r = row(rows, "recall", kind=kind)
        assert (r.best, r.worst) == (1, 0.5)


def test_a_fixed_seed_repeats_and_another_differs():
    labels = [label(n, A, [claim(0, "yes" if n % 2 else "invented", "purpose" if n % 2 else None)]) for n in range(30)]
    final = FinalVerdicts("evaluation_set", labels, 0)
    first = row(score(final, IN_RUN, SEED, resamples=200), "faithfulness")
    assert first == row(score(final, IN_RUN, SEED, resamples=200), "faithfulness")
    assert first.best_ci != row(score(final, IN_RUN, SEED + 1, resamples=200), "faithfulness").best_ci


def test_all_right_has_no_width():
    r = row(score(FinalVerdicts("evaluation_set", [label(n, A, [claim(0)]) for n in range(10)], 0),
                  IN_RUN, SEED, resamples=200), "usable")
    assert r.best_ci == (1, 1) and r.worst_ci == (1, 1)


def test_the_recount_holds_on_a_small_set():
    """Half right over 40 labels: about 0.5 ± 1.96 × sqrt(.25 / 40) = 0.155."""
    labels = [label(n, A, [claim(0, "yes" if n % 2 else "meaning_changed")]) for n in range(40)]
    r = row(score(FinalVerdicts("evaluation_set", labels, 0), IN_RUN, SEED), "faithfulness")
    assert r.best == 0.5
    assert 0.31 < r.best_ci[0] < 0.39 and 0.61 < r.best_ci[1] < 0.69


def test_the_recount_redraws_labels_not_claims():
    """200 claims right or wrong by label are 20 labels of evidence: 0.5 ± 0.22, not ± 0.07."""
    labels = [label(n, A, [claim(i, "yes" if n % 2 else "meaning_changed") for i in range(10)]) for n in range(20)]
    r = row(score(FinalVerdicts("evaluation_set", labels, 0), IN_RUN, SEED), "faithfulness")
    assert r.best_ci[0] < 0.36 and r.best_ci[1] > 0.64


def test_a_stratum_not_in_the_run_raises():
    with pytest.raises(KeyError):
        score(FinalVerdicts("evaluation_set", [label(1, ("risk_only", "rare"))], 0), IN_RUN, SEED, resamples=10)


# --- Judge agreement -----------------------------------------------------------


def save_judge(d, judge, n, values):
    """Store `judge`'s verdict on label `n`: one (faithful, actual_kind, confidence) per purpose claim."""
    run_store.save_judge_verdict(d, "evaluation_set", judge, {
        "case_id": f"label:{n}", "dsld_id": n, "missed": [],
        "claims": [{"claim_id": f"claim:1:purpose:{i}", "faithful": f, "actual_kind": k, "confidence": c}
                   for i, (f, k, c) in enumerate(values)],
    })


def save_human(d, n, values):
    run_store.save_human_verdict(d, HumanVerdict(
        f"label:{n}", n, [ClaimVerdict(f"claim:1:purpose:{i}", f, k, False, "") for i, (f, k) in enumerate(values)],
        [], "t0", "t1", 5,
    ), "evaluation_set")


def agreement_row(rows, a, b, field, confidence=""):
    return next(r for r in rows if (r.a, r.b, r.field, r.confidence) == (a, b, field, confidence))


YES = ("yes", "purpose", "high")
WRONG_KIND = ("yes", "risk", "high")
CHANGED = ("meaning_changed", "purpose", "low")
INVENTED = ("invented", None, "high")


@pytest.fixture
def agreed(tmp_path):
    """Label 1 (A, weight 50) and 2 (A, 50) and 3 (B, weight 10); the human saved 1 and 3."""
    save_judge(tmp_path, "claude", 1, [YES, YES])
    save_judge(tmp_path, "codex", 1, [YES, WRONG_KIND])
    save_judge(tmp_path, "claude", 2, [CHANGED, INVENTED])
    save_judge(tmp_path, "codex", 2, [YES, INVENTED])
    save_judge(tmp_path, "claude", 3, [YES, YES])
    save_judge(tmp_path, "codex", 3, [YES, YES])
    save_human(tmp_path, 1, [("yes", "purpose"), ("yes", "purpose")])
    save_human(tmp_path, 3, [("yes", "risk"), ("yes", "purpose")])
    claims = [claim(0), claim(1)]
    # The final verdicts say something else, to show agreement does not read them.
    final = FinalVerdicts("evaluation_set", [
        label(1, A, [claim(0, "invented", None), claim(1, "invented", None)], reviewed=True),
        label(2, A, claims),
        label(3, B, [claim(0, "invented", None), claim(1, "invented", None)], reviewed=True),
    ], 0)
    return judge_agreement(tmp_path, final, IN_RUN, SEED, resamples=200)


def test_the_judges_against_each_other_weighted(agreed):
    """Weights 50, 50, 10. Faithful: 2 + 1 of 2 + 2, so (100 + 50 + 20) / (100 + 100 + 20)."""
    r = agreement_row(agreed, "claude", "codex", "faithful")
    assert r.rate == pytest.approx(170 / 220) and r.cases == 6
    # Kind: label 1 has one match; label 2 has two (two invented agree); label 3 has two.
    assert agreement_row(agreed, "claude", "codex", "actual_kind").rate == pytest.approx(170 / 220)
    # Both: 1, 1 and 2.
    assert agreement_row(agreed, "claude", "codex", "both").rate == pytest.approx(120 / 220)


def test_a_judge_against_the_human_is_on_saved_labels_only(agreed):
    """Label 1: both match; label 3 (weight 10/1): one of two. Weights from the saved: A 100/1."""
    r = agreement_row(agreed, "claude", "human", "both")
    assert r.rate == pytest.approx((200 + 10) / (200 + 20)) and r.cases == 4


def test_agreeing_judges_against_the_human(agreed):
    """Both fields: the judges agree on one claim of label 1 and both of label 3; the human matches 1 + 1."""
    r = agreement_row(agreed, "judges", "human", "both")
    assert r.rate == pytest.approx((100 + 10) / (100 + 20)) and r.cases == 3


def test_the_confidence_check_compares_each_level(agreed):
    assert agreement_row(agreed, "claude", "human", "both", "high").cases == 4
    low = agreement_row(agreed, "claude", "human", "both", "low")
    assert low.cases == 0 and math.isnan(low.rate) and math.isnan(low.ci[0])


def test_no_human_verdict_yet_leaves_the_rows_empty(tmp_path):
    save_judge(tmp_path, "claude", 1, [YES])
    save_judge(tmp_path, "codex", 1, [YES])
    rows = judge_agreement(tmp_path, FinalVerdicts("evaluation_set", [label(1, A, [claim(0)])], 0), IN_RUN, SEED, resamples=10)
    assert agreement_row(rows, "claude", "codex", "both").rate == 1
    for a in ("claude", "codex", "judges"):
        r = agreement_row(rows, a, "human", "both")
        assert r.cases == 0 and math.isnan(r.rate)


# --- Coverage ------------------------------------------------------------------

PASSAGE = "do not take if pregnant\nsupports healthy joints and eases stiffness"
ROWS = [
    *({"dsld_id": i, "status": "ok", "purpose": [{"text": "supports healthy joints"}],
       "risk": [{"text": "do not take if pregnant"}]} for i in range(1, 9)),
    *({"dsld_id": i, "status": "ok", "purpose": [], "risk": []} for i in range(9, 13)),
]
QUOTAS = {s: Quota(0, 0, 0, 0) for s in STRATA}
QUOTAS[A] = Quota(2, 1, 6, 2)
QUOTAS[EMPTY] = Quota(1, 0, 3, 1)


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


def test_coverage_counts_what_has_been_done(run):
    with_claims = [c.label for c in runs.read_evaluation_set(run) if c.purpose]
    first, second, gone = with_claims[0], with_claims[1], with_claims[2]

    def verdict(x, tokens, missed=()):
        return {"case_id": x.case_id, "dsld_id": x.dsld_id, "call_tokens": tokens, "prompt_sha": "abc",
                "missed": [{"quote": q, "kind": "purpose", "rule": "", "confidence": "high"} for q in missed],
                "claims": [
                    {"claim_id": f"claim:{x.dsld_id}:{k}:0", "faithful": "yes", "actual_kind": k, "confidence": "high",
                     "rule": "", "evidence": "", "reason": ""} for k in ("purpose", "risk")]}

    run_store.save_judge_verdict(run, "evaluation_set", "claude", verdict(first, [10, 1], ["healthy joints", "eases stiffness"]))
    run_store.save_judge_verdict(run, "evaluation_set", "codex", verdict(first, [20, 2]))
    run_store.save_judge_verdict(run, "evaluation_set", "claude", verdict(second, [30, 3]))
    run_store.save_judge_verdict(run, "evaluation_set", "claude", verdict(gone, [40, 4]))
    for _ in range(2):
        run_store.save_judge_failure(run, "evaluation_set", "codex", {"case_id": gone.case_id})
    run_store.save_human_verdict(run, HumanVerdict(
        first.case_id, first.dsld_id,
        [ClaimVerdict(f"claim:{first.dsld_id}:{k}:0", "yes", k, False, "") for k in ("purpose", "risk")],
        [], "t0", "t1", 5,
    ), "evaluation_set")

    got = coverage(run)
    by = {s.stratum: s for s in got.strata}
    assert (by[A].quota, by[A].human_quota) == (6, 2)
    assert (by[EMPTY].quota, by[EMPTY].human_quota, by[EMPTY].counted) == (3, 1, 0)
    assert by[A].verdicts == {"claude": 3, "codex": 1}
    assert by[A].counted == 2 and by[A].given_up == 1 and by[A].human_saved == 1
    assert got.tokens == {"claude": (80, 8), "codex": (20, 2)}
    assert got.failure_records == {"claude": 0, "codex": 2}
    assert got.repeats_dropped == 1
    # "eases stiffness" is the reveal's one item; the repeat is not shown on the human set.
    assert (got.reveal_shown, got.reveal_decided) == (1, 0)


# --- Each judge alone ----------------------------------------------------------


@pytest.fixture
def judged_run(run):
    """Claude on three labels of A, each with one purpose and one risk claim; Codex on one of them."""
    with_claims = [c.label for c in runs.read_evaluation_set(run) if c.purpose][:3]

    def verdict(x, purpose, risk=("yes", "risk"), missed=()):
        return {"case_id": x.case_id, "dsld_id": x.dsld_id,
                "missed": [{"quote": q, "kind": k, "rule": "", "confidence": "high"} for q, k in missed],
                "claims": [
                    {"claim_id": f"claim:{x.dsld_id}:purpose:0", "faithful": purpose[0], "actual_kind": purpose[1], "confidence": "high"},
                    {"claim_id": f"claim:{x.dsld_id}:risk:0", "faithful": risk[0], "actual_kind": risk[1], "confidence": "high"},
                ]}

    first, second, third = with_claims
    # Purpose: right, with one missed and one repeat that does not count.
    run_store.save_judge_verdict(run, "evaluation_set", "claude", verdict(
        first, ("yes", "purpose"), missed=[("eases stiffness", "purpose"), ("healthy joints", "purpose")]))
    # Purpose: not a claim. Risk: the wrong kind.
    run_store.save_judge_verdict(run, "evaluation_set", "claude", verdict(second, ("yes", "neither"), ("yes", "purpose")))
    # Purpose: invented. Risk: meaning changed, and `both`.
    run_store.save_judge_verdict(run, "evaluation_set", "claude", verdict(third, ("invented", None), ("meaning_changed", "both")))
    run_store.save_judge_verdict(run, "evaluation_set", "codex", verdict(first, ("meaning_changed", "purpose")))
    return run


def rate(rows, judge, kind, measure, stratum=None):
    return next(r for r in rows if (r.judge, r.kind, r.measure, r.stratum) == (judge, kind, measure, stratum))


@pytest.mark.parametrize("kind, measure, hits, cases", [
    ("purpose", "precision", 1, 3),
    ("purpose", "recall", 1, 2),
    ("purpose", "false_discovery_rate", 2, 3),
    ("purpose", "false_negative_rate", 1, 2),
    ("purpose", "faithfulness", 2, 3),
    ("purpose", "kind_accuracy", 1, 2),
    ("purpose", "invented", 1, 3),
    ("purpose", "neither", 1, 2),
    ("risk", "precision", 1, 3),
    ("risk", "meaning_changed", 1, 3),
    ("risk", "wrong_kind", 1, 3),
    ("risk", "both", 1, 3),
    # A label's cell: the first has a right purpose, the others have purposes that are not right.
    ("purpose", "label_precision", 1, 3),
    ("purpose", "label_recall", 1, 1),
])
def test_one_judge_alone_by_hand(judged_run, kind, measure, hits, cases):
    r = rate(judge_rates(judged_run, IN_RUN, SEED, resamples=50), "claude", kind, measure, A)
    assert (r.hits, r.cases) == (hits, cases)
    assert r.rate == pytest.approx(hits / cases)
    assert r.labels == 3


def test_each_judge_counts_on_its_own_verdicts_only(judged_run):
    rows = judge_rates(judged_run, IN_RUN, SEED, resamples=50)
    codex = rate(rows, "codex", "purpose", "precision", A)
    assert (codex.hits, codex.cases, codex.labels) == (0, 1, 1)
    assert rate(rows, "codex", "risk", "precision", A).rate == 1


def test_a_label_with_no_claim_and_a_missed_one_is_a_false_negative(tmp_path, monkeypatch, run):
    x = next(c.label for c in runs.read_evaluation_set(run) if not c.purpose)
    run_store.save_judge_verdict(run, "evaluation_set", "claude", {
        "case_id": x.case_id, "dsld_id": x.dsld_id, "claims": [],
        "missed": [{"quote": "eases stiffness", "kind": "purpose", "rule": "", "confidence": "high"}],
    })
    rows = judge_rates(run, IN_RUN, SEED, resamples=50)
    assert rate(rows, "claude", "purpose", "label_false_negative_rate", EMPTY).rate == 1
    assert math.isnan(rate(rows, "claude", "purpose", "label_precision", EMPTY).rate)
    assert rate(rows, "claude", "risk", "label_false_positive_rate", EMPTY).rate == 0


def test_the_overall_rate_weighs_the_strata_and_a_stratum_with_no_labels_is_shown(judged_run):
    """Only A has verdicts, so the overall rate is A's, and it covers A's share of the run."""
    rows = judge_rates(judged_run, IN_RUN, SEED, resamples=50)
    overall = rate(rows, "claude", "purpose", "precision")
    assert overall.rate == pytest.approx(1 / 3)
    assert overall.run_share == pytest.approx(100 / 150)
    empty = rate(rows, "claude", "purpose", "precision", B)
    assert math.isnan(empty.rate) and (empty.labels, empty.run_share) == (0, 0)
