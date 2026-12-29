# XRES-LIVE-2136944352773779512 — External Sim-vs-Market Prop Signal Calibration Audit

Generated (UTC): `2026-12-26T22:27:54Z`  
Study: XRES-LIVE-2136944352773779512 | Source: `@monsterdotbet` (author_id `1774195640240947200`) | Verdict: **NO EDGE**  
EDGE: **false** | DEPLOYABLE FEATURE: **false**

## Executive summary

- **Verdict: NO EDGE.** Monster.Bet's 10,000-Sims product launched **2026-12-25** (monster.bet/changelog); the only public "Sims vs the market" post found is the 2026-12-26 Commanders@Vikings thread (`2136944352773779512`). The game is **unplayed** at analysis time (kickoff 2026-12-27 01:00 UTC), so there are **0 graded claims** out of 5 harvested claims (2 props, 1 team ML, 2 conditional).
- Because the sample has zero graded outcomes, Brier/log-loss sim-vs-de-vigged-market, calibration by gap bucket, flat-$1 ROI, walk-forward by season, and bootstrap 95% CIs are **not estimable**. The condition for proposing a blend/veto feature is not met.
- **Extreme-gap sanity check (Daniels 78% vs 52%, +26pp):** strongly suspect miscalibration. His 2026 base rate is 17.4 completions/game and **6/12 (50%) over 17.5** (Wilson 25–75%); observing 6/12 is ~9.5x more likely under the market's 52% than the sim's 78% (one-sided P(X≤6 | 78%) = 0.030). Our model has no completions market; mean completions align with ~50%.
- **Moderate-gap sanity check (Diggs 62% vs 50%, +12pp):** plausible, not obviously mispriced. 2026 base rate is **9/13 (69.2%) over 41.5** (Wilson 42–87%, mean 49.9 yds); our model P(>41.5) ≈ **51.9%** (mean 51.2 yds). The base rate weakly favors the sim (~2.3x) with only 13 games; the game result is still pending.
- **Conditional "what swings it" stats look consistent with our own empirical PBP associations**, not magic: heavy favorites (pre-win prob ≥65%) win **74.7% → 47.8%** when the starting QB throws 2+ INT (n=69; Monster says 70% → 43%); underdogs (≤40%) win **27.0% → 41.3%** when any rusher goes 60+ (n=303; Monster says 30% → 51%). These are candidate SGP correlation inputs only; our current NFL leg set has no QB-INT or 60+-rush-to-ML legs.

## 1. Harvest coverage and claims

- **Author:** Monster.Bet, `@monsterdotbet`, X author_id `1774195640240947200` (3,530 posts, joined March 2024).
- **Product launch evidence:** `https://www.monster.bet/changelog` lists "10,000 Sims of Every NFL Game" as **New, December 25, 2026**. Older posts are promo/pick posts without published sim-vs-market probabilities.
- **Posts found:** one "Sims vs the market" post (`2026-12-26`, 13:56 PT / 21:56 UTC) inside a 7-post thread. Claims are in `research/discovery/x_research/ext_sim_claims_1774195640240947200.csv`:

| date | player | market | line | sim_p | market_p | side | type | status |
|---|---|---|---:|---:|---:|---|---|---|
| 2026-12-26 | Stefon Diggs | receiving_yards | 41.5 | 0.62 | 0.50 | OVER | prop | pending |
| 2026-12-26 | Jayden Daniels | completions | 17.5 | 0.78 | 0.52 | OVER | prop | pending |
| 2026-12-26 | Minnesota Vikings | moneyline | — | 0.70 | 0.7293 | MIN | team_ml | pending |
| 2026-12-26 | Jacory Croskey-Merritt | rush_yards≥60 -> WAS win | 60 | 0.51 | — | WAS | conditional | pending |
| 2026-12-26 | Kirk Cousins | INT≥2 -> MIN win | 2 | 0.43 | — | MIN | conditional | pending |

- Team ML market_p is de-vigged from nflverse closing line (WAS +255 / MIN −315) = **72.9%**; Sim 70% is slightly below market (-2.9pp), not a large gap.
- Diggs market_p cross-check: DraftKings 41.5 O −114 / U −110 two-way no-vig ≈ **50.4%**, matching the posted 50%. Other books listed Daniels completions at **18.5** (~49–51% no-vig), so 52% at 17.5 appears conservative for the market; this makes the 78% sim claim even more of an outlier.

## 2. Grading metrics (pending outcomes)

- **n_graded = 0**, n_pending = 5 (2 prop, 1 team ML, 2 conditional).
- **Gap buckets (prop claims):** `<10pp` n=0 pending; `10-20pp` n=1 pending (Diggs +12pp); `>20pp` n=1 pending (Daniels +26pp). No hit rates or calibration exist yet.
- **Walk-forward / bootstrap / flat-$1 ROI:** not estimable until the game is final and multiple claims accumulate. The script implements:
  - Brier and log-loss for `sim_p` vs posted de-vigged `market_p`;
  - paired bootstrap 95% CI (10,000 resamples) on log-loss difference;
  - flat-$1 ROI on the sim side at decimal odds `1 / market_p`;
  - walk-forward breakdown by season;
  - gap-bucket calibration (`<10`, `10-20`, `>20` pp).
