"""Draw the random tail sample in docs/nhp-claim-tail-sample.md. Run from the repo root:

    .venv/bin/python docs/nhp-claim-tail-sample.py

Prints 50 Purpose and 50 Risk sentences from outside the top 300 of each kind (seed 20261125).
"""
import collections, csv, random, re
SENT = re.compile(r"(?<=[.!?])\s*(?=[A-Z(])"); HEADER = re.compile(r"^([A-Z][^:.]{0,39}):\s*(.*)$", re.S)
J = re.compile(r"([a-z])\n([a-z])")
key = lambda s: " ".join(re.sub(r"[^a-z0-9]+", " ", J.sub(r"\1\2", s).lower()).split())
rows = {"purpose": [], "risk": []}
for r in csv.DictReader(open("datasets/iDISK2.0/Data/Entity/DSP.csv", encoding="utf-8", newline="")):
    if not r["NHP_ID"]: continue
    blocks = [("purpose", None, r["Purpose"])]
    for part in r["Risk"].split("|"):
        part = part.strip()
        if not part: continue
        m = HEADER.match(part); blocks.append(("risk", *((m.group(1).strip(), m.group(2)) if m else (None, part))))
    for kind, sec, body in blocks:
        for s in SENT.split(body):
            s = s.strip(); k = key(s)
            if k: rows[kind].append((r["iDISK_ID"], sec, " ".join(s.split()), k))
rng = random.Random(20261125)
for kind in ("purpose", "risk"):
    c = collections.Counter(k for *_, k in rows[kind]); top = {k for k, _ in c.most_common(300)}
    tail = [x for x in rows[kind] if x[3] not in top]
    print(f"## {kind}: tail {len(tail):,} of {len(rows[kind]):,} sentences")
    for i, (pid, sec, s, k) in enumerate(rng.sample(tail, 50), 1):
        print(f"{kind[0].upper()}{i:02d} | {pid} | {sec or '-'} | x{c[k]} | {s[:260]}")

