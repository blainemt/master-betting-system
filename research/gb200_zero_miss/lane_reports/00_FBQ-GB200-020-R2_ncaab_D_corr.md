# GB200-020-R2 — NCAAB D_correlation (Refill Pass 2)

**Report ID:** `00_FBQ-GB200-020-R2_ncaab_D_corr`  
**Lane:** GB200-020 (NCAAB only) — same-game and same-player combo correlation versus independence, and whether combo pricing treats correlated legs as independent.  
**Pass:** Refill pass 2 (new variants + red-team of earlier GB200-020-R1 candidates; no identical test repeated).  
**Date:** 2026-12-30 (PT). **Research only:** no bets, no orders, no DB edits, no recorder/live-system edits, no git commit/push.  
**Work dir:** `research/freebuff_runs/GB200-020-R2_ncaab_dcorr_work/` — script `analyze_dcorr_r2.py`, compact result `dcorr_r2_result.json`, multiple-testing ledger `dcorr_r2_ledger.jsonl`.  
**Prior report read:** `research/gb200_zero_miss/lane_reports/GB200-020-R1.md` (48 variants) and sibling R1/R2 reports (including NCAAB 019/022) to avoid repeated tests.

## Summary

- **Same-player correlation is still NOT measurable in the supplied NCAAB extracts.** All NCAAB legs are game-level markets (total / spread / alt_spread / moneyline). In `real_distinct_legs.parquet` and the new preholdout JSONL the `player` field is a leg description such as `"Full Game: Over 126.5 points scored"`, not a player name; in `kalshi_legs_85_95.csv.gz` the NCAAB `player` field is 100% null. No same-player claim is made.
- **R1's strongest same-game correlation finding now replicates across 4/4 chronological date folds inside the concentrated 2026-27 block, but has no 2026-12-28+ holdout coverage, so it is INCONCLUSIVE by the pre-specified rule** (stricter than R1's "CONFIRMED with no-holdout footnote"). Broad real-ask Kalshi 85–95c NCAAB universe (17,478 legs, 179 dates, 0 rows ≥2026-12-28):
  - Same-game **Total+Total same-side** (nested lines): both-hit **86.88%** vs product of leg asks **82.21%** = **+4.67pp** (BH q<0.001; empirical-independence product 79.25% → correlation excess **+7.62pp**, phi 0.780; **4/4 date folds**; leave-one-date-out positive in **46/46** dates, range +4.43 to +5.06pp). Over+over (+4.37pp, 4/4) and under+under (+4.96pp, 4/4) both hold. 90–95c subset **+4.13pp** (corr +6.77pp, 4/4); 85–90c subset **+8.10pp** (corr +11.09pp, 4/4). **INCONCLUSIVE (no Dec-28+ rows in extract).**
  - Same-game **Total+Total opposite-side**: both-hit **77.69%** vs 82.12% = **−4.43pp** (BH q<0.001; correlation excess vs empirical **−1.24pp**, p=0.21 — the negative price edge is mostly marginal overpricing; **4/4 folds**; leave-one-date-out negative 46/46). **INCONCLUSIVE (no holdout coverage).**
  - Line-gap split: same-side gap ≤4 +5.60pp (4/4 folds), gap >4 +3.22pp (3/4 folds → NOT CONFIRMED); opposite-side gap >4 −4.40pp (4/4); gap ≤4 has n=5 (structural near-zero).
- **New structural pair finding — ML+ML same-game redundant contracts:** in the main 2026-27 block all 197 ML+ML same-game pairs are cross-team opposite-side pairs that refer to the same outcome (e.g. team A NO = team B YES). Both-hit **90.36%** vs ask product **82.11%** = **+8.25pp** (phi 1.0, corr excess +8.71pp, 3/3 folds, BH q<0.001). Pricing these two legs independently understates the joint event by roughly 8pp; this is mechanical, not a buy signal (buying both legs costs ≈$1.90 to win $1 if both pay). No holdout rows → **INCONCLUSIVE**.
- **Same-team nested Spread+Spread same-side** also shows structural positive correlation: both-hit 86.05% vs 82.54% (**+3.51pp**, corr excess **+7.02pp**, BH q=0.0035, n=1,857), but the 4-fold red-team has one sign flip (fold edges +6.66, **−1.74**, +7.05, +3.67pp) → **NOT CONFIRMED** under the pre-specified fold rule. Same-team opposite-side −6.44pp (4/4 folds) and different-team −3.62pp (4/4 folds) are INCONCLUSIVE (no holdout).
- **Cross-market / non-nested NCAAB pairs are near independent.** Kalshi same-game Spread+Total correlation excess **+0.04pp** (n=27,361, p_emp=0.95); ML+Total **−0.11pp / +0.14pp** (p_emp 0.96/0.95); cross-game same-date baseline **+0.20pp**; same-game all pairs 90–95c corr **+1.03pp**. Their negative price-product edges (−2.2 to −3.5pp) come from marginal leg overpricing (all 85–95c legs hit 88.61% vs ask 90.53% = **−1.91pp**, 4/4 date folds; n=17,478), not from correlation.
- **Historical real-vig NCAAB (`fs_parlay_legs`, 68,286 legs, 11,511 games, 2 seasons, `book_game_contract`, fair < ask) confirms strong coherent ML+Spread correlation across 4 chronological date folds.** Same-side: both-hit 32.36% vs fair product 25.01% = **+7.36pp** (correlation excess vs empirical **+7.51pp**, phi 0.295, 4/4 folds; n=22,290). Side decomposition: **YES+YES +7.50pp**, **NO+NO +7.22pp** (both 4/4 folds); incoherent **YES+NO −6.45pp**, **NO+YES −8.27pp** (4/4 folds) — correlation follows the coherent team/outcome alignment, not merely label equality. Stronger when ML fair ≥0.70 (corr +10.43pp) than <0.70 (+6.52pp), both 4/4 folds. ML+Total (±0.19pp, p=0.42) and Spread+Total (±0.12pp, p=0.61) are near zero and fold-unstable. Cross-game same-date baseline +0.04pp vs fair. No 2026-12-28+ holdout rows in FS → **all FS positives INCONCLUSIVE**; fair product understates the coherent joint hit by +7.4pp.
- **Real Kalshi ticket rules (80–95c; discovery 680 legs / 82 tickets / 15 dates; holdout 263 legs / 12 tickets / 1 date 2026-12-29): one CONFIRMED rule, and it is an avoid / negative-edge filter, not a positive edge.**
  - **CONFIRMED:** 80–95c NCAAB **pregame** leg with **no same-game partner** — discovery n=344, hit **83.72%** vs price **89.05%** = **−5.33pp** (p=0.0230, BH q=0.0466, folds **3/3**: −6.41 / −4.91 / −4.18pp); holdout n=214, hit **89.72%** vs price **90.50%** = **−0.78pp** (same sign, p=0.75). This is a restriction of R1's near-BH candidate (R1 q=0.117 on n=358, including live legs). It passes BH and holdout-sign rules, **but** the edge attenuates ~6.8x on the single holdout slate, fails Bonferroni (p_global=1.0), and has holdout p=0.75. Treat as a replicated warning that no-partner pregame legs are weaker than price, not as a certified tradeable edge.
  - Red-team support: within-ticket paired diff for no-partner vs same-ticket partner legs **−14.32pp** (n=26 tickets, p=0.031, BH q=0.062, 3/3 folds) but no holdout paired coverage → INCONCLUSIVE; exact-matched control diff (date/mtype/side/price/ticket-size) **−4.99pp** (n=226, p=0.096, folds 2/3) → NOT CONFIRMED. Same-game-partner legs matched diff +5.64pp (n=107, p=0.14) → NOT CONFIRMED.
  - Same-game partner legs: discovery 80–95c pregame **+2.68pp** (n=130, folds 3/3), 85–95c **+2.31pp** (n=135, folds 3/3), but **holdout n=0** (max 1 NCAAB leg per ticket-game on holdout, so zero within-ticket same-game pairs) → NOT CONFIRMED, not confirmable on this holdout.
  - Real ticket same-game pairs 80–95c: positive point estimates (+1.7 to +3.4pp edge; corr excess +9 to +11pp) but discovery n=29–68, all p>0.5 and holdout n=0 → NOT CONFIRMED. DID same-game minus cross-game price-product residual (both 80–95c) = **+5.55pp** (date bootstrap p=0.11; same-game +1.71pp, cross-game −3.84pp) → NOT CONFIRMED.
  - Holdout instability red-team: cross-game within-ticket pair both 90–95c discovery **−5.87pp** (n=1,370, BH q<0.001, 3/3 folds) but holdout **+1.75pp** (n=2,536) → NOT CONFIRMED (sign reversal). The one-date holdout behaves differently from discovery at 90–95c; do not carry discovery 90–95c overpricing into holdout blindly.
  - All-NCAAB same-game cluster ≥2 legs with all legs 80–95c: discovery n=66, obs 54 vs exp 53.09 (ratio 1.017, residual **+1.38pp**, p=0.73), holdout 0 → NOT CONFIRMED (near independence).
