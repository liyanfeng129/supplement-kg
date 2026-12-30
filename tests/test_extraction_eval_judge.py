"""The judges' run (spec 0011.05): resumes after any stop, and never mixes prompts or models.

What is pinned: a judge stopped partway loses no label and duplicates none, the other judge finishes,
and a second run calls only what is left; a torn last line is skipped on read and mended before the next
append; another prompt, model id or effort is refused before any call, while another Claude Code version
is not; a failure record survives a stop, and two of them end the retries; the human set comes first,
each part in hashed order; the moved prompt builds the pilot's system text and user turn, and each
moved check has a passing and a failing answer.

The models are stand-ins that answer from the prompt -- no CLI or HTTP call runs.
"""

from __future__ import annotations

import hashlib
import json

import pytest

from engine.controllers.claude_controller import ClaudeController
from engine.controllers.codex_controller import CodexController
from engine.models.base_model import BaseModel, Generation, ModelUnavailable, Prompt, Usage
from engine.repositories.dsld.labels import loader as label_loader
from engine.repositories.dsld.labels import paths as label_paths
from engine.repositories.dsld.labels import store as label_store
from engine.repositories.dsld.runs import loader as runs
from engine.repositories.dsld.runs import paths as run_paths
from engine.repositories.dsld.runs import store as run_store
from engine.repositories.dsld.runs.schema import STRATA
from engine.repositories.prompts import loader as prompts
from engine.services.extraction_eval import judge as judge_service
from engine.services.extraction_eval.profile import build_profile
from engine.services.extraction_eval.sample import build_evaluation_set, build_pilot
from engine.services.extraction_eval.schema import Quota, SheetCase, SheetClaim

PASSAGE = "do not take if pregnant\nsupports healthy joints and eases stiffness\nkeep out of reach of children"
PROMPT_SHA = prompts.load_judge("extraction_judge").prompt_sha

ROWS = [
    *({"dsld_id": i, "status": "ok", "purpose": [{"text": "supports healthy joints"}],
       "risk": [{"text": "do not take if pregnant"}]} for i in range(1, 9)),
    *({"dsld_id": i, "status": "ok", "purpose": [], "risk": []} for i in range(9, 13)),
]

# `both, verbatim`: 2 in the pilot, 6 in the large set, 2 of them for the human. `neither`: 1, 3, 1.
QUOTAS = {s: Quota(0, 0, 0, 0) for s in STRATA}
QUOTAS[("both", "verbatim")] = Quota(2, 1, 6, 2)
QUOTAS[("neither", None)] = Quota(1, 0, 3, 1)


class FakeJudge(BaseModel):
    """Answers each prompt with a correct verdict from its own labels; raises at a set call count."""

    submit = BaseModel.submit

    def __init__(self, stop_after=None, bad=(), model="pinned", effort="medium", version="1"):
        self.model, self.effort, self.version = model, effort, version
        self.stop_after = stop_after
        self.bad = set(bad)
        self.calls: list[str] = []

    def ready(self) -> None:
        pass

    def close(self) -> None:
        pass

    def generate(self, prompt: Prompt, **kwargs) -> Generation:
        if self.stop_after is not None and len(self.calls) >= self.stop_after:
            raise ModelUnavailable("quota")
        case_id = prompt.user.splitlines()[0].removeprefix("Label ")
        self.calls.append(case_id)
        text = "not json" if case_id in self.bad else json.dumps({"labels": [{
            "case_id": case_id,
            "claims": [
                {"claim_id": line.split()[0], "rule": "", "evidence": "", "reason": "", "faithful": "yes",
                 "actual_kind": "purpose" if line.split()[1] == "P:" else "risk", "confidence": "high"}
                for line in map(str.strip, prompt.user.splitlines()) if line.startswith("claim:")
            ],
            "missed": [],
        }]})
        return Generation(text=text, latency_ms=5, usage=Usage(prompt_tokens=10, completion_tokens=2),
                          model=f"{self.model}@cli-{self.version}")


@pytest.fixture
def run(tmp_path, monkeypatch):
    """A profiled run over label set `tiny`, with its pilot and evaluation set drawn."""
    monkeypatch.setattr(label_paths, "LABELS_ROOT", tmp_path / "labels")
    monkeypatch.setattr(run_paths, "RUNS_ROOT", tmp_path / "runs")
    label_loader.reset()
    ids = [r["dsld_id"] for r in ROWS]
    sha = label_store.write_label_set(
        "tiny", [{"dsld_id": i, "name": f"label {i}", "passage": PASSAGE} for i in ids], {}
    )
    d = run_store.new_run("tiny", ids, {"label_set": "tiny", "passages_sha": sha, "config_hash": "abc"})
    run_paths.rows_path(d).write_text("".join(json.dumps(r) + "\n" for r in ROWS))
    build_profile(d)
    build_pilot(d, QUOTAS, 7)
    build_evaluation_set(d, QUOTAS, 7)
    yield d
    label_loader.reset()


