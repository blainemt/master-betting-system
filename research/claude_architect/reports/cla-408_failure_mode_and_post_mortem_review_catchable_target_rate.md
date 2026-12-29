# CLA-408 — Failure-Mode and Post-Mortem Review: Catchable Target Rate (NFL-03)

**Worker:** Claude Architect, worker 2. **Written:** December 27, 2026, 9:24 to about 9:50 PM PT.
**Status:** research, spec and prototype only. Nothing here is wired into live tickets, Dabble slips or live model code. The December 27 research-only hold applies.
**Scope:** NFL receiving legs (receptions and receiving yards, standard and `*PROT` series) on settled Kalshi parlays from October 25 to December 26, 2026. No other sports appear in the receiving analysis. The ticket-level miss accounting counts every leg on those tickets, but only from the six core sports. Results for games on December 27 or later stay sealed: those tickets are excluded by leg date token, and the December 27 shadow rows carry `result: null`.
**Tools:** inline `jq` only. `python3` was refused in this runner, so the Python port in `CLA-408_scripts/` has never been executed. Every number below comes from a saved jq program (see `CLA-408_scripts/README.md`).

---

## 0. Summary

1. **Receiving legs did not decide these tickets. Ticket length did.** I found 130 settled parlays that carry NFL receiving legs, $382.92 staked. They held 5,571 legs and returned −$361.80 at settlement. Three won, against 1.79 expected at the asks on the 98 fully priced tickets. The average ticket missed 6.9 legs. Removing every receiving leg would still leave 5.3 misses per ticket, and only one ticket that has other legs left would have been rescued. All 56 tickets of 41 legs or more lost ($175.70; 0.12 wins expected at the asks).
2. **Within receiving legs, the failure is on the YES side, and price explains it.** Over the 565 graded unique receiving legs, NO ceilings hit 87.0% against a mean ask of 0.850. They are calibrated, and at ticket-leg level they missed 0.92 times what their asks implied. YES floors hit 72.9%. Placed YES legs under 85c hit 64.6% (99 legs). *PROT YES legs under 90c hit 59.5% (42 legs) against asks near 0.83. *PROT YES legs were the worst-calibrated receiving family: 41 misses at ticket-leg level where the asks implied 18.3 (2.24 times).
3. **Catchability itself is a minor failure mode, and the pre-game catch-rate proxies do not see it.** I split each missed YES floor into a volume shortfall (targets under 60% of the player's last-4 average), a catch shortfall (targets fine, catch rate more than 20 points under the shrunk prior) or another efficiency failure. Of 51 missed YES player-games, 25 (49%) were volume collapses, 9 (18%) catch shortfalls and 17 (33%) other. The pre-game shrunk catch rate was 0.644 on misses and 0.658 on hits. Every catch proxy (low catch-rate profile, catch-heat third) is null on 90%+ YES floors in the 2023–2026 walk-forward panel (|t| ≤ 1.25). On placed legs the signs are mixed and no contrast reaches |t| 2.2.
4. **The volume failures were team-level and mostly not visible before kickoff.** 71% of YES misses came in team-games where the team's WR/TE targets were under 95% of their prior-4 average. YES legs hit 59% when that ratio was under 0.75. Before kickoff the collapse rate is only weakly predictable: 22.5% for 6+ point favourites against 14–20% otherwise, and 28.9% after a quarterback change (n 38) against 16.4%.
5. **Fix that would have raised the leg hit rate (two-sided, held out of sample):** a pre-bet **price floor** on YES receiving legs. Veto a leg with no recorded ask, a standard leg under 85c or a *PROT leg under 90c. Kept YES legs hit **92.2%** (51 legs, 24 games) against a mean ask of 0.899 (Brier 0.072). Vetoed legs hit 68.6% (261 legs), a game-clustered gap of −23.6 points (t −5.0). Against each leg's own ask the vetoed legs ran 11.5 points short and the kept legs 2.2 points over (difference −13.8 points, t −2.3). Month by month, the sub-85c veto chosen on earlier months held in November and December. The cost is in multiplier: on the 90 tickets the veto touches it removes 346 winning ticket-legs along with 154 losing ones.
6. **What does not help:** a CLA-314 volume gate (it vetoes 289 of 291 placed YES legs), a one-leg-per-player cap (dropped legs hit 70%, the same as the base rate), a deepest-rung rule (Kalshi already prevents two rungs of one market on one ticket), and walk-forward probability offsets (Brier 0.1448 against 0.1437 raw in December). The same-team cap is variance policy, not an accuracy fix: same-team YES residual correlation on placed legs is r 0.05 ± 0.11, and CLA-314's walk-forward figure is 0.03 ± 0.045.
7. **Forward shadow (sealed):** the pre-bet lint on the 8:05 AM and 9:20 PM December 27 pools gives 102 rows: 17 PASS, 17 REVIEW, 68 VETO (all *PROT under 90c). These are the counts after a team-code fix; as first run, the split was 15 / 19 / 68. Of the placed December 27 tickets, 9 of 26 unique receiving legs were under 90c, and those tickets carry $22.06 of the $80.88 staked. 16 of 28 tickets had two or more receiving legs from one team-game. Their outcomes are not read here.

**Recommendation for Blaine (needs your yes before anything goes live):** add one line to the pre-bet audit: *PROT YES receiving legs need a side ask of at least 0.90 (mid about 0.885). Any leg whose receipt has no recorded ask should block the ticket. Keep NFL-03 catch features as shadow fields only. No catch-based veto or haircut is promotable.

---

## 1. Data, joins and leak controls

| Source | What I used | Rows |
|---|---|---|
| `data/real_kalshi_combos.jsonl`, `row_type: leg_grades` | Latest grade per **combo ticker** (deduping by `tag` merges 70 untagged rows), legs with outcome, `side_ask`, `model_p` | 205 raw rows → 136 tickets → 130 KXMVE parlays (6 single-market tickets dropped) |
| same file, `settlement` / `close` events | stake, settlement P&L per combo | 630 rows; no closes matched these 130 tickets |
| `CLA-219_scripts/feat_v2.jsonl` | As-of box twin per WR/TE player-game of 2026 (vol4, eligibility, shrunk catch rate `cr8`, catch heat, low-catch profile, QB change) plus realized targets, receptions, yards | 2,741 |
| `CLA-219_scripts/pg219.jsonl` | Raw player-games used to rebuild as-of features for the December 26 games (`nx_asof_dec26.jsonl`, same formulas as feat_v2) | 344 players |
| `CLA-219_scripts/gm_v2.jsonl` | Spread (positive = home favoured; checked: covariance with home margin +39, home wins 80% at 7+), total, week | 1,587 games |
| `CLA-219_scripts/wf_legs_v2.jsonl` | 30,564 walk-forward legs 2023–2026, box-model rated, for the large-sample check | |
| `CLA-314_scripts/volume_lookup.json` | Volume-gate lookup | |
| `data/prewarm_pool/pool_20261227T0805.json`, `…T2120.json` | Forward shadow inputs (prices only) | 102 receiving legs |

**Leak controls.** (a) Tickets are kept only if every leg's ticker date token is 26DEC26 or earlier. Anything containing a December 27+ leg is dropped before any outcome field is printed. (b) Every feature is as-of: feat_v2 uses strictly earlier games, and the December 26 rebuild uses games through December 25. (c) Realized targets and team target ratios appear only in the post-mortem attribution (section 4), never in a pre-bet rule. (d) The price-veto thresholds were tested month-forward (section 6.3).

**Join quality.** 512 of 570 unique legs join to a box row: 479 by date and name key, 33 through the December 26 rebuild. The 58 unjoined legs are mostly running backs, plus a few receivers missing from the weekly file. When I regraded from the box, the result agreed with Kalshi's grade on 473 of 475 legs.

**Ledger traps confirmed.** In `leg_grades`, `ticket_result` is the combo's own settlement (the 3 wins have zero misses). `research/loss_autopsy/legs_all.jsonl` is not used here because its `ticket_won` counts cash-outs as wins.

---

## 2. Ticket-level post-mortem

### 2.1 Where the 901 misses came from

| Ticket class (130 parlays) | Tickets | Stake | One-miss tickets |
|---|---:|---:|---:|
| A. Won (no misses) | 3 | $4.38 | — |
| B. Killed only by receiving misses | 6 | $12.29 | 1 |
| C. Receiving misses plus other misses | 86 | $288.30 | 0 |
| D. No receiving miss | 35 | $77.95 | 4 |

Five of the six class-B tickets were made entirely of receiving legs (November). Receiving legs were 18.9% of ticket-legs (1,054 of 5,571) and 24.1% of misses (217 of 901).

### 2.2 Excess misses against the asks (ticket-leg level, priced legs only)

| Family | Ticket-legs | Unique | Misses | Implied by asks | Excess | Ratio |
|---|---:|---:|---:|---:|---:|---:|
| NBA YES | 1,659 | 727 | 245 | 179.5 | +65.5 | 1.37 |
| **NFL receiving YES `*PROT`** | 157 | 58 | 41 | 18.3 | **+22.7** | **2.24** |
| NFL other YES | 197 | 97 | 53 | 32.9 | +20.1 | 1.61 |
| NFL other NO | 298 | 213 | 60 | 43.8 | +16.2 | 1.37 |
| NFL receiving YES standard | 279 | 109 | 60 | 57.1 | +2.9 | 1.05 |
| NFL receiving NO | 366 | 250 | 48 | 52.3 | −4.3 | 0.92 |
| NHL NO | 681 | 343 | 82 | 87.9 | −5.9 | 0.93 |
| NBA NO | 725 | 443 | 80 | 90.3 | −10.3 | 0.89 |

Per ticket-leg, *PROT receiving YES legs were the worst-calibrated family on these tickets.

### 2.3 Ticket length

| Legs per ticket | Tickets | Won | Mean misses | Stake | Settlement P&L | Wins expected at asks (fully priced) |
|---|---:|---:|---:|---:|---:|---:|
| ≤ 10 | 6 | 0 | 3.3 | $11.72 | −$11.72 | 0.38 (4 priced) |
| 11–20 | 12 | 1 | 5.3 | $75.30 | −$70.89 | 0.29 (4) |
| 21–40 | 56 | 2 | 6.6 | $120.20 | −$103.49 | 1.00 (45) |
| 41+ | 56 | 0 | 8.0 | $175.70 | −$175.70 | 0.12 (45) |

Quartiles of ticket length: 30 / 37 / 52, maximum 150. The tickets won about what their asks implied (3 against 1.79). They lost because they were long, not because receiving legs were mispriced on average.

---

## 3. Placed receiving legs: hit rate and calibration

Unique legs (one row per ticker and side). Five voids are excluded: four *PROT YES and one standard YES. `hit_a` is the hit rate on the legs that have a recorded ask.

| Cell | Legs | Player-games | Hit | Legs with ask | Mean ask | hit_a | Brier (ask) | Brier (model_p) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 565 | 329 | 78.9% | 417 | 0.834 | 81.5% | 0.135 | 0.118 (231 legs) |
| NO ceilings | 253 | 168 | 87.0% | 250 | 0.850 | 86.8% | 0.100 | 0.112 |
| YES standard | 219 | 177 | 72.1% | 109 | 0.784 | 76.1% | 0.169 | 0.138 |
| YES `*PROT` | 93 | 44 | 73.1% | 58 | 0.859 | **69.0%** | **0.219** | 0.100 (19) |

YES legs by contract type and ask band:

| YES cell | Legs | Player-games | Hit | Mean ask | Brier |
|---|---:|---:|---:|---:|---:|
| Standard, ask < 0.85 | 74 | 63 | 68.9% | 0.737 | 0.212 |
| Standard, 0.85–0.90 | 27 | 26 | 92.6% | 0.868 | 0.071 |
| Standard, 0.90–0.96 | 7 | 7 | 85.7% | 0.924 | 0.123 |
| Standard, 0.96+ | 1 | 1 | 100% | 0.990 | 0 |
| `*PROT`, ask < 0.85 | 25 | 22 | **52.0%** | 0.801 | 0.313 |
| `*PROT`, 0.85–0.90 | 17 | 13 | **70.6%** | 0.873 | 0.233 |
| `*PROT`, 0.90–0.96 | 11 | 10 | 90.9% | 0.922 | 0.081 |
| `*PROT`, 0.96+ | 5 | 5 | 100% | 0.968 | 0.001 |

NO ceilings by ask band: under 0.80, 67.3% (ask 0.651); 0.80–0.85, 82.6% (0.819); 0.85–0.90, 92.5% (0.872); 0.90–0.95, 95.2% (0.922); 0.95+, 94.3% (0.962). Every band is within about 5 points of its ask.

By month, YES legs hit 63.6% in October (33 legs, mostly unpriced), 75.0% in November (ask 0.783 where known) and 72.5% in December (ask 0.840). December YES legs fell 10.9 points short of their asks. That matches CLA-394's December YES-floor regime across sports. Only two games carried both standard and *PROT YES receiving legs at 85c+, so a protected-contract effect cannot be separated from that regime here. CLA-394 found +0.4 points (SE 5.2) for protected minus standard within the same games on NBA.

---

## 4. Failure-mode decomposition (the catchable-target question)

### 4.1 Volume, catch or efficiency

I used the 258 YES legs and 216 NO legs joined to a 2026 box row with realized stats. Definitions:
- `V`, volume collapse: realized targets < 0.6 × vol4. vol4 is the mean targets over the last 4 games before this one.
- `C`, catch shortfall: not V, targets > 0, and receptions/targets < cr8 − 0.20. cr8 is the shrunk catch rate over the prior 8 games.
- `E`: anything else (enough targets and catches; yards per catch or depth fell short).

| Group (unique player-games) | n | V | C | E | Targets / vol4 | Realized catch rate | Pre-game cr8 |
|---|---:|---:|---:|---:|---:|---:|---:|
| YES misses | 51 | **25 (49%)** | 9 (18%) | 17 (33%) | 0.61 | 0.505 | **0.644** |
| YES hits | 128 | 17 (13%) | 10 (8%) | 101 (79%) | 1.07 | 0.718 | **0.658** |
| NO misses (legs) | 27 | 0 | 1 | 26 | 1.61 | 0.744 | 0.655 |
| NO hits (legs) | 189 | 40 | 24 | 125 | 1.10 | 0.643 | 0.652 |

On this record, NFL-03 corresponds to the catch-shortfall column. It accounts for about one YES miss in five, and the as-of catch rate that would have to predict it barely differs between misses and hits (0.644 against 0.658). Missed YES floors are mostly volume failures. NO ceilings break on volume spikes: their misses ran 1.61 times normal targets.

### 4.2 Team volume

Team ratio = the team's WR/TE targets in the game divided by its mean over the prior 4 team-games (2026, through December 25).

| Team ratio | YES legs | Player-games | Hit | Mean ask |
|---|---:|---:|---:|---:|
| < 0.75 | 78 | 51 | **59.0%** | 0.802 |
| 0.75–0.95 | 51 | 40 | 68.6% | 0.781 |
| 0.95–1.15 | 74 | 45 | 83.8% | 0.817 |
| ≥ 1.15 | 56 | 35 | 85.7% | 0.788 |

70.6% of YES misses came in team-games with a ratio under 0.95, against 49.8% of all YES legs. 49 of 111 team-games with YES legs had a miss. 10 team-games where two or more players missed hold 39 of the 86 YES misses. Two of them:
- KC, December 21 (NE at KC): 14 legs on 4 players, 9 misses across 26 ticket copies; team ratio 0.71.
- WAS, December 26 (WAS at MIN): 14 legs on 3 players, 6 misses across 53 ticket copies. Stefon Diggs missed all four of his legs (receptions 2+ on 12 tickets at 0.87, and three yards rungs).

**Pre-game predictability of a team collapse** (392 team-games of 2026; P(ratio < 0.75)):

| Pre-game state | Team-games | Mean ratio | P(< 0.75) |
|---|---:|---:|---:|
| Underdog by 6+ | 71 | 1.011 | 19.7% |
| Underdog by < 6 | 125 | 1.058 | 14.4% |
| Favourite by < 6 | 125 | 1.027 | 16.8% |
| Favourite by 6+ | 71 | 0.961 | 22.5% |
| Starter differs from previous main passer | 38 | 0.957 | 28.9% |
| Same starter | 354 | 1.029 | 16.4% |
| Implied team total < 20 / 20–23 / 23–26 / 26+ | 101 / 111 / 104 / 76 | 1.01 / 1.05 / 1.02 / 1.00 | 20.8% / 14.4% / 18.3% / 17.1% |

The base rate is about 17%, and no pre-game state lifts it much. The quarterback-change state is the strongest (×1.8) but is rare and is known for certain only when the starter is announced. CLA-219 found no announced-starter source on disk.

### 4.3 Primary attribution of every placed miss

Stage S2 (`s2_attribution.jq`, output `postmortem_attrib.jsonl`, schema `cla408.rec_attrib.v1`) tags each graded leg and assigns one primary cause in this order. Pre-bet causes come first: `NO_PRICE`, `PRICE_FLOOR` (*PROT < 0.90 or standard < 0.85), `NONFLOOR_RUNG`. Game causes follow: `TEAM_VOLUME_LOW`, `PLAYER_VOLUME_LOW`, `CATCH_SHORTFALL`, `EFFICIENCY`. `NO_BOX_JOIN` covers legs with no box row.

| YES primary cause | Misses | Ticket copies | Hits in same class |
|---|---:|---:|---:|
| pre_bet: NO_PRICE | 42 | 50 | 103 |
| pre_bet: PRICE_FLOOR | 40 | 104 | 76 |
| pre_bet: NONFLOOR_RUNG | 0 | 0 | 2 |
| game: TEAM_VOLUME_LOW | 4 | 11 | 8 |
| game: other classes | 0 | 0 | 37 |

Only 4 YES misses passed every pre-bet price check:
- Josh Downs, receptions 2+ *PROT, December 21, ask 0.913; 2 targets in a 0.71-ratio game.
- Chris Godwin, 10+ yards, November 1, ask 0.91; 1 target, team ratio 0.09, which looks like an in-game exit.
- DK Metcalf, 20+ yards, November 1, ask 0.86; 6 targets, 1 catch.
- Tre Tucker, 15+ yards, November 1, ask 0.86; 1 target.

Multi-label tag rates, share of misses against share of hits:

| Tag (YES) | % of misses | % of hits | Hit rate when tagged |
|---|---:|---:|---:|
| NO_PRICE | 48.8 | 45.6 | 71.0% |
| PROT_BELOW_90 | 19.8 | 11.1 | 59.5% |
| STD_BELOW_85 | 26.7 | 22.6 | 68.9% |
| NONFLOOR_RUNG (receptions 5+ / yards 50+) | 26.7 | 13.7 | 57.4% |
| TEAM_CLUSTER (post-game) | 45.3 | 18.1 | 51.3% |
| TEAM_VOLUME_LOW (post-game) | 37.2 | 20.4 | 59.0% |
| PLAYER_VOLUME_LOW (post-game) | 41.9 | 8.8 | 35.7% |
| CATCH_SHORTFALL (post-game) | 10.5 | 7.1 | 64.0% |

`NO_PRICE` legs hit 71%, near the YES average. So "no recorded ask" is an audit gap: these legs cannot be audited, but they were not especially bad. Among NO misses, 33% had a target spike (against 19% of NO hits) and 42% were cold-streak flagged (against 27%).

---

## 5. Were the misses predictable before kickoff? (counterfactual features)

### 5.1 Placed YES and NO legs, game-clustered contrasts (70 game clusters)

| Contrast | Flagged / rest | Hit flagged | Hit rest | Difference | t |
|---|---:|---:|---:|---:|---:|
| YES, low-catch profile (cr8 under its position cut) | 88 / 203 | 63.6% | 76.8% | −13.2 | −1.65 |
| same, against each leg's ask | 41 / 116 | | | −11.2 | −1.12 |
| YES, catch-heat cold third | 121 / 170 | 67.8% | 76.5% | −8.7 | −1.18 |
| YES, catch-heat middle third | 58 / 233 | 86.2% | 69.5% | +16.7 | +2.18 |
| YES, WR (against TE) | 211 / 80 | 69.7% | 81.3% | −11.6 | −1.68 |
| YES, non-floor rung | 53 / 238 | 58.5% | 76.1% | −17.6 | −1.98 |
| YES, vol4 < 6 | 124 / 167 | 71.0% | 74.3% | −3.3 | −0.49 |
| NO, cold third | 74 / 143 | 81.1% | 90.9% | −9.8 | −1.98 |
| NO, cold third, against ask | 72 / 142 | | | −6.2 | −1.53 |
| NO, cold third, ask ≥ 0.85, against ask | 43 / 90 | 90.7% | 96.7% | −6.2 | −1.37 |
| NO, low-catch profile, against ask | 63 / 151 | | | −2.4 | −0.49 |

### 5.2 The same flags in the 2023–2026 walk-forward panel (box-model rated legs, 70 week clusters)

| Contrast (gap to rating, flagged minus rest) | Flagged / rest | Difference | t |
|---|---:|---:|---:|
| 90%+ YES floor, yards, low-catch profile | 313 / 1,314 | −1.8 pts | −1.08 |
| 90%+ YES floor, receptions, low-catch profile | 249 / 1,417 | 0.0 | 0.01 |
| 90%+ YES floor, yards, cold third | 735 / 892 | −1.4 | −1.25 |
| 90%+ YES floor, receptions, cold third | 733 / 933 | −0.8 | −0.74 |
| 90%+ YES floor, yards, middle third | 374 / 1,253 | −0.1 | −0.07 |
| 90%+ YES floor, receptions, middle third | 395 / 1,271 | +1.3 | +0.91 |
| 90%+ NO ceiling, cold third (all markets) | 4,906 / 8,974 | −1.4 | **−2.72** |

The one placed-leg contrast past |t| 2, YES middle third at +16.7, has no walk-forward support. I read it as noise among the roughly 30 contrasts in this brief. The low-catch profile points the right way in both samples but is not significant in either. The cold-streak NO effect is real but small (−1.4 points over 13,880 legs). By season it was −1.4, −2.1, −1.3 and −0.8 points (2023–2026, flagged minus rest), so it was smallest in 2026. CLA-219 reached the same verdict: use it as a tie-break order, not a haircut.

### 5.3 Pre-game volume proxies on placed YES legs (258 legs)

| Proxy | Bands (hit rate) |
|---|---|
| Minimum of last-4 targets | ≤2: 77.2%; 3–4: 78.9%; 5–6: 70.4%; 7+: 57.9% |
| Coefficient of variation of last-4 targets | <0.25: 64.1%; 0.25–0.45: 75.7%; 0.45–0.65: 79.7%; 0.65+: 70.6% |
| Team spread | dog 6+: 77.8%; dog: 79.5%; fav <6: 71.8%; fav 6+: 66.1% |
| Implied team total | <20: 81.3%; 20–23: 76.7%; 23–26: 67.0%; 26+: 72.1% |

None of these is monotone in the useful direction, and higher-volume receivers were placed on tighter rungs. The walk-forward panel shows 90%+ floors on 7+ point favourites at +1.7 points over their rating (CLA-314), the opposite of the placed record. No pre-game volume veto is supported.

---

## 6. Two-sided counterfactuals

### 6.1 Ticket-level rule replays (130 tickets; drop the flagged legs and keep the rest)

"Mult. lost" is the mean factor by which the dropped winning legs (with known asks) would have shrunk the payout of each touched ticket.

| Rule | Legs dropped | Misses dropped | Hits dropped | Tickets touched | Rescued | Mean misses after | Mult. lost |
|---|---:|---:|---:|---:|---:|---:|---:|
| R1 YES ask < 0.85 | 275 | 77 | 196 | 56 | 0 | 6.34 | ×2.48 |
| R1b YES ask < 0.85 or no ask | 442 | 127 | 308 | 73 | 0 | 5.95 | ×2.01 |
| R2 one YES receiving leg per team-game (keep highest ask) | 275 | 55 | 218 | 64 | 0 | 6.51 | ×1.65 |
| R3 YES non-floor rung | 69 | 28 | 39 | 28 | 0 | 6.72 | ×1.14 |
| R4 CLA-314 volume gate | 661 | 163 | 491 | 109 | 0 | 5.68 | ×1.93 |
| R5 NO cold third at ask < 0.95 | 84 | 19 | 65 | 42 | 0 | 6.78 | ×1.36 |
| R6 all YES receiving | 664 | 165 | 492 | 109 | 0 | 5.66 | ×1.93 |
| R7 all receiving | 1,054 | 217 | 830 | 130 | 1 | 5.26 | ×2.52 |
| R8b one YES leg per player (receptions over yards) | 64 | 17 | 45 | 24 | 0 | 6.80 | ×1.20 |
| **V1 price floor (no ask, std < 0.85, *PROT < 0.90)** | 500 | 154 | 346 | 90 | 0 | — | — |

Baseline: 6.93 misses per ticket. No receiving rule turns a loser into a winner, because the losers had other misses. The fixes below raise per-leg hit rates, which matters for shorter tickets.

### 6.2 Unique-leg view of the recommended price floor

| | YES legs | Hit | Mean ask | Brier (ask) |
|---|---:|---:|---:|---:|
| Kept by V1 | 51 (24 games) | **92.2%** | 0.899 | 0.072 |
| Vetoed by V1 | 261 | 68.6% | (0.771 on 116 priced; hit 65.5% on those) | |
| Kept by V2 (V1 with *PROT ≥ 0.96) | 40 | 92.5% | 0.893 | |

The kept-minus-vetoed hit-rate gap is −23.6 points (SE 4.7, t −5.0, 73 game clusters). On priced legs only, the gap is −26.6 points (t −4.5, 39 games). Measured against each leg's own ask, vetoed legs ran −11.5 points and kept legs +2.2 (difference −13.8, SE 6.0, t −2.3). The raw gap is mostly price, which is expected. The gap against ask is the quality evidence, and it is short of t 3. At ticket-leg level, the vetoed priced legs missed 104 times where their asks implied 70.1.

Passed-winner cost: V1 drops 179 unique winning YES legs (346 ticket copies). These are winners the rule would have passed up. No pool or tracker snapshot with receiving quotes exists before December 26, so I cannot measure whether better legs were available on the same slates. CLA-314's walk-forward class (deepest rung, 10+ targets per game, box-model rating 0.96+) hit 96.4% on 909 legs, so such legs exist most weeks.

### 6.3 Chronological check (month walk-forward)

The rule "veto standard or *PROT YES under 85c" was fixed in advance. Per-class offsets were fitted on earlier months only, with shrinkage of 20 legs toward the global offset.

| Test month | Priced legs | Brier raw ask | Brier offset-adjusted | Vetoed YES: n / hit / ask | Kept YES: n / hit / ask |
|---|---:|---:|---:|---|---|
| November (train October) | 245 | 0.1291 | 0.1292 | 57 / 68.4% / 0.739 | 25 / 88.0% / 0.882 |
| December (train Oct–Nov) | 165 | 0.1437 | 0.1448 | 38 / 60.5% / 0.778 | 40 / 85.0% / 0.899 |

Offsets do not help, so use the price as the probability. The veto is a selection rule. It held out of period in both months, and the vetoed legs ran 5.5 and 17.3 points under their own asks.

### 6.4 Rung stacking across tickets

Across tickets, 59 player-market groups were placed at more than one rung. The deepest rung hit in 46 of them. 25 of the 79 tighter-rung legs missed, 9 of them while the deeper rung hit. Kalshi already prevents two rungs of one market on one ticket (R8a dropped nothing). The standing rule against moving to a tighter rung on the same player holds, but it is a wave-construction rule.

### 6.5 Dependence

On placed YES legs priced at their ask, using the deepest rung per player-game:
- Same-team pairs: residual r +0.046 ± 0.106 (76 pairs, 27 games). Both missed 6.6% of the time, where the asks implied 3.5%.
- Opposing-team pairs: r +0.157 ± 0.169 (88 pairs, 22 games).

With CLA-314's walk-forward teammate figure (0.03 ± 0.045), the same-team dependence is small. The visible clusters (KC, WAS) are consistent with chance plus a small team-volume factor. A same-team cap changes variance, not expected hit rate (CLA-314: 14 of 264 blocks lost under one-per-player against 10 of 274 for copying the best legs).

### 6.6 Placement timing (added after the sibling CLA-407 extract landed mid-run)

CLA-407's `dec_nfl_legs_v2.jsonl` timestamps 864 December NFL ticket-legs from their order ids and marks each one PRE, LIVE or UNK. It covers 472 graded receiving ticket-legs:

| Receiving ticket-legs, December | Ticket-legs | Unique | Hit | Mean ask | Median hours before kickoff |
|---|---:|---:|---:|---:|---:|
| YES, placed pre-game | 182 | 76 | 80.8% | 0.857 | 1.97 |
| YES, placed in play | 46 | 30 | **58.7%** | 0.867 | −0.81 (after kickoff) |
| YES, timing unknown | 92 | 78 | 70.7% | 0.833 | — |
| NO, pre-game | 112 | 73 | 90.2% | 0.858 | 0.59 |
| NO, in play | 32 | 23 | 78.1% | 0.856 | −0.42 |

On unique priced YES legs, in-play legs ran 23.6 points under their asks (23 legs, **5 games**) and pre-game legs 10.8 points under (60). The difference is −12.8 points (SE 16.1, t −0.8). The direction matches CLA-407 and the standing preference for early pre-game tickets, but five games cannot carry a claim. The lint's `VETO_NOT_PREGAME` covers it. Once *PROT ≥ 0.90 is applied, the timing split shrinks to 6 in-play legs at 83% against 14 pre-game legs at 86%.

---

## 7. Forward shadow on the December 27 pools (sealed)

Stage S1 (`s1_prebet_lint.jq`, output `shadow_prebet_lint_dec27.jsonl`, schema `cla408.rec_prebet_lint.v1`) ran on the 99 receiving legs of the 8:05 AM pool and the 3 of the 9:20 PM pool. All 102 are pre-game *PROT YES floors, and 93 joined to as-of box features.

| Decision | Rows (as run) | Rows (team-code fix, `shadow_prebet_lint_dec27_fixed.jsonl`) | Codes |
|---|---:|---:|---|
| VETO | 68 | 68 | VETO_PROT_BELOW_90 (68) |
| REVIEW | 19 | 17 | REVIEW_WIDE_QUOTE (39 tags overall), REVIEW_NO_VOLUME_HISTORY (11: 9 running backs with no WR/TE row, plus Denzel Boston and Brenton Strange, who are not eligible), REVIEW_TEAM_MISMATCH (2 as run, 0 after the fix) |
| PASS | 15 | 17 | e.g. Chris Olave receptions 3+ (0.90/mid 0.885, vol4 8.75), Zay Flowers receptions 3+ (0.91), George Pickens receptions 3+ (0.91), Garrett Wilson receptions 2+ (0.95), Brock Bowers receptions 3+ (0.96), CeeDee Lamb 40+ yards (0.90), George Kittle 20+ yards (0.96); after the fix also Keenan Allen's two legs |

**Team-code defect (found by the packaging pass).** The ticker split takes a three-letter team prefix whenever the game string starts or ends with it. That misreads a player whose first initial follows a two-letter team code: `SFKALLEN10` in `SFKC` was read as team "SFK". The fixed stage (`s1_prebet_lint_fixed.jq`, ported in `rec_postmortem_lint.py`) checks that the prefix is one of the two team codes in the game string. In the graded panel the same defect hit 6 of 570 legs (Christian Watson as "GBC", Chris Olave as "NOC" three times, Chris Godwin as "TBC"). All 6 fell into the unjoined group (5 NO, of which 3 hit, plus 1 unpriced YES win), so no YES feature contrast, price cell or veto count above changes by more than one leg.

Placed December 27 tickets, prices only (combo_fill receipts, `slate_date` 2026-12-27): 28 tickets, $80.88. 20 carry receiving legs: 92 ticket-legs on 26 unique legs, all asks recorded. **9 unique legs (31 ticket-legs) were under 0.90**, on tickets carrying $22.06. 16 tickets had two or more receiving legs from one team-game. After the team-code fix, the most from one team-game per ticket was 0 on 8 tickets, 1 on 4, 2 on 14, 3 on 1 and 4 on 1. These rows are the sealed forward test for V1. Grade them only after Blaine lifts the hold on December 27+ results.

CLA-394's regime gate G1 is ON for December 28 (YES floors at 85–96c ran −4.9 points over the last three slates). V1 is consistent with it and stricter on receiving.

---

## 8. Fixes, ranked by effect on winning each leg

| # | Fix | Applies to | Evidence | Status |
|---|---|---|---|---|
| F1 | **Price floor:** *PROT YES receiving needs side ask ≥ 0.90 (mid ≥ 0.885). Standard YES receiving < 0.85 stays out; standing orders already require *PROT on every YES player prop. | Pre-bet audit, prewarm pool filter | Kept 92.2% at 0.899 (51 legs); vetoed 68.6%; gap against ask −13.8 points, t −2.3; month-forward hold in November and December | Proposal; paper-track, then ask Blaine |
| F2 | **Block a ticket whose pre-bet receipt lacks a leg ask/bid.** 145 of 312 unique YES legs (46%) had no recorded ask. | Pre-bet snapshot / audit | Unauditable; violates the "immutable pre-bet snapshot" order | Audit hygiene; no research promotion needed |
| F3 | **Floor rungs only for YES receiving** (receptions 2–4, yards 15–40); receptions 5+ and yards 50+ count as breakout legs. | Leg classifier | Non-floor YES 58.5% hit (t −2.0) | Proposal |
| F4 | **At most one YES receiving leg per team-game per ticket**, unless the second is a different market of a player already on the ticket and both pass F1. | Ticket lint (variance) | Same-team r 0.05 ± 0.11; 45% of misses in multi-miss team-games; R2 is neutral on hit rate | Variance policy, Blaine's call |
| F5 | NFL-03 catch features (cr8, catch-heat third, low-catch profile, expected catchable targets) stay **shadow fields only**. No veto, no haircut. | Shadow feed | Null on walk-forward floors; placed-leg contrasts \|t\| < 1.7 | Final for this topic |
| F6 | When a NO receiving ceiling is ever used again: order cold-streak receivers last. | Shadow ordering | Walk-forward −1.4 points, t −2.7, fading in 2026 | Moot while player NO ceilings are barred by standing order |
| F7 | Ticket length. Not receiving-specific, but it decides the ticket: 41+ leg tickets went 0 for 56. | Rung design | Section 2.3; CLA-394 tick grid | Pointer only; multipliers are Blaine's |

**Dabble (16-leg slips).** No graded Dabble NFL receiving legs are readable in this runner: `research/freebuff_runs/dabble_hedge_legs.csv` is gone, and CLA-129 counted 6 legs in `CLA-088_scripts/legs_u.jsonl`. For NFL receiving legs on a 16-leg slip, I suggest applying F1 on the Kalshi mid of the same rung as an input check (mid ≥ 0.885 for a floor). That rests on Kalshi evidence only.

---

## 9. Exact definitions, thresholds and pseudocode

**Leg fields** (from the pool or receipt; ticker `SERIES-YYMMMDDAWAYHOME-TEAMINITIALSURNAMEJERSEY-RUNG`):
- `protected` = pool `protected` or the series contains `PROT`. `market` = `recy` if the series contains `YDS`, else `rec`.
- `rung_index`: receptions 2/3/4 → 0/1/2; yards ≤15 / ≤25 / ≤40 → 0/1/2; otherwise null (non-floor).
- `ask` = `side_ask`, `bid` = `side_bid`, `mid` = (ask + bid)/2, `width` = ask − bid.
- `team` = the first 3 letters of the player code if the game string starts or ends with them, else the first 2. Aliases: JAC→JAX, LAR→LA.
- As-of features (shadow only), over the player's prior games of this and the previous season:
  - `vol4` = mean targets over the last 4 games.
  - `np` = number of prior games; `elig` = np ≥ 4 and vol4 ≥ 3.
  - `cr8` = (rec8 + kb·π)/(tgt8 + kb), with WR kb 47, π 0.6424 and TE kb 195, π 0.6799.
  - `catch_heat` = croe8 − croe16, depth-adjusted, with fixed thirds (WR −0.0025 / 0.0035; TE −0.0084 / 0.0027).
  - `profile_cold_catch` = cr8 < 0.619 (WR) / 0.680 (TE).
  - `exp_catchable_tgts` = vol4 × cr8.

**Pre-bet lint S1:**
```
for leg in pool_receiving_legs:
    veto = []
    if leg.side == "no":                       veto += VETO_PLAYER_NO_CEILING     # standing order
    if leg.side == "yes" and not protected:    veto += VETO_YES_NOT_PROT          # standing order
    if ask is None:                            veto += VETO_NO_PRICE              # F2
    if side == "yes" and protected and ask < 0.90: veto += VETO_PROT_BELOW_90     # F1
    if side == "yes" and rung_index is None:   veto += VETO_NONFLOOR_RUNG         # F3
    if phase != "pregame":                     veto += VETO_NOT_PREGAME
    review = []
    if width > 0.05:                           review += REVIEW_WIDE_QUOTE
    if no box row or not elig:                 review += REVIEW_NO_VOLUME_HISTORY
    if box team != ticker team (after aliases): review += REVIEW_TEAM_MISMATCH
    decision = VETO if veto else REVIEW if review else PASS
    order_key = -mid        # rank by mid (CLA-204); catch features are never used to order YES floors
```

**Ticket lint S3** (proposed ticket, receiving legs only):
```
TEAM_GAME_CAP if count(YES receiving legs with the same game_key:team) > 1     # F4, variance flag
PLAYER_CAP    if count(legs with the same game_key:player) > 1                 # CLA-314
NO_PRICE_BLOCK if any receiving leg has ask None                                # F2
```

**Post-mortem attribution S2** (graded legs, after settlement): tags and primary order as in section 4.3. Thresholds: team ratio < 0.75 (YES) or > 1.25 (NO); player targets < 0.6 × vol4 (YES) or > 1.5 × vol4 (NO); catch shortfall when receptions/targets < cr8 − 0.20.

## 10. Shadow-output schemas

`cla408.rec_prebet_lint.v1`, one row per pool leg:
`schema, promoted (false), generated_pt, ticker, side, protected, market, rung, rung_index, player, team, game_key, start_utc, phase, ask, bid, mid, width, model_p, team_game, shadow_features {vol4, last4_tgt, np, cr8, catch_heat_third, profile_cold_catch, exp_catchable_tgts, last_g}, veto[], review[], decision, order_key, result (null until graded)`.

`cla408.rec_attrib.v1`, one row per graded leg:
`schema, tk, side, prot, mk, rung, d, ev, tm, ask, model_p, y, n_tickets, vol4, cr8, third, prof, team_tgt_ratio, act_tgt, act_rec, act_recy, tags[], primary`.

## 11. Promotion criteria and multiple-testing ledger

**F1 (price floor).** It is an audit rule that enforces a probability floor Blaine already uses. It still goes to Blaine before any live change.
- Paper-track every pool receiving leg the lint vetoes or passes, as single-contract shadows, and grade them after settlement.
- Promote only if the forward record shows kept-minus-vetoed (against ask) with game-clustered **t ≥ 3.0**, and kept legs within 2 points of their ask or better.
- With an observed effect of −13.8 points and per-leg SDs near 0.27 and 0.46, clustering inflation about 1.5 needs roughly 100 legs per arm: four to six NFL slates.
- Holdout: the sealed December 27 pool rows and receipts (section 7) are the untouched holdout. Grade them first, once results may be opened.

**F3.** Same procedure. Current t −2.0.

**F4.** Variance policy, not a probability claim. Blaine decides; no t-stat bar applies.

**F5 and F6.** No promotion. Catch features stay logged.

**Ledger for this brief (count every look):**
- 11 placed-leg contrasts (5.1).
- 7 walk-forward contrasts (5.2).
- 4 volume-proxy banding passes (5.3).
- 4 team-volume pre-game cuts (4.2).
- 10 ticket rule replays (R1–R8b and V1).
- 2 unique-leg veto variants (V1, V2).
- 1 month-forward veto test with a shrunk-offset arm.
- 1 dependence pass.
- 1 placement-timing contrast (6.6).

That is 41 looks. The only results above |t| 2.5 are the V1 raw gap (t −5.0, mostly price), the priced-only gap (−4.5) and the walk-forward cold-NO tilt (−2.7), which is consistent with CLA-129/219.

## 12. Limitations

- Placed legs are selected and clustered. 565 graded legs come from 329 player-games and about 70 games. Most December YES legs sit on three slates (December 20–21, 25, 26).
- The *PROT and December-regime effects are confounded (section 3).
- 46% of YES legs lack a recorded ask, so price-band cells use the priced subset.
- The FTN `is_catchable_ball` charting field remains unreadable (outside the allowed directory). Every catch feature is a box-score proxy, as in CLA-129/219.
- The volume decomposition needs a box row. December 26 legs (33 joined) have as-of features but no realized targets on disk, so they are absent from 4.1 and 4.2. Players with zero targets may be missing from the weekly file.
- No pool or tracker quotes for receiving legs exist before the evening of December 26. Passed winners are measured only through the vetoed legs that were placed, plus the walk-forward panel.
- The 0.90 *PROT threshold was chosen after looking at section 3. It is supported by the month-forward 85c test and by the cross-sport CLA-276/296/394 work, but the forward test in section 11 is what decides it.

## 13. Files (`research/claude_architect/reports/CLA-408_scripts/`)

`lg_rec_raw.jsonl`, `settle_rows.jsonl`, `tickets.jsonl` (130 parlays plus 6 singles, latest grade per combo), `rec_legs_unique.jsonl`, `rec_legs_feat.jsonl`, `rec_legs_feat2.jsonl` (570 unique receiving legs with as-of features, last-4 targets, spread and total), `nx_asof_dec26.jsonl`, `leg_cells.json`, `feat_cells.json`, `placed_contrasts.jsonl`, `wf_floor_contrasts.jsonl`, `miss_decomp.jsonl`, `yes_volume_cells.jsonl`, `team_volume_cells.json`, `team_volume_pregame.json`, `ticket_counterfactuals.jsonl`, `ticket_counterfactuals_r8.jsonl`, `ticket_size_cells.json`, `excess_misses_by_family.jsonl`, `wf_month_veto.json`, `placed_pair_corr.json`, `veto_v1_v2.jsonl`, `veto_v1_contrast.json`, `postmortem_attrib.jsonl`, `attrib_tag_rates.json`, `shadow_prebet_lint_dec27.jsonl`, `s1_prebet_lint.jq`, `s2_attribution.jq`, the Python port and its tests (never executed), and `README.md` with every program.
