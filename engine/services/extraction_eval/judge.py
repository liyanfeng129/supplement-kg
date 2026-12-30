"""The judges' run: each judge's verdict on every label of a set, surviving interruption (spec 0011.05).

**Interruption is the expected path.** The run spends a subscription whose limits
are not known, so every finished call is stored at once and a rerun skips what is
stored. A quota stop costs only the calls in flight, and one judge stopping does
not stop the other.

**One evaluation, one prompt and one model.** A rerun refuses a file holding
verdicts under another prompt, model id or effort, rather than mixing them. A new
Claude Code version is not a new model: it stays on each verdict.

**The caller pins the prompt.** `expected_prompt_sha` is which prompt this
evaluation uses, so nothing here names one.

**The human set comes first**, so an interrupted run can still be compared with
the human. Each part is in hashed order: within a stratum both are random, and a
partial run stays a fair sample.
"""

from __future__ import annotations

import hashlib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from engine.controllers.claude_controller import ClaudeController
from engine.controllers.codex_controller import CodexController
from engine.models.base_model import ModelUnavailable, Progress, Prompt
from engine.notify import notify
from engine.repositories.dsld.labels import loader as label_sets
from engine.repositories.dsld.runs import loader as runs_loader
from engine.repositories.dsld.runs import store as runs_store
from engine.repositories.dsld.runs.schema import EvalSet
from engine.repositories.prompts import loader as prompts
from engine.services.extraction_eval.schema import JudgeRun, SheetCase, SheetClaim

JUDGES = {"claude": ClaudeController, "codex": CodexController}
PROMPT_ID = "extraction_judge"
GIVE_UP_AFTER = 2  # failure records: the first run's, and the one rerun's


def judge_cases(run_dir: str | Path, eval_set: EvalSet) -> list[SheetCase]:
    """The set's labels as the judges see them: the human part first, each part in `sha256(case_id)` order.

    Raises if the set is missing or stale, and if the run's label set is not the
    one the run was made on: its `passages_sha` differs from the run manifest's.
    """
    sampled = runs_loader.read_pilot(run_dir) if eval_set == "pilot" else runs_loader.read_evaluation_set(run_dir)

    # The run's label set, the one its manifest names and pins.
    manifest = runs_loader.read_manifest(run_dir)
    passages_sha, labels = label_sets.load_flattened(manifest["label_set"])
    if passages_sha != manifest["passages_sha"]:
        raise ValueError(
            f"label set {manifest['label_set']!r} has passages_sha {passages_sha} but run {run_dir} "
            f"was made on {manifest['passages_sha']}: the passages are not the ones it saw"
        )

    ordered = sorted(
        sampled,
        key=lambda c: (not c.label.in_human, hashlib.sha256(c.label.case_id.encode()).hexdigest()),
    )
    return [
        SheetCase(
            case_id=c.label.case_id,
            dsld_id=c.label.dsld_id,
            passage=labels[c.label.dsld_id].passage,
            claims=[
                *(SheetClaim(x.claim_id, "purpose", x.text) for x in c.purpose),
                *(SheetClaim(x.claim_id, "risk", x.text) for x in c.risk),
            ],
        )
        for c in ordered
    ]


