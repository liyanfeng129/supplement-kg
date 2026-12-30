"""Spec 0019's acceptance cases 2 and 3 on hand-made licences, with the lists as shipped.

Case 1 (the move) and case 5 (the full release) need the iDISK release: docs/spec-0019-acceptance-check.py.
Spec 0010's cases of cutting and screening are in test_ingredient_attribution.py.
"""

from __future__ import annotations

import copy

import pytest

from engine.repositories.idisk.schema import Entity, Relation, Release
from engine.services.nhp_cleaning import NhpClaim, apply_model_screen, clean_nhp
from engine.services.nhp_cleaning import service


def clean(purpose="", risk="", ingredients=("Copper",)):
    """The claims of one product with these texts and NHP ingredients."""
    entities = [Entity(idisk_id=f"DSI{n}", type="DSI", name=name, cui=None, columns={})
                for n, name in enumerate(ingredients)]
    entities.append(Entity(idisk_id="DSP1", type="DSP", name="Product", cui=None,
                           columns={"NHP_ID": "80000001", "Purpose": purpose, "Risk": risk}))
    release = Release(entities=entities, relations=[
        Relation(start="DSP1", type="has_ingredient", end=f"DSI{n}", source="NHP", columns={})
        for n in range(len(ingredients))])
    before = copy.deepcopy(release)
    out = clean_nhp(release)
    assert release == before
    return out


def cut(*args, **kw):
    return [(c.index, c.part, c.text) for c in clean(*args, **kw)]


def test_glued_claims_are_split():
    text = "Helps maintain healthy skinHelps maintain immune function."
    assert cut(text) == [(0, 0, "Helps maintain healthy skin"), (0, 1, "Helps maintain immune function.")]


def test_a_sentence_that_points_back_joins_the_one_before():
    assert cut(risk="Rash may occur. If this occurs, discontinue use. Do not use if pregnant.") == [
        (0, 0, "Rash may occur. If this occurs, discontinue use."), (2, 0, "Do not use if pregnant.")]
    assert cut(risk="Keep out of reach of children. If this occurs, rinse.") == []
    # a caution alone, but joined it names a side effect
    assert cut(risk="Do not exceed the recommended dose. This may cause diarrhea.") == [
        (0, 0, "Do not exceed the recommended dose. This may cause diarrhea.")]


def test_abbreviations_and_etc():
    assert cut(risk="Do not use with blood thinners (E. G. Warfarin).") == [
        (0, 0, "Do not use with blood thinners (E. G. Warfarin).")]
    assert [t for *_, t in cut(risk="Do not use if you take aspirin, warfarin, etc. Consult a doctor if you have "
                                    "liver disease.")] == [
        "Do not use if you take aspirin, warfarin, etc.", "Consult a doctor if you have liver disease."]


def test_a_gram_is_no_abbreviation():
    text = "Do not use if you have an immune disorder (e . g. Crohn's disease)."
    assert cut(risk=text) == [(0, 0, text)]
    assert [t for *_, t in cut(risk="Do not use more than 1 g. If pregnant, do not use.")][-1] == "If pregnant, do not use."


def test_a_sentence_on_the_list_is_neither_split_nor_joined(tmp_path, monkeypatch):
    path = tmp_path / "screen.txt"
    path.write_text("purpose\tkeep\thelps skinhelps bones\nrisk\tkeep\tif this occurs discontinue use\n")
    monkeypatch.setattr(service, "_SCREEN_PATH", path)
    assert cut("Helps skinHelps bones.", "Rash may occur. If this occurs, discontinue use.") == [
        (0, 0, "Helps skinHelps bones."), (0, 0, "Rash may occur."), (1, 0, "If this occurs, discontinue use.")]


@pytest.mark.parametrize("text", [
    "Source of electrolytes.", "A multi-vitamin supplement.", "Helps to prevent copper deficiency.", "SPF 30",
    "Antacid.", "Acne treatment.", "Aide à maintenir la santé des os."])
def test_purposes_dropped(text):
    assert cut(text) == []


@pytest.mark.parametrize("text", [
    "Source of vitamin C for the maintenance of good health.", "Helps to prevent iron deficiency anaemia.",
    "Helps to prevent manganese deficiency.", "Promotes bowel movements.", "Used in Herbal Medicine as a laxative."])
def test_purposes_kept(text):
    assert cut(text) == [(0, 0, text)]


@pytest.mark.parametrize("text", [
    "For external use only.", "If condition persists for more than 72 hours, consult a doctor.",
    "Refrigerate after opening.", "No statement required.",
    "Keep this and all medication out of the reach of children.",
    "Discontinue use if any adverse reactions occur.", "Single use only.", "Contains soy.",
    "Do not bandage tightly.",
    # the decision rules; the second, third and last are "keep" on the reviewed list
    "Consult a health care practitioner prior to use if you are taking any medications.",
    "Do not exceed the recommended dose.", "If irritation persists, consult a health care practitioner.",
    "People with health conditions should consult a health care practitioner before consuming this product.",
    "Ne pas utiliser si vous êtes enceinte.", "Consult a health care practitioner for use beyond 6 weeks.",
    "Recommended daily dose should not be exceeded.", "For occasional use only."])
def test_risks_dropped(text):
    assert cut(risk=text) == []


@pytest.mark.parametrize("text", [
    "This product might have hepatotoxic effects; discuss any side effects with your doctor.",
    "If symptoms of digestive upset occur, discontinue use.", "Do not exceed 8 lozenges in 24 hours.",
    "Consult a doctor if symptoms persist and prior to use to exclude a diagnosis of prostate cancer.",
    "If the condition persists or in case of bleeding, a physician should be consulted.",
    "Do not use alcohol.", "If under 18, consult a physician before use.", "Do not apply to broken skin.",
    "If you are taking any medications, consult a health care practitioner, as black pepper may alter their "
    "effectiveness.", "Discontinue use if skin irritation develops or increases."])
def test_risks_kept(text):
    assert cut(risk=text) == [(0, 0, text)]


def test_continues_only_after_a_kept_claim():
    out = clean("Zinc helps skin; helps bones; Antacid; or helps nails.")
    assert [(c.index, c.text, c.continues) for c in out] == [
        (0, "Zinc helps skin", False), (1, "helps bones", True), (3, "or helps nails.", False)]


def test_model_screen(tmp_path, monkeypatch):
    path = tmp_path / "drops.txt"
    path.write_text("# test\npurpose\tSmells of mint\npurpose\tTea for good health\nrisk\tSmells of mint\n"
                    "purpose\thelps skin\n")
    monkeypatch.setattr(service, "_MODEL_DROPS_PATH", path)

    def claim(index, text, screen="none", kind="purpose", continues=False):
        return NhpClaim(dsp_id="DSP1", kind=kind, section=None, index=index, part=0, text=text, screen=screen,
                        continues=continues)

    claims = [claim(0, "Smells  of\u00a0mint"), claim(1, "helps bones", continues=True),
              claim(2, "helps nails", continues=True), claim(3, "Tea for good health"),
              claim(4, "helps skin", screen="checklist"), claim(0, "Smells of mint", "check", "risk")]
    out = apply_model_screen(claims)
    assert [(c.index, c.continues) for c in out] == [(1, False), (2, True), (3, False), (4, False)]


def test_shipped_model_drops():
    out = apply_model_screen(clean("Digestive enzymes with demulcent herbs. Helps maintain healthy skin."))
    assert [c.text for c in out] == ["Helps maintain healthy skin."]
