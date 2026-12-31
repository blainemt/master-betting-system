# GB200-012-R2 — NHL D_correlation (Refill Pass 2)

**Report ID:** `00_FBQ-GB200-012-R2_nhl_D_correl`  
**Lane:** GB200-012 (NHL D_correlation)  
**Sport:** NHL only — never pooled with other sports  
**Generated:** 2026-12-30 (UTC)  
**Status:** Research only. No bets, orders, DB edits, recorder edits, or git commits/pushes.

## Summary

**Core answer.** In NHL, same-game/different-player combos behave close to independence in the real
Kalshi 80–95c band (same-game diff-player prop pair: both-hit 81.32% vs ask-product 80.48%, corr excess +0.55pp vs empirical independence, phi 0.061, p=0.8446),
and in FS historical data (413,468 same-game diff-player main pairs; corr excess ≈0.0pp, phi 0.0015; same-side +0.30pp / mixed-side -0.30pp).
Kalshi 85–95c same-game pairs are also near independence overall (10,104 pairs; edge -1.25pp, corr excess +0.46pp, p=0.7863).

**Where correlation is real.** Same-player points + shots-on-goal are positively correlated in FS history: main-line same-side both-hit 28.59% vs player-season-market baseline +2.75pp (phi 0.144, p=1.2e-11), and nested same-player/same-market same-side alt pairs hit 33.53% vs independence +8.53pp (phi 0.341, p=3.3e-29; 3/3 seasons).
However, FS is `book_contract` only, with no 80–95c main band and no 2026-12-28+ holdout rows, so these are **INCONCLUSIVE**
for a tradeable rule and support **no ROI/EDGE claim**. On the YES side of prior `fs_main_same_player_diff_market`, book fair
largely absorbs correlation (excess vs fair +1.08pp, p=0.208; vs ask −2.30pp), while the NO side shows fair understating
single-leg NO hit rates by ~2.6pp (see Red-team).

**Pricing conclusion.** Combo pricing in the tested extracts behaves like a product of leg prices (independence benchmark):

for same-game diff-player pairs that is close to correct. The clear independence-pricing gaps are structural/nested pairs
(FS nested same-player same-market alt lines; Kalshi same-team spread+spread nested lines) where the product visibly understates
joint hit probability — but these are small-sample or book_contract-only and **not holdout-confirmed**.

**Only CONFIRMED rule:** `r2_leg_band_no_partner_excl_live_prot` (80–95c NHL leg with no same-game partner, excluding LIVE and PROT):
discovery n=196, hit 0.9031, price 0.8623, edge +4.08pp, p=0.0184, BH q=0.0908, folds 3/3; holdout n=28, hit 0.9286, price 0.9143, edge +1.43pp (p=0.6526).
This is a narrow red-team restriction of the prior no-partner candidate and is fragile: BH q=0.091 is near the 0.10 cutoff,
the holdout is only 2 dates / 28 legs, the edge attenuates from +4.08pp to +1.43pp, and it fails cumulative lane Bonferroni.
Treat as provisional, not a bulletproof edge.

**Variant count.** This refill tests **89 NEW variants** (prior GB200-012 family = 54; cumulative lane ledger = **143 variants**). BH q=0.10 across the 89 new primary tests: **19 pass**; Bonferroni (0.10/89=0.001124; 0.05/89=0.000562): **12 pass** at both 10% and 5%. Verdicts: 1 CONFIRMED, 62 NOT CONFIRMED, 26 INCONCLUSIVE.
All 15 FS correlation tests pass BH, but all lack holdout coverage; no FS or Kalshi rule can be CONFIRMED from these extracts.

## Data and method

- **Real Kalshi distinct ticket legs (NHL):** 1445 legs / 179 tickets; 1383 discovery legs / 161 tickets across 28 dates (2026-10-28 to 2026-12-27); holdout 62 legs / 18 tickets / ['2026-12-28', '2026-12-29']; 10911 within-ticket pairs (10792 discovery / 119 holdout); band legs discovery 1049 (hit 0.8913, price 0.8794) and holdout 44 (hit 0.9091, price 0.9052). All-NHL tickets: 24.
- **Kalshi 85–95c pregame universe (NHL):** 2203 legs / 51 dates / 373 games (2026-10-21 to 2026-12-26); 10104 same-game pairs; leg types {'player_no': 1058, 'game_total': 824, 'game_team': 320, 'player_yes': 1}; holdout rows = 0 (no dates on/after 2026-12-28).
- **FS parlay legs (NHL):** 20302 rows (10,151 YES / 10,151 NO), 15798 main + 4504 alt; seasons ['2023-24', '2024-25', '2025-26']; markets ['player_points', 'player_shots_on_goal']; 433643 main same-game diff-player pairs; 2252 nested same-side alt pairs; 4504 nested opposite-side alt pairs; price_source=['book_contract'] (book_contract); no 80–95c main band; no 2026-12-28+ holdout rows.
- **Joins/dates:** real uses `placed_date` and ET slate date; Kalshi uses provided `date`; FS uses season/game id. No UTC timestamp slicing; no box-score joins.
- **Primary metric:** pair variants use correlation excess vs empirical independence (or stated baseline; player-season-market for FS same-player; fair baseline explicitly named);
  leg/ticket/cluster/paired variants use hit-minus-price edge or paired residual difference. Price = leg ask or product of leg asks (independence benchmark, **not** an actual combo ask).
- **Inference:** game/date-clustered bootstrap/SE: real `placed_date`, Kalshi `date`, FS `gid`; 3 discovery folds (date folds by leg count for real/Kalshi; seasons for FS).
- **Holdout handling:** all masks, metrics, folds, and multiplicity were frozen before holdout scoring; holdout scored once at the end and reported separately below.
- **Guards:** FS has no `translated_main_fair` zero-vig synthetic-ask claims; no real-vig consensus available; no maker simulator needed because no maker-priced ROI/EDGE claims; no `real_kalshi_combos` single-date claims; no sports pooling.

## Key candidate table (required columns + primary effect)

