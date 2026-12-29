"""Spec 0014 round 2: can a model decide what spec 0009's rules mark open?

Spec 0009 (accepted 2026-12-08) marks every claim its rules leave open:

- `open = "label"`: an unconfirmed label, one ingredient by its rows, its name does not name it.
  One case per label: is the product that ingredient?
- `open = "claim"`: a purpose claim on a several-ingredient label names an active outside its
  opening run. One case per (claim, candidate): is the candidate what the claim is about?

A model answer is applied to a set only if, on a reference set read in conversation (not by any
model run), at least 98% of the attributions it would add are right. Run from the repo root:

    .venv/bin/python docs/spec-0014-round2-experiment.py build
    .venv/bin/python docs/spec-0014-round2-experiment.py sample
    .venv/bin/python docs/spec-0014-round2-experiment.py qwen [sample|all]
    .venv/bin/python docs/spec-0014-round2-experiment.py claude|codex
    .venv/bin/python docs/spec-0014-round2-experiment.py report

Outputs in data/dsld/runs/full214780-r4-2610131822-0/attribution_check/round2/.
"""

import collections
import hashlib
import json
import logging
import random
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, ".")
from engine.models.base_model import Check, ModelUnavailable, Prompt  # noqa: E402
from engine.repositories.dsld.raw.loader import load_raw  # noqa: E402
from engine.repositories.dsld.runs.loader import read_rows  # noqa: E402
from engine.services.ingredient_attribution import attribute  # noqa: E402

RUN = Path("data/dsld/runs/full214780-r4-2610131822-0")
OUT = RUN / "attribution_check" / "round2"
SEED = 2612
SAMPLE = {"label": 200, "claim": 200}
BATCH = 10
MAX_CLAIMS = 5
NUTRITION_FACTS = {x.strip() for x in Path("engine/services/ingredient_attribution/nutrition_facts.txt")
                   .read_text().splitlines() if x.strip() and not x.startswith("#")}


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _tree(rows, depth=1):
    out = []
    for x in rows:
        if x.get("ingredientGroup") in NUTRITION_FACTS:
            out.append("  " * depth + f"- {x.get('name')} [Nutrition Facts line]")
        else:
            out.append("  " * depth + f"- {x.get('name')} ({x.get('category')}; group: {x.get('ingredientGroup')})")
        out += _tree(x.get("nestedRows") or [], depth + 1)
    return out


def _ref(refs):
    names = ", ".join(dict.fromkeys(r.name for r in refs))
    return f"{names} (group: {refs[0].group or 'none'})"


def build():
    """cases.jsonl: one `label` case per label with open = "label", one `claim` case per claim and candidate group."""
    OUT.mkdir(parents=True, exist_ok=True)
    rows = [r for r in read_rows(RUN) if r["status"] == "ok" and (r["purpose"] or r["risk"])]
    cases, n_claims = [], collections.Counter()
    for i in range(0, len(rows), 5000):
        chunk = rows[i:i + 5000]
        recs = {x["id"]: x for x in load_raw([r["dsld_id"] for r in chunk])}
        atts = attribute(chunk, list(recs.values()))
        by_label = collections.defaultdict(list)
        for a in atts:
            if a.open:
                by_label[a.dsld_id].append(a)
        for r in chunk:
            opened = by_label.get(r["dsld_id"])
            if not opened:
                continue
            rec = recs[r["dsld_id"]]
            name = rec.get("fullName") or ""
            others = ", ".join(o.get("name") or "" for o in
                               ((rec.get("otheringredients") or {}).get("ingredients") or [])) or "none"
            head = (f"Product name: {name}\nIngredient rows:\n" + "\n".join(_tree(rec["ingredientRows"] or []))
                    + f"\nOther ingredients: {others}")
            label_open = [a for a in opened if a.open == "label"]
            if label_open:
                shown = [("P", c["text"]) for c in r["purpose"][:3]]
                shown += [("R", c["text"]) for c in r["risk"][:MAX_CLAIMS - len(shown)]]
                body = (head + "\nClaims:\n" + "\n".join(f"  - {k}: {t}" for k, t in shown)
                        + f"\nActive ingredient: {_ref(label_open[0].candidates)}")
                cases.append({"case_id": f"label:{r['dsld_id']}", "set": "label", "dsld_id": r["dsld_id"],
                              "n_claims": len(label_open), "body": body})
                n_claims["label"] += len(label_open)
            for a in opened:
                if a.open != "claim":
                    continue
                n_claims["claim"] += 1
                groups = collections.defaultdict(list)
                for c in a.candidates:
                    groups[c.group or c.name].append(c)
                for g, refs in groups.items():
                    attributed = "; ".join(_ref([x]) for x in a.ingredients) or "none"
                    body = (head + f"\nClaim ({a.kind}): {a.text}\nAlready attributed to: {attributed}"
                            + f"\nIngredient asked: {_ref(refs)}")
                    cases.append({"case_id": f"claim:{a.dsld_id}:{a.kind}:{a.index}:{g}", "set": "claim",
                                  "dsld_id": a.dsld_id, "n_claims": 1, "basis": a.basis, "body": body})
        print(f"{i + len(chunk):,} labels, {len(cases):,} cases", flush=True)
    with open(OUT / "cases.jsonl", "w", encoding="utf-8") as f:
        for c in cases:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    per = collections.Counter(c["set"] for c in cases)
    print(f"cases {dict(per)}; open claims {dict(n_claims)}")


