# Round 550 report — zero-refit real-ask shadow validation on the residual settled Dec 26, 2026 PT quote-log slice (tickers never scored by round 549)

**Date:** 2026-12-27 PT (work 01:10–01:50 PT)
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (3) — **prospective post-Dec-18 real-ask shadow validation** of the frozen `engine/shadow_fixes.py` rules on the residual Dec 26, 2026 PT quote-time-log contracts that round 549's forward-tracker slice did not cover.
**Status:** PARTIAL — **887 exposed real-Kalshi ticker-sides / 887 contracts YES-side / 21 games / 1 PT date** scored; **0 held-out OOS, 0 prospective legs, 0 promotions**.

## Strongest counterargument to this result (lead)

Read everything below as a **selected, exposed, single-date residual diagnostic**, not as an out-of-sample test or an edge.

1. **Exposed and single-date.** All 21 games settled on 2026-12-26 PT before [PREREG.md](PREREG.md) was written at 01:25 PT on Dec 27. Outcomes were opened only after the freeze, but the date is exposed, and all 3 registered looks are exposed real-Kalshi comparisons. There is no held-out OOS and no prospective leg.
2. **Residual complement, not the full board.** This cohort is the quote-log YES-side contracts *left after removing every ticker round 549 scored*. It is dominated by alt-line rungs the forward tracker did not log plus the NFL game-line ladders: mean ask **0.389**, realized hit **0.395**, 629/887 legs at `model_p <= 0.50`. It says nothing directly about the tracker's chosen main-line legs.
3. **All 3 looks are null, and the sign is slightly wrong for the shadow rules.** Every ΔBrier point estimate is **positive** (shadow worse than the live served `model_p`), with game-cluster CIs crossing zero: FBQ-188 pooled +0.000888, FBQ-029 NBA +0.000838, FBQ-029 NHL +0.000466. The FBQ-188 band has only **25 legs across 8 game clusters**; bootstrap p-values at 8–11 clusters are unreliable, so read the magnitudes, not the p-values.
4. **No rule beat the ask after fees.** Pooled live-model ROI at Kalshi ceil fee is **−2.83% [−14.29%, +8.68%]**; the live served model is close to the ask (hit 0.3946 vs mean ask 0.3892; mean model 0.3568). The one rejecting-sign descriptive is not a win: the high-`model_p` tail (17 legs, `model_p > 0.90`) realized 0.941 vs mean ask 0.969.
5. **NFL game-line descriptive is 2 games only.** The served NFL spread/total (`alt_dist-v1`) and moneyline (`v2-games-frozen:nfl:h2h:glm`) models were worse than the ask in Brier on all 3 markets on Dec 26 (spread +0.0526, total +0.0355, moneyline +0.0336 over 54/38/4 legs in 2 games). Two games, descriptive only — not a registered look and not evidence of a general game-line problem.

## Queue assignment check

