"""Round 2 of the claim target NER: more training texts like round 1's errors, a fresh test set.

Report: docs/reports/2026-12-21-claim-target-ner.md, section "Round 2". Round 1 is notebook 22.
Data in data/claim_targets/ner3000/round2/. Stages, in order:

    .venv/bin/python docs/ner-3000-round2.py errors    # round 1's errors on its 600 test texts (GPU, 30 s)
    .venv/bin/python docs/ner-3000-round2.py similar   # pool texts that hold an error's phrase -> added.jsonl
    .venv/bin/python docs/ner-3000-round2.py draw      # a fresh test set -> test.jsonl
    .venv/bin/python docs/ner-3000-round2.py train     # trains the three training sets, two seeds (GPU, ~1 h)
    .venv/bin/python docs/ner-3000-round2.py score     # tables for the report

added.jsonl and test.jsonl are labelled in round2/labels/ in notebook 22's line format. corrections.txt there
overrides round 1 labels of the old test texts that turned out wrong; the round 1 label files stay as they were,
so notebook 22 still gives round 1's numbers.
"""
import collections
import json
import random
import re
import sys
import time
import warnings
from pathlib import Path

import pandas as pd

warnings.filterwarnings("ignore")

DATA = Path("data/claim_targets/ner3000")
OUT = DATA / "round2"
BASE = "/var/tmp/ge74wan/hf_cache/gliner-biomed-large-v1.0"
LABELS = {"condition": "C", "body function": "F", "population": "P", "substance": "S"}
NAME = {t: label for label, t in LABELS.items()}
TYPES = {"C": "condition", "F": "function", "P": "population", "S": "substance"}
TEST_SIZES = {"dsld_purpose": 180, "dsld_risk": 120, "nhp_purpose": 120, "nhp_risk": 120, "eu": 60}
PER_ERROR = 6                       # similar texts drawn per error phrase
words = lambda s: frozenset(re.findall(r"[a-z]+", s.lower()))


def locate(text, spans):
    """Notebook 22's locate: (type, start, end) of every occurrence of each span, without those inside a longer one."""
    low, found = text.lower(), set()
    for type_, span in spans:
        s = re.escape(span.lower())
        hits = [m.span() for m in re.finditer(rf"(?<!\w){s}(?!\w)", low)] or [m.span() for m in re.finditer(s, low)]
        assert hits, (span, text)
        found |= {(type_, a, b) for a, b in hits}
    return sorted((m for m in found if not any(o[1:] != m[1:] and o[1] <= m[1] and m[2] <= o[2] for o in found)),
                  key=lambda m: m[1])


def read_labels(path, prefix):
    """{id: [(type, span)]} from one label file of notebook 22's format."""
    out = {}
    for line in path.read_text().splitlines():
        number, _, rest = line.partition(" ")
        out[f"{prefix}:{number}"] = [] if rest == "-" else [
            (part[0], span) for part in rest.split(";") for span in part[2:].split("|")]
    return out


def score(rows, predictions, threshold=0.0, overlap=False):
    """Notebook 22's score: TP, FP, FN and rates per type and for all types."""
    n = {t: collections.Counter() for t in [*TYPES, "all"]}
    for r, predicted in zip(rows, predictions):
        for t in TYPES:
            gold = [tuple(m[1:]) for m in r["mentions"] if m[0] == t]
            found = [(a, b) for u, a, b, s in predicted if u == t and s >= threshold]
            left, tp = list(gold), 0
            for a, b in found:
                hit = next((g for g in left if (a < g[1] and g[0] < b if overlap else (a, b) == g)), None)
                if hit:
                    left.remove(hit)
                    tp += 1
            for key in (t, "all"):
                n[key].update(TP=tp, FP=len(found) - tp, FN=len(left))
    out = pd.DataFrame(n).T.reindex(columns=["TP", "FP", "FN"]).fillna(0).astype(int)
    out["precision"] = out.TP / (out.TP + out.FP).clip(lower=1)
    out["recall"] = out.TP / (out.TP + out.FN).clip(lower=1)
    out["F1"] = 2 * out.TP / (2 * out.TP + out.FP + out.FN).clip(lower=1)
    return out.rename(index=TYPES)


def predict(model, rows):
    """Every mention scored 0.05 or more, substances outside risk texts dropped (notebook 22)."""
    out = model.inference([r["text"] for r in rows], list(LABELS), threshold=0.05, batch_size=16)
    return [[(LABELS[e["label"]], e["start"], e["end"], e["score"]) for e in entities
             if LABELS[e["label"]] != "S" or "risk" in r["group"]] for r, entities in zip(rows, out)]


