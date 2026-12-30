"""run_check asks the model once per open label and applies only its `yes` (spec 0014).

What is pinned: one prompt per `open = "label"` label, whatever its number of claims, holding the
label as it reads (product name, ingredient rows with Nutrition Facts lines marked, other
ingredients, up to three purpose claims then risks up to five, the active ingredient); a `yes`
turns every open claim of that label into `single_ingredient` to its candidates with
`decided_by = "model"`, keeping `open` and `candidates`; `no`, `unsure` and an answer that fails
its check after the retries change nothing; claims that are not open never change; the output
keeps the input order; no open label means no model; a model that cannot be readied raises.

The model is a stand-in answering by product name: no GPU, no server.
"""

from __future__ import annotations

import pytest

from engine.controllers.qwen_controller import QwenController
from engine.models.base_model import BaseModel, Generation, ModelUnavailable, Prompt, Usage
from engine.services.ingredient_attribution import (
    ClaimAttribution,
    IngredientRef,
    check,
    run_check,
)


class ByName(BaseModel):
    """Answers each prompt with the reply set for the product name on its first line."""

    submit = BaseModel.submit

    def __init__(self, replies, fail_ready=None):
        self.replies = replies
        self.fail_ready = fail_ready
        self.seen: list[Prompt] = []

    def ready(self) -> None:
        if self.fail_ready:
            raise ModelUnavailable(self.fail_ready)

    def close(self) -> None:
        pass

    def generate(self, prompt: Prompt) -> Generation:
        self.seen.append(prompt)
        name = prompt.user.splitlines()[0].removeprefix("Product name: ")
        return Generation(text=self.replies[name], latency_ms=1, usage=Usage(prompt_tokens=10, completion_tokens=3))


@pytest.fixture
def model(monkeypatch):
    """Install a stand-in model behind the check's controller; returns a setter for its replies."""

    def install(replies, fail_ready=None):
        fake = ByName(replies, fail_ready)
        monkeypatch.setattr(check, "CONTROLLER", lambda: QwenController(fake, max_attempts=2, in_flight=1))
        return fake

    return install


IODINE = IngredientRef(group="Iodine", ingredient_id=11, name="Iodine")
CALCIUM = IngredientRef(group="Calcium", ingredient_id=21, name="Calcium")
ZINC = IngredientRef(group="Zinc", ingredient_id=31, name="Zinc")


def record(dsld_id, name, rows, others=("Cellulose",)):
    return {"id": dsld_id, "fullName": name, "ingredientRows": rows,
            "otheringredients": {"ingredients": [{"name": o} for o in others]}}


def row(name, group, category="mineral", nested=()):
    return {"name": name, "ingredientGroup": group, "category": category, "nestedRows": list(nested)}


def claim(dsld_id, kind, index, text, ref=None, open_=None, basis="product_level"):
    """An attribution as spec 0009's `attribute` gives it."""
    return ClaimAttribution(dsld_id=dsld_id, kind=kind, index=index, text=text, basis=basis,
                            ingredients=(ref,) if basis != "product_level" else (),
                            open=open_, candidates=(ref,) if open_ else ())


KELP = record(1, "Kelp", [row("Calories", "Calories", "other"), row("Iodine", "Iodine")])
WHEY = record(2, "Whey HD", [row("Calcium", "Calcium")])
MULTI = record(3, "Zinc Plus", [row("Zinc", "Zinc"), row("Calcium", "Calcium")])


def kelp_claims():
    return [
        claim(1, "purpose", 0, "supports thyroid health", IODINE, "label"),
        claim(1, "purpose", 1, "iodine supports thyroid function", IODINE, basis="named_in_claim"),
        claim(1, "risk", 0, "consult a doctor if pregnant", IODINE, "label"),
    ]


