# CLA-554 — Cross-Sport Transfer: "Not done"

Research only. I placed no bets, sent no RFQs, opened no database, edited no production code and ran no git command that changes state. Every game and leg dated 2026-12-27 or later was dropped on load, so the holdout stays sealed. Run on December 28, 2026, 02:00–02:30 PT. `python3` worked in this session, so every number below comes from the executed scripts in `research/claude_architect/reports/CLA-554_scripts/`.

## Executive summary

1. **The topic is a status heading, not a hypothesis.** "Not done" is the last section of `research/discovery/2026-12-26_discovery.md:40-41`. It lists sources the scout did not reach: Kaggle winners, r/sportsbook, r/NBAanalytics and other subreddits. This is the same heading-as-topic defect seen in CLA-183. Two of the three sources are on disk anyway: the reddit_alpha harvest holds 268 r/sportsbook and 771 r/NBAanalytics threads (`research/discovery/reddit_alpha/catalog.md:103,107`). The Kaggle recipes are summarised in `2026-12-17_discovery.md:29-31`. So I tested the ideas those sources carry, in all six sports.
2. **Kaggle recipe A (19th place): map line-relative distance to probability with an empirical curve instead of a Normal.** Walk-forward over 18,000 games and 283,000 rung events, it beats the production fixed-SD Normal (`research/live_snipe/prewarm_pool.py:863-904`) only where the outcome is skewed or discrete and several seasons of data exist:
   - MLB totals: both tails, ΔBrier z −2.4 and −14.9, holds in both chronological halves.
   - NHL totals: z −11.5 and −6.9, but on a proxy residual because no NHL closing totals are on disk.
   - NFL total floors: z −3.4, second half only.

   It is null or worse in the single-season NBA, NCAAB and NCAAF samples (for example NCAAF margin floors z +2.6 and NBA total floors z +2.1, both worse).
3. **Kaggle recipe B (4th place): symmetric matchup augmentation, i.e. mirroring residuals.** It hurts MLB ceilings (z +5.1) and gains nothing elsewhere. Totals are skewed, so do not symmetrise them.
4. **Kaggle recipe C (1st place): out-of-fold isotonic plus clipping, applied to the Kalshi ask of 10,726 placed-leg predictions (Nov 10–Dec 26).** It never beats the raw ask. Full isotonic is worse in 10 of 12 own-sport cells, for example NHL 80c+ ΔBrier +0.0022 (z 2.4) and NBA 90c+ +0.00036 (z 2.0). This is rejected, consistent with "the mid/ask is the leg probability".
5. **r/sportsbook's teaser thread, as key-number mass, transfers only to the NFL.** NFL favourite-margin strikes just above a key number (3, 7, 10, 14, 17, 21) hit 1.29 pp above the Normal (SE 0.51; 2018+: +1.75, SE 0.66). Neither empirical arm captures it on Brier, and it does not survive the multiple-testing correction. Shadow lead **S554-1**. NCAAF shows the same sign but the sample is too small. NBA, NCAAB, NHL and MLB have no key-number analog.
6. **Promotions: 0.** The deliverable is a shadow tail-map writer (`cla554_shadow_tail_map.py`, 6 unit tests passing, schema `cla554.tailmap.v1`). It runs beside the Normal used in tail-total booster vetting and flags MLB and NHL legs where the Normal overstates the hit probability by 2 pp or more. Example: MLB NO Over 13.5 at an 8.5 line has Normal 0.878 against empirical 0.843. The flag stays shadow-only until the promotion gates in section 7 pass.

---

## 1. What "Not done" refers to

| Item | Where | Status on disk |
|---|---|---|
| Kaggle winners | `2026-12-17_discovery.md:29-31` (March ML Mania 2026: 1st place isotonic on OOF predictions + clip [0.001, 0.999] + sharpening 97%+; 4th place XGB/LGBM 0.65/0.35 blend, symmetric matchup augmentation, clip [0.025, 0.975]; 19th place spline map of predicted margin to win probability, 80/20 blend) | CLA-183 tested clip, sharpen and blend (all rejected; see memory `kaggle-recipe-walk-forward-extracts-and-heading-brief-trap`). **The margin-to-probability map and symmetric augmentation had never been tested.** The 2026-12-17 note says so ("methods we have not tested"). |
| r/sportsbook | `reddit_alpha/harvest_reddit_alpha.py:69` (`"sportsbook": "betting"`) | 268 threads, 9 high-signal (alpha score 12+), 0 with comments (`catalog.md:107`). The top-scored threads are daily picks threads, "Why fading the public doesn't work", and "Let's Talk About Teasers – Week 16 (2026)". |
| r/NBAanalytics | `harvest_reddit_alpha.py:63` | 771 threads, 86 high-signal, 12 with comments (`catalog.md:103`). CLA-200 and CLA-202 scored its top threads: null versus the mid. |
| "Other subreddits" | `catalog.md:100-136` | Sport analogs: r/Sabermetrics 1,054 threads (MLB), r/NFLstatheads 295 (no dated thread after 2026-05-05 per CLA-201), r/CollegeBasketball 107, r/fantasyhockey 81, r/CFB 78, r/hockey 59, r/HockeyAnalytics 25 (none after 2022-08-15), r/CFBAnalysis 2. |