| Sport | Rule (id) | Disc n | Disc hit | Disc price | Folds | Hold n | Hold hit | Hold price | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| NHL | 80-95c no-same-game-partner leg, excluding LIVE and PROT (`r2_leg_band_no_partner_excl_live_prot`) | 196 | 0.9031 | 0.8623 | 3/3 | 28 | 0.9286 | 0.9143 | CONFIRMED |
| NHL | 80-95c prop leg with NO same-game partner (`r2_leg_band_no_partner_prop`) | 135 | 0.9259 | 0.8655 | 3/3 | 0 | – | – | INCONCLUSIVE (holdout n<20) |
| NHL | 85-95c leg with NO same-game partner (`r2_leg_band_no_partner_85_95`) | 132 | 0.9318 | 0.8898 | 2/3 | 35 | 0.9143 | 0.9097 | NOT CONFIRMED (BH fail) |
| NHL | Same-game cluster >=2 NHL legs, all legs player props (`r2_cluster_same_game_ge2_props`) | 244 | 0.6885 | 0.6163 | 3/3 | 0 | – | – | INCONCLUSIVE (holdout n<20) |
| NHL | Kalshi within-game total+total pair, same side (`r2_k85_pair_total_total_same_side`) | 86 | 0.8256 | 0.8013 | 2/3 | 0 | – | – | NOT CONFIRMED (fails fold replication) |
| NHL | Kalshi within-game spread+spread pair, all (`r2_k85_pair_spread_spread_all`) | 43 | 0.9535 | 0.8109 | 1/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| NHL | Same-game diff-player pair, both 80-95c, both player props (`r2_pair_same_game_diff_player_band_props`) | 1397 | 0.8132 | 0.8048 | 3/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| NHL | Kalshi all within-game NHL leg pairs (all leg types) (`r2_k85_pair_same_game_all`) | 10104 | 0.7933 | 0.8057 | 3/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| NHL | RED-TEAM DID: same-game diff-player band pair vs cross-game band pair price-product residual (`r2_rt_pair_same_game_vs_cross_did`) | 1582 | 0.0108 | 0.0377 | 2/3 | 3 | 0.1929 | 0.0141 | NOT CONFIRMED (BH fail) |
| NHL | FS main both sides: same-player diff-market same-side pair both-hit vs player-season-market-side q product (`r2_fs_main_same_player_diff_market_same_side_player_baseline`) | 6138 | 0.2859 | 0.2839 | 3/3 | 0 | – | – | INCONCLUSIVE (no holdout coverage in extract) |
| NHL | FS alt lines: nested same-player same-market same-side pair both-hit vs pooled empirical independence (`r2_fs_alt_nested_same_player_same_market_same_side`) | 2252 | 0.3353 | 0.2778 | 3/3 | 0 | – | – | INCONCLUSIVE (no holdout coverage in extract) |
| NHL | FS main both sides: same-game diff-player pair both-hit vs player-season-market-side q product (all sides) (`r2_fs_main_same_game_diff_player_player_baseline_all`) | 413468 | 0.2500 | 0.2843 | 3/3 | 0 | – | – | INCONCLUSIVE (no holdout coverage in extract) |

*DID row note:* `r2_rt_pair_same_game_vs_cross_did` hit/price are group mean price-product residuals for same-game vs cross-game pairs; effect = DID diff.

## Correlation vs independence: measured findings

### 1) Same-game / different-player pairs (the main independence question)

- **Real Kalshi 80–95c prop pairs:** n=1397, both-hit 0.8132, ask product 0.8048, edge +0.83pp (p_price=0.6563); correlation excess +0.55pp, phi 0.061, p=0.8446; folds 3/3; holdout n=0. Near independence; **NOT CONFIRMED** (BH fail).
- **Real Kalshi same-game diff-player band, same side:** n=1543, edge +1.18pp, corr +0.57pp, p=0.8293, folds 3/3, holdout n=1; **NOT CONFIRMED** (BH fail).
- **Cross-game comparator:** n=5886, corr excess -0.21pp (p=0.9106), edge +4.26pp (nominal p=0.0556; not BH-pass, no holdout).
- **Paired DID (same-game minus cross-game price-product residual):** n same-game=1582 vs cross-group 6494; DID -2.69pp (p=0.1830), folds 2/3; holdout n=3; **NOT CONFIRMED** (BH fail).
- **FS historical same-game diff-player (413,468 pairs):** overall hit 0.2500 vs player-season-market baseline; corr excess -0.00pp (phi 0.0015); same-side +0.30pp (p=0.0095), mixed-side -0.30pp (p=0.0095); effects are tiny despite huge n; no holdout; **INCONCLUSIVE**.
- **Kalshi 85–95c same-game all pairs (10,104):** both-hit 0.7933, ask product 0.8057, edge -1.25pp, corr excess +0.46pp, phi 0.047, p=0.7863; folds 3/3; no holdout; **NOT CONFIRMED** (BH fail).
- **Kalshi same-team player pairs:** n=2687, corr +1.45pp, phi 0.146, p=0.4686; **NOT CONFIRMED** (BH fail).

**Read:** for same-game/different-player legs, independence is a reasonable approximation in both real Kalshi band pairs and multi-season FS history. No same-game diff-player mispricing edge survives multiplicity/folds.

### 2) Same-player correlation (FS historical; correlation evidence only)

- **Main same-player points+SOG, same side (both sides):** n=6138, both-hit 0.2859 vs ask product 0.2839 (edge +0.20pp), correlation excess +2.75pp vs player-season-market q, phi 0.1437, p=1.2e-11; 3/3 seasons same sign; vs fair baseline +3.64pp (p=7.7e-18).
  - Side decomposition (verified directly): YES n=3,069, both-hit 0.2568, single-leg hit 0.4708 vs mean fair 0.4964; fair product 0.2460 -> fair excess +1.08pp (p≈0.208), ask product 0.2798 -> ask edge −2.30pp.
  - NO n=3,069, both-hit 0.3151, single-leg hit 0.5292 vs mean fair 0.5036; fair product 0.2532 -> fair excess +6.19pp, ask product 0.2880 -> ask edge +2.71pp (nominal p≈0.002).
  - **Interpretation:** positive same-player correlation is real (~+2.75pp vs player baseline; phi 0.144), but on YES the book fair largely absorbs it. The apparent both-side fair excess is inflated by fair understating NO single legs by ~2.6pp. No ROI/EDGE claim: FS price_source=book_contract, no 80–95c main band, no holdout. **INCONCLUSIVE** (BH/Bonferroni pass, no holdout coverage).
