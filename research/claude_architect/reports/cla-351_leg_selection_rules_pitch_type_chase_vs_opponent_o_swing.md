# CLA-351: Leg-selection rules — pitch-type chase vs opponent O-swing % (MLB-02)

Written 2026-12-27 (Pacific Time). Research and specification only. Nothing here changes a live ticket, a Dabble slip or model code; every rule below is a proposal for Blaine's review. MLB is out of season, so the first slate these rules could touch is Opening Day 2027.

Labels: **[M]** measured in this session, **[P]** taken from an earlier brief, **[H]** judgement or hypothesis, **[U]** could not be verified.

## 1. What to do

**Chase does not select, rank, tilt or veto any leg.** This is the third brief on catalog row MLB-02 and the third null. The rules that follow are the ones the strikeout-leg data does support: price anchors, independence, exposure and audit.

### 1.1 Rules

| # | Rule | Threshold | Basis | Type |
|---|---|---|---|---|
| R1 | Chase match is a logged tag. No gate, rank key, probability tilt or veto reads it | `chase_action = "none"` on every row | §4.1, §4.5; CLA-166, CLA-256 | Reject as selector |
| R2 | A Kalshi YES strikeout floor enters a ticket only on a Protected (`*PROT`) series, at a Protected ask of 96c or more | ask ≥ 0.96 | Standing order and the existing 96c rule [P]; plain-series 96c+ floors hit 95.1% (§4.2) | Standing, restated |
| R3 | No pitcher NO ceiling on any Kalshi ticket or Dabble slip | — | Standing order; §4.7 | Standing, confirmed |
| R4 | One strikeout leg per starter per ticket. When that starter's exposure cap is reached, switch starter; never move to a tighter rung | — | Rungs on one starter are nested | Standing |
| R5 | Opposing starters may each carry a floor on the same ticket. No same-game or same-slate haircut between strikeout floors | — | Residual correlation +0.015 same game, +0.003 across games (§4.4) | New, shadow |
| R6 | At most 2 strikeout floors per Kalshi ticket on every ladder (100x, 250x, 500x, 1000x) and at most 2 per Dabble slip | 2 | Supply (§4.6) and cost per leg (§6) | New [H] |
| R7 | Wave exposure: one starter on at most 30% of a wave's dollars, one game on at most 40% | 30% / 40% | Judgement default [H] | New [H] |
| R8 | The leg probability of a strikeout floor is the pre-game mid. A block of floors is priced at the product of mids, never the product of asks | — | §4.2, §4.5 | New, shadow |
| R9 | Dabble: a strikeout leg is eligible only if the Kalshi ask at the equivalent rung is 93c or more; pick by highest ask | ask ≥ 0.93 | §4.2, §4.8 | New, shadow |
| R10 | No chase input to right-tail picks or to tail-total and spread boosters | — | CLA-166 §4.4 and §6, CLA-256 §6.3 [P] | Reject |
| R11 | Tag health: if any as-of third holds less than 25% or more than 41% of the last 300 tagged starts, write `ch_cls = "drift"` and report it | 25% / 41% | 2026 thirds split 43 / 31 / 26 (CLA-256) [P] | Audit |
| R12 | Starts before 150 earlier season starts exist are tagged `warmup` | 150 | CLA-256 stage D [P] | Audit |

Standing rules are unchanged: Protected Picks stay on for every Kalshi parlay, `*PROT` stays mandatory on every YES player prop, Dabble slips are exactly 16 legs, stakes are in dollars.

### 1.2 Findings that matter

- **Chase tag, one floor per starter (2,037 legs, 2026) [M].** High third 92.0% against a 91.6c mid; low third 92.5% against 91.3c. High minus low is −0.9 point (SE about 1.5). The sign flips between half-seasons: +1.4 through June, −2.8 from July.
- **The mid is calibrated cent by cent [M].** For asks of 90c to 97c the hit rate sits within 2.4 points of the mid in every cent (§4.2). Against the ask, floors at 93c and above run 1.2 to 1.3 points short.
- **Strikeout floors are independent of each other [M].** Opposing starters in one game: 523 pairs, both missed 4 times against 3.8 expected. Different games on one slate: correlation +0.003 (SE 0.010).
- **Blocks of floors price at the product of mids [M].** Three floors chosen by highest ask all hit on 81.7% of 164 slates (82.9% with ties at the ask broken the other way); the product of mids said 81.3%, the product of asks 85.1%.
- **Ranking by chase loses to ranking by ask [M].** Three floors chosen by highest chase match all hit 79.3%; by lowest chase match 78.0%; by highest ask 81.7%.
- **Supply at 96c is about one starter per slate [M].** 184 floors at 96c+ in 184 slate dates; none on 90 dates; two or more on 50. Strikeout floors cannot be an anchor family for Kalshi combos.
- **NO ceilings stay out [M].** One ceiling per starter (3,944 legs) hit 91.2% against a 93.2c NO ask. In the first week of the season 78 ceilings hit 83.3% against 94.8c.

### 1.3 What the data does not support