- **Post-game grading rule:** Diggs receiving yards >41.5; Daniels completions >17.5; MIN ML; conditional triggers (Cousins INT≥2, Croskey-Merritt rush≥60). A future OOS test requires ≥30 graded prop claims across multiple weeks/seasons and a log-loss advantage CI excluding zero before any blend or core-leg veto.

## 3. Sanity checks on the current claims (in-season base rates)

| claim | sim_p | market_p | gap | 2026 base rate (n) | Wilson 95% CI | our model | read |
|---|---:|---:|---:|---:|---|---:|---|
| Diggs o41.5 rec yds | 0.62 | 0.50 | +12pp | 9/13 = 69.2% | 42.4–87.3% | P(>41.5) = 51.9% (mean 51.2 yds) | plausible; base rate weakly favors sim (LLR ≈ 2.31) but n=13 |
| Daniels o17.5 comp | 0.78 | 0.52 | +26pp | 6/12 = 50.0% | 25.4–74.6% | completions not modeled; pass yds mean 183.0, empirical 17.4 comp/game | **implausible**; data ~9.5x more likely under market than sim (P(X≤6\|78%) = 0.030) |

- Daniels game log (2026 PBP through Dec 21): 18, 11, 17, 29, 16, 24, 23, 23, 21, 0, 12, 15 completions — mean 17.42, over 17.5 in 6/12.
- Diggs game log: 55, 47, 33, 35, 44, 38, 51, 83, 45, 66, 30, 48, 74 yards — mean 49.9, over 41.5 in 9/13.
- These are in-sample plausibility checks, not grades of the pending claims.

## 4. Conditional "what swings it" stats vs our empirical correlations

PBP 2023–2026 (nflverse play-by-play; scores verified 100% against schedule for 2026 completed games). Team-game outcomes with pregame no-vig moneyline win probability.

| conditional event | subset | baseline win | win with event | n with event | Wilson 95% CI | lift | Monster claim | read |
|---|---|---:|---:|---:|---|---:|---|---|
| Starting QB throws 2+ INT | all team-games | 49.9% | 19.1% | 350 | 15.4–23.6% | -30.7pp | — | phi = -0.270 |
| Starting QB throws 2+ INT | heavy favorites (pre ≥65%) | 74.7% | 47.8% | 69 | 36.5–59.4% | -26.9pp | 70% → 43% (−27.0pp) | very close to Monster's magnitude; plausible |
| Any rusher 60+ rush yds | all team-games | 49.9% | 63.8% | 1159 | 61.0–66.5% | +13.9pp | — | phi = 0.299 |
| Any rusher 60+ rush yds | underdogs (pre ≤40%) | 27.0% | 41.3% | 303 | 35.9–46.9% | +14.2pp | 30% → 51% (+21.0pp) | direction consistent; Monster ~7pp higher than our underdog empirical |

- **Cousins specifically:** 10 starts with 2+ INT across 2023–2026, **3/10 wins** (30.0%, Wilson 10.8–60.3%); small sample.
- **Croskey-Merritt specifically:** 4/8 wins in 60+ rush-yard games (50%, wide CI; 2026: 1/3).
- **Our production NFL correlation table (`data/correlations.json`):** `prop_team_ml` outcome rho = **0.0216** (n=33,946, CI 0.0070–0.0355); prop_total rho=0.0801; qb_wr rho=0.1758; receptions–rec_yds rho=0.6286.
- The event-conditioned PBP phis (-0.270 for QB 2+ INT vs win; +0.299 for any rusher 60+ vs win) are much larger than the generic `prop_team_ml` rho (0.022) because these are rare, high-information events. **Candidate input only:** our current NFL leg set is `targets6`, `player_receptions`, `player_reception_yds`, `player_rush_yds`, `player_pass_yds`; no QB-INT or 60+-rush-to-ML legs exist to price.

## 5. Feature spec decision

- Condition for feature spec (sim_p beats de-vigged market log-loss OOS with CI excluding zero) is **NOT MET**: n_graded = 0.
- **No blend weight or core-leg veto is proposed.** Keep as an external watchlist source only. Re-run the same script after WAS@MIN final and then accumulate a multi-week/multi-season sample (≥30 graded props) before any OOS log-loss test.

## 6. Compliance and limitations

- Read-only research: no protected SQLite DB opened; no bets/trading APIs; no recorders/live models/ports/processes touched.
- Harvest used public X web/read pages and public web search; no X login. The attached post images were not OCR'd.
- PBP covers 2023 through 2026-12-21 (Week 15); schedule file dated 2026-12-23; current game unplayed.
- Posted prop market probabilities are taken from the post (assumed de-vigged); only Diggs 41.5 was cross-checked to a two-way quote. Conditional empirical stats are historical associations, not causal.

## Artifacts

- `research/freebuff_runs/xres_live_2136944352773779512_ext_sim_calibration.py`
- `research/freebuff_runs/xres_live_2136944352773779512_ext_sim_calibration.json`
- `research/freebuff_runs/xres_live_2136944352773779512_ext_sim_calibration.md`
- `research/discovery/x_research/ext_sim_claims_1774195640240947200.csv`
