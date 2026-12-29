"""Spec 0009's acceptance cases 1-10 and 12-23 on hand-made labels.

Case 11, the full-run reproduction, runs in a notebook: it needs the dump and the run.
"""

from __future__ import annotations

import copy
import itertools

import pytest

from engine.services.ingredient_attribution import ClaimAttribution, IngredientRef, attribute

_ids = itertools.count(1)


def ing(name, group=None, category="botanical", nested=(), alt=()):
    """One DSLD ingredient row; `group` defaults to the name."""
    return {"name": name, "ingredientGroup": name if group is None else group, "category": category,
            "ingredientId": next(_ids), "alternateNames": list(alt), "nestedRows": list(nested)}


def label(full_name, rows, purpose=(), risk=(), others=(), status="ok"):
    """A (run row, raw record) pair for one label."""
    dsld_id = next(_ids)
    record = {"id": dsld_id, "fullName": full_name, "ingredientRows": list(rows),
              "otheringredients": {"ingredients": [{"name": o, "forms": []} for o in others]}}
    row = {"dsld_id": dsld_id, "status": status,
           "purpose": [{"text": t} for t in purpose], "risk": [{"text": t} for t in risk]}
    return row, record


def run(full_name, rows, purpose=(), risk=(), **kw) -> dict[str, ClaimAttribution]:
    """Attribute one label; results keyed by claim text."""
    row, record = label(full_name, rows, purpose, risk, **kw)
    out = attribute([row], [record])
    for a in out:   # case 22: candidates are empty exactly when nothing is open
        assert (a.open is None) == (a.candidates == ())
        assert (a.basis == "product_level") == (a.ingredients == ())
    return {a.text: a for a in out}


def names(refs):
    return [r.name for r in refs]


NF = [ing("Calories", category="other"),
      ing("Total Fat", "Fat (unspecified)", "fat", nested=[ing("Saturated Fat", "Saturated fat", "fat")])]


def test_1_one_active_row_takes_every_claim():
    out = run("Milk Thistle 150 mg", [ing("Milk Thistle")],
              purpose=["supports liver health"], risk=["consult a doctor if pregnant"])
    for a in out.values():
        assert a.basis == "single_ingredient" and names(a.ingredients) == ["Milk Thistle"]
        assert a.open is None


def test_2_nutrition_facts_rows_and_their_nested_rows_are_dropped():
    out = run("Ashwagandha 500", [*NF, ing("Ashwagandha root extract", "Ashwagandha")],
              purpose=["helps the body adapt to stress"])
    a = out["helps the body adapt to stress"]
    assert a.basis == "single_ingredient" and names(a.ingredients) == ["Ashwagandha root extract"]


def test_3_a_blend_is_replaced_by_its_nested_rows():
    blend = ing("Calm Blend", "Proprietary Blend", "blend", nested=[ing("Valerian"), ing("Chamomile")])
    out = run("Calm Blend", [blend], purpose=["valerian supports restful sleep"])
    a = out["valerian supports restful sleep"]
    assert a.basis == "named_in_claim" and names(a.ingredients) == ["Valerian"]


def test_4_a_blend_without_nested_rows_is_one_nameless_active():
    out = run("Energy Matrix", [ing("Energy Matrix", "Proprietary Blend", "blend")],
              purpose=["boosts energy", "energy matrix supports focus"])
    assert out["boosts energy"].basis == "product_level"
    a = out["energy matrix supports focus"]
    assert a.basis == "named_in_claim" and a.ingredients[0].group is None
    assert a.ingredients[0].name == "Energy Matrix"


def test_5_two_forms_of_one_group_are_single():
    out = run("Vitamin C 1000", [ing("Ascorbic Acid", "Vitamin C", "vitamin"),
                                 ing("Sodium Ascorbate", "Vitamin C", "vitamin")],
              purpose=["supports immune function"])
    a = out["supports immune function"]
    assert a.basis == "single_ingredient"
    assert names(a.ingredients) == ["Ascorbic Acid", "Sodium Ascorbate"]


