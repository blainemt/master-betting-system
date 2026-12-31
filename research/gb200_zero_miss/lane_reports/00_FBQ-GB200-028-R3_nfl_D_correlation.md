# 00_FBQ-GB200-028-R3 — NFL D_correlation (Refill Pass 3)

**Report ID:** `00_FBQ-GB200-028-R3_nfl_D_correlation`
**Lane:** GB200-028 (NFL D_correlation) · **Refill pass 3** · **Sport:** NFL only — never pooled with other sports
**Date:** 2026-12-30 PT
**Status:** Research only. No bets, no orders, no DB access/writes, no live-system edits, no git commit/push.
**Prior work read:** `lane_reports/GB200-028.md` (pass 1, 250 variants), `lane_reports/00_FBQ-GB200-028-R2_nfl_D_correlation.md` (pass 2, 75 variants), sibling D_correlation R3 reports (`00_FBQ-GB200-004-R3_nba_D_correlation.md`, `00_FBQ-GB200-012-R3_nhl_D_correl.md`), NFL lane reports `GB200-026-R1/R2`, `GB200-027.md`, `GB200-027-R2.md`, `GB200-029_refill1.md`, and sweep ledgers `outputs/leg_filter_scan_nfl.csv`, `outputs/leg_filter_stability_discovery.csv`, `outputs/leg_filter_eval.json`, `outputs/wave9_16/summary.json`, and the NFL runpod wave T1–T7 ledgers (checked so no variant repeats an identical tested rule).
**Compute:** Offloaded to Runpod via the automatic fleet router (provider=runpod, 8 GB; job wall 198 s, total 214 s, estimated cost $0.0499; batch_id `bfce171f90b54ae5b8517f897001a463`; Runpod used first per CoS-108). Script `research/freebuff_runs/gb200_028_r3_work/analyze_r3.py`; prep `prep_extract_r3.py`; compact results `out/gb200_028_r3_ledger.csv` / `.jsonl`, `out/gb200_028_r3_result.json`; report generator `make_report_r3.py`; `agent37_run.log`.

## Summary

- **Variant count.** **103 NEW tested variants** (no identical R1/R2/wave test repeated). Ledger has **118 rows**: 103 tested, 11 small-cell/untested (`INCONCLUSIVE`), 1 R2 replication anchor, 3 descriptive posted-price checks. **BH q=0.10 passes 4/103**; **Bonferroni 0.10/103=0.000971 passes 2**, **0.05/103=0.000485 passes 2**. Verdicts: **2 CONFIRMED (both sign-only, 1-date receipt holdout) / 101 NOT CONFIRMED / 11 INCONCLUSIVE / 3 DESCRIPTIVE / 1 ANCHOR**. Cumulative GB200-028 lane variants: **250 (R1) + 75 (R2) + 103 (R3) = 428**.
- **Same-game different-player correlation is independence, including new team/role/alt/triple splits.** New FS historical splits (team inferred per season from schedule gids; 96.96% row coverage): same-team diff-player same-side main **−0.21pp** (n=197,786, phi −0.008, p=0.065, folds 2/3), alt **−0.27pp** (n=447,298, phi −0.009, p=0.045, folds 3/3); opponent diff-player same-side main **+0.05pp**, alt **−0.01pp**; all **BH fail**. Role pairs are tiny: main same-team RB-WR **−0.42pp** (p=0.040), RB-RB **−0.80pp** (p=0.053), alt WR-WR **−0.79pp** (p=0.039) — all BH fail (q≥0.224) and 2/3 or 3/3 folds. Alt 3-leg triples: same-team **−0.77pp** (n=443,206, p=0.015, BH fail), mixed-team **+0.06pp**. Kalshi 85-95: same-game diff-player opp-side **+1.74 to +2.35pp** (n=17k–38k, p=0.15–0.27, BH fail); cross-stat same-side **−0.11pp** (n=71,649, p=0.94); same-team/opponent same-side 90-95 **−1.27 / −1.41pp** (p=0.36/0.31). Preholdout Dec 6-27: opponent same-side **−0.31pp** (p=0.96), cross-stat same-side **−0.28pp** (p=0.96), same-game diff-player triples **+1.85pp** (n=122,315, p=0.75). Real-ticket **ticket-level joint all-hit vs product of leg prices** is negative across all multi-leg tickets (**−7.97pp**, n=95, p=0.068; same-game only **−14.70pp**, n=42, p=0.036, folds 3/3, BH fail q=0.224; cross-game **−2.63pp**, n=53, p=0.63) — the deviation is not specific to same-game correlation and is not confirmed.
- **Same-player / nested-line correlation is strong and structural, not a per-leg edge.** NEW Kalshi game-line nested structures replicate the nested-ladder pattern: totals same-side pairs n=182, joint **90.11%** vs ask product **82.67%** (**+7.44pp**, phi 0.784, p=0.025, BH fail q=0.224, folds 1/1), gap>3 n=57 **+10.55pp** (p=0.0026, BH pass q=0.068, folds 1/1); spreads same-team same-side n=529, joint **87.52%** vs **81.72%** (**+5.80pp**, phi 0.736, p=0.221, folds 1/1). But the joint equals the harder leg's hit on **100% of pairs** (identity gap 0), and joint vs harder-leg ask is **+1.59pp** (totals, p=0.63) / **−0.83pp** (spreads, p=0.86) — the binding leg's own ask is near-joint; product pricing is the wrong benchmark for monotone nesting. No holdout (Kalshi extract ends 2026-12-26) and folds fail -> **NOT CONFIRMED**. Kalshi same-player diff-stat pair rec×rush same-side **−3.99pp** (n=2,088, p=0.072, folds 3/3) and opp-side **+3.67pp** (n=593, p=0.124, 2/3), all BH fail.
- **R2 Kalshi same-player nested-ladder red-team:** R2 base spss nested rule (n=3,366 pairs, 69 games, 29 dates) has corr excess **+5.49pp**, top-date share **8.3%** (`2026-11-08`), top-game share **2.4%**, leave-one-date-out **+5.08 to +6.18pp**, **23/29** dates positive -> not a single-date artifact, but still **0 holdout rows** (Kalshi ends Dec 26) so remains **INCONCLUSIVE**, not confirmed.
- **Posted combo pricing treats correlated legs as independent — exactly.** For all NFL-involving receipt tickets with complete leg asks, `posted_mult × prod(side_ask)` has median **1.00000000** and max deviation **9.1e-5**: all **n=103**, same-game subset **n=75**, same-player subset **n=40**. There is **no correlation adjustment** in the posted multiple. **Actual fills are below that independent posted product**, and two NEW frozen subsets confirm the direction on the single-date holdout:
  - `r3:receipts:log_ratio_below_0_same_game_subset`: discovery **n=57**, mean log(fill/posted) **−1.211**, p=8.5e-11, BH q=8.7e-9, folds 3/3; holdout **n=27**, mean **−1.028** (same sign). **CONFIRMED (sign only; 1 date Dec 28)**.
  - `r3:receipts:log_ratio_below_0_same_player_subset`: discovery **n=34**, mean **−1.273**, p=1.6e-7, BH q=8.2e-6, folds 3/3; holdout **n=14**, mean **−1.346** (same sign). **CONFIRMED (sign only; 1 date Dec 28)**.
  - These confirm only that fills are discounted below the independent product; they are **not** a correlation-specific discount and carry **no ROI/EDGE claim**. New controlled pricing models all fail BH: same-game × log_n_legs interaction **−0.824** (p=0.029, q=0.224), `n_games` **−0.022** (p=0.051, q=0.224), same-game+same-player `has_same_game` **−0.495** (p=0.054, q=0.224), date-clustered `has_same_game` **−0.543** (p=0.105, q=0.265).
