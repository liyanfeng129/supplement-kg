"""The evaluation's numbers: each judge's rates, the four measures, judge agreement and coverage (spec 0011.05).

**Each judge alone is the large set's result.** `judge_rates` rates Qwen on one
judge's verdicts at a time: that judge answers every claim, so each rate is one
number. What a judge counts as missed is only what that judge listed, so its recall
can miss what only the other found.

**Weights.** Each label counts for `w_s = N_s / m_s`: its stratum's size in the
run over the labels of that stratum counted. Each claim carries its label's
weight, and a rate is `Σ w × hits / Σ w × cases`, per kind.

**`unresolved` in `score` is a range, not a guess.** On a reviewed label nothing is
unresolved, so on the `human_set` scope `best` and `worst` are one number. `best` counts an unresolved field as
right and an unresolved missed item as not missed; `worst` the opposite. A
missed item the judges give different kinds counts against both kinds at `worst`,
since either could be right.

**Error bars: a recount, not Wilson.** Claims of one label are right or wrong
together, and the weights run from about 1 to 394, so independence does not hold.
Within each stratum, draw `m_s` of its counted labels with replacement, recompute,
and take the 2.5th and 97.5th percentiles. It reads stored verdicts only.

**A stratum with no counted labels is shown, never skipped:** its row has `nan`
rates and no labels, and `run_share` states what the overall rate covers.

**Agreement is on blind verdicts only,** never final ones. An `invented` verdict
has no kind, so two of them agree on `actual_kind`, and one against a kind does not.

**`coverage` is only counts,** except that `reveal_shown` follows how often the human
and the judges differ on the labels saved: a frontend keeps it for after the review.
"""

from __future__ import annotations

from pathlib import Path
from typing import get_args

import numpy as np

from engine.repositories.dsld.runs import loader as runs_loader
from engine.repositories.dsld.runs.schema import EvalSet, Kind, Stratum
from engine.repositories.prompts.extraction_judge.checks import CONFIDENCE
from engine.services.extraction_eval.final import final_verdicts
from engine.services.extraction_eval.judge import GIVE_UP_AFTER, JUDGES, judge_cases
from engine.services.extraction_eval.reveal import reveal_labels
from engine.services.extraction_eval.schema import (
    AgreementRow,
    Coverage,
    FinalVerdicts,
    JudgeRate,
    ScoreRow,
    StratumCoverage,
)

# What is counted per label and kind, as columns.
YES, FAITHFUL_OPEN, ALL, RIGHT, KIND_OPEN, COUNTED, USABLE_BEST, USABLE_WORST, KNOWN, MISSED_OPEN = range(10)

# Each measure's end as (columns summed above the line, columns summed below it).
RATES = {
    "faithfulness": {"best": ((YES, FAITHFUL_OPEN), (ALL,)), "worst": ((YES,), (ALL,))},
    "kind_accuracy": {"best": ((RIGHT, KIND_OPEN), (COUNTED,)), "worst": ((RIGHT,), (COUNTED,))},
    "usable": {"best": ((USABLE_BEST,), (ALL,)), "worst": ((USABLE_WORST,), (ALL,))},
    "recall": {
        "best": ((USABLE_BEST,), (USABLE_BEST, KNOWN)),
        "worst": ((USABLE_WORST,), (USABLE_WORST, KNOWN, MISSED_OPEN)),
    },
}

# What `judge_rates` counts per label, kind and judge, as columns. Claims, then labels.
(TP, FP, FN, FAITHFUL_ONLY, NOT_INVENTED, RIGHT_KIND, INVENTED, CHANGED, WRONG_KIND, NEITHER, BOTH,
 LABEL_TP, LABEL_FP, LABEL_FN, LABEL_TN) = range(15)

