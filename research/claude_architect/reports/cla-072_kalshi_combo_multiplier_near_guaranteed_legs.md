# CLA-072 — Reverse-Engineering Kalshi Combo Multipliers & Near-Guaranteed Leg Optimization

**Author:** Claude (Chief Quant & Pre-Live Auditor) · **Written:** Sat Dec 26 2026, 5:23–5:43 PM PT · **Status:** research/spec only.
No database opened, no API call, no RFQ created or accepted, no order, no production file edited, no git state change. This file is the only file written.

---

## 0. Executive summary

1. **On short tickets the best quote is the product of the leg asks.** Maker `3bfc7aa4` (best on 29 of 40 RFQs) quoted exactly `ceil(Π leg asks, to $0.001) + $0.001` on 17 of 26 independent-leg tickets and within one tick on 18. That is why independent 78–99¢ legs were paid at 99–101% of 1/ask: there is no correlation model and no per-leg charge for legs from different games.
2. **A second leg from a game already on the ticket carried a surcharge of +0.8¢ to +5.5¢ (median +5.8% of price).** The added leg kept a median 94.4% of its multiplier, and 3 of 8 such additions lowered the payout. All of these were on DET@CHI, which had tipped at 5:00 PM PT, so same-game and in-game effects are not separated.
3. **Three of the four base legs were in-game during the experiment** (DET@CHI, PHX@DAL, WAS@MIN all started 5:00 PM PT; RFQs ran 5:06–5:19). This explains the base drift and every large deviation from the formula. The earlier write-up did not flag it.
4. **On long tickets the haircut is driven by the posted multiple, not by leg type.** In 232 real fills, fill price ÷ product of asks was 1.00 below 25x, 1.29 at 25–100x, 1.40 at 100–300x, 1.52 at 300–1,000x, 2.09 at 1,000–3,000x and 7.0 above 3,000x. Fill prices stop falling near $0.0007–$0.0010.
5. **Makers differ by regime.** `3bfc7aa4` wins short tickets and was never the accepted maker on 28 long fills with a recorded maker; `91e827a3` won 17 of those 28, `c1789477` 6, `1768041e` 3.
6. **Ticks decide whether a near-guaranteed leg pays anything on 500x–1000x tickets.** At $0.0018 one tick is 5.9% of the payout and at $0.0009 it is 12.5%, so a single 97–99¢ leg usually moves nothing and only adds miss risk.
7. **Protected Picks in this program means `*PROT` legs inside the standard collection.** The `KXMVECROSSCATEGORY-1MISS` collection is a different product, was not used in any of the 40 RFQs or 1,969 receipt rows, and listed a 3–8 leg cap on Dec 9. Its effect on the multiplier is unmeasured; §6 gives the theoretical formula and a test design.
8. **Blaine's J433D7LNP slip cannot confirm the NHL-leg lift**: the receipt holds no leg asks and no paired quote. Its fill ($0.0079, 118.4x all-in, $8.9456 to win $1,058.82) is consistent with the long-ticket curve but proves nothing about the four NHL legs.
9. **Recommended use of boosters:** swap them in for the weakest core legs at the same quote, instead of adding them on top. Add only legs from games not already on the ticket, in bundles large enough to cross a tick, and confirm with a bracketed re-quote.

---

## 1. Evidence and method

| Source | Used for | Size |
|---|---|---|
| `research/discovery/gb145_rfq_experiments/rfq_round1_results.json`, `rfq_round2_results.json` | Every quote, maker id, leg book for the 40 RFQs | 21 + 19 RFQs, 206 quotes, 15 makers |
| `research/discovery/gb145_rfq_experiments/rfq_experiment.py` (71 lines) | What the experiment actually did | code read |
| `research/discovery/gb145_rfq_experiments/rfq_analysis.json`, `examples.txt` | Prior per-variant credit numbers, 5:00 PM board examples | 34 variants |
| `research/discovery/all_sport_booster_universe.md` (150 lines at 5:36 PM PT) | Booster universe and the prior reading of the RFQs | doc |
| `data/real_kalshi_combos.jsonl` (JSONL file, read with `grep` and `jq`) | Real fills: price, leg asks, games, chosen maker; J433D7LNP row | 1,969 rows; 232 fills usable |
| `research/market_scout/combo_multiplier_mechanics_2026-12-26.md` (KMS-14) | Fees, tick grid, nested-pair retention, leg bust rates | cited, not recomputed |
| `research/market_scout/LARGE_PARLAY_PRICING.md` | Payout saturation, Nov 29 ladders | cited |
| `research/claude_architect/reports/cla-038_…md`, `cla-043_…md` | `*PROT` rule and screen premium; NHL total base rates | cited |
| `scripts/place_combo.py` (2,464 lines), `research/live_snipe/tail_total_boosters.py` (1,281 lines) | Production collection, `*PROT` definition, booster thresholds | code read |

**Method.** `python3` is not available in this runner, so every number computed here comes from single-line `jq` programs over the files above (Appendix A). Regressions are ordinary least squares with a leave-one-date-out jackknife (18 dates).

**Labels used below.** **[V]** verified in this session from the files. **[K]** taken from an existing repo study without recomputation. **[H]** hypothesis. **[U]** could not be verified.

---

## 2. Two different things are both being called "Protected Picks"

| | `*PROT` leg series | `KXMVECROSSCATEGORY-1MISS-R` collection |
|---|---|---|
| What it is | A separate player-prop market per player and line (`KXNBAPTSPROT`, `KXNFLRECPROT`, …) | A separate combo collection in which the ticket still pays if one leg misses |
| What it protects | One event only: the player enters in the first half and never returns after halftime without having cleared the line (CLA-038 §2, verbatim rule) | Any single leg miss |
| Leg cap | None beyond the collection's | 3–8 legs as observed Dec 9 (`research/market_scout/sweep21_tennis_depth_2026-12-09.md:108`) [K, re-verify] |
| Used in production | Yes. `is_protected_pick_leg` tests for a `*PROT` series (`scripts/place_combo.py:1090-1096`); YES legs default to it (`:1105`) | No. The only collection the placer targets is `KXMVECROSSCATEGORY-R` (`scripts/place_combo.py:126`) |
| In the 40 RFQs | Base legs and 6 additions were `*PROT` | Not used. The script posts to `KXMVECROSSCATEGORY-R` (`rfq_experiment.py:22`) |
| In receipts | Many tickets | 0 of 1,969 rows mention `1MISS`, `2MISS` or `SHARD1` [V] |

