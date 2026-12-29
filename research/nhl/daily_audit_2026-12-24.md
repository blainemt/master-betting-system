# NHL Specialist daily audit — Thursday 2026-12-24 (PT, Christmas Eve)

Run 11:52 AM–11:56 AM PT. Zero DB: no `master.db`, `snapshots.db`, `odds_hist.db`, `pm.db`, or `dabble_board.db` was opened. `:8787` and protected processes were not touched, and `predict_daily.py` was not run. All sources were free plain fetches (`api-web.nhle.com`, DailyFaceoff, ESPN). No Firecrawl. Raw pulls are in `research/nhl/pregame_2026-12-24/`.

## ACTIONABLE summary
1. **No NHL games yesterday (Dec 23), today (Dec 24), or tomorrow (Dec 25).** NHL holiday break. `api-web` `schedule/2026-12-24` and `score/2026-12-23` / `score/2026-12-24` list 0 games, and ESPN NHL scoreboard (`20261224`) has 0 events. Slate Planner `research/slate_planner/2026-12-24.md` confirms `NHL 0`. Play resumes **Saturday Dec 26** with 11 games (first puck TBL @ FLA 3:00 PM PT), followed by 7 games on Dec 27.
2. **No NHL legs to grade today.** No `data/predictions/nhl_2026-12-24.json` (expected). `data/real_kalshi_combos.jsonl` has no `KXNHL` ticker in recent entries (none dated Dec 23 or later). No Dabble slips for Dec 23–24 (`research/dabble_tracking/slips/` has no new slips since Dec 17 + the Dec 23 capture blocker). Grades KEEP/DEMOTE/DROP: **none applicable (0 legs)**.
3. **Refresh OK (no-op, caches current through Dec 22).** `python3 research/nhl/refresh_forward.py --since 2026-12-23` exited 0 with 0 new games added (expected on holiday break). Goalie cache: 1,272 rows / 600 games through 2026-12-22; `nhl_games.pkl`: 21,599 rows / 600 games through 2026-12-22; `team_goalie_flags.pkl`: 6,448 team-games through 2026-12-22.
4. **Dec 26 pre-slate watch items (carry-forward):**
   - **Forecast staleness watch:** The last canonical NHL forecast (`data/predictions/nhl_2026-12-21.json`) had `features_asof: 2026-12-15`. Verify `features_asof` on `nhl_2026-12-26.json` when generated.
   - **DFO Dec 26 goalies:** Still projected only (all 22 starter statuses `null`). Re-pull morning of Dec 26.
   - **ESPN injuries:** Unchanged count vs Dec 23 (114 entries: 83 IR / 23 DTD / 8 Out); only 1 timestamp/note update (SJS LW Ivar Stenberg DTD updated Dec 23 3:18 PM PT, "not expected to miss much more time").
5. **OOS research checkpoint (`research/nhl/oos_goalie_b2b_2026-12-24/`):** Tested opposing backup goalie (`opp_backup`), opposing goalie quality (`opp_g_q` weak Q25 vs strong Q75), and team/opponent B2B residuals on all 49 canonical prediction slates (Oct 21–Dec 21). **None promoted.** One watch candidate: facing a weak opposing goalie (`opp_g_q <= -0.0033`) vs a strong one (`>= +0.0059`) makes Points-NO `[0.80, 0.97]` consistently more overconfident across all three periods (**−2.76 / −2.34 / −3.69 pts**), but holdout and forward 95% CIs cross 0. Re-test after Dec 26–Jan 5 adds forward slates.

No verified actionable betting edge, live-leg flag, or bug today.

---

