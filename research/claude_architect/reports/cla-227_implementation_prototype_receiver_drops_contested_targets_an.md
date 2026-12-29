# CLA-227 — Implementation Prototype: Receiver drops, contested targets and route role (catalog NFL-11)

**Author:** Claude Architect, Worker 3 · **Date:** 2026-12-27 (Sunday, week 16 of the 2026 NFL season) · **Status:** research prototype, shadow only, $0 at risk
**Implements:** the shadow specification in CLA-137 §9 (walk-forward validation of the same catalog item)
**Files:** `research/claude_architect/reports/CLA-227_scripts/` (programs, feed, backtest tables, tests, README)

Evidence labels: **[M]** measured in this session; **[R]** taken from an earlier report, not re-measured; **[A]** arithmetic or assumption.

---

## 1. Summary

**What was built.** A three-stage pipeline that turns free box-score data into stand-ins ("twins") for charted drops, contested targets and route role, as of any slate, and writes a shadow feed the parlay builder, the Dabble 16-leg builder and the pre-bet audit can read. The feed for the ten week-16 games not yet kicked off is on disk: 188 rows (178 receivers, 10 games), schema `cla227.nfl11.v1`. A second file logs 1,741 live Kalshi receiving quotes against those rows as the first week of a forward test.

**What ran.** The pipeline ran as `jq` programs. The Python port (`receiver_role_shadow.py`) and its 32 unit tests are written but **have not been executed**: this runner refused every `python3` call. The tests compare the port with rows the `jq` stages wrote, so running them is the first hand-off step.

**Does the prototype compute what the validation report validated?** Yes [M]. Stage A is byte-identical to the CLA-137 receiver table. Stage B reproduces all four catch and depth twins exactly on 9,277 of 9,277 comparable player-games; snap share differs on 7 because this build joins snaps on game + team + name, not game + name.

**Does it help win legs?** Not enough to act on. Under strict prior-season thresholds, four seasons (2023–2026) [M]:

| Use | Flag | Legs | Hit | Rated | Gap ± SE | Walk-forward shift, Brier gain ×10⁻⁴ (t) |
|---|---|---:|---:|---:|---:|---:|
| NO yardage ceiling, tightest 0.90+ rung | Deep role | 2,454 | 92.6% | 94.0% | −1.4 ± 0.6 | +1.2 (0.8) |
| NO receptions ceiling, tightest 0.90+ rung | Part-time | 703 | 91.5% | 93.5% | −2.1 ± 1.0 | +4.3 (1.8) |
| NO yardage ceiling, tightest 0.90+ rung | Low relative catch rate | 817 | 92.2% | 94.0% | −1.9 ± 0.8 | +2.9 (1.0) |
| YES floor 15+ yards, rated 0.90+ | Deep role | 499 | 92.6% | 93.7% | −1.1 ± 1.1 | −3.7 (−1.4) |
| YES star floor 15+ yards, rated 0.95+ | Deep role | 185 | 93.5% | 95.7% | −2.2 ± 1.7 | +0.1 (0.0) |

- Three NO-ceiling flags run 1.4 to 2.1 points under their rating in four of four seasons. None improves Brier score at t ≥ 2 when applied as a walk-forward probability shift. Of 46 flag × class cells, four reach 2 SE (about two expected by chance) and none reaches the 3.3 SE a 46-test family needs.
- No flag separates protected YES floors or star floors. The `*PROT` floor list in the feed is empty by design.
- As a selection rule, "skip flagged receivers, take the next best-rated player" did not raise the weekly hit rate: top-16 NO yardage ceilings hit 96.25% before and 96.16% after (difference −0.1 ± 0.5 points over 70 weeks).
- On today's quotes the tightest 0.90+ NO yardage rung has a mean NO mid of 0.921 and a mean NO ask of 0.949. That 2.8-point half-spread is larger than any flag effect. Only 11 of 76 such rungs were quoted narrower than 5 cents.

**Decision.** Ship the feed as logging only. Change no probability, gate, rung or stake. The only action that can be promoted later is an equal-rating tie-break between receivers on NO ceilings (§10), and it needs about 1,000 forward flagged legs, which arrive late in the 2027 season.

---

## 2. Scope, standing rules and what this session could run

- Sport: NFL only (one of the six core sports). Nothing here touches soccer, tennis, UFC or any other sport.
- Every Kalshi parlay keeps Protected Picks enabled and every YES player prop stays on a `*PROT` series. The consumer adapter returns `BLOCK` for a YES receiving leg on a non-`*PROT` series (`lookup_leg`, §6.3). The feed never proposes a YES leg.
- Dabble slips are exactly 16 legs (`dabble_slip_ok`). The Dabble builder currently selects NBA and NHL only (`build_dabble16_v2.py:65`, `DABBLE_SPORTS = ('nba', 'nhl')`, read today), so the NFL hook is dormant.
- When a safer ceiling rung is at its exposure cap the builder moves to a different player, never to a tighter rung (`next_player_when_capped`; `tie_break.rung_change` is the constant `"never"` on every row).
- Hit probability and calibration come first; no quote EV is computed. Stakes are in dollars; every stake change here is $0.
- Research only. No SQLite database was opened, no production file edited, no bet or RFQ sent, nothing committed.

**Runner constraints.** `python3` and DuckDB were refused; `jq` works. All quantitative work is single-line `jq` programs, saved in the scripts folder and README. Parquet and gzip sources stayed unread, as in earlier briefs.

---

## 3. Data on disk

