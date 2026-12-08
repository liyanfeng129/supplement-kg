"""Final verdicts: the stored files turned into one record per label, read by `score`, `judge_agreement` and `coverage` (spec 0011.05).

**Which labels count.** A label counts when both judges have a verdict, when a
judge has given up on it, or when the human has saved it. A label a judge has
simply not reached is left out, so a partial run is not read as a run of
disagreements.

**Reviewed labels:** the human's decision where there is one, otherwise the blind
verdict. A judge's quote with no decision is therefore not a missed claim.

**Other labels, per field,** since the measures are separate: the judges' value
where they agree and neither is `low`, else `unresolved`. A missed item is a
missed claim when both judges list it with the same kind and neither is `low`,
else `unresolved`. On a label a judge gave up on, everything is `unresolved`.

**Repeats are not missed.** A judge's missed quote whose text sits inside one of
the label's claims is dropped before any of this, and counted: the label did get
that claim. Computed, never stored.
"""

from __future__ import annotations

from pathlib import Path

from engine.repositories.dsld.runs import loader as runs_loader
from engine.repositories.dsld.runs.schema import EvalSet
from engine.services.extraction_eval.judge import GIVE_UP_AFTER, JUDGES
from engine.services.extraction_eval.schema import FinalClaim, FinalLabel, FinalMissed, FinalVerdicts


def final_verdicts(run_dir: str | Path, eval_set: EvalSet = "evaluation_set") -> FinalVerdicts:
    """The set's final verdicts on the labels that count so far, in the set's stored order. Reads stored files only."""
    sampled = runs_loader.read_pilot(run_dir) if eval_set == "pilot" else runs_loader.read_evaluation_set(run_dir)
    saved = runs_loader.read_human_verdicts(run_dir, eval_set)
    decisions = runs_loader.read_adjudications(run_dir, eval_set)
    verdicts = {judge: runs_loader.read_judge_verdicts(run_dir, eval_set, judge) for judge in JUDGES}

    # Failure records per label and judge: enough of them, and no verdict, is giving up.
    failures: dict[tuple[str, str], int] = {}
    for judge in JUDGES:
        for f in runs_loader.read_judge_failures(run_dir, eval_set, judge):
            failures[(judge, f["case_id"])] = failures.get((judge, f["case_id"]), 0) + 1

    labels = []
    repeats_dropped = 0
    for c in sampled:
        case_id = c.label.case_id
        have = {judge: by_case[case_id] for judge, by_case in verdicts.items() if case_id in by_case}
        gave_up = any(
            judge not in have and failures.get((judge, case_id), 0) >= GIVE_UP_AFTER for judge in JUDGES
        )
        blind = saved.get(case_id)

        # A label not reached is left out.
        if blind is None and not gave_up and len(have) < len(JUDGES):
            continue

        claims = [*((x, "purpose") for x in c.purpose), *((x, "risk") for x in c.risk)]

        # Repeats: a judge's quote inside a claim of this label is dropped, on reviewed labels too.
        kept = {}
        for judge, r in have.items():
            kept[judge] = [m for m in r["missed"] if not any(m["quote"] in x.text for x, _ in claims)]
            repeats_dropped += len(r["missed"]) - len(kept[judge])

        final_claims = []
        final_missed = []
        if blind is not None:
            # Reviewed, claims: the decision on the claim, otherwise the blind verdict.
            blind_of = {v.claim_id: v for v in blind.claims}
            for x, kind in claims:
                decided = decisions.get((case_id, x.claim_id))
                if decided is not None:
                    faithful, _, actual_kind = decided.final.partition("/")  # "invented" has no kind
                    actual_kind = actual_kind or None
                else:
                    faithful, actual_kind = blind_of[x.claim_id].faithful, blind_of[x.claim_id].actual_kind
                final_claims.append(FinalClaim(x.claim_id, kind, faithful, actual_kind, "human"))

            # Reviewed, missed: each decided item that is a claim, then what the human listed and did not decide.
            decided_quotes = set()
            for (decided_case, item), decided in decisions.items():
                if decided_case != case_id or decided.item_kind != "missed":
                    continue
                quotes = item.split(" | ")
                decided_quotes.update(quotes)
                left = [q for q in quotes if not any(q in x.text for x, _ in claims)]
                if left and decided.final != "none":
                    final_missed.append(FinalMissed(" | ".join(left), decided.final, False, "human"))
            for m in blind.missed:
                if m.quote not in decided_quotes:
                    final_missed.append(FinalMissed(m.quote, m.kind, False, "human"))
        else:
            # Other labels, claims: each field stands only where every judge gives it and none is low.
            for x, kind in claims:
                given = [
                    next(y for y in r["claims"] if y["claim_id"] == x.claim_id) for r in have.values()
                ]
                settled = len(have) == len(JUDGES) and all(y["confidence"] != "low" for y in given)
                final_claims.append(FinalClaim(
                    x.claim_id,
                    kind,
                    given[0]["faithful"] if settled and len({y["faithful"] for y in given}) == 1 else "unresolved",
                    given[0]["actual_kind"] if settled and len({y["actual_kind"] for y in given}) == 1 else "unresolved",
                    "judges",
                ))

            # Other labels, missed: quotes where one holds the other share an item, as the reveal groups them.
            groups = []
            for judge, listed in kept.items():
                for m in listed:
                    g = next(
                        (g for g in groups if any(m["quote"] in q or q in m["quote"] for q in g["quotes"])), None
                    )
                    if g is None:
                        g = {"quotes": [], "judges": set(), "kinds": set(), "low": False}
                        groups.append(g)
                    g["quotes"].append(m["quote"])
                    g["judges"].add(judge)
                    g["kinds"].add(m["kind"])
                    g["low"] = g["low"] or m["confidence"] == "low"
            for g in groups:
                final_missed.append(FinalMissed(
                    " | ".join(sorted(set(g["quotes"]))),
                    next(iter(g["kinds"])) if len(g["kinds"]) == 1 else None,
                    g["judges"] != set(JUDGES) or len(g["kinds"]) != 1 or g["low"],
                    "judges",
                ))

        labels.append(FinalLabel(
            case_id, c.label.dsld_id, c.label.stratum, blind is not None, final_claims, final_missed,
        ))
    return FinalVerdicts(eval_set, labels, repeats_dropped)
