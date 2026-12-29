# Round 019 PREREG — high-alt NO tickets STACKED in 1–3 games vs stacks mixed with NHL assists NO, plus a low-rung NO check
Written 2026-12-16 ~12:20 AM PT, before any ticket was built or scored. Paper only. Blaine's remarks are ideas to test, not rules.

## Why
Round 018 (deca71533) drew ~22-leg tickets across whole slates. Blaine's Dec 15 cash-outs OT736F, PKOKQD and OXWOEE were stacked within 1–3 games. Round 018 also found its reference build X, which included low alternate rungs, was the weakest (hit/implied 0.641). This round repeats the A-vs-assists comparison with game-stacked tickets and checks low rungs directly.

## Data (frozen, on disk, no fetch)
- round_017/rows_exposed.csv (Kalshi KXNBAPTS, KXNBA3PT, KXNHLPTS, KXNHLAST, settled, Oct 9 – Dec 14 2026; last pre-tip NO ask; y = 1 if NO won). gid = game id.
- EXPOSED: all of it. Held-out Dec 15 onward is NOT in this file and is NOT scored (round 018 froze Dec 15–21 for scoring after the window settles and is added).

## Leg pool (same as round 018)
- Eligible: NO ask in [0.80, 0.97], quote age <= 3 h; one rung per player per market (rung with NO ask closest to 0.88, ties -> higher threshold).
- A (high-alt): NBA points k>=20; NBA threes k>=3; NHL points k>=2.
- S (assists): NHL assists NO, any rung.
- L (low rungs): NBA points k<=15; NBA threes k in {1,2}; NHL points k==1.
- (NBA points 16–19 are neither A nor L.)

## Stacks
Per slate (date column), 300 game-set draws, seed 19. Each draw: n_games uniform in {1,2,3} (capped at games available), games drawn uniformly from the slate's games with >=1 eligible leg. Pools are restricted to those games. Each build adds legs in random order without replacement until 1/prod(ask) >= 10, kept if <= 50; up to 30 attempts per build per draw; the build "fails" for that draw if no attempt lands in 10–50x.
- SA: A legs only.
- SM1: A ∪ S, natural mix.
- SM2: A with 25% of legs forced from S (same mechanism as round 018 M2).
- SX: all eligible legs in the games (any threshold, includes S and L).
- SL2: A with 25% of legs forced from L.

## Tests (paired on the same game-set draw; slate-clustered bootstrap over dates, 4,000 reps, seed 19)
Only draws where both builds of a comparison produced a ticket enter that comparison.
- H1: hit(SA) − hit(SM1) > 0, on draws whose games contain >=1 S leg.
- H2: hit(SA) − hit(SM2) > 0.
- H3 (tickets): hit(SA) − hit(SL2) > 0.
- H4 (legs, low rungs): (y − ask) of L legs minus (y − ask) of A legs, stratified by ask band (.80–.85, .85–.90, .90–.93, .93–.97; weights = L leg counts), game-clustered bootstrap (gid). Supports "low rungs are worse" if CI upper < 0.
- Rule: SUPPORTED (exposed) if the CI lower bound > 0 (H4: upper < 0); FALSIFIED if the CI is entirely on the other side; else INCONCLUSIVE. Four tests, no multiplicity correction; anything borderline is called borderline.
- Also report per build: tickets, legs/ticket, games/ticket, hit rate, mean implied, hit/implied with CI, $1 paper P&L at the ask product (before combo markup and fees), and a split Oct 9–Nov 10 vs Nov 11–Dec 14.
- Context only (not a test): SA stacked vs round 018 slate-wide A hit/implied.

## Limits
Cash-out value not scoreable (no in-game price paths on disk). Combo markup ignored. No ticket change from an exposed result. Promotions: 0.
