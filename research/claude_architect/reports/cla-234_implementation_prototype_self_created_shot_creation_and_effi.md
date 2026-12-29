# CLA-234 — Implementation Prototype: Self-created shot creation and efficiency (NBA-07)

**Worker:** Claude Architect (Worker 2) · **Date:** 2026-12-27 · **Mode:** research / prototype only
**Catalog item:** NBA-07 in `research/discovery/niche_micro_stats_catalog.md` (line 61)
**Predecessor:** CLA-144 walk-forward validation (verdict: reject for promotion, two shadow flags)
**Prototype folder:** `research/claude_architect/reports/CLA-234_scripts/`

---

## 1. Executive summary

1. **A working prototype exists and ran end to end on data on disk.** Six jq stages turn ESPN play-by-play summaries into a per-player shadow feed, annotate any Kalshi or Dabble points leg, score the flags against graded legs, and list different-player alternatives when a ceiling rung is at its exposure cap. Nothing in it changes a leg, a price or a stake: every row carries `promoted: false`, `action: "NONE"`, `leg_adjust_pp: 0`, `max_stake_change_usd: 0`. **Dollars moved by this work: $0.**
2. **The prototype reproduces the executed CLA-144 Python build exactly.** All 7,578 player-games of 2026-27 match on 16 count fields with zero differences; shrunk features match to within 4.3e-6; the real-leg replay cells match CLA-144 leg for leg (for example points NO at ask ≥ 0.90, high band: 143 legs, 127 hits in both).
3. **The feature does not earn promotion.** On the 15-date replay (Dec 3–25, 2,776 tight-quote points legs) all five promotion criteria fail. The fresh mid stays the best probability: points NO at ask ≥ 0.90 hit 92.40% against a mean mid of 92.47% (579 legs, Brier 0.0693).
4. **One cell deserves a human look, not a rule.** Points NO legs on *star creators* (high self-created share and a last-20 points mean of 20+) hit 28 of 38 (73.7%) against a mean mid of 90.5%. The damage is at rung 35+: 11 of 19 hits. Rung 35+ is the only points NO window the BP-87 gate allows, so the gate's one open window is where this group missed most. The sample is 19 legs and the flag was defined on the same window, so this is an in-sample warning, not evidence. The prototype prints `WATCH_STAR_CREATOR_35PLUS_NO` on such legs and does nothing else.
5. **First out-of-sample day (Dec 26) adds no flagged legs at 90c+.** 83 graded points legs, all matched. NO ceilings hit 35 of 40 (87.5% vs mean ask 86.1%); protected YES floors hit 32 of 38 (84.2% vs mean ask 88.6%). Four NO legs were on star creators, all priced under 90c; three hit.
6. **The Python port was written but never executed.** The runner refused every `python3` form. The jq programs are the prototype of record; `self_creation.py` and `test_self_creation.py` mirror them and must pass against the saved jq outputs before anyone relies on them.

**Verdict:** keep both flags in shadow (`SHADOW_INSUFFICIENT_SAMPLE`). Ship the shadow feed and the leg annotator as read-only audit inputs. Change no gate, no price, no stake.

---

## 2. Scope and standing rules

- **Sport coverage.** Self-created shot share is a basketball play-by-play concept. The prototype covers the NBA only. NFL, NHL, NCAAF and MLB have no such field. NCAAB play-by-play on disk does not carry the shot-type text this method needs, so NCAAB is out until that is shown otherwise. Soccer, tennis, UFC and all other sports are excluded.
- **Protected Picks.** Every Kalshi parlay keeps Protected Picks enabled. The annotator flags any YES player prop that is not a `*PROT` ticker (`YES_PROP_WITHOUT_PROT`).
- **Dabble.** Slips are exactly 16 legs. The ticket row reports `dabble_sixteen_ok` and is false for any other count.
- **Exposure caps.** When a safer ceiling rung is capped, the switch helper lists a different player at the same or a higher rung. It never proposes a tighter rung.
- **Objective.** True leg hit probability and calibration, not quote EV. All results below are hit rate, calibration against ask and mid, Brier score and sample size.
- **Safety.** No SQLite database, `-wal` or `-shm` file was opened. No production file was edited, no daemon restarted, no bet or RFQ made, nothing committed or pushed. No file that existed before this task was modified.

---

## 3. What ran and what did not

