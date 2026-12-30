"""Measure the user's decisions of 2026-12-22 and 2026-12-27 (spec 0019, "Decision rules") on the full release.

Lays the rules over the claims the word rules and Qwen's saved answers leave, reviewed list included, and prints what
each rule touches, what is left, and how Claude's readings of 2026-12-22 come out. Nothing is written.
`--sample RULE ...` prints 60 random sentences a rule touches. About a minute:

    .venv/bin/python docs/spec-0019-decisions-check.py [--sample RULE ...]

Needs `docs/spec-0019-nhp-cleaning-check.py --texts` and the answers of `docs/spec-0019-qwen-check.py full`.
"""

import collections
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, ".")
from nhp_before_0019 import attributions  # noqa: E402
from engine.services.nhp_cleaning.service import _FRENCH_ACCENT, _FRENCH_WORDS  # noqa: E402

FULL = Path("data/nhp_attribution_check/qwen_claim/full")
ANSWERS = FULL / "answers_0fa321292124e121.jsonl"

# A purpose for good health is a claim, whatever Qwen says.
GOOD_HEALTH = re.compile(r"(maint\w*|support\w*|promot\w*) (of |for )?(a |your |overall |general |good )*health\b"
                         r"|good health")
# A caution: a risk in which every word is generic, so it names no target. One specific word ("pregnant", "alcohol",
# "effectiveness") keeps the sentence.
GENERIC = set("""
a about after all an and any are as at be been before beyond by currently daily day days directed dosage dosages dose
doses except exceed first few following for four from had have health healthcare care heath hour hours if in instructed
is it longer medical month months more must not no of on one only or other otherwise people period periods persons
practitioner practitioners prior product products professional professionals provider recommended seek should six
stated suggested taking take taken than the their these this three time times to twelve two under unless until up use
used users using week weeks when while with within without year years you your do does doctor doctors physician
physicians consult consulting consultation contact ask speak advice advised advise discontinue stop consuming consume
consumption continued continuous prolonged extended long term avoid serving servings label maximum number amount
medication medications medicine medicines drug drugs prescription prescribed nonprescription non over counter
condition conditions problem problems concerns serious major existing pre preexisting specific suffer suffering
supplement supplements dietary natural persist persists persisting worsen worsens symptom symptoms continue continues
capsule capsules tablet tablets pill pills also another either both starting treatment supervision
chronic circumstances combination concomitantly consecutive continuously contraindicated diagnosed disease diseases
duration especially exceeded exceeding formulation herb herbal herbs high higher large least minutes notice
nutritional occasional oral orally per presently qualified recur recurs remedy separately seven short simultaneously
tcm
""".split())
PERSISTS = {"irritation", "irratation", "skin", "s"}                       # "If skin irritation persists, consult ..."
AGE = re.compile(r"\b(under|over) \d+( years?)?( of|$| consult| do| unless)|\d+ years? (and|or) (under|over)")   # names a population
# A bare product type: only these words, at least one of them a type.
TYPE = set("antacid laxative cleanser decongestant prebiotic demulcent patch protectant gel antiseptic".split())
TYPE_WORDS = TYPE | set("""a an the acne aid bulk external first forming herbal low medicated menthol nasal oral pain
relief relieving skin sodium stimulant sunburn traditional treatment wound""".split())


def decide(kind, text):
    """(what the decisions say about a sentence, the rule), or (None, None)."""
    lower = text.lower()
    words = sum(bool(w.search(lower)) for w in _FRENCH_WORDS)
    if words >= 2 or (words and _FRENCH_ACCENT.search(lower)):             # French, as spec 0010 finds it
        return "drop", "french"
    key = " ".join(re.sub(r"[^a-z0-9]+", " ", lower).split())
    tokens = {w for w in key.split() if not w.isdigit()}
    if kind == "purpose":
        if tokens <= TYPE_WORDS and (tokens & TYPE or key == "acne treatment"):
            return "drop", "product type"
        return ("keep", "good health") if GOOD_HEALTH.search(key) else (None, None)
    if tokens <= GENERIC and not AGE.search(key):
        return "drop", "caution"
    if tokens <= GENERIC | PERSISTS and re.search(r"irr[ia]tation (persist|continue|worsen)", key):
        return "drop", "irritation persists"
    return None, None


