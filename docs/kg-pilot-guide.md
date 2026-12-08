# The pilot knowledge graph: inputs, shape, queries

**Date:** 2026-12-01 (round 2; replaces the round 1 guide of 2026-11-18)
**Graph:** iDISK 2.0 as released, plus the delta in `data/kg/pilot/` (spec [0013](specs/0013-pilot-knowledge-graph.md))
**Code:** [`engine/repositories/kg/`](../engine/repositories/kg/), [`engine/repositories/idisk/`](../engine/repositories/idisk/), notebook [`18_pilot_kg.ipynb`](../notebooks/18_pilot_kg.ipynb)

The pilot graph is **iDISK 2.0 as published, plus a delta of claims** that iDISK doesn't hold. The
claims come from DSLD product labels and from the EU health-claims register. The delta uses
iDISK's own node types and relations wherever they fit. It adds one node type (`Function`) and one
relation (`supports`), and keeps everything else as metadata on iDISK's nodes. Every claim edge
keeps its wording, where it came from, and the EU verdict when there is one.

What's in the delta now: round 1's hand-written claims, re-mapped onto iDISK. The 20 EU and 20 NHP
claims that round 2 plans are **not added yet**, so the counts below will change.

This guide covers three things:

1. what data is needed to build the graph,
2. what the built graph looks like,
3. how to write a query against it.

---

## 1. The data needed

### 1.1 Sources

| Source | File | What it contributes | Becomes |
|---|---|---|---|
| iDISK 2.0 | `datasets/iDISK2.0/Data/{Entity,Relation}/*.csv` | all five entity files and all four relation files, as published | the base: every iDISK node and edge, with `added: false` |
| DSLD extraction run | `data/dsld/runs/full214780-r4-2610131822-0/raw/purpose_risk.jsonl` | the `purpose` and `risk` claims extracted from each label | claim edges' `text` and `claim_id`; `purpose_claims` / `risk_claims` on the label's DSP |
| Judge verdicts | `…/eva/judge_evaluation_set_{claude,codex}.jsonl` | which extracted claims each judge accepted | selection only: the pilot uses claims both judges accepted |
| DSLD labels | `datasets/DSLD-full-database-JSON/` | product name, ingredient rows (UNII, ingredient group), the label's original sentences | new `DSP` nodes, new `DSI` ids, `source_sentence` |
| EU register | `datasets/eu_claims/health_claims_official.csv` | `claim`, `claim_status`, `nutrient_subst_food_no_html`, `health_relation`, `policy_item_id` | EU claim edges: `text`, `verdict`, subject ingredient; `eu_health_relation` on `Function` nodes |
| Round 1 graph | `data/kg/pilot-round1/{nodes,edges}.jsonl` | round 1's hand-written triplets, in its old nine-label schema | the input notebook 18 re-maps; it is not loaded into Neo4j |
| Human or NER decision | n/a | the triplet itself: subject, relation, target, effect or caution, qualifiers | the edge's ends and its properties |

The last row is the step the NER will replace. In the pilot it was done by hand.

### 1.2 What one claim must be turned into

A claim is not a triplet yet. These decisions turn it into edges or metadata:

| Decision | Question | Example: *"relieve women from menopausal symptoms such as hot flashes"* (label 82306) |
|---|---|---|
| **Subject** | Does the label say which ingredient the claim is about (one active ingredient, the claim names it, or the title does)? Yes → the `DSI`, otherwise → the label's `DSP` | one active ingredient → `DSI001362` (iDISK's name for genistein: 4',5,7-Trihydroxyisoflavone) |
| **Kind → relation** | An effect on a disease or symptom → `is_effective_for`. An adverse reaction → `has_adverse_reaction`. A function or wellbeing → `supports`. A caution → `cautions` metadata, no edge. Anything else → text only | relieves a symptom → `is_effective_for` |
| **Target(s)** | What is affected? One edge per target. It must be an iDISK node or a new node with an outside id (see §2.4) | `dis:C0600142` hot flashes |
| **Effect** | `is_effective_for` only: `treat`, `relieve`, `prevent` or `reduce_risk` | `relieve` |
| **Caution** | Cautions only: `strength` (`do_not_use` / `consult`) and an `about` term `<kind>:<value>` | — |
| **Qualifiers** | `dose`, `duration`, `population` (on an effect) | `population: "women"` |

