"""Claim targets (spec 0015): the service's rules and the controller's order, with a stand-in model.

What is pinned: mentions come back per text in input order though the model reads the shortest first; labels become
types; a substance is dropped from a purpose text and kept in a risk text; `confident` follows the type's own
threshold; a mention's text is the verbatim slice; no texts load no model; the model is one instance, and refuses
to run without a checkpoint.
"""

import pytest

from engine.controllers.gliner_controller import GlinerController
from engine.models.base_model import ModelUnavailable
from engine.models.gliner_model import GlinerModel, RawSpan
from engine.repositories.prompts.loader import load_gliner_labels
from engine.services.claim_targets import TargetMention, TargetText, apply_target_rules, find_targets

THRESHOLDS = {"C": 0.85, "F": 0.9, "P": 0.85, "S": 0.85}


class FakeModel:
    """Finds fixed words; records what it was given."""

    def __init__(self, words):
        self.words, self.batches, self.loads = words, [], 0

    def ready(self):
        self.loads += 1

    def predict(self, texts, labels, threshold):
        self.batches.append(list(texts))
        return [[RawSpan(label, t.index(w), t.index(w) + len(w), score)
                 for w, (label, score) in self.words.items() if w in t and label in labels and score >= threshold]
                for t in texts]


def test_types_thresholds_and_input_order():
    model = FakeModel({"joint health": ("body function", 0.88), "nausea": ("condition", 0.88), "warfarin": ("substance", 0.99)})
    texts = [TargetText("T0", "purpose", "supports joint health in every way"), TargetText("T1", "risk", "may cause nausea")]
    a, b = find_targets(texts, GlinerController(model), THRESHOLDS)
    assert model.batches == [["may cause nausea", "supports joint health in every way"]]        # shortest first
    assert [(m.type, m.text, m.confident) for m in a] == [("F", "joint health", False)]          # its bar is 0.9
    assert [(m.type, m.text, m.confident) for m in b] == [("C", "nausea", True)]
    assert texts[0].text[a[0].start:a[0].end] == a[0].text


def test_a_substance_counts_only_in_a_risk_text():
    model = FakeModel({"warfarin": ("substance", 0.99)})
    found = find_targets([TargetText("T0", "purpose", "with warfarin"), TargetText("T1", "risk", "with warfarin")],
                         GlinerController(model), THRESHOLDS)
    assert [[m.type for m in ms] for ms in found] == [[], ["S"]]


def ruled(text, *marks, section="purpose", confident=True):
    """(type, text, rule) after the wording rules; `marks` are (type, words) the model found."""
    found = [TargetMention(k, text.index(w), text.index(w) + len(w), w, 0.9, confident) for k, w in marks]
    t = [TargetText("T0", section, text)]
    once = apply_target_rules(t, [found])
    assert apply_target_rules(t, once) == once
    assert all(text[m.start:m.end] == m.text for m in once[0])
    return [(m.type, m.text, m.rule) for m in once[0]]


def test_wording_rules_add_what_the_model_leaves_out():
    assert ruled("for the maintenance of good health") == [("F", "good health", "good_health")]
    assert ruled("fights free radical damage") == [("C", "free radical damage", "free_radical_damage")]
    assert ruled("limits damage caused by free radicals") == [("C", "damage caused by free radicals", "free_radical_damage")]
    assert ruled("in good health", section="risk") == []
    # A confident mention already there wins; one below its threshold does not.
    cell = "fights cell damage from free radicals"
    assert ruled(cell, ("C", "cell damage")) == [("C", "cell damage", None)]
    assert ruled("good health", ("F", "good health"), confident=False) == [("F", "good health", "good_health")]


def test_healthy_aging_is_kept_whole():
    assert ruled("support your healthy aging", ("F", "aging")) == [("F", "healthy aging", "healthy_aging")]
    assert ruled("for healthy skin aging", ("F", "skin aging")) == [("F", "healthy skin aging", "healthy_aging")]
    assert ruled("reduces stress for healthy aging", ("F", "aging")) == [("F", "healthy aging", "healthy_aging")]
    assert ruled("healthy vision", ("F", "vision")) == [("F", "vision", None)]


def test_acidity_or_aging_that_is_fought_is_a_condition():
    for text, words in (("buffering muscle acidity", "muscle acidity"), ("reduces lactic acid", "lactic acid"),
                        ("not only reduces lactic acid", "lactic acid"),
                        ("slows down the aging process", "aging")):
        assert ruled(text, ("F", words)) == [("C", words, "fought")]
    for text, words in (("without reducing stomach acid", "stomach acid"),
                        ("without significantly reducing stomach acid", "stomach acid"),
                        ("does not affect or reduce stomach acid", "stomach acid"),
                        ("reduces stress for healthy aging", "healthy aging"), ("supports anti aging", "anti aging"),
                        ("increase buffering of lactic acid", "buffering of lactic acid"),
                        ("supports normal acidity", "acidity"), ("reduces cholesterol", "cholesterol")):
        assert ruled(text, ("F", words)) == [("F", words, None)]
    # Never the other way: here only the sentence says that aging is unwanted.
    assert ruled("free radicals contribute to cell aging", ("C", "cell aging")) == [("C", "cell aging", None)]


def test_no_texts_load_no_model():
    model = FakeModel({})
    assert find_targets([], GlinerController(model), THRESHOLDS) == [] and model.loads == 0


def test_progress_reaches_the_total():
    seen = []
    GlinerController(FakeModel({})).run(["x"] * 4500, ["condition"], 0.5, seen.append)
    assert [(p.done, p.total) for p in seen] == [(2000, 4500), (4000, 4500), (4500, 4500)]


def test_every_type_has_a_wording():
    assert set(load_gliner_labels("claim_targets")) == {"C", "F", "P", "S"}


def test_the_model_is_one_instance_and_needs_a_checkpoint(monkeypatch, tmp_path):
    monkeypatch.setattr(GlinerModel, "_instance", None)
    model = GlinerModel(checkpoint=str(tmp_path / "nothing"))
    assert GlinerModel() is model
    with pytest.raises(ModelUnavailable, match="no GLiNER checkpoint"):
        model.ready()