| Source | Used for | As-of status |
|---|---|---|
| nflverse weekly player files 2020–2026 (`data/raw/nfl_week_20xx.csv`, 2026 from the Dec 26 backfill) | targets, receptions, air yards, yards after catch | complete through week 15; week 16 holds the four games of Dec 24–25 |
| Snap counts 2020–2026 (`CLA-224_scripts/sn.jsonl`) | offensive snap share | through week 16 partial |
| Week-16 roster (`CLA-223_scripts/roster_latest.jsonl`) | who is active, current team, ESPN athlete id | week 16 |
| PFF receiving summary, one capture (2026-12-26 17:25 UTC) | drops, contested targets, slot/wide/inline rate, routes | usable for games after the capture; **not** usable for any backtest |
| CLA-081 walk-forward rung probabilities with CLA-137 twins (`CLA-137_scripts/jr.jsonl`) | the backtest leg universe | each probability fitted on earlier seasons |
| Kalshi capture 2026-12-26 18:25 UTC (`data/raw/weekend_football/20261226T1820`) | 2,210 `KXNFLREC` / `KXNFLRECYDS` quotes | 24 to 55 hours before the ten kickoffs |
| Placed legs (`CLA-133_scripts/real_legs.jsonl`) | 137 placed Kalshi receiving legs, Dec 14–25 | graded |

Not on disk or not readable here: FTN charting, Next Gen Stats separation and cushion (gzip), a second PFF capture, `*PROT` receiving quotes in the capture.

---

## 4. Feature definitions (exact)

**Window.** A receiver's last 8 regular-season games with at least one target, with week code (season × 100 + week) strictly below the slate's, from the current or previous season. Usable when it holds ≥ 4 games and ≥ 15 targets.

**Expected rates.** Frozen on seasons 2020–2021. For each position and seven bins of a game's depth of target (air yards ÷ targets; edges 2, 5, 8, 11, 14, 18 yards): catch rate shrunk toward the position mean with 20 pseudo-targets, and yards after catch per reception shrunk with 10 pseudo-receptions. WR expected catch rate by bin: 0.816, 0.747, 0.702, 0.654, 0.613, 0.563, 0.479 [M, equal to CLA-137].

| Twin | Formula over the window | Stands in for |
|---|---|---|
| `croe8` | (Σ receptions − Σ targets × expected catch rate) ÷ (Σ targets + 30) | drops + contested losses + uncatchable balls |
| `qcroe8` | the same for team-mates (WR, TE, RB) in the same games | passer and scheme |
| `crel8` | `croe8` − `qcroe8` | the receiver's own share: drops and contested losses |
| `yacoe8` | (Σ YAC − Σ receptions × expected YAC) ÷ (Σ receptions + 15) | open against contested catches |
| `adot8` | Σ air yards ÷ Σ targets | depth role: slot / underneath against perimeter / deep |
| `ctw8` | z(`adot8`) − 0.5·z(`yacoe8`) − 0.5·z(`croe8`), constants from 2022 rows | contested-target profile |
| `snsh8` | mean offensive snap share over window games with a snap row (≥ 3) | route participation: full-time against part-time |
| `snmin4` | minimum snap share over the last 4 such games | role stability |
| `team_croe8` | (Σ WR+TE receptions − Σ expected) ÷ Σ targets over the team's last 8 games (≥ 4) | team catch efficiency, for the game row |

**Flags.** Cuts are percentiles of the leg universe in seasons before the one being scored, re-fitted each season [M]:

| Fitted on → used in | WR deep `adot8` ≥ | WR shallow < | WR part-time `snsh8` < | WR low `crel8` < | TE deep ≥ | TE part-time < | TE low `crel8` < |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2022 → 2023 | 11.72 | 9.27 | 0.485 | −0.065 | 7.59 | 0.481 | −0.054 |
| 2022–23 → 2024 | 11.94 | 9.38 | 0.493 | −0.066 | 7.52 | 0.481 | −0.050 |
| 2022–24 → 2025 | 12.07 | 9.45 | 0.499 | −0.069 | 7.50 | 0.474 | −0.048 |
| 2022–25 → 2026 | 12.03 | 9.44 | 0.502 | −0.070 | 7.42 | 0.474 | −0.048 |
| 2022–26 → 2027 | 12.14 | 9.51 | 0.499 | −0.071 | 7.38 | 0.476 | −0.049 |

The cuts move by at most 0.4 yards and 0.02 of snap share across five fits. The 2026 row equals the table in CLA-137 §8.

**Game flag.** `SF21_LOW_CATCH_EFF` when the mean of the two teams' `team_croe8` is below −0.014 (the CLA-137 cut).

**Charted block.** The PFF capture's drops, drop rate, contested targets, contested catch rate, contested share (contested targets ÷ targets), slot / wide / inline rate, routes and routes per game are attached only when the capture time is before kickoff, tagged `display_only_single_snapshot`. PFF `route_rate` is not carried: CLA-137 found it means routes per pass snap on the field, not route participation [R].

---

## 5. Prototype

### 5.1 Stages

| Stage | Program | Input → output | Executed |
|---|---|---|---|
| A parse | `stage_a_parse.jq` | weekly CSVs → `stage_a_rp.jsonl` (35,593 receiver rows) | yes |
| B as-of twins | `stage_b_asof.jq` | A + snaps → `stage_b_asof.jsonl` (curves; 15,516 history rows; 343 slate rows; 32 team rows) | yes |
| thresholds | README program | leg universe → `thresholds_wf.jsonl` | yes |
| C shadow rows | `stage_c_shadow.jq` | B + thresholds + roster + games + PFF → `shadow_nfl11_2026w16.jsonl` | yes |
| Python port | `receiver_role_shadow.py` | the same three stages plus adapters and the miss classifier | **no** |
| Tests | `test_receiver_role_shadow.py` | 32 tests in 7 classes | **no** |

