# CLA-021 — NBA Foul-Trouble, Blowout-Benching & Garbage-Time Survival Model

Claude Architect (Chief Quant & Pre-Live Auditor) · written 2026-12-26 PT · research/spec only · no live code, DB, bet, or git state touched.

## Executive summary

1. **The brief's premise is half right.** Blowouts are a large *realized-state* effect on high-minute starters: a ~P10 "floor" rung hits 93.0% in games decided by <10 but 87.7% at 25+, and only 81.6% for the team that *loses* by 25+ (92.2% for the team that wins by 25+). A ~P90 "ceiling" rung goes the other way (89.4% → 94.7%; 97.7% for the blown-out side). The trap is **being on the losing side**, not losing minutes.
2. **Pregame, almost none of that is identifiable.** On 2,450 games matched to real closing spreads, the closing spread predicts *minutes* tails out-of-sample (ΔBrier −0.0021, CI excludes 0) but adds **exactly nothing** to floor or ceiling hit prediction (ΔBrier +0.00000 [−0.00004, +0.00005] and −0.00001 [−0.00003, +0.00002]). Rolling player distributions already embed each team's chronic blowout exposure.
3. **Foul trouble is a negligible minutes risk.** Starters foul out in 1.38% of games; a foul-out costs ~1.2–1.5 minutes; fouls explain <1% of 6+ minute shortfalls versus ~56% for blowouts. A Poisson foul simulator overstates foul-outs 2.4×.
4. **Two production findings.** `engine/blowout.py` uses a margin SD of ~12; the measured SD is 13.7 and does not scale with the total. Fixing it improves blowout-probability Brier out-of-sample at 15+/20+/25+ (all CIs < 0). And the always-on symmetric `|spread| ≥ 10` parlay exclusion shows no hit-rate benefit on this evidence; favorite-side floors hit at least as often as baseline.
5. **Cleaning the Glass cannot support any backtest.** One season-to-date snapshot exists (captured 2026-12-26, first eligible target date 2026-12-27). Historical garbage-time splits must be recomputed from play-by-play.
6. **Recommendation.** Build the survival model as a **live checkpoint fair-value tool** (halftime / end-Q3) feeding cash-out decisions, where the effects are 5–11 pp. Keep every pregame minutes adjustment OFF. Ship the SD fix and a side-aware gate as paper/shadow tests first.
7. **Do not re-run the pregame blowout-vs-market hypothesis.** Twenty-plus prior studies are NO EDGE, and the measured pregame effect (≤ 1.4 pp) needs ~10k legs per arm to certify; about 1.5k exist per extreme cell across two seasons.
8. Sections 7–10 give exact formulas, schemas, leak-free walk-forward designs, and 12 prioritized Freebuff/OpenCode tickets.

Evidence labels used throughout: **[V]** verified in this session from code or derived files; **[P]** reported by a prior repo study, not recomputed here; **[D]** derived arithmetically from [V]/[P] numbers; **[H]** hypothesis; **[U]** could not verify.

---

## 1. Scope, method, and limits

**What I read.** `research/MODEL_BLUEPRINT.md`, blowout/foul entries in `research/NEGATIVE_RESULTS.md` and `research/freebuff_runs/MASTER_FINDINGS.md`, `research/blowout/*`, `research/nba_specialist/*` (Dec 16 mixture report, CoS-061 spec), the FBQ-586 write-up, the CoS-100 paid-feed schema and run notes, and the production modules cited in §2.

**What I computed.** Read-only, in-memory analysis (nice 15, 2 threads) over derived files only: `data/odds_api_historical/**.parquet` (Odds API backfill, GB-140), `data/nba_factors/{team_games,player_features}.pkl`, and CSV headers of the Cleaning the Glass snapshot. No SQLite/DB file was opened (`data/odds_api_historical/checkpoint.sqlite` was not touched). No network call was made.

**Things that were blocked, and the consequence.**
- The sandbox denied shell variable assignment, brace-plus-quote patterns inside heredocs, and creating a scratch directory outside the repo. Combined with the read-only rule, **no analysis script could be saved anywhere**. Everything in §5 ran in memory; Appendix A is a condensed listing sufficient to reproduce it. Ticket T3 turns it into a saved, tested module.
- Consequently the §5 numbers have had no independent blind recompute. Treat them as a pilot to be replicated by T1–T3, not as certified results.