| Item | Status |
|---|---|
| jq stages A–F on real data | **Ran.** Every number in this report comes from them. |
| Parity against the executed CLA-144 build | **Ran, passed** (section 7). |
| Fixture goldens under `tests/` | **Ran.** Produced by the jq stages; hand-derived values checked (section 8). |
| `self_creation.py` (Python port) | **Written, not executed.** `python3` is refused in this runner. |
| `test_self_creation.py` | **Written, not executed.** Asserts the port equals the jq goldens. |
| `stage_*.jq` files | Saved bodies of the programs that ran. The runner also refuses `jq -f`, so each was run by pasting its body inline; the files were not executed from disk. |
| Web sources | Not used. Web access is withheld in this runner. |

---

## 4. Data on disk

| Input | Path | Use | Size |
|---|---|---|---|
| ESPN game summaries | `data/raw/nba_v2/summary/*.json` | play-by-play and box scores | 344 games, Oct 20–Dec 25, 7,578 player-games |
| 2025-26 player-games | `CLA-144_scripts/pg144.jsonl` (season 2526 rows) | frozen prior table | 26,635 rows, 582 players |
| Scoreboards | `data/raw/nba_v2/scoreboard/2026-1[0-2]-*.json` | slate, missing-game detection | — |
| Pre-tip predictions | `data/predictions/nba_2026-12-27.json`, `nba_2026-12-26_0845.json` | slate players, injury status, points pmf | 424 and 286 players |
| Vendor grades | `CLA-093_scripts/feed_players.jsonl` | Basketball Index snapshot 2026-12-26 | context only |
| Graded points legs | `CLA-053_scripts/nba_panel.jsonl` | replay ledger | 3,753 legs, 15 dates |
| Combo ledger | `data/real_kalshi_combos.jsonl` (`leg_grades`) | Dec 26 graded legs | 909 ticket-leg rows, 83 unique points legs |
| Forward tracker | `research/forward_tracker/log.jsonl` | pre-tip ask and bid | 263 (Dec 26), 299 (Dec 27) |

**Gaps.** The summary folder lacks games from Nov 18–30 and Dec 22, 23 and 26. For the Dec 27 slate, 20 of 24 teams have a played game that is newer than their last game on disk. The feed marks those players `STALE_HISTORY`; it does not hide them.

---

## 5. Feature definitions

### 5.1 Shot classes

Each field-goal attempt is classed from ESPN `type.text`, first match wins:

| Order | Text contains | Class |
|---|---|---|
| 1 | heave, no shot | dropped |
| 2 | putback, tip | PB |
| 3 | alley oop | AO |
| 4 | cutting | CUT |
| 5 | pullup, pull-up, step back | PU |
| 6 | driving | DR |
| 7 | turnaround, fade away, fadeaway, hook | POST |
| 8 | floating | FL |
| 9 | running | RUN |
| 10 | jump shot, jump bank | SET |
| 11 | anything else | RIM |

Shot value is `pointsAttempted` when it is 2 or 3; otherwise 3 if the text says "three point" or gives a distance of 22 feet or more, else 2. A make is **assisted** when the play text contains `assists)` and the play lists two or more participants. Free throws, rebounds and plays with no shooter are ignored.

### 5.2 Self-created attempts

Makes are observed directly: an unassisted make is self-created. A miss has no assist record, so each miss is credited with the league share of unassisted makes for its class and value, `u = 1 − assisted makes / makes`, from the 2025-26 season. The table is embedded as exact counts (for example pull-up threes 7,750 makes, 3,414 assisted, `u = 0.559484`; set threes 22,549 and 22,148, `u = 0.017783`; driving twos 24,634 and 11,301, `u = 0.541244`).

Per player-game: `sca = unassisted non-putback makes + Σ u(class, value) over non-putback misses`. Putbacks are counted separately (`pba`, `pbm`) and excluded from the denominator `npa`.

### 5.3 Shrunk season-to-date features

Every feature uses only games with a slate date strictly before the slate being predicted. Slate date is `(UTC tip − 10 hours).date()`. Each rate is `(num + k × prior) / (den + k)`.

