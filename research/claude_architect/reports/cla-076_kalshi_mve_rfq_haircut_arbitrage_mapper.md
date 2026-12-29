# CLA-076 — Kalshi MVE RFQ Haircut Arbitrage Mapper Across Every Series

Claude Architect, Worker 4. Written Dec 26 2026 (PT). Research and specification only.

- **Inputs read:** `research/discovery/all_sport_booster_universe.md`, every file in `research/discovery/gb145_rfq_experiments/` (40 RFQs, 206 quotes, the collector script, the series table), `research/market_scout/combo_multiplier_mechanics_2026-12-26.md` (KMS-14), `research/freebuff_runs/HARNESS_CONTRACT.md`, the queued FBQ-821 prompt, the CLA-038 summary, and the live-state tape `research/live_game/capture/2026-12-26.jsonl` (for game start times).
- **What I ran:** read-only `jq` passes over the GB-145 JSON files. Python and DuckDB are denied in this runner, so every number below comes from single-line `jq` programs; the extracts and the programs are saved in `research/claude_architect/reports/CLA-076_scripts/`.
- **What I did not do:** no RFQ was created, quoted, accepted or deleted, no order placed, no database opened, no production file edited, no commit.

---

## 0. Bottom line

1. **A better drift control already sits in the GB-145 data, and it changes the reading of that experiment.** The maker that was best on 29 of 40 RFQs (`3bfc7aa4`) quotes the **product of the displayed leg asks plus 0.2%**. Across the 20 variant tickets with no same-game addition, its price divided by the same-second ask product has median 1.0020 and a median absolute deviation of 0.06%; 14 of 20 sit within ±0.10% of that median, and 9 of 10 while every base leg was still pre-game. Time-interpolating the base, which is what GB-145 did, carries about 1.7% of noise per comparison. The same-second control is roughly 19 times tighter when the books are clean.
2. **Independent legs got exactly 100% credit, not "99–101%".** In the quiet window the six NHL total additions were quoted at `0.765 × ask` to within one 0.1¢ tick (0.719, 0.757, 0.651, 0.704, 0.704, 0.750). The 99.0–99.9% credits reported for those legs came from the linear base interpolation, not from the maker.
3. **Same-game additions carry a flat surcharge of about 5–6% of payout.** Median 5.7% (mean 5.0%, range 1.0–7.5%, 8 of 8 above the independent baseline; rank-sum z = 3.84). It does not scale with the leg's price and it was charged on NO legs that should correlate negatively with the base, so it behaves like a fixed margin, not a correlation model. Consequence: a same-game leg priced **95¢ or higher lowers the payout** no matter how safe it is; a 91¢ leg must truly hit 96.3% and an 85¢ leg 90.0% to pay for itself.
4. **That same-game result has one game behind it, but live play does not explain it.** All eight observations are DET@CHI additions. The live-state tape puts the DET@CHI tip at about 5:11 PM PT, mid-session. One same-game addition was quoted under a minute before the tip and already carried a 6.2% surcharge, while independent legs from games in play (NHL second and third periods, NBA second and fourth quarters) were paid 99–100%. Still missing: a second game, and a same-game quote taken well before tip. The protocol in §4.6 supplies both.
5. **The full-credit maker walks away from 99–100¢ and one-sided legs.** It was absent on 6 of 34 variants and 0 of 6 bases; absent on 4 of 7 tickets whose added leg asked 99¢ or more against 2 of 27 otherwise (one-sided hypergeometric p = 0.0096). In 3 of those 6 the best remaining quote paid less than the base ticket (−5.5%, −10.6%, −22%).
6. **Makers split into recognisable types**, and one ignores a whole sport. `6105863f` returned the identical price (0.797) on the base and on all six single NHL additions in round 1, and passed through 4.7% of NHL lift overall (n = 11), while passing 67–89% of NBA, NFL, NCAAF and soccer lift. `91e827a3` never quoted a base, appeared on 5 tickets (4 with NHL legs) and was best on all 5, beating `3bfc7aa4` by 1.3–1.4% on the three both quoted. §6 gives the detection rules.
7. **The binding unknown is the denominator, not the haircut.** Every graded 92–99¢ family in KMS-14 pays less than its risk (κ between 0.45 and 0.87, where 1.0 is fair). The families that received full credit here (NHL totals, soccer and NCAAF spreads, other-game NBA totals) have no certified hit rates: the zero-miss groups have 11–12 legs, which only bounds the miss rate below 22–24%. Certifying a miss rate under 2% takes 149 graded legs without a miss.
8. **Full credit was measured on a 1.3x ticket in the unprotected collection.** KMS-14 found retention falling on bases above 100x, and GB-145 quoted `KXMVECROSSCATEGORY-R`, not the one-miss collection. Neither result transfers to 250x–1000x protected tickets until measured there (§4.7, §4.9).
9. **Collection needs a decision from Blaine.** Creating RFQs is reserved to the order-authorised role by `HARNESS_CONTRACT.md` §2, and this brief forbids it too. The Freebuff job in §8 is therefore the offline mapper (parser, estimators, maker classifier, haircut table, spec generator). Extending the live sample needs an authorised collector run of about 150 RFQs per session at $5 target cost; the full plan is about 1,350 RFQs over a week (§4.9).

---

## 1. Data and what was recomputed

| Item | Value |
|---|---|
| RFQs | 40 (round 1: 21, 5:06:10–5:12:34 PM PT; round 2: 19, 5:13:19–5:19:34 PM PT) |
| Bases / variants | 6 base re-quotes; 34 variants (31 single-leg additions, 3 multi-leg) |
| Collection | `KXMVECROSSCATEGORY-R` (standard, no miss allowed), $5.00 target cost each |
| Base ticket | 4 `*PROT` YES legs, 4 games: Powell 10+ pts (DET@CHI), Coward 10+ pts (MEM@LAC), Flagg 4+ reb (PHX@DAL), Hockenson 2+ rec (WAS@MIN) |
| Quotes | 206, from 15 maker ids; 2–9 per RFQ, mean 5.15 |
| Status | every RFQ created (201) and deleted (204); no error rows |
| Best maker | `3bfc7aa4` 29, `91e827a3` 5, `6105863f` 4, `0cb887a8` 1, `1768041e` 1 |
| Best vs second-best | median +4.0% of payout (mean 5.0%, range 1.1–31%) |

Each record holds the top-of-book of every leg read just before the RFQ was created, and every quote with its maker id. That is what makes the same-second control in §3.2 possible.

Two features of the session matter for everything below:

- **The base went live mid-session.** The live-state tape (`research/live_game/capture/2026-12-26.jsonl`, 45-second cadence) shows DET@CHI, PHX@DAL and WSH@MIN all starting at about 5:11 PM PT (first in-play rows 5:11:07–5:11:09); MEM@LAC had not started. So the first four and a half minutes had an all-pre-game base, and from 5:11 three of the four base legs were in play. Powell's ask then went 94 → 99¢ and Hockenson's 95 → 87¢; Coward stayed at 95¢ throughout.
- **Several added legs were in play the whole time.** TB@FLA (third period, 1–3), PIT@CAR (second period, 1–1), NYI@BOS (first intermission, 1–2), TOR@ORL (second quarter) and NOP@BKN (fourth quarter, tied at 87 with 8:52 left). CBJ@WSH dropped the puck at about 5:09 PM and had three goals by 5:20, which is why its NO Over 9.5 ask fell from 92¢ to 78¢ between rounds. VGK@SJ, UTA@LA and the EPL matches were pre-game. The tape has no NCAAF rows.
- **Order was not randomised.** Round 1 ran the independent additions first and the same-game additions last; round 2 reversed that. Class and clock time are confounded within a round, and only partly balanced across the two.

