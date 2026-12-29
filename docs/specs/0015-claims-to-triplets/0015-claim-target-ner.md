# Claim target NER: GLiNER-BioMed, fine-tuned on the graph's four target types

- **Status:** accepted 2026-12-27, with functions at 0.93 precision instead of 0.95; built the same day.
  **Done 2026-12-21 to 2026-12-27:** see [What was done instead](#what-was-done-instead).
  The model choice rests on the NER
  probe of 2026-12-06 (`~/ner-probe/`, outside the repo; summarised in [Why](#why)). Revised
  2026-12-09: linking a span to a node added, from a UMLS probe (`~/umls-probe/`, outside the
  repo). Revised 2026-12-10: that linking, the one-edge-per-triplet merge and Q-E to Q-I moved to
  spec [0016](0016-deduplication.md) (deduplication), which is built after this spec. Revised
  2026-12-23: [every combination of targets](#every-combination-of-targets) and what it becomes,
  a population on an adverse edge, a third outcome for risk claims (neither), Q-J to Q-L. Revised
  2026-12-27: span rules 7 to 12, from the user's label review. Revised 2026-12-29:
  [wording rules](#wording-rules) in code after the model, from the user's check of 200 texts.
- **Date:** 2026-12-07
- **Scope:** new `engine/models/gliner_model.py` and `engine/controllers/gliner_controller.py`,
  `configs/gliner.toml`; new repository folder `engine/repositories/claim_targets/` (data in
  `data/claim_targets/`); new repository folder `engine/repositories/eu_register/` (the EU
  register has no reader yet); new prompt folder `engine/repositories/prompts/claim_targets/`;
  new `engine/services/claim_targets/`; dependencies `gliner` and a CUDA build of `torch`;
  ADR 0002 v15 and ADR 0003 v9 ("structure" gains the folders above); tests; notebook
  `20_claim_targets.ipynb`.

Governed by ADR 0002 (latest version) and ADR 0003. Builds on spec 0013 (what a claim becomes in
the graph). Reads the extraction run `full214780-r4-2610131822-0`, the iDISK 2.0 release (NHP
licence text) and the EU register. It changes none of them.

Out of scope:
- **How the claim's kind is decided** (effect, adverse, caution, neither). What each kind becomes
  is [below](#after-the-ner-into-the-graph), but the step that picks it still needs its own spec
  (see [Why](#why)).
- **Turning spans into nodes and edges.** Linking a span to a node and merging claims into one
  edge per triplet are spec [0016](0016-deduplication.md), parts 2 and 3.
- **The LLM step** for what the NER leaves unconfident.
- **Where the full run's output is saved.** That is decided by the step that reads it, as in
  spec 0014 Q-A.
- **Claims not in English.** EU non-authorised claims in French, Spanish and other languages.

## Why

Spec 0013 found that a claim becomes an edge through two decisions: what kind of claim it is,
and what it is about. The target's type picks the relation:

| kind | target type | edge (spec 0013) |
|---|---|---|
| effect | C condition | `is_effective_for` → `Dis` |
| adverse | C condition | `has_adverse_reaction` → `SS` |
| effect | F function (incl. a measured level) | `supports` → `Function` |
| caution | P population, S substance, C condition | `cautions` metadata (`population:…`, `substance:…`, `condition:…`) |
| effect, adverse | P population | no edge of its own: the `population` property of the claim's edges |

The NER finds the targets and their types. The pilot did this by hand.

**The probe.** 200 distinct claim texts, drawn with a fixed seed: 70 DSLD purpose, 40 DSLD risk,
30 NHP purpose, 30 NHP risk and 30 EU. The reference was written by Claude and has not been
reviewed yet. Six off-the-shelf models were scored. The best was **GLiNER-BioMed large** with
11 zero-shot labels mapped onto the four types, at threshold 0.5:

| type | mentions | F1, any overlap counts | F1, exact span |
|---|---:|---:|---:|
| C condition | 131 | 0.84 | 0.84 |
| F function | 200 | 0.80 | 0.58 |
| P population | 50 | 0.80 | 0.59 |
| S substance (risk texts only) | 59 | 0.77 | 0.67 |

The other models (scispaCy BC5CDR, a PubMedBERT BC5CDR model, BENT, d4data) have no label for a
function, and so found no F at all.

**Overlap is not enough.** A span becomes a node, so its boundaries matter. 76 of the 389
mentions GLiNER found had the wrong boundaries: "utilization" for "utilization of glucose", and
"cardiovascular and joint health" as one span where the graph needs two.

**No threshold fixes F or P.** Exact-span precision and recall at each threshold:

| type | 0.5 | 0.7 | 0.8 | 0.9 | 0.95 |
|---|---|---|---|---|---|
| C | P .78 R .90 | P .82 R .88 | P .85 R .85 | P .90 R .76 | P .91 R .63 |
| F | P .56 R .60 | P .60 R .51 | P .59 R .41 | P .66 R .32 | P .66 R .21 |
| P | P .62 R .56 | P .70 R .52 | P .74 R .50 | P .75 R .36 | P .71 R .20 |
| S | P .59 R .78 | P .69 R .76 | P .78 R .76 | P .86 R .64 | P .91 R .54 |

F and P never reach 0.9 precision. Their errors are confident, and they are about our
definitions, not about the text:

- **Pregnancy and nursing are typed as a function.** That is 11 of the 15 P mentions missed.
- **Measured levels are typed as a condition:** "blood pressure", "cholesterol level",
  "arterial stiffness". Spec 0013 makes them a `Function` of kind `biomarker`.
- **Words that are not targets are tagged:** "product", "physician", "capsules" as substances
  (most of S's 21 false positives); "maintenance", "body", "diet", "health" as functions
  (about 25).
- **Boundaries miss the graph's rules:** coordinations are not split, and complements are cut
  off.

A zero-shot model cannot know any of this; examples can teach it. Hence this spec: fine-tune
the best model on our four types and our span rules.

**Claim kind is a separate problem.** A zero-shot NLI classifier (DeBERTa-v3-large) got 163 of
200 right. Guessing from the source alone (purpose → effect, risk → caution) gets 171. Most of
that guess's errors are texts that are no claim at all (23 of 29). A span model does not answer
this.

**Size of the job.** Distinct texts, lowercased with spaces collapsed: DSLD 149,509 purpose and
43,045 risk; NHP 47,272 purpose and 72,511 risk sentences; EU 2,337 claims. That is about
314,700 texts.

## The task

Input: one claim text and its source (`dsld_purpose`, `dsld_risk`, `nhp_purpose`, `nhp_risk`,
`eu`). Output: every target in it, as a span of the text with a type and a score.

For example, a DSLD risk text from the probe (`dsld_risk:24`):

```
input   source  dsld_risk
        text    "pregnant or nursing mothers children under 18 and individuals with a known
                 medical condition should consult a physician about using this or any"

output  type  span                       start–end
        P     pregnant                   0–8
        P     nursing mothers            12–27
        P     children under 18          28–45
        C     known medical condition    69–92
```

Each mention also carries the model's score, and `confident` when the score is at or above its
type's threshold ([Objective](#objective)).

This text is a caution, so it gives no edge. It becomes metadata on the label's DSP (spec 0013):
four `cautions` items with `strength: consult` and `about` `population:pregnancy`,
`population:lactation`, `population:under-18` and `condition:any-medical-condition`. In Neo4j
that is the list `consult` on the DSP node. Only C and F, in effect and adverse claims, give
triplets.

Zero-shot GLiNER today, at 0.5, returns `P pregnant or nursing mothers` (0.73) as one span,
`P children under 18` (1.00), `P individuals` (0.59), `C known medical condition` (0.82) and
`S physician` (0.54): two right, three wrong. More examples follow the span rules below.

### Types

| type | what it is | examples |
|---|---|---|
| **C** condition | a disease, symptom, sign, deficiency or adverse reaction, incl. a generic "medical condition"; a level named as a disorder ("high blood pressure") | jet lag, abdominal pain, copper deficiency, medical condition, high or low blood pressure |
| **F** function | a body function, a state of wellbeing, a body part or system as the thing supported, or a measured level | immune function, joint health, digestion, hair, cardiovascular, blood pressure, cholesterol levels |
| **P** population | who a claim is for or who must not use the product: a life stage, age, sex or condition of a group | pregnant, nursing, trying to conceive, children under 18, adults, experienced athletes |
| **S** substance | **in risk texts only:** a drug, drug class or other product the caution names | warfarin, MAO inhibitors, blood thinners, alcohol, medication |

**Ignored regions** are marked in the reference and not scored: a prediction there is neither
right nor wrong. They are the product's own ingredients, mechanisms (antioxidant, free radicals,
oxidative stress, nitric oxide), TCM concepts (replenish qi), generic "good health", the product
itself, allergens ("allergic to peppermint") and procedures (medical scans).
Since 2026-12-29 the [wording rules](#wording-rules) mark "good health" and "free radical damage" after the model. The
labels and the model still leave them out.

### Span rules

The probe's reference does not follow these rules everywhere. Phase 0 revises it.

1. **One span per target in a coordination.** "Cardiovascular and joint health" gives
   "cardiovascular" (F) and "joint health" (F). "Heart, liver, kidney or thyroid disease" gives
   "heart", "liver", "kidney" (each C) and "thyroid disease" (C). The type carries the shared
   head word: "heart" typed C means heart disease. Linking (spec 0016) restores the full name.
2. **Keep the whole noun phrase with its complements:** "utilization of glucose",
   "production of collagen", "growth of healthy bacteria in the digestive tract".
3. **Drop a leading evaluative word:** healthy, normal, good, optimal. "Healthy vision" gives
   "vision", "normal function of the immune system" gives "function of the immune system".
   Keep it when it is part of a disorder's name ("high blood pressure").
4. **Drop a verb that only says the effect** (supports, promotes, reduces, shred, form, build).
   "Shred fat" gives "fat", "form red blood cells" gives "red blood cells". Keep a noun
   compound that names a function ("muscle building", "energy production"). Keep a verb that is
   the only wording of the target ("calm down", "energizing").
5. **A population span includes its qualifier:** "children under 18", "nursing mothers",
   "may become pregnant".
6. **A span is verbatim text**, case-insensitive, never rewritten.

Added 2026-12-27 from the user's review ([rules and counts](../../ner-3000-label-rules.md)):

7. **Rule 1 stops where a part means nothing alone:** "high or low blood pressure" and "absorption
   of calcium and phosphorus" stay whole.
8. **Mark the condition, not "symptoms of" it:** "symptoms of menopause" gives "menopause".
9. **No internal organs from traditional medicine:** "tonify the kidney" gives nothing. Ordinary
   conditions, tendons, bones and nerves in the same text are still marked.
10. **Mark a name once:** an abbreviation or foreign name right after it is not marked.
11. **Keep words for how strong, how often or how brief:** "occasional discomfort".
12. **Not marked:** what a purpose claim says does not happen ("non flushing niacin"), a diet as a
    population, "intensity". Detoxification joins the ignored regions.

These rules are also the prompt for the silver labeller (phase 2), so humans and Qwen label
with one text.

### Wording rules

Added 2026-12-29 from the user's check of 200 texts of the full run (190 answered: 176 right, 13 wrong, 1 unsure; the page
showed the marks as corrected by Claude). `apply_target_rules` applies them after the model, in **purpose texts only**.
Each mark it adds or changes names its rule.

| rule | does | texts | claims |
|---|---|---:|---:|
| `good_health` | marks "good health" as F | 4,153 | 31,105 |
| `free_radical_damage` | marks "free radical damage" and "damage caused by / from free radicals" as C | 468 | 1,138 |
| `healthy_aging` | extends an F mark on "aging" to "healthy aging": "supports aging" says something else | 239 | 1,198 |
| `fought` | turns an F mark on acidity, lactic or stomach acid, or aging into C right after a verb that fights it | 81 | 183 |

- **An added mark never overlaps a confident one.** The model's mark stays.
- **`fought` works one way only.** Turning C into F where no such verb stands was tried and dropped: in "free radicals
  contribute to cell aging" C is right. A verb negated by "without" or "not", "anti aging",
  "healthy aging" and a mark on the whole of "buffering of lactic acid" are left alone.
  Cholesterol and blood pressure stay F, as measured levels.
- **Why code and not training:** they are fixed wordings, and the labels were made to leave two of them out.

**Checked 2026-12-29**, on the full run's saved marks:

- The user's answers: the 5 texts marked wrong that the rules are for come out as noted (3746 as agreed in
  conversation); no text marked right changes. Checked on the marks as the page showed them.
- Every changed mark names a rule, and no risk text changes. Claims without a target go from 202,932 to 172,658.
- Claude read all 81 `fought` texts and about 260 marks of the other three, picked for unusual contexts plus random ones. One
  error, "without reducing stomach acid", was fixed. Left as they are: two marks where "lowers acidity" is about the product.
- The 600 blind-labelled texts: 2 change, and F1 goes from 0.9455 to 0.9442, because their labels follow the older rules
  ("healthy aging" labelled "aging", "good health" not labelled). It shows that little else moves, not that the marks got better.

### Examples

Real probe texts. "Should return" follows the span rules (the probe's reference does not yet
everywhere, e.g. it has "healthy vision"). "Zero-shot today" is GLiNER-BioMed large at 0.5, its
labels mapped to the four types, S dropped outside risk texts; scores in brackets.

| text (source) | should return | zero-shot today | shows |
|---|---|---|---|
| "cardiovascular and joint health" (dsld_purpose) | F `cardiovascular`, F `joint health` | F `cardiovascular and joint health` (.87) | rule 1: split a coordination |
| "key ingredients in core load may assist in the utilization of glucose" (dsld_purpose) | F `utilization of glucose` | F `utilization` (.97) | rule 2: keep the complement |
| "support healthy cholesterol levels in the body" (dsld_purpose) | F `cholesterol levels` | F `healthy` (.67), F `body` (.99) | rule 3 drops "healthy"; a measured level is F; "body" is no target |
| "to shred fat and reveal your ultimate physique" (dsld_purpose) | F `fat` | F `fat` (.81) | rule 4: drop the effect verb "shred" |
| "Consult a health care practitioner prior to use if you are taking prescription blood-thinning medication such as warfarin or heparin." (nhp_risk) | S `prescription blood-thinning medication`, S `warfarin`, S `heparin` | S `warfarin` (.99), S `heparin` (.99); `blood-thinning medication` only at .44 | S in a risk text; whole noun phrase |
| "(2) Helps to prevent and/or reduce the effects of jet lag (e.g. daytime fatigue, sleep disturbance) for people travelling by plane …" (nhp_purpose) | C `jet lag`, C `daytime fatigue`, C `sleep disturbance`; ignored: `people travelling by plane` | the three C (.89, .99, .98), P `people` (.85, in the ignored region, not scored) | C is already good zero-shot |
| "consult with a physician before taking this product" (dsld_risk) | nothing | S `physician` (.68), S `product` (.84) | a text with no target |

## After the NER: into the graph

The graph's schema is spec 0013's: iDISK's nodes (`DSI`, `DSP`, `Dis`, `SS`, `D`) plus
`Function`, iDISK's relations plus `supports`, and `cautions` as metadata on a DSI or DSP.

From a claim to triplets. Green leaves are triplets. Grey leaves are not: a population is a
property of the claim's edges, and a caution is metadata on the subject `s`.

```mermaid
flowchart TD
    claim["product claim<br/>s = its subject: DSI or DSP (spec 0009)"]
    claim --> src{"purpose or risk?"}
    src -->|purpose| pl{"NER label?"}
    src -->|risk| kind{"what does the<br/>risk claim say?"}
    kind -->|"adverse:<br/>the product causes it"| al{"NER label?"}
    kind -->|"caution: avoid it,<br/>or ask a doctor"| cl{"NER label?"}
    kind -->|neither| n1["nothing:<br/>claim text only"]

    pl -->|F| t1["(s, supports, Function)"]
    pl -->|C| t2["(s, is_effective_for, Dis)"]
    pl -->|P| m1["population property<br/>of the claim's edges"]
    al -->|C| t3["(s, has_adverse_reaction, SS)"]
    al -->|P| m5["population property<br/>of the claim's edges"]
    al -->|S| m4["caution substance:…"]
    cl -->|C| m2["caution condition:…"]
    cl -->|P| m3["caution population:…"]
    cl -->|S| m4

    classDef triplet fill:#d4edda,stroke:#2e7d32,color:#000
    classDef meta fill:#eeeeee,stroke:#999999,color:#000
    class t1,t2,t3 triplet
    class m1,m2,m3,m4,m5,n1 meta
```

| leaf | claim | NER | output |
|---|---|---|---|
| purpose, F | "support colon health and digestion" | F `colon health`, F `digestion` | (DSI003308, supports, fn:colon-health), (DSI003308, supports, fn:digestion) |
| purpose, C | "may reduce the risk of heart disease" | C `heart disease` | (DSI003308, is_effective_for {effect: reduce_risk}, DIS000008) |
| purpose, P | "relieve women from menopausal symptoms such as hot flashes" | P `women`, C `menopausal symptoms`, C `hot flashes` | (DSI001362, is_effective_for {population: women}, dis:C0600142 hot flashes); menopausal symptoms has no node, so no edge |
| risk, adverse, C | "consuming this product without enough liquid may cause choking" | C `choking` | (DSI003308, has_adverse_reaction, SS000335) |
| risk, adverse, C + P | "Helixia Cough may cause nausea, vomiting, diarrhoea and/or abdominal and epigastric pain in some children." | C `nausea`, C `vomiting`, C `diarrhoea`, C `abdominal and epigastric pain`, P `children` | one edge per C, such as (s, has_adverse_reaction {population: children}, nausea) |
| risk, adverse, C + S | "l tyrosine may cause a severe increase in blood pressure in people taking maois" | C `increase in blood pressure`, S `maois` | (s, has_adverse_reaction, increase in blood pressure), and a caution on s: `substance:` MAOIs (Q-J) |
| risk, neither | "if a mother s calcium level drops her body can pull calcium from her bones resulting in loss of bone density" | F `calcium level`, C `loss of bone density` | nothing: too little calcium causes it, not the product, and nobody is warned |
| risk, caution, C | "do not consume this product if you have difficulty in swallowing" | C `difficulty in swallowing` | caution on DSI003308: `condition:difficulty-swallowing` |
| risk, caution, P / S / C | "if you are pregnant nursing have any health condition or taking any medication consult your health professional …" | P `pregnant`, P `nursing`, C `health condition`, S `medication` | cautions on DSP108636: `population:pregnancy`, `population:lactation`, `condition:any-medical-condition`, `substance:any-medication` |

The claims are from DSLD 247027 (Psyllium husk), DSLD 232283 (fish oil, product-level), the
pilot (DSLD 82306), and the distinct texts T258748 (NHP), T133338 and T81981 (DSLD) of
`data/claim_targets/texts.csv`. For these last three the spans were marked by hand to show the
rule, and `s` is left open. Purpose or risk comes from the extraction. What a risk claim says is
the kind step, not the NER. Any path not drawn gives nothing and is counted: a claim with no
target, an F in a risk claim, an S in a purpose claim, a mention below its threshold, or a span
with no node.

### Every combination of targets

`x` is the claim's subject. `{P}` is the `population` property on the edge. A caution is metadata
on `x`, not a triplet.

| spans | purpose | risk: adverse | risk: caution |
|---|---|---|---|
| C | (x, is_effective_for, C) | (x, has_adverse_reaction, C) | `condition:C` |
| F | (x, supports, F) | nothing | nothing |
| P | nothing | nothing | `population:P` |
| S | nothing | caution `substance:S` | `substance:S` |
| C + P | (x, is_effective_for {P}, C) | (x, has_adverse_reaction {P}, C) | `condition:C`, `population:P` |
| F + P | (x, supports {P}, F) | nothing | `population:P` |
| C + F | (x, is_effective_for, C), (x, supports, F) | (x, has_adverse_reaction, C) | `condition:C` |
| C + S | (x, is_effective_for, C) | (x, has_adverse_reaction, C), caution `substance:S` | `condition:C`, `substance:S` |
| F + S | (x, supports, F) | caution `substance:S` | `substance:S` |
| P + S | nothing | caution `substance:S` | `population:P`, `substance:S` |
| C + F + P | (x, is_effective_for {P}, C), (x, supports {P}, F) | (x, has_adverse_reaction {P}, C) | `condition:C`, `population:P` |
| C + F + S | as C + F | as C + S | `condition:C`, `substance:S` |
| C + P + S | as C + P | (x, has_adverse_reaction {P}, C), caution `substance:S` | `condition:C`, `population:P`, `substance:S` |
| F + P + S | as F + P | caution `substance:S` | `population:P`, `substance:S` |
| C + F + P + S | as C + F + P | as C + P + S | `condition:C`, `population:P`, `substance:S` |

The rules behind the table:

1. **Each C and F gives its own edge**, and each caution target its own `cautions` item. All of
   them carry the claim's `claim_id`.
2. **A population qualifies the claim, not the subject.** On an effect or an adverse reaction it
   is a property of the edge. Only a caution, which has no edge, puts it on `x`. When edges merge,
   it stays with the claim that said it (spec 0016, part 3).
3. **A risk claim can say neither.** Background and deficiency statements give nothing, whatever
   spans they hold. Only the claim text is kept.
4. **The kind belongs to the mention, not to the whole claim.** In "may cause nausea; do not use
   if you have asthma" (made up), nausea is adverse and asthma is a caution. Each span then
   follows its own column.

Three combinations lose meaning: see Q-J, Q-K and Q-L.

The object of a triplet is the node the span names: an existing iDISK node, or a new one. A
caution's value is spec 0013's controlled term for the span ("nursing mothers" →
`population:lactation`), or an iDISK id when one fits. How a span finds its node is in
spec [0016](0016-deduplication.md#2-target-nodes).

The two other edge types come from elsewhere. `has_ingredient` comes from the label's
ingredient rows. `interacts_with` (to a drug, `D`) gets no delta edges: a drug the NER finds
(S) goes into a caution.

The triplets go to `data/kg/<graph>/edges.jsonl`, the cautions to `nodes.jsonl`, and
`rebuild_neo4j` loads them beside iDISK (spec 0013).

### Deduplication

The same claim repeats across labels. Here it is deduplicated once, before the NER, so that each
distinct text is read once. Merging into one node per concept and one edge per triplet comes after
the NER, in spec [0016](0016-deduplication.md).

**One run per distinct text.** The NER reads only a text and its source, so
the same text always gives the same mentions. It runs once per distinct `(source, text)`, and
the mentions are joined back to every claim with that text. The key is the text exactly as given,
so that span offsets stay valid in every claim that shares it. On the DSLD run, 821,764 claims
(466,630 purpose, 355,134 risk) have 192,668 distinct texts (149,558 and 43,110), 4.3× fewer.
Lowercasing and collapsing spaces would merge only 114 more. The DSLD extraction has already
cleaned the texts.

Attribution (spec 0009) and ingredient nodes (spec 0016, part 1) cannot be deduplicated this way.
Which ingredient a claim is about depends on its label, not only on its text. So they run on every
claim.

## Objective

**Find every target, typed, with exact spans; precision first.** A wrong span becomes a wrong
node in the graph, while a missed one only goes to the LLM step. So the measure is:

- **Exact-span precision and recall per type**, on the reviewed test set. Overlap scores are
  reported alongside, but they are not the measure.
- **Per type, the lowest threshold where exact precision reaches the bar.** Below that
  threshold a mention is kept but marked unconfident (for the LLM step).
- **The figure of merit is recall at the bar.** The fine-tuned model is adopted for a type when
  its recall at the bar is higher than zero-shot GLiNER's. Zero-shot does not reach a 0.9 bar
  on F or P at all, so there its recall counts as 0.
- **The bar is 0.95** *(proposed, Q-A)*.

## What was done instead

The plan below was not followed: Claude labelled the texts, so phases 1 and 2 (Qwen as the labeller)
were not needed. Details and scores are in the
[report](../../reports/2026-12-21-claim-target-ner.md).

| | plan | done |
|---|---|---|
| test set | 300 texts, all reviewed by the user | 600 fresh random texts labelled by Claude before any model ran on them (round 4). On an earlier test set the user reviewed 28 of 105 differences; the rules from that apply here |
| training set | 2,000 texts labelled by Qwen | 4,999 texts labelled by Claude |
| result | exact precision 0.95 per type | precision: C 0.97, **F 0.93**, P 0.99, S 0.99; recall: C 0.96, F 0.89, P 0.93, S 0.95 |

These precisions are at one threshold for all types, chosen for F1 on the validation set, and are
agreement with Claude's labels. Function misses the 0.95 bar. The user accepted this in place of phases 0 to 4 on 2026-12-27.

**Built** (only what running the model needs):

| file | holds |
|---|---|
| `configs/gliner.toml` | the checkpoint and the threshold per type (0.85 for all) |
| `engine/repositories/prompts/claim_targets/gliner_labels.toml` | the label wording, read by `load_gliner_labels` |
| `engine/models/gliner_model.py` | `GlinerModel`: `ready`, `predict`, `close`, `RawSpan` |
| `engine/controllers/gliner_controller.py` | `GlinerController.run` |
| `engine/services/claim_targets/` | `find_targets`, `TargetText`, `TargetMention` |
| `docs/spec-0015-full-run.py` | the full run: writes `mentions.jsonl` into `data/claim_targets/runs/<date>/` |
| `docs/spec-0015-review.py`, `web/target_review/` | Claude's review of 4,000 random texts of the run, and the page where the user checks 200 of them |

Training stays in `docs/ner-3000-round4.py`. The Qwen labeller, the drawing and scoring services, `fine_tune` and the
two repository folders below were not built.

## Plan

Each phase ends in a number, and the next phase starts only once its gate is met.

**Phase 0: the test set.**
- Claude revises the 200 reference texts to the span rules, and adds 100 more risk texts from
  a new draw *(proposed, Q-B)*. P and S live in risk texts, and 50 and 59 mentions are too few
  to measure 0.95.
- The user reviews them as a markdown sheet, one text per line, the way spec 0009's checks
  were reviewed.
- The set is saved as `data/claim_targets/test.jsonl`, and zero-shot GLiNER is re-scored on it.
  That is the baseline.
- Gate: the user has reviewed the set.

**Phase 1: Qwen as the labeller.**
- Qwen labels the test texts with the span rules as its prompt, in a line format
  (`F | joint health`), with no grammar. On the extraction (2026-09-15), a GBNF grammar cost
  4.2× decode speed, and a line format with a copy rule was 8.1× faster and fully verbatim.
- Qwen is scored like the NER, and its speed per text is recorded.
- Gate: per type, Qwen's exact F1 beats zero-shot GLiNER's. Otherwise silver data would teach
  GLiNER Qwen's errors, and the spec comes back for review.
- If Qwen alone meets the bar and could run all ~314,700 texts in reasonable time, that is
  reported. Whether Qwen should be the NER is then the user's decision.

**Phase 2: the silver training set.**
- Draw 2,000 distinct texts with the test set's mix (700 DSLD purpose, 400 DSLD risk, 300 NHP
  purpose, 300 NHP risk, 300 EU), English only.
- No text may match a test text after normalising: lowercase, letters and digits only.
- Qwen labels them. Answers that still fail their check after the controller's retries are
  dropped, and the number dropped is reported.
- The user spot-checks 50 texts.
- Gate: the spot-check's exact precision per type is at least zero-shot's.

**Phase 3: fine-tune.**
- Base: GLiNER-BioMed large, the probe's checkpoint (`~/ner-probe/models/gliner-biomed-large`,
  since deleted to free quota). Re-download it, and record its Hub id in `configs/gliner.toml`.
- Four labels, one per type. Their wording is in the prompt folder.
- Split the silver set 90/10 by text into train and dev. Stop early on dev exact F1. The test
  set is never seen in training.
- Before it starts, no other process may hold the GPU.

**Phase 4: score.**
- Fine-tuned and zero-shot are scored on the test set: exact and overlap, per type, at
  thresholds 0.3 to 0.95.
- Report each type's threshold at the bar and its recall there, and the errors left, grouped
  as in [Why](#why).
- Adopted per type as [Objective](#objective) says.

The notebook runs the phases. The user runs the GPU steps and the Qwen labelling. Claude writes
and revises the reference in conversation (no API key).

## Code

Layers as ADR 0002. All functions below are proposed; none exists.

**`repositories/claim_targets/`**: the test and silver sets.

- `paths.py`: `ROOT` (`data/claim_targets/`), `set_path(name)`, `manifest_path(name)`.
- `schema.py`:
  - `Source` and `TargetType` (`"C" | "F" | "P" | "S"`), as Literals.
  - `Mention(type, start, end, text)`.
  - `TargetText(id, source, text, kinds, mentions, ignored)`. `kinds` is the reference's claim
    kinds, kept for the kind step. `ignored` holds the ignored regions as `(start, end)`.
- `loader.read_set(name) -> list[TargetText]`.
- `store.write_set(name, texts, manifest)`: written whole. The manifest has the seed, the
  sources' versions and who labelled it (`claude-reviewed`, `qwen`).

**`repositories/eu_register/`**: `paths.py`, `schema.py` (`EuClaim`), `loader.read_claims()`.
No store: the register is downloaded.

**`repositories/prompts/claim_targets/`**:

- `prompt.md`: the types and span rules above.
- `checks.py`: one line per mention, `<type> | <span>`. The type is one of the four, and the
  span is found in the text. S is allowed only on risk sources, and an empty answer
  (`none`) is allowed.
- `parse.py`: lines to mentions, located in the text.
- `gliner_labels.toml`: the label wording per type that GLiNER is trained and run with.

**`models/gliner_model.py`**: `GlinerModel`.

- Loads a checkpoint on the GPU. It holds the GPU, so it is one instance.
- `predict(texts, labels, threshold)` returns raw spans `(label, start, end, score)`.
- `fine_tune(train, dev, out_dir, params, on_step)` takes GLiNER's own example format and
  writes the checkpoint.
- `close()`.
- Knows nothing of types or sources.

**`controllers/gliner_controller.py`**: `GlinerController`.

- Creates the model from `configs/gliner.toml`.
- `run(texts, on_progress)` batches and relays progress.
- `fine_tune(train, dev, on_progress)` turns `TargetText` into GLiNER examples.
- No checks or parser, as for the embedding controller.

**`services/claim_targets/`**:

- `draw.py`: `draw_texts(pools, sizes, exclude, seed) -> list[TargetText]`, with no mentions.
  The notebook reads the pools through the loaders.
- `silver.py`: `label_texts(texts, model="qwen") -> list[TargetText]`. It takes the controller
  as a choice, the way `run_judge` does.
- `metrics.py`: `score(reference, predicted, thresholds) -> list[TypeScore]`, exact and
  overlap, with ignored regions skipped and S scored on risk sources only. Also
  `threshold_at(scores, bar) -> dict[TargetType, float | None]`.
- `targets.py`: `find_targets(texts, controller, thresholds) -> list[list[TargetMention]]`. It
  maps labels to types, drops S outside risk sources, and marks each mention
  `confident` by its type's threshold. The caller passes distinct `(source, text)` and joins
  the mentions back to its claims ([Deduplication](#deduplication)). It ends with `apply_target_rules`.
  `apply_target_rules(texts, mentions) -> list[list[TargetMention]]`: the [wording rules](#wording-rules). It needs no
  model, so it also runs on saved mentions, and running it twice changes nothing more.
- `schema.py`: `TargetMention` (a `Mention` with `score`, `confident` and `rule`: the wording rule that made it, or `None`) and `TypeScore`.

## Acceptance

1. The test set holds the reviewed texts, and every span follows the span rules. A check in
   the tests finds each span verbatim in its text.
2. `score` reproduces the exact-span numbers in [Why](#why) for zero-shot GLiNER on the
   unrevised 200 texts (`~/ner-probe/preds/gliner_biomed_v2.jsonl`): F1 C 0.84, F 0.58, P 0.59,
   S 0.67 at 0.5.
3. Phase 1's report gives Qwen's exact precision, recall and F1 per type on the test set, and
   its seconds per text.
4. No silver text matches a test text after normalising.
5. Phase 4's report gives, per type, the threshold at the bar and the recall there, for the
   fine-tuned and the zero-shot model, from one run on a GPU nothing else holds.
6. `find_targets` returns every mention down to the lowest threshold scored, in the input order,
   with `confident` set by the type's threshold. It saves nothing.

## Open questions

- **Q-A: The bar.** Proposed: 0.95 exact precision per type, close to spec 0014's 98% for
  attribution, and below it because a span still passes through linking (spec 0016). At about 130
  predictions, a measured 0.95 is uncertain by about ±4 points.
- **Q-B: Grow the test set.** Proposed: yes, by 100 risk texts, for P and S.
- **Q-C: Span rule 1, split coordinations.** It changes about a dozen reference spans
  ("heart liver kidney or thyroid disease", "mental and cognitive function", "ear, nose and
  throat infections", "reproductive and urinary systems"). The other choice is one span per
  coordination, split later by linking.
- **Q-D: Non-English claims.** Proposed: left out of training, and reported apart (in the probe:
  9 F mentions in 3 texts, in French, Spanish and Swedish). A multilingual base
  model is a later question.
- **Q-E to Q-I** (the UMLS licence, ties, linking precision, where the lookup lives, one edge row
  per triplet) moved to spec [0016](0016-deduplication.md#open-questions) on 2026-12-10, with the
  same letters.
- **Q-J: An adverse reaction that needs a second substance.** "l tyrosine may cause a severe
  increase in blood pressure in people taking maois" gives an edge that reads as if tyrosine alone
  causes it. **Proposed:** also put the substance on the edge, as a new property `with_substance`
  (a change to spec 0013).
- **Q-K: A population that belongs to only one of several targets.** In "may cause nausea, and
  drowsiness in children" (made up), the NER does not say which effect `children` qualifies.
  **Proposed:** put it on every edge of the claim, and count the claims with a P and two or more
  C or F before writing a finer rule.
- **Q-L: A caution for a combined group.** "Children with asthma should not use" (made up) becomes
  two cautions, `population:` children and `condition:` asthma, so each reads wider than the label.
  **Proposed:** keep both. They share a `claim_id` and the text, which shows they belong together.
