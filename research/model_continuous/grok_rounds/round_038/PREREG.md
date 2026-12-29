# Round 038 PREREG — 500x shapes that build at the smooth+kink markup; trim arm at 3-game 500x and 4-game 1000x; tier-1-only pairs at 2-game 250x; freeze of the 2-game 50x/100x pairs-first rules and a 50x two-day rollover (paper)
Written Dec 16 2026 ~2:03 AM PT, before any round-038 build or score. Paper only: no fetches, quotes, previews, orders, sells or messages; no recorder or capture touched; snapshots.db, master.db, odds_hist.db, pm.db not opened. Dec 15 and later not scored; frozen round-028 and round-036 rules not scored. Exposed data only (Oct 21 – Dec 14). Weak results are selection problems to solve, not evidence that big parlays don't work.

## Setup (same as round 037)
Leg pool via round_028/sig028.py; SMOOTH+KINK markup refit on round_033/fills_sides.csv (236 fills), used for banding and pricing; bands 250x [200,320], 500x [400,640], 1000x [800,1280]; paid min(payout, 1000); 200 draws per date on dates with >= 4 eligible games... **correction before running: dates with >= 3 eligible games for G2/G3 jobs; G4 jobs only on dates with >= 4**; draws shared across arms within a shape; 30 attempts. Main seed 38; stability seeds 3801–3805.

## Arms
- BASE: tier-1-first random order.
- PAIR: round-036/037 pairs-first order.
- PAIRTRIM: PAIR order after dropping legs with role TOP and NO ask <= .85, and role D_PP and NO ask <= .87.
- PAIRT1 (2-game 250x only): pairs first only for players whose PTS and AST legs are both tier 1 (NO ask .80–.88); all other legs (including high-ask pair rungs) follow in tier-1-first random order.

## Jobs
- 3-game 500x: BASE, PAIR, PAIRTRIM.
- 4-game 500x: BASE (shape search only).
- 4-game 1000x: BASE, PAIR, PAIRTRIM.
- 2-game 250x: BASE, PAIR, PAIRT1.

## 500x shape search
A 500x shape "builds" if its BASE build rate is >= 50% of draws. Report build rate, legs, hit rate, median payout, R_adj [CI] for 3-game and 4-game 500x. 3-game is the primary shape; 4-game only if 3-game fails the build bar.

## Primary (5 comparisons; paired $1 P&L by (date, draw), both built, date-clustered bootstrap 2,000, seed 3839)
1. 3-game 500x PAIRTRIM − BASE
2. 3-game 500x PAIRTRIM − PAIR
3. 4-game 1000x PAIRTRIM − BASE
4. 4-game 1000x PAIRTRIM − PAIR
5. 2-game 250x PAIRT1 − BASE
A comparison with < 500 matched tickets or < 3 hit dates across both arms is reported as EMPTY, no call. Otherwise SUPPORTED if CI > 0, REFUTED if CI < 0, else INCONCLUSIVE. Seeds 3801–3805: SIGN-STABLE if >= 4/5 share the main sign. Leave-one-date-out min/max, sign flips, top-date share.
Secondary: 3-game 500x PAIR − BASE; 4-game 1000x PAIR − BASE; 2-game 250x PAIR − BASE (replication of round 037); autopsy of busted legs.

## Freeze
FREEZE_R037_PAIR_50_100.md (this commit) freezes the 2-game 50x and 100x pairs-first rules and the 50x two-day rollover rule, before any round-038 result. Held-out only (Dec 16 or later, never Dec 15). Not scored here.

## Not a promotion
Exposed only. No live ticket change regardless of result.
