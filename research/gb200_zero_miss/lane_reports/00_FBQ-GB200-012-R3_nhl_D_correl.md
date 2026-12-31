# 00_FBQ-GB200-012-R3 — NHL D_correlation (Refill Pass 3)

**Report ID:** `00_FBQ-GB200-012-R3_nhl_D_correl`
**Lane:** GB200-012 (NHL D_correlation) · **Sport:** NHL only — never pooled with other sports
**Generated:** 2026-12-30 (UTC)
**Status:** Research only. No bets, no orders, no DB reads/writes, no live-system edits, no git commit/push.

## Summary

**Core answer (NHL).** Correlation evidence points the same way as R2:
same-game / different-player pairs in the real Kalshi 80–95c ticket universe behave close to independence
(same-game diff-player both-sides same-side, all prices: n=1,960, both-hit 78.88% vs independence product,
corr excess **+1.15pp**, p=0.69, folds 3/3; mixed-side band prop pairs: n=0).
Cross-game baseline pairs are also at zero (prop_pts+prop_pts corr −0.17pp p=0.94; prop_goal+prop_goal
−0.09pp p=0.95). Same-game vs cross-game DID on prop_pts is **−5.81pp** (p=0.025, folds 2/3) and on
prop_goal **−3.13pp** (p=0.060, folds 1/2) — not fold-stable, **NOT CONFIRMED**. There is no evidence that
Kalshi combo/leg pricing treats same-game diff-player legs as independent when the true correlation is large;
the true correlation is small.

**Where correlation is real (structural / nested).**
1. **Kalshi nested spread lines, same team (no side):** all 43 pairs are the same team's +2 and +3 spread
   (nested) on 34 dates / 43 games. Both-hit **95.35%** vs leg-ask product **81.09%** (**+14.26pp** price gap);
   corr excess +4.43pp; leave-one-date-out corr +2.32pp to +4.75pp, 34/34 dates positive. Suggestive of a real
   **independence-pricing gap in nested spread lines**, but only n=43, **no 2026-12-28+ holdout** in the
   85–95c extract, and pair price is a product-of-asks benchmark (not an actual combo quote) →
   **NOT CONFIRMED / INCONCLUSIVE** (no ROI/EDGE claim).
2. **Kalshi nested total lines, same side:** total+total same-side pairs n=86, both-hit **82.56%** vs ask
   product **80.13%** (+2.43pp), corr excess **+8.64pp**; 35 dates, 86 games, top-date share 5.8%,
   top-game share 1.2%, leave-one-date-out corr +7.18pp to +9.33pp (35/35 positive). Not a single-date
   artifact, but folds 2/3, no holdout, and the price edge survives only because the two marginal legs are
   both overpriced → **NOT CONFIRMED**.
3. **FS historical same-game diff-player same-market same-side pairs:** n=104,888, both-hit 25.81% vs
   player-season-market q product 28.49% → corr excess **+0.52pp** (p=6.7e-4, BH pass, 3/3 seasons), vs
   de-vigged fair **+0.76pp** (p=2.1e-6, BH pass, 3/3). Mixed-side mirror **−0.52pp** (same p, 3/3). Tiny
   magnitude. `price_source=book_contract`, no 80–95c main band, no holdout; price edge is negative
   (−2.68pp vs synthetic ask) → **INCONCLUSIVE**, **no ROI/EDGE claim**.
4. **FS alt nested same-player same-market same-side, both alt_dist 0.5:** n=2,240, both-hit 33.66% vs
   empirical independence 27.80% → corr excess **+8.66pp** (p=1.1e-30, BH+Bonferroni, 3/3 seasons);
   consistent with R2, but `book_contract` alt lines and **no holdout** → **INCONCLUSIVE**.
5. **FS alt same-game diff-player same-side:** n=30,608, corr excess **+1.75pp** (p=1.1e-4, BH) but
   folds **2/3**; same-market same-side n=20,368, corr excess **+2.62pp** (p=7.3e-6) but folds **1/3** →
   **NOT CONFIRMED (fails fold replication)**.

**R2-CONFIRMED RULE RED-TEAM (`r2_leg_band_no_partner_excl_live_prot`).**
- **PROT is a no-op for NHL.** `real_distinct_legs` NHL `prot` is **False for all 1,445 legs** (0 True,
  0 missing). The R2 rule is really `80–95c & no same-game partner & non-LIVE`.
- **Discovery is not date/ticket driven:** n=196, +4.08pp, 20 dates, 20/20 dates positive, leave-one-date-out
  +2.88pp to +4.66pp, top-date share 12.8%, top-ticket share 6.6%; 67% of rows are player props.
- **Composition mismatch on holdout:** holdout n=28 (+1.43pp) is **100% game markets**
  (spread 6, team_total 16, total 6) and **0 player props**. The discovery edge is mostly props
  (prop slice n=132, hit 92.42% vs price 86.48% = **+5.94pp**, p=0.0084, BH q=0.042, folds 3/3) — but that
  slice has **holdout n=0**. The game-only slice has discovery edge **+0.23pp** (n=64, p=0.95).
  So the R2 "confirmation" blends a prop discovery edge with a small game-market holdout score.
