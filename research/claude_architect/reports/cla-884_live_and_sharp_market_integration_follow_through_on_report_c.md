# CLA-884 — Live and sharp-market integration: pass 3 on CLA-798 (the 10 AM PT bet-check shadow)

Claude Architect, Worker 8. Written December 30, 2026, 02:28 to about 03:10 AM PT. Research, spec and prototype only.

What I did not do: place bets, send or accept RFQs, touch a Dabble slip, edit production code, restart anything, open any SQLite database, parquet file or the protected app, make a network call, or change git state.

- **Outcomes** come only from graded legs on games dated **Dec 26 or earlier** (filtered by ticker date token, not by `slate_date`).
- **Dec 27–29 fill rows** were read for pre-bet structure only: legs, asks, fill times, start clocks, live score state at the quote, sharp-book and injury labels, stake and payout multiple. No result for those dates was read.
- **Python is refused in this runner.** Every number comes from inline `jq`. The Python in §7 is a specification and has not been executed.
- Personas: Devon built the tests and the gate. Maya red-teamed them (§10).

Scripts, extracts and pass outputs: `research/claude_architect/reports/CLA-884_scripts/` (see its `README.md`).

---

## 1. Summary

CLA-798 built a pre-bet shadow (leg classes, fill efficiency `eff`, dominated rungs, wave ceiling, start guard). It left three things open: the repeated 491.93× / 549.81× multiples, a start guard with no second clock, and no treatment of live legs. Since then 68 new fills have landed (Dec 28 afternoon to Dec 29 night), and 26 of them hold in-play legs. This pass tests the CLA-798 metrics on that new data and wires them to the live, sharp and injury fields the fill rows now carry.

| # | Finding | Evidence | Status |
|---|---|---|---|
| 1 | **The repeated multiples are a price grid, not a payout cap.** Fill multiple = `1 / (p × (1 + 0.07 × (1 − p)))` with the combo price `p` on a $0.0001 grid. Tick 19 pays 491.95×, tick 17 pays 549.81×. 38 fills sit on finer ticks, up to 4,673×. | 171 of 180 fills within a tenth of a tick; fee formula matches 144 of 147 fee rows (§4.1) | Closes CLA-798 finding 4 |
| 2 | The fee alone takes 6.5% of a long ticket's multiple. `eff = fee factor × maker ratio`, where the fee factor is 0.935 for long tickets and the maker ratio is `Π ask / p`. | §4.1 | New decomposition |
| 3 | **Mixing in-play legs into a long ticket costs about 2.7× in multiple.** The 15 D28_EVE tickets (36–91 legs, 17–35 of them in-play) filled at a median eff of **0.196**. The 15 pregame tickets of the same day and length filled at 0.534. 13 of the 15 were under 0.50 ($64.75 of $74.75). | §4.2 | Structural; same-day contrast |
| 4 | Short all-live tickets (8–26 legs, Dec 29) were quoted near ask-fair: median eff 0.91, maker ratio 0.947. But they paid **1.8–9.5×** against labels of 50X–1000X, so the ladder labels mean nothing there. | §4.2 | Structural |
| 5 | **In-play legs ran −3.6 pp against the ask before the holdout** (245 unique legs, 14 games, hit 85.7% at an 89.3 ask, game-clustered t −1.77). The same day's pregame legs ran −0.4 pp (534 legs). `*PROT` YES under 96c in-play: −8.5 pp (50 legs, 5 games, t −2.5). Nearly all of it is one day, Dec 23. | §4.3 | Direction only; not promotable |
| 6 | **Pregame lead time does not matter.** Legs filled 0–14, 15–59, 60–179 and 180+ minutes before tip ran +2.6, +0.1, +0.5 and +2.7 pp against the ask. The start guard protects the phase label, not calibration. Waiting for late injury and goalie reports has no measured cost. | 960 legs, 37 games (§4.3) | Null result, useful |
| 7 | 196 `*PROT` YES leg slots were bought in-play on Dec 28, the class with the worst in-play record. None carried a live probability, and the model behind them was a median of 21 hours old. | §4.4 | Structural flag |
| 8 | **The fill rows carry up to three start clocks and they disagree in two fixed ways.** The pool `start_utc` is exactly 10 minutes after `game_tip_utc` on all 150 legs that carry both (9 NBA games). It is exactly 170 minutes after the Odds API commence time on 23 legs (8 games). It matches the Odds API on the other 1,647 of 1,671. | §4.5 | Closes CLA-798 promotion item 6 (clock error measured) |
| 9 | Sharp-book check on placed game lines: the Kalshi ask was at or below the sharp probability on average (−0.1 to −1.9 pp by day), but 16 of 242 Dec 29 leg slots were bought 5c or more above it. Four tickets carry a sharp-to-ask product under 0.90. | §4.6 | Structural; no outcome test possible yet |
| 10 | Injury labels: every labelled slot placed on Dec 27–29 was "Not listed" or "Active" (2,844 slots). No test of a Questionable or Probable label is possible on placed legs. Labels were 3–4 minutes old at fill, on legs bought a median 9.7 hours before tip. The exposure is after the fill, not before it. | §4.7 | Structural |
| 11 | 11 dominated rungs in 7 of 11 waves on Dec 28–29. Two waves shared 22 in-play legs across all five rungs. | §4.8 | Extends CLA-798 §4.6–4.7 |
| 12 | On the 26 tickets that hold in-play legs ($99.22 staked), expected payout is $43.29 at the ask and **$19.57** with the haircuts. | §4.9 | Shadow estimate; outcomes sealed |

**What this means for winning legs.** Nothing here boosts a leg. Every tested signal is a gate or a re-quote trigger. The gate with the most money behind it is simple: do not put in-play legs on a long ticket, and do not buy `*PROT` YES floors in-play.

