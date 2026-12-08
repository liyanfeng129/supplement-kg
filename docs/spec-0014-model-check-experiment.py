"""Spec 0014's experiment: local Qwen answers the open attribution cases, Claude judges a check set of 1,000.

The cases are what spec 0009's revised rule leaves open on `full214780-r4-2610131822-0` (walked by
docs/spec-0009-single-ingredient-check.py):

- question 1, one per `unconfirmed` label: one ingredient by its rows, its name does not name it;
- question 2, one per `other_named` claim on a confirmed label.

The check set is all question-2 cases plus a seeded random draw of question-1 cases, 1,000 in all.
Qwen answers every case, check set first; Claude answers the check set blind to Qwen, ten cases a
call, by the same rules. Every answer is appended as it settles, so a rerun resumes. Run from the
repo root:

    .venv/bin/python docs/spec-0014-model-check-experiment.py build
    .venv/bin/python docs/spec-0014-model-check-experiment.py holdout
    .venv/bin/python docs/spec-0014-model-check-experiment.py qwen [check|holdout|all]
    .venv/bin/python docs/spec-0014-model-check-experiment.py claude [check_set|holdout]
    .venv/bin/python docs/spec-0014-model-check-experiment.py report [check_set|holdout]

Outputs in data/dsld/runs/full214780-r4-2610131822-0/attribution_check/. Every answer carries its prompt's
sha; a changed prompt answers afresh, and the report reads only the current prompts' answers. Round 1's
answers, under the first wording, are kept in v1/.
"""

import collections
import hashlib
import importlib.util
import json
import logging
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, ".")
from engine.controllers.claude_controller import ClaudeController  # noqa: E402
from engine.controllers.qwen_controller import QwenController  # noqa: E402
from engine.models.base_model import ModelUnavailable, Prompt  # noqa: E402
from engine.notify import notify  # noqa: E402
from engine.repositories.dsld.raw import loader as raw  # noqa: E402
from engine.repositories.dsld.runs import loader as runs  # noqa: E402
from engine.repositories.prompts import loader as prompts  # noqa: E402

_spec = importlib.util.spec_from_file_location("check", "docs/spec-0009-single-ingredient-check.py")
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

OUT = Path(check.RUN) / "attribution_check"
CHECK_SET_SIZE = 1000
SEED = 2026
JUDGE_BATCH = 10
MAX_CLAIMS = 5  # claims shown for question 1: up to 3 purpose, then risks
NUTRITION_FACTS = check.NUTRITION_FACTS | {"Sodium"}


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


def _active(actives):
    names = ", ".join(dict.fromkeys(row.get("name") or "" for _, row in actives))
    group = actives[0][0]
    return f"{names} (group: {'none' if group == 'TBD' else group})"


def build():
    """Write cases.jsonl (every open case) and check_set.json (the 1,000 case ids)."""
    OUT.mkdir(parents=True, exist_ok=True)
    cases = []
    for r in runs.read_rows(check.RUN):
        if r["status"] != "ok" or not (r["purpose"] or r["risk"]):
            continue
        rec = raw.load_raw(r["dsld_id"])
        actives, _ = check.walk(rec, NUTRITION_FACTS)
        if not check.one_ingredient(actives):
            continue
        name = rec.get("fullName") or ""
        others = check.other_ingredients(rec)
        other_names = ", ".join(o.get("name") or "" for o in ((rec.get("otheringredients") or {}).get("ingredients") or [])) or "none"
        if not check.confirmed(actives, name):
            shown = [("P", c["text"]) for c in r["purpose"][:3]]
            shown += [("R", c["text"]) for c in r["risk"][:MAX_CLAIMS - len(shown)]]
            body = (f"Product name: {name}\nIngredient rows:\n" + "\n".join(_tree(rec["ingredientRows"] or []))
                    + f"\nOther ingredients: {other_names}\nClaims:\n"
                    + "\n".join(f"  - {k}: {t}" for k, t in shown)
                    + f"\nActive ingredient: {_active(actives)}")
            cases.append({"case_id": f"q1:{r['dsld_id']}", "question": "1", "dsld_id": r["dsld_id"],
                          "n_claims": len(r["purpose"]) + len(r["risk"]), "body": body})
            continue
        for kind in ("purpose", "risk"):
            for i, c in enumerate(r[kind]):
                if check.names_other_only(c["text"], actives, others):
                    body = (f"Product name: {name}\nActive ingredient: {_active(actives)}\n"
                            f"Other ingredients: {other_names}\nClaim ({kind}): {c['text']}")
                    cases.append({"case_id": f"q2:{r['dsld_id']}:{kind}:{i}", "question": "2",
                                  "dsld_id": r["dsld_id"], "n_claims": 1, "body": body})
    with open(OUT / "cases.jsonl", "w", encoding="utf-8") as f:
        for c in cases:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    q1 = [c["case_id"] for c in cases if c["question"] == "1"]
    q2 = [c["case_id"] for c in cases if c["question"] == "2"]
    chosen = q2 + random.Random(SEED).sample(q1, CHECK_SET_SIZE - len(q2))
    (OUT / "check_set.json").write_text(json.dumps({"seed": SEED, "question_2": len(q2),
                                                    "question_1": CHECK_SET_SIZE - len(q2), "case_ids": chosen}))
    print(f"{len(q1)} question-1 cases, {len(q2)} question-2 cases; check set {len(chosen)}")


