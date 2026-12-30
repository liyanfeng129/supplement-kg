"""Cases for web/ner_review: Claude's labels next to round 2's saved model (C, seed 7) on the 600 new test texts.

    .venv/bin/python docs/ner-3000-review-cases.py     # -> data/ner_review/cases.json
"""
import json
import runpy
import sys
from pathlib import Path

sys.argv = ["ner-3000-round2.py", "none"]           # no stage: only its functions and constants
r2 = runpy.run_path("docs/ner-3000-round2.py")
run = json.loads((r2["OUT"] / "preds" / "C_7.json").read_text())
val = [r for r in r2["round1"] if r["split"] == "val"]
threshold = r2["best_threshold"](val, run["val"])

cases = []
for row, predicted in zip(r2["labelled"]("test"), run["test"], strict=True):
    label = sorted({tuple(m) for m in row["mentions"]}, key=lambda m: m[1:])
    model = sorted({tuple(p[:3]) for p in predicted if p[3] >= threshold}, key=lambda m: m[1:])
    only_label, only_model = set(label) - set(model), set(model) - set(label)
    kinds, paired = set(), set()
    for a in only_label:
        for b in only_model:
            if a[1] < b[2] and b[1] < a[2]:
                kinds.add("boundary" if a[0] == b[0] else "type")
                paired |= {a, b}
    if only_label - paired:
        kinds.add("missed")
    if only_model - paired:
        kinds.add("extra")
    cases.append({"case_id": row["id"], "group": row["group"], "text": row["text"], "label": label, "model": model,
                  "kinds": sorted(kinds) or ["agree"]})

out = Path("data/ner_review/cases.json")
out.write_text(json.dumps({"threshold": threshold, "cases": cases}, ensure_ascii=False, indent=1), encoding="utf-8")
differ = [c for c in cases if c["kinds"] != ["agree"]]
print(len(cases), "texts |", len(differ), "differ | threshold", threshold,
      {k: sum(k in c["kinds"] for c in differ) for k in ("boundary", "type", "missed", "extra")})