### 5.2 Pseudocode

```
curves = fit on 2020-2021 once, then frozen (curves_frozen.json)
for each active WR/TE on a team with a game on the slate (week code SW):
    H = last 8 targeted games with week code < SW, season >= slate season - 1
    if len(H) < 4 or sum(targets) < 15: status = THIN_WINDOW (or NO_HISTORY); no twins, no flags
    ex_g = targets_g * ECR[pos][bin(air_yards_g / targets_g)];  ey_g = receptions_g * EYAC[pos][bin]
    croe8  = (sum rec - sum ex) / (sum tgt + 30)
    qcroe8 = same for team-mates in the same games;  crel8 = croe8 - qcroe8
    yacoe8 = (sum yac - sum ey) / (sum rec + 15);    adot8 = sum air / sum tgt
    snsh8  = mean snap share over H (>= 3 snap rows, joined on game + team + name key)
    deep = adot8 >= P67[pos]; shallow = adot8 < P33[pos]
    part = snsh8 < P10[pos] (unknown when snsh8 is missing); lowrel = crel8 < P10[pos]
    notes["NO|rec_yards|ge0.90"]   = [deep, part, lowrel]      # display only
    notes["NO|receptions|ge0.90"]  = [part]
    notes["YES|floor|ge0.90"]      = []                        # nothing validated
    assert max(week code in H) < SW                            # asof_ok
for each game: two_team = mean(team_croe8 home, away); flag if < -0.014
every row: promoted = false, action = "NONE", leg_adjust_pp = 0, max_stake_change_usd = 0
```

### 5.3 Verification [M]

| Check | Result |
|---|---|
| Stage A against `CLA-137_scripts/rp.jsonl` | byte-identical (35,593 rows) |
| Expected-rate curves against CLA-137 | equal |
| Twins against CLA-137 `jr.jsonl`, receiving-yards rows | 9,332 of 9,366 matched (34 are games with no target); 9,277 usable in both; largest difference in `croe`, `qcroe`, `yacoe`, `adot` = 0 |
| Snap share | equal on 9,270; 1 different, 6 present on one side only |
| Final stage B program re-run on full data | byte-identical to the first run |
| Stage B on the test fixture with frozen curves | equals full-data rows for 17 players and 2 teams |
| Stage C on the test fixture | byte-identical to the 19 expected rows |
| As-of check on the feed | 0 of 188 rows fail |
| Money fields on the feed | 0 of 188 rows carry a change |

---

## 6. Shadow output

### 6.1 Schema `cla227.nfl11.v1` (JSONL)

Fields common to both row types:

| Field | Type | Meaning |
|---|---|---|
| `schema_version`, `feature_set`, `mode` | string | `cla227.nfl11.v1`, `nfl11_receiver_drops_contested_route_role`, always `shadow` |
| `row_type` | string | `player` or `game` |
| `generated_at_utc` | timestamp | when the row was written |
| `sport`, `season`, `week`, `game_id` | – | `NFL`; nflverse game id |
| `gameday`, `gametime_et`, `kickoff_utc` | – | schedule |
| `espn_event_id` | string | joins the pre-bet audit context and the Dabble builder |
| `kalshi_teams` | string | away + home codes as in Kalshi tickers (`JAC`, `LAR` forms) |
| `asof_through_week_code`, `asof_ok` | int, bool | latest feature game; `asof_ok` must not be false |
| `flags` | list | see below |
| `applies_to` | list | leg families the row may be shown beside |
| `promoted`, `action`, `leg_adjust_pp`, `max_stake_change_usd` | – | always `false`, `"NONE"`, `0`, `0` |
| `result` | null | filled at grading (§6.4) |

Player rows add:

| Field | Meaning |
|---|---|
| `team`, `opponent`, `home_away` | roster team this week |
| `player_id` (GSIS), `player_name`, `player_key`, `espn_athlete_id`, `position`, `roster_status` | keys; `player_key` is letters only with the suffix dropped |
| `status` | `OK`, `OK_TEAM_CHANGED`, `THIN_WINDOW`, `NO_HISTORY` |
| `tier` | `box_twin` or `box_twin+charted_display` |
| `max_feature_game_id`, `window_games`, `window_targets`, `window_receptions` | window coverage |
| `features` | `croe8`, `qcroe8`, `crel8`, `yacoe8`, `adot8`, `cr8`, `ctw8`, `snsh8`, `snmin4`, `snap_games`; null unless the window is usable |
| `role` | `depth_role` ∈ deep / mid / shallow; `snap_role` ∈ full_time / part_time / unknown |
| `charted` | the vendor block of §4 with `snapshot_date`, `captured_at_utc`, `before_kickoff`, `use` |
| `flags` | `DEEP_ROLE`, `SHALLOW_ROLE`, `PART_TIME`, `LOW_REL_CATCH`, `HIGH_YAC_PROFILE`, `SNAP_SHARE_MISSING` |
| `notes_by_leg` | `"NO|rec_yards|ge0.90"`: subset of `CEIL_DEEP_ROLE`, `CEIL_PART_TIME`, `CEIL_LOW_REL_CATCH`; `"NO|receptions|ge0.90"`: `CEIL_PART_TIME` or empty; `"YES|floor|ge0.90"`: always empty |
| `tie_break` | `no_yds_ceiling_order` (count of ceiling notes, lower preferred), `prefer_other_player`, `rung_change: "never"` |
| `thresholds` | the cuts used, their fit seasons and row count |

