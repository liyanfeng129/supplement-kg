"""The attribution check (spec 0014): local Qwen decides the labels spec 0009 leaves open.

One question per label marked `open = "label"`: is the product its one ingredient's product?
A `yes` gives every open claim of the label to that ingredient; anything else leaves the
rules' answer. The question is the one measured in spec 0014's round 2.
"""

from __future__ import annotations

import collections
import dataclasses
from pathlib import Path
from typing import Callable

from engine.controllers.qwen_controller import QwenController
from engine.models.base_model import Progress, Prompt
from engine.repositories.prompts import loader as prompts
from engine.services.ingredient_attribution.schema import ClaimAttribution

PROMPT_ID = "attribution_check"
_NUTRITION_FACTS_PATH = Path(__file__).with_name("nutrition_facts.txt")
_MAX_CLAIMS = 5  # claims shown: up to 3 purpose, then risks

# The model the check was measured on; tests swap in a controller over a stand-in model.
CONTROLLER: Callable[[], QwenController] = QwenController


def run_check(
    attributions: list[ClaimAttribution],
    records: list[dict],
    on_progress: Callable[[Progress], None] | None = None,
) -> list[ClaimAttribution]:
    """Ask the model about every `open = "label"` label once; apply its `yes` answers.

    Returns every attribution, in input order. An open claim of a label answered `yes` becomes
    `single_ingredient` to its candidates with `decided_by = "model"`, keeping `open` and
    `candidates` as the record of what was asked. `no`, `unsure` and an answer that fails its
    check after the retries leave it as it was. A model that cannot be readied raises
    `ModelUnavailable`. No I/O beyond reading the prompt and the Nutrition Facts list.
    """
    spec = prompts.load(PROMPT_ID)
    nutrition_facts = {line.strip() for line in _NUTRITION_FACTS_PATH.read_text(encoding="utf-8").splitlines()
                       if line.strip() and not line.lstrip().startswith("#")}
    record_of = {int(r["id"]): r for r in records}

    # 1. One prompt per label with an open label question, built from the label as it reads.
    claims_of = collections.defaultdict(list)
    for a in attributions:
        claims_of[a.dsld_id].append(a)
    work = []
    for dsld_id, claims in claims_of.items():
        opened = [a for a in claims if a.open == "label"]
        if not opened:
            continue
        record = record_of[dsld_id]

        # The ingredient rows as a tree, Nutrition Facts lines marked.
        tree, stack = [], [(row, 1) for row in reversed(record.get("ingredientRows") or [])]
        while stack:
            row, depth = stack.pop()
            if row.get("ingredientGroup") in nutrition_facts:
                tree.append("  " * depth + f"- {row.get('name')} [Nutrition Facts line]")
            else:
                tree.append("  " * depth + f"- {row.get('name')} ({row.get('category')}; "
                                           f"group: {row.get('ingredientGroup')})")
            stack += [(nested, depth + 1) for nested in reversed(row.get("nestedRows") or [])]
        others = ", ".join(o.get("name") or "" for o in
                           ((record.get("otheringredients") or {}).get("ingredients") or [])) or "none"

        # Up to three purpose claims, then risk claims up to five in all.
        shown = [("P", a.text) for a in claims if a.kind == "purpose"][:3]
        shown += [("R", a.text) for a in claims if a.kind == "risk"][:_MAX_CLAIMS - len(shown)]

        candidates = opened[0].candidates
        names = ", ".join(dict.fromkeys(c.name for c in candidates))
        user = (f"Product name: {record.get('fullName') or ''}\nIngredient rows:\n" + "\n".join(tree)
                + f"\nOther ingredients: {others}\nClaims:\n"
                + "\n".join(f"  - {k}: {t}" for k, t in shown)
                + f"\nActive ingredient: {names} (group: {candidates[0].group or 'none'})")
        work.append((dsld_id, Prompt(system=spec.system, user=user, stop=spec.stop, max_tokens=spec.max_tokens)))

    # 2. Ask; keep the labels answered `yes`.
    yes = set()
    if work:
        controller = CONTROLLER()
        try:
            for dsld_id, outcome in controller.stream(work, checks=spec.checks, parse=spec.parse,
                                                      total=len(work), on_progress=on_progress):
                if outcome.ok and outcome.parsed["answer"] == "yes":
                    yes.add(dsld_id)
        finally:
            controller.close()

    # 3. Apply: only an open claim of a `yes` label changes.
    return [
        dataclasses.replace(a, basis="single_ingredient", ingredients=a.candidates, decided_by="model")
        if a.open == "label" and a.dsld_id in yes else a
        for a in attributions
    ]