def run_judge(
    run_dir: str | Path,
    eval_set: EvalSet,
    judge: str,
    cases: list[SheetCase],
    expected_prompt_sha: str,
    on_progress: Callable[[str, Progress], None] | None = None,
) -> JudgeRun:
    """One judge over the `cases` it has no verdict on, storing each as its call settles.

    A quota or sign-in stop (`ModelUnavailable`) is emailed and returned in
    `stopped`, not raised. Raises before any call if the prompt is not
    `expected_prompt_sha`, or if the judge's file holds verdicts under another
    prompt, model id or effort.
    """
    prompt = prompts.load_judge(PROMPT_ID)
    if prompt.prompt_sha != expected_prompt_sha:
        raise ValueError(
            f"the judge's prompt is {prompt.prompt_sha}, not the expected {expected_prompt_sha}: "
            f"the rulebook or answer format changed"
        )

    controller = JUDGES[judge]()
    try:
        # One prompt and model per file. Only the part of `model` before "@" is the model: the rest is the CLI's version.
        stored = runs_loader.read_judge_verdicts(run_dir, eval_set, judge)
        for r in stored.values():
            if (r["prompt_sha"], r["model"].split("@")[0], r["effort"]) != (
                prompt.prompt_sha, controller.model.model, controller.model.effort,
            ):
                raise ValueError(
                    f"{judge}'s verdicts on {eval_set} hold {r['case_id']} under prompt {r['prompt_sha']}, "
                    f"model {r['model']}, effort {r['effort']}, not prompt {prompt.prompt_sha}, model "
                    f"{controller.model.model}, effort {controller.model.effort}. To judge again, move the file aside."
                )

        # Labels with two failure records are not called again.
        failures = {}
        for f in runs_loader.read_judge_failures(run_dir, eval_set, judge):
            failures[f["case_id"]] = failures.get(f["case_id"], 0) + 1
        given_up = {case_id for case_id, n in failures.items() if n >= GIVE_UP_AFTER}

        # One prompt per label: its passage indented under Text:, its claims with their ids.
        todo = [c for c in cases if c.case_id not in stored and c.case_id not in given_up]
        case_of = {}
        work = []
        for c in todo:
            user = (
                f"Label {c.case_id}\n\nText:\n\n"
                + "\n".join(f"    {line}" for line in c.passage.splitlines())
                + "\n\nClaims:\n\n"
                + ("\n".join(f"    {x.claim_id} {'P' if x.kind == 'purpose' else 'R'}: {x.text}" for x in c.claims)
                   or "    (none)")
            )
            case_of[user] = c
            work.append((c.case_id, Prompt(system=prompt.system, user=user)))

        # Each call stored as it settles; a stop leaves everything finished on disk.
        done = len(stored)
        stopped = ""
        try:
            for case_id, outcome in controller.stream(
                work,
                checks=prompt.checks_for(case_of),
                parse=prompt.parse,
                total=len(work),
                n_already_done=done,
                on_progress=(lambda p: on_progress(judge, p)) if on_progress else None,
            ):
                g = outcome.generation
                now = datetime.now(timezone.utc).isoformat(timespec="seconds")
                if not outcome.ok:
                    runs_store.save_judge_failure(run_dir, eval_set, judge, {
                        "case_id": case_id, "judge": judge, "prompt_sha": prompt.prompt_sha,
                        "attempts": outcome.attempts, "failed": outcome.failed, "text": g.text[:500], "failed_at": now,
                    })
                    failures[case_id] = failures.get(case_id, 0) + 1
                    if failures[case_id] >= GIVE_UP_AFTER:
                        given_up.add(case_id)
                    continue
                v = outcome.parsed["labels"][0]
                runs_store.save_judge_verdict(run_dir, eval_set, judge, {
                    "case_id": v["case_id"], "dsld_id": int(v["case_id"].split(":")[1]),
                    "judge": judge, "model": g.model, "effort": controller.model.effort,
                    "rulebook_sha": prompt.rulebook_sha, "prompt_sha": prompt.prompt_sha,
                    "batch": [case_id], "attempts": outcome.attempts, "judged_at": now,
                    "call_latency_ms": g.latency_ms,
                    "call_tokens": [g.usage.prompt_tokens, g.usage.completion_tokens],
                    "claims": v["claims"], "missed": v["missed"],
                })
                done += 1
        except ModelUnavailable as exc:
            stopped = str(exc)
            notify(
                f"{judge} stopped on {eval_set}",
                f"{Path(run_dir).name}: {done} of {len(cases)} labels judged.\n{stopped}\n"
                f"What is finished is saved: run the judges again after the reset.",
            )
    finally:
        controller.close()
    return JudgeRun(judge, done, len(cases), sorted(given_up), stopped)


def run_judges(
    run_dir: str | Path,
    eval_set: EvalSet,
    expected_prompt_sha: str,
    on_progress: Callable[[str, Progress], None] | None = None,
) -> list[JudgeRun]:
    """Every judge at once, one thread each, then an email with where each stands.

    A judge that stops does not stop the other: it is reported in its `JudgeRun`.
    A refusal (`run_judge`'s `ValueError`) is raised once the others have finished.
    """
    prompt_sha = prompts.load_judge(PROMPT_ID).prompt_sha
    if prompt_sha != expected_prompt_sha:
        raise ValueError(
            f"the judge's prompt is {prompt_sha}, not the expected {expected_prompt_sha}: "
            f"the rulebook or answer format changed"
        )
    cases = judge_cases(run_dir, eval_set)

    with ThreadPoolExecutor(max_workers=len(JUDGES)) as pool:
        futures = {
            judge: pool.submit(run_judge, run_dir, eval_set, judge, cases, expected_prompt_sha, on_progress)
            for judge in JUDGES
        }

    results, errors = [], {}
    for judge, future in futures.items():
        try:
            results.append(future.result())
        except Exception as exc:
            errors[judge] = exc

    notify(
        f"judges finished on {eval_set}",
        "\n".join(
            [f"{Path(run_dir).name}"]
            + [
                f"{r.judge}: {r.done} of {r.total} labels, {len(r.given_up)} given up"
                + (f", stopped: {r.stopped}" if r.stopped else "")
                for r in results
            ]
            + [f"{judge} refused: {exc}" for judge, exc in errors.items()]
        ),
    )
    if errors:
        raise next(iter(errors.values()))
    return results