**For Blaine to see (I changed nothing).** The Dec 29 fills carry 1,258 NCAAB leg slots on 35 of 47 tickets ($87.63 of $132.30) and 256 player-NO slots on 19 tickets ($51.50). The runbook on disk says no NCAAB legs and no player NO ceilings on real-money tickets unless Blaine changes that directly. Some fill rows record "Blaine requested" as the reason; I cannot verify that from here. The research-only hold of Dec 27, 12:36 PM PT is also still the first line of `CLAUDE.md`, and these fills came after it.

---

## 2. What this pass adds to CLA-798

| CLA-798 item | This pass |
|---|---|
| Finding 4: "491.93× and 549.81× suggest a payout cap" (a lead, not checked) | Resolved as price ticks plus the 7% fee (§4.1) |
| §4.6 eff over 112 fills, pregame only | Re-run on 167 complete fills, split by ticket phase; fee and maker parts separated (§4.2) |
| §4.8 start guard on the pool clock alone; promotion item 6 asked for a second clock and a measured error | Three clocks compared on 1,821 leg slots (§4.5) |
| No live legs in scope | In-play outcome test before the holdout (§4.3); live-leg pricing, state age and model age on Dec 28–29 (§4.4) |
| No sharp or injury fields | Sharp gap and sharp-adjusted eff (§4.6); label age and news window (§4.7) |
| §4.6–4.7 dominated rungs and wave ceilings through the Dec 28 morning | 11 more waves (§4.8) |
| Schema `cla798.v1` | Schema `cla884.v1`, a superset (§8) |

Other reports in this batch that I build on rather than repeat: CLA-871 (injury snapshot lag, the 6-hour label rule, production v2 price band, in-play `*PROT` −9 to −13 pp on 53 legs) and CLA-837 (score-state join). Earlier live and sharp briefs established that steam passes through to the Kalshi mid one for one and that offsets built from it are null. I did not re-test those.

---

## 3. Data, holdout and tooling

- **Fills:** `combo_fill` rows of `data/real_kalshi_combos.jsonl` with a slate date and at least one leg: **185 fills, 9,565 leg slots** (Dec 23: 17 fills, Dec 25: 22, Dec 26: 40, Dec 27: 28, Dec 28: 31, Dec 29: 47). CLA-798 saw 125 rows as of Dec 28, 11:25 AM.
- **Outcomes:** `CLA-798_scripts/legs_pre_holdout.jsonl` joined on ticker and side. A leg gets an outcome only when its ticker date token is `26DEC26` or earlier. Graded slots: 899 (Dec 23), 660 (Dec 25), 1,518 (Dec 26), **0** on Dec 27–29.
- **Unit of analysis:** a unique leg is one (ticker, side, lead bucket). A leg bought both pregame and in-play counts once in each, because those are two prediction times with two asks. Standard errors are clustered by game.
- **Lead:** minutes from fill time to the leg's start time (`start_utc`, else `tip`, else `start_time`). Three time formats appear in the rows and all three are parsed. A negative lead means in-play.
- **Leg classes:** the CLA-798 rules, unchanged.
- **Complete fills** for eff: 167 fills with every ask, a stake and a payout, top-up fills excluded.

---

## 4. Results

### 4.1 Fill multiples sit on a price grid (resolves CLA-798 finding 4)

For every fill with a stake and a payout I solved `p × (1 + 0.07 × (1 − p)) = stake / payout` for the per-contract price `p`.

| Check | Result |
|---|---|
| Fills with stake and payout | 180 |
| `p` within 0.05 of a $0.0001 tick | 161 |
| `p` within 0.10 of a tick | 171 |
| The other 9 | 4 Dec 25 fills off by 0.13–0.43 of a tick; 4 Dec 29 live fills at 0.235–0.542, which sit on a $0.001 grid to within 0.00002; 1 with a stake under $1 |
| Rows with a `fee` field | 147 |
| `fee` = 0.07 × contracts × p × (1 − p) within about 1 cent | 144 |

| Tick (`p` in $0.0001) | Multiple | Fills |
|---|---|---|
| 2 | 4,672.96× | 3 |
| 3 | 3,115.33× | 4 |
| 7 | 1,335.17× | 2 |
| 9 | 1,038.48× | 4 |
| 10 | 934.64× | 4 |
| 16 | 584.17× | 4 |
| 17 | **549.81×** | 5 |
| 18 | 519.27× | 2 |
| 19 | **491.95×** | 4 |

- The two numbers CLA-798 called stalls are ticks 19 and 17. 38 fills sit on ticks 2–18 (the table shows the most used; 31 of them are on ticks 2–16), so there is no cap at either.
- The fee formula is inferred from our own fills. I did not check it against Kalshi's published schedule.
- **Consequences for the ladder:**
  - Near a 1000X label the only prices are 934.6× and 1,038.5×. Near 500X they are 491.95×, 519.27× and 549.81×. A rung target between ticks cannot be met exactly.
  - Two rungs quoted on the same tick pay the same. The one with more legs is strictly worse. Example: D28_EVE_90B_250X (79 legs) and _500X (80 legs) both filled at 49.25×.
  - `eff = fee factor × maker ratio`. The fee factor `1 / (1 + 0.07 × (1 − p))` is 0.935 for any long ticket and 0.966 at a 2× ticket. The maker ratio is `Π ask / p`. A long ticket cannot have an eff above 0.935 unless the maker prices the joint below the ask product.
- An eff above 1 (8 Dec 29 fills including top-ups, all on tickets that are mostly or wholly NCAAB legs, up to 1.60) is not a bargain. It means the maker put the joint below the ask product, which is what wide quotes do: the ask overstates the leg. A mid-based eff is the right fix and is in the schema (§8); I did not compute it here.

### 4.2 Fill efficiency by ticket phase (167 complete fills)

"Mixed" means some legs in-play and some pregame. "All-live" means every leg in-play.

