"""Validate spec 0009's single-ingredient rule on the full extraction run.

Applies the spec's "Active ingredients of a label" rules and its single-ingredient test to
every `ok` row with claims in `full214780-r4-2610131822-0`. Prints the counts in
docs/spec-0009-single-ingredient-check.md and writes a seeded random sample of
single-ingredient labels for review. Run from the repo root:

    .venv/bin/python docs/spec-0009-single-ingredient-check.py RULES OUT.jsonl [N] [SEED]

RULES is `original` (the spec as of 2026-10-13; the review used N=150, SEED=9) or
`revised` (the spec as of 2026-12-07: a single ingredient is decided by rule only when the
product's name confirms it; the sample is drawn from confirmed labels). The walk is this
script's own copy of the spec's rules (the service is not built yet).
"""

import collections
import json
import random
import re
import sys

sys.path.insert(0, ".")
from engine.repositories.dsld.raw import loader as raw  # noqa: E402
from engine.repositories.dsld.runs import loader as runs  # noqa: E402
from engine.services.dsld_cleaning.service import DsldCleaningService  # noqa: E402

RUN = "data/dsld/runs/full214780-r4-2610131822-0"
NUTRITION_FACTS = {
    "Calories", "Carbohydrate", "Carbohydrate (unspecified)", "Fat (unspecified)",
    "Saturated fat", "Trans fat", "Trans fat (unspecified)", "Polyunsaturated Fat",
    "Monounsaturated Fat", "Unsaturated Fat", "Cholesterol", "Sugar",
    "Sugar (unspecified)", "Sugar Alcohol", "Fiber (unspecified)", "Protein",
    "Protein (unspecified)",
}
SOURCE_PARENTS = {"vitamin", "mineral", "enzyme"}    # nested botanicals under these are sources
normalise = DsldCleaningService._normalise


def main(rules, out, n=150, seed=9):
    revised = {"original": False, "revised": True}[rules]
    nutrition_facts = NUTRITION_FACTS | ({"Sodium"} if revised else set())
    rows = [r for r in runs.read_rows(RUN) if r["status"] == "ok" and (r["purpose"] or r["risk"])]
    counts = collections.Counter()
    claims = collections.Counter()
    by_group = collections.defaultdict(lambda: [0, 0, 0])
    singles = []
    for r in rows:
        rec = raw.load_raw(r["dsld_id"])
        full_name = rec.get("fullName") or ""
        actives, paths = walk(rec, nutrition_facts, revised)

        if revised:
            single = one_ingredient(actives)
            if single and not confirmed(actives, full_name):
                # One ingredient by structure, but the product's name does not say so: the model's.
                counts["unconfirmed"] += 1
                claims[("unconfirmed", "purpose")] += len(r["purpose"])
                claims[("unconfirmed", "risk")] += len(r["risk"])
                continue
        else:
            groups = {g for g, _ in actives}
            single = bool(actives) and len(groups) == 1 and None not in groups

        key = "single" if single else ("no_actives" if not actives else "not_single")
        counts[key] += 1
        if not single:
            claims[(key, "purpose")] += len(r["purpose"])
            claims[(key, "risk")] += len(r["risk"])
            continue

        # Per claim: one naming an other ingredient and not the ingredient is the model's.
        others = other_ingredients(rec)
        kinds = {}
        for kind in ("purpose", "risk"):
            kept = []
            for c in r[kind]:
                if revised and names_other_only(c["text"], actives, others):
                    claims[("other_named", kind)] += 1
                    continue
                kept.append(c)
            kinds[kind] = kept
            claims[("single", kind)] += len(kept)
        if not (kinds["purpose"] or kinds["risk"]):
            continue
        if len(actives) > 1:
            paths.add("same_group")
        path = "+".join(sorted(paths)) or "plain"
        counts[("path", path)] += 1
        group = actives[0][0]
        g = by_group[group]
        g[0] += 1
        g[1] += len(kinds["purpose"])
        g[2] += len(kinds["risk"])
        singles.append((path, r, rec, group, actives, kinds))

    print("labels with claims:", len(rows))
    for k in ("single", "unconfirmed", "not_single", "no_actives"):
        print(f"  {k}: {counts[k]} labels, {claims[(k, 'purpose')]} purpose, {claims[(k, 'risk')]} risk")
    if revised:
        print(f"  claims on single labels naming an other ingredient, not the active: "
              f"{claims[('other_named', 'purpose')]} purpose, {claims[('other_named', 'risk')]} risk")
    print("single-ingredient labels by path:")
    for k, v in counts.most_common():
        if isinstance(k, tuple):
            print(f"  {k[1]}: {v}")
    for grp in ("Sodium", "TBD", "Calcium", "Potassium"):
        print(f"group {grp}: {by_group[grp][0]} labels, {by_group[grp][1]} purpose, {by_group[grp][2]} risk")

    rng = random.Random(seed)
    with open(out, "x", encoding="utf-8") as f:
        for path, r, rec, group, actives, kinds in rng.sample(singles, n):
            f.write(json.dumps({
                "dsld_id": r["dsld_id"], "path": path, "fullName": rec.get("fullName"),
                "ingredient": group,
                "actives": [row.get("name") for _, row in actives],
                "ingredientRows": _tree(rec["ingredientRows"] or []),
                "otheringredients": [o.get("name") for o in ((rec.get("otheringredients") or {}).get("ingredients") or [])],
                "purpose": kinds["purpose"], "risk": kinds["risk"],
            }, ensure_ascii=False) + "\n")


