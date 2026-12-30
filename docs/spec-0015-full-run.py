"""Spec 0015's full run: the targets of every distinct claim text, with the fine-tuned model (GPU).

    .venv/bin/python docs/spec-0018-merge-check.py RUN_DIR     # first: the current claims.csv and texts.csv
    .venv/bin/python docs/spec-0015-full-run.py check          # the engine code against round 4's saved predictions
    .venv/bin/python docs/spec-0015-full-run.py run RUN_DIR    # -> RUN_DIR/mentions.jsonl and manifest.json
    .venv/bin/python docs/spec-0015-full-run.py rules RUN_DIR  # no GPU: a saved mentions.jsonl -> mentions_ruled.jsonl

mentions.jsonl has one line per text, in texts.csv's order: {"text_id", "mentions": [...]}. It holds every mention
scored 0.05 or more; `confident` marks those at their type's threshold. Join to claims.csv on text_id.
"""
import collections
import hashlib
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

import pandas as pd

sys.path.insert(0, ".")
from engine import config  # noqa: E402
from engine.controllers.gliner_controller import GlinerController  # noqa: E402
from engine.services.claim_targets import TargetMention, TargetText, apply_target_rules, find_targets  # noqa: E402

settings = config.read_toml(config.GLINER_CONFIG_PATH)
thresholds = settings["thresholds"]
show = lambda p: print(f"{p.done:,}/{p.total:,} {p.detail}", flush=True)

if sys.argv[1] == "check":
    ner = Path("data/claim_targets/ner3000/round4")
    rows = [json.loads(l) for l in open(ner / "test.jsonl", encoding="utf-8")]
    saved = json.loads((ner / "preds/E_7.json").read_text())["test"]
    texts = [TargetText(r["id"], "risk" if "risk" in r["group"] else "purpose", r["text"]) for r in rows]
    found = find_targets(texts, GlinerController(), thresholds, show)
    saved = apply_target_rules(texts, [[TargetMention(k, a, b, t.text[a:b], s, s >= thresholds[k]) for k, a, b, s in p]
                                       for t, p in zip(texts, saved, strict=True)])
    a = [{(m.type, m.start, m.end) for m in ms if m.confident} for ms in saved]
    b = [{(m.type, m.start, m.end) for m in ms if m.confident} for ms in found]
    print("texts with the same confident targets:", sum(x == y for x, y in zip(a, b, strict=True)), "of", len(rows),
          "| targets", sum(map(len, a)), sum(map(len, b)))

if sys.argv[1] == "run":
    out = Path(sys.argv[2])
    table = pd.read_csv(out / "texts.csv", keep_default_na=False)
    texts = [TargetText(r.text_id, r.section, r.text) for r in table.itertuples()]
    start = time.time()
    found = find_targets(texts, GlinerController(), thresholds, show)
    with open(out / "mentions.tmp", "w", encoding="utf-8") as f:
        for t, ms in zip(texts, found, strict=True):
            f.write(json.dumps({"text_id": t.text_id, "mentions": [{**asdict(m), "score": round(m.score, 4)} for m in ms]},
                               ensure_ascii=False) + "\n")
    (out / "mentions.tmp").replace(out / "mentions.jsonl")
    confident = [[m for m in ms if m.confident] for ms in found]
    (out / "manifest.json").write_text(json.dumps({
        "checkpoint": settings["model"]["checkpoint"], "thresholds": thresholds, "texts": len(texts),
        "texts_sha256": hashlib.sha256((out / "texts.csv").read_bytes()).hexdigest(),
        "minutes": round((time.time() - start) / 60, 1), "confident": sum(map(len, confident)),
        "by_type": collections.Counter(m.type for ms in confident for m in ms),
        "texts_without_confident_target": sum(not ms for ms in confident)}, indent=1))
    print((out / "manifest.json").read_text())

if sys.argv[1] == "rules":
    out = Path(sys.argv[2])
    table = {r.text_id: r for r in pd.read_csv(out / "texts.csv", keep_default_na=False).itertuples()}
    saved = [json.loads(line) for line in open(out / "mentions.jsonl", encoding="utf-8")]
    texts = [TargetText(d["text_id"], table[d["text_id"]].section, table[d["text_id"]].text) for d in saved]
    before = [[TargetMention(**m) for m in d["mentions"]] for d in saved]
    after = apply_target_rules(texts, before)
    with open(out / "mentions_ruled.tmp", "w", encoding="utf-8") as f:
        for t, ms in zip(texts, after, strict=True):
            f.write(json.dumps({"text_id": t.text_id, "mentions": [asdict(m) for m in ms]}, ensure_ascii=False) + "\n")
    (out / "mentions_ruled.tmp").replace(out / "mentions_ruled.jsonl")
    print("texts", len(texts), "| changed", sum(a != b for a, b in zip(before, after)),
          "| marks by rule", dict(collections.Counter(m.rule for ms in after for m in ms if m.rule)))
