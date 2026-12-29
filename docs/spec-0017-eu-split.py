"""Spec 0017, earlier version: every EU register claim split by hand into rows of one subject and one object.

Since 2026-12-21 the EU step only finds the claims (docs/spec-0017-eu-claims.py, which uses this script's register,
cutter and subjects). The targets here are a possible test set for spec 0015. Rule 4 below leaves out every "not
validated" claim, which the new script no longer does.

Claude read every distinct substance name and every distinct text, in conversation on 2026-12-12. Which text
is read follows the four rules in part 2 of the spec, decided on 2026-12-21. Rule 1 added T1531-T1760, the
authorised claims' own wording. Labels of texts the rules no longer read stay in the files, unused.

- data/eu_register/split/subject_names.tsv  S<n> -> the substance name, cleaned of HTML
- data/eu_register/split/subjects.tsv       S<n> -> its single substances, "A | B" (absent: the name as is)
- data/eu_register/split/texts.tsv          T<n> -> a health relation, or a statement cut from a claim text
- data/eu_register/split/objects.tsv        T<n> -> "F:span; C:span; P:span", or "-" / "-mechanism" / "-foreign"
- data/eu_register/split/wrong_links.tsv    subject -> DSI links of spec 0016's lookup that Claude read as wrong
- data/eu_register/split/restrictions.tsv   claim code -> its restrictions_of_use, labelled: "adverse:C:span",
                                            "caution_consult:C:span", "population:P:span", or "-rule"

This script joins them back to the register's claims, checks that every span is in its text, and writes
data/eu_register/split/rows.jsonl: one row per (claim, statement, subject, object), and
data/eu_register/split/cautions.jsonl: one caution item per (claim, subject, caution). Run from the repo root:

    .venv/bin/python docs/spec-0017-eu-split.py
"""

import collections
import csv
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, ".")
from engine.repositories.idisk.loader import read_release  # noqa: E402

REGISTER = "datasets/eu_claims/health_claims_official.csv"
SPLIT = Path("data/eu_register/split")

# The statement cutter of part 2 (as in docs/spec-0017-eu-check.py).
STOP = re.compile(r"[.!?](?=\s*[A-Z(])")
ABBREVIATION = re.compile(r"(?:\be\.\s?g|\bi\.\s?e|\bSt)\.$")
BULLET = re.compile(r"^\s*'?\s*(?:[•*\-–·▪]|\d+[.)]|[a-z][.)])\s*")


def statements(t):
    m = re.search(r"clarification provided", t, re.I)
    if m:
        t = t[m.end():]
    out = []
    for line in re.split(r"[\r\n]+", t):
        line = BULLET.sub("", line).strip()
        start, parts = 0, []
        for s in STOP.finditer(line):
            end = s.start() + 1
            if not ABBREVIATION.search(line[:end]):
                parts.append(line[start:end])
                start = end
        parts.append(line[start:])
        for p in (q for part in parts for q in part.split(";")):
            p = BULLET.sub("", p).strip()
            if len(re.findall(r"[A-Za-z0-9]", p)) >= 3:
                out.append(p)
    return out


def read_texts(r):
    """Part 2's four rules: which column a claim is read from, and its statements."""
    hr = re.sub(r"\s+", " ", r["health_relation"]).strip()
    if hr == "not validated":
        return "not_validated", []                        # rule 4: EFSA never judged the effect
    if hr and r["claim_status"] != "Authorised":
        return "health_relation", [hr]                    # rule 2
    return "claim", [re.sub(r"\s+", " ", s) for s in statements(r["claim"])]  # rules 1 and 3


def read_tsv(name):
    return dict(line.rstrip("\n").split("\t", 1) for line in open(SPLIT / name, encoding="utf-8") if line.strip())


names = read_tsv("subject_names.tsv")
subject_by_name = {v: k for k, v in names.items()}
split_subjects = read_tsv("subjects.tsv")
texts = read_tsv("texts.tsv")
text_id = {v: k for k, v in texts.items()}
objects = read_tsv("objects.tsv")
assert set(objects) == set(texts), "every text has an answer"


def norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", s.lower())).strip()


def name_set(cell):
    return {norm(x) for x in cell.split("|") if x.strip()}


