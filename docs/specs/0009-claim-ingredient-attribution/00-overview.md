# Claim → ingredient attribution: overview of specs 0009, 0010, 0014 and 0019

Specs 0009, 0010 and 0014 build one service, `engine/services/ingredient_attribution/`: which ingredient a
purpose or risk claim is about, attributed only where the source itself says so. They keep their
own numbers, statuses and decision histories, so "spec 0010" or "0014 Q-B" elsewhere in the repo
still means what it meant.

| spec | what it decides | entry point | status |
|---|---|---|---|
| [0009](0009-claim-ingredient-attribution.md) | DSLD label claims → ingredient rows, by rule: `single_ingredient`, `named_in_claim`, else `product_level`; marks what it leaves `open` | `attribute` | accepted 2026-12-08, built |
| [0014](0014-attribution-model-check.md) | a model (Qwen) answers 0009's `open = "label"` cases: is the product this ingredient? | `run_check` | accepted 2026-12-08, built (round 2); the claim question was tried and not applied |
| [0010](0010-nhp-claim-ingredient-attribution.md) | iDISK NHP licence Purpose/Risk sentences → DSIs, with 0009's bases and opening run, after a screen | `attribute_nhp` | built 2026-12-09; Q20 built 2026-12-12; Q21 (name confirmation and 0014's check for NHP) tried and withdrawn 2026-12-12 (Q22) |
| [0019](0019-nhp-claim-cleaning.md) | NHP claims are cut and screened by a service of their own before 0010 links them, with rules for what was found wrong in 2026-12-19's reading; the user's decision rules and Qwen drop the non-claims they miss | `clean_nhp`, `apply_model_screen` | built 2026-12-27 |

## How they fit

```
DSLD run claims ──attribute (0009)──▶ ClaimAttribution ──run_check (0014)──▶ + decided_by
iDISK NHP licence ──clean_nhp, apply_model_screen (0019)──▶ NhpClaim ──attribute_nhp (0010)──▶ NhpClaimAttribution
```

- 0009 sets the vocabulary the other two reuse: the three bases in their order, the opening run of
  actives in a purpose claim, and the `open` / `candidates` marks.
- 0014 changes nothing in 0009's rules; it reads `open = "label"` and adds answers it measured
  over its bar.
- 0010 is 0009 applied to a different source: NHP products link to medicinal ingredients only.
  One such link makes a product single-ingredient, so it needs neither 0009's name confirmation nor
  0014's question (Q22).

## Open across 0009, 0010 and 0014

- **Saving.** Where attributions are stored is left to whoever reads them back (0009 Q-C,
  0010 Q-F, 0014 Q-A).
- **The `"claim"` candidates.** A model may decide them later, applied only above the 98% bar
  (0009 Q-F, 0010 Q-G); 0014 tried this for DSLD and no model passed.

Results for DSLD and NHP: [report 2026-12-19](../../reports/2026-12-19-ingredient-attribution.md).
Downstream: spec [0016](../0015-claims-to-triplets/0016-deduplication.md), part 1, turns an attributed ingredient into a graph
node (an iDISK DSI or a new one).