def test_6_a_claim_opening_with_two_actives_goes_to_both():
    out = run("Bone Health", [ing("Calcium", category="mineral"), ing("Vitamin D", category="vitamin")],
              purpose=["calcium and vitamin d help build strong bones", "supports overall wellness"])
    assert names(out["calcium and vitamin d help build strong bones"].ingredients) == ["Calcium", "Vitamin D"]
    a = out["supports overall wellness"]
    assert a.basis == "product_level" and a.ingredients == () and a.open is None


def test_7_names_match_as_whole_words_on_normalised_text():
    rows = [ing("Vitamin B-12", "Vitamin B12", "vitamin"), ing("Iron", category="mineral"),
            ing("Ox", "TBD", "other")]
    out = run("Energy Formula", rows,
              purpose=["vitamin b 12 supports energy", "ironman formula for athletes", "ox supports strength"])
    assert names(out["vitamin b 12 supports energy"].ingredients) == ["Vitamin B-12"]
    assert out["ironman formula for athletes"].basis == "product_level"
    assert out["ox supports strength"].basis == "product_level"


def test_8_an_alternate_name_matches_like_the_name():
    out = run("Joint Formula", [ing("Turmeric", alt=["Curcuma longa"]), ing("Ginger")],
              purpose=["curcuma longa supports joints"])
    assert names(out["curcuma longa supports joints"].ingredients) == ["Turmeric"]


def test_9_failed_rows_give_nothing_and_no_actives_gives_product_level():
    row, record = label("Melatonin 3 mg", [ing("Melatonin")], purpose=["supports sleep"], status="failed")
    assert attribute([row], [record]) == []
    out = run("Shake", [*NF], purpose=["tastes great"], risk=["keep out of reach of children"])
    assert {a.basis for a in out.values()} == {"product_level"}
    assert {a.open for a in out.values()} == {None}


def test_10_a_row_without_its_record_raises_and_inputs_are_unchanged():
    row, record = label("Melatonin 3 mg", [ing("Melatonin")], purpose=["supports sleep"])
    with pytest.raises(KeyError):
        attribute([row], [])
    rows, records = [row], [record]
    before = copy.deepcopy((rows, records))
    attribute(rows, records)
    assert (rows, records) == before


def test_output_order_is_rows_then_purpose_then_risk_then_claims():
    a = label("Melatonin 3 mg", [ing("Melatonin")], purpose=["p1", "p2"], risk=["r1"])
    b = label("Zinc 50 mg", [ing("Zinc", category="mineral")], purpose=["p3"])
    out = attribute([a[0], b[0]], [b[1], a[1]])
    assert [(x.text, x.kind, x.index) for x in out] == [
        ("p1", "purpose", 0), ("p2", "purpose", 1), ("r1", "risk", 0), ("p3", "purpose", 0)]
    assert out[0].to_dict()["ingredients"][0]["name"] == "Melatonin"


def test_12_tbd_rows_are_known_by_name():
    tbd = ing("Mesoglycan", "TBD", "other")
    out = run("Mesoglycan 50 mg", [tbd], purpose=["supports vascular health"])
    assert out["supports vascular health"].ingredients == (
        IngredientRef(group=None, ingredient_id=tbd["ingredientId"], name="Mesoglycan"),)
    out = run("Mesoglycan Microlactin", [ing("Mesoglycan", "TBD", "other"), ing("Microlactin", "TBD", "other")],
              purpose=["supports joints"])
    assert out["supports joints"].basis == "product_level"


def test_13_an_unconfirmed_label_goes_claim_by_claim_with_the_label_open():
    rows = [ing("Calories", category="other"), ing("Protein", category="protein"),
            ing("Calcium", category="mineral")]
    claims = ["calcium supports strong bones", "supports calcium intake", "builds lean muscle"]
    out = run("Whey Protein Vanilla", rows, purpose=claims)
    a = out["calcium supports strong bones"]
    assert a.basis == "named_in_claim" and names(a.ingredients) == ["Calcium"] and a.open is None
    for text in claims[1:]:
        a = out[text]
        assert a.basis == "product_level" and a.open == "label" and names(a.candidates) == ["Calcium"]
    out = run("Calcium 600 Chews", rows, purpose=claims)
    assert {(a.basis, a.open) for a in out.values()} == {("single_ingredient", None)}


