# CLA-101 — Cross-Sport Exposure and Repeated-Leg Control Across Simultaneous Tickets

Claude Architect, Worker 5 · written 2026-12-26, 8:01–8:45 PM PT · research, spec and prototype only.

Nothing here placed a bet, sent or accepted an RFQ, opened a database, edited production code or restarted a process. Scope is the six core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB). One ticket holding four women's college basketball legs was dropped from every table.

---

## 0. Answer first

**What the settled tickets show**

1. **One leg does sink whole ladders, and it is still happening.** In 10 of 62 settled ladder waves a single missed leg sat on every ticket of the wave. In 33 of 62 one missed leg broke at least half the wave. On Dec 26 the leg "Quickley 1+ threes" (`*PROT` YES) was on all 3 tickets of the afternoon ladder and all 4 of the evening ladder: 7 tickets, **$34.07**, one leg.
2. **The current ladders are close to one ticket bought several times.** The Dec 26 evening ladder (100x/250x/500x/1000x, $19.35) had 95 distinct legs; 63 of them were on all four tickets. At the legs' asks, the chance that *any* of the four cashes was 0.62%, exactly the chance of the 100x ticket alone. The other three tickets ($14.38) added payout size if the shared core came in; they added no extra chance of a cash.
3. **Most dead tickets were not one leg away.** Across 506 dead tickets the median was 5 missed legs. Only 36 died by exactly one leg; in 23 of those the killer was a leg shared with another ticket ($62.50 staked, $2,094 of payout at stake). 189 tickets (37%, $455) died *only* on legs they shared with another ticket.
4. **Repeating a leg did not buy hit probability.** Outside `*PROT` legs, legs used on 3 or more tickets hit 0.3 points under their ask (SE 1.1), the same as legs used once (+0.3, SE 0.5). The legs at the very top of the pool were the most overpriced: 93–96c legs hit 92.4% against a 94.3c ask out of sample (n = 1,679).
5. **Switching players costs nothing measurable; tightening the rung costs about 17 points.** For YES ladders (n = 712): the safer rung hit 91.2%, the next-tighter rung on the same player 73.9%, the safer rung on a different player 92.1%. When the safer rung missed, the tighter rung missed every time (0 of 63). This matches the NO-side result in CLA-087 (0 of 2,270).
6. **`*PROT` YES legs ran 6.5 points under their ask** (81.0% against 87.6c, n = 585, SE 0.8, three large dates). The rule that `*PROT` is mandatory stands. The probability used for these legs should be the measured one, not the ask.

**What overlap does and does not change**

- It does not change expected value. It does not change any leg's hit rate.
- It changes two things: how many dollars one leg can take down, and the chance that at least one ticket of the ladder cashes. At rung prices a fully nested ladder has a 0.93% chance of any cash; the same four rungs built with each leg on at most two tickets and no two tickets sharing more than a third of their price have 1.53%. That is 1.65 times the nested figure for the same dollars.

**The controls (section 5)**

| Control | Value | In dollars at 4 × $5 |
|---|---|---|
| Tickets sharing a NO leg, per slate | 1 (BP-87, already live) | $5 |
| Tickets sharing a YES leg, per slate, all waves and placers | 2 | $10 |
| Tickets holding a player, per slate | 2 | $10 |
| Legs per player on one ticket | 2, different stats, both `*PROT` YES; a NO-ceiling player has no other leg | — |
| Price two tickets may share | one third of the smaller ticket's log price | — |
| Rungs per family per slate | 1, the safer rung | — |
| When a safer rung is capped | switch player; never a tighter rung | — |
| When the pool is too thin for a rung under the caps | that rung is not built; its dollars stay in cash | <redacted> |

**The allocation (section 6).** Rungs are activated from 100x upward. The builder tries four rungs, then three, two, one, and keeps the largest set in which every rung reaches its price target under every cap. Each active rung gets its flat stake ($5 by default). Dollars for a rung that cannot be built are not moved onto the other rungs.

**The consequence the owner should see first.** A small slate cannot carry four diversified rungs. The two Dec 26 `*PROT` pools each held about 8.8 units of log price in distinct legs; four rungs under these caps need 13.1. Under this spec Dec 26 evening would have been one 100x ticket for $5, not four tickets for $19.35. The missed leg would have cost $5 instead of $19.35, and the chance of any cash at asks would have been the same 0.6%. Decision D1 in section 10 asks whether that trade is wanted.

**What this report does not claim.** No rule here raised a hit rate in backtest. Every replayed ladder lost, under every policy, as expected at these multiples (expected wins across the replay were about 0.2). The case rests on structure and on leg-level calibration, not on wins.

---

## 1. Scope, labels, data and limits

### 1.1 Evidence labels

- **[M]** measured in this session from files in the repo.
- **[R]** taken from an earlier report or code in the repo, not re-derived.
- **[C]** computed from stated assumptions.
- **[H]** a design choice or hypothesis, not yet tested.

### 1.2 Tooling

The runner refuses `python3` and `duckdb`. Every number marked [M] came from single-line inline `jq` over JSONL. The Python prototype in `CLA-101_scripts/ladder_allocator.py` was **not executed**. The greedy logic it encodes was run in `jq` for the replay in section 4.5.

### 1.3 Data built for this brief

| File | What it is |
|---|---|
| `CLA-101_scripts/tickets.jsonl` | 556 real Kalshi combo tickets, Sep 23 – Dec 26, one row per ticket: tag, stake, payout, placement time, and every leg with side, ask at placement, calibrated p where logged, and outcome. Built from `data/real_kalshi_combos.jsonl` (latest complete `leg_grades` row per ticket joined to its fill rows). |
| `CLA-101_scripts/lg.jsonl`, `meta.jsonl` | The two intermediate extracts. |
| `CLA-087_scripts/tracked.jsonl` [R] | 16,477 settled tracked leg-sides (NBA and NHL props, Dec 3–25) with the last pre-tip ask and outcome. Used as the candidate pool for replays. |

Panel facts [M]: 556 tickets, 528 fully graded, $1,437.04 staked. Leg rows by sport: NBA 11,425, NHL 4,326, NFL 2,604, NCAAB 1,537, NCAAF 565, MLB 9. All tables below use fully graded tickets only, and leg outcomes only (a cashed-out ticket with a missed leg counts as dead).

### 1.4 Limits that apply throughout

