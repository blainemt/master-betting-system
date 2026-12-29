# Nov 4 SAFE30 / SAFE50 review

Validated November 4, 2026, 11:09:21 AM PT. **Game-line alternatives only: the requested mixed NBA/NHL prop tickets are infeasible at the retained calibrated 85% floor and current asks.** No threshold was lowered. SAFE50 is below its requested nominal 50–70x band if flagged below.

| File | Legs / games | Posted multiplier | Independent marginal-model hit | Same-game dependence scenario | Nominal band met |
|---|---:|---:|---:|---:|---|
| [SAFE30](../live_snipe/nov4/chosen_SAFE30.json) | 20 / 13 | 30.05x | 15.03% | 16.61% | yes |
| [SAFE50](../live_snipe/nov4/chosen_SAFE50.json) | 21 / 13 | 48.35x | 8.63% | 9.82% | NO — closest admissible alternative |

Exact overlap: **13 legs**. All selected probabilities are at least 85%, every ask is at most its calibrated model probability, and no game contains more than three legs. The largest feasible posted product under the documented screening and dependence rules is **48.35x**. These alternatives are not a completed mixed-prop request.

Posted multiplier means `1 / product(YES asks)`, before fees. It is not a firm maker combo quote. No combination was created and no RFQ, order or acceptance was sent. A maker discount can put the executable multiplier materially below the posted product.

## Calibration and missing prop coverage

Props were repriced at exact Kalshi floor strikes from the production NBA/NHL PMFs, then calibrated with the model-only Platt coefficients fitted 2026-11-04T16:30:08.056725+00:00. No ask, sportsbook implied probability or market blend enters p. Raw NBA 85% maps to 70.58%; retaining raw numbers would violate the requested correction for overconfidence. The blended forward gate does not independently certify the model-only branch.

The refreshed collection contains no NHL SOG event for this slate; NHL points do not clear the calibrated floor. The available NBA point ladder begins at 10+, rather than 4+. Low rebound/assist rungs were inspected, including protected variants; none passes both calibrated p ≥85% and ask ≤p. `prop_audit.json` records the high-probability exclusions and their actual asks. No lower-quality player was added to reach a payout target.

The November 3 restricted rebound finding (160/165, 97.0%) concerns in-game starters on court, one or two rebounds still needed, controlled margin/fouls and remaining time. It does not transfer to pregame 2+ rebound probabilities. There are no player legs here, so no starter at blowout risk is admitted. Unsupported CBB/CFB, partial-game models and synthetic NHL SOG contracts are excluded.

Game p uses the existing `joint-team-scores-recovery-v1` model and frozen 2024-season monotone CDF calibration, with game features strictly before Nov 4. The exact market threshold is recomputed independently in validation. These game-line artifacts are **research_only**: selected easy-tail team totals lack adequate current Kalshi out-of-sample trading validation, and the model does not explicitly model today’s player availability. High numerical p is not demonstrated safety or a proven edge.

## Dependence and overlap

The selection permits at most one rung per team total, no ML plus its nested winning spread, and no full-game total together with either team total. Positive same-game binary correlation above 0.35 is rejected using a deterministic residual-copula scenario. Opposing-team totals share pace but have distinct scoring exposure. A three-leg group, where present, is explicitly listed below.

The independent hit chance multiplies marginal p values. The dependence scenario retains paired historical home/away residuals, jitters integer ties, and rank-transforms each outcome to preserve its calibrated marginal p; it then multiplies game-level joint hits across games. This is a scenario, not a separately validated joint calibration. Shared model errors and across-game dependence remain. The dependence-free lower bound across the entire ticket is zero.

## SAFE30: 30.05x posted

Minimum p 85.42%; 12/20 legs at 88%+. Independent hit chance 15.03%; residual dependence scenario 16.61%. Within-game Fréchet bounds, assuming games independent: 13.91%–24.59%.