- **Red-team of R2's only CONFIRMED rule `r2:band_colleague_opponent` (real 80-95 band, anchor n=440, hit 0.8205, price 0.8751, edge −5.46pp, folds 3/3, holdout n=21 edge −0.90pp) does not support it as a correlation/incremental rule:**
  - Discovery baseline band edge **−4.42pp** (n=582); complement of the rule (`has_opponent==0`, n=142) edge **-1.17pp**; treated vs complement DID **−4.29pp** (p=0.287, folds 2/3). On holdout treated edge **−0.90pp** vs complement n=7 edge **-2.00pp** -> relative **+1.10pp (opposite sign)**.
  - Matched on date/mtype/side/5c price bin: paired residual **+9.33pp** (p=0.255, folds 1/3, opposite sign); within-ticket paired control **+8.90pp** (p=0.478, folds 2/3, opposite sign).
  - Discovery LOO by date is negative in **16/16** dates (−3.88 to −6.73pp), so the raw discovery edge is not one date, but it does not survive controlled/holdout comparison. New slice `r3:band_opponent_prot` is BH pass in discovery (n=96, edge −15.31pp, p=0.0026, folds 2/2) but **holdout n=16 edge +2.50pp (sign flip)** -> NOT CONFIRMED. All other opponent slices fail BH (q≥0.122) and most have no holdout rows.
  - Independent preholdout Dec 6-27 band baseline **630 legs, hit 0.8032, price 0.8913, edge -8.81pp**; opponent-partner n=610 edge **−8.80pp**, complement n=20; **relative DID −0.05pp (p=0.997, folds 2/3)**; teammate DID −1.42pp (p=0.79). Colleague-opponent presence adds **zero** incremental information on the independent extract — its edge is entirely the band's overpricing.
  - **Conclusion:** R2's `r2:band_colleague_opponent` is **NOT CONFIRMED as a correlation-specific/incremental rule** on R3 red-team. It is a slice of the persistently overpriced 80-95 band; at most a weak AVOID flag, not a certified edge.