`all_sport_booster_universe.md:9` describes the 1MISS collection as "i.e. Protected Picks". That conflicts with the production code and with CLA-038. **This report treats the standing rule "Protected Picks on for every Kalshi parlay" as the `*PROT` leg rule**, which is what the placer enforces. The brief's question about 1MISS is answered from theory in §6 because no quote or fill exists.

---

## 3. What the 40 RFQs show

### 3.1 Mechanics of the experiment [V]

- Each ticket was built in the standard collection and requested with a **$5 target cost** (`rfq_experiment.py:22,27`). The script waited 9 s, read quotes, waited 3 s, read again, then deleted the RFQ (`:33-42`). All 40 deletes returned 204.
- **The $5 is all-in.** Quote sizes satisfy `contracts = 5 / (P × (1 + 0.07 × (1 − P)))`, rounded down to 0.01. Examples: P 0.765 → 6.42 contracts, P 0.651 → 7.49, P 0.542 → 8.93. This matches the taker-fee formula in KMS-14.
- **Every maker quoted once, at once.** For each RFQ all quotes carry timestamps within about one second of each other (usually within 60 ms), about 3.7–3.9 s after the script's start stamp. No maker revised a quote inside the 12 s window. Waiting longer would not have helped, which agrees with KMS-14 (2 of 27 re-asks improved).
- The buyer's price is `1 − no_bid` (`rfq_experiment.py:51-52`). At these prices the grid is $0.001, which is the exchange grid for prices at or above $0.01 (KMS-14 Q2), not a maker choice.
- Two makers (`e71b6228`, `c1789477`) also posted a bid for the combo, 5–13¢ below their own offer. That is the only evidence of exit liquidity in the sample.

### 3.2 Confounder: most of the ticket was in-game [V]

Start times recorded on Dec 26 receipt legs:

| Game | Start (PT) | State during RFQs (5:06–5:19 PM) | Role in experiment |
|---|---|---|---|
| DET@CHI | 5:00 PM | in-game, first quarter | Base leg (Powell) and **all 12 same-game additions** |
| PHX@DAL | 5:00 PM | in-game | Base leg (Flagg) |
| WAS@MIN | 5:00 PM | in-game | Base leg (Hockenson) |
| MEM@LAC | 7:30 PM | pregame | Base leg (Coward): ask stayed 95¢ on all 40 RFQs |
| NOP@BKN | 3:00 PM | late in the game | NO Over 241.5 (98¢ then 94¢), NO NOP by 11.5+ (100¢) |
| TOR@ORL | 4:00 PM | in-game | NO Over 235.5 |
| TB@FLA | 3:00 PM | late | NO Over 9.5 at 99–100¢ |
| NYI@BOS | 4:00 PM | in-game | NO Over 9.5 at 85¢ |
| UTA@LA, VGK@SJ | 7:00 PM | pregame | YES Over 2.5, NO Over 9.5 |
| PIT@CAR, CBJ@WSH | not found in receipts [U] | CBJ@WSH NO Over 9.5 fell from 92¢ to 78¢ in nine minutes, which suggests it was in-game | NO Over 9.5 |

Consequences:

- The base's product of asks moved between 0.7610 and 0.7884 during the session. Powell's ask went from 94¢ to 99¢, Hockenson's from 95¢ to 87¢.
- Comparing a variant with a time-interpolated base (the method in `rfq_analysis.json`) mixes leg drift into the "credit". Comparing each quote with the product of that ticket's own leg asks removes most of it and is used below.
- Only four added-leg types were confirmed pregame and from a game not on the ticket: the two EPL legs (Dec 27 matches), UTA@LA and VGK@SJ. They are the cleanest evidence in the set. The start time of the NCAAF game (MINN@UCF) was not found. [U]

### 3.3 The best maker's rule [V]

For maker `3bfc7aa4`, on tickets whose legs all come from different games:

```
P_quote = ceil( Π side_ask_i , $0.001 ) + $0.001
```

| Ticket class | RFQs | Quoted by 3bfc7aa4 | Exact match | Within 1 tick | Misses (ticks) |
|---|---|---|---|---|---|
| Base (4 legs) | 6 | 6 | 3 | 3 | −16, −41, −41 |
| Base + legs from other games (5–7 legs) | 22 | 20 | 14 | 15 | +1, +7, −6, −15, −16, +46 |
| Base + one leg from DET@CHI | 12 | 8 | 0 | 0 | +8 to +55 (surcharge, §3.4) |

- The 17 exact matches include every confirmed-pregame independent addition: EPL Coventry (both rounds), EPL Crystal Palace, UTA@LA YES Over 2.5 and VGK@SJ NO Over 9.5. They also include the round-2 NCAAF leg, the 7-leg ticket with three NHL legs in round 2 (product 0.547446 → quote 0.549) and the 6-leg NHL + EPL ticket.
- The markup is the same on 4, 5, 6 and 7 legs. **There is no per-leg minimum charge.** The whole margin is one rounding step plus one tick per ticket, about 0.2% of price at these levels.
- Eight quotes missed by more than one tick. Seven of them coincide with a leg whose book was wide or thin at the snapshot (Hockenson 96¢ ask against a 33¢ bid; Flagg 93¢ ask with 1 contract offered; an NCAAF ask with 3 contracts). The eighth was the late-game NOP@BKN total. When a displayed ask was stale the quote was **below** the product of asks (base at −41 ticks, twice), so the maker prices from its own current leg values, which equal the screen ask when the book is tight. [H for the mechanism; V for the numbers]
- **Side and sport made no difference for this maker.** NO legs (NHL, EPL, NCAAF, NBA totals) and the one YES leg (NHL Over 2.5 at 98¢) were all taken at their side ask. Cross-sport legs and other-game NBA legs were priced the same way.
- **`*PROT` legs were taken at the `*PROT` ask.** The four-leg all-`*PROT` base matched the formula exactly three times.

So the earlier observation "independent legs are paid 99–101% of 1/ask" is a direct consequence of the rule: the maker multiplies in the new leg's ask and nothing else.

### 3.4 Same-game additions [V]

All 12 same-game additions were on DET@CHI (in-game). Using the formula value of the four-leg base at the same instant as the baseline:

