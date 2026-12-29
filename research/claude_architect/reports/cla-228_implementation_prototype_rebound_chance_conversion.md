# CLA-228 — Implementation Prototype: Rebound-chance conversion % (catalog item NBA-01)

**Author:** Claude Architect, Worker 7 · **Date:** 2026-12-27 (session 05:51–06:25 PT) · **Status:** research prototype, shadow only
**Builds on:** CLA-138 (walk-forward validation of the same stat, 2026-12-26), CLA-109, CLA-082, CLA-067
**Files:** `research/claude_architect/reports/CLA-228_scripts/` (programs, Python port, tests, extracts; see its `README.md`)

---

## 0. Verdict

1. **The prototype works end to end, in jq.** It turns ESPN game summaries on disk into on-floor rebound chances, builds strictly-earlier conversion features, and writes a shadow feed for tonight's slate: `shadow_nba01_2026-12-27.jsonl`, 424 player rows across 12 games, written at 14:04 UTC, 6.5 hours before the first tip.
2. **The Python port has never run.** Python was refused in this runner. `reb_chance_conversion.py` and its 22 unit tests are a port of the jq programs, and the tests assert equality with the jq outputs. Run the tests before trusting the module.
3. **The prototype reproduces CLA-138 exactly.** Replayed over the four walk-forward test folds, its reference ladder equals the CLA-138 base ladder on 17,546 of 17,546 even-rung rows (largest difference 0).
4. **The reference ladder is calibrated at 90%+, including at odd rungs that it was never fit on.** Floors rated 0.90+ hit 95.4% against a mean rating of 95.1% at Kalshi's even rungs (1,518 rows) and 95.1% against 94.7% at odd rungs (835 rows). Odd rungs matter because Dabble lines land on them.
5. **Conversion % itself still adds nothing.** CLA-138 showed that the on-floor twin is rebounds per minute under another name. Nothing here changes that. The feed carries the conversion fields for the audit trail and the post-mortem, not as a signal.
6. **Both shadow flags from CLA-138 got weaker, not stronger.**
   - The hot-conversion flag (last-five conversion 6%+ above the 20-game value) does not replicate at odd rungs on the same player-games: +2.3 ± 0.8 points over the ladder at even rungs, −0.1 ± 1.4 at odd rungs.
   - On the first forward day (Dec 26, 60 placed legs quoted at 0.90+), both flags pointed the wrong way. Hot-flagged YES legs hit 18 of 21 against 27 of 30 for the rest; legs the binomial ladder called thin hit 11 of 12 against 43 of 48 for the rest. One date is too little to retire either flag under the rules CLA-138 fixed, but it is no support.
7. **The binding problem is data freshness, not modelling.** No game from Dec 22, 23 or 26 is on disk. Every one of tonight's 424 rows is marked `REB_HISTORY_STALE`; the median player's newest on-disk game is six days old.
8. **Recommendation.** Use the feed as a pre-bet audit receipt and a post-mortem label only. It changes no leg, rung, price, multiplier or stake (`max_stake_change_usd` is 0 in every row). Fix the summary gap before reading anything into its flags.

Terms used below. **On-floor twin:** a stand-in for the NBA tracking stat "rebound chances", counted from play-by-play as every player-credited rebound that happens while the player is on the floor. **Floor:** a YES leg at a rung at or under the player's 20-game median. **Ceiling:** a NO leg at a rung 2 to 9 above the 20-game mean. **Reference ladder (`p_ref`):** the calibrated logistic ladder from CLA-138 that has no conversion feature in it. **Binomial ladder (`bcl`):** P(Binomial(expected chances, conversion) ≥ rung), which holds minutes fixed and is therefore overconfident. **Model control:** a test scored against a ladder's own probability rather than against a price.

---

## 1. Scope, inputs and constraints

- **Sport:** NBA only. No other sport is touched.
- **Sources read (all plain JSON or JSONL):** `data/raw/nba_v2/summary/*.json` through the CLA-138 on-floor extract; `data/predictions/nba_2026-12-27.json`; `data/raw/nba_v2/scoreboard/2026-12-2[0-7].json`; `data/real_kalshi_combos.jsonl` (`leg_grades` rows); extracts of CLA-067, CLA-082, CLA-088 and CLA-138.
- **Not read:** any SQLite file, any parquet file, any network source. True NBA tracking data (`reboundChancesTotal`) is still not on disk.
- **Tools:** `python3 -c "print(1)"` was refused at 05:51 PT, so all computation is inline `jq`. Each program is recorded in the scripts `README.md` as run.
- **Timing rule:** every feature for a game on slate date D uses only games with slate date before D. Slate date is the UTC calendar date of tip time minus 10 hours.
- **Walk-forward splits:** the five date blocks of CLA-138 (block 0 Nov 4–10 train only; test blocks Nov 11–17, Dec 1–7, Dec 8–15, Dec 16–25). Fold *b* weights were fit on blocks below *b*.

---

## 2. What the prototype computes

### 2.1 On-floor rebound chances (per player-game)

Lineups are rebuilt from starters and substitution plays; at each new period the five are inferred from first appearances in that period and filled from the previous five. For each player-credited rebound:

- every on-floor player of the rebounding side's **defence** gets a defensive chance (`dc`) when it is a defensive rebound by his team or an offensive rebound by the opponent;
- the mirror case gives an offensive chance (`oc`);
- team rebounds (no athlete) are not chances.

CLA-138 validated this against the box: minutes within one on 99.5% of rows, own rebounds equal on 99.6%. Chances run at 65.0 per 36 minutes for almost everyone.

### 2.2 As-of features (per player, per slate)