- CURRENT 9 stays **OPEN / WAITING** (no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/`).
- CURRENT 10 stays **OPEN / WAITING** (no newly established eligible live-clock capture; `live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`).
- P1 is locked **BLOCKED** and was **not** picked; P2–P6 and CURRENT 4/5/6/8/13/14/15/19 are DONE, BLOCKED or time-gated.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **No newer settled PT date exists on disk:** `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) still ends at `26DEC25` (0 `26DEC26` rows); `chalk_capture/data/settled.jsonl` has 0 `26DEC26` rows; Dec 27 PT games are in progress at 01:25 PT. Dec 26 forward-tracker legs were already scored by round 549; the Dec 26 **quote-log residual** tickers were never scored by any prior round (round 545's quote-log game-line window ended Dec 25 and explicitly excluded Dec 26–27 as unsettled; round 544's quote-log residual window was Dec 18–23). Overlap with round 549 tickers is **0 by explicit exclusion**.
- `research/model_continuous/round_550/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## What was tried

Per [PREREG.md](PREREG.md), all numbers re-checked by `verify_round550.py` (**55/55 checks PASS**):

- **Cohort (read-only extraction, `extract_550.py`):** scanned 544 `quote_time_log` snapshot files → 100,230 rows on `game_date_pt == 2026-12-26` (49 snapshots, 2,923 unique `26DEC26` tickers) → valid pre-tip pregame rows with `ask_valid`, `0<ask<1`, `0<model_p<1`, last row per `(ticker, side)` → exclude all 1,281 round 549 tickers → keep canonical **YES side only** (pre-registered; round 539's both-sides run was void) → **901 candidate legs** → settle from final Dec 26 ESPN box scores/scores → **14 non-participant DNP/unmatched legs excluded** (7 NBA Anthony Davis legs + 7 NHL legs: Fantilli 1, Malkin 2, Perry 1, Kulich 1, Arvidsson 2) → **887 settled binary legs**.
- **Settlement-rule validation:** the quote-log `line` equals forward-tracker `threshold − 0.5`, and `stat_value > line` reproduced round 549's `settled_yes` **1,265 / 1,265** on the overlapping forward-tracker legs (0 mismatches). NFL game lines settled from ESPN finals (CIN 41 IND 23, WSH 17 MIN 10) by moneyline winner / margin `> line` / total `> line`; verify rechecked all 96 NFL legs against the finals files.
- **Final cohort:** **887 legs / 21 games / 1 date (2026-12-26 PT)**. NBA 533 across 8 games (assists 136, points 108, rebounds 122, threes 167); NHL `player_points` 258 across 11 games; NFL game lines 96 across 2 games (spread 54, total 38, moneyline 4). All YES side. Ask 0.02–0.99; `model_p` 0.0100–0.9897 (`>= 0.90`: 17 settled; `>= 0.95`: 15 settled; preflight candidate counts were 18/16 before one DNP leg was excluded from each band — disclosed).
- **Frozen rules:** exact MR-60 / round-532 / round-539 / round-549 zero-refit evaluations from `engine/shadow_fixes.py`; GH-008 gate refit only on `fs_nba_base.parquet` 2023-24..2025-26 (223,073 train rows, 16 cells fitted), zero refit on Dec 2026. 2,000-draw game-cluster bootstrap (seed 20261222), Holm across the 3 looks. Scoring ran off-box on Agent37 (CoS-108; batch `d8c0320c1cbf42e6ab8d239556da8273`, job 8.5 s, cost $0.00148).
- **Look ledger:** capacity checked before scoring (existing 0 / planned 3); 3 rows registered under new sample `shadow_fixes_post_dec26_qtl_residual_yes_2026` (round 550) after scoring.

## Results (exposed real-Kalshi asks; 887 legs / 21 games / 1 date)

Positive ΔBrier = shadow rule worse than the live served `model_p`. CIs are 2,000-draw **game-cluster** bootstrap 95% intervals (8–11 clusters; unstable, see lead).

### Registered looks (3, Holm; sample `shadow_fixes_post_dec26_qtl_residual_yes_2026`)

| Look | n | games | ΔBrier shadow − model [95% CI] | raw p | Holm p |
|---|---:|---:|---|---:|---:|
| `fbq188_pooled_p080_099_dBrier_vs_model` | 25 | 8 | +0.000888 [−0.003264, +0.004592] | 0.654 | 0.735 |
| `fbq029_nba_all_dBrier_vs_model` | 533 | 8 | +0.000838 [−0.000547, +0.002111] | 0.230 | 0.689 |
| `fbq029_nhl_all_dBrier_vs_model` | 258 | 11 | +0.000466 [−0.000615, +0.001402] | 0.367 | 0.735 |

- **FBQ-188 / FBQ-202 (80–99% band, pooled):** null. Band = NBA 19 + NFL 6 (8 games); hit 0.92 vs mean ask 0.9388, mean model 0.924228, mean shadow 0.909002. By sport descriptive: NBA n=19 ΔBrier +0.001961 [−0.002233, +0.006006]; NFL n=6 ΔBrier −0.002510 (hit 0.833 vs ask 0.932).
- **FBQ-029 NBA:** null, point estimate slightly worse (Brier 0.183488 model vs 0.184326 shadow; ΔLL +0.002346 [−0.002365, +0.006176]; mean shadow 0.376464 vs mean model 0.384289; hit 0.414634). Direction matches the positive "shadow worse" signs of rounds 532 (+0.001724) and 549 (+0.002230), but here it is not distinguishable from zero.
- **FBQ-029 NHL:** null (Brier 0.182398 model vs 0.182864 shadow; ΔLL −0.002642 [−0.008689, +0.002112]; hit 0.348837).
- **Overall performance vs ask (live model):** pooled hit **0.394589** vs mean ask **0.389188**, mean model 0.356763, Brier model 0.189399, LL 0.547721, ROI ceil **−0.028264 [−0.142899, +0.086761]** (continuous −0.017747). NBA hit 0.414634 vs ask 0.410432, ROI ceil −0.030489 [−0.125396, +0.064309]. NHL hit 0.348837 vs ask 0.342364, ROI ceil −0.027658 [−0.225151, +0.199097]. By market (ROI ceil): NBA assists +1.34%, points +0.26%, rebounds +1.19%, threes −14.34%; NHL points −2.77%; NFL spread +9.64%, total −11.07%, moneyline −4.76% (2 games).

### NFL game-line served-model descriptive (NOT a registered look; 2 games)

| Market | n | games | hit | mean ask | mean model | Brier model | Brier ask | ΔBrier model − ask | ΔLL model − ask |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| moneyline (`v2-games-frozen:nfl:h2h:glm`) | 4 | 2 | 0.500 | 0.505 | 0.500 | 0.337632 | 0.304050 | +0.033582 | +0.080440 |
| spread (`elo-glm-ml+alt_dist-v1`) | 54 | 2 | 0.352 | 0.305 | 0.274 | 0.250041 | 0.197431 | +0.052609 | +0.131437 |
| total (`prior-scoring-total+alt_dist-v1`) | 38 | 2 | 0.474 | 0.516 | 0.430 | 0.218072 | 0.182555 | +0.035516 | +0.079188 |

Two games only (2 clusters); read as a flag to watch across dates, not as a model verdict.

### Other frozen rules (descriptive; none registered this round)

- **GH-008 (Venn-Abers conformal gate):** gate accepted **0 of 533 NBA legs** again (no `gated_ceil` rows in any band). ast+reb overall n=258 ΔBrier −0.000760 [−0.006614, +0.005852]; p≥0.95 band n=15 ΔBrier −0.002099 [−0.010808, +0.002308]; p 0.90–0.95 n=0. By stat overall: assists n=136 +0.001644, rebounds n=122 −0.003440, points n=108 +0.001273, threes n=167 +0.006496.
- **GH-010 NCAAB:** 0 rows (no NCAAB legs).
- **FBQ-191 +5pp adverse-selection veto:** pooled kept n=817, hit 0.402693 vs mean ask 0.390759, ROI −1.18%; vetoed n=70, hit 0.300 vs ask 0.370857, ROI −22.94% (veto would have removed worse-than-ask legs on this slice). NBA kept 478 −1.34%, vetoed 55 −17.42%; NHL kept 254 −1.99%, vetoed 4 −42.86%.
- **FBQ-048 date-latent copula pseudo-tickets (1 date, 21 games):** K=5 16 pseudo-tickets, realized hit 1.0 (single date), mean p independence 0.807002 vs copula 0.809641, ΔBrier −0.001067; K=10 0 pseudo-tickets (fewer than 10 games with p≥0.90). Descriptive only.
- **FBQ-190 NBA same-player pts+tpm main lines (YES side only):** OO n=81 pairs / 8 games, realized joint 0.345679 vs independence ask product 0.243840 (lift 1.4176), FBQ-190 joint 0.363522 (Brier 0.229540 vs 0.235435 independence). No UU pairs (YES-only cohort). Descriptive only.
- **FBQ-197 Venn-Abers width q80 fallback (NBA p≥0.80, n=19):** kept 15, hit 0.933333 vs mean ask 0.944667, ROI −2.37%, ΔBrier −0.002056 [−0.010834, +0.002490]; abstained 4.
- **High-`model_p` tail descriptive:** `model_p > 0.90` n=17, hit 0.941176 vs mean ask 0.969412, ROI ceil −3.90%; 0.80–0.90 n=8 hit 0.875 vs ask 0.87375, ROI −1.27%.
- **Blocked/non-joinable unchanged:** FBQ-092/106/107, FBQ-112/134, FBQ-128, FBQ-159, FBQ-196 need fields or sports absent from the quote log.

### Cross-slice stability (exposed real-Kalshi, all dates)

| Slice | n | FBQ-188 pooled 80–99% ΔBrier | FBQ-029 NBA ΔBrier | FBQ-029 NHL ΔBrier |
|---|---:|---|---|---|
| Dec 25 forward tracker (r532) | 725 (NBA) | n=386 +0.001484 (worse) | +0.001724 (worse) | — |
| Dec 25 residual quote-log YES (r539) | 269 | n=11 +0.001616 (worse) | n=184 −0.002141 (CI crosses 0) | — (look not registered) |
| Dec 26 forward tracker (r549) | 1,265 | n=754 +0.000117 (null) | n=972 +0.002230 (worse) | n=293 +0.000402 (null) |
| **Dec 26 residual quote-log YES (r550)** | **887** | **n=25 +0.000888 (null)** | **n=533 +0.000838 (null)** | **n=258 +0.000466 (null)** |

- Direction summary: FBQ-188 never shows a help signal on any real-ask slice (positive ΔBrier on all 4 listed slices and both r549 sport sub-splits); FBQ-029 NBA is positive (worse) on 3 of the 4 listed real-ask slices (r532 +0.00172, r539 −0.00214, r549 +0.00223, r550 +0.00084), and the one negative (r539) was non-significant. Nothing here supports promoting any shadow fix.
- Counts: **887 exposed real-Kalshi comparisons (887 contracts, 21 games, 1 date); 0 prospective, 0 held-out OOS, 0 clock snapshots, 0 promotions.**

## What to do next

1. **Retire FBQ-029 NBA from any promotion path** (positive/worse on Dec 25 forward, Dec 26 forward and Dec 26 residual; only Dec 25 residual was negative and non-significant). Keep FBQ-188/FBQ-029 NHL at "not shown" until multiple dates pool.
2. **Do not rescore this cohort.** The look family `shadow_fixes_post_dec26_qtl_residual_yes_2026` is closed (3 of 3 looks used, round 550).
3. **Wait for the next settled PT date (Dec 27+) and pool multiple dates** before judging any band; single-date game-cluster CIs with 8–11 clusters must not be read as significance. The Dec 27 forward-tracker slice should be the next option (3) check once settled.
4. **Watch the NFL game-line models across more dates** (descriptive flag only): on Dec 26's two games, both old ML and new `alt_dist-v1` spread/total were worse calibrated than the Kalshi ask; one date cannot separate a real problem from noise, and the old flat-serve issue was already replaced on Dec 26 per round 540.
5. **GH-008 gate accepts 0 legs again** — it is effectively a no-trade rule on these slices; check whether it should ever accept inside p 0.90–0.95, or retire it from the shadow set.
6. CURRENT 9 and CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED and was not picked.

## Confidence

- **High** in the counts, settlement arithmetic (quote-log line rule validated 1,265/1,265 against round 549; NFL settlements rechecked against finals), bootstrap/Holm reproduction and verification (55/55 pass).
- **Moderate** in the slice-specific replication claim that the frozen shadow rules do not improve on the live served `model_p` on the Dec 26 residual quote-log legs (all 3 looks null with positive point estimates; 887 legs / 21 games / 1 date).
- **Low** in any general or tradable-edge claim — one exposed PT date, residual-selected YES legs, 8–11 game clusters, 25-leg FBQ-188 band, 2-game NFL descriptive; no held-out OOS, no prospective leg, no promotion.

Files: [PREREG.md](PREREG.md), [extract_550.py](extract_550.py), [legs_dec26_qtl_residual.csv](legs_dec26_qtl_residual.csv), [legs_dec26_qtl_residual_meta.json](legs_dec26_qtl_residual_meta.json), [score_550_worker.py](score_550_worker.py), [merge_round550.py](merge_round550.py), [result.json](result.json), [verify_round550.py](verify_round550.py), [verification.json](verification.json), [agent37_submit.log](agent37_submit.log). Look-ledger rows: `shadow_fixes_post_dec26_qtl_residual_yes_2026` (3 looks, round 550). Verification 55/55 checks PASS.

VERDICT_SUMMARY: PARTIAL with 3 pre-registered zero-refit exposed real-Kalshi shadow looks on the residual settled Dec 26, 2026 PT quote-time-log slice never scored by round 549 — 887 settled YES-side legs / 21 games / 1 date (NBA 533 across 8 games: assists 136, points 108, rebounds 122, threes 167; NHL player points 258 across 11 games; NFL game lines 96 across 2 games: spread 54, total 38, moneyline 4; 14 DNP/unmatched legs excluded from 901 candidates), 0 promotions — FBQ-188 pooled 80–99% n=25 ΔBrier +0.000888 [−0.003264, +0.004592] (Holm p 0.735, null), FBQ-029 NBA all n=533 ΔBrier +0.000838 [−0.000547, +0.002111] (Holm p 0.689, null; positive/worse sign, consistent with rounds 532 and 549 harm direction), FBQ-029 NHL all n=258 ΔBrier +0.000466 [−0.000615, +0.001402] (Holm p 0.735, null), pooled hit 0.394589 vs mean ask 0.389188 (mean model 0.356763, ROI ceil −0.028264 [−0.142899, +0.086761]), descriptive GH-008 gate accepted 0/533 NBA legs, GH-010 NCAAB 0 rows, NFL game-line models worse than ask in Brier on 2 games only (spread +0.052609, total +0.035516, moneyline +0.033582; not a registered look), 55/55 verification checks PASS, settlement rule validated 1,265/1,265 against round 549, 887 exposed real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions; confidence: high in counts, settlement arithmetic and verification, moderate in the slice-specific null replication, low in any general or tradable-edge claim (one exposed PT date, residual-selected YES legs, 8–11 game clusters, 25-leg FBQ-188 band).