def _cases():
    return [json.loads(line) for line in open(OUT / "cases.jsonl", encoding="utf-8")]


def _stored(path, prompt_sha=None):
    """Answers already in `path`, under `prompt_sha` when given: a changed prompt starts afresh."""
    if not path.exists():
        return {}
    return {r["case_id"]: r for r in map(json.loads, open(path, encoding="utf-8"))
            if prompt_sha is None or r.get("prompt_sha") == prompt_sha}


def holdout(n=300):
    """holdout.json: `n` question-1 cases outside the check set and still unconfirmed by the current rule."""
    chosen = set(json.loads((OUT / "check_set.json").read_text())["case_ids"])
    pool = []
    for c in _cases():
        if c["question"] != "1" or c["case_id"] in chosen:
            continue
        rec = raw.load_raw(c["dsld_id"])
        actives, _ = check.walk(rec, NUTRITION_FACTS)
        if not check.confirmed(actives, rec.get("fullName") or ""):
            pool.append(c["case_id"])
    picked = random.Random(SEED + 1).sample(pool, n)
    (OUT / "holdout.json").write_text(json.dumps({"seed": SEED + 1, "question_1": n, "case_ids": picked}))
    print(f"holdout: {n} of {len(pool)} unconfirmed question-1 cases outside the check set")


def _set(name):
    return json.loads((OUT / f"{name}.json").read_text())["case_ids"]


def run_qwen(scope="all"):
    """Qwen's answer to every case, or to one set (`check`, `holdout`), that set first, appended to qwen.jsonl."""
    spec = prompts.load("attribution_check")
    sha = hashlib.sha256(spec.system.encode()).hexdigest()[:16]
    chosen = _set("holdout" if scope == "holdout" else "check_set")
    in_set = set(chosen)
    cases = {c["case_id"]: c for c in _cases()}
    order = chosen + ([k for k in cases if k not in in_set] if scope == "all" else [])
    path = OUT / "qwen.jsonl"
    stored = _stored(path, sha)
    todo = [k for k in order if k not in stored]
    work = [(k, Prompt(system=spec.system, user=f"Question {cases[k]['question']}\n\n{cases[k]['body']}",
                       stop=spec.stop, max_tokens=spec.max_tokens)) for k in todo]
    controller = QwenController()
    done = 0
    try:
        with open(path, "a", encoding="utf-8") as f:
            for k, outcome in controller.stream(work, checks=spec.checks, parse=spec.parse, total=len(work),
                                                n_already_done=len(stored), on_progress=_log_progress("qwen")):
                f.write(json.dumps({
                    "case_id": k, "ok": outcome.ok, "answer": outcome.parsed["answer"] if outcome.ok else None,
                    "failed": outcome.failed, "attempts": outcome.attempts, "text": outcome.generation.text[:200],
                    "latency_ms": outcome.generation.latency_ms, "prompt_sha": sha, "answered_at": _now(),
                }) + "\n")
                f.flush()
                done += 1
    finally:
        controller.close()
    notify("attribution check: qwen finished", f"{done} cases answered this session ({len(stored) + done} in all).")


