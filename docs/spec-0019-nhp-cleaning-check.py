"""Measure spec 0019 (cleaning NHP claims) on the full release and on the 6,264 claims Claude read on 2026-12-19.

Runs each rule of the spec over the `attribute_nhp` output of before the build and prints: what every rule touches in the full data,
how many of the claims read as not ok it repairs, and what is left. `--names` prints the common names the licences'
own wording gives (the list to read). `--licence` counts the links to mixed iDISK entries for which Health Canada's
list gives the real name. `--left` also prints the read claims of the 3,000 that
stay not ok. `--cases` writes the read claims the Qwen test (`docs/spec-0019-qwen-check.py`) uses,
`--texts` every sentence its full run reads. `--sample RULE …` prints 40 random sentences each
rule touches. Each runs in about a minute:

    .venv/bin/python docs/spec-0019-nhp-cleaning-check.py [--names | --licence | --left | --cases | --texts | --sample RULE ...]
"""

import collections
import hashlib
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, ".")
from engine.repositories.idisk.loader import read_release  # noqa: E402
from nhp_before_0019 import attributions  # noqa: E402
from engine.services.nhp_cleaning.service import _FRENCH_ACCENT, _FRENCH_WORDS, _RISK_CONDITION  # noqa: E402

READ = Path("data/nhp_attribution_check/claude_3000/judgements.json")
NAMES = Path("docs/spec-0019-common-names.txt")
MIXED = Path("docs/spec-0019-mixed-entries.txt")
LNHPD = Path("data/lnhpd/raw/2026-12-12")

# --- Cut: join a sentence to the one before, split glued ones ---------------------------------------------------
OPENER = (r"(?:Helps?\b|Aids? in|Consult|Do not|Avoid|If you|If symptoms|Discontinue|Stop use|Traditionally"
          r"|\(Traditionally|Used (?:in|as|to|for)|Source of|Provides|Supports|Hypersensitivity|May |Some people"
          r"|Keep out|Nausea|Not recommended|For adult|Known|Common:|Contra|An antioxidant|A factor|Antioxidant"
          r"|Assists|Relieves|Temporarily|Reduces|Promotes|Exercise caution|Rare|Take )")
GLUED = re.compile(r"(?<=[a-z)\"”])(?=" + OPENER + ")")                    # "skin|Helps", no space between
ABBREVIATION = re.compile(r"(?:\beg|\bie|\bE\. ?G|\bI\. ?E|(?-i:\bG)|\be\s*\.\s*g|\bG\. ?I|\bvs|\bapprox|\(E|\(I)\.$", re.I)
BACK = re.compile(
    r"^\W*(?:(?:If|When|Should|In case)\s+(?:this|that|these|those|such|it)\s+(?:\w+\s+)?"
    r"(?:occurs?|happens?|persists?|develops?|appears?)"
    r"|(?:If|In)\s+(?:so|such\s+(?:a\s+)?case|this\s+case|that\s+case|which\s+case)"
    r"|(?:These|Those)\s+(?:symptoms|effects|reactions|side\s+effects|signs|may|are|include|can)"
    r"|Such\s+(?:reactions?|symptoms|effects|preparations)"
    r"|This\s+(?:may|should|is\s+(?:especially|particularly|important|specially)|can|effect|reaction|condition)"
    r"|They\s+(?:may|are|can)|It\s+(?:may|can|should)\s+also)\b", re.I)

