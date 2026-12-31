# Round 611 report — fresh 2026-12-27 PT late-graded leftover real-Kalshi slice (NHL 401893008-011 + NFL 401873154 JAX@DAL; all 3 shadow looks null, 0 promotions)

**Written:** 2026-12-30 ~11:30 PT. Paper only. No bets, orders, RFQs, production edits or live-DB writes. 146 exposed real-Kalshi comparisons scored; 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions.

## Lead counterargument (read first)

- This is an **exposed diagnostic on one PT date** (2026-12-27), and **every outcome settled before PREREG**. Grading-file existence/status and the non-null NFL score row were known before PREREG, and the final score of JAX@DAL was visible during metadata checks, but no model-vs-outcome arithmetic ran until after the prereg file was written.
- The cohort is a **residual selection subset**: these 147 tickers were excluded from round 577 only because their box scores / final score were missing at extraction. They are the late-graded leftovers, not a random sample. All 146 settled legs are **YES-side** and **not in the forward tracker** (`in_tracker = 0`), dominated by deep alt-line rungs (NFL spreads/totals, NHL points alt lines).
- **Only 5 game clusters** (4 NHL + 1 NFL; pooled descriptive CI exists, k=5). Each registered look has **fewer than 5 game clusters** (1 NFL game, 4 NHL games, 3-leg 80–99% band): under the frozen k≥5 rule, **CI and raw p are undefined**, Holm p = 1.0, and **no look can be a confirmed winner**.
- **All 3 looks are null and 2 of 3 point estimates are challenger-worse** (FBQ-188 +0.003195, FBQ-029 NFL +0.001818; FBQ-029 NHL −0.000481). The served model is **worse than the Kalshi ask** pooled (+0.017833 Brier) and on NFL (+0.064323), better on NHL only marginally (−0.003553). The all-146 ask-side ROI at the Kalshi ceil fee is **−24.33% with a 5-cluster CI [−51.78%, −7.50%]** (both bounds negative): buying these alt-line YES legs lost money badly on this slice. A null calibration fact, **not an edge**.

## What I tried

Queue order: CURRENT 9 and CURRENT 10 remain OPEN / WAITING (no unioned historical-tier ledger exists; no eligible live-clock capture; Nov 29 holdout adds 0 held-out OOS; Dec 28 reliability refresh already in round 575; round 450 CBB capture stayed sealed). P1 is locked BLOCKED and was not picked; P2–P6 are DONE, BLOCKED or time-gated. No OPEN Scout hypothesis was scoreable on settled real-Kalshi legs ahead of this fresh slice.

Priority queue (a)/(3) and the explicit round 577 lead: zero-refit exposed real-ask shadow validation of frozen `engine/shadow_fixes.py` on the **fresh never-scored 2026-12-27 PT late-graded leftover slice** that round 577 flagged — the 4 NHL games whose grading files now exist (mtime 2026-12-28T15:48Z, all `STATUS_FINAL`) and the NFL game whose `nfl_games.csv` score row is now present (mtime 2026-12-30T08:40Z). The Dec 28 and Dec 29 real-Kalshi slices are already scored (r603/604/607/610); the remaining Dec 29 `unmatched_player` tickers (35) and the 21 Dec 29 NCAAB AKRMASS (`401911067`) tickers have no completed scoreboard event in `data/cbb/scoreboard_20261229.json` and stay excluded. No 2026-12-30 game had settled at round start (~10:56 PT).

## Cohort and exact counts (exposed real-Kalshi prices; YES side only)

- **Candidate freeze (outcome-free preflight, `preflight_611.py`):** closed `round_577/legs_dec27_qtl_residual.csv` (sha256 `f5378aca…29b155`) rows with `exclude_reason` in `{no_final_boxscore:no_grading_file, missing_score}` = **147** canonical-YES tickers: NHL **101** player points across 4 games (401893008 26, 401893009 24, 401893010 25, 401893011 26) + NFL **46** game lines on 401873154 JAX@DAL (spread 25, total 19, moneyline 2). Ask 0.05–0.97; `model_p` 0.0107–0.9351; `0.80 <= model_p <= 0.99`: 3; tracker membership 0; **0 overlap** with the 15,087-ticker prior scored union; look ledger had 0 rows for this sample.
- **Settlement (frozen round 577 mappers, unchanged):** 147 candidates → **146 settled binary legs / 146 tickers / 5 games / 1 date (2026-12-27)**; **1 excluded** (`player_absent_from_boxscore_nonbinary_DNP_scalar`); 0 pushes, 0 contract conflicts.
  - NHL **100** (4 games): all player points, `nhl-p0-cv-selected|v3_glm`.
  - NFL **46** (1 game): spread 25, total 19, moneyline 2; sources `game_model:v2-games-frozen:nfl:spreads:elo` 25, `game_model:prior-scoring-total+alt_dist-v1 (spread R0 residual-empirical, total Normal)` 19, `game_model:v2-games-frozen:nfl:h2h:glm` 2.
  - y ones **41**, mean **0.280822**; ask 0.05–0.97; `model_p` 0.0107–0.9351; in tracker **0**, not tracker **146**; 0.80–0.99 band **3** (all NFL totals).