### 4:00 PM PT — PHI @ DET

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| Detroit Pistons (DET) | Detroit over 101.5 points scored | 86.00% | 80.00% | 6.00 pp | `KXNBATEAMTOTAL-26NOV04PHIDET-DET102` |

### 4:30 PM PT — CHA @ BKN

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| Brooklyn Nets (BKN) | Brooklyn over 87.5 points scored | 96.21% | 93.00% | 3.21 pp | `KXNBATEAMTOTAL-26NOV04CHABKN-BKN88` |
| Charlotte Hornets (CHA) | Charlotte over 99.5 points scored | 87.17% | 79.00% | 8.17 pp | `KXNBATEAMTOTAL-26NOV04CHABKN-CHA100` |

### 4:30 PM PT — CHI @ NYK

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| New York Knicks (NYK) | New York wins by over 2.5 points | 88.17% | 80.00% | 8.17 pp | `KXNBASPREAD-26NOV04CHINYK-NYK3` |
| New York Knicks (NYK) | New York over 105.5 points scored | 94.17% | 93.00% | 1.17 pp | `KXNBATEAMTOTAL-26NOV04CHINYK-NYK106` |

### 4:30 PM PT — MIL @ BOS

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| Boston Celtics (BOS) | Boston wins by over 2.5 points | 87.23% | 77.00% | 10.23 pp | `KXNBASPREAD-26NOV04MILBOS-BOS3` |
| Boston Celtics (BOS) | Boston over 107.5 points scored | 90.98% | 81.00% | 9.98 pp | `KXNBATEAMTOTAL-26NOV04MILBOS-BOS108` |
| Milwaukee Bucks (MIL) | Milwaukee over 87.5 points scored | 95.53% | 93.00% | 2.53 pp | `KXNBATEAMTOTAL-26NOV04MILBOS-MIL88` |

### 5:00 PM PT — CLE @ OKC

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| Oklahoma City Thunder (OKC) | Oklahoma City over 97.5 points scored | 96.23% | 93.00% | 3.23 pp | `KXNBATEAMTOTAL-26NOV04CLEOKC-OKC98` |

### 5:00 PM PT — IND @ MEM

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| Indiana Pacers / Memphis Grizzlies (IND/MEM) | Full Game: Over 218.5 points scored | 87.78% | 73.00% | 14.78 pp | `KXNBATOTAL-26NOV04INDMEM-219` |

### 5:00 PM PT — UTA @ NOP

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| New Orleans Pelicans (NOP) | New Orleans over 109.5 points scored | 93.29% | 79.00% | 14.29 pp | `KXNBATEAMTOTAL-26NOV04UTANOP-NOP110` |
| Utah Jazz (UTA) | Utah over 97.5 points scored | 94.86% | 93.00% | 1.86 pp | `KXNBATEAMTOTAL-26NOV04UTANOP-UTA98` |

### 5:30 PM PT — MIN @ HOU

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| Houston Rockets (HOU) | Houston over 103.5 points scored | 87.82% | 85.00% | 2.82 pp | `KXNBATEAMTOTAL-26NOV04MINHOU-HOU104` |
| Minnesota Timberwolves (MIN) | Minnesota over 97.5 points scored | 87.91% | 79.00% | 8.91 pp | `KXNBATEAMTOTAL-26NOV04MINHOU-MIN98` |

### 6:00 PM PT — POR @ PHX

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| Portland Trail Blazers (POR) | Portland over 98.5 points scored | 95.62% | 93.00% | 2.62 pp | `KXNBATEAMTOTAL-26NOV04PORPHX-POR99` |

### 6:00 PM PT — TOR @ DEN

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| Toronto Raptors (TOR) | Toronto over 105.5 points scored | 85.42% | 76.00% | 9.42 pp | `KXNBATEAMTOTAL-26NOV04TORDEN-TOR106` |

### 6:30 PM PT — DAL @ SAS

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| Dallas Mavericks / San Antonio Spurs (DAL/SAS) | Full Game: Over 201.5 points scored | 94.60% | 93.00% | 1.60 pp | `KXNBATOTAL-26NOV04DALSAS-202` |