- **New matched / paired controls do not confirm it** (all BH fail):
  matched on date/mtype/side/5c/size vs partner legs: **+9.99pp** paired diff (n=71, p=0.032, q=0.111,
  folds 2/3, holdout n=2); matched on date/prop-flag/side/5c/size: +1.51pp (n=79, p=0.57, folds 2/3);
  coarse date/side/5c match: +2.74pp (n=113, p=0.34, folds 3/3); within-ticket paired vs partner legs:
  +5.53pp (n=73, p=0.037, q=0.121, folds 2/3, holdout n=7 edge −16.14pp).
- **New slices of the rule:** prop_pts n=114 +6.46pp (q=0.027, 3/3, holdout 0); non-b2b n=127 +6.09pp
  (q=0.042, 3/3, holdout 16 +2.38pp); rest_days>=3 n=52 +8.08pp (q=0.0055, 3/3, holdout 4);
  85–90c n=70 +7.30pp (p=0.026, 3/3, holdout 4); side NO n=159 +4.47pp (q=0.065, 3/3) **flips sign on
  holdout** (n=23, −0.57pp). 90–95c slice collapses to +0.68pp (n=50, holdout n=24 −0.46pp). LIVE pairs and
  partner legs are near zero (partner non-LIVE n=773 +0.71pp p=0.59; partner LIVE −1.59pp p=0.69).
- **Conclusion:** the R2 rule remains **not bulletproof**. Discovery strength is real but concentrated in
  player props (no holdout coverage); the 2-date holdout has only game markets. Treat as provisional.

**Variant count.** This refill tests **66 NEW variants** (no identical R2/R1 test repeated; 9 candidate
masks that turned out numerically identical to R2 masks were removed before scoring).
Prior GB200-012 family: R1 54 + R2 89 = 143 → **cumulative lane = 209 variants**.
BH q=0.10 across the 66 new primary tests: **18 pass**; Bonferroni (0.10/66=0.001515;
0.05/66=0.000758): **9 pass at 10%, 8 at 5%**. Cumulative lane Bonferroni (0.10/209=0.000478).
Verdicts: **0 CONFIRMED, 42 NOT CONFIRMED, 24 INCONCLUSIVE**.

## Data and method

- **Sport:** NHL only (`sport == "nhl"` in `real_distinct_legs`, `NHL` in Kalshi/FS).
- **Real Kalshi distinct ticket legs (NHL):** 1,445 legs / 179 tickets. Discovery 1,383 legs / 161 tickets /
  28 dates (2026-10-28..2026-12-27); holdout 62 legs / 18 tickets / 2 dates (2026-12-28, 2026-12-29).
  10,911 within-ticket pairs (10,792 discovery / 119 holdout). Band legs: 1,049 discovery, 44 holdout.
- **Kalshi 85–95c pregame universe (NHL):** 2,203 legs / 51 dates (2026-10-21..2026-12-26) / 373 games;
  10,104 same-game pairs (plus sampled cross-game baseline); **0 holdout rows** (max date 2026-12-26).
  Leg types: `player_no` 1,058, `game_total` 824, `game_team` 320, `player_yes` 1.
- **FS historical NHL:** 20,302 rows (10,151 YES / 10,151 NO), 15,798 main + 4,504 alt; seasons
  2023-24..2025-26; markets `player_points`, `player_shots_on_goal`; `price_source=book_contract`;
  no 80–95c main band; **no 2026-12-28+ holdout rows**. New alt pair table built from 4,504 alt rows
  (69,396 within-game pairs; 2,252 nested same-player same-market same-side pairs).
- **Joins/dates:** provided `placed_date` (real), `date` (Kalshi), `gid`/`season` (FS). No UTC timestamp
  slicing; no box-score joins. ET slate date not needed by these derived extracts.
- **Primary metrics:** pair = correlation excess vs empirical independence (pooled marginal hit products)
  or named baseline (`pq_prod` player-season-market q product, `fair_prod` de-vigged fair product);
  leg/cluster = hit-minus-ask-price edge; paired = paired residual difference; DID = residual
  (`hit_both − price_prod`) difference same-game minus cross-game. Pair `price_prod` is the product of leg
  asks = independence benchmark, **not** an actual combo quote.
- **Inference:** date/game-clustered SE (`placed_date` real, `date` Kalshi, `gid` FS); 3 chronological
  discovery date folds by leg count (real/Kalshi), 3 seasons (FS).
- **Holdout:** all masks, metrics, folds and multiplicity frozen before the single holdout scoring pass;
  holdout reported separately below.
- **Guards (CoS-064):** no `translated_main_fair` synthetic-ask ROI/EDGE claims; FS `price_source=book_contract`
  and no real-vig consensus available here → FS is outcomes/correlation only; no maker-priced ROI/EDGE claim
  so maker fill simulator not applicable; no single-date `real_kalshi_combos` claims; no sports pooling.

## Candidate filter table (all 66 new variants, compact)

