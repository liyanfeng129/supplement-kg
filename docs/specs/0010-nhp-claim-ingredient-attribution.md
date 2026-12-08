# NHP purpose/risk → ingredient attribution in iDISK

- **Status:** proposed
- **Date:** 2026-10-16; revised 2026-11-25 (screen added, sentence cutting fixed, measurements updated)
- **Scope:** new `engine/repositories/idisk/` (`paths.py`, `loader.py`); new `attribute_nhp` and its types in
  `engine/services/ingredient_attribution/` (`service.py`, `schema.py`, new `excluded_dsi.txt`, new
  `nhp_screen.txt`); ADR 0002 v13 ("Structure today" gains `repositories/idisk/`; no rule changes); new
  `tests/test_idisk_loader.py`; tests added to `tests/test_ingredient_attribution.py`.

Governed by ADR 0002 (latest version) and ADR 0003. Builds on spec 0009, whose three bases and their order this spec
reuses.

Out of scope: mapping a sentence to an iDISK relation type (`is_effective_for`, `has_adverse_reaction`, …), any LLM
step (the screen's `check` sentences go to a later spec, [Q-C](#open-questions)), DSLD-only products (spec 0009), and
saving the attributions.

## Why

In iDISK 2.0 only the Canadian products (those with an `NHP_ID`) have a `Purpose` and a `Risk`: 65,097 and 63,623 of
71,364 products. Both are Health Canada licence text, and both sit on the **product** (`DSP.csv`). iDISK never ties
them to an ingredient: all its `is_effective_for` and `has_adverse_reaction` edges come from MSKCC.

The ingredients are there. `dsp_dsi.csv` links 71,295 NHP products to their DSIs (316,163 links whose `Source`
contains `NHP`), and these links hold **medicinal ingredients only** (`Magnesium stearate` has none). So one link
means one active: 36,860 products have exactly one, and for them the licence's purpose is that ingredient's purpose,
0009's `single_ingredient` argument.

Per sentence, before the screen and the exclusion list, by the rules below (notebook 19 §5–6):

| basis | purpose | risk |
|---|---|---|
| `single_ingredient` | 72,284 (34%) | 108,058 (39%) |
| `named_in_claim` | 17,452 (8%) | 5,444 (2%) |
| `product_level` | 122,536 (58%) | 165,942 (59%) |

What differs from 0009 is the input: ingredients are iDISK DSIs, not DSLD rows, and claims are licence text, not an
extraction's claim list. Licence text has no extraction step to decide what a claim is, so this spec adds a
**screen** that drops sentences that are not a purpose or a risk.

## In short

Per NHP product:

1. **Cut** Purpose and Risk into sentences (Risk first into its sections).
2. **Screen** each sentence: drop it if it is not a purpose or a risk.
3. **Attribute** each kept sentence by 0009's three questions, in order:
   1. Does the product have exactly one DSI? The sentence goes to it (`single_ingredient`).
   2. Otherwise, does the sentence name one or more of the product's DSIs? It goes to each one named
      (`named_in_claim`).
   3. Otherwise it stays on the product (`product_level`).

```
caller (notebook)
  products    = idisk.loader.load_entity("DSP")          # DSP.csv rows, dicts
  ingredients = idisk.loader.load_entity("DSI")          # DSI.csv rows, dicts
  links       = idisk.loader.load_relation("dsp_dsi")    # dsp_dsi.csv rows, dicts
  attribute_nhp(products, ingredients, links) ─► list[NhpClaimAttribution]   # no I/O beyond its two .txt files
```

## The iDISK repository

`engine/repositories/idisk/`, one folder per data source (ADR 0003). No `store.py`: the release is downloaded, never
written.

- `paths.py`: `DATA_ROOT = REPO_ROOT / "datasets" / "iDISK2.0" / "Data"`, holding `Entity/<name>.csv` and
  `Relation/<name>.csv`.
- `loader.py`:
  - `load_entity(name)`, `name` one of `DSI`, `DSP`, `D`, `Dis`, `SS`; `load_relation(name)`, `name` one of `dsi_d`,
    `dsi_dis`, `dsi_ss`, `dsp_dsi`.
  - Rows are `dict[str, str]` with the CSV's own column names, read as UTF-8; an empty cell is `""`. Multi-valued
    cells (`NHP_ID`, `NHP_Name`, … with ` | `) are left as they are.
  - An unknown `name` raises `ValueError`; a missing file raises `FileNotFoundError`.

## Products and ingredients

- **Products:** `DSP.csv` rows with a non-empty `NHP_ID`, `Active` and `Discontinued` alike.
- **A product's DSIs:** the distinct `DSI` of its `dsp_dsi` rows whose `Source` contains `NHP`. DSLD-only links
  describe a US label, not this licence, and are not used.
- **Excluded DSIs** (`excluded_dsi.txt`, one `iDISK_ID` per line with a `#` comment saying why). An excluded DSI
  **counts** as one of the product's DSIs but is **never attributed to**; a product whose only DSI is excluded is
  `product_level`. Starting list:
  - `DSI000155` "acid": over-merged through UMLS C0001128 "Acids" (its names include Taurine, Beta-alanine and
    L-arginine); 1,034 NHP products link to it, 117 as their only DSI.
  - `DSI001229` "IU": a unit, not an ingredient; linked only to `DSP000000` (saw palmetto), which it makes a
    two-ingredient product.

**A product is single-ingredient** when it has exactly one DSI and that DSI is not excluded.

## Sentences

1. **Repair line breaks.** A line break between two lowercase letters is removed (`functio\nn` → `function`); any
   other line break becomes a space. 13,387 Purpose and 28,676 Risk fields break a word this way.
2. **Purpose** is one block. **Risk** is cut at `|` into sections. A section that starts with a header (text before
   the first `:`, at most 40 characters, starting uppercase, no `.`) has that header as its `section` and the text
   after the colon as its body; otherwise `section = None`. Three headers cover nearly all sections: `Cautions and
   Warnings`, `Contra-Indications`, `Known Adverse Reactions`. Empty sections are dropped.
3. **Cut into sentences** after `.`, `!` or `?` when the next non-space character is an uppercase letter or `(`,
   **except** after `e. g.`, `e.g.`, `i. e.`, `i.e.` and `St.`. This splits run-together sentences
   (`…fats and proteins.Helps in…`). Without the exception, `e.g. HIV` and `St. John's wort` leave fragments such as
   "if you have an immune compromised condition e g" (2,026 sentences on five checklist lines alone). Sentences are
   stripped; empty ones are dropped.
4. `index` counts a product's kept sentences of one kind from 0, across Risk sections.

Known misses, accepted: sentences glued with no stop (`…prior to useIf you have…`) stay one sentence; spaces inside
words (`pri or`, `reac h`) are not repaired in the text.

## Screen

Drops sentences that are not a purpose or a risk, before attribution. It follows spec 0009 Q-A (decided 2026-10-16):
a caution tied to a condition of the user (pregnancy, breastfeeding, age, a medication, a disease, an allergy) is a
risk; one with no condition, or whose only condition is the product's own effect ("if symptoms persist or worsen"), is
boilerplate. This is narrower than the extraction rulebook's `def.risk`, which would keep "see a doctor if symptoms
persist"; NHP follows 0009, as DSLD's renderer checklist does.

**Screen key.** After the line-break repair: lowercase, every run of non-alphanumerics becomes one space, trimmed.
The **squashed key** is the screen key with all spaces removed; it is used only to match the drop groups, so a word
broken by a space (`reac h`) still matches.

Each sentence, in order:

1. **On the list.** If `(kind, key)` is in `nhp_screen.txt`, its verdict applies: `drop` removes the sentence,
   `keep` keeps it with `screen = "checklist"`.
2. **Purpose, not on the list:** kept, `screen = "none"`.
3. **Risk, not on the list:** the rules below. `drop` removes it; `keep` keeps it with `screen = "rule"`; anything
   else is kept with `screen = "check"`.

### The list: `nhp_screen.txt`

The 300 most frequent screen keys of each kind, each decided once by reading it. They cover 59.5% of Purpose and
56.6% of Risk sentences, because licence text is written from Health Canada monographs and repeats word for word.
Source: [`docs/nhp-claim-candidates.md`](../nhp-claim-candidates.md), made by
[`docs/nhp-claim-candidates.py`](../nhp-claim-candidates.py) and pre-ticked by Claude, to be reviewed by the user.

- One line per key: `<kind>\t<keep|drop>\t<key>`, then `#` and the reason code. Blank and `#` lines are ignored.
- A ticked line is `drop`, an unticked one `keep`; a line flagged `⚑` (an open case) is left out of the file until
  decided.
- Reason codes, from the extraction rulebook and 0009:

| code | not a claim because | e.g. |
|---|---|---|
| `R4c` | a product type, names no effect | "homeopathic medicine", "vitamin mineral supplement", "workout supplement" |
| `R4a` | true of any product | keep out of reach of children, seals, storage, flammable, poison control |
| `R4b` | describes the product or how to apply it | allergen lines, eye contact, rinse, do not swallow |
| `Q-A` | no condition of the user, or only the product's effect | "if symptoms persist or worsen", "for external use only", "use only as directed" |
| `empty` | no content | "none", "n a", "in such a case discontinue use" |

Kept although frequent: dose and duration limits, "for adult use only", allergy lines, every caution tied to
pregnancy, a medication or a disease. As pre-ticked: Purpose 19 lines dropped (10,355 sentences), Risk 58 lines
(45,060 sentences).

### The tail

The sentences outside the list ([sample](../nhp-claim-tail-sample.md), 50 of each kind):

- **Purpose:** 2 of 50 not a purpose, plus 3 `vague` ([Q-A](#open-questions)). Clean enough: no rules.
- **Risk:** 10 of 50 not a risk (20%), all from the list's own groups in a wording the list misses. Screened by
  rules.

### Risk rules

A sentence is **drop** when its squashed key matches a drop group and its key names no condition and no side effect;
**keep** when it names a condition or a side effect, or matches a caution template and no drop group; otherwise
**check** (both a drop group and a condition, or nothing at all).

| drop group (squashed key) | e.g. |
|---|---|
| symptoms persist | "if symptoms persist or worsen…", "…if your cardiovascular condition worsens" |
| children | "keep out of (the) reach of children", "keep away from children" |
| seal | "seal", "tamper", "packaging is damaged" |
| poison control | "poison control", "accidental ingestion", "if swallowed", "overdose", "enough drug in this package" |
| storage | "store in…", "keep in a cool…", "protect from light", "away from heat / open flame", "flammable" |
| eyes | "avoid contact with eyes", "keep out of eyes", "if contact occurs", "rinse…" |
| external use | "for external use only" (at the start) |
| as directed | "use (only) as directed" (whole sentence) |
| empty | "none", "n a", "nil", "none known" (whole sentence) |

| keep rule (screen key, whole words) | e.g. |
|---|---|
| a condition of the user | pregnancy, breastfeeding, taking, medication, drug, disease, disorder, diabetes, blood pressure, surgery, allergy, "children under N", "for/in/by children", kidney, liver, heart, cancer, ulcer, epilepsy, immune, bleeding, infection |
| a side effect | "may cause", "has been known to occur", "has been reported", "some people may", "if you experience" |
| a caution template | starts "do not use/take/exceed", "avoid use", "contraindicated", "stop use", "discontinue use", "reduce dose"; or contains "prior to use if", "if you have/are/suffer", "for adults only", "not intended for", "use beyond N" |

"Children" alone is not a condition, or "keep out of reach of children" would never drop; and a template alone does
not outweigh a drop group, or "do not use if seal is broken" would never drop.

The exact patterns are in [`docs/nhp-claim-screen-rules.py`](../nhp-claim-screen-rules.py); `attribute_nhp` uses
the same ones. Measured on the 121,360 Risk tail sentences (51,017 distinct):

| verdict | sentences | right on the 341 labelled lines it was built on | right on a fresh sample (seed 20261126) |
|---|---|---|---|
| keep | 87,068 (72%) | 247 of 248 | 40 of 40 |
| drop | 9,908 (8%) | 53 of 53 | 18 of 20 |
| check | 24,384 (20%; 10,759 distinct) | | about half are claims |

Known errors:

- **keep:** the template "more than N" also catches persist-boilerplate ("…if sleeplessness persists continuously for
  more than 3 weeks", "…if discomfort persists for more than 7 days…").
- **drop:** sentences glued without a stop, where a real side effect sits beside boilerplate ("…stop use … if skin
  irritation develops keep out of the reach of children…", "appetite loss digestive disturbances if symptoms
  persist…").

Near-duplicate clustering was tried to shrink the tail first and gives little: 51,017 distinct → 49,184 with spaces
squashed → 46,850 at Jaccard 0.9, and at 0.8 clusters start chaining unrelated sentences.

## Attribution, per kept sentence

As 0009, in order:

1. **`single_ingredient`**: the product is single-ingredient. The sentence goes to that DSI.
2. **`named_in_claim`**: the sentence names one or more of the product's non-excluded DSIs. It goes to **every** DSI
   it names.
3. **`product_level`**: otherwise. `ingredients` is empty.

**A DSI's names** are its `Name`, `NHP_Name` and `DSLD_Name`, each split at `|` and stripped. **`Common Names` is
not used:** it is MSKCC's list and holds disease words (`cancer` is a common name of 6 DSIs).

**Match key.** Lowercase; every run of characters other than letters and digits becomes one space; a single letter
followed by a space and a digit is joined (`b 12` → `b12`); trimmed. So `Vitamin B12`, `vitamin B-12` and
`Vitamin B 12` all key to `vitamin b12`. A name whose key is shorter than 3 characters is never matched.
(`dsld_cleaning.normalise` is not used: it drops quantities, turning `Vitamin B 12` into `vitamin b`.)

**A name matches** when its key occurs as whole words in the key of one piece of the sentence, cut at `,` `;` `:` `(`
`)` `.` `!` `?`. So a name never crosses punctuation: `Multi-vitamin, a factor in…` does not name Vitamin A. A hyphen
is not a cut.

## Interface

```python
# engine/services/ingredient_attribution/schema.py (beside 0009's types)
@dataclass(frozen=True)
class DsiRef:
    dsi_id: str              # iDISK_ID, e.g. "DSI000002"
    name: str                # DSI.csv Name

@dataclass(frozen=True)
class NhpClaimAttribution:
    dsp_id: str              # the product's iDISK_ID
    kind: str                # "purpose" | "risk"
    section: str | None      # Risk section header; None for purpose or a headerless section
    index: int               # position among the product's kept sentences of this kind
    text: str                # the sentence, line breaks repaired
    screen: str              # "checklist" | "rule" | "check" | "none"
    basis: str               # "single_ingredient" | "named_in_claim" | "product_level"
    ingredients: tuple[DsiRef, ...]   # empty for product_level; in ingredients order

    def to_dict(self) -> dict: ...
```

```python
# engine/services/ingredient_attribution/service.py
def attribute_nhp(products: list[dict], ingredients: list[dict],
                  links: list[dict]) -> list[NhpClaimAttribution]:
    """Screen every Purpose and Risk sentence of every NHP product and attribute the kept ones to DSIs."""
```

- Inputs are the loader's rows. A link whose `DSI` is not in `ingredients` raises `KeyError` (none does in the
  release); links to products not in `products` are ignored.
- Output is in `products` order, then purpose before risk, then sentence order. Dropped sentences are absent.
- No I/O beyond reading `excluded_dsi.txt` and `nhp_screen.txt` once; no model, no randomness; inputs unchanged.

| Function | Does |
|---|---|
| `load_entity(name)`, `load_relation(name)` (public, `repositories/idisk/loader.py`) | read one CSV of the release into rows |
| `attribute_nhp(products, ingredients, links)` (public, `service.py`) | loads the two lists; indexes DSIs, their names and each product's NHP DSIs; per product repairs, cuts, screens and attributes |

No other function: repair, cutting, screen, match key and matching stay inline in `attribute_nhp` (CODING_STANDARDS
rule 1).

## Acceptance

1. `load_entity("DSP")` and `load_relation("dsp_dsi")` return rows with the CSV's columns, `""` for empty cells;
   `load_entity("Foo")` raises `ValueError`. Tests patch `paths.DATA_ROOT`.
2. **Sentences.** Risk `Cautions and Warnings: A. B. | Contra-Indications: C. | ` gives three sentences, sections
   `Cautions and Warnings`, `Cautions and Warnings`, `Contra-Indications`, indexes 0, 1, 2. `…fats and
   proteins.Helps in…` is two sentences; `(e. g. blood thinners)`, `e.g. HIV` and `St. John's wort` are not cut.
   `functio\nn` reads `function`.
3. **Screen.** With a test `nhp_screen.txt`: a `drop` key is absent from the output; a `keep` key has
   `screen = "checklist"`. Not on the list: "Keep out of reac h of children." and "Do not use if seal is broken."
   are dropped; "Do not use if you are pregnant." has `screen = "rule"`; "Keep this and all medication out of reach
   of children." has `screen = "check"`; a Purpose sentence has `screen = "none"`.
4. **Single ingredient.** A product with one NHP DSI: every kept sentence is `single_ingredient` to it. A product
   with one NHP DSI and one DSLD-only DSI is single-ingredient.
5. **Named.** A product with two NHP DSIs: a sentence naming one is `named_in_claim` to it alone; naming both goes to
   both; naming none is `product_level`.
6. **Excluded.** A product whose only DSI is excluded: all `product_level`. An excluded DSI and one other: not
   single; a sentence can be `named_in_claim` to the other only.
7. **Matching.** `Multi-vitamin, a factor in good health` does not name Vitamin A; `vitamin B-12` and `Vitamin B 12`
   both name a DSI named `Vitamin B12`; `Iron` does not match `ironman`; a two-character key never matches; a
   `Common Names` entry never matches, an `NHP_Name` entry does.
8. Products without `NHP_ID` produce nothing; inputs are unchanged after the call.
9. **On the full release**, in notebook 19: counts per basis × kind × screen, beside the table in [Why](#why); and
   `docs/nhp-claim-screen-rules.py` reproduces the rule figures above. Then, in conversation, read 30 random
   `named_in_claim` and 30 random `single_ingredient` attributions against the product's ingredient list and report
   wrong attributions.

## Open questions

- **Q-A: Vague purposes.** "A factor in the maintenance of good health", "provides antioxidants", "source of
  electrolytes", and the bare topic "athletic support": 37 flagged list lines, 26,251 sentences, and 3 in 50 of the
  Purpose tail. By the DSLD pilot's reveal decisions ("for optimal health", "bone support" = purpose) they are
  purposes; they name no target, so they give no usable relation. Keep or drop?
- **Q-B: French.** About 1,200 Risk fields hold French, usually beside the English on the same licence. Proposed:
  drop French sentences when the licence also has the English; needs that checked on a sample first.
- **Q-C: The `check` sentences** (10,759 distinct Risk sentences). Proposed: one more rule round on the clear repeats
  ("external use only" mid-sentence, "if new symptoms develop", "take with food", "if condition worsens") and the
  "more than N" error, then a local LLM pass on the rest, tested against the 341 labelled lines and the fresh
  samples. A later spec; it decides how the verdicts reach `attribute_nhp`.
- **Q-D: Naming is not being about.** Licence sentences repeat word for word, so one wrong match repeats hundreds of
  times: "Helps in the absorption and use of calcium and phosphorus" (a vitamin D claim) matches Calcium 892 times;
  "Zinc supplementation can cause a copper deficiency" matches Copper as well as Zinc. Same rule and weakness as
  0009's `named_in_claim`; acceptance 9 measures how often. Fixed per-sentence rules for the frequent cases are one
  way out.
- **Q-E: Homeopathic products.** 4,324 products say "homeopathic" in their Purpose; the bare "Homeopathic medicine"
  lines are dropped by the list (`R4c`), their Risk sentences are not. Dropping the products is a filter on
  `products` by the caller.
- **Q-F: Provenance and saving.** These sentences are regulator-approved licence text; 0009's are manufacturer claims
  extracted by a model. Whatever saves either keeps that apart; where it is saved is 0009 Q-C.

## Measured in

- [notebook 19](../../notebooks/19_nhp_claims.ipynb): products, ingredient links, Purpose and Risk content, basis
  shares, naming in multi-ingredient products.
- [`docs/nhp-claim-candidates.md`](../nhp-claim-candidates.md): the list, pre-ticked, to be reviewed.
- [`docs/nhp-claim-tail-sample.md`](../nhp-claim-tail-sample.md): 100 tail sentences, labelled.
- [`docs/nhp-claim-screen-rules.py`](../nhp-claim-screen-rules.py): the Risk rules and their measurement.
