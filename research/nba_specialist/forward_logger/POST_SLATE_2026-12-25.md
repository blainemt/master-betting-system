# Post-slate grading — 2026-12-25 (PT)

Run: `2026-12-26T08:15:30-08:00` PT (`grade_slate.py --date 2026-12-25`, exit 0, `errors: []`, `audit.db_touches: 0`, `kalshi_box_mismatch: 0`).
Paper only — no live bets, no DB access, no git-tracked source edits.

*(Note: `2026-12-24` had no pre-tip logs in `logs/2026-12-24/` — Christmas Eve break; ESPN API call from this session returned HTML, not checked further.)*

## Slate check & completion status

All **5 NBA games** on `2026-12-25` (PT) are `STATUS_FINAL`. **2 of 5** qualified as both clean blowout-minutes games and clean Q/DTD-mixture games (**0 starter mismatches** on logged games). The 3 earlier Christmas matinée games missed T-30/T-5 coverage because the first `log_pregame.py` run on Dec 25 fired at `12:49:05 PM PT` (after SA@NY and MIA@BOS tipped off; PHI@LAL tipped at 2:00 PM PT, 2 min before the second run at `14:02:42 PM PT`):

| Event | Matchup | Tip (PT) | Final | Close spread (home) / total | T-5 mins | Starters confirmed | Graded legs | Clean blowout | Clean Q/DTD |
|---|---|---|---|---|---|---|---|---|---|
| 401909097 | SA@NY | 9:00 AM | SA 93 – NY 91 (tot 184, mgn -2) | — (pre-logger start) | — | no | 0 | NO | NO |
| 401909098 | MIA@BOS | 11:30 AM | BOS 131 – MIA 85 (tot 216, mgn +46) | — (pre-logger start) | — | no | 0 | NO | NO |
| 401909099 | PHI@LAL | 2:00 PM | PHI 126 – LAL 104 (tot 230, mgn -22) | -1.5 / 218.5 at 70.9m (adhoc) | missed (70.9m) | no | 470 | NO | NO |
| 401909100 | OKC@MIN | 5:00 PM | OKC 114 – MIN 107 (tot 221, mgn -7) | -4.5 / 223.5 (DraftKings) | 8.9m | OKC yes, MIN yes | 378 | YES | YES |
| 401909101 | DEN@GS | 7:30 PM | DEN 116 – GS 108 (tot 224, mgn -8) | +3.5 / 236.5 (DraftKings) | 14.0m | DEN yes, GS yes | 452 | YES | YES |

- Total Dec 25 ladder legs logged: **1,332** (**1,300 graded: 650 hit / 650 miss**; **32 DNP**; **0 Kalshi-vs-box mismatches**).
- DNP voids (1 player, 32 legs): `DEN Rui Hachimura` (32 legs, `OUT`, stale `proj_min=29.0`).
- Blowout context: **2 of 5 games** finished at `|margin| >= 20` (`MIA@BOS +46`, `PHI@LAL -22`). Both clean evening games were competitive (`OKC@MIN -7`, `DEN@GS -8`).
- Scheduling gap note (not a code bug): holiday matinée tips started at 9:00 AM PT vs typical 4:00 PM PT slate cadence. On future holiday/matinée slates, start `log_pregame.py` before the earliest tip.
- Pre-existing log note: `logs/runs.jsonl` has 1 truncated line from `2026-12-18T18:38:36-08:00` (line 49); `grade_slate.py` ignores it cleanly with `errors: []`.

## Injury-listed players & pre-tip status transitions (Dec 25)

`graded_injuries.jsonl`: **579 rows**, **31 players** at `is_consensus_latest` (**24 OUT -> 0 played**, **6 AVAILABLE -> 6 played**, **1 PROBABLE -> 1 played**; **0 unexpected OUT appearances**):