# Each rate as (columns summed above the line, columns summed below it).
JUDGE_RATES = {
    "precision": ((TP,), (TP, FP)),
    "recall": ((TP,), (TP, FN)),
    "false_discovery_rate": ((FP,), (TP, FP)),
    "false_negative_rate": ((FN,), (TP, FN)),
    "faithfulness": ((FAITHFUL_ONLY,), (TP, FP)),
    "kind_accuracy": ((RIGHT_KIND,), (NOT_INVENTED,)),
    "invented": ((INVENTED,), (TP, FP)),
    "meaning_changed": ((CHANGED,), (TP, FP)),
    "wrong_kind": ((WRONG_KIND,), (NOT_INVENTED,)),
    "neither": ((NEITHER,), (NOT_INVENTED,)),
    "both": ((BOTH,), (NOT_INVENTED,)),
    "label_precision": ((LABEL_TP,), (LABEL_TP, LABEL_FP)),
    "label_recall": ((LABEL_TP,), (LABEL_TP, LABEL_FN)),
    "label_false_positive_rate": ((LABEL_FP,), (LABEL_FP, LABEL_TN)),
    "label_false_negative_rate": ((LABEL_FN,), (LABEL_FN, LABEL_TP)),
}


def judge_rates(
    run_dir: str | Path,
    in_run: dict[Stratum, int],
    seed: int,
    eval_set: EvalSet = "evaluation_set",
    resamples: int = 2000,
) -> list[JudgeRate]:
    """Every rate of `JUDGE_RATES` on each judge's verdicts alone, per kind: overall, then each stratum of `in_run`.

    A claim is a true positive when the judge says it is faithful and of its kind,
    otherwise a false positive. A false negative is a missed quote of the kind, unless
    it sits inside one of the label's claims. A label states a kind when it has a true
    positive or a false negative of that kind, and it was extracted when it has any
    claim of that kind. A judge counts on the labels it has a verdict on. Reads stored
    verdicts only.
    """
    sampled = runs_loader.read_pilot(run_dir) if eval_set == "pilot" else runs_loader.read_evaluation_set(run_dir)
    run_size = sum(in_run.values())
    rows = []
    for judge in JUDGES:
        verdicts = runs_loader.read_judge_verdicts(run_dir, eval_set, judge)
        by_stratum = {s: [] for s in in_run}
        for c in sampled:
            if c.label.case_id in verdicts:
                by_stratum[c.label.stratum].append(c)

        # One recount per judge: how many times each label is drawn, the same for every rate.
        rng = np.random.default_rng(seed)
        draws = {
            s: rng.multinomial(len(cs), [1 / len(cs)] * len(cs), size=resamples)
            for s, cs in by_stratum.items() if cs
        }

        for kind in get_args(Kind):
            # The counts of each label, one table per stratum, and their sums as found and as redrawn.
            found, redrawn = {}, {}
            for s, cs in by_stratum.items():
                if not cs:
                    continue
                table = np.zeros((len(cs), 15))
                for i, c in enumerate(cs):
                    r = verdicts[c.label.case_id]
                    texts = [x.text for x in (*c.purpose, *c.risk)]
                    mine = [y for y in r["claims"] if y["claim_id"].split(":")[2] == kind]
                    for y in mine:
                        usable = y["faithful"] == "yes" and y["actual_kind"] == kind
                        table[i, TP if usable else FP] += 1
                        table[i, FAITHFUL_ONLY] += y["faithful"] == "yes"
                        table[i, INVENTED] += y["faithful"] == "invented"
                        table[i, CHANGED] += y["faithful"] == "meaning_changed"
                        if y["faithful"] != "invented":
                            table[i, NOT_INVENTED] += 1
                            table[i, RIGHT_KIND] += y["actual_kind"] == kind
                            table[i, NEITHER] += y["actual_kind"] == "neither"
                            table[i, BOTH] += y["actual_kind"] == "both"
                            table[i, WRONG_KIND] += y["actual_kind"] in get_args(Kind) and y["actual_kind"] != kind
                    table[i, FN] = sum(
                        m["kind"] == kind and not any(m["quote"] in t for t in texts) for m in r["missed"]
                    )

                    # The label's cell for this kind.
                    states = table[i, TP] > 0 or table[i, FN] > 0
                    if mine:
                        table[i, LABEL_TP if states else LABEL_FP] = 1
                    else:
                        table[i, LABEL_FN if states else LABEL_TN] = 1
                found[s] = table
                redrawn[s] = draws[s] @ table

            # One row per rate, overall and per stratum; the overall row weighs the strata.
            for stratum in (None, *in_run):
                strata = list(found) if stratum is None else [s for s in (stratum,) if s in found]
                weights = {s: in_run[s] / len(by_stratum[s]) for s in strata}
                total = sum((weights[s] * found[s].sum(axis=0) for s in strata), np.zeros(15))
                counts = sum((found[s].sum(axis=0) for s in strata), np.zeros(15))
                recount = sum((weights[s] * redrawn[s] for s in strata), np.zeros((resamples, 15)))
                for measure, (above, below) in JUDGE_RATES.items():
                    down = total[list(below)].sum()
                    downs = recount[:, list(below)].sum(axis=1)
                    some = downs > 0
                    rows.append(JudgeRate(
                        judge, kind, stratum, measure,
                        float(total[list(above)].sum() / down) if down > 0 else float("nan"),
                        tuple(float(p) for p in np.percentile(
                            recount[some][:, list(above)].sum(axis=1) / downs[some], [2.5, 97.5]))
                        if some.any() else (float("nan"), float("nan")),
                        int(counts[list(above)].sum()),
                        int(counts[list(below)].sum()),
                        sum(len(by_stratum[s]) for s in strata),
                        sum(in_run[s] for s in strata) / run_size,
                    ))
    return rows


