# CLA-024: NBA lineup synergy and teammate-out redistribution of shots, rebounds and assists (research spec)

Date: 2026-12-26. Author: Claude Architect (Worker 3). Research and specification only.

**Evidence tags:** [V] read in repo files this session. [R] reported by a repo document, not re-run. [C] my hand arithmetic. [H] design proposal or hypothesis. [P] assumed value to be fitted. [U] from memory, not verified.

**What was not done**
- No code was run. Python and DuckDB calls needed approval in this session, so no parquet was opened, no model was fitted and no new benchmark exists. All reference code below is untested.
- Web search was not permitted. Vendor terms, vendor metric definitions and current league reporting rules are not verified.
- No database was opened, no production file was edited, nothing was pushed.

---

## 1. Verdict and recommendation

1. **Build this as a projection input, not as an edge.** Every priced test of teammate-out information that I read found no edge (§2.1). Nothing here places or selects bets.
2. **Estimate redistribution from possession events, not from box-score on/off averages.** Model who takes each shot, rebound and assist *given the ten players on the floor*. Removing a player then moves volume to the others by construction, and team totals stay consistent.
3. **Basketball Index (BBI) and Cleaning the Glass (CtG) cannot do this by themselves.** The local exports are one season-to-date snapshot (2026-12-26) with no teammate-conditional, rebound-share or potential-assist fields (§3.2). Use them as forward-only priors. The redistribution itself comes from local play-by-play (PBP).
4. **Two constraints set the order of work.** Local PBP covers only 2025-26 and 2026-27. The affected cohorts in one season are too small to resolve small end-to-end gains (§7.5), so judge the share model at event level first and backfill PBP if it passes.
5. **One existing defect is worth the owner's attention now.** The paper scanner's allocator passes through at most 5.4 of 30 vacated minutes in the worked case in §2.3.

"Exact" redistribution is achievable only as an accounting identity (§4.6). Individual counts are random, so the model outputs means and distributions.

---

## 2. What the repo already says

### 2.1 Prior tests [R]

| Study | What was tried | Result |
|---|---|---|
| PPA-002 | Pairwise teammate on/off deltas from box scores, summed over outs | Worsened Brier against baseline. On the market residual, no gain over the residual model alone |
| FBQ-172 | Prior-only absence features on main lines | Pooled ΔBrier +0.000001, no edge |
| FBQ-198 | Empirical-Bayes on/off redistribution | Stat RMSE improved in injury-depleted games (PTS 8.15→7.65, n=241; 6.52→6.08, n=326). No edge |
| FBQ-227, FBQ-396, FBQ-525 | Multi-game and primary-creator-out cascades against the close | No edge |
| R21-06 | RotoWire teammate minutes vacated on Kalshi asks | ROI −9.0% [−19.9%, +6.6%] |
| W31 | Point-in-time official OUT flags, top-2 usage teammate | Model-only pseudo-line Brier gain: points +0.00180 [+0.00135, +0.00220], assists +0.00119 [+0.00087, +0.00150]; rebounds and threes not distinguishable from zero. Not promoted |
| `VACATED_USAGE_RESULTS.md` | Ridge "learned" allocation, box-score absence as known | PTS log loss 0.67714→0.67175 with a leaky availability proxy. Treat as an upper bound |

Reading: redistribution is real, it helps projections a little, and prices appear to include it already.

### 2.2 What is new here

In the studies above I found no model that (a) assigns each shot, rebound and assist among the players actually on the floor, (b) enforces team conservation, and (c) takes the OUT set from timestamped official reports. PBP intervals were used before, but for stagger and overlap features (FBQ-658, FBQ-688, FBQ-707). CLA-011 §5.3 proposes a ridge usage-vacancy term; this spec is its detailed replacement for Module C and reuses CLA-003's point-in-time layer.

### 2.3 Defects and traps found while reading

