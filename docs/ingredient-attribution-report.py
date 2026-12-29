"""Every number in docs/reports/2026-12-19-ingredient-attribution.md, recomputed from the data.

DSLD: spec 0009's rules run again over the full run, with spec 0014's saved model answers laid over them.
NHP: specs 0019 (cleaning) and 0010 (linking) run again over the iDISK release. The precision checks are counts of cases read (their sources
are named in the report); this script only puts exact 95% intervals on them. Nothing is written.
Run from the repo root (about a minute, 8 processes):

    .venv/bin/python docs/ingredient-attribution-report.py
"""

import collections
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd
from scipy.stats import beta

sys.path.insert(0, ".")
from engine.repositories.dsld.raw.loader import load_raw  # noqa: E402
from engine.repositories.dsld.runs.loader import read_rows  # noqa: E402
from engine.repositories.idisk.loader import read_release  # noqa: E402
from engine.repositories.idisk.schema import Release  # noqa: E402
from engine.services.ingredient_attribution import attribute, attribute_nhp  # noqa: E402
from engine.services.nhp_cleaning import apply_model_screen, clean_nhp  # noqa: E402

RUN = Path("data/dsld/runs/full214780-r4-2610131822-0")
CHECK = RUN / "attribution_check"


def dsld_chunk(rows):
    """One chunk of run rows -> plain tuples, rules only."""
    return [(a.dsld_id, a.kind, a.index, a.text, a.basis, a.open,
             tuple(dict.fromkeys(x.group or f"name:{x.name}" for x in a.ingredients)), "rule")
            for a in attribute(rows, load_raw([r["dsld_id"] for r in rows]))]


