# NFL factor round (`nfl_situ`) — frozen preregistration

Registered 2026-10-21 (PT) **before any factor feature was joined to an outcome, any fit, hit rate, ROI, calibration or
log loss was computed.** Only schema/coverage queries were run (row counts by season, column presence). Feature
definitions: `FEATURES.md` (same commit). Code: `nfl_factors/` (written after this commit; any definitional deviation
found during implementation is logged in §9 Amendments with a timestamp **before** the results run).

Read with `research/library/FACTORS_NFL.md`, `FACTORS_NFL_EFFECTS.md`, `TESTABLE_IDEAS.md`,
`research/edge_lab/HYPOTHESES_GAMES.md`/`RESULTS_GAMES.md`, `HYPOTHESES_R3.md`, `research/NEGATIVE_RESULTS.md`.

## 0. Non-duplication and reframings (stated)

- **Not tested here (owned by R3):** QB-change receiver props (A5), props by closing-spread bucket (A8). `qb_change`
  enters only game-market tests and the combined models; `spread_line` is used only as a covariate.
- **Reframings of dead tests (explicit):**
  - Games G019–G027 (rest/eastward rule, 514 games, nflverse 2021+) → here rest, short week, bye, mini-bye, time
    zones, travel miles and body clock are **separate continuous/indicator features over 2010–2026** with a learned
    offset model, not one hand rule. New evidence only if it survives this round's BH.
  - G058–G061 (prior-season score ratings) → here **in-season play-level EPA/success EWMA**, a different input.
  - G148/G149 divisional rematch → here `div_dog` (divisional underdog) and `revenge`; different triggers.
  - G066–G083 key-number rules → not repeated. Key numbers enter only the alt-line distribution test (§6).
  - R2 R-NFL/R-ROLE/R-VOL/R-DVP (share/snap trend/DvP/volatility) → not repeated. Player features here are context
    (injury redistribution, size, scheme, pace, weather, travel), not the player's own usage trend.
  - Games weather tests G084–G089 were untestable (no forecast); here realized weather is used and **labelled PROXY**.
    A PROXY survivor is only a hypothesis for forward forecast capture (NWS), never deployable.
  - Library ideas 11 (wind props), 14 (short rest props), 15 (dome-cold) are tested here as `p_wind`, `p_short`,
    `p_domecold`.

## 1. Data and prices

- **Games:** `data/raw/nfl_games.csv` (nflverse schedules; same values as `data/game_lines.db` nflverse rows), regular
  season only, completed by 2026-10-21. Prices: nflverse `home/away_spread_odds`, `over/under_odds`,
  `home/away_moneyline` — **single source, no book identity**, so "median-book price" = the single listed price
  (disclosed). Moneyline timing is not documented by nflverse → ML results carry label `ML-TIMING-UNVERIFIED`.
  Spread/total treated as closing per nflfastR definitions (same acceptance as RESULTS_GAMES).
- p0 = multiplicative no-vig of the two listed prices. Settlement: home covers iff `result > spread_line`; over iff
  `total > total_line`; home ML wins iff `result > 0`; equality = push (refund, counts in N, excluded from fitting).
- Test seasons **2010–2026** (2026 partial), training = all regular seasons 2007…t−1 (2006 seeds features only).
  **2025+ = seasons 2025 and 2026, reported separately.** Injury/snap/roster features exist from 2020: those tests use
  test seasons 2022+ (training 2020…t−1).
- **Props:** R2 panel modal contracts (`edge_lab.r2.panel`, cached rows; latest valid two-sided quote ≥5 min pregame
  per book/strike; modal strike), NFL `player_receptions`, `player_reception_yds`, `player_rush_yds`, seasons
  2023–2025. Price = lower-median book decimal at the modal strike (R2 `price`); best price secondary. p0 = R2
  `market_p`. Test seasons 2024 (train 2023) and 2025 (train 2023–24). **2025+ = 2025.** Graded rows only.
- Team totals: no historical team-total prices exist in our data → ROI **untestable**; descriptive calibration of
  derived team-total distributions only (§6).
