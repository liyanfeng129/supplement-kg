"""Claim → ingredient attribution for DSLD labels (spec 0009).

A purpose/risk row belongs to a product. This service links a claim to an ingredient only
where the label itself says which one: the label has a single ingredient its name confirms
(`single_ingredient`), or the claim names an active where the rule is sure
(`named_in_claim`). Everything else stays on the product (`product_level`). No model runs
here; what the rules leave open is marked (`open`, `candidates`): `check.py` decides `"label"`
(spec 0014), and `"claim"` waits for a later step (Q-F).

`attribute_nhp` does the same for the Health Canada licence text iDISK holds on NHP products
(spec 0010): it takes the claims `services/nhp_cleaning/` makes of that text and attributes them to
the product's DSIs by the same three bases.
"""

from __future__ import annotations

import re
from pathlib import Path

from engine.repositories.idisk.schema import Release
from engine.services.dsld_cleaning.service import normalise
from engine.services.ingredient_attribution.schema import (
    ClaimAttribution,
    DsiRef,
    IngredientRef,
    NhpClaimAttribution,
)
from engine.services.nhp_cleaning.schema import NhpClaim

_NUTRITION_FACTS_PATH = Path(__file__).with_name("nutrition_facts.txt")
_QUALIFIERS_PATH = Path(__file__).with_name("qualifiers.txt")
_EXCLUDED_DSI_PATH = Path(__file__).with_name("excluded_dsi.txt")
_COMMON_NAMES_PATH = Path(__file__).with_name("common_names.txt")

# Rule 3: botanicals nested under these categories are sources, never an unmarked blend.
_SOURCE_PARENTS = {"vitamin", "mineral", "enzyme"}

# A purpose claim's opening run may follow one of these words at the claim's start.
_OPENING_PREFIX = re.compile(
    r"(?:the |our |contains |containing |provides |supplies |includes |with |adequate |high |added )?")

# A letter and its number, written apart ("vitamin b 6", "co q 10") or joined ("vitamin b6").
_CODE_APART = re.compile(r"(?<![a-z0-9])([a-z]) (\d{1,2})(?![a-z0-9])")
_CODE_JOINED = re.compile(r"(?<![a-z0-9])([a-z])(\d{1,2})(?![a-z0-9])")

# The object rule: an active named only as what is absorbed, produced, kept at a level, ...
_OBJECT_WORDS = r"absorption|uptake|production|deposition|levels?|status|stores"
_OBJECT_AFTER = re.compile(rf"\b({_OBJECT_WORDS})\b")                  # "<calcium> absorption"
_OBJECT_BEFORE = re.compile(                                           # "absorption of <calcium>"
    rf"\b(?:absorb|absorbs|absorbing|(?:{_OBJECT_WORDS})\s+of)\s+(?:the\s+)?")


