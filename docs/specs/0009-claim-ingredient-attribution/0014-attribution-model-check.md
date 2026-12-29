# Attribution model check: a model decides the labels spec 0009 leaves open

- **Status:** accepted 2026-12-08, built. Round 1 (2026-12-07) was withdrawn: measured against Claude's
  own answers, Qwen's added label attributions were right 93.7% of the time. Round 2 re-measured
  against a reference read case by case in conversation: Qwen's label answers pass (99.5%) and are
  applied; the claim question fails with every model tried and is not applied. See
  [Evidence](#evidence).
- **Date:** 2026-12-07; revised 2026-12-08 (round 2, rebuilt on spec 0009's `open` markers).
- **Scope:** `engine/services/ingredient_attribution/` (new `check.py` with `run_check`;
  `schema.py`: `ClaimAttribution.decided_by`), `engine/repositories/prompts/attribution_check/`
  (rewritten to the one question below), new `tests/test_ingredient_attribution_check.py`, ADR 0002 v16,
  `docs/spec-0014-full-run.py` (the full run), `docs/spec-0014-round2-experiment.py` (the
  measurement).

Governed by ADR 0002 (latest version) and ADR 0003. Builds on spec 0009 (accepted 2026-12-08), whose
rules and output it changes in no way: it reads their `open` markers and adds to them.

Out of scope: `open = "claim"` (tried, not applied: [below](#the-claim-question-tried-not-applied)),
`product_level` claims with no candidate, NHP (spec 0010), mapping DSLD ingredients to iDISK DSIs, and
saving the output (Q-A).

## Why

Spec 0009 attributes a label's claims to its one ingredient only when the product's name names that
ingredient. A label that is one ingredient by its rows but whose name does not say so is left
`open = "label"`: 10,746 labels and 36,250 claims of the full run. About 9 in 10 of them are that
ingredient's product under a name a rule cannot read ("Kelp" → Iodine, "Shan Zha" → Hawthorn,
"AnxioCalm" → Echinacea angustifolia); the rest are labels whose only active row is incidental (a whey
shake whose one row is the panel's Calcium, "Original Daily Psyllium Fiber" with an Iron row). Telling
them apart takes knowing what a name means, which is a model's job, and only here.

## The question

One per label with at least one claim `open = "label"`: **is the product this ingredient?** The model
sees what the label says: the product name, the ingredient rows as a tree with Nutrition Facts lines
marked, the other ingredients, up to three purpose claims then risk claims up to five, and the active
ingredient (the claims' `candidates`). It answers one line: `answer: yes`, `answer: no` or
`answer: unsure`. The rules are in `prompts/attribution_check/prompt.md` (sha `acfe5e6b2115f26a`):
`yes` for the ingredient under any name, form, constituent, source or brand, or a name that says
nothing about any substance; `no` when the row is incidental or the product is about something else.

**The model only adds.** A `yes` turns every `open = "label"` claim of that label into
`single_ingredient` to its candidates. `no`, `unsure` and an answer that still fails its check after
the controller's retries leave the rules' answer. A claim the rules already attributed
(`named_in_claim` on that label) is not touched.

## Model

**Qwen, local, through `QwenController`**, with the extraction's server settings (spec 0001). It is
the model the question was measured on, it passes, and it uses no subscription quota. The full run is
about 10,700 short prompts (about 2 hours on the RTX 3090 Ti). Claude passes too, with lower recall
(below), and is not wired in.

## What the attribution records

`ClaimAttribution` (spec 0009) gains one field:

```python
    decided_by: str = "rule"  # "rule" | "model": "model" only when this check changed it
```

A checked attribution keeps `open = "label"` and its `candidates`, so what was asked stays visible;
`decided_by = "model"` tells a reader the `single_ingredient` came from the model, not the rule
(spec 0010 Q-F asks for that provenance).

## Flow

```
caller (script or notebook)
  atts     = attribute(rows, records)          # spec 0009, no model
  checked  = run_check(atts, records)          # this spec
```

```python
# engine/services/ingredient_attribution/check.py
def run_check(attributions: list[ClaimAttribution], records: list[dict],
              on_progress: Callable[[Progress], None] | None = None) -> list[ClaimAttribution]:
    """Ask the model about every `open = "label"` label once; apply its `yes` answers."""
```

- One prompt per label, whatever its number of claims; a label with no open claim is not asked, and
  no open label means no model is created.
- Returns every attribution, in input order.
- A label with no record raises `KeyError`; a model that cannot be readied raises `ModelUnavailable`.
- Saves nothing (Q-A). `CONTROLLER`, the module's controller factory, is what tests replace.

The full run (`docs/spec-0014-full-run.py`) calls it in chunks of 1,000 labels and writes each chunk's
checked attributions to `attribution_check/full/chunk_NNN.jsonl` under the run as it finishes, so it
resumes after a stop, and emails when done.

## Evidence

**Round 2 (2026-12-08).** A seeded sample of 200 open labels, then a holdout of 200 more drawn after
the prompts were frozen. Every case was read in conversation by Claude, blind to the models' answers
(`reference_label.json`, `reference_label_holdout.json`; not yet reviewed by the user). A model passes
when at least 98% of the attributions it adds are right, the precision spec 0009's rules meet.

| model | adds | right | precision | 95% lower bound | recall |
|---|---:|---:|---:|---:|---:|
| **Qwen** | 382 | 380 | **99.5%** | **98.4%** | 98.4% |
| Claude (Sonnet 5.5, 10 cases a call) | 357 | 357 | 100% | 99.2% | 92.5% |

Of the 400 cases, the reference holds 386 `yes`, 10 `no`, 4 `unsure`. Qwen said `no` to all 10 and
added 2 of the `unsure` ones ("Bi-Carb Formula", whose sodium is a Nutrition Facts line; a
Lactobacillus and Bifidobacterium blend grouped "Lactobacillus (mixed)"). It was 99.5% on both halves.
Claude answers `unsure` on brand names it cannot place ("Formula SF722", "Qin Jiao"). Saying `yes` to
every label would be 96.5% right: the model earns the bar by its `no`s.

**Full run (2026-12-08, acceptance 5).** 10,657 labels had at least one open claim (the 10,746 of
spec 0009's table less 89 whose claims are all `named_in_claim`). Qwen answered `yes` on 9,918 of them
(93.1%, round 2: 95.5%), moving 32,977 of 36,250 open claims to `single_ingredient`. No errors in
`run.log`; 1 h 33 min. Read in conversation (seed 20261209, reference unreviewed): **30 of 30 `yes`
labels right** (0 wrong; with 30 labels that rules out only a large failure, upper bound 11.6%). In a
random 100, 11 were not `yes`: 5 right `no`s (incidental Iron, Potassium, Vitamin C rows; a "Probiotic
Gummies Plus Fiber", which the prompt's "fiber + probiotic" rule makes `no`), 2 `unsure` (a "Rice Fiber
First" proprietary blend; Crominex 3+, a Chromium row with Capros and Shilajit nested), 4 missed `yes`s
(Niu Bang Zi → burdock seed, Nobiletin → Citrus aurantium, ProCBD → hemp extract, "Dream & Lean" →
Collagen), so recall is about 96% against round 2's 98.4%. The lower yes rate therefore comes
from misses, not from wrong attributions; misses leave the rules' answer. Where the misses cluster
(chunk 1, ids 24431–45746, 146 not-`yes`; most are right `no`s on whey shakes whose one row is Calcium):
CBD products whose row is hemp oil (22 "Plus +CBD Oil" labels) and Sanskrit and pinyin names
("Gokshura"). (HA products whose row is BioCell Collagen are right `no`s by the prompt's nested-row
rule, as the user's review of 2026-12-09 pointed out.) The attributions pass acceptance 5. The
output records `decided_by` only, so `no`, `unsure` and failed answers are not told apart.

**Why round 1 failed.** Same question, nearly the same wording; its reference was Claude's own
answers with 65 disagreements adjudicated, and that reference left many readable brand names `unsure`.
Round 2's reference, read case by case, accepts them.

### The claim question: tried, not applied

`open = "claim"` (7,694 claims, 10,255 claim–candidate pairs): is the candidate what the claim is
about ("strontium and boron assist calcium" → Calcium)? Same method, 400 cases:

| model | adds | right | precision | 95% lower bound | recall |
|---|---:|---:|---:|---:|---:|
| Qwen | 323 | 297 | 92.0% | 89.0% | 96.1% |
| Claude | 289 | 284 | 98.3% (97.3% on the holdout) | 96.4% | 91.9% |
| both agree | 286 | 281 | 98.3% | 96.4% | 90.9% |

Neither clears the bar with confidence. The errors repeat: an active whose name is also a body tissue
or organ ("supports healthy collagen" on a collagen product, "supports thyroid function" with a thyroid
glandular row, "joint cartilage") and an active that is the object of another's action ("raise serum
vitamin d"). Both models fail on the same cases, so agreement does not help. These claims stay
`product_level` with their candidate. Codex was not tried: its sign-in had expired.

**Round 1 (2026-12-07)**, kept as the record: 1,000 cases, the old `unconfirmed` set and 425
`other_named` claims (a set spec 0009 no longer has), Qwen against Claude's answers: 93.7% (506 of 540)
and 97.3% (328 of 337). Data in `attribution_check/`, `v1/`; script
`docs/spec-0014-model-check-experiment.py` and its judge prompt
`engine/repositories/prompts/attribution_check_judge/`, both removed 2026-12-12 and in git at f3edd2a.

## Acceptance

1. `run_check` asks one prompt per label with an `open = "label"` claim and none for any other label;
   with no such label it creates no model. (tests)
2. `yes` → every `open = "label"` claim of that label is `single_ingredient` to its candidates with
   `decided_by = "model"`, `open` and `candidates` kept; every other attribution is returned unchanged
   with `decided_by = "rule"`; the order is the input's. (tests)
3. `no`, `unsure`, or an answer failing its check after the retries → unchanged. (tests)
4. The prompt is the label as it reads (tests), and on the full run the service's prompts equal the
   round-2 cases word for word (checked on the first 40,000 labels: 2,057 of 2,057).
5. On the full run, the yes rate is reported beside round 2's (382 of 400 sample labels, 95.5%), and
   30 random labels the model answered `yes` and all it answered `no` among a random 100 are read in
   conversation; a wrong `yes` rate visibly above round 2's stops the attributions from being used.

## Open questions

- **Q-A: Where the checked attributions are saved.** As spec 0009 Q-C: decided by whoever reads them
  back. The full run's chunks are a run artefact, not that decision.
- **Q-B: A rule for name collisions in the claim question.** A body-tissue or glandular candidate
  (Collagen, Cartilage, Thyroid, Adrenal, Liver) is where both models fail; excluding those from the
  claim question, or asking it differently, might bring a model over the bar. Not tried.
- **Q-C: The reference is unreviewed.** Round 2's reference is Claude's reading; the 14 labels it marks
  `no` or `unsure`, and Qwen's 8 disagreements with it, are the cases a review should start with.
