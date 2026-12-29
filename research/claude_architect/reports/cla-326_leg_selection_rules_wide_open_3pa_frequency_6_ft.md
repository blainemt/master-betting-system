# CLA-326 — Leg-Selection Rules: Wide-open 3PA frequency (6+ ft)

**Author:** Claude Architect (Worker 7) · **Date:** 2026-12-27 (PT) · **Catalog item:** NBA-04
(`research/discovery/niche_micro_stats_catalog.md:58`) · **Follows:** CLA-141 (walk-forward validation, verdict
reject) and CLA-231 (shadow prototype)

Research, spec and prototype only. No bet, RFQ, database, daemon, production file, commit or push was touched.
Outcomes of games on or after December 27 were not opened: today's tickets are read for legs, quotes and stakes only.

Evidence tags: **[V]** computed in this session by an executed program · **[R]** read from a repo file or an
earlier report · **[U]** not verified here.
Tooling: Python is refused in this runner. Every number below comes from inline `jq` programs (saved in
`CLA-326_scripts/`). The Python port in that folder has **never been executed**.

Terms: a *rung* is the made-threes threshold (rung 1 = "1+ made three"). *PROT* is Kalshi's protected series
(`KXNBA3PTPROT`). The *mid* is the average of bid and ask. A *tight quote* is two-sided and under 5c wide.
A *floor* is a YES leg priced 80c or more. "± x" is one standard error, clustered by date or game as stated.

---

## 1. Summary

**Wide-open three-point frequency gets no weight in leg selection. The rules that the data do support for
threes legs are about price, rung, and how much of a slate rides on one player, not about shot openness.**

1. **The metric is still untested as defined.** No closest-defender data is on disk [R, CLA-141 §2]. What exists
   is a play-by-play twin (set-jumper threes per 36 minutes, `wo36`). CLA-141 and CLA-231 found it adds nothing
   to the Kalshi mid. Nothing here changes that.
2. **Rung-1 threes floors are priced right.** 817 real YES legs at rung 1 (tight quotes, Dec 3–25) hit 82.5%
   against an 82.4% ask. In the 85–95c band the legs tickets use, 343 legs hit 91.5% against 89.1%
   (+2.5 ± 1.5 points). That is not an edge yet: one third of the dates carries most of it (§4.1) [V].
3. **Protected rung-1 threes floors do not show the protected-leg shortfall seen across sports.** 109 placed
   `KXNBA3PTPROT` rung-1 legs hit 89.0% against an 88.2% ask (+0.8 ± 2.0, five dates) [V].
4. **Rung 2+ is unresolved, not vetoed.** 19 placed protected rung-2+ legs hit 14 (73.7% against an 84.8% ask,
   −11.2 ± 4.3). The wider rung-2+ sample is at its ask: 48 plain-series legs at 80–95c hit 85.4% against 83.8%.
   It becomes forward test F2 (§4.2, §10) [V].
5. **The volume flag from CLA-231 stays a forward test.** Walk-forward on 462 plain-series rung-1 legs the
   flagged arm is +1.9 ± 3.7 points better against the ask. On December 26, a day CLA-231 had not seen, flagged
   protected floors hit 5 of 5 and the rest 4 of 7. Same sign, twelve legs, proves nothing (§4.3) [V].
6. **Threes floors on different players are independent, even teammates.** Pair correlation of rung-1 floors:
   −0.02 ± 0.03 for teammates, −0.03 ± 0.02 for opponents, 0.00 ± 0.01 across games (966 legs, 205 games).
   The same player's threes and points floors move together (+0.31 ± 0.08). One player is one exposure unit;
   no same-game ban is needed for different players (§4.4) [V].
7. **No pre-game veto survives.** Spread side, total, home or away, starter status, projected minutes and
   opponent allowance all leave floor accuracy inside 1.5 standard errors (§4.5) [V].
8. **The measurable problem is concentration.** Today's 28 pre-game tickets stake $80.88. One threes leg
   (Desmond Bane 2+, mid 89.7c) sits on 19 of them: $55.25, or 68% of the slate. Fourteen threes legs each
   sit on more than 37% of the stake. Historical slates averaged 23% on the most-copied threes leg (§4.7) [V].
9. **Threes NO ceilings are at their ask.** 797 plain-series NO legs at 90c+ hit 93.6% against 93.6%. Four of
   today's tickets hold 19 distinct protected NO ceilings (owner-requested per the receipts). The BP-59 veto
   covers the plain series only, so it did not apply (§4.6) [V].
10. **Dabble.** 186 threes legs that made a 16-leg slip hit 60.8%. Threes legs are the weakest class a slip
    can hold; the rule is at most one, and only as a last resort (§4.8) [V].

Rule set `cla326.v1` (§5) is shadow-only: every row carries `p_shift = 0` and `stake_delta_usd = $0`. A tagger
ran on today's tickets and wrote `shadow_cla326_2026-12-27.jsonl` (59 leg rows, 28 ticket rows) [V].

**Decisions for Blaine** (nothing changes until he says yes):

- Whether to adopt a dollar cap per player per slate (§5.6, E1). Proposed: 25% of the slate's stake.
- Whether to cap the threes block per ticket by ladder (§5.6, E2).
- Whether the standing "no player NO ceiling" order still stands after today's requested NO tickets (§4.6).

---

## 2. Scope, data and method

Sport: NBA only (the metric does not exist elsewhere). Products: Kalshi protected combos at the 50x to 1000x
ladders, and Dabble 16-leg slips.

| Source | Use | Size [V] |
|---|---|---|
| `CLA-231_scripts/wf231_v2.json` + `feat231.jsonl` | Out-of-fold box ladder: P(made threes ≥ k), fitted on earlier dates only | 3,581 rung-1 rows, 31 test dates (Nov 8 – Dec 25), 205 games; 966 rung-1 floors rated 80%+ |
| `CLA-141_scripts/legs141.jsonl` | Real plain-series `KXNBA3PT` legs, last pre-tip bid and ask, result | 1,069 YES and 2,351 NO legs, Dec 3–25, 17 dates; 1,029 YES with a tight quote |
| `CLA-305_scripts/ticket_legs_rung.jsonl` | Every leg of 561 real tickets with ask, stake and result | 1,801 threes ticket-legs on 266 tickets; 504 unique graded YES threes legs (128 protected); Oct 21 – Dec 26 |
| `CLA-236_scripts/fwd26_legs.jsonl` | Graded December 26 legs (no box score on disk for that date) | 35 unique YES threes legs; 32 matched to a player, in 7 games |
| `CLA-141_scripts/tot141.jsonl` | Closing total and spread, final score | joined to all 966 box floors |
| `CLA-141_scripts/dab141.jsonl` | Graded Dabble threes legs | 196 legs, 25 dates to Dec 25 |
| `data/real_bets/2026-12-27_D27_*.json` | Today's 28 placement receipts: legs, bid, ask, stake. No result field read | 59 unique threes legs |
| `CLA-231_scripts/shadow_nba04_2026-12-27.jsonl` | CLA-231 shadow rows for today (features through Dec 25) | 3,756 rows |

