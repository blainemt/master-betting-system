# Round 551 report — zero-refit real-ask shadow validation on the residual settled Dec 25, 2026 PT quote-log slice (settled from ESPN finals)

**Date:** 2026-12-27 PT (round 551)
**Work item:** Queue order step 5 / HARD RULE 2026-12-26 PT option (3) prospective post-Dec-18 real-ask shadow validation of frozen `engine/shadow_fixes.py`, on a fresh never-scored residual slice. CURRENT 9 and CURRENT 10 remain OPEN / WAITING; P1–P6 are BLOCKED/DONE (P1 locked, not picked); the Nov 29 holdout has 0 qualifying held-out OOS; round 450 CBB capture stays sealed. Off-box scoring per CoS-108 on Agent37 (1 shard, cost $0.00169).

## Strongest counterargument (lead)

This slice is the **complement of the `chalk_capture` ticker set** on **one PT date with 8 games** (5 NBA + 3 NFL), exposed after settlement, and is not a random sample. It over-represents wide alt-line rungs and NFL game-line ladders that `chalk_capture` did not settle. The headline FBQ-188 80–99% band has **1 leg** (undefined CI), the new FBQ-029 NFL look has only **3 game clusters** (undefined CI), and the old near-line-invariant `v2-games-frozen` NFL spread/total serve drives the NFL rows. Pooled ROI at ask+ceil fee is −0.32% with a game-cluster CI of [−21.74%, +20.41%]. Nothing here is held-out OOS or prospective; it is an exposed real-Kalshi diagnostic and shows no edge over any executable price.

## What I tried

No new PT date has settled since Dec 26 (`forward_tracker/results.jsonl` mtime 2026-12-26 02:05 PT ends `26DEC25`; `chalk_capture/data/settled.jsonl` ends `26DEC25`; Dec 27 games are unplayed). The Dec 26 `quote_time_log` slice is already fully scored: round 549 scored the 1,281 forward-tracker tickers, round 550 scored the 901 residual quote-log tickers with valid `model_p`, and the remaining 742 unscored Dec 26 tickers all have null `model_p` / missing `model_source` and are not scoreable against a served model.

On Dec 25, 2026 PT, `quote_time_log` has 1,216 valid pre-tip tickers. Rounds 532, 534 and 539 covered 1,005 of them. The remaining **211 canonical YES tickers (158 NBA props across 5 games + 53 NFL game lines across 3 games)** have valid pre-tip `ask` and served `model_p` but no `chalk_capture` settled record (`chalk_capture` holds only 1 of them, as a non-binary `scalar`). All 8 games have completed finals in `data/raw/grading/`. I pre-registered a zero-refit evaluation of the frozen `engine/shadow_fixes.py` rules on this slice, settled the legs from the ESPN finals with the round 550 rule, and scored them off-box on Agent37.

**Exposure and overlap:** the 211 tickers have 0 overlap with the 741 `26DEC25` forward-tracker tickers, 0 with `round_534` events/legs, 0 with `round_539/legs.csv`, 0 with `round_544/legs_residual.csv`, and 0 with `round_545/legs_onepoint.csv`. They were never scored by any prior round.

**Settlement-rule validation:** applying the ESPN rule to round 539's 269 already-settled Dec 25 tickers (NBA 184, NFL 85) reproduces their `chalk_capture` `y` **269/269**.

## Cohort and exact counts

- **Cohort:** 211 canonical YES candidates → **10 excluded** (6 Rui Hachimura absent from box score; 4 Jonathan Kuminga DNP/empty stats) → **201 settled binary legs**.
- **Games / dates:** 8 games / 1 PT date (2026-12-25). NBA 148 legs across 5 games (assists 27, points 42, rebounds 36, threes 43); NFL 53 legs across 3 games (moneyline 6, spread 32, total 15).
- **Prices:** candidate `ask` 0.02–0.98; settled `ask` 0.02–0.86; `model_p` 0.0100–0.9719; median `minutes_to_tip` 25.02.
- **Model-p bands:** `p<=0.50` 97; `0.50<p<=0.80` 103; `0.80<p<=0.90` 0; `p>0.90` 1.
- **Served models:** NBA `nba-p0-cv-selected|v3_glm` / `v3_glm_empirical`; NFL `game_model:v2-games-frozen:nfl:spreads:elo` (32), `totals:elo` (15), `h2h:glm` (6) — the old flat NFL serve.