| Period | Phase | Fills | Staked | Median legs | Stake-weighted eff | Median eff | Median maker ratio | eff < 0.50 | $ at eff < 0.50 | EV bound from eff |
|---|---|---|---|---|---|---|---|---|---|---|
| Dec 23–27 | pregame | 92 | $293.92 | 43 | 0.657 | 0.740 | 0.791 | 30 | $88.77 | −$100.81 |
| Dec 23–27 | mixed | 7 | $12.39 | 54 | 0.565 | 0.470 | 0.502 | 5 | $6.30 | −$5.39 |
| Dec 23–27 | all-live | 3 | $4.49 | 38 | 0.614 | 0.605 | 0.646 | 0 | $0 | −$1.74 |
| **Dec 28** | pregame | 15 | $74.35 | 70 | 0.565 | 0.534 | 0.571 | 6 | $29.64 | −$32.38 |
| **Dec 28** | **mixed** | 15 | $74.75 | 65 | **0.289** | **0.196** | **0.210** | 13 | $64.75 | **−$53.18** |
| **Dec 29** | pregame | 24 | $103.41 | 54 | 0.798 | 0.743 | 0.794 | 8 | $22.85 | −$20.84 |
| **Dec 29** | all-live | 11 | $24.48 | 14 | 0.887 | 0.910 | 0.947 | 0 | $0 | −$2.76 |

- **Same-day contrast, Dec 28.** Pregame and mixed tickets have the same stake, about the same length (70 and 65 legs) and the same builder. The mixed tickets got 37% of the maker ratio (0.210 against 0.571). The makers priced the in-play state; our asks did not.
- The Dec 23–27 mixed tickets show the same direction on a small sample (median eff 0.47 against 0.74).
- **Short all-live tickets are priced fairly.** At 8–26 legs the maker ratio is 0.947. Nearly all of the lost multiple is the fee.
- **Label shortfall.** All 25 ladder tickets holding live legs filled under their label. The D28_EVE tickets paid a median 23% of the label. The D29_LIVE and LIVE80 tickets paid a median 2% (1.79× to 9.5× against 50X–1000X).
- The EV bound `(eff − 1) × stake` over Dec 28–29 is **−$109.16 on $276.99** before any leg misses.

### 4.3 Does phase or lead time change the hit rate? (pre-holdout outcomes)

Unique legs with an outcome and an ask, Dec 23–26 fills. Gap = hit − ask. t is clustered by game.

| Lead to tip at fill | Legs | Games | Days | Hit % | Ask % | Gap (pp) | t | Brier (ask) |
|---|---|---|---|---|---|---|---|---|
| **In-play** | 245 | 14 | 2 | 85.7 | 89.3 | **−3.6** | −1.77 | 0.1227 |
| 0–14 min | 47 | 3 | 1 | 93.6 | 91.0 | +2.6 | 0.84 | 0.0583 |
| 15–59 min | 263 | 10 | 3 | 90.1 | 90.0 | +0.1 | 0.05 | 0.0872 |
| 60–179 min | 386 | 23 | 3 | 90.4 | 90.0 | +0.5 | 0.26 | 0.0821 |
| 180+ min | 264 | 20 | 3 | 89.8 | 87.1 | +2.7 | 1.09 | 0.0932 |
| All pregame | 960 | 37 | 3 | 90.3 | 89.2 | +1.1 | 0.77 | 0.0854 |
| Start time missing | 298 | 22 | 2 | 88.3 | 89.2 | −0.9 | −0.59 | 0.0988 |

Same-day control (Dec 23 only): pregame 534 legs, 15 games, −0.4 pp (t −0.22). In-play 244 legs, 13 games, −3.6 pp (t −1.79).

| In-play, by class | Legs | Games | Hit % | Ask % | Gap (pp) | t |
|---|---|---|---|---|---|---|
| `*PROT` YES under 96c | 50 | 5 | 82.0 | 90.5 | **−8.5** | −2.50 |
| Game lines (YES and NO) | 73 | 5 | 79.5 | 86.7 | −7.3 | −1.02 |
| Unprotected player YES | 58 | 12 | 86.2 | 89.2 | −3.0 | −0.77 |
| Player NO | 64 | 9 | 95.3 | 91.4 | +3.9 | 1.53 |
| In-play, ask 90c+ | 121 | 12 | 87.6 | 92.3 | −4.7 | −1.49 |
| In-play, ask under 90c | 124 | 13 | 83.9 | 86.3 | −2.5 | −0.57 |

`*PROT` YES under 96c, pregame only: 0–59 minutes −5.2 pp (59 legs), 60+ minutes −3.7 pp (95 legs). The class is weak at any lead; in-play is worse.

**Reading.**
- Phase is the only timing feature with a visible effect, and it does not reach the t ≥ 3.0 bar. 244 of the 245 in-play legs are from Dec 23. Treat it as direction, consistent with CLA-871's `*PROT` result and with the earlier finding that live legs hit about 85% whatever the ask.
- Inside pregame there is no gradient. The 0–14 minute bucket is 3 games on one day, so it cannot show a late-placement penalty either way, but the 15–59 minute bucket (263 legs, 10 games) is flat at +0.1 pp.
- A walk-forward of a phase haircut is not possible yet: there is one in-play day before the holdout. §4.9 applies a single pooled, shrunk haircut forward as a shadow forecast and scores nothing.

### 4.4 The in-play legs bought on Dec 28–29 (structure only)

