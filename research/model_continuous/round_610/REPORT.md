# Round 610 report — fresh 2026-12-29 PT late-graded real-Kalshi slice (NBA 401910214/15/16 + NHL 401893024-27; all 3 shadow looks null, 0 promotions)

**Written:** 2026-12-30 ~10:55 PT. Paper only. No bets, orders, RFQs, production edits or live-DB writes. 846 exposed real-Kalshi comparisons scored; 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions.

## Lead counterargument (read first)

- This is an **exposed diagnostic on one PT date** (2026-12-29), and **every outcome settled before PREREG**. Grading-file existence/completed status was known before PREREG, but no model-vs-outcome arithmetic ran until after the prereg file was written.
- The cohort is a **residual selection subset**: these 869 tickers were excluded from round 604 only because their 7 grading files were missing at 23:14 PT Dec 29. They are the late-graded leftovers, not a random sample.
- **Each registered look has fewer than 5 game clusters** (3 NBA games, 4 NHL games, 3 games in the pooled 80–99% band). The frozen game-cluster bootstrap returns **undefined CI and raw p** under the k < 5 rule, so Holm p = 1.0 and **no look can be a confirmed winner** this round. Only point estimates exist.
- **Every shadow rule is challenger-worse than the served model in Brier** (+0.001180 / +0.001379 / +0.000616) and in log loss (+0.007382 / +0.003738 / +0.000774). The served model itself is also worse than the Kalshi ask on this slice (pooled model−ask Brier +0.003535; hit 0.374704 vs mean ask 0.364031). Shadows worsen Brier against a model that already loses to the ask.
- Pooled ROI at the ceil fee is **−1.27% with a 7-cluster CI crossing zero** [−11.23%, +6.60%]; continuous-fee ROI −0.02%. A null calibration fact, **not an edge**.

## What I tried

Queue order: CURRENT 9 and CURRENT 10 remain OPEN / WAITING (no unioned historical-tier ledger exists; no eligible live-clock capture; Nov 29 holdout adds 0 held-out OOS; Dec 28 reliability refresh already in round 575; round 450 CBB capture stayed sealed). P1 is locked BLOCKED and was not picked; P2–P6 are DONE, BLOCKED or time-gated. No OPEN Scout hypothesis was scoreable on settled real-Kalshi legs ahead of this fresh slice.

Priority queue (a)/(3): zero-refit exposed real-ask shadow validation of frozen `engine/shadow_fixes.py` on the **fresh never-scored 2026-12-29 PT leftover slice** that rounds 604/607/609 flagged: NBA 401910214/15/16 and NHL 401893024–27. Their grading files appeared at 08:33 PT Dec 30 and all 7 report STATUS_FINAL.

## Cohort and exact counts (exposed real-Kalshi prices; YES side only)

- **Candidate freeze (outcome-free preflight, `preflight_610.py`):** closed `round_604/legs_dec29_qtl_nba_nhl_yes.csv` (sha256 `b8995ac0…559f9`) rows with `y` NaN and `game_id` in the 7 games = **869** canonical-YES tickers: NBA **655** (401910214 222, 401910215 225, 401910216 208) and NHL **214** (401893024 70, 401893025 46, 401893026 50, 401893027 48). Ask 0.02–0.99; `model_p` 0.0100–0.986226; lines 0.5–39.5; side all yes; 0.80–0.99 band 76; tracker membership 509 / 360; **0 overlap** with the 16,325-ticker prior scored union; look ledger had 0 rows for this sample.
- **Settlement (frozen round 604 mapper, unchanged):** 869 candidates → **846 settled binary legs / 846 tickers / 7 games / 1 date (2026-12-29)**; **23 excluded `unmatched_player`**; 0 pushes, 0 DNP, 0 scalar/void, 0 contract conflicts; **846/846 binary cross-check agreement** with `forward_tracker/results.jsonl` and `chalk_capture/data/settled.jsonl`.
  - NBA **638** (3 games): assists 131, points 153, rebounds 163, threes 191; sources `nba-p0-cv-selected|v3_glm` 322 / `nba-p0-cv-selected|v3_glm_empirical` 316.
  - NHL **208** (4 games): player points; all `nhl-p0-cv-selected|v3_glm`.
  - y ones **317**, mean **0.374704**; ask 0.02–0.99; `model_p` 0.01–0.986226; in tracker **496**, not tracker **350**; 0.80–0.99 band **73** (all NBA).
- **Mapper validation:** r604 settled cohort **1,322/1,322 agree, 0 mismatches**; r607 cohort 248 rows → 173 NBA rows mapped **173/173 agree, 0 mismatches** (75 NCAAB rows are not handled by the NBA/NHL mapper and are not part of this cohort).

## Registered looks (zero refit; 2,000-draw game-cluster bootstrap, cluster = `game_id`, seed 20261308, Holm across 3)

| Look | n (games) | Brier model | Brier shadow | ΔBrier vs model | ΔLL vs model | CI / raw p | Holm p |
|---|---:|---:|---:|---:|---:|---|---:|
| `fbq188_pooled_p080_099_dBrier_vs_model` | 73 (3) | 0.084384 | 0.085564 | **+0.001180** | +0.007382 | undefined (k=3 < 5) | 1.0 |
| `fbq029_nba_all_dBrier_vs_model` | 638 (3) | 0.148260 | 0.149639 | **+0.001379** | +0.003738 | undefined (k=3 < 5) | 1.0 |
| `fbq029_nhl_all_dBrier_vs_model` | 208 (4) | 0.153922 | 0.154537 | **+0.000616** | +0.000774 | undefined (k=4 < 5) | 1.0 |