| # | Where | Finding | Consequence | Action |
|---|---|---|---|---|
| F1 [V][C] | `engine/opportunity.py:42-46`, `models/lab/vacated.py:28-32` | Vacated minutes are split in proportion to each survivor's *current* minutes (×2 same position), then clipped at `42 − minutes` with no redistribution of the excess. Only prior rotation players can receive | High-minute starters get the most; deep bench gets nothing | Replace with §4.3 |
| F2 [V] | `research/engine/NEWS_OPP.md` | Fitted pass-through of those allocations is G 0.180, F 0.154, C 0.101 | The allocation explains little of the realized change | Same |
| F3 [V] | `data/nba_factors/summary_slim/401809234.json` | Game dated 2025-10-22; its `injuries` block holds entries dated 2026-10-13 to 2026-10-20 | The block is fetch-time status, not game-time. **Never use it as history** | Deny-list it in the loader |
| F4 [V] | same file | A missed non-final free throw is followed by a "team rebound" row | Counting it inflates rebound opportunities | Parser rule R3 (§5.2) |
| F5 [V] | `fbq658_...py:496-551` | Existing stint parser has no five-on-floor check and no reconciliation to box minutes; an unknown outgoing player is ignored silently | Stint errors would pass unnoticed | Gate G0 (§7.4) |

**Worked case for F1** [C]. A 30-minute starting center is out. Active baselines: starters 34, 34, 33, 32; backup center 18; bench 22, 20, 17 (sum 210). The backup center gets `30 × 36/228 = 4.74` allocated minutes, and after pass-through `0.101 × 4.74 = 0.48`. Because no pass-through exceeds 0.180, all deltas together cannot exceed 5.4 of the 30 minutes. This is the paper scanner; I did not check other consumers.

---

## 3. Data

### 3.1 Local sources

| Source | Content | Use | Limit |
|---|---|---|---|
| `data/nba_factors/summary_slim/*.json` (1,237 files) [V] | 2025-26 PBP: period, clock, type, text, team, athlete ids, substitutions | Stints and events | No 2023-25 PBP locally [R FBQ-662] |
| `data/raw/nba_v2/summary/*.json` (344 files) [V] | 2026-27 PBP | Same | Different JSON layout (handled in `fbq658`) |
| `data/raw/nba_box`, `data/raw/nba_v2/box` | Box scores, starter flag | Labels, reconciliation | Partly archived to Drive |
| `research/freebuff_runs/gh011_work/gh011_injury_snapshots.parquet` [R CLA-003 §1.3] | Official report editions 2023-10-24 to 2026-12-16; 884,284 rows with `report_utc, tip_utc, team, player, status` | Point-in-time OUT set | No injury reason; needs extension past 12-16 |
| `research/availability/snapshots/` | Full official PDFs and ESPN JSON from 2026-12-08 | Forward OUT set | Short history |

FBQ-198, FBQ-227 and FBQ-662 state that no historical status panel exists. CLA-003 and W31 show one does. Those nulls therefore did not test point-in-time status.

### 3.2 Vendor exports [V]

`data/_guardian_paid_feeds/{cleaning_the_glass,bball_index}/2026-12-26/`, captured 2026-12-26T17:25:38Z.

| Export | Relevant columns | Role here |
|---|---|---|
| CtG `players_offensive_overview` (389 rows) | `Usage, PSA, AST%, AST:Usg, TOV%, MIN` | Reconciliation of our PBP-derived usage and AST%; weak prior |
| CtG `players_onoff_efficiency` (389) | On-minus-off `Pts/Poss, eFG%, TOV%, ORB%, FT Rate`, offence and defence | Weak prior on team-volume terms (§4.4). These are team differences, not player shares |
| BBI `offensive_grades` (505) | `off_archetype, role_line, Playmaking Talent, Passing Creation Volume, Overall Shot Creation, Rim Shot Creation, On-Ball Gravity` | Archetype pooling and priors for thin-sample players |
| BBI `defensive_grades` (505) | `Rim Protection, Rim Deterrence, Post Defense, ...` | Opponent term when a starting center is out (exploratory) |
| BBI `lebron` (505) | `LEBRON, O-LEBRON, D-LEBRON, min` | Not used for shares |

**Vendor rules**
- A vendor row is usable only if `captured_at_utc ≤ T`. First eligible slate: 2026-12-27.
- Season-to-date values must **never** be joined to earlier games. Historical folds use archetypes derived internally from prior games (§4.2).
- Traded players: CtG has one row per team stint; BBI has one row with `team = A/B` [R CLA-010 S2].
- Before any recurring capture, the owner should confirm that each vendor's terms allow it [U]. This spec needs no new scraping.

---

## 4. Model

### 4.1 Notation

For game `g`, team, decision time `T` (primary: tip − 30 min; sensitivity: tip − 6 h):

