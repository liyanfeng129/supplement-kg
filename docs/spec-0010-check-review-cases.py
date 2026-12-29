"""Spec 0010 Q21: the cases for the user's review of NHP products, one product at a time, every claim shown.

History: spec 0010 Q22 withdrew Q21 on 2026-12-12. The code this used is in data/nhp_attribution_check/q21_code/.

Writes data/nhp_attribution_check/review/cases.json; serve it with

    .venv/bin/python web/attribution_review/server.py --review data/nhp_attribution_check/review

Each case is one NHP product in spec 0014's label layout (product name, its one DSI as the ingredient row with
its NHP names, every kept Purpose and Risk sentence, the DSI as active ingredient), the question being spec
0014's: is the product this ingredient, so that every claim is about it? Qwen's answer and Claude's reading are
shown only after the user answers. The sets:

- nhp_yes:    30 random products Qwen answered yes in the sample (docs/spec-0010-check-run.py --sample)
- nhp_notyes: the 18 sample products Qwen did not answer yes
- nhp_rule:   20 products the name rule confirms, no model (the first 20 of the 200 Claude read on 2026-12-12
              that keep a sentence)

Claude's readings of the sample are docs/spec-0010-check-sample.py's, made blind before the model's answers.

    .venv/bin/python docs/spec-0010-check-review-cases.py
"""

import importlib.util
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, ".")
from engine.repositories.idisk.loader import read_release  # noqa: E402
from nhp_before_0019 import attributions  # noqa: E402

OUT = Path("data/nhp_attribution_check")
SEED = 20261212

# The first 24 of the 200 name-confirmed products Claude read (2026-12-12), with the reading; the first 20
# that keep a sentence are used.
RULE_READING = {
    "DSP036277": ("yes", ""), "DSP039963": ("yes", ""),
    "DSP037922": ("no", "the DSI 'oil' is a merged node (seal, algal, palm, pumpkin seed oil ...)"),
    "DSP017700": ("yes", "lutein, under its chemical name"), "DSP024708": ("yes", ""), "DSP061473": ("yes", ""),
    "DSP069271": ("yes", ""), "DSP002454": ("yes", ""), "DSP014988": ("yes", ""), "DSP021782": ("yes", ""),
    "DSP044698": ("yes", ""), "DSP058124": ("yes", ""), "DSP033262": ("yes", ""), "DSP062080": ("yes", ""),
    "DSP046084": ("yes", ""), "DSP038873": ("yes", ""), "DSP017525": ("yes", ""), "DSP064561": ("yes", ""),
    "DSP054184": ("yes", "skullcap; the DSI also carries a Baical skullcap name"),
    "DSP070284": ("yes", "ribose, under its chemical name"),
    "DSP061976": ("yes", ""), "DSP054167": ("yes", ""), "DSP036041": ("yes", ""),
    "DSP042520": ("no", "Lac caninum (dog's milk) linked to Lac vaccinum (cow's milk)"),
}


