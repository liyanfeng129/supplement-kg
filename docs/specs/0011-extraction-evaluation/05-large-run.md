# 0011.05 The large run: judge service, final verdicts, metrics

- **Status:** design agreed (grilling 2026-11-03), including the function list; built. The human's review is
  step 4 of the [build order](#build-order), and it is theirs to run.
- **Date:** 2026-11-03
- **Part of:** [0011 overview](00-overview.md). Where the overview's process, Verdicts, Metrics or
  Architecture sections differ, this spec and [03](03-rules.md) win.
- **Scope:** additions to `engine/repositories/prompts/` (`loader.py`, `schema.py`,
  `extraction_judge/`) and `engine/repositories/dsld/runs/` (`schema.py`, `paths.py`, `store.py`,
  `loader.py`); new `engine/services/extraction_eval/judge.py`, `final.py`, `metrics.py`, with
  additions to `human_sheet.py`, `reveal.py` and `schema.py`; `web/human_sheet/` and `web/reveal/`
  take the set; new notebook `17_extraction_eval_large.ipynb`; new tests; new ADR 0002 versions as the
  code lands.

Tags as in the overview: **[agreed 2026-11-03]** unless marked otherwise.

## Goal

A reusable evaluation pipeline, and its first use. The run, the rulebook and the quotas are
inputs; nothing in `engine/` names a run or a hash. The first use is
`full214780-r4-2610131822-0`, as the baseline. A later extraction run gets its own evaluation.

Unchanged from 02 and 03: the quotas and seed, the pinned judges (`claude-sonnet-5-5`,
`gpt-6.1-terra`, medium effort, one label per call), the frozen rulebook `aa9b5c22f611daa3`, no
routing on the large set, and the four measures (faithfulness, kind accuracy, usable, recall).

## Flow

```mermaid
flowchart TD
  DRAW["build_evaluation_set<br/>1,582 labels, 150 flagged"]:::auto
  JUDGE["run_judges<br/>human set first, then hashed order<br/>one verdict saved per finished call"]:::llm
  STOP{"token stop?"}:::auto
  SHEET["Human sheet: blind verdicts<br/>any number of sessions, may stop early"]:::you
  REVEAL["Reveal: every item decided<br/>after the blind review"]:::you
  FINAL["final_verdicts"]:::auto
  MET["score, judge_agreement, coverage<br/>at any point, on what is finished"]:::out
  RATES["judge_rates<br/>each judge alone, one number each"]:::out

  DRAW --> JUDGE
  JUDGE --> STOP
  STOP -->|"yes: email, rerun after the reset"| JUDGE
  STOP -->|no| FINAL
  DRAW --> SHEET
  SHEET --> REVEAL
  JUDGE --> REVEAL
  REVEAL --> FINAL
  FINAL --> MET
  JUDGE --> RATES

  classDef auto fill:#e3ecf7,stroke:#5d7ea6,color:#1d2420
  classDef llm fill:#efe6f7,stroke:#8a68a8,color:#1d2420
  classDef you fill:#fbeedb,stroke:#b9873c,color:#1d2420
  classDef out fill:#e2f1e6,stroke:#4f8a5f,color:#1d2420
```

The judges and the sheet are independent, in any order. The human stays blind by not opening the
judge files, as in the pilot.

## The judge run

### What moves out of notebook 16

Notebook 16 is the pilot's record and stays as it is. Its answer format, parser and checks move
into `prompts/extraction_judge/`, and its loop into `services/extraction_eval/judge.py`.

The system prompt stays `rulebook + "\n\n" + answer format`, byte for byte. **The hash is pinned by
the caller, not the engine:** `run_judges` takes `expected_prompt_sha` and raises on a mismatch.
Notebook 17 passes `62191c27275e6965`, so the large set is judged by exactly the prompt the pilot
tested. A later evaluation passes its own. The user turn keeps the pilot's format; it is not in that
hash, so a test holds it to a literal copy of the pilot's.

`missed_not_claimed` moves unchanged. It compares places on the label and is part of what the pilot
tested; the repeat rule in [Scoring](#final-verdicts) is applied after it.

### Order

The human set first, then the rest, each in `sha256(case_id)` order. If tokens run out, the labels
that can be compared with the human are finished. Within a stratum both parts are random, so a
partial run stays a fair sample.

### Surviving interruption

Interruption is the expected path: about 7M tokens for Claude and 4M for Codex, extrapolated from
the pilot, against plan limits that are not known.

| event | behaviour |
|---|---|
| a call finishes | its verdict is appended and fsynced at once |
| a rerun | skips every label with a verdict; failed labels are retried once (below) |
| a hard kill mid-write | the half-written last line is skipped on read and mended before the next append, by `repair`'s rule |
| a quota stop, `ModelUnavailable` | that judge's calls in flight are lost, at most `in_flight` (8); the other judge carries on; an email goes out |
| both judges done or stopped | an email with each judge's count; the user reruns the cell |
| a stored verdict under another `prompt_sha`, model id or effort | the run raises and calls nothing. A Claude Code version change is allowed: only the part of `model` before `@` is compared, and the full value stays on the verdict. To re-judge, move the file aside |

`notify()` hides its own failures, so a missing email does not prove the run is fine. `coverage`
is the source of truth.

### Labels a judge cannot answer

A call that fails its checks after `max_attempts` appends a failure record, and this survives a stop.
A rerun retries it once. A label with two failure records is not called again: that judge has no
verdict on it, and its items are `unresolved` unless the human reviewed the label. The count is
reported. A label that keeps timing out therefore costs at most two rounds of `max_attempts`.

`timeout_s = 300` stays. The longest label is 9,708 characters against the pilot's 5,231, so long
labels are not yet measured; those that fail show up in this count.

## The human set

Same sheet and reveal as the pilot, with the set as a parameter. Their defaults keep notebook 16
working.

- **Sheet:** the `in_human` labels of the evaluation set, in hashed order, stored in
  `eva/human_set.jsonl`. Target 150, about 3.5 hours at the pilot's 1.4 minutes per label, in any
  number of sessions.
- **Stopping early is allowed, and reported.** The hashed order makes what is saved a random part of
  each stratum, so results use the count actually saved ("human set: 90 of 150"), with wider ranges.
  This relaxes 02's final size only in that a shortfall is allowed. The notebook shows the count per
  stratum, never per label, so it does not say which stratum the current label is in.
- **The human's standard:** what the label means is the human's call; the values follow the rulebook's
  definitions; a comment says why when a rule does not fit. See `label:54029` in
  [03](03-rules.md#candidate-prompt-fixes).
- **Missed claims:** the sheet does not ask for a deliberate search. They are mainly decided at the
  reveal: on the pilot the human listed 2 blind and the judges 48, and 14 of 30 quotes found by one
  judge became claims when seen.
- **Reveal:** every item is decided, stored in `eva/adjudication_human_set.jsonl`. A judge with no
  verdict on the label is left out of its items.
- **Rulebook version:** `HumanVerdict` gains `rulebook_sha`, set by the server on each save, so what
  04 had to reconstruct for the pilot is recorded. Pilot lines without it read as `""`.

## Final verdicts

`final_verdicts` turns the stored files into one record per label, read by `score`, `judge_agreement` and `coverage`.
`judge_rates` doesn't read it.

**Which labels count.** A label counts when both judges have a verdict, when a judge has given up on
it, or when the human has saved it. A label a judge has simply not reached is left out, so a partial
run is not treated as a run of disagreements.

**Reviewed labels** (03): the human's decision where there is one, otherwise the blind verdict. A
judge's quote with no decision is therefore not a missed claim, which is why the reveal is decided in
full and its coverage reported.

**Other labels**, per field, since the measures are separate (03):

| | final value |
|---|---|
| `faithful` | the judges' value where they agree and neither is `low`, else `unresolved` |
| `actual_kind` | the same; agreeing on `invented` leaves it empty, as nothing is there to classify |
| a missed item (quotes overlapping, as the reveal groups them) | a missed claim when both judges list it with the same kind and neither is `low`, else `unresolved` |
| a label a judge gave up on | everything on it `unresolved` |

**Repeats are not missed.** A missed quote whose text sits inside one of Qwen's claims on that label
is dropped before anything above, for the judges and at the reveal alike, and the number dropped is
reported. Qwen did get that claim; `label:326692` has "support heart health" as a claim and the phrase
twice on the label, and "heart health" was listed as missed. The sheet already refuses such a quote
from the human ([04](04-human-sheet.md)), so this holds the judges to the same rule. On the pilot it
applies to 5 of the 70 quotes on reviewed labels. The cost is that a short quote can match by chance
and drop a separate claim, which is why `missed_not_claimed` compares places; the reported number
bounds it.

## Metrics

**No range on the large set [agreed 2026-11-04]:** the large set's result is `judge_rates`: Qwen's rates on each
judge's verdicts alone, one number per judge, since a judge answers every claim. The best-to-worst range below was
hard to read and showed nothing the two judges' numbers don't. `final_verdicts` and `score` stay for the `human_set`
scope, where the human settles every claim, so best and worst are one number. Their `large` rows are not reported. The
human's verdicts don't change `judge_rates`. This adds the label-level false positive and false negative rates the
[overview](00-overview.md#metrics) asked for and the error split [03](03-rules.md) asks for.

Definitions are [03](03-rules.md#per-claim-agreed-q3-q5-q6-q10-q12-merged-dropped-and-both-added-agreed-2026-10-28)'s; `both` is an
error under kind accuracy and not usable. This section adds how they are computed.

**Weights.** Each label counts for `w_s = N_s / m_s`, where `N_s` is the stratum's size in the run and
`m_s` the labels of that stratum counted. Each claim carries its label's weight, and a rate is
`Σ w × hits / Σ w × cases`, per kind. With the full quota, `m_s` is 02's `n_s` or `k_s`.

**Two scopes.**

- `large`: every label that counts, final verdicts.
- `human_set`: the labels the human saved, final verdicts, weights from those labels. Its recall rests
  on reveal decisions, so it is labelled not blind.

**`unresolved` is a range, not a guess** (03). `best` counts an unresolved field as right and an
unresolved missed item as not missed; `worst` the opposite. In formulas, with `known` the resolved
missed claims:

```
faithfulness    best: (yes + unresolved) / all             worst: yes / all
kind accuracy   best: (right + unresolved) / counted       worst: right / counted
                counted = claims not known to be invented
usable          best: no field known wrong / all           worst: both fields known right / all
recall          best: usable_best / (usable_best + known)
                worst: usable_worst / (usable_worst + known + unresolved missed)
```

**Error bars: a recount, not Wilson.** This replaces the overview's Wilson intervals. Wilson assumes
independent items, but claims of one label are right or wrong together (about 6,600 claims in 1,582
labels), and it does not take the weights, from about 1 to 394 labels of the run per sampled label.

The recount: within each stratum, draw `m_s` of its counted labels with replacement, recompute, 2,000
times from a fixed seed, and take the 2.5th and 97.5th percentiles, for `best` and for `worst`
separately. It reads stored verdicts only, with no LLM calls. A nearly exhausted stratum (`risk_only`
`rare`, 75 of 80) gets a slightly too wide range, which is the safe side.

**A stratum with no counted labels** is shown as missing, never skipped silently, and the overall rate
states what share of the run it covers.

**Missed claims and recall stay apart** from the claim-level results, as the weaker estimate, and are
never described as measured against ground truth (overview).

### Judge agreement

On blind verdicts only, never final ones (03), on `faithful`, `actual_kind` and the two together:

- Claude against Codex, on the `large` scope.
- Each judge against the human's blind verdicts.
- **Agreeing judges against the human:** on claims where the judges agree, how often the human's blind
  verdict is the same. It replaces the overview's 95% audit: reported next to the main results with
  no threshold and no re-run.

Judge against human on missed claims is **not** reported as a blind figure: the blind list is too
short to support one. Only who listed what is counted. Cohen's κ is left out of this first version.

### Coverage

Per stratum: quota, verdicts per judge, labels counted, labels given up on, human saved. Per run:
tokens per judge, failure records, reveal items decided of those shown, quotes dropped as repeats.

## Interface **[agreed 2026-11-03: the functions this spec adds, see CODING_STANDARDS rule 1]**

Each function holds its logic inline, with comments marking the steps.

**Settled while building (2026-11-04), where the design left it open:**

- `FinalVerdicts` gains `eval_set`, so `judge_agreement`, which takes no set, reads the right files.
- `AgreementRow` gains `confidence`, `""` except on the confidence check of
  [Confirmed](#confirmed-with-the-function-list-agreed-2026-11-03), which is on `both` fields and gives the
  agreement rate, so a verdict differs on `1 - rate`.
- **A missed item of no one kind** (`kind` `None`) counts against both kinds at `worst`, since either could be
  right, and against neither at `best`.
- **Agreement on `actual_kind`:** two `invented` verdicts agree, as both leave it empty; one against a kind does not.
- **Agreement weights** come from the labels each comparison covers, as a scope's do.
- `reveal_shown` follows how often the human and the judges differ on the saved labels, so notebook 17 shows it
  under `SHOW_RESULTS` with the scores, and only the rest of `coverage` during the review.

### `repositories/prompts/`

```python
# schema.py
@dataclass(frozen=True)
class JudgePrompt:
    system: str
    rulebook_sha: str                      # sha256(rulebook)[:16]
    prompt_sha: str                        # sha256(system)[:16]
    checks_for: Callable[[dict], tuple[Check, ...]]
    parse: Callable[[str], dict | None]

# loader.py
def load_judge(prompt_id: str) -> JudgePrompt: ...

# extraction_judge/answer_format.md        notebook 16's ANSWER_FORMAT, byte for byte
# extraction_judge/parse.py
def parse(text: str) -> dict | None: ...   # notebook 16's answer()
# extraction_judge/checks.py
def checks_for(case_of: dict) -> tuple[Check, ...]: ...
    # notebook 16's eight checks and judged_labels, closed over `case_of`:
    # a prompt's user turn -> its label (case_id, passage, claims of claim_id, kind, text).
    # Passed in because a repository cannot import a service's SheetCase.
```

### `repositories/dsld/runs/`

```python
# schema.py
EvalSet = Literal["pilot", "evaluation_set"]
# HumanVerdict gains: rulebook_sha: str = ""

# paths.py
def human_name(eval_set: EvalSet) -> str: ...            # human_pilot.jsonl, human_set.jsonl
def adjudication_name(eval_set: EvalSet) -> str: ...     # adjudication_pilot.jsonl, adjudication_human_set.jsonl
def judge_name(eval_set: EvalSet, judge: str) -> str: ...           # judge_pilot_claude.jsonl, judge_evaluation_set_claude.jsonl
def judge_failures_name(eval_set: EvalSet, judge: str) -> str: ...  # judge_failures_evaluation_set_claude.jsonl

# store.py
def save_judge_verdict(d, eval_set: EvalSet, judge: str, record: dict) -> None: ...
def save_judge_failure(d, eval_set: EvalSet, judge: str, record: dict) -> None: ...
# save_human_verdict, save_adjudication gain eval_set: EvalSet = "pilot"

# loader.py
def read_judge_verdicts(d, eval_set: EvalSet, judge: str) -> dict[str, dict]: ...  # by case_id, last wins
def read_judge_failures(d, eval_set: EvalSet, judge: str) -> list[dict]: ...
# read_human_verdicts, read_adjudications gain eval_set: EvalSet = "pilot"
```

Verdicts stay plain dicts, with the fields notebook 16 stores, because `reveal_labels` already takes
them that way. Both readers skip a torn tail and raise on a bad line before it.

### `services/extraction_eval/`

```python
# judge.py
JUDGES = {"claude": ClaudeController, "codex": CodexController}

def judge_cases(run_dir, eval_set: EvalSet) -> list[SheetCase]: ...
    # the set's labels as the judges see them, human set first, each part in hashed order
def run_judge(run_dir, eval_set: EvalSet, judge: str, cases: list[SheetCase],
              expected_prompt_sha: str, on_progress=None) -> JudgeRun: ...
def run_judges(run_dir, eval_set: EvalSet, expected_prompt_sha: str, on_progress=None) -> list[JudgeRun]: ...
    # both at once, one thread each; a stop is reported in JudgeRun, not raised.
    # run_judge emails when it stops, as it happens; run_judges emails when all are done.

# final.py
def final_verdicts(run_dir, eval_set: EvalSet = "evaluation_set") -> FinalVerdicts: ...

# metrics.py
def score(final: FinalVerdicts, in_run: dict[Stratum, int], seed: int, resamples: int = 2000) -> list[ScoreRow]: ...
def judge_rates(run_dir, in_run: dict[Stratum, int], seed: int, eval_set: EvalSet = "evaluation_set",
                resamples: int = 2000) -> list[JudgeRate]: ...  # the large set's result, one number per judge
def judge_agreement(run_dir, final: FinalVerdicts, in_run: dict[Stratum, int], seed: int,
                    resamples: int = 2000) -> list[AgreementRow]: ...
def coverage(run_dir, eval_set: EvalSet = "evaluation_set") -> Coverage: ...

# human_sheet.py: sheet_cases and save gain eval_set: EvalSet = "pilot"
# reveal.py: reveal_labels and save gain eval_set: EvalSet = "pilot"; a judge with no verdict is left out
```

```python
# schema.py, what only these services produce (ADR 0002 §5)
@dataclass(frozen=True)
class JudgeRun:
    judge: str
    done: int                 # verdicts now stored, of `total`
    total: int
    given_up: list[str]       # case ids with two failure records
    stopped: str              # why it stopped early; "" when it reached the end

@dataclass(frozen=True)
class FinalClaim:
    claim_id: str
    kind: Kind                                  # as Qwen extracted it
    faithful: str                               # a Faithful value or "unresolved"
    actual_kind: str | None                     # an ActualKind value, None when invented, or "unresolved"
    source: str                                 # "human" or "judges"

@dataclass(frozen=True)
class FinalMissed:
    quote: str
    kind: Kind | None                           # None when the judges differ on it
    unresolved: bool
    source: str

@dataclass(frozen=True)
class FinalLabel:
    case_id: str
    dsld_id: int
    stratum: Stratum
    reviewed: bool
    claims: list[FinalClaim]
    missed: list[FinalMissed]

@dataclass(frozen=True)
class FinalVerdicts:
    labels: list[FinalLabel]
    repeats_dropped: int

@dataclass(frozen=True)
class ScoreRow:
    scope: str                # "large" or "human_set"
    kind: Kind
    stratum: Stratum | None   # None: weighted over every stratum with labels
    measure: str
    best: float
    worst: float
    best_ci: tuple[float, float]
    worst_ci: tuple[float, float]
    labels: int
    claims: int
    run_share: float          # share of the run these strata cover

@dataclass(frozen=True)
class AgreementRow:
    a: str                    # "claude", "codex", or "judges" (where they agree)
    b: str                    # "codex" or "human"
    field: str                # "faithful", "actual_kind" or "both"
    rate: float
    ci: tuple[float, float]
    cases: int

# Coverage: the counts listed under Coverage above
```

## Storage

```
data/dsld/runs/<run>/eva/
  evaluation_set.jsonl, manifests/evaluation_set.json    02, drawn once
  judge_evaluation_set_<judge>.jsonl                     one verdict per line, as the pilot's
  judge_failures_evaluation_set_<judge>.jsonl            one per failed call: case_id, attempts, failed checks, text[:500], at
  human_set.jsonl                                        blind, never changed by the reveal
  adjudication_human_set.jsonl                           the human's decisions
```

Metrics are computed, not stored.

## Notebook 17

Runs the steps and shows the tables; it holds no workflow logic (ADR 0002 §1). The user runs it, since
it spends quota.

1. Quotas and seed, as in notebook 16; `build_evaluation_set` once.
2. `run_judges` with `expected_prompt_sha="62191c27275e6965"`, behind `RUN_JUDGES`. Rerun after a stop.
3. `coverage`, safe to show during the blind review.
4. Human sheet, then reveal, as in notebook 16.
5. Tables: `judge_rates` overall and per stratum, with Claude against Codex and `coverage`, then behind `SHOW_RESULTS`
   the `human_set` measures and each judge against the human. Tables only; figures wait until a report says what it needs.

## Tests

- **Stop and resume:** a fake controller raises `ModelUnavailable` partway. No label is lost or
  duplicated, the other judge finishes, and a second run calls only what is left.
- **A torn tail:** skipped on read, mended before the next append.
- **Refusals:** another prompt, model id or effort raises before any call; another Claude Code version
  does not.
- **Failures:** a record survives a stop; two records end the retries; the items become `unresolved`.
- **Order:** the human set comes first, and each part is in hashed order.
- **Moved prompt:** `load_judge` builds the system text as notebook 16 did; the user turn matches a
  literal copy of the pilot's; each moved check has a passing and a failing case.
- **Final verdicts:** one case per row of the rules above; a repeat is dropped; a label not reached is
  left out, and one given up on is kept.
- **Metrics:** hand-computed weighted rates; best and worst; a fixed seed repeats; a missing stratum is
  reported; the recount's range holds on a small synthetic set.
- **Sets:** the sheet and reveal keep the pilot's file names by default and write the human set's when
  asked; old lines without `rulebook_sha` read.

`final_verdicts` and `score` are also smoke-run on the stored pilot records, from a scratch script. The
pilot is never counted in the results (Q16 of the overview).

## Build order

1. This spec; the overview points here; 03 records the reason behind `label:54029`.
2. The prompt folder, the runs repository additions, `judge.py`, with the tests above; ADR 0002 v10.
3. Notebook 17's steps 1 and 2. **The user runs them.**
4. The sheet and reveal for the human set. **The user reviews.**
5. `final.py`, `metrics.py`, notebook 17's tables; the next ADR 0002 version.

Nothing is committed by the agent.

## Confirmed with the function list **[agreed 2026-11-03]**

1. **Low confidence outside the human set:** 03's "Final verdict" says the judges' verdict stands
   where they agree, while its "Unresolved" says whatever the routing rule catches, which includes
   `low` confidence. The second holds: agreeing on a `low` verdict is `unresolved`.
2. **Repeats at the reveal:** an item whose quotes would all be dropped as repeats is not shown on the
   human set, saving clicks that cannot change a result. The pilot's reveal stays as it is.
3. **Confidence check:** 03 keeps confidence in the rule "until the human set". So `judge_agreement`
   also returns, per judge and confidence level, how often the verdict differs from the human's blind
   one, and 03's question is answered there.

## Known unknowns

- The plan limits, so how many sessions the judges take.
- Whether `timeout_s = 300` holds on the longest labels.
- The time per reveal item.
