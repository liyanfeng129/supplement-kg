"""Spec 0010 Q21: `run_check_nhp` over the NHP products `attribute_nhp` leaves `open = "label"`.

History: spec 0010 Q22 withdrew Q21 on 2026-12-12. The code this used is in data/nhp_attribution_check/q21_code/.

Two modes, run from the repo root:

    # 1. The sample: 200 random open products (seed 20261212), about 2 minutes. Writes
    #    data/nhp_attribution_check/sample/answers.json ({dsp_id: "yes" | "not yes"}), which
    #    docs/spec-0010-check-sample.py scores against Claude's blind reading.
    GGML_CUDA_NO_PINNED=1 .venv/bin/python docs/spec-0010-check-run.py --sample

    # 2. The full run, only if the sample meets the 98% bar: every open product, about 2.5 hours.
    #    Chunks of 1,000 products to data/nhp_attribution_check/full/chunk_NNN.jsonl (every kept
    #    sentence of the chunk's products, checked), so a rerun resumes at the first missing chunk.
    #    Emails when done or stopped.
    GGML_CUDA_NO_PINNED=1 setsid nohup .venv/bin/python docs/spec-0010-check-run.py --full \
        > data/nhp_attribution_check/full/run.log 2>&1 &
"""

import collections
import json
import logging
import random
import sys
import traceback
from pathlib import Path

sys.path.insert(0, ".")
from engine.notify import notify  # noqa: E402
from engine.repositories.idisk.loader import read_release  # noqa: E402
from engine.services.ingredient_attribution import attribute_nhp, run_check_nhp  # noqa: E402

OUT = Path("data/nhp_attribution_check")
CHUNK = 1000
SAMPLE, SEED = 200, 20261212


def open_products(release):
    """Every kept sentence of every product with an open label question, by product, in output order."""
    sentences = collections.defaultdict(list)
    for a in attribute_nhp(release):
        sentences[a.dsp_id].append(a)
    return {d: s for d, s in sentences.items() if any(a.open == "label" for a in s)}


def progress(tag):
    return lambda p: p.done % 100 == 0 and logging.info("%s: %d/%d %s", tag, p.done, p.total, p.detail)


def sample():
    release = read_release()
    products = open_products(release)
    picked = random.Random(SEED).sample(sorted(products), SAMPLE)
    out = run_check_nhp([a for d in picked for a in products[d]], release, on_progress=progress("sample"))
    yes = {a.dsp_id for a in out if a.decided_by == "model"}
    (OUT / "sample").mkdir(parents=True, exist_ok=True)
    answers = {d: "yes" if d in yes else "not yes" for d in picked}
    (OUT / "sample" / "answers.json").write_text(json.dumps(answers, indent=1), encoding="utf-8")
    logging.info("sample: %d of %d answered yes", len(yes), len(picked))


def full():
    (OUT / "full").mkdir(parents=True, exist_ok=True)
    release = read_release()
    products = open_products(release)
    ids = sorted(products)
    logging.info("%d open products, %d of their sentences open", len(ids),
                 sum(a.open == "label" for d in ids for a in products[d]))
    for n, start in enumerate(range(0, len(ids), CHUNK)):
        path = OUT / "full" / f"chunk_{n:03d}.jsonl"
        if path.exists():
            continue
        part = ids[start:start + CHUNK]
        out = run_check_nhp([a for d in part for a in products[d]], release, on_progress=progress(f"chunk {n}"))
        tmp = path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            for a in out:
                f.write(json.dumps(a.to_dict(), ensure_ascii=False) + "\n")
        tmp.rename(path)
        logging.info("chunk %d written: %d of %d products answered yes", n,
                     len({a.dsp_id for a in out if a.decided_by == "model"}), len(part))

    out = [json.loads(line) for p in sorted((OUT / "full").glob("chunk_*.jsonl")) for line in open(p, encoding="utf-8")]
    yes = {a["dsp_id"] for a in out if a["decided_by"] == "model"}
    summary = (f"{len(yes)} of {len(ids)} open products answered yes; "
               f"{sum(a['decided_by'] == 'model' for a in out)} of {sum(a['open'] == 'label' for a in out)} "
               f"open sentences now single_ingredient (decided_by = model).")
    logging.info(summary)
    notify("spec 0010 Q21 full run finished", summary)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in ("--sample", "--full"):
        sys.exit(__doc__)
    try:
        sample() if mode == "--sample" else full()
    except BaseException as e:
        if mode == "--full":
            notify("spec 0010 Q21 full run stopped", "".join(traceback.format_exception(e))[-3000:])
        raise
