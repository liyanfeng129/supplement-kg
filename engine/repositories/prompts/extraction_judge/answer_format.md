## Answer format

### Input

You are given one or more labels, each as:

    Label <case_id>

    Text:

        <the label text>

    Claims:

        <claim_id> P: <text>      (extracted as a purpose)
        <claim_id> R: <text>      (extracted as a risk)

A label with no claims shows `(none)` under `Claims:`; for it, list only what it missed. Judge
each label on its own, from its own text only.

### Output

One JSON object and nothing else, no code fence. One entry per label, in the order given,
with its `case_id` exactly as given. In each, one object per claim in the order given, and one
per missed claim (`[]` when there is none), with the fields in this order:

    {"labels": [
      {"case_id": "label:62375",
       "claims": [
         {"claim_id": ..., "rule": ..., "evidence": ..., "reason": ...,
          "faithful": ..., "actual_kind": ..., "confidence": ...}
       ],
       "missed": [
         {"quote": ..., "kind": ..., "rule": ..., "confidence": ...}
       ]}
    ]}

### Claim fields

- `claim_id`: as given.
- `rule`: the id of the rule the verdict rests on, e.g. `"R4a"`, `"D0"`, `"def.risk"`.
- `evidence`: a quote of the label text the verdict rests on; `""` when there is nothing on
  the label to quote.
- `reason`: one sentence.
- `faithful`: `"yes"`, `"invented"` or `"meaning_changed"`.
- `actual_kind`: `"purpose"`, `"risk"`, `"neither"` or `"both"`; `null` when `faithful` is
  `"invented"`.
- `confidence`: `"high"`, `"medium"` or `"low"`.

`rule` and `reason` may be `""` only for a correct claim: `faithful` `"yes"` and `actual_kind`
the kind it was extracted as. Fill both for every other claim.

### Missed fields

- `quote`: a quote of the label text that states the missed claim.
- `kind`: `"purpose"` or `"risk"`.
- `rule`: `"def.purpose"` or `"def.risk"`.
- `confidence`: `"high"`, `"medium"` or `"low"`.

Split missed claims as R3 asks: one entry per claim where each is its own continuous piece of
the text; where a split would need words the label does not repeat (e.g. "consult your doctor
if you are pregnant nursing or taking medication"), quote the whole piece once.

### Quotes

`evidence` and `quote` are copied from the label's own text character for character, as one
continuous piece of one line. Never reword, shorten inside, join pieces, or quote another
label. For a claim stitched from several pieces of a line, `evidence` is that line, or the
part of it that holds all the pieces, never the claim itself.