Game rows add `home_team`, `away_team`, and `features` = `team_croe8_home`, `team_croe8_away`, `two_team_croe8`, window game counts and the cut; flag `SF21_LOW_CATCH_EFF`.

### 6.2 Forward log `cla227.nfl11.fwd.v1`

One row per quoted leg: `ticker`, `series`, `market`, `threshold`, `kalshi_teams`, `quote_name`, `matched`, `game_id`, `kickoff_utc`, `player_id`, `position`, `feed_status`, `yes_bid`, `yes_ask`, `no_bid`, `no_ask`, `mid_no`, `width`, `quote_fetched_at`, `flags`, `depth_role`, `snap_role`, `notes`, `tightest_no_rung_090`, `side_logged`, `promoted: false`, `stake_usd: 0`, `result: null`.

### 6.3 How each consumer reads it

| Consumer | Join | What it may do | Checked today |
|---|---|---|---|
| Parlay builder / Bet Placer | `(kalshi_teams, team + first initial + surname)` against the ticker's game and player segments (`index_for_parlay_builder`, `lookup_leg`) | log `notes`, `feed_status`, `tie_break`; nothing else | the player code equals the ticker segment for 79 of 79 quoted WR/TE [M] |
| Pre-bet audit | `"nfl:<espn_event_id>"`, the key form `load_context` uses (`prebet_audit.py:736`, read today) (`audit_context`) | show role, flags and the charted block; statuses `PASS` / `FLAG` / `UNVERIFIED`; `BLOCK` only for a YES leg off `*PROT`, which is the standing rule, not a feature | key form read in the source; not run against the audit |
| Dabble 16-leg builder | `(event_id, norm(name))`, the builder's own roster key (`index_for_dabble`, `dabble_norm`) | dormant: the builder selects NBA and NHL only | `norm` copied from `build_dabble16_v2.py:126` |
| Post-mortem | `player_id` + `game_id` | stamp `miss_class` | §7.6 |

A reader must call `validate_row` (or apply the same six checks) and drop any row that fails.

### 6.4 Grading fields

At settlement the grader fills `result` = `{targets, receptions, rec_yards, expected_catches, miss_class}`. `miss_class` for a missed floor: `zero_targets` (no target), `low_targets` (1–2), `volume_short` (3+ targets but under 60% of the window average), `catch_shortfall` (normal volume, caught at least one fewer than depth-expected), `caught_but_short` (otherwise).

---

## 7. Walk-forward backtest

**Design.** Leg universe: CLA-081 model probabilities for WR/TE receiving yards and receptions, each fitted on earlier seasons [R]. Test seasons 2023–2026 (70 season-weeks). Twins use only games before the game predicted. Flag cuts for season S use seasons before S. No market price exists for these seasons, so "rated" means the model's probability, not an ask. Standard errors are clustered by season-week unless stated.

Leg classes: tightest NO rung = the lowest rung whose NO rating is 0.90 or more, one per player-game; YES floor = 15+ yards or 2+ receptions rated 0.90+; star floor = the same rated 0.95+.

### 7.1 Baseline calibration [M]

| Class | Legs | Hit | Rated | Brier | Brier of a constant |
|---|---:|---:|---:|---:|---:|
| NO yards, tightest rung | 6,834 | 93.7% | 94.0% | 0.0589 | 0.0592 |
| NO receptions, tightest rung | 6,948 | 93.7% | 93.9% | 0.0585 | 0.0589 |
| NO 75+ yards | 2,747 | 94.0% | 94.2% | – | – |
| NO 100+ yards | 4,985 | 96.5% | 96.6% | – | – |
| YES floor 15+ yards | 1,626 | 94.0% | 94.2% | 0.0567 | 0.0566 |
| YES floor 2+ receptions | 1,665 | 93.9% | 94.0% | 0.0564 | 0.0570 |
| YES star floor 15+ yards | 804 | 94.8% | 95.8% | – | – |
| YES star floor 2+ receptions | 798 | 96.5% | 97.0% | – | – |

NO yards, tightest rung, by rating band and season:

| Band | Legs | Hit | Rated | | Season | Legs | Hit | Rated | Brier |
|---|---:|---:|---:|---|---|---:|---:|---:|---:|
| 0.90–0.92 | 1,316 | 90.4% | 91.0% | | 2023 | 1,819 | 93.1% | 94.2% | 0.0640 |
| 0.92–0.94 | 1,875 | 92.9% | 93.0% | | 2024 | 1,773 | 93.5% | 93.9% | 0.0606 |
| 0.94–0.96 | 2,418 | 94.7% | 95.0% | | 2025 | 1,733 | 94.3% | 93.9% | 0.0536 |
| 0.96+ | 1,225 | 96.2% | 96.6% | | 2026 | 1,509 | 93.9% | 93.9% | 0.0571 |

The baseline is calibrated to within 0.6 points in every band. Inside the 0.90+ region the model barely beats a constant (0.0589 against 0.0592), so there is little ranking information left for a flag to add to, and what a flag can add is a small level shift.

The star floor at 15+ yards under-hits its rating by 1.0 point (94.8% against 95.8%, 804 legs). That is a baseline issue, unrelated to this topic; it supports the CLA-210 finding that `*PROT` YES legs need a higher bar [R].

### 7.2 Flags against the rating [M]

Gap = flagged hit rate minus mean rating. "Same-rating gap" = flagged minus unflagged hit rate inside season × rating band (binomial SE).

