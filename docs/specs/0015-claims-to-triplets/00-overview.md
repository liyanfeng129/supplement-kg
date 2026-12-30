# Claims → triplets: overview of specs 0018, 0015 and 0016

Three specs take the attributed claims of all three sources (DSLD, NHP, EU) to the graph's triplets. They
keep their own numbers, statuses and decision histories, so "spec 0016" or "0015 Q-A" elsewhere in the repo
still means what it meant. They run in this order:

| step | spec | what it does | status |
|---|---|---|---|
| 1 | [0018](0018-merged-claims-table.md) | puts every source's claims into one table, one row per (claim, subject) | proposed 2026-12-19, nothing built |
| 2 | [0015](0015-claim-target-ner.md) | finds the targets in each distinct text: condition, function, population, substance | accepted and built 2026-12-27 |
| 3 | [0016](0016-deduplication.md) | turns subject names and target spans into nodes, and merges claims into one edge per triplet | proposed 2026-12-10, nothing built |

## How they fit

```
DSLD claims (0009, 0014) ─┐
NHP claims (0010) ────────┼─► claims table (0018) ─► distinct texts ─► NER (0015) ─► spans
EU claims (0017) ─────────┘          │                                                 │
                                     ▼                                                 ▼
                          subject → node (0016 part 1)                   target → node (0016 part 2)
                                     └──────────────────────┬──────────────────────────┘
                                                            ▼
                                  one edge per triplet (0016 part 3) ─► write_graph (0013)
```

- 0018 fixes the shape the other two work on. It links nothing and finds no targets.
- 0015 reads each distinct text once. Its spans join back to the claims by `text_id`.
- 0016 links each distinct name once, over all sources together. The node ids join back as two columns, and
  grouping by them gives the edges.

Upstream: specs [0009, 0010 and 0014](../0009-claim-ingredient-attribution/00-overview.md) (which ingredient a
claim is about) and [0017](../0017-eu-claim-triplets.md) (EU claims). Downstream: spec
[0013](../0013-pilot-knowledge-graph.md) (the graph).

## Open across all three

- **The kind step has no spec.** Whether a risk claim is an adverse reaction or a caution decides its relation.
  Edges from DSLD and NHP risk claims cannot be built before it (0016 Q-D).
- **Functions and populations have no merge rule.** 0016 part 2 keeps them as our own terms, and says three
  wordings about cholesterol all give `fn:blood-cholesterol`. No rule produces that: on 0015's reference texts,
  233 function mentions give 198 different `fn:` ids. A trial on 2026-12-18 grouped the 198 distinct functions by
  embedding similarity: precision 0.82, recall 0.81, against Claude's unreviewed grouping. Populations came out
  worse (0.65, 0.42), because embeddings mix up ages.
  **Proposed:** functions by clustering and then a user review; populations by an age rule and a synonym list.
- **One edge per triplet, or one per source.** 0016 Q-I puts `Source` and `verdict` in the edge key, so DSLD, NHP
  and EU claims of one triplet become parallel edges. The user has not decided this yet.
- **A target needs its direction.** "Helps to control hunger" must not become "supports hunger". Found in the user's
  EU review (2026-12-21): about 160 EU triplets had it wrong. 0015 marks only the target, and 0016 part 2 says edges
  carry no direction. **Proposed:** the step that finds the target also records what the claim does to it (lowers,
  raises, maintains), and the direction is part of the edge key.
- **EU texts and the NER.** Settled 2026-12-21: 0017 only finds the claims, and 0015 reads their 1,309 texts.
- **ADR versions.** 0015 and 0016 name ADR 0002 v15 and v18, which other work has since taken. Each takes the next
  free version when it is built.