- **80-95% per-leg accuracy (priority): no new confirmed positive KEEP rule for NFL.** Real_distinct band baseline discovery **582 legs / 68 games, hit 82.99% vs price 87.41% (−4.42pp)**; holdout **28 legs / 1 game, hit 89.29% vs price 90.46% (−1.18pp)**. Preholdout band baseline **630 legs / 15 games / 5 dates, hit 80.32% vs price 89.13% (−8.81pp)**. New Kalshi per-leg variants are all near zero and BH fail: nested same-player partner 90-95 **−0.64pp** (n=2,496, p=0.40), same-player diff-stat opp partner **+1.05pp** (n=746, p=0.41), partner ask >/< own **−0.19 / −0.40pp** (n=5,146 / 5,490), ≥5 same-game legs **−0.22pp** (n=5,906). Historical FS correlation does not create a per-leg edge. Measured progress toward 75%+ main-line accuracy: band hit rates are 80–89% but remain **below** real asks; no new frozen rule is confirmed.
- **Holdout limits.** `real_distinct` holdout = **31 legs / 28 in band / 12 tickets / 1 game (26DEC28NYGDET, 2026-12-28)**; receipt holdout = **30 tickets on 2026-12-28, 0 NFL on 2026-12-29**; FS historical ends 2026-01-04, Kalshi 85-95 ends 2026-12-26, preholdout ends 2026-12-27 -> **zero holdout rows** in those three universes. All holdout confirmations here are sign-only across one game/date and are weak.

## Data and method

- **Sport:** NFL only. Derived extracts read-only; no database opens/writes. Inputs: `real_distinct_legs.parquet` NFL **985 legs** (discovery 954 / 18 dates; band discovery 582, holdout 28), `fs_parlay_legs.parquet` NFL **82,076 legs** (32,792 main / 49,284 alt; 3 seasons 2023-24..2025-26; no Dec-28+ rows), `kalshi_legs_85_95.csv.gz` NFL **5,910 legs / 111 games / 41 dates** (2026-09-27..2026-12-26; no holdout), `real_legs_preholdout.jsonl` NFL **859 legs / 85 tickets / 8 dates** (2026-12-06..2026-12-27; no holdout), `data/real_kalshi_combos.jsonl` NFL receipts **112 posted-multiple tickets** (82 discovery 2026-11-21..12-27 / 30 holdout 2026-12-28; 0 on 12-29).
- **New R3 methods (not repeated from R1/R2):** FS player-team inferred per season from schedule gid team codes (team/opponent and role-pair splits, alt lines, alt rec-yds triples); Kalshi game-line nested total/spread parsing (`KXNFLTOTAL-*`, `KXNFLSPREAD-<TEAM><line>`), NEW same-player diff-stat pair-type splits, same-game diff-player opp-side/cross-stat/90-95 splits, new correlation-partner per-leg features; real_distinct R2-rule concentration/LOO/matched/within-ticket/DID red-team, 18 new 80-95 rule slices, and ticket-level all-hit-vs-price-product tests; preholdout independent opponent/teammate replication + event-level triples + new pair/leg rules; receipts posted-product subset checks, interaction OLS, date-clustered OLS, and subset mean tests.
- **Inference:** cluster-robust p by game (pairs/legs/tickets by game), ticket (within-ticket paired), game/event (preholdout pairs/triples); receipt OLS plain (plus one date-clustered variant). Folds: 3 seasons (FS), 3 chronological date folds by discovery rows (Kalshi real preholdout; receipt subsets 3 date folds); no holdout used for tuning. BH q=0.10 and Bonferroni over all finite-p new tested variants. Discovery-qualified requires n/game minimums + BH pass + ≥2/2 same-sign folds (receipt regressions use BH+n minimum, no fold requirement). Holdout scored **once** on frozen discovery-qualified rules only; CONFIRMED requires holdout n≥10 and same sign.
- **Guardrails:** NFL only; no pooling; no synthetic-ask ROI/EDGE claims; `fs_parlay_legs` `fair` used only as an independence baseline (real-vig main, ~0.50 alt); no maker-fill claims; no UTC timestamp slicing (provided slate/placed dates used); no live-system or DB edits; no existing report overwritten (target report checked not git-tracked and absent before creation).

## Candidate filters and test results

Edge is in probability points (`hit − price`) for pair/leg/ticket rules; for receipt rows edge is mean log-ratio or OLS coefficient (log units); DID rows report the treated-minus-control edge difference (pp). `n/a` = not available/not scored. Holdout columns are filled only for frozen discovery-qualified rules; the R2 anchor is shown for reference.

