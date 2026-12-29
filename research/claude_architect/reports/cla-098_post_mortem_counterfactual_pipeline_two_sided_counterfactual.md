# CLA-098: Post-mortem counterfactual pipeline: two-sided counterfactuals, CLV, execution and maker attribution

Claude Architect (Worker 3), 2026-12-26, 7:16 PM to 8:00 PM PT. Research, specification and prototype only. Nothing here is wired, scheduled, committed or placed. No SQLite file was opened, no production file was edited, no RFQ was created.

A deterministic post-mortem pipeline already exists in `research/loss_autopsy/` (`postmortem_pipeline.py` and seven `pm_*.py` modules, last written 5:42 to 5:55 PM PT today). This report audits its output, measures what it leaves out, and specifies the changes. A prototype of the additions sits beside the report in `CLA-098_scripts/`.

## Executive summary

1. **The existing "two-sided" section is one-sided in two places.** It computes the opposite side of the same market for missed legs only, and it lists passed winners in detail while passed losers appear only as a total. It has no rung counterfactual and no other-player counterfactual. Sections 3 and 9 add both, computed on every taken leg, hits and misses alike.
2. **A safer rung would have rescued 72% of NBA NO misses, and it is not free.** On 1,481 distinct NBA NO prop legs (Dec 1 to 25), the placed rung hit 89.7% and the next safer rung would have hit 96.8% (110 of 153 misses rescued). Where the board quoted the safer rung (168 legs), it cost 14.2c more per contract (0.795 to 0.937), a 15.4% lower payout multiple per swapped leg, and its hit rate relative to price was no better (ln(hit/ask) of -0.022 against +0.004 at the placed rung). Rung choice trades payout for hit probability at a fair price in this sample.
3. **For 70% of NBA YES misses there was no safer rung.** 80 of 114 missed regular-series YES legs sat on the lowest listed rung (2+ rebounds, 2+ assists, 1+ threes, 5+ points). The only alternatives there are a different player or no leg.
4. **Different player, same price.** Against passed legs on other players in the same market, side and 2c ask band on the same date, our NO picks hit 89.1% against 87.3% (+1.8 pp, SE 1.3) and our YES picks 84.6% against 87.4% (-2.8 pp, SE 1.8). Neither is significant. NBA rebounds NO is the one cohort that clears a multiplicity bar, and only just: 93.2% against 87.7% (+5.5 pp, SE 1.6, 10 dates).
5. **Dropping to a tighter rung costs 17 points of hit probability.** On 893 placed legs with a tighter rung quoted, the placed rung hit 91.6% and the tighter rung 74.2% (asks 0.907 and 0.736). A price-matched leg on another player hit about 87%. This is the numerical case for the standing rule: when a safer rung is at its cap, switch player. The gate's one-ticket NO cap identifies a leg by player, series, line and side, so a tighter rung on the same player is a different leg and passes that cap. A player-stat-side detector is specified in section 4.2.
6. **"Rebound NO ceilings" were not a leak as a class through Dec 25.** 351 distinct NBA rebounds NO legs hit 90.9% against a mean ask of 88.7% (+2.2 pp, SE 1.7, 80 games, 13 slates). The Dec 26 damage was concentration: Dyson Daniels 12+ rebounds NO sat on 8 tickets across four waves, beside Daniels 10+ rebounds YES on 2 protected tickets. Legs on 8 or more tickets ran far under price (NO: 37 legs, 78.4% against 85.1%; YES: 12 legs, 58.3% against 82.1%), with small samples.
7. **Our closing-line value against Kalshi's own close is zero, not negative.** The pipeline reports -1.16 pp "Kalshi mid CLV" with 19% positive. That number is closing mid minus entry ask, so it carries half the closing spread. Ask-to-ask on 2,098 pre-game legs: +0.05 pp (25% positive, 51% unchanged, 24% negative); the mean half-spread is 0.85 pp. CLV bucket did not predict the hit-minus-ask residual. In-game entries are the exception: 95 legs paid 5.8c above the last pre-game ask and hit 4.2 pp under their price (SE 2.5).
8. **Execution cost is the maker's quote, plus a 6.5% fee. Nothing is lost between quote and fill.** 67 of 67 fills matched the accepted quote; median quote age 7 seconds. On 246 fills with every leg ask known, the fill kept a median 64% of the product-of-asks multiple before the fee. A two-term fit gives ln(price/product) = 0.0083 per leg + 0.0098 per leg beyond the first in a game. The pipeline's raw "haircut %" ranks makers by ticket length. A maker id exists on 20 of those 246 fills. Where several quotes were logged (22 fills), the best was a median 10% cheaper than the second best.
9. **The pipeline's 83 leakage flags and 68 queued fixes are not validated out of sample.** In a chronological walk-forward over 3,722 legs and 12 test slates, neither the production calibrated probability (Brier 0.1110 against 0.1100 for the ask on the same legs) nor a walk-forward cell offset (0.1064 against 0.1062) beat the ask. Cells flagged on earlier slates ran -1.3 pp afterwards against -0.8 pp for unflagged cells. Under the pipeline's own "high" rule, one of four flagged cells reversed to +11 pp. Two queued "high" fixes (veto the protected slice, veto the YES side) contradict the standing rules.
10. **Dabble: one leg is worth a tier.** 54 fully graded 16-leg slips averaged 5.52 misses; none had zero. Half-point misses are 61% of Dabble misses in the pipeline's report, and half-point hits are just as common on Less legs (NBA: 49% of hits, 45% of misses), so the hook count is not a signal. The model's slip probability did not beat Dabble's no-vig price in any league-side cell.

**Limits.** `python3` and DuckDB were refused in this session (only `python3 --version` ran). Every measured number came from one-line `jq` programs, listed in `CLA-098_scripts/README.md`. The prototype `pm_two_sided.py` was written and not executed, including its self-test. Parquet odds files were not read, so there is no sharp-book CLV here. The placed-leg ledger covers Dec 1 to 25 and is loss-selected (220 of 222 tickets had a miss). NFL legs are few (220 in the walk-forward test); NCAAF and MLB have no priced legs in the window.

| Label | Meaning |
|---|---|
| **[V]** | Computed with `jq` in this session from a repo file, or read directly from one |
| **[C]** | Arithmetic on [V] numbers |
| **[H]** | Design choice or hypothesis that needs testing |

Terms: a **taken leg** is a (market, side) on at least one ticket. A **slot** is one leg on one ticket. A **rung** is one line on a player-stat ladder; **safer** means a lower line for YES and a higher line for NO. **Residual** is hit rate minus mean ask. Standard errors are clustered by game unless stated.

---

## 1. What exists and what changes

State read: `pm_counterfactual.py` (386 lines), `pm_execution.py` (207), `pm_calibration.py` (197), `pm_odds.py` (526), all stamped 5:45 to 5:52 PM PT; outputs `postmortems/postmortem_all.md`, `calibration_leakage_ledger.json`, `clv_execution_audit.json` stamped 5:53 to 5:55 PM PT. Line numbers refer to that state.

