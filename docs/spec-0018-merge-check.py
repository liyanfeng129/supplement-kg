"""Spec 0018's numbers: DSLD, NHP and EU claims in one table, before any NER.

Rebuilds each source's attributed claims (DSLD: spec 0009's rules with spec 0014's saved answers; NHP:
spec 0010; EU: spec 0017's claims.jsonl), puts them in one shape, checks that nothing is lost,
and prints the tables in the spec. Run from the repo root (about a minute, on 8 processes):

    .venv/bin/python docs/spec-0018-merge-check.py [out_dir]

With `out_dir`, also writes claims.csv (one row per claim and subject) and texts.csv (what the NER reads).
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

sys.path.insert(0, ".")
from engine.repositories.dsld.raw.loader import load_raw  # noqa: E402
from engine.repositories.dsld.runs.loader import read_rows  # noqa: E402
from engine.repositories.idisk.loader import read_release  # noqa: E402
from engine.services.ingredient_attribution import attribute, attribute_nhp  # noqa: E402
from engine.services.nhp_cleaning import apply_model_screen, clean_nhp  # noqa: E402

RUN = Path("data/dsld/runs/full214780-r4-2610131822-0")
COLUMNS = ["source", "claim_id", "section", "text", "subject_kind", "subject", "product", "basis", "verdict", "screen"]


def dsld_chunk(job):
    """One chunk of run rows -> table rows. A claim tied to no ingredient keeps its product as subject."""
    rows, model = job
    out = []
    for a in attribute(rows, load_raw([r["dsld_id"] for r in rows])):
        d = model.get((a.dsld_id, a.kind, a.index)) or a.to_dict()
        product = f"dsld:{a.dsld_id}"
        subjects = [("dsld_group", x["group"]) if x["group"] else ("dsld_name", x["name"]) for x in d["ingredients"]]
        out += [("DSLD", f"claim:{a.dsld_id}:{a.kind}:{a.index}", a.kind, a.text, k, s, product, d["basis"], "", "")
                for k, s in subjects or [("product", product)]]
    return out


def nhp(_):
    """The NHP claims: the subjects are iDISK DSIs already."""
    release = read_release()
    return [("NHP", f"nhp:{a.dsp_id}:{a.kind}:{a.index}" + (f".{a.part}" if a.part else ""), a.kind, a.text, k, s, a.dsp_id, a.basis, "", a.screen)
            for a in attribute_nhp(release, apply_model_screen(clean_nhp(release)))
            for k, s in [("dsi", x.dsi_id) for x in a.ingredients] or [("product", a.dsp_id)]]


def eu():
    """The EU claims, already cut and with their subjects (docs/spec-0017-eu-claims.py)."""
    return [("EU_register", r["claim_id"], r["section"], r["text"],
             "product" if r["subject_kind"] == "product" else "eu_substance", r["subject"],
             r["subject"] if r["subject_kind"] == "product" else "", "", r["verdict"], "")
            for r in map(json.loads, open("data/eu_register/split/claims.jsonl", encoding="utf-8"))]


if __name__ == "__main__":
    model = {}
    for p in sorted((RUN / "attribution_check" / "full").glob("chunk_*.jsonl")):
        for line in open(p, encoding="utf-8"):
            a = json.loads(line)
            model.setdefault(a["dsld_id"], {})[(a["dsld_id"], a["kind"], a["index"])] = a
    rows = [r for r in read_rows(RUN) if r["status"] == "ok" and (r["purpose"] or r["risk"])]
    expected = sum(len(r["purpose"] or []) + len(r["risk"] or []) for r in rows)
    jobs = []
    for i in range(0, len(rows), 2500):
        chunk = rows[i:i + 2500]
        jobs.append((chunk, {k: v for r in chunk for k, v in model.get(r["dsld_id"], {}).items()}))
    with ProcessPoolExecutor(8) as pool:
        nhp_rows = pool.submit(nhp, None)
        out = [row for part in pool.map(dsld_chunk, jobs) for row in part] + nhp_rows.result()
    t = pd.DataFrame(out + eu(), columns=COLUMNS)
    t["text"] = t.text.str.split().str.join(" ")          # runs of spaces and line breaks read as one space

    # Two ingredient rows of one label can share a group: the same (claim, subject) counts once.
    n, attributed = len(t), int((t[t.source == "DSLD"].subject_kind != "product").sum())
    t = t.drop_duplicates(["claim_id", "subject_kind", "subject"])
    print(f"DSLD claim-ingredient links before dropping repeats: {attributed:,} (spec 0016: 271,245)")
    print(f"repeated (claim, subject) rows dropped: {n - len(t):,}")
    claims = t.drop_duplicates("claim_id")
    assert (claims.source == "DSLD").sum() == expected, "every DSLD claim of the run is in the table"
    assert (t.groupby("claim_id").text.nunique() == 1).all(), "a claim_id has one text"
    assert (t.text.str.strip() != "").all() and (t.subject != "").all()

    texts = claims.groupby(["source", "section", "text"], sort=False).size().rename("claims").reset_index()
    texts.insert(0, "text_id", [f"T{i}" for i in range(len(texts))])
    t = t.merge(texts[["text_id", "source", "section", "text"]], on=["source", "section", "text"], validate="m:1")
    by = ["source", "section"]
    print(pd.DataFrame({"rows": t.groupby(by).size(), "claims": claims.groupby(by).size(),
                        "distinct texts": texts.groupby(by).size()}).to_string())
    print(f"all: {len(t):,} rows, {len(claims):,} claims, {len(texts):,} distinct (source, section, text);"
          f" without EU {(texts.source != 'EU_register').sum():,}")
    print(t.groupby(["source", "subject_kind"]).agg(rows=("claim_id", "size"), subjects=("subject", "nunique")).to_string())
    check = claims[claims.screen == "check"]
    print(f"NHP claims the screen left as `check`: {len(check):,} ({check.text.nunique():,} distinct texts)")
    shared = texts.groupby("text").source.nunique()
    print(f"texts word for word in more than one source: {(shared > 1).sum()}")
    if len(sys.argv) > 1:
        t.drop(columns="text").to_csv(Path(sys.argv[1]) / "claims.csv", index=False)
        texts.to_csv(Path(sys.argv[1]) / "texts.csv", index=False)