### A. Real-ticket 80-95 band filters and ticket-level tests (`real_distinct`, NFL)
Anchor `r2:band_colleague_opponent` is R2 replication, excluded from R3 BH family. Ticket-joint rows are one observation per ticket (all-hit minus product of leg prices).
| Sport | Rule | Disc n | Disc hit | Disc price | Disc edge | Fold stability | Hold n | Hold hit | Hold price | Hold edge | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NFL | r3:band_opponent_prot | 96 | 0.7292 | 0.8823 | -15.31pp | 2/2 | 16 | 0.9375 | 0.9125 | +2.50pp | NOT CONFIRMED |
| NFL | r3:band_opponent_props | 413 | 0.8184 | 0.8755 | -5.71pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:band_opponent_side_yes | 152 | 0.7566 | 0.8718 | -11.52pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r2:band_colleague_opponent | 440 | 0.8205 | 0.8751 | -5.46pp | 3/3 | 21 | 0.9048 | 0.9138 | -0.90pp | ANCHOR |
| NFL | r3:band_opponent_ge2_colleagues | 382 | 0.8194 | 0.8756 | -5.62pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:band_opponent_pregame | 408 | 0.8186 | 0.8748 | -5.62pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:band_opponent_and_teammate | 336 | 0.8244 | 0.8768 | -5.24pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:band_opponent_price_80_85 | 125 | 0.7440 | 0.8214 | -7.74pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:ticket:same_game_only | 42 | 0.3333 | 0.4803 | -14.70pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:ticket:same_game_all_band | 20 | 0.4000 | 0.6094 | -20.94pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:ticket:same_player_present | 16 | 0.1250 | 0.3178 | -19.28pp | 2/2 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:band_opponent_only_not_teammate | 104 | 0.8077 | 0.8695 | -6.18pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:ticket:all_multi_leg | 95 | 0.2737 | 0.3534 | -7.97pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:band_opponent_diff_player_same_side | 311 | 0.8328 | 0.8782 | -4.54pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:band_opponent_price_85_90 | 154 | 0.7987 | 0.8701 | -7.14pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:ticket:all_band_80_95 | 38 | 0.3947 | 0.5297 | -13.50pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:ticket:same_game_props_only | 26 | 0.3077 | 0.4711 | -16.34pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:band_opponent_not_prot | 344 | 0.8459 | 0.8731 | -2.72pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:band_opponent_side_no | 288 | 0.8542 | 0.8768 | -2.27pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:band_opponent_same_stat | 312 | 0.8397 | 0.8762 | -3.64pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:band_opponent_diff_player_opp_side | 112 | 0.7768 | 0.8658 | -8.90pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:band_opponent_matched_strata_diff | 182 | n/a | n/a | +9.33pp | 1/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:band_opponent_vs_band_rest_DID | 582 | n/a | n/a | -4.29pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:band_opponent_live | 32 | 0.8438 | 0.8784 | -3.47pp | 1/2 | n/a | n/a | n/a | n/a | INCONCLUSIVE |
| NFL | r3:band_teammate_only_not_opponent | 67 | 0.8209 | 0.8601 | -3.93pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:band_opponent_price_90_95 | 161 | 0.9006 | 0.9216 | -2.09pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:band_opponent_within_ticket_diff | 213 | n/a | n/a | +8.90pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:ticket:cross_game | 53 | 0.2264 | 0.2528 | -2.63pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:band_opponent_game_markets | 27 | 0.8519 | 0.8685 | -1.67pp | 2/2 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:band_teammate_vs_band_rest_DID | 582 | n/a | n/a | +0.55pp | 1/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |

### B. Independent preholdout replication (`real_legs_preholdout`, Dec 6-27, 2026; NFL)
No holdout rows in this extract (ends 2026-12-27). Band baseline: n=630, hit 0.8032, price 0.8912, edge -8.81pp (15 games / 5 dates).
| Sport | Rule | Disc n | Disc hit | Disc price | Disc edge | Fold stability | Hold n | Hold hit | Hold price | Hold edge | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NFL | r3:preleg:band_opponent_props | 527 | 0.7989 | 0.8922 | -9.33pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:preleg:band_opponent_partner | 610 | 0.8033 | 0.8913 | -8.80pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:preleg:band_opponent_price90 | 313 | 0.8466 | 0.9130 | -6.64pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:preleg:band_opponent_only_not_teammate | 62 | 0.8065 | 0.8919 | -8.55pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:preleg:band_opponent_diff_player_same_side | 530 | 0.8245 | 0.8928 | -6.83pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:pre:opponent_diff_player_opp_side | 425 | 0.5671 | 0.7550 | -18.80pp | 2/3 | n/a | n/a | n/a | n/a | INCONCLUSIVE |
| NFL | r3:pre:same_game_cross_stat_opp_side | 672 | 0.6176 | 0.7512 | -13.37pp | 2/3 | n/a | n/a | n/a | n/a | INCONCLUSIVE |
| NFL | r3:preleg:band_teammate_only_not_opponent | 6 | 0.6667 | 0.8850 | -21.83pp | 0/0 | n/a | n/a | n/a | n/a | INCONCLUSIVE |
| NFL | r3:pre:same_team_diff_player_opp_side | 400 | 0.6200 | 0.7370 | -11.70pp | 2/3 | n/a | n/a | n/a | n/a | INCONCLUSIVE |
| NFL | r3:pre:tri_same_game_diff_player_same_side | 122315 | 0.6873 | 0.6688 | +1.85pp | 1/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:preleg:band_teammate_vs_band_rest_DID | 630 | n/a | n/a | -1.42pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:pre:pair_both_band_same_game_diff_player_same_side | 2929 | 0.7986 | 0.8080 | -0.94pp | 1/3 | n/a | n/a | n/a | n/a | INCONCLUSIVE |
| NFL | r3:pre:same_game_diff_player_same_side_price90 | 1472 | 0.8553 | 0.8482 | +0.71pp | 2/3 | n/a | n/a | n/a | n/a | INCONCLUSIVE |
| NFL | r3:preleg:band_opponent_not_prot | 306 | 0.8889 | 0.8919 | -0.30pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:pre:opponent_diff_player_same_side | 1737 | 0.7904 | 0.7936 | -0.31pp | 1/3 | n/a | n/a | n/a | n/a | INCONCLUSIVE |
| NFL | r3:pre:tri_same_game_diff_player_cross_stat_same_side | 100679 | 0.6688 | 0.6661 | +0.27pp | 1/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:pre:same_game_cross_stat_same_side | 1862 | 0.7889 | 0.7917 | -0.28pp | 2/3 | n/a | n/a | n/a | n/a | INCONCLUSIVE |
| NFL | r3:preleg:band_opponent_vs_band_rest_DID | 630 | n/a | n/a | -0.05pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |

### C. Combo receipts pricing (`real_kalshi_combos`, NFL-involving tickets)
Posted-product checks are descriptive (median of posted_mult × prod(side_ask), target 1.0). Regression/subset edges are log(fill_mult/posted_mult); negative = fills below posted.
| Sport | Rule | Disc n | Disc hit | Disc price | Disc edge | Fold stability | Hold n | Hold hit | Hold price | Hold edge | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NFL | r3:receipts:log_ratio_below_0_same_game_subset | 57 | n/a | n/a | -1.211 | 3/3 | 27 | n/a | n/a | -1.028 | CONFIRMED |
| NFL | r3:receipts:log_ratio_below_0_same_player_subset | 34 | n/a | n/a | -1.273 | 3/3 | 14 | n/a | n/a | -1.346 | CONFIRMED |
| NFL | r3:receipts:OLS_log_ratio:log_n_legs+has_same_game+sg_x_logn | 82 | n/a | n/a | -0.824 | n/a | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:receipts:OLS_log_ratio:log_n_legs+has_same_game+n_games | 82 | n/a | n/a | -0.022 | n/a | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:receipts:OLS_log_ratio:log_n_legs+has_same_game+has_same_player | 82 | n/a | n/a | -0.495 | n/a | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:receipts:OLS_date_cluster:log_n_legs+has_same_game | 82 | n/a | n/a | -0.543 | n/a | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:receipts:OLS_log_ratio:log_n_legs+frac_nfl | 82 | n/a | n/a | -0.550 | n/a | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:receipts:OLS_log_ratio:log_n_legs+has_same_player+sp_x_logn | 82 | n/a | n/a | -0.230 | n/a | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:receipts:OLS_log_ratio:log_n_legs+n_games | 82 | n/a | n/a | -0.005 | n/a | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:receipts:OLS_log_ratio:log_n_legs+sg_share+sgshare_x_logn | 82 | n/a | n/a | -0.095 | n/a | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:receipts:posted_independent_product_all_anchor | 103 | n/a | n/a | +1.000 | n/a | n/a | n/a | n/a | n/a | DESCRIPTIVE |
| NFL | r3:receipts:posted_independent_product_same_game_subset | 75 | n/a | n/a | +1.000 | n/a | n/a | n/a | n/a | n/a | DESCRIPTIVE |
| NFL | r3:receipts:posted_independent_product_same_player_subset | 40 | n/a | n/a | +1.000 | n/a | n/a | n/a | n/a | n/a | DESCRIPTIVE |