def read_lines(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


if __name__ == "__main__":
    claims = {f"nhp:{c.dsp_id}:{c.kind}:{c.index}": c for c in attributions()}
    answer = {(r["kind"], r["text"]): r["answer"] for r in read_lines(ANSWERS)}
    rows = [(i, c.kind, " ".join(c.text.split()), "list") for i, c in claims.items() if c.screen == "checklist"]
    rows += [(i, t["kind"], t["text"], answer.get((t["kind"], t["text"])))
             for t in read_lines(FULL / "texts.jsonl") for i in t["ids"]]
    ruled = {k: decide(*k) for k in {(kind, text) for _, kind, text, _ in rows}}

    if sys.argv[1:2] == ["--sample"]:
        for rule in sys.argv[2:]:
            for dropped in (False, True):
                hits = sorted({(k, t) for _, k, t, a in rows if ruled[k, t][1] == rule and (a == "not_claim") == dropped})
                print(f"\n{rule}, {'Qwen dropped' if dropped else 'kept so far'}: {len(hits)} distinct")
                for k, t in random.Random(20261227).sample(hits, min(60, len(hits))):
                    print("-", t[:230])
        sys.exit()

    kept, touched = [], collections.Counter()
    for i, kind, text, a in rows:
        says, rule = ruled[kind, text]
        by_qwen = a != "not_claim"
        final = by_qwen if says is None else says == "keep"
        if final != by_qwen:
            touched[rule, kind, "list" if a == "list" else "other"] += 1
        if final:
            kept.append((i, kind))
    n = collections.Counter
    print(f"today {len(claims)} {dict(n(c.kind for c in claims.values()))}")
    print(f"after the word rules {len(rows)} {dict(n(r[1] for r in rows))}")
    print(f"after Qwen {sum(r[3] != 'not_claim' for r in rows)} {dict(n(r[1] for r in rows if r[3] != 'not_claim'))}")
    print("changed by the decision rules:")
    for key, count in sorted(touched.items()):
        print("  ", *key, count)
    print(f"after the decision rules {len(kept)} {dict(n(k for _, k in kept))}")
    groups = n()
    for _, kind, text, a in rows:
        if ruled[kind, text][1] == "caution" and a != "not_claim":
            low = text.lower()
            groups["medications: hours apart" if re.search(r"hour", low) and re.search(r"medic|drug", low) else
                   "medications or conditions" if re.search(r"medic(?!al (advice|super))|drug|prescri|condition|supplement"
                                                            r"|natural health|problem", low) else
                   "dose or duration"] += 1
    print("cautions that Qwen or the list kept:", dict(groups))
    product = lambda i: i.split(":")[1]  # noqa: E731
    print(f"products with a claim: today {len({product(i) for i in claims})}, after {len({product(i) for i, _ in kept})}")
    linked = n((k, claims[re.sub(r'\.\d+$', '', i)].basis) for i, k in kept)
    print("today's links on what is kept:", dict(linked))

    print("\nClaude's readings of 2026-12-22 (not_claim now kept is printed):")
    for name in ("review_2026-12-22.json", "review2_2026-12-22.json"):
        out = n()
        for r in json.loads((FULL / name).read_text())["rows"]:
            says, _ = decide(r["kind"], r["text"])
            out[r["sample"], r["reading"], says or "as Qwen"] += 1
            if says == "keep" and r["reading"] == "not_claim":
                print("   ", r["text"][:200])
        print(f"  {name}")
        for key, count in sorted(out.items()):
            print("    ", *key, count)