# --- Screen: more drop groups for the sentences outside the reviewed list ----------------------------------------
RISK_DROP = {
    "persist": r"\b(symptoms?|condition|pain|cough|fever|headaches?|sleeplessness|insomnia|constipation|diarrhea"
               r"|problems?|discomfort|throat|congestion|acne|infection|inflammation|symptomes)"
               r" (are severe or |still )?(persists?|persisting|worsens?|continues?|does not improve"
               r"|do not improve|lasts?|recurs?|fails? to)\b|\b(no (improvement|relief)|not (provide|get) relief"
               r"|does not (improve|provide)|clears? up and (occurs?|recurs?))\b",
    "storage": r"\b(refrigerat\w*|store (in|at|below|between|away|the|this|product|upright)|stored?"
               r"|keep (the |this |product |bottle |container |lid |cap |it )*(tightly|closed|in a|in the|at room"
               r"|from freezing|cool|dry|sealed|upright|away from (heat|light|moisture|sun|fire|flame))|protect from"
               r"|room temperature|shelf life|expir\w+|discard|dispos\w+|lot number|freez\w+|best before|once open\w*"
               r"|after opening|shake)\b",
    "handling": r"\b(single use|syringe|applicator|container to any surface|tip of (the )?(container|bottle)"
                r"|share (this|your)|nozzle|cotton swab|latex free|retain (this|the) (box|carton|package|leaflet)"
                r"|childproof|child resistant)\b",
    "read the label": r"\b((see|read|refer to|follow|consult|check) (the |enclosed |all |entire |complete |product "
                      r"|package |patient |accompanying )*(insert|label|leaflet|brochure|instructions|package|carton"
                      r"|directions|pamphlet|msds|booklet|reverse|side panel)|for more (details|information)"
                      r"|for additional information|call (us|toll)|visit|www)\b",
    "how to use": r"\b((for )?(external|topical|professional|dental professional|therapeutic|hospital|single|cosmetic"
                  r"|veterinary) use( only)?|not for internal use|for oral use only|rinse (well|thoroughly|with)"
                  r"|(avoid|in case of|if) (accidental )?contact with( the)? (eyes?|mucous|skin)"
                  r"|contact with( the)? eyes|in(to)? (the |your )?eyes|supervis\w+ (is|of) (recommended|children)"
                  r"|should be supervised|adult supervision|under adult)\b|\b(keep|use) (away )?from eyes\b"
                  r"|\bavoid eye contact\b|\b(do not take|not (to be )?taken) orally\b",
    "nothing stated": r"\b(not intended (to|as)|not (been )?(evaluated|proven)|neither a vaccine"
                      r"|alternative to vaccination|(none|no) (known|reported|contra ?indications?|adverse|warnings?"
                      r"|side effects?|statement|cautions?)|are no known|not applicable|not a substitute)\b",
    "children": r"\b(keep|reach)\b.{0,60}\b(reach|children|pets)\b",
    "any reaction": r"\b(if|should)( you| your| experience| experiences| have| there| are| is| develop){0,4}"
                    r" (any|an|known|unusual|side|adverse)( (known|unusual|side|adverse|other))*"
                    r" (reactions?|effects?|symptoms?|discomfort)\b(?! (of|such|like|to|in|from))"
                    r"|\b(if|should) (adverse|side) (reactions?|effects?)\b(?! (of|such|like|to|in|from))"
                    r"|^known adverse reactions?$",
}
# Variants of lines the user's checklist (docs/nhp-claim-candidates.md) already marks as no claim: R4a, R4b, Q-A.
DECIDED = re.compile(
    r"^(?!.*\b(hypersensitiv\w*|allerg(y|ies|ic)|if|do not|sodium)\b)(this product |product )?(may )?(contains?( s)?"
    r"|has come into contact with)\b.*\b(soy\w*|milk|wheat|gluten|eggs?|fish|seafood|shellfish|crustaceans?|nuts?"
    r"|peanuts?|sesame|sul(ph|f)ites?|lactose)\b"
    r"|\benough\b.*\bharm a child$"
    r"|^(to be |to )?(use|used|taken|take) only (on|with|under) the (advice|care|supervision) of an? "
    r"(physician|doctor|health ?care practitioner)$"
    r"|^do not (tightly )?bandage( tightly)?$|migraine frequency increases")