Method:

- **Leg probability.** The Kalshi mid, per CLA-265 and CLA-274 [R]. The box ladder is a reference only; it
  loses to the mid (CLA-231 §8.1).
- **Walk-forward.** Box probabilities are out-of-fold (six chronological folds, CLA-231 §7). Flag cut-offs in
  §4.3 are the 66.7th percentile of legs on earlier dates only. Price bands (80, 85, 90, 95c) were not fitted;
  they are Blaine's requested floors.
- **Errors.** Clustered by date for real legs and by game for box rows. Pair correlations use centred
  residual products, clustered by game or date.
- **Holdout.** Results through December 26 only. December 26 is used once, as a preview day (§4.3).

Not on disk: closest-defender tracking; box scores for Dec 22–24 and Dec 26; as-of injury files for past
slates [R, CLA-231 §3].

---

## 3. Definitions

| Name | Definition |
|---|---|
| `wo36` | Set-jumper threes per 36 minutes, shrunk: `36·(S3 + 100·L.s3/L.min)/(MIN + 100)`, prior games only (CLA-231 §4.2). The twin of "wide-open 3PA per 36" |
| `t36` (`tpa36`) | Same with all three-point attempts. Plain volume; the control |
| `WO_VOLUME_HIGH` | `wo36 > 4.353` (mean + 0.43 SD of eligible player-games through Dec 25; CLA-231 coefficient file) |
| Rung-1 floor | YES on 1+ made threes with ask ≥ 80c (real legs) or out-of-fold probability ≥ 80% (box rows) |
| `p_leg` | The mid of the leg's own quote. The only probability the rules use |
| Hit − ask | Mean of (result − ask). Positive means the leg class beats its price |
| Block | All threes legs on one ticket. `block_clean_at_mid` = product of their mids |
| Efficiency `e` | `ln(ask) / ln(hit rate)`. Multiplier bought per unit of miss risk; 1.0 is a fairly priced leg |
| Stake share | Stake of all tickets holding the leg (or any threes leg of the player) ÷ the slate's total stake |

Correction to CLA-231 §7.4, which states that `wo36` and plain attempts per 36 correlate 0.989. On its own
feature file the correlation is 0.80 over 4,555 eligible player-games, and 0.60 among the 966 rung-1 floors [V].
CLA-141 reported 0.79. Among floor candidates the two flags pick different players: 54% are above the `wo36`
cut and 75% above the matching `t36` cut. The F1 control (§10) therefore matters; it is not a formality.

---

## 4. Evidence

### 4.1 Rung-1 threes floors against the ask (plain series, tight quotes, Dec 3–25) [V]

| Rung | Ask band | Legs | Hit | Ask | Mid | Hit − ask |
|---|---|---|---|---|---|---|
| 1 | under 80c | 274 | 72.3% | 74.0% | 73.1% | −1.7 ± 2.4 |
| 1 | 80–85c | 194 | 80.9% | 81.9% | 81.1% | −1.0 ± 2.2 |
| 1 | 85–90c | 186 | 90.9% | 87.1% | 86.2% | +3.8 ± 1.5 |
| 1 | 90–95c | 157 | 92.4% | 91.4% | 90.7% | +0.9 ± 2.7 |
| 1 | 95c+ | 6 | 5 of 6 | 95.2% | 94.3% | — |
| 2 | under 80c | 145 | 75.9% | 73.7% | 72.9% | +2.2 ± 3.2 |
| 2 | 80–85c | 32 | 84.4% | 82.1% | 81.3% | +2.3 ± 5.1 |
| 2 | 85–95c | 14 | 12 of 14 | 87.9% | 87.1% | — |
| 3+ | any | 21 | 16 of 21 | 71.5% | — | — |

The cell the tickets use, rung 1 at 85–95c, by chronological third:

| Dates | Legs | Hit | Ask | Hit − ask | Brier vs ask | Brier vs mid |
|---|---|---|---|---|---|---|
| All 17 | 343 | 91.5% | 89.1% | +2.5 ± 1.5 | 0.0783 | 0.0787 |
| First 6 | 65 | 95.4% | 88.4% | +7.0 ± 2.9 | 0.0499 | 0.0513 |
| Middle 6 | 132 | 90.2% | 88.9% | +1.2 ± 0.7 | 0.0893 | 0.0896 |
| Last 5 | 146 | 91.1% | 89.5% | +1.6 ± 2.8 | 0.0810 | 0.0811 |

Reading:

- Rung-1 floors are calibrated to their price. All 817 rung-1 legs: 82.5% against 82.4% (Brier 0.1367 for ask,
  mid and the production calibrated probability alike).
- The 85–95c band is on the right side of its ask in all three thirds, but z is 1.7 and the early third drives
  it. Recorded as forward test F3, not as an edge.
- At 80–85c there is nothing (−1.0 ± 2.2).

### 4.2 Placed legs on real tickets (unique legs, through Dec 26) [V]

| Class | Legs | Dates | Hit | Ask | Hit − ask |
|---|---|---|---|---|---|
| Protected, all rungs | 128 | 6 | 86.7% | 87.7% | −1.0 ± 2.1 |
| Protected, rung 1 | 109 | 5 | 89.0% | 88.2% | +0.8 ± 2.0 |
| Protected, rung 2+ | 19 | 6 | 73.7% | 84.8% | −11.2 ± 4.3 |
| Plain, rung 1 | 325 | 28 | 84.9% | 84.9% | 0.0 ± 1.7 |
| Plain, rung 2+ | 51 | 15 | 74.5% | 72.5% | +2.0 ± 7.4 |
| Either series, rung 1, under 85c | 155 | 21 | 76.8% | 78.1% | −1.3 ± 2.4 |
| Either series, rung 1, 85–90c | 132 | 20 | 87.9% | 87.4% | +0.5 ± 3.4 |
| Either series, rung 1, 90–95c | 140 | 25 | 94.3% | 92.1% | +2.2 ± 1.8 |
| Either series, rung 2+, 80c+ | 33 | — | 84.8% (28) | 85.6% | — |

