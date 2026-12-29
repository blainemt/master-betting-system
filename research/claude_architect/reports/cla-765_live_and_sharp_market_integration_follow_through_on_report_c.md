# CLA-765 — Live and sharp-market integration: follow-through on CLA-738 (failure-mode review of CLA-708 / CLA-674 / CLA-650 "Not found"), pass 2

Claude Architect, worker 8 · 2026-12-28, 09:40 to about 10:20 AM PT · research, spec and prototype only. No bets, no RFQs, no production edits, no daemon restarts, no commits. The research-only hold of Dec 27 applies.

**What this pass adds to CLA-738.** CLA-738 found three things:
- R96 (\*PROT YES under 96¢) is the only rule that rescues tickets beyond a random-drop placebo.
- Ladders die on **one contract shared across many tickets** (its W1 rule).
- The S708-1 teammate-news shortfall is concentrated in AST/PTS floors (its tag S738-1), but that cell was null in walk-forward.

None of these was tied to **time**: when each wave was placed, what the quote did between waves, how old our injury feed was, or where the game clock stood. This pass adds those clocks, using only pre-placement information:

1. **Wave timing.** A contract on 6+ tickets is placed over a median **153 minutes**. Contracts re-bought after their price **rose** 2¢+ since the first wave hit **9.1 pp under the later price**. A parameter-free **price-memory** rule handles this.
2. **Steam coverage.** The tracker holds **no** 60-minute quote path for any \*PROT, tail-total or alt-spread leg, so G8 steam is blind exactly where R96 refills happen.
3. **Injury-news timing.** The whole S738-1 shortfall sits on legs where the teammate's Out was **public but not yet in our ESPN snapshot**. On news we had already seen, the cell is null.
4. **In-game state.** The first 20 live minutes are the bad window for sub-96¢ \*PROT and alt-spread NO. This supports CLA-738's GSU + 20 min margin and the refill ordering.
5. **Same-player stacks.** A player's two YES series co-miss **1.7×** more often than independence predicts (game-clustered z 2.6). With entity-level reuse, a single player sat on up to 28 of 38 tickets on one slate.
6. **A spec.** It adds `cla765.live_wave_gate.v1` (L1–L5 leg checks) and `cla765.wave_audit.v2` (W1E, W3, price memory). The jq stage was executed on 277 historical tickets. The Python port was not executed.

**Holdout.** Outcomes come only from placed legs on games Dec 3–26 (`CLA-650_scripts/j650.jsonl`). The Dec 26–28 pool shadow (`CLA-708_scripts/shadow_v3_pools.jsonl`) was read for supply counts only. No Dec 27+ outcome, settlement or fill row was opened.

**Method.** Python needed approval in this runner, so every number comes from an inline one-line `jq` program; bodies and filters are in `CLA-765_scripts/README.md`.
- Residual = hit − price, where the price `p2` is the placer mid, then the ask, then the tracker mid.
- "Contract-first" counts each slate-contract once, at its first placement. SEs are clustered by game.
- NCAAB is excluded from every leg cell that informs a live rule, and appears only in historical ticket replays (where G0n removes it).
- Stakes are in dollars.

---

## 1. Executive summary

1. **Shared legs are bought across waves hours apart, and re-buying after a price rise hurts.**
   - Contracts on 6+ tickets span a median 153 min from first to last placement (3–5 tickets: 29 min; 2 tickets: 12 min).
   - Among re-placed contracts, those whose placer mid **rose ≥ 2¢** after the first wave hit **80.0% against a later price that implied ~89%: −9.1 pp (SE 5.2; 90 contracts, 43 games)**. For NO ceilings it is −14.3 (SE 5.6, 46 contracts, 21 games). Contracts whose price fell are calibrated to the later price (+1.0); flat ones are +1.6.
   - The walk-forward offset is not significant (ΔBrier +0.0024, SE 0.0057). The **parameter-free price-memory rule** p_leg = min(mid_now, first-wave mid) improves Brier by +0.0043 (SE 0.0039) on risen contracts and +0.0090 (SE 0.0045, z 2.0) on risen NO ceilings, and it can only lower p.
   - It becomes **L4** (shadow): price memory feeds R96, so a \*PROT leg cut below 96¢ by memory is replaced.
2. **Steam cannot gate the legs that matter yet.**
   - The tracker has a 60-minute steam window for 4,200 placed legs. Outside NCAAB, these are only NBA/NHL NO ceilings (2,439) and NBA standard YES props (754). The tail-total and alt-spread windows that do exist are all NCAAB. **Zero** \*PROT legs, and zero non-NCAAB tail-total or alt-spread legs, have one.
   - Where steam exists, a ≥ 3¢ move in either direction is rare (25 of 1,431 NO-ceiling contracts) and not harmful against the placement mid.
   - When the tracker mid sat ≥ 3¢ under the placer mid, legs hit −4.4 against the placer mid but **+4.6 against the tracker mid** (76 contracts, 22 games). The fresher, lower mid is the right price (CLA-645).
   - The live integration needs an Odds API sharp-book poll mapped to these classes. It costs about 4% of the 5M plan at 5-minute cadence (§9.5).