Result: one `is_effective_for` edge with `claim_id: claim:82306:purpose:1`. Round 1 also drew
this claim to a "menopausal symptoms" target. Round 2 drops that edge, because the target has no
iDISK node and no UMLS CUI.

**Hot flashes is a `Dis` here, although iDISK has `SS000254` hot flashes.** iDISK files a
condition under `Dis` when something is effective for it, and under `SS` when it is an adverse
reaction. The delta follows the same rule, so a relieved symptom gets a `Dis` node.

Some claims give no edge, and stay only as text in `purpose_claims` / `risk_claims`:

- a dose limit with no object ("do not exceed the recommended dose"),
- a usage instruction,
- a contaminant warning (Prop 65: lead, "reproductive harm"),
- a mechanism target (free radicals, nitric oxide),
- a target with no iDISK node and no CUI. There is no UMLS here yet, so a CUI comes only from an
  iDISK node of the other type.

### 1.3 File format

The delta **is** two JSONL files, one JSON object per line. Fields that are not set are left out of
the line. The iDISK release is never copied. Neo4j is rebuilt from the release plus these two files.

**`nodes.jsonl`** holds two kinds of line:

- **A new node.** Its `id` carries a prefix iDISK never uses. It must have a `name`.
- **An enrichment of an iDISK node.** Its `id` is the iDISK id and its `label` is iDISK's type. It
  may set only `purpose_claims`, `risk_claims`, `cautions` and `synonyms`, and never changes an
  iDISK column.

```json
{"id": "dsld:302459", "label": "DSP", "name": "Vitamin D 50 mcg (2000 IU) Instant Melts Orange Flavored", "dsld_id": 302459, "purpose_claims": [{"claim_id": "claim:302459:purpose:0", "text": "support your health"}, …]}
{"id": "DSP101688", "label": "DSP", "purpose_claims": [{"claim_id": "claim:53458:purpose:1", "text": "healthy sleep patterns"}, …], "risk_claims": […]}
{"id": "DSI000553", "label": "DSI", "cautions": [{"claim_id": "claim:203763:risk:0", "text": "consult your physician before using this or any product if you are pregnant …", "source": "DSLD", "strength": "consult", "about": "population:pregnancy", "dsld_id": 203763}, …]}
{"id": "fn:sleep", "label": "Function", "name": "sleep", "synonyms": ["healthy sleep patterns", "restful sleep", "tranquil rest", "wake up refreshed"], "kind": "function", "eu_health_relation": "reduction of sleep onset latency"}
{"id": "dis:C0600142", "label": "Dis", "name": "hot flashes", "cui": "C0600142"}
```

| Field | On | Meaning |
|---|---|---|
| `id` | every line | an iDISK id (enrichment), or a new id: `dsld:<dsld_id>` (DSP), `unii:<UNII>` or `dsld-group:<slug>` (DSI), `dis:<CUI>`, `ss:<CUI>`, `fn:<slug>` |
| `label` | every line | `DSI`, `DSP`, `Dis`, `SS`, `D` or `Function`. An enrichment must use iDISK's type |
| `name` | new nodes | the display name |
| `synonyms` | optional | the claim wordings merged into this node |
| `cui` | new `Dis` / `SS` | the UMLS CUI the id is built from |
| `kind` | `Function` | `function`, or `biomarker` for a measured level (blood glucose, blood lipids) |
| `eu_health_relation` | `Function`, optional | the matching EU register `health_relation` term |
| `dsld_id` | new `DSP` | the label's DSLD id, as an integer |
| `purpose_claims`, `risk_claims` | `DSP` | every extracted claim of the product's pilot labels, as `{claim_id, text}`, including claims that give no edge |
| `cautions` | `DSP`, or `DSI` when the label says which ingredient | `{claim_id, text, source, strength, about, dsld_id}` |

An `about` term is `<kind>:<value>`. The kind is one of `population`, `substance`, `condition`,
`procedure`, `activity` or `dose`. The value is an iDISK id where one exists
(`condition:DIS000045`), otherwise a slug (`population:pregnancy`, `substance:any-medication`).