- Odds API credits: none spent. Firecrawl: not required for registered tests.

## 2. Single-factor estimator (all S-tests)

- `logit p = logit p0 + β·z`, **no intercept** (so a test cannot pass on a home/over bias alone), z standardized on
  training rows (mean/SD; SD floor 1e-6; clip ±5), ridge penalty 20/2·β², Newton, fail closed on non-convergence.
- Min training 500 non-push games (games) / 500 rows and 50 games (props), else that season abstains.
- Bet rule: side with `|p − p0| ≥ 0.03` **and** EV>0 at the actual (median) price. One bet per game/contract per test.
- Missing feature → abstain for that game (never zero-filled).

## 3. Registered single-factor tests

Notation `ID: feature → markets`. Game differentials are home − away; spread and ML tests use the differential,
total tests use the sum (or game-level value). Each (feature, market) is one test.

**Game, spread + moneyline (2 tests each, 2010+ unless marked 2022+):**
S-REST rest · S-SHORT short · S-BYE bye · S-MINI mini_bye · S-OT prev_ot · S-PMARG prev_margin · S-TRAV travel (away
team, game-level, sign learned) · S-TZ tz_shift (away) · S-CLKE clock_early · S-CLKL clock_late · S-ALT altitude ·
S-SURF surf_mismatch · S-INTL intl · S-DIVDOG div_dog · S-REV revenge · S-EPA net_epa · S-SR off_sr−def_sr ·
S-TRAIL7 trail7_epa · S-TRAIL14 trail14_epa · S-LEAD lead7_def_epa · S-GO4 go4 · S-PRESS pressure exposure
`((own sack_allowed + opp sack_forced) − (opp sack_allowed + own sack_forced))` · S-EXPL expl_off − expl_def ·
S-RZ rz_td · S-TO to_margin · S-FUM fum_luck · S-ONE onescore_luck · S-PYTH pyth_resid · S-PEN pen_rate ·
S-QBCHG qb_change · S-QBEXP qb_starts · S-HFA hfa_resid (home team, game-level) · S-COACH new_coach_early ·
S-TANK tank · S-KICK kick40 · S-PRIME prime (home, game-level) · S-INJOL inj_ol (2022+) · S-INJSK inj_skill (2022+) ·
S-INJDB inj_db (2022+) · S-INJFR inj_front (2022+) · S-OLWT ol_weight_edge (2022+) · S-WRHT wr_height_edge (2022+).
→ 42 features × 2 = **84 tests**.

**Game, total (1 test each):**
T-PACE pace sum · T-NOH nohuddle sum · T-PROE proe sum · T-OEPA off_epa sum · T-DEPA def_epa sum · T-EXPL expl
sum (off+def both teams) · T-RZ rz_td sum · T-TRAIL trail7_epa sum · T-GO4 go4 sum · T-PRESS sack_allowed+sack_forced
sum · T-PEN pen_rate sum · T-KICK kick40 sum · T-WIND wind (PROXY) · T-COLD cold (PROXY) · T-PREC precip (PROXY) ·
T-WINDPROE wind × proe sum (PROXY) · T-DOME dome · T-ALT altitude · T-TURF turf · T-SHORT either team short ·
T-THU thursday · T-PRIME prime · T-DIV div · T-TRAV travel · T-REFP ref_pts (PROXY) · T-REFPEN ref_pen (PROXY) ·
T-QBCHG either qb_change · T-INJOFF inj_ol+inj_skill both teams (2022+) · T-INJDEF inj_db+inj_front both (2022+) ·
T-HT wr_height_edge sum of absolute edges (2022+). → **30 tests**.

