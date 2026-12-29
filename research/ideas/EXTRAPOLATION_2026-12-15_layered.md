# Layered extrapolation, Dec 15 2026 (~9:30-10:00 PM PT): OT736F "0.7% to 8.4%" and recent ideas

Ideas bot. Paper only. No bets, no RFQs, no messages sent. Read-only outside research/ideas/.
Blaine's remarks (Dec 15, 9:24-9:31 PM PT, relayed by Grok Bot) are treated as ideas to test, not rules: "figure out parlays that would go to .7% to 8.4% easy", "technically the parlay is .7% but really its like 60%+", "could be 40% or other percents". His 60% and 40% are not treated as measured numbers.

## 1. Verified facts about OT736F

Source: data/real_kalshi_combos.jsonl line 1275 (read-only), research/live_tracker/history/20261215_*.json, research/live_tracker/latest.json, research/live_tracker/ot736f_study/ (candles, scripts, REPORT.md, commit 5c10b6f96).

- Ticket U15_EF3OT736F, order 01a27c75-a718-7378-af2d-44128bfcdfb6, event accept_fill_reconstructed, filled Dec 15 5:26:55 PM PT.
- The ledger says placer "unknown" and "no placer jsonl row or receipt found". That Blaine placed it himself comes from the relay and the tracker status note, not from the ledger row.
- 28 legs, all 28 NO, in 3 games: 12 NBA points (DEN@POR, lines 15+ to 35+), 9 NHL points (NYI@UTA), 7 NHL points (WSH@DAL).
- Stake $1.498 all-in (cost $1.40404 + fee $0.09396), 31.91 contracts, payout $31.91. Multiple 31.91 / 1.498 = 21.30x. 1/21.3 = 4.69%.
- model_p and side_ask are null on all 28 legs.
- Tracked chance series (live_tracker/history):

| Time PT | Tracked | Won | Open |
|---|---|---|---|
| 8:45 PM | 4.57% | 0 | 28 |
| 8:46 PM | 1.35% | 0 | 28 |
| 8:47 PM | 17.20% | 0 | 28 |
| 8:48 PM | 14.72% | 0 | 28 |
| 8:49 PM | 13.55% | 0 | 28 |
| 8:54 PM | 10.30% | 9 | 19 |
| 8:59 PM | 1.55% | 9 | 19 |
| 9:06 PM | 0.81% | 9 | 19 |
| 9:13 PM | 0.71% | 9 | 19 |
| 9:22 PM | 8.41% | 9 | 19 |
| 9:33 PM | 8.58% | 16 | 12 |

- The series is still live: 16 won, 0 lost, 12 open at 9:33 PM PT.
- Starting chance was not 0.7%. At 5:27 PM PT the product of the 28 NO leg mids was 3.26% and the product of NO asks was 4.02% (my recompute from the study candles matches REPORT.md). The payout implies 4.69%. The first tracker snapshot, 8:45 PM PT, was 4.57%. The ticket that did start near 0.7% was D4OJFS (mid product 0.77%), which lost.
- Why it read 0.71% at 9:13 PM PT: (a) real: DeRozan had 17 points, and his 20+ NO leg fell from about 93% pregame to about 19.5%; (b) artifact: the 7 WSH@DAL books were wide (YES bid 0.00-0.02, YES ask 0.65-0.96), and the tracker prices a leg at the bid/ask mid, so those NO legs were priced near 0.51-0.60. Rebuilding with the tracker's rule gives 0.705% at 9:13; pricing the wide legs from the bid side gives 8.125%. By 9:22 the books were tight again and the tracker read 8.41%. WSH@DAL ended 9:19 PM PT and all 7 of those legs won.
- History proxy for the starting chance (study REPORT.md): product of season under-rates 3.08%, shrunk to market 3.55%. Same-team NO stacks showed no boost (DEN 43.5% vs 42.0% independent; POR 64.0% vs 67.7%).
- Settled combos (my recompute, unique combo tickers): 378 settled, 6 wins, all priced at 23%+ implied. 0 wins among 342 priced under 10% implied (about 4.2 expected). 0 of 59 at 0.5-1.0% implied.

## 2. Counterarguments first

1. A parlay the market prices near 3-5% that our model calls 60% would almost surely mean the model is wrong. Scout #354: model-favored legs hit 81.8% vs mean cal 91.0% and mid 82.2%. Scout #285: the cal_p edge on >=0.80 legs is mostly model error. No model p was saved for OT736F, so there is no model number to compare at all.
2. The 0.71% was a live reading during the games, not the starting price, and most of the drop and the climb back was a quote artifact plus one real leg (DeRozan). Live movement is not evidence of value.
3. Even the corrected live chance, about 8%, is far from 40-60%. DeRozan's NO leg alone was about 19.5%.
4. Settled history gives no support: no combo priced under 10% implied has won.

## 3. Layered extrapolation from OT736F

### Layer 1 (direct)
| ID | Extrapolation | Kept? |
|---|---|---|
| L1-a | The 0.7% -> 8.4% climb is mostly a tracker wide-book artifact, not a change in the ticket. | Kept -> IDEA-353 |
| L1-b | Does our model joint beat the starting market chance on parlays priced near 1-5%? | Dropped: no model p on OT736F; scouts #354/#285 and playbook C2 already show model-over-market legs hit at the market. |
| L1-c | Which leg features make a parlay's real chance higher than posted? Candidates: all-NO, high lines, few games, same side. | Partly kept -> IDEA-355, IDEA-356 |
| L1-d | What makes a live chance climb? Legs resolving as wins, time running down on NO legs, and quote books tightening. | Folded into IDEA-353/354 |
| L1-e | "Easy" means a high chance of winning, so look for tickets that start at 10%+ implied. | Dropped: all 6 combo wins were 23%+ implied, but that is the low-payout band we already use; no new test. |

