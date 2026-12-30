# EU claims: the register as single claims, each with its subject

- **Status:** proposed 2026-12-12; scope changed 2026-12-21 after the user's review. Nothing built in `engine/`.
- **Date:** 2026-12-12. Until 2026-12-21 this spec went on to targets and triplets. The user's decision: this step
  only finds the claims and splits them into single ones. Finding the target in a claim is spec 0015's step, for EU
  as for DSLD and NHP.
- **Evidence:** `docs/spec-0017-eu-claims.py` (seconds) builds `data/eu_register/split/claims.jsonl`, checks it, and
  prints the numbers in "Results". `docs/spec-0017-eu-check.py` prints the register's own numbers.
- **Scope:** new `engine/repositories/eu_register/` (`paths.py`, `schema.py`, `loader.py`; no store, the register is
  downloaded), new `engine/services/eu_claims/` (`schema.py`, `service.py`), `tests/test_eu_claims.py`, the next
  versions of ADR 0002 and ADR 0003, and a cell in notebook 21.

Governed by ADR 0002 (latest version) and ADR 0003. Reads the EU Register of nutrition and health claims
(`datasets/eu_claims/health_claims_official.csv`) and changes nothing in it. Feeds spec
[0018](0015-claims-to-triplets/0018-merged-claims-table.md), which puts the claims of all sources in one table.

Out of scope: targets, their type and their direction (0015); linking a subject to a node (0016).

## In short

2,337 register claims become **2,585 single claims**: one statement about one or more named subjects, in English,
word for word as registered. Each carries EFSA's verdict.

| verdict | register claims | what is read | single claims |
|---|---:|---|---:|
| `authorised` | 269 | the claim text | 269 |
| `non_authorised` | 1,683 | EFSA's health relation; the claim text where there is none | 1,719 |
| `not_assessed` | 384 | the claim text, if it is about one specific ingredient (241) | 585 |
| *risks, from the conditions of use* | 12 | the sentence that names the danger or the dose | 12 |

The one revoked claim is left out.

## The register

| | count |
|---|---:|
| rows | 3,342 |
| claims (`policy_item_code`) | 2,337 |
| Authorised / Non-authorised / Revoked | 269 / 2,067 / 1 |
| Art.13(1) general function / Art.13(5) new science / Art.14(1)(a) disease-risk reduction / Art.14(1)(b) children | 2,070 / 162 / 46 / 59 |

**A claim is a `policy_item_code`, not a row.** A code's rows share the same claim, substance, status, article and
health relation, with no exceptions. They differ only in the EFSA question, entry id, reasons and legislation.
`policy_item_id` is also one per code, and gives the `claim_id`.

## 1. Which text is the claim

A register claim has two texts: the applicant's **claim text**, and the **health relation**, EFSA's short name for the
effect it assessed.