# The iDISK DSIs, indexed as spec 0016 part 1 does (same code as docs/spec-0017-eu-check.py).
dsi = {e.idisk_id: e for e in read_release().entities if e.type == "DSI"}
own = {i: {norm(e.name)} | name_set(e.columns["NHP_Name"]) | name_set(e.columns["MSKCC_Name"]) for i, e in dsi.items()}
dsld = {i: name_set(e.columns["DSLD_Name"]) for i, e in dsi.items()}
by_dsld, by_own = collections.defaultdict(set), collections.defaultdict(set)
for i in dsi:
    for n in dsld[i]:
        by_dsld[n].add(i)
    for n in own[i]:
        by_own[n].add(i)


def lookup(name):
    """Spec 0016 part 1, steps 1 and 2: one DSI that clearly fits, else None."""
    s = norm(name)
    q = [i for i in sorted(by_dsld.get(s, ())) if s in own[i] or dsld[i] == {s}]
    if len(q) == 1:
        return q[0]
    q = sorted(by_own.get(s, ()))
    return q[0] if len(q) == 1 else None


WRONG = {tuple(line.split("\t")[:2]) for line in open(SPLIT / "wrong_links.tsv", encoding="utf-8") if line.strip()}


def link(subject):
    """Spec 0016's lookup, less the links read as wrong."""
    i = lookup(subject)
    return None if (subject, i) in WRONG else i


def subjects_of(sid):
    raw = split_subjects.get(sid) or names[sid]
    return [re.sub(r"\s*[®™\x99]\s*", " ", s).strip() for s in raw.split("|") if s.strip()]


MISSES = []


def fold(t):
    """Lower case; the register's cp1252 leftovers and curly quotes read as plain ones."""
    t = t.replace("\x92", "'").replace("’", "'").replace("‘", "'").replace("\x99", "").replace("™", "")
    return re.sub(r"\s+", " ", t.lower())


def parse(answer, text):
    """F/C objects and P populations of one answer; a span not found in the text is listed in MISSES."""
    if answer.startswith("-"):
        return [], [], answer[1:] or "no target"
    targets, populations = [], []
    for item in answer.split(";"):
        kind, span = item.strip().split(":", 1)
        span = span.strip()
        if fold(span) not in fold(text):
            MISSES.append((span, text))
        (populations if kind == "P" else targets).append((kind, span))
    return targets, [s for _, s in populations], None


def effect(claim_type, text):
    """Spec 0017 part 3: Art.14(1)(a) reduces a risk; otherwise by the statement's first words."""
    if claim_type == "Art.14(1)(a)":
        return "reduce_risk"
    t = text.lower().lstrip(" '\"“")
    if re.match(r"(prevention|defence against|defense against|protection against)", t):
        return "prevent"
    if re.match(r"treatment", t):
        return "treat"
    return "relieve"


# The register, one claim per code.
claims = {}
for r in csv.DictReader(open(REGISTER, encoding="utf-8", newline="")):
    claims.setdefault(r["policy_item_code"], r)

rows, empty, left_out = [], collections.Counter(), 0
for code, r in claims.items():
    name = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", r["nutrient_subst_food_no_html"]))
                  .replace("\xa0", " ")).strip()
    subs = subjects_of(subject_by_name[name])
    read, sts = read_texts(r)
    left_out += read == "not_validated"
    pid = int(float(r["policy_item_id"]))
    status = {"Authorised": "authorised", "Non-authorised": "non_authorised"}.get(r["claim_status"])
    for index, st in enumerate(sts):
        targets, populations, why = parse(objects[text_id[st]], st)
        if not targets:
            empty[why] += 1
            continue
        for subject in subs:
            for kind, span in targets:
                rows.append({
                    "claim_id": f"eu:{pid}:{index}", "code": code, "claim_type": r["claim_type"],
                    "verdict": status, "read": read, "statement": st,
                    "subject": subject, "dsi": link(subject), "substance": name,
                    "object": span, "object_type": kind,
                    "relation": "supports" if kind == "F" else "is_effective_for",
                    "effect": effect(r["claim_type"], st) if kind == "C" else None,
                    "population": "; ".join(populations) or None,
                    "text": st, "claim_text": r["claim"],
                })

