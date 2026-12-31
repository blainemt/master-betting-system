# GB200-004 R2 — NBA D_correlation (refill pass 2)

**Lane:** GB200-004 (NBA only) — same-game and same-player combo correlation versus independence, and whether combo pricing treats correlated legs as independent.
**Pass:** Refill pass 2 (new variants and red-team of earlier GB200-004 candidates; no identical test repeated).
**Date:** 2026-12-30 (PT). **Research only:** no bets, no orders, no database access/writes, no live-system edits, no git commit/push.
**Compute:** Agent37 Tier 2 sandbox (8 GB), script `research/freebuff_runs/gb200_004_r2_work/analyze_d_corr_r2.py`; compact result `research/freebuff_runs/gb200_004_r2_work/d_corr_r2_result.json`; ledger `research/freebuff_runs/gb200_004_r2_work/d_corr_r2_ledger.jsonl` / `.csv`.
**Prior NBA report read:** `research/gb200_zero_miss/lane_reports/GB200-004.md` and its `d_corr_result.json`/`d_corr_ledger.jsonl`. Earlier non-NBA D_correlation reports (`GB200-028` NFL, `GB200-020-R1` NCAAB, `GB200-036` NCAAF) were read for method and to avoid repeated tests.

## Summary

- **No new NBA rule is CONFIRMED on the untouched holdout.** **140 variants** were tested; **28 pass BH q=0.10** and **16 pass Bonferroni p≤0.10** (16 at p≤0.05). Verdicts: **0 CONFIRMED / 114 NOT CONFIRMED / 26 INCONCLUSIVE** (all holdout-coverage observations are on a small 2-date holdout).
- **Red-team of the two prior discovery BH-passing leg rules does not confirm them.**
  - Prior `no-same-game-partner` (discovery +3.02pp, n=344, BH pass, 3/3 folds): discovery edge is not driven by one date (32/32 leave-one-date-out estimates positive, range +2.63 to +3.52pp) and survives some controls (within-ticket paired diff **+5.13pp**, n=99 tickets, p=0.023; exact-matched diff **+7.10pp**, n=210, p=0.007), but fold replication is only 2/3 and the holdout flips sign (within-ticket **-2.54pp**, n=15; matched **-6.06pp**, n=17). Restricted variant `no-partner excluding LIVE/PROT` passes BH (+5.48pp discovery) and flips to −0.93pp on holdout (n=27). **NOT CONFIRMED.**
  - Prior `PROT` (discovery −3.60pp, n=838, BH pass, 3/3 folds): discovery edge is not driven by one date (8/8 leave-one-date-out estimates negative, range −5.02 to −3.23pp). Within-ticket paired diff **-7.62pp** (n=55 tickets, p=0.033, BH fail q=0.146) and exact-matched diff **-2.16pp** (n=86, p=0.521); holdout raw flips sign (+2.29pp in the prior report, n=146), and the small within-ticket holdout subset is −8.52pp (n=16). **NOT CONFIRMED.**
  - Prior real same-player band pair rule (discovery n=391): decomposition on the same rows gives both-hit **0.7647**, mean leg-price product **0.8005**, pooled empirical independence product **0.7338** → correlation lift **+3.09pp** (p=0.408) and marginal calibration gap **-6.66pp** (empirical independence product − price product; p=0.000), net price edge **-3.58pp** (p=0.254). Holdout (n=20) shows +9.89pp price edge but flips context (2 dates) → **INCONCLUSIVE / NOT CONFIRMED.**
- **New NBA real-ask universe (`kalshi_legs_85_95`, NBA only, 13,615 legs, 55 dates, 2026-10-21..2026-12-26, no holdout):** per-leg 85–95c asks are **overpriced** on average: all legs hit **0.8918** vs ask **0.9035** = **-1.17pp** (p=0.0161, BH pass, 3/3 folds); 90–95c sub-band **-1.48pp** (BH pass, 3/3 folds); Spread legs **-2.60pp** (BH, 3/3); player YES 3PM is the one BH-positive positive-edge leg **+2.86pp** (p=0.0080) but only 2/2 date folds and no holdout → **NOT CONFIRMED**. BH-passing Kalshi legs/pairs with 3/3 folds are **INCONCLUSIVE (no Dec-28+ holdout coverage in the extract)**; Kalshi legs that fail fold coverage are **NOT CONFIRMED**.
- **Strong positive correlation is structural, not cross-market.** In the same 85–95c Kalshi universe:
  - Same-game **total+total same-side** pairs (nested lines): both-hit **0.8837** vs ask product **0.8241** and empirical independence **0.8140** → price edge **+5.96pp**, correlation excess **+6.96pp** (phi≈0.7893, p=7.7e-12, BH+Bonferroni, 3/3 folds). In the priority 90–95c subset: **+6.18pp** correlation excess (n=3,585, 3/3 folds). Same-team **spread+spread** pairs: **+8.15pp** (n=5,768, BH+Bonferroni, 3/3).
  - Same-player **different-stat same-side** pairs: **+1.28pp** correlation excess (n=5,721, p=0.107, only 2/2 folds, BH fail) — much smaller than the nested-line structural effect.
  - **Different-player same-game prop pairs are near independent:** teammates same-stat **+0.02pp** (n=18,609, p=0.97); opponents same-stat **-0.09pp** (n=21,751, p=0.89); cross-game baseline **-0.02pp** (p=0.96). Spread+total **-0.26pp** (p=0.85); player+game-line **-0.01pp** (p=0.99).
  - Because total+total same-side pairs show a +5.96pp price edge vs the product-of-asks combo price while both-hit is 0.8837, **pricing combo legs as independent leg-price products understates their joint hit**, even though the marginal legs are themselves overpriced. No combo sell/taker ROI claim is made from synthetic-ask rows; Kalshi asks here are real.
- **Historical 3-season `fs_parlay_legs` method check and new orientation tests (real-vig `consensus_main` for main lines; `translated_main_fair` alt lines used for OUTCOMES ONLY — synthetic asks, no ROI/EDGE claim):**
  - Structural negative control on main lines: same-player same-market YES+NO pairs hit both **0.0000** vs empirical independence **0.2494** → **-24.94pp** (n=73,943, p≈0, 3/3 seasons, BH+Bonferroni). Confirms the empirical-independence method.
  - Main lines same-player diff-market: same-side **+3.99pp** (n=210,610, 3/3 seasons, BH+Bonferroni) and mixed-side **-3.99pp** (symmetric, all sides included). Same-game diff-player pairs: same-side **-0.12pp**, mixed-side **+0.12pp** (n=4,018,132; tiny magnitude, statistically significant only because of millions of pairs) — practically independent.
  - Alt lines (synthetic ask, outcome-only): same-player same-market same-side nested pairs **+7.72pp** (n=1,470,446, 3/3); in 80–95 band **+7.93pp** (n=141,340, 3/3); same-market opposite-side **-2.33pp**; same-player diff-market same-side **+1.36pp**; mixed-side **-1.01pp**. Band same-game diff-player all pairs **+0.10pp** (n=18,673,090, p=0.56) — **NOT CONFIRMED** (BH fail), consistent with near-independence.
  - Historical/FS variants have **no 2026-12-28+ holdout**; BH+folds findings are marked **INCONCLUSIVE (no holdout coverage)**, not confirmed.
