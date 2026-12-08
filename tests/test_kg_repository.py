"""repositories/kg (spec 0013, round 2): write_graph checks a delta against iDISK, the loader reads it back,
rebuild_neo4j loads iDISK plus the delta.

Graphs are redirected by patching `paths.KG_ROOT`; Neo4j by patching
`GraphDatabase.driver`, the library boundary, with a fake that records queries.
The iDISK base is a small hand-made `Release`.
"""

from __future__ import annotations

import json

import pytest

from engine.repositories.idisk.schema import Entity, Relation, Release
from engine.repositories.kg import loader, paths, store
from engine.repositories.kg.schema import Caution, ClaimText, Edge, Node

BASE = Release(
    entities=[
        Entity(idisk_id="DSP000001", type="DSP", name="Melatonin 3 mg", cui=None, columns={"DSLD_ID": (1,), "Purpose": ""}),
        Entity(idisk_id="DSI000001", type="DSI", name="Melatonin", cui="C0025219", columns={"Safety": ""}),
        Entity(idisk_id="DIS000001", type="Dis", name="Insomnia", cui="C0917801", columns={}),
    ],
    relations=[Relation(start="DSP000001", type="has_ingredient", end="DSI000001", source="DSLD", columns={})],
)
NODES = [
    Node(
        id="DSP000001", label="DSP",
        purpose_claims=(ClaimText(claim_id="claim:1:purpose:0", text="promotes sleep health"),),
    ),
    Node(
        id="DSI000001", label="DSI",
        cautions=(
            Caution(
                claim_id="claim:1:risk:0", text="not to be taken by pregnant women", source="DSLD",
                strength="do_not_use", about="population:pregnancy", dsld_id=1,
            ),
        ),
    ),
    Node(id="fn:sleep", label="Function", name="sleep", kind="function", synonyms=("sleep health",)),
]
EDGES = [
    Edge(
        start="DSI000001", type="supports", end="fn:sleep", source="DSLD",
        claim_id="claim:1:purpose:0", text="promotes sleep health", dsld_id=1,
    ),
    Edge(
        start="DSI000001", type="is_effective_for", end="DIS000001", source="DSLD", effect="treat",
        claim_id="claim:1:purpose:1", text="helps with insomnia", dsld_id=1,
    ),
]


@pytest.fixture(autouse=True)
def kg_root(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "KG_ROOT", tmp_path)
    return tmp_path


def test_written_graph_reads_back_equal():
    store.write_graph("pilot", NODES, EDGES, BASE)

    assert loader.read_nodes("pilot") == NODES
    assert loader.read_edges("pilot") == EDGES


def test_unset_fields_are_left_out_of_the_files(kg_root):
    store.write_graph("pilot", NODES, EDGES, BASE)

    third_node = json.loads((kg_root / "pilot" / "nodes.jsonl").read_text().splitlines()[2])
    assert third_node == {"id": "fn:sleep", "label": "Function", "name": "sleep", "synonyms": ["sleep health"], "kind": "function"}