- **Mixed-side same-player diff-market:** n=6138, both-hit 0.2141 vs ask 0.2849 (edge −7.08pp), corr -2.75pp, phi -0.1408, p=1.2e-11; mirror of same-side; not tradeable; **INCONCLUSIVE** (no holdout).
- **Nested same-player/same-market alt same-side pairs:** n=2252, both-hit 0.3353 vs empirical independence 0.2500 / ask product 0.2778; corr excess +8.53pp, phi 0.341, p=3.3e-29; 3/3 seasons; edge vs ask product +5.75pp; YES +4.08pp, NO +7.41pp; **INCONCLUSIVE** (no holdout; book_contract; no ROI/EDGE claim).
- **Nested opposite-side alt pairs (structural negative controls):** all n=4,504 hit 0.0824, corr -15.76pp, phi −0.657; different-line n=2,252 hit 0.1647, corr −7.53pp; same-line n=2,252 hit 0.0000 (mutually exclusive). **INCONCLUSIVE** (no holdout; sanity checks, not candidates).
- **Main same-player same-market opposite-side sanity:** n=7,899, both-hit 0.0000 (impossible YES+NO same line); structural negative control.

### 3) Structural Kalshi pairs (small-n; no holdout)

- **Total+total same side:** n=86, both-hit 0.8256, ask product 0.8013, edge +2.43pp, corr excess +8.64pp, phi 0.744, p=0.0205, BH q=0.096; folds 2/3 (one fold edge 0.00) -> **NOT CONFIRMED** (fails fold replication); no holdout.
- **Spread+spread same-team nested pairs:** n=43, both-hit 0.9535, ask product 0.8109, edge +14.26pp (nominal price p=2.6e-05; price BH q=0.0001), but primary correlation excess +4.43pp (p=0.1785), folds 1/3, n=43, phi 1.0; **NOT CONFIRMED** by pre-specified primary/fold rule; no holdout. Suggestive independence-pricing gap only; not an actual combo quote; needs larger sample/holdout.
- **Spread+spread different-team pairs:** n=0. **Spread+total:** n=704, corr -0.08pp, p=0.9656; **NOT CONFIRMED**.
- **Kalshi 85–95c legs:** all five leg variants fail BH; e.g., game total edge −0.79pp, spread +2.36pp, player_no −0.90pp; no leg rule survives. All **NOT CONFIRMED** (BH fail), no holdout.

## Red-team of prior GB200-012 candidates

### Prior `leg_band_no_same_game_partner` (discovery n=208, hit 0.9038, price 0.8650, edge +3.88pp, p=0.0288, prior q=0.519)
- Concentration: top date share 14.9%, top ticket share 6.2%; leave-one-date over 21 dates gives 21 positive, edge range +2.74pp to +4.82pp. Raw edge is not one-date driven.
- **Matched control (5c price + ticket size):** n=76, treated hit 0.9211, paired residual diff +2.83pp, p=0.3694, folds 2/3; holdout n=6, edge −16.33pp. Not significant vs matched partner legs.
- **Within-ticket paired control:** n=39, paired diff +1.79pp, p=0.6036, holdout n=4, edge −13.77pp.
- **Refill restriction (new variant):** `r2_leg_band_no_partner_excl_live_prot` (excludes LIVE and PROT) gives discovery n=196, hit 0.9031, price 0.8623, edge +4.08pp, p=0.0184, BH q=0.0908, folds 3/3; holdout n=28, hit 0.9286, price 0.9143, edge +1.43pp (p=0.653). **CONFIRMED per pre-specified rule** (BH pass + 3/3 folds + holdout n≥20 + same sign), but BH is marginal, holdout is only 2 dates/28 legs, and cumulative lane Bonferroni fails. The prop-only subset (`r2_leg_band_no_partner_prop`, n=135, edge +6.04pp, p=0.0062, BH q=0.0366, 3/3) has holdout n=0 -> **INCONCLUSIVE** (holdout n<20).

### Prior `leg_band_all_nhl_ticket` (discovery n=151, hit 0.9272, price 0.8726, edge +5.45pp, p=0.0142, prior q=0.385)
- **Single-date concentration:** top date share 62.9%, top ticket share 21.2%; only 10 dates, LOO edge +2.09pp to +6.56pp. This prior candidate is largely one-date/one-ticket driven.
- **Matched control:** n=31, paired diff -3.10pp, p=0.5924, folds 1/3, holdout n=0. No matched confirmation.
- **New ticket variants:** `r2_tix_all_nhl_ge2` n=20, edge +6.34pp, p=0.4307, holdout n=0, small discovery n -> **INCONCLUSIVE**; `r2_tix_size_2_4` n=45, edge +10.19pp, p=0.193, holdout n=8 -> **NOT CONFIRMED**. Prior all-NHL edge is not confirmed and concentrated.

### Prior `fs_main_same_player_diff_market` (YES-only; book_contract; no holdout)
- n=3069 pairs / 381 players / 293 games; both-hit 0.2568; phi 0.1408; 3/3 seasons positive.
- Excess vs season-market q: +4.21pp (game-cluster p=1.4e-06); vs player-season-market q: +2.49pp (game-cluster p=0.0012; player-cluster p=2.8e-08).
- Excess vs book fair: +1.08pp (p=0.2078); vs ask: -2.30pp.
- Player concentration low: top5 player share 4.7%, top10 9.0%; leave-top20-player-out excess vs fair +0.85pp to +1.22pp; per-season vs fair: 2023-24 +0.72pp, 2024-25 +1.71pp, 2025-26 +0.68pp.
- **Red-team verdict:** correlation is real, but on the YES side book fair largely absorbs it (+1.08pp, p=0.21) and ask pricing is above both-hit (−2.30pp). Correlation does **not** imply a tradeable edge. No holdout coverage -> **INCONCLUSIVE** (no ROI/EDGE claim). See NO-side fair calibration caveat above.

## Holdout scoring (frozen rules; separate)