@pytest.fixture
def fakes(monkeypatch):
    """Replace both judges' controllers: real controllers, stand-in models. Call with each one's model."""
    monkeypatch.setattr(judge_service, "notify", lambda subject, body: sent.append(subject))
    sent: list[str] = []

    def use(claude: FakeJudge, codex: FakeJudge | None = None):
        monkeypatch.setitem(judge_service.JUDGES, "claude", lambda: ClaudeController(claude, max_attempts=2, in_flight=1))
        monkeypatch.setitem(judge_service.JUDGES, "codex",
                            lambda: CodexController(codex or FakeJudge(), max_attempts=2, in_flight=1))
        return sent

    return use


def _stored_lines(run, judge):
    path = run_paths.eva_path(run, run_paths.judge_name("evaluation_set", judge))
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


# --- Stop and resume ----------------------------------------------------------


def test_a_stopped_judge_loses_nothing_and_the_other_finishes(run, fakes):
    claude, codex = FakeJudge(stop_after=3), FakeJudge()
    sent = fakes(claude, codex)
    by_judge = {r.judge: r for r in judge_service.run_judges(run, "evaluation_set", PROMPT_SHA)}

    assert (by_judge["claude"].done, by_judge["claude"].stopped) == (3, "quota")
    assert (by_judge["codex"].done, by_judge["codex"].stopped) == (9, "")
    assert len(_stored_lines(run, "claude")) == 3
    assert "claude stopped on evaluation_set" in sent and "judges finished on evaluation_set" in sent


def test_a_rerun_calls_only_what_is_left_and_duplicates_nothing(run, fakes):
    fakes(FakeJudge(stop_after=3))
    judge_service.run_judges(run, "evaluation_set", PROMPT_SHA)
    first = {r["case_id"] for r in _stored_lines(run, "claude")}

    again = FakeJudge()
    fakes(again)
    by_judge = {r.judge: r for r in judge_service.run_judges(run, "evaluation_set", PROMPT_SHA)}

    assert not set(again.calls) & first
    assert len(again.calls) == 6
    lines = [r["case_id"] for r in _stored_lines(run, "claude")]
    assert len(lines) == len(set(lines)) == 9
    assert by_judge["claude"].done == 9


def test_a_verdict_is_stored_as_the_pilot_stored_it(run, fakes):
    fakes(FakeJudge())
    judge_service.run_judges(run, "evaluation_set", PROMPT_SHA)
    r = _stored_lines(run, "claude")[0]
    assert list(r) == ["case_id", "dsld_id", "judge", "model", "effort", "rulebook_sha", "prompt_sha", "batch",
                       "attempts", "judged_at", "call_latency_ms", "call_tokens", "claims", "missed"]
    assert r["model"] == "pinned@cli-1" and r["call_tokens"] == [10, 2]


# --- A torn tail --------------------------------------------------------------


def test_a_torn_last_line_is_skipped_on_read_and_mended_before_the_next_append(run):
    run_store.save_judge_verdict(run, "evaluation_set", "claude", {"case_id": "label:1", "n": 1})
    path = run_paths.eva_path(run, run_paths.judge_name("evaluation_set", "claude"))
    with path.open("a") as fh:
        fh.write('{"case_id": "label:2", "n"')

    assert set(runs.read_judge_verdicts(run, "evaluation_set", "claude")) == {"label:1"}

    run_store.save_judge_verdict(run, "evaluation_set", "claude", {"case_id": "label:3", "n": 3})
    assert set(runs.read_judge_verdicts(run, "evaluation_set", "claude")) == {"label:1", "label:3"}
    assert len(path.read_text().splitlines()) == 2


