"""Spec 0010: the cases for the user's review of NHP sentence attribution (after the build, 2026-12-09).

Writes data/nhp_claim_review/cases.json; `web/nhp_claim_review/server.py` serves it. Each case is one
kept NHP sentence with its product, the product's NHP ingredients, the whole Purpose or Risk text, and
the ingredient(s) `attribute_nhp` gave it. Claude's reading is shown only after the user answers. The sets:

- si_purpose: 20 random single_ingredient purpose sentences (NHP has no product-name check, unlike spec 0009)
- si_risk:    20 random single_ingredient risk sentences (the general-caution question)
- named:      10 random named_in_claim sentences, purpose or risk (spec 0009's rule)
- split:      10 random named_in_claim purpose sentences cut from a `;` list (spec 0010 Q17, Q19)

The first three were drawn on 2026-12-09 (seed 20261210) and are kept by id in READING. A fourth set, sentences
named only after a `;`, was replaced by `split` when the user's first answers led to Q17; its two answers are kept in
`reviews_round1_semi.json`. `split` is drawn here (seed 20261211) from the sentences Q17 and Q19 create (redrawn after Q19).

    .venv/bin/python docs/spec-0010-review-cases.py [--print]

`--print` writes the drawn cases to stdout without Claude's reading, for reading them.
"""

import collections
import json
import random
import sys
from pathlib import Path

from engine.repositories.idisk.loader import read_release
from nhp_before_0019 import attributions

OUT = Path("data/nhp_claim_review")

# Claude's reading of the drawn cases (2026-12-09), made knowing the attribution: (answer, note).
# answer: yes = a purpose/risk of that ingredient; general = true of the product but not about the
# ingredient (a general caution or a non-claim); no = wrong ingredient or not a claim; unsure.
READING = {
    "si_purpose": {
    "nhp:DSP061454:purpose:0": ("yes", ""),
    "nhp:DSP042021:purpose:4": ("yes", ""),
    "nhp:DSP022521:purpose:3": ("yes", ""),
    "nhp:DSP036315:purpose:5": ("yes", ""),
    "nhp:DSP034967:purpose:1": ("yes", ""),
    "nhp:DSP018339:purpose:0": ("yes", "the first part of a `;` list, cut by Q17"),
    "nhp:DSP050820:purpose:0": ("yes", ""),
    "nhp:DSP011366:purpose:0": ("yes", ""),
    "nhp:DSP030626:purpose:1": ("yes", ""),
    "nhp:DSP023037:purpose:1": ("yes", ""),
    "nhp:DSP021417:purpose:2": ("yes", ""),
    "nhp:DSP007908:purpose:2": ("yes", ""),
    "nhp:DSP059111:purpose:0": ("no", "seal oil, but the row is iDISK's catch-all 'oil' DSI (known limit)"),
    "nhp:DSP026711:purpose:0": ("yes", ""),
    "nhp:DSP041317:purpose:1": ("no", "seal oil, but the row is iDISK's catch-all 'oil' DSI (known limit)"),
    "nhp:DSP052688:purpose:1": ("yes", ""),
    "nhp:DSP010085:purpose:0": ("yes", "right ingredient, but French: 'des' alone is too little for the French detector"),
    "nhp:DSP047474:purpose:1": ("yes", "a melatonin product; iDISK's DSI name reads 'ethoxy' for 'methoxy'"),
    "nhp:DSP069245:purpose:1": ("yes", ""),
    "nhp:DSP049327:purpose:1": ("yes", ""),
    },
    "si_risk": {
    # si_risk: "consult ... if pregnant/medication" boilerplate read as general; a "do not use" contraindication
    # or a condition tied to what the ingredient does read as yes
    "nhp:DSP020269:risk:0": ("yes", "the diabetic part is about the enzyme; pregnant/nursing part is boilerplate"),
    "nhp:DSP052909:risk:0": ("general", "consult-if-pregnant boilerplate"),
    "nhp:DSP064218:risk:1": ("general", "consult-if-on-medication boilerplate"),
    "nhp:DSP067740:risk:4": ("yes", "a 'do not use' contraindication, set per ingredient by the monograph"),
    "nhp:DSP006749:risk:6": ("yes", "a 'do not use' contraindication"),
    "nhp:DSP059045:risk:0": ("yes", "astragalus stimulates the immune system"),
    "nhp:DSP065304:risk:0": ("general", "consult-if-pregnant boilerplate"),
    "nhp:DSP007424:risk:2": ("general", "a use instruction for a topical antifungal"),
    "nhp:DSP028054:risk:2": ("general", "consult-if-pregnant boilerplate"),
    "nhp:DSP054978:risk:54": ("no", "a fragment of a longer passage, not a risk on its own (screen = check)"),
    "nhp:DSP012354:risk:2": ("yes", "heat on a methyl salicylate patch"),
    "nhp:DSP039773:risk:34": ("yes", "iodine and the thyroid"),
    "nhp:DSP045029:risk:5": ("yes", "a side effect"),
    "nhp:DSP056026:risk:3": ("yes", "bulk fibre and intestinal blockage"),
    "nhp:DSP000699:risk:5": ("yes", "allergy to arnica"),
    "nhp:DSP045258:risk:3": ("yes", "allergy to the plant itself"),
    "nhp:DSP066897:risk:4": ("yes", "a monograph caution for celery seed"),
    "nhp:DSP045131:risk:13": ("no", "a cantharidin product whose row is iDISK's head-word DSI 'anhydride'"),
    "nhp:DSP037851:risk:6": ("no", "a storage instruction, not a risk (screen = check)"),
    "nhp:DSP050714:risk:2": ("yes", "an L. reuteri product whose DSI is 'reuterin'"),
    },
    "named": {
    "nhp:DSP064793:risk:7": ("yes", "caffeine's caution; guarana, a caffeine source in the product, is a candidate (Q20)"),
    "nhp:DSP014654:purpose:1": ("yes", ""),
    "nhp:DSP009526:risk:16": ("yes", ""),
    "nhp:DSP037543:risk:3": ("yes", "nicotinic acid is niacin"),
    "nhp:DSP018640:purpose:13": ("yes", "vitamin D not matched: the product's row is 'Vitamin D3'"),
    "nhp:DSP066660:purpose:15": ("yes", ""),
    "nhp:DSP024423:risk:7": ("yes", "a folate risk; B12, its object, is a candidate since Q20"),
    "nhp:DSP008248:purpose:2": ("yes", "vitamin D not matched: the product's row is 'Vitamin D3'"),
    "nhp:DSP018466:risk:6": ("yes", ""),
    "nhp:DSP011562:purpose:11": ("yes", ""),
    },
    "split": {
    "nhp:DSP051803:purpose:10": ("yes", ""),
    "nhp:DSP028004:purpose:1": ("yes", "calcium is the object, left open as a candidate"),
    "nhp:DSP017130:purpose:6": ("yes", "caffeine"),
    "nhp:DSP046090:purpose:7": ("yes", "continues 'Vitamin C helps …; helps in the development of bones …'"),
    "nhp:DSP046090:purpose:10": ("yes", ""),
    "nhp:DSP049924:purpose:17": ("yes", "continues 'Zinc: Helps in connective tissue formation; helps …'"),
    "nhp:DSP049944:purpose:8": ("yes", "continues 'Pantothenic Acid helps the body to metabolize …'"),
    "nhp:DSP021175:purpose:3": ("yes", "continues 'Vitamin D helps: in the absorption …; in …'"),
    "nhp:DSP033243:purpose:10": ("yes", ""),
    "nhp:DSP049946:purpose:10": ("yes", ""),
    },
}


