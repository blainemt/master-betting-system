# CLA-217 — Implementation prototype: QB off-target / inaccurate throw %

Claude Architect, Worker 7. Written 2026-12-27 (PT). Research and prototype only: no production code, database, order, RFQ, daemon or commit was touched. Catalog item NFL-01 (`research/discovery/niche_micro_stats_catalog.md:39`).

**Decision: ship as a shadow annotation only. Stake effect $0.00.** The prototype computes a leak-free quarterback accuracy feature for every NFL team-game and attaches it to Kalshi legs, Dabble legs and pre-bet audit receipts. It never changes a probability, a rung, a leg list, the Protected setting or a stake. The walk-forward evidence is still a null, so nothing here is allowed to act.

**The prototype Python was not executed.** This runner refuses Python. The same logic was run as single-line `jq` programs, and every number and saved output below comes from those runs. The first job for whoever has Python is to run the 30 unit tests (§4.3).

Evidence labels: **[M]** measured in this run, **[C]** cited from an earlier report, **[P]** proposed, not tested.

---

## 1. Summary

1. **What was built.** `CLA-217_scripts/qb_offtarget_shadow.py` (994 lines, standard library only) with three commands: `state` (as-of team-game table), `annotate` (shadow rows for Kalshi or Dabble legs) and `score` (hit rate, calibration gap, Brier, clustered contrast, promotion gate). Beside it: 30 unit tests, a real-data fixture, golden values, the executed `jq` reference programs, and four saved outputs (3,392 team-games, 56 upcoming team rows, 266 placed Kalshi legs, 109 Dabble legs).
2. **The feature.** `qb_inacc8`: the expected starter's completion percentage over expected across his last 8 qualifying games, sign-flipped and shrunk with 150 pseudo-attempts. Buckets `accurate / mid / inaccurate / nohist`, plus a worst-tenth flag. Charted off-target data (PFR bad throws, FTN catchable) is not on disk; PFF accuracy exists as one capture dated 2026-12-26 and is carried as a dated side field that is withheld from any game on or before that day.
3. **Production can only know the expected starter.** The previous game's primary passer is the listed starter in 84.4% to 88.8% of team-games by season [M]. The prototype uses that rule and accepts an announced-starter override.
4. **The feature predicts accuracy a little, and the line already has it.** Worst-tenth starters post a mean CPOE of −2.01 in the game against +1.05 for the rest (273 and 2,321 starts) [M]. Correlation with the same game's accuracy is 0.160; correlation with the closing implied team total is −0.380 [M].
5. **It does not improve 90%+ legs.** Receiver floors and NO ceilings, test seasons 2023 to 2026, expected starter: 10 rungs, 4 with a positive Brier change, none with |t| ≥ 1.96 [M]. Protected-style floors hit 95.5% behind an "inaccurate" starter against 94.1% behind an "accurate" one, the opposite of the hypothesis [M]. Quarterback rungs: 3 of 17 positive, none significant, two significantly worse [C: CLA-127 result file, re-read today].
6. **Real placed legs cannot test it yet.** 178 scoreable Kalshi NFL legs come from 4 games on 3 days. They hit 89.9% against a mean ask of 86.8% (Brier 0.092) [M]. No placed leg had a worst-tenth or no-history starter, so the promotion gate returns `insufficient_sample`. All six protected-floor misses in that set are one game (New England at Kansas City, Mahomes 109 yards) with a `mid`-bucket quarterback: the feature gave no warning.
7. **Three things the build surfaced that matter more than the feature [M]:**
   - 42 of the 266 unique placed NFL legs were placed after kickoff. They hit 66.7% against 87.9% for the other 224. A further 130 carry a date-only stamp equal to the game day, so their timing cannot be verified. Pre-game calibration work on this ledger must filter both.
   - 31 unique placed YES player-prop legs were not on a `*PROT` series (24 of them on Dec 25; 29 not in-game, 27 of those hit). The shadow row reports this as `prot_rule_ok: false`. I did not check whether a protected twin was listed for each rung.
   - The Dabble builder keys games by `event_id`. All 109 Dabble NFL legs joined on it.
8. **Promotion** needs a dated charted source, a walk-forward gain that survives a continuous line control, and a real-price difference of at least 3.0 points on at least 60 flagged legs (§8). At the current placement rate that cannot be reached before the 2027 season.

---

## 2. What is on disk

| Source | Fields | Coverage | Used for |
|---|---|---|---|
| nflverse weekly player rows | completions, attempts, `passing_cpoe`, air yards | 2020–2026, 4,392 quarterback game rows | The as-of feature |
| nflverse games file | kickoff, closing spread and total, ESPN event id | 2021–2026, 1,696 games | Game keys, timing, implied team total |
| PFF `passing_summary.csv` | `accuracy_percent`, `aimed_passes` | One capture, 2026-12-26 | Dated side field only |
| PFR `passing_bad_throw_pct` | charted bad throws | Not in repo | Null placeholder `pfr_bad_throw` |
| FTN `is_catchable_ball` | charted catchable flag | Not in repo (outside the allowed directory) | Null placeholder `ftn_uncatchable` |
| `research/loss_autopsy/legs_all.jsonl` | placed Kalshi ticket-legs | 422 NFL rows, 266 unique legs, 17 games, Nov 30–Dec 25 | Real-leg shadow rows |
| `CLA-088_scripts/legs_u.jsonl` | Dabble legs | 109 NFL legs, 14 slips, 40 graded | Dabble shadow rows |