- **New preholdout real-ticket extract (`real_legs_preholdout.jsonl`, 1,173 CBB legs, 102 tickets, 228 same-game pairs, dates 2026-12-02..12-21) is loss-conditioned (`ticket_won=False` for all rows) and used only for correlation contrasts.** Same-game pair 80–95c edge vs price −8.44pp, correlation excess **−1.97pp** (p=0.26); cross-game same-date baseline edge −6.37pp, correlation excess −0.21pp; DID same-game minus cross-game −2.07pp (p=0.69). No positive same-game correlation appears in this extract; all 9 variants NOT CONFIRMED. Marginal levels are biased downward by loss-conditioning and are not used as calibration evidence.
- **Per-leg 80–95 priority (Blaine ladder):** no new positive-edge leg rule was found. The only confirmed signal is the avoid filter above (NCAAB 80–95c pregame no-partner legs, discovery −5.33pp → holdout −0.78pp). Kalshi 85–95c legs remain overpriced on average (−1.91pp, 4/4 folds, no holdout). On the single holdout slate 90–95c legs were +1.09pp while 80–95c were −0.78pp, so the upper band was better on holdout, but this is one date and not confirmed. For combos, independent leg-price products understate the joint hit for logically linked legs (nested total/spread ladders, redundant ML winner/loser mirrors, coherent same-game ML+spread), while cross-market pairs are close to independent; do not treat same-game correlation alone as a per-leg positive edge.
- **Variant count and multiplicity:** **85 new variants** logged (83 with a formal discovery p-value): 36 Kalshi 85–95, 16 FS historical, 21 real distinct (`real`: 8 leg + 9 pair + 4 red-team/DID), 3 real ticket/cluster, 9 preholdout. **42/83 pass BH q≤0.10; 34 pass Bonferroni p≤0.10; 34 pass p≤0.05.** Verdicts: **1 CONFIRMED**, **41 NOT CONFIRMED**, **43 INCONCLUSIVE**. Cumulative with R1: **133 variants** (R1=48, R2=85).

## Data and method

