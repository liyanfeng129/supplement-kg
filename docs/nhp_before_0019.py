"""The output of `attribute_nhp` as it was before spec 0019 was built (420,502 claims, saved 2026-12-27).

The scripts of specs 0010 and 0019 measured that version, and their samples and readings use its claims. The code has
moved on, so they read its saved output here:

    data/nhp_attribution_check/before_0019.jsonl.gz
"""

import gzip
import json
from types import SimpleNamespace

PATH = "data/nhp_attribution_check/before_0019.jsonl.gz"


def attributions():
    with gzip.open(PATH, "rt", encoding="utf-8") as f:
        return [json.loads(line, object_hook=lambda d: SimpleNamespace(**d)) for line in f]