- Holdout window: `placed_date >= 2026-12-28` (real dates ['2026-12-28', '2026-12-29']); 62 legs, 18 tickets, 119 pairs. Holdout band legs: 44, hit 0.9091, price 0.9052 (edge +0.39pp).
- Kalshi extract has **0** holdout rows (max date 2026-12-26); FS extract has **0** holdout rows. All Kalshi and FS variants are INCONCLUSIVE on holdout coverage, regardless of discovery BH/folds.
- Only 4 real rules have holdout n≥20: `r2_leg_band_no_partner_game` n=35 edge +0.46pp (NOT CONFIRMED); `r2_leg_band_no_partner_excl_live_prot` n=28 edge +1.43pp (CONFIRMED); `r2_leg_band_no_partner_85_95` n=35 edge +0.46pp (NOT CONFIRMED); `r2_leg_band_no_partner_90_95` n=26 edge -3.65pp (NOT CONFIRMED).
- No pair/ticket/cluster rule reaches holdout n≥20; real holdout pairs are 119 total but spread over many variants, and holdout tickets are only 18. The 2-date holdout is too small to validate most candidates; do not overinterpret.
- The single CONFIRMED rule has holdout edge +1.43pp on n=28 (hit 0.9286, price 0.9143); this is positive but not statistically distinguishable from zero (p=0.65) and much smaller than discovery +4.08pp.

## Multiplicity ledger and variant count

- **New variants tested in this refill:** 89 (`d_corr_r2_ledger.jsonl` / `.csv`); by domain: real_leg 13, real_pair 15, real_ticket 11, real_cluster 5, real_rt 5, kalshi_leg 5, kalshi_pair 20, fs_hist 15.
- **Prior GB200-012 lane family:** 54 variants. **Cumulative lane count:** 143 variants. Prior T3 NHL sweep had 28 unique cells; R2 avoids identical floor/same-game/same-player/diff-market cells and adds red-team matched/DID, nested alt same-player/same-market, Kalshi 85–95c pairs, cluster/ticket rules.
- **BH q=0.10 across all 89 new primary tests:** threshold for smallest p = 0.001124; 19 pass (all 15 FS historical tests plus 3 real-leg/cluster tests and 1 Kalshi total-total same-side pair).
- **Bonferroni (0.10/89 and 0.05/89):** 12 pass at 10% and 12 at 5%, all FS historical correlation/structural tests; no real Kalshi or Kalshi-pair variant passes Bonferroni.
- **Cumulative lane Bonferroni threshold (0.10/143):** 0.000699. The lone CONFIRMED rule (p=0.0184) does **not** pass cumulative Bonferroni; treat as provisional BH-only finding.
- **BH-pass non-FS detail:** `r2_leg_band_no_partner_prop` (q=0.0366, holdout 0 -> INCONCLUSIVE), `r2_cluster_same_game_ge2_props` (q=0.0341, holdout 0 -> INCONCLUSIVE), `r2_leg_band_no_partner_excl_live_prot` (q=0.0908 -> CONFIRMED), `r2_k85_pair_total_total_same_side` (q=0.0958, folds 2/3, holdout 0 -> NOT CONFIRMED).

## Complete variant ledger (89 new variants)

Notes: hit/price are probabilities for leg/ticket/cluster/pair rules; for pair rules price = product of leg asks (independence benchmark). For DID rows, hit/price are group mean residuals and n is the same-game group n. Hold columns show the single end-of-study holdout score (n=0 / – when no holdout rows match).

### Real Kalshi tickets — legs (13), tickets (11), clusters (5), red-team paired/DID (5)

#### Real legs
| Rule (id) | Disc n | Disc hit | Disc price | Effect (pp) | p | q_BH | Folds | Hold n | Hold hit | Hold price | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 80-95c leg with exactly 1 same-game partner (`r2_leg_band_same_game_partner_1`) | 225 | 0.8978 | 0.8651 | +3.27pp | 0.1144 | 0.4243 | 2/3 | 9 | 0.8889 | 0.8878 | NOT CONFIRMED (BH fail) |
| 80-95c leg with 2+ same-game partners (`r2_leg_band_same_game_partner_2plus`) | 616 | 0.8847 | 0.8895 | -0.47pp | 0.7013 | 1.0000 | 2/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| 80-95c prop leg with NO same-game partner (`r2_leg_band_no_partner_prop`) | 135 | 0.9259 | 0.8655 | +6.04pp | 0.0062 | 0.0366 | 3/3 | 0 | – | – | INCONCLUSIVE (holdout n<20) |
| 80-95c game-market leg with NO same-game partner (`r2_leg_band_no_partner_game`) | 73 | 0.8630 | 0.8641 | -0.11pp | 0.9756 | 1.0000 | 1/3 | 35 | 0.9143 | 0.9097 | NOT CONFIRMED (BH fail) |
| 80-95c no-same-game-partner leg, excluding LIVE and PROT (`r2_leg_band_no_partner_excl_live_prot`) | 196 | 0.9031 | 0.8623 | +4.08pp | 0.0184 | 0.0908 | 3/3 | 28 | 0.9286 | 0.9143 | CONFIRMED |
| 85-95c leg with NO same-game partner (`r2_leg_band_no_partner_85_95`) | 132 | 0.9318 | 0.8898 | +4.20pp | 0.0841 | 0.3404 | 2/3 | 35 | 0.9143 | 0.9097 | NOT CONFIRMED (BH fail) |
| 90-95c leg with NO same-game partner (`r2_leg_band_no_partner_90_95`) | 57 | 0.9123 | 0.9160 | -0.37pp | 0.9049 | 1.0000 | 2/3 | 26 | 0.8846 | 0.9212 | NOT CONFIRMED (BH fail) |
| 80-95c prop leg WITH same-game partner (`r2_leg_band_same_game_partner_prop`) | 750 | 0.8947 | 0.8847 | +1.00pp | 0.4260 | 0.9349 | 2/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| 85-95c leg WITH same-game partner (`r2_leg_band_same_game_partner_85_95`) | 684 | 0.9064 | 0.8972 | +0.92pp | 0.4203 | 0.9349 | 2/3 | 8 | 1.0000 | 0.8938 | NOT CONFIRMED (BH fail) |
| 90-95c leg WITH same-game partner (`r2_leg_band_same_game_partner_90_95`) | 342 | 0.9386 | 0.9224 | +1.62pp | 0.2315 | 0.6492 | 3/3 | 5 | 1.0000 | 0.9080 | NOT CONFIRMED (BH fail) |
| 80-95c no-partner leg, ticket size 2-4 NHL legs (`r2_leg_band_no_partner_tix_2_4`) | 47 | 0.9362 | 0.8800 | +5.62pp | 0.1918 | 0.5728 | 2/3 | 15 | 1.0000 | 0.8940 | NOT CONFIRMED (BH fail) |
| 80-95c no-partner leg, ticket size 5-14 NHL legs (`r2_leg_band_no_partner_tix_5_14`) | 116 | 0.8966 | 0.8561 | +4.04pp | 0.0408 | 0.1816 | 2/3 | 18 | 0.8889 | 0.9233 | NOT CONFIRMED (BH fail) |
| 80-95c no-partner leg, ticket size 15+ NHL legs (`r2_leg_band_no_partner_tix_15plus`) | 29 | 0.9310 | 0.8707 | +6.03pp | 0.3135 | 0.7971 | 3/3 | 0 | – | – | INCONCLUSIVE (small discovery n) |

