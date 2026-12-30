# Pilot knowledge graph: iDISK 2.0 plus a delta of label claims, to find out what the NER must produce

- **Status:** round 1 agreed (grilling session 2026-11-16) and built. Round 2 agreed in
  conversation and grilling 2026-11-26. Its code is built, and round 1's claims are re-mapped. The 20 EU and 20 NHP
  claims are not added yet. Q14–Q20 of that grilling were taken at their recommended answers without discussion,
  marked *(default)* below.
- **Date:** 2026-11-16; round 2 revision 2026-11-26
- **Scope:** round 1: new `engine/repositories/kg/` (`paths.py`, `schema.py`, `loader.py`,
  `store.py`), data folder `data/kg/pilot/`, dependency `neo4j` (driver 5.28.1), ADR 0002 v12
  and ADR 0003 v7, `tests/test_kg_repository.py`, notebook `18_pilot_kg.ipynb`.
  Round 2: new `engine/repositories/idisk/` (`paths.py`, `schema.py`, `loader.py`; no store,
  since the release is downloaded); `repositories/kg/` changes to the schema below; ADR 0002 v13 and
  ADR 0003 v8 ("structure" gains `repositories/idisk/`); the tests and notebook 18 follow.

Governed by ADR 0002 (latest version) and ADR 0003. Reads the extraction run
`full214780-r4-2610131822-0` and its evaluation, and the iDISK 2.0 public release. It changes
none of them.

Out of scope: the NER, the claim-to-ingredient attribution step (specs 0009 and 0010 and what
follows them), and mapping DSLD ingredients to iDISK DSI at scale. The pilot maps by hand,
and only where the mapping is obvious.

## Why

The project's goal is to **enrich iDISK 2.0, not replace it**. DSLD label claims, NHP licence
claims and the EU register describe many effects that iDISK does not hold. iDISK's only
beneficial relation is `is_effective_for`, and it points only at a disease, so wellbeing
claims ("supports immune function") have nowhere to go. The graph is therefore iDISK's
release as published, plus a delta that uses iDISK's own types and relations wherever
they fit. The delta adds as few new types as it can and keeps everything else as metadata.
The delta report says what was added, and how much.

The next step is NER on the extracted claims. What the NER must produce depends on what the
graph needs. That is easier to find out by building a small graph by hand than by deciding
it up front. The pilot delta is written by hand from real claims, loaded into Neo4j with iDISK, and
queried. What breaks becomes the NER's requirements, and the reviewed triplets become its
first examples.

Round 1 built a graph of its own: nine node labels, its own ids, and iDISK used only for
identifiers. Round 1 below records that design and what it showed. Round 2 keeps the
findings and drops the separate schema.

## What the graph must answer

1. Which ingredients claim to affect X (sleep, immune function, joint health)?
2. What does ingredient Y claim to do, and what are its risks?
3. Who supports ingredient Y affecting X: only manufacturers, a regulator's licence (NHP), or
   EFSA, authorised or rejected?