def test_a_whole_last_line_without_its_newline_is_kept(run):
    path = run_paths.eva_path(run, run_paths.judge_name("evaluation_set", "claude"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"case_id": "label:1"}')
    run_store.save_judge_verdict(run, "evaluation_set", "claude", {"case_id": "label:2"})
    assert set(runs.read_judge_verdicts(run, "evaluation_set", "claude")) == {"label:1", "label:2"}


def test_a_bad_line_before_the_tail_raises_naming_it(run):
    path = run_paths.eva_path(run, run_paths.judge_name("evaluation_set", "claude"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"case_id": "label:1"}\nnot json\n{"case_id": "label:2"}\n')
    with pytest.raises(ValueError, match=":2:"):
        runs.read_judge_verdicts(run, "evaluation_set", "claude")


def test_a_torn_failure_line_is_skipped_and_mended(run):
    run_store.save_judge_failure(run, "evaluation_set", "claude", {"case_id": "label:1"})
    path = run_paths.eva_path(run, run_paths.judge_failures_name("evaluation_set", "claude"))
    with path.open("a") as fh:
        fh.write('{"case_id": "lab')
    assert [f["case_id"] for f in runs.read_judge_failures(run, "evaluation_set", "claude")] == ["label:1"]
    run_store.save_judge_failure(run, "evaluation_set", "claude", {"case_id": "label:2"})
    assert [f["case_id"] for f in runs.read_judge_failures(run, "evaluation_set", "claude")] == ["label:1", "label:2"]


# --- Refusals -----------------------------------------------------------------


def test_another_prompt_is_refused_before_any_thread_or_call(run, fakes):
    claude = FakeJudge()
    fakes(claude)
    with pytest.raises(ValueError, match="not the expected"):
        judge_service.run_judges(run, "evaluation_set", "0000000000000000")
    assert claude.calls == []


@pytest.mark.parametrize("change", [{"model": "another"}, {"effort": "high"}])
def test_another_model_or_effort_is_refused_before_any_call(run, fakes, change):
    fakes(FakeJudge(stop_after=1))
    judge_service.run_judges(run, "evaluation_set", PROMPT_SHA)

    changed = FakeJudge(**change)
    fakes(changed)
    with pytest.raises(ValueError, match="move the file aside"):
        judge_service.run_judges(run, "evaluation_set", PROMPT_SHA)
    assert changed.calls == []


def test_verdicts_under_another_prompt_are_refused(run, fakes):
    claude = FakeJudge()
    fakes(claude)
    run_store.save_judge_verdict(run, "evaluation_set", "claude", {
        "case_id": "label:1", "prompt_sha": "old", "model": "pinned@cli-1", "effort": "medium"})
    with pytest.raises(ValueError, match="move the file aside"):
        judge_service.run_judges(run, "evaluation_set", PROMPT_SHA)
    assert claude.calls == []


def test_another_claude_code_version_is_not_another_model(run, fakes):
    fakes(FakeJudge(stop_after=1, version="1"))
    judge_service.run_judges(run, "evaluation_set", PROMPT_SHA)

    updated = FakeJudge(version="2")
    fakes(updated)
    judge_service.run_judges(run, "evaluation_set", PROMPT_SHA)
    assert {r["model"] for r in _stored_lines(run, "claude")} == {"pinned@cli-1", "pinned@cli-2"}


# --- Failures -----------------------------------------------------------------


def test_a_failure_record_survives_a_stop_and_the_label_is_retried_once(run, fakes):
    cases = judge_service.judge_cases(run, "evaluation_set")
    bad = cases[0].case_id

    # The label fails, then the quota ends the run: its record is on disk.
    fakes(FakeJudge(stop_after=3, bad=[bad]))
    judge_service.run_judges(run, "evaluation_set", PROMPT_SHA)
    assert [f["case_id"] for f in runs.read_judge_failures(run, "evaluation_set", "claude")] == [bad]

    # One rerun tries it again; it fails again, and is given up on.
    second = FakeJudge(bad=[bad])
    fakes(second)
    by_judge = {r.judge: r for r in judge_service.run_judges(run, "evaluation_set", PROMPT_SHA)}
    assert bad in second.calls
    assert by_judge["claude"].given_up == [bad]
    assert by_judge["claude"].done == 8

    # After two records it is never called again.
    third = FakeJudge()
    fakes(third)
    by_judge = {r.judge: r for r in judge_service.run_judges(run, "evaluation_set", PROMPT_SHA)}
    assert third.calls == []
    assert by_judge["claude"].given_up == [bad]


def test_a_label_that_passes_on_its_rerun_is_not_given_up(run, fakes):
    bad = judge_service.judge_cases(run, "evaluation_set")[0].case_id
    fakes(FakeJudge(bad=[bad]))
    judge_service.run_judges(run, "evaluation_set", PROMPT_SHA)

    fakes(FakeJudge())
    by_judge = {r.judge: r for r in judge_service.run_judges(run, "evaluation_set", PROMPT_SHA)}
    assert by_judge["claude"].given_up == []
    assert by_judge["claude"].done == 9


# --- Order --------------------------------------------------------------------


def test_the_human_set_comes_first_each_part_in_hashed_order(run):
    sampled = runs.read_evaluation_set(run)
    key = lambda i: hashlib.sha256(i.encode()).hexdigest()
    human = sorted((c.label.case_id for c in sampled if c.label.in_human), key=key)
    rest = sorted((c.label.case_id for c in sampled if not c.label.in_human), key=key)

    assert [c.case_id for c in judge_service.judge_cases(run, "evaluation_set")] == human + rest
    assert len(human) == 3


def test_a_stopped_run_has_finished_the_human_set_first(run, fakes):
    fakes(FakeJudge(stop_after=3))
    judge_service.run_judges(run, "evaluation_set", PROMPT_SHA)
    human = {c.label.case_id for c in runs.read_evaluation_set(run) if c.label.in_human}
    assert {r["case_id"] for r in _stored_lines(run, "claude")} == human


# --- The moved prompt ---------------------------------------------------------


def test_the_system_text_is_the_rulebook_then_the_answer_format():
    p = prompts.load_judge("extraction_judge")
    rulebook = prompts.load_rulebook("extraction_judge")
    assert p.system.startswith(rulebook + "\n\n## Answer format\n")
    assert p.system.endswith("never the claim itself.")
    assert p.rulebook_sha == hashlib.sha256(rulebook.encode()).hexdigest()[:16]
    assert p.prompt_sha == hashlib.sha256(p.system.encode()).hexdigest()[:16]


def test_the_user_turn_is_the_pilot_s(run, fakes):
    seen = []
    fake = FakeJudge()
    original = fake.generate
    fake.generate = lambda prompt, **kw: (seen.append(prompt.user), original(prompt, **kw))[1]
    fakes(fake)
    judge_service.run_judges(run, "evaluation_set", PROMPT_SHA)

    with_claims = next(u for u in seen if "claim:" in u)
    case_id = with_claims.splitlines()[0].removeprefix("Label ")
    n = case_id.split(":")[1]
    assert with_claims == (
        f"Label label:{n}\n\nText:\n\n"
        "    do not take if pregnant\n"
        "    supports healthy joints and eases stiffness\n"
        "    keep out of reach of children\n\n"
        "Claims:\n\n"
        f"    claim:{n}:purpose:0 P: supports healthy joints\n"
        f"    claim:{n}:risk:0 R: do not take if pregnant"
    )
    without = next(u for u in seen if "claim:" not in u)
    assert without.endswith("\n\nClaims:\n\n    (none)")


CASE = SheetCase("label:1", 1, PASSAGE, [
    SheetClaim("claim:1:purpose:0", "purpose", "supports healthy joints"),
    SheetClaim("claim:1:risk:0", "risk", "do not take if pregnant"),
])


def _answer(claims=None, missed=(), case_id="label:1"):
    """A correct answer on `CASE`; the arguments replace its parts."""
    base = [
        {"claim_id": "claim:1:purpose:0", "rule": "", "evidence": "", "reason": "", "faithful": "yes",
         "actual_kind": "purpose", "confidence": "high"},
        {"claim_id": "claim:1:risk:0", "rule": "", "evidence": "", "reason": "", "faithful": "yes",
         "actual_kind": "risk", "confidence": "high"},
    ]
    return json.dumps({"labels": [{"case_id": case_id, "claims": base if claims is None else claims, "missed": list(missed)}]})


def _failed(text):
    """The names of the checks an answer on `CASE` fails."""
    prompt = Prompt(system="", user="the turn")
    g = Generation(text=text, latency_ms=1)
    return [c.name for c in prompts.load_judge("extraction_judge").checks_for({"the turn": CASE}) if not c.passes(prompt, g)]


MISSED = {"quote": "eases stiffness", "kind": "purpose", "rule": "def.purpose", "confidence": "high"}
CLAIM = {"claim_id": "claim:1:purpose:0", "rule": "", "evidence": "", "reason": "", "faithful": "yes",
         "actual_kind": "purpose", "confidence": "high"}
RISK = {**CLAIM, "claim_id": "claim:1:risk:0", "actual_kind": "risk"}


def test_a_correct_answer_passes_every_check():
    assert _failed(_answer()) == []
    assert _failed(_answer(missed=[MISSED])) == []
    assert _failed("```json\n" + _answer() + "\n```") == []


@pytest.mark.parametrize("text, check", [
    ("not json", "is_json"),
    (_answer(case_id="label:2"), "labels_once"),
    (_answer(claims=[CLAIM]), "claims_once"),
    (_answer(claims=[{**CLAIM, "rule": "D1", "reason": "r", "faithful": "maybe"}, RISK]), "fields_closed"),
    (_answer(claims=[{**CLAIM, "rule": "R1", "reason": "r", "faithful": "invented"}, RISK]), "fields_closed"),
    (_answer(claims=[{**CLAIM, "actual_kind": "neither"}, RISK]), "note_given"),
    (_answer(claims=[{**CLAIM, "evidence": "not on the label"}, RISK]), "evidence_in_passage"),
    (_answer(missed=[{**MISSED, "quote": "not on the label"}]), "missed_in_passage"),
    (_answer(missed=[{**MISSED, "quote": "healthy joints"}]), "missed_not_claimed"),
])
def test_each_check_fails_its_own_rule_alone(text, check):
    assert _failed(text) == [check]
