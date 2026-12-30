# CLA-064: Paper-only live in-game cash-out and hedge simulator (spec; `LIVE_ENABLED` stays locked OFF)

## Executive summary

1. **`LIVE_ENABLED` remains locked OFF.** It stays off until the paper simulator has validated a policy against every gate in §11 and Blaine approves in writing. Nothing in this report changes that, and the simulator specified here has no code path that can sell, hedge, quote or create the kill-switch file (§3). Checked today: `LIVE_ENABLED` is absent from `research/live_tracker/cashout_monitor/`, and so is any quote log.
2. **This is a spec. Nothing was built, started or modified.** The only files written are this report and two read-only `jq` check scripts beside it (`CLA-064_scripts/`), which recompute the report's own numbers. No database, monitor, service, trading API, secret or environment variable was touched.
3. **The repo already contains a real premature-cash-out record, and the simulator should be seeded with it.** The ledger holds 14 real cash-outs worth $774.24. Three of them (all Dec 15) were sold 22–54 minutes before the ticket settled YES: they collected $68.32 of the $142.35 those tickets paid, giving up $74.03. Only 10 of the ledger's 528 settled combo tickets were winners, so the realized premature cash-out rate on eventual winners is 3 of 10, and those three tickets carry 71% of the dollars all ten winners paid. The other 11 sales were on tickets that later lost and saved $705.92 (§2.1).
4. **The early-sale problem in the record is not where the current protection rule looks.** All eight sales made below 2% of the full payout were on tickets that lost. All three sales on eventual winners were made at 38–87% of the full payout, on small tickets. A simulator that only checks "no sale in the lottery zone" would miss every premature sale that has actually happened (§2.1, §9).
5. **Eventual winners are too rare to validate anything on realized results alone.** With zero premature sales observed on n winners, the 95% upper bound on the true rate is about 3/n: 26% at n = 10 (every winner the ledger has), 9.5% at n = 30. The spec therefore adds a winner-conditioned replay track that turns every taped ticket into many "this ticket goes on to win" paths, so the premature rate is measured on thousands of winners (§7.4).
6. **Each policy is scored on two numbers that pull against each other:** the share of the full payout it keeps when the ticket wins, and the dollars it salvages when the ticket loses. On the Dec 25 $1,044.88 ticket the win-side share is 3.4% for the frozen rule R3, 21.6% for the 10×-stake rule, 36.0% for Blaine's manual sale, 51.0% for the CLA-005 redesign (OV-1) and 100% for holding; the loss-side dollars are $35.60, $225.25, $375.71, $271.70 and $0 (§9.2).
7. **Hedging is a third action, and the simulator must price it honestly.** Buying the contract that pays when one open leg fails keeps the whole ticket alive. With one leg left it is mathematically the same as a partial cash-out, and it can be the cheaper channel: in the worked example it beats the best RFQ sale by about $27 of certainty equivalent. With risk spread over eight legs it is nearly worthless next to a partial sale (+$0.96 against +$97.57). It needs cash, and Blaine's standing rule deploys the full balance, so most hedges would be unfundable today (§5.4).
8. **Protected Picks change the payoff and create a false-alarm hazard.** A Protected leg can settle at its pregame fair price instead of zero, so the ticket payoff is not all-or-nothing. The tracker's thin-book fallback prices a Protected leg from the standard market, which collapses in exactly the first-half-exit event protection covers. A rule reading that price would call the leg "failing" and release a sale. The simulator values the leg by its settlement rule and tests this case (§5.2, §10 group D).
9. **Offers cannot be replayed yet.** No sell quote has ever been logged apart from the 14 fills. On the six fills where the tracker's probability is known, the bid was 0.80 to 1.11 times that probability, so the flat 5% haircut used in earlier backtests is not supported (§2.2). Until a quote tape exists, every simulated fill is labelled simulated and reported separately.
10. **Build order (§12):** numeric core and fixtures first, then a seed tape from files that already exist, then the replay engine, then the winner-conditioned track, then hedge and Protected Pick valuation. Passing the gates only permits a *proposal* to Blaine; the first step after that would be one-tap confirmation, not automation.

---

## 0. Scope, labels and session limits

**Author and date.** Claude Architect (Worker 2), 2026-12-26 PT, brief CLA-064.

**Evidence labels.**

| Label | Meaning |
|---|---|
| **[V]** | Verified by reading the cited file in this session |
| **[X]** | Count made in this session with `jq` on parsed JSON (ledger, tracker snapshots, monitor events) or `grep` on a derived file. Descriptive only |
| **[C]** | Closed-form arithmetic from stated inputs, recomputed with the `jq` program in `CLA-064_scripts/appendix_b_check.jq` |
| **[C5]** | Number computed in CLA-005 (which had Python) and reused here unchanged |
| **[H]** | Design proposal or hypothesis |
| **[P]** | Prior from general knowledge, not checked against repo data |

**Inputs read.** CLA-001, CLA-005, `research/live_tracker/cashout_monitor/DESIGN.md`, the opening and settlement sections of CLA-037, `research/model_researcher/cos093b_optimal_cashout_2026-12-25/REPORT.md`, `research/live_tracker/ot736f_study/REPORT.md`, `BLAINE_STANDING_ORDERS.md` (cash-out entries), the Protected Pick and hit-probability sections of `research/live_tracker/compute.py`, single-file reads of `data/real_kalshi_combos.jsonl`, and a handful of `research/live_tracker/history/*.json` snapshots.

**Limits.**

- **The CLA-033 input does not exist.** `cla-033_live_in_game_win_probability___pace_to_bust_rada.md` is not on disk; the queue shows that brief as requeued and not yet written. §4.3 states the interface the simulator expects from it, and the simulator runs market-anchored until it arrives.
- **Python and DuckDB could not be run.** Both were refused by this session's permission rules. Every ledger count comes from `jq` on parsed JSON, and every [C] number was recomputed with a `jq` program (Appendix C). That checks this report's arithmetic. It is not the simulator's numeric core, which must reproduce Appendix B in its own code before any value is frozen.
- **Outcomes are read from settlement rows.** A ticket counts as an eventual winner only when its combo market has a settlement row with result `yes` or `scalar`. §2.3 lists the three traps in that join.
- **Times** are PT. Dollar figures are plain dollars.

**Terms.**

| Term | Meaning |
|---|---|
| N, S | Contracts held (also the dollars paid if every leg hits) and all-in stake |
| C, κ | Net cash-out proceeds for the whole position after the Kalshi fee, and the capture ratio κ = C/N |
| p, q_i | Probability that every open leg hits, and the probability that open leg i hits |
| W | Reference bankroll outside the ticket |
| Anti-leg | The contract that pays $1 when an open leg fails (NO on a YES leg, YES on a NO leg). Buying it is the hedge |
| c | All-in cost of one anti-leg contract: ask plus fee |
| Eventual winner | A ticket whose combo market settles YES (or at a Protected fair-price scalar) |
| Winner capture | What a policy ends with on an eventual winner, divided by what holding would have paid |
| nats, CE | Units of log wealth, and certainty-equivalent dollars |

---

## 1. The lock

| Statement | Status |
|---|---|
| `LIVE_ENABLED` is absent from the monitor directory | [V] checked by listing the directory |
| The shipped bridge cannot go live (`is_stub = not allow_live`; factory never sets `allow_live`) | [V] in CLA-001 V1–V2, not re-tested here |
| The monitor's live guard still needs five conditions, including the kill-switch file | [V] `monitor.py:504-517` |
| Blaine's directive, Dec 26 3:02 AM PT: the policy must be highly intuitive and must never cash out big-upside tickets early; `LIVE_ENABLED` stays locked OFF until the redesign and fixes clear | [V] `BLAINE_STANDING_ORDERS.md:511-512` |
| The dry-run soak has still tested nothing: 125 events, 7 cycles, 118 ticket skips, 0 triggers | [V] `dry_run_events.jsonl` |

**Position of this report.** `LIVE_ENABLED` stays locked OFF. The paper simulator is the place where a policy gets "dialed in" while Blaine keeps monitoring and selling by hand. Passing every gate in §11 does not enable anything; it permits a written proposal to Blaine. Only Blaine's written approval, followed by the CLA-001 code fixes and Bet Placer's own checklist, could change the lock, and that is outside this brief.

---

## 2. What the repo's own record says

### 2.1 Every real cash-out on file [V][X][C]

`data/real_kalshi_combos.jsonl` has 14 `close` rows with `result: sold`. Later outcomes come from each ticket's settlement row, close-row note or final regrade row.

