# Claim → ingredient attribution: which claims the label ties to an ingredient

- **Status:** proposed
- **Date:** 2026-10-13; revised 2026-12-07 after the full-run check
  ([report](../spec-0009-single-ingredient-check.md)): a rule attributes a single ingredient
  only when the product's name confirms it, and leaves the rest to a model (spec 0014);
  Sodium joins the Nutrition Facts list, `TBD` is no group, unmarked blends are expanded.
  Revised again 2026-12-07 after a stratified check of `named_in_claim` (430 claims, then 60
  held out): in a purpose claim, an active named as what is absorbed, taken up, produced or
  deposited is not what the claim is about (Q-E).
  Revised a third time 2026-12-07: no model step. A model check of the cases the rules left
  open (spec 0014) measured below its bar, so the rules decide everything: a confirmed single
  ingredient takes every claim of its label, any other label goes claim by claim through
  `named_in_claim`, and the rest is `product_level`.
- **Scope:** new `engine/services/ingredient_attribution/` (`service.py`, `schema.py`,
  `nutrition_facts.txt`), `engine/services/dsld_cleaning/service.py` (module-level
  `normalise`), new `tests/test_ingredient_attribution.py`.

Governed by ADR 0002 (latest version) and ADR 0003. Reads what ADR 0001's extraction
writes; changes nothing about the extraction, its prompt or its `config_hash`.