| Flag | Class | Legs | Hit | Rated | Gap ± SE | Unflagged hit / rated | Same-rating gap ± SE | By season 2023 / 24 / 25 / 26 |
|---|---|---:|---:|---:|---:|---|---:|---|
| Deep | NO yards tightest | 2,454 | 92.6% | 94.0% | −1.4 ± 0.6 | 94.3 / 93.9 | −1.7 ± 0.6 | 92.6 / 93.8 / 92.9 / 91.0 |
| Deep | NO 75+ yards | 902 | 93.0% | 94.2% | −1.2 ± 0.8 | 94.4 / 94.2 | −1.4 ± 1.0 | 95.4 / 92.8 / 90.9 / 92.5 |
| Deep | NO 100+ yards | 1,778 | 95.5% | 96.4% | −0.9 ± 0.5 | 97.1 / 96.7 | −1.2 ± 0.6 | 95.3 / 95.3 / 95.3 / 96.2 |
| Deep | NO receptions tightest | 2,545 | 93.5% | 94.0% | −0.5 ± 0.6 | 93.8 / 93.9 | −0.2 ± 0.6 | 93.4 / 94.0 / 93.5 / 93.1 |
| Shallow | NO yards tightest | 2,224 | 94.5% | 94.0% | +0.4 ± 0.5 | 93.3 / 93.9 | +1.1 ± 0.6 | 92.7 / 93.1 / 95.5 / 97.0 |
| Shallow | NO 75+ yards | 1,017 | 95.7% | 94.4% | +1.3 ± 0.6 | 92.9 / 94.1 | +2.6 ± 0.9 | 94.7 / 96.2 / 95.7 / 96.3 |
| Part-time | NO receptions tightest | 703 | 91.5% | 93.5% | −2.1 ± 1.0 | 94.0 / 94.0 | −2.3 ± 1.1 | 92.5 / 91.6 / 90.8 / 91.0 |
| Part-time | NO yards tightest | 703 | 92.0% | 94.2% | −2.1 ± 1.1 | 93.9 / 93.9 | −2.2 ± 1.1 | 92.0 / 92.2 / 90.8 / 93.2 |
| Low rel. catch | NO yards tightest | 817 | 92.2% | 94.0% | −1.9 ± 0.8 | 93.9 / 94.0 | −1.8 ± 1.0 | 92.1 / 92.1 / 92.7 / 91.7 |
| Low rel. catch | NO receptions tightest | 821 | 93.8% | 94.0% | −0.2 ± 0.7 | 93.7 / 93.9 | +0.1 ± 0.9 | 93.2 / 93.4 / 94.7 / 93.8 |
| High YAC | NO 75+ yards | 716 | 92.6% | 94.0% | −1.4 ± 0.8 | 94.4 / 94.3 | −1.5 ± 1.1 | 91.0 / 92.9 / 92.8 / 93.3 |
| Deep | YES floor 15+ yards | 499 | 92.6% | 93.7% | −1.1 ± 1.1 | 94.6 / 94.4 | −1.7 ± 1.4 | 95.4 / 91.6 / 87.6 / 94.3 |
| Deep | YES floor 2+ receptions | 314 | 93.0% | 93.0% | −0.1 ± 1.5 | 94.2 / 94.2 | +0.2 ± 1.7 | 95.2 / 94.9 / 86.8 / 94.0 |
| Shallow | YES floor 15+ yards | 485 | 95.1% | 94.4% | +0.7 ± 0.9 | 93.5 / 94.1 | +1.4 ± 1.2 | 96.7 / 96.9 / 92.6 / 92.4 |
| Low rel. catch | YES floor 15+ yards | 81 | 93.8% | 93.3% | +0.6 ± 2.7 | 94.0 / 94.2 | +0.4 ± 2.4 | 8 to 29 legs a season |
| Deep | YES star 15+ yards | 185 | 93.5% | 95.7% | −2.2 ± 1.7 | 95.2 / 95.8 | −0.8 ± 2.1 | 92.3 / 97.3 / 88.9 / 95.0 |
| Deep | YES star 2+ receptions | 101 | 94.1% | 96.9% | −2.9 ± 2.3 | 96.8 / 97.1 | −2.3 ± 2.4 | 15 to 35 legs a season |

Part-time receivers never rate 0.90+ on a YES floor (0 legs in all four floor classes).

Reading:

- **The three NO-ceiling leads from CLA-137 survive strict prior-season cuts.** Deep role: 2,454 legs at 92.6% against 94.0% here, 2,466 at 92.5% against 94.0% there. The effect is on yardage, not receptions.
- **Right-tail mirror.** The same cells read from the YES side: a deep-role receiver reaches 100+ yards 4.5% of the time against a 3.6% rating, and 75+ yards 7.0% against 5.8%. That is a 20–25% relative lift on a small base (2.0 SE at 100+, 1.5 SE at 75+). It is not a breakout selector.
- **Protected floors: nothing.** No flag moves a 0.90+ or 0.95+ YES floor by 2 SE, and the deep-role gap at 15+ yards swings from +2.0 to −6.4 points by season (2023: 95.4% against 93.4%; 2025: 87.6% against 94.0%).
- **Multiplicity.** 46 non-empty cells were scored. Four have |gap| ≥ 2 SE: deep role, low relative catch and part-time on the tightest NO rungs (−2.5, −2.4, −2.2) and shallow role on NO 75+ yards (+2.0). About two are expected by chance. A fifth cell is 22 legs that all hit, where the clustered SE is meaningless. None reaches 3.3 SE.

### 7.3 Flags as a probability shift [M]

For test seasons 2024–2026, the flagged cell's gap over earlier test seasons, shrunk by 100 pseudo-legs, is added to the rating.