def score(
    final: FinalVerdicts, in_run: dict[Stratum, int], seed: int, resamples: int = 2000
) -> list[ScoreRow]:
    """The four measures per scope and kind: overall, then each stratum of `in_run`, in its order.

    `in_run` is each stratum's size in the run. Raises `KeyError` on a label of a
    stratum not in it, rather than leave the label out.
    """
    rng = np.random.default_rng(seed)
    run_size = sum(in_run.values())
    rows = []
    for scope, labels in (("large", final.labels), ("human_set", [x for x in final.labels if x.reviewed])):
        by_stratum = {s: [] for s in in_run}
        for label in labels:
            by_stratum[label.stratum].append(label)

        # One recount per scope: how many times each label is drawn, the same for every measure.
        draws = {
            s: rng.multinomial(len(ls), [1 / len(ls)] * len(ls), size=resamples)
            for s, ls in by_stratum.items() if ls
        }

        for kind in get_args(Kind):
            # The counts of each label, one table per stratum, and their sums as found and as redrawn.
            found, redrawn, claims_of = {}, {}, {}
            for s, ls in by_stratum.items():
                claims_of[s] = sum(x.kind == kind for label in ls for x in label.claims)
                if not ls:
                    continue
                table = np.zeros((len(ls), 10))
                for i, label in enumerate(ls):
                    for x in label.claims:
                        if x.kind != kind:
                            continue
                        faithful_open, kind_open = x.faithful == "unresolved", x.actual_kind == "unresolved"
                        right = x.actual_kind == kind
                        table[i, YES] += x.faithful == "yes"
                        table[i, FAITHFUL_OPEN] += faithful_open
                        table[i, ALL] += 1
                        table[i, RIGHT] += right
                        table[i, KIND_OPEN] += kind_open
                        table[i, COUNTED] += x.faithful != "invented"
                        table[i, USABLE_BEST] += (x.faithful == "yes" or faithful_open) and (right or kind_open)
                        table[i, USABLE_WORST] += x.faithful == "yes" and right
                    for m in label.missed:
                        if m.unresolved and m.kind in (kind, None):
                            table[i, MISSED_OPEN] += 1
                        elif not m.unresolved and m.kind == kind:
                            table[i, KNOWN] += 1
                found[s] = table.sum(axis=0)
                redrawn[s] = draws[s] @ table

            # One row per measure, overall and per stratum; the overall row weighs the strata.
            for stratum in (None, *in_run):
                strata = list(found) if stratum is None else [s for s in (stratum,) if s in found]
                weights = {s: in_run[s] / len(by_stratum[s]) for s in strata}
                total = sum((weights[s] * found[s] for s in strata), np.zeros(10))
                recount = sum((weights[s] * redrawn[s] for s in strata), np.zeros((resamples, 10)))
                for measure, ends in RATES.items():
                    rates, ranges = {}, {}
                    for end, (above, below) in ends.items():
                        down = total[list(below)].sum()
                        rates[end] = float(total[list(above)].sum() / down) if down > 0 else float("nan")
                        downs = recount[:, list(below)].sum(axis=1)
                        some = downs > 0
                        ranges[end] = (
                            tuple(float(p) for p in np.percentile(
                                recount[some][:, list(above)].sum(axis=1) / downs[some], [2.5, 97.5]))
                            if some.any() else (float("nan"), float("nan"))
                        )
                    rows.append(ScoreRow(
                        scope, kind, stratum, measure,
                        rates["best"], rates["worst"], ranges["best"], ranges["worst"],
                        sum(len(by_stratum[s]) for s in strata),
                        sum(claims_of[s] for s in strata),
                        sum(in_run[s] for s in strata) / run_size,
                    ))
    return rows


