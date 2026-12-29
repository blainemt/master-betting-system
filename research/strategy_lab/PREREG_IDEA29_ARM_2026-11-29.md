# PREREG: IDEA-29 price-band forward arm (PAPER ONLY)
Frozen by Strategy Lab at **2026-11-29 02:37:03 PST** (America/Los_Angeles), before any game on 2026-11-29 (first kickoff 10:00 AM PT).
Commit hash: the commit that adds this file. Nothing here changes the builder, the engine, picks, or Bet Placer.

## Arms
- **Arm A (current):** legs exactly as the builder / Bet Placer selects them.
- **Arm B (drop <70c):** the same legs with every leg whose entry ask is < 0.70 removed. No requote is assumed; arm B is scored at the leg level and as a counterfactual ticket-survival check only.

## Data (only games that start after the freeze time above)
1. **Real ticket legs:** data/real_bets/*_legs.json for tickets placed after the freeze, joined to outcomes with research/strategy_lab/collect_legs.py (public GETs).
2. **Market universe:** paper-trial leg_grades (data/paper_trial_2026-11-06_to_2026-12-05/days/YYYY-MM-DD/leg_grades*.json.gz) for dates >= 2026-11-29. All listed legs, not model-picked.
Unique by date+ticker+side. Voids/scalars dropped and counted. Entry ask as recorded (live_ask / ask / price).

## Primary metric
C = mean(hit - ask | 0.50 <= ask < 0.70) minus mean(hit - ask | ask >= 0.70), with a **game-clustered** bootstrap 95% CI (2,000 resamples, clusters = date+game key from ticker). Computed separately on (1) real ticket legs and (2) the market universe. Same code as research/strategy_lab/exp8_idea29_bands.py contrast().

## Secondary (reported, not decisive)
- Same contrast by sport (NBA, NHL, NFL, CBB, CFB) and by side (YES/NO).
- **NHL sub-hypothesis** (found in-sample on the paper trial Nov 6-27: C = -0.0396, CI [-0.0652, -0.0128], n 2,213 vs 1,702): re-test forward on NHL only.
- Ticket counterfactual: share of real tickets that lost whose only misses were legs with ask < 0.70.

## Decision rule (fixed now)
- No verdict before **10 scored nights** after the freeze. One slate (including Nov 29 NFL) promotes nothing.
- Arm B is **supported** only if, after >= 10 nights, C < 0 with the CI excluding 0 on real ticket legs **and** C < 0 with the CI excluding 0 on the market universe.
- **Kill** if after 10 nights the real-ticket point estimate is >= 0, or if the market-universe CI includes 0 and its point estimate is > -0.005.
- Even when supported, this is a recommendation to the builder owner, not a change Strategy Lab makes. It must also beat the category whitelist on the same nights to matter.

## Baseline at freeze (in-sample, for reference only; NOT evidence)
- Real ticket legs (n=1,896, Oct 21 - Nov 28): C (YES+NO) = -0.0453, game CI [-0.1207, +0.0349]; YES 0.50-0.70 hit 0.5714 vs ask 0.6116 (n=140), 138 of those 140 legs are dated on or before Nov 20.
- Market universe (paper trial, n=59,874, Nov 6-27): C = -0.0058, game CI [-0.0149, +0.0035].