- **Sport filter:** NCAAB only (`sport == "cbb"` in `real_distinct_legs.parquet` / `real_legs_preholdout.jsonl`; `sport == "NCAAB"` in `fs_parlay_legs.parquet` / `kalshi_legs_85_95.csv.gz`). No other sport was pooled into any mask, statistic or verdict.
- **Broad real-ask Kalshi 85–95c NCAAB universe:** 17,478 legs after dedupe by `kalshi_ticker`+`side`; 3,012 games; 179 dates 2025-11-03..2026-12-23; seasons 2025-26 = 2,004 legs, 2026-27 = 15,474 legs (47 dates 2026-11-01..2026-12-23). All legs already have real Kalshi ask 0.85–0.95 (not synthetic fair); `bid`, `ask`, `quote_minutes_before_start`, `stat_family`, `side`, ticker line/team parsed. **No rows on/after 2026-12-28** → no untouched holdout in this extract. Within-game pairs = 60,111 (base); folds = 4 chronological date chunks by leg count (global: 4,435/4,304/4,432/4,307 legs; main 2026-27 block: 3,655/4,048/3,949/3,822 legs).
- **FS historical NCAAB:** 68,286 legs, 11,511 games, 2 seasons (2024-25 = 34,342; 2025-26 = 33,944), 298 dates 2024-11-04..2026-04-06; `price_source=book_game_contract` for 100% (real vig; `fair < ask`; no `translated_main_fair` zero-vig rows; `alt_dist==0` only; markets total/spread/moneyline only, both sides per game). 169,227 within-game pairs; cross-game same-date sample = 29,300 pairs (100/date). Folds = 4 chronological date chunks by leg count (~17k legs each: 16,930/17,214/17,012/17,130). **No 2026-12-28+ holdout rows.**
- **Real distinct Kalshi ticket legs (`real_distinct_legs.parquet`):** NCAAB 943 legs / 94 tickets / 274 games. Discovery 680 legs / 82 tickets / 15 dates (2026-11-03..2026-12-21; folds 252/250/178 legs). Holdout (`is_holdout=1`) 263 legs / 12 tickets / 49 games / one date 2026-12-29; max NCAAB legs per ticket-game = 1 → **0 holdout same-game pairs**. Prices are real Kalshi leg asks; `prot` is False for all NCAAB legs; `live` False/True/None (None treated as pregame, consistent with R1); `model_p` null on holdout. No same-player data.
- **Preholdout JSONL (`real_legs_preholdout.jsonl`):** NCAAB 1,173 legs / 102 tickets / 230 event keys (70 legs missing `event_id` were assigned unique keys and never joined as same-game) / 10 dates 2026-12-02..2026-12-21; 10,545 within-ticket pairs, 228 same-game pairs; markets KXNCAAMBTOTAL 643, KXNCAAMBSPREAD 421, KXNCAAMBGAME 68, KXNCAAMBML 41; asks 0.51–0.99; `ticket_won=False` for all 1,173 rows (loss-conditioned extract); 74/102 tickets overlap `real_distinct_legs`. Used only for correlation contrasts; no calibration/all-hit claim.
- **Correlation and pricing metrics:** for a pair, `both-hit = P(leg1 hit and leg2 hit)`; **price product** = product of leg asks (Kalshi/real) or product of vig-free `fair` (FS); **empirical independence product** = pooled subset marginal hit rates product (Kalshi/real/preholdout) or season×market×side empirical rates product (FS). `edge vs price = both − price product`; `correlation excess = both − empirical independence product`; `phi = (both − pi·pj)/sqrt(pi(1-pi)pj(1-pj))`. **The price product is an independence-pricing benchmark, not a quoted combo ask; no taker/maker ROI or EDGE=True claim is made from product-of-asks.** For legs, edge = hit − price. All pair tests cluster by game (same-game), by date (cross-game/preholdout cross-game); leg tests cluster by game/event. No synthetic zero-vig rows were used; no maker-priced claim was made, so the maker-fill adverse-selection simulator was not triggered.
- **Holdout discipline:** rules/folds/metrics were frozen before holdout scoring; holdout was scored once at the end and reported separately. Holdout is a single slate date (2026-12-29) so date-cluster inference on holdout is degenerate and holdout p-values are not used as decision inputs.
- **Multiple testing:** BH q=0.10 and Bonferroni applied globally across the 83 new discovery p-values (2 variants had no test). Every variant tested is in `dcorr_r2_ledger.jsonl`.
- **Verdict rule (pre-specified):** CONFIRMED requires discovery n≥30 + BH q≤0.10 + chronological folds same sign (≥2 valid folds, all same sign) + holdout n≥20 with same sign; NOT CONFIRMED if BH fails, folds fail, or holdout sign reverses (with n≥20); INCONCLUSIVE if discovery n<30, holdout n<20, extract has no 2026-12-28+ holdout rows (Kalshi/FS/preholdout), or the variant is a descriptive ticket/DID/red-team contrast.

## Candidate tables

Legend: `hit` = leg hit rate (leg rows) or both-hit rate (pair rows); `price` = mean leg price/ask (leg rows), product of leg prices (pair rows), or fair product for FS pair rows. `Edge` = hit − price; `Corr` = both-hit − empirical independence product; all in percentage points. Fold = same-sign valid folds / valid folds (Kalshi/FS 4 chronological date chunks; real 3 chronological date chunks). BH q is global across the 85 new variants. Holdout 0/– = no holdout rows/pairs in that extract.

### A. Broad real-ask Kalshi 85–95c NCAAB — new leg variants (6)

| Sport | Rule (variant id) | Disc n | Disc hit | Disc price | Edge pp | Folds | Hold n | Hold hit | Hold price | Hold edge pp | BH q | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NCAAB | all 85–95c legs (4-fold replication) (`r2_k_leg_all_85_95_fold4`) | 17,478 | 0.8861 | 0.9053 | −1.91 | 4/4 | 0 | – | – | – | <0.001 | INCONCLUSIVE (no holdout coverage) |
| NCAAB | leg has same-game same-market partner (`r2_k_leg_has_same_market_partner`) | 16,893 | 0.8875 | 0.9057 | −1.82 | 4/4 | 0 | – | – | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | leg has same-game different-market partner (`r2_k_leg_has_diff_market_partner`) | 15,633 | 0.8861 | 0.9061 | −2.00 | 4/4 | 0 | – | – | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | leg has NO same-game partner (`r2_k_leg_no_same_game_partner`) | 292 | 0.8527 | 0.8883 | −3.55 | 1/1 | 0 | – | – | – | 0.162 | NOT CONFIRMED (BH/folds) |
| NCAAB | leg has any same-game partner (`r2_k_leg_has_any_same_game_partner`) | 17,186 | 0.8867 | 0.9056 | −1.89 | 4/4 | 0 | – | – | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | leg has ≥2 same-game partners (`r2_k_leg_ge2_same_game_partners`) | 15,632 | 0.8863 | 0.9061 | −1.98 | 4/4 | 0 | – | – | – | <0.001 | INCONCLUSIVE (no holdout) |

### B. Broad real-ask Kalshi 85–95c NCAAB — new pair / red-team variants (30)

Rows marked `main4` use the 4 date-fold chunks inside the 2026-11-01..2026-12-23 block only; all other pair rows also use the main block unless noted `alldates`. `Corr` is vs pooled empirical marginals; `p_emp` shown where correlation excess is the key test.