- Positive ΔBrier = challenger worse. **0 of 3 looks meet the shape criterion; 0 confirmed winners; 0 promotions.** All three point estimates are challenger-worse than the served model, so no promotion path is opened.

## Descriptive (not registered)

- **Pooled (n=846, 7 games):** hit 0.374704 vs mean ask 0.364031 (mean model 0.342955); model Brier 0.149652 vs ask 0.146117 (**+0.003535**), LL 0.460615 vs 0.451313 (+0.009302); ROI ceil **−0.012707** (7-cluster CI [−0.112292, +0.066021], crosses zero), continuous −0.000246.
- **NBA (n=638, 3 games):** hit 0.404389 vs ask 0.395361; model Brier 0.148260 vs ask 0.144758 (+0.003502); ROI ceil −0.015680. **NHL (n=208, 4 games):** hit 0.283654 vs ask 0.267933; model Brier 0.153922 vs ask 0.150286 (+0.003636); ROI ceil +0.000509.
- **Bands:** p≤0.50 n=607 hit 0.217463 / ask 0.216689; 0.50<p≤0.80 n=166 hit 0.716867 / ask 0.673072; 0.80<p≤0.90 n=52 hit 0.865385 / ask 0.869615; p>0.90 n=21 hit 1.000000 / ask 0.928095.
- **Tracker split:** in tracker n=496 hit 0.340726 ROI −0.074986; not tracker n=350 hit 0.422857 ROI +0.069519.
- **FBQ-191 veto:** kept 782 hit 0.369565 ROI −0.025788; vetoed 64 hit 0.437500 ROI +0.146132 [0.014760, 0.715266] (5 games). On this slice the veto removed better legs — descriptive only.
- **FBQ-048:** K=5 and K=10 both 0 pseudo-tickets (tail p>0.90 has 21 legs over 3 games < 5).
- **FBQ-190:** NBA pts+tpm OO n=40 pairs / 3 games, empirical joint hit 0.450000 vs mean independence ask product 0.226273 (lift 1.9888); Brier 0.241811 vs ind 0.283146 (descriptive, 3 games, not a rule).
- **GH-010:** 0 NCAAB rows. **GH-008 / FBQ-197:** blocked (no historical fit input; no refit).

## Verification

- **246/246 independent checks PASS** off-box on Agent37, both before registering the 3 looks (`--prepare`) and after registering them in `research/model_continuous/LOOK_LEDGER.jsonl` (look_count 3 for the sample). The verifier re-implements the FBQ-188/202 and FBQ-029 arithmetic independently, recomputes every metric, and confirms all CI/raw p are undefined with <5 clusters.
- Compute: light local extraction (869 rows, 7 grading files, nice/ionice); scoring and both verifications on Agent37 (CoS-108/CoS-111), 3 runs at $0.00021553 each ≈ $0.00065 total.

## What to do next

1. Do **not** promote and do **not** rescore `shadow_fixes_post_dec29_qtl_late_games_yes_2026` (3 of 3 looks used, closed).
2. Wait for settled **2026-12-30+ real-Kalshi QTL/tracker slices** and score only genuinely new tickers; do not call exposed diagnostics out of sample.
3. The remaining Dec 29 excluded `unmatched_player` tickers (35 in r604: 16 on NBA 401910213, 17 on NBA 401910218, 2 on NHL 401893019) stay excluded under the frozen rules; do not fold them into this or a closed sample.
4. The `shadow_fixes.py` real-ask family is now null on rounds 532/539/549/550/551/576/577/589/591/592/603/604/606/607 and this round. A promotion-grade test needs a **fresh multi-date real-ask cohort where a shadow beats the Kalshi ask** (not only the weak served model) with enough game clusters for defined CIs — not another single-date residual.
5. CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 locked BLOCKED; round 450 CBB capture stayed sealed.

VERDICT_SUMMARY: PARTIAL with 3 pre-registered zero-refit exposed real-Kalshi shadow-fix looks on the fresh never-scored settled 2026-12-29 PT late-graded slice (869 r604 `missing_grading_file` candidate tickers for 7 games now STATUS_FINAL → 846 settled binary YES legs / 846 tickers / 7 games [3 NBA 638 + 4 NHL 208] / 1 date; 23 excluded `unmatched_player`; y ones 317 mean 0.374704; ask 0.02–0.99; model_p 0.01–0.986226; band 0.80–0.99 73; tracker 496 / not 350; 846/846 contract agreement; mapper validation 1,322/1,322 and 173/173 NBA with 0 mismatches) — all 3 looks null with undefined CI/raw p because each look has <5 game clusters (Holm 1.0), 0 confirmed winners, 0 promotions: `look1 fbq188_pooled_p080_099_dBrier_vs_model` n=73 ΔBrier +0.001180 (shadow Brier 0.085564 vs model 0.084384), `look2 fbq029_nba_all_dBrier_vs_model` n=638 ΔBrier +0.001379 (0.149639 vs 0.148260), `look3 fbq029_nhl_all_dBrier_vs_model` n=208 ΔBrier +0.000616 (0.154537 vs 0.153922); pooled descriptive hit 0.374704 vs mean ask 0.364031, model−ask Brier +0.003535 (0.149652 vs 0.146117), LL +0.009302, ROI ceil −0.012707 [−0.112292, +0.066021]; 246/246 verification checks PASS, 846 exposed real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: exposed single-date residual late-graded selection, all outcomes settled before PREREG, only 3/3/4 game clusters make every registered CI/p undefined, and every shadow rule worsens Brier and log loss against a served model that is already worse than the ask; a null calibration fact, not an edge; confidence: moderate)
