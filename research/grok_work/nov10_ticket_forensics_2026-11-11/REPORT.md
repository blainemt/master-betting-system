# Nov 10 real-ticket forensics + selected-leg reliability (2026-11-11, Grok Bot, no Codex)

Research only. No orders, no model/pipeline edits, data/real_bets read-only. Settlements come from Kalshi's public market endpoint (`kalshi_leg_settlements.json`, all `finalized`).

## 1. Nov 10 real Kalshi tickets: all 6 settled, all lost
Total all-in stake $5.9102; payout $0.

| ticket | legs | all-in mult | naive joint (claimed) | expected misses | actual misses |
|---|---|---|---|---|---|
| NOV10R_A50 | 8 | 71.95x | 3.24% | 2.77 | 4 |
| NOV10R2_A62 | 9 | 55.04x | 2.22% | 3.05 | 5 |
| NOV10R2_B100 | 10 | 99.48x | 1.56% | 3.35 | 6 |
| T1_100a | 18 | 15.38x | 1.11% | 3.97 | 5 |
| T100b | 18 | 20.83x | 0.93% | 4.10 | 4 |
| T150 | 18 | 14.66x | 1.19% | 3.92 | 4 |

None were near misses (4–6 legs off). The three 18-leg 75%+ tickets were *expected* to miss about 4 legs each, so they lost by design, not because the leg probabilities were badly off (evening 75%+ legs: 19/25 = 76% vs 77.7% claimed, Wilson 57–89%).

Busted legs and by how much (settlement value vs line):
- Montana–San Francisco CBB Over 136.5: 121 (−15.5). On all 3 evening tickets.
- Ajay Mitchell 15+ pts: 14 (−1). On all 3 evening tickets.
- Shai Gilgeous-Alexander 4+ ast: 3 (−1). On all 3 evening tickets.
- Sacramento team total o103.5: 100 (−3.5) (T100a, T150); o107.5 (A50): −7.5; ORL@SAC game Over 219.5 (B100): 207 (−12.5). Model 0.67–0.78 vs market 0.55–0.66.
- Precious Achiuwa 4+ reb: 3 (−1). Wendell Carter Jr. 10+ pts: 8 (−2). Joel Embiid 30+ PRA: 23 (−7).
- NHL 1+ points (afternoon tickets): Eriksson Ek, DeBrincat, Laferriere, Brady Tkachuk, Kempe all 0 pts; NHL 1+ pts legs hit 2/7 vs model ≈0.62.
- Afternoon model-selected legs overall: 7/15 vs claimed 0.667 (market 0.615); Wilson 25–70%.

Structural lesson: the three evening tickets shared three busting legs, so one bad game script (Montana total) or a 1-short prop killed all three at once. Overlap made them one bet, not three.

## 2. Selected-leg reliability, all real-ticket pregame legs (Oct 28 – Nov 10)
Data: every leg with a Kalshi ticker in data/real_bets receipts/leg files. Live/in-game legs, mapping-issue legs, and legs with no price are excluded. Deduped by (ticker, side). 714 graded legs, 165 games; 533 have a real model probability (others used market as the claimed prob). Market = mid if recorded, else the ask (the ask overstates the probability by about half the spread).

Claimed-prob reliability (all 714):
| claimed | n | mean claimed | hit | Wilson 95% |
|---|---|---|---|---|
| <0.60 | 12 | 0.540 | 0.583 | 0.32–0.81 |
| 0.60–0.70 | 79 | 0.645 | **0.570** | 0.46–0.67 |
| 0.70–0.80 | 214 | 0.756 | 0.780 | 0.72–0.83 |
| 0.80–0.90 | 302 | 0.840 | 0.864 | 0.82–0.90 |
| 0.90–0.95 | 88 | 0.923 | 0.932 | 0.86–0.97 |
| ≥0.95 | 19 | 0.965 | 1.000 | 0.83–1.00 |

