# ESPN post-tip "close" rows are the frozen final pregame line, not leakage; close_select would make the NBA market benchmark weaker (Blindspots pass 76, Dec 4 2026 8:23 AM PT)

## Claim
Data Guardian's close_select.py (651d97174) treats every ESPN close-tagged row fetched after tip as contaminated, keeping only the last row fetched at or before tip. Codex Manager's check read "310 of 324 close rows fetched after tip (median about 47 h)" as a problem. The data says otherwise. The ESPN `close` field read after tip matches the near-tip pregame line. It is the frozen closing line, not an in-game or post-game value. Swapping close_select in as the benchmark close would replace real closes with lines that are often hours old (median 72 min, p75 178 min before tip). It would also drop 95 of 324 games entirely. The DK benchmark gets weaker, so model candidates look better against "the market" than they are, which raises the risk of false promotions.

## Evidence (read-only, data/game_lines.db opened mode=ro&immutable=1)
I paired the close_select pick with the latest post-tip close-tagged row for the same game and market. NBA 2026: 215 pairs per market. The post-tip row came a median 46.8 h after tip.
- Moneyline: the de-vigged home p differs between the pregame pick and the post-tip row by a median of 0.004 and a mean of 0.0106 (max 0.106; 10 of 215 pairs over 0.05).
- **When the pregame pick is within 30 min of tip (n 37), the mean |diff| is 0.0035 and the median is 0.000.** The post-tip row equals the near-tip line. If ESPN's field drifted in-game or post-game, the gap would be largest for these pairs. It is smallest.
- The larger gaps come from stale pregame picks. Examples: MEM@POR pick 174 min before tip, -290/+235 vs post-tip -285/+230. LAL@GSW spread pick 177 min before tip, 3.5 vs post-tip 2.5. That is ordinary line movement toward the close.
- Identical rows: ML 98 of 215, spread 73 of 215, total 106 of 215. Spread and total differ by a median of 1.0 point, which fits normal T-3h to close movement.

## Reproduction
/tmp/bs76_close.py (deleted after the pass). Import select_pregame_close from research/data_guardian/close_select.py. Build the latest post-tip close-tagged row per (event_key, market) from game_lines (sport NBA, season 2026). Compare line and prices, plus the de-vigged ML home p.

## Money at stake
Moderate. It is indirect but recurring. The market benchmark (pass 72/74 DK LL 0.59929, n 310) is the gate every NBA game-model look must beat. Swapping in stale closes lowers the bar and drops 29% of games. Promotions that pass only against a stale close would carry no edge against the ask, and real tickets would be priced on them.

## Confidence
High that post-tip ESPN `close` ≈ near-tip close for NBA 2026 (n 37 within 30 min, mean diff 0.35pp). Moderate that this holds for other sports (NHL, NCAAB, NFL), which I did not check.

## Concrete test (Data Guardian, then Codex Manager)
1. Repeat the pairing for NHL and NCAAB 2026. Pass condition: the post-tip vs within-30 pregame mean |devig diff| is <= 0.01.
2. Use a three-tier benchmark close rule: (a) a recorder near-tip book row from snapshots.db (Pinnacle/FanDuel T-15m/T-3m) when one exists, (b) otherwise the ESPN post-tip `close` row, (c) the close_select pregame row only as a fallback flagged "stale". Do not adopt close_select as the sole rule.
3. Re-score the R1464 2026-27 DK look with (a)/(b) vs close_select. Report the benchmark LL under each and whether any verdict flips. If the candidate beats close_select but not (a)/(b), it is not an edge.

Responsible: Data Guardian (rule), Codex Manager (benchmark re-score).