- **Mapper validation:** frozen NHL mapper re-settled **70/70** round 577 settled NHL legs and **208/208** round 610 settled NHL legs with **0 mismatches**; frozen NFL mapper re-settled **367/367** round 577 settled NFL legs and **13/13** round 593 settled NFL legs with **0 mismatches**.
- **Contract cross-check:** 0 of 146 tickers in `forward_tracker/results.jsonl`; **53 of 146** in `chalk_capture/data/settled.jsonl` (10 NFL + 44 NHL of the candidate set, one excluded DNP) and **53/53 agree** with mapper `y`, **0 conflicts**.

## Registered looks (zero refit; 2,000-draw game-cluster bootstrap, cluster = `game_id`, seed 20261309, Holm across 3)

| Look | n (games) | Brier model | Brier shadow | ΔBrier vs model | ΔLL vs model | CI / raw p | Holm p |
|---|---:|---:|---:|---:|---:|---|---:|
| `fbq188_pooled_p080_099_dBrier_vs_model` | 3 (1) | 0.011666 | 0.014861 | **+0.003195** | +0.015926 | undefined (n<5, k=1) | 1.0 |
| `fbq029_nhl_all_dBrier_vs_model` | 100 (4) | 0.164979 | 0.164499 | **−0.000481** | −0.003812 | undefined (k=4 < 5) | 1.0 |
| `fbq029_nfl_all_dBrier_vs_model` | 46 (1) | 0.162503 | 0.164321 | **+0.001818** | +0.006388 | undefined (k=1 < 5) | 1.0 |

- Positive ΔBrier = challenger worse. **0 of 3 looks meet the shape criterion; 0 confirmed winners; 0 promotions.** Look 1 (FBQ-188 on 3 NFL totals, all hit) shadow mean 0.882963 vs model 0.897064 (shifts toward 1); look 2 (FBQ-029 NHL) shadow mean 0.288817 vs model 0.290049; look 3 (FBQ-029 NFL) shadow mean 0.463130 vs model 0.471795.

## Descriptive (not registered)

- **Pooled (n=146, 5 games):** hit **0.280822** vs mean ask 0.354589 (mean model 0.347312); model Brier 0.164199 vs ask 0.146366 (**+0.017833**), LL 0.503984 vs 0.455851 (+0.048133); ROI ceil **−0.243263** (5-cluster CI [−0.517840, −0.075026], both bounds negative), continuous −0.234232.
- **NFL (n=46, 1 game):** hit 0.347826 vs ask 0.411522 (mean model 0.471795); model Brier 0.162503 vs ask 0.098180 (+0.064323); ROI ceil −0.188641. By market: moneyline n=2 hit 0.5 ROI −0.047619; spread n=25 hit 0.2 (ask 0.276) ROI −0.317872; total n=19 hit 0.526316 (ask 0.58) ROI −0.118166.
- **NHL (n=100, 4 games):** hit 0.250000 vs ask 0.328400 (mean model 0.290049); model Brier 0.164979 vs ask 0.168532 (−0.003553); LL 0.506868 vs ask 0.506648 (+0.000220); ROI ceil −0.274521.
- **Bands:** p≤0.50 n=113 hit 0.141593 (ask 0.271681, ROI −0.507541); 0.50<p≤0.80 n=30 hit 0.733333 (ask 0.607667, ROI +0.168969 [−0.229287, +0.409419]); 0.80<p≤0.90 n=1 hit 1.0 (ask 0.92, ROI +0.075269); p>0.90 n=2 hit 1.0 (ask 0.96, ROI +0.030928).
- **Tracker split:** all 146 are not tracker (residual QTL).
- **FBQ-191 veto:** pooled kept 123 hit 0.317073 ROI −0.187838 vs vetoed 23 hit 0.086957 ROI −0.675325 (veto rate 0.1575); NFL kept 24 hit 0.583333 ROI −0.002849 vs vetoed 22 hit 0.090909 ROI −0.647887; NHL kept 99 hit 0.252525 vs vetoed 1 hit 0. On this slice the veto again removed worse legs — descriptive only.
- **FBQ-048:** K=5 and K=10 both 0 pseudo-tickets (tail p>0.90 has 2 legs over 1 game < 5). **FBQ-190:** 0 NBA rows. **GH-010:** 0 NCAAB rows. **GH-008 / FBQ-197:** blocked (no historical fit input; no refit).

