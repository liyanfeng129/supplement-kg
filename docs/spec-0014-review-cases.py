"""Spec 0014: the cases for the user's review of the label question (spec 0014 Q-C, acceptance 5).

Writes attribution_check/review/cases.json under the run; `web/attribution_review/server.py` serves it.
Each case is the prompt the model saw (round 2's `cases.jsonl` body, which the full run's prompts equal
word for word), Qwen's answer and Claude's reading, shown only after the user answers. The sets:

- full_yes:    30 random full-run labels Qwen answered `yes` (seed 20261209)
- full_notyes: the 11 labels not answered `yes` in a random 100 of the full run (same seed)
- full_cluster: 3 labels standing for the miss clusters named in spec 0014's full-run paragraph
- round2:      the 20 round-2 labels whose reference is not `yes` or where Qwen differs from it

    .venv/bin/python docs/spec-0014-review-cases.py
"""

import collections
import json
import random
from pathlib import Path

RUN = Path("data/dsld/runs/full214780-r4-2610131822-0/attribution_check")
FULL, ROUND2, OUT = RUN / "full", RUN / "round2", RUN / "review"

# Claude's reading of the full-run sample (2026-12-09), made knowing Qwen's answer.
FULL_READING = {
    312790: ("unsure", "proprietary blend row (RiceFiberRx, pectin, methylcellulose, rice bran)"),
    285722: ("yes", "nobiletin is a constituent of Citrus aurantium peel"),
    31715: ("yes", "brand name, collagen is the only row"),
    301635: ("yes", "Niu Bang Zi is pinyin for burdock seed"),
    63016: ("no", "prompt rule: 'fiber + probiotic' is a mixture"),
    199632: ("no", "casein shake; Potassium is a panel line"),
    332665: ("unsure", "Crominex 3+ chromium with Capros and Shilajit nested"),
    74719: ("no", "psyllium product; Iron is incidental"),
    183229: ("no", "tart cherry juice; Iron is incidental"),
    241595: ("yes", "CBD is a constituent of the hemp extract row"),
    18992: ("no", "collagen product; Vitamin C row, collagen is an other ingredient"),
    43323: ("yes", "CBD oil whose row is hemp oil"),
    25794: ("yes", "Gokshura is the Sanskrit name of Tribulus"),
    38952: ("yes", "BioCell Collagen is a hyaluronic acid source"),
}
CLUSTER = [43323, 25794, 38952]


def main():
    claims = collections.defaultdict(list)
    for p in sorted(FULL.glob("chunk_*.jsonl")):
        for line in open(p, encoding="utf-8"):
            a = json.loads(line)
            claims[a["dsld_id"]].append(a)
    opened = sorted(d for d, cs in claims.items() if any(a["open"] == "label" for a in cs))
    yes = {d for d in opened if any(a["decided_by"] == "model" for a in claims[d])}
    rng = random.Random(20261209)  # the draw read for spec 0014's full-run paragraph
    full_yes = rng.sample(sorted(yes), 30)
    full_notyes = [d for d in rng.sample(opened, 100) if d not in yes]

    qwen = {}
    for line in open(ROUND2 / "qwen.jsonl", encoding="utf-8"):
        x = json.loads(line)
        qwen[x["case_id"]] = x["answer"]
    reference = {}
    for name in ("reference_label.json", "reference_label_holdout.json"):
        reference.update(json.load(open(ROUND2 / name, encoding="utf-8"))["cases"])
    round2 = [k for k, v in reference.items() if v["answer"] != "yes" or qwen.get(k) != v["answer"]]

    picked = {}
    for d in full_yes:
        picked[f"label:{d}"] = {"set": "full_yes", "qwen": "yes", "claude": "yes", "claude_note": ""}
    for d in full_notyes + CLUSTER:
        answer, note = FULL_READING[d]
        picked[f"label:{d}"] = {"set": "full_cluster" if d in CLUSTER else "full_notyes",
                                "qwen": "not yes", "claude": answer, "claude_note": note}
    for k in round2:
        picked[k] = {"set": "round2", "qwen": qwen.get(k), "claude": reference[k]["answer"],
                     "claude_note": reference[k]["note"]}

    cases = []
    for line in open(ROUND2 / "cases.jsonl", encoding="utf-8"):
        c = json.loads(line)
        if c["case_id"] in picked:
            cases.append({"case_id": c["case_id"], "dsld_id": c["dsld_id"], "body": c["body"], **picked[c["case_id"]]})
    missing = set(picked) - {c["case_id"] for c in cases}
    assert not missing, f"no round-2 body for {sorted(missing)}"
    random.Random(7).shuffle(cases)  # mix the sets so the order does not tell which one a case is from

    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "cases.json", "w", encoding="utf-8") as f:
        json.dump({"built_by": "docs/spec-0014-review-cases.py", "cases": cases}, f, ensure_ascii=False, indent=1)
    print(len(cases), "cases:", collections.Counter(c["set"] for c in cases))


if __name__ == "__main__":
    main()