The scout could not reach these sources live (`2026-12-26_discovery.md:36-37`: Reddit served HTML placeholders and web search was refused by the provider). The separate reddit_alpha harvester already holds the subreddit content, so the gap is a scout-run artifact, not a data gap. I did not route around the scout's web block with an MCP scraper. Research workers are deliberately kept off the web (memory `claude-parallel-worker-constraints`), and Kaggle write-ups beyond the 2026-12-17 summary are therefore **unverified** here.

## 2. Mechanisms tested and why they matter for legs

The three sources carry three testable mechanisms that apply across sports:

| Source | Mechanism | Where it touches our legs |
|---|---|---|
| Kaggle 19th place | Non-parametric (spline/empirical) map from a line-relative distance to a probability | `prewarm_pool.py:893-904` builds alt-total and alt-spread `sharp_p` from a **fixed-SD Normal** (`TOTAL_SD`, `MARGIN_SD` at `:863-864`). `sharp_p` becomes `model_p` for tail-total booster vetting when no model probability exists (`:997-999`), feeds `best_p` as a 50/50 blend (`:1026-1031`), and so feeds `rank_p`. Spread NO legs without an exact book line use `normal_margin_cover` from the moneyline (`:855-860`). |
| Kaggle 4th place | Symmetric matchup augmentation, plus a 0.65/0.35 blend | Same map: mirror the residual sample, or blend the empirical and Normal arms. |
| Kaggle 1st place | Isotonic on out-of-fold predictions, then clipping | Recalibrating the Kalshi ask per sport (the leg probability we trade on). |
| r/sportsbook teasers | Key-number probability mass (Wong teasers) | Alt-spread NO legs ("favourite wins by over X.5") whose strike sits just past a key number. |
| r/sportsbook picks / r/NBAanalytics | Consensus picks and impact metrics | Already closed: consensus/record/form null (CLA-193, CLA-202, CLA-200); not re-run. |

## 3. Results

### 3.1 T1 — empirical versus Normal tail map (Kaggle 19th and 4th place), all six sports

**Design.**
- **Games:** one row per game from sibling extracts. Totals come from `CLA-550_scripts/a3_games_unified.jsonl`. Margins come from `CLA-085` NBA, `CLA-044` NCAAB and `CLA-062` NCAAF, plus the NFL nflverse spread. Coverage: NFL 2010–2026, MLB 2023–Aug 2025, NHL 2023–Dec 22 2026, and 2026-27 only for NBA, NCAAB and NCAAF.
- **Residual:** final total minus closing total, or favourite margin minus favourite line. NHL has no closing total on disk, so its residual is final total minus the expanding league mean (a **proxy**).
- **Events:** each test date sees only strictly earlier dates. σ is the expanding SD. For k ∈ {1, 1.25, 1.5, 1.75, 2, 2.5}, two events are scored:
  - "up": residual < kσ (NO Over a high total; NO on a big favourite alt spread).
  - "dn": residual > −kσ (YES Over a low floor; YES underdog plus a big line).
- **Arms:** N (Normal(0, σ), the production shape), Nmu (Normal with an expanding mean), E (empirical CDF, half-count smoothing), ES (E on {r, −r}), B (0.65 E + 0.35 N).
- **Scoring:** only events N prices in 0.85–0.995. ΔBrier = arm − N, with a date-clustered SE. Burn-in is 200 games (80 for NBA and NCAAF).