### 7:00 PM PT — LAL @ SAC

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| Los Angeles Lakers / Sacramento Kings (LAL/SAC) | Full Game: Over 212.5 points scored | 92.46% | 89.00% | 3.46 pp | `KXNBATOTAL-26NOV04LALSAC-213` |

### 7:30 PM PT — MIA @ LAC

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| LA Clippers (LAC) | Los Angeles C over 107.5 points scored | 86.28% | 72.00% | 14.28 pp | `KXNBATEAMTOTAL-26NOV04MIALAC-LAC108` |
| Miami Heat (MIA) | Miami over 100.5 points scored | 93.05% | 93.00% | 0.05 pp | `KXNBATEAMTOTAL-26NOV04MIALAC-MIA101` |

## SAFE50: 48.35x posted

Minimum p 85.42%; 10/21 legs at 88%+. Independent hit chance 8.63%; residual dependence scenario 9.82%. Within-game Fréchet bounds, assuming games independent: 7.71%–17.40%.

### 4:00 PM PT — PHI @ DET

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| Detroit Pistons (DET) | Detroit over 101.5 points scored | 86.00% | 80.00% | 6.00 pp | `KXNBATEAMTOTAL-26NOV04PHIDET-DET102` |

### 4:30 PM PT — CHA @ BKN

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| Brooklyn Nets (BKN) | Brooklyn over 93.5 points scored | 88.40% | 87.00% | 1.40 pp | `KXNBATEAMTOTAL-26NOV04CHABKN-BKN94` |
| Charlotte Hornets (CHA) | Charlotte over 99.5 points scored | 87.17% | 79.00% | 8.17 pp | `KXNBATEAMTOTAL-26NOV04CHABKN-CHA100` |

### 4:30 PM PT — CHI @ NYK

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| New York Knicks (NYK) | New York wins by over 2.5 points | 88.17% | 80.00% | 8.17 pp | `KXNBASPREAD-26NOV04CHINYK-NYK3` |
| New York Knicks (NYK) | New York over 105.5 points scored | 94.17% | 93.00% | 1.17 pp | `KXNBATEAMTOTAL-26NOV04CHINYK-NYK106` |

### 4:30 PM PT — MIL @ BOS

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| Boston Celtics (BOS) | Boston wins by over 2.5 points | 87.23% | 77.00% | 10.23 pp | `KXNBASPREAD-26NOV04MILBOS-BOS3` |
| Boston Celtics (BOS) | Boston over 107.5 points scored | 90.98% | 81.00% | 9.98 pp | `KXNBATEAMTOTAL-26NOV04MILBOS-BOS108` |
| Milwaukee Bucks (MIL) | Milwaukee over 87.5 points scored | 95.53% | 93.00% | 2.53 pp | `KXNBATEAMTOTAL-26NOV04MILBOS-MIL88` |

### 5:00 PM PT — CLE @ OKC

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| Oklahoma City Thunder (OKC) | Oklahoma City over 99.5 points scored | 94.20% | 92.00% | 2.20 pp | `KXNBATEAMTOTAL-26NOV04CLEOKC-OKC100` |

### 5:00 PM PT — IND @ MEM

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| Indiana Pacers (IND) | Indiana over 101.5 points scored | 89.47% | 82.00% | 7.47 pp | `KXNBATEAMTOTAL-26NOV04INDMEM-IND102` |
| Memphis Grizzlies (MEM) | Memphis over 109.5 points scored | 89.81% | 86.00% | 3.81 pp | `KXNBATEAMTOTAL-26NOV04INDMEM-MEM110` |

### 5:00 PM PT — UTA @ NOP

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| New Orleans Pelicans (NOP) | New Orleans over 109.5 points scored | 93.29% | 79.00% | 14.29 pp | `KXNBATEAMTOTAL-26NOV04UTANOP-NOP110` |
| Utah Jazz (UTA) | Utah over 103.5 points scored | 85.57% | 84.00% | 1.57 pp | `KXNBATEAMTOTAL-26NOV04UTANOP-UTA104` |

