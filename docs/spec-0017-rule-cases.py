"""Spec 0017: the one EU review for the user (2026-12-21): the four reading rules, then the labelling questions.

Writes data/eu_rules_review/cases.json. First 25 whole claims, 5 per group, drawn at random (seed 20261222):

- r1_changed: authorised, with a health relation (rule 1). 3 where reading the claim instead of the relation changes
              the number of targets, 2 from the rest, in that order
- r1_only:    authorised, no health relation (rule 1)
- r2:         non-authorised, read through the health relation (rule 2)
- r3:         non-authorised, no health relation (rule 3)
- r4:         "not validated", left out (rule 4). It shows the triplets the claim would have given

Then the hand-picked A/B cases of data/eu_split_review/cases.json (docs/spec-0017-review-cases.py) whose text the four
rules still read. The rest of that first review is dropped.

The 3 changed claims are picked to show the rule, so r1_changed measures nothing.

    .venv/bin/python docs/spec-0017-rule-cases.py [--print]
    .venv/bin/python web/eu_split_review/server.py --review data/eu_rules_review --port 8770

Claude's view (READING) is shown only after the user answers.
"""

import contextlib
import io
import json
import random
import re
import runpy
import sys
from pathlib import Path

OUT = Path("data/eu_rules_review")
SEED = 20261222
PLAIN = ("yes", "")
READING = {
    "POL-HC-6530": ("yes", "the relation would add cell division, which has its own authorised claim"),
    "POL-HC-6427": ("yes", "the relation would add mucous membranes, which have their own authorised claim"),
    "POL-HC-6347": ("yes", "the relation would add bones, which have their own authorised claim"),
    "POL-HC-6479": PLAIN,
    "POL-HC-6389": PLAIN,
    "POL-HC-8439": PLAIN,
    "POL-HC-8472": ("target", "the second sentence is a general fact about bone density, not a claim about calcium"),
    "POL-HC-8479": ("target", "stool frequency is how it works; the effect claimed is normal bowel function"),
    "POL-HC-6236": PLAIN,
    "POL-HC-6272": PLAIN,
    "POL-HC-6808": ("yes", "recovery, muscle breakdown and protein metabolism are lost, but EFSA gave no verdict on them here"),
    "POL-HC-8291": PLAIN,
    "POL-HC-6986": PLAIN,
    "POL-HC-7499": ("yes", "mental and cognitive performance is lost, but EFSA gave no verdict on it here"),
    "POL-HC-8155": PLAIN,
    "POL-HC-8509": PLAIN,
    "POL-HC-6256": PLAIN,
    "POL-HC-8475": ("subject", "the claim is about a fat-free yogurt with added vitamin D, not about the live cultures alone"),
    "POL-HC-8420": PLAIN,
    "POL-HC-6287": ("yes", "the sentence cutter broke the brand name at its dots, but the triplets are not affected"),
    "POL-HC-8051": PLAIN,
    "POL-HC-6755": PLAIN,
    "POL-HC-6721": PLAIN,
    "POL-HC-7442": PLAIN,
    "POL-HC-6758": PLAIN,
}

with contextlib.redirect_stdout(io.StringIO()):
    split = runpy.run_path("docs/spec-0017-eu-split.py")
claims, objects, text_id = split["claims"], split["objects"], split["text_id"]


def reads(r, texts):
    """The statements with the targets and contexts of each."""
    out = []
    for text in texts:
        targets, populations, why = split["parse"](objects[text_id[text]], text)
        out.append({"text": text, "no_target": {"mechanism": "a mechanism, not a health target",
                                                "foreign": "not in English"}.get(why, why),
                    "targets": [{"type": k, "span": s, "effect": split["effect"](r["claim_type"], text) if k == "C" else None}
                                for k, s in targets] + [{"type": "P", "span": s, "effect": None} for s in populations]})
    return out


groups = {"r1_changed": [], "r1_same": [], "r1_only": [], "r2": [], "r3": [], "r4": []}
for code, r in claims.items():
    hr = re.sub(r"\s+", " ", r["health_relation"]).strip()
    read, texts = split["read_texts"](r)
    if r["claim_status"] == "Authorised" and hr:
        n = [len({t["span"] for x in reads(r, ts) for t in x["targets"] if t["type"] != "P"}) for ts in (texts, [hr])]
        group = "r1_changed" if n[0] != n[1] else "r1_same"
    elif r["claim_status"] == "Authorised":
        group = "r1_only"
    elif r["claim_status"] == "Revoked":
        continue
    else:
        group = {"health_relation": "r2", "claim": "r3", "not_validated": "r4"}[read]
    groups[group].append(code)

rng = random.Random(SEED)
drawn = [("r1_changed", c) for c in rng.sample(groups["r1_changed"], 3) + rng.sample(groups["r1_same"], 2)]
drawn += [(g, c) for g in ("r1_only", "r2", "r3", "r4") for c in rng.sample(groups[g], 5)]

dsi = split["dsi"]
cases = []
for group, code in drawn:
    r = claims[code]
    name = re.sub(r"\s+", " ", split["html"].unescape(re.sub(r"<[^>]+>", "", r["nutrient_subst_food_no_html"]))
                  .replace("\xa0", " ")).strip()
    read, texts = split["read_texts"](r)
    if group == "r4":
        texts = [re.sub(r"\s+", " ", s) for s in split["statements"](r["claim"])]
    subjects = [(s, split["link"](s)) for s in split["subjects_of"](split["subject_by_name"][name])]
    cases.append({"case_id": f"rule:{code}", "kind": "rule", "set": group, "code": code, "claim_type": r["claim_type"],
                  "status": r["claim_status"], "substance": name, "read": read, "claim": r["claim"].strip(),
                  "relation": re.sub(r"\s+", " ", r["health_relation"]).strip(), "reads": reads(r, texts),
                  "reason": re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r["reasons_of_non_authorisation"])).strip(),
                  "subjects": [{"name": s, "dsi": i, "dsi_name": dsi[i].name if i else None} for s, i in subjects]})

if "--print" in sys.argv:
    print({g: len(c) for g, c in groups.items()})
    for c in cases:
        print("\n" + c["set"], c["code"], c["status"], c["claim_type"], "|", c["substance"][:300], "|", [(s["name"], s["dsi_name"]) for s in c["subjects"]])
        print("   relation:", c["relation"], "\n   claim:", c["claim"][:900])
        for x in c["reads"]:
            print("   ->", x["text"][:200], "=>", [(t["type"], t["span"], t["effect"]) for t in x["targets"]], x["no_target"] or "")
    sys.exit()

for c in cases:
    c["claude"], c["claude_note"] = READING[c["code"]]
still_read = {text for r in claims.values() for text in split["read_texts"](r)[1]}
first = json.loads(Path("data/eu_split_review/cases.json").read_text(encoding="utf-8"))["cases"]
cases += [c for c in first if c["kind"] == "compare" and re.sub(r"\s+", " ", c["text"]).strip() in still_read]

OUT.mkdir(parents=True, exist_ok=True)
(OUT / "cases.json").write_text(json.dumps({"seed": SEED, "cases": cases}, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{len(cases)} cases -> {OUT / 'cases.json'}")
