# CLA-107 — Kalshi Combo Maker Drop-Off Knee: Re-Quote Timing and Leg-Count Thresholds per Payout Rung

Author: Claude (Chief Quant & Pre-Live Auditor). Written 2026-12-26, 8:22–8:55 PM PT.
Status: research / spec / prototype only. No database was opened, no API was called, no RFQ was created or accepted, no order was placed, no production file was edited, no git state was changed. Files written: this report and the scripts and extracts in `research/claude_architect/reports/CLA-107_scripts/`.

## 0. Executive summary

1. **Timing inside one RFQ does not matter.** Every maker answers once, in one burst: in the 40 GB-145 RFQs the last quote arrived a median 0.06 s after the first (max 1.1 s), 94% of quotes were in within 6 s, and 0 of 517 timestamped quotes (206 GB-145, 311 requote log) was ever revised. Read once at 8 s, confirm at 12 s, accept the lowest price by 15 s.
2. **Re-asking the same ticket does not help.** On 26 combo markets requested more than once (31 repeat pairs), the later best price was the same 10 times, better 6, worse 15. Inside 60 s it was never better (0 of 7); after 5 minutes it was worse 6 of 7. Allow one re-ask at 1–5 minutes when the quote is a single tick short; otherwise rebuild or wait.
3. **Makers do not stop quoting as legs are added; they stop paying.** Quote counts stay at a median 4–7 through 90 legs and 5 quotes still came back on 99–126-leg protected tickets. What thins is competition: quotes within 25% of the best fall from 3 (under 20x posted) to 1 (300–1,000x), and the second-best price is 4% worse under 20x but 36% worse at 300–1,000x.
4. **The knee, measured inside the same wave:** an added unit of log-multiple is credited at about 0.9 up to 300x posted, 0.77 from 300x to 1,000x, 0.51 from 1,000x to 3,000x (one step in six pays 10% or less), and prices then stall at $0.0008–$0.0012. In rung terms: 100x sits before any knee, 250x sits on the first bend, 500x sits on the second, 1000x sits on the price floor.
5. **Posted multiple at which a $5 quote reaches the rung half the time:** 163x for 100x, 550x for 250x, about 1,100–1,900x for 500x, and no practical value for 1000x (reached on 21 of 331 pregame quotes). The production 0.60 fill-to-fair floor caps the build at 167x / 417x / 833x / 1,667x, where the chance the quote reaches the rung is about 52% / 30% / 20% / 7%.
6. **All-`*PROT` tickets (Protected Picks as production defines it) follow the same curve pregame** (9 tickets, Dec 26: 424x posted paid 334x all-in; 1,094–1,356x paid 519–719x; 1,941x paid no more than 1,356x; 1000x needed 6,300–6,600x). **In-game they collapse**: 7 tickets from tonight's live PROT waves (52–60% `*PROT` YES legs, 8–36 legs in one game) filled at 0.11–0.57 of posted, including 15–25-leg tickets at only 17–303x posted. The 1-miss collection still has zero quotes or fills in any readable file.
7. **Legs are priced about right and no class reliably beats its ask out of sample** (5,685 test legs, Brier 0.10058 for the ask against 0.10064 for a walk-forward class offset). The one stable pattern: NO-side legs at 85–95¢ hit at or slightly above their ask in both later periods (+1.0 and +0.75 points; 2,704 legs), while YES floors, including `*PROT`, ran 3.5 points under their asks since Dec 3 (953 legs).
8. **Recommended mix at $5:** build to the floor-compliant ceiling for the rung, pregame, four or fewer legs per game, with a NO-side core at 85–90¢ (38 / 45 / 50 / 55 legs for 100x / 250x / 500x / 1000x) topped up with 90–95¢ NO legs; use `*PROT` YES legs sparingly (threes and rebounds lines, or anything at 95–98¢) and never points, PRA or assists floors until they recover. Request once, fill only if the price reaches $0.0093 / $0.0037 / $0.0018 / $0.0009, and never add legs after a short quote.
9. **Honest size of the prize:** ticket hit probability at these builds is about 0.4–1.0% (100x), 0.17–0.44% (250x), 0.08–0.24% (500x) and 0.04–0.13% (1000x). The settled record is 0 wins on 165 graded tickets at 50x all-in or higher (0.6 expected at the asks), with 16% more leg misses than the asks implied.
10. **Audit note:** tonight's four `D26LATE_PROT` fills carry `prebet_audit_verdict: BLOCK` and fill-to-fair of 0.18–0.57, below the 0.60 floor that `scripts/place_combo.py:113` describes as never relaxed. They went through `research/live_snipe/fast_parlay_placer.py`, whose floor is a share of the target multiple and whose receipts drop the maker id (section 12).

---

## 1. Scope, data, method, limits

### 1.1 Standing rules applied

- Six core sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). Any ticket with a leg from another sport was dropped before analysis (four GB-145 RFQs with EPL legs are excluded from every table).
- Every Kalshi parlay keeps Protected Picks on, and `*PROT` is mandatory on every YES player prop. No recommendation below relaxes this.
- Dabble slips are always exactly 16 legs. Every leg count in this report is for Kalshi combos only.
- If a safer ceiling rung is at its exposure cap, the builder switches to a different player. It never moves the same player to a tighter rung (section 11.3).
- True leg hit probability and calibration rank above quote EV. Stakes are in dollars.
- JSON, JSONL, CSV and markdown inputs only.

### 1.2 Inputs

| Source | Used for | Size |
|---|---|---|
| `research/discovery/gb145_rfq_experiments/rfq_round1_results.json`, `rfq_round2_results.json`, `rfq_experiment.py` | Per-quote timestamps, maker ids, leg books | 40 RFQs, 206 quotes, Dec 26 |
| `research/bankroll_scaling/safe_leg_requote_log.jsonl` | Quote lists with timestamps, quote ages, repeat RFQs of one combo market | 646 rows |
| `data/real_bets/*.json` | Receipts: accepted quote, fill time, quote ladders, the Dec 26 protected waves | 538 files; Dec 25–26 receipts extracted to `dec25_26_receipts.json`; 7 in-game PROT-wave receipts read separately |
| `research/claude_architect/reports/CLA-079_scripts/obs.jsonl` | One row per unique combo market (fill, else best quote) with leg asks, games, `*PROT` counts, quotes, outcome | 409 core-sport rows with every ask known, Oct 21 – Dec 26 |
| `research/market_scout/combo_multiplier_mechanics_2026-12-26.json` (KMS-14) | 137 nested ticket pairs | 11 sessions |
| `research/market_scout/large_parlay/rounds_dataset.json` | Repeat quote rounds | 188 rounds |
| `research/claude_architect/reports/CLA-057_scripts/dataset_a_dedup.jsonl` | Settled single contracts with pre-settlement ask | 6,178 priced core-sport legs at 80–98¢, 43 dates |
| `data/real_kalshi_combos.jsonl` | Check for 1-miss rows | 2,075 rows at 8:27 PM PT |
| `scripts/place_combo.py`, `research/live_snipe/preplacement_gate.py`, `research/live_snipe/fast_parlay_placer.py` | Floors, quote-age rule, wait loop, BP-87 | code read |
| CLA-020, CLA-072, CLA-076, CLA-079, CLA-080 reports | Prior findings, cited as [K] | — |

### 1.3 Method

- Python 3 standard library, run as `python3 -I <script> <section>`. Scripts: `analyze.py`, `more.py`, `prot.py`, `latency.py`, `knee_requote_proto.py` (Appendix).
- Walk-forward tests are chronological with an expanding window: each test date is scored with information from earlier dates only.
- Standard errors on leg hit rates are clustered by date.
- Labels: **[V]** verified from files this session; **[K]** taken from an earlier repo study without recomputation; **[H]** hypothesis; **[U]** could not be verified.

### 1.4 Limits

- **No new quotes.** Research workers may not create RFQs (`research/freebuff_runs/HARNESS_CONTRACT.md` §2 [K]). Everything is from saved quotes and receipts.
- **The data are observational.** Tickets were built toward rungs, so posted multiple, leg count, band, session and time of day move together. The within-wave ladders (section 4.2) and nested pairs (4.3) are the closest thing to controlled comparisons, and neither was randomised.
- **Protected tickets are one day.** Of the 11 all-`*PROT` observations at 20x posted or more, 9 are from Dec 26 and had not settled when this was written; only 2 all-`*PROT` tickets have a graded result, so there is no ticket-level hit rate for them. The 7 in-game tickets of Dec 26 evening are 52–60% `*PROT` legs, not all-`*PROT`.
- **`*PROT` YES legs are seven dates.** 531 settled legs, 98% of them on Dec 21–25.
- **Maker identity** is recorded for 36 short and 20 long observations only.
- **No MLB observations** (off-season) and 53 priced NCAAF legs. Nothing here is verified for those two sports.
- The KMS-14 pairs above 300x posted are 93 same-game additions out of 98 [K], so they understate credit for other-game legs.
- Leg asks are the logged asks at request time. I did not re-check their freshness on rows before December.

---

## 2. Definitions

