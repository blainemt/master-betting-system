# CLA-028: NFL Contract Incentives, Playoff Clinching and Late-Season Starter-Rest Model

**Author:** Claude Architect (Worker 3). **Date:** 2026-12-26 (PT). **Type:** research and spec only. Paper only.

**Evidence labels**
- `[Q]` quoted from a committed artifact. I read it and did not re-run it.
- `[S]` read in source code this session.
- `[H]` hand-tallied or hand-derived this session from `data/raw/nfl_games.csv`. Ticket T1 must reproduce it in code.
- `[K]` general knowledge of NFL rules, not checked against an official source this session.
- `NOT MEASURED` means no estimate exists. Nothing is substituted for it.

---

## 0. Bottom line

1. **No motivation, rest or incentive edge is validated. Wire nothing.** NFL prop legs are also blocked independently by CoS-028 (`nfl_props.exclude_all=true`) `[Q]`.
2. **The earlier NFL motivation test (FBQ-702) does not settle the question.** Its significant player-prop improvements used a same-game leaked feature, and its clinch, lock and elimination flags are wrong under NFL playoff rules (§3).
3. **Do not regress cover rates on "nothing to play for" flags.** Those samples are too small (§7.4). Model the mechanism instead: seed leverage → probability a player sits or is limited → usage → price.
4. **Buffalo is the first live case.** They are 13-2 and need only one more win or tie, or one Jacksonville loss or tie, to lock the AFC #1 seed `[H][K]`. Jacksonville plays at Dallas on Sunday night, Dec 27. The Week 17 lookahead line has Buffalo -15.5 at Miami, and Week 18 vs the Jets has no line yet.
5. **The most urgent work is data capture, not modelling.** Timestamped early lines and pre-game incentive lists for 2026 Weeks 17-18 probably cannot be rebuilt later (ticket T0). The first game affected is BAL@CIN, Thu Dec 31, 20:15 ET.
6. **No player incentive thresholds were found on disk** `[Q: FBQ-702]`. The incentive model below is a design with no data behind it yet.

---

## 1. Scope and limits of this session

| Item | State |
|---|---|
| Python and DuckDB | Refused (approval required). No parquet was read and no model was fitted. |
| Web search | Refused (permission not granted). **No literature review was done and none is cited.** No current injury news or coach statements were checked. |
| SQLite, production code, daemons, git | Not touched. |
| Current standings (§4) | Tallied by hand from 228 completed 2026 games. Check: 226 team wins = 226 team losses, plus 2 ties `[H]`. |

---

## 2. What is already on disk

| Source | Finding | Use here |
|---|---|---|
| FBQ-440 `[Q]` | Week-number proxies only. NFL F1 `late_season_fade_over` ROI -4.60% [-11.23, +1.26]; `very_late_fade_over` -0.81% [-10.56, +8.55]; `late_season_follow_over` -19.12% [-29.84, -8.01]. | Calendar alone does not pay. |
| FBQ-702 `[Q]` | NFL team and prop tests with standings proxies. Status: NO EDGE. | See §3. |
| FBQ-060 and FBQ-080 `[Q]` | `route_proxy_prior` contains same-game `snap_pct`. | Ban it. |
| `engine/matchup/early_clinch.py` `[S]` | In-game prop checkpoint diagnostic. **Unrelated to playoff clinching.** | Name new modules `standings_state` to avoid confusion. |
| NFL code (`nfl_factors`, `scripts/nfl_*`) | A text search for clinch, rest-starter, incentive and Week 17/18 terms found no handling `[S]`. | Nothing to extend. |

**Data usable for this work**

| File | Contents | Limit |
|---|---|---|
| `data/raw/nfl_games.csv` | 1999-2026 scores, spread, total, moneyline, coaches, starting QB id | Lines carry no timestamp. QB id is the *actual* starter, so it is a label, never a pregame feature. |
| `data/raw/nfl_week_2020..2026.csv` | Player-week stats | Season-to-date totals must be cut at the decision time. |
| `data/raw/nfl_v2/snap_counts_2020..2026.csv` | Snap counts | Label for rest; lagged feature only. |
| `data/odds_api_historical/` | Historical odds harvest | NFL coverage for past final weeks was not inspected this session. CLA-026 reported only a Dec 2026 phase-1 pull `[Q]`. |

