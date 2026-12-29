# Rules for correcting the claim target labels

- **Status:** agreed with the user 2026-12-27 and applied (`docs/ner-3000-round3.py`, `round3/corrections.tsv`).
- **Source:** the user's 28 verdicts and notes in `data/ner_review/reviews.json`, spec 0015's span rules, a keyword
  search over all 4,008 labelled texts (3,108 training, 300 validation, 600 test), and Claude's rereading of the 600
  test texts.
- **Changed:** 112 texts (68 training, 6 validation, 38 test). The old label files are untouched.

| # | rule | example | why | texts changed |
|---|---|---|---|---:|
| 1 | Mark the condition only, without "symptoms of" | "symptoms of menopause": "menopause" | user decision: one target, not two | 6 |
| 2 | Traditional medicine: do not mark an internal organ that is tonified, nourished, harmonised and so on. Still mark ordinary conditions, and tendons, bones and nerves | "tonify the lungs, used for frequent colds": only "frequent colds" | user decision | 17 |
| 3 | Split a list into separate targets | "growth and development": "growth", "development" | user verdict (test:066), spec rule 1 | 5 |
| 4 | Keep it whole when a part means nothing alone | "high or low blood pressure", "difficulty in swallowing or breathing", "absorption of calcium and phosphorus" | agreed | 6 |
| 5 | Do not mark an abbreviation or foreign name that only repeats the name before it | "pre menstrual syndrome p m s": only "pre menstrual syndrome" | user verdict (test:084) | 26 |
| 6 | In a purpose claim, do not mark something it says does not happen | "non flushing source of niacin": nothing | agreed | 9 |
| 7 | Do not mark a diet as a population | "following a low protein diet": nothing | agreed; most labels already left it out | 4 |
| 8 | Keep words for how strong, how often or how brief | "occasional discomfort", "transient hypothyroidism" | agreed; the usual choice already | 20 |
| 9 | Detoxification, antioxidant action and "seasonal challenges" are optional: they count neither way in the score | "phase detoxification" | user notes (test:005, test:006) | – |
| 10 | Do not mark "intensity" | "blistering intensity": nothing | user verdict (test:071) | 5 |

Also changed: 5 texts by a user verdict on that text alone, 8 where the same wording had two labels ("products
containing diuretics": "diuretics"; "development and maintenance of bones": "bones"), and 4 with a target Claude had
missed. A text can fall under two rules.

In the test score, seven texts have a second answer that also counts as right (`round3/alternatives.tsv`): six the
user judged that way or that follow from a verdict (test:001, 002, 010, 091, 111, 145), and test:060, where the user preferred "make
healthy new cells" but spec rule 4 drops such verbs. Five texts the user was unsure about are left out
(`round3/excluded.txt`: test:059, 110, 147, 154, 180).