**`edges.jsonl`**

```json
{"start": "DSP101688", "type": "has_ingredient", "end": "DSI000445", "source": "DSLD"}
{"start": "DSI001362", "type": "is_effective_for", "end": "dis:C0600142", "source": "DSLD", "claim_id": "claim:82306:purpose:1", "text": "relieve women from menopausal symptoms such as hot flashes", "source_sentence": "relieve women from menopausal symptoms, such as hot flashes", "effect": "relieve", "population": "women", "dsld_id": 82306}
{"start": "DSI000176", "type": "supports", "end": "fn:energy-metabolism", "source": "EU_register", "claim_id": "eu:762385", "text": "Iron contributes to normal energy-yielding metabolism", "verdict": "authorised"}
```

| Field | On | Meaning |
|---|---|---|
| `start`, `type`, `end` | every edge | the two node ids (delta or iDISK) and the relation |
| `source` | every edge | `DSLD`, `NHP` or `EU_register`. In Neo4j it becomes iDISK's `Source` property |
| `claim_id` | claim edges (required) | `claim:<dsld_id>:<purpose\|risk>:<i>`, `nhp:<product id>:<purpose\|risk>:<i>`, or `eu:<policy_item_id>` |
| `text` | claim edges (required) | the claim as extracted (normalised: lower case, punctuation removed) |
| `source_sentence` | optional | the original label sentence, kept where numbers or list boundaries matter |
| `verdict` | EU claims | `authorised` or `non_authorised` |
| `effect` | `is_effective_for` (required there, nowhere else) | `treat`, `relieve`, `prevent` or `reduce_risk` |
| `dose`, `duration`, `population` | optional | qualifiers; never triplets of their own |
| `dsld_id` | label claims | which label made the claim, even when the edge starts at a DSI, or at a DSP that merges several labels |

`has_ingredient` edges carry only `source`. The delta adds a `has_ingredient` row only where
iDISK doesn't already have that pair.

### 1.4 Building it

```python
from engine.repositories.idisk import loader as idisk_loader
from engine.repositories.kg import store
from engine.repositories.kg.schema import Node, Edge, ClaimText, Caution

base = idisk_loader.read_release()           # the iDISK 2.0 release, as published
store.write_graph("pilot", nodes, edges, base)  # checks the delta against iDISK, then overwrites data/kg/pilot/*.jsonl
store.rebuild_neo4j("pilot", base)              # wipes Neo4j, loads iDISK plus the delta (about 25 s)
```

`write_graph` refuses the whole delta if it finds any of these problems, and lists all of them in one
`ValueError`:

- a duplicate delta `id`,
- a new node without a `name`, without its label's id prefix, or a `Function` without `kind`,
- an enrichment whose label differs from iDISK's type, or that sets anything besides the enrichment fields,
- a caution whose `about` isn't `<kind>:<value>` with a known kind,
- an edge whose `start` or `end` is in neither the delta nor iDISK,
- an edge between labels the delta may not connect (§2.1), or an `interacts_with` edge,
- an edge without `source`, or a claim edge without `claim_id` and `text`,
- `effect` missing on `is_effective_for`, or set on any other relation.

`rebuild_neo4j` doesn't repeat these checks. If a hand-edited edge names an id that is in neither
the delta nor iDISK, it stops with a `KeyError` before it touches Neo4j. It returns the counts of
the delta report (§2.5).

Notebook 18 builds the current delta from round 1's files. Its first cell has the command that
starts Neo4j.

---

## 2. What the built graph looks like

### 2.1 The schema

```mermaid
flowchart LR
    DSP[DSP<br/>product] -- has_ingredient --> DSI[DSI<br/>ingredient]
    DSI -- is_effective_for --> Dis[Dis<br/>disease]
    DSI -- has_adverse_reaction --> SS[SS<br/>sign or symptom]
    DSI -- interacts_with --> D[D<br/>drug]
    DSI -- supports --> F[Function<br/>new type]
    DSP -. supports .-> F
    DSP -. is_effective_for .-> Dis
    DSP -. has_adverse_reaction .-> SS
```

Solid arrows are iDISK's relations, plus `supports`, which is new. Dotted arrows exist only in the
delta. iDISK's clinical relations start only at a DSI, so a claim that starts at a product widens
iDISK's model.

