"""Spec 0017: the EU register as single claims, each with its subject. No targets: finding them is spec 0015's step.

Decided with the user's review of 2026-12-21 (data/eu_rules_review/reviews.json). The hand decisions are in
data/eu_register/split/, keyed by text (T<n>, texts.tsv) or by substance name (S<n>, subject_names.tsv):

- subjects.tsv       S<n> -> its single substances, "A | B" (absent: the name as is)
- products.tsv       S<n> -> the product, when a claim is about a branded mix and not its ingredients
- not_specific.tsv   S<n>, a food group, diet or product type: left out when EFSA did not assess the claim
- not_claims.tsv     T<n> -> why the text is not a claim about the substance
- split_claims.tsv   T<n> -> its claims, "A | B", when it holds more than one (or a form label around one)
- english.tsv        a claim not in English -> Claude's translation

It checks that every claim is word for word in the register, and writes data/eu_register/split/claims.jsonl: one row
per (claim, subject). Run from the repo root (seconds):

    .venv/bin/python docs/spec-0017-eu-claims.py
"""

import collections
import contextlib
import io
import json
import re
import runpy

with contextlib.redirect_stdout(io.StringIO()):
    split = runpy.run_path("docs/spec-0017-eu-split.py")     # the register, the statement cutter, the subjects
SPLIT, claims, text_id, names = split["SPLIT"], split["claims"], split["text_id"], split["subject_by_name"]
read_tsv, statements, subjects_of = split["read_tsv"], split["statements"], split["subjects_of"]
products, not_specific, not_claims, split_claims, english = (
    read_tsv(f"{n}.tsv") for n in ("products", "not_specific", "not_claims", "split_claims", "english"))
VERDICT = {"Authorised": "authorised", "Non-authorised": "non_authorised"}


def squash(t):
    return re.sub(r"\s+", " ", t.replace("\xa0", " ")).strip()


rows, dropped, count = [], collections.Counter(), collections.Counter()
for code, r in claims.items():
    hr, status = squash(r["health_relation"]), r["claim_status"]
    substance = squash(split["html"].unescape(re.sub(r"<[^>]+>", "", r["nutrient_subst_food_no_html"])))
    sid = names[substance]
    subjects = [products[sid]] if sid in products else subjects_of(sid)
    if status == "Revoked":
        count["claims left out: revoked"] += 1
        continue
    verdict = "not_assessed" if hr == "not validated" else VERDICT[status]
    if verdict == "not_assessed" and (len(subjects_of(sid)) > 1 or sid in not_specific):
        count["claims left out: not assessed, " + ("a food group, diet or product type" if sid in not_specific
                                                   else "a mixture")] += 1
        continue
    # Which text: the health relation is what EFSA judged when it refused a claim; otherwise the claim itself.
    read = "health_relation" if verdict == "non_authorised" and hr else "claim"
    texts = []
    for st in [hr] if read == "health_relation" else map(squash, statements(r["claim"])):
        t = text_id[st]
        if t in not_claims:
            dropped[not_claims[t]] += 1
            continue
        texts += split_claims[t].split(" | ") if t in split_claims else [st]
    if code == "POL-HC-6287":                                # the cutter broke the brand name at its dots
        texts = [squash(r["claim"])]
    for t in texts:
        assert t in squash(r["health_relation"] if read == "health_relation" else r["claim"]), (code, t)
    texts = list(dict.fromkeys(texts))
    if not texts:
        count["claims left out: no claim in the text"] += 1
    found = [(str(i), "purpose", read, t) for i, t in enumerate(texts)]

    # Risks: a restriction that names a danger, or a dose not to exceed (condition_of_use).
    label = split["restricted"].get(code, "")
    if "adverse" in label or "caution" in label:
        found.append(("restriction", "risk", "restrictions_of_use", squash(r["restrictions_of_use"])))
    if m := re.search(r"not to exceed .+?combined", squash(r["condition_of_use"])):
        found.append(("condition", "risk", "condition_of_use", m.group(0)))

    for index, section, column, text in found:
        for subject in subjects:
            rows.append({
                "claim_id": f"eu:{int(float(r['policy_item_id']))}:{index}", "code": code, "claim_type": r["claim_type"],
                "section": section, "verdict": verdict, "read": column, "text": english.get(text, text),
                "source_sentence": r["claim"].strip(), "health_relation": hr, "subject": subject,
                "subject_kind": "product" if sid in products else "ingredient",
                "ingredients": subjects_of(sid) if sid in products else None, "substance": substance})

with open(SPLIT / "claims.jsonl", "w", encoding="utf-8") as f:
    f.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)

print(f"{len(claims):,} register claims -> {len({r['claim_id'] for r in rows}):,} single claims, {len(rows):,} rows"
      f" (one claim, one subject), from {len({r['code'] for r in rows}):,} register claims")
for k, n in count.items():
    print(f"  {k}: {n}")
print("  statements that are not claims:", dict(dropped))
by = collections.defaultdict(lambda: [set(), set(), set(), 0])
for r in rows:
    for s, x in zip(by[(r["section"], r["verdict"])], (r["code"], r["claim_id"], r["text"])):
        s.add(x)
    by[(r["section"], r["verdict"])][3] += 1
for k, (codes, ids, texts, n) in by.items():
    print(f"  {k[0]:8s} {k[1]:15s} register claims {len(codes):5,}  single claims {len(ids):5,}  distinct texts {len(texts):4}  rows {n:5,}")
per = collections.Counter(c for c, _ in {(r["code"], r["claim_id"]) for r in rows if r["section"] == "purpose"})
print(f"  register claims giving more than one: {sum(n > 1 for n in per.values())}, most {max(per.values())}")
print(f"  distinct texts: {len({r['text'] for r in rows}):,}; distinct subjects: {len({r['subject'] for r in rows})}"
      f" ({len({r['subject'] for r in rows if r['subject_kind'] == 'product'})} products)")
