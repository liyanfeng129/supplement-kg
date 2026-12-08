# Spec 0009 `single_ingredient`: checked on the full run

- **Date:** 2026-12-07
- **Run:** `full214780-r4-2610131822-0`, every `ok` row with at least one claim (196,925 labels,
  821,764 claims)
- **Reproduce:** `.venv/bin/python docs/spec-0009-single-ingredient-check.py {original|revised} OUT.jsonl 150 SEED`.
  The script holds its own copy of the spec's rules, because the service is not built yet. `original` is the spec
  as written on 2026-10-13. `revised` is the rule below. It prints the counts and writes a random sample of
  confirmed labels. The samples read for this report, with the wrong ones named, are in
  [spec-0009-single-ingredient-check-reviews.json](spec-0009-single-ingredient-check-reviews.json).

## The rule

A label's claims go to its single ingredient, by rule, when both hold:

1. **Its rows are one ingredient.** After dropping Nutrition Facts lines (now with Sodium) and replacing blends
   and headers by what they hold, every active left shares one group (compared without case, spaces or hyphens),
   or is a `TBD` row of one name. Two or more herbs nested under one non-vitamin, non-mineral, non-enzyme row
   are a blend.
2. **Its name names that ingredient**: the whole name, group or alternate name; or the same with spaces and
   punctuation removed ("CoQ10" names "Co Q-10"); or one shared content word, compared singular ("Cloves" names
   Clove; qualifiers such as `extract`, `organic`, `black`, `chinese`, `vitamin` don't count); or a vitamin's
   letter (`D3`, `B-12`, "C Vitamin").

Every claim of such a label goes to the ingredient. A label that is one ingredient but whose name does not
confirm it is attributed claim by claim (`named_in_claim`, else `product_level`). A model for those cases was
tried and dropped (spec 0014, and [below](#a-model-for-the-unconfirmed-cases-tried-and-dropped)).

## Result

| | labels | purpose | risk |
|---|---|---|---|
| **single-ingredient by rule** | **61,713** | **99,083** | **95,838** |
| of which: claims naming an other ingredient, not the ingredient | | 212 | 207 |
| one ingredient, name does not confirm it | 10,746 | 21,207 | 15,998 |
| not single | 123,504 | 343,124 | 241,766 |
| no actives | 962 | 3,216 | 1,532 |

The rule attributes 194,921 claims to a single ingredient, 24% of all claims. That is 85% of the labels whose rows
are one ingredient. (The script prints the 419 other-named claims apart from the rest.)

## How right it is

Every sample was drawn at random from the full run, apart from the labels read in earlier rounds.

| sample | labels read | wrong row | wrong claims |
|---|---|---|---|
| confirmed by the whole name (seed 77) | 200 (624 claims, all read) | **0** | **4** |
| confirmed by a content word or vitamin letter only (seed 505, after the fix below) | 60 | **0** | not read claim by claim |
| the same, before the fix (seed 404) | 100 | 1 | not read claim by claim |
| **not confirmed** (seed 31, the 29 still not confirmed under the final match) | 29 | **2, and 2 unclear** | |

- **The 4 wrong claims** are statements about the product, not the ingredient: three California Proposition 65
  lead warnings, and "contains wheat ingredients" on Selenium Yeast. Proposition 65 warnings are 386 claims on
  confirmed labels. They are boilerplate about the product and belong on the cleaning step's boilerplate list,
  not in attribution.
- **The fix.** In the seed-404 sample, "Black Currant" was confirmed for a "Black Cumin" row by the word
  `black`. Colours and places are now qualifiers. That also unconfirms "Bombay Green" (green coffee), which was
  right. The seed-505 sample was then drawn fresh.
- **Not confirmed:** "Molecular H2" → Magnesium, "L-Arginine" → a "Kyowa Quality" row grouped `Citrulline`;
  unclear: "Snooze & Lose" → Collagen, "Hyaluronic Acid + Chondroitin Sulfate" → BioCell Collagen. The others
  are right, under names the rule cannot read: "Kelp" → Iodine, "Remifemin" → Black Cohosh, "UBQH" → CoQ-10,
  "Niacinamide" → Niacin, "Methylcobalamin" → B12.
- **Earlier errors.** Every wrong single-ingredient label found in earlier rounds fails the name test: under the
  original rule (seed 9), CBD Gummies → Sodium, Pro Whey → Sodium, Probio Mints → *B. coagulans*, H2 Elite →
  Magnesium, CLA 800 mg → Safflower Oil. The 17 wrong lone minerals in the 80-label pool (Whey HD → Calcium,
  Organic Psyllium Fiber → Iron) all failed the whole-name match. Each failure was a label whose name does not
  name its ingredient, which is why the name is the test.
- **DSLD grouping errors** are not attribution errors. "Flixweed" grouped `Alexandrian senna` (seed 505) and
  "Neuro-PS" grouped `phosphatidylcholine` go to the right row, and the row carries its `name` and
  `ingredient_id`. The node is settled by the DSLD → iDISK DSI mapping. A majority-vote regrouping was tried and
  rejected: it would regroup 1,637 labels, nearly all legitimate forms, and it misses unique names.

## Singular and space-free matching

Labels like "Cloves" (row grouped `Clove`), "CoQ10 100 mg" (`Coenzyme Q10`) and "Phosphatidyl Serine"
(`Phosphatidylserine`) were left unconfirmed only by spelling. Comparing content words in the singular, and terms
without spaces against runs of up to four words of the name, confirms 272 more labels. A random 120 of the 260
outside the check set were read; one was wrong, "Gummy Vitamins Orange Flavor" → Vitamin C, confirmed by the word
`vitamin`. That was a hole in the rule before this change too, so `vitamin` and `mineral` are now qualifiers, and
a vitamin is matched by its letter only, in either order ("C Vitamin 1000 mg"). After that fix the other 119 are
right, and Claude answered yes on all 12 that were in the model check set. The fix unconfirms 7 labels: six
"Mineral Drink" labels whose only row is "total Mineral content", and one named "Vitamin".

## A model for the unconfirmed cases: tried and dropped

Local Qwen was asked whether an unconfirmed label is that ingredient's product, and whether an other-named claim
is about the ingredient. Claude answered the same 1,000 cases blind (575 labels, all 425 such claims under the
matching of the time). Qwen's added attributions were right, by Claude, on 506 of 540 labels (93.7%) and 328 of
337 claims (97.3%), both under the 98% the rule meets. See spec 0014.

## What the rule replaced

Earlier in this check I added four narrow rules, one per failure found. The name test covers each of them more
simply:

| narrow rule | evidence then | now |
|---|---|---|
| a lone mineral on a Nutrition Facts label needs its name on the product | caught 17 of 17 wrong in an 80-label pool, lost 3 right | a special case of the name test; the 3 right ones ("Liquid Cal-600", "Bio-Mag", "CALM") go to the model |
| a row the product names is kept from under a panel line | 52 labels gained, 2 split | dropped; those labels (Vitargo, Xylitol Mints) are `no actives` or go to the model |
| "contains <other ingredient>" claims go to the product | 94 of 94 were composition statements | all 425 claims naming an other ingredient go to the model instead, because no wording rule separated the rest (a leading-subject rule was right on only about 10 of 21) |
| groups whose words the row and name don't share go to the model | 7,474 labels, 2–3 in 80 wrong groups | dropped: a wrong group is DSLD's, settled by the DSI mapping |

The other changes from this check stay, each with its evidence:

- **Sodium is a Nutrition Facts line.** Under the original rule 465 labels were single-ingredient to Sodium; a
  random 12 were all wrong (xylitol gum, protein powders, CBD gummies), and so were "Sodium D-Aspartate" and
  "Sodium BHB".
- **`TBD` is no group.** Read as a group, 483 labels went to one meaningless node and 13 labels joined two
  different `TBD` actives. Of 25 labels whose only active is `TBD`, all 25 were right about the row, so a `TBD`
  row is one ingredient by its name.
- **Two or more herbs nested under one row are a blend.** All 79 single-ingredient labels with that shape were
  read: 72 are mixtures (Osha root syrups, Digestive Bitters, Neuro-PS Gold with ginkgo and gotu kola). The 7
  others are a vitamin or enzyme over its sources (Vitamin C over acerola and rose hip), which is why those are
  exempt.
- **Group spelling.** 4 labels were split only by "Alpha Lipoic Acid" against "Alpha-Lipoic Acid".

## Original rule, for the record

Under the rule as written on 2026-10-13, 150 random single-ingredient labels (seed 9) had 5 wrong (19 of 501
claims, 3.8%): 309295 CBD Gummies → Sodium (4 claims), 6532 Pro Whey → Sodium (10), 41464 Probio Mints →
*B. coagulans* (2 isomalt claims), 247995 H2 Elite → Magnesium (1, molecular hydrogen), 270298 CLA 800 mg →
Safflower Oil (2). None of the five passes the name test.