def main():
    release = read_release()
    out = attributions()
    dsp = {e.idisk_id: e for e in release.entities if e.type == "DSP"}
    dsi = {e.idisk_id: e for e in release.entities if e.type == "DSI"}
    product_dsis = collections.defaultdict(list)
    for r in release.relations:
        if r.type == "has_ingredient" and "NHP" in r.source and r.end not in product_dsis[r.start]:
            product_dsis[r.start].append(r.end)

    def from_semicolon(a):
        # A purpose sentence Q17 cut out of a `;` list: the Purpose text has a `;` right before or after it.
        body = " ".join(dsp[a.dsp_id].columns["Purpose"].split())
        text = " ".join(a.text.split())
        at = body.find(text)
        return at >= 0 and (body[:at].rstrip().endswith(";") or body[at + len(text):].lstrip().startswith(";"))

    by_id = {f"nhp:{a.dsp_id}:{a.kind}:{a.index}": a for a in out}
    missing = [k for reading in READING.values() for k in reading if k not in by_id]
    assert not missing, f"cases gone from the output: {missing}"
    split_pool = [a for a in out if a.kind == "purpose" and a.basis == "named_in_claim" and from_semicolon(a)]
    picked = [(set_name, by_id[k]) for set_name, reading in READING.items() for k in reading if set_name != "split"]
    picked += [("split", a) for a in random.Random(20261211).sample(split_pool, 10)]

    # Each product's kept sentences per kind, in order, so the page can show the text as it was cut.
    sentences = collections.defaultdict(list)
    for a in out:
        sentences[(a.dsp_id, a.kind)].append([a.index, a.text])

    cases = []
    for set_name, a in picked:
        p = dsp[a.dsp_id]
        case_id = f"nhp:{a.dsp_id}:{a.kind}:{a.index}"
        cases.append({
            "case_id": case_id, "set": set_name, "dsp_id": a.dsp_id, "nhp_id": p.columns["NHP_ID"],
            "product": p.name, "product_ingredients": [dsi[d].name for d in product_dsis[a.dsp_id]],
            "kind": a.kind, "section_text": p.columns["Purpose" if a.kind == "purpose" else "Risk"],
            "index": a.index, "section_sentences": sentences[(a.dsp_id, a.kind)],
            "text": a.text, "screen": a.screen, "basis": a.basis,
            "ingredients": [d.name for d in a.ingredients], "open": a.open,
            "candidates": [d.name for d in a.candidates],
            "claude": READING[set_name].get(case_id, ("", ""))[0],
            "claude_note": READING[set_name].get(case_id, ("", ""))[1],
        })
    print(len(split_pool), "sentences in the split pool;", collections.Counter(c["set"] for c in cases), file=sys.stderr)

    if "--print" in sys.argv:
        for c in cases:
            print(f"\n== {c['case_id']}  [{c['set']}]  {c['product']}")
            print(f"   product ingredients: {c['product_ingredients']}")
            print(f"   {c['kind']}: {c['text']!r}")
            print(f"   -> {c['basis']} {c['ingredients']} open={c['open']} candidates={c['candidates']} screen={c['screen']}")
        return

    missing = [c["case_id"] for c in cases if c["case_id"] not in READING[c["set"]]]
    assert not missing, f"no Claude reading for {missing}"
    random.Random(7).shuffle(cases)  # mix the sets so the order does not tell which one a case is from
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "cases.json", "w", encoding="utf-8") as f:
        json.dump({"built_by": "docs/spec-0010-review-cases.py", "cases": cases}, f, ensure_ascii=False, indent=1)
    print(len(cases), "cases written to", OUT / "cases.json")


if __name__ == "__main__":
    main()