- **Real Kalshi ticket rules (80–95c band, discovery 4,367 legs / holdout 250 legs, 2 holdout dates):** no new leg, pair, or ticket rule is CONFIRMED. Discovery BH-passing rules fail fold stability or flip sign on holdout: prop points −2.25pp → holdout +6.23pp (n=26, 2/3 folds); PROT-not-LIVE −3.53pp → +2.29pp; no-partner excluding LIVE/PROT +5.48pp → −0.93pp (n=27). All-NBA same-game clusters are near independence: **629** discovery clusters, hit **0.6025** vs price product **0.5937** (edge **+0.89pp**, p=0.66, 2/3; holdout clusters n=11 edge +19.07pp). Ticket-level marginal decomposition is reported in the result JSON.
- **Holdout caution:** 307 NBA holdout legs total (250 in 80–95c band) on only 2 dates (2026-12-28, 2026-12-29) and 11 holdout all-NBA tickets (5 with ≥2 legs); most new rules have holdout n<20 or fold instability. Do not treat a holdout sign flip at n≈20–50 as a proven reversal; the correct verdict is NOT CONFIRMED / INCONCLUSIVE.

## Data and method

- **Sport:** NBA only (`sport == "nba"` in `real_distinct_legs`; `sport == "NBA"` in `fs_parlay_legs` / `kalshi_legs_85_95`). No sport pooling.
- **Real distinct legs:** `real_distinct_legs.parquet` NBA = 5,782 legs in 374 tickets; discovery 5,475 legs / 38 dates (2026-10-21..2026-12-27); holdout 307 legs / ['2026-12-28', '2026-12-29'] dates, 250 in 80–95c band; 92,062 within-ticket NBA pairs (4,281 holdout). Prices are real Kalshi leg asks for the bought side (side YES or NO).
- **Historical legs:** `fs_parlay_legs.parquet` NBA = 147,886 main-line rows (`alt_dist==0`, `price_source==consensus_main`, both sides; real-vig; 1,297 games, 615 players, 3 seasons, hit mean 0.5000), plus 631,421 alt-line rows (`translated_main_fair`, synthetic/zero-vig asks; outcomes only, no ROI/EDGE claim). 80–95 band alt rows = 224,180 (all line levels in band; marginals recomputed within the band subset after filtering).
- **Kalshi 85–95:** `kalshi_legs_85_95.csv.gz` NBA = 13,615 legs, 393 games, 55 dates (2026-10-21..2026-12-26), real bid/ask; 363,847 within-game pairs; 0 rows on/after 2026-12-28 (no holdout).
- **Holdout:** placed/dated on or after 2026-12-28 (`is_holdout=1` in real extract); never used to choose/tune variants. New variants were pre-specified and evaluated once; holdout reported separately.
- **Clustering:** cluster-robust one-sample tests by `placed_date` (real), `date` (Kalshi), `gid` (FS). Holdout has 2 date clusters, so holdout p-values are not decision inputs.
- **Folds:** 3 chronological discovery date folds by leg count (real, Kalshi); 3 seasons (FS). Fold stability = same-sign folds / non-empty folds; verdict requires 3/3.
- **Correlation metric:** for pairs, `corr excess = P(both hit) − P(hit i)·P(hit j)` where marginal hit probabilities are pooled empirical rates in the subset (real/Kalshi) or season×market×side×alt_dist empirical rates (FS); `phi` also reported. Price-product edge = P(both hit) − mean product of leg asks (independence-priced combo benchmark); both are reported separately. For real ticket/cluster rows, observed all-hit is compared with product of leg asks (primary pricing residual) and with product of discovery-fitted marginal q (marginal diagnostic); `edge` shown is all-hit minus price product.
- **Multiple testing:** every variant tested in this pass is in the ledger (`d_corr_r2_ledger.jsonl` / `.csv`), **140 variants total**; BH q=0.10 and Bonferroni (0.10/140, 0.05/140) applied across all 140 discovery p-values.
- **Verdict rule (pre-specified):** CONFIRMED = BH pass + 3/3 same-sign folds + holdout n≥20 + same-sign holdout; NOT CONFIRMED = BH fail, folds incomplete/fail, or holdout sign flip; INCONCLUSIVE = small discovery n, holdout n<20, or no holdout coverage in extract (FS/Kalshi). Pair fold/sign primary metric = correlation excess; leg/ticket primary = hit−price edge; red-team paired variants = paired edge difference.

## Candidate tables

Legend: hit/price are rates; for pair rows, hit = both-hit rate and price = mean product of the two leg asks; **Corr excess** is vs empirical independence. Edge is in percentage points. `BH q` is BH-adjusted discovery p. Holdout 0 means n/a / no holdout rows.

### A. Real Kalshi tickets — new leg rules (32 variants)

