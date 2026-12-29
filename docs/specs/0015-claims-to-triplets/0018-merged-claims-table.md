# Merged claims table: DSLD, NHP and EU claims in one shape, before the NER

- **Status:** proposed 2026-12-19, for review. Nothing built in `engine/`.
- **Date:** 2026-12-19; EU part updated 2026-12-21 to spec 0017's single claims.
- **Evidence:** `docs/spec-0018-merge-check.py` (about a minute) builds the table from the real data,
  checks that no claim is lost, and prints every number below.
- **Scope:** new `engine/services/claim_table/` (`schema.py`, `service.py`), `tests/test_claim_table.py`,
  the next version of ADR 0002, and a cell in notebook 21.

Governed by ADR 0002 (latest version) and ADR 0003. Reads what specs 0009, 0010, 0014 and 0017 produce and
changes none of it. Feeds spec [0015](0015-claim-target-ner.md) (the NER) and spec
[0016](0016-deduplication.md) (deduplication).

Out of scope: which ingredient a claim is about (0009, 0010, 0014); cutting EU claims (0017); finding
targets (0015); turning names into nodes and merging edges (0016).

## In short

Three sources make claims: DSLD labels, Canadian licences (NHP) and the EU register. Each is turned into
rows of **one table, one row per (claim, subject)**. From there every step is shared:

- The NER reads the table's **distinct texts**, not its rows: 289,789 instead of 1,249,995.
- Deduplication links the **distinct subject names of all sources together**, so that one ingredient gets one
  node whichever source names it.

Both results come back as new columns, and a groupby on those columns gives one edge per triplet.

## The table