def nhp_chunk(k):
    """The k-th eighth of the NHP products -> the kept claims as plain tuples, and how many `clean_nhp` left."""
    release = read_release()
    products = [e for e in release.entities if e.type == "DSP" and e.columns.get("NHP_ID", "").strip()]
    products = products[k * len(products) // 8:(k + 1) * len(products) // 8]
    ids = {p.idisk_id for p in products}
    release = Release(entities=[e for e in release.entities if e.type == "DSI"] + products,
                      relations=[r for r in release.relations if r.start in ids])
    cleaned = clean_nhp(release)
    out = [(a.dsp_id, a.kind, a.text, a.basis, a.open, a.screen, tuple(x.dsi_id for x in a.ingredients))
           for a in attribute_nhp(release, apply_model_screen(cleaned))]
    return out, collections.Counter(c.kind for c in cleaned)


def interval(right, n):
    """Two-sided exact (Clopper-Pearson) 95% interval, in %."""
    low = 0.0 if right == 0 else beta.ppf(0.025, right, n - right + 1)
    high = 1.0 if right == n else beta.ppf(0.975, right + 1, n - right)
    return f"{right}/{n} = {100 * right / n:.1f} ({100 * low:.1f}-{100 * high:.1f})"


def summary(t, source, product):
    print(f"\n===== {source}: {len(t):,} claims, {t[product].nunique():,} products")
    table = t.groupby(["how", "kind"]).size().unstack(fill_value=0)
    table["all"] = table.sum(axis=1)
    table["share %"] = (100 * table["all"] / len(t)).round(1)
    print(table.to_string())
    hit = t[t.basis != "product_level"]
    for k, g in [("all", t), *t.groupby("kind")]:
        n = (g.basis != "product_level").sum()
        print(f"attributed, {k}: {n:,} of {len(g):,} = {100 * n / len(g):.1f}%")
    print(f"products with an attributed claim: {hit[product].nunique():,}"
          f" = {100 * hit[product].nunique() / t[product].nunique():.1f}%")
    print(f"distinct texts: {t.text.nunique():,}; attributed {hit.text.nunique():,}")
    links = hit.explode("ingredients")
    per = links.ingredients.value_counts()
    print(f"claim-ingredient links: {len(links):,}; ingredients: {len(per):,}; with 10+ claims: {(per >= 10).sum():,};"
          f" with 1 claim: {(per == 1).sum():,}; top 10 hold {100 * per.head(10).sum() / len(links):.1f}% of links,"
          f" top 100 {100 * per.head(100).sum() / len(links):.1f}%")
    print(f"ingredients per attributed claim: {hit.ingredients.map(len).value_counts().sort_index().head(6).to_dict()}")
    products = links.groupby("ingredients")[product].nunique()
    for name, n in per.head(10).items():
        print(f"   {name}: {n:,} claims, {products[name]:,} products")
    print("open:", t.groupby(["open", "kind", "basis"]).size().to_dict())
    return per


if __name__ == "__main__":
    # --- DSLD ---
    rows = [r for r in read_rows(RUN) if r["status"] == "ok" and (r["purpose"] or r["risk"])]
    with ProcessPoolExecutor(8) as pool:
        nhp_parts = pool.map(nhp_chunk, range(8))
        parts = pool.map(dsld_chunk, [rows[i:i + 2500] for i in range(0, len(rows), 2500)])
        out = [x for part in parts for x in part]
        nhp_out, cleaned = [], collections.Counter()
        for part, n_cleaned in nhp_parts:
            nhp_out += part
            cleaned += n_cleaned
    release = read_release()
    names = {e.idisk_id: e.name for e in release.entities if e.type == "DSI"}
    nhp_products = sum(e.type == "DSP" and bool(e.columns.get("NHP_ID", "").strip()) for e in release.entities)
    before = {"purpose": 216_080, "risk": 276_631}  # sentences before any screen; counted 2026-12-19, before spec 0019
    model = {}
    for p in sorted((CHECK / "full").glob("chunk_*.jsonl")):
        for line in open(p, encoding="utf-8"):
            a = json.loads(line)
            if a["decided_by"] == "model":
                model[a["dsld_id"], a["kind"], a["index"]] = a
    n_open = sum(x[5] == "label" for x in out)
    merged = []
    for x in out:
        a = model.pop(x[:3], None)
        if a:
            assert x[5] == "label" and x[4] == "product_level" and x[3] == a["text"], x
            x = (*x[:4], "single_ingredient", x[5],
                 tuple(dict.fromkeys(i["group"] or f"name:{i['name']}" for i in a["ingredients"])), "model")
        merged.append(x)
    assert not model, "every saved model answer belongs to an open claim of the rules' output"
    d = pd.DataFrame(merged, columns=["product", "kind", "index", "text", "basis", "open", "ingredients", "by"])
    d["how"] = d.basis.where(d.by == "rule", "single_ingredient (model)")
    per = summary(d, "DSLD", "product")
    print(f"ungrouped ingredients, known by name: {sum(k.startswith('name:') for k in per.index):,}")
    single = d[d.basis == "single_ingredient"].groupby("by")["product"].nunique()
    print(f"single-ingredient labels: {single.to_dict()}; open = label before the model: {n_open:,} claims, "
          f"{d[d.open == 'label']['product'].nunique():,} labels")
    left = d[(d.open == "label") & (d.by == "rule")]
    print(f"still open = label: {len(left):,} claims on {left['product'].nunique():,} labels")
    by_model = d[d.by == "model"].groupby("product").kind.agg(set)
    print(f"model labels with only risk claims: {(by_model == {'risk'}).sum():,} of {len(by_model):,}")

    # --- NHP ---
    n = pd.DataFrame(nhp_out, columns=["product", "kind", "text", "basis", "open", "screen", "ingredients"])
    n["how"] = n.basis
    per = summary(n, "NHP", "product")
    print({names[k]: int(v) for k, v in per.head(10).items()})
    print("screen:", n.groupby(["kind", "screen"]).size().to_dict())
    kept = n.kind.value_counts()
    print("after clean_nhp:", dict(cleaned))
    print("sentences before the screen:", before, "| dropped or joined:", {k: before[k] - int(kept[k]) for k in before},
          {k: f"{100 * (before[k] - kept[k]) / before[k]:.1f}%" for k in before})
    print(f"NHP products in the release: {nhp_products:,}")

    # --- The checks, counted by reading (see the report for each source) ---
    print("\n===== checks, right/read = % (exact 95% interval)")
    for name, right, read in [
            ("DSLD single by rule: labels read after the last fix", 260, 260),
            ("DSLD single by rule: labels read before it", 99, 100),
            ("DSLD single by rule: singular/space-free matches, before their fix", 119, 120),
            ("DSLD single by rule: claims", 620, 624),
            ("DSLD named, risk matches", 113, 113),
            ("DSLD named, purpose opening run", 182, 183),
            ("DSLD named, purpose opening run, held out", 118, 118),
            ("DSLD product level: no named active missed", 227, 228),
            ("DSLD model: added labels", 380, 382),
            ("DSLD model: yes labels of the full run, Claude", 30, 30),
            ("DSLD model: yes labels of the full run, human", 26, 30),
            ("claim question, Qwen", 297, 323), ("claim question, Claude", 284, 289),
            ("NHP one link = one medicinal ingredient (Health Canada)", 198, 198),
            ("NHP purpose single", 324, 334), ("NHP purpose named: no wrong DSI", 333, 333),
            ("NHP purpose named: fully right", 313, 333), ("NHP purpose product", 312, 333),
            ("NHP risk single", 325, 334), ("NHP risk named, before Q20", 301, 333),
            ("NHP risk product", 329, 333)]:
        print(f"{name}: {interval(right, read)}")

    # NHP: the 2,000-sentence check weighted by stratum size, for the build it was drawn from (before Q20).
    size = {"ps": 65117, "pn": 10020, "rs": 79882, "rn": 5178}
    rate = {"ps": (324, 334), "pn": (333, 333), "rs": (325, 334), "rn": (301, 333)}
    total = sum(size.values())
    p = sum(size[k] * r / m for k, (r, m) in rate.items()) / total
    se = sum((size[k] / total) ** 2 * (r / m) * (1 - r / m) / (m - 1) for k, (r, m) in rate.items()) ** 0.5
    print(f"NHP attributed sentences with no wrong DSI, weighted: {100 * p:.1f} "
          f"({100 * (p - 1.96 * se):.1f}-{100 * (p + 1.96 * se):.1f})")

    # --- The human review of 64 DSLD labels ---
    cases = json.load(open(CHECK / "review" / "cases.json"))["cases"]
    answers = json.load(open(CHECK / "review" / "reviews.json"))
    r = pd.DataFrame([(c["set"], c["qwen"], c["claude"], answers[c["case_id"]]["answer"]) for c in cases],
                     columns=["set", "qwen", "claude", "human"])
    print("\n===== human review\n", r.groupby(["set", "qwen", "claude", "human"], dropna=False).size().to_string())
    for who in ("qwen", "claude"):
        print(f"human and {who} agree on yes or not yes: {((r.human == 'yes') == (r[who] == 'yes')).sum()} of {len(r)}")
