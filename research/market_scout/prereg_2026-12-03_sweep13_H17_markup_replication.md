# Prereg — Sweep 13 / H17: out-of-sample replication of the large-parlay maker markup (LARGE_PARLAY_PRICING.md)

**Frozen:** Thursday, December 3, 2026, ~2:05 PM PT (America/Los_Angeles), before any PCT/quote statistic on the new rows was computed.
**Disclosure:** while checking field names I saw one new row's values (tag GJa, Dec 3 1:12 PM PT: posted 1,527.64x, pct_of_posted_quote 0.5455, filled 778.85x all-in). No other new-row quote value has been viewed.

## Why
LARGE_PARLAY_PRICING.md (Dec 1, data through Dec 1 5:44 PM PT, 188 broad rounds, 157 of them from one Nov 29 session) claimed POST-HOC that (i) the maker markup tracks the posted (ask-product) payout size: Spearman(posted, PCT) = −0.67; (ii) at posted ≥ 750x the quote pays a median ~0.41 of the ask-product payout after fee (hurdle ~2.44x); (iii) makers cap around 1,000–1,667x; (iv) inside payout buckets leg count is not what drives the markup. Those were mostly one session. The Dec 2–3 ladder sessions are new, independent data. Price-only test: no settlements needed.

## Data
- research/bankroll_scaling/safe_leg_requote_log.jsonl, rows with ts_pt ≥ 2026-12-01T17:45 PT (the LP cutoff). Read-only.
- Unit = one RFQ round (source + tag). posted = posted_mult from its rfq_variant / accept row. Best quote PCT = pct_of_posted_quote on accept rows; on skip rows the max `pct` in `best` for that tag. Quoted multiple = posted × PCT. Rounds with no quote are counted, not scored.
- Fee: ceil_to_cent(0.07·P·(1−P)·C) at a $1 ticket (C = 1/P contracts at quote yes price P), as in LP. net PCT = PCT × (cost before fee / all-in cost); use logged est_allin where present.

## Tests (bootstrap over rounds, 2,000 reps, seed 20261203)
- **H17a (primary):** Spearman(posted, PCT) < 0. Pass if 95% CI upper < 0.
- **H17b:** median net PCT for rounds with posted ≥ 750x < 0.70. Report median, CI, and hurdle = 1/net PCT.
- **H17c:** no round's best quote ≥ 1,700x. Report the max quoted multiple and how many rounds quoted ≥ 1,000x.
- **H17d (secondary):** Spearman(n_legs, PCT) inside posted buckets [<300, 300–1,000, ≥1,000), pooled by within-bucket ranks. Descriptive.
- Each test also reported by slate (Dec 2 PM, Dec 3).

## Confidence
high = ≥ 60 scored rounds, both slates same sign, CI excludes the null; medium = ≥ 30 rounds and CI excludes the null; else low. These are pricing facts (cost of a ticket), not a betting edge; no edge is claimed from them either way.

No changes after outcomes are viewed except as dated, post-hoc-labeled addenda.
