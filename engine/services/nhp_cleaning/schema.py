"""What cleaning NHP licence text returns (spec 0019)."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class NhpClaim:
    """One kept claim of an NHP licence's Purpose or Risk text."""

    dsp_id: str              # the product's iDISK_ID
    kind: str                # "purpose" | "risk"
    section: str | None      # Risk section header; None for purpose or a headerless section
    index: int               # position among the product's sentences of this kind, before joins, splits and the screen
    part: int                # 0, or the position among the parts of a split sentence (C1)
    text: str                # line breaks repaired; a joined sentence holds both texts
    screen: str              # "checklist" | "rule" | "check" | "none"
    continues: bool          # a purpose part after ";" that starts lowercase, its predecessor kept (0010 Q19)

    def to_dict(self) -> dict:
        return asdict(self)
