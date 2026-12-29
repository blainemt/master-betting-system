# Round 553 report — fresh never-scored settled quote-log residual cohort (Dec 23, 2026 PT NBA props + Dec 24, 2026 PT NFL game lines): zero-refit shadow looks and the round-552 frozen NBA over-bias logit shift on real Kalshi served `model_p`

**Date:** 2026-12-27 PT (work 04:20–05:35 PT)
**Work item:** Queue order step 5 / HARD RULE 2026-12-26 PT option (3) & the round-552 open lead — exposed real-Kalshi evaluation of frozen `engine/shadow_fixes.py` rules plus the frozen round-552 NBA over-bias shift on a fresh never-scored settled `quote_time_log` residual slice. CURRENT 9 and CURRENT 10 remain OPEN / WAITING; P1–P6 are BLOCKED/DONE (P1 locked, not picked); the Nov 29 holdout has 0 qualifying held-out OOS; round 450 CBB capture stays sealed. Off-box scoring per CoS-108 on Agent37 (1 shard, batch `620ce2ffa09a464e88baeefda615bfe4`, cost $0.00106).
**Pre-registration:** [PREREG.md](PREREG.md). **Status:** PARTIAL — look 1 null (n=2), look 2 null-worse, look 3 **significantly worse** (frozen round-552 shift hurts served NBA `model_p`); **0 promotions, 0 production changes**.

## Strongest counterargument to this result (lead)

This is a **non-random residual subset on two already-settled PT dates** (Dec 23 NBA 15 games + Dec 24 NFL 1 game), selected as quote-time-log tickers absent from every prior round's scored set and mostly absent from `chalk_capture` (13 scalar records only). It is dominated by **early/alt-line rungs** (482 NBA candidates: assists 91, points 128, rebounds 113, threes 150; median `minutes_to_tip` 19.76 but 11 legs >4h before tip), the FBQ-188 80–99% band collapses to **2 settled legs** after DNP exclusions, and the 16 NFL legs are the **old flat `v2-games-frozen` serve on 1 game**. Every outcome was already settled before PREREG, so this is an **exposed real-Kalshi diagnostic** (`prospective_n = 0`, `held-out OOS = 0`), not out-of-sample evidence and not a tradable edge. The only CI-excluding-zero registered result (**look 3**) is a **harm** result: the round-552 bookmaker-close NBA over-bias shift (`δ = −0.0750`) applied to served NBA `model_p` made Brier **worse by +0.004410 [+0.001523, +0.007079]** because on this slice served `model_p` already under-predicted the realized hit rate (mean model 0.482591 vs hit 0.598194). That does **not** overturn round 552's bookmaker-close finding — it shows the shift does not transfer from closing bookmaker no-vig probabilities to the served NBA prop model, on this exposed alt-rung-heavy slice. The pooled apparent ROI of **+10.16% [−2.20%, +22.76%]** is descriptive, spans zero, and is not a registered look.

## Queue and data checks

- CURRENT 9 stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/`.
- CURRENT 10 stays **OPEN / WAITING** — no newly established eligible live-clock capture; `live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`.
- CURRENT 4/5/6/8/13/14/15/19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **No newly settled Dec 27+ PT slice on disk at pre-registration (04:20 PT Dec 27):** `research/forward_tracker/results.jsonl` mtime 2026-12-26 02:05 PT ends `26DEC25`; `chalk_capture/data/settled.jsonl` ends `26DEC25`; the Dec 26 PT quote-log slice is fully scored (round 549 forward-tracker 1,281 tickers; round 550 residual 887 tickers; round 551 documents the other 742 have null `model_p`); Dec 27 PT games are unplayed (only 9 NFL games quoted).
- **Fresh never-scored settled residual slice:** from 544 `quote_time_log` snapshots (191,492 rows on Dec 23–24; 6,667 joinable ticker-sides; 3,349 canonical YES before exclusion), excluding every ticker in `forward_tracker/log.jsonl` (32,675), `forward_tracker/results.jsonl` (31,540), and rounds 534/539/540/544/545/549/550/551 leg files (union 36,040 tickers) leaves **538 YES tickers**: Dec 23 NBA 482, Dec 24 NFL 16, and Dec 23 NCAAB 40 (excluded before registration: no NCAAB finals in `data/raw/grading/`). **0 ticker overlap** with every prior scored file / forward-tracker record. 13 of the 498 eligible tickers appear in `chalk_capture` only as non-binary `scalar` records; none was scored by a prior round.
- **OPEN Scout leads still not scoreable:** #225 lacks an authenticated prequote bookmaker main-spread source; #397 (NBA after OT) needs ≥120 post-Dec-23 prev-OT team-games (only Dec 24/26 settled); #398 needs ≥60 post-Dec-24 NFL or ≥100 NHL games (only ~6 NFL / 11 NHL settled); #399 needs ≥400 post-Dec-25 NBA games; #400 NCAAB KenPom experience holdout starts Dec 27 (0 settled); rounds 541–548 copula-vs-joint-quote leads need a real joint/SGP quote panel not on disk. The round-540 `alt_dist-v1` NFL serve needs a settled post-Dec-26 quote slice; the 16 Dec 24 NFL legs here carry the old `v2-games-frozen` serve.
- `research/model_continuous/round_553/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## Cohort and exact counts