| Sport | Rule (variant id) | Disc n | Disc hit | Disc price | Edge pp | Corr pp | phi | Folds | Hold n | Hold hit/price/edge | BH q | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| NCAAB | RED-TEAM Total+Total same-side (`r2_k_pair_total_total_same_side_main4`) | 9,457 | 0.8688 | 0.8221 | +4.67 | +7.62 (p_emp<0.001) | 0.780 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout; LOO 46/46 positive) |
| NCAAB | RED-TEAM Total+Total opposite-side (`r2_k_pair_total_total_opp_side_main4`) | 12,533 | 0.7769 | 0.8212 | −4.43 | −1.24 (p_emp=0.21) | −0.125 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout; LOO 46/46 negative) |
| NCAAB | Total+Total same-side over+over (`r2_k_pair_total_total_same_side_over_over`) | 4,639 | 0.8694 | 0.8257 | +4.37 | +7.35 | 0.784 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | Total+Total same-side under+under (`r2_k_pair_total_total_same_side_under_under`) | 4,818 | 0.8682 | 0.8186 | +4.96 | +7.98 | 0.817 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | Total+Total same-side line gap ≤4 (`r2_k_pair_total_total_same_side_gap_le4`) | 5,782 | 0.8803 | 0.8244 | +5.60 | +8.24 | 0.864 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | Total+Total same-side line gap >4 (`r2_k_pair_total_total_same_side_gap_gt4`) | 3,675 | 0.8506 | 0.8184 | +3.22 | +6.66 | 0.657 | 3/4 | 0 | – | <0.001 | NOT CONFIRMED (folds 3/4) |
| NCAAB | Total+Total opposite-side line gap ≤4 (`r2_k_pair_total_total_opp_side_gap_le4`) | 5 | 0.0000 | 0.8032 | −80.32 | −24.00 | −1.0 | 0/0 | 0 | – | – | INCONCLUSIVE (n<30; near same-line exclusive) |
| NCAAB | Total+Total opposite-side line gap >4 (`r2_k_pair_total_total_opp_side_gap_gt4`) | 12,528 | 0.7772 | 0.8212 | −4.40 | −1.24 | −0.125 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | Total+Total same-side all dates 4 folds (`r2_k_pair_total_total_same_side_alldates_fold4`) | 9,457 | 0.8688 | 0.8221 | +4.67 | +7.62 | 0.780 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | Total+Total opposite-side all dates 4 folds (`r2_k_pair_total_total_opp_side_alldates_fold4`) | 12,533 | 0.7769 | 0.8212 | −4.43 | −1.24 | −0.125 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | Spread+Spread same-team same-side nested (`r2_k_pair_spread_spread_same_team_same_side`) | 1,857 | 0.8605 | 0.8254 | +3.51 | +7.02 | 0.715 | 3/4 | 0 | – | 0.0035 | NOT CONFIRMED (folds 3/4) |
| NCAAB | Spread+Spread same-team opposite-side (`r2_k_pair_spread_spread_same_team_opp_side`) | 1,228 | 0.7606 | 0.8249 | −6.44 | −1.00 | −0.094 | 4/4 | 0 | – | 0.0045 | INCONCLUSIVE (no holdout) |
| NCAAB | Spread+Spread different-team pair (`r2_k_pair_spread_spread_diff_team`) | 2,585 | 0.7834 | 0.8195 | −3.62 | −0.96 | −0.099 | 4/4 | 0 | – | 0.0138 | INCONCLUSIVE (no holdout) |
| NCAAB | Spread+Total same-game pair all (`r2_k_pair_spread_total_all`) | 27,361 | 0.7867 | 0.8217 | −3.50 | +0.04 | 0.004 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout; near independent) |
| NCAAB | Spread+Total same-side (`r2_k_pair_spread_total_same_side`) | 13,829 | 0.7895 | 0.8207 | −3.12 | −0.02 | −0.002 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | Spread+Total opposite-side (`r2_k_pair_spread_total_opp_side`) | 13,532 | 0.7838 | 0.8226 | −3.88 | +0.10 | 0.010 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | ML+Spread same-side (`r2_k_pair_ml_spread_same_side`) | 574 | 0.8293 | 0.8200 | +0.92 | +3.86 (p_emp=0.08) | 0.398 | 2/4 | 0 | – | 0.771 | NOT CONFIRMED (folds/BH) |
| NCAAB | ML+Spread opposite-side (`r2_k_pair_ml_spread_opp_side`) | 751 | 0.8269 | 0.8193 | +0.77 | +3.10 (p_emp=0.13) | 0.322 | 2/4 | 0 | – | 0.775 | NOT CONFIRMED (folds/BH) |
| NCAAB | ML+Total same-side (`r2_k_pair_ml_total_same_side`) | 1,307 | 0.7934 | 0.8196 | −2.62 | −0.11 | −0.011 | 2/4 | 0 | – | 0.347 | NOT CONFIRMED (BH/folds) |
| NCAAB | ML+Total opposite-side (`r2_k_pair_ml_total_opp_side`) | 1,312 | 0.7980 | 0.8198 | −2.17 | +0.14 | 0.015 | 3/4 | 0 | – | 0.446 | NOT CONFIRMED (BH/folds) |
| NCAAB | ML+ML same-game pair all (`r2_k_pair_ml_ml_same_game`) | 197 | 0.9036 | 0.8211 | +8.25 | +8.71 | 1.000 | 3/3 | 0 | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | ML+ML redundant same-outcome pair (`r2_k_pair_ml_ml_redundant_same_outcome`) | 197 | 0.9036 | 0.8211 | +8.25 | +8.71 | 1.000 | 3/3 | 0 | – | <0.001 | INCONCLUSIVE (no holdout; mechanical) |
| NCAAB | same-game all pairs 90–95c (`r2_k_pair_all_90_95`) | 22,554 | 0.8354 | 0.8601 | −2.48 | +1.03 | 0.124 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | same-game all pairs 90–95c same-side (`r2_k_pair_all_90_95_same_side`) | 10,645 | 0.8543 | 0.8604 | −0.61 | +2.40 | 0.296 | 3/4 | 0 | – | 0.506 | NOT CONFIRMED (BH/folds) |
| NCAAB | same-game all pairs 90–95c opposite-side (`r2_k_pair_all_90_95_opp_side`) | 11,909 | 0.8185 | 0.8599 | −4.14 | −0.19 | −0.022 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | Total+Total same-side both 90–95c (`r2_k_pair_total_total_same_side_90_95`) | 3,382 | 0.8995 | 0.8582 | +4.13 | +6.77 | 0.843 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | Total+Total same-side both 85–90c (`r2_k_pair_total_total_same_side_85_90`) | 638 | 0.8433 | 0.7622 | +8.10 | +11.09 | 0.898 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | same-game pairs both quotes ≤60 min (`r2_k_pair_same_game_both_quotes_le60`) | 52,217 | 0.8004 | 0.8203 | −1.98 | +1.23 | 0.123 | 4/4 | 0 | – | 0.0054 | INCONCLUSIVE (no holdout) |
| NCAAB | same-game pairs both quotes >60 min (`r2_k_pair_same_game_both_quotes_gt60`) | 2,355 | 0.8055 | 0.8271 | −2.16 | +1.45 | 0.148 | 3/4 | 0 | – | 0.503 | NOT CONFIRMED (BH/folds) |
| NCAAB | cross-game same-date pair baseline, main block (`r2_k_pair_cross_game_same_date_baseline`) | 5,520 | 0.7866 | 0.8217 | −3.52 | +0.20 | 0.020 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout; baseline) |

