"""Claim → ingredient attribution for DSLD labels (spec 0009), the model check of its open labels (spec 0014),
and NHP licence sentences → iDISK DSIs (spec 0010)."""

from engine.services.ingredient_attribution.check import run_check
from engine.services.ingredient_attribution.schema import ClaimAttribution, DsiRef, IngredientRef, NhpClaimAttribution
from engine.services.ingredient_attribution.service import attribute, attribute_nhp

__all__ = [
    "ClaimAttribution", "DsiRef", "IngredientRef", "NhpClaimAttribution", "attribute", "attribute_nhp", "run_check",
]
