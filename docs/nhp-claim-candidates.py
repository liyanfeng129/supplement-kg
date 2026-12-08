"""Mine NHP claim-filter candidates: the most frequent Purpose and Risk sentences in iDISK 2.0.

Produces docs/nhp-claim-candidates.md (see its "How these were found"). Run from the
repo root:

    .venv/bin/python docs/nhp-claim-candidates.py OUT.md

Refuses to overwrite OUT.md, so ticks already made in the checklist are never lost.

Sentences and sections are cut by spec 0010's rules (§ Sentences); the normaliser is
this script's own, for counting only.
"""

import collections
import csv
import os
import re
import sys

DSP = "datasets/iDISK2.0/Data/Entity/DSP.csv"
TOP = 300

SENT = re.compile(r"(?<=[.!?])\s*(?=[A-Z(])")
HEADER = re.compile(r"^([A-Z][^:.]{0,39}):\s*(.*)$", re.S)
MIDWORD_BREAK = re.compile(r"([a-z])\n([a-z])")


def main(out):
    if os.path.exists(out):
        sys.exit(f"{out} exists; refusing to overwrite its ticks")

    counts = {"purpose": collections.Counter(), "risk": collections.Counter()}
    products = {"purpose": collections.defaultdict(set), "risk": collections.defaultdict(set)}
    printed = {"purpose": {}, "risk": {}}
    sections = collections.defaultdict(collections.Counter)
    n_products = 0

    with open(DSP, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if not row["NHP_ID"]:
                continue
            n_products += 1
            blocks = [("purpose", None, row["Purpose"])]
            for part in row["Risk"].split("|"):
                part = part.strip()
                if not part:
                    continue
                m = HEADER.match(part)
                blocks.append(("risk", *((m.group(1).strip(), m.group(2)) if m else (None, part))))
            for kind, section, body in blocks:
                for s in SENT.split(body):
                    s = s.strip()
                    if not s:
                        continue
                    key = " ".join(re.sub(r"[^a-z0-9]+", " ", MIDWORD_BREAK.sub(r"\1\2", s).lower()).split())
                    if not key:
                        continue
                    counts[kind][key] += 1
                    products[kind][key].add(row["iDISK_ID"])
                    printed[kind].setdefault(key, row["iDISK_ID"])
                    if kind == "risk":
                        sections[key][section or "(no header)"] += 1

    lines = [
        "# NHP claim-filter candidates",
        "",
        "Tick `[x]` every sentence that is **not** a purpose or a risk (it goes on the NHP filter list). Leave real",
        "purposes and cautions unticked. A `⚑` marks a case whose rule is not decided yet; see",
        "[Open cases](#open-cases).",
        "",
        "Each line: occurrences · products · (risk only) its most common section · sentence (normalised) · a sample",
        "product (`DSP…`, look it up in `DSP.csv` for the text as printed).",
        "",
        "## How these were found",
        "",
        f"- **Source data:** `{DSP}`, iDISK 2.0, the {n_products:,} products with an `NHP_ID`; their `Purpose` and",
        "  `Risk` are Health Canada licence text.",
        "- **Script:** [`docs/nhp-claim-candidates.py`](nhp-claim-candidates.py). It refuses to overwrite an existing",
        "  output file, so this checklist's ticks are safe.",
        "",
        "Steps:",
        "",
        "1. **Cut** Risk at `|` into sections, with the header before the first `:` (spec 0010 § Sentences), and",
        "   cut each Purpose and each section body into sentences after `.` `!` `?` followed by an uppercase letter",
        "   or `(`.",
        "2. **Normalise** for counting: join a line break inside a word (`functio\\nn`), lowercase, any run of",
        "   non-alphanumerics becomes one space. Numbers are kept, so `for use beyond 3 months` and",
        "   `… 6 months` are separate lines.",
        f"3. **Count** each sentence (occurrences, and distinct products) and keep the top {TOP} of each kind.",
        "",
    ]
    for kind in ("purpose", "risk"):
        total = sum(counts[kind].values())
        top = counts[kind].most_common(TOP)
        covered = sum(c for _, c in top)
        lines += [
            f"## {kind.capitalize()}",
            "",
            f"{total:,} sentences, {len(counts[kind]):,} distinct; these {TOP} cover {covered:,} "
            f"({covered / total:.1%}).",
            "",
        ]
        for key, c in top:
            sample = printed[kind][key]
            section = f" · {sections[key].most_common(1)[0][0]}" if kind == "risk" else ""
            lines.append(f"- [ ] {c:,} · {len(products[kind][key]):,}{section} · {key} · {sample}")
        lines.append("")

    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    main(sys.argv[1])