| | Dec 28 (D28_EVE waves) | Dec 29 (D29_LIVE, LIVE80, NIGHT) |
|---|---|---|
| Tickets / leg slots / unique legs / games | 15 / 417 / 71 / 8 | 11 / 156 / 94 / 16 |
| Minutes after start at fill (min / median / max) | 17 / 32 / 93 | 26 / 78 / 149 |
| Classes | game NO 184, game YES 37, `*PROT` YES under 96c **166**, `*PROT` YES 96c+ 30 | NCAAB 64, game YES 42, game NO 41, `*PROT` YES 8, player NO 1 |
| Sports | NBA 147, NFL 147, NHL 123 | NCAAB 64, NBA 57, NHL 22, NCAAF 13 |
| Mean ask | 0.924 | 0.907 |
| Slots with a live probability | **0** | 147 |
| Live p against ask, where present | — | 0.950 against 0.905; ask above live p on 17 slots |
| Pregame model p of the same leg | — | under 0.80 on 63 of 142; under 0.50 on 11 |
| Model age at fill (median) | **1,276 min** (186 slots with a model stamp) | 137 min (73 slots) |
| Score-state age at fill | not recorded | median 43 s, p90 111 s, max 112 s; **31 slots over 60 s**, 17 over 90 s |

- **Dec 28:** the builder bought 196 `*PROT` YES slots in-play with no live probability and a 21-hour-old model. That is the class that ran −8.5 pp in-play before the holdout. CLA-871 reports that production's v2 path has a `pregame_only` rule; these tickets did not go through it, or it did not bind. I did not read that code in this pass.
- **Dec 29:** the live path now records a live probability, the score state and its timestamp. The live model sits 4.5 points above the ask on average. Earlier work found the radar and live models overconfident, so I do not read that as edge. 63 legs were under 80% before the game and became 90c legs only through the score. They are score-state bets, not the vetted independent boosters the standing orders describe.
- Three tickets had every leg quoted from a state more than 60 seconds old (D29_LIVE80_1000X at 112 s, D29_LIVE80_50X at 61 s, D29_NIGHT_2 at 111 s).

### 4.5 Start clocks (answers CLA-798 promotion item 6)

| Comparison | Leg slots | Result |
|---|---|---|
| Pool `start_utc` against Odds API `sharp_commence_utc` | 1,671 | equal on 1,647 (98.6%); pool **170 min later** on 23 (8 games, D28_CONV 50X/100X/250X game lines); pool 10 min earlier on 1 |
| Pool `start_utc` against `game_tip_utc` (field new on Dec 29) | 150 | pool **10 min later on all 150** (9 NBA games) |
| `start_source` recorded | 7,961 | `odds_api_commence` on 1,561; blank on 6,400 |
| `phase` tag against the pool clock | 5,289 with a lead (Dec 27–29) | 0 disagreements where a tag exists. The tag comes from that clock, so this confirms nothing |

- The 10-minute offset is systematic. It matches the bet check's OKC@HOU observation (pool 12:40 PM, tip 12:30 PM). A start buffer measured on the pool clock is 10 minutes shorter than it looks on the tip clock.
- The 170-minute offset is the "+3 h" trap from CLA-303 less the same 10 minutes. On Dec 28 it was harmless because those legs were bought 9–12 hours early. The same error near tip would tag a game pregame for its whole first two hours and fifty minutes.
- Pregame leads on the pool clock, Dec 27–29: 21 slots under 15 minutes (all Dec 27, on 8 D27_PROT tickets), 441 slots at 15–29 minutes, 299 at 30–59. Some of the 441 fall under 15 minutes on the tip clock; the rows do not carry enough to say how many.
- **Rule:** use the earliest of the available clocks. Hold any leg whose clocks differ by more than 15 minutes.

### 4.6 Sharp-book probability against the placed ask (game lines, structure only)

`sharp_p` is the de-vigged sharp-book probability from the Odds API feed, stored on the leg at build time. Props never carry it (CLA-871 found 0 of 16,982 `*PROT` rows).

| Slate | Phase | Slots | Unique legs | Mean ask | Mean sharp p | Ask − sharp (pp) | Ask ≥ sharp + 2c | Ask ≥ sharp + 5c | Ask ≤ sharp − 2c | Sharp age (p50 / p90 min) |
|---|---|---|---|---|---|---|---|---|---|---|
| Dec 27 | pregame | 38 | 9 | 0.889 | 0.909 | −1.9 | 1 | 0 | 26 | 19.3 / 19.4 |
| Dec 28 | pregame | 233 | 62 | 0.916 | 0.926 | −1.0 | 30 | 0 | 93 | 0.0 / 0.7 (144 stamped) |
| Dec 28 | in-play | 26 | 7 | 0.910 | 0.933 | −2.2 | 2 | 2 | 8 | **none stamped** |
| Dec 29 | pregame | 242 | 110 | 0.904 | 0.905 | −0.1 | 61 | **16** | 76 | 0.8 / 0.8 (97 stamped) |

- On average the builder bought game lines at or slightly under the sharp probability. That is what a builder ranking on the better of model and market would produce. It is not evidence of edge: earlier briefs found the Kalshi mid already carries the sharp move.
- **Sharp-adjusted eff.** For tickets with at least 5 sharp-priced legs (37 tickets), `r_sharp = Π (sharp p / ask)` has a median of 1.05, a minimum of 0.80 and a maximum of 1.87. Four tickets are under 0.90: D29_OPEN_1000X (0.796, 19 legs), D28_OPEN_50X (0.859), D28_OPEN_100X (0.880) and D29_OPEN_500X (0.891). On those the ask product overstates the game-line part of the joint by 11–20% on the sharp books' view, so `eff × r_sharp` is the tighter ceiling.
- The 26 in-play Dec 28 slots carry a pregame sharp number with no age. A pregame sharp probability on an in-play leg is stale by construction and must not be used.
- No outcome test is possible: only 12 pre-holdout slots carry `sharp_p`.

### 4.7 Injury labels at fill

| Slate | "Not listed" | "Active" | No label | Any other status |
|---|---|---|---|---|
| Dec 27 | 1,420 | 129 | 536 | 0 |
| Dec 28 | 1,056 | 89 | 742 | 0 |
| Dec 29 | 150 | 0 | 2,166 | 0 |