def judge_agreement(
    run_dir: str | Path, final: FinalVerdicts, in_run: dict[Stratum, int], seed: int, resamples: int = 2000
) -> list[AgreementRow]:
    """Agreement on the blind verdicts of `final`'s labels, weighted, each with its recount.

    Claude against Codex on every label both judged; each judge against the human,
    and the judges where they agree against the human, on the labels the human
    saved; and on `both` fields, each judge against the human per confidence level,
    which is 03's check on whether confidence should route. A comparison with
    nothing to compare yet has `nan` and no cases.
    """
    first, second = JUDGES
    verdicts = {judge: runs_loader.read_judge_verdicts(run_dir, final.eval_set, judge) for judge in JUDGES}
    saved = runs_loader.read_human_verdicts(run_dir, final.eval_set)
    fields = ("faithful", "actual_kind", "both")

    # The comparisons: who against whom, on which labels, per field and confidence level.
    comparisons = [(first, second, ""), *((judge, "human", "") for judge in JUDGES), ("judges", "human", "")]
    comparisons += [(judge, "human", level) for judge in JUDGES for level in CONFIDENCE]

    rng = np.random.default_rng(seed)
    rows = []
    for a, b, level in comparisons:
        for field in ("both",) if level else fields:
            # Per stratum, each label's matches and cases.
            tables: dict[Stratum, list[tuple[int, int]]] = {s: [] for s in in_run}
            for label in final.labels:
                case_id = label.case_id
                judges = [first, second] if a == "judges" else [j for j in (a, b) if j in JUDGES]
                if not all(case_id in verdicts[j] for j in judges) or (b == "human" and case_id not in saved):
                    continue

                # Each claim's pair of values on the field: "both" compares the two together.
                opinions = {
                    j: {y["claim_id"]: y for y in verdicts[j][case_id]["claims"]} for j in judges
                }
                human = {v.claim_id: v for v in saved[case_id].claims} if b == "human" else {}
                matches = cases = 0
                for x in label.claims:
                    given = [opinions[j][x.claim_id] for j in judges]
                    faithful = [y["faithful"] for y in given]
                    actual_kind = [y["actual_kind"] for y in given]
                    if b == "human":
                        faithful.append(human[x.claim_id].faithful)
                        actual_kind.append(human[x.claim_id].actual_kind)
                    if level and given[0]["confidence"] != level:
                        continue

                    # `judges`: only the claims where the two agree are compared with the human.
                    same_faithful, same_kind = len(set(faithful)) == 1, len(set(actual_kind)) == 1
                    if a == "judges":
                        judges_faithful, judges_kind = faithful[0] == faithful[1], actual_kind[0] == actual_kind[1]
                        agree = {
                            "faithful": judges_faithful, "actual_kind": judges_kind,
                            "both": judges_faithful and judges_kind,
                        }[field]
                        if not agree:
                            continue
                    cases += 1
                    matches += {
                        "faithful": same_faithful, "actual_kind": same_kind, "both": same_faithful and same_kind,
                    }[field]
                tables[label.stratum].append((matches, cases))

            # The rate as found, and redrawn within each stratum.
            hits = total = 0.0
            hits_drawn, total_drawn = np.zeros(resamples), np.zeros(resamples)
            n_cases = 0
            for s, table in tables.items():
                if not table:
                    continue
                arr = np.array(table, dtype=float)
                weight = in_run[s] / len(table)
                hits += weight * arr[:, 0].sum()
                total += weight * arr[:, 1].sum()
                n_cases += int(arr[:, 1].sum())
                drawn = rng.multinomial(len(table), [1 / len(table)] * len(table), size=resamples) @ arr
                hits_drawn += weight * drawn[:, 0]
                total_drawn += weight * drawn[:, 1]
            some = total_drawn > 0
            rows.append(AgreementRow(
                a, b, field, level,
                hits / total if total > 0 else float("nan"),
                tuple(float(p) for p in np.percentile(hits_drawn[some] / total_drawn[some], [2.5, 97.5]))
                if some.any() else (float("nan"), float("nan")),
                n_cases,
            ))
    return rows


