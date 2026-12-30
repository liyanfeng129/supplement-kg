"""The entry to read the iDISK 2.0 release: `read_release` (spec 0013).

The release is downloaded, so there is no store. Rows come back as published:
nothing is merged, renamed or dropped. The one change is that a DSP's
`DSLD_ID` cell, pipe-delimited text such as `" | 34066 | 73755"`, becomes a
tuple of ints, because that is how a label claim finds its product.
"""

from __future__ import annotations

import csv
import sys

from engine.repositories.idisk import paths
from engine.repositories.idisk.schema import Entity, Relation, Release


def read_release() -> Release:
    """All five entity files and all four relation files, in file order."""
    # Background and Purpose cells exceed csv's default field limit.
    csv.field_size_limit(sys.maxsize)

    # 1. Entities: iDISK_ID, Name and CUI are fields, the rest stays in `columns`.
    entities = []
    for idisk_type, file_name in paths.ENTITY_FILES.items():
        with open(paths.IDISK_ROOT / "Entity" / file_name, encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                columns = {k: v for k, v in row.items() if k not in ("iDISK_ID", "Name", "CUI")}
                if "DSLD_ID" in columns:
                    columns["DSLD_ID"] = tuple(int(x) for x in columns["DSLD_ID"].split("|") if x.strip())
                entities.append(
                    Entity(
                        idisk_id=row["iDISK_ID"], type=idisk_type, name=row["Name"],
                        cui=row.get("CUI") or None, columns=columns,
                    )
                )

    # 2. Relations: the two end columns, Relation and Source are fields, the rest stays in `columns`.
    #    Each end column is named after the entity type at that end.
    end_columns = {
        "has_ingredient": ("DSP", "DSI"),
        "is_effective_for": ("DSI", "Dis"),
        "has_adverse_reaction": ("DSI", "SS"),
        "interacts_with": ("DSI", "D"),
    }
    relations = []
    for relation_type, file_name in paths.RELATION_FILES.items():
        start_col, end_col = end_columns[relation_type]
        with open(paths.IDISK_ROOT / "Relation" / file_name, encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                columns = {k: v for k, v in row.items() if k not in (start_col, end_col, "Relation", "Source")}
                relations.append(
                    Relation(
                        start=row[start_col], type=relation_type, end=row[end_col],
                        source=row["Source"], columns=columns,
                    )
                )
    return Release(entities=entities, relations=relations)