| Added DET@CHI leg | Ask | Round | Quote vs formula | Payout change | Share of 1/ask kept |
|---|---|---|---|---|---|
| Ausar Thompson 4+ reb `*PROT` YES | 93¢ | 1 | +44 ticks | 1.011x | 94.0% |
| Ausar Thompson 4+ reb `*PROT` YES | 91¢ | 2 | +44 | 1.032x | 93.9% |
| NO Chicago by 24.5+ | 98¢ | 1 | +8 | 1.011x | 99.0% |
| NO Chicago by 24.5+ | 98¢ | 2 | +31 | **0.980x** | 96.0% |
| NO Over 254.5 | 96¢ | 1 | +55 | **0.967x** | 92.9% |
| NO Over 254.5 | 96¢ | 2 | +24 | 1.010x | 97.0% |
| Tre Jones NO 20+ pts | 96¢ | 2 | +47 | **0.978x** | 93.9% |
| Jenkins 1+ 3PM `*PROT` YES | 85¢ | 2 | +35 | 1.115x | 94.8% |
| Claxton 2+ reb `*PROT` YES (99¢) ×2, Tre Jones NO (round 1), Jenkins (round 1) | | | no quote from 3bfc7aa4 | | |

- Median surcharge 39.5 ticks, about **+5.8% of price** (range +1.1% to +7.7%). Median share of the leg's multiplier kept: **94.4%**.
- A same-game leg therefore raised the payout only when its ask was below roughly 94¢. Three of eight lowered it.
- The surcharge does not follow the sign of the correlation. Powell 10+ points YES with NO Over 254.5 is a negatively related pair, which should make the parlay cheaper than the product, and it was charged +2.4¢ and +5.5¢. This looks like a flat same-game (or in-game) loading, not a correlation model. [H]
- `*PROT` YES additions kept 93.9–94.8% (n=3); unprotected NO additions kept 92.9–99.0% (n=5). No difference can be claimed at this sample size.
- Whether the loading applies pregame, and how it grows with a third or tenth leg from one game, was not tested. §4.2 suggests it is far smaller per leg on long pregame tickets.

### 3.5 When the best maker walks away [V]

`3bfc7aa4` did not quote 6 of 40 tickets:

| Ticket | Likely trigger |
|---|---|
| + NOP NO by 11.5+ (ask 100¢, no bid size) | A leg priced at $1.00 |
| + 3 NHL legs, round 1 (TB@FLA ask 100¢) | A leg priced at $1.00 |
| + Claxton 2+ reb `*PROT` YES, both rounds (99¢, 5 contracts offered) | Same-game leg with a thin `*PROT` book |
| + Tre Jones NO (round 1), + Jenkins 3PM (round 1) | Same-game legs at 5:11 PM, quoted normally three minutes later |

Result: best price 0.794 instead of about 0.749 for the 100¢ leg (payout 5.7% lower than the base alone), and 0.959 for the Tre Jones ticket (a 1.04x payout). **A 100¢ leg adds no payout by definition and removed the best maker both times it was tried.**

### 3.6 The other makers [V]

`r` = maker's price ÷ product of leg asks (lower is better for the buyer).

| Maker | Quoted (of 40) | Best | Median r | Behaviour |
|---|---|---|---|---|
| `3bfc7aa4` | 34 | 29 | 1.002 (same-game 1.061) | Product of asks plus one tick; abstains as in §3.5 |
| `91e827a3` | 5 | 5 | 0.978 (0.945–0.990) | Selective. Beat the product of asks every time it quoted; appeared on tickets with an 85¢ or 78¢ NHL leg, both three-NHL stacks and one Claxton ticket |
| `6105863f` | 38 | 4 | 1.066 (0.997–1.536) | Own base value. Quoted **exactly 0.797 on the base and on all six single-NHL-leg tickets in round 1**: zero credit for a leg it does not price. Erratic in round 2 |
| `0cb887a8` | 3 | 1 | 1.054 | Occasional; best on one same-game ticket |
| `e71b6228` | 8 | 0 | 1.029 | About 3% over the product; two-sided |
| `<redacted>` | 7 | 0 | 1.050 | Early round 1 only |
| `c1789477` | 15 | 0 | 1.078 | Two-sided, 4–14% over |
| `8bab7f66` | 3 | 0 | 1.033 | Occasional |
| `1768041e` | 40 | 1 | 1.247 | Always present, 15–53% over; best only when everyone else left |
| `1a8d2a90` | 39 | 0 | 1.350 | Placeholder at 0.999 |
| `20e81f32`, `c71ab349`, `501d2fb3`, `2c6d4b7b`, `ab9dea67` | 1–6 | 0 | 1.16–1.35 | Wide, occasional |

The zero-credit behaviour is rational for a seller: ignoring an added leg can only help the maker. It means **a leg is paid for only if at least one competitive maker prices it.** The second-best maker's price was a median 4.0% above the best (range 1.1% to 36.6%, 40 RFQs), smaller than the 12% median gap KMS-14 found on bigger tickets.

---

## 4. Long tickets: what the receipts say

### 4.1 Haircut by posted multiple [V]

Sample: 232 placed, non-paper fills in `data/real_kalshi_combos.jsonl` with a complete set of leg asks and a fill price (18 slate dates, Nov 29–Dec 26). `ratio` = fill price ÷ product of side asks, before fees. Posted multiple = 1 ÷ product of asks.

| Posted multiple | Fills | Median ratio | Quote ÷ posted (pre-fee) | Median legs | Median distinct games |
|---|---|---|---|---|---|
| under 5x | 7 | 0.993 | 1.007 | 6 | 3 |
| 5–25x | 17 | 1.001 | 0.999 | 24 | 8 |
| 25–100x | 46 | 1.288 | 0.776 | 35 | 11.5 |
| 100–300x | 49 | 1.398 | 0.715 | 32 | 12 |
| 300–1,000x | 52 | 1.521 | 0.657 | 46.5 | 12.5 |
| 1,000–3,000x | 41 | 2.090 | 0.478 | 39 | 10 |
| 3,000x and up | 20 | 7.043 | 0.142 | 47 | 11.5 |

- Below 25x the product-of-asks rule of §3.3 holds on real fills with 6–24 legs and many same-game legs. Above 25x a margin appears and grows with the posted multiple. KMS-14 found the same shape on 327 fills and 324 quoted leg sets.
- Log-linear fit, all fills: `ln(ratio) = −0.824 + 0.256 × ln(posted)` (jackknife SE 0.25 and 0.053; R² 0.48). Fills at 25x and above (n=208): `ln(ratio) = −1.331 + 0.334 × ln(posted)` (SE 0.37 and 0.068). The second form gives `quote ≈ 3.78 × posted^0.67`. It overstates the haircut at 300–1,000x and understates it above 3,000x, because the true curve bends (§4.3). Use the bucket table for planning.
- These are accepted quotes, so they are somewhat better than the typical quote.