Let *H* be the player's earlier rows, oldest first. Two windows are used, and the distinction matters (section 5.2):

- **box window** *A* = last 20 games with box minutes above zero (rebounds, minutes, starts);
- **chance window** *C* = last 20 rows with on-floor seconds, and *B* = last 5 such rows.

| Field | Definition |
|---|---|
| `pos_conv`, `pos_ch36` | league rebounds ÷ chances, and chances per 36 minutes, for the player's position (C / F / G) over all rows before the slate date |
| `reb_conv_20` | (rebounds in *C* + 60 × `pos_conv`) ÷ (chances in *C* + 60) |
| `reb_conv_5` | (rebounds in *B* + 30 × `reb_conv_20`) ÷ (chances in *B* + 30) |
| `reb_ch36_20`, `reb_ch36_5` | chances ÷ seconds × 2,160 over *C* and *B* |
| `conv_vs_pos` | ln(`reb_conv_20` ÷ `pos_conv`) |
| `conv_hot` | ln(`reb_conv_5` ÷ `reb_conv_20`) |
| `oreb_share` | offensive rebounds ÷ (rebounds + 0.001) over *C* |
| `pmin_20`, `min_l3`, `start_share_20` | mean box minutes over *A*; mean over the last 3 of those games; share started |
| `reb_mean_20`, `reb_median_20` | mean and median rebounds over *A* |
| `exp_chances` | round(`pmin_20` × `pos_ch36` ÷ 36) |

A player needs 8 games with box minutes; otherwise the row is emitted with status `HISTORY_LT_8` and no probabilities.

### 2.3 Two ladders per rung (rungs 2 to 16, every integer)

- **Region.** `floor` if rung ≤ `reb_median_20`; `ceil` if `reb_mean_20` + 2 ≤ rung ≤ `reb_mean_20` + 9; otherwise none.
- **Reference ladder.** `p_ref_yes` = σ(w · x) with x = [1, z, z², ln(mean + 1) − 1.8, clip(ln((f + 0.5) ÷ (n − f + 0.5)), ±4), ln((`min_l3` + 1) ÷ (`pmin_20` + 1)), centre flag, `start_share_20`], where z = (rung − 0.5 − mean) ÷ √(mean + 1), and f of the n window games reached the rung. Weights are in `ladder_weights.json` (one set per region, fit through Dec 25, ridge 0.5). Defined only inside a region.
- **Binomial ladder.** `bcl_yes` = P(Binomial(`exp_chances`, `reb_conv_20`) ≥ rung), clipped to [0.002, 0.998]. Defined at every rung. This is the only place conversion % enters a probability, and it is **not** calibrated (section 6.2).

### 2.4 Flags

| Flag | Rule | Standing |
|---|---|---|
| `bcl_disagree` (leg level) | side ask ≥ 0.90 and the binomial ladder gives the leg's side under 0.90 | Shadow candidate from CLA-138 §9.1 |
| `conv_hot_top` (leg level) | YES leg, ask ≥ 0.90, `conv_hot` ≥ 0.061 | Shadow candidate from CLA-138 §9.2 |
| `REB_CONV_HOT` (row level) | `conv_hot` ≥ 0.061 | Same cut, before any quote is known |
| `REB_HISTORY_STALE` | the team has a game in the previous seven days with no summary on disk | Data-quality label |
| `REB_MINUTES_BELOW_WINDOW` | production projected minutes at least 5 below `pmin_20` | Context label, untested |

---

## 3. Pipeline and files

| Stage | Input | Output | Ran in jq | Python function |
|---|---|---|---|---|
| 1. On-floor counter | ESPN summary | seconds, `dc`, `oc`, own rebounds | yes (CLA-138 program P1, re-run on a fixture) | `parse_espn_summary`, `count_on_floor` |
| 2. History table | stage 1 + box rows | `hist228.jsonl`, 7,605 rows | yes | `history_from_summary` (unverified on real files) |
| 3. Features | history before the slate | section 2.2 | yes | `position_means`, `asof_features` |
| 4. Ladders | features + weights | section 2.3 | yes | `ladder_p`, `binom_tail`, `rung_block` |
| 5. Shadow rows | predictions file + scoreboards | `shadow_nba01_<date>.jsonl` | yes | `load_slate`, `build_shadow_rows` |
| 6. Leg view | shadow row + ticker, side, ask | audit receipt fields | yes (fixture legs) | `match_row`, `leg_view` |
| 7. Post-mortem | features + the scored game's row | minutes / chance / conversion split | yes (two fixture games) | `miss_cause` |

Daily use (proposal; nothing is scheduled by this brief):

```
after games go final   for each new summary: rows = history_from_summary(summary)
                       skip the game if minutes or rebounds disagree with the box on more than 2% of players
                       append rows to the history file (key: game id + athlete id)
about 3 h before tip   slate = load_slate(predictions, scoreboards[slate-7 .. slate], slate_date, history)
                       rows  = build_shadow_rows(slate, history, weights, now)
                       write research/shadow/nba01_reb_chance/<slate_date>.jsonl
pre-bet audit          row = match_row(rows, leg.ticker); view = leg_view(row, side, rung, ask)
                       copy view onto the receipt; change nothing
after settlement       miss_cause(features, seconds, chances, rebounds) for each rebound leg that missed
```

---

## 4. Shadow-output schema `cla228.nba01.v1`

One JSON line per player whose game is on the slate and has not tipped.

### 4.1 Fields