Legend: Disc = discovery; Hold = 2026-12-28+ holdout (n=0/– when no holdout coverage). For pair rows,
hit = both-hit rate, price = mean product of leg asks; edge shown is price edge, and **Corr** is the
primary correlation excess (bolded column in text). For leg/cluster rows edge = hit − price. For paired/DID
rows, hit/price are treated-group hit/price and edge is paired diff / DID diff. `BH q` = BH-adjusted p.

### A. Real-league legs (24)
| Sport | Rule (variant id) | Disc n | Disc hit | Disc price | Disc edge (pp) | Folds | Hold n | Hold hit | Hold price | Hold edge (pp) | p | BH q | Verdict |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---|
| NHL | no-partner non-LIVE leg, player prop (`r3_leg_np_nl_prop`) | 132 | 0.9242 | 0.8648 | +5.94 | 3/3 | 0 | – | – | – | 0.0084 | 0.042 | INCONCLUSIVE (holdout n<20) |
| NHL | no-partner non-LIVE leg, game market (`r3_leg_np_nl_game`) | 64 | 0.8594 | 0.8570 | +0.23 | 2/3 | 28 | 0.9286 | 0.9143 | +1.43 | 0.953 | 1.000 | NOT CONFIRMED (BH fail) |
| NHL | no-partner non-LIVE leg, prop_pts (`r3_leg_np_nl_prop_pts`) | 114 | 0.9298 | 0.8652 | +6.46 | 3/3 | 0 | – | – | – | 0.0045 | 0.027 | INCONCLUSIVE (holdout n<20) |
| NHL | no-partner non-LIVE leg, prop_goal (`r3_leg_np_nl_prop_goal`) | 15 | 0.8667 | 0.8607 | +0.60 | 1/2 | 0 | – | – | – | 0.938 | 1.000 | INCONCLUSIVE (small discovery n) |
| NHL | no-partner non-LIVE leg, prop_ast (`r3_leg_np_nl_prop_ast`) | 3 | 1.0000 | 0.8733 | +12.67 | 1/1 | 0 | – | – | – | 4e-46 | 0.000 | INCONCLUSIVE (small discovery n) |
| NHL | no-partner non-LIVE leg, side NO (`r3_leg_np_nl_side_no`) | 159 | 0.9057 | 0.8610 | +4.47 | 3/3 | 23 | 0.9130 | 0.9187 | **−0.57** | 0.0148 | 0.065 | NOT CONFIRMED (holdout sign flip) |
| NHL | no-partner non-LIVE leg, side YES (`r3_leg_np_nl_side_yes`) | 37 | 0.8919 | 0.8678 | +2.41 | 1/2 | 5 | 1.0000 | 0.8940 | +10.60 | 0.638 | 0.935 | NOT CONFIRMED (BH fail) |
| NHL | no-partner non-LIVE leg, 80–85c (`r3_leg_np_nl_80_85`) | 76 | 0.8553 | 0.8218 | +3.34 | 2/3 | 0 | – | – | – | 0.246 | 0.542 | NOT CONFIRMED (BH fail) |
| NHL | no-partner non-LIVE leg, 85–90c (`r3_leg_np_nl_85_90`) | 70 | 0.9429 | 0.8699 | +7.30 | 3/3 | 4 | 1.0000 | 0.8725 | +12.75 | 0.0261 | 0.096 | INCONCLUSIVE (holdout n<20) |
| NHL | no-partner non-LIVE leg, 90–95c (`r3_leg_np_nl_90_95`) | 50 | 0.9200 | 0.9132 | +0.68 | 1/3 | 24 | 0.9167 | 0.9213 | −0.46 | 0.808 | 1.000 | NOT CONFIRMED (BH fail) |
| NHL | no-partner non-LIVE leg, 85–95c (`r3_leg_np_nl_85_95`) | 120 | 0.9333 | 0.8879 | +4.54 | 3/3 | 28 | 0.9286 | 0.9143 | +1.43 | 0.0452 | 0.142 | NOT CONFIRMED (BH fail) |
| NHL | no-partner non-LIVE leg, lead_h ≥ 3h (`r3_leg_np_nl_lead_ge3`) | 95 | 0.9053 | 0.8714 | +3.39 | 2/3 | 22 | 0.9545 | 0.9132 | +4.14 | 0.334 | 0.651 | NOT CONFIRMED (BH fail) |
| NHL | no-partner non-LIVE leg, lead_h < 3h (`r3_leg_np_nl_lead_lt3`) | 101 | 0.9010 | 0.8538 | +4.72 | 3/3 | 6 | 0.8333 | 0.9183 | −8.50 | 0.0182 | 0.075 | INCONCLUSIVE (holdout n<20) |
| NHL | no-partner non-LIVE leg, non-b2b (`r3_leg_np_nl_nonb2b`) | 127 | 0.9213 | 0.8603 | +6.09 | 3/3 | 16 | 0.9375 | 0.9138 | +2.38 | 0.0080 | 0.042 | INCONCLUSIVE (holdout n<20) |
| NHL | no-partner non-LIVE leg, b2b (`r3_leg_np_nl_b2b`) | 25 | 0.8400 | 0.8808 | −4.08 | 1/2 | 6 | 1.0000 | 0.9033 | +9.67 | 0.434 | 0.795 | INCONCLUSIVE (small discovery n) |
| NHL | no-partner non-LIVE leg, rest_days 2 (`r3_leg_np_nl_rest2`) | 75 | 0.8933 | 0.8461 | +4.72 | 3/3 | 12 | 0.9167 | 0.9192 | −0.25 | 0.140 | 0.356 | NOT CONFIRMED (BH fail) |
| NHL | no-partner non-LIVE leg, rest_days ≥ 3 (`r3_leg_np_nl_rest_ge3`) | 52 | 0.9615 | 0.8808 | +8.08 | 3/3 | 4 | 1.0000 | 0.8975 | +10.25 | 0.0005 | 0.0055 | INCONCLUSIVE (holdout n<20) |
| NHL | no-partner non-LIVE leg on all-NHL ticket (`r3_leg_np_nl_all_nhl_tix`) | 29 | 0.8276 | 0.8786 | −5.10 | 3/3 | 0 | – | – | – | 0.510 | 0.841 | INCONCLUSIVE (small discovery n) |
| NHL | no-partner non-LIVE leg, ticket size 1 (`r3_leg_np_nl_tix_1`) | 15 | 0.8000 | 0.8713 | −7.13 | 2/3 | 2 | 0.5000 | 0.9050 | −40.50 | 0.509 | 0.841 | INCONCLUSIVE (small discovery n) |
| NHL | no-partner non-LIVE leg, ticket size 2–4 (`r3_leg_np_nl_tix_2_4`) | 45 | 0.9333 | 0.8784 | +5.49 | 2/3 | 11 | 1.0000 | 0.8991 | +10.09 | 0.220 | 0.500 | NOT CONFIRMED (BH fail) |
| NHL | no-partner non-LIVE leg, ticket size 5–14 (`r3_leg_np_nl_tix_5_14`) | 112 | 0.8929 | 0.8546 | +3.83 | 2/3 | 15 | 0.9333 | 0.9267 | +0.67 | 0.0602 | 0.173 | NOT CONFIRMED (BH fail) |
| NHL | same-game-partner non-LIVE leg (comparator) (`r3_leg_partner_nl_all`) | 773 | 0.8900 | 0.8829 | +0.71 | 1/3 | 7 | 0.8571 | 0.8800 | −2.29 | 0.595 | 0.913 | NOT CONFIRMED (BH fail) |
| NHL | no-partner LIVE leg (comparator) (`r3_leg_np_live`) | 12 | 0.9167 | 0.9092 | +0.75 | 1/2 | 7 | 0.8571 | 0.8914 | −3.43 | 0.900 | 1.000 | INCONCLUSIVE (small discovery n) |
| NHL | same-game-partner LIVE leg (comparator) (`r3_leg_partner_live`) | 68 | 0.8676 | 0.8835 | −1.59 | 1/3 | 2 | 1.0000 | 0.9150 | +8.50 | 0.688 | 0.967 | NOT CONFIRMED (BH fail) |