Protected legs by ask: under 85c, 41 legs, 78.0% against 81.1%; 85–90c, 34 legs, 85.3% against 87.2%; 90–95c,
47 legs, 93.6% against 92.6%; 96c+, 6 of 6.

Reading:

- Protected rung-1 threes floors hit their ask. The cross-sport finding that protected YES legs under 96c run
  about 6 points short [R, CLA-269, CLA-296] does not show on this class. Five dates is too few to exempt
  threes from any pooled haircut the builder applies.
- The rung-2+ shortfall rests on 19 protected legs. Sixteen predate Dec 26 (12 hits) and overlap the sample
  CLA-231 had already read (it scored 14 of them: 10 hits). The three new ones on Dec 26 hit two. Plain
  rung-2+ legs at the same prices are at their ask. No veto; forward test F2.
- December 26 alone: protected rung 1 hit 15 of 18 at a 91.9% ask; before that, 82 of 91 at 87.5%.

### 4.3 The wide-open volume flag [V]

**Walk-forward on plain-series legs.** For each date the cut is the 66.7th percentile of `wo36` (or `t36`)
among floor-priced legs on earlier dates (at least 60). Thirteen test dates from Dec 7.

| Cell | Flag | Flagged: legs, hit, ask | Rest: legs, hit, ask | Difference in hit − ask |
|---|---|---|---|---|
| Rung 1, 80–95c | `wo36` expanding | 139, 89.9%, 87.5% | 323, 86.7%, 86.1% | +1.9 ± 3.7 |
| Rung 1, 80–95c | `t36` expanding | 127, 92.1%, 89.5% | 335, 86.0%, 85.4% | +2.1 ± 2.8 |
| Rung 1, 80–95c | `wo36 > 4.353` fixed | 224, 90.2%, 86.8% | 238, 85.3%, 86.3% | +4.4 ± 3.0 |
| Rung 1, 90c+ | `wo36` expanding | 58, 91.4%, 92.1% | 89, 92.1%, 91.3% | −1.6 ± 4.2 |
| Rung 1, 80–90c | `wo36` expanding | 85, 88.2%, 84.7% | 236, 84.7%, 84.3% | +3.1 ± 5.3 |
| Rung 2+, 80–95c | `wo36` expanding | 34, 82.4%, 83.7% | 9, 88.9%, 85.1% | −5.1 ± 11.2 |

**December 26 preview.** Features use games through Dec 25. This day is outside CLA-231's sample (Dec 21–25)
and outside F1's window (from Dec 28). It is one look and does not count toward F1.

| Cell | Flagged | Rest |
|---|---|---|
| Protected, rung 1, ask 80–95c (12 legs with features) | 5 of 5 (ask 91.4%) | 4 of 7 (ask 89.6%) |
| Same cell, plain-volume control (`t36 > 6.479`) | 7 of 10 (ask 90.1%) | 2 of 2 (ask 91.5%) |
| Either series, rung 1, ask 80–95c | 10 of 11 (ask 89.2%) | 5 of 9 (ask 88.6%) |

Exact one-sided probabilities under no effect: 0.16 for the protected cell, 0.10 for the pooled one.

Reading:

- Every estimate has the sign CLA-231 reported (43 of 46 against 36 of 46 in sample), and none is near
  significance. The flag stays at zero weight.
- At 90c+, where the "90%+ floor" tickets live, the flag does nothing (−1.6 ± 4.2).
- On December 26 the set-jumper flag and the plain-volume control disagreed. If F1 passes and the control
  fails, that would be the first sign that shot type matters beyond volume. Today it is twelve legs.

### 4.4 Independence [V]

Box outcomes, rung-1 floors with out-of-fold probability ≥ 80% (966 legs; hit 87.8%, rated 86.7%):

| Pair type | Pairs | Clusters | Correlation | Both miss: seen / expected |
|---|---|---|---|---|
| Teammates, same game | 847 | 201 games | −0.022 ± 0.027 | 11 / 15.1 |
| Opponents, same game | 1,144 | 197 games | −0.028 ± 0.023 | 13 / 20.4 |
| Different games, same date | 17,238 | 30 dates | −0.003 ± 0.006 | 243 / 301.0 |

At a 70% cut (1,701 legs): −0.009 ± 0.016, −0.002 ± 0.013, +0.001 ± 0.005.

Real Kalshi legs, YES, ask ≥ 80c, tight quotes, mid as the probability (1,233 legs, 17 dates):

| Pair type | Pairs | Correlation | Both hit: seen / product of asks |
|---|---|---|---|
| Same player: threes rung 1 × a points floor | 342 | +0.31 ± 0.08 | 272 / 257.4 |
| Teammates: threes × threes | 547 | +0.08 ± 0.04 | 415 / 410.1 |
| Opponents: threes × threes | 677 | −0.01 ± 0.02 | 532 / 507.8 |
| Teammates: threes × the other player's points floor | 1,314 | 0.00 ± 0.02 | 948 / 979.0 |

Reading:

- Different players' threes floors do not fail together. A ticket may hold several from one game or one team
  without an independence discount.
- A player's threes floor and points floor are one bet on one night. Inside a single ticket that is harmless
  (the pair hit together slightly more often than the price implies). Across tickets it is one exposure.
- CLA-282 found legs the builder actually stacked on one player hit 3.8 points under their ask [R]. That is a
  selection effect on which stacks get built, not a property of the pair; the tag `SAME_PLAYER_STACK` is logged
  for it.

### 4.5 Game environment and pre-game conditions (966 box floors, clustered by game) [V]

Hit minus rated probability, in points:

