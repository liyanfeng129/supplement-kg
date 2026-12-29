# Claim target NER: fine-tuning GLiNER on 3,000 labelled texts

- **Date:** 2026-12-21; rounds 2 to 4 added 2026-12-27
- **Task:** find what each claim is about, and type it: condition, function, population or substance
  (spec [0015](../specs/0015-claims-to-triplets/0015-claim-target-ner.md))
- **Data:** 3,000 texts drawn from the unified claims table of DSLD, NHP and the EU register
  (spec [0018](../specs/0015-claims-to-triplets/0018-merged-claims-table.md))
- **Model:** GLiNER-BioMed large, fine-tuned
- **Labelled by:** Claude. The user reviewed 28 of the 105 test texts where round 2's model and the labels differed;
  round 3 corrects the labels from that. Every score is still agreement with Claude's labels, not accuracy against an
  expert.
- **Reproduce:** [notebook 22](../../notebooks/22_ner_3000.ipynb); intervals, the real-mix scores and the function
  errors come from `docs/ner-3000-report.py`

## Where it stands (2026-12-27)

- **Best model: round 4** (`data/claim_targets/ner3000/round4/model`): 4,999 training texts.
- **F1 0.94 on 600 fresh texts** (precision 0.96, recall 0.93); round 3's model scores 0.92 on the same texts. See
  [Round 4](#round-4-5000-training-texts).
- **The added training texts helped:** +0.020 F1, 95% interval +0.012 to +0.031.
- **Functions are still the weak type:** precision 0.93, below the 0.95 bar. The other three types are above it.

The sections up to [Limits](#limits) describe round 1 as it was written on 2026-12-21.

## Round 1 in short

- **Fine-tuning works.** On 600 test texts, exact-match F1 rises from 0.65 to **0.94**. Training takes 4 minutes.
- **Functions are the weak type** (F1 0.89), above all when the wording is new: recall is 0.80 there, against 0.96 on
  wording seen in training.
- **Condition and substance reach spec 0015's bar** of 0.95 precision on the test set. Population just misses it (0.92),
  and function does not reach it.
- **Next:** settle how long a function span is, have a person review the test set, then label more unusual function
  texts. After that, claim kind matters more to the graph than a better NER.

## What was done

**The sample.** Fixed numbers per source, so that DSLD does not drown the others. A text sharing 80% or more of its
words with one already drawn was skipped, because near-copies in both train and test would inflate the scores.

| | texts | condition | function | population | substance |
|---|---:|---:|---:|---:|---:|
| DSLD purpose | 900 | 130 | 1,009 | 35 | – |
| DSLD risk | 600 | 563 | 23 | 385 | 402 |
| NHP purpose | 600 | 621 | 462 | 26 | – |
| NHP risk | 600 | 1,203 | 13 | 155 | 438 |
| EU | 300 | 49 | 308 | 19 | – |
| **all** | **3,000** | **2,566** | **1,815** | **620** | **840** |

579 texts have no target. They are kept, so that the model learns to return nothing. Substances count only in risk
texts.

**The labels** follow spec 0015's span rules. Two differences from the spec: nothing is marked "ignored", so tagging an
antioxidant or an allergen counts as an error; and the few French and Italian texts are labelled too.

**The split** is 2,100 train, 300 validation and 600 test, with the same share of each group. Validation picked the epoch
and the score threshold (0.8).

**Training** ran for 6 epochs, with all four types asked of every text. Validation F1 was 0.90 after epoch 1 and between
0.93 and 0.94 from epoch 2 on.

## Results

A prediction is right only if its type, start and end all match. Test set, 600 texts:

| type | TP | FP | FN | precision | recall | F1 | 95% interval | F1 untrained |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| condition | 485 | 16 | 20 | 0.97 | 0.96 | 0.96 | 0.95–0.98 | 0.78 |
| function | 324 | 37 | 40 | 0.90 | 0.89 | 0.89 | 0.86–0.92 | 0.47 |
| population | 111 | 7 | 8 | 0.94 | 0.93 | 0.94 | 0.88–0.98 | 0.51 |
| substance | 175 | 2 | 0 | 0.99 | 1.00 | 0.99 | 0.99–1.00 | 0.73 |
| **all** | **1,095** | **62** | **68** | **0.95** | **0.94** | **0.94** | 0.93–0.96 | **0.65** |

- If a wrong boundary is accepted, F1 is 0.97 (untrained: 0.76).
- "Untrained" is the same model with the probe's 11 labels and its own threshold from validation. It has never seen our
  definitions, so part of the gain is learning them, not reading better.
- The intervals cover the choice of test texts only. They say nothing about whether the labels are right, or how much a
  second training run would differ.

**By source,** purpose texts are harder than risk texts:

| | texts | F1 | F1 untrained |
|---|---:|---:|---:|
| DSLD purpose | 180 | 0.90 | 0.50 |
| NHP purpose | 120 | 0.90 | 0.61 |
| EU | 60 | 0.90 | 0.59 |
| DSLD risk | 120 | 0.97 | 0.66 |
| NHP risk | 120 | 0.99 | 0.76 |

**The fixed numbers per source hardly matter.** Reweighted to the real source mix, F1 is 0.94 over all distinct texts and
0.95 over all claims. This does not undo the removal of near-copies.

### Is it only repeating what it saw?

Partly, for functions. Recall on test mentions, by whether the same wording and type occurs in train:

| type | seen in train | recall | new | recall |
|---|---:|---:|---:|---:|
| condition | 340 | 0.99 | 165 | 0.91 |
| function | 210 | 0.96 | 154 | **0.80** |
| population | 99 | 0.95 | 20 | 0.85 |
| substance | 122 | 1.00 | 53 | 1.00 |

And by how many words a test text shares with its closest training text:

| words shared | texts | F1 | F1 untrained |
|---|---:|---:|---:|
| under 30% | 197 | **0.86** | 0.56 |
| 30–50% | 223 | 0.95 | 0.63 |
| 50–80% | 180 | 0.99 | 0.71 |

The untrained model also does worse on the first row, so those texts are harder in themselves, not only less familiar.

### Against the 0.95 precision bar

The threshold is the lowest one that reaches 0.95 precision on validation:

| type | test precision | test recall |
|---|---:|---:|
| condition | 0.955 | 0.97 |
| population | 0.92 | 0.95 |
| substance | 0.99 | 0.98 |
| function | not reached at any threshold | |

## What is still wrong

47 of the 600 test texts have a function error. Claude read all of them:

| what happens | texts | example |
|---|---:|---|
| The span is too long, too short, or split differently | 14 | "creation of new cells and connective tissue": labelled as one span, returned as two |
| A labelled function is not found | 13 | "providing the correct distribution to your **bones**" |
| Something unlabelled is returned | 10 | "enhances **uptake and utilization of creatine monohydrate**" |
| Words run together in the source | 4 | "growth anddevelopment" |
| Wrong type | 4 | "**belly fat** be gone": returned as a condition |
| Several of these | 2 | |

**Some of these are label errors, not model errors.** In at least three of the ten "unlabelled" cases the model is
arguably right, because the same thing is labelled elsewhere: "absorption", "tissues" and uptake.

**The labels also disagree with each other.** Examples:

| labelled one way | and another |
|---|---|
| "eliminates natural toxins" is a function | "destroy harmful toxins" is not |
| "burn calories" keeps its verb | "burn stored body fat" gives only "body fat" |
| "joint and skin lubrication" is two spans | "muscular contraction and relaxation" is one |

## Suggestions, in order

**1. Settle how long a function span is.** This is the largest group of errors, and spec 0015's rules 1, 2 and 4 pull in
different directions here. Three questions need one answer each:

| question | example | proposed |
|---|---|---|
| Two heads, or two complements, joined by "and" | "muscular contraction and relaxation" | Split when each part names a function on its own. Keep "absorption of calcium and phosphorus" whole |
| A verb that is the process itself | "burn body fat", "eliminate toxins" | Keep the verb when the noun alone is not something the body does or has ("eliminate toxins"). Drop it otherwise ("body fat") |
| An adjective in front | "lean strong muscle", "thermogenic fat oxidation" | Keep it when it changes which function is meant; drop it when it only praises |

Then relabel the texts this touches and train again. An earlier suggestion put the verb question first. The errors show it
matters less: only about 4 of the 47 texts turn on a verb.

**2. Review the 600 test texts.** The same reader labelled train and test, so a systematic mistake counts as right in
both. Start with the 180 DSLD purpose texts. Do this after step 1, so that it is done only once. Until then the scores
should not be quoted as accuracy.

**3. Label about 500 more purpose texts, chosen rather than drawn at random.** Run the model over all 290,013 texts and
take purpose texts where it is unsure, or that share few words with training. The gap between 0.96 and 0.80 recall is
the reason. Keep the test set as it is, so the gain can be measured.

**4. Separate words that run together before the NER.** "adultsHelps" cannot be tagged correctly, because the model works
on whole words. It is a small fix: 4 of the 47 texts, all NHP. In the full table at least 578 NHP texts (0.6%) have it,
mostly several claims pasted together ("connective tissueHelps in wound healing"), so splitting there also gives cleaner
claims.

**5. Then stop, and write the spec for claim kind.** Whether a risk text describes an adverse reaction or a caution decides
its relation in the graph, and that step has no spec. No DSLD or NHP risk claim can become an edge without it. Function
mentions the model is unsure of can go to the LLM step, as spec 0015 plans.

**Not worth doing now:** more epochs (validation F1 is flat from epoch 2), or more risk texts (F1 is already 0.97 or more).

## Limits

- One labeller, no review, and one training run.
- Population rests on 119 test mentions, only 20 of them with new wording.
- French and Italian are too rare in the sample to score separately.
- The model has not been run on the full table, so nothing is known yet about its output there.

## Round 2: more training texts

2026-12-22, `docs/ner-3000-round2.py`. A fresh test set of 600 texts, and three training sets, each trained with two
seeds. Exact match, mean of the seeds, on the labels as they were then:

| training set | texts | precision | recall | F1 | F1, functions |
|---|---:|---:|---:|---:|---:|
| A: round 1's | 2,100 | 0.915 | 0.908 | 0.912 | 0.887 |
| B: A + round 1's test set (a random draw) | 2,700 | 0.903 | 0.915 | 0.909 | 0.876 |
| C: B + texts similar to round 1's errors | 3,108 | 0.934 | 0.915 | **0.925** | **0.906** |

- **600 more random texts changed nothing measurable** (F1 -0.003, 95% interval -0.011 to +0.005).
- **408 texts similar to the errors helped a little** (+0.016 over B, 0.008 to 0.024).
- **On the 22 test texts that match an error pattern,** F1 rose from 0.77 to 0.84. That is few texts.
- **Not solved:** functions worded unlike anything in training. Recall 0.82 with A, 0.83 with C.
- Round 1's 0.94 was on an easier test set: the same training set scores 0.91 on this one.

C has both more texts and chosen texts, so the design cannot fully separate the two. B against A suggests that number
alone does little.

## Round 3: corrected labels

2026-12-27, `docs/ner-3000-round3.py`, rules in [ner-3000-label-rules.md](../ner-3000-label-rules.md). The user's verdicts
and notes became rules, applied to all 4,008 labelled texts. 112 texts changed: 68 training, 6 validation, 38 test. Then
set C was trained again on the corrected labels, with the same settings and seeds.

**What the rise is made of:**

| model | test labels | precision | recall | F1 |
|---|---|---:|---:|---:|
| round 2 | old | 0.934 | 0.915 | 0.925 |
| round 2 | corrected | 0.958 | 0.944 | 0.951 |
| round 3 | corrected | 0.977 | 0.936 | **0.956** |

- **Cleaner test labels: +0.026.** The same model, scored more fairly. Part of this is the scoring itself: five texts the
  user was unsure about are left out, seven accept a second answer, and detoxification and antioxidant targets count
  neither way.
- **Retraining: +0.005** (95% interval -0.002 to +0.012), so not shown overall.
- On the old labels, round 3 scores 0.921 against round 2's 0.925, as expected from a model taught other rules.

**By type** (round 3, 595 texts, mean of two seeds):

| type | TP | FP | FN | precision | recall | F1 | F1 round 2 |
|---|---:|---:|---:|---:|---:|---:|---:|
| condition | 540.0 | 9.5 | 41.0 | 0.983 | 0.929 | 0.955 | 0.954 |
| function | 319.0 | 10.0 | 20.0 | 0.970 | 0.941 | 0.955 | 0.943 |
| population | 104.0 | 2.5 | 2.0 | 0.977 | 0.981 | 0.979 | 0.972 |
| substance | 164.5 | 4.0 | 14.5 | 0.976 | 0.919 | 0.947 | 0.946 |
| **all** | **1,127.5** | **26.0** | **77.5** | **0.977** | **0.936** | **0.956** | 0.951 |

**By source:**

| source | texts | precision | recall | F1 | F1 round 2 | difference, 95% interval |
|---|---:|---:|---:|---:|---:|---|
| DSLD | 295 | 0.975 | 0.923 | 0.948 | 0.951 | -0.003 (-0.012 to +0.005) |
| NHP | 240 | 0.980 | 0.953 | 0.966 | 0.954 | +0.012 (+0.002 to +0.025) |
| EU | 60 | 0.979 | 0.899 | 0.937 | 0.935 | +0.002 (-0.026 to +0.039) |

- **NHP functions gained most:** F1 0.877 to 0.954, precision 0.82 to 0.96. The model no longer returns the organs of
  traditional medicine claims.
- **EU conditions stay weak:** recall 0.66, on only 16 labelled mentions.
- **What is left is mostly missed targets:** 77.5 missed against 26 wrong per run. Examples: "parkinson s disease" in a
  long list, "microflora", words run together ("NicotineSteroidsKnown").

**Limits of round 3**

- The same labeller corrected the labels. The rules were applied everywhere and all 600 test texts were read again, but
  corrections still fall mostly on texts where the model disagreed, which favours the model.
- A few of the corrected spans follow answers round 2's model gave, so round 2's score on the corrected labels may be
  slightly high.
- Quoting this as accuracy needs a second person to check a random sample, including texts where label and model agree.
- The model has not been run on the full table yet.

## Round 4: 5,000 training texts

2026-12-27, `docs/ner-3000-round4.py`. Two changes: more training texts, and a new test set.

- **Training: 3,108 to 4,999 texts.** 414 texts that look like round 3's errors (46 search patterns over the whole claims
  table), 500 where round 3's model was unsure, 382 random, and round 3's 595 scored test texts.
- **Test: 600 new random texts**, drawn first and labelled before any model was run on them. No training text shares 80% or
  more of its words with one. The old test set had been used to find errors, so it could no longer give a fair score.
- Same settings and validation set as round 3, two seeds each. Detoxification and antioxidant targets count neither way.

| type | targets | precision | recall | F1 | F1 round 3 | difference, 95% interval |
|---|---:|---:|---:|---:|---:|---|
| condition | 531 | 0.966 | 0.956 | 0.961 | 0.945 | +0.016 (+0.007 to +0.027) |
| function | 414 | 0.931 | 0.885 | 0.908 | 0.889 | +0.018 (+0.002 to +0.036) |
| population | 123 | 0.987 | 0.931 | 0.958 | 0.943 | +0.015 (+0.000 to +0.032) |
| substance | 138 | 0.985 | 0.946 | 0.965 | 0.916 | +0.049 (+0.010 to +0.097) |
| **all** | **1,206** | **0.958** | **0.928** | **0.943** | 0.922 | **+0.020 (+0.012 to +0.031)** |

| source | targets | precision | recall | F1 | F1 round 3 | difference, 95% interval |
|---|---:|---:|---:|---:|---:|---|
| DSLD | 493 | 0.945 | 0.915 | 0.929 | 0.919 | +0.011 (-0.002 to +0.028) |
| NHP | 560 | 0.973 | 0.946 | 0.960 | 0.933 | +0.027 (+0.015 to +0.041) |
| EU | 153 | 0.948 | 0.902 | 0.925 | 0.896 | +0.029 (+0.002 to +0.061) |

- **Per run, missed targets fell from 121 to 87 and wrong ones from 61.5 to 48.5**, out of 1,206.
- **These scores cannot be compared with round 3's 0.956.** That test set had been corrected after seeing model answers;
  round 3's model scores 0.922 on the new one.
- **DSLD functions did not improve** (F1 0.906 to 0.905).
- **No threshold brings functions to the 0.95 bar** (0.94 at best, with recall down to 0.82). If a function that only
  overlaps the labelled one also counts as right, their precision is about 0.97 at the thresholds used.
- **Many remaining differences are about where the span ends**, not what the claim is about: "deep sleep" or "sleep",
  "hair and nails" as one target or two.
- **Really missed:** words run together ("functionHelps"), rare wording ("alkalize", "mind muscle connection"), a few
  French texts.

**Limits of round 4**

- Claude labelled the new training and test texts in the same period. Part of the gain may be the model learning that
  labelling style more closely.
- No person has checked the 1,896 new texts, so this is agreement with Claude's labels, not accuracy.
- The gain is for all added texts together; targeted and random texts were not tested apart.

## Full run and Claude's review of 4,000 texts

2026-12-27, `docs/spec-0015-full-run.py` and `docs/spec-0015-review.py`; files in `data/claim_targets/runs/2026-12-27/`.

**Full run.** Round 4's model, threshold 0.85, on the claims table rebuilt after spec 0019's cleaning: 275,227 distinct
texts (1,202,897 claims) in 10.9 minutes. It found 517,800 targets: 203,925 conditions, 194,103 functions, 69,001
substances, 50,771 populations. 48,706 texts have no target. Before the run, the engine code gave the same marks as round
4's saved predictions on all 600 test texts.

**Review.** 4,000 texts drawn at random from those never labelled before. Claude read each one with the model's marks
shown, and changed 242 of them (6%): 36 marks removed (9 of them only moved), 255 targets added.

| | kept | removed | added | precision against the review | recall against the review | precision / recall on round 4's test |
|---|---:|---:|---:|---:|---:|---|
| condition | 2,945 | 7 | 87 | 0.998 | 0.971 | 0.966 / 0.956 |
| function | 2,819 | 22 | 151 | 0.992 | 0.949 | 0.931 / 0.885 |
| population | 709 | 0 | 12 | 1.000 | 0.983 | 0.987 / 0.931 |
| substance | 890 | 7 | 5 | 0.992 | 0.994 | 0.985 / 0.946 |
| **all** | **7,363** | **36** | **255** | **0.995** | **0.967** | **0.958 / 0.928** |

- **The review's figures are too high; quote round 4's test.** There the texts were labelled before any model ran. Here the
  marks were on screen, and a plausible mark is easily accepted, above all where a span could end in two places.
- **What the review is good for is the kind of error.** Most are missed targets: rare or loose wording ("excess water",
  "toxins", "anabolic environment"), generic ones ("serious adverse health effects", "side effects"), words run together.
  Wrong marks are few: organs of traditional medicine, two targets joined as one, a wrong type.
- DSLD purpose texts are weakest (recall 0.944); the 15 EU texts are too few to say anything.
- 200 of the 4,000, drawn at random, wait for the user in `web/target_review` (port 8772). Those answers will be the
  first check of this run by a person.
