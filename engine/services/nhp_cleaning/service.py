"""Cleaning the Health Canada licence text iDISK holds on NHP products (spec 0019).

A licence's Purpose and Risk are running text. `clean_nhp` cuts them into claims and drops the sentences that are
none; `apply_model_screen` then drops the sentences Qwen answered are no claim, from its saved answers. No model runs
here. Which ingredient a claim is about is `services/ingredient_attribution/`'s question.
"""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

from engine.repositories.idisk.schema import Release
from engine.services.nhp_cleaning.schema import NhpClaim

_SCREEN_PATH = Path(__file__).with_name("nhp_screen.txt")
_MODEL_DROPS_PATH = Path(__file__).with_name("nhp_model_drops.txt")

# Sentences: a Risk section header, a stop before an uppercase letter or "(", and the
# abbreviations a stop does not end.
_HEADER = re.compile(r"^([A-Z][^:.]{0,39}):\s*(.*)$", re.S)
_STOP = re.compile(r"[.!?]\s*(?=[A-Z(])")
_ABBREVIATION = re.compile(r"(?:\be\. ?g|\bi\. ?e|\bSt)\.$")

# C1: a claim glued to the one before it, without a space ("skin|Helps").
_OPENER = (r"(?:Helps?\b|Aids? in|Consult|Do not|Avoid|If you|If symptoms|Discontinue|Stop use|Traditionally"
          r"|\(Traditionally|Used (?:in|as|to|for)|Source of|Provides|Supports|Hypersensitivity|May |Some people"
          r"|Keep out|Nausea|Not recommended|For adult|Known|Common:|Contra|An antioxidant|A factor|Antioxidant"
          r"|Assists|Relieves|Temporarily|Reduces|Promotes|Exercise caution|Rare|Take )")
_GLUED = re.compile(r"(?<=[a-z)\"”])(?=" + _OPENER + ")")                    # "skin|Helps", no space between
# C3: more abbreviations a stop does not end, in a Risk. C2: a risk sentence that only points back.
_MORE_ABBREVIATIONS = re.compile(r"(?:\beg|\bie|\bE\. ?G|\bI\. ?E|(?-i:\bG)|\be\s*\.\s*g|\bG\. ?I|\bvs|\bapprox|\(E|\(I)\.$", re.I)
_BACK = re.compile(
    r"^\W*(?:(?:If|When|Should|In case)\s+(?:this|that|these|those|such|it)\s+(?:\w+\s+)?"
    r"(?:occurs?|happens?|persists?|develops?|appears?)"
    r"|(?:If|In)\s+(?:so|such\s+(?:a\s+)?case|this\s+case|that\s+case|which\s+case)"
    r"|(?:These|Those)\s+(?:symptoms|effects|reactions|side\s+effects|signs|may|are|include|can)"
    r"|Such\s+(?:reactions?|symptoms|effects|preparations)"
    r"|This\s+(?:may|should|is\s+(?:especially|particularly|important|specially)|can|effect|reaction|condition)"
    r"|They\s+(?:may|are|can)|It\s+(?:may|can|should)\s+also)\b", re.I)

# French: an accented letter and one of these words, or two of them, as whole words.
_FRENCH_ACCENT = re.compile(r"[àâçéèêëîïôûùüÿœ]")
_FRENCH_WORDS = [
    re.compile(rf"(?<![a-zà-ÿ]){w}(?![a-zà-ÿ])")
    for w in ["ne pas", "si vous", "le", "la", "les", "des", "pour", "avec", "consulter", "enceinte",
              "du", "une", "vous", "et", "est", "au", "aux", "ou", "un", "de"]]