- `O` = set of teammates point-in-time Out; `A` = available players; `L` = the five on the floor.
- `M_i` = minutes. `B` = game length in minutes (48, plus 5 per overtime).

**Cohorts, defined from games before `T` only**

| Cohort | Definition [P thresholds] |
|---|---|
| `BH_OUT` | The team's primary ball-handler is Out: highest `(FGA + 0.44·FTA + TOV + AST)` per on-floor minute over the prior 20 team games, among players averaging ≥ 24 min |
| `C_OUT` | The starting center is Out: listed C with start share ≥ 0.6 over the prior 10 team games. If the team has no listed C, the F or C starter with the highest rebound rate |
| `BOTH` | Both. Reported separately |
| `CONTROL` | Neither, and no rotation teammate Out |

### 4.2 Event-level share model (the core)

Each event is a categorical draw among the eligible players.

**Shot possessions** (FGA, free-throw trip, turnover are fitted as three separate heads):

```
P(i takes it | L) = exp(η_i) / Σ_{k∈L} exp(η_k)

η_i = β_i                                   # player's claim on volume
    + Σ_{j∈L\i} κ[a(i), a(j)]               # archetype synergy
    + Σ_{j∈O}  γ_out[i,j]                   # j inactive for the game
    + Σ_{j∈A\L} γ_off[i,j]                  # j active but off the floor
```

Split `γ_out` from `γ_off` because bench minutes with a resting star are not the same as a game plan without that star. Tie them hierarchically: `γ_out[i,j] ~ N(γ_off[i,j], τ²_Δ)`.

**Rebounds** (live misses only), separately for offensive and defensive:

```
P(team secures the rebound) = team model, §4.4
P(i | team secures) = exp(ρ_i + Σ_{j∈O} γ^r_out[i,j]) / ( exp(c_team) + Σ_{k∈L} exp(ρ_k + ...) )
```

`c_team` is the unassigned team-rebound option.

**Assists** (made field goals only), conditional on scorer `s`:

```
P(j assists | s, L) = exp(α_j + φ[a(j), a(s)]) / D_s
P(unassisted | s, L) = exp(u_s) / D_s
D_s = exp(u_s) + Σ_{l∈L\s} exp(α_l + φ[a(l), a(s)])
```

`u_s` is the scorer's self-creation. It matters when a passer is out: a catch-and-shoot teammate (low `u_s`) loses assisted looks, a self-creator does not.

**Fitting** [H]
- Penalized multinomial likelihood. Gaussian priors: `β, ρ, α, u` centred on position-by-archetype means; `κ, φ, γ` centred on 0.
- `γ[i,j]` pools as `global → archetype pair → player pair`. Choose penalties by prior-month predictive log loss.
- Recency weight `2^(−age_days/H)`, `H ∈ {30, 60, 120, ∞}` [P].
- Archetype `a(i)` for history: k-means (k ∈ {6, 8}) on prior-games assist rate, usage, 3PA share, rim-attempt share, OREB and DREB rates, position. Refit inside each fold.
- Drop garbage time from fitting. Rule [P]: Q4 with margin ≥ 25 (12-9 min left), ≥ 20 (9-6), ≥ 10 (under 6) and two or fewer starters on the floor. This resembles the CtG filter as I recall it [U]; treat it as a tunable switch.

**Limit of the base form.** Without `κ` and `γ`, a softmax redistributes in proportion to existing shares (independence of irrelevant alternatives). The interaction terms exist to test whether real redistribution departs from that.

**Golden example** [C]. Weights `exp(η)`: A 0.32, B 0.24, C 0.18, D 0.14, E 0.12. Replace A with F (0.14). New shares: B 0.2927, C 0.2195, D 0.1707, E 0.1463, F 0.1707. With 88 team FGA, B moving from 34 to 36 minutes goes from 14.96 to 19.32 expected FGA (single-lineup illustration).

### 4.3 Minutes redistribution

```
base_i = recency-weighted minutes (half-life 7 games)
ρ_ij   = weighted share of i's recent games that j missed
V      = Σ_{j∈O} base_j · (1 − mean_i ρ_ij)              # vacancy not already in baselines
a_ij   ∝ exp(w1·same_pos + w2·rank_proximity + w3·backup_of + w4·hist_gain_ij)
Δ_i    = water-fill(V, a, headroom_i = cap_i − base_i)
M_i    = base_i + Δ_i ,   then rescale so Σ_{i∈A} M_i = 240
```