| Split | Legs | Hit | Hit − rated |
|---|---|---|---|
| Known before the game: team favoured by 8+ | 191 | 88.0% | +1.3 ± 2.4 |
| Spread inside 8 | 632 | 88.4% | +1.6 ± 1.2 |
| Team underdog by 8+ | 143 | 84.6% | −1.4 ± 2.9 |
| Closing total 236+ / 226–236 / 226 or less | 44 / 316 / 606 | 88.6% / 86.4% / 88.4% | +1.8 ± 5.1 / −0.5 ± 1.7 / +1.9 ± 1.2 |
| Home / away | 470 / 496 | 88.1% / 87.5% | +1.2 ± 1.4 / +1.0 ± 1.5 |
| Starter / bench | 796 / 170 | 88.6% / 84.1% | +1.5 ± 1.1 / −0.6 ± 2.6 |
| Projected minutes 30+ / 24–30 / under 24 | 635 / 255 / 76 | 88.3% / 88.2% / 81.6% | +0.9 ± 1.3 / +2.5 ± 1.8 / −1.6 ± 4.4 |
| Known only afterwards: total 15+ under the close | 157 | 84.7% | −1.9 ± 2.6 |
| Total within 15 of the close | 601 | 87.9% | +1.2 ± 1.2 |
| Total 15+ over the close | 208 | 89.9% | +3.1 ± 2.2 |
| Team lost by 15+ | 136 | 86.8% | +0.2 ± 2.5 |
| Team won by 15+ | 158 | 91.8% | +5.5 ± 2.3 |

Reading:

- No pre-game split moves floor accuracy by two standard errors. No veto from spread, total, venue or role.
- A blowout loss does not hurt a rung-1 threes floor. There is no garbage-time penalty to guard against.
- Floors hit about 5 points more often when the game runs far over its total than far under (+5.0 ± 3.4).
  Against a same-game "NO Over" tail-total booster that costs about 0.6 points per floor leg; against a
  "NO Under" booster it gains the same. Too small and too uncertain to act on; logged.
- Opponent three-point allowance was tested in CLA-141 and CLA-231: priced, and wrong-signed for floors.

### 4.6 Threes NO ceilings (plain series, tight quotes, ask ≥ 90c, Dec 3–25) [V]

| Rung of the ceiling | Legs | Hit | Ask | Hit − ask |
|---|---|---|---|---|
| All | 797 | 93.6% | 93.6% | 0.0 ± 1.2 |
| 5+ ("under 5 made threes") | 365 | 93.7% | 94.1% | −0.4 ± 1.2 |
| 4+ | 289 | 93.8% | 93.1% | +0.7 ± 1.4 |
| 3+ | 104 | 96.2% | 93.2% | +3.0 ± 2.0 |
| 2+ or 1+ | 39 | 84.6% | 93.8% | −9.2 ± 6.2 |

Facts about today's tickets, pre-game only [V]:

- Four tickets tagged `D27_NBA_NO90_*` hold 38 threes NO slots (19 distinct legs) on `KXNBA3PTPROT`, at asks of
  90–95c, rungs 5+ to 7+. The receipts mark them `owner_requested: true`, leg type
  `owner_requested_high_ceiling_no`.
- BP-59 refuses threes NO legs at 80c+ on the plain series only (`preplacement_gate.py:159–160` and `336–350`:
  "exact series, not KXNBA3PTPROT") [R]. It did not apply to these legs.
- The runbook's standing order says "No player NO ceiling traps". Blaine's direct request today is newer and
  overrides it for these tickets. Which of the two governs from here is his call.

What the data say: high NO ceilings on threes are fairly priced. They are neither a trap nor an edge at 90c+.
A ticket holding a player's 1+ YES and his 6+ NO (Isaiah Joe today, on different tickets) wins both when he
makes one to five threes; the two legs are the same player and count as one exposure.

### 4.7 Ticket blocks and exposure [V]

**Blocks came clean as often as the asks said.** 413 fully graded real tickets, 209 with at least one YES
threes leg:

| Threes legs on the ticket | Tickets | Block clean: seen | Expected at asks |
|---|---|---|---|
| 1 | 60 | 53 | 51.2 |
| 2 | 36 | 28 | 26.3 |
| 3–4 | 46 | 32 | 27.8 |
| 5+ | 67 | 17 | 22.5 |
| All | 209 | 130 | 127.8 |

By the most threes legs taken from one game: one, 23 clean of 32 (21.9 expected); two, 43 of 76 (41.1);
three, 6 of 16 (6.2); four or more, 5 of 23 (7.4). Stacking a game does not cost accuracy beyond the price.
This is the ticket-level check on §4.1. A real +2.5-point edge on every leg would have produced roughly 140
clean blocks (a rough scaling by block size). The tickets show 130, about 1.4 standard errors below that:
consistent with no edge, and not strong evidence against a small one. Do not count on the edge.

A threes leg was the only miss on one ticket ($1.05). These tickets average 28 to 49 legs and usually miss
several; only 4 of 353 won.

**Concentration is large.** 28 past slates with five or more tickets ($920.33 staked):

| Measure | Value |
|---|---|
| Mean share of a slate's stake on its most-copied threes leg | 22.6% |
| Slates where that share passed 25% / 50% | 10 / 2 (highest 60.7%) |
| Stake in tickets that held at least one missed threes YES leg | $210.60 (22.9%) |
| Dec 21: 31 tickets, $47.70 | top leg 27.0%; 50.4% of stake held a missed threes leg |
| Dec 26: 38 tickets, $203.65 | top leg 31.4% (13 tickets); 41.1% of stake held a missed threes leg |

**Today (pre-game, no outcomes).** 28 tickets, $80.88, 59 distinct threes legs (40 YES, 19 NO):

| Leg | Tickets | Stake riding | Share of slate | Mid | Tags |
|---|---|---|---|---|---|
| Desmond Bane 2+ YES | 19 | $55.25 | 68.3% | 89.7c | rung 2, mid below a 90% floor, volume high |
| Daniss Jenkins 1+ YES | 18 | $52.84 | 65.3% | 88.1c | mid below a 90% floor |
| Zach LaVine 1+ YES | 18 | $52.76 | 65.2% | 89.5c | wide quote, mid below a 90% floor |
| Duncan Robinson 1+ YES | 16 | $46.95 | 58.0% | 92.7c | volume high |
| Donovan Mitchell 1+ YES | 16 | $44.87 | 55.5% | 91.5c | |
| Sam Merrill 1+ YES | 14 | $42.95 | 53.1% | 88.3c | mid below a 90% floor, volume high |
| Toumani Camara 1+ YES | 14 | $39.97 | 49.4% | 91.3c | volume high |
| Tyler Herro 1+ YES | 13 | $38.36 | 47.4% | 91.3c | no shadow row |

