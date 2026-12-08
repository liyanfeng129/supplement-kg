"""What the iDISK repository hands out: the release as published (spec 0013).

An `Entity` is one row of an entity file, a `Relation` one row of a relation
file. The columns every file has are fields; the rest of the row stays in
`columns` under its published name, so nothing iDISK released is renamed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

IdiskType = Literal["DSI", "DSP", "Dis", "SS", "D"]
IdiskRelationType = Literal["has_ingredient", "is_effective_for", "has_adverse_reaction", "interacts_with"]


@dataclass(frozen=True)
class Entity:
    """One entity row. A DSP's `DSLD_ID` cell is a tuple of ints in `columns`."""

    idisk_id: str
    type: IdiskType
    name: str
    cui: str | None
    columns: dict  # the rest of the row, by its published column name; "" where the cell is empty


@dataclass(frozen=True)
class Relation:
    """One relation row, from `start` to `end` (iDISK ids). `source` is iDISK's `Source` cell."""

    start: str
    type: IdiskRelationType
    end: str
    source: str
    columns: dict  # the rest of the row (ratings, descriptions)


@dataclass(frozen=True)
class Release:
    """The whole release: every entity and every relation, in file order."""

    entities: list[Entity]
    relations: list[Relation]