def _cases():
    return {c["case_id"]: c for c in map(json.loads, open(OUT / "cases.jsonl", encoding="utf-8"))}


def sample():
    """sample.json: a seeded random draw per set, never put to a model before."""
    cases = _cases()
    picked = []
    for s, n in SAMPLE.items():
        pool = sorted(k for k, c in cases.items() if c["set"] == s)
        picked += random.Random(SEED).sample(pool, n)
    (OUT / "sample.json").write_text(json.dumps({"seed": SEED, "sizes": SAMPLE, "case_ids": picked}))
    print(f"sample {len(picked)}")


# --- prompts ------------------------------------------------------------------------------------
# The label question is round 1's question 1 with a new opening; since the service was built it is
# engine/repositories/prompts/attribution_check/prompt.md (LABEL_RULES + ONE_LINE, sha acfe5e6b2115f26a).
_ONE_LINE = "\n\n## Answer\n\nOne line, nothing else: `answer: yes`, `answer: no` or `answer: unsure`."
LABEL_RULES = (Path("engine/repositories/prompts/attribution_check/prompt.md").read_text().rstrip("\n")
               .removesuffix(_ONE_LINE))
CLAIM_RULES = """You check which ingredient a claim on a dietary supplement label is about. You see the product name, its ingredient rows, its other ingredients (excipients), one claim, the ingredients the claim is already attributed to, and one ingredient asked about. The claim names the asked ingredient, but not at its start.

## Is the claim about the asked ingredient?

Answer `yes` when the claim presents the asked ingredient as something the product supplies or as what has the claimed effect:
- it is what the product provides: "a rich source of magnesium", "supplies b12 and folate", "now with more turmeric";
- it is among the ingredients credited with the effect: "supports immunity with zinc and selenium", "for energy from green tea caffeine", "vitamin k2 works with vitamin d3 to support bones", "b vitamins and magnesium help reduce tiredness";
- the effect is stated about it: "the antioxidant power of grape seed".

Answer `no` when the asked ingredient is only:
- what something else acts on: what gets absorbed, used, retained, regenerated, regulated, transported, converted, enhanced or kept at a level ("helps the body absorb iron", "increases the bioavailability of curcumin", "supports the body's use of vitamin b12", "boron helps the body keep magnesium", "enhances the activity of vitamin e", "maintains healthy iron stores");
- a part of the body that shares its name, not the ingredient: "supports healthy thyroid gland function" with a thyroid glandular row, "for knee cartilage comfort" with a cartilage row;
- a comparison or context: "replaces separate iron pills", "better than ordinary magnesium oxide".

Answer `unsure` when the claim does not let you tell."""

ANSWERS = {"label": {"yes", "no", "unsure"}, "claim": {"yes", "no", "unsure"}}
ONE_LINE = "\n\n## Answer\n\nOne line, nothing else: `answer: yes`, `answer: no` or `answer: unsure`."
BATCH_FORMAT = ("\n\n## Answer\n\nThe cases come in a batch, each headed by its case number. Answer every case once, one "
                "line per case, in any order, and nothing else:\n\n`<case number> | <answer> | <reason>`\n\nThe answer "
                "is `yes`, `no` or `unsure`. The reason is one short sentence: what on the label decided it.")