- Tickets before Dec 26 pre-date BP-87 and BP-88. Their overlap describes the old builders. The Dec 26 ladders are the only view of the current one, and they were not fully settled when this was written.
- The replay pool is NBA and NHL props. NFL, NCAAB, NCAAF and MLB legs appear in the placed-ticket audit but not in the replay.
- The tracker has no `*PROT` series. YES legs in the replay stand in for `*PROT` floors.
- `side_ask` on `*PROT` legs was taken as logged. I did not check it against a quote tape.
- 19 slates of replay cannot separate policies on wins. It can separate them on how losses line up.

---

## 2. What the settled tickets show

### 2.1 Slate level [M]

A slate is the modal game date of a ticket's legs. 55 slates had two or more graded tickets.

| Measure | Value |
|---|---|
| Tickets / stake | 516 / $1,272.25 |
| Ticket-leg rows / distinct legs | 16,240 / 9,644 |
| Distinct legs on two or more tickets | 3,471 (36.0%) |
| Distinct missed legs / ticket breaks | 1,691 / 2,802 (1.66 tickets per missed leg) |
| Dead tickets | 506 |
| Dead tickets broken by the slate's single most-shared missed leg | 196 (38.7%) |
| Broken by the top two missed legs | 303 (59.9%) |
| Missed legs needed to account for every dead ticket (greedy cover) | 267 for 506 tickets |

Dollars riding on a missed leg (all 527 graded in-scope tickets, 1,728 missed legs): median $2.35, 90th percentile $7.84, 99th percentile $24.93, maximum $66.90. 112 missed legs carried $10 or more; 38 carried $20 or more.

By sport [M]:

| Sport | Distinct legs | On 2+ tickets | Tickets per leg | Hit rate | Missed | Ticket breaks | Mean $ on a missed leg | Max $ on a missed leg |
|---|---|---|---|---|---|---|---|---|
| NBA | 5,453 | 35.2% | 1.61 | 85.4% | 795 | 1,297 | $2.98 | $45.13 |
| NHL | 1,873 | 39.2% | 1.93 | 83.1% | 316 | 567 | $2.76 | $33.39 |
| NFL | 1,449 | 29.7% | 1.54 | 73.6% | 382 | 595 | $5.73 | $66.90 |
| NCAAB | 710 | 40.8% | 1.86 | 82.8% | 122 | 213 | $2.02 | $10.42 |
| NCAAF | 375 | 26.7% | 1.38 | 70.7% | 110 | 164 | $8.29 | $47.85 |
| MLB | 9 | 0% | 1.00 | 66.7% | 3 | 3 | $0.99 | $0.99 |

- Reuse is a cross-sport habit, not an NBA one. NHL and NCAAB legs were repeated most.
- Football legs carried the most dollars per missed leg because the larger manual tickets of October sat on them.
- Half of all tickets were at least 90% one sport (median top-sport share 0.90). 229 of 527 were single-sport.

### 2.2 Ladder waves [M]

A wave is three or more graded tickets with the same tag family on the same slate (for example `D21_PROT80_25 … _1000`). 62 waves, 363 tickets, $842.44.

| Measure | Value |
|---|---|
| Ticket-leg rows / distinct legs | 11,308 / 7,647 |
| Distinct legs on two or more tickets of the wave | 2,166 (28.3%) |
| Legs on every ticket of their wave ("core") | 177 |
| Waves where a core leg missed, so one leg broke every ticket | **10 of 62** |
| Waves where one missed leg broke at least half the tickets | **33 of 62** |
| Ticket breaks / breaks caused by a shared leg | 1,987 / 1,009 (50.8%) |

Builders differed widely. Some December waves were fully disjoint (`D18_80P`, `D21_P87`, `D21_PROT80`, `D22_P80`, `D23_LIVE`: zero shared legs). Others were built on a core (`D16_LIVE`: 17 core legs, 7 missed; `D22_TODAY`: 34 core legs, 6 missed; `D25`: 7 core legs, 1 missed, all five tickets dead).

### 2.3 Why tickets died [M]

| Dead tickets (506, $1,247.19) | Count | Stake |
|---|---|---|
| Every missed leg was shared with another ticket | 189 | $455.44 |
| Every missed leg was the ticket's own | 113 | — |
| Both kinds | 204 | — |

| Missed legs on the ticket | Tickets | Stake |
|---|---|---|
| 1 | 36 | $81.19 |
| 2 | 49 | $171.64 |
| 3 | 52 | $150.63 |
| 4 | 64 | $143.71 |
| 5 | 59 | $155.41 |
| 6 or more | 246 | $544.62 |

- Median 5 misses. A leg cap would not have rescued the typical ticket.
- Of the 36 one-miss tickets, 23 were killed by a leg that was also on another ticket: $62.50 staked, $2,094.47 of maximum payout. None was cashed out. A different leg in that slot would itself have had roughly a 10% chance to miss, so this is an upper bound, not a forecast.
- The largest single case: Oct 30, a 14-leg ticket paying $921.56 lost only on "VanVleet NO 3+ threes" (ask 0.60), a leg on 4 tickets.

### 2.4 Two recent cases [M]

**Dec 25, wave `D25` (five short tickets, $7.49).** 23 distinct legs; 7 on all five tickets. "Antetokounmpo 8+ rebounds" (`*PROT` YES, ask 0.90) missed. It was the only miss on four of the five tickets. Across the slate that leg was on 10 tickets with $14.95 riding. At asks the five tickets had a 43% chance that at least one cashed; five tickets with the same individual chances and no shared legs would have had 75% [C].

**Dec 26, current builder.**

| Wave | Tickets | Stake | Distinct legs | On every ticket | Players | On every ticket | Max legs per player on a ticket | Games |
|---|---|---|---|---|---|---|---|---|
| `D26_PROT` 250x/500x/1000x, 2:16 PM | 3 | $14.72 | 126 | 99 | 80 | 68 | 3 | 9 |
| `D26EVE_PROT` 100x–1000x, 4:39 PM | 4 | $19.35 | 95 | 63 | 54 | 47 | 4 | 5 |