- **Cohort:** 498 canonical-YES candidates (Dec 23 NBA 482 / 15 games; Dec 24 NFL 16 / 1 game) → **39 excluded** (27 `player_absent_from_boxscore_nonbinary_DNP_scalar`, 12 `ambiguous_or_dnp_flag_or_empty_stats`) → **459 settled binary legs / 16 games / 2 PT dates**.
- **Dec 23 NBA (443 legs / 15 games):** assists 86, points 118, rebounds 105, threes 134; served `nba-p0-cv-selected|v3_glm` (241 candidates) and `nba-p0-cv-selected|v3_glm_empirical` (241 candidates).
- **Dec 24 NFL (16 legs / 1 game, `26DEC24HOUPHI`):** moneyline 2, spread 11, total 3; old `game_model:v2-games-frozen:nfl:{spreads:elo, totals:elo, h2h:glm}` serve.
- **Prices:** candidate `ask` 0.01–0.97 (settled 0.01–0.95); candidate `model_p` 0.0100–0.969994. `minutes_to_tip`: NBA min 17.26 / median 19.76 / max 439.39 (11 legs >240 min to tip); NFL 9.39 for all.
- **Model-p bands (settled):** `p<=0.50` 244; `0.50<p<=0.80` 213; `0.80<p<=0.90` 1; `p>0.90` 1.
- **Settlement-rule validation:** round 544 Dec 23 NBA tickers **632/632 settleable match** (634 rows; 2 absent players excluded); round 540 Dec 24 NFL tickers **32/32 match**. PREREG expected 634/634 on the first list; actual settleable is 632 because 2 round-544 tickers are absent from the ESPN box score (0 direction mismatches).

Overall (live served `model_p` vs live ask): hit **0.588235** (270/459) vs mean ask **0.514270** (mean model **0.482945**); Brier model **0.249501** vs ask **0.235814**; log-loss model **0.688208** vs ask **0.660082**; ROI at ask+ceil fee **+10.16%** [−2.20%, +22.76%] (continuous +10.89%). NBA only: hit 0.598194 (265/443) vs mean ask 0.515011, ROI ceil **+11.87%** [−1.61%, +24.05%]. NFL only: hit 0.3125 (5/16) vs mean ask 0.49375, ROI ceil **−39.17%** (16 legs / 1 game).

## Registered looks (3; all exposed real-Kalshi; sample `shadow_and_obshift_post_dec23_qtl_espn_residual_yes_2026`)

| Look | n | ΔBrier (shadow/shift − live model) | 95% game-cluster CI | raw p | Holm p |
|---|---:|---:|---|---:|---:|
| `fbq188_pooled_p080_099_dBrier_vs_model` | 2 | +0.002712 | undefined (2 games) | undefined | 1.000 |
| `fbq029_nba_all_dBrier_vs_model` | 443 | +0.002039 | [−0.000099, +0.004057] | 0.0492 | 0.0984 |
| `round552_nba_delta075_dBrier_vs_model` | 443 | **+0.004410** | **[+0.001523, +0.007079]** | 0.00146 | **0.00439** |