- A "chase pitcher against chasing lineup" inclusion rule. That cell (1,000 legs) hit 91.8% against a 91.6c mid.
- A blow-up veto. The only cell above z 2 is the reverse of the hypothesis: pitcher below and opponent below the season centre, 185 legs, 95.1% against 91.3c (+3.8, SE 1.7). It is one of about 40 chase cells read and goes to shadow as a lead (§9), not a rule.
- A model gate on top of the mid. The CLA-166 box model did not improve on the mid for floors (Brier 0.0741 against 0.0725).
- Any pitch-type or lineup-weighted claim. Pitch-level data is on disk for one day only, as in the two earlier briefs [P].

## 2. Scope, data and method

**Scope.** MLB only, because MLB-02 is a pitching statistic. The other five core sports have no chase analogue and are not touched. No soccer, tennis or UFC.

**Inputs [M].**

| File | Content |
|---|---|
| `CLA-256_scripts/shadow_legs_twin_2026.jsonl` | 28,034 real 2026 Kalshi strikeout legs (plain series), pre-game bid and ask, width 5c or less, 184 slate dates from 2026-03-25 to 2026-09-27, with the as-of chase tag |
| `CLA-256_scripts/k_legs_2026.jsonl` | The same legs with the CLA-166 walk-forward model probabilities (`B0`, `B1`) |
| `CLA-351_scripts/starters351.jsonl` | Built here: one row per starter per game (4,423 rows) with the safest floor and the tightest ceiling |

No database was opened. No network call was made. No result from a game on or after 2026-12-27 was read.

**Tools.** Every `python3` form was refused in this runner, so all numbers come from inline `jq` programs (saved under `CLA-351_scripts/`). A Python port of the rule stage exists there and was **not executed**.

**Method.**
- A **floor** is a YES leg on a strikeout rung with a pre-game ask of 90c or more. A starter's **safest floor** is his lowest such rung. Only 35 of the 2,072 floor legs are a second rung on the same starter, so "one floor per starter" (2,037 legs) is nearly the full set.
- A **ceiling** is a NO leg with a NO ask (1 − YES bid) of 90c or more.
- Residual = hit − mid. Standard errors are clustered by slate date: sqrt of the sum over dates of the squared within-date residual sums, divided by n.
- Everything is as-of. Chase features use only games on earlier dates (CLA-166 §3). The tag is the third of `ch_sum` among starts on earlier dates of the same season (CLA-256 stage D). Quotes are pre-game.
- Chronological splits: month tables and half-season splits here; the five-fold monthly walk-forward tilt is in CLA-256 §6.3 and the three-season model walk-forward in CLA-166 §4.

**What this sample can detect.** With 2,037 floors the high-minus-low contrast has an SE of about 1.5 points. A real effect smaller than 3 points per season cannot be separated from zero here.

## 3. Feature definitions

Unchanged from CLA-166 §3, restated so the rule stage is self-contained.

```
osw_hat = swing − (iz_pitch − iz_called / r)          r = 0.867, re-estimated each season
shr(x, n; q, m) = (x + m·q) / (n + m)
dev(x, n; q, m) = logit(shr) − logit(q)

f_pch  = dev(osw_hat_p, oz_pitch_p; q_chase, 400)     chase the starter induces
f_och  = dev(osw_hat_o, oz_pitch_o; q_chase, 1500)    chase the opposing team gives
both   −= as-of season mean over earlier starts       (centring)
ch_sum = f_pch + f_och                                "chase match"
```

Tag (`ch_cls`): `warmup` until 150 earlier starts of the season exist; then `lo` if `ch_sum` is at or below the lower as-of third, `hi` if above the upper third, else `mid`.

Price classes used by the rules, from the safest floor's ask: `FLOOR_96` (96c+), `FLOOR_93` (93 to 95c), `FLOOR_90` (90 to 92c), `NONE`.

## 4. Results

### 4.1 Chase cells, one floor per starter [M]

| Tag | n | Ask | Mid | Hit | Hit − mid (SE) |
|---|---|---|---|---|---|
| High | 945 | 92.8 | 91.6 | 92.0% | +0.4 (0.9) |
| Middle | 614 | 92.6 | 91.4 | 91.7% | +0.3 (1.1) |
| Low | 467 | 92.5 | 91.3 | 92.5% | +1.2 (1.1) |
| Warm-up | 11 | 92.7 | 91.5 | 100% | — |

High minus low: −0.9 point (SE about 1.5, treating the two groups as independent). Restricted to floors at 93c+: high 491 legs −0.1 (SE 1.1), middle 300 legs −0.5 (1.5), low 205 legs +1.2 (1.5).

By sign of each centred feature:

| Starter's induced chase | Opponent's chase | n | Mid | Hit | Hit − mid (SE) |
|---|---|---|---|---|---|
| Above centre | Above centre (the "chase match" cell) | 1,000 | 91.6 | 91.8% | +0.2 (0.9) |
| Above | Below | 385 | 91.7 | 92.5% | +0.8 (1.3) |
| Below | Above | 467 | 91.2 | 91.0% | −0.2 (1.2) |
| Below | Below | 185 | 91.3 | 95.1% | +3.8 (1.7) |

