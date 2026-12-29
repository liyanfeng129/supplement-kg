"""Spec 0016's numbers: link every attributed subject of the full run to an iDISK DSI.

Rebuilds the full run's attributions (spec 0009 rules, with spec 0014's model answers from
attribution_check/full/), applies the linking rule, prints the outcome table, the 300-link sample
that was read, and the subjects the final rule links that the first reading's rule did not.
Run from the repo root (about 3 minutes):

    .venv/bin/python docs/spec-0016-link-check.py
"""

import collections
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, ".")
from engine.repositories.dsld.raw.loader import load_raw  # noqa: E402
from engine.repositories.dsld.runs.loader import read_rows  # noqa: E402
from engine.repositories.idisk.loader import read_release  # noqa: E402
from engine.services.ingredient_attribution import attribute  # noqa: E402

RUN = Path("data/dsld/runs/full214780-r4-2610131822-0")


def norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", s.lower())).strip()


def names(cell):
    return {norm(x) for x in cell.split("|") if x.strip()}


# Attributed subjects, one per claim–ingredient link, in claim order.
model = {}
for p in sorted((RUN / "attribution_check" / "full").glob("chunk_*.jsonl")):
    for line in open(p, encoding="utf-8"):
        a = json.loads(line)
        model[(a["dsld_id"], a["kind"], a["index"])] = a
rows = [r for r in read_rows(RUN) if r["status"] == "ok" and (r["purpose"] or r["risk"])]
claims, grouped = [], {}
for i in range(0, len(rows), 5000):
    chunk = rows[i:i + 5000]
    for a in attribute(chunk, load_raw([r["dsld_id"] for r in chunk])):
        d = model.get((a.dsld_id, a.kind, a.index)) or a.to_dict()
        if d["ingredients"]:
            claims.append([x["group"] or x["name"] for x in d["ingredients"]])
            for x in d["ingredients"]:
                grouped[x["group"] or x["name"]] = grouped.get(x["group"] or x["name"]) or bool(x["group"])
links = collections.Counter(x for c in claims for x in c)

# The iDISK release.
dsi = {e.idisk_id: e for e in read_release().entities if e.type == "DSI"}
own = {i: {norm(e.name)} | names(e.columns["NHP_Name"]) | names(e.columns["MSKCC_Name"]) for i, e in dsi.items()}
dsld = {i: names(e.columns["DSLD_Name"]) for i, e in dsi.items()}
by_dsld, by_own = collections.defaultdict(set), collections.defaultdict(set)
for i in dsi:
    for n in dsld[i]:
        by_dsld[n].add(i)
    for n in own[i]:
        by_own[n].add(i)


def qualifies(s, i):
    return s in own[i] or dsld[i] == {s}


# The rule (spec 0016).
result = {}
for k in links:
    s = norm(k)
    q = [i for i in sorted(by_dsld.get(s, ())) if qualifies(s, i)]
    basis = "dsld_name"
    if not q:
        q, basis = sorted(by_own.get(s, ())), "own_name"
    if len(q) == 1:
        result[k] = (basis, q[0])
    elif grouped.get(k):
        result[k] = ("new", "dsld-group:" + s.replace(" ", "-"))
    else:
        result[k] = ("none", None)

total = sum(links.values())
subjects, counted = collections.Counter(), collections.Counter()
for k, (basis, _) in result.items():
    subjects[basis] += 1
    counted[basis] += links[k]
print(f"{len(claims):,} attributed claims, {total:,} claim–ingredient links, {len(links):,} subjects")
for basis in ("dsld_name", "own_name", "new", "none"):
    print(f"  {basis:10s} subjects {subjects[basis]:5,}  links {counted[basis]:7,}  ({counted[basis] / total:.1%})")
linked = {i for b, i in result.values() if b in ("dsld_name", "own_name")}
print(f"claims with a subject linked to an iDISK DSI: "
      f"{sum(any(result[x][0] in ('dsld_name', 'own_name') for x in c) for c in claims):,}")
print(f"iDISK DSIs reached {len(linked):,}; new dsld-group nodes "
      f"{len({i for b, i in result.values() if b == 'new'}):,}")
clinical = set()
for r in read_release().relations:
    if r.type != "has_ingredient":
        clinical.add(r.start)
print(f"DSIs with clinical edges reached: {len(linked & clinical)} of {len(clinical)}")


# The 300-link sample, drawn from the rule as first read: the first name column with a hit
# (DSLD_Name, Name, NHP_Name, MSKCC_Name, Common Names) gives a single DSI, which qualifies.
def first_rule(k):
    s = norm(k)
    for col in ("DSLD_Name", "Name", "NHP_Name", "MSKCC_Name", "Common Names"):
        hit = {i for i, e in dsi.items() if s in (names(e.name) if col == "Name" else names(e.columns[col]))}
        if hit:
            return next(iter(hit)) if len(hit) == 1 and qualifies(s, next(iter(hit))) else None
    return None


first = {k: first_rule(k) for k in links}
random.seed(20261209)
sample = collections.Counter(random.sample([k for k in links if first[k] for _ in range(links[k])], 300))
print(f"\n300-link sample: {len(sample)} distinct subjects")
for k, n in sample.most_common():
    e = dsi[first[k]]
    print(f"{n:3d} {k!r:38s} -> {e.idisk_id} {e.name!r}  MSKCC={e.columns['MSKCC_Name']!r}  "
          f"final rule: {result[k][1]}")

print("\nLinked by the final rule, not by the first:")
for k in sorted(links, key=lambda k: -links[k]):
    if result[k][0] in ("dsld_name", "own_name") and result[k][1] != first[k]:
        print(f"  {links[k]:5d} {k!r} -> {result[k][1]} {dsi[result[k][1]].name!r}")
print("Linked by the first rule, not by the final:",
      [(k, links[k]) for k in links if first[k] and result[k][0] not in ("dsld_name", "own_name")])
