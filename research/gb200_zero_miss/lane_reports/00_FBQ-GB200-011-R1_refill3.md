# 00_FBQ-GB200-011-R1 — NHL C_frontier refill-3: two-sided price-window & feature-gated variants

**Lane:** 00_FBQ-GB200-011-R1 (`C_frontier`, NHL only) · **Refill pass 3** · **Date:** 2026-12-30 PT · **Research only — no bets, no orders, no DB writes, no live changes, no git operations.**

New versioned report; the existing `GB200-011.md`, `GB200-011_refill1.md`, `00_FBQ-GB200-011-R1.md`, and all other lane reports were not modified. Scripts/intermediates: `research/freebuff_runs/gb200_011_r1b_work/`.

## Summary

- **Scope (NEW variants only, none identical to prior GB200-011 passes):** prior passes tested 270 (`floor_topk`, bands, Kalshi universe) + 100 (nodedup, modelfloor, wide bands, extended k) + 165 (edge-rank, agreement, market sets, adaptive payout, lowprice, odd k) = 535 variants. This pass tests **160 new variants**: `feature_floor_topk` 87 (feature-gated pools: `rest>=3`, `b2b`, `opp_b2b`, `clean_mkt`, `lead>3` × price floor × k), `feature_adaptive` 10, `market_specific` 12 (`prop_goal`-only, `total`-only), `cap2_per_game` 15 (≤2 legs/game), `one_per_market` 12, `twosided_band` 12 (two-sided price windows), `agreement_clean` 12 (price AND model AND clean-market). **Variant count: 160** (cumulative GB200-011 family: 695).
- **Universe and split:** discovery = NHL `real_distinct_legs`, `is_holdout==0`, pregame (`live != True`): **1,263 legs / 27 dates / 186 games** (2026-10-28…2026-12-27). Holdout (frozen, scored once): **48 pregame legs / 2 dates (2026-12-28, 2026-12-29) / 17 games** (plus 14 live rows excluded as in prior passes).
- **Multiplicity:** **0/160 pass BH q=0.10** (best q = 1.00 after correction); **0/160 pass Bonferroni** (α = 0.000625; cumulative-family α = 0.000144). Only 2 cells have unadjusted p<0.05, both in the new two-sided band family.
- **Best new discovery cells (n≥10):**
  - **Two-sided band `[0.82, 0.90]`, top-k by price, max 1 leg/game, k=5:** **9/10 = 0.900**, mean implied 0.555, median payout **1.75x**, p_cons=0.0251, folds 3/3 edge+ (min fold P0 0.800), LOSO P0 range 0.889–1.000. **Holdout:** 16 legs hit 15/16 = 0.938 vs price 0.884 (edge +5.4pp); **2 holdout tickets, 1 hit** (P0 0.500, payout 1.82x). **Unadjusted only; not BH/Bonf; wider Kalshi universe does NOT replicate** (k=5 P0 0.484 vs implied 0.569). **INCONCLUSIVE.**
  - **Same band k=3:** **17/19 = 0.895**, mean implied 0.684, median payout **1.42x**, p_cons=0.0338, folds 3/3 edge+, min fold P0 0.714, LOSO P0 0.889–0.944. **Holdout:** leg edge +5.4pp; **2 tickets, both hit** (P0 1.000, payout 1.39x). Kalshi-universe k=3 P0 0.630 vs implied 0.716 (fails). **INCONCLUSIVE.**
  - **Band k=4:** 12/16 = 0.750, payout 1.56x, folds 3/3; holdout 2/2 hit. **INCONCLUSIVE.**
  - **`clean_mkt` (exclude spread/team_total/prop_ast/moneyline) floor 0.80/0.85:** discovery 19/0.842 at 1.31x (floor 0.80, k=3) and 14/0.857 at 1.27x (floor 0.85, k=3). Holdout leg pool is tiny (n=8) and **negative** (0.875 vs 0.935, −6.0pp) on 1 date; Kalshi-universe legs also negative (−0.84pp). **NOT CONFIRMED.**
  - **`agreement_clean` (price≥0.80 AND mp≥0.85 AND clean market) k=3:** 11/12 = 0.917 at 1.29x, folds 3/3, but **zero holdout legs have mp** (43/48 holdout legs lack mp) → untestable. **INCONCLUSIVE.**
