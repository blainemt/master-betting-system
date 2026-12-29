# Prereg addendum — Sweep 5: H3b (safe-leg variants) re-run on the expanded requote log

**Frozen:** Tuesday, December 1, 2026, ~6:05 PM PT (America/Los_Angeles). Before computing any quote ratio on the pairs below. What I have looked at so far: field inventory, tags, and a *count* of nested-leg pairs (132 raw candidate pairs, mostly Nov 29 rounds), no quote values.
**Parent hypothesis:** H3b in `prereg_2026-12-01_sweep1.md` (unchanged definition, unchanged confidence table §5). This addendum only fixes how a "base-vs-variant quote set" is identified in rows that lack an explicit `sets` block.

## Data
`research/bankroll_scaling/safe_leg_requote_log.jsonl` at 280 lines (mtime Dec 1 5:44 PM PT), read-only. Rows with explicit `sets` (rows 0–1) scored as in sweep 1 and added.

## Pairing rule (frozen)
- Both rows have numeric `quoted_mult` (best maker quote, same field both sides) and leg tickers.
- Base leg tickers are a strict subset of variant leg tickers; 1–5 added legs; |Δ ts_pt| ≤ 15 min.
- **Primary set:** every added leg has ask (`live_ask`/`ask`/`yes_ask`, first present) ≥ 0.90. **Secondary (diagnostic):** any added legs.
- One pair per variant: the base with the most legs (ties: smallest |Δts|).
- Metric per pair: `m = (quoted_V / quoted_B) / Π(1/ask_added) − 1`. m > 0 = maker paid MORE for the added chalk than its ask implies (the standing-order claim). Diagnostic: same with model/cal p.
- Also: `pct_of_posted_V − pct_of_posted_B` where present.
- CI: bootstrap over RFQ rounds (cluster = source + ts to the 15-min), 2,000 reps, seed 20261201. Split: chronological 50/50 by ts.
- Confidence per sweep-1 §5 (quote claim: CI on mean m excludes 0; high needs n ≥ 40 pairs + split agrees; medium n ≥ 20). If clusters < 15: "CI unstable".
- Net-edge statement: a positive m only means the variant's quote improves vs ask-fair; it is **not** an edge after fees unless the variant's all-in multiple × model hit chance also beats the base. Report that as a separate, model-dependent diagnostic, labeled low.

No changes after viewing ratios except as dated, labeled post-hoc addenda.