_ONE = re.compile(r"\s*`?answer\s*:\s*(yes|no|unsure)`?\s*\.?\s*", re.IGNORECASE)
_ROW = re.compile(r"\s*`?([^|`]+?)\s*\|\s*(yes|no|unsure)\s*\|\s*(.*?)`?\s*", re.IGNORECASE)


def _rules(s):
    return LABEL_RULES if s == "label" else CLAIM_RULES


def _sha(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def parse_one(text):
    lines = [x for x in text.splitlines() if x.strip()]
    m = _ONE.fullmatch(lines[0]) if len(lines) == 1 else None
    return {"answer": m.group(1).lower()} if m else None


def parse_batch(text):
    out = []
    for line in (x for x in text.splitlines() if x.strip()):
        m = _ROW.fullmatch(line)
        if not m:
            return None
        out.append({"case_id": m.group(1).strip(), "answer": m.group(2).lower(), "reason": m.group(3)})
    return {"answers": out} if out else None


def holdout():
    """holdout.json: a second seeded draw per set, outside the sample, read after the prompts were frozen."""
    cases = _cases()
    seen = set(json.loads((OUT / "sample.json").read_text())["case_ids"])
    picked = []
    for s, n in SAMPLE.items():
        pool = sorted(k for k, c in cases.items() if c["set"] == s and k not in seen)
        picked += random.Random(SEED + 1).sample(pool, n)
    (OUT / "holdout.json").write_text(json.dumps({"seed": SEED + 1, "sizes": SAMPLE, "case_ids": picked}))
    print(f"holdout {len(picked)}")


def _scope(scope):
    cases = _cases()
    if scope == "all":
        return cases, list(cases)
    return cases, json.loads((OUT / f"{scope}.json").read_text())["case_ids"]


def _stored(path, sha_of):
    if not path.exists():
        return {}
    return {r["case_id"]: r for r in map(json.loads, open(path, encoding="utf-8"))
            if r.get("prompt_sha") == sha_of(r["case_id"])}


def run_qwen(scope="sample"):
    """Qwen, one case a prompt, appended to qwen.jsonl."""
    from engine.controllers.qwen_controller import QwenController
    cases, order = _scope(scope)
    system = {s: _rules(s) + ONE_LINE for s in ANSWERS}
    sha = {s: _sha(t) for s, t in system.items()}
    path = OUT / "qwen.jsonl"
    stored = _stored(path, lambda k: sha[cases[k]["set"]])
    todo = [k for k in order if k not in stored]
    work = [(k, Prompt(system=system[cases[k]["set"]], user=cases[k]["body"], stop=("<|im_end|>",), max_tokens=16))
            for k in todo]
    checks = (Check("closed", lambda p, g: parse_one(g.text) is not None,
                    "Answer with one line only: `answer: yes`, `answer: no` or `answer: unsure`."),)
    controller = QwenController()
    try:
        with open(path, "a", encoding="utf-8") as f:
            for k, o in controller.stream(work, checks=checks, parse=parse_one, total=len(work)):
                f.write(json.dumps({"case_id": k, "answer": o.parsed["answer"] if o.ok else None,
                                    "attempts": o.attempts, "prompt_sha": sha[cases[k]["set"]],
                                    "answered_at": _now()}) + "\n")
                f.flush()
    finally:
        controller.close()


def run_api(who, scope="sample"):
    """Claude or Codex, ten cases of one set a call, appended to <who>.jsonl."""
    if who == "claude":
        from engine.controllers.claude_controller import ClaudeController as Controller
    else:
        from engine.controllers.codex_controller import CodexController as Controller
    cases, order = _scope(scope)
    system = {s: _rules(s) + BATCH_FORMAT for s in ANSWERS}
    sha = {s: _sha(t) for s, t in system.items()}
    path = OUT / f"{who}.jsonl"
    stored = _stored(path, lambda k: sha[cases[k]["set"]])
    case_of, user_of, work = {}, {}, []
    for s in ANSWERS:
        todo = [k for k in order if cases[k]["set"] == s and k not in stored]
        random.Random(SEED).shuffle(todo)
        for i in range(0, len(todo), BATCH):
            batch = todo[i:i + BATCH]
            user = "\n\n".join(f"Case {n}\n{cases[k]['body']}" for n, k in enumerate(batch, 1))
            case_of[user] = {str(n): k for n, k in enumerate(batch, 1)}
            work.append((f"{s}:{i}", Prompt(system=system[s], user=user)))
            user_of[f"{s}:{i}"] = case_of[user]

    def lines(p, g):
        return parse_batch(g.text) is not None

    def once(p, g):
        out = parse_batch(g.text)
        return out is None or sorted(a["case_id"] for a in out["answers"]) == sorted(case_of[p.user])

    def number(p, g):
        out = parse_batch(g.text)
        return out is None or all(a["case_id"] in case_of[p.user] for a in out["answers"])

    checks = (Check("lines", lines, "Answer with one line per case, `<case number> | <answer> | <reason>`, nothing else."),
              Check("cases_once", once, "Answer every case in the batch exactly once, using its case number as given."),
              Check("numbers", number, "Use the case numbers as given (1, 2, ...), nothing else, before the first `|`."))
    controller = Controller()
    try:
        with open(path, "a", encoding="utf-8") as f:
            for key, o in controller.stream(work, checks=checks, parse=parse_batch, total=len(work)):
                if not o.ok:
                    logging.warning("%s batch failed %s: %s", who, o.failed, o.generation.text[:300])
                    continue
                for a in o.parsed["answers"]:
                    a["case_id"] = user_of[key][a["case_id"]]
                    f.write(json.dumps({**a, "model": o.generation.model, "prompt_sha": sha[cases[a["case_id"]]["set"]],
                                        "answered_at": _now()}, ensure_ascii=False) + "\n")
                f.flush()
    except ModelUnavailable as exc:
        logging.warning("%s stopped: %s", who, exc)
    finally:
        controller.close()


def report(scope="sample"):
    """Per set and model: the attributions it would add on a set (`sample`, `holdout`, `both`), and how many the reference holds right."""
    cases = _cases()
    names = ["sample", "holdout"] if scope == "both" else [scope]
    sha = {who: {s: _sha(_rules(s) + (ONE_LINE if who == "qwen" else BATCH_FORMAT)) for s in ANSWERS}
           for who in ("qwen", "claude", "codex")}
    answers = {who: _stored(OUT / f"{who}.jsonl", lambda k, w=who: sha[w][cases[k]["set"]])
               for who in sha}
    for s in ANSWERS:
        ref = {}
        for n in names:
            suffix = "" if n == "sample" else f"_{n}"
            ref.update(json.loads((OUT / f"reference_{s}{suffix}.json").read_text())["cases"])
        print(f"\n== {s}: {len(ref)} reference cases, {collections.Counter(v['answer'] for v in ref.values())}")
        for who, got in answers.items():
            ids = [k for k in ref if k in got and got[k]["answer"]]
            if not ids:
                continue
            tp = sum(1 for k in ids if got[k]["answer"] == "yes" and ref[k]["answer"] == "yes")
            fp = [k for k in ids if got[k]["answer"] == "yes" and ref[k]["answer"] != "yes"]
            fn = [k for k in ids if got[k]["answer"] != "yes" and ref[k]["answer"] == "yes"]
            print(f"  {who:6s} answered {len(ids)}: adds {tp + len(fp)}, right {tp} "
                  f"(precision {tp / max(tp + len(fp), 1):.1%}), wrong {len(fp)}, missed {len(fn)} "
                  f"(recall {tp / max(tp + len(fn), 1):.1%})")
            for k in fp:
                print(f"      wrong  {k}: ref {ref[k]['answer']} ({ref[k]['note']}) | {got[k].get('reason', '')}")
            for k in fn[:12]:
                print(f"      missed {k}: said {got[k]['answer']} | {got[k].get('reason', '')}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    step, args = sys.argv[1], sys.argv[2:]
    {"build": build, "sample": sample, "holdout": holdout, "qwen": run_qwen, "report": report,
     "claude": lambda *a: run_api("claude", *a), "codex": lambda *a: run_api("codex", *a)}[step](*args)