def test_14_sodium_is_a_nutrition_facts_line():
    out = run("Elderberry Syrup", [ing("Calories", category="other"), ing("Sodium", category="mineral"),
                                   ing("Elderberry")], purpose=["supports immune health"])
    assert names(out["supports immune health"].ingredients) == ["Elderberry"]


@pytest.mark.parametrize("full_name, row, single", [
    ("D3 5000 IU", ing("Cholecalciferol", "Vitamin D", "vitamin"), True),
    ("Lion's Mane Mushroom 500 mg", ing("certified organic Lion's Mane mushroom", "Hericium"), True),
    ("Black Currant", ing("Black Cumin"), False),
    ("Kelp", ing("Iodine", category="mineral"), False),
    ("Cloves", ing("Clove"), True),
    ("CoQ10 100 mg", ing("Co Q-10", "Coenzyme Q-10", "other"), True),
    ("C Vitamin 500 mg", ing("Ascorbic Acid", "Vitamin C", "vitamin"), True),
    ("Gummy Vitamins Orange Flavor", ing("Vitamin C", category="vitamin"), False),
])
def test_15_the_product_name_confirms_the_single_ingredient(full_name, row, single):
    out = run(full_name, [row], purpose=["supports health"])
    a = out["supports health"]
    assert (a.basis == "single_ingredient") == single
    assert a.open == (None if single else "label")


def test_16_several_herbs_under_one_row_are_an_unmarked_blend():
    osha = ing("Osha", nested=[ing("White Pine"), ing("Wild Cherry")])
    assert run("Osha Root Syrup", [osha], purpose=["soothes"])["soothes"].basis == "product_level"
    vit_c = ing("Vitamin C", category="vitamin", nested=[ing("Acerola"), ing("Rose Hip")])
    a = run("Vitamin C with Acerola", [vit_c], purpose=["soothes"])["soothes"]
    assert a.basis == "single_ingredient" and names(a.ingredients) == ["Vitamin C"]
    resv = ing("Resveratrol", category="other", nested=[ing("Hu Zhang")])
    a = run("Resveratrol 500", [resv], purpose=["soothes"])["soothes"]
    assert a.basis == "single_ingredient" and names(a.ingredients) == ["Resveratrol"]


def test_17_groups_compare_without_case_spaces_or_hyphens():
    out = run("Alpha Lipoic Acid 600", [ing("ALA", "Alpha Lipoic Acid", "other"),
                                        ing("R-ALA", "Alpha-Lipoic Acid", "other")],
              purpose=["supports nerves"])
    assert out["supports nerves"].basis == "single_ingredient"


def test_18_a_confirmed_label_takes_claims_about_other_ingredients():
    out = run("Melatonin Gummies", [ing("Melatonin", category="other")], others=["Xylitol"],
              risk=["xylitol is harmful to pets"], purpose=["contains melatonin and xylitol"])
    for a in out.values():
        assert a.basis == "single_ingredient" and names(a.ingredients) == ["Melatonin"]


BONE = [ing("Vitamin D3", "Vitamin D", "vitamin"), ing("Calcium", category="mineral"),
        ing("Magnesium", category="mineral"), ing("Iron", category="mineral")]


def test_19_an_active_named_only_as_an_object_does_not_count():
    out = run("Bone Support", BONE,
              purpose=["vitamin d helps enhance calcium absorption", "promote calcium and magnesium absorption",
                       "the absorption of calcium"],
              risk=["medications may affect calcium absorption"])
    a = out["vitamin d helps enhance calcium absorption"]
    assert names(a.ingredients) == ["Vitamin D3"] and a.open is None
    for text in ("promote calcium and magnesium absorption", "the absorption of calcium"):
        assert (out[text].basis, out[text].open) == ("product_level", None)
    assert names(out["medications may affect calcium absorption"].ingredients) == ["Calcium"]