### B. Real-league pairs (primary = correlation excess) (4)
| Sport | Rule (variant id) | Disc n | Disc hit | Disc price | Corr (pp) | Folds | Hold n | Hold hit | Hold price | Hold corr (pp) | p | BH q | Verdict |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---|
| NHL | same-game diff-player band props, mixed sides (`r3_pair_sg_dp_band_props_mixed_side`) | 0 | – | – | – | n/a | 0 | – | – | – | 1.000 | 1.000 | INCONCLUSIVE (small discovery n) |
| NHL | same-game diff-player all prices, same side (`r3_pair_sg_dp_all_same_side`) | 1,960 | 0.7888 | 0.7827 | +1.15 | 3/3 | 4 | 0.7500 | 0.6913 | +18.75 | 0.686 | 0.967 | NOT CONFIRMED (BH fail) |
| NHL | cross-game band prop_pts+prop_pts (baseline) (`r3_pair_cross_band_same_mtype_pts`) | 4,218 | 0.8217 | 0.7622 | −0.17 | 2/3 | 0 | – | – | – | 0.944 | 1.000 | NOT CONFIRMED (BH fail) |
| NHL | cross-game band prop_goal+prop_goal (baseline) (`r3_pair_cross_band_same_mtype_goal`) | 611 | 0.8691 | 0.7980 | −0.09 | 1/2 | 0 | – | – | – | 0.953 | 1.000 | NOT CONFIRMED (BH fail) |