Week 18 exists only in the 17-game era: 2021-25 gives **80 games** (96 `REG,18` rows minus 16 unplayed 2026 rows) `[H]`.

---

## 3. Audit of FBQ-702 (NFL portion)

Script: `research/freebuff_runs/fbq702_podcast_standings_incentives_motivation_extraction.py`.

| # | Severity | Defect | Evidence `[S]` | Effect |
|---|---|---|---|---|
| A1 | **Critical** | Props variant `P2_regime_role` includes `route_proxy_prior` | Script lines 412 and 444; `fs_nfl_build.py:188` sets it to same-game `snap_pct * team_pass_rate_ewm5` | The F2 gains (receptions dBrier -0.0103 [-0.0134, -0.0073]; receiving yards -0.0053 [-0.0082, -0.0026]) are **contaminated**. They must not be cited as a motivation signal. FBQ-006 had already excluded this column. |
| A2 | High | "Eliminated" ignores division winners | Line 323: 7+ conference teams above the team's maximum | A team that can still win a weak division can be flagged eliminated. |
| A3 | High | "Clinched" ignores division winners | Line 324: at most 6 teams can reach current wins | A weak division winner can bump a team flagged as clinched. |
| A4 | High | "Locked seed" is not a locked seed | Line 325: at most 1 other team can reach own wins, week >= 15 | It only finds near-top records. A team fixed at seed 4 or 7 is missed, so the main rest case is mislabelled. |
| A5 | Low | Ties count as losses | Lines 301-302 | Wrong standings for tied teams. |
| A6 | Medium | Only half-point spread **and** total games kept | Line 507 | 205 of 272 games in the 2025 test fold. |
| A7 | Medium | The output JSON has NFL team rows for F2 only | `nfl_team_results` | One test season. I did not diagnose why F1 is absent. |
| A8 | Medium | `T2`/`T6` add win percentage to the motivation flags | Lines 563-572 | The spread gain (T2 dBrier -0.0229 [-0.0386, -0.0072], BH q=0.117) cannot be attributed to motivation. It also fails the q<=0.05 gate. |

**Calibration cells that look striking** `[Q]`: home cover 76.7% when the *away* team was flagged "nothing to play for" (n=30), and 70.0% in Week 18 (n=30). Approximate Wilson 95% intervals are [59, 88] and [52, 83] `[H]`. These are post-hoc cells from a large family, built on the flags in A2-A4. **Treat them as hypotheses for T3, nothing more.**

---

## 4. 2026 state going into the final weeks

Data: 228 completed games, through the four Week 16 games of Dec 24-25. CIN@IND and WAS@MIN (Dec 26) had no score in the file.

### 4.1 Records `[H]`

| AFC | W-L-T | NFC | W-L-T |
|---|---|---|---|
| BUF | 13-2 | SF | 13-1 |
| DEN | 11-4 | CHI | 12-3 |
| JAX | 10-4 | DET | 11-3 |
| KC, CIN | 9-5 | MIN | 10-4 |
| PIT | 8-5-1 | SEA | 10-5 |
| NE, CLE | 8-6 | NYG | 8-5-1 |
| HOU | 6-9 | CAR | 8-6 |
| LV, NYJ | 5-9 | GB, LA | 8-7 |
| BAL | 4-9-1 | WAS | 6-7-1 |
| IND | 4-10 | DAL, TB | 5-9 |
| TEN | 3-11 | ARI, ATL, NO | 4-10 |
| LAC | 2-12 | PHI | 4-11 |
| MIA | 1-13 | | |

### 4.2 Status from win-total bounds `[H][K]`

These bounds are conservative: they ignore tiebreakers and the fact that rivals play each other. "Not proven" does not mean "not clinched".