| Brief item | What the pipeline does today [V] | Gap | Change (sections) |
|---|---|---|---|
| Two-sided counterfactual, missed legs | `pm_counterfactual.missed` (line 102): root-cause label and the opposite side of the same market, for misses only. 3,502 missed-leg rows | No safer rung, no other player. Run on misses only, so nothing can be compared with hits | 3.1 to 3.5 |
| Passed legs | `passed` (line 250): one row per passed winner (16,928), losers as a count (2,562). Pass reason inferred for most rows | Winners and losers not in the same table; no price matching. 13,015 winners carry the inferred reason `filtered_by_model_below_ask`, which CLA-056 section 2.3 showed also fires on the legs we took | 3.3, 9 |
| CLV per leg | `pm_odds.clv`: closing probability minus entry price. Kalshi mid on 4,751 of 10,214 legs (46.5%); sharp no-vig on 92 (0.9%) | Mid minus ask is biased by half the spread. No link from CLV to outcome. No timing split | 5 |
| Execution | `pm_execution.audit`: fill multiple over product-of-asks multiple, all-in. Mean haircut 38.96% on 415 of 553 combos | One number mixes maker quote, same-game structure and fee. No quote-versus-fill or timing term | 6 |
| Maker | Maker from accepted quote `creator_id`; known for 115 of 553 combos (20.8%) | Raw haircut by maker is confounded with ticket length. The queue trigger (3 fills, mean haircut 15% or more, `pm_calibration.py` line 162) fires for any maker quoting long tickets | 6.3 |
| Rolling calibration and leakage | `pm_calibration.ledger`: trailing windows (latest, 7d, 30d, all), slices by sport, market, side, protection, price bucket | In-sample windows; leg-level Wilson interval with no game clustering; about 129 slices times 4 windows times 2 venues with no multiplicity control; the `cumulative_surplus_leakage >= 3` flag grows with slice size | 7 |
| Repeated bust patterns | Root-cause counts per slate | No registry that follows a pattern across slates; no ladder, reuse or corridor detector | 4 |
| Dabble | Slip grading, exact half-point misses, calibration slices | Hook count on misses only; no tier counterfactual; no multiplier attribution | 8 |
| Scope | Slices include `ncaawb` (4 legs) | Outside the six core sports | 9.6 |

Nothing in this table is a defect report against the grading itself: I did not find a grading error. The gaps are in what is compared with what.

---

## 2. Data and method

| Source | Rows used | Role |
|---|---:|---|
| `research/loss_autopsy/legs_all.jsonl` | 8,440 slots, 222 tickets, 20 slates (Dec 1 to 25); 4,813 distinct graded legs, 4,626 with an ask | Taken legs: ask, model and calibrated probability, result, realized stat, placement time |
| `CLA-090_scripts/legs_fl.jsonl` | 25,712 board legs (Dec 3 to 25; NBA props, NCAAB lines, NHL points) | First and last pre-tip ask and mid, result, tip time; ladders |
| `CLA-098_scripts/placed_board.jsonl` (built here) | 4,813 | The join of the two, with next safer and next tighter rung |
| `CLA-079_scripts/obs.jsonl` | 246 core-sport fills with every leg ask known ($463.89 staked) | Execution |
| `data/real_kalshi_combos.jsonl` | 69 fills with a quote age | Quote versus fill |
| `CLA-088_scripts/legs_all.jsonl`, `legs_u.jsonl` | 1,425 slip legs, 1,089 unique (Oct 21 to Dec 25) | Dabble |
| `research/dabble_tracking/results_ledger.csv` | 12 real slips | Dabble dollars |
| Pipeline outputs in `research/loss_autopsy/` | as stamped above | The baseline being audited |

Rules applied throughout:

- **Unit.** Distinct leg per slate for hit rates; slots only where a table says so.
- **Two sides.** Every counterfactual is computed on hits and misses. A table that shows rescued misses also shows hits that the alternative would have lost.
- **Timing.** A counterfactual is defined from prices quoted before tip. Outcomes are used only to score it. The walk-forward tests in section 7 use dates strictly before the scored date.
- **Cash-outs** are graded on their legs (the ledger's `ticket_won` counts them as wins).
- **Coverage is stated per table.** Protected legs are joined to the board through their regular-series twin for ladders, and are left out of the CLV table because the twin's price is not the protected price.

Known weaknesses: the ledger is loss-selected, which lowers leg hit rates slightly on long tickets; the board keeps a leg only when a model probability reached 0.70 and it rarely holds rungs priced above about 95c, so most safer rungs have a result and no price.

---

## 3. Two-sided counterfactuals on taken legs

### 3.1 Safer and tighter rung, from the realized stat

Ladder steps assumed from the tickers on the board: points 5, rebounds 2, assists 2, threes 1, NHL points, goals and assists 1; the lowest rung equals one step. The realized stat gives the outcome of any rung with no price needed, so coverage is every NBA and NHL prop leg with a box-score value.

| Leg type [V] | Legs | Hit, placed rung | Hit, one rung safer | Misses | Rescued | Misses on lowest rung | Hit, one rung tighter |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA rebounds NO | 353 | 90.9% | 97.5% | 32 | 23 | n/a | 73.9% |
| NBA points NO | 436 | 88.1% | 96.8% | 52 | 39 | n/a | 65.2% (of 434) |
| NBA assists NO | 281 | 88.6% | 95.4% | 32 | 21 | n/a | 60.1% (of 278) |
| NBA threes NO | 411 | 91.0% | 97.3% | 37 | 27 | n/a | 74.0% (of 407) |
| **NBA NO, all four** [C] | **1,481** | **89.7%** | **96.8%** | **153** | **110 (72%)** | n/a | **68.8% (of 1,472)** |
| NHL points NO | 391 | 83.1% | 95.1% | 66 | 47 | n/a | 50.3% (of 358) |
| NHL goals NO | 189 | 91.5% | 100% | 16 | 16 | n/a | not meaningful |
| NHL assists NO | 100 | 86.0% | 100% | 14 | 14 | n/a | 49.3% (of 75) |
| NBA rebounds YES | 265 | 86.8% | 100% of 117 with a safer rung | 35 | 11 | 24 | 60.8% |
| NBA assists YES | 146 | 80.8% | 100% of 44 | 28 | 5 | 23 | 47.9% |
| NBA threes YES | 174 | 87.9% | 100% of 21 | 21 | 3 | 18 | 70.7% |
| NBA points YES | 173 | 82.7% | 97.7% of 132 | 30 | 12 | 15 | 53.8% |
| **NBA YES, regular series** [C] | **758** | **85.0%** | 99.0% of 314 | **114** | **31** | **80 (70%)** | 59.0% |
| NBA YES, protected (with a box value) | 52 | 86.5% | n/a | 7 | 3 | 3 | 73.1% |
| NHL points YES | 25 | 64.0% | n/a | 9 | 0 | 9 | 16.0% |

Reading:

- **NO legs.** One rung up removes about seven in ten misses. One rung down would have lost about a fifth to a third of the hits. The rung we chose sat in the steep part of the curve on both sides.
- **YES legs.** Most YES legs are already on the floor of the ladder. Of the 114 regular-series NBA YES misses, 80 had no safer rung, 31 would have been rescued, and 3 missed even one rung down. For a floor-rung YES miss the post-mortem question is "which player", never "which rung".
- Only 52 protected NBA YES legs carry a box value in this ledger (CLA-056 counted 485 distinct protected YES legs), so the protected row is thin.

### 3.2 What the safer rung cost, where the board priced it

168 of 2,144 board-matched prop legs had the next safer rung quoted at the last pre-tip snapshot [V]. These are the cheaper legs (mean ask 0.795), because the board rarely logs rungs above about 95c.

| [V] | Legs | Hit, placed | Hit, safer | Ask, placed | Ask, safer | Misses rescued | ln(hit/ask), placed | ln(hit/ask), safer | Payout cost per swap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 168 | 79.8% | 91.7% | 0.795 | 0.937 | 20 of 34 | +0.004 | -0.022 | ln 0.168, payout x0.846 |
| NO | 144 | 81.9% | 91.7% | 0.798 | 0.937 | 14 of 26 | +0.027 | -0.022 | ln 0.164 |
| YES | 24 | 66.7% | 91.7% | 0.775 | 0.935 | 6 of 8 | -0.151 | -0.019 | ln 0.189 |
| NBA rebounds NO | 29 | 79.3% | 93.1% | 0.805 | 0.939 | 4 of 6 | -0.014 | -0.008 | ln 0.156 |
| NBA points NO | 26 | 80.8% | 88.5% | 0.782 | 0.930 | 2 of 5 | +0.032 | -0.050 | ln 0.175 |
| NBA threes NO | 47 | 85.1% | 95.7% | 0.850 | 0.947 | 5 of 7 | +0.001 | +0.011 | ln 0.110 |
| NHL points NO | 30 | 80.0% | 86.7% | 0.728 | 0.919 | 2 of 6 | +0.094 | -0.058 | ln 0.234 |

The mirror, on 893 legs with the next **tighter** rung quoted [V]: placed rung 91.6% at 0.907, tighter rung 74.2% at 0.736.

Reading:

- Moving one rung safer bought 11.9 points of hit probability for 14.2c of price. Moving one rung tighter gave up 17.4 points for 17.1c. In both directions the price moved about as much as the hit rate. There is no evidence here that either rung is mispriced.
- The cost compounds. Swapping 20 legs on a ticket to the safer rung multiplies the payout by 0.846^20 = 0.035 [C]: a 500x ticket becomes about 18x. A safer rung is a different ticket, not a repair of the same one.
- So the rung counterfactual belongs in the report as two numbers per leg (hit-rate change and payout change), not as "would have won".

### 3.3 A different player at the same price

For each taken leg on the board, the pool is every **passed** leg on the same date, market and side whose last pre-tip ask is in the same 2c band, with a half-spread of 2c or less, on a different player (a leg is excluded when any rung of its player-stat-side ladder was taken). Strata with fewer than 3 pool legs are dropped. The estimate is the taken-weighted difference in hit rate; the SE is clustered by date.

| Cohort [V] | Taken | Pool | Dates | Taken hit | Matched passed hit | Ask (both) | Difference | SE | z |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All NBA props and NHL points | 1,585 | 3,529 | 13 | 88.0% | 87.3% | 0.877 | +0.7 pp | 1.0 | 0.7 |
| YES | 377 | 842 | 10 | 84.6% | 87.4% | 0.873 | -2.8 pp | 1.8 | -1.5 |
| NO | 1,208 | 2,687 | 13 | 89.1% | 87.3% | 0.879 | +1.8 pp | 1.3 | 1.4 |
| NBA rebounds NO | 249 | 509 | 10 | 93.2% | 87.7% | 0.892 | +5.5 pp | 1.6 | 3.5 |
| NBA points NO | 575 | 1,314 | 12 | 86.8% | 87.2% | 0.863 | -0.4 pp | 1.6 | -0.3 |
| NBA assists NO | 145 | 455 | 10 | 88.3% | 88.8% | 0.890 | -0.5 pp | 1.4 | -0.3 |
| NBA threes NO | 239 | 409 | 10 | 90.8% | 86.3% | 0.894 | +4.5 pp | 4.2 | 1.1 |
| NHL points NO | 146 | 219 | 6 | 81.5% | 78.8% | 0.813 | +2.8 pp | 2.5 | 1.1 |

Reading:

- At equal price our selection added nothing overall (+0.7 pp, SE 1.0). The passed pool hit its price (87.3% at 0.877).
- The YES shortfall (-2.8 pp) points the same way as the protected-YES result in CLA-056 and is not significant here.
- Rebounds NO is the standout. With eight cohorts the Bonferroni cut is z of about 2.7, and with only 10 date clusters a t-reference puts the p-value near 0.006 [C], right at that cut. Treat it as "our rebounds NO picks were good", not as a proven edge.
- This is the table that answers "what if it had been a different player": on average a different player at the same price would have hit 87%.

### 3.4 The rule the standing instruction implies

Combining 3.2 and 3.3 for the case where the builder wants a NO leg and the safer rung is at its exposure cap [C]:

| Option | Leg hit probability | Ask |
|---|---:|---:|
| Tighter rung, same player | about 74% | about 0.74 |
| Different player, same price band as the capped rung | about 87% | about 0.88 |

The two rows come from different leg sets (893 and 1,208), so the comparison is approximate. The tighter rung pays about 19% more and survives about 15% less often [C]: roughly neutral in quote EV, 13 points worse in hit probability. With hit probability ranked first, the different player wins. That matches the standing rule, and section 4.2 specifies the check that enforces it.

### 3.5 Ticket view

| Tickets, Dec 1 to 25 [V] | Count | A one-rung-safer swap rescues every miss | Died on a floor-rung YES leg |
|---|---:|---:|---:|
| Zero misses | 2 | n/a | n/a |
| One miss | 21 | 8 | 4 |
| Two misses | 25 | 10 | n/a |
| Three or more | 174 | 5 | n/a |
| All with a miss | 220 | 23 | n/a |

Of 1,203 missed slots, 430 (35.7%) would have been hits one rung safer, 163 (13.5%) were YES legs on the lowest rung, and the rest were game lines, NFL legs, or misses by more than one rung [V]. Tickets average 37.8 legs, so most losses have several misses and only the 21 one-miss tickets have a single answer to "which leg".

### 3.6 Alternative label per leg

Each taken leg gets one descriptive label [H], computed from pre-tip prices and the pool:

| Label | Test |
|---|---|
| `SAFER_RUNG` | A safer rung was quoted, cost at least 3c more, and was not at its cap |
| `SWITCH_PLAYER` | The matched pool hit at least 3 points above the leg's ask, or the safer rung was capped and a pool exists |
| `SWITCH_PLAYER_OR_PASS` | The safer rung was capped and no pool exists |
| `KEEP` | None of the above |

The pool hit rate is a same-slate outcome, so this label describes what happened and must not be fed back as a decision-time signal. The decision-time version replaces the pool hit rate with the walk-forward probability of the candidate legs (section 7).

---

## 4. Repeated bust patterns

### 4.1 NBA NO ceilings by series, rung and cushion

Distinct NBA NO legs with an ask, protected variants folded in [V]:

| Series | Legs | Games / slates | Hit | Ask | Residual | SE | Slots | Missed slots |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Rebounds | 351 | 80 / 13 | 90.9% | 88.7% | +2.2 pp | 1.7 | 600 | 72 |
| Threes | 389 | 73 / 11 | 90.5% | 89.8% | +0.7 pp | 1.8 | 581 | 67 |
| Points | 436 | 88 / 13 | 88.1% | 87.8% | +0.3 pp | 1.5 | 658 | 67 |
| Assists | 280 | 74 / 12 | 88.6% | 90.0% | -1.4 pp | 1.9 | 419 | 47 |

Rebounds NO by rung [V]: 6+ 89.6% against 88.5% (77 legs); 8+ 91.4% against 90.2% (163); 12+ 91.4% against 87.9% (58); 14+ 93.3% against 87.1% (15); 16+ 90.0% against 85.7% (10). No rung is below its price.

Cushion is the rung minus the player's last-10 mean, in ladder steps [V]:

| Cushion | Rebounds NO | Points NO | Assists NO | Threes NO |
|---|---|---|---|---|
| Under 1 step | 76.9% vs 81.0% (13) | 80.0% vs 77.6% (35) | 85.7% vs 80.3% (21) | 62.5% vs 79.8% (8) |
| 1 to 2 steps | 89.9% vs 87.9% (159) | 86.6% vs 87.9% (253) | 87.0% vs 88.8% (162) | 86.0% vs 86.5% (93) |
| 2 to 3 steps | 92.7% vs 90.9% (123) | 90.8% vs 90.9% (109) | 91.3% vs 94.7% (69) | 93.2% vs 90.5% (205) |
| 3 or more | 100% vs 91.1% (10) | 100% vs 93.4% (3) | 100% vs 94.0% (5) | 94.2% vs 94.8% (52) |

Reading:

- Cushion orders the hit rate, and the ask already follows it. No cell with 20 or more legs has a residual beyond two standard errors.
- Under-one-step NO legs are the only consistently weak row for rebounds and threes (21 legs in all). It goes in the registry as `NO_LOW_CUSHION` at status `DISCOVERED`.
- Missed rebounds NO legs were reused more than hit ones: 9.1% of legs missed, 12.0% of slots did (72 of 600). The 8+ rung alone carried 45 missed slots on 14 missed legs [V][C].
- **Placement status under BP-87.** The gate now refuses NBA rebounds NO below 16+ and points NO below 35+, each also needing an ask and model probability of 0.92. In this ledger 1 of 351 rebounds NO legs and 2 of 436 points NO legs meet that test [V]. So this section describes legs the current gate blocks. BP-87 was an owner instruction; these numbers are evidence for the owner, not a recommendation to place.

### 4.2 Tighter rungs beside safer rungs on one player

Groups: same slate, player, series and side, placed at two or more rungs [V].

| Side | Rung | Legs | Hit | Mean ask | Slots | Missed slots | Placed after the safest rung | Safest hit, this rung missed |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NO | Safest (highest line) | 53 | 51 (96.2%) | 0.899 | 125 | 3 | n/a | n/a |
| NO | Tighter | 56 | 44 (78.6%) | 0.760 | 99 | 15 | 22 | 10 legs, 12 slots |
| YES | Safest (lowest line) | 30 | 30 (100%) | 0.896 | 64 | 0 | n/a | n/a |
| YES | Tighter | 33 | 27 (81.8%) | 0.692 | 57 | 6 | 7 | 6 legs, 6 slots |

Reading:

- The tighter rungs were priced fairly (78.6% at 0.76; 81.8% at 0.69). The pattern is not a mispricing. It is a hit-rate downgrade of about 18 points (17.6 NO, 18.2 YES) on a player we were already exposed to, and 18 of the 21 missed tighter-rung slots fell in the band between the two rungs.
- These ladders come from three slates for NO (Dec 2, 3 and 25) and two for YES. Whether a cap caused the step down cannot be read from the ledger: 22 of 56 tighter NO rungs were first placed after the safest rung, and the rest were placed at the same time or earlier, which looks like deliberate laddering across payout targets. Proving "after a cap" needs the decision ledger to record the cap state (field `cap_reached`, section 9.1).
- **The gap in the gate.** `MAX_TICKETS_PER_NO_LEG_SLATE = 1` (`preplacement_gate.py`, BP-87 block, file state 5:50 PM PT, 4,060 lines) identifies a NO leg through `bp87_no_leg_identity` (line 3614): the ticker with PROT stripped, plus `canonical_player_market_key` (line 429), whose key is player, base series, **line** and side [V]. Once a 16+ NO leg has used its one ticket, a 14+ leg on the same player is a new leg under that cap. For NBA rebounds and points the rung floors stop it. For assists, threes, NHL and NFL NO legs nothing does, and YES legs have no such cap in the BP-87 block.
- The file already holds the key the check needs. BP-87 rule 4 (`_bp87_same_contract_family`, line 3899) matches two legs on game, player and base series with no line, and uses it only for opposite sides. Applying the same match to same-side legs is the ladder check below.

Detector [H], to run in the pre-bet audit in shadow and in the post-mortem as a pattern:

```
key = (slate, player_id, series without PROT, side)
on each candidate leg L with rung r:
    placed = rungs already placed on key this slate
    safest = max(placed) if side == NO else min(placed)
    if placed and r is tighter than safest:
        flag LADDER_TIGHTER
        if exposure(key, safest) >= cap(key, safest):
            flag LADDER_AFTER_CAP          # standing-rule violation
            action: replace L with the best other-player leg in the same
                    market, side and 2c ask band; if none, drop the slot
```

`LADDER_AFTER_CAP` is a standing rule, so it needs no statistical promotion; it needs a correct detector (section 12).

### 4.3 Reuse concentration

| Tickets holding the leg [V] | NO legs | NO hit vs ask | Residual (SE) | YES legs | YES hit vs ask | Residual (SE) |
|---|---:|---|---:|---:|---|---:|
| 1 | 1,864 | 87.9% vs 87.6% | +0.3 (0.9) | 1,196 | 83.0% vs 84.2% | -1.2 (1.3) |
| 2 to 3 | 757 | 89.6% vs 88.3% | +1.2 (1.1) | 359 | 83.0% vs 87.3% | -4.3 (2.6) |
| 4 to 7 | 250 | 87.6% vs 88.1% | -0.5 (2.7) | 151 | 84.1% vs 89.3% | -5.2 (2.8) |
| 8 or more | 37 | 78.4% vs 85.1% | -6.7 (6.4) | 12 | 58.3% vs 82.1% | -23.8 (12.1) |

- The 49 legs on 8 or more tickets produced 135 missed slots out of 493 [V].
- The YES gradient (-1.2, -4.3, -5.2, -23.8) is confounded with protection: protected YES legs were the most reused and ran about 4 pp under price as a class (CLA-056 section 2.5). The registry tracks `REUSE_8` split by protection before anyone reads it as a reuse effect.
- BP-87 rule 2 already caps NO legs at one ticket per slate. YES legs have no equivalent in the lines I read.

### 4.4 Dec 26: one player on both sides

From the pipeline's Dec 26 leg file [V]:

| Leg | Side | Tickets | Ask | Waves |
|---|---|---:|---|---|
| Dyson Daniels 12+ rebounds | NO | 8 | 0.85 to 0.86 | morning, wave 2, wave 2B, wave 3 |
| Dyson Daniels 10+ rebounds (protected) | YES | 2 | 0.92 to 0.94 | GB-141 |
| Naz Reid 25+ points | NO | 4 | 0.80 to 0.81 | morning, wave 2 |
| Naz Reid 14+ rebounds | NO | 2 | 0.89 | wave 3 |

Daniels YES 10+ with NO 12+ is a corridor: both win only on exactly 10 or 11 rebounds. No tighter-after-cap step appears for Daniels that day (12+ was the only NO rung placed); the loss was one leg on eight tickets.

Pattern code `CORRIDOR`: YES and NO on the same player-stat on one slate, across tickets. The gate has refused this since the afternoon of Dec 26: BP-87 rule 4, `validate_cross_ticket_contradictions` (line 3917), cites this exact Daniels pair in its docstring [V]. The registry row is therefore an audit count that should read zero from Dec 27 on; a non-zero count means a ticket bypassed the gate.

### 4.5 Pattern registry

One append-only row per pattern per slate (`pattern_registry.jsonl`, section 9.5). A pattern moves `DISCOVERED` to `WATCH` when seen on 3 slates within 30 days, and `WATCH` to `CONFIRMED` only through the single-look test in section 12. A changed definition starts a new series. This is what stops a pattern being rediscovered each week from one night's misses.

| Code | Definition | Evidence so far [V] | Status |
|---|---|---|---|
| `LADDER_TIGHTER` | 4.2 | 89 tighter legs (3 NO slates, 2 YES slates), 16 band-miss legs | `WATCH` |
| `LADDER_AFTER_CAP` | 4.2, needs cap state | not measurable yet | rule check |
| `CORRIDOR` | 4.4 | 1 slate | refused at placement by BP-87 rule 4; audit count |
| `REUSE_8` | leg on 8+ tickets | 49 legs, residual -6.7 and -23.8 pp | `WATCH` |
| `NO_LOW_CUSHION` | NO rung under 1 step above last-10 mean | 77 legs across four series, mixed sign | `DISCOVERED` |
| `IN_GAME_ENTRY` | first placement after tip | 95 legs, -4.2 pp (SE 2.5); CLA-056 found -3.3 pp on 491 | `WATCH` |
| `YES_FLOOR_MISS` | YES miss on the lowest rung | 80 of 114 NBA YES misses | descriptive |

---

## 5. Closing-line value per leg

Definitions:

- `clv_ask = closing side ask - entry side ask`. Both are prices a buyer pays. This is the headline.
- `clv_mid_minus_ask = closing mid - entry ask`. This is what `pm_odds` reports as Kalshi CLV. It equals `clv_ask` minus half the closing spread.
- Sharp-book CLV stays as the pipeline defines it and is printed only above 30 legs.

Unprotected legs joined to the board and first placed before tip: 2,098 of 4,626 priced distinct legs [V].

| [V] | Value |
|---|---:|
| Mean `clv_ask` | +0.05 pp |
| Mean `clv_mid_minus_ask` | -0.80 pp |
| Mean closing half-spread | 0.85 pp |
| Positive / unchanged / negative | 532 / 1,071 / 495 |

| `clv_ask` bucket [V] | Legs | Hit | Entry ask | Residual vs entry | SE |
|---|---:|---:|---:|---:|---:|
| -2c or worse | 81 | 81.5% | 0.852 | -3.7 pp | 5.5 |
| -2c to 0 | 414 | 85.7% | 0.876 | -1.8 pp | 1.9 |
| 0 | 1,071 | 87.4% | 0.871 | +0.3 pp | 1.0 |
| 0 to +2c | 419 | 85.0% | 0.870 | -2.0 pp | 2.0 |
| +2c or better | 113 | 87.6% | 0.854 | +2.2 pp | 3.2 |

| First placement, hours before tip [V] | Legs | `clv_ask` | Hit | Ask | Residual (SE) |
|---|---:|---:|---:|---:|---:|
| Under 1 | 593 | -0.15 pp | 89.7% | 0.892 | +0.6 (1.2) |
| 1 to 3 | 711 | +0.15 pp | 86.6% | 0.874 | -0.8 (1.4) |
| 3 to 6 | 650 | +0.15 pp | 83.5% | 0.857 | -2.1 (1.6) |
| 6 or more | 144 | -0.06 pp | 84.0% | 0.819 | +2.1 (4.2) |
| In game (vs last pre-game ask) | 95 | -5.83 pp | 86.3% | 0.905 | -4.2 (2.5) |

By sport [V]: NBA +0.08 pp (1,324 legs), NCAAB +0.08 (448), NHL -0.09 (326). By side: NO +0.06, YES +0.03.

Reading:

- We do not lose to the Kalshi close and we do not beat it. Half of all legs close at the price we paid.
- The buckets are not monotone, so Kalshi-close CLV is a weak diagnostic here. It stays in the report as a process check (did the price run away before we filled?), and it is not a selection signal.
- In-game entries are the one timing group that paid: 5.8c more than the last pre-game ask, and 4.2 pp under their own price.
- Coverage is the limit: 45% of priced legs. NFL, protected series, PRA, steals and game lines in NBA, NHL and NFL are not on the board. The capture requirement from CLA-056 section 4.2 stands; add the closing **ask** to it, since `kalshi_close_mid` alone cannot produce an unbiased number.

---

## 6. Execution and maker attribution

### 6.1 Quote versus fill, and timing

| [V] | Value |
|---|---:|
| Fills with a recorded quote age | 69 |
| Median / maximum quote age | 7 s / 50 s |
| Fills where fill differs from accepted quote | 0 of 67 |
| Fill multiple over posted multiple, quote age 10 s or less (49 fills) | median 0.58 |
| Same, 11 to 30 s (6) / 31 to 60 s (14) | 0.67 / 0.64 |

There is no slippage term to attribute: we fill at the quote, within seconds. Quote age shows no relation to price in 69 fills. Execution cost is therefore the quote itself, and the fee.

### 6.2 Decomposition

For one fill, with `A` the product of same-second leg side asks, `P` the YES price paid, `n` legs in `g` games:

```
ln_total  = ln_maker + ln_fee
ln_maker  = ln(P / A)                          what the maker charged over the leg asks
ln_fee    = ln((cost + fee) / cost)
ln_struct = 0.0083 * n + 0.0098 * (n - g)      expected ln_maker for this shape [V fit]
ln_resid  = ln_maker - ln_struct               maker- and moment-specific
dollar drag = stake * (1 - exp(-ln_total)), split in proportion to the log terms
```

246 core-sport fills with every leg ask known, $463.89 staked [V]:

| | Fills | Median kept before fee (A/P) | Median per-leg haircut | Median legs |
|---|---:|---:|---:|---:|
| All | 246 | 0.645 | 1.25% | 35 |
| 15 legs or fewer | 31 | 0.923 | 0.70% | 12 |
| 16 to 30 | 64 | 0.642 | 2.00% | 22 |
| 31 to 45 | 81 | 0.641 | 1.25% | 37 |
| 46 or more | 70 | 0.515 | 1.03% | 59 |
| At most 2 legs in any game | 39 | 0.819 | 1.08% | 16 |
| 3 to 4 | 43 | 0.695 | 1.35% | 22 |
| 5 or more | 164 | 0.555 | 1.25% | 42 |
| Pre-game | 234 | 0.647 | 1.25% | 35 |
| In game | 12 | 0.453 | 2.05% | 30 |

- Fee: median `ln_fee` 0.0673, which is 6.5% of the all-in stake [C], flat across every row.
- Median all-in keep is 0.645 x 0.935 = 0.603 [C], a 39.7% haircut, which reconciles with the pipeline's 38.96% mean and 40.21% median.
- Fit through the origin: 0.83% per leg plus 0.98% per leg beyond the first in a game; RMSE 0.65 in log units, median absolute residual 0.32. A 36-leg ticket across 12 games is expected at ln 0.534, a keep of 0.586 [C]. The residual is large, so a single fill says little about a maker.
- Dollar drag against the leg asks, before the fee: $133.05 of $463.89 (28.7%, stake-weighted) [V]. The fee adds about $30 [C].
- 31 fills kept more than 100% (the maker priced below the product of asks); 10 of them are tickets of 15 legs or fewer.
- The product of asks is an independence baseline. Same-game legs are correlated, so part of `ln_maker` on stacked tickets is the maker pricing that correlation and is not a haircut. The `n - g` term absorbs it on average. CLA-076 measured a flat same-game surcharge of about 5.7% on one game with a same-second control.

### 6.3 Makers

| Maker (first 8 characters) [V] | Fills | Median keep | Median per-leg haircut | Median legs |
|---|---:|---:|---:|---:|
| unknown | 226 | 0.653 | 1.26% | 34 |
| `91e827a3` | 10 | 0.586 | 1.04% | 48.5 |
| `c1789477` | 5 | 0.601 | 0.45% | 86 |
| `1768041e` | 3 | 0.434 | 1.46% | 82 |
| `6105863f`, `<redacted>` | 1 each | 0.730, 0.503 | 0.89%, 1.03% | 35, 66 |

- By raw keep, `c1789477` looks worse than the unknown group. Per leg it is the cheapest in the table, because its five fills are 86-leg tickets. The pipeline's maker table ranks on the raw number.
- Fills with two or more quotes logged: 22. We took the best in 21. The best quote was a median 10.3% cheaper than the second best (price ratio 0.897), with a median of 7 quotes per request [V]. Quote shopping is worth about a tenth of the payout on these fills, which is larger than any maker difference measurable from 20 identified fills.
- Required logging, unchanged from the pipeline README and still missing on 80% of fills: accepted quote `creator_id`, every competing quote with its price and creator, quote creation time, and the same-second leg asks. Research workers cannot collect this (the harness contract reserves RFQ endpoints to the order-authorised role); the placer has to write it.

Proposed changes to `pm_execution` [H]: add the four log terms and `per_leg_haircut` to each row; rank makers on median `ln_resid`; replace the queue trigger (line 162 of `pm_calibration.py`) with "20 or more identified fills and a bootstrap interval for the difference in median `ln_resid` that excludes zero".

### 6.4 Dabble multiplier

Dabble has no maker; the equivalent is the slip multiplier against the standard 16-pick table (10,000x at zero misses). `keep = multiplier / 10000`, `per_leg_keep = keep ^ (1/16)`. From the 12 real slips in `results_ledger.csv` [V][C]:

| Multiplier | Slips | Keep | Per-leg keep |
|---:|---:|---:|---:|
| 10,000 | 2 | 1.000 | 1.000 |
| 4,500 | 1 | 0.450 | 0.951 |
| 1,000 | 1 | 0.100 | 0.866 |
| 500 | 6 | 0.050 | 0.829 |
| 300 | 2 | 0.030 | 0.803 |

A 500x slip prices each leg about 17% shorter than a standard pick. Whether that is fair depends on each adjusted leg's true hit rate against a standard line, which needs Dabble's per-leg decimal at entry on every slip (CLA-088 has it for Nov 28 to Dec 11).

---

## 7. Rolling calibration and leakage

### 7.1 Walk-forward design

- Unit: distinct priced leg. Cell: sport x leg type (`prop_yes`, `prop_yes_prot`, `prop_no`, `line`) x ask band (under 0.80, 0.80 to 0.85, 0.85 to 0.90, 0.90 to 0.95, 0.95 and over).
- For slate D, each cell's offset uses only slates before D: `offset = (prior hits - prior sum of asks) / (prior legs + 100)`. `p_wf = clip(ask + offset, 0.01, 0.99)`.
- The first four slates are warm-up. Scores are on the remaining 12 slates.
- Flag A (this report): prior legs of 30 or more and prior residual of -3 pp or worse.
- Flag B (the pipeline's `hit_rate_significantly_below_price`, on sport x series x side, applied to an expanding window): 15 or more legs, residual -3 pp or worse, Wilson upper bound below the mean ask.

### 7.2 Results

| Test legs [V] | Legs | Games | Hit | Ask | Brier, ask | Brier, walk-forward | Legs with `cal_p` | Brier, `cal_p` | Brier, ask on those |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 3,722 | 244 | 87.3% | 88.2% | 0.1062 | 0.1064 | 2,606 | 0.1110 | 0.1100 |
| NBA | 2,589 | 82 | 88.5% | 88.9% | 0.0997 | 0.0998 | 1,867 | 0.1057 | 0.1057 |
| NHL | 534 | 37 | 86.1% | 86.8% | 0.1126 | 0.1130 | 343 | 0.1071 | 0.1057 |
| NCAAB | 379 | 121 | 82.1% | 86.5% | 0.1358 | 0.1367 | 239 | 0.1464 | 0.1373 |
| NFL | 220 | 4 | 85.5% | 86.0% | 0.1156 | 0.1164 | 157 | 0.1280 | 0.1285 |
| Prop NO | 1,950 | 117 | 89.5% | 89.0% | 0.0905 | 0.0907 | 1,236 | 0.0927 | 0.0924 |
| Prop YES, regular | 529 | 74 | 87.0% | 88.1% | 0.1114 | 0.1121 | 352 | 0.1163 | 0.1156 |
| Prop YES, protected | 512 | 31 | 83.0% | 88.3% | 0.1377 | 0.1369 | 512 | 0.1376 | 0.1377 |
| Game lines | 731 | 194 | 84.5% | 86.0% | 0.1222 | 0.1228 | 506 | 0.1252 | 0.1209 |

| Flag raised on earlier slates [V] | Test legs | Hit | Ask | Residual | SE |
|---|---:|---:|---:|---:|---:|
| Flag A, flagged cells | 424 | 84.9% | 86.2% | -1.3 pp | 1.8 |
| Flag A, unflagged | 3,298 | 87.6% | 88.4% | -0.8 pp | 0.8 |
| Flag B, flagged cells | 118 | 83.1% | 87.5% | -4.5 pp | 4.3 |
| Flag B, unflagged | 3,604 | 87.4% | 88.2% | -0.8 pp | 0.8 |

Flag B by cell after the flag [V]: NBA points YES -9.1 pp (66 legs, SE 6.3); NBA PRA YES -17.6 pp (6 legs); NHL assists NO -1.3 pp (27 legs); NCAAB totals YES **+11.3 pp** (19 legs).

Reading:

- The ask is the best probability we hold. `cal_p` is level with it on NBA and worse on NCAAB and game lines; a price-anchored cell offset adds nothing (0.1064 against 0.1062). Until something beats the ask out of sample, "true leg hit probability" in the builder should be the ask-anchored number, and the calibration layer's job is to find cells where the ask is wrong.
- Protected YES is the only cell where the walk-forward offset helped (0.1369 against 0.1377), and the cell is 5.2 pp under price on 512 test legs from 31 games. Protection is mandatory on YES player props, so this cannot become a veto. It becomes a lower working probability for protected YES legs when ranking candidates, which changes which players are chosen and how many legs a target multiple needs.
- A flag raised on past data did not predict the next slates. Flag A cells were 0.5 pp worse than the rest; Flag B is -4.5 pp with an SE as large as the effect and one reversal.

### 7.3 What changes in the ledger

1. Keep the trailing-window tables as description. Add `status` per cell: `WATCH` when a flag is raised, `CONFIRMED` only after the single-look test in section 12. Only `CONFIRMED` cells emit a proposal. Today that would emit none.
2. Cluster by game. The Wilson interval at `pm_calibration.py` lines 5 to 11 treats eight legs from one game as eight observations.
3. Replace `cumulative_surplus_leakage >= 3` (line 58) with a clustered z-score; three surplus misses is noise in a slice of 1,263 legs.
4. Control multiplicity with Holm across open flags at the moment of confirmation.
5. Filter proposals against the standing rules before queueing. Two of the twelve "high" fixes printed today (`kalshi prot_status=PROT` and `kalshi side=yes`, type `veto_or_reprice_slice`) propose paper-testing a veto of protected or YES legs. Rewrite those as reprice-only.
6. Drop sports outside the six (the all-time slices include `ncaawb`).

---

## 8. Dabble

54 slips with 16 legs, all graded, Oct 21 to Dec 25, real and paper together [V]:

| Misses | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Slips | 2 | 5 | 7 | 7 | 6 | 10 | 4 | 4 | 5 | 2 | 2 |

- Mean misses 5.52. Expected misses on the 28 slips with a model probability on all 16 legs: 5.25 expected, 4.89 realized. On the 30 with Dabble's no-vig price on all 16: 5.49 expected, 4.90 realized.
- **Tier counterfactual.** On the standard table (10,000, 250, 20, 8, 3, 1, 0.5 by misses), the 54 slips sum to 688 units of payout per unit staked on each. With one fewer miss on every slip the sum is 21,476; with two fewer, 71,974 [V]. Two slips sat one leg from the top tier. These are table multiples on a mixed real and paper set and are not money: the 12 real slips staked $22.23 and returned $4.82, with 3 to 8 misses each (mean 5.33) [V][C].
- **Hooks, both sides.** The pipeline reports 367 of 602 Dabble misses (61%) finished exactly half a point on the wrong side. The same count on hits [V]:

| Unique graded legs | Legs | Hit | Misses within half a point | Hits within half a point |
|---|---:|---:|---:|---:|
| NBA Less | 379 | 63.6% | 62 of 138 (45%) | 119 of 241 (49%) |
| NBA More | 97 | 63.9% | 17 of 35 (49%) | 17 of 62 (27%) |
| NHL Less | 353 | 69.4% | 79 of 108 (73%) | 196 of 245 (80%) |
| NHL More | 93 | 66.7% | 29 of 31 (94%) | 31 of 62 (50%) |

  Less legs win by a half point as often as they lose by one. More legs on low lines lose by a half point almost by construction (a 0.5 line misses only at zero). The hook share is a property of the lines and not evidence of bad luck or of a fixable error.
- **Calibration.** On legs with both numbers, the slip probability does not beat Dabble's no-vig price in any cell: Brier 0.1869 against 0.1850 (NBA Less, 155), 0.2484 against 0.2471 (NBA More, 60), 0.1752 against 0.1746 (NHL Less, 225), 0.2385 against 0.2361 (NHL More, 46) [V]. This agrees with CLA-088.
- **Counterfactuals for a 16-leg slip.** The slip always has 16 legs, so a counterfactual swaps a leg and never removes one. Per missed leg: (a) the adjacent safer Dabble line for the same player-stat if the offered pool had one, with its decimal; (b) the best unused leg in the offered pool for that slate by no-vig price, different player. Both need the offered pool saved at build time for every slip; `dabble_offered_pool_2026-12-08.json` is the only pool file I found, so (a) and (b) are specified and not measured.

---

## 9. Schemas

Full field lists are in `CLA-098_scripts/shadow_schema.json`. All files are JSONL under `research/loss_autopsy/shadow/<slate_date>/`, carry `schema_version: 1` and `shadow: true`, and are rebuilt whole on a rerun.

### 9.1 `leg_cf.jsonl`: one row per distinct taken leg, hits and misses

| Group | Fields |
|---|---|
| Identity | `slate_date`, `venue`, `ticker`, `side`, `sport`, `market`, `family`, `prot`, `leg_type`, `player`, `thr` |
| Outcome | `actual`, `hit` |
| Exposure | `ask`, `n_slots`, `n_tickets`, `kill_share`, `placed_first`, `in_game` |
| Close | `close_ask`, `close_mid`, `clv_ask`, `clv_mid_minus_ask`, `hours_to_tip` |
| Rung | `safer_exists`, `safer_thr`, `safer_ask`, `safer_hit`, `safer_src` (`board`, `realized_stat`, `ladder_floor`), `tighter_thr`, `tighter_ask`, `tighter_hit` |
| Player | `alt_pool_n`, `alt_pool_hit`, `alt_pool_ask` |
| Labels | `alternative`, `cap_reached`, `patterns[]` |

Example [V values from the Dec 26 leg file; rung fields not computed for Dec 26]:

```json
{"schema_version":1,"shadow":true,"slate_date":"2026-12-26","venue":"kalshi","ticker":"KXNBAREB-26DEC26...-ATLDDANIELS5-12","side":"no","sport":"nba","market":"KXNBAREB","family":"NBAREB","prot":false,"leg_type":"prop_no","player":"Dyson Daniels","thr":12,"hit":0,"ask":0.855,"n_tickets":8,"close_mid":0.865,"clv_mid_minus_ask":0.010,"safer_exists":true,"safer_thr":14,"safer_ask":null,"safer_src":"realized_stat","alternative":null,"cap_reached":null,"patterns":["REUSE_8","CORRIDOR"]}
```

### 9.2 `ticket_cf.jsonl`: one row per settled ticket or slip

`stake`, `n_legs`, `n_miss`, `cashed_out`, `returned`, `protected_picks`, `yes_props_without_prot`, `non_core_legs`, `miss_rescued_safer`, `miss_on_floor`, `alive_if_rescued`, `ln_payout_given_up`, and for Dabble `dabble_tier_x`, `dabble_tier_x_one_fewer`, `dabble_multiplier`, `dabble_multiplier_keep`, `dabble_per_leg_keep`. A Dabble row with `n_legs` other than 16 fails validation.

### 9.3 `ticket_exec.jsonl`: one row per combo fill

`rfq_id`, `quote_id`, `maker_id`, `n_quotes`, `best_quote`, `second_quote`, `quote_created_ts`, `fill_ts`, `quote_age_s`, `minutes_to_first_tip`, `n_legs`, `n_games`, `max_legs_per_game`, `prod_ask`, `prod_ask_complete`, `fill_price`, `contracts`, `cost`, `fee`, `ln_maker`, `ln_struct`, `ln_resid`, `ln_fee`, `per_leg_haircut`, `slippage`, `dollar_drag`, `drag_maker`, `drag_fee`.

### 9.4 `calibration_wf.jsonl`: one row per cell per slate

`cell`, `prior_n`, `prior_resid`, `offset`, `n`, `hit`, `ask`, `brier_ask`, `brier_wf`, `brier_model`, `flag`, `status`.

### 9.5 `pattern_registry.jsonl`: append-only, one row per pattern per slate

`pattern`, `definition_version`, `legs`, `slots`, `hits`, `sum_ask`, `games`, `tickets_killed_share`, `first_seen`, `slates_seen_30d`, `cum_resid`, `cum_se`, `status`.

### 9.6 Validation rules

- `sport` outside NBA, NFL, NHL, NCAAB, NCAAF, MLB: the row is written to `out_of_scope.jsonl` and excluded from every table.
- A Kalshi ticket without Protected Picks, or a YES player prop without the protected series, is a standing-rule violation row in the report, and its legs are still graded.
- A null stays null. No field is defaulted to 0.

---

## 10. Prototype

`CLA-098_scripts/pm_two_sided.py`, standard library only, about 400 lines. **Not executed in this session.** Run `python3 -I pm_two_sided.py --selftest` and expect `SELFTEST PASS` before anything else.

| Function | Does | Report section |
|---|---|---|
| `distinct_legs` | Slots to distinct legs with exposure and kill share; drops non-core sports | 2 |
| `build_board` | Leg index and player-stat-side ladders, protected tickers mapped to their twin | 3 |
| `rung_counterfactual` | Safer and tighter rung per leg: board first, realized stat as fallback, `ladder_floor` when none exists | 3.1, 3.2 |
| `matched_player_pool`, `stratum` | Price-matched passed legs on other players | 3.3 |
| `classify_alternative` | The label in 3.6, with the capped-rung rule | 3.4, 3.6 |
| `ladder_displacement` | Same-player multi-rung groups, `later`, `bust_band` | 4.2 |
| `leg_clv` | Ask-to-ask and mid-minus-ask | 5 |
| `execution_row` | Log decomposition and dollar split | 6.2 |
| `walk_forward`, `brier`, `clustered_residual` | Expanding-window cells, flag, clustered SE | 7 |
| `dabble_slip` | Tier now and with fewer misses, both-sided half-point counts; raises on a slip that is not 16 legs | 8 |

Run: `python3 -I pm_two_sided.py --legs research/loss_autopsy/legs_all.jsonl --board research/claude_architect/reports/CLA-090_scripts/legs_fl.jsonl --out <dir> [--slate YYYY-MM-DD]`. It writes `leg_cf.jsonl`, `ladder_flags.jsonl` and `calibration_wf.json` under `--out` and nothing else. Expected values to check against, from the `jq` passes: walk-forward Brier 0.1062 (ask) and 0.1064 (cell offset) on 3,722 legs; 89 tighter-rung rows in `ladder_flags.jsonl` (56 NO, 33 YES). Small differences are possible because the prototype drops non-core sports before forming cells.

Integration order, as proposed diffs to the pipeline (none applied):

```
postmortem_pipeline.main
  after kalshi legs are loaded and graded:
    legs   = pm_two_sided.distinct_legs(slots)
    board  = pm_two_sided.build_board(board_rows)          # reuse pm_odds.forward_index rows
    for leg in legs:   write leg_cf row                    # 9.1
    write ladder_flags, pattern rows                       # 4
  in pm_odds.clv:        add closing ask, emit clv_ask     # 5
  in pm_execution.audit: add execution_row terms           # 6.2
  in pm_calibration:     add walk_forward status; gate candidates() on CONFIRMED
                         and on the standing-rule filter   # 7.3
  in render:             daily_report_template.md sections 2 to 9
```

---

## 11. Daily report template

The full template is `CLA-098_scripts/daily_report_template.md`. Its sections:

| # | Section | Rule that keeps it honest |
|---|---|---|
| 0 | Completeness gate | Stop and retry if any leg is ungraded; mark sections partial under 80% board coverage |
| 1 | Result in one table | Cash-outs in their own column, never as wins; dollars |
| 2 | Taken legs, both sides | Rescued misses printed beside hits the alternative would lose; payout cost per swap |
| 3 | Passed legs, both sides | Winners and losers in the same row; pass reason marked recorded or inferred |
| 4 | CLV per leg | Ask-to-ask as headline; in-game entries separate |
| 5 | Execution and maker | Four log terms per ticket; makers ranked on residual |
| 6 | Calibration and leakage | Walk-forward Brier beside the ask; status `OK`, `WATCH`, `CONFIRMED` |
| 7 | Pattern registry | Slates seen, cumulative residual and SE since first seen |
| 8 | Dabble slips | 16 legs each; tier now and with one fewer miss; half-point counts on hits and misses |
| 9 | Standing-rule check | Six sports; Protected Picks; protected series on YES props; 16 legs; tighter rung after a capped safer rung |
| 10 | Data gaps | Every dropped leg, with the reason |

---

## 12. Promotion criteria

All shadow. A component leaves shadow only on the stated test, evaluated once at the stated sample (no repeated looks).

| Component | Stays shadow until | Result today |
|---|---|---|
| `LADDER_AFTER_CAP` check in the pre-bet audit | The decision ledger records cap state; then 7 slates in shadow with every flagged case hand-checked and zero false positives. It enforces a standing rule, so no edge test applies | Cannot run: cap state is not logged |
| Player-stat-side exposure cap (one rung per player-stat-side per slate) | Owner decision. Evidence to bring: tighter rungs hit about 18 points under the safest rung on the same player (4.2) | Proposal only |
| Walk-forward cell offset as the working hit probability | 300 or more test legs and 40 or more games in the cell; Brier at least 0.0010 below the ask with a game-bootstrap 90% interval excluding zero | Fails overall (0.1064 against 0.1062). Protected YES is closest (0.1369 against 0.1377, 31 games) |
| Leakage flag to proposal | After the flag: 400 legs or 21 days, whichever comes first; clustered z of -2.33 or lower; Holm across open flags | No flag has reached its look |
| Pattern `WATCH` to `CONFIRMED` | Same single-look test on the pattern's cumulative residual; for `REUSE_8`, within protection strata | None |
| CLV as a selection input | 2,000 legs and 100 games per sport, monotone residual across the five buckets with a significant slope | Fails (non-monotone, 5) |
| Maker preference | 20 or more identified fills per maker; bootstrap interval for the difference in median `ln_resid` excludes zero | 20 identified fills in total |
| Dabble slip probability replacing the no-vig price | Walk-forward Brier below the no-vig price by 0.0010 on 300 legs per league-side | Fails in all four cells |

Power note [C]: a cell near 87% has a per-leg standard deviation of about 0.34. With a design effect near 1.5 from game clustering, 400 legs give an SE of about 2.1 pp, so the single look at z of -2.33 detects a true -5 pp leak about 54% of the time and a -3 pp leak about 19%, before the Holm adjustment. Small leaks will not be confirmed quickly, and that is the honest state of a ledger this size.

---

## 13. Not verified

- The prototype was not run. Its logic mirrors the `jq` programs, and its self-test encodes hand-checked cases, and neither is a substitute for execution.
- Ladder steps and floors are inferred from tickers on the board, not from Kalshi's listings. A series with an irregular ladder would mislabel `safer_exists`.
- The realized-stat counterfactual assumes the safer rung was listed and tradable. Only 168 legs have a quoted safer rung.
- The matched pool uses last pre-tip asks for both taken and passed legs, not the ask at each ticket build.
- The execution fit has no intercept, no maker term and a large residual. Its coefficients were fitted on all 246 fills and not out of sample; CLA-079 holds the walk-forward version of that curve.
- I did not trace why NBA `cal_p` sits within 7 pp of the Kalshi mid on every leg (noted in CLA-090). If it is price-anchored upstream, its near-tie with the ask in 7.2 is partly by construction.
- Dec 26 is not in the placed-leg ledger. Section 4.4 uses the pipeline's Dec 26 leg file for exposure only; I did not regrade it.
- Sharp-book CLV was not recomputed (parquet unreadable here); the pipeline's own coverage is 92 legs.
- The owner's BP-87 thresholds were not re-examined; CLA-074 section 4.7 covers that.

## Appendix: sources

| Item | Path |
|---|---|
| Existing pipeline | `research/loss_autopsy/postmortem_pipeline.py`, `pm_counterfactual.py`, `pm_execution.py`, `pm_calibration.py`, `pm_odds.py`, `POSTMORTEM_README.md` |
| Its outputs | `research/loss_autopsy/postmortems/postmortem_all.md`, `calibration_leakage_ledger.json`, `clv_execution_audit.json`, `feature_improvement_queue.jsonl` |
| Earlier designs | `CLA-015_two_sided_counterfactual_loop.md`, `cla-056_post_slate_two_sided_counterfactual_automation.md` |
| Gate | `research/live_snipe/preplacement_gate.py` (BP-87 block near line 3540; 4,060 lines at 5:50 PM PT) |
| Programs and extracts | `research/claude_architect/reports/CLA-098_scripts/` |