### C. Real-league same-game clusters (6)
| Sport | Rule (variant id) | Disc n | Disc hit | Disc price | Edge (pp) | Folds | Hold n | Hold hit | Hold price | Hold edge (pp) | p | BH q | Verdict |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---|
| NHL | same-game cluster ≥3 props (`r3_cluster_sg_ge3_props`) | 116 | 0.6293 | 0.5651 | +6.42 | 2/3 | 0 | – | – | – | 0.196 | 0.480 | NOT CONFIRMED (BH fail) |
| NHL | same-game cluster ≥3 props, all band (`r3_cluster_sg_ge3_props_band`) | 77 | 0.6494 | 0.6167 | +3.26 | 2/3 | 0 | – | – | – | 0.558 | 0.898 | NOT CONFIRMED (BH fail) |
| NHL | same-game cluster ≥2 props, same team (`r3_cluster_sg_ge2_props_same_team`) | 64 | 0.6875 | 0.6329 | +5.46 | 2/3 | 0 | – | – | – | 0.207 | 0.489 | NOT CONFIRMED (BH fail) |
| NHL | same-game cluster ≥2 props, all distinct players (`r3_cluster_sg_ge2_props_diff_player`) | 229 | 0.6943 | 0.6137 | +8.06 | 3/3 | 0 | – | – | – | 0.0026 | 0.017 | INCONCLUSIVE (holdout n<20) |
| NHL | same-game cluster ≥2 props, same mtype (`r3_cluster_sg_ge2_props_same_mtype`) | 219 | 0.6986 | 0.6210 | +7.76 | 3/3 | 0 | – | – | – | 0.0012 | 0.0088 | INCONCLUSIVE (holdout n<20) |
| NHL | same-game cluster ≥2 props, single-game ticket (`r3_cluster_sg_ge2_props_single_game_ticket`) | 7 | 0.8571 | 0.5470 | +31.02 | 3/3 | 0 | – | – | – | 0.0128 | 0.060 | INCONCLUSIVE (small discovery n) |

### D. Real-league red-team matched / paired / DID (7)
| Sport | Rule (variant id) | Disc n | Treated hit | Treated price | Paired/DID diff (pp) | Folds | Hold n | Hold hit | Hold price | Hold diff (pp) | p | BH q | Verdict |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---|
| NHL | matched vs partner: date/prop-flag/side/5c/size (`r3_rt_base_np_nl_matched_propflag`) | 79 | 0.8987 | 0.8638 | +1.51 | 2/3 | 3 | 1.0000 | 0.9000 | −0.33 | 0.574 | 0.903 | NOT CONFIRMED (BH fail) |
| NHL | matched vs partner: date/mtype/side/5c/size (`r3_rt_base_np_nl_matched_mtype`) | 71 | 0.9718 | 0.8638 | +9.99 | 2/3 | 2 | 1.0000 | 0.8900 | 0.00 | 0.0318 | 0.111 | NOT CONFIRMED (BH fail) |
| NHL | matched vs partner: date/side/5c (`r3_rt_base_np_nl_matched_coarse`) | 113 | 0.9292 | 0.8661 | +2.74 | 3/3 | 4 | 1.0000 | 0.8925 | −1.50 | 0.336 | 0.651 | NOT CONFIRMED (BH fail) |
| NHL | within-ticket paired vs partner (`r3_rt_base_np_nl_within_ticket_partner`) | 73 | 0.9178 | 0.8540 | +5.53 | 2/3 | 7 | 0.8571 | 0.9229 | −16.14 | 0.0366 | 0.121 | NOT CONFIRMED (BH fail) |
| NHL | DID: same-game vs cross-game band props mixed-side (`r3_rt_did_sg_vs_cross_props_mixed_side`) | 0 | – | – | – | n/a | 0 | – | – | – | 1.000 | 1.000 | INCONCLUSIVE (small discovery n) |
| NHL | DID: same-game vs cross-game band prop_pts (`r3_rt_did_sg_vs_cross_mtype_pts`) | 658 | 0.0015 | 0.0595 | −5.81 | 2/3 | 0 | – | – | – | 0.0250 | 0.0958 | NOT CONFIRMED (fails fold replication) |
| NHL | DID: same-game vs cross-game band prop_goal (`r3_rt_did_sg_vs_cross_mtype_goal`) | 267 | 0.0397 | 0.0710 | −3.13 | 1/2 | 0 | – | – | – | 0.0602 | 0.173 | NOT CONFIRMED (BH fail) |