def test_a_yes_gives_the_labels_open_claims_to_its_ingredient(model):
    model({"Kelp": "answer: yes"})
    atts = kelp_claims()

    out = run_check(atts, [KELP])

    assert [a.basis for a in out] == ["single_ingredient", "named_in_claim", "single_ingredient"]
    assert out[0].ingredients == (IODINE,) and out[0].decided_by == "model"
    assert out[0].open == "label" and out[0].candidates == (IODINE,)
    assert out[1] == atts[1]  # not open: untouched, still decided by rule
    assert out[1].decided_by == "rule"


@pytest.mark.parametrize("reply", ["answer: no", "answer: unsure", "the product is whey"])
def test_anything_but_yes_leaves_the_rules_answer(model, reply):
    model({"Whey HD": reply})
    atts = [claim(2, "purpose", 0, "builds lean muscle", CALCIUM, "label")]

    assert run_check(atts, [WHEY]) == atts


def test_one_prompt_per_label_holding_the_label_as_it_reads(model):
    fake = model({"Kelp": "answer: no"})
    atts = [claim(1, "purpose", i, f"purpose {i}", IODINE, "label") for i in range(4)]
    atts += [claim(1, "risk", i, f"risk {i}", IODINE, "label") for i in range(4)]

    run_check(atts, [KELP])

    [prompt] = fake.seen
    assert prompt.user == (
        "Product name: Kelp\n"
        "Ingredient rows:\n"
        "  - Calories [Nutrition Facts line]\n"
        "  - Iodine (mineral; group: Iodine)\n"
        "Other ingredients: Cellulose\n"
        "Claims:\n"
        "  - P: purpose 0\n"
        "  - P: purpose 1\n"
        "  - P: purpose 2\n"
        "  - R: risk 0\n"
        "  - R: risk 1\n"
        "Active ingredient: Iodine (group: Iodine)"
    )
    assert prompt.max_tokens == 16


def test_nested_rows_are_indented_under_their_parent(model):
    fake = model({"Fish Oil": "answer: no"})
    oil = IngredientRef(group="Fish Oil", ingredient_id=41, name="Fish Oil")
    rec = record(4, "Fish Oil", [row("Fish Oil", "Fish Oil", "fat", nested=[row("DHA", "DHA", "fatty acid")])],
                 others=())

    run_check([claim(4, "purpose", 0, "heart health", oil, "label")], [rec])

    assert "  - Fish Oil (fat; group: Fish Oil)\n    - DHA (fatty acid; group: DHA)\nOther ingredients: none" \
        in fake.seen[0].user


def test_only_open_labels_are_asked_and_the_order_is_kept(model):
    fake = model({"Kelp": "answer: yes", "Whey HD": "answer: no"})
    multi = [claim(3, "purpose", 0, "immune support with zinc and calcium", ZINC, basis="named_in_claim")]
    atts = [*kelp_claims()[:1], *multi, claim(2, "purpose", 0, "builds muscle", CALCIUM, "label"),
            *kelp_claims()[1:]]

    out = run_check(atts, [KELP, WHEY, MULTI])

    assert sorted(p.user.splitlines()[0] for p in fake.seen) == ["Product name: Kelp", "Product name: Whey HD"]
    assert [(a.dsld_id, a.kind, a.index) for a in out] == [(a.dsld_id, a.kind, a.index) for a in atts]
    assert [a.decided_by for a in out] == ["model", "rule", "rule", "rule", "model"]


def test_no_open_label_runs_no_model(monkeypatch):
    monkeypatch.setattr(check, "CONTROLLER", lambda: pytest.fail("a model was created"))
    atts = [claim(3, "purpose", 0, "zinc for immunity", ZINC, basis="named_in_claim")]

    assert run_check(atts, [MULTI]) == atts


def test_a_model_that_cannot_be_readied_raises(model):
    model({}, fail_ready="no GPU")

    with pytest.raises(ModelUnavailable):
        run_check(kelp_claims(), [KELP])


def test_a_label_with_no_record_raises_key_error(model):
    model({"Kelp": "answer: yes"})

    with pytest.raises(KeyError):
        run_check(kelp_claims(), [])