| Status | AFC | NFC |
|---|---|---|
| Division clinched | BUF, JAX | SF |
| Playoffs clinched | BUF, JAX | SF, CHI, DET |
| Eliminated | BAL, IND, TEN, LAC, MIA | DAL, PHI, ARI, ATL, NO |
| Alive only on paper (needs a collapse ahead of them) | HOU, LV, NYJ | TB (needs CAR to lose out) |

**Seeds**
- **BUF:** locks #1 with one more win or tie, or one JAX loss or tie (BUF beat DEN head to head).
- **SF:** two wins guarantee #1. After one win, at most one of CHI or DET can still tie them (they meet in Week 17); that tiebreak was not computed. SF plays at KC on Dec 27.

### 4.3 Week 17 watch list

Lines are the undated values in `nfl_games.csv`. Flags describe the state today and will change with Week 16 results.

| Game | Line (favourite) | Flag | Note |
|---|---|---|---|
| BAL@CIN (Thu) | CIN -7 | Mismatch | BAL out, CIN in division race |
| WAS@JAX | JAX -7.5 | Seed only for JAX | WAS alive for the East |
| KC@LAC | KC -7.5 | Mismatch | LAC out |
| NO@ATL | ATL -1.5 (ML near even) | Both out | Evaluation and incentive spot |
| IND@CLE | CLE -6 | Mismatch | |
| NYG@DAL | DAL -2.5 | Mismatch, favourite is the eliminated side | |
| PIT@TEN | PIT -2.5 | Mismatch | |
| BUF@MIA | BUF -15.5 | **Rest risk** if #1 is locked first | |
| PHI@SF | SF -16.5 | **Rest or early-pull risk** | PHI out |
| DET@CHI | CHI -3.5 | Both in; division and seed live | |
| SEA@CAR, LA@TB, DEN@NE, MIN@NYJ, HOU@GB, LV@ARI | | Mixed | Recompute after Week 16 |

**Week 18** (listed Sunday Jan 10; no lines yet): watch NYJ@BUF, SF@ARI, DET@GB, CHI@MIN, TEN@HOU, JAX@IND, NO/TB, ATL/CAR.

---

## 5. Model specification

### 5.1 Layer A: `standings_state` (exact, deterministic)

At decision time `t`, use only games with kickoff + 4 h < `t`.

```
pts_i        = W_i + 0.5*T_i
max_pts_i    = pts_i + games_left_i
p_g          = devigged moneyline if quoted before t, else Phi(spread_g / sigma)   # sigma fit on train seasons
sim k:         y_g ~ Bernoulli(p_g) for every unplayed g; apply NFL tiebreak steps [K]; record seeds
pi_i(s)      = mean_k 1[seed_i,k = s],  s in {1..7, out}
leverage_i   = sum_s v_s * ( pi_i(s | win own game) - pi_i(s | lose own game) )
seed_fixed_i = exactly one seed is reachable over all outcomes
```

- `v_s` prior: `{1:1.00, 2:0.55, 3:0.50, 4:0.45, 5:0.30, 6:0.28, 7:0.25, out:0}`. These are my assumptions, not estimates. Run a sensitivity arm with `v_s` = historical title share by seed, computed on train seasons only.
- **Clinch, elimination and seed-fixed flags must be proven** by enumeration or a SAT/ILP solver. A zero count in Monte Carlo is not proof.
- Tiebreakers that depend on points (strength of victory, net points) get a `tiebreak_unresolved` flag. Never guess them.
- In Week 18, interdependent games usually kick off together `[K]`. Compute leverage from what is knowable at kickoff, not from the other games' results.

### 5.2 Layer B: rest and snap-share model

Three states per player: `OUT` (DNP), `LIMITED` (snap share below 0.6 x own baseline), `FULL`. The 0.6 cut is preregistered; test 0.5 and 0.75 as sensitivity.