| Game | Team | Player | Status trajectory (pre-tip sources) | Latest consensus (mtt) | Played | Box min |
|---|---|---|---|---|---|---|
| DEN@GS | GS | Draymond Green | espn:OUT, rw:PROBABLE, pdf:PROBABLE -> AVAILABLE | AVAILABLE (14.0m) | YES | 20.0 |
| DEN@GS | GS | Stephen Curry | espn:DTD, rw:QUESTIONABLE, pdf:QUESTIONABLE -> AVAILABLE | AVAILABLE (14.0m) | YES | 30.0 |
| OKC@MIN | MIN | Donte DiVincenzo | espn:OUT, rw:QUESTIONABLE, pdf:QUESTIONABLE -> AVAILABLE | AVAILABLE (8.9m) | YES | 24.0 |
| PHI@LAL | PHI | LeBron James | espn:DTD, rw:PROBABLE, pdf:PROBABLE | PROBABLE (70.9m) | YES | 32.0 |
| PHI@LAL | LAL | Quentin Grimes | pdf:AVAILABLE | AVAILABLE (70.9m) | YES | 32.0 |
| PHI@LAL | LAL | Adou Thiero | pdf:AVAILABLE | AVAILABLE (70.9m) | YES | 9.0 |
| PHI@LAL | PHI | Adem Bona | pdf:AVAILABLE | AVAILABLE (70.9m) | YES | 17.0 |

*(Note: `espn` lagged `nba_official_pdf` on Green, Curry, and DiVincenzo, showing `OUT`/`DTD` while the official PDF had already upgraded them to `AVAILABLE`.)*

## Dec 25 single-slate ladder metrics (paper only, fee = `0.07*a*(1-a)`)

| Bucket | n | g | hit | ask | hit - ask | ROI (fee) |
|---|---|---|---|---|---|---|
| YES mid 40–60c | 104 | 3 | 0.462 | 0.496 | -0.034 | -0.126 |
| NO mid 40–60c | 106 | 3 | 0.491 | 0.498 | -0.007 | -0.061 |
| YES alt 70–85c | 79 | 3 | 0.747 | 0.772 | -0.025 | -0.032 |
| **YES alt >=85c (all)** | 70 | 3 | **0.971** | 0.905 | +0.066 | +0.066 |
| — kept (`!drop_miss15`) | 47 | 3 | 0.979 | 0.917 | +0.062 | +0.061 |
| — dropped (`drop_miss15`) | 23 | 3 | 0.957 | 0.880 | +0.076 | +0.077 |
| — `lowalt_thr` kept | 41 | 3 | 0.976 | 0.918 | +0.058 | +0.057 |
| — `lowalt_thr` dropped | 21 | 3 | 0.952 | 0.882 | +0.070 | +0.070 |
| — `model_below_ask=False` | 5 | 3 | 1.000 | 0.888 | +0.112 | +0.118 |
| — `model_below_ask=True` | 61 | 3 | 0.967 | 0.904 | +0.063 | +0.063 |
| NO alt 70–85c | 112 | 3 | 0.848 | 0.779 | +0.069 | +0.075 |
| NO alt >=85c (all) | 202 | 3 | 0.946 | 0.934 | +0.011 | +0.007 |
| — `trap_gt15` kept | 188 | 3 | 0.941 | 0.937 | +0.004 | -0.001 |
| — `trap_gt15` dropped | 14 | 3 | 1.000 | 0.894 | +0.106 | +0.112 |
| YES 70–85c `trap_gt15` kept / dropped | 18 / 61 | 3 | 0.556 / 0.803 | 0.777 / 0.771 | -0.221 / +0.033 | -0.307 / +0.029 |
| NO 70–85c `trap_gt15` kept / dropped | 37 / 75 | 3 | 0.865 / 0.840 | 0.798 / 0.770 | +0.067 / +0.070 | +0.075 / +0.075 |
| `raw_edge >= +10pt` mid | 42 | 3 | 0.548 | 0.506 | +0.042 | +0.031 |
| — same-ladder alt 70–85c | 30 | 3 | 0.900 | 0.773 | +0.127 | — |
| — same-ladder alt 85–95c | 24 | 3 | 0.917 | 0.903 | +0.014 | — |

Mid-line calibration (Dec 25):
- YES mid (n=104): raw Brier `0.2427` / LL `0.6841`, cal Brier `0.2336` / LL `0.6600`, ask Brier `0.2342` / LL `0.6612`.
- NO mid (n=106): raw Brier `0.2462` / LL `0.6913`, cal Brier `0.2383` / LL `0.6696`, ask Brier `0.2389` / LL `0.6708`.
- `blend40` on low alt YES (n=66): `cal_p` Brier `0.0336` / LL `0.1650` vs `blend40` Brier `0.0365` / LL `0.1757` vs `raw` `0.0490` / `0.2200` vs `ask` `0.0324` / `0.1581`.

*(3-game sample variance: YES >=85c went 68/70 (97.1%), NO 70-85c hit 84.8%. Do not over-index on 3 games.)*

## Cumulative forward-test scorecard (8 dates, Dec 17–25; full detail in `summary.md`)

