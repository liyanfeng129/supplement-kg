# Deduplication: one node per concept, one edge per triplet

- **Status:** proposed, for review. Nothing built in `engine/`. Built after spec
  [0015](0015-claim-target-ner.md) (the NER), whose spans it turns into nodes.
- **Date:** 2026-12-09 as "Ingredient linking"; rescoped 2026-12-10 to deduplication. Part 1 is the
  old spec unchanged. Part 2 is spec 0015's "Linking a span to a node", moved here. Part 3 is spec
  0015's one-edge-per-triplet merge, moved here. Spec 0015's Q-E to Q-I moved with them and keep
  their letters.
- **Evidence:** part 1, `docs/spec-0016-link-check.py` (about 3 minutes); part 2, the UMLS probe
  (`~/umls-probe/`, outside the repo) on spec 0015's reference texts. The precision checks are
  Claude reading cases.
- **Scope:** new `engine/services/deduplication/`, new `tests/test_deduplication.py`, ADR 0002
  v18, and a cell in notebook 21. Once agreed: spec 0013's edge row, `write_graph` and
  `rebuild_neo4j` (Q-I), and a UMLS lookup repository (Q-H).

Governed by ADR 0002 (latest version) and ADR 0003. Takes up what spec 0013 deferred ("matching
unmatched ingredients against iDISK (deduplication) is deferred"), for both ends of a triplet.

Out of scope: the NER and its one run per distinct text (spec 0015); which ingredient a claim is
about (specs 0009, 0010, 0014); the claim's kind (no spec yet, Q-D); merging iDISK's own duplicate
nodes (Q-B).

## In short

A triplet is (ingredient, relation, target). The same concept reaches us under many names: a DSLD
group "Coenzyme Q-10" and an iDISK DSI "Ubiquinone"; claim spans "tiredness" and "fatigue". And the
same triplet is claimed by thousands of labels. Deduplication makes one node per concept and one
edge per triplet, in three parts:

1. **Ingredient nodes.** A DSLD ingredient group becomes an iDISK DSI when one clearly fits, else a
   new `dsld-group:` node. 87% of claim–ingredient links reach a DSI; about 99% of those read were
   right.
2. **Target nodes.** A condition or substance span becomes a UMLS concept (CUI), then iDISK's node
   with that CUI or a new node keyed by it. Synonyms merge. Functions and populations stay our own
   terms. 65–83% of C and S spans link; 0 of 73 substances and about 4 of 205 conditions read were
   wrong.
3. **One edge per triplet.** Claims that reach the same (subject, relation, object) become one edge
   row listing every supporting claim, before `write_graph`.

```
claims ── attribution (0009, 0010, 0014) ── part 1: ingredient node ─┐
claim texts ── NER (0015) ── part 2: target node ─────────────────────┼── part 3: one edge per triplet ── write_graph (0013)
claims ── kind step (no spec, Q-D) ── relation ───────────────────────┘
```

## 1. Ingredient nodes

A triplet's left side is an ingredient. Spec 0009 tells us *which* ingredient a claim is about, but
in DSLD's words: a DSLD ingredient group such as "Coenzyme Q-10". The graph needs iDISK's node for
it, a DSI such as DSI000553 "Ubiquinone".

- **Most groups match iDISK directly.** iDISK lists, for each DSI, the DSLD groups it covers. We look
  the group up there.
- **Some of iDISK's DSIs are badly merged.** For example, one DSI called "acid" covers "Fulvic Acid",
  "Leucic acid" and many others. So a lookup hit is trusted only when the DSI is clearly about this
  group.
- **When it isn't clear, the group gets a new node of its own,** as spec 0013 already allows. Nothing
  is put on the wrong ingredient.

### The problem, in examples

iDISK's `DSI.csv` has a column `DSLD_Name`: the DSLD groups that iDISK merged into each DSI.
Looking a group up there gives:

| DSLD group | iDISK DSI found | Right? |
|---|---|---|
| Melatonin | Melatonin | yes |
| Magnesium | Magnesium (which also covers "Magnesium borate" and others) | yes |
| Coenzyme Q-10 | Ubiquinone | yes |
| Fulvic Acid | **acid** | no: a catch-all |
| Black Seed | **Semen** | no: a catch-all |
| Oregon Grape | **Grape** | no: a different plant |
| 7-KETO-DHEA | **DHEA** | no: a different compound |

The wrong ones share a pattern. The group is one of several that iDISK merged into a DSI, and the DSI
is named after something else. Of 120 such cases read, about 22 were wrong. That is far below the
98% bar.

### The rule

A DSI **clearly fits** a group when either:
- the group is the DSI's own name (its `Name`, an `NHP_Name` or an `MSKCC_Name`), or
- the group is the only DSLD name the DSI covers.

Then, per group:

1. **Look in `DSLD_Name`.** If exactly one DSI there clearly fits, link to it.
   *Melatonin → DSI001908 "Melatonin". Magnesium → DSI000161 "Magnesium".*
2. **Otherwise, look for a DSI with the group as its own name.** If there is exactly one, link to it.
   *7-KETO-DHEA → DSI007797 "7-keto-DHEA", not DHEA.*
3. **Otherwise, make a new node** `dsld-group:<name>`.
   *Fulvic Acid → `dsld-group:fulvic-acid`. Coenzyme Q-10 → `dsld-group:coenzyme-q-10` (a miss: see
   Q-A).*

Names are compared after lower-casing and treating punctuation as spaces. So "Coriolus mushroom" and
"Coriolus Mushroom" are the same group and share one node.

An ingredient that DSLD gives no group gets no node. Its claim stays on the product, as spec 0013
says.

### Results on the full run

| | Links | Share |
|---|---:|---:|
| Linked to an iDISK DSI (steps 1 and 2) | 235,256 | 86.7% |
| New `dsld-group:` node (step 3) | 34,916 | 12.9% |
| No node: no DSLD group | 1,073 | 0.4% |
| **All claim–ingredient links** | **271,245** | |

A link is one claim about one ingredient. 259,869 claims are attributed, and some name more than one
ingredient. 225,410 of the claims (87%) reach at least one iDISK DSI.

### Is it right?

**300 links picked at random: all 300 right.** In two of them, iDISK's node also covers a second
substance:
- "Blue-Green Algae" lands on a DSI named "Green Algae". That DSI's MSKCC entry is blue-green algae.
- "Dimethylglycine" lands on a DSI that also covers sarcosine. Its MSKCC entry is dimethylglycine.

They count as right because the node is MSKCC's entry for exactly that substance. Counted strictly as
wrong, the result is 298 of 300.

**Step 2's 39 groups, all read: 1 wrong.** "Oyster Mushroom" goes to a catch-all "mushroom" DSI
(2 links).

**Mistakes we know the rule keeps.** They are iDISK's own merges, and small:
- "Panax Notoginseng" is listed as a name of the *Panax ginseng* DSI (13 links).
- "Quebracho", "Ground Ivy" and "Seal Oil" land on the wrong node through their NHP names (about 120
  links in all).

### Not usable to check the left side

- **iDISK's product → ingredient links (`has_ingredient`).** They cover very few of our labels, and
  the DSLD ones are noise. One "Iron" label is linked to rice and carrot.
- **UMLS CUIs.** DSLD has none. iDISK's duplicate nodes, such as Turmeric and *Curcuma longa*, have
  different CUIs.

## 2. Target nodes

*Moved from spec 0015 on 2026-12-10, where it was added 2026-12-09.* These are proposed rules,
measured on spec 0015's 350 reference texts (`~/ner-probe/reference.py` and `reference2.py`). The
reference is Claude's labelling and has not been reviewed yet.

**In short:**
- **Conditions and substances get a UMLS concept (CUI).** The span is looked up among UMLS's
  names and synonyms.
- **The CUI picks the node:** iDISK's node with that CUI if there is one, otherwise a new node
  keyed by the CUI.
- **Synonyms merge.** "Tiredness" and "fatigue" become one node, and so do "sleeplessness" and
  "insomnia".
- **Functions and populations stay our own terms.** UMLS fits them badly.

### What each type links to

| Span | Becomes | When the CUI is an iDISK node | Otherwise |
|---|---|---|---|
| C in an effect claim | the object of `is_effective_for` | that `Dis` | new `dis:<CUI>` |
| C in an adverse claim | the object of `has_adverse_reaction` | that `SS` | new `ss:<CUI>` |
| C in a caution | a caution's `condition:` value | `condition:<iDISK id>` | `condition:<CUI>` |
| S | a caution's `substance:` value | `substance:<iDISK D id>` | `substance:<CUI>` |
| F | the object of `supports` | (no lookup) | `fn:<slug>`, as now |
| P | a caution's `population:` value | (no lookup) | spec 0013's controlled term, as now |

Spec 0013 keeps conditions apart by type, and so does this. A CUI that iDISK has only as an SS
still gives a new `dis:<CUI>` in an effect claim. Anxiety, for example, has a node of each type.

A generic span ("medical condition", "medication") becomes spec 0013's controlled term
(`condition:any-medical-condition`, `substance:any-medication`), not a CUI.

**A Function node names its normal state, and edges carry no direction.** `fn:blood-cholesterol` means
normal blood cholesterol, and `fn:bone` means normal bone. Whether a claim is good or bad is settled by
its kind: an effect gives `supports` or `is_effective_for`, and an adverse claim gives
`has_adverse_reaction`. So `supports` always means the ingredient helps keep the function normal, whatever
verb the claim used. "Lowers blood cholesterol", "maintains normal blood cholesterol" and "supports
healthy cholesterol levels" all give (DSI, `supports`, `fn:blood-cholesterol`). The verb stays in the
edge's `text`. A level named as a disorder ("high blood pressure") is a C span (spec 0015), not a Function.
*(added 2026-12-12)*

### The lookup

1. **Normalise the span:** lower case, with punctuation read as spaces. Also try it without a
   final "s" or "es".
2. **Find every UMLS concept** that has this text as its name or as one of its synonyms.
3. **Keep those whose semantic type fits the span:**
   - for C, disorders (disease, sign or symptom, finding, injury, neoplasm and the like);
   - for S, chemicals and drugs.
4. **If several remain, prefer, in this order:**
   1. a concept that is an iDISK node of the type needed;
   2. any iDISK node;
   3. a concept whose own name is the span;
   4. the semantic type that ranks first: disease before sign or symptom, sign or symptom before
      finding.
5. **If several are still tied,** that is a tie (Q-F). **If none is found,** there is no CUI, and
   the mention gives no edge. Both are counted.

### Results on the reference

| Span | Mentions | iDISK names only | With UMLS | Of these, iDISK nodes |
|---|---:|---:|---:|---:|
| C, effect claim | 61 | 39% | **69%** | 10 |
| C, adverse claim | 58 | 67% | **83%** | 39 |
| C, caution | 161 | 30% | **71%** | 60 |
| S | 112 | 23% | **65%** | 48 |

- **"iDISK names only"** is an exact match on the `Name` and `MSKCC_Name` columns of iDISK's
  `Dis.csv`, `SS.csv` and `D.csv`. Those hold only 172 diseases, 424 signs and symptoms, and 214 drugs.
- **iDISK's names also catch wrong nodes.** An SS named "Hypokalemia" lists folate and copper
  deficiency, a Dis named "disorders" lists Crohn's disease, and a D named "inhibitors" lists both
  MAO and mTOR inhibitors. UMLS avoids these, because it matches the concept, not a list of names.
- **Synonyms merge:**
  - tiredness and fatigue; sleeplessness and insomnia; rapid heart rate and tachycardia;
  - high blood pressure and hypertension; allergic reactions and allergy; seizure disorder and epilepsy;
  - blood thinners and anticoagulants; tricyclics and tricyclic antidepressants.
  - On the reference this is 127 condition wordings onto 118 concepts and 47 substance wordings onto
    43. The full run repeats each concept in many more wordings.
- **UMLS also gives names that iDISK lacks:** "sore throat" → pharyngitis, "jock itch" → tinea cruris,
  "difficulty breathing" → dyspnea, "pms" → premenstrual syndrome.

**Is it right?** Claude read every span and the concept it got.
- **Substances:** 0 wrong of 73.
- **Conditions:** about 4 wrong of 205.
  - "endocrine" → skin endocrine disorder;
  - "wrinkles" → wrinkled structure;
  - "blood clotting" → blood clot;
  - "hypersensitivity" → *emotional* hypersensitivity. This is the CUI iDISK's own SS000120
    "Hypersensitivity" carries, so the error is iDISK's.

**What doesn't link:**
- **Coordinations** ("heart liver kidney or thyroid disease"). Spec 0015's span rule 1 splits them.
- **Words broken by a space** in the extracted text ("mig raine", "kidn ey").
- **Generic phrases** ("known medical condition", "blood pressure medications"), which become
  controlled terms.

**Functions and populations.**
- **Functions:** only 34% of F spans find a UMLS concept. "Joint health", "immune boosting" and
  "muscle building" are not UMLS concepts. When one is found, it is often a body part or a lab test
  ("endurance", "respiratory" → respiratory rate).
- **Populations:** 68% of P spans find a concept, but "pregnant" and "pregnancy" land on two
  different ones.
- So both stay our own terms.

### The UMLS source

- **The file:** scispaCy's copy of UMLS 2022AB, `umls_2022_ab_cat0129.jsonl` (659 MB, 3.9 million
  concepts). Each record has the CUI, its names and synonyms, and its semantic types. 795 of the
  810 CUIs on iDISK's Dis, SS and D nodes are in it.