| Neo4j label | What | Comes from | Pilot examples |
|---|---|---|---|
| `DSP` | a product | iDISK (NHP and DSLD products), plus new DSLD labels | CoQ10 60 mg (`DSP115767`), `dsld:302459` |
| `DSI` | a supplement ingredient | iDISK | Melatonin (`DSI001908`), Ubiquinone (`DSI000553`) |
| `Dis` | a disease, or a symptom something is effective for | iDISK, plus new `dis:<CUI>` | Osteoporosis, `dis:C0600142` hot flashes |
| `SS` | a sign or symptom, as an adverse reaction | iDISK, plus new `ss:<CUI>` | Nausea, Skin rash |
| `D` | a drug | iDISK only | Atorvastatin |
| `Function` | a body function, a state of wellbeing, or a measured level | the delta only | `fn:sleep`, `fn:immune-function`, `fn:blood-glucose` |

| Relation | From → to | iDISK rows | What the delta adds |
|---|---|---:|---|
| `has_ingredient` | DSP → DSI | 317,062 | pairs from pilot labels that iDISK lacks |
| `is_effective_for` | DSI (or DSP) → Dis | 827 | label claims of a beneficial effect, with `effect` |
| `has_adverse_reaction` | DSI (or DSP) → SS | 1,342 | "discontinue if X occurs" claims, where X is an adverse effect of the product |
| `interacts_with` | DSI → D | 535 | nothing: drugs named in cautions stay in `cautions` |
| `supports` | DSI or DSP → Function | — (new) | function and wellbeing claims, from labels and the EU |

### 2.2 Two layers: iDISK and the delta

Every node and edge has `added`: `false` for iDISK, `true` for the delta. An iDISK node that the
delta enriched also has `enriched: true`. Edges also carry iDISK's `Source` (`MSKCC`, `NHP`, `DSLD`
or `"NHP, DSLD"` for iDISK's rows; `DSLD` or `EU_register` for the delta's). Use either property to
separate the two.

An iDISK node keeps its CSV columns under their published names: `DSLD_ID`, `NHP_ID`, `Purpose`,
`Risk` and `Company_Name` on DSPs; `Common Names`, `Background` and `Mechanism of action` on DSIs.
Names with a space need backticks in Cypher (``i.`Common Names` ``).

The delta's metadata looks different in Neo4j than in the JSONL, because Neo4j properties can't
hold maps:

| JSONL | Neo4j |
|---|---|
| `purpose_claims`, `risk_claims`: `{claim_id, text}` items | lists of the texts only |
| `cautions`: `{claim_id, text, source, strength, about, dsld_id}` items | `do_not_use` and `consult` (lists of `about` terms) and `caution_texts` |

For which label said what, read the JSONL with `loader.read_nodes("pilot")`.

### 2.3 A worked example

Three label claims and one EU claim, together with iDISK's own rows. Dotted boxes are metadata, not
nodes.

```mermaid
flowchart LR
    p1["DSP109836<br/>MenoStrong (DSLD 82306)"] -- has_ingredient --> g["DSI001362<br/>4',5,7-Trihydroxyisoflavone"]
    g -- "is_effective_for · DSLD<br/>effect: relieve · population: women<br/>claim:82306:purpose:1" --> hf["dis:C0600142<br/>hot flashes (new)"]

    p2["DSP115767<br/>CoQ10 60 mg (DSLD 203763)"] -- has_ingredient --> q["DSI000553<br/>Ubiquinone"]
    q -.- qc["consult: population:pregnancy, population:lactation,<br/>substance:any-medication, condition:any-medical-condition"]

    p3["DSP116866<br/>Maxi-Skin Collagen + C & A (DSLD 76315)"] -- has_ingredient --> col["DSI000363<br/>collagen"]
    p3 -- has_ingredient --> vc["DSI000041<br/>Vitamin C"]
    p3 -- has_ingredient --> va["DSI000011<br/>Vitamin A"]
    p3 -- "supports · DSLD<br/>claim:76315:purpose:1" --> se["fn:skin-elasticity"]

    vc -- "supports · EU_register<br/>authorised · eu:766809" --> imm["fn:immune-function"]
    vc -- "is_effective_for · MSKCC" --> cold["Dis: Common cold"]
```