```
logit P(not FULL) = a_pos
                  + b1*seed_fixed
                  + b2*(1 - min(1, leverage/L_ref))
                  + b3*eliminated
                  + b4*(age - 27)
                  + b5*questionable_at_t
                  + b6*seed_fixed*is_QB
                  + u_coach + w_coach*seed_fixed,     u, w ~ N(0, tau^2)

logit P(OUT | not FULL) = c_pos + d1*seed_fixed + d2*questionable_at_t + d3*is_QB
share | LIMITED         ~ Beta(a1_pos, b1_pos)
```

- `L_ref` is the median Week 1-14 leverage in the train seasons.
- "Starter" means at least 60% mean snap share over the last 6 played games before `t`.
- **Overrides, in order:** official inactives, then a timestamped coach statement, then the model. Store all three probabilities so each can be graded.
- **Eliminated teams are a separate effect.** Veterans may sit and young players gain usage, so fit `b3 x rookie` and `b3 x age`.

### 5.3 Layer C: propagation to markets

**Team lines**

```
d_margin = SUM_home v_pos(j)*(E[share_j] - base_j)  -  SUM_away v_pos(j)*(E[share_j] - base_j)
margin_hat = margin_early_line + d_margin - d_margin_already_priced
```

- `v_pos` is points over replacement. Fit QB first (QB id gives a long history). Ridge-shrink all other positions toward zero.
- `d_margin_already_priced` is unknown for a single undated line. Set it to 0 **only** for snapshots taken before the clinch or announcement. Otherwise do not price the game.
- Alt spreads and totals come from the drive-level sim in the blueprint, run with the rest states sampled per simulation. **Do not shift a normal curve**: sample backup-QB states as a mixture so the tails widen.

**Player props**

```
P(Y >= x | action) = [ pi_LIM * P(Y>=x|LIM) + pi_FULL * P(Y>=x|FULL) ] / (pi_LIM + pi_FULL)
```

- Keep `OUT` and `LIMITED` separate. Where a DNP voids the bet, `OUT` costs nothing, but a one-series token appearance grades the over as a loss. Verify DNP settlement in each venue's contract rules before pricing.
- Reallocate team targets and carries to backups and hold team volume to the sim total. Backup markets need their own certification.

### 5.4 Layer D: contract-incentive usage

```
r = K - S_t                  # remaining need; S_t = season total known at t
z = r / mu0                  # mu0 = no-incentive projected final-game stat under the same rest state
opportunity rate inside the sim:
  lambda(play) = lambda0 * (1 + beta_bin(z) * 1[Y_so_far < r])
z bins (preregistered): (0,0.5], (0.5,1.0], (1.0,1.5], (1.5,2.5], >2.5
```

- The indicator makes usage fall back once the threshold is met. This allows bunching just above `r` and avoids lifting high alt rungs by the same amount as low ones. That shape is a hypothesis to test.
- Fit `beta_bin` with partial pooling toward 0, separately for receptions/targets, receiving yards, rushing yards, sacks and passing marks.
- Record team-goal qualifiers (for example, "only if the team makes the playoffs") and incentive type. Snap-percentage and games-played bonuses feed Layer B: they can make a token appearance likely.
- A late-season week-17 ledger entry may matter in Week 17 as well as Week 18. Model both.

### 5.5 Pricing guardrails

- Model `p` stays separate from the market price (blueprint Layer 1).
- `edge = p_cal - ask - fee`, with `fee = ceil(0.07*ask*(1-ask)*100)/100` as used in FBQ-702 `[S]`.
- Any leg touching a rest or incentive state is **uncertified** until T5/T6 pass. Until then the only live use is defensive: flag and exclude legs where `pi_OUT + pi_LIM` exceeds 0.10 (my threshold; a risk rule, not an edge).

---

## 6. Schemas (parquet, append-only)

