# MODEL_V2 — architecture for "priced at 50%, really 80–95%"

Status: 2026-10-21. Owner: architecture worker. Code: `engine/` (new), plus the existing modules mapped below.
Evaluation: `research/engine/PREREG_ENGINE_R1.md` (frozen before results) → `research/engine/RESULTS_R1.md`.

## 0. Strongest counterargument first

~900 pre-registered tests on ~830k real closing prop quotes (edge-lab R1–R3, projection v4, methods M1, game lines)
produced **zero** survivors. Market-anchored models add only 0.1–0.2% log loss. A projection model that says "80%" when
the close says "50%" has, every time we checked, been the one that was wrong (methods M1: B2 rows the model put at
80–90% hit 50–52%). So the north star is not reachable by a better stat model of the *closing* line. Confidence that any
pure projection change gets there: **< 5%**.

Where a real 50→80 gap *can* exist is narrow and mechanical:
1. **Information the price has not absorbed yet** (injury/lineup news, starter changes) — speed edge, not modeling.
2. **A venue that is not the market** (Dabble pick'em fixed payouts, Kalshi books with thin makers, a single stale book).
3. **A strike the venue prices off the wrong distribution** (alt ladders, Kalshi strike ladders far from the main line).
4. **Joint mispricing** (parlays where the venue multiplies marginals while the true joint differs).

So V2 is built as a *market-first* engine: start from the sharp fair price, and only move off it when a specific,
logged mechanism (news, venue lag, strike distance, correlation) says the venue is wrong. The projection stack becomes
the source of distribution *shape* (for alt strikes and joints) and of residual information, not of the headline level.

## 1. Layered architecture (data flows top → bottom)

```
 L0 sources ─► L1 point-in-time store ─► L2 distribution engine ─► L3 market layer ─► L4 event layer
                                                                                      │
 L9 registry/eval ◄─ L8 tickets/sizing ◄─ L7 venue ◄─ L6 selection/abstain ◄─ L5 calibration
```

### (a) L1 — Data layer and point-in-time feature store
- **Rule:** every feature row carries `asof` (and `team_asof`) strictly earlier than the game day; every live feature
  carries `available_at` (wall clock it was first observable). A feature registered without `available_at`, or with
  `available_at >= start`, is rejected (`engine/feature_store.py: register_feature`, `--audit` CLI must show 0 violations).
- Historical substrate: `data/projection_cache/*_predictions.pkl` / `*_scored.pkl` (v4 panels with as-of guards),
  `data/engine/quotes_<lg>.pkl` (built by `engine/data.py` from `odds_hist.eval.contracts`: one row per contract×book,
  latest quote ≤ start−5 min, outcome attached for grading only).
- Live substrate: recorder `data/snapshots.db` (`line_snapshot`, `kalshi_ladder_snapshot`, `news_event`), app
  `data/master.db` (`quotes`, `events`, `pick_log`). Recorder captures every minute (Pinnacle/FanDuel/Bovada fast-poll
  T-90m). Quotes keep capture timestamps → they are features with `available_at` by construction.
- Existing modules: `recorder/*`, `odds_hist/*`, `models/projection_v4/panels.py` (lagged features), `models/nba_situ`,
  `models/nhl_situ`, `nfl_factors` (situational features, other workers), `models/nhl_r2` (pbp/shift shot-rate panels).
- Known leakage hazards (frozen into the audit): revised box scores (no publication timestamp), closing spread/total used
  as context (known only at kickoff), same-day earlier games, data-vintage xG.

### (b) L2 — Per-stat full-distribution engine (opportunity × rate, coherent per game)
- **Opportunity model** (minutes / TOI / snaps·routes·targets): EWMA3 + ridge + XGB walk-forward (projection v4,
  `models/projection_v4/fit.py`). Opportunity carries 30% (NBA points), 74% (NFL receptions), ~3% (NHL SOG: shot *rate*
  dominates) of error — so NFL work goes to opportunity, NBA to per-minute rate, NHL to shot rate (`models/nhl_r2`).
- **Rate model**: empirical-Bayes shrinkage toward position/role priors (`rate_eb`), ridge/XGB alternatives; the
  methods round (M1, DGB = LightGBM mean + gamma variance) is the distributional-boosting candidate.
- **Count distribution**: NB with dispersion fit on earlier out-of-fold residuals; Normal/EDF for yards; zero-inflation
  only where DNP/role risk is real (NFL WR3/TE2, NBA bench). CMP was not adopted: NB dispersion already covers
  over-dispersion; under-dispersion is not observed in these markets (NHL SOG α≈0.1).
- **Coherence**: `engine/sim.py` draws all legs of a game jointly through a Gaussian copula whose correlations come from
  the parlay lab's fitted rhos (`data/parlay_corr_v1.json`: same player SP≈+0.26, teammates TM-S≈−0.04, opponents≈0),
  with nearest-PSD repair. Alt ladders are read off the same marginal → monotone by construction. Team totals are the sum
  of player draws plus a residual, so player and team markets can't contradict each other.
- Usage redistribution under absences (`models/lab/vacated*.py`, VACATED_USAGE_RESULTS) feeds opportunity means when the
  event layer fires.

### (c) L3 — Market layer (fair price first)
- **Sharp consensus fair**: median of independently de-vigged books at the identical strike (proportional and power
  de-vig in `engine/market.py`); Pinnacle preferred live (`top_lists.anchor`, gap-scan prereg); DraftKings never a
  reference (403 policy).
- **Leave-one-out consensus** per book (`engine/market.outlier_bets`) — the venue-disagreement signal (E3).
- **Strike interpolation**: fair at an unlisted strike = NB/Normal/Skellam anchored to the main-line fair
  (`models/lab/kalshi_alt.fair_probability`, earlier-season dispersion artifact) → `engine/market.offstrike_bets` (E4).
- **Line-as-prior Bayesian blend**: `logit p = logit m + w_k·(logit p_model − logit m)`, with trust `w_k ≥ 0` learned per
  sport × stat × gap bucket on earlier seasons (`engine/blend.py`, E2), then beta calibration. The prior is that w is
  small and *falls* with gap size (big disagreements are usually our error); the model only gets weight when an
  information flag is present (news, missed_previous, role_change, lineup capture) — methods M1 "MAB" is the
  heteroscedastic variant of the same idea (`models/methods_m1/core.MAB`).

### (d) L4 — News / lineup event layer
- `recorder/news.py` news detector + per-book lag (`paper:news_lag`), injury-report membership transitions,
  DailyFaceoff/RotoWire lineup capture (`models/nhl_r2/capture.py`), X news latency study (worker 0819f137,
  `research/data_sources/X_NEWS_LATENCY.md`).
- When an event fires: (1) mark stale venue quotes (quote captured before the event, sharp book moved after);
  (2) recompute opportunity for teammates via vacated-usage redistribution; (3) emit a candidate with
  `cause:stale-after-news` into the gap scanner. This is the most plausible 50→80 mechanism and is measured forward only.

### (e) L5 — Calibration layer + uncertainty score
- Per sport × market × strike-distance bucket: beta calibration (Kull) default, isotonic when N > 5k, fit on earlier
  folds only (`engine/calibrate.py`); conformal residual quantiles from methods M1 (`conformal_confidence`).
- **Gap-bucket calibration is the north-star gauge**: for every frozen forecast family, realized hit vs claimed p vs
  market p by gap bucket ([3,6), [6,10), [10,20), ≥20 pts) — `engine/harness.gap_calibration`; live equivalent
  `top_lists.gap_calibration` → `apply_proven` (a bucket is "proven" only with N ≥ PROVEN_N and lower CI > break-even).
- Uncertainty score per leg = sd of p across the 9 opportunity×rate components (M1 Q2 agreement), books count, strike
  distance in fitted sd, age of the reference quote, and whether an information flag exists.

### (f) L6 — Selective betting (abstain by default)
- A leg is eligible only if: calibrated gap ≥ learned threshold for its bucket **and** the bucket's out-of-sample
  calibration is proven **and** uncertainty below the learned cutoff. Thresholds are learned on earlier seasons and
  frozen (M1 risk-coverage curves show none of the scores yet produces positive ROI at any coverage — so today the
  engine abstains on pure-model gaps and only passes mechanism gaps).

### (g) L7 — Venue layer (`engine/venue.py`, stdlib, importable by the app)
- Dabble: decimal two-sided price → venue implied; standard-1.0x proxy only (docs/DABBLE_PRICING.md); entry
  break-evens 2-pick 57.7%, best all-in 53.4%.
- Kalshi: cost = ask + ceil-cent(0.07·ask·(1−ask)); break-even = cost; combo fee is one fee on the combo, not per leg.
- Sportsbooks: decimal/American break-even; parlay payout multiplies decimals.
- Alt strikes on Kalshi priced via L3 interpolation (`recorder/kalshi_alt_*`, `paper:kalshi_alt`).

### (h) L8 — Correlation/copula parlay engine and ticket constructor (`engine/parlay.py`)
- Joint probability from the L2 simulator; leg addition by the T1 rule (add B iff P(B|A)·D_new/D > 1, evaluated at the
  *lower* probability p − k·sd). 10/12/16-leg constructor; ≤2 legs per game unless correlation fitted.
- Sizing in dollars: fractional (¼) Kelly on the *joint* simulated return distribution, ≤1% bankroll per ticket, ≤3% per
  day, plus a sensitivity line "EV if every leg is 2 pts worse" (a 12-leg ticket that looks fair loses ~26% under that —
  PARLAY_MATH_DEEP). Explicit "no bet" when EV ≤ 0 at p_lower.
- Integrates parlay lab (worker 545978f5): `parlay_lab/calib.py` (70–95% leg calibration), `dependence.py` (rho fits),
  `tickets.py` (construction rules) — engine consumes their artifacts (`data/parlay_corr_v1.json`,
  `data/parlay_calib_v1.json`) instead of refitting.

### (i) L9 — Evaluation harness + model registry
- `engine/harness.py` is the single plug-in point: any worker supplies a bet/forecast frame
  (`event_id, season, win, price, p_model, p_market`) and gets N/games/hit/implied/ROI with game-clustered bootstrap
  CI, 2025+ split, Δlogloss vs market, gap-bucket calibration, go-rule verdict. Median-book price is primary; best price
  is secondary (and unavailable historically — never relabelled).
- `engine/registry.py`: append-only `data/engine/registry.jsonl` of model id, version, params, sha256 of the frozen
  forecast file; `verify()` re-hashes; duplicates with a different hash are refused. Original forecasts are never
  edited (live analogue: `pick_log` + p0 ledger, `edge_log.log_legs`, `pregame_freeze.py`, `models/pick_tracking.py`
  CLV vs last pregame quote).
- Rigor: pre-register and commit first; fit on earlier seasons; one BH per round (q 0.10); 2025+ separate; paper go
  rule N ≥ 200, CLV win CI excludes 50%, ROI CI lower > 0.

### (j) Creative hypotheses (each pre-registered before testing)
| ID | Idea | Status |
|---|---|---|
| E3 OUTLIER | One book vs leave-one-out consensus at the same strike; bet the outlier at its own price | R1, historical |
| E4 OFFSTRIKE | A book hangs a different strike than consensus; consensus distribution prices it | R1, historical (2025+) |
| E1 GAPCAL | Does a big model-vs-market gap ever mean a big *true* gap? (north-star gauge) | R1 |
| E2 TRUST | Learned trust weight per gap bucket (expect w→0 at big gaps) | R1 |
| E5 AGREE | Outlier signal confirmed by an independent projection | R1 |
| E7 MOVE | Line-move velocity beyond the latest price | R1 (underpowered) |
| X1 META | Meta-model predicting *where the market is wrong* (features: books count, cross-book dispersion, strike distance, overround, time-to-start, market attention) | next round; needs R1 outputs as features |
| X2 SOFT-DISAGREE | Cross-book no-vig dispersion as an uncertainty feature (high dispersion → abstain or bet the sharp side at soft books) | live via gap scan |
| X3 REPORT-NLP | Injury-report language ("questionable—expected to play" vs "game-time decision") → play probability | needs timestamped report archive (forward) |
| X4 COACH-QUOTE | Coach minutes-restriction quotes in beat-writer posts (X latency study) | forward |
| X5 FOUL-SIM | Rotation simulation under foul trouble (pbp foul timing → minutes distribution for high-foul bigs vs ref crew) | uses nba_situ ref features; R3 ref crew was null |
| X6 LADDER-TAIL | Kalshi/alt tails priced off a Normal when true is NB-skewed: far over strikes systematically cheap/expensive | `paper:kalshi_alt` forward |
| X7 JOINT-TAX | Venue multiplies marginals for same-player legs (SP rho ≈ +0.26) → same-player stacked overs underpriced on pick'em | testable with parlay lab rhos + Dabble payouts |
| X8 CLOSE-CHASE | Bet at T-6h only where model predicts the *direction of close movement* (CLV model), not outcomes | needs multi-snapshot history; recorder now builds it |

## 2. Workstream map (integrate, don't duplicate)
| Component | Owner / module | Engine use |
|---|---|---|
| NBA/NFL/NHL factor rounds | `models/nba_situ`, `models/nhl_situ`, `nfl_factors` (preregs in research/*_factors) | features into L1 with `available_at`; results via harness |
| NHL shot-rate R2 | `models/nhl_r2` | NHL L2 rate model |
| Modeling methods M1 | `models/methods_m1` (MAB, DGB, conformal) | L3 blend variant, L5 conformal, L6 scores |
| Edge lab R1–R3 | `edge_lab/*` | negative priors; their bet frames can run through harness |
| Kalshi / prediction markets | `recorder/kalshi_alt*`, `models/lab/kalshi_alt.py` | L3 interpolation, L7 Kalshi venue |
| Parlay calibration | `parlay_lab/*` | L5 70–95% calibration, L8 rho |
| Per-sport Top 50 / Top 100 | `top_lists.py`, `daily_top50.py` | consume L5 proven buckets (`apply_proven`) and L6 eligibility |
| Live gap scanner | `research/edge_lab/PREREG_GAP_SCAN.md` (`paper:gap_scan`) | live L3/L4/L7 path; E3/E4 survivors would sharpen its causes |
| News lag | `recorder/news.py`, `paper:news_lag` | L4 |
| Pick tracking | `edge_log.py`, `pregame_freeze.py`, `models/pick_tracking.py` | L9 forward grading/CLV |
| Serving | `models/registry.py` (v1/v2 runtimes), `models/v2/*` | unchanged; engine outputs enter only after OOS proof |

## 3. Data sources and Firecrawl
Free routes first (official APIs, ESPN/NHL JSON, nflverse CSV, cached raw). Firecrawl (Blaine's plan, shared
4,900 credits, ≤600 for this worker) is a **fallback only** for JS-rendered pages that cannot be fetched otherwise,
respecting robots.txt and terms. Candidate unlocks: NBA official injury report history pages, team depth-chart pages
that render client-side, RotoWire/DailyFaceoff pages if their static fetch fails (already captured statically today),
NBA referee assignment pages if static fetch fails. Credits used by this worker so far: **0** (the Firecrawl skill file
was not present on the box at build time; nothing in R1 needed it).

## 4. Build status / results

Built offline modules (`engine/*.py`; usage and caveats in `engine/README.md`):

- `data.py`, `feature_store.py`: cached inputs and earlier-only features.
- `sim.py`, `market.py`, `blend.py`, `calibrate.py`: joint simulation, market surfaces, blending and calibration.
- `opportunity.py`, `news_opp.py`: opportunity estimates and the forward news paper cohort.
- `venue.py`, `parlay.py`: venue pricing, ticket construction and portfolio sizing.
- `harness.py`, `registry.py`, `r1.py`: evaluation, frozen-model registry and R1 runner.
- `tailcal.py`, `tail_runtime.py`, `injury_hist.py`: served-tail study, runtime calibration/play adjustment and official injury-history table.

**R1: 25 registered tests, 0 survivors**, one BH family; game-clustered bootstrap (5,000 draws).
C1 gap ≥ .10 and E2 trust-blend selections have negative ROI in all sports.
NBA C1 at ≥20 percentage-point gap: model 79.6% vs hit 53.1% vs market 50.1% (N=3,401).
Large gaps mostly measure model error. Full results: `research/engine/RESULTS_R1.md`.

| R1 selection | N | ROI [95% CI] | p / BH q | Result |
|---|---:|---|---|---|
| C1 gap ≥ .10 / NBA (E1) | 9,873 | −2.92% [−5.10%, −0.82%] | .996 / .996 | NO GO |
| C1 gap ≥ .10 / NHL (E1) | 1,062 | −0.38% [−5.67%, 4.63%] | .556 / .948 | NO GO |
| C1 gap ≥ .10 / NFL (E1) | 2,528 | −0.41% [−4.77%, 3.84%] | .569 / .948 | NO GO |
| E2 trust-blend / NBA | 18,747 | −1.86% [−3.19%, −0.55%] | .995 / .996 | NO GO |
| E2 trust-blend / NHL | 1,603 | −2.87% [−6.54%, +0.84%] | .935 / .996 | NO GO |
| E2 trust-blend / NFL | 2,821 | −2.06% [−7.59%, +3.33%] | .772 / .966 | NO GO |
| E3 NHL τ=.03 | 153 | +11.4% [−5.29%, +27.51%] | .093 / .446 | Lead only; not a survivor |
| E4 NHL τ=.03 | 49 | +19.1% [−1.84%, +37.33%] | .037 / .446 | Lead only; not a survivor |
| E5 NBA agreement | 1,039 | +5.5% [−0.70%, +11.84%] | .045 / .45 | Lead only; not a survivor |

**TAILCAL:** served distributions are calibrated across the full ladder, but overconfident at book-hung strikes.
Season A (2024–25) fits; season B (2025–26) is out of sample. Cells show claimed probability → observed hit rate
(N rows) for the more-likely side. After = market_blend when an exact-strike no-vig fair exists, otherwise
book_strike (or beta where no book-strike map exists). Honest actual-strike calibrators almost never claim 80%+.
Rows within a player-game are dependent; N is not independent bets. Summary copied from `research/engine/TAILCAL.md`.

| Market | Set | 80–90 raw claim→hit (N) | 90–95 raw | 95+ raw | 80–90 after | 90–95 after | 95+ after | After method |
|---|---|---|---|---|---|---|---|---|
| nba\|player_points | ladder | 85.4%→86.2% (138909) | 92.7%→93.7% (119025) | 99.1%→99.3% (795935) | 85.4%→85.9% (131296) | 92.7%→93.0% (105678) | 99.3%→99.3% (815688) | beta |
| nba\|player_points | actual | 83.5%→67.9% (667) | 91.5%→69.0% (29) | 95.4%→25.0% (4) | — (0) | — (0) | — (0) | market_blend |
| nba\|player_rebounds | ladder | 85.4%→85.9% (54106) | 92.7%→93.1% (44464) | 99.2%→99.2% (326250) | 85.4%→86.1% (54198) | 92.7%→93.2% (44003) | 99.2%→99.2% (325253) | beta |
| nba\|player_rebounds | actual | 83.7%→64.5% (361) | 92.0%→80.0% (35) | 96.4%→58.8% (17) | 80.6%→100.0% (1) | — (0) | — (0) | market_blend |
| nba\|player_assists | ladder | 85.4%→85.6% (36705) | 92.7%→93.0% (29663) | 99.3%→99.2% (236137) | 85.4%→85.6% (36139) | 92.7%→93.0% (29084) | 99.3%→99.2% (236962) | beta |
| nba\|player_assists | actual | 83.4%→70.5% (264) | 92.4%→56.5% (23) | 97.0%→60.0% (5) | 80.4%→0.0% (1) | — (0) | — (0) | market_blend |
| nba\|player_threes | ladder | 85.3%→85.5% (23191) | 92.7%→93.0% (19170) | 99.3%→99.3% (165637) | 85.3%→85.6% (23015) | 92.7%→93.0% (18848) | 99.3%→99.3% (165637) | beta |
| nba\|player_threes | actual | 83.1%→67.0% (179) | 92.0%→50.0% (18) | 96.7%→100.0% (2) | 81.2%→82.6% (23) | — (0) | — (0) | market_blend |
| nhl\|player_shots_on_goal | ladder | 85.3%→85.0% (46209) | 92.7%→92.5% (35444) | 99.4%→99.3% (321771) | 85.3%→85.0% (46503) | 92.7%→92.5% (35995) | 99.4%→99.3% (321349) | beta |
| nhl\|player_shots_on_goal | actual | — (0) | — (0) | — (0) | — (0) | — (0) | — (0) | market_blend |
| nhl\|player_points | ladder | 84.9%→84.5% (20064) | 92.9%→93.0% (15448) | 99.4%→99.4% (198449) | 84.9%→84.4% (19885) | 92.9%→92.9% (15206) | 99.4%→99.4% (198834) | beta |
| nhl\|player_points | actual | — (0) | — (0) | — (0) | — (0) | — (0) | — (0) | beta |

### Play probability

| Official report status | N | Played | P(play) | 2024-25 | 2025-26 |
|---|---:|---:|---:|---:|---:|
| Out | 14,172 | 5 | 0.04% | 0.0% | 0.1% |
| Out (G League) | 6,259 | 22 | 0.35% | 0.5% | 0.2% |
| Doubtful | 437 | 3 | 0.69% | 1.6% | 0.0% |
| Doubtful (G League) | 138 | 4 | 2.90% | 2.7% | 3.0% |
| Questionable | 2,938 | 1,522 | 51.80% | 49.7% | 54.4% |
| Questionable (G League) | 362 | 90 | 24.86% | 23.6% | 25.9% |
| Probable | 1,213 | 1,137 | 93.73% | 94.2% | 93.1% |
| Probable (G League) | 91 | 62 | 68.13% | 33.3% | 87.9% |
| Available | 1,768 | 1,565 | 88.52% | 89.3% | 87.9% |
| Available (G League) | 315 | 139 | 44.13% | 44.9% | 43.2% |

339 cached reports (5 PM ET, 2024-25 and 2025-26 regular seasons), 9 missing, 27,693 matched status rows.
G League/two-way assignments are separated. Normalized full-name mismatches can bias P(play) slightly downward.
The empirical Available row is descriptive; runtime treats Available/active/not-listed as P(play)=1.
Artifact: `data/engine/play_prob.json` (generated with `python3 -m engine.injury_hist`).

### Serving and priorities

`top_lists` now ranks P(win) = `play_prob` × calibrated p (`p_if_plays`), retaining the raw model probability as
`raw_model_prob` and exposing `calibration`, `play_prob`, and `p_if_plays`. A DNP void does not count as a win.
NBA combos use a `proxy-worst-case` calibrator: a conservative heuristic, not a fitted combo calibration.
NHL points, NFL and game lines remain `raw-uncalibrated` and flagged. Game-line 99% alt spreads are still
uncalibrated; their calibration is the next priority within serving.

**Top priority: the pregame opportunity layer**, forward `paper:news_opp` in the recorder.
**news_opp:** 2025+ minutes MAE improves .069 [.046, .092] (game-clustered 95% CI), but stat MAE is not reliably
better: points CI crosses zero; rebounds, assists and threes worsen. Forward paper only, no promotion.
See `research/engine/NEWS_OPP.md`.

Remaining gaps: NFL inactives capture and an NFL calibrator (production NFL uses p0 families).
Exclude Underdog rows before **12:55 PM PT on 2026-10-21** from evaluation.
Firecrawl credits used: **0**.
