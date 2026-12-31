# GH-039 — StatScout Trust-Score Composite Ablation vs Raw Ask

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Hypothesis supported: neither the published hand-weighted trust composite nor a coverage-gated cross-book consensus feature carries incremental out-of-sample edge over the (recalibrated) ask once calibrated per sport; apparent component signal is ≤0.0004 log-loss with no fee-positive selection mass, and coverage-bucket "edge" is vig allocation between YES/NO sides, not mispricing.

## Design (what was actually run)

- **Sources.** GitHub scout `research/discovery/github_scout/2026-12-30.md` (SamAduG1/statscout trust score = 0.30 hitRate + 0.20 sampleSize + 0.25 lineDeviation + 0.15 recentTrend + 0.10 bookmakerConsensus; wpimedia1/The-Matchup & basketball_reference_web_scraper name handling; swar/nba_api game-log provenance). The test-plan files `fs_nba_dataset.parquet` / `fs_nfl_dataset.parquet` do not exist in this workspace; the actual equivalents `fs_nba_base.parquet` (73,943 NBA main-line player-games) and `fs_parlay_legs.parquet` (main-line `alt_dist==0` subset) were used, exported by the audited v1 prep scaffold into `gh039_work/inputs/` (194,536 legs).
- **Real-vig gate (CoS-064①).** Historical legs: NBA `consensus_main` 146,292; NFL/NHL `book_contract` 32,598 / 15,646. All `translated_main_fair` synthetic rows (fair≡ask) were excluded at prep and are never used for any ROI claim; every ask/ROI below is on real-vig sportsbook consensus or real Kalshi asks, reported separately.
- **Odds coverage from `odds_hist.db` (read-only, `?mode=ro` URI only).** Exact-line distinct-book counts per (event, market, player, line): `n_books_close` = distinct books quoting that exact line in the final 6h pre-tip, `n_books_all` = ever. Commence times converted UTC→America/New_York ET slate dates before joining (no UTC `[:10]` slicing). Join audit: NBA trailing-log coverage 98.3%, close-coverage 100.0% (mean 5.00 books); NFL 91.1% / 98.0% (mean 4.47); NHL 91.6% / 99.1% (mean 4.47).
- **Leakage controls.** Components recomputed from player game logs with strictly prior dates only (`searchsorted(left)` on date ordinal; same-day games excluded — unit-smoke verified), deduped by player+date, DNP/empty-stat games excluded by the log extracts, names normalized (accents/suffixes stripped; ambiguous keys dropped in Kalshi resolution). Nov 28–29 excluded at prep. Season-by-season walk-forward: train `2023-24`→test `2024-25`, train `2023-24+2024-25`→test `2025-26` (zero future leakage; standardizers, market dummies and Platt recalibration fit on train folds only).
- **Component operationalization (StatScout transforms are unpublished; license none/unknown, so no code was vendored).** For side s∈{YES,NO}: H = trailing hit rate of the backed side at the current line (expanding prior window, ≥3 prior games); N = min(n_prior,30)/30; L = 1/(1+|z|), z=(line−prior_mean)/prior_sd (v1 reconstruction); T = 0.5+0.5·tanh(recent-trend z). Composite S renormalizes the exact StatScout weights 0.30/0.20/0.25/0.15/0.10 over present [0,1] components (core H∧N required). Because v1's L/T are unsigned (identical for YES and NO legs of the same game — a side-flip flaw), side-aware corrections were added as separate arms: z_side (signed toward backed side), trend_side, L_sa=sigmoid(z_side), T_sa, composite S_sa.
- **Models.** B0 = ask_logit Platt (+market dummies); B1..B5 = B0 + one component (H, Nlog, Labs|z|, Traw, Clog; side-aware B3s/B4s); B6/B6s = B0 + all five raw components (orig/side-aware); B7/B7s = composite only (exact weights, logistic-calibrated on train); B8/B8s = B0 + composite; B9/B9s = GBDT on the same features. Raw (uncalibrated) ask reported as baseline too.
- **Inference.** Date-clustered bootstrap (R=1000) for ΔBrier and Δlog-loss vs B0 and for selection ROI; Benjamini–Hochberg + Holm over the predeclared 45-cell Arm-A family (15 models × 3 sports) and over the transfer selection family. Fee = `ceil(0.07·p·(1−p)·100)/100` per contract; selection = p_model > ask+fee; edge = mean(hit−ask−fee); ROI = edge/mean(ask). No maker claim is made anywhere (taker only), so the FBQ-400 maker adverse-selection sim gate does not apply (CoS-064③). Heavy compute ran on Agent37
  (8 GB sandbox, 62 s job); local work limited to smoke tests, corrected Arm-C
  recomputation from the saved OOS panel, and formatting.

## Arm A — historical walk-forward (main lines, real-vig asks)