- **Look 1 (FBQ-188 / 202 pooled 80–99%):** 5 candidates → 3 excluded (Zion Williamson and Anthony Davis rebounds absent from box score; Gary Trent Jr. threes DNP/empty stats) → **2 settled legs** (Cedric Coward threes, Ivica Zubac rebounds), hit 2/2; mean ask 0.935000, mean model 0.923915, mean shadow 0.906380; Brier model 0.006462 vs shadow 0.009174. CI/raw p undefined below 5 game clusters; **null, not evidence**.
- **Look 2 (FBQ-029 NBA all):** n=443 / 15 games; Brier model 0.250182 vs shadow 0.252221; ΔBrier +0.002039, raw p 0.0492 → **Holm p 0.0984, null**; ΔLL +0.004257 [−0.000220, +0.008419]; mean shadow 0.469209 vs model 0.482591. Positive/worse sign, consistent with the rounds 532/549/550/551 harm direction.
- **Look 3 (round-552 frozen NBA over-bias shift, δ = −0.0750 on served `model_p`):** n=443 / 15 games; Brier model 0.250182 → shift **0.254591** (worse); ΔBrier **+0.004410 [+0.001523, +0.007079]**, raw p 0.00146, **Holm p 0.00439 — the shift is significantly WORSE**; ΔLL +0.009323 [+0.003188, +0.014941]; mean p 0.482591 → 0.465184. Shift vs ask: Brier ask 0.238626, ΔBrier shift−ask **+0.015965** (model−ask +0.011556), ΔLL shift−ask +0.032734 (model−ask +0.023411). All four markets positive ΔBrier vs model: assists +0.001233 [−0.003277, +0.006211], points +0.004271 [−0.000613, +0.009088], rebounds +0.005399 [+0.000831, +0.010121], threes +0.005794 [+0.003740, +0.008047]. By band: `p<=0.50` n=235 +0.006527 [+0.003631, +0.009438]; `0.50<p<=0.80` n=206 +0.002027 [−0.001037, +0.005267]. The shift lowers served p on a slice where realized hit (0.598194) already exceeds mean model p (0.482591).

## Descriptive shadow diagnostics (not registered)

- **FBQ-188 / 202 per sport:** NBA n=2 (same 2 legs, ΔBrier +0.002712); NFL 0 legs in band.
- **GH-008 (zero-refit fit on 223,073 historical rows):** gate accepted **0/443** NBA legs (0 gated rows in every stat×band cell); gated shadow equals model. ast+reb pooled n=191 (assists 86, rebounds 105), hit 0.575916 vs mean ask 0.512251, ΔBrier 0.0 [0.0, 0.0]; `p>=0.95` n=0, `0.90<=p<0.95` n=1 — **untestable**.
- **GH-010 NCAAB:** 0 rows (untestable).
- **FBQ-191 +5pp veto:** pooled kept 399 (hit 0.601504 vs mean ask 0.525188, ROI ceil +10.40% [−1.84%, +23.41%]) vs vetoed 60 (hit 0.500 vs mean ask 0.441667, ROI ceil +8.30% [−16.11%, +37.73%]); vetoed legs were not worse than ask here — no separation.
- **FBQ-048 date-latent copula pseudo-tickets:** K=5 and K=10 both **0** pseudo-tickets.
- **FBQ-190 NBA same-player pts+tpm main lines:** OO n=75 pairs / 15 games; empirical joint hit 0.480000 vs mean independence ask product 0.256308 (lift 1.8727); mean FBQ-190 joint 0.380113; Brier independence 0.296400 vs FBQ-190 0.256743. No UU pairs (YES-only cohort).
- **FBQ-197 VA-width fallback (NBA p≥0.80):** kept 2 / abstained 0 (same 2 legs); untestable.
- **NFL game-line served-model calibration (descriptive, old flat serve, 1 game):** moneyline n=2 ΔBrier model−ask **+0.099610** (0.175260 vs 0.075650); spread n=11 **+0.082348** (0.235621 vs 0.153273); total n=3 **+0.019268** (0.249301 vs 0.230033). This is the same HOU@PHI game as round 540's 32 scored tickers but 16 disjoint tickers; consistent with the rounds 540/544/550/551 finding that the old `v2-games-frozen` NFL spread/total serve is badly miscalibrated vs the Kalshi ask.
- **By market (descriptive):** NBA assists n=86 ROI ceil −2.45%; points n=118 +5.59%; rebounds n=105 +16.52% [−6.81%, +40.16%]; threes n=134 +22.95% [+12.72%, +34.70%] (15 games; unregistered, alt-rung selection); NFL moneyline −4.76%, spread −43.61%, total −45.95%.