def attribute(rows: list[dict], records: list[dict]) -> list[ClaimAttribution]:
    """Attribute every claim of every `ok` row to ingredients, by the rules of spec 0009.

    `rows` are purpose/risk run rows, `records` raw DSLD records, joined by `dsld_id` / `id`.
    An `ok` row with no record raises `KeyError`; extra records are ignored. Output is in row
    order, then purpose before risk, then claim order. Neither input is changed.
    """
    # The two word lists, one entry per line; blank lines and `#` comments skipped.
    nutrition_facts = {
        line.strip() for line in _NUTRITION_FACTS_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")}
    qualifiers = {
        line.strip() for line in _QUALIFIERS_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")}
    by_id = {int(record["id"]): record for record in records}

    out: list[ClaimAttribution] = []
    for row in rows:
        if row.get("status") != "ok":
            continue
        dsld_id = int(row["dsld_id"])
        record = by_id[dsld_id]

        # --- The label's actives (rules 1-5), as (group as walked, row) -------------------
        # Rule 1 drops Nutrition Facts rows with their nested rows; rule 2 replaces a blend or
        # a Header by its nested rows (a nested-less blend stays, group None; a nested-less
        # Header goes); rule 3 keeps any other row and ignores its nested forms, unless two
        # or more other botanical groups sit under a non-vitamin/mineral/enzyme row: then
        # the row stays and its nested rows are walked too. `otheringredients` never count.
        actives: list[tuple[str | None, dict]] = []
        stack = list(reversed(record.get("ingredientRows") or []))
        while stack:
            ingredient = stack.pop()
            group = ingredient.get("ingredientGroup")
            nested = ingredient.get("nestedRows") or []
            if group in nutrition_facts:
                continue
            if group == "Header":
                stack.extend(reversed(nested))
                continue
            if ingredient.get("category") == "blend" or "Blend" in (group or ""):
                if nested:
                    stack.extend(reversed(nested))
                else:
                    actives.append((None, ingredient))
                continue
            actives.append((group, ingredient))
            if ingredient.get("category") not in _SOURCE_PARENTS:
                herbs = {x.get("ingredientGroup") for x in nested if x.get("category") == "botanical"}
                if len(herbs - {None, group}) >= 2:
                    stack.extend(reversed(nested))

        # Rule 4: the node's group is None when DSLD has none or `TBD`. One ref per row,
        # and the normalised terms a claim can name it by (3+ characters, no None group).
        refs = [
            IngredientRef(group=None if group in (None, "TBD") else group,
                          ingredient_id=ingredient.get("ingredientId"),
                          name=ingredient.get("name") or "")
            for group, ingredient in actives]
        terms = [
            sorted({normalise(t) for t in [ingredient.get("name"),
                                           None if group in (None, "TBD") else group,
                                           *(ingredient.get("alternateNames") or [])]
                    if t and t != "TBD"} - {""})
            for group, ingredient in actives]
        terms = [[t for t in active_terms if len(t) >= 3] for active_terms in terms]
        # A purpose claim may also spell a code the other way ("vitamin b 6" for "vitamin b6").
        # Not a risk claim: "folic acid may hide signs of vitamin b 12 deficiency" is not about B12.
        purpose_terms = [
            sorted({s for t in active_terms
                    for s in (t, _CODE_APART.sub(r"\1\2", t), _CODE_JOINED.sub(r"\1 \2", t)) if len(s) >= 3})
            for active_terms in terms]

        # --- Single ingredient: one identity, confirmed by the product's name ---------------
        # Identity is the group without case, spaces or hyphens; a `TBD` row is known by its
        # name; a group None (missing, or a nameless blend) is never one ingredient.
        identities = {
            None if group is None
            else "TBD:" + normalise(ingredient.get("name") or "") if group == "TBD"
            else re.sub(r"[^a-z0-9]", "", group.lower())
            for group, ingredient in actives}
        one_ingredient = bool(actives) and len(identities) == 1 and None not in identities

        confirmed = False
        if one_ingredient:
            raw_name = record.get("fullName") or ""
            full_name = normalise(raw_name)   # once: normalising twice drops the 12 of "b 12"
            # Content words, singular: 3+ letters, not a number, not a qualifier; "q 10" is "q10".
            name_terms = [t for group, ingredient in actives
                          for t in [ingredient.get("name"), group, *(ingredient.get("alternateNames") or [])]
                          if t and t != "TBD"]
            content: dict[str, set[str]] = {}
            for source in [raw_name, *name_terms]:
                words = set()
                for w in _CODE_APART.sub(r"\1\2", normalise(source)).split():
                    singular = (w if len(w) < 5 or w.endswith("ss")
                                else w[:-3] + "y" if w.endswith("ies")
                                else w[:-1] if w.endswith("s") else w)
                    if len(w) >= 3 and w not in qualifiers and singular not in qualifiers and not w.isdigit():
                        words.add(singular)
                content[source] = words
            # Runs of up to four of the name's words, spaces removed ("co q 10" -> "coq10").
            name_words = full_name.split()
            runs = {"".join(name_words[i:j]) for i in range(len(name_words))
                    for j in range(i + 1, min(i + 5, len(name_words) + 1))}
            # Vitamin letters the name says: "d3", "b 12", "vitamin d", "c vitamin".
            codes = {c for letter, digits in re.findall(r"\b(?:vitamin\s)?([a-ek])\s?(\d{1,2})\b", full_name)
                     for c in (letter, letter + digits)}
            codes |= set(re.findall(r"\bvitamin ([a-ek])\b", full_name))
            codes |= set(re.findall(r"\b([a-ek]) vitamin\b", full_name))
            for term in name_terms:
                n = normalise(term)
                if ((len(n) >= 3 and re.search(rf"\b{re.escape(n)}\b", full_name))
                        or content[term] & content[raw_name]
                        or (len(n.replace(" ", "")) >= 4 and n.replace(" ", "") in runs)
                        or any(c in codes
                               for letter, digits in re.findall(r"\bvitamin ([a-z])\s?(\d{0,2})\b", n)
                               for c in (letter, letter + digits))):
                    confirmed = True
                    break

        # --- Each claim ----------------------------------------------------------------------
        for kind in ("purpose", "risk"):
            for index, claim in enumerate(row.get(kind) or []):
                text = claim["text"]
                basis, ingredients, open_, candidates = "product_level", [], None, []

                if confirmed:
                    # Basis 1: every claim of a confirmed label goes to its ingredient.
                    basis, ingredients = "single_ingredient", refs
                elif actives:
                    # The claim in the passage's form, normalised once: most claims are copied
                    # from the normalised passage already, and a second pass would drop the 12
                    # of "vitamin b 12"; a few (0.05% in the full run) were not, and get one.
                    already = (text == text.lower() and " ".join(text.split()) == text
                               and not re.search(r"[^\w\s]|_", text))
                    t = text if already else normalise(text)
                    # Every place an active's term matches, as whole words.
                    spans = [(m.start(), m.end(), k)
                             for k, active_terms in enumerate(purpose_terms if kind == "purpose" else terms)
                             for term in active_terms
                             for m in re.finditer(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", t)]
                    named = {k for _, _, k in spans}

                    # Object rule (purpose): runs of active terms joined by nothing/and/or that
                    # end before an object word or start after "absorb" / "<word> of".
                    objects: set[int] = set()
                    if kind == "purpose" and spans:
                        covered = []
                        for m in _OBJECT_BEFORE.finditer(t):
                            pos = m.end()
                            while True:
                                p = pos + re.match(r"\s*(and|or)?\s*", t[pos:]).end()
                                starts = [s for s in spans if s[0] == p]
                                if not starts:
                                    break
                                e = max(s[1] for s in starts)
                                covered.append((p, e))
                                pos = e
                        for m in _OBJECT_AFTER.finditer(t):
                            pos = m.start()
                            while True:
                                p = re.search(r"\s*(?:\b(?:and|or)\b)?\s*$", t[:pos]).start()
                                ends = [s for s in spans if s[1] == p]
                                if not ends:
                                    break
                                b = min(s[0] for s in ends)
                                covered.append((b, p))
                                pos = b
                        inside = [any(b <= s[0] and s[1] <= e for b, e in covered) for s in spans]
                        objects = {k for k in named
                                   if all(ins for s, ins in zip(spans, inside) if s[2] == k)}
                    kept = named - objects

                    # Sure matches: all of a risk claim's; a purpose claim's opening run only.
                    if kind == "risk":
                        sure, late = kept, set()
                    else:
                        opening: set[int] = set()
                        pos, first = _OPENING_PREFIX.match(t).end(), True
                        while True:
                            p = pos if first else pos + re.match(r"\s*(?:(?:and|or)\s+)?", t[pos:]).end()
                            starts = [s for s in spans if s[0] == p]
                            if not starts:
                                break
                            e = max(s[1] for s in starts)
                            opening |= {s[2] for s in spans if s[0] >= p and s[1] <= e}
                            pos, first = e, False
                        sure, late = kept & opening, kept - opening

                    # Basis 2 or 3, and what is left open.
                    if sure:
                        basis = "named_in_claim"
                        ingredients = [refs[k] for k in range(len(refs)) if k in sure]
                    if one_ingredient:
                        if not sure:
                            open_, candidates = "label", refs
                    elif late:
                        open_, candidates = "claim", [refs[k] for k in range(len(refs)) if k in late]

                out.append(ClaimAttribution(
                    dsld_id=dsld_id, kind=kind, index=index, text=text, basis=basis,
                    ingredients=tuple(dict.fromkeys(ingredients)), open=open_,
                    candidates=tuple(dict.fromkeys(candidates))))
    return out


# --- Spec 0010: NHP licence sentences ---------------------------------------------------------

# A parenthesis that ends a claim: the ingredients in it are what the claim is about (spec 0019, L2).
_CLOSING_LIST = re.compile(r"\(([^()]+)\)\s*\.?\s*$")


def attribute_nhp(release: Release, claims: list[NhpClaim]) -> list[NhpClaimAttribution]:
    """Attribute cleaned NHP claims to the DSIs of their product.

    Products are the release's `DSP` entities with an `NHP_ID`; a product's DSIs are the ends of
    its `has_ingredient` relations whose source contains `NHP`. A relation from such a product to
    an id that is no DSI entity raises `KeyError`, and so does a claim of a product the release
    lacks. Output is in the order of `claims`. Neither input is changed.

    A product with one DSI that is not excluded is `single_ingredient` whatever its name: the
    relations are the licence's medicinal ingredients, so one relation is one ingredient (Q22).
    Reads `excluded_dsi.txt` and `common_names.txt`.
    """
    # --- The lists, read once -------------------------------------------------------------------
    excluded = {
        line.split("#")[0].strip() for line in _EXCLUDED_DSI_PATH.read_text(encoding="utf-8").splitlines()
        if line.split("#")[0].strip()}

    common_names: dict[str, list[str]] = {}            # DSI id -> the names licences use for it (L1)
    for line in _COMMON_NAMES_PATH.read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if line:
            name, dsi_id = line.split("\t")
            common_names.setdefault(dsi_id, []).append(name)

    # --- Products, their NHP DSIs in relation order, and each DSI's name keys --------------------
    dsis = {e.idisk_id: e for e in release.entities if e.type == "DSI"}
    products = [e for e in release.entities if e.type == "DSP" and e.columns.get("NHP_ID", "").strip()]
    nhp_ids = {p.idisk_id for p in products}
    product_dsis: dict[str, list[str]] = {p.idisk_id: [] for p in products}
    for relation in release.relations:
        if relation.type != "has_ingredient" or relation.start not in nhp_ids or "NHP" not in relation.source:
            continue
        dsis[relation.end]                              # a link to no DSI entity raises KeyError
        if relation.end not in product_dsis[relation.start]:
            product_dsis[relation.start].append(relation.end)

    # Match key: lowercase, non-alphanumeric runs to one space, "b 12" -> "b12". A DSI is known by
    # its Name, NHP_Name and DSLD_Name entries (never iDISK's Common Names) and its common_names.txt
    # lines, each key 3+ characters.
    name_patterns: dict[str, list[re.Pattern]] = {}
    for dsi_id in {d for ds in product_dsis.values() for d in ds} - excluded:
        entity = dsis[dsi_id]
        names = [entity.name] + [x for column in ("NHP_Name", "DSLD_Name")
                                 for x in (entity.columns.get(column) or "").split("|")]
        names += common_names.get(dsi_id, [])
        keys = set()
        for name in names:
            k = re.sub(r"[\W_]+", " ", name.strip().lower())
            k = " ".join(re.sub(r"(?<![a-z0-9])([a-z]) (\d)", r"\1\2", k).split())
            if len(k) >= 3:
                keys.add(k)
        name_patterns[dsi_id] = [re.compile(rf"(?<![a-z0-9]){re.escape(k)}(?![a-z0-9])") for k in sorted(keys)]

    out: list[NhpClaimAttribution] = []
    carried: set[int] = set()
    for claim in claims:
        ds = product_dsis[claim.dsp_id]
        refs = [DsiRef(dsi_id=d, name=dsis[d].name) for d in ds]
        one = len(ds) == 1 and ds[0] not in excluded
        kind, text = claim.kind, claim.text
        # A continuation may take the sure DSIs of the claim just before it.
        prior, carried = carried if claim.continues else set(), set()

        basis, ingredients, open_, candidates = "product_level", [], None, []
        if one:
            basis, ingredients = "single_ingredient", refs
        else:
            # The sentence key: pieces cut at , ; : ( ) . ! ?, each keyed, joined by one
            # space; a name matches inside one piece. A piece is an example when it lies
            # in a parenthesis opened by "e.g." ("(e.g.", "(e. g.", "(e.g.,"), up to its
            # ")" or, if none, the sentence end. It closes the claim when it lies in a
            # parenthesis that ends it and gives no example ("… tissue formation (vitamin C).").
            closing = _CLOSING_LIST.search(text)
            if closing and re.search(r"e\.\s*g", closing.group(1)):
                closing = None
            examples = []
            for m in re.finditer(r"\(\s*e\.\s*g\.", text):
                close = text.find(")", m.end())
                examples.append((m.start(), close if close >= 0 else len(text)))
            t, bounds = "", []
            for piece in re.finditer(r"[^,;:().!?]+", text):
                k = re.sub(r"[\W_]+", " ", piece.group().lower())
                k = " ".join(re.sub(r"(?<![a-z0-9])([a-z]) (\d)", r"\1\2", k).split())
                if not k:
                    continue
                if t:
                    t += " "
                example = any(b <= piece.start() and piece.end() <= e for b, e in examples)
                closes = closing is not None and closing.start(1) <= piece.start() < closing.end(1)
                bounds.append((len(t), len(t) + len(k), example, closes))
                t += k
            spans = [(m.start(), m.end(), n)
                     for n, d in enumerate(ds) if d not in excluded
                     for pattern in name_patterns[d] for m in pattern.finditer(t)
                     if any(b <= m.start() and m.end() <= e for b, e, *_ in bounds)]
            named = {n for _, _, n in spans}

            # Sure: a risk match unless it is an example or followed directly by
            # "deficiency" (Q20); a purpose match only in the opening run at the start
            # of the sentence, after an optional lead word, or in a closing list (spec 0019, L2).
            if kind == "risk":
                sure = {n for s, e, n in spans
                        if not any(b <= s and e <= be and ex for b, be, ex, _ in bounds)
                        and not re.match(r" deficiency(?![a-z0-9])", t[e:])}
                late = named - sure
            else:
                opening: set[int] = set()
                pos, first = _OPENING_PREFIX.match(t).end(), True
                while spans:
                    p = pos if first else pos + re.match(r"\s*(?:(?:and|or)\s+)?", t[pos:]).end()
                    starts = [s for s in spans if s[0] == p]
                    if not starts:
                        break
                    e = max(s[1] for s in starts)
                    opening |= {s[2] for s in spans if s[0] >= p and s[1] <= e}
                    pos, first = e, False
                opening |= {n for s, e, n in spans if any(b <= s and e <= be and cl for b, be, _, cl in bounds)}
                sure, late = named & opening, named - opening
                # A continuation that names no DSI surely itself is about the
                # DSIs the claim before it is about ("Vitamin C helps …; helps in …").
                if claim.continues and not sure:
                    sure, late = prior, late - prior
                carried = sure

            # Basis 2 or 3, and what is left open: the DSIs named but not surely.
            if sure:
                basis = "named_in_claim"
                ingredients = [refs[n] for n in range(len(refs)) if n in sure]
            if late:
                open_, candidates = "claim", [refs[n] for n in range(len(refs)) if n in late]

        out.append(NhpClaimAttribution(
            dsp_id=claim.dsp_id, kind=kind, section=claim.section, index=claim.index, part=claim.part, text=text,
            screen=claim.screen, basis=basis, ingredients=tuple(ingredients), open=open_,
            candidates=tuple(candidates)))
    return out
