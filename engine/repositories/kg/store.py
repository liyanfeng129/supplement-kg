"""The entry to write knowledge graphs: `write_graph` and `rebuild_neo4j` (spec 0013, round 2).

The loader reads graphs; this module only writes them, and never imports the
loader. Where a graph's files live is `paths.py`'s business.

**A graph's JSONL files are its delta on iDISK 2.0**, and the iDISK release is
its base. `write_graph` checks a whole delta against the base and overwrites
its two files; nothing appends. `rebuild_neo4j` makes Neo4j a copy of base plus
delta: it wipes the database and loads both again, so nothing edited in Neo4j
by hand survives a rebuild. It reads the delta files it copies, which ADR 0003
rule 5 allows a store to do to serve its write. The base comes from the
caller, read through `idisk.loader` (ADR 0003 rule 2).
"""

from __future__ import annotations

import dataclasses
import json
from collections import Counter
from typing import get_args

from neo4j import GraphDatabase

from engine import config
from engine.repositories.kg import paths
from engine.repositories.idisk.schema import Release
from engine.repositories.kg.schema import DELTA_ENDS, ENRICHMENT_FIELDS, NEW_ID_PREFIXES, CautionKind, Edge, Node


def write_graph(name: str, nodes: list[Node], edges: list[Edge], base: Release) -> None:
    """Check the delta `name` against the iDISK `base`, then overwrite its `nodes.jsonl` and `edges.jsonl`.

    Refuses, naming every problem in one `ValueError`: a duplicate delta id; a
    new node without a name, whose id lacks its label's prefix, or a `Function`
    without `kind`; an enrichment whose label differs from iDISK's type or that
    sets anything but `ENRICHMENT_FIELDS`; a caution whose `about` is not
    `<kind>:<value>`; an edge whose end is in neither delta nor base, or
    between labels `DELTA_ENDS` does not allow; an edge without `source`; a
    claim edge (anything but `has_ingredient`) without `claim_id` and `text`;
    and `effect` missing on `is_effective_for` or set on anything else.
    Nothing is written when anything is refused.
    """
    # 1. Check nodes: ids unique; a new node carries its prefix, an enrichment only adds.
    problems = []
    type_of = {entity.idisk_id: entity.type for entity in base.entities}
    label_of: dict[str, str] = dict(type_of)
    seen: set[str] = set()
    for node in nodes:
        if node.id in seen:
            problems.append(f"duplicate node id {node.id}")
        seen.add(node.id)
        if node.id in type_of:
            if node.label != type_of[node.id]:
                problems.append(f"enrichment {node.id}: label {node.label}, iDISK has {type_of[node.id]}")
            set_fields = {k for k, v in dataclasses.asdict(node).items() if v not in (None, (), "")}
            extra = set_fields - ENRICHMENT_FIELDS - {"id", "label"}
            if extra:
                problems.append(f"enrichment {node.id}: may not set {sorted(extra)}")
        else:
            if not node.id.startswith(NEW_ID_PREFIXES.get(node.label, ())):
                problems.append(f"new node {node.id}: a new {node.label} needs a prefix in {NEW_ID_PREFIXES.get(node.label, ())}")
            if not node.name:
                problems.append(f"new node {node.id}: no name")
            if node.label == "Function" and node.kind is None:
                problems.append(f"new node {node.id}: a Function needs kind")
            label_of[node.id] = node.label
        for caution in node.cautions:
            kind, _, value = caution.about.partition(":")
            if kind not in get_args(CautionKind) or not value:
                problems.append(f"node {node.id}: caution about {caution.about!r} is not <kind>:<value>")

    # 2. Check edges: ends present and allowed, every edge sourced, claim edges carry their claim.
    for i, edge in enumerate(edges):
        where = f"edge {i} ({edge.start} -{edge.type}-> {edge.end})"
        if edge.type not in DELTA_ENDS:
            problems.append(f"{where}: the delta may not add {edge.type}")
            continue
        starts, ends = DELTA_ENDS[edge.type]
        for end_id, allowed, side in ((edge.start, starts, "start"), (edge.end, ends, "end")):
            if end_id not in label_of:
                problems.append(f"{where}: {side} {end_id} is in neither delta nor iDISK")
            elif label_of[end_id] not in allowed:
                problems.append(f"{where}: {side} is a {label_of[end_id]}, allowed {sorted(allowed)}")
        if edge.source is None:
            problems.append(f"{where}: no source")
        if edge.type != "has_ingredient" and not (edge.claim_id and edge.text):
            problems.append(f"{where}: a claim edge needs claim_id and text")
        if (edge.type == "is_effective_for") != (edge.effect is not None):
            problems.append(f"{where}: effect is set on is_effective_for and nowhere else")
    if problems:
        raise ValueError(f"graph {name!r} refused:\n  " + "\n  ".join(problems))

    # 3. Write both files whole; unset fields are left out of each line.
    folder = paths.graph_dir(name)
    folder.mkdir(parents=True, exist_ok=True)
    for file_name, records in ((paths.NODES_NAME, nodes), (paths.EDGES_NAME, edges)):
        with open(folder / file_name, "w", encoding="utf-8") as f:
            for record in records:
                row = {k: v for k, v in dataclasses.asdict(record).items() if v not in (None, (), "")}
                f.write(json.dumps(row, ensure_ascii=False) + "\n")