| Sport | Rule (variant id) | Discovery n | Discovery hit | Discovery price | Discovery edge (pp) | Fold stability | Holdout n | Holdout hit | Holdout price | Holdout edge (pp) | BH q | Verdict |
|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---|
| NBA | 80-95c NBA leg, 3-pointers prop (`r2_band_prop_3pt`) | 860 | 0.9000 | 0.8907 | +0.93 | 2/3 | 32 | 0.9062 | 0.9094 | -0.31 | 0.728 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c NBA leg, rebounds prop (`r2_band_prop_reb`) | 1,226 | 0.8989 | 0.8928 | +0.60 | 2/3 | 58 | 0.9655 | 0.9112 | +5.43 | 0.866 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c NBA leg, points prop (`r2_band_prop_pts`) | 848 | 0.8644 | 0.8868 | -2.25 | 2/3 | 26 | 0.9615 | 0.8992 | +6.23 | 0.097 | NOT CONFIRMED (fails fold replication) |
| NBA | 80-95c NBA leg, assists prop (`r2_band_prop_ast`) | 627 | 0.8692 | 0.8914 | -2.22 | 2/3 | 22 | 0.8636 | 0.9205 | -5.68 | 0.431 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c NBA leg, PRA combo prop (`r2_band_prop_pra`) | 94 | 0.8191 | 0.8547 | -3.55 | 1/3 | 7 | 0.8571 | 0.8786 | -2.14 | 0.866 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c NBA leg, other player prop (`r2_band_prop_other`) | 128 | 0.9141 | 0.9085 | +0.55 | 2/3 | 1 | 1.0000 | 0.9200 | +8.00 | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c NBA leg, team total (`r2_band_team_total`) | 168 | 0.9107 | 0.8798 | +3.09 | 2/3 | 41 | 0.9024 | 0.8980 | +0.44 | 0.595 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c NBA leg, game total (`r2_band_game_total`) | 198 | 0.8990 | 0.8697 | +2.92 | 3/3 | 15 | 0.9333 | 0.9127 | +2.07 | 0.641 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c NBA leg, spread (`r2_band_spread`) | 204 | 0.8578 | 0.8641 | -0.62 | 1/3 | 46 | 0.8913 | 0.8974 | -0.61 | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c NBA leg, side YES (over/yes) (`r2_band_side_yes`) | 2,257 | 0.8768 | 0.8854 | -0.86 | 2/3 | 171 | 0.9298 | 0.9060 | +2.38 | 0.671 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c NBA leg, side NO (under/no) (`r2_band_side_no`) | 2,110 | 0.8943 | 0.8899 | +0.44 | 2/3 | 79 | 0.8987 | 0.9014 | -0.27 | 0.866 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c NBA player prop, side YES (`r2_band_prop_side_yes`) | 1,985 | 0.8730 | 0.8870 | -1.39 | 2/3 | 136 | 0.9338 | 0.9088 | +2.51 | 0.341 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c NBA player prop, side NO (`r2_band_prop_side_no`) | 1,798 | 0.8982 | 0.8941 | +0.42 | 2/3 | 10 | 0.9000 | 0.9060 | -0.60 | 0.884 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c NBA leg, any player prop (`r2_band_player_prop`) | 3,783 | 0.8850 | 0.8903 | -0.53 | 2/3 | 146 | 0.9315 | 0.9086 | +2.29 | 0.641 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c NBA leg, any game line (`r2_band_game_line`) | 584 | 0.8870 | 0.8698 | +1.72 | 3/3 | 104 | 0.9038 | 0.8989 | +0.49 | 0.702 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c NBA leg, full-game period (`r2_band_period_full`) | 4,319 | 0.8854 | 0.8875 | -0.21 | 2/3 | 238 | 0.9244 | 0.9041 | +2.03 | 0.967 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c NBA leg, partial period (`r2_band_period_part`) | 48 | 0.8750 | 0.8935 | -1.85 | 1/2 | 12 | 0.8333 | 0.9142 | -8.08 | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c NBA leg, PROT and pregame (`r2_band_prot_not_live`) | 774 | 0.8566 | 0.8919 | -3.53 | 3/3 | 146 | 0.9315 | 0.9086 | +2.29 | 0.050 | NOT CONFIRMED (holdout sign flip) |
| NBA | 80-95c NBA leg, LIVE and non-PROT (`r2_band_live_not_prot`) | 320 | 0.8625 | 0.8897 | -2.72 | 3/3 | 16 | 0.8750 | 0.9013 | -2.63 | 0.422 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c NBA leg, neither PROT nor LIVE (`r2_band_neither_prot_live`) | 3,209 | 0.8953 | 0.8863 | +0.90 | 3/3 | 88 | 0.9091 | 0.8985 | +1.06 | 0.336 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c NBA leg, lead_h >= 3h (`r2_band_lead_h_ge3`) | 1,632 | 0.8787 | 0.8823 | -0.37 | 2/3 | 178 | 0.9326 | 0.9047 | +2.79 | 0.967 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c NBA leg, lead_h < 3h (`r2_band_lead_h_lt3`) | 2,712 | 0.8901 | 0.8908 | -0.07 | 1/3 | 72 | 0.8889 | 0.9043 | -1.54 | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c leg, exactly 1 same-game partner (`r2_band_same_game_partner_1`) | 476 | 0.9034 | 0.8885 | +1.49 | 3/3 | 26 | 0.9615 | 0.8900 | +7.15 | 0.491 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c leg, 2+ same-game partners (`r2_band_same_game_partner_2plus`) | 3,547 | 0.8805 | 0.8882 | -0.78 | 2/3 | 175 | 0.9257 | 0.9099 | +1.58 | 0.403 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c prop leg with NO same-game partner (`r2_band_no_partner_prop_only`) | 241 | 0.9129 | 0.8849 | +2.80 | 2/3 | 19 | 0.8947 | 0.8842 | +1.05 | 0.403 | NOT CONFIRMED (BH fail) |
| NBA | 85-95c leg with NO same-game partner (`r2_band_no_partner_85_95`) | 262 | 0.9198 | 0.8990 | +2.08 | 2/3 | 45 | 0.8667 | 0.8996 | -3.29 | 0.403 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c no-partner leg, excluding LIVE and PROT (`r2_band_no_partner_excl_live_prot`) | 229 | 0.9258 | 0.8710 | +5.48 | 3/3 | 27 | 0.8889 | 0.8981 | -0.93 | 0.014 | NOT CONFIRMED (holdout sign flip) |
| NBA | 80-95c no-partner leg that is LIVE (`r2_band_no_partner_live`) | 25 | 0.8800 | 0.8868 | -0.68 | 1/3 | 3 | 0.6667 | 0.9067 | -24.00 | 1.000 | INCONCLUSIVE (small discovery n) |
| NBA | 80-95c no-partner leg that is PROT (`r2_band_no_partner_prot`) | 92 | 0.8804 | 0.9002 | -1.98 | 1/2 | 19 | 0.8947 | 0.8842 | +1.05 | 0.866 | NOT CONFIRMED (BH fail) |
| NBA | 80-95c PROT leg that is also LIVE (`r2_band_prot_and_live`) | 64 | 0.8438 | 0.8877 | -4.39 | 1/1 | 0 / n/a | n/a | n/a | n/a | 0.527 | NOT CONFIRMED (BH fail) |
| NBA | 85-95c PROT leg (`r2_band_prot_85_95`) | 710 | 0.8732 | 0.9038 | -3.06 | 2/3 | 141 | 0.9291 | 0.9115 | +1.76 | 0.061 | NOT CONFIRMED (fails fold replication) |
| NBA | 80-85c PROT leg (`r2_band_prot_80_85`) | 128 | 0.7578 | 0.8236 | -6.58 | 3/3 | 5 | 1.0000 | 0.8260 | +17.40 | 0.102 | NOT CONFIRMED (BH fail) |

### B. Real Kalshi tickets — new pair rules (18 variants; correlation primary)