GRID = [round(0.05 * i, 2) for i in range(2, 19)]
best_threshold = lambda rows, predictions: max(GRID, key=lambda t: score(rows, predictions, t).F1["all"])
round1 = [json.loads(l) for l in open(DATA / "dataset.jsonl", encoding="utf-8")]
stage = sys.argv[1]

if stage == "errors":
    from gliner import GLiNER
    test = [r for r in round1 if r["split"] == "test"]
    model = GLiNER.from_pretrained(str(DATA / "model"), load_tokenizer=True, map_location="cuda")
    errors = []
    for r, predicted in zip(test, predict(model, test)):
        gold = {tuple(m) for m in r["mentions"]}
        pred = {p[:3] for p in predicted if p[3] >= 0.8}
        if gold == pred:
            continue
        errors.append({"id": r["id"], "group": r["group"], "text": r["text"],
                       "only_labelled": [[t, r["text"][a:b]] for t, a, b in sorted(gold - pred, key=lambda m: m[1])],
                       "only_predicted": [[t, r["text"][a:b]] for t, a, b in sorted(pred - gold, key=lambda m: m[1])]})
    OUT.mkdir(exist_ok=True)
    (OUT / "errors.jsonl").write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in errors))
    print(len(errors), "test texts with an error")

if stage in ("similar", "draw"):
    pool = pd.read_csv("data/claim_targets/texts.csv", keep_default_na=False)
    pool["group"] = ["eu" if s == "EU_register" else f"{s.lower()}_{k}" for s, k in zip(pool.source, pool.section)]
    pool = pool[pool.text.str.len().between(3, 700)].sort_values("text")
    kept = [words(r["text"]) for r in round1]
    if (OUT / "added.jsonl").exists():
        kept += [words(json.loads(l)["text"]) for l in open(OUT / "added.jsonl", encoding="utf-8")]
    new = lambda w: w and not any(len(w & k) >= 0.8 * len(w | k) for k in kept)