def test_refuses_every_problem_at_once_and_writes_nothing(kg_root):
    nodes = [
        *NODES,
        Node(id="fn:sleep", label="Function", name="sleep again", kind="function"),
        Node(id="DSI000001", label="DSP"),
        Node(id="DIS000001", label="Dis", name="renamed"),
        Node(id="ing:melatonin", label="DSI", name="Melatonin"),
        Node(id="fn:calm", label="Function", name="calm"),
        Node(id="dsld:9", label="DSP", name="X", cautions=(
            Caution(claim_id="c", text="t", source="DSLD", strength="consult", about="pregnancy"),
        )),
    ]
    edges = [
        Edge(start="DSI000001", type="supports", end="fn:missing", source="DSLD", claim_id="c", text="t"),
        Edge(start="DSI000001", type="supports", end="DIS000001", source="DSLD", claim_id="c", text="t"),
        Edge(start="DSI000001", type="interacts_with", end="DIS000001", source="DSLD"),
        Edge(start="DSP000001", type="has_ingredient", end="DSI000001"),
        Edge(start="DSI000001", type="is_effective_for", end="DIS000001", source="DSLD", claim_id="c", text="t"),
        Edge(start="DSI000001", type="supports", end="fn:sleep", source="DSLD"),
    ]

    with pytest.raises(ValueError) as refused:
        store.write_graph("pilot", nodes, edges, BASE)

    message = str(refused.value)
    assert "duplicate node id fn:sleep" in message
    assert "enrichment DSI000001: label DSP, iDISK has DSI" in message
    assert "enrichment DIS000001: may not set ['name']" in message
    assert "new node ing:melatonin: a new DSI needs a prefix" in message
    assert "new node fn:calm: a Function needs kind" in message
    assert "caution about 'pregnancy' is not <kind>:<value>" in message
    assert "end fn:missing is in neither delta nor iDISK" in message
    assert "end is a Dis, allowed ['Function']" in message
    assert "the delta may not add interacts_with" in message
    assert "no source" in message
    assert "effect is set on is_effective_for and nowhere else" in message
    assert "a claim edge needs claim_id and text" in message
    assert not (kg_root / "pilot").exists()


class FakeSession:
    def __init__(self, driver):
        self.driver = driver

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def run(self, cypher):
        self.driver.queries.append((cypher, None))
        return self

    def consume(self):
        return None


class FakeDriver:
    def __init__(self):
        self.queries: list[tuple[str, dict | None]] = []
        self.closed = False

    def session(self):
        return FakeSession(self)

    def execute_query(self, cypher, params=None, **kwargs):
        self.queries.append((cypher, params))
        if cypher.startswith("MATCH (n) RETURN"):
            return [
                {"label": "DSI", "added": False, "enriched": True, "n": 1},
                {"label": "Function", "added": True, "enriched": False, "n": 1},
            ], None, None
        if cypher.startswith("MATCH (a)-[r]->()"):
            return [
                {"type": "has_ingredient", "source": "DSLD", "added": False, "start": "DSP", "n": 1},
                {"type": "supports", "source": "DSLD", "added": True, "start": "DSI", "n": 1},
            ], None, None
        return [], None, None

    def close(self):
        self.closed = True


def test_rebuild_wipes_then_loads_base_and_delta(monkeypatch):
    monkeypatch.setenv("NEO4J_URI", "bolt://localhost:7687")
    monkeypatch.setenv("NEO4J_USER", "neo4j")
    monkeypatch.setenv("NEO4J_PASSWORD", "pw")
    fake = FakeDriver()
    monkeypatch.setattr(store.GraphDatabase, "driver", lambda uri, auth: fake)
    store.write_graph("pilot", NODES, EDGES, BASE)

    counts = store.rebuild_neo4j("pilot", BASE)

    cyphers = [q for q, _ in fake.queries]
    assert cyphers[0].startswith("MATCH ()-[r]->() CALL (r) { DELETE r }")
    first_edge = next(i for i, q in enumerate(cyphers) if "CREATE (a)-" in q)
    last_node = max(i for i, q in enumerate(cyphers) if "CREATE (n:" in q or "SET n += row.props" in q)
    assert last_node < first_edge
    dsp = next(p for q, p in fake.queries if "CREATE (n:`DSP`)" in q)["rows"][0]
    assert dsp == {"id": "DSP000001", "name": "Melatonin 3 mg", "added": False, "DSLD_ID": [1]}
    enrich = next(p for q, p in fake.queries if "MATCH (n:`DSI`" in q)["rows"][0]
    assert enrich["props"] == {
        "do_not_use": ["population:pregnancy"], "caution_texts": ["not to be taken by pregnant women"], "enriched": True,
    }
    supports = next(p for q, p in fake.queries if "`supports`" in q)["rows"][0]["props"]
    assert supports["Source"] == "DSLD" and supports["added"] is True and "source" not in supports
    assert counts == {
        "DSI/idisk": 1, "DSI/enriched": 1, "Function/new": 1,
        "has_ingredient/DSLD/idisk": 1, "supports/DSLD/added/DSI": 1,
    }
    assert fake.closed
