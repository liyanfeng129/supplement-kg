# NHP purpose/risk → ingredient attribution in iDISK

> **Changed by spec [0019](0019-nhp-claim-cleaning.md), built 2026-12-27.** Cutting and screening now live in
> `engine/services/nhp_cleaning/`, French is dropped, and `attribute_nhp` takes the cleaned claims and links more names.
> The counts below are from before.

- **Status:** agreed in grilling 2026-12-09 and built the same day ([results](#built-2026-12-09)). The screen list is
  reviewed: the user accepted the Risk half of [`docs/nhp-claim-candidates.md`](../../nhp-claim-candidates.md) as
  pre-ticked on 2026-12-09 (Q15 below). Revised the same day after the user began reviewing the output: Purpose
  is cut into sentences at `;` too, and the `;` opening run is gone (Q17); after reading 200 sentences, a sentence
  needs 3 letters or digits (Q18), and a lowercase part after a `;` stays its own claim but takes the DSIs of the
  claim before it (Q19). After reading 2,000 sentences, a Risk match only inside "(e.g. …)" or only right before
  "deficiency" is no longer sure (Q20, agreed; built 2026-12-12). Revised twice on 2026-12-12:
  Q21 asked DSLD's name confirmation and spec 0014's model question of one-DSI products, and Q22 withdrew both the
  same day, because Health Canada's own ingredient lists show that one `has_ingredient` link is one medicinal
  ingredient ([evidence](#one-link-is-one-ingredient-q22-2026-12-12)).
- **Date:** 2026-10-16; revised 2026-11-25 (screen added, sentence cutting fixed, measurements updated); revised
  2026-12-09 after spec 0009's acceptance (grilling, decisions [below](#decided-2026-12-09)): reads the release
  through spec 0013's `read_release`, purpose matches are sure only in the opening run, each attribution says what it
  leaves open, French is kept for a later step, and `index` is stable across screen revisions.
- **Scope:** new `attribute_nhp` and its types in `engine/services/ingredient_attribution/` (`service.py`,
  `schema.py`, new `excluded_dsi.txt`, new `nhp_screen.txt`); ADR 0002 v17 ("Structure today": `ingredient_attribution/`
  also attributes NHP licence text; §5 names `NhpClaimAttribution` and `DsiRef`; no rule changes); tests added to
  `tests/test_ingredient_attribution.py`; a notebook cell for acceptance 11. Q21's code was
  removed with Q22 (ADR 0002 v19). No repository change: the release is read
  by spec 0013's `engine/repositories/idisk/`. Notebook 19 § 7 runs acceptance 11.

Governed by ADR 0002 (latest version) and ADR 0003. Builds on spec 0009, whose three bases, their order, the opening
run and the `open` / `candidates` marks this spec reuses.

Out of scope: mapping a sentence to an iDISK relation type (`is_effective_for`, `has_adverse_reaction`, …), any LLM
step (the screen's `check` sentences go to a later spec, [Q-C](#open-questions)), DSLD-only products (spec 0009),
and saving the attributions.

## Why

In iDISK 2.0 only the Canadian products (those with an `NHP_ID`) have a `Purpose` and a `Risk`: 65,097 and 63,623 of
71,364 products. Both are Health Canada licence text, and both sit on the **product** (`DSP.csv`). iDISK never ties
them to an ingredient: all its `is_effective_for` and `has_adverse_reaction` edges come from MSKCC.

The ingredients are there. `dsp_dsi.csv` links 71,295 NHP products to their DSIs (316,163 links whose `Source`
contains `NHP`), and these links hold **medicinal ingredients only** (`Magnesium stearate` has none). So one link
means one active: 36,743 products have exactly one that is not excluded, and for them the licence's purpose is that
ingredient's purpose, 0009's `single_ingredient` argument.

Per sentence, before the screen and the exclusion list, by the 2026-11-25 rules (notebook 19 §5–6; `named_in_claim`
then took a match anywhere):

| basis | purpose | risk |
|---|---|---|
| `single_ingredient` | 72,284 (34%) | 108,058 (39%) |
| `named_in_claim` | 17,452 (8%) | 5,444 (2%) |
| `product_level` | 122,536 (58%) | 165,942 (59%) |

Under this version, after the screen, purpose `named_in_claim` is 9,690 sentences and 7,936 purpose sentences carry
an `open = "claim"` candidate ([Built](#built-2026-12-09) has every count).

What differs from 0009 is the input: ingredients are iDISK DSIs, not DSLD rows, and claims are licence text, not an
extraction's claim list. Licence text has no extraction step to decide what a claim is, so this spec adds a
**screen** that drops sentences that are not a purpose or a risk.

## In short

Per NHP product:

1. **Cut** Purpose and Risk into sentences (Risk first into its sections). Every sentence gets its `index` here.
2. **Screen** each sentence: drop it if it is not a purpose or a risk. French sentences are not screened; they are
   kept, marked `check`.
3. **Attribute** each kept sentence by 0009's three questions, in order:
   1. Does the product have exactly one DSI? The sentence goes to it (`single_ingredient`).
   2. Otherwise, does the sentence name one or more of the product's DSIs where the rule is sure? A risk may name
      it anywhere but in an example list "(e.g. …)" or right before "deficiency"; a purpose must open with it. It
      goes to each one named that way (`named_in_claim`).
   3. Otherwise it stays on the product (`product_level`).

   A purpose that names a DSI only later, or a risk that names it only as an example or a deficiency, carries it
   as a candidate (`open = "claim"`), never attributed.

```
caller (notebook)
  release = idisk.loader.read_release()                      # spec 0013: every entity and relation, as published
  attribute_nhp(release) ─► list[NhpClaimAttribution]         # no I/O beyond its two .txt files
```

## Products and ingredients

Read from the `Release` ([spec 0013](../0013-pilot-knowledge-graph.md)): `Entity` rows of type `DSP` and `DSI`, and
`Relation` rows of type `has_ingredient` (`start` a DSP, `end` a DSI).

- **Products:** `DSP` entities with a non-empty `columns["NHP_ID"]`, `Active` and `Discontinued` alike.
- **A product's DSIs:** the distinct `end` of its `has_ingredient` relations whose `source` contains `NHP`, in
  relation order. DSLD-only links describe a US label, not this licence, and are not used.
- **Excluded DSIs** (`excluded_dsi.txt`, one `iDISK_ID` per line with a `#` comment saying why). An excluded DSI
  **counts** as one of the product's DSIs but is **never attributed to** and never a candidate; a product whose only
  DSI is excluded is `product_level`. The list:
  - `DSI000155` "acid": over-merged through UMLS C0001128 "Acids" (its names include Taurine, Beta-alanine and
    L-arginine); 1,034 NHP products link to it, 117 as their only DSI.
  - `DSI001229` "IU": a unit, not an ingredient; linked only to `DSP000000` (saw palmetto), which it makes a
    two-ingredient product.

**A product is one-DSI** when it has exactly one DSI and that DSI is not excluded: 36,743 products. It is
single-ingredient, whatever its name.

**No name confirmation** (decided 2026-12-09, Q10; replaced by Q21 and restored by Q22, both 2026-12-12). 0009 requires the product's name to name a DSLD label's single
ingredient, because the unconfirmed DSLD labels it found wrong came from Nutrition Facts rows and DSLD grouping
errors. NHP links have neither: they list the licence's medicinal ingredients. The product name confirms the DSI on
17,695 of the 36,743 (48%); the rest miss because iDISK names DSIs by Latin binomial (Fennel → *Foeniculum vulgare*),
pinyin or chemical name, or the product has a brand name. Of 40 unconfirmed and 20 confirmed single products read
(seed 20261209), none had the wrong DSI. So there is no `open = "label"` here.

### Known limits: iDISK's DSIs

Attribution goes to the DSI as iDISK has it. Some large DSIs merge other substances, which makes a few single products
wrong; excluding those DSIs would lose hundreds of right products each (Calcium alone has 325), so they stay
(decided 2026-12-09, Q11). Splitting or merging DSIs is mapping work (0009 Q-D), not attribution.

- `Calcium`'s 26 names include HMB, D-glucarate, fructoborate, hypochlorite and phytate; *Panax ginseng*'s include
  *P. notoginseng* and American ginseng; *Allium sativum*'s include bear garlic. A name search found 5 single products
  made wrong by this: Calcium D-Glucarate, Notoginseng Capsules, Ginseng/Aralia Quinquefolia, Wild Bear Garlic,
  Bearlic. Magnesium, Iron and L-Glutamine merge a few names more mildly.
- `Ethyl alcohol` merges synephrine, DMAE and "Sweet Orange alcohol"; its 344 single products are all sanitizers, so
  none is affected.
- CoQ10 is two DSIs: `DSI000044` (its IUPAC name, 278 single products) and `DSI000553` Ubiquinone (270).
- Head-word DSIs: `DSI000483` "oil" (seal oil, algal oil, …; 218 single products), `DSI000110` "Oil" (62) and
  `DSI001477` "water" (34) name what an ingredient is made of, not which one. Found in acceptance 11's reading
  ("Arctic Ultra-Pure" → "oil").

## Sentences

1. **Repair line breaks.** A line break between two lowercase letters is removed (`functio\nn` → `function`); any
   other line break becomes a space. 13,387 Purpose and 28,676 Risk fields break a word this way.
2. **Purpose** is one block. **Risk** is cut at `|` into sections. A section that starts with a header (text before
   the first `:`, at most 40 characters, starting uppercase, no `.`) has that header as its `section` and the text
   after the colon as its body; otherwise `section = None`. Three headers cover nearly all sections: `Cautions and
   Warnings`, `Contra-Indications`, `Known Adverse Reactions`. Empty sections are dropped.
3. **Cut into sentences** after `.`, `!` or `?` when the next non-space character is an uppercase letter or `(`,
   **except** after `e. g.`, `e.g.`, `i. e.`, `i.e.` and `St.`; **Purpose is also cut at every `;`** (decided
   2026-12-09, Q17): there a `;` joins separate claims, "Vitamin C helps in …; Helps in wound healing; Biotin helps
   …". A part after a `;` that starts lowercase is a **continuation**: still its own claim ("Prevents cavities; or
   reduces the incidence of cavities" is two), but it is about what the claim before it is about (Q19, below under
   Attribution). Risk is not cut at `;`, where it mostly joins a caution to its consequence, "… has been known to
   occur; in which case, discontinue use". This splits run-together sentences
   (`…fats and proteins.Helps in…`). Without the exception, `e.g. HIV` and `St. John's wort` leave fragments such as
   "if you have an immune compromised condition e g" (2,026 sentences on five checklist lines alone). Sentences are
   stripped; a sentence with fewer than 3 letters or digits is empty, dropped, and gets no `index` (Q18: the 244 kept
   before were all debris, initials cut apart, "N." "A.", "S." "O.", list numbers "1.", "Dr.").
4. **`index`** counts a product's sentences of one kind from 0, across Risk sections, **before the screen**: a
   dropped sentence leaves a gap (decided 2026-12-09, Q9). Spec 0013's claim id `nhp:<product id>:<purpose|risk>:<i>`
   uses it, so an id depends only on the licence text and this cutter, never on a revision of the screen.

Known misses, accepted: sentences glued with no stop (`…prior to useIf you have…`) stay one sentence; spaces inside
words (`pri or`, `reac h`) are not repaired in the text.

## Screen

Drops sentences that are not a purpose or a risk, before attribution. It follows spec 0009 Q-A (decided 2026-10-16):
a caution tied to a condition of the user (pregnancy, breastfeeding, age, a medication, a disease, an allergy) is a
risk; one with no condition, or whose only condition is the product's own effect ("if symptoms persist or worsen"), is
boilerplate. This is narrower than the extraction rulebook's `def.risk`, which would keep "see a doctor if symptoms
persist"; NHP follows 0009, as DSLD's renderer checklist does.

The screen stays here although a later claim-kind step (spec 0015, Out of scope) will also find non-claims (decided
2026-12-09, Q3): without it, about 55,000 list-dropped sentences (children, seals, storage, "if symptoms persist")
would be attributed, each repeated on thousands of single-ingredient DSIs.

**Screen key.** After the line-break repair: lowercase, every run of non-alphanumerics becomes one space, trimmed.
The **squashed key** is the screen key with all spaces removed; it is used only to match the drop groups, so a word
broken by a space (`reac h`) still matches.

Each sentence, in order:

1. **French.** If the sentence is French (below), it is kept with `screen = "check"`, purpose and risk alike; the
   list and the rules are not applied.
2. **On the list.** If `(kind, key)` is in `nhp_screen.txt`, its verdict applies: `drop` removes the sentence,
   `keep` keeps it with `screen = "checklist"`.
3. **Purpose, not on the list:** kept, `screen = "none"`.
4. **Risk, not on the list:** the rules below. `drop` removes it; `keep` keeps it with `screen = "rule"`; anything
   else is kept with `screen = "check"`.

### French

Decided 2026-12-09 (Q14, closes the old Q-B). French licences have **no** English twin: of 1,283 French Risk fields,
none shares its `NHP_ID` with an English one. Dropping French would remove these licences' text outright: 1,250
products have French-only Risk (4,804 French Risk sentences on 1,258 products) and 616 French-only Purpose (1,496
sentences on 622). The list and the rules are English, so they cannot judge French; `check` hands these sentences to
the later step (Q-C), which can translate or judge them. Attribution runs as for any sentence: `single_ingredient` is
right in any language; name matching mostly misses.

**A sentence is French** when, on its repaired text (accents intact), lowercased, it holds a letter from
`àâçéèêëîïôûùüÿœ` and at least one of the words below, or at least two of the words, each matched as a whole word
(not preceded or followed by a letter `a`–`z` or `à`–`ÿ`): `ne pas`, `si vous`, `le`, `la`, `les`, `des`, `pour`,
`avec`, `consulter`, `enceinte`, `du`, `une`, `vous`, `et`, `est`, `au`, `aux`, `ou`, `un`, `de`. 15 of 15 detections
read were French.

### The list: `nhp_screen.txt`

The 300 most frequent screen keys of each kind, each decided once by reading it. They cover 59.5% of Purpose and
56.6% of Risk sentences, because licence text is written from Health Canada monographs and repeats word for word.
Source: [`docs/nhp-claim-candidates.md`](../../nhp-claim-candidates.md), made by
[`docs/nhp-claim-candidates.py`](../../nhp-claim-candidates.py), pre-ticked by Claude. The Purpose half is reviewed by
the user (2026-11-26, rules `U1`–`U4`); the Risk half was accepted by the user as pre-ticked (2026-12-09, Q15):
59 Risk lines are `drop`.

- One line per key: `<kind>\t<keep|drop>\t<key>`, then `#` and the reason code. Blank and `#` lines are ignored.
- A ticked line is `drop`, an unticked one `keep`.
- Left out of the file: the `split` lines (fragments the cutter's exception no longer makes) and the `French` lines
  (French sentences skip the list).
- Reason codes, from the extraction rulebook, 0009 and the user's review:

| code | not a claim because | e.g. |
|---|---|---|
| `R4c` | a product type, names no effect | "homeopathic medicine", "vitamin mineral supplement", "workout supplement" |
| `R4a` | true of any product | keep out of reach of children, seals, storage, flammable, poison control |
| `R4b` | describes the product or how to apply it | allergen lines, eye contact, rinse, do not swallow |
| `Q-A` | no condition of the user, or only the product's effect | "if symptoms persist or worsen", "for external use only", "use only as directed" |
| `U1` | says what the product **is**, not what it is **for** | "provides antioxidants", "source of probiotics", "an antioxidant" |
| `U3` | "helps to prevent X deficiency" on a product that is X | "helps to prevent vitamin b6 deficiency" |
| `empty` | no content | "none", "n a", "in such a case discontinue use" |

Kept although frequent: dose and duration limits, "for adult use only", allergy lines, every caution tied to
pregnancy, a medication or a disease; and, by the user's review (decided 2026-12-09, Q4–Q6):

- **`U1 keep`:** what the product is for, however general: "a factor in the maintenance of good health", "an
  antioxidant for the maintenance of good health", "athletic support" (closes the old Q-A on vague purposes).
- **`U4`:** a purpose that needs condensing ("calcium intake when combined with sufficient vitamin d … may reduce the
  risk of developing osteoporosis") is kept; condensing it is the NER's (spec 0015).
- **Absorption:** "helps in the absorption and use of calcium / phosphorus" (4 lines) is kept. It sits almost only on
  vitamin D products (290 of 328, 559 of 604, …), where it is vitamin D's claim and calcium is not an ingredient. As
  in 0009 Q-E, absorption of the product's own ingredient is dropped later, by the relation step, not here.
- **Role:** "source of amino acids involved in muscle protein synthesis" and the 7 other "involved in" lines are
  kept: the role names a function, a `supports` → `Function` target in spec 0013 round 2.

### The tail

The sentences outside the list ([sample](../../nhp-claim-tail-sample.md), 50 of each kind):

- **Purpose:** 2 of 50 not a purpose, plus 3 vague ones that `U1 keep` keeps. Clean enough: no rules.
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

The exact patterns are in [`docs/nhp-claim-screen-rules.py`](../../nhp-claim-screen-rules.py); `attribute_nhp` uses
the same ones. Measured on the 121,360 Risk tail sentences (51,017 distinct):

| verdict | sentences | right on the 341 labelled lines it was built on | right on a fresh sample (seed 20261126) |
|---|---|---|---|
| keep | 87,068 (72%) | 247 of 248 | 40 of 40 |
| drop | 9,908 (8%) | 53 of 53 | 18 of 20 |
| check | 24,384 (20%; 10,759 distinct) | | about half are claims |

These figures predate the French step, which moves French Risk sentences to `check` first.

Known errors, left for Q-C's rule round so they are measured together (decided 2026-12-09, Q7):

- **keep:** the template "more than N" also catches persist-boilerplate ("…if sleeplessness persists continuously for
  more than 3 weeks", "…if discomfort persists for more than 7 days…").
- **drop:** sentences glued without a stop, where a real side effect sits beside boilerplate ("…stop use … if skin
  irritation develops keep out of the reach of children…", "appetite loss digestive disturbances if symptoms
  persist…").

Near-duplicate clustering was tried to shrink the tail first and gives little: 51,017 distinct → 49,184 with spaces
squashed → 46,850 at Jaccard 0.9, and at 0.8 clusters start chaining unrelated sentences.

## Attribution, per kept sentence

As 0009, in order:

1. **`single_ingredient`**: the product is one-DSI. The sentence goes to that DSI, whatever it says.
2. **`named_in_claim`**: the sentence names one or more of the product's non-excluded DSIs, and at least one match
   is **sure** (below). It goes to **every** DSI matched surely.
3. **`product_level`**: otherwise. `ingredients` is empty.

**A DSI's names** are its `Name`, `NHP_Name` and `DSLD_Name`, each split at `|` and stripped. **`Common Names` is
not used:** it is MSKCC's list and holds disease words (`cancer` is a common name of 6 DSIs).

**Match key.** Lowercase; every run of characters other than letters and digits becomes one space; a single letter
followed by a space and a digit is joined (`b 12` → `b12`); trimmed. So `Vitamin B12`, `vitamin B-12` and
`Vitamin B 12` all key to `vitamin b12`. A name whose key is shorter than 3 characters is never matched.
`dsld_cleaning.normalise` is not used (decided 2026-12-09, Q2): licence text never went through it, and it drops
quantities, turning `Vitamin B 12` into `vitamin b`.

**A name matches** when its key occurs as whole words in the key of one piece of the sentence, cut at `,` `;` `:` `(`
`)` `.` `!` `?`. So a name never crosses punctuation: `Multi-vitamin, a factor in…` does not name Vitamin A. A hyphen
is not a cut. The **sentence key** is the pieces' keys joined by one space, in order; the opening run below reads it.

**Which matches are sure** (decided 2026-12-09, Q12, Q16, Q19, Q20):

- in a **risk** sentence, a match is sure unless it is an **example** or a **deficiency** (Q20). An example lies
  inside a parenthesis opened by `e.g.` (`(e.g.`, `(e. g.`, `(e.g.,`), up to its `)` or, if none, the sentence end:
  "Do not use if you are taking health products that affect blood coagulation (e. g. blood thinners, … fish oils,
  vitamin E)", "Consumption with other caffeine-containing products (e. g. … guarana, maté)". A deficiency is a
  match followed directly by `deficiency` in the sentence key: "Zinc supplementation can cause a copper
  deficiency", "Folate supplementation can mask a vitamin B12 deficiency", "… if you have an iron deficiency". A
  DSI is sure when any of its matches is; a DSI matched only as an example or a deficiency is a **candidate**;
- in a **purpose** sentence, a match is sure when it lies in an **opening run**: the run of matched DSI names, joined
  by nothing, `and` or `or`, that starts the sentence key, or starts right after one of `the`, `our`, `contains`,
  `containing`, `provides`, `supplies`, `includes`, `with`, `adequate`, `high`, `added` at its start. A DSI is sure when any of its
  matches is;
- a purpose **continuation** (a part after a `;` that starts lowercase) whose own opening run names no DSI takes the
  sure DSIs of the part just before it, when that part was kept: "Vitamin D helps in the development and maintenance
  of bones and teeth; helps in the absorption of calcium" gives both parts to Vitamin D, and a chain "Vitamin C helps
  …; helps in connective tissue formation; helps in wound healing" gives all three to Vitamin C (decided 2026-12-09,
  Q19, the user's: "if it is product level claim, [it stays product level]; if it was ingredient, the second claim
  gets the ingredient as well"). 334 purpose continuations are `named_in_claim`; 20 of 20 read right. Of 2,093
  continuations, 1 names a DSI of its own.

(An opening run at each `;` part, added by default after the grilling, is gone since Purpose is cut at `;` (Q17): it read the named DSI right in 27 of 27 cases, but gave it every claim of the whole `;` list,
  "Adequate calcium … helps prevent bone loss" making Emergen-C's 13 other claims, joint pain included, Calcium's.)

A purpose match outside the opening run attributes nothing; its DSI becomes a **candidate** (below).

**0009's object rule is not used** (decided 2026-12-09, Q13). With the opening run in place it only reaches late
matches, which attribute nothing anyway; on NHP it touched no opening-run match, and its one other effect was a
wrong removal ("restore plasma glutamine levels").

**Measured** on multi-DSI products, before the screen (seed 20261209, read by Claude, not reviewed):

| purpose sentences naming a DSI | sentences (distinct) | matches read right |
|---|---|---|
| a match in the opening run | 9,600 (2,891) | 29 of 29 |
| matches only later | 8,066 (1,901) | 45 of 51 (88%) |

Weighted by repetition the late matches are worse: the most frequent, "helps in the absorption and use of calcium and
phosphorus" (×1,125), names Calcium wrongly, as do "calcium intake … sufficient vitamin d" (×226, Vitamin D) and
"collagen formation" (×113, Collagen). The opening run meets 0009's 98% bar; late matches do not. Risk sentences
naming a DSI: 5,589 (1,610 distinct), 4,339 of them only after the opening; 31 of 31 late matches read were right.

**Open questions, marked per sentence.** Every `NhpClaimAttribution` carries `open` and `candidates`, as in 0009:

| `open` | when | `candidates` |
|---|---|---|
| `"claim"` | a sentence of a product with several DSIs names a non-excluded DSI that is not matched surely: in a purpose, outside the opening run; in a risk, only as an example or a deficiency (Q20) | those DSIs |
| `None` | anything else: a single-ingredient product, no match, or only sure matches | empty |

A sentence can
be `named_in_claim` and `open = "claim"` at once.

### Known limits

- **A risk naming another product** outside an example list or a deficiency still matches: "If you are unsure
  whether you are taking enough vitamin B12, consult…" is folate's caution (×67); "… if you are taking protease
  inhibitors" goes to a protease; "free from Sodium saccharine" goes to Sodium. Licence sentences repeat, so one
  wrong text repeats hundreds of times. No per-sentence fix is added (decided 2026-12-09, Q16); Q20's two forms are
  general (the example list and the deficiency, 26 of 31 extras in the 2,000-sample check); target tagging (spec
  0015) is where the rest separate.
- **Q20 also removes some right matches:** the daisy-family allergy "(e. g. Echinacea)" on a product holding
  Echinacea (3 of 278 example matches), an example list missing its `)` that runs to the sentence end (1), sage in
  "other herbs containing thujone (e. g. … sage …)" (1), and "primary systemic L-carnitine deficiency" (1 of 318
  deficiency matches). Each becomes a candidate, not lost.
- **A right purpose match outside the opening run is lost** to a candidate: a list broken by an unmatched name ("green
  tea extract, …") or a compound ("Multi-vitamin + Iron").

## Interface

```python
# engine/services/ingredient_attribution/schema.py (beside 0009's types)
@dataclass(frozen=True)
class DsiRef:
    dsi_id: str              # iDISK_ID, e.g. "DSI000002"
    name: str                # the DSI entity's name

@dataclass(frozen=True)
class NhpClaimAttribution:
    dsp_id: str              # the product's iDISK_ID
    kind: str                # "purpose" | "risk"
    section: str | None      # Risk section header; None for purpose or a headerless section
    index: int               # position among the product's sentences of this kind, before the screen
    text: str                # the sentence, line breaks repaired
    screen: str              # "checklist" | "rule" | "check" | "none"
    basis: str               # "single_ingredient" | "named_in_claim" | "product_level"
    ingredients: tuple[DsiRef, ...]   # empty for product_level; in the product's DSI order
    open: str | None         # "claim" | None
    candidates: tuple[DsiRef, ...]    # the open DSIs, never attributed; empty when open is None

    def to_dict(self) -> dict: ...
```

A type of its own, not 0009's `ClaimAttribution`: an NHP sentence has a product id, a section and a screen verdict,
and its ingredients are DSIs, not DSLD rows.

```python
# engine/services/ingredient_attribution/service.py
def attribute_nhp(release: Release) -> list[NhpClaimAttribution]:
    """Screen every Purpose and Risk sentence of every NHP product and attribute the kept ones to DSIs."""
```

- Input is spec 0013's `Release` (decided 2026-12-09, Q1). A `has_ingredient` relation whose `end` is not a DSI
  entity raises `KeyError` (none does in the release); relations to products without `NHP_ID` are ignored.
- Output is in entity order of the products, then purpose before risk, then sentence order. Dropped sentences are
  absent.
- No I/O beyond reading `excluded_dsi.txt` and `nhp_screen.txt` once; no model, no
  randomness; the release is unchanged.
- Homeopathic products (4,324 say "homeopathic" in their Purpose) are attributed like any other (decided 2026-12-09,
  Q8): their licences are as regulator-approved as the rest, and whether the graph wants their edges is the graph
  step's decision, where the text is visible.

| Function | Does |
|---|---|
| `attribute_nhp(release)` (public, `service.py`) | loads the two lists; indexes DSIs, their name keys and each product's NHP DSIs; per product repairs, cuts, indexes, detects French, screens, and attributes with sure matches and candidates |

No other function: repair, cutting, French detection, screen, match key, opening run and matching stay inline in
`attribute_nhp` (CODING_STANDARDS rule 1).

## Acceptance

Tests build a small `Release` by hand (no file is read but the two lists, which a test may patch).

1. **Sentences.** Risk `Cautions and Warnings: A. B. | Contra-Indications: C. | ` gives three sentences, sections
   `Cautions and Warnings`, `Cautions and Warnings`, `Contra-Indications`, indexes 0, 1, 2. `…fats and
   proteins.Helps in…` is two sentences; `(e. g. blood thinners)`, `e.g. HIV` and `St. John's wort` are not cut.
   `functio\nn` reads `function`.
2. **Index before the screen.** Risk "Keep out of reach of children. Do not use if you are pregnant." gives one
   attribution, index 1.
3. **Screen.** With a test `nhp_screen.txt`: a `drop` key is absent from the output; a `keep` key has
   `screen = "checklist"`. Not on the list: "Keep out of reac h of children." and "Do not use if seal is broken."
   are dropped; "Do not use if you are pregnant." has `screen = "rule"`; "Keep this and all medication out of reach
   of children." has `screen = "check"`; a Purpose sentence has `screen = "none"`.
4. **French.** "Consulter un praticien de soins de santé si vous êtes enceinte." (risk) and "Aide à maintenir la
   santé des os." (purpose) are kept with `screen = "check"`, even when their key is a `drop` line of the test list;
   on a single-ingredient product both are `single_ingredient`. "Do not use if you are pregnant." is not French.
5. **Single ingredient (Q22).** A product with one NHP DSI, Zinc: every kept sentence is `single_ingredient` to it,
   `open = None`, whether the product is named "Zinc 50 mg Tablets" or "Immune Boost". A product with one NHP DSI and
   one DSLD-only DSI is single-ingredient.
6. **Named.** A product with two NHP DSIs, Zinc and Copper: risk "Zinc supplementation can cause a copper
   deficiency" goes to Zinc, `open = "claim"`, Copper the candidate; risk "Do not use with other mineral products
   (e. g. zinc, copper)." is `product_level`, `open = "claim"`, both candidates; risk "Copper (e. g. as copper
   gluconate) may cause nausea." goes to Copper (a match outside the list is sure); risk "Do not use with other minerals (e. g. zinc"
   (no `)`) is `product_level`, Zinc the candidate; purpose "Zinc and copper help maintain immune function" goes to both; purpose "Contains
   zinc for immune function" goes to Zinc; purpose "Helps in the absorption of copper" is `product_level`,
   `open = "claim"`, Copper the candidate; "Helps maintain healthy skin" is `product_level`, `open = None`.
7. **`;` and mixed matches.** Purpose "Helps maintain bones; Zinc helps maintain immune function." is two
   sentences, indexes 0 and 1: "Helps maintain bones" is `product_level`, `open = None`; "Zinc helps maintain immune
   function." goes to Zinc. Risk "Hypersensitivity has been known to occur; in which case, discontinue use." stays
   one sentence. Purpose "Zinc helps maintain copper balance" is `named_in_claim` to Zinc with
   `open = "claim"`, Copper the candidate.
8. **Excluded.** A product whose only DSI is excluded: all `product_level`, `open = None`. An excluded DSI and one
   other: not single; a sentence can be `named_in_claim` to the other only; the excluded DSI is never a candidate.
9. **Matching.** `Multi-vitamin, a factor in good health` does not name Vitamin A; `vitamin B-12` and `Vitamin B 12`
   both name a DSI named `Vitamin B12`; `Iron` does not match `ironman`; a two-character key never matches; a
   `Common Names` entry never matches, an `NHP_Name` entry does.
10. Products without `NHP_ID` produce nothing; the release is unchanged after the call; `candidates` is empty exactly
    when `open` is `None`.
11. **On the full release**, in notebook 19: counts per basis × kind × screen × `open`, beside the table in
    [Why](#why); 36,743 single-ingredient products; and `docs/nhp-claim-screen-rules.py` reproduces the rule figures
    above. Then, in conversation, read 30 random `named_in_claim` and 30 random `single_ingredient` attributions
    against the product's ingredient list and report wrong attributions.

## Open questions

- **Q-C: The `check` sentences** (the rule round is proposed in spec [0019](0019-nhp-claim-cleaning.md), its Q-A
  takes over the model pass) (10,759 distinct English Risk sentences, plus the French ones). Proposed: one more
  rule round on the clear repeats ("external use only" mid-sentence, "if new symptoms develop", "take with food", "if
  condition worsens") and the "more than N" error, then an LLM pass on the rest, tested against the 341 labelled
  lines and the fresh samples; French sentences judged or translated there. A later spec; it decides how the
  verdicts reach `attribute_nhp`.
- **Q-F: Saving.** Provenance is settled by spec 0013: an edge from these sentences has `Source = NHP` and claim id
  `nhp:<product id>:<purpose|risk>:<index>`, apart from DSLD's manufacturer claims. Where the attributions are saved
  is decided by whoever reads them back, as 0009 Q-C.
- **Q-G: The `"claim"` candidates.** 7,877 purpose sentences carry one; Q20 adds 591 risk sentences (278 example and 318
  deficiency matches on the Q19 build). As in 0009 Q-F, a model may decide them
  later, applied only if at least 98% of what it adds is right on a check set.
- **Q-H: The two "oil" DSIs** (proposed with 14 more in spec [0019](0019-nhp-claim-cleaning.md), L3). DSI000110 and
  DSI000483 are over-merged like "acid". Proposed: add them to `excluded_dsi.txt`; about 240 seal and algal oil products then stay `product_level`.

## Built 2026-12-09

`attribute_nhp` on the full release (notebook 19 § 7): 420,502 attributions from 71,364 products, in about 45 s;
32,818 of the 36,743 single-ingredient products keep at least one sentence. Counts are after Q17–Q19; the first
reading below was made before them, on sentences without a `;`. Acceptance 1–10 are tests in `tests/test_ingredient_attribution.py`.
`docs/nhp-claim-screen-rules.py` reproduces the Risk rule figures above exactly (247 of 248 keep, 53 of 53 drop on
the labelled lines; 87,068 / 9,908 / 24,384 tail sentences).

| kind | basis | `none` | `checklist` | `rule` | `check` | of which `open = "claim"` | total |
|---|---|---:|---:|---:|---:|---:|---:|
| purpose | `single_ingredient` | 33,304 | 31,095 | | 718 | | 65,117 |
| purpose | `named_in_claim` | 6,923 | 3,094 | | 3 | 2,128 | 10,020 |
| purpose | `product_level` | 46,335 | 76,046 | | 784 | 5,798 | 123,165 |
| risk | `single_ingredient` | | 38,855 | 27,979 | 13,048 | | 79,882 |
| risk | `named_in_claim` | | 2,069 | 2,237 | 592 | 311 | 4,898 |
| risk | `product_level` | | 67,196 | 57,617 | 12,607 | 280 | 137,420 |

Risk rows are after Q20 (built 2026-12-12): of the 5,178 risk sentences `named_in_claim` before it, 591 now carry
`open = "claim"` with the example or deficiency DSI as candidate, and 280 of them become `product_level` (every
match was one of the two forms). Purpose rows are unchanged.

`check` holds 1,505 French purpose sentences and, in risk, the French ones beside the English tail the rules could
not decide.

**Read** (seed 20261209, by Claude, not reviewed; the notebook prints the same sample):

- 30 `named_in_claim`: every attributed DSI is what the sentence is about (30 of 30). One is not a claim
  ("Calcium and Vitamin D supplement.", screen `none`: a product type, the Purpose tail's known noise); one list
  ("Chromium, Manganese, Magnesium, Zinc, Phosphorus, … Biotin, Vitamin B12 … help the body to metabolize
  carbohydrates") loses its later actives to candidates where an unmatched name (Phosphorus) breaks the run, the
  known limit above.
- 30 `single_ingredient`: 29 of 30 go to the product's ingredient; "Arctic Ultra-Pure" goes to the head-word DSI
  "oil" (Known limits). Two kept sentences are not risks ("Contents under pressure.", a fragment "Caffeine or
  ephedra)"); both are `check`, Q-C's.

### Split check 2026-12-09

At the user's request, Claude read 200 kept sentences (seed 20261212, 100 purpose and 100 risk, uniform, with the
licence text around each), then 40 Purpose parts cut at `;` (seed 20261213, since a uniform draw holds few), under
Q17 as first built (every `;` cut). Not reviewed.

- **Purpose, 100:** 99 are one whole claim. One is debris: "N.A." cut into "N." and "A." (now empty, Q18). Two keep
  list numbering, "(5)Helps to reduce serum triglycerides" and "… calcium and phosphorus. 14." (the next item's
  number); the claim is whole, so it stays.
- **Risk, 100:** 97 are one whole sentence. One holds three: `a) Do not use if you are pregnant or breastfeeding"
  b) "Consult …" c) "Consult …"` (a lettered list with no stops; 355 sentences have `a) … b)`, 135 have `1) … 2)`,
  left as is). Two lean on the sentence before: "These may include … St. John's wort, antidepressants …" (355
  sentences start "These may") and "When this happens, extract a tiny amount …". The `;`-joined cautions ("… has been
  known to occur; In which case discontinue use", "…; do not take this product") read right as one sentence, which
  is why Risk is not cut at `;`.
- **Purpose `;` parts, 40:** 26 are a whole claim. 8 lean on the part before ("to help in the maintenance of
  bones", "or reduces the incidence of cavities", "in the development and maintenance of bones …"). 3 are bare list
  items ("crying", "sore throat", "carbuncles and sores"). 2 are broken where the licence puts `;` inside a sentence
  ("Frankincense is traditionally used in TCM to" | "promote healing of carbuncles"; "maintain eyesight" |
  "membranes and …"). 1 is a citation ("Deijen 1994"). In each of the 13 that are not the citation, the part after the `;` starts
  lowercase. Q18 first answered this by not cutting before a lowercase letter, which joined such a part to the claim
  before it; the user preferred each part to stay its own claim and take the claim before it's DSIs (Q19), so "or
  reduces the incidence of cavities" stays a claim of its own. The cost: bare list items ("crying") and parts broken
  where the licence puts `;` inside a sentence stay separate sentences (5 of the 40). After Q19 the user's examples
  still split per claim (Diamine, Emergen-C, Liquid Ca-Mg).

### 2,000-sample check 2026-12-09

At the user's request, Claude read 2,000 kept sentences of the Q19 build, stratified by kind × basis (seed 20261214,
334 / 333 each, uniform within a stratum, the product's NHP DSIs beside each; the claim before shown when a sentence
starts lowercase). Judged: is the basis right (single: the sentence is the sole ingredient's; named: the sure DSIs
are the subject, none missing, none extra; product: no product DSI is the subject), and is the sentence one whole
claim or caution. A general caution (pregnancy, keep out of reach) on a single or product row is right, not an error.
Not reviewed.

| Stratum | n | Basis wrong | of which | Not one claim | Not a claim |
|---|---|---|---|---|---|
| Purpose single | 334 | 10 (3.0%) | all iDISK's product–DSI link: seal oil → "oil"/"Oil" 5, glucosamine → beta-D-glucopyranose 2, benzocaine → 4-aminobenzoic acid 2, casein → "micelles" 1 | 3 | 10 |
| Purpose named | 333 | 20 (6.0%) | 0 extra; 9 a name iDISK lacks (hops, rosemary, zeaxanthin, "vitamin D" for a Vitamin D3 row); 9 the run broken by an unmatched name ("cyanocobalamin", "B2", a typo), the rest left in `candidates`; 2 iDISK duplicates (Actaea racemosa + Black cohosh) | 3 | 3 |
| Purpose product | 333 | 21 (6.3%) | 14 a name the DSI's names lack (ashwagandha, horse chestnut, celery seed, lavender, olive leaf; 1 a typo); 4 the subject after a non-lead opening ("Neuro-PS phosphatidylserine", "Source of the essential amino acids …"); 3 named in a closing parenthesis ("(folate)"). 7 of the 21 sit in `candidates` | 4 | 6 |
| Risk single | 334 | 9 (2.7%) | all iDISK's product–DSI link: SAMe → L-Methionine, NAC → 2-mercaptopropionic acid 2, nicotine → 2-Propenoic acid, dandelion → Capsicum annuum, capsaicin cream → a corticosteroid, benzocaine, ephedrine, inositol hexaniacinate → Inositol | 6 | 3 |
| Risk named | 333 | 32 (9.6%) | 31 an extra DSI, from "every risk match is sure": an example in "(e.g. …)" 16 (vitamin E in the blood-thinner list 7, guarana in the caffeine list 7, bitter orange 2), "<X> deficiency" 10 (copper, vitamin B12, iron), "protease inhibitors" 2, other 3; 1 iDISK catch-all | 6 | 0 |
| Risk product | 333 | 4 (1.2%) | goldenseal, "Petroselinum" for Petroselinum crispum, "milk by-products" for whey, "nicotinic acid" for Niacinamide | 4 | 2 |

"Not one claim" counts glued claims with no stop ("skinHelps", "disordersCommon:"), a `;` inside a sentence, back
references ("These may include …", "If this occurs") and bare list items. Risk text cut off mid-word in the
source (8) and a trailing list number (2) are not counted. "Not a claim" is mostly product-type lines in Purpose ("Calcium and Vitamin D supplement.",
"SPF 20.", "Nosodes preparation") and "No statement is required." in Risk.

Read against the rules:

- **Single ingredient** is right whenever iDISK's link is right: every one of the 19 errors is a wrong DSI on the
  product, none the rule.
- **Purpose named** never attributed a wrong DSI in 333. Its misses are names (iDISK's name lists, spec 0016's
  ground) and runs broken by a name that matches nothing; half of them sit in `candidates`.
- **Purpose product** is right in 312 of 333; the misses are the same two kinds.
- **Risk named** is the weak rule: the 333 hold 31 extras, all from "every risk match is sure". Two forms hold 26:
  a DSI named only inside a parenthesis opened by "e.g." (the licence's example list), and a DSI named only right
  before "deficiency". Over all 5,178 Risk named sentences these hit 278 and 318 matches. Read in full or in samples
  of 60 and 40: the example form is wrong for 5 of the 278 (the daisy-family allergy "(e. g. Echinacea)" on a
  product holding it 3, a list missing its ")" 1, sage in "other herbs containing thujone (e. g. … sage …)" 1), and
  the deficiency form for 1 of the 318 ("primary systemic L-carnitine deficiency"). Proposed, not built: in Risk, a
  match is not sure when it is only inside "(e.g. …)" or only right before "deficiency"; it goes to `candidates`
  with `open="claim"`, as a late Purpose match does. In the 333 this fixes 26 and breaks 1 (Bellis perennis in
  "(e. g. Bellis perennis)"). The user agreed it the same day (Q20); built 2026-12-12.
- **Splitting** holds: 1.0% of Purpose and 1.6% of Risk sentences are not one claim. The largest kind, a claim
  glued to the next with no stop ("healthHelps"), is in 1,007 sentences (0.24%); a cut at a lowercase letter before
  an uppercase word is wrong for about a third of a 45-sentence sample (brand names "BioAmicus", "NutroxSun",
  "GeloMyrtol"), so it stays as is.

## One link is one ingredient (Q22) 2026-12-12

The user asked how a page showing a name and claims can prove a product single-ingredient. It cannot; the licence
can. Health Canada publishes each licence's medicinal ingredients (LNHPD API), so products were looked up there by
name and company (`data/nhp_attribution_check/health_canada/`).

| One-DSI products | with an official list | one medicinal ingredient, the same as iDISK's |
|---|---:|---:|
| random (seed 5), among those matching exactly one licence | 198 | **198** |
| the 68 drawn for the Q21 review | 63 | **62**; "Minami Mordha Mini I.Q." matches two licences, one with fish oil only, one with vitamin E too |

Claude's blind readings had doubted 21 products by name. 16 have an official list, and all 16 have one medicinal
ingredient: the apple cider vinegar of "Green Tea & Apple Cider Vinegar" and the royal jelly of "American Ginseng
Royal Jelly" are non-medicinal, and "Dandelion Root" is *Capsicum annuum* in Health Canada's own record. So the name
and the model answered whether the name fits, not whether the product is single-ingredient, and they held back right
products.

On the release the rule gives 144,999 `single_ingredient` sentences on 32,818 products, as before Q21.

Limits: the random products are from the 64% of one-DSI products that match exactly one licence by name and company;
a wrong official record stays wrong here (dandelion); a claim about the product's form rather than its ingredient
("whitening" on a fluoride toothpaste) goes to the ingredient.

## Model check (Q21) 2026-12-12, withdrawn by Q22

Kept as history. The code is in `data/nhp_attribution_check/q21_code/`. The full run finished (15,938 of 16,767
products answered yes) and is not applied; the 68-product review was not done.


**The rule.** Of 36,743 one-DSI products, the name confirms 18,225. On the full release (after Q20):
`single_ingredient` sentences fall from 144,999 to 64,937; 993 move to `named_in_claim`; 79,069 sentences on 16,767
products are `open = "label"`. Claude read 200 random confirmed products (seed 20261212, not reviewed): 195 right.
The 5 wrong are iDISK's: 4 seal oils linked to the merged DSIs "Oil" (DSI000110) and "oil" (DSI000483), which hold
seal, algal, palm, pumpkin seed and patchouli oils, as "acid" (DSI000155, excluded) holds acids; and "Lac Caninum"
linked to Lac vaccinum. Without the two oil nodes, 199 of 200 (Q-H below).

**The model.** `docs/spec-0010-check-run.py --sample`: Qwen on 200 random open products (seed 20261212), in about
1.5 minutes; Claude read the same 200 prompts blind beforehand (`docs/spec-0010-check-sample.py`): 192 yes, 4 no, 4
unsure. Qwen answered yes to 182; 178 of them are yes by the reading (97.8%, bar 98%). Of the 4 others, 1 is a no
("Atkins Ontario Ginseng With Royal Jelly", a second substance in the name) and 3 were read unsure (a junk "ester"
DSI on a creatine product, "Red Ginseng" linked to American ginseng, cinnamon on honey lozenges); counting only the
no, 181 of 182. Qwen's 14 misses are mostly brand names of single-active products (toothpastes, sanitizers,
antiperspirants), which stay `product_level`. 9 of the right yes answers go to a badly named DSI (melatonin's is
"acetamide"), right for the product and a node question for spec 0016.

The full run (`--full`, 16,767 products, about 2.5 hours) writes `data/nhp_attribution_check/full/`; it is applied only
after the user's review of 68 products (`docs/spec-0010-check-review-cases.py`, served by
`web/attribution_review/server.py --review data/nhp_attribution_check/review`): 30 Qwen yes, the 18 not yes, and 20
rule-confirmed.

## Decided 2026-12-09

Grilling of this spec against spec 0009 as accepted, spec 0013's built iDISK reader and spec 0015 (Q1–Q16, all at
the recommended answer; the `;` opening run (dropped in Q17), the `open` / `candidates` fields and the separate type by default after
it). Measurements by Claude on the release, not reviewed (scratch scripts, outside the repo).

| # | decision |
|---|---|
| Q1 | read the release with spec 0013's `read_release`; no repository of this spec's own |
| Q2 | keep this spec's match key, not `dsld_cleaning.normalise` |
| Q3 | the screen stays in this spec |
| Q4 | old Q-A closed by the user's `U1`; `U3`, `U4` recorded as list rules |
| Q5 | the 4 absorption lines are kept (two unticked) |
| Q6 | the 8 role lines are kept |
| Q7 | `check` sentences kept and marked; no rule change and no LLM here |
| Q8 | homeopathic products attributed like any other |
| Q9 | `index` counts sentences before the screen |
| Q10 | no name confirmation for NHP single-ingredient. Replaced by Q21 and **restored by Q22**, both 2026-12-12 |
| Q11 | over-merged DSIs are a known limit; `excluded_dsi.txt` stays at two |
| Q12 | purpose `named_in_claim` sure only in the opening run; a late match is a candidate |
| Q13 | no object rule |
| Q14 | French kept with `screen = "check"`; old Q-B closed |
| Q15 | the user reviews the Risk half of the list before the build; accepted as pre-ticked the same day |
| Q16 | risk matches anywhere stay sure; no per-sentence fixes |
| Q17 | Purpose is cut into sentences at `;`, Risk is not; the `;` opening run is dropped (the user's review: "here you need to split the claims, and each claim seems to have ingredient in the sentence") |
| Q18 | a sentence with fewer than 3 letters or digits is empty (after the user asked for 200 sentences to be read, [below](#split-check-2026-12-09)); a `;` cut only before an uppercase letter or `(` was tried the same day and replaced by Q19 |
| Q19 | Purpose is cut at every `;`; a lowercase part after it is its own claim and takes the sure DSIs of the part before it when its own opening run names none (the user: "if it is product level claim, [it stays product level]; if it was ingredient, the second claim gets the ingredient as well") |
| Q20 | a Risk match only inside "(e.g. …)" or only right before "deficiency" is not sure; its DSI is a candidate with `open = "claim"` (after the [2,000-sample check](#2000-sample-check-2026-12-09); the user: "add this in the spec"). Q16 stands for everything else. Agreed; built 2026-12-12 |
| Q21 | the user, 2026-12-12: "apply the process step, the attribution recognition steps you used for dsld". A one-DSI product is single-ingredient only when spec 0009's name rule confirms its DSI (not `Common Names`: it adds 261 products, one right only by a shared word, "Ren Shen" via "Xi yang shen"); else its sentences go through basis 2 and what stays is `open = "label"`, asked by `run_check_nhp` with spec 0014's prompt unchanged; applied only if the sample meets 0014's 98% bar. Built 2026-12-12. **Withdrawn the same day by Q22** |
| Q22 | one non-excluded `has_ingredient` DSI makes a product single-ingredient, with no name confirmation and no model: Q10 again, now [checked against Health Canada's lists](#one-link-is-one-ingredient-q22-2026-12-12). Built 2026-12-12 |

## Measured in

- [notebook 19](../../../notebooks/19_nhp_claims.ipynb): products, ingredient links, Purpose and Risk content, basis
  shares, naming in multi-ingredient products.
- [`docs/nhp-claim-candidates.md`](../../nhp-claim-candidates.md): the list, both halves reviewed by the user.
- [`docs/nhp-claim-tail-sample.md`](../../nhp-claim-tail-sample.md): 100 tail sentences, labelled.
- [`docs/nhp-claim-screen-rules.py`](../../nhp-claim-screen-rules.py): the Risk rules and their measurement.
