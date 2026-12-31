# FBQ-980: Coach-Trait Persistence Screen — Which Rotation Microstructure Stats Are Stable Enough to Model?

- Study: `FBQ-980` | generated: 2026-12-30 | seed: 9802026 | B=2000 game+ET-date clustered bootstrap
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- Formal tests: 17 reliability stats + 4 OOS ROI cells | BH q<=0.05: 0 | Holm<=0.05: 0 | coverage gate=False

## Bottom line (strongest counterargument first)

**Counterargument:** Rotation microstructure is observable and already embedded in the market: starter minutes share, bench share and rotation concentration are priced into prop lines (season minutes, starter status, team context are line inputs). Coaches change rotations with fouls, matchups and blowouts, and even where a trait is modestly persistent, the exact ceil taker fee plus the spread<=0.05 filter exceeds any residual. Split-half reliability measured inside a single 5-week window is not cross-season stability; with no multi-season box data locally, cross-season persistence cannot be verified. The market may already price this signal, and fees/spread exceed any remaining advantage.

**Empirical result:** Several minute-allocation traits ARE moderately persistent within the Dec-2026 window (starter minutes share ρ=0.78, 95% CI[0.64, 0.88]; top-7 minutes share ρ=0.73, CI[0.53, 0.85]), but they do not convert to a tradeable edge: expanding walk-forward OOS on real Dec-2026 Kalshi asks returns **ROI -13.16% (n=4,442 bets, 16 ET dates)**, with both game-clustered CI[-0.20, -0.06] and ET-date-clustered CI[-0.18, -0.08] entirely below zero. Brier/logloss of the coach model ≈ Kalshi mid (0.1461 vs 0.1461). No multiplicity-corrected cell passes (BH q=1.0, Holm q=1.0 across all 4 tested cells).

**Verdict: NO EDGE**; confidence: moderate-high for NO EDGE on the coach-trait ROI hypothesis (adequately evaluated at real prices; all ROI gates fail); low-to-moderate for the persistence conclusion beyond the Dec-2026 window (within-window only, no cross-season verification).

## Data & Fixed Split

- NBA box player games (`research/runpod_gpu/batch10_build/nba_box_player_games.parquet`): 2026-11-18..2026-12-26, 36 ET dates, 256 games, 5,545 non-DNP player-rows, 30 teams, 512 team-games.
- NHL box player games (`.../nhl_box_player_games.parquet`): 2026-10-16..2026-12-26, 67 ET dates, 492 games, 984 team-games (reliability reported for NHL box only; OOS pricing is NBA because NHL player-prop quote depth is thin).
- Game level (`.../batch19_build/data/nba_games.parquet`): 2023-10-24..2026-12-26, 521 dates.
- **Multi-season coverage limitation:** box player-game data covers only Nov-Dec 2026 (NBA) and Oct-Dec 2026 (NHL). No multi-season box player-game data is available locally, so the full-season expanding walk-forward (train pre-2024-25 -> test 2024-25, ...) **cannot be executed** and is reported as a limitation rather than extrapolated.
- **Coach identity limitation:** no head-coach names exist in local box/PBP; coach is proxied by the team (team-coach regime). Mid-season coach changes are not isolated.
- Pricing (real, read-only): `research/model_continuous/quote_time_log/log/snap_*.parquet` real Kalshi asks (NBA prop_points/rebounds/assists/threes), ET slate dates from `game_date_pt`, Dec 3-26 2026; outcomes from `research/forward_tracker/results.jsonl` (ticker-exact join, 15,223 of 18,775 NBA results matched = 83.0%). Book consensus `prop_lines` ends 2026-04-12, so there is **no real book-pricing overlap with the box window**; `B1_market_close` is unavailable for the eval window and Kalshi mid is used as the market comparator (documented).
- Holdout respected: eval window Dec 3-26 only; no Dec 27+ data read/fit; no Nov 28-29 fitting (box window starts Nov 18); strictly prior-information expanding walk-forward; zero game overlap; DNP excluded.

## Pre-Registered Primary Test

Starter minutes share in blowouts: split-half reliability > 0.5 (team first-half vs second-half of window, bootstrap CI). Result: ρ=0.58, CI[0.25, 0.82] — point estimate above 0.5 but CI lower bound well below 0.5 and wide (only 23 teams with >=4 blowout games), so **not conclusively reliable**.

## Rotation Microstructure Reliability (NBA team-coach proxy, split-half = first vs second half of team's window games; B=2000 team bootstrap)

| stat | split-half rho | 95% CI (boot) | odd/even rho | n teams | reliable (rho>0.5, ci_lo>0) | ci_lo>0.5 |
|---|---|---|---|---:|---|---|
| starter_min_share | +0.7761 | [+0.6351, +0.8779] | — | 30 | YES | YES |
| bench_min_share | +0.7761 | [+0.6351, +0.8779] | — | 30 | YES | YES |
| top7_min_share | +0.7322 | [+0.5293, +0.8506] | — | 30 | YES | YES |
| second_unit_min_share | +0.7322 | [+0.5293, +0.8506] | — | 30 | YES | YES |
| top3_min_share | +0.6801 | [+0.3932, +0.8377] | — | 30 | YES | no |
| rotation_depth | +0.6500 | [+0.4077, +0.8088] | — | 30 | YES | no |
| starter_pts_share | +0.6770 | [+0.4527, +0.8398] | — | 30 | YES | no |
| bench_pts_share | +0.6770 | [+0.4527, +0.8398] | — | 30 | YES | no |
| blowout_starter_min_share | +0.5844 | [+0.2464, +0.8154] | — | 23 | YES | no |