- **Stored nowhere.** This machine has no room for it: `/var/tmp` is nearly full, and the home quota is
  10 GB. The probe streams the file once and keeps only what it needs.
- **The licence:** UMLS content needs a UMLS licence (Q-E).
- **This changes spec 0013.** Spec 0013 (Q6, Q14) let a new `Dis` or `SS` take a CUI only from
  a matching iDISK node until a UMLS key exists. Adopting this replaces that rule, and spec 0013
  is revised with it.

## 3. One edge per triplet

The unit of the graph is the triplet (subject node, relation, object node), not the text. Different
wordings reach the same triplet once their spans link to the same node ("children under 6" and "children under six"). One text with several
targets gives several triplets. A caution gives none. So the number of distinct triplets is known
only after the NER and linking have run.

What part 1 already shows on the DSLD run, before any NER: 271,245 claim–ingredient links hold 104,125 distinct (ingredient node, kind, text). 58,554 of those
occur once. The most repeated one is Iron (DSI000176) with "accidental overdose of iron
containing products is a leading cause of fatal poisoning in children under 6", on 3,708
links. That one is a caution, so it gives no edge.

**The step before the graph does all of it. The graph builder does none.** The step that
turns claims into triplets (kind, NER, linking) merges them before `write_graph`. It writes one
edge row per triplet, and the row lists every claim that supports it. The same goes for cautions:
one item per (node, `strength`, `about`), listing its claims. `write_graph` and `rebuild_neo4j`
then just build. Each row becomes one relationship and nothing is merged, so the graph equals the
files. `write_graph` refuses two rows with the same key, because that means the step before did
not merge them. This changes spec 0013's edge row (Q-I).