| Symbol | Definition |
|---|---|
| `a_i` | Side ask of leg i in dollars (YES ask for a YES leg, NO ask for a NO leg) |
| posted | `1 / Π a_i`; `u = ln(posted)` |
| `P` | Buyer YES price of the combo = `1 − maker no_bid` |
| all-in | `1 / (P · (1 + 0.07 · (1 − P)))` |
| keep | `(1/P) / posted`, pre-fee. Fill-to-fair is all-in ÷ posted, about keep ÷ 1.07 at these prices |
| rung price | Highest `P` that still pays the rung on a $5 target: **$0.0093 (100x), $0.0037 (250x), $0.0018 (500x), $0.0009 (1000x)**. Contracts = $5 ÷ (all-in cost per contract rounded up to $0.0001), so the payouts are $500, $1,250, $2,500 and $5,000 on an actual outlay of $4.97, $4.95, $4.81 and $4.81 [V; rule from CLA-080] |
| slope | `Δ ln(1/P) / Δ u` between two tickets: the share of added log-multiple that reaches the quote |
| reach | Share of quotes with `P` at or below the rung price |
| κ (kappa) | `ln(1/hit rate) / ln(1/mean ask)`. κ = 1: legs hit as priced. Ticket hit probability = `posted^(−κ)` |
| competitive quotes | Number of quotes priced within 1.25× of the best price |
| wave | Tickets with the same date and tag prefix (for example `D26_PROT_250X/500X/1000X`), built from one leg pool. 18 of the 19 waves were requested inside 0.1–42 minutes; `D26_80` spans 4.6 hours |
| Protected ticket | Every leg is a `*PROT` YES market (`PROT_ALL` in the tables). `PROT_MIX` has some `*PROT` legs, `PROT_NONE` has none |

"Protected Picks" has two meanings in this repository [K, CLA-072 §2]: the `*PROT` leg series inside the standard collection `KXMVECROSSCATEGORY-R` (what production enforces, `scripts/place_combo.py:126` and `:1094`), and the separate 1-miss collection `KXMVECROSSCATEGORY-1MISS-R`. This report measures the first. For the second there is still nothing to measure: 0 of 2,075 receipt rows and 0 of 538 receipt files contain `1MISS` [V]. (A case-insensitive search for `SHARD` matches two rows, but only on a `shard_transfer` field.)

---

## 3. Re-quote timing

### 3.1 Inside one RFQ [V]

| Measure | GB-145 (40 RFQs, 206 quotes) | Requote log (55 lists, 311 quotes) |
|---|---|---|
| Quote latency from the script's start stamp | p10 3.7 s, median 4.5 s, p90 5.1 s | not logged |
| Share of quotes in by 5 s / 6 s / 8 s | 87% / 94% / 98% | — |
| Last quote after the first | median 0.06 s, p90 0.27 s, max 1.08 s | median 0.58 s, p90 2.6 s, max 3.5 s |
| Best quote after the first | median 0.016 s, max 0.058 s | — |
| First-in-time quote was the best | 1 of 40 | 24 of 55 |
| Quotes ever revised (`updated_ts` ≠ `created_ts`) | 0 of 206 | 0 of 311 |

- The GB-145 stamp is taken before the RFQ is created and has one-second resolution, so true latency is a little shorter than shown. One RFQ (`BASE_r2`) shows 32 s for all five makers at once; that is a script delay before creation, not slow makers [H].
- Makers quote as a batch. Per-maker median latency sits between 4.1 s and 4.9 s for the ten makers with four or more quotes (15 maker ids appear in all); nobody is systematically early or late.
- CLA-020 found the same from poll logs: in 7 RFQs polled for 44–92 s no new or better quote appeared after the first poll, and on one live ticket every quote was withdrawn at about 28 s [K].

**Conclusion:** there is no "wait for a better quote" effect. One read after all makers have answered is enough.

### 3.2 How long a quote stays good [V]

- Age of the accepted quote at fill, 142 receipts: p10 7.2 s, median 11.3 s, p90 44.6 s, max 84.1 s. By posted multiple the median is 11–13 s everywhere except 3,000x and up (24.9 s, n = 8).
- Requote-log accepts (72): median age 7 s, p90 43 s. Quotes skipped by the caller had a median age of 94 s.
- The placer refuses a quote older than 90 s (`MAX_QUOTE_AGE_S = 90.0`, `scripts/place_combo.py:112`; check at `:1391`).
- Accepting is not filling: on Dec 12, 6 accepts filled and 7 did not [K, CLA-020].

No file records a quote being withdrawn before 28 s. Fills at 45–84 s exist, so quotes can live that long, but the only evidence on how often they do not is the Dec 12 accept failures.

### 3.3 Re-asking the same combo market [V]

Same combo ticker (identical legs), two or more RFQs with a logged best price: 26 markets, 31 repeat pairs, mostly Nov 29 – Dec 1. At least three of the seven pairs under 60 s are RFQs logged in the same second.

| Gap between RFQs | Pairs | Same price | Better | Worse | Median ln gain |
|---|---|---|---|---|---|
| under 60 s | 7 | 1 | 0 | 6 | −0.12 |
| 60–300 s | 17 | 9 | 5 | 3 | 0.00 |
| 300–1,800 s | 7 | 0 | 1 | 6 | −0.17 |
| all | 31 | 10 | 6 | 15 | — |

- The largest moves were against the buyer: $0.0056 → $0.0140 and $0.0054 → $0.0130 after 7.6 and 9.5 minutes on two tickets posted near 440x on Nov 29.
- The best improvements were one tick ($0.0009 → $0.0008, $0.0011 → $0.0010) at 1.5–5 minutes.
- KMS-14 counted 2 improved out of 27 repeated tags [K]; CLA-020 saw three of four tickets repeat their best multiple exactly over 8 minutes on Dec 12 [K].

**Conclusion:** an immediate re-ask is harmful, a re-ask at 1–5 minutes is neutral, and later re-asks drift worse (legs approach their start). A re-ask is only worth its exposure when the first quote missed the rung by one tick.

### 3.4 Session, hour and order within the day [V for the numbers, H for the readings]

Residual = `ln(actual quote) − ln(CLA-079 curve)`, 331 pregame observations at 20x posted or more.

| Local hour (PT) | Obs | Days | Median residual |
|---|---|---|---|
| 00–06 | 36 | 1 | +0.44 |
| 10–13 | 95 | 7 | −0.24 |
| 13–16 | 79 | 12 | +0.20 |
| 16–19 | 102 | 11 | −0.15 |
| 19–24 | 14 | 3 | +0.09 |

- **Between-day share of residual variance is 22%** (19 days; total residual SD 0.41). Most of the spread is between tickets on the same day, not between evenings. "Try again another night" recovers only a fifth of it.
- The 1–4 PM window beat the curve and the 4–7 PM window fell short. This fits "request well before the evening tips", but hours are confounded with which waves were run. Hypothesis only.
- **Order within the day:** fills at position 13 or later in the day's sequence sit 0.08 below the day's median residual; the second half of the day's fills was worse than the first on 9 of 14 days (median difference −0.12). A sign test on 9 of 14 is not significant. Hypothesis: makers quote later overlapping tickets worse as their inventory in the same legs builds.
- **Legs per game** is the largest ticket-level effect in the residual (posted 100x or more): 2 or fewer per game +0.13 (n = 53), 2–4 +0.18 (n = 60), 4–8 −0.12 (n = 74), more than 8 −0.18 (n = 92). Four or fewer legs per game is worth about 0.3 in log terms, a 35% better quote, in line with CLA-079's −0.19 coefficient on ln(legs per game) [K].

### 3.5 Timing protocol that follows

1. One RFQ per ticket at the $5 target.
2. Read all quotes at 8 s; read again at 12 s; take the lowest open price. Never take the first quote.
3. Decide by 15 s (the median accepted quote was 7–11 s old). If no decision by then, delete the RFQ.
4. No re-ask inside 60 s. One re-ask at 60–300 s only if the best price was exactly one tick above the rung price. No second re-ask.
5. Request the largest rung of a wave first and stop at about a dozen fills per day from one leg pool [H, from 3.4].
6. Request at least 60 minutes before the first game on the ticket starts (section 6.2 shows what in-game costs).

---

## 4. Where makers stop improving the multiple

### 4.1 Cross-section (CLA-079 curve) [K]

`ln(quote) = u − 0.149·(u − ln 20)⁺ − 0.284·(u − ln 300)⁺ − 0.407·(u − ln 3000)⁺`. Slopes 1.00 / 0.85 / 0.57 / 0.16 with knees at 20x, 300x and 3,000x posted. Walk-forward MAE 0.26 in log units.

### 4.2 Within-wave ladders [V, new]

Same day and tag prefix, tickets sorted by posted multiple, slope between neighbours with at least 0.25 of added log-multiple. 68 steps from 19 waves.

