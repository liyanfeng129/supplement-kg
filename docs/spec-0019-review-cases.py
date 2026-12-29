"""Spec 0019: the cases for the user's review of Qwen's full run (the model screen), 2026-12-22.

Claude read two random samples of the full run on 2026-12-22, from products not read before (data/nhp_attribution_check/
qwen_claim/full/review_2026-12-22.json and review2_2026-12-22.json): 1,500 claims that the rules and Qwen keep, 500
that Qwen drops. This writes the ones that are a real judgement call to data/nhp_screen_review/cases.json, one case
per distinct text;
`web/nhp_screen_review/server.py` serves it. A text's answer holds for every claim with that text, so each case shows
how many claims and products share it. Claude's reading is shown only once the user answers.

Claude decides the rest without asking (user, 2026-12-22: do not ask what is obvious): the sets in `CLAUDE_DECIDES`,
which the reviewed list, spec 0019 or the plain text already settle, and the texts in `DECIDED`. The sets asked:

- irritation_persists: the reviewed list keeps "If irritation persists, consult …", the rules drop "if symptoms persist"
- skin_use: where not to apply it, a direction or a caution?
- other: mixed or unclear sentences
- bare_label: a bare label that names what the product does ("Antiseptic cleanser."). The user settled the
  product-type labels on the page (`USER_DECIDED`: not claims); left are the ones that name an effect

Mixed in, unmarked, to measure how often the user agrees with what Claude decided alone (user, 2026-12-22):

- check_decided: 20 random texts from those Claude decides above
- check_agreed: 20 random texts where Claude agreed with Qwen, 10 kept and 10 dropped

All cases are shuffled (seed 20261222), so the page does not tell which is which until answered.

    .venv/bin/python docs/spec-0019-review-cases.py

Needs data/nhp_attribution_check/qwen_claim/full/texts.jsonl (`docs/spec-0019-nhp-cleaning-check.py --texts`).
"""

import collections
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, ".")
from engine.repositories.idisk.loader import read_release  # noqa: E402

FULL = Path("data/nhp_attribution_check/qwen_claim/full")
OUT = Path("data/nhp_screen_review")
SETS = ("irritation_persists", "skin_use", "other", "bare_label", "check_decided", "check_agreed")
CLAUDE_DECIDES = {"kept_not_claim", "kept_arguable", "kept_badly_cut", "warning", "content_note", "specific_purpose",
                  "good_health"}
# Single texts Claude decides although their set is asked: (reading, why).
DECIDED = {
    "Avoid using 2 hours prior to or until 4 hours after taking other medications.": ("not_claim", "a direction (when to take it)"),
    "Take a few hours before or after taking other medications or health products.": ("not_claim", "a direction (when to take it)"),
    "As with all calcium supplements avoid two (2) hours prior to or until four (4) hours taking other medications.":
        ("not_claim", "a direction (when to take it)"),
    "NE PAS UTILISER D¿HUILE ESSENTIELLE NON DILUÉE.": ("not_claim", "a direction (how to use it)"),
    "Formulated for dry, sensitive skin and eczema, this non-irritating moisturizing lotion is gentle enough for daily use.":
        ("not_claim", "a description of the product"),
    "Do not use as a source of protein.": ("not_claim", "a direction"),
    "Failure to detect reduced arterial flow can result in pressure necrosis, amputation or even death.":
        ("not_claim", "about applying the bandage, a direction"),
    "See your dentist immediately. These may be signs of periodontitis, a serious form of gum disease.":
        ("badly_cut", "cut badly: points back to the sentence before (C2 misses it); a cutting fix, not a review question"),
    "Herbal Medicine as a nutritive tonic.": ("badly_cut", "a claim your list keeps whole; cut badly"),
}
# Texts the user settled while reviewing, taken off the page: (reading, why). They are not in the check pool.
LABEL = ("not_claim", "a product-type label, not a claim (user, 2026-12-22: \"Bulk Forming Laxative\")")
USER_DECIDED = {t: LABEL for t in (
    "Bulk Forming Laxative", "Bulk-forming laxative.", "Stimulant laxative.", "Antiseptic cleanser.",
    "Antiseptic Cleanser.", "Acne treatment.", "Traditional Herbal Nasal Decongestant.", "Antiseptic oral wound cleanser.",
    "Prebiotic.", "Antiseptic skin cleanser", "Antiseptic skin cleanser.", "Antacid.", "Demulcent.",
    "External pain relief medicated patch.", "Sunburn protectant.", "Sunburn protectant", "Antacid Relief.",
    "Low sodium antacid.", "A pain relieving menthol gel.", "First aid antiseptic.")}