## 1. Post-slate refresh & yesterday (Dec 23) review
- **Command:** `python3 research/nhl/refresh_forward.py --since 2026-12-23` (run 11:53:30 AM PT, **exit 0**, 44.7s, no stderr). Output saved to `research/nhl/pregame_2026-12-24/refresh_run_1224.json` and `research/nhl/refresh_forward_lastrun.json`.
  - Window Dec 13–24, 74 completed games, source `boxscore_fallback (stats REST HTTP 400)`.
  - `goalie_cache`: 1,272 → 1,272 rows (600 games, max `2026-12-22`, 0 missing goalie rows).
  - `nhl_games_cache`: 21,599 → 21,599 rows (600 games, max `2026-12-22`, `dates_added: []`, pts coverage 1.0 on every date Dec 5–22).
  - `team_goalie_flags`: 6,448 team-games (3,224 games, max `2026-12-22`).
- **Yesterday (Dec 23) settled NHL legs:** 0 NHL games were played on Dec 23, so 0 settled NHL legs on Kalshi or Dabble and no selection misses to review.

---

## 2. Today's pre-slate audit (Dec 24, pulled 11:54 AM PT)
- **Schedule & B2B flags:**
  - Dec 24: **0 games** (`api-web` `schedule/2026-12-24`, `score/2026-12-24`, ESPN scoreboard `20261224` = 0 events).
  - Dec 25: **0 games**.
  - Dec 26: **11 games**; Dec 27: **7 games**; Dec 28: **7 games**; Dec 29: **11 games**; Dec 30: **5 games**.
  - **B2B flags:** none applicable today (and no team enters Dec 26 on a B2B after the 3-day break).
- **DailyFaceoff starting goalies:**
  - `starting-goalies/2026-12-24`: HTTP 200, 0 games.
  - `starting-goalies/2026-12-26`: HTTP 200, 11 games, all 22 projected starters still have status `null` (unchanged from Dec 23 pull): TBL Vasilevskiy @ FLA Markstrom; WPG Skinner @ MIN Wallstedt; DET Postava @ NSH Saros; NJD Hellebuyck @ BUF Ellis; TOR Stolarz @ MTL Dobes; PIT Murashov @ CAR Kochetkov; NYI Varlamov @ BOS Swayman; CBJ Greaves @ WSH Thompson; VGK Hart @ SJS Nedeljkovic; UTA Vejmelka @ LAK Forsberg; VAN Merilainen @ CGY Wolf.
- **ESPN NHL injuries** (`pregame_2026-12-24/espn_inj_1224.json`): 114 total entries (83 IR, 23 Day-To-Day, 8 Out). Diff vs Dec 23 pull: 0 added, 0 removed, 1 note/timestamp update:
  - SJS LW Ivar Stenberg (Day-To-Day, updated 2026-12-23T23:18Z / 3:18 PM PT): "Stenberg (lower body) is not expected to miss much more time, Sheng Peng of San Jose Hockey Now reports Wednesday."
- **Predictions & active legs:**
  - `data/predictions/nhl_2026-12-24.json`: does not exist (expected, 0 games). Latest file remains `nhl_2026-12-21.json` (`features_asof: 2026-12-15`).
  - Active/candidate NHL legs: **0**. Grades: **KEEP 0 / DEMOTE 0 / DROP 0**.

---

## 3. OOS research checkpoint: `research/nhl/oos_goalie_b2b_2026-12-24/`
Script `run.py`, results `results.json`. Preregistered hypotheses, periods, and promotion rules were written in the script docstring before outcomes were computed.
- **Data:** 49 canonical prediction slates (Oct 21–Dec 21; discovery 33 slates Oct 21–Nov 30, holdout 13 slates Dec 1–16, forward 3 slates Dec 17/18/21), skaters with `toi > 0` joined to `nhl_games.pkl` and `team_goalie_flags.pkl`.
- **Metric:** `bias = (hit_rate - mean_model_p) * 100` (percentage points; negative = model overconfident). Game-clustered bootstrap 95% CIs (1,000 reps, seed 24).
- **Promotion bar:** consistent sign across all 3 periods, `|diff| >= 1.5` pts in all 3 periods (negative for Parts A/B on Points-NO), and 95% CI excluding 0 in both holdout and forward.