| Midpoint posted | Steps | Median slope | 25th / 75th | Steps paying 10% or less | Steps that lowered the quote |
|---|---|---|---|---|---|
| 20–100x | 9 | 0.89 | 0.83 / 0.94 | 0% | 0% |
| 100–300x | 15 | 0.94 | 0.85 / 1.10 | 7% | 7% |
| 300–1,000x | 19 | 0.77 | 0.65 / 0.85 | 5% | 0% |
| 1,000–3,000x | 19 | 0.51 | 0.28 / 0.68 | 16% | 11% |
| 3,000x and up | 4 | 0.69 | 0.48 / 1.18 | 0% | 0% |

- Inside one wave the credit is **higher** than the cross-sectional curve up to 1,000x (0.94 against 0.85 at 100–300x; 0.77 against 0.57 at 300–1,000x). The cross-section mixes good and bad sessions; within a session the curve is flatter for longer and then breaks harder.
- Clean examples: `D26_80` (Dec 26, 24–35 legs, requested over 4.6 hours): 55x → 106x → 248x → 602x → 1,222x posted paid 49x → 94x → 199x → 406x → 668x all-in, slopes 0.98 / 0.89 / 0.81 / 0.70. `D17_LAD` (13–21 legs): slopes 0.84 / 1.10 / 0.97 / 0.68 / 0.89.
- Breaks: `D26EVE_PROT` 1,356x → 1,941x posted, price unchanged at $0.0017 (slope 0.00). `D12` 1,386x → 2,037x, price rose from $0.0007 to $0.0009 (slope −0.65). `D22_LOCK` 1,394x → 3,712x, slope 0.23.
- The 3,000x-and-up row is four steps and is not evidence that credit recovers.

### 4.3 Nested pairs by the base ticket's price [V, from KMS-14 pairs]

| Base price | Pairs | Median elasticity | Additions with zero or negative lift |
|---|---|---|---|
| $0.0100 or higher | 40 | 0.90 | 12% |
| $0.0040–$0.0100 | 15 | 0.69 | 0% |
| $0.0020–$0.0040 | 46 | 0.30 | 4% |
| $0.0012–$0.0020 | 19 | 0.48 | 5% |
| under $0.0012 | 17 | 0.42 | 18% |

These are mostly same-game additions on Nov 29, so the levels are low; the ordering matches the ladders: full credit above one cent, a first bend near $0.004, half credit or less below $0.002.

### 4.4 Price floor [V]

For pregame tickets posted at 3,000x or more, prices were $0.0004 (1), $0.0005 (1), $0.0006 (2), $0.0007 (1), $0.0008 (3), $0.0009 (4), $0.0010 (3), $0.0011 (3), $0.0012 (3) and higher, up to $0.0030 (14). The 1000x rung needs $0.0009 or lower: 12 of 35. The two protected tickets at 6,300–6,600x posted priced at $0.0009 and $0.0008.

### 4.5 Does leg count or price band move the knee? [V]

- **Leg count, at a fixed posted multiple: no.** Median keep by leg count at 300–1,000x posted: 11–25 legs 0.66 (n = 16), 26–40 0.44 (12), 41–60 0.47 (33), 61–90 0.59 (10). At 1,000–3,000x: 0.28 / 0.44 / 0.32 / 0.18 / 0.49 (91+ legs, n = 9). No ordering.
- **Dominant band, at a fixed posted multiple: no consistent effect.** Tickets dominated by 90–95¢ legs kept 0.99 at 100–300x (n = 5) and 0.64 at 300–1,000x (n = 12), against 0.70 and 0.61 for 85–90¢ tickets, but at 1,000–3,000x the order reverses (0.26 against 0.47 for 80–85¢). CLA-079 tested band terms out of sample and they did not help [K].
- **Added-leg band in the pairs:** at a 1,000–3,000x base, elasticity was 0.32 for legs under 80¢ (n = 39), 0.29 for 80–85¢ (n = 10) and 0.50 for 85–90¢ (n = 16). At a 100–300x base, two of three 85–90¢ additions lowered the quote. Samples are too thin to rank bands.

So leg count and band set the knee only through arithmetic: the number of legs it takes to reach the posted multiple where the knee is (section 9).

---

## 5. Where makers stop quoting

### 5.1 Quote counts [V]

| Posted | Obs | Median quotes | Share with 2 or fewer | Median competitive quotes | Second-best vs best |
|---|---|---|---|---|---|
| under 20x | 68 | 5 | 2% | 3 | +4% |
| 20–100x | 54 | 7 | 6% | 2 | +11% |
| 100–300x | 61 | 7 | 6% | 2 | +15% |
| 300–1,000x | 73 | 5 | 11% | 1 | +36% |
| 1,000–3,000x | 117 | 5 | 14% | 2 | +21% |
| 3,000x and up | 36 | 5 | 17% | 2 | +18% |

| Legs | Obs with a count | Median quotes | Minimum | Share with 2 or fewer |
|---|---|---|---|---|
| 1–10 | 51 | 5 | 2 | 2% |
| 11–25 | 61 | 6 | 3 | 0% |
| 26–40 | 26 | 5 | 3 | 0% |
| 41–60 | 17 | 4 | 2 | 6% |
| 61–90 | 18 | 4 | 2 | 11% |
| 91 and up | 16 | 2 | 2 | 81% |

- **The 91+ row is one session.** Twelve of its two-quote tickets are a single 1 AM PT run on Nov 29 (100–160 NFL legs). The three 99–126-leg protected tickets requested at 2:16–2:20 PM PT on Dec 26 each drew 5 quotes. So "makers stop quoting at 91 legs" is not supported; "two makers were awake at 1 AM" is.
- **No RFQ with zero quotes is logged** for a core-sport standard-collection ticket where a count exists (minimum 2). The fast placer has a `no_quotes` branch (`fast_parlay_placer.py:796-799`), but I found no receipt recording it. [U: failed RFQs are mostly not saved.]
- In the requote log, the share of requested variants followed by any priced row falls from 68% under 20x to 17% at 1,000–3,000x, but most missing rows are the caller declining a short quote, not the maker declining to quote [K, CLA-079 §6.7].

### 5.2 What actually drops off

- **The product-of-asks maker.** `3bfc7aa4` won 25 of 36 identified short tickets and none at 20x posted or above. Winners there: `91e827a3` 10, `c1789477` 5, `1768041e` 3, `<redacted>` 1, `6105863f` 1 [V].
- **Competition.** Above 300x there is typically one serious quote. Dec 26 protected ladders: `D26_PROT_250X` $0.0028, $0.0038, $0.0048, then $0.089 and $0.661; `D26_PROT_500X` $0.0013, $0.0017, $0.0024, then $0.055; `D26_PROT_1000X` $0.0008, $0.0009, $0.0032.
- **Single legs that remove a maker**: CLA-072 §3.5 reports individual legs priced at 99¢–$1.00 costing a ticket one maker's quote [K, not rechecked here]. This is the basis for the "no leg above 98¢" rule in section 10.3.
- **Whole tickets in play** (section 6.2).

### 5.3 Drop-off matrix: leg count × band

For a ticket made of one band, the knee positions translate to these leg counts (band midpoints; `N = ceil(ln(posted) / ln(1/ask))`):

| Event (posted multiple) | 80–85¢ | 85–90¢ | 90–95¢ | 95–98¢ |
|---|---|---|---|---|
| Product-of-asks maker stops winning (20x) | 16 | 23 | 39 | 85 |
| Credit falls below about 0.9; one competitive quote left (300x) | 30 | 43 | 74 | 161 |
| Credit falls to about 0.5; one step in six pays nothing (1,000–1,300x) | 36–38 | 52–54 | 89–92 | 194–202 |
| Price floor $0.0008–$0.0012 (3,000x) | 42 | 60 | 103 | 225 |

Read it as: with 85–90¢ legs, legs 1–23 are paid in full, legs 24–43 at about 90%, legs 44–54 at about 75%, legs 55–60 at about half, and legs past 60 at close to nothing.

---

## 6. Protected Picks tickets, separately

### 6.1 Pregame and mostly-pregame all-`*PROT` tickets, Dec 26 [V]

| Tag | Time PT | Legs | Games | Max legs in a game | Mean ask | Posted | Price | All-in | Keep | Maker |
|---|---|---|---|---|---|---|---|---|---|---|
| `D26_ELYH3Y` | 11:45 AM | 46 | 9 | 10 | 0.859 | 1,094x | $0.0018 | 519x | 0.51 | `1768041e` |
| `D26_PROT_250X` | 2:16 PM | 99 | 9 | 17 | 0.941 | 424x | $0.0028 | 334x | 0.84 | `c1789477` |
| `D26_PROT_500X` | 2:18 PM | 113 | 9 | 18 | 0.939 | 1,279x | $0.0013 | 719x | 0.60 | `c1789477` |
| `D26_PROT_1000X` | 2:20 PM | 126 | 9 | 18 | 0.933 | 6,589x | $0.0008 | 1,168x | 0.19 | `91e827a3` |
| `D26EVE_PROT_MAX` | 4:31 PM | 52 | 5 | 15 | 0.930 | 43x | $0.0290 | 32x | 0.81 | `91e827a3` |
| `D26EVE_PROT_100X` | 4:39 PM | 64 | 5 | 17 | 0.924 | 162x | $0.0065 | 144x | 0.95 | `c1789477` |
| `D26EVE_PROT_500X` | 4:48 PM | 82 | 5 | 20 | 0.916 | 1,356x | $0.0017 | 550x | 0.43 | `1768041e` |
| `D26EVE_PROT_250X` | 4:47 PM | 86 | 5 | 21 | 0.916 | 1,941x | $0.0017 | 550x | 0.30 | `c1789477` |
| `D26EVE_PROT_1000X` | 4:50 PM | 94 | 5 | 22 | 0.911 | 6,325x | $0.0009 | 1,038x | 0.18 | `1768041e` |

