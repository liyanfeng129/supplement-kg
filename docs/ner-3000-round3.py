"""Round 3 of the claim target NER: the labels corrected with the user's review, the same training set relabelled.

Rules: docs/ner-3000-label-rules.md. Report: docs/reports/2026-12-21-claim-target-ner.md, section "Round 3".

    .venv/bin/python docs/ner-3000-round3.py check        # applies the corrections, prints every change
    .venv/bin/python docs/ner-3000-round3.py train 7      # one seed (GPU, ~6 min); again with 8
    .venv/bin/python docs/ner-3000-round3.py score        # round 2's model and this one on the corrected test set

Data in data/claim_targets/ner3000/round3/; the label files of rounds 1 and 2 stay as they were.
- corrections.tsv: id, rule, "- TYPE span" (removed) and "+ TYPE span" (added).
- alternatives.tsv: a second label set that also counts as right (the user said either is fine).
- excluded.txt: test texts the user was unsure about, left out of the score.
"""
import collections
import json
import random
import re
import runpy
import sys
import time
from pathlib import Path

stage, *rest = sys.argv[1:]
sys.argv = ["ner-3000-round2.py", "none"]           # no stage: only its functions and constants
r2 = runpy.run_path("docs/ner-3000-round2.py")
DATA, OUT = r2["DATA"], r2["DATA"] / "round3"
LABELS, NAME, TYPES, SEEDS = r2["LABELS"], r2["NAME"], r2["TYPES"], (7, 8)
# rule 9: a vague target may be marked or not; such a mention counts neither way, labelled or predicted
OPTIONAL = re.compile(r"detox|antioxid|oxidative|seasonal challenges", re.I)


def base_rows():
    """Every labelled text with rounds 1 and 2's labels; the old test texts carry round 2's corrections."""
    rows = [dict(r) for r in r2["round1"]] + [dict(r, split="new_test") for r in r2["labelled"]("test")] \
        + [dict(r, split="added") for r in r2["labelled"]("added")]
    fixes = {k.split(":", 1)[1]: v for k, v in r2["read_labels"](DATA / "round2/labels/corrections.txt", "x").items()}
    for r in rows:
        if r["split"] == "test" and r["id"] in fixes:
            r["mentions"] = [list(m) for m in r2["locate"](r["text"], fixes[r["id"]])]
    return rows


def corrected_rows():
    rows = base_rows()
    by_id = {r["id"]: r for r in rows}
    for line in (OUT / "corrections.tsv").read_text().splitlines():
        id_, rule, ops = line.split("\t")
        r = by_id[id_]
        ops = [(o[0], o[2], o[4:]) for o in ops.split(" | ")]
        mentions = {tuple(m) for m in r["mentions"]}
        for sign, t, span in ops:
            if sign == "-":
                hit = {m for m in mentions if m[0] == t and r["text"][m[1]:m[2]].lower() == span.lower()}
                assert hit, f"{id_}: no label {t} {span!r} to remove"
                mentions -= hit
        new = r2["locate"](r["text"], [(t, span) for sign, t, span in ops if sign == "+"])
        mentions |= {m for m in new if not any(k[1] <= m[1] and m[2] <= k[2] for k in mentions)}
        ordered = sorted(mentions, key=lambda m: m[1:])
        assert all(a[2] <= b[1] for a, b in zip(ordered, ordered[1:])), f"{id_}: labels overlap {ordered}"
        r["mentions"] = [list(m) for m in ordered]
    return rows


rows = corrected_rows()
val = [r for r in rows if r["split"] == "val"]
test = [r for r in rows if r["split"] == "new_test"]
train = [r for r in rows if r["split"] in ("train", "test", "added")]          # round 2's set C, relabelled

