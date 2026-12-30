"""What the knowledge-graph repository hands out and takes back (spec 0013, round 2).

A graph here is a **delta** on the iDISK 2.0 release: the nodes and edges label
claims add to iDISK, in iDISK's own types and relations wherever they fit. A
delta node is either new (its id carries a prefix iDISK never uses) or an
enrichment of an iDISK node (its id is that node's iDISK id, and it only adds
claim text, cautions or synonyms). An edge is one claim, or one
`has_ingredient` link. A claim naming several targets or several ingredients is
several edges with one `claim_id`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

NodeLabel = Literal["DSI", "DSP", "Dis", "SS", "D", "Function"]
EdgeType = Literal["has_ingredient", "is_effective_for", "has_adverse_reaction", "interacts_with", "supports"]
Source = Literal["DSLD", "NHP", "EU_register"]
Verdict = Literal["authorised", "non_authorised"]
Effect = Literal["treat", "relieve", "prevent", "reduce_risk"]  # is_effective_for only
Strength = Literal["do_not_use", "consult"]
CautionKind = Literal["population", "substance", "condition", "procedure", "activity", "dose"]
FunctionKind = Literal["function", "biomarker"]

# The labels a delta edge may go from and to. `interacts_with` is iDISK's alone:
# the delta adds none (cautions naming a drug are metadata).
DELTA_ENDS: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    "has_ingredient": (frozenset({"DSP"}), frozenset({"DSI"})),
    "is_effective_for": (frozenset({"DSI", "DSP"}), frozenset({"Dis"})),
    "has_adverse_reaction": (frozenset({"DSI", "DSP"}), frozenset({"SS"})),
    "supports": (frozenset({"DSI", "DSP"}), frozenset({"Function"})),
}

# The id prefixes a new node may take, per label. Each names the outside
# authority that identifies it (DSLD's label id, FDA's UNII, DSLD's ingredient
# group, a UMLS CUI); `fn:` is the one type the delta defines itself. No new `D`.
NEW_ID_PREFIXES: dict[str, tuple[str, ...]] = {
    "DSP": ("dsld:",),
    "DSI": ("unii:", "dsld-group:"),
    "Dis": ("dis:",),
    "SS": ("ss:",),
    "Function": ("fn:",),
}

# What an enrichment of an iDISK node may set besides `id` and `label`.
ENRICHMENT_FIELDS = frozenset({"purpose_claims", "risk_claims", "cautions", "synonyms"})


@dataclass(frozen=True)
class ClaimText:
    """One extracted claim kept as text on a product: `claim:<dsld_id>:<kind>:<i>` and its wording."""

    claim_id: str
    text: str


@dataclass(frozen=True)
class Caution:
    """One caution of one claim. `about` is `<kind>:<value>`, the value an iDISK id where one exists."""

    claim_id: str
    text: str
    source: Source
    strength: Strength
    about: str  # e.g. population:pregnancy, substance:any-medication, condition:DIS000045, dose:recommended-dose
    dsld_id: int | None = None


@dataclass(frozen=True)
class Node:
    """One new node, or an enrichment of the iDISK node whose id it carries."""

    id: str  # an iDISK id (enrichment), or dsld:, unii:, dsld-group:, dis:<CUI>, ss:<CUI>, fn:<slug>
    label: NodeLabel
    name: str = ""  # required on a new node; never set on an enrichment
    synonyms: tuple[str, ...] = ()  # the claim wordings merged into this node
    cui: str | None = None
    kind: FunctionKind | None = None  # Function only
    eu_health_relation: str | None = None
    dsld_id: int | None = None  # a new DSP only
    purpose_claims: tuple[ClaimText, ...] = ()  # DSP only
    risk_claims: tuple[ClaimText, ...] = ()  # DSP only
    cautions: tuple[Caution, ...] = ()  # DSP, or DSI when the label says which ingredient


@dataclass(frozen=True)
class Edge:
    """One claim from `start` to `end`, or one `has_ingredient` link (no claim fields)."""

    start: str
    type: EdgeType
    end: str
    source: Source | None = None  # iDISK's `Source` column: required on every delta edge
    claim_id: str | None = None  # claim:<dsld_id>:<kind>:<i>, nhp:<id>:<kind>:<i>, or eu:<policy_item_id>
    text: str | None = None  # the claim as extracted
    source_sentence: str | None = None  # the original label sentence, where a number or list depends on it
    verdict: Verdict | None = None  # EU only
    effect: Effect | None = None  # is_effective_for only, always set there
    dose: str | None = None
    duration: str | None = None
    population: str | None = None  # on an effect, e.g. "older adults"
    dsld_id: int | None = None