PFF `accuracy_percent` is adjusted completion percentage, (completions + drops) / aimed passes. It is not ball-placement charting [C: CLA-127 §2]. The catalog's formula `100 − accuracy_percent` is implemented as `pff_adj_incompletion`.

**Scope.** NFL only. The stat does not exist for NBA, NHL, NCAAB, NCAAF or MLB; legs from those sports get a row with `in_scope: false` and nothing else. No other sport appears.

**Earlier session.** A first session on this brief wrote the prototype, tests and extracts and was cut off before writing the report or a README. This session re-ran every table from source, corrected four in-game labels, replaced one result file that had no saved program, added the ESPN-id join and the timing guard, and wrote the README and this report. Details: `CLA-217_scripts/README.md`, "Checks made in the second session".

---

## 3. Feature definitions (exact)

For a team-game with index `t = season × 100 + week`:

| Name | Definition |
|---|---|
| Expected starter | The team's primary passer (most attempts) in its latest game with index below `t`. Override: a caller-supplied `(game_id, team) → {pid, name, source}` map for an announced or depth-chart starter |
| Window | His last 8 games with ≥ 10 attempts, index below `t`, from the current or previous season |
| `qb_win_att`, `qb_win_games` | Attempts and games in the window |
| `qb_nohist` | 1 if `qb_win_att` < 80. All accuracy fields are then null |
| `qb_inacc8` | −Σ(CPOE × attempts) / (Σattempts + 150). CPOE points; positive = less accurate than expected for throw depth |
| `qb_incomp8` | (Σ(attempts − completions) + 150 × 0.349967) / (Σattempts + 150). The constant is the 2020–2021 league incompletion rate |
| `qb_rawinc8`, `qb_adot8` | Unshrunk incompletion rate; air yards per attempt |
| `qb_acc_bucket` | `accurate` if `qb_inacc8` < c1; `inaccurate` if ≥ c2; else `mid`; `nohist` with no window |
| `qb_worst10` | 1 if `qb_inacc8` ≥ c9 |
| `g_inacc`, `g_nohist` | Game level: mean of the two starters' `qb_inacc8` (null unless both exist); number of starters with no window |
| `pff_adj_incompletion` | `100 − accuracy_percent` from a PFF capture, **only if the capture date is strictly before the game day** |
| `pff_adj_incompletion_shrunk` | (aimed × value + 150 × league mean) / (aimed + 150); league mean 25.5 in the Dec 26 capture [M] |

Cuts are the 33rd, 67th and 90th percentiles of training seasons, frozen from CLA-127 [C]:

| Season | c1 | c2 | c9 |
|---|---:|---:|---:|
| 2022 | −1.711 | 0.174 | 2.035 |
| 2023 | −1.449 | 0.425 | 2.124 |
| 2024 | −1.449 | 0.426 | 2.274 |
| 2025 | −1.512 | 0.340 | 2.159 |
| 2026 | −1.536 | 0.321 | 2.224 |

A season after 2026 reuses the 2026 cuts until `fit_cuts()` is re-run in August.

**Timing rules.** Every window and starter lookup uses index below `t`. The league prior is 2020–2021. Cuts come from earlier seasons. A season-to-date provider file is never attached to a game on or before its capture day; CLA-127 measured that such a join inflates apparent predictive correlation 2.4 to 3.1 times [C].

---

## 4. The prototype

### 4.1 Files (`research/claude_architect/reports/CLA-217_scripts/`)

| File | Content |
|---|---|
| `qb_offtarget_shadow.py` | The module and command-line tool |
| `test_qb_offtarget_shadow.py` | 30 unit tests in 7 classes |
| `tests/fixture_qb_rows.jsonl`, `tests/golden_team_state.jsonl` | 183 real quarterback rows; 5 golden week-16 rows |
| `README.md` | The executed `jq` programs (J1, TS, J2, D1, S1, V1, E1) and field guide |
| `tgp.jsonl` | 3,392 as-of team-game rows, 2021–2026 |
| `team_state_2026w16_w17.jsonl` | 56 upcoming team rows in the `state` schema |
| `shadow_rows_placed_nfl.jsonl` | 266 Kalshi shadow rows |
| `shadow_rows_dabble_nfl.jsonl` | 109 Dabble shadow rows |
| `v1_recv_expected_starter.jsonl` | Walk-forward results, 10 rungs |

### 4.2 Functions