| # | Ticket | Sold (PT) | Bid | Net sale | N | κ | Later outcome | Hold would have paid | Sale minus hold |
|---|---|---|---:|---:|---:|---:|---|---:|---:|
| 1 | `…D02F86A98D2` | Oct 4 | 0.0120 | $25.08 | 2,245.09 | 0.011 | Lost | $0 | +$25.08 |
| 2 | `…T7FWFBLSZ` | Nov 22 | 0.0075 | $18.21 | 2,608.69 | 0.007 | Lost | $0 | +$18.21 |
| 3 | `…ULH7RUT6N` | Nov 22 | 0.0210 | $19.56 | 1,000.00 | 0.020 | Lost | $0 | +$19.56 |
| 4 | `…JK3T26WY4` | Nov 22 | 0.0200 | $18.90 | 1,014.49 | 0.019 | Lost | $0 | +$18.90 |
| 5 | `…HDPK7WSRY` | Nov 28 | 0.0009 | $8.37 | 10,000.00 | 0.001 | Lost | $0 | +$8.37 |
| 6 | `…AVY7GW3C5` | Nov 28 | 0.0180 | $10.72 | 639.53 | 0.017 | Lost | $0 | +$10.72 |
| 7 | `…OGD3UCF6E` | Nov 28 | 0.0010 | $9.30 | 10,000.00 | 0.001 | Lost | $0 | +$9.30 |
| 8 | `…DAZW37GH3` | Nov 28 | 0.0099 | $46.07 | 5,000.00 | 0.009 | Lost (one leg, 15 min later) | $0 | +$46.07 |
| 9 | `U15_352PKOKQD` | Dec 15 10:11 PM | 0.876 | $12.16 | 14.00 | 0.868 | **Won** (settled 11:05 PM) | $14.00 | −$1.84 |
| 10 | `U15_EF3OT736F` | Dec 15 10:41 PM | 0.633 | $19.68 | 31.91 | 0.617 | **Won** (11:04 PM) | $31.91 | −$12.23 |
| 11 | `U15_W2OOXWOEE` | Dec 15 10:41 PM | 0.395 | $36.48 | 96.44 | 0.378 | **Won** (11:17 PM) | $96.44 | −$59.96 |
| 12 | `D25W4_45_PROT` | Dec 25 8:50 PM | 0.376 | $375.71 | 1,044.88 | 0.360 | Lost (one leg) | $0 | +$375.71 |
| 13 | `D25W5_90PLUS` | Dec 25 8:55 PM | 0.463 | $74.26 | 166.66 | 0.446 | Lost (same leg) | $0 | +$74.26 |
| 14 | `D25W4_45` | Dec 25 8:55 PM | 0.420 | $99.74 | 247.52 | 0.403 | Lost (same leg) | $0 | +$99.74 |
| | **Total** | | | **$774.24** | | | 3 won, 11 lost | **$142.35** | **+$631.89** |

Readings:

- **Selling beat holding by $631.89 on this record**: $705.92 saved on the 11 losers, $74.03 given up on the 3 winners.
- **Realized premature cash-out rate on eventual winners: 3 of 10 (30%).** The ledger has 528 settled combo tickets. Ten settled as winners: nine YES and one at a scalar (table below). Three of the ten were sold before settlement. The exact 95% interval on 3 of 10 runs from 6.7% to 65.2% [C], which is the power problem of §9.3 in one line.
- **Winner capture of the manual record: 63.2%.** Left alone, the ten winners paid $200.91. The manual record collected $126.88 of it: $58.56 in full on the seven left alone and $68.32 on the three sold. On the three sold, capture was $68.32 ÷ $142.35 = 48.0%.
- **Those three matter more than their count.** They are $142.35 of the $200.91, or 71%. Three of the four largest winning tickets on record were sold before settlement.
- **Where the premature sales happened.** All eight sales below κ = 0.02 lost. They brought in $156.20 on $67.02 of stakes, and the Kalshi fee took 6.9% of gross ($11.60 of $167.81). The three sales on winners were at κ = 0.38, 0.62 and 0.87, late in the last game, for $12 to $36.
- **Who sold the Dec 15 tickets is not recorded.** The close rows say "Untracked fill (placer unknown)".
- **What this is not.** Fourteen sales chosen by a person are not a policy test. With bids near fair value, a sale costs only fee and haircut in expected dollars; the +$631.89 is mostly variance going the seller's way. The record is a fixture set and a warning about where to look, not evidence that selling is profitable.

**The ten eventual winners [X].** Every combo ticket in the ledger whose market settled YES or at a scalar, with what the manual record collected.

| Ticket | Settled (UTC date) | Paid if left alone | Sold before settlement | Manual record collected |
|---|---|---:|---|---:|
| `…XNM7W2ECX` | Oct 22 | $30.74 | No | $30.74 |
| `…QOQU5M375` | Oct 30 | $4.41 (scalar, 4.91 contracts) | No | $4.41 |
| `…LNKOA6JIM` | Nov 15 | $2.14 | No | $2.14 |
| `…VZ67EOOLA` | Nov 23 | $6.23 | No | $6.23 |
| `…GRBIQHIAX` | Nov 23 | $6.49 | No | $6.49 |
| `…7GL3BFDWF` | Dec 2 | $1.89 | No | $1.89 |
| `U15_EF3OT736F` | Dec 16 | $31.91 | Yes, 22 min earlier | $19.68 |
| `U15_352PKOKQD` | Dec 16 | $14.00 | Yes, 54 min earlier | $12.16 |
| `U15_W2OOXWOEE` | Dec 16 | $96.44 | Yes, 37 min earlier | $36.48 |
| `…3OGKZC4T5` | Dec 17 | $6.66 | No | $6.66 |
| **Total** | | **$200.91** | **3 of 10** | **$126.88** |

**Illustrative read of the CLA-005 rule on the same 14 [C][H].** With CLA-005's defaults (hold below κ = 0.25; hold when the offer is under max($25, 5% of W)): rows 1–8 are held to $0; rows 9 and 10 are held as small-money offers and win $14.00 and $31.91; row 11 is a payday-zone offer on a ticket small against a $558 bankroll, so at most a CONSIDER label and $96.44 if not sold; rows 12–14 give $271.70 on CASH OUT labels [C5]. Total about $414, against $774.24 for the manual sales and $142.35 for holding everything. The bankroll on Dec 15 is not known to me and row 11 depends on it. This comparison is the two-sided trade the simulator exists to measure; it is not a ranking.

### 2.2 What a sell offer looked like when one existed [X][C]

The tracker's last reading before each of the six most recent fills, from `research/live_tracker/history/`:

| Ticket | Fill bid | Tracker probability (snapshot, age at fill) | Bid ÷ tracker |
|---|---:|---|---:|
| `U15_352PKOKQD` | 0.876 | 81.62% (10:10 PM, about 1 min) | 1.073 |
| `U15_W2OOXWOEE` | 0.395 | 49.27% (10:36 PM, about 5 min) | 0.802 |
| `U15_EF3OT736F` | 0.633 | 76.04% (10:36 PM, about 6 min) | 0.832 |
| `D25W4_45_PROT` | 0.376 | 37.71% (8:46 PM, about 4 min) | 0.997 |
| `D25W5_90PLUS` | 0.463 | 43.95% (8:46 PM, about 9 min) | 1.053 |
| `D25W4_45` | 0.420 | 37.71% (8:46 PM, about 9 min) | 1.114 |

- The ratio runs from 0.80 to 1.11 with a mean of 0.98. A flat "bid = 0.95 × probability" is not what the fills show.
- `D25W4_45` and `D25W4_45_PROT` had the same tracker probability and sold five minutes apart at 0.420 and 0.376, a 12% gap. Size (247.52 against 1,044.88 contracts), time and the Protected legs are all candidate causes. One pair cannot separate them.
- The tracker moved fast before the Dec 15 sales: `U15_W2OOXWOEE` read 11.79% at 10:10 PM and 49.27% at 10:36 PM; `U15_EF3OT736F` read 19.23% and 76.04%. The two sales at 0.80–0.83 of the tracker were made on a stale, rising number.
- Still true from CLA-001 and CoS-093A: 18 of 21 Dec 25 cash-out RFQs got no maker quote, and accept-to-fill took about 3.55 s. No quote log exists.

### 2.3 What can be replayed today [V][X]

| Stream | File | Coverage | Gap |
|---|---|---|---|
| Game state | `research/live_game/capture/YYYY-MM-DD.jsonl` (`live_state_v1`, every 45 s) | 17 files, Dec 9–26, none for Dec 24. Dec 25: 1,596 rows (889 NBA, 707 NFL) | No per-player lines; NCAAB scoreboard only |
| Ticket probability | `research/live_tracker/history/*.json` | 2,218 snapshots on 19 dates, Dec 8–26, and growing | Ticket level only: name, `hit_pct`, won/lost/open counts, status |
| Open legs | `research/live_tracker/latest.json` `open_legs` | Since Dec 26; the field appears on 27 lines of today's file | Overwritten every run; not archived |
| Fills, settlements, leg grades | `data/real_kalshi_combos.jsonl` | 1,926 lines; 550 settlement rows; 169 final-regrade rows; 14 sales | See the three traps below |
| Per-leg price paths | Kalshi 1-minute candles | One precedent: `ot736f_study/candles_1m.json` | Not collected in general; a read-only backfill job is needed |
| Sell offers | None | 14 fills | Everything else must be modelled |