#### Real tickets
| Rule (id) | Disc n | Disc hit | Disc price | Effect (pp) | p | q_BH | Folds | Hold n | Hold hit | Hold price | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| All-NHL ticket (>=2 NHL legs), joint all-hit vs leg-ask product (`r2_tix_all_nhl_ge2`) | 20 | 0.5000 | 0.4366 | +6.34pp | 0.4307 | 0.9349 | 3/3 | 0 | – | – | INCONCLUSIVE (small discovery n) |
| Single-game ticket >=2 NHL legs, all legs 80-95c (`r2_tix_single_game_all_band`) | 8 | 0.7500 | 0.7046 | +4.54pp | 0.7163 | 1.0000 | 2/3 | 0 | – | – | INCONCLUSIVE (small discovery n) |
| Multi-game ticket >=2 NHL legs, all legs 80-95c (`r2_tix_multi_game_all_band`) | 49 | 0.4286 | 0.4460 | -1.74pp | 0.7983 | 1.0000 | 1/3 | 7 | 0.8571 | 0.6563 | NOT CONFIRMED (BH fail) |
| Ticket >=2 NHL legs, size 2-4 (`r2_tix_size_2_4`) | 45 | 0.6889 | 0.5869 | +10.19pp | 0.1931 | 0.5728 | 2/3 | 8 | 1.0000 | 0.7098 | NOT CONFIRMED (BH fail) |
| Ticket >=2 NHL legs, size 5-14 (`r2_tix_size_5_14`) | 67 | 0.2090 | 0.2292 | -2.02pp | 0.5798 | 1.0000 | 2/3 | 5 | 0.4000 | 0.5260 | NOT CONFIRMED (BH fail) |
| Ticket >=2 NHL legs, size 15+ (`r2_tix_size_15plus`) | 28 | 0.0714 | 0.0713 | +0.02pp | 0.9977 | 1.0000 | 2/3 | 0 | – | – | INCONCLUSIVE (small discovery n) |
| Ticket >=2 NHL legs, all legs 90-95c (`r2_tix_all_legs_90_95`) | 20 | 0.7000 | 0.7623 | -6.23pp | 0.6706 | 1.0000 | 1/3 | 3 | 1.0000 | 0.6695 | INCONCLUSIVE (small discovery n) |
| Multi-game ticket >=2 NHL legs (complement of single-game) (`r2_tix_multi_game_ge2`) | 128 | 0.2969 | 0.2877 | +0.92pp | 0.7823 | 1.0000 | 1/3 | 13 | 0.7692 | 0.6391 | NOT CONFIRMED (BH fail) |
| Ticket with at least one same-game leg pair (`r2_tix_has_same_game_leg`) | 98 | 0.2653 | 0.2542 | +1.12pp | 0.7775 | 1.0000 | 3/3 | 5 | 0.4000 | 0.5457 | NOT CONFIRMED (BH fail) |
| Ticket with all NHL legs in distinct games (no same-game pair) (`r2_tix_no_same_game_leg`) | 42 | 0.5000 | 0.4489 | +5.11pp | 0.4004 | 0.9349 | 2/3 | 8 | 1.0000 | 0.6975 | NOT CONFIRMED (BH fail) |
| Ticket with same-player pair (`r2_tix_has_same_player_leg`) | 2 | 0.0000 | 0.1036 | -10.36pp | 1.0000 | 1.0000 | 1/1 | 0 | – | – | INCONCLUSIVE (small discovery n) |

#### Real same-game / same-player clusters
| Rule (id) | Disc n | Disc hit | Disc price | Effect (pp) | p | q_BH | Folds | Hold n | Hold hit | Hold price | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Same-game cluster >=2 NHL legs (within ticket), joint all-hit vs leg-ask product (`r2_cluster_same_game_ge2`) | 318 | 0.6635 | 0.6197 | +4.38pp | 0.0753 | 0.3190 | 3/3 | 7 | 0.7143 | 0.7030 | NOT CONFIRMED (BH fail) |
| Same-game cluster >=3 NHL legs (within ticket), joint all-hit vs leg-ask product (`r2_cluster_same_game_ge3`) | 148 | 0.6014 | 0.5595 | +4.19pp | 0.2538 | 0.6846 | 2/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Same-game cluster >=2 NHL legs, all legs 80-95c (`r2_cluster_same_game_ge2_band`) | 185 | 0.7135 | 0.6796 | +3.39pp | 0.2334 | 0.6492 | 1/3 | 3 | 1.0000 | 0.8071 | NOT CONFIRMED (BH fail) |
| Same-game cluster >=2 NHL legs, all legs player props (`r2_cluster_same_game_ge2_props`) | 244 | 0.6885 | 0.6163 | +7.23pp | 0.0054 | 0.0341 | 3/3 | 0 | – | – | INCONCLUSIVE (holdout n<20) |
| Same-player cluster >=2 NHL legs (within ticket/game), joint all-hit vs leg-ask product (`r2_cluster_same_player_ge2`) | 2 | 1.0000 | 0.8419 | +15.81pp | 1.0000 | 1.0000 | 1/1 | 0 | – | – | INCONCLUSIVE (small discovery n) |