| Feature | Numerator / denominator | Pseudo-count k | Prior-season sample needed |
|---|---|---|---|
| `sca_sh` self-created share of attempts | `sca / npa` | 40 attempts | 150 attempts |
| `uas` unassisted share of makes | `(um2 + um3) / non-putback makes` | 20 makes | 60 makes |
| `sc_efg` efficiency on self-created attempts | `(um2 + 1.5·um3) / sca` | 60 | 80 |
| `scp_sh` self-created share of points | `(2·um2 + 3·um3) / pts` | 100 points | 300 points |
| `od_sh` on-the-dribble share (PU, DR, POST, FL) | `oda / fga` | 40 attempts | 150 attempts |

The prior is the player's own 2025-26 value when the sample test is met, otherwise the league value to date. Opponent context `opp_d_sc_efg` and `opp_d_sca_sh` are the same ratios allowed by the opponent, shrunk toward the league with 300 pseudo-attempts.

### 5.4 Bands, flags and rung regions

- **Cut points** are CLA-144's, fixed before 2026-12-01 and not re-fit: `sca_sh` low ≤ 0.22740, high > 0.33996; `sc_efg` low ≤ 0.47062, high > 0.50905. Bands are null below 8 games.
- **`SC_STAR_CREATOR_NO_CEILING`**: 8+ games, high `sca_sh` band, last-20 points mean ≥ 20.
- **`SC_LOW_CREATION_FLOOR`**: 8+ games, low `sca_sh` band.
- **`SC_HISTORY_STALE`**: the player's team has a played game that is not on disk and is newer than its last game on disk.
- **Rungs** 5 to 40 in steps of 5. A rung is `floor` when it is at or below the last-20 points median, `ceil` when above the last-20 mean, else `mid`. `prod_p_yes` is the production points pmf summed from the rung up.
- **Status** (first match): `PLAYER_OUT`, `NO_HISTORY`, `HISTORY_LT_8`, `STALE_HISTORY`, `OK`.

---

## 6. Prototype pipeline

| Stage | File | Input | Output |
|---|---|---|---|
| A | `stage_a_player_game.jq` | ESPN summaries | `pg234.jsonl` — one row per player-game with creation counts |
| B | `stage_b_history.jq` | prior table + player-games | `feat234.jsonl` — strictly-earlier features for every past player-game (backtests) |
| C1 | `stage_c_state.jq` | prior + player-games + cutoff | `state234_<date>.jsonl` — league, team and player state as of a slate |
| C2 | `stage_c_shadow.jq` | state + vendor + predictions + scoreboards | `shadow_nba07_<date>.jsonl` — the shadow feed |
| D | `stage_d_leg_views.jq` | shadow feed + leg list | leg views and ticket rows |
| E | `stage_e_scorecard.jq` | graded leg ledger | calibration cells, promotion criteria, verdicts |
| F | `stage_f_switch.jq` | leg views + capped players | ranked different-player ceilings |

Core logic in pseudocode:

```
for each slate date d in order:
    L  = league rates from all games before d
    for each player-game on d:
        f = shrink(player counts before d, prior = own 2025-26 or L)
        band = cut(f.sca_sh) if games >= 8 else null
        star = band == high and mean(last 20 points) >= 20
        emit features                      # nothing from date d is used
    then add date d's rows to player, league and opponent sums
```

Daily use is three commands: stage A on new summaries, stage C1 with the slate date as cutoff, stage C2 with the earliest pre-tip prediction file. Exact commands as run are in `CLA-234_scripts/README.md`.

**Vendor guard.** The Basketball Index snapshot is dated 2026-12-26. The feed exposes it only when the snapshot date is before the slate date, and always sets `usable_for_backtest: false`. The Dec 26 feed correctly shows zero usable vendor rows; the Dec 27 feed shows 397.

---

## 7. Verification against the executed CLA-144 build

| Check | Result |
|---|---|
| Stage A vs `pg144.jsonl`, 2026-27 | 7,578 of 7,578 rows matched. Zero differences on 16 fields (`fga, fgm, a3, m3, um2, um3, am2, am3, pba, pbm, npa, oda, odm, odu, min, pts`) and on slate date. `sca` max difference 5.0e-5 (the reference is rounded to 4 decimals). **Pass.** |
| Stage B vs `feat144.jsonl` | Game counts identical. `uas, scp_sh, od_sh`, attempts per game and last-20 points mean: difference 0. `sca_sh` max 4.3e-6, `sc_efg` 2.7e-6, opponent features 8.5e-7. **Pass.** |
| Leg replay vs CLA-144 §6.2 and §6.4 | Points NO at ask ≥ 0.90: high 143 legs / 127 hits, mid 150 / 137, low 286 / 271. YES: high 97 / 85, mid 27 / 25, low 11 / 10. Identical. **Pass.** |