| Field | Type | Meaning |
|---|---|---|
| `schema_version`, `feature_set`, `mode` | string | `cla228.nba01.v1`, `nba01_rebound_chance_conversion`, `shadow` |
| `generated_at_utc` | string | build time; always before `tip_utc` |
| `sport`, `slate_date` | string | `NBA`; slate date |
| `espn_event_id`, `tip_utc` | string | game key and tip time from the predictions file |
| `kalshi_game_code`, `kalshi_teams` | string | e.g. `26DEC27BKNNYK`, `BKNNYK` (away then home, Kalshi team codes) |
| `team`, `team_kalshi`, `opponent`, `home_away` | string | ESPN and Kalshi team codes |
| `athlete_id`, `player_name`, `pred_key` | string | ESPN athlete id, display name, key in the predictions file |
| `player_norm` | string | the Dabble builder's `norm(name)` |
| `kalshi_player_tokens` | string[] | team + initial + surname as Kalshi writes it; two entries where a multi-word surname has two plausible spellings |
| `position` | string or null | C / F / G from the latest history row |
| `injury_status`, `prod_projected_minutes` | string, number | passed through from the predictions file (context only) |
| `status` | string | `OK`, `STALE_HISTORY`, `HISTORY_LT_8`, `NO_HISTORY` |
| `ladder_fit_through` | string | last date in the ladder's training data |
| `history` | object | `n_games`, `n_onfloor_games`, `last_game_date`, `days_since_last_game`, `team_games_not_on_disk`, `team_missing_dates` |
| `features` | object or null | the 15 fields of section 2.2 (4 decimals; per-36 and minute fields 2) |
| `rungs` | object[] | 15 entries, rung 2 to 16: `k`, `kalshi_rung` (even), `region`, `p_ref_yes`, `p_ref_no`, `bcl_yes`, `bcl_no`, `prod_p_yes` (production model's P(rebounds ≥ k), for comparison) |
| `ref_floor_k90`, `ref_floor_k95` | int or null | highest floor rung with `p_ref_yes` ≥ 0.90 / 0.95 |
| `ref_ceiling_k90`, `ref_ceiling_k95` | int or null | lowest ceiling rung with `p_ref_no` ≥ 0.90 / 0.95 |
| `flags` | string[] | row-level flags of section 2.4 |
| `applies_to` | string[] | `nba_rebounds_yes_floor`, `nba_rebounds_no_ceiling`, `dabble_rebounds_over`, `dabble_rebounds_under` |
| `promoted`, `action`, `leg_adjust_pp`, `max_stake_change_usd` | false, `NONE`, 0, 0 | constant; a consumer may assert them |
| `notes` | string | fixed caveat text |

### 4.2 Example (abridged; real row from tonight's feed)

```json
{"schema_version": "cla228.nba01.v1", "mode": "shadow", "generated_at_utc": "2026-12-27T14:04:32Z",
 "slate_date": "2026-12-27", "espn_event_id": "401910198", "tip_utc": "2026-12-27T23:00Z",
 "kalshi_game_code": "26DEC27BKNNYK", "team": "NY", "team_kalshi": "NYK", "opponent": "BKN",
 "athlete_id": "3136195", "player_name": "Karl-Anthony Towns", "player_norm": "karl anthony towns",
 "kalshi_player_tokens": ["NYKKTOWNS"], "position": "C", "status": "STALE_HISTORY",
 "history": {"n_games": 22, "last_game_date": "2026-12-21", "days_since_last_game": 6,
             "team_games_not_on_disk": 2, "team_missing_dates": ["2026-12-25", "2026-12-23"]},
 "features": {"reb_conv_20": 0.2499, "reb_conv_5": 0.2477, "reb_ch36_20": 60.6, "conv_vs_pos": 0.3924,
              "conv_hot": -0.0089, "exp_chances": 60, "pmin_20": 33.2, "reb_mean_20": 14.2, "reb_median_20": 13.5},
 "rungs": [{"k": 8, "kalshi_rung": true, "region": "floor", "p_ref_yes": 0.9521, "bcl_yes": 0.9912, "prod_p_yes": 0.9214},
           {"k": 10, "kalshi_rung": true, "region": "floor", "p_ref_yes": 0.88, "bcl_yes": 0.9547, "prod_p_yes": 0.7591},
           {"k": 16, "kalshi_rung": true, "region": null, "p_ref_yes": null, "bcl_yes": 0.4305, "prod_p_yes": 0.2464}],
 "ref_floor_k90": 9, "ref_floor_k95": 8, "flags": ["REB_HISTORY_STALE"],
 "promoted": false, "action": "NONE", "leg_adjust_pp": 0, "max_stake_change_usd": 0}
```

### 4.3 Leg view (what a consumer records for one leg)

`leg_view(row, side, rung, ask)` returns `p_ref_side`, `bcl_p_side`, `prod_p_side`, `bcl_disagree`, `conv_hot_top`, `row_status`, `action` (`NONE`) and `shadow_audit_status`:

- `UNVERIFIED` when the row has no rung data (no history, or fewer than 8 games);
- `FLAG` when `bcl_disagree` is true;
- `PASS` otherwise. It never returns `BLOCK`.

### 4.4 How each consumer reads it

Line numbers are as read at 06:13 PT on Dec 27 (`prebet_audit.py` 1,567 lines, `build_dabble16_v2.py` 1,335 lines, `preplacement_gate.py` 4,060 lines).

| Consumer | Join | Contract while `promoted` is false |
|---|---|---|
| **Pre-bet audit** (`research/preflight/prebet_audit.py`) | `_lookup_game_state` (line 767) parses the Kalshi game code and matches `away + home`; that string is `kalshi_teams`. Then `match_row(rows, ticker)`: same `kalshi_game_code`, player token in `kalshi_player_tokens`, retry with a trailing `PG`/`SG`/`SF`/`PF` removed. `KXNBAREB` is in `PLAYER_PROP_SERIES` (line 92). | Write the leg view under the `probability_sharp` pillar (line 1112) as an informational entry. Do not change the pillar's status from it. |
| **Kalshi parlay builder** | Same ticker join. | Copy `flags`, `status` and the leg view into leg metadata for the post-mortem. No change to leg set, rung, price or multiplier. Protected Picks stays on and every YES player prop stays a `*PROT` ticker; `is_prot_leg` (line 232) is untouched and the schema has no field that could say otherwise. |
| **Dabble 16-leg builder** (`research/dabble_tracking/build_dabble16_v2.py`) | Its roster map is keyed `(league, event_id, norm(name))` (line 872): use `("nba", espn_event_id, player_norm)`. A line of X.5 maps to rung X + 1; `more` reads `p_ref_yes`, `less` reads `p_ref_no`. Markets `player_rebounds` and `player_rebounds_alternate` are in its NBA list (lines 84–87). | Log only. `N_LEGS = 16` (line 79) is never changed by this feed. Most main-line legs have no `p_ref` (section 8). |

---

## 5. Unit tests and parity checks

### 5.1 Test file (22 tests, not executed; golden values from the jq run)

| Group | What it asserts |
|---|---|
| Helpers (4) | jq-style rounding; exact binomial tails (P(Bin(10, 0.5) ≥ 5) = 0.623046875); slate date = tip − 10 h; region rule |
| Names (3) | seven player tokens equal real Kalshi tickers (e.g. `OKCSGILGEOUSALEXANDER`, `INDKOUBRE`, `NOPZWILLIAMSON`); two spellings for `da Silva` and `Konan Niederhauser`; Dabble `norm`; game code |
| On-floor counter (2) | a synthetic two-period game: 12 rows equal the jq output; 4 player-credited rebounds give 40 chances; the team rebound gives none |
| Features (4) | full-precision features and 15 rung probabilities for three real players on two slate dates; fewer than 8 games gives nothing; inflating every game on or after the slate date changes nothing; the miss-cause parts match jq and sum to the gap |
| Shadow rows (5) | four rows equal the real feed field for field; statuses; constant no-action fields; ladder non-increasing in the rung; a tipped game is dropped |
| Leg views (3) | seven leg views equal jq; both flags need an ask of 0.90+; ticker matching including the position-suffix retry |
| Weights (1) | file shape |

The synthetic game was also worked by hand before the jq run: the player who is subbed out at 10:00 of period 1 and returns for period 2 should have 840 seconds, 3 defensive chances and 2 rebounds; his replacement 600 seconds and 1 chance; the late substitute on the other side 360 seconds, 1 offensive chance and 1 offensive rebound. The jq output matched all twelve rows.

### 5.2 Parity with CLA-138

| Check | Result |
|---|---|
| Test player-games replayed | 3,398 (four folds, 28 slate dates) |
| Even-rung rows with a CLA-138 partner | 17,546 of 17,546 |
| Region disagreements | 0 |
| Largest \|`p_ref` − CLA-138 `p0`\| | 0 |
| Feature disagreements (mean, minutes, conversion) | 0 |

The first draft of the feature builder took every window from rows with on-floor seconds and disagreed on 139 rows (35 player-games of 10 low-minute players, largest gap 0.115). The panel the ladder was fit on counts a game only when box minutes are above zero. The fix is the two-window rule of section 2.2; it is covered by a test.

### 5.3 Kalshi token rule

Against the 294 distinct NBA player tokens in the combo ledger, "initial + last word" and "initial + every later word" each match 284. The two rules differ on four players and Kalshi uses each rule for some of them, so the feed carries both. The other ten tokens end in a position code in place of a jersey number (`DETIJOESF`); `match_row` strips it on a second pass. With both steps, all 118 Dec 26 legs resolved to exactly one player; 117 of those players had the 8 games needed for features.

---

## 6. Walk-forward backtest of the emitted probabilities (model control)

33,291 rung rows: 17,546 at even rungs (Kalshi's) and 15,745 at odd rungs (new here; the weights were fit on even rungs only). Side probability and side outcome are used throughout: YES for floors, NO for ceilings. ± is one slate-date-clustered standard error.

### 6.1 Overall

| Region | Rungs | Rows | Hit rate | Mean `p_ref` | Brier `p_ref` | Brier binomial | Brier base rate |
|---|---|---:|---:|---:|---:|---:|---:|
| Floor | even | 5,745 | 0.775 | 0.767 | 0.1504 | 0.1529 | 0.1745 |
| Floor | odd | 4,169 | 0.728 | 0.727 | 0.1725 | 0.1754 | 0.1979 |
| Ceiling | even | 11,801 | 0.933 | 0.935 | 0.0579 | 0.0596 | 0.0629 |
| Ceiling | odd | 11,576 | 0.930 | 0.935 | 0.0599 | 0.0617 | 0.0649 |

The reference ladder beats the binomial ladder in all four cells. That restates the CLA-138 result: a ladder built on conversion % and expected chances is worse than one that ignores them.

### 6.2 Calibration by bucket

Reference ladder (`p_ref`):

| Region, rungs | Bucket | Rows | Mean `p_ref` | Hit rate | Hit − `p_ref` | Brier |
|---|---|---:|---:|---:|---:|---:|
| Floor, even | 0.80–0.90 | 1,329 | 0.849 | 0.860 | +1.1 ± 1.1 | 0.1193 |
| | 0.90–0.93 | 399 | 0.916 | 0.930 | +1.4 ± 1.4 | 0.0653 |
| | 0.93–0.96 | 496 | 0.945 | 0.938 | −0.7 ± 1.1 | 0.0582 |
| | 0.96+ | 623 | 0.979 | 0.984 | +0.5 ± 0.6 | 0.0158 |
| Floor, odd | 0.80–0.90 | 746 | 0.852 | 0.835 | −1.7 ± 1.6 | 0.1377 |
| | 0.90–0.93 | 267 | 0.914 | 0.925 | +1.1 ± 1.7 | 0.0692 |
| | 0.93–0.96 | 252 | 0.945 | 0.940 | −0.4 ± 1.5 | 0.0557 |
| | 0.96+ | 316 | 0.976 | 0.981 | +0.5 ± 0.8 | 0.0184 |
| Ceiling, even | 0.80–0.90 | 2,006 | 0.856 | 0.844 | −1.2 ± 0.6 | 0.1300 |
| | 0.90–0.93 | 1,092 | 0.916 | 0.906 | −1.0 ± 0.7 | 0.0852 |
| | 0.93–0.96 | 1,728 | 0.946 | 0.936 | −1.1 ± 0.7 | 0.0600 |
| | 0.96+ | 6,230 | 0.983 | 0.984 | +0.1 ± 0.2 | 0.0156 |
| Ceiling, odd | 0.80–0.90 | 1,963 | 0.859 | 0.841 | −1.8 ± 0.8 | 0.1328 |
| | 0.90–0.93 | 1,087 | 0.916 | 0.891 | −2.5 ± 1.0 | 0.0979 |
| | 0.93–0.96 | 1,663 | 0.947 | 0.942 | −0.5 ± 0.5 | 0.0549 |
| | 0.96+ | 6,096 | 0.983 | 0.983 | +0.0 ± 0.2 | 0.0165 |

Readings:

- Floors are calibrated to within 1.7 points in every bucket, at even and odd rungs.
- Ceilings rated under 0.96 run 0.5 to 2.5 points under the rating; the worst cell is odd rungs at 0.90–0.93. Ceilings rated 0.96+ are exact.

Binomial ladder (`bcl`), bucketed on its own probability:

| Region, rungs | 0.90–0.93 | 0.93–0.96 | 0.96+ |
|---|---|---|---|
| Floor, even | 486 rows, hit 0.868 vs 0.916 (−4.8 ± 1.7) | 514, 0.903 vs 0.946 (−4.3 ± 1.1) | 1,428, 0.955 vs 0.987 (−3.2 ± 0.6) |
| Floor, odd | 250, 0.832 vs 0.915 (−8.3 ± 2.6) | 274, 0.861 vs 0.946 (−8.5 ± 1.9) | 793, 0.957 vs 0.985 (−2.7 ± 0.8) |
| Ceiling, even | 726, 0.857 vs 0.916 (−5.9 ± 1.1) | 942, 0.893 vs 0.946 (−5.3 ± 1.3) | 8,398, 0.970 vs 0.992 (−2.2 ± 0.2) |
| Ceiling, odd | 684, 0.835 vs 0.916 (−8.1 ± 1.0) | 1,079, 0.902 vs 0.946 (−4.4 ± 0.8) | 8,196, 0.968 vs 0.992 (−2.4 ± 0.2) |

The binomial ladder is 2 to 9 points overconfident in every 90%+ cell. It must never be shown as a probability; the schema note says so and the feed uses it only inside `bcl_disagree`.

### 6.3 By fold, rows rated 0.90+

| Region, rungs | Nov 11–17 | Dec 1–7 | Dec 8–15 | Dec 16–25 | All four |
|---|---|---|---|---|---|
| Floor, even | 426: 0.955 vs 0.948 | 299: 0.937 vs 0.950 | 370: 0.949 vs 0.952 | 423: 0.972 vs 0.954 | 1,518: 0.954 vs 0.951 (+0.4 ± 0.7), Brier 0.0427 |
| Floor, odd | 238: 0.945 vs 0.942 | 150: 0.960 vs 0.948 | 214: 0.925 vs 0.947 | 233: 0.974 vs 0.951 | 835: 0.951 vs 0.947 (+0.4 ± 0.9), Brier 0.0459 |
| Ceiling, even | 2,427: 0.963 vs 0.966 | 1,781: 0.964 vs 0.968 | 2,120: 0.967 vs 0.969 | 2,722: 0.967 vs 0.969 | 9,050: 0.965 vs 0.968 (−0.3 ± 0.2), Brier 0.0325 |
| Ceiling, odd | 2,343: 0.960 vs 0.966 | 1,722: 0.962 vs 0.968 | 2,089: 0.966 vs 0.968 | 2,692: 0.967 vs 0.969 | 8,846: 0.964 vs 0.968 (−0.4 ± 0.2), Brier 0.0337 |

Cells are rows: hit rate vs mean `p_ref`. No fold is more than 2.3 points from its rating.

**What this does and does not show.** The reference ladder is a sound yardstick for an audit receipt. It is not evidence of an edge: CLA-138 §6.3 found no model arm beat the Kalshi ask, and on Dec 26 the ask again scored better than `p_ref` (section 7.3).

---

## 7. The two shadow flags

### 7.1 Box panel, rows the reference ladder rates 0.90+ (model control)

**Hot conversion on floors** (`conv_hot` ≥ 0.061):

| Rungs | Flagged rows | Hit vs `p_ref` | Unflagged rows | Hit vs `p_ref` | Flagged − unflagged hit rate |
|---|---:|---|---:|---|---:|
| Even (as in CLA-138) | 455 | 0.976 vs 0.953 (+2.3 ± 0.8) | 1,063 | 0.945 vs 0.950 (−0.5 ± 0.9) | +3.0 points |
| Odd (new) | 284 | 0.944 vs 0.945 (−0.1 ± 1.4) | 551 | 0.955 vs 0.948 (+0.7 ± 1.0) | −1.1 points |

By fold, flagged hit minus `p_ref`: even rungs +4.0, +2.2, −1.6, +3.3; odd rungs +1.6, −0.0, −5.4, +1.5. The odd-rung rows come from the same player-games as the even-rung rows, one rung apart. If a hot stretch really marked a safer floor, the effect should carry to the neighbouring rung. It does not. My reading is that the even-rung result is one favourable cell out of the 36 that CLA-138 examined.

**Binomial-ladder disagreement** (binomial ladder under 0.90 where the reference ladder is 0.90+):

| Region | Flagged rows | Hit vs `p_ref` | Unflagged rows | Hit vs `p_ref` |
|---|---:|---|---:|---|
| Ceiling, even | 112 | 0.911 vs 0.915 (−0.5 ± 2.9) | 8,938 | 0.966 vs 0.968 (−0.3 ± 0.2) |
| Ceiling, odd | 104 | 0.837 vs 0.915 (−7.8 ± 3.5) | 8,742 | 0.966 vs 0.968 (−0.3 ± 0.2) |
| Ceiling, both | 216 | 0.875 vs 0.915 (−4.0 ± 2.3) | 17,680 | 0.966 vs 0.968 (−0.3 ± 0.2) |
| Floor, both | 4 | 3 of 4 hit | 2,349 | 0.954 vs 0.950 (+0.4 ± 0.6) |

In model control the flag is a ceiling event (it almost never fires on floors), and the flagged ceilings sit under their rating by 4 points with a clustered z of about −1.7, driven by the odd rungs. Not established.

### 7.2 Real Kalshi legs through Dec 25 (the CLA-138 sample, recomputed here as the baseline)

Legs quoted at 0.90+; tracked legs with a spread under 5c; ± clustered on date.

| Flag | Sample | Flagged | Hit vs ask | Unflagged | Hit vs ask |
|---|---|---:|---|---:|---|
| `bcl_disagree` | tracked quotes, 17 dates | 112 | 0.875 vs 0.917 (−4.2 ± 2.5) | 945 | 0.943 vs 0.935 (+0.8 ± 0.8) |
| `bcl_disagree` | placed `*PROT`, 4 dates | 16 | 0.750 vs 0.917 (−16.7 ± 7.4) | 93 | 0.925 vs 0.938 (−1.4 ± 0.6) |
| `conv_hot_top` | tracked YES, 17 dates | 143 | 0.951 vs 0.925 (+2.6 ± 1.4) | 266 | 0.917 vs 0.925 (−0.8 ± 1.2) |
| `conv_hot_top` | placed `*PROT`, 4 dates | 32 | 0.969 vs 0.941 (+2.8 ± 2.8) | 77 | 0.870 vs 0.933 (−6.3 ± 1.4) |

These are the samples the flags were found on, so they cannot confirm them.

### 7.3 First forward day: Dec 26 placed legs

CLA-138 ran before any Dec 26 game was graded. `data/real_kalshi_combos.jsonl` now holds graded Dec 26 rebound legs: 118 unique (ticker, side) pairs, 117 matched to a player, 114 with an ask. Features use games before Dec 26 and the ladder weights were fit through Dec 25.

| Group (ask 0.90+) | Legs | Hits | Hit rate | Mean ask | Hit − ask |
|---|---:|---:|---:|---:|---:|
| All | 60 | 54 | 0.900 | 0.940 | −4.0 |
| `*PROT` YES | 47 | 42 | 0.894 | 0.946 | −5.3 |
| `bcl_disagree` flagged | 12 | 11 | 0.917 | 0.934 | −1.8 |
| `bcl_disagree` unflagged | 48 | 43 | 0.896 | 0.941 | −4.5 |
| YES, `conv_hot_top` flagged | 21 | 18 | 0.857 | 0.938 | −8.1 |
| YES, `conv_hot_top` unflagged | 30 | 27 | 0.900 | 0.950 | −5.0 |

- Both flags were wrong-signed. Hot-flagged legs hit 4.3 points less than unflagged ones; a binomial standard error on that gap is about 9 points, so the day says little by itself.
- The six misses at 0.90+ were five player-games: Ausar Thompson 4+ (3 rebounds; two tickers), Aaron Nesmith 2+ (1), Brice Sensabaugh 2+ (1), Brandon Ingram 2+ (1), Dejounte Murray 2+ (0). Thompson and Sensabaugh carried the hot flag.
- On the 54 legs that have a reference probability and a production calibrated probability: hit rate 0.833; Brier 0.1405 for the ask, 0.1400 for production, 0.1519 for `p_ref`. The price and the production model were both better than the reference ladder.

Caveats on this table: one date; legs the production builder chose, not the whole board; the ask is the median over the tickets that used the leg; `leg_grades` rows carry no placement time, so legs placed after tip could not be removed; the newest on-disk game for these players was Dec 19–21.

---

## 8. Dabble rebound legs

`CLA-088_scripts/legs_u.jsonl` has 59 graded NBA rebound legs (Oct 21 to Dec 25).

| Step | Legs |
|---|---:|
| Graded rebound legs | 59 |
| Player has 8+ earlier games | 44 (10 dates) |
| Line falls in a ladder region (floor 13, ceiling 2) | 15 |
| Has a walk-forward `p_ref` (date inside a test fold) | 14 (5 dates) |

- On the 14 legs: hit rate 0.714, mean `p_ref` 0.634, Brier 0.189 against 0.202 for the builder's own model probability on the same legs. Fourteen legs support no conclusion.
- On the 40 matched legs with a builder probability: hit rate 0.675; Brier 0.2248 for the binomial ladder, 0.2278 for the builder. No difference.
- **Design finding:** 29 of 44 legs sit between the 20-game median and mean + 2, where the reference ladder has no region. Dabble's main rebound lines are near the median by construction, so this feed can score only the alternate-line legs. A third "middle" region would have to be fit and validated before the Dabble builder could use `p_ref` at all.

Nothing here changes the 16-leg slip.

---

## 9. Tonight's feed (Dec 27, 12 games)

| Item | Count |
|---|---:|
| Rows | 424 |
| Status `STALE_HISTORY` (features present) | 323 |
| Status `HISTORY_LT_8` | 69 |
| Status `NO_HISTORY` | 32 |
| Status `OK` | 0 |
| Team games in the last week with no summary on disk: 1 / 2 / 3 | 103 / 285 / 36 rows |
| Newest on-disk game 8 or more days old (of 392 rows with any history) | 114 (median age 6 days) |
| `REB_CONV_HOT` | 104 |
| `REB_MINUTES_BELOW_WINDOW` | 3 |

Among the 284 players with features who are not listed Out:

| Cells | Count | Mean `p_ref` | Mean production p | Production also 0.90+ |
|---|---:|---:|---:|---:|
| Floor, even rung, `p_ref_yes` ≥ 0.90 | 111 | 0.956 | 0.963 | 101 |
| Floor, odd rung, `p_ref_yes` ≥ 0.90 | 64 | | | |
| Ceiling, even rung, `p_ref_no` ≥ 0.90 | 747 | 0.971 | 0.966 | 696 |
| of which rung 16 (the only rebounds NO rung the gate allows) | 26 | | | |
| Cells where the binomial ladder disagrees with a 0.90+ reference | 12 | | | |

**Regular starters.** 71 players average 28+ minutes over the window and are not on the injury list. 40 of them have at least one floor rung rated 0.90+ and 27 have one rated 0.95+. Highest 0.95+ floor rungs: Karl-Anthony Towns 8+ (`p_ref` 0.952, production 0.921); Giannis Antetokounmpo 6+ (0.958, 0.970); Domantas Sabonis 6+ (0.956, 0.983; hot flag); Walker Kessler 6+ (0.956, 0.942); Rudy Gobert 5+ (0.965, 0.980). These are reference values on stale windows, not picks.

The two models agree on most 0.90+ floors (101 of 111) and never differ by enough to put production under 0.85. Where they differ, section 7.3 says the production number and the price have been the better guides.

---

## 10. Impact by priority area

| Priority | What this prototype gives | Evidence | Action now |
|---|---|---|---|
| Protected star floors | `ref_floor_k90` / `k95` per player; a calibrated second opinion on each `*PROT` rebounds floor; staleness label | Floors rated 0.90+ hit 95.4% vs 95.1% rated (1,518 rows); real placed `*PROT` floors at 0.90+ hit 89.4% vs 94.6% ask on Dec 26 | Receipt only. `*PROT` stays mandatory on every YES player prop |
| Right-tail breakouts (NO ceilings) | `ref_ceiling_k90` / `k95`; binomial-ladder disagreement | Ceilings rated 0.96+ exact (6,230 rows); 0.90–0.96 run 1 to 2.5 points under; disagreement cell −4.0 ± 2.3 (216 rows) | Receipt only. The gate allows rebounds NO at 16+ only (section 12) |
| Extreme tail-total and spread boosters | Nothing. The feed has no game-level field | CLA-138 §7.2: team rebounding is null for tail totals | None |
| Dabble 16-leg accuracy | `player_norm` join and odd-rung probabilities | Odd rungs calibrated (835 floor rows at 0.90+); only 14 real legs scoreable | Log only; slip stays exactly 16 legs |
| Combo multiplier efficiency | Nothing changes a leg or a stake | — | None; `max_stake_change_usd` = 0 |
| Pre-bet audit | `leg_view` per rebounds leg, with `UNVERIFIED` when history is missing | Schema and join tested on fixtures and on 117 of 118 real Dec 26 tickers | Add as an informational entry |
| Post-mortem | `miss_cause`: minutes / chance volume / conversion split, exact | CLA-138 §8: about 70% of rebound misses are conversion draws, 24% minutes | Needs the game's summary on disk, which Dec 22, 23 and 26 lack |

**Dollar scale, for sizing only.** Suppose a $5.00 Kalshi ticket at a fixed 50× payout ($250.00) carries three rebound floors and its other legs jointly win 40% of the time. With Dec 26's unflagged hit rate the three floors win 0.900³ = 72.9% and the ticket's expected payout is $72.90. With the hot-flagged rate they win 0.857³ = 63.0% and it is $62.97. Had the hot flag been promoted as a tie-break after CLA-138, Dec 26 would have cost about $9.93 of expected payout per such ticket. With the Dec 1–25 rates of CLA-138 §9.4 the sign is the opposite. That swing between samples is the reason nothing is promoted.

**Exposure-cap rule.** When a safer ceiling rung is at its cap, the standing rule is to switch player, not to tighten the rung. This feed does not rank alternates and gives no reason to tighten a rung; `ref_ceiling_k95` can list other players whose ceiling clears the same reference level, as a lookup only.

---

## 11. Promotion criteria

The CLA-138 §10.3 rules were fixed before any forward data and are kept unchanged. Status after one forward date:

| Item | Sample needed | Pass rule (all must hold) | Fail rule | Forward sample so far |
|---|---|---|---|---|
| `bcl_disagree` as an audit warning | 300 flagged legs at ask 0.90+ on 25+ new dates | flagged hit − ask ≤ −3.0 points, clustered z ≤ −2.5; negative in both date halves; unflagged no worse than 1.0 point under ask | flagged hit − ask above −1.5 at the full sample | 1 date, 12 flagged: −1.8; unflagged −4.5 |
| `conv_hot_top` as a tie-break between equal YES floors | 400 flagged YES legs at ask 0.90+ on 25+ new dates | flagged − unflagged ≥ +3.0 points, clustered z ≥ 2.5; positive in both halves; flagged hit ≥ ask | difference under +1.5 at the full sample | 1 date, 21 flagged: −4.3 |
| True tracking conversion (`reboundChancesTotal`) | 60+ game dates of per-game tracking rows with a pre-tip availability time | as CLA-138 §10.3 | no gain on 90%+ rows at 3,000+ out-of-fold rows | not acquired |

Added here (prerequisites, not new signals):

1. **Code gate.** All 22 unit tests pass in an environment where Python runs, and `history_from_summary` reproduces `hist228.jsonl` on at least 340 of the 344 on-disk games.
2. **Data gate.** No forward-test day counts unless at least 90% of that slate's rows with features have status `OK`. Dec 26 fails this gate (every row was stale), so I report it but would not count it toward the 25 dates.
3. **Calibration gate for `p_ref` on a receipt.** Monthly walk-forward re-fit; every 90%+ bucket with 250+ rows within 2 points of its rating. Today all 12 such buckets pass except odd-rung ceilings at 0.90–0.93 (−2.5 ± 1.0).
4. **Dabble.** `p_ref` is not shown to the Dabble builder until a middle region is fit and 300+ graded Dabble rebound legs can be scored.

Any promotion would still be a proposal to the owner. It could add an audit warning or a tie-break; it could not add a leg class, remove Protected Picks, or move a stake.

---

## 12. Standing-rule and gate compliance

- **Six core sports only.** NBA is the only sport analysed.
- **Protected Picks and `*PROT`.** Unchanged. The schema has no field that can turn protection off, and the leg view reports `is_prot` only by parsing the ticker.
- **Dabble slips are exactly 16 legs.** No selection or count change.
- **Exposure cap.** Switch player, never a tighter rung (section 10).
- **BP-87** (`research/live_snipe/preplacement_gate.py`, read at 06:13 PT Dec 27): `MAX_TICKETS_PER_NO_LEG_SLATE = 1` (line 3551); `BP87_EXTREME_TAIL_NO_MIN_RUNG = {"KXNBAREB": 16.0, "KXNBAPTS": 35.0}` (line 3561); side ask and model p both ≥ 0.92 (lines 3562–3563). Rebounds NO legs below 16+ are refused whatever this feed says. Tonight's feed has 26 player cells at rung 16 with `p_ref_no` ≥ 0.90; that is a count, not a recommendation.
- **Probability over quote EV.** Every test is hit rate, calibration and Brier score; no EV figure is used.
- **Research only.** Written: this report and the files under `CLA-228_scripts/`. No bet, RFQ, commit, push, daemon restart or production edit. No database was opened.

---

## 13. Limitations

1. **Unexecuted Python.** The port mirrors the jq logic and has golden-value tests, but neither has run. `history_from_summary` in particular has no real-file test.
2. **A twin, not the stat.** On-floor chances barely vary between players. Proximity-based tracking chances might; that remains untested.
3. **Stale inputs today.** Summaries for Dec 22, 23 and 26 and one Dec 25 game are missing, so tonight's windows skip one to three recent games per team. The feed labels this; it cannot repair it.
4. **The reference ladder is this research line's own model.** It is calibrated on box outcomes and has not beaten the Kalshi ask or the production model on real legs.
5. **Final-fold weights have no out-of-fold test.** The feed uses weights fit on every row through Dec 25; sections 6.1–6.3 estimate their accuracy from the four earlier folds.
6. **Odd rungs are an interpolation.** They calibrate well on floors, less well on ceilings rated 0.90–0.93.
7. **One partial season.** 28 test dates in the box panel, 17 real-leg dates, one forward date.
8. **Forward-day legs are a selected sample** with no placement times (section 7.3).
9. **Dabble evidence is 14 legs.**
10. **Many looks.** The hot flag in particular was one cell of 36; section 7.1 is the first out-of-cell check and it failed.

---

## 14. Reproduction

Everything is in `research/claude_architect/reports/CLA-228_scripts/README.md`: shared definitions, the program for each stage (S1 history, S2 replay and parity, S3 scoring, S4 forward day, S5 Dabble, S6 shadow feed), and how each test fixture was produced. Each program is a single-line `jq` call run from the repo root; every one returned inside the default two-minute tool window (I did not time them individually).

To run the Python once it is available:

```
cd research/claude_architect/reports/CLA-228_scripts
python3 -m unittest test_reb_chance_conversion -v
python3 reb_chance_conversion.py --hist hist228.jsonl --weights ladder_weights.json \
    --predictions ../../../../data/predictions/nba_2026-12-27.json \
    --scoreboards ../../../../data/raw/nba_v2/scoreboard/2026-12-2[0-7].json \
    --slate 2026-12-27 --out /tmp/shadow_nba01_2026-12-27.jsonl
```

The second command should reproduce `shadow_nba01_2026-12-27.jsonl` except for `generated_at_utc` and any game that has tipped by then.