- Both are nested: 99 ⊂ 113 ⊂ 126 legs in the afternoon wave.
- Chance of any cash at asks: afternoon 0.236% (the 250x ticket's own 0.236%); evening 0.616% (the 100x ticket's own 0.616%). The sum of the individual chances was 0.329% and 0.757%.
- Partial grades at 8 PM: the afternoon wave had 6 missed legs, 4 of them on all three tickets. The evening wave had one missed leg, on all four.
- "Quickley 1+ threes" was logged at 0.93 in the afternoon wave and 0.82 in the evening wave. The evening wave reused it after an 11-cent fall. TOR@ORL was final by 7:08 PM, so the evening placement was at or near tip. I did not verify the start time.
- `research/live_snipe/preplacement_gate.py` sets `HARD_MAX_WAVE_EXPOSURE_PER_LEG = 2` (line 96, as read at 8:20 PM). These waves held legs on 3 and 4 tickets, and their ledger rows (placers "Grok Bot executor GB-141" and "GB-144") carry `gate: null`. Whether the gate ran for these waves is **not verified**; the outcome is that the cap did not hold.

### 2.5 Does repeating a leg buy hit probability? [M]

Unique legs with a logged ask, hit rate minus ask, standard errors clustered by date.

| Tickets holding the leg | n | Dates | Hit − ask | SE |
|---|---|---|---|---|
| 1 | 4,989 | 43 | 0.0 pp | 0.6 |
| 2 | 1,507 | 33 | −0.6 pp | 0.9 |
| 3 or more | 1,252 | 29 | −1.5 pp | 1.0 |

Split by leg class:

| Class | Tickets | n | Hit − ask | SE |
|---|---|---|---|---|
| Not `*PROT` | 1 | 4,736 | +0.3 pp | 0.5 |
| Not `*PROT` | 2 | 1,386 | +0.1 pp | 0.9 |
| Not `*PROT` | 3+ | 1,041 | −0.3 pp | 1.1 |
| `*PROT` YES | 1 | 253 | −4.6 pp | 1.6 |
| `*PROT` YES | 2 | 121 | −9.2 pp | 3.7 |
| `*PROT` YES | 3+ | 211 | −7.3 pp | 1.2 |

- The apparent "reused legs do worse" pattern is a composition effect: `*PROT` legs are reused more and run under their ask at every reuse level.
- The supported statement is narrower: the legs builders chose to repeat were not better than their price. Repetition is not a route to a higher hit rate.
- `*PROT` YES overall: 585 legs, ask 87.6c, hit 81.0%, −6.5 pp (SE 0.8). By date: Dec 21 79.5% against 86.6c (n = 292); Dec 23 83.8% against 90.3c (n = 197); Dec 25 86.7% against 88.5c (n = 60). Voided legs are excluded, so this is the hit rate when the player played. Three large dates is thin; the direction was the same on each.

### 2.6 Prior repo results this builds on [R]

- Cross-game, same-slate correlation of leg outcomes is zero within error (−0.001, SE 0.001, 7,675 placed legs). Same-player NO ceilings: +0.091. (CLA-087 §2.4.)
- Same-player, different-stat legs: +0.17 on 34,881 pairs (GH-020); +0.26 in the Oct 21 post-mortem. Same-game, different player: about 0.
- NO legs: 1,047 of 2,986 sat on two or more tickets; 351 misses caused 653 breaks (CLA-087 §3.2).
- If every ticket contains core C, the chance that any ticket hits is at most the chance the core survives (CLA-036 §4.2).
- Dabble: 193 of 980 distinct legs per date sat on two or more slips, up to 8; 338 missed legs caused 443 slip-leg misses (CLA-087 §3.4).

---

## 3. What overlap changes [C]

### 3.1 Notation

- `a_i` ask of leg i, `p_i` its hit probability, `w_i = −ln a_i` its log price.
- Ticket t: price `q_t = ∏ a_i`, need `L_t = −ln(target price)`, stake `s_t`, multiple `M_t`.
- Two tickets A and B sharing set S: `π_S = ∏_{i∈S} p_i`.

### 3.2 Three facts

1. **Expected payout is unchanged by overlap.** It is `Σ s_t M_t q_t` whatever the tickets share.
2. **Joint and any-win probabilities.** `P(A and B) = q_A q_B / π_S`. So `P(A or B) = q_A + q_B − q_A q_B / π_S`. If A ⊂ B then `π_S = q_A` and `P(A or B) = q_A`: the larger ticket adds nothing to the chance of a cash.
3. **The quantity that matters is how much of the smaller ticket is shared.** `q_A / π_S` is the chance A's unshared legs all hit. If two 60-leg tickets share 20 legs, that ratio is tiny and overlap costs almost nothing in any-win probability. If they share 55, the two tickets are nearly one.

This is why the control below caps *shared log price between two tickets*, and not only the count of tickets per leg.

### 3.3 Four rungs at rung prices

Rung price caps from CLA-080 [R]: $0.0093, $0.0037, $0.0018, $0.0009. Needs: 4.68, 5.60, 6.32, 7.01 units of log price; 23.61 in total.

| Structure | Chance at least one rung cashes | Against nested | Dollars one leg can take at 4 × $5 | Distinct legs needed at 0.92 |
|---|---|---|---|---|
| Nested (100 ⊂ 250 ⊂ 500 ⊂ 1000) | 0.93% | 1.00 | $20 | 85 |
| Two nested pairs (100 ⊂ 250), (500 ⊂ 1000) | 1.11% | 1.19 | $10 | 153 |
| Two nested pairs (100 ⊂ 1000), (250 ⊂ 500) | 1.30% | 1.39 | $10 | 161 |
| Balanced: each leg on ≤ 2 tickets, any pair shares ≤ 1/3 of the smaller ticket | 1.53% | 1.65 | $10 | 157 |
| Disjoint | 1.56% | 1.68 | $5 | 286 |

- The balanced design gets nearly all of the disjoint benefit with 55% of the legs.
- If pairs must be nested, the 100x and 250x rungs should sit in different pairs. The pairing in CLA-036 §4.2 (two pairs with separate cores) is right in spirit; pairing the two shortest rungs together gives up 0.19 points of any-win chance.
- These are price-implied figures. True probabilities are lower wherever legs hit under their ask. The ratios between structures hold as long as that shortfall is similar across legs.

### 3.4 Pool capacity

Under "each leg on at most two tickets, any pair shares at most one third", the distinct log price a pool must supply is:

| Rungs built | Distinct log price needed | Players needed at 0.92, one leg each | At 0.88 | At 0.85 |
|---|---|---|---|---|
| 100x | 4.68 | 57 | 37 | 29 |
| 100x + 250x | 8.72 | 105 | 69 | 54 |
| 100x + 250x + 500x | 11.61 | 140 | 91 | 72 |
| All four | 13.09 | 157 | 103 | 81 |

Measured pools [M]:

| Wave | Distinct log price, all legs | With ≤ 2 legs per player | With 1 leg per player | Rungs that fit under the caps |
|---|---|---|---|---|
| `D26EVE_PROT` (5 games, 54 players) | 8.74 | 7.03 | 3.48 | 1 |
| `D26_PROT` (9 games, 80 players) | 8.79 | 7.59 | 4.64 | 1 |
| `D22_LOCK` (18 games, 101 players, mixed sports) | 22.56 | 21.70 | 17.55 | 4 |

- A multi-sport slate of 18 games fits the whole ladder with one leg per player.
- A 5-to-9-game `*PROT`-only slate fits one rung. Building four there means building one ticket four times.
- Cross-sport legs are the cheapest capacity: legs in different games are uncorrelated [R], so adding NHL, NFL or college legs to an NBA slate adds room without adding dependence.

---

## 4. Hit probability against diversification: backtests

All splits are chronological. A fold's parameters come only from earlier dates. Asks are the ask at placement (placed panel) or the last pre-tip ask (tracker panel).

### 4.1 Which leg probability to trust: placed legs, walk-forward [M]

7,748 unique placed legs with an ask; first five dates are warm-up; 38 test dates from Nov 1; 7,361 test legs.

| Probability | Mean predicted | Hit rate | Brier | Log loss |
|---|---|---|---|---|
| Ask | 0.857 | 0.853 | 0.11799 | 0.3896 |
| Ask + class offset learned on earlier dates (shrink weight 200) | 0.855 | 0.853 | 0.11790 | 0.3897 |
| Ask + class offset + extra offset for legs on 3+ tickets | 0.857 | 0.853 | 0.11796 | 0.3901 |
| Logged calibrated p (subset n = 5,479) | 0.846 | 0.859 | 0.11794 | 0.3961 |
| Ask, same subset | 0.859 | 0.859 | 0.11397 | 0.3796 |

Calibration of the ask by band, test dates:

| Ask band | n | Mean ask | Hit rate |
|---|---|---|---|
| under 0.70 | 438 | 0.599 | 0.637 |
| 0.70–0.80 | 865 | 0.753 | 0.734 |
| 0.80–0.85 | 1,156 | 0.822 | 0.793 |
| 0.85–0.90 | 1,976 | 0.872 | 0.882 |
| 0.90–0.95 | 2,311 | 0.920 | 0.912 |
| 0.95 and up | 615 | 0.963 | 0.966 |

By class, test dates: NO legs ask 0.871 / hit 0.872 (n = 4,312, Brier 0.1056); plain YES 0.827 / 0.829 (n = 2,464, Brier 0.1329); `*PROT` YES 0.876 / 0.810 (n = 585, Brier 0.1466, falling to 0.1443 with the class offset).

- The ask is the best single probability on file. The logged calibrated p was worse than the ask on the same legs.
- A class offset helps only for `*PROT` YES. A reuse offset adds nothing. Neither is a source of edge.

### 4.2 Ask-band offsets: tracker legs, walk-forward [M]

Tracker legs with ask 0.75–0.96; offsets by band from earlier dates; 14 test dates from Dec 8; 10,049 test legs.

| Ask band | n | Mean ask | Walk-forward p | Hit rate | Brier (ask) | Brier (p) | Offset range across folds |
|---|---|---|---|---|---|---|---|
| 0.75–0.85 | 4,074 | 0.798 | 0.792 | 0.790 | 0.1654 | 0.1655 | −1.2 to +0.3 pp |
| 0.85–0.90 | 2,606 | 0.871 | 0.870 | 0.862 | 0.1184 | 0.1184 | −0.5 to +0.2 pp |
| 0.90–0.93 | 1,690 | 0.910 | 0.902 | 0.907 | 0.0848 | 0.0848 | −1.0 to −0.4 pp |
| 0.93–0.96 | 1,679 | 0.943 | 0.926 | 0.924 | 0.0709 | 0.0706 | −2.0 to −1.0 pp |
| All | 10,049 | 0.860 | 0.853 | 0.851 | 0.1239 | 0.1239 | |

- The 93–96c band ran 1.9 points under its ask on test dates, and the offset learned beforehand predicted it (0.926 against 0.924). That offset was negative in every fold.
- Overall Brier did not move. The offset corrects the level in one band; it does not rank legs.
- I also ranked test legs by `ln p / ln ask` and split each date in half. The "better" half hit 0.7 points under its ask and the "worse" half 1.0 under (n ≈ 5,020 each). That ordering has no usable skill, so the algorithm does not rank by it.

### 4.3 How good is the pool as you go deeper? [M]

