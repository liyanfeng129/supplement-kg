# Extraction evaluation: results from the two LLM judges

- **Date:** 2026-11-04
- **Run evaluated:** `full214780-r4-2610131822-0` (Qwen's purpose and risk extraction, 214,780 labels)
- **Judges:** Claude (`claude-sonnet-5-5`) on 1,582 sampled labels, and Codex (`gpt-6.1-terra`) on 1,578
- **Human review:** not included. It's reported separately and doesn't change these numbers.

## In short

Each judge rated Qwen's extraction independently, so each rate has one number per judge. All rates are weighted to
the full run.

| | Claude, purpose | Codex, purpose | Claude, risk | Codex, risk |
|---|---|---|---|---|
| Precision: an extracted claim is right | 94.0% | 88.4% | 94.4% | 93.5% |
| Recall: a claim on the label was found | 86.3% | 81.0% | 93.1% | 94.6% |

- **Risk:** the two judges give nearly the same result.
- **Purpose:** the result depends on the judge, because Codex is stricter. These numbers can't show which judge is right.
- **Qwen's errors:** it almost never invents text. Its main error is extracting things that aren't claims.

## What the terms mean

| Term | Claims | Labels, for one kind |
|---|---|---|
| **True positive (TP)** | The judge says the claim is faithful and of its kind | Qwen extracted the kind, and the label states it |
| **False positive (FP)** | Any other extracted claim | Qwen extracted the kind, and the label doesn't state it |
| **False negative (FN)** | A quote the judge lists as missed | Qwen extracted nothing of the kind, and the label states it |
| **True negative (TN)** | Doesn't exist for claims | Qwen extracted nothing of the kind, and the label doesn't state it |

A label states a kind if it has a true positive or a false negative of that kind.

| Rate | Formula |
|---|---|
| Precision | TP / (TP + FP) |
| Recall | TP / (TP + FN) |
| False discovery rate | FP / (TP + FP) |
| False positive rate | FP / (FP + TN) |
| False negative rate | FN / (FN + TP) |

## What the numbers in brackets mean

In **94.0 (92.1–95.6)**, the rate is **94.0%**. The numbers in brackets are its **95% range**, also called a 95% interval or
error bar. It has nothing to do with the judges disagreeing: each judge's rate is still one number.

### Why we need the range

We evaluated a set of labels and found, say, that 80% are right. But that set is only a sample of all the labels. If we had
randomly picked a different set, we might have found 75% or 85%.

So 80% alone doesn't tell us how close it is to the true rate for all labels. The range shows that: it gives the values the
rate could plausibly have been with a different sample.

To measure this directly, we'd have to pick many new sets and evaluate each one, which is far too expensive. So we imitate
it, using only the set we already evaluated.

### How we calculate it

**We only ever draw from the evaluation set,** the labels the judges rated. The other labels in the run have no verdicts, so
they can't be used.

Say the evaluation set has 5 labels: A, B, C and D are right, and E is wrong. That's 4 of 5, so **80%**.

1. **Draw one label at random from the set and write it down.**
2. **Put it back, and draw again.** A label can come up twice, and another might not come up at all.
3. **Stop after 5 draws, because the set has 5 labels.** That's one round, and it acts like one new set we could have picked.
4. **Work out the rate for that round.** We already know each label's answer, so nothing has to be evaluated again, and a label
   drawn twice counts twice.
5. **Repeat for many rounds.** We use 2,000.

   | Round | Drawn | Right | Rate |
   |---|---|---|---|
   | 1 | A A C E E | 3 of 5 | 60% |
   | 2 | A B C C D | 5 of 5 | 100% |
   | 3 | B B D E A | 4 of 5 | 80% |
   | ... | ... | ... | ... |

6. **Sort all 2,000 rates and remove the lowest 2.5% and the highest 2.5%.** The lowest and highest values left are the two ends
   of the range.

If the rates stay close together across rounds, the range is narrow and we can be more confident. If they jump around, the
range is wide.

### Why we draw in rounds

Each round stands in for one sample, so it has to be the same size as the real set. The size decides how much the rate moves:

| Draws per round, at a rate of 80% | Rates you'd typically see (middle 95%) |
|---|---|
| 5 | about 40–100% |
| 300 | about 75–85% |
| 10,000 | about 79–81% |

- **One long run of draws, with no rounds,** would just settle at about 80% and never show the rate moving.
- **Rounds smaller than the real set** would make the rate look less certain than it is.
- **Rounds larger than the real set** would make it look more certain than it is, as if we had judged labels we never judged.

### On our real data

The steps are the same, with three differences:

| | Small example | Real calculation |
|---|---|---|
| Set | 5 labels | The evaluation set: 1,582 labels for Claude, 1,578 for Codex |
| Drawing | From all the labels | Separately within each of the 10 strata, each with its own round size (300 draws for `both`/`verbatim`) |
| Rate | Right labels / all labels | The weighted rate, counting all the claims on each drawn label |

For Claude's purpose precision, the evaluation set gives **94.0%**. After 2,000 rounds, the 50th and 1,950th sorted values are
92.1% and 95.6%, so we write **94.0 (92.1–95.6)**. In other words, about 94% is right, and with a different sample it could
plausibly have been anywhere from about 92% to 96%.

- **It isn't quite a plus or minus.** 94.0 (92.1–95.6) is −1.9 and +1.6. The two sides can differ, especially near 100%.
- **Why draw labels and not claims?** Claims on one label tend to be right or wrong together. Treating 4,190 claims as
  independent would pretend there's more evidence than there is, and the range would come out too narrow.
- **Why draw within each stratum?** That's how the evaluation set was sampled, with a fixed number from each stratum.
- **It's repeatable.** The random seed is fixed, so rerunning gives exactly the same ranges.

### How to use it

You can read the rate on its own. The range matters when comparing two numbers, and as a rough guide:

- **Ranges don't overlap:** the gap is unlikely to be sampling luck. On purpose precision, Claude has 94.0 (92.1–95.6) and Codex
  has 88.4 (85.8–90.9).
- **Ranges overlap heavily:** the gap could easily be chance. On risk precision, Claude has 94.4 (92.9–95.8) and Codex has
  93.5 (91.7–95.0).

## Results

Each cell gives the rate in %, with its 95% range in brackets.

### Claim level

Is each extracted claim right, and were claims missed?

| Rate | Claude, purpose | Codex, purpose | Claude, risk | Codex, risk |
|---|---|---|---|---|
| Precision | 94.0 (92.1–95.6) | 88.4 (85.8–90.9) | 94.4 (92.9–95.8) | 93.5 (91.7–95.0) |
| Recall | 86.3 (83.9–88.3) | 81.0 (78.3–83.5) | 93.1 (91.7–94.5) | 94.6 (93.2–95.9) |
| False discovery rate | 6.0 (4.4–7.9) | 11.6 (9.1–14.2) | 5.6 (4.2–7.1) | 6.5 (5.0–8.3) |
| False negative rate | 13.7 (11.7–16.1) | 19.0 (16.5–21.7) | 6.9 (5.5–8.3) | 5.4 (4.1–6.8) |
| Faithfulness | 99.6 (99.1–99.9) | 96.9 (95.4–98.3) | 99.8 (99.5–100) | 100 (99.9–100) |
| Kind accuracy | 94.0 (92.1–95.6) | 91.5 (89.1–93.6) | 94.4 (92.9–95.8) | 93.5 (91.7–95.0) |

Claims have no true negatives, so a false positive rate only exists at label level.

### Label level

Did Qwen find this kind on the label at all?

| Rate | Claude, purpose | Codex, purpose | Claude, risk | Codex, risk |
|---|---|---|---|---|
| Precision | 93.5 (91.3–95.6) | 90.6 (87.7–93.1) | 94.2 (92.0–96.3) | 94.3 (92.2–96.3) |
| Recall | 96.9 (95.4–98.2) | 96.4 (94.8–97.9) | 99.1 (98.5–99.6) | 99.6 (99.3–99.9) |
| False positive rate | 13.9 (9.9–17.8) | 19.2 (14.8–23.5) | 19.1 (13.2–24.8) | 18.7 (13.1–24.0) |
| False negative rate | 3.1 (1.8–4.6) | 3.6 (2.1–5.2) | 0.9 (0.4–1.5) | 0.4 (0.1–0.7) |

The false positive rate looks high next to precision because few labels are in its denominator: only about a third
of labels have no purpose and a quarter no risk, so a few wrong labels move it a lot.

### Raw counts

These are unweighted, so dividing them won't reproduce the weighted rates above.

| | Claude, purpose | Codex, purpose | Claude, risk | Codex, risk |
|---|---|---|---|---|
| **Claims** | | | | |
| TP | 3,929 | 3,739 | 2,311 | 2,252 |
| FP | 261 | 437 | 103 | 146 |
| FN | 443 | 802 | 165 | 120 |
| **Labels** | | | | |
| TP | 885 | 868 | 840 | 833 |
| FP | 65 | 78 | 42 | 45 |
| FN | 43 | 58 | 21 | 15 |
| TN | 589 | 574 | 679 | 685 |

### What kind of error

Weighted, in %. The first two rows are shares of all claims, and the other three are shares of claims not invented.

| Error | Claude, purpose | Codex, purpose | Claude, risk | Codex, risk |
|---|---|---|---|---|
| Invented | 0.0 | 0.0 | 0.0 | 0.0 |
| Meaning changed | 0.4 | 3.1 | 0.2 | 0.0 |
| Not a claim (`neither`) | 6.0 | 8.5 | 5.6 | 6.3 |
| Wrong kind | 0.0 | 0.0 | 0.0 | 0.1 |
| Both a purpose and a risk | 0.0 | 0.0 | 0.0 | 0.1 |

A rate can round to 0.0 even with some raw cases, when they fall in small strata: Claude marks 2 purpose claims
invented and Codex 1, and Codex marks 40 risk claims as meaning changed.

### By stratum

Precision and recall in %, for strata where Qwen extracted claims of that kind. `Run share` is the stratum's share of
all labels.

**Purpose**

| Group | Rarest claim type | Run share | Precision: Claude | Precision: Codex | Recall: Claude | Recall: Codex |
|---|---|---|---|---|---|---|
| both | rare | 0.6% | 94.7 | 88.9 | 90.9 | 81.8 |
| both | stitched | 2.4% | 98.3 | 95.2 | 91.5 | 85.3 |
| both | verbatim | 55.1% | 94.4 | 88.2 | 85.9 | 80.8 |
| purpose_only | rare | 0.1% | 81.7 | 78.3 | 92.5 | 82.6 |
| purpose_only | stitched | 0.4% | 97.1 | 93.9 | 94.2 | 88.2 |
| purpose_only | verbatim | 11.4% | 88.7 | 86.2 | 91.7 | 86.9 |

**Risk**

| Group | Rarest claim type | Run share | Precision: Claude | Precision: Codex | Recall: Claude | Recall: Codex |
|---|---|---|---|---|---|---|
| both | rare | 0.6% | 95.4 | 94.3 | 95.1 | 95.8 |
| both | stitched | 2.4% | 95.1 | 93.1 | 92.7 | 96.1 |
| both | verbatim | 55.1% | 94.0 | 92.8 | 93.6 | 94.3 |
| risk_only | rare | under 0.1% | 93.0 | 90.2 | 93.7 | 97.0 |
| risk_only | stitched | 0.1% | 98.4 | 95.3 | 95.3 | 95.9 |
| risk_only | verbatim | 21.7% | 95.3 | 95.3 | 93.3 | 95.7 |

The `neither` stratum (8.3% of the run) has no claims, so it can only show missed labels. Of its 300 sampled labels,
Claude finds a missed purpose on 3 and a missed risk on 5, and Codex on 5 and 4.

### How the judges compare

Over 6,574 claims, weighted, with the 95% range in brackets:

| Field | Claude and Codex give the same value |
|---|---|
| `faithful` | 97.9% (97.0–98.7) |
| `actual_kind` | 96.6% (95.6–97.4) |
| Both together | 94.6% (93.4–95.8) |

This shows they apply the rules alike, not that they're right. Two judges can agree and both be wrong.

This is how each judge's view of a claim overlaps, as a share of claims, weighted (rounded, so columns may not add up
to exactly 100):