**Props (one test per listed market; markets: rec=player_receptions, yds=player_reception_yds, rush=player_rush_yds):**
P-SHORT rec,yds,rush · P-WIND rec,yds,rush · P-DOMECOLD rec,yds · P-TZ rec,yds,rush · P-CLOCK rec,yds,rush ·
P-VACATE rec,yds,rush · P-CB1 rec,yds · P-OLOUT yds,rush · P-HEIGHT rec,yds · P-PACE rec,yds,rush ·
P-PROE rec,yds,rush · P-FUNNEL rec,yds,rush · P-PRESSADOT yds · P-DEEP yds · P-STUFF rush · P-TRAILPROE rec,yds,rush ·
P-GO4 rec,yds,rush · P-BLITZ rec,yds · P-MANZONE yds · P-DIV rec,yds,rush · P-ALT rec,yds,rush · P-TURF rec,yds,rush ·
P-QBEXP rec,yds. → **53 tests**.

## 4. Combined market-residual models (walk-forward)

- Features: all game features of §3 for the market (2010+ set; injury/size set only in the 2022+ variant), plus
  `spread_line`, `total_line`, week as covariates. Props: all P-features for the market plus `line`, p0 logit, home.
- Estimators: **ridge** offset logistic (with intercept, penalty 20) · **LightGBM** binary with `init_score = logit p0`
  (fixed: 200 trees, lr 0.03, num_leaves 8, min_data_in_leaf 100, feature_fraction 0.8, bagging 0.8/1, lambda_l2 10,
  seed 20261021; NaN native) · **baseline** = market p0.
- Tests (ROI at actual price, gates e03/e05, EV>0): C-SPREAD-{ridge,lgbm}-{e03,e05}, C-TOTAL-…, C-ML-…,
  C-REC-…, C-YDS-…, C-RUSH-… → **24 tests**.
- Also reported (not BH-tested): OOS log loss and Brier vs market (pooled and 2025+), with game-clustered bootstrap CI of
  the log-loss difference; per-season rows.

## 5. High-confidence and calibrated-gap checks

Primary tests (in BH): **HC-{SPREAD,TOTAL,ML,REC,YDS,RUSH}-{ridge,lgbm}**: combined-model bets whose **model side
probability ≥ 0.70** and gap ≥ 0.03, EV>0 → ROI. → **12 tests** (ML is where ≥0.70 sides exist; props/spreads will be
mostly empty → p=1).

Diagnostics (not in BH), for every combined model and for the pooled single-factor bet sets:
- **Calibrated gap = model side prob − no-vig implied at the actual price.** Buckets 0–5, 5–10, 10–20, 20+ points.
  Per bucket: N, games, mean model p, mean implied, realized non-push hit rate with 95% game-clustered bootstrap CI,
  ROI. Verdict per bucket: if realized hit is closer to implied than to model p, the gap is model error.
- Reliability: side-prob bins 0.5–0.6, 0.6–0.7, 0.7–0.8, 0.8–0.9, 0.9+: predicted vs realized (does 80% hit 80%?),
  for model and for market p0 (market's own calibration at those levels).
- Note where real large gaps plausibly arise (stale lines after news, soft books/Dabble, Kalshi alt ladders,
  low-attention markets) — descriptive, in RESULTS.

## 6. Alt-line distribution test (calibration; ROI untestable)

No historical NFL alt-ladder prices exist in our data (PM db holds only Kalshi NFL outcome prices; odds_hist is
single-strike). Test whether **our distributions** beat a market-anchored baseline at alt strikes:
- Baseline B: P(margin − spread_line = r) empirical from earlier seasons (integer residual pmf, all games).
  Challenger C: same pmf, shifted by the combined ridge spread model's implied mean shift (logit gap mapped via the
  B cdf slope) and rescaled by SD fitted on earlier seasons as linear in total_line. Totals analog with total residuals.
  Also reference N: Normal(spread_line, 13.86) / Normal(total_line, 13.5) (common book approximation).
- Strikes: home margin > spread_line + k, k ∈ {−14,−10,−7,−3,+3,+7,+10,+14}; total > total_line + k,
  k ∈ {−14,−10,−7,+7,+10,+14}. Score: mean log loss per strike; **A-MARGIN**, **A-TOTAL** tests = paired
  game-clustered bootstrap of (logloss B − logloss C) > 0, p one-sided (in BH, **2 tests**), plus N-vs-B diagnostics
  (where a Normal-pricing book would be off by >3 pts at a strike — plausible alt-ladder mispricing locations).