starter/bench are complements (one signal); top7/second_unit are complements (one signal). Effectively **two independent strongly-reliable signals**: starter-minute share and rotation concentration (top-7 share). Month-to-month (Nov vs Dec) correlations are 0.58-0.69 across the eight minute-share stats.

## Whitelist of Reliable Traits (for later studies)

Strong (split-half rho>0.5 AND bootstrapped CI lower bound > 0.5):
1. `starter_min_share` (team starter minutes / team minutes) — ρ=0.78, CI[0.64, 0.88]
2. `top7_min_share` (top-7 players' minutes share / rotation concentration) — ρ=0.73, CI[0.53, 0.85]

Plus their exact complements (`bench_min_share`, `second_unit_min_share`) carry identical information. `blowout_starter_min_share` is suggestive (ρ=0.58) but the CI is too wide to certify (>0.5 not established). All conclusions are within-window (Nov-Dec 2026); cross-season stability is unverified due to missing multi-season box data.

## OOS Eval (Dec 3-26, 2026, real Kalshi asks, expanding walk-forward)

- For each game/date, coach trait = team mean starter_min_share over strictly-prior box games (min 3 prior games); no lookahead.
- Candidate bets: NBA player OVER/UNDER props (pts/reb/ast/3pt) at the latest pregame Kalshi ask (ticker-exact quote->results->box join), spread<=0.05, ask in [0.05,0.95], DNP excluded.
- Model: Kalshi mid + expanding OLS tilt beta*(trait - prior mean trait), beta refit each date from strictly-earlier settled bets (min 20); bet only when expected profit after exact ceil taker fee `ceil(0.07*p*(1-p)*100)/100` > 0.
- B1_market_close unavailable for this window (book consensus ends 2026-04-12); Kalshi mid used as market. No maker-ROI claim (taker-only; no shadow-fill sim).

| metric | value |
|---|---|
| placed bets | 4,442 |
| ET dates | 16 (>=15: yes) |
| total profit ($1 stakes) | -$584.61 |
| ROI (post-fee) | -13.16% |
| ROI game-clustered 95% CI | [-0.2006, -0.0636] (105 clusters) |
| ROI ET-date-clustered 95% CI | [-0.1801, -0.0752] (16 clusters) |
| Brier model vs market mid | 0.146082 vs 0.146083 |
| logLoss model vs market mid | 0.462201 vs 0.462206 |
| model beats market (Brier & logLoss) | No (essentially tied) |

## Multiplicity & Gates

Cells tested: 4 (PTS/REB/AST/3PT × UNDER side; no OVER bet cleared the ask+fee bar). All mean profits negative (-0.06 to -0.19 per $1); one-sided p vs zero ≈ 0.88-1.0; BH q=1.0, Holm q=1.0 for every cell. Zero cells pass BH q<=0.05 or Holm q<=0.05.

## Pass/Fail Gate

| gate | required | result |
|---|---|---|
| fee-adjusted OOS ROI > 0 | yes | -13.16% FAIL |
| n >= 50 bets | yes | 4,442 PASS |
| >= 15 ET dates | yes | 16 PASS |
| game-clustered CI lo > 0 | yes | -0.20 FAIL |
| ET-date-clustered CI lo > 0 | yes | -0.18 FAIL |
| BH q <= 0.05 & Holm q <= 0.05 | yes | 1.0 / 1.0 FAIL |
| consistent direction across full-season folds | n/a | not available (no multi-season box data) |
| beats B1_market_close & Kalshi mid on Brier/logLoss | yes | No (B1 unavailable; tied vs mid) FAIL |

**Verdict: NO EDGE** (adequately evaluated at real prices; gate fails comprehensively). Not DEPLOYABLE FIX (no replicated calibration/process improvement). Not INCONCLUSIVE on ROI (sample sufficient) — but INCONCLUSIVE on cross-season persistence (no multi-season box data locally).

## Interpretation

Rotation minute-allocation traits are moderately persistent within a single 5-week window, but persistence is not profitability: the market prices starter/rotation patterns, and the exact taker fee plus spread overwhelms any residual after selection. The within-window reliability is likely inflated relative to true cross-season stability (rosters, injuries, matchups change), which cannot be verified here because multi-season box player-game data is not available locally.

## Next Branches

1. **Live in-game trigger:** at the first actual Q1 substitution / star exit, re-estimate the inheritor's remaining minutes and usage live, and trade live Kalshi props only after a fill-conditional maker adverse-selection simulation (E[y | ask crosses bid pretip], strict min ask <= L at bid and bid+1c) — no maker-ROI claim until that sim clears the fill-adverse-selection pricing (-0.81pp to -2.19pp).
2. **Obtain multi-season box + head-coach names** to (a) verify true cross-season coach-trait stability and (b) run a pre-registered full-season expanding walk-forward on a >=15-ET-date forward window with hierarchical shrinkage across coach rosters.

## Artifacts

- Script: `research/freebuff_runs/fbq980_feat_coach_trait_persistence_screen.py`
- Metrics: `research/freebuff_runs/fbq980_feat_coach_trait_persistence_screen.json`
- Report: `research/freebuff_runs/fbq980_feat_coach_trait_persistence_screen.md`
- OOS predictions CSV: not kept (verdict is NO EDGE, below EDGE/DEPLOYABLE threshold).
- Guardrails honored: no translated_main_fair/synthetic-ask ROI; real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded; read-only inputs; no SQLite writes; no Dec 27+ holdout; no Nov 28-29 fitting; no maker-ROI claim; no live bets or trading APIs; all outputs inside `research/freebuff_runs/`.
