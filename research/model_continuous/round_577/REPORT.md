# Round 577 report — zero-refit real-ask shadow validation on the residual settled Dec 27, 2026 PT quote-time-log slice (tickers never scored by round 576)

**Date:** 2026-12-28 PT (round started ~06:03 PT; report written ~08:10 PT)
**Work item:** Queue-order step 5 / HARD RULE 2026-12-26 PT option (3) / priority queue (a) — prospective post-Dec-18 real-ask shadow validation of the frozen `engine/shadow_fixes.py` rules on the fresh never-scored settled **residual Dec 27, 2026 PT quote-time-log slice** (round-576 lead / Dec 26 QTL-residual pattern of round 550).
**Status:** PARTIAL — **1,123 exposed real-Kalshi legs / 1,123 tickers / 23 games / 1 PT date** scored; **0 held-out OOS, 0 prospective legs, 0 promotions**.
**Sample id:** `shadow_fixes_post_dec27_qtl_residual_yes_2026` (3 looks, closed).

## Strongest counterargument to this result (lead)

Read everything below as a **small, exposed, single-date diagnostic**, not as an out-of-sample test or an edge.

1. **Exposed, not OOS.** All games settled on 2026-12-27 PT *before* [PREREG.md](PREREG.md) was written at ~06:25–06:50 PT 2026-12-28. The date is exposed and all 3 registered looks are exposed real-Kalshi comparisons. There is no held-out OOS and no prospective leg.
2. **YES-only complement slice, heavily selected.** This cohort is the residual of what the forward tracker did **not** log, so it is dominated by **deep alt-line rungs** (e.g. NFL totals lines 21.5–70.5 on 8 games; spreads stacked by rung; NBA alt thresholds) and contains **zero NO-side legs**. The single most eye-catching number — NFL `alt_dist-v1` total serves producing ROI −39.0% on n=152 — is a **one-date, 8-game-cluster alt-ladder outcome** on a week where the 8 finals totaled 35, 34, 44, etc. (below the rung medians). It is a descriptive observation about one low-scoring Sunday, not evidence of a systematic model defect.
3. **Only 3 NHL game clusters.** The NHL registered look (n=70) has 3 game clusters, so the pre-registered game-cluster CI is **undefined** (needs ≥5 clusters); it is registered with null effect/CI and n=70. Its point ΔBrier (+0.000298) is noise.
4. **The strongest statistical result is harm, not help.** FBQ-029 NBA is significantly **worse** than the live served model after Holm: ΔBrier +0.001087 [+0.000417, +0.001855], raw p 0.0031, Holm p 0.0092 on n=686 / 12 games. That replicates rounds 532 (+0.001724), 549 (+0.002230) and 576 (+0.001661) on a fourth independent Dec-27 slice. This is a negative calibration fact about the shadow fix, not an edge.
5. **No rule beats the ask after fees.** Pooled ROI at Kalshi ceil fee is −8.52% [−17.91%, +0.30%] on n=1,123; the live model is close to the ask (hit 0.39537 vs mean ask 0.415031; mean model 0.424961).

## Queue assignment check