def coverage(run_dir: str | Path, eval_set: EvalSet = "evaluation_set") -> Coverage:
    """How far the set has got, per stratum and per run. Safe during the blind review, but for `reveal_shown`."""
    sampled = runs_loader.read_pilot(run_dir) if eval_set == "pilot" else runs_loader.read_evaluation_set(run_dir)
    final = final_verdicts(run_dir, eval_set)
    saved = runs_loader.read_human_verdicts(run_dir, eval_set)
    verdicts = {judge: runs_loader.read_judge_verdicts(run_dir, eval_set, judge) for judge in JUDGES}
    failures = {judge: runs_loader.read_judge_failures(run_dir, eval_set, judge) for judge in JUDGES}

    # A label a judge has given up on: enough failure records, and no verdict.
    given_up = set()
    for judge, records in failures.items():
        counts: dict[str, int] = {}
        for f in records:
            counts[f["case_id"]] = counts.get(f["case_id"], 0) + 1
        given_up |= {c for c, n in counts.items() if n >= GIVE_UP_AFTER and c not in verdicts[judge]}

    # Per stratum, in the order the set first has each.
    strata = list(dict.fromkeys(c.label.stratum for c in sampled))
    counted = {x.case_id for x in final.labels}
    rows = []
    for s in strata:
        ids = [c.label.case_id for c in sampled if c.label.stratum == s]
        rows.append(StratumCoverage(
            s,
            len(ids),
            sum(c.label.in_human for c in sampled if c.label.stratum == s),
            {judge: sum(i in by_case for i in ids) for judge, by_case in verdicts.items()},
            sum(i in counted for i in ids),
            sum(i in given_up for i in ids),
            sum(i in saved for i in ids),
        ))

    # The reveal's items on what is saved, and how many of them are decided.
    decisions = runs_loader.read_adjudications(run_dir, eval_set)
    shown = (
        {(x.case_id, item.item) for x in reveal_labels(run_dir, judge_cases(run_dir, eval_set), verdicts, eval_set)
         for item in x.items}
        if saved else set()
    )

    return Coverage(
        rows,
        {
            judge: (sum(r["call_tokens"][0] for r in by_case.values()), sum(r["call_tokens"][1] for r in by_case.values()))
            for judge, by_case in verdicts.items()
        },
        {judge: len(records) for judge, records in failures.items()},
        len(shown),
        sum(key in decisions for key in shown),
        final.repeats_dropped,
    )