### C. Historical real-vig NCAAB `fs_parlay_legs` — new orientation/fold/cross-baseline variants (16)

Price = product of vig-free `fair` (book game contract, real vig). `Corr` = both-hit − empirical independence product (season×market×side marginals). No 2026-12-28+ holdout rows. Folds = 4 chronological date chunks (~17k legs each).

| Sport | Rule (variant id) | Disc n | Disc hit | Disc price | Edge pp | Corr pp | phi | Folds | Hold n | Hold hit/price/edge | BH q | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| NCAAB | RED-TEAM ML+Spread same-side, 4 date folds (`r2_fs_ml_spread_same_side_fold4`) | 22,290 | 0.3236 | 0.2501 | +7.36 | +7.51 | 0.295 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | RED-TEAM ML+Spread opposite-side (`r2_fs_ml_spread_opp_side_fold4`) | 22,290 | 0.1764 | 0.2499 | −7.36 | −7.51 | −0.263 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | ML+Spread side YES+YES (`r2_fs_ml_spread_side_YY`) | 11,145 | 0.4264 | 0.3514 | +7.50 | +7.48 | 0.332 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | ML+Spread side YES+NO (`r2_fs_ml_spread_side_YN`) | 11,145 | 0.2862 | 0.3507 | −6.45 | −7.50 | −0.332 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | ML+Spread side NO+YES (`r2_fs_ml_spread_side_NY`) | 11,145 | 0.0665 | 0.1492 | −8.27 | −7.52 | −0.332 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | ML+Spread side NO+NO (`r2_fs_ml_spread_side_NN`) | 11,145 | 0.2209 | 0.1487 | +7.22 | +7.53 | 0.332 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | ML+Spread same-side, ML fair ≥0.70 (`r2_fs_ml_spread_same_side_mlfair_ge70`) | 5,624 | 0.4543 | 0.4153 | +3.90 | +10.43 | 0.209 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | ML+Spread same-side, ML fair <0.70 (`r2_fs_ml_spread_same_side_mlfair_lt70`) | 16,666 | 0.2796 | 0.1943 | +8.53 | +6.52 | 0.360 | 4/4 | 0 | – | <0.001 | INCONCLUSIVE (no holdout) |
| NCAAB | ML+Total same-side (`r2_fs_ml_total_same_side_fold4`) | 22,326 | 0.2482 | 0.2501 | −0.19 | −0.27 | −0.007 | 3/4 | 0 | – | 0.548 | NOT CONFIRMED (folds/BH) |
| NCAAB | ML+Total opposite-side (`r2_fs_ml_total_opp_side_fold4`) | 22,326 | 0.2518 | 0.2499 | +0.19 | +0.27 | 0.056 | 3/4 | 0 | – | 0.548 | NOT CONFIRMED (folds/BH) |
| NCAAB | ML+Total side YES+YES (`r2_fs_ml_total_side_YY`) | 11,163 | 0.3556 | 0.3513 | +0.43 | −0.36 | −0.010 | 3/4 | 0 | – | 0.465 | NOT CONFIRMED (BH/folds) |
| NCAAB | ML+Total side NO+NO (`r2_fs_ml_total_side_NN`) | 11,163 | 0.1407 | 0.1489 | −0.81 | −0.17 | −0.010 | 3/4 | 0 | – | 0.023 | NOT CONFIRMED (folds 3/4) |
| NCAAB | Spread+Total same-side (`r2_fs_spread_total_same_side_fold4`) | 22,926 | 0.2488 | 0.2500 | −0.12 | −0.12 | −0.005 | 2/4 | 0 | – | 0.700 | NOT CONFIRMED (BH/folds) |
| NCAAB | Spread+Total opposite-side (`r2_fs_spread_total_opp_side_fold4`) | 22,926 | 0.2512 | 0.2500 | +0.12 | +0.12 | 0.005 | 2/4 | 0 | – | 0.700 | NOT CONFIRMED (BH/folds) |
| NCAAB | cross-game same-date ML+Spread same-side baseline (sampled) (`r2_fs_cross_game_ml_spread_same_side`) | 3,250 | 0.2499 | 0.2506 | −0.08 | +0.07 | 0.021 | 2/4 | 0 | – | 0.938 | NOT CONFIRMED (baseline/BH) |
| NCAAB | cross-game same-date all-pairs baseline (sampled) (`r2_fs_cross_game_all_pairs`) | 29,300 | 0.2506 | 0.2502 | +0.04 | +0.04 | 0.002 | 3/4 | 0 | – | 0.895 | NOT CONFIRMED (baseline/BH) |

### D. Real Kalshi NCAAB ticket legs — new correlation-structure leg rules (8)

Discovery = 680 legs / 82 tickets / 15 dates; holdout = 263 legs / 12 tickets / one date 2026-12-29. Prices = real Kalshi leg asks. Folds = 3 chronological discovery date chunks (252/250/178 legs).