---

## 8. Unit-test examples

Fixtures and expected outputs are under `CLA-234_scripts/tests/`. `test_self_creation.py` asserts the Python port against each.

**Stage A — synthetic 19-play game (`fixture_summary_game.json`).** Expected `sca` values equal hand sums of unit credits:

| Player | Expected `sca` | Derivation |
|---|---|---|
| Ann | 1.559484 | 1 unassisted make + 1 missed pull-up three (0.559484) |
| Bob | 0.035567 | 2 missed set threes (2 × 0.017783) |
| Cy | 0.541244 | 1 missed driving two |
| Dee | 1.541244 | 1 unassisted make + 1 missed driving two |
| Eve | 1.196795 | 1 unassisted make + 1 missed rim two (0.196795) |

The same fixture checks that a heave, a free throw, a rebound and a play with no shooter are ignored; that a player with zero minutes and a did-not-play row are dropped; and that a 26-foot "three point" shot and a 23-foot jumper without `pointsAttempted` are valued at 3.

**Stages B and C — 117 real player-games for six players (`fixture_pg.jsonl`).** Expected state: Gilgeous-Alexander `sca_sh` 0.6302, high band, star; Durant 0.3778, high, star (last-20 mean 21.5); Sengun 0.4279, high, star; Eason 0.2109, low; McCain 0.3078, mid; Steven Adams 7 games, band null, league prior. The seven-row shadow golden covers every status: `HISTORY_LT_8`, `NO_HISTORY`, `STALE_HISTORY` (3), `PLAYER_OUT`, `OK`.

**Stage D — 13 legs (`fixture_legs.jsonl`).**

| Leg | Input | Expected |
|---|---|---|
| L1 | Durant YES 15, PROT | `points_yes_floor`, no notes |
| L2 | Sengun YES, not PROT | `YES_PROP_WITHOUT_PROT` |
| L3 | Durant NO 35 | star flag + `WATCH_STAR_CREATOR_35PLUS_NO` |
| L4 | Eason NO 25 | `POINTS_NO_BELOW_35_OUTSIDE_BP87` |
| L5 | Eason YES 5, PROT, 7c wide | `SC_LOW_CREATION_FLOOR`, `quote_ok: false` |
| L6 | Gilgeous-Alexander NO 40, listed out | watch note + `PLAYER_LISTED_OUT` |
| L7 | Adams YES, not PROT, 7 games | `YES_PROP_WITHOUT_PROT` + `NO_SHADOW_FEATURES` |
| L8 | player not on slate | `matched: false`, `player_not_in_feed` |
| L9, L12 | non-points market | `market_not_covered` |
| L10 | Dabble McCain more 15.5 | rung 16, off the 5-point ladder so `prod_p_side` null |
| L11 | Dabble Durant less 24.5 | star flag |
| L13 | other book | `book_not_covered` |

Ticket rows: the three-leg Dabble slip returns `dabble_sixteen_ok: false`; Kalshi ticket T1 returns one YES leg without PROT and one star-creator NO leg.

**Stage E — 15 synthetic ledger rows.** 10 legs pass the filters; NO legs 6 of 8 hits; high band 2 of 4, low 4 of 4; star 1 of 3; criterion C2 gap −50 points, as designed.

**Stage F — fixture leg views, Durant capped, minimum rung 25, minimum probability 0.90.** One candidate: Eason NO 25, anchor 0.94, not a star creator, rank 1.

---

## 9. Shadow-output schemas

### 9.1 Player feed — `cla234.nba07.v1` (one row per slate player)

