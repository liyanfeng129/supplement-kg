"""Review of spec 0015's full run: 4,000 random texts read by Claude, 200 of them by the user.

    .venv/bin/python docs/spec-0015-review.py draw RUN_DIR       # -> RUN_DIR/review/sample.jsonl
    .venv/bin/python docs/spec-0015-review.py sheets RUN_DIR DIR # the 4,000 with the model's marks inline, to read
    .venv/bin/python docs/spec-0015-review.py score RUN_DIR      # checks changes.txt and prints the rates
    .venv/bin/python docs/spec-0015-review.py cases RUN_DIR      # -> RUN_DIR/review/cases.json, 200 for web/target_review
    .venv/bin/python docs/spec-0015-review.py user RUN_DIR       # the user's answers so far

changes.txt holds Claude's review, one line per text that is not right as the model left it:
"NNNN -F span;+C span;~F span": - a wrong mark, + a missed target, ~ a mark that is arguable and kept.
"""
import collections
import json
import random
import re
import runpy
import sys
from pathlib import Path

import pandas as pd

stage, RUN, *rest = sys.argv[1:]
RUN = Path(RUN)
OUT = RUN / "review"
OUT.mkdir(exist_ok=True)
jsonl = lambda p: [json.loads(l) for l in open(p, encoding="utf-8")]
SEED = 20261227

if stage == "draw":
    table = pd.read_csv(RUN / "texts.csv", keep_default_na=False)
    norm = lambda s: " ".join(re.findall(r"\w+", s.lower()))
    ner = Path("data/claim_targets/ner3000")
    seen = {norm(r["text"]) for p in (ner / "dataset.jsonl", *(ner / f"round{n}/{s}.jsonl" for n in (2, 4) for s in ("test", "added")))
            for r in jsonl(p)}
    fresh = table[[norm(t) not in seen for t in table.text]]
    print(len(table), "texts,", len(table) - len(fresh), "left out: labelled before")
    drawn = fresh.sample(4000, random_state=SEED)
    mentions = {r["text_id"]: r["mentions"] for r in jsonl(RUN / "mentions.jsonl")}
    with open(OUT / "sample.jsonl", "w", encoding="utf-8") as f:
        for i, r in enumerate(drawn.itertuples()):
            f.write(json.dumps({"id": f"{i:04d}", "text_id": r.text_id, "source": r.source, "section": r.section, "text": r.text,
                                "claims": int(r.claims), "model": [[m["type"], m["start"], m["end"]] for m in mentions[r.text_id] if m["confident"]]},
                               ensure_ascii=False) + "\n")
    print(drawn.groupby(["source", "section"]).size().to_string())

if stage == "sheets":
    out, part, size, n = Path(rest[0]), [], 0, 0
    for r in [*jsonl(OUT / "sample.jsonl"), None]:
        if r is None or size > 27000:
            (out / f"sheet{n:02d}.txt").write_text("\n".join(part))
            part, size, n = [], 0, n + 1
        if r:
            t, at, line = r["text"], 0, ""
            for type_, a, b in r["model"]:
                line, at = line + t[at:a] + f"[{type_} {t[a:b]}]", b
            part.append(f"{r['id']}{'R' if r['section'] == 'risk' else ''} {line}{t[at:]}")
            size += len(part[-1]) + 1
    print(n, "sheets")

if stage in ("score", "cases", "user"):
    sys.argv = ["ner-3000-round2.py", "none"]
    locate = runpy.run_path("docs/ner-3000-round2.py")["locate"]
    rows = jsonl(OUT / "sample.jsonl")
    changes, bad = {}, []
    for line in (OUT / "changes.txt").read_text(encoding="utf-8").splitlines():
        id_, _, ops = line.partition(" ")
        assert id_ not in changes, f"{id_} twice"
        changes[id_] = [(o[0], o[1], o[3:]) for o in ops.split(";")]
    assert not set(changes) - {r["id"] for r in rows}
    for r in rows:
        t, marks, arguable = r["text"], {tuple(m) for m in r["model"]}, set()
        for sign, type_, span in changes.get(r["id"], []):
            hit = {m for m in marks if m[0] == type_ and t[m[1]:m[2]].lower() == span.lower()}
            if sign in "-~" and not hit:
                bad.append((r["id"], sign, type_, span, "is no mark of the model"))
            if sign == "-":
                marks -= hit
            if sign == "~":
                arguable |= hit
        for sign, type_, span in changes.get(r["id"], []):
            if sign == "+":
                if span.lower() not in t.lower():
                    bad.append((r["id"], sign, type_, span, "is not in the text"))
                    continue
                if type_ == "S" and r["section"] != "risk":
                    bad.append((r["id"], sign, type_, span, "is a substance in a purpose text"))
                new = [m for m in locate(t, [(type_, span)]) if not any(k[1] < m[2] and m[1] < k[2] for k in marks)]
                if not new:
                    bad.append((r["id"], sign, type_, span, "is marked already"))
                marks |= set(new)
        r["reviewed"] = [list(m) for m in sorted(marks, key=lambda m: m[1])]
        r["arguable"] = [list(m) for m in sorted(arguable, key=lambda m: m[1])]
    print(len(rows), "texts,", len(changes), "with a remark; problems:", *bad, sep="\n")

if stage == "score":
    n = collections.defaultdict(collections.Counter)
    for r in rows:
        a, b = {tuple(m) for m in r["model"]}, {tuple(m) for m in r["reviewed"]}
        near = {m for m in a - b if any(m[0] == k[0] and m[1] < k[2] and k[1] < m[2] for k in b - a)}
        for type_ in ("CFPS", "C", "F", "P", "S"):
            for part in ("all", r["source"], f"{r['source']} {r['section']}"):
                n[part, type_].update(right=sum(m[0] in type_ for m in a & b), wrong=sum(m[0] in type_ for m in a - b),
                                      edge=sum(m[0] in type_ for m in near), missed=sum(m[0] in type_ for m in b - a))
        n["texts", ""].update(right=a == b, total=1)
    for (part, type_), c in n.items():
        if type_ and c["right"] + c["missed"]:
            print(f"{part:20}{type_:5} right {c['right']:5} wrong {c['wrong']:4} (only the edge {c['edge']:3}) missed {c['missed']:4}"
                  f" | precision {c['right'] / max(c['right'] + c['wrong'], 1):.3f} recall {c['right'] / (c['right'] + c['missed']):.3f}")
    print(dict(n["texts", ""]))

if stage == "cases":
    drawn = random.Random(SEED).sample(rows, 200)
    cases = [{"case_id": r["id"], "group": f"{r['source'].split('_')[0]} {r['section']}", "text": r["text"], "claims": r["claims"],
              "reviewed": r["reviewed"], "model": r["model"], "arguable": r["arguable"]} for r in drawn]
    (OUT / "cases.json").write_text(json.dumps({"cases": cases}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(cases), "cases,", sum(c["reviewed"] != c["model"] for c in cases), "changed by Claude,",
          sum(bool(c["arguable"]) for c in cases), "with an arguable mark,", collections.Counter(c["group"] for c in cases))

if stage == "user":
    answers = json.loads((OUT / "reviews.json").read_text(encoding="utf-8")) if (OUT / "reviews.json").exists() else {}
    print(len(answers), "of 200 answered", collections.Counter(a["answer"] for a in answers.values()))
    for r in rows:
        a = answers.get(r["id"])
        if a and (a["answer"] != "right" or a["note"]):
            print(r["id"], a["answer"], "|", r["text"], "|", [f"{t}:{r['text'][x:y]}" for t, x, y in r["reviewed"]], "|", a["note"])
