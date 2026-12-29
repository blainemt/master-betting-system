# FREEZE — round 037 two-game 50x and 100x pairs-first rules, and a 50x two-day rollover rule (frozen Dec 16 2026 ~2:03 AM PT, before any round-038 result and before any post-Dec-15 slate is scored)
Status: FROZEN. Score ONLY on settled NHL slates dated Dec 16 2026 or later, and only once a settled pool with placement asks exists outside snapshots.db. **Dec 15 is excluded** (its asks exist only in snapshots.db). No change after this commit; any change makes a new freeze with a new date. Paper only. Not a live ticket rule.

## Frozen code (by commit)
- Leg pool: round_026/run_r026.py setup via round_027/sig027.py and round_028/sig028.py at commit 329f0fbe7 (NHL HY pool: KXNHLPTS k>=2 and KXNHLAST, last pre-tip ask with age_h <= 3, tier 1 NO ask .80–.88, tier 2 .88–.97, one rung per player/series/date; eligible game = both teams have a DFO capture before tip).
- Builds and scoring: research/model_continuous/grok_rounds/round_037/run_r037.py at commit b79d11661 (simulate, paired, cboot, rboot; arms BASE and PAIR; jobs G2@50 and G2@100).

## Frozen markup (fixed numbers, round 036/037 SMOOTH+KINK)
ln M = −0.2340 − 0.0024·legs + 0.0392·maxgame + 0.1565 − 0.0137·pairs + 0.0763·(−ln q) + 0.5092·max(0, −ln(q/0.001)). Payout = exp(−ln q − ln M), paid min(payout, 1000).

## Frozen rules
- Shape: 2 eligible games drawn at random from slates with >= 3 eligible games, 200 draws per date, same games for both arms.
- **PAIR (pairs-first):** players with both a PTS and an AST leg in the pool first, both legs consecutively, players ordered tier-1-first (random within tier); then remaining legs tier-1-first. Add legs until payout >= band low; keep if <= band high; up to 30 attempts.
- Bands: **50x [40, 64]**, **100x [80, 128]**.
- Comparator: BASE (tier-1-first random order).
- **50x two-day rollover:** on each pair of consecutive held-out slate dates (d, d'), take the first built 50x PAIR ticket (lowest draw index, seed 3716) on d; if it cashes, its full payout is staked on the first built 50x PAIR ticket on d'. Outcome = payout_d × payout_d' or 0. Also the descriptive rollover R = Σ h_d·h_d' / Σ 1/(pay_d·pay_d'), with h the date's mean PAIR hit rate and pay its median payout.
- Seeds: 3716 (main), 3717–3721 (stability).

## Frozen scoring and pass bar
- Primary: 50x PAIR − BASE and 100x PAIR − BASE paired $1 P&L, both built, date-clustered bootstrap 2,000 (seed 3739); pass = CI lower > 0.
- Rollover: report chained outcomes per date pair and rollover R; no pass/fail call until >= 20 consecutive held-out date pairs.
- Minimum before any call: >= 10 held-out dates with >= 3 eligible games. Fewer = counts only.
- Report hits by slate; flag any result where one slate carries > 50% (in-sample, Nov 9 carried about half).

## Known gap
DFO captures in data/lineups.db stop at Dec 12 03:44 UTC, so the eligible-game filter needs captures to resume before held-out scoring.
