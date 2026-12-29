"""Spec 0017: the cases for the user's review of the EU hand split (2026-12-21).

Writes data/eu_split_review/cases.json; `web/eu_split_review/server.py` serves it. Claude's view is shown only
after the user answers. Two kinds of case, five sets:

check: is Claude's split right?
- claims: 20 random statements, 10 from authorised and 10 from non-authorised claims (seed 20261221), with the
          triplets they give. Statements not in English are left out.
- names:  10 random substance names: 5 split into several subjects, 5 renamed to one subject (same seed)

compare: two splits of one text side by side, without saying which one is in the data now
- whole:   12 coordinations, split or kept whole
- method:  6 "X by doing Y" texts, label Y too or only X
- agent:   5 texts about bacteria, toxins or metals, a condition or no target
- context: 4 texts with a context that is not labelled now
- natural: 3 texts, keep or drop "natural"

The compare cases were picked by hand, to show each open rule on different texts, so their answers settle a rule and
measure nothing. Only the check sets are random.

    .venv/bin/python docs/spec-0017-review-cases.py [--print]

It runs docs/spec-0017-eu-split.py first, so the cases show the labels as they are now. `--print` writes the drawn
check cases to stdout, for reading them.
"""

import contextlib
import io
import json
import random
import runpy
import sys
from pathlib import Path

OUT = Path("data/eu_split_review")
SEED = 20261221

# Claude's reading of the drawn check cases: (answer, note).
READING = {
    "claim:eu:757557:1": ("yes", "only the disease; high cholesterol is the risk factor it restates"),
    "claim:eu:758005:0": ("yes", ""),
    "claim:eu:767037:0": ("yes", "the first target stays whole: 'absorption' alone would lose its meaning"),
    "claim:eu:757933:0": ("yes", "stays whole: 'growth' alone would lose the bone"),
    "claim:eu:762949:0": ("yes", ""),
    "claim:eu:762985:0": ("yes", ""),
    "claim:eu:760997:0": ("yes", ""),
    "claim:eu:757729:0": ("yes", ""),
    "claim:eu:762197:0": ("yes", ""),
    "claim:eu:763585:0": ("yes", ""),
    "claim:eu:838145:0": ("subject", "a brand of lycopene: the subject should be Lycopene, which would link to iDISK"),
    "claim:eu:2660586:0": ("yes", ""),
    "claim:eu:817669:0": ("yes", "the mussel is named by its Latin name elsewhere (Perna canaliculus), which links to iDISK"),
    "claim:eu:819793:2": ("yes", "a vague target, but it is what the text says"),
    "claim:eu:788797:0": ("target", "microorganisms are not a condition someone has; I would now give no target"),
    "claim:eu:833605:0": ("yes", ""),
    "claim:eu:776017:0": ("yes", ""),
    "claim:eu:780265:0": ("yes", ""),
    "claim:eu:818749:2": ("yes", ""),
    "claim:eu:810541:0": ("yes", ""),
    "name:S9": ("yes", ""),
    "name:S880": ("yes", "the long list of foods is kept as one class"),
    "name:S569": ("yes", ""),
    "name:S678": ("yes", ""),
    "name:S387": ("yes", ""),
    "name:S402": ("yes", "Italian for dimethyl sulfone, the same substance as methylsulfonylmethane (MSM)"),
    "name:S206": ("yes", ""),
    "name:S386": ("yes", "the plant's Latin name; 'extract' is lost"),
    "name:S803": ("yes", ""),
    "name:S400": ("yes", "the diet becomes the food"),
}