| | Purpose | Risk |
|---|---|---|
| Both say right | 86.6% | 91.9% |
| Only Claude says right | 6.5% | 1.3% |
| Only Codex says right | 1.1% | 0.4% |
| Neither says right | 5.0% | 5.1% |
| Codex gave up on the label | 0.9% | 1.2% |

Most of the difference is the 6.5% of purpose claims that only Claude accepts. Two patterns show up when reading
examples where they differ: Codex more often marks a dropped "may" or a dropped condition as a changed meaning, and
more often says a short phrase isn't a claim. These examples are from labels outside the human review set:

| Claim Qwen extracted | Claude | Codex | What they differ on |
|---|---|---|---|
| `help to burn calories` | Faithful, a purpose | Meaning changed | Codex: it leaves out "with a healthy diet and exercise plan" |
| `reduce the risk of coronary heart disease` | Faithful, a purpose | Meaning changed | Codex: it drops the label's "may" |
| `libido` | Faithful, a purpose | Faithful, not a claim | Codex: one word states no effect |
| `California Prop 65 Warning: Cancer and Reproductive Harm. www.P65Warnings.ca.gov` | Faithful, not a claim | Faithful, a risk | Claude: a regulatory notice, not a caution specific to this product |

These are judgement calls, so neither judge is plainly wrong.