### 4.2 Same-game overlap and leg count on long tickets [V]

Adding leg count `n` and distinct games `ng` to the 25x-and-up fit:

| Term | Coefficient | Jackknife SE | Reading |
|---|---|---|---|
| ln(posted) | +0.304 | 0.056 | Dominant |
| legs | +0.005 | 0.005 | +0.5% price per extra leg at fixed posted multiple; not distinguishable from zero |
| distinct games | −0.016 | 0.010 | −1.6% price per extra game; direction matches a same-game loading, about 1.6 SE |

R² rises from 0.48 to 0.53. Splitting fills into thirds by same-game excess (legs minus games) inside a posted band shows no monotonic pattern (300–3,000x: 1.70, 1.97, 1.91; 25–300x: 1.33, 1.46, 1.28).

Reading: on long pregame tickets a same-game loading may exist but it is at most 1–2% per extra game-concentration step, far below the 5.8% measured for one in-game same-game leg in §3.4. KMS-14's nested pairs point the same way for 92–99¢ additions (same-game retention 0.991, n=3). **Spreading legs across more games is directionally right and cheap to do, but the posted multiple is what sets the haircut.**

### 4.3 Saturation [V + K]

- 14 of the 232 fills were priced at $0.0010 or lower, from tickets with a median posted multiple of 2,560x. The lowest is $0.0004 (2,500x); the other 13 are at $0.0007–$0.0010.
- Recent examples: `D26EVE_PROT_1000X` posted 6,325x, filled $0.0009; `D26_PROT_1000X` posted 6,589x, filled $0.0008; `D25W3L_250` posted 4,262x, filled $0.0010.
- `LARGE_PARLAY_PRICING.md` reported the same ceiling in November: the highest quote in 188 rounds was 1,667x, and a ticket posted at 376,702x quoted 1,667x. [K]

Near the ceiling the marginal credit for any added leg is close to zero. Extra posted multiple is bought with real miss probability and returns nothing.

### 4.4 Who fills long tickets [V]

28 fills from Dec 16–26 record the accepted quote's maker (33–126 legs, posted 43x–6,589x):

| Maker | Accepted on | Typical ticket |
|---|---|---|
| `91e827a3` | 17 | 35–126 legs, 46x–6,589x posted |
| `c1789477` | 6 | 41–113 legs, mostly all-`*PROT` tickets on Dec 25–26 |
| `1768041e` | 3 | Dec 26 tickets at 1,094x–6,325x posted |
| `<redacted>` | 1 | 66 legs, 993x |
| `6105863f` | 1 | 35 legs, 44x |
| `3bfc7aa4` | 0 | — |

The receipts hold the accepted quote only, not the full list, so it is unknown whether `3bfc7aa4` quoted these tickets and lost or did not quote. Either way, the maker that sets the price on a 5-leg ticket is not the one that sets it on a 50-leg ticket.

### 4.5 `*PROT` versus unprotected on real fills [V]

Eleven `*PROT`-tagged tickets on Dec 25–26 filled close to the general curve at the same posted multiple. Six were at or below their bucket's median ratio (1.06 at 162x with 64 legs, 1.19 at 424x with 99 legs, 1.24 at 43x, 1.66 at 1,279x, 5.27 at 6,589x, 5.69 at 6,325x) and five were above it (1.37 at 44x, 1.77 at 161x, 2.08 at 326x, 2.31 at 1,356x, 3.30 at 1,941x). A regression term for the share of `*PROT` legs is +0.02 (no standard error computed). **There is no sign of a separate maker haircut for `*PROT` legs; the cost of protection sits inside the `*PROT` leg ask** (§6.1).

### 4.6 Blaine's J433D7LNP slip [V for the receipt, U for the lift]

- Row 1,969: bought at 4:53:26 PM PT, 1,058.82 contracts at $0.0079, cost $8.364678 + fee $0.580922 = **$8.9456 all-in to win $1,058.82**. That is 126.6x before fees and **118.4x all-in**. The fee is 6.94% of cost, matching `0.07 × (1 − P)`.
- 46 legs: 29 NO, 17 YES. Every YES player prop is a `*PROT` market, so the slip complies with the `*PROT` rule. It has four NHL NO Over 9.5 legs (CBJ@WSH, UTA@LA, VAN@CGY, VGK@SJ), each the only leg from its game, and 42 legs concentrated in four games (DET@CHI 10, MEM@LAC 8, PHX@DAL 11, WAS@MIN 13).
- **The receipt has no leg asks and no model fields**, and no quote for the same ticket without the NHL legs exists. Asks for 16 of the 17 YES legs can be borrowed from bot tickets placed 3 minutes to 5 hours earlier (product 0.134, about 7.5x); the 29 NO asks cannot be recovered from the receipts. The posted multiple is therefore unknown.
- What can be said: at $0.0079 one tick is 1.3% of the payout, so tick rounding was not hiding the NHL legs. At 5:00–5:03 PM three of the four were offered at 92¢ (VAN@CGY was not in the board extract; 92¢ is assumed for it). If all four were credited in full, the slip without them would have priced near $0.0110 (about 91x before fees); at the average long-ticket elasticity of 0.67 it would have priced near $0.0099 (about 101x). The true figure lies somewhere in that range and **was not measured**.
- CBJ@WSH was probably already in-game at 4:53 PM (its price collapsed to 78¢ by 5:16 PM) [U]. The slip's design matches the pattern that priced cleanly in §3.3: tail totals from games with no other leg.

---

## 5. The implied multiplier formula

Let `a_i` be the side ask of leg `i` at the moment of the RFQ, `A = Π a_i` and `posted = 1/A`.

```
P_quote = tick_up(  A  ×  S  ×  H(posted)  )  + maker's tick habit
payout multiple before fee   = 1 / P_quote
payout multiple all-in       = 1 / ( P_quote × (1 + 0.07 × (1 − P_quote)) )
contracts for a stake of $X  = X / ( P_quote × (1 + 0.07 × (1 − P_quote)) )
```