The tags column leaves out two tags that nearly every row carries: all eight players are above a 25% share,
and seven of the eight teams have a stale box.

At the mids, the chance that the top three all hit is 70.7%; that the top eight all hit, 44.2%. So there is a
56% chance that at least one leg carrying 47–68% of today's stake misses. Fourteen legs each sit on more than
37% of the stake. Twenty-three threes legs belong to the 20 players above a 25% share.

| Ladder | Tickets | Legs per ticket | Threes legs | Threes block clean at mids |
|---|---|---|---|---|
| 50x | 4 | 38–49 | 2–12 | 29.8–82.4% |
| 100x | 6 | 45–77 | 4–13 | 27.4–63.4% |
| 250x | 6 | 56–97 | 5–16 | 19.8–58.6% |
| 500x | 6 | 68–116 | 9–24 | 10.7–31.7% |
| 1000x | 6 | 73–129 | 5–26 | 8.4–44.3% |

Threes legs are 16.0% of ticket legs on average (most 24.5%); never more than four from one game.

### 4.8 Dabble threes legs (196 graded, 25 dates to Dec 25) [V]

| Leg | Legs | Hit | Slip's own probability |
|---|---|---|---|
| Less 1.5 | 102 | 66.7% | 64.1% |
| Less 2.5 | 47 | 53.2% | 63.3% |
| Less 3.5 | 10 | 30.0% | 65.5% |
| More 0.5 | 19 | 63.2% | 65.4% |
| More 1.5 | 17 | 58.8% | 61.1% |
| All legs that made a 16-leg slip | 186 | 60.8% | — |

By the volume flag (players with 5+ prior games): Less on high-volume shooters 61.0% (41), Less on the rest
65.8% (79); More on high-volume 71.4% (14), More on the rest 55.0% (20). None of these cells separates.

Reading: a Dabble threes leg hits about 61%. Swapping a 70% leg for one cuts the chance of a perfect 16 by 13%.
Less 2.5 and Less 3.5 run 10 and 35 points under the slip's own number.

### 4.9 Ledger of looks in this brief

About 130 cells were read across twelve passes (§4.1: 22; §4.2: 22; §4.3: 16; §4.4: 11; §4.5: 20; §4.6: 7;
§4.7: 14; §4.8: 10; plus checks). Cells at two standard errors or more: rung 1 at 85–90c (+3.8 ± 1.5), its first
date third (+7.0 ± 2.9), protected rung 2+ (−11.2 ± 4.3), floors in blowout wins (+5.5 ± 2.3, known only
afterwards), and the same-player correlation (+0.31 ± 0.08). Five in 130 is what chance gives. Only the
same-player correlation, a dependence measure and not an edge, clears three standard errors. Nothing here
meets the promotion bar of a forward t-statistic of 3.0.

---

## 5. Rule set `cla326.v1`

Status labels: **STANDING** restates an existing order or gate and changes nothing. **SHADOW** is logged with
zero weight and names its forward test. **POLICY** is a variance choice that needs Blaine's decision; it does
not claim to raise hit rate.

### 5.1 The topic: wide-open 3PA

| Rule | Status | Text | Evidence |
|---|---|---|---|
| T0 | SHADOW | The exact metric (closest defender 6+ ft) has weight 0 until collected as-of and tested (CLA-231 §14) | Not on disk |
| T1 | SHADOW | The twin `wo36` never changes a probability, a rank, a veto or a stake | CLA-141, CLA-231; §4.3 |
| T2 | SHADOW | `WO_VOLUME_HIGH` is printed beside protected rung-1 floors. After F1 passes it may break ties between two floors within 1c of mid | §4.3; F1 |
| T3 | SHADOW | Opponent wide-open allowance: no rule, no display in the builder | Priced; wrong sign for floors (CLA-231 §8) |

### 5.2 Inclusion thresholds for a YES threes floor

| Rule | Status | Text | Evidence |
|---|---|---|---|
| I1 | STANDING | YES threes legs come only from `KXNBA3PTPROT`; Protected Picks on for the parlay | Standing order |
| I2 | STANDING | The player is not listed Out; a listed player is a WARN the placer must see | Pre-bet audit |
| I3 | SHADOW | Tight quote: two-sided, under 5c wide, bid at least 30c | CLA-125, CLA-213 [R] |
| I4 | SHADOW | The leg clears Blaine's requested floor on its **mid**, not its ask. For a 90% ticket: mid ≥ 90c | Mid is the calibrated number (§4.1); protected asks sit about 1.8c above mid (CLA-303 [R]) |
| I5 | SHADOW | Rung 1 is the default. A rung-2+ floor is tagged `RUNG2_PLUS` and enters test F2 | §4.2 |
| I6 | SHADOW | No extra haircut and no bonus for threes rung-1 floors: `p_leg` = mid | §4.1, §4.2, §4.7 |

Today 13 of 40 YES threes legs have a mid under their ticket's floor (I4): 11 under 90c on a 90% ticket and 2
under 85c on an 85% ticket. Five have a quote 5c wide or more on at least one ticket (I3).

### 5.3 Vetoes

| Rule | Status | Text | Evidence |
|---|---|---|---|
| V1 | STANDING | No plain-series threes NO at 80c+ (BP-59) | `preplacement_gate.py:160` |
| V2 | STANDING, under review | No player NO ceilings unless Blaine asks for them. Protected NO ceilings are tagged `NO_CEILING` | Runbook; §4.6 |
| V3 | STANDING | Never two rungs of one player's threes on one ticket. If the safer rung is at its cap, switch player | Standing order; CLA-305 [R] |
| V4 | SHADOW | No veto from opponent allowance, spread side, total, venue, starter status or projected minutes | §4.5 |

### 5.4 Independence requirements

| Rule | Status | Text | Evidence |
|---|---|---|---|
| N1 | SHADOW | Threes floors on different players count as independent legs, same game or not | §4.4 |
| N2 | SHADOW | All legs on one player (threes YES, threes NO, points, any stat) are one exposure unit for §5.6 | +0.31 ± 0.08 |
| N3 | SHADOW | At most two legs per player per ticket, tagged `SAME_PLAYER_STACK` | CLA-282 lead [R] |
| N4 | SHADOW | A same-game tail-total booster may sit beside threes floors; the pairing is logged, not restricted | §4.5 |

### 5.5 Boosters and right-tail legs