| Flag | Class | Legs (2024–2026) | Brier gain ×10⁻⁴ | t |
|---|---|---:|---:|---:|
| Deep | NO yards tightest | 1,795 | +1.16 | 0.84 |
| Deep | NO 75+ yards | 664 | +0.48 | 0.41 |
| Deep | NO 100+ yards | 1,312 | +0.47 | 0.39 |
| Shallow | NO 75+ yards | 753 | +1.31 | 1.77 |
| Shallow | NO yards tightest | 1,652 | −2.07 | −1.67 |
| Part-time | NO receptions tightest | 529 | +4.30 | 1.77 |
| Part-time | NO yards tightest | 529 | +3.06 | 0.59 |
| Low rel. catch | NO yards tightest | 627 | +2.90 | 0.98 |
| High YAC | NO yards tightest | 1,641 | −4.26 | −2.35 |
| Deep | YES floor 15+ yards | 347 | −3.74 | −1.42 |
| Deep | YES floor 2+ receptions | 210 | −5.19 | −1.14 |

Across all 46 cells no shift reaches t = 2 in the helpful direction (best 1.77, twice; the one exception is the 20-leg all-hit cell), and seven shifts make Brier worse at t ≤ −2. A 1.4-point correction on a 94% leg is worth about 1.3 × 10⁻⁴ of Brier score, which this sample cannot resolve. **No probability change is justified.**

### 7.4 Flags as a selection rule [M]

Each season-week: the N highest-rated legs of a class, against the N highest-rated legs that pass the rule. This is the standing rule "switch to a different player" applied to flagged receivers. No fitting is involved.

| Class | N | Rule | Baseline hit (rated) | Rule hit (rated) | Legs swapped | Weekly difference ± SE |
|---|---:|---|---|---|---:|---:|
| NO yards tightest | 8 | skip deep or part-time | 95.18% (96.80) | 96.43% (96.58) | 237 of 560 | +1.25 ± 0.77 |
| NO yards tightest | 16 | skip deep or part-time | 96.25% (96.53) | 96.16% (96.14) | 473 of 1,120 | −0.09 ± 0.50 |
| NO yards tightest | 16 | skip deep | 96.25% (96.53) | 96.16% (96.27) | 375 | −0.09 ± 0.48 |
| NO receptions tightest | 16 | skip part-time | 96.70% (96.92) | 97.05% (96.89) | 57 | +0.36 ± 0.22 |
| NO yards tightest | 16 | shallow only | 96.25% (96.53) | 95.50% (95.60) | 715 | −0.71 ± 0.58 |
| NO 75+ yards | 16 | skip deep | 95.25% (96.35) | 95.25% (95.58) | 349 | −0.01 ± 0.44 |
| NO 75+ yards | 16 | shallow only | 95.25% (96.35) | 95.61% (94.62) | 653 | +0.26 ± 0.73 |

Skipping a flagged receiver means taking a lower-rated one. The rating given up (0.2 to 0.4 points for the skip rules, 0.9 to 1.7 for the shallow-only rules) roughly equals what the flag is worth, so the hit rate does not move. The two positive rows are t = 1.6. **A blanket skip rule is rejected.** What remains testable is a tie-break between receivers at the same rating, which is what the same-rating gap in §7.2 measures and what gate G1 tests forward.

### 7.5 Real placed legs [M]

97 of the 137 placed receiving legs join a twin row (the other 40 carry no player name in that extract).

| Group | Legs | Hit | Player-games | Mean ask |
|---|---:|---:|---:|---:|
| NO yards, deep role | 8 | 8 | 5 | 0.859 |
| NO yards, not deep | 20 | 19 | 11 | 0.890 |
| NO, part-time | 5 | 5 | 2 | 0.830 |
| NO, full-time | 46 | 43 | 16 | 0.884 |
| YES on a `*PROT` series | 27 | 21 | 14 | 0.853 (16 with an ask) |
| YES on a non-`*PROT` series | 19 | 17 | 13 | 0.786 (16 with an ask) |

Nothing here can be tested: the flagged groups hold 5 and 2 player-games. The 19 YES legs on a non-`*PROT` series conflict with the standing rule; earlier reports found the same legs and did not establish why [R: CLA-137, CLA-219]. That belongs to the placement audit.

### 7.6 Post-mortem classifier [M]

`miss_class` applied to every missed 0.90+ floor, 2023–2026:

| Class | 15+ yards (98 misses of 1,626) | 2+ receptions (101 misses of 1,665) |
|---|---:|---:|
| `zero_targets` | 2 | 1 |
| `low_targets` | 23 | 31 |
| `volume_short` | 37 | 47 |
| `catch_shortfall` | 32 | 22 |
| `caught_but_short` | 4 | 0 |

These equal the CLA-137 table. Catch-related misses are 37% and 22% of the total; by season the 15+ yard share was 10 of 24, 5 of 23, 14 of 31 and 7 of 20. A catch shortfall of one or more also occurred in 16.6% and 15.5% of floors that hit, so it is common and usually survivable. Floors die from lost volume about two times in three, which this topic does not predict.

---

## 8. Today's slate (week 16, ten games from 18:00 UTC Dec 27)

**Feed [M].** 178 active WR/TE: 118 with a usable window, 43 thin, 17 with no 2026 history. Flags among the 118: deep 45, shallow 44, part-time 27, low relative catch 22, high YAC 47. Four of ten games carry the game flag (ARI–NO, JAX–DAL, LAC–MIA, TB–ATL). The vendor block is attached to 161 rows. Part-time is 23% of usable roster rows, more than the 10% the cut implies, because rosters hold more rotational players than the leg universe does.