3. **The S738-1 news shortfall is a feed-latency problem, not a selection signal.** This covers NBA \*PROT floors at 85–97¢, contract-first.
   - Teammate news that was **public at placement but not yet in our snapshot**: AST/PTS **60% hit, −29.9 pp (SE 12.2; 15 contracts, 5 games)**.
   - The same cell on news we **already had**: −2.8 (SE 7.3, 37 contracts). REB/3PT: +5.5 (not yet seen) and −1.4 (seen).
   - Our ESPN detection lag (snapshot − public time, 420 events) has a median of 53 min, p75 275 and p90 544. The unseen-news legs had news 30–708 min old at placement.
   - The placement-weighted view does **not** replicate (unseen −3.6, seen −7.0) because of copy inflation, and the sample is 5 games. So this is a mechanism for building the feed, not a probability offset.
   - It becomes **L1** (injury feed ≤ 10 min old, or REQUOTE) and **L2** (a teammate Out first seen < 20 min ago → hold 20 min, matching Kalshi's 10–20 min lag in CLA-114). S738-1 stays rank-only.
4. **In-game clock (contract-first, NCAAB excluded, 3,816 contracts).**
   - Pregame residuals are flat to positive at every lead (−0.4 to +4.3). The first 20 live minutes are −3.0 (SE 2.2); after 20 live minutes, +1.9.
   - Sub-96¢ \*PROT in the first 20 live minutes: **71.7% hit, −14.5 (SE 6.9; 46 contracts, 6 games)**. Alt-spread NO in play: −21.4 (NBA, 12 contracts, 5 games).
   - Tail-total NO is the best refill class at every phase: **66 of 67 contracts at mid ≥ 0.85 hit across NBA, NHL, NFL and NCAAF** (+8 to +12 pp).
   - It becomes **L3**: block \*PROT YES and alt-spread NO in live minutes 0–20 by the corrected clock. In-play 96¢+ \*PROT stays shadow-only, because no graded in-play 96¢+ leg exists.
5. **Same-player YES stacks co-miss (W3).**
   - 372 player-games carried ≥ 2 YES series (74 games). **45 had ≥ 2 series miss against 27.0 expected** under independence at calibrated marginals (z 2.61; 19.2 expected at price).
   - P(second misses | one missed) = 31.5% for two-series player-games, against a ~13% marginal miss rate.
   - Dec 26: B. Ingram AST 2+ (16 tickets) and REB 2+ (13 tickets) both missed.
   - It becomes **W3 / UNSTACK**: one YES series per player-game per ticket; swap the extra for a different player, never a tighter rung. This direction replicates CLA-282 (stacked same-player legs −3.8 pp).
6. **Entity reuse is the real concentration, and supply is what limits fixing it.**
   - Counted per player-game instead of per contract, one player's YES legs sat on **28 of 38** Dec 26 tickets, 18/31 on Dec 21 and 17/23 on Dec 3.
   - W1E fires on 212 of 277 tickets, against 47 for contract-level W1. With a median of 2–6 compliant 96¢+ players per pool, W1E can only be a **soft cap with an audit metric**, not a hard swap.
   - Compliant 96¢+ supply peaks **3–6 h before start** (median 6 distinct non-BLOCK players per pool, against 2 at > 6 h). That is the build window for R96 REPLACE.
7. **No new ticket rescues beyond placebo.**
   - Re-buy-after-rise (RW1), news-in-flight and live 0–20 each rescue 0–1 tickets, matching placebo (0–2.6).
   - The union G708 ∪ R96 ∪ live 0–20 rescues 64 against 43.5. That excess is R96's own (60 against 41.6).
   - These rules improve leg calibration and timing; they do not by themselves make long tickets win.
8. **Promotion: none.** This brief ran 176 looks, **400 cumulative** with CLA-650/674/708/738. The Holm bar is p < 0.000125 (z ≈ 3.7). The best new result, the same-player co-miss at z 2.6, replicates a known direction and does not reach that bar.

---

## 2. Wave timing: shared legs, re-buys and price memory

### 2.1 How long a shared leg stays "in the wave"

Source: `contracts765.jsonl`, 4,644 slate-contracts with a first and a last placer price.

| Distinct tickets on the slate | Contracts | Median minutes first → last placement | Span > 30 min | Price fell ≥ 2¢ | Price rose ≥ 2¢ |
|---|---:|---:|---:|---:|---:|
| 1 | 2,755 | 0 | 0 | – | – |
| 2 | 813 | 12 | 311 | 30 | 30 |
| 3–5 | 816 | 29 | 394 | 35 | 45 |
| 6+ | 260 | **153** | 179 | 21 | 15 |

The contracts that carry a ladder are bought again and again over 2–3 hours, often across the tip. CLA-738's W1 treated a shared leg as one event at one price. In fact each re-buy is a new decision on a quote that may have moved.

### 2.2 Re-placed contracts by price move (vs the **later** price)

| Cell (all sports) | Contracts | Games | Hit % | Residual pp (SE) |
|---|---:|---:|---:|---:|
| Re-placed, flat (\|Δ\| < 2¢) | 1,724 | 245 | 86.6 | +1.6 (1.2) |
| Re-placed, fell ≥ 2¢ | 86 | 41 | 79.1 | +1.0 (5.0) |
| **Re-placed, rose ≥ 2¢** | **90** | **43** | **80.0** | **−9.1 (5.2)** |
| — same, against the **first** price | 90 | 43 | 80.0 | −5.4 (5.2) |
| — NO ceilings | 46 | 21 | 73.9 | −14.3 (5.6) |
| — \*PROT floors | 27 | 14 | 81.5 | −11.0 (11.9) |
| — NBA / NFL / NHL / NCAAB | 67 / 11 / 7 / 5 | | | −11.5 / −3.0 / −14.0 / +16.1 |
| — last placement in play / pregame | 31 / 44 | 13 / 28 | 77.4 / 79.5 | −10.0 (4.7) / −9.8 (8.4) |

By date, 81 of the 85 non-NCAAB risen contracts are Dec 16–26. Dec 16 went 12/17 at a mean later price of 0.888, and Dec 21 went 13/21 at 0.872. The other dates are at or above price.

Leg level (placements), the rise was confirmed by the tracker on 43 of 65 legs that had a tracker quote. Against the tracker mid the residual is still −9.6 (SE 11.3), so this is **not** a stale-placer-quote artefact. The risen legs look like **chasing**: the later wave pays more for a leg after the market moved toward it, and the move overshoots. It is the mirror of CLA-645's steamed-against finding (moves against a leg are absorbed, and the current mid is calibrated). Here the move toward the leg was not fully earned.

### 2.3 Walk-forward and the parameter-free alternative (NCAAB excluded)

| Test | n | Games | Brier before → after | ΔBrier (SE) |
|---|---:|---:|---|---:|
| WF offset, all risen | 81 | 35 | 0.1733 → 0.1709 | +0.0024 (0.0057) |
| WF offset, risen NO ceilings | 42 | 18 | 0.2182 → 0.2129 | +0.0053 (0.0048) |
| WF offset, risen, pregame last placement | 36 | 21 | 0.2063 → 0.2068 | −0.0005 (0.0048) |
| **Price memory** min(pl, pf), all re-placed | 1,627 | 119 | 0.1208 → 0.1205 | +0.00023 (0.00026) |
| Price memory, risen | 85 | 38 | 0.1659 → 0.1616 | +0.0043 (0.0039) |
| **Price memory, risen NO ceilings** | 46 | 21 | 0.2006 → 0.1916 | **+0.0090 (0.0045)** |
| Price memory, risen \*PROT | 27 | 14 | 0.1446 → 0.1401 | +0.0044 (0.0078) |

Price memory has no fitted parameter. It can only lower p, and on the full re-placed population it is neutral to slightly positive, so it cannot hurt calibration where nothing moved. The 2¢ threshold only defines the reporting cell; the rule itself applies to any rise.

**Decision: L4 (shadow).** For every re-placement of a contract on the same slate, set p_leg = min(current mid, mid at the contract's first placement on this slate). Re-run R96 on the memory price: a \*PROT leg whose memory price is under 0.96 goes to REPLACE (switch player). On history, L4 cuts p on 136 of 277 tickets, with a median ticket-probability ratio of 0.931.

---

## 3. Sharp steam: what the tracker can and cannot see

Contract-first, NCAAB excluded, legs with a 60-minute tracker window (`mnow − m60`):

| Class | Contracts | Residual all (SE) | Steam against ≤ −3¢ | Steam toward ≥ +3¢ | Flat |
|---|---:|---:|---|---|---|
| NO ceilings | 1,431 | +1.9 (1.2) | 11, +7.3 (8.2) | 14, +7.1 (7.3) | 1,406, +1.8 (1.2) |
| Other (NBA STD YES props) | 556 | −1.5 (1.6) | 4, −35.4 (28.4) | 4, +14.0 | 548, −1.4 (1.6) |
| \*PROT YES / tail-total NO / alt-spread NO (non-NCAAB) | **0** | – | – | – | – |

All 353 alt-spread NO, 222 tail-total NO, 335 total-floor and 97 game-line legs that do have a steam window are NCAAB.

Other pre-placement quote checks:
- Tracker quote older than 90 min: 803 contracts, +1.3 (SE 1.1), so age alone is not harmful.
- Tracker mid ≥ 3¢ under the placer mid: 76 contracts, 22 games. Against the placer mid, −4.4 (SE 3.9); **against the tracker mid, +4.6 (SE 4.1)**.

**Reading.**
- (a) 60-minute steam ≥ 3¢ occurs on fewer than 2% of the NO ceilings we place, so a steam gate on that class would rarely fire, and when it does it is not harmful.
- (b) Where two of our own quotes disagree, the lower, fresher one is the calibrated price. This repeats CLA-645 and CLA-725 on a new split, and it is why L4 and L5 use the **lower** price.
- (c) The classes that R96 removes and refills (\*PROT, tail-total NO, alt-spread NO) have **no steam evidence at all**. In v3 every such row carries `G8_steam_not_evaluated`. Live sharp-book integration therefore has to come from the Odds API event-odds endpoint (player props, alternate totals, alternate spreads) mapped to the Kalshi ticker, not from the tracker. The cost is in §9.5.

---

## 4. In-game state: the clock, by class

Contract-first, NCAAB excluded, `lead` = minutes from placement to the corrected tip (CLA-641); negative = in play.

| Lead bucket | All: n / residual (SE) | \*PROT < 96¢ | NO ceilings | Alt-spread NO | Tail-total NO |
|---|---|---|---|---|---|
| > 180 min | 1,119 / −0.4 (1.3) | 261 / −2.3 (2.8) | 620 / +0.5 (1.9) | 44 / −7.6 (6.5) | 42 / **+10.4 (3.2)** |
| 60–180 | 1,045 / +1.1 (1.2) | 141 / −4.1 (4.3) | 689 / +2.8 (1.1) | 30 / +4.7 (6.2) | 18 / +4.4 (7.2) |
| 20–60 | 704 / +4.3 (2.2) | 45 / −4.3 (5.7) | 424 / +6.8 (2.9) | 18 / +14.8 (6.4) | 13 / +12.7 (8.4) |
| 0–20 pregame | 353 / +2.4 (2.8) | 25 / +0.6 (5.6) | 235 / +2.2 (3.6) | 7 / +5.9 | 7 / +5.9 |
| **Live 0–20** | 275 / **−3.0 (2.2)** | 46 / **−14.5 (6.9)**, 6 games | 129 / −0.7 (2.5) | 10 / −24.9 (11.6), 2 games | 9 / +16.4 |
| Live > 20 | 320 / +1.9 (2.4) | 19 / +3.7 (2 games) | 132 / −0.4 (3.1) | 18 / +1.9 (13.1) | 33 / +19.1 (6.2) |

96¢+ \*PROT: 9 contracts with a known lead, all hit (60–180 and 0–20 min).

**Reading.**
- Pregame legs placed close to tip are **not** worse; the last pregame hour is the best bucket. CLA-738's GSU + 20 min margin is right for the reason it gave: a raw start clock can label a leg "pregame" when it is in live minutes 0–20, and those minutes are the bad window for sub-96¢ \*PROT and alt-spread NO.
- In play after 20 minutes is neutral.
- Tail-total NO is calibrated or better in every phase.

### 4.1 Refill classes at mid ≥ 0.85 (contract-first, by sport and phase)

| Class \| sport | All: n, hit %, residual (SE) | Pregame | Live |
|---|---|---|---|
| Tail-total NO \| NBA | 48, 97.9, +9.5 (2.1) | 33, +8.8 (3.1) | 12, +12.0 |
| Tail-total NO \| NHL | 12, 100, +8.4 | 6, +8.2 | 1 |
| Tail-total NO \| NFL | 6, 100, +12.2 | 4, +12.1 | 1 |
| NO ceilings \| NBA | 1,246, 91.8, +1.5 (0.9) | 1,041, +2.0 (1.0) | 150, −0.1 (2.5) |
| NO ceilings \| NHL | 380, 90.8, +1.3 (1.9) | 325, +0.8 (2.0) | 13, −4.8 |
| NO ceilings \| NFL | 88, 90.9, +1.3 | 61 (2 games), +3.7 | 26, −4.8 |
| Alt-spread NO \| NBA | 51, 88.2, −0.2 (4.6) | 37, **+6.2 (3.7)** | 12, **−21.4 (11.1)** |
| Alt-spread NO \| NHL | 15, 80.0, −9.6 (12.8) | 7, −31.9 (21.8) | 1 |
| Alt-spread NO \| NFL | 5, 60.0, −28.6 | 3 | 1 |

**Refill order for an R96 REPLACE slot (v3.1 delta):**
1. Tail-total NO, pregame.
2. NO ceilings, pregame.
3. Alt-spread NO, **NBA pregame only**.

Alt-spread NO in play and NHL/NFL alt-spread NO are not refill candidates. Booster vetting rules (goalies, xG, referees for NHL tail totals) still apply. MLB and NCAAF have no placed refill legs in the window, except one NCAAF tail-total NO.

---

## 5. Injury news timing: what S738-1 actually measured

### 5.1 Decomposition by whether the news was in our feed at placement

NBA \*PROT floors, 85–97¢, contract-first (`j708n.jsonl`). "Seen" (`tmK` true) means our ESPN snapshot had the event at or before placement. "Not yet seen" means the event's public time was before placement but our snapshot caught it later.

| Cell | Contracts | Games | Hit % | Residual pp (SE) |
|---|---:|---:|---:|---:|
| No teammate news | 313 | 32 | 88.8 | −1.2 (1.6) |
| Any teammate news (CLA-708/738) | 135 | 24 | 85.9 | −3.9 (2.7) |
| — seen | 100 | 19 | 88.0 | −2.0 (3.0) |
| — not yet seen | 35 | 9 | 80.0 | −9.7 (6.1) |
| AST/PTS (S738-1), seen | 37 | 13 | 86.5 | −2.8 (7.3) |
| **AST/PTS (S738-1), not yet seen** | **15** | **5** | **60.0** | **−29.9 (12.2)** |
| REB/3PT/other, seen | 63 | 17 | 88.9 | −1.4 (2.4) |
| REB/3PT/other, not yet seen | 20 | 9 | 95.0 | +5.5 (4.9) |
| Opponent news (any) | 143 | 23 | 88.8 | −0.9 (2.8) |

- News age at placement for the not-yet-seen legs ranged from 30 to 708 min (median ~101). They come from Dec 21 (25), Dec 22 (5) and Dec 25 (5).
- **Placement-weighted re-check:** not yet seen, 120 legs / 9 games, −3.6 (SE 6.9); seen, 386 legs / 21 games, −7.0 (SE 4.3). This view does not replicate the contract-level split. Repeated placements of a few seen-news floors on Dec 21–23 dominate it (copy inflation, CLA-715/746).
- The quote-absorption test (`tmAbs`: did any tracker quote follow the news?) is **impossible**: the tracker holds no \*PROT quotes, so `tmAbs` is null on all 135 contracts.

**Reading.**
- On news we had already seen, the mid was calibrated (−2.0, SE 3.0). That agrees with CLA-645/672: by the time we see news, the market has priced it.
- What remains is a **latency** problem: our ESPN detection lag has a median of 53 min (420 events; p90 544 min), and CLA-708 measured 128 min on the 309 events with a note time.
- The contract-level −29.9 is on 5 games and does not survive the placement-weighted view. It is therefore not a probability offset. It is an argument for a faster injury feed, and for **holding** a \*PROT leg briefly after a fresh teammate Out instead of re-ranking it.

### 5.2 Rules

- **L1 — injury feed freshness.** For every YES player leg in NBA, NHL or NFL: `inj_feed_age_min = t_place − last successful injury poll for that team`. Above 10 min (NBA/NHL) or 15 min (NFL) → REQUOTE (re-poll, then re-evaluate). If the feed is missing → REQUOTE. This is CLA-708's G12 hook made concrete: it fires only once a ≤ 5-minute poller exists.
- **L2 — news in flight.** For a \*PROT YES leg, if a teammate's Out/Doubtful was **first seen by us** less than 20 min ago → REQUOTE, and wait until the event is ≥ 20 min old and the Kalshi mid has been re-read. After the hold, the leg is evaluated at the current mid, with S708-1/S738-1 as tie-breaks only.
- **S738-1** stays rank-only, now logged with `news_seen_age_min`, so the forward test can split seen and not-yet-seen news correctly.

---

## 6. Same-player YES stacks and entity reuse

### 6.1 Co-miss test

Method: YES player props, NCAAB excluded, contract-first per slate, safest rung per series, player-games with ≥ 2 distinct series. Expected P(≥ 2 misses) is a Poisson-binomial over leg probabilities, either at price or at calibrated marginals (price − 2.9 pp, the observed shortfall of these legs).

| Set | Player-games | Observed ≥ 2 series missed | Expected at price | Expected calibrated |
|---|---:|---:|---:|---:|
| All (NBA 340, NFL 32) | 372 (74 games, 1,061 legs) | **45** | 19.2 | **27.0** (z 2.61, game-clustered) |
| \*PROT only | 132 | 19 | – | 7.4 |
| NBA | 340 | 39 | 17.9 | – |
| NFL | 32 | 6 | 1.3 | – |
| Dec 3–15 / Dec 16–26 | 57 / 315 | 3 / 42 | 1.6 / 17.6 | – |

- For two-series player-games, P(second misses | at least one missed) = 31.5%.
- Mechanism: the player's minutes and in-game exit risk are shared across stats. Dec 26 is an example: Ingram AST 2+ and REB 2+ both missed, on 16 and 13 tickets.
- The live in-game signal for this (minutes pace, in-game injury) would only help an in-play wave or a cash-out, and live auto-cash-out stays locked off. So the pregame rule is structural.

**W3 / UNSTACK.** At most one YES series per player-game per ticket. Keep the highest-mid (safest) series. Replace the others with a PASS leg of the same class from a **different** player-game entity at equal or higher mid; never a tighter rung on the same player. If no candidate exists, drop the leg and log `w3_unresolved`.

On history, 91 of 277 tickets had a stack (0 of the 4 winners), and 37 tickets lost on a same-player co-miss, across 7 slates.

### 6.2 Entity reuse (W1E)

Counting reuse per player-game (any YES series) instead of per contract:

| Slate | Tickets | Most tickets carrying one player-game's YES legs |
|---|---:|---:|
| Dec 3 | 23 | 17 |
| Dec 11 | 13 | 11 |
| Dec 21 | 31 | 18 |
| Dec 23 | 27 | 15 |
| Dec 25 | 25 | 15 |
| Dec 26 | 38 | **28** |

- W1E (max entity reuse ≥ max(3, ⌈|S|/2⌉)) is true on 212 of 277 tickets; contract-level W1 is true on 47.
- 27 of the 38 one- and two-miss tickets lost **only** on entities that sat on ≥ 3 tickets.
- With median compliant 96¢+ supply of 2–6 players per pool (§7), a hard W1E cannot be met on most slates.
- **Decision:** W1E is an **audit metric with a soft cap**. The builder prefers a different player-game when an equal-mid candidate exists, logs `w1e_unresolved` otherwise, and never lowers a rung or raises p to satisfy it. It does not count toward the hit-rate promotion bar (it is a variance rule, as CLA-738 set out for W1).

---

## 7. When to build: 96¢+ \*PROT supply by minutes to start

Source: pools at delay 0, YES \*PROT rows at mid 0.96–0.99, NCAAB excluded, from 88 pool builds of Dec 26–28 (metadata only).

| Minutes to start | Pools | Rows 96–99¢ | Non-BLOCK | Median distinct non-BLOCK players per pool | S708-1 share | Ask − bid > 2¢ |
|---|---:|---:|---:|---:|---:|---:|
| > 6 h | 83 | 124 | 124 | 2 | 41.9% | 121 |
| 3–6 h | 31 | 144 | 144 | **6** | 43.1% | 144 |
| 1–3 h | 35 | 109 | 109 | 4 | 46.8% | 93 |
| 20–60 min | 25 | 63 | 49 | 3 | 49.2% | 47 |
| 0–20 min | 16 | 26 | 26 | 5 | 46.2% | 20 |
| Started | 54 | 383 | 281 | 4 | 10.2% | 239 |

- Per-pool medians are over pools that have at least one such row.
- Most 96¢+ \*PROT quotes are 3–6¢ wide. The 29 placed 96¢+ \*PROT contracts were 1–6¢ wide and **all hit** (TIGHT 7, OUT_OF_BAND 18, NO_FILL_ROW 4). So width is not a veto at 96¢+, consistent with CLA-702.
- **Build timing:** run R96 REPLACE in the **3–6 h window**, after the first injury reports. Re-run L1/L2 at each wave, and stop adding \*PROT legs inside the 20 minutes before the corrected tip unless L1 is fresh.
- In-play 96¢+ \*PROT rows are plentiful (281 non-BLOCK) but have no graded outcomes, so they stay shadow-only (L3 note).

---

## 8. Ticket-level counterfactual (all 277 tickets, random-drop placebo as in CLA-738)

| Rule set | Tickets flagged | Legs dropped | Misses dropped | Rescued | Placebo | Winners touched |
|---|---:|---:|---:|---:|---:|---:|
| RW1 (re-placed after ≥ 2¢ rise) | 67 | 172 | 39 | 0 | 0.0 | 1 |
| RW1, pregame only | 38 | 80 | 20 | 0 | 0.0 | 0 |
| Live 0–20 (all classes) | 30 | 463 | 75 | 1 | 0.9 | 0 |
| News not yet seen, \*PROT | 24 | 120 | 20 | 0 | 0.1 | 0 |
| News not yet seen, any class | 63 | 382 | 43 | 0 | 2.6 | 0 |
| R96 (CLA-738 reproduction) | 104 | 2,510 | 417 | 32 | 15.4 | 0 |
| R96 ∪ news not yet seen | 130 | 2,772 | 440 | 33 | 20.5 | 0 |
| G708 ∪ R96 (CLA-738 reproduction) | 254 | 5,071 | 887 | 60 | 41.6 | 1 |
| G708 ∪ R96 ∪ RW1 | 256 | 5,172 | 911 | 61 | 42.3 | 1 |
| G708 ∪ R96 ∪ live 0–20 | 254 | 5,280 | 918 | 64 | 43.5 | 1 |

The new flags remove misses at or above their price shortfall, but every ticket carrying them had other misses (median tickets have 5+). As CLA-738 found, ticket wins come from building shorter, compliant tickets, not from pruning long ones.

Re-running CLA-738's wave audit as v2 on history gives:

| v2 decision | Tickets | Won | Slates | Sole-miss tickets |
|---|---:|---:|---:|---:|
| REBUILD_R96 | 104 | 0 | 6 | 5 |
| DIVERSIFY_W1E | 113 | 4 | 12 | 6 |
| UNSTACK_W3 | 11 | 0 | 4 | 1 |
| OK | 49 | 0 | 10 | 4 |

The 4 winners land in DIVERSIFY_W1E. That is the expected cost of a variance rule (it touches winners at equal mid) and the reason W1E stays soft.

---

## 9. Specification: `cla765.live_wave_gate.v1` + `cla765.wave_audit.v2`

### 9.1 Placement timeline (per wave)

| Time to corrected tip | Action |
|---|---|
| T − 6 h → T − 3 h | Build the pool. Run v3.1 + L1–L5. **R96 REPLACE here** (supply peak). Refill order §4.1. W3 unstack. Wave audit v2. Immutable pre-bet snapshot. |
| Each later wave | Re-read the Kalshi mid for every leg (REQUOTE). Apply L4 price memory against this slate's first-wave mid. L1 feed check. L2 hold. Re-run wave audit v2 across **all** tickets on the slate, including those already placed. |
| T − 20 min → T + 20 min (live minutes 0–20) | No new \*PROT YES or alt-spread NO legs (L3, on the corrected clock with GSU + 20). |
| In play > 20 min | No in-play \*PROT 96¢+ placement (shadow rows only). Other classes follow v3.1. |
| After settlement | Post-mortem fills `y_ticket`, `misses`, `miss_on_shared_ent`, `stack_comiss` and `news_seen_flag` for every leg. |

### 9.2 Feature definitions

- `mid_now`: Kalshi orderbook mid read at t_place (v3 `p_leg` source).
- `first_wave_mid(c, slate)`: the `p_leg` of contract c at its first placement on this slate, from the immutable snapshot ledger. Null if this is the first placement.
- `p_leg_pm = min(mid_now, first_wave_mid)`, or `mid_now` when null.
- `inj_feed_age_min(team) = (t_place − last_successful_poll_utc(team)) / 60`.
- `news_seen_age_min = (t_place − first_seen_utc) / 60` for the newest teammate Out/Doubtful event (≤ 24 h, run not ended ≥ 6 h before). This is from our own poller's `seen_utc`, never the ESPN public time.
- `minutes_live = −minutes_to_start_corrected`, using the Odds API commence time when present, else the Kalshi occurrence − 3 h (CLA-649), with GSU + 20.
- `steam60_book`: change in the sharp-book (Pinnacle, else DK/FD median) devigged probability for the same outcome over 60 min. `steam_age_min` = age of the last book snapshot.
- `entity(leg)`: `game|player` for player props (ticker segments 2 and 3, trailing digits removed), the ticker otherwise.
- `reuse_ent(e, slate)` = distinct tickets on the slate containing any leg of entity e. `n_stack(t)` = entities with ≥ 2 distinct YES series on ticket t.

### 9.3 Rules and thresholds

| Code | Applies to | Condition | Action | Evidence |
|---|---|---|---|---|
| L1 | YES player legs, NBA/NHL/NFL | `inj_feed_age_min` > 10 (NBA/NHL), > 15 (NFL), or missing | REQUOTE (re-poll) | §5; CLA-708 §6 |
| L2 | \*PROT YES | `news_seen_age_min` < 20 | REQUOTE; hold until ≥ 20 min old and mid re-read | §5; CLA-114 |
| L3 | \*PROT YES, alt-spread NO | 0 ≤ `minutes_live` < 20 | BLOCK | §4 |
| L3n | \*PROT YES, mid ≥ 0.96, in play | `minutes_live` ≥ 0 | note: shadow only | §7 |
| L4 | any re-placed contract | `first_wave_mid < mid_now` | `p_leg = first_wave_mid`; re-check R96 → REPLACE if \*PROT < 0.96 | §2 |
| L5 | \*PROT, tail-total, alt-spread, total floors | `steam_age_min` null | note `L5_steam_unobserved_class` | §3 |
| L5s | any class with book data | `steam_age_min` > 10 | note stale | §3 |
| L5a | any class with book data | `steam60_book ≤ −0.03` | note; price at the **current** mid (no extra haircut) | §3; CLA-645 |
| W3 | ticket | `n_stack ≥ 1` | UNSTACK (switch player; never a tighter rung) | §6 |
| W1E | slate | `reuse_ent ≥ max(3, ⌈\|S\|/2⌉)` | soft cap: prefer another player-game at equal mid; log | §6.2 |

Precedence: BLOCK (G0n, G2, G2p, G4n, GSU, L3) > REPLACE (R96, incl. after L4) > REQUOTE (G5, L1, L2) > PASS. Ticket level: REBUILD_R96 > UNSTACK_W3 > DIVERSIFY_W1E > OK. In production W3 is applied before W1E because W3 is the one with a calibration rationale; the historical stage reports W1E first only to match CLA-738's v1 order.

No rule raises p, a rung or a stake. `p_leg` is the mid or lower.

### 9.4 Pseudocode (shadow)

```
pool = prewarm_pool(...)                                    # GET-only
legs = cla708_v31.evaluate_pool(pool, t_place)               # existing gate (CLA-708/738)
for leg in legs:
    ctx = {injury_feed_age_min: poller.age_by_team(t_place),
           teammate_news_first_seen_min: poller.teammate_seen_age(leg, t_place),
           first_wave_mid: snapshot_ledger.first_mid(slate, leg.ticker),
           steam: odds_feed.steam(leg, t_place)}             # None for tracker-blind classes
    leg = live_leg_checks(leg, ctx)                           # cla765_live_wave_gate.py
tickets = builder.build(legs, refill_order=[TAIL_TOTAL_NO_pre, PROP_CEILING_NO_pre, ALT_SPREAD_NO_nba_pre])
tickets = [unstack_w3(t, legs) for t in tickets]
audit = wave_audit_v2(all_legs_on_slate(tickets + already_placed))
write immutable snapshot (legs, audit, ctx); ticket_check(order_request, rows) per ticket
```

### 9.5 Feed requirements and Odds API budget

All of this is arithmetic from the billing rules recorded in `research/FREE_ODDS_SOURCES.md:225-243`; no live call or credit header was checked.
- **Plan and billing.** The 5M plan is $119 per month for 5,000,000 credits. A call costs markets × regions. Props use the single-event endpoint. Additional markets update about once a minute. The documented ceiling is 30 calls/s.
- **Player props and alternates at 5-minute cadence for the 6 h before tip.**
  - Per event: 72 polls × 6 markets × 1 region = 432 credits.
  - NBA with ~8 games is about 3,500 credits per night, and NHL with 4 markets is about 2,300.
  - NFL is about 5,600 per Sunday with 13 games.
  - That totals about **200k credits per month, ~4% of the plan**. Polling every minute is about 1.0M (~20%).
- **Main lines (h2h, spreads, totals).** Use the per-sport endpoint, which covers all events in one call: 3 credits per call. At 1-minute cadence for 12 h on 4 sports, that is about 260k per month.
- **Injury poller (L1/L2).** Use ESPN team injury endpoints every ≤ 5 min. They are free, and the poller writes `(team, player, tier, e, seen_utc)`. **The Odds API carries no injury news**, so its sharp move is the proxy for news we have not yet seen.
- **Placement.** Production changes sit under `research/live_snipe/`, and every one of them needs Blaine's yes.

### 9.6 Shadow output schema

Leg rows keep `cla708.found_live.v3` plus the CLA-738 `v31` block, and add:

```
"live765": {"schema": "cla765.live_leg.v1",
            "inj_feed_age_min": float|null, "news_seen_age_min": float|null,
            "minutes_live": float|null, "first_wave_mid": float|null, "p_leg_pm": float,
            "steam60_book": float|null, "steam_age_min": float|null, "steam_book": str|null,
            "blocks": [str], "holds": [str], "notes": [str]}
```

Ticket rows:

```
{"schema": "cla765.wave_audit.v2", "slate": "YYYY-MM-DD", "wave_label": str|null, "ticket": str, "tag": str,
 "n_legs": int, "n_tickets_slate": int, "n_r96": int, "max_reuse": int, "max_reuse_ent": int, "top_ent": str,
 "n_stack": int, "n_pm_cut": int, "p_ticket_mid": float|null, "p_ticket_pm": float|null,
 "r96": bool, "w1e": bool, "w3": bool, "decision": "REBUILD_R96"|"UNSTACK_W3"|"DIVERSIFY_W1E"|"OK",
 "swaps": [{"from": str, "to": str, "rule": "R96"|"W3"|"W1E", "mid_from": float, "mid_to": float}],
 "y_ticket": null, "misses": null, "miss_on_shared_ent": null, "stack_comiss": null, "n_news_in_flight": null}
```

`n_news_in_flight` is a post-mortem field only. It needs the later snapshot, so it must never feed a pre-bet decision.

Reference implementations:
- `CLA-765_scripts/stage_wave_v2.jq` (executed on history → `wave_audit_v2_hist.jsonl`);
- `CLA-765_scripts/cla765_live_wave_gate.py` (`live_leg_checks`, `wave_audit_v2`, `unstack_w3`; **not executed**; its `__main__` asserts the stack and R96 cases).

---

## 10. Promotion criteria and multiple testing

**Ledger** (`CLA-765_scripts/multiple_testing_ledger.jsonl`): 176 looks in 10 families, **400 cumulative** with CLA-650 (69), CLA-674 (53), CLA-708 (52) and CLA-738 (50). The Holm threshold at the cumulative count is p < 0.000125. Best results:
- same-player co-miss, z 2.61;
- price memory on risen NO ceilings, ΔBrier z 2.0;
- \*PROT < 96¢ in live minutes 0–20, z ≈ 2.1;
- AST/PTS news not yet seen, z ≈ 2.4 on 5 games.

**0 promotions.**

Shadow criteria (3 live slates minimum, Blaine's yes before any live use):
- **L4 price memory:** across ≥ 200 re-placed contracts, ΔBrier(min(mid, first-wave mid) vs mid) ≥ 0 with game-clustered z ≥ 0. Because the rule can only lower p, it is retired only if it is **worse** than the mid at z ≤ −2. It changes p, so it needs Blaine's yes.
- **L1/L2:** first build the poller and log `seen_utc`. Success means the share of placed \*PROT legs with news not yet seen falls to ~0. Over ≥ 300 forward \*PROT contracts, the seen-news cell should stay within ±3 pp of the mid. No hit-rate t-stat is claimed for a latency rule.
- **L3:** over ≥ 100 forward legs in live minutes 0–20 (any class, shadow-graded), the residual against the mid stays negative. If the 0–20 live cell for \*PROT and alt-spread NO is ≥ 0 at n ≥ 100, drop the block.
- **W3:** over ≥ 150 forward player-games with ≥ 2 YES series (shadow), co-miss observed/expected ≥ 1.3 keeps the rule. Promoting it from soft to hard in the builder needs Blaine's yes.
- **Probability offsets** (S708-1, S738-1, RW1 offset): not proposed. If ever proposed, the standing bar applies: paper test on single contracts, forward walk-forward after Backtest 05 opens Dec 27+, ΔBrier > 0 at game-clustered t ≥ 3.0, ≥ 300 contracts and 40 games, Holm on the cumulative ledger, Blaine's sign-off.

---

## 11. Impact on winning each parlay leg

| Lane | Effect |
|---|---|
| Protected star floors (\*PROT YES) | Keep ≥ 96¢ (R96). Build them 3–6 h out, when supply is 3× the > 6 h level. Never add them in live minutes 0–20. Re-read and memory-price them on every later wave, which can push a reused leg under 96¢ → switch player. One YES series per player per ticket (W3). Hold 20 min after a teammate Out we have just seen (L2). |
| Right-tail breakouts | No new test. A rising NO-ceiling price between waves is the strongest chase signal (−14.3 pp vs the later price), so L4 is the guard on ceilings bought in later waves. |
| Independent extreme tail-total / spread boosters | Tail-total NO is the first refill class (66/67 at mid ≥ 0.85, every phase). Alt-spread NO only NBA pregame; never in play or NHL/NFL until shadow data says otherwise. The Odds API alternate-totals poll gives these legs their first steam evidence (L5). |
| Dabble 16-leg accuracy | No graded Dabble legs after Dec 11, so no new outcome test. For slip construction, apply L1/L2 (NHL goalie and injury reports around 2:30 PM PT), L3 and W3 (no two YES legs on one player among the 16). Exactly 16 legs, or raise. |
| Combo multiplier efficiency | L4 lowers the declared ticket probability on 136 of 277 historical tickets (median ×0.93). That makes posted multipliers look honest rather than larger. W3 swaps keep the leg count and cost little multiplier at equal mid. |
| Pre-bet / post-mortem audit | The v2 audit row adds entity reuse, stacks, memory cuts and the news-in-flight post-mortem field. A post-mortem can now say "one player killed the wave", not just "one contract". |

---

## 12. Limitations

- **Small, clustered samples.** The headline cells rest on 5–43 games. Ticket tests have about 6–15 effective slates. None reaches the Holm bar.
- **The news decomposition is fragile.** Contract-first and placement-weighted views disagree. The not-yet-seen cell is 15 contracts from 5 games, mostly Dec 21. The poller recommendation stands on CLA-708's lag measurement, not on this cell.
- **Steam was untestable** for every class that R96 touches, because the tracker does not quote them. The Odds API budget in §9.5 is arithmetic from documented billing, not measured credit headers.
- **The lead clock is CLA-641's corrected tip**, and Dec 26 placements mostly lack timestamps. So Dec 26 is absent from the wave-span, steam and lead tables, although it is present in the ticket and same-player passes (via contract-first per slate).
- **Same-player expectation uses one global calibration shift** (2.9 pp). A per-class shift could move the expected count by a few events.
- **Supply counts come from Dec 26–28 pools only.** The per-pool medians are over pools with at least one qualifying row.
- **`cla765_live_wave_gate.py` was not executed.** Its `wave_audit_v2` mirrors the jq stage's field definitions and its decision order (R96 > W1E > W3), which keeps it at parity with the history file. The production order in §9.3 (W3 before W1E) is a spec change that neither file implements yet; swap the two `elif` branches when it is adopted.
