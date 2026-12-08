"""The attribution check's prompt for the local model (spec 0014): `prompt.md`, its rules in `checks.py`.

One case per prompt, answered with one closed line. The rules text is the judge's rulebook
(`attribution_check_judge/rulebook.md`) with a one-line answer format, so the local model and the
judge decide by the same rules. The answer is one line; `MAX_TOKENS` keeps a runaway short.
"""

STOP = ("<|im_end|>",)

# "about: ingredient" is 4 tokens; the rest is room for a stray space or prefix.
MAX_TOKENS = 16