| Factor | Value | Basis |
|---|---|---|
| `A` | Product of side asks. `*PROT` legs enter at the `*PROT` ask, NO legs at the NO ask | [V] 17 exact matches |
| `S`, same-game loading | 1.00 for legs from different games, any sport. About 1.058 (range 1.011–1.077) for one extra leg in an in-game game on a short ticket. About 1.00–1.02 per extra concentration step on long pregame tickets | [V] short; weak on long |
| `H`, payout-size margin | 1.00 below 25x posted; 1.29 at 25–100x; 1.40 at 100–300x; 1.52 at 300–1,000x; 2.09 at 1,000–3,000x; about 7 above 3,000x | [V] 232 fills |
| Floor | `P_quote` rarely below $0.0007; lowest fill $0.0004 | [V], [K] |
| `tick_up` | Round up to $0.001 at or above $0.01, to $0.0001 below | [K] grid; [V] rounding direction for `3bfc7aa4` |
| Tick habit | +1 tick for `3bfc7aa4` on short tickets; unknown for long-ticket makers | [V] / [U] |
| Leg count | No separate effect: same markup on 4 to 7 legs; +0.5% ± 0.5% per leg on long tickets | [V] |
| Per-leg minimum | None found. A 99¢ independent leg lowered the price by its full 1% | [V] |
| Side, sport | No effect for the best maker. One maker gave NHL totals zero credit | [V] |
| Maker | Changes with ticket size (§3.6, §4.4) | [V] |
| Abstention | Best short-ticket maker drops out on a 100¢ leg and on thin same-game `*PROT` legs | [V], n=6 |

**Posted multiple needed for a target all-in payout** (from the bucket medians, pre-fee price shown):

| Target all-in | Needed price | Pre-fee multiple | Posted multiple to build | $5 stake pays |
|---|---|---|---|---|
| 250x | $0.0037 | 270x | about 380–410x | $1,263 |
| 500x | $0.0018 | 556x | about 850–1,160x | $2,596 |
| 1,000x | $0.0009 | 1,111x | about 2,300–7,800x; recent fills needed 4,300–6,600x | $5,192 |

The marginal view matters more than the average one. On a short ticket an added independent leg returns its full `1/a`. On a long ticket the average return is `(1/a)^0.67` (a 92¢ leg returns 1.057x instead of 1.087x), and in KMS-14's same-session nested pairs 92–99¢ additions kept about 100% while additions under 85¢ kept about 81–87%. Near the price floor the return is zero.

---

## 6. Protected Picks and the multiplier

### 6.1 `*PROT` legs in the standard collection

- The quote takes the `*PROT` ask at face (§3.3). So relative to the same ticket with standard legs, `M_prot / M_std ≈ Π a_std,i / a_prot,i`, the "pass-through" case of CLA-038 §6.5. [V that the quote tracks `*PROT` asks; **U for the ratio itself**, because no standard twin was quoted at the same instant.]
- With the Dec 2 screen premiums in CLA-038 (+3.19¢ NBA, +1.67¢ NFL) [K], each NBA `*PROT` YES leg at 90¢ costs about 3.4% of the multiplier. Seventeen such legs cost about 44%; thirty cost about 65%.
- That is an upper bound. When a `*PROT` book was wide the maker priced the leg well below the displayed ask (§3.3), and all-`*PROT` long tickets filled no worse than other tickets against their own posted multiple (§4.5).
- The rule stays: `*PROT` on every YES player prop. What this adds to CLA-038's trap screen: **prefer `*PROT` legs whose book is tight (spread 4¢ or less, real size on the ask)**. If a leg's `*PROT` premium or spread is large, replace the leg with another player. Never switch protection off.

### 6.2 The 1MISS collection (theory only)

With independent legs of true probability `p_i` and `q_i = 1 − p_i`:

```
P(all hit)            = Π p_i
P(at most one miss)   = Π p_i × ( 1 + Σ q_i / p_i )
fair multiplier ratio = M_1MISS / M_standard = 1 / ( 1 + Σ q_i / p_i )
lift from adding leg k to a 1MISS ticket = 1 / ( p_k + q_k / (1 + S) ),   S = Σ q_i / p_i over existing legs
```

- Eight legs at 90% each: standard 0.430 (2.32x), 1MISS 0.813 (1.23x). The protected ticket pays 53% of the unprotected one.
- A near-guaranteed leg adds much less to a 1MISS ticket: at `S = 0.5` a 95¢ leg lifts the payout by 1.7% instead of 5.3%.
- With an 8-leg cap, a 250x 1MISS ticket needs legs near 36% each. That contradicts the priority on true leg hit probability. **1MISS cannot carry a 250x/500x/1000x ticket of safe legs; it is a low-multiple product.**
- Nothing here is measured. The leg cap is a Dec 9 observation. Experiment E2 in §11 would settle both.

---

## 7. Tick rounding on long parlays

Below $0.01 the grid is $0.0001; at or above it is $0.001 [K]. All-in multiples use the 7% fee.

| Price | Pre-fee | All-in | Gain from one tick better | 99¢ legs to move a tick | 98¢ | 97¢ | 95¢ | 94¢ | 92¢ | 90¢ |
|---|---|---|---|---|---|---|---|---|---|---|
| $0.0100 | 100x | 93.5x | +1.0% | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| $0.0050 | 200x | 187.0x | +2.0% | 3 | 1 | 1 | 1 | 1 | 1 | 1 |
| $0.0040 | 250x | 233.7x | +2.6% | 3 | 2 | 1 | 1 | 1 | 1 | 1 |
| $0.0037 | 270x | 252.7x | +2.8% | 3 | 2 | 1 | 1 | 1 | 1 | 1 |
| $0.0020 | 500x | 467.4x | +5.3% | 6 | 3 | 2 | 1 | 1 | 1 | 1 |
| $0.0018 | 556x | 519.3x | +5.9% | 6 | 3 | 2 | 2 | 1 | 1 | 1 |
| $0.0010 | 1,000x | 934.6x | +11.1% | 11 | 6 | 4 | 3 | 2 | 2 | 1 |
| $0.0009 | 1,111x | 1,038.5x | +12.5% | 12 | 6 | 4 | 3 | 2 | 2 | 2 |
| $0.0008 | 1,250x | 1,168.3x | +14.3% | 14 | 7 | 5 | 3 | 3 | 2 | 2 |
| $0.0006 | 1,667x | 1,557.7x | +20.0% | 19 | 10 | 6 | 4 | 3 | 3 | 2 |

Leg counts assume full credit. At the long-ticket average elasticity of 0.67, multiply them by about 1.5.