- `A` includes every rostered available player, not only prior rotation players.
- `cap_i` = player's or position's 95th-percentile minutes from prior games [P].
- `backup_of` = shares position and has low on-floor overlap with `j` in prior stints.
- Questionable and Doubtful: mix over play and sit with a probability fitted by status. Do not treat as Out.
- Blowout and foul mixtures belong to CLA-011 Module A. Use its minutes quantile nodes when available.

```python
def water_fill(V, weight, headroom):
    """Allocate V by weight; respect headroom; redistribute excess. Untested."""
    alloc = {i: 0.0 for i in weight}
    open_ids, left = set(weight), float(V)
    while left > 1e-9 and open_ids:
        total = sum(weight[i] for i in open_ids)
        share = {i: left * weight[i] / total for i in open_ids}
        full = {i for i in open_ids if alloc[i] + share[i] >= headroom[i]}
        if not full:
            for i in open_ids:
                alloc[i] += share[i]
            return alloc, 0.0
        for i in full:
            left -= headroom[i] - alloc[i]
            alloc[i] = headroom[i]
        open_ids -= full
    return alloc, left          # non-zero remainder must fail closed
```

**Golden test** [C]. `V = 30`; weights: backup C 0.45, bench 0.10, 0.10, 0.20, four starters 0.0375 each; backup C headroom 12, others ample. Result: 12.000, 3.273, 3.273, 6.545, 1.227 ×4; sum 30.000.

### 4.4 Team volume

A teammate's absence changes the size of the pool, not only its split.

```
log E[V^x_g] = μ^x + off_team + def_opp + home + rest
             + θ^x_BH·1[BH_OUT] + θ^x_C·1[C_OUT] + team-specific deviation (shrunk)
x ∈ {possessions, FGA, FTA, TOV, FG%, assisted share θ_ast, OREB rate, DREB rate}
```

Fit team effects with strong shrinkage. CtG on/off differences may enter only as forward priors.

### 4.5 Composing a player forecast

Expected on-floor share needs a lineup mix. Use a co-occurrence matrix `c_ik = P(k on floor | i on floor)` under `O`, with `Σ_k c_ik = 4`, predicted from prior stints and `M`:

```
σ_i ≈ exp(η_i) / ( exp(η_i) + Σ_{k≠i} c_ik · exp(η_k) )      # mean-field; compare against sampled rotations
E[FGA_i]  = FGA_team · (M_i/48) · σ_i
E[OREB_i] = own_live_misses · (M_i/48) · r^o_i
E[DREB_i] = opp_live_misses · (M_i/48) · r^d_i
E[AST_i]  = (M_i/48) · Σ_{s≠i} E[FGM_s] · c'_is · P(i assists | s)
            where c'_is = P(s on floor | i on floor) / (M_s/48)
```

Then apply proportional fitting so the identities in §4.6 hold.

**Points.** `PTS = 2·FGM2 + 3·FGM3 + FTM`. Keep accuracy on long-window shrunk rates and let it move with volume only through a fitted term: `logit p_i(new) = logit p_i − λ_e·(σ_new − σ_base)`, `λ_e ≥ 0`.

**Distribution.** Simulate jointly per game: minutes nodes, then team volume (negative binomial), then shares as Dirichlet-multinomial with concentration fitted per stat. This gives teammates the correct negative dependence and feeds the Layer 2 simulation in `MODEL_BLUEPRINT.md`. `parlay_correlation_study.md` found teammate correlations small (|φ| ≤ 0.04 [R]), so verify the simulation does not overstate them.

### 4.6 The redistribution matrix and its identities

For stat `x`, absent player `j`, beneficiary `i`, given other outs `S`:

```
R^x[i←j | S] = E[x_i | O = S∪{j}] − E[x_i | O = S]
```

**Identity (must hold to 1e-6):**

```
Σ_{i≠j} R^x[i←j | S]  =  E[x_j | S]  +  ( E[X_team | S∪{j}] − E[X_team | S] )
```

Here `X_team` is the sum over players, so unassigned team rebounds are excluded. In words, teammates gain what `j` vacated plus the change in the team pool. For rebounds, part of a center's share goes to the opponent; that shows up as a negative team term.

**Team constraints**