```sql
standings_state(season INT, week INT, decision_ts_utc TIMESTAMP, team VARCHAR,
  w INT, l INT, t INT, games_left INT,
  clinched_playoff BOOL, clinched_div BOOL, eliminated BOOL, seed_fixed BOOL,
  p_seed1 DOUBLE, p_seed2 DOUBLE, p_seed3 DOUBLE, p_seed4 DOUBLE,
  p_seed5 DOUBLE, p_seed6 DOUBLE, p_seed7 DOUBLE, p_out DOUBLE,
  leverage DOUBLE, tiebreak_unresolved BOOL,
  last_game_used_kickoff_utc TIMESTAMP, input_sha256 VARCHAR, code_version VARCHAR)

rest_forecast(game_id VARCHAR, player_id VARCHAR, team VARCHAR, decision_ts_utc TIMESTAMP,
  p_out DOUBLE, p_limited DOUBLE, p_full DOUBLE, exp_share_if_limited DOUBLE, base_share DOUBLE,
  source VARCHAR /* model | coach_statement | inactives */, model_version VARCHAR)

incentive_ledger(season INT, player_id VARCHAR, team VARCHAR, stat VARCHAR, threshold DOUBLE,
  bonus_usd DOUBLE NULL, team_qualifier VARCHAR NULL,
  published_at_utc TIMESTAMP, captured_at_utc TIMESTAMP, source_url VARCHAR,
  source_type VARCHAR /* reporter | contract_db | team */, superseded_by VARCHAR NULL)

line_snapshot(game_id VARCHAR, market VARCHAR, player_id VARCHAR NULL, side VARCHAR, line DOUBLE,
  venue VARCHAR, bid DOUBLE NULL, ask DOUBLE NULL, american_odds INT NULL, captured_at_utc TIMESTAMP)

forecast_log(game_id VARCHAR, market VARCHAR, player_id VARCHAR NULL, side VARCHAR, line DOUBLE,
  decision_ts_utc TIMESTAMP, p_base DOUBLE, p_adj DOUBLE, ask DOUBLE, fee DOUBLE, model_version VARCHAR)
```

Join rule everywhere: `published_at_utc <= decision_ts_utc` and `captured_at_utc <= decision_ts_utc`. Back-filled rows with no provable publication time are excluded. Convert to ET before any date join.

---

## 7. Walk-forward test designs

### 7.1 Folds and decision times
- Expanding by season: train on seasons before `s`, test on `s`.
  - Rest model: snap data from 2020, so test 2021-2025.
  - QB-only rest and team-margin model: `games.csv`, test 2006-2025, with the same code.
  - 2026 Weeks 16-18: **prospective**, frozen before each kickoff, never used for tuning.
- Decision times: `T_early` (when the lookahead or opener is captured), `T_fri` (after final injury report), `T_inactives` (90 minutes before kickoff).

### 7.2 Tests

| ID | Question | Baseline | Metric | Pass gate |
|---|---|---|---|---|
| H1 | Can standings predict who sits? | Position base rate + injury status | Log loss, Brier, calibration of `p_out`, `p_limited` | Lower log loss in at least 4 of 5 seasons and pooled CI below 0 |
| H2 | Does rest probability predict line movement? | No movement | `(close - early) = g0 + g1*d_margin`; CLV in points | g1 CI above 0, positive mean CLV |
| H3 | Does it beat the close? | Devigged closing price | dBrier, dLogLoss, post-fee ROI | CI and BH q <= 0.05 |
| H4 | Do adjusted props beat the unadjusted model and the market? | Same sim without Layer B | Alt-rung log loss, tail calibration | Blueprint gate: Wilson lower bound >= claimed p - 2pp |
| H5 | Do published incentives shift usage? | Same player, same rest state, no incentive | `mean(1[Y>=r] - p0(r))`; targets and carries residual | Positive, survives placebo tests |
| H6 | Is there bunching above thresholds? | Placebo thresholds with no contract | `P(S in [K,K+d)) - P(S in [K-d,K))` | Exceeds placebo distribution |

H2 is the most likely route to value: news may be priced by the close, so test the early window first. That is a hypothesis, not a finding.

