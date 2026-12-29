# FREEZE — round 028 SEL rule and SS / S1 builds (frozen Dec 16 2026 ~1:05 AM PT, before any post-Dec-15 slate is scored)
Status: FROZEN. To be scored ONLY on settled NHL slates dated Dec 16 2026 or later, and only once a settled pool with placement asks exists outside snapshots.db. **Dec 15 is excluded** (its asks exist only in snapshots.db). No change to these rules after this commit; any change makes a new freeze with a new date. Paper only. Not a live ticket rule.

## Frozen code (by commit)
- Game flags: research/model_continuous/grok_rounds/round_028/sig028.py at commit 329f0fbe7.
- Builds and scoring: research/model_continuous/grok_rounds/round_028/run_r028.py at commit 09566321c (functions simulate, tratio, paired).
- Leg pool: round_026/run_r026.py setup (NHL HY pool: KXNHLPTS k>=2 and KXNHLAST, last pre-tip ask with age_h <= 3, tier 1 NO ask .80–.88 centered .84, tier 2 .88–.97 centered .88, one rung per player/series/date), via round_027/sig027.py.

## Frozen rule
- Team goalie flag: team's latest DFO capture before tip (<= 3 days); g1 vs the team's modal g1 over its prior captures (>= 3). BK = non-usual.
- Game B2B: either team played the previous day (game_events).
- **SEL = 1 if either team BK or either team B2B; 0 if both teams usual goalie and neither on B2B.**
- Eligible game: both teams have a DFO capture before tip within 3 days.

## Frozen builds
- Band by round-021 post-markup payout: log M = 0.143 + 0.0097 × legs; 250x [200,320], 500x [400,640], 1000x [800,1280], payout capped at 1000. Tier-1-first random order, up to 30 attempts, 200 draws per date.
- **SS:** 2 games drawn from that date's SEL games (needs >= 2).
- **S1:** 1 SEL game + 1 random other eligible game.
- **NR (comparator):** 2 random eligible games, same date and draw index.
- Seed for the held-out run: 2816 (main), 2817–2821 (stability).

## Frozen scoring and pass bar
- Primary: SS − NR paired $1 P&L at 250x, date-clustered bootstrap 2,000, seed 2830; pass = CI lower > 0. Secondary: S1 − NR at 250x; 500x/1000x; R_adj with round-021 markup and the round-025 concentration markup (log M = 0.099 + 0.0063 legs + 0.0156 max-legs-in-one-game + 0.098).
- Minimum before any call: >= 10 held-out dates with >= 2 SEL games. Fewer = report counts only, no call.
- Report hits by slate; a result carried by one slate is flagged.

## Known gap
DFO captures in data/lineups.db stop at Dec 12 03:44 UTC. The SEL goalie flag needs a DFO capture within 3 days before tip, so held-out scoring needs DFO captures to resume (or will run on B2B-only with the goalie flag missing, reported separately, not as the frozen rule).