### D. Kalshi 85-95 correlation and per-leg variants (`kalshi_legs_85_95`, NFL)
No holdout rows (extract ends 2026-12-26). Nested-vs-harder rows compare joint hit to the harder leg ask; nested identity gap is 0.00000.
| Sport | Rule | Disc n | Disc hit | Disc price | Disc edge | Fold stability | Hold n | Hold hit | Hold price | Hold edge | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NFL | r3:k85:pair_spread_cross_team_opp_side | 14 | 1.0000 | 0.8333 | +16.67pp | 1/1 | n/a | n/a | n/a | n/a | INCONCLUSIVE |
| NFL | r3:k85:pair_total_nested_same_side_gap_gt3 | 57 | 0.9298 | 0.8243 | +10.55pp | 1/1 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85:pair_total_nested_same_side | 182 | 0.9011 | 0.8267 | +7.44pp | 1/1 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85:pair_same_player_diff_stat_same_side_rec_rush | 2088 | 0.7869 | 0.8268 | -3.99pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85:pair_total_nested_same_side_gap_le3 | 125 | 0.8880 | 0.8278 | +6.02pp | 1/1 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85:pair_same_player_diff_stat_opp_side | 593 | 0.8347 | 0.7980 | +3.67pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85:pair_same_game_diff_player_cross_stat_opp_side | 18933 | 0.8241 | 0.8006 | +2.35pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85:pair_same_team_diff_player_opp_side | 17178 | 0.8206 | 0.8009 | +1.97pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85:pair_spread_nested_same_team_same_side_gap_le1 | 126 | 0.8730 | 0.8120 | +6.10pp | 1/1 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85:pair_spread_nested_same_team_same_side | 529 | 0.8752 | 0.8172 | +5.80pp | 1/1 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85:pair_same_player_diff_stat_same_side_no | 2645 | 0.8023 | 0.8273 | -2.50pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85:pair_same_game_diff_player_opp_side | 38395 | 0.8196 | 0.8014 | +1.82pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85:pair_spread_nested_same_team_same_side_gap_ge2 | 403 | 0.8759 | 0.8189 | +5.71pp | 1/1 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85:pair_opponent_diff_player_opp_side | 20231 | 0.8182 | 0.8009 | +1.74pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85:pair_opponent_diff_player_same_side_90_95 | 29438 | 0.8541 | 0.8683 | -1.41pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85:pair_same_team_diff_player_same_side_90_95 | 26010 | 0.8556 | 0.8684 | -1.27pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85leg:nested_partner_90_95 | 2496 | 0.9267 | 0.9331 | -0.64pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85:pair_same_player_diff_stat_same_side_pass_rush | 575 | 0.8522 | 0.8269 | +2.52pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85leg:same_player_diff_stat_partner_opp_side | 746 | 0.9102 | 0.8997 | +1.05pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85leg:same_game_partner_ask_lt_own | 5490 | 0.9062 | 0.9102 | -0.40pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85leg:nested_same_player_partner_any | 4364 | 0.9040 | 0.9086 | -0.46pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85:pair_total_nested_vs_harder_ask | 182 | 0.9011 | 0.8852 | +1.59pp | 1/1 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85:pair_spread_same_team_opp_side | 14 | 0.7143 | 0.8042 | -8.99pp | 1/1 | n/a | n/a | n/a | n/a | INCONCLUSIVE |
| NFL | r3:k85leg:n_same_game_legs_ge5 | 5906 | 0.9038 | 0.9060 | -0.22pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85leg:same_game_partner_ask_gt_own | 5146 | 0.8976 | 0.8995 | -0.19pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85:pair_total_coherent_interval_yes_no | 255 | 0.8078 | 0.8226 | -1.48pp | 1/1 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85:pair_spread_nested_vs_harder_ask | 529 | 0.8752 | 0.8835 | -0.83pp | 1/1 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85:pair_spread_cross_team_same_side | 426 | 0.7981 | 0.8069 | -0.88pp | 1/1 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:k85:pair_same_game_diff_player_cross_stat_same_side | 71649 | 0.8246 | 0.8258 | -0.11pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |

### E. Historical FS new structure tests (`fs_parlay_legs`, NFL, 3 seasons)
Fair-product independence baseline; no holdout rows in extract. Team inferred per season from schedule gids (96.96% row coverage).
| Sport | Rule | Disc n | Disc hit | Disc price | Disc edge | Fold stability | Hold n | Hold hit | Hold price | Hold edge | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NFL | r3:hist_alt:tri_same_team_diff_player_same_side_rec_yds | 443206 | 0.1180 | 0.1257 | -0.77pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_alt:same_team_diff_player_same_side_wr_wr | 62870 | 0.2425 | 0.2504 | -0.79pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_main:same_team_diff_player_same_side_rb_wr | 62742 | 0.2458 | 0.2500 | -0.42pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_alt:same_team_diff_player_same_side | 447298 | 0.2479 | 0.2506 | -0.27pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_alt:same_team_diff_player_opp_side | 447298 | 0.2521 | 0.2494 | +0.27pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_main:same_team_diff_player_same_side_rb_rb | 12324 | 0.2420 | 0.2500 | -0.80pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_alt:same_game_diff_player_same_side_altdist_diff | 688194 | 0.2489 | 0.2508 | -0.18pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_main:same_team_diff_player_opp_side | 197786 | 0.2520 | 0.2500 | +0.21pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_main:same_team_diff_player_same_side | 197786 | 0.2480 | 0.2500 | -0.21pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_alt:same_team_diff_player_same_market_same_side | 186170 | 0.2471 | 0.2506 | -0.34pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_alt:same_team_diff_player_same_side_rb_wr | 148200 | 0.2467 | 0.2506 | -0.38pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_main:same_team_diff_player_same_side_wr_wr | 28322 | 0.2455 | 0.2500 | -0.45pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_main:tri_same_team_diff_player_same_side_rec_yds | 48082 | 0.1210 | 0.1250 | -0.40pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_alt:opponent_diff_player_same_side_rb_rb | 61226 | 0.2453 | 0.2506 | -0.54pp | 3/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_main:tri_mixed_team_diff_player_same_side_rec_yds | 197572 | 0.1268 | 0.1250 | +0.18pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_main:opponent_diff_player_same_side_rb_rb | 24936 | 0.2481 | 0.2500 | -0.20pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_alt:same_game_diff_player_same_side_altdist_equal | 339378 | 0.2495 | 0.2502 | -0.06pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_main:same_team_diff_player_same_market_same_side | 69274 | 0.2491 | 0.2501 | -0.09pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_alt:same_team_diff_player_same_side_wr_te | 69374 | 0.2488 | 0.2506 | -0.18pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_main:opponent_diff_player_same_side | 226338 | 0.2505 | 0.2500 | +0.05pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_main:opponent_diff_player_opp_side | 226338 | 0.2495 | 0.2500 | -0.05pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_alt:tri_mixed_team_diff_player_same_side_rec_yds | 1951174 | 0.1262 | 0.1256 | +0.06pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_main:opponent_diff_player_same_market_same_side | 81868 | 0.2499 | 0.2501 | -0.02pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_alt:opponent_diff_player_same_market_same_side | 231736 | 0.2504 | 0.2505 | -0.01pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_alt:same_team_diff_player_same_side_rb_rb | 25442 | 0.2511 | 0.2507 | +0.04pp | 1/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_main:same_team_diff_player_same_side_wr_te | 34740 | 0.2499 | 0.2500 | -0.02pp | 1/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_alt:opponent_diff_player_same_side | 523668 | 0.2505 | 0.2506 | -0.01pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |
| NFL | r3:hist_alt:opponent_diff_player_opp_side | 523668 | 0.2495 | 0.2494 | +0.01pp | 2/3 | n/a | n/a | n/a | n/a | NOT CONFIRMED |


