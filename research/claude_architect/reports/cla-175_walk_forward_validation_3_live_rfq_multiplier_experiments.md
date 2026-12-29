# CLA-175 — Walk-forward validation of "3. Live RFQ multiplier experiments" (GB-145)

**Worker:** Claude Architect, Worker 2 · **Written:** 2026-12-27, 1:02–1:30 AM PT · **Mode:** research only
**Source under test:** `research/discovery/all_sport_booster_universe.md` §3 (40 quote requests sent 5:06–5:19 PM PT on Dec 26, 2026; none accepted)
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB. The two soccer legs in the experiment are left out of every table.

---

## 0. Verdict

**Reject as a leg-accuracy input. Keep one narrow piece as a pre-bet price check, in shadow.**

Section 3 of GB-145 is a pricing experiment. It says how much payout a combo quote gives for an added leg. It says nothing about whether the leg hits, and the chronological tests below confirm that it carries no such information.

| Question | Result | Verdict |
|---|---|---|
| Does knowing a leg is "independent" (the only leg from its game on the ticket) improve hit rate or calibration? | All six sports: independent legs hit 90.4% at a 90.5c ask, same-game legs 90.6% at 90.6c. Walk-forward Brier from Dec 1 (n = 3,834): ask 0.08915, class offset 0.08910, class offset with the flag 0.08914. Dec 26 holdout (n = 291): ask 0.09788, class offset 0.09728, with the flag 0.09723. | **Reject** |
| Protected floors (`*PROT` YES) | Hit 86.9% at a 91.2c ask (−4.3 points, SE 0.8, n = 589). Dec 26 holdout: 88.5% at 91.9c (n = 174). The RFQ findings do not address this and do not fix it. | No gain |
| NO ceilings | Hit 91.3% at 90.8c when same-game (n = 2,657), 93.8% at 90.0c when independent (n = 112, SE 3.3). No reliable difference. | No gain |
| Tail-total and spread boosters | Independent: 89.5% at 90.6c (n = 352). Same-game: 90.4% at 89.9c (n = 563). NHL NO Over 9.5 hits 92.3–92.9% in each of four seasons, which is what the 92–94c asks already imply. | No gain |
| "Independent legs are paid at the product of asks" | Holds on short tickets: 21 real fills under 25x, median error 3.9%, bias −0.9%. Fails as tickets lengthen: mean absolute log error 0.26 at 25–300x and 1.10 at 300x and above (the price is about 3 times the product). | **Shadow**, short tickets only |
| "Same-game legs get 92–96% credit" | Not reproduced on real fills. Charging 5.7% per same-game leg over-predicts the price by a factor of 3 on the 122 fills placed before the experiment. It roughly fits four in-game tickets from late Dec 26. Realized dependence between different-player same-game legs is 0.007 (SE 0.005), which would justify a charge of about 0.1%. | **Reject the constant** |
| "A 99–100c leg can drive the best maker away" | In the session the reference maker was absent on 4 of 7 such tickets against 2 of 27 others. No later quote log exists to test it forward. Separately, placed 97–99c legs hit 96.0% against a 97.7c mean ask (n = 299). | Not testable forward; **do not pad** with 97c+ legs |
| The experiment's own tickets | The 4-leg base hit. Of 16 in-scope added legs, 12 hit against 15.2 expected at their asks. 12 of 18 independent variants and 8 of 12 same-game variants would have won. | One evening; read as a caution |

One lead survives as a shadow flag, not a promotion: outside NCAAB, legs that were the only leg from their game out-hit their asks by 4.0 points (SE 1.9, n = 230, 28 dates), with the same size before and after Dec 1. NCAAB shows the opposite sign. Section 4.4 explains why I do not treat it as an effect of independence.

**What to do with it.** Do not add booster legs to raise a payout when the goal is ticket survival. Do log the quote-to-product ratio on every ticket (schema in §10) so the pricing questions can be settled with real fills.

---

## 1. What was tested and with what

### 1.1 Claims in the source

GB-145 §3 added one leg (or three) to a 4-leg `*PROT` base ticket and read every maker's quote. Its findings: (1) independent legs get 99–101% of their standalone odds; (2) same-game legs get 92–96%; (3) a 99–100c leg can lower the best quote by removing the best maker; (4) makers behave differently; (5) prices sit on a 0.1c grid. Its practical rule: stack independent 85–99c legs, avoid same-game additions, re-quote after each addition.

### 1.2 Data

| Source | Use | Size |
|---|---|---|
| `data/real_kalshi_combos.jsonl` (ledger regraded 11:12 PM PT Dec 26) → `CLA-175_scripts/tl.jsonl` | Placed legs with ask at placement and outcome | 561 graded tickets, 67 slates, 18,202 graded ticket-leg rows, Sep 23 – Dec 26 |
| `research/discovery/gb145_rfq_experiments/` → `CLA-076_scripts/rfq_flat.jsonl` | The 40 quote requests with every maker's quote | 6 base, 34 variants |
| `research/live_game/capture/2026-12-26.jsonl` | Dec 26 final scores, to grade the experiment's legs | 21 finals |
| `CLA-084_scripts/g_hist.jsonl`, `g_2026.jsonl` | Exact NHL final scores | 4,535 games, 2023-24 to Dec 22, 2026 |
| `CLA-173_scripts/dec26.jsonl` | One player outcome not on a placed ticket | 1 leg |