- **Expected rounding loss.** A maker who rounds its price up loses the buyer half a tick on average: about 1.4% of payout at 250x, 2.9% at 500x and 6% at 1,000x, and a full tick at worst. If the +1 tick habit of §3.3 also applies at these prices [U], add another 2.8%, 5.9% and 12.5%. Ticks explain a real slice of the long-ticket haircut but not the 50–85% seen above 1,000x.
- **The $0.01 boundary.** From $0.011 to $0.010 is one coarse tick worth 10%. Tickets quoted between 91x and 100x sit on that step; just below $0.01 the steps shrink to 1%.
- **Practical effect.** On a 250x ticket a single 97¢ leg can move the price. On a 500x ticket it takes a 94¢ leg or a bundle. On a 1,000x ticket a lone 97–99¢ leg changes nothing and only adds its miss probability.
- **Dollar view for a $5 stake.** One tick better is worth about +$35 at 250x ($1,263 to $1,298), +$153 at 500x ($2,596 to $2,749) and +$649 at 1,000x ($5,192 to $5,842).

---

## 8. Ranking leg types by payout lift per unit of true miss probability

**Metric.** `E = realized log payout lift ÷ true log miss cost = [ ln(1/a) − loading − tick loss ] ÷ ln(1/p_true)`.

- `E = 1`: the leg costs as much hit probability as it adds payout.
- `E > 1`: the leg is cheap for its safety. A ticket built from the highest-`E` legs reaches a given multiple with the highest hit probability, which is the stated priority.
- Break-even test for any booster bundle: `Π p_true ≥ P_after / P_before`, using the re-quoted prices.

**Payout side (this report).** Legs from a game not on the ticket: full credit on short tickets. One extra same-game leg in an in-game game: the leg keeps about 94% of its multiplier. Any leg at 100¢: zero lift and the best maker leaves.

**Probability side.** Bust rates are KMS-14 Q4 figures for 92–99¢ legs [K], not recomputed. NCAAB rows are omitted under the standing exclusion.

| Rank | Leg type | Payout credit | Hit-rate evidence | E (approx.) | Verdict |
|---|---|---|---|---|---|
| 1 | Tail total or spread NO from a game with no other leg, 90–93¢ (NHL NO Over 9.5; NCAAF, NFL, soccer, other-game NBA extremes) | 99–101% [V] | NHL Under 9.5 base rate 91.9% from a 482-game table CLA-043 itself flags for checking, and 92.9% on one no-vig book ladder [K]. Other sports: no rate in the sources read [U] | 1.0–1.1 at a 92¢ ask; 0.7–0.85 at 94¢ unless the game-level vetoes raise `p` | Best measured payout credit. Buy at 92¢ or lower, or where a vetted model puts `p` above the ask |
| 2 | NBA rebounds YES (use `*PROT`) | at `*PROT` ask | bust 6.9% at mean ask 94.0% (n=289); placed legs 5.2% (n=232) | 0.90 tracker, 1.17 placed | Best core YES floor type |
| 3 | NBA threes NO | full if other game | bust 6.6% at 94.8% (n=686) | 0.82 | Good NO ceiling |
| 4 | NBA assists NO | same | 6.4% at 95.3% (n=549) | 0.76 | Acceptable |
| 5 | NBA points NO | same | 7.5% at 94.6% (n=571); placed 5.6% (n=180) | 0.74 tracker, 1.20 placed | Acceptable; sources disagree |
| 6 | NBA assists YES (`*PROT`) | at `*PROT` ask | 8.0% at 94.8% (n=225); placed `*PROT` 14.6% (n=41) | 0.67, placed 0.38 | Weak |
| 7 | NBA rebounds NO | full if other game | 8.3% at 95.0% (n=604); placed 5.1% (n=157) | 0.62 tracker, 1.22 placed | Unsettled |
| 8 | NHL points NO | full if other game | 10.6% at 93.9% (n=397); placed 5.2% (n=97) | 0.60 tracker, 1.32 placed | Unsettled; do not rely on it |
| 9 | NBA points YES (`*PROT`) | at `*PROT` ask | 13.8% at 93.3% (n=94); placed `*PROT` 24.1% (n=29) | 0.51, placed 0.29 | Avoid as a booster |
| 10 | NBA threes YES | at ask | 14.6% at 93.2% (n=96); one small placed `*PROT` group did well (3.2%, n=31) | 0.48 | Avoid until the conflict is resolved |
| — | Any 97–99¢ leg | full, but often below one tick | band bust 4.4% against about 2% implied (tracker); placed 4.0% | 0.44–0.59 | Poor: busts about twice as often as priced and often moves no tick |
| — | Second leg from a game already on a short or in-game ticket, ask 94¢ or higher | 93–99%, median 94.4% [V] | — | at or below 0 | Do not add for payout |
| — | Any leg at 100¢ | 0%; best maker left twice [V] | — | negative | Never add |
| — | NHL YES player props | — | 66.7% bust on n=12; no `*PROT` series exists | — | Excluded: the `*PROT` rule cannot be met |

Notes:

- By ask band in the broad tracker, 92–95¢ legs give more lift per bust (0.88) than 95–97¢ (0.64) or 97–99¢ (0.44) [K]. "Almost guaranteed" by price is not the same as cheap for its safety.
- The tracker and placed-leg samples disagree on several rows. Treat ranks 5–8 as one tier.
- Rank 1 rests on strong payout evidence and thin probability evidence. `tail_total_boosters.py` requires rung Over 9.5 or higher, consensus total 6.0 or lower and a side ask of at least 85¢ for NHL (`:35,36,44`), and one booster per game with no other leg (`:6`). No graded sample of those vetted legs was found. [U]

---

## 9. Maker-selection guidance

1. **Read every quote and take the lowest price.** Never take the first. Never assume the posted product. (KMS-14: best beat second-best by a median 12%; first in time was best 44% of the time.)
2. **Log `creator_id` for every quote on every RFQ**, not only the accepted one. Twenty-eight receipts have it; the rest do not. Without full lists the long-ticket maker landscape stays unknown.
3. **Short tickets (under about 25x posted, 4–7 legs):** expect `3bfc7aa4` at the product of asks plus a tick. If its quote is missing, the ticket contains something it refuses (a 100¢ leg, a thin same-game `*PROT` leg, or a leg whose game just started). Remove that leg and re-quote before accepting anyone else.
4. **Long tickets (30+ legs, 40x and up):** expect `91e827a3`, then `c1789477`, then `1768041e`. Their best prices follow the §4.1 curve. A long ticket whose best quote comes from `1768041e` alone is a sign the usual winners passed.
5. **A flat quote is a warning.** If a maker's price does not change when a leg is added (`6105863f` on NHL totals), that maker is giving the leg zero credit. If it is the best maker on the ticket, the leg is free risk; drop it.
6. **Ignore `1a8d2a90` at 0.999 and `20e81f32` at 0.94–0.98.** They are placeholders and should not count toward "number of quotes".
7. **Do not wait for improvement.** Makers answered once, within a second. One 12-second read is enough.