Tracker legs, one per player per date (the player's highest ask in 0.75–0.96), ranked by ask within the date. 3,070 rows, 19 dates. Players per date ranged from 15 to 355, median 181.

| Rank in the day's pool | n | Dates | Mean ask | Hit rate | Hit − ask | SE |
|---|---|---|---|---|---|---|
| 1–30 | 555 | 19 | 0.949 | 0.917 | −3.2 pp | 1.1 |
| 31–60 | 521 | 18 | 0.928 | 0.910 | −1.9 pp | 1.7 |
| 61–90 | 470 | 17 | 0.903 | 0.862 | −4.1 pp | 1.9 |
| 91–130 | 467 | 13 | 0.903 | 0.895 | −0.8 pp | 1.2 |
| 131 and deeper | 1,057 | 11 | 0.859 | 0.882 | +2.3 pp | 1.0 |

- Raw hit rate falls with depth, from 91.7% to 88.2%. Deeper legs also cost less, so a ticket needs fewer of them for the same multiple.
- Hit rate *relative to price* does not fall with depth. The top 30 were the most overpriced.
- For the owner's priority this matters as follows. A leg's own hit rate is highest at the top of the pool. A *ticket's* hit rate at a fixed multiple depends on hit rate relative to price, summed over its legs. Putting every rung on the same top-30 players maximizes the first and does not help the second.
- Ranks beyond 130 exist only on the 11 largest slates, so the last row is not a like-for-like comparison.

### 4.4 Switch players or tighten the rung: YES side [M]

Tracker YES ladders by player and stat with a numeric rung. Safer rung S = the lowest threshold with ask 0.85–0.96. Tighter rung T = the next threshold up, same player. Alternate A = the safer rung of a different player in a different game, same date. 712 ladders, 16 dates. No parameter was fit.

| | Mean ask | Hit rate |
|---|---|---|
| Safer rung S | 0.921 | 91.2% |
| Tighter rung T, same player | 0.748 | 73.9% |
| Safer rung A, other player | 0.920 | 92.1% |

| Pair held on two tickets | Both miss | Both hit |
|---|---|---|
| S + T (tighten) | 8.85% | 73.9% |
| S + A (switch) | 0.28% | 83.6% |

- When S missed (63 times), T hit 0 times and A hit 61 times (96.8%).
- CLA-087 found the same on the NO side: 2,270 ladders, safer 92.7%, tighter 76.3%, other player 93.2%, tighter never survived a safer-rung miss [R].
- The standing rule (switch players, never tighten) is supported on both sides.

### 4.5 Ladder replay [M]

Pool: tracker legs with ask 0.75–0.96, ordered by ask. Four rungs to price targets 0.0093 / 0.0037 / 0.0018 / 0.0009. 19 slates. Ordering uses the pre-tip ask only, so every slate is out of sample.

**Run A: every leg is a candidate, one leg per player on a ticket.**

| Policy | Leg cap | Player cap | Tickets at target (of 76) | Distinct legs | Leg hit rate | Mean ask | Tickets one missed leg broke, mean per wave | Waves where one leg broke all four | Tickets one player's misses broke, mean per wave |
|---|---|---|---|---|---|---|---|---|---|
| Nested | 4 | 4 | 62 | 1,752 | 91.0% | 0.936 | 4.00 | 19 of 19 | 4.00 |
| Tighten (same players, their next leg) | 2 | none | 65 | 2,884 | 90.6% | 0.927 | 2.00 | 0 | 3.26 |
| Switch (next player) | 2 | 2 | 59 | 2,407 | 89.8% | 0.922 | 2.00 | 0 | 2.00 |
| Disjoint | 1 | 1 | 46 | 2,930 | 89.2% | 0.905 | 1.00 | 0 | 1.00 |

- A leg cap without a player cap leaves most of the exposure in place: one player's bad night still broke 3.26 of 4 tickets. The cap has to be on the player.

**Run B: one candidate leg per player; waves where all four rungs reached target.**

| Policy | Waves with all four at target | Ticket-leg rows | Distinct legs | Mean ask | Leg hit rate | Chance any rung cashes, at asks | Sum of the four chances | Tickets alive | Misses per ticket | Dead tickets broken only by shared legs |
|---|---|---|---|---|---|---|---|---|---|---|
| Nested | 15 | 5,465 | 1,545 | 0.937 | 90.9% | 0.88% | 1.49% | 0 | 8.3 | 54 of 60 |
| Nested pairs | 13 | 3,888 | 2,018 | 0.924 | 90.3% | 1.10% | 1.50% | 0 | 7.3 | 41 of 52 |
| Balanced (≤ 2 tickets per leg, ≤ 1/3 shared) | 11 | 3,283 | 1,785 | 0.924 | 90.4% | 1.44% | 1.47% | 0 | 7.2 | 22 of 44 |
| Disjoint | 5 | 1,157 | 1,157 | 0.903 | 89.5% | 1.48% | 1.49% | 0 | 6.1 | 0 of 20 |

- No policy produced a winning ticket at target. Expected wins at asks were about 0.2 across the replay, so this says nothing about which policy wins more.
- Balanced tickets were 0.5 points lower in raw leg hit rate than nested (90.4% against 90.9%) and 1.3 points lower in ask. Relative to price they were closer: −2.0 points against −2.8.
- The balanced any-win chance is 98% of the sum of the four chances; nested is 59%.
- Balanced filled all four rungs on 11 of 19 slates against 15 for nested. Diversification is paid for in feasibility on thin slates, not in leg quality. Section 6 handles this by building fewer rungs.
- The wave sets differ by policy (11 to 15 slates), so compare the columns as ratios, not as a paired test.

---

## 5. Exposure controls

The engine is a constraint layer. It adds no edge and never raises a probability.

### 5.1 Keys

| Key | Definition |
|---|---|
| `leg_key` | `market_ticker + "|" + side` |
| `game_key` | Second ticker segment (date and team pair). A half, quarter, period or F5 line maps to the same game. |
| `player_key` | Third ticker segment (team, initial, surname, number), upper-cased. Empty for team lines. |
| `stat` | Series with the `KX` prefix and any `PROT` suffix removed. |
| `family_key` | Player props: `player_key|stat|side`. Team lines: `game_key|stat|side`. |
| `sport` | One of `nba`, `nfl`, `nhl`, `ncaab`, `ncaaf`, `mlb`, from the series prefix. Anything else is rejected. |
| `cls` | `yes_prot` (YES on a `*PROT` series), `yes_team` (YES team line), `no_ceiling` (NO player prop), `no_team` (NO team line). |
| `slate` | PT date of the leg's game. A ticket's slate is the modal slate of its legs. |

### 5.2 Features (all known before placement)

| # | Feature | Definition |
|---|---|---|
| F1 | `ask` | Side ask from the newest snapshot at or before the decision time, at most 120 seconds old. |
| F2 | `w` | `−ln(ask)`. |
| F3 | `p_hat` | `clip(ask + min(0, δ_cls, δ_band), 0.01, ask)`. `δ_cls` and `δ_band` are `Σ(hit − ask) / (n + 200)` over settled legs from dates strictly before the slate, by class and by ask band (0.75–0.85, 0.85–0.90, 0.90–0.93, 0.93–0.96). If a calibrated model p is logged, also cap at it. Never above the ask. |
| F4 | `k_leg`, `k_player`, `k_game` | Tickets of the slate, placed or planned, by any placer including manual tickets, that hold the leg / any leg of the player / any leg of the game. |
| F5 | `usd_leg`, `usd_player`, `usd_game` | All-in dollars of those tickets. |
| F6 | `ask_first_use`, `ask_drift` | Ask when the leg first went onto a placed ticket of the slate, and current ask minus that. |
| F7 | `ov(A,B)`, `ov_share(A,B)` | `Σ w` over legs on both tickets; divided by the smaller of the two tickets' needs. |
| F8 | `p_any`, `sum_q`, `p_any_ratio` | Chance at least one ticket of the slate ladder cashes, by inclusion–exclusion over tickets using `p_hat`; the sum of the tickets' own chances; their ratio. |
| F9 | `sport_share(t, sport)`, `game_share(t, game)` | Share of ticket t's log price from that sport or game. |
| F10 | `pool_nats` | `Σ w` over vetted candidates after the family rule (5.4, L3), at most two per player. |

Offsets as of the last fold [M]: `yes_prot` about −4.8 pp after shrinkage (raw −6.5); `no` 0.0; plain YES +0.4 raw, used as 0; band 0.93–0.96 about −1.7; 0.90–0.93 about −0.7; 0.85–0.90 about −0.1; 0.75–0.85 about −0.6.

### 5.3 Hard checks (a failing leg is not a candidate)

| # | Check |
|---|---|
| C0 | Sport is one of the six. |
| C1 | Protected Picks is enabled on the ticket. Every YES player prop is on a `*PROT` series. |
| C2 | The game has not started; the leg's slate is the wave's slate. |
| C3 | BP-87 NO-leg gate and BP-88 booster rules pass, read from production at run time [R]. |
| C4 | The ask is fresh (F1) and below 0.97. |
| C5 | Drift: a leg already on a placed ticket of the slate is not reused if `ask_drift ≤ −0.03` [H]. Evidence: one case, Dec 26. |

### 5.4 Caps

| # | Cap | Value | Basis |
|---|---|---|---|
| L1 | Tickets per NO leg, per slate | 1 | BP-87, live [R] |
| L2 | Tickets per YES leg, per slate, all waves and placers | 2, and `usd_leg ≤ 2 ×` the largest single ladder stake ($10 at $5) | §2.2, §2.4, §3.3 |
| L3 | Rungs per family per slate | 1: the safer rung (YES: the lowest threshold with ask in band; NO: the highest threshold in band) | §4.4, CLA-087 §6.2 |
| P1 | Tickets per player, per slate, YES and NO together | 2, `usd_player ≤ $10` at $5; a NO-ceiling player: 1 | Run A: leg cap alone left 3.26 of 4 tickets on one player |
| P2 | Legs per player on one ticket | 2, different stats, both `yes_prot`; a NO-ceiling player has no other leg on the ticket | Same-player dependence +0.17 to +0.26 [R]; capacity [H] |
| O1 | `ov_share(A,B)` for every pair of ladder tickets on the slate | ≤ 1/3 | §3.3 [H for the exact value] |
| G1 | Legs per game on a ticket | No cap (owner rule, gate Rule 7 [R]). Warn when `game_share > 0.35` and the slate has four or more games | |
| S1 | `sport_share` on a ticket | ≤ 0.70 when two or more sports each supply at least 20% of `pool_nats` [H] | Class-error insurance; not outcome correlation |
| K1 | Contradiction | No leg whose family is held on the opposite side by another ticket of the slate | Existing guard [R] |

- Caps count placed and planned tickets across every wave of the slate. A cap that sees one wave does not hold; Dec 26 is the example.
- Caps are never relaxed to fill a ticket.
- Blaine's manual tickets count toward `k` and dollars. The engine cannot size them; it can only refuse to add its own tickets on top.

### 5.5 The switch rule

- **X1.** When the safer rung of a family fails L1, L2 or P1, the engine closes that **player** for the remaining tickets and takes the next candidate in order whose `player_key` differs. For team lines it takes the next candidate whose `game_key` differs.
- **X2.** It never proposes a tighter rung of the capped family, on this ticket or another.
- **X3.** If no other player qualifies, the slot stays empty. If the ticket then misses its price target, the ticket is not built (6.3). Reason `no_switch_candidate` is logged.

### 5.6 Order of candidates

1. `p_hat` rounded to whole points, descending.
2. Exposure headroom: fewer slate tickets already on the player, then on the game.
3. Sport balance: the sport with the lowest current `sport_share` on the ticket being filled.
4. Ticker, ascending.

No EV, edge or payout term enters the order. Ties are broken toward spreading, and the same inputs give the same output.

### 5.7 Dabble

Every slip has exactly 16 legs. The same controls apply with slips in place of tickets:

- A leg on at most 2 slips per date; a player on at most 2 slips.
- Any two slips share at most 5 of 16 legs (31%).
- One rung per family per date. When a rung is capped, switch player.
- If 16 legs cannot be found under the caps, the slip is not built. Never 15 legs, never a tighter rung.
- Dollars on one leg: at most two slip stakes.

This is [H] for Dabble. The measured basis is the reuse count in §2.6; I ran no Dabble replay.

---

## 6. Allocation algorithm in dollars

### 6.1 Inputs

- `W`: dollars for the wave. Default $20, four rungs at $5.
- `rungs`: `[100, 250, 500, 1000]` with price targets. Default targets are the CLA-080 caps. In production the target for each rung is the highest product of asks at which the live quote still delivers the multiple; CLA-080 measured the quote at about $0.0006 above the product on Dec 26, which raises the needs to about 4.74, 5.78, 6.73 and 8.11 [R]. The algorithm takes the targets as input.
- `candidates`: vetted legs with the keys and features of section 5.
- `ledger`: every ticket already placed or planned on the slate, any placer.

### 6.2 Stakes and contracts

| Rung | Price cap | All-in cost per contract | Stake | Contracts | Pays | Need (log price) |
|---|---|---|---|---|---|---|
| 100x | $0.0093 | $0.0100 | $5.00 | 500 | $500 | 4.68 |
| 250x | $0.0037 | $0.0040 | $5.00 | 1,250 | $1,250 | 5.60 |
| 500x | $0.0018 | $0.0020 | $5.00 | 2,500 | $2,500 | 6.32 |
| 1000x | $0.0009 | $0.0010 | $5.00 | 5,000 | $5,000 | 7.01 |

Contracts = stake ÷ all-in cost, where all-in cost = `P × (1 + 0.07 × (1 − P))` rounded up to $0.0001 [R, CLA-080].

Dollar bounds that follow from the caps at 4 × $5:

| Event | Most it can cost |
|---|---|
| One NO leg misses | $5 |
| One YES leg misses | $10 |
| One player has a bad night | $10 |
| Compare: Dec 26 evening, one YES leg | $19.35 |

### 6.3 Procedure

```
allocate_wave(W, rungs, targets, candidates, ledger):
    C = [c for c in candidates if hard_checks(c)]                 # C0..C5
    C = one_safer_rung_per_family(C, ledger)                      # L3
    attach p_hat, w to each c                                     # F2, F3
    stake = W / len(rungs)                                        # flat; see 6.5

    for R in [4, 3, 2, 1]:                                        # rung activation
        active = rungs[:R]                                        # lowest multiples first
        plan = fill(active, targets, C, ledger, stake)
        if every ticket in plan reached its target:
            return plan, unspent = W - R * stake
    return NO_WAVE, unspent = W

fill(active, targets, C, ledger, stake):
    need[t] = -ln(targets[t]); tickets[t] = []
    state = copy of ledger exposure (k_leg, k_player, usd_leg, usd_player, ov)
    repeat until no ticket has need > 0 or no candidate is placeable:
        t1 = open ticket with the largest need[t] / L[t]; ties to the lower multiple
        c  = first candidate in order(5.6, for t1) that passes
             L1, L2, P1, P2, S1, K1 on t1
        if none: mark t1 short (no_switch_candidate); continue
        place c on t1
        t2 = next open ticket, by the same priority, such that
             c passes L1, L2, P1, P2, S1, K1 on t2  and
             ov(t1, t2) + w_c <= (1/3) * min(L[t1], L[t2])        # O1
        if t2 exists: place c on t2; ov(t1, t2) += w_c
        update need, k, usd
    return tickets
```

- A NO leg is never placed on a second ticket (L1), so `t2` applies to YES legs only.
- The fill is deterministic.
- Tickets are filled evenly, so the best legs are spread across rungs, with ties going to the 100x.
- If a rung is dropped, its dollars are **not** moved to the remaining rungs. That keeps the dollar bounds in 6.2 true.
- After the plan is fixed, each ticket goes through the existing quote loop and pre-placement gate unchanged. If a quote fails, the ticket is dropped and the others stand; the caps were computed on the full plan, so dropping a ticket cannot break one.

### 6.4 Worked cases

**Thin slate (Dec 26 evening pool, 5 games, 54 players, 8.74 units of distinct log price, 7.03 at two legs per player) [M inputs, C outcome].**

| | As placed | Under this spec |
|---|---|---|
| Tickets | 100x, 250x, 500x, 1000x | 100x |
| Dollars spent | $19.35 | $5 |
| Dollars unspent | — | $15 |
| Legs on every ticket | 63 | n/a |
| Chance of any cash, at asks | 0.62% | 0.6% to 0.9% (one 100x ticket; 0.93% at the price cap, less if the product runs past it as it did on Dec 26) |
| Cost of the Quickley miss | $19.35 | $5, if that leg were on the ticket |
| Largest payout available | $5,000 | $500 |

Two rungs need 8.72; the pool has 7.03 at two legs per player and 8.74 only by allowing up to four legs per player. The honest reading: this slate offered one bet. The spec buys it once.

**Deep slate (Dec 22 `LOCK` pool, 18 games across sports, 101 players, 17.55 units at one leg per player) [M inputs, C outcome].** All four rungs fit (13.09 needed). $20 spent, no leg on more than two tickets, no pair of tickets sharing more than a third. Chance of any cash at rung prices about 1.5% against 0.9% nested.

### 6.5 Stake shape

Flat stakes are the default because that is the standing ladder. One alternative for the owner (decision D3):

| Rung | Flat | Pays | Tilted | Pays |
|---|---|---|---|---|
| 100x | $5 | $500 | $8 | $800 |
| 250x | $5 | $1,250 | $6 | $1,500 |
| 500x | $5 | $2,500 | $4 | $2,000 |
| 1000x | $5 | $5,000 | $2 | $2,000 |
| Dollar-weighted chance of a cash, at rung prices | 0.39% | | 0.53% | |

With tilted stakes the $10 leg cap decides who may share: 100x with 1000x ($10) and 250x with 500x ($10) are allowed; 100x with 250x ($14) is not. That is the pairing section 3.3 prefers. The tilt puts more dollars on the rungs most likely to cash and gives up the $5,000 top prize. It is [H]; nothing in the data chooses between the two.

---

## 7. Prototype

`CLA-101_scripts/ladder_allocator.py` implements sections 5 and 6: keys, `p_hat`, hard checks, the family rule, the rung-activation loop, the balanced fill with every cap, contract sizing, and the exposure report (`p_any` by inclusion–exclusion). It reads JSON files and writes JSON. It imports nothing from production and opens no database or network connection.

**It has not been run.** Python is refused in this runner, so the file is unverified code. A simpler version of the same fill was run in `jq` for Run B of section 4.5: one candidate leg per player, rung activation off, S1 off, each candidate considered once in ask order. The prototype differs in two ways: it breaks ties by exposure headroom, and it may come back to a leg that sits on one ticket and place it on a second. It should therefore fill at least as many slates as the `jq` run, not the identical legs. Before any use, run it on the replay pool with `--replay` and check against the `jq` figures in `CLA-101_scripts/README.md`: 11 of 19 slates with all four rungs at target, about 3,300 ticket-leg rows and 1,800 distinct legs on those slates, no leg on more than two tickets, no pair above one third.

---

## 8. Shadow output schema

One JSONL file per slate, `shadow/cla101/<slate>.jsonl`, append-only. Four row types.

```json
{"row": "wave", "schema": "cla101.v1", "slate": "2026-12-27", "wave_id": "D27A", "ts_pt": "2026-12-27T14:02:11-08:00",
 "W_usd": 20.0, "stake_shape": "flat", "rungs_requested": [100, 250, 500, 1000], "rungs_built": [100, 250],
 "unspent_usd": 10.0, "reason_short": "capacity",
 "pool": {"candidates": 212, "after_checks": 148, "families": 131, "players": 77, "games": 9,
          "pool_nats": 9.4, "by_sport": {"nba": 0.71, "nhl": 0.29}},
 "p_any": 0.0121, "sum_q": 0.0124, "p_any_ratio": 0.976,
 "max_k_leg": 2, "max_usd_leg": 10.0, "max_k_player": 2, "max_usd_player": 10.0, "max_ov_share": 0.31,
 "offsets": {"yes_prot": -0.048, "band_93_96": -0.017, "fit_through": "2026-12-26", "n_legs": 7748},
 "control": {"builder": "production", "rungs_built": [100, 250, 500, 1000], "p_any": 0.0062, "sum_q": 0.0076,
             "max_k_leg": 4, "max_usd_leg": 19.35, "core_legs": 63}}

{"row": "ticket", "wave_id": "D27A", "ticket_id": "D27A_100", "rung": 100, "target_price": 0.0093,
 "stake_usd": 5.0, "contracts": 500, "pays_usd": 500.0, "n_legs": 41, "ask_product": 0.00921,
 "p_hat_product": 0.0061, "protected_picks": true, "sport_share": {"nba": 0.68, "nhl": 0.32},
 "max_game_share": 0.22, "max_legs_per_player": 2, "status": "planned"}

{"row": "leg", "wave_id": "D27A", "ticket_id": "D27A_100", "leg_key": "KXNBAREBPROT-26DEC27...-2|yes",
 "family_key": "...|NBAREB|yes", "player_key": "...", "game_key": "26DEC27...", "sport": "nba", "cls": "yes_prot",
 "ask": 0.92, "ask_ts": "2026-12-27T14:01:40-08:00", "p_hat": 0.872, "w": 0.0834,
 "k_leg_after": 2, "usd_leg_after": 10.0, "k_player_after": 2, "usd_player_after": 10.0,
 "ask_first_use": 0.92, "ask_drift": 0.0, "also_on": ["D27A_250"]}

{"row": "skip", "wave_id": "D27A", "ticket_id": "D27A_100", "leg_key": "...", "reason": "P1_player_cap",
 "switched_to_player": "...", "tighter_rung_available": true, "tighter_rung_used": false}

{"row": "settle", "slate": "2026-12-27", "leg_key": "...", "result": "hit", "void": false,
 "settled_ts": "2026-12-28T06:10:00-08:00"}
```

- `control` records the production builder's plan for the same wave so the two can be compared on identical pools.
- `settle` rows are written for every vetted candidate, selected or not, so calibration is not limited to chosen legs.
- `skip.reason` is one of: `C0_scope`, `C1_protection`, `C2_started`, `C3_gate`, `C4_ask`, `C5_drift`, `L1_no_leg`, `L2_yes_leg`, `L3_family`, `P1_player_cap`, `P2_player_on_ticket`, `O1_overlap`, `S1_sport`, `K1_contradiction`, `no_switch_candidate`.

---

## 9. Promotion criteria

Winning tickets cannot promote this. Detecting a 20% edge at 500x takes about 82,000 tickets [R, CLA-036 §4.4]. Promotion rests on structure, calibration and feasibility.

**Stage 0 → 1: shadow only, beside the production builder.** At least 14 slates and 30 waves.

| # | Criterion | Pass when |
|---|---|---|
| S1 | Cap compliance | 100% of shadow waves have `max_k_leg ≤ 2`, `max_k_player ≤ 2`, `max_ov_share ≤ 1/3`, zero NO legs on two tickets, zero tighter-rung uses |
| S2 | Standing rules | 100% of shadow tickets have `protected_picks: true`, every YES player prop on `*PROT`, all sports in the six |
| S3 | Calibration of `p_hat` | On at least 1,500 distinct settled shadow legs: Brier(`p_hat`) ≤ Brier(ask) + 0.0005, and hit − `p_hat` has a date-clustered 90% lower bound of at least −2.0 pp |
| S4 | Any-win ratio | `p_any_ratio ≥ 0.90` on every shadow wave with two or more rungs, and above the control's ratio on at least 80% of waves |
| S5 | Loss alignment | Tickets broken by the wave's most-shared missed leg: shadow mean ≤ 2.0, and below control on a paired sign test across slates at p < 0.05 |
| S6 | Leg quality | Mean `p_hat` of shadow ticket legs within 1.5 pp of control's, and settled hit rate within 2.0 pp, date-clustered |
| S7 | Feasibility | At least one rung built on 90% of slates where the control built any; the distribution of rungs built is reported to the owner |

**Stage 1 → 2: the caps go live as a pre-placement check on the production builder; stakes unchanged.** Needs S1–S7 and decisions D1–D3. Run for at least 14 further slates. Keep if S1 holds on placed tickets at 100% and no ticket was placed through a relaxed cap.

**Stage 2 → 3: the allocator builds the ladder.** Needs Stage 2 plus S3 on at least 3,000 legs and 30 dates.

**Demotion, checked daily.** Back one stage if: any placed ticket breaches a cap; hit − `p_hat` lower bound falls below −3.0 pp over the trailing 1,000 legs; or two consecutive slates produce `NO_WAVE` while the control built two or more rungs and the owner has not accepted that under D1.

No stage raises stakes. Stake tiers stay with CLA-036.

---

## 10. Decisions for the owner

| # | Decision | Recommendation |
|---|---|---|
| D1 | On a thin slate, build fewer rungs and leave the dollars in cash, or build all four on a shared core | Fewer rungs. On Dec 26 evening the three extra rungs cost $14.38 and added no chance of a cash. If the larger prize on a shared core is wanted, book it as one bet with an escalator, not as four chances |
| D2 | Tickets per YES leg: 2, or 1 | 2. It cuts the legs needed by 45% (157 against 286 at 0.92) and loses almost none of the any-win chance (1.53% against 1.56%) |
| D3 | Flat $5 stakes, or the $8/$6/$4/$2 tilt | Owner preference; flat is the standing ladder |
| D4 | Legs per player on a ticket: 2, or 1 | 2 for `*PROT` YES. At 1 the Dec 26 pools hold 3.5–4.6 units, below even one 100x rung |
| D5 | Shared price between two tickets: one third, or one half | One third. At one half two rungs need 7.94 units, which still exceeds the 7.03–7.59 the Dec 26 pools held at two legs per player |
| D6 | Whether the Dec 26 GB-141 and GB-144 waves went through the pre-placement gate | Needs a check by whoever owns those executors. The hard cap of 2 did not hold |

---

## 11. Not verified, and risks

- **The prototype has not run.** See section 7.
- **Dec 26 is partly graded.** Its overlap figures are structural and final; its miss counts are as of about 8 PM PT.
- **The `*PROT` gap rests on three large dates** and on asks as logged. It is large enough to matter for 60-to-120-leg tickets: at 81.0% against 87.6c per leg, a 64-leg ticket has well under 1% of its price-implied chance. That belongs to the `*PROT` pricing briefs; here it only sets `p_hat`.
- **Replay pool is NBA and NHL props.** Capacity on football and college slates is not measured.
- **Thresholds marked [H]** (one third, 0.70 sport share, 3-cent drift, two legs per player) are design values. None was tuned on outcomes, and none has an out-of-sample test.
- **Wave definition by tag family** misses waves whose tags do not share a prefix, and treats same-family tickets placed hours apart as one wave. The slate-level table does not depend on it.
- **Different wave sets in Run B.** Policies are compared on the slates each could fill, not on identical slates.
- **Line numbers** in `preplacement_gate.py` are as read at 8:20 PM PT on Dec 26. Other agents edit that file during the day.
- **This report does not show that diversified ladders win more.** It shows they lose less together, cost the same, and are not built from worse-priced legs.