- **Frontier answer (meaningful payout ≥1.25x, n≥10 discovery tickets, highest P0):** the new two-sided band `[0.82,0.90]` top-price k=3 gives **0.895 at 1.42x** (n=19), matching the prior best floor=0.90/k=4 (0.900 at 1.30x, n=10), while the k=5 cell gives **0.900 at 1.75x** (n=10). At ≥1.50x the band k=5 0.900 at 1.75x is the highest new cell; prior best was 0.727 at 1.60x (`adaptive_payout` floor 0.85). At ≥2.00x, `clean_mkt` floor 0.80 k=8 is 7/10 = 0.700 at 2.25x but failed holdout direction. **No new shape is confirmed.**
- **Priority 80–95% per-leg evidence (descriptive):** discovery leg-level gate scan shows **`opp_b2b` +4.5pp** (n=269; 0.892 vs 0.847; folds +6.6/+5.1/+1.5), **`b2b` +3.3pp** (n=252), **`clean_mkt & price≥0.85` +2.2pp** (n=685; all 3 folds positive), **`lead>3 & price≥0.85` +1.9pp** (n=466; all 3 folds positive), **two-sided `[0.82,0.90]` +2.5pp** (n=616; folds +3.4/+3.2/+0.8). Holdout feature gates are sparse (`opp_b2b` n=4, `b2b` n=6, `rest3` n=4) or negative (`clean_mkt` n=8, −6.0pp). No feature gate reaches n≥10 tickets on holdout.
- **Verdict counts (13 frozen candidate rows, 13 distinct rules):** INCONCLUSIVE=6, NOT CONFIRMED=7, **CONFIRMED=0**. Every candidate has <10 holdout tickets (max 2), so ticket-level confirmation is impossible on this 2-slate holdout.

## Candidate filters (frozen pre-holdout; scored once)

Discovery `n / hit / price` = slate tickets (hit = P(zero misses), price = mean implied ticket price). Holdout `n / hit / price` = pregame holdout legs in the rule pool (hit = leg hit fraction, price = mean real Kalshi leg price); holdout ticket counts are noted. Fold stability is discovery ticket-level (edge=hit−implied per fold; min fold P0 in parentheses).

| Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---|---|---:|---|
| NHL | two-sided price band `[0.82,0.90]`, top-k by price, dedup by game, k=3 | 19 / 0.895 / 0.6837 | 3/3 folds edge+ (F1 1.000, F2 0.714, F3 1.000); LOSO P0 0.889–0.944 | 16 / 0.938 / 0.8838 (2 tickets, 2 hit) | INCONCLUSIVE |
| NHL | two-sided price band `[0.82,0.90]`, top-k by price, dedup by game, k=5 | 10 / 0.900 / 0.5552 | 3/3 folds edge+ (min fold P0 0.800); LOSO P0 0.889–1.000 | 16 / 0.938 / 0.8838 (2 tickets, 1 hit) | INCONCLUSIVE |
| NHL | two-sided price band `[0.82,0.90]`, top-k by price, dedup by game, k=4 | 16 / 0.750 / 0.6172 | 3/3 folds edge+ (min fold P0 0.667) | 16 / 0.938 / 0.8838 (2 tickets, 2 hit) | INCONCLUSIVE |
| NHL | clean market set (excl. spread/team_total/prop_ast/moneyline), floor 0.85, top-k price, dedup, k=3 | 14 / 0.857 / 0.7957 | 2/3 folds edge+ (min fold P0 0.667) | 8 / 0.875 / 0.9350 (1 ticket, 1 hit) | NOT CONFIRMED |
| NHL | clean market set, floor 0.80, top-k price, dedup, k=3 | 19 / 0.842 / 0.7368 | 2/3 folds edge+ (min fold P0 0.714) | 8 / 0.875 / 0.9350 (1 ticket, 1 hit) | NOT CONFIRMED |
| NHL | clean market set, floor 0.80, top-k price, dedup, k=8 | 10 / 0.700 / 0.4509 | 3/3 folds edge+ (min fold P0 0.600) | 8 / 0.875 / 0.9350 (0 tickets) | NOT CONFIRMED |
| NHL | agreement: price≥0.80 AND mp≥0.85 AND clean market, top-k price, dedup, k=3 | 12 / 0.917 / 0.7753 | 3/3 folds edge+ (min fold P0 0.833) | 0 / NA / NA (mp missing) | INCONCLUSIVE |
| NHL | feature adaptive: lead>3h, floor 0.85, add price-rank legs until implied ≤0.80 (min2/max10), dedup | 11 / 0.818 / 0.7684 | 2/3 folds edge+ (min fold P0 0.500) | 32 / 0.969 / 0.9144 (2 tickets, 2 hit) | INCONCLUSIVE |
| NHL | cap ≤2 legs/game, floor 0.90, top-k price, k=4 | 11 / 0.818 / 0.7767 | 1/3 folds edge+ (min fold P0 0.750) | 32 / 0.938 / 0.9259 (2 tickets, 2 hit) | NOT CONFIRMED |
| NHL | one leg per market type, floor 0.80, top-k price, k=2, dedup game | 11 / 0.818 / 0.8101 | 2/3 folds edge+ (min fold P0 0.000) | 40 / 0.925 / 0.9143 (1 ticket, 1 hit) | NOT CONFIRMED |
| NHL | `feature_floor_topk` clean_mkt floor 0.80 k=4 (runner-up) | 17 / 0.765 / 0.6797 | 3/3 folds edge+ (min fold P0 0.714) | 8 / 0.875 / 0.9350 (1 ticket, 1 hit) | NOT CONFIRMED |
| NHL | `feature_floor_topk` clean_mkt floor 0.90 k=2 (n≥10 runner-up) | 12 / 1.000 / 0.8823 | 3/3 folds edge+ (min fold P0 1.000) | 8 / 0.875 / 0.9350 (1 ticket, 1 hit) | NOT CONFIRMED |
| NHL | `feature_floor_topk` lead>3h floor 0.85 k=3 (runner-up) | 10 / 0.800 / 0.7684 | 2/3 folds edge+ (min fold P0 0.667) | 32 / 0.969 / 0.9144 (2 tickets, 2 hit) | INCONCLUSIVE |