| Sport | Rule (variant id) | Disc n | Disc hit | Disc price | Edge pp | Folds | Hold n | Hold hit | Hold price | Hold edge pp | BH q | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NCAAB | 85–95c leg with NO same-game partner (`r2_real_leg_85_95_no_partner`) | 305 | 0.8689 | 0.9033 | −3.45 | 3/3 | 194 | 0.9124 | 0.9137 | −0.13 | 0.224 | NOT CONFIRMED (BH) |
| NCAAB | 85–95c no-partner leg, pregame only (`r2_real_leg_85_95_no_partner_pregame`) | 291 | 0.8625 | 0.9034 | −4.09 | 3/3 | 194 | 0.9124 | 0.9137 | −0.13 | 0.160 | NOT CONFIRMED (BH) |
| NCAAB | 90–95c no-partner leg (`r2_real_leg_90_95_no_partner`) | 180 | 0.8944 | 0.9232 | −2.88 | 3/3 | 172 | 0.9302 | 0.9194 | +1.09 | 0.395 | NOT CONFIRMED (BH; holdout sign flip) |
| NCAAB | **80–95c no-partner leg, pregame only (`r2_real_leg_80_95_no_partner_pregame`)** | **344** | **0.8372** | **0.8905** | **−5.33** | **3/3** | **214** | **0.8972** | **0.9050** | **−0.78** | **0.0466** | **CONFIRMED (negative-edge / AVOID)** |
| NCAAB | 80–95c same-game-partner leg, pregame only (`r2_real_leg_80_95_samegame_partner_pregame`) | 130 | 0.9231 | 0.8962 | +2.68 | 3/3 | 0 | – | – | – | 0.392 | NOT CONFIRMED (holdout n=0) |
| NCAAB | 80–95c leg in ticket with exactly 1 NCAAB leg (`r2_real_leg_80_95_ticket_single_cbb`) | 7 | 1.0000 | 0.9043 | +9.57 | 0/0 | 0 | – | – | – | <0.001 | INCONCLUSIVE (n<30) |
| NCAAB | 80–95c leg in ticket with ≥2 NCAAB legs (`r2_real_leg_80_95_ticket_multi_cbb`) | 500 | 0.8640 | 0.8920 | −2.80 | 3/3 | 214 | 0.8972 | 0.9050 | −0.78 | 0.242 | NOT CONFIRMED (BH) |
| NCAAB | 85–95c same-game-partner leg (`r2_real_leg_85_95_samegame_partner`) | 135 | 0.9259 | 0.9028 | +2.31 | 3/3 | 0 | – | – | – | 0.441 | NOT CONFIRMED (holdout n=0) |

### E. Real Kalshi NCAAB ticket pairs — new band/side/price-gap slices (9)

Holdout has 0 within-ticket same-game pairs (max 1 NCAAB leg per ticket-game), so every same-game pair rule has holdout n=0.

| Sport | Rule (variant id) | Disc n | Disc hit | Disc price | Edge pp | Corr pp | phi | Folds | Hold n | Hold hit/price/edge | BH q | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| NCAAB | same-game diff-mkt pair both 85–95c (`r2_real_pair_same_game_85_95`) | 59 | 0.8475 | 0.8169 | +3.06 | +10.83 | −0.052 | 2/3 | 0 | – | 0.647 | NOT CONFIRMED (BH/folds) |
| NCAAB | same-game pair both 80–95c same-side (`r2_real_pair_same_game_80_95_same_side`) | 39 | 0.8462 | 0.8120 | +3.41 | +9.91 | −0.062 | 2/3 | 0 | – | 0.675 | NOT CONFIRMED (BH/folds) |
| NCAAB | same-game pair both 80–95c opposite-side (`r2_real_pair_same_game_80_95_opp_side`) | 29 | 0.7931 | 0.7989 | −0.58 | +9.04 | 0.000 | 1/1 | 0 | – | 0.939 | INCONCLUSIVE (n<30) |
| NCAAB | same-game pair both 80–95c both side yes (`r2_real_pair_same_game_80_95_both_yes`) | 15 | 0.8667 | 0.8096 | +5.71 | +16.69 | 0.000 | 1/1 | 0 | – | 0.669 | INCONCLUSIVE (n<30) |
| NCAAB | same-game pair both 80–95c both side no (`r2_real_pair_same_game_80_95_both_no`) | 24 | 0.8333 | 0.8136 | +1.98 | +5.68 | −0.079 | 1/1 | 0 | – | 0.845 | INCONCLUSIVE (n<30) |
| NCAAB | same-game Total+Spread pair both 80–95c (`r2_real_pair_same_game_total_spread_80_95`) | 3 | 0.6667 | 0.7328 | −6.61 | +8.76 | 0.000 | 0/0 | 0 | – | 0.883 | INCONCLUSIVE (n<30) |
| NCAAB | same-game alt_spread+total pair both 80–95c (`r2_real_pair_same_game_altspread_total_80_95`) | 51 | 0.8431 | 0.8118 | +3.13 | +11.71 | −0.056 | 2/3 | 0 | – | 0.661 | NOT CONFIRMED (BH/folds) |
| NCAAB | cross-game within-ticket pair both 90–95c (`r2_real_pair_cross_game_90_95`) | 1,370 | 0.8007 | 0.8595 | −5.87 | +7.35 | −0.009 | 3/3 | 2,536 | 0.8675 / 0.8500 / +1.75 | <0.001 | NOT CONFIRMED (holdout sign flip) |
| NCAAB | same-game pair both 80–95c price gap ≤3c (`r2_real_pair_same_game_80_95_price_gap_le3`) | 35 | 0.8000 | 0.8149 | −1.49 | +6.29 | −0.078 | 1/2 | 0 | – | 0.871 | NOT CONFIRMED (BH/folds) |

### F. Real Kalshi NCAAB ticket/cluster all-hit checks (3; descriptive)

Hit/price shown as observed winners / expected winners and ratio; residual = observed − expected (ratio − 1 in fraction terms where ratio shown is observed/expected) in pp against product of leg asks.

| Sport | Rule (variant id) | Disc n | Disc obs/exp (ratio) | Disc resid pp | Folds | Hold n | Hold obs/exp (ratio) | Hold resid pp | BH q | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NCAAB | all-NCAAB ticket ≥2 legs, all legs 85–95c (`r2_real_ticket_allcbb_ge2_85_95`) | 4 | 3 / 2.653 (1.131) | +8.67 | 0/0 | 1 | 0 / 0.033 (0.000) | −3.27 | 0.775 | INCONCLUSIVE (n small) |
| NCAAB | all-NCAAB ticket ≥2 legs, ticket size 2–4 (`r2_real_ticket_allcbb_ge2_size_2_4`) | 3 | 2 / 2.318 (0.863) | −10.61 | 0/0 | 0 | – | – | – | INCONCLUSIVE (n small) |
| NCAAB | same-game NCAAB cluster ≥2 legs, all legs 80–95c (`r2_real_cluster_samegame_ge2_80_95`) | 66 | 54 / 53.088 (1.017) | +1.38 | 0/0 | 0 | – | – | 0.783 | NOT CONFIRMED (BH; near independent) |