if stage == "check":
    changed = collections.Counter()
    for old, new in zip(base_rows(), rows, strict=True):
        a, b = {tuple(m) for m in old["mentions"]}, {tuple(m) for m in new["mentions"]}
        if a != b:
            changed[new["split"]] += 1
            show = lambda ms: "; ".join(f"{t}:{new['text'][i:j]}" for t, i, j in sorted(ms, key=lambda m: m[1])) or "-"
            print(f"{new['id']:18} removed {show(a - b)}  ->  added {show(b - a)}")
    rules = collections.Counter(l.split("\t")[1] for l in (OUT / "corrections.tsv").read_text().splitlines())
    print("texts changed", dict(changed), "total", sum(changed.values()), "| by rule", dict(rules))
    print("train", len(train), "val", len(val), "test", len(test))

if stage == "train":
    import torch
    from gliner import GLiNER
    from gliner.training import Trainer
    from transformers import TrainerCallback
    seed = int(rest[0])
    torch.manual_seed(seed)
    model = GLiNER.from_pretrained(r2["BASE"], load_tokenizer=True, map_location="cuda")

    def to_gliner(r):
        words = list(model.data_processor.words_splitter(r["text"]))
        first, last = {w[1]: i for i, w in enumerate(words)}, {w[2]: i for i, w in enumerate(words)}
        return {"tokenized_text": [w[0] for w in words], "ner_labels": list(LABELS),
                "ner": [[first[a], last[b], NAME[t]] for t, a, b in r["mentions"] if a in first and b in last]}

    class KeepBest(TrainerCallback):
        def __init__(self):
            self.f1, self.state, self.history = -1, None, []

        def on_epoch_end(self, args, state, control, **kwargs):
            p = r2["predict"](model, val)
            t = r2["best_threshold"](val, p)
            f1 = float(r2["score"](val, p, t).F1["all"])
            self.history.append({"epoch": round(state.epoch), "threshold": t, "F1": round(f1, 3)})
            print(seed, self.history[-1], flush=True)
            if f1 > self.f1:
                self.f1, self.state = f1, {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            model.train()

    # round 2's settings
    args = model.create_training_args(
        output_dir=str(Path(rest[1]) / f"seed{seed}"), learning_rate=1e-5, others_lr=5e-5, weight_decay=0.01,
        others_weight_decay=0.01, focal_loss_alpha=0.75, focal_loss_gamma=2, lr_scheduler_type="cosine",
        warmup_ratio=0.1, per_device_train_batch_size=8, num_train_epochs=6, max_steps=-1, save_strategy="no",
        bf16=True, logging_steps=50, seed=seed, disable_tqdm=True)
    keep, start = KeepBest(), time.time()
    Trainer(model=model, args=args, train_dataset=[to_gliner(r) for r in train],
            data_collator=model._create_data_collator(),
            processing_class=model.data_processor.transformer_tokenizer, callbacks=[keep]).train()
    model.load_state_dict(keep.state)
    if seed == 7:
        model.save_pretrained(OUT / "model")
    (OUT / "preds" / f"D_{seed}.json").write_text(json.dumps(
        {"texts": len(train), "minutes": round((time.time() - start) / 60, 1), "history": keep.history,
         "val": r2["predict"](model, val), "test": r2["predict"](model, test)}))
    print(seed, "done", flush=True)

if stage == "score":
    excluded = set((OUT / "excluded.txt").read_text().split())
    other = {}
    for line in (OUT / "alternatives.tsv").read_text().splitlines():
        id_, spans = line.split("\t")
        other[id_] = [] if spans == "-" else [(s[0], s[2:]) for s in spans.split(" | ")]
    old_test = [r for r in base_rows() if r["split"] == "new_test"]
    runs = {(n, s): json.loads((DATA / f"{d}/preds/{n}_{s}.json").read_text())
            for n, d in (("C", "round2"), ("D", "round3")) for s in SEEDS}

    def count(run, threshold, gold_rows, lenient):
        """Per test text a Counter of (TP/FP/FN, type). lenient: exclusions, alternatives and optional targets apply."""
        out = []
        for r, p in zip(gold_rows, run["test"], strict=True):
            pred = {tuple(m[:3]) for m in p if m[3] >= threshold}
            golds = [{tuple(m) for m in r["mentions"]}]
            if lenient:
                if r["id"] in excluded:
                    out.append(None)
                    continue
                if r["id"] in other:
                    golds.append(set(r2["locate"](r["text"], other[r["id"]])))
                keep = lambda ms: {m for m in ms if not OPTIONAL.search(r["text"][m[1]:m[2]])}
                pred, golds = keep(pred), [keep(g) for g in golds]
            gold = max(golds, key=lambda g: 2 * len(g & pred) - len(g | pred))
            c = collections.Counter()
            for key, ms in (("TP", gold & pred), ("FP", pred - gold), ("FN", gold - pred)):
                for m in ms:
                    c[key, m[0]] += 1
            out.append(c)
        return out

    def rates(name, counts, where, types="CFPS"):
        tp, fp, fn = (sum(counts[name, s][i][k, t] for s in SEEDS for i in where for t in types) / len(SEEDS)
                      for k in ("TP", "FP", "FN"))
        return tp, fp, fn, tp / max(tp + fp, 1e-9), tp / max(tp + fn, 1e-9), 2 * tp / max(2 * tp + fp + fn, 1e-9)

    source = lambda r: r["group"].split("_")[0]
    old_val = [r for r in base_rows() if r["split"] == "val"]
    # both models get their threshold from the corrected validation labels; the "old labels" table from the old ones
    for title, gold_rows, val_rows, lenient in (("OLD labels", old_test, old_val, False), ("CORRECTED labels", test, val, True)):
        thresholds = {k: r2["best_threshold"](val_rows, run["val"]) for k, run in runs.items()}
        counts = {k: count(run, thresholds[k], gold_rows, lenient) for k, run in runs.items()}
        used = [i for i in range(len(test)) if counts["C", 7][i] is not None]
        print(f"\n##### {title}: {len(used)} texts, thresholds {thresholds}")
        rng = random.Random(1)
        parts = {"all": used, **{g: [i for i in used if source(test[i]) == g] for g in ("dsld", "nhp", "eu")},
                 "nhp_purpose": [i for i in used if test[i]["group"] == "nhp_purpose"]}
        for part, where in parts.items():
            draws = [rng.choices(where, k=len(where)) for _ in range(1000)]
            for t, label in (("CFPS", "all"), *TYPES.items()):
                c, d = rates("C", counts, where, t), rates("D", counts, where, t)
                if c[0] + c[2] == 0:
                    continue
                diff = sorted(rates("D", counts, x, t)[5] - rates("C", counts, x, t)[5] for x in draws) if t in ("CFPS", "F") else None
                print(f"{part:12}{label:11} C P {c[3]:.3f} R {c[4]:.3f} F1 {c[5]:.3f} | D TP {d[0]:.1f} FP {d[1]:.1f} FN {d[2]:.1f} "
                      f"P {d[3]:.3f} R {d[4]:.3f} F1 {d[5]:.3f}" + (f" | D-C {d[5] - c[5]:+.3f} [{diff[25]:+.3f}, {diff[974]:+.3f}]" if diff else ""))
        print("F1 per seed", {f"{n}{s}": round((lambda x: 2 * x[0] / (2 * x[0] + x[1] + x[2]))(
            [sum(v for c in counts[n, s] if c for (k, _), v in c.items() if k == key) for key in ("TP", "FP", "FN")]), 3) for n, s in runs})
    print("\nminutes, best validation F1", {k: (r["minutes"], max(h["F1"] for h in r["history"])) for k, r in runs.items()})
    print("\nD7 errors on the corrected labels:")
    for r, p, c in zip(test, runs["D", 7]["test"], counts["D", 7], strict=True):
        if c and any(k[0] != "TP" for k in c):
            gold, pred = {tuple(m) for m in r["mentions"]}, {tuple(m[:3]) for m in p if m[3] >= thresholds["D", 7]}
            show = lambda ms: " | ".join(f"{t}[{r['text'][a:b]}]" for t, a, b in sorted(ms, key=lambda m: m[1])) or "-"
            print(f"{r['id']} {r['group']} {r['text'][:140]}\n     only labelled: {show(gold - pred)}   only predicted: {show(pred - gold)}")
