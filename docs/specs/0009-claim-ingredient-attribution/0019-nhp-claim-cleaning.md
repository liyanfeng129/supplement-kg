# Cleaning NHP claims

- **Status:** accepted and built 2026-12-27: the model screen (Qwen, prompt 1) chosen by the user 2026-12-21, the
  [decision rules](#decision-rules), Q-D and the two linking lists 2026-12-27. Results: [Acceptance](#acceptance).
  The rules were measured with
  [`docs/spec-0019-nhp-cleaning-check.py`](../../spec-0019-nhp-cleaning-check.py), the model screen with
  [`docs/spec-0019-qwen-check.py`](../../spec-0019-qwen-check.py), the decision rules with
  [`docs/spec-0019-decisions-check.py`](../../spec-0019-decisions-check.py).
- **Date:** 2026-12-19, updated 2026-12-27.
- **Scope:** new `engine/services/nhp_cleaning/` (`service.py`, `schema.py`, `nhp_screen.txt` moved here, new
  `nhp_model_drops.txt`);
  `attribute_nhp` in `engine/services/ingredient_attribution/` takes the cleaned claims and gains three rules; new
  `common_names.txt` there, and 16 more lines in `excluded_dsi.txt`; the next ADR 0002 version when the code lands;
  tests. Callers of `attribute_nhp` to update: the spec 0010, 0018 and 0019 scripts, the report script and notebook 19.

Governed by ADR 0002 (latest version). Changes spec [0010](0010-nhp-claim-ingredient-attribution.md): its sections
"Sentences" and "Screen" move to the new service and grow; its attribution rules stay and grow.

Out of scope: running Qwen from the engine (its saved answers are used); DSLD claims; mapping a claim to a
relation type.

## Why

On 2026-12-19 Claude read 3,000 random claims of the 420,502 that `attribute_nhp` keeps, and, for each product with a
claim that was not ok, all its other claims (3,264 more). The readings are Claude's alone: not blind and not reviewed.

| problem | example | in the 3,000 | after the rules |
|---|---|---|---|
| not a claim | "Keep dry.", "Multi-Vitamin." | 161 (5.4%) | 67 |
| ingredient named but not linked | "Ashwagandha is traditionally used …" | 75 (2.5%) | 45 |
| badly cut | "Helps to maintain healthy skinHelps to …" | 46 (1.5%) | 18 |
| linked to a wrong iDISK entry | benzocaine → "4-Aminobenzoic acid" | 31 (1.0%) | 1 |
| **any of these** | | **306 of 3,000 (10.2%)** | **130 of 2,887 (4.5%)** |

The second column comes from running the rules on the same claims they were designed on, so the true rate after the
build will be somewhat higher. Acceptance 6 measures it on new claims.

**What counts** (user, 2026-12-21): that the claims we keep are real claims. Losing some real claims matters less. So
the [model screen](#model-screen) follows the rules and brings the non-claims from 67 of 2,887 (2.3%) to 7 of 2,738
(0.3%), at the cost of 89 real claims (3.2%).

## In short

```
release ──clean_nhp (new)──▶ NhpClaim ──apply_model_screen (new)──▶ NhpClaim ──attribute_nhp (0010)──▶ NhpClaimAttribution
          cut, join, screen              drop what Qwen dropped                link to ingredients
```

1. **Cutting** gets three repairs: split glued sentences, join a sentence that only points back, know more
   abbreviations.
2. **Screening** gets more groups of sentences to drop, the user's [decision rules](#decision-rules), then a
   [model screen](#model-screen) for what the rules miss.
3. **Linking** gets two new ways to find a name, and 16 mixed iDISK entries it never links to.

Cleaning is a service of its own because it answers a different question (what is a claim?) from attribution (which
ingredient is it about?), and it has to run first: a claim cut differently names different ingredients.
`engine/services/dsld_cleaning/` is the precedent on the DSLD side.

## Cutting

As spec 0010, "Sentences", with three changes. **A sentence on the reviewed list (`nhp_screen.txt`) is never split or
joined**: it was read as it stands.

- **C1, split glued sentences** (951 sentences). Cut where a lowercase letter, `)` or a closing quote is followed, with
  no space, by a phrase that opens a claim: "Helps", "Consult", "Do not", "Source of", "Traditionally", … (`OPENER` in
  the script). All 75 cuts read were right.
- **C2, join a risk sentence that only points back** (1,252 with C3) to the sentence before it, with one space: "If
  this occurs, discontinue use.", "These may include …", "In such case …" (`BACK` in the script). It has no meaning
  alone. The joined text is **not put through the word rules again**, only the
  decision rules: it is kept or dropped with the sentence before, and has that
  sentence's `screen`. 44 follow a dropped sentence and go with it (40 read: 39 are "If this happens, rinse with
  water" and the like; one was about side effects).
- **C3, more abbreviations do not end a sentence:** `eg.`, `ie.`, `E. G.`, `G. I.`, `vs.`, `approx.`. Not `etc.`: it
  usually does end one (cutting there was right in 16 of 20). Only in a Risk, where it was measured.

Claim ids stay valid. `index` is counted as today, before any of this. A split sentence keeps its index and its
parts are numbered from 0 in the new field `part`; a joined one leaves a gap. The id is `nhp:<product>:<kind>:<index>`
for part 0, as today, and `nhp:<product>:<kind>:<index>.<part>` for later parts.

## Screening

As spec 0010, "Screen": the reviewed list decides its own sentences, the rules decide the rest. The
[decision rules](#decision-rules) come before both. New: a sentence the old screen keeps, that is neither French nor on the list, is dropped when it falls in one
of these groups. The patterns are in the script.

| group | dropped | example |
|---|---|---|
| purpose: bare description (`U1`) | 2,651 | "Source of electrolytes.", "A multi-vitamin supplement." |
| purpose: deficiency of an ingredient the product holds (`U3`) | 1,113 | "Helps to prevent copper deficiency." |
| purpose: sunscreen factor only | 730 | "SPF 30" |
| risk: how to use, eyes, supervision | 1,028 | "For external use only." |
| risk: symptoms persist | 893 | "If condition persists for more than 72 hours, consult a doctor." |
| risk: storage | 656 | "Refrigerate after opening." |
| risk: nothing stated | 487 | "No statement required." |
| risk: out of reach of children | 385 | "Keep this and all medication out of the reach of children." |
| risk: any reaction, none named | 350 | "Discontinue use if any adverse reactions occur." |
| risk: handling, read the label | 192 | "Single use only." |
| risk: variants of lines the user's checklist marks as no claim | 949 | "Contains soy.", "Do not bandage tightly." |

`U1` and `U3` are the user's decisions in [`docs/nhp-claim-candidates.md`](../../nhp-claim-candidates.md), which so
far apply only to the sentences on the reviewed list. Three limits keep real claims in:

- A purpose that says what the ingredient is **for** is kept: "Source of vitamin C for the maintenance of good
  health". So is a deficiency that names a disease ("iron deficiency anaemia") or an ingredient the product lacks.
- A risk sentence that also names a **condition of the user** or a **side effect** is kept: "Do not store above 25 °C.
  May cause drowsiness" stays if the cutter left it whole.
- "Not a substitute for sleep" is kept, as on the reviewed list. "Do not exceed …" is kept by these groups, but a
  bare one is a caution under the [decision rules](#decision-rules).

Together: 9,434 sentences (2.2% of all claims). None of the 6,264 claims read is dropped unless it was read as no
claim. New samples of 40 were read across all groups and for each group except sunscreen, children, handling and
"read the label" (about 18 each, on an earlier version); apart from "any reaction", below, one drop was arguable ("Doctor's supervision is recommended before administering to babies", now kept). The "any reaction" group
first dropped sentences that named their effect (about 5 of 40); it was narrowed and all 40 of a new sample were right.

## Decision rules

The user's decisions of 2026-12-22 (61 cases, `data/nhp_screen_review/decisions.md`) and 2026-12-27. They come before
the reviewed list, and so reverse some of its lines. The test for a risk: **it must name a target** (a condition of
the user, a drug or drug class, a population, a side effect), or no triplet can be made from it. A risk without one is
a *caution*. Cautions are dropped and stored nowhere; the text stays in the release.

"Newly dropped" counts claims that the word rules, the list and Qwen all kept.

| rule | how it is found | newly dropped | example |
|---|---|---:|---|
| caution | every word of the risk is in a closed list of generic words (`GENERIC`), and it names no age | 7,642 (5,165 on the list) | "Consult … if you are taking any medications.", "Do not exceed the recommended dose." |
| irritation persists | the same words, plus "(skin) irritation" that persists or worsens | 570 (all on the list) | "If irritation persists, consult a doctor." |
| French | as spec 0010 finds it | 4,508 | "Ne pas utiliser si …" |
| bare product type | a purpose made only of type words (`TYPE_WORDS`) | 32; Qwen dropped the rest | "Antacid.", "Acne treatment." |

- **One specific word keeps a risk.** "Consult … if you are taking any medications, as black pepper may alter their
  effectiveness" stays, and so does "If under 18, consult a physician before use."
- **Among the 7,642 cautions,** 4,175 are about unnamed medications, supplements or health conditions, 2,703 about dose
  or duration, and 764 say to take the product hours apart from "other medications". "Prescription medications" counts
  as unnamed. These uses follow from the test; the user's cases had "any" and "other medications".
- **Health conditions** (2026-12-27): "People with health conditions should consult …" is a caution. This replaces the
  user's answers to c003 and c008.
- **Good health** (2026-12-27): a purpose for good health (`GOOD_HEALTH`) is a claim, whatever Qwen says. This brings
  back 4,268 claims.
- **Contents** ("Contains 35 vol.-% alcohol.") are not claims either. They need no rule: Qwen dropped them all, and a
  rule tried for them only hit two real warnings for people with diabetes.

60 random kept sentences that the caution rule drops were read, and 60 restored purposes: all right. On an earlier
version the caution rule dropped "If under 18, consult …", hence the check for an age. During the build the list of
generic words was widened ("occasional", "exceeded", "recur", …), after listing every kept risk with one word outside it.

The rules read the text as joined (C2): "Do not exceed the recommended dose. This may cause diarrhea." is kept.

## Model screen

Qwen reads every sentence the rules keep that is **not on the reviewed list**, as finally cut: 89,434 distinct
sentences, 193,294 claims. It sees the section (Purpose or Risk) and the sentence, nothing else, and answers `claim`,
`not_claim` or `unsure` ([prompt](../../spec-0019-qwen-prompt.md)). Only `not_claim` is dropped; `unsure` or no valid
answer keeps the sentence.

Tested on the claims Claude read, reviewed-list claims included in the counts:

| | kept claims that are none: rules only | with Qwen | real claims lost |
|---|---:|---:|---:|
| the random 3,000 | 67 of 2,887 (2.3%) | 7 of 2,738 (0.3%) | 89 of 2,820 (3.2%) |
| other claims of products with an error | 163 of 3,094 (5.3%) | 23 of 2,825 (0.8%) | 129 of 2,931 (4.4%) |

The prompt was written before Qwen had read any of these sentences and was not changed after. It was **chosen** over
the others below on these same sentences, and the readings are Claude's, unreviewed; acceptance 6 gives the real rate.

**Full run** (2026-12-21): Qwen answered `not_claim` for 10,016 of the 89,434 sentences, which is 24,634 of the 193,294
claims. Claude read 1,500 random kept claims and 500 random drops on 2026-12-22, unreviewed:

| | Qwen alone | with the decision rules |
|---|---:|---:|
| kept claims that are none | 6 of 1,500 (0.4%) | 6 of 1,451 (0.4%) |
| dropped claims that are real | 196 of 500 (39%) | 82 of 418 (20%) |

The second column has two causes: the good-health claims come back, and 33 drops read as claims are cautions under the
user's test. About 4,000 real claims stay lost.

| claims | purpose | risk | all |
|---|---:|---:|---:|
| today | 198,302 | 222,200 | 420,502 |
| after the word rules | 195,072 | 216,577 | 411,649 |
| after Qwen | 184,751 | 202,264 | 387,015 |
| after the decision rules, by the script | 187,615 | 190,916 | 378,531 |
| **as built** | **187,600** | **190,948** | **378,548** |

Products with a claim go from 64,981 to 63,496.

In the test, what is lost is mostly general ("Source of iron for the maintenance of good health", in wordings not on the reviewed
list; the decision rules now keep these), but also some warnings ("Do not use if you are allergic to any of the ingredients.").

Other prompts tried on 2026-12-21, in the random 3,000:

| prompt | non-claims kept | real claims lost | why not |
|---|---:|---:|---|
| name the kinds of statement, a rule drops some; `check` sentences only | 36 of 2,846 (1.3%) | 10 (0.4%) | leaves more non-claims |
| "is it boilerplate?", with a list of types | 32 of 2,821 (1.1%) | 31 (1.1%) | keeps what is not on the list |
| the same, with five types added from its misses | 11 of 2,789 (0.4%) | 42 (1.5%) | on the other claims 59 of 2,930 (2.0%), against 23 of 2,825 (0.8%); drops age limits |

## Linking

Three changes to spec 0010, "Attribution, per kept sentence". Products with one ingredient are linked as today.

- **L1, common names** (3,793 claims gain a link). iDISK names plants in Latin, so "Ashwagandha is traditionally used
  …" finds no *Withania somnifera*. A new list, `common_names.txt`, gives a DSI more names; they match like its other
  names (in a purpose only in the opening run, in a risk anywhere but an example). Proposed content:
  [88 names](../../spec-0019-common-names.txt), taken from the licences: a name that opens the purposes of at least 3
  products, at least 90% of which hold the same ingredient. That gives 134 phrases; Claude took out the 46 that are
  no ingredient names ("workout", "starts to") or pair wrongly ("vitamin K"). 80 new links read, none wrong.
  iDISK's own `Common Names` column stays unused (spec 0010): it holds disease words.
- **L2, a closing list names the ingredient** (677 claims). In a purpose, names in a parenthesis that ends the
  sentence are sure, unless it opens with "e.g.": "Helps in connective tissue formation (vitamin C)." 90 read, all
  right.
- **L3, 16 more entries are never linked** (2,709 claims lose a wrong or unclear link).
  [The list](../../spec-0019-mixed-entries.txt) joins `excluded_dsi.txt`. Each merges different substances under one
  name: "4-Aminobenzoic acid" is benzocaine in all 266 claims whose licence could be checked, "oil" is seal oil in 327
  of 328. An excluded entry still counts as one of the product's ingredients, so no other ingredient inherits its
  claims. This answers spec 0010's Q-H.

Health Canada's own list, downloaded 2026-12-12, gives the real ingredient for 1,639 of the 2,709. Using it needs new
ingredients beside iDISK's and belongs to the LNHPD spec ([Q-B](#open-questions)).

## Interface

```python
# engine/services/nhp_cleaning/schema.py
@dataclass(frozen=True)
class NhpClaim:
    dsp_id: str              # the product's iDISK_ID
    kind: str                # "purpose" | "risk"
    section: str | None      # Risk section header; None for purpose or a headerless section
    index: int               # position among the product's sentences of this kind, before joins, splits and the screen
    part: int                # 0, or the position among the parts of a split sentence (C1)
    text: str                # line breaks repaired; a joined sentence holds both texts
    screen: str              # "checklist" | "rule" | "check" | "none", as spec 0010; "check" no longer holds French
    continues: bool          # a purpose part after ";" that starts lowercase, its predecessor kept (0010 Q19)

# engine/services/nhp_cleaning/service.py
def clean_nhp(release: Release) -> list[NhpClaim]:
    """Cut the Purpose and Risk of every NHP product into claims and drop the sentences that are none."""

def apply_model_screen(claims: list[NhpClaim]) -> list[NhpClaim]:
    """Drop the claims whose sentence Qwen answered `not_claim`, except purposes for good health."""

# engine/services/ingredient_attribution/service.py
def attribute_nhp(release: Release, claims: list[NhpClaim]) -> list[NhpClaimAttribution]:
    """Attribute cleaned NHP claims to the DSIs of their product."""
```

`NhpClaimAttribution` gains `part`; its other fields stay. All three functions return product order, then purpose before
risk, then `index`, then `part`. None calls a model or uses randomness, and none changes the release.

| Function | Does |
|---|---|
| `clean_nhp(release)` (public) | reads `nhp_screen.txt`; per product repairs line breaks, cuts, joins, splits, numbers, screens |
| `apply_model_screen(claims)` (public) | reads `nhp_model_drops.txt`; a claim on the reviewed list, or whose sentence is not in the file, is kept |
| `attribute_nhp(release, claims)` (public, changed) | reads `excluded_dsi.txt` and `common_names.txt`; links each claim |

No other function (CODING_STANDARDS rule 1). `U3` needs the names of the product's ingredients, so `clean_nhp` builds
spec 0010's match key inline too.

`nhp_model_drops.txt` holds the 10,016 sentences Qwen answered `not_claim`, one `<kind>\t<text>` per line, whitespace
collapsed. It is made from the full run's answers, which are not in git (17 MB). After a change to the cutting, new
sentences are not in it and are kept until Qwen has read them.

## Build order

1. **Move.** Cutting and screening go to `clean_nhp` unchanged. The output must equal today's 420,502 attributions,
   field by field, with `part = 0`.
2. **Clean.** Add C1–C3, the drop groups and the decision rules.
3. **Model.** Add `nhp_model_drops.txt` and `apply_model_screen`.
4. **Link.** Add L1–L3. The user accepted both lists 2026-12-27 on Claude's reading, without reading them line by line.

## Acceptance

Tests build a small `Release` by hand, as spec 0010's do.

1. **Move.** Step 1's output equals today's. All spec 0010 tests pass, calling the two functions in turn.
2. **Cutting.** "Helps maintain healthy skinHelps maintain immune function." gives index 0, parts 0 and 1. Risk
   "Rash may occur. If this occurs, discontinue use. Do not use if pregnant." gives index 0 (both first sentences)
   and index 2. "Keep out of reach of children. If this occurs, rinse." gives nothing. "(E. G. Warfarin)" is not cut;
   "warfarin, etc. Consult a doctor." is. A sentence on the list is neither split nor joined.
3. **Screening.** One dropped example per group above, and kept: "Source of vitamin C for the maintenance of good
   health.", "Helps to prevent iron deficiency anaemia.", "Helps to prevent manganese deficiency." on a product
   without manganese, "This product might have hepatotoxic effects; discuss any side effects with your doctor.", "If symptoms of
   digestive upset occur, discontinue use."
   Decision rules: one dropped example per row of their table, also where the reviewed list says keep; and kept: "If
   under 18, consult a physician before use.", the black pepper sentence, "Discontinue use if skin irritation develops
   or increases." Model screen: a sentence in the file is dropped, unless it is on the reviewed list or a purpose for
   good health.
4. **Linking.** On a product with *Withania somnifera* and Zinc: "Ashwagandha is used as a sleep aid." links to the
   first; "Helps maintain skin (zinc)." links to Zinc; "Helps maintain skin (e.g. zinc)." links to nothing. A product
   whose only DSI is on the mixed list is `product_level`; one with a mixed DSI and Zinc is not single-ingredient.
5. **Full release.** The counts match the scripts' (378,531 claims at the end), up to the interplay of rules (a split part may itself be dropped).
6. **New claims.** Claude reads 300 random cleaned claims and 100 random newly dropped sentences, all from products not
   read before. Reported as they come out: the share not ok (today 10.2%) and the share of drops that were real
   claims. At least 98 of the 100 drops must be right; otherwise the group that failed is narrowed and read again.
   This bar is for the word rules, not for Qwen's drops. The 300 are drawn after Qwen's full run from what both keep,
   and the share that is no claim is reported on its own (0.3% in the test).

**Results, 2026-12-27.**

- 1: the move gave the same 420,502 attributions, field by field.
- 2–4: `tests/test_nhp_cleaning.py` and `tests/test_ingredient_attribution.py`. Spec 0010's tests pass, except where this
  spec changes the outcome (French; "Keep this and all medication …"), where the tests were changed.
- 5: [`docs/spec-0019-acceptance-check.py`](../../spec-0019-acceptance-check.py) gives 378,548 claims on 63,496 products,
  17 more than the script, which ran before the review below. 52 of them are off the reviewed list and were never read by Qwen, because a split or a join
  gave a new text.
- 6, Claude's reading, unreviewed, all from products not read before:
  - 99 of 100 newly dropped sentences were right. The wrong one: "Consult … if symptoms persist or worsen and prior to
    use to exclude a diagnosis of prostate cancer."
  - 300 kept claims: 9 not ok (3.0%, was 10.2%): 4 no claims, 1 badly cut, 3 missed links, 1 wrong link. The 4 were
    cautions with a generic word missing from the list, which was then widened.
  - 300 more after that change, read for claim or not: 1 no claim (0.3%) and 3 badly cut.

The architecture review of 2026-12-27 led to two small changes after these readings, 18 claims more: "persist", "children"
and "any reaction" no longer drop a sentence that also names cancer or bleeding (so the wrong drop above is now kept), and "1 g."
is no longer read as an abbreviation. `NhpClaim.to_dict` is in the code but in no spec; whether to keep it is open.

The build also fixed a bug of spec 0010's screen: its "seal" pattern, matched without spaces, hit "Do not u**se al**cohol".

## Open questions

- **Q-A: The non-claims the rules miss.** Answered 2026-12-21: Qwen drops them, see [model screen](#model-screen). It
  reads every sentence off the reviewed list, not only `check`: on `check` alone 31 of 2,832 (1.1%) would remain. The
  bar proposed earlier (98% of the drops right) is given up, because it guards the real claims rather than the kept
  ones. This replaces spec 0010's Q-C.
- **Q-B: The real ingredient behind a mixed entry.** Proposed: the LNHPD spec takes it from the licence (1,639 of 2,709
  claims). There are more mixed entries than these 16: "Beta-carotene" (1,339 claims) is astaxanthin in 96 of the 255
  claims checked, and "L-Methionine" is mostly SAMe. They stay linked until then, because excluding them would also
  lose right links.
- **Q-C: What stays badly cut or unlinked.** Several claims in one sentence with spaces but no stop ("… carbohydrates
  Helps the body …"), lone fragments ("wound healing."), and names the list lacks ("Elder", "Hawthorn"). Proposed:
  accept; names can be added to the list at any time.

- **Q-D: How the answers reach the engine.** Answered 2026-12-27: a step of its own, `apply_model_screen`, applies the
  saved answers from a file in the repo; the user's decision rules win over them. Unlike spec 0014's `run_check` it
  calls no model.

## Calls the user may want to overrule

- A bare sunscreen factor ("SPF 30") says what the product is, so it is dropped like other `U1` cases.
- "If symptoms of digestive upset occur …" is kept: it may be a reaction to the product. "If symptoms persist …" is
  dropped.
- Allergen notes ("May contain traces of gluten.") are dropped, as on the reviewed list. Notes on sodium, alcohol or
  caffeine were first read as claims; since 2026-12-22 they are not, and Qwen drops them.

## Measured with

[`docs/spec-0019-nhp-cleaning-check.py`](../../spec-0019-nhp-cleaning-check.py), about a minute per run; `--left`
prints what stays wrong, `--sample RULE` what a rule touches. The readings are in
`data/nhp_attribution_check/claude_3000/judgements.json`. They were corrected on 2026-12-19: 30 purposes of the form
"Helps to prevent X deficiency" had been read as a missed link (27) or as ok (3), against `U3`; they are no claims. 22
more, variants of lines the user's checklist marks as no claim ("Contains soy"), had been read as claims.

The model screen: [`docs/spec-0019-qwen-check.py`](../../spec-0019-qwen-check.py), `report` for the test, `full` for the
full run. Every prompt tried and its answers are in `data/nhp_attribution_check/qwen_claim/`.

The decision rules: [`docs/spec-0019-decisions-check.py`](../../spec-0019-decisions-check.py), about a minute;
`--sample RULE` prints what a rule touches.