- **Uncertainty:** bootstrap clustered by game and by season-week (players also clustered by player for H5/H6).
- **Multiplicity:** register every variant in advance and apply BH and Holm across the whole family.
- **Promotion:** historical book proxies can support a calibration fix only. EDGE needs real asks on a forward sample.

### 7.3 Leakage controls (each needs an automated test)
1. Same-game `snap_pct`, `route_proxy*`, `f_route` and actual starting QB are never features.
2. Standings use only games finished before `t`. Test: shuffling later results leaves features unchanged.
3. Coach effects and `v_pos` are fitted on earlier seasons only.
4. Injury status uses the version published before `t`. A file with no publication time is not usable for historical folds.
5. A closing line is never treated as an early price.
6. **Incentive survivorship:** never build the ledger from "who earned their bonus" recaps. That selects on the outcome. Use only lists published before kickoff, including those that failed.
7. DNP rows: score `p_out` in H1 and drop them from conditional prop scoring, as the venue settles them.

### 7.4 Sample size
Approximate n for 80% power, two-sided 5%, independent observations `[H]`:

| Effect | n needed |
|---|---|
| 5 pp cover-rate shift | about 780 games |
| 10 pp cover-rate or hit-rate shift | about 200 |
| 3-point margin shift (assumed residual SD 13.5) | about 160 games |
| 5-point margin shift | about 60 games |

With only 80 Week 18 games in 2021-25, seed-locked team spots are a small fraction of an already small set (count NOT MEASURED; T1 produces it). Multiple testing raises the needed n further. Player-level H1 has far more rows, but they cluster by team-game, so effective n is much smaller than the row count.

---

## 8. Implementation tickets

New code goes under `research/`. No production wiring.

| Pri | ID | Owner | Task | Done when |
|---|---|---|---|---|
| **P0, before Dec 31** | T0 | OpenCode | Forward capture for Weeks 17-18: timestamped line snapshots (spread, total, alt, props) before and after each clinch event; incentive ledger from pre-game public sources; coach rest statements. Freeze a hash before each kickoff. | Every Week 17 game has an early snapshot; every ledger row has URL and publication time |
| **P0** | T0b | Freebuff | After JAX@DAL (Dec 27), recompute §4 and publish a defensive rest-risk list (BUF, SF, then others). | List dated before Week 17 kickoff |
| **P1** | T1 | OpenCode | `standings_state` engine with proven flags and seed probabilities, 1999-2026 | Reproduces final seeds for every past season; reproduces §4 exactly or explains each difference; unit tests for A2-A5 cases |
| **P1** | T2 | Freebuff | Re-run FBQ-702 NFL with `route_proxy_prior` removed and T1 flags; report F1 and F2 | New JSON with both folds; MASTER_FINDINGS correction noting A1 |
| **P2** | T3 | Freebuff | Label rest from snaps (2020-25) and QB changes (1999-2025); count spots by state; descriptive margin and total residuals | Table of n by state and season, with CIs |
| **P2** | T4 | OpenCode | Layer B hierarchical model and H1 walk-forward | H1 gate evaluated; calibration plot |
| **P3** | T5 | Freebuff | H2/H3 using whatever historical early and close NFL lines exist (inventory the Odds API harvest first) | Coverage report, then tests, or "untestable" stated plainly |
| **P3** | T6 | OpenCode + Freebuff | Layer C sim mixture and H4 | Out-of-sample certified-bucket file, or NO EDGE |
| **P4** | T7 | Freebuff | Back-fill 2021-25 incentive ledger from dated pre-game sources; run H5/H6 | Exclusion log for undated rows; placebo results |

**Order:** T0 first because it expires. T1 blocks T2-T6. T7 can run independently once sources are approved.

---

## 9. Open questions

1. Is web access or a paid contract database approved for the incentive ledger? Without it, Layer D stays empty.
2. How do Kalshi, Dabble and each book settle a player prop on a DNP or a single snap? This changes the sign of the value in some spots.
3. Do historical NFL opening lines exist in the Odds API harvest? If not, H2 can only be tested prospectively, over several seasons.
