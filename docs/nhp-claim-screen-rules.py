"""Measure the Risk-tail screening rules of spec 0010 (§ Screen) and draw the fresh check samples.

Run from the repo root:

    .venv/bin/python docs/nhp-claim-screen-rules.py

Reads docs/nhp-claim-candidates.md (Risk lines) and docs/nhp-claim-tail-sample.md (Risk rows) as labels,
reports each rule verdict against them, applies the rules to the Risk tail (sentences outside the top 300),
and prints fresh samples of each verdict (seed 20261126). The rules here are the ones the spec states.
"""
import collections, csv, re
SENT = re.compile(r"(?<=[.!?])\s*(?=[A-Z(])"); HEADER = re.compile(r"^([A-Z][^:.]{0,39}):\s*(.*)$", re.S)
J = re.compile(r"([a-z])\n([a-z])")
key = lambda s: " ".join(re.sub(r"[^a-z0-9]+", " ", J.sub(r"\1\2", s).lower()).split())
risk = collections.Counter()
for r in csv.DictReader(open("datasets/iDISK2.0/Data/Entity/DSP.csv", encoding="utf-8", newline="")):
    if not r["NHP_ID"]: continue
    for part in r["Risk"].split("|"):
        part = part.strip()
        if not part: continue
        m = HEADER.match(part); body = m.group(2) if m else part
        for s in SENT.split(body):
            k = key(s.strip())
            if k: risk[k] += 1
top = {k for k, _ in risk.most_common(300)}
tail = {k: c for k, c in risk.items() if k not in top}

# --- rules, on the normalised key (spaced, word boundaries) and its squashed form (for broken words)
DROP = {  # certain not-a-claim, matched on the squashed key
 "symptoms persist":  r"(if|when)(the|your)?sy\w{0,2}ptoms(persist|worsen|continue|lastformorethan|donotimprove)|sy\w{0,2}ptomspersist|sy\w{0,2}ptomsworsen|ifyour\w*conditionworsens",
 "children":          r"(outof|awayfrom)(the)?reachofchildren|keepawayfromchildren|childrensreach",
 "seal":              r"seal|tamper|packagingisdamaged|blisterisbroken",
 "poison control":    r"poisoncontrol|accidentalingestion|ifswallowed|overdose|enoughdruginthispackage",
 "storage":           r"^storein|^keepin(a)?(cool|dry|tightly)|^store|protectfromlight|awayfrom(heat|openflame)|^flammable",
 "eyes":              r"(keepoutof|avoidcontactwith|avoid)(the)?eyes|ifcontactoccurs|flusheyes|^rinse",
 "external use":      r"^(for)?externaluseonly",
 "as directed":       r"^useonlyasdirected$|^useasdirected$",
 "empty":             r"^(none|na|nil|nonknown|noneknown)$",
}
COND = r"\b(pregnan\w*|breast ?feed\w*|nursing|lactat\w*|taking|medications?|drugs?|antibiotics?|anticoagulants?|blood thinners?|diseases?|disorders?|diabet\w*|blood pressure|hypertension|hypotension|surgery|allerg\w*|hypersensitiv\w*|children (under|less than|aged|younger)|(in|for|by) children|adolescents|under \d+|kidney|renal|liver|hepatic|heart|cardiac|cardiovascular|cancer|ulcers?|asthma|epilep\w*|seizures?|thyroid|immune|autoimmune|hiv|aids|lupus|gallstones?|bleeding|infection)\b"
ADVERSE = r"\b(may (cause|experience|occur|result)|can cause|has been known to occur|have been known to occur|has been reported|have been reported|known to occur|some people may|side effects?|discontinue use if you experience|if you experience)\b"
TEMPLATE = r"^(do not (use|take|consume|exceed)|avoid (use|this product|taking)|not to be (taken|used)|contraindicated|stop use|discontinue use|reduce (the )?dose)\b|\b(prior to use|before use|before using|prior to using) if\b|\bif you (have|are|suffer|experience|develop)\b|\bfor (an )?adults? (use )?only\b|\bnot (intended|recommended|for use) (for|by|in)\b|\b(for )?(use beyond|prolonged use|more than) \d*"
def verdict(k):
    sq = k.replace(" ", "")
    drop = [n for n, p in DROP.items() if re.search(p, sq)]
    # a condition or side effect outweighs a drop group; a caution template alone does not
    keep = bool(re.search(COND, k) or re.search(ADVERSE, k) or (re.search(TEMPLATE, k) and not drop))
    if drop and not keep: return "drop", drop[0]
    if keep and not drop: return "keep", None
    return "check", "both" if drop else "neither"

# --- labels we have: checklist Risk (300 lines) + tail sample Risk (50)
lab = {}
txt = open("docs/nhp-claim-candidates.md", encoding="utf-8").read().split("\n## Risk\n")[1]
for l in txt.split("\n"):
    if not l.startswith("- ["): continue
    if "⚑" in l: continue
    k = l[6:].split(" · ")[3]  # occurrences · products · section · key · sample [· code]
    lab[k] = "drop" if l.startswith("- [x]") else "keep"
for l in open("docs/nhp-claim-tail-sample.md", encoding="utf-8"):
    if not re.match(r"^\| R\d\d ", l): continue
    c = [x.strip() for x in l.strip().strip("|").split(" | ")]
    v = c[5]
    if v.startswith("⚑"): continue
    lab[key(c[4])] = "drop" if v.startswith("drop") else "keep"
print(f"labelled risk sentences: {len(lab)} ({collections.Counter(lab.values())})")
conf = collections.Counter(); wrong = []
for k, y in lab.items():
    v, why = verdict(k); conf[(v, y)] += 1
    if v != "check" and v != y: wrong.append((v, y, why, k))
print("rule verdict vs label:", dict(conf))
kp = conf[("keep","keep")] / max(1, conf[("keep","keep")] + conf[("keep","drop")])
dp = conf[("drop","drop")] / max(1, conf[("drop","drop")] + conf[("drop","keep")])
print(f"keep-rule precision {kp:.1%} | drop-rule precision {dp:.1%}")
for w in wrong: print("  WRONG", w[0], "(label", w[1] + ")", w[2] or "", "|", w[3][:150])

# --- apply to the tail
agg = collections.defaultdict(lambda: [0, 0]); why_c = collections.Counter()
for k, c in tail.items():
    v, why = verdict(k); agg[v][0] += 1; agg[v][1] += c
    if v == "check": why_c[why] += 1
tot_d, tot_s = len(tail), sum(tail.values())
for v in ("keep", "drop", "check"):
    print(f"tail {v:<5}: {agg[v][0]:>6,} distinct ({agg[v][0]/tot_d:.1%}) | {agg[v][1]:>7,} sentences ({agg[v][1]/tot_s:.1%})")
print("check because:", dict(why_c))

import random; rnd = random.Random(20261126)
v_of = {k: verdict(k) for k in tail}
w = lambda b: [k for k in tail if v_of[k][0] == b and k not in lab]
pick = lambda b, n: rnd.choices(w(b), weights=[tail[k] for k in w(b)], k=n)
for b, n in (("keep", 40), ("drop", 20), ("check", 20)):
    print(f"\n== fresh sample, rule says {b}")
    for i, k in enumerate(pick(b, n), 1): print(f"{b[0].upper()}{i:02d} x{tail[k]} {v_of[k][1] or ''} | {k[:170]}")
