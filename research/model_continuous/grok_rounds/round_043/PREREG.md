# Round 043 preregistration (paper only)
Written Dec 16 2026 ~3:20 AM PT, before any round 043 build is run. First round under EXPONENTIAL_LOOP.md (ebfc8c8cc).
No live quote, preview, order or sell. No paid fetch. Exposed slates Oct 22 – Dec 14 only (code filters date <= 2026-12-14). No frozen rule is scored.

## 0. Round 042 through the 2.2 battery (done before this prereg; stress042.py / stress042.txt)
Uses round_042 outputs only (no rebuild). Adds halves (<= Nov 18 vs after), >=4-game slates for the 2-game shapes, and a support count. Recorded as ledger L19.

## Common design
- Pool, tiers, bands, smooth+kink markup and four pairs-term settings as round 041/042: FIT (fitted, about −0.014), ZERO (0), CORRH (+0.031), CORR (+ln 1.070).
- 200 draws per slate date; within a draw all arms share the same games. Up to 30 build attempts per arm per draw.
- 2-game cells use dates with >=3 games; k-game cells (k>=3) use dates with >= max(4, k) games.
- Main seed 43; extra seeds 4301–4305 (one process per markup x seed).
- Primary statistic for a paired comparison: date-equal mean of the per-date mean paired $1 P&L difference (arm − comparator), 2000-rep date bootstrap 95% CI, main seed.
- Battery applied to every comparison (EXPONENTIAL_LOOP 2.2): pricing (markups listed per child), LOSO (all leave-one-date-out estimates keep the sign), top-date share of the gain (flag if > 50%), >=4-game slates, date weighting (primary already date-equal), 5 extra seeds (all keep the sign), build rate (EMPTY if either arm builds on < 10% of draws or < 3 hit dates combined), halves (both halves same sign as full; a zero half counts as not confirming), looks count stated next to the CI.
- Call: SUPPORTED (in-sample) only if the co-primary CIs exclude zero in the stated direction AND every battery item passes. A positive primary that fails one or more battery items = FRAGILE (name the items). Primary CI excluding zero in the opposite direction = REFUTED. Otherwise INCONCLUSIVE. EMPTY per the build-rate rule.

## Children (5)
C1 — L19 child (round 042 proposal): one leg per player with more games. CAP vs BASE (tier-1-first) on the same games at 3-game 100x, 4-game 250x, 5-game 500x, 6-game 1000x. Co-primary FIT and ZERO (both must pass); ROBUST if also CORRH and CORR pass.
C2 — L11 + L17 child: PAIRLO (same-player pairs first, only players whose legs are all at .90 or lower; then tier-1-first) vs BASE at 2-game 50x and 100x. Co-primary ZERO and CORRH (both must pass). FIT reported, not decisive.
C3 — L04 child: LOW (lowest asks first, so fewer legs reach the band) vs BASE at 2-game 50x. Co-primary FIT and ZERO. Also 100x (secondary). 50x two-day rollover: same draw index on consecutive slate dates, $1 rolled, paid hit1·hit2·pay1·pay2 − 1; LOW vs BASE date-pair-equal paired difference, ZERO primary, FIT secondary, bootstrap over date pairs.
C4 — L07 child: 2-game 250x tier-1-first priced with a flat observed NHL-prop markup 2.65 (banding and payout). SUPPORTED-above-implied if R_adj = hits / Σ(1/pay) has date-bootstrap CI lower bound > 1 and passes the battery (seeds: all R_adj > 1; LOSO: all > 1; halves both > 1). Adverse check: flat 3.31 (2.65 × 1.25) reported.
C5 — L18 repeat-killer child: avoid Marner/Celebrini/Robert Thomas/LaCombe/Gostisbehere 2+ legs only in the game state where they busted. State = player's team home vs away. Rule learned on dates <= Nov 18 only: avoid a (leg, state) if it has >= 2 first-half appearances and its first-half bust rate exceeds its implied bust rate (1 − mean ask). AVOID (tier-1-first with those legs removed) vs BASE scored on Nov 19 – Dec 14 only, at 2-game 50x, 100x and 250x. Co-primary FIT and ZERO. If the first half yields no avoid states, C5 is reported as NOT RUN (no rule).

## Parked / not run
Pregame quiet-night signals stay parked (L09). No new freeze this round.

## Who missed
Report the most frequent busting legs in C1–C5 tickets (player, rung, ask, home/away, game goals where available) and whether any pregame signal separates them; otherwise "none found yet".