# text id -> (set, the other split, which one Claude would choose: "now" or "other", why)
COMPARE = {
    "T1224": ("whole", "F:formation of hair; F:nails", "other", "both parts make sense alone"),
    "T1159": ("whole", "F:teeth; F:gums", "other", "both parts make sense alone"),
    "T186": ("whole", "F:cognitive; F:neurological function", "other", "'cognitive' can still be read as cognitive function"),
    "T1156": ("whole", "F:throat; F:mouth", "other", "both parts make sense alone"),
    "T191": ("whole", "F:formation of red blood cells; F:haemoglobin", "other", "both parts make sense alone"),
    "T1012": ("whole", "F:function of the heart; F:blood vessels", "other", "both parts make sense alone"),
    "T80": ("whole", "F:growth; F:development of bone; P:children", "now", "'growth' alone would lose the bone"),
    "T1345": ("whole", "F:structure; F:elasticity of the skin", "now", "'structure' alone means nothing"),
    "T240": ("whole", "F:protein; F:glycogen metabolism", "now", "'protein' alone reads as the substance"),
    "T115": ("whole", "F:brain development; F:function", "now", "'function' alone means nothing"),
    "T365": ("whole", "F:intestinal environment; F:functionality", "now", "'functionality' alone means nothing"),
    "T1478": ("whole", "C:subthreshold; C:mild anxiety", "now", "'subthreshold' alone means nothing"),
    "T1464": ("method", "F:bowel function", "other", "stool frequency is how it works, not the claimed benefit"),
    "T231": ("method", "F:tooth mineralisation", "other", "the second part is how the first is reached"),
    "T17": ("method", "F:gut health", "other", "the second part is how the first is reached"),
    "T1295": ("method", "F:immune system; F:levels of glutathione; P:athletes", "now", "glutathione is how it works"),
    "T449": ("method", "F:intestinal flora; F:levels of beneficial or healthy bacteria", "now", "it says the same thing twice"),
    "T1394": ("method", "F:joint function", "other", "C-reactive protein is how it works"),
    "T290": ("agent", "-", "other", "microorganisms are not a disease, symptom or deficiency"),
    "T971": ("agent", "-", "other", "bacteria are not a disease, symptom or deficiency"),
    "T1330": ("agent", "-", "other", "a metal is not a disease, symptom or deficiency"),
    "T1501": ("agent", "-", "other", "a bacterial load is not a disease, symptom or deficiency"),
    "T87": ("agent", "-", "other", "bacteria sticking to a wall is a mechanism"),
    "T157": ("context", "F:water absorption; P:during exercise", "other", "the claim only holds during exercise"),
    "T386": ("context", "F:physical performance; P:during short-term high-intensity exercise", "other",
             "the claim only holds during that exercise"),
    "T205": ("context", "F:body weight; P:after weight loss", "other", "the claim only holds after weight loss"),
    "T67": ("context", "F:body's defence; P:during the cold season", "other", "'during the pollen season' is labelled elsewhere"),
    "T416": ("natural", "F:defences", "now", "'natural defences' is a fixed phrase"),
    "T123": ("natural", "F:intestinal microflora", "other", "'natural' adds nothing here"),
    "T981": ("natural", "F:immunity", "now", "'natural immunity' is a fixed phrase"),
}

# What the two splits of a compare case stand for: (the one in the data now, the other).
MEANING = {"whole": ("kept whole", "split"), "agent": ("a condition", "no target"),
           "context": ("context left out", "context labelled"), "natural": ("'natural' kept", "'natural' dropped")}

with contextlib.redirect_stdout(io.StringIO()):
    split = runpy.run_path("docs/spec-0017-eu-split.py")
texts, objects, names = split["texts"], split["objects"], split["names"]
claims, link, dsi, subjects_of = split["claims"], split["link"], split["dsi"], split["subjects_of"]


def subject_items(sid):
    """The subjects of one substance name, each with the iDISK ingredient it links to."""
    return [{"name": s, "dsi": link(s), "dsi_name": dsi[link(s)].name if link(s) else None} for s in subjects_of(sid)]


def target_items(answer, claim_type, text):
    """One objects.tsv answer as a list of targets and contexts; empty when there is no target."""
    if answer.startswith("-"):
        return []
    out = []
    for item in answer.split(";"):
        kind, span = (x.strip() for x in item.split(":", 1))
        out.append({"type": kind, "span": span, "relation": {"F": "supports", "C": "is_effective_for"}.get(kind),
                    "effect": split["effect"](claim_type, text) if kind == "C" else None})
    return out