def test_20_object_rule_with_late_and_level_matches():
    out = run("Bone Support", BONE,
              purpose=["calcium supports strong bones and vitamin d aids calcium absorption",
                       "red blood cell production and iron", "supports healthy magnesium levels",
                       "levels of magnesium"])
    a = out["calcium supports strong bones and vitamin d aids calcium absorption"]
    assert names(a.ingredients) == ["Calcium"] and a.open == "claim" and names(a.candidates) == ["Vitamin D3"]
    a = out["red blood cell production and iron"]
    assert (a.basis, a.open, names(a.candidates)) == ("product_level", "claim", ["Iron"])
    for text in ("supports healthy magnesium levels", "levels of magnesium"):
        assert (out[text].basis, out[text].open) == ("product_level", None)


def test_21_a_purpose_match_is_sure_only_in_the_opening_run():
    rows = [ing("Strontium", category="mineral"), ing("Boron", category="mineral"),
            ing("Calcium", category="mineral"), ing("Iron", category="mineral")]
    out = run("Bone Matrix", rows,
              purpose=["contains iron for healthy red blood cells", "the calcium in our formula supports bones",
                       "strontium and boron assist calcium", "helps build bones with calcium"],
              risk=["consult a doctor before taking iron"])
    assert names(out["contains iron for healthy red blood cells"].ingredients) == ["Iron"]
    assert names(out["the calcium in our formula supports bones"].ingredients) == ["Calcium"]
    a = out["strontium and boron assist calcium"]
    assert names(a.ingredients) == ["Strontium", "Boron"]
    assert (a.open, names(a.candidates)) == ("claim", ["Calcium"])
    a = out["helps build bones with calcium"]
    assert (a.basis, a.open, names(a.candidates)) == ("product_level", "claim", ["Calcium"])
    a = out["consult a doctor before taking iron"]
    assert names(a.ingredients) == ["Iron"] and a.open is None


def test_23_a_letter_and_its_number_match_joined_or_apart_in_a_purpose():
    rows = [ing("Vitamin B6", category="vitamin"), ing("Potassium", category="mineral"),
            ing("Vitamin B-12", category="vitamin"), ing("Folate", category="vitamin", alt=["Folic Acid"])]
    both = "contains potassium and vitamin b 6 for cellular electrolyte balance and metabolic support"
    joined = "vitamin b12 supports energy metabolism"
    other = "vitamin b 1 supports energy metabolism"
    out = run("Water Factors", rows, purpose=[both, joined, other])
    assert names(out[both].ingredients) == ["Vitamin B6", "Potassium"] and out[both].open is None
    assert names(out[joined].ingredients) == ["Vitamin B-12"]
    assert out[other].basis == "product_level"

    # A risk claim keeps to the label's spelling.
    risk = "folic acid may hide signs of vitamin b 12 deficiency"
    out = run("Folate Plus", [ing("Vitamin B12", category="vitamin"), rows[3]], risk=[risk])
    assert names(out[risk].ingredients) == ["Folate"]

    # The product's name confirms its ingredient in either spelling.
    out = run("Q10 Softgels", [ing("Coenzyme Q-10", category="other")], purpose=["heart health"])
    assert out["heart health"].basis == "single_ingredient"


def test_22_open_label_only_on_unconfirmed_and_open_claim_only_on_several():
    out = run("Kelp", [ing("Iodine", category="mineral")], purpose=["supports thyroid", "with iodine"],
              risk=["iodine may affect thyroid medication"])
    assert {a.open for a in out.values() if a.basis == "product_level"} == {"label"}
    assert out["with iodine"].basis == "named_in_claim"
    out = run("Kelp", [ing("Iodine", category="mineral")], purpose=["helps the body use iodine"])
    assert out["helps the body use iodine"].open == "label"


# --- Spec 0010: NHP licence sentences → iDISK DSIs (acceptance 1-10; 11 runs in notebook 19) ---------

from engine.repositories.idisk.schema import Entity, Relation, Release  # noqa: E402
from engine.services.ingredient_attribution import NhpClaimAttribution, attribute_nhp  # noqa: E402
from engine.services.nhp_cleaning import clean_nhp  # noqa: E402
from engine.services.nhp_cleaning import service as cleaning_service  # noqa: E402