Model-prob legs (n 533 / 114 games): mean p 0.795, market 0.802, hit 0.820 (0.785–0.850). LL model 0.4358 vs market 0.4239 (dLL +0.0120, game-cluster CI −0.0065..+0.0296); Brier 0.1368 vs 0.1325; ECE 0.038 vs 0.036. On legs the builders actually picked, the model does not beat the market.

By model − market gap:
| gap | n | model | market | hit | Wilson |
|---|---|---|---|---|---|
| <0 | 287 | 0.799 | 0.852 | 0.875 | 0.83–0.91 |
| 0–0.05 | 161 | 0.805 | 0.784 | 0.776 | 0.71–0.83 |
| 0.05–0.10 | 51 | 0.754 | 0.681 | 0.843 | 0.72–0.92 |
| **≥0.10** | 34 | 0.774 | 0.646 | **0.50** | (0.10–0.15: 0.34–0.66) |

The gap ≥0.10 slice is low in two disjoint periods: before Nov 5, 12/20 = 60% (0.39–0.78) vs model 0.785; Nov 5 and later, 6/14 = 43% (0.21–0.67) vs model 0.760. In both, the hit rate is also at or below market (0.656 / 0.631). The 0.10 threshold was picked after looking at the data, so this is exploratory, but it is the Blueprint blind spot #6 ("market far below our p → drop the leg") showing up on real tickets. The Nov 10 afternoon gate allowed gaps up to 15pp, and the SAC total legs (gap 0.12–0.15) all busted.

By family: NFL props hit 0.697 vs model 0.762 (n 66); NBA game lines 0.786 vs model 0.824 (n 84); NBA props 0.875 vs model 0.794 (n 255, underconfident). Others had small n.

## 3. OOS amendment test (time-ordered, expanding window by date, ≥100 training legs)
Candidates fit only on earlier dates: (a) logit blend p' = market + w·(model − market); (b) gap cap p' = min(p, market + c).
Pooled OOS: n 389 legs / 99 games, test dates Oct 30 – Nov 10.
| | LL | Brier | ECE |
|---|---|---|---|
| model | 0.4560 | 0.1453 | 0.036 |
| market | **0.4404** | **0.1397** | **0.028** |
| blend (w 0.21–0.89, drifting toward ~0.2) | 0.4427 | 0.1408 | 0.034 |
| cap (c 0.03–0.185) | 0.4525 | 0.1440 | 0.046 |
dLL blend − model −0.0133 (CI −0.0290..+0.0023); blend − market +0.0023 (CI −0.0088..+0.0119); cap − model −0.0034 (CI −0.0106..+0.0017); model − market +0.0156 (CI −0.0102..+0.0396).

**Decision: REJECTED / null.** No candidate beats market-only out of sample with a CI excluding 0, so no calibration change is adopted. This is consistent with the ledger's "model weight ≈ 0" result, now on selected real-ticket legs too. Nothing in the live or frozen pipelines was modified.

## Proposed amendment (not applied; builder gate, needs a prospective test)
1. Hard-drop any leg where model − market mid ≥ 0.10 (the current gate allows 15–25pp). Retro: 34 legs hit 50% (vs 77% claimed); dropping them would have removed all three SAC-total busts on Nov 10.
2. Cap shared legs across same-night tickets: no leg in more than one of N tickets (the Nov 10 evening trio shared 3 busting legs).
3. The honest joint for a ticket should use the market mid (or the 0.60–0.70 bucket's realized 57%), not raw model p. Legs claimed at 0.60–0.70 hit 57% (n 79).

## Next test
Prospective: on the next real or paper slate, log every candidate leg's (model, mid) at selection. Grade the gap ≥0.10 slice vs the rest, pre-stated: success if the gap ≥0.10 hit rate is below market mean with n ≥ 20 cumulative new legs. NHL 1+ points legs (2/7 Nov 10) need their own reliability table once n ≥ 30.

Files: build_legs.py, fetch_settle.py, analyze.py, selected_legs.json, kalshi_leg_settlements.json, tickets.json, results.json.