- **Final games logged:** **62** (holdout-eligible 62)
- **Clean blowout-minutes gate:** **44 / 100** (+2 on Dec 25)
- **Clean Q/DTD-mixture gate:** **45 / 100** (+2 on Dec 25)
- **Legs graded:** **18,978** (340 DNP, 126 ungraded, **4** historical Kalshi-vs-box mismatches — 2 on Dec 17, 2 on Dec 18, **0** on Dec 21–25)
- **Low alt YES (`>=15%` miss-rate drop, `ask >= .85`):** all `n=1098 hit=0.899 ask=0.907 (-0.008, CI[-0.030,+0.017], roi=-0.015)`; kept `n=770 hit=0.916 ask=0.915 (+0.000, CI[-0.025,+0.022], roi=-0.006)`; dropped `n=328 hit=0.860 ask=0.887 (-0.027, CI[-0.060,+0.009], roi=-0.038)`. `lowalt_thr` subset kept `n=705 hit=0.923 ask=0.917 (+0.006, CI[-0.018,+0.027], roi=+0.001)` vs dropped `n=292 hit=0.860 ask=0.887 (-0.027, roi=-0.038)`.
- **`blend40` (n=1,002, g=46):** `cal_p` Brier `0.0954` / LL `0.3377` vs `blend40` Brier `0.0958` / LL `0.3410` (diff Brier `+0.00034 CI[-0.0017,+0.0023]`, LL `+0.00322 CI[-0.0036,+0.0106]` — slightly worse than `cal_p`, indistinguishable from 0).
- **`model_below_ask`:** low alt YES kept `n=115 hit=0.870 ask=0.895 (-0.026, roi=-0.036)` vs dropped `n=890 hit=0.895 ask=0.903 (-0.008, roi=-0.015)`; NO `>=.85` kept `n=376 (-0.018)` vs dropped `n=1820 (-0.012)`.
- **`>15%` trap filter (YES vs NO divergence persists):**
  - `yes_ask85`: kept `n=772 (-0.001, roi=-0.007)` vs dropped `n=326 (-0.024, roi=-0.035)`.
  - `yes_all`: kept `n=1043 (-0.002, roi=-0.011)` vs dropped `n=8509 (-0.016, CI[-0.030,-0.003], roi=-0.075)`.
  - `no_ask85`: kept `n=2559 (-0.011, CI[-0.024,-0.000], roi=-0.016)` vs dropped `n=423 (-0.002, roi=-0.010)`.
  - `no_ask70_85`: kept `n=432 (-0.009)` vs dropped `n=1089 (+0.009, CI[-0.019,+0.036])`.
- **Mid-line calibration (40–60c, g=46):** YES `n=1540` cal Brier `0.2477` / LL `0.6886` (ask `0.2479` / `0.6890`, raw `0.2551` / `0.7051`); NO `n=1580` cal Brier `0.2456` / LL `0.6842` (ask `0.2456` / `0.6844`, raw `0.2532` / `0.7007`).
- **Anchors `raw_edge >= 10`:** `n=387 g=45` -> same-ladder alt 70–85c `n=273 hit=0.787 ask=0.775 (+0.012, CI[-0.048,+0.066], roi=+0.000)`; 85–95c `n=217 hit=0.903 ask=0.897 (+0.006, CI[-0.031,+0.040], roi=-0.001)`. `cal_edge_ge10`: `n=0`.
- **Q/DTD watch cohort (f):** `n=0` at last capture (same reason as prior slates: upgrades resolve before last pre-tip snapshot; test `p_mix` at T-90/T-60 in `cond_proj.jsonl`).

## Notable high-rated misses & biggest raw-vs-ask discrepancies (Dec 25)

**13 total `ask >= 0.85` misses** (**11 NO / 2 YES**):