## Interface

```python
# engine/services/deduplication/schema.py
@dataclass(frozen=True)
class IngredientLink:
    """Which DSI a DSLD ingredient group is in the graph."""

    group: str      # DSLD ingredientGroup, as in IngredientRef.group
    node_id: str    # an iDISK DSI id, or dsld-group:<name>
    basis: str      # "dsld_name" (step 1) | "own_name" (step 2) | "new" (step 3)
```

```python
# engine/services/deduplication/service.py
def link_groups(groups: Iterable[str], entities: list[Entity]) -> dict[str, IngredientLink]:
    """Link each DSLD group to an iDISK DSI by the rule above, or to a new dsld-group: node."""
```

- `entities` is `read_release().entities`, and only the DSIs are used. The service reads no files.
- One link per distinct group. The same input always gives the same output.
- One function. The steps are inline.
- Parts 2 and 3 get their functions once their open questions are settled (Q-D to Q-I).
  Building them waits on those, as spec 0015 already said of span linking.

## Acceptance

Tests 1–6 use a few hand-made `Entity` rows:

1. Melatonin → DSI001908, step 1.
2. Magnesium → DSI000161, step 1, although the DSI covers other magnesium groups too.
3. Fulvic Acid → `dsld-group:fulvic-acid`, and Oregon Grape → `dsld-group:oregon-grape`.
4. "Vitamin E (alpha tocopherol)", which two DSIs fit (an iDISK duplicate) → a new node.
5. 7-KETO-DHEA → DSI007797, step 2.
6. "Coriolus mushroom" and "Coriolus Mushroom" → the same `dsld-group:coriolus-mushroom`.
7. On the full run, notebook 21 reproduces the results table.