### E. Kalshi 85–95c supporting variants (no holdout): legs (3), pairs (10)
| Sport | Rule (variant id) | Disc n | Disc hit | Disc price | Edge / Corr (pp) | Folds | Hold n | Verdict |
|---|---|---:|---:|---:|---:|---|---:|---|
| NHL | Kalshi 90–95c player points NO leg (`r3_k85_leg_player_no_90_95`) | 595 | 0.9109 | 0.9229 | −1.20 | 1/2 | 0 | NOT CONFIRMED (BH fail) |
| NHL | Kalshi 90–95c game total leg (`r3_k85_leg_game_total_90_95`) | 428 | 0.9089 | 0.9217 | −1.29 | 3/3 | 0 | NOT CONFIRMED (BH fail) |
| NHL | Kalshi 90–95c team spread leg (`r3_k85_leg_game_team_90_95`) | 95 | 0.9158 | 0.9187 | −0.29 | 2/3 | 0 | NOT CONFIRMED (BH fail) |
| NHL | Kalshi player pair same side (`r3_k85_pair_player_same_side`) | 5,498 | 0.7967 | 0.8094 | +0.62 | 2/2 | 0 | NOT CONFIRMED (BH fail) |
| NHL | Kalshi player pair same side 90–95c (`r3_k85_pair_player_same_side_90_95`) | 1,791 | 0.8364 | 0.8520 | +0.51 | 2/2 | 0 | NOT CONFIRMED (BH fail) |
| NHL | Kalshi player pair same team 90–95c (`r3_k85_pair_player_same_team_90_95`) | 905 | 0.8309 | 0.8516 | +1.30 | 2/2 | 0 | NOT CONFIRMED (BH fail) |
| NHL | Kalshi player pair same team same side (`r3_k85_pair_player_same_team_same_side`) | 2,682 | 0.8024 | 0.8100 | +1.46 | 2/2 | 0 | NOT CONFIRMED (BH fail) |
| NHL | Kalshi player pair opp team 90–95c (`r3_k85_pair_player_opp_team_90_95`) | 886 | 0.8420 | 0.8525 | −0.31 | 2/2 | 0 | NOT CONFIRMED (BH fail) |
| NHL | Kalshi total+total same side 85–90c (`r3_k85_pair_total_total_same_side_85_90`) | 0 | – | – | – | n/a | 0 | INCONCLUSIVE (small discovery n) |
| NHL | Kalshi spread+spread same team 90–95c (`r3_k85_pair_spread_spread_same_team_90_95`) | 6 | 1.0000 | 0.8597 | +0.00 | 0/3 | 0 | INCONCLUSIVE (small discovery n) |
| NHL | Kalshi spread+total pair same side (`r3_k85_pair_spread_total_same_side`) | 363 | 0.8209 | 0.8052 | +0.45 | 2/3 | 0 | NOT CONFIRMED (BH fail) |
| NHL | Kalshi player+game line same side 90–95c (`r3_k85_pair_player_game_same_side_90_95`) | 693 | 0.8355 | 0.8510 | +0.91 | 2/2 | 0 | NOT CONFIRMED (BH fail) |
| NHL | Kalshi player+game line same team same side (`r3_k85_pair_player_game_same_team_same_side`) | 566 | 0.7827 | 0.7978 | −1.14 | 2/2 | 0 | NOT CONFIRMED (BH fail) |

### F. FS historical (book_contract; outcomes/correlation only; no holdout) (12)
| Sport | Rule (variant id) | Disc n | Both-hit | Baseline | Corr excess (pp) | Folds | Hold n | p | BH q | Verdict |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|
| NHL | FS main same-game diff-player same-market same-side vs player-season-market q (`r3_fs_main_sg_dp_same_market_same_side`) | 104,888 | 0.2581 | 0.2849 (q) | +0.52 | 3/3 | 0 | 6.7e-4 | 0.0055 | INCONCLUSIVE (no holdout) |
| NHL | FS main YES, same (`r3_fs_main_sg_dp_same_market_same_side_yes`) | 52,444 | 0.2203 | 0.2706 | +0.50 | 3/3 | 0 | 0.390 | 0.735 | NOT CONFIRMED (BH fail) |
| NHL | FS main NO, same (`r3_fs_main_sg_dp_same_market_same_side_no`) | 52,444 | 0.2958 | 0.2991 | +0.54 | 3/3 | 0 | 0.455 | 0.812 | NOT CONFIRMED (BH fail) |
| NHL | FS main same-game diff-player same-market mixed side (`r3_fs_main_sg_dp_same_market_mixed_side`) | 104,888 | 0.2419 | 0.2838 | −0.52 | 3/3 | 0 | 6.7e-4 | 0.0055 | INCONCLUSIVE (no holdout) |
| NHL | FS main same-game diff-player same-market same-side vs fair (`r3_fs_main_sg_dp_same_market_same_side_vs_fair`) | 104,888 | 0.2581 | 0.2849 (fair) | +0.76 | 3/3 | 0 | 2.1e-6 | 4.6e-5 | INCONCLUSIVE (no holdout) |
| NHL | FS alt same-game diff-player same-side vs empirical (`r3_fs_alt_sg_dp_same_side`) | 30,608 | 0.2675 | 0.2969 (ask) | +1.75 | 2/3 | 0 | 1.1e-4 | 0.0015 | NOT CONFIRMED (fails fold replication) |
| NHL | FS alt same-game diff-player same-market same-side (`r3_fs_alt_sg_dp_same_market_same_side`) | 20,368 | 0.2762 | 0.3030 (ask) | +2.62 | 1/3 | 0 | 7.3e-6 | 1.2e-4 | NOT CONFIRMED (fails fold replication) |
| NHL | FS alt same-game diff-player same-market mixed side (`r3_fs_alt_sg_dp_same_market_mixed_side`) | 20,368 | 0.2238 | 0.2669 (ask) | −0.90 | 1/3 | 0 | 0.122 | 0.323 | NOT CONFIRMED (BH fail) |
| NHL | FS alt same-player diff-market same-side (`r3_fs_alt_sp_diff_market_same_side`) | 712 | 0.2472 | 0.2854 (ask) | −0.28 | 2/3 | 0 | 0.873 | 1.000 | NOT CONFIRMED (BH fail) |
| NHL | FS alt nested same-player same-market same-side, both fair 80–95 (`r3_fs_alt_nested_sp_sm_ss_band80_95`) | 0 | – | – | – | n/a | 0 | 1.000 | 1.000 | INCONCLUSIVE (small discovery n) |
| NHL | FS alt nested same-player same-market same-side, both fair ≥ 0.50 (`r3_fs_alt_nested_sp_sm_ss_fair_ge50`) | 282 | 0.5426 | 0.5554 (ask) | +5.16 | 1/2 | 0 | 0.0797 | 0.219 | NOT CONFIRMED (BH fail) |
| NHL | FS alt nested same-player same-market same-side, alt_dist 0.5 (`r3_fs_alt_nested_sp_sm_ss_dist_05`) | 2,240 | 0.3366 | 0.2780 (ask) | +8.66 | 3/3 | 0 | 1.1e-30 | 3.8e-29 | INCONCLUSIVE (no holdout) |

