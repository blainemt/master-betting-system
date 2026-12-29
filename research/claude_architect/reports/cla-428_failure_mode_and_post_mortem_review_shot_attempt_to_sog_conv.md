# CLA-428 — Failure-mode and post-mortem review: shot-attempt-to-SOG conversion, blocked and missed shots (catalog item NHL-01)

Claude Architect Worker 8, 2026-12-27 (Pacific). Research only: $0 at risk. No production file was edited, no order or
RFQ was sent, and no database was opened. Scope is NHL (one of the six core sports): placed Kalshi NHL player and game
legs, the Kalshi NHL points universe, and graded Dabble shots-on-goal (SOG) legs. Outcomes are used through games of
2026-12-26 only; nothing from 2026-12-27 onward was opened.

Tags: **[M]** measured here (program in appendix A or `CLA-428_scripts/README.md`); **[C: id]** carried from an earlier
brief, not re-run; **[J]** my judgement.

This is the fourth brief on NHL-01. CLA-149 validated it (gain is volume, not conversion). CLA-239 prototyped a shadow
feed and saw it fade on Dec 26. CLA-334 wrote leg rules: no venue lists 1+ SOG, and floor misses are blocked or missed
shots. This brief asks a post-mortem question. When our NHL legs and tickets lost, did shot-attempt conversion, blocks
or misses cause it, and would any pre-bet rule built on them have saved a ticket? It also checks the other side: did we
pass winners the mechanism would have picked?

---

## 1. Executive summary

1. **No NHL leg we place settles on shots on goal, so attempt-to-SOG conversion acts only indirectly.** The Kalshi
   combo ledger has seven NHL series: points, goals, assists, game, spread, total and team total. None is a shots
   series [M]. There is no Protected NHL series and no venue that lists 1+ SOG [C: CLA-334]. The mechanism reaches our
   tickets in two places:
   - through **goal and points NO legs**, where the player or team has to put shots on net to beat us;
   - through **Dabble SOG legs**, which settle directly on shots.
2. **Placed NHL legs did not lose because of shot volume or conversion. Tickets lost because of how they were built.**
   - 118 placed tickets (Dec 1–22) carried NHL legs. **All 118 lost**, but at their asks they were expected to win only
     1.41 times. Median size was 34 legs; NHL legs made up 40% of the legs [M].
   - NHL ticket-legs missed at or below their price: goal NO 53 misses against 64.0 expected, points 135 against 141.8,
     totals 8 against 10.5. Spreads were the exception at 16 against 10.1 [M].
   - **10 of 118 tickets lost only on NHL legs, and 3 lost on a single NHL leg** (all three points NO). **No goal NO miss
     was ever the only miss on a ticket** [M].
3. **Goal NO legs are a placed strength. A shot-based twin would have made them worse.**
   - On 172 unique rung-1 goal NO legs, hit rate was 90.7% against an 88.7% ask (+2.0 ± 1.2 pp, 6 date clusters; Brier
     against the ask 0.0844) [M].
   - Forwards: +4.4 pp (binomial SE about 3.1). Defencemen: −1.2 ± 2.9 [M].
   - A twin that prices P(no goal) from expected SOG times goals-per-SOG scored Brier 0.0874 against 0.0803 for the ask
     on the same 169 joined legs. Its disagreement with the ask pointed the wrong way: where the twin said "riskier than
     the ask", legs hit 92.9% against an 88.9% ask [M].
   - The 15 misses had 2.6 SOG on 4.5 attempts, against 1.4 on 3.0 for winners. But their pre-game expected SOG was
     only 1.67 against 1.49, and the market had already priced them lower (86.3c against 88.9c) [M].
   - Of the 15 misses, 7 were attempt surges (at least 1.33 times expected attempts). The other 8 were ordinary-volume
     finishes, in games where the team shot 15.7% [M].
4. **Points NO misses were team scoring bursts, not shot-volume misses.**
   - On 66 unique missed points NO legs the player's team scored 5.20 goals, against 2.99 on 323 winners. Team SOG was
     only 29.5 against 27.8. The difference is the team's shooting percentage: 17.6% against 10.7% [M].
   - Pre-game expected SOG was the same for misses and winners (2.00 and 2.05) [M].
   - The classifier labels 29 of the 66 misses `TEAM_BURST` and 21 `SHOT_SURGE` [M].
   - Two-sided check on 1,510 universe NO legs at mid ≥ 0.80 with tight quotes:
     - hit 89.7% against an 87.9% mid;
     - placed +3.2 ± 2.2 pp, passed +1.5 ± 0.9;
     - none of five shot features (expected SOG, conversion ratio, attempts, opponent block index, blocked share)
       separated test-period terciles by 2 SE, and none repeated on Dec 26 [M].
5. **Totals and spreads: the misses came from goal conversion, not from shots.**
   - The 3 missed Total NO legs (Over 8 NO) came in games with 8 goals on 57 SOG (14.0% shooting), against 11.0% in
     winners, on fewer shots.
   - Both missed Total YES legs came in 1-goal games on 57 SOG.
   - Spread NO misses had the same SOG and blocks as winners [M].
6. **Dabble SOG legs are where the mechanism decides outcomes, and they show two clean failure modes** (148 graded legs,
   Oct 28–Dec 17; hit 60.1% against a 65.6% production claim) [M]:
   - **"Less" misses (47):** 21 attempt surges, plus 26 normal-volume games with at least 50% of attempts on target.
     On Less 2.5 misses the player took 6.19 attempts against 4.50 expected, and 60% reached the net.
   - **"More" misses (12):** 8 were block-and-miss collapses (under 35% on target with normal volume) and 4 were volume
     shortfalls. On More 1.5 misses the player averaged 1.5 blocked and 1.0 missed of 3.3 attempts, so 25% reached the
     net, against 53% on More 1.5 winners.
7. **Two Dabble shadow leads go to forward test; neither is promotable** [M]:
   - **L1 `DAB_LESS_HICONV`:** Less legs on shooters with conversion ratio `cr` > 1.030 (the cut CLA-239 fixed before
     this brief saw these legs) hit 19 of 38 (50.0%; production claimed 67.8%). Other Less legs hit 50 of 78 (64.1%).
     The sign holds in both date halves (56.5 vs 61.1, then 40.0 vs 66.7); z ≈ 1.45.
   - **L2 `DAB_MORE_HIBLK`:** More legs on shooters with as-of blocked share `bh` ≥ 0.25 hit 7 of 15 (46.7%), against
     13 of 17 (76.5%) below that. Same sign in both halves; z ≈ 1.8. The 0.25 cut was chosen on this data.

   About 27 looks were taken in this brief, so z of 1.5–1.8 is what chance alone would produce.
8. **No veto built on the mechanism would have rescued a Kalshi ticket.** I replayed four candidate rules on the placed
   ticket-legs:
   - goal NO with expected SOG ≥ 1.75;
   - defenceman goal NO;
   - goal NO with high conversion;
   - points NO with low conversion.

   Summed over the four rules (they overlap), they would have removed **758 winning ticket-legs to drop 113 misses**.
   The three goal NO rules rescue **0** tickets; the points NO rule rescues 2 and sits at price (48 misses against 46.2
   expected) [M]. The excess misses on defenceman goal NO legs (27 ticket-legs against 19.3
   expected) came from reuse: six missed legs were placed 27 times. As unique legs they missed 6 of 60 against 5.3
   expected.
