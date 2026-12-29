"""Spec 0017's numbers: what the EU register gives for triplets, before any NER.

Reads the register (one claim per policy_item_code) and the iDISK release, applies the subject rule,
picks the text the NER reads, and prints the tables in the spec and the samples that were read.
Run from the repo root (under a minute):

    .venv/bin/python docs/spec-0017-eu-check.py
"""

import collections
import csv
import html
import re
import sys

sys.path.insert(0, ".")
from engine.repositories.idisk.loader import read_release  # noqa: E402

REGISTER = "datasets/eu_claims/health_claims_official.csv"


def norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", s.lower())).strip()


def names(cell):
    return {norm(x) for x in cell.split("|") if x.strip()}


# The register: rows grouped by policy_item_code. Rows of one code differ only in their EFSA
# question, entry id, reasons and legislation, so the first row carries the claim.
rows = list(csv.DictReader(open(REGISTER, encoding="utf-8", newline="")))
claims = {}
for r in rows:
    claims.setdefault(r["policy_item_code"], r)
print(f"{len(rows):,} rows, {len(claims):,} claims (policy_item_code)")
for col in ("claim", "nutrient_subst_food_no_html", "claim_status", "claim_type", "health_relation"):
    varies = sum(len({r[col] for r in rows if r["policy_item_code"] == c}) > 1 for c in claims)
    print(f"  codes whose {col} varies across rows: {varies}")
by_status = collections.Counter(c["claim_status"] for c in claims.values())
print("by status:", dict(by_status))

# The iDISK DSIs, indexed as spec 0016 part 1 does.
dsi = {e.idisk_id: e for e in read_release().entities if e.type == "DSI"}
own = {i: {norm(e.name)} | names(e.columns["NHP_Name"]) | names(e.columns["MSKCC_Name"]) for i, e in dsi.items()}
dsld = {i: names(e.columns["DSLD_Name"]) for i, e in dsi.items()}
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


def subject(raw):
    """The subject rule: clean, whole name, else a short 'name (other name)' with exactly one hit."""
    s = html.unescape(re.sub(r"<[^>]+>", "", raw)).replace("\xa0", " ").strip()
    i = lookup(s)
    if i:
        return "whole", i
    m = re.fullmatch(r"\s*([^()]+?)\s*\(([^()]+)\)\s*\.?", s)
    if m and len(re.findall(r"[A-Za-z0-9]+", m.group(1))) > 4:
        return "bracket_long", None
    if m:
        hits = {x for x in (lookup(m.group(1)), lookup(m.group(2))) if x}
        if len(hits) == 1:
            return "bracket", hits.pop()
        if hits:
            return "bracket_two_dsis", None
    return "none", None


res = {c: subject(r["nutrient_subst_food_no_html"]) for c, r in claims.items()}
print("\nSubject rule, claims by outcome and status:")
table = collections.Counter((res[c][0], r["claim_status"]) for c, r in claims.items())
for basis in ("whole", "bracket", "bracket_two_dsis", "bracket_long", "none"):
    print(f"  {basis:17s} " + "  ".join(f"{st}: {table[(basis, st)]:4d}" for st in by_status))
linked = [c for c in claims if res[c][1]]
print(f"  linked {len(linked)} claims, {len({res[c][1] for c in linked})} DSIs;"
      f" authorised {sum(claims[c]['claim_status'] == 'Authorised' for c in linked)}"
      f" of {by_status['Authorised']}")


# Which text is read (part 2's four rules): an authorised claim's own text; a non-authorised claim's health
# relation, else its claim text; nothing when the health relation is "not validated".
def target_text(r):
    hr = r["health_relation"].strip()
    if hr == "not validated":
        return "left_out", ""
    return ("health_relation", hr) if hr and r["claim_status"] != "Authorised" else ("claim", r["claim"])


src = collections.Counter((r["claim_status"], r["claim_type"], target_text(r)[0]) for r in claims.values())
print("\nText read, by status and article:")
for (st, ct, s), n in sorted(src.items()):
    print(f"  {st:15s} {ct:13s} {s:16s} {n:5d}")
print(f"distinct health relations read: {len({target_text(r)[1] for r in claims.values() if target_text(r)[0] == 'health_relation'})}")

# One claim text, several codes: each code is one health relation of a multi-effect claim.
shared = collections.defaultdict(set)
for c, r in claims.items():
    shared[(r["nutrient_subst_food_no_html"], r["claim"].strip())].add(c)
multi = {k: v for k, v in shared.items() if len(v) > 1}
print(f"\n(substance, claim text) pairs on more than one code: {len(multi)}, holding {sum(map(len, multi.values()))} codes")
k = max(multi, key=lambda k: len(multi[k]))
print(f"  e.g. {k[0]!r} {k[1][:70]!r}:", sorted(claims[c]["health_relation"] for c in multi[k]))

