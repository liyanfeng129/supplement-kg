"""Round 4 of the claim target NER: the training set grown to 5,000 texts, and a fresh test set.

Report: docs/reports/2026-12-21-claim-target-ner.md, section "Round 4". Data in data/claim_targets/ner3000/round4/.

    .venv/bin/python docs/ner-3000-round4.py test       # a fresh random test set -> test.jsonl (drawn first)
    .venv/bin/python docs/ner-3000-round4.py scan       # round 3's model over a random part of the pool (GPU)
    .venv/bin/python docs/ner-3000-round4.py added      # weak-case, unsure and random training texts -> added.jsonl
    .venv/bin/python docs/ner-3000-round4.py train E 7 DIR   # E = the 5,000, D = round 3's set (GPU); again E 8, D 8
    .venv/bin/python docs/ner-3000-round4.py score      # round 3's model (D) and this one (E) on the fresh test set

Training = round 3's 3,108 + its 595 scored test texts + added.jsonl. Labels follow docs/ner-3000-label-rules.md.
"""
import collections
import json
import random
import re
import runpy
import sys
import time
from pathlib import Path

import pandas as pd

stage, *rest = sys.argv[1:]
sys.argv = ["ner-3000-round3.py", "none"]
r3 = runpy.run_path("docs/ner-3000-round3.py")
r2, DATA = r3["r2"], r3["DATA"]
OUT = DATA / "round4"
words = r2["words"]
TEST_SIZES = {"dsld_purpose": 160, "dsld_risk": 110, "nhp_purpose": 110, "nhp_risk": 110, "eu": 110}
UNSURE_SIZES = {"dsld_purpose": 150, "dsld_risk": 130, "nhp_purpose": 90, "nhp_risk": 90, "eu": 40}
SCAN = 30_000                   # pool texts scanned, all EU texts included
PER_PATTERN = 9
TRAIN_TOTAL = 5000


def pool():
    p = pd.read_csv("data/claim_targets/texts.csv", keep_default_na=False)
    p["group"] = ["eu" if s == "EU_register" else f"{s.lower()}_{k}" for s, k in zip(p.source, p.section)]
    return p[p.text.str.len().between(3, 700)].sort_values("text")


def labelled_words(*names):
    kept = [words(r["text"]) for r in r3["rows"]]
    for n in names:
        kept += [words(json.loads(l)["text"]) for l in open(OUT / f"{n}.jsonl", encoding="utf-8")]
    return kept


def is_new(w, kept):
    """No labelled text shares 80% or more of its words (rounds 1 and 2's test)."""
    return bool(w) and not any(len(w & k) >= 0.8 * len(w | k) for k in kept)


