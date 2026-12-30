"""The attribution check's prompt (spec 0014): is a label spec 0009 leaves `open = "label"` its one ingredient's product?

`prompt.md` is that question, answered with one closed
line. It is the text measured in spec 0014's round 2 (sha acfe5e6b2115f26a); round 1's two-question
prompt is in git at f3edd2a. `MAX_TOKENS` keeps a runaway short.
"""

STOP = ("<|im_end|>",)

# "answer: unsure" is 4 tokens; the rest is room for a stray space or prefix.
MAX_TOKENS = 16
