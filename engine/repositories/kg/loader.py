"""The entry to read knowledge graphs: `read_nodes`, `read_edges` and `query`.

The store writes graphs; this module only reads them, and never imports the
store. Where a graph's files live is `paths.py`'s business.

A graph's JSONL files are its delta on iDISK 2.0 (spec 0013); Neo4j holds the
release plus that delta, rebuilt by `store.rebuild_neo4j`. `query` reads Neo4j,
so it answers for the graph as it was last rebuilt. Neo4j's address and login come from `.env`
(`NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`).
"""

from __future__ import annotations

import json

from neo4j import GraphDatabase

from engine import config
from engine.repositories.kg import paths
from engine.repositories.kg.schema import Caution, ClaimText, Edge, Node


def read_nodes(name: str) -> list[Node]:
    """The delta nodes of graph `name` (new nodes and enrichments), in file order."""
    nodes = []
    with open(paths.graph_dir(name) / paths.NODES_NAME, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                record = json.loads(line)
                record["synonyms"] = tuple(record.get("synonyms", ()))
                for field in ("purpose_claims", "risk_claims"):
                    record[field] = tuple(ClaimText(**c) for c in record.get(field, ()))
                record["cautions"] = tuple(Caution(**c) for c in record.get("cautions", ()))
                nodes.append(Node(**record))
    return nodes


def read_edges(name: str) -> list[Edge]:
    """The delta edges of graph `name`, in file order."""
    with open(paths.graph_dir(name) / paths.EDGES_NAME, encoding="utf-8") as f:
        return [Edge(**json.loads(line)) for line in f if line.strip()]


def query(cypher: str, **params) -> list[dict]:
    """Run a read query on Neo4j; each record as a dict of its returned columns."""
    driver = GraphDatabase.driver(
        config.require("NEO4J_URI"), auth=(config.require("NEO4J_USER"), config.require("NEO4J_PASSWORD"))
    )
    try:
        records, _, _ = driver.execute_query(cypher, params, routing_="r")
        return [record.data() for record in records]
    finally:
        driver.close()