# Every statement of every claim, in register order.
items = []
for code, r in claims.items():
    name = split["re"].sub(r"\s+", " ", split["html"].unescape(split["re"].sub(
        r"<[^>]+>", "", r["nutrient_subst_food_no_html"])).replace("\xa0", " ")).strip()
    hr = r["health_relation"].strip()
    from_relation = bool(hr) and hr != "not validated"
    sts = [hr] if from_relation else split["statements"](r["claim"])
    for index, st in enumerate(split["re"].sub(r"\s+", " ", s) for s in sts):
        items.append({"claim_id": f"eu:{int(float(r['policy_item_id']))}:{index}", "code": code,
                      "claim_type": r["claim_type"], "status": r["claim_status"], "text": st,
                      "from_relation": from_relation, "claim": r["claim"].strip(), "tid": split["text_id"][st],
                      "substance": name, "sid": split["subject_by_name"][name]})


def base(item, set_name):
    return {k: item[k] for k in ("claim_id", "code", "claim_type", "status", "text", "from_relation", "claim",
                                 "substance")} | {"set": set_name, "subjects": subject_items(item["sid"])}


rng = random.Random(SEED)
cases = []
english = [x for x in items if objects[x["tid"]] != "-foreign"]
for status in ("Authorised", "Non-authorised"):
    for x in rng.sample([x for x in english if x["status"] == status], 10):
        answer = objects[x["tid"]]
        cases.append(base(x, "claims") | {
            "case_id": f"claim:{x['claim_id']}", "kind": "check",
            "targets": target_items(answer, x["claim_type"], x["text"]),
            "no_target": {"-": "no health target in it", "-mechanism": "a mechanism, not a health target"}.get(answer)})

changed = [s for s in names if s in split["split_subjects"]]
for group in ([s for s in changed if len(subjects_of(s)) > 1], [s for s in changed if len(subjects_of(s)) == 1]):
    for sid in rng.sample(group, 5):
        cases.append({"case_id": f"name:{sid}", "kind": "check", "set": "names", "substance": names[sid],
                      "subjects": subject_items(sid), "n_claims": sum(x["sid"] == sid for x in items if x["claim_id"].endswith(":0"))})

if "--print" in sys.argv:
    for c in cases:
        print(c["case_id"], "|", c.get("status", ""), c.get("claim_type", ""), "|", c["substance"][:400])
        print("    subjects:", [(s["name"], s["dsi_name"]) for s in c["subjects"]])
        if c["set"] == "claims":
            print("    text:", c["text"], "\n    targets:", [(t["type"], t["span"], t["effect"]) for t in c["targets"]], c["no_target"] or "")
    sys.exit()

for c in cases:
    c["claude"], c["claude_note"] = READING[c["case_id"]]

for tid, (set_name, other, choice, why) in COMPARE.items():
    x = next(x for x in items if x["tid"] == tid)
    now, alt = (target_items(a, x["claim_type"], x["text"]) for a in (objects[tid], other))
    for t in alt:
        assert split["fold"](t["span"]) in split["fold"](x["text"]), (tid, t["span"])
    if set_name == "method":
        meaning = ("X and Y", "only X") if len(now) > len(alt) else ("only X", "X and Y")
    else:
        meaning = MEANING[set_name]
    now_is_a = rng.random() < 0.5
    cases.append(base(x, set_name) | {
        "case_id": f"compare:{tid}", "kind": "compare", "a": now if now_is_a else alt, "b": alt if now_is_a else now,
        "now": "a" if now_is_a else "b", "claude": "a" if (choice == "now") == now_is_a else "b", "claude_note": why,
        "a_means": meaning[0 if now_is_a else 1], "b_means": meaning[1 if now_is_a else 0]})

OUT.mkdir(parents=True, exist_ok=True)
(OUT / "cases.json").write_text(json.dumps({"seed": SEED, "cases": cases}, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{len(cases)} cases -> {OUT / 'cases.json'}")
