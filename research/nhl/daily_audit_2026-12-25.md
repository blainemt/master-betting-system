# NHL Specialist daily audit — Friday 2026-12-25 (PT, Christmas Day)

Run 11:59 AM–12:05 PM PT. Zero DB: no `master.db`, `snapshots.db`, `odds_hist.db`, `pm.db`, or `dabble_board.db` was opened. `:8787` and protected processes were not touched, and `predict_daily.py` was not run. All sources were free plain fetches (`api-web.nhle.com`, DailyFaceoff, ESPN). No Firecrawl. Raw pulls are in `research/nhl/pregame_2026-12-25/`.

## ACTIONABLE summary
1. **No NHL games yesterday (Dec 24) or today (Dec 25).** NHL holiday break. `api-web` `schedule/2026-12-25` lists 0 games on Dec 25, `score/2026-12-24` and `score/2026-12-25` list 0 games, and ESPN NHL scoreboards (`20261224`, `20261225`) have 0 events. Slate Planner `research/slate_planner/2026-12-25.md` confirms `NHL 0`. Play resumes **Saturday Dec 26** with 11 games (first puck TBL @ FLA 3:00 PM PT), followed by 7 games on Dec 27.
2. **No NHL legs to grade today.** No `data/predictions/nhl_2026-12-25.json` or `nhl_2026-12-26.json` (expected). `data/real_kalshi_combos.jsonl`: latest `KXNHL` ticker date is Dec 22; the 58 entries after the last KXNHL row (slate dates Dec 23 and Dec 25) contain no NHL mention. The four Dec 25 Dabble slips (`research/dabble_tracking/slips/2026-12-25_*`) are NBA-only and each notes "0 NHL games". Grades KEEP/DEMOTE/DROP: **none applicable (0 legs)**.
3. **Refresh OK (no-op, caches current through Dec 22).** `python3 research/nhl/refresh_forward.py --since 2026-12-24` exited 0 with 0 new games added (expected on holiday break). Goalie cache: 1,272 rows / 600 games through 2026-12-22; `nhl_games.pkl`: 21,599 rows / 600 games through 2026-12-22; `team_goalie_flags.pkl`: 6,448 team-games through 2026-12-22.
4. **Dec 26 return-from-break watch items:**
   - **Forecast staleness watch:** The last canonical NHL forecast (`data/predictions/nhl_2026-12-21.json`) had `features_asof: 2026-12-15` on every market row. Verify `features_asof` on `nhl_2026-12-26.json` when generated.
   - **DFO Dec 26 goalies:** Still projected only (all 22 starter statuses `null`), identical to the Dec 23 and Dec 24 pulls. Re-pull morning of Dec 26.
   - **B2B:** No team enters Dec 26 on a B2B (3-day break). Five teams play Dec 26 and Dec 27, so they are on the **second night of a B2B on Dec 27**: BOS, CBJ, MTL, NJD, NYI.
   - **ESPN injuries:** Unchanged vs Dec 24 (114 entries: 83 IR / 23 DTD / 8 Out; 0 added, 0 removed, 0 status/note/timestamp updates). Carry-forward: BUF G Ukko-Pekka Luukkonen and NYI G Ilya Sorokin are DTD, while DFO projects Colten Ellis (BUF) and Semyon Varlamov (NYI) for Dec 26.
   - **PP TOI gap:** `nhl_games.pkl` `pp` is NaN for every skater row dated Dec 9 or later (boxscore fallback has no PP split), so recent PP-usage features cannot be built for Dec 26 from this cache.
5. **OOS research checkpoint (`research/nhl/oos_toi_pp_alt_2026-12-25/`):** Tested TOI surge, PP usage / high-TOI role, and alt-line threshold calibration on all 49 canonical prediction slates (Oct 21–Dec 21). **None promoted.** Closest watch: SOG-Under 2.5 in `[0.80, 0.97]` is consistently overconfident (**−1.44 / −2.03 / −2.03 pts**), but discovery is just under 1.5 pts and the forward CI (−5.16, +1.70) crosses 0. Re-test after Dec 26–Jan 5 adds forward slates.

No verified actionable betting edge, live-leg flag, or bug today.

---

## 1. Post-slate refresh & yesterday (Dec 24) review
- **Command:** `python3 research/nhl/refresh_forward.py --since 2026-12-24` (run 11:59:53 AM PT, **exit 0**, 41.3s, empty stderr). Output saved to `research/nhl/pregame_2026-12-25/refresh_run_1225.json` and `research/nhl/refresh_forward_lastrun.json`.
  - Window Dec 14–25, 70 completed games, source `boxscore_fallback (stats REST HTTP 400)`.
  - `goalie_cache`: 1,272 → 1,272 rows (600 games, max `2026-12-22`, 0 missing goalie rows).
  - `nhl_games_cache`: 21,599 → 21,599 rows (600 games, max `2026-12-22`, `dates_added: []`, pts coverage 1.0 on every date Dec 5–22).
  - `team_goalie_flags`: 6,448 team-games (3,224 games, max `2026-12-22`).