_DSIS = {  # dsi id -> (Name, NHP_Name, DSLD_Name, Common Names)
    "DSI000001": ("Zinc", "", "", ""),
    "DSI000002": ("Copper", "", "", ""),
    "DSI000003": ("Vitamin B12", "", "", ""),
    "DSI000004": ("Vitamin A", "", "", ""),
    "DSI000005": ("Iron", "", "", ""),
    "DSI000006": ("Foeniculum vulgare", " | Fennel", "", "cancer"),
    "DSI000007": ("Melatonin", "", "", ""),
    "DSI000155": ("acid", " | Taurine", "", ""),
    "DSI000009": ("Ab", "", "", ""),
}


@pytest.fixture
def screen_list(tmp_path, monkeypatch):
    """A test `nhp_screen.txt`: one drop and one keep line of each kind."""
    path = tmp_path / "nhp_screen.txt"
    path.write_text(
        "# test list\n"
        "purpose\tdrop\thomeopathic medicine\t# R4c\n"
        "purpose\tkeep\thelps to maintain immune function\n"
        "risk\tdrop\tkeep out of reach of children\t# R4a\n"
        "risk\tkeep\tdo not use if you are pregnant or breastfeeding\n"
        "risk\tdrop\tconsulter un praticien de soins de sant si vous tes enceinte\t# test\n",
        encoding="utf-8")
    monkeypatch.setattr(cleaning_service, "_SCREEN_PATH", path)


def release(*products):
    """A Release of the test DSIs and the given products: (dsp id, purpose, risk, NHP dsis, DSLD-only dsis[, NHP id
    [, product name]]); the name defaults to the dsp id, which confirms no DSI."""
    entities = [Entity(idisk_id=d, type="DSI", name=n, cui=None,
                       columns={"NHP_Name": nhp, "DSLD_Name": dsld, "Common Names": common})
                for d, (n, nhp, dsld, common) in _DSIS.items()]
    relations = []
    for dsp_id, purpose, risk, nhp_dsis, dsld_dsis, *rest in products:
        entities.append(Entity(idisk_id=dsp_id, type="DSP", name=rest[1] if len(rest) > 1 else dsp_id, cui=None,
                               columns={"NHP_ID": rest[0] if rest else "80000001", "Purpose": purpose,
                                        "Risk": risk, "Status": "Active", "DSLD_ID": ()}))
        relations += [Relation(start=dsp_id, type="has_ingredient", end=d, source="NHP", columns={})
                      for d in nhp_dsis]
        relations += [Relation(start=dsp_id, type="has_ingredient", end=d, source="DSLD", columns={})
                      for d in dsld_dsis]
    return Release(entities=entities, relations=relations)


def nhp(purpose="", risk="", dsis=("DSI000001", "DSI000002"), dsld_dsis=(), name="DSP000001"
        ) -> list[NhpClaimAttribution]:
    r = release(("DSP000001", purpose, risk, list(dsis), list(dsld_dsis), "80000001", name))
    out = attribute_nhp(r, clean_nhp(r))
    for a in out:   # acceptance 10: candidates are empty exactly when nothing is open
        assert (a.open is None) == (a.candidates == ())
        assert (a.basis == "product_level") == (a.ingredients == ())
    return out


def by_text(out):
    return {a.text: a for a in out}


def dsi_names(refs):
    return [r.name for r in refs]


