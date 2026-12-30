"""Where knowledge graphs live. Locations only: nothing here reads or writes.

A graph is a directory under `KG_ROOT`, `data/kg/<name>/`, holding `nodes.jsonl`
and `edges.jsonl` (spec 0013). Those two files are the graph; Neo4j is rebuilt
from them. A test redirects graphs by patching `KG_ROOT` here, and nowhere else:
it is read at call time, never bound as a default argument.
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]

KG_ROOT = REPO_ROOT / "data" / "kg"

NODES_NAME = "nodes.jsonl"
EDGES_NAME = "edges.jsonl"


def graph_dir(name: str) -> Path:
    """The folder of graph `name`, e.g. `data/kg/pilot/`."""
    return KG_ROOT / name