What the example shows:

- **Label claims land on iDISK's nodes.** All three labels are iDISK products (their DSLD id is in
  the DSP's `DSLD_ID` list), and all five ingredients are iDISK DSIs.
- **A caution is not an edge.** CoQ10's "consult your physician if you are pregnant or nursing,
  taking medication…" sits on the ingredient as four `about` terms in `consult`.
- **Ingredient-level vs product-level.** MenoStrong and CoQ10 have one active ingredient each, so
  their claims sit at the DSI. The collagen product has three, and the label doesn't say which one
  enhances skin elasticity, so the claim starts at the DSP.
- **Label, EU and iDISK rows meet at shared nodes.** Vitamin C's EU-authorised immune claim and
  iDISK's MSKCC rows start at the same `DSI000041` that the collagen product points to.

### 2.4 Ids: who identifies a new node

The delta never makes up a concept's identity. A new node is keyed by an outside authority:

| New node | Id | Authority |
|---|---|---|
| `DSP` | `dsld:<dsld_id>` | a DSLD label that no iDISK DSP lists in its `DSLD_ID` cell |
| `DSI` | `unii:<UNII>`, else `dsld-group:<slug>` | FDA's UNII, else DSLD's ingredient group. A row with a placeholder UNII (`0`, `1`) and a `TBD` group gets no node |
| `Dis`, `SS` | `dis:<CUI>`, `ss:<CUI>` | UMLS. One CUI can need both |
| `Function` | `fn:<slug>` | the one type the delta defines itself |

No new `D`. In the current pilot every ingredient matched an iDISK DSI, so there are no `unii:` or
`dsld-group:` nodes yet.

### 2.5 Size: the delta report

`rebuild_neo4j` returns these counts, and notebook 18 prints them:

| Nodes | iDISK 2.0 | delta: new | delta: enriched iDISK nodes |
|---|---:|---:|---:|
| `DSI` | 7,876 | 0 | 20 (cautions) |
| `DSP` | 163,806 | 26 | 74 |
| `Dis` | 172 | 2 (hot flashes, joint pain) | 0 |
| `SS` | 424 | 0 | 0 |
| `D` | 214 | 0 | 0 |
| `Function` | — | 43 (3 `biomarker`) | — |

| Relations, delta rows | from a DSI | from a DSP |
|---|---:|---:|
| `has_ingredient` (DSLD) | — | 674 |
| `supports` (DSLD) | 38 | 23 |
| `supports` (EU_register) | 12 | 0 |
| `has_adverse_reaction` (DSLD) | 4 | 2 |
| `is_effective_for` (DSLD) | 2 | 0 |

The 81 claim edges come from 63 claims: 53 from labels and 10 from the EU. There are also 88
caution items, on 20 DSIs and 18 DSPs. Neither `is_effective_for` pair is in iDISK already.

Some round 1 claims gave no edge in round 2:

- 9 EU claims whose subject is a class (sugar replacers, antioxidants) or an ingredient that is in
  neither iDISK nor a pilot label (wheat bran fibre, sea buckthorn oil),
- 4 disease and 4 adverse-reaction targets with no iDISK id and no CUI (menopausal symptoms,
  tachycardia, blurred vision, …), which UMLS would recover,
- 3 Prop 65 warnings,
- round 1's `ing:tbd`, which had merged several DSLD rows whose group is `TBD`.

---

## 3. How to write a query

### 3.1 Where queries run