---

## 10. Re-quote protocol to detect a leg that lowers the best quote

Design only. Every step that creates an RFQ needs an RFQ-cleared owner and Blaine's approval; this report authorizes none.

**Inputs:** base ticket `B`, candidate bundle `L` (one or more legs), stake in dollars.

1. **Pre-checks, no RFQ.** Reject `L` without quoting if any leg has ask 100¢, ask size under 10 contracts, spread over 4¢, or a game that has started or starts within 10 minutes. Reject if a leg shares a game with `B` and its ask is 94¢ or higher. Compute `A_B`, `A_BL` and the tick count the bundle should move from §7; if under one tick, enlarge the bundle or skip it.
2. **Bracket.** Request `B`, then `B+L`, then `B` again, each at the same dollar target, within 60 seconds. Snapshot every leg's bid, ask and size immediately before each request. Delete each RFQ after one read at 10–12 seconds.
3. **Record per request:** every quote with `creator_id`, `no_bid`, size and timestamp; the leg snapshot; `A`; best price; best maker.
4. **Validity.** Discard the bracket if the two `B` quotes differ by more than one tick, if any base leg's ask moved, or if the best maker of `B` changed between the two `B` requests. (On Dec 26 the same base moved between 0.741 and 0.780 in 13 minutes because its legs were in-game; that is the noise this step removes.)
5. **Compute.**
   - `lift_best = P_B(best) / P_BL(best)`
   - `credit = lift_best ÷ (A_B / A_BL)`
   - `lift_same = P_B(m) / P_BL(m)` for each maker `m` present in both
   - `dropout = best maker of B is absent from B+L`
   - `E = ln(lift_best) ÷ −ln(Π p_true of L)`
6. **Decide.**

| Result | Action |
|---|---|
| `P_BL(best) ≥ P_B(best)` | **Leg lowers or fails to raise the payout. Reject.** |
| `dropout` and the new best is worse than `P_B × A_BL / A_B` by more than one tick | Reject; name the leg that drove the maker away |
| `credit < 0.97` for a bundle from games not on the ticket | Reject and log; this contradicts §3.3 and is worth a note |
| `E < 1` on calibrated `p_true` | Reject: the bundle costs more hit probability than it pays |
| All clear | Accept the bundle; `B+L` becomes the new base |

7. **Budget.** At most three brackets (nine RFQs) per ticket. Stop at the first rejected bundle type. Log every bracket, including rejected ones, to a quote log with the fields in step 3.

---

## 11. Rules for near-guaranteed legs on 250x / 500x / 1000x protected tickets

Standing rules first: `*PROT` on every YES player prop; no NCAAB; if a safer ceiling rung is capped, switch players instead of tightening the rung; true leg hit probability ranks above quote EV; stakes in dollars.

**Rules for every tier**

1. **Boosters replace, they do not pile on.** Build the core to the posted multiple the tier needs (§5). Then remove the weakest core leg (lowest `E`, usually a sub-90¢ YES points or threes floor) and put in independent boosters with the same total `ln(1/a)`. Example: one 85¢ leg with true 83% swapped for two 92¢ legs with true 92.5% each keeps the posted multiple (1.176x against 1.181x) and raises the ticket's hit probability by 3.1% relative.
2. **One booster per game, and that game has no other leg.** This is the only configuration measured at full credit.
3. **Buy boosters at 90–94¢, not 97–99¢.** The higher band busts about twice as often as priced and rarely moves a tick on big tickets.
4. **Never add a 99–100¢ leg.** It pays nothing and can remove the best maker.
5. **Never add a leg from a game already on the ticket to raise the payout.** If one is wanted for probability reasons, its ask must be under 94¢ and the bracket must show a lower price.
6. **Pregame only, books tight.** Every measured anomaly on Dec 26 involved a live game or a thin book.
7. **A booster with `p_true` below its ask is not a booster.** Require a calibrated probability at or above the ask (`E ≥ 1`).
8. **Accept only what the bracket confirms.** If the price did not drop by at least one tick, take the bundle back out.
9. **NHL legs are NO-side team or total legs.** There is no NHL `*PROT` series, so NHL YES player props cannot satisfy the `*PROT` rule.
10. **Do not overshoot the tier.** Posted multiple beyond what the tier needs is paid for in real miss probability and returns less and less.

**Tier rules**

| | 250x | 500x | 1000x |
|---|---|---|---|
| All-in target price | $0.0037 or lower | $0.0018 or lower | $0.0009 or lower |
| Posted multiple to build | about 380–410x | about 850–1,160x | about 2,300–7,800x; plan on 4,300–6,600x |
| Quote keeps (pre-fee) | about 66–72% of posted | about 48–66% | about 14–48% |
| One tick is worth | 2.8% | 5.9% | 12.5% |
| Smallest bundle that moves a tick at full credit | one leg at 97¢ or lower | one leg at 94¢ or lower, or two at 97¢ | two legs at 94¢ or lower |
| Same, at long-ticket average credit | one leg at 95¢ or lower | one leg at 91¢ or lower, or two at 95¢ | three legs at 94¢, or two at 91¢ |
| Booster allowance | up to 4, added one at a time | up to 4, in tick-sized bundles | **swap only**: no net increase in posted multiple once the quote is at $0.0010 or lower |
| $5 stake pays | $1,263 | $2,596 | $5,192 |
| $5 stake, one tick better | $1,298 | $2,749 | $5,842 |

- **250x** is the tier where boosters work as hoped: ticks are small, the haircut is moderate, and each 92–94¢ independent leg is worth two to three ticks at full credit.
- **500x** works if boosters are bundled to tick size and checked. Budget for roughly two-thirds credit.
- **1000x** sits against the price floor. Use boosters there to raise hit probability at the same quote (rule 1), not to chase a larger number. If the quote is already $0.0008–$0.0010, adding posted multiple has returned almost nothing in every observed case.

**Dabble.** Nothing here changes Dabble: slips stay at exactly 16 legs. These rules are for Kalshi combos only.

---

## 12. Follow-up read-only RFQ experiments (design only)

All: quote-only, delete after one read, no acceptance, legs pregame with at least 60 minutes to start, books at 4¢ spread or tighter, every quote logged with `creator_id`, bracketed as in §10, preregistered before the first RFQ. Each needs an RFQ-cleared owner and Blaine's go-ahead.