### 1.3 How the walk-forward was run

- Every prediction for a date uses only rows dated earlier. Offsets are shrunk: `sum(hit − ask) / (n + 200)`.
- Test window: Dec 1 – Dec 26. Dec 26 is also reported alone, because every Dec 26 outcome was decided after the experiment ran.
- Legs are counted once per market, side and independence flag (5,477 rows at 85–99c), not once per ticket. Standard errors are clustered by game date.
- Chronological folds: F1 to Nov 30, F2 Dec 1–14, F3 Dec 15–25, H Dec 26.

### 1.4 Constraints

`python3` and DuckDB are refused in this runner, so all arithmetic is single-line `jq`; programs and check values are in `CLA-175_scripts/README.md`. No quote request was sent: quote and order endpoints are reserved to the order-authorised role. The Python in §10 was not executed.

---

## 2. Definitions

| Term | Exact definition |
|---|---|
| Ask | Price of the chosen side when the ticket was placed (`side_ask`), in dollars per $1 of payout |
| Independent leg | `k == 1`: no other leg on the same ticket shares its game key (second segment of the market ticker, such as `26DEC26DETCHI`) |
| Same-game leg | `k >= 2` |
| Unit | Player segment for player markets; series for game-level markets |
| Class | `PROT_YES`: protected series, side YES. `NO_CEIL`: player series, side NO. `TAIL`: series with TOTAL, SPREAD or WINMARGIN. `YES_PROP`: unprotected player YES. `ML`: other game-level series |
| Quote ratio | Buyer price ÷ product of the leg asks. Above 1 means the buyer gets less than the posted payout. `ln ratio` is its natural log |
| Credit | Share of an added leg's standalone multiplier (1 ÷ ask) that the quote passes through |
| Lift per unit of risk, κ | `mean ln(1/ask) ÷ −ln(hit rate)`. Above 1, the leg adds more log payout than it costs in log survival, at full credit |

---

## 3. Test A — do the pricing claims hold forward?

### 3.1 Inside the session (expanding window over the 34 variants)

Each variant's best-quote ratio is predicted from earlier variants of the same kind only; the first six requests are warm-up.

| Added leg | n | Median `ln ratio`, best quote | Error: product alone | Error: earlier-variant median | Error: GB-145 constants (0.002, 0.057) | Reference maker absent |
|---|---|---|---|---|---|---|
| Other game | 16 | 0.0020 | 0.0175 | 0.0169 | 0.0169 | 2 |
| Same game (DET@CHI only) | 11 | 0.0501 | 0.0709 | 0.0483 | 0.0463 | 4 |

Within the session the pattern is stable: independent additions cost nothing beyond the product, and same-game additions cost about 5%. The same-game number comes from one game, which had tipped off at 5:00 PM PT, six minutes before the first request.

Maker absence: the reference maker `3bfc7aa4` did not quote on 6 of the 34 variants. Split by price, it was missing on 4 of 7 tickets with an added leg at 99c or more and on 2 of the other 27 (exact one-sided probability 0.010). Split by game, it was missing on 4 of 12 same-game variants (Claxton twice, Tre Jones, Jenkins) and on 2 of 22 others, both of which held a leg priced at 100c. Two of the four high-priced absences also had an added quote wider than 5c. With 34 requests, price level, same-game status and stale quotes cannot be separated.

### 3.2 Real fills, in time order

For each fully priced and graded ticket placed on or after Dec 11, the price is predicted using only earlier dates. Error is `ln(predicted ÷ actual price)`; MAE is its mean absolute value, bias its mean.

| Model | Before the experiment, all (n = 122, 10 days) | Under 25x posted (n = 21) | 25–300x (n = 43) | 300x and above (n = 58) | After the experiment (n = 4, Dec 26, 8:08–8:15 PM PT) |
|---|---|---|---|---|---|
| Product of asks | 0.626 (bias −0.612) | **0.070** (−0.009) | 0.255 (−0.250) | 1.101 (−1.098) | 1.017 (−1.017) |
| GB-145 independent rule: product × 1.002 | 0.624 | 0.071 | 0.253 | 1.099 | 1.015 |
| GB-145 same-game rule, 5.7% per same-game leg | 1.233 (+1.102) | 0.801 (+0.801) | 1.294 (+1.269) | 1.343 (+1.088) | **0.205** (−0.141) |
| 5.7% per game holding 2+ legs | 0.536 (−0.239) | 0.284 (+0.274) | 0.255 (+0.108) | 0.835 (−0.682) | 0.786 |
| Product + earlier median dollar gap (CLA-080 additive floor) | **0.261** (−0.110) | 0.074 (+0.003) | 0.190 (−0.136) | **0.381** (−0.131) | 0.917 |
| CLA-080 planning line `0.00057 + 1.129 × product` (fitted through Dec 26, so not out of sample before the experiment) | 0.295 | 0.141 | **0.171** | 0.442 | 0.848 |

Readings:

1. **Under 25x the product of asks predicts the fill within 7% on average (median 3.9%).** Those 21 tickets carried 8 to 38 legs across 2 to 15 games, so most of their legs were same-game legs, yet 15 of 21 filled *below* the product. A 5.7% charge per same-game leg is wrong there by a factor of 2.2.
2. **Above 25x the product fails and an additive dollar floor is the better model**, as CLA-080 found. The independent-leg rule of GB-145 is the product model, so it should not be used to plan 100x–1000x rungs.
3. **The four tickets placed after the experiment** (`D26LATE_PROT_100X/250X/500X/1000X`, 15–25 legs in 4 games, placed while games were in play) filled at 1.66 to 5.15 times the product. The per-leg same-game charge fits them best (errors +0.13, −0.04, −0.43, −0.22). That is four tickets from one evening, in play, with the ledger noting "limited Dec 26 live inventory and maker quotes". It suggests the GB-145 same-game number is an in-play number, since its one game was also in play.

**Verdict on pricing.** Claim 1 holds for short pre-game tickets and is promoted no further than a shadow price check. Claim 2 is not a constant that can be used in a builder.

---

## 4. Test B — does independence change leg hit rate or calibration?

### 4.1 Bucket table, asks 85–99c, all six sports

"Rows" counts ticket-leg rows; "n" counts unique legs. "Diff" is hit rate minus mean ask in points, with the date-clustered standard error.

| Class | Position | Rows | n | Dates | Ask | Hit | Diff (SE) | Brier of ask |
|---|---|---|---|---|---|---|---|---|
| `PROT_YES` | same-game | 1,858 | 589 | 7 | 91.2 | 86.9 | **−4.3 (0.8)** | 0.1134 |
| `PROT_YES` | independent | 14 | 14 | 3 | 92.6 | 100.0 | +7.4 (0.8) | 0.0070 |
| `NO_CEIL` | same-game | 4,785 | 2,657 | 25 | 90.8 | 91.3 | +0.6 (0.5) | 0.0782 |
| `NO_CEIL` | independent | 125 | 112 | 17 | 90.0 | 93.8 | +3.7 (3.3) | 0.0605 |
| `TAIL` | same-game | 914 | 563 | 22 | 89.9 | 90.4 | +0.5 (0.8) | 0.0860 |
| `TAIL` | independent | 562 | 352 | 17 | 90.6 | 89.5 | −1.1 (1.8) | 0.0936 |
| `YES_PROP` | same-game | 1,709 | 1,107 | 31 | 90.5 | 90.8 | +0.3 (0.7) | 0.0833 |
| `YES_PROP` | independent | 42 | 34 | 12 | 89.6 | 88.2 | −1.4 (4.9) | 0.1114 |
| `ML` | same-game | 73 | 29 | 10 | 90.8 | 96.6 | +5.7 (3.7) | 0.0356 |
| `ML` | independent | 29 | 20 | 8 | 90.2 | 85.0 | −5.2 (8.7) | 0.1283 |
| **All** | same-game | | 4,945 | 38 | 90.6 | 90.6 | −0.0 (0.5) | 0.0842 |
| **All** | independent | | 532 | 31 | 90.5 | 90.4 | −0.1 (1.5) | 0.0868 |
| **90c and above** | same-game | | 2,955 | 38 | 93.0 | 92.6 | −0.5 (0.5) | 0.0686 |
| **90c and above** | independent | | 320 | 29 | 92.6 | 91.3 | −1.4 (1.8) | 0.0801 |

By ask band for the three classes the brief names:

| Class, position | 85–90c: n, ask, hit, diff (SE) | 90–95c | 95–99c |
|---|---|---|---|
| `PROT_YES`, same-game | 209, 87.0, 83.7, −3.3 (1.3) | 263, 92.0, 84.8, **−7.2 (1.1)** | 117, 96.9, 97.4, +0.6 (1.2) |
| `NO_CEIL`, same-game | 1,045, 87.2, 88.2, +1.0 (0.9) | 1,247, 92.1, 92.5, +0.5 (0.7) | 365, 96.5, 96.2, −0.3 (0.7) |
| `NO_CEIL`, independent | 48, 87.0, 91.7, +4.7 (4.9) | 49, 91.2, 95.9, +4.7 (3.4) | 15, 96.2, 93.3, −2.9 (8.1) |
| `TAIL`, same-game | 271, 87.2, 87.8, +0.6 (1.4) | 269, 92.1, 92.2, +0.1 (1.4) | 23, 95.4, 100.0, +4.6 (0.2) |
| `TAIL`, independent | 138, 87.4, 87.7, +0.2 (3.6) | 189, 92.3, 89.9, −2.3 (2.7) | 25, 96.0, 96.0, 0.0 (4.5) |

### 4.2 By chronological fold

| Position | F1 to Nov 30 | F2 Dec 1–14 | F3 Dec 15–25 | H Dec 26 |
|---|---|---|---|---|
| Independent: n, ask, hit, diff (SE) | 139, 91.1, 95.0, +3.8 (2.0) | 249, 90.5, 87.1, −3.3 (1.9) | 122, 89.7, 91.0, +1.3 (2.6) | 22, 90.6, 95.5, +4.9 |
| Same-game | 1,504, 90.8, 91.7, +0.8 (0.6) | 1,127, 90.1, 90.8, +0.7 (0.7) | 2,045, 90.8, 90.1, −0.7 (0.7) | 269, 91.1, 88.1, −3.0 |

The gap between independent and same-game legs changes sign from fold to fold (+3.0, −4.0, +2.0, +7.9). There is no stable direction in the six-sport panel.

`PROT_YES` same-game by fold: F3 411 legs, 86.1% at 90.9c (−4.8, SE 0.9); H 174 legs, 88.5% at 91.9c (−3.4). The shortfall repeated on the holdout day.