def rebuild_neo4j(name: str, base: Release) -> dict[str, int]:
    """Make Neo4j a copy of the iDISK `base` plus the delta `name`; the counts of the delta report.

    Keys: `<label>/idisk`, `<label>/new`, `<label>/enriched` per node label, and
    `<relation>/<Source>/idisk` or `<relation>/<Source>/added/<start label>` per
    relationship. Every node and relationship gets `added` (false for iDISK);
    an enriched iDISK node also gets `enriched: true`. A node's `cautions` are
    flattened into `do_not_use`, `consult` (the `about` terms) and
    `caution_texts`, its claim lists into lists of their texts, since Neo4j
    properties cannot hold maps. iDISK columns keep their published names; an
    empty cell is left out.
    """
    batch = 10_000

    # 1. Read the delta's two files.
    folder = paths.graph_dir(name)
    with open(folder / paths.NODES_NAME, encoding="utf-8") as f:
        delta_nodes = [json.loads(line) for line in f if line.strip()]
    with open(folder / paths.EDGES_NAME, encoding="utf-8") as f:
        delta_edges = [json.loads(line) for line in f if line.strip()]

    # 2. Group what gets created: nodes by label, enrichments by label, edges by (type, start label, end label).
    type_of = {entity.idisk_id: entity.type for entity in base.entities}
    create_nodes: dict[str, list[dict]] = {}
    for entity in base.entities:
        props = {"id": entity.idisk_id, "name": entity.name, "added": False}
        if entity.cui:
            props["cui"] = entity.cui
        for column, value in entity.columns.items():
            if value not in ("", ()):
                props[column] = list(value) if isinstance(value, tuple) else value
        create_nodes.setdefault(entity.type, []).append(props)
    enrich_nodes: dict[str, list[dict]] = {}
    label_of = dict(type_of)
    for row in delta_nodes:
        label = row.pop("label")
        cautions = row.pop("cautions", [])
        for field in ("purpose_claims", "risk_claims"):
            if field in row:
                row[field] = [c["text"] for c in row[field]]
        for strength in ("do_not_use", "consult"):
            about = [c["about"] for c in cautions if c["strength"] == strength]
            if about:
                row[strength] = about
        if cautions:
            row["caution_texts"] = [c["text"] for c in cautions]
        if row["id"] in type_of:
            node_id = row.pop("id")
            enrich_nodes.setdefault(label, []).append({"id": node_id, "props": {**row, "enriched": True}})
        else:
            create_nodes.setdefault(label, []).append({**row, "added": True})
            label_of[row["id"]] = label
    create_edges: dict[tuple[str, str, str], list[dict]] = {}
    for relation in base.relations:
        props = {"Source": relation.source, "added": False}
        props.update({k: v for k, v in relation.columns.items() if v != ""})
        key = (relation.type, type_of[relation.start], type_of[relation.end])
        create_edges.setdefault(key, []).append({"start": relation.start, "end": relation.end, "props": props})
    for row in delta_edges:
        start, edge_type, end = row.pop("start"), row.pop("type"), row.pop("end")
        props = {"Source": row.pop("source"), **row, "added": True}
        key = (edge_type, label_of[start], label_of[end])
        create_edges.setdefault(key, []).append({"start": start, "end": end, "props": props})

    driver = GraphDatabase.driver(
        config.require("NEO4J_URI"), auth=(config.require("NEO4J_USER"), config.require("NEO4J_PASSWORD"))
    )
    try:
        # 3. Wipe in batches, relationships first: one transaction would not fit the heap, and a DSI
        #    with thousands of `has_ingredient` links would overflow a batch of nodes. Then every constraint.
        with driver.session() as session:
            session.run("MATCH ()-[r]->() CALL (r) { DELETE r } IN TRANSACTIONS OF 10000 ROWS").consume()
            session.run("MATCH (n) CALL (n) { DELETE n } IN TRANSACTIONS OF 10000 ROWS").consume()
        records, _, _ = driver.execute_query("SHOW CONSTRAINTS YIELD name")
        for record in records:
            driver.execute_query(f"DROP CONSTRAINT `{record['name']}`")

        # 4. One uniqueness constraint on `id` per label, then nodes, enrichments and relationships, in batches.
        for label in sorted(set(create_nodes) | set(enrich_nodes)):
            driver.execute_query(
                f"CREATE CONSTRAINT kg_{label.lower()}_id IF NOT EXISTS FOR (n:`{label}`) REQUIRE n.id IS UNIQUE"
            )
        for label, rows in create_nodes.items():
            for i in range(0, len(rows), batch):
                driver.execute_query(
                    f"UNWIND $rows AS row CREATE (n:`{label}`) SET n = row", {"rows": rows[i : i + batch]}
                )
        for label, rows in enrich_nodes.items():
            driver.execute_query(
                f"UNWIND $rows AS row MATCH (n:`{label}` {{id: row.id}}) SET n += row.props", {"rows": rows}
            )
        for (edge_type, start_label, end_label), rows in create_edges.items():
            for i in range(0, len(rows), batch):
                driver.execute_query(
                    f"UNWIND $rows AS row MATCH (a:`{start_label}` {{id: row.start}}) "
                    f"MATCH (b:`{end_label}` {{id: row.end}}) "
                    f"CREATE (a)-[r:`{edge_type}`]->(b) SET r = row.props",
                    {"rows": rows[i : i + batch]},
                )

        # 5. Count what Neo4j now holds, in the delta report's terms.
        counts: Counter[str] = Counter()
        records, _, _ = driver.execute_query(
            "MATCH (n) RETURN labels(n)[0] AS label, n.added AS added, "
            "coalesce(n.enriched, false) AS enriched, count(*) AS n"
        )
        for record in records:
            counts[f"{record['label']}/{'new' if record['added'] else 'idisk'}"] += record["n"]
            if record["enriched"]:
                counts[f"{record['label']}/enriched"] += record["n"]
        records, _, _ = driver.execute_query(
            "MATCH (a)-[r]->() RETURN type(r) AS type, r.Source AS source, r.added AS added, "
            "labels(a)[0] AS start, count(*) AS n"
        )
        for record in records:
            where = f"added/{record['start']}" if record["added"] else "idisk"
            counts[f"{record['type']}/{record['source']}/{where}"] += record["n"]
        return dict(counts)
    finally:
        driver.close()