| ID | Question | Design | Size | Decision it informs |
|---|---|---|---|---|
| E1 | What does `*PROT` cost inside a combo? | Twin tickets, same players and lines, all `*PROT` YES against all standard YES, 4 legs and 30 legs, same minute | 20 twins over 5 dates | Confirms or rejects pass-through of the `*PROT` ask (§6.1; CLA-038 §8.2) |
| E2 | How does 1MISS price? | Same 4, 6 and 8 legs in `-R`, `-1MISS-R` and `-2MISS-R`; also try 9 legs to confirm the cap | 15 triplets | Tests `M_1MISS / M_std = 1 / (1 + Σ q/p)`; settles the vocabulary in §2 |
| E3 | Is the same-game loading a live-game effect? | Repeat §3.4 additions at least 60 minutes pregame and again 10 minutes after tip; include pairs chosen to be positively and negatively related | 12 pairs × 2 states, 3 dates | Separates same-game from in-game; tests sign-blindness |
| E4 | How does the loading grow with legs per game? | Fixed product of asks; 8 legs arranged as 8×1, 4×2, 2×4 and 1×8 games | 10 sets | Shape of `S`; whether to cap legs per game |
| E5 | What is the marginal credit on long tickets? | On 250x, 500x and 1000x bases, add tick-sized bundles of independent 92–95¢ legs; then the same total lift as 97–98¢ legs | 10 bases per tier | Replaces the 0.67 average elasticity with a within-ticket number by tier |
| E6 | Where does the payout curve bend? | One pool of 45+ legs trimmed to 100x, 250x, 500x, 750x, 1,000x, 1,500x and 3,000x posted, same minute (T-A in `LARGE_PARLAY_PRICING.md`) | 3 sessions, 3 dates | `H(posted)` and the price floor |
| E7 | Does stake size change the price? | Same ticket at $1, $5, $25 and $100 target cost | 10 tickets | Whether the curve is a risk cap per maker |
| E8 | At what ask does the best maker leave? | One independent game ladder (for example NHL NO Over 9.5, 10.5, 11.5) added at 96, 97, 98, 99 and 100¢ | 10 ladders | Hard upper ask for boosters |
| E9 | Is the product-of-asks rule stable? | Four-leg and six-leg all-pregame tickets across NBA, NFL, NHL and soccer on five dates; record leg snapshot within one second of the RFQ | 50 tickets | Whether §3.3 holds off one evening; which makers quote 20+ legs |
| E10 | What happens at the $0.01 grid change? | Tickets posted at 85x–115x in 5x steps | 2 sessions | Whether to steer tickets just below $0.01 |

Logging fields beyond §10: collection ticker, target cost, `rfq_created_ts`, per-leg `status` and seconds to start, whether each leg shares a game with another leg, the `*PROT` flag and the standard twin's ask when one exists.

---

## 13. Limitations and items not verified

- **One evening, one base ticket, 40 RFQs.** One or two observations per added-leg type. Three of four base legs and all same-game legs were in-game.
- **The exact-match rule is one maker on tickets of 4–7 legs priced 0.54–0.79.** It is not shown for long tickets or other days.
- **Same-game loading** is measured only for the second leg from one in-game NBA game.
- **Start times** for PIT@CAR and CBJ@WSH were not found; "in-game" for those is inferred from price moves.
- **Fills are accepted quotes.** The §4 curve is better than the typical quote and mixes many builders, stakes and dates. Jackknife errors are by date over 18 dates and are still likely too narrow.
- **Maker identity on long tickets** covers 28 accepted quotes; full quote lists were not stored.
- **J433D7LNP**: no leg asks, no model data, no paired quote. The NHL-leg lift on that slip is not measured.
- **1MISS**: no quote, no fill; the leg cap is a Dec 9 note.
- **`*PROT` cost in a combo** is inferred from the quote tracking `*PROT` asks; no twin exists.
- **Leg bust rates** are KMS-14's, not recomputed here, and its two samples disagree on several types. The NHL total base rate comes from a distribution CLA-043 marked for checking and from a single book ladder.
- **No graded sample of vetted tail-total boosters** was found, so rank 1 in §8 has strong payout evidence and thin probability evidence.
- **Line numbers** refer to the files as they stood at about 5:36 PM PT Dec 26; other agents edit `place_combo.py` during sessions.
- **All arithmetic was done in `jq`.** No Python was run.

---

## 14. Standing-rule check

| Rule | Status in this report |
|---|---|
| Protected Picks (`*PROT`) on for every Kalshi parlay | Kept; §2 clarifies the meaning, §6.1 and §11 keep it on |
| `*PROT` mandatory on every YES player prop | Kept; NHL YES player props excluded because no `*PROT` exists |
| Dabble slips exactly 16 legs | Unchanged; stated in §11 |
| No NCAAB/CBB in Kalshi parlay recommendations | NCAAB rows left out of §8; no NCAAB leg recommended |
| Capped safer rung: switch players, do not tighten | Stated in §11 and §6.1 |
| True leg hit probability over quote EV | The ranking metric and the swap rule are built on it |
| Stakes in dollars | Used throughout |
| Research only | No RFQ, order, DB read, production edit or git change |

---

## Appendix A — reproduction notes

All commands are read-only `jq` one-liners; none writes a file.

- **RFQ table and maker ratios.** `jq -s 'add | .[] | …'` over the two round files. Side ask = `yes_ask` for YES legs, `no_ask` for NO legs. `r = per_maker_price / Π side asks`.
- **Formula test.** `pred = ceil(Π asks × 1000) / 1000 + 0.001`; deviation in ticks `= (quote − pred) × 1000`. Class `SAME` if the variant name contains `samegame` or `band_85`; `BASE` for the six base requests; otherwise `CROSS`.
- **Same-game credit.** Baseline = `pred` for the four base legs of the same RFQ record; `lift = baseline / quote`; `credit = lift × added ask`.
- **Fills table.** `grep posted_mult data/real_kalshi_combos.jsonl | jq -c …`: keep rows with a `legs` array of objects, `placed != false`, `paper != true`; side ask by precedence `side_ask`, `live_ask`, side-specific `no_ask`/`yes_ask`, `ask`; drop rows with any missing ask; game key = second dash-separated field of the leg ticker; price = `yes_price`, else `fill_yes_price`, else `cost / contracts`. 232 rows remain.
- **Regressions.** Normal equations solved by Gauss-Jordan inside `jq -s`; jackknife drops one slate date at a time.
- **Maker on long fills.** Rows whose `chosen_quote.creator_id` is non-empty (28).
- **Tick table.** `allin(p) = 1 / (p × (1 + 0.07 × (1 − p)))`; legs to move a tick `= ceil( ln(p / (p − 0.0001)) / ln(1/a) )`.