```python
index = PasserIndex(load_weekly_csv(weekly_paths))          # QB rows, by player and team timeline
games = load_games_csv(games_path)                          # kickoff, lines, ESPN id
pff   = load_pff_snapshot(pff_path, capture_date)           # dated; optional
state = team_state_rows(index, games, pff=pff, starters=None, built="2026-12-27")

table = StateTable(state)
rows  = annotate_legs(legs, table, venue="kalshi")          # one row per leg, same order
rows  = annotate_legs(slip, table, venue="dabble")          # 16 in, 16 out
check = audit_check(rows[0])                                # {"pillar","check","status":"PASS",...}
env   = envelope(rows, generated_at, venue="dabble")        # slip_len_ok == (len == 16)

score_rows(rows, prob_key="ask", group_key="qb_acc_bucket") # n, hits, hit_rate, mean_p, gap, brier
promotion_gate(rows, weeks_logged=4)                        # insufficient_sample | fail | pass_real_price_criterion | stop_logging
```

Core of the feature, as written in the module:

```python
hist = [r for r in by_pid[pid] if r["t"] < t and r["s"] >= season - 1 and r["att"] >= 10][-8:]
ha = sum(r["att"] for r in hist)
if ha < 80:
    return nohist_row
inacc  = -sum((r["cpoe"] or 0.0) * r["att"] for r in hist) / (ha + 150.0)
incomp = ((ha - sum(r["cmp"] for r in hist)) + 150.0 * 0.349967341606793) / (ha + 150.0)
bucket = "accurate" if inacc < c1 else "inaccurate" if inacc >= c2 else "mid"
worst10 = int(inacc >= c9)
```

Guarantees enforced in code and tests: `p_shift` is the constant 0.0, `action` is `"none"`, `audit_status` is `"PASS"`, Dabble `slip_action` is `"keep"`, the row count and order equal the input, unknown tickers return a row instead of raising, and `envelope` carries `accepted: false`, `order_ready: false`.

### 4.3 Unit tests

| Class | Tests | What they pin |
|---|---:|---|
| `WindowMath` | 8 | Hand-computed window (300/250 = 1.2), point-in-time guard, under-80 rule, ≥10-attempt and two-season filters, missing CPOE, last-8 cap, bucket boundaries, cut fitting |
| `Timing` | 2 | Eastern offset across the November change; in-game detection on two real placements; date-only stamps |
| `ExpectedStarter` | 2 | Previous-game primary passer; override source; implied team total |
| `TickerParsing` | 4 | Real tickers, `JAX→JAC` and `LA→LAR`, name key, leg family |
| `GoldenRealData` | 4 | Five week-16 team rows and the Dec 21 Mahomes leg against the `jq` output to nine decimals |
| `NeverActs` | 4 | No action on any row, `*PROT` rule flag, Dabble 16-in-16-out, event-id join, same-day PFF refusal |
| `Scoring` | 6 | Hit rate, gap, Brier, filters, clustered standard error (exactly 1/30), gate pass / fail / insufficient / stop |

Run: `python3 -m unittest research/claude_architect/reports/CLA-217_scripts/test_qb_offtarget_shadow.py -v`. The tests were traced by hand and against the `jq` outputs; they have not been run. Treat a first failure as a possible typo.

### 4.4 What "verified" means here [M]

- `jq` program J1 rebuilt the as-of table from source twice; the second run matched the first byte for byte.
- The Mahomes golden row (285 window attempts, `qb_inacc8` −0.36666, `qb_incomp8` 0.35286, bucket `mid`) was recomputed from the test fixture alone.
- The saved shadow rows carry exactly the key sets the Python builds (59 keys for Kalshi, 53 for Dabble, 39 for team state), counted against the code.

---

## 5. Walk-forward evidence

### 5.1 Design

- Chronological expanding folds by season: train on seasons before S, test on S.
- Every feature uses only games before the one predicted; cuts, standardisation and coefficients come from training seasons.
- Add-on test: one coefficient on the standardised feature, fitted on training rows with the baseline score as offset, scored on the test season. ΔBrier = Brier(baseline) − Brier(baseline + feature), in units of 10⁻⁴; positive is better. Standard errors cluster on season-week.
- Legs are scored only where the baseline rates the bet side 0.90 or higher.
- The rungs are model-rated legs, not Kalshi asks. Kalshi NFL prop asks exist only for December 2026 (§5.6).

### 5.2 How the production-knowable feature behaves [M]

Base: 3,300 played team-games, 2021–2026.

| Season | Team-games | Expected = listed starter | Expected starter has no window | Starter changed and the new starter has no window |
|---|---:|---:|---:|---:|
| 2021 | 566 | 87.1% | 6.9% | 34.2% |
| 2022 | 568 | 87.1% | 6.9% | 41.1% |
| 2023 | 570 | 87.5% | 8.1% | 36.6% |
| 2024 | 570 | 84.4% | 5.6% | 33.7% |
| 2025 | 570 | 87.2% | 7.0% | 30.1% |
| 2026 | 456 | 88.8% | 9.2% | 37.3% |

The last column is the share, among games where the starter changed, in which the man who actually started had under 80 window attempts.

| Check | n | Value |
|---|---:|---:|
| Expected-starter `qb_inacc8` → listed starter's game −CPOE (15+ attempts) | 2,927 | r = 0.160 |
| Same, games where the starter did not change | 2,638 | r = 0.157 |
| Same, 2026 only | 394 | r = 0.087 |
| `qb_inacc8` → closing implied team total | 3,062 | r = −0.380 |
| Expected-starter value vs actual-starter value | 2,922 | r = 0.926 |