## What the results say

1. **Qwen almost never invents text.** Both judges find invented claims in only a handful of cases.
2. **The main error is extracting things that aren't claims.** The judges put this at 5.6–8.5% of claims, and it's most
   of what they mark wrong. Wrong kind and `both` are close to zero.
3. **Risk is more reliable than purpose,** and the judges agree on that result: precision is about 94% and recall about
   94%, whichever judge you use.
4. **Purpose depends on the judge.** Precision is 94.0% or 88.4%, and recall is 86.3% or 81.0%.
5. **Qwen rarely misses a kind entirely, but it does miss individual claims.** The label-level false negative rate is at
   most 3.6%, while the claim-level rate reaches 19.0% for purposes.
6. **The largest weak group is `purpose_only`/`verbatim`,** with purpose precision of 88.7% or 86.2% on 11.4% of the run.

## Limits

- **Not ground truth.** These are two LLMs' judgements. On the pilot, the human matched the judges 98.1% of the time where
  they agreed (193 claims), but that was a small sample of different labels.
- **Recall may read high, for two reasons:**
  - Each judge's recall counts only the claims that judge listed as missed, so it misses what only the other found. The
    true recall could be lower than either number.
  - The `missed_not_claimed` check treats every occurrence of a claim's text as claimed. It can refuse a missed quote from
    another sentence that contains that text, which affects up to 138 labels. This is the likely reason Codex gave up on 4
    labels, but what Codex quoted wasn't stored, so it isn't proven.