### 5:30 PM PT — MIN @ HOU

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| Houston Rockets (HOU) | Houston over 103.5 points scored | 87.82% | 85.00% | 2.82 pp | `KXNBATEAMTOTAL-26NOV04MINHOU-HOU104` |
| Minnesota Timberwolves (MIN) | Minnesota over 97.5 points scored | 87.91% | 79.00% | 8.91 pp | `KXNBATEAMTOTAL-26NOV04MINHOU-MIN98` |

### 6:00 PM PT — POR @ PHX

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| Portland Trail Blazers (POR) | Portland over 104.5 points scored | 87.08% | 85.00% | 2.08 pp | `KXNBATEAMTOTAL-26NOV04PORPHX-POR105` |

### 6:00 PM PT — TOR @ DEN

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| Toronto Raptors (TOR) | Toronto over 105.5 points scored | 85.42% | 76.00% | 9.42 pp | `KXNBATEAMTOTAL-26NOV04TORDEN-TOR106` |

### 6:30 PM PT — DAL @ SAS

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| Dallas Mavericks / San Antonio Spurs (DAL/SAS) | Full Game: Over 209.5 points scored | 86.87% | 85.00% | 1.87 pp | `KXNBATOTAL-26NOV04DALSAS-210` |

### 7:00 PM PT — LAL @ SAC

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| Los Angeles Lakers / Sacramento Kings (LAL/SAC) | Full Game: Over 218.5 points scored | 85.46% | 82.00% | 3.46 pp | `KXNBATOTAL-26NOV04LALSAC-219` |

### 7:30 PM PT — MIA @ LAC

| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |
|---|---|---:|---:|---:|---|
| LA Clippers (LAC) | Los Angeles C over 107.5 points scored | 86.28% | 72.00% | 14.28 pp | `KXNBATEAMTOTAL-26NOV04MIALAC-LAC108` |
| Miami Heat (MIA) | Miami over 100.5 points scored | 93.05% | 93.00% | 0.05 pp | `KXNBATEAMTOTAL-26NOV04MIALAC-MIA101` |

## Evidence and boundaries

Final YES asks were captured 11:07:48 AM–11:07:53 AM PT. ESPN independently verifies the exact UTC starts, pregame status and Nov 4 Pacific date. Every leg exceeds the 45-minute gate at validation; the earliest start is 4:00 PM PT (2026-11-05T00:00:00Z). Recheck current asks and the time gate before manual use.

- [NBA official ESPN feed](https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261104&limit=1000) and [NHL feed](https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates=20261104&limit=1000). Timestamped direct captures succeeded. The Firecrawl cross-check failed for insufficient credits; web-tool access to these JSON endpoints also failed. Neither failure was treated as verification.
- `selected_market_evidence.json` contains the selected full market payloads, collection eligibility and final GET receipts. `evidence_bundle.json.gz` retains all refreshed markets, model inputs, model hashes, forecasts and ESPN schedules. `prop_audit.json`, `selection.json` and `validation.json` expose exclusions, assumptions and any unmet requirement.
- All 157 final Kalshi calls were GET; each market query used a single event_ticker. Collection and explicit positive per-event caps passed. Market creation and executable maker acceptance remain untested.
- Protected audit compared 299 existing files and observed 12 concurrent differences, listed in validation. This task wrote only its own research files and the two requested new ticket JSONs. No protected file was restored, staged or edited. No deletion, bet, push, server restart or recorder restart occurred.
- The run exceeded the requested 35-minute time box; this is disclosed rather than claimed as an on-time completion.

Reproduce with `python3 -B research/codex_nov4_safe/refresh_safe.py`, `python3 -B research/codex_nov4_safe/score_safe.py`, `OPENBLAS_NUM_THREADS=1 python3 -B research/codex_nov4_safe/build_safe.py`, then `python3 -B research/codex_nov4_safe/validate_report.py`. These write review artifacts only.