The below/below cell keeps its sign in both halves: +4.2 (SE 2.3, 113 legs) through June and +3.3 (SE 2.6, 72 legs) from July. CLA-166 saw the same lean toward low-chase opponents on its model lock set [P]. It is still one cell at z 2.2 among about 40, in the direction nobody predicted. Half the legs fall in the above/above cell because the twin's level drifts upward within 2026 [P].

### 4.2 Price bands and calibration [M]

| Class | n | Ask | Mid | Hit | Hit − mid (SE) | Hit − ask | Brier of mid |
|---|---|---|---|---|---|---|---|
| `FLOOR_90` | 1,035 | 91.0 | 90.1 | 91.1% | +1.0 (0.9) | +0.1 | 0.0808 |
| `FLOOR_93` | 818 | 93.9 | 92.6 | 92.5% | 0.0 (0.9) | −1.3 | 0.0691 |
| `FLOOR_96` | 184 | 96.3 | 94.5 | 95.1% | +0.6 (1.5) | −1.2 | 0.0464 |
| All | 2,037 | 92.7 | 91.5 | 92.0% | +0.6 (0.6) | −0.6 | 0.0730 |

Reliability by ask cent (2,002 legs that also carry a model probability):

| Ask | n | Mid | Hit | Hit − mid (SE) |
|---|---|---|---|---|
| 90c | 321 | 89.0 | 88.8% | −0.2 (1.9) |
| 91c | 348 | 90.1 | 91.4% | +1.3 (1.4) |
| 92c | 352 | 91.1 | 93.5% | +2.4 (1.2) |
| 93c | 314 | 91.9 | 92.0% | +0.1 (1.6) |
| 94c | 279 | 92.6 | 92.8% | +0.2 (1.4) |
| 95c | 206 | 93.6 | 92.7% | −0.8 (1.9) |
| 96c | 126 | 94.2 | 94.4% | +0.3 (1.9) |
| 97c | 52 | 95.1 | 96.2% | +1.0 (2.7) |
| 98–99c | 4 | 96.8 | 100% | — |

A constant forecast at the pooled hit rate scores 0.0732, so within this narrow band the mid adds almost no ranking. What it adds is the right level.

**Model against the mid.** Brier: mid 0.0725, `B1` 0.0741, min(mid, `B1`) 0.0741 (no standard error computed for the differences). Floors the model also rates 90%+ (954 legs) hit 93.3% against a 92.0c mid (+1.3, SE 0.8); floors it rates under 85% (331 legs) hit 89.7% against 90.7c (−0.9, SE 1.8). The contrast is +2.2 points (SE about 2.0). Model agreement is not a gate.

**Quote width.** Hit − mid by width: 1c +1.1 (746 legs), 2c +0.5 (402), 3c −1.6 (388), 4c +1.9 (354), 5c +1.8 (112). No pattern. Wide quotes cost only through the ask.

### 4.3 Rung and star floors [M]

| Safest floor's rung | n | Ask | Mid | Hit | Hit − mid (SE) |
|---|---|---|---|---|---|
| 1+ | 35 | 93.0 | 91.9 | 88.6% | −3.3 (5.2) |
| 2+ | 936 | 92.8 | 91.6 | 93.4% | +1.8 (0.8) |
| 3+ | 781 | 92.5 | 91.3 | 91.4% | +0.1 (0.9) |
| 4+ | 251 | 92.6 | 91.4 | 89.2% | −2.2 (2.1) |
| 5+ | 33 | 92.2 | 91.2 | 93.9% | +2.7 (4.1) |

A 4+ or higher rung priced at 90c+ belongs to a high-strikeout starter. Those star floors (285 legs) hit 89.8% against a 91.4c mid (−1.5, SE 2.0) and a 92.5c ask. Inside the high chase tag they hit 88.8% on 214 legs (−2.7, SE 2.3). Star strikeout floors are not safer when the chase match is high.

The 2+ against 4+ gap is 3.9 points (SE 2.3, z 1.7) with the same sign in both halves. It is a lead [H], not a rule.

### 4.4 Independence [M]

Residuals of one floor per starter, variance 0.0731.

| Pair type | Pairs | Residual correlation (SE) | Both missed: observed / expected | Both hit: observed / expected |
|---|---|---|---|---|
| Opposing starters, same game | 523 | +0.015 (0.045, date-clustered; 0.047 unclustered) | 4 / 3.8 | 443 / 437.6 |
| Different games, same slate | 12,720 | +0.003 (0.010) | — | — |

There is no shared umpire, weather or slate factor large enough to see in strikeout floors. Not tested here: a strikeout floor paired with a batter leg, a game total or a side in the same game. Those pairs keep the existing same-game policy [U].

### 4.5 Blocks of floors: multiplier efficiency [M]

One floor per game, chosen on each slate before first pitch.