### Layer 2 (from the kept layer-1 items)
| ID | Extrapolation | Kept? |
|---|---|---|
| L2-a | If wide books distort one ticket, they should distort many at once: look for simultaneous drops across tickets. | Folded into IDEA-353 (Dec 11: 16/20 and 17/20 live tickets dropped 50%+ at the same snapshot). |
| L2-b | If the displayed live chance can be wrong by 9-11x, check whether it is calibrated against outcomes at all. | Kept -> IDEA-354 |
| L2-c | Same-game stacks of same-side NO legs on high lines may have a joint above the product. | Kept -> IDEA-355 |
| L2-d | Cash out when the tracker shows a false low? No: a sale depends on the combo bid, not the tracker; IDEA-06/126/195 cover cash-out and IDEA-126 is parked for lack of combo bid history. | Dropped as duplicate |
| L2-e | Decided-but-unsettled legs (inactive markets) should be priced from the box score. | Folded into IDEA-353 |

### Layer 3 (from layer 2)
| ID | Extrapolation | Kept? |
|---|---|---|
| L3-a | If tracker swings are artifacts, then "climbs" should not predict wins. Test climbs vs outcomes. | Folded into IDEA-354 |
| L3-b | If high-line NO legs are safer than priced, cushion (line vs season average) should predict hit-minus-ask. | Kept -> IDEA-356 (close to IDEA-201) |
| L3-c | NHL assists NO at 1+ is a low bar and killed D4OJFS/JSAQWU; avoid it. | Dropped: two tickets, and family floors already exist (IDEA-200); IDEA-19 covers NHL NO rungs. |
| L3-d | Price untracked fills from candles at fill time to score them. | Dropped: IDEA-351 already proposes rebuilding untracked fills from candles. |

## 4. Layered extrapolation from recent ideas (344-352)

| Idea | Result | Extrapolation | Verdict |
|---|---|---|---|
| 344 entry timing | lost (6.4% of legs bought >8h out; +0.41c saving at 8h) | Does live entry after some legs resolve get better combo prices? | Dropped: IDEA-193 (live in-game combos) and IDEA-47 (live vs pregame markup). |
| 345 markup by lead | inconclusive (metric degenerate) | Markup by quote width instead of lead. | Dropped: IDEA-320 (wide-book NO tax), IDEA-95/242 (maker markup). |
| 346 CBB favorite overconfidence | lost for past Nov-Dec; Jan-Mar overconfident -5.8 pp | Phase-dependent shrinkage toward the spread. | Dropped: MR-54 already tested it, DROP (the gain is the market replacing the model). |
| 347 combo overpay split | duplicate | Same split by same-player pairs. | Dropped: IDEA-95/100. |
| 348 model-EV payout ceiling | held | Ceiling using mid instead of model. | Dropped: IDEA-173 honest EV, V-173b. |
| 349 ticket-level calibration | duplicate | Live version: displayed chance vs outcome. | Became IDEA-354, which scores the live display, not pregame misses. |
| 350 later tickets get leftovers | held | n/a | No new variant. |
| 351 untracked fills | held | Rebuild OT736F legs from candles. | Dropped: part of 351; the study already rebuilt them. |
| 352 market-type night shocks | held | Same-night shock within one game's NO points legs. | Dropped: IDEA-260 (game-level clustering), IDEA-352 itself. |

## 5. Surviving new ideas

### IDEA-353 (SL) Live tracker wide-book artifact
Test, data, metric, risk, counterargument and confidence are in ideas.jsonl. Short form: label wide/pulled books at every no-new-loss 50%+ drop or 2x+ jump in live_tracker/history, recompute with last tight quote or box score, and measure how many swings the artifact explains. Confidence high for OT736F, low-moderate for other dates.

### IDEA-354 (SL) Tracker calibration vs outcomes
Bin displayed live chance at fixed progress points and compare with hit rates, before and after correction. Also count false 100%/won snapshots (Dec 8 7:51 PM PT BSF2ZU and 2DK4L5 showed 100.0% won, then lost). TOO SHORT at 8 tracker dates.

### IDEA-355 (SL) Same-game same-side NO stacks on high lines
Box-score synthetic sets, k = 3-12, observed vs independent all-hit, then maker markup on stacked receipts. Counter: IDEA-217 maker charge grows with NHL-NO legs per game.

### IDEA-356 (SL+MR) Cushion vs line for NO legs
Hit-minus-ask vs cushion, controlling for ask band. Counter: mid is calibrated; close to IDEA-201.

## 6. Dropped as duplicates
- Model joint vs market on low-priced parlays: scouts #354, #285, #287, playbook C2.
- Cash-out on tracker lows: IDEA-06, 126, 195.
- Rebuild untracked fill prices: IDEA-351.
- Live entry pricing: IDEA-193, 47.
- Phase shrinkage: MR-54 (DROP).
- Combo overpay split: IDEA-95, 100.
- NHL assists NO low bar: IDEA-19, 200; two tickets only.
- Same-game clustering in general: IDEA-260 (355 kept only as the high-line same-side NO version).