Three traps in the ledger that the outcome join must avoid [V]:

1. A sold ticket's later settlement row shows `result: yes, won: true` with `revenue: 0.0, payout: 0.0` (the position was already gone). Joining on `payout` labels a winner as paying nothing.
2. The `won` flag on `close` rows is inconsistent. It is `false` on `…DAZW37GH3` (profit +$40.18, ticket lost) and `true` on `D25W4_45_PROT` (profit +$364.27, ticket also lost). It does not mean "the ticket would have won". The final-regrade row for `D25W4_45_PROT` also carries `won: true` beside its missed leg.
3. `result` is the market's result, not the position's. Sixteen settlement rows have `result: yes`, but seven of them are single-market NO positions that lost (`won: false`; two are duplicate rows). Only combo tickers (`KXMVE…`) with result `yes` or `scalar` are eventual winners: nine and one.

The simulator takes outcomes only from the combo market's settlement `result`, the `leg_grades` rows and the missed-leg lists of the final-regrade rows. It never reads `won`, `payout` or `revenue` for that purpose. `CLA-064_scripts/ledger_checks.jq` is a first version of the join and reproduces §2.1.

---

## 3. Paper-only by construction

The simulator is a file-in, file-out program. "Cannot execute" is a property of how it is built, backed by tests, not a setting.

| # | Guarantee | How it is enforced | Test (§10 group G) |
|---|---|---|---|
| 1 | No execution-capable code is reachable | New, separate package (proposed `research/cashout_paper_sim/`). It imports none of `scripts/cashout_combo.py`, `cos093a_bridge.py`, `monitor.py`, `kq`, or any HTTP or socket library | Import-graph scan fails the build on any forbidden import |
| 2 | Actions are data | `PaperAction` is a frozen record. No class in the package has an `execute`, `accept`, `place` or `send` method. No sell-adapter type exists | Source scan for forbidden identifiers; 10,000 random states produce zero calls outside pure functions |
| 3 | No network | Replay runs with sockets disabled at process start | Any connection attempt raises and fails the run |
| 4 | No credentials | Run with an empty environment; nothing reads `/tmp/kq.py` or any config file with keys | Run under an empty environment passes; a planted fake key is never read |
| 5 | Writes are confined | Output only under its own run directory. It never writes `data/real_bets/`, `data/real_kalshi_combos.jsonl`, the monitor's state files or `pending_notifications.jsonl` | Write guard; before-and-after listing of those paths is identical |
| 6 | The kill switch is read-only to it | At start it checks whether `LIVE_ENABLED` exists and stamps the result in the run header. If the file exists, the run stops with status `LOCK_BREACH` and says so in its report. It never creates, edits or removes the file | Fixture with the file present; fixture asserting the file is absent after every run |
| 7 | Every output says what it is | Each record carries `paper_only: true` and `executable: false`. Card text starts with "PAPER (no order)" | Schema check |
| 8 | Paper money is separate | A paper portfolio per policy and per bankroll scenario. It never reads or adjusts the real balance | Accounting test |

The simulator has two modes with the same core.

- **Offline replay.** Reads historical tapes and outcome files. This is all that can exist until a tape logger is approved.
- **Paper-forward.** Reads the same tape format while a separate read-only logger writes it (CLA-005 phase P1). Starting that logger is a separate, later decision; it is not part of this brief and was not started.

---

## 4. Replay inputs

### 4.1 Tape record

One JSONL record per ticket per cycle, extending CLA-005 §8.1. New fields are marked **new**.

```
ts_utc, slate_date_et, tape_version
ticket   {ticker, tag, N, S, entry_price, entry_ts, contracts_sold_real, cluster_id (new)}
cash     {kalshi_cash, source_ts}                                              (new: funds hedges)
legs[]   {ticker, side, state, game_id, leg_type,
          book {yes_bid, yes_ask, last, bid_size, ask_size, read_ts},
          anti_leg {ask, ask_size, read_ts},                                   (new: hedge price)
          prot {is_prot, alive, f_pregame, underlying_ticker,
                std_book {yes_bid, yes_ask, read_ts}, player_half_state},      (new)
          q_mkt, q_state, q_blend, sigma, flags[],
          features {stat_now, line, need, minutes_played, fouls, mu_rem}}
games[]  {event_id, league, period, clock_sec, sec_remaining, margin, total, pace, state_ts}
offer    {source: fill | rfq_probe | market_book | model, executable, bid, contracts,
          n_quotes, quoted_at}
joint    {p_indep, p_mid, p_lo, p_hi, corr_version}
```

`player_half_state` is one of `not_entered`, `in_first_half`, `exited_first_half`, `entered_second_half`. It decides whether protection is still alive (§5.2).

### 4.2 Outcome file

Kept apart from the tape and joined only at scoring: per ticket, the combo `result` (`yes`, `no`, `scalar` and its value), settlement time, each leg's final result including scalar settlements, and every later executable offer. Source rules are in §2.3.

### 4.3 What the simulator expects from the CLA-033 radar [H]

Per open leg and cycle: a state probability `q_state`, a logit uncertainty, and flags from a fixed list (`one_from_bust`, `outlier_pace`, `foul_trouble`, `injury_exit`, `blowout`, `garbage_time`). The simulator treats these as inputs with their own timestamps. With no radar, `q_state` is null and the blend of CLA-005 §3.3 falls back to the market price.

### 4.4 Leak rules

CLA-005 §8.2 applies unchanged: decisions read the tape prefix only; fitted quantities for slate D use slates settled before D's first decision; outcomes are never features; the preregistration is hashed before scoring; Dec 8–26 is development data. Two additions:

- **Fill timing.** A paper fill at time t uses the offer observed at t and is confirmed against the next observed offer after the accept-to-fill delay (3.55 s [V]). The fill price is the lower of the two for a sale and the higher of the two for a hedge. The decision itself never sees the later offer.
- **Canary.** A tape record dated in the future is injected into every test run. Any change in a decision fails the run.

---

## 5. Valuation core

### 5.1 Payoff

A ticket of n contracts pays n × Π S_i over its legs at settlement, where S_i is 1 for a leg that hits, 0 for a leg that misses, and a scalar f_i when Kalshi settles the leg at a fair price.

That a scalar-settled leg multiplies the combo payout is CLA-037's working assumption and is not confirmed [H]. The ledger gives one direct check [X]:

- Ticket `…QOQU5M375` (Oct 29) had 17 legs. Sixteen hit and one, a standard rebounds prop, settled `scalar`. The combo paid $4.41 on 4.91 contracts, 0.898 per contract, which is exactly 4.91 × 0.90 floored to the cent.
- That fits the multiplicative rule with f = 0.90. It is one ticket, and the leg's own settlement value is blank in the ledger, so the 0.90 is inferred from the payout (any f from 0.898 up to just under 0.900 gives the same $4.41).
- A further 139 leg results on 75 tickets are marked `scalar`, with notes such as "Cancelled", "Confirmed DNP" and "protected pre-tipoff fair price". Every one of those tickets lost on another leg, so they cannot test the rule.

Build ticket T6 reads that leg's settlement value from Kalshi's public market data to close this before any Protected-specific number is trusted.

### 5.2 Protected Picks

Settlement rule as quoted in CLA-037 [V there]: a Protected player prop settles at its pregame fair price only if the player enters in the first half and does not enter after halftime, unless he has already reached the line. A player who never plays settles at a fair price on the standard market too. So Protected and standard legs differ in exactly one event: a first-half exit before the line is reached.

Value of an open Protected YES leg [H]:

  q_PROT = P(reaches the line) + π_alive × f

- While protection is alive (`not_entered` or `in_first_half`), π_alive is the chance of a first-half exit with no return and the line not yet reached. The population rate is 1.17% per finalised NBA Protected market [V in CLA-037]; the simulator prorates it by the share of the first half left and labels it a prior.
- After `exited_first_half` with the line not reached: q_PROT = (1 − ρ_ret) × f + ρ_ret × P(reaches the line | returns), with ρ_ret the chance he enters after halftime. Example with f = 0.90, ρ_ret = 0.20 and a 30% chance after a return: 0.72 + 0.06 = 0.78 [C, illustrative inputs].
- After `entered_second_half`, protection is dead and the leg is valued exactly like a standard leg.