4. Which cautions apply to ingredient Y, and for whom (pregnancy, children, medication users)?
5. What does the delta add to iDISK: which new node types, nodes, relations, edges and
   attributes, and how many of each (the [delta report](#the-delta-report))?

Plus, as the research question: where do label claims go beyond what a regulator authorised?

## Round 2: the graph is iDISK 2.0 plus a delta

### The base

The base is the iDISK 2.0 public release in `datasets/iDISK2.0/Data/`, read as published
([what the release holds](../idisk2-paper-vs-release.md)). Nothing in it is changed, merged
or deleted.

| iDISK type | file | rows | | iDISK relation | file | rows |
|---|---|---:|---|---|---|---:|
| `DSI` ingredient | `DSI.csv` | 7,876 | | `has_ingredient` DSP → DSI | `dsp_dsi.csv` | 317,062 |
| `DSP` product | `DSP.csv` | 163,806 | | `is_effective_for` DSI → Dis | `dsi_dis.csv` | 827 |
| `Dis` disease | `Dis.csv` | 172 | | `has_adverse_reaction` DSI → SS | `dsi_ss.csv` | 1,342 |
| `SS` sign/symptom | `SS.csv` | 424 | | `interacts_with` DSI → D | `dsi_d.csv` | 535 |
| `D` drug | `D.csv` | 214 | | | | |

iDISK nodes keep their `iDISK_ID` as `id` and their CSV columns as properties. iDISK relation
rows keep their `Source` (`MSKCC`, `NHP`, `DSLD`).

### What a claim becomes

The relation name says what an edge means, as it does in iDISK. A DSI–Dis pair is always
`is_effective_for`. So the relation follows from two things: whether the claim is an effect
or a caution, and what it is about. No polarity property is needed.

| the claim says the subject… | target | relation | iDISK has it? | pilot round 1 edges |
|---|---|---|---|---:|
| treats, relieves, prevents or reduces the risk of a disease or symptom | `Dis` | `is_effective_for` | yes: new rows | 7 |
| causes an adverse reaction ("discontinue if stomach upset occurs") | `SS` | `has_adverse_reaction` | yes: new rows | 13 (fewer after the Prop 65 rule below) |
| supports, maintains or improves a body function or a state of wellbeing, or keeps a measured level normal | `Function` | `supports` | **no: new relation** | 81 |
| must not be used, or needs a doctor, for someone or something | none | `cautions` metadata | no edge | 88 |
| anything else (a dose limit with no object, no target, a usage instruction) | none | `purpose_claims` / `risk_claims` text only | no edge | 6 |

Round 1 found no harmful effect on a function, so the delta has no relation for one. If a
claim needs one, that counts as a finding.

**The Dis/SS choice follows iDISK.** iDISK puts a condition under `Dis` when it is the target of
`is_effective_for` and under `SS` when it is the target of `has_adverse_reaction`. Anxiety, for
example, is both DIS000000 and SS000100. The delta follows the same rule. "Relieve hot flashes"
points at a `Dis` for hot flashes, and that node is new even though SS000254 exists. Round 1's merged `Condition`
label is gone.

### What is new, and what is metadata

**One new node type: `Function`.** It holds a body function or a state of wellbeing, including
"X health" of a body part: `fn:immune-function`, `fn:joint-health`, `fn:restful-sleep`. A measured
level (blood cholesterol, blood sugar) is a `Function` with `kind: biomarker`. Every other
`Function` has `kind: function`.

**One new relation: `supports`**, from `DSI` or `DSP` to `Function`.

**New instances of iDISK's types:**

- `DSP`: a DSLD label in the run that no iDISK DSP lists in its `DSLD_ID` cell. iDISK's DSP
  cells list 156,957 DSLD ids. 196,925 labels in the run have a claim, and 148,731 of
  them belong to an iDISK DSP. That leaves about 48,000 new products.
- `DSI`: a label ingredient the pilot cannot match to an iDISK DSI by name, keyed by its UNII or DSLD
  ingredient group. It carries the `DSI` label and `added: true`, so `MATCH (i:DSI)` finds it beside iDISK's own.
- `Dis` and `SS`: a claim target that iDISK does not have under that type, **only with a UMLS CUI**.
  There is no UMLS here yet: no files, no key. Until a `UMLS_API_KEY` exists, the CUI comes only from a matching
  iDISK node of the other type (Q6), and a target with neither gives no edge. The claim stays in
  `purpose_claims` / `risk_claims`. *(default, Q14)* CUIs are never written from memory.
- `D`: none. Drugs named in cautions stay in the caution metadata.

**Metadata, not nodes or edges:**

- **`purpose_claims` and `risk_claims` on `DSP`**: every extracted claim of the product's labels,
  including the claims that give no edge. Each item is a `ClaimText` (`claim_id`, `text`), so a DSP that merges
  several DSLD labels keeps which label said what. *(default, Q18)* iDISK's own `Purpose` and `Risk` (NHP licence text, set on
  65,058 and 63,623 products) are left as they are. For the 92,650 DSPs that come from DSLD, the delta
  supplies the claim text iDISK lacks.
- **`cautions` on `DSP`, or on `DSI` when the label says which ingredient a caution is about.** It is a list. Each
  item has `claim_id`, `text`, `source`, `strength` (`do_not_use` / `consult`) and `about`. `about` is a
  controlled term `<kind>:<value>`. The kinds are a closed list, and the values grow one at a time, each new value
  listed for the user to confirm *(default, Q16)*. The kind is one of `population`, `substance`, `condition`,
  `procedure`, `activity` or `dose`: `population:pregnancy`, `population:under-18`,
  `substance:any-medication`, `substance:warfarin`, `condition:any-medical-condition`,
  `procedure:surgery`, `activity:operating-machinery`, `dose:recommended-dose`. When the thing
  named is an iDISK node, its id goes in the value: `substance:D000123`, `condition:DIS000045`.
  The ingredient attribute `Safety` stays empty, as iDISK released it. The `cautions` list is new.
- **Claim edge properties**, below.

### Claim edges

Every delta edge except `has_ingredient` is a claim edge, and it carries:

| property | meaning |
|---|---|
| `Source` | `DSLD` (a label claim), `NHP` (licence text), `EU_register`. This is iDISK's column, so a query separates the delta's rows from MSKCC's in the same relation |
| `claim_id` | `claim:<dsld_id>:<purpose\|risk>:<i>`, `nhp:<product id>:<purpose\|risk>:<i>`, or `eu:<policy_item_id>` |
| `text` | the claim as extracted |
| `source_sentence` | the original label sentence, where a number or a list boundary depends on it |
| `verdict` | EU only: `authorised` / `non_authorised` |
| `effect` | `is_effective_for` only, always set: `treat` / `relieve` / `prevent` / `reduce_risk` *(default, Q15)* |
| `dose`, `duration`, `population` | qualifiers ("older adults" on an effect), never triplets |
| `dsld_id` | which label made the claim, even when the edge starts at a DSI, or at a DSP that merges several labels |

An edge row means "this source claims this". It does not mean "this is established". `Source`
and `verdict` say who claims it and whether a regulator agreed. That is why an EU `non_authorised`
claim can sit in `supports` or `is_effective_for`: the verdict records that EFSA rejected it.
A claim that names several targets or several ingredients gives several edges with one `claim_id`.

### Subjects

A claim edge starts at the `DSI` when the label itself says which ingredient the claim is
about: there is one active ingredient, the claim names it, or the title identifies it.
Otherwise the edge starts at the `DSP`. iDISK's clinical relations start only at DSIs, so
an edge that starts at a DSP is a widening of iDISK's model, and the delta report counts those edges separately.

A label claim reaches iDISK's DSP through the `DSLD_ID` cell (pipe-delimited) that lists its
`dsld_id`. A label that no cell lists becomes a new `DSP`.

### Ids

iDISK nodes keep their `iDISK_ID`. New nodes take a prefix iDISK never uses: `dsld:<dsld_id>`
(DSP); `unii:<UNII>` or `dsld-group:<slug of ingredientGroup>` (DSI, from the label's DSLD row);
`dis:<CUI>` and `ss:<CUI>` (one CUI can need both, Q6); `fn:<slug>`. No new `D`. These are
`NEW_ID_PREFIXES`. **The delta never mints a concept's identity.** A new node is keyed by an outside authority:
DSLD, the FDA's UNII, or UMLS. `Function` is the one exception, because the type is ours. A DSLD row whose
UNII is a placeholder (`0`, `1`) and whose group is `TBD` or empty has no identity, so it gives no node. Matching
unmatched ingredients against iDISK (deduplication) is deferred. A delta line whose `id` is an
iDISK id is an **enrichment**. It must have that node's iDISK type and may set only `purpose_claims`,
`risk_claims`, `cautions` and `synonyms`. It never changes an iDISK column.

### Defaults round 2 tests

These were taken without discussion. The built graph shows whether they hold.

- A generic caution is a controlled `about` term (`substance:any-medication`), not a node.
- "Stop if X occurs" is `has_adverse_reaction` when X is an adverse effect of the product
  (DHEA and rapid heartbeat). It is a caution with `about: condition:<X>` when X is a sign of
  something else (psyllium and rectal bleeding). This is round 1 finding 3.
- A contaminant warning (Prop 65 lead, "reproductive harm") is not about what the product does.
  It gives no edge and stays in `risk_claims`. Round 1 drew these as harmful edges, so they are
  removed.
- A vague target that still names a function ("cleanse detoxify") is a `Function`. A
  mechanism target (free radicals, nitric oxide) gives no edge for now.
- An EU claim whose subject is a class (sugar replacers, antioxidants) or a food or diet gives no edge.

## The delta report

`rebuild_neo4j` returns the counts below, and notebook 18 prints them as this table:

| | iDISK 2.0 | delta: new | delta: enriched iDISK nodes |
|---|---:|---:|---:|
| **Node types** | 5 | `Function` | |
| `DSI` | 7,876 | n | n with `cautions` |
| `DSP` | 163,806 | n | n with `purpose_claims` / `risk_claims` / `cautions` |
| `Dis` / `SS` / `D` | 172 / 424 / 214 | n / n / 0 | |
| `Function` (of which `kind: biomarker`) | — | n (n) | |
| **Relations**, rows by `Source` | | | |
| `has_ingredient` | 317,062 (NHP · DSLD · both) | n by `Source` | |
| `is_effective_for` | 827 (MSKCC) | n by `Source`, of which n start at a DSP | |
| `has_adverse_reaction` | 1,342 (MSKCC) | n by `Source`, of which n start at a DSP | |
| `supports` | — | n by `Source`, of which n start at a DSP | |
| `interacts_with` | 535 (MSKCC) | 0 | |

It also gives one overlap count: how many of the delta's DSI → Dis `is_effective_for` pairs
iDISK already has, and how many are new.

## Pilot content

- **Round 1:** 100 DSLD claims (50 purpose, 50 risk) that both judges accepted, from labels in the
  evaluation set: 40 from single-ingredient labels and 60 from multi-ingredient labels (blends included). Plus 20
  EU register claims, 10 authorised and 10 non-authorised.
- **Round 2:** the round 1 claims re-mapped onto the delta. Plus 20 EU claims drawn for the pilot's own
  ingredients (round 1 finding 9), and 20 NHP licence claims (10 purpose, 10 risk) from NHP products
  whose DSIs are pilot ingredients.
- Triplets are written by hand by Claude in conversation. Every merge of two wordings into one node is
  listed for the user to confirm or split. Every new `Dis`, `SS` or `DSI` is listed with the iDISK
  node it was not matched to, if a near one exists.

**Done when** questions 1–5 run on the pilot graph with sensible answers, and the last 30 claims
added no node type, relation, edge property, metadata field or `about` kind. Then the NER gets a spec.

## Storage

The JSONL files in `data/kg/<graph>/` are the delta, and they are its source of truth:
`nodes.jsonl` (new nodes and enrichments) and `edges.jsonl`. The iDISK release is the base and
is read, never copied. Neo4j is rebuilt from base plus delta: wiped first, and never edited by
hand. Every node and relationship gets `added: true` (delta) or `added: false` (iDISK).
Neo4j 5.26 Community runs from `/var/tmp/ge74wan/neo4j/` with its own JDK 21, listening on
localhost only, with its login in `.env` (`NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`).

Neo4j labels are iDISK's type names (`DSI`, `DSP`, `Dis`, `SS`, `D`) plus `Function`. Relationship
types are iDISK's relation names as written (`has_ingredient`, `is_effective_for`,
`has_adverse_reaction`, `interacts_with`) plus `supports`. Neo4j properties cannot hold maps,
so `rebuild_neo4j` flattens `cautions` into three string lists: `do_not_use` and `consult`
(the `about` terms) and `caution_texts`. The full items stay in the JSONL. Question 4 is then
`WHERE 'population:pregnancy' IN n.do_not_use`.

## Functions

**`repositories/idisk/paths.py`**: `IDISK_ROOT` (`datasets/iDISK2.0/Data`), the entity and
relation file names.

**`repositories/idisk/schema.py`**: `IdiskType` and `IdiskRelationType` (Literals);
`Entity` (`idisk_id`, `type`, `name`, `cui`, `columns`: the rest of the row) and `Relation`
(`start`, `type`, `end`, `source`, `columns`), frozen dataclasses; `Release` (`entities`,
`relations`).

**`repositories/idisk/loader.py`**: `read_release() -> Release`, all five entity files and four
relation files as published. A DSP's `DSLD_ID` cell becomes a tuple of ints in `columns`.

**`repositories/kg/schema.py`**: `NodeLabel` (`DSI`, `DSP`, `Dis`, `SS`, `D`, `Function`),
`EdgeType` (the five relation names), `Source`, `Verdict`, `Effect`, `Strength`, `CautionKind`,
`FunctionKind` (Literals); `ClaimText`, `Caution`, `Node` and `Edge` (frozen dataclasses, fields as above).
`Node` has `cui` instead of the `cuis` and `idisk_ids` lists, and keeps `eu_health_relation`. `Edge` loses
`origin`, `polarity` and `strength` and gains `source` and `effect`. `DELTA_ENDS` holds the from/to labels per
relation a delta edge may use (`interacts_with` has none), `NEW_ID_PREFIXES` the id prefixes per label, and
`ENRICHMENT_FIELDS` what an enrichment may set.

**`repositories/kg/loader.py`**: `read_nodes(name)` and `read_edges(name)` read the delta's JSONL.
`query(cypher, **params) -> list[dict]` is unchanged.

**`repositories/kg/store.py`**

- `write_graph(name, nodes, edges, base: Release) -> None`: check the delta against the base, then
  overwrite both files. It refuses: a duplicate delta id; a new node whose id is not prefixed or
  collides with an iDISK id; an enrichment whose type differs from iDISK's or that sets anything but the
  enrichment fields; an edge whose end is in neither delta nor base; an edge between labels that
  `DELTA_ENDS` does not allow; a claim edge without `claim_id`, `text` and `source`; and a `Function`
  without `kind`. It raises `ValueError` naming every problem.
- `rebuild_neo4j(name, base: Release) -> dict[str, int]`: read the delta's two files, wipe Neo4j
  (relationships first, then nodes, in batches of 10,000, then every constraint),
  create one uniqueness constraint on `id` per label, load the base and then the delta (enrichments
  set their properties on the iDISK node), and return the counts of [the delta report](#the-delta-report):
  per label × {`idisk`, `new`, `enriched`} and per relation × `Source` × {`idisk`, `added`}, with
  `added` also split by subject label. It reads its own files to serve the write (ADR 0003 rule
  5). The caller reads `base` through `idisk.loader` (ADR 0003 rule 2).

## Round 2 build (2026-11-26): round 1's claims re-mapped

Notebook 18 reads round 1's files, now kept as plain JSON in `data/kg/pilot-round1/`, maps them by the rules above,
and writes `data/kg/pilot/`, overwriting round 1 there *(default, Q19)*. A rebuild of iDISK plus the delta takes
about 25 s, and Neo4j's iDISK counts equal the release's.

| | iDISK 2.0 | delta: new | delta: enriched |
|---|---:|---:|---:|
| `DSI` | 7,876 | 0 | 20 (cautions) |
| `DSP` | 163,806 | 26 | 74 |
| `Dis` | 172 | 2 (`dis:C0600142` hot flashes, `dis:C0003862` joint pain) | |
| `Function` | — | 43 (3 `biomarker`) | |
| `has_ingredient` (DSLD) | 899 | 674 | |
| `is_effective_for` (DSLD) | 0 | 2, both from a DSI, neither pair in iDISK | |
| `has_adverse_reaction` (DSLD) | 0 | 6 (4 from a DSI) | |
| `supports` | — | 61 DSLD (38 from a DSI) + 12 EU | |
| cautions | — | 88 items on 20 DSI and 18 DSP | |

What gives no edge: 9 EU claims whose subject has no DSI and no DSLD row (classes like sugar replacers and
antioxidants, and EU-only ingredients like wheat bran fibre and sea buckthorn oil); 4 disease and 4 adverse-reaction
targets with no iDISK id and no CUI (menopausal symptoms, tachycardia, blurred vision…: this is what UMLS would
recover); 3 Prop 65 warnings; and round 1's `ing:tbd`, which had merged several DSLD rows whose group is `TBD`.

## Round 1 (2026-11-16): what was built and what it showed

**The round 1 schema**, since replaced. Nine node labels: `Ingredient`, `Product`, `Condition`
(iDISK DIS and SS merged), `Function`, `Biomarker`, `Population`, `Substance`, `Procedure` and
`Activity`, with their own ids (`ing:`, `dsld:`, `cond:`…), and iDISK used for identifiers only.
Three edge types: `HAS_EFFECT_ON` (`polarity`: beneficial / harmful), `HAS_CAUTION` (`strength`)
and `HAS_INGREDIENT`. The files in `data/kg/pilot/` and [the pilot guide](../kg-pilot-guide.md)
still describe it.

**Built:** 471 nodes (100 products, 327 ingredients, 41 functions, 28 conditions, 5 populations,
5 substances, 3 biomarkers, 2 activities, 1 procedure) and 869 edges (680 `HAS_INGREDIENT`, 101
`HAS_EFFECT_ON`, 88 `HAS_CAUTION`). 114 of the 120 claims have edges. 6 were dropped (2 dose limits
only, 3 with no target, 1 usage instruction). Of the 94 DSLD claims with edges, 50 are
ingredient-level and 44 product-level. Questions 1–4 run (notebook 18).

**Why round 2 changed it:** the goal is to add to iDISK. Round 1 made four node labels
(`Population`, `Substance`, `Procedure`, `Activity`) only to hold cautions, and it merged iDISK's
`Dis` and `SS`. It also gave `HAS_EFFECT_ON` a meaning that depended on its target: beneficial meant
"treats" for a condition and "supports" for a function. Round 2 maps each combination of polarity
and target onto one named relation, as iDISK does (see [What a claim becomes](#what-a-claim-becomes)).

What the build showed, for the NER spec, with how round 2 answers each:

1. **`Activity` was missing** (bedtime, operating machinery), and a merged Condition needs
   *lists* of CUIs and iDISK ids. Both were added during the multi-ingredient batch, so the
   "last 30 claims added nothing" criterion was not met. → Round 2: activities are an `about`
   kind, and there is no merged Condition.
2. **Ingredient identity is the first gap the queries hit.** DSLD groups split one ingredient:
   `Vitamin D` / `Vitamin D (cholecalciferol)`, `Vitamin B5` / `Pantothenic Acid (Vitamin B5)`.
   Q3 lists "Vitamin D (cholecalciferol)" apart from "Vitamin D". The exact-name iDISK match
   (318 of 327 ingredients) is the same-name merging iDISK 2.0 is criticised for. → Round 2:
   identity is iDISK's DSI. Splits that iDISK has are inherited, and the report lists them.
3. **"Stop if X occurs" means two things.** For DHEA (rapid heartbeat) and nattokinase (stomach
   upset), X is an adverse effect. For psyllium (constipation over 7 days, rectal bleeding), X is
   a sign of another condition. The NER must tell them apart. → Round 2: `has_adverse_reaction`
   or a caution.
4. **Function and Condition come in pairs:** mood vs moodiness, menopausal symptoms vs
   "well-being during menopause". Which one a claim names decides the node label. → Round 2:
   it decides the relation too (`supports` → `Function` or `is_effective_for` → `Dis`).
5. **Age thresholds vary:** under 18, under 6, "18 or older" (inverted), under 55. → Round 2:
   each is a `population:` term.
6. **The normalised claim loses numbers and list boundaries; the original keeps them.** A
   letters-only match finds the original sentence for 85 of the 100 claims ("Do not consume 6
   hours prior to bedtime", "Promotes Heart, Bone, and Female Health").
7. **Dose-only cautions have no object** ("do not exceed the recommended dose"). → Round 2:
   a caution with `about: dose:<…>`, and always kept in `risk_claims`.
8. **Labels make disease claims too:** "prevent metastases", "natural treatment for joint pain".
   → Round 2: `is_effective_for` with `effect`.
9. **EU:** a random EU draw shares no (ingredient, target) pair with the 100 labels, only
   targets (immune function, digestion, vision…). For the payoff question, round 2 draws EU
   claims for the pilot's own ingredients. Non-authorised claims come in several languages
   (French, Italian), and EU subjects are often classes (sugar replacers, antioxidants).
   The register also repeats one claim over several rows (the draw hit 765221 twice).