def save(name, rows):
    (OUT / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


if stage == "test":
    p, rng, kept, drawn = pool(), random.Random(20261227), labelled_words(), []
    for group, size in TEST_SIZES.items():
        rows = list(p[p.group == group][["text_id", "text", "claims"]].itertuples(index=False))
        rng.shuffle(rows)
        n = 0
        for r in rows:
            w = words(r.text)
            if n < size and is_new(w, kept):
                kept.append(w)
                drawn.append({"id": f"t4:{len(drawn):03d}", "group": group, "text_id": r.text_id, "text": r.text, "claims": int(r.claims)})
                n += 1
            if n == size:
                break
        print(group, n, "of", len(rows))
    save("test", drawn)

if stage == "scan":
    from gliner import GLiNER
    p = pool()
    eu, others = p[p.group == "eu"], p[p.group != "eu"]
    part = pd.concat([eu, others.sample(SCAN - len(eu), random_state=20261227)])
    rows = [{"text_id": r.text_id, "group": r.group, "text": r.text, "claims": int(r.claims)} for r in part.itertuples()]
    rows.sort(key=lambda r: len(r["text"]))
    model = GLiNER.from_pretrained(str(DATA / "round3/model"), load_tokenizer=True, map_location="cuda")
    start = time.time()
    with open(OUT / "scan.jsonl", "w") as f:
        for i in range(0, len(rows), 1000):
            batch = rows[i:i + 1000]
            for r, m in zip(batch, r2["predict"](model, batch)):
                f.write(json.dumps({**r, "mentions": m}, ensure_ascii=False) + "\n")
            print(i + len(batch), round(time.time() - start), "s", flush=True)

if stage == "added":
    rng = random.Random(20261228)
    scan = [json.loads(l) for l in open(OUT / "scan.jsonl", encoding="utf-8")]
    kept, added = labelled_words("test"), []

    def take(rows, limit, why):
        n = 0
        for r in rows:
            if n == limit:
                break
            w = words(r["text"])
            if is_new(w, kept):
                kept.append(w)
                added.append({"id": f"a4:{len(added):04d}", "group": r["group"], "text_id": r["text_id"], "text": r["text"],
                              "claims": int(r["claims"]), "why": why})
                n += 1
        return n

    # 1. texts like round 3's errors: one regex per error kind, over the whole pool, up to PER_PATTERN each
    p = pool()
    for line in (OUT / "queries.tsv").read_text().splitlines():
        name, group, pattern = line.split("\t")
        hits = p[p.group.str.contains(group) & p.text.str.contains(pattern, case=False, regex=True)]
        hits = hits.sample(min(len(hits), 400), random_state=1).to_dict("records")
        print(f"{name:28} {len(hits):5} {take(hits, PER_PATTERN, name)}")
    # 2. texts where the model gives a mention a middling score: found, but not sure enough to return
    for group, size in UNSURE_SIZES.items():
        rows = [r for r in scan if r["group"] == group and any(0.3 <= m[3] < 0.9 for m in r["mentions"])]
        rng.shuffle(rows)
        print("unsure", group, len(rows), "of", sum(r["group"] == group for r in scan), "->", take(rows, size, "unsure"))
    # 3. random, in the first round's proportions
    base = len(r3["train"]) + 595
    left = TRAIN_TOTAL - base - len(added)
    share = {"dsld_purpose": .32, "dsld_risk": .21, "nhp_purpose": .21, "nhp_risk": .21, "eu": .05}
    for group, s in share.items():
        rows = p[p.group == group].sample(frac=1, random_state=2).head(4000).to_dict("records")
        print("random", group, take(rows, round(left * s), "random"))
    save("added", added)
    print(len(added), "added; training total", base + len(added), collections.Counter(r["why"] for r in added)["random"], "random")


def labelled(name, prefix):
    labels = r2["read_labels"](OUT / "labels" / f"{name}.txt", prefix)
    rows = [json.loads(l) for l in open(OUT / f"{name}.jsonl", encoding="utf-8")]
    return [dict(r, mentions=[list(m) for m in r2["locate"](r["text"], labels[r["id"]])]) for r in rows]


if stage in ("train", "score"):
    excluded = set((DATA / "round3/excluded.txt").read_text().split())
    test, val = labelled("test", "t4"), r3["val"]
    sets = {"D": r3["train"], "E": r3["train"] + [r for r in r3["test"] if r["id"] not in excluded] + labelled("added", "a4")}

if stage == "train":
    import torch
    from gliner import GLiNER
    from gliner.training import Trainer
    from transformers import TrainerCallback
    name, seed = rest[0], int(rest[1])
    if (name, seed) == ("D", 7):                    # saved in round 3: only predict
        model = GLiNER.from_pretrained(str(DATA / "round3/model"), load_tokenizer=True, map_location="cuda")
        run = {"texts": len(sets["D"])}
    else:
        torch.manual_seed(seed)
        model = GLiNER.from_pretrained(r2["BASE"], load_tokenizer=True, map_location="cuda")

        def to_gliner(r):
            tokens = list(model.data_processor.words_splitter(r["text"]))
            first, last = {w[1]: i for i, w in enumerate(tokens)}, {w[2]: i for i, w in enumerate(tokens)}
            return {"tokenized_text": [w[0] for w in tokens], "ner_labels": list(r2["LABELS"]),
                    "ner": [[first[a], last[b], r2["NAME"][t]] for t, a, b in r["mentions"] if a in first and b in last]}

        class KeepBest(TrainerCallback):
            def __init__(self):
                self.f1, self.state, self.history = -1, None, []

            def on_epoch_end(self, args, state, control, **kwargs):
                p = r2["predict"](model, val)
                t = r2["best_threshold"](val, p)
                f1 = float(r2["score"](val, p, t).F1["all"])
                self.history.append({"epoch": round(state.epoch), "threshold": t, "F1": round(f1, 3)})
                print(name, seed, self.history[-1], flush=True)
                if f1 > self.f1:
                    self.f1, self.state = f1, {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
                model.train()

        # round 3's settings
        args = model.create_training_args(
            output_dir=str(Path(rest[2]) / f"{name}{seed}"), learning_rate=1e-5, others_lr=5e-5, weight_decay=0.01,
            others_weight_decay=0.01, focal_loss_alpha=0.75, focal_loss_gamma=2, lr_scheduler_type="cosine",
            warmup_ratio=0.1, per_device_train_batch_size=8, num_train_epochs=6, max_steps=-1, save_strategy="no",
            bf16=True, logging_steps=50, seed=seed, disable_tqdm=True)
        keep, start = KeepBest(), time.time()
        Trainer(model=model, args=args, train_dataset=[to_gliner(r) for r in sets[name]],
                data_collator=model._create_data_collator(),
                processing_class=model.data_processor.transformer_tokenizer, callbacks=[keep]).train()
        model.load_state_dict(keep.state)
        run = {"texts": len(sets[name]), "minutes": round((time.time() - start) / 60, 1), "history": keep.history}
        if (name, seed) == ("E", 7):
            model.save_pretrained(OUT / "model")
    run |= {"val": r2["predict"](model, val), "test": r2["predict"](model, test)}
    (OUT / "preds" / f"{name}_{seed}.json").write_text(json.dumps(run))
    print(name, seed, "done", len(sets[name]), flush=True)

if stage == "score":
    runs = {(n, s): json.loads((OUT / f"preds/{n}_{s}.json").read_text()) for n in "DE" for s in r3["SEEDS"]}
    thresholds = {k: r2["best_threshold"](val, run["val"]) for k, run in runs.items()}
    counts, errors = {}, []
    for k, run in runs.items():
        counts[k] = []
        for r, p in zip(test, run["test"], strict=True):
            keep = lambda ms: {m for m in ms if not r3["OPTIONAL"].search(r["text"][m[1]:m[2]])}
            gold = keep({tuple(m) for m in r["mentions"]})
            pred = keep({tuple(m[:3]) for m in p if m[3] >= thresholds[k]})
            counts[k].append(collections.Counter(
                (key, m[0]) for key, ms in (("TP", gold & pred), ("FP", pred - gold), ("FN", gold - pred)) for m in ms))
            if k == ("E", 7) and gold != pred:
                show = lambda ms: " | ".join(f"{t}[{r['text'][a:b]}]" for t, a, b in sorted(ms, key=lambda m: m[1])) or "-"
                errors.append(f"{r['id']} {r['group']} {r['text'][:160]}\n     only labelled: {show(gold - pred)}   only predicted: {show(pred - gold)}")

    def rates(name, where, types="CFPS"):
        tp, fp, fn = (sum(counts[name, s][i][k, t] for s in r3["SEEDS"] for i in where for t in types) / len(r3["SEEDS"])
                      for k in ("TP", "FP", "FN"))
        return tp, fp, fn, tp / max(tp + fp, 1e-9), tp / max(tp + fn, 1e-9), 2 * tp / max(2 * tp + fp + fn, 1e-9)

    print("thresholds", thresholds, "| texts", {k: r["texts"] for k, r in runs.items()}, "| minutes", {k: r.get("minutes") for k, r in runs.items()})
    rng, all_ = random.Random(1), range(len(test))
    parts = {"all": list(all_), **{g: [i for i in all_ if test[i]["group"].startswith(g)] for g in ("dsld", "nhp", "eu", *TEST_SIZES)}}
    for part, where in parts.items():
        draws = [rng.choices(where, k=len(where)) for _ in range(1000)]
        for t, label in (("CFPS", "all"), *r2["TYPES"].items()):
            d, e = rates("D", where, t), rates("E", where, t)
            if d[0] + d[2] == 0:
                continue
            diff = sorted(rates("E", x, t)[5] - rates("D", x, t)[5] for x in draws)
            print(f"{part:13}{label:11} n {e[0] + e[2]:5.0f} | D P {d[3]:.3f} R {d[4]:.3f} F1 {d[5]:.3f} | E FP {e[1]:.1f} FN {e[2]:.1f} "
                  f"P {e[3]:.3f} R {e[4]:.3f} F1 {e[5]:.3f} | E-D {e[5] - d[5]:+.3f} [{diff[25]:+.3f}, {diff[974]:+.3f}]")
    for k in runs:
        n = {key: sum(v for c in counts[k] for (a, _), v in c.items() if a == key) for key in ("TP", "FP", "FN")}
        print(k, n, "F1", round(2 * n["TP"] / (2 * n["TP"] + n["FP"] + n["FN"]), 3), "texts fully right", sum(all(a == "TP" for a, _ in c) for c in counts[k]))
    print("\nE7 errors:", len(errors), *errors, sep="\n")