- **CURRENT 9** stays **OPEN / WAITING** (no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/`; do not invent one).
- **CURRENT 10** stays **OPEN / WAITING** (no newly established eligible live-clock capture; `research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`, n=0 / n_games=0 / n_ask=0). The December 28, 2026 printed Model % reliability refresh already exists under `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` (5,020 sides / 2,304 hits / 16 games; 0 newly scored sides). November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **P1** is locked **BLOCKED** and was **not** picked; **P2–P6** and CURRENT 4/5/6/8/13/14/15/19 are DONE, BLOCKED or time-gated.
- **No new PT date has settled:** `research/forward_tracker/results.jsonl` (mtime 2026-12-28 02:08 PT) still ends at `26DEC27` (**0 `26DEC28` lines**); those Dec 27 forward-tracker tickers were already scored by round 576. **No OPEN scout hypothesis was scoreable** on already-settled real-Kalshi legs this round (same status as rounds 572–576: Scout #225 needs a prequote main spread the tracker does not record; remaining OPEN items need data or a settled slice not on disk).
- **Fresh never-scored settled real-Kalshi slice was scoreable:** the Dec 27, 2026 PT **quote-time-log** tickers not in round 576's forward-tracker set. 572 snapshot files → 44 snapshots with Dec 27 rows → 141,206 rows / 3,854 tickers → after excluding the 1,578 round-576 tickers (0 overlap) → **1,308 YES-side tickers with a valid served `model_p`**. No earlier round scored any of them (`LOOK_LEDGER.jsonl` had 0 `shadow_fixes_post_dec27_qtl_residual_yes_2026` rows; look capacity 0 existing / 3 planned / 3 remaining).
- `research/model_continuous/round_577/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## What was tried

Per [PREREG.md](PREREG.md), all numbers re-checked by `verify_round577.py` (**78/78 checks PASS**; `verification.json`, run on Agent37):

- **Preflight correction (before any outcome join):** a first filename-filtered preflight scanned only the Dec 27–28 UTC snapshot files and found 125,534 rows / 1,084 candidates; the frozen preflight scans **all 572 snapshot files** and finds 141,206 rows / 44 snapshots / 3,854 tickers / 1,308 candidates (early Dec 26 UTC snapshots hold valid pre-tip rows, including 224 NFL spread tickers). Still metadata only; PREREG was corrected before extraction/scoring.
- **Cohort (read-only extraction, `extract_577.py`):** rows with `game_date_pt == 2026-12-27`; `pregame == True`, `ask_valid == True`, `minutes_to_tip > 0`, `0 < ask < 1`, `0 < model_p < 1`, `side in {yes, no}`; last row by `snapshot_ts_utc` per `(ticker, side)`; exclude every ticker in any prior-round `legs*.csv` (union 9,347 tickers, of which 1,578 are Dec 27 = round 576's set); keep canonical **YES side only** → **1,308 candidates**. Settle from completed finals: NBA props from `data/raw/grading/espn_nba_<gid>.json` (7 games) + `data/raw/nba_box/<gid>.json` (other 5 games); NHL player points from `espn_nhl_<gid>.json` (3 games); NFL game lines from `data/raw/nfl_games.csv` season 2026 (8 games). **185 excluded** (`no_final_boxscore`: 101 = 4 NHL games with no grading file on disk; `missing_score`: 46 = NFL JAX@DAL blank score; DNP/absent: 36; ambiguous/empty: 2) → **1,123 settled binary YES legs / 1,123 tickers / 23 games / 1 date**.
- **Settlement validation:** NBA prop rule (`stat > line`) replicated **1,349/1,349** against round 576's already-settled Dec 27 NBA props; NFL rule replicated **124/124** against round 555's validated NFL rows. 0 mismatches.
- **Final cohort:** **1,123 legs / 23 games / 1 date (2026-12-27 PT)**: NBA **686** across **12 games** (assists 155, points 164, rebounds 175, threes 192); NFL **367** across **8 games** (moneyline 16, spread 199, total 152); NHL player_points **70** across **3 games**. All YES side; ask 0.02–0.99; `model_p` 0.01–0.99.
- **Frozen rules:** exact zero-refit evaluations from `engine/shadow_fixes.py`; GH-008 gate fitted only on `fs_nba_base.parquet` seasons 2023-24..2025-26 (223,073 train rows, 16 cells fitted; zero refit on Dec 2026). 2,000-draw game-cluster bootstrap (seed 20261222), Holm across the 3 looks.
- **Look ledger:** capacity checked before scoring (existing 0 / planned 3 / remaining 3); 3 rows registered under `shadow_fixes_post_dec27_qtl_residual_yes_2026` after scoring (`LOOK_LEDGER.jsonl`). The NHL look has an undefined game-cluster CI (3 clusters) and was registered with null effect/CI and n=70.
- **Off-box compute (CoS-108):** extraction was a light read-only merge (`legs_dec27_qtl_residual.csv`); scoring ran on Agent37 (batch `2d457d99fdb8418cb644c96fbb1be5c0`, succeeded, job 4.6 s, cost $0.00127); verification ran on Agent37 (batch `3621f522dcb24940af0c5f5829cf09db`, succeeded, 3.9 s, cost $0.00032). Total ~$0.0016. No heavy job ran locally.

## Results (exposed real-Kalshi asks; 1,123 legs / 23 games / 1 date)

Positive ΔBrier = shadow rule **worse** than the live served `model_p`. CIs are 2,000-draw **game-cluster** bootstrap 95% intervals (3–12 clusters per look; unstable, see lead).

### Registered looks (3, Holm; sample `shadow_fixes_post_dec27_qtl_residual_yes_2026`)

| Look | n | games | ΔBrier shadow − model [95% CI] | raw p | Holm p |
|---|---:|---:|---|---:|---:|
| `fbq188_pooled_p080_099_dBrier_vs_model` | 64 | 20 | −0.003388 [−0.013555, +0.003439] | 0.45266 | 0.905311 |
| `fbq029_nba_all_dBrier_vs_model` | 686 | 12 | **+0.001087 [+0.000417, +0.001855]** | 0.00307 | **0.009222** |
| `fbq029_nhl_all_dBrier_vs_model` | 70 | 3 | +0.000298 (CI undefined: 3 clusters < 5) | undefined | 1.000000 |

- **Look 1 (FBQ-188 pooled 80–99%):** **null** (CI crosses 0, Holm p 0.905). n=64 = NBA 29 + NFL `total` 35 (no NHL, no NFL spread/moneyline in the band). Hit 0.84375 vs mean ask 0.922031 (mean model 0.922796, mean shadow 0.902838); Brier model 0.126899 vs shadow 0.123512; ΔLL −0.0139 [−0.068074, +0.020444]; ROI ceil −9.578% [−31.543%, +6.076%].
- **Look 2 (FBQ-029 NBA all):** **statistically significant harm after Holm** (Holm p 0.00922, CI strictly above 0, worse sign). n=686 / 12 games: hit 0.441691 vs mean ask 0.439898 (mean model 0.401463, mean shadow 0.393254); Brier model 0.189413 vs shadow 0.190500; ΔLL +0.001706 [−0.001059, +0.004134]; ROI ceil −3.4294% [−9.7058%, +2.6567%]. Fourth consecutive Dec slice where FBQ-029 NBA is worse than the live model.
- **Look 3 (FBQ-029 NHL all):** **null / undefined CI** (3 games). n=70: hit 0.271429 vs mean ask 0.343 (mean model 0.307389, mean shadow 0.305901); ΔLL +0.002657; ROI ceil −24.5433%.

### Overall (live served `model_p` vs ask; exposed)

- Pooled n=1,123: hit 0.395370 vs mean ask 0.415031; mean model 0.424961; Brier 0.197358; LL 0.569959; ROI ceil −8.5196% [−17.9101%, +0.2981%]; continuous −7.6229%.
- NBA n=686: hit 0.441691 vs ask 0.439898; mean model 0.401463; Brier 0.189413; ROI ceil −3.4294% [−9.7058%, +2.6567%].
- NFL n=367: hit 0.332425 vs ask 0.382289; mean model 0.491310; Brier 0.220483; ROI ceil −16.6724% [−41.6337%, +12.4657%].
- NHL n=70: hit 0.271429 vs ask 0.343000; mean model 0.307389; Brier 0.153980; ROI ceil −24.5433%.
- By model-p band: `p<=0.50` n=766 hit 0.285901 vs ask 0.305822, ROI −11.33%; `0.50<p<=0.80` n=293 hit 0.583618 vs ask 0.589795, ROI −4.28%; `0.80<p<=0.90` n=17 hit 0.647059 vs ask 0.851176, ROI −25.22%; `p>0.90` n=47 hit 0.914894 vs ask 0.947660, ROI −4.47%.
- By sport×market (ROI ceil): NBA assists n=155 −4.36%; points n=164 −5.11%; rebounds n=175 −2.86%; threes n=192 −1.53%; NFL moneyline n=16 −4.65%; NFL spread n=199 **+12.71% [−31.79%, +56.78%]**; NFL total n=152 **−39.02% [−75.98%, −0.20%]**; NHL points n=70 −24.54%.
- **Descriptive NFL served-model table (new; NOT a registered look):** the Dec 27 slice is the **first exposed real-ask look at the `alt_dist-v1` NFL total serve**. NFL `total` n=152 / 8 games: hit 0.322368 vs mean ask 0.512303 (mean model 0.526945, Brier 0.193204, ROI ceil −39.0168%). NFL `spread` (`nfl:spreads:elo`) n=199 / 8 games: hit 0.326633 vs mean ask 0.273166 (mean model 0.463392, Brier 0.239486, ROI ceil +12.7102%). NFL `moneyline` n=16: hit 0.5 vs ask 0.504375, model 0.5. These are deep alt-ladder YES-only rungs on one low-scoring date; the total-serve underperformance is not separable from one Sunday's outcomes (8 clusters).
- **FBQ-029 NFL (descriptive, not registered):** n=367, ΔBrier **−0.003346 [−0.006445, −0.000168]** (shadow **better**, raw p 0.038, no Holm because not registered); shadow Brier 0.217137 vs model 0.220483. Shadow calibration pulls model probabilities toward the ask; on this slice that helped NFL.
- **FBQ-188 per sport (descriptive):** NBA `0.80<=p<=0.99` n=29, hit 1.0 vs ask 0.953103 (model 0.954758, shadow 0.940690), ΔBrier **+0.001177 [+0.000630, +0.001629]** (worse; not registered), ROI +3.83%; NFL n=35, hit 0.714286 vs ask 0.896286 (model 0.896313, shadow 0.871475), ΔBrier −0.007169 [−0.023849, +0.004800] (null, better sign).
- **GH-008 (Venn-Abers conformal gate, zero refit):** ast+reb pooled `p>=0.95` n=24 (ast 3, reb 21; hit 1.0 vs ask 0.9525, model 0.964335); `0.90<=p<0.95` n=3; **gated_ceil n=2, gated_cont n=3**; gated shadow equals live model (ΔBrier 0). Overall ast+reb n=330 (hit 0.466667 vs ask 0.466121, model 0.430073). By stat overall: assists n=155, rebounds n=175, points n=164, threes n=192 — all unfiltered ΔBrier 0.
- **GH-010 NCAAB:** 0 rows (no NCAAB legs in this slice).
- **FBQ-191 +5pp adverse-selection veto:** pooled kept n=849 hit 0.428740 vs ask 0.448163, ROI −7.85%; vetoed n=274 hit 0.291971 vs ask 0.312372, ROI −11.46% (veto would have helped here). NBA kept 636 / vetoed 50 (kept hit 0.438679 vs ask 0.438082; vetoed hit 0.48 vs ask 0.463); NHL kept 69 / vetoed 1; NFL kept 144 hit 0.458333 vs ask 0.543264, ROI −18.10%; vetoed 223 hit 0.251121 vs ask 0.278341, ROI −14.92%.
- **FBQ-048 date-latent copula pseudo-tickets (1 date, 23 games):** K=5 40 pseudo-tickets, realized hit 0.575, mean p independence 0.748445 vs copula 0.752529, ΔBrier +0.001795; K=10 40 pseudo-tickets, hit 0.175, mean p 0.556602 vs 0.570176, ΔBrier +0.010943.
- **FBQ-190 NBA same-player pts+tpm main lines:** OO n=99 pairs / 12 games, realized joint 0.343434 vs independence ask product 0.241154 (lift 1.4241), FBQ-190 joint 0.359753, Brier 0.208758 vs 0.220335. UU 0 pairs (all YES side in this residual cohort).
- **FBQ-197 Venn-Abers width q80 fallback (NBA p>=0.80):** kept 29, abstained 0 (width q80 threshold 0.0), ΔBrier 0, ROI ceil +3.83% (the 29 legs all hit).
- **Blocked/non-joinable unchanged:** FBQ-092/106/107, FBQ-112/134, FBQ-128, FBQ-159, FBQ-196 need fields or sports absent from `quote_time_log` snapshots.

### Cross-slice stability (exposed real-Kalshi, all dates)

| Slice | n | FBQ-188 pooled ΔBrier | FBQ-029 NBA ΔBrier | FBQ-029 NHL ΔBrier |
|---|---:|---|---|---|
| Dec 25 forward tracker (r532) | 725 (NBA) | n=386 +0.001484 (worse) | +0.001724 (worse) | — |
| Dec 25 residual quote-log YES (r539) | 269 | n=11 +0.001616 (worse) | n=184 −0.002141 (CI crosses 0) | — |
| Dec 26 forward tracker (r549) | 1,265 | n=754 +0.000117 (null) | n=972 +0.002230 (worse, Holm p 0.00774) | n=293 +0.000402 (null) |
| Dec 26 QTL residual YES (r550) | 887 | n=26 +0.000888 (null) | n=533 +0.000838 (null) | n=258 +0.000466 (null) |
| Dec 27 forward tracker (r576) | 1,512 | n=865 −0.000603 (null) | n=1,349 +0.001661 (worse sign, Holm p 0.102) | n=163 −0.000399 (null) |
| **Dec 27 QTL residual YES (r577)** | **1,123** | **n=64 −0.003388 (null, Holm p 0.905)** | **n=686 +0.001087 (worse, Holm p 0.00922)** | **n=70 +0.000298 (CI undefined, null)** |

- Direction summary: FBQ-029 NBA makes the live model worse on 5 of 6 real-ask slices (5 of 5 where n≥500, one non-significant); on Dec 27 QTL residual it reaches Holm significance. FBQ-188 is a small null-to-mixed band filter. FBQ-029 NHL is a wash. The live model is close to the ask and loses slightly after fees. Nothing here supports promoting any shadow fix.
- Counts: **1,123 exposed real-Kalshi comparisons (1,123 legs, 1,123 unique tickers, 23 games, 1 date); 0 prospective, 0 held-out OOS, 0 clock snapshots, 0 promotions.** Production left untouched.

## What to do next

1. **Keep FBQ-029 NBA flagged harmful** — it is now significantly worse after Holm on a fourth fresh Dec slice (Holm p 0.0092). Do not promote it. Keep FBQ-188 and FBQ-029 NHL at "not shown".
2. **Do not rescore this slice.** The look family `shadow_fixes_post_dec27_qtl_residual_yes_2026` is closed (3 of 3 looks used).
3. **Follow up the descriptive `alt_dist-v1` NFL total serve finding on a multi-date panel**: on Dec 27 the served totals were higher than the Kalshi ask (mean model 0.527 vs ask 0.512) and hit 32.2% on 8 games. Collect more settled Dec 28+ NFL ladder dates (both sides, not only YES alt rungs) before any judgment; do not call it overconfidence from one Sunday.
4. **Wait for newly settled Dec 28+ PT forward-tracker / quote-log slices** and score the same zero-refit rules on a fresh sample id. CURRENT 9 and CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED and was not picked.

**Confidence:** high in the counts, settlement validation arithmetic and verification; moderate in the slice-specific null/harm replication (FBQ-029 NBA harm is now consistent across 5 slices); low in any general or tradable-edge claim, and low in the single-date NFL alt-ladder descriptive numbers.

VERDICT_SUMMARY: PARTIAL with 3 pre-registered zero-refit exposed real-Kalshi shadow looks on the fresh never-scored residual Dec 27, 2026 PT quote-time-log slice (572 snapshots → 141,206 Dec 27 rows / 3,854 tickers → 5,771 joinable ticker-sides → exclude 1,578 round-576 tickers → 1,308 YES candidates → 185 excluded [101 NHL no final box, 46 NFL missing score JAX@DAL, 36 DNP/absent, 2 ambiguous] → 1,123 settled binary YES legs / 1,123 tickers / 23 games / 1 date: NBA 686 across 12 games [assists 155, points 164, rebounds 175, threes 192] + NFL 367 across 8 games [moneyline 16, spread 199, total 152] + NHL player_points 70 across 3 games; settlement validated 1,349/1,349 NBA props vs round 576 and 124/124 NFL vs round 555), 0 promotions — FBQ-188 pooled 80–99% n=64 ΔBrier −0.003388 [−0.013555, +0.003439] (raw p 0.45266, Holm p 0.905311, null), FBQ-029 NBA all n=686 ΔBrier +0.001087 [+0.000417, +0.001855] (raw p 0.00307, Holm p 0.009222, significant harm after Holm), FBQ-029 NHL all n=70 ΔBrier +0.000298 (CI undefined: 3 game clusters < 5, Holm p 1.000, null), pooled hit 0.395370 vs mean ask 0.415031 (mean model 0.424961, ROI ceil −8.5196% [−17.9101%, +0.2981%]), descriptive NFL alt_dist-v1 total serve n=152 hit 0.322368 vs ask 0.512303 (mean model 0.526945, ROI ceil −39.0168%) and NFL spread n=199 hit 0.326633 vs ask 0.273166 (ROI ceil +12.7102% [−31.7872%, +56.7762%]), descriptive FBQ-029 NFL n=367 ΔBrier −0.003346 [−0.006445, −0.000168], descriptive GH-008 gate accepted 2 ceil / 3 cont ast+reb legs (p>=0.95 n=24), GH-010 NCAAB 0 rows, 78/78 verification checks PASS, 1,123 exposed real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: exposed single PT date settled before PREREG, YES-only complement alt-rung slice, 12 NBA / 8 NFL / 3 NHL game clusters, quote-time-log pregame quotes not fills; Dec 27 NFL totals were deep alt rungs on one low-scoring Sunday — a narrow replication of FBQ-029 NBA harm and null FBQ-188/NHL, not proof about executable edges; confidence: moderate).