Game accuracy by bucket, 2022–2026, starts with 15+ attempts:

| Bucket | Starts | Mean CPOE in the game | Incompletion rate |
|---|---:|---:|---:|
| accurate | 753 | +2.63 | 33.7% |
| mid | 832 | +0.51 | 35.1% |
| inaccurate | 827 | −0.31 | 36.1% |
| nohist | 182 | −1.45 | 37.0% |
| worst tenth (`qb_worst10`) | 273 | −2.01 | — |
| not worst tenth | 2,321 | +1.05 | — |

The feature orders quarterbacks correctly. The spread between best and worst bucket is 3 CPOE points and 2.4 points of incompletion rate, and the closing line already moves with it.

### 5.3 Receiver legs with the expected starter [M]

WR/TE player-games, test seasons 2023–2026, baseline = recalibrated CLA-081 rung probability, legs rated 0.90+ on the bet side. Program V1.

| Leg | n | Weeks | Hit rate | Mean p | Brier | Brier + feature | ΔBrier ×10⁴ | t |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| YES 15+ receiving yards | 1,535 | 70 | 94.1% | 93.9% | 0.05591 | 0.05590 | +0.09 | 0.34 |
| YES 25+ receiving yards | 381 | 69 | 92.4% | 91.6% | 0.07040 | 0.07030 | +1.08 | 0.54 |
| YES 2+ receptions | 1,214 | 70 | 94.6% | 94.8% | 0.04997 | 0.05002 | −0.53 | −0.98 |
| YES 3+ receptions | 564 | 69 | 92.0% | 91.6% | 0.07334 | 0.07349 | −1.48 | −1.24 |
| NO 75+ receiving yards | 2,625 | 70 | 94.2% | 94.0% | 0.05450 | 0.05451 | −0.05 | −1.15 |
| NO 100+ receiving yards | 4,945 | 70 | 96.7% | 96.5% | 0.03154 | 0.03152 | +0.15 | 1.03 |
| NO 125+ receiving yards | 6,830 | 70 | 97.5% | 97.6% | 0.02423 | 0.02423 | −0.02 | −0.25 |
| NO 6+ receptions | 2,335 | 70 | 95.5% | 93.9% | 0.04341 | 0.04343 | −0.24 | −1.42 |
| NO 8+ receptions | 5,406 | 70 | 96.5% | 96.4% | 0.03310 | 0.03309 | +0.13 | 0.50 |
| NO 10+ receptions | 7,007 | 70 | 98.3% | 98.0% | 0.01631 | 0.01633 | −0.25 | −0.77 |

Four of ten rungs improve at the point estimate; the largest |t| is 1.42. The baseline is calibrated within 0.8 points on nine rungs; NO 6+ receptions runs 1.6 points over its probability with or without the feature.

Hit rate against mean probability by expected-starter bucket (leg rows pooled across rungs; one player-game can appear on several rungs):

| Bucket | YES floors: n | Hit | Mean p | NO ceilings: n | Hit | Mean p |
|---|---:|---:|---:|---:|---:|---:|
| accurate | 1,356 | 94.1% | 93.6% | 8,443 | 96.8% | 96.5% |
| mid | 1,199 | 92.1% | 93.6% | 8,963 | 97.1% | 96.6% |
| inaccurate | 967 | 95.5% | 93.6% | 9,603 | 96.8% | 96.8% |
| nohist | 172 | 93.1% | 93.5% | 2,139 | 96.5% | 96.9% |
| worst tenth | 303 | 94.0% | 93.6% | 3,485 | 97.2% | 96.9% |
| all | 3,694 | 93.8% | 93.6% | 29,148 | 96.9% | 96.7% |

Floors behind an inaccurate expected starter hit 1.4 points more often than floors behind an accurate one. The worst-tenth flag sits at 94.0% against 93.6% expected. There is no veto here.

### 5.4 Quarterback legs with the expected starter [C: `CLA-127_scripts/q1_qb_legs.jsonl`, re-read today]

2,378 starter-games, 88 weeks, test seasons 2022–2026, 17 rungs (pass yards, completions, pass TDs, interceptions; YES floors and NO ceilings). Baseline: the starter's own last-8 mean of the stat plus the implied team total.

- Expected-starter `qb_inacc8` improved Brier on 3 of 17 rungs at the point estimate, none with t ≥ 1.96.
- It worsened two rungs significantly: YES 16+ completions (ΔBrier −4.90, t −2.53) and NO 28+ completions (−1.18, t −2.89).
- The worst-tenth flag (computed there on the actual starter) improved 2 of 17 rungs, both with t below 0.3.

### 5.5 Tail totals and spreads [C: CLA-127 §6.3]

With closing total and spread as controls, mean quarterback inaccuracy improved none of 11 game-tail classes significantly (best t 0.91) and worsened one (YES Over close−21, t −3.10). Team-total tails: 0 of 5 improved. Not re-run here; the prototype logs `g_inacc` and `g_nohist` on every total and spread leg so the result can be re-checked on real prices.

