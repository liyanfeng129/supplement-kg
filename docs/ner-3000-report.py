"""The numbers of docs/reports/2026-12-21-claim-target-ner.md that notebook 22 does not print.

Scores the fine-tuned model on the 600 test texts, then prints a bootstrap interval per type, the scores
reweighted to the real source mix, and every function error. Needs the GPU (about 30 seconds):

    .venv/bin/python docs/ner-3000-report.py
"""
import collections
import json
import random
import re
import warnings
from pathlib import Path

import pandas as pd

warnings.filterwarnings("ignore")
from gliner import GLiNER  # noqa: E402

DATA = Path("data/claim_targets/ner3000")
LABELS = {"condition": "C", "body function": "F", "population": "P", "substance": "S"}
THRESHOLD = 0.8                                             # notebook 22: picked on validation

rows = [r for r in map(json.loads, open(DATA / "dataset.jsonl", encoding="utf-8")) if r["split"] == "test"]
model = GLiNER.from_pretrained(str(DATA / "model"), load_tokenizer=True, map_location="cuda")
counts, errors = [], []                                     # per text: {(type, "TP" | "FP" | "FN"): n}
for r, found in zip(rows, model.inference([r["text"] for r in rows], list(LABELS), threshold=THRESHOLD, batch_size=16)):
    gold = {tuple(m) for m in r["mentions"]}
    pred = {(LABELS[e["label"]], e["start"], e["end"]) for e in found}
    pred = {p for p in pred if p[0] != "S" or "risk" in r["group"]}
    n = collections.Counter()
    for kind, group in (("TP", gold & pred), ("FP", pred - gold), ("FN", gold - pred)):
        n.update((m[0], kind) for m in group)
    counts.append(n)
    if any(m[0] == "F" for m in gold ^ pred):
        errors.append((r, sorted(gold - pred), sorted(pred - gold)))


def rates(picked, weights=None):
    """Precision, recall and F1 per type and for all, over the picked texts."""
    n = collections.Counter()
    for i in picked:
        for (t, kind), k in counts[i].items():
            for key in (t, "all"):
                n[key, kind] += k * (weights[i] if weights else 1)
    return {t: (n[t, "TP"] / max(n[t, "TP"] + n[t, "FP"], 1), n[t, "TP"] / max(n[t, "TP"] + n[t, "FN"], 1),
                2 * n[t, "TP"] / max(2 * n[t, "TP"] + n[t, "FP"] + n[t, "FN"], 1)) for t in "CFPS"} | {
        "all": (n["all", "TP"] / (n["all", "TP"] + n["all", "FP"]), n["all", "TP"] / (n["all", "TP"] + n["all", "FN"]),
                2 * n["all", "TP"] / (2 * n["all", "TP"] + n["all", "FP"] + n["all", "FN"]))}


everything, rng = range(len(rows)), random.Random(1)
draws = [rates(rng.choices(everything, k=len(rows))) for _ in range(1000)]
print("F1 on test, with the 95% interval from resampling the texts 1,000 times")
for t, (_, _, f1) in rates(everything).items():
    f = sorted(d[t][2] for d in draws)
    print(f"  {t:4} {f1:.3f}  [{f[25]:.3f}, {f[974]:.3f}]")

texts = pd.read_csv("data/claim_targets/texts.csv", keep_default_na=False)
texts["group"] = ["eu" if s == "EU_register" else f"{s.lower()}_{k}" for s, k in zip(texts.source, texts.section)]
size = collections.Counter(r["group"] for r in rows)
for name, share in (("distinct texts", texts.groupby("group").size()), ("claims", texts.groupby("group").claims.sum())):
    share = share / share.sum()
    weights = [share[r["group"]] / size[r["group"]] * len(rows) for r in rows]
    print(f"reweighted to the source mix of all {name}:",
          {t: [round(x, 3) for x in v] for t, v in rates(everything, weights).items()})

print(f"\ntexts with a function error: {len(errors)}")
for r, missed, extra in errors:
    s = lambda ms: " | ".join(f"{t}[{r['text'][a:b]}]" for t, a, b in ms) or "-"
    print(f"{r['id']}  {r['text'][:170]}\n     only labelled: {s(missed)}   only predicted: {s(extra)}")