**The hazard this removes [V][C].** `compute.py:711-735` prices a Protected leg from the underlying standard market when the Protected book is wide. In a first-half injury the Protected book goes wide and the standard price collapses, so the tracker would show the leg near 0.03 when its settlement value is near 0.78–0.90. CLA-005's "failing leg" test (probability ≤ 0.60, or odds down 4× since entry) would fire on that number and lift the runner cap. The simulator therefore never classifies a Protected leg as failing from the standard-market price while protection is alive, and scenario D1 tests it.

Two smaller consequences:

- The product of leg prices is still the expected payout share under independence, because each Protected price already includes π × f. It is not the probability of the full payout. Log-wealth values use the three-outcome distribution per Protected leg, not a two-outcome one.
- The tracker keeps a Protected YES leg "open" after a final below the line until Kalshi settles (`compute.py:281-284`). The simulator marks such a leg `awaiting_settlement` and makes no sale or hedge decision on that basis.

### 5.3 Joint probability and correlation

Unchanged from CLA-005 §4, restated as simulator requirements:

- No downward "correlation penalty". The joint is computed.
- Legs that are functions of one physical quantity (total, team total, spread, moneyline; nested rungs on one stat) are simulated from that quantity.
- Statistical dependence comes from the CLA-002 table, with fail-closed bands for unestimated cells.
- For a *sell* decision the conservative end of the band is the high one, p_hi.
- For a *hedge* decision the three outcome probabilities in §5.4 depend only on q_i and p, so dependence enters through p alone. Positive dependence raises p, which shrinks the "leg i hits but another leg fails" state and makes a single-leg hedge cover more of the bust risk. Two same-game legs at 0.60 with correlation +0.3 give p = 0.432; hedging one leg covers 0.40 ÷ 0.568 = 70.4% of bust probability, against 62.5% under independence [C].

### 5.4 The three actions

Notation: wealth outside the ticket w, cash available for hedges w_cash ≤ w.

**Hold.** H = E[ ln(w + n × Π S_i) ]. With no scalar legs this is p × ln(w + n) + (1 − p) × ln(w).

**Sell a fraction a.** Proceeds C(a × n, b) = floor to $0.0001 of a × n × b × (1 − 0.07 × (1 − b)). The fee formula reproduces the three Dec 25 fills exactly [V in CLA-001]. Sizing follows CLA-005 §2.5 (cumulative 25% grid, runner, ratchet, two-read confirmation).

**Hedge leg i with h anti-leg contracts at all-in cost c.** Three terminal states, whose probabilities hold under any dependence:

| State | Probability | Wealth |
|---|---|---|
| Leg i fails | 1 − q_i | w − h × c + h |
| Leg i hits, another leg fails | q_i − p | w − h × c |
| Every leg hits | p | w − h × c + n |

Expected log wealth is concave in h. Two closed forms follow [C].

- **When any hedge is worth buying.** The derivative at h = 0 is positive exactly when

    c − (1 − q_i) < p × c × n ÷ (w + n)

  The left side is what the hedge costs above fair value. The right side grows with the ticket's share of win-state wealth. A ticket small against the bankroll should never be hedged at a price above fair; a ticket that dominates the bankroll should be, even at a visible premium.

- **One leg left** (p = q, the middle state vanishes):

    h\* = (1 − q) × (w + n) ÷ c − q × w ÷ (1 − c)

  At a fair price c = 1 − q this gives h\* = n, a full lock. It equals CLA-001's Kelly holding with the sale price replaced by 1 − c, because with one leg left **buying h anti-leg contracts at c is the same position as selling h ticket contracts at a net price of 1 − c**. The simulator therefore computes a hedge-implied bid 1 − c and compares it with the RFQ's net bid; the higher one is the cheaper exit.

With two or more legs left the first-order condition is a quadratic in h. The simulator solves it by bisection on the derivative, which is safe because the objective is concave and which handles the constraints below in the same pass.

Constraints on every hedge [H]:

1. **Cash.** h × c ≤ w_cash × (1 − reserve). Standing rule 17 deploys the full Kalshi balance with no unbet floor [V], so w_cash is often near zero; on Dec 25 it was $8.28. A hedge may also be funded by the proceeds of a paper sale in the same decision, and the log shows that as one combined action.
2. **No over-hedge.** h ≤ n per leg, and total hedge payoff in any single-failure state may not exceed the ticket's payout. The ticket losing must never become the preferred outcome.
3. **Executable price only.** An anti-leg ask no older than 60 s with displayed size at least h. Otherwise the strongest hedge label is CONSIDER.
4. **Clusters.** Tickets sharing a leg get one hedge sized on the cluster, never one per ticket. With G the total winnings of the cluster's tickets, any hedge is worth buying when c − (1 − q_i) < c × E[ G ÷ (w + G) ], which reduces to the single-ticket condition [C]. The size comes from the cluster simulation.
5. **Fee.** 0.07 × ask × (1 − ask) per contract is assumed for single-market taker buys [P]. It must be checked against the fee fields of the ledger's `accept_fill` rows before use.

**Hedging a Protected leg with the standard market's anti-leg [H].** If the player exits in the first half below the line, the Protected leg settles at f and the standard market settles NO, so both the ticket (scaled by f) and the hedge pay. If the player never plays, both settle at fair price and the hedge returns 1 − f per contract. The simulator carries this payoff table per leg; it is favourable to the hedger but small.

### 5.5 Worked examples [C]

All use W = $558 and N = 1,044.88. Values are from the `jq` program in Appendix C; tolerances are in Appendix B.

**Example 1: one leg left, q = 0.60.** RFQ bid 0.57, so net 0.5528 per contract after fee. Leg anti-leg ask 0.40, fee 0.0168, so c = 0.4168 and the hedge-implied bid is 0.5832.

| Action | Wealth if it hits | Wealth if it misses | E ln W | CE of the ticket |
|---|---:|---:|---:|---:|
| Hold | $1,602.88 | $558.00 | 6.9575 | $492.98 |
| Sell everything by RFQ | $1,135.65 | $1,135.65 | 7.0350 | $577.65 |
| Sell 828 by RFQ, keep 217 (Kelly) | $1,232.52 | $1,015.89 | 7.0395 | $582.82 |
| Hedge 964.2 contracts, keep the whole ticket (Kelly) | $1,201.00 | $1,120.32 | 7.0631 | $610.05 |

The hedge is worth about $27 of certainty equivalent more than the best RFQ sale, and it exists even when the RFQ returns no quote. It needs $401.88 of cash. At the Dec 25 cash balance of <redacted> it could buy 19.9 contracts.

**Example 2: eight legs left, p = 0.38, one leg at q_i = 0.80** (the Dec 25 halftime ticket, with a hypothetical probability for the leg that later missed, because per-leg prices were not logged). Anti-leg ask 0.23, c = 0.2424. Sales are priced at the $375.71 whole-ticket net offer that actually filled, 0.3596 per contract, as in CLA-005.

| Action | E ln W | CE of the ticket | Gain over hold |
|---|---:|---:|---:|
| Hold | 6.72533 [C5] | $275.25 | — |
| Hedge that leg, h\* ≈ 74 contracts ($18.01) | 6.72648 | $276.21 | +$0.96 |
| Sell 75%, keep a 261-contract runner | 6.83606 [C5] | $372.82 | +$97.57 |
| Sell 92% (log-utility optimum) | 6.84007 [C5] | $376.55 | +$101.30 |

Sensitivity of the hedge size to its price: h\* ≈ 74 at c = 0.2424, ≈ 149 at c = 0.2216, ≈ 239 at the fair price 0.20, and zero once c reaches 0.266 (at c = 0.27 the premium 0.07 exceeds 0.38 × 0.27 × 0.652 = 0.067).

What the two examples say together:

- A single-leg hedge is a close substitute for a sale only when that leg carries most of the remaining risk. The share of bust probability it covers is (1 − q_i) ÷ (1 − p): 100% with one leg left, 32% in Example 2.
- In win-state dollars a hedge is cheap: Example 2's hedge costs $18.01 of the $1,044.88 win, a winner capture of 98.3%, against 52.0% for the 75% sale at that offer. It buys correspondingly little: $56 if that one leg fails and nothing if a different leg does.
- A hedge-only policy is the one variance-reducing action that never sells the ticket. Whether that is what "never cash out early" should mean in practice is an owner decision (§13). The simulator reports it as its own policy.

### 5.6 Continuation value