| Block | Slates | All hit (SE) | Product of mids | Product of asks | Leg hit | Leg mid |
|---|---|---|---|---|---|---|
| 2 by highest ask | 171 | 87.7% (2.5) | 87.5% | 90.4% | 93.9% | 93.6% |
| 3 by highest ask | 164 | 81.7% (3.0) | 81.3% | 85.1% | 93.5% | 93.3% |
| 4 by highest ask | 157 | 77.1% (3.4) | 75.0% | 79.6% | 93.6% | 93.0% |
| 6 by highest ask | 138 | 62.3% (4.1) | 63.6% | 69.1% | 92.3% | 92.7% |
| 3 by highest chase match | 164 | 79.3% (3.2) | 77.7% | 80.8% | 92.3% | 91.9% |
| 3 by lowest chase match | 164 | 78.0% (3.2) | 77.0% | 80.1% | 92.1% | 91.6% |
| 4 by highest chase match | 157 | 75.8% (3.4) | 71.2% | 75.1% | 92.8% | 91.9% |
| 4 by lowest chase match | 157 | 71.3% (3.6) | 70.5% | 74.4% | 91.9% | 91.6% |

The product of mids is right at every size. The product of asks overstates the all-hit rate by 2.5 to 6.8 points. Choosing by chase, in either direction, gives a lower all-hit rate than choosing by ask.

**Ties at the ask.** Asks are whole cents, so the last place in a block is often a tie: on 78 of 171 two-floor slates, 62 of 164 three-floor slates, 80 of 157 four-floor slates and 71 of 138 six-floor slates. The table breaks ties by lower pitcher id, which is arbitrary. Broken the other way, the all-hit rates are 88.9%, 82.9%, 77.7% and 62.3% against products of mids of 87.5%, 81.3%, 75.0% and 63.5%. The conclusion does not depend on the tie-break; the second decimal does.

Payout gained per unit of hit probability given up, ln(1/ask) ÷ −ln(hit): `FLOOR_90` 1.01, `FLOOR_93` 0.82, `FLOOR_96` 0.75. A ratio under 1 means the leg costs more probability than it pays. The `FLOOR_96` figure is loose: its hit rate has an SE of 1.5 points, which puts the ratio anywhere from about 0.56 to 1.04.

### 4.6 Slate capacity [M]

Per slate date (184 dates; median 26 quoted starters):

| Class | Mean starters | Median | Dates with none | Dates with enough |
|---|---|---|---|---|
| Any floor (90c+) | 11.1 | 12 | 5 | 4 or more on 160 |
| 93c+ | 5.4 | 5 | 14 | 4 or more on 126 |
| 96c+ | 1.0 | 1 | 90 | 2 or more on 50 |

Distinct games holding a 93c+ floor: median 4; two or more on 155 dates. Medians are lower medians (184 dates is an even count).

These are plain-series asks. In the December NBA book the Protected ask ran about 1.8c above the standard ask at the same mid [P, CLA-303]. If MLB behaves the same way, a 96c Protected ask would admit legs the plain book prices near 94c, which hit about 93%. That is not verified for MLB [U].

### 4.7 NO ceilings [M]

| Set | n | NO ask | NO mid | Hit | Hit − mid (SE) |
|---|---|---|---|---|---|
| Tightest ceiling per starter | 3,944 | 93.2 | 92.2 | 91.2% | −1.0 (0.4) |
| Safest ceiling per starter | 3,944 | 95.0 | 94.0 | 93.3% | −0.7 (0.4) |
| Tightest, first week (Mar 25 – Apr 1) | 78 | 94.8 | 93.0 | 83.3% | −9.6 (2.5) |
| Tightest, high / middle / low tag | 1,715 / 1,187 / 964 | 93.0 / 93.2 / 93.2 | 92.1 / 92.2 / 92.2 | 91.9 / 90.4 / 91.5% | −0.2 / −1.8 / −0.7 |

Ceilings run 1.1 to 2.8 points under the NO ask in every chase tag, and the high tag is the best of the three. A chase-based blow-up veto would have removed the better legs.

### 4.8 Chronological stability [M]

Safest floor per starter, by month:

| Month | n | Mid | Hit | Hit − mid (SE) |
|---|---|---|---|---|
| Mar (7 days) | 11 | 91.5 | 100% | — |
| Apr | 187 | 91.2 | 93.6% | +2.4 (1.7) |
| May | 305 | 91.5 | 90.2% | −1.3 (2.1) |
| Jun | 426 | 91.6 | 93.7% | +2.1 (1.1) |
| Jul | 400 | 91.6 | 92.0% | +0.4 (1.2) |
| Aug | 424 | 91.4 | 92.9% | +1.5 (1.2) |
| Sep | 284 | 91.5 | 89.1% | −2.4 (1.7) |

Half-seasons: +1.1 (SE 1.0, 929 legs) through June; +0.1 (SE 0.8, 1,108 legs) from July. September is the weakest month (z −1.4); worth a watch tag, not a rule [H].