Note on FS pair rows: `Disc hit` = both-hit rate; `Baseline` = mean comparison product (ask product for
empirical-independence rows, q product or fair product where named); price edge vs ask is negative in all
FS rows except the nested alt rows (+5.86pp on `dist_05`, book_contract synthetic ask → not an ROI claim).

## Red-team of earlier GB200-012 candidates

| Earlier candidate | Prior result | New R3 check | Result |
|---|---|---|---|
| `r2_leg_band_no_partner_excl_live_prot` (R2 CONFIRMED) | disc n=196 +4.08pp, hold n=28 +1.43pp | PROT audit; date/ticket concentration; LOO date; holdout composition; 3 new matched controls; within-ticket paired; 10 new slices | PROT all False for NHL (rule is just no-partner + non-LIVE). Discovery robust (20/20 dates positive; LOO +2.88..+4.66pp). Holdout n=28 is **all game markets, 0 props**; discovery is 67% props. Matched controls: +1.51pp (p=0.57), +9.99pp (p=0.032, q=0.111), +2.74pp (p=0.34), within-ticket +5.53pp (p=0.037, q=0.121, holdout −16.14pp). side NO slice flips sign on holdout (n=23, −0.57pp); 90–95c collapses. Still **provisional / NOT bulletproof**; no new matched confirmation. |
| `r2_leg_band_no_partner_prop` (R2 BH pass, holdout 0) | disc n=135 +6.04pp, 3/3 | concentration + LOO date + slices | 13 dates, top date 18.5%, top ticket 5.9%, LOO +4.56..+7.39pp, 13/13 positive. Still holdout n=0. Slices: prop_pts n=114 +6.46pp (q=0.027, 3/3); non-b2b n=127 +6.09pp (q=0.042, 3/3, holdout n=16 +2.38pp); rest≥3 n=52 +8.08pp (q=0.0055, holdout n=4). No holdout confirmation. |
| `r2_k85_pair_total_total_same_side` (R2 BH pass, folds 2/3) | n=86, corr +8.64pp, edge +2.43pp | concentration / LOO date / line structure | 35 dates, 86 games, top date 5.8%, top game 1.2%, LOO corr +7.18..+9.33pp, 35/35 dates positive. Structural overlap of nested total lines. Still no holdout, folds 2/3 → NOT CONFIRMED. |
| `r2_k85_pair_spread_spread_same_team` (R2 suggestive) | n=43, both-hit 95.35%, price edge +14.26pp | ticker/line audit + concentration / LOO date | All 43 pairs are same-team spread lines **2 and 3 (nested)** on 34 dates / 43 games: top date 7.0%, top game 2.3%, LOO corr +2.32..+4.75pp, 34/34 positive. Real nested-line independence-pricing gap, but n=43, no holdout, price product ≠ combo quote → INCONCLUSIVE. |
| R2 correlation conclusion (same-game diff-player ≈ independence) | near-zero corr excess | new same-game clusters, same-game all-sides pair, DID by mtype on real; FS same-market pairs; Kalshi same-side pairs | Confirmed directionally: real pairs near zero (all-sides +1.15pp p=0.69); Kalshi player pairs +0.5..+1.5pp p>0.4; DID negative (not fold-stable); FS same-market same-side only +0.52pp; FS nested alt same-player still strongly positive (+8.66pp, no holdout). |
| R2 real same-game ≥2 props cluster (BH pass, holdout 0) | n=244 +7.23pp | new sub-clusters | `diff_player` n=229 +8.06pp (q=0.017, 3/3), `same_mtype` n=219 +7.76pp (q=0.0088, 3/3), both holdout n=0; ≥3 props n=116 +6.42pp (p=0.20, 2/3). Same signal, still **INCONCLUSIVE** (holdout n=0). |

## Holdout scoring (frozen rules; separate)

- Holdout window: `placed_date >= 2026-12-28` (real dates 2026-12-28 and 2026-12-29); 62 legs, 18 tickets,
  119 pairs. Kalshi extract (max date 2026-12-26) and FS extract have **0 holdout rows**.
- Real holdout band legs: 44, hit 0.9091, price 0.9052 (edge +0.39pp).
- New variants with holdout n≥20: `r3_leg_np_nl_game` n=28 +1.43pp (disc p=0.95, BH fail, NOT CONFIRMED);
  `r3_leg_np_nl_side_no` n=23 −0.57pp (sign flip, NOT CONFIRMED); `r3_leg_np_nl_85_95` n=28 +1.43pp
  (disc BH fail q=0.142, NOT CONFIRMED); `r3_leg_np_nl_lead_ge3` n=22 +4.14pp (disc p=0.33, NOT CONFIRMED);
  `r3_leg_np_nl_90_95` n=24 −0.46pp (NOT CONFIRMED).