| Sport | Rule (variant id) | Discovery n | Discovery hit | Discovery price | Discovery edge (pp) | Corr excess (pp) | Fold stability | Holdout n | Holdout hit | Holdout price | Holdout edge (pp) | BH q | Verdict |
|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---|
| NBA | Same-game diff-player, both 80-95c, mixed sides (`r2_pair_same_game_diff_player_band_mixed_side`) | 2,949 | 0.7870 | 0.7946 | -0.76 | +0.15 | 2/3 | 76 | 0.7500 | 0.8165 | -6.65 | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Same-game diff-player, both 80-95c, same side (`r2_pair_same_game_diff_player_band_same_side`) | 7,003 | 0.7768 | 0.7922 | -1.53 | +0.22 | 2/3 | 407 | 0.9066 | 0.8496 | +5.70 | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Same-game diff-player same-market, both 80-95c, same side (`r2_pair_same_game_same_mtype_band_same_side`) | 2,015 | 0.7926 | 0.7963 | -0.38 | +0.39 | 2/3 | 98 | 0.9592 | 0.8496 | +10.96 | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Same-game diff-player same-market, both 80-95c, mixed sides (`r2_pair_same_game_same_mtype_band_mixed_side`) | 568 | 0.7887 | 0.8004 | -1.16 | +0.46 | 2/3 | 3 | 0.6667 | 0.8042 | -13.75 | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Same-game diff-player pts+pts, both 80-95c (`r2_pair_same_game_pts_pts_band`) | 487 | 0.7433 | 0.7862 | -4.29 | +0.49 | 3/3 | 6 | 1.0000 | 0.8132 | +18.68 | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Same-game diff-player reb+reb, both 80-95c (`r2_pair_same_game_reb_reb_band`) | 986 | 0.7830 | 0.8036 | -2.06 | +0.10 | 2/3 | 55 | 1.0000 | 0.8536 | +14.64 | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Same-game diff-player 3pt+3pt, both 80-95c (`r2_pair_same_game_tpm_tpm_band`) | 636 | 0.8286 | 0.7949 | +3.37 | +0.70 | 2/3 | 16 | 1.0000 | 0.8487 | +15.13 | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Same-game diff-player ast+ast, both 80-95c (`r2_pair_same_game_ast_ast_band`) | 250 | 0.7560 | 0.8058 | -4.98 | +0.26 | 2/3 | 14 | 0.7857 | 0.8590 | -7.33 | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Same-game teammate same-market, both 80-95c (`r2_pair_same_game_teammate_same_mtype_band`) | 1,209 | 0.7866 | 0.7994 | -1.28 | +0.26 | 2/3 | 38 | 1.0000 | 0.8469 | +15.31 | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Same-game opponent same-market, both 80-95c (`r2_pair_same_game_opponent_same_mtype_band`) | 1,359 | 0.7954 | 0.7955 | -0.00 | +0.55 | 2/3 | 61 | 0.9180 | 0.8493 | +6.87 | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Same-game teammate, both 90-95c (`r2_pair_same_game_teammate_90_95`) | 1,635 | 0.8239 | 0.8527 | -2.89 | -0.16 | 2/3 | 173 | 0.9133 | 0.8580 | +5.53 | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Same-game opponent, both 90-95c (`r2_pair_same_game_opponent_90_95`) | 1,716 | 0.8479 | 0.8525 | -0.46 | +0.18 | 2/3 | 214 | 0.8832 | 0.8587 | +2.45 | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Same-player diff-market, both 80-95c, same side (`r2_pair_same_player_diff_market_band_same_side`) | 286 | 0.7797 | 0.8002 | -2.05 | +4.31 | 3/3 | 20 | 0.9500 | 0.8511 | +9.89 | 0.334 | NOT CONFIRMED (BH fail) |
| NBA | Same-player diff-market, both 80-95c, mixed sides (`r2_pair_same_player_diff_market_band_mixed_side`) | 55 | 0.7636 | 0.8245 | -6.09 | -1.39 | 1/3 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Same-player same-market multi-line pair (all prices) (`r2_pair_same_player_same_mtype_all`) | 55 | 0.6727 | 0.7781 | -10.54 | +0.33 | 0/3 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Same-player diff-market pair (all prices) (`r2_pair_same_player_diff_market_all`) | 526 | 0.7586 | 0.7817 | -2.32 | +3.84 | 3/3 | 39 | 0.8718 | 0.8771 | -0.53 | 0.673 | NOT CONFIRMED (BH fail) |
| NBA | Same-game diff-player, both 90-95c, same side (`r2_pair_same_game_diff_player_90_95_same_side`) | 2,430 | 0.8362 | 0.8510 | -1.48 | -0.07 | 2/3 | 359 | 0.9192 | 0.8588 | +6.04 | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Same-game diff-player, both 80-85c (`r2_pair_same_game_diff_player_80_85`) | 654 | 0.5948 | 0.6770 | -8.22 | +1.15 | 2/3 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |

### C. Real Kalshi all-NBA ticket / cluster all-hit checks (14 variants)

| Sport | Rule (variant id) | Discovery n | Discovery hit | Discovery price | Discovery edge (pp) | Corr excess (pp) | Fold stability | Holdout n | Holdout hit | Holdout price | Holdout edge (pp) | BH q | Verdict |
|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---|
| NBA | All-NBA ticket >=2 legs, size 2-4 (`r2_tix_size_2_4`) | 30 | 0.7000 | 0.6112 | +8.88 | +9.17 | 2/3 | 1 | 1.0000 | 0.7619 | +23.81 | 0.502 | NOT CONFIRMED (BH fail) |
| NBA | All-NBA ticket, size 5-14 (`r2_tix_size_5_14`) | 45 | 0.2444 | 0.3035 | -5.91 | -5.28 | 1/3 | 3 | 1.0000 | 0.2999 | +70.01 | 0.675 | NOT CONFIRMED (BH fail) |
| NBA | All-NBA ticket, size 15+ (`r2_tix_size_15plus`) | 69 | 0.0870 | 0.0406 | +4.63 | +3.85 | 3/3 | 1 | 0.0000 | 0.1523 | -15.23 | 0.595 | NOT CONFIRMED (BH fail) |
| NBA | All-NBA single-game ticket (`r2_tix_single_game`) | 9 | 0.7778 | 0.5627 | +21.51 | +22.74 | 2/2 | 0 / n/a | n/a | n/a | n/a | 0.527 | INCONCLUSIVE (small discovery n) |
| NBA | All-NBA multi-game ticket (`r2_tix_multi_game`) | 135 | 0.2296 | 0.2203 | +0.94 | +0.73 | 2/3 | 5 | 0.8000 | 0.3628 | +43.72 | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | All-NBA ticket with same-game legs (`r2_tix_has_same_game_leg`) | 125 | 0.2080 | 0.1818 | +2.62 | +2.39 | 2/3 | 4 | 0.7500 | 0.4278 | +32.22 | 0.866 | NOT CONFIRMED (BH fail) |
| NBA | All-NBA ticket with no same-game legs (`r2_tix_no_same_game_leg`) | 19 | 0.6316 | 0.6353 | -0.37 | +0.22 | 1/3 | 1 | 1.0000 | 0.1025 | +89.75 | 1.000 | INCONCLUSIVE (small discovery n) |
| NBA | All-NBA ticket with same-player legs (`r2_tix_has_same_player_leg`) | 20 | 0.0000 | 0.0523 | -5.23 | -4.71 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.204 | INCONCLUSIVE (small discovery n) |
| NBA | All-NBA ticket without same-player legs (`r2_tix_no_same_player_leg`) | 124 | 0.3065 | 0.2722 | +3.42 | +3.20 | 3/3 | 5 | 0.8000 | 0.3628 | +43.72 | 0.702 | NOT CONFIRMED (BH fail) |
| NBA | All-NBA ticket, all legs 80-95c (`r2_tix_all_legs_80_95`) | 57 | 0.3158 | 0.2983 | +1.74 | +1.90 | 2/3 | 3 | 1.0000 | 0.5197 | +48.03 | 0.967 | NOT CONFIRMED (BH fail) |
| NBA | All-NBA ticket, all legs 90-95c (`r2_tix_all_legs_90_95`) | 9 | 0.3333 | 0.4112 | -7.79 | -8.98 | 1/3 | 2 | 1.0000 | 0.6538 | +34.62 | 0.967 | INCONCLUSIVE (small discovery n) |
| NBA | All-NBA same-game cluster >=2 legs (`r2_cluster_same_game_ge2`) | 629 | 0.6025 | 0.5937 | +0.89 | +0.61 | 2/3 | 11 | 0.9091 | 0.7184 | +19.07 | 0.967 | NOT CONFIRMED (BH fail) |
| NBA | All-NBA same-game cluster >=3 legs (`r2_cluster_same_game_ge3`) | 448 | 0.5536 | 0.5489 | +0.47 | +0.76 | 2/3 | 9 | 0.8889 | 0.6940 | +19.49 | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | All-NBA same-player cluster >=2 legs (`r2_cluster_same_player_ge2`) | 111 | 0.8198 | 0.7384 | +8.15 | +7.52 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.303 | NOT CONFIRMED (BH fail) |