Overall (live served `model_p` vs live ask): hit 0.517413 vs mean ask 0.499303 (mean model 0.498357); Brier model 0.241791; log-loss 0.698917; ROI at ask+ceil fee **−0.32%** [−21.74%, +20.41%] (continuous +0.40%). NBA only: hit 0.587838 vs mean ask 0.513108, ROI ceil +10.32% [−12.78%, +38.79%] (5 game clusters, n=148). NFL only: hit 0.320755 vs mean ask 0.460755, ROI ceil −33.25% (n=53, 3 game clusters; CI null).

## Registered looks (3; all exposed real-Kalshi; sample `shadow_fixes_post_dec25_qtl_espn_residual_yes_2026`)

| Look | n | ΔBrier (shadow − live model) | 95% game-cluster CI | raw p | Holm p |
|---|---:|---:|---|---:|---:|
| `fbq188_pooled_p080_099_dBrier_vs_model` | 1 | −0.066031 | undefined (1 game) | undefined | 1.000 |
| `fbq029_nba_all_dBrier_vs_model` | 148 | +0.002283 | [−0.001607, +0.006249] | 0.259 | 0.777 |
| `fbq029_nfl_all_dBrier_vs_model` | 53 | −0.002351 | undefined (3 games) | undefined | 1.000 |

All 3 registered looks are **null / no demonstrated difference**. Look 2 (NBA) is positive (FBQ-029 shadow slightly worse in Brier: 0.248753 vs 0.246470), CI crosses zero, with a tiny log-loss improvement (−0.000895 [−0.013321, +0.010117]). Look 1 is one failed high-confidence NBA rebound leg (`GSWCBASSEY28-4`, p 0.961969, ask 0.78, hit 0) whose point ΔBrier is −0.066031 by construction; not evidence. Look 3 (NFL, first FBQ-029 NFL look on a real-ask slice) leans −0.002351 better in Brier but has only 3 games, so no inference. Per `PREREG_CORRECTION.md`, looks 1 and 3 were registered in the ledger with null effect/CI and n=1/53 because the pre-registered cluster CI is undefined below 5 clusters.

## Descriptive shadow diagnostics (not registered)

- **FBQ-188 / 202** per sport: NBA n=1 (same 1 leg), ΔBrier −0.066031, no CI; NFL 0 legs in the 0.80–0.99 band.
- **GH-008** (zero-refit fit on 223,073 historical rows): gate accepted 1/148 NBA legs (the single `p>=0.95` rebound leg, 0 ast / 1 reb); ast+reb pooled n=63 (hit 0.571429 vs mean ask 0.500159, ROI ceil +9.99% [−9.18%, +25.05%]); gated shadow equals live model on this slice (ΔBrier 0.0), so the gate is effectively untestable here.
- **GH-010** NCAAB: 0 rows (untestable).
- **FBQ-191** +5pp veto: pooled kept 142 (hit 0.577465 vs ask 0.531268, ROI ceil +4.82%) vs vetoed 59 (hit 0.372881 vs ask 0.422373, ROI ceil −15.71%); NBA kept 116 (ROI +7.54%) vs vetoed 32 (hit 0.625, ROI +20.77%) — mixed, not a registered look.
- **FBQ-048** date-latent copula: K=5 and K=10 both 0 pseudo-tickets (single date, <5 high-p games).
- **FBQ-190** NBA same-player pts+tpm main-line OO: n=21 pairs / 5 games; empirical joint hit 0.476190 vs mean independence ask product 0.267786 (lift 1.778); Brier independence 0.289237 vs FBQ-190 0.252736.
- **FBQ-197** VA-width fallback: NBA `p>=0.80` kept 1 / abstained 0 (same single leg), untestable.
- **NFL game-line served-model calibration (descriptive, old flat serve):** moneyline n=6 ΔBrier (model − ask) −0.004137 (Brier 0.131846 vs 0.135983); spread n=32 **+0.093089** (0.235186 vs 0.142097); total n=15 **+0.058935** (0.253695 vs 0.194760). This extends the rounds 540/544/550 finding that the old `v2-games-frozen` NFL spread/total serve is badly miscalibrated vs the Kalshi ask, now on a third independent settled date (still 3 games; no CI).