| Stat | Constraint |
|---|---|
| Minutes | `Σ_i M_i = 240` (regulation) |
| FGA | `Σ_i E[FGA_i] = FGA_team` |
| AST | `Σ_i E[AST_i] = θ_ast · FGM_team ≤ FGM_team` |
| OREB, DREB | player sum + team rebounds = team rebound total ≤ live misses |

**Multiple outs are not additive.** Always evaluate the full `O`. Never sum pairwise entries, which is what PPA-002's features did.

**Attribution of each entry.** Since `E = pool × minutes × share`, report `ln(E1/E0) = ln(pool1/pool0) + ln(M1/M0) + ln(σ1/σ0)`. Use a three-factor Shapley split when a baseline is zero.

### 4.7 Scenario hypotheses to test, not assume [H]

| ID | Scenario | Hypothesis | Falsified if |
|---|---|---|---|
| H1 | `BH_OUT` | Assists concentrate in the next creator more than proportionally | `γ/φ` terms add no event-level log loss |
| H2 | `BH_OUT` | Team assisted share and FGA fall, turnovers rise | `θ_BH` interval covers 0 for all three |
| H3 | `BH_OUT` | Beneficiaries' accuracy drops as usage rises | `λ_e = 0` preferred |
| H4 | `C_OUT` | Backup big takes less than the whole rebound share; wings and the opponent take some | Proportional softmax fits as well |
| H5 | `C_OUT` | Team DREB rate falls | `θ_C` for DREB covers 0 |
| H6 | both | `γ_out ≠ γ_off` | `τ²_Δ` shrinks to 0 |

---

## 5. Schemas

All tables are parquet under `research/freebuff_runs/cla024_work/`.

### 5.1 Tables

```
pbp_events(game_id str, seq int, season str, period int, clock_s float, elapsed_s float,
  team_id str, event str, p1_id str?, p2_id str?, made bool?, is_three bool?,
  ft_index int?, ft_of int?, live_miss bool, home_score int, away_score int, src_file str)

stints(game_id str, stint_id int, team_id str, opp_id str, start_s float, end_s float,
  lineup array<str>[5], opp_lineup array<str>[5], margin_start int, garbage bool,
  fga int, fgm int, fg3a int, fta int, tov int, ast int,
  oreb int, dreb int, own_live_miss int, opp_live_miss int)

pit_availability(game_id str, team_id str, player_id str, decision_ts ts, status str,
  report_utc ts, available_ts ts, edition_age_min float, source str)

redistribution(slate_date_et date, game_id str, decision_ts ts, team_id str,
  out_set array<str>, beneficiary_id str, stat str,
  base_mean f64, cond_mean f64, delta f64, delta_pool f64, delta_minutes f64, delta_share f64,
  param_sd f64, n_events_with_out int, support str,          -- pair | archetype | position
  fit_through date, model_sha str, vendor_snapshot_ts ts?)
```

Keys: `pbp_events (game_id, seq)`; `stints (game_id, team_id, stint_id)`; `redistribution (game_id, decision_ts, team_id, out_set, beneficiary_id, stat)`.

### 5.2 Parser rules

| Rule | Content |
|---|---|
| R1 | Substitution: `ath[0]` enters, `ath[1]` leaves. Starters come from the box score of that (past) game |
| R2 | Order events by sequence, not clock. A substitution between free throws changes the floor for what follows, not for the shooter's trip |
| R3 | `live_miss` is false for a missed free throw with `ft_index < ft_of`, and its team-rebound row is dropped |
| R4 | Offensive fouls appear as a foul row and a turnover row: count one turnover |
| R5 | Assister is `ath[1]` only when the text says "assists". In block rows the second id is the blocker; steals likewise (one example checked; test more) |
| R6 | After every substitution batch each team must have exactly five. If not, try period-start repair from events; otherwise drop that game and log it |

---

## 6. Leak controls

Apply CLA-003 §3.3 (L1-L16). Additional or decisive here:

| Risk | Control |
|---|---|
| Box absence used as "known out" | OUT only from editions with `report_utc + 10 min ≤ T`. Not yet reported means unknown |
| ESPN summary `injuries` block (F3) | Never read |
| Realized lineups or starters of game `g` | Allowed only in the labelled oracle level L1; never in L3 |
| `β, γ, κ`, archetypes, penalties, caps | `fit_through` < test date; stamped in every artifact |
| Vendor season-to-date values | `captured_at_utc ≤ T`; none in historical folds |
| Cohort membership | Prior games and `pit_availability` only |
| UTC date slicing | ET slate date; order by `start_utc` |
| Same-date games | Date-batched updates |
| Excluded dates | 2026-11-28 and 11-29 out of fits and tests |