## Red-team detail (R2 candidates)

1. **`r2:band_colleague_opponent` (R2 CONFIRMED sign-only).** Anchor replication: discovery n=440, 53 games, hit 0.8205, price 0.8751, edge −5.46pp (p=0.0098, folds 3/3); holdout n=21, 1 game, hit 0.9048, price 0.9138, edge −0.90pp. New relative/composition tests:
   - Band baseline edge −4.42pp (n=582); complement edge −1.17pp (n=142). Treated-vs-complement DID −4.29pp (cluster p=0.287, folds 2/3); holdout relative +1.10pp (treated −0.90 vs complement −2.00, n=7) -> opposite sign.
   - Matched date/mtype/side/5c-price-bin control: paired residual +9.33pp (n=182, p=0.255, folds 1/3). Within-ticket paired control: +8.90pp (n=213, 30 tickets, p=0.478, folds 2/3). Both opposite sign to the raw discovery rule edge.
   - Concentration: 16 discovery dates; top date 2026-11-29 = 17.0% of rows; top ticket 9.1%; leave-one-date-out edge −6.73 to −3.88pp, negative in 16/16 dates. So the raw discovery sign is broad across dates, but relative/matched/holdout comparisons do not confirm it.
   - New slices: opponent_prot BH pass discovery (n=96, −15.31pp, p=0.0026, folds 2/2) but holdout n=16 +2.50pp sign flip -> NOT CONFIRMED; opponent_props n=413 −5.71pp (p=0.0064, folds 3/3, BH fail q=0.122); opponent_side_yes n=152 −11.52pp (p=0.0071, folds 3/3, q=0.122); opponent_price_80_85 n=125 −7.74pp (p=0.034, folds 3/3, q=0.224); opponent_price_90_95 n=161 −2.09pp (p=0.45, folds 2/3); opponent_side_no n=288 −2.27pp (p=0.17, folds 3/3). All fail BH or holdout.
   - Independent preholdout Dec 6-27: band baseline n=630 edge −8.81pp; opponent-partner n=610 edge −8.80pp, complement n=20; DID −0.05pp (p=0.997, folds 2/3); teammate DID −1.42pp (p=0.79). Opponent status adds no incremental edge over the band baseline.
2. **R2 Kalshi same-player nested ladder (`k85:spss_pass1_statfamily_anchor` / nested same-stat same-side).** Red-team on the 85-95 extract: n=3,366 pairs, 69 games, 29 dates, corr excess +5.49pp; top-date share 8.3%, top-game share 2.4%; leave-one-date-out +5.08 to +6.18pp; positive in 23/29 dates. Stable across dates, but 0 rows on/after 2026-12-28 -> remains INCONCLUSIVE (no holdout coverage). New Kalshi game-line nested totals/spreads confirm the same deterministic nesting structure, with the harder-leg ask near joint (totals +1.59pp, p=0.63; spreads −0.83pp, p=0.86) and folds 1/1 due to 39-game concentration -> NOT CONFIRMED.

## Multiple-testing ledger

