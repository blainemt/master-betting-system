# CLA-030: NHL rink bias, score effects, empty net and PP1 pair correlation

**Worker:** Claude Architect (Worker 5). **Date:** 2026-12-26. **Type:** research and specification only.

## 0. What this report is and is not

- **No new empirical estimate was computed.** Python/DuckDB execution and web search were not permitted in this session. No parquet or database was read.
- Numbers come from repo code, study reports and file listings, or are arithmetic labelled **[derived]**. Literature values come from the repo's verified register (`research/library/FACTORS_NHL_EFFECTS.md`) and were not re-fetched.
- `CLA-030_scripts/q00_inventory.py` (next to this report) was written but **never run**.
- Nothing outside `research/claude_architect/reports/` was changed.

## 1. Verdict

| Component | Expected use | Standalone edge? | Priority |
|---|---|---|---|
| Rink SOG recording bias | Calibration input to SOG means | Unlikely: published SOG factors are small (§3) and near the fee | P0 cheap kill test, then P1 |
| Score effects | Part of a coherent game simulator | No evidence; market probably prices pregame expectation | P1 |
| Trailing-team empty net | Puck-line, total and multi-point tails | Unproven; large structural effect on tails | **P1, best modelling value** |
| PP1 pair correlation | Joint pricing and exposure control | Cannot be certified without combo quotes; prior studies say NO EDGE | P1 as risk control |

**Recommendation:** run the two P0 items first (data repair, then the rink-slope kill test). Build the empty-net and pair models as *coherence and risk* tools. Do not fund any of this as an alpha source until it beats the vig-free market on a sealed forward window.

## 2. What the repo already knows (do not re-run blindly)

| Study | Result | Implication here |
|---|---|---|
| FBQ-101, same-PP-unit pairs | Low-hazard-survival tercile residual corr 0.110 same-unit vs 0.040 other-unit; joint/product 1.159; proxy ROI −6.1% (CI −10.4 to −1.4%); no Holm survivor | Dependence exists; no price edge shown |
| FBQ-101 by season | 2026-27 same-unit joint/product 0.99–1.11 vs other-unit 1.08–1.14 | Same-unit ratio advantage did not show in 2026-27 |
| FBQ-119, lower-tail copula | Lower-tail dependence 0.000 in both groups; NO EDGE | Do not add tail-dependence parameters |
| FBQ-158 | Same-player points+SOG ratio 1.148; PP1 teammate test impossible (`pp_unit_prior` max 0.133) | Audit that field before reuse |
| FBQ-003, same-game NO stacks | Teammate pair lift 0.3–1.1%, not significant; opponents 0.998 | Pair effects are small outside top units |
| FBQ-015 | NHL same-team NO+NO residual corr +0.060, not blowout-specific | Do not condition pair rho on blowout |
| GH-007 | Same player points×SOG: Gaussian rho ≈0.25; log loss 0.521 → 0.511 vs product; INCONCLUSIVE | Same-player dependence is the large one |
| PPA-004, FBQ-207 | TOI/Corsi/PP1/penalty/pace features add nothing over market | Test against market first |
| FBQ-126, FBQ-127 | NB2 dispersion and opponent suppression: NO EDGE (FBQ-126 Brier 0.2484 vs market 0.2446) | Same |
| nhl_factors G/P series | No factor passed significance plus profit gates; combined SOG/points models worse than market | Same |
| CoS-051 empty net, 2026-27 | 33.3% of games had an ENG; favourite +1.5 hit 80.7% vs 85.1% with ENGs removed; 19 of 84 losses were ENG-only | Spread tails need an explicit EN state |
| CoS-065 | EN/pulled goalie decisive in 12.8% of real prop busts | Same for props |

**Caveat on "ENGs removed":** deleting ENGs is not the "no pull" counterfactual. Pulling also creates trailing-team goals, ties and overtime.

## 3. Is rink bias large enough to matter? **[derived]**

For a Poisson count with mean λ and half-integer line L, ∂P(X>L)/∂ln λ = λ·P(X=⌊L⌋).

At λ=2.5, L=2.5 this is 0.641. So:

| Rink factor | Change in P(over 2.5) |
|---|---|
| 1.030 (FLA, published 2007-13) | +1.9 pp |
| 0.955 (STL, published 2007-13) | about −2.9 pp |

