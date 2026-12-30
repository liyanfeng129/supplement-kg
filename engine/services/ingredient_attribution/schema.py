"""What claim → ingredient attribution returns: DSLD claims (spec 0009) and NHP licence sentences (spec 0010)."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class IngredientRef:
    """One active ingredient row of a DSLD label."""

    group: str | None        # DSLD ingredientGroup: the knowledge-graph ingredient node;
                             # None when DSLD has none or `TBD`, or for a nameless blend
    ingredient_id: int | None
    name: str                # as printed on the label


@dataclass(frozen=True)
class ClaimAttribution:
    """One purpose or risk claim of a label, and the ingredients the label ties it to."""

    dsld_id: int
    kind: str                # "purpose" | "risk"
    index: int               # position of the claim in the row's `purpose` / `risk` list
    text: str
    basis: str               # "single_ingredient" | "named_in_claim" | "product_level"
    ingredients: tuple[IngredientRef, ...]   # empty for product_level
    open: str | None         # "label" | "claim" | None: which question the rules left open
    candidates: tuple[IngredientRef, ...]    # the open ingredient(s), never attributed;
                                             # empty when open is None
    decided_by: str = "rule"  # "rule" | "model": "model" only when spec 0014's check changed it

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class DsiRef:
    """One iDISK ingredient (DSI) of an NHP product."""

    dsi_id: str              # iDISK_ID, e.g. "DSI000002"
    name: str                # the DSI entity's name


@dataclass(frozen=True)
class NhpClaimAttribution:
    """One claim of an NHP licence (`NhpClaim`, spec 0019), and the DSIs it is tied to."""

    dsp_id: str              # the product's iDISK_ID
    kind: str                # "purpose" | "risk"
    section: str | None      # Risk section header; None for purpose or a headerless section
    index: int               # position among the product's sentences of this kind, before the screen
    part: int                # as `NhpClaim.part`: 0, or the position among the parts of a split sentence
    text: str                # as `NhpClaim.text`
    screen: str              # "checklist" | "rule" | "check" | "none"
    basis: str               # "single_ingredient" | "named_in_claim" | "product_level"
    ingredients: tuple[DsiRef, ...]   # empty for product_level; in the product's DSI order
    open: str | None         # "claim" | None
    candidates: tuple[DsiRef, ...]    # the open DSIs, never attributed; empty when open is None

    def to_dict(self) -> dict:
        return asdict(self)