def run_claude(name="check_set"):
    """Claude's blind answer to every case of a set, ten a call, appended to claude.jsonl."""
    judge = prompts.load_judge("attribution_check_judge")
    chosen = _set(name)
    cases = {c["case_id"]: c for c in _cases()}
    path = OUT / "claude.jsonl"
    stored = _stored(path, judge.prompt_sha)
    todo = [k for k in chosen if k not in stored]
    random.Random(SEED).shuffle(todo)  # mix the two questions within a call
    case_of, work = {}, []
    for i in range(0, len(todo), JUDGE_BATCH):
        batch = todo[i:i + JUDGE_BATCH]
        user = "\n\n".join(f"Case {k}\nQuestion {cases[k]['question']}\n{cases[k]['body']}" for k in batch)
        case_of[user] = {k: cases[k]["question"] for k in batch}
        work.append((i // JUDGE_BATCH, Prompt(system=judge.system, user=user)))
    controller = ClaudeController()
    done, stopped = 0, ""
    try:
        with open(path, "a", encoding="utf-8") as f:
            for _, outcome in controller.stream(work, checks=judge.checks_for(case_of), parse=judge.parse,
                                                total=len(work), on_progress=_log_progress("claude")):
                if not outcome.ok:
                    logging.warning("claude batch failed %s: %s", outcome.failed, outcome.generation.text[:300])
                    continue
                g = outcome.generation
                for a in outcome.parsed["answers"]:
                    f.write(json.dumps({
                        "case_id": a["case_id"], "answer": a["answer"], "reason": a["reason"],
                        "model": g.model, "effort": controller.model.effort, "prompt_sha": judge.prompt_sha,
                        "attempts": outcome.attempts, "answered_at": _now(),
                    }, ensure_ascii=False) + "\n")
                    done += 1
                f.flush()
    except ModelUnavailable as exc:
        stopped = str(exc)
    finally:
        controller.close()
    notify("attribution check: claude finished" + (" (stopped)" if stopped else ""),
           f"{done} cases answered this session ({len(stored) + done} of {len(chosen)}).\n{stopped}")


def _log_progress(who):
    def show(p):
        if p.done % 50 == 0 or p.done == p.total:
            print(f"[{_now()}] {who} {p.done}/{p.total} {p.detail}", flush=True)
    return show


def report(name="check_set"):
    """Qwen against the reference on a set, per question; Qwen's answers on every case."""
    cases = {c["case_id"]: c for c in _cases()}
    chosen = _set(name)
    qwen_sha = hashlib.sha256(prompts.load("attribution_check").system.encode()).hexdigest()[:16]
    qwen = _stored(OUT / "qwen.jsonl", qwen_sha)
    claude = _stored(OUT / "claude.jsonl", prompts.load_judge("attribution_check_judge").prompt_sha)
    print(f"qwen prompt {qwen_sha}, judge prompt {prompts.load_judge('attribution_check_judge').prompt_sha}")
    adds = {"1": "yes", "2": "ingredient"}
    # The reference: Claude's answer, or my verdict where I read a round-2 disagreement (adjudicated.json).
    adjudicated = json.loads((OUT / "adjudicated.json").read_text())["cases"] if (OUT / "adjudicated.json").exists() else {}
    for k, v in adjudicated.items():
        if k in claude:
            claude[k] = {**claude[k], "answer": v["answer"], "reason": "adjudicated: " + (v["note"] or claude[k]["reason"])}
    print(f"reference: Claude's answers, {len(adjudicated)} replaced by adjudicated.json")
    for q in ("1", "2"):
        ids = [k for k in chosen if cases[k]["question"] == q and k in qwen and k in claude]
        pair = collections.Counter((qwen[k]["answer"], claude[k]["answer"]) for k in ids)
        print(f"\nquestion {q}: {len(ids)} check-set cases with both answers")
        print("  qwen \\ claude: " + ", ".join(f"{a}/{b}={n}" for (a, b), n in sorted(pair.items(), key=str)))
        add = adds[q]
        tp = sum(n for (a, b), n in pair.items() if a == add and b == add)
        fp = sum(n for (a, b), n in pair.items() if a == add and b != add)
        fn = sum(n for (a, b), n in pair.items() if a != add and b == add)
        print(f"  qwen adds ({add}): {tp + fp}; Claude agrees on {tp} (precision {tp / max(tp + fp, 1):.1%}); "
              f"Claude adds {tp + fn}, qwen finds {tp} of them (recall {tp / max(tp + fn, 1):.1%})")
        for k in [k for k in ids if (qwen[k]["answer"] == add) != (claude[k]["answer"] == add)][:40]:
            print(f"    {k}: qwen {qwen[k]['answer']}, claude {claude[k]['answer']} ({claude[k]['reason']})")
        everything = [k for k in cases if cases[k]["question"] == q and k in qwen]
        answers = collections.Counter(qwen[k]["answer"] for k in everything)
        claims = sum(cases[k]["n_claims"] for k in everything if qwen[k]["answer"] == add)
        print(f"  all cases: {len(everything)} answered by qwen: {dict(answers)}; claims it would add: {claims}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    step = sys.argv[1]
    args = sys.argv[2:3]
    {"build": build, "holdout": holdout, "qwen": lambda: run_qwen(*(args or ["all"])),
     "claude": lambda: run_claude(*args), "report": lambda: report(*args)}[step]()
