# Round 019 — high-alt NO tickets STACKED in 1–3 games vs stacks mixed with NHL assists NO, plus a low-rung check
Paper only. Prereg: PREREG.md, committed a37442f1f before any ticket was built. Code: run_r019.py (results.txt, run.log, tickets.csv). Data: round_017/rows_exposed.csv, already on disk, no fetch. Blaine's remarks are ideas to test, not rules.

## Counterargument first
- **All EXPOSED** (Oct 9 – Dec 14, 66 slates). Held-out Dec 15 onward is not in the file and was not scored.
- **Ticket counts overstate the sample.** 300 game-set draws per slate reuse the same few games' legs over and over. The real sample is about 851 games / 66 slates, which is why every CI is wide. Bootstraps are clustered by slate (tickets) or game (legs).
- **Combo markup and fees ignored.** Stacked builds beating their ask product (hit/implied > 1) is the same-game correlation that Kalshi's combo pricing may already charge for (round 015 reference: OT736F ~1.17x markup). A 1.19x paper edge could be fully eaten by that. Not scoreable from this file.
- **The stacked edge is in the first half.** SA hit/implied 1.452 Oct 9–Nov 10 vs 0.945 Nov 11–Dec 14.
- "High alt" is a threshold proxy (NBA pts 20+, threes 3+, NHL pts 2+); season averages not joined. Cash-out value not scoreable (no in-game paths on disk).

## Setup
Eligible: NO ask .80–.97, quote age <= 3 h, one rung per player per market (closest to .88). 23,670 legs: A (high-alt) 15,301, S (NHL assists) 6,086, L (low rungs) 2,283. (No NBA points 16–19 rungs exist in the pool, so A and L cover all non-assists legs.) 19,092 game-set draws (1–3 games each), tickets 10–50x.

| build | tickets | legs/ticket | games/ticket | hit | implied | hit/implied [slate CI] | $1 paper P&L | hit/imp first half | second half |
|---|---|---|---|---|---|---|---|---|---|
| SA high-alt NO only | 14,685 | 21.4 | 2.31 | .1115 | .0938 | 1.189 [0.906, 1.552] | +$0.19 | 1.452 | 0.945 |
| SM1 high-alt + NHL assists, natural mix | 18,119 | 22.0 | 2.07 | .1204 | .0937 | 1.285 [1.020, 1.643] | +$0.29 | 1.317 | 1.253 |
| SM2 high-alt, 25% assists forced (6.2 of 22.6 legs) | 14,057 | 22.6 | 2.12 | .1455 | .0938 | 1.552 [1.210, 2.005] | +$0.55 | 1.649 | 1.447 |
| SX all eligible legs | 19,092 | 21.7 | 2.02 | .1084 | .0936 | 1.158 [0.919, 1.470] | +$0.16 | 1.191 | 1.126 |
| SL2 high-alt, 25% low rungs forced (4.6 of 20.6) | 13,513 | 20.6 | 2.20 | .0671 | .0936 | 0.717 [0.576, 0.875] | −$0.28 | 0.702 | 0.731 |

SA by stack size: 1 game hit .151 (hit/imp 1.61, 1,644 tickets); 2 games .126 (1.34); 3 games .086 (0.91). Round 018's slate-wide A was 0.810 [0.665, 0.969], so stacking into few games is the big change, not the leg filter.

## Tests (paired on the same game-set draw)
- **H1 SA − SM1** (draws with ≥1 assists leg): .1228 vs .1160, **+0.69pp [−0.90, +2.60]**, 10,623 pairs / 65 slates. INCONCLUSIVE (halves +2.79 / −1.55).
- **H2 SA − SM2**: .1228 vs .1299, **−0.71pp [−1.82, +0.47]**. INCONCLUSIVE; point estimate favors mixing in assists.
- **H3 SA − SL2**: .0957 vs .0652, **+3.05pp [+1.36, +5.25]**, 12,175 pairs / 63 slates. SUPPORTED (exposed); both halves positive (+4.23 / +1.91).
- **H4 legs, low rungs vs high-alt at the same price** (band-stratified y−ask): **−3.06pp [−4.88, −1.22]**, 851 games. SUPPORTED (exposed): low rungs are worse.
  - NBA points: L −2.33pp (1,643) vs A −0.53pp (3,402)
  - NBA threes: L −4.88pp (277) vs A −2.76pp (4,025)
  - NHL points 1+: L −12.91pp (363) vs A 2+ −0.99pp (7,874)
- Context: SA − SX +1.53pp [+0.09, +3.29] (borderline, second half +0.03).

## Verdict
Avoiding low rungs is the part of the idea that holds up: H3 and H4 are both SUPPORTED on exposed data, consistent across halves, with NHL points 1+ NO the worst bucket (−12.9pp vs ask). Avoiding NHL assists is NOT supported: when stacked, mixes with assists hit as often or more (H1, H2 INCONCLUSIVE, point estimates go both ways). Stacking in 1–3 games lifts every non-low-rung build above its ask product on paper (SA 1.19, SM2 1.55), but that is same-game correlation that the combo price may already charge for, and SA's edge fades in the second half.

## Ticket building
No live ticket change from an exposed result. Candidate rule for held-out Dec 15–21: no low-rung NO legs (NBA points ≤15, threes 1+–2+, NHL points 1+) in stacked 10–50x tickets. NHL assists NO not excluded. Promotions: 0.

## Exposed vs held-out
Exposed: 19,092 draws / 79,466 paper tickets / 66 slates. Held-out: 0. Frozen held-out Dec 15–21, same code, once settled and added to the round_017 rows.

VERDICT_SUMMARY: game-stacked (1–3 games) 10–50x NO tickets, exposed 66 slates: low rungs hurt, H3 SA−SL2 +3.05pp [+1.36, +5.25] SUPPORTED, H4 low-rung legs −3.06pp vs high-alt at same price [−4.88, −1.22] SUPPORTED (NHL pts 1+ −12.9pp); assists exclusion not supported, H1 +0.69pp [−0.90, +2.60], H2 −0.71pp [−1.82, +0.47] INCONCLUSIVE; stacks beat ask product on paper (SA 1.189 [0.906, 1.552], SM2 1.552 [1.210, 2.005]) but combo markup not scored and SA fades in second half (0.945); no ticket change; held-out Dec 15–21 frozen; confidence: moderate on low rungs, low on the rest
