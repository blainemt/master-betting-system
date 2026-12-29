# Round 060 PREREG — do NBA NO legs on high alt lines priced >= 85% hit more or less often than the Kalshi ask implies, across ALL NBA stat series?
Written Dec 16 2026 ~4:45 PM PT, before any outcome in the new series was joined to a price. Paper only. No bets, orders, RFQs.

## Why / what is new
Blaine's Dec 15–16 tickets are NO legs on high alt lines (points, 3-pointers, steals, any stat) each priced >= 85%. Earlier rounds covered only part of this:
- round 014: NBA points NO "cushion" vs ask, 648 tracker legs — no edge (HIGH cushion y−ask −1.61pp [−4.36, +1.04]).
- round 017: full Kalshi universe KXNBAPTS / KXNBA3PT / KXNHLPTS / KXNHLAST, but the question was NHL assists vs the rest.
- round 018–020: ticket-level builds from PTS/3PT/NHL PTS; all builds below implied at 10–50x on the ask product.
Never price-joined before: **KXNBAREB, KXNBAAST, KXNBASTL, KXNBABLK, KXNBAPRA** (rebounds, assists, steals, blocks, pts+reb+ast). This round extends to them and re-reads PTS/3PT (already exposed in r017 — labeled RE-LOOK, cannot carry a verdict by itself).

## Data (frozen now)
- Universe: every settled market in the 7 series from public GET /markets?status=settled (lists fetched Dec 16 ~4:35 PM PT; results were in the list but not joined to any price). PTS/3PT: round_017 quotes (window '3h' only) for Oct–Dec 14; Dec 15 fetched here.
- Tip = ESPN scheduled start (round_017/espn_nba.json), regular season only (season type 2).
- Quote: last 1-min candle with end <= tip − 5 min inside [tip − 3 h, tip − 5 min] (no 26 h fallback). NO ask = 1 − yes_bid close; NO bid = 1 − yes_ask close; mid = average. Print tip − candle-end (quote age) distribution.
- Drop: result not yes/no (scalar = DNP), no candle in window, yes_bid missing/0, NO ask >= 1.
- y = 1 if result == "no".
- EXPOSED: ET dates through Dec 14. **Dec 15** is settled but was the night that generated the idea → scored separately as POST-IDEA descriptive, not held-out, not pooled.
- HELD-OUT: Dec 16–22 (games not final at prereg time) — frozen below, not scored this round.

## Cohorts
- "High-alt NO >= 85%": NO ask in [0.85, 0.97] (PRIMARY; the price itself encodes "line well above expectation"). Secondary (0.97, 0.995]. Bands [.85,.90), [.90,.95), [.95,.97].
- Families: NBA_REB, NBA_AST, NBA_STL, NBA_BLK, NBA_PRA, NBA_PTS, NBA_3PT. NEW = pooled REB+AST+STL+BLK+PRA. ALL = all 7.
- Primary statistic per family/pool: mean(y − ask) in pp; also y − mid. 95% CIs from game-clustered and date-clustered bootstraps (4,000 reps, seed 60).

## Tests (primary window, exposed)
- H1 (NEW pool): is y − ask different from 0?
  - NO UNDERPRICED (exposed SUPPORTED+) if game-CI lower > 0 AND date-CI lower > 0.
  - NO OVERPRICED (exposed SUPPORTED−) if game-CI upper < 0 AND date-CI upper < 0.
  - FAIR (falsifies an edge either way) if the game CI lies within [−1.0, +1.0] pp.
  - else INCONCLUSIVE.
- H2 (ALL pool): same rule. Per-family and per-band rows are descriptive (a family needs >= 300 legs and >= 40 games for a call).
- H3 (ticket-level, descriptive): per date, 500 random tickets of K=8 and K=12 legs from the primary ALL pool (no player twice, seed 60), ratio = mean all-hit / mean ask-product; date-bootstrap CI. Compare to round 001's 0.743 shortfall.
- Sensitivity: y − mid; drop quote age > 1 h; first vs second half of dates; leave-one-month-out.

## HELD-OUT FREEZE (Dec 16–22, same code, no tuning)
Rule: NBA NO legs with NO ask in [0.85, 0.97], pooled ALL 7 series and NEW 5 series, scored with this round's run script unchanged.
- PASS (supports leaning on high-alt NO >= 85% legs as priced at/under fair) only if ALL-pool y − ask date-CI lower > 0 with >= 5 dates and >= 1,000 legs.
- FAIL if point estimate <= 0.
- else INCONCLUSIVE. Even a PASS changes nothing by itself; ticket parlays are additionally bounded by the r001 joint-shortfall finding.

## Decision
Exposed only this round. No ticket change. Promotions 0.
