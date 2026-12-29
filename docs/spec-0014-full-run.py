"""Spec 0014 on the full run: `run_check` over every `open = "label"` label of full214780-r4.

Chunks of 1,000 labels; each chunk's checked attributions (every claim of its labels) are written
to attribution_check/full/chunk_NNN.jsonl as it finishes, so a rerun resumes at the first missing
chunk. Emails when done or stopped. Run detached from the repo root:

    GGML_CUDA_NO_PINNED=1 setsid nohup .venv/bin/python docs/spec-0014-full-run.py \
        > data/dsld/runs/full214780-r4-2610131822-0/attribution_check/full/run.log 2>&1 &
"""

import collections
import json
import logging
import sys
import traceback
from pathlib import Path

sys.path.insert(0, ".")
from engine.notify import notify  # noqa: E402
from engine.repositories.dsld.raw.loader import load_raw  # noqa: E402
from engine.repositories.dsld.runs.loader import read_rows  # noqa: E402
from engine.services.ingredient_attribution import attribute, run_check  # noqa: E402

RUN = Path("data/dsld/runs/full214780-r4-2610131822-0")
OUT = RUN / "attribution_check" / "full"
CHUNK = 1000


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = [r for r in read_rows(RUN) if r["status"] == "ok" and (r["purpose"] or r["risk"])]

    # Every claim of every label with an open label question, and its record.
    claims, records = collections.defaultdict(list), {}
    for i in range(0, len(rows), 5000):
        chunk = rows[i:i + 5000]
        recs = load_raw([r["dsld_id"] for r in chunk])
        opened = set()
        for a in attribute(chunk, recs):
            claims[a.dsld_id].append(a)
            if a.open == "label":
                opened.add(a.dsld_id)
        for d in set(claims) - opened - set(records):
            del claims[d]
        records.update({r["id"]: r for r in recs if r["id"] in opened})
    labels = sorted(claims)
    logging.info("%d open labels, %d of their claims open", len(labels),
                 sum(a.open == "label" for d in labels for a in claims[d]))

    for n, start in enumerate(range(0, len(labels), CHUNK)):
        path = OUT / f"chunk_{n:03d}.jsonl"
        if path.exists():
            continue
        part = labels[start:start + CHUNK]
        out = run_check([a for d in part for a in claims[d]], [records[d] for d in part],
                        on_progress=lambda p: p.done % 100 == 0 and logging.info("chunk %d: %d/%d %s",
                                                                                 n, p.done, p.total, p.detail))
        tmp = path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            for a in out:
                f.write(json.dumps(a.to_dict(), ensure_ascii=False) + "\n")
        tmp.rename(path)
        logging.info("chunk %d written: %d of %d labels answered yes", n,
                     len({a.dsld_id for a in out if a.decided_by == "model"}), len(part))

    # Summary over every chunk.
    out = [json.loads(line) for p in sorted(OUT.glob("chunk_*.jsonl")) for line in open(p, encoding="utf-8")]
    yes = {a["dsld_id"] for a in out if a["decided_by"] == "model"}
    open_claims = sum(a["open"] == "label" for a in out)
    moved = sum(a["decided_by"] == "model" for a in out)
    summary = (f"{len(yes)} of {len(labels)} open labels answered yes; "
               f"{moved} of {open_claims} open claims now single_ingredient (decided_by = model).")
    logging.info(summary)
    notify("spec 0014 full run finished", summary)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    try:
        main()
    except Exception:
        notify("spec 0014 full run stopped", traceback.format_exc()[-3000:])
        raise