### D. Red-team paired tests of prior candidates (4 variants; paired edge differences)

For red-team rows, Discovery hit/price are raw treated-leg means; edge is the paired difference vs within-ticket or matched controls; clustered by date.

| Sport | Rule (variant id) | Discovery n | Discovery hit | Discovery price | Discovery edge (pp) | Fold stability | Holdout n | Holdout hit | Holdout price | Holdout edge (pp) | BH q | Verdict |
|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---|
| NBA | No-same-game-partner: within-ticket paired diff vs partner legs (`r2_rt_no_partner_within_ticket`) | 99 | 0.9278 | 0.8815 | +5.13 | 2/3 | 15 | 0.9000 | 0.8783 | -2.54 | 0.106 | NOT CONFIRMED (BH fail) |
| NBA | No-same-game-partner: exact-matched control diff (date/mtype/side/price/tixsize) (`r2_rt_no_partner_matched`) | 210 | 0.9286 | 0.8844 | +7.10 | 2/3 | 17 | 0.8235 | 0.8947 | -6.06 | 0.050 | NOT CONFIRMED (fails fold replication) |
| NBA | PROT: within-ticket paired diff vs non-PROT legs (`r2_rt_prot_within_ticket`) | 55 | 0.8581 | 0.8911 | -7.62 | 3/3 | 16 | 0.8846 | 0.8968 | -8.52 | 0.146 | NOT CONFIRMED (BH fail) |
| NBA | PROT: exact-matched control diff (date/mtype/side/price/tixsize) (`r2_rt_prot_matched`) | 86 | 0.7907 | 0.8819 | -2.16 | 1/2 | 0 / n/a | n/a | n/a | n/a | 0.874 | NOT CONFIRMED (BH fail) |

Red-team diagnostics:
- Prior `no-same-game-partner` discovery: raw edge +3.02pp; leave-one-date-out min +2.63pp, max +3.52pp, positive in 32/32 date removals. Confound check: legs with no same-game partner sit mostly in small tickets (mean ticket size 2.44 vs 16.35 NBA legs for partner legs) and are enriched in game lines/spread/total and side NO; controls used date+mtype+side+price bucket+ticket-size bucket.
- Prior `PROT` discovery: raw edge -3.60pp; leave-one-date-out min -5.02pp, max -3.23pp, negative in 8/8 date removals. All 984 PROT legs in the 80–95c band are player props (838 discovery, 146 holdout); holdout raw edge flips sign in the prior report.
- Prior same-player band pair decomposition (discovery n=391): observed both-hit 0.7647, price product 0.8005, empirical independence product 0.7338 (pi=0.8414, pj=0.8721); correlation lift +3.09pp (p=0.408), marginal calibration gap -6.66pp (p=0.000), net price edge -3.58pp (p=0.254). Holdout n=20: both-hit 0.9500, price product 0.8511, empirical product 0.9500, correlation lift +0.00pp, net price edge +9.89pp (1 date cluster dominates, p=1.0).
- Real ticket `has same-player leg` red-team: discovery n=20, hit 0.0000 vs price product 0.0523 (edge -5.23pp, p=0.048), 3/3 folds, holdout n=0 → INCONCLUSIVE (small n). No evidence of a stable same-player ticket premium.

### E. Kalshi 85–95 NBA real-ask universe — legs (28 variants; no holdout in extract)