**Required tests:** (a) poison every row at or after `T` and assert identical features; (b) mutate game `g`'s box and PBP and assert identical L3 forecasts; (c) shuffle OUT labels within team-season and assert the gain disappears.

---

## 7. Walk-forward out-of-sample design

### 7.1 Folds

| Fold | Train | Test | Status |
|---|---|---|---|
| A-CV | 2025-26 games before the test month (from 2025-10) | each month 2026-01 to 2026-04 | All selection |
| A-F3 | monthly expanding | 2026-27 to 2026-12-26 | Diagnostic: season heavily reused |
| B-1 (needs backfill) | 2023-24 | 2024-25, monthly refit | Selection |
| B-2 (needs backfill) | 2023-24 to 2024-25 | 2025-26 | One frozen run; already examined by other work |
| FWD | frozen code, hashes, penalties | from 2027-01-01 | **The only confirmatory sample** |

### 7.2 Three test levels

| Level | Conditions on | Isolates | Metrics |
|---|---|---|---|
| L1 event | realized ten-man lineup (oracle) | share model | multinomial log loss per shot, rebound, assist |
| L2 minutes | point-in-time `O` | minutes allocator | minutes MAE, CRPS, bias by role |
| L3 end to end | information at `T` only | the product | per stat: MAE, CRPS, count log score, ladder Brier and log loss, calibration by band |

L1 alone can never justify promotion. It tells us whether L3 is worth building.

### 7.3 Arms (freeze before running)

| Arm | Description |
|---|---|
| B0 | Served v3 projection (no availability) |
| B1 | `v3_glm_availability` refit on point-in-time editions (CLA-011 E2). **The bar to beat** |
| B2 | Current position allocator (F1) |
| B3 | PPA-002 pair matrix (expected to fail) |
| M1 | §4.3 minutes, unchanged per-minute rates |
| M2 | M1 + softmax shares (`β` only) + team volume |
| M3 | M2 + archetype synergy `κ, φ` |
| M4 | M3 + pair terms `γ_off, γ_out` |
| M5 | M4 + BBI and CtG priors (FWD only) |
| Oracle | realized minutes and lineups; ceiling only, never gate-eligible |

Ladder for L3: PTS 10/15/20/25/30+, REB 4/6/8/10/12+, AST 2/4/6/8/10+, FGA 8/12/16/20+ (diagnostic only), both sides.

### 7.4 Gates

Paired differences, bootstrap B = 2,000 clustered by game and separately by ET date; BH q ≤ 0.05 over every cell tried.

| Gate | Pass condition |
|---|---|
| G0 data | Stint minutes within 1.0 min of box for ≥ 99% of player-games; team FGA, AST, REB sums match box exactly in ≥ 99% of games; dropped games ≤ 2% and listed |
| G1 leakage | §6 tests pass |
| G2 event | M3 or M4 beats M2 on L1 log loss, CI upper < 0, on `BH_OUT ∪ C_OUT` events. If not, ship M2 and drop interactions |
| G3 projection | Best M beats **B1** at L3 on affected cohorts: ΔLL and ΔBrier CI upper < 0 under both clusterings |
| G4 no harm | `CONTROL` cohort ΔLL not worse by more than 0.001 |
| G5 identities | §4.6 holds to 1e-6 on every output row group |
| G6 forward | ≥ 15 ET dates on FWD: G3 direction holds; no 80-95% cell with n ≥ 500 has a gap above 2 pp |
| G7 money (separate) | Real Kalshi asks, exact fee, post-fee ROI CI lower bound > 0, and log loss not worse than the market |

G1-G6 justify replacing a projection input. Only G7 supports any edge claim, and prior results give little reason to expect it to pass.

**Stop rule (run first).** Compute B0 and B1 residuals for `BH_OUT` and `C_OUT`. If `Σ actual / Σ predicted` is within [0.97, 1.03] for every beneficiary role and stat under B1, stop after reporting.

### 7.5 Power [C][H]

Rates: primary creator out in about 13.3% of team-games [R FBQ-396, box-score proxy; point-in-time rates will differ].