### Part A — Opposing Backup Goalie (`opp_backup == 1` minus `0`)
| Market / Band | Discovery diff (95% CI) | Holdout diff (95% CI) | Forward diff (95% CI) |
|---|---|---|---|
| Points-NO `[0.80, 0.97]` | −0.18 (−2.13, +1.53) | +1.12 (−1.89, +4.34) | +1.13 (−4.49, +7.47) |
| Points-1+ YES | −0.73 (−3.79, +2.27) | +0.51 (−3.83, +5.08) | +0.82 (−8.22, +9.44) |

**Result: NOT PROMOTED.** No systematic residual bias from the binary opposing-backup indicator.

### Part B — Opposing Goalie Quality (`opp_g_q` weak Q25 `<= -0.0033` minus strong Q75 `>= +0.0059`, cutoffs frozen on discovery)
| Market / Band | Discovery diff (95% CI) | Holdout diff (95% CI) | Forward diff (95% CI) |
|---|---|---|---|
| Points-NO `[0.80, 0.97]` | **−2.76 (−5.23, −0.35)** | −2.34 (−6.62, +2.10) | −3.69 (−11.73, +4.87) |
| Points-1+ YES | +3.42 (−0.49, +7.29) | +4.57 (−2.08, +11.74) | −2.18 (−19.83, +13.93) |

**Result: NOT PROMOTED (watch candidate).** On Points-NO `[0.80, 0.97]`, facing a bottom-quartile opposing goalie vs a top-quartile opposing goalie shows consistent negative residual bias across all three periods (−2.76 / −2.34 / −3.69 pts; discovery CI excludes 0), suggesting the served model may slightly under-react to prior goalie quality. Holdout (37 vs 50 games) and forward (6 vs 9 games) CIs still cross 0, so it does not meet the promotion bar. Re-test after Dec 26–Jan 5 expands the forward sample.

### Part C — Team & Opponent Back-to-Back (`b2b == 1` minus `0`)
| Market / Band | Discovery diff (95% CI) | Holdout diff (95% CI) | Forward diff (95% CI) |
|---|---|---|---|
| SOG-Under all, `team_b2b` | −0.24 (−1.62, +1.20) | −0.84 (−4.34, +2.35) | −2.67 (−8.28, +5.68) |
| SOG-Under `[0.80, 0.97]`, `team_b2b` | +0.06 (−1.90, +1.99) | −1.19 (−5.02, +2.21) | −4.14 (−14.72, +7.38) |
| SOG-Under all, `opp_team_b2b` | −0.75 (−2.34, +0.71) | −0.44 (−2.96, +1.94) | −4.61 (−9.34, +5.78) |
| SOG-Under `[0.80, 0.97]`, `opp_team_b2b` | −1.16 (−3.26, +0.97) | −1.70 (−4.05, +0.63) | −6.94 (−15.52, +4.68) |
| Points-NO `[0.80, 0.97]`, `team_b2b` | +1.98 (−0.68, +4.37) | +1.18 (−3.28, +5.19) | −8.93 (−16.65, +0.33) |
| Points-NO `[0.80, 0.97]`, `opp_team_b2b` | +0.70 (−2.69, +3.76) | −1.93 (−6.25, +1.98) | −9.00 (−16.88, +2.62) |

**Result: NOT PROMOTED.** All CIs cross 0 (forward has only 4 B2B games). `opp_team_b2b` on SOG-Under `[0.80, 0.97]` has a consistent negative sign (−1.16 / −1.70 / −6.94) worth keeping on the Dec 26–Jan 5 re-test list, but nothing is actionable yet.

Nothing is promoted. No production source was changed.

---

## Files (this commit)
- `research/nhl/daily_audit_2026-12-24.md`
- `research/nhl/refresh_forward_lastrun.json`
- `research/nhl/pregame_2026-12-24/*` (schedules, scores, ESPN scoreboard & injuries, DFO Dec 24 & Dec 26 HTML, refresh output JSON)
- `research/nhl/oos_goalie_b2b_2026-12-24/*` (`run.py`, `results.json`)