| Group | Keys |
|---|---|
| Identity | `schema_version, feature_set, mode, generated_at_utc, sport, slate_date, espn_event_id, tip_utc, team, opponent, home_away, athlete_id, player_name, player_norm, pred_key` |
| Join keys | `kalshi_game_code` (for example `26DEC27OKCHOU`), `kalshi_teams, team_kalshi, kalshi_player_tokens`; `player_norm` for Dabble |
| Availability | `injury_status, prod_projected_minutes, status` |
| `history` | `n_games, last_game_date, days_since_last_game, team_last_game_on_disk, team_recent_games_not_on_disk, team_games_not_on_disk, team_missing_dates, prior_source` |
| `features` | `sca_sh, uas, sc_efg, scp_sh, od_sh, pts_mean_20, pts_median_20, fga_pg_20, min_mean_20, v_fgm, v_npa, v_sca, lg_sca_sh, lg_sc_efg` |
| `bands` | `sca_band, sc_efg_band, cuts_version` |
| `opponent_context` | `opp_d_sc_efg, opp_d_sca_sh, opp_vendor_piso_pct_minw, opp_vendor_rimdet_minw, opp_vendor_players` |
| `vendor` | `source, snapshot_date, usable_for_slate, usable_for_backtest, overall_shot_creation, rim_shot_creation, on_ball_gravity, self_created_shot_making_eff, off_archetype, off_role, minutes` |
| `rungs[]` | `k, region, prod_p_yes, prod_p_no, bp87_points_no_window` |
| `leg_views` | `points_yes_floor {shadow_flag, prot_required: true}`, `points_no_ceiling {shadow_flag, switch_rank_key, switch_eligible}`, `dabble_points_more`, `dabble_points_less` |
| Control | `flags[], applies_to[], promoted: false, action: "NONE", leg_adjust_pp: 0, max_stake_change_usd: 0, notes` |

### 9.2 Leg view — `cla234.nba07.leg.v1` (one row per supplied leg)

`leg_id, book, ticket_id, slate_date, ask, bid, y, matched, why, athlete_id, player_name, team, market, side, k, prot, leg_class, status, n_games, sca_sh, sca_band, star_creator, low_creation, pts_mean_20, fga_pg_20, prod_p_side, mid, quote_ok, flags_applicable[], audit_notes[], switch_rank_key` plus the control keys.

- `leg_class`: `points_yes_floor | points_yes_mid | points_yes_breakout | points_no_ceiling | points_no_mid | points_no_fade`.
- `audit_notes`: `YES_PROP_WITHOUT_PROT`, `POINTS_NO_BELOW_35_OUTSIDE_BP87`, `WATCH_STAR_CREATOR_35PLUS_NO`, `PLAYER_LISTED_OUT`, `NO_SHADOW_FEATURES`.
- `quote_ok` is true only with a bid and a width under 5c.

### 9.3 Ticket row — `cla234.nba07.ticket.v1`

`ticket_id, book, n_legs, n_matched, n_flagged, dabble_sixteen_ok, kalshi_yes_without_prot, star_creator_no_legs` plus the control keys.

### 9.4 Scorecard — `cla234.nba07.scorecard.v1`

`window`, `calibration` (by ask bucket, YES and NO), `bands`, `flags` (six cells), `criteria` (C1–C5), `low_floor_rule`, `verdict_star_flag`, `verdict_low_floor_flag`. Each cell reports `n, dates, players, hits, hit, ask, mid, gap_ask_pp, gap_mid_pp, se_date_pp, z_date, z_player, brier_ask, brier_mid`.

### 9.5 Switch list — `cla234.nba07.switch.v1`

`leg_id, athlete_id, player_name, team, side, k, ask, bid, mid, prod_p_side, p_anchor, p_bucket, meets_min_p, star_creator, switch_rank_key, sca_band, pts_mean_20, status, rank, advisory_only: true` plus the control keys.

### 9.6 Who reads what

| Reader | Reads | How |
|---|---|---|
| **Parlay builder** | feed `rungs[]`, `leg_views.points_no_ceiling`, switch list | Join on `kalshi_game_code` + a `kalshi_player_tokens` entry. Display flags only. When a ceiling is capped, call stage F with the capped `athlete_id`. |
| **Dabble 16-leg builder** | feed `leg_views.dabble_points_more / less`, ticket row | Join on `slate_date` + `player_norm`. Rung = `floor(line + 0.5)`. A slip is valid only when `dabble_sixteen_ok` is true. |
| **Pre-bet audit** | leg views and ticket rows | Print `audit_notes` and `flags_applicable` per leg. `YES_PROP_WITHOUT_PROT` and `PLAYER_LISTED_OUT` are rule checks; the rest are information. |
| **Post-mortem** | leg views with `y` filled, scorecard | Feed graded leg views back into stage E; it accumulates the promotion sample. |

---