#### Real red-team paired/DID
| Rule (id) | Disc n | Disc hit | Disc price | Effect (pp) | p | q_BH | Folds | Hold n | Hold hit | Hold price | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| RED-TEAM: no-partner leg paired residual diff vs 5c-price/ticket-size matched partner leg (`r2_rt_no_partner_matched`) | 76 | 0.9211 | 0.8650 | +2.83pp | 0.3694 | 0.9131 | 2/3 | 6 | 0.8333 | 0.9000 | NOT CONFIRMED (BH fail) |
| RED-TEAM: all-NHL-ticket leg paired residual diff vs 5c-price/ticket-size matched mixed-ticket leg (`r2_rt_all_nhl_ticket_matched`) | 31 | 0.9355 | 0.8987 | -3.10pp | 0.5924 | 1.0000 | 1/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| RED-TEAM: within-ticket paired residual diff, no-partner vs partner band legs (`r2_rt_no_partner_within_ticket`) | 39 | 0.9009 | 0.8639 | +1.79pp | 0.6036 | 1.0000 | 2/3 | 4 | 0.8667 | 0.9057 | NOT CONFIRMED (BH fail) |
| RED-TEAM DID: same-game diff-player band pair vs cross-game band pair price-product residual (`r2_rt_pair_same_game_vs_cross_did`) | 1582 | 0.0108 | 0.0377 | -2.69pp | 0.1830 | 0.5728 | 2/3 | 3 | 0.1929 | 0.0141 | NOT CONFIRMED (BH fail) |
| RED-TEAM DID: same-game prop band pair vs cross-game prop band pair price-product residual (`r2_rt_pair_same_game_props_vs_cross_did`) | 1397 | 0.0083 | 0.0426 | -3.42pp | 0.0979 | 0.3789 | 2/3 | 0 | – | – | NOT CONFIRMED (BH fail) |

### Real Kalshi ticket pairs (15)
| Rule (id) | Disc n | Disc hit | Disc price | Effect (pp) | p | q_BH | Folds | Hold n | Hold hit | Hold price | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Same-game diff-player pair, both 80-95c, both player props (`r2_pair_same_game_diff_player_band_props`) | 1397 | 0.8132 | 0.8048 | +0.55pp | 0.8446 | 1.0000 | 3/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Same-game diff-player pair, both 80-95c, both game markets (`r2_pair_same_game_diff_player_band_gamemarket`) | 30 | 0.6667 | 0.7534 | +0.22pp | 0.9879 | 1.0000 | 0/3 | 3 | 1.0000 | 0.8071 | NOT CONFIRMED (BH fail) |
| Same-game diff-player pair, both 80-95c, one prop + one game market (`r2_pair_same_game_diff_player_band_prop_game`) | 155 | 0.8645 | 0.8124 | +0.15pp | 0.9818 | 1.0000 | 1/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Same-game diff-player pair, both 80-95c, same side (`r2_pair_same_game_diff_player_band_same_side`) | 1543 | 0.8166 | 0.8048 | +0.57pp | 0.8293 | 1.0000 | 3/3 | 1 | 1.0000 | 0.8370 | NOT CONFIRMED (BH fail) |
| Same-game diff-player pair, both 80-95c, mixed sides (`r2_pair_same_game_diff_player_band_mixed_side`) | 39 | 0.7692 | 0.7982 | -0.00pp | 1.0000 | 1.0000 | 0/2 | 2 | 1.0000 | 0.7922 | NOT CONFIRMED (BH fail) |
| Same-game diff-player prop_pts+prop_pts pair, both 80-95c (`r2_pair_same_game_same_mtype_band_prop_pts`) | 658 | 0.7827 | 0.7812 | +0.73pp | 0.8756 | 1.0000 | 3/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Same-game diff-player prop_goal+prop_goal pair, both 80-95c (`r2_pair_same_game_same_mtype_band_prop_goal`) | 267 | 0.8539 | 0.8142 | -0.16pp | 0.9285 | 1.0000 | 2/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Same-game diff-player prop_ast+prop_ast pair, both 80-95c (`r2_pair_same_game_same_mtype_band_prop_ast`) | 62 | 0.8065 | 0.8563 | +0.57pp | 0.9581 | 1.0000 | 1/2 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Same-game teammate prop pair, both 80-95c (`r2_pair_same_game_same_team_band_props`) | 684 | 0.8231 | 0.8061 | +1.22pp | 0.7294 | 1.0000 | 3/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Same-game opponent prop pair, both 80-95c (`r2_pair_same_game_opp_team_band_props`) | 713 | 0.8036 | 0.8036 | -0.08pp | 0.9753 | 1.0000 | 1/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Same-game diff-player pair, both 85-90c (`r2_pair_same_game_diff_player_85_90`) | 300 | 0.7100 | 0.7601 | +0.18pp | 0.9624 | 1.0000 | 1/3 | 1 | 1.0000 | 0.7744 | NOT CONFIRMED (BH fail) |
| Cross-game pair, both 80-95c, both player props (baseline) (`r2_pair_cross_game_band_props`) | 5886 | 0.8196 | 0.7770 | -0.21pp | 0.9106 | 1.0000 | 2/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Same-game diff-player pair, both player props, all prices (`r2_pair_same_game_diff_player_allprops`) | 1754 | 0.7891 | 0.7849 | +1.07pp | 0.7158 | 1.0000 | 3/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Same-game diff-player pair, both 90-95c, same side (`r2_pair_same_game_diff_player_90_95_same_side`) | 617 | 0.8849 | 0.8571 | +0.31pp | 0.9050 | 1.0000 | 1/3 | 1 | 1.0000 | 0.8370 | NOT CONFIRMED (BH fail) |
| Same-game diff-player pair, both 90-95c, both player props (`r2_pair_same_game_diff_player_90_95_props`) | 548 | 0.8850 | 0.8572 | +0.39pp | 0.8923 | 1.0000 | 1/3 | 0 | – | – | NOT CONFIRMED (BH fail) |

### Kalshi 85–95c pregame legs (5) and same-game pairs (20)

#### Kalshi legs
| Rule (id) | Disc n | Disc hit | Disc price | Effect (pp) | p | q_BH | Folds | Hold n | Hold hit | Hold price | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Kalshi 85-95c NHL game total leg (both sides) (`r2_k85_leg_game_total`) | 824 | 0.8896 | 0.8975 | -0.79pp | 0.4088 | 0.9349 | 2/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Kalshi 85-95c NHL game total YES leg (`r2_k85_leg_game_total_yes`) | 402 | 0.8781 | 0.8817 | -0.36pp | 0.8425 | 1.0000 | 2/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Kalshi 85-95c NHL game total NO leg (`r2_k85_leg_game_total_no`) | 422 | 0.9005 | 0.9125 | -1.20pp | 0.3097 | 0.7971 | 2/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Kalshi 85-95c NHL team spread leg (`r2_k85_leg_game_team_spread`) | 320 | 0.9062 | 0.8826 | +2.36pp | 0.1931 | 0.5728 | 2/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Kalshi 85-95c NHL player points NO leg (`r2_k85_leg_player_no`) | 1058 | 0.8904 | 0.8994 | -0.90pp | 0.4855 | 1.0000 | 1/2 | 0 | – | – | NOT CONFIRMED (BH fail) |