## Verification

- **205/205 independent checks PASS** off-box (Runpod) on `verify_611.py`: re-implements FBQ-188 on the 3-leg band (nfl params 0.85/−0.09/0.79) and FBQ-029 NHL/NFL Platt (0.93/−0.04; 0.90/−0.05) without calling the shadow functions, recomputes every effect/descriptive/band/veto/CI/ledger value, and confirms all CI/raw p are undefined with <5 clusters. A first verifier run failed 3 checks because of verifier bugs (rounded model_p min/max tolerance and ledger `effect` null-when-CI-undefined format); those were fixed in `verify_611.py` and the re-run passed 205/205.
- Compute: light local extraction (147 rows, 4 grading files, nice/ionice); scoring and verification off-box (Runpod first, then Agent37 only per CoS-111). Costs: scoring $0.007133 + failed verify $0.005762 + passing verify $0.007132 ≈ **$0.0200**.

## What to do next

1. Do **not** promote and do **not** rescore `shadow_fixes_post_dec27_qtl_residual_late_games_yes_2026` (3 of 3 looks used, closed).
2. Wait for settled **2026-12-30+ real-Kalshi QTL/tracker slices** and score only genuinely new tickers; do not call exposed diagnostics out of sample.
3. The remaining Dec 29 excluded tickers (35 `unmatched_player` in r604/r610 and the 21 NCAAB AKRMASS `401911067` tickers with no completed scoreboard event) stay excluded under the frozen rules; do not fold them into any closed sample.
4. The `shadow_fixes.py` real-ask family is now null on rounds 532/539/549/550/551/576/577/589/591/592/603/604/606/607/610 and this round. A promotion-grade test needs a **fresh multi-date real-ask cohort where a shadow beats the Kalshi ask** (not only the weak served model) with enough game clusters for defined CIs — not another single-date residual.
5. CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 locked BLOCKED; round 450 CBB capture stayed sealed.

VERDICT_SUMMARY: PARTIAL with 3 pre-registered zero-refit exposed real-Kalshi shadow-fix looks on the fresh never-scored settled 2026-12-27 PT late-graded leftover slice (147 r577 `no_final_boxscore:no_grading_file` / `missing_score` candidate tickers now gradable → 146 settled binary YES legs / 146 tickers / 5 games [4 NHL 100 + 1 NFL JAX@DAL 46] / 1 date; 1 excluded DNP; y ones 41 mean 0.280822; ask 0.05–0.97; model_p 0.0107–0.9351; band 0.80–0.99 3; tracker 0 / not 146; 53/53 contract agreement; mapper validation 70/70 and 208/208 NHL, 367/367 and 13/13 NFL with 0 mismatches) — all 3 looks null with undefined CI/raw p because each look has <5 game clusters (Holm 1.0), 0 confirmed winners, 0 promotions: `look1 fbq188_pooled_p080_099_dBrier_vs_model` n=3 ΔBrier +0.003195 (shadow Brier 0.014861 vs model 0.011666), `look2 fbq029_nhl_all_dBrier_vs_model` n=100 ΔBrier −0.000481 (0.164499 vs 0.164979), `look3 fbq029_nfl_all_dBrier_vs_model` n=46 ΔBrier +0.001818 (0.164321 vs 0.162503); pooled descriptive hit 0.280822 vs mean ask 0.354589, model−ask Brier +0.017833 (0.164199 vs 0.146366), LL +0.048133, ROI ceil −0.243263 [−0.517840, −0.075026]; 205/205 verification checks PASS, 146 exposed real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: exposed single-date residual late-graded selection, all outcomes settled before PREREG, only 5 game clusters and 1/4/1 per look make every registered CI/p undefined, deep alt-line YES-only legs where the served model is worse than the ask and ask-side ROI is −24.3% [CI both negative]; a null calibration fact, not an edge; confidence: moderate)