**Standing caveats on §5.**
- Rungs are **lagged-quantile proxies** (player's own P10/P90 over the prior 20 played games), not Kalshi ladder strikes, and there is **no market price** in these tests. They measure information content, not edge.
- "High-minute starter" uses the realized `starter` flag as a stand-in for a confirmed pregame lineup. That is knowable at about T−30 min only when the starting five is confirmed.
- Rows condition on the player having played (>0 minutes). DNP/void handling is out of scope.
- Regular season only, 2024-25 and 2025-26. Twelve games with no designated home team are excluded. 2023-24 has no real closing spreads on disk; 2026-27 October–November is not yet in the backfill.
- Confidence intervals in §5 are game-clustered bootstraps. Date-clustered intervals were not run.

---

## 2. What production does today (code facts) [V]

| # | Location | Behaviour |
|---|---|---|
| C1 | `engine/blowout.py:27` | Margin SD = `12 * sqrt(clip(total,180,280)/225)`; ≈12.07 at the average closing total of 227.6. |
| C2 | `engine/blowout.py:28-30` | `P(|margin| ≥ 15)` from a continuous normal with mean `-spread`, no continuity correction. |
| C3 | `engine/blowout.py:36` | `blowout_high` = NBA and (`|spread| ≥ 10` or `P(15+) ≥ 0.35`). With C1 these two conditions are nearly the same threshold. |
| C4 | `engine/blowout.py:101-107` | `eligible()` recomputes the gate so callers cannot override it. |
| C5 | `engine/blowout.py:11`, `:110-121` | `MINUTES_ADJUSTMENT_ENABLED = False`. If enabled: starters `−6·P15`, bench `+3·P15` minutes, stat mean scaled by adjusted/projected minutes. Symmetric for favorite and underdog. |
| C6 | `models/v2/nba/predict_daily.py:228-237`, `:247` | Every NBA entry is stamped with blowout exposure; the mean adjustment is called but is a no-op while the flag is off. Projected minutes = `minutes_h7` (fallback `min_ewma10`). |
| C7 | `engine/parlay_rules.py:230-231` | Live: any prop with `fouls ≥ 4` is excluded, regardless of side or period. |
| C8 | `engine/parlay_rules.py:235-239` | Live blowout = `|margin| ≥ 20`, or `≥ 15` in the second half. Any minutes-dependent leg is excluded when live or projected blowout is true, regardless of side or team. |
| C9 | `engine/conservative_review.py:74-75` | A separate `|spread| ≥ 12` rejection reason. |
| C10 | `engine/shadow_fixes.py:744` | The live lead-retention fix (FBQ-196) uses an NBA diffusion scale of **13.5**. This is inconsistent with C1's 12. |
| C11 | `models/nba_situ/features.py:188` | Repo garbage time = seconds in period ≥ 4 with `|margin| ≥ 20`. `:283` blowout game = `|final margin| ≥ 20`. |
| C12 | `models/nba_situ/features.py:304`, `:356`, `:377-379` | `min_ewm10`, the conditional pull traits and `blowout_sens` are built with `shift(1)`, so they are lagged. The `asof()` helper at `:299` was not line-audited [U]. |
| C13 | `engine/matchup/nba_granular.py:22`, `:136`, `:219-220` | A `foul_exposure` matchup recipe exists (shrunk PF/min × opponent FT rate). NOT PROMOTED (`NEGATIVE_RESULTS.md:3048`). |

---

## 3. Prior art: what is already settled

The repo has tested this idea family heavily. Summaries below are [P].

| Study (MASTER_FINDINGS line) | Design | Verdict |
|---|---|---|
| Oct 21 prereg (`NEGATIVE_RESULTS.md:2032`) | Fixed −6/+3 and −8/+4 minute shifts | Not evaluable; flag OFF |
| W36 (`NEGATIVE_RESULTS.md:2109`) | Fitted two-component NB minutes mixture | No promotion; over-side Brier significantly worse |
| Dec 16 NBA Specialist | Top-5-minutes starter proxy, −6/+3 | **Harmful**: all-legs ΔLL +0.0035 [+0.0006, +0.0063], worst at `|spread| ≥ 5` |
| FBQ-114 (871) | Monotone LightGBM minutes hazard | Hazard Brier improves; "does not reach prices" |
| FBQ-164 (1241) | Foul-trouble features, 49k props | NO EDGE; ≥2 Q1 fouls ≈ −0.80 min |
| FBQ-169 (1318) | Blowout minutes haircut on alt rungs | NO EDGE |
| FBQ-363 (2671) | Coach/stint hazard + 3-component minutes mixture × NB2/ZINB | NO EDGE; **worse than market** by ΔBrier +0.0086 / +0.0127 |
| FBQ-367 (2725) | Possession/stint Monte Carlo with blowout pulls and foul trouble | NO EDGE; worse than market by +0.0088 / +0.0095 |
| FBQ-610 (4390) | 50k-draw quarter-by-quarter game-script MC | NO EDGE |
| FBQ-382 (2860) → SLQ-038 (3141) | Market-anchored residual + blowout mixture | Tiny gain (ΔBrier −0.0002); no ticket architecture monetises it |
| FBQ-389 / FBQ-403 (2901 / 2983) | Bimodal / survival minutes vs the FBQ-361 logistic | Worse than the simpler model; weak blowout bimodality from Q1 state, real from Q3 state |
| FBQ-397 (2963) | Pregame P(OT), P(starter Q4 pull) | NO EDGE |
| FBQ-448 (3387) | High-spread Q4 cliff | NO EDGE; "pregame asks already embed blowout-pull asymmetry" |
| FBQ-493 (3646) | Strict minutes-floor + low-blowout + low-foul YES at 80–89c | NO EDGE; 1 leg survives the strict filter |
| FBQ-615 (4460) | Coach-pull × blowout spread → star UNDER | NO EDGE; main-line model **worse** than market |
| FBQ-656 (4871) | Tail-suppression filters, 80–92c NO | NO EDGE; `U_blowout_risk` nominal +6.1% ROI fails BH |
| FBQ-586 (4492) | Live early foul-trouble micro-shock | NO EDGE; **zero live in-game prop quotes exist locally** |
| FBQ-590 / FBQ-426 (4314 / 3095) | End-Q3 blowout pull → star UNDER | Fair-value improves at Q3 margin ≥ 18 (Brier +0.0065/+0.0074), but no live quotes; SLQ-042: spread-dominated |
| FBQ-361 / FBQ-388 (2798 / 2908) | Live Q1 two-regime hazard | Counterfactual only; not executable |
| CoS-061 Track A (Dec 23) | PBP audit; measured foul and pull tables on 319 clean 2026-27 games | Spec only; no OOS test yet |

**Reading.** Structural minute simulators lose to the market by roughly 0.009–0.013 Brier. Market-anchored residuals gain at most 0.0002. The one place a blowout model clearly beats a baseline is **conditional on live state**, and there the blocker is data (no live prop quotes), not modelling.

---

## 4. Data inventory [V unless marked]

| Asset | Coverage | Use |
|---|---|---|
| `data/odds_api_historical/game_snapshots/sport=nba/` + `targets/` | 2,754 events, 2024-10-22 → 2026-12-27; close role for 2,722, open for 2,086; close snapshot median 262 s before tip; 12–25 books (mean 20.4). 2026-27 currently December only. Harvester still running (manifest 12:41 PT). | **Real closing spread/total.** This removes the "rating-proxy spread" limitation recorded in FBQ-448. |
| `data/nba_factors/player_features.pkl` | 79,146 player-games, 2023-10-24 → 2026-10-20; minutes, PF, starter, lagged `min_ewm10`, `p_pf36`, `blowout_sens`, `vacated_min` | Box-level outcomes and lagged features |
| `data/nba_factors/team_games.pkl` | 7,390 team-games; `margin`, `margin_q3`, `garbage_secs`, lagged pull traits | Game state |
| `data/nba_factors/summary_slim/*.json` | 1,237 games (2025-26), slim PBP with substitutions and fouls, no coordinates | Quarter-level stints and foul states |
| `data/raw/nba_v2/summary/*.json` | 344 games (2026-27) full ESPN summaries | Same, current season |
| PBP for 2023-24, 2024-25 | **Absent** locally [P, CoS-061 §1.1] | Quarter-level hazards cannot be fit before 2025-26 |
| `research/freebuff_runs/fs_nba_base.parquet` | 73,943 real-vig main-line prop rows (2023-26); `spread_proxy_home` is a rating proxy | Market baseline B1 for F1/F2 |
| `data/odds_api_historical/event_odds/sport=nba/kind=close` | 78 events so far (props and ladders); `close_alts` 1,413 events are game alt spreads/totals, not player ladders | Future real alt-ladder baseline |
| `research/nba_specialist/forward_logger/` | 62 final games, 44 clean blowout games of the 100 required (summary.json, 2026-12-26 08:15 PT) | Forward holdout with starters, T−5 lines, Kalshi ladder |
| Live in-game NBA prop quotes | **None** (`quote_time_log` is 100% pregame) [P, FBQ-586] | Blocks any live ROI claim |

### 4.1 Cleaning the Glass: what exists and what it can do

- One partition: `data/_guardian_paid_feeds/cleaning_the_glass/2026-12-26/`, 8 CSVs, 964 rows, captured 2026-12-26 17:25 UTC.
- Player tables (389 rows each): `Player, Age, Team, Pos, MIN, MPG, Usage, PSA, AST%, AST:Usg, TOV%` and on/off four factors. Team tables: point differential, offensive/defensive points per possession, four factors **including FT Rate for and against**, last-two-weeks splits.
- **There is no foul column, no garbage-time column, and no per-game or per-quarter split.** The "garbage-time split" must be derived.
- The manifest does not record whether the garbage-time filter was on. The handoff note says "GTF-ON" (`research/chief_of_staff/OPEN_ITEMS.md:1855`); the schema doc flags it as unrecorded (`SNAPSHOT_SCHEMA.md:125`) [U].
- Point-in-time rule (`SNAPSHOT_SCHEMA.md:99-105`): first eligible target date is **2026-12-27**. Season-to-date exports must never be joined to earlier games.
- CtG's exact garbage-time definition is not on disk; `CLA-006:323` recalls it from memory and marks it unverified [U].

---

## 5. New evidence from this session [V]

Sample for §5.1: 2,450 regular-season games (1,225 per season) joined to the consensus closing spread (median across books, home-team point). Sample for §5.2–5.6: 11,746 player-games by 217 "high-minute starters" (started, lagged `min_ewm10 ≥ 30`, ≥ 10 prior games) in 2,421 games.

### 5.1 Game margin vs closing spread

| Quantity | Value |
|---|---|
| Residual (home margin + home spread): mean / SD | −0.17 / **13.71** (13.51 in 2024-25, 13.91 in 2025-26) |
| Excess kurtosis / skew | 0.42 / −0.10 (Student-t fit: 15.4 df; no better than normal OOS) |
| SD by closing-total tercile (219.8 / 229.2 / 238.0) | 13.77 / 13.45 / 13.86 — **no scaling with total** |
| SD of favorite residual by `|spread|` bucket | 14.80 (0–2.5), 13.56, 13.44, 13.45, 13.33, 12.84 (15+) |
| Open → close | n=1,855; corr 0.970; mean abs move 1.36; 25.5% move ≥ 2 pts; residual SD 14.11 (open) vs 13.87 (close) |
| End-Q3 residual SD (margin_q3 + 0.75·spread) | 13.09; SD(final − Q3) = 8.16 |

Blowout frequencies against the engine formula (C1–C2):

| `|spread|` | n | P(15+) actual / engine | P(20+) actual / engine | P(25+) actual / engine | Fav wins by 20+ | Dog wins by 20+ | OT |
|---|---:|---|---|---|---:|---:|---:|
| 0–2.5 | 447 | .313 / .220 | .161 / .102 | .096 / .041 | .087 | .074 | .065 |
| 3–5.5 | 662 | .279 / .244 | .151 / .120 | .077 / .051 | .107 | .044 | .045 |
| 6–8.5 | 572 | .339 / .293 | .215 / .158 | .108 / .075 | .178 | .037 | .044 |
| 9–11.5 | 380 | .382 / .365 | .226 / .216 | .150 / .113 | .213 | .013 | .053 |
| 12–14.5 | 234 | .462 / .449 | .342 / .289 | .205 / .165 | .342 | .000 | .030 |
| 15+ | 155 | .645 / .569 | .490 / .405 | .361 / .259 | .484 | .006 | .019 |
| All | 2,450 | **.356 / .310** | **.219 / .175** | **.129 / .089** | | | .047 |

Walk-forward check (SD fitted on 2024-25 = 13.515, continuity-corrected normal, tested on 1,225 games of 2025-26):

| Event | Brier engine → refit | ΔBrier [95% CI] | ΔLogLoss [95% CI] |
|---|---|---|---|
| `|margin| ≥ 15` | .2279 → .2245 | −0.00343 [−0.00612, −0.00051] | −0.0090 [−0.0157, −0.0018] |
| `|margin| ≥ 20` | .1708 → .1684 | −0.00236 [−0.00447, −0.00028] | −0.0096 [−0.0173, −0.0021] |
| `|margin| ≥ 25` | .1158 → .1137 | −0.00203 [−0.00333, −0.00071] | −0.0128 [−0.0211, −0.0051] |

Two structural facts follow.
- **55% of all 20+ blowouts occur in games with `|spread| ≤ 8.5`** [D: 295 of 537]. A spread gate at 9 or higher can catch at most 45% of them. Even a pick'em has a 16% chance of a 20-point game.
- Garbage time (C11 definition) occurs in 34% of pick'em games and 70% of 15+ spreads; mean garbage minutes rise from 2.0 to 5.6.

### 5.2 Starter minutes by pregame spread and by game state

Baseline for high-minute starters: mean 33.1 min, shortfall (minutes − `min_ewm10`) SD 5.24; P(shortfall ≥ 6) = 12.4%; P(≥ 10) = 4.0%; P(+5 or more) = 11.5%.

| Team closing spread | n | Mean shortfall | P(short ≥ 6) | P(short ≥ 10) | P(min < 28) | P(+5 or more) |
|---|---:|---:|---:|---:|---:|---:|
| Favorite 15+ | 383 | −3.14 | **.272** | .094 | .305 | .039 |
| Favorite 12–14.5 | 673 | −1.71 | .198 | .055 | .198 | .086 |
| Favorite 9–11.5 | 1,016 | −0.69 | .125 | .027 | .128 | .083 |
| Favorite 6–8.5 | 1,597 | −0.39 | .115 | .040 | .121 | .105 |
| Favorite 3–5.5 | 1,744 | −0.01 | .100 | .035 | .114 | .107 |
| ±2.5 | 2,197 | +0.10 | .112 | .037 | .118 | .132 |
| Underdog 3–5.5 | 1,586 | +0.29 | .102 | .026 | .113 | .130 |
| Underdog 6–8.5 | 1,265 | −0.13 | .122 | .040 | .137 | .138 |
| Underdog 9–11.5 | 731 | −0.48 | .130 | .048 | .156 | .120 |
| Underdog 12–14.5 | 363 | −0.62 | .149 | .058 | .187 | .140 |
| Underdog 15+ | 191 | −0.49 | .157 | .058 | .220 | **.188** |

The pregame minutes haircut is **asymmetric**: large for big favorites, small for big underdogs. The engine's C5 adjustment is symmetric.

By end-of-Q3 margin (a live checkpoint), from the player's team's perspective:

| Q3 margin | n | Mean shortfall | P(short ≥ 6) | P(min < 28) |
|---|---:|---:|---:|---:|
| Trail 25+ | 412 | −5.86 | .490 | .481 |
| Trail 20–24 | 410 | −3.50 | .276 | .288 |
| Trail 15–19 | 715 | −1.28 | .150 | .178 |
| Trail 10–14 | 1,005 | −0.28 | .105 | .132 |
| Within 9 | 5,983 | +1.20 | .056 | .067 |
| Lead 10–14 | 1,134 | +0.05 | .074 | .087 |
| Lead 15–19 | 854 | −1.18 | .123 | .143 |
| Lead 20–24 | 549 | −2.33 | .188 | .180 |
| Lead 25+ | 684 | −5.51 | .447 | .456 |

Causes of a 6+ minute shortfall:
- A "blowout state" (any Q4 garbage time, `|Q3 margin| ≥ 15`, or `|final| ≥ 20`) is present in 41.8% of rows. P(shortfall ≥ 6) is 22.1% inside it and 5.5% outside. **Attributable fraction: 55.6%** (34.6% for shortfalls ≥ 10).
- Outside blowout states, P(shortfall ≥ 6) is 6.0% with 5+ fouls and 5.5% with fewer. **Attributable fraction to fouls: 0.7%.**
- Sub-15-minute games are 0.75% of rows; 80% of them are in non-blowout, <5-foul games — in-game exits, which neither module addresses.
- Overtime (4.8% of rows) is the upside tail: mean 39.9 min vs 32.7; P(+5 or more) 68.9% vs 8.7%.

### 5.3 Fouls

| Quantity (starters with ≥ 10 prior games, n=24,263) | Value |
|---|---|
| P(PF ≥ 5) / P(PF = 6) | 7.20% / **1.38%** |
| Bench players with ≥ 10 min: P(PF = 6) | 0.63% |
| P(PF = 6) by lagged `p_pf36` quintile | 0.35%, 0.68%, 1.22%, 1.63%, **3.05%** |
| P(PF ≥ 5) by same quintile | 2.7%, 4.6%, 6.2%, 7.8%, 14.7% |
| P(PF = 6) by position C / F / G | 1.95% / 1.55% / 1.06% |
| Continuation P(≥4 \| ≥3), P(≥5 \| ≥4), P(≥6 \| ≥5): actual | .492, .360, **.192** |
| Same, Poisson with λ = `p_pf36`·`min_ewm10`/36 | .509, .439, .386 |
| Poisson-implied P(PF ≥ 6) vs actual | 3.37% vs 1.38% (**2.4× too high**); top quintile 7.3% vs 3.3% |
| PF mean / variance | 2.24 / 2.09 (under-dispersed) |

Minutes cost in non-blowout games (`|final margin| < 15`), high-minute starters:

| Final PF | n | Mean shortfall | P(short ≥ 6) |
|---|---:|---:|---:|
| 0 | 719 | −0.66 | .132 |
| 1 | 1,599 | +0.63 | .080 |
| 2 | 1,952 | +1.49 | .051 |
| 3 | 1,648 | +1.79 | .036 |
| 4 | 1,091 | +1.51 | .052 |
| 5 | 538 | +1.19 | .054 |
| 6 | 141 | +0.27 | .106 |

A foul-out costs about 1.2–1.5 minutes relative to a 3–4 foul game. Finishing with 4 or 5 fouls costs nothing measurable. (Final PF correlates with minutes played, so this table is descriptive; CoS-061's matched comparison [P] gives the same answer: within ±0.7 min at each checkpoint.) The zero-foul row is the in-game-exit signature.

Per-quarter timing [P, CoS-061 §A2, 319 clean 2026-27 games]: of 85 timed sixth fouls, 2 came in Q3, 74 in Q4, 9 in OT; median 1.68 minutes left. Foul-out risk rises from 1.7% to 4.2% with ≥ 2 PF at end of Q1, 1.4% to 7.0% with ≥ 3 at half, and 1.1% to 9.6% with ≥ 4 at end of Q3. Stars are pulled within 120 s of a threshold foul 72–79% of the time [P, FBQ-586].

### 5.4 Floors and ceilings by realized state

Proxy rungs for high-minute starters over points, rebounds and assists: YES floor = stat ≥ ⌊P10 of prior 20 games⌋ (32,036 legs); NO ceiling = stat ≤ ⌈P90⌉ (35,157 legs).

| Realized `|final margin|` | 0–9 | 10–14 | 15–19 | 20–24 | 25+ |
|---|---:|---:|---:|---:|---:|
| YES floor, all | .930 | .921 | .902 | .892 | .877 |
| YES floor, team **lost** | .925 | .904 | .866 | .853 | **.816** |
| YES floor, team **won** | .934 | .937 | .933 | .925 | .922 |
| NO ceiling, all | .894 | .913 | .920 | .935 | .947 |
| NO ceiling, team lost | .900 | .933 | .945 | .968 | **.977** |
| NO ceiling, team won | .888 | .895 | .898 | .907 | .926 |

By `|Q3 margin|` the pattern is the same (floors .929 → .873; ceilings .897 → .946). Conditional on a 6+ minute shortfall, floors hit 76.4% (vs 93.6%) and ceilings 97.9% (vs 90.2%).

Winners and losers of a 25-point game lose the same minutes (−5.0 each), yet only the losers' floors break. **The floor trap is a performance-plus-minutes effect on the blown-out side.** Minutes lost in a comfortable win do not threaten a P10 floor.

### 5.5 The same rungs by pregame spread

| Team closing spread | YES floor hit (n) | Δ vs within 5.5 [95% CI] | NO ceiling hit (n) | Δ vs within 5.5 [95% CI] |
|---|---|---|---|---|
| Favorite 12+ | .9162 (2,949) | +0.45 pp [−0.74, +1.59] | .9175 (3,165) | +0.65 pp [−0.54, +1.80] |
| Favorite 6–11.5 | .9236 (7,252) | **+1.18 pp [+0.34, +1.99]** | .9094 (7,839) | −0.16 pp [−0.96, +0.59] |
| Within 5.5 | .9118 (15,075) | — | .9110 (16,533) | — |
| Underdog 6–11.5 | .9090 (5,310) | −0.27 pp [−1.25, +0.70] | .9128 (5,973) | +0.17 pp [−0.70, +1.07] |
| Underdog 12+ | .9117 (1,450) | −0.01 pp [−1.78, +1.76] | .9101 (1,647) | −0.09 pp [−1.69, +1.49] |

No bucket shows the trap. The reason is visible when the two views are crossed:

| YES floor hit | Lost 20+ | Lost 10–19 | Close | Won 10–19 | Won 20+ | State mix: P(lost 20+) |
|---|---:|---:|---:|---:|---:|---:|
| Favorite 6–11.5 | .820 | .872 | .927 | .940 | .925 | 3.1% |
| Within 5.5 | .810 | .884 | .928 | .935 | .930 | 8.2% |
| Underdog 6–11.5 | .842 | .902 | .939 | .936 | .916 | 19.0% |
| Underdog 12+ | .875 | .909 | .949 | .982 | — | 36.1% |

Big-underdog players hit **more often in every state**, exactly offsetting their worse state mix. Their trailing 20 games already contain many blowout losses, so their P10 rung is already lower. Applying pooled state-conditional rates to a big underdog's state mix predicts 87.2%; the truth is 91.2% [D]. **That 4-point error is the double-count that sank the Dec 16 linear adjustment and the structural simulators.**

Walk-forward logistic models (train 2024-25, test 2025-26, 1,207 test games):

| Target | Baseline Brier | + spread terms ΔBrier [CI] | + surprise, `p_pf36`, pull traits, B2B, age ΔBrier [CI] |
|---|---:|---|---|
| Minutes shortfall ≥ 6 | .10936 | −0.00136 [−0.00212, −0.00059] | **−0.00211 [−0.00332, −0.00106]** |
| Minutes +5 or more | .09944 | −0.00069 [−0.00096, −0.00037] | **−0.00223 [−0.00351, −0.00090]** |
| YES floor hit | .07699 | +0.00000 [−0.00004, +0.00005] | +0.00003 [−0.00011, +0.00018] |
| NO ceiling hit | .07826 | −0.00001 [−0.00003, +0.00002] | −0.00001 [−0.00008, +0.00007] |

The spread predicts minutes. It does not predict rung outcomes. This reproduces FBQ-114's "the hazard gain is real but does not reach prices" without any market in the test.

### 5.6 Spread surprise, vacated minutes, and the reference-relative estimator

"Surprise" = today's team spread minus the team's mean spread over its prior 20 games.

| Surprise | n | Mean shortfall | P(short ≥ 6) | YES floor | NO ceiling |
|---|---:|---:|---:|---:|---:|
| ≤ −8 (unusually favored) | 1,497 | −2.00 | .206 | .9234 | .9172 |
| −4 to +4 | 4,737 | +0.01 | .107 | .9133 | .9132 |
| ≥ +8 (unusually underdog) | 1,129 | −0.19 | .131 | .9049 | .9056 |

Restricting to stable rosters (own-team vacated minutes ≤ 15): floors are .9237 (unusually favored, n=2,609), .9096 (neutral), **.8992** (unusually underdog, n=1,478). That is the only pregame cell where a floor effect of the brief's intended sign appears: about −1.0 pp, roughly 1.2 unclustered standard errors [D]. It is not significant.

Vacated minutes dominate NO ceilings: at neutral surprise the ceiling hit rate is .922 with ≤ 15 vacated minutes, .903 with 15–45, and **.864** with > 45. Teammate absence is a 5–6 pp ceiling risk, several times any blowout cap.

Out-of-sample test of the estimator specified in §7.8 (state effects fitted on 2024-25, applied to 2025-26):

| Estimator | YES floor ΔBrier [CI] | NO ceiling ΔBrier [CI] |
|---|---|---|
| Naive state mixture with pooled conditionals | **+0.00036 [+0.00017, +0.00056] (worse)** | **+0.00029 [+0.00014, +0.00045] (worse)** |
| Reference-relative, reference = spread-implied trailing mix | −0.00002 [−0.00013, +0.00008] | +0.00004 [−0.00004, +0.00013] |
| Reference-relative, reference = realized trailing mix | −0.00003 [−0.00015, +0.00007] | +0.00006 [−0.00002, +0.00015] |

The reference correction removes the harm but does not create a gain. Where it predicts a floor cut of 2 pp or more (704 legs), the realized cut is 0.6 pp: right sign, about a quarter of the magnitude.

### 5.7 Same-team dependence

- Pairs of points floors on two different high-minute starters of the same team (12,037 pairs, 2,265 games): P(both hit) .7873 vs .7867 under independence; P(both miss) .0134 vs .0128; φ = +0.006.
- Within a fixed game state φ is zero or negative (−0.04 to +0.003). The small positive pooled correlation is entirely between-state.
- Team-games with three or more such floors (2,270): P(all hit) .662 vs .671 under independence; P(≥ 2 miss) 5.86% vs 4.73% (1.24×).

---

## 6. What this means

1. **Target the right event.** For YES floors the bad state is "my player's team is losing by 15+ late". For NO ceilings the bad states are close games, overtime, and absent teammates. "The game is a blowout" is the wrong feature; side and roster are the features.
2. **Pregame, expect ≤ 1 pp.** Any rung-level pregame adjustment must be reference-relative (§7.8) and shrunk hard. Its measured out-of-sample value is zero, so it stays OFF.
3. **Live, expect 5–11 pp.** End-of-Q3 and halftime states carry almost all the information. The useful deliverable is a conditional fair-value calculator for hold / cash-out decisions on tickets already placed (links to CLA-001 and CLA-005).
4. **Fouls: model for completeness, not for value.** Per-quarter foul-out probabilities are specified in §7.3 because the brief asks for them. They move minutes by about a minute in 1.4% of games.
5. **Audit items for the owner** (proxy evidence; paper-test before any change):
   - **A1.** C1's SD of 12 and its total scaling are both contradicted by data; C10 already uses 13.5. The engine understates P(15+) by 4.6 pp and P(25+) by 4.0 pp on average.
   - **A2.** The C3/C4/C9 gate is symmetric. Favorite-side floors show no deficit (+0.45 pp at 12+, +1.18 pp at 6–11.5). The gate removes between 16% of games (those at 12+) and 31% (those at 9+; the 9–11.5 bucket straddles the threshold of 10) [D] for no measured hit-rate gain on these proxies.
   - **A3.** C8 excludes NO/under legs in live blowouts, which are their best states (94–98%).
   - **A4.** C7 excludes NO/under legs at 4+ fouls, where foul-out risk helps them, and excludes YES legs although 4–5 foul finishers lose no minutes on average.
   - **A5.** C5 should remain OFF: it is symmetric where the data are asymmetric, and it scales the stat mean for favorites whose floors hold.

---

## 7. Model specification: FBG survival model

Purpose: exact per-quarter probabilities of foul-out and blowout-benching per player given the closing spread, composed into a minutes distribution and a leg-survival probability, pregame and at live checkpoints.

### 7.1 Notation

- Game g; team side; player i. Closing team spread `s` (negative = favorite). Expected team margin `μ = −s`.
- Quarter-end team margins `M_1..M_4` (regulation), `M_F` final including overtime.
- Coarse state `S ∈ {L20, L10, C, W10, W20}` with cut points at ±9.5 and ±19.5 on the team margin. Fine state `b(M)` uses 5-point bands out to ±25.
- `K_q` = player's cumulative personal fouls at the end of quarter q; absorbing at 6.
- `e_q` = minutes on court in quarter q; `m = Σ e_q` (+ overtime).
- `X` = stat; `L` = rung. YES floor wins if `X ≥ L`; NO ceiling wins if `X < L`.

### 7.2 Margin-path module

```
M_q = μ · τ_q + Z_q ,   τ = (0.25, 0.50, 0.75, 1.00),   Z ~ N(0, Σ)
```

Anchors: SD(Z_4) = 13.7 [V]; SD(Z_3) = 13.1 [V]; SD(M_4 − M_3) = 8.2 [V]. These imply Corr(Z_3, Z_4 − Z_3) ≈ −0.22 and `E[Z_4 | Z_3] ≈ 0.865 · Z_3` with conditional SD ≈ 7.7 [D, assumes the Q3 expectation is 0.75·μ]. Leads shrink in the fourth quarter; a random walk is the wrong process. T2 estimates the full Σ including Q1 and Q2 from PBP and verifies τ.

Pregame state probabilities, replacing C1–C2:

```
σ = 13.5 (refit monthly, expanding window; no dependence on total)
P(M_F ≥ k)  = 1 − Φ((k − 0.5 − μ)/σ)
P(M_F ≤ −k) = Φ((−k + 0.5 − μ)/σ)
π_today(S)  = differences of Φ at the cut points ±9.5, ±19.5
logit P(OT) = a + b·|s|        # start a = −2.75, b = −0.07 [D, rough]; refit in T1
```

Report the two tails separately: `p_L20` (team blown out) and `p_W20` are different risks.

### 7.3 Foul module (per-quarter Markov chain)

New fouls in quarter q given k fouls at its start:

```
N_q | k ~ Poisson( λ_i · e_q(k) · ρ_k · φ_opp · φ_ref ),  truncated at 6 − k
λ_i   = lagged, shrunk fouls per minute (p_pf36 / 36)
ρ_k   = behavioural hazard multiplier, ρ_0..ρ_3 = 1, ρ_4 < 1, ρ_5 << 1
e_q(k)= e⁰_q · (1 − β_q(k))        # β = foul-trouble bench fraction of the quarter
φ_opp = (opponent offensive FT rate / league FT rate)^γ ,  φ_ref ≡ 1 by default
```

- Let `a_q` be the 7-vector of P(K_q = k). Then `a_q = a_{q−1} · T_q` with `T_q[k, k′] = Pois(k′ − k)` for k′ < 6 and the remainder on 6.
- **P(foul-out in quarter q) = a_q[6] − a_{q−1}[6].** P(foul-out by end of game) = `a_4[6]` plus the overtime step weighted by P(OT).
- Coach thresholds for β: 2 fouls in Q1, 3 in Q2, 4 in Q3, 5 in Q4 [P].

Calibration targets the fitted chain must reproduce:

| Target | Value | Source |
|---|---|---|
| Game-level continuation ratios | .492, .360, .192 | §5.3 [V] |
| Composite suppression (exposure × caution) at 4 and 5 fouls | 0.82, 0.50 of Poisson | §5.3 [D] |
| P(foul-out), typical starter | 1.38%; 0.35%–3.05% across `p_pf36` quintiles | §5.3 [V] |
| Timing of the 6th foul | Q3 2%, Q4 87%, OT 11%; median 1.7 min left | CoS-061 [P] |
| Implied per-quarter foul-out, typical starter | Q1 ≈ 0, Q2 ≈ 0, Q3 ≈ 0.03%, Q4 ≈ 1.2%, OT ≈ 0.15% | [D] |
| Conditional foul-out given ≥2 at Q1 / ≥3 at half / ≥4 at Q3 | 4.2% / 7.0% / 9.6% | CoS-061 [P] |

The composite suppression must be split into its exposure part (β) and hazard part (ρ) from stints (T5). Do not ship a plain Poisson: it overstates foul-outs 2.4×. `φ_ref` stays at 1: referee-crew effects are three times NO EDGE (CoS-061 §1.5).

### 7.4 Blowout-benching module

Fourth-quarter retention relative to a close game, for starters [P, CoS-061 §A3, minutes remaining entering Q4]:

| Margin entering Q4 | Leading | Trailing |
|---|---:|---:|
| 10–14 | 0.96 | — |
| 15–19 | 0.80 | 0.75 |
| 20–24 | 0.66 | 0.58 |
| 25+ | 0.34 | 0.34 |

```
e_4 = e⁰_4 · r(b(M_3), side) · (1 − β_4(K_3))
logit P(benched for Q4 | M_3, side, i) = a_side + b_side·(|M_3| − 15)_+ + c·coach_pull + d·closing_share_i + e·age_i
```

- Checkpoints within Q4 (8:00, 6:00, 4:00) use the finer CoS-061 table; a late-Q3 pull term is added for `|M| ≥ 25` at 3:00 Q3 (T6).
- Box-level cross-check [V]: full-game shortfall relative to a close game is −2.4 / −3.5 / −6.7 minutes at Q3 leads of 15–19 / 20–24 / 25+, and −2.5 / −4.7 / −7.1 when trailing. Same ordering; trailing teams pull earlier.
- Pregame marginal: `P(shortfall ≥ 6 | s) = Σ_b P(b(M_3) | s) · P(shortfall ≥ 6 | b)`. Table §5.2 is the empirical answer (27.2% for 15+ favorites down to 10.0%, 15.7% for 15+ underdogs).
- Bench players receive freed minutes in proportion to lagged garbage-time share (§7.5).

### 7.5 Garbage-time module and Cleaning the Glass

Garbage time is recomputed from PBP for all history. Two definitions are stored side by side: the repo rule (C11) and CtG's rule once its text is verified.

Forward-only CtG features (eligible from 2026-12-27; all require `captured_at_utc < tip` and `as_of_date < target_date`):

```
gt_min_share_i(d)   = 1 − MIN_ctg_i(d) / MIN_box_i(d)            # season to date, same games
ng_min_last_i(d)    = MIN_ctg_i(d) − MIN_ctg_i(d−1)              # non-garbage minutes of the latest game
gt_min_last_i(d)    = box minutes of that game − ng_min_last_i(d)
φ_opp(d)            = (opp OFFENSE FT Rate / Average-row FT Rate)^γ
usage_ng_i, psa_ng_i = CtG Usage, PSA                            # garbage-filtered skill rates
```

- Differencing needs consecutive daily captures. A missed day yields a multi-game aggregate; mark it and do not impute.
- Use garbage-filtered rates for skill and unfiltered minutes for exposure (CLA-006 §L8).
- Validation gate before any use: `gt_min_share` from CtG must agree with the PBP recompute to within 1 percentage point for players with ≥ 300 minutes. If it does not, the filter flag or the definition is wrong.

### 7.6 Minutes distribution

```
m = Σ_{q=1..4} e⁰_q · r_q(b(M_{q−1}), side) · (1 − β_q(K_{q−1})) + OT_minutes · 1[OT]
```

Enumerate exactly over (fine Q3 state × foul state × OT) or simulate ≥ 100k draws for any ≥ 97% claim (`MODEL_BLUEPRINT.md:48`). Add an exogenous early-exit atom: P(minutes < 15) = 0.75% for high-minute starters [V], independent of spread and fouls.

### 7.7 Stat given minutes and state

```
X | m, S ~ NB2( mean = θ_i · m · κ_S , dispersion r )
P(YES floor) = Σ_S Σ_m π(S) · P(m | S) · P(NB2 ≥ L)
```

`κ_S` is a per-minute efficiency multiplier by state, with κ < 1 on the blown-out side. Evidence: equal minutes loss, 81.6% vs 92.2% floor hit [V]. Without κ the model attributes the floor trap to minutes and misprices favorites.

### 7.8 Reference-relative rule (mandatory for any pregame use)

The served probability `h̄_i` for a leg already reflects the state mix of the player's recent games, `π_ref,i`. Only the *difference* between today's mix and that reference may move the probability.

```
solve α_i from:  Σ_S π_ref,i(S) · σ(α_i + δ_S) = h̄_i
p_struct        = Σ_S π_today(S) · σ(α_i + δ_S)
p_fbg           = h̄_i + λ · (p_struct − h̄_i)
```

- `π_ref,i` = state frequencies of the team's last 20 games (shrunk toward league mix with weight 5).
- `δ_S` (log-odds vs close), fitted on 2024-25 [V]: YES floors −1.01 (L20), −0.50 (L10), 0, +0.03, −0.13; NO ceilings +1.67, +0.60, 0, −0.03, +0.39. The L20 and L10 effects are stable across pregame buckets (−0.97 to −1.11 and −0.50 to −0.62).
- **Default λ = 0.** The reliability table suggests λ ≈ 0.25 for negative floor adjustments, but the out-of-sample Brier gain is zero. λ is raised only by the D4 gate.
- Never use the naive form `Σ π_today(S) · pooled_rate(S)`: it is significantly worse than doing nothing (§5.6).

### 7.9 Live checkpoint formula (the recommended product)

At checkpoint t (end of Q1, half, end of Q3, and 8:00 / 6:00 / 4:00 of Q4) with banked stat `x_t`, fouls `k_t`, team margin `M_t`:

```
P(X_F ≥ L | x_t, k_t, M_t) = Σ_R P(R | b(M_t), side, k_t, role_i, t) · P( NB2(θ_i · κ · R, r) ≥ L − x_t )
```

- `R` = remaining minutes. Its distribution comes from the stint table by state (means in §7.4; full PMFs from T6), with the foul-out mass from §7.3 moved to R's lower tail.
- The margin path from t forward uses §7.2 with the fourth-quarter mean reversion.
- Output is a **fair value only**. There are no live prop quotes on disk, so no ROI claim is possible (FBQ-586, FBQ-590).

### 7.10 Joint probability for same-game legs

```
P(all hit) = Σ_S π_today(S) · Π_j h_j(S) · c_within
```

The common state is the only source of positive dependence; within a state use `c_within ≤ 1` from the measured φ of −0.04 to 0. Expected size: P(≥ 2 misses among ≥ 3 same-team floors) is 1.24× binomial [V]. This supports the existing 1–2 legs-per-game default (`MODEL_BLUEPRINT.md:35`).

---

## 8. Schemas

All tables are parquet under a new research path (suggested `research/nba_specialist/fbg/`), written only by the implementing agent. Every row carries `built_at_utc`, `code_sha`, and `feature_max_ts`.

**`fbg_game_lines`** — one row per game.
`gid, event_id, tip_utc, slate_date_et, home, away, spread_home_close, total_close, n_books_close, close_snapshot_ts, close_lead_s, spread_home_open, total_open, open_snapshot_ts, source`
Constraint: `close_snapshot_ts < tip_utc`; reject `n_books_close < 5`.

**`fbg_stints`** — one row per (game, team, player, stint).
`gid, team, pid, stint_idx, t_in_s, t_out_s, period_in, period_out, margin_in, margin_out, pf_in, pf_out, lineup_hash, stint_ok`
Cleaning rules are those of CoS-061 §1.2 (drop "Offensive Foul Turnover" duplicates; majority-vote team attribution; reject games failing substitution consistency).

**`fbg_player_quarter`** — one row per (game, player, quarter incl. OT).
`gid, pid, team, q, starter, sec_on, pf_q, pf_cum_end, pts_q, reb_q, ast_q, tpm_q, team_margin_start_q, team_margin_end_q, on_court_at_q_end, garbage_sec_repo, garbage_sec_ctg, fouled_out_in_q`

**`fbg_params`** — fitted parameters, append-only.
`asof_date, family {margin, foul, bench, kappa, delta, ot}, key, value, se, n, train_min_date, train_max_date`
Constraint: `train_max_date < asof_date`.

**`fbg_pregame_pred`** — one row per (decision time, game, player).
`decision_ts, gid, pid, team, s_close_used, s_asof_ts, starter_status, starter_asof_ts, pi_today[5], pi_ref[5], p_L20, p_W20, p_ot, p_foulout_q1..q4, p_foulout_ot, p_bench_q4, p_short6, p_plus5, e_min, min_pmf[], params_asof_date`

**`fbg_leg_pred`** — one row per (decision time, leg).
`decision_ts, leg_id, ticker, side, stat, line, p_base, p_struct, lambda, p_fbg, alpha, vacated_min, surprise, ask, bid, mid, price_ts`

**`fbg_live_pred`** — as `fbg_leg_pred` plus `checkpoint, x_t, k_t, m_t, rem_min_pmf[]`.

**`ctg_daily_player`** — forward only.
`as_of_date, captured_at_utc, pid, team, ctg_min, mpg, usage, psa, ast_pct, tov_pct, box_min_to_date, gt_min_share, ng_min_last, gt_min_last, gap_days, filter_flag_recorded`

**`fbg_eval`** — one row per (design, fold, cell, metric).
`design, fold, cell, metric, n, n_games, n_dates, estimate, ci_lo_game, ci_hi_game, ci_lo_date, ci_hi_date, p_one_sided, q_bh, p_holm, prereg_sha`

---

## 9. Leak-free walk-forward test designs

### 9.1 Rules common to all designs

1. **Time.** Every feature row satisfies `feature_max_ts < tip_utc` and `≤ decision_ts`. Lines: the close-role snapshot (median T−4.4 min) for "at close" tests, the open-role snapshot for early tests. Never a post-tip line.
2. **Lagged statistics.** Player and team aggregates use games with `tip < target tip` only. Parameters carry `train_max_date < test date`.
3. **Slate date** = America/New_York date of tip. Joining on the UTC date instead matches only 587 games, against 2,450 with the ET date [V].
4. **Role.** Report results separately for confirmed-pregame starters and for the realized-starter proxy. Only the former may support a promotion.
5. **Outcomes.** Final box score; DNP and scalar/void settlements excluded and counted.
6. **Banned inputs.** `translated_main_fair` rows; closing prices as features in "early" tests; any CtG row with `as_of_date ≥ target_date`; any PBP-derived quantity from the target game in a pregame test.
7. **Uncertainty.** Paired differences with game-cluster **and** ET-date-cluster bootstrap, B = 2,000; both intervals must exclude zero.
8. **Multiplicity.** Benjamini–Hochberg q ≤ 0.10 across a design's preregistered cells for reporting; Holm ≤ 0.05 for promotion.
9. **Preregistration.** Cells, metrics and thresholds are committed before the test fold is scored. One scoring run per design.
10. **Negative controls** run with every design: (a) shuffle spreads across games within a slate date — the gain must vanish; (b) replace the close spread with the next game's spread for the same team — must vanish; (c) a feature from the target game's box score — must be flagged as a leak by a gain too large to be real.
11. **Evidence chain.** `frozen_evaluator` and `blind_recompute` as for every FBQ study; temp prediction dumps deleted.

### 9.2 Designs

| ID | Question | Train → test | Primary metric | Baseline | Pass bar |
|---|---|---|---|---|---|
| **D1** | Is the refit margin model better than `engine/blowout.py`? | Expanding monthly refit of σ; tests: 2025-26; 2026-27 to date once the backfill covers Oct–Nov 2026 | Brier and log-loss for `|M_F| ≥ 15/20/25`, and for `M_F ≤ −20`, `M_F ≥ 20` | Engine formula (C1–C2) | All five events better with both cluster CIs < 0 in each test season. Pilot already passes on 2025-26 (§5.1) |
| **D2** | Does the minutes module beat a lagged empirical minutes distribution? | 2024-25 → 2025-26 (box + real spreads); 2025-26 → 2026-27 monthly | CRPS of minutes; Brier of shortfall ≥ 6 and +5 | Player's last-20 minutes histogram | CRPS and both Briers better, CIs < 0. Pilot: ΔBrier −0.0021 / −0.0022 |
| **D3** | Are per-quarter foul-out and bench probabilities calibrated? | PBP: 2025-26 (≈1,232 clean games) → 2026-27, monthly expanding | Brier and reliability of P(foul-out by Q4), P(benched for Q4), CRPS of remaining minutes at each checkpoint | Plain Poisson fouls; state-free remaining-minutes template | Better than both baselines with CIs < 0; calibration slope 0.9–1.1; foul-out total within ±0.3 pp of actual |
| **D4** | Does the reference-relative adjustment improve leg probabilities? **One run only.** | F1: 2024-25 → 2025-26 on real-vig rows with real spreads; F3: forward Kalshi asks from the prereg date | Brier vs served `p_base`, vs B1 close, and vs Kalshi mid; hit − ask in three cells | `p_base`; market | Beat `p_base` **and** not worse than market, both CIs; ≥ 15 ET dates and ≥ 100 clean games in F3. Expected result: null |
| **D5** | Does the `blowout_high` exclusion help? | Forward-logger legs from 2026-12-17 on; F3 real asks | (hit − ask) kept minus dropped, by side (YES/NO) × team role (favorite/underdog) | Current gate | Gate retained only where kept − dropped > 0 with CI > 0. Otherwise propose a side-aware gate for owner review |
| **D6** | Is the live formula calibrated? | PBP checkpoints: 2025-26 → 2026-27 | Brier and reliability of `P(X_F ≥ L \| x_t, k_t, M_t)` at half and end of Q3, by state | Linear-pace remaining-stat baseline; pregame `p_base` | Better than both in the `|M_t| ≥ 15` states with CIs < 0, not worse elsewhere. Fair-value certification only |

D4's three preregistered cells: (i) YES floors, surprise ≥ +8, vacated minutes ≤ 15; (ii) YES floors on favorites with `|s| ≥ 10` (the legs the gate removes today); (iii) NO ceilings with vacated minutes ≤ 15, by surprise sign.

### 9.3 Power

- A hit-rate difference of 1 pp at p ≈ 0.91 needs about **10,200 legs per arm** for 80% power at one-sided 5% [D]. Clustering adds little (same-team φ ≈ 0.006).
- Available over two seasons: 1,478 legs in the cleanest underdog-surprise cell, 2,949 in favorite 12+. A 1 pp pregame effect is not certifiable this season or next.
- A 3 pp effect needs about 1,100 legs per arm: feasible. Live-state effects (5–11 pp) need a few hundred.
- Paired Brier differences on ~15k legs resolve about ±0.0001. That is enough to confirm a null, as §5.5 did.

### 9.4 Fold calendar and embargo

| Fold | Train | Test | Data status |
|---|---|---|---|
| A | 2024-25 | 2025-26 | Ready (box + real close lines) |
| B | 2025-26 | 2026-27 Oct 20 → present, monthly | PBP ready; lines need the Oct–Nov 2026 backfill |
| C | Everything before prereg date | Prospective ET dates after prereg | Forward logger: 44/100 clean games |

Embargo: drop the first 10 games of each player-season from test cells (lagged windows not yet filled). Exclude Nov 28–29 2026 as in every FBQ study. 2023-24 may be used for training box-level parameters without spreads but never as a spread-conditioned test fold.

---

## 10. Implementation tickets (prioritized)

Guardrails for every ticket: research paths only; derived parquet/JSON/pkl inputs; no SQLite open; no recorder, `:8787`, or live model contact; no network beyond what the ticket states; nice 15, ≤ 2 threads; no commit/push by the worker.

| # | Pri | Engine | Ticket | Inputs | Output | Acceptance |
|---|---|---|---|---|---|---|
| T1 | P0 | OpenCode | Build `fbg_game_lines` from the Odds API backfill | `data/odds_api_historical/{targets,game_snapshots}/sport=nba` | `fbg_game_lines.parquet` + unit tests | 2,450 / 2,450 regular-season games matched for 2024-25 and 2025-26; ET-date join; rerun when the backfill adds Oct–Nov 2026 |
| T2 | P0 | Freebuff | D1: margin-model refit and shadow comparison | T1, `team_games.pkl` | `fbg_params` (σ, OT logit, Σ), D1 eval rows, shadow JSON `{sigma: 13.5, total_scaling: false, continuity: true}` | Reproduces §5.1 within rounding; passes D1; **spec for owner, no edit to `engine/blowout.py`** |
| T3 | P0 | Freebuff | Replicate §5 as a saved, tested module with blind recompute | T1, `player_features.pkl` | Script + JSON + MD | Every §5 table reproduced; discrepancies listed; date-cluster CIs added; confirmed-starter subset reported |
| T4 | P0 | Freebuff | D5: gate audit, kept vs dropped | forward_logger ladders, F3 `quote_time_log`, results | D5 eval rows by side × role | Preregistered; ≥ 30 games per cell; report only until 100 clean games |
| T5 | P1 | OpenCode | Stint and player-quarter tables | `summary_slim/*.json`, `raw/nba_v2/summary/*.json` | `fbg_stints`, `fbg_player_quarter` | ≥ 99.5% of player-games within ±1 min of box; PBP fouls match box PF on ≥ 99.4%; foul-outs match box count ±3 |
| T6 | P1 | Freebuff | Fit the foul chain (ρ, β) and the bench hazard / remaining-minutes PMFs; run D3 | T5, T1 | `fbg_params` (foul, bench), per-quarter foul-out and bench probabilities per player | Passes D3; reproduces the §7.3 calibration targets |
| T7 | P1 | Freebuff | Live checkpoint calculator (§7.9), fair value only; run D6 | T5, T6 | Pure function + D6 eval rows | Passes D6; delivered as a shadow input spec for the cash-out engine (CLA-001/005); no live wiring |
| T8 | P1 | Freebuff | Estimate κ_S and the early-exit atom | T5, box panel | `fbg_params` (kappa) | κ for the blown-out side < 1 with CI excluding 1 out of sample |
| T9 | P2 | Data Guardian + OpenCode | CtG daily differencing and manifest fix | Daily CtG partitions | `ctg_daily_player`; manifest records the garbage-time filter flag and season | §7.5 validation gate vs PBP recompute; verify and file CtG's garbage-time rule text; check whether a foul/FT-drawn export exists |
| T10 | P2 | Freebuff | D4: reference-relative estimator, single preregistered run | T1, `fs_nba_base.parquet`, F3 | D4 eval rows | Run once; publish regardless of sign; λ stays 0 unless the bar is met |
| T11 | P2 | Freebuff | NO-ceiling vacated-minutes audit of the served model | forward tracker, `data/predictions/nba_*.json` | Calibration of served `cal_p` for NO legs by vacated-minutes band | Report whether the 5–6 pp proxy effect is already absorbed |
| T12 | P3 | Owner decision, then OpenCode | Passive live prop quote logger at Q1 / half / Q3 | Public read-only quote endpoints | Append-only JSONL outside the recorder | Requires explicit owner approval; no trading endpoints; must not touch the recorder or its DBs |

Sequencing: T1 → T2, T3, T4 in parallel → T5 → T6, T8 → T7 → T10. T9 and T11 are independent.

---

## 11. Do-not-retest list

Adding to `NEGATIVE_RESULTS.md:3526` ("Do not retest … blowout"):

1. Fixed or fitted **mean** minute shifts by P(blowout) (Oct 21, W36, Dec 16, FBQ-169).
2. Pregame structural minute simulators scored against the closing market (FBQ-363, 367, 610).
3. Pregame spread or `|spread|` buckets as a rung-level selector for floors or ceilings (§5.5; FBQ-448, 493, 615, 656).
4. Referee-crew foul multipliers (PPA-003, FBQ-085, FBQ-298).
5. Plain Poisson foul-out simulation (§5.3).
6. Pregame foul-trouble risk as a prop feature (FBQ-164, FBQ-586 F1/F2).

Still open and worth the compute: D1 (calibration fix), D5 (gate audit), D3/D6 (live fair value), T11 (vacated minutes on NO ceilings).

---

## 12. Unverified items and risks

| Item | Status |
|---|---|
| CtG garbage-time filter was ON for the 2026-12-26 export | [U] handoff note only; manifest silent |
| CtG's exact garbage-time rule | [U] not on disk |
| §5 numbers | [V] in-session, single run, no saved script, no blind recompute → T3 |
| Proxy rungs represent Kalshi ladder behaviour | [H] untested; T4/T10 use real asks |
| Realized `starter` equals confirmed pregame starter | [H] forward logger has `starter_status`; T3 reports the confirmed subset |
| τ = (0.25, 0.5, 0.75, 1) and the Q4 mean-reversion coefficient | [D] from three SDs; T2 estimates directly |
| ρ and β separately | [U] only their product is measured; T6 |
| Quarter-level tables from CoS-061, FBQ-586 | [P] not recomputed here |
| `asof()` in `models/nba_situ/features.py:299` is lagged | [U] not line-audited |
| Odds API backfill completeness | Harvester running at inspection; counts are as of the 12:41 PT manifest |
| Regime change (rule or officiating changes, tanking incentives) across seasons | Risk; residual SD moved 13.5 → 13.9 season to season |
| Playoffs | Not covered; rotations shorten and pull behaviour differs |

---

## Appendix A — condensed reproduction listing (not saved to disk)

Closing lines (DuckDB over parquet; `ROOT = data/odds_api_historical`):

```sql
WITH t AS (SELECT event_id, role, snapshot_ts, commence_time
           FROM 'ROOT/targets/sport=nba/game_snapshot_targets.parquet' WHERE role IN ('close','open')),
     g AS (SELECT snapshot_ts, event_id, home_team, away_team, bookmaker, market, outcome, point
           FROM read_parquet('ROOT/game_snapshots/sport=nba/*.parquet', union_by_name=true)
           WHERE market IN ('spreads','totals'))
SELECT t.role, g.event_id, any_value(g.home_team) home_team, any_value(g.away_team) away_team,
       any_value(t.commence_time) commence_time, any_value(t.snapshot_ts) snapshot_ts,
       median(CASE WHEN g.market='spreads' AND g.outcome=g.home_team THEN g.point END) spread_home,
       count(DISTINCT CASE WHEN g.market='spreads' AND g.outcome=g.home_team THEN g.bookmaker END) nb,
       median(CASE WHEN g.market='totals' AND g.outcome='Over' THEN g.point END) total
FROM t JOIN g ON g.snapshot_ts=t.snapshot_ts AND g.event_id=t.event_id
GROUP BY t.role, g.event_id
```

Steps:

1. Map the 30 Odds API team names to repo codes (`GS, NY, NO, SA, UTAH, WSH`, others standard). ET date = `commence_time` converted to America/New_York.
2. Join to `team_games.pkl` rows with `home == 1` on `(home code, away code, date)`. Team spread `tsp = spread_home` if home else `−spread_home`.
3. Game residual = `margin + spread_home`. Engine probability = C1–C2 verbatim. Refit = normal with SD from 2024-25, cut points at k − 0.5.
4. Players: `player_features.pkl`, `dnp == 0`, `min > 0`, sorted by `(pid, date, gid)`. High-minute starter = `starter == 1`, `min_ewm10 ≥ 30`, `n_prior ≥ 10`. Shortfall = `min − min_ewm10`.
5. Rungs per stat in {pts, reb, ast}: `q10`, `q90` = rolling 20-game quantiles of `shift(1)` values, `min_periods = 15`. Floor rung = `floor(q10)` (dropped if < 1); hit = `stat ≥ rung`. Ceiling rung = `ceil(q90) + 1`; hit = `stat < rung`.
6. States on the team's final margin, cut at ±9.5 and ±19.5. Blowout state for attribution = `garbage_secs > 0` or `|margin_q3| ≥ 15` or `|margin| ≥ 20`.
7. Surprise = `tsp − rolling-20 mean of shift(1) tsp` per team (`min_periods` 8–10).
8. Logistic tests: scikit-learn `LogisticRegression(C=1)` on standardized features, train `season == 2024`, test `season == 2025`; paired Brier/log-loss differences with a 1,000–2,000 draw game-cluster bootstrap.
9. Reference-relative test: `π_today` and `π_ref` from Φ at the cut points with SD 13.5 (or realized trailing state shares, shrunk 20:5 toward (.09, .16, .50, .16, .09)); `δ` = train-fold state log-odds minus the close state; α by bisection; `p = Σ π_today · σ(α + δ)`.
10. Poisson foul check: λ = `p_pf36 · min_ewm10 / 36`; compare `1 − PoisCDF(5; λ)` with the actual foul-out rate.