## 10. Walk-forward replay, Dec 3–25

Features use games before each slate date. Cut points were fixed before Dec 1. Legs are points legs from the graded Kalshi panel with 8+ games of history, a bid, and a width under 5c: **2,776 legs, 15 dates.**

### 10.1 Calibration, ask ≥ 0.90

| Side | Ask bucket | Legs | Hit rate | Mean ask | Mean mid | Brier (mid) |
|---|---|---|---|---|---|---|
| NO | all | 579 | 92.40% | 93.32% | 92.47% | 0.0693 |
| NO | 0.90–0.93 | 237 | 89.03% | — | 90.14% | 0.0973 |
| NO | 0.93–0.96 | 211 | 93.84% | — | 93.00% | 0.0582 |
| NO | 0.96+ | 131 | 96.18% | — | 95.81% | 0.0365 |
| YES | all | 135 | 88.89% | 91.66% | 90.86% | 0.0990 |
| YES | 0.90–0.93 | 98 | 88.78% | — | 90.09% | — |
| YES | 0.93–0.96 | 36 | 88.89% | — | 92.81% | — |

NO legs are calibrated at the mid. YES legs run about 2 points under the mid on 135 legs.

### 10.2 By self-created share band, ask ≥ 0.90

| Side | Band | Legs | Hits | Hit rate | Mean mid | Gap | z (date) | z (player) | Brier (mid) |
|---|---|---|---|---|---|---|---|---|---|
| NO | low | 286 | 271 | 94.76% | 93.09% | +1.66 | 1.93 | 1.14 | 0.0496 |
| NO | mid | 150 | 137 | 91.33% | 92.27% | −0.94 | — | — | — |
| NO | high | 143 | 127 | 88.81% | 91.41% | −2.60 | −1.32 | −0.88 | 0.0982 |
| YES | high | 97 | 85 | 87.63% | 90.77% | −3.14 | — | — | — |
| YES | mid | 27 | 25 | 92.59% | 91.35% | +1.24 | 0.26 | 0.25 | 0.0684 |
| YES | low | 11 | 10 | 90.91% | — | +0.45 | — | — | — |

The ordering low > mid > high on NO legs is in the expected direction, and no single gap clears two standard errors when clustered by player.

### 10.3 Flag cells, points NO at ask ≥ 0.90

| Cell | Legs | Hits | Hit rate | Gap to mid | z (date) | z (player) |
|---|---|---|---|---|---|---|
| Star creator | 38 | 28 | 73.68% | −16.76 | −2.87 | −2.04 |
| Not star creator | 541 | 507 | 93.72% | +1.11 | 2.13 | 1.03 |
| Star creator, rung 35+ | 19 | 11 | 57.89% | −32.47 | −3.22 | −2.40 |
| Star creator, rung below 35 | 19 | 17 | 89.47% | −1.05 | — | — |
| High band, points mean under 20 | 105 | 99 | 94.29% | +2.52 | — | — |

The star-creator cell is the whole effect, and inside it the rung 35+ legs are the whole effect. High-creation players who score under 20 a game hit *above* the mid. That is what CLA-144 found: the signal tracks scoring volume, not creation share on its own. Brier at the mid in the star cell is 0.2213.

**Reading this honestly.** The star flag was written in CLA-144 from this same window, so the cell is in-sample. It rests on 38 legs and far fewer independent player-games, since stacked rungs on one player in one game fail together. A z of −2 by player on a cell chosen after looking does not meet any promotion bar.

### 10.4 Promotion criteria on the replay

| Criterion | Requirement | Observed | Result |
|---|---|---|---|
| C1 sample | 30 dates and 400 high-band NO legs | 15 dates, 143 legs | fail |
| C2 high minus low | ≤ −3.0 points, z ≤ −2.5 by date, ≤ −2.0 by player | −4.26, z −1.95, −1.29 | fail |
| C3 slope with points mean in the regression | creation-share z ≤ −2.0 | −1.74 points per 0.12 of share, z −1.94; points mean −2.88 per 7 points, z −1.75 | fail |
| C4 under-20 scorers | gap ≤ −2.0 points | +2.52 on 105 legs | fail |
| C5 second stage | beats the recalibrated mid on ≥ 70% of test dates | 6 of 10 dates, 457 legs; Brier raw mid 0.0680, recalibrated 0.0681, with creation share 0.0672 | fail |