### 5.6 Real placed Kalshi NFL legs [M]

266 unique legs (ticker and side, earliest placement) from 422 ticket-leg rows, 17 games, Nov 30 to Dec 25. Program J2 for the rows, S1 for the scores.

**Timing first.**

| Group | Legs | Hits | Hit rate |
|---|---:|---:|---:|
| Placed at or after kickoff (timestamp checked) | 42 | 28 | 66.7% |
| Not known to be in-game | 224 | 197 | 87.9% |
| — of which timestamp confirms pre-game | 94 | — | — |
| — of which date-only stamp on game day (unknown) | 130 | — | — |

**Scoreable set A:** graded, not known in-game, ask recorded: 178 legs, 4 games, 3 decision days.

| Cut | Legs | Hits | Hit rate | Mean ask | Hit − ask | Brier |
|---|---:|---:|---:|---:|---:|---:|
| All of A | 178 | 160 | 89.9% | 86.8% | +3.1 | 0.0920 |
| A with timing confirmed pre-game | 74 | 61 | 82.4% | 86.4% | −3.9 | 0.1463 |
| A with ask ≥ 0.90 | 79 | 74 | 93.7% | 92.1% | +1.6 | 0.0592 |
| Family: `*PROT` YES floor | 19 | 13 | 68.4% | 86.5% | −18.1 | 0.2431 |
| Family: NO ceiling | 113 | 105 | 92.9% | 88.0% | +4.9 | 0.0656 |
| Family: tail total / spread | 19 | 18 | 94.7% | 86.1% | +8.6 | 0.0659 |
| Family: YES prop, not protected | 24 | 23 | 95.8% | 82.4% | +13.5 | 0.0672 |
| Family: moneyline | 3 | 1 | 33.3% | 80.7% | −47.3 | 0.4929 |
| Bucket: accurate | 5 | 4 | 80.0% | 71.2% | +8.8 | 0.1810 |
| Bucket: mid | 132 | 120 | 90.9% | 86.8% | +4.1 | 0.0833 |
| Bucket: inaccurate | 34 | 29 | 85.3% | 89.2% | −3.9 | 0.1249 |
| Totals (both starters, no bucket) | 7 | 7 | 100% | 84.4% | +15.6 | 0.0316 |
| Ask ≥ 0.90, mid | 54 | 51 | 94.4% | 92.1% | +2.3 | 0.0527 |
| Ask ≥ 0.90, inaccurate | 23 | 21 | 91.3% | 92.0% | −0.7 | 0.0789 |

- Inaccurate against the rest: −8.1 points of (hit − ask), standard error 6.1 with 3 date clusters (z −1.33) and 5.4 with 4 game clusters (z −1.50). Three or four clusters cannot carry a conclusion in either direction.
- **No placed leg had a worst-tenth or no-history starter** (0 of 266). The gate's flagged group is empty; status `insufficient_sample`.
- Quarterback passing legs not known in-game: 25, 21 hits. All four misses belong to `mid` quarterbacks: Mahomes 150+ and 200+ yards (109 actual), Stafford 1+ TD (0), Darnold 175+ yards (173). The feature would not have warned on any of them.
- **All six `*PROT` floor misses in set A are one game:** New England at Kansas City, Dec 21. Mahomes threw for 109 yards and took his own 150+ and 200+ yard floors and four Kansas City receiver floors with him (Rice 10+ yards, Downs 2+ receptions and 15+ yards, Walker 2+ receptions). His bucket was `mid` (`qb_inacc8` −0.37). The 19 protected floors in set A sit on two games (12 and 7 legs). This is same-game dependence on one quarterback's volume, which the accuracy feature does not see; the class weakness itself is already on record [C: CLA-205, CLA-210].
- Set A is concentrated: 161 of its 178 legs come from two games (LA at Seattle 93, New England at Kansas City 68).

### 5.7 Graded Dabble NFL legs [M]

109 legs on 14 slips, Oct 29 to Dec 17. All 109 joined on the ESPN event id; the fallback date rule chose the same game for all 109. Stat groups: receiving 34, anytime TD 30, defense (sacks) 30, rushing 11, passing 3, rushing-plus-receiving 1.

| Graded cut | Legs | Wins | Win rate | Mean stored p |
|---|---:|---:|---:|---:|
| All graded | 40 | 27 | 67.5% | 73.1% |
| Anytime TD | 26 | 19 | 73.1% | 69.4% |
| Rushing | 8 | 6 | 75.0% | 85.5% |
| Receiving | 6 | 2 | 33.3% | 72.7% |
| Own starter accurate | 12 | 8 | 66.7% | 70.5% |
| Own starter mid | 13 | 9 | 69.2% | 70.7% |
| Own starter inaccurate | 15 | 10 | 66.7% | 77.2% |
| Own starter worst tenth or no history | 3 | 2 | 66.7% | 76.5% |

No graded leg is a passing leg and no sack leg is graded. Win rates are flat across buckets on 40 legs. Nothing to act on; the join works.

### 5.8 What this means for each priority