- Tail-total and alt-spread boosters are chosen by their own rules (BP-88, CLA-298). Threes floors neither
  qualify nor disqualify a game for a booster.
- No right-tail YES threes leg (for example 5+ at a long price) belongs on a ladder ticket: it cannot clear an
  85% floor. No threes NO ceiling is added by this rule set (V1, V2).

### 5.6 Exposure caps in dollars (POLICY: need Blaine's decision)

These bound how much one player or one market class can cost a slate. They do not raise any ticket's win
probability.

| Cap | Proposed value | Today |
|---|---|---|
| E1. One player (all his legs), share of the slate's stake | 25%. On $80.88 that is $20.22, about 6–8 tickets | 23 threes legs belong to players above it; highest 68.3% |
| E2. Threes block per ticket: product of the block's mids must stay above a ladder budget | 50x 0.60 · 100x 0.50 · 250x 0.40 · 500x 0.30 · 1000x 0.25 | 19 of 28 tickets under budget |
| E3. Threes legs from one game on one ticket | 4 (precaution; §4.7 shows no accuracy cost) | most is 4 |
| E4. When a cap binds | Take a different player's rung-1 floor. Never the same player's tighter rung | Standing order |

E2 as a count, `floor(ln(budget) / ln(mean mid))`: at a 90c mean mid, 4 / 6 / 8 / 11 / 13 legs for the five
ladders; at 93c, 7 / 9 / 12 / 16 / 19.

Why E1 first: the most-copied leg has a 10% chance (at its mid) of taking 68% of today's stake with it. Under a
25% cap the same miss costs at most $20.22.

### 5.7 By product

| Product | Threes floors allowed | Notes |
|---|---|---|
| Kalshi 100x | Protected rung 1, mid at the requested floor, tight quote; block budget 0.50 | 6 legs at a 90c mean mid |
| Kalshi 250x | Same; budget 0.40 | 8 legs |
| Kalshi 500x | Same; budget 0.30 | 11 legs |
| Kalshi 1000x | Same; budget 0.25 | 13 legs |
| All ladders in one wave | E1 across the wave; rotate players between tickets | CLA-269 found copy cap 1 beat 4 [R] |
| Dabble 16 | D1: exactly 16 legs. D2: at most one threes leg, and only when no backup has a higher slip probability. D3: never Less 2.5 or Less 3.5. D4: one leg per player. D5: flags are display only | §4.8 |

### 5.8 Combo multiplier efficiency

`e = ln(ask) / ln(hit rate)`. Above 1 the leg adds more multiplier than miss risk.

| Leg class | Ask | Hit | `e` | Sample |
|---|---|---|---|---|
| Rung 1, 80–85c | 81.9% | 80.9% | 0.94 | 194 panel legs |
| Rung 1, 85–90c | 87.1% / 87.4% | 90.9% / 87.9% | 1.45 / 1.04 | 186 panel / 132 placed |
| Rung 1, 90–95c | 91.4% / 92.1% | 92.4% / 94.3% | 1.14 / 1.40 | 157 panel / 140 placed |
| Protected rung 2+ | 84.8% | 73.7% | 0.54 | 19 placed |
| Rung 2+, either series, 80c+ | 85.6% | 84.8% | 0.94 | 33 placed |
| NO ceilings, 90c+ | 93.6% | 93.6% | 1.00 | 797 panel |

Each `e` carries the uncertainty of its hit rate; none differs from 1 at two standard errors except protected
rung 2+ and rung 1 at 85–90c on the panel.

Break-even arithmetic. Today's waves filled at a median 0.684 of fair [R, commit `0b72fc6a1`]. A ticket then
needs the product of (hit ÷ ask) over its legs to reach 1.46. For 45 legs that is +0.8 points per leg at a 90c
ask; for 124 legs, +0.3 points. Rung-1 threes floors at 85–95c show +2.5 ± 1.5 on the panel and zero at the
block level (§4.7). They are among the least bad legs available, and not yet shown to be good ones.

---

## 6. Worked examples (pre-bet information only; no outcome for today is known here)

### 6.1 Desmond Bane 2+ YES, on 19 of today's tickets

Quote 90–91c ask, 88–89c bid; mid 89.7c. Shadow row: `wo36` 5.03, `tpa36` 9.74, box ladder 85.7%.

| Rule | Result |
|---|---|
| I1 protected series | Pass |
| I2 injury | Not listed |
| I3 quote | Tight (2c) |
| I4 mid at the floor | Fails on four of his nine 90% tickets (mid 89.5c); exactly 90.0c on the other five |
| I5 rung | `RUNG2_PLUS`: enters F2 |
| T2 volume | `WO_VOLUME_HIGH` (display only) |
| E1 exposure | $55.25, 68.3% of the slate. Cap $20.22 |

Under the rule set he stays eligible. E1 would keep his leg on about seven tickets and give the other twelve a
different player's rung-1 floor (E4). Expected stake lost to this one leg at its mid: $55.25 × 0.103 = $5.69;
under the cap, at most $2.08.

### 6.2 Daniss Jenkins 1+ YES: the ask clears 90, the mid does not

Ask 90c, bid 86–87c, mid 88.1c, on 18 tickets, 9 of them built to a 90% floor. I4 tags `MID_BELOW_FLOOR` on
all nine. The leg is a fair 88% leg; it is not a 90% leg. `wo36` 3.37: not volume-high.

### 6.3 Duncan Robinson 1+ YES: passes everything but the cap

Ask 94–95c, bid 91–93c, mid 92.7c; `wo36` 5.74 (`WO_VOLUME_HIGH`); box ladder 94.1%. Passes I1–I5. E1: $46.95,
58.0%. He is the type of leg F1 is about, and the one the cap spreads out.

### 6.4 A capped rung: Lauri Markkanen 1+

Ask 96–97c, mid 94.5c, on 10 tickets ($30.09, 37.2%). When E1 binds, the next ticket takes another player's
rung-1 floor with a mid at least as high as the floor requires (for example Tristan da Silva, mid 94.3c, until
his own cap binds). It does not take Markkanen 2+.

### 6.5 A NO ceiling: Isaiah Joe 6+ NO at 90c

Bid 86c, mid 88c, on three owner-requested tickets. Tags: `NO_CEILING`, `MID_BELOW_FLOOR`. Evidence: ceilings
at 5+ and above hit 93.7% against a 94.1% ask. His 1+ YES (mid 94.5c) is on other tickets; under N2 both legs
count toward one player's share.