Both flags: `SHADOW_INSUFFICIENT_SAMPLE`. The low-creation floor flag has 11 YES legs against a requirement of 300.

---

## 11. Forward day, Dec 26 (out of sample)

Features use games before Dec 26 and the 08:45 pre-tip prediction file. Legs are the 83 unique points legs graded in the combo ledger; all 83 matched by Kalshi token. The ledger shows these legs were quoted in combos; this report does not assert any was placed. Quotes are the last pre-tip tracker ask and bid where the exact ticker was tracked; PROT legs keep the ledger ask and have no own bid.

| Group | Legs | Hits | Hit rate | Mean ask | Brier (ask) |
|---|---|---|---|---|---|
| All legs with an ask | 82 | 71 | 86.59% | 87.16% | 0.1082 |
| NO ceilings | 40 | 35 | 87.50% | 86.13% | 0.1012 |
| NO, ask ≥ 0.90 | 17 | 16 | 94.12% | 93.00% | 0.0548 |
| YES protected floors | 38 | 32 | 84.21% | 88.62% | 0.1235 |
| YES, ask ≥ 0.90 | 17 | 16 | 94.12% | 92.68% | 0.0540 |

By band: NO high 18 of 21 (85.7% vs ask 84.1%), mid 10 of 11, low 7 of 8. YES floors high 14 of 17 (82.4% vs ask 89.0%), mid 14 of 16, low 3 of 4.

Star-creator NO legs: Powell NO 30 at 0.88 (hit), Siakam NO 30 at 0.83 (hit), Flagg NO 40 at 0.87 (miss), Booker NO 40 at 0.88 (hit). All four were priced under 90c, so the flagged 90c+ cell gained zero legs. Forward scorecard: 1 date, 40 tight-quote legs, verdicts unchanged.

Rule checks on the day: all 43 YES legs were `*PROT` tickers. 38 of the 40 NO legs sat below rung 35, outside the BP-87 points window, and are noted as such.

One day cannot confirm or reject anything. It is recorded as date 1 of the 30 the criteria need.

---

## 12. Dec 27 pre-bet audit view

The annotator ran on the 299 points legs the forward tracker quoted at 06:08 PT today. All 299 matched.

- 199 NO ceilings, 1 NO fade, 97 YES floors, 2 YES mid.
- 8 NO legs sit at rung 35+. All 8 are on star creators. None is priced at 0.92 or better, so none passes BP-87 at those quotes.
- No leg is on a player listed out.
- **Switch example.** With Durant treated as capped, minimum rung 35 and minimum probability 0.90, the helper returns 8 candidates and none qualifies (best anchor 0.875). All 8 are star creators. The correct output today is "no eligible switch", and the helper says so rather than offering a tighter rung.

Feed for the slate: 424 players, 12 games. Status `OK` 45, `STALE_HISTORY` 239, `PLAYER_OUT` 72, `HISTORY_LT_8` 54, `NO_HISTORY` 14. 22 star creators, 124 low-creation players.

---

## 13. What this means for each priority

| Priority | Finding | Action |
|---|---|---|
| **Protected star floors** | High-band YES legs at 90c+ hit 87.6% vs mid 90.8% (97 legs); Dec 26 high-band floors 14 of 17. Same direction, not significant, and explained by scoring volume. | None. `*PROT` stays mandatory; the audit flags any YES prop without it. |
| **Right-tail breakouts** | Star creators beat 35+ ceilings on 8 of 19 priced-at-90c+ legs. This is the breakout tail, and it sits in the one window BP-87 opens. | Watch note only. Hand the cell to BP-87 review once C1 and C2 pass. |
| **Tail-total and spread boosters** | A player's creation share carries no game-total or spread information; CLA-144 found none. | Feed does not apply to these legs (`applies_to` lists points legs only). |
| **Dabble 16-leg accuracy** | Feed exposes more/less views keyed by normalised name. No graded Dabble points sample was tested here. | Display only. Slip count check enforced in the ticket row. |
| **Combo multiplier efficiency** | Low-band NO ceilings ran +1.66 points over the mid (z 1.14 by player). Not enough to credit. | `leg_adjust_pp` stays 0. Rank by mid. |
| **Exposure caps** | Stage F ranks other players at the same or a higher rung, non-star first, by `min(model, mid)` in 1-point buckets, then lowest creation share. | Advisory list. Never a tighter rung. |
| **Pre-bet and post-mortem** | Leg views and scorecard are ready to read. | Run daily in shadow; grade and append. |