# An action, like "Promotes bowel movements …", which the user keeps.
USER_DECIDED["Filters/screens UVA/UVB rays."] = ("claim", "states what it does, like \"Promotes bowel movements …\"")
# Texts asked in another set than the one they were read in.
ASK_IN = {"Acne treatment.": "bare_label", "Antacid Relief.": "bare_label"}
NOTE = {
    "kept_not_claim": "a direction or handling line: it states no effect on health",
    "kept_arguable": "arguable: a direction for use, or a description of the product",
    "kept_badly_cut": "a real claim, but cut badly (a fragment, or two claims in one)",
    "warning": "a warning that your reviewed list keeps in other words",
    "content_note": "a content note (alcohol, caffeine, sodium, fluoride); spec 0019 reads these as claims",
    "specific_purpose": "a specific purpose: says what it does",
    "good_health": "a general purpose in a wording your reviewed list keeps (\"… for the maintenance of good health\")",
    "irritation_persists": "your list keeps \"If irritation persists, consult …\"; the rules drop \"if symptoms persist\"",
    "skin_use": "where not to apply it: a direction for use, or a caution about the skin?",
    "bare_label": "a bare label, but it names what the product does",
    "other": "arguable",
    "check_agreed": "agrees with Qwen",
}
# Claude's notes on single cases, by text, where the set's note is not enough.
OWN = {
    "Vitamin B6 helps to prevent vitamin B6 deficiency.": "U3: a deficiency of an ingredient the product holds",
    "Ashwagandha is traditionally used in Ayurveda as Rasayana (rejuvenative tonic).":
        "a traditional use; your list keeps \"… as Rasayana (rejuvenative tonic)\"",
    "Use only if tongue is red.": "a TCM indication: a condition of the user",
    "If you experience symptoms of cognitive decline consult a health care practitioner.": "names a condition of the user",
    "Herbal Medicine as a nutritive tonic.": "your list keeps \"Traditionally used in Herbal Medicine as a nutritive tonic\"; cut badly",
    "See your dentist immediately. These may be signs of periodontitis, a serious form of gum disease.":
        "points back to the sentence before (C2 misses it)",
    "Failure to detect reduced arterial flow can result in pressure necrosis, amputation or even death.":
        "a serious risk of the bandage, but about its use",
}


def first_group(r):
    """The set and reading of a flagged row of the first sample, which was read before the sets existed."""
    kind, text, low = r["kind"], r["text"], r["text"].lower()
    if r["sample"] == "kept":
        return (("kept_badly_cut", "badly_cut") if r["badly_cut"]
                else ("kept_not_claim", "not_claim") if r["reading"] == "not_claim" else (None, None))
    if r["reading"] == "arguable":
        return ("skin_use" if kind == "risk" else "bare_label"), "unsure"
    if r["reading"] != "claim":
        return None, None
    if any(w in low for w in ("alcohol", "sodium", "caffeine", "tyramine", "xanthine")):
        return "content_note", "claim"
    if "irritation" in low and "persist" in low and "develop" not in low:
        return "irritation_persists", "unsure"
    if kind == "risk":
        return "warning", "claim"
    return ("good_health" if any(w in low for w in ("good health", "gut flora", "antioxidant")) else "specific_purpose"), "claim"


def main():
    rows = []
    for name in ("review_2026-12-22.json", "review2_2026-12-22.json"):
        for r in json.loads((FULL / name).read_text(encoding="utf-8"))["rows"]:
            rows.append(r)
    texts = {(t["kind"], t["text"]): t["ids"] for t in map(json.loads, open(FULL / "texts.jsonl", encoding="utf-8"))}
    answer = {(a["kind"], a["text"]): a["answer"]
              for a in map(json.loads, open(FULL / "answers_0fa321292124e121.jsonl", encoding="utf-8"))}
    flagged = {}
    for r in rows:
        group, reading = r.get("group"), r["reading"]
        if "group" not in r:                       # the first sample has no groups: give them by wording
            group, reading = first_group(r)
        if group:
            flagged.setdefault((r["kind"], r["text"]), (group, reading, r["id"], r["sample"]))
    release = read_release()
    entity = {e.idisk_id: e for e in release.entities}
    dsis = collections.defaultdict(list)
    for r in release.relations:
        if r.type == "has_ingredient" and "NHP" in r.source and r.end not in dsis[r.start]:
            dsis[r.start].append(r.end)
    del release

    asked, decided = {}, {}
    for (kind, text), (group, reading, cid, sample) in flagged.items():
        group = ASK_IN.get(text, group)
        if text in USER_DECIDED:
            continue
        if text in DECIDED:
            decided[kind, text] = (group, DECIDED[text][0], cid, sample, DECIDED[text][1])
        elif group in CLAUDE_DECIDES:
            decided[kind, text] = (group, reading, cid, sample, OWN.get(text, NOTE[group]))
        else:
            asked[kind, text] = (group, reading, cid, sample, OWN.get(text, NOTE[group]))
    rng = random.Random(20261222)
    for key in rng.sample(sorted(decided), 20):
        group, reading, cid, sample, note = decided[key]
        asked[key] = ("check_decided", reading, cid, sample, f"decided alone ({group}): {note}")
    agreed = {side: sorted({(r["kind"], r["text"]): r["id"] for r in rows if r["sample"] == side
                            and r.get("from") != "list" and (r["kind"], r["text"]) not in flagged}.items())
              for side in ("kept", "qwen_dropped")}
    for side, reading in (("kept", "claim"), ("qwen_dropped", "not_claim")):
        for key, cid in rng.sample(agreed[side], 10):
            asked[key] = ("check_agreed", reading, cid, side, NOTE["check_agreed"])

    cases = []
    for (kind, text), (group, reading, cid, sample, note) in asked.items():
        ids = texts.get((kind, text), [cid])
        dsp = cid.split(":")[1]
        product = entity[dsp]
        cases.append({
            "case_id": f"{kind}:{len(cases)}", "set": group, "kind": kind, "text": text, "side": sample,
            "qwen": answer.get((kind, text)), "n_claims": len(ids), "n_products": len({i.split(":")[1] for i in ids}),
            "example": cid, "product": product.name, "ingredients": [entity[d].name for d in dsis[dsp]],
            "section_text": product.columns.get("Purpose" if kind == "purpose" else "Risk") or "",
            "claude": reading, "claude_note": note})
    rng.shuffle(cases)
    for n, c in enumerate(cases):
        c["case_id"] = f"c{n + 1:03d}"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "cases.json").write_text(json.dumps({"cases": cases}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(cases)} cases:", dict(collections.Counter(c["set"] for c in cases)),
          f"\nthey stand for {sum(c['n_claims'] for c in cases)} claims")


if __name__ == "__main__":
    main()