RISK_DROP = {name: re.compile(pattern) for name, pattern in RISK_DROP.items()}
# What keeps a sentence although a drop group matches: something the product does, or a condition of the user.
SIDE_EFFECT = re.compile(
    r"\b((may|might) (have|cause|experience|occur|result|increase|reduce|induce|worsen|irritate)|can (cause|occur|be harmful)"
    r"|known to (occur|cause)|been reported|some people|side effects? (may|can|include|are)"
    r"|(rash|irritation|redness|swelling|nausea|dizziness|headache|insomnia|drowsiness|vomiting|diarrh?o?ea|burns?"
    r"|toxic|harmful|poison|serious\w*|fatal|lethal|damage|\w*toxic)\b"
    r"|\b(babies|baby|infants?)\b)")
CONDITION = re.compile(
    r"\b(pregnan\w*|breast ?feed\w*|nursing|taking|medications?|diseases?|disorders?|diabet\w*|surgery|allerg\w*"
    r"|hypersensitiv\w*|kidney|liver|heart|cancer|bleeding|under \d+|yogurt|wounds?)\b")
MORE_THAN_PERSIST = re.compile(
    r" or if | if you |^do not|^this |indefinitely|^discontinue use if|^for |infection|epilep|asthma|thyroid")

DEFICIENCY = re.compile(
    r"^\W*(?:helps? |help )?(?:to |in )?(?:the )?prevent\w*(?: of)? (.+?) (?:deficienc(?:y|ies))"
    r"(?: (?:in|for|due|with|when|among) .*)?$")
SPF = re.compile(r"^(?:provides |with |offers )?(?:broad spectrum|spf|sun protection factor|uva|high spf)\b")
BARE = re.compile(
    r"^(?:\d+ )?(?:an? |the |this (?:product )?(?:is |contains )?(?:an? )?)?(?:(?:good |excellent |natural |rich )?"
    r"sources? of|provides?|contains?|supplies)\b|\b(?:supplements?|remed(?:y|ies)|medicines?|formulas?"
    r"|preparations?|multi ?vitamins?|sunscreen|products?|antioxidants?|minerals?|probiotics?|vitamins?"
    r"|ingredients)$")
SAYS_WHAT_FOR = re.compile(
    r"\b(for|to|that|which|against|when|while|from|help\w*|support\w*|reliev\w*|relief|treat\w*|prevent\w*|maint\w+"
    r"|reduc\w*|promot\w*|improv\w*|protect\w*|involved|factors?|role|used|essential for|anti (caries|cavity"
    r"|inflammatory|infective|bacterial|fungal|itch|acne|dandruff|spasmodic|emetic|viral|septic)|antiseptic|laxative"
    r"|diuretic|sedative|tonic|analgesic|digest\w*|clean\w*|energy|sleep|health\w*|immun\w*)\b")

# --- Attribution: common names, closing lists --------------------------------------------------------------------
LEAD = r"^(?:\d+ )?(?:the |contains |for topical use |for oral use )?"
CLOSING = re.compile(r"\(([^()]+)\)\s*\.?\s*$")
NAME_OPENS = re.compile(
    r"^\W*(?:\(\d+\)\s*)?(?:the )?([a-z][a-z'’ \-]{2,40}?)\)?(?: \([^)]*\))?(?: - oral)? (?:is |are |has been "
    r"|have been )?(?:also )?(?:(?:traditionally|clinically|commonly) )?(?:used (?:in|as|for|to)|helps?|supports?"
    r"|may)\b", re.I)


def screen_key(text):
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())


def match_key(text):                                                       # spec 0010's match key
    text = re.sub(r"[\W_]+", " ", text.strip().lower())
    return " ".join(re.sub(r"(?<![a-z0-9])([a-z]) (\d)", r"\1\2", text).split())


def names_in(key, names):
    return any(re.search(rf"(?<![a-z0-9]){re.escape(n)}(?![a-z0-9])", key) for n in names)


