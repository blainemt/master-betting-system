# FREEZE — round 038 three-game 500x pairs-first rule (frozen Dec 16 2026 ~2:14 AM PT, before any round-039 result and before any post-Dec-15 slate is scored)
Status: FROZEN. Score ONLY on settled NHL slates dated Dec 16 2026 or later, once a settled pool with placement asks exists outside snapshots.db. **Dec 15 is excluded.** No change after this commit; any change makes a new freeze. Paper only. Not a live ticket rule.

## Frozen code (by commit)
- Leg pool: round_026/027/028 setup via round_028/sig028.py at commit 329f0fbe7 (NHL HY pool: KXNHLPTS k>=2 and KXNHLAST, last pre-tip ask age_h <= 3, tier 1 NO ask .80–.88, tier 2 .88–.97, one rung per player/series/date; eligible game = both teams have a DFO capture before tip).
- Builds and scoring: research/model_continuous/grok_rounds/round_038/run_r038.py at commit 4affe5162 (simulate, paired, cboot, rboot; job ('G3', 500, 'PAIR') vs ('G3', 500, 'BASE')).

## Frozen markup (fixed numbers, SMOOTH+KINK)
ln M = −0.2340 − 0.0024·legs + 0.0392·maxgame + 0.1565 − 0.0137·pairs + 0.0763·(−ln q) + 0.5092·max(0, −ln(q/0.001)). Payout = exp(−ln q − ln M), paid min(payout, 1000).

## Frozen rule
- Shape: 3 eligible games drawn at random (slates with >= 3 eligible games), 200 draws per date, same games for both arms.
- **PAIR:** players with both PTS and AST legs first, both legs consecutively, players tier-1-first (random within tier); then remaining legs tier-1-first. Add legs until payout >= 400; keep if <= 640; up to 30 attempts.
- Comparator: BASE (tier-1-first random).
- Seeds: 3816 (main), 3817–3821 (stability).

## Frozen scoring and pass bar
- Primary: PAIR − BASE paired $1 P&L, both built, date-clustered bootstrap 2,000 (seed 3839); pass = CI lower > 0. Secondary: R_adj [CI] both arms, hit rate, hits by slate.
- Minimum: >= 10 held-out dates with >= 3 eligible games; fewer = counts only.
- Flag any result where one slate carries > 50% (in-sample, Nov 9 carried 84%).

## Known gap
DFO captures in data/lineups.db stop at Dec 12 03:44 UTC; the eligible-game filter needs captures to resume.
