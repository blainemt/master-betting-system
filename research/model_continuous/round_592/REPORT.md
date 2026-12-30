# Round 592 report — zero-refit real-ask shadow validation on the fresh never-scored 2026-12-28 PT NBA + NHL quote-time-log slice (all 3 looks null, 0 promotions)

**Date:** 2026-12-29 PT (outcome-free preflight 00:18 PT; PREREG 00:20 PT; extraction 00:21 PT; scoring on Agent37 01:53 PT; verification on Agent37 ~02:0x PT)
**Sample id:** `shadow_fixes_post_dec28_qtl_nba_nhl_yes_2026` (3 looks, closed)
**Work item:** Queue order step 5 / HARD RULE 2026-12-26 PT option (3) — **prospective post-Dec-18 real-ask shadow validation** of the frozen `engine/shadow_fixes.py` rules on the fresh, never-scored settled **2026-12-28 PT NBA + NHL quote-time-log slice** (11 completed games: 4 NBA + 7 NHL, all `STATUS_FINAL` in `data/raw/grading/espn_*.json`). Rounds 589 and 591 scored only the Dec 28 NCAAB residual and NCAAB tracker slices; this round does **not** rescore those samples (ticker overlap 0; 1,156 eligible YES tickers, 0 in the 81,185-ticker prior scored union).
**Status:** PARTIAL — **1,154 exposed real-Kalshi legs / 1,154 tickers / 11 games / 1 PT date** scored; **0 held-out OOS, 0 prospective legs, 0 promotions**.

## Strongest counterargument to this result (lead)

Read everything below as a **small, exposed, single-date diagnostic**, not as an out-of-sample test or an edge.

1. **Exposed, not OOS.** Every Dec 28 NBA/NHL game settled **before** [PREREG.md](PREREG.md) was written at 00:20 PT on 2026-12-29. All 3 registered looks are exposed real-Kalshi comparisons; there is no held-out OOS and no prospective leg.
2. **Only 11 game clusters, 4 of them NBA.** The pooled 80–99% look (n=98) and the NBA look (n=806) each cover **only 4 game clusters**, so under the frozen k≥5 rule their game-cluster bootstrap CI and raw p are **undefined** (treated as null, Holm p = 1.0). The one defined look (NHL, 7 clusters) has CI [−0.000157, +0.001392] crossing 0 and Holm p = 0.166875.
3. **Every look is positive (shadow WORSE than the served model).** FBQ-188 pooled ΔBrier **+0.001723**, FBQ-029 NBA **+0.000721**, FBQ-029 NHL **+0.000780** — one date, all worse sign, none significant. The served models are already worse than the Kalshi ask on this slice (pooled Brier 0.153342 vs ask 0.149214; +0.004128; LL 0.466170 vs 0.458278), so a shadow that only closes the gap to the ask is calibration toward the market, not an edge.
4. **Mixed tracker membership, not a prospective cohort.** 709 of 1,154 tickers are in `forward_tracker/log.jsonl` for `26DEC28` and 445 are not; both are included. `forward_tracker/results.jsonl` still ends at `26DEC27` (0 `26DEC28` lines).
5. **Settlement is derived from ESPN grading finals, not the official tracker settlement.** Settled from completed `data/raw/grading/espn_{nba,nhl}_<gid>.json` boxscores with the frozen PREREG mapper, validated **791/791** against round 550's already-settled Dec 26 NBA/NHL legs (0 mismatches). Two tickers were excluded as `unmatched_player` (William Wallinder DET; Elias Pettersson #25 VAN).

## Queue assignment check (before scoring)

- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same as rounds 552–591; do not invent one; skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`, n=0 / n_games=0 / n_ask=0). The December 28, 2026 printed Model % reliability refresh already exists as `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` and was not repeated. November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stayed sealed (not opened).
- **P1** is locked **BLOCKED** and **not** picked; **P2–P6** are DONE, BLOCKED or time-gated. No other OPEN Scout hypothesis was scoreable on already-settled real-Kalshi per-leg data this round.
- **Priority queue (a)/(3):** prospective post-Dec-18 real-ask shadow validation of frozen `engine/shadow_fixes.py`. The Dec 28 NBA + NHL cut was the remaining unsettled-by-prior-rounds slice on disk (11 games, all completed; 0 of its 1,156 eligible YES tickers in the prior scored union; `forward_tracker/results.jsonl` still ends `26DEC27`).

## What was tried

Per [PREREG.md](PREREG.md); all counts and arithmetic independently re-checked off-box by `verify_592.py` (**259/259 checks PASS**, `verification.json`).

- **Outcome-free preflight (`preflight_592.py`):** 600 quote-time-log snapshots scanned (range 2026-12-28T18:41Z..2026-12-29T03:16Z) → 62,340 Dec-28 NBA/NHL rows → 39,292 eligible pregame pre-tip rows (both sides) → 1,156 eligible tickers both sides → **1,156 eligible canonical-YES tickers** with **0** in the 81,185-ticker scored union → 1,156 candidates / 11 games (NBA 806 across 4 games: assists 166, points 201, rebounds 225, threes 214; NHL 350 across 7 games: player points 350 before the 2 unmatched exclusions; model source `nba-p0-cv-selected|v3_glm` 380, `nba-p0-cv-selected|v3_glm_empirical` 426, `nhl-p0-cv-selected|v3_glm` 350; ask 0.02–0.99; `model_p` 0.01–0.99; bands `p<=0.50` 823, `0.50<p<=0.80` 235, `0.80<p<=0.90` 69, `p>0.90` 29, `0.80<=p<=0.99` 98; lines 0.5–39.5 half-integers; tracker membership 711 in / 445 not).
- **Cohort rule (frozen in PREREG):** pregame/ask_valid/`minutes_to_tip>0`/`0<ask<1`/`0<model_p<1`/`side in {yes,no}`; last row by `snapshot_ts_utc` per `(ticker, side)`; canonical YES side only; exclude tickers in the prior scored union; settle from completed ESPN grading JSONs. Result: **1,154 settled binary YES legs / 11 games / 1 date** (NBA 806: assists 166, points 201, rebounds 225, threes 214; NHL 348: player points 348); `y` ones 424, mean `y` 0.367418; `in_tracker` 709 / `not_tracker` 445; settlement mapper validated **791/791** against round 550 (0 mismatches).
- **Zero-refit evaluation on Agent37** (1 shard, cost $0.00021553 scoring + $0.00021553 verification; 1 earlier verify run failed only two tracker-mask index checks that were a verifier bug, fixed and re-run to 259/259): frozen `engine/shadow_fixes.py` rules on this slice, 2,000-draw game-cluster bootstrap seed **20261302**, Holm across the 3 looks.

### Registered looks (3; all exposed real-Kalshi)

1. `fbq188_pooled_p080_099_dBrier_vs_model` — n=98 / 4 games, ΔBrier **+0.001723** (CI/raw p undefined: 4 clusters; Holm p 1.000, **null**; shadow Brier 0.075979 vs model 0.074256; mean shadow 0.852724 vs model 0.873927 vs ask 0.889796; hit 0.918367; ΔLL +0.009371).
2. `fbq029_nba_all_dBrier_vs_model` — n=806 / 4 games, ΔBrier **+0.000721** (CI/raw p undefined: 4 clusters; Holm p 1.000, **null**; shadow Brier 0.159224 vs model 0.158503; ΔLL +0.002173; mean shadow 0.385944 vs model 0.391181 vs ask 0.413908).
3. `fbq029_nhl_all_dBrier_vs_model` — n=348 / 7 games, ΔBrier **+0.000780** [−0.000157, +0.001392] (raw p 0.055625, **Holm p 0.166875, null**; shadow Brier 0.142168 vs model 0.141388; ΔLL +0.003126 [−0.000310, +0.005423]; mean shadow 0.238980 vs model 0.235604 vs ask 0.270747).

0 of 3 looks meet the pre-registered shape criterion; **0 promotions**; no production change, no model edit.

### Descriptive (not registered)

- **Overall pooled:** hit 0.367418 vs mean ask 0.370737 (mean model 0.344265; Brier model 0.153342 vs ask 0.149214, model worse by +0.004128; LL 0.466170 vs 0.458278; ROI at Kalshi ceil fee −0.049306 [−0.127890, +0.053775]; continuous −0.037601).
- **NBA:** hit 0.409429 vs mean ask 0.413908 (mean model 0.391181; Brier model 0.158503 vs ask 0.154630; ROI ceil −0.047069). By market hit / mean ask / Brier model: assists n=166 0.439759 / 0.397169 / 0.150035; points n=201 0.402985 / 0.409751 / 0.176417; rebounds n=225 0.444444 / 0.475644 / 0.164056; threes n=214 0.355140 / 0.365888 / 0.142407.
- **NHL player points:** hit 0.270115 vs mean ask 0.270747 (mean model 0.235604; Brier model 0.141388 vs ask 0.136670; ROI ceil −0.057077 [−0.115132, +0.005778]).
- **Bands:** `p<=0.50` n=821 hit 0.211937 (model Brier 0.144971); `0.50<p<=0.80` n=235 hit 0.680851; `0.80<p<=0.90` n=69 hit 0.884058; `p>0.90` n=29 hit 1.000000 vs mean ask 0.933103.
- **Tracker membership:** `in_tracker` n=709 hit 0.355430 (mean ask 0.352172, Brier model 0.139021); `not_tracker` n=445 hit 0.386517 (mean ask 0.400315, Brier model 0.176158).
- **FBQ-191 veto descriptive:** pooled kept 1,077 hit 0.364903 vs vetoed 77 hit 0.402597 (veto rate 0.0667); NBA kept 734 / vetoed 72; NHL kept 343 / vetoed 5.
- **FBQ-048:** K=5 and K=10 both **0** pseudo-tickets (single date; the `model_p>=0.90` tail spans only 4 games).
- **FBQ-190 NBA pts+tpm OO:** n=44 pairs / 4 games, empirical joint hit 0.318182 vs mean independent ask product 0.235436 (lift 1.3515; Brier ind 0.214516 vs FBQ-190 0.206370).
- **GH-010 NCAAB:** 0 rows. **GH-008 / FBQ-197:** blocked (historical fit input `fs_nba_base.parquet` absent on disk; no refit on this slice). Blocked covariates unchanged (FBQ-092/106/107/112/128/134/159/196).

## Counts vs real Kalshi prices

- **1,154 exposed real-Kalshi comparisons** (1,154 unique tickers, 11 games, 1 PT date; ask 0.02–0.99; mean ask 0.370737; realized hit 0.367418).
- **0 prospective legs**, **0 held-out OOS**, **0 clock snapshots**, **0 promotions**.
- **259/259 verification checks PASS** (`verify_592.py` / `verification.json`), including independent re-computation of all 3 look effects/CIs/Holm, the FBQ-029/FBQ-188 shadow formulas, the fee/ROI arithmetic, the FBQ-191 veto counts and the FBQ-190 pairs.
- Cost: **$0.00064659** total Agent37 for this round (scoring batch $0.00021553 + one failed verify batch $0.00021553 caused by a verifier tracker-mask index bug + passing verification batch $0.00021553).

## What to do next

1. **Do not promote** FBQ-029, FBQ-188/202, FBQ-191 or any shadow rule from this slice; do not change production or the served models.
2. Do not rescore `shadow_fixes_post_dec28_qtl_nba_nhl_yes_2026` (3 of 3 looks used). Its 1,154 tickers are now in the scored union.
3. Wait for **Dec 29 PT** settled QTL/tracker slices (NBA/NHL/NCAAB) and score only genuinely new tickers under a fresh sample id. `forward_tracker/results.jsonl` still ends `26DEC27`; when official Dec 28 tracker results land, check the ESPN-derived `y` against them and note any correction.
4. Pool fresh NBA/NHL real-ask dates under one new prereg before any conclusion on FBQ-029 (four single-date NBA looks now all show the shadow equal or worse than the served model, and the served model is worse than the ask); for GH-010 NCAAB pool fresh dates under its own prereg.
5. CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED and is never picked.

**Confidence:** high in the counts, exclusion overlap, settlement validation, rule arithmetic and 259/259 verification; moderate in the slice-specific null (exposed single date, 11 game clusters, only 4 NBA clusters so two looks have undefined CIs, all three point estimates positive/worse, served model worse than ask, mixed tracker membership); low in any general claim or tradable-edge claim (0 held-out OOS, not an executable price).

VERDICT_SUMMARY: PARTIAL with 3 pre-registered zero-refit exposed real-Kalshi shadow looks on the fresh never-scored 2026-12-28 PT NBA + NHL quote-time-log slice (600 snapshots → 62,340 Dec 28 NBA/NHL rows → 39,292 eligible pregame pre-tip rows both sides → 1,156 eligible canonical-YES tickers / 0 in the 81,185-ticker scored union → 2 `unmatched_player` excluded → 1,154 settled binary YES legs / 1,154 tickers / 11 games / 1 date: NBA 806 across 4 games [assists 166, points 201, rebounds 225, threes 214; model sources `nba-p0-cv-selected|v3_glm` 380 and `|v3_glm_empirical` 426], NHL 348 player points across 7 games [`nhl-p0-cv-selected|v3_glm`]; `y` ones 424, mean 0.367418; in_tracker 709 / not_tracker 445; settled from completed `data/raw/grading/espn_{nba,nhl}_*.json` finals, mapper validated 791/791 against round 550 with 0 mismatches), 0 promotions — `fbq188_pooled_p080_099_dBrier_vs_model` n=98 / 4 games ΔBrier +0.001723 (CI/raw p undefined: 4 clusters; Holm p 1.000, null; shadow Brier 0.075979 vs model 0.074256; ΔLL +0.009371), `fbq029_nba_all_dBrier_vs_model` n=806 / 4 games ΔBrier +0.000721 (CI/raw p undefined: 4 clusters; Holm p 1.000, null; shadow Brier 0.159224 vs model 0.158503; ΔLL +0.002173), `fbq029_nhl_all_dBrier_vs_model` n=348 / 7 games ΔBrier +0.000780 [−0.000157, +0.001392] (raw p 0.055625, Holm p 0.166875, null; shadow Brier 0.142168 vs model 0.141388; ΔLL +0.003126 [−0.000310, +0.005423]), pooled hit 0.367418 vs mean ask 0.370737 (mean model 0.344265, Brier model 0.153342 vs ask 0.149214, ROI ceil −0.049306 [−0.127890, +0.053775], continuous −0.037601), NBA Brier model 0.158503 vs ask 0.154630 (ROI ceil −0.047069), NHL Brier model 0.141388 vs ask 0.136670 (ROI ceil −0.057077 [−0.115132, +0.005778]), descriptive FBQ-191 kept 1,077 hit 0.364903 vs vetoed 77 hit 0.402597, FBQ-048 K=5/K=10 0 pseudo-tickets, FBQ-190 NBA pts+tpm OO n=44 lift 1.3515, 259/259 verification checks PASS, 1,154 exposed real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: exposed single PT date settled before PREREG, 11 game clusters with only 4 NBA so two looks have undefined CIs, all three look point estimates positive/worse and the served models are worse than the Kalshi ask on every sport, mixed tracker membership, and settlement from completed ESPN grading finals rather than official tracker results that still end `26DEC27` — a narrow calibration fact on a small fresh real-ask slice, not proof about executable edges; confidence: moderate)