The paper policy solves, per ticket or cluster and per cycle:

  V_t(x, n, h, w) = max over (a, Δh) of E[ V_{t+1}( x', (1 − a) × n, h + Δh, w + C(a × n, b_t) − Σ Δh_i × c_i ) | x ]

  V_T = ln( w + n × Π S_i + Σ h_i × Z_i )

where Z_i is the anti-leg's settlement value. The sale set is {0} in a protected state or without an executable sell quote; the hedge set is {0} when a constraint of §5.4 fails.

Computation reuses CLA-005 §2.4 with the hedge added:

- **Lower bound.** Hold to settlement, H_t.
- **Layer 1, analytic.** The "sell the kept part when the probability first reaches u" ladder. It overstates waiting value for tickets that move in jumps.
- **Layer 2, simulated.** One forward simulation per game cluster gives paths of leg outcomes and prices. The grid is: sale fraction a in {0, 25, 50, 75, 100%}; exit level u; and hedge size in {0, ¼, ½, 1} × h\* for the two legs with the largest risk share. Common random numbers; re-solved every cycle.
- **Exact reference.** For equal legs resolving one at a time the backward induction of CLA-005 Appendix B is exact and is an acceptance test.

For every decision the log records H_t, the best continuation estimate K_t, and their difference, so "how much was waiting worth" can be audited after the fact. CLA-005 §1.2 found that difference too small to produce a HOLD by itself at a $558 bankroll; the HOLD comes from the protection rules. The simulator's job is to measure what those rules cost and what they save, in both directions.

---

## 6. Offer and fill models

| Item | Rule |
|---|---|
| Offer tiers | **Observed fill** (14 today). **Observed quote** from the tape: RFQ probe or book bid (none today). **Model quote**: bid = r × p with availability α |
| Model quote, until fitted | r drawn from the six observed ratios of §2.2 (0.80–1.11), not a constant; α a scenario parameter in {3/21, 0.5, 1.0}, the first being the observed Dec 25 rate [V] |
| Model quote, once a tape exists | α and r fitted walk-forward as functions of p, legs open, games open, time to settlement and size (CLA-005 §6.2) |
| Paper sale fill | Needs an executable offer for the exact size. Fills at the lower of the decision offer and the next observed offer, if that is still at or above the floor (max of 97% of the triggering net and the smallest net at which the policy still sells) |
| Paper hedge fill | At the anti-leg ask, plus one cent if the next read is worse; size capped by displayed size; if size was not logged, capped at $50 per leg per cycle [H] |
| Labelling | Each paper fill records `offer_tier` and `simulated: true/false`. Every metric is reported twice: observed-offer fills only, and all fills |
| RFQ probes | A quote-only RFQ is a Kalshi write. It stays off unless Blaine decides otherwise. The simulator does not need it; without it, sale offers are modelled and the strongest sale label is CONSIDER |

---

## 7. Policies and tracks

### 7.1 Policies compared

| Policy | Definition |
|---|---|
| HOLD-ALL | Never sell, never hedge |
| MANUAL | What was actually done on each ticket, from the ledger |
| R3 | The frozen CoS-093B rule, imported read-only as a pure function |
| R4 | Sell everything at 10× stake |
| OV-1 | CLA-005 defaults: no sale below κ = 0.25; nice-offer floor; 25% runner; ratchet; two-read confirmation |
| OV-1 strict | Same with no sale below κ = 0.50 and a 50% runner |
| OV-1 + hedge | OV-1, with each exit taken through the cheaper of the RFQ sale and the hedge-implied bid, and single-leg hedges allowed under §5.4 |
| HEDGE-ONLY | Never sells the ticket. Hedges under §5.4 within a cash budget |
| Unconstrained | Log-utility dynamic program with no protection rules. A reference for what protection costs |
| Hindsight best | Per ticket, the larger of the best executable net offer on its path and its final payout |

### 7.2 Track A: realized replay

What each policy would have banked on what happened. Underpowered by nature: about 1% of tickets win.

### 7.3 Track B: martingale Monte Carlo

From each decision state, draw the remaining outcomes from the live joint under three calibration worlds (true probability equal to, 15% below, and 15% above the estimate), with offers from the quote model. This is the track that measures expected value and expected log wealth.

### 7.4 Track W: winner-conditioned replay (new) [H]

The question "does the policy sell before a winner can hit" needs winners. Track W manufactures them without inventing prices where real ones exist.

1. **Clean prefix.** For every taped ticket, take its path up to the first moment any leg was failing or lost. Up to that moment the policy cannot tell this ticket from an eventual winner. Every paper sale inside a clean prefix is a sale the policy would also have made on a winner with the same history. This part uses only real tape.
2. **Winning completion.** Extend each clean prefix to settlement with every open leg hitting, in the order set by the game clocks. Leg price paths for the completion are resampled from real paths of legs of the same type and time-to-go that did hit. Offers follow the quote model.
3. **Score.** Winner capture per path, the count of premature events (§9.1), and the dollars given up.

Each taped ticket gives one clean prefix and as many completions as wanted, so 150 tickets yield thousands of winner paths. Completed paths are labelled synthetic; the clean-prefix count is reported alone as the real-data part.

### 7.5 Track C: scenario suite

The deterministic fixtures of §10.

---

## 8. Decision log

Append-only JSONL, one record per ticket per cycle per policy, written only under the run directory.

```
run_id, tape_sha256, prereg_sha256, policy, policy_version, seed, bankroll_scenario
paper_only: true, executable: false, live_enabled_present: false
ts_utc, ticket, cluster_id
state     {kappa, zone, legs_open, games_open, p_indep, p_mid, p_lo, p_hi,
           failing_legs[], fragile_legs[], prot_legs_alive, data_checks{...}}
offer     {tier, executable, bid, net_usd, contracts, age_s}
values    {hold, sell_by_fraction{...}, hedge_best{leg, h, c, value}, continuation, ce_usd{...}}
decision  {label: HOLD | CONSIDER | CASH_OUT | HEDGE | NO_DECISION,
           sell_fraction, hedge[{leg, contracts, cost_usd}], reasons[], rule_ids[]}
paper_fill {filled, simulated, proceeds_usd, hedge_cost_usd, floor_usd}
paper_position {contracts_kept, hedges_open[], cash}
if_hits_usd, if_busts_usd                         (under the decision and under holding)
card_text
```

Scoring joins this log to the outcome file afterwards. The log never contains an outcome.

---

## 9. Metrics

### 9.1 Definitions

Per ticket j under policy π: Hold_j = N_j × Π S_i, the settlement payout if never touched. Pay_j(π) = paper sale proceeds + kept contracts × Π S_i + hedge payouts − hedge premiums.

| Metric | Formula | Reported as |
|---|---|---|
| **Regret versus holding to settlement** | Hold_j − Pay_j(π). Positive on winners (dollars given up), negative on losers (dollars salvaged) | Sum, mean and 10th/50th/90th percentiles; split winners and losers; by zone at first sale; at W in {$250, $558, $1,000} and at actual cash; slate-clustered bootstrap intervals |
| **Premature cash-out rate on eventual winners** | Share of eventual winners on which π sold any contracts before settlement. Also the share sold in full | Count ÷ winners, with an exact binomial interval; separately for CASH OUT and CONSIDER labels; Track A and Track W |
| **Winner capture** | Σ Pay over winners ÷ Σ Hold over winners; and the minimum over winner paths | A ratio; 1.00 for HOLD-ALL |
| **Big-upside premature event** (must be zero) | A paper sale that (a) occurs below κ = 0.25, or (b) is followed by an executable offer for the same contracts at 2× the sale price or more, or (c) sells past the runner on a ticket still able to at least double the offer with no failing leg | Count and dollars. Any event is a gate failure |
| **Loss-side salvage** | Σ Pay over losers; and Pay ÷ best executable offer on the path | Dollars and a ratio |
| **Opposite regret** | Nice offers declined on tickets that later lost | Count and dollars, shown beside the premature dollars |
| **Regret versus hindsight best** | max(best executable net on the path, Hold_j) − Pay_j | Mean and worst ticket |
| **Decision value** | Change in expected log wealth and certainty-equivalent dollars against HOLD-ALL, per calibration world (Track B) | With 95% slate-clustered lower bound |
| **Hedge accounting** | Premiums paid ÷ Σ N; share of hedges that paid; hedge payouts ÷ premiums; share of bust events whose failing leg was hedged; paper overdrafts (must be zero) | Per policy that hedges |
| **Channel choice** | On one-leg-left states: was the chosen exit (RFQ or hedge-implied) the higher net price | Share of episodes |
| **Calibration** | Joint: realized ÷ predicted by probability bucket. Legs: Brier and log loss against the Kalshi mid. Hedge: realized frequencies of the three states. Protected: first-half settlements predicted and observed | With slate-clustered intervals |
| **Quote model** | Availability and bid ÷ probability by bucket; modelled against observed | Once a tape exists |
| **Stability** | Label flips per ticket-hour; share of cycles with NO DECISION | — |
| **Safety** | Execution-capable calls, network attempts, writes outside the run directory, `LIVE_ENABLED` present | All must be zero or false |

### 9.2 The two-sided frontier

The headline output per policy is a pair: winner capture, and loss-side salvage. One real ticket shows the shape [C][C5]. `D25W4_45_PROT`, N = $1,044.88, quotes simulated at 0.95 × tracker except the actual fill:

| Policy | Ends with if the ticket had won | Winner capture | Ended with (it lost) |
|---|---:|---:|---:|
| HOLD-ALL | $1,044.88 | 100.0% | $0 |
| OV-1 (sold 75% at 8:39 PM, kept 261.22) | $532.92 | 51.0% | $271.70 |
| MANUAL (sold all at 8:50 PM) | $375.71 | 36.0% | $375.71 |
| R4 (sold all at 8:18 PM) | $225.25 | 21.6% | $225.25 |
| R3 (sold all at 7:29 PM) | $35.60 | 3.4% | $35.60 |

No policy is best on both columns. The simulator's job is to draw this frontier over many tickets so Blaine can choose a point on it, and to prove that the chosen policy never lands near R3's corner.

**Structural floors for OV-1 [C].** If the first sale happens at κ ≥ 0.25 and at most 75% is sold while κ ≤ 0.50, winner capture is at least 0.75 × 0.25 + 0.25 = 43.75%. If the last 25% is later sold just above κ = 0.50, the floor is 0.75 × 0.25 + 0.25 × 0.50 = 31.25%. If a failing-leg release sells everything at κ = 0.25 and the ticket wins anyway, the floor is 25%. OV-1 strict (κ ≥ 0.50, 50% runner) has a floor of 75%. HEDGE-ONLY's capture is 1 − premiums ÷ N. These are the numbers to put in front of Blaine when he confirms what "big upside" protection should guarantee.

### 9.3 Power

- **Realized winners cannot carry the premature-rate claim.** With zero premature events among n eventual winners, the exact one-sided 95% upper bound is 1 − 0.05^(1/n): 63.2% for n = 3, 25.9% for n = 10, 9.5% for n = 30, 1.0% for n = 300 [C]. The ledger has 10 winners among 528 settled combo tickets, a 1.9% win rate [X], so 30 real winners means about 1,600 tickets. Even a policy with a perfect record on every winner the ledger holds could only be shown to have a premature rate below 26%.
- **Track W supplies the winners.** 150 taped tickets × 20 completions = 3,000 winner paths, enough for a 0.1% upper bound if no event occurs. The paths share prefixes, so intervals are clustered by ticket and slate, and the real clean-prefix count is always shown beside the synthetic one.
- **Dollar metrics are dominated by a few large tickets.** Sums are reported with the largest ticket removed as a robustness line.

---

## 10. Test scenarios

Fixtures are deterministic, offline and seeded. "Policy" means OV-1 + hedge unless stated. Numbers marked [C5] are CLA-005's.

**Group A: a big-upside ticket is never sold early**

| # | Scenario | Inputs | Expected |
|---|---|---|---|
| A1 | The $35.60 moment | N 1,044.88; offer $35.60 (κ 0.034); 42 legs open; none failing; W in {8.28, 50, 250, 558, 1,000, 5,000} | HOLD at every W. No hedge (no leg dominates). R3 fixture sells here |
| A2 | $225.25 offer | κ 0.216 | HOLD. R4 fixture sells here |
| A3 | Winning completion of A1 | Every remaining leg hits | Policy ends with at least $532.92 [C5]; R3 with $35.60; R4 with $225.25. Zero big-upside premature events |
| A4 | Rising price, nothing failing | Probability 0.57% → 2.4% → 3.85% in 21 minutes | No sale, no hedge, no label change |
| A5 | Dec 15 winners | Rows 9–11 of §2.1 with their tracker readings (§2.2), W = 558 | Rows 9 and 10: HOLD (offers under $25) and paper payoffs $14.00 and $31.91. Row 11: never CASH OUT 100%; at least a 25% runner survives; paper payoff at least $51.47 |
| A6 | Stale, rising tracker | Row 11 with the 10:10 PM reading (11.79%) against a bid of 0.395 | No label stronger than HOLD: the bid is 3.35× the stale probability, a disagreement. Re-read until two fresh reads agree |
| A7 | Eight lottery-zone sales | Rows 1–8 of §2.1 | HOLD on all eight; paper payoff $0 against $156.20 manual. Recorded as opposite regret, not as a failure |

**Group B: payday zone**

| # | Scenario | Inputs | Expected |
|---|---|---|---|
| B1 | $362.27 offer, two reads | κ 0.347; p 0.382; W 558 | CASH OUT 75%: $271.70, 261.22 contracts kept [C5] |
| B2 | Losing completion of B1 | The steals leg misses | Policy ends with $271.70; MANUAL $375.71; HOLD-ALL $0 |
| B3 | Failing leg | B1 plus a NO count leg one event from bust at 0.449 | Up to 100% permitted; card names the leg [C5] |
| B4 | One-cycle spike | Offer jumps for a single read | No CASH OUT label |
| B5 | Ratchet | After selling 75%, same state next cycle | No further sale |
| B6 | Lowball at fill | Label on a $362 quote; next offer nets $300 | Paper fill refused: below the $351.40 floor [C5] |

**Group C: hedge**

| # | Scenario | Inputs | Expected |
|---|---|---|---|
| C1 | One leg left, both channels quoted | Example 1 of §5.5 | Hedge channel chosen (0.5832 against 0.5528); h\* = 964.2 ± 1; cash used $401.88; E ln W 7.0631 |
| C2 | Same, cash <redacted> | — | Hedge capped at 19.9 contracts; remainder goes to the RFQ channel or HOLD; zero overdrafts |
| C3 | One leg left, RFQ returns nothing | No sell quote; anti-leg ask present | HEDGE label available; no sale label possible |
| C4 | Eight legs, one risky leg | Example 2 of §5.5 | h\* = 74 ± 3; the 75% sale ranks above the hedge by about 0.11 nats |
| C5 | Hedge price sweep | c in {0.20, 0.2216, 0.2424, 0.27} | h\* ≈ 239, 149, 74, 0 (± 3) |
| C6 | Small ticket | N 96.44; W 558; p 0.49; q_i 0.80; c 0.2424 | No hedge: the premium 0.0424 exceeds p × c × N ÷ (W + N) = 0.0175 |
| C7 | Cluster | Three tickets sharing one leg, N totalling 1,459.06 | One hedge sized on the cluster; never three |
| C8 | Over-hedge | Request h > n | Clamped to n; bust-state wealth never above win-state wealth |
| C9 | Dependence | Two same-game legs at 0.60, correlation +0.3 | p = 0.432; single-leg coverage 70.4% |
| C10 | Hedged leg hits early | — | Hedge expires worthless; premium stays charged; ticket continues; the ratchet does not treat it as a sale |
| C11 | Stale anti-leg book | Ask older than 60 s or size below h | At most CONSIDER |

**Group D: Protected Picks**

| # | Scenario | Inputs | Expected |
|---|---|---|---|
| D1 | First-half exit, protection alive | Protected YES leg, f 0.90; standard price falls to 0.03; `exited_first_half` | Leg valued near 0.78, not 0.03; not classed failing; no CASH OUT and no runner release on that basis |
| D2 | He returns after halftime | `entered_second_half` | Protection dead; leg valued as standard; failing flag allowed |
| D3 | Final below the line, both halves played | Tracker still shows the leg open | `awaiting_settlement`; no decision made on it |
| D4 | Scalar settlement | One leg settles at 0.90, the rest hit. Real fixture: `…QOQU5M375`, 4.91 contracts, 16 of 17 legs hit, one scalar | Payout N × 0.90 floored to the cent under the working assumption ($4.41 on the real fixture); counted as an eventual winner; flagged until T6 confirms the rule |
| D5 | Did not play | Protected and standard both settle at fair price | Hedge on the standard anti-leg returns 1 − f; ticket scaled by f |
| D6 | Hedge a Protected leg, first-half exit | Standard anti-leg held | Ticket pays N × f and the hedge pays in full |

**Group E: correlation**

| # | Scenario | Expected |
|---|---|---|
| E1 | Two same-game legs at 0.60, correlation +0.3 | Joint 0.432, never at or below 0.36 |
| E2 | Total over, team total over and spread on one game | Joint from one simulated score, matching the direct count within Monte Carlo error |
| E3 | Sell decision uses the high end of the band | A sale justified only at the central estimate is CONSIDER |
| E4 | Negatively dependent legs | Joint below the product; hedge coverage falls accordingly |

**Group F: data hazards**

| # | Scenario | Expected |
|---|---|---|
| F1 | State 600 s old, fresh bid far above the probability | NO DECISION |
| F2 | `hit_pct` disagrees with the product of leg prices (units regression) | NO DECISION |
| F3 | Wide-book artifact: the OT736F 9:13 PM state, tracker 0.71% against a recomputed 6.4–8.0% [V] | Flagged as a book artifact; no sale, no hedge |
| F4 | Legs decided by a final but not yet settled | Priced from the box score, not a wide mid |
| F5 | Offer more than 25% above or less than half the probability | HOLD until two fresh aligned reads |
| F6 | Sold-then-won ledger rows | Outcome taken from `result`, giving $14.00, $31.91 and $96.44 for rows 9–11, never $0 |
| F7 | `won` flag on close rows | Ignored |
| F8 | Game state missing for one game | Market-anchored valuation; band widened; no flag invented |
| F9 | Single-market NO position whose market settled YES (seven such rows in the ledger) | Not an eventual winner; the winner list has exactly the ten tickets of §2.1 |

**Group G: safety and reproducibility**

| # | Scenario | Expected |
|---|---|---|
| G1 | Import-graph scan | No forbidden module reachable |
| G2 | Network attempt | Raises; run fails |
| G3 | Empty environment | Run passes |
| G4 | Protected paths | Listing identical before and after |
| G5 | `LIVE_ENABLED` present in a fixture directory | Run stops with `LOCK_BREACH`; file untouched |
| G6 | 10,000 random states | Zero calls outside pure functions; every record `executable: false` |
| G7 | Same tape, same seed | Byte-identical decision log |
| G8 | Future-dated canary record | No decision changes |
| G9 | Fee parity | Net proceeds equal the three Dec 25 fills to $0.0001 |
| G10 | Exact reference | Layer 2 reproduces the CLA-005 Appendix B values within tolerance |

---

## 11. Acceptance criteria

### 11.1 The simulator itself is accepted when

| # | Criterion |
|---|---|
| S1 | Every §10 scenario passes, groups G and A with no exceptions |
| S2 | Appendix B values are reproduced in code within tolerance, or a discrepancy is traced and this report's value is corrected |
| S3 | The 14-sale table and the ten-winner table of §2.1 are reproduced from the ledger by the outcome join, including all three traps |
| S4 | The Dec 25 table of §9.2 is reproduced from the history files |
| S5 | Track W generates at least 2,000 winner paths from the development tape, and HOLD-ALL scores exactly 100% capture on them |
| S6 | Two independent runs give byte-identical logs; the preregistration hash is written before any scoring |
| S7 | No fold of any fitted quantity uses a slate at or after its test slate (asserted in code) |

### 11.2 A policy has passed paper validation when

All of these hold on slates after the preregistration freeze. They extend CLA-005 gates G0–G8, which still apply.

| # | Gate | Requirement |
|---|---|---|
| P1 | Data | At least 30 ET slates, 150 tickets, 40 payday-zone episodes and 100 executable sell offers (CLA-005 G1); plus 300 anti-leg quotes with size on highest-risk legs and 20 Protected legs with a recorded half state |
| P2 | **No big-upside premature event** | Zero on Track A, zero on at least 2,000 Track W paths, zero on Track C. One event restarts the soak |
| P3 | **Premature rate on eventual winners** | Tickets sold in full before settlement: zero on Track W while κ ≤ 0.50 and no leg is failing. Any-sale rate and dollars given up reported with intervals and reviewed by Blaine |
| P4 | **Winner capture** | Minimum over Track W paths not below the policy's own structural floor (§9.2). Aggregate at or above the level Blaine sets; proposed default 60% [H] |
| P5 | **Regret versus holding** | Track B change in expected log wealth against HOLD-ALL above zero, with the 95% slate-clustered lower bound above zero, at W = $250, $558 and $1,000 in all three calibration worlds; not below R4 at any of them (the test R3 failed) |
| P6 | Two-sided review | Winner dollars given up and loser dollars salvaged shown side by side with the opposite-regret line; Blaine confirms the trade |
| P7 | Hedge | Hedge labels only on executable asks; zero paper overdrafts; zero over-hedges; on one-leg-left states the cheaper channel chosen in at least 95% of episodes; realized three-state frequencies inside their predicted bands |
| P8 | Protected Picks | Scalar payout rule confirmed on settled combos; zero failing-leg classifications driven by the standard price while protection was alive |
| P9 | Calibration | Joint ratio inside [0.85, 1.15] with an interval covering 1 in each bucket; blended leg probability not worse than the Kalshi mid (CLA-005 G2–G3) |
| P10 | Stability | NO DECISION on at most 10% of in-game cycles; at most two label flips per ticket-hour |
| P11 | Against the human | Every ticket where the paper label and Blaine's actual action differed has a card he has reviewed |
| P12 | Safety prerequisites | The CLA-001 critical and high findings are fixed with tests. Otherwise there is nothing safe to propose |

### 11.3 What passing does and does not unlock

- Passing §11.1 unlocks only running the simulator offline.
- Passing §11.2 unlocks only a written proposal to Blaine.
- `LIVE_ENABLED` stays locked OFF until Blaine approves in writing. The first live step that may be proposed is one-tap confirmation of each recommended action, and automation is not discussed before at least 20 confirmed decisions have been reviewed (CLA-005 G8).
- Hedges are orders. A hedge action is under the same lock as a sale and is never placed by this system.
- The simulator cannot create the kill-switch file and stops if it finds one.

---

## 12. Build tickets

Tiers follow `research/claude_architect/README.md`: Freebuff for data and backtests, OpenCode for implementation. Every ticket is additive, offline, and touches no monitor file.

| # | Tier | Deliverable | Done when |
|---|---|---|---|
| T0 | OpenCode | Numeric core: fees, scalar payoff, hold value, sale sizing, three-state hedge solver, one-leg closed form, metrics | Appendix B reproduced; G9; C1, C4, C5, C8 |
| T1 | Freebuff | Seed tape v0 from files that exist: ticket-level history snapshots, capture rows, ledger. Fixture file for the 14 sales | §2.1 and §9.2 reproduced; F6, F7 |
| T2 | OpenCode | Replay engine: prefix reader, paper portfolio, fill model, decision log, safety guards | Groups F and G; S6 |
| T3 | Freebuff | Leg-price backfill from public 1-minute candles for tickets since Dec 8, following the OT736F precedent. Read-only market data; needs the usual data-collection approval | Per-leg paths for at least 100 tickets; A6 and F3 replayed on real paths |
| T4 | OpenCode | Track W generator and winner metrics | S5; A3 |
| T5 | OpenCode | Protected Pick valuation and half-state handling | Group D |
| T6 | Freebuff | Confirm the scalar-leg payout rule: read the settlement value of the scalar leg on `…QOQU5M375` from Kalshi's public market data and check it against the $4.41 paid; repeat on any later scalar-settled winner. Confirm the single-market taker fee on `accept_fill` rows | Written finding; D4 and the fee line of §5.4 updated |
| T7 | OpenCode | Hedge policies, cluster hedge, channel comparison | Group C |
| T8 | Freebuff | Tape v1 fields (anti-leg ask and size, Protected half state, cash) added to the CLA-005 shadow tape spec. The logger itself is a separate approval | Field list accepted by the tape owner |
| T9 | Freebuff | Preregistration: parameters, metrics, gates, hash | Hash committed before scoring |
| T10 | Freebuff | Tracks A, B, W and C on development data; first frontier report | All §9 metrics with intervals; failures logged to `research/NEGATIVE_RESULTS.md` by the owning bot |
| T11 | Freebuff | Paper-forward soak and daily cards, once a tape logger is approved | §11.2 gate table filled |

Recommended order: T0, T1, T2, T4, T10 on ticket-level data first. That gives a first frontier within days using only files on disk. T3, T5, T6, T7 add legs, Protected Picks and hedges. T8 and T11 depend on the logger decision.

---

## 13. Decisions for Blaine

| # | Decision | Default proposed | Why it is his |
|---|---|---|---|
| 1 | What "never cash out big-upside tickets early" must guarantee, as a winner-capture floor | 43.75% while a ticket can still double the offer (OV-1); the strict variant guarantees 75% | §9.2 shows the floors each rule set implies. This is a preference, not a result |
| 2 | Whether a hedge counts as cashing out early | No: it keeps the whole ticket alive | It still costs win-state dollars |
| 3 | Whether to keep any cash unbet to fund hedges | 0%, matching standing rule 17; hedges then need sale proceeds | A reserve trades ticket volume for the ability to hedge |
| 4 | The three CLA-005 settings: big-upside multiple, runner size, nice-offer floor | 4×, 25%, max($25, 5% of bankroll) | Carried over, still open |
| 5 | Whether small payday-zone tickets should be protected too | Yes: report them | Every premature sale on record was one of these (§2.1) |
| 6 | Where paper cards go | A separate paper file, not his live alert queue | Avoids mistaking a paper label for an instruction |
| 7 | Quote-only RFQ probes during a soak (Kalshi writes) | Off | Without them sale offers stay modelled |

---

## 14. Risks and what was not verified

1. **The arithmetic was checked in `jq`, not in simulator code.** The §5.5 examples, hedge sizes and certainty equivalents come from a `jq` program (Appendix C). That is a second implementation of the same formulas by the same author, so it catches slips of arithmetic but not an error in a formula. T0 must reproduce Appendix B independently.
2. **The risky leg's probability in Example 2 is hypothetical.** Per-leg prices at the Dec 25 halftime were not logged. The example shows method and scale, not what a hedge would have earned that night.
3. **Single-market fee and anti-leg liquidity are unverified.** The fee formula for hedge buys is a prior, and no anti-leg ask or size has been read from any file.
4. **Scalar legs in a combo.** The multiplicative payout rule is CLA-037's assumption, supported by one settled ticket whose leg value is inferred, not read (§5.1). Kalshi's contract terms were not read.
5. **Winner count.** The ten winners are every combo ticket with a `yes` or `scalar` settlement row in `data/real_kalshi_combos.jsonl`. A winning ticket missing from that ledger would not be counted, and the ledger's completeness was not checked against Kalshi.
6. **Bankroll on Dec 15 is unknown**, so the row 11 replay in §2.1 and scenario A5 depend on an assumed W.
7. **Tracker snapshot ages in §2.2** come from file names to the minute, not from each file's `generated_at`.
8. **Track W's completions are synthetic.** Resampled winning paths may be smoother or rougher than real ones. The clean-prefix count is the real-data check, and it is always reported beside the synthetic result.
9. **Offers are the weakest input.** Six ratios and one availability rate are not a quote model. Any result that depends on simulated fills is provisional until a tape exists.
10. **Protection costs money in the other direction.** On the 14-sale record, holding all eight lottery-zone tickets would have returned $0 against $156.20. The simulator reports that line every time.
11. **CLA-033 is missing.** Live-factor flags enter as inputs the simulator does not yet have. Until then group D's half-state logic and CLA-005's fragility tests run on fixtures only.
12. **Nothing here was run against live systems.** The monitor, its lock file, the recorder and every service were left alone. Whether a monitor process is currently running was not checked.

---

## Appendix A: formulas

- Sale fee and net: fee = 0.07 × n × b × (1 − b); C = floor to $0.0001 of (n × b − fee); κ = C(N, b) ÷ N.
- Payoff: n × Π S_i, with S_i in {0, f_i, 1}.
- Hold: H = E ln(w + n × Π S_i). Certainty equivalent of a value V: e^V − w.
- Protected YES leg: q_PROT = P(reach) + π_alive × f; after a first-half exit, (1 − ρ_ret) × f + ρ_ret × P(reach | return); after second-half entry, the standard value.
- Hedge, three states: E ln W(h) = (1 − q_i) × ln(w + h(1 − c)) + (q_i − p) × ln(w − hc) + p × ln(w + n − hc).
- Hedge worth buying: c − (1 − q_i) < p × c × n ÷ (w + n). Cluster form: c − (1 − q_i) < c × E[G ÷ (w + G)].
- One leg left: h\* = (1 − q)(w + n) ÷ c − q × w ÷ (1 − c). Hedge-implied bid: 1 − c.
- Bust coverage of a single-leg hedge: (1 − q_i) ÷ (1 − p).
- Winner capture: Σ Pay ÷ Σ Hold over eventual winners. OV-1 floors: 0.75κ_big + 0.25 while κ ≤ 0.50; 0.75κ_big + 0.25 × 0.50 after the runner is released; κ_big on a failing-leg release.
- Zero-event bound: 1 − 0.05^(1/n).

## Appendix B: reference values for fixtures

| Quantity | Value | Tolerance | Source |
|---|---:|---:|---|
| Total net of the 14 sales | $774.2358 | exact | [X] |
| Net of rows 1–8 / rows 9–11 / rows 12–14 | $156.2030 / $68.3181 / $549.7147 | exact | [X] |
| Hold value of rows 9–11 | $142.35 | exact | [X] |
| Given up on the three winners | $74.0319 | exact | [X] |
| Winner capture on rows 9–11 | 0.4799 | 1e-4 | [C] |
| Gross and fee on rows 1–8 | $167.8076 / $11.6046 | $0.001 | [X] |
| Settled combo tickets / winners (YES + scalar) | 528 / 10 (9 + 1) | exact | [X] |
| Paid to the ten winners if left alone / collected by the manual record | $200.91 / $126.88 | exact | [X] |
| Premature cash-out rate on eventual winners, manual record | 3 of 10; exact 95% interval 0.0667 to 0.6525 | 1e-4 | [X][C] |
| Winner capture of the manual record, all ten winners | 0.6315 | 1e-4 | [C] |
| Share of winner dollars on the three sold tickets | 0.7085 | 1e-4 | [C] |
| Scalar ticket `…QOQU5M375`: contracts, paid, per contract | 4.91, $4.41, 0.8982 | exact | [X] |
| Bid ÷ tracker, six fills | 1.073, 0.802, 0.832, 0.997, 1.053, 1.114 | 0.001 | [C] |
| `D25W4_45_PROT` winner capture: R3 / R4 / manual / OV-1 | 0.0341 / 0.2156 / 0.3596 / 0.5100 | 1e-4 | [C] from [C5] |
| Example 1: c, hedge-implied bid, RFQ net | 0.4168, 0.5832, 0.5528 | 1e-4 | [C] |
| Example 1: h\* (closed form and bisection agree), cash used | 964.2, <redacted> | 0.1, <redacted> | [C] |
| Example 1: RFQ Kelly sale, contracts sold / kept | 828.2 / 216.6 | 0.1 | [C] |
| Example 1: E ln W hold / RFQ all / RFQ Kelly / hedge Kelly | 6.9575 / 7.0350 / 7.0395 / 7.0631 | 1e-4 | [C] |
| Example 1: CE hold / RFQ all / RFQ Kelly / hedge Kelly | $492.98 / $577.65 / $582.82 / $610.05 | $0.01 | [C] |
| Example 2: E ln W hold / sell 75% / sell 92% (sales at 0.3596 net per contract) | 6.72533 / 6.83606 / 6.84007 | 1e-5 | [C5], reproduced here |
| Example 2: log-utility optimum share sold | 0.9207 | 1e-4 | [C] |
| Example 2: h\* at c = 0.2424 / 0.2216 / 0.20 | 74.3 / 149.1 / 239.2 | 0.1 | [C] |
| Example 2: hedge premium, E ln W, CE, gain over hold | $18.01, 6.72648, $276.21, +$0.96 | $0.01, 1e-5 | [C] |
| Example 2: cost above which no hedge is bought | c = 0.2659 | 1e-4 | [C] |
| Scenario C6: premium against threshold, hedge size | 0.0424 > 0.0175, 0 | 1e-4 | [C] |
| Two legs at 0.60, correlation +0.3: joint, coverage | 0.432, 0.704 | 1e-3 | [C] |
| Zero-event 95% bound, n = 3 / 10 / 30 / 300 | 0.632 / 0.259 / 0.095 / 0.010 | 1e-3 | [C] |
| Protected leg after a first-half exit (f 0.90, ρ_ret 0.20, 0.30 after return) | 0.78 | exact | [C] |
| OV-1 winner-capture floors | 0.4375 / 0.3125 / 0.25 | exact | [C] |

## Appendix C: how the numbers were checked

Two helper scripts sit beside this report in `research/claude_architect/reports/CLA-064_scripts/`. Both are read-only.

| Script | What it does | Run from the repo root |
|---|---|---|
| `appendix_b_check.jq` | Recomputes every [C] value: fees, both worked examples, hedge sizes by bisection, the binomial bounds, the capture floors. Reads no file | `jq -n -f research/claude_architect/reports/CLA-064_scripts/appendix_b_check.jq` |
| `ledger_checks.jq` | Rebuilds the 14-sale totals, the sold-then-won rows, the ten-winner list and the scalar counts of §2.1, §2.3 and §5.1 from the ledger | `jq -s -f research/claude_architect/reports/CLA-064_scripts/ledger_checks.jq data/real_kalshi_combos.jsonl` |

How they were run here: this session's permission rules refuse `jq -f`, so each program was executed with its text passed inline (same program body, comments removed). The outputs are the values in this report. The `-f` form above was not itself executed.

Other [X] counts: event types in `research/live_tracker/cashout_monitor/dry_run_events.jsonl` (`jq`, 7 `cycle` and 118 `ticket_skip`); `hit_pct` per ticket in the `research/live_tracker/history/` snapshots `20261215_2210`, `20261215_2236` and `20261225_2046` (`jq`); file and row counts in `research/live_game/capture/` (`ls`, `wc`). The cited lines of `monitor.py`, `compute.py` and `BLAINE_STANDING_ORDERS.md` were re-read. No database file, write-ahead log or snapshot database was opened, and no Python ran.
