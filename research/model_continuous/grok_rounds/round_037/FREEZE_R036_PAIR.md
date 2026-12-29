# FREEZE — round 036 three-game 1000x same-player-pairs (PAIR) build (frozen Dec 16 2026 ~1:46 AM PT, before any round-037 result and before any post-Dec-15 slate is scored)
Status: FROZEN. To be scored ONLY on settled NHL slates dated Dec 16 2026 or later, and only once a settled pool with placement asks exists outside snapshots.db. **Dec 15 is excluded** (its asks exist only in snapshots.db). No change after this commit; any change makes a new freeze with a new date. Paper only. Not a live ticket rule.

## Frozen code (by commit)
- Leg pool: round_026/run_r026.py setup via round_027/sig027.py and round_028/sig028.py at commit 329f0fbe7 (NHL HY pool: KXNHLPTS k>=2 and KXNHLAST, last pre-tip ask with age_h <= 3, tier 1 NO ask .80–.88, tier 2 .88–.97, one rung per player/series/date; eligible game = both teams have a DFO capture before tip).
- Builds and scoring: research/model_continuous/grok_rounds/round_036/run_r036.py at commit 4919ac13b (functions simulate, paired, cboot, rboot).

## Frozen rule
- Shape: 3 eligible games drawn at random from the slate (slates with >= 3 eligible games), 200 draws per date.
- **PAIR order:** players with both a PTS and an AST leg in the 3-game pool first, both legs consecutively, players ordered tier-1-first (random within tier); then remaining legs tier-1-first, random within tier.
- Add legs in that order until post-markup payout >= 800; keep only if <= 1280; up to 30 attempts; paid min(payout, 1000).
- Markup (fixed numbers, round 036 SMOOTH): ln M = −0.3798 − 0.0015·legs + 0.0409·maxgame + 0.1156 − 0.0189·pairs + 0.1158·(−ln q).
- Comparator: BASE (tier-1-first random order), same games, same draw.
- Seeds: 3616 (main), 3617–3621 (stability).

## Frozen scoring and pass bar
- Primary: PAIR − BASE paired $1 P&L, both built, date-clustered bootstrap 2,000 (seed 3639); pass = CI lower > 0. Secondary: R_adj [CI] both arms; hit rate; also priced with the round-036 SMOOTH+KINK fit (kink +0.509 below q = 0.001).
- Minimum before any call: >= 10 held-out dates with >= 3 eligible games. Fewer = report counts only, no call.
- Report hits by slate; a result carried by one slate is flagged (round 036's Dec 12 carried about half of the in-sample gain).

## Known gap
DFO captures in data/lineups.db stop at Dec 12 03:44 UTC, so the eligible-game filter needs DFO captures to resume before held-out scoring.