| Sport | Kind | Side | Events | Dates | Hit | N | E | ΔBrier E (z) | ΔBrier ES (z) | ΔBrier B (z) |
|---|---|---|---|---|---|---|---|---|---|---|
| MLB | total | up | 30,730 | 490 | 0.934 | 0.952 | 0.930 | −0.00030 (−2.40) | +0.00015 (+5.09) | −0.00032 (−3.84) |
| MLB | total | dn | 30,730 | 490 | 0.982 | 0.952 | 0.980 | −0.00113 (−14.9) | −0.00032 (−17.7) | −0.00096 (−19.4) |
| NHL* | total | up | 20,655 | 554 | 0.949 | 0.952 | 0.950 | −0.00034 (−11.5) | +0.00003 (+1.57) | −0.00030 (−15.5) |
| NHL* | total | dn | 20,655 | 554 | 0.959 | 0.952 | 0.958 | −0.00044 (−6.89) | −0.00014 (−8.72) | −0.00040 (−9.63) |
| NFL | total | up | 20,985 | 833 | 0.942 | 0.952 | 0.940 | −0.00008 (−1.15) | +0.00001 (+1.18) | −0.00009 (−1.88) |
| NFL | total | dn | 20,985 | 833 | 0.965 | 0.952 | 0.963 | −0.00018 (−3.38) | −0.00002 (−2.87) | −0.00015 (−4.37) |
| NFL | margin | up | 20,965 | 833 | 0.951 | 0.952 | 0.944 | +0.00006 (+1.28) | −0.00001 (−0.39) | +0.00002 (+0.68) |
| NFL | margin | dn | 20,965 | 833 | 0.957 | 0.952 | 0.953 | −0.00003 (−1.51) | +0.00004 (+2.24) | −0.00003 (−2.04) |
| NBA | total | up | 1,315 | 38 | 0.961 | 0.952 | 0.956 | 0.00000 (+0.03) | −0.00000 (−0.01) | −0.00001 (−0.14) |
| NBA | total | dn | 1,315 | 38 | 0.973 | 0.952 | 0.945 | +0.00052 (+2.14) | −0.00002 (−0.36) | +0.00029 (+1.95) |
| NBA | margin | up | 1,315 | 38 | 0.947 | 0.952 | 0.938 | +0.00021 (+0.68) | +0.00004 (+0.34) | +0.00007 (+0.36) |
| NBA | margin | dn | 1,315 | 38 | 0.957 | 0.952 | 0.954 | +0.00022 (+1.16) | +0.00008 (+0.80) | +0.00013 (+1.01) |
| NCAAB | total | up | 9,905 | 47 | 0.951 | 0.952 | 0.952 | +0.00005 (+1.60) | +0.00002 (+0.54) | +0.00002 (+1.21) |
| NCAAB | total | dn | 9,905 | 47 | 0.959 | 0.952 | 0.956 | −0.00001 (−0.33) | −0.00004 (−1.47) | −0.00002 (−0.69) |
| NCAAB | margin | up | 9,905 | 47 | 0.949 | 0.952 | 0.951 | +0.00006 (+1.33) | −0.00003 (−1.12) | +0.00003 (+1.04) |
| NCAAB | margin | dn | 9,905 | 47 | 0.953 | 0.952 | 0.953 | +0.00007 (+1.40) | +0.00004 (+1.45) | +0.00004 (+1.12) |
| NCAAF | total | up | 1,155 | 24 | 0.960 | 0.952 | 0.938 | +0.00101 (+1.82) | +0.00004 (+0.68) | +0.00054 (+1.67) |
| NCAAF | total | dn | 1,155 | 24 | 0.974 | 0.952 | 0.964 | −0.00018 (−1.17) | +0.00005 (+0.43) | −0.00018 (−1.71) |
| NCAAF | margin | up | 1,155 | 24 | 0.954 | 0.952 | 0.946 | +0.00036 (+1.18) | +0.00002 (+0.21) | +0.00017 (+1.02) |
| NCAAF | margin | dn | 1,155 | 24 | 0.956 | 0.952 | 0.950 | +0.00052 (+2.60) | −0.00007 (−0.57) | +0.00031 (+2.47) |

\* NHL residual is against the expanding league mean, not a closing line (proxy).

**Chronological halves (E versus N), the sign check:**
- MLB up: −0.00014 (h1, z −0.75) and −0.00048 (h2, z −2.73).
- MLB dn: −0.00118 (z −10.4) and −0.00108 (z −10.9).
- NHL up: −0.00028 (z −6.2) and −0.00040 (z −10.6).
- NHL dn: −0.00056 (z −5.7) and −0.00033 (z −4.0).
- NFL total dn: −0.00003 (h1, z −0.47) and −0.00033 (h2, z −4.63). The gain comes from recent seasons only.
- NFL margins: null in both halves.
- NBA total dn: +0.00089 (h1, z +2.3, worse) and +0.00004 (h2). The empirical arm on 80–200 games is noise.
- NCAAF: the halves flip sign (h2 has 165 events).

**Reading.**
- *MLB:* the Normal is overconfident on ceilings (NO Over hit 93.4% against 95.2% claimed) and underconfident on floors (98.2% against 95.2%). This is the right-skew and median-anchor problem CLA-188 and CLA-191 found (memory `pricing-devig-execution-walk-forward-verdicts-and-mlb-median-anchor`). The empirical map fixes both sides walk-forward.
- *NHL:* the totals are discrete and the overtime/shootout goal adds odd-total mass. NHL is the one sport where the Kaggle map matters for a live booster family (section 3.3).
- *NBA, NCAAB, NCAAF:* the Normal is already calibrated within about 1 pp, and the empirical arm with one season of data only adds noise.

**Transfer verdict:** the empirical map transfers to MLB, NHL and NFL total floors, and does not transfer to NBA, NCAAB or NCAAF. Symmetric augmentation (ES) does not transfer to totals in any sport. It destroys MLB's skew (ceiling z +5.1). Its gains on floors are smaller than those of plain E or B.

