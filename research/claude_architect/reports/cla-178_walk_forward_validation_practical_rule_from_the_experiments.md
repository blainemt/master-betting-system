# CLA-178 — Walk-Forward Validation: "Practical rule from the experiments" (GB-145)

**Worker:** Claude Architect, Worker 8 · **Written:** 2026-12-27, 1:14–1:36 AM PT · **Mode:** research, spec and prototype only
**Source under test:** `research/discovery/all_sport_booster_universe.md`, section 3, sub-heading "Practical rule from the experiments" (four bullets written after 40 quote requests on Dec 26, 2026)
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB. Soccer legs from the experiment are left out of every table.
No database was opened, no quote request or order was sent, no production file was edited, nothing was committed.

---

## 0. Verdict

**Reject the rule as a way to raise leg hit rate or improve calibration. Promote a revised version of it to shadow as a ticket-construction and price audit. Standing rules are unchanged.**

The rule has four bullets. Each was turned into claims that settled tickets, fills and tracked legs on disk can test in date order.

| Rule bullet (GB-145) | What the walk-forward test found | Verdict |
|---|---|---|
| 1. Stack independent 85–99¢ legs from other games or sports; they add close to their full odds multiplier | **Independence is real**: outcome correlation between legs in different games is −0.003 (SE 0.001) within a sport and +0.003 (SE 0.002) across sports. Tickets cut down to one in-band leg per game survived 159 times against 158.6 expected at their asks (298 tickets, 41 slates). **It does not make a leg more likely to hit**: independent legs hit 90.5% at a 90.6¢ ask, same-game legs 90.6% at 90.7¢; within-date difference −0.4 points (SE 1.9). **"Full multiplier" holds only under 25x posted**: fills paid 99.5–101.6% of the posted multiple under 25x, 67–85% at 25–1,000x and 25–47% above 1,000x. | Keep as a build default. **Reject as an accuracy signal.** Shadow with two edits: 85–97¢ band, full credit under 25x only |
| 2. Do not add legs from a game already on the ticket just to raise payout (they return 92–96%) | **Price premise not reproduced**: on 25 real fills under 25x posted, an extra same-game leg cost 0.6% of price (SE 0.3) against 0.3% (SE 0.7) for a leg from a new game; the experiment said 5.7%. **No hidden dependence either**: different-player legs in one game correlate at 0.002 (SE 0.005); blocks of 2+ same-game legs hit 0.98 of the product of their asks (1.01 without protected legs). Dependence sits in the same player: 0.133 (SE 0.024). | **Reject as written.** Replace with a one-leg-per-player default and a quote-time price check |
| 3. Re-quote after each addition and confirm the best maker is still there, especially for 99–100¢ legs | No quote log exists after the experiment, so maker presence cannot be tested forward. The hit-rate side can: tracked legs asked at 99¢ hit 97.6% (783 legs), at 98¢ 96.7% (881 legs). A 99¢ leg adds 1.0% of payout and loses 2.4% of the time. | Maker check: **shadow, needs a collector**. Padding with 98¢+ legs: **stop in shadow builds** |
| 4. Keep `*PROT` on every YES player prop; Protected Picks stays on | Standing rule, not up for a vote here. It does not buy accuracy: protected YES legs at 85–99¢ hit 87.2% against a 91.3¢ ask (−4.0 points, SE 0.8, 595 legs, 7 dates), and unprotected YES props on the same dates were equally weak. One threshold held on a fit-then-test split: protected YES legs asked at 95¢+ hit 100% (52 legs, Dec 21–23) and then 95.3% (64 legs, Dec 24–26); below 95¢ they hit 83.4% and then 85.9%. | Rule stays. **Shadow a 95¢ floor** before a protected YES leg is counted as a 90%+ leg |