| Priority | Reading |
|---|---|
| Protected star floors | No change. Floors do not miss more often behind an inaccurate or flagged expected starter (§5.3). The December `*PROT` misses were `mid` quarterbacks (§5.6) |
| Right-tail breakouts | No test passes. The feature shrinks nobody's ceiling beyond what the line implies |
| Tail-total and spread boosters | No change [C]. `g_inacc` and `g_nohist` are logged on every such leg |
| Dabble 16-leg accuracy | No change. Rows annotate; the slip stays exactly 16 legs in the builder's order |
| Combo multiplier efficiency | Not affected: no leg is added, dropped or re-priced |
| Pre-bet and post-mortem audit | This is where the prototype earns its place: a constant-`PASS` context line per leg, the `*PROT` rule flag, and a timing label that separates in-game placements |

---

## 6. Shadow-output schema (`qb_offtarget_v1`, `schema_version` 1)

### 6.1 Team-state row (one per game and team; 39 keys)

| Field | Type | Meaning |
|---|---|---|
| `schema_version`, `feature_set`, `mode`, `state_built` | int, str, `"shadow"`, date | Header |
| `game_id`, `espn_event`, `season`, `week`, `game_type`, `gameday`, `kickoff_et` | str/int | nflverse game id, ESPN event id, kickoff in Eastern time |
| `team`, `opp`, `home` | str, str, 0/1 | nflverse codes |
| `close_spread_home`, `close_total`, `implied_team_total` | float | Positive spread = home favoured |
| `played` | 0/1 | Score present in the games file |
| `starter_id`, `starter_name`, `starter_source`, `state_asof_t` | str, str, `prev_game`/`announced`/`depth_chart`/`none`, int | Who the feature describes and the game that named him |
| `qb_win_att`, `qb_win_games`, `qb_inacc8`, `qb_incomp8`, `qb_rawinc8`, `qb_adot8` | int, int, float or null | §3 |
| `qb_acc_bucket`, `qb_worst10`, `qb_nohist` | str, 0/1, 0/1 | §3 |
| `pff_adj_incompletion`, `pff_aimed`, `pff_adj_incompletion_shrunk`, `provider_capture_ts` | float/int/date or null | Null unless the capture predates the game day |
| `pfr_bad_throw`, `ftn_uncatchable` | null | Reserved; providers are never mixed into one column |
| `p_shift`, `action` | 0.0, `"none"` | Constants |

### 6.2 Kalshi leg row (59 keys)