Out of scope: saving the attributions (see [Open questions](#open-questions)), mapping
ingredients to iDISK concepts, and attributing product-level claims. No model runs here,
nor after it: spec [0014](0014-attribution-model-check.md), a model for the cases the rules
leave open, is withdrawn (see [Tried and dropped](#tried-and-dropped-a-model-for-the-open-cases)).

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
`ingredientRows` on DSLD labels ([spot check](../dsp-dsi-dsld-spot-check.md),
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
2. **Otherwise, does the claim name an active?** Anywhere in its text, as whole words,
   by the active's name, group or an alternate name, after the same normalisation the
   passage went through ("supports healthy vitamin b 12 levels" names `Vitamin B-12`).
   The claim goes to every active it names, possibly several. In a purpose claim, an
   active named only as what gets absorbed or produced does not count: "vitamin d helps
   calcium absorption" goes to Vitamin D, not Calcium.
3. **Otherwise** the claim gets no ingredient and stays on the product only
   (`product_level`): 60–67% of claims in the measurement above.

## The full run at a glance

Run `full214780-r4-2610131822-0`, every `ok` row with claims, counted 2026-12-07:

| kind of label | labels | claims | named, the rule is sure | named, the rule is not sure | dropped as invalid | stays on the product | what happens |
|---|---:|---:|---:|---:|---:|---:|---|
| single ingredient, confirmed by the name | 61,713 | 194,921 | 194,758 | — | 163 | — | every claim goes to the ingredient |
| one ingredient, name not confirmed | 10,746 | 37,205 | 912 | 491 | 87 | 35,715 | claim by claim, like several ingredients (the label check by a model was dropped, see [below](#tried-and-dropped-a-model-for-the-open-cases)) |
| several ingredients | 123,504 | 584,890 | 30,048 | 7,724 | 838 | 546,280 | claim by claim: a claim goes to the ingredients it names, otherwise to the product |
| no active ingredient | 962 | 4,748 | — | — | — | 4,748 | every claim stays on the product |
| **total** | **196,925** | **821,764** | **225,718** | **8,215** | **1,088** | **586,743** | |

How the columns split the claims:

- **Sure**: every claim of a confirmed label; a risk claim that names an active (113 of 113
  right in the check below); and a purpose claim whose named active opens it, alone or in a
  list joined by `and` / `or`, optionally after `contains`, `provides`, `supplies`,
  `includes`, `with`, `adequate`, `high`, `added`, `the` or `our` ("calcium and vitamin d help
  build strong bones", "contains iron for healthy red blood cells"). The purpose part was
  right on 182 of 183 matches: 64 of 65 in the design sample, 118 of 118 in 100 held-out
  claims, 20 per number of actives (judged by Claude, not yet reviewed).
- **Not sure**: a purpose claim that names an active somewhere else ("strontium and boron
  assist calcium", "maintain cartilage"). On the design sample 86.8% of these matches were
  right. 446 of the 7,724 on several-ingredient labels also open with an active, which is sure.
- **Dropped as invalid**: Q-E with `levels`, `level`, `status` and `stores` added to
  its words: a purpose claim about the absorption, uptake, production, deposition, levels,
  status or stores of an active of its own label, with nothing left once that phrase and
  filler words are removed ("enhances calcium absorption", "supports healthy magnesium
  levels"). All 340 distinct texts were read. 1,340 further claims hold such a phrase and
  more ("help calcium absorption for strong bones"); they stay, and the relation step drops
  only that target.

The sure / not sure split and the extended Q-E are measured, not yet rules of this spec. Script:
`~/attr-probe/several.py`, outside the repo.

## Flow

```
caller (notebook)
  rows    = runs.loader.read_rows(run)                       # purpose/risk rows, dicts
  records = raw.loader.load_raw([r["dsld_id"] for r in rows]) # raw DSLD records, dicts
  attribute(rows, records) ─► list[ClaimAttribution]          # no I/O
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
[report](../spec-0009-single-ingredient-check.md).

## Attribution, per claim

Only `ok` rows are read: a failed row has no claims. Each claim of each row gets one
`ClaimAttribution`, decided in this order:

1. **`single_ingredient`**: the label is single-ingredient (confirmed by its name). The
   claim goes to that ingredient, whatever it says, purpose or risk (see
   [Known limits](#known-limits) for the 419 claims that name an other ingredient).
2. **`named_in_claim`**: the claim text contains, as whole words, the normalised
   `name`, `ingredientGroup` or any `alternateNames` entry of one or more actives.
   The claim goes to **every** active it names. Names are normalised with
   `dsld_cleaning.normalise`, the same function that rendered the v4 passage the
   claim was copied from, so `Vitamin B-12` and the claim's `vitamin b 12` agree. A
   normalised name shorter than 3 characters, or a group `None`, is not matched.
3. **`product_level`**: otherwise, including a label with no actives (12 in the full
   dump). `ingredients` is empty.

**An active named only as an object does not count (purpose claims).** A purpose claim
that names an active only as what gets absorbed, taken up, produced or deposited is
not about that active: "vitamin d helps enhance calcium absorption", "support the
body's natural production of melatonin". On normalised text, an active is such an
object when **every** place its terms match lies in a run of active terms (joined by
nothing, `and` or `or`) that

- ends just before `absorption`, `uptake`, `production` or `deposition`
  ("calcium and magnesium absorption"), or
- starts just after `absorb` / `absorbs` / `absorbing`, or after `absorption of`,
  `uptake of`, `production of`, `deposition of`, optionally followed by `the`
  ("the absorption of calcium and phosphorus").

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
right. In the full run it changes 1,395 named purpose claims: 380 keep another active,
1,015 become `product_level`.

A `named_in_claim` match on an active whose group is `None` still attributes, with
`group = None`; it carries the `ingredient_id` and `name`.

### Known limits

Measured in the full-run check and left as they are, because no rule found fixes
them without losing more right attributions than wrong ones:

- **An active named as an object in other words** still matches: "keep vitamin d in
  balance", "boron assist calcium", "compared to regular whey", "maintain cartilage"
  (the body's cartilage, not the Cartilage ingredient). 9 of the 243 matches in the
  check; the wording is too varied for a word list.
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
  `product_level`, so a claim that names the ingredient still reaches it.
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
rules above are the whole attribution. Data and prompts are in
`data/dsld/runs/full214780-r4-2610131822-0/attribution_check/` and
`docs/spec-0014-model-check-experiment.py`.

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
- No I/O, no model, no randomness: the same input gives the same output.
- Changes neither input.

### Where each step lives

| Function | Does |
|---|---|
| `attribute(rows, records)` (public, `service.py`) | loads `nutrition_facts.txt` once; indexes records by id; per `ok` row walks the record's `ingredientRows` to its actives (rules 1–5 inline), decides single-ingredient (with the `TBD` rule, and the name confirmation on `fullName` with `normalise`), then per claim applies the three bases in order, skipping object-position matches in purpose claims |
| `normalise(text)` (public, module level in `dsld_cleaning/service.py`) | the existing `DsldCleaningService._normalise`, exposed like `clean`, `flatten` and `cluster` so attribution matches names with the renderer's own normalisation, not a copy of it |

No other function. The active-ingredient walk stays inline in `attribute`
(CODING_STANDARDS rule 1).

## Acceptance

In 1–14, the product's name names the single ingredient unless the case says otherwise.

1. A label with one active row: every claim is `single_ingredient` to it.
2. A label whose actives are `Calories`, `Fat (unspecified)` (with nested
   `Saturated fat`) and one botanical: single-ingredient, to the botanical.
3. A label with one `Proprietary Blend` row whose nested rows are two botanicals: not
   single; a claim naming one botanical is `named_in_claim` to it alone.
4. A label with one blend row and no nested rows: not single-ingredient; its claims
   are `product_level` unless one names the blend's printed `name`.
5. Two actives with the same group (two forms of Vitamin C): single-ingredient.
6. A claim naming two actives is attributed to both; a claim naming none is
   `product_level` with empty `ingredients`.
7. Name matching is whole-word on normalised text: `Vitamin B-12` matches
   `supports vitamin b 12 levels`; `Iron` does not match `ironman formula`; a
   two-letter name never matches.
8. An `alternateNames` entry matches like the name.
9. A non-`ok` row produces no attributions; a label with no actives gives
   `product_level` for all its claims.
10. A row with no matching record raises `KeyError`; the inputs are unchanged after
    the call.
11. **On `gold1000-r4-2610130950-0`**, in a notebook: the counts per basis and kind are
    reported beside the table in [Why](#why) (they will move, because the rules here
    are tighter than the measurement's). Then, in conversation, read 30 random
    `named_in_claim` attributions against their passage and ingredient list, and report
    wrong attributions. `single_ingredient` was checked on the full run instead
    ([report](../spec-0009-single-ingredient-check.md)): 360 random confirmed labels, no
    label wrong; on the 200 read claim by claim, 620 of 624 claims right.
12. A label whose only active is a `TBD` row: single-ingredient, to `group = None` with
    that row's `name` and `ingredient_id`. Two `TBD` actives with different names: not
    single-ingredient.
13. A label with `Calories`, `Protein` and `Calcium` rows, named "Whey Protein Vanilla":
    not single-ingredient; its claim "supports calcium intake" is `named_in_claim` to
    Calcium, "builds lean muscle" is `product_level`. The same rows named "Calcium 600
    Chews": single-ingredient, to Calcium.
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
    Calcium and Vitamin D; "red blood cell production and iron" does not drop Iron.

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
  ([report](../spec-0009-single-ingredient-check.md)) showed the opposite: on 465 labels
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
  absorption of creatine"): it is invalid, not an ingredient claim. This spec handles
  the subject side only (the rule above, purpose claims). Dropping the content is the
  relation step's: an absorbed, taken-up or produced target that is an active of the
  same label gives no edge, and a claim left with no edge is dropped. The rest of the
  claim stays: "easy to absorb iron for healthy blood support" still says iron supports
  blood health. Absorption of something the label does not contain is a real claim
  ("vitamin c helps iron absorption" on a product without iron). 67 single-ingredient
  and 1,015 newly `product_level` purpose claims of the full run are of this kind.