| column | meaning |
|---|---|
| `source` | `DSLD`, `NHP` or `EU_register` (spec 0013's `Source`) |
| `claim_id` | spec 0013's id: `claim:<dsld_id>:<purpose\|risk>:<i>`, `nhp:<DSP id>:<purpose\|risk>:<i>`, `eu:<policy_item_id>:<i>` (0017) |
| `section` | `purpose` or `risk`: where the source printed it. Not the claim's kind (effect, adverse, caution), which has no spec yet |
| `text_id` | the distinct text, see [What the NER reads](#what-the-ner-reads) |
| `subject_kind`, `subject` | who the claim is about, as the source names it (below) |
| `product` | `dsld:<dsld_id>` or the DSP id; empty for EU |
| `basis` | the attribution's basis (0009, 0010); empty for EU |
| `verdict` | EU only: `authorised`, `non_authorised` or `not_assessed` |
| `screen` | NHP only: spec 0010's screen result |

Real rows, with the text shown in place of its id:

| source | claim_id | section | text | subject_kind | subject | verdict |
|---|---|---|---|---|---|---|
| DSLD | claim:62006:purpose:0 | purpose | supports heart health | dsld_group | Fish Oil | |
| NHP | nhp:DSP000001:purpose:1 | purpose | Traditionally used to relieve and soothe minor bladder irritations. | dsi | DSI000001 | |
| EU_register | eu:755405:0 | purpose | Calcium and vitamin D help to reduce the loss of bone mineral in post-menopausal women. | eu_substance | Calcium | authorised |
| EU_register | eu:755405:0 | purpose | *(same text)* | eu_substance | Vitamin D | authorised |

### The subject

| `subject_kind` | source | `subject` holds | distinct |
|---|---|---|---:|
| `dsld_group` | DSLD | the DSLD ingredient group | 1,958 |
| `dsld_name` | DSLD | the name on the label, when DSLD gives no group | 260 |
| `dsi` | NHP | an iDISK DSI id: already a node | 2,446 (since spec 0019) |
| `eu_substance` | EU | one substance the claim is about (0017 part 3) | 838 |
| `product` | all | the product, when no ingredient could be tied to the claim (EU: a branded mix) | 156,127 |

**The subject stays as the source names it.** Linking it here would do spec 0016's work early and once per
source. Today's rules already show what that costs: DSLD's "Coenzyme Q-10" becomes a new node (0016 part 1),
and EU's "Coenzyme Q10" becomes DSI000553 "Ubiquinone".

### The rules

1. **One row per (claim, subject).** A claim about two ingredients is two rows with one `claim_id`.
2. **A claim tied to no ingredient keeps its product as the subject.** No claim is dropped for lacking one.
3. **The same subject counts once per claim.** A label can list one group on two rows. This removes 8,886
   DSLD rows.
4. **Runs of spaces and line breaks in `text` become one space.** Nothing else in the text changes. Spec
   0015's spans point into this text, so their offsets hold for every claim that shares it.
5. **The revoked EU claim is left out** (0017).
6. **An EU condition of use that names a danger or a dose limit is a `risk` row**, `eu:<policy_item_id>:restriction`
   or `…:condition` (12 claims, 0017 part 4).

## Results

| source | section | rows | claims | distinct texts |
|---|---|---:|---:|---:|
| DSLD | purpose | 468,014 | 466,630 | 149,558 |
| DSLD | risk | 356,240 | 355,134 | 43,110 |
| NHP | purpose | 200,533 | 198,302 | 42,037 |
| NHP | risk | 222,310 | 222,200 | 53,775 |
| EU | purpose | 2,884 | 2,573 | 1,305 |
| EU | risk | 14 | 12 | 4 |
| **all** | | **1,249,995** | **1,244,851** | **289,789** |

The script checks that every DSLD claim of the run is in the table, that each `claim_id` has one text, and
that the DSLD ingredient links before rule 3 are spec 0016's 271,245.

**The sources rarely share wording.** Only 105 texts appear word for word in more than one source. So the
sources meet in the graph through spec 0016's linking, not through equal texts.

## What the NER reads

A second table, `texts`, holds each distinct `(source, section, text)` once, with a `text_id`. This is spec
0015's key. `section` is part of it because a substance counts only in a risk text, and 280 texts appear as
both purpose and risk within one source.

```
claims ──distinct (source, section, text)──► texts ──NER (0015)──► spans (text_id, type, span)
   └─────────────────────────── join on text_id ◄──────────────────────┘
```

- **DSLD and NHP: 288,480 texts.** Spec 0015 estimated the whole job at about 314,700, because it counted NHP
  sentences before spec 0010's screen.
- **EU: 1,309 texts,** read like the others. The user decided on 2026-12-21 that 0017 only finds the claims.
  Claude's earlier targets for EU texts (`objects.tsv`) can serve as a test set.

## After the NER

1. Join `spans` on `text_id`: one row per (claim, subject, target).
2. Link the distinct subjects and the distinct spans, over all sources at once (0016 parts 1 and 2), and join
   the results back as `subject_node` and `object_node`.
3. Group by the triplet (0016 part 3): one edge row per group, listing its claims.

## Interface

```python
# engine/services/claim_table/schema.py
SubjectKind = Literal["dsld_group", "dsld_name", "dsi", "eu_substance", "product"]


@dataclass(frozen=True)
class ClaimRow:
    """One claim about one subject, in the shape every source shares. Fields are the columns above."""

    source: Source                   # spec 0013's
    claim_id: str
    section: Literal["purpose", "risk"]
    text: str
    subject_kind: SubjectKind
    subject: str
    product: str | None
    basis: str | None
    verdict: Verdict | None          # spec 0013's
    screen: str | None
```

```python
# engine/services/claim_table/service.py
def merge_claims(dsld: list[ClaimAttribution], nhp: list[NhpClaimAttribution],
                 eu: list[SingleEuClaim]) -> list[ClaimRow]:
    """Every claim of the three sources as rows of one shape: DSLD, then NHP, then EU, in input order."""
```

One function, with its steps inline. It reads and saves no files. `text_id` is assigned by whoever builds
`texts`.

## Acceptance

Tests 1–5 use a few hand-made inputs:

1. A DSLD claim with two ingredients → two rows, one `claim_id`.
2. A DSLD claim with two ingredient rows of one group → one row.
3. A `product_level` claim, DSLD or NHP → one row with `subject_kind = "product"`.
4. An EU claim about "Calcium | Vitamin D" → two rows with the same `verdict`.
5. "relieves  minor\nirritations" → "relieves minor irritations".
6. On the full data, notebook 21 reproduces the results table.

## Open questions

- **Q-A: NHP claims the screen could not decide.** 27,752 claims (12,826 distinct texts) have
  `screen = "check"`. **Proposed:** they stay in the table, and are held back from the NER and the graph until
  0010 Q-C settles them.
- **Q-B: EU subjects as names.** Settled 2026-12-21: 0017 hands over the name, and its `wrong_links.tsv` goes to
  0016 with it.
- **Q-C: Where the table is saved.** It can be rebuilt in about a minute. **Proposed:** decide with the step that
  reads it back, as in 0014 Q-A.
