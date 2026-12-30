"""Draw 3,000 random NHP claims (spec 0010's split sentences) for Claude to read, 2026-12-19.

A uniform draw (seed 20261219) over every kept claim of `attribute_nhp`, linked or not, without the 60 claims of the
user's own review. Writes to data/nhp_attribution_check/claude_3000/:

- sample.json: the 3,000 claims, numbered 1-3000
- all_claims.json: every kept claim of the products drawn, for reading the rest of a product when one claim is not ok

    .venv/bin/python docs/spec-0010-claude-3000-draw.py
"""

import collections
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, ".")
from engine.repositories.idisk.loader import read_release  # noqa: E402
from nhp_before_0019 import attributions  # noqa: E402

OUT = Path("data/nhp_attribution_check/claude_3000")

if __name__ == "__main__":
    release = read_release()
    name = {e.idisk_id: e.name for e in release.entities}
    ingredients = collections.defaultdict(list)
    for r in release.relations:
        if r.type == "has_ingredient" and "NHP" in r.source and r.end not in ingredients[r.start]:
            ingredients[r.start].append(r.end)
    claims = [{"id": f"nhp:{a.dsp_id}:{a.kind}:{a.index}", "dsp_id": a.dsp_id, "product": name[a.dsp_id],
               "kind": a.kind, "index": a.index, "text": " ".join(a.text.split()), "basis": a.basis, "screen": a.screen,
               "linked": [x.name for x in a.ingredients], "candidates": [x.name for x in a.candidates]}
              for a in attributions()]
    reviewed = {c["case_id"] for c in json.load(open("data/nhp_claim_review/cases.json"))["cases"]}
    pool = [c for c in claims if c["id"] not in reviewed]
    sample = random.Random(20261219).sample(pool, 3000)
    sample.sort(key=lambda c: (c["basis"], c["kind"], c["text"].lower()))      # like texts together, for reading
    for n, c in enumerate(sample, 1):
        c["n"] = n
    drawn = {c["dsp_id"] for c in sample}
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump(sample, open(OUT / "sample.json", "w"), ensure_ascii=False, indent=1)
    json.dump({"claims": [c for c in claims if c["dsp_id"] in drawn],
               "ingredients": {d: [name[x] for x in ingredients[d]] for d in drawn}},
              open(OUT / "all_claims.json", "w"), ensure_ascii=False, indent=1)
    print(f"pool {len(pool):,}; drawn {len(sample):,} on {len(drawn):,} products")
    print(collections.Counter((c["basis"], c["kind"]) for c in sample))