The Kalshi taker fee 0.07·q(1−q) is 1.75 pp at q=0.5, before spread. A rink factor is therefore tradeable only if the market ignores it almost completely **and** it is around 5% or more. The persistent published SHOT factors are all inside 4.5% (that study's SHOT excludes goals, unlike a sportsbook SOG line), and they are too old to use as current constants. Hits, blocks, giveaways and takeaways have far larger venue effects (e.g. MTL blocks 1.271, N.J 0.541), so if those prop markets exist at usable prices they are the better target.

## 4. Audit of existing code (read, not executed)

### 4.1 `rink_factor` is biased
`models/nhl_r2/features.py:170-174` (same construction in `models/nhl_situ/features.py:92-98`) computes:

`rink = (SOG_both_at_v + 600) / (Σ_club n_club,v · mean SOG_for_club outside v + 600)`

1. **Home-ice leak into "rink".** The home club's expectation uses only its road games. With equal teams and home SOG uplift h, the unshrunk ratio is (2+h)/(2+h/2) ≈ 1+h/4 with no scorer bias at all **[derived]**. For illustrative h of 4–7% that is +1.0 to +1.8%, the same size as the effect sought. Heterogeneity in team home/road splits is also assigned to the arena.
2. **Home-team style leak.** Visitors' expectation ignores who they are playing. A home team that suppresses shots makes its building look like an under-counter.
3. **No season decay.** A scorer-crew change is averaged away.
4. **All strengths, including empty net.** Score and pull mix load into the factor.

### 4.2 `models/nhl_r2/pbp.py` cannot support this brief

| Line | Behaviour | Consequence |
|---|---|---|
| 25-31 | Any absent goalie maps to `empty` | Pulled-for, pulled-against and delayed penalty are merged |
| 48 | Shifts for non-skaters dropped | Goalie exit times, the exact pull time, are lost |
| 59-68 | `situationCode` held forward between events | Pull and penalty boundaries are only as precise as the next event |
| 77, 82 | `pp_unit_seconds` counts only 5v4 and 5v3 | 4v3 omitted |
| 83-85 | Shared TOI accumulated only at 5v5 | **No PP co-TOI, so PP1 pairs cannot be built** |
| whole file | No score state | No score effects |
| 126 | Returns empty frames if the raw file is missing, even when a cached parse exists | See 4.3 |

### 4.3 Silent data loss hazard (P0)
`data/raw/nhl_pbp/` now holds only `ARCHIVED_TO_DRIVE.md` (4,084 games offloaded per the archive manifest), while `data/projection_cache/nhl_r2/` still has 4,086 entries. Because of line 126, a rebuild today would mark every game `has_pbp=False` without raising.

### 4.4 Correlation artifact
`data/parlay_corr_v1.json` (through 2026-10-20), NHL:

| Type | rho | lift | lift 95% CI |
|---|---|---|---|
| Same player, different stat (SP) | 0.223 | 1.062 | 1.008–1.115 |
| Teammates, same stat (TM-S) | 0.105 | 0.986 | 0.943–1.029 |
| Opponents, same stat (OP-S) | −0.019 | 0.897 | 0.853–0.941 |
| Opponents, different stat (OP-D) | 0.001 | 0.915 | 0.871–0.959 |

`parlay_lab/dependence.py:123-128` defines lift as Σyz/Σpq using **model** marginals. Near-zero rho with lift near 0.90 shows the Platt marginals over-predict, so lift mixes calibration with dependence. `engine/sim.py` uses rho, so pricing is not affected by this; anyone reading lift as a correlation multiplier would be. TM-S also pools all teammates with no line or PP-unit split.

The same trap applies to FBQ-101's other-unit ratios of 1.10–1.14: a 2.5 pp under-bias on two legs at 0.55 alone gives (0.575/0.55)² = 1.093 **[derived]**. Always compare same-unit against an other-unit placebo, not against 1.

### 4.5 Minor
`features.py` updates league priors after each start-time batch, so a later game the same night can include an unfinished earlier game in pooled priors. Team and player state are unaffected. Use a strict date cutoff in new work.

## 5. Data inventory and eligibility

| Source | On disk | Usable for | Limits |
|---|---|---|---|
| NHL PBP 2023-24 to 2026-27 | Archived to Drive; parsed cache local | Walk-forward history after restore | Cache lacks score state and EN direction |
| NHL PBP 2026-27 | `research/nhl/cos050_cos051_2026-12-22/phys/pbp/`, 600 games to Dec 22 | Parser development | One partial season |
| HTML shift reports | 550 games (`research/nhl/cos058_2026-12-23/raw/html/`) | Exact shifts, goalie pulls | Older seasons not cached |
| `shiftcharts` API | 272 of 550 games returned empty (CoS-061) | Secondary only | Do not rely on it |
| Evolving-Hockey | **One snapshot, 2026-12-26**: skater GAR (759 rows), goalie GAR (77), EV RAPM (755); 748/748 skaters crosswalked | Priors for slates **≥ 2026-12-27** | No backtest use; no lines/pairs, PP RAPM, rink or game logs; no goalie GSAx column |
| Contract panel | `fs_nhl_contracts_features.parquet`, 14,298 main points+SOG lines; 5,830 SOG modal contracts (nhl_factors) | Market benchmark | Book proxy prices; seasons heavily re-used |
| Odds API historical NHL | 85 game snapshots (file names 2026-12-15 to 12-23), 65 open + 65 close event files | Recent line context | Markets not inspected; about ten days, not a multi-season panel |
| Kalshi forward | Dec 1-15 file has points, no SOG (FBQ-101) | Points forward check | No historical combo quotes |

EH values are season-to-date and vendor-adjusted. Join only through `as_of_join_helper.asof_join`.

## 6. Model specification

Indices: game g, date D, season y, venue v, shooting team a, defending team b, player i.

**Global as-of rule:** every parameter and feature for a game on date D is fitted on games with date < D. In-game covariates (score, strength, TOI) may be used to *fit* past games but never as inputs for the target game.

### 6.1 Rink bias: two-part model

Recorded SOG = unblocked attempts × on-target share. Scorer judgement mostly affects the second factor, while team style mostly affects the first, so estimate them separately.

**Volume** (unblocked attempts U, per team-game, excluding empty-net time):

U_gab ~ NB(μ, k_U)
log μ = log T_g + Σ_s ω_s·(τ_gas/T_g) + α_ay + δ_by + η·home + ρᵁ_vy

**Classification** (SOG S among U):

S_gab ~ BetaBinomial(U_gab, c, φ)
logit c = α'_ay + δ'_by + η'·home + κ_vy

τ_gas is time in score/strength state s. Venue effects evolve as:

θ_vy = ψ·θ_v,y−1 + ε, ε ~ N(0, σ²_θ), for θ ∈ {ρᵁ, κ}

with Σ_v θ_vy = 0, and ψ reset to 0 on a new arena or a documented scorer change. Within a season, update daily with the same prior.

**Identification limit:** a team-specific home advantage is confounded with its venue. Separation rests on multi-season persistence, roster/coach turnover and the zero-mean prior. The classification part is less exposed than volume. Report both and flag any venue whose estimate flips when the home team's head coach changes.

**Forecast:** predict the *recorded* statistic, because that is what settles the contract.

E[SOG_i | g] = Σ_s E[τ_is] · r_is(neutral) · M_opp · exp(ρᵁ_vy) · c_i(v)/c_i(neutral)

with logit c_i(v) = logit c_i(neutral) + κ_vy. When building player skill r_is from history, first divide each past game by that game's as-of venue factor.

**Validity checks:** goals by venue as a negative control (goals are not scorer judgement); split-half and year-to-year correlation of κ; posterior probability that |exp effect − 1| > 2%.

### 6.2 Score effects

Segment each game at every goal, penalty, goalie change and period boundary. For segment j:

SOG_ja ~ Poisson(e_j · λ_ja)
log λ_ja = base_a,strength + def_b,strength + γ[score∈{≤−3,−2,−1,0,+1,+2,≥+3}, period, home] + ρ_v

- Estimate γ on your own data. McCurdy's published weights are equalisation weights on counts; the repo register warns they must not be used as rate multipliers.
- Player usage by state, with shrinkage: share_is = (t_is + κ·share_i) / (T_s + κ), where t_is is the player's seconds in state s, T_s the team's, share_i the player's overall share and κ a seconds pseudo-count fitted on train folds.
- Pregame state occupancy comes from the simulator in 6.3, calibrated to pregame moneyline and total. Never use the realised score path.

### 6.3 Game simulator with trailing-team empty net

State: (seconds left t, home score difference d, strength, home/away goalie out). Step Δ = 5–10 s, regulation then OT/SO.

**Pull hazard** for the trailing side, when d ≠ 0 in period 3:

logit h_pull(t,d) = β_|d| + f_|d|(t) + u_coach, |d| ∈ {1,2,3+}

with f a spline on time remaining and u_coach shrunk to zero and time-decayed. Goalie returns after a goal or per a return hazard. Delayed-penalty pulls are a separate state (spell under 20 s ending at a whistle or penalty, the CoS-061 rule).

**Scoring hazards** while pulled: λ_EN,attack and λ_EN,defend, each with team random effects heavily shrunk to league. Weak priors only, from Beaudoin and Swartz 2007-08 (road goalie out: road one goal per 8.5 min, home one per 3.1 min). Pull behaviour has changed since, so refit.

**Calibration:** solve team base rates so simulated regulation-plus-OT moneyline and total match the vig-free pregame market. Empty-net goals are produced *inside* the path. Never add them on top of a finished Poisson score.

**Outputs:** margin PMF, total PMF, E[τ_is] per player (including 6v5 and versus-empty time), and per-simulation team goals and SOG for joint pricing.

**Player EN exposure:** share of 6v5 seconds and share of defending-empty-net seconds over prior games, shrunk toward the unit's EV share.

### 6.4 PP1 and linemate pairs: common-shock thinning

**Points.** Each team goal independently gives: both i and j a point (probability c), only i, only j, or neither. π_i and π_j are each player's total point probability per team goal. For team goals G ~ Poisson(Λ):

P(X_i=0) = exp(−Λπ_i)
P(X_i=0, X_j=0) = P(X_i=0)·P(X_j=0)·exp(Λc)

With gamma-mixed Λ (shape k):

P(X_i=0) = (1+Λπ_i/k)^−k
P(X_i=0, X_j=0) = (1+Λ(π_i+π_j−c)/k)^−k

Any other threshold: condition on G, take the multinomial over the four cells, sum. In the simulator, apply the cells goal by goal and use separate (π, c) for EV, PP and EN goals.

**Estimating the cells.** Over prior team goals with both players dressed:

π̂_cell = (n_cell + κ·π⁰_cell,role) / (N_goals + κ)

with role ∈ {PP1+same line, PP1 different line, same line not PP1, other teammates}. PP1 membership = projected pre-puck-drop unit (timestamped capture); for history, top five by PP share over the previous 10 games.

**SOG.** Teammates cannot share a shot. If team SOG S ~ NB(μ, k) and players take independent thinned shares s_i, s_j:

Var X_i = s_i·μ + s_i²·μ²/k
Cov(X_i,X_j) = s_i·s_j·μ²/k

Illustrative only (μ=29, k=30, s=0.12): correlation ≈0.10 **[derived]**. Shared PP-time shocks add to this; competition for shots within a shift subtracts. The simulator should draw PP opportunities and a multinomial shot allocation so both arise from structure.

**Fallback** where no structure applies, Gaussian copula:

P(X≥a, Y≥b) = 1 − F_X(a−1) − F_Y(b−1) + Φ₂(Φ⁻¹F_X(a−1), Φ⁻¹F_Y(b−1); ρ_role)

Shrink ρ_role to the pooled TM-S value. Feed the engine through the existing PSD projection. Simulation supplies dependence only; **keep marginals pinned to the calibrated or market marginals** (copula of the simulated draws over served marginals).

## 7. Table schemas

All tables are parquet under `research/matchup_features/cla030/`. Times are UTC.

| Table | Grain / key | Columns |
|---|---|---|
| `events` | (game_id, sort_order) | game_date, season, venue_id, period, t_sec, type, owner_team_id, shooter_id, assist1_id, assist2_id, blocker_id, goalie_in_net_id (null = empty), situation_code, score_home_before, score_away_before |
| `shifts` | (game_id, player_id, period, start_s) | team_id, end_s, is_goalie, source ∈ {html, api} |
| `stints` | (game_id, start_s) | end_s, dur_s, period, home_skaters, away_skaters, home_goalie_in, away_goalie_in, delayed_penalty, score_diff_home, home_ids[], away_ids[] |
| `team_game_state` | (game_id, team_id, state) | game_date, season, opp_id, is_home, venue_id, sec, unblocked_att, sog, goals |
| `venue_effect_asof` | (as_of_date, venue_id, component) | mean, sd, n_games, model_version, data_max_date |
| `player_state_asof` | (as_of_date, player_id, state) | toi_share, sog_per60, attempts_per60, n_sec |
| `pair_asof` | (as_of_date, player_i, player_j) | role, n_goals, pi_i, pi_j, c_both, co_toi_ev_s, co_toi_pp_s |
| `forecast_log` | (forecast_ts, market_id, side) | game_id, player_id, line, p_model, p_incumbent, p_market_vigfree, ask, book, quote_ts, model_version, inputs_hash |

`data_max_date < as_of_date` is a hard assertion on every `_asof` row.

Venue summary sketch (**not executed**; descriptive, not the model):

```sql
SELECT t.venue_id, t.season,
       SUM(t.sog) * 1.0 / NULLIF(SUM(t.unblocked_att), 0) AS on_target_share,
       COUNT(DISTINCT t.game_id) AS games
FROM read_parquet('team_game_state.parquet') t
WHERE t.state LIKE 'ev_%' AND t.game_date < $as_of
GROUP BY ALL;
```

## 8. Leak-free walk-forward design

### 8.1 Folds

| Fold | Hyperparameters fitted on | Test | Status |
|---|---|---|---|
| F1 | 2023-24 | 2024-25 | Exposed; development |
| F2 | 2023-24 to 2024-25 | 2025-26 | Exposed; development |
| F3 | 2023-24 to 2025-26 | 2026-27 to Dec 26 | Exposed; development |
| **F4** | Frozen at registration | From first slate after registration (≥2026-12-27) | **Only confirmatory evidence** |

State estimates update daily inside a test season using prior dates only. No `game_id` or date crosses train and test.

### 8.2 Leakage tests (must pass before any score is read)
1. **Future scramble:** corrupt every record dated ≥ D; forecasts for D are bit-identical.
2. **Column allowlist:** no target-game TOI, score, strength, lineup-actual or shot column reaches the forecast.
3. **Timestamps:** lines, goalie, injury and quote captures all precede puck drop. A final-TOI goalie is not a confirmed starter.
4. **EH:** `as_of_date < slate` and capture ≤ decision time.
5. **Missing input raises**; it is never filled with zero (guards 4.3).

### 8.3 Baselines, in order
Vig-free market at decision time; incumbent served model; market plus intercept (absorbs the known NHL under-bias so it is not credited to rink or script).

### 8.4 Primary endpoints (pre-register these four only)

| ID | Test | Pass condition |
|---|---|---|
| H1 rink | logit P(y)=logit p_mkt + α + β·[logit p_rinkadj − logit p_neutral], pooled over SOG | β>0, CI excluding 0 |
| H2 pairs | Joint log loss on same-unit pairs vs (a) independence, (b) current TM-S rho 0.105 | CI of difference below 0 against **both** |
| H3 empty net | Log loss on margin ≥2 and total-over events vs market-calibrated Poisson without EN state | CI below 0 |
| H4 script | SOG count CRPS: simulator state exposure vs incumbent | CI below 0 |

Inference: cluster bootstrap by game and by date (B≥2000, report the wider), Holm across the four, BH for exploratory slices. Secondary: calibration slope and intercept, ECE, reliability by line and price band.

**Two separate verdicts.** *Accuracy fix:* passes its endpoint on F4. *Edge:* additionally positive post-fee ROI on real executable asks, CI lower bound >0, at least 14 distinct dates. Proxy prices can never earn an edge verdict.

### 8.5 Power for H1 **[derived]**
β=1 means the market ignores rink entirely; β=0 means fully priced. SE(β) ≈ 0.5/(sd_x·√(n/1.2)), sd_x ≈ 0.64·sd_rink, design effect 1.2 assumed, two-sided 5%, true β=1.

| sd of rink factor | n=5,800 (current SOG panel) | n=70,000 (backfill) |
|---|---|---|
| 1.0% | 14% | 87% |
| 1.5% | 27% | >99% |
| 2.0% | 43% | >99% |
| 3.0% | 76% | >99% |

So a null on the current panel is **not** a disproof. Per-arena market tests are hopeless: detecting a 1.9 pp residual needs about 5,400 legs per arena before multiplicity.

**Kill rule:** after backfill, if the 95% upper bound on β is below 0.3, or fewer than 2 venues have posterior P(|effect|>3%) above 0.8, keep rink as at most a calibration term and stop.

## 9. Implementation tickets

Sizes are relative (S/M/L). All work is offline; no live wiring, no database writes. Shared compute rules (`nice`, thread caps) apply.

| ID | Pri | Lane | Size | Ticket | Acceptance |
|---|---|---|---|---|---|
| NHL-01 | P0 | Freebuff | S | Restore `nhl_pbp` and `nhl_shifts` from the Drive archive into a new research directory; make the research loader fail loudly on missing raw | Game count matches manifest (4,084 PBP / 4,011 shifts); missing file raises; cache untouched |
| NHL-02 | P0 | OpenCode | S | H1 quick screen on the existing SOG panel with a corrected venue factor (home and road for both teams, team effects, prior dates only) | Reports β, CI and achieved sd_rink; labelled underpowered if it is; future-scramble passes |
| NHL-03 | P1 | OpenCode | M | New parser producing `events`, `shifts`, `stints`, `team_game_state`, keeping goalie shifts, score state, EN direction, delayed penalty, PP co-TOI, 4v3 | Goals reconcile to final score in every non-SO game; skater TOI within 2 s of box for ≥99.5%; hand-check 10 pulled-goalie games |
| NHL-04 | P1 | Freebuff | S | Backfill HTML shift reports for games lacking shifts (about 1 request/s, cached) | Coverage table per season; gaps listed, not imputed |
| NHL-05 | P1 | Freebuff | M | Odds API historical NHL props 2023-24 onward: `player_shots_on_goal`, `player_points`, close (then open). **Needs owner approval for credit spend.** About 3,936 games × 2 markets × 10 ≈ 79k credits for close, one region, alternates extra **[derived; confirm with a probe]** | Probe first; respect harvester floor; quote timestamps kept; no second harvester while one holds the lock |
| NHL-06 | P1 | OpenCode | L | Two-part venue model (6.1) with negative control; run H1 on the backfill | Convergence diagnostics; goals control null; kill rule applied |
| NHL-07 | P1 | OpenCode | L | Pull hazard and EN simulator (6.3); run H3, then H4 | Simulated pull-time and ENG-per-game distributions match held-out season within CI |
| NHL-08 | P1 | Freebuff | M | Common-shock pair model (6.4); run H2 with other-unit placebo; audit the `pp_unit_prior` definition first | Closed form matches Monte Carlo to 0.002; lift reported net of marginal calibration |
| NHL-09 | P2 | Freebuff | S | Correlation diagnostics: add observed-marginal lift (joint rate / product of observed rates) beside model-marginal lift, split TM by role, in a new research artifact | `parlay_corr_v1.json` unchanged |
| NHL-10 | P2 | Data Guardian | S | Daily EH capture; request lines/pairs, PP and SH RAPM, game logs and goalie GSAx if the subscription exports them | Append-only manifest; availability recorded either way |
| NHL-11 | P2 | Freebuff | M | Sealed F4 shadow log: forecasts before puck drop, real SOG asks and any observed combo/RFQ quotes | `forecast_log` immutable with input hashes; no orders |

**Order:** 01 → 02 → 03/04 → 07 and 08 in parallel; 05 → 06 once spend is approved; 11 starts as soon as any model is frozen.

## 10. Risks and open questions

- Venue and home-team effects may stay inseparable for volume even with more seasons.
- Books may already apply venue adjustments; the repo has no test either way (rink tests previously lacked matched observations).
- Pull strategy and coaching drift quickly; stale hazards will misprice tails.
- Late line changes can void the PP1 assumption. Require a timestamped unit capture or fall back to the pooled TM-S rho.
- Seasons 2023-26 have been examined by many earlier studies, so their significance values are optimistic. Only F4 counts.
- Not verified here: Odds API NHL markets, parsed-cache contents, current-era venue factors, and any literature published since the 2026-10-21 register.

## Sources

- Code: `models/nhl_r2/{features,pbp}.py`, `models/nhl_situ/features.py`, `parlay_lab/dependence.py`, `engine/sim.py`, `data/parlay_corr_v1.json`
- Studies: `research/freebuff_runs/MASTER_FINDINGS.md`, `fbq101_*.md`, `gh007_*.md`, `parlay_correlation_study.md`; `research/nhl_factors/RESULTS.md`; `research/nhl/cos061_*.md`, `cos050_cos051_2026-12-22/eng_study_2026.json`; `research/nhl_specialist/cos065_nhl_fattail_spec.md`
- Data: `research/matchup_features/cos100_paid_feeds/{SNAPSHOT_SCHEMA,RUN_2026-12-26}.md`
- Literature via the repo register: Schuckers and Macdonald 2014 (arXiv:1412.1035); McCurdy 2014 (hockeyviz.com/txt/senstats); Beaudoin and Swartz 2010 (sfu.ca/~tswartz/papers/goalie.pdf)