| Sport | n OOS | Raw ask logloss (slope) | B0 logloss | B6s Δlogloss vs B0 | B8s Δlogloss | B7s composite-only Δlogloss | B9s GBDT Δlogloss |
|---|---|---|---|---|---|---|---|
| NBA | 97,128 | 0.68540 (1.035) | 0.68301 | -0.000188 | -0.000152 | 0.007676 | 0.005117 |
| NFL | 22,946 | 0.68867 (1.129) | 0.68641 | -0.000362 | 0.000072 | 0.006546 | 0.024270 |
| NHL | 10,904 | 0.68398 (0.831) | 0.68146 | 0.000329 | -0.000046 | 0.007815 | 0.036715 |

Key single-component increments and multiplicity (Δ vs B0; negative = improvement):

| Cell | ΔBrier | 95% date-CI | p | BH q | Δlogloss | Fee-selected legs (ROI) |
|---|---|---|---|---|---|---|
| NBA B1_hit | -0.000118 | [-0.000263, 0.000032] | 0.1180 | 0.2160 | -0.000238 | 1 (-1.044) |
| NBA B2_n | 0.000000 | [0.000000, 0.000000] | 0.0010 | 0.0028 | 0.000000 | 0 (—) |
| NBA B3s_zside | -0.000032 | [-0.000165, 0.000105] | 0.6520 | 0.7156 | -0.000061 | 112 (-0.106) |
| NBA B4s_trendside | 0.000007 | [-0.000057, 0.000080] | 0.8440 | 0.8440 | 0.000016 | 9 (-0.067) |
| NBA B5_consensus | -0.000000 | [-0.000001, -0.000000] | 0.0010 | 0.0028 | -0.000001 | 0 (—) |
| NBA B6s_all5_sa | -0.000093 | [-0.000240, 0.000051] | 0.2340 | 0.3291 | -0.000188 | 11 (-0.042) |
| NBA B8s_ask_scout_sa | -0.000075 | [-0.000137, -0.000013] | 0.0220 | 0.0495 | -0.000152 | 0 (—) |
| NBA B7s_scout_sa | 0.003748 | [0.003213, 0.004284] | 0.0010 | 0.0028 | 0.007676 | 19642 (-0.117) |
| NFL B4s_trendside | -0.000198 | [-0.000323, -0.000073] | 0.0010 | 0.0028 | -0.000402 | 7 (0.580) |
| NFL B6s_all5_sa | -0.000180 | [-0.000321, -0.000046] | 0.0080 | 0.0200 | -0.000362 | 7 (0.580) |
| NFL B3s_zside | -0.000015 | [-0.000030, -0.000001] | 0.0400 | 0.0818 | -0.000031 | 0 (—) |
| NFL B8s_ask_scout_sa | 0.000036 | [-0.000035, 0.000108] | 0.3200 | 0.4114 | 0.000072 | 0 (—) |
| NFL B7s_scout_sa | 0.003184 | [0.002185, 0.004176] | 0.0010 | 0.0028 | 0.006546 | 2699 (-0.143) |
| NHL B1_hit | 0.000014 | [-0.000017, 0.000042] | 0.3300 | 0.4125 | 0.000030 | 0 (—) |
| NHL B6s_all5_sa | 0.000152 | [-0.000078, 0.000376] | 0.1620 | 0.2514 | 0.000329 | 2 (-1.057) |
| NHL B7s_scout_sa | 0.003821 | [0.001967, 0.005628] | 0.0010 | 0.0028 | 0.007815 | 3226 (-0.073) |

- **Composite-only (exact StatScout weights) is significantly worse than the ask in every sport** (ΔBrier +0.0032…+0.0047, BH q≈0.003; calibration slopes 1.28 NBA / 1.71 NFL / 2.44 NHL orig — overconfident), with historical fee-adjusted selection ROI −7.4%…−14.3%. Side-aware correction (B7s) does not rescue it (slopes 1.47 / 1.94 / 1.93).
- **Components added to the ask are economically zero.** Largest improvements: NFL trend_side Δlogloss −0.00040 (BH q=0.003) and NBA ask+composite_sa −0.00015; both select essentially no legs after fees (NFL B4s/B6s: 7 legs; NBA B8s: 0). Sample-size (B2_n) increments are ±1e-7…1e-6 ΔBrier — several sit at the bootstrap p-floor (p=0.001 at R=1000) in the *worse* direction; magnitude, not p, is the operative fact. Consensus coverage (B5) increments ≈1e-7…1e-6. GBDT (B9/B9s) is worse than B0 everywhere (Δlogloss +0.005…+0.037).
- **80–95% historical band is underpowered on main lines** (NBA 155 legs, NFL 23, NHL 13 OOS): B6s/B8s logloss ≈ raw ask there (NBA 0.4978/0.5023 vs raw 0.4991). The powered 80–95% test is the real-Kalshi transfer below.

## Arm C — does coverage > k identify mispricing? (corrected, per-side)

Worker-v2's pooled Arm C is superseded: for each player-game, YES+NO residuals sum to −(total overround), so pooled residual CIs are deterministic artifacts. Per-side residuals (hit−ask) by exact-line close coverage, from the saved OOS panel (130,978 legs):