The evening wave included live TOR@ORL legs (its own strategy note says so), so it is not fully pregame.

- **Same curve as unprotected tickets.** Keep of 0.84 at 424x, 0.43–0.60 at 1,100–1,400x and 0.18–0.19 above 6,000x sits on or above the general medians (0.50, 0.33, 0.12). CLA-079's `*PROT`-share coefficient was +0.001 (SE 0.039) [K]. There is no separate maker haircut for protection; its cost is inside the `*PROT` leg ask.
- **Knee for protected tickets: about 1,300x posted, price $0.0013–$0.0017.** Going from 1,356x to 1,941x bought nothing. Going from 1,279x to 6,589x (13 more legs) moved the price from $0.0013 to $0.0008, a slope of 0.30.
- **Rungs reached:** 100x at 162x posted (1 of 1); 250x at 424x (1 of 1); 500x at 1,094–1,356x (3 of 3, fill-to-fair 0.41–0.56, below the 0.60 floor); 1000x only at 6,300–6,600x (fill-to-fair 0.16–0.18).
- **Makers on protected tickets at 20x and up:** `c1789477` 4, `1768041e` 3, `91e827a3` 2. On unprotected tickets `91e827a3` won 7 of 8. Nine tickets from one day cannot show that different makers price protection.
- **Leg count and concentration:** these tickets ran 10–22 legs in a single game. Section 3.4 puts tickets with more than 8 legs per game 0.3 below tickets with 4 or fewer. A protected ticket spread at 4 per game has not been quoted yet; whether it would price better is the first thing to test [H]. (The "15–22" used elsewhere in this report refers to the eight afternoon and evening tickets; the 11:45 AM ticket had 10.)

### 6.2 In-game tickets from the PROT waves, Dec 26 evening [V]

These tickets carry the PROT tag and `protected_picks`, but they are not all-`*PROT`: 52–60% of their legs are `*PROT` YES markets and the rest are other legs (`late_games.py`).

| Tag | Time PT | Legs (`*PROT`) | Games (largest) | Posted | All-in multiple | Fill-to-fair |
|---|---|---|---|---|---|---|
| `D26LIVE_PROT_100X_B` | 6:50 PM | 53 (28) | 9 (29 on MEM@LAC) | 224x | 52x | 0.23 |
| `D26LIVE_PROT_500X` | 6:50 PM | 58 (30) | 9 (29) | 1,038x | 170x | 0.16 |
| `D26LIVE_PROT_1000X` | 6:50 PM | 65 (37) | 9 (36) | 2,635x | 283x | 0.11 |
| `D26LATE_PROT_250X` | 8:08 PM | 15 (8) | 4 (8) | 17x | 9.9x | 0.57 |
| `D26LATE_PROT_500X` | 8:08 PM | 21 (12) | 4 (12) | 54x | 18x | 0.34 |
| `D26LATE_PROT_1000X` | 8:08 PM | 25 (15) | 4 (17) | 303x | 55x | 0.18 |
| `D26LATE_PROT_100X` | 8:15 PM | 16 (8) | 4 (8) | 25x | 9.5x | 0.38 |

- Pregame medians for comparison (keep ÷ 1.07): fill-to-fair about 0.93 under 20x posted, 0.75 at 20–100x and 0.67 at 100–300x. These tickets filled at 0.34–0.57 at 17–54x posted and 0.18–0.23 at 224–303x.
- **The 8:08–8:15 PM wave was entirely in play**: MEM@LAC (7:30 PM start), UTA@LA and VGK@SJ (7:00 PM) had all started (start times from CLA-072 §3.2 [K]; VAN@CGY start not found [U]).
- **The 6:50 PM wave was mixed**: 11–14 legs sat in the 5:00 PM games (WAS@MIN, DET@CHI, PHX@DAL), 8 legs in three games whose start times I could not find [U], and 29–36 legs in MEM@LAC, which had not started. In-play legs and extreme one-game concentration are confounded in that wave.
- The 8 PM wave separates the two in part: 8 legs in one game is ordinary for a pregame ticket, yet the 15- and 16-leg tickets filled at 0.57 and 0.38 at under 26x posted, where pregame tickets fill at about 0.93. In-play status is the larger part of the loss [H for the split].
- **For tickets built around `*PROT` legs, the drop-off that matters most is game state, not leg count.** A 15-leg in-game ticket lost 43% of its multiple; a 25-leg one lost 82%. CLA-079 saw the same on five unprotected LIVE tickets on Dec 16–17 (keep 0.07–0.25) [K].
- `*PROT` protection covers a first-half exit only (CLA-038 [K]); once a game is under way the maker is pricing live information the displayed ask may not show.

### 6.3 The 1-miss collection

No quote, no fill, no receipt row [V]. CLA-072 §6.2 and CLA-079 §8 give the arithmetic: with a 3–8 leg cap [U, one Dec 9 scouting note] it cannot reach any of the four rungs with legs at 80¢ or higher. No recipe is offered for it.

---

## 7. Leg hit rate and calibration (walk-forward)

Source: 6,178 priced, settled, unique core-sport legs at 80–98¢ on 43 dates (Oct 21 – Dec 25).

### 7.1 Walk-forward test [V]

Expanding window by date, first 12 dates as burn-in. Forecasts: the ask itself; the ask plus a class × band offset learned from earlier dates and shrunk with weight 150.

| Test set | Legs | Dates | Hit rate | Mean ask | Brier, ask | Brier, ask + offset | Brier, base rate | Log loss, ask / offset |
|---|---|---|---|---|---|---|---|---|
| All classes | 5,685 | 31 | 0.8832 | 0.8896 | 0.10058 | 0.10064 | 0.10316 | 0.34820 / 0.34848 |

**The ask is not beaten.** Calibration of the ask in the test period:

| Ask | Legs | Mean ask | Hit rate | Gap (points) |
|---|---|---|---|---|
| 0.80–0.82 | 565 | 0.810 | 0.768 | −4.2 |
| 0.82–0.84 | 448 | 0.826 | 0.821 | −0.4 |
| 0.84–0.86 | 574 | 0.846 | 0.836 | −1.0 |
| 0.86–0.88 | 688 | 0.866 | 0.861 | −0.5 |
| 0.88–0.90 | 875 | 0.886 | 0.904 | +1.9 |
| 0.90–0.92 | 840 | 0.905 | 0.906 | +0.1 |
| 0.92–0.94 | 1,342 | 0.930 | 0.913 | −1.7 |
| 0.94–0.96 | 650 | 0.943 | 0.939 | −0.5 |
| 0.96–0.98 | 326 | 0.968 | 0.963 | −0.5 |

### 7.2 Test period by class and band [V]

Gap = hit rate − mean ask, in points, with the date-clustered standard error.

| Class | Band | Legs | Dates | Mean ask | Hit | Gap (SE) | Brier (ask) | κ |
|---|---|---|---|---|---|---|---|---|
| Player NO | 80–85 | 456 | 25 | 0.823 | 0.816 | −0.7 (2.4) | 0.150 | 1.04 |
| Player NO | 85–90 | 1,041 | 23 | 0.872 | 0.886 | +1.4 (0.9) | 0.101 | 0.89 |
| Player NO | 90–95 | 1,232 | 22 | 0.921 | 0.925 | +0.4 (0.8) | 0.070 | 0.95 |
| Player NO | 95–98 | 324 | 16 | 0.962 | 0.957 | −0.5 (0.8) | 0.041 | 1.15 |
| Team NO | 80–85 | 184 | 16 | 0.820 | 0.761 | −5.9 (3.3) | 0.184 | 1.37 |
| Team NO | 85–90 | 221 | 16 | 0.873 | 0.882 | +1.0 (1.6) | 0.104 | 0.92 |
| Team NO | 90–95 | 215 | 16 | 0.920 | 0.930 | +1.0 (1.2) | 0.065 | 0.87 |
| Standard YES player prop | 85–90 | 343 | 21 | 0.872 | 0.875 | +0.2 (2.2) | 0.109 | 0.98 |
| Standard YES player prop | 90–95 | 419 | 23 | 0.920 | 0.912 | −0.8 (1.4) | 0.080 | 1.10 |
| `*PROT` YES | 80–85 | 123 | 6 | 0.824 | 0.756 | −6.8 (4.3) | 0.188 | 1.44 |
| `*PROT` YES | 85–90 | 152 | 6 | 0.870 | 0.842 | −2.8 (1.8) | 0.132 | 1.23 |
| `*PROT` YES | 90–95 | 198 | 5 | 0.921 | 0.838 | −8.3 (0.7) | 0.143 | 2.14 |
| `*PROT` YES | 95–98 | 58 | 5 | 0.964 | 0.983 | +1.9 (1.7) | 0.017 | 0.48 |
| Team YES | 85–90 | 131 | 16 | 0.874 | 0.870 | −0.4 (2.8) | 0.112 | 1.03 |
| Team YES | 90–95 | 137 | 14 | 0.920 | 0.861 | −5.9 (3.4) | 0.124 | 1.80 |
| All | 80–85 | 1,074 | 29 | 0.822 | 0.794 | −2.8 (1.4) | 0.163 | 1.18 |
| All | 85–90 | 1,888 | 29 | 0.872 | 0.879 | +0.7 (0.6) | 0.106 | 0.95 |
| All | 90–95 | 2,201 | 29 | 0.921 | 0.911 | −1.0 (0.7) | 0.081 | 1.13 |
| All | 95–98 | 522 | 22 | 0.961 | 0.966 | +0.4 (0.6) | 0.033 | 0.89 |