Stake impact: **$0** today and $0 until a criterion set passes and a human approves.

---

## 14. Promotion criteria

These are CLA-144 §10.4, now computed mechanically by stage E on any graded ledger with `min_date` set to 2026-12-26 so that only unseen dates count.

**Star-creator NO-ceiling flag**

1. **C1** — at least 30 new slate dates and 400 high-band points NO legs at ask ≥ 0.90 with width under 5c.
2. **C2** — high-band minus low-band (hit − mid) ≤ −3.0 points, with z ≤ −2.5 clustered by date and ≤ −2.0 clustered by player.
3. **C3** — creation-share slope z ≤ −2.0 with the last-20 points mean in the same regression.
4. **C4** — gap ≤ −2.0 points among high-band players scoring under 20.
5. **C5** — a second-stage model on the mid plus creation share beats the recalibrated mid on Brier in at least 70% of walk-forward test dates.

| Stage E verdict | Meaning |
|---|---|
| `SHADOW_INSUFFICIENT_SAMPLE` | C1 not met. Current state. |
| `RETIRE` | C1 met, C2 fails. Delete the flag. |
| `HAND_TO_BP87_REVIEW` | C2 passes but C3 or C4 fails: the effect is scoring volume. Any change belongs in the BP-87 points window, not a creation feature. |
| `SHADOW_KEEP` | C2–C4 pass, C5 fails. |
| `ELIGIBLE_FOR_WARNING_REVIEW` | All pass. A human may then consider a pre-bet warning. Even then the first step is a warning, not a price or stake change. |

**Low-creation floor flag** — retire unless, on 30 new dates and 300 flagged YES legs, flagged legs run at least 3 points under the mid with z ≤ −2.5 by date.

---

## 15. Caveats and what was not verified

- **Python is unexecuted.** `self_creation.py` and its tests were never run. Treat them as a draft until `python3 -m unittest test_self_creation` passes.
- **Saved jq files were not run from disk.** They hold the bodies that were pasted and run; a copy error is possible though each was saved from the same text.
- **Missing games.** Nov 18–30 and Dec 22, 23, 26 are absent from the summary folder. Season-to-date features skip those games. 239 of 424 players on today's slate carry `STALE_HISTORY`.
- **Prior-season table** comes from CLA-144's executed build, not from a fresh parse of 2025-26 files.
- **One season, 15 replay dates, one forward date.** Stacked rungs on the same player-game are not independent; player-clustered z values are the ones to trust.
- **In-sample flag.** The star-creator cell was defined on the replay window.
- **Dec 26 legs** come from combo-ledger grades; placement is not asserted. PROT legs have no own bid, so YES legs are compared to the ask only.
- **Dec 27 legs** are ungraded; section 12 is an audit view, not a result.
- **Vendor data** is a single snapshot. It is context for today's slate and is barred from backtests.
- **Dabble** join logic is tested on fixtures only.

---

## 16. Files

All under `research/claude_architect/reports/CLA-234_scripts/`.

| File | Contents |
|---|---|
| `README.md` | commands as run, runner traps, file list |
| `stage_a_player_game.jq` … `stage_f_switch.jq` | the six stage programs |
| `self_creation.py`, `test_self_creation.py` | unexecuted Python port and tests |
| `pg234.jsonl`, `prior_2526.json`, `feat234.jsonl` | player-games (7,578), prior table, history features |
| `state234_2026-12-26.jsonl`, `state234_2026-12-27.jsonl` | as-of state (530 rows each) |
| `shadow_nba07_2026-12-26.jsonl`, `shadow_nba07_2026-12-27.jsonl` | shadow feeds (286 and 424 rows) |
| `legs234.jsonl`, `scorecard_replay_dec03_dec25.json` | replay ledger (3,753 legs) and scorecard |
| `legs_dec26.jsonl`, `legs_audit_2026-12-26.jsonl`, `scorecard_forward_dec26.json` | forward day |
| `legs_dec27_tracker.jsonl`, `legs_audit_2026-12-27.jsonl`, `switch_example_2026-12-27.jsonl` | today's audit view |
| `tests/` | fixtures and expected outputs for every stage |