### 3.2 T1k — r/sportsbook teasers: key-number mass (NFL, NCAAF)

**Design.** For each game and each X in 0–35, the event is "favourite margin < X.5", the NO side of "favourite wins by over X.5". Only events where the Normal prices 0.80–0.995 are kept. A strike is a "key" strike when X ∈ {3, 7, 10, 14, 17, 21}, so the leg contains the key-number mass. Arms:
- N: the Normal on the residual.
- E: empirical residual CDF.
- Eb: empirical favourite-margin distribution among earlier games whose line is within ±1 point, needing 60 or more such games.
- Bb: 0.5 Eb + 0.5 N.

| Sample | Strikes | n | Hit | N | gap vs N (pp, SE) | ΔBrier E (z) | ΔBrier Eb (z) | ΔBrier Bb (z) |
|---|---|---|---|---|---|---|---|---|
| NFL 2010–2026 | key | 7,966 | 0.881 | 0.868 | +1.29 (0.51) | +0.00026 (+2.66) | +0.00009 (+0.51) | −0.00006 (−0.67) |
| NFL 2010–2026 | other | 73,163 | 0.932 | 0.933 | −0.07 (0.29) | +0.00010 (+1.66) | +0.00024 (+2.16) | +0.00004 (+0.69) |
| NFL 2018+ | key | 4,593 | 0.886 | 0.869 | +1.75 (0.66) | +0.00025 (+3.43) | −0.00005 (−0.27) | −0.00010 (−1.01) |
| NFL 2010–2017 | key | 3,373 | 0.874 | 0.867 | +0.67 (0.81) | +0.00028 (+1.34) | +0.00028 (+0.90) | −0.00000 (−0.03) |
| NFL 2026 season | key | 503 | 0.871 | 0.864 | +0.65 (2.19) | +0.00031 (+1.32) | +0.00044 (+0.66) | +0.00015 (+0.44) |
| NCAAF 2026 | key | 199 | 0.879 | 0.844 | +3.55 (2.72) | +0.00061 (+0.43) | +0.00030 (+1.09) | +0.00013 (+0.97) |
| NCAAF 2026 | other | 2,873 | 0.924 | 0.904 | +2.09 (1.12) | — | — | — |

**Reading.** The key-number effect is real in level: the Normal under-prices legs that contain a key number by 1.3 pp overall and 1.75 pp since 2018. Two things stop it being a rule:
- No walk-forward map captures it on Brier. The naive residual CDF smears key mass across half-point lines, and the line-conditioned arm is too thin per line.
- Its z of about 2.6 does not survive the multiple-testing correction (section 8).

In NCAAF the whole Normal is too wide: production uses `MARGIN_SD` 15.5 (`prewarm_pool.py:864`), and every strike out-hits it by about 2 pp, key or not. That is a σ problem, not a key-number one, measured on one season. The other four sports have no analog. NBA and NCAAB margins have no dominant key numbers. NHL and MLB margins are run/goal-line markets where one-goal and one-run mass is the whole distribution, which T1 already handles.

### 3.3 NHL booster check: where the Normal tail is wrong (tied to the live NO Over boosters)

Season tail rates for NHL final totals (`a3_games_unified.jsonl`, NHL rows, final scores including the overtime/shootout goal), compared with the production Normal (SD 2.2):

| Season | Games | Mean | Var | P(T ≤ 7) | P(T ≤ 8) | P(T ≤ 9) |
|---|---|---|---|---|---|---|
| 2023-24 | 1,312 | 6.23 | 5.34 | 0.751 | 0.820 | 0.924 |
| 2024-25 | 1,312 | 6.08 | 5.38 | 0.755 | 0.833 | 0.926 |
| 2025-26 | 1,311 | 6.25 | 5.28 | 0.749 | 0.821 | 0.929 |
| 2026-27 to Dec 22 | 600 | 6.35 | 5.53 | 0.733 | 0.817 | 0.923 |
| Normal SD 2.2, μ = 6.0 | — | — | — | 0.752 | 0.872 | 0.944 |
| Normal SD 2.2, μ = 6.5 | — | — | — | 0.675 | 0.818 | 0.914 |

The empirical tail is stable to within 1 pp across four seasons. Near the league mean the Normal overstates **NO Over 8.5 by about 5 pp** and NO Over 9.5 by about 2 pp, because 9-goal games carry 10.4% of the mass where a Normal puts 7.2%. On the fixture run, a 5.5-line game with the over favoured gives NO Over 9.5 Normal 0.955 against empirical 0.929.