- **Yesterday (Dec 24) settled NHL legs:** 0 NHL games were played on Dec 24, so 0 settled NHL legs on Kalshi or Dabble and no selection misses to review.

---

## 2. Today's pre-slate audit (Dec 25) & Dec 26 lookahead (pulled 12:01 PM PT)
- **Schedule & B2B flags:**
  - Dec 24: **0 games** (`score/2026-12-24`, ESPN scoreboard `20261224` = 0 events).
  - Dec 25: **0 games** (`schedule/2026-12-25`, `score/2026-12-25`, ESPN scoreboard `20261225` = 0 events).
  - Dec 26: **11 games** — TBL @ FLA 3:00 PM PT; NYI @ BOS, NJD @ BUF, TOR @ MTL, PIT @ CAR, DET @ NSH, WPG @ MIN 4:00 PM PT; CBJ @ WSH 5:00 PM PT; VAN @ CGY, UTA @ LAK, VGK @ SJS 7:00 PM PT. Dec 27: **7 games**; Dec 28: **7**; Dec 29: **11**; Dec 30: **5**.
  - **B2B flags:** none entering Dec 26. Dec 26→27 B2B (second night Dec 27): **BOS, CBJ, MTL, NJD, NYI**.
- **DailyFaceoff starting goalies:**
  - `starting-goalies/2026-12-25`: HTTP 200, 0 games.
  - `starting-goalies/2026-12-26`: HTTP 200, 11 games, all 22 projected starters still have status `null`; **0 changes** vs the Dec 24 (and Dec 23) pulls: TBL Vasilevskiy @ FLA Markstrom; WPG Skinner @ MIN Wallstedt; DET Postava @ NSH Saros; NJD Hellebuyck @ BUF Ellis; TOR Stolarz @ MTL Dobes; PIT Murashov @ CAR Kochetkov; NYI Varlamov @ BOS Swayman; CBJ Greaves @ WSH Thompson; VGK Hart @ SJS Nedeljkovic; UTA Vejmelka @ LAK Forsberg; VAN Merilainen @ CGY Wolf.
- **ESPN NHL injuries** (`pregame_2026-12-25/espn_inj_1225.json`): 114 total entries (83 IR, 23 Day-To-Day, 8 Out). Diff vs Dec 24 pull: **0 added, 0 removed, 0 changed**. The 22 teams playing Dec 26 account for 76 entries (54 IR / 18 DTD / 4 Out).
- **Predictions & active legs:**
  - `data/predictions/nhl_2026-12-25.json` and `nhl_2026-12-26.json`: do not exist (expected). Latest file remains `nhl_2026-12-21.json` (`features_asof: 2026-12-15`).
  - Active/candidate NHL legs: **0**. Grades: **KEEP 0 / DEMOTE 0 / DROP 0**.

---

## 3. OOS research checkpoint: `research/nhl/oos_toi_pp_alt_2026-12-25/`
Script `run.py`, results `results.json`. Preregistered hypotheses, feature definitions, discovery-frozen cutoffs, and the promotion bar were written in the script docstring before outcomes were computed.
- **Data:** 49 canonical prediction slates (discovery 33 slates Oct 21–Nov 30, holdout 13 slates Dec 1–16, forward 3 slates Dec 17/18/21), skaters with `toi > 0` joined to `nhl_games.pkl`. Canonical files contain only `player_points` and `player_shots_on_goal`, so Assists-NO / Goals-NO were not tested.
- **Metric:** `bias = (hit_rate - mean_model_p) * 100` (percentage points; negative = model overconfident). Game-clustered bootstrap 95% CIs (1,000 reps, seed 25). Features use only games strictly before the slate date.
- **Promotion bar:** consistent sign across all 3 periods, `|metric| >= 1.5` pts in all 3 periods, 95% CI excluding 0 in both holdout and forward, and >= 5 forward games per arm.

### Part A — TOI surge (last-5 mean TOI minus prior-15 mean TOI; top Q75 `>= +1.104` vs bottom Q25 `<= -0.890`, cutoffs frozen on discovery)
| Market / Band | Discovery diff (95% CI) | Holdout diff (95% CI) | Forward diff (95% CI) |
|---|---|---|---|
| Points-NO `[0.80, 0.97]` | +1.43 (−2.06, +5.01) | **−4.45 (−8.70, −0.46)** | −3.60 (−11.80, +5.29) |
| Points-1+ YES | +2.55 (−2.87, +8.35) | +0.83 (−3.62, +5.79) | +9.46 (−2.55, +19.16) |
| SOG-Under `[0.80, 0.97]` | +0.31 (−2.89, +3.43) | +1.47 (−1.52, +4.40) | −0.34 (−8.52, +7.94) |