*Holdout ticket-level note:* every rule built at most **2** independent-slate holdout tickets (one per holdout date), far below the pre-set n≥10 confirmation gate. Two-sided-band rules built tickets on both dates; clean-market rules built 1 ticket on 2026-12-29 only; rules requiring model probabilities built 0 (mp present on 5/48 holdout legs, none in the clean/filtered pools). Holdout composition is still game-market-only (`team_total` 26, `spread` 14, `total` 8); no `prop_pts`/`prop_goal`/`prop_ast` legs exist on Dec 28–29.

## Red-team detail

- **Two-sided `[0.82,0.90]` window is the one genuinely new signal, but it fails the wider real-ask universe.** Discovery leg-level edge is +2.53pp (n=616, 150 games; folds +3.38/+3.18/+0.81pp) because it drops the negative-edge `<0.82` and `>0.90` price regions identified in the prior calibration table. Ticket P0 is high with stable LOSO jackknife (k=3 0.889–0.944; k=5 0.889–1.000) and holdout legs are 15/16 with price 0.884 (+5.4pp). However, on the independent **NHL Kalshi 85–95 universe** (2,203 legs / 51 dates; this rule's window is truncated to `[0.85,0.90]` there), leg edge is only **+0.16pp** (n=1,290) and tickets are **below implied**: k=3 P0 0.630 vs 0.716; k=5 0.484 vs 0.569. That is non-replication on a wider real-ask set; treat the real-ticket-leg window as a selection/composition effect, not a confirmed edge. The holdout itself has n=2 tickets, so it cannot confirm either.
- **Unadjusted p-values do not survive multiplicity.** k=5 p_cons=0.0251 and k=3 p_cons=0.0338 are the only p<0.05 cells in 160 variants; BH q=0.10 requires p≤0.000625 at rank 1, so **q=1.00 and 0/160 pass**. Bonferroni α=0.000625 also 0/160. No family-wise or cumulative-family claim is possible.
- **Feature-gated pools are too thin for ticket shapes.** `opp_b2b` (leg edge +4.48pp) and `b2b` (+3.27pp) have strong discovery leg-level lift, but per the max-1-per-game dedup and 27 dates they produce at most **4** and **7** discovery tickets respectively (no cell n≥10). They cannot be validated as ticket rules here. On holdout they have only 4 and 6 legs (both 100% hit, cluster p 0.028–0.100) — directionally positive, tiny n, no ticket test possible.
- **`clean_mkt` exclusion is not confirmed.** Dropping `spread/team_total/prop_ast/moneyline` gives +2.3pp discovery leg edge and lifts floor-0.85 shapes, but the holdout clean legs are only 8 on one date and went **0.875 vs 0.935 (edge −6.0pp)**; the Kalshi-universe analogue is −0.84pp on 1,883 legs. Discovery folds for the floor-0.85 k=3 ticket were 2/3 edge+ (F1 negative). Do not promote it.
- **`agreement_clean` is unbuildable on the holdout** because calibrated/model probability coverage collapses to 5/48 holdout legs and 0 in the clean pool. Its discovery 11/12 at 1.29x is not testable.
- **Model-free gates with directionally positive holdout legs remain unconfirmed:** `lead>3h` (adaptive 0.818 discovery at 1.30x; holdout 32 legs 0.969 vs 0.914, 2/2 tickets) and `cap≤2/game` (discovery folds only 1/3 edge+, so NOT CONFIRMED). `one_per_market` (k=2) is sparse and its Kalshi-universe tickets are below implied (0.794 vs 0.881).
- **Selection pattern holds across all four GB200-011 passes:** per-leg 80–95% legs taken **highest-price first, max one per game**, with a price window capped below ~0.90, consistently gives the best zero-miss-vs-payout frontier on discovery, but nothing survives multiple-testing or replicates with adequate holdout n. No CONFIRMED finding exists.

## Multiple-testing ledger and variant count

- **New variants: 160** — `feature_floor_topk` 87 + `feature_adaptive` 10 + `market_specific` 12 + `cap2_per_game` 15 + `one_per_market` 12 + `twosided_band` 12 + `agreement_clean` 12. 154 non-empty cells; 6 empty cells kept in family with p=1.
- **Ledger:** `r1b_ledger.jsonl` (160 rows; n_tickets, hits, P0, mean_implied, median_payout, edge, p_binom, p_t, p_cons, BH q, BH/Bonf flags, fold detail) and `r1b_frontier.csv`.
- **BH q=0.10:** 0/160 pass (min q = 1.00). **Bonferroni α=0.10/160=0.000625:** 0/160 pass. **Cumulative family (695):** α=0.000144, 0 pass.
- **Prior families not re-tested:** GB200-011 (270), GB200-011_refill1 (100), GB200-011-R1 refill-2 (165).
- **Frozen candidates:** 13 rules in `frozen_manifest_r1b.json`, including three pre-registered sensitivity cells (band k=3/k=4, clean_mkt floor 0.80 k=3) added before any holdout scoring. Holdout scored once in `holdout_r1b_scores.json`.

## Data, method and guardrails

- Ticket shape = per-leg pool filter (price floor / two-sided window / feature gate / clean-market set / market set / agreement) × selection (fixed top-k by price, or adaptive-until-implied-target, one leg per game unless `cap2`/`one_per_market`) × one ticket per slate date (`placed_date`). Ticket all-hit = min leg hit; implied = product of real Kalshi leg prices; gross payout = 1/implied. p_cons = max(one-sided binomial vs mean implied, one-sided t on ticket-level allhit−implied), same as prior passes. Folds: F1 <2026-11-22, F2 2026-11-22…2026-12-10, F3 ≥2026-12-11. Leg-level significance uses a game-clustered z-test.
- **CoS-064 synthetic-ask guardrail:** no ROI/EDGE claim from `fs_parlay_legs`/`translated_main_fair` (zero-vig); `fs_parlay_legs` was not used. All prices are real Kalshi prices from `real_distinct_legs` and real asks from `kalshi_legs_85_95`.
- **ET slate-date / F3 guardrail:** uses derived `placed_date` on `real_distinct_legs` (already ET slate dates); no raw UTC timestamp slicing, no box-score JSON joins; discovery covers 27 dates / 186 games, Kalshi replication covers 51 dates / 373 games.
- **Maker-fill guardrail:** no maker-priced ROI/EDGE claim; all prices are real Kalshi asks (taker prices), so the maker adverse-selection simulator is not triggered.
- **Holdout guardrail:** `is_holdout==1` rows (placed 2026-12-28/29) were excluded from all discovery work; the frozen manifest was written before holdout scoring and holdout was scored once.
- **Compute-plane guardrail (CoS-108):** local Python stayed lightweight (~9 s, <512 MB RAM, 160 variants, closed-form p-values only); no bootstrap/training/large joins, no Agent37/Runpod offload needed.
- **Read-only / no-betting:** no SQLite database opened or written; no bets, orders, recorders, serving processes, or live-model files touched; no git commit/push. Existing lane reports were not overwritten.
- **Ladder note (measured, not a recommendation to bet):** for the 4:30 AM PT ladder, the strongest unconfirmed per-leg filters in the 80–95% band remain (in order of discovery replication) price-window `[0.82,0.90]`, `lead>3h`, and a clean market set; take the highest-price legs first, max one per game. Holdout sample is only 2 slates, so none is confirmed.

## Files

- Scripts/results: `research/freebuff_runs/gb200_011_r1b_work/` — `scan_r1b.py`, `eval_holdout_r1b.py`, `r1b_ledger.jsonl`, `r1b_frontier.csv`, `r1b_summary.json`, `frozen_manifest_r1b.json`, `holdout_r1b_scores.json`, `r1b_redteam.json`.
- This report: `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-011-R1_refill3.md` (new versioned filename; prior reports untouched).