This matters only when booster vetting uses the Normal `sharp_p` as `model_p` (`prewarm_pool.py:997-999`). It does not matter when the leg is admitted on its ask, which is our leg probability. CLA-550 found NHL total NO legs at 82–97c hit 95.3% against an 88.3% ask (n 43). CLA-188 measured the live Normal at −4.3 pp (SE 1.5) on 139 NHL ceilings with a market total; memory `live-devig-and-tail-formula-audit-and-count-tail-extracts` gives the sign convention. **Unverified:** whether any live NHL booster in December was admitted on `sharp_p` alone rather than `model_p`. The prewarm output marks this in `tail_model_p_source`, which I did not open because it sits in the `data/` pool files.

### 3.4 T2 — Kaggle 1st-place isotonic on out-of-fold predictions, applied to the Kalshi ask

**Design.** The legs are 7,272 placed unique Kalshi legs from `CLA-295_scripts/wf_plc.jsonl` (Nov 8–Dec 26; NBA 4,498, NHL 1,293, NFL 784, NCAAB 654, NCAAF 43, MLB 0 because it is the off-season). For each date, an isotonic (PAV) map of outcome on ask is fit on all strictly earlier legs, needing 300 or more. The map is applied to legs asked 80c+ and clipped to [0.001, 0.999]. Three arms are scored against the raw ask with a game-clustered ΔBrier: full isotonic, half isotonic plus half ask, and the existing CLA-295 per-sport logit offset `p_sp`. The fit is done pooled across sports ("pooled") and per sport ("own").

| Scope | Group | Band | Legs | Games | Hit | Ask | ΔBrier iso (z) | ΔBrier iso_half (z) | ΔBrier p_sp (z) |
|---|---|---|---|---|---|---|---|---|---|
| pooled | all | 80c+ | 5,845 | 554 | 0.883 | 0.891 | +0.00008 (+0.26) | −0.00014 (−0.92) | +0.00002 (+0.20) |
| pooled | all | 90c+ | 2,837 | 431 | 0.923 | 0.930 | +0.00023 (+1.48) | +0.00005 (+0.71) | +0.00002 (+0.36) |
| pooled | ex-NCAAB | 90c+ | 2,570 | 284 | 0.924 | 0.930 | +0.00022 (+1.35) | +0.00005 (+0.61) | +0.00005 (+0.87) |
| own | NBA | 90c+ | 1,897 | 157 | 0.921 | 0.930 | +0.00036 (+2.03) | +0.00011 (+1.24) | +0.00005 (+0.79) |
| own | NHL | 80c+ | 783 | 77 | 0.903 | 0.886 | +0.00218 (+2.37) | +0.00067 (+1.52) | +0.00005 (+0.24) |
| own | NHL | 90c+ | 349 | 57 | 0.937 | 0.925 | +0.00027 (+0.29) | −0.00011 (−0.23) | −0.00006 (−0.49) |
| own | NFL | 80c+ | 227 | 8 | 0.824 | 0.878 | −0.00052 (−0.17) | −0.00059 (−0.38) | −0.00185 (−1.13) |
| own | NCAAB | 90c+ | 69 | 45 | 0.884 | 0.918 | −0.00107 (−0.43) | −0.00084 (−0.67) | −0.00086 (−0.66) |

The full table is in `results.json` under `t2`. Isotonic never beats the ask. Its full form is worse in the large cells because PAV steps are coarse at 90c+, where few earlier legs sit. At 90c+ the isotonic mean (0.934) runs *above* both the ask (0.930) and the hit rate (0.923). The half-shrunk arm is null everywhere (|z| ≤ 1.5).

The known pattern remains: the ask runs about 0.7 pp rich at 90c+ (92.25% hit against a 92.95% ask). No recalibrator built from earlier legs captures this out of sample. **Verdict: rejected for all sports.** This matches the 2026-12-26 note's own item 1, where Platt and isotonic made forecasts worse.

## 4. Sport-by-sport transfer table