## Verification

[verify_round553.py](verify_round553.py) independently rechecks cohort counts, exclusions, zero overlap with all 11 prior scored ticker sets, settlement arithmetic against the 16 ESPN finals, the round 544 (632/632) and round 540 (32/32) settlement validations, all registered-look values, Holm, shift descriptive values, NFL market counts and the 3 ledger rows: **69/69 checks PASS** ([verification.json](verification.json)).

## Promotion and counts

- **0 promotions, no production change, no model edit.** Sample `shadow_and_obshift_post_dec23_qtl_espn_residual_yes_2026` is closed at 3 of 3 looks; do not rescore it.
- `exposed_n = 459` settled real-Kalshi legs (498 candidates; 16 games; 2 dates); `prospective_n = 0`; `held-out OOS = 0`; `clock snapshots = 0`.
- Paper only. No bets, orders, RFQs, spending, Firecrawl use, live-database writes, or daemon touches.

## What to do next

1. **Do not apply the round-552 NBA δ shift to the served NBA prop model.** On this real-ask slice it significantly worsened Brier (+0.004410, Holm p 0.00439); the round-552 bookmaker-close over-bias does not transfer to `nba-p0-cv-selected` served `model_p`. Keep the shift as a bookmaker-close calibration fact only.
2. **Keep FBQ-029 NBA flagged as null/worse on real-ask slices** (rounds 532, 549, 550 harm signs; rounds 539, 551 null; now round 553 +0.002039, Holm 0.0984). Do not promote it.
3. **Wait for the first newly settled Dec 27+ PT slice** and score prospectively: (a) the new `alt_dist-v1` NFL serve; (b) the round-552 lead on fresh served `model_p` with one canonical YES side per contract pre-registered before settlement, if a neutral/non-residual sample is available. Do not rescore this Dec 23–24 residual cohort.
4. CURRENT 9 and CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED. The rounds 541–548 copula leads still need a real joint/SGP quote panel not on disk.

**Confidence:** high in the counts, settlement arithmetic, overlap checks and 69/69 verification; moderate in the slice-level null/harm replication (443 NBA legs / 15 games, game-clustered CIs, but alt-rung selection); low in any general or tradable-edge claim (two exposed settled dates, residual selection, 2-leg FBQ-188 band, 1-game NFL look, 0 held-out OOS, 0 prospective legs).

VERDICT_SUMMARY: PARTIAL with 3 pre-registered zero-refit exposed real-Kalshi looks on the fresh never-scored Dec 23, 2026 PT NBA + Dec 24 NFL quote-log residual slice — 498 canonical YES candidates → 39 DNP/absent legs excluded → 459 settled binary legs / 16 games / 2 dates (NBA 443 across 15 games: assists 86, points 118, rebounds 105, threes 134; NFL 16 across 1 game: moneyline 2, spread 11, total 3), 0 promotions — FBQ-188 pooled 80–99% n=2 ΔBrier +0.002712 (CI/raw p undefined, Holm p 1.000, null), FBQ-029 NBA all n=443 ΔBrier +0.002039 [−0.000099, +0.004057] (Holm p 0.0984, null/worse sign), round-552 NBA δ=−0.075 shift n=443 ΔBrier +0.004410 [+0.001523, +0.007079] (Holm p 0.00439, shadow shift significantly worse; Brier 0.254591 vs model 0.250182, ask 0.238626; ΔLL +0.009323 [+0.003188, +0.014941]), pooled hit 0.588235 vs mean ask 0.514270 (mean model 0.482945, ROI ceil +0.101591 [−0.022047, +0.227604]), descriptive GH-008 gate accepted 0/443 NBA legs, GH-010 NCAAB 0 rows, old `v2-games-frozen` NFL serves worse than ask in Brier (moneyline +0.099610 n=2, spread +0.082348 n=11, total +0.019268 n=3), settlement rule validated 632/632 (round 544 NBA) and 32/32 (round 540 NFL), 69/69 verification checks PASS, 459 exposed real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions; confidence: high in counts, settlement arithmetic and verification, moderate in the slice-level null/harm replication, low in any general or tradable-edge claim (two exposed settled dates, residual alt-rung selection, 2-leg FBQ-188 band, 1-game NFL look).