### 4.3 Walk-forward calibration (test rows dated Dec 1 or later)

Four forecasts per leg: the ask; ask plus a class offset; ask plus a class × position offset; ask plus a position-only offset. Lower Brier is better.

| Segment | n | Hit | Ask | Brier: ask | + class | + class × position | + position only |
|---|---|---|---|---|---|---|---|
| All legs | 3,834 | 90.0 | 90.5 | 0.08915 | 0.08910 | 0.08914 | 0.08926 |
| 90c and above | 2,282 | 91.8 | 92.8 | 0.07524 | 0.07518 | 0.07518 | 0.07539 |
| `PROT_YES` | 598 | 87.1 | 91.2 | 0.11180 | 0.11115 | 0.11109 | 0.11221 |
| `NO_CEIL` | 1,968 | 91.4 | 90.6 | 0.07828 | 0.07826 | 0.07827 | 0.07826 |
| `TAIL` | 683 | 89.5 | 90.1 | 0.09383 | 0.09394 | 0.09416 | 0.09406 |
| Boosters (`TAIL` + `NO_CEIL`), independent | 357 | 88.5 | 90.2 | 0.10197 | 0.10215 | 0.10254 | 0.10253 |
| Boosters, same-game | 2,294 | 91.2 | 90.5 | 0.07922 | 0.07921 | 0.07922 | 0.07918 |

Dec 26 alone, offsets frozen on Dec 25 (291 legs, 21 games): ask 0.09788, class offset 0.09728, class × position 0.09723. For `PROT_YES` (n = 174): 0.09979 against 0.09868; the frozen class offset was −2.9 points and the realized shortfall −3.4.

Reading: the position flag changes Brier by 0.0001 or less in either direction everywhere. The only offset that helps is the class offset on protected floors, which is an existing finding (CLA-101, CLA-080) and unrelated to the RFQ work. Out of sample, independent boosters hit 88.5% and same-game boosters 91.2% at nearly the same ask. The legs the practical rule favours did not hit more often.

### 4.4 The one exception: independent legs outside NCAAB

| Slice | n | Dates | Games | Ask | Hit | Diff (SE) |
|---|---|---|---|---|---|---|
| Independent, five sports without NCAAB | 230 | 28 | 165 | 90.3 | 94.3 | **+4.0 (1.9)** |
| — before Dec 1 | 107 | 16 | 86 | 91.3 | 95.3 | +4.1 (2.4) |
| — Dec 1 and later | 123 | 12 | 79 | 89.5 | 93.5 | +4.0 (3.0) |
| Same-game, without NCAAB | 4,735 | 38 | 412 | 90.7 | 90.6 | −0.1 (0.5) |
| Independent `TAIL`, without NCAAB | 69 | 11 | 57 | 90.7 | 97.1 | +6.4 (2.0) |
| Independent `TAIL`, NCAAB only | 283 | 11 | 160 | 90.6 | 87.6 | −3.0 (1.8) |

A walk-forward position offset on the five-sport panel from Dec 1 improves Brier on the 123 independent legs (0.06454 to 0.06378) and worsens it by 0.00007 on the 3,236 same-game legs, for a net change of zero.

Why I do not promote it:

1. It is 2.1 standard errors on 230 legs, and 57 of the 69 tail legs are from October and November. Since Dec 1 the tail sample is 12 legs.
2. NCAAB has the opposite sign. A real independence effect would not depend on the sport.
3. There is no mechanism in independence itself. Section 5 shows residual correlation near zero both within and across games, so a leg does not become safer by standing alone.
4. The likeliest cause is selection: a builder that takes one leg per game takes its best-ranked leg, while a builder that takes 10–20 legs per game goes deeper into the pool. That is a property of the builder, and it would not survive a rule that forces legs to be solo.

It goes into shadow as `solo_game_leg` with the bar in §10.4.

---

## 5. Test C — is the same-game charge matched by real dependence?

If same-game legs tend to hit together, a maker is right to charge more for them, and a bettor who avoids them gives up some joint survival. I measured the correlation of leg residuals (outcome − ask − class mean) for three kinds of pair, on unique legs at 80–99c.

| Pair type | Pairs | Dates | Correlation (SE) |
|---|---|---|---|
| Same unit (same player, or same series ladder in a game) | 5,265 | 44 | **0.178 (0.025)** |
| Same game, different unit | 80,715 | 44 | 0.007 (0.005) |
| Different game, same date | 1,046,772 | 44 | −0.002 (0.001) |

Same game, different unit, by fold: F1 0.016 (0.014); F2 −0.002 (0.005); F3 0.011 (0.007); Dec 26 −0.020 (one date). Different game: −0.001, −0.003, −0.002, −0.003.

For two legs at price `a` with correlation `r`, the joint probability is `a² + r·a·(1 − a)`, so the fair price exceeds the product by the factor `1 + r·(1 − a)/a`. At 90c and r = 0.007 that is 0.08%; at the upper two-standard-error value 0.017 it is 0.19%. The 5.7% measured by GB-145 would need r = 0.51 at 90c. These agree with CLA-104 and CLA-087, which used different panels.

Consequences:

- **Different-game legs are independent.** The premise behind "independent boosters" is sound; the cross-game correlation is zero in every fold.
- **A different-player same-game leg is nearly independent too.** Where a maker does charge 5%, the charge is at least 25 times the dependence, so avoiding the leg is right on payout grounds. But avoiding it buys no extra survival, and §3.2 shows the charge is absent on pre-game tickets.
- **Same-player and same-ladder pairs are the real dependence.** That is already handled by the one-leg-per-player and switch-player rules.

---

## 6. Test D — the experiment's own legs, graded

The outcomes were decided after the quotes were read, so this is a direct forward check of the tickets GB-145 priced.

**Base ticket** (Powell 10+ points, Coward 10+ points, Flagg 4+ rebounds, Hockenson 2+ receptions, all `*PROT` YES): 4 of 4 hit. At the quoted 1.28x–1.35x a $5 ticket would have returned about $6.40–$6.75.

**Added legs** (first ask shown; status at 5:06 PM PT from scheduled start times):

| Added leg | Ask | Status at request | Final | Result |
|---|---|---|---|---|
| NHL PIT@CAR NO Over 9.5 | 94c | in play, about 66 min after start | 2–8 | **miss** |
| NHL CBJ@WSH NO Over 9.5 | 92c | just started | 4–6 | **miss** |
| NHL VGK@SJ NO Over 9.5 | 92c | pre-game | 3–4 | hit |
| NHL TB@FLA NO Over 9.5 | 99c | late in game | 1–4 | hit |
| NHL NYI@BOS NO Over 9.5 | 85c | in play | 2–5 | hit |
| NHL UTA@LA YES Over 2.5 | 98c | pre-game | 0–4 | hit |
| NCAAF Minnesota NO wins by 17.5+ | 94c | not checked | UCF won | hit |
| NBA NO@BKN NO Over 241.5 | 98c | late in game | 110–113 | hit |
| NBA TOR@ORL NO Over 235.5 | 99c | in play | 84–94 | hit |
| NBA New Orleans NO wins by 11.5+ | 100c | late in game | lost by 3 | hit |
| Same game: A. Thompson 4+ rebounds `*PROT` YES | 93c (bid 35c) | just tipped | — | **miss** |
| Same game: Claxton 2+ rebounds `*PROT` YES | 99c (bid 1c) | just tipped | — | hit |
| Same game: Chicago NO wins by 24.5+ | 98c | just tipped | lost by 9 | hit |
| Same game: Tre Jones NO 20+ points | 96c (bid 38c) | just tipped | under 20 | hit |
| Same game: DET@CHI NO Over 254.5 | 96c | just tipped | 221 | hit |
| Same game: Jenkins 1+ three `*PROT` YES | 88c | just tipped | — | **miss** |

| Group | Distinct legs | Hit | Expected at asks | Variants | Variants that would have won | Expected |
|---|---|---|---|---|---|---|
| Independent | 10 | 8 | 9.51 | 18 | 12 | 16.7 |
| Same-game | 6 | 4 | 5.70 | 12 | 8 | 11.4 |
| All in scope | 16 | 12 | 15.21 | 30 | 20 | 28.1 |

Both 3-leg NHL stacks (quoted 1.55x and 1.85x) lost, each with two misses.

How much weight this carries: little as a calibration test. It is one evening, the variants share legs, most games were in play, and three same-game asks sat on quotes 58–98c wide, which CLA-125 showed overstate hit rates. Restricted to the 13 legs with quotes 5c wide or tighter, 10 hit against 12.3 expected. If the asks were exact and the legs independent, four or more misses out of 16 would have a probability of 0.5%, three or more out of the 13 tight ones 2.3%, and two or more misses among the six NHL NO Over 9.5 legs 5.2%. Those figures overstate the surprise, because the asks of in-play legs were moving while they were read. The fair reading is narrower: **a base ticket that won was turned into a loser by the added leg in 10 of 30 variants** (added asks 78–97c). That is the cost side of the practical rule, and the source does not weigh it.

---

## 7. Test E — what a booster costs in survival

### 7.1 NHL NO Over 9.5, the leg the experiment used most

Exact final scores (shootout goal included):

| Season | Games | NO Over 9.5 | NO Over 10.5 | YES Over 2.5 | Games ending on exactly 10 |
|---|---|---|---|---|---|
| 2023-24 | 1,312 | 92.38% | 94.89% | 97.03% | 33 |
| 2024-25 | 1,312 | 92.61% | 96.04% | 97.26% | 45 |
| 2025-26 | 1,311 | 92.91% | 95.04% | 96.95% | 28 |
| 2026-27 to Dec 22 | 600 | 92.33% | 94.17% | 97.00% | 11 |

Walk-forward for 2026-27, predicting each game from the rate of all earlier games: October 92.7% predicted, 94.0% realized (n = 218); November 92.7%, 92.8% (n = 209); December to the 22nd 92.6%, 90.3% (n = 165). On Dec 26, 9 of 11 games stayed under 9.5; PIT@CAR and CBJ@WSH both finished on exactly 10.

The base rate is 92.6% and has not moved in four seasons. A pre-game ask of 92–94c is the base rate. Earlier work (CLA-084) found no pre-game feature that separates these games.

| NO Over 9.5 ask | Payout added at full credit | Survival lost at the base rate | κ |
|---|---|---|---|
| 85c | +17.6% | −7.4% | 2.11 |
| 92c | +8.7% | −7.4% | 1.08 |
| 94c | +6.4% | −7.4% | 0.80 |
| 97c | +3.1% | −7.4% | 0.40 |