**Replay of rule R9 (Dabble eligibility).** All floors at 93c+: 1,002 legs, mid 92.9, hit 93.0%. The two highest-ask floors on each slate: 327 legs on 170 dates, 93.9% against a 93.7c mid; both hit on 87.9% of 157 two-leg slates against 88.0% from the product of mids. The second place is a tie at the ask on 71 of the 170 dates. Under three other tie-breaks (higher pitcher id, lower rung, higher mid) the leg hit rate is 94.2% to 94.8% and the both-hit rate 88.5% to 89.8%, all within one standard error (about 2.6 points) of the product of mids.

### 4.9 Right tail, tail totals and walks [P]

Not re-run; the legs and tags are the same as in the earlier briefs.

- Right tail (YES at 8+ strikeouts): the market already prices the gradient, 14.4c in the high tag against 10.0c in the low tag; residuals +0.3, +1.8, +1.6 (CLA-256 §6.3).
- Tail totals: no Brier gain over the closing-line model on four tail legs, 3,967 games (CLA-166 §6).
- Walk ladders: the one positive model result, Brier −3.4e-4 (z −4.0) (CLA-166 §4.1). No priced pitcher-walks market was found on disk. `KXMLBWALK` in `research/mlb_specialist/PLAN.md:48` sits in the batter-prop row [M].

## 5. Rules by product

### 5.1 Kalshi protected combos (100x, 250x, 500x, 1000x)

The data gives no reason to treat the four ladders differently, so one rule set covers all of them.

1. **Eligibility (R2).** A YES strikeout floor needs a Protected series and a Protected ask of 96c or more. Whether Kalshi lists a Protected strikeout series for MLB is unverified [U]: the series table on disk is a December snapshot with no MLB series. If none exists on Opening Day, MLB YES player props stay off Kalshi tickets and MLB contributes only game-level legs.
2. **Count (R6).** At most 2 strikeout floors per ticket. On a typical slate only one starter qualifies, and each floor gives up about 5% of ticket hit probability for about 4% more payout.
3. **One rung per starter (R4).** If the starter is at his cap, take a different starter at 96c+. If there is none (134 of 184 dates had fewer than two), the ticket carries no strikeout floor.
4. **Opposing starters (R5).** Allowed together. Carry no correlation haircut between them.
5. **Exposure (R7).** For a wave of ten $2.50 tickets ($25): one starter on at most $7.50 (three tickets), one game on at most $10.00 (four tickets).
6. **Probability carried (R8).** The plain-series pre-game mid. The ticket's strikeout block is the product of those mids.
7. **Never:** a NO ceiling (R3); a floor chosen, promoted or dropped because of its chase tag (R1); a longshot strikeout rung picked on chase (R10).

### 5.2 Dabble 16-leg slips

1. Exactly 16 legs (standing).
2. A strikeout leg is eligible only when Kalshi quotes the equivalent rung at 93c or more (R9). A Dabble "over X.5" maps to the Kalshi "X+1 or more" rung. A main-line strikeout prop near even money fails this test and is excluded.
3. At most 2 strikeout legs per slip, from different starters, picked by highest Kalshi ask. Opposing starters are allowed.
4. Carry the Kalshi mid as the leg probability.
5. Chase tag is logged and ignored.

Whether Dabble lists pitcher strikeout lines in this form is unverified: none of the board snapshots in `data/dabble_board/` mentions strikeouts [M], and they end before any MLB slate [U].

### 5.3 Protected star floors, right tail, boosters

- **Star floors.** No chase preference. High-rung floors on high-strikeout starters under-hit their price slightly (§4.3); prefer the highest ask, which is usually a 2+ rung.
- **Right-tail breakouts.** No chase tilt (R10).
- **Tail-total and spread boosters.** Chase is not an input. The tag may ride along in the log.

## 6. Worked examples

All quotes are real plain-series pre-game quotes from the 2026-06-16 slate [M]. Twenty-six starters had a floor at 90c+; three were at 96c+.

| Starter (id) | Game | Rung | Ask | Mid | Class | Chase tag | Result |
|---|---|---|---|---|---|---|---|
| 678022 | 824991 | 2+ | 97c | 95.0 | `FLOOR_96` | high | hit |
| 805673 | 822888 | 2+ | 97c | 95.0 | `FLOOR_96` | middle | hit |
| 687064 | 823128 | 2+ | 96c | 93.5 | `FLOOR_96` | high | hit |
| 672282 | 825070 | 2+ | 95c | 94.5 | `FLOOR_93` | high | hit |
| 518876 | 825070 | 2+ | 94c | 93.5 | `FLOOR_93` | high | hit |
| 650633 | 823045 | 2+ | 92c | 91.0 | `FLOOR_90` | middle | miss |

**A. Kalshi 250x ticket with one strikeout anchor.** Assume a Protected series quotes starter 678022 at 96c or more [U]. The ticket takes his 2+ floor and carries 0.95, not 0.97. In a wave of ten $2.50 tickets he may sit on three ($7.50). The fourth ticket that wants a strikeout floor takes 805673 or 687064. It does not take 678022 at 3+.