- **No new rule is CONFIRMED.** All FS/Kalshi variants are INCONCLUSIVE on holdout coverage regardless of
  discovery BH/folds. The 2-date holdout is too small to validate most rules.

## Multiplicity ledger and variant count

- **New variants tested in this refill:** **66** (`d_corr_r3_ledger.jsonl` / `.csv`); by domain:
  real_leg 24, real_pair 4, real_cluster 6, real_rt 7, kalshi_leg 3, kalshi_pair 10, fs_hist 12.
- **Deduplication:** 9 candidate masks that were numerically identical to R2 masks were removed before
  scoring (real pair same-side variants that equal R2 props/same-mtype/same-team/opp/90-95 variants;
  cluster ≥3 all; DID same-game vs cross-game props same-side; two internal duplicate matched/paired
  controls), so no identical test from R1/R2 is repeated.
- **Prior lane family:** R1 54 + R2 89 = 143. **Cumulative lane = 209 variants.**
- **BH q=0.10 across the 66 new primary tests:** 18 pass (threshold for smallest p = 0.001515).
- **Bonferroni (0.10/66 = 0.001515; 0.05/66 = 0.000758):** 9 pass at 10%, 8 at 5% (FS historical tests
  plus `r3_leg_np_nl_prop_ast` n=3).
- **Cumulative lane Bonferroni (0.10/209 = 0.000478):** the strongest real-league new variant
  (`r3_leg_np_nl_rest_ge3` p=4.99e-4) fails cumulative Bonferroni; FS alt nested `dist_05` passes but has
  no holdout.
- **BH-pass non-FS detail:** `r3_leg_np_nl_prop` (q=0.042, holdout 0), `r3_leg_np_nl_prop_pts` (q=0.027,
  holdout 0), `r3_leg_np_nl_side_no` (q=0.065, holdout sign flip), `r3_leg_np_nl_85_90` (q=0.096,
  holdout n=4), `r3_leg_np_nl_lead_lt3` (q=0.075, holdout n=6), `r3_leg_np_nl_nonb2b` (q=0.042, holdout
  n=16), `r3_leg_np_nl_rest_ge3` (q=0.0055, holdout n=4), `r3_cluster_sg_ge2_props_diff_player` (q=0.017,
  holdout 0), `r3_cluster_sg_ge2_props_same_mtype` (q=0.0088, holdout 0), `r3_cluster_sg_ge2_props_single_game_ticket`
  (q=0.060, n=7), `r3_rt_did_sg_vs_cross_mtype_pts` (q=0.096, folds 2/3).

## Limits and guards

- **NHL only**; no sports pooled. Holdout untouched during design/tuning; frozen rules scored once.
- **No synthetic-ask / zero-vig ROI/EDGE claims:** FS `translated_main_fair` not used for ROI/EDGE; FS
  `price_source=book_contract`, no real-vig consensus available here; Kalshi prices are real extracted asks
  but pair `price_prod` is an independence benchmark, not an actual combo quote. No maker-priced ROI/EDGE
  claim (maker fill simulator not applicable).
- **No single-date `real_kalshi_combos` claims; no box-score joins; no UTC timestamp slicing** — used the
  provided derived extracts with their `placed_date` / `date` / `gid` fields.
- **Data audit notes:** real NHL `prot` is all False (so R2 "excl PROT" was a no-op); real band `live`
  rows exist (89 live of 1,093 band legs); Kalshi NHL player legs are all `player_no` (1 `player_yes`);
  FS alt `fair` max 0.927 and no nested pair has both legs in 0.80–0.95 (n=0 band variant).
- **Holdout scarcity:** real holdout has only 2 dates (Dec 28–29, 2026), 62 legs, 18 tickets; Kalshi and
  FS extracts have no holdout dates. FS main has no 80–95c band. Treat all holdout findings as provisional.
- **Compute/disk:** local Python lightweight (<512 MB RAM; inputs are small NHL extracts); no
  compute-plane offload needed. No prediction dumps produced; outputs are compact JSON/JSONL/CSV/log only
  (~290 KB total, no raw dumps).
- **No DB access; no writes to DBs; no trades; no live-system edits; no git commit/push; no secrets.**
- **No-overwrite guard:** target path `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-012-R3_nhl_D_correl.md`
  did not exist and was not git-tracked; written as a new file. Existing `GB200-012.md` and
  `00_FBQ-GB200-012-R2_nhl_D_correl.md` left untouched.

## Artifacts

- Script: `research/freebuff_runs/gb200_012_r3_nhl_d_corr_work/analyze_d_corr_r3.py`
- Results: `research/freebuff_runs/gb200_012_r3_nhl_d_corr_work/d_corr_r3_result.json`
- Ledger: `research/freebuff_runs/gb200_012_r3_nhl_d_corr_work/d_corr_r3_ledger.jsonl` and `.csv`
- Run log: `research/freebuff_runs/gb200_012_r3_nhl_d_corr_work/run.log`