9. **Five post-mortem and audit defects** [M]:
   - **Settlement mismatch.** Kalshi settled Cole Reinhardt 1+ goal (Dec 21) at value 0, so our NO leg was graded a
     hit. Both the play-by-play and the ledger's own `actual` field show one goal. Nothing flags the disagreement.
   - **Root cause hidden as "variance".** The pipeline files 63 of 107 goal NO misses and 66 of 93 Dabble SOG misses as
     `variance`, which hides the decomposition in points 3–6.
   - **No two-sided reference for goal legs.** The forward tracker has no `KXNHLGOAL` rows (12,292 `KXNHLPTS` rows),
     and the counterfactual file records passed winners only for points. A third of placed NHL ticket-legs (612 of
     1,829) are goal legs.
   - **Legs placed without a model probability.** All 31 rung-1 assists NO ticket-legs, and three Macklin Celebrini
     3+ assists NO ticket-legs at 95–96c (all missed), have null `model_p`.
   - **Shot fields missing from the post-mortem ledger.** `legs_all.jsonl` carries no shot fields; this brief had to
     join them from play-by-play.

**Verdict.** NHL-01 stays at zero weight on Kalshi legs, consistent with CLA-149, CLA-239 and CLA-334. The mechanism
does not explain our NHL ticket losses: 0 of 118 tickets would have been saved. The changes worth making are in the
post-mortem and in construction:
- add a shot-decomposition classifier (section 9) to the post-mortem;
- add a settlement-source check for goal legs;
- cap how often one goal or points NO leg is reused across tickets;
- forward-test L1 and L2 in shadow on Dabble SOG legs.

Nothing here is promoted (section 11).

---

## 2. Data, panels and timing guards

### 2.1 Sources [M]

| Source | Use | Rows / span |
|---|---|---|
| `research/loss_autopsy/legs_all.jsonl` | placed ticket-legs with ask, result, ticket miss count | 1,829 NHL ticket-legs, 118 tickets, Dec 1–22 |
| `research/loss_autopsy/counterfactuals_all.jsonl` | pipeline missed-leg / passed-winner records and root causes | 107 Kalshi goal NO misses, 93 Dabble SOG misses, 1,023 NHL points passed winners |
| `CLA-239_scripts/stage_a_games.jsonl` [C: CLA-239] | per-skater play-by-play shot events: SOG (incl. goals), missed, opponent-blocked, teammate-blocked, goals; shootouts excluded | 600 games, Sep 29–Dec 22 |
| `CLA-239_scripts/stage_b_asof.jsonl` [C: CLA-239] | as-of features from games strictly before the row's date (section 2.3) | 22,319 skater-games incl. Dec 26 targets |
| `CLA-340_scripts/legs340.jsonl` [C: CLA-340] | every graded real `KXNHLPTS` leg with bid, ask, production `cp`, result | 2,427 legs, 15 dates (Dec 3–21, Dec 26) |
| `CLA-239_scripts/dabble_sog_replay.jsonl` [C: CLA-239] | graded Dabble SOG legs with production and twin probabilities | 148 legs, 15 dates, Oct 28–Dec 17 |
| `data/real_kalshi_combos.jsonl` | Kalshi NHL series inventory | grep counts only; no Dec 26 goal legs exist |

### 2.2 Panels

- **Placed panel (P):** 1,829 NHL ticket-legs. 1,633 player legs joined on `event_id | player_id` to both the shot
  events and the as-of features. Play-by-play goals agree with the graded `result` on every joined goal NO row except
  one leg (two ticket-legs; section 8.1).
- **Points universe (U):** the 2,427 legs of `legs340.jsonl`. 349 are matched to a placed leg by ticker and side; the
  other 2,078 are passed legs. 2,135 have realized shots (Dec 26 has box scores but no play-by-play on disk). This is
  the only two-sided NHL panel with prices.
- **Dabble panel (D):** 148 SOG legs, all joined on local game date plus full name. Box SOG equals play-by-play SOG on
  all 148.
- **Population panel (Q):** 14,072 skater-games with at least 10 prior games. Each carries an as-of shrunk goals per
  game, the shot features and the realized goal flag. It answers whether shot features carry goal information at all,
  with no price attached.

### 2.3 Timing guards and definitions

- Feature definitions are CLA-239's [C: CLA-239 §4.3]. With season sums `n` games, `S` SOG, `M` missed, `B` blocked
  (both kinds), `A = S + M + B`, and prior-season terms:
  - `ah` (attempts per game): `(8·a0 + A)/(8 + n)`.
  - `bh` (blocked share): `(400·b0 + B)/(400 + A)`.
  - `mh` (missed share): `(800·m0 + M)/(800 + A)`.
  - `rb` (opponent block index): opponent's blocks per attempt faced over the league rate, shrunk with 600 attempts.
  - `ld` (expected SOG): `ah·(1 − bh·rb − mh)`.
  - `cr` (conversion ratio): the player's shrunk on-target share over the position prior.

  Every sum runs over games dated strictly before the leg's date.
- Realized classes use the game's own events. They are post-mortem labels and never enter a pre-bet test.
- Tercile cut-offs for the universe test come from Dec 3–10 only. Test is Dec 11–21, and Dec 26 is a forward day. The
  goals-per-SOG constants for the goal twin come from games before Dec 8, the first placed goal date. The population
  test trains on games before Dec 1 and tests on Dec 1–22.