| Sport | Rule (variant id) | Discovery n | Discovery hit | Discovery price | Discovery edge (pp) | Fold stability | Holdout n | Holdout hit | Holdout price | Holdout edge (pp) | BH q | Verdict |
|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---|
| NBA | Kalshi 85-95c NBA leg (baseline) (`k_leg_all_85_95`) | 13,615 | 0.8918 | 0.9035 | -1.17 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.090 | INCONCLUSIVE (no holdout coverage in extract) |
| NBA | Kalshi 85-90c NBA leg (`k_leg_ask_85_90`) | 5,501 | 0.8635 | 0.8706 | -0.71 | 2/3 | 0 / n/a | n/a | n/a | n/a | 0.555 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi 90-95c NBA leg (`k_leg_ask_90_95`) | 8,114 | 0.9110 | 0.9258 | -1.48 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.017 | INCONCLUSIVE (no holdout coverage in extract) |
| NBA | Kalshi 85-95c NBA PTS leg (`k_leg_stat_PTS`) | 1,530 | 0.8817 | 0.8962 | -1.45 | 2/2 | 0 / n/a | n/a | n/a | n/a | 0.102 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi 85-95c NBA REB leg (`k_leg_stat_REB`) | 1,769 | 0.8920 | 0.8990 | -0.70 | 2/2 | 0 / n/a | n/a | n/a | n/a | 0.481 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi 85-95c NBA AST leg (`k_leg_stat_AST`) | 1,213 | 0.8937 | 0.9012 | -0.76 | 2/2 | 0 / n/a | n/a | n/a | n/a | 0.611 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi 85-95c NBA 3PM leg (`k_leg_stat_3PM`) | 1,593 | 0.9052 | 0.8987 | +0.65 | 1/2 | 0 / n/a | n/a | n/a | n/a | 0.874 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi 85-95c NBA Total leg (`k_leg_stat_Total`) | 4,164 | 0.8975 | 0.9070 | -0.96 | 2/3 | 0 / n/a | n/a | n/a | n/a | 0.671 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi 85-95c NBA Spread leg (`k_leg_stat_Spread`) | 3,340 | 0.8820 | 0.9080 | -2.60 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.097 | INCONCLUSIVE (no holdout coverage in extract) |
| NBA | Kalshi 85-95c player YES leg (`k_leg_type_player_yes`) | 2,048 | 0.8940 | 0.8958 | -0.17 | 1/2 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi 85-95c player NO leg (`k_leg_type_player_no`) | 4,057 | 0.8928 | 0.9002 | -0.74 | 2/2 | 0 / n/a | n/a | n/a | n/a | 0.403 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi 85-95c game total leg (`k_leg_type_game_total`) | 4,164 | 0.8975 | 0.9070 | -0.96 | 2/3 | 0 / n/a | n/a | n/a | n/a | 0.671 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi 85-95c game team/spread leg (`k_leg_type_game_team`) | 3,346 | 0.8822 | 0.9080 | -2.57 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.097 | INCONCLUSIVE (no holdout coverage in extract) |
| NBA | Kalshi player YES PTS (`k_leg_player_yes_PTS`) | 428 | 0.8715 | 0.8876 | -1.61 | 1/2 | 0 / n/a | n/a | n/a | n/a | 0.547 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi player YES REB (`k_leg_player_yes_REB`) | 783 | 0.8902 | 0.8985 | -0.84 | 2/2 | 0 / n/a | n/a | n/a | n/a | 0.715 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi player YES AST (`k_leg_player_yes_AST`) | 422 | 0.8981 | 0.9028 | -0.47 | 1/2 | 0 / n/a | n/a | n/a | n/a | 0.967 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi player YES 3PM (`k_leg_player_yes_3PM`) | 415 | 0.9205 | 0.8919 | +2.86 | 2/2 | 0 / n/a | n/a | n/a | n/a | 0.051 | NOT CONFIRMED (folds incomplete) |
| NBA | Kalshi player NO PTS (`k_leg_player_no_PTS`) | 1,102 | 0.8857 | 0.8996 | -1.39 | 2/2 | 0 / n/a | n/a | n/a | n/a | 0.258 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi player NO REB (`k_leg_player_no_REB`) | 986 | 0.8935 | 0.8994 | -0.59 | 2/2 | 0 / n/a | n/a | n/a | n/a | 0.555 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi player NO AST (`k_leg_player_no_AST`) | 791 | 0.8913 | 0.9004 | -0.92 | 2/2 | 0 / n/a | n/a | n/a | n/a | 0.671 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi player NO 3PM (`k_leg_player_no_3PM`) | 1,178 | 0.8998 | 0.9011 | -0.13 | 1/2 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi game total YES (over) (`k_leg_game_total_yes`) | 2,050 | 0.8844 | 0.9078 | -2.34 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.467 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi game total NO (under) (`k_leg_game_total_no`) | 2,114 | 0.9101 | 0.9062 | +0.39 | 2/3 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi quote <= 20 min before start (`k_leg_quote_le20`) | 3,307 | 0.8872 | 0.9005 | -1.33 | 2/2 | 0 / n/a | n/a | n/a | n/a | 0.344 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi quote 20-60 min before start (`k_leg_quote_20_60`) | 5,018 | 0.8980 | 0.9012 | -0.33 | 1/3 | 0 / n/a | n/a | n/a | n/a | 0.967 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi quote > 60 min before start (`k_leg_quote_gt60`) | 5,290 | 0.8888 | 0.9076 | -1.87 | 2/3 | 0 / n/a | n/a | n/a | n/a | 0.058 | NOT CONFIRMED (fails fold replication) |
| NBA | Kalshi bid-ask spread <= 2c (`k_leg_spread_le02`) | 10,235 | 0.8934 | 0.9030 | -0.96 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.300 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi bid-ask spread > 2c (`k_leg_spread_gt02`) | 3,380 | 0.8870 | 0.9049 | -1.80 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.051 | INCONCLUSIVE (no holdout coverage in extract) |

### F. Kalshi 85–95 NBA real-ask universe — within-game pairs (28 variants; no holdout in extract)