- **Four labels have only Claude.** Codex gave up on `label:19302`, `label:60104`, `label:210510` and `label:250069`, so its
  rates leave them out. They hold about 1% of weighted claims.
- **Quotes dropped.** Across both judges, 41 missed quotes were removed because they sit inside a claim Qwen did extract.
- **The human review isn't blind to these rates.** They were seen before the review started, and any final report has to
  say so. Per-label verdicts are still hidden.

## How this was calculated

- **Sample:** 1,582 labels in 10 strata, from spec 0011.02. It holds 6,604 claims: 4,190 purpose and 2,414 risk.
- **Weights:** each label counts for its stratum's size in the run divided by the labels that judge has in that stratum.
  This makes each rate an estimate for all 214,780 labels. Those weights run from about 1 to 394.
- **95% ranges:** see [How we calculate it](#how-we-calculate-it).
- **Code:** `judge_rates` and `judge_agreement` in [`metrics.py`](../../engine/services/extraction_eval/metrics.py), shown in
  notebook 17. The overlap table and the 41 dropped quotes come from [`final.py`](../../engine/services/extraction_eval/final.py)
  and a scratch script.
- **Rules:** [spec 0011.03](../specs/0011-extraction-evaluation/03-rules.md) and
  [spec 0011.05](../specs/0011-extraction-evaluation/05-large-run.md).