**B. Chase does not break the tie.** The three 96c+ starters are tagged high, middle, high. The order is ask, then pitcher id. Over the season, three floors picked by highest chase match all hit 79.3% of the time against 81.7% for three picked by ask.

**C. Opposing starters.** Game 825070 has both starters at 93c+. On a Dabble slip both may be used; the pair carries 0.945 × 0.935 = 0.884. On Kalshi neither clears 96c, so neither is eligible.

**D. Dabble 16-leg arithmetic.** Sixteen legs at 96% survive 52.0%. Swap two of them for the slate's two highest-ask strikeout floors (season both-hit rate 87.9%, or up to 89.8% under another tie-break): 0.96^14 × 0.879 = 49.6%, up to 50.7%. Swap four: 0.96^12 × 0.939^4 = 47.6%. Each pair of strikeout floors costs between 1.3 and 2.4 points of slip survival, which is why the cap is 2 and why a 96%+ leg from another sport is preferred when one is available.

**E. Tickets the lint blocks.** A NO on 678022 at 8+ (`MLB02_NO_CEILING`). A plain-series YES on any starter (`MLB02_PLAIN_YES`). A Protected YES on a starter quoted under 96c (`MLB02_PROT_UNDER_96`). 678022 at 2+ and 3+ together (`MLB02_NESTED_RUNG`). Three strikeout floors (`MLB02_K_LEG_CAP`). A Dabble slip of 15 legs (`MLB02_DABBLE_LEGS_NE_16`). The lint stage was run on thirteen fixture tickets built from this slate (`tests/fixture_tickets.jsonl`): three pass, eight return exactly one block code each, two return one warning each [M].

**E2. Exposure ledger.** In the fixture wave of ten $2.50 tickets, starter 678022 sits on four ($10.00, 40% of $25) and his game on five ($12.50, 50%). Both rows breach (`MLB02_STARTER_CAP`, `MLB02_GAME_CAP`), so the fourth ticket must switch starter [M].

**F. Post-mortem.** Starter 650633 missed a 2+ floor priced at 92c, tagged middle. A missed strikeout floor is not explained by chase: same-game chase surplus goes with fewer walks (r −0.36), not with strikeouts (r +0.11) [P, CLA-256 §6.4]. The post-mortem row records batters faced and strikeouts first, and the chase tag last.

## 7. Prototype

### 7.1 Stages

| Stage | Input | Output | Ran? |
|---|---|---|---|
| Extract (`p2_starter_extract.jq`) | leg table | `starters351.jsonl`, one row per starter per game | jq, yes |
| R rules (`stage_r_rules.jq`) | starter rows | `shadow_rules_2026.jsonl`, 4,423 rows | jq, yes |
| L lint (`stage_l_lint.jq`) | one ticket per line | lint row per ticket | jq, on 13 fixture tickets |
| X exposure (`stage_x_exposure.jq`) | all tickets of a wave | dollars and share per starter and per game | jq, on one fixture wave of 10 tickets |
| Python port (`mlb02_rules.py`, `test_mlb02_rules.py`, 15 tests) | same | same | **not executed**; read line by line against the three jq stages, no mismatch found |

The fixtures set `is_prot` by assumption, since no MLB Protected quote exists on disk. The lint counts a leg as a non-strikeout leg only when its `kind` is `"other"`; an adapter in front of it must map every other leg type to that value.

### 7.2 Pseudocode

```python
def k_class(ask):
    if ask is None:      return "NONE"
    if ask >= 0.96:      return "FLOOR_96"
    if ask >= 0.93:      return "FLOOR_93"
    if ask >= 0.90:      return "FLOOR_90"
    return "NONE"

def rules_row(starter):                       # one starter, one game, pre-game quotes only
    floor = lowest_rung(starter.legs, yes_ask >= 0.90)
    cls = k_class(floor.ask if floor else None)
    return dict(
        schema="cla351.mlb02.rules.v1",
        ch_cls=starter.tag, ch_sum=starter.ch_sum, chase_action="none",   # R1
        floor_rung=floor.rung, floor_ask=floor.ask, floor_mid=floor.mid,
        p_leg=floor.mid,                                                  # R8
        k_class=cls,
        kalshi_use="PROT_ONLY" if cls == "FLOOR_96" else "LOG_ONLY",      # R2
        dabble_use="ELIGIBLE_MAX2" if cls in ("FLOOR_96", "FLOOR_93") else "LOG_ONLY",  # R9
        ceiling_use="BLOCK")                                              # R3

def lint(ticket):
    k = [l for l in ticket.legs if l.kind == "pitcher_k"]
    codes = set()
    for l in k:
        if l.side == "no":                                   codes.add("MLB02_NO_CEILING")
        if ticket.venue == "kalshi" and l.side == "yes":
            if not l.is_prot:                                codes.add("MLB02_PLAIN_YES")
            elif l.ask is None or l.ask < 0.96:              codes.add("MLB02_PROT_UNDER_96")
        if ticket.venue == "dabble" and l.side == "yes" and (l.ask is None or l.ask < 0.93):
                                                             codes.add("MLB02_DABBLE_UNDER_93")
        if l.p_leg is not None and l.p_leg > l.mid:          codes.add("MLB02_ASK_ANCHOR")      # warn
    if repeats(k, key=(slate_date, game_pk, pitcher_id)):    codes.add("MLB02_NESTED_RUNG")
    if len(k) > 2:                                           codes.add("MLB02_K_LEG_CAP")
    if ticket.venue == "dabble" and len(ticket.legs) != 16:  codes.add("MLB02_DABBLE_LEGS_NE_16")
    if any(l.chase_action not in (None, "none") for l in ticket.legs):
                                                             codes.add("MLB02_CHASE_GATE")
    if shares_game(k, other_legs(ticket)):                   codes.add("MLB02_SAME_GAME_OTHER") # warn
    if opposing_starters(k):                                 codes.add("MLB02_OPPOSING_STARTERS_OK")  # info
    return verdict(codes)                                    # BLOCK > WARN > PASS

def exposure(wave):                                          # R7
    total = sum(t.stake_dollars for t in wave)
    for starter, dollars in dollars_by_starter(wave):  breach = dollars / total > 0.30
    for game, dollars in dollars_by_game(wave):        breach = dollars / total > 0.40
```