| Game | Player | Leg | Actual (min / proj / delta) | Ask / Cal / Raw | Prior miss (n) | Flags | Why it missed / rule |
|---|---|---|---|---|---|---|---|
| OKC@MIN | Isaiah Hartenstein | `3PT NO 2` (also `NO 1`) | 2 (32m / 29.2m / +2.8m) | 0.96 / 0.957 / 0.934 | 3.6% (28) | none | Low-volume shooter 3PT variance spike (+2.8m); `NO 1` also missed at 0.85 ask. |
| OKC@MIN | Jared McCain | `PTS NO 25`, `3PT NO 5` | 31 PTS, 5 3PM (34m / 30.4m / +3.6m) | 0.92 / 0.909 / 0.833; 0.90 / 0.891 / 0.830 | 3.3% (30); 10.0% (30) | none | Hot shooting + extra 3.6m in close 7-pt game; double-correlated miss on same player. |
| DEN@GS | Nikola Jokić | `AST NO 14` | 14 (36m / 34.8m / +1.2m) | 0.92 / 0.914 / 0.876 | 3.6% (28) | none | Right-tail ceiling game in close 8-pt contest; standard star-facilitator variance. |
| DEN@GS | Yaxel Lendeborg | `AST NO 8` | 8 (36m / 32.2m / +3.8m) | 0.91 / 0.902 / 0.850 | 10.0% (30) | none | +3.8m in close game pushed AST right to threshold. |
| DEN@GS | Derrick Jones Jr. | `REB NO 8` | 8 (33m / 25.5m / +7.5m) | 0.89 / 0.886 / 0.858 | 7.4% (27) | none | **+7.5m minutes jump** above projection — classic `NO` tail risk. |
| PHI@LAL | Sandro Mamukelashvili | `REB YES 2` | 1 (13m / 17.6m / -4.6m) | 0.87 / 0.860 / 0.794 | 10.0% (30) | none | **-4.6m drop** in 22-pt blowout (`PHI 126–LAL 104`). |
| PHI@LAL | VJ Edgecombe | `PTS NO 20` | 21 (31m / 34.4m / -3.4m) | 0.86 / 0.859 / 0.853 | 10.3% (29) | none | Efficiency variance despite 3.4m fewer minutes in blowout. |
| PHI@LAL | LeBron James | `REB NO 10` | 12 (32m / 33.2m / -1.2m) | 0.85 / 0.854 / 0.879 | 13.0% (23) | none | Close to `trap_gt15` (13.0%); `PROBABLE` return played full 32m. |
| DEN@GS | **Draymond Green** | `AST YES 4` | 2 (20m / 26.6m / **-6.6m**) | 0.85 / 0.836 / 0.745 | **31.8% (22)** | **`drop15=True`, `trap=True`** | **Caught by both filters.** Injury-return (`AVAILABLE` at T-14m) minutes cap (20m vs 26.6m pj). |
| OKC@MIN | **Donte DiVincenzo** | `3PT NO 4` | 4 (24m / 12.0m / **+12.0m**) | 0.85 / None / **0.996** | None (0) | none | **Stale injury-return projection** (12m pj vs 24m actual after `Q/OUT -> AVAILABLE` at T-9m) + `hist_n=0` (only 1 game in `hist_box`). |
| DEN@GS | Brandon Williams | `REB NO 4` | 4 (20m / 16.1m / +3.9m) | 0.85 / 0.843 / 0.795 | 8.7% (23) | none | +3.9m backup minutes jump. |

**Biggest `raw_model_p - ask >= 10pt` misses (`n=137` total, `hit=0.365` vs `ask=0.409`, `roi=-0.197`):**
- **Injury-return & teammate-return minutes staleness dominated the tail:**
  1. `MIN Donte DiVincenzo` (`3PT NO 2`, `raw=0.895 vs ask=0.44`, `+45.5pt`; `3PT NO 1`, `+36.0pt`; `PTS NO 5`, `+35.2pt`): model kept stale `proj_min=12.0` (`hist_n=0`) even after official PDF cleared him `AVAILABLE` -> actual **24m, 13 PTS, 4 3PM**.
  2. `GS Charles Bassey` (`REB YES 6`, `raw=0.792 vs ask=0.51`, `+28.2pt`; `REB YES 8/10`, `+27.2/+20.8pt`): model projected **21.2m** (generated at `18:15 PT`, assuming Draymond Green sat/limited) -> Green played 20m, crushing Bassey to **5.0m (2 REB)**.
- **Candidate rule/feature (paper OOS only, not promoted):** Gate or flag any leg with (a) player returning from injury with `hist_n < 5` or `|proj_min - market_implied_min|` anomaly after a `Q/OUT/PROB -> AVAILABLE` transition, and (b) teammate backup-big minutes projected prior to a starter's `AVAILABLE` upgrade.

## Next gate status

- Progress toward **100 clean blowout / 100 clean Q/DTD** games: **44 / 100** and **45 / 100** (+2 each from Dec 25).
- Alert threshold NOT reached: no verified positive actionable edge (all cumulative CIs span 0 or negative), not at ~100-game milestone, and no pipeline code bug (early Christmas matinée gap was schedule-driven). Staying silent to Grok Bot and Chief of Staff per standing instruction.