## Verification

[verify_round551.py](verify_round551.py) independently rechecks cohort counts, exclusions, zero overlap with rounds 532/534/539/544/545 and the forward tracker, settlement arithmetic against the 8 ESPN finals, the 269/269 round-539 settlement validation, all registered-look values, Holm, NFL descriptive counts and the 3 ledger rows: **61/61 checks PASS** ([verification.json](verification.json)).

## Promotion and counts

- **0 promotions, no production change, no model edit.**
- `exposed_n = 201` settled real-Kalshi legs (211 candidates; 8 games; 1 date); `prospective_n = 0`; `held-out OOS = 0`; `clock snapshots = 0`.
- Paper only. No bets, orders, RFQs, spending, Firecrawl use, live-database writes, or daemon touches.

## What to do next

1. Wait for newly settled Dec 27+ PT forward-tracker / `quote_time_log` slices and score the new `alt_dist-v1` NFL serve prospectively (one canonical YES side per contract, pre-registered before settlement) — the main pending lead from rounds 540/544/550, not testable on this Dec 25 old-serve slice.
2. Keep FBQ-029 NBA flagged as harmful/worse on real-ask slices (rounds 532, 549 harm; rounds 539, 550, 551 null/worse); do not rescore this Dec 25 residual cohort or `shadow_fixes_post_dec25_qtl_espn_residual_yes_2026` (3 of 3 looks used).
3. Leave the old `v2-games-frozen` NFL spread/total serve flagged as miscalibrated; it is confirmed by the new `alt_dist-v1` serve replacement (verified line-responsive in round 540) and needs only forward real-ask scoring.
4. CURRENT 9 stays OPEN / WAITING (no unioned historical-tier ledger); CURRENT 10 stays OPEN / WAITING (no new eligible live-clock capture).

**Confidence:** high in the counts, settlement arithmetic, overlap checks and 61/61 verification; moderate in the slice-level null replication; low in any general or tradable-edge claim (one exposed PT date, 8 games, `chalk_capture`-complement residual selection, 1-leg FBQ-188 band, 3-game NFL look, 0 held-out OOS).

VERDICT_SUMMARY: PARTIAL with 3 pre-registered zero-refit exposed real-Kalshi shadow looks on the fresh never-scored Dec 25, 2026 PT quote-log residual slice settled from ESPN finals — 211 canonical YES candidates → 10 DNP/absent legs excluded → 201 settled binary legs / 8 games / 1 date (NBA 148 across 5 games: assists 27, points 42, rebounds 36, threes 43; NFL 53 across 3 games: moneyline 6, spread 32, total 15), 0 promotions — FBQ-188 pooled 80–99% n=1 ΔBrier −0.066031 (CI undefined; Holm p 1.000, null), FBQ-029 NBA all n=148 ΔBrier +0.002283 [−0.001607, +0.006249] (Holm p 0.777, null), FBQ-029 NFL all n=53 ΔBrier −0.002351 (CI undefined, 3 game clusters; Holm p 1.000, null), pooled hit 0.517413 vs mean ask 0.499303 (ROI ceil −0.003163 [−0.217403, +0.204098]), descriptive GH-008 gate accepted 1/148 NBA legs, GH-010 NCAAB 0 rows, old `v2-games-frozen` NFL spread/total serves worse than ask in Brier (spread +0.093089 n=32, total +0.058935 n=15, moneyline −0.004137 n=6), settlement rule validated 269/269 against round 539, 61/61 verification checks PASS, 201 exposed real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions; confidence: high in counts, settlement arithmetic and verification, moderate in the slice-specific null replication, low in any general or tradable-edge claim (one exposed PT date, 8 games, chalk_capture-complement residual selection, 1-leg FBQ-188 band, 3-game NFL look).