# Restrictions of use: the only adverse reactions and cautions the register holds.
restricted = read_tsv("restrictions.tsv")
cautions, n_rule = [], 0
for code, answer in restricted.items():
    r = claims[code]
    text = re.sub(r"\s+", " ", r["restrictions_of_use"]).strip()
    if answer.startswith("-"):
        n_rule += 1
        continue
    pid = int(float(r["policy_item_id"]))
    name = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", r["nutrient_subst_food_no_html"]))
                  .replace("\xa0", " ")).strip()
    subs = subjects_of(subject_by_name[name])
    for item in answer.split(";"):
        kind, typ, span = (x.strip() for x in item.split(":", 2))
        if fold(span) not in fold(text):
            MISSES.append((span, text))
        if kind == "population":
            for row in rows:
                if row["code"] == code:
                    row["population"] = "; ".join(x for x in (row["population"], span) if x)
            continue
        for subject in subs:
            if kind == "adverse":
                rows.append({
                    "claim_id": f"eu:{pid}:restriction", "code": code, "claim_type": r["claim_type"],
                    "verdict": "authorised", "read": "restrictions_of_use", "statement": text,
                    "subject": subject, "dsi": link(subject), "substance": name,
                    "object": span, "object_type": typ, "relation": "has_adverse_reaction",
                    "effect": None, "population": None, "text": text, "claim_text": r["claim"],
                })
            else:
                cautions.append({
                    "claim_id": f"eu:{pid}:restriction", "code": code, "subject": subject,
                    "dsi": link(subject), "strength": kind.split("_", 1)[1],
                    "about_type": typ, "about": span, "text": text, "source": "EU_register",
                })

for span, text in MISSES:
    print(f"MISS {span!r} not in {text!r}")
assert not MISSES, f"{len(MISSES)} spans not found"

with open(SPLIT / "rows.jsonl", "w", encoding="utf-8") as f:
    for row in rows:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
with open(SPLIT / "cautions.jsonl", "w", encoding="utf-8") as f:
    for c in cautions:
        f.write(json.dumps(c, ensure_ascii=False) + "\n")

n_statements = sum(1 for _ in {(r["code"], r["claim_id"]) for r in rows})
print(f"{len(claims):,} claims, {len(rows):,} rows (one subject, one object each)")
print(f"  claims left out because the health relation is 'not validated': {left_out}")
print(f"  statements with no object: {dict(empty)}")
print("  by what was read and verdict:", dict(collections.Counter((r["read"], r["verdict"]) for r in rows)))
print(f"  claims with at least one row: {len({r['code'] for r in rows}):,};"
      f" statements with a row: {n_statements:,}")
print(f"  distinct subjects: {len({r['subject'] for r in rows}):,}; distinct objects: "
      f"{len({r['object'].lower() for r in rows}):,}")
print("  by verdict:", dict(collections.Counter(r["verdict"] for r in rows)))
print("  by relation:", dict(collections.Counter((r["relation"], r["effect"]) for r in rows)))
per_claim = collections.Counter(r["code"] for r in rows)
print(f"  rows per claim: median {sorted(per_claim.values())[len(per_claim) // 2]}, max {max(per_claim.values())}")
multi_subject = sum(len(subjects_of(subject_by_name[n])) > 1 for n in names.values())
print(f"  substance names split into several subjects: {multi_subject} of {len(names)}")

linked = [r for r in rows if r["dsi"]]
print(f"  rows whose subject links to a DSI (0016 part 1 lookup): {len(linked):,} of {len(rows):,};"
      f" claims with a linked row: {len({r['code'] for r in linked}):,}"
      f" (authorised {len({r['code'] for r in linked if r['verdict'] == 'authorised'})}"
      f" of {sum(c['claim_status'] == 'Authorised' for c in claims.values())});"
      f" DSIs: {len({r['dsi'] for r in linked})}")
print(f"  distinct subjects linked: {len({r['subject'] for r in linked})} of {len({r['subject'] for r in rows})}")
print(f"  authorised claims with a row: {len({r['code'] for r in rows if r['verdict'] == 'authorised'})}")

adverse = [r for r in rows if r["relation"] == "has_adverse_reaction"]
print(f"restrictions of use: {len(restricted)} claims; adverse rows {len(adverse)}"
      f" ({len({r['code'] for r in adverse})} claims), caution items {len(cautions)}"
      f" ({len({c['code'] for c in cautions})} claims), labelling rules only {n_rule}")