# The Risk rules (§ Risk rules; the same patterns as docs/nhp-claim-screen-rules.py).
# Drop groups match the squashed key; the keep rules match the spaced key.
_RISK_DROP = [
    r"(if|when)(the|your)?sy\w{0,2}ptoms(persist|worsen|continue|lastformorethan|donotimprove)"
    r"|sy\w{0,2}ptomspersist|sy\w{0,2}ptomsworsen|ifyour\w*conditionworsens",                  # symptoms persist
    r"(outof|awayfrom)(the)?reachofchildren|keepawayfromchildren|childrensreach",             # children
    r"(?<!u)(?<!ea)seal|tamper|packagingisdamaged|blisterisbroken",        # seal, but not "use al..." or "disease al..."
    r"poisoncontrol|accidentalingestion|ifswallowed|overdose|enoughdruginthispackage",        # poison control
    r"^storein|^keepin(a)?(cool|dry|tightly)|^store|protectfromlight|awayfrom(heat|openflame)|^flammable",  # storage
    r"(keepoutof|avoidcontactwith|avoid)(the)?eyes|ifcontactoccurs|flusheyes|^rinse",         # eyes
    r"^(for)?externaluseonly",                                                                # external use
    r"^useonlyasdirected$|^useasdirected$",                                                   # as directed
    r"^(none|na|nil|nonknown|noneknown)$",                                                    # empty
]
_RISK_CONDITION = re.compile(
    r"\b(pregnan\w*|breast ?feed\w*|nursing|lactat\w*|taking|medications?|drugs?|antibiotics?|anticoagulants?"
    r"|blood thinners?|diseases?|disorders?|diabet\w*|blood pressure|hypertension|hypotension|surgery|allerg\w*"
    r"|hypersensitiv\w*|children (under|less than|aged|younger)|(in|for|by) children|adolescents|under \d+"
    r"|kidney|renal|liver|hepatic|heart|cardiac|cardiovascular|cancer|ulcers?|asthma|epilep\w*|seizures?"
    r"|thyroid|immune|autoimmune|hiv|aids|lupus|gallstones?|bleeding|infection)\b")
_RISK_SIDE_EFFECT = re.compile(
    r"\b(may (cause|experience|occur|result)|can cause|has been known to occur|have been known to occur"
    r"|has been reported|have been reported|known to occur|some people may|side effects?"
    r"|discontinue use if you experience|if you experience)\b")
_RISK_TEMPLATE = re.compile(
    r"^(do not (use|take|consume|exceed)|avoid (use|this product|taking)|not to be (taken|used)|contraindicated"
    r"|stop use|discontinue use|reduce (the )?dose)\b|\b(prior to use|before use|before using|prior to using) if\b"
    r"|\bif you (have|are|suffer|experience|develop)\b|\bfor (an )?adults? (use )?only\b"
    r"|\bnot (intended|recommended|for use) (for|by|in)\b|\b(for )?(use beyond|prolonged use|more than) \d*")