Neo4j must be running (the start command is in notebook 18's first cell). From Python:

```python
import pandas as pd
from engine.repositories.kg import loader

pd.DataFrame(loader.query("""
    MATCH (i:DSI {id: $ing})-[r:supports]->(f:Function)
    RETURN f.name AS function, r.text AS claim
""", ing="DSI000022"))
```

`query` runs the Cypher read-only and returns one dict per row. Each keyword argument becomes a
`$parameter`. Queries see the graph as of the last `rebuild_neo4j`. Neo4j's address and login come
from `.env` (`NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`).

For browsing, open the Neo4j Browser at http://localhost:7474 through an SSH tunnel
(`ssh -L 7474:localhost:7474 -L 7687:localhost:7687 <host>`). A query that returns nodes and edges
there is drawn as a picture. With all of iDISK loaded, add a `LIMIT` before you draw anything.

### 3.2 Cypher in five pieces

**1. A pattern describes what to find.** `( )` is a node and `-[ ]->` an edge. A name before the
colon binds a variable; the part after the colon is the label or type. `|` means either.

```cypher
(i:DSI)-[r:supports]->(f:Function)
(t:Function|Dis|SS)
```

**2. Curly braces filter on properties.** This works on nodes and on edges.

```cypher
(:Function {id: 'fn:sleep'})
-[r:supports {Source: 'EU_register', verdict: 'authorised'}]->
-[r {added: true}]->
```

**3. `WHERE` handles anything else.** Text search, `OR`, list checks, negation:

```cypher
WHERE toLower(t.name) CONTAINS 'joint'
   OR any(x IN coalesce(t.synonyms, []) WHERE toLower(x) CONTAINS 'joint')
WHERE 'population:pregnancy' IN n.consult
```

**4. `RETURN` chooses the columns.** Aggregations (`count`, `collect`) group by the other returned
columns, like `GROUP BY` in SQL:

```cypher
RETURN f.name AS function, count(DISTINCT r.claim_id) AS claims
ORDER BY claims DESC
```

**5. `OPTIONAL MATCH` is a left join.** It keeps the row even when the extra pattern finds nothing;
the missing variables are `null`.

Other useful functions: `labels(n)[0]` (a node's label), `type(r)` (an edge's type), `coalesce(a, b)`
(the first non-null value), and `EXISTS { … }` (does a pattern exist).

### 3.3 From a question to a query

1. **Find the anchor.** Which node is fixed by the question? A function (`fn:sleep`), an ingredient
   (`DSI000022`), a disease, or a label (`dsld_id`)? Anchor on `id` when you know it. When you don't,
   search `name` (and `synonyms` on delta nodes), and check for iDISK's near-duplicates (§3.5).
2. **Choose the relation.** Wellbeing and functions → `supports`. Diseases → `is_effective_for`.
   Adverse reactions → `has_adverse_reaction`. Cautions aren't edges: read `do_not_use` and `consult`
   on DSP and DSI nodes.
3. **Decide on product-level claims.** Leave the subject's label off (`(s)`) to get DSI and DSP
   claims together, or set `(s:DSI)` / `(s:DSP)`. A product-level claim reaches an ingredient only
   if you walk `has_ingredient`.
4. **Decide on iDISK vs delta.** Filter on `added` or `Source`, or return them as columns.
5. **Filter on claim properties:** `verdict`, `effect`, `dsld_id`, `population`.
6. **Count claims, not edges:** use `count(DISTINCT r.claim_id)`.

### 3.4 Query cookbook

Every query below was run on the pilot graph on 2026-12-01. The results shown are from that run.

**Q1. Which ingredients or products claim to affect sleep?**

```cypher
MATCH (s)-[r:supports]->(:Function {id: 'fn:sleep'})
RETURN labels(s)[0] AS level, s.name AS subject, r.Source AS source, r.text AS claim
```

| level | subject | source | claim |
|---|---|---|---|
| DSP | Sleep Soundly Advanced | DSLD | supports restful sleep |
| DSP | Sleep | DSLD | wake up refreshed |
| DSI | L-Tryptophan | DSLD | healthy sleep patterns |
| DSI | Melatonin | DSLD | give you the tranquil rest you deserve |

**Q2. What does one ingredient claim to do, and what are its risks? (iDISK and delta together)**

```cypher
MATCH (i:DSI {id: $ing})-[r:supports|is_effective_for|has_adverse_reaction|interacts_with]->(t)
RETURN type(r) AS relation, t.name AS target, r.Source AS source, r.added AS added, r.text AS claim
ORDER BY added, relation
```

```cypher
MATCH (i:DSI {id: $ing}) RETURN i.do_not_use AS do_not_use, i.consult AS consult
```

With `ing="DSI000022"` (Vitamin D): 12 iDISK rows from MSKCC (7 adverse reactions such as
hypercalcemia, 2 drug interactions, and `is_effective_for` osteoporosis, seasonal affective
disorder and cancer), plus 3 delta `supports` rows from labels (bone health twice, overall health).
Its cautions are `consult: [population:pregnancy, population:lactation]`.

**Q3. Who supports an ingredient affecting immune function: labels only, or the EU?**

```cypher
MATCH (s)-[r:supports]->(:Function {id: 'fn:immune-function'})
RETURN s.name AS subject, r.Source AS source, coalesce(r.verdict, '-') AS verdict, count(*) AS claims
ORDER BY subject
```

Selenium and Vitamin C are EU-authorised, *Bifidobacterium longum* is EU-non-authorised, and
Astragalus, Yeast and Vitamin D (cholecalciferol) are backed only by labels.

**Q4. Cautions: for whom?**

```cypher
MATCH (n) WHERE n.do_not_use IS NOT NULL OR n.consult IS NOT NULL
UNWIND coalesce(n.do_not_use, []) + coalesce(n.consult, []) AS about
RETURN about, count(DISTINCT n) AS nodes
ORDER BY nodes DESC
```

population:pregnancy 17, population:lactation 16, substance:any-medication 10,
condition:any-medical-condition 8, population:under-18 7, procedure:surgery 4, …

One term at one strength:

```cypher
MATCH (n) WHERE 'population:pregnancy' IN n.do_not_use
RETURN labels(n)[0] AS level, n.name AS name
```

→ VigRX and Candicidal (DSP), oregano and Stevia (DSI).

**Q5. What does the delta add to iDISK?** Run `rebuild_neo4j`, or read notebook 18's delta report
(§2.5). The one overlap check, for disease claims iDISK might already hold:

```cypher
MATCH (i:DSI)-[r:is_effective_for {added: true}]->(d:Dis)
RETURN i.name AS ingredient, d.name AS disease, r.effect AS effect,
       EXISTS { (i)-[:is_effective_for {added: false}]->(d) } AS in_idisk
```

→ 4',5,7-Trihydroxyisoflavone → hot flashes (relieve), Turmeric → joint pain (treat); neither is in iDISK.

**Label claims on functions the EU has a verdict on**

```cypher
MATCH (s)-[l:supports {Source: 'DSLD'}]->(f:Function)<-[e:supports {Source: 'EU_register'}]-(j)
RETURN f.name AS function, count(DISTINCT l.claim_id) AS label_claims,
       collect(DISTINCT j.name + ' (' + e.verdict + ')') AS eu
ORDER BY label_claims DESC
```

| function | label_claims | eu |
|---|---:|---|
| immune function | 3 | Vitamin C (authorised), Bifidobacterium longum (non_authorised), Selenium (authorised) |
| digestion | 3 | Bifidobacterium longum (non_authorised) |
| hormonal balance | 2 | isoflavones (non_authorised) |
| memory | 1 | Lecithin (non_authorised) |
| vision | 1 | Docosahexaenoic acid (authorised) |

**Label claims on functions with no EU-authorised claim**

```cypher
MATCH (s)-[l:supports {Source: 'DSLD'}]->(f:Function)
WHERE NOT EXISTS {
  MATCH (f)<-[:supports {Source: 'EU_register', verdict: 'authorised'}]-()
}
RETURN f.name AS function, count(DISTINCT l.claim_id) AS label_claims
ORDER BY label_claims DESC
```

bone health 6, overall health 4, sleep 4, digestion 3, heart health 3, … In the pilot this means only
"not among the 20 EU claims drawn", not "not authorised in the EU".

**Find a target by wording, in iDISK and the delta**

```cypher
MATCH (t:Function|Dis|SS)
WHERE toLower(t.name) CONTAINS $word
   OR any(x IN coalesce(t.synonyms, []) WHERE toLower(x) CONTAINS $word)
RETURN labels(t)[0] AS label, t.id AS id, t.name AS name, t.added AS added
```

With `word="joint"`: iDISK's `DIS000107` (temporomandibular joint disorders) and `SS000280`
(joint pain), and the delta's `dis:C0003862` (joint pain) and `fn:joint-health`.

**A product-level claim and the ingredients that could be behind it**

```cypher
MATCH (p:DSP)-[r:supports]->(:Function {id: 'fn:skin-elasticity'})
MATCH (p)-[:has_ingredient]->(i:DSI)
RETURN p.name AS product, r.text AS claim, collect(i.name) AS candidates
```

→ Tri-Layer Maxi-Skin Collagen + C & A, "enhance skin elasticity", [collagen, Vitamin C, Vitamin A].

**Everything one label claims**

A claim edge carries the label's `dsld_id`, wherever it starts:

```cypher
MATCH (s)-[r]->(t) WHERE r.dsld_id = $dsld_id
RETURN labels(s)[0] AS level, s.name AS subject, type(r) AS relation, t.name AS target, r.claim_id AS claim_id
```

With `dsld_id=219862`, one claim gives five `supports` edges from Vitamin D (cholecalciferol): bone,
dental, immune, prostate and breast health, all `claim:219862:purpose:1`.

The label's claim text sits on its DSP. An iDISK DSP lists the label in `DSLD_ID`, and a new DSP
has `dsld_id`:

```cypher
MATCH (p:DSP) WHERE $dsld_id IN p.DSLD_ID OR p.dsld_id = $dsld_id
RETURN p.id AS id, p.name AS name, p.purpose_claims AS purpose, p.risk_claims AS risk
```

**Adverse reactions the delta adds, beside iDISK's**

```cypher
MATCH (s)-[r:has_adverse_reaction {added: true}]->(t:SS)
OPTIONAL MATCH (s)-[m:has_adverse_reaction {Source: 'MSKCC'}]->(t)
RETURN labels(s)[0] AS level, s.name AS subject, t.name AS reaction, m IS NOT NULL AS also_mskcc
```

→ St. John's Wort (`Hypericum perforatum`) → Skin rash, DHEA → dizziness, Nattokinase → stomach
upset, Fennel → Skin irritation, and two products. None of these six is already in iDISK.

### 3.5 Pitfalls

| Pitfall | Why | What to do |
|---|---|---|
| Round 1 queries fail | `Ingredient`, `Product`, `Condition`, `HAS_EFFECT_ON` and `HAS_CAUTION` no longer exist | use the iDISK labels and relations of §2.1 |
| `count(*)` counts edges | one claim with five targets is five edges (81 edges, 63 claims) | `count(DISTINCT r.claim_id)` |
| Product-level claims are missed | 25 of the 81 claim edges start at a DSP | leave the subject unlabelled, or walk `has_ingredient` |
| A query is slow or draws thousands of nodes | iDISK has 163,806 products and 317,062 `has_ingredient` rows | anchor on an `id`, filter on `added: true`, add `LIMIT` |
| One ingredient is several DSIs | iDISK itself has five Vitamin D DSIs (`DSI000022` Vitamin D, `DSI000413` D3, `DSI007621` cholecalciferol, …), and pilot claims sit on two of them | search by name; deduplication is deferred |
| One condition is a `Dis` and an `SS` | iDISK's rule: effective-for targets are `Dis`, adverse reactions `SS`. Hot flashes is `SS000254` and `dis:C0600142` | search `Dis\|SS` together |
| A label is missed | an iDISK DSP lists it in `DSLD_ID` (a list), a new DSP in `dsld_id` (an integer) | check both, as in the "everything one label claims" query |
| Cautions can't be traced to a label in Neo4j | `do_not_use` / `consult` hold only the `about` terms, and a term can repeat | read `loader.read_nodes("pilot")` for `claim_id` and `dsld_id` |
| `purpose_claims` in Neo4j has no claim ids | Neo4j properties can't hold maps | same: read the JSONL |
| `Purpose` ≠ `purpose_claims` | `Purpose` and `Risk` are iDISK's NHP licence text; `purpose_claims` and `risk_claims` are the delta's label claims | query the one you mean |
| Exact `name` matches miss | names are as written, with iDISK's mixed case ("Skin rash", "skin rash") | `toLower(…) CONTAINS`, and `synonyms` on delta nodes |
| Missing properties are `null` | `verdict` exists only on EU edges, `effect` only on `is_effective_for`, `text` only on delta edges | `coalesce(...)`; `IS NULL` / `IS NOT NULL` |
| Edits in Neo4j disappear | every `rebuild_neo4j` wipes the database | change the JSONL, then rebuild |