| Side | Books 1 | 2 | 3–4 | 5–6 | 7+ | ≥5 minus ≤2 |
|---|---|---|---|---|---|---|
| YES | -0.0486 (n=5,391) | -0.0509 (n=5,875) | -0.0553 (n=19,257) | -0.0510 (n=24,461) | -0.0381 (n=10,166) | +0.0031 |
| NO | -0.0207 (n=5,391) | -0.0195 (n=5,875) | -0.0120 (n=19,257) | -0.0163 (n=24,461) | -0.0298 (n=10,166) | -0.0007 |

- **No coverage bucket on either side has positive residual** (all −0.012…−0.055; the lone n=121 zero-book NO cell, +0.033, has a CI spanning 0). Buying any side at the consensus ask loses the vig in every bucket. High-vs-low coverage differences (+0.0031 YES / −0.0007 NO) are mirror vig allocation between sides (NO-side haircut rises to 0.065 at 7+ books while YES stays ≈0.033), i.e. the wide-book/low-haircut artifact the hypothesis predicts — not same-line mispricing. B5 (Clog added to ask) Δ ≈ 0 confirms the model-level version.
- **Sample size:** ask B0 logloss by prior-games bucket — <8 games (n=2,182): B6s 0.68129 vs B0 0.68167; 8–29 (n=16,618): 0.68472 vs 0.68538; ≥30 (n=110,844): 0.68314 vs 0.68324. The composite gains nothing material in thin-history legs either (and selects ~no legs there).

## Arm B — frozen transfer to real Kalshi asks (80–95% gating)

- **Prediction audit (k85, ask∈[0.85,0.95]):** player matched NBA 98.3% (6,105 legs), NFL 68.5% (5,148), NHL 99.6% (1,059) of 12,312 real-Kalshi legs over 46 dates (Nov 28–29 excluded).
- **F3 coverage gate (CoS-064②): PASS on the full Dec-2026 panel** — 53,206 rows / 26,678 tickers (≈2 snapshots per ticker) over 18 ET slate dates (≥15 dates, ≥23k legs). Matched NBA+NHL subset: 27,363 legs / 16 dates (NBA 23,122, NHL 4,241). ET slate dates used throughout; no UTC slicing.
- **Buy-all (raw ask+fee) in the gated bands:** k85 NBA ROI −1.63% (date-CI edge [−0.0229,−0.0060]), NFL −1.22% ([−0.0284,+0.0057]), NHL −2.08% ([−0.0474,+0.0061]); F3 80–95 NBA −2.32% ([−0.0340,−0.0087]), NHL −0.67% ([−0.0281,+0.0154]).
- **Model selection in-band:** ask-based models (B0/B6s/B8s) select **0 legs** in every 85–95/80–95 cell (recalibrated probabilities never clear ask+fee), except NFL k85 B6s: 372 legs, ROI +0.24% (edge +0.0022, CI [−0.0403,+0.0358], BH q=1.0 — indistinguishable from zero). Composite-only B7s selects 0 legs in-band but loses heavily out-of-band on F3 all-asks (NBA −16.8% ROI, 11,514 legs; NHL −16.3%, 2,069 legs; both edge CIs entirely <0). GBDT similarly negative. Transfer log-losses: B6s/B8s ≈ B0 in-band (e.g. F3 NBA 80–95: 0.3875/0.3875 vs B0 0.3878); B7s catastrophic (0.52–0.65).

## Verdict and limits

**NO EDGE.** The exact-weight StatScout composite is a significantly worse probability model than the raw/recalibrated ask in all three sports and loses money after fees on both historical real-vig legs and frozen real-Kalshi transfer. Adding its components (either unsigned or side-aware) or a same-line book-coverage feature to the ask yields Δlog-loss ≤0.0004 with no fee-positive selection mass in any sport/band after BH/Holm correction; coverage>k buckets show no positive per-side residual — differences are vig allocation between YES/NO, exactly the thin-book/sample-size artifacts hypothesized.

Limits: (1) StatScout's exact component transforms are unpublished — two faithful operationalizations (unsigned v1; side-aware) were tested, neither shows edge, but an unpublished variant could differ. (2) Trailing windows are expanding (≥3 prior games) rather than a fixed last-N slider; the file-native last-30 prior features were not separately ablated. (3) Historical main-line 80–95% cells are tiny (≤155 legs); the powered band test is the Kalshi transfer, where NFL player matching is only 68.5% and F3 rows carry ≈2 snapshots/ticker (date-clustered CIs used). (4) Historical asks are sportsbook consensus (real-vig), not Kalshi fills; no maker/RFQ claim is made.

Artifacts: worker `gh039_work/gh039_worker_v2.py`; corrected Arm C `gh039_work/gh039_armc_corrected.py`; OOS panel `gh039_work/agent37_out4/000/output/gh039_oos.parquet` (130,978 legs); this report + JSON (`gh039_scout_003_trust_composite_ablation.json`, incl. superseded pooled Arm C flagged). Research only; no bets placed, no live models touched, `odds_hist.db` opened read-only only.