# Spec 0019, § Screening: more drop groups, on the spaced key.
_MORE_RISK_DROP = {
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
_DECIDED = re.compile(
    r"^(?!.*\b(hypersensitiv\w*|allerg(y|ies|ic)|if|do not|sodium)\b)(this product |product )?(may )?(contains?( s)?"
    r"|has come into contact with)\b.*\b(soy\w*|milk|wheat|gluten|eggs?|fish|seafood|shellfish|crustaceans?|nuts?"
    r"|peanuts?|sesame|sul(ph|f)ites?|lactose)\b"
    r"|\benough\b.*\bharm a child$"
    r"|^(to be |to )?(use|used|taken|take) only (on|with|under) the (advice|care|supervision) of an? "
    r"(physician|doctor|health ?care practitioner)$"
    r"|^do not (tightly )?bandage( tightly)?$|migraine frequency increases")
_MORE_RISK_DROP = {name: re.compile(pattern) for name, pattern in _MORE_RISK_DROP.items()}
# What keeps a sentence although a drop group matches: something the product does, or a condition of the user.
_SIDE_EFFECT = re.compile(
    r"\b((may|might) (have|cause|experience|occur|result|increase|reduce|induce|worsen|irritate)|can (cause|occur|be harmful)"
    r"|known to (occur|cause)|been reported|some people|side effects? (may|can|include|are)"
    r"|(rash|irritation|redness|swelling|nausea|dizziness|headache|insomnia|drowsiness|vomiting|diarrh?o?ea|burns?"
    r"|toxic|harmful|poison|serious\w*|fatal|lethal|damage|\w*toxic)\b"
    r"|\b(babies|baby|infants?)\b)")
_CONDITION = re.compile(
    r"\b(pregnan\w*|breast ?feed\w*|nursing|taking|medications?|diseases?|disorders?|diabet\w*|surgery|allerg\w*"
    r"|hypersensitiv\w*|kidney|liver|heart|cancer|bleeding|under \d+|yogurt|wounds?)\b")
_MORE_THAN_PERSIST = re.compile(
    r" or if | if you |^do not|^this |indefinitely|^discontinue use if|^for |infection|epilep|asthma|thyroid")

_DEFICIENCY = re.compile(
    r"^\W*(?:helps? |help )?(?:to |in )?(?:the )?prevent\w*(?: of)? (.+?) (?:deficienc(?:y|ies))"
    r"(?: (?:in|for|due|with|when|among) .*)?$")
_SPF = re.compile(r"^(?:provides |with |offers )?(?:broad spectrum|spf|sun protection factor|uva|high spf)\b")
_BARE = re.compile(
    r"^(?:\d+ )?(?:an? |the |this (?:product )?(?:is |contains )?(?:an? )?)?(?:(?:good |excellent |natural |rich )?"
    r"sources? of|provides?|contains?|supplies)\b|\b(?:supplements?|remed(?:y|ies)|medicines?|formulas?"
    r"|preparations?|multi ?vitamins?|sunscreen|products?|antioxidants?|minerals?|probiotics?|vitamins?"
    r"|ingredients)$")
_SAYS_WHAT_FOR = re.compile(
    r"\b(for|to|that|which|against|when|while|from|help\w*|support\w*|reliev\w*|relief|treat\w*|prevent\w*|maint\w+"
    r"|reduc\w*|promot\w*|improv\w*|protect\w*|involved|factors?|role|used|essential for|anti (caries|cavity"
    r"|inflammatory|infective|bacterial|fungal|itch|acne|dandruff|spasmodic|emetic|viral|septic)|antiseptic|laxative"
    r"|diuretic|sedative|tonic|analgesic|digest\w*|clean\w*|energy|sleep|health\w*|immun\w*)\b")

# Spec 0019, § Decision rules (the user's, 2026-12-22 and 2026-12-27).
# A caution: a risk in which every word is generic, so it names no target. One specific word ("pregnant", "alcohol",
# "effectiveness") keeps the sentence.
_GENERIC = set("""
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
_PERSISTS = {"irritation", "irratation", "skin", "s"}                       # "If skin irritation persists, consult ..."
# An age names a population ("If under 18, consult ...").
_AGE = re.compile(r"\b(under|over) \d+( years?)?( of|$| consult| do| unless)|\d+ years? (and|or) (under|over)")
# A bare product type: only these words, at least one of them a type.
_TYPE = set("antacid laxative cleanser decongestant prebiotic demulcent patch protectant gel antiseptic".split())
_TYPE_WORDS = _TYPE | set("""a an the acne aid bulk external first forming herbal low medicated menthol nasal oral pain
relief relieving skin sodium stimulant sunburn traditional treatment wound""".split())
# A purpose for good health is a claim, whatever Qwen says.
_GOOD_HEALTH = re.compile(r"(maint\w*|support\w*|promot\w*) (of |for )?(a |your |overall |general |good )*health\b"
                         r"|good health")


def clean_nhp(release: Release) -> list[NhpClaim]:
    """Cut the Purpose and Risk of every NHP product into claims and drop the sentences that are none.

    Products are the release's `DSP` entities with an `NHP_ID`. Output is in product order, then purpose before risk,
    then `index`, then `part`; what is dropped or joined to the sentence before is absent. A relation from such a
    product to an id that is no DSI entity raises `KeyError`. The release is not changed. Reads `nhp_screen.txt`.
    """
    screen_list: dict[tuple[str, str], str] = {}       # (kind, screen key) -> "keep" | "drop"
    for line in _SCREEN_PATH.read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if line:
            kind, verdict, key = line.split("\t")
            screen_list[(kind, key)] = verdict

    dsis = {e.idisk_id: e for e in release.entities if e.type == "DSI"}
    products = [e for e in release.entities if e.type == "DSP" and e.columns.get("NHP_ID", "").strip()]
    product_dsis: dict[str, list] = {p.idisk_id: [] for p in products}
    for relation in release.relations:
        if relation.type == "has_ingredient" and relation.start in product_dsis and "NHP" in relation.source:
            product_dsis[relation.start].append(dsis[relation.end])

    out: list[NhpClaim] = []
    for product in products:
        # --- Repair line breaks, cut into blocks (Purpose; Risk sections) ----------------------
        # A break between two lowercase letters is inside a word; any other break is a space.
        purpose, risk = (
            re.sub(r"([a-z])\n([a-z])", r"\1\2", product.columns.get(column) or "").replace("\n", " ")
            for column in ("Purpose", "Risk"))
        blocks: list[tuple[str, str | None, str]] = [("purpose", None, purpose)]
        for part in risk.split("|"):
            part = part.strip()
            if not part:
                continue
            m = _HEADER.match(part)
            blocks.append(("risk", m.group(1).strip(), m.group(2)) if m else ("risk", None, part))

        index = {"purpose": 0, "risk": 0}
        # Each kept piece: [kind, section, index, part, text, screen, continues]. `head` is the piece a
        # pointing sentence joins: the one just before it, or None if that was dropped.
        pieces: list[list] = []
        head, before = {"purpose": None, "risk": None}, {"purpose": "", "risk": ""}
        for kind, section, body in blocks:
            # --- Cut into sentences: after . ! ? before an uppercase letter or "(", not after
            #     e.g. / i.e. / St.; Purpose also at every `;`, which joins claims there; a
            #     Purpose part after a `;` that starts lowercase continues the claim before it;
            #     stripped; a sentence with fewer than 3 letters or digits is empty.
            sentences, start = [], 0
            for m in _STOP.finditer(body):
                end = m.start() + 1
                if _ABBREVIATION.search(body[:end]):
                    continue
                sentences.append(body[start:end])
                start = m.end()
            sentences.append(body[start:])
            parts = [(part, n > 0 and bool(re.match(r"\s*[a-z]", part)))
                     for s in sentences for n, part in enumerate(s.split(";") if kind == "purpose" else [s])]

            follows = False                                    # is there a sentence just before this one?
            for text, continues in ((x.strip(), c) for x, c in parts):
                continues, follows = continues and follows, False
                if len(re.findall(r"[^\W_]", text)) < 3:
                    # Empty, unless it is the middle of a longer abbreviation: "(E. | G. | Warfarin)".
                    if kind == "risk" and head[kind] and _MORE_ABBREVIATIONS.search(before[kind]):
                        head[kind][4] += " " + text
                    continue
                i = index[kind]
                index[kind] += 1
                follows = True
                key = " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())
                listed = (kind, key) in screen_list            # read as it stands: never split or joined

                # --- Join a risk sentence that only points back (C2, C3) --------------------------
                previous, before[kind] = before[kind], text
                if kind == "risk" and i and not listed and (
                        _BACK.match(text) or _MORE_ABBREVIATIONS.search(previous)):
                    if head[kind]:
                        head[kind][4] += " " + text
                    continue

                # --- Split glued claims (C1), then screen each part -------------------------------
                cuts = [0] + [m.start() for m in _GLUED.finditer(text) if m.start() > 3 and not listed] + [len(text)]
                for part, (start, end) in enumerate(zip(cuts, cuts[1:])):
                    piece = text[start:end].strip()
                    key = " ".join(re.sub(r"[^a-z0-9]+", " ", piece.lower()).split())
                    head[kind] = None
                    if (kind, key) in screen_list:
                        if screen_list[(kind, key)] == "drop":
                            continue
                        screen = "checklist"
                    elif kind == "purpose":
                        screen = "none"
                        if m := _DEFICIENCY.match(key):
                            # U3: of an ingredient the product holds, by the names spec 0010 matches.
                            lacking = re.sub(r"(?<![a-z0-9])([a-z]) (\d)", r"\1\2", m.group(1))
                            names = [x for e in product_dsis[product.idisk_id] for x in [e.name] + [
                                y for column in ("NHP_Name", "DSLD_Name")
                                for y in (e.columns.get(column) or "").split("|")]]
                            names = [" ".join(re.sub(r"[\W_]+", " ", x.strip().lower()).split()) for x in names]
                            names = [re.sub(r"(?<![a-z0-9])([a-z]) (\d)", r"\1\2", x) for x in names]
                            if any(re.search(rf"(?<![a-z0-9]){re.escape(x)}(?![a-z0-9])", lacking)
                                   for x in names if len(x) >= 3):
                                continue
                        elif (_SPF.match(key) and len(key.split()) <= 9 and not re.search(
                                r"help|prevent|burn|protects|protection against|screens|filters", key)):
                            continue                                                    # a sunscreen factor only
                        elif _BARE.search(key) and not _SAYS_WHAT_FOR.search(key):
                            continue                                                    # U1: a bare description
                    else:
                        squashed = key.replace(" ", "")
                        drop = any(re.search(p, squashed) for p in _RISK_DROP)
                        keep = bool(_RISK_CONDITION.search(key) or _RISK_SIDE_EFFECT.search(key)
                                    or (_RISK_TEMPLATE.search(key) and not drop))
                        if drop and not keep:
                            continue
                        screen = "rule" if keep and not drop else "check"
                        # The new groups: the first that applies decides, unless what is left of the sentence
                        # names a side effect or a condition of the user.
                        drop = bool(_DECIDED.search(key))
                        for name, pattern in () if drop else _MORE_RISK_DROP.items():
                            if not pattern.search(key):
                                continue
                            rest = pattern.sub(" ", key)
                            if name == "nothing stated":
                                if "do not exceed" in key or "for sleep" in key:
                                    continue
                                drop = True
                            elif name == "any reaction" and (len(key.split()) > 22 or "such as" in key):
                                pass
                            elif name == "persist" and _MORE_THAN_PERSIST.search(rest):
                                pass
                            else:
                                condition = (_CONDITION if name in ("children", "any reaction", "persist")
                                             else _RISK_CONDITION)
                                drop = not (_SIDE_EFFECT.search(rest) or condition.search(rest))
                            break
                        if drop:
                            continue
                    head[kind] = [kind, section, i, part, piece, screen, continues and part == 0]
                    pieces.append(head[kind])

        # --- The user's decision rules, on the text as joined; they win over the reviewed list --------
        last = None                                            # (kind, index) of the last claim kept
        for kind, section, i, part, text, screen, continues in pieces:
            lower = text.lower()
            words = sum(1 for w in _FRENCH_WORDS if w.search(lower))
            key = " ".join(re.sub(r"[^a-z0-9]+", " ", lower).split())
            tokens = {w for w in key.split() if not w.isdigit()}
            if words >= 2 or (words and _FRENCH_ACCENT.search(lower)):
                continue                                                                # French
            if kind == "purpose":
                if tokens <= _TYPE_WORDS and (tokens & _TYPE or key == "acne treatment"):
                    continue                                                            # a bare product type
            elif tokens <= _GENERIC and not _AGE.search(key):
                continue                                                                # a caution: names no target
            elif tokens <= _GENERIC | _PERSISTS and re.search(r"irr[ia]tation (persist|continue|worsen)", key):
                continue                                                                # "if irritation persists, ..."
            out.append(NhpClaim(dsp_id=product.idisk_id, kind=kind, section=section, index=i, part=part, text=text,
                                screen=screen, continues=continues and last == (kind, i - 1)))
            last = (kind, i)
    return out


def apply_model_screen(claims: list[NhpClaim]) -> list[NhpClaim]:
    """Drop the claims whose sentence Qwen answered `not_claim`, except purposes for good health.

    Reads the saved answers in `nhp_model_drops.txt`; no model runs. A claim on the reviewed list ("checklist") is
    kept, and so is one whose sentence is not in the file. Output is in input order. A claim that continued a dropped
    one no longer `continues`. The input is not changed.
    """
    dropped = {tuple(line.split("\t", 1)) for line in _MODEL_DROPS_PATH.read_text(encoding="utf-8").split("\n")
               if line and not line.startswith("#")}
    out: list[NhpClaim] = []
    lost = None                                                # (product, kind, index) of the last claim dropped
    for claim in claims:
        key = " ".join(re.sub(r"[^a-z0-9]+", " ", claim.text.lower()).split())
        if (claim.screen != "checklist" and (claim.kind, " ".join(claim.text.split())) in dropped
                and not (claim.kind == "purpose" and _GOOD_HEALTH.search(key))):
            lost = (claim.dsp_id, claim.kind, claim.index)
        elif claim.continues and lost == (claim.dsp_id, claim.kind, claim.index - 1):
            out.append(replace(claim, continues=False))
        else:
            out.append(claim)
    return out