- The builder never placed a player carrying a Questionable, Probable, Doubtful or Out label. A calibration test of those labels on placed legs is therefore impossible. Before the holdout, "Not listed" legs ran +1.3 pp (219 legs, 21 games, t 0.47) and unlabelled legs +0.8 pp (412 legs, t 0.37). No signal in either.
- Dec 29 is the first day a fetch time is stored: the label was **3–4 minutes old at fill** on all 150 slots. Those legs were bought a median **581 minutes** before tip. CLA-871 measured that about half of each day's ESPN status updates land between 1 and 7 PM PT. A label that is fresh at a morning fill says little about the player at tip.
- The exposure to manage is the **news window** from fill to tip. The lead-time result in §4.3 says there is no hit-rate cost to filling later. Together they support the standing order to place after injury checks, and the Dabble rule to wait for the 2:30 PM PT reports on NHL slates.

### 4.8 Waves on Dec 28–29 (extends CLA-798 §4.6–4.7)

| Wave | Rungs | Staked | Unique legs | Legs on every rung | Of those, in-play | Wave ceiling (ask) | Dominated rungs |
|---|---|---|---|---|---|---|---|
| D28_OPEN | 5 | $24.76 | 112 | 83 | 0 | 1.09% | 500X (known) |
| D28_CONV | 5 | $24.81 | 47 | 6 | 0 | 17.4% | — |
| D28_PM | 5 | $24.78 | 103 | 0 | 0 | 100% | — |
| D28_EVE_85 | 5 | $24.88 | 83 | 10 | 5 | 23.2% | 50X and 100X, both by 250X (36 legs, 110.01×) |
| **D28_EVE_90A** | 5 | $24.95 | 128 | 34 | **22** | 8.9% | 500X (83 legs, 55.04×) by 250X (78 legs, 58.47×) |
| **D28_EVE_90B** | 5 | $24.92 | 136 | 25 | **22** | 22.7% | 500X by 250X (same tick, 49.25×) |
| D29_OPEN | 5 | $24.85 | 176 | 0 | 0 | 100% | 50X by 100X; 1000X (58 legs, 135.51×) by 500X (57 legs, 274.93×) |
| D29_PM | 5 | $24.32 | 145 | 13 | 0 | 27.0% | — |
| D29_NBANHL | 5 | $14.73 | 125 | 24 | 0 | 9.9% | — |
| D29_LIVE | 5 | $12.49 | 59 | 1 | 1 | 96.8% | 250X by 100X |
| D29_LIVE80 | 5 | $9.99 | 46 | 0 | 0 | 100% | 250X, 500X and 1000X |

- **11 dominated rungs in 7 of 11 waves** (10 new since CLA-798). With CLA-798's count (D28_OPEN and D28_CONV appear in both), 18 dominated rungs in 12 of 22 waves, Dec 26–29.
- D28_OPEN and D29_OPEN show the builder change that matters: 83 shared legs on Dec 28, none on Dec 29. The wave ceiling went from 1.09% to 100%.
- Two D28_EVE waves put 22 in-play legs on all five rungs. One adverse in-game swing on any of them ends $24.9 of tickets at once. A shared leg should never be in-play.
- In both live waves on Dec 29 the "higher" rungs paid less than the lower ones. LIVE80: 50X paid 9.50×, 250X 7.92×, 500X 5.80×, 1000X 4.85×.

### 4.9 Shadow expected payout on the tickets holding in-play legs

- **Haircut used:** one pooled in-play value, `Σ(hit − ask) / (n + 50)` over the 245 pre-holdout in-play legs = **−3.0 pp**, applied to every in-play leg whatever its class. Pregame legs keep CLA-798's class haircuts (−5.6 pp for `*PROT` YES under 96c, −2.8 pp for NCAAB, zero elsewhere). I did not use the per-class in-play cells: each rests on 5–12 games.
- **Result:** 26 tickets, $99.22 staked. Expected payout **$43.29** at the ask product and **$19.57** with the haircuts.

| Group | Tickets | Staked | EV at the ask (range) | EV with haircuts (range) |
|---|---|---|---|---|
| D28_EVE_85 | 5 | $24.88 | −36% to −81% | −74% to −92% |
| D28_EVE_90A | 5 | $24.95 | −61% to −87% | −94% to −99% |
| D28_EVE_90B | 5 | $24.92 | −71% to −84% | −92% to −98% |
| D29_LIVE | 5 | $12.49 | −7% to −20% | −40% to −62% |
| D29_LIVE80 | 5 | $9.99 | −5% to −24% | −29% to −55% |
| D29_NIGHT_2 | 1 | $2.00 | +2% | −7% |

This is a forecast written before any Dec 27+ result was opened. It is not a hold or sell recommendation. The cash-out lock stays off.

---

## 5. How the bet-check shadow combines with steam, news and in-game state

**Order of checks.** Each step uses only what is known at that moment. All of it is shadow: it logs, it blocks nothing.