#### Kalshi pairs
| Rule (id) | Disc n | Disc hit | Disc price | Effect (pp) | p | q_BH | Folds | Hold n | Hold hit | Hold price | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Kalshi all within-game NHL leg pairs (all leg types) (`r2_k85_pair_same_game_all`) | 10104 | 0.7933 | 0.8057 | +0.46pp | 0.7863 | 1.0000 | 3/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Kalshi within-game pairs, same leg type (`r2_k85_pair_same_game_same_type`) | 6071 | 0.7967 | 0.8086 | +0.63pp | 0.7405 | 1.0000 | 3/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Kalshi within-game pairs, different leg types (`r2_k85_pair_same_game_cross_type`) | 4033 | 0.7880 | 0.8014 | +0.22pp | 0.8980 | 1.0000 | 3/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Kalshi same-game diff-player prop pair, same team (`r2_k85_pair_player_same_team`) | 2687 | 0.8024 | 0.8100 | +1.45pp | 0.4686 | 0.9931 | 2/2 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Kalshi same-game diff-player prop pair, opponent team (`r2_k85_pair_player_opp_team`) | 2820 | 0.7915 | 0.8087 | -0.13pp | 0.9556 | 1.0000 | 2/2 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Kalshi same-game diff-player prop pair, both asks 90-95c (`r2_k85_pair_player_both_90_95`) | 1791 | 0.8364 | 0.8520 | +0.51pp | 0.8282 | 1.0000 | 2/2 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Kalshi same-game diff-player prop pair, both asks 85-90c (`r2_k85_pair_player_both_85_90`) | 1043 | 0.7689 | 0.7547 | +1.07pp | 0.7772 | 1.0000 | 2/2 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Kalshi within-game total+total pair, all sides (`r2_k85_pair_total_total_all`) | 530 | 0.7849 | 0.8004 | +0.40pp | 0.8461 | 1.0000 | 2/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Kalshi within-game total+total pair, same side (`r2_k85_pair_total_total_same_side`) | 86 | 0.8256 | 0.8013 | +8.64pp | 0.0205 | 0.0958 | 2/3 | 0 | – | – | NOT CONFIRMED (fails fold replication) |
| Kalshi within-game total+total pair, opposite sides (`r2_k85_pair_total_total_opp_side`) | 444 | 0.7770 | 0.8002 | -1.21pp | 0.5717 | 1.0000 | 3/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Kalshi within-game total+total pair, same side, both 90-95c (`r2_k85_pair_total_total_same_side_90_95`) | 0 | – | – | – | 1.0000 | 1.0000 | n/a | 0 | – | – | INCONCLUSIVE (small discovery n) |
| Kalshi within-game spread+spread pair, all (`r2_k85_pair_spread_spread_all`) | 43 | 0.9535 | 0.8109 | +4.43pp | 0.1785 | 0.5728 | 1/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Kalshi within-game spread+spread pair, same team (`r2_k85_pair_spread_spread_same_team`) | 43 | 0.9535 | 0.8109 | +4.43pp | 0.1785 | 0.5728 | 1/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Kalshi within-game spread+spread pair, different teams (`r2_k85_pair_spread_spread_diff_team`) | 0 | – | – | – | 1.0000 | 1.0000 | n/a | 0 | – | – | INCONCLUSIVE (small discovery n) |
| Kalshi within-game spread+total pair (`r2_k85_pair_spread_total`) | 704 | 0.8011 | 0.7921 | -0.08pp | 0.9656 | 1.0000 | 2/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Kalshi within-game player prop + game line pair (`r2_k85_pair_player_game`) | 3320 | 0.7849 | 0.8034 | +0.29pp | 0.8822 | 1.0000 | 2/2 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Kalshi within-game player prop + game line pair, same side (`r2_k85_pair_player_game_same_side`) | 2198 | 0.7998 | 0.8086 | +1.15pp | 0.6884 | 1.0000 | 2/2 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Kalshi within-game player prop + game line pair, mixed sides (`r2_k85_pair_player_game_mixed_side`) | 1122 | 0.7558 | 0.7934 | -1.40pp | 0.6319 | 1.0000 | 2/2 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Kalshi all within-game pairs, both asks 90-95c (`r2_k85_pair_same_game_all_90_95`) | 2832 | 0.8355 | 0.8500 | +0.52pp | 0.7667 | 1.0000 | 3/3 | 0 | – | – | NOT CONFIRMED (BH fail) |
| Kalshi cross-game NHL pair baseline (sampled, all leg types) (`r2_k85_pair_cross_game_all_baseline`) | 87732 | 0.7968 | 0.8032 | -0.01pp | 0.9830 | 1.0000 | 2/3 | 0 | – | – | NOT CONFIRMED (BH fail) |