def test_nhp_sentences_sections_and_indexes(screen_list):
    """Acceptance 1."""
    out = nhp(risk="Cautions and Warnings: Do not use alcohol. Do not use aspirin. | Contra-Indications: Do not use grapefruit. | ")
    assert [(a.text, a.section, a.index) for a in out] == [
        ("Do not use alcohol.", "Cautions and Warnings", 0), ("Do not use aspirin.", "Cautions and Warnings", 1),
        ("Do not use grapefruit.", "Contra-Indications", 2)]
    texts = [a.text for a in nhp(purpose="Helps the body to metabolize fats and proteins.Helps in tissue formation.")]
    assert texts == ["Helps the body to metabolize fats and proteins.", "Helps in tissue formation."]
    out = nhp(risk="Consult a practitioner if you take blood thinners (e. g. Warfarin). Do not use with e.g. HIV "
                   "drugs. Do not take with St. John's wort.")
    assert [a.text for a in out] == ["Consult a practitioner if you take blood thinners (e. g. Warfarin).",
                                     "Do not use with e.g. HIV drugs.", "Do not take with St. John's wort."]
    assert [a.text for a in nhp(purpose="Helps immune functio\nn.\nHelps skin.")] == [
        "Helps immune function.", "Helps skin."]
    # fewer than 3 letters or digits is empty: split initials, list numbers
    out = nhp(purpose="N.A.", risk="Cautions and Warnings: 1. Do not use if pregnant. | Contra-Indications: S. O.")
    assert [(a.text, a.index) for a in out] == [("Do not use if pregnant.", 0)]


def test_nhp_index_counts_before_the_screen(screen_list):
    """Acceptance 2."""
    out = nhp(risk="Keep out of reach of children. Do not use if you are pregnant.")
    assert [(a.text, a.index) for a in out] == [("Do not use if you are pregnant.", 1)]


def test_nhp_screen(screen_list):
    """Acceptance 3."""
    out = by_text(nhp(
        purpose="Homeopathic medicine. Helps to maintain immune function. Helps maintain healthy skin.",
        risk="Keep out of reach of children. Do not use if you are pregnant or breastfeeding. "
             "Keep out of reac h of children. Do not use if seal is broken. Do not use if you are pregnant. "
             "Keep this and all medication out of reach of children."))
    assert "Homeopathic medicine." not in out and "Keep out of reach of children." not in out
    assert out["Helps to maintain immune function."].screen == "checklist"
    assert out["Do not use if you are pregnant or breastfeeding."].screen == "checklist"
    assert "Keep out of reac h of children." not in out and "Do not use if seal is broken." not in out
    assert out["Do not use if you are pregnant."].screen == "rule"
    assert "Keep this and all medication out of reach of children." not in out                 # since spec 0019
    assert out["Helps maintain healthy skin."].screen == "none"


def test_nhp_french_is_dropped(screen_list):
    """Acceptance 4, as spec 0019's decision rules changed it."""
    out = nhp(purpose="Aide à maintenir la santé des os.",
              risk="Consulter un praticien de soins de santé si vous êtes enceinte. Do not use if you are pregnant.")
    assert [(a.text, a.index, a.screen) for a in out] == [("Do not use if you are pregnant.", 1, "rule")]


def test_nhp_single_ingredient(screen_list):
    """Acceptance 5."""
    out = nhp(purpose="Helps maintain healthy skin. Copper helps.", risk="Do not use if you are pregnant.",
              dsis=["DSI000001"], name="Zinc 50 mg Tablets")
    assert {a.basis for a in out} == {"single_ingredient"}
    assert all(dsi_names(a.ingredients) == ["Zinc"] and a.open is None for a in out)
    out = nhp(purpose="Helps maintain healthy skin.", dsis=["DSI000001"], dsld_dsis=["DSI000002"], name="Zinc")
    assert [a.basis for a in out] == ["single_ingredient"]
    # Q22: one DSI is enough, whatever the product is called.
    out = by_text(nhp(purpose="Zinc helps maintain immune function. Helps maintain healthy skin.",
                      risk="Do not use if you are pregnant.", dsis=["DSI000001"], name="Immune Boost"))
    assert [(a.basis, dsi_names(a.ingredients), a.open) for a in out.values()] == [
        ("single_ingredient", ["Zinc"], None)] * 3


