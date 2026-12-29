# Ingredient attribution: which ingredient is a claim about?

- **Date:** 2026-12-19; NHP updated 2026-12-27, after its claims were cleaned
- **Data:** two sources
  - **DSLD:** US supplement labels. Claims come from run `full214780-r4-2610131822-0` (Qwen's purpose and risk
    extraction): 821,764 claims on 196,925 labels.
  - **NHP:** Canadian licences, as published in iDISK 2.0. Claims are the sentences of the Purpose and Risk fields:
    378,548 claims on 63,496 products, after [cleaning](#nhp-claim-extraction-the-new-cleaning).
- **Method:** specs [0009](../specs/0009-claim-ingredient-attribution/0009-claim-ingredient-attribution.md) (DSLD rules),
  [0014](../specs/0009-claim-ingredient-attribution/0014-attribution-model-check.md) (DSLD model step) and
  [0010](../specs/0009-claim-ingredient-attribution/0010-nhp-claim-ingredient-attribution.md) (NHP)
- **Checked by:** Claude, reading random samples case by case. A human reviewed 64 DSLD labels and 4 NHP sentences.
- **Replaces:** the [report of 2026-12-09](2026-12-09-claim-ingredient-attribution.md), which covered DSLD only. The DSLD
  counts are unchanged.

## In short

A claim is printed on a product, but the knowledge graph needs to know which **ingredient** it is about. This step links a
claim to an ingredient only where the source itself says so. Every other claim stays on its product.

| | DSLD | NHP |
|---|---:|---:|
| Claims | 821,764 | 378,548 |
| **Linked to an ingredient** | **259,869 (31.6%)** | **142,345 (37.6%)** |
| Left on the product | 561,895 (68.4%) | 236,203 (62.4%) |
| Products with at least one linked claim | 92,040 (46.7%) | 39,773 (62.6%) |
| Distinct ingredients reached | 2,218 | 2,446 |

- **Most links come from single-ingredient products:** 88% of DSLD's and 87% of NHP's.
- **On products with several ingredients, only 5% of DSLD's and 7% of NHP's claims can be linked.** The
  rest don't say which ingredient they are about.
- **DSLD links are precise:** 99% or more were right in the samples read for each step.
- **NHP links are slightly less precise:** about 97% were right, measured before the cleaning. All the errors found on single-ingredient products come
  from iDISK's own product–ingredient links, not from the rules.
- **The precision figures rest mainly on Claude's reading.** The human review was small, and accepted 26 of 30 model
  answers.

## What the terms mean

| Term | Meaning |
|---|---|
| **Claim** | One purpose ("supports joint health") or one risk ("consult a doctor if pregnant") |
| **Active ingredient** | An ingredient the product is sold for. Nutrition Facts lines (calories, sugar, sodium) and fillers don't count |
| **Attributed, or linked** | The claim is tied to one or more ingredients |
| **Single ingredient** | Basis 1: the product has one active ingredient, so its claims are about that |
| **Named in the claim** | Basis 2: the product has several, and the claim names one or more of them |
| **Product level** | Basis 3: neither applies, so the claim stays on the product |
| **Candidate** | An ingredient the source suggests but doesn't settle. It is recorded, never linked |
| **DSI** | An ingredient entry in iDISK |
| **Precision** | Of the links made, the share that are right |

## Why most claims are left on the product

"Supports joint health" on a product with five ingredients doesn't say which of the five does it. A model could guess from
general knowledge, for example that glucosamine is sold for joints. But the graph would then hold what the model
believes, not what the label says.

So the step favours precision over coverage. For DSLD, a method is used only if at least 98% of the links it adds are right in
a checked sample. NHP reuses DSLD's rules, adapted to licence text, and was measured afterwards. A claim without a link isn't
lost: it keeps its product. Each link also records its basis.

## How it works

Three questions, in this order. The first that applies decides.

```
claim ──► 1. Does the product have one active ingredient? ── yes ──► that ingredient     (single ingredient)
                         │ no
                         ▼
          2. Does the claim clearly name an ingredient? ──── yes ──► every one it names  (named in the claim)
                         │ no
                         ▼
          3. ──────────────────────────────────────────────────────► the product only    (product level)
```

### Question 1: one active ingredient

**DSLD.** A label's ingredient table mixes real ingredients with Nutrition Facts lines and blends, so it is cleaned first:

1. Nutrition Facts lines are dropped, using a fixed list of 18 groups.
2. A blend is replaced by the ingredients inside it.
3. Different forms of one ingredient count as one (two forms of vitamin C).

If one ingredient is left, **the product's name must also name it**. "Milk Thistle 150 mg" passes. A whey shake whose only
remaining row is calcium doesn't, and calcium isn't what the shake is about.

**DSLD, when the name doesn't say it.** Some names are right but unreadable for a rule, such as "AnxioCalm" for
*Echinacea angustifolia*. For these labels a local model (Qwen) sees the name, the ingredient table and up to five claims, and
answers one question: *is the product this ingredient?* Only a "yes" creates links. "No" and "unsure" change nothing.

**NHP.** iDISK links each licensed product to its medicinal ingredients only, with no Nutrition Facts lines or fillers. One
link therefore means one active ingredient, and neither the name check nor the model is needed.

### Question 2: the claim names an ingredient

Names are matched as whole words, including the alternate names each source gives. Finding a name isn't enough, because
the ingredient may only be mentioned:

| Claim | Where the name counts | Reason |
|---|---|---|
| **Purpose** | Only at the start, alone or in a list | "calcium and vitamin d help maintain strong bones" is about both. "Strontium and boron assist calcium" is about strontium and boron |
| **Risk** | Anywhere | A risk that names an ingredient almost always warns about it: "this product contains iron which if taken in excess may be harmful…" |

Three exceptions were added after reading samples:

- **DSLD purposes:** an ingredient named only as something absorbed, produced or kept at a level doesn't count. "Vitamin d
  helps enhance calcium absorption" goes to vitamin D only.
- **NHP risks:** a name inside an example list ("e.g. blood thinners, vitamin E") or right before "deficiency" doesn't
  count. "Zinc supplementation can cause copper deficiency" goes to zinc only.
- **NHP purposes joined by `;`:** a part that continues the one before takes over its ingredient.

An ingredient that a purpose names only later in the sentence, or that an NHP risk names only as an example or a deficiency, is
kept as a candidate. An ingredient ruled out by DSLD's absorption wording isn't.

### NHP only: cutting text into claims

DSLD claims were already picked out by the extraction step. NHP fields are raw licence text, so sentences that aren't claims
are removed first ("keep out of reach of children", "store in a cool place", "use only as directed"). How is
described [below](#nhp-claim-extraction-the-new-cleaning).

| | Sentences before | Removed or joined to another | Kept |
|---|---:|---:|---:|
| Purpose | 216,080 | 28,480 (13.2%) | 187,600 |
| Risk | 276,631 | 85,683 (31.0%) | 190,948 |

### Real examples

| Source | Product | Claim | Result |
|---|---|---|---|
| DSLD | Turmeric Extract | lend support to joint health | Single ingredient, by rule: Turmeric |
| DSLD | AnxioCalm | fast acting relief of stress | Single ingredient, by the model: Echinacea angustifolia |
| DSLD | Super Calcium Plus Magnesium | calcium and vitamin d help build and maintain strong bones | Named: Calcium and Vitamin D |
| DSLD | Joint + | vitamin d helps support normal calcium absorption and bone health | Named: Vitamin D |
| DSLD | Joint Health | supports joint health | Product level |
| DSLD | N.O.S. Nitric Oxide Synthesis Pumped | provides a burst of energy with caffeine to accelerate workout intensity | Product level, with Caffeine as a candidate |
| NHP | Maca Powder | Helps to support emotional aspects of sexual health. | Single ingredient: *Lepidium meyenii* |
| NHP | Eye Care | Zinc supplementation can cause copper deficiency. | Named: Zinc, with Copper as a candidate |
| NHP | Women Multivitamin Gummies | Helps in the absorption and use of calcium and phosphorus. | Product level, with Calcium as a candidate |

## NHP claim extraction: the new cleaning

**In short:** about 1 in 10 of the NHP claims used until 2026-12-27 had a problem, and most often it wasn't a claim at all.
The new cleaning ([spec 0019](../specs/0009-claim-ingredient-attribution/0019-nhp-claim-cleaning.md)) leaves **378,548
claims** of 420,502. In new samples, about 3 in 100 still had a problem, and about 1 in 300 wasn't a claim.

### What was wrong

Claude read 3,000 random claims of the 420,502. 306 had a problem (10.2%); some had more than one:

| Problem | Sentences | Example |
|---|---:|---|
| Not a claim | 161 (5.4%) | "Keep dry." |
| Names an ingredient that isn't linked | 75 (2.5%) | "Ashwagandha is traditionally used …" |
| Badly cut | 46 (1.5%) | "Helps to maintain healthy skinHelps to …" |
| Linked to a wrong iDISK entry | 31 (1.0%) | benzocaine → "4-Aminobenzoic acid" |

### What counts as a claim

The user reviewed 61 cases on 2026-12-22 and set these rules:

- **A risk must name a target:** a condition, a drug or drug class, a population or a side effect. "Do not use if pregnant"
  is a claim. "Consult a doctor if you are taking any medications" isn't: nothing can be drawn from it in the graph.
- **A purpose must say what the product does.** "Promotes bowel movements" is a claim, and so is "source of vitamin C for the
  maintenance of good health". "Antacid." and "Source of vitamin C." aren't.
- **Not claims either:** what the product contains, "if irritation persists, consult a doctor", and anything in French.

Losing some real claims was accepted, because it matters more that the kept ones are real.

### How it cleans

| Step | What it does | Claims left |
|---|---|---:|
| Before | Reviewed list and wording rules | 420,502 |
| 1. Word rules | Cut glued sentences, join "If this occurs, …" to the sentence before, drop more non-claims | 411,649 |
| 2. Qwen | Reads each of the 89,434 distinct sentences that aren't on the reviewed list, and drops those that aren't claims | 387,015 |
| 3. The user's rules | Drop 12,752 more; bring back 4,268 good-health claims that Qwen dropped | **378,548** |

Step 3 drops 7,642 risks without a target, 4,508 French sentences, 570 "irritation persists" lines and 32 bare product types.

| | Purpose | Risk | All |
|---|---:|---:|---:|
| Claims before | 198,302 | 222,200 | 420,502 |
| Claims after cleaning | 187,600 | 190,948 | **378,548** |

1,485 of the 64,981 products are left without any claim.

### How good it is

Claude read 1,500 random kept claims and 500 random sentences that Qwen dropped, all from products it hadn't read before.
The counts are after the user's rules:

| | Count | Share, % |
|---|---:|---|
| Kept, but not a claim | 6 of 1,451 | 0.4 (0.2–0.9) |
| Kept, but badly cut | 12 of 1,451 | 0.8 (0.4–1.4) |
| Dropped by Qwen, but a real claim | 82 of 418 | 19.6 (15.9–23.8) |

- **About 4,000 real claims are lost to Qwen,** roughly 1% of what is kept. Without the user's rules, 39% of its drops were
  real claims.
- **The readings are Claude's and weren't reviewed.** Sentences on the reviewed list were counted as claims. On 40 hidden
  check cases in the review, the user agreed with Claude on 32 (80%).

After the build, Claude read new samples, all from products it hadn't read before:

| | Count | Share, % |
|---|---:|---|
| Kept claims with any problem | 9 of 300 | 3.0 (1.4–5.6), was 10.2 |
| Kept, but not a claim; a second sample, after a last fix | 1 of 300 | 0.3 (0.0–1.8) |
| Newly dropped by the rules, and rightly so | 99 of 100 | 99.0 (94.6–100) |

The last fix came from the first sample: 4 of its 9 problems were warnings without a target, which slipped through because
a plain word such as "exceeded" was missing from the rule's list.

### What changed in the linking

- **88 common names** such as "ashwagandha" were added, because iDISK often has only the Latin name.
- **A list that closes a claim** now names its ingredient: "Helps in tissue formation (vitamin C)."
- **16 mixed-up iDISK entries** such as "oil" are never linked any more.

Claims linked because they name an ingredient rose from 14,918 to 18,554, although there are fewer claims.

## Results

### DSLD

| How the claim got its ingredient | Purpose | Risk | All | Share |
|---|---:|---:|---:|---:|
| Single ingredient, by rule | 99,083 | 95,838 | 194,921 | 23.7% |
| Single ingredient, by the model | 18,781 | 14,196 | 32,977 | 4.0% |
| Named in the claim | 10,005 | 21,966 | 31,971 | 3.9% |
| **Linked to an ingredient** | **127,869 (27.4%)** | **132,000 (37.2%)** | **259,869** | **31.6%** |
| Product level | 338,761 | 223,134 | 561,895 | 68.4% |
| **All claims** | **466,630** | **355,134** | **821,764** | |

What decides the outcome is the kind of label:

| Kind of label | Labels | Claims | Linked | Share linked |
|---|---:|---:|---:|---:|
| One ingredient, and the name says so | 61,713 | 194,921 | 194,921 | 100% |
| One ingredient, but the name doesn't say so | 10,746 | 37,205 | 33,932 | 91.2% |
| Several ingredients | 123,504 | 584,890 | 31,016 | 5.3% |
| No active ingredient | 962 | 4,748 | 0 | 0% |

The model said yes to 9,918 of the 10,657 labels it was asked about (93.1%).

### NHP

| How the claim got its ingredient | Purpose | Risk | All | Share |
|---|---:|---:|---:|---:|
| Single ingredient | 60,138 | 63,653 | 123,791 | 32.7% |
| Named in the claim | 13,442 | 5,112 | 18,554 | 4.9% |
| **Linked to an ingredient** | **73,580 (39.2%)** | **68,765 (36.0%)** | **142,345** | **37.6%** |
| Product level | 114,020 | 122,183 | 236,203 | 62.4% |
| **All claims** | **187,600** | **190,948** | **378,548** | |

Away from single-ingredient products, 18,554 of 254,757 claims are linked (7.3%), against DSLD's 5.3%.

### Which ingredients the claims reach

A claim that names two ingredients makes two links.

| | DSLD | NHP |
|---|---:|---:|
| Claim–ingredient links | 262,359 | 145,783 |
| Distinct ingredients | 2,218 | 2,446 |
| Ingredients with 10 or more claims | 1,294 | 877 |
| Ingredients with one claim | 157 | 324 |
| Share of links held by the 100 most frequent | 64.6% | 66.1% |

| Rank | DSLD | Claims | NHP | Claims |
|---:|---|---:|---|---:|
| 1 | Vitamin D | 9,534 | Fish oil | 4,789 |
| 2 | Iron | 8,779 | Vitamin C | 4,240 |
| 3 | Melatonin | 7,750 | Vitamin D | 3,697 |
| 4 | Magnesium | 7,108 | Calcium | 3,560 |
| 5 | Caffeine | 6,269 | Salicylic acid | 3,331 |

The names are simplified: iDISK lists salicylic acid as "2-Hydroxybenzoic Acid". Salicylic acid
ranks high in NHP because its licences also cover products such as acne washes. So the two lists also reflect which products each
source covers.

The two ingredient counts can't be added up either. DSLD uses its own ingredient groups and NHP uses iDISK entries, and they
haven't been mapped to each other yet.

### What is still undecided

These claims carry a candidate, and nothing is linked to it:

| | Claims | Example |
|---|---:|---|
| DSLD: the model didn't say yes to the label | 3,273 | A label whose only row is incidental |
| DSLD: a purpose names an ingredient later on | 7,694 | "strontium and boron assist calcium" |
| NHP: a purpose names an ingredient later on | 6,232 | "Helps maintain healthy calcium metabolism." |
| NHP: a risk names it only as an example or a deficiency | 596 | "…if you have iron deficiency" |

## How precise it is

In **99.5 (98.1–99.9)**, the rate is **99.5%** and the brackets are its **95% range**: the values the true rate could plausibly
have, given how many cases were read. The [extraction report](2026-11-04-extraction-eval-llm-judges.md#what-the-numbers-in-brackets-mean)
explains the idea. Here the range is calculated exactly from the counts (Clopper–Pearson), because each check is a simple count
of right and wrong. A perfect score still has a range: 30 of 30 only shows that the true rate is above about 88%.

### DSLD

| Step | What was read | Right | Precision, % |
|---|---|---:|---|
| Single ingredient, by rule | Labels read after the last fix | 260 of 260 | 100 (98.6–100) |
| | Labels read before it. The error led to the fix | 99 of 100 | 99.0 (94.6–100) |
| | Labels added later by looser spelling. The error was then fixed | 119 of 120 | 99.2 (95.4–100) |
| | Every claim on 200 of the labels | 620 of 624 | 99.4 (98.4–99.8) |
| Single ingredient, by the model | Labels the model said yes to, in a sample of 400 | 380 of 382 | 99.5 (98.1–99.9) |
| | Of these, labels drawn after the prompt was frozen | 190 of 191 | 99.5 (97.1–100) |
| Named, purpose | Matches used to design the rule | 64 of 65 | 98.5 (91.7–100) |
| | Matches in claims the rule hadn't seen | 118 of 118 | 100 (96.9–100) |
| Named, risk | Matches | 113 of 113 | 100 (96.8–100) |

- **The 4 wrong claims of 624** are about the product, not the ingredient: three California Proposition 65 warnings and an
  allergen line.
- **Missed links are rare on product-level claims:** of 228 read, one named an ingredient that the rules missed. This was read
  before later mentions in a purpose became candidates, so it doesn't cover the 7,694 claims that carry one.

### NHP

Claude read 2,000 sentences, about 333 for each combination of kind and basis, **before** the new cleaning and linking.

| Kind | Basis | Wrong of read | Right, % | What went wrong |
|---|---|---:|---|---|
| Purpose | Single | 10 of 334 | 97.0 (94.6–98.6) | iDISK links the product to the wrong or a too general ingredient ("seal oil" → "oil") |
| Purpose | Named | 20 of 333 | 94.0 (90.9–96.3) | No wrong links. 18 miss an ingredient, 2 hit duplicates in iDISK |
| Purpose | Product level | 21 of 333 | 93.7 (90.5–96.1) | The claim names an ingredient under a name iDISK lacks, or not at the start |
| Risk | Single | 9 of 334 | 97.3 (94.9–98.8) | iDISK's links again (SAMe → L-methionine) |
| Risk | Named | 32 of 333 | 90.4 (86.7–93.3) | An extra ingredient, mostly from example lists and "deficiency" |
| Risk | Product level | 4 of 333 | 98.8 (97.0–99.7) | A name iDISK lacks |

- **Overall, 97.1% (96.0–98.3) of the linked sentences had no wrong ingredient.** This weights the four linked rows by their
  size, and was measured before the improvement below.
- **Risk/named was then improved.** The two exceptions for example lists and deficiencies came from this check. They fix 26 of
  the 32 errors and lose 1 right link. The rule hasn't been measured on a new sample, so 90.4% is the last measured value.
- **The "one link means one ingredient" rule holds.** For 198 random products with one link, Health Canada's own record also
  lists exactly one medicinal ingredient: 198 of 198, 100 (98.2–100). These products are from the 64% that could be matched to
  one licence by name and company.

### The human review

On 2026-12-09 a human reviewed 64 DSLD labels without seeing the model's or Claude's answer first. It is a careful
non-expert reading, not a gold standard.

| Labels | Number | The human's answer |
|---|---:|---|
| Random labels the model said yes to | 30 | **Yes to 26**: 86.7% (69.3–96.2) |
| Labels from a random 100 that the model didn't say yes to | 11 | Not yes to 8, yes to 3 |
| Labels the model seemed to have missed | 3 | Yes to 2 |
| Labels from the earlier check that were doubtful or disputed | 20 | Agreed with the model on 14 |

- **Three of the four rejections** are labels whose only claim is a general caution ("consult a physician before using during
  pregnancy"). The ingredient is right, and the reviewer objected to the claim.
- **The fourth** is a blend of probiotic species, which the reviewer doesn't count as one ingredient.
- Over all 64, the human agreed with the model on 49 and with Claude on 52. These aren't general agreement rates, because many
  of the labels were chosen for being difficult.

The NHP review was started, but only 4 sentences were answered. It led to cutting purposes at `;`, but it says nothing about
precision.

## What was tried and not used

| Idea | Result | Decision |
|---|---|---|
| Use iDISK's product–ingredient links for DSLD too | They cover under 1% of the labels and are often incomplete | Use the label's own ingredient table |
| DSLD: one ingredient row is enough, without the name check | 5 of 150 labels wrong, such as CBD Gummies → Sodium | Require the name |
| Link a purpose to an ingredient named anywhere in it | Only 86.8% of the later matches were right | Only the start counts; the rest are candidates |
| Ask a model about those later matches | Qwen 92.0 (88.4–94.7), Claude 98.3 (96.0–99.4) | Not used: Qwen is under 98%, and Claude got 97.3% on new cases |
| NHP: use DSLD's name check and model | Held back right products: the name confirmed only 18,225 of 36,743 | Withdrawn after the Health Canada check |

## What the results say

1. **Single-ingredient products carry this step.** They give 227,898 of DSLD's 259,869 links and 123,791 of NHP's 142,345.
2. **The limit is the source text, not the method.** On products with several ingredients, about 95% of claims don't clearly
   name one. Even if every remaining candidate were linked, DSLD's share would only rise from 31.6% to about 33%.
3. **Two very different sources give a similar picture.** One is marketing text from US labels and the other is
   regulated Canadian licence text, yet only 5.3% and 7.3% of claims are linked on their other products.
4. **Simple rules were enough for most of it.** A model decides 12.7% of DSLD's links and none of NHP's,
   where it only helps to remove sentences that aren't claims.
5. **Being named isn't the same as being the subject.** This was the main source of errors in both sources, and neither model
   solved it reliably.
6. **For NHP, the ingredient data is now the weak point.** All 19 errors found on single-ingredient products come from iDISK's
   links.

## Limits

- **Claude did most of the checking,** and also helped to write the rules. The samples were random, and some were held out, but
  this isn't an independent evaluation. The human review is small.
- **Not every step is proven to be above 98%.** All DSLD steps reach 98% in the samples, but the ranges for "named in the claim"
  go down to about 97%, because only 100 to 200 matches were read. NHP is below 98% on single-ingredient products, and on
  risks that name an ingredient.
- **The model's 99.5% depends on the reference used.** In a first round, with nearly the same question, Qwen scored 93.7%. That
  reference was Claude's own model answers, which left many readable brand names as "unsure". For the second round, Claude read
  every case one by one and accepted those names. The human review's 86.7% is the only figure for this step that doesn't rely on
  Claude.
- **Errors from earlier steps are inherited.** Precision here means that the ingredient is right for the claim as extracted. The
  extraction itself was rated 88–94% precise for purposes and about 94% for risks.
- **Claims about something else on a single-ingredient label** still go to the ingredient ("contains xylitol which is harmful to
  pets" on a melatonin gummy). 94 such claims were found, 0.05% of those linked by rule.
- **Some ingredient entries are wrong at the source.** DSLD groups a few ingredients wrongly, and iDISK merges different
  substances in one entry ("oil") or splits one substance into two (coenzyme Q10).
- **A link isn't evidence of an effect.** It says that the label or licence makes this claim about the ingredient, not that the
  claim is true.

## Open decisions

1. **General cautions.** "Consult a physician if pregnant" is currently linked to the ingredient of a single-ingredient product.
   The human review rejected labels where this is the only claim. **Proposed:** keep the link, and let the later step that
   separates adverse reactions from cautions handle them. That step has no spec yet.
2. **Probiotic species blends.** They currently count as one ingredient. **Proposed:** follow the human review and treat them as
   several. The size of this change hasn't been measured.
3. **Storage.** The links are computed when needed, not saved as a dataset.
   [Spec 0018](../specs/0015-claims-to-triplets/0018-merged-claims-table.md) proposes one table for all sources.

## How to reproduce it

- **All numbers on the full data, the 95% ranges and the human review counts:**
  `.venv/bin/python docs/ingredient-attribution-report.py` (about a minute).
- **The new NHP cleaning:** `docs/spec-0019-acceptance-check.py` runs the built code (about 20 seconds);
  `docs/spec-0019-decisions-check.py` gives the claims left after each step and the readings. The 3,000 sentences are measured by `docs/spec-0019-nhp-cleaning-check.py`.
- **Code:** [`engine/services/ingredient_attribution/`](../../engine/services/ingredient_attribution/): `attribute` (DSLD rules),
  `run_check` (DSLD model step) and `attribute_nhp` (NHP); [`engine/services/nhp_cleaning/`](../../engine/services/nhp_cleaning/)
  cuts and cleans the NHP text.
- **Independent check of the DSLD rules:** a second implementation, outside the repo, gives the same result on all 821,764
  claims (rerun 2026-12-19). It also gives the "kind of label" table.
- **Model:** Qwen3.8-27B, 4-bit (Unsloth UD-Q4_K_XL), run locally on llama.cpp; prompt `acfe5e6b2115f26a`. Claude was compared
  as `claude-sonnet-5-5`. The full model run took 1 h 33 min.
- **Where each check is recorded:**

  | Check | Source |
  |---|---|
  | DSLD, single ingredient by rule | [spec-0009-single-ingredient-check.md](../spec-0009-single-ingredient-check.md), with the label ids |
  | DSLD, named in the claim | Spec 0009, "Attribution, per claim". The samples are in `~/attr-probe/`, outside the repo |
  | DSLD, model step | Spec 0014, "Evidence"; answers in `attribution_check/round2/` under the run |
  | DSLD, human review | `attribution_check/review/` under the run |
  | NHP, 2,000 sentences | Spec 0010, "2,000-sample check" |
  | NHP, new cleaning | Spec 0019; Claude's readings in `data/nhp_attribution_check/qwen_claim/full/`, the user's in `data/nhp_screen_review/` |
  | NHP, Health Canada | Spec 0010, "One link is one ingredient"; data in `data/nhp_attribution_check/health_canada/` |