Standard YES player props are shown for comparison only; the standing rule requires the `*PROT` version on a ticket. The `*PROT` standard errors rest on five to six dates and are too small to trust.

### 7.3 Is the `*PROT` shortfall about protection? No [V]

On the seven dates that have `*PROT` legs:

| Group, same dates | Legs | Mean ask | Hit | Gap |
|---|---|---|---|---|
| `*PROT` YES | 531 | 0.889 | 0.836 | −5.2 |
| Standard YES player props | 150 | 0.875 | 0.820 | −5.5 |
| NO player props | 945 | 0.898 | 0.909 | +1.1 |
| Team markets | 325 | 0.867 | 0.859 | −0.9 |

Protected and unprotected YES floors missed by the same amount on those dates. The shortfall is a YES-floor effect in late December, not a protection effect. By `*PROT` family: threes +2.2 (n = 100), rebounds −2.3 (187), assists −4.1 (87), points −13.1 (96), PRA −21.0 (18), NFL receiving yards −17.5 (15), NFL passing yards −25.9 (8).

### 7.4 Does side persist? Partly [V]

| Group, 85–95¢ | Oct 21 – Nov 12 | Nov 13 – Dec 2 | Dec 3 – Dec 25 |
|---|---|---|---|
| NO legs (player and team) | n = 16 | +1.0 (1.1), n = 730 | +0.75 (0.6), n = 1,974 |
| YES legs (all) | +2.9 (1.6), n = 325 | +0.2 (1.3), n = 407 | −3.5 (1.1), n = 953 |
| Any leg at 80–85¢ | +1.8 (1.8), n = 156 | −2.8 (2.7), n = 374 | −3.0 (1.7), n = 663 |
| Any leg at 95–98¢ | −1.3 (1.9), n = 59 | +0.9 (1.0), n = 254 | 0.0 (0.8), n = 267 |

Walk-forward rule "favour the side whose earlier record is better": favoured legs +0.14 (SE 0.68; n = 2,125), other side −0.58 (SE 1.13; n = 1,658); per-date difference +0.57 points, SE 1.72, t = 0.33. Cells with a positive earlier record went on to +0.33 (SE 0.53); cells with a negative earlier record went on to +0.68 (SE 1.56). **Earlier class records do not predict later ones.**

What the evidence supports, and no more:

- NO-side legs at 85–95¢ have not run below their asks in either later period (2,704 legs).
- YES floors ran 3.5 points under in December, protected or not.
- Legs at 80–85¢ have run 3 points under for six weeks.
- This is a reason to prefer NO-side legs as the core while that holds, monitored by the promotion rules in section 11.5. It is not a calibrated edge.

---

## 8. Ticket-level backtest (walk-forward)

208 graded core-sport fills with known asks on 18 days. Forecast for each ticket uses only earlier dates: the ask product; the ask product raised to the pooled κ of all earlier settled legs (κ ran 0.93–1.05); and the fill price.

| Forecast | Expected wins | Brier |
|---|---|---|
| Ask product | 5.97 | 0.01248 |
| Ask product ^ earlier κ | 6.21 | 0.01277 |
| Fill price | 6.62 | 0.01236 |
| "Never wins" | 0 | 0.00962 |
| **Actual wins** | **2** | — |

| All-in class | Tickets | Wins | Expected at asks | Misses actual / expected | Zero-miss: actual / expected | One miss or fewer: actual / expected |
|---|---|---|---|---|---|---|
| under 50x | 43 | 2 | 5.39 | 121 / 120.2 (1.01) | 2 / 5.4 | 12 / 12.6 |
| 100x rung (50–175x) | 62 | 0 | 0.46 | 340 / 284.4 (1.20) | 0 / 0.46 | 0 / 2.9 |
| 250x rung (175–375x) | 34 | 0 | 0.08 | 227 / 190.8 (1.19) | 0 / 0.08 | 0 / 0.64 |
| 500x rung (375–750x) | 45 | 0 | 0.04 | 325 / 292.9 (1.11) | 0 / 0.04 | 1 / 0.32 |
| 1000x rung (750x and up) | 24 | 0 | 0.01 | 205 / 176.8 (1.16) | 0 / 0.01 | 1 / 0.09 |

- The first four columns use the 208 walk-forward test tickets. The zero-miss and one-miss columns come from `more.py onemiss`, which grades all 211 fills with a full leg record (44 / 62 / 35 / 45 / 25 by class), so their denominators differ by up to one ticket per row.
- No probability forecast beats "never wins" on Brier score. Tickets at 50x and above missed 11–20% more legs than their asks implied, and none of the 62 tickets in the 100x class came within one miss (2.9 expected).
- By `*PROT` share: `PROT_NONE` 167 tickets, miss ratio 1.09; `PROT_MIX` 39 tickets, miss ratio 1.34. Only two all-`*PROT` tickets have settled (ratio 1.01).
- By legs per game (50x and up): 2 or fewer 1.14; 2–4 1.20; 4–8 1.10; more than 8 1.24. Concentration does not reduce misses.

---

## 9. Leg-count thresholds and reach per rung

### 9.1 How often a quote reaches the rung price [V]

Pregame observations, share with price at or below the $5 rung price.

| Posted | n | 100x ($0.0093) | 250x ($0.0037) | 500x ($0.0018) | 1000x ($0.0009) |
|---|---|---|---|---|---|
| 100–150x | 22 | 0.27 | 0 | 0 | 0 |
| 150–200x | 17 | 0.59 | 0 | 0 | 0 |
| 200–300x | 20 | 0.95 | 0.10 | 0 | 0 |
| 300–400x | 21 | 0.90 | 0.19 | 0 | 0 |
| 400–600x | 23 | 0.96 | 0.48 | 0 | 0 |
| 600–800x | 14 | 0.93 | 0.57 | 0.14 | 0 |
| 800–1,200x | 30 | 1.00 | 0.90 | 0.40 | 0.03 |
| 1,200–1,600x | 32 | 1.00 | 0.94 | 0.62 | 0.03 |
| 1,600–2,400x | 49 | 1.00 | 0.96 | 0.43 | 0.06 |
| 2,400–3,200x | 19 | 1.00 | 1.00 | 0.53 | 0.32 |
| 3,200–4,800x | 11 | 1.00 | 1.00 | 0.82 | 0.27 |
| 4,800x and up | 21 | 1.00 | 1.00 | 0.81 | 0.33 |

For 500x, reach falls from 0.62 at 1,200–1,600x to 0.43 at 1,600–2,400x: past the knee, more posted multiple does not buy the rung.

Logistic fit of reach on ln(posted), 331 pregame observations at 20x or more:

| Rung | Posted for 50% reach (leave-one-day-out range) | Posted for 80% | Dec 16–26 only: 50% / 80% |
|---|---|---|---|
| 100x | 163x (156–166) | 238x | 185x / 253x |
| 250x | 550x (476–571) | 861x | 477x / 812x |
| 500x | 1,922x (1,107–2,033) | 4,434x | 1,081x / 1,680x |
| 1000x | 16,039x (7,943–34,259): not a usable target | — | — |

Walk-forward check: fitting the 50% point on earlier days only, quotes at or above it reached the rung on 90 of 96 (100x), 53 of 56 (250x) and 17 of 19 (500x); quotes below it reached on 6 of 50, 14 of 90 and 25 of 127. The rule separates well out of sample. (The shares above the line exceed 50% because most such tickets were built far above it.)

### 9.2 Knee per rung

| Rung | Rung price at $5 | Posted for 50% reach | Credit for the next leg there | Knee |
|---|---|---|---|---|
| 100x | $0.0093 | 163x | about 0.9 | None before the rung. The haircut that began at 20x is still mild. |
| 250x | $0.0037 | 480–550x | about 0.77 | First bend at 300–400x posted (price about $0.004). The rung sits just past it. |
| 500x | $0.0018 | 1,100–1,900x | about 0.5; one step in six pays 10% or less | Second bend at 1,000–1,300x posted (price $0.0013–$0.0020). The rung sits on it. |
| 1000x | $0.0009 | none | under 0.3, then zero | Price floor. Reached on 6% of quotes at 1,600–2,400x and about 30% at 2,400x and up. |