def test_nhp_named_in_claim(screen_list):
    """Acceptance 6."""
    out = by_text(nhp(
        purpose="Zinc and copper help maintain immune function. Contains zinc for immune function. "
                "Helps in the absorption of copper. Helps maintain healthy skin.",
        risk="Zinc supplementation can cause a copper deficiency. "
             "Do not use with other mineral products (e. g. zinc, copper). "
             "Copper (e. g. as copper gluconate) may cause nausea. "
             "Do not use with other minerals (e. g. zinc"))
    # Q20: a risk match only right before "deficiency" or only inside "(e.g. …)" is a candidate.
    a = out["Zinc supplementation can cause a copper deficiency."]
    assert (a.basis, dsi_names(a.ingredients), a.open, dsi_names(a.candidates)) == (
        "named_in_claim", ["Zinc"], "claim", ["Copper"])
    a = out["Do not use with other mineral products (e. g. zinc, copper)."]
    assert (a.basis, a.open, dsi_names(a.candidates)) == ("product_level", "claim", ["Zinc", "Copper"])
    a = out["Copper (e. g. as copper gluconate) may cause nausea."]
    assert (a.basis, dsi_names(a.ingredients), a.open) == ("named_in_claim", ["Copper"], None)
    a = out["Do not use with other minerals (e. g. zinc"]
    assert (a.basis, a.open, dsi_names(a.candidates)) == ("product_level", "claim", ["Zinc"])
    a = out["Zinc and copper help maintain immune function."]
    assert (a.basis, dsi_names(a.ingredients), a.open) == ("named_in_claim", ["Zinc", "Copper"], None)
    a = out["Contains zinc for immune function."]
    assert (a.basis, dsi_names(a.ingredients), a.open) == ("named_in_claim", ["Zinc"], None)
    a = out["Helps in the absorption of copper."]
    assert (a.basis, a.open, dsi_names(a.candidates)) == ("product_level", "claim", ["Copper"])
    a = out["Helps maintain healthy skin."]
    assert (a.basis, a.open) == ("product_level", None)


def test_nhp_semicolon_parts_and_mixed_matches(screen_list):
    """Acceptance 7: a Purpose `;` cuts it; a lowercase part after it continues the claim before it and
    takes that claim's sure DSIs, unless it names its own; a Risk `;` does not cut."""
    out = nhp(purpose="Helps maintain bones; Zinc helps maintain immune function; helps in wound healing; "
                      "or in tissue formation; copper helps form red blood cells. Prevents cavities; or reduces "
                      "cavities. Zinc helps maintain copper balance.",
              risk="Hypersensitivity has been known to occur; in which case, discontinue use.")
    assert [(a.kind, a.index, a.text) for a in out] == [
        ("purpose", 0, "Helps maintain bones"), ("purpose", 1, "Zinc helps maintain immune function"),
        ("purpose", 2, "helps in wound healing"), ("purpose", 3, "or in tissue formation"),
        ("purpose", 4, "copper helps form red blood cells."), ("purpose", 5, "Prevents cavities"),
        ("purpose", 6, "or reduces cavities."), ("purpose", 7, "Zinc helps maintain copper balance."),
        ("risk", 0, "Hypersensitivity has been known to occur; in which case, discontinue use.")]
    out = by_text(out)
    assert [(out[t].basis, dsi_names(out[t].ingredients)) for t in (
        "Helps maintain bones", "Zinc helps maintain immune function", "helps in wound healing",
        "or in tissue formation", "copper helps form red blood cells.", "Prevents cavities",
        "or reduces cavities.")] == [
        ("product_level", []), ("named_in_claim", ["Zinc"]), ("named_in_claim", ["Zinc"]),
        ("named_in_claim", ["Zinc"]), ("named_in_claim", ["Copper"]), ("product_level", []),
        ("product_level", [])]
    assert (out["Helps maintain bones"].basis, out["Helps maintain bones"].open) == ("product_level", None)
    a = out["Zinc helps maintain copper balance."]
    assert (a.basis, dsi_names(a.ingredients), a.open, dsi_names(a.candidates)) == (
        "named_in_claim", ["Zinc"], "claim", ["Copper"])