# Not English: claim text vs health relation.
other_words = {"le", "la", "les", "des", "et", "du", "der", "die", "das", "und", "zur", "il", "di", "per",
               "della", "el", "los", "las", "y", "para", "och", "att", "het", "een", "van", "pour", "une",
               "avec", "ist", "für", "bei"}
english_words = {"the", "and", "of", "to", "for", "in", "with", "is", "helps", "contributes", "normal",
                 "supports", "maintain"}


def foreign(t):
    w = re.findall(r"[a-zà-ÿß]+", t.lower())
    return sum(x in other_words for x in w) > sum(x in english_words for x in w)


fo = [r for r in claims.values() if foreign(r["claim"])]
print(f"\nclaim texts not in English: {len(fo)}; of these, read through an English health relation:"
      f" {sum(target_text(r)[0] == 'health_relation' for r in fo)}")

# Mechanism health relations (no edge, spec 0013).
ox = [r for r in claims.values() if target_text(r)[0] == "health_relation"
      and re.search(r"oxidative|antioxidant|free radical", r["health_relation"], re.I)]
print(f"health relations about oxidative damage or antioxidants: {len(ox)}"
      f" ({sum(r['claim_status'] == 'Authorised' for r in ox)} authorised)")

# The samples read for the subject rule's precision.
whole = sorted({claims[c]["nutrient_subst_food_no_html"] for c in claims if res[c][0] == "whole"})
bracket = sorted({claims[c]["nutrient_subst_food_no_html"] for c in claims if res[c][0] == "bracket"})
print(f"\nwhole-name substances: {len(whole)} distinct; bracket substances: {len(bracket)} distinct (all read)")
for s in bracket:
    i = subject(s)[1]
    print(f"  {s[:70]!r:74s} -> {i} {dsi[i].name[:40]!r}")

# The claims that reach the NER: a linked subject, not revoked.
go = [c for c in linked if claims[c]["claim_status"] != "Revoked" and target_text(claims[c])[0] != "left_out"]
print(f"\nclaims with a subject, not revoked, not left out: {len(go)}")
reads = collections.Counter((claims[c]["claim_status"], target_text(claims[c])[0]) for c in go)
for k, n in sorted(reads.items()):
    print(f"  {k[0]:15s} {k[1]:16s} {n:4d}")
print(f"  distinct texts to read: {len({target_text(claims[c]) for c in go})}")
print(f"  of these claims, oxidative/antioxidant health relations: {sum(claims[c] in ox for c in go)}")
print("authorised claims with no subject:",
      collections.Counter(claims[c]["nutrient_subst_food_no_html"][:50] for c in claims
                          if claims[c]["claim_status"] == "Authorised" and not res[c][1]).most_common())

# Cutting a claim text into statements (part 2), for the claims whose claim text is read.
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


read_claim = [r for r in claims.values() if target_text(r)[0] == "claim"]
pieces = {r["policy_item_code"]: statements(r["claim"]) for r in read_claim}
print(f"\nclaim texts read: {len(read_claim)}; with more than one statement:"
      f" {sum(len(p) > 1 for p in pieces.values())}; statements: {sum(map(len, pieces.values()))}"
      f" ({len({s for p in pieces.values() for s in p})} distinct)")
print("  by article, claims with more than one statement:",
      dict(collections.Counter(r["claim_type"] for r in read_claim if len(pieces[r["policy_item_code"]]) > 1)))
print(f"  with 'Clarification provided': {sum('clarification provided' in r['claim'].lower() for r in read_claim)}")
breaks = [m.group(0) for r in read_claim for m in re.finditer(r".{0,30}[a-z,][ \t]*\r?\n[ \t]*[a-z].{0,30}", r["claim"])]
n_breaks = sum(len(re.findall(r"\S[ \t]*\r?\n", r["claim"].strip())) for r in read_claim)
print(f"  line breaks: {n_breaks}; between lowercase letters (read): {len(breaks)}")
for b in breaks:
    print("   ", repr(b.replace("\r", "").replace("\n", " / ")))
fp = [x for p in pieces.values() for x in p if foreign(x)]
print(f"  statements not in English: {len(fp)}")
go_pieces = sum(len(pieces[c]) if c in pieces else 1 for c in go)
print(f"  texts the NER reads for claims with a subject: {go_pieces} statements")
import random  # noqa: E402
for r in random.Random(11).sample([r for r in read_claim if len(pieces[r["policy_item_code"]]) > 1], 25):
    print("  ==", r["policy_item_code"], repr(r["claim"][:120]))
    for p in pieces[r["policy_item_code"]]:
        print("     ->", p[:120])
texts_go = [s for c in go for s in (pieces[c] if c in pieces else [target_text(claims[c])[1]])]
print(f"\nstatements the NER reads for claims with a subject: {len(texts_go)} ({len(set(texts_go))} distinct),"
      f" not in English: {sum(foreign(s) for s in texts_go)}")