### 9.3 Leg-count thresholds per rung and band

Legs needed for a single-band ticket (band midpoints).

| Target (posted) | 80–85¢ | 85–90¢ | 90–95¢ | 95–98¢ |
|---|---|---|---|---|
| 100x, 50% reach (163x) | 27 | 39 | 66 | 143 |
| 100x, floor ceiling (167x) | 27 | 39 | 66 | 144 |
| 250x, floor ceiling (417x) | 32 | 46 | 78 | 170 |
| 250x, 50% reach (550x) | 33 | 48 | 81 | 178 |
| 500x, floor ceiling (833x) | 35 | 51 | 87 | 189 |
| 500x, 50% reach, recent (about 1,300x) | 38 | 54 | 92 | 202 |
| 1000x, floor ceiling (1,667x) | 39 | 56 | 96 | 209 |
| Price floor (3,000x) | 42 | 60 | 103 | 225 |

"Floor ceiling" is the largest posted multiple at which a quote exactly on the rung still has all-in fill-to-fair of 0.60: rung ÷ 0.60 (`ABSOLUTE_MIN_FILL_FAIR = 0.60`, `scripts/place_combo.py:113`; `ABSOLUTE_MIN_FILL_TO_FAIR = 0.60`, `research/live_snipe/preplacement_gate.py:121`).

**Stop-adding thresholds** (the leg after which an added leg costs more hit probability than it returns in payout, at the 85–90¢ band): leg 44 onward returns about 0.77 of its fair multiple; leg 52 onward about 0.5; leg 60 onward close to nothing. The same points are legs 30 / 36 / 42 at 80–85¢ and 74 / 89 / 103 at 90–95¢.

---

## 10. Recommended leg mix per rung at $5

### 10.1 What decides ticket hit probability

Ticket hit probability is `Π p_i = posted^(−κ̄)`, where κ̄ is the average κ of the legs weighted by each leg's `ln(1/ask)`. Two levers exist, and only two:

1. **Build no larger than the rung needs.** Every extra unit of posted multiple costs hit probability one for one and returns 0.9, 0.77, 0.5 or 0 of it in payout, depending on where the ticket sits.
2. **Lower κ̄** by choosing legs that hit at or above their asks.

Using "safer" legs does not raise hit probability at a fixed rung; it only raises the leg count. A 95–98¢ ticket needs 144–209 legs for the same posted multiple.

### 10.2 Hit probability at the floor-compliant build

| κ̄ | What it corresponds to | 100x (167x posted) | 250x (417x) | 500x (833x) | 1000x (1,667x) |
|---|---|---|---|---|---|
| 0.90 | NO core at its realised record | 1.00% | 0.44% | 0.24% | 0.13% |
| 0.95 | NO core, shrunk halfway toward the ask | 0.78% | 0.32% | 0.17% | 0.09% |
| 1.00 | Legs hit exactly as priced | 0.60% | 0.24% | 0.12% | 0.06% |
| 1.06 | Pooled test-period record | 0.44% | 0.17% | 0.08% | 0.04% |
| 1.15 | Close to the ticket-level miss ratio (1.16) | 0.28% | 0.10% | 0.04% | 0.02% |
| 1.50 | `*PROT` YES legs at their Dec 21–25 record | 0.05% | 0.01% | 0.004% | 0.001% |

| | 100x | 250x | 500x | 1000x |
|---|---|---|---|---|
| Chance the quote reaches the rung at that build (all data / Dec 16–26) | 52% / 39% | 30% / 41% | 20% / 31% | 7% / 6% |
| Payout on a $5 target when it does | $500 | $1,250 | $2,500 | $5,000 |

Building larger raises the chance the quote reaches the rung (to 70% / 51% / 36% / 9% at 205x / 560x / 1,350x / 2,100x posted) but the fill-to-fair on the rung would be 0.38–0.49, below the production floor, and hit probability falls by 19–38%. This report does not recommend it and proposes no change to the floor.

### 10.3 Recipe

All rungs:

| Component | Rule | Basis |
|---|---|---|
| Timing | Pregame only, at least 60 minutes before the first start; request once (section 3.5) | 3.1–3.4, 6.2 |
| Legs per game | 4 or fewer (hard stop at 5); no two legs on one player | 3.4; same-player dependence (CLA-087 [K]) |
| Core, 65–85% of ln(posted) | **NO-side legs at 85–90¢**: NHL points NO, NHL goal NO, NBA threes NO, NFL receiving yards NO, team and total NO | 7.2, 7.4; family records in CLA-079 §7.4 [K] |
| Top-up, 15–35% | **NO-side legs at 90–95¢**. NBA rebounds NO and points NO are allowed only at 16+ and 35+ lines with ask and model probability of 0.92 or higher (`BP87_EXTREME_TAIL_NO_MIN_RUNG`, `preplacement_gate.py:3561-3563`), which puts them here | 7.2; BP-87 |
| YES player props | `*PROT` series only. Use at most 6 per ticket: threes and rebounds lines at 85–95¢, or any family at 95–98¢ | 7.2, 7.3 |
| Excluded for now | Any leg at 80–85¢; any leg above 98¢; `*PROT` points, PRA, assists and NFL yardage floors below 95¢; team YES at 90–95¢; NBA assists NO, NFL touchdown NO, NHL assists NO, NCAAB total YES | 7.2, 7.3; CLA-079 §7.4 [K]; CLA-072 §3.5 [K] |
| Exposure cap | BP-87 allows one ticket per NO leg per slate. When a NO ceiling is used up, take a **different player's** qualifying ceiling in the same band. Never the same player's tighter line | Standing rule; section 11.3 |

Per rung (NO core at 85–90¢ plus 90–95¢ top-up at roughly 80 / 20 of ln(posted); counts use band midpoints):

| Rung | Build to (posted) | Legs: core + top-up | All-core alternative | Games needed at 4 per game | Accept only at | Hit probability, κ̄ 0.95–1.06 | Chance the quote reaches the rung |
|---|---|---|---|---|---|---|---|
| 100x | 150–167x | 31 + 12 = 43 | 38–39 | 11 | $0.0093 or lower | 0.44–0.78% | about 40–50% |
| 250x | 375–417x | 36 + 15 = 51 | 45–46 | 13 | $0.0037 or lower | 0.17–0.32% | about 30–40% |
| 500x | 750–833x | 40 + 17 = 57 | 50–51 | 15 | $0.0018 or lower | 0.08–0.17% | about 20–30% |
| 1000x | 1,500–1,667x | 44 + 19 = 63 | 55–56 | 16 | $0.0009 or lower | 0.04–0.09% | about 6–7% |

- **100x is the only rung where the median quote lands on the rung** and the only one with no knee in front of it.
- **1000x** will usually not fill at a floor-compliant size. Expect roughly one fill in fifteen requests. Do not enlarge the ticket to force it: past 1,300x posted the protected and unprotected ladders both went flat.
- If the slate cannot supply the games, drop to the next rung down. Do not raise legs per game and do not open the 80–85¢ band.

### 10.4 The all-`*PROT` variant

If the owner wants every leg protected (the Dec 26 star-floor tickets), the same windows apply, with these differences:

- Leg choice: threes and rebounds floors at 85–95¢ and any floor at 95–98¢. No points, PRA, assists or NFL yardage floors below 95¢.
- Spread to 4 legs per game. The Dec 26 tickets ran 15–22 per game.
- Rungs available inside the floor on Dec 26 evidence: 100x (162x posted paid 144x) and 250x (424x posted paid 334x). The 500x and 1000x protected fills were at fill-to-fair 0.41–0.56 and 0.16–0.18.
- Hit probability is lower than the NO-core mix on current records: between the κ̄ = 1.06 and κ̄ = 1.50 rows of the table in 10.2.
- Never in-game (section 6.2).

---

## 11. Implementable output

### 11.1 Feature definitions