def test_nhp_excluded_dsis(screen_list):
    """Acceptance 8."""
    out = nhp(purpose="Taurine helps.", dsis=["DSI000155"])
    assert [(a.basis, a.open) for a in out] == [("product_level", None)]
    out = by_text(nhp(purpose="Helps zinc and taurine. Zinc helps.", risk="Taurine may cause nausea.",
                      dsis=["DSI000155", "DSI000001"]))
    assert out["Zinc helps."].basis == "named_in_claim" and dsi_names(out["Zinc helps."].ingredients) == ["Zinc"]
    assert out["Taurine may cause nausea."].basis == "product_level"
    late = out["Helps zinc and taurine."]
    assert (late.basis, late.open, dsi_names(late.candidates)) == ("product_level", "claim", ["Zinc"])


def test_nhp_matching(screen_list):
    """Acceptance 9."""
    out = by_text(nhp(purpose="Multi-vitamin, a factor in good health.", dsis=["DSI000004", "DSI000001"]))
    assert out["Multi-vitamin, a factor in good health."].open is None
    out = by_text(nhp(risk="Vitamin B-12 may cause acne. Vitamin B 12 may cause flushing. "
                           "Not for ironman athletes with heart disease. Ab may cause rash. "
                           "May cause cancer flare-ups. Fennel may cause allergy.",
                      dsis=["DSI000003", "DSI000005", "DSI000009", "DSI000006"]))
    assert dsi_names(out["Vitamin B-12 may cause acne."].ingredients) == ["Vitamin B12"]
    assert dsi_names(out["Vitamin B 12 may cause flushing."].ingredients) == ["Vitamin B12"]
    assert out["Not for ironman athletes with heart disease."].basis == "product_level"
    assert out["Ab may cause rash."].basis == "product_level"
    assert out["May cause cancer flare-ups."].basis == "product_level"            # a Common Names entry
    assert dsi_names(out["Fennel may cause allergy."].ingredients) == ["Foeniculum vulgare"]  # an NHP_Name


def test_nhp_products_without_nhp_id_and_inputs_unchanged(screen_list):
    """Acceptance 10 (with the invariants checked in `nhp`)."""
    r = release(("DSP000001", "Helps skin.", "", ["DSI000001"], [], ""),
                ("DSP000002", "Helps skin.", "", ["DSI000001"], []))
    before = copy.deepcopy(r)
    claims = clean_nhp(r)
    out = attribute_nhp(r, claims)
    assert [a.dsp_id for a in out] == ["DSP000002"]
    assert r == before
    assert claims == clean_nhp(r)
    broken = release(("DSP000003", "Helps skin.", "", ["DSI999999"], []))
    with pytest.raises(KeyError):
        clean_nhp(broken)
    with pytest.raises(KeyError):
        attribute_nhp(broken, [])


# --- Spec 0019, linking (acceptance 4) ----------------------------------------------------------------


def test_nhp_common_names_closing_lists_and_mixed_entries(screen_list, monkeypatch):
    """L1-L3, with the lists as shipped."""
    monkeypatch.setitem(_DSIS, "DSI000077", ("Withania somnifera", "", "", ""))
    monkeypatch.setitem(_DSIS, "DSI000419", ("4-Aminobenzoic acid", "", "", ""))
    out = by_text(nhp(purpose="Ashwagandha is used as a sleep aid. Helps maintain skin (zinc). "
                              "Helps maintain bones (e.g. zinc).",
                      risk="Ashwagandha may cause drowsiness.", dsis=["DSI000077", "DSI000001"]))
    assert dsi_names(out["Ashwagandha is used as a sleep aid."].ingredients) == ["Withania somnifera"]
    assert dsi_names(out["Ashwagandha may cause drowsiness."].ingredients) == ["Withania somnifera"]
    assert dsi_names(out["Helps maintain skin (zinc)."].ingredients) == ["Zinc"]
    a = out["Helps maintain bones (e.g. zinc)."]
    assert (a.basis, a.open, dsi_names(a.candidates)) == ("product_level", "claim", ["Zinc"])
    for dsis in (["DSI000419"], ["DSI000419", "DSI000001"]):
        assert [a.basis for a in nhp(purpose="Helps relieve pain.", dsis=dsis)] == ["product_level"]