### 7.3 Shadow-output schemas

**`cla351.mlb02.rules.v1`** — one row per probable starter per slate, written before first pitch.

| Field | Type | Note |
|---|---|---|
| `slate_date`, `game_pk`, `pitcher_id` | date, int, int | key |
| `ch_cls` | `hi` / `mid` / `lo` / `warmup` / `drift` | log only |
| `ch_sum`, `f_pch`, `f_och` | float | centred logit deviations |
| `chase_action` | string | always `"none"`; any other value is a lint error |
| `floor_rung`, `floor_ask`, `floor_mid` | int, float, float | safest floor, null if none |
| `p_leg` | float | equals `floor_mid` |
| `k_class` | `FLOOR_96` / `FLOOR_93` / `FLOOR_90` / `NONE` | from the ask |
| `ask_rank` | int | 1 = highest ask on the slate; ties by lower pitcher id in v1, which is arbitrary (§4.5). A later version should break ties by higher mid, then lower rung [H] |
| `kalshi_use` | `PROT_ONLY` / `LOG_ONLY` | `PROT_ONLY` still needs a Protected quote at 96c+ |
| `dabble_use` | `ELIGIBLE_MAX2` / `LOG_ONLY` | |
| `ceiling_use` | `BLOCK` | constant |
| `y_floor` | 0 / 1 | replay only; absent in a live shadow row |

**`cla351.mlb02.lint.v1`** — one row per ticket: `ticket_id`, `venue`, `n_legs`, `n_k_legs`, `codes`, `verdict` (`BLOCK` / `WARN` / `PASS`), `p_k_block` (product of mids over strikeout legs).

**`cla351.mlb02.exposure.v1`** — one row per starter and per game in a wave: `slate_date`, `pitcher_id` or `game_pk`, `dollars`, `share`, `breach`, `code` (`MLB02_STARTER_CAP` / `MLB02_GAME_CAP`).

No placer, gate or builder reads any of these.

### 7.4 Replay of stage R on 2026 [M]

4,423 rows: `FLOOR_90` 1,035 (hit 91.1%), `FLOOR_93` 818 (92.5%), `FLOOR_96` 184 (95.1%), `NONE` 2,386. `kalshi_use = PROT_ONLY` on 184 rows. `dabble_use = ELIGIBLE_MAX2` on 1,002 rows.

In this replay `kalshi_use` is derived from the plain-series ask, because that is the only quote on disk. In a live shadow row it must be derived from the Protected quote.

Exposure fixture: a starter on exactly 30% of the wave is not a breach; the test is strictly greater than the cap.

## 8. Pre-bet audit and post-mortem

**Pre-bet, per ticket.** Run the lint; a `BLOCK` verdict stops the ticket in shadow. Snapshot the rules row for every strikeout leg next to the immutable pre-bet snapshot: quotes, `p_leg`, `k_class`, `ch_cls`. Run the exposure ledger over the wave before the first ticket.

**Pre-bet, per slate.** Report the count of `FLOOR_96` and `FLOOR_93` starters and the tag balance over the last 300 tagged starts (R11).

**Post-mortem, per missed strikeout floor.** Record in this order: batters faced and innings (early exit or not), strikeouts against the rung, the pre-game mid, then `ch_cls` and the CLA-256 chase surplus or shortfall tag. Chase is recorded so the null can keep being checked, not because it explains the miss.

**Post-mortem, per month.** Rebuild §4.1 and §4.2 on the month's legs and append them to the forward ledger (§9).

## 9. Promotion criteria and forward test

The 2026 Kalshi strikeout legs have now been read by three briefs. They are spent as evidence; the 2027 season is the holdout.

**Rules that restate standing orders (R2, R3, R4)** need no promotion.