### G. Real Kalshi NCAAB red-team contrasts (4)

For red-team rows, "edge" is the paired/matched difference in hit−price residual vs controls (80–95c band), or the DID of price-product residuals. No holdout paired coverage exists (holdout has no same-game pairs or partner legs).

| Sport | Rule (variant id) | Disc n | Disc effect pp | Folds | BH q | Hold n | Hold effect | Verdict |
|---|---|---:|---:|---:|---:|---:|---|---|
| NCAAB | no-partner: within-ticket paired diff vs partner legs (`r2_rt_no_partner_within_ticket`) | 26 tickets | −14.32 | 3/3 | 0.062 | 0 | – | INCONCLUSIVE (BH pass; no holdout paired coverage) |
| NCAAB | no-partner: exact-matched control diff (`r2_rt_no_partner_matched`) | 226 legs | −4.99 | 2/3 | 0.178 | 0 | – | NOT CONFIRMED (BH/folds) |
| NCAAB | same-game-partner: exact-matched control diff (`r2_rt_samegame_partner_matched`) | 107 legs | +5.64 | 3/3 | 0.242 | 0 | – | NOT CONFIRMED (BH) |
| NCAAB | DID same-game minus cross-game price-product residual, both 80–95c (`r2_real_did_same_game_vs_cross_game_80_95`) | 3,455 pairs (68 same-game / 3,387 cross-game) | +5.55 (same-game +1.71, cross-game −3.84) | 0/0 | 0.198 | 0 | – | NOT CONFIRMED (date-bootstrap p=0.11) |

### H. New preholdout real-ticket extract (`real_legs_preholdout.jsonl`) — descriptive correlation contrasts (9)

All rows are pre-holdout (max date 2026-12-21) and loss-conditioned (`ticket_won=False` for all 1173 legs); marginal levels are biased and not used for calibration. Price = product of real leg asks. Holdout = none in this extract.

| Sport | Rule (variant id) | Disc n | Disc hit | Disc price | Edge pp | Corr pp | phi | Folds | Hold n | Hold hit/price/edge | BH q | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| NCAAB | preholdout same-game pair all prices (`r2_pre_same_game_all`) | 228 | 0.7061 | 0.7678 | −6.16 | −2.15 | −0.172 | 3/4 | 0 | – | 0.458 | NOT CONFIRMED (descriptive; loss-conditioned) |
| NCAAB | preholdout same-game pair both 80–95c (`r2_pre_same_game_80_95`) | 167 | 0.7186 | 0.8029 | −8.44 | −1.97 | −0.163 | 3/4 | 0 | – | 0.394 | NOT CONFIRMED (descriptive) |
| NCAAB | preholdout same-game pair both 85–95c (`r2_pre_same_game_85_95`) | 136 | 0.7574 | 0.8191 | −6.18 | −1.44 | −0.137 | 2/3 | 0 | – | 0.585 | NOT CONFIRMED (descriptive) |
| NCAAB | preholdout same-game diff-market pair all (`r2_pre_same_game_diff_market_all`) | 228 | 0.7061 | 0.7678 | −6.16 | −2.15 | −0.172 | 3/4 | 0 | – | 0.458 | NOT CONFIRMED (descriptive) |
| NCAAB | preholdout same-game diff-market pair same-side (`r2_pre_same_game_diff_market_same_side`) | 124 | 0.7016 | 0.7831 | −8.15 | −2.22 | −0.175 | 2/3 | 0 | – | 0.524 | NOT CONFIRMED (descriptive) |
| NCAAB | preholdout same-game diff-market pair opposite-side (`r2_pre_same_game_diff_market_opp_side`) | 104 | 0.7115 | 0.7495 | −3.80 | −2.00 | −0.165 | 2/3 | 0 | – | 0.681 | NOT CONFIRMED (descriptive) |
| NCAAB | preholdout same-game diff-market pair both 80–95c (`r2_pre_same_game_diff_market_80_95`) | 167 | 0.7186 | 0.8029 | −8.44 | −1.97 | −0.163 | 3/4 | 0 | – | 0.394 | NOT CONFIRMED (descriptive) |
| NCAAB | preholdout cross-game within-ticket pair both 80–95c baseline (`r2_pre_cross_game_80_95_baseline`) | 7,877 | 0.7422 | 0.8059 | −6.37 | −0.21 | −0.018 | 3/4 | 0 | – | 0.0128 | NOT CONFIRMED (descriptive) |
| NCAAB | preholdout DID same-game minus cross-game residual, both 80–95c (`r2_pre_did_same_game_vs_cross_game_80_95`) | 8,044 pairs (167 same-game / 7,877 cross-game) | edge diff −2.07 | — | −2.07 | – | – | 0/0 | 0 | – | 0.775 | NOT CONFIRMED (descriptive) |

## Red-team diagnostics