## Open questions

- **Q-A: Win back the right links among the new nodes.**
  - Of the 525 groups that get a new node, many do have an iDISK DSI under another name: Coenzyme
    Q-10 → Ubiquinone (5,749 links), Holy Basil → *Ocimum sanctum*, Psyllium fiber → Psyllium.
  - No name rule tells these apart from the bad merges.
  - **Proposed:** judge each of the 525 groups once (same / broader / different), and keep the answers
    in a reviewed list that the rule reads before step 3.
- **Q-B: iDISK has two nodes for some herbs.**
  - Turmeric and *Curcuma longa* are separate DSIs. Label claims land on Turmeric, and NHP claims
    (spec 0010) on *Curcuma longa*, so a query about turmeric sees only half.
  - **Proposed:** don't merge yet. First count how many claims are split this way.
- **Q-C: Ingredients without a DSLD group but with a UNII.**
  - Only 9 links.
  - **Proposed:** leave them on the product.
- **Q-D: The kind step.** Part 3 needs each claim's relation, which comes from its kind (effect,
  adverse, caution, none) and its target's type (spec 0013). The kind step has no spec yet. Part 3
  cannot be built before it.
- **Q-E: The UMLS licence.** UMLS content is licensed. **Proposed:** get a free UMLS (UTS)
  licence before linked targets go into the graph, and keep scispaCy's file as the source,
  since it holds the same concepts already filtered.