**Quotes [M].** 1,741 active receiving quotes on these games; 1,418 join a feed row and the rest are 23 running backs, which the feed does not cover.

| Tightest rung with NO mid ≥ 0.90 | Players | Mean NO mid | Mean NO ask | Mean rung | Quoted under 5c wide |
|---|---:|---:|---:|---:|---:|
| Yards, all usable | 76 | 0.921 | 0.949 | 84.9 | 11 |
| Yards, deep role | 30 | 0.919 | 0.946 | 87.0 | 6 |
| Yards, mid | 22 | 0.922 | 0.951 | 90.0 | 1 |
| Yards, shallow | 24 | 0.923 | 0.952 | 77.5 | 4 |
| Yards, part-time | 13 | 0.923 | 0.951 | 63.1 | 1 |
| Receptions, part-time | 13 | 0.931 | 0.958 | 5.1 | 2 |
| Receptions, full-time | 64 | 0.929 | 0.959 | 7.2 | 2 |

- Paying the ask on these rungs costs about 2.8 points over the mid, twice the deep-role effect. Execution matters more than the flag.
- Only 11 of 76 yardage rungs meet the under-5-cent filter that CLA-125 requires for a hit-rate comparison [R]. The forward log must be re-quoted near kickoff.
- The capture holds no `*PROT` receiving series. Ten YES rungs have a mid of 0.90+ on the plain series; none may be bought there.

`forward_seed_2026w16.jsonl` holds all 1,741 rows with `result: null`. These are the first forward observations for gates G1 and G3.

---

## 9. Verdict by use

| Use | Verdict | Basis |
|---|---|---|
| Protected star floors (`*PROT` YES, 0.95+) | **No change.** No note is emitted | largest gap −2.9 ± 2.3 on 101 legs (§7.2) |
| 90%+ YES floors | **No change** | no cell at 2 SE; shifts hurt Brier (§7.2, §7.3) |
| Right-tail breakouts | **No change** | deep role lifts 100+ yards from 3.6% to 4.5%; not a selector (§7.2) |
| NO ceilings | **Log three notes; no veto, no haircut** | −1.4 to −2.1 points in 4 of 4 seasons; shift t ≤ 1.8; skip rule null (§7.2–7.4) |
| Independent tail-total / spread boosters | **Log the game flag only** | CLA-137: favourite ceiling 318 of 328 against 94.1% expected, about 2.2 SE at one leg per game [R]; not re-tested here |
| Dabble 16-leg accuracy | **No change; hook dormant** | builder excludes NFL; 16 legs at 0.94 win 37.2%, with two deep-role ceilings at 0.926 they win 36.1% [A], so the most this topic could be worth is about 1 point per slip |
| Combo multiplier efficiency | **No change** | no probability moves; the quote spread on these rungs (2.8 points) outweighs the flag |
| Pre-bet audit | **Adopt as display** | role, flags, charted block, `*PROT` assertion (§6.3) |
| Post-mortem | **Adopt** | `miss_class` reproduces the validation table (§7.6) |
| Charted drops / contested targets from the vendor | **Display only** | one capture; CLA-137's leak canary exceeded the vendor effect [R] |

---

## 10. Promotion criteria

**Engineering gates (before any forward leg counts).**

| Gate | Requirement |
|---|---|
| E1 | `python3 -m unittest test_receiver_role_shadow` passes 32 of 32 on a machine that runs Python |
| E2 | Python output equals the `jq` feed on one full slate (188 of 188 rows for week 16 after dropping `generated_at_utc`) |
| E3 | Snap join moved from name key to a GSIS–PFR id crosswalk; twins unchanged on ≥ 99.5% of player-games |
| E4 | `asof_ok` false on 0 rows for three consecutive slates; any failure stops the feed |
| E5 | Forward rows logged before kickoff with a quote under 5 cents wide, re-quoted within 3 hours of kickoff |

**Evidence gates (forward legs only, one leg per player-game, clustered by week).** G1–G6 are CLA-137's; this report adds the measured pass rates and one tightening.

| Gate | Promotes | Requirement | Kill rule |
|---|---|---|---|
| G1 deep-role tie-break | Among NO yardage ceilings within one rating point, list shallow or mid before deep. Selection order only; no rung or stake change | ≥ 1,000 flagged forward legs; same-rating gap ≤ −1.0 point; negative in both halves; flagged legs do not out-hit their ask; **added:** one-sided z ≤ −1.645 | gap above −0.3 after 1,000 legs |
| G2 deep-role haircut | A probability shift | G1 passed and paired Brier gain at t ≥ 2 (about 6,700 flagged legs [R]) | – |
| G3 part-time tie-break | Avoid the tightest NO rung on bottom-tenth snap-share receivers; move to another player | ≥ 400 flagged forward legs; gap ≤ −1.5 points; negative in both halves | gap above −0.5 after 400 |
| G4 `yacoe8` mid-band | A 3+ to 5+ receptions feature | as CLA-137 §10 | as CLA-137 |
| G5 game flag | Preference for favourite-ceiling alternate spreads | ≥ 150 flagged games with a real ask; ≥ 2 points over the ask-implied rate; survives a closing-total control | flagged at or below unflagged after 150 |
| G6 charted fields | Any use of drops, contested targets, slot rate | ≥ 8 weekly captures, week-over-week differences only, beats `croe8` / `adot8` at t ≥ 2 on ≥ 1,000 legs, leak canary reported | keep the twins |

How strong G1 and G3 are [A, normal approximation on the §7.2 rates]:

| Gate as written | Pass chance if the backtest effect is real | Pass chance if the true effect is zero |
|---|---:|---:|
| G1 (gap ≤ −1.0 at 1,000 legs), before the both-halves condition | 75% | 15% |
| G1 with z ≤ −1.645 added | about 52% | 5% |
| G3 (gap ≤ −1.5 at 400 legs), before the both-halves condition | 70% | 12% |

A 12–15% false-pass rate is acceptable only because the promoted action is a tie-break between equally rated legs at $0 stake change, which costs nothing if the effect is zero. It is not acceptable for a probability change, which stays behind G2.

**Calendar [A].** Today's slate has 30 deep-role and 13 part-time receivers with a quoted 0.90+ NO rung across ten games, about 48 and 21 per full week. G1 needs about 21 weeks of slates and G3 (two markets) about 10 to 19, so neither can finish before late in the 2027 season.

---

## 11. Unit tests (written, not executed)

| Class | Tests | What it pins |
|---|---:|---|
| `PureHelpers` | 5 | depth-bin edges, name key, Dabble name form, half-away-from-zero rounding, frozen curve values |
| `StageBParity` | 5 | Python twins equal the `jq` rows for 17 players and 2 teams; a future-dated game does not move a twin; thin windows carry no twins |
| `StageCParity` | 4 | 19 shadow rows equal the `jq` rows, in order; known flags for five named players; every row shadow-only |
| `FullFeedInvariants` | 4 | 188 / 178 / 10 / 118 counts; `validate_row` clean; no YES-floor note; vendor block predates kickoff |
| `FlagsAndThresholds` | 5 | ≥ and < boundaries; missing snap share is "unknown"; 2026 cuts; thresholds ignore the season being scored |
| `MissClass` | 2 | ten fixture cases equal the `jq` output, plus boundary cases |
| `ConsumerAdapters` | 7 | ticker parsing, YES-must-be-`*PROT`, NO leg reads notes and never acts, unknown player is `UNVERIFIED`, audit key form, Dabble index and 16-leg check, capped rung moves to another player |
| Total | 32 | |

Fixtures are a real slice (TB at ATL): 1,014 receiver rows, 396 snap rows, 28 roster rows, 17 vendor rows. The `jq` stages were run on that slice and reproduced the full-data rows exactly, so a Python failure points at the port.

---

## 12. Limitations

1. **The Python has never run.** Expect small faults (key names, None handling) on first execution; the parity tests exist to find them.
2. **Twins, not charts.** The catch twin shares under a tenth of its variance with the vendor drop rate [R: CLA-137]. Drops and contested targets as charted remain untested, and with one capture they cannot be tested.
3. **No market price in the backtest.** Gaps are against a box model. Earlier work found the Kalshi ask usually out-predicts box models [R: CLA-102, CLA-109], so the NO-ceiling gaps may already be priced. The forward log is the only way to find out.
4. **Search breadth.** The three NO-ceiling notes were found in CLA-137's scan of several hundred cells; this report re-measures them with stricter cuts on the same seasons. That is a robustness check, not an independent replication.
5. **Game-level depth bins** treat a receiver with screens and deep shots as intermediate depth.
6. **Snap join on a name key** misses about 5–6% of high-snap games [R: CLA-118].
7. **Quote timing.** The capture is a day or more before kickoff and mostly wide.
8. **Hardcoded slate literals** in stages B and C (`202616`, 2026, the capture time). The Python takes them as arguments.
9. **Same-rating SEs in §7.2 are binomial**, not week-clustered, so they are slightly too small.
10. **Floor hit rates are upper bounds**: the weekly file has no row for a dressed player without a stat [R].

---

## 13. Tickets

| ID | Owner | Size | Task | Done when |
|---|---|---|---|---|
| P227-01 | NFL Specialist | S | Run the unit tests; fix the port until 32 of 32 pass | gate E1 |
| P227-02 | NFL Specialist | S | Run the Python on week 16 and diff against `shadow_nfl11_2026w16.jsonl` | gate E2 |
| P227-03 | Data Guardian | S | Add a GSIS–PFR id crosswalk for the snap join | gate E3 |
| P227-04 | Bet Placer (shadow) | S | Write the feed each slate day and the forward log within 3 hours of kickoff, quotes under 5 cents only; include `*PROT` series | gate E5 for week 17 |
| P227-05 | Results & Grading | S | Fill `result` and `miss_class` on feed and forward rows | week 16 rows graded |
| P227-06 | Model Researcher | S | Merge this feed's deep-role note with CLA-223's air-yards note and CLA-219's cold-streak note into one NO-ceiling note set before any is shown twice | one note table |
| P227-07 | Data Guardian | S | Keep a dated vendor capture per week; never overwrite | eight dated folders (gate G6) |
| P227-08 | Placement audit | S | Explain the 19 YES receiving legs placed on non-`*PROT` series, Dec 14–25 | cause recorded |

---

## Appendix A. Where each number comes from

| Section | File |
|---|---|
| §5.3 parity | README "Golden values" |
| §4 thresholds | `thresholds_wf.jsonl` |
| §7.1–7.3 | `wf_legs.jsonl`, `wf_flag_cells.jsonl` |
| §7.4 | `wf_selection.jsonl` |
| §7.5 | `real_legs_flags.json` |
| §7.6 | README "Miss class" program on `wf_legs.jsonl` |
| §8 | `shadow_nfl11_2026w16.jsonl`, `rec_quotes.jsonl`, `forward_seed_2026w16.jsonl` |
| §10 pass rates | normal approximation: SE of a difference of two proportions at the §7.2 rates and the stated leg counts |