**Result: NOT PROMOTED.** Points-NO flips sign (positive in discovery, negative in holdout/forward). Points-1+ YES keeps a positive sign but holdout is only +0.83 and no CI excludes 0. Surge needs 20 prior games, so only 2,844 of 8,717 discovery player-slates qualify.

### Part B — PP usage, fallback high-TOI role
`pp` (PP TOI) exists but is NaN from Dec 9 onward, so recent PP usage is defined for only 11 of 754 forward player-slates (3 forward games per arm). PP usage top Q75 (`>= 2.61` min) vs bottom Q25 (`<= 0.06` min): Points-NO `[0.80, 0.97]` −0.89 / −1.44 / −2.07, SOG-Under `[0.80, 0.97]` −0.21 / +2.43 / −20.75. **Inconclusive** (forward sample inadequate), so the preregistered fallback applies.

| High-TOI role (last-10 mean TOI Q75 `>= 19.69` vs Q25 `<= 13.82`) | Discovery diff (95% CI) | Holdout diff (95% CI) | Forward diff (95% CI) |
|---|---|---|---|
| Points-NO `[0.80, 0.97]` | **−2.73 (−4.93, −0.65)** | −0.05 (−3.89, +3.58) | −0.48 (−6.58, +6.14) |
| SOG-Under `[0.80, 0.97]` | −0.17 (−1.87, +1.49) | +0.72 (−1.97, +3.18) | −0.03 (−9.42, +8.12) |

**Result: NOT PROMOTED.** The discovery Points-NO gap (high-TOI skaters more overconfident) does not persist in holdout or forward.

### Part C — Alt-line threshold calibration, bias in `[0.80, 0.97]`
| Market / threshold | Discovery bias (95% CI) | Holdout bias (95% CI) | Forward bias (95% CI) |
|---|---|---|---|
| Points-NO 1+ (0.5) | **−3.01 (−5.15, −1.04)** | **−3.51 (−6.91, −0.01)** | +0.10 (−9.47, +7.53) |
| Points-NO 2+ (1.5) | **−1.30 (−2.34, −0.33)** | −1.32 (−3.03, +0.22) | +0.21 (−3.54, +3.42) |
| Points-NO 3+ (2.5) | −0.85 (−2.30, +0.46) | **−3.01 (−6.01, −0.47)** | −0.74 (−5.95, +3.95) |
| Points-NO all lines | **−1.57 (−2.49, −0.64)** | **−2.01 (−3.58, −0.52)** | +0.04 (−3.35, +3.01) |
| SOG-Under 1.5 | **−2.41 (−4.62, −0.19)** | **−4.62 (−8.65, −0.81)** | +0.48 (−8.41, +8.04) |
| SOG-Under 2.5 | **−1.44 (−2.39, −0.56)** | **−2.03 (−3.29, −0.78)** | −2.03 (−5.16, +1.70) |
| SOG-Under 3.5 | −0.72 (−1.67, +0.10) | **−1.75 (−2.98, −0.42)** | +0.18 (−3.29, +2.99) |
| SOG-Under 4.5 | +0.59 (−0.40, +1.50) | +0.11 (−1.44, +1.58) | **−4.12 (−8.01, −0.45)** |
| SOG-Under all lines | **−0.83 (−1.51, −0.26)** | **−1.66 (−2.51, −0.83)** | −1.55 (−4.30, +0.95) |

SOG-Under 0.5 in the band has only 2 discovery rows and none in holdout/forward, so it is not evaluated.

**Result: NOT PROMOTED.** The discovery/holdout overconfidence on Points-NO and lower SOG-Under lines does not carry into forward (forward ≈ 0 on Points-NO). Watch candidate: **SOG-Under 2.5** is negative in all three periods (−1.44 / −2.03 / −2.03), but discovery is just short of 1.5 pts and the forward CI crosses 0. SOG-Under all lines is also consistently negative but discovery is −0.83. SOG-Under 4.5 turns negative only in forward.

Nothing is promoted. No production source was changed.

---

## Files (this commit)
- `research/nhl/daily_audit_2026-12-25.md`
- `research/nhl/refresh_forward_lastrun.json`
- `research/nhl/pregame_2026-12-25/*` (schedules, scores, ESPN scoreboards & injuries, DFO Dec 25 & Dec 26 HTML, refresh output JSON)
- `research/nhl/oos_toi_pp_alt_2026-12-25/*` (`run.py`, `results.json`)