- File: `research/freebuff_runs/gb200_028_r3_work/out/gb200_028_r3_ledger.csv` / `.jsonl` — **118 rows, 103 new tested variants** (1 R2 anchor, 3 descriptive, 11 small-cell/untested).
- New tested variants by universe: {"hist_new": 28, "real_distinct": 28, "kalshi85": 27, "real_preholdout": 10, "real_combo_receipts": 10}; by family: {"pair": 45, "per_leg": 29, "ticket_joint": 7, "pricing_regression": 7, "triple": 6, "per_leg_did": 4, "per_leg_paired": 2, "pricing_subset": 2, "pricing_regression_cluster": 1}.
- BH q=0.10 across the 103 new tested p-values: **4 pass**; Bonferroni 0.10/103=0.000971: **2 pass**; 0.05/103=0.000485: **2 pass**. Verdicts: **2 CONFIRMED / 101 NOT CONFIRMED / 11 INCONCLUSIVE / 3 DESCRIPTIVE / 1 ANCHOR**.
- The 4 BH passes: `r3:receipts:log_ratio_below_0_same_game_subset` (CONFIRMED sign-only), `r3:receipts:log_ratio_below_0_same_player_subset` (CONFIRMED sign-only), `r3:k85:pair_total_nested_same_side_gap_gt3` (NOT CONFIRMED, folds 1/1, no holdout), `r3:band_opponent_prot` (NOT CONFIRMED, holdout sign flip).
- Relevant earlier tests (R1 250, R2 75) were not re-counted as new; the single R2 rule replication anchor is excluded from BH.

## Interpretation and limits

1. **Correlation vs independence (NFL answer).** Same-game different-player legs are effectively independent across every new cut tested here: same-team vs opponent, role pairs, main vs alt lines, same-player vs diff-stat, 3-leg triples, preholdout tickets, and 85-95 Kalshi pairs. The small same-team prop correlations (e.g., WR-WR −0.79pp alt, RB-WR −0.42pp main) are tiny versus fair-product values, fail BH, and do not replicate on holdout. Same-player legs are strongly positively dependent, but the dependence is concentrated in monotone/nested ladders (same-player same-market/same-series, nested game totals/spreads), where the joint equals the harder-leg hit and the harder-leg ask is the right benchmark; product pricing understates the joint by construction and is not evidence that combos are mispriced. Same-player different-market pairs remain moderately positive/negative by side (Kalshi rec×rush −3.99pp same-side, +3.67pp opp-side, BH fail).
2. **Does combo pricing treat correlated legs as independent?** Posted combo multiples do: `posted_mult × prod(side_ask)` is exactly 1.000000 (max deviation 9.1e-5) for all complete-ask receipts, including same-game (n=75) and same-player (n=40) subsets. For same-game different-player legs that is empirically correct (independence). For nested ladders the product understates the joint, but the harder-leg ask is near-joint, so no correlation adjustment is needed to price the binding leg. Actual fills sit well below the posted independent product for same-game and same-player tickets (new subsets CONFIRMED sign-only on Dec 28 holdout), but new controlled models (leg-count interaction, n_games, same-game+same-player, date-clustered) all fail BH; a correlation-specific fill discount remains **NOT CONFIRMED**.
3. **Per-leg accuracy 80-95% (Blaine priority).** No new confirmed positive NFL rule. The real band is overpriced vs ask in both discovery (−4.42pp) and preholdout (−8.81pp) and slightly on the 1-game holdout (−1.18pp); Kalshi 85-95 per-leg variants are all near zero vs ask. The R2 colleague-opponent rule is mostly the band baseline; its relative effect flips sign on holdout, matched/within-ticket controls, and is zero on the independent preholdout extract. Treat colleague presence as at most a weak AVOID tag, not a certified edge. No per-leg KEEP rule is confirmed.
4. **What is confirmed in R3.** Only two receipt-fill subset signs: same-game tickets (discovery mean log ratio −1.211, holdout n=27 mean −1.028) and same-player tickets (discovery −1.273, holdout n=14 mean −1.346) fill below their posted independent product. Both holdouts are one date (2026-12-28) and reflect ticket-size/pricing/fee effects, not a correlation-specific edge; no ROI/EDGE claim is made.
5. **Holdout caution and limits.** Real-ticket holdout is 31 legs / 28 band legs / 12 tickets / 1 game (DET-NYG); receipt holdout is 30 tickets on 1 date (0 NFL on Dec 29); Kalshi, FS and preholdout have zero rows on/after 2026-12-28. Sign-only confirmations across one game are weak. Kalshi game-line nested pairs exist only on 39 games concentrated in one date fold, so fold stability is 1/1 and they cannot be confirmed without more dates/holdout. Real_distinct `live` slices are tiny (n=32, 3 games) and untested. FS alt `fair` is ~0.50 and used only as an independence baseline. Ticket-level joint prices multiply leg asks and ignore ticket-level fee/vig structure; interpret ticket edges as descriptive calibration, not tradeable ROI. BH/Bonferroni over 103 new variants follows the pass-1/pass-2 convention and does not re-adjust the cumulative 428-variant lane family.
6. **Guardrails:** NFL only; derived extracts read-only; no DB opens; no synthetic-ask ROI/EDGE claims; no maker-fill claims; no new holdout tuning; no over-writing of prior reports. Disk hygiene: only script, compact ledger/JSON, report generator, prep script, and logs remain; no raw prediction dumps created (compact input copies removed after run).