def drop_reason(claim, own_names):
    """The spec's extra screen for one sentence that is not on the reviewed list, or None."""
    key = screen_key(claim.text)
    words = sum(bool(w.search(claim.text.lower())) for w in _FRENCH_WORDS)
    if words >= 2 or (words and _FRENCH_ACCENT.search(claim.text.lower())):  # French, as spec 0010 finds it
        return None
    if claim.kind == "purpose":
        m = DEFICIENCY.match(key)
        if m:
            return "deficiency" if names_in(match_key(m.group(1)), own_names) else None
        if (SPF.match(key) and len(key.split()) <= 9
                and not re.search(r"help|prevent|burn|protects|protection against|screens|filters", key)):
            return "spf"
        return "bare description" if BARE.search(key) and not SAYS_WHAT_FOR.search(key) else None
    if DECIDED.search(key):
        return "decided line"
    for name, pattern in RISK_DROP.items():
        if not pattern.search(key):
            continue
        rest = pattern.sub(" ", key)
        if name == "nothing stated":
            if "do not exceed" in key or "for sleep" in key:
                continue
            return name
        if name == "any reaction" and (len(key.split()) > 22 or "such as" in key):
            return None
        if name == "persist" and MORE_THAN_PERSIST.search(rest):
            return None
        keeps = CONDITION if name in ("children", "any reaction", "persist") else _RISK_CONDITION
        return None if SIDE_EFFECT.search(rest) or keeps.search(rest) else name
    return None