**New shadow rules (R5, R8, R9)** are predictions that 2027 can falsify. Each is written before any 2027 game:

| Prediction | Fails if, after 60+ slate dates |
|---|---|
| Floors hit within 2 points of the mid in each price class | any class with 300+ legs is off by more than 2 points at z 2 or more |
| Opposing-starter residual correlation is under 0.10 | estimate above 0.10 at z 2 or more |
| Two-floor blocks hit within 5 points of the product of mids | gap above 5 points at z 2 or more |
| High-minus-low chase contrast is inside ±3 points | outside that band at z 2 or more |

**Chase as a selector** has no promotion path from the twin. A season supplies about 2,000 floors and a contrast SE near 1.5 points, so the standing forward t-stat of 3.0 needs a true effect of about 4.4 points in one season. The measured contrast is −0.9. Reopen only when pitch-level rows (pitch type, zone, count, batter) for 2024 to 2026 are on disk, then follow CLA-166 §8.3.

**Two shadow leads**, logged and nothing more:

| Lead | 2026 | Needs |
|---|---|---|
| L1: floors where starter and opponent are both below the chase centre | 185 legs, +3.8 (SE 1.7) | forward t of 3.0 or more on 350+ legs, same sign in both halves; about two seasons at this rate |
| L2: 2+ rung floors against 4+ rung floors at the same price | +3.9 (SE 2.3) | forward t of 3.0 or more; single-contract paper test first |

Any promotion also needs Blaine's yes, a paper test on single contracts, and an entry in the multiple-testing ledger.

## 10. Limits and ledger

- **Plain series only.** Every quote here is from the standard strikeout series. No MLB Protected quote has been seen, and the existence of the series is unverified [U].
- **One season of prices.** All Kalshi evidence is 2026.
- **Twin, not pitch data.** Chase is rebuilt from pitcher-game counts (correlation with truth 0.90 on one day [P]). Pitch type, count and lineup weighting are untested across days.
- **Caps R6 and R7 are judgement.** They follow from supply and from the cost of one leg, not from a ticket-level backtest. No placed MLB ticket exists to replay.
- **Dabble is unobserved for MLB.** No Dabble strikeout line is on disk.
- **Standard errors.** Contrasts between two groups treat the groups as independent although they share slate dates. Brier differences between the mid and the model carry no standard error.
- **Quotes.** Pre-game candle bid and ask; depth and fill size are unknown [P].
- **Duplicate rows in the leg table.** Eleven leg keys (date, game, pitcher, rung) appear twice, all in game 824816 on 2026-07-09. None is a floor. Two are ceilings, so two starters carry a doubled ceiling row; the ceiling hit rates in §4.7 are unchanged at the precision shown. The 5,552 ceiling legs counted in the earlier briefs include those two.
- **Ties.** Top-k replays depend on an arbitrary tie-break at the ask (§4.5, §4.8); ranges are given there.
- **Python.** The port and its tests were written and not run.

**Multiple-testing ledger.** About 80 cells were read in this session, about 40 of them chase cells. Chase cells at |z| of 2 or more: the below/below cell (z 2.2) and the middle-tag ceiling residual (z −2.3, not monotone). About two would be expected by chance. Other cells at |z| of 2 or more: the 2+ rung (z 2.1), the 92c ask cent (z 2.0), and the ceiling shortfall, which repeats a known result. Earlier looks at the same legs: CLA-166 (seven models, five markets, three folds, bucket tables) and CLA-256 (five folds, thirds).

## 11. Files

All under `research/claude_architect/reports/CLA-351_scripts/`.

| File | Content |
|---|---|
| `starters351.jsonl` | 4,423 starter rows: tag, features, safest and tightest floor, tightest and safest ceiling |
| `shadow_rules_2026.jsonl` | Stage R output on 2026 |
| `res_p1_floors_by_band.json` | All floor legs by band and rung |
| `res_p3a_slate_capacity.json` | §4.6 |
| `res_p3b_starter_floor_cells.json` | §4.1, §4.2, §4.3, §4.8 |
| `res_p4_dependence_tight.json` | §4.4 |
| `res_p5_blocks.json` | §4.5 |
| `res_p6_halves_ceilings.json` | Half-season splits, §4.7, star floors |
| `res_p7_rule_replay.json` | §7.4 and the Dabble top-two replay |
| `res_p8_model_width.json` | Model agreement, quote width, reliability by cent |
| `res_s1_top2_tiebreak.json`, `res_s2_blocks_tiebreak.json`, `res_s3_same_game_cluster_se.json` | Tie-break sensitivity of the block replays; date-clustered SE of the same-game correlation |
| `*.jq` | One-line program bodies; run by pasting inline (`jq -f` is refused here) |
| `stage_l_lint.jq`, `stage_x_exposure.jq`, `tests/` | Lint and exposure stages with fixtures and goldens |
| `mlb02_rules.py`, `test_mlb02_rules.py` | Python port and tests, not executed |
| `README.md` | What ran, what did not, traps |