- **Q-F: Ties.** 22 mentions (3%) match two equal concepts:
  - "breast cancer": malignant neoplasm of breast, or breast carcinoma;
  - "gallstones": cholelithiasis, or cholecystolithiasis;
  - "alcohol": ethanol, or alcohols.

  **Proposed:** test a tie-break, such as the concept with more synonyms, on the reference
  before choosing one.
- **Q-G: Precision on the reviewed set.** The reading above was done by Claude, on Claude's
  unreviewed reference. **Proposed:** after spec 0015's phase 0, check the linking on the reviewed test set,
  with spec 0014's 98% as the bar.
- **Q-H: Where the lookup lives.** The full run needs the lookup kept: an index of names and
  synonyms for disorders and for chemicals and drugs, much smaller than the whole file.
  **Proposed:** a repository folder `repositories/umls/`, decided after Q-E.
- **Q-I: One edge row per triplet.** Spec 0013's edge row is one claim: it carries a single
  `claim_id`, `text` and `dsld_id`. So a triplet that 3,000 labels claim is 3,000 rows and 3,000
  parallel relationships. **Proposed:** the merge is done before `write_graph`
  ([part 3](#3-one-edge-per-triplet)), and spec 0013 changes as follows:
  - An `Edge` is one row per (start, type, end, `Source`, `verdict`, `effect`). `Source`, `verdict`
    and `effect` are in the key, so a DSLD claim never merges with an EU verdict, nor "prevent"
    with "treat".
  - The per-claim fields (`claim_id`, `dsld_id`, `text`, `source_sentence`, `dose`, `duration`,
    `population`) move into `claims`, a tuple of one item per supporting claim. A caution item
    gets the same `claims` in place of its single `claim_id` and `text`.
  - `write_graph` refuses two edges with the same key, or two caution items on one node with the
    same `strength` and `about`. It checks; it does not merge.
  - `rebuild_neo4j` loads each row as one relationship. Neo4j properties cannot hold maps, so it
    flattens `claims` into the lists `claim_ids`, `dsld_ids` and `texts`, the way it already
    flattens `cautions`. It merges nothing.

  Spec 0013 is built, so this goes into it, and into its code, once agreed.