| Feature | Exact definition |
|---|---|
| `posted_mult`, `u` | `exp(−Σ ln a_i)` and its log, asks read within 2 s of the RFQ |
| `rung`, `rung_price` | Target all-in multiple; highest `P` with `floor($5 / ceil4(P·(1+0.07·(1−P)))) ≥ rung × $5` → 0.0093 / 0.0037 / 0.0018 / 0.0009 |
| `reach_prob` | `1 / (1 + exp(−b·ln(posted / x50)))` with `(x50, b)` = (163, 3.65), (550, 3.09), (1922, 1.66), (16039, 1.15) |
| `window_lo`, `window_hi` | `window_hi = rung / 0.60`; `window_lo = 0.90 × window_hi` |
| `slope_local` | For two tickets of one wave requested within 20 minutes with `Δu ≥ 0.25`: `ln(P_small / P_large) / Δu` |
| `knee_state` | `NO_GO_IN_GAME` if any leg's game has started; `NO_GO_CONCENTRATED` if legs per game > 8; `FLAT_PRICE_FLOOR` if best price ≤ $0.0010; else by posted: `EFFICIENT` under 300x, `TAPER` 300–1,000x, `FLAT` at 1,000x and up |
| `n_quotes`, `n_competitive`, `gap2` | Open quotes; quotes with price ≤ 1.25 × best; second-best ÷ best − 1 |
| `best_maker`, `maker_prices` | First 8 characters of `creator_id` for every quote, with its price |
| `quote_latency_s` | `created_ts − rfq_created_ts` per quote |
| `quote_age_at_decision_s` | Decision time − best quote's `created_ts` |
| `reask_n`, `reask_gap_s`, `reask_ln_gain` | Count of earlier RFQs on the same combo ticker; seconds since the previous one; `ln(P_prev / P_now)` |
| `seq_in_day`, `hour_pt` | Our fills earlier the same day; local hour of the RFQ |
| `legs_per_game`, `max_per_game`, `min_minutes_to_start`, `in_game` | From leg game ids and start times |
| `class_ln[c]`, `band_ln[b]` | `−Σ ln a_i` over legs of class c ∈ {NO, PROT_YES, TEAM_YES} and band b |
| `kappa_bar` | `Σ κ_shrunk(class, band) · ln(1/a_i) / u`, with `κ_shrunk = 1 + (κ_obs − 1) · n / (n + 1000)` from the section 7.2 table |
| `hit_prob_ask`, `hit_prob_kappa` | `1 / posted`; `posted^(−kappa_bar)` |
| `prot_ok`, `sports_ok`, `bp87_ok`, `cap_switches` | Hard checks; number of times the builder moved to another player because of a cap |

### 11.2 Thresholds

| Name | Value | Source |
|---|---|---|
| Quote reads | 8 s and 12 s after RFQ creation | 3.1 |
| Decide by | 15 s | 3.2 |
| Re-ask | none inside 60 s; at most one, at 60–300 s, only when one tick short | 3.3 |
| Lead time | 60 minutes or more before the first start; never in-game | 3.4, 6.2 |
| Legs per game | 4 or fewer; refuse above 8 | 3.4 |
| Posted windows | 150–167x, 375–417x, 750–833x, 1,500–1,667x | 9.3, 10.3 |
| Rung prices at $5 | $0.0093, $0.0037, $0.0018, $0.0009 | 2 |
| Stop adding legs | at 1,000x posted or a best price of $0.0020 or lower; and whenever `slope_local ≤ 0.25` | 4.2–4.4 |
| Leg ask range | 0.85–0.98; none at 0.80–0.85 or above 0.98 | 7.2 |
| `*PROT` YES legs | 6 or fewer per mixed ticket; families as in 10.3 | 7.3 |
| Fill-to-fair floor | 0.60 all-in (production value, unchanged) | 9.3 |

### 11.3 Prototype and pseudocode

`research/claude_architect/reports/CLA-107_scripts/knee_requote_proto.py` — standard library, pure functions, self-test run this session (`python3 -I knee_requote_proto.py selftest`). It calls no API and places nothing. Functions: `posted_window`, `reach_prob`, `knee_state`, `kappa_shrunk`, `build_mix`, `requote_decision`, `contracts_for`.

Self-test output (synthetic pool of 80 legs in 16 games): 100x mix 47 legs, posted 166x, κ̄ 0.945, hit probability 0.80%, reach 0.52; 250x mix 58 legs, posted 416x, κ̄ 0.948, hit probability 0.33%, reach 0.30. The 500x and 1000x builds correctly return `ok: False` because the pool runs out at 4 legs per game. A $0.0036 quote on a 410x ticket returns `ELIGIBLE_TO_ACCEPT`; $0.0038 returns `REASK_ONCE`; $0.0017 on a 1,900x ticket returns `DELETE_RFQ` (rung reached but fill-to-fair 0.29).

```
build_mix(pool, rung, capped_identities):
    lo, hi = 0.90 * rung / 0.60, rung / 0.60
    keep leg if: sport in CORE6 and not game_started and minutes_to_start >= 60
                 and 0.85 <= side_ask <= 0.98
                 and (side == NO or not player_prop or is_prot)      # *PROT on every YES player prop
                 and bp87_ok(leg) and family not in EXCLUDED
    sort by kappa_shrunk(class, band) ascending, then side_ask descending
    for leg in sorted pool:
        if (player, series, line, side) in capped_identities:
            block this PLAYER for the ticket; continue                # switch player, never a tighter rung
        if player already on ticket or player blocked: continue
        if legs_in_game(leg.game) >= 4: continue
        if class == PROT_YES and count(PROT_YES) >= 6 and not all_prot_mode: continue
        if posted(ticket + leg) > hi: continue
        add leg
        if posted(ticket) >= lo: stop when the next leg would pass hi
    return NO_TICKET if posted(ticket) < lo

requote_controller(ticket, rung):                                     # run by an order-authorised operator
    if knee_state(ticket) starts with NO_GO: return NO_REQUEST
    create one RFQ at $5; read quotes at 8 s and 12 s; log every quote with creator_id
    P = lowest open price
    if P <= rung_price and allin(P) / posted >= 0.60 and age <= 15 s: ELIGIBLE_TO_ACCEPT
    elif P <= rung_price: DELETE          # over-built ticket: rebuild smaller
    elif P - one_tick <= rung_price and reasks == 0: delete, REASK_ONCE after 60-300 s
    else: DELETE                          # never append legs; rebuild with other legs or wait
```

The BP-87 gate identifies a NO leg by player, series, line and side (`bp87_no_leg_identity`, `preplacement_gate.py:3614`), so a tighter rung on the same player passes the gate as a different leg. The "switch player" rule therefore has to live in the builder, as above.

### 11.4 Shadow-output schema (one JSON line per candidate ticket and per RFQ read)

```json
{
  "schema": "cla107_knee_requote_shadow_v1",
  "ts_utc": "2026-12-27T21:05:11Z",
  "model_version": "cla107_frozen_2026-12-26",
  "ticket_tag": "SHADOW_250X_003",
  "collection": "KXMVECROSSCATEGORY-R",
  "rung": 250, "stake_dollars": 5.0, "rung_price": 0.0037,
  "legs": [{"ticker": "...", "side": "no", "side_ask": 0.87, "band": "85-90", "class": "NO",
            "sport": "NHL", "family": "NHL_PTS_NO", "game_id": "...", "player": "...",
            "is_player_prop": true, "is_prot": false, "minutes_to_start": 142}],
  "n_legs": 51, "n_games": 13, "legs_per_game": 3.92, "max_per_game": 4,
  "posted_mult": 394.0, "window": [375.0, 417.0],
  "class_ln": {"NO": 5.71, "PROT_YES": 0.27, "TEAM_YES": 0.0},
  "band_ln": {"85-90": 4.81, "90-95": 1.17, "95-98": 0.0},
  "kappa_bar": 0.95, "hit_prob_ask": 0.00254, "hit_prob_kappa": 0.00342,
  "reach_prob": 0.26, "knee_state": "TAPER",
  "checks": {"sports_ok": true, "prot_ok": true, "bp87_ok": true, "in_game": false,
             "min_minutes_to_start": 95, "cap_switches": 1},
  "rfq": {"requested": false, "rfq_created_ts": null, "reask_n": 0, "reask_gap_s": null,
          "quotes": [{"maker": "91e827a3", "price": 0.0036, "latency_s": 4.4, "revised": false}],
          "read_8s_best": null, "read_12s_best": null, "n_quotes": null, "n_competitive": null,
          "gap2": null, "best_maker": null, "quote_age_at_decision_s": null},
  "result": {"best_price": null, "allin": null, "fill_to_fair": null, "reached_rung": null,
             "decision": "shadow_only", "reask_ln_gain": null, "slope_local": null},
  "context": {"hour_pt": 13, "seq_in_day": 0, "wave": "SHADOW_D27A"},
  "settlement": {"graded": false, "legs_hit": null, "legs_missed": null,
                 "expected_misses_at_ask": null, "won": null}
}
```

The shadow writer never requests quotes. The `rfq` block is filled only from RFQs an order-authorised operator has run and logged for the same leg set.

### 11.5 Promotion criteria

Freeze every constant in 11.1–11.2 as of 2026-12-26. Score only observations dated 2026-12-27 or later, in date order.

**A. Timing protocol** — adopt as the standing RFQ routine when, on at least 100 logged RFQs with full quote lists over at least 8 days:
1. 3% or fewer of quotes are created after the 8 s read.
2. The 12 s read beats the 8 s read by more than one tick on 3% or fewer of RFQs.
3. Revised quotes are 1% or fewer.
4. On at least 40 re-asks at 60–300 s the median `reask_ln_gain` is within ±0.02. If instead half or more improve and the date-clustered mean gain has t ≥ 2, allow a second re-ask; if the median is below −0.05, remove the re-ask.

**B. Reach model** — promote to the pre-quote estimator when, on at least 150 new pregame quotes over at least 10 days with at least 25 in each rung window:
1. Brier score of `reach_prob` is at least 15% below the Brier of the rung's base rate.
2. In three equal-count bins of `reach_prob`, observed reach is within 10 points of the mean forecast.
3. It beats the CLA-079 curve's implied reach on the same observations.