| Sport | Rule (variant id) | Discovery n | Discovery hit | Discovery price | Discovery edge (pp) | Corr excess (pp) | Fold stability | Holdout n | Holdout hit | Holdout price | Holdout edge (pp) | BH q | Verdict |
|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---|
| NBA | Kalshi all within-game NBA pairs (baseline) (`k_pair_all_same_game`) | 363,847 | 0.7999 | 0.8140 | -1.41 | +0.23 | 3/3 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi same-player pair (same game, both props) (`k_pair_same_player_all`) | 11,886 | 0.8055 | 0.8075 | -0.20 | +0.38 | 2/2 | 0 / n/a | n/a | n/a | n/a | 0.967 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi same-player same-stat pair (different lines) (`k_pair_same_player_same_stat`) | 1,673 | 0.7926 | 0.8068 | -1.42 | -0.80 | 2/2 | 0 / n/a | n/a | n/a | n/a | 0.702 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi same-player same-stat nested same-side pair (`k_pair_same_player_same_stat_same_side`) | 108 | 0.8611 | 0.8126 | +4.85 | +3.99 | 2/2 | 0 / n/a | n/a | n/a | n/a | 0.672 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi same-player same-stat opposite-side pair (`k_pair_same_player_same_stat_opp_side`) | 1,565 | 0.7879 | 0.8064 | -1.86 | -1.12 | 2/2 | 0 / n/a | n/a | n/a | n/a | 0.555 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi same-player different-stat pair (`k_pair_same_player_diff_stat`) | 10,213 | 0.8076 | 0.8076 | +0.00 | +0.57 | 2/2 | 0 / n/a | n/a | n/a | n/a | 0.866 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi same-player diff-stat same-side pair (`k_pair_same_player_diff_stat_same_side`) | 5,721 | 0.8145 | 0.8092 | +0.53 | +1.28 | 2/2 | 0 / n/a | n/a | n/a | n/a | 0.364 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi same-player diff-stat mixed-side pair (`k_pair_same_player_diff_stat_mixed_side`) | 4,492 | 0.7988 | 0.8055 | -0.67 | -0.33 | 2/2 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi same-player same-stat nested same-side, both 90-95c (`k_pair_same_player_same_stat_same_side_90_95`) | 6 | 0.6667 | 0.8537 | -18.70 | +0.00 | 0/2 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi same-game different-player prop pair (`k_pair_same_game_diff_player_props`) | 158,837 | 0.7989 | 0.8076 | -0.87 | -0.01 | 1/2 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi teammate prop pair (`k_pair_teammates_all`) | 73,304 | 0.7982 | 0.8076 | -0.94 | +0.03 | 2/2 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi teammate same-stat pair (`k_pair_teammates_same_stat`) | 18,609 | 0.7983 | 0.8073 | -0.90 | +0.02 | 1/2 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi teammate same-stat same-side pair (`k_pair_teammates_same_stat_same_side`) | 10,534 | 0.7963 | 0.8085 | -1.22 | -0.05 | 1/2 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi opponent prop pair (`k_pair_opponents_all`) | 85,533 | 0.7994 | 0.8075 | -0.81 | -0.05 | 2/2 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi opponent same-stat pair (`k_pair_opponents_same_stat`) | 21,751 | 0.7978 | 0.8073 | -0.96 | -0.09 | 2/2 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi opponent same-stat same-side pair (`k_pair_opponents_same_stat_same_side`) | 12,269 | 0.7948 | 0.8088 | -1.39 | -0.17 | 2/2 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi same-game diff-player same-stat pair (`k_pair_same_game_diff_player_same_stat`) | 40,360 | 0.7980 | 0.8073 | -0.93 | -0.04 | 2/2 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi same-game diff-player same-stat same-side pair (`k_pair_same_game_diff_player_same_stat_same_side`) | 22,803 | 0.7955 | 0.8087 | -1.32 | -0.12 | 2/2 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi same-game game-line pair (any) (`k_pair_gameline_any`) | 68,811 | 0.8050 | 0.8237 | -1.86 | +1.19 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.687 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi game total+total same-side pair (nested) (`k_pair_total_total_same_side`) | 9,360 | 0.8837 | 0.8241 | +5.96 | +6.96 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.000 | INCONCLUSIVE (no holdout coverage in extract) |
| NBA | Kalshi game total+total opposite-side pair (`k_pair_total_total_opp_side`) | 10,909 | 0.7898 | 0.8218 | -3.20 | -1.09 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.916 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi game total+total same-side, both 90-95c (`k_pair_total_total_same_side_90_95`) | 3,585 | 0.9099 | 0.8615 | +4.84 | +6.18 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.000 | INCONCLUSIVE (no holdout coverage in extract) |
| NBA | Kalshi spread+spread same-team pair (`k_pair_spread_spread_same_team`) | 5,768 | 0.8603 | 0.8243 | +3.59 | +8.15 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.000 | INCONCLUSIVE (no holdout coverage in extract) |
| NBA | Kalshi spread+spread cross-team pair (`k_pair_spread_spread_diff_team`) | 7,126 | 0.7585 | 0.8252 | -6.67 | -1.29 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.916 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi spread+total same-game pair (`k_pair_spread_total`) | 35,648 | 0.7894 | 0.8237 | -3.43 | -0.26 | 3/3 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi player prop + game line same-game pair (`k_pair_player_vs_gameline`) | 124,313 | 0.7978 | 0.8174 | -1.96 | -0.01 | 1/2 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi same-game diff-player props, both 90-95c (`k_pair_same_game_diff_player_props_90_95`) | 45,997 | 0.8344 | 0.8518 | -1.74 | -0.04 | 1/2 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |
| NBA | Kalshi cross-game NBA pair baseline (sampled) (`k_pair_cross_game_baseline`) | 81,367 | 0.7955 | 0.8165 | -2.10 | -0.02 | 3/3 | 0 / n/a | n/a | n/a | n/a | 1.000 | NOT CONFIRMED (BH fail) |

### G. Historical `fs_parlay_legs` NBA — new orientation/nesting tests (16 variants)

Main-line rows use real-vig `consensus_main`; alt-line rows use `translated_main_fair` synthetic asks for **outcomes only** (no ROI/EDGE claim). No holdout exists in this extract; all BH+folds results are INCONCLUSIVE (no holdout coverage).

| Sport | Rule (variant id) | Discovery n | Discovery hit | Discovery price | Discovery edge (pp) | Fold stability | Holdout n | Holdout hit | Holdout price | Holdout edge (pp) | BH q | Verdict |
|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---|
| NBA | FS main lines (real-vig, both sides): same-player same-market YES+NO pair (structural negative control) (`fs_main_same_player_same_market_opp_side`) | 73,943 | 0.0000 | 0.2494 | -24.94 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.000 | INCONCLUSIVE (no holdout coverage in extract) |
| NBA | FS main lines (both sides): same-player diff-market same-side pair (`fs_main_same_player_diff_market_same_side`) | 210,610 | 0.2905 | 0.2505 | +3.99 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.000 | INCONCLUSIVE (no holdout coverage in extract) |
| NBA | FS main lines (both sides): same-player diff-market mixed-side pair (`fs_main_same_player_diff_market_mixed_side`) | 210,610 | 0.2095 | 0.2495 | -3.99 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.000 | INCONCLUSIVE (no holdout coverage in extract) |
| NBA | FS main lines (both sides): same-game diff-player same-side pair (`fs_main_same_game_diff_player_same_side`) | 4,018,132 | 0.2494 | 0.2505 | -0.12 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.000 | INCONCLUSIVE (no holdout coverage in extract) |
| NBA | FS main lines (both sides): same-game diff-player mixed-side pair (`fs_main_same_game_diff_player_mixed_side`) | 4,018,132 | 0.2506 | 0.2495 | +0.12 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.000 | INCONCLUSIVE (no holdout coverage in extract) |
| NBA | FS alt lines (synthetic ask, outcome-only): same-player same-market same-side nested ladder pair (`fs_alt_same_player_same_market_same_side`) | 1,470,446 | 0.7238 | 0.6466 | +7.72 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.000 | INCONCLUSIVE (no holdout coverage in extract) |
| NBA | FS alt lines (synthetic ask, outcome-only): same-player same-market opposite-side pair (`fs_alt_same_player_same_market_opp_side`) | 1,603,853 | 0.5692 | 0.6259 | -5.67 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.000 | INCONCLUSIVE (no holdout coverage in extract) |
| NBA | FS alt lines (synthetic ask, outcome-only): same-player diff-market same-side pair (`fs_alt_same_player_diff_market_same_side`) | 3,904,005 | 0.6852 | 0.6718 | +1.34 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.000 | INCONCLUSIVE (no holdout coverage in extract) |
| NBA | FS alt lines (synthetic ask, outcome-only): same-player diff-market mixed-side pair (`fs_alt_same_player_diff_market_mixed_side`) | 3,481,570 | 0.6343 | 0.6502 | -1.59 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.000 | INCONCLUSIVE (no holdout coverage in extract) |
| NBA | FS 80-95 band alt lines (synthetic ask, outcome-only): same-player same-market same-side nested pair (`fs_band_alt_same_player_same_market_same_side`) | 141,340 | 0.8370 | 0.7576 | +7.93 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.000 | INCONCLUSIVE (no holdout coverage in extract) |
| NBA | FS 80-95 band alt lines (synthetic ask, outcome-only): same-player same-market opposite-side pair (`fs_band_alt_same_player_same_market_opp_side`) | 198,731 | 0.7379 | 0.7612 | -2.33 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.000 | INCONCLUSIVE (no holdout coverage in extract) |
| NBA | FS 80-95 band alt lines (synthetic ask, outcome-only): same-player diff-market same-side pair (`fs_band_alt_same_player_diff_market_same_side`) | 487,361 | 0.7688 | 0.7552 | +1.36 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.000 | INCONCLUSIVE (no holdout coverage in extract) |
| NBA | FS 80-95 band alt lines (synthetic ask, outcome-only): same-player diff-market mixed-side pair (`fs_band_alt_same_player_diff_market_mixed_side`) | 431,084 | 0.7505 | 0.7605 | -1.01 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.000 | INCONCLUSIVE (no holdout coverage in extract) |
| NBA | FS 80-95 band alt lines (synthetic ask, outcome-only): same-game diff-player pair all sides (`fs_band_alt_same_game_diff_player_all`) | 18,673,090 | 0.7565 | 0.7555 | +0.10 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.916 | NOT CONFIRMED (BH fail) |
| NBA | FS 80-95 band alt lines (synthetic ask, outcome-only): same-game diff-player same-side pair (`fs_band_alt_same_game_diff_player_same_side`) | 9,953,553 | 0.7543 | 0.7534 | +0.09 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.967 | NOT CONFIRMED (BH fail) |
| NBA | FS 80-95 band alt lines (synthetic ask, outcome-only): same-game diff-player mixed-side pair (`fs_band_alt_same_game_diff_player_mixed_side`) | 8,719,537 | 0.7590 | 0.7579 | +0.12 | 3/3 | 0 / n/a | n/a | n/a | n/a | 0.866 | NOT CONFIRMED (BH fail) |

