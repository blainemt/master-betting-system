# GB200-006 (OpenCode recheck) — NBA sub-market inefficiency: independent verification

**Lane:** 00_FBQ-GB200-006 · NBA only · Research only — no bets, no DB writes, no git operations.
**Status of original:** `GB200-006.md` in this directory (untracked, created by a prior same-lane run tonight) already contains a complete 114-variant analysis. Per the no-overwrite guardrail I did **not** modify it; this file is an independent re-derivation and verification addendum. All headline numbers below were recomputed fresh from the read-only extracts by `research/freebuff_runs/00_FBQ-GB200-006_recheck/recheck.py`.

## Summary

- **Variant count (cumulative, verified):** 114 formal tests = 106 candidate filters + 8 contrasts (Round 1: 53 = 50 filters + 3 contrasts; Round 2 adds 61 = 56 filters + 5 contrasts). Round-2 ledger (`gb200_006_round2_variant_ledger.csv`, 114 rows) is a superset of Round-1 (all 53 ids present; 61 new).
- **Result unchanged: 0 CONFIRMED, 0 INCONCLUSIVE, all 106 filters NOT CONFIRMED.** Recomputed BH (q=0.10) over all 114 `p_cons` values reproduces stored `bh_q` to max |diff| = 2.2e-16; the only BH pass and only Bonferroni (0.05/114) pass is `U1-18 Ask 0.93–0.95` (p_cons=0.0004, q=0.046), and its holdout direction reverses (+1.25pp, n=61) → NOT CONFIRMED.
- **Universes recomputed exactly:** U1 (Kalshi 85–95c pregame, NBA) n=13,615, 55 dates, 393 games, hit 0.8918 vs ask 0.9035 (−1.17pp). U2 discovery (real ticket legs, 0.80–0.95, pre-holdout) n=4,367, 37 dates, 263 games, hit 0.8853 vs price 0.8876 (−0.23pp). Holdout (placed ≥2026-12-28) n=250, 2 dates, 10 games, hit 0.9200 vs price 0.9046 (+1.54pp). Holdout integrity: `is_holdout==1` ⇔ `placed_date>=2026-12-28` with 0 mismatches.
- **Guardrail (CoS-064) re-verified:** in `fs_parlay_legs.parquet` NBA 0.80–0.95 band, `translated_main_fair` n=224,180 with fair==ask on 100% of rows (zero-vig synthetic — no edge/ROI claim made from them); real-vig `consensus_main` n=206 only, all `tpm`/`NO` — too sparse for sub-market testing. No maker ROI claimed (FBQ-400 sim not applicable; no shadow quotes used). No box-score UTC slicing used in this lane.
- **Minor ledger cosmetic issue (does not affect any verdict):** in the cumulative Round-2 ledger, 5 of 8 contrast rows carry verdict `NOT CONFIRMED` instead of `N/A (contrast)` (crosstab: filters 106/106 NOT CONFIRMED; contrasts 5 NOT CONFIRMED + 3 N/A). Filter verdict counts in the original report are correct.
- **Rechecker note:** my first wide/tight recomputation initially disagreed (n=2,891/504 vs report's 3,380/5,417) due to binary-float boundary error in `ask-bid` (e.g. 0.95−0.94=0.010000000000000009 > 0.01). After rounding the spread to 4 decimals both cells reproduce the report exactly (wide ≥3c: n=3,380, −1.80pp; tight ≤1c: n=5,417, −1.60pp → wide-minus-tight ≈ −0.2pp, no incremental illiquidity penalty).

## Candidate filters — independently recomputed key cells (NBA)

| Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---|---|---|---|
| NBA | `U1-18 Ask 0.93–0.95` (only BH+Bonf pass) | 4268 / 0.921 / 0.940 (−1.93pp) | 4/4 neg | 61 / 0.951 / 0.938 (+1.25pp, reversed) | NOT CONFIRMED |
| NBA | `Spread (alternate spreads, game_team)` | 3340 / 0.882 / 0.908 (−2.60pp) | 3/4 neg | 46 / 0.891 / 0.897 (−0.61pp; ticket-leg proxy) | NOT CONFIRMED |
| NBA | `Total early >120m` | 628 / 0.868 / 0.911 (−4.34pp) | 4/4 neg | proxy n≈1–12 (tiny) | NOT CONFIRMED |
| NBA | `R2-18 Total early >120m & OVER` | 324 / 0.836 / 0.914 (−7.80pp) | 3/4 neg (fold ns 239/10/52/23 — 2 folds tiny) | 12 / 0.917 / 0.891 (+2.58pp, reversed) | NOT CONFIRMED |
| NBA | `Total late ≤30m` | 1113 / 0.910 / 0.905 (+0.48pp) | 2/3 pos | 6 / 0.833 / 0.908 (tiny) | NOT CONFIRMED |
| NBA | `Wide quote ≥3c` | 3380 / 0.887 / 0.905 (−1.80pp) | 4/4 neg | n/a (no bid/ask on holdout) | NOT CONFIRMED |
| NBA | `Tight quote ≤1c` | 5417 / 0.885 / 0.901 (−1.60pp) | 4/4 neg | n/a | NOT CONFIRMED |
| NBA | `R2-33 3PM YES (over)` | 415 / 0.920 / 0.892 (+2.86pp) | 3/3 pos | 27 / 0.926 / 0.910 (+1.56pp, same sign, fails BH q=0.431) | NOT CONFIRMED |
| NBA | `prop_pts` (ticket legs) | 848 / 0.864 / 0.887 (−2.25pp) | 3/4 neg | 26 / 0.962 / 0.899 (+6.23pp, reversed) | NOT CONFIRMED |
| NBA | `prop_ast` (ticket legs) | 627 / 0.869 / 0.891 (−2.22pp) | 3/4 neg | 22 / 0.864 / 0.920 (−5.68pp, same sign, tiny) | NOT CONFIRMED |
| NBA | `prot=True` (ticket legs) | 838 / 0.856 / 0.892 (−3.60pp) | 3/3 neg (discovery only 8 dates late-Dec) | 146 / 0.932 / 0.909 (+2.29pp, reversed) | NOT CONFIRMED |

Full 106-filter table with all cells, cluster p-values, and BH q-values is in the original `GB200-006.md` (verified above); it is not duplicated here.

## Bottom line for the 4:30 AM ladder

No NBA sub-market filter (obscure prop, wide spread, low-liquidity/wide quote, early line, price band, PROT/live) is confirmed after BH q=0.10 + fold stability + holdout replication. The strongest discovery-only cautions — deep/favorite alternate spreads (−2.6 to −2.9pp) and early OVER totals (−7.8pp, but tiny folds) — reverse or shrink on the small 2-date holdout and must not be hard-coded as prunes. Holdout legs at 0.80–0.95 actually beat price (+1.54pp, n=250), so over-filtering on unconfirmed discovery patterns is the larger risk.

**Variant count: 114 formal tests (106 filters + 8 contrasts). CONFIRMED = 0, INCONCLUSIVE = 0, NOT CONFIRMED = 106.**

Artifacts: `research/freebuff_runs/00_FBQ-GB200-006_recheck/recheck.py`, `recheck_stdout.txt`; original analysis in `research/freebuff_runs/00_FBQ-GB200-006_work/` (`analyze_gb200_006.py`, `analyze_gb200_006_round2.py`, both ledgers).