Hit rate and calibration for the four leg groups the brief names (unique settled legs from real tickets, asks 85–99¢, game dates Nov 1 – Dec 26; "walk-forward Brier" compares the ask with the ask plus an offset learned only from earlier dates for the leg's rule status):

| Group | Legs / dates | Mean ask | Hit | Hit − ask (SE) | Brier: ask → with rule offsets | Independent-only effect (SE) |
|---|---|---|---|---|---|---|
| All legs asked 90–99¢ | 3,168 / 36 | 93.0 | 92.4 | −0.5 (0.5) | 0.0697 → 0.0698 | −1.9 (2.0), 312 independent legs |
| Protected floors (`*PROT` YES) | 595 / 7 | 91.3 | 87.2 | −4.0 (0.8) | 0.1108 → 0.1112 | not measurable (14 independent legs) |
| NO ceilings (player prop NO) | 2,732 / 24 | 90.7 | 91.5 | +0.8 (0.5) | 0.0769 → 0.0769 | +3.9 (3.2), 109 independent legs |
| Tail totals, spreads, win margins | 886 / 26 | 90.2 | 90.0 | −0.3 (0.7) | 0.0897 → 0.0899 | −1.7 (2.5), 340 independent legs |

No group gains. The offsets never beat the plain ask, and the independence flag moves hit rate by less than its standard error everywhere.

What the rule does deliver is a different ticket. As placed, the 413 fully priced tickets averaged 35 legs and 7 survived (1.7%); the product of their asks implied 14.8. The same tickets cut to in-band legs, one per game, average 8.8 legs and 53% survive, exactly as their asks imply. That is fewer and safer legs, not better legs: the legs still hit at their ask, so no stacking rule turns them into an edge.

**What to do with it.** Nothing goes live. Section 9 gives the revised rule (9.1), the audit record `combo_rule_audit.v1` (9.4), the prototype and the promotion tests (9.5). The prototype `CLA-178_scripts/cla178_rule_audit.py` has not been executed because Python is refused in this runner.

**Two things to know before relying on this:**

- **NCAAB scope conflict.** This brief lists NCAAB as a core sport. The source document and the placement gate exclude NCAAB from Kalshi parlays. I report NCAAB rows where they exist and do not resolve the conflict. It matters: NCAAB is the one sport where independent legs ran worse than same-game legs (−5.2 points, SE 3.0).
- **Thin sports.** NFL has 418 in-band test legs, NCAAF 47, MLB none. For those three the result is "not shown", not "passed".

---

## 1. What the rule says and how it was made testable

The four bullets, quoted from the source:

1. Stack **independent** 85–99¢ legs: other sports, or other games in the same sport. They add close to their full odds multiplier.
2. Avoid adding legs from a game already on the ticket just to raise the payout. They return about 92–96% of face value and can lower the best quote.
3. Re-quote after each addition and confirm the best maker is still present, especially for 99–100¢ legs.
4. Keep `*PROT` on every YES player prop. Protected Picks stays on for every Kalshi parlay.

These are mostly statements about price. The brief asks whether following them improves the realized hit rate and calibration of legs. So each bullet was split into an outcome claim and a price claim:

| Id | Claim | Test | Section |
|---|---|---|---|
| C1 | Legs inside 85–99¢ are the right band | Hit rate against ask by price band; test folds | 3 |
| C2 | An independent leg is more likely to hit, or is better calibrated, than a same-game leg | Leg tables, within-date effect, walk-forward Brier | 4.1–4.3 |
| C3 | Legs in different games (and sports) fail independently | Pair correlation of walk-forward residuals; one-per-game ticket survival | 4.4, 5 |
| C4 | Same-game legs fail together (so the maker's haircut is a fair charge) | Same-game block survival against the product of asks; walk-forward block factor | 4.5 |
| C5 | Independent legs are paid at the full product of asks | Real fills by posted multiple, two periods | 6.1 |
| C6 | Same-game legs are paid 92–96% | Real fills under 25x: markup against same-game leg count | 6.2 |
| C7 | 99–100¢ legs are safe to add if the maker stays | Hit rate of 98–99¢ legs, placed and tracked; survival cost per unit of payout | 7 |
| C8 | `*PROT` on YES props helps the leg | Protected against unprotected YES props, same dates; fit-then-test threshold | 8.1 |
| C9 | The rule carries over to Dabble 16-leg slips | Same-event concentration against hit rate on graded slips | 8.2 |

"Independent" has one definition throughout: the leg is the only leg from its game on that ticket. "Same-game" means the ticket holds two or more legs from that game.

## 2. Data and method

### 2.1 Sources (all read with inline `jq`; nothing else runs in this runner)

| Source | What it is | Size used |
|---|---|---|
| `CLA-175_scripts/tl.jsonl` | Ticket-leg table of every fully graded real Kalshi combo ticket, built by the CLA-175 worker from `data/real_kalshi_combos.jsonl`. Ask at placement, outcome, game key, legs per game on the ticket | 561 tickets, 18,202 graded ticket-legs, Sep 23 – Dec 26. I re-ran its headline check before using it and got the same numbers |
| `CLA-080_scripts/fills.jsonl`, `fills_raw.jsonl` | Real combo fills with buyer price and product of leg asks | 234 priced fills, 19 dates |
| `CLA-103_scripts/panel_trk.jsonl` | Tracked candidate legs (not only the ones we placed) with last pregame ask and mid | 25,712 legs, Dec 3–25 (NBA props, NCAAB lines, NHL points) |
| `CLA-111_scripts/wf_slips.jsonl`, `wf_legs.jsonl` | Dabble 16-leg slips and graded unique legs | 78 slips (54 with all 16 legs graded), 962 legs |
| `CLA-076_scripts/` | The 40 experiment quote requests, flattened | cited, not re-derived |

Extracts made for this report are in `CLA-178_scripts/` (`tix.jsonl`, `wf_legs.jsonl`, `blocksA.jsonl`, `blocksB.jsonl`), with the programs and check values in its `README.md`.

### 2.2 Sample after filters

- Core-sport tickets: 560. Fully priced (every graded leg has an ask): 413 on 44 slates, Oct 21 – Dec 26. The other 147 have at least one graded leg with no logged ask (144 have none at all) and are used nowhere below.
- Unique priced legs (one row per market, side and independence flag): 8,300. Test rows (game date Nov 1 or later): 7,899 on 42 dates. In band (85–99¢): 5,265 on 36 dates.
- By sport, in-band test legs: NBA 3,463, NHL 826, NCAAB 511, NFL 418, NCAAF 47, MLB 0.

### 2.3 Walk-forward design

- **Folds by slate date:** F0 through Oct 31 (burn-in only), F1 Nov 1–15, F2 Nov 16–30, F3 Dec 1–10, F4 Dec 11–20, F5 Dec 21–26.
- **Nothing the rule uses comes from after the bet.** Rule status, band, independence and the per-game pick use only the ask at placement and the ticket's own leg list.
- **Fitted pieces use earlier dates only.** Calibration offsets for a leg dated D are `sum(hit − ask) / (n + 200)` over legs dated before D, by rule status (`p1`) and by class × rule status (`p2`). Same-game block factors are `(wins + 20) / (expected wins + 20)` over earlier dates by block size. The protected-floor threshold was chosen on Dec 21–23 and scored on Dec 24–26. The fill-price table was read on Dec 1–20 and checked on Dec 21–26.
- **Errors are clustered by date** (legs, blocks) or by slate (tickets). Legs on one night share games, injuries and whistle; a binomial error would be too small.
- **Rule status** of a leg, first match wins: `LOW` (ask under 85¢), `HI` (over 99¢), `UNPROT` (YES player prop not in a `*PROT` series), `SAMEGAME`, `CONFORM`.

### 2.4 Limits that apply to every table

- These are legs **we chose to place**, not the whole board. Section 7 uses the tracked candidate panel where the placed sample is too small.
- The ask is the one logged at placement. It was not re-checked against a quote tape.
- Independent legs are scarce: 513 in-band test legs on 24 dates that also hold same-game legs. Every "independent against same-game" contrast has a standard error near 2 points or worse.
- Tickets from one evening share legs. Ticket tables use unique leg sets and slate-clustered errors; raw ticket counts overstate the evidence.

---

## 3. C1 — is 85–99¢ the right band?

Unique priced legs, all dates, six sports:

| Ask band | Legs | Dates | Mean ask | Hit | Hit − ask (SE) | Brier |
|---|---|---|---|---|---|---|
| under 70¢ | 529 | 30 | 59.5 | 62.2 | +2.7 (2.0) | 0.2294 |
| 70–79¢ | 1,012 | 35 | 75.3 | 74.0 | −1.3 (1.5) | 0.1919 |
| 80–84¢ | 1,323 | 40 | 82.2 | 79.4 | **−2.8 (1.2)** | 0.1638 |
| 85–89¢ | 2,164 | 40 | 87.2 | 87.8 | +0.6 (0.7) | 0.1067 |
| 90–94¢ | 2,564 | 39 | 92.0 | 91.4 | −0.6 (0.7) | 0.0785 |
| 95–98¢ | 641 | 31 | 96.1 | 96.3 | +0.1 (0.6) | 0.0361 |
| 99¢ | 63 | 7 | 99.0 | 96.8 | −2.2 (3.1) | 0.0312 |
| 100¢ | 4 | 2 | 100.0 | 100.0 | — | — |

By fold, legs the band-plus-protection part of the rule admits (`CONFORM` + `SAMEGAME`) against legs it rejects (`LOW`, `UNPROT`, `HI`):

| Fold | Admitted: legs / dates | Ask | Hit | Hit − ask (SE) | Rejected: legs / dates | Ask | Hit | Hit − ask (SE) |
|---|---|---|---|---|---|---|---|---|
| F1 Nov 1–15 | 457 / 10 | 92.0 | 91.5 | −0.5 (1.0) | 722 / 11 | 78.4 | 79.2 | +0.8 (1.6) |
| F2 Nov 16–30 | 547 / 6 | 89.9 | 92.1 | +2.2 (1.0) | 832 / 10 | 80.7 | 80.5 | −0.2 (1.2) |
| F3 Dec 1–10 | 860 / 6 | 90.3 | 90.7 | +0.4 (0.5) | 809 / 6 | 78.2 | 77.3 | −0.9 (2.3) |
| F4 Dec 11–20 | 719 / 5 | 90.3 | 90.5 | +0.3 (1.7) | 597 / 7 | 81.8 | 80.1 | −1.8 (1.7) |
| F5 Dec 21–26 | 1,677 / 5 | 91.0 | 89.9 | −1.2 (0.5) | 679 / 6 | 81.7 | 77.8 | −3.9 (1.8) |

Reading:

- **The 85¢ floor is sound.** Legs under 85¢ hit 74.5% in the test folds (2,630 legs); legs inside the band hit 90.6% (5,265 legs). That gap is what a higher ask means, not skill. The extra finding is that the 80–84¢ band also ran 2.8 points *under* its ask, so those legs were overpriced on top of being riskier.
- **The floor is a filter, not a calibrator.** Adding the earlier-date shortfall of `LOW` legs to their ask did not improve the Brier score out of sample (0.1862 against 0.1864). Use the floor to exclude legs; do not use it to adjust probabilities.
- **Inside the band the ask is honest.** Admitted legs sat within about one standard error of their ask in four of five folds; F5 ran 1.2 points under (the protected-floor shortfall of section 8.1).
- **The top of the band is the weak edge.** 63 placed legs at 99¢ hit 96.8%. Section 7 settles this on the larger tracked panel.

Test-fold table by class and band (unique legs, Nov 1 – Dec 26):

| Class | 85–89¢: n, hit − ask (SE) | 90–94¢ | 95–97¢ | 98–99¢ |
|---|---|---|---|---|
| NO ceilings | 1,074, +1.4 (0.9) | 1,292, +0.6 (0.8) | 290, −0.8 (0.9) | 76, +1.6 (all hit) |
| Protected YES floors | 207, −3.5 (1.5) | 268, **−6.6 (1.2)** | 73, 0.0 (2.1) | 47, +1.6 (all hit) |
| Unprotected YES props | 410, +1.2 (2.1) | 466, −0.7 (1.1) | 113, −0.1 (2.7) | 16, −4.7 (1.9) |
| Tail totals and spreads | 388, +0.3 (1.3) | 450, −1.0 (0.9) | 48, +2.2 (2.3) | 0 |
| Moneylines and other game legs | 18, +1.9 (8.4) | 21, +3.9 (5.0) | 7, +4.1 | 1 |

By sport, in-band test legs:

| Sport | Class | Legs / dates | Ask | Hit | Hit − ask (SE) |
|---|---|---|---|---|---|
| NBA | NO ceilings | 1,698 / 20 | 91.0 | 91.5 | +0.5 (0.6) |
| NBA | Protected YES | 544 / 7 | 91.3 | 87.9 | −3.5 (0.5) |
| NBA | Unprotected YES | 951 / 27 | 90.6 | 90.5 | 0.0 (0.7) |
| NBA | Tail totals and spreads | 268 / 17 | 89.6 | 91.8 | +2.2 (1.7) |
| NHL | NO ceilings | 740 / 15 | 89.8 | 91.5 | +1.7 (0.9) |
| NHL | Tail totals and spreads | 81 / 13 | 90.0 | 92.6 | +2.6 (3.4) |
| NFL | NO ceilings | 294 / 6 | 91.6 | 91.5 | −0.1 (1.9) |
| NFL | Protected YES | 51 / 3 | 90.5 | 80.4 | −10.1 (7.3) |
| NFL | Unprotected YES | 53 / 6 | 88.7 | 90.6 | +1.8 (5.2) |
| NFL | Tail totals and spreads | 20 / 5 | 90.7 | 85.0 | −5.7 (10.8) |
| NCAAB | Tail totals and spreads | 471 / 12 | 90.5 | 89.0 | −1.6 (1.2) |
| NCAAF | Tail totals and spreads | 46 / 4 | 90.8 | 87.0 | −3.8 (5.1) |
| MLB | — | 0 | — | — | — |

---

## 4. C2–C4 — does independence change whether legs hit?

### 4.1 Leg level, by rule status

All dates, unique legs:

| Rule status | Legs | Dates | Ask | Hit | Hit − ask (SE) | Brier |
|---|---|---|---|---|---|---|
| `CONFORM` (in band, independent, protection rule met) | 498 | 27 | 90.5 | 90.6 | 0.0 (1.5) | 0.0851 |
| `SAMEGAME` (in band, protection rule met, same-game) | 3,807 | 30 | 90.7 | 90.6 | −0.2 (0.5) | 0.0843 |
| `UNPROT` (in band, unprotected YES prop) | 1,127 | 33 | 90.5 | 90.8 | +0.3 (0.7) | 0.0835 |
| `LOW` (under 85¢) | 2,864 | 45 | 75.6 | 74.3 | −1.3 (0.9) | 0.1859 |

By fold, `CONFORM` against `SAMEGAME`:

| Fold | `CONFORM` legs / dates | Hit − ask | `SAMEGAME` legs / dates | Hit − ask |
|---|---|---|---|---|
| F1 | 54 / 6 | +5.5 | 403 / 8 | −1.3 |
| F2 | 50 / 4 | +5.5 | 497 / 6 | +1.9 |
| F3 | 226 / 6 | −3.0 | 634 / 5 | +1.6 |
| F4 | 42 / 5 | −6.3 | 677 / 5 | +0.7 |
| F5 | 111 / 4 | +2.8 | 1,566 / 5 | −1.4 |

The sign flips: three folds favour independent legs, two favour same-game legs. There is no stable effect to learn.

### 4.2 Walk-forward calibration

Test legs, Nov 1 – Dec 26. `p1` = ask plus the earlier-date offset for the leg's rule status; `p2` = ask plus the earlier-date offset for class × rule status. Difference is `p` minus ask, negative means better; SE is the paired, date-clustered error of that difference.

| Segment | Legs / dates | Brier, ask | Brier, `p1` | Brier, `p2` | `p1` − ask (SE) | `p2` − ask (SE) | Brier of a constant |
|---|---|---|---|---|---|---|---|
| All priced legs | 7,899 / 42 | 0.1182 | 0.1183 | 0.1183 | +0.00013 (0.00007) | +0.00007 (0.00013) | 0.1258 |
| In band 85–99¢ | 5,265 / 36 | 0.0843 | 0.0844 | 0.0843 | +0.00009 (0.00006) | −0.00001 (0.00007) | 0.0852 |
| 90–99¢ | 3,168 / 36 | 0.0697 | 0.0698 | 0.0696 | +0.00013 (0.00007) | −0.00002 (0.00009) | 0.0700 |
| `CONFORM` | 483 / 25 | 0.0859 | 0.0862 | 0.0861 | +0.00032 (0.00043) | +0.00029 (0.00045) | 0.0862 |
| `SAMEGAME` | 3,777 / 29 | 0.0839 | 0.0840 | 0.0838 | +0.00007 (0.00007) | −0.00007 (0.00007) | 0.0849 |
| Protected YES, in band | 595 / 7 | 0.1108 | 0.1112 | 0.1102 | +0.00036 (0.00025) | −0.00064 (0.00036) | 0.1114 |
| NO ceilings, in band | 2,732 / 24 | 0.0769 | 0.0769 | 0.0769 | +0.00002 (0.00006) | +0.00003 (0.00008) | 0.0777 |
| Tail totals, in band | 886 / 26 | 0.0897 | 0.0899 | 0.0899 | +0.00023 (0.00023) | +0.00019 (0.00024) | 0.0904 |
| Tail totals, independent | 340 / 16 | 0.0964 | 0.0970 | 0.0968 | +0.00063 (0.00058) | +0.00038 (0.00057) | 0.0970 |

Two things stand out. First, no rule-based offset beats the ask in any segment; the nearest is the protected-YES class offset at 1.8 standard errors on seven dates. Second, inside 90–99¢ the ask barely beats a constant (0.0697 against 0.0700): within that band, price does not rank legs. This matches the CLA-087 finding for NO ceilings and is the reason no within-band ranking is proposed here.

### 4.3 Within-date effect of independence

To remove "good night, bad night" from the comparison, hit-minus-ask was demeaned within each game date and regressed on the independence flag. In-band test legs:

| Segment | Legs (independent) | Dates with both kinds | Independent: hit @ ask | Same-game: hit @ ask | Effect of independence (SE) |
|---|---|---|---|---|---|
| All in band | 5,265 (513) | 24 | 90.3 @ 90.5 | 90.6 @ 90.7 | −0.4 (1.9) |
| 90–99¢ | 3,168 (312) | 22 | 91.0 @ 92.6 | 92.6 @ 93.0 | −1.9 (2.0) |
| 85–89¢ | 2,097 (201) | 21 | 89.1 @ 87.3 | 87.7 @ 87.2 | +1.4 (3.0) |
| NO ceilings | 2,732 (109) | 16 | 94.5 @ 89.9 | 91.4 @ 90.8 | +3.9 (3.2) |
| Tail totals and spreads | 886 (340) | 11 | 89.1 @ 90.7 | 90.5 @ 89.9 | −1.7 (2.5) |
| YES props, protected and not | 1,600 (44) | 9 | 90.9 @ 90.4 | 89.3 @ 90.8 | +2.7 (6.1) |
| NBA | 3,463 (103) | 16 | 92.2 @ 90.6 | 90.7 @ 90.8 | +0.4 (4.2) |
| NHL | 826 (81) | 10 | 96.3 @ 89.5 | 91.1 @ 89.9 | +5.7 (3.1) |
| NFL | 418 (26) | 5 | 96.2 @ 92.4 | 89.3 @ 90.9 | +3.1 (2.7) |
| NCAAB | 511 (302) | 7 | 87.4 @ 90.6 | 91.9 @ 90.5 | −5.2 (3.0) |

Nothing reaches two standard errors. The NHL and NCAAB rows point in opposite directions and each rests on 7–10 dates. CLA-175 reported the same pattern (a positive lead outside NCAAB, the opposite sign inside it) and also declined to treat it as an effect of independence. I agree: what separates these legs is who they are (solo legs are mostly game-level NCAAB legs and NHL ceilings), not that they are alone.

### 4.4 Do legs in different games fail independently? (C3)

Residual = outcome minus `p2` (so class-level bias is removed using earlier dates only). Pair correlation by pair type, in-band test legs, one row per market and side:

| Pair type | Pairs | Dates | Correlation (SE) |
|---|---|---|---|
| Same player or same team-level unit | 4,588 | 29 | **+0.133 (0.024)** |
| Same game, different player or unit | 54,143 | 30 | +0.002 (0.005) |
| Different game, same sport, same date | 462,076 | 35 | −0.003 (0.001) |
| Different sport, same date | 260,208 | 28 | +0.003 (0.002) |

The first bullet's premise holds: legs in other games and in other sports fail independently. So does something the rule did not expect: legs on **different players in the same game** are also independent to within half a point of correlation. Dependence lives inside one player's ladder.

### 4.5 Do same-game stacks survive less than their asks imply? (C4)

A block is the set of in-band legs one ticket holds in one game; identical leg sets are counted once.

| Legs in block | Blocks | Games | Dates | Expected joint hit (product of asks) | Realized | Diff (SE) | Realized ÷ expected |
|---|---|---|---|---|---|---|---|
| 1 | 739 | 439 | 37 | 89.9 | 90.3 | +0.3 (1.2) | 1.004 |
| 2–3 | 668 | 333 | 33 | 77.7 | 80.1 | +2.3 (1.9) | 1.030 |
| 4–6 | 480 | 189 | 27 | 62.1 | 59.4 | −2.8 (3.2) | 0.956 |
| 7–10 | 229 | 111 | 26 | 47.4 | 44.1 | −3.3 (3.3) | 0.930 |
| 11+ | 151 | 65 | 17 | 27.6 | 17.2 | **−10.4 (3.4)** | 0.624 |
| All 2+ | 1,528 | 440 | 37 | 63.3 | 62.0 | −1.4 (2.0) | 0.978 |
| 2+, no protected leg | 1,169 | 424 | 37 | 65.3 | 66.1 | +0.8 (1.7) | 1.012 |
| 2+, with a protected leg | 359 | 45 | 7 | 56.9 | 48.5 | **−8.5 (2.1)** | 0.851 |
| 2+, every leg a different player (at most one team-level leg) | 1,045 | 297 | 33 | 66.2 | 65.9 | −0.3 (2.1) | 0.996 |

Same-game stacks without protected legs survive at 1.01 times the product of their asks. The shortfall in big blocks is the protected-floor shortfall (legs missing their own asks, section 8.1) multiplied over many legs; it is not legs dragging each other down.

Walk-forward check: scaling the product of asks by a block-size factor learned on earlier dates did not help (blocks of 2+, 1,486 test blocks on 33 dates: Brier 0.1888 for the plain product, 0.1890 with the factor; difference +0.0002, SE 0.0009).

**Conclusion for bullets 1 and 2 on the outcome side.** There is no dependence penalty to avoid by spreading legs across games, and no accuracy reward for doing it. A maker who charges 5.7% for a different-player same-game leg is charging for a correlation near 0.3–0.5 (CLA-104's conversion) when the measured value is 0.002. If the charge is really there, avoiding it is right for price reasons. Section 6 shows it mostly is not there.

---

## 5. Ticket-level replay of the rule

Each fully priced real ticket was rebuilt under the rule using only its own legs and their asks at placement, then scored on what happened. Identical stripped leg sets are counted once; sets of fewer than two legs are dropped. "Expected" is the sum of ask products.

| Variant | Unique tickets / slates | Mean legs | Survived | Expected at asks | Survived ÷ expected | Diff, points (slate SE) | Slates with a survivor |
|---|---|---|---|---|---|---|---|
| `V0` as placed | 413 / 44 | 35.3 | 7 | 14.8 | **0.47** | −1.9 (0.6) | 6 |
| `V2` in-band legs only (85–99¢), all kept | 315 / 41 | 31.3 | 53 | 55.5 | 0.95 | −0.8 (1.8) | 24 |
| `V2b` band 85–97¢, all kept | 315 / 41 | 30.3 | 54 | 55.7 | 0.97 | −0.5 (1.8) | 25 |
| `V6` in band, one leg per player | 315 / 41 | 26.9 | 55 | 63.7 | 0.86 | −2.8 (1.8) | 26 |
| `V5` in band, two highest asks per game | 308 / 41 | 14.1 | 106 | 116.8 | 0.91 | −3.5 (2.7) | 34 |
| `V1` highest ask per game, no band | 389 / 42 | 10.6 | 138 | 136.5 | 1.01 | +0.4 (2.5) | 32 |
| **`V3` in band, highest ask per game** (the rule) | 298 / 41 | 8.8 | 159 | 158.6 | **1.00** | +0.1 (3.2) | 37 |
| `V3`, test folds only (Nov 1+) | 284 / 36 | 9.0 | 151 | 149.1 | 1.01 | +0.7 (3.2) | 33 |
| `V3lo` in band, lowest ask per game | 305 / 41 | 8.8 | 130 | 126.9 | 1.02 | +1.0 (3.3) | 37 |
| `V4` = `V3` without unprotected YES props | 259 / 34 | 9.0 | 130 | 135.6 | 0.96 | −2.2 (3.2) | 28 |

By fold (raw ticket counts, so repeated leg sets are included; use for direction only):

| Fold | Tickets | `V0` survived / expected | `V3` tickets | `V3` survived / expected | `V3` leg hit @ geometric-mean ask |
|---|---|---|---|---|---|
| F0 Oct 21–31 | 27 | 2 / 1.4 | 18 | 12 / 11.9 | 93.5 @ 90.7 |
| F1 Nov 1–15 | 69 | 1 / 2.7 | 57 | 38 / 37.5 | 92.4 @ 91.6 |
| F2 Nov 16–30 | 64 | 2 / 2.7 | 52 | 27 / 27.8 | 93.6 @ 91.2 |
| F3 Dec 1–10 | 81 | 1 / 4.0 | 61 | 25 / 28.3 | 90.9 @ 91.1 |
| F4 Dec 11–20 | 61 | 1 / 1.5 | 49 | 19 / 21.0 | 89.3 @ 91.3 |
| F5 Dec 21–26 | 111 | 0 / 2.6 | 107 | 76 / 66.6 | 93.7 @ 92.6 |

What this shows:

1. **A rule-conforming ticket is calibrated.** Cut to in-band legs with one per game, survival equals the product of asks in total (159 against 158.6) and in the test folds (151 against 149.1). The independence assumption behind "multiply the asks" is safe for such tickets.
2. **The placed tickets were not.** They survived at 0.47 of what their asks implied. Two things explain it, and neither is same-game dependence. Dropping the sub-85¢ legs alone moves the ratio to 0.95 (`V2`). The rest is leg count: a per-leg shortfall of half a point is invisible on 9 legs and removes a seventh of survival on 27 (`V6`, 0.86).
3. **Which leg is kept per game barely matters.** Highest ask (`V3`) and lowest ask (`V3lo`) are both calibrated. That is the same message as section 4: the rule changes how many legs there are, not how good they are.
4. **Requiring `*PROT` on YES props does not improve the replay** (`V4`, 0.96 against 1.00 for `V3`; inside one standard error).

In dollars: a `V3` ticket has a geometric-mean posted multiple of 2.06x, so a $5.00 ticket pays about $9.94 and survives 53% of the time. The as-placed ticket had a geometric-mean posted multiple of 229x and survived 1.7% of the time. Staking $1.00 on each ticket at the product-of-asks price would have returned $0.96 per ticket under `V3` and $0.06 under `V0`, before fees and maker markup. Neither is positive; the conforming ticket loses slowly because its legs are fairly priced, not because the rule finds value.

Ticket-level audit flags, test tickets as placed (386 tickets, 39 slates). "Excess" is misses minus the misses the asks imply:

| Ticket tier | Tickets / slates | Mean legs | Misses | Implied by asks | Excess (slate SE) |
|---|---|---|---|---|---|
| All | 386 / 39 | 36.4 | 5.43 | 4.90 | +0.53 (0.22) |
| No leg under 85¢ | 79 / 18 | 48.6 | 5.30 | 4.46 | +0.85 (0.38) |
| Up to 20% of legs under 85¢ | 82 / 21 | 46.8 | 4.82 | 4.45 | +0.37 (0.26) |
| 20–50% under 85¢ | 69 / 24 | 39.2 | 5.65 | 5.24 | +0.41 (0.35) |
| Over 50% under 85¢ | 156 / 30 | 23.5 | 5.72 | 5.21 | +0.51 (0.24) |
| No same-game legs | 24 / 8 | 15.7 | 4.38 | 4.48 | −0.10 (0.59) |
| Up to 70% same-game legs | 52 / 16 | 24.1 | 5.15 | 4.42 | +0.73 (0.35) |
| Over 70% same-game legs | 310 / 34 | 40.1 | 5.56 | 5.01 | +0.55 (0.26) |
| No leg at 98¢+ | 351 / 39 | 34.1 | 5.32 | 4.88 | +0.44 (0.22) |
| Has a leg at 98¢+ | 35 / 9 | 59.9 | 6.54 | 5.10 | +1.45 (0.85) |

No tier separates cleanly. Tickets with no sub-85¢ leg had the *largest* excess because they are the late-December protected-floor tickets. A pre-bet audit built on these counts would not have predicted which tickets under-delivered, so none of them is proposed as a veto.

---

## 6. C5–C6 — the price side on real fills

### 6.1 "They add close to their full odds multiplier"

`ln(P / A)`: buyer price over the product of leg asks at placement. Zero means the fill paid the posted multiple.

| Posted multiple | Period | Fills / dates | Median `ln(P/A)` | Share of posted multiple paid (median) | Middle half of `ln(P/A)` |
|---|---|---|---|---|---|
| under 25x | Dec 1–20 | 18 / 8 | +0.005 | 99.5% | −0.018 to +0.101 |
| under 25x | Dec 21–26 | 6 / 1 | −0.016 | 101.6% | −0.022 to −0.013 |
| 25–100x | Dec 1–20 | 30 / 9 | +0.321 | 72.5% | +0.065 to +0.695 |
| 25–100x | Dec 21–26 | 16 / 3 | +0.158 | 85.4% | +0.048 to +0.433 |
| 100–1,000x | Dec 1–20 | 72 / 11 | +0.399 | 67.1% | +0.257 to +0.560 |
| 100–1,000x | Dec 21–26 | 28 / 5 | +0.326 | 72.2% | +0.171 to +0.734 |
| 1,000x+ | Dec 1–20 | 30 / 9 | +0.746 | 47.4% | +0.591 to +1.792 |
| 1,000x+ | Dec 21–26 | 30 / 5 | +1.376 | 25.3% | +0.902 to +1.914 |

The claim is right for the kind of ticket the experiment used (a 1.3x base) and wrong for most of the tickets we place. The zone table read on Dec 1–20 held its ordering on Dec 21–26 in every zone. CLA-176 and CLA-177 reach the same boundary (about 20x) from quote files.

In dollars, for a $5.00 ticket:

| Ticket | Pays if posted multiple were honoured | Pays at the median real fill |
|---|---|---|
| Posted 100x | $467.28 | $312.50 (67.1%) |
| Posted 1,000x | $4,545.45 | $1,162.79 (25.3%, Dec 21–26) |

### 6.2 "Same-game legs return 92–96%"

The 25 fills under 25x posted are the only real tickets priced near the product, so they are where a same-game charge would show.

| Games on the ticket with 2+ legs | Fills | Mean extra same-game legs | Mean `ln(P/A)` | Median |
|---|---|---|---|---|
| 0 | 2 | 0 | −0.037 | −0.001 |
| 1–4 | 11 | 11.2 | −0.004 | 0.000 |
| 5 or more | 12 | 14.3 | +0.030 | −0.005 |

Regression of `ln(P/A)` on the number of games and the number of extra same-game legs (25 fills, 10 dates, date-clustered): intercept −0.085; **+0.0029 per game (SE 0.0065); +0.0062 per extra same-game leg (SE 0.0026)**. The same-game premium over a leg from a new game is therefore about 0.3% (SE about 0.7%), against the 5.7% the experiment measured on one game. The six fills from Dec 26 itself, each holding 4–7 games with two or more legs, priced 0.5–6.2% *below* the product of their asks.

So the same-game haircut is not a property of how these tickets are priced in general. It may be real for a single leg added to a 4-leg base during a live game, which is what the experiment did (three of the four base games had tipped by 5:11 PM PT, per CLA-076). CLA-175 and CLA-177 both failed to reproduce the constant as well.

In dollars, on the experiment's own terms: a $5.00 ticket at a price of 0.75 pays $6.55. Adding an independent 92¢ leg at full credit lifts it to $7.09 (+$0.54). With the 5.7% charge it would pay $6.71 (+$0.16). The gap is $0.38 per $5.00, real money only if the charge exists; the fills say check the quote rather than assume it.

---

## 7. C7 — 99–100¢ legs

### 7.1 Placed legs

87 unique placed legs were asked at 98.5¢ or more. 84 hit (96.6%): NO ceilings 36 of 36, protected YES 36 of 36, unprotected YES props 11 of 14, moneyline 1 of 1. The three misses were unprotected YES props asked at 99¢ (assists 2+ twice, rebounds 2+ once; Oct 28 and Nov 29). I did not check the box scores for why they missed.

### 7.2 Tracked candidate legs (not only the ones we placed)

| Ask | Legs | Dates | Mean mid | Hit | Hit − ask (SE) | Payout added | Chance of losing the ticket on this leg | Survival × payout |
|---|---|---|---|---|---|---|---|---|
| 90–94¢ | 5,420 | 20 | 91.0 | 91.3 | −0.7 (0.3) | +8.7% | 8.7% | 0.992 |
| 95–96¢ | 1,669 | 19 | 94.4 | 93.3 | −2.2 (0.5) | +4.7% | 6.7% | 0.977 |
| 97¢ | 814 | 20 | 95.8 | 97.4 | +0.4 (0.5) | +3.1% | 2.6% | 1.004 |
| 98¢ | 881 | 20 | 96.8 | 96.7 | −1.3 (0.6) | +2.0% | 3.3% | 0.987 |
| 99¢ | 783 | 20 | 97.6 | 97.6 | −1.4 (0.9) | +1.0% | 2.4% | 0.986 |

98–99¢ legs by quote width (bid to ask): 1¢ or less, 333 legs, hit 97.6%; 2¢, 556 legs, 98.0%; 3–4¢, 665 legs, 96.4%; 5¢+, 110 legs, 95.5%. NBA legs alone (268) hit 94.8% at a 98–99¢ ask.

A 99¢ leg is the safest single leg on the board and still the worst addition: it lifts the payout 1% and ends the ticket 2.4% of the time. The experiment's warning (a 99–100¢ leg can lose the best maker) is one cost; this is a second, larger one, and it applies whether or not the maker stays.

### 7.3 A single number for "is this leg worth adding": the cost ratio

`kappa = ln(mid) / ln(ask)`. It is computed from the quote alone, with nothing fitted. A value of 1.0 means the leg costs as much survival as it adds payout; 2.0 means it costs twice as much.

| `kappa` from the quote | Legs | Mean ask | Mean mid | Hit | Predicted `kappa` | Realized `ln(hit)/ln(ask)` | Same, later half (Dec 15–25): predicted / realized |
|---|---|---|---|---|---|---|---|
| up to 1.10 | 5,663 | 88.8 | 88.2 | 88.0 | 1.06 | 1.08 | 1.06 / 1.05 |
| 1.10–1.25 | 4,808 | 91.6 | 90.4 | 90.7 | 1.15 | 1.12 | 1.15 / 1.12 |
| 1.25–1.50 | 1,906 | 95.3 | 93.9 | 94.4 | 1.31 | 1.20 | 1.30 / 1.34 |
| 1.50–2.00 | 1,069 | 97.6 | 96.2 | 96.4 | 1.59 | 1.48 | 1.58 / 1.71 |
| over 2.00 | 805 | 98.8 | 97.2 | 96.9 | 2.40 | 2.66 | 2.27 / 2.12 |

The quote-time ratio tracked the realized ratio in every bucket and in the later half taken alone. CLA-176 found the same with a different bucketing. This replaces the rule's fixed 99¢ top edge with something measurable per leg: a leg at 97¢ with a 1¢ book passes; a leg at 99¢ with a 3¢ book does not.

---

## 8. C8–C9 — protection and Dabble

### 8.1 `*PROT` on YES player props

Same-date comparison (dates on which protected YES legs were placed; unique legs, ask up to 99¢):

| Date | Protected YES: legs, hit − ask | Unprotected YES: legs, hit − ask |
|---|---|---|
| Nov 10 | 8, −31.5 | 17, −5.9 |
| Nov 27 | 10, −13.6 | 4, −7.0 |
| Dec 21 | 292, −7.1 | 12, −1.6 |
| Dec 22 | 18, +2.5 | 4, −17.0 |
| Dec 23 | 174, −5.7 | 83, −6.5 |
| Dec 25 | 80, −4.4 | 59, −4.2 |
| Dec 26 | 210, −3.6 | 30, −4.7 |

On the three dates with a usable unprotected sample (Dec 23, 25, 26) the two kinds were equally weak. The shortfall belongs to YES floors on those nights, not to the protected series.

Fit-then-test by ask band (protected YES):

| Ask band | Fit, Dec 21–23: legs, ask, hit | Test, Dec 24–26: legs, ask, hit |
|---|---|---|
| under 85¢ | 130, 80.3, 70.8 | 65, 80.9, 73.8 |
| 85–89¢ | 128, 87.0, 83.6 | 76, 87.0, 82.9 |
| 90–94¢ | 174, 92.0, 83.3 | 87, 91.9, 88.5 |
| 95–99¢ | 52, 96.9, **100.0** | 64, 96.8, **95.3** |

A floor chosen on the fit period ("a protected YES leg counts as a 90%+ leg only at 95¢ or more") held on the test dates: 95.3% above the floor against 85.9% for the 163 legs at 85–94¢ (fit period: 100% against 83.4% on 302 legs). This is two test dates and 64 legs. It is a shadow threshold, not a finding.

Counting convention: a leg placed on several tickets at different asks is assigned to the band of its first appearance. Assigning it to the 85–94¢ band if *any* appearance was in that band gives 83.9% (311 legs) and 85.6% (167 legs); the conclusion does not change.

Void outcomes in the grading rows (each row is a ticket-leg, so repeated legs count more than once): protected YES 71 of 6,454 (1.1%); unprotected YES player props 19 of 4,732 (0.4%); NO player props 86 of 10,276 (0.8%); game-level legs 0 of 5,032. Whatever protection does at settlement, it does not show up as a higher hit rate on graded legs.

Placed protected legs sit in wider books (CLA-125: 72 of 134 with a recorded width were over 4¢). A wide book makes the ask overstate the leg, which is the likeliest reason an "87–92¢" protected floor hits 83–85%. The 95¢ floor and the `kappa` check both act on that.

### 8.2 Dabble 16-leg slips

Dabble pays from a fixed table, so the rule's price logic does not apply. The outcome logic can be checked: does spreading a slip across events help?

Leg level (unique legs on the 54 fully graded 16-leg slips; "predicted" is the walk-forward engine probability from CLA-111):

| Legs from the same event on the slip | Legs | Dates | Predicted | Hit | Hit − predicted (SE) |
|---|---|---|---|---|---|
| 1 | 167 | 23 | 65.9 | 70.7 | +4.7 (3.3) |
| 2–3 | 390 | 27 | 64.6 | 65.1 | +0.5 (3.7) |
| 4 or more | 207 | 14 | 59.8 | 65.7 | +5.9 (4.1) |

Slip level:

| Distinct events on the slip | Slips / dates | Mean events | Largest same-event group | Misses | Misses implied | Slips with 2 or fewer misses |
|---|---|---|---|---|---|---|
| 5 or fewer | 15 / 8 | 3.8 | 6.1 | 6.07 | 6.54 | 1 |
| 6–8 | 10 / 9 | 7.3 | 3.4 | 7.10 | 5.90 | 0 |
| 9 or more | 29 / 18 | 10.6 | 2.6 | 4.69 | 5.44 | 6 |

Residual correlation on the 962 unique graded legs: same event +0.015 (SE 0.020, 2,823 pairs); different event on the same date +0.042 (SE 0.011, 13,827 pairs).

Reading: legs from crowded events hit no worse than solo legs, and same-event legs are no more correlated than legs from different events. The positive same-date value is a date-level bias in the probabilities, not a link between games. Spread-out slips did miss less (4.69 against 6.07), but most of that is that they held safer legs to begin with (5.44 implied against 6.54) and came later in the sample. **No same-event cap is supported for Dabble accuracy.** The slip stays at exactly 16 legs; one leg per player remains sensible because same-player dependence is the only kind measured anywhere in this report.

---

## 9. Revised rule, features, prototype, shadow record, promotion tests

### 9.1 The rule as it should read (R178, shadow)

| # | Rule | Threshold | Evidence | Status |
|---|---|---|---|---|
| R1 | Build from legs asked at 85¢ or more | `ask >= 0.85` | Sub-85¢ legs hit 74.5% and ran 1.6 points under ask in test; 80–84¢ ran 2.8 under | Shadow filter |
| R2 | Do not pad with legs that cost more survival than they pay | `ask < 0.975`, or `kappa <= 1.25` when a bid exists | 98–99¢ tracked legs: survival × payout 0.986–0.987; `kappa` predicted realized cost in both halves | Shadow flag `PAD_HIGH` / `KAPPA_HIGH` |
| R3 | One leg per player per ticket, unless the ticket is a declared ladder | `k_unit == 1` | Same-player correlation 0.133 (SE 0.024); everything else near zero | Shadow flag `SAME_PLAYER` |
| R4 | No accuracy cap on legs per game; treat different-player same-game legs as independent | none | Correlation 0.002 (SE 0.005); blocks at 1.01 of product without protected legs | Informational (`k_game` recorded) |
| R5 | Claim "full multiplier" only under 25x posted; above that, read the paid share from the zone table | zones 25x / 100x / 1,000x; shares 0.995 / 0.725 / 0.671 / 0.474 | Fills, Dec 1–20, ordering held Dec 21–26 | Shadow field `expected_paid_mult` |
| R6 | After each added leg, compare quote ÷ product of same-second asks with the value before the add | flag if the log ratio rises by more than 0.02 | Reference maker priced at product × 1.002, median absolute deviation 0.06% (CLA-076); same-game charge not seen on real fills | Shadow flag `ADD_UNDERPAID`; needs quote capture by the order-authorised role |
| R7 | Record whether the best maker of the previous quote is still quoting | boolean | Absent on 4 of 7 experiment variants with a 99¢+ leg (CLA-076); no later log | Shadow field; untested |
| R8 | A protected YES floor counts toward the "90%+" set only at 95¢ or more | `ask >= 0.95` for `PROT_YES` | 100% then 95.3% above; 83.4% then 85.9% below | Shadow flag `PROT_FLOOR_SOFT` |
| S1 | Protected Picks on for every Kalshi parlay; `*PROT` on every YES player prop | hard | Standing rule | Unchanged |
| S2 | If the safer ceiling rung is at its exposure cap, switch to a different player; do not drop to a tighter rung | hard | Standing rule; CLA-101 and CLA-087: the tighter rung never survived a safer-rung miss | Unchanged |
| S3 | Dabble slips are exactly 16 legs | hard | Standing rule | Unchanged |

If R2 or R8 removes a leg and the ticket needs a replacement, the replacement is a different player or game at the same or a safer rung, never a tighter rung on the same player (S2).

### 9.2 Feature definitions

All are computable before the bet from the ticket's leg list and the book.

| Field | Definition |
|---|---|
| `game` | Second dash-separated segment of the market ticker (for example `26DEC26DETCHI`) |
| `unit` | Third segment when the ticker has four segments (the player), else `T` |
| `cls` | `PROT_YES`, `PROT_NO`, `TAIL` (series contains TOTAL, SPREAD or WINMARGIN), `ML` (other game-level series), `NO_CEIL`, `YES_PROP` |
| `k_game` | Legs on this ticket with the same `game` |
| `k_unit` | Legs on this ticket with the same `game` and `unit` (1 for team-level legs) |
| `independent` | `k_game == 1` |
| `mid` | `(bid + ask) / 2` on the selected side; null with no bid |
| `kappa` | `ln(mid) / ln(ask)`; null with no bid |
| `payout_lift` | `1 / ask − 1` |
| `posted_mult` | `1 / product(ask)` |
| `zone` | `SHORT` under 25x, `MID` 25–100x, `LONG` 100–1,000x, `XL` above |
| `expected_paid_mult` | `posted_mult ×` zone share |
| `p_survive_ask`, `p_survive_mid` | Products of asks and of mids |
| `quote_ratio_log` | `ln(best quote price / product of asks read in the same second)` |

### 9.3 Pseudocode

```
audit(ticket):
    for leg in ticket.legs:
        parse game, unit, cls
    count k_game, k_unit
    for leg:
        flags = []
        if ask < 0.85:                       flags += BELOW_BAND
        if ask >= 0.975:                     flags += PAD_HIGH
        if bid is None:                      flags += NO_BID
        else:
            if ask - bid > 0.04:             flags += WIDE_QUOTE
            if ln(mid)/ln(ask) > 1.25:       flags += KAPPA_HIGH
        if cls == YES_PROP:                  flags += YES_PROP_NOT_PROT     # hard, S1
        if cls == PROT_YES and ask < 0.95:   flags += PROT_FLOOR_SOFT
        if k_unit >= 2:                      flags += SAME_PLAYER
    posted = 1 / prod(ask)
    ticket flags:
        PROTECTED_PICKS_OFF                  # hard, S1
        LONG_ZONE_DISCOUNT if posted >= 25
        ADD_UNDERPAID if quote_ratio_log - previous quote_ratio_log > 0.02
        BEST_MAKER_ABSENT if the previous best maker did not quote
    write one combo_rule_audit.v1 record; change nothing
```

The Python version is `CLA-178_scripts/cla178_rule_audit.py` (245 lines, standard library only, with a `--selftest`). **It has never been executed.** I traced the self-test by hand; that is not a substitute for running it.

### 9.4 Shadow record `combo_rule_audit.v1`

One JSON line per audited ticket, appended to a new file under `research/` (suggested: `research/shadow/combo_rule_audit.jsonl`). The audit never blocks or edits a ticket. The values below are made up to show the layout; only the leg row is worked through (`kappa = ln(0.93) / ln(0.94) = 1.173`).

```json
{
  "schema": "combo_rule_audit.v1",
  "ticket_id": "S2026...",
  "asof_pt": "2026-12-28T16:42:10-08:00",
  "mode": "shadow",
  "n_legs": 12, "n_games": 9, "n_same_game_extra": 3, "share_independent": 0.58,
  "n_below_band": 0, "n_pad_high": 1, "n_prot_floor_soft": 2, "n_same_player": 0,
  "posted_mult": 3.41, "zone": "SHORT",
  "expected_paid_share": 0.995, "expected_paid_mult": 3.39,
  "p_survive_ask": 0.2933, "p_survive_mid": 0.2671,
  "quote_ratio_log": 0.0021,
  "flags": [],
  "legs": [
    {"market_ticker": "KXNHLTOTAL-26DEC28PITCAR-10", "side": "no", "ask": 0.94, "bid": 0.92, "mid": 0.93,
     "cls": "TAIL", "game": "26DEC28PITCAR", "unit": "T", "k_game": 1, "k_unit": 1, "independent": true,
     "kappa": 1.173, "payout_lift": 0.0638, "flags": []}
  ],
  "settled": null, "n_miss": null, "ticket_hit": null
}
```

Post-mortem join (after settlement, by `ticket_id` and `market_ticker`): fill `settled`, `n_miss`, `ticket_hit` and a per-leg `y`. The post-mortem report is then four tables that mirror sections 3, 4.3, 5 and 7.3 of this report, split by flag.

Stake fields are in dollars wherever they appear in the ticket input; the audit itself stores no stake.

### 9.5 Promotion tests

Nothing below is met today. A flag moves from shadow to an enforced gate rule only when its row passes, on data collected after 2026-12-27.

| Rule | Promote when | Kill when |
|---|---|---|
| R1 floor at 85¢ | 20 more slates show in-band admitted legs within 1.0 point of ask (date-clustered SE at most 0.7) while sub-85¢ legs stay under 80% hit. Note the Dec 26 tickets still carried 241 sub-85¢ ticket-legs across 34 tickets, so this would change current builds | In-band legs run more than 2.0 points under ask over 20 slates (then the band is not the problem) |
| R2 `PAD_HIGH` / `KAPPA_HIGH` | At least 1,500 flagged tracked legs on 20+ dates with survival × payout below 0.99 and realized cost ratio within 0.25 of `kappa` in each half | Flagged legs reach survival × payout of 1.00 or more over the same sample |
| R3 `SAME_PLAYER` | Same-player residual correlation stays above 0.08 with a date-clustered z of 3+ on 20 new dates | Correlation falls inside ±0.03 |
| R4 no per-game cap | Stays informational. To revive a cap as an accuracy rule, independent legs must out-hit same-game legs in the same band and date by 2.0+ points with z of 2.5+, on 2,900+ independent in-band legs (about 5.6 times today's 513), in both halves and outside NCAAB | — |
| R5 zone table | At least 30 new fills per zone on 8+ dates with the median paid share within 10 points of the table | Median off by more than 20 points in any zone |
| R6 `ADD_UNDERPAID` | At least 100 same-second quote snapshots on 5+ slates, collected by the order-authorised role, showing the flag marks additions that paid under 95% of the leg's odds at least 80% of the time | The flag fires on under 2% of additions (nothing to catch) |
| R7 maker presence | Same collector: maker absent on 30%+ of additions at 99¢+ against under 10% otherwise | No difference across 100 snapshots |
| R8 `PROT_FLOOR_SOFT` | At least 300 protected YES legs at 95¢+ on 10+ dates hitting 94%+, and 300 at 85–94¢ hitting under 90% | Legs at 85–94¢ hit within 1.5 points of ask over that sample |

For any flag proposed as a veto, the walk-forward Brier test of section 4.2 must also pass: the flag's offset has to beat the plain ask by 0.0005 or more with a paired, date-clustered z of 2+ on 20+ dates. None does now.

---

## 10. Caveats

- **Selection.** The settled-leg tables are legs a builder chose. Builders changed several times between October and December, so fold-to-fold differences mix market behaviour with builder behaviour.
- **Independent legs are few and unlike the rest.** 302 of the 513 independent in-band test legs are NCAAB game-level legs. A clean test needs the same leg types placed both ways, which the ledger does not hold.
- **Ask quality.** The logged ask is taken at placement. Protected series sit in wider books, and no bid is stored for most placed legs, so the placed-leg tables cannot apply the `kappa` or width checks; section 7 uses the tracked panel for that.
- **Short fills are scarce.** The same-game price test rests on 25 fills on 10 dates, and games and extra legs move together across them (correlation 0.2 between the two regressors, but both rise with ticket length).
- **The protected-floor threshold rests on five dates** (three to fit, two to test), all in one week.
- **Maker behaviour is untested forward.** Research workers may not send quote requests, so R6 and R7 need a collector run by the order-authorised role.
- **Ticket replays reuse legs.** Stripped tickets from one slate share most of their legs; the slate-clustered errors allow for that, the raw counts do not.
- **NFL, NCAAF and MLB** are thin or absent (section 0).
- **Prototype not run.** The Python file is unexecuted. Every number in this report came from the inline `jq` programs listed in `CLA-178_scripts/README.md`.
- **Reference line numbers.** `research/live_snipe/preplacement_gate.py` was 4,060 lines at 1:25 AM PT (last commit `093b45bf6`): `DEFAULT_MAX_LEGS_PER_GAME = None` at line 91, `OOS_MAX_SPREAD = 0.04` at line 107, `mandatory_prot_yes_player_props` at lines 2068 and 2424. The file was read, not edited.

## 11. Reproducibility

- Extracts and programs: `research/claude_architect/reports/CLA-178_scripts/` (`README.md` lists every program and a table of check values).
- Inputs reused from earlier briefs: `CLA-175_scripts/tl.jsonl`, `CLA-080_scripts/fills.jsonl` and `fills_raw.jsonl`, `CLA-103_scripts/panel_trk.jsonl`, `CLA-111_scripts/wf_slips.jsonl` and `wf_legs.jsonl`, `CLA-076_scripts/` (cited values only).
- Agreement with sibling briefs written the same night: CLA-175 (independent 90.4% at 90.5¢, same-game 90.6% at 90.6¢; same-game constant not reproduced), CLA-176 (full credit only under 20x; 98¢+ legs cost 2.9% of survival for 1.5% of multiple) and CLA-177 (fixed haircut does not replicate). This report adds the ticket-level replay of the rule, the pair-correlation split by sport, the same-game block table, the protected-floor fit-then-test, the Dabble check and the revised rule with its audit record.