# A plain name for each DSI of the cases, written by Claude (2026-12-12, not from iDISK): many DSIs carry only a
# Latin, pinyin or chemical name. Shown to the user beside iDISK's own name; Qwen did not see it. Where iDISK
# merged substances into one DSI, the plain name says so.
PLAIN = {
    "DSI000044": "Coenzyme Q10 (ubiquinone)",
    "DSI000599": "Celery",
    "DSI000341": "Reishi mushroom (Ling Zhi)",
    "DSI000172": "Beta-carotene (iDISK also files astaxanthin here)",
    "DSI000945": "Spatholobus stem (Chinese herb Ji Xue Teng)",
    "DSI000036": "Milk thistle",
    "DSI000446": "Melatonin",
    "DSI000958": "Large-leaf gentian root (Chinese herb Qin Jiao)",
    "DSI000163": "D-ribose (a sugar)",
    "DSI000209": "Black cohosh",
    "DSI002859": "Fluoride (stannous fluoride)",
    "DSI004236": "Chamomile",
    "DSI002390": "Evening primrose oil",
    "DSI000176": "Iron",
    "DSI001009": "Sodium fluoride",
    "DSI001436": "Hydroquinone (iDISK also files resveratrol here)",
    "DSI001834": "Wild pansy (heartsease)",
    "DSI000855": "Arjuna tree bark",
    "DSI000073": "Ginkgo (Chinese: Bai Guo)",
    "DSI000551": "Pancreatic (digestive) enzymes",
    "DSI000171": "Lutein",
    "DSI000046": "Tea plant (green or black tea)",
    "DSI000228": "Propolis (bee glue)",
    "DSI000194": "Acai berry",
    "DSI000056": "Fish oil",
    "DSI000332": "Codonopsis root (Chinese herb Dang Shen)",
    "DSI001508": "'Rhizoma' only means rootstock; iDISK files several Chinese herbs here (Bai Zhu, Tian Nan Xing, ...)",
    "DSI000433": "Melatonin (iDISK names it acetamide)",
    "DSI000108": "Skullcap",
    "DSI000353": "Chlorella (a green alga)",
    "DSI000097": "Peppermint",
    "DSI000405": "Camu camu (a fruit)",
    "DSI002001": "European pennyroyal (a mint)",
    "DSI000427": "Aluminum chlorohydrate (an antiperspirant salt)",
    "DSI000270": "Sodium (iDISK also files sodium chloride, i.e. salt or saline, here)",
    "DSI000871": "Black currant",
    "DSI000043": "American ginseng",
    "DSI000000": "Saw palmetto",
    "DSI000773": "Spirulina (a blue-green alga)",
    "DSI000621": "Alcohol (ethanol)",
    "DSI000830": "Dioscorea hypoglauca, a yam (Chinese herb Bi Xie)",
    "DSI000023": "Mugwort",
    "DSI000636": "Sabadilla (a plant used in homeopathy)",
    "DSI000060": "Chili pepper (cayenne)",
    "DSI000061": "Chromium (a mineral)",
    "DSI001823": "Kadsura pepper stem (Chinese herb Hai Feng Teng)",
    "DSI000170": "Siberian ginseng (eleuthero)",
    "DSI001106": "Aluminum sulfate (iDISK also files potassium alum here)",
    "DSI000300": "Chitosan (iDISK names it 2-deoxy-d-glucose)",
    "DSI000187": "Vitamin C (ascorbic acid)",
    "DSI000084": "Licorice (Chinese: Gan Cao)",
    "DSI000041": "Vitamin C",
    "DSI000269": "Conjugated linoleic acid (CLA)",
    "DSI000254": "Titanium dioxide (a sunscreen mineral)",
    "DSI001942": "Xylitol (iDISK names it pentol)",
    "DSI002369": "White birch",
    "DSI000483": "'oil': iDISK files seal oil and algal oil here",
}


def main():
    spec = importlib.util.spec_from_file_location("sample", "docs/spec-0010-check-sample.py")
    sample = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sample)
    answers = json.loads((OUT / "sample" / "answers.json").read_text(encoding="utf-8"))

    release = read_release()
    entities = {e.idisk_id: e for e in release.entities}
    sentences = {}
    for a in attributions():
        sentences.setdefault(a.dsp_id, []).append(a)

    yes = sorted(d for d, a in answers.items() if a == "yes")
    picked = [("nhp_yes", d, "yes", sample.READING[d]) for d in random.Random(SEED).sample(yes, 30)]
    picked += [("nhp_notyes", d, "not yes", sample.READING[d]) for d, a in sorted(answers.items()) if a != "yes"]
    picked += [("nhp_rule", d, None, reading) for d, reading in RULE_READING.items() if d in sentences][:20]

    cases = []
    for set_name, dsp_id, qwen, (claude, note) in picked:
        ss = sentences[dsp_id]
        dsi = next(a.candidates[0] if a.open == "label" else a.ingredients[0] for a in ss
                   if a.open == "label" or a.basis == "single_ingredient")
        also, seen = [], {dsi.name.lower()}
        for x in (entities[dsi.dsi_id].columns.get("NHP_Name") or "").split("|"):
            if x.strip() and x.strip().lower() not in seen:
                seen.add(x.strip().lower())
                also.append(x.strip())
        body = (f"Product name: {entities[dsp_id].name}\nIngredient rows:\n"
                f"  - {dsi.name} ({'also called: ' + ', '.join(also) + '; ' if also else ''}group: {dsi.name})"
                f"\nOther ingredients: not listed\nClaims:\n"
                + "\n".join(f"  - {'P' if a.kind == 'purpose' else 'R'}: {a.text}"
                            for kind in ("purpose", "risk") for a in ss if a.kind == kind)
                + f"\nActive ingredient: {dsi.name} (group: {dsi.name})")
        cases.append({"case_id": f"nhp:{dsp_id}", "dsld_id": dsp_id, "body": body, "set": set_name,
                      "ingredient": {"plain": PLAIN[dsi.dsi_id], "name": dsi.name, "also": also},
                      "company": entities[dsp_id].columns.get("Company_Name") or "",
                      "qwen": qwen, "claude": claude, "claude_note": note})

    random.Random(7).shuffle(cases)  # mix the sets so the order does not tell which one a case is from
    (OUT / "review").mkdir(parents=True, exist_ok=True)
    with open(OUT / "review" / "cases.json", "w", encoding="utf-8") as f:
        json.dump({"built_by": "docs/spec-0010-check-review-cases.py", "cases": cases}, f, ensure_ascii=False, indent=1)
    print(len(cases), "cases written;", {s: sum(c["set"] == s for c in cases) for s in ("nhp_yes", "nhp_notyes", "nhp_rule")})


if __name__ == "__main__":
    main()