## Interpretation and limits

1. **Correlation answer:** Same-player multi-market legs are positively correlated (historical main lines same-side +3.99pp; 3 seasons), and same-player same-market nested lines are strongly positively correlated (alt nested +7.72pp; 80–95 band +7.93pp; Kalshi nested total pairs +6.96pp). Same-game **different-player** prop legs are effectively independent: real pair correlation excess is within ±1.2pp (≤+0.7pp in all 80–95c band rules; p>0.5 for all new same-game diff-player rules), Kalshi teammates/opponents same-stat ≈0.0pp, and historical 80–95 band diff-player ≈+0.1pp. Cross-market legs (spread+total, player+game line, player different-stat) are near independent. Independence pricing is therefore accurate for cross-market/teammate pairs, but **understates joint hit for logically linked legs** (nested same-side ladders, same-player diff-market same-side).
2. **Pricing answer:** The extracts contain per-leg asks, not a quoted combo ask; we tested the product-of-leg-asks benchmark as the definition of independent combo pricing. All-NBA ticket all-hit is close to the price-product benchmark (overall new slices: same-game clusters edge +0.89pp p=0.66; same-player clusters +8.15pp p=0.08, n=111, 3/3 but BH fail). Where legs are linked, independent pricing misses the joint by the correlation excess shown; where they are not linked, price-product matches realized joint within noise. Real Kalshi 85–95c asks are on average ~1.2pp rich (all legs 89.18% vs 90.35% ask), and legacy same-player pair marginals are also rich, so correlation alone does not create a positive per-leg edge.
3. **Per-leg 80–95c priority:** The strongest measured, fold-stable effect in this pass is the Kalshi 85–95c ask overpricing (-1.17pp all legs, 3/3 date folds; dates through Dec 26, no holdout). In the real-ticket 80–95c holdout the prior report measured +1.54pp (n=250, 2 dates). No new filter is CONFIRMED; the discovery BH-passing real rules (prop points, PROT, no-partner excluding LIVE/PROT) all fail fold replication or flip sign on holdout. Treat these as unconfirmed hypotheses, not ladder rules.
4. **No synthetic-ask ROI claims:** `translated_main_fair` rows in `fs_parlay_legs` were used only to estimate realized pair-correlation outcomes; no taker/maker ROI or EDGE=True claim is made from them. Kalshi 85–95 and real distinct tickets use real asks; no maker-priced claim is made, so the maker-fill adverse-selection simulator is not applicable to this lane.
5. **Holdout size:** 307 NBA holdout legs (250 band) on 2 dates, 4,281 holdout pairs, 11 holdout all-NBA tickets (5 with ≥2 legs), and 37 holdout tickets with an NBA leg in the 80–95c band. Most holdout n<20; power to confirm or refute sign-level effects is low. All holdout results are reported separately and were not used for tuning.

## Variant count and multiple testing

- **140 variants logged** in `d_corr_r2_ledger.jsonl` / `.csv` (`variant_count` in result JSON): real_leg 32, real_pair 18, real_ticket 14, real_rt 4, kalshi85_leg 28, kalshi85_pair 28, fs_hist 16.
- **BH q=0.10 passes: 28/140**; **Bonferroni p≤0.10: 16**, **p≤0.05: 16**.
- **Held-out verdicts:** **CONFIRMED 0**, **NOT CONFIRMED 114**, **INCONCLUSIVE 26**. No prior 46-variant test was repeated identically; this pass adds new market/side/stat splits, Kalshi 85–95 universe, historical orientation/nesting tests, ticket/cluster tests, and paired red-team controls.
- Prior `GB200-004.md` (46 variants) is left untouched; this report is a new versioned file.

## Notes and limits

- No databases were opened; only derived parquet/csv extracts under `research/gb200_zero_miss/inputs/` were read. No intermediate prediction dumps were created; only compact JSON/JSONL/CSV results and scripts remain in the work directory.
- Real pair correlation uses pooled subset marginals (one empirical pi, pj per subset/split), which avoids using prices as if they were calibrated probabilities; it does not model heterogeneous player-level true rates. For FS, q is season×market×side×alt_dist empirical; for Kalshi pairs, pooled subset marginals.
- Holdout p-values have only 2 date clusters and are not used for decisions; fold stability uses discovery dates only.
- Alt-line historical rows are synthetic/zero-vig prices; no ROI/EDGE claim is derived from them. The real-ask Kalshi 85–95 extract ends 2026-12-26 and has no holdout rows; its strong nested-pair correlations are marked INCONCLUSIVE by the pre-specified holdout rule, despite BH/Bonferroni and 3/3 date-fold replication.