- The universe quote is the last logged quote before the game (CLA-340's extract), so it is a price reference, not a
  bet-time quote.
- Dec 27 and later: no results opened.

---

## 3. What actually lost: ticket attribution

### 3.1 NHL-bearing tickets [M]

| Measure | Value |
|---|---:|
| Tickets with at least one NHL leg (Dec 1–22) | 118 |
| Tickets won | **0** |
| Ask-implied expected clean tickets (116 fully priced) | 1.41 |
| Legs per ticket, median / mean | 34 / 38.8 |
| NHL share of legs on those tickets | 40.0% |
| Missed legs, all sports, actual / ask-implied | 705 / 596.4 |
| Tickets with at least one NHL miss | 101 |
| Tickets whose only misses were NHL legs | 10 |
| Tickets whose only misses were goal NO legs | **0** |
| Tickets with exactly one miss, and that miss an NHL leg | 3 (all points NO; one was an attempt surge) |
| Sum of `ticket_pnl` | −$163.84 |

Misses per ticket, all sports: 1 (5 tickets), 2 (15), 3 (9), 4 (13), 5 (8), 6 (15), 7 (23), 8 (5), 9 (7), 10 (8),
11 (4), 12 (3), 14 (3).

The ceiling for any NHL-leg rule is **3 tickets of 118 (2.5%)**, and only if the rule removed exactly the right points NO
leg and nothing else. No shot rule does that (section 7).

### 3.2 NHL ticket-legs against their asks [M]

| Series | Ticket-legs | Misses | Ask-implied misses |
|---|---:|---:|---:|
| `KXNHLGOAL` | 612 | 53 | 64.0 |
| `KXNHLPTS` | 777 | 135 | 141.8 |
| `KXNHLTOTAL` | 88 | 8 | 10.5 |
| `KXNHLSPREAD` | 67 | 16 | 10.1 |
| `KXNHLGAME` | 14 | 3 | 3.1 |
| `KXNHLAST` | 226 | 40 | not comparable: asks partly null (section 8.4) |

The NHL block missed fewer legs than its prices implied, except on spreads. The excess misses on these tickets came
from the other 60% of legs and from ticket length, not from NHL players beating their shot expectations.

### 3.3 Leg reuse [M]

189 unique goal NO legs were placed 612 times, 3.2 copies each. The 16 unique goal NO misses became 53 missed
ticket-legs, 3.3 copies each. One goal therefore costs about three tickets. On Dec 11, six goal NO misses (four by
defencemen: Trouba, Faulk, Fox, Gavrikov) carried 31 ticket-legs. That date was still on price: 6 misses against 6.4
expected over 60 unique legs.

---

## 4. Goal NO legs: the leg type most exposed to shot volume

### 4.1 Calibration of placed legs [M]

| Slice (unique legs) | n | Hit | Mean ask | Note |
|---|---:|---:|---:|---|
| Rung 1 (1+ goals NO) | 172 | 90.7% | 88.7% | Brier vs ask 0.0844; +2.0 ± 1.2 pp (6 date clusters) |
| Rung 2 (2+ goals NO) | 17 | 100% | 93.4% | |
| Ask < 80c | 14 | 78.6% | 74.8% | |
| 80–85c | 10 | 90.0% | 82.7% | |
| 85–90c | 63 | 92.1% | 87.1% | |
| 90c+ | 102 | 93.1% | 93.0% | on price |
| Forwards, rung 1 | 109 | — | — | +4.4 pp (cluster SE 1.3; binomial SE about 3.1) |
| Defencemen, rung 1 | 60 | 90.0% | 91.2% | −1.2 ± 2.9 pp |

The six-cluster SE is smaller than the binomial SE, so I read the forward-skater result at the binomial z ≈ 1.4: a
mild selection edge, not a rule.

By date, misses against ask-implied misses: Dec 8, 2 vs 1.1; Dec 11, 6 vs 6.4; Dec 16, 1 vs 2.6; Dec 17, 3 vs 3.7;
Dec 21, 3 vs 4.4; Dec 22, 1 vs 1.3.

### 4.2 How the misses happened [M]

169 unique rung-1 legs joined to play-by-play; 15 missed.

| | Winners (154) | Misses (15) |
|---|---:|---:|
| Realized attempts | 3.00 | 4.47 |
| As-of expected attempts `ah` | 3.14 | 3.52 |
| Attempt ratio | 0.93 | 1.24 |
| Attempt surges (ratio ≥ 1.33) | 39 (25%) | 7 (47%) |
| Realized SOG | 1.40 | 2.60 |
| As-of expected SOG `ld` | 1.49 | 1.67 |
| Zero-SOG games | 44 | 0 (a goal is a shot on goal) |
| Blocked / missed attempts | 0.82 / 0.78 | 1.00 / 0.87 |
| As-of conversion `cr` | 1.007 | 1.019 |
| Mean ask | 88.9c | 86.3c |
| Ice time (min) | 16.8 | 18.0 |

Goals per SOG across the placed sample: 6.3%. Team goals in the miss games averaged 3.9.

The 15 misses, as labelled by the classifier (section 9):
- **7 `SHOT_SURGE`:** for example Vince Dunn (5 attempts against 4.2 expected, 4 SOG); Will Smith (6 against 5.0, 4 SOG);
  and the one sub-80c leg, a 74c NO on a 7.4-attempt shooter who took 12 attempts and 8 SOG.
- **8 `FINISH`:** ordinary volume and a goal. For example Ondrej Palat and J.T. Compher (1 SOG each), and Adam Fox
  (1 SOG on 3 attempts against 4.1 expected). Their teams shot 15.7%.

**Reading [J].** A goal NO leg loses when a shot goes in. The shot side of the chain was elevated in the misses, but the
pre-game difference (1.67 against 1.49 expected SOG) is small and the ask had already moved 2.6c to reflect it. The
finishing side (6–13% per SOG) is close to a coin flip on each shot. Nothing in the attempt-to-SOG conversion picks
which shot goes in.

### 4.3 Would a shot-based price have done better? No [M]

Twin: `P(no goal) = exp(−ld · k_pos)`, with `k_F` = 0.133 and `k_D` = 0.066 goals per SOG from games before Dec 8.

| Price on 169 legs | Brier |
|---|---:|
| Kalshi ask | **0.0803** |
| Shot twin | 0.0874 |
| 50/50 blend | 0.0828 |

Mean twin 0.850, mean ask 0.887, hit 0.911.

| Tercile of (twin − ask) | Gap | Hit | Ask | `ld` |
|---|---:|---:|---:|---:|
| Twin far below ask | −9.8 pp | 92.9% | 88.9% | 1.80 |
| Middle | −3.1 pp | 94.6% | 89.8% | 1.38 |
| Twin above ask | +1.5 pp | 86.0% | 87.4% | 1.35 |

| Tercile of `ld` | Hit | Ask | | Tercile of `cr` | Hit | Ask |
|---|---:|---:|---|---|---:|---:|
| low (1.04) | 89.3% | 91.3% | | low (0.94) | 91.1% | 89.1% |
| mid (1.41) | 94.6% | 89.8% | | mid (1.01) | 94.6% | 88.7% |
| high (2.07) | 89.5% | 85.1% | | high (1.07) | 87.7% | 88.3% |

The twin's disagreement runs backwards. Where it calls a leg riskier than the ask, the leg hits more often, because the
market already marks down high-volume shooters (85.1c on the top `ld` tercile) and they still hit above that price.

### 4.4 Price-free population check [M]

Panel Q, test Dec 1–22, restricted to skater-games whose baseline P(no goal) is 0.80–0.95 (3,239 rows). The baseline is
the as-of goals per game, shrunk and calibrated on training games.

| Predictor of "scores 1+" | Brier |
|---|---:|
| As-of goals per game (baseline) | 0.1055 |
| Shot twin `ld · k_pos` | **0.1028** |
| Mean of the two | 0.1036 |

| Tercile (training cuts) | Realized | Baseline | Twin |
|---|---:|---:|---:|
| `cr` low (< 0.979) | 10.5% | 11.2% | 11.4% |
| `cr` mid | 11.8% | 12.0% | 12.4% |
| `cr` high (≥ 1.025) | 14.1% | 12.5% | 13.1% |
| `ld/gpg` low | 11.9% | 15.7% | 11.6% |
| `ld/gpg` high | 12.8% | 8.6% | 12.2% |

Shot volume predicts goals better than past goals, which is expected because goals regress to shots. Conversion adds
about ±1 pp at the edges, under 1 SE. Section 4.3 shows the Kalshi ask already contains the volume information. So the
population result is real but not tradeable on our goal NO legs.

---

## 5. Points and assists NO legs

### 5.1 Miss decomposition, placed unique legs [M]

| | Points NO winners (323) | Points NO misses (66) | Assists NO winners (86) | Assists NO misses (13) |
|---|---:|---:|---:|---:|
| Player scored a goal | 19.5% | **60.6%** | 34.9% | 30.8% |
| Realized SOG / as-of `ld` | 1.99 / 2.05 | 2.42 / 2.00 | 2.17 / 2.01 | 2.38 / 2.46 |
| Attempts / as-of `ah` | 4.04 / 4.14 | 4.36 / 3.98 | 4.37 / 4.13 | 5.31 / 5.09 |
| Attempt surges | 73 (23%) | 21 (32%) | 24 | 5 |
| Team goals | 2.99 | **5.20** | 3.12 | 3.85 |
| Team SOG | 27.8 | 29.5 | 28.9 | 28.8 |

Points NO misses come from team scoring bursts: the team shoots 17.6% instead of 10.7% on about two extra shots. The
player's own pre-game shot profile is identical between misses and winners. The classifier labels the 66 misses
`TEAM_BURST` 29 (team shooting 24.3%), `SHOT_SURGE` 21 and other 16.

The 9 rung-1 points YES misses (24 legs at 58c) include 3 `BLOCK_MISS_COLLAPSE`, 1 `VOLUME_SHORTFALL` and 5 other.
These are the only placed legs where blocked or missed shots were the visible cause. They are 58c legs, not star floors.

### 5.2 Two-sided universe test [M]

NO legs, mid ≥ 0.80, width < 5c: 1,510 legs.

| Slice | n | Hit | Mid | Gap (binomial SE) | Brier vs mid |
|---|---:|---:|---:|---:|---:|
| All | 1,510 | 89.7% | 87.9% | +1.8 ± 0.8 | 0.0931 |
| Placed | 246 | 89.4% | 86.2% | +3.2 ± 2.2 | 0.0974 |
| Passed | 1,264 | 89.7% | 88.2% | +1.5 ± 0.9 | 0.0922 |

The passed pool carried no missed value: passed legs beat the mid by less than placed legs did. The pipeline lists 1,023
NHL points "passed winners", but passed losers are not recorded, so that list is one-sided.

Walk-forward terciles (cuts from Dec 3–10). Each cell is gap to mid ± SE in pp:

| Feature | Cuts | Test Dec 11–21 (n ≈ 505): low / mid / high | Forward Dec 26 (n ≈ 170): low / mid / high |
|---|---|---|---|
| `ld` expected SOG | 1.65, 2.09 | +3.6 ± 2.4 / +5.1 ± 2.7 / +1.5 ± 2.5 | +4.7 ± 3.9 / −2.7 ± 4.7 / +6.7 ± 3.9 |
| `cr` conversion | 0.986, 1.038 | +1.7 ± 2.7 / +0.9 ± 2.4 / +7.1 ± 2.5 | +3.4 ± 4.5 / +2.5 ± 4.0 / +4.3 ± 4.0 |
| `ah` attempts | 3.37, 4.22 | +2.0 ± 2.4 / +4.7 ± 2.7 / +3.3 ± 2.5 | +3.4 ± 4.0 / +2.2 ± 4.6 / +4.2 ± 3.9 |
| `rb` opp. block index | 0.978, 1.017 | +1.2 ± 2.5 / +5.4 ± 3.0 / +3.7 ± 2.2 | +3.0 ± 3.9 / +7.8 ± 4.9 / +1.3 ± 3.8 |
| `bh` blocked share | 0.213, 0.248 | +5.1 ± 2.5 / +1.3 ± 2.6 / +3.3 ± 2.4 | +4.4 ± 4.2 / +3.7 ± 4.4 / +2.2 ± 3.9 |

The largest test contrast is high against low `cr` (+5.4 ± 3.7 pp, z 1.5). It shrinks to +0.9 ± 6.0 on Dec 26 and
points the "wrong" way: high converters' NO legs hit more. Every cell is positive because the whole NO class beat the mid
in this window and 80c band. CLA-340 found the mid calibrated at 85c+ (hit 89.2% against a mid of 88.9%) [C: CLA-340],
so I read this as a band or window offset, not a shot effect. **Null.**

---

## 6. Totals, spreads and tail boosters [M]

Unique placed legs joined to game shot totals:

| Leg | Result | n | Goals | SOG | Attempts | Blocks | Shooting % |
|---|---|---:|---:|---:|---:|---:|---:|
| Total NO (lines 8–14) | hit | 28 | 6.5 | 59.0 | 114.6 | 26.7 | 11.0% |
| Total NO | miss | 3 (all Over 8 NO) | 8.0 | 57.0 | 119.3 | 33.0 | **14.0%** |
| Total YES (lines 4–6) | hit | 12 | 7.2 | 59.1 | 115.8 | 27.3 | 12.1% |
| Total YES | miss | 2 | 1.0 | 57.0 | 115.0 | 27.0 | **1.8%** |
| Spread NO | hit | 26 | 6.3 | 56.3 | 112.7 | 27.2 | 11.2% |
| Spread NO | miss | 8 | 6.1 | 54.6 | 110.8 | 24.8 | 11.2% |

Tail-total misses came from goal conversion (shooting and goaltending), not from shot volume or blocking. The missed
Over 8 NO games had fewer SOG than the winners. The block count (33 against 27) rests on 3 games. CLA-334 found team
"scores 2+" at 88.0% against low-block opponents and 76.4% against high-block ones, but unpriced [C: CLA-334]. Placed
`KXNHLTEAMTOTAL` legs start Dec 26, so that test needs forward data. **No change to the booster rules** (goalie, xG and
referee filters stay as they are).

---

## 7. Counterfactual rules: missed legs removed against winners removed [M]

Each rule is applied to every placed NHL ticket-leg. "Rescued" counts tickets whose every missed leg the rule flags.

| Rule (pre-bet features only) | Ticket-legs flagged | Misses removed | Ask-implied misses | Winners removed | Tickets touched | Tickets rescued |
|---|---:|---:|---:|---:|---:|---:|
| R1 goal NO with `ld` ≥ 1.75 | 155 | 11 | 18.9 | 144 | 49 | 0 |
| R2 goal NO on a defenceman | 217 | 27 | 19.3 | 190 | 39 | 0 |
| R3 points/assists NO with `cr` < 0.986 | 309 | 48 | 46.2 | 261 | 91 | 2 |
| R4 goal NO with `cr` > 1.030 | 190 | 27 | 20.4 | 163 | 47 | 0 |

- R1 removes fewer misses than its prices implied, so it would have cut winners.
- R2's and R4's apparent excess is reuse: 6 unique defenceman misses, 5.3 expected (section 3.3).
- R3 is at price.

Every rule touches 39–91 tickets and removes 7–13 winning ticket-legs per miss. Each removal also cuts the posted
multiplier of a ticket that was going to lose anyway. **No shot rule passes the two-sided count.**

What would have raised ticket hit rate is construction. Tickets of 34+ legs at 80–95c are expected to come clean about
once in 80. The NHL block was on price. The levers are ticket length (carried from CLA-420 and CLA-410) and per-leg
reuse caps (section 10.3).

---

## 8. Dabble SOG legs: where the mechanism decides the leg

### 8.1 Calibration [M]

| Slice | n | Hit | Production claim | Brier production | Brier twin | Brier blend |
|---|---:|---:|---:|---:|---:|---:|
| All | 148 | 60.1% | 65.6% | 0.2574 | **0.2427** | 0.2477 |
| Before Dec 4 | 73 | 58.9% | 70.3% | 0.2798 | 0.2425 | 0.2575 |
| Dec 4 onward | 75 | 61.3% | 61.0% | **0.2357** | 0.2429 | 0.2381 |

Production over-claimed early and is calibrated from Dec 4 on. The twin's overall Brier advantage comes entirely from the
early half. Late, production is better, so the CLA-239 blend gives no support for a production switch.

### 8.2 Failure modes [M]

| Side, line, result | n | Attempts / expected | SOG / expected | On-target share | Blocked | Missed | Surges | Shortfalls |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Less 2.5, miss | 37 | 6.19 / 4.50 | 3.73 / 2.19 | 60.3% | 1.38 | 1.08 | 19 | 0 |
| Less 2.5, hit | 43 | 2.81 / 4.39 | 1.19 / 2.18 | 42.1% | 0.67 | 0.95 | 2 | 25 |
| Less 1.5, miss | 8 | 3.75 / 2.87 | 2.75 / 1.44 | 73.3% | 0.50 | 0.50 | 2 | 1 |
| Less 1.5, hit | 17 | 2.24 / 3.08 | 0.53 / 1.44 | 23.7% | 0.71 | 1.00 | 2 | 8 |
| More 1.5, miss | 12 | 3.33 / 4.02 | 0.83 / 1.91 | **25.0%** | **1.50** | 1.00 | 2 | 4 |
| More 1.5, hit | 16 | 5.69 / 4.21 | 3.00 / 2.03 | 52.7% | 1.44 | 1.25 | 9 | 0 |
| Less 3.5 / More 2.5 | 15 | — | — | — | — | — | — | — |

Classifier labels on the 59 misses: Less `SHOT_SURGE` 21, Less `HIGH_ON_TARGET` 26, More `BLOCK_MISS_COLLAPSE` 8, More
`VOLUME_SHORTFALL` 4.

**Reading [J].** Blocks and misses decide Dabble SOG legs in both directions:
- A Less leg wins when the player's attempts are blocked or missed (Less 1.5 winners: 23.7% on target) or when he
  shoots less. It loses when he shoots more or puts more on net.
- A More leg loses on a block-and-miss collapse.

This is the only place in our book where catalog item NHL-01 is the settlement mechanism.

### 8.3 Pre-game leads [M]

| Lead | Slice | Hit | Production claim | Comparison |
|---|---|---:|---:|---|
| **L1** Less, `cr` > 1.030 | 38 | 50.0% | 67.8% | `cr` ≤ 1.030: 64.1% (78) |
| | before Dec 4 / from Dec 4 | 56.5% (23) / 40.0% (15) | 73.8 / 58.5 | 61.1% (36) / 66.7% (42) |
| **L2** More, `bh` ≥ 0.25 | 15 (10 D, 5 F) | 46.7% | 58.3 (D) / 56.5 (F) | `bh` < 0.25: 76.5% (17, all F) |
| | before / from Dec 4 | 50.0% (6) / 44.4% (9) | | 62.5% (8) / 88.9% (9) |
| Less by `ld`/line | < 0.8 / 0.8–0.9 / ≥ 0.9 | 56.5% / 59.5% / 60.7% | 72.7 / 69.7 / 63.8 | no gradient |
| Less, defencemen | 21 | 52.4% | 66.0% | forwards 61.1% (95) |

- **L1** uses the cut CLA-239 fixed before this brief saw these legs, and its sign holds in both halves. It is
  mechanistic: high converters put more of their attempts on net, which is exactly how Less legs lose. z ≈ 1.45.
- **L2** uses a cut I chose here (about the forward/defence boundary of blocked share), so it is in-sample. z ≈ 1.8.
  It largely restates "do not take More on defencemen".

Both are shadow forward tests only.

### 8.4 Slip-level impact [M]

The pipeline's Dabble missed-leg records cover 108 slips with misses (Oct 21–Dec 26):
- 31 of those slips had an SOG miss, 93 SOG misses in all.
- One slip missed only on SOG legs.
- Seven missed on SOG legs plus at most one other leg.
- A slip with an SOG miss typically missed 6–7 legs.

Replacing an L1-flagged Less leg (50%) with an unflagged one (64%) multiplies a 16-leg slip's all-hit probability by
about 1.28 per swap [J]. That cannot move a slip that misses six legs. Dabble SOG legs stay the weakest prop class
measured, at Brier 0.24–0.26, near a coin's 0.25. **The best Dabble fix is to use fewer of them,** not to filter them.
In the same 16-leg count, prefer leg classes that hit about 95% at mid ≥ 0.965 [C: CLA-393].

---

## 9. Post-mortem classifier and shadow output (implementable)

### 9.1 Classes

Computed after settlement from play-by-play. `att` = SOG + missed + opponent-blocked + teammate-blocked; `att_exp` =
as-of `ah`; `on_target` = SOG / `att`; `team_sh` = team goals / team SOG.

| Class | Applies to | Rule (evaluated in order) |
|---|---|---|
| `SHOT_SURGE` | NO legs; Dabble Less | `att / att_exp ≥ 1.33` |
| `TEAM_BURST` | points and assists NO | team goals ≥ 5 |
| `FINISH` | goal NO | otherwise (goal on ordinary volume) |
| `HIGH_ON_TARGET` | Dabble Less | `on_target ≥ 0.50` |
| `VOLUME_SHORTFALL` | YES / More | `att / att_exp ≤ 0.67` |
| `BLOCK_MISS_COLLAPSE` | YES / More | `on_target < 0.35` |
| `OTHER_*` | any | remainder |
| `SETTLEMENT_MISMATCH` | goal, points, assists | venue settlement value ≠ play-by-play count (checked first; overrides) |

Measured on the placed misses (103 unique, 229 ticket-legs):

| Series | Class | Unique | Ticket-legs | Team shooting % |
|---|---|---:|---:|---:|
| Goal NO | `SHOT_SURGE` | 7 | 28 | 14.3% |
| Goal NO | `FINISH` | 8 | 24 | 15.7% |
| Points NO | `TEAM_BURST` | 29 | 52 | 24.3% |
| Points NO | `SHOT_SURGE` | 21 | 46 | 14.3% |
| Points NO | other | 16 | 28 | 13.9% |
| Points YES | `BLOCK_MISS_COLLAPSE` / `VOLUME_SHORTFALL` / other | 3 / 1 / 5 | 9 | 12.1 / 10.7 / 10.7% |
| Assists NO | `SHOT_SURGE` / `TEAM_BURST` / other | 5 / 1 / 7 | 42 | — |

Outputs: `CLA-428_scripts/pm_nhl_misses.jsonl` (229 rows) and `pm_dabble_sog_misses.jsonl` (59 rows).

### 9.2 Shadow schema `cla428.nhl01_pm.v1` (one row per settled ticket-leg)

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla428.nhl01_pm.v1` |
| `d`, `ticker`, `side`, `series`, `rung`, `player`, `pos`, `venue` | | leg identity (`venue` ∈ `kalshi`, `dabble`) |
| `ask`, `p_prod` | number | bet-time price; production probability |
| `att`, `att_exp`, `att_ratio` | number | realized attempts; as-of `ah`; ratio |
| `sog`, `sog_exp` | number | realized SOG incl. goals; as-of `ld` |
| `on_target`, `blocked`, `missed` | number | realized SOG/`att`; opponent+teammate blocks; missed |
| `goals`, `team_goals`, `team_sog`, `team_sh` | number | realized |
| `cr`, `bh`, `rb` | number | as-of conversion ratio, blocked share, opponent block index |
| `settle_value`, `pbp_value`, `settle_mismatch` | number, number, bool | venue settlement against play-by-play |
| `pm_class` | enum | section 9.1 |
| `shadow_flags` | array | `DAB_LESS_HICONV`, `DAB_MORE_HIBLK` (pre-bet, section 9.3) |
| `copies` | int | ticket-legs sharing this leg-side (reuse audit) |

### 9.3 Pre-bet shadow flags (log only; zero weight)

```
DAB_LESS_HICONV: venue == dabble and market == SOG and side == less and cr > 1.030        (cr as of the slate date)
DAB_MORE_HIBLK:  venue == dabble and market == SOG and side == more and bh >= 0.25
```

### 9.4 Prototype (Python, **not executed**: `python3` is refused in this runner; the jq stage in appendix A ran)

```python
def classify(leg, ev, asof, team, settle=None):
    """leg: dict(series, side, venue); ev: realized shot events; asof: CLA-239 features; team: realized team totals."""
    att = ev["sog"] + ev["missed"] + ev["blocked_opp"] + ev["blocked_tm"]
    ratio = att / asof["ah"] if asof["ah"] else None
    on_t = ev["sog"] / att if att else None
    if settle is not None and settle != ev["count_for_series"]:
        return "SETTLEMENT_MISMATCH"
    no_like = leg["side"] in ("no", "less")
    if no_like:
        if ratio is not None and ratio >= 1.33:
            return "SHOT_SURGE"
        if leg["series"] in ("KXNHLPTS", "KXNHLAST") and team["goals"] >= 5:
            return "TEAM_BURST"
        if leg["series"] == "KXNHLGOAL":
            return "FINISH"
        if leg["venue"] == "dabble" and on_t is not None and on_t >= 0.50:
            return "HIGH_ON_TARGET"
        return "OTHER_NO"
    if ratio is not None and ratio <= 0.67:
        return "VOLUME_SHORTFALL"
    if on_t is not None and on_t < 0.35:
        return "BLOCK_MISS_COLLAPSE"
    return "OTHER_YES"

def shadow_flags(leg, asof):
    f = []
    if leg["venue"] == "dabble" and leg["market"] == "SOG":
        if leg["side"] == "less" and asof["cr"] > 1.030:
            f.append("DAB_LESS_HICONV")
        if leg["side"] == "more" and asof["bh"] >= 0.25:
            f.append("DAB_MORE_HIBLK")
    return f
```

I desk-checked this port against the jq stages C1 and C2 in appendix A, but did not execute it. The branch order is the
same. There are two differences:
- The port's Dabble remainder label is `OTHER_NO` where C2 says `OTHER_LESS`. No row reaches it.
- The port has a settlement-mismatch branch that the jq stages lack.

A first Python run should assert row-for-row equality with `pm_nhl_misses.jsonl` and `pm_dabble_sog_misses.jsonl`.

---

## 10. Recommendations for Blaine (proposals; nothing promoted)

### 10.1 Post-mortem pipeline (no live effect)
1. Add the section 9.1 classes to `counterfactuals_all.jsonl` for NHL legs. A `variance` label on 63 of 107 goal NO
   misses tells us nothing. The split shows 7 of 15 placed goal NO misses were attempt surges, and 29 of 66 points NO
   misses were team bursts.
2. Add a settlement-mismatch check: compare the Kalshi settlement value with the NHL play-by-play count. Reinhardt
   (Dec 21) shows that `actual` can disagree with what Kalshi paid. Grading followed Kalshi, which is correct for money,
   but CLV and "missed by one" tags built on `actual` are wrong on such rows.
3. Record passed losers as well as passed winners, and start tracker logging for `KXNHLGOAL`. A third of NHL ticket-legs
   currently have no two-sided reference.
4. Refuse, or at least flag, legs with null `model_p` at the pre-bet audit (31 assists NO rung-1 ticket-legs; three
   Celebrini 3+ assists NO at 95–96c that all missed).

### 10.2 Kalshi NHL leg rules
- No shot-feature veto or boost: four tested rules rescue 0–2 tickets and cut 7–13 winners per miss (section 7).
- No change to goal NO selection. It beats its ask, and the ask beats a shot twin.

### 10.3 Construction (the lever that matters)
- A per-leg reuse cap across a wave. One goal NO miss costs about 3 tickets (3.3 copies per missed leg). A cap of 2
  copies per goal or points NO leg per wave limits a single goal's reach. Vary players across tickets, as the runbook
  already asks.
- Ticket length: NHL-bearing tickets at a median of 34 legs had 1.41 expected clean tickets in 116. See CLA-410 and
  CLA-420 for the construction evidence.

### 10.4 Dabble
- Keep SOG legs to a minimum in the 16-leg slip. Brier 0.24–0.26 makes them about a coin.
- Log L1 and L2 in shadow (section 11).
- Do not adopt the CLA-239 twin blend: production is better from Dec 4 on.

---

## 11. Forward tests and promotion criteria

| Test | Population | Promotion bar (all required) |
|---|---|---|
| F1 `DAB_LESS_HICONV` | every Dabble SOG Less leg offered or placed from Dec 28 | ≥ 60 flagged and ≥ 100 unflagged legs; flagged hit rate below unflagged by ≥ 8 pp with date-clustered t ≥ 3.0; Brier of `p_prod − shift` better than `p_prod` on the forward set; same sign in each forward half |
| F2 `DAB_MORE_HIBLK` | every Dabble SOG More leg | as F1, ≥ 40 flagged; must beat a plain defenceman indicator (otherwise adopt the simpler rule) |
| F3 classifier stability | all settled NHL legs | class shares stable within ±10 pp across two-week blocks; zero unclassified rows; settlement-mismatch rate reported |
| F4 goal NO two-sided | `KXNHLGOAL` legs once the tracker logs them | any shot rule must beat the mid at t ≥ 3.0 on passed and placed legs together before it is proposed |

Multiple-testing ledger entries for this brief: 27 looks.
- 4 on goal NO terciles and position;
- 10 on universe terciles (5 features × 2 windows);
- 6 Dabble splits;
- 4 rescue rules;
- 3 population terciles.

L1's cut was fixed by CLA-239; L2's was chosen here. Both start forward from Dec 28. Dec 27 results stay sealed for
research.

---

## 12. Limits

- One season of play-by-play, 6 placed goal dates and 15 Dabble dates. Every Kalshi NHL leg comparison rests on
  model-free prices, but the goal legs have no passed-leg universe.
- The universe quote is the last logged quote before the game, not the bet-time quote.
- The Dabble legs have no passed-leg universe (the Dabble board on disk ends Nov 14 [C: CLA-239]), so L1 and L2 are
  placed-only.
- Assists asks are partly null, so assists are excluded from price comparisons.
- Dec 26 has box scores but no play-by-play on disk, so realized shot classes stop at Dec 22.

---

## Appendix A — analysis programs as run (one line each; paths written out in full on the command line)

The extract and join programs are in `CLA-428_scripts/README.md`. `O` below is `research/claude_architect/reports/CLA-428_scripts`.

```
# G3 goal twin vs ask (goals per SOG from games before Dec 8)
cat R/CLA-239_scripts/stage_a_games.jsonl O/pl_nhl_j.jsonl | jq -n -c 'reduce inputs as $r ({S: {}, L: []}; if ($r | has("P")) then reduce $r.P[] as $p (.; .S[$p.pos + "|" + ($r.d < "2026-12-08" | tostring)] |= ((. // {s: 0, g: 0}) | .s += $p.s | .g += $p.g)) elif ($r.ser == "KXNHLGOAL" and $r.thr == 1 and $r.r != "void" and $r.a != null and $r.f != null) then .L += [$r] else . end) | .S as $S | ($S["F|true"].g / $S["F|true"].s) as $shF | ($S["D|true"].g / $S["D|true"].s) as $shD | (.L | group_by(.m + .s) | map(.[0]) | map(. + {w: (if .r == "hit" then 1 else 0 end), tw: (((0 - .f.ld) * (if .pos == "D" then $shD else $shF end)) | exp)})) as $U | ($U | sort_by(.tw - .a) ) as $V | ($V | length) as $n | {shF: $shF, shD: $shD, n: $n, brier_ask: (($U | map(pow(.w - .a; 2)) | add)/$n), brier_twin: (($U | map(pow(.w - .tw; 2)) | add)/$n), brier_blend: (($U | map(pow(.w - (.a + .tw)/2; 2)) | add)/$n), gap_terc: [range(0;3) as $i | $V[($i*$n/3|floor):(($i+1)*$n/3|floor)] | {n: length, gap: ((map(.tw - .a)|add)/length), hr: ((map(.w)|add)/length), ask: ((map(.a)|add)/length), ld: ((map(.f.ld)|add)/length)}], ld_terc: ($U | sort_by(.f.ld) | [range(0;3) as $i | .[($i*$n/3|floor):(($i+1)*$n/3|floor)] | {n: length, ld: ((map(.f.ld)|add)/length), hr: ((map(.w)|add)/length), ask: ((map(.a)|add)/length)}]), cr_terc: ($U | sort_by(.f.cr) | [range(0;3) as $i | .[($i*$n/3|floor):(($i+1)*$n/3|floor)] | {n: length, cr: ((map(.f.cr)|add)/length), hr: ((map(.w)|add)/length), ask: ((map(.a)|add)/length)}])}'

# G4 date-clustered gaps
jq -s -c 'def cl: (group_by(.d) | map({r: (map(.w - .p)|add), n: length})) as $g | ($g | map(.n)|add) as $N | {n: $N, dates: ($g|length), gap: (($g|map(.r)|add)/$N), cse: (($g | map(pow(.r - (.n * (($g|map(.r)|add)/$N)); 2)) | add | sqrt) / $N)}; {goalno_placed: (map(select(.ser == "KXNHLGOAL" and .thr == 1 and .r != "void" and .a != null)) | group_by(.m + .s) | map(.[0] | {d, w: (if .r == "hit" then 1 else 0 end), p: .a}) | cl), goalno_D: (map(select(.ser == "KXNHLGOAL" and .thr == 1 and .r != "void" and .a != null and .pos == "D")) | group_by(.m + .s) | map(.[0] | {d, w: (if .r == "hit" then 1 else 0 end), p: .a}) | cl), goalno_F: (map(select(.ser == "KXNHLGOAL" and .thr == 1 and .r != "void" and .a != null and .pos == "F")) | group_by(.m + .s) | map(.[0] | {d, w: (if .r == "hit" then 1 else 0 end), p: .a}) | cl)}' O/pl_nhl_j.jsonl

# T1 ticket attribution
jq -s -c 'map(select(.r == "miss" or .r == "hit")) | group_by(.tk) | map({tk: .[0].tk, d: .[0].d, nl: .[0].nl, nm: .[0].nm, won: .[0].won, nhl: length, nmiss: (map(select(.r == "miss"))|length), gmiss: (map(select(.r == "miss" and .ser == "KXNHLGOAL"))|length), pmiss: (map(select(.r == "miss" and (.ser == "KXNHLPTS" or .ser == "KXNHLAST")))|length), sgmiss: (map(select(.r == "miss" and .ja and .f != null and ((.rs + .rm + .rbk + .rtb) / .f.ah) >= 1.33))|length)}) | {tickets: length, won: (map(select(.won))|length), with_nhl_miss: (map(select(.nmiss > 0))|length), only_nhl: (map(select(.nmiss > 0 and .nmiss == .nm))|length), only_goal_no: (map(select(.gmiss > 0 and .gmiss == .nm))|length), one_miss_nhl: (map(select(.nm == 1 and .nmiss == 1))|length)}' O/pl_nhl_j.jsonl

# T2 rule rescue
jq -s -c 'def flag($rule): if $rule == "R1_goalno_hild" then (.ser == "KXNHLGOAL" and .s == "no" and .f != null and .f.ld >= 1.75) elif $rule == "R2_goalno_D" then (.ser == "KXNHLGOAL" and .s == "no" and .pos == "D") elif $rule == "R3_ptsno_lowcr" then ((.ser == "KXNHLPTS" or .ser == "KXNHLAST") and .s == "no" and .f != null and .f.cr < 0.986) elif $rule == "R4_goalno_hicr" then (.ser == "KXNHLGOAL" and .s == "no" and .f != null and .f.cr > 1.03) else false end; map(select(.r == "hit" or .r == "miss")) as $L | ["R1_goalno_hild", "R2_goalno_D", "R3_ptsno_lowcr", "R4_goalno_hicr"] | map(. as $rule | {rule: $rule, flagged: ($L | map(select(flag($rule))) | length), miss_removed: ($L | map(select(flag($rule) and .r == "miss")) | length), hit_removed: ($L | map(select(flag($rule) and .r == "hit")) | length), exp_miss: ($L | map(select(flag($rule))) | map(1 - (.a // 0.9)) | add), tickets_touched: ($L | map(select(flag($rule))) | map(.tk) | unique | length), rescued: ($L | group_by(.tk) | map(select((map(select(.r == "miss")) | length) == .[0].nm and .[0].nm > 0 and all(.[] | select(.r == "miss"); flag($rule)))) | length)})' O/pl_nhl_j.jsonl

# T3 clean-ticket expectation over all legs of NHL-bearing tickets
jq -s -c '(map(select(.sport == "nhl")) | map(.combo) | unique) as $T | ($T | map({(.): true}) | add) as $S | map(select($S[.combo] == true)) | group_by(.combo) | map({nl: length, nm: .[0].ticket_n_missed, priced: all(.[]; .ask != null and .ask > 0), clean: (map(.ask // 1) | reduce .[] as $a (1; . * $a)), nhl: (map(select(.sport == "nhl"))|length), exp_miss: (map(1 - (.ask // 1))|add), pnl: .[0].ticket_pnl}) | {tickets: length, priced: (map(select(.priced))|length), exp_wins_priced: (map(select(.priced) | .clean)|add), med_legs: (map(.nl)|sort|.[(length/2|floor)]), nhl_share: ((map(.nhl)|add)/(map(.nl)|add)), exp_miss: (map(select(.priced)|.exp_miss)|add), act_miss: (map(select(.priced)|.nm)|add), pnl: (map(.pnl // 0)|add)}' research/loss_autopsy/legs_all.jsonl

# D1 Dabble decomposition
jq -s -c 'map(select(.ja and .ah != null)) | group_by(.side + "|" + (.line|tostring) + "|" + (.y|tostring)) | map({k: (.[0].side + "|" + (.[0].line|tostring) + "|" + (.[0].y|tostring)), n: length, sog: ((map(.rs)|add)/length), ld: ((map(.ld)|add)/length), att: ((map(.att)|add)/length), ah: ((map(.ah)|add)/length), blk: ((map(.rbk + .rtb)|add)/length), mis: ((map(.rm)|add)/length), surge: (map(select(.att/.ah >= 1.33))|length), short: (map(select(.att/.ah <= 0.67))|length), conv: ((map(.rs)|add)/(map(.att)|add))})' O/dab_sog_j.jsonl

# D2 Dabble Brier and splits
jq -s -c 'map(select(.p_prod != null) | . + {pt: (2 * .p_blend - .p_prod), rel: (.ld / .line)}) as $U | def st: {n: length, hr: (if length > 0 then (map(.y)|add)/length else null end), pp: (if length > 0 then (map(.p_prod)|add)/length else null end), bp: (if length > 0 then (map(pow(.y - .p_prod;2))|add)/length else null end), bt: (if length > 0 then (map(pow(.y - .pt;2))|add)/length else null end), bb: (if length > 0 then (map(pow(.y - .p_blend;2))|add)/length else null end)}; ($U | map(.d) | sort | .[(length/2|floor)]) as $md | {median_date: $md, all: ($U|st), early: ($U | map(select(.d < $md)) | st), late: ($U | map(select(.d >= $md)) | st), less_cr: [($U | map(select(.side == "less" and .cr < 0.986)) | st), ($U | map(select(.side == "less" and .cr >= 0.986 and .cr <= 1.03)) | st), ($U | map(select(.side == "less" and .cr > 1.03)) | st)], more_bh: [($U | map(select(.side == "more" and .bh < 0.25)) | st), ($U | map(select(.side == "more" and .bh >= 0.25)) | st)]}' O/dab_sog_j.jsonl

# D3 Dabble slip attribution
grep '"platform":"dabble"' research/loss_autopsy/counterfactuals_all.jsonl | jq -s -c 'map(select(.type == "missed_leg")) | group_by(.ticket) | map({n: length, sog: (map(select(.market == "SOG"))|length)}) | {slips: length, with_sog_miss: (map(select(.sog > 0))|length), only_sog: (map(select(.sog > 0 and .sog == .n))|length), sog_and_one_other: (map(select(.sog > 0 and .n - .sog <= 1))|length), sog_misses: (map(.sog)|add)}'

# Q1 population (train before Dec 1; test Dec 1-22 with baseline P(no goal) 0.80-0.95)
jq -s -c '(map(select(.d < "2026-12-01"))) as $T | (map(select(.d >= "2026-12-01"))) as $V | ($T | map(select(.pos == "F")) | ((map(.y)|add) / (map(.ld)|add))) as $kF | ($T | map(select(.pos == "D")) | ((map(.y)|add) / (map(.ld)|add))) as $kD | ($T | ((map(.y)|add)) / (map(1 - ((0 - .gpg)|exp))|add)) as $kb | def pb: 1 - ((0 - .gpg)|exp); def ps($kF; $kD): .ld * (if .pos == "D" then $kD else $kF end); ($V | map(. + {pb: (pb * $kb), ps: ps($kF; $kD)}) | map(. + {pm: ((.pb + .ps)/2)}) | map(select((1 - .pb) >= 0.80 and (1 - .pb) <= 0.95))) as $W | {brier_b: (($W|map(pow(.y - .pb;2))|add)/($W|length)), brier_s: (($W|map(pow(.y - .ps;2))|add)/($W|length)), brier_m: (($W|map(pow(.y - .pm;2))|add)/($W|length))}' O/pop_goal.jsonl
#    (the tercile parts of Q1 add cr and ld/gpg cuts from $T; full body as run is the same with the cr_terc and vol_rel_terc blocks appended)

# C1 classifier stage, placed misses (writes pm_nhl_misses.jsonl)
jq -c 'select(.r == "miss" and .ja and .f != null and (.ser == "KXNHLGOAL" or .ser == "KXNHLPTS" or .ser == "KXNHLAST")) | (.rs + .rm + .rbk + .rtb) as $att | ($att / .f.ah) as $ar | (if $att > 0 then .rs / $att else null end) as $ot | ((.tgl // 0) / ((.tsog // 0) + 0.0001)) as $tsh | {schema: "cla428.nhl01_pm.v1", d, ticker: .m, side: .s, series: .ser, rung: .thr, player: .pl, pos, ask: .a, att: $att, att_exp: (.f.ah*100|round/100), att_ratio: ($ar*100|round/100), sog: .rs, sog_exp: (.f.ld*100|round/100), on_target: (if $ot then ($ot*100|round/100) else null end), blocked: (.rbk + .rtb), missed: .rm, goals: .rg, team_goals: .tgl, team_sog: .tsog, team_sh: ($tsh*1000|round/1000), pm_class: (if .s == "no" and $ar >= 1.33 then "SHOT_SURGE" elif .s == "no" and .ser != "KXNHLGOAL" and (.tgl // 0) >= 5 then "TEAM_BURST" elif .s == "no" and .ser == "KXNHLGOAL" then "FINISH" elif .s == "no" then "OTHER_NO" elif $ar <= 0.67 then "VOLUME_SHORTFALL" elif $ot != null and $ot < 0.35 then "BLOCK_MISS_COLLAPSE" else "OTHER_YES" end)}' O/pl_nhl_j.jsonl > O/pm_nhl_misses.jsonl

# C2 classifier stage, Dabble misses (writes pm_dabble_sog_misses.jsonl)
jq -c 'select(.y == 0 and .ja and .ah != null) | (.att / .ah) as $ar | (if .att > 0 then .rs / .att else null end) as $ot | {schema: "cla428.nhl01_pm.v1", d, player: .pl, venue: "dabble", side, line, p_prod, att, att_exp: (.ah*100|round/100), att_ratio: ($ar*100|round/100), sog: .rs, sog_exp: (.ld*100|round/100), on_target: (if $ot then ($ot*100|round/100) else null end), blocked: (.rbk + .rtb), missed: .rm, cr, bh: (.bh*1000|round/1000), pm_class: (if .side == "less" and $ar >= 1.33 then "SHOT_SURGE" elif .side == "less" and $ot != null and $ot >= 0.5 then "HIGH_ON_TARGET" elif .side == "less" then "OTHER_LESS" elif $ar <= 0.67 then "VOLUME_SHORTFALL" elif $ot != null and $ot < 0.35 then "BLOCK_MISS_COLLAPSE" else "OTHER_MORE" end)}' O/dab_sog_j.jsonl > O/pm_dabble_sog_misses.jsonl
```

Note on C1: the stage tags points YES misses with the YES branch and goal NO with `FINISH` after the surge check. The
section 9.4 Python mirrors this order. The settlement-mismatch branch is specified there but not run in the jq stage,
because `legs_all.jsonl` carries `kalshi_value` and not a per-series play-by-play count. The single mismatch was found
by the box check in section 2.2.