A κ near 1 means the leg is a fair trade of survival for payout and nothing more. An 85c ask on a game not yet started would be worth a look, but the one 85c example in GB-145 was a game in play, where the pre-game base rate does not apply. YES Over 2.5 at 98c: +2.0% payout for −2.9% survival, κ = 0.68.

### 7.2 All placed legs at 85–99c

| Class | Position | n | Ask | Hit | κ at full credit | κ if a 5.7% same-game charge applied |
|---|---|---|---|---|---|---|
| `PROT_YES` | same-game | 589 | 91.2 | 86.9 | **0.66** | 0.25 |
| `NO_CEIL` | same-game | 2,657 | 90.8 | 91.3 | 1.08 | 0.45 |
| `NO_CEIL` | independent | 112 | 90.0 | 93.8 | 1.64 | — |
| `TAIL` | same-game | 563 | 89.9 | 90.4 | 1.07 | 0.50 |
| `TAIL` | independent | 352 | 90.6 | 89.5 | 0.89 | — |
| `YES_PROP` | same-game | 1,107 | 90.5 | 90.8 | 1.04 | 0.45 |

A walk-forward flag (`κ̂ ≥ 1` from earlier dates' class-and-band hit rates) did not separate legs afterwards: flagged legs realized κ 0.97 (n = 2,823), unflagged 0.91 (n = 1,011); among boosters 1.05 against 1.04; among protected floors 0.66 against 0.68. A "payout lift ÷ loss probability" map built from placed-leg hit rates therefore has no forward skill yet. Item 4 of the GB-145 blueprint should not be built on it.

### 7.3 Full credit is the best case

On long tickets the quote carries a dollar floor (about $0.0006 per contract; CLA-080, re-confirmed in §3.2). Arithmetic on that model, not a new measurement:

- **$5 ticket at 100x** (price $0.0100, payout $467). Add an independent 92c leg: the quote falls to $0.0092–$0.0093 and the payout rises to about $500–$505. Gain about $35, for a 7.4% lower chance of any payout. Expected payout is unchanged within 1%.
- **$5 ticket at 1000x** (price $0.0009, payout about $5,000). Add the same leg: the product falls from $0.00030 to $0.00028 and the quote from $0.00090 to $0.00088, which is the same tick. Payout gain about $0, survival 7.4% lower.

### 7.4 Legs at 97c and above

| Ask | n | Dates | Hit | Diff (SE) |
|---|---|---|---|---|
| 97c | 152 | 20 | 94.1% | −2.9 (1.5) |
| 98c | 83 | 10 | 100.0% | +2.0 |
| 99c | 64 | 7 | 95.3% | −3.7 (4.6) |
| 97–99c pooled | 299 | | 96.0% | −1.7; κ = 0.57 |

Near-certain legs gave back more survival than the payout they added, before any maker effect. This agrees with CLA-100 (overconfidence above 97%).

### 7.5 Ticket survival against concentration

Fully graded tickets: 135 with at most 1.5 legs per game won 0; 141 at 1.5–3 won 6; 120 at 3–6 won 0; 79 above 6 won 3. Concentration is confounded with period, ticket length and leg price (leg hit rate rises from 69.8% to 86.5% across the four groups), so this table supports no conclusion either way and is recorded only so that nobody re-derives it.

---

## 8. What this means for each priority area

| Area | Finding | Action |
|---|---|---|
| Protected star floors | RFQ credit is irrelevant to their problem. They hit 4.3 points under ask (7.2 in the 90–95c band) and the gap repeated on Dec 26. Each delivers 0.66 units of payout per unit of survival lost. | Keep `*PROT` mandatory. Use a class offset of about −3 points when estimating ticket survival. Prefer the 95–99c band (97.4% at 96.9c, n = 117) |
| Right-tail breakouts and NO ceilings | Calibrated at ask in every band (+0.5 to +1.0, n = 2,657). Position on the ticket does not matter. | No change. At a ceiling's exposure cap, switch to a different player; never tighten the rung |
| Independent tail-total and spread boosters | Independence is real (cross-game correlation −0.002). Hit rates are at ask, so a booster is a fair trade and not a free one. NCAAB independent tail legs ran 3.0 under. | Do not add boosters to lift payout. If a rung needs more payout, a 92c pre-game independent leg costs 7–8% of survival; say so on the ticket |
| Dabble 16-leg slips | Dabble pays from a fixed table. There is no quote, so nothing in §3 transfers except that different-game legs are independent. | No change. Slips stay at exactly 16 legs |
| Combo multiplier efficiency | Product of asks is a good price check under 25x. Above that, use the additive floor. The same-game constant is unusable. | Shadow log, §10 |
| Pre-bet and post-mortem audits | Three fields predicted trouble in the session: in-play legs, quotes wider than 5c, asks of 99c or more. | Record them per ticket; post-mortem tags the leg that killed the ticket as core or booster |

---

## 9. Feature definitions and thresholds

| Feature | Definition | Threshold | Status |
|---|---|---|---|
| `k_same_game` | Legs on the ticket sharing the leg's game key | — | log |
| `solo_game_leg` | `k_same_game == 1` | — | shadow flag, no action |
| `n_same_game_adds` | `n_legs − n_games` | — | log |
| `quote_ratio` | Quote price ÷ product of same-second leg asks | under 25x posted: warn if `ln` above +0.15 | shadow |
| `floor_gap` | Quote price − product | at 100x posted and above: warn if above $0.0012 | shadow |
| `leg_in_play` | Quote time later than scheduled start | exclude from any pre-game calibration table | log |
| `wide_quote` | Ask − bid above $0.05 | the ask is not a probability estimate | log; pre-bet warning |
| `ask_ge_99` | Ask at or above $0.99 | never added as a payout leg | rule proposal |
| `kappa_hat` | `ln(1/ask) × credit ÷ −ln(p_ref)`; `p_ref` is the walk-forward class-and-band hit rate, shrunk by 200 | — | log only (no forward skill, §7.2) |
| `booster_survival_cost` | `1 − p_ref`, summed in logs over booster legs | print on the pre-bet receipt | proposal |

---

## 10. Implementable output

### 10.1 Prototype (not executed; Python is refused in this runner)

```python
import math
from collections import Counter

FEE = 0.07
SHRINK = 200

def game_key(ticker: str) -> str:
    return ticker.split("-")[1]

def leg_class(series: str, side: str) -> str:
    if "PROT" in series:
        return "PROT_YES" if side == "yes" else "PROT_NO"
    if any(s in series for s in ("TOTAL", "SPREAD", "WINMARGIN")):
        return "TAIL"
    if any(s in series for s in ("GAME", "1H", "1Q", "1P")):
        return "ML"
    return "NO_CEIL" if side == "no" else "YES_PROP"

def price_from_allin(stake: float, contracts: float) -> float:
    c = stake / contracts                       # all-in dollars per contract
    return (1 + FEE - math.sqrt((1 + FEE) ** 2 - 4 * FEE * c)) / (2 * FEE)

def audit_ticket(legs, quote_price, quote_ts, prior_cells, prior_floor_gap):
    """legs: dicts with ticker, series, side, ask, bid, start_ts.
    prior_cells: {(cls, band): (sum_hit_minus_ask, n)} from EARLIER dates only.
    prior_floor_gap: median (price - product) on earlier fills at posted >= 100."""
    games = Counter(game_key(l["ticker"]) for l in legs)
    product, rows = 1.0, []
    for l in legs:
        cls = leg_class(l["series"], l["side"])
        band = "85" if l["ask"] < 0.90 else "90" if l["ask"] < 0.95 else "95"
        s, n = prior_cells.get((cls, band), (0.0, 0))
        p_ref = min(0.995, l["ask"] + s / (n + SHRINK))
        product *= l["ask"]
        rows.append({
            "ticker": l["ticker"], "side": l["side"], "cls": cls,
            "ask": l["ask"], "width": round(l["ask"] - l["bid"], 4),
            "k_same_game": games[game_key(l["ticker"])],
            "solo_game_leg": games[game_key(l["ticker"])] == 1,
            "leg_in_play": quote_ts > l["start_ts"],
            "wide_quote": (l["ask"] - l["bid"]) > 0.05,
            "ask_ge_99": l["ask"] >= 0.99,
            "p_ref": round(p_ref, 4),
            "kappa_hat": round(math.log(1 / l["ask"]) / -math.log(p_ref), 3),
        })
    posted = 1 / product
    pred = product if posted < 25 else product + prior_floor_gap
    warn = []
    if posted < 25 and math.log(quote_price / product) > 0.15:
        warn.append("short_ticket_quote_above_product")
    if posted >= 100 and quote_price - product > 0.0012:
        warn.append("floor_gap_high")
    if any(r["ask_ge_99"] for r in rows):
        warn.append("leg_at_99c_or_more")
    if any(r["wide_quote"] for r in rows):
        warn.append("wide_quote_leg")
    if any(r["leg_in_play"] for r in rows):
        warn.append("in_play_leg")
    return {
        "n_legs": len(legs), "n_games": len(games),
        "n_same_game_adds": len(legs) - len(games),
        "product_ask": product, "posted_mult": posted,
        "quote_price": quote_price,
        "ln_quote_ratio": math.log(quote_price / product),
        "floor_gap": quote_price - product,
        "pred_price": pred, "err_ln": math.log(pred / quote_price),
        "warnings": warn, "legs": rows,
    }
```

### 10.2 Shadow-output schema, `rfq_mult_audit.v1` (JSON lines, one row per quoted or filled ticket)

| Field | Type | Meaning |
|---|---|---|
| `ts_pt`, `slate_date`, `ticket_tag` | string | When and what |
| `stake_dollars`, `payout_dollars` | number | All-in stake and payout if won |
| `n_legs`, `n_games`, `n_same_game_adds`, `max_legs_per_game` | integer | Ticket shape |
| `product_ask`, `posted_mult` | number | Product of same-second side asks and its inverse |
| `quote_price`, `ln_quote_ratio`, `floor_gap` | number | Best quote against the product |
| `pred_price`, `err_ln`, `model` | number, number, string | Forecast made before the quote was read, and which model made it |
| `makers_n`, `best_maker`, `ref_maker_present` | integer, string, boolean | Filled only when the order-authorised role logs every quote |
| `n_in_play_legs`, `n_wide_quote_legs`, `n_legs_ask_ge_99` | integer | Trouble counts |
| `warnings` | array of string | From the prototype |
| `legs[]` | array | `ticker, side, cls, ask, bid, width, k_same_game, solo_game_leg, leg_in_play, p_ref, kappa_hat` |
| `outcome`, `legs[].y`, `killed_by` | string, 0/1, string | Added after settlement; `killed_by` is `core`, `booster`, `both` or `none` |
| `protected_picks`, `all_yes_props_prot` | boolean | Standing-rule checks; both must be true |

The writer is a read-only sidecar over the fill ledger. It sends no quote request.

### 10.3 Pseudocode for the pre-bet use

```
for each proposed ticket:
    row = audit_ticket(legs, quote, now, cells_from_earlier_dates, floor_gap_from_earlier_dates)
    write row to shadow log
    print booster_survival_cost = 1 - product(p_ref over booster legs)
    print each warning                      # shadow: print only, never block
```

### 10.4 Promotion criteria

| Item | Promote when | Kill when |
|---|---|---|
| Short-ticket price check (`ln_quote_ratio` above +0.15 under 25x) becomes a pre-bet warning | 60 or more fills under 25x on 10 or more dates, product-model MAE at or below 0.08, and absolute bias at or below 0.03 | MAE above 0.15 on 30 fills |
| Additive floor as the planning price above 25x | Already the best model here (0.261 against 0.626); promote when MAE is at or below 0.20 at 25–300x on 60 new fills | Beaten by the product on 60 new fills |
| A same-game charge of any size | Only from a controlled collection by the order-authorised role: 5 or more slates, 3 or more base tickets each, 10 or more same-game additions from 5 or more games, all pre-game, quotes 5c wide or tighter; charge estimated within ±1% | Median `ln ratio` within ±0.01 of the independent value |
| `solo_game_leg` as a probability offset | 600 or more new out-of-sample independent legs on 20 or more dates, excess over ask at least 2 points with a date-clustered lower bound above 0, same sign in NCAAB and in the other five sports, and Brier better than the ask by 0.0005 or more on the whole test set | Excess within ±1 point after 600 legs |
| Booster admission by `kappa_hat` | Flagged legs realize κ at least 0.15 above unflagged on 2,000 or more out-of-sample legs | Current state: 0.97 against 0.91, not met |
| Any use of §3 as a hit-rate or calibration feature | Not promotable. It was rejected at Brier differences of 0.0001 or less on 3,834 legs | — |

---

## 11. Standing-rule check

- Six core sports only. The two soccer legs in GB-145 are excluded from every table. NCAAB is included as one of the six, with results shown separately where it changes the answer; GB-145 itself keeps NCAAB out of Kalshi parlay recommendations.
- Protected Picks stays on for every Kalshi parlay, and `*PROT` stays mandatory on every YES player prop. Nothing here argues otherwise; the schema checks both.
- Dabble slips stay at exactly 16 legs. No RFQ finding applies to Dabble.
- At a ceiling rung's exposure cap, switch to a different player. Section 5 supports this: same-player correlation is 0.178, cross-player 0.007.
- True hit probability and calibration are placed ahead of quote value throughout; §7 states boosters as survival cost first.
- Stakes are in dollars.
- Research only: no database opened, no production file edited, no quote request, no order, no commit, no push. Files written: this report and `CLA-175_scripts/`.

---

## 12. Limits and what was not verified

1. **Placed legs are a selected sample.** They are the legs the builders chose. Hit rates by class are measured on them, not on the whole market; do not fit a calibrator to them (CLA-103).
2. **Independent legs are few.** 532 unique legs at 85–99c, 283 of them NCAAB tail legs. Dec 26 has 22 independent legs and no independent tail leg, because the production builders did not use the booster rule that day.
3. **The same-game evidence in GB-145 is one game, in play.** My real-fill test cannot isolate a single added leg; it tests whether the constant compounds across a ticket, and it does not.
4. **The post-experiment price test is four tickets**, all in play, on one evening.
5. **Ticket price is derived** from stake ÷ contracts by inverting the fee formula. It ignores the rounding of cost per contract, an error under 1% at these prices. My pre-experiment set (122 fills) is slightly smaller than CLA-080's (130) because it needs complete grading, so the MAE levels differ (0.626 and 0.261 here; 0.518 and 0.209 there) while the ranking is the same.
6. **Residual centering in §5 uses each fold's own class mean.** That removes level bias only; it cannot create or hide correlation between legs.
7. **In-play status in §6 comes from scheduled start times**, not a play clock. The Minnesota–UCF start time was not checked.
8. **Maker identity was not tested forward.** The fill ledger stores only the chosen quote.
9. **Leg order and stake size** were not varied by GB-145 and are not tested here (CLA-080 covers both).
10. **MLB** has nine placed legs in the panel and no quote data; nothing here is evidence for MLB.
11. Sibling briefs CLA-176 to CLA-178 cover sub-sections of the same source in parallel. I did not read their drafts; one player outcome was taken from the CLA-173 extract.

---

## 13. Files

| Path | Content |
|---|---|
| `research/claude_architect/reports/cla-175_walk_forward_validation_3_live_rfq_multiplier_experiments.md` | This report |
| `research/claude_architect/reports/CLA-175_scripts/tl.jsonl` | Ticket-leg table, 18,202 rows, graded through Dec 26 |
| `research/claude_architect/reports/CLA-175_scripts/lg.jsonl`, `meta.jsonl` | Intermediate extracts of the combo ledger |
| `research/claude_architect/reports/CLA-175_scripts/README.md` | Build commands, `jq` programs, outcome map for the experiment's legs, check values |