| Sport | Analog of the "Not done" idea | Data on disk | Measured / expected effect on leg hit probability | Test plan (next step) |
|---|---|---|---|---|
| **NBA** | Kaggle empirical tail map on alt totals/spreads. r/NBAanalytics impact metrics (TRV+, PRISM, RAPM blends) for props. | 344 games 2026-27 (CLA-085), 13k graded Kalshi NBA legs (CLA-053), r/NBAanalytics 771 threads. | Map: null (|z| ≤ 2.1, wrong sign on floors). Normal SD 18 is close to the measured 17.45. Impact metrics: CLA-200/202 null versus the mid. **Expected 0 pp.** | Re-run T1 with 2025-26 games added (from `data/nba_factors/summary_slim`) to reach 1,500+ reference games, then retest. Do not ship before then. |
| **NFL** | Empirical map on total floors. r/sportsbook teasers → key-number mass on alt spreads. | 4,403 games 2010–2026 with closing spread and total. 784 placed NFL legs. Kalshi pre-game spread ladders in `data/raw/weekend_football/<stamp>/*.json` (per CLA-081). | Total floors: empirical B arm ΔBrier −0.00015 (z −4.4), recent half only. Key numbers: +1.3 to +1.75 pp versus Normal on strikes that contain 3/7/10/14/17/21 (shadow S554-1). **Expected +0.5 to +1.5 pp on the small subset of NFL alt-spread NO legs at key strikes; 0 elsewhere.** | Join the S554-1 key flag to graded Kalshi NFL spread legs (ask and mid) and test hit − mid on key versus non-key strikes, game-clustered, regular season plus playoffs. Needs 150+ key legs before a verdict. |
| **NHL** | Empirical (discrete) map for total-goal tails (the NO Over 8.5/9.5 booster family). | 4,535 finals 2023–2026 (CLA-084 `g_hist`/`g_2026`). No closing totals except 27 ESPN scoreboard snapshots (`data/raw/nhl_v2/espn/`). 1,293 placed NHL legs. | Map beats Normal (z −11.5 and −6.9, both halves; proxy). Normal overstates NO Over 8.5 by about 5 pp near the mean. **Effect on legs is bounded by the ask: tail NO legs already out-hit their asks (CLA-550: +7.0 pp, n 43). The fix stops overstated `sharp_p` admitting legs; it adds no new legs.** | Build an NHL closing-total table (DraftKings `pickcenter` or ESPN odds per game) to replace the proxy. Then run the shadow writer over December pool legs with `tail_model_p_source == "sharp_p"` and count flagged legs and their outcomes. |
| **NCAAB** | Empirical map. r/CollegeBasketball (107 threads). | 2,233 lined games 2026-27 (CLA-044). 654 placed legs. | Map null (all |z| ≤ 1.6). Isotonic on ask null. **Research only: NCAAB stays excluded from live tickets.** | None proposed. Fold into the existing NCAAB price-cap monitor only. |
| **NCAAF** | Empirical map. Key numbers (same as NFL). r/CFBAnalysis (2 threads) and r/CFB (78). | 311 games, Oct 27–Dec 26 (CLA-062). 43 placed legs. | Map worse on margin floors (z +2.6). All margin strikes out-hit the Normal by about 2 pp, suggesting `MARGIN_SD` 15.5 is too wide (one season). **Expected small; mostly a σ fix, not a shape fix.** | Re-estimate the NCAAF margin and total SD on 2023–2025 seasons when available. If 2+ seasons agree the SD is too wide, write a σ-only shadow. |
| **MLB** | Empirical map (skewed, discrete runs). r/Sabermetrics (1,054 threads; BUM/umpire threads already closed). | 6,352 games 2023–Aug 2025 with closing totals. CLA-188 `mlb_tail.jsonl` (86,649 tail legs). No 2026 Kalshi MLB legs (off-season). | Strongest result: E/B beat Normal on both tails, both halves (z −2.4 to −19). Normal overstates ceilings by about 2–3.5 pp and understates floors by about 3 pp. **Expected +2 to +3 pp on the hit rate of MLB tail legs the vetting admits, if `sharp_p` is the vetting input.** | Before the 2027 season: run the shadow writer against the walk-forward NB2 arm from CLA-191 (calibrated within 0.3 pp). Whichever wins on 2025 holds the MLB slot, and the Normal is retired for MLB in shadow. |

## 5. Impact by parlay-leg priority

- **Protected star floors (`*PROT` YES).** No transfer. None of the three sources addresses player-floor probabilities. The Kaggle isotonic recalibration of the ask fails on NBA and NFL props too: the NBA 90c+ own-sport cell is dominated by `*PROT` and standard prop YES legs. The `*PROT` YES 96c+ rule and the existing haircut stand.
- **Right-tail breakouts.** No transfer. The empirical map is a game-level tool. The player right-tail panels (CLA-082/083) already use count distributions (NB/Poisson), not a Normal.
- **Independent extreme tail-total/spread boosters.** This is the only real channel. MLB and NHL total-tail probabilities from the Normal are mis-shaped. For NHL the error is about 5 pp at NO Over 8.5 and about 2 pp at NO Over 9.5 near the mean. The shadow writer flags these. The NFL key-number lead (S554-1) touches alt-spread NO boosters only. All of this stays behind the ask: a booster is never admitted on a map probability above its ask.
- **Dabble 16-leg accuracy.** There is no direct transfer, because Dabble legs are mostly props and the Dabble engine's game-total legs were not inspected here. *Test plan:* if the Dabble builder prices game totals with a Normal, replay CLA-111's graded Dabble legs with the shadow map and count changed picks across the 16. The slip stays exactly 16 legs, and only the ranking changes.
- **Combo multiplier efficiency.** Not affected. The map changes no price, and RFQ pricing is the maker's.
- **Pre-bet / post-mortem auditing.** Add `cla554.tailmap.v1` rows to the pre-bet snapshot for every game-total or alt-spread leg (shadow only). In post-mortems, tag any missed tail leg whose flag was `normal_overstates`. That gives a forward count of the map's value with zero live risk.

