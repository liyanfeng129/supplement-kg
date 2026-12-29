"""Finding the condition, function, population or substance each claim is about (spec 0015)."""

from engine.services.claim_targets.schema import TargetMention, TargetText, TargetType
from engine.services.claim_targets.targets import apply_target_rules, find_targets

__all__ = ["TargetMention", "TargetText", "TargetType", "apply_target_rules", "find_targets"]