| Field | Meaning |
|---|---|
| `venue`, `leg_index`, `in_scope`, `shadow_reasons` | `"kalshi"`; index in the input list; false for non-NFL tickers; list of `game_not_in_state`, `team_not_resolved`, `team_state_missing`, `leg_qb_is_not_expected_starter` |
| `decision_ts`, `ticket_id`, `ticker`, `market_ticker`, `leg_ticker`, `side` | Join keys. The three ticker fields hold the same value so any consumer naming works |
| `series`, `stat`, `threshold`, `is_prot` | Parsed from the ticker |
| `prot_rule_ok` | False when a YES player prop is not on a `*PROT` series. Reporting only |
| `leg_family` | `prot_floor`, `yes_unprotected`, `no_ceiling`, `tail_total_spread`, `moneyline` |
| `stat_group` | `qb_passing`, `receiving`, `rushing`, `anytime_td`, `game` |
| `game_id`, `team`, `qb_scope` | `qb_scope` is `self` (the leg's player is the expected starter), `team_expected_starter`, or `game_both` (totals) |
| `starter_is_leg_player`, `opp_qb_acc_bucket`, `g_inacc`, `g_nohist` | Context |
| the 17 quarterback fields of §6.1 | Copied from the team-state row |
| `ask`, `bid`, `mid`, `quote_width`, `p_model`, `p_cal`, `stake_usd` | As supplied by the caller; stake in dollars, 0.0 if absent |
| `placed_in_game`, `placed_in_game_source` | Source is `input`, `derived_from_kickoff`, `derived_from_date` or `unknown` |
| `result`, `actual` | Filled at grading |
| `p_shift`, `action`, `audit_status` | 0.0, `"none"`, `"PASS"` |

### 6.3 Dabble leg row (53 keys for NFL; 21 for other sports)

`venue: "dabble"`, `leg_index`, `slip_id`, `leg_key` (`league|player|stat|side|line`), `event_id`, `player`, `stat`, `line`, `side`, `stat_group`, `game_id`, `team`, `qb_scope` (`team_expected_starter`, or `opp_expected_starter` for sacks and tackles), `join_method` (`event_id` or `first_game_on_or_after_date`), `join_date_rule_agrees`, the 17 quarterback fields for the leg's own team, `opp_qb_acc_bucket`, `opp_qb_worst10`, `opp_qb_nohist`, `p_model`, `p_est`, `market_fair_p`, `stake_usd`, `result`, `actual`, and the constants `slip_action: "keep"`, `p_shift: 0.0`, `action: "none"`, `audit_status: "PASS"`.

### 6.4 File envelope

`{schema_version, feature_set, generated_at, mode: "shadow", accepted: false, order_ready: false, authorization, venue, inputs, n_rows, rows}`; Dabble adds `slip_len` and `slip_len_ok` (true only at exactly 16). The header fields follow `research/live_snipe/shadow.py:54-55`.

### 6.5 How each consumer reads it

Line numbers are as read on 2026-12-27 at about 5:45 AM PT.

| Consumer | Join key | What it may do with the row |
|---|---|---|
| Kalshi parlay builder | `ticker` + `side` | Store the row with the ticket receipt. Pass `ask`, `bid`, `stake_usd`, `decision_ts` and `placed_in_game: false` so later scoring can apply the under-5c width filter [C: CLA-125]. No selection, pricing or rung logic may read it |
| Dabble 16-leg builder (`research/dabble_tracking/build_dabble16_v2.py`, `N_LEGS = 16` at line 79) | `leg_key`, or `leg_index` in slip order | Call `annotate` on the final 16 legs. The builder's own keys (`league`, `player`, `team`, `stat`, `line`, `side`, `event_id`, `p_est`, `market_fair_p`, `model_p`) are read directly. Output is 16 rows in the same order |
| Pre-bet audit (`research/preflight/prebet_audit.py`) | `leg_index`, `ticker` | Append `audit_check(row)`. Its shape matches `Checks.add` (line 170): `pillar` `"availability_context"` (line 1162), `check` `"qb_offtarget_shadow"`, `status` `"PASS"` (line 75), `detail`, `leg_index`, `ticker`. A constant `PASS` cannot change a receipt's verdict |
| Post-mortem | `ticker` + `side`, `decision_ts` | Run `score` weekly on graded rows; read `gate.status` |

---

## 7. Current slate, as an example of the output [M]

Rows for games on Sunday Dec 27, built before kickoff from games through week 15. PFF values come from the Dec 26 capture and are allowed because the game day is later.

| Team | Expected starter | Window att. | `qb_inacc8` | Bucket | Flag | PFF adj. incompletion (aimed) | Implied team total |
|---|---|---:|---:|---|---|---:|---:|
| SF | Brock Purdy | 243 | −4.91 | accurate | | 21.1 (360) | 24.5 |
| PIT | Mason Rudolph | 164 | −3.43 | accurate | | 23.8 (101) | 19.75 |
| TEN | Cam Ward | 278 | −2.58 | accurate | | 20.8 (408) | 24.25 |
| CAR | Bryce Young | 268 | −2.44 | accurate | | 23.7 (430) | 22.75 |
| NYJ | Geno Smith | 220 | −1.49 | mid | | 22.7 (366) | 21.5 |
| CLE | Shedeur Sanders | 219 | −1.34 | mid | | 15.3 (98) | 19.25 |
| DAL | Dak Prescott | 251 | −0.85 | mid | | 25.6 (469) | 26.0 |
| NO | Spencer Rattler | 231 | −0.77 | mid | | 21.2 (85) | 26.0 |
| KC | Patrick Mahomes | 279 | +0.19 | mid | | 22.8 (416) | 22.0 |
| TB | Baker Mayfield | 264 | +0.56 | inaccurate | | 25.3 (300) | 22.25 |
| LAC | Justin Herbert | 230 | +0.60 | inaccurate | | 24.0 (334) | 23.5 |
| ATL | Andy Dalton | 142 | +1.24 | inaccurate | | 32.1 (109) | 19.25 |
| NE | Tommy DeVito | 140 | +1.30 | inaccurate | | 24.1 (133) | 19.0 |
| JAX | Quinn Ewers | 98 | +1.51 | inaccurate | | 53.8 (26) | 29.5 |
| MIA | Malik Willis | 196 | +1.69 | inaccurate | | 31.9 (204) | 19.0 |
| BAL | Jacoby Brissett | 284 | +2.31 | inaccurate | worst tenth | 23.9 (435) | 22.25 |
| LV | Fernando Mendoza | 138 | +3.90 | inaccurate | worst tenth | 26.4 (129) | 27.25 |
| ARI | Carson Beck | 40 | — | nohist | no history | 26.3 (38) | 19.5 |

Three points the table makes about the data:

- **The motivating case.** Anthony Richardson (IND, played Dec 26) carried `qb_inacc8` +2.12 on 88 window attempts: `inaccurate`, just under the worst-tenth cut of 2.224. His PFF figure (31.4% on 86 aimed passes) was withheld for that game because the capture was the same day; it appears on his week-17 row, shrunk to 27.65 against a league 25.5.
- **Twin and PFF can disagree.** Shedeur Sanders is `mid` on the CPOE twin and the most accurate passer in the PFF column (15.3% on 98 aimed). The two are kept in separate columns for that reason.
- **2026 skews inaccurate.** Of the 54 week-16 and week-17 rows with a window, 23 are `inaccurate` (43%) against a design share of 33%. The cuts were fitted on 2021–2025 actual starters. Refit in August (§10, T6).

No action follows from any row. BAL, LV and ARI legs are placed, priced and sized exactly as they would be without this file.

---

## 8. Promotion criteria [P]

All five must hold before the feature may shade a probability or veto a leg.

1. **Dated charted source.** Either two full seasons of weekly PFR bad-throw or FTN catchable files, or at least 8 weekly PFF captures each taken before the games they describe. Each provider stays in its own column.
2. **Walk-forward gain.** Expanding season folds, legs the baseline rates 0.90+: pooled ΔBrier > 0 with season-week-clustered t ≥ 2.0, same sign in at least 3 of 4 test seasons, and in both halves of the test period.
3. **Continuous control.** The gain survives adding the closing implied team total and the player's own last-8 mean as continuous covariates. A tercile contrast alone does not count.
4. **Leak canary.** The same pipeline with a season-to-date value must be reported beside the as-of value. If the as-of gain is under half the leaky gain, treat the result as leak-driven until shown otherwise.
5. **Real prices.** `promotion_gate` returns `pass_real_price_criterion`: at least 200 graded shadow legs with confirmed pre-game timing and quote width under 5c, at least 60 of them flagged (`qb_worst10` or `qb_nohist`), |flagged − unflagged| in (hit − price) of at least 3.0 points, and |z| ≥ 1.96 under both date and game clustering.

**What criterion 5 can detect.** At a 90% hit rate, 60 flagged and 140 unflagged legs give an unclustered standard error of 4.6 points, so the gate passes at minimum sample only on a gap near 9 points. A true 3-point gap needs roughly 400 to 500 flagged legs. December produced none in four weeks. The decision point is the 2027 regular season at the earliest.

**Stop rule.** After 300 flagged legs and 8 logged weeks, if the gap is under 2.0 points, `promotion_gate` returns `stop_logging` and the feature is retired.

**Rollout if all five pass.** First four weeks: audit status `FLAG` at most, never `BLOCK`; veto-only; probability shading capped at 2.0 points; stake change $0.00. A vetoed leg is replaced by a different player's leg of the same family, never by a tighter rung on the same player. Protected Picks stays on, `*PROT` stays mandatory on every YES player prop, and a Dabble slip is refilled to exactly 16 legs.

---

## 9. Verified, not verified, limitations

**Verified [M]**
- The as-of table rebuilds from source identically across two runs.
- Golden values in the unit tests match the `jq` output and an independent recomputation from the fixture.
- Every count, rate, Brier score and t-value in §5 and §7 was printed by a program listed in the README.
- Consumer contract lines in `prebet_audit.py`, `shadow.py` and `build_dabble16_v2.py` were read today.

**Not verified**
- The Python has never run. Parity with the `jq` reference rests on hand-traced tests.
- Whether a `*PROT` twin was listed for each of the 31 unprotected YES legs.
- §5.4 and §5.5 are cited from CLA-127 result files, not re-run.
- Kalshi quote width for ledger legs: the ledger has no bid, so the under-5c filter could not be applied to §5.6.

**Limitations**
- The feature is a twin. It correlates 0.76 to 0.88 with PFF accuracy across 35 quarterbacks [C: CLA-127 §4] and is not charted ball placement.
- The expected-starter rule is wrong in 11% to 16% of team-games, and those are the games where accuracy is least known (§5.2). No announced-starter feed is wired; the override hook is there.
- Real-price evidence is 4 games. The 130 legs with date-only stamps are scored only in the looser set A.
- Rung outcomes in §5.3 overlap across rungs within a player-game; standard errors cluster on week to allow for it, and pooled bucket rows are descriptive.
- Rounding in the PFF fields can differ by one unit in the last place between `jq` and Python on an exact tie.

---

## 10. Tickets [P]

| # | Ticket | Acceptance |
|---|---|---|
| T1 | Run the unit tests under Python 3.8+ and fix any typo | 30 pass; `state --season 2026` equals the 2026 rows of `tgp.jsonl` to nine decimals |
| T2 | Weekly `state` build (after Monday's final; refresh Saturday) | One file per week; `state_asof_t` equals the latest completed week for every team |
| T3 | Kalshi builder writes shadow rows after selection, before placement | Row count equals leg count; `placed_in_game: false`, `bid`, `ask`, `stake_usd` supplied; no code path reads the row for a decision |
| T4 | Dabble builder writes shadow rows for the final slip | `slip_len_ok` true; order unchanged |
| T5 | Pre-bet audit appends `audit_check` | Receipt verdict identical with and without the line |
| T6 | Keep every PFF capture; add PFR weekly advanced passing and FTN charting to the repo data folder; refit cuts each August | Three dated provider columns populated for 2027 |
| T7 | Ledger hygiene | `placed` always a full timestamp; in-game placements labelled at write time |
| T8 | Review the 31 unprotected YES player-prop legs (Dec 14, 17, 25) | Each explained as "no protected twin listed" or logged as a standing-rule breach |
| T9 | Weekly `score` on graded shadow rows | Gate status reported; stop rule honoured |

---

## 11. Reproduction

Everything is in `research/claude_architect/reports/CLA-217_scripts/`. `README.md` holds the seven `jq` programs exactly as run, the input list, the field guide, and the known differences between the `jq` reference and the Python. No file outside that folder and this report was written.