### FS historical (15; book_contract only; correlation/outcomes only; no holdout)
| Rule (id) | Disc n | Disc hit | Disc price | Effect (pp) | p | q_BH | Folds | Hold n | Hold hit | Hold price | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| FS main YES: same-player diff-market pair both-hit vs player-season-market empirical q product (prior 012 obs, new null) (`r2_fs_yes_same_player_diff_market_player_baseline`) | 3069 | 0.2568 | 0.2798 | +2.49pp | 0.0012 | 0.0085 | 3/3 | 0 | – | – | INCONCLUSIVE (no holdout coverage in extract) |
| FS main both sides: same-player diff-market same-side pair both-hit vs player-season-market-side q product (`r2_fs_main_same_player_diff_market_same_side_player_baseline`) | 6138 | 0.2859 | 0.2839 | +2.75pp | 1.2e-11 | 1.2e-10 | 3/3 | 0 | – | – | INCONCLUSIVE (no holdout coverage in extract) |
| FS main NO side: same-player diff-market pair both-hit vs player-season-market-side q product (`r2_fs_main_same_player_diff_market_no_side`) | 3069 | 0.3151 | 0.2880 | +3.00pp | 0.0002 | 0.0013 | 3/3 | 0 | – | – | INCONCLUSIVE (no holdout coverage in extract) |
| FS main both sides: same-player diff-market mixed-side pair both-hit vs player-season-market-side q product (`r2_fs_main_same_player_diff_market_mixed_side`) | 6138 | 0.2141 | 0.2849 | -2.75pp | 1.2e-11 | 1.2e-10 | 3/3 | 0 | – | – | INCONCLUSIVE (no holdout coverage in extract) |
| FS main both sides: same-player diff-market same-side pair both-hit vs product of de-vigged fair (`r2_fs_main_same_player_diff_market_same_side_vs_fair`) | 6138 | 0.2859 | 0.2839 | +3.64pp | 7.7e-18 | 9.8e-17 | 3/3 | 0 | – | – | INCONCLUSIVE (no holdout coverage in extract) |
| FS main both sides: same-player same-market YES+NO pair (structural negative control) (`r2_fs_main_same_player_same_market_opp_side`) | 7899 | 0.0000 | 0.2757 | -24.86pp | 0 | 0 | 3/3 | 0 | – | – | INCONCLUSIVE (no holdout coverage in extract) |
| FS main both sides: same-game diff-player pair both-hit vs player-season-market-side q product (all sides) (`r2_fs_main_same_game_diff_player_player_baseline_all`) | 413468 | 0.2500 | 0.2843 | -0.00pp | 0 | 0 | 3/3 | 0 | – | – | INCONCLUSIVE (no holdout coverage in extract) |
| FS main both sides: same-game diff-player same-side pair both-hit vs player-season-market-side q product (`r2_fs_main_same_game_diff_player_same_side_player_baseline`) | 206734 | 0.2550 | 0.2845 | +0.30pp | 0.0095 | 0.0495 | 3/3 | 0 | – | – | INCONCLUSIVE (no holdout coverage in extract) |
| FS main both sides: same-game diff-player mixed-side pair both-hit vs player-season-market-side q product (`r2_fs_main_same_game_diff_player_mixed_side_player_baseline`) | 206734 | 0.2450 | 0.2842 | -0.30pp | 0.0095 | 0.0495 | 3/3 | 0 | – | – | INCONCLUSIVE (no holdout coverage in extract) |
| FS alt lines: nested same-player same-market same-side pair both-hit vs pooled empirical independence (`r2_fs_alt_nested_same_player_same_market_same_side`) | 2252 | 0.3353 | 0.2778 | +8.53pp | 3.3e-29 | 5.8e-28 | 3/3 | 0 | – | – | INCONCLUSIVE (no holdout coverage in extract) |
| FS alt lines: nested same-player same-market same-side YES pair both-hit vs pooled empirical independence (`r2_fs_alt_nested_same_player_same_market_same_side_yes`) | 1126 | 0.2353 | 0.1946 | +7.78pp | 3.2e-09 | 2.8e-08 | 3/3 | 0 | – | – | INCONCLUSIVE (no holdout coverage in extract) |
| FS alt lines: nested same-player same-market same-side NO pair both-hit vs pooled empirical independence (`r2_fs_alt_nested_same_player_same_market_same_side_no`) | 1126 | 0.4352 | 0.3610 | +7.78pp | 3.1e-06 | 2.5e-05 | 3/3 | 0 | – | – | INCONCLUSIVE (no holdout coverage in extract) |
| FS alt lines: same-player same-market opposite-side pair both-hit vs pooled empirical independence (`r2_fs_alt_nested_same_player_same_market_opp_side`) | 4504 | 0.0824 | 0.2676 | -15.76pp | 0 | 0 | 3/3 | 0 | – | – | INCONCLUSIVE (no holdout coverage in extract) |
| FS alt lines: same-player same-market opposite-side different-line pair both-hit vs pooled empirical independence (`r2_fs_alt_nested_same_player_same_market_opp_side_diff_line`) | 2252 | 0.1647 | 0.2911 | -7.53pp | 3.9e-23 | 5.8e-22 | 3/3 | 0 | – | – | INCONCLUSIVE (no holdout coverage in extract) |
| FS alt lines: same-player same-market opposite-side same-line pair (structural negative control) (`r2_fs_alt_nested_same_player_same_market_opp_side_same_line`) | 2252 | 0.0000 | 0.2441 | -24.00pp | 0 | 0 | 3/3 | 0 | – | – | INCONCLUSIVE (no holdout coverage in extract) |

## Limits and guards

- **NHL only**; no sports pooled. Holdout untouched during design/tuning; frozen rules scored once.
- **No synthetic-ask / zero-vig claims:** FS `translated_main_fair` is not used for ROI/EDGE; FS `price_source=book_contract` and no real-vig consensus is available here. Kalshi prices are real extracted asks, but pair `price_prod` is an independence benchmark, not an actual combo quote. No maker-priced ROI/EDGE claim (maker simulator not applicable).
- **No single-date real_kalshi_combos claims; no box-score joins; ET slate-date handling; no UTC `[:10]` slicing.** We used the provided derived extracts only.
- **Holdout scarcity:** real holdout has only 2 dates (Dec 28–29, 2026) and 62 legs / 18 tickets; Kalshi and FS extracts have no holdout dates. FS main band lacks 80–95c legs; FS alt fair max is 0.838. Therefore FS/Kalshi candidates are INCONCLUSIVE even when discovery BH passes.
- **No DB access; no writes to etc; no trades; no git commit/push; no secrets; no deletion of shared inputs or other studies' files.**
- **Compute/disk:** local Python lightweight; no compute-plane offload needed. Outputs compacted to ~448 KB (no prediction dumps): result JSON 172K, ledger JSONL 138K, ledger CSV 27K, script, run log.
- **No-overwrite guard:** target report path was not git-tracked and did not exist; written as new versioned file `00_FBQ-GB200-012-R2_nhl_D_correl.md`. Existing `GB200-012.md` (mislabeled NBA live-state content) was left untouched and not modified.

## Artifacts

- Script: `research/freebuff_runs/gb200_012_r2_nhl_d_corr_work/analyze_d_corr_nhl_r2.py`
- Results: `research/freebuff_runs/gb200_012_r2_nhl_d_corr_work/d_corr_r2_result.json`
- Ledger: `research/freebuff_runs/gb200_012_r2_nhl_d_corr_work/d_corr_r2_ledger.jsonl` and `.csv`
- Run log: `research/freebuff_runs/gb200_012_r2_nhl_d_corr_work/run.log`
- Report builder: `research/freebuff_runs/gb200_012_r2_nhl_d_corr_work/make_report_r2.py`
