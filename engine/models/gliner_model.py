"""A GLiNER span model on the GPU: texts and label names in, scored spans out (spec 0015).

**One model per process.** It holds the GPU, so `GlinerModel()` always returns the same object. Asking for another
checkpoint closes the loaded one; the next `ready()` loads the new one.

**GPU-only.** `ready()` refuses a machine without a usable card or without `min_vram_mib` free, rather than running
on the CPU, which is far slower and gives no error.

**Nothing is cut.** GLiNER drops the end of a text beyond its limits with only a warning. `predict` refuses such a
text instead, so a missing span always means that the model did not find one.

It knows no target types and no claims: what a label means is the caller's business. Settings come from
`configs/gliner.toml` `[model]`; an explicit argument wins.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, NamedTuple, Sequence

from engine import config
from engine.models.base_model import ModelUnavailable

# Used where `configs/gliner.toml` says nothing. No checkpoint: a path has no sane fallback, so `ready()` refuses.
_FALLBACKS: dict[str, Any] = {"checkpoint": "", "batch": 32, "min_vram_mib": 6000}


class RawSpan(NamedTuple):
    """One span as the model gives it: the label's wording, character offsets into the text, and a score 0-1."""

    label: str
    start: int
    end: int
    score: float


class GlinerModel:
    """The one GLiNER model of this process."""

    checkpoint: str
    batch: int
    min_vram_mib: int
    _net: Any  # the loaded GLiNER; None until ready()

    _instance: GlinerModel | None = None
    _instance_lock = threading.RLock()

    def __new__(
        cls, checkpoint: str | None = None, batch: int | None = None, min_vram_mib: int | None = None
    ) -> GlinerModel:
        """Return the one GlinerModel, building it on the first call. A setting left as None keeps its value."""
        passed = {"checkpoint": checkpoint, "batch": batch, "min_vram_mib": min_vram_mib}
        asked = {k: v for k, v in passed.items() if v is not None}
        with cls._instance_lock:
            model = cls._instance
            if model is None:
                model = super().__new__(cls)
                section = config.read_toml(config.GLINER_CONFIG_PATH).get("model")
                section = section if isinstance(section, dict) else {}
                for key, fallback in _FALLBACKS.items():
                    setattr(model, key, section.get(key, fallback))
                model._net = None
                cls._instance = model
            if asked.get("checkpoint", model.checkpoint) != model.checkpoint:
                model.close()
            for key, value in asked.items():
                setattr(model, key, value)
            return model

    def ready(self) -> None:
        """Load the checkpoint onto the GPU. Idempotent."""
        with self._instance_lock:
            if self._net is not None:
                return
            path = config.REPO_ROOT / self.checkpoint   # an absolute checkpoint stays as it is
            if not self.checkpoint or not Path(path).is_dir():
                raise ModelUnavailable(f"no GLiNER checkpoint at {str(path)!r}; set [model].checkpoint in configs/gliner.toml")

            # Imported here: torch and gliner take seconds, and importing this module must stay free.
            import torch
            from gliner import GLiNER

            if not torch.cuda.is_available():
                raise ModelUnavailable("Refusing to run: no CUDA GPU. This model is GPU-only by design.")
            free = torch.cuda.mem_get_info()[0] // 2**20
            if free < self.min_vram_mib:
                raise ModelUnavailable(
                    f"Refusing to run: {free} MiB free on the GPU, {self.min_vram_mib} needed. See `nvidia-smi` for what holds it."
                )
            self._net = GLiNER.from_pretrained(str(path), load_tokenizer=True, map_location="cuda")

    def predict(self, texts: Sequence[str], labels: Sequence[str], threshold: float) -> list[list[RawSpan]]:
        """Per text, in input order, the non-overlapping spans scored `threshold` or more, by position."""
        self.ready()
        processor = self._net.data_processor
        for text in texts:
            words = [w[0] for w in processor.words_splitter(text)]
            if len(words) > self._net.config.max_len:
                raise ValueError(f"text of {len(words)} words is over the model's {self._net.config.max_len}: {text[:80]!r}")
        out = self._net.inference(list(texts), list(labels), threshold=threshold, batch_size=self.batch)
        return [
            sorted((RawSpan(e["label"], e["start"], e["end"], float(e["score"])) for e in spans), key=lambda s: s.start)
            for spans in out
        ]

    def close(self) -> None:
        """Drop the model and give its GPU memory back. Idempotent."""
        with self._instance_lock:
            if self._net is None:
                return
            self._net = None
            import torch

            torch.cuda.empty_cache()