- **Kalshi Total+Total same-side (main 2026-27, n=9,457, 47 dates):** full edge +4.67pp; leave-one-date-out min **+4.43pp**, max **+5.06pp**, positive in **46/46** dates with n≥20; 4 main-block fold edges **+1.88 / +5.19 / +6.62 / +4.41pp** (4/4). Robust within this block, but no 2026-12-28+ holdout rows exist, so it remains **INCONCLUSIVE** under the holdout rule.
- **Kalshi Total+Total opposite-side (main, n=12,533):** full edge −4.43pp; leave-one-date-out min −4.72pp, max −3.78pp, negative in **46/46** dates; fold edges **−9.25 / −2.46 / −3.08 / −3.67pp** (4/4); correlation excess vs empirical only −1.24pp (p=0.21), so the price edge is mostly marginal overpricing.
- **Kalshi Spread+Spread same-team same-side (main, n=1,857):** leave-one-date-out positive in 33/33 dates (range +3.22 to +3.97pp) but 4-fold edges **+6.66 / −1.74 / +7.05 / +3.67pp** → 3/4 folds, which fails the pre-specified fold rule → **NOT CONFIRMED** despite BH q=0.0035.
- **Kalshi all-leg overpricing:** −1.91pp (n=17,478), 4/4 date folds; fold edges can be read from ledger. No holdout in extract → INCONCLUSIVE per rule (R1 labeled this CONFIRMED with footnote; R2 uses the stricter R2 NBA/NHL rule that requires a Dec-28+ holdout).
- **FS ML+Spread coherent-side decomposition:** same-side n=22,290: both-hit 0.32364, fair product 0.25007, empirical product 0.24857 → correlation excess vs empirical +7.51pp, marginal gap emp−fair −0.15pp, net edge vs fair +7.36pp, phi 0.295. Opposite-side mirror: both-hit 0.17636, corr −7.51pp, net −7.36pp. Coherent YY/NN are positive ~+7.2 to +7.5pp, incoherent YN/NY negative −6.4 to −8.3pp, all 4/4 folds. ML+Total opposite-side: both-hit 0.25181 vs fair 0.24992, corr +0.27pp, phi 0.056 (near zero). Cross-game same-date baseline edge −0.08pp (ML+Spread same-side sample) / +0.04pp (all pairs sample), confirming the correlation is same-game only.
- **Real no-partner red-team:** discovery raw rule −5.33pp (n=344, folds −6.41/−4.91/−4.18pp, 3/3, BH q=0.0466); within-ticket paired diff vs partner legs −14.32pp (26 tickets, p=0.031, q=0.062, 3/3); matched control diff −4.99pp (n=226, p=0.096, folds 2/3); same-game-partner matched diff +5.64pp (n=107, p=0.14, 3/3). Holdout raw no-partner pregame 80–95c = −0.78pp (n=214, same sign, p=0.75). The negative direction is consistent across raw, within-ticket and matched controls in discovery, but the holdout magnitude is small and paired holdout coverage is zero.
- **Real same-game pair decomposition (R1's both-80–95 rule context):** R2 same-game diff-mkt 80–95c edge vs price ranges +1.7 to +3.4pp with corr excess +9 to +11pp, but n=29–68, p>0.5, folds 1/2–2/3, holdout n=0. Cross-game 90–95c pair baseline flips from −5.87pp discovery (n=1,370, q<0.001, 3/3) to +1.75pp holdout (n=2,536) — discovery and the one holdout slate disagree at 90–95c.
- **Preholdout extract:** same-game vs cross-game DID −2.07pp (p=0.69); both groups strongly negative vs price because the extract is loss-conditioned (all tickets lost). No correlation edge.

## Interpretation and limits

1. **Correlation answer:** Same-game correlation in NCAAB is concentrated in **logically linked legs**: same-market nested ladders on the same side (Total+Total same-side +7.62pp correlation excess; Spread+Spread same-team same-side +7.02pp in Kalshi; FS coherent ML+Spread same-side +7.51pp vs empirical), and redundant ML winner/loser mirrors (+8.71pp, phi 1.0). Cross-market and non-linked pairs are near independent (Spread+Total +0.04pp, ML+Total ±0.1pp, cross-game baseline +0.2pp). Same-game different-player correlation cannot be tested because no NCAAB player props exist in any extract; the R2 preholdout extract confirms the `player` field holds leg descriptions, not player names.
2. **Pricing answer:** The extracts contain per-leg asks, not a quoted combo ask; we tested the product-of-leg-prices independence benchmark. For logically linked legs, product pricing visibly understates joint hit (Kalshi Total+Total same-side +4.67pp net, +7.62pp correlation lift; ML+ML same-outcome +8.25pp; FS ML+Spread coherent +7.36pp). For cross-market pairs the product benchmark matches realized joint hit within ~0.1–0.3pp, and the negative pair price edge (−2 to −3.5pp) is dominated by marginal leg overpricing (Kalshi 85–95c legs −1.91pp, 4/4 folds), not correlation. No taker/maker ROI is claimed from product-of-asks; buying both legs separately costs the sum of asks, not the product, and for redundant same-outcome ML legs costs ≈$1.90 to win $1.
3. **Holdout limits:** Real distinct-leg holdout is **one slate date (2026-12-29, 263 legs / 12 tickets)** with **zero within-ticket same-game pairs** (max one NCAAB leg per game per ticket). Same-game pair rules therefore cannot be confirmed on this holdout. Kalshi 85–95 and FS extracts contain **no rows on/after 2026-12-28**. The single CONFIRMED rule has holdout n=214 but its edge attenuates from −5.33pp to −0.78pp and holdout p=0.75; treat it as a replicated negative-edge warning, not a certified edge.
4. **No synthetic-ask / no maker claims:** FS NCAAB is 100% `book_game_contract` real-vig (`fair < ask`, `alt_dist=0`); no `translated_main_fair` zero-vig rows were used and no ROI/EDGE=True claim is made from synthetic asks. Kalshi and real distinct legs use real asks. No maker-priced claim was made, so the maker-fill adverse-selection simulator was not required. No `real_kalshi_combos.jsonl` single-date claims; no sports pooling.
5. **Preholdout extract caution:** `real_legs_preholdout.jsonl` has `ticket_won=False` for all rows (loss-conditioned), so leg hit levels are biased downward and all-hit ticket checks are invalid from it; only within-extract correlation contrasts were used and all are NOT CONFIRMED.
6. **Data hygiene:** Only derived parquet/csv/jsonl extracts under `research/gb200_zero_miss/inputs/` were read; no databases opened, no UTC timestamp slicing (used supplied `placed_date`/`date`/ET `slate_date` fields), no recorders/live scripts/ports touched, no bets/trading APIs, no git commit/push. No raw prediction dumps were created; work dir retains only the script, compact JSON result, JSONL ledger and run log.

## Variant count and multiple testing

- **85 new variants logged** (`dcorr_r2_ledger.jsonl`): Kalshi 36 (6 leg + 30 pair), FS historical 16, real distinct 21 (8 leg + 9 pair + 4 red-team/DID), real ticket/cluster 3, preholdout 9. **83 have a formal discovery p-value**; 2 (n=0/n<30) do not.
- **BH q≤0.10 passes: 42/83**; **Bonferroni p≤0.10: 34**; **p≤0.05: 34**.
- **Verdicts: 1 CONFIRMED, 41 NOT CONFIRMED, 43 INCONCLUSIVE.** The one CONFIRMED is the negative-edge/avoid rule `r2_real_leg_80_95_no_partner_pregame`.
- **Cumulative lane ledger with R1 (48 variants): 133 variants.** No R1 test was repeated identically; R2 adds 4-fold red-team folds, leave-one-date-out diagnostics, ML+ML structural split, side-combination decomposition, line-gap/quote splits, cross-game baselines, paired/matched red-team controls, same-game vs cross-game DID, ticket-all-band checks, and the new preholdout JSONL correlation contrasts.
