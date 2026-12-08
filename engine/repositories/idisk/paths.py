"""Where the iDISK 2.0 public release lives. Locations only: nothing here reads or writes.

The release is downloaded, never written by the engine (spec 0013): five entity
files under `Entity/` and four relation files under `Relation/`. A test
redirects the release by patching `IDISK_ROOT` here, and nowhere else: it is
read at call time, never bound as a default argument.
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]

IDISK_ROOT = REPO_ROOT / "datasets" / "iDISK2.0" / "Data"

# Entity type -> its file under Entity/.
ENTITY_FILES = {"DSI": "DSI.csv", "DSP": "DSP.csv", "Dis": "Dis.csv", "SS": "SS.csv", "D": "D.csv"}

# Relation -> its file under Relation/.
RELATION_FILES = {
    "has_ingredient": "dsp_dsi.csv",
    "is_effective_for": "dsi_dis.csv",
    "has_adverse_reaction": "dsi_ss.csv",
    "interacts_with": "dsi_d.csv",
}