## 6. Implementable output

### 6.1 Feature definitions

- `resid_total = final_total − closing_total`, using games strictly before the prediction date. For NHL, until a closing-total table exists, the residual is final total minus the expanding league mean.
- `centre = main_line − SD_sport · Φ⁻¹(p_under_main)`, which is the production location (`prewarm_pool.py:893-897`), so the two arms differ only in shape.
- `p_emp_under(strike) = (#{resid < strike − centre} + 0.5) / (n + 1)` over the reference sample.
- `p_blend = 0.65 · p_emp + 0.35 · p_normal` (the Kaggle 4th-place weights; T1's best arm in MLB and NHL). For a YES Over floor, use 1 − p.
- `key_strike (NFL) = strike − 0.5 ∈ {3, 7, 10, 14, 17, 21}` on a "favourite wins by over X.5" market, NO side.

### 6.2 Thresholds

- The empirical arm is active only for `sport ∈ {mlb, nhl, nfl}` and a reference sample of 1,000+ games. NBA, NCAAB and NCAAF keep the Normal (`flag = normal_kept`).
- Flag when |p_blend − p_normal| ≥ 2.0 pp: `normal_overstates` if blend < normal, `normal_understates` if blend > normal. Otherwise `agree`.
- The NFL key-number flag is informational only.

### 6.3 Prototype (executed)

`CLA-554_scripts/cla554_shadow_tail_map.py` builds the as-of tables, clamped to the seal date, and emits one shadow row per leg. `test_cla554_shadow_tail_map.py` has 6 tests, all passing: seal clamp, monotone in strike, the Normal reproduces the production formula, kept sports never flag, rows never affect selection, and the MLB flag direction. Fixture output is in `shadow_fixture_cla554.jsonl`:

| Fixture | Normal | Empirical | Blend | Flag |
|---|---|---|---|---|
| MLB NO Over 13.5 @ 8.5 | 0.878 | 0.843 | 0.855 | normal_overstates |
| MLB YES Over 4.5 @ 8.5 | 0.824 | 0.864 | 0.850 | normal_understates |
| NHL NO Over 9.5 @ 5.5 (over −55%) | 0.955 | 0.929 | 0.938 | agree (−1.7 pp) |
| NHL NO Over 9.5 @ 6.5 | 0.921 | 0.927 | 0.925 | agree |
| NHL NO Over 8.5 @ 6.5 | 0.831 | 0.824 | 0.827 | agree |
| NFL YES Over 24.5 @ 44.5 | 0.931 | 0.953 | 0.945 | agree (+1.4 pp) |
| NBA NO Over 259.5 @ 229.5 | 0.952 | 0.958 | 0.952 | normal_kept |

Pseudocode for wiring it beside the pool (shadow only, not done here):

```
for leg in pool where leg.kind in {game_total, spread} and leg.sharp_source startswith "odds_api_totals" or "ml_margin_model":
    row = shadow_row(tables_asof(today), {sport, strike, side, main_line, p_under_main, ask})
    append row to research/claude_architect/reports/CLA-554_scripts/shadow_<date>.jsonl   # never to the pool
# never: change leg.best_p, leg.rank_p, leg.tail_vetted, or any placer input
```

### 6.4 Shadow-output schema `cla554.tailmap.v1`

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `"cla554.tailmap.v1"` |
| `ts`, `as_of` | str | UTC write time; last game date allowed in the tables |
| `sport`, `ticker`, `side` | str | `side` ∈ {`no_over`, `yes_over`} (margins: `no_fav_over`, `yes_dog_plus`, reserved) |
| `strike`, `main_line`, `p_under_main` | num | inputs, exactly as production uses them |
| `p_normal` | num | production Normal (`prewarm_pool.py:893-897`) |
| `p_emp`, `n_ref` | num, int | empirical arm and its reference sample size |
| `p_blend`, `delta_pp` | num | 0.65/0.35 blend; blend − Normal in pp |
| `flag` | str | `normal_overstates` / `normal_understates` / `agree` / `normal_kept` |
| `key_strike` | bool | NFL only (reserved; S554-1) |
| `ask` | num | side ask at snapshot, for grading against the leg probability |
| `shadow_only`, `affects_selection` | bool | always `true` / `false` |
| `y` | int/null | filled at grading time only, never before the game |

## 7. Promotion criteria (shadow to anything live)

All of the following must hold, and Blaine must sign off:

1. **Forward record.** Collect 300 or more graded shadow rows in MLB+NHL+NFL combined with `flag ≠ normal_kept`, from games after the shadow starts. The Dec 27+ holdout stays sealed for research until opened by rule.
2. **Accuracy against our leg probability.** On flagged legs, hit − mid is game-clustered and has the flag's sign (overstated legs under-hit their mid), with t ≥ 3.0. Beating the Normal is not enough, because we trade on the ask and mid.
3. **Brier versus the current vetting input.** Brier(p_blend) < Brier(p_normal) with game-clustered z ≤ −3 on the forward sample, in each of the two chronological halves.
4. **NHL proxy replaced.** An NHL closing-total table must exist, and T1 must be re-run line-relative with the same sign before any NHL use.
5. **Ledger and holdout.** Every arm tested here is entered in the multiple-testing ledger (section 8), and one untouched holdout is kept.
6. **Scope of a promotion.** Even after all gates pass, the only allowed change is the vetting input for game-total booster legs whose `tail_model_p_source == "sharp_p"`. Asks, `*PROT` requirements, the NCAAB exclusion, the exposure caps and the switch-player rule stay unchanged.

S554-1 (NFL key numbers) has its own gate: 150 or more graded Kalshi NFL alt-spread NO legs at key strikes, hit − mid > 0 with t ≥ 3.0, and both era halves keeping the sign.

## 8. Multiple-testing ledger entry

| Test | Versions counted |
|---|---|
| T1 | 10 sport×kind cells × 2 sides × 4 non-reference arms = 80, plus 80 half-sample repeats (reported, not used to select) |
| T1k | 2 sports × 2 strike classes × 3 arms = 12, plus 3 NFL era cuts × 2 × 3 = 18 |
| T2 | 2 scopes × 8 groups × 2 bands × 3 arms = 96 (cells with data: about 80) |
| **Total** | **about 206 tested versions** (about 286 counting the half-sample repeats) |

A Bonferroni threshold at 206 tests (family-wise 5%, two-sided) is |z| ≥ 3.7.
- **Survive:** MLB both sides (E and B), NHL both sides (E and B, proxy), NFL total floors B (z −4.37).
- **Do not survive:** NFL total floors E (z −3.38), the NFL key-number Normal gap (z about 2.5–2.6), and every NBA, NCAAB and NCAAF cell. No T2 arm beats the ask at any threshold.

## 9. What is verified, what is hypothesis, what I could not check

**Verified (executed here):**
- All T1, T1k and T2 tables, the NHL season tail table, and the fixture rows; the 6 unit tests pass.
- The production Normal constants and formulas at `prewarm_pool.py:863-904`.
- The `sharp_p` → `model_p` fallback in tail vetting at `:997-999`, and the `best_p` 50/50 blend at `:1026-1031`. Line numbers refer to the 1,290-line file read at 02:15 PT. I could not run `git log` or `git diff` on it, because a command that changed directory before git was refused.
- The subreddit coverage counts in `catalog.md:100-136`.

**Hypotheses (not yet shown on Kalshi legs):**
- The map reduces miss risk on admitted MLB/NHL booster legs.
- S554-1 carries over to Kalshi NFL alt-spread asks.
- NCAAF `MARGIN_SD` 15.5 is too wide beyond one season.

**Not verified:**
- Kaggle write-ups beyond the 2026-12-17 summary (no web access by design).
- Whether any December booster was admitted on `sharp_p` rather than `model_p` (that field lives in `data/` pool files, which I did not open).
- NHL closing totals (none on disk; residual is a proxy).
- Dabble's game-total pricing.
- MLB after Aug 2025.

**Caveats:**
- T1 rungs sit at kσ from the closing line. They are book-style strikes, not Kalshi strikes, and they are graded against outcomes, not asks.
- NFL 2010–2026 pools several scoring eras; the half split shows the NFL floor gain is recent only.

## 10. Files (all under `research/claude_architect/reports/CLA-554_scripts/`)

| File | What |
|---|---|
| `cla554_kaggle_recipe_transfer.py` | T1, T1k and T2 (inputs: CLA-550 `a3_games_unified`, CLA-085 `nba_feat`, CLA-044 `analysis_2027`, CLA-062 `gx`, CLA-295 `wf_plc`); seal filter `d < 2026-12-27` on load |
| `results.json` | every cell of T1, T1 halves, T1k, T2 |
| `t1_events_sample.jsonl` | every 25th T1 event (all arms) for audit |
| `t1k_nfl_events.jsonl` | all NFL key-number events with N, E, Eb, Bb |
| `t2_iso_legs.jsonl` | 10,726 walk-forward isotonic predictions on placed legs |
| `cla554_shadow_tail_map.py`, `test_cla554_shadow_tail_map.py` | shadow writer (`cla554.tailmap.v1`) and its tests |
| `shadow_fixture_cla554.jsonl` | fixture output |

Reproduce: `python3 research/claude_architect/reports/CLA-554_scripts/cla554_kaggle_recipe_transfer.py` (about 1 minute), then `python3 research/claude_architect/reports/CLA-554_scripts/test_cla554_shadow_tail_map.py`.
