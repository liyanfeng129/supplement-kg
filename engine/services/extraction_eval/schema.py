"""What the extraction evaluation hands back.

`ProfiledLabel` and the `Kind` / `Type` / `Group` names live with the runs
repository, which stores and returns them; the service only adds the shapes
it alone produces.
"""

from __future__ import annotations

from dataclasses import dataclass

from engine.repositories.dsld.runs.schema import (
    EvalSet,
    Group,
    Kind,
    ProfiledLabel,
    SampledLabel,
    Stratum,
    StratumSize,
    Type,
)


@dataclass(frozen=True)
class Profile:
    """A run's profile: every ok label with its group and claim types, and the counts.

    `claim_counts` is the full group × kind × type cube, every cell present,
    zeros included; `label_counts` has every group. Any marginal is a sum over
    them, left to the frontend.
    """

    labels: list[ProfiledLabel]  # run order, ok rows only
    claim_counts: dict[tuple[Group, Kind, Type], int]
    label_counts: dict[Group, int]
    failed_ids: list[int]


@dataclass(frozen=True)
class Quota:
    """How many labels of one stratum each set takes, before "all" is applied."""

    pilot: int
    pilot_human: int  # ≤ pilot
    large: int
    human: int  # ≤ large


@dataclass(frozen=True)
class Sample:
    """The pilot, the large set (human set flagged) and every stratum's sizes."""

    seed: int
    pilot: list[SampledLabel]
    large: list[SampledLabel]  # stratum order, then rank; human set = in_human
    sizes: list[StratumSize]  # all 10 strata


@dataclass(frozen=True)
class SheetClaim:
    """One claim as the human sheet shows it: its id, kind and text, nothing about how it was made."""

    claim_id: str  # claim:<dsld_id>:<kind>:<i>
    kind: Kind
    text: str


@dataclass(frozen=True)
class SheetCase:
    """One label as the human sheet shows it: the passage and its claims, blind (spec 0011.04).

    No stratum, group, claim type or rank: any of them would tell the human
    where the sample looks harder.
    """

    case_id: str  # label:<dsld_id>
    dsld_id: int
    passage: str  # the r4 passage the extraction saw
    claims: list[SheetClaim]  # purposes then risks, in the row's order


@dataclass(frozen=True)
class RevealOpinion:
    """What one judge said on one reveal item."""

    value: str  # missed: its kind; claim: "invented", or faithful and kind as "yes/risk"
    confidence: str
    rule: str
    quote: str  # missed: the quote; claim: the evidence, "" when none
    reason: str  # claim only: the judges give no reason for a missed claim


@dataclass(frozen=True)
class RevealItem:
    """One item on which the human and the judges do not all give the same answer."""

    item_kind: str  # "missed" or "claim"
    item: str  # a claim's id, or a missed item's quotes sorted and joined with " | "
    blind: str  # the human's value on the sheet: "none" for a missed item they did not list
    claim: SheetClaim | None  # the claim, on a claim item
    quotes: list[str]  # what the human listed, on a missed item
    comment: str  # the human's comment on the sheet; "" when none
    opinions: dict[str, list[RevealOpinion]]  # by judge; an empty list when the judge did not list it


@dataclass(frozen=True)
class RevealLabel:
    """One reviewed label with its reveal items: missed claims, then claims."""

    case_id: str  # label:<dsld_id>
    dsld_id: int
    passage: str
    prompt_sha: str  # the judges' prompt these verdicts came under
    items: list[RevealItem]


@dataclass(frozen=True)
class JudgeRun:
    """Where one judge stands on a set after a run of it (spec 0011.05)."""

    judge: str
    done: int  # labels with a stored verdict, of `total`
    total: int
    given_up: list[str]  # case ids with two failure records: not called again
    stopped: str  # why it stopped early (a quota, sign-in); "" when it reached the end


@dataclass(frozen=True)
class FinalClaim:
    """One claim's final verdict, per field, since the measures are separate (spec 0011.05)."""

    claim_id: str
    kind: Kind  # as Qwen extracted it
    faithful: str  # a Faithful value or "unresolved"
    actual_kind: str | None  # an ActualKind value, None when invented, or "unresolved"
    source: str  # "human" or "judges"


@dataclass(frozen=True)
class FinalMissed:
    """One missed item: a missed claim, or a possible one when `unresolved`."""

    quote: str  # overlapping quotes share an item, sorted and joined with " | " as the reveal does
    kind: Kind | None  # None when the judges differ on it
    unresolved: bool
    source: str  # "human" or "judges"


@dataclass(frozen=True)
class FinalLabel:
    """One label that counts, with what `score`, `judge_agreement` and `coverage` read of it."""

    case_id: str
    dsld_id: int
    stratum: Stratum
    reviewed: bool  # the human saved it
    claims: list[FinalClaim]
    missed: list[FinalMissed]


@dataclass(frozen=True)
class FinalVerdicts:
    """A set's final verdicts on the labels that count so far."""

    eval_set: EvalSet
    labels: list[FinalLabel]  # the set's stored order
    repeats_dropped: int  # judges' missed quotes sitting inside a claim of their label


@dataclass(frozen=True)
class ScoreRow:
    """One measure of one kind, as a range over `unresolved`, each end with its recount."""

    scope: str  # "large" or "human_set"
    kind: Kind
    stratum: Stratum | None  # None: weighted over every stratum with labels
    measure: str  # "faithfulness", "kind_accuracy", "usable" or "recall"
    best: float  # nan when there is nothing to rate
    worst: float
    best_ci: tuple[float, float]
    worst_ci: tuple[float, float]
    labels: int
    claims: int  # of this kind, on those labels
    run_share: float  # share of the run these strata cover; 0 for a stratum with no labels


@dataclass(frozen=True)
class JudgeRate:
    """One rate of Qwen's extraction on one judge's verdicts alone: one number, no range."""

    judge: str
    kind: Kind
    stratum: Stratum | None  # None: weighted over every stratum with labels
    measure: str  # a key of `metrics.JUDGE_RATES`
    rate: float  # weighted; nan when there is nothing to rate
    ci: tuple[float, float]
    hits: int  # the counts above and below the line, unweighted
    cases: int
    labels: int  # of the judge's verdicts in these strata
    run_share: float  # share of the run these strata cover; 0 for a stratum with no labels


@dataclass(frozen=True)
class AgreementRow:
    """How often two blind verdicts match on one field (spec 0011.05), weighted, with its recount."""

    a: str  # a judge, or "judges": the claims where the two agree on the field
    b: str  # the other judge, or "human"
    field: str  # "faithful", "actual_kind" or "both"
    confidence: str  # a's confidence on the claims compared; "" for all of them
    rate: float  # nan when there is nothing to compare
    ci: tuple[float, float]
    cases: int


@dataclass(frozen=True)
class StratumCoverage:
    """How far one stratum has got."""

    stratum: Stratum
    quota: int  # labels of the stratum in the set
    human_quota: int  # of those, in the human part
    verdicts: dict[str, int]  # by judge
    counted: int  # labels that count (`FinalVerdicts.labels`)
    given_up: int  # labels a judge has given up on
    human_saved: int


@dataclass(frozen=True)
class Coverage:
    """How far a set has got, as counts. `reveal_shown` alone follows what was judged, so it waits for the review."""

    strata: list[StratumCoverage]
    tokens: dict[str, tuple[int, int]]  # by judge: prompt and completion, each verdict's last call
    failure_records: dict[str, int]  # by judge
    reveal_shown: int  # items the reveal shows on the labels saved so far
    reveal_decided: int  # of those
    repeats_dropped: int