## 7. Multiplicity and decisions

- **One BH pass, q = 0.10, across all 84 + 30 + 53 + 24 + 12 + 2 = 205 primary p-values.** Empty/insufficient → p=1.
- Inference: `edge_lab.stats.clustered` (9,999 game-cluster bootstrap draws, seed 21021, centered one-sided p for
  ROI > 0; p=1 if < 30 games or constant profit). Percentile 95% CIs.
- **SURVIVOR iff** q ≤ 0.10 AND N ≥ 300 settled bets AND ≥ 30 games AND 2025+ ROI > 0 with ≥ 1 settled 2025+ bet.
  PROXY or ML-TIMING-UNVERIFIED survivors are reported as "conditional survivors" (forward capture of the true pregame
  input required before any paper bet).
- Survivors → versioned model `models/nfl_situ/` + forward paper angle `paper:nfl_situ` (pregame only via
  `edge_log.log_legs`, graded by `models/pick_tracking.py`; standing go rule N ≥ 200, CLV win-rate CI excluding 50%,
  ROI CI lower bound > 0). Top lists change only if pooled OOS log loss beats market and 2025+ log loss also beats
  market.
- All features (survivor or not) may appear as descriptive pick reasons for/against, labelled "context, unproven".
- Failures appended to `research/NEGATIVE_RESULTS.md`. No post-hoc variants; any new variant gets a new ID before
  computation and joins the family (q recomputed).

## 8. Expected power (stated pre-results)

Game tests have ~4,300 games (2010–2026); a 2-pt ROI edge at −110 is undetectable at that N (SE of ROI ≈ 1.5–2.5%
for a gated subset of 500–1500 bets). Prop tests have ~10k contracts over 2 test seasons. Prior from this repo's
history: expect **zero survivors**; the value of the round is calibrated reasons and ruling factors in/out.

## 9. Amendments (pre-results, timestamped)

**A1 — 2026-10-21 13:20 PT, after feature-table build, before any outcome join/fit.** Implementation clarifications:
1. Franchise codes: schedules' STL/SD/OAK are mapped to LA/LAC/LV (PBP uses current codes) so team states are
   continuous across relocations. Venues still come from `stadium_id`.
2. `clock_late` (S-CLKL) redefined because the registered definition is nearly empty (an away team's body clock is
   never ≥21:00 for NFL kickoffs). New definition, from Smith et al. 1997's hypothesis (west-coast night advantage):
   z = +1 if the home team is in a time zone ≥2 h west of the away team's home and kickoff ≥ 19:00 ET at a western
   venue (east team visiting west at night); z = −1 if the away team traveled ≥2 h east (`a_tz_shift ≥ 2`) for a
   kickoff ≥ 19:00 ET; else 0.
3. `kick40` uses the kicker with the most FG attempts in the team's most recent game (today's kicker is not in data).
4. `wind`, `cold`, `precip` are 0 (not missing) for dome/closed-roof games; `hfa_resid` = 0 at neutral sites.
5. Injury/size features need 3 prior team games of snap counts (2020+), so those tests' first test season is 2022
   (training 2020+ rows with non-missing feature; min 500 games ⇒ in practice first fitted season may be 2022).
6. Combined game BH tests use the 2010+ base feature set; an injury/size-augmented variant (2022+) is a diagnostic only.
7. `p_manzone`: nflverse participation `route` describes the targeted receiver's route only, so per-route rates are not
   available. Redefined: opponent prior-season man-coverage rate (share of pass plays with `defense_man_zone_type` ==
   MAN) × player's prior-season (yards/target vs man − yards/target vs zone), the split shrunk with 10 pseudo-targets
   to 0. Still `PRIOR`.
8. `p_blitz`: opponent FTN blitz share per game, then the same EWMA/seed scheme as team states (`FTNLAG`).
9. Ridge models impute missing standardized inputs to 0 (training mean) only in the combined models; single-factor
   tests abstain on missing values as registered.
