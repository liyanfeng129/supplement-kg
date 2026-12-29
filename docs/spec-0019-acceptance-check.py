"""Spec 0019, acceptance 5: the built cleaning and linking on the full iDISK release, in about 20 seconds.

Splits the NHP products over 8 processes; the services treat each product on its own, so the output is that of one
call. Prints the counts after each step, the links, and how many claims Qwen never read. Writes nothing.

    .venv/bin/python docs/spec-0019-acceptance-check.py
"""

import collections
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, ".")
from engine.repositories.idisk.loader import read_release  # noqa: E402
from engine.repositories.idisk.schema import Release  # noqa: E402
from engine.services.ingredient_attribution import attribute_nhp  # noqa: E402
from engine.services.nhp_cleaning import apply_model_screen, clean_nhp  # noqa: E402

TEXTS = Path("data/nhp_attribution_check/qwen_claim/full/texts.jsonl")
N = 8


def chunk(k):
    """The k-th of N parts of the products -> (cleaned claims, attributions)."""
    release = read_release()
    products = [e for e in release.entities if e.type == "DSP" and e.columns.get("NHP_ID", "").strip()]
    products = products[k * len(products) // N:(k + 1) * len(products) // N]
    ids = {p.idisk_id for p in products}
    release = Release(entities=[e for e in release.entities if e.type == "DSI"] + products,
                      relations=[r for r in release.relations if r.start in ids])
    cleaned = clean_nhp(release)
    return cleaned, attribute_nhp(release, apply_model_screen(cleaned))


if __name__ == "__main__":
    cleaned, out = [], []
    with ProcessPoolExecutor(N) as pool:
        for a, b in pool.map(chunk, range(N)):
            cleaned += a
            out += b
    count = collections.Counter
    print(f"after clean_nhp: {len(cleaned):,} {dict(count(c.kind for c in cleaned))}")
    print(f"after apply_model_screen: {len(out):,} {dict(count(a.kind for a in out))}, "
          f"products {len({a.dsp_id for a in out}):,}")
    for (kind, basis), n in sorted(count((a.kind, a.basis) for a in out).items()):
        print(f"   {kind} {basis}: {n:,}")
    print(f"with an ingredient left open: {sum(a.open is not None for a in out):,}")
    assert len({(a.dsp_id, a.kind, a.index, a.part) for a in out}) == len(out), "claim ids are unique"
    with open(TEXTS, encoding="utf-8") as f:
        read = {(t["kind"], t["text"]) for t in map(json.loads, f)}
    print("not on the reviewed list and never read by Qwen (kept):",
          sum(c.screen != "checklist" and (c.kind, " ".join(c.text.split())) not in read for c in cleaned))
