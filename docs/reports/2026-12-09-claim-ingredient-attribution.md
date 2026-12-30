# Claim → ingredient attribution: results on the full run

- **Date:** 2026-12-09
- **Superseded by:** the [report of 2026-12-19](2026-12-19-ingredient-attribution.md), which also covers NHP
- **Run:** `full214780-r4-2610131822-0` (Qwen's purpose and risk extraction): 196,925 labels with at least one
  claim, 821,764 claims
- **Method:** spec [0009](../specs/0009-claim-ingredient-attribution/0009-claim-ingredient-attribution.md) (rules) and spec
  [0014](../specs/0009-claim-ingredient-attribution/0014-attribution-model-check.md) (a model for one case the rules leave open)
- **Checked by:** Claude reading samples case by case, and a human review of 64 labels on 2026-12-09. The
  human review is a careful non-expert reading, not a gold standard.

## In short

Every extracted claim belongs to its product. This step adds a link from a claim to an ingredient, but only where
the label itself says which ingredient the claim is about.

- **259,869 claims (31.6%) now reach an ingredient**, on 92,040 labels (46.7%), for 2,218 distinct ingredients.
- **561,895 claims (68.4%) stay on the product only.** The label doesn't say which of its ingredients they are
  about ("supports joint health" on a five-ingredient formula), and guessing would put general knowledge in the
  graph, not what the label says.
- **The rules are precise when checked by Claude:** at most 1 wrong in each check of 113 or more claims or labels. The model step
  scored 99.5% when Claude checked it; the human review accepted 26 of 30 of its answers.
- **One open decision affects everything:** whether general cautions ("consult a physician if pregnant or
  nursing") should become ingredient risks. Spec 0009 decided yes in October; the human review said no for the
  labels where such a caution is the only claim.

## How a claim gets an ingredient

Each claim goes through three questions, in order. The first that applies decides.

1. **Single ingredient.** After dropping Nutrition Facts lines (calories, fat, sugar, sodium) and opening blends,
   the label has one active ingredient. Every claim on the label goes to it.
   - **By rule** when the product's name names that ingredient ("Milk Thistle 150 mg", "D3 5000 IU", "CoQ10").
   - **By the model** (local Qwen) when the name doesn't ("Kelp" → iodine, "Shan Zha" → hawthorn, a brand name such
     as "Formula 183" → glucosamine). The model is asked one question per label: *is the product this
     ingredient?* Only a "yes" attributes anything.
2. **Named in the claim.** The label has several ingredients, and the claim names one of them where the rule can
   be sure: anywhere in a risk claim ("consult a doctor before taking iron"), at the start of a purpose claim
   ("calcium and vitamin d help build strong bones"). An ingredient named only as something absorbed or produced
   doesn't count: "vitamin d helps calcium absorption" goes to vitamin D only.
3. **Product level.** Anything else stays on the product.

## Results

| How the claim got its ingredient | purpose | risk | all claims | share |
|---|---:|---:|---:|---:|
| Single ingredient, by rule | 99,083 | 95,838 | 194,921 | 23.7% |
| Single ingredient, by the model | 18,781 | 14,196 | 32,977 | 4.0% |
| Named in the claim | 10,005 | 21,966 | 31,971 | 3.9% |
| **Attributed to an ingredient** | **127,869** | **132,000** | **259,869** | **31.6%** |
| Product level only | 338,761 | 223,134 | 561,895 | 68.4% |
| **All claims** | **466,630** | **355,134** | **821,764** | |

- Single-ingredient labels: 61,713 confirmed by rule, 9,918 more by the model.
- Risk claims reach an ingredient more often than purpose claims (37.2% against 27.4%). A risk claim usually names
  what it warns about ("iron can be harmful to children"); a purpose claim on a formula usually speaks for the
  whole product.
- Of the 2,218 ingredients, 1,294 get 10 or more claims. The most frequent are vitamin D (9,534 claims), iron
  (8,779), melatonin (7,750), magnesium (7,108) and caffeine (6,269). An ingredient is DSLD's ingredient group; 260
  of the 2,218 are ungrouped DSLD ingredients known only by name.

### Still open

Two sets of claims carry an ingredient as a *candidate*, which the label suggests but doesn't settle. Candidates are
never attributed.

- **3,273 claims on 739 labels** that are one ingredient by their rows, where the model didn't say yes.
- **7,694 purpose claims** that name an ingredient later in the sentence, where it may be the subject or only an
  object: "strontium and boron assist calcium". Neither Qwen (92.0% right) nor Claude (98.3%, lower bound 96.4%)
  reached the 98% bar on this question, so they stay as they are.

## How precise each step is

The bar for every step is the same: at least 98% of the attributions it adds are right.

| Step | Claims | How it was checked | Result |
|---|---:|---|---|
| Single ingredient, by rule | 194,921 | 360 random labels read by Claude, then 120 more for the looser name matches | 0 of 360 to the wrong ingredient; 119 of 120 |
| Named in the claim, risk | 21,966 | Matches read by Claude | 113 of 113 right |
| Named in the claim, purpose | 10,005 | Matches at the start of the claim read by Claude, 100 of them held out | 182 of 183 right |
| Single ingredient, by the model | 32,977 | 400 labels read by Claude, 200 of them drawn after the prompt was frozen | 380 of 382 yes answers right (99.5%) |
| | | 30 random yes answers from the full run, read by Claude | 30 of 30 |
| | | The same 30, human review | 26 of 30 |

**Known errors the rules keep.** On a single-ingredient label, a claim about something else still goes to the
ingredient ("contains xylitol which is harmful to pets" on a melatonin gummy): Claude found 94 such claims, 0.05% of
the 194,921. DSLD's own grouping mistakes pass through as well: a "Flixweed" row grouped as senna stays grouped as
senna.

## The human review

On 2026-12-09, 64 labels were reviewed blind: each answer was given before seeing Qwen's or Claude's. They were the
30 random yes labels above, 11 labels Qwen didn't say yes to (from a random 100), 3 examples of labels Qwen seemed
to miss, and 20 labels from the earlier check where Claude's reading wasn't yes or Qwen disagreed with it.

**The 30 random yes answers: the reviewer accepted 26.** The 4 rejections:

- **3 labels whose only claim is a general caution:** Lai Fu Zi (radish seed), GlucoFit (banaba), and P-5-P
  (vitamin B6), with claims such as "consult a physician before using during pregnancy". The reviewer's notes say
  the reason: "only has a general warning". The product is that ingredient; the objection is to the claim itself.
- **1 blend of probiotic species:** "Acidophilus With Lactis", whose one row is a Lactobacillus blend. The reviewer
  also rejected a second label of this kind ("Acidophilus And Bifidum"), which Qwen had accepted. This is the one
  error type the review found in Qwen's yes answers.

**Labels Qwen missed, confirmed by the reviewer:** CBD oils whose row is hemp oil or hemp extract (4 labels), Niu Bang
Zi (burdock seed), Gokshura (tribulus), and a coconut oil whose row is MCT. A miss costs nothing in precision: the
claims stay on the product.

**Where the reviewer corrected Claude:** two "Hyaluronic Acid" products whose row is BioCell Collagen (the model's
rules say no when the name only matches a nested row, so Qwen was right), and "Isoflavone 100", whose row DSLD
grouped as whey protein: attributing it would put isoflavone claims on whey protein.

## Open decisions

1. **General cautions as ingredient risks.** Spec 0009 (Q-A, 2026-10-16) decided that a risk naming a condition
   of the user (pregnancy, nursing, a medication, a disease) is a real risk of a single-ingredient product, and
   attributes it. The human review rejected labels where such a caution is the only claim. This affects
   far more than the model step: 132,000 attributed risk claims, and 2,788 of the 9,918 model-attributed labels get
   only risk claims. Whatever is decided applies to the rules and the model alike.
2. **Probiotic species blends.** Whether a blend of several bacterial species counts as one ingredient. The review
   says no; the prompt and the rules currently say yes.
3. **The 7,694 "is it the subject?" claims.** Untried ideas are in spec 0014 (Q-B).
4. **Saving.** The attributions are computed, not stored: the model's answers are a run artefact
   (`attribution_check/full/`), and where the combined output lives is undecided (spec 0009 Q-C).
5. **Mapping to iDISK.** Ingredients are DSLD groups. Mapping them to iDISK's DSIs is the next step and out of
   scope here.

## Reproduce

- Rules: `engine/services/ingredient_attribution/` (`attribute`); notebook 21 reproduces spec 0009's counts.
- Model step: `docs/spec-0014-full-run.py`, output in
  `data/dsld/runs/full214780-r4-2610131822-0/attribution_check/full/`.
- Human review: `docs/spec-0014-review-cases.py` builds the cases; `web/attribution_review/server.py` serves them;
  answers are in `attribution_check/review/reviews.json` under the run.
