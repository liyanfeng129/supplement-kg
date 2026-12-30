"""The entry to read a prompt by id.

A prompt is a folder here: `<id>/prompt.md` is the system text, `<id>/checks.py`
holds `CHECKS`, `<id>/parse.py` holds `parse`, and `<id>/__init__.py` holds
`STOP` and `MAX_TOKENS`.

An embedding instruction is a folder too, holding only `<id>/instruction.md`:
one sentence, and no Python files, because an embedding has no checks, parser,
stop sequences or budget.

A rulebook is `<id>/rulebook.md`: the rules a judge and the human both apply,
read as text (spec 0011.03).

A judge's prompt is a rulebook folder with `<id>/answer_format.md`, `<id>/checks.py`
holding `checks_for`, and `<id>/parse.py` holding `parse` (spec 0011.05).

A span model has no prompt, only label names: `<id>/gliner_labels.toml`, one per target type (spec 0015).
"""

from __future__ import annotations

import hashlib
import importlib
import tomllib
from pathlib import Path

from engine.repositories.prompts.schema import JudgePrompt, PromptSpec

PROMPTS_DIR = Path(__file__).resolve().parent


def load(prompt_id: str) -> PromptSpec:
    """The system prompt `prompt_id` with its checks, parser, stop sequences and budget."""
    folder = PROMPTS_DIR / prompt_id
    if not (folder / "prompt.md").is_file():
        known = sorted(p.parent.name for p in PROMPTS_DIR.glob("*/prompt.md"))
        raise KeyError(f"no prompt {prompt_id!r}; known: {known}")

    package = importlib.import_module(f"engine.repositories.prompts.{prompt_id}")
    checks = importlib.import_module(f"engine.repositories.prompts.{prompt_id}.checks")
    parse = importlib.import_module(f"engine.repositories.prompts.{prompt_id}.parse")
    return PromptSpec(
        system=(folder / "prompt.md").read_text().rstrip("\n"),
        checks=tuple(checks.CHECKS),
        parse=parse.parse,
        stop=tuple(package.STOP),
        max_tokens=package.MAX_TOKENS,
    )


def load_instruction(prompt_id: str) -> str:
    """The embedding instruction `prompt_id`: the sentence in `<id>/instruction.md`."""
    path = PROMPTS_DIR / prompt_id / "instruction.md"
    if not path.is_file():
        known = sorted(p.parent.name for p in PROMPTS_DIR.glob("*/instruction.md"))
        raise KeyError(f"no instruction {prompt_id!r}; known: {known}")
    return path.read_text().rstrip("\n")


def load_rulebook(prompt_id: str) -> str:
    """The rulebook `prompt_id`: the text of `<id>/rulebook.md`."""
    path = PROMPTS_DIR / prompt_id / "rulebook.md"
    if not path.is_file():
        known = sorted(p.parent.name for p in PROMPTS_DIR.glob("*/rulebook.md"))
        raise KeyError(f"no rulebook {prompt_id!r}; known: {known}")
    return path.read_text().rstrip("\n")


def load_judge(prompt_id: str) -> JudgePrompt:
    """The judge's prompt `prompt_id`: the rulebook, then its answer format, with both hashes."""
    rulebook = load_rulebook(prompt_id)
    answer_format = (PROMPTS_DIR / prompt_id / "answer_format.md").read_text().rstrip("\n")
    system = rulebook + "\n\n" + answer_format
    checks = importlib.import_module(f"engine.repositories.prompts.{prompt_id}.checks")
    parse = importlib.import_module(f"engine.repositories.prompts.{prompt_id}.parse")
    return JudgePrompt(
        system=system,
        rulebook_sha=hashlib.sha256(rulebook.encode()).hexdigest()[:16],
        prompt_sha=hashlib.sha256(system.encode()).hexdigest()[:16],
        checks_for=checks.checks_for,
        parse=parse.parse,
    )


def load_gliner_labels(prompt_id: str) -> dict[str, str]:
    """The label names of `prompt_id` for a span model: target type -> wording, from `<id>/gliner_labels.toml`."""
    path = PROMPTS_DIR / prompt_id / "gliner_labels.toml"
    if not path.is_file():
        known = sorted(p.parent.name for p in PROMPTS_DIR.glob("*/gliner_labels.toml"))
        raise KeyError(f"no GLiNER labels {prompt_id!r}; known: {known}")
    return tomllib.loads(path.read_text())