def load_list(path):
    rows = [line.split("#")[0].strip() for line in path.read_text(encoding="utf-8").splitlines()]
    return [row.split("\t") for row in rows if row]


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    release = read_release()
    entity = {e.idisk_id: e for e in release.entities}
    dsis = collections.defaultdict(list)
    for r in release.relations:
        if r.type == "has_ingredient" and "NHP" in r.source and r.end not in dsis[r.start]:
            dsis[r.start].append(r.end)
    claims = attributions()
    del release

    if mode == "--names":
        opens = collections.defaultdict(set)
        for c in claims:
            if c.kind == "purpose" and c.basis == "product_level" and (m := NAME_OPENS.match(c.text)):
                opens[match_key(m.group(1))].add(c.dsp_id)
        for name, products in sorted(opens.items()):
            top = collections.Counter(d for p in products for d in dsis[p]).most_common(2)
            if (len(products) >= 3 and top and top[0][1] >= .9 * len(products)
                    and (len(top) == 1 or top[1][1] < .9 * len(products))):
                print(f"{name}\t{top[0][0]}\t# {entity[top[0][0]].name}; {top[0][1]} of {len(products)} products")
        sys.exit()

    mixed = {row[0] for row in load_list(MIXED)}
    if mode == "--licence":
        by_both, by_name, official = collections.defaultdict(set), collections.defaultdict(set), collections.defaultdict(set)
        for x in json.loads((LNHPD / "productlicence.json").read_text(encoding="utf-8")):
            by_both[screen_key(x["product_name"] or ""), screen_key(x["company_name"] or "")].add(x["lnhpd_id"])
            by_name[screen_key(x["product_name"] or "")].add(x["lnhpd_id"])
        with open(LNHPD / "medicinalingredient.jsonl", encoding="utf-8") as f:
            for line in f:
                for x in json.loads(line)["data"]:
                    official[x["lnhpd_id"]].add(screen_key(x["ingredient_name"] or ""))
        found = {}
        for product, its in dsis.items():
            e = entity[product]
            name = screen_key(e.name)
            for ids in (by_both.get((name, screen_key(e.columns.get("Company_Name") or "")), ()), by_name.get(name, ())):
                lists = {frozenset(official[i]) for i in ids if i in official}
                if len(lists) == 1 and len(next(iter(lists))) == len(its) == 1:
                    found[product] = next(iter(next(iter(lists))))
                    break
        one = [p for p, its in dsis.items() if len(its) == 1]
        print(f"one-ingredient products {len(one)}, with one official name {sum(p in found for p in one)}")
        links, named = collections.Counter(), collections.defaultdict(collections.Counter)
        for c in claims:
            for d in c.ingredients:
                if d.dsi_id in mixed or d.name in ("Beta-carotene", "L-Methionine"):
                    links[d.dsi_id] += 1
                    if c.basis == "single_ingredient" and c.dsp_id in found:
                        named[d.dsi_id][found[c.dsp_id]] += 1
        for d, n in links.most_common():
            print(f"{d} {entity[d].name[:42]}{'' if d in mixed else ' (not on the list)'}: {n} claims, official name "
                  f"for {sum(named[d].values())}: " + "; ".join(f"{a[:50]} {b}" for a, b in named[d].most_common(4)))
        print("on the list:", sum(n for d, n in links.items() if d in mixed), "claims, official name for",
              sum(sum(named[d].values()) for d in links if d in mixed))
        sys.exit()

    common = collections.defaultdict(list)
    for name, dsi in load_list(NAMES):
        common[dsi].append(name)
    own = {d: {match_key(x) for x in [entity[d].name] + [y for column in ("NHP_Name", "DSLD_Name") for y in
                                                         (entity[d].columns.get(column) or "").split("|")]
               if len(match_key(x)) >= 3} for its in dsis.values() for d in its}

    did, before = collections.defaultdict(set), {}                         # claim id -> what the spec does to it
    ids = [f"nhp:{c.dsp_id}:{c.kind}:{c.index}" for c in claims]
    for i, c in zip(ids, claims):
        last = before.get((c.dsp_id, c.kind))
        before[c.dsp_id, c.kind] = (i, c)
        previous = last if last and last[1].index == c.index - 1 else None
        its, key = dsis[c.dsp_id], match_key(c.text)
        if c.screen != "checklist":
            if c.kind == "risk" and c.index and (
                    BACK.match(c.text) or (previous and ABBREVIATION.search(previous[1].text))):
                did[i].add("joined" if previous else "dropped with the sentence before")
                if previous:
                    did[previous[0]].add("gets the next sentence")
            elif any(m.start() > 3 for m in GLUED.finditer(c.text)):
                did[i].add("split")
            elif reason := drop_reason(c, {n for d in its for n in own[d]}):
                did[i] |= {"dropped", "drop: " + reason}
        if any(x.dsi_id in mixed for x in c.ingredients):
            did[i].add("link removed")
        if c.basis != "single_ingredient" and not any(x.startswith("dropped") for x in did[i]):
            linked = {x.dsi_id for x in c.ingredients}
            without_examples = match_key(re.sub(r"\(\s*e\.\s*g\.[^)]*\)?", "", c.text))
            if any(d not in linked and d not in mixed for d in its for n in common.get(d, ()) if
                   (re.match(LEAD + re.escape(n) + r"(?![a-z0-9])", key) if c.kind == "purpose"
                    else names_in(without_examples, [n]))):
                did[i].add("common name link")
            m = CLOSING.search(c.text)
            if (c.kind == "purpose" and m and not re.search(r"e\.\s*g", m.group(1))
                    and any(names_in(match_key(m.group(1)), own[x.dsi_id]) for x in c.candidates)):
                did[i].add("closing list link")

    if mode == "--sample":
        for what in sys.argv[2:]:
            hits = [c.text for i, c in zip(ids, claims) if what in did[i]]
            print(f"\n{what}: {len(hits)}")
            for x in random.Random(20261221).sample(hits, min(40, len(hits))):
                print("-", " ".join(x.split())[:230])
        sys.exit()

    if mode == "--texts":                                                  # what the Qwen full run reads: the claims as cut
        parts, last = {}, {}                                               # claim id -> [texts]; section -> id joined to
        for i, c in zip(ids, claims):
            section = (c.dsp_id, c.kind)
            if "joined" in did[i]:
                if parts.get(last[section]):
                    parts[last[section]][-1] += " " + c.text
                continue
            last[section] = i
            if c.screen == "checklist" or any(x.startswith("dropped") for x in did[i]):
                continue
            cuts = [0, *(m.start() for m in GLUED.finditer(c.text) if m.start() > 3), len(c.text)] if "split" in did[i] \
                else [0, len(c.text)]
            parts[i] = [c.text[a:b] for a, b in zip(cuts, cuts[1:])]
        texts, sentences = collections.defaultdict(list), 0
        for i, its in parts.items():
            for n, text in enumerate(its):
                texts[i.split(":")[2], " ".join(text.split())].append(i if n == 0 else f"{i}.{n}")
                sentences += 1
        out = Path("data/nhp_attribution_check/qwen_claim/full/texts.jsonl")
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            for (kind, text), its in texts.items():
                f.write(json.dumps({"kind": kind, "text": text, "ids": its}, ensure_ascii=False) + "\n")
        print(f"{sentences} claims for Qwen, {len(texts)} distinct texts; on the reviewed list "
              f"{sum(c.screen == 'checklist' for c in claims)}")
        sys.exit()

    print(f"full data: {len(claims)} claims")
    for what, n in collections.Counter(x for v in did.values() for x in v).most_common():
        print(f"  {what:34} {n}")
    gone = {"dropped", "dropped with the sentence before", "joined"}
    repairs = {"wrong": {"link removed"}, "missed": {"common name link", "closing list link"}, "not_claim": set(),
               "badly_cut": {"split", "gets the next sentence"}}
    kind_of = dict(zip(ids, claims))
    read = json.loads(READ.read_text())
    for part in ("drawn", "same product"):
        rows = [r for r in read if r["read"] == part]
        left = {r["id"]: [k for k in r["not_ok"] if not did[r["id"]] & (repairs[k] | gone)] for r in rows}
        kept = sum(not did[r["id"]] & gone for r in rows)
        print(f"\n{part}: {len(rows)} claims, not ok {sum(bool(r['not_ok']) for r in rows)} "
              f"{dict(collections.Counter(k for r in rows for k in r['not_ok']))}\n  after: {kept} kept, not ok "
              f"{sum(map(bool, left.values()))} {dict(collections.Counter(k for v in left.values() for k in v))}")
        lost = [(r["id"], kind_of[r["id"]].text[:120]) for r in rows
                if "not_claim" not in r["not_ok"] and any(x.startswith("dropped") for x in did[r["id"]])]
        print("  read as a claim, now dropped:", len(lost), *lost[:20], sep="\n    ")
        print("  non-claims left, by screen:", dict(collections.Counter(
            (kind_of[i].kind, kind_of[i].screen) for i, v in left.items() if "not_claim" in v)))
    if mode == "--cases":                                                  # the read claims the Qwen test uses
        out = Path("data/nhp_attribution_check/qwen_claim/cases.jsonl")
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            for r in read:
                c = kind_of[r["id"]]
                if c.screen != "checklist" and not did[r["id"]] & (gone | {"split", "gets the next sentence"}):
                    text = " ".join(c.text.split())
                    half = "dev" if int(hashlib.sha256(screen_key(text).encode()).hexdigest(), 16) % 2 else "test"
                    f.write(json.dumps({"id": r["id"], "read": r["read"], "half": half, "kind": c.kind,
                                        "screen": c.screen, "text": text,
                                        "claim": "not_claim" not in r["not_ok"]}, ensure_ascii=False) + "\n")
        sys.exit()
    if mode == "--left":
        for k in repairs:
            print(f"\nleft in the 3,000, {k}:")
            for r in read:
                if r["read"] == "drawn" and k in r["not_ok"] and not did[r["id"]] & (repairs[k] | gone):
                    c = kind_of[r["id"]]
                    print(f"- [{c.kind} {c.screen}] {c.text[:170]} <= {'; '.join(entity[d].name[:24] for d in dsis[c.dsp_id][:8])}")
    rest = [c for i, c in zip(ids, claims) if c.screen == "check" and not did[i] & gone]
    print(f"\n`check` sentences left: {len(rest)}, distinct {len({screen_key(c.text) for c in rest})}")