- **A-CV test months:** about 1,400 team-games, so about 190 `BH_OUT` team-games, about 1,900 player-games and about 17,000 FGA events.
- **End-to-end ladder Brier:** W31's interval implies a paired SD near 0.047 per player-game. At n = 1,900 the 80%-power minimum detectable effect is about 0.0030, larger than W31's pooled points gain of 0.0018. This assumes a similar SD and ignores extra clustering.
- **Minutes:** the `NEWS_OPP` interval implies a paired SD near 1.25 minutes, so about 0.08 min is detectable.
- **Conclusion:** A-CV can judge L1 and L2. For L3, expect "not resolved" unless the gain on affected players is much larger than the pooled figure, or folds B-1 and B-2 are added.

---

## 8. Tickets for Freebuff / OpenCode

Common rules: write only under `research/freebuff_runs/`; no SQLite, network or production edits unless a ticket says the owner approved it; record `fit_through` and input hashes.

| Order | ID | Priority | Task | Deliverable | Accept when |
|---|---|---|---|---|---|
| 1 | C24-01 | P0 | Stint and event builder from both PBP layouts (§5.2), extending `fbq658.parse_pbp_intervals` | `pbp_events`, `stints`, reconciliation report | G0 |
| 2 | C24-02 | P0 | Point-in-time OUT sets from gh011 editions, ESPN-id crosswalk on (team, name); extend past 2026-12-16 from `research/availability/snapshots` | `pit_availability`, unmatched-name list | ≥ 99% of Out rows for rotation players matched; G1 (a) |
| 3 | C24-03 | P0 | Cohort flags and B0/B1 residual diagnostic (§7.4 stop rule). Share the B1 refit with CLA-011 E2 | Cohort table with n | Verdict: proceed or stop |
| 4 | C24-04 | P1 | Event-level share model, M2 to M4 | L1 table, coefficients, penalties | G2 decided |
| 5 | C24-05 | P1 | `water_fill` minutes allocator | Module and golden test (§4.3) | Golden test passes; L2 beats B2 |
| 6 | C24-06 | P1 | Team volume, composition, proportional fitting, Dirichlet-multinomial simulation | `redistribution` table | G5; G3 and G4 reported |
| 7 | C24-07 | P1 | Report F1-F5 to the owner with the worked case. Do not edit production | Short note in `research/bugs/` | Owner acknowledges |
| 8 | C24-08 | P2 | Backfill 2023-24 and 2024-25 PBP. **Needs owner approval for external fetching and disk** | Slim summaries | G0 on backfill |
| 9 | C24-09 | P2 | Vendor priors (M5) with as-of join and reconciliation of our usage and AST% to CtG. **Owner confirms vendor terms first** | Join code, reconciliation table | Poison test on `captured_at_utc` |
| 10 | C24-10 | P2 | Preregister, freeze the winner, start the FWD ledger from 2027-01-01: cohort, `O`, `decision_ts`, forecast, real ask at `T` | Prereg file and hashes | Committed before the first FWD slate |

Run order matters: C24-03 can stop the project before the expensive work.

**Suggested entry points**

```
cla024_work/build_stints.py   --src summary_slim,nba_v2 --out stints.parquet
cla024_work/build_pit.py      --editions gh011 --decision-offset-min 30
cla024_work/fit_shares.py     --fit-through YYYY-MM-DD --arm M2|M3|M4
cla024_work/eval_walkforward.py --fold A-CV --level L1|L2|L3 --B 2000 --seed 24
```

---

## 9. Risks and open items

- **Markets move with Out news.** A better projection may simply agree with the price. The repo's lag study found no tradeable window in its derived data [R].
- **Late scratches** cannot be predicted at `T`. Gains seen with box-score absence labels will shrink.
- **Thin pairs.** Most `γ[i,j]` will be mostly prior. The `support` column must say so, and consumers should widen uncertainty.
- **Selection.** Out spells cluster by team and opponent strength. Coefficients are predictive associations, not causal effects.
- **Trades and new roles** break `β` continuity. Reset pair terms on a team change.
- **Predicted rotations** are the weakest link between L1 and L3.
- **Unverified:** parquet schema and coverage of the gh011 file, player heights in `data/nba_factors/athletes`, completeness of period-start substitutions in ESPN PBP, vendor terms and definitions.