# Words that say how or where an ingredient comes, not which one it is; never enough to confirm.
QUALIFIERS = set("""
extract extracts powder powdered root roots leaf leaves organic certified liquid dried dry herb fruit seed seeds oil
unspecified bark flower flowers whole plant natural fresh wildcrafted prepared concentrate concentrated acid with from
standardized pure complex fiber protein total mixed various other blend combination form source raw wild harvested
juice tincture capsules tablets softgels gummies formula support strength extra super high potency free alcohol sugar
non the and for plus daily vegan kosher grade quality premium ultra advanced black green red white yellow blue purple
golden gold brown sweet common true chinese indian european american japanese korean siberian african asian mexican
english french himalayan vitamin mineral""".split())


def confirmed(actives, full_name):
    """The product's name names the ingredient: a whole term, a shared content word, or a vitamin letter.

    Words are compared singular ("Cloves" names Clove), and a term is also matched with its spaces and
    punctuation removed against a run of the name's words ("CoQ10" names "Co Q-10").
    """
    text = normalise(full_name)
    words = _content_words(full_name)
    spans = _spans(text)
    codes = {c for letter, digits in re.findall(r"\b(?:vitamin\s)?([a-ek])\s?(\d{1,2})\b", text)
             for c in (letter, letter + digits)}
    codes |= set(re.findall(r"\bvitamin ([a-ek])\b", text)) | set(re.findall(r"\b([a-ek]) vitamin\b", text))
    for group, row in actives:
        terms = [t for t in [row.get("name"), group, *(row.get("alternateNames") or [])] if t and t != "TBD"]
        for t in terms:
            n = normalise(t)
            if _names(text, t) or _content_words(t) & words:
                return True
            if len(n.replace(" ", "")) >= 4 and n.replace(" ", "") in spans:
                return True
            if any(c in codes for letter, digits in re.findall(r"\bvitamin ([a-z])\s?(\d{0,2})\b", n)
                   for c in (letter, letter + digits)):
                return True
    return False


def _content_words(t):
    return {_singular(w) for w in normalise(t or "").split()
            if len(w) >= 3 and w not in QUALIFIERS and _singular(w) not in QUALIFIERS and not w.isdigit()}


def _singular(w):
    """A plural's singular, for words of 5+ letters: berries -> berry, cloves -> clove, hips -> hips."""
    if len(w) < 5 or w.endswith("ss"):
        return w
    if w.endswith("ies"):
        return w[:-3] + "y"
    return w[:-1] if w.endswith("s") else w


def _spans(text):
    """Every run of up to four consecutive words of `text`, joined without spaces."""
    ws = text.split()
    return {"".join(ws[i:j]) for i in range(len(ws)) for j in range(i + 1, min(i + 5, len(ws) + 1))}


def walk(rec, nutrition_facts, revised=True):
    """The label's actives as (group, row), and which rules were used on the way."""
    actives, paths = [], set()
    stack = list(reversed(rec["ingredientRows"] or []))
    while stack:
        row = stack.pop()
        group = row.get("ingredientGroup")
        nested = row.get("nestedRows") or []
        if group in nutrition_facts:
            paths.add("nutrition_facts_dropped")
            continue
        if group == "Header":
            paths.add("header")
            stack.extend(reversed(nested))
            continue
        if row.get("category") == "blend" or "Blend" in (group or ""):
            if nested:
                paths.add("blend_expanded")
                stack.extend(reversed(nested))
            else:
                actives.append((None, row))
            continue
        actives.append((group, row))
        if revised and row.get("category") not in SOURCE_PARENTS:
            herbs = {x.get("ingredientGroup") for x in nested if x.get("category") == "botanical"}
            if len(herbs - {None, group}) >= 2:
                # Two or more other herbs under one row: a blend DSLD did not mark.
                paths.add("unmarked_blend")
                stack.extend(reversed(nested))
    return actives, paths


def one_ingredient(actives):
    """The revised rule's structural test: all actives share one identity."""
    ids = {_identity(g, row) for g, row in actives}
    return bool(actives) and len(ids) == 1 and None not in ids


def other_ingredients(rec):
    """The record's other ingredients and their forms, as rows."""
    return [x for o in ((rec.get("otheringredients") or {}).get("ingredients") or [])
            for x in [o, *(o.get("forms") or [])]]


def names_other_only(claim_text, actives, others):
    """The claim names an other ingredient (4+ characters) and none of the actives' terms."""
    text = normalise(claim_text)
    terms = [t for g, row in actives for t in _terms(row) if t != "TBD"]
    return not any(_names(text, t) for t in terms) and any(
        _names(text, t, 4) for o in others for t in _terms(o))


def _identity(group, row):
    """One ingredient's identity: its group without case, spaces or hyphens; a TBD row by name."""
    if group is None:
        return None
    if group == "TBD":
        return "TBD:" + normalise(row.get("name") or "")
    return re.sub(r"[^a-z0-9]", "", group.lower())


def _terms(row):
    return [t for t in [row.get("name"), row.get("ingredientGroup"), *(row.get("alternateNames") or [])] if t]


def _names(text, name, min_len=3):
    n = normalise(name or "")
    return len(n) >= min_len and re.search(rf"\b{re.escape(n)}\b", text) is not None


def _tree(rows):
    return [f"{x.get('name')} [{x.get('category')}|{x.get('ingredientGroup')}]"
            + (f" > {_tree(x['nestedRows'])}" if x.get("nestedRows") else "") for x in rows]


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], *(int(a) for a in sys.argv[3:]))
