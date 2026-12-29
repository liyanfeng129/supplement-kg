# Claim → ingredient attribution: which claims the label ties to an ingredient

- **Status:** accepted 2026-12-08
- **Date:** 2026-10-13; revised 2026-12-07 after the full-run check
  ([report](../../spec-0009-single-ingredient-check.md)): a rule attributes a single ingredient
  only when the product's name confirms it, and leaves the rest to a model (spec 0014);
  Sodium joins the Nutrition Facts list, `TBD` is no group, unmarked blends are expanded.
  Revised again 2026-12-07 after a stratified check of `named_in_claim` (430 claims, then 60
  held out): in a purpose claim, an active named as what is absorbed, taken up, produced or
  deposited is not what the claim is about (Q-E).
  Revised a third time 2026-12-07: no model step. A model check of the cases the rules left
  open (spec 0014) measured below its bar, so the rules decide everything: a confirmed single
  ingredient takes every claim of its label, any other label goes claim by claim through
  `named_in_claim`, and the rest is `product_level`.
  Revised a fourth time 2026-12-08, in review before building: a purpose claim's match is
  sure only in the claim's opening run of actives, and a later match attributes nothing; the
  object rule gains Q-E's `levels`, `level`, `status` and `stores`; every attribution says
  which step left it open (`open`, `candidates`), for a model step later (Q-F).
  Revised a fifth time 2026-12-29: a letter and its number match joined or apart ("vitamin b 6" is
  `Vitamin B6`), in purpose claims and in the product's name. See
  [Two spellings of a code](#two-spellings-of-a-code).
- **Scope:** new `engine/services/ingredient_attribution/` (`service.py`, `schema.py`,
  `nutrition_facts.txt`, `qualifiers.txt`), `engine/services/dsld_cleaning/service.py`
  (module-level `normalise`), new `tests/test_ingredient_attribution.py`, ADR 0002 "Structure
  today" (gains `services/ingredient_attribution/`), a notebook cell for acceptance 11.
  `qualifiers.txt` is the `QUALIFIERS` list of `docs/spec-0009-single-ingredient-check.py`,
  copied verbatim, one word per line.

Governed by ADR 0002 (latest version) and ADR 0003. Reads what ADR 0001's extraction
writes; changes nothing about the extraction, its prompt or its `config_hash`.

Out of scope: saving the attributions (see [Open questions](#open-questions)), mapping
ingredients to iDISK concepts, and attributing product-level claims. No model runs here.
The output marks every open case (Q-F); spec [0014](0014-attribution-model-check.md) reads
those marks after `attribute` and lets a model decide the `"label"` set.

## Why

A purpose/risk row belongs to a **product** (`dsld_id`). The knowledge graph wants
claims on **ingredients** too. The raw DSLD record lists the product's ingredients
(`ingredientRows`), but a claim says which ingredient it is about only sometimes.
Measured on the 4,044 claims of run `gold1000-r4-2610130950-0`:

| basis | purpose | risk |
|---|---|---|
| `single_ingredient`: the label has one active ingredient | 669 (28%) | 568 (34%) |
| `named_in_claim`: several actives, the claim names one or more | 114 (5%) | 109 (6%) |
| `product_level`: several actives, the claim names none | 1,571 (67%) | 1,013 (60%) |

For the first two the label itself says which ingredient: there is only one, or the
claim names it. Those are attributed by rule here. For the third the label does not
say, and an attribution would come from a model's general knowledge rather than the
label, so they stay on the product. The basis travels with every attribution, so a
reader can always tell the two apart.

### Why not iDISK's `has_ingredient`

iDISK 2.0 links products to ingredients (`dsp_dsi.csv`), but it cannot stand in for
`ingredientRows` on DSLD labels ([spot check](../../dsp-dsi-dsld-spot-check.md),
2026-09-19):

- **Coverage.** Only 2,156 of its 317,062 links lead to a DSLD label, covering 1,477
  label ids, under 1% of the 214,780 in the full run.
- **Completeness.** The DSLD-sourced links are often incomplete: "Resveratrol 500 mg"
  links only Grape, though the label also lists Japanese knotweed and quercetin; a
  "Best L-Tryptophan 500 mg" product links a vitamin B6 form but not L-tryptophan. The
  NHP-sourced links in the same check matched the label (8 selected products, not a
  random sample).
- **It says what a product contains, not what a claim is about.** At best it gives
  the `single_ingredient` basis; it does not settle a `product_level` claim.

For NHP products the links are the right source: they hold medicinal ingredients only,
so a product with exactly one link is a single-ingredient product (36,860 of them).
Spec [0010](0010-nhp-claim-ingredient-attribution.md) attributes NHP Purpose and Risk
that way.

## In short

Every claim already belongs to its product: the purpose/risk row is keyed by
`dsld_id`. This spec only adds a link to an ingredient where the label supports one.
Per claim, three questions in order:

1. **Is there only one ingredient on the label?** Then the claim, purpose or risk, goes
   to it. "Only one" means one, not "the main one": after dropping Nutrition Facts
   rows (Calories, Fat, Sugar, …) and replacing blends by what they contain, exactly
   one active is left, or several that share one group (two forms of Vitamin C). A
   botanical with Vitamin C and Zinc has no single ingredient, however obvious the
   botanical's role. **And the product's name must name it**: "Calcium 600" names its
   Calcium; a whey shake's Calcium line is not named, so that label goes on to question 2
   like a multi-ingredient one. On a confirmed label every claim goes to the ingredient,
   with no exception.
2. **Otherwise, does the claim name an active where the rule is sure?** As whole words, by
   the active's name, group or an alternate name, after the same normalisation the passage
   went through ("vitamin b 12 supports energy" names `Vitamin B-12`). A risk claim may
   name it anywhere. A purpose claim must open with it, alone or in a list joined by `and` /
   `or`, optionally after one word such as `contains` or `the` ("calcium and vitamin d help
   build strong bones"). The claim goes to every active it names that way. In a purpose
   claim, an active named only as what gets absorbed, produced or kept at a level does not
   count: "vitamin d helps calcium absorption" goes to Vitamin D, not Calcium.
3. **Otherwise** the claim gets no ingredient and stays on the product only
   (`product_level`): 60–67% of claims in the measurement above.

Two of these steps can leave a question open, and each attribution says which:

- **`open = "label"`**: question 1 could not decide. The label is one ingredient by its
  rows, but its name does not name it ("Kelp" → Iodine), and no sure match in the claim
  gave it to that ingredient.
- **`open = "claim"`**: question 2 could not decide. On a label with several ingredients, a
  purpose claim names an active only later in its text ("strontium and boron assist
  calcium": Calcium is named, but is it what the claim is about?).

The open ingredient is carried as a `candidate`, never attributed. The rules here decide
nothing more about it; a model may, later (Q-F).

## The full run at a glance

Run `full214780-r4-2610131822-0`, every `ok` row with claims, by the rules of this spec
(counted 2026-12-08 by `attribute` and by `~/attr-probe/recount.py`, outside the repo; the two agree on every
claim, notebook 21; recounted 2026-12-29 by `attribute` alone, after
[Two spellings of a code](#two-spellings-of-a-code), which `recount.py` does not have):

| kind of label | labels | claims | `single_ingredient` | `named_in_claim` | `product_level` | `open = "label"` | `open = "claim"` |
|---|---:|---:|---:|---:|---:|---:|---:|
| single ingredient, confirmed by the name | 61,834 | 195,355 | 195,355 | — | — | — | — |
| one ingredient, name not confirmed | 10,625 | 36,771 | — | 938 | 35,833 | 35,833 | — |
| several ingredients | 123,504 | 584,890 | — | 31,108 | 553,782 | — | 7,717 |
| no active ingredient | 962 | 4,748 | — | — | 4,748 | — | — |
| **total** | **196,925** | **821,764** | **195,355** | **32,046** | **594,363** | **35,833** | **7,717** |

- **`named_in_claim`** on labels with several ingredients: 21,426 risk claims and 9,682
  purpose claims, 455 of which also carry a `"claim"` candidate ("boron to support magnesium
  utilization" goes to Boron, Magnesium open). On unconfirmed labels: 526 risk, 412 purpose.
- **`open = "claim"`**: 7,262 purpose claims are `product_level` with a candidate
  ("provides a burst of energy with caffeine", "supports the antioxidant activity of vitamin
  c"), 455 are `named_in_claim` with one.
- **`open = "label"`**: every unconfirmed label's claim that no sure match attributes.
- Against the count of 2026-12-07 (which had a "not sure" column of 7,724 claims and a
  "dropped as invalid" one of 1,088): nothing is dropped any more. A claim the extended Q-E
  would drop as invalid is now `single_ingredient` on a confirmed label (the relation step
  drops its target), and elsewhere attributed by the rules like any claim ("vitamin d helps
  calcium absorption" to Vitamin D). The extended object words take some former "not sure"
  actives out of the open set: they are decided objects, not candidates.

## Flow

```
caller (notebook)
  rows    = runs.loader.read_rows(run)                       # purpose/risk rows, dicts
  records = raw.loader.load_raw([r["dsld_id"] for r in rows]) # raw DSLD records, dicts
  attribute(rows, records) ─► list[ClaimAttribution]          # no I/O beyond its two word lists
```

Two reads by the caller, then one pure call (ADR 0003 rule 2: no repository reads
another's data).

## Active ingredients of a label

The ingredients a claim can be attributed to. Read from the raw record's
`ingredientRows`, walking `nestedRows`:

1. **Nutrition Facts rows are dropped, with their nested rows.** A row is Nutrition
   Facts when its `ingredientGroup` is in `nutrition_facts.txt`, one group per line,
   committed and diffable like `dsld_cleaning/boilerplate.txt`. The `category` field
   cannot do this: `Sodium` and `Calcium` are `mineral` whether they are a Nutrition
   Facts line or the product's point. Starting list, from the full-dump census:
   `Calories`, `Carbohydrate`, `Carbohydrate (unspecified)`, `Fat (unspecified)`,
   `Saturated fat`, `Trans fat`, `Trans fat (unspecified)`, `Polyunsaturated Fat`,
   `Monounsaturated Fat`, `Unsaturated Fat`, `Cholesterol`, `Sugar`,
   `Sugar (unspecified)`, `Sugar Alcohol`, `Fiber (unspecified)`, `Protein`,
   `Protein (unspecified)`, `Sodium` (Q-B).
2. **A blend is replaced by its nested rows.** A blend is a row whose `category` is
   `blend` or whose `ingredientGroup` contains `Blend`. Its nested rows go through the
   same rules, at any depth. A blend **with no nested rows** stays as one active,
   with `group = None`: an ingredient that exists but cannot be named.
   **A `Header` row** (6,700 in the dump, a section title such as "Proprietary
   Formula") is replaced by its nested rows the same way, but with no nested rows it
   is dropped: a title is not an ingredient.
3. **Any other row is one active; its nested rows are ignored.** Nested rows under a
   non-blend are forms or sources of it (Folate → folic acid, Fish Oil → EPA, DHA,
   Resveratrol → Hu Zhang, 5-HTP → Griffonia). **Except a blend DSLD did not mark:** when
   the nested rows hold botanicals of two or more groups other than the row's own, and
   the row's `category` is not `vitamin`, `mineral` or `enzyme`, the row stays an active
   and its nested rows go through these rules too. One herb under another row is its
   source; several are a mixture: "Osha root" syrup with white pine, wild cherry and
   spikenard, "Digestive Bitters Compound", "Neuro-PS Gold" with ginkgo and gotu kola,
   collagen with ashwagandha and amla. Under a vitamin, mineral or enzyme they are still
   sources (Vitamin C → acerola, rose hip, camu camu; Lipase → three fungi). In the full
   run this rule splits 72 single-ingredient labels; all 79 labels it matches were read,
   and the 7 under a vitamin or enzyme are why those are exempt.
4. **An active's group** is its `ingredientGroup`, or `None` when that is missing
   (0.07% of rows; they are kept, not dropped) or is `TBD`. `TBD` is DSLD's placeholder
   for an ingredient it has not grouped yet (Mesoglycan, Microlactin, Speranskia
   tuberculata, …; 501 labels whose actives are all `TBD`): read as a group, it would
   merge every one of them into one meaningless node, and make two different `TBD`
   actives look like one ingredient.
5. `otheringredients` (excipients) are never actives.

**A label is single-ingredient** when its actives are all one ingredient:

- they all share one non-`None` group (one active, or e.g. Vitamin C as ascorbic acid
  and as sodium ascorbate). Groups are compared ignoring case, spaces and hyphens: DSLD
  spells some groups two ways ("Alpha Lipoic Acid" and "Alpha-Lipoic Acid", "Pumpkin
  Seed Oil" and "Pumpkin seed Oil"; 4 labels); or
- they all came from `TBD` rows and share one normalised `name`. The ingredient then
  has `group = None` and is known by its `name` and `ingredient_id`, which a later
  mapping step resolves. A blend with no nested rows (group `None`, rule 2) is never
  a single ingredient: it has no name to resolve.

**And the product's name confirms it.** The record's `fullName` names the ingredient, by
any `name`, `ingredientGroup` or `alternateNames` entry of its actives, in one of three ways,
all on normalised text:

- the whole term, as whole words ("Milk Thistle 150 mg" names `Milk Thistle`), or the term
  with its spaces removed against a run of up to four of the name's words ("CoQ10" names
  "Co Q-10", "Phosphatidyl Serine" names `Phosphatidylserine`);
- one shared content word, compared in the singular ("Cloves" names `Clove`): a word of 3+
  letters that is not a number and not a qualifier. Qualifiers say how or where an
  ingredient comes, or what kind it is, not which one it is: `extract`, `powder`, `root`,
  `organic`, `liquid`, `oil`, `acid`, `pure`, `complex`, `vitamin`, `mineral`, colours
  (`black`, `green`), places (`chinese`, `american`), `quality`, `mg`, … ("Lion's Mane
  Mushroom 500 mg" names "certified organic Lion's Mane mushroom"; "Black Currant" does not
  name "Black Cumin"; "Gummy Vitamins" names no vitamin);
- a vitamin's letter: the name says `d3`, `b 12`, `b6`, `vitamin d` or `c vitamin`, and a
  term is `Vitamin D`, `Vitamin B12` or `Vitamin C` ("D3 5000 IU", "B-12 Fast Melt").

The list of qualifiers is in the check script and moves to the service with it. A label that
is one ingredient but fails this test is **not** single-ingredient by rule: its claims go
through `named_in_claim` and `product_level` like any other label's.

**Why the name.** Every wrong single-ingredient label found in the checks had a name that
does not name its ingredient: "Whey HD" → Calcium, "CBD Gummies" → Sodium, "H2 Elite" and
"Molecular H2" → Magnesium, "CLA 800 mg" → Safflower Oil, "L-Arginine" → a "Kyowa Quality"
row grouped `Citrulline`. On labels whose name does name the ingredient, 360 random labels were
read (200 by the whole-term match, 160 added by the other two), and no label went to the wrong
row; of 120 more added by the singular and space-free match, 119 were right and the 120th
("Gummy Vitamins" → Vitamin C) is why `vitamin` became a qualifier. Outside it, 2 to 4 of 29
read did. Details are in the
[report](../../spec-0009-single-ingredient-check.md).

## Attribution, per claim

Only `ok` rows are read: a failed row has no claims. Each claim of each row gets one
`ClaimAttribution`, decided in this order:

1. **`single_ingredient`**: the label is single-ingredient (confirmed by its name). The
   claim goes to that ingredient, whatever it says, purpose or risk (see
   [Known limits](#known-limits) for the 419 claims that name an other ingredient).
2. **`named_in_claim`**: the claim text contains, as whole words, the normalised
   `name`, `ingredientGroup` or any `alternateNames` entry of one or more actives, and at
   least one of these matches is **sure** (below). The claim goes to **every** active
   matched surely. Names are normalised with `dsld_cleaning.normalise`, the same function
   that rendered the v4 passage the claim was copied from, so `Vitamin B-12` and the
   claim's `vitamin b 12` agree. A normalised name shorter than 3 characters, or a group
   `None`, is not matched. **The claim is normalised once, never twice:** a claim already in
   the passage's form (lowercase, no punctuation, single spaces) is matched as it is; any
   other claim (382 of the full run's 821,764, e.g. "California Prop 65 Warning: …") is
   normalised first. `normalise` is not idempotent: a second pass removes the numbers the
   first kept, `vitamin b 12` → `vitamin b`, `omega 3` → `omega`, as it would have on about
   7,200 claims of the full run.
3. **`product_level`**: otherwise, including a label with no actives (12 in the full
   dump). `ingredients` is empty.

### Two spellings of a code

A label's row may say `Vitamin B6` and its claim "Vitamin B-6", which `normalise` turns into `vitamin b6` and
`vitamin b 6`. A single letter and a number of one or two digits therefore match joined or apart:

- in a **purpose** claim, for every name of an active;
- in the **name confirmation**, where "Co Q-10" and `Coenzyme Q-10` now share the content word `q10`.

A **risk** claim keeps to the label's spelling. There every match is sure, and most of the matches the second spelling
would add are warnings about another ingredient: "high levels of folic acid may hide signs of vitamin b 12 deficiency"
is not about B12. The same warning on a label that spells it `Vitamin B-12` is still linked to B12, as before.

On the full run (2026-12-29) 537 of 821,764 claims, on 220 labels, change basis or ingredients, and none loses an
ingredient:

- 434 on 121 labels become `single_ingredient`. All 121 are CoQ10 products by name and by row (names read by Claude), and
  spec 0014's saved Qwen answers already gave all 434 to CoQ10.
- 103 purpose claims gain an ingredient they name in their opening run (every distinct text read by Claude, none wrong).

Another 55 purpose claims change only in `open` or `candidates`: mostly a code named after the opening run, now a
candidate. The minimum of 3 characters holds for each spelling: a row named only `B-6` matches "b 6" but not "b6", and
one named only `B6` matches neither.

**Which matches are sure.** First the object rule below removes actives named only as an
object. Of the matches left:

- in a **risk** claim, every match is sure (113 of 113 right in the check);
- in a **purpose** claim, a match is sure when it lies in the **opening run**: the run of
  active terms, joined by nothing, `and` or `or`, that starts the normalised claim, or
  starts right after one of `the`, `our`, `contains`, `containing`, `provides`,
  `supplies`, `includes`, `with`, `adequate`, `high`, `added` at its start ("calcium and
  vitamin d help build strong bones", "contains iron for healthy red blood cells"). An
  active is sure when any of its matches is. These were right on 182 of 183 matches: 64 of
  65 in the design sample, 118 of 118 in 100 held-out claims, 20 per number of actives
  (judged by Claude, not yet reviewed).

A purpose match outside the opening run ("strontium and boron assist calcium", "maintain
cartilage") is **not sure**: on the design sample 86.8% of them were right, below the 98%
the other rules meet. It attributes nothing; its active becomes a candidate (below).

**Open questions, marked per claim.** Every `ClaimAttribution` carries `open` and
`candidates`:

| `open` | when | `candidates` |
|---|---|---|
| `"label"` | the label is one ingredient by its rows but its name does not confirm it, and no sure match gives the claim to it | the label's actives (one ingredient, possibly several rows) |
| `"claim"` | a label with several ingredients, a purpose claim with an active not sure after the object rule | those actives |
| `None` | anything else: a confirmed label, a label with no actives, a claim with no match or only sure ones | empty |

`"label"` takes precedence on an unconfirmed label: its actives are one ingredient, so a
late match there is the same question as the label's, and answering the label answers all
its claims. An active removed by the object rule is decided (not about it), not open. A
claim can be `named_in_claim` and `open = "claim"` at once: "strontium and boron assist
calcium" goes to Strontium and Boron, with Calcium as the candidate.

**An active named only as an object does not count (purpose claims).** A purpose claim
that names an active only as what gets absorbed, taken up, produced, deposited, or kept at
a level, status or store is not about that active: "vitamin d helps enhance calcium
absorption", "support the body's natural production of melatonin", "supports healthy
magnesium levels". On normalised text, an active is such an object when **every** place
its terms match lies in a run of active terms (joined by nothing, `and` or `or`) that

- ends just before `absorption`, `uptake`, `production`, `deposition`, `levels`, `level`,
  `status` or `stores` ("calcium and magnesium absorption"), or
- starts just after `absorb` / `absorbs` / `absorbing`, or after one of those eight words
  followed by `of`, optionally followed by `the` ("the absorption of calcium and
  phosphorus", "levels of vitamin d").

Such an active is not matched for `named_in_claim`. The claim goes to the actives it
names otherwise (Vitamin D above); when none is left it is `product_level`. An active
that is also named elsewhere in the claim in another role still matches ("calcium is
the primary mineral for strong bones … vitamin d3 assists calcium absorption" keeps
Calcium). **Risk claims are exempt**: there the same wording is about the active
("some medications may affect zinc absorption" is a zinc caution), and `named_in_claim`
risk matches were right on every claim checked (113 of 113). The rule does not touch
`single_ingredient`: a single ingredient's "easy to absorb iron" is dropped later, by
the relation step (Q-E).

Measured on run `full214780-r4-2610131822-0` (judged by Claude, not yet reviewed), on a
sample stratified by side and actives per label and spread over the whole id range:

| `named_in_claim` | before | after |
|---|---|---|
| matches that are the claim's subject (weighted) | 235/257, 91.7% | 234/243, 96.2% |
| claims fully right (weighted) | 170/202, 85.3% | 172/193, 90.1% |

On 60 further purpose claims the rule acts on, drawn apart from that sample, 59 are
right. In the full run it changed 1,395 named purpose claims: 380 kept another active,
1,015 became `product_level`. These figures are for the four original words; `levels`,
`level`, `status` and `stores` were added on Q-E's check (all 340 distinct texts its
extended rule drops were read), not on this sample.

A `named_in_claim` match on an active whose group is `None` still attributes, with
`group = None`; it carries the `ingredient_id` and `name`.

### Known limits

Measured in the full-run check and left as they are, because no rule found fixes
them without losing more right attributions than wrong ones:

- **An active named as an object in other words** still matches: "keep vitamin d in
  balance", "boron assist calcium", "compared to regular whey", "maintain cartilage"
  (the body's cartilage, not the Cartilage ingredient). 9 of the 243 matches in the
  check; the wording is too varied for a word list. Most such matches lie outside the
  opening run, so they now attribute nothing and become `"claim"` candidates.
- **A right match outside the opening run is lost** to `product_level` with a candidate:
  "dha vitamins a b2 and zinc all contribute to maintenance of normal vision" goes to DHA
  only (Vitamin A and B2 are not actives' terms, so the run breaks before Zinc). About 13
  in 100 of these matches are wrong, which is why none is kept; Q-F is where they could
  come back.
- **A lost sentence break** stretches an object run: "vitamin d helps the body absorb
  calcium zinc copper and magnesium are needed for proper formation of bone" drops Zinc,
  Copper and Magnesium with Calcium. Normalisation removed the full stop; 1 of the 60
  held-out claims.
- **A claim about an other ingredient on a single-ingredient label** goes to the
  ingredient: "contains xylitol which is harmful to pets" on a melatonin gummy, "do not
  give honey to infants". 419 claims of the full run name an other ingredient
  (`otheringredients` or `forms`) and not the ingredient. Of the 425 there were before the
  singular and space-free match, Claude, as judge, found 94 about something else (87
  `other`, 7 `unsure`), 0.05% of the 194,921 claims the basis attributes. No wording rule separates them well enough (a leading-subject rule was right
  on about 10 of 21), and neither did the model (below).
- **An unconfirmed single-ingredient label** loses most of its attributions: 10,746 labels,
  37,205 claims (21,207 purpose, 15,998 risk), are one ingredient by their rows but their
  name does not name it. About 9 in 10 are that ingredient's product under a name the rule
  cannot read ("Kelp" → Iodine, "Remifemin" → Black Cohosh, "UBQH" → Coenzyme Q-10); the
  rest are the wrong rows above. Their claims go through `named_in_claim` and
  `product_level`, so a claim whose sure match names the ingredient still reaches it (955
  claims); the other 36,250 carry `open = "label"`.
- **DSLD's grouping errors** stay in the rule's output. "Flixweed" grouped `Alexandrian
  senna` and "Neuro-PS" grouped `phosphatidylcholine` are DSLD's errors, not the
  attribution's: the claim goes to the right row, which carries its `name` and
  `ingredient_id`, and the mapping of DSLD ingredients to iDISK DSIs settles the node.
  Correcting a group by the majority group of its printed name across the dump was tried:
  it would regroup 1,637 single-ingredient labels, nearly all legitimate forms folded into
  their parent (`Vitamin B12 (methylcobalamin)` → `Vitamin B12`), and it misses the unique
  names. 1–2 of the 160 labels read had one.

### Tried and dropped: a model for the open cases

Spec 0014 asked local Qwen two closed questions: is an unconfirmed label that ingredient's
product, and is an other-named claim about the ingredient. A model answer was to be applied
only if, on a check set of 1,000 cases (575 labels, all 425 claims) judged by Claude, at least
98% of the attributions it added were right, the precision the rules meet. It added 93.7%
right on labels (506 of 540) and 97.3% on claims (328 of 337), so neither is applied, and the
rules above are the whole attribution. Its first question is today's `open = "label"`; the
`"claim"` set was out of its scope and has not been put to a model (Q-F). Data and prompts are in
`data/dsld/runs/full214780-r4-2610131822-0/attribution_check/` and
`docs/spec-0014-model-check-experiment.py` (removed 2026-12-12, in git at f3edd2a). Spec 0014's round 2 (2026-12-08) measured both sets
again, against a reference read case by case: Qwen passes on `"label"` and is applied there; no
model passes on `"claim"`.

## Interface

```python
# engine/services/ingredient_attribution/schema.py
@dataclass(frozen=True)
class IngredientRef:
    group: str | None        # DSLD ingredientGroup: the knowledge-graph ingredient node;
                             # None when DSLD has none or `TBD`, or for a nameless blend
    ingredient_id: int | None
    name: str                # as printed on the label

@dataclass(frozen=True)
class ClaimAttribution:
    dsld_id: int
    kind: str                # "purpose" | "risk"
    index: int               # position of the claim in the row's `purpose` / `risk` list
    text: str
    basis: str               # "single_ingredient" | "named_in_claim" | "product_level"
    ingredients: tuple[IngredientRef, ...]   # empty for product_level
    open: str | None         # "label" | "claim" | None: which question the rules left open
    candidates: tuple[IngredientRef, ...]    # the open ingredient(s), never attributed;
                                             # empty when open is None

    def to_dict(self) -> dict: ...
```

```python
# engine/services/ingredient_attribution/service.py
def attribute(rows: list[dict], records: list[dict]) -> list[ClaimAttribution]:
    """Attribute every claim of every `ok` row to ingredients, by the rules above."""
```

- `rows` are purpose/risk run rows; `records` are raw DSLD records. Joined by
  `dsld_id` / `id`. A row with no record raises `KeyError`; extra records are ignored.
- Output is in row order, then `purpose` before `risk`, then claim order.
- No I/O beyond reading its two word lists, no model, no randomness: the same input gives
  the same output.
- Changes neither input.

### Where each step lives

| Function | Does |
|---|---|
| `attribute(rows, records)` (public, `service.py`) | loads `nutrition_facts.txt` and `qualifiers.txt` once; indexes records by id; per `ok` row walks the record's `ingredientRows` to its actives (rules 1–5 inline), decides single-ingredient (with the `TBD` rule, and the name confirmation on `fullName` with `normalise`), then per claim applies the three bases in order, skipping object-position matches in purpose claims and attributing only sure matches, and sets `open` and `candidates` |
| `normalise(text)` (public, module level in `dsld_cleaning/service.py`) | the existing `DsldCleaningService._normalise`, exposed like `clean`, `flatten` and `cluster` so attribution matches names with the renderer's own normalisation, not a copy of it |

No other function. The active-ingredient walk stays inline in `attribute`
(CODING_STANDARDS rule 1).

## Acceptance

In 1–14, the product's name names the single ingredient unless the case says otherwise.

1. A label with one active row: every claim is `single_ingredient` to it.
2. A label whose actives are `Calories`, `Fat (unspecified)` (with nested
   `Saturated fat`) and one botanical: single-ingredient, to the botanical.
3. A label with one `Proprietary Blend` row whose nested rows are two botanicals: not
   single; a claim opening with one botanical is `named_in_claim` to it alone.
4. A label with one blend row and no nested rows: not single-ingredient; its claims
   are `product_level` unless one opens with the blend's printed `name`.
5. Two actives with the same group (two forms of Vitamin C): single-ingredient.
6. A claim opening with two actives ("calcium and vitamin d help build strong bones")
   is attributed to both; a claim naming none is `product_level` with empty
   `ingredients`, `open = None`.
7. Name matching is whole-word on normalised text: `Vitamin B-12` matches
   `vitamin b 12 supports energy`; `Iron` does not match `ironman formula`; a
   two-letter name never matches.
8. An `alternateNames` entry matches like the name.
9. A non-`ok` row produces no attributions; a label with no actives gives
   `product_level` for all its claims.
10. A row with no matching record raises `KeyError`; the inputs are unchanged after
    the call.
11. **On `full214780-r4-2610131822-0`**, in a notebook: `attribute` reproduces every count
    of [The full run at a glance](#the-full-run-at-a-glance) exactly, per kind of label,
    basis and `open`. A difference from `~/attr-probe/recount.py`, an independent
    implementation of the same rules, is explained claim by claim before the service is
    accepted. The rules were checked by reading claims on this run already
    ([report](../../spec-0009-single-ingredient-check.md), and the samples under
    [Attribution, per claim](#attribution-per-claim)); no further reading is part of
    acceptance.
12. A label whose only active is a `TBD` row: single-ingredient, to `group = None` with
    that row's `name` and `ingredient_id`. Two `TBD` actives with different names: not
    single-ingredient.
13. A label with `Calories`, `Protein` and `Calcium` rows, named "Whey Protein Vanilla":
    not single-ingredient (unconfirmed). Its claim "calcium supports strong bones" is
    `named_in_claim` to Calcium, `open = None`; "supports calcium intake" and "builds lean
    muscle" are `product_level` with `open = "label"` and Calcium as the candidate. The
    same rows named "Calcium 600 Chews": single-ingredient, to Calcium, `open = None`.
14. A label with `Calories`, `Sodium` and one botanical: single-ingredient, to the
    botanical.
15. Name confirmation: "D3 5000 IU" confirms a `Vitamin D` row; "Lion's Mane Mushroom
    500 mg" confirms "certified organic Lion's Mane mushroom"; "Black Currant" does not
    confirm "Black Cumin"; "Kelp" does not confirm `Iodine`. "Cloves" confirms `Clove`;
    "CoQ10 100 mg" confirms "Co Q-10"; "C Vitamin 500 mg" confirms `Vitamin C`; "Gummy
    Vitamins Orange Flavor" does not confirm `Vitamin C`.
16. An `Osha` row with nested `White Pine` and `Wild Cherry` botanicals: not
    single-ingredient. A `Vitamin C` row with nested `Acerola` and `Rose Hip`:
    single-ingredient, to Vitamin C. A `Resveratrol` row with one nested `Hu Zhang`:
    single-ingredient, to Resveratrol.
17. Actives grouped `Alpha Lipoic Acid` and `Alpha-Lipoic Acid`: single-ingredient.
18. On a confirmed Melatonin label with `Xylitol` among `otheringredients`, "xylitol is
    harmful to pets" and "contains melatonin and xylitol" are both `single_ingredient` to
    Melatonin.
19. A label with Vitamin D3 and Calcium: purpose "vitamin d helps enhance calcium
    absorption" goes to Vitamin D3 only; "promote calcium and magnesium absorption" (with
    a Magnesium active) is `product_level`; "the absorption of calcium" is
    `product_level`; risk "medications may affect calcium absorption" goes to Calcium.
20. Purpose "calcium supports strong bones and vitamin d aids calcium absorption" goes to
    Calcium, with Vitamin D as a `"claim"` candidate (not in the opening run); "red blood
    cell production and iron" does not remove Iron as an object: `product_level`,
    `open = "claim"`, Iron the candidate. "supports healthy magnesium levels" and "levels of
    magnesium" are `product_level`, `open = None` (Magnesium is an object, not open).
21. Opening run, purpose claims on a label with Strontium, Boron, Calcium and Iron:
    "contains iron for healthy red blood cells" goes to Iron; "the calcium in our formula
    supports bones" to Calcium; "strontium and boron assist calcium" to Strontium and
    Boron, `open = "claim"`, Calcium the candidate; "helps build bones with calcium" is
    `product_level`, `open = "claim"`, Calcium the candidate. A risk claim "consult a
    doctor before taking iron" goes to Iron, `open = None`.
22. `open = "label"` only on an unconfirmed label, `open = "claim"` only on a label with
    several ingredients; a confirmed single-ingredient label and a label with no actives
    give `open = None` on every claim, and `candidates` is empty exactly when `open` is
    `None`.
23. On a label with Vitamin B6, Potassium, Vitamin B-12 and Folate: purpose "contains potassium
    and vitamin b 6 for …" goes to both; "vitamin b12 supports …" to Vitamin B-12; "vitamin b 1
    supports …" is `product_level`. Risk "folic acid may hide signs of vitamin b 12 deficiency" on
    a label with `Vitamin B12` and Folate goes to Folate only. "Q10 Softgels" confirms
    `Coenzyme Q-10`.

## Open questions

- **Q-A: Generic risks on single-ingredient labels. Decided 2026-10-16: attribute
  them.** A risk that names a condition of the user (pregnancy, nursing, age, a
  medication, a named disease) is a real risk: "consult your physician if pregnant"
  on a melatonin-only label is a melatonin risk. A sentence with no such condition
  ("consult your healthcare practitioner prior to use") is boilerplate, and so is one
  whose only condition is about the product's effect ("if symptoms persist or
  worsen", "if adverse reactions occur"). The renderer v4 checklist already draws
  this line (the bare "consult…" phrases are on it, no pregnancy or nursing line is),
  so boilerplate never reaches a claim and `single_ingredient` applies to risks as to
  purposes. A catch-all list ("if pregnant, nursing, taking any medication or have a
  medical condition") is one risk; separating its generic clauses belongs to mapping
  risks to relations, out of scope here. Pregnancy warnings sit on thousands of
  labels, so whatever ranks risk edges later weighs them by how many labels repeat
  them.
- **Q-B: Sodium. Decided 2026-12-07: in `nutrition_facts.txt`.** Leaving it out was
  meant to cost coverage, not correctness. The full-run check
  ([report](../../spec-0009-single-ingredient-check.md)) showed the opposite: on 465 labels
  whose other rows are all Nutrition Facts (protein powders, CBD gummies, xylitol gum,
  fiber chews), Sodium was the only active left, so their 1,855 claims went to
  `Sodium`, and every one of them was wrong. An electrolyte mix lists several
  minerals, so it is not single-ingredient either way. A top-level sodium salt whose
  point is the anion (`Sodium D-Aspartate`, `Sodium BHB`) was wrong as `Sodium` too.
  Sodium bicarbonate is mostly its own group, `Sodium Bicarbonate`, so the list does
  not touch it. Calcium stays out: its single-ingredient labels are mostly calcium
  products. On a label with a Nutrition Facts panel, Calcium, Potassium or Iron can
  still be the lone active left; the name confirmation under
  [Active ingredients](#active-ingredients-of-a-label) handles that.
- **Q-C: Saving.** Like spec 0006, this spec returns values and saves nothing. When
  the full run is attributed, the output is a derived file of one run; where it lives
  (inside the run directory beside `purpose_risk.jsonl`, or its own data source) is
  decided by whoever reads it back.
- **Q-D: A check set for ingredient matching.** Mapping a DSLD ingredient to an iDISK
  DSI is out of scope here, but the 1,477 DSLD labels iDISK already links (see
  [Why not iDISK's `has_ingredient`](#why-not-idisks-has_ingredient)) give known
  label–DSI pairs to measure a matcher against, the NHP-sourced ones first, as the
  DSLD-sourced ones are incomplete.
- **Q-E: Absorption and production of the product's own ingredient. Decided
  2026-12-07.** A claim that the body absorbs, takes up or produces an ingredient the
  label itself contains says nothing about health ("increases vitamin c absorption" on
  a vitamin C product, "supports collagen production" on a collagen product, "better
  absorption of creatine", and, added 2026-12-08, "supports healthy magnesium levels" on a
  magnesium product): it is invalid, not an ingredient claim. This spec handles the
  subject side only (the object rule above, purpose claims, with `levels`, `level`,
  `status` and `stores` beside the four original words), and drops nothing. Dropping the content is the
  relation step's: an absorbed, taken-up or produced target that is an active of the
  same label gives no edge, and a claim left with no edge is dropped. The rest of the
  claim stays: "easy to absorb iron for healthy blood support" still says iron supports
  blood health. Absorption of something the label does not contain is a real claim
  ("vitamin c helps iron absorption" on a product without iron). 67 single-ingredient
  and 1,015 newly `product_level` purpose claims of the full run are of this kind.
- **Q-F: A model for what the rules leave open.** Decided by spec 0014 (2026-12-08): local Qwen
  decides `"label"` (99.5% of its 382 added attributions right on 400 read labels); `"claim"` stays
  open, no model reaching the bar. Kept below as the question was put. The output
  marks both open sets (`open`), so that spec plugs in after `attribute` and changes none of
  its rules. A model would answer, separately per set, the question the rules could not:
  `"label"`, is this label that ingredient's product ("Kelp" → Iodine)? `"claim"`, is this
  candidate what the claim is about ("strontium and boron assist calcium" → Calcium)? Its
  answer would be applied per set only if, on a check set judged by Claude, at least 98% of
  the attributions it adds are right, the precision the rules meet. `"label"` was tried
  (spec 0014, local Qwen): 93.7%, not applied. `"claim"` has not been tried; deciding it
  takes reading the sentence, not knowing what a product name means, so it may fare
  differently.