### 1.1 Relation to CLA-072 and CLA-020

- **CLA-072** was written in parallel from the same files and I read it only after finishing the analysis. It reaches the same pricing rule for `3bfc7aa4` (product of leg asks plus about one tick) and the same same-game loading (median +5.8% of price, 94.4% of the multiplier kept). Two independent passes agreeing is a useful cross-check on §3.2–§3.4.
- **One difference.** CLA-072 treats DET@CHI as in play from its scheduled 5:00 PM start. The live-state tape shows the first in-play row at 5:11:07 PM with 11:55 on the first-quarter clock, so three of the twelve same-game requests (5:10:18, 5:10:38 and 5:10:57 PM) came before or at the tip. This report uses the tape.
- **Division of work.** CLA-072 covers the long-ticket haircut from real fills, which is why §4.7 here carries a base tier. This report covers the measurement protocol, the schema, maker detection, ranking gates and the job specs.
- **CLA-020** found that one maker usually decides the result and that accepting is not filling (6 of 13 accept attempts filled on Dec 12). Everything measured here is a quote. Quoted credit is an upper bound on what a fill delivers.

---

## 2. The metric

### 2.1 Definitions

For a base ticket B and a variant B+X quoted to the same maker set:

| Symbol | Meaning |
|---|---|
| `P_b`, `P_v` | Best executable YES price of base and variant, `1 − no_bid` |
| `P̃` | All-in price, `P + 0.07·P·(1 − P)` (taker fee; §3.7 shows the quote's contract count already nets it) |
| `M = P_b / P_v` | Gross marginal multiplier of adding X |
| `M_net = P̃_b / P̃_v` | Net marginal multiplier |
| **`marginal_payout_lift`** | `L = M_net − 1` |
| `a` | Displayed side ask of X in the same second |
| credit `c = M · a` | Share of the standalone multiplier `1/a` that the combo paid (GB-145's definition) |
| haircut `h = −ln c` | Log points lost against `1/a`; negative means the maker paid more than `1/a` |
| **`marginal_loss_probability`** | `q = 1 − P(X hits, given every base leg hits)` on a standard ticket |
| **`λ = L / q`** | The brief's ratio: payout lift per unit of added loss probability |
| **`κ = ln(M_net) / (−ln(1 − q))`** | Same idea on the log scale, with an exact break-even at 1 |

Adding X multiplies the payout by `M_net` and the win probability by `1 − q`, so expected return per dollar is multiplied by `M_net · (1 − q)`. Therefore:

- `κ > 1` ⇔ adding X raises expected return; `κ = 1` is neutral; `κ < 1` trades expected return for a bigger multiplier.
- In the brief's units the neutral value is `λ* = 1/(1 − q)`, a little above 1 (1.05 for a leg that misses 5%).
- With full credit and no fee, `κ > 1` ⇔ true hit rate > ask. With credit `c`, the leg needs a true hit rate of at least `a / c`.

`q` is **conditional on the base surviving**. For an independent leg it is the leg's own miss rate. For a same-game leg it is lower when the leg moves with the base and higher when it moves against it, so the mapper cannot rank same-game cells from quotes alone; it needs a co-hit table (§5.4).

### 2.2 One-miss tickets

On a collection where one leg may miss, the added leg only costs the ticket when another leg has already missed. If `π₁` is the share of currently winning outcomes that are already on their one miss, the marginal loss probability is `q·π₁`. For a base of n independent 93% legs:

| Base legs | P(no miss) | P(exactly one miss) | `π₁` | Break-even lift for a 95% leg | Same leg, standard ticket |
|---|---|---|---|---|---|
| 4 | 0.748 | 0.225 | 0.231 | 1.012 | 1.053 |
| 8 | 0.560 | 0.337 | 0.376 | 1.019 | 1.053 |
| 12 | 0.419 | 0.378 | 0.475 | 1.024 | 1.053 |
| 16 | 0.313 | 0.377 | 0.546 | 1.028 | 1.053 |

This assumes the one-miss ticket pays the same whether zero or one leg misses, which I have not verified from a settled ticket. The point stands either way: the same leg has a different price of risk on a protected ticket, so the haircut table must be measured per collection.

A naming note. The repo uses "Protected Picks" for two things: CLA-038 uses it for the `*PROT` player-prop series (first-half exit protection on a leg), and the booster-universe note uses it for the `…-1MISS-R` collection. The schema below carries both: `prot_series` per leg and `collection` per RFQ. GB-145 used `*PROT` legs in the standard collection.

### 2.3 Fee drag on the marginal lift

The fee rises as the ticket price falls toward 50¢, so on short tickets part of an added leg's lift is paid back in fee. Share of the gross log-lift that survives the fee:

| Ticket YES price | 0.75 | 0.50 | 0.20 | 0.05 | ≤ 0.01 |
|---|---|---|---|---|---|
| Net share (94¢ or 98¢ leg) | 95.0% | 96.7% | 98.7% | 99.7% | 99.9%+ |

On 250x-plus tickets the marginal fee drag is nil. On a 1.3x test ticket it is 5% of the lift, so the mapper stores both gross and net.

---

## 3. What GB-145 shows once drift is controlled

### 3.1 How large the drift was

Maker `3bfc7aa4` quoted the unchanged base six times: 0.765, 0.741, 0.749, 0.765, 0.762, 0.780.

- Consecutive changes: root-mean-square 2.07% (all five), 1.68% (the four gaps of three minutes or less). The base moved +1.07% in 45 seconds and +2.33% in 59 seconds.
- Switching the control from "previous base" to "next base" moves a credit estimate by 2.2% on average (max 3.2%, n = 28).
- The quantity being measured is 1–3% for a 97–99¢ leg. Single interpolated comparisons cannot resolve those bands.

Interpolated, maker-matched log-credit (`ln M − ln(1/a)`, `3bfc7aa4` only):

| Class | n | Mean | SD | Naive 95% interval on credit |
|---|---|---|---|---|
| Cross-sport, independent | 16 | −0.31% | 1.68% | 98.8% to 100.6% |
| Other NBA game | 4 | −1.65% | 1.96% | — |
| All independent | 20 | −0.58% | 1.77% | 98.6% to 100.3% |
| Same game (DET@CHI) | 8 | −5.94% | 1.13% | 93.3% to 95.1% |

Within the independent class, round 1 has SD 0.76% (n = 9) and round 2 has 2.47% (n = 7). Nothing about the added legs changed between rounds; three of the four base legs went into play at about 5:11 PM. Four consecutive round-2 independents (5:16:59–5:17:57 PM) all read −2% to −3.3%, a time cluster, not four haircuts.

### 3.2 The same-second posted-product control

Define `ρ = P_maker / Π(displayed side asks of every leg on the ticket)`, using the leg books read in the same second as the RFQ. No time interpolation is involved; the base legs' drift cancels because their asks are in the denominator.

`3bfc7aa4`, `ln ρ` by ticket class:

| Class | n | Median | MAD | Mean | SD | Within ±0.10% of the independent median |
|---|---|---|---|---|---|---|
| Independent variants | 20 | +0.20% | 0.06% | +0.30% | 1.61% | 14 of 20 |
| Independent, base all pre-game (to 5:09:01 PM, incl. first base) | 10 | +0.21% | 0.03% | +0.01% | 0.68% | 9 of 10 |
| Base re-quotes | 6 | −0.90% | 1.10% | −1.95% | 2.60% | 3 of 6 |
| Same-game variants | 8 | +5.93% | 1.12% | +5.16% | 2.12% | 0 of 8 |

So this maker's rule on a ticket of independent legs is: **price = product of the leg asks × 1.002**, about one to two ticks of margin. The heavy tails are six independent variants and three bases that sit off the median. Each traces to a thin or moving leg at that second:

| RFQ | `ln ρ` | What the books show |
|---|---|---|
| R1 NCAAF Minnesota NO 17.5+ | −1.93% | Added leg's top-of-book was 3 contracts; maker valued it near 92¢ against a 94¢ display |
| R2 NHL PIT@CAR | −1.89% | Flagg ask showed 1 contract with the bid collapsed to 46¢ |
| R2 NHL CBJ@WSH (78¢) | −0.86% | Hockenson bid collapsed to 38¢; the added leg had moved 92¢ → 78¢ since round 1 |
| R2 NHL TB@FLA | +6.39% | Powell displayed 93¢; 20 seconds later he displayed 99¢. Repricing Powell at 99¢ gives 0.7726 against the 0.772 quoted |
| R1 NBA NOP@BKN total | +1.15% | Book looked normal, but the game was tied in the fourth quarter. Maker's value looks like 99¢ against a 98¢ display |
| Bases at 5:12:34 and 5:13:19 PM | −5.1% | Hockenson displayed 96¢ with a 33¢ bid; 19 seconds later he displayed 91¢. At 91¢ the rule gives 0.741 and 0.749, exactly the two quotes |

The maker prices from its own leg values, which equal the displayed asks most of the time and deviate when a leg is thin or moving. That is why the estimator in §4.5 uses medians and a stale-book filter.

**Hold-out check.** Fitting the two numbers on round 1 only (baseline `ln ρ` = +0.22%, same-game surcharge = +6.17%) and predicting round 2: median absolute error 0.06% of price on 9 independent variants (6 of 9 within 0.1%) and 0.92% on 5 same-game variants.

### 3.3 Independent legs

With the base static (5:06:10–5:08:04 PM, base legs unchanged at 94/95/90/95¢, base quote 0.765):

| Added leg | Ask | `0.765 × ask` | Quoted | Credit, static base | Credit reported by GB-145 |
|---|---|---|---|---|---|
| NHL PIT@CAR NO Over 9.5 | 94¢ | 0.7191 | 0.719 | 100.0% | 99.9% |
| NHL TB@FLA NO Over 9.5 | 99¢ | 0.7574 | 0.757 | 100.0% | 99.7% |
| NHL NYI@BOS NO Over 9.5 | 85¢ | 0.6503 | 0.651 | 99.9% | 99.4% (this maker) |
| NHL CBJ@WSH NO Over 9.5 | 92¢ | 0.7038 | 0.704 | 100.0% | 99.3% |
| NHL VGK@SJ NO Over 9.5 | 92¢ | 0.7038 | 0.704 | 100.0% | 99.2% |
| NHL UTA@LA YES Over 2.5 | 98¢ | 0.7497 | 0.750 | 100.0% | 99.0% |

Pass-through slope for this maker (regression through the origin of `ln M` on `ln(1/a)`, nearest own base): **1.008 on NHL additions (n = 10)**, 0.89 on other independent additions (n = 10; the round-2 time cluster drags it down).

**Being in play did not cost an independent leg any credit.** PIT@CAR (second period), TB@FLA (third period) and NYI@BOS (intermission) are in the table above at 99.9–100.0%; TOR@ORL's total (second quarter) was paid 100.1% and NOP@BKN's (fourth quarter, tied) 99.1%.

The practical statement survives and gets sharper: with this maker present, an independent 85–99¢ leg adds its full `1/ask`. The qualifier is the maker's own value of the leg, which was 2¢ below a thin display once (NCAAF, paying 102%) and 1¢ above once (NOP@BKN, paying 99%).

In dollars, on the $5 request: the base returned 6.42 contracts, $6.42 if it wins. Adding CBJ@WSH NO Over 9.5 at 92¢ returned 6.95 contracts, **+$0.53**, for a leg the market prices at an 8% miss. Adding NYI@BOS at 85¢ returned 7.59 from `91e827a3` (7.49 from `3bfc7aa4`), **+$1.17**.

### 3.4 Same-game legs

All eight observations where `3bfc7aa4` quoted a DET@CHI addition:

| Added leg | Ask | `ln ρ` | Surcharge over baseline | Credit | Realised lift (maker-matched) |
|---|---|---|---|---|---|
| Ausar Thompson 4+ reb `*PROT` YES (R1) | 93¢ | 6.39% | 6.2% | 94.0% | +1.1% |
| Ausar Thompson 4+ reb `*PROT` YES (R2) | 91¢ | 6.53% | 6.3% | 93.9% | +3.5% |
| Daniss Jenkins 1+ 3PM `*PROT` YES (R2) | 85¢ | 5.47% | 5.3% | 94.9% | +10.0% |
| Tre Jones NO 20+ pts (R2) | 96¢ | 6.49% | 6.3% | 93.9% | −2.1% |
| NO Chicago by 24.5+ (R1) | 98¢ | 1.23% | 1.0% | 99.0% | −1.4% |
| NO Chicago by 24.5+ (R2) | 98¢ | 4.28% | 4.1% | 96.0% | −3.2% |
| NO Over 254.5 (R1) | 96¢ | 7.65% | 7.5% | 92.8% | −2.8% |
| NO Over 254.5 (R2) | 96¢ | 3.26% | 3.1% | 97.0% | −2.8% |

- Median surcharge 5.7%, mean 5.0%. The interpolated estimator gives 5.9% (SD 1.1%); the two controls agree on the level.
- Rank-sum against the 20 independent variants: U = 155.5 of 160, z = 3.84.
- **The surcharge is flat in price.** It is about the same on an 85¢ leg and a 96¢ leg, so the lift is positive only when the leg is cheap enough: `M = c / a > 1` needs `a < c`, about 94¢.
- **It is not what correlation would charge.** A NO on the game total and a NO on a Chicago blowout should, if anything, move against a Chicago scorer's points floor; a fair model would pay more than `1/ask` for them. They were surcharged like the YES floors. A 6% surcharge on Thompson's rebounds would need P(Thompson 4+ reb | Powell 10+ pts) near 99% against 93% unconditionally, which is not plausible for players on opposite teams.
- **Break-even hit rates** for a same-game addition at a 5.7% surcharge: 85¢ leg 90.0%, 88¢ leg 93.2%, 91¢ leg 96.3%, 93¢ leg 98.5%; from 94.5¢ up no hit rate is enough.

In dollars: between two base quotes worth $6.55 and $6.42, the ticket with the extra DET@CHI NO Over 254.5 leg was worth **$6.29**. It added a leg and paid less.

**Timing against the tip.** DET@CHI tipped at about 5:11 PM PT. The round-1 Thompson quote (5:10:18 PM) came under a minute before the tip and carried 6.2%; the round-1 spread quote (5:10:57 PM) sat on the tip and carried 1.0%; everything after was in the first quarter. With in-play independent legs paid in full (§3.3), the surcharge follows the shared game, not live play.

Limits of this result: one game, one evening, one maker, no quote taken well before tip, and round-1 same-game legs quoted last. Treat 5–6% as the working number and the flatness as a hypothesis the swap-base design (§4.6) will confirm or reject.

### 3.5 When the full-credit maker declines

`3bfc7aa4` quoted all 6 bases and 28 of 34 variants.

| | Maker absent | Maker present |
|---|---|---|
| Added leg ask ≥ 99¢ | 4 | 3 |
| Added leg ask < 99¢ | 2 | 25 |

One-sided hypergeometric p = 0.0096. Both tickets containing a 100¢ leg lost the maker. The other absences: Claxton 2+ reb at 99¢ with a 1¢ bid (twice), Tre Jones NO with a 38¢ bid and one contract showing, and the Jenkins leg while a base leg's bid had collapsed to 28¢.

| Ticket where the maker was absent | Best remaining | Payout against the base |
|---|---|---|
| NBA NOP NO by 11.5+ (100¢) | `6105863f` 0.794 | −5.5% (about −$0.35 on $5) |
| Claxton 2+ reb `*PROT` YES 99¢ (R1) | `91e827a3` 0.736 | +1.7% |
| Claxton 2+ reb `*PROT` YES 99¢ (R2) | `6105863f` 0.843 | −10.6% |
| Tre Jones NO 20+ pts 96¢ (R1) | `1768041e` 0.959 | −22.2% |
| Jenkins 1+ 3PM `*PROT` YES 88¢ (R1) | `6105863f` 0.710 | +4.7% against a naive +13.6% |
| 3× NHL NO Over 9.5 incl. a 100¢ leg (R1) | `91e827a3` 0.644 | +15.3% (full credit from the entrant maker) |

A wide book alone did not predict absence (3 absent of 8 tickets with a leg spread of 50¢ or more, against 3 of 32 otherwise). The usable rule is narrower: **a leg asking 100¢, or 99¢ with no real bid, is the trigger.**

### 3.6 Maker profiles

Pass-through slope `β` (through-origin regression of the maker's own `ln(P_base/P_variant)` on `ln(1/a)`, nearest own base); "ties" counts variants priced within one tick of the maker's own base.

| Maker | Quoted | NHL additions | Other independent | Same-game | Type |
|---|---|---|---|---|---|
| `3bfc7aa4` | 34 of 40 | β 1.008 (n 10, 0 ties) | β 0.89 (n 10) | β 0.32 (n 8) | Full credit on independent legs; flat same-game surcharge; leaves on 99–100¢ one-sided legs |
| `91e827a3` | 5 of 40, never a base | best on all 5; `ρ` median 0.978 | — | 1 (Claxton) | Entrant; prices 1–5.5% below the ask product when NHL legs are present |
| `6105863f` | 38 of 40 | β 0.047 (n 11, 6 ties) | β 0.67 (n 11) | β 0.89 (n 10) | Ignores NHL legs; own base unstable in round 2 (0.786 → 0.889 → 0.812) |
| `c1789477` | 15 of 40 | absent on all 6 NHL-added tickets after it first appeared | β 0.75 (n 7) | β 0.65 (n 5) | Two-sided quotes about 7¢ wide; skips NHL |
| `e71b6228` | 8 of 40 | β 0.95 (n 4) | β 0.83 (n 2) | — | Two-sided about 15¢ wide; second-best several times |
| `<redacted>` | 7 of 40, round 1 only | β 0.67 (n 6) | — | — | Partial credit |
| `1768041e` | 40 of 40 | β 0.47 | β 0.15 | β 0.16 | Wide (0.80–0.97); best once, when only it and the placeholder quoted |
| `1a8d2a90` | 39 of 40 | — | — | — | Placeholder: `no_bid` 0.001 on 37 of 39 |

Maker ids are hashes from one evening. Whether an id is stable across days is unknown and is the first thing the extended sample should establish.

### 3.7 Fees are inside the quote

A quote's `no_contracts_fp` equals `floor(100 × $5 / (P + 0.07·P·(1 − P))) / 100` on 192 of 206 quotes, and is within 0.012 contracts on all 206. The contract count the maker returns already nets the taker fee, so dollars-if-win can be read straight off the quote. This agrees with KMS-14's fee finding on fills.

### 3.8 Seed haircut table

Maker `3bfc7aa4`, single-leg additions, credit from the same-second control (`exp(−(ln ρ − 0.0020))`), base tier 1.3x, standard collection. "Stale" marks an observation where some leg showed fewer than 10 contracts or a spread above 5¢. Per-observation rows are in `CLA-076_scripts/haircut_seed_obs.jsonl`.

| Relation | Series | Side | Band | n | Maker absent | Credit per observation | Stale |
|---|---|---|---|---|---|---|---|
| Cross-sport | KXNHLTOTAL | NO | 80–89 | 2 | 0 | 0.999, 1.011 | 1 |
| Cross-sport | KXNHLTOTAL | NO | 90–94 | 3 | 0 | 1.000, 1.000, 1.000 | 0 |
| Cross-sport | KXNHLTOTAL | NO | 95–97 | 1 | 0 | 1.021 | 1 |
| Cross-sport | KXNHLTOTAL | NO | 98–99 | 2 | 0 | 1.001, 0.940 (Powell reprice) | 1 |
| Cross-sport | KXNHLTOTAL | YES | 98–99 | 1 | 0 | 1.000 | 0 |
| Cross-sport | KXEPLSPREAD | NO | 95–97 | 1 | 0 | 0.999 | 0 |
| Cross-sport | KXEPLSPREAD | NO | 98–99 | 2 | 0 | 1.000, 1.000 | 1 |
| Cross-sport | KXNCAAFSPREAD | NO | 90–94 | 1 | 0 | 1.022 | 1 |
| Cross-sport | KXNCAAFSPREAD | NO | 95–97 | 1 | 0 | 1.000 | 1 |
| Other game, same sport | KXNBATOTAL | NO | 90–94 | 1 | 0 | 1.001 | 0 |
| Other game, same sport | KXNBATOTAL | NO | 98–99 | 3 | 0 | 0.991, 1.001, 1.000 | 1 |
| Other game, same sport | KXNBASPREAD | NO | 100 | 1 | 1 | — | 0 |
| Same game | KXNBAREBPROT | YES | 90–94 | 2 | 0 | 0.940, 0.939 | 1 |
| Same game | KXNBAREBPROT | YES | 98–99 | 2 | 2 | — | 2 |
| Same game | KXNBA3PTPROT | YES | 80–89 | 2 | 1 | 0.949 | 2 |
| Same game | KXNBAPTSPROT | NO | 95–97 | 2 | 1 | 0.939 | 2 |
| Same game | KXNBASPREAD | NO | 98–99 | 2 | 0 | 0.990, 0.960 | 0 |
| Same game | KXNBATOTAL | NO | 95–97 | 2 | 0 | 0.928, 0.970 | 0 |

Eighteen cells, none with more than three observations, covering 6 of the 110 eligible series. This is a seed, not a map.

---

## 4. Measurement protocol

### 4.1 Who may run it

`HARNESS_CONTRACT.md` §2 reserves RFQs and quote endpoints to the order-authorised role; research workers, Freebuff sessions included, never send them. This brief repeats that. So the work splits in two:

- **Collector** (authorised operator run, same pattern as GB-145's `rfq_experiment.py`): creates, reads and deletes RFQs from a spec file. Needs Blaine's go-ahead per session.
- **Mapper** (Freebuff, §8): builds spec files, parses collector output, computes the table. Touches no endpoint.

Collector guard rails, all present or easy to add to the existing script: one RFQ open at a time; $5.00 target cost; `rest_remainder: false`; no code path that calls an accept or order endpoint; delete in a `finally` block and require a 204; after the session, list open RFQs and require zero; stop the session on any non-204 delete.

### 4.2 The observation unit

One observation is a **sandwich**:

1. Read top-of-book (bid, ask, size, last trade) for every leg.
2. Create the RFQ; wait 9 s; read quotes; wait 3 s; read again and keep the longer list (GB-145's timing, which produced 2–9 quotes every time).
3. Read every leg's top-of-book again. *(New. GB-145 read the books once.)*
4. Delete the RFQ.

A leg is flagged `stale` if its ask differs between the two reads, its displayed size is under 10 contracts, its spread exceeds 5¢, or its ask is more than 2¢ from the last trade. GB-145 spaced RFQs about 19 seconds apart, roughly 190 per hour.

### 4.3 Base tickets

- Every base leg at least 60 minutes from its start time. No live leg in a base. GB-145's clean stretch is exactly the stretch before three base legs started at 5:11 PM, so this alone should remove most of the noise seen afterwards.
- Four independent legs from four games, two sports where possible, each with spread ≤ 2¢, displayed size ≥ 50 contracts and ask 88–96¢.
- Standing rules apply to the test tickets as they do to real ones: every YES player prop is a `*PROT` market, no NCAAB or WCBB leg anywhere, NO legs on YES-only events are not requested.
- At least three different base tickets per slate window, so a cell is never a property of one base.
- Base tiers for the multiple dimension: T1 about 1.3x (price 0.75), T2 about 4x (0.25), T3 about 20x (0.05), T4 about 125x (0.008).

### 4.4 Block design

1. **Calibration block:** the base five times back to back. This gives each maker's quote noise `s_m` and baseline `ln ρ` for that base, and tells the session whether the books are quiet. If `3bfc7aa4`-type baseline `ln ρ` has a range above 0.5% across the five, pick another base.
2. **Interleaved blocks:** `B, V, V, V, B, V, V, V, B …`, so every variant has a base within two RFQs (under 40 seconds) on each side.
3. **Randomised order:** variant order is shuffled within each block and relation classes are mixed inside a block. No class is ever quoted "last".
4. **Repeat across time:** each cell is observed on at least three slates. Five observations on one evening count as one cluster for interval purposes.
5. **Abort rules:** stop a block if two consecutive bases differ by more than 1% for the reference maker, if any base leg is flagged stale twice running, or if a base leg comes within 60 minutes of start.

### 4.5 Estimators

For maker `m`, variant observation `i`, with `A` the product of displayed side asks at the first book read:

- **E1, same-second posted-product (primary):** `h1 = [ln(P_v / A_v)] − [median ln(P_b / A_b) over the block's clean bases]`. This is the haircut of the added legs against their displayed asks, net of the maker's standing margin. Credit is `exp(−h1)`.
- **E2, bracketed maker-matched (check):** `h2 = Σ ln(1/a_added) − ln(P̄_b / P_v)`, with `P̄_b` the time-weighted mean of the two bracketing bases from the same maker.
- Report both. Flag the observation when `|h1 − h2| > 1%`, and drop E1 when any leg is stale.
- **Cell value:** the median of clean observations, with the median absolute deviation and the count. Medians, because a quarter of GB-145's independent observations were knocked off by a moving leg.
- **Best-quote credit** is reported separately from maker-matched credit, with the identity of the best maker. A fall in best-quote credit caused by the best maker leaving is an abstention event (§6), not a haircut.
- Makers with no base quote (entrants) get `ρ` only.

### 4.6 Separating same-game from live, and from the maker's view of the leg

For a target game G and a candidate leg X in G, quote four tickets in one randomised block:

| Ticket | Contents |
|---|---|
| `B_in` | one leg from G plus three legs from other games |
| `B_in + X` | adds X |
| `B_out` | `B_in` with the G leg swapped for a like-priced leg from a game not otherwise used |
| `B_out + X` | adds X |

Same-game surcharge = `[ln ρ(B_in+X) − ln ρ(B_in)] − [ln ρ(B_out+X) − ln ρ(B_out)]`. The maker's own value of X appears in both brackets and cancels; what is left is the price of X sharing a game with the base.

Three arms:

- **Pre-game arm** (G at least 60 minutes from start). Answers whether the surcharge exists away from live play.
- **Sign arm.** Pairs chosen so that X should move with the G leg (same player's related floor, team total with that team's scorer) and pairs where it should move against (game-total NO with a scorer's floor). A flat surcharge on both confirms §3.4; a difference means the maker models correlation, which is what CLA-077 needs to know.
- **Live arm**, only if Blaine approves quoting on in-play games: the same four tickets with G in play.

### 4.7 Base multiple and tick resolution

KMS-14 found the haircut tracks the posted multiple and that added-leg retention fell to 0.88 on 100–500x bases and 0.81 above 500x. The table therefore carries a base tier, and T1 results are not extrapolated.

Quotes move in $0.001 steps at or above $0.01 and $0.0001 below it. One tick as a share of price, and the stack needed for a signal of at least ten ticks:

| Tier | Price | One tick | Legs needed at 94¢ | Legs needed at 98¢ |
|---|---|---|---|---|
| T1 | 0.75 | 0.13% | 1 | 1 (2 at 99¢) |
| T2 | 0.25 | 0.40% | 1 | 2 |
| T3 | 0.05 | 2.0% | 4 | 10 |
| T4 | 0.008 | 1.25% | 3 | 7 |

At T3 and T4 a single 98¢ leg is worth about one tick, so single-leg credit there is unmeasurable. The protocol adds **stacks** of k like legs from k different games and reports the average credit per leg. GB-145's 3×NHL tickets are the template (credit 99.9% for the round-2 stack under E1, on a combined naive lift of 42%).

### 4.8 Replicates

Observations needed for a 95% half-width `δ` on a cell's log-credit, from the noise measured here:

| Control | Per-observation SD | δ = 1% | δ = 0.5% | δ = 0.2% |
|---|---|---|---|---|
| Interpolated base, moving books | 1.45% | 9 | 33 | 202 |
| Interpolated base, quiet books (round 1) | 0.76% | 3 | 9 | 56 |
| Same-second product, clean books | 0.06–0.09% | 1 | 1 | 1 |

With E1 the constraint is contamination, not variance. Probability that a cell median is corrupted, by number of observations and by the share of observations hit by a moving leg:

| Observations per cell | 10% hit (quiet window here) | 30% hit (whole session here) |
|---|---|---|
| 3 | 2.8% | 21.6% |
| 5 | 0.9% | 16.3% |
| 7 | 0.3% | 12.6% |
| 9 | 0.1% | 9.9% |

**Rule: five clean observations per cell across at least three slates**, on pre-game bases. If a session's calibration block shows more than 20% stale flags, stop and move to a quieter window instead of adding observations.

### 4.9 Collection plan

The series table lists 117 sports series outside NCAAB/WCBB; 110 have at least one tight 80–98¢ side, 4,348 sides in all (2,430 at 90¢ or more): NFL 33 series and 2,190 sides, NBA 30 and 1,208, NHL 10 and 494, soccer 21 and 292, NCAAF 11 and 153, international basketball 3 and 5, darts 1 and 5, cricket 1 and 1.

| Phase | Purpose | Cells | RFQs | Time at 190/hour |
|---|---|---|---|---|
| A | Independent additions, T1, standard collection: the 37 series with 40+ booster sides, by side and band (about 120 cells), 5 observations each, one base per three variants | 120 | 800 | 4.2 h |
| B | Same-game swap-base, pre-game: 12 game-and-type cells, 5 observations, 4 tickets each | 12 | 240 | 1.3 h |
| C | Tiers T2–T4 with stacks: 10 families, 3 tiers, 3 observations | 30 | 180 | 0.9 h |
| D | One-miss collection repeat of the 20 best Phase A cells | 20 | 135 | 0.7 h |
| Total | | | about 1,350 | about 7 h, spread over a week |

Sessions of about 150 RFQs.

**Scheduling constraint.** The saved Kalshi pacing page (`docs/pm_kalshi_rate_limits.md:37`) says RFQ creation and cancellation draw on the same write allowance as order placement. Each observation is two writes (create, delete), about six per minute at GB-145's spacing, which met no refusal over 40 RFQs. A collector session should still never overlap a Bet Placer placement window, so that test requests cannot crowd out real orders.

**Unknown, to watch from the first session:** whether makers change behaviour toward a requester who never trades. The drift monitor for the second is the reference maker's base `ρ` and presence rate per session; pause if `ρ` rises above 1.005 or presence falls below 80%.

---

## 5. Schema

Files live beside the collector output; the mapper writes them. Field names are final unless noted.

### 5.1 `rfq_obs` — one row per RFQ per maker (`rfq_haircut_obs.v1`)

| Field | Type | Notes |
|---|---|---|
| `session_id`, `block_id`, `seq` | str, str, int | Order inside the block |
| `ts_pt` | ISO time | RFQ creation |
| `collection` | str | `KXMVECROSSCATEGORY-R`, `…-1MISS-R`, … |
| `base_id`, `base_tier` | str | Hash of the base leg set; T1–T4 |
| `role` | `base` \| `variant` \| `calibration` | |
| `legs[]` | array | `ticker`, `series`, `game_key`, `sport`, `side`, `ask`, `bid`, `size`, `last`, `ask_after`, `bid_after`, `prot_series` (bool), `minutes_to_start`, `stale` (bool) |
| `added[]` | array | Indices of the legs not in the base |
| `relation` | `cross_sport` \| `cross_game_same_sport` \| `same_game` \| `same_game_swap_out` | Per added leg, worst case for the ticket |
| `live_flag` | bool | Any added leg's game in play |
| `posted_product` | float | `Π` side asks, first read |
| `maker_id` | str | 8-character prefix is enough for display |
| `maker_present` | bool | False rows are written for known makers that did not quote |
| `no_bid`, `yes_bid` | float | Raw quote |
| `yes_price` | float | `1 − no_bid` |
| `contracts` | float | `no_contracts_fp` |
| `dollars_if_win` | float | Contracts × $1 on the $5 request |
| `ln_rho` | float | `ln(yes_price / posted_product)` |
| `is_best`, `rank` | bool, int | Within the RFQ |
| `h1`, `h2` | float | §4.5; null for bases and entrants |
| `flags[]` | array | `stale_leg`, `e1_e2_disagree`, `placeholder`, `maker_entrant`, `tick_limited` |

### 5.2 `haircut_cell` — the haircut table (`rfq_haircut_cell.v1`)

Key: `series`, `side`, `price_band`, `same_game` (the four the brief asks for), plus `relation`, `collection`, `base_tier`, `live_flag`, `prot_series`, `maker_scope` (`best`, `reference`, or a maker id).

Bands: `80-84`, `85-89`, `90-94`, `95-97`, `98-99`, `100`.

| Field | Notes |
|---|---|
| `n_obs`, `n_clean`, `n_slates`, `n_bases` | Counts |
| `credit_med`, `credit_mad` | E1 on clean observations |
| `credit_e2_mean`, `credit_e2_sd` | Cross-check |
| `lift_med`, `lift_net_med` | `M − 1`, `M_net − 1` |
| `p_negative_lift` | Share of observations with `M < 1` |
| `abstain_rate_ref` | Share where the reference maker did not quote |
| `best_maker_mode`, `best_minus_second_med` | Who wins the cell and by how much |
| `ask_mean` | Mean ask of the added legs |
| `q_hat`, `q_hi`, `n_graded`, `q_source` | Miss rate, its 95% upper bound, graded count, ledger name (§5.4) |
| `lambda`, `kappa`, `kappa_lcb` | §2.1 and §7.2 |
| `gate_status` | `rule_blocked`, `unrated`, `quote_fail`, `hit_fail`, `eligible` |
| `updated_pt` | |

### 5.3 `maker_profile` (`rfq_maker_profile.v1`)

Key: `maker_id`, `series_family` (sport plus market type), `relation`.

Fields: `n_rfq_seen`, `n_quoted`, `presence_rate`, `presence_rate_base`, `beta`, `beta_n`, `tie_rate`, `ln_rho_med`, `ln_rho_mad`, `two_sided_rate`, `two_sided_width_med`, `best_rate`, `class` (§6), `first_seen_pt`, `last_seen_pt`.

### 5.4 Denominator ledger

`q` does not come from RFQs. The mapper joins `haircut_cell` to graded-leg ledgers by `series`, `side`, `price_band`:

- Independent legs: per-family hit rates from the forward tracker and the placed-leg ledger that KMS-14 used, after the same vetoes the builder applies.
- Same-game legs: a co-hit table keyed by the pair of market types and their roles (same team, opposing team, game total), giving `P(X hits | G leg hits)`. Until that exists, same-game cells are `unrated`.

Mind the ledger traps already recorded in project notes: `legs_all.jsonl` counts cash-outs as wins, and unpriced tickets add phantom expected wins.

---

## 6. Detecting makers that ignore added legs

Computed per maker, per series family, per relation, on variants whose expected price move is at least five ticks, with the maker's own nearest base as reference. Minimum five such observations before a label is assigned.

| Label | Rule | GB-145 example |
|---|---|---|
| `placeholder` | `no_bid ≤ 0.002` on 80% or more of its quotes | `1a8d2a90`: 37 of 39 |
| `frozen` | Tie rate ≥ 50% (variant within one tick of own base) **or** `β ≤ 0.20` | `6105863f` on NHL: 6 ties of 11, `β` = 0.047 |
| `partial` | `0.20 < β < 0.90` | `<redacted>` on NHL 0.67; `c1789477` 0.75 |
| `full` | `β ≥ 0.95` and cell `ln ρ` within 0.5% of the maker's baseline | `3bfc7aa4` on NHL 1.008 |
| `surcharge` | `ln ρ` exceeds the maker's baseline by more than 2% on a relation class | `3bfc7aa4` same-game: +5.7% |
| `entrant` | Quotes variants in a family but under 20% of bases | `91e827a3`: 0 of 6 bases, 5 variants |
| `abstainer` | Presence on the class under 20% while base presence is 80% or more | `3bfc7aa4` on 100¢ legs (0 of 2); `c1789477` on NHL-added tickets (0 of 6) |
| `unstable` | Own base quotes vary by more than 5% root-mean-square between consecutive bases | `6105863f` (6.9% across the six bases; 0.786 → 0.889 → 0.812 in round 2) |

How the labels are used:

1. **A frozen maker is never evidence of a haircut.** Its quotes are excluded from "market credit" for the family it ignores. Ignoring a leg means paying nothing for it; there is nothing to collect from that maker by adding the leg.
2. **A frozen maker becoming the best quote is an alarm.** It means the full-credit maker left. The ticket-level rule: if the best quote on B+X is from a maker labelled `frozen`, `placeholder` or `unstable` for X's family, or the reference maker was present on B and is absent on B+X, treat the addition as failed and do not take the quote.
3. **Entrants are where the table can show credit above 100%.** `91e827a3` paid 1.3–1.4% more than `3bfc7aa4` on NHL-added tickets. The mapper tracks which families summon an entrant, because adding one such leg can improve the price of the whole ticket.
4. **Series blindness is tested directly.** For each maker the spec includes at least one leg from every sport on a T1 base, so a family-level `β` exists for every maker that quotes bases.
5. **Stability first.** All of this assumes a maker id means the same desk tomorrow. The first cross-day session reports, per id, whether its class repeated.

---

## 7. Ranking criteria

### 7.1 Gates, in order

True hit probability comes before quote value, as instructed, so a cell is ranked only after it clears the gates.

| Gate | Requirement |
|---|---|
| G0 Rules | Not NCAAB/WCBB. YES player props only from `*PROT` series. Side is combo-eligible. Measured on the collection the ticket will use, Protected Picks on. |
| G1 Hit probability | At least 150 graded legs from at least 30 games in the cell's family and band, after vetoes. 95% lower bound of the hit rate ≥ `ask_mean − 1 point`, and ≥ 93% absolute. Same-game cells also need the co-hit table. |
| G2 Quote integrity | At least 5 clean observations over 3 slates. Reference-maker presence ≥ 90%. `p_negative_lift ≤ 5%`. Median credit ≥ 0.99 for independent relations. |
| G3 Tier match | Measured at the base tier of the ticket it will be used on, or one tier above. |

Why 150: with no misses, n legs bound the miss rate below 23.8% (n = 11), 22.1% (12), 11.7% (24), 5.9% (49), 3.0% (99), 2.0% (149), 1.0% (299).

### 7.2 Score

`κ_LCB = ln(M_net at the lower quartile of observed lift) / (−ln(1 − q_hi))`, with `q_hi` the 95% upper bound of the conditional miss rate.

- Rank eligible cells by `κ_LCB`, highest first. `λ = lift_net_med / q_hat` is reported beside it as the brief's ratio.
- Tie-breakers, in order: lower `abstain_rate_ref`; more distinct games available per slate; lower `credit_mad`.
- A cell with `κ_LCB < 1` still appears. It is labelled "multiplier at a cost" with the cost stated: each such leg multiplies expected return by `M_net·(1 − q)`.

### 7.3 Where the families stand today

**Numerator known, denominator not certified** (credit from §3.8, `3bfc7aa4`, T1, standard collection):

| Family | Credit seen | Hit rate needed for κ ≥ 1 | Graded evidence on hand | Status |
|---|---|---|---|---|
| NHL game total NO Over 9.5+, YES Over 2.5 (cross-sport) | 100% (9 obs; 1.008 slope) | ≥ ask | none sized | `unrated` |
| EPL spread NO, underdog by 1.5+/2.5+ | 100% (3 obs) | ≥ ask | none | `unrated` |
| NCAAF spread NO | 100–102% (2 obs) | ≥ ask | none | `unrated` |
| NBA game total NO, other game | 99–100% (4 obs) | ≥ ask | 11 legs, no miss (miss < 23.8%) | `unrated` |
| NBA spread NO at 100¢ | maker absent, −5.5% | — | 12 legs, no miss | `quote_fail` |
| Any same-game addition ≥ 95¢ | 93–99%, lift negative | impossible at 5.7% surcharge | — | `quote_fail` |
| Same-game `*PROT` YES 85–93¢ | 94–95% | 90.0% at 85¢ to 98.5% at 93¢, conditional on the base | — | `unrated` |

**Denominator known, numerator assumed full** (KMS-14 forward tracker, 92–99¢ legs at last pre-tip snapshot; κ and λ at 100% credit; κ_LCB uses the Wilson upper bound on the miss rate):

| Family | n | Mean ask | Miss | Miss, 95% upper | λ | κ | κ_LCB | κ with same-game surcharge |
|---|---|---|---|---|---|---|---|---|
| NBA rebounds YES | 289 | 0.940 | 6.9% | 10.4% | 0.93 | 0.87 | 0.56 | 0.07 |
| NBA threes NO | 686 | 0.948 | 6.6% | 8.7% | 0.83 | 0.78 | 0.59 | < 0 |
| NBA assists NO | 549 | 0.953 | 6.4% | 8.8% | 0.77 | 0.73 | 0.53 | < 0 |
| NBA points NO | 571 | 0.946 | 7.5% | 10.0% | 0.76 | 0.71 | 0.53 | < 0 |
| NBA assists YES | 225 | 0.948 | 8.0% | 12.3% | 0.69 | 0.64 | 0.41 | < 0 |
| NBA rebounds NO | 604 | 0.950 | 8.3% | 10.8% | 0.63 | 0.59 | 0.45 | < 0 |
| NHL points NO | 397 | 0.939 | 10.6% | 14.0% | 0.61 | 0.56 | 0.42 | 0.05 |
| NBA points YES | 94 | 0.933 | 13.8% | 22.2% | 0.52 | 0.47 | 0.28 | 0.08 |
| NBA threes YES | 96 | 0.932 | 14.6% | 23.0% | 0.50 | 0.45 | 0.27 | 0.09 |

These are unconditional tracker rates, before the builder's vetoes, and KMS-14 records that the placed-leg ledger disagrees with the tracker on several families (NHL points NO misses 10.6% in the tracker and 5.2% in placed legs). No family clears G1 on this evidence, and none reaches κ = 1 even at the point estimate. The NCAAB families that did are excluded by rule.

**Reading the two tables together.** The legs with proven full credit have unknown hit rates; the legs with known hit rates are overpriced. The highest-value next data is graded outcomes for the team-level tail markets (NHL, NBA, NFL, soccer totals and spreads on the NO side), which is CLA-073's subject, joined to this table.

### 7.4 Rules that follow now, without more data

1. Read every quote and identify the maker. Best beat second-best by a median 4.0% here.
2. Add boosters from games not already on the ticket. Independent 85–99¢ legs received full credit from the reference maker.
3. Do not add a same-game leg priced 95¢ or more to raise payout; the observed surcharge exceeds its lift. Cheaper same-game legs need a conditional hit rate above `ask × 1.059`.
4. Re-quote after each addition. If the reference maker is gone or the best quote paid less than before, remove the leg.
5. Do not add a leg asking 100¢, or 99¢ with no real bid. It adds no payout and removed the best maker in both cases observed.
6. **Rung substitution.** When a safer ceiling rung is unusable (100¢ or one-sided, maker absent, cell `quote_fail`), switch to a different player or game in the same safety band. Do not tighten the rung on the same player to get the payout back: that raises `q` to recover a lift the safer rung never offered.
7. `*PROT` stays mandatory on every YES player prop and Protected Picks stays on for every Kalshi parlay. The mapper measures the price of those choices; it does not relax them. Dabble slips are outside this mapper and stay at exactly 16 legs.
8. Size test requests at $5. Nothing here is evidence about quotes at larger dollar stakes.

---

## 8. Freebuff job

A ready-to-register prompt is saved at `research/claude_architect/reports/CLA-076_scripts/FBQ_proposed_rfq_haircut_mapper.txt` with the five sections `validate_queue_brief.py` requires. I did not touch the Freebuff queue; registration goes through `queue_lock.py`. Ids were being issued while this was written (FBQ-836 existed by 5:50 PM PT), so the prompt and the file names below use the placeholder `FBQ-NNN`; the id is assigned at registration.

**Scope.** Build the offline mapper and prove it on existing quote files. It extends FBQ-821 (which tests the three GB-145 hypotheses with interpolation) by replacing the control and producing reusable tables and spec files. It must not create RFQs.

| Part | Content |
|---|---|
| Objective | Implement §4.5 estimators, §5 tables, §6 maker classifier and a spec generator for the collector |
| Hypotheses | H1: reference-maker price = ask product × (1.002 ± 0.001) on clean independent tickets. H2: same-game surcharge 5–6%, flat in ask. H3: `6105863f` is frozen on NHL totals. H4: maker classes repeat across sessions. Counter-case stated first: one evening, one base, one same-game game |
| Data | `research/discovery/gb145_rfq_experiments/*.json`; `/workspace/gb144_prot_eve/*_quotes.json` if readable; the 70 RFQ quote lists and 136 nested pairs behind KMS-14; `data/real_kalshi_combos.jsonl` as a read-only file |
| Fixed split | Chronological. Fit on everything before 5:13:00 PM PT Dec 26 (round 1 and earlier sessions); test on round 2 and any later collector file. No refitting on the test part |
| Artifacts | `fbq-NNN_rfq_haircut_mapper.md` and `.json`; `rfq_obs.jsonl`, `haircut_cell.csv`, `maker_profile.csv`; `collector_spec_phaseA_<date>.json` built from the latest series table; the mapper script |
| Pass gate | Reproduces this report's check values (below) within tolerance; hold-out median absolute price error ≤ 0.25% on clean independent tickets; at least 50 RFQs parsed across at least two sessions; `verify_study_evidence.py` exit 0 |
| Fail or blocked | If fewer than two sessions are readable, deliver the mapper and the spec, mark H4 untested, and say so. No verdict on maker stability from one evening |
| Hard limits | No RFQs, quotes, orders or live endpoints; no databases; no secrets; `*PROT` and Protected Picks rules; no NCAAB; Dabble exactly 16 legs; dollars; local commits of own files only, never push |

**Check values the job must reproduce from the GB-145 files:**

| Quantity | Value |
|---|---|
| RFQs, quotes, makers | 40, 206, 15 |
| Reference maker `ln ρ`, 20 independent variants: median, MAD | +0.0020, 0.0006 |
| Same, within ±0.0010 of median | 14 of 20 |
| Same-game `ln ρ`, n = 8: median, mean | +0.0593, +0.0516 |
| Interpolated log-credit, same-game: mean, SD | −0.0594, 0.0113 |
| Reference maker absent | 6 of 34 variants; 4 of 7 with added ask ≥ 0.99 |
| `6105863f` NHL slope and ties | 0.047, 6 of 11 |
| Contract-count fee formula matches | 192 of 206 exact, 206 within 0.012 |

**The collector spec the job emits** (one JSON list per session, same shape as `rfq_spec.json` plus block fields) is described in `CLA-076_scripts/collector_spec_template.json`. Running it is not part of the Freebuff job.

---

## 9. Limits and open questions

- **One evening, one base, one same-game game.** Every same-game number is DET@CHI, quoted from under a minute before tip into the first quarter. Every independent number is against one four-leg `*PROT` base at 1.3x.
- **Maker identity.** All maker conclusions assume the 8-character ids are stable desks. Unverified across days.
- **Game states come from a 45-second tape.** Start times are good to about a minute. The tape covers NBA, NHL and NFL; the NCAAF leg's state is unknown, and MEM@LAC, VGK@SJ and UTA@LA are taken as pre-game because they have no in-play rows in the window.
- **One-miss payout structure** in §2.2 is an assumption. No RFQ has been quoted on the one-miss collection in this data.
- **Maker reaction to a requester who never trades** is unknown. RFQ writes share the order-write allowance (§4.9); the size of that allowance for this account was not checked.
- **Quotes, not fills.** No quote here was accepted, and CLA-020 logged accepted quotes that did not fill.
- **$5 requests.** Depth at production stakes is untested; makers may price size differently.
- **Denominators** in §7.3 are KMS-14's, not recomputed here, and are unconditional.
- **Method.** All arithmetic was done in `jq`. The through-origin slopes use the nearest own base, which carries the drift described in §3.1; treat slopes between 0.2 and 0.9 as coarse.
- **Not checked:** GB-144 evening quote files (outside the allowed directory), and whether `rfq_analysis.json`'s `credit_vs_naive` for multi-leg tickets used asks from the variant second (it appears to).

## 10. Files

| Path | Content |
|---|---|
| `research/claude_architect/reports/CLA-076_scripts/rfq_flat.jsonl` | 40 RFQs, time-ordered: legs with side-adjusted bid, ask, size; per-maker prices; raw quotes |
| `…/var_maker.jsonl` | 34 variants × 8 makers: own previous and next base, three base controls |
| `…/haircut_seed_obs.jsonl` | 31 single-leg observations in `rfq_haircut_obs.v1` layout for the reference maker |
| `…/FBQ_proposed_rfq_haircut_mapper.txt` | Freebuff prompt, ready for `validate_queue_brief.py` |
| `…/collector_spec_template.json` | Block layout for an authorised collector session |
| `…/README.md` | The `jq` programs behind each table |
