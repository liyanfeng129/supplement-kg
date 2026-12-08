# Claim target NER: GLiNER-BioMed, fine-tuned on the graph's four target types

- **Status:** proposed 2026-12-07, for review. Nothing built. The model choice rests on the NER
  probe of 2026-12-06 (`~/ner-probe/`, outside the repo; summarised in [Why](#why)).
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
- **The claim's kind** (effect, adverse, caution, none). Together with the target's type it
  decides the relation (spec 0013), but it is a separate step with its own spec (see [Why](#why)).
- **Linking a span to a node:** to an iDISK `Dis`/`SS` id, or a new `Function` id.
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

### Span rules

The probe's reference does not follow these rules everywhere. Phase 0 revises it.

1. **One span per target in a coordination.** "Cardiovascular and joint health" gives
   "cardiovascular" (F) and "joint health" (F). "Heart, liver, kidney or thyroid disease" gives
   "heart", "liver", "kidney" (each C) and "thyroid disease" (C). The type carries the shared
   head word: "heart" typed C means heart disease. Linking restores the full name.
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

These rules are also the prompt for the silver labeller (phase 2), so humans and Qwen label
with one text.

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
  `confident` by its type's threshold.
- `schema.py`: `TargetMention` (a `Mention` with `score` and `confident`) and `TypeScore`.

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
  attribution, and below it because a span still passes through linking. At about 130
  predictions, a measured 0.95 is uncertain by about ±4 points.
- **Q-B: Grow the test set.** Proposed: yes, by 100 risk texts, for P and S.
- **Q-C: Span rule 1, split coordinations.** It changes about a dozen reference spans
  ("heart liver kidney or thyroid disease", "mental and cognitive function", "ear, nose and
  throat infections", "reproductive and urinary systems"). The other choice is one span per
  coordination, split later by linking.
- **Q-D: Non-English claims.** Proposed: left out of training, and reported apart (in the probe:
  9 F mentions in 3 texts, in French, Spanish and Swedish). A multilingual base
  model is a later question.