**Authorised: the claim text.** It is short and is the wording EU law allows. 228 of the 269 also have a health
relation. Claude read all 228 pairs: 188 say the same thing, the health relation covers more in 31, they are shifted
in 6 and about different things in 3 (manganese's "protection of cells from oxidative stress" has "metabolism of
fatty acids").

**Refused, with a health relation (1,459): the health relation.** It is what EFSA judged. An applicant's text often
names several effects, and EFSA made one claim of each: "Necessary for healthy teeth, bones, hair, skin and nails" is
5 claims for vitamin B1. In 100 random pairs, the claim text named further effects in 37, and for 22 of those no other
claim has the same text, so EFSA gave no verdict on them. The claim text is kept in `source_sentence`.

**Refused, health relation empty (224): the claim text.**

**"not validated" (384): verdict `not_assessed`, a new value.** All 384 were refused because the food was "not
sufficiently characterised for a scientific assessment". EFSA did not judge the effect, so `non_authorised` would say
too much. They are claims all the same, as DSLD's and NHP's are, which nobody assessed either. They are kept when
they are about **one specific ingredient**:

| | register claims |
|---|---:|
| one specific ingredient: kept | 241 |
| a mixture: left out | 84 |
| a food group, diet or product type ("Fruit", "Mediterranean diet", "Low-energy beverages"; `not_specific.tsv`): left out | 59 |

This line comes from five cases the user judged: two strains kept, a vegetable-rich diet, low-energy beverages and a
"too messy" four-strain mixture left out. See Q-A.

## 2. From a claim text to single claims

1. **Cut** at line breaks, bullets, sentence ends (spec 0010's rule) and `;`. After "Clarification provided", only what
   follows is kept.
2. **Drop what is not a claim about the substance** (`not_claims.tsv`, 105 texts read by Claude):

   | why | example | times |
   |---|---|---:|
   | what the product is or contains | "probiotic", "Contains antioxidant/s" | 53 |
   | a general fact | "High cholesterol is a risk factor in the development of coronary heart disease." | 33 |
   | cut off in the register | "reduces f" | 12 |
   | too general | "Treatment of diseases" | 7 |
   | a form label or footnote | "Is claim a picture: No" | 6 |

3. **Split a statement that still makes several claims** (`split_claims.tsv`, 42 texts, by hand). Two claim verbs are
   two claims: "Reduce mental and emotional stress | enhance memory". A list under one verb stays one claim: "maintenance
   of normal hair and nails". So does a claim with its means: "contributes to normal bowel function by increasing stool
   frequency". This is how the DSLD extraction splits (its prompt, rule 3).
4. **Translate** the 14 claims that are not in English (`english.tsv`). Every other claim is word for word in the
   register, which the script checks.

**The general facts matter most.** EU law has a disease-risk claim name a risk factor: "Plant sterols have been shown to
lower blood cholesterol. High cholesterol is a risk factor in the development of coronary heart disease." The second
sentence is about cholesterol, not plant sterols, and reading it as a claim would make plant sterols act on heart
disease. It stays in `source_sentence`, so the disease is not lost.

## 3. The subject

The register names the substance, so nothing has to be attributed. `subjects.tsv` cleans the name: a combination
becomes its components, a bracket synonym the main name, a plant its Latin name, and a strain keeps its designation
but drops collection numbers. A claim about two substances gives two rows with one `claim_id`.

**A branded mix is a product** (`products.tsv`, 24 names, 22 products). "regulat®.pro.kid.BRAIN contributes to mental
and cognitive development of children" is about the product, not about its probiotics. Such a claim has
`subject_kind = "product"` and keeps the ingredients in a column. This is what 0018 does with a DSLD claim that no
ingredient can be tied to. A combination whose claim names its ingredients ("Calcium and vitamin D help …") keeps them
as subjects.

The subject is handed over as a name. Spec 0016 links the names of all sources together, and `wrong_links.tsv` goes to
it: 16 links its lookup makes that Claude read as wrong (Plant stanols → Plant). With that lookup, 227 of the 269
authorised claims, 1,076 of the 1,678 refused ones and 69 of the 241 not assessed have a subject that is in iDISK.

## 4. Risks

Every register claim is a benefit. Risks stand only in the conditions EU law sets on using 12 authorised claims:

| column | claims | text |
|---|---:|---|
| `restrictions_of_use` | 7 | "Warning of choking to be given for people with swallowing difficulties …" (glucomannan, guar gum, pectins, HPMC) |
| | 1 | betaine: "a daily intake in excess of 4 g may significantly increase blood cholesterol levels" |
| | 1 | lactase: "tolerance to lactose is variable and they should seek advice …" |
| `condition_of_use` | 3 | DHA and EPA: "not to exceed a supplemental daily intake of 5 g of EPA and DHA combined" |

They become rows with `section = "risk"`. Whether one is an adverse reaction or a caution is the kind step's question,
as for DSLD and NHP. The other 8 restrictions only say where a claim may be printed ("shall not be used for foods
targeting children"), and give nothing.

## Results

| section | verdict | register claims | single claims | distinct texts | rows |
|---|---|---:|---:|---:|---:|
| purpose | authorised | 269 | 269 | 268 | 308 |
| purpose | non_authorised | 1,678 | 1,719 | 667 | 1,991 |
| purpose | not_assessed | 241 | 585 | 371 | 585 |
| risk | authorised | 12 | 12 | 4 | 14 |
| **all** | | **2,188** | **2,585** | **1,309** | **2,898** |

One row is one claim about one subject. There are 859 subjects, 22 of them products. 164 register claims give more than
one single claim, at most 16. 5 refused claims give none, because their text holds no claim.

The row, in `claims.jsonl` (rebuilt, not tracked):

| field | value |
|---|---|
| `claim_id` | `eu:<policy_item_id>:<index>`; for a risk `…:restriction` or `…:condition` |
| `code`, `claim_type`, `substance` | as registered |
| `section`, `verdict` | `purpose` or `risk`; `authorised`, `non_authorised` or `not_assessed` |
| `text` | the single claim |
| `read` | the column it comes from |
| `source_sentence`, `health_relation` | the full claim text and EFSA's health relation, for reference |
| `subject`, `subject_kind`, `ingredients` | the subject; `ingredient` or `product`; a product's ingredients |

**Checked:** every text word for word in its column; no repeated (claim, subject); every authorised claim present. The
25 whole claims the user reviewed come out as they answered. Claude read 100 random claims (seed 7) and found no
fragment, no form label and no second claim left in one.

## For the next step (spec 0015)

- **A target needs its direction.** The user saw it on "Slimaluma® helps to control hunger/appetite", which had become
  "supports hunger". About 160 of the earlier EU triplets had this fault, and "reduction of appetite" and "increase in
  appetite" had become the same triplet. So the step that finds "appetite" must also record that the claim lowers it.
  This goes against spec 0016 part 2 ("edges carry no direction").
- **`objects.tsv` is a test set, not an input.** It holds Claude's targets for 1,760 EU texts from the earlier version
  (`docs/spec-0017-eu-split.py` joins them). 0015 can measure itself on them, after adding the direction. They have not
  been reviewed by a person.

## Interface

```python
# engine/repositories/eu_register/schema.py
ClaimType = Literal["Art.13(1)", "Art.13(5)", "Art.14(1)(a)", "Art.14(1)(b)"]
Status = Literal["Authorised", "Non-authorised", "Revoked"]


@dataclass(frozen=True)
class EuClaim:
    """One claim of the EU register (a policy_item_code), with the rows it was published in."""

    policy_item_id: int        # the float string "755369.0" read as 755369
    code: str                  # policy_item_code, e.g. POL-HC-6201
    substance: str             # nutrient_subst_food_no_html, as published
    claim_type: ClaimType
    status: Status
    text: str                  # claim, as published
    health_relation: str       # as published: "" when empty, "not validated" kept
    rows: tuple[dict, ...]     # every published row of this code, columns by their published names
```

```python
# engine/repositories/eu_register/loader.py
def read_claims() -> list[EuClaim]:
    """Every claim in the register, one per policy_item_code, in the order of their first row."""
```

```python
# engine/services/eu_claims/schema.py
@dataclass(frozen=True)
class SingleEuClaim:
    """One claim of the EU register about one or more subjects. Fields are the row's, in Results."""

    claim_id: str
    section: Literal["purpose", "risk"]
    verdict: Literal["authorised", "non_authorised", "not_assessed"]
    text: str
    read: str
    source_sentence: str
    subjects: tuple[str, ...]        # names, as spec 0016 links them
    subject_kind: Literal["ingredient", "product"]
    ingredients: tuple[str, ...]     # a product's ingredients; else empty
```

```python
# engine/services/eu_claims/service.py
def split_eu(claims: list[EuClaim], decisions: EuDecisions) -> list[SingleEuClaim]:
    """Every register claim as single claims, by parts 1 to 4, in register order."""
```

`EuDecisions` holds the hand-made `.tsv` files, read by the repository. The service reads no files.

## Acceptance

1. `read_claims` returns 2,337 claims from 3,342 rows, and `policy_item_id` is an int.
2. An authorised claim with a health relation → its claim text. A refused one → the health relation, with the claim text
   in `source_sentence`. A refused one with an empty cell → its claim text.
3. "not validated" about one strain → `not_assessed`. About "Vegetable-rich diet", or about four strains → nothing.
4. "Plant sterols have been shown to lower … High cholesterol is a risk factor …" → one claim.
5. "* Helps to strengthen natural defences\r\n* Stimulates immune system" → two claims, bullets gone.
6. "Reduce mental and emotional stress and enhance memory" → two claims. "maintenance of normal hair and nails" → one.
7. "Calcium and vitamin D help …" → one claim, two subjects. "regulat®.pro.kid.BRAIN …" → subject the product.
8. A register text that no decision file knows raises an error, so a new download cannot pass unread.
9. On the full register, notebook 21 reproduces the table in Results.

## Open questions

- **Q-A: Mixtures that EFSA did not assess.** 84 claims are left out on the strength of one reviewed case. They include a
  few near-synonyms, such as "Inulin/oligofructose" (9 claims). **Proposed:** leave them out.
- **Q-B: Spec 0013's `Verdict`** has two values. **Proposed:** add `not_assessed` there when this is built.
- **Q-C: Foods among the assessed claims.** Water, walnuts and sugar-free chewing gum keep their claims, because EFSA did
  assess them. **Proposed:** keep them here, and let 0016 decide which subjects get a node.
- **Q-D: A new register download** needs its new names and texts read by hand. **Proposed:** accept. The register changes
  slowly, and acceptance test 8 catches what is new.