| Step | When | Input | Check | Action in shadow |
|---|---|---|---|---|
| 0 | Build | pool leg | CLA-798 class and standing-order vetoes | `REBUILD` list |
| 1 | Build and submit | `start_utc`, `game_tip_utc`, `sharp_commence_utc`, ESPN status if present | `t_start` = earliest clock; `clock_spread_min` = latest − earliest | spread > 15 min → `CLOCK_CONFLICT`, hold the leg |
| 2 | Submit | `t_start`, now | `lead_min`; under 15 on the earliest clock → `START_GUARD`; under 0 or ESPN in-progress → live | sets `phase_eff` |
| 3 | Submit | ticket legs | `MIXED_PHASE` if 0 < live legs < all legs; `LIVE_LONG_TICKET` if all-live and more than 26 legs | block before asking for a quote |
| 4 | Submit, live legs | `live_p`, `quoted_state_at`, class | no live p → `LIVE_NO_LIVE_P`; state older than 60 s → `LIVE_STATE_STALE`; `*PROT` YES → `LIVE_PROT_YES` | block / re-quote / block |
| 5 | Submit, player legs | injury label, fetch time, lead | label older than 30 min inside 3 h of tip (CLA-871's G871 rule) → `NEWS_LABEL_STALE`; lead over 360 min → `NEWS_WINDOW_OPEN` | re-read / log for a T−60 re-check |
| 6 | Submit, game lines | `sharp_p`, `sharp_age_min` | age over 20 min, or any pregame sharp number on a live leg → `SHARP_STALE` (ignore it); ask − sharp ≥ 5c → `SHARP_ASK_RICH` | re-quote or swap the leg |
| 7 | Quote in hand | quoted price `p`, stake | `fm = 1/(p(1+0.07(1−p)))`; `eff = fm × Π ask`; `eff_sharp = eff × r_sharp`; `target_reach = fm / target` | eff < 0.50 → `EFF_BLOCK`; `target_reach` < 0.5 → `TARGET_UNREACHABLE` |
| 8 | Wave | all rungs | `shared_live`; rungs on the same tick; dominated rungs; wave ceiling | drop the longer rung of a same-tick pair; shared live legs → rebuild |
| 9 | After settlement | shadow record + grades | hit − ask by `phase_eff`, lead bucket, flag | post-mortem table; feeds the promotion counts |

**What gates and what boosts.**
- Gates with outcome support, direction only: live legs (−3.6 pp), live `*PROT` YES (−8.5 pp).
- Gates that are arithmetic: `MIXED_PHASE` (eff 0.196 against 0.534), `EFF_BLOCK`, same-tick rungs, `CLOCK_CONFLICT`.
- Re-quote triggers, no outcome support: stale score state, sharp ask-rich, stale label.
- **Boosts: none.** No tested signal raises a leg's hit probability above its mid. A fresh sharp number at or above the ask only clears the leg.

**By priority area in the brief.**
- **Protected star floors.** Buy them pregame only. The in-play record is the worst of any class, and 196 slots went the other way on Dec 28. Pregame, the class is weak under 96c at every lead (−3.7 to −5.2 pp), so the 96c+ rule from earlier briefs still decides more than timing does.
- **Right-tail breakouts.** No new evidence. No player NO ceilings: the standing order holds, and the +3.9 pp in-play player-NO cell (64 legs, one day) does not reopen it.
- **Tail-total and spread boosters.** A booster must be independent and vetted pregame. In-play game lines ran −7.3 pp on 5 games, not separated from zero. 63 of the Dec 29 live legs were under 80% before the game; those are score-state bets. If live boosters are wanted, they need a live probability, a state under 60 s old and their own short ticket.
- **Dabble 16-leg slips.** Always exactly 16 legs, pregame. The lead-time null means waiting for the 2:30 PM PT goalie and injury reports costs no measured hit rate. Steps 1, 2 and 5 apply as a lint; steps 3, 4, 7 and 8 do not (no in-play, no RFQ). The Kalshi haircuts are not validated on Dabble.
- **Combo multiplier efficiency.** Price on ticks. Never mix phases. Keep live tickets short. Read `eff` as fee factor × maker ratio, and use a mid-based eff where quotes are wide.
- **Pre-bet and post-mortem auditing.** Record the clock used, `phase_eff`, state age, label age, sharp gap and tick on every ticket. None of the 185 fill rows records which clock made the phase call.

**Switch-player rule.** When a flagged leg is dropped and the safer rung on that player is at its exposure cap, the builder picks a different player. It never moves to a tighter rung on the same player. The prototype flags; selection stays with the builder.

---

## 6. Feature definitions and thresholds (all shadow)

| Feature | Level | Definition | Threshold | Basis |
|---|---|---|---|---|
| `t_start` | leg | earliest of `start_utc`, `game_tip_utc`, `sharp_commence_utc`, ESPN start | — | §4.5 |
| `clock_spread_min` | leg | latest − earliest of the clocks present | > 15 → `CLOCK_CONFLICT` | 23 of 1,671 slots at 170 min |
| `lead_min` | leg | `floor((t_start − now) / 60)` | < 15 → `START_GUARD`; < 0 → live | CLA-798 §4.8; §4.5 |
| `phase_eff` | leg | live if `lead_min` < 0 or ESPN in-progress; else pregame; unknown if no clock | unknown → hold | §4.3 |
| `state_age_s` | live leg | now − `quoted_state_at` | > 60 → `LIVE_STATE_STALE` | §4.4 (31 of 156) |
| `LIVE_NO_LIVE_P` | live leg | `live_p` missing | block | §4.4 (417 slots) |
| `LIVE_PROT_YES` | live leg | `*PROT` series, YES | block | §4.3 (−8.5 pp, 50 legs) |
| `model_age_min` | leg | now − `model_generated` | report; > 360 on a live leg → warn | §4.4 |
| `inj_age_min`, `news_window_min` | player leg | now − `injury_fetched_at`; `lead_min` | CLA-871 G871 rule; window > 360 → log | §4.7 |
| `sharp_gap` | game line | `side_ask − sharp_p`, only if `sharp_age_min` ≤ 20 and the leg is pregame | ≥ 0.05 → `SHARP_ASK_RICH` | §4.6 (16 of 242) |
| `r_sharp` | ticket | `Π (sharp_p / ask)` over legs with a usable sharp p | report; needs ≥ 5 legs | §4.6 |
| `quote_price`, `tick` | ticket | `p` from the quote; `round(p × 10,000)` | — | §4.1 |
| `fee_factor`, `maker_ratio` | ticket | `1/(1+0.07(1−p))`; `Π ask / p` | report | §4.1 |
| `eff`, `eff_sharp`, `eff_mid` | ticket | `fm × Π ask`; `eff × r_sharp`; `fm × Π mid` | eff < 0.50 → `EFF_BLOCK` | CLA-798; §4.2 |
| `target_reach` | ticket | `fm / target_multiple` | < 0.5 → `TARGET_UNREACHABLE` | §4.2 |
| `ticket_phase` | ticket | pregame / mixed / all_live | mixed → `MIXED_PHASE`; all_live with > 26 legs → `LIVE_LONG_TICKET` | §4.2 |
| `cal_joint_live` | ticket | `Π clip(ask + h)`, h = −0.030 in-play, CLA-798 class value pregame | report | §4.9 |
| `shared_live` | wave | in-play legs on every rung | > 0 → rebuild | §4.8 |
| `same_tick_rungs` | wave | rungs with equal `tick` | keep the one with fewest legs | §4.1, §4.8 |

The 26-leg bound on live tickets is the largest all-live ticket observed with an acceptable eff (0.87). It is an observed range, not a fitted value.

---

## 7. Prototype (Python, **not executed**; saved as `CLA-884_scripts/g884_shadow.py`)

```python
FEE = 0.07
IN_PLAY_H = -0.030            # pooled, shrunk (k=50), 245 legs, Dec 23-26
CLASS_H = {"PROT_YES_SUB96": -0.0559, "NCAAB": -0.0275}   # CLA-798, pregame

def mult_from_price(p):       # fill multiple for a quoted combo price
    return 1.0 / (p * (1.0 + FEE * (1.0 - p)))

def price_from_mult(fm):      # inverse, smaller root
    return (1 + FEE - ((1 + FEE) ** 2 - 4 * FEE / fm) ** 0.5) / (2 * FEE)

def leg_gate(leg, now):       # leg: dict with epoch-second clocks, see schema
    clocks = [c for c in (leg.get("start"), leg.get("tip"), leg.get("sharp_commence"), leg.get("espn_start")) if c]
    flags = []
    if not clocks:
        return {"phase_eff": "unknown", "flags": ["NO_CLOCK"], "lead_min": None}
    t0, spread = min(clocks), (max(clocks) - min(clocks)) / 60
    lead = int((t0 - now) // 60)
    live = lead < 0 or leg.get("espn_in_progress") is True
    if spread > 15: flags.append("CLOCK_CONFLICT")
    if 0 <= lead < 15: flags.append("START_GUARD")
    if live:
        flags.append("LIVE_LEG")
        if leg.get("live_p") is None: flags.append("LIVE_NO_LIVE_P")
        qs = leg.get("quoted_state_at")
        if qs is None or now - qs > 60: flags.append("LIVE_STATE_STALE")
        if leg["cls"].startswith("PROT_YES"): flags.append("LIVE_PROT_YES")
    sp, sa = leg.get("sharp_p"), leg.get("sharp_age_min")
    sharp_ok = sp is not None and sa is not None and sa <= 20 and not live
    if sp is not None and not sharp_ok: flags.append("SHARP_STALE")
    if sharp_ok and leg["ask"] - sp >= 0.05: flags.append("SHARP_ASK_RICH")
    if leg.get("is_player") and lead > 360: flags.append("NEWS_WINDOW_OPEN")
    h = IN_PLAY_H if live else CLASS_H.get(leg["cls"], 0.0)
    return {"phase_eff": "live" if live else "pregame", "lead_min": lead, "clock_spread_min": spread,
            "sharp_ok": sharp_ok, "cal_p": min(0.995, max(0.01, leg["ask"] + h)), "flags": flags}

def ticket_gate(legs, gates, quote_price=None, target=None):
    n, n_live = len(legs), sum(g["phase_eff"] == "live" for g in gates)
    phase = "pregame" if n_live == 0 else ("all_live" if n_live == n else "mixed")
    flags = []
    if phase == "mixed": flags.append("MIXED_PHASE")
    if phase == "all_live" and n > 26: flags.append("LIVE_LONG_TICKET")
    ask_joint = cal_joint = r_sharp = 1.0
    k = 0
    for leg, g in zip(legs, gates):
        ask_joint *= leg["ask"]; cal_joint *= g["cal_p"]
        if g.get("sharp_ok"): r_sharp *= leg["sharp_p"] / leg["ask"]; k += 1
    out = {"ticket_phase": phase, "n_live": n_live, "ask_joint": ask_joint, "cal_joint_live": cal_joint,
           "r_sharp": r_sharp if k >= 5 else None, "flags": flags}
    if quote_price:
        fm = mult_from_price(quote_price)
        eff = fm * ask_joint
        out.update(quote_price=quote_price, tick=round(quote_price * 10000), fill_mult=fm, eff=eff,
                   fee_factor=1 / (1 + FEE * (1 - quote_price)), maker_ratio=ask_joint / quote_price,
                   eff_sharp=eff * r_sharp if k >= 5 else None, ev_cal=fm * cal_joint - 1,
                   target_reach=(fm / target) if target else None)
        if eff < 0.50: flags.append("EFF_BLOCK")
        if target and fm / target < 0.5: flags.append("TARGET_UNREACHABLE")
    return out
```

Acceptance checks to run once Python is allowed (expected values from the jq passes):
- `mult_from_price(0.0019)` = 491.95, `mult_from_price(0.0017)` = 549.81, `price_from_mult(934.62)` rounds to tick 10.
- D28_EVE_90A_1000X: 91 legs, 35 live → `MIXED_PHASE`, eff 0.13, `EFF_BLOCK`.
- D29_LIVE_100X: 14 legs, all live, eff 0.91, `target_reach` 0.02 → `TARGET_UNREACHABLE`, `cal_joint_live` 0.296.
- D28_CONV game-line legs with a 170-minute clock spread → `CLOCK_CONFLICT`.

---

## 8. Shadow-output schema `cla884.v1` (JSONL; a superset of `cla798.v1`)

Every record keeps the `cla798.v1` fields and adds:

**leg:** `phase_eff` (str), `t_start_utc` (str), `clock_sources` ({pool, tip, sharp, espn}), `clock_spread_min` (float), `lead_min` (int, earliest clock), `live_p` (float or null), `state_age_s` (float or null), `game_state` (str or null), `model_age_min` (int or null), `inj_label` (str or null), `inj_age_min` (int or null), `news_window_min` (int or null), `sharp_p` (float or null), `sharp_age_min` (float or null), `sharp_gap` (float or null), `cal_p` (float), `flags` ([str]).

**ticket:** `ticket_phase` (str), `n_live` (int), `quote_price` (float), `tick` (int), `fill_mult` (float), `fee_factor` (float), `maker_ratio` (float), `eff` (float), `eff_mid` (float or null), `r_sharp` (float or null), `eff_sharp` (float or null), `target_multiple` (float or null), `target_reach` (float or null), `cal_joint_live` (float), `ev_cal` (float), `max_state_age_s` (float or null), `flags` ([str]).

**wave:** `shared_live` (int), `same_tick_rungs` ([[tag, tag]]), `dominated_rungs` ([{tag, by}]), `wave_ceiling_ask` (float).

**slate:** `tickets_by_phase` ({pregame, mixed, all_live}), `staked_usd_by_phase`, `ev_bound_usd_by_phase`.

Consumers: the placer dry run (joins on `tag`; reads ticket and wave flags), the Dabble 16-leg lint (leg records only: clock, phase, news fields), and the pre-bet audit and post-mortem (attach the ticket record to the receipt; grade by `phase_eff` and flag afterwards).

---

## 9. Promotion criteria (nothing is promoted by this report)

1. **Shadow first.** Log `cla884.v1` beside every placer dry run for at least 10 slates. Looks taken in this pass: 22 outcome cells, 1 haircut, 9 thresholds (`CLA-884_scripts/multiple_testing_ledger.jsonl`).
2. **In-play haircut and the live-leg block.** Needs at least 3 more slates with 100+ unique in-play legs each, a forward game-clustered t of −3.0 or beyond, and a walk-forward refit. Today: t −1.77, one day. **Not met.**
3. **`LIVE_PROT_YES` block.** Two reports agree on direction (this one −8.5 pp on 50 legs; CLA-871 −9 to −13 pp on 53) but they share Dec 23. It needs one independent in-play slate before it is evidence. Production is reported to run `pregame_only` on its v2 path already; the open item is that the Dec 28 evening placer did not.
4. **`MIXED_PHASE` and same-tick rungs.** Arithmetic. Promote on Blaine's sign-off after 10 shadow slates, provided mixed tickets keep filling under eff 0.50 at least 80% of the time (13 of 15 on Dec 28).
5. **Clock rule.** Promote once the placer logs every clock it has and 10 slates show no leg where the earliest clock and ESPN's game status disagree by more than 5 minutes.
6. **Sharp and news triggers.** Re-quote triggers only. They need a forward count of how often a triggered re-quote changes the fill, and no outcome claim.
7. **Price-grid formula.** Confirm the fee schedule against Kalshi's published terms before any builder targets ticks.
8. **Holdout.** Dec 27+ stays sealed. The §4.9 forecast is the first thing to score when it opens.

---

## 10. Red team (Maya)

- **One day.** The in-play gap is Dec 23. With 14 games the clustered t is −1.77, and the class cells rest on 5–12 games. A single slate with two blowouts could produce this. It is a reason to log phase, not a calibrator.
- **Phase boundary.** Leads come from the pool clock, which runs 10 minutes late against the tip clock where both exist. A few "0–14 minute" legs may have been in-play, and the reverse cannot happen. The in-play bucket itself is safe: its Dec 28–29 fills are at least 17 minutes past start.
- **The Dec 28 contrast is not an experiment.** The mixed tickets were placed in the evening by a different wave design (85c and 90c floors) from the morning pregame tickets. Evening maker liquidity or the leg mix could explain part of the eff gap. The in-play share is the most direct explanation, and the Dec 23–27 mixed tickets point the same way, but this pass cannot separate them.
- **Ask, not mid.** eff uses asks. On wide NCAAB quotes the ask overstates the leg, which inflates eff above 1. Dec 29 pregame eff (0.80 stake-weighted) is flattered by this and should not be read as an improvement over Dec 28.
- **Survivorship.** Every leg here was chosen by a builder. The sharp-gap and injury-label tables describe what was bought, not what the market offered.
- **Fee formula.** Inferred from fills. It fits 144 of 147 fee rows, and four Dec 25 fills sit off the tick grid for a reason I did not find.
- **The haircut forecast double counts nothing but assumes independence.** Same-game in-play legs move together with the score, so the true joint could sit above or below `cal_joint_live`.
- **Unexecuted code.** The prototype was written against the jq logic and has not run.

---

## 11. Files

Read:
- `data/real_kalshi_combos.jsonl` (`combo_fill` rows only)
- `research/claude_architect/reports/CLA-798_scripts/legs_pre_holdout.jsonl`, `class_haircuts_fit_dec01_26.json`
- `research/claude_architect/reports/cla-798_…md`, `cla-871_…md` (summary), `CLA-871_scripts/README.md`
- `research/claude_architect/queue.json` (titles)

Written (all under `research/claude_architect/reports/CLA-884_scripts/`):
- `fl.jsonl` (185 fills, slim), `fx.jsonl` (9,565 leg slots with lead, class, clocks, pre-holdout outcome), `tk.jsonl` (ticket table)
- `p1_lead_outcome.jsonl`, `p2_inj_outcome.jsonl`, `p4_start_sources.json`, `p5_live_legs.jsonl`, `p6_sharp_gap.json`, `p7_waves.jsonl`, `p8_clock_news_age.json`, `p9_price_grid.json`, `p10_eff_by_phase.jsonl`, `p11_live_ticket_cal.json`
- `g884_shadow.py` (unexecuted), `multiple_testing_ledger.jsonl`, `README.md`

No database, no `-wal`/`-shm` file, no parquet, no API call, no credential or process variable was read.
