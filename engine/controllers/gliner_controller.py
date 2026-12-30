"""Drives one `GlinerModel`: readies it, runs texts through it, reports progress (spec 0015).

**Per model, not per workflow.** It knows nothing about claims or target types; the label names are the caller's.
There are no checks and no parser: a span comes with its offsets, so there is no text to validate.

**The controller creates and owns its model.** `close()` closes it. Passing a model in is the seam tests use.
"""

from __future__ import annotations

import logging
import time
from typing import Sequence

from engine.models.base_model import Progress, ProgressFn
from engine.models.gliner_model import GlinerModel, RawSpan

log = logging.getLogger(__name__)

# Texts handed to the model per call, and so per progress report. The model cuts them into forward passes itself.
_CHUNK = 2000


class GlinerController:
    """Owns the span model and runs texts through it."""

    def __init__(self, model: GlinerModel | None = None):
        self.model = GlinerModel() if model is None else model

    def close(self) -> None:
        """Close the model and free the card. Idempotent."""
        self.model.close()

    def run(
        self, texts: Sequence[str], labels: Sequence[str], threshold: float, on_progress: ProgressFn | None = None
    ) -> list[list[RawSpan]]:
        """Each text's spans, in input order. No texts load no model.

        Texts go to the model shortest first, so that those in one pass have about the same length and little of the
        pass is padding.
        """
        if not texts:
            return []
        self.model.ready()
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
        out: list[list[RawSpan]] = [[] for _ in texts]
        started = time.monotonic()
        for at in range(0, len(order), _CHUNK):
            chunk = order[at:at + _CHUNK]
            for i, spans in zip(chunk, self.model.predict([texts[i] for i in chunk], labels, threshold), strict=True):
                out[i] = spans
            done = at + len(chunk)
            progress = Progress(done=done, total=len(texts), detail=f"{done / max(time.monotonic() - started, 1e-9):.0f} texts/s")
            log.info("%d/%d %s", progress.done, progress.total, progress.detail)
            if on_progress:
                on_progress(progress)
        return out