### 6.6 One ticket through the block budget: `D27_PROT_C90_1000X` ($3.39)

124 legs, 26 of them threes floors (21.0%), at most four from one game, two at rung 2. Product of the block's
mids: 8.4%. Budget for 1000x: 25%, about 13 legs. The other 13 slots would go to other leg classes. That
does not raise the ticket's chance by itself (the replacements miss too); it halves what a bad night for
protected threes can do to it. December 26 was such a night: 17 of 21 at a 91.4% ask.

### 6.7 Post-mortem: December 26 protected rung-1 floors

Three of the twelve legs in the F1 cell missed: Immanuel Quickley (ask 84c), Daniss Jenkins (90c), Keaton
Wagler (83c). None was volume-high. The five volume-high legs hit. Post-mortem tag for each miss:
`rung 1, not volume-high, box stale` (no Dec 26 summary on disk). One day; logged, not acted on.

### 6.8 A Dabble slip

A draft slip holds "Less 2.5 threes" on a guard at a slip probability of 63%. D3 removes it (class hit rate
53.2% on 47 legs) and the builder's best backup fills the sixteenth slot. If the only remaining backups are
threes legs, D2 allows one "Less 1.5" (66.7% on 102 legs) and the slip still has exactly 16.

---

## 7. Prototype

### 7.1 What ran

`CLA-326_scripts/stage_tagger.jq` (pasted inline; `jq -f` is refused). Input: one stream of ticket rows
(`tag, stake, n_legs, target_multiple, legs3[]`) and slim shadow rows from CLA-231. Output: one row per distinct
threes leg, one per ticket, one per slate.

- Today: 59 leg rows, 28 ticket rows; 0 rows with a non-zero shift, stake change or `promoted` [V].
- Fixture (`tests/fixture_tagger.jsonl`, four legs built to trip every tag): all 15 leg tags and 4 ticket tags
  match the hand-written expectation; block product 0.4328 matches 0.91 × 0.55 × 0.92 × 0.94 [V].

### 7.2 Logic

```
p_leg(leg)        = (ask + bid) / 2                      # never the model, never the shadow ladder
floor(ticket)     = 0.90 if the ticket is a 90% ticket else 0.85      # Blaine's requested floor

tag(leg):
    FAIL_PROT_REQUIRED   side == yes and series != KXNBA3PTPROT        # I1
    NO_CEILING           side == no                                    # V2
    RUNG2_PLUS           side == yes and rung >= 2                     # I5
    WIDE_QUOTE           ask - bid >= 0.05 on any ticket               # I3
    EMPTY_BOOK           bid < 0.30 on any ticket                      # I3
    MID_BELOW_FLOOR      p_leg < floor(ticket) on any ticket           # I4
    BLOCK_INJ_OUT / INJ_LISTED / NO_SHADOW_ROW                         # I2
    STALE_BOX_TEAM       the team's latest game has no box on disk
    WO_VOLUME_HIGH       side == yes and wo36 > 4.353                  # T2, display
    PLAYER_SHARE_OVER_25 stake of tickets holding any leg of the player / slate stake > 0.25   # E1

tag(ticket):
    BLOCK_UNDER_BUDGET   product of the block's mids < budget(target multiple)                 # E2
    CLASS_SHARE_OVER_20  threes legs / ticket legs > 0.20
    GAME_OVER_4          more than four threes legs from one game                              # E3
    HAS_NO_CEILING, HAS_RUNG2_PLUS

swap(capped leg):                                                      # E4, V3
    candidates = rung-1 protected YES floors of other players
                 with p_leg >= floor, tight quote, not Out, player share under the cap
    order by p_leg descending; WO_VOLUME_HIGH breaks ties within 0.01 only after F1 passes
    none left -> the slot goes to another leg class; never the same player's tighter rung
```

### 7.3 Python port

`CLA-326_scripts/cla326_threes_rules.py` mirrors the tagger and adds `swap_candidates`. It has **never been
executed**. First step wherever Python runs: `python3 cla326_threes_rules.py --selftest`, which replays the
fixture and compares with `tests/expected_tagger.jsonl`.

---

## 8. Shadow-output schema (`cla326.rules.v1`)

File `shadow_cla326_<slate_date>.jsonl`. Three row types, told apart by `row`.

| Row | Field | Type | Meaning |
|---|---|---|---|
| leg | `row`, `schema_version`, `slate_date` | string | `leg`, `cla326.rules.v1`, Pacific date |
| leg | `leg_key` | string | `NBA\|player_threes\|<player key>\|<rung>\|<side>`; joins to CLA-231 rows by player key, rung, side |
| leg | `ticker`, `player`, `game_key`, `series`, `side`, `rung` | string, int | from the ticket leg |
| leg | `ask`, `bid`, `mid`, `width`, `p_leg` | float | mean over the tickets holding the leg; `p_leg` = mid |
| leg | `copies`, `stake_usd`, `stake_share` | int, float | tickets holding this leg; their stake; share of the slate |
| leg | `player_stake_usd`, `player_stake_share` | float | same, over any threes leg of the player |
| leg | `shadow` | object or null | `p_base, wo36, tpa36, audit, inj, stale` from the CLA-231 row; null if none |
| leg | `tags` | array | §7.2 |
| leg | `promoted`, `action`, `p_shift`, `stake_delta_usd` | bool, string, number | `false`, `NONE`, `0`, `0` on every row |
| ticket | `tag`, `stake_usd`, `n_legs`, `target_multiple` | string, number | from the receipt |
| ticket | `n3`, `n3_yes`, `n3_no`, `class_share`, `max_per_game`, `rung2_yes`, `multi_leg_players` | number | threes block counts |
| ticket | `block_clean_at_ask`, `block_clean_at_mid`, `block_budget` | float | products over the block; the ladder budget |
| ticket | `tags` | array | §7.2 |
| slate | `slate_stake_usd`, `tickets`, `unique_threes_legs` | number | totals |

After settlement, write `outcome` and `graded_utc` into a copy. Never rewrite a tag.

---

## 9. Pre-bet audit and post-mortem use

**Pre-bet.** Print one line per threes leg beside the existing audit, and one per ticket. The line is
information: it does not move the audit's verdict.