if stage == "similar":
    # one regex per round 1 test text with an error, written by Claude from the error (queries.tsv);
    # up to PER_ERROR matching texts, from the error's own group first
    rng, added = random.Random(20261222), []
    for line in (OUT / "queries.tsv").read_text().splitlines():
        error_id, pattern = line.split("\t")
        group = error_id.split(":")[0]
        hits = pool[pool.text.str.contains(pattern, case=False, regex=True)]
        same = list(hits[hits.group == group].itertuples(index=False))
        other = list(hits[hits.group != group].itertuples(index=False))
        rng.shuffle(same)
        rng.shuffle(other)
        n = 0
        for r in same + other:
            w = words(r.text)
            if n == PER_ERROR:
                break
            if not new(w):
                continue
            kept.append(w)
            added.append({"id": f"added:{len(added):03d}", "group": r.group, "text_id": r.text_id, "text": r.text,
                          "claims": int(r.claims), "like": error_id})
            n += 1
        print(f"{error_id:18} {len(hits):6} matches, {n} taken")
    (OUT / "added.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in added))
    print(len(added), "texts to label")

if stage == "draw":
    # notebook 22's draw, sized as round 1's test set, away from every labelled text (round 1 and added)
    rng, drawn = random.Random(20261223), []
    for group, size in TEST_SIZES.items():
        rows = list(pool[pool.group == group][["text_id", "text", "claims"]].itertuples(index=False))
        rng.shuffle(rows)
        n = 0
        for r in rows:
            w = words(r.text)
            if not new(w):
                continue
            kept.append(w)
            drawn.append({"id": f"test:{len(drawn):03d}", "group": group, "text_id": r.text_id, "text": r.text, "claims": int(r.claims)})
            n += 1
            if n == size:
                break
    (OUT / "test.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in drawn))
    print(len(drawn), "texts to label")


def labelled(name):
    """Rows of round2/<name>.jsonl with their mentions located."""
    rows = [json.loads(l) for l in open(OUT / f"{name}.jsonl", encoding="utf-8")]
    labels = read_labels(OUT / "labels" / f"{name}.txt", name)
    for r in rows:
        r["mentions"] = [list(m) for m in locate(r["text"], labels[r["id"]])]
    return rows


if stage in ("train", "score"):
    corrections = read_labels(OUT / "labels" / "corrections.txt", "x")
    corrections = {k.split(":", 1)[1]: v for k, v in corrections.items()}
    old_test = [dict(r) for r in round1 if r["split"] == "test"]
    for r in old_test:
        if r["id"] in corrections:
            r["mentions"] = [list(m) for m in locate(r["text"], corrections[r["id"]])]
    val = [r for r in round1 if r["split"] == "val"]
    test, added = labelled("test"), labelled("added")
    SETS = {"A": [r for r in round1 if r["split"] == "train"]}          # round 1's training set
    SETS["B"] = SETS["A"] + old_test                                     # + round 1's test set, corrected
    SETS["C"] = SETS["B"] + added                                        # + the texts like its errors
    SEEDS = (7, 8)

if stage == "train":
    import torch
    from gliner import GLiNER
    from gliner.training import Trainer
    from transformers import TrainerCallback

    (OUT / "preds").mkdir(exist_ok=True)
    for name, rows in SETS.items():
        for seed in SEEDS:
            path = OUT / "preds" / f"{name}_{seed}.json"
            if path.exists():
                continue
            torch.manual_seed(seed)
            model = GLiNER.from_pretrained(BASE, load_tokenizer=True, map_location="cuda")

            def to_gliner(r):
                words_ = list(model.data_processor.words_splitter(r["text"]))
                first, last = {w[1]: i for i, w in enumerate(words_)}, {w[2]: i for i, w in enumerate(words_)}
                return {"tokenized_text": [w[0] for w in words_], "ner_labels": list(LABELS),
                        "ner": [[first[a], last[b], NAME[t]] for t, a, b in r["mentions"] if a in first and b in last]}

            class KeepBest(TrainerCallback):
                f1, state, history = -1, None, []

                def on_epoch_end(self, args, state, control, **kwargs):
                    p = predict(model, val)
                    t = best_threshold(val, p)
                    s = score(val, p, t)
                    self.history.append({"epoch": round(state.epoch), "threshold": t, "F1": round(float(s.F1["all"]), 3)})
                    print(name, seed, self.history[-1], flush=True)
                    if s.F1["all"] > self.f1:
                        self.f1, self.state = s.F1["all"], {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
                    model.train()

            args = model.create_training_args(
                output_dir="/tmp/claude-4203444/s/628963600778/scratchpad/ner-round2", learning_rate=1e-5, others_lr=5e-5,
                weight_decay=0.01, others_weight_decay=0.01, focal_loss_alpha=0.75, focal_loss_gamma=2,
                lr_scheduler_type="cosine", warmup_ratio=0.1, per_device_train_batch_size=8, num_train_epochs=6,
                max_steps=-1, save_strategy="no", bf16=True, logging_steps=50, seed=seed, disable_tqdm=True)
            keep, start = KeepBest(), time.time()
            keep.history = []
            Trainer(model=model, args=args, train_dataset=[to_gliner(r) for r in rows],
                    data_collator=model._create_data_collator(),
                    processing_class=model.data_processor.transformer_tokenizer, callbacks=[keep]).train()
            model.load_state_dict(keep.state)
            if (name, seed) == ("C", 7):
                model.save_pretrained(OUT / "model")
            path.write_text(json.dumps({"texts": len(rows), "minutes": round((time.time() - start) / 60, 1),
                                        "history": keep.history, "val": predict(model, val), "test": predict(model, test)}))
            print(name, seed, "done", flush=True)
            del model
            torch.cuda.empty_cache()

if stage == "score":
    runs = {(n, s): json.loads((OUT / "preds" / f"{n}_{s}.json").read_text()) for n in SETS for s in SEEDS}
    for run in runs.values():
        run["threshold"] = best_threshold(val, run["val"])
    pick = lambda run, where: [run["test"][i] for i in where]
    everything = list(range(len(test)))

    def mean_table(name, where=everything, overlap=False):
        """Exact (or overlap) scores on the picked test texts, summed counts averaged over the seeds."""
        tables = [score([test[i] for i in where], pick(runs[name, s], where), runs[name, s]["threshold"], overlap) for s in SEEDS]
        out = sum(t[["TP", "FP", "FN"]] for t in tables) / len(SEEDS)
        out["precision"] = out.TP / (out.TP + out.FP).clip(lower=1)
        out["recall"] = out.TP / (out.TP + out.FN).clip(lower=1)
        out["F1"] = 2 * out.TP / (2 * out.TP + out.FP + out.FN).clip(lower=1)
        return out

    print("training texts:", {n: len(r) for n, r in SETS.items()}, "| test texts:", len(test))
    print({f"{n}{s}": (r["threshold"], r["minutes"], max(h["F1"] for h in r["history"])) for (n, s), r in runs.items()},
          "(threshold from validation, minutes, best validation F1)")
    print("\nexact match on the new test set, mean of seeds", SEEDS)
    print(pd.concat({n: mean_table(n) for n in SETS}, names=["set", "type"]).round(3))
    print("\nF1 per seed:", {f"{n}{s}": round(score(test, r["test"], r["threshold"]).F1["all"], 3) for (n, s), r in runs.items()})
    print("\noverlap F1:", {n: mean_table(n, overlap=True).F1.round(3).to_dict() for n in SETS})

    # paired bootstrap over test texts: per text TP/FP/FN of each run, resampled together
    def counts(run):
        out = []
        for r, p in zip(test, run["test"]):
            gold = {tuple(m) for m in r["mentions"]}
            pred = {tuple(q[:3]) for q in p if q[3] >= run["threshold"]}
            out.append({t: (len({m for m in gold & pred if m[0] == t}), len({m for m in pred - gold if m[0] == t}),
                            len({m for m in gold - pred if m[0] == t})) for t in TYPES})
        return out
    per_text = {k: counts(r) for k, r in runs.items()}

    def f1(name, sample, t=None):
        tp = fp = fn = 0
        for s in SEEDS:
            for i in sample:
                for u, (a, b, c) in per_text[name, s][i].items():
                    if t in (None, u):
                        tp, fp, fn = tp + a, fp + b, fn + c
        return 2 * tp / max(2 * tp + fp + fn, 1)
    rng = random.Random(1)
    draws = [rng.choices(everything, k=len(test)) for _ in range(1000)]
    print("\nF1 difference, 95% interval from resampling the test texts 1,000 times (seeds pooled)")
    for a, b in (("B", "A"), ("C", "B"), ("C", "A")):
        for t in (None, *TYPES):
            d = sorted(f1(a, x, t) - f1(b, x, t) for x in draws)
            print(f"  {a}-{b} {TYPES.get(t, 'all'):10} {f1(a, everything, t) - f1(b, everything, t):+.3f}  [{d[25]:+.3f}, {d[974]:+.3f}]")

    print("\nF1 by source:")
    print(pd.DataFrame({g: {"texts": sum(r["group"] == g for r in test),
                            **{n: round(mean_table(n, [i for i, r in enumerate(test) if r["group"] == g]).F1["all"], 3) for n in SETS}}
                        for g in TEST_SIZES}).T)

    patterns = [line.split("\t")[1] for line in (OUT / "queries.tsv").read_text().splitlines()]
    like = [i for i, r in enumerate(test) if any(re.search(p, r["text"], re.I) for p in patterns)]
    rest = [i for i in everything if i not in like]
    print(f"\nF1 on new test texts matching one of the error patterns ({len(like)}) and the others ({len(rest)}):")
    print(pd.DataFrame({n: {"matching": round(mean_table(n, like).F1["all"], 3), "others": round(mean_table(n, rest).F1["all"], 3)} for n in SETS}))

    print("\nrecall by whether the mention's wording and type occur in the training set:")
    out = {}
    for n in SETS:
        seen = {(t, r["text"][a:b].lower()) for r in SETS[n] for t, a, b in r["mentions"]}
        for s in SEEDS:
            run = runs[n, s]
            for r, p in zip(test, run["test"]):
                right = {tuple(q[:3]) for q in p if q[3] >= run["threshold"]}
                for m in r["mentions"]:
                    key = (n, TYPES[m[0]], "seen" if (m[0], r["text"][m[1]:m[2]].lower()) in seen else "new")
                    out.setdefault(key, [0, 0])
                    out[key][0] += 1
                    out[key][1] += tuple(m) in right
    print(pd.DataFrame([{"set": n, "type": t, "wording": w, "mentions": c[0] // len(SEEDS), "recall": round(c[1] / c[0], 3)}
                        for (n, t, w), c in sorted(out.items())]).pivot_table(index=["type", "wording"], columns="set",
                                                                              values=["mentions", "recall"]))

    FINE = [round(0.02 * i, 2) for i in range(5, 50)]
    print("\nat the 0.95 bar (lowest threshold reaching 0.95 exact precision on validation, at least 10 returned):")
    for (n, s), run in runs.items():
        vals = {t: score(val, run["val"], t) for t in FINE}
        row = {}
        for name in TYPES.values():
            ok = [t for t in FINE if vals[t].precision[name] >= 0.95 and vals[t].TP[name] + vals[t].FP[name] >= 10]
            if ok:
                x = score(test, run["test"], ok[0]).loc[name]
                row[name] = f"t {ok[0]}  P {x.precision:.3f}  R {x.recall:.3f}"
            else:
                row[name] = "not reached"
        print(f"  {n}{s}", row)

    run = runs["C", 7]
    print("\nC7 errors on the new test set:")
    for r, p in zip(test, run["test"]):
        gold, pred = {tuple(m) for m in r["mentions"]}, {tuple(q[:3]) for q in p if q[3] >= run["threshold"]}
        if gold != pred:
            s = lambda ms: " | ".join(f"{t}[{r['text'][a:b]}]" for t, a, b in sorted(ms, key=lambda m: m[1])) or "-"
            print(f"{r['id']} {r['group']:12} {r['text'][:150]}\n     only labelled: {s(gold - pred)}   only predicted: {s(pred - gold)}")