**C. Knee rule** — promote "stop adding legs at 1,000x posted or $0.0020" when at least 30 new within-wave steps per posted class show a median slope of 0.60 or lower at 1,000–3,000x and 0.85 or lower at 300–1,000x. If the 1,000–3,000x median is above 0.75, move the stop to 2,000x and re-test.

**D. Leg mix** — the NO-core preference stays while, on new settled legs (at least 500 per class on at least 15 dates):
1. NO legs at 85–95¢ hit within two date-clustered standard errors of their ask or above it, with κ ≤ 1.05.
2. Their Brier score is no worse than the ask's by more than 0.001.
3. The NO-minus-YES difference in hit-minus-ask is positive. If it has |t| < 1 on two consecutive checks of 1,000 + 1,000 legs, set every class κ to 1 and rank legs by band only.
A `*PROT` family returns to the recipe when its trailing 150 legs on at least 10 dates hit within two standard errors of the ask. The 80–85¢ band returns on the same test with 500 legs.

**E. Ticket level** — a rung recipe leaves shadow when, on at least 200 graded shadow tickets for that rung over at least 15 dates:
1. Actual ÷ expected leg misses is 1.10 or lower (it is 1.11–1.20 today).
2. The share of tickets with one miss or fewer is inside the 90% interval implied by the asks.
3. `sports_ok`, `prot_ok`, `bp87_ok`, `in_game = false` and the 4-per-game rule pass on 100% of tickets.

**F. Protected tickets** — no protected-specific window until at least 30 pregame all-`*PROT` quotes on at least 8 days exist at 4 or fewer legs per game. In-game protected tickets stay `NO_GO` until at least 30 paired pregame / in-game brackets show fill-to-fair of 0.60 or better.

**G. 1-miss collection** — no recipe until at least 30 quoted 1-miss observations exist, each paired with the same legs in the standard collection in the same minute.

---

## 12. Audit notes (pre-live)

File state for the line numbers below: `research/live_snipe/fast_parlay_placer.py` 1,116 lines, modified 8:45 PM PT Dec 26 (another agent edited it twice during this session, so its line numbers will drift); `scripts/place_combo.py` 2,745 lines, modified 6:12 PM; `research/live_snipe/preplacement_gate.py` 4,060 lines, modified 5:50 PM.

1. **Fills below the absolute floor.** `data/real_bets/2026-12-26_D26LATE_PROT_{100X,250X,500X,1000X}.json` record `prebet_audit_verdict: "BLOCK"`, `fill_to_fair` of 0.379, 0.567, 0.340 and 0.182, `placer: research/live_snipe/fast_parlay_placer.py`, and an `under_target_override_reason` citing an urgent instruction to place live tickets. `scripts/place_combo.py:113` describes the 0.60 floor as never relaxed by `owner_requested`. The override is logged and attributed, so this is not hidden; it is a second placement path with a different floor. Whether that is intended is a decision for Blaine.
2. **The fast placer's floor is on the target, not on fair.** `place_rung_live` rejects only when the quote multiple is below `target_multiple × min_fill_ratio` (`fast_parlay_placer.py:805`, default 0.5 at `:1078`). A ticket built far above its target passes at any fill-to-fair.
3. **Maker identity is dropped.** The same function strips `creator_id` from the saved quotes and the chosen quote (`:795`, `:803`). Every fast-placer fill is therefore missing the field that sections 5 and 6 depend on. CLA-020 and CLA-072 both asked for it to be logged.
4. **Early exit from the quote wait.** The loop polls every 1.5 s (`:788`) and stops as soon as any quote exists after 5 s (`:793`; `--quote-wait-s` default 12.0 at `:1077`), which lands on the 6.0 s poll. 94% of GB-145 quotes were in by 6 s on a clock that starts before RFQ creation, so the exposure is small, but a fixed 8 s first read costs nothing.
5. **In-game PROT-wave tickets were placed tonight at 0.11–0.57 of posted.** Section 6.2 is the measured cost of doing so.

---

## 13. Verified, hypothesised, unverified

**Verified from files this session**
- Quote burst timing, zero revisions, quote ages, and the repeat-RFQ table (section 3).
- Within-wave slopes, the pair elasticities by base price, the price-floor distribution (section 4).
- Quote counts by posted multiple and by leg count, and that the 91+ leg two-quote result is one 1 AM session (section 5).
- The 9 all-`*PROT` tickets and the 7 in-game PROT-wave tickets of Dec 26, their prices, leg composition and fill-to-fair (section 6).
- Every table in sections 3–10 was re-run from the scripts after drafting and checked against the output. Several figures were corrected in that pass, among them the price-floor counts, the ticket-level miss excess, the leg composition of the in-game tickets and the fast-placer line numbers.
- Leg calibration tables, the same-date `*PROT` comparison, the side-by-period table and the walk-forward tests (section 7).
- Ticket-level walk-forward and miss counts (section 8).
- Reach tables, logistic fits and their walk-forward check (section 9).
- Code lines cited in sections 3.2, 9.3, 10.3, 11.3 and 12, at the file states given in section 12.
- No 1-miss quote or fill exists in the readable files.

**Hypotheses**
- Requesting 1–4 PM PT prices better than 4–7 PM.
- Later fills from one leg pool on the same day are quoted worse.
- A protected ticket spread at 4 legs per game would price better than the 15–22 per game tickets of Dec 26.
- NO-side legs at 85–95¢ will keep hitting at or above their asks.
- The 32 s GB-145 latency is a script delay.

**Not verified**
- Whether any maker declines to quote long tickets (failed RFQs are not saved).
- How often quotes are withdrawn between 15 s and 90 s.
- The 3–8 leg cap on the 1-miss collection.
- Anything for MLB; NCAAF beyond 53 legs.
- Start time of VAN@CGY on Dec 26.
- Freshness of logged asks before December.

**Choices made after seeing the data**
- The posted classes used for slopes (20 / 100 / 300 / 1,000 / 3,000).
- The 1.25× definition of a competitive quote.
- The class grouping in section 7 and the shrink weight of 1,000 in `kappa_shrunk`.
- The 80 / 20 core-to-top-up split in section 10.3.

**Where this report differs from earlier ones**
- CLA-079 put the second knee at 300x with slope 0.57 to 3,000x. Inside a wave the slope is 0.77 from 300x to 1,000x and 0.51 from 1,000x to 3,000x; the practical stop is 1,000–1,300x.
- CLA-079 recommended 85–90¢ legs as the core without regard to side. This report keeps the band and adds a NO-side preference and a short `*PROT` family list.
- CLA-079 suggested re-requesting on another evening after a short quote. Only 22% of residual variance is between days; rebuilding with fewer legs per game matters more.

---

## 14. Standing-rule check

| Rule | Status |
|---|---|
| Six core sports only | Enforced in every table and in `build_mix`; EPL-leg RFQs excluded |
| Protected Picks on for every Kalshi parlay; `*PROT` on every YES player prop | Kept; unprotected YES player props are rejected by the builder; standard YES legs appear in section 7 for comparison only |
| Dabble slips exactly 16 legs | Unchanged; nothing here applies to Dabble |
| Capped safer ceiling rung: switch player, never tighten | Implemented in `build_mix` (player blocked when its identity is capped) |
| True hit probability and calibration over quote EV | Recipe chosen on κ and posted multiple; EV is not used to rank anything |
| Stakes in dollars | $5 throughout |
| Research only | No RFQ, order, database read, production edit or git change |
| Walk-forward, chronological | Sections 7.1, 7.4, 8, 9.1 |

---

## Appendix — reproduction

All under `research/claude_architect/reports/CLA-107_scripts/`, standard library only, run as `python3 -I <script> <section>`. They read JSON and JSONL files only.

| Script | Sections | Produces |
|---|---|---|
| `analyze.py` | `timing`, `repeat`, `dropoff`, `ladder`, `pairs`, `legs`, `tickets`, `rungs` | Sections 3.1–3.3, 4.2–4.5, 5.1–5.2, 7.1–7.2, 8, 9.1; writes `leg_test_cells.json` |
| `more.py` | `tod`, `sides`, `mix`, `onemiss`, `late` | Sections 3.4, 7.4, 10.2, 8 (zero-miss and one-miss counts), 6.2 |
| `prot.py` | `receipts`, `long`, `protlegs` | Sections 6.1, 5.1 (91+ leg check), 7.3; writes `dec25_26_receipts.json` |
| `latency.py` | — | Section 3.1 detail |
| `late_games.py` | — | Section 6.2: legs, `*PROT` legs and legs per game on the in-game receipts |
| `knee_requote_proto.py` | `selftest` | Section 11.3 prototype |
| `probe1.py`, `probe2.py` | — | File-layout probes |

Traps met while building this:
- A case-insensitive search for `SHARD` in the receipts matches `shard_transfer`, not the 1-miss collection.
- The `D26LIVE_PROT_*` receipts carry only `ask`, `multiple`, cost and payout; the posted multiple has to be rebuilt from the leg asks, and there is no maker or price field.
- `obs.jsonl` holds `nq = None` with a one-element `quotes` list for many fills; that is the accepted quote, not a count of one.
- The two-quote tickets with 100+ legs are all from one 1 AM session.
