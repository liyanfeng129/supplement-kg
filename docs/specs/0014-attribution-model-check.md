# Attribution model check: a model decides what spec 0009's rules leave open

- **Status:** withdrawn 2026-12-07; not built. The experiment below ran on a check set of
  1,000 cases judged by Claude: Qwen's added attributions were right on 506 of 540 labels
  (93.7%, question 1) and 328 of 337 claims (97.3%, question 2), both under the 98% bar.
  Spec 0009 now decides everything by rule: a confirmed single ingredient takes every claim
  of its label (the `other_named` exception is gone), an unconfirmed label goes claim by
  claim through `named_in_claim`, and the rest is `product_level`. Kept as the record of what
  was tried; data in `data/dsld/runs/full214780-r4-2610131822-0/attribution_check/`, script
  `docs/spec-0014-model-check-experiment.py`.
- **Date:** 2026-12-07
- **Scope:** `engine/services/ingredient_attribution/` (spec 0009's `attribute` marks the
  cases; new `check.py` with `run_check`; `schema.py` gains two fields), new prompt folder
  `engine/repositories/prompts/attribution_check/` (`prompt.md`, `checks.py`, `parse.py`),
  new `tests/test_ingredient_attribution_check.py`, a notebook to run it.

Governed by ADR 0002 (latest version) and ADR 0003. Builds on spec 0009.

Out of scope: `product_level` claims on multi-ingredient labels (spec 0009 keeps them on the
product on purpose: the label does not say which ingredient), `named_in_claim`, NHP (spec
0010), and mapping DSLD ingredients to iDISK DSIs.

## Why

Spec 0009's rules attribute a claim to a single ingredient only where they are near certain:
the label is one ingredient by its rows **and** its name names that ingredient. On the full run
that is 61,448 labels and 193,545 claims. Of 360 random labels read, none went to the wrong
row, and on 200 read claim by claim, 620 of 624 claims were right
([report](../spec-0009-single-ingredient-check.md)).

What the rules cannot settle, they leave unattributed and mark:

| set | what the rules see | size (full run) | what a reader finds there |
|---|---|---|---|
| **`unconfirmed`** | one ingredient by its rows, but the name does not name it | 11,011 labels, 38,156 claims | about 9 in 10 are that ingredient's product under a name the rule cannot read ("Kelp" → Iodine, "Remifemin" → Black Cohosh, "UBQH" → CoQ-10); the rest are wrong rows ("Whey HD" → Calcium, "Molecular H2" → Magnesium) |
| **`other_named`** | a claim on a confirmed label names an other ingredient, not the ingredient | 425 claims | about 17 are about the other ingredient ("xylitol is harmful to pets"); the rest are about the ingredient ("fish oil provides omega 3s" on an omega-3) |

Telling these apart needs to know what a name or a substance is. That is what the model is
asked, and only here.

## The two questions

Each question gives the model only what the label says, and asks for a closed answer.

**1. Is the product this ingredient?** (`unconfirmed`, one per label)
Given the product name, the ingredient rows (Nutrition Facts lines marked as such), the other
ingredients and up to five of its claims: is the product's own ingredient the one in the row
(by any name, form or source of it), or is the row only a line of a product that is about
something else?
Answer: `main: yes`, `main: no` or `main: unsure`.
`yes` → the label is single-ingredient. Its claims are attributed as spec 0009's
`single_ingredient` basis says, and a claim naming an other ingredient and not the ingredient
is asked question 2.

**2. Is the claim about the ingredient?** (`other_named`, one per claim)
Given the product name, its single ingredient (name and group), its other ingredients, and the
claim: is the claim about the ingredient, or about something else on the label (an other
ingredient, the capsule, the product as a whole)?
Answer: `about: ingredient`, `about: other` or `about: unsure`.
`ingredient` → the claim is `single_ingredient`.

**The model only adds.** The rules' output stands as it is, at its measured precision. A model
answer can only turn a marked `product_level` or `named_in_claim` attribution into
`single_ingredient`, to the one ingredient the rows already give. `no`, `other`, `unsure`, an
answer that still fails its check after the controller's retries, and a model that is not
available all leave the rule's answer.

## Model

**Qwen, local, through `QwenController`**, with the extraction's server settings (spec 0001;
4 slots). About 11,400 short prompts, each a few hundred tokens with a one-line answer, and no
subscription quota. Claude or Codex (spec 0012) can take the same prompts through their
controllers if the check set shows Qwen falls short. The service takes the controller as a
choice, the way `run_judge` does.

The prompt folder holds the system prompt for both questions (`prompt.md`). `checks.py`
accepts only the closed answers above, one line, and `parse.py` reads them. The controller
retries a failed check as it does for the extraction.

## What the attribution records

`ClaimAttribution` (spec 0009) carries two fields for this:

```python
    check: str | None        # "unconfirmed" | "other_named": set by `attribute`; None otherwise
    decided_by: str          # "rule" | "model": "model" only when a model answer changed it
```

`run_check` asks the questions for the marked attributions and returns the list with the
model's answers applied. `decided_by` keeps the difference visible downstream, as spec 0010
Q-F asks for provenance.

## Flow

```
caller (notebook)
  atts     = attribute(rows, records)                         # spec 0009, no model
  checked  = run_check(atts, records, model="qwen")           # this spec
```

```python
# engine/services/ingredient_attribution/check.py
def run_check(attributions: list[ClaimAttribution], records: list[dict],
              model: str = "qwen") -> list[ClaimAttribution]:
    """Ask the model about the marked attributions; apply the answers that add an ingredient."""
```

- One question per case: question 1 per label, question 2 per claim.
- Returns every attribution, in the input order. Unmarked ones are returned unchanged.
- Saves nothing (spec 0009 Q-C).

## Before the full run: the check set

The model's answers are applied only once they are measured on a hand-checked set, labelled in
conversation by Claude and reviewed by the user, the way spec 0011 labelled its sets:

| question | check set | the model passes when |
|---|---|---|
| 1 | 150 labels drawn from `unconfirmed`, plus every wrong label found in the checks so far (Whey HD, CBD Gummies, Molecular H2, H2 Elite, CLA 800 mg, the Kyowa L-Arginine, …) | of the labels it says `yes`, at least 98% are that ingredient's product |
| 2 | all 425 `other_named` claims | of the claims it says `ingredient`, at least 98% are |

98% is the bar the rules' own output meets (620 of 624 claims, 0 of 360 labels). A model
answer below it would lower the attributions' precision, so a question whose check fails is
not applied, and its cases stay unattributed.

## Acceptance

1. `attribute` marks exactly the two sets above. On the full run it gives the counts in
   [Why](#why). Unmarked attributions have `check = None`, and every attribution
   `attribute` returns has `decided_by = "rule"`.
2. Question 1 `yes` → every claim of the label is `single_ingredient` to its ingredient with
   `decided_by = "model"`, except the claims naming an other ingredient and not the
   ingredient, which are asked question 2. `no` or `unsure` → unchanged.
3. Question 2 `ingredient` → `single_ingredient`, `decided_by = "model"`; `other` or
   `unsure` → unchanged.
4. An answer that fails its check after the retries, or a model that is not available,
   leaves the attribution unchanged.
5. A label is asked question 1 once, whatever its number of claims.
6. The check set is labelled, the model is run on it, and the rates in
   [Before the full run](#before-the-full-run-the-check-set) are reported. Only questions that
   pass are applied on the full run.

## Open questions

- **Q-A: Where the checked attributions are saved.** As spec 0009 Q-C: decided by whoever
  reads them back.