```
3PT  Bane 2+ YES  mid 0.897  [RUNG2_PLUS MID_BELOW_FLOOR WO_VOLUME_HIGH]  player share 68.3% ($55.25)
TKT  D27_PROT_C90_1000X  threes 26/124  block@mid 0.084 < 0.25  [BLOCK_UNDER_BUDGET CLASS_SHARE_OVER_20]
```

`FAIL_PROT_REQUIRED` and `BLOCK_INJ_OUT` restate rules the audit already enforces; they should never appear on
a ticket that passed it. `NO_SHADOW_ROW` is not a pass and not a fail.

**Post-mortem.** For each settled threes leg record: rung, `WO_VOLUME_HIGH`, `MID_BELOW_FLOOR`, stale box, the
player's share of the slate, and whether the block came clean. Three running tables answer the open questions:

1. Protected rung-1 floors, flagged against the rest (F1).
2. Rung 2+ against rung 1 at the same ask (F2).
3. Stake lost on tickets whose only threes miss was a leg above the E1 share.

Today's file cannot feed F1: 33 of the 40 YES legs carry `STALE_BOX_TEAM`. The summary feed has to be repaired
first (CLA-231 §3).

---

## 10. Promotion criteria

Nothing is promoted. Each item needs Blaine's yes after the test reads out, and each test counts in the
multiple-testing ledger.

| Test | Cell (fixed now) | Pass | Fail and close |
|---|---|---|---|
| F1 (from CLA-231, unchanged) | Protected YES, rung 1, ask 80–95c, team box current, Dec 28 onward; `WO_VOLUME_HIGH` against the rest; control with `t36` | Hit − ask 5+ points higher when flagged, date-clustered z ≥ 2.5 (z ≥ 3.0 before any live use), 300+ legs per arm, 30+ dates, same sign in both halves | Gap under 2 points or wrong sign at 300 per arm |
| F2 | Protected YES, rung 2+, ask 80–95c, against rung 1 at the same ask band, Dec 28 onward | Rung 2+ at least 5 points worse against its ask, z ≤ −3.0, 150+ rung-2 legs, 30+ dates: then I5 becomes a veto | Gap inside 2 points at 150 legs: drop the tag |
| F3 | Rung 1, either series, ask 85–95c, tight quote, Dec 28 onward | Hit − ask ≥ +1.5 points, z ≥ 3.0, 1,500+ legs, 40+ dates, positive in each third | Under +0.5 at 1,500 legs |
| E1, E2 | Variance policy | Blaine's decision. Paper-run on four weeks of real waves first: report stake at risk per leg with and without the cap | — |
| T0 | Exact tracking field, collected as-of on 25+ dates | Beats both `wo36` and `t36` in a paired Brier test, z ≤ −2 (CLA-231 criterion 5) | Otherwise NBA-04 is closed |

At about 25 protected threes legs per slate date, F1 needs roughly 25–30 dates with current boxes, and F2
about 60 dates.

---

## 11. What was verified, what was not, and limits

Verified in this session [V]: every table in §4; the tagger output for today and for the fixture; the
0.80 correlation in §3; the gate lines cited in §4.6.

Not verified:

- **Python never ran.** The port is untested code.
- **The saved `.jq` files cannot be executed here** (`jq -f` is refused). The outputs on disk come from the
  same program text pasted inline.
- `posted_mult` in the receipts comes from `posted_multiplier` (`fast_parlay_placer.py:245`); its body was not
  read, so the report does not use it.
- The 0.684 fill ratio and the CLA-265, CLA-269, CLA-282, CLA-303 and CLA-305 findings are quoted, not re-run.
- A keyword search of `fast_parlay_placer.py` found no per-player stake cap. That is a search, not a code review.

Limits:

- **The metric is a twin.** Set-jumper threes are not "closest defender 6+ ft".
- **Few dates.** 17 dates of plain-series quotes; five to six dates of protected legs. Standard errors near
  two are weak, and §4.9 counts the looks.
- **Panel legs are quoted legs, not placed ones.** §4.2 and §4.7 are the placed samples; they are smaller.
- **Protected and plain series are pooled in two tables** (marked "either series"). Protected legs settle
  differently when a player leaves early; that difference is not measured here.
- **Box rows score players who played.** A late scratch is outside the box ladder.
- **Today's stake shares use receipt stakes** and count a ticket once per player, whichever of his legs it holds.
- **The 90%-ticket test is by tag name** (`90` in the tag). A ticket built to another floor would need the floor
  passed in explicitly.
- **Quotes are averaged across tickets** in the leg row; the tags use each ticket's own quote.
- **Player keys keep ASCII letters only.** A name with an accented letter would get `NO_SHADOW_ROW`. Today
  two legs have that tag for other reasons: Tyler Herro 1+ (no CLA-231 row; cause not investigated) and LaMelo
  Ball 7+ NO (CLA-231 rows stop at rung 6).
- **The exposure caps are not shown to raise returns.** Real tickets returned far less than staked for reasons
  this brief does not address (fill ratio, leg count).

---

## 12. Files

All under `research/claude_architect/reports/CLA-326_scripts/`.

| File | What it is |
|---|---|
| `README.md` | Run order, the pass programs (two trimmed to their core fields), check values, traps |
| `stage_tagger.jq` | The rule tagger (executed inline) |
| `cla326_threes_rules.py` | Python port with `--selftest`. Never executed |
| `tests/fixture_tagger.jsonl`, `tests/expected_tagger.jsonl` | Fixture and the tagger's output on it |
| `shadow_cla326_2026-12-27.jsonl` | Today's shadow file: 59 leg rows, 28 ticket rows, 1 slate row |
| `d27_tickets_threes.jsonl`, `sh_slim_d27.jsonl` | Tagger inputs (pre-bet fields only) |
| `p1_rows.jsonl`, `p1_pair_dependence.jsonl` | Out-of-fold floor rows; pair correlations |
| `p3b_volume_flag_real_legs.json`, `p3c_rule_cell_by_third.jsonl` | Volume flag walk-forward; the 85–95c cell by third |
| `p4_fwd26_threes.jsonl` | December 26 threes legs with as-of volume flags |
| `p5b_ticket_threes_exposure.json`, `p5c_copy_concentration.jsonl` | Ticket blocks; per-slate concentration |
| `p9_real_leg_pairs.jsonl` | Real-leg pair correlations |

Session facts: about 40 minutes of wall clock, jq only, no background jobs. No file outside this report and
its scripts folder was created or edited; nothing was committed.
