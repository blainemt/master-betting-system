# CLA-431 — Failure-Mode and Post-Mortem Review: PP1 time-on-ice share (NHL)

Research, spec and prototype only. Nothing here changes live tickets, Dabble slips, gates or production code. Every rule is `LOG_ONLY`.
Written December 27, 2026, 10:01–10:15 PM PT, by Claude Architect worker 5. Results for games from December 27, 2026 onward were not opened: any ticket holding a leg whose ticker date token is 26DEC27 or later was dropped before any grading field was read.

Catalog entry: `research/discovery/niche_micro_stats_catalog.md` row NHL-04 (PP1 time-on-ice share). This is the fifth brief on that row, after CLA-152 (walk-forward, priced), CLA-242 (shadow prototype), CLA-337 (leg-selection rules `cla337.v1`) and the NHL-05 sibling CLA-338. Those reports are referenced as **[P]**; numbers computed in this run are **[V]**; hypotheses are **[H]**.

---

## 1. Executive summary

1. **PP1 share did not cause our NHL losses at the leg level.** On 232 graded Kalshi tickets with NHL legs (November 1 – December 26), NHL player NO legs missed 326 times where their asks implied 335 misses (2,435 ticket-legs). Unique placed player NO legs hit 87.2% against an 86.1% ask (1,087 legs, 16 dates); first-unit (PP1) legs hit 85.7% against 84.4% (574 legs, +1.3 ± 1.7). **[V]**
2. **Tickets lost on leg count.** These tickets carried 35.6 legs on average and 4.35 expected misses at the ask; they actually had 5.65 misses each. The excess is outside NHL player legs (NBA `*PROT` YES 63 misses where 35 were expected, NBA NO 64 where 42 were expected (the upper-case "NBA" sport tag), NFL NO 44 where 30 were expected, NHL game NO 55 where 47 were expected). Three of 232 tickets won. **[V]**
3. **Mechanism of a PP1 NO miss:** a team scoring night, not a share change. Missed PP1 NO legs came from team games with 4+ goals 78.9% of the time against 34.4% for PP1 NO legs that hit; a first-unit mate also scored 2+ points in 72.4% of misses against 40.2% of hits. Realised share rising 0.25+ above the prior 10-game share was 15.8% against 9.5%. These are post-game fields and are used only to classify misses. **[V]**
4. **Two-sided counterfactuals (17 rules, pre-bet fields only).** Only two rules remove legs that hit below their ask: assists NO on a PP1 skater (57 unique legs, 82.5% against 90.8%, −8.3 ± 5.9, all December, half the misses on December 11) and PP1 NO at 95c+ (13 legs, −3.3 ± 6.5). Every count cap and price floor removes legs that hit at their ask (gaps −0.5 to +1.1). Their ticket "rescues" are mechanical: fewer legs, a smaller multiplier. The strongest, one NHL player NO per ticket, turns 20 losing tickets into winners but keeps a median 12.6% of the multiplier, and 6 of those 20 would have paid less than their stake. **[V]**
5. **Same-team stacking did not lower a ticket's hit rate.** Within a ticket, two same-team NO legs all hit 76.8% of the time against a 71.5% product of asks (ratio 1.07); three or more hit 54.3% against 57.7% (ratio 0.94, −3.4 ± 4.0). Concentration hurts the **wave**, not the ticket: on December 3, all 18 tickets holding Nashville legs had a Nashville miss (team scored 6, three first-unit skaters had 2+ points), but none of them would have won without it. Across the 14 most-held team-nights, 3 tickets were killed only by that team. **[V]**
6. **Passed winners.** Tracked NO legs we did not place hit about the same as placed ones at the same price. Unplaced PP1 legs at 80–85c hit 85.5% against 82.1% (220 legs, +3.3 ± 2.5); at 90c+, 91.3% against 92.7% (183). Selection among the available NHL legs neither added nor lost accuracy. **[V]**
7. **One new lead (log-only):** NHL player NO legs in games with a DraftKings closing total under 6.5 out-hit the ask (PP1 +4.6 ± 2.5 on 108 legs; others +8.1 ± 3.3 on 68), with the same sign in both halves. A walk-forward offset by total band still lost to the ask on Brier (0.1122 against 0.1117). **[V]/[H]**
8. **Dabble.** 445 graded NHL Dabble legs hit 68.8%. By class: no-power-play "less" 81.8% (66), second-unit "less" 76.2% (101), PP1 "less" 65.8% (79), PP1 "more" 66.1% (56), unknown-role "less" 57.5% (106). Of 71 graded 16-leg slips, none hit all 16 and the mean was 8.4 hits. NHL legs (70.3%) out-hit the rest of the slip (64.6%), so no PP1 rule could have saved a slip. **[V]**
9. **Fixes that would have raised ticket hit rates, in order of evidence:** (a) the expected-miss budget per ticket, which is the cause of the losses (**[P]** CLA-299: tickets with 2+ expected misses returned nothing; here every NHL ticket averaged 4.35); (b) the standing November 28 cap of one NHL points NO per parlay, broken on 114 of 126 tickets that held one; (c) team-night exposure caps per wave in dollars; (d) shadow-only: the assists-NO-on-PP1 veto and no credit above 0.93 for PP1 NO legs. No PP1 share threshold, band or role-change flag earns a place as a probability adjustment. The mid stays the leg probability.
10. **December 26 (last open slate):** 22 NHL tickets, $113.57 staked, 0 won. NHL player legs had **zero** misses; NHL game legs had 13; other legs had 114. **[V]**

---

## 2. Scope, data and method

**Scope.** NHL only (one of the six core sports), Kalshi protected parlays and Dabble 16-leg slips. Stakes in dollars. No soccer, tennis or UFC data was read.

**Sources (no database opened; JSON/JSONL only).**

| Source | Path | Rows used | Dates |
|---|---|---|---|
| Graded Kalshi tickets (leg grades) | `data/real_kalshi_combos.jsonl`, rows with `leg_grades` | 786 rows → 604 tickets → 567 finalised and dated ≤ Dec 26 → 258 with an NHL leg; 232 from Nov 1 | Oct 13 – Dec 26 |
| Ticket money (stake, max payout, revenue) | same file, fill and settlement rows | 567 of 567 tickets matched | — |
| As-of PP features and box outcomes | `research/claude_architect/reports/CLA-242_scripts/shadow_all.jsonl` | 12,258 player keys (`date|team|code`) | Oct 28 – Dec 26 |
| Tracked (unplaced) Kalshi NHL legs | `…/CLA-242_scripts/shadow_legs_all.jsonl`, `src` = `trk_dec03_21`, `ft_dec26` | graded, NO side, tight pre-start quote | Dec 3 – 26 |
| DraftKings close (total, moneyline) | `…/CLA-339_scripts/gm339.jsonl` | 317 games | Oct 28 – Dec 26 |
| Dabble NHL legs with as-of features | `…/CLA-152_scripts/dabble.jsonl` | 445 legs | 32 dates |
| Dabble slips | `…/CLA-242_scripts/slip_in_dabble.jsonl` | 71 graded 16-leg slips (45 with NHL legs) | Oct 21 – Dec 11 |

**Method.**

- Features are as-of: PP class and share come from games that finished before the leg's game (CLA-242 stage B; placed legs use features as of midnight PT on the slate date). Outcome fields (realised share, team goals, unit mates' points) appear only in the post-mortem classification, never in a rule.
- Rules use pre-bet fields only: series, side, ask, PP class, 10-game share, role-change flag, team, and the other legs on the same ticket.
- Counterfactual, ticket level ("drop"): a rule removes legs from a ticket. A lost ticket is **rescued** if every remaining leg hit. Its counterfactual payout is `max_payout × Π(ask of removed legs)`. That is an approximation: real fills carry a quote haircut, and null-ask legs are counted at 1.0. A **winner touched** is a won ticket that loses multiplier, `max_payout × (1 − Π ask)`.
- Counterfactual, leg level (two-sided): removed legs' realised hit rate against their own ask (missed legs removed against winners passed up), clustered by slate date. A rule improves accuracy only if removed legs hit **below** their ask.
- Walk-forward: band offsets are learned on earlier dates only (log-odds shift, shrunk as `log((h+2)/(n+4))`, zero until 30 legs) and scored by Brier against the ask on the same legs.
- Holdout: maximum leg date December 26, 2026. The December 28 – February 25 window stays untouched.
- Runner limits: `python3` was refused in this session. Every number comes from inline `jq` programs saved in `CLA-431_scripts/README.md`.

---

## 3. Definitions

| Name | Exact definition (as of the morning of the game unless marked post-game) |
|---|---|
| `pp_share_l10` (`sh`) | Skater's power-play seconds / team's power-play seconds over his last 10 games played (CLA-242 stage B) |
| `rank5` | Skater's rank on his team by power-play seconds over the team's last 5 games |
| `pp_class` (`cls`) | `unknown` if fewer than 5 prior games or share missing; `PP1` if `rank5 <= 5` and `sh >= 0.45`; `PP2` if `sh >= 0.15`; else `noPP` |
| `STAR75` | `PP1` and `sh >= 0.75` |
| `ROLE_UP` (`rc == "up"`) | Last-game share minus 10-game share ≥ +0.25 |
| `team_group` | `<slate date>|<team>` for player legs (team from the ticker's player code: strip digits, longest matching team prefix) |
| `ig` (implied team goals) | `ou / 2 + 1.5 × (p_team − 0.5)` from the DraftKings close in `gm339.jsonl`; `p_team` = devigged home win probability or its complement. A ranking proxy, not a calibrated estimate |
| Bands | `ig_hi`: ig ≥ 3.25; `ig_lo`: ig ≤ 2.75; `ou_lo`: closing total < 6.5 |
| Expected misses | Σ (1 − ask) over a ticket's legs with an ask |
| Post-game: `team4plus` | Skater's team scored 4+ goals (skater goals summed; shootout winner excluded) |
| Post-game: `mate_pp1_2p` | At least one other PP1-class teammate scored 2+ points |
| Post-game: `dshare` | Realised power-play share minus `sh` (team PP time > 0) |

---

## 4. Ticket-level failure attribution [V]

### 4.1 The population

| Window | Tickets | Won | Staked | Mean legs | Expected misses (ask) | Actual misses |
|---|---|---|---|---|---|---|
| Oct 13 – Dec 26, any NHL leg | 258 | 3 | $494.12 | 35.6 | 4.09 | 5.73 |
| Nov 1 – Dec 26, any NHL leg | 232 | 3 | $441.89 | — | 4.35 | 5.65 |

October tickets carry no PP class (ESPN power-play data starts October 28 and needs 5 prior games) and mostly no asks on NHL legs, so all rule tests use the November 1 window.

The three winners: November 14 (2 legs, both NHL, $1.39 → $2.14), December 16 (9 legs, 3 NHL, $2.50 → $6.66), December 15 (28 legs, 16 NHL, $1.50; settlement revenue recorded as $0, so probably cashed out or not reconciled; not checked).

### 4.2 Where the misses came from (ticket-legs on NHL tickets, graded hit or miss, ask present)

| Family | Ticket-legs | Expected misses | Actual misses | Hit | Ask |
|---|---|---|---|---|---|
| NHL player NO | 2,435 | 335 | 326 | 86.6% | 86.2% |
| NHL player YES (never `*PROT`) | 63 | 26 | 22 | 65.1% | 59.5% |
| NHL game NO (spread, total, team total) | 293 | 47 | 55 | 81.2% | 84.0% |
| NHL game YES | 131 | 22 | 22 | 83.2% | 82.9% |
| NBA NO (`nba`) | 1,275 | 150 | 159 | 87.5% | 88.3% |
| NBA NO (`NBA` tag) | 382 | 42 | 64 | 83.2% | 89.0% |
| NBA YES | 948 | 155 | 166 | 82.5% | 83.7% |
| NBA YES `*PROT` | 383 | 35 | 63 | 83.6% | 91.0% |
| NFL NO | 254 | 30 | 44 | 82.7% | 88.1% |
| NFL YES `*PROT` | 27 | 3 | 13 | 51.9% | 88.6% |
| NCAAB (`cbb`) NO / YES | 518 / 339 | 57 / 55 | 65 / 62 | 87.5% / 81.7% | 89.1% / 83.7% |

NHL player NO legs, the family PP1 share is about, missed at the rate their asks implied. The excess misses on these tickets sit in other families, chiefly protected NBA YES legs priced at 91c that hit 83.6% (this matches the **[P]** CLA-296/394 finding that `*PROT` YES under 96c fails), NBA and NFL NO legs, and NHL spread/total NO legs. NCAAB legs are retired from live tickets by standing order; they appear here only because these were historical tickets.

### 4.3 How many tickets an NHL fix could ever have saved (Oct 13 – Dec 26, 258 tickets)

| Condition among 255 lost tickets | Tickets |
|---|---|
| Lost with at least one NHL player miss | 154 |
| Lost with a PP1-class NHL miss | 114 |
| Every miss was an NHL leg | 33 |
| Every miss was an NHL player leg | 29 |
| Every miss was a PP1-class NHL player leg | 7 |
| Exactly one miss in total | 10 (6 of them NHL, 3 PP1) |

The ceiling for any PP1-specific fix is **7 tickets** out of 255 losers, and that is before accounting for multiplier lost.

### 4.4 Tickets by count of NHL points NO legs (Nov 1 – Dec 26)

| `KXNHLPTS` NO legs on the ticket | Tickets | Won | Mean legs | Expected misses | Actual misses | NHL player misses | Staked |
|---|---|---|---|---|---|---|---|
| 0 | 107 | 1 | 33 | 3.65 | 5.42 | 1.08 | $226.75 |
| 1 | 12 | 1 | 36 | 4.04 | 4.75 | 0.17 | $37.80 |
| 2–5 | 18 | 0 | 35 | 4.76 | 6.50 | 1.11 | $57.34 |
| 6+ | 96 | 1 | 39 | 5.09 | 5.85 | 2.43 | $122.40 |

114 of the 126 tickets holding an NHL points NO broke the November 28 coaching cap of one per parlay (`BLAINE_STANDING_ORDERS.md:201`, **[P]** CLA-337). Tickets with six or more carried 2.43 NHL player misses each. Even with zero NHL points legs, tickets averaged 5.4 misses, so the cap is necessary but nowhere near sufficient.

---

## 5. Two-sided rule counterfactuals [V]

17 rules, each using pre-bet fields only. Ticket columns use the drop counterfactual on 232 tickets (Nov 1 – Dec 26). Leg columns are ticket-legs removed by the rule, hit against ask, clustered by date; "unique" deduplicates the same contract across tickets.

### 5.1 Leg side: do the removed legs hit below their ask?

| Rule | Removed ticket-legs | Dates | Hit | Ask | Gap ± SE | Unique legs: gap ± SE (n) | Nov / Dec gap |
|---|---|---|---|---|---|---|---|
| R01 assists NO on PP1 | 191 | 6 | 80.6% | 91.1% | −10.5 ± 8.3 | −8.3 ± 5.9 (57) | — / −10.5 |
| R02 PP1 NO at 95c+ | 21 | 7 | 85.7% | 95.6% | −9.9 ± 12.0 | −3.3 ± 6.5 (13) | +4.2 / −14.3 |
| R03 keep one points NO per ticket | 1,465 | 14 | 84.6% | 83.8% | +0.8 ± 1.4 | +1.1 ± 1.6 (753) | +1.2 / +0.4 |
| R04 keep one player leg per team group | 1,287 | 16 | 86.4% | 86.9% | −0.5 ± 1.3 | −0.3 ± 1.2 (600) | +1.0 / −1.1 |
| R05 player NO floor 0.85 | 739 | 11 | 78.3% | 78.2% | +0.2 ± 2.4 | +0.7 ± 2.4 (353) | −1.1 / +1.1 |
| R06 PP1 NO floor 0.90 | 966 | 14 | 82.4% | 81.9% | +0.5 ± 2.1 | +0.9 ± 2.0 (435) | +1.2 / +0.1 |
| R07 NHL player YES (no `*PROT` exists) | 55 with ask | 8 | 70.9% | 60.8% | +10.1 ± 7.7 | +5.4 ± 6.0 (43) | +15.2 / +4.5 |
| R08 every PP1 NO | 1,284 | 15 | 85.0% | 84.5% | +0.6 ± 1.8 | +1.3 ± 1.7 (574) | +1.9 / −0.1 |
| R09 every NHL player leg | 2,476 | 20 | 86.2% | 85.6% | +0.6 ± 1.1 | +1.4 ± 1.2 (1,116) | +1.9 / −0.1 |
| R10 PP1 star (share 0.75+) NO | 338 | 15 | 81.7% | 82.8% | −1.1 ± 3.4 | −1.5 ± 3.4 (146) | −1.4 / −1.0 |
| R11 player NO opposite a same-team YES or game Over YES | 128 | 4 | 89.8% | 89.2% | +0.6 ± 2.9 | +3.2 ± 1.8 (74) | — / +0.6 |
| R12 `ROLE_UP` NO | 209 | 14 | 84.2% | 85.0% | −0.8 ± 5.1 | +0.7 ± 4.2 (96) | −11.3 / +6.1 |
| R13 keep one NHL player NO per ticket | 2,273 | 15 | 86.1% | 86.0% | 0.0 ± 1.1 | +0.9 ± 1.3 (1,004) | +1.2 / −0.5 |
| R14 keep two player NO legs, different teams | 2,133 | 14 | 85.9% | 85.9% | +0.1 ± 1.0 | +0.4 ± 1.3 (949) | +1.7 / −0.8 |
| R15 player NO floor 0.90 | 1,602 | 14 | 84.1% | 83.0% | +1.0 ± 1.4 | +1.1 ± 1.6 (718) | +1.9 / +0.5 |
| R16 every NHL game leg | 381 | 16 | 81.1% | 83.5% | −2.4 ± 2.9 | −2.0 ± 2.8 (207) | −3.6 / −1.7 |
| R17 PP1/PP2 NO floor 0.90 | 1,413 | 14 | 83.0% | 82.9% | +0.1 ± 1.6 | +0.8 ± 1.8 (649) | +1.1 / −0.6 |

Reading: **only R01 and R02 (and R16, which is not a PP1 rule) remove legs that underperform their price**, and neither clears |z| 1.5. Every count cap and floor removes legs that hit exactly at their ask; those rules trade multiplier for hit rate and add no accuracy. R07 removes legs that out-hit their ask; it stays because it is a standing order (no NHL `*PROT` series exists; **[P]** CLA-337 §4.1), not because of accuracy.

R01 in detail. PP1 assists NO legs by date: December 8, 7 of 8 hit; **December 11, 18 of 23**; December 21, 21 of 22; plus four 1+ assist (rung 1) legs, of which one hit. The rung-2 cell (2+ assists NO) is 52 legs at 88.5% against 91.4% (−2.9). Half of the cell's misses come from one night (Detroit's Raymond and Seider, Rangers' Lafreniere, Carolina's Gostisbehere and Los Angeles' Kempe on December 11). This is weaker than CLA-337's headline. The veto stays shadow-only.

### 5.2 Ticket side: rescues and the multiplier they cost

| Rule | Tickets touched | Rescued (lost → all hit) | …paying above stake | Rescued stake | Rescued net payout | Median multiplier kept | One miss after | Winners touched | Winner payout lost |
|---|---|---|---|---|---|---|---|---|---|
| R01 | 44 | 2 | 2 | $2.05 | +$39.51 | 0.731 | 1 | 0 | $0 |
| R02 | 11 | 0 | 0 | — | — | 0.950 | 0 | 0 | $0 |
| R03 | 114 | 18 | 12 | $22.61 | +$24.68 | 0.117 | 15 | 1 | $0 |
| R04 | 134 | 1 | 1 | $1.05 | +$3.81 | 0.377 | 17 | 1 | $0 |
| R05 | 85 | 3 | 3 | $3.15 | +$6.42 | 0.097 | 6 | 0 | $0 |
| R06 | 127 | 5 | 5 | $5.57 | +$21.57 | 0.288 | 15 | 0 | $0 |
| R07 | 29 | 2 | 2 | $1.91 | (null asks; not estimable) | 0.550 | 4 | 0 | $0 |
| R08 | 149 | 7 | 7 | $9.06 | +$61.24 | 0.310 | 14 | 2 | $0.67 |
| R09 | 182 | 22 | 15 | $26.57 | (null asks; overstated) | 0.143 | 27 | 2 | $0.67 |
| R10 | 118 | 0 | 0 | — | — | 0.658 | 9 | 1 | $0 |
| R11 | 18 | 0 | 0 | — | — | 0.580 | 0 | 1 | $0.67 |
| R12 | 108 | 1 | 1 | $1.00 | +$3.21 | 0.760 | 4 | 1 | $0 |
| R13 | 150 | 20 | 14 | $24.65 | +$57.30 | 0.126 | 21 | 1 | $0 |
| R14 | 141 | 16 | 11 | $19.29 | +$59.42 | 0.122 | 21 | 1 | $0 |
| R15 | 130 | 13 | 8 | $14.35 | +$8.51 | 0.117 | 18 | 0 | $0 |
| R16 | 104 | 1 | 0 | $1.40 | −$0.05 | 0.658 | 2 | 2 | $2.32 |
| R17 | 130 | 13 | 10 | $14.35 | +$14.50 | 0.165 | 16 | 0 | $0 |

"Rescued net payout" is Σ(counterfactual payout − stake) over rescued tickets and ignores the extra stake those tickets would have needed to keep the original payout. R07 and R09 remove many legs with null asks, which the payout approximation counts at 1.0, so their dollar columns are not usable.

How to read the two halves together:

- **R13 / R14 / R03 (count caps).** They lift the realised ticket hit rate from 3 of 232 (1.3%) to about 23 of 232 (9.9%) by deleting about 16 NHL legs per touched ticket (R13: 2,438 ticket-legs over 150 tickets). The deleted legs hit at their ask (5.1), so at fair prices this is a variance trade, not an edge: the expected payout per dollar is unchanged and the multiplier falls to about an eighth. Six of R13's 20 rescues would have paid less than they cost. The value is that the brief's goal (winning tickets) is reachable only with fewer legs; the count cap is how the ladder gets there, and the multiplier has to come from fewer, safer legs at a given rung, not from more NHL ceilings.
- **R01.** Two rescues at a quarter of the multiplier cost (median kept 0.73), and the removed legs did underperform. It is the only PP1 rule with a positive ticket and leg reading, and it rests on six dates with one dominant night.
- **R04 (team-group cap).** Touches the most tickets, rescues one. Same-team legs hit together more often than independence implies (5.3 below), so splitting a team group does not raise a ticket's hit rate. It is an exposure rule for the wave.
- **R10 / R11 / R12.** Nothing rescued. `ROLE_UP` flips sign between November (−11.3) and December (+6.1), as CLA-337 found on tracked legs.

### 5.3 Same-team groups inside a ticket (player NO legs, Nov 1 – Dec 26)

| Group | Groups | Tickets | Dates | All legs hit | Product of asks | Ratio | SE (date) |
|---|---|---|---|---|---|---|---|
| One leg | 609 | 116 | 13 | 86.2% | 82.8% | 1.041 | 2.3 |
| Two legs | 276 | 91 | 12 | 76.8% | 71.5% | 1.074 | 5.9 |
| Three or more | 267 | 80 | 14 | 54.3% | 57.7% | 0.941 | 4.0 |
| 2+ legs, two or more PP1 | 293 | 100 | 14 | 61.4% | 58.5% | 1.051 | 5.4 |
| 2+ legs, two from the same last-game unit | 540 | 117 | 14 | 65.7% | 64.7% | 1.016 | 3.1 |

Same-direction legs on one team raise the chance they all hit together; they also raise the chance they all miss together (**[P]** CLA-242/337: same-unit NO pairs both miss 1.58× independence). For one ticket that is roughly neutral; for a wave of tickets that share the group it is the concentration loss in 5.4.

### 5.4 Wave concentration: the team-nights that killed the most tickets

| Date | Team | Tickets holding it | With a miss in it | Killed only by it | Stake on those tickets | Missed / held legs | Team goals | PP1 mates with 2+ pts |
|---|---|---|---|---|---|---|---|---|
| Dec 3 | NSH | 18 | 18 | 0 | $18.90 | 4 / 4 | 6 | 3 |
| Dec 3 | EDM | 17 | 15 | 0 | $15.66 | 3 / 7 | 4 | 3 |
| Dec 11 | DET | 18 | 14 | 1 | $14.58 | 4 / 15 | 4 | 2 |
| Dec 11 | NYR | 18 | 10 | 0 | $10.41 | 3 / 11 | 5 | 3 |
| Nov 28 | COL | 14 | 9 | 2 | $9.01 | 4 / 11 | 6 | 1 |
| Dec 21 | VAN | 13 | 7 | 0 | $10.72 | 3 / 14 | n/a (no box) | n/a |
| Dec 8 | SJ | 12 | 6 | 0 | $10.16 | 7 / 22 | 5 | 2 |
| Dec 21 | STL | 9 | 6 | 0 | $9.34 | 5 / 14 | n/a | n/a |
| Nov 28 | DAL | 12 | 5 | 0 | $5.21 | 3 / 6 | 7 | 3 |

Every one of these nights is a team scoring 4–7 goals with two or three first-unit skaters on 2+ points: the "unit blow-up" class CLA-242 defined. In this period the tickets were already dead elsewhere (only 3 of the 90 tickets with a miss in the table's team-nights were killed by that team alone; across the 14 most-hit team-nights with 8+ tickets, also 3), so caps would not have changed these results. They matter once tickets are short enough to be winnable: then one team-night is a single point of failure for every ticket that holds it.

---

## 6. Missed-leg mechanism [V]

Unique placed player NO legs with a box score (Nov – Dec 26; box files missing for Dec 12–15 and Dec 18–25):

| Class, outcome | Legs | Dates | Team scored 4+ | PP1 mate 2+ pts | Share up 0.25+ | Share down 0.25+ | Team PP < 120 s | Team PP ≥ 360 s | Mean team goals | Mean ask |
|---|---|---|---|---|---|---|---|---|---|---|
| PP1 hit | 430 | 13 | 34.4% | 40.2% | 9.5% | 6.3% | 11.2% | 26.7% | 2.90 | 84.0 |
| **PP1 miss** | 76 | 11 | **78.9%** | **72.4%** | 15.8% | 3.9% | 10.5% | 35.5% | **4.97** | 80.4 |
| PP2 hit | 250 | 13 | 34.0% | 47.2% | 14.4% | 15.2% | 13.2% | 28.8% | 3.01 | 87.1 |
| PP2 miss | 34 | 11 | 70.6% | 82.4% | 14.7% | 17.6% | 8.8% | 41.2% | 4.79 | 83.0 |
| noPP hit | 71 | 13 | 56.3% | 56.3% | 5.6% | 0% | 1.4% | 21.1% | 3.54 | 89.8 |
| noPP miss | 10 | 6 | 60.0% | 50.0% | 0% | 0% | 0% | 20.0% | 4.30 | 81.7 |

- A PP1 player NO leg is, in effect, a bet on his team's scoring. Its misses happen on 4+ goal nights; its unit mates miss on the same nights.
- Share movement on the night is a minor contributor (15.8% of PP1 misses against 9.5% of hits) and cannot be known beforehand: last game's deviation predicts only r 0.25 of tonight's (**[P]** CLA-152).
- More team power-play time on the night tilts toward misses (35.5% against 26.7% with 6+ minutes), but expected team PP time correlates only 0.07 with realised time (**[P]** CLA-152), so it is not a pre-bet input either.

### 6.1 The pre-bet proxy for "team scoring night": closing total and implied goals

PP1 NO miss is a team-scoring event, so the pre-bet field that should carry information is the team's implied goals. Unique placed player NO legs joined to the DraftKings close (899 legs, 13 dates):

| Cell | Legs | Dates | Hit | Ask | Gap ± SE | Team scored 4+ |
|---|---|---|---|---|---|---|
| All | 899 | 13 | 86.3% | 84.9% | +1.4 ± 1.5 | 41.3% |
| PP1, `ig_hi` (≥ 3.25) | 210 | 13 | 82.4% | 82.9% | −0.5 ± 2.7 | 52.4% |
| PP1, `ig` 2.75–3.25 | 248 | 13 | 86.7% | 84.0% | +2.7 ± 2.6 | 33.1% |
| PP1, `ig_lo` (≤ 2.75) | 48 | 8 | 87.5% | 83.7% | +3.8 ± 6.1 | 33.3% |
| Other classes, `ig_hi` | 189 | 13 | 84.7% | 86.6% | −2.0 ± 2.2 | 56.1% |
| Other classes, `ig` mid | 172 | 13 | 90.1% | 86.8% | +3.3 ± 2.8 | 29.7% |
| Other classes, `ig_lo` | 32 | 9 | 96.9% | 87.7% | +9.2 ± 3.5 | 18.7% |
| PP1, total ≥ 6.5 | 398 | 13 | 84.4% | 83.8% | +0.6 ± 2.2 | 43.2% |
| **PP1, total < 6.5** | 108 | 8 | 87.0% | 82.4% | **+4.6 ± 2.5** | 33.3% |
| Others, total ≥ 6.5 | 325 | 13 | 86.8% | 86.9% | −0.2 ± 1.6 | 45.8% |
| **Others, total < 6.5** | 68 | 9 | 94.1% | 86.0% | **+8.1 ± 3.3** | 20.6% |

Halves (split December 8): total < 6.5 gap +5.5 (146 legs) then +8.2 (30); total ≥ 6.5 gap +1.3 then −1.6. Walk-forward offset by band, applied to the ask and scored on 839 legs: Brier 0.1122 against 0.1117 for the ask (difference +0.0005 ± 0.0004; first half +0.0007, second +0.0001). The implied-goals bands do the same (0.1124 against 0.1116).

Reading: Kalshi's player NO asks may under-use the game total. The direction is consistent and makes hockey sense, but the offset does not beat the ask out of sample, the low-total cell is small (176 legs, 8–9 dates), and the half-split rests on 30 legs in the second half. **Lead only, log-only, for a forward test** (§10).

---

## 7. Passed winners: tracked NO legs that were not placed [V]

Tracked Kalshi NHL player NO legs (Dec 3 – 21 and Dec 26), graded, tight quote (width < 5c after rounding), captured before the start, split by whether the same contract appeared on any of our tickets:

| Placed? | Class | Ask band | Legs | Dates | Hit | Ask | Gap ± SE |
|---|---|---|---|---|---|---|---|
| no | PP1 | 80–85c | 220 | 14 | 85.5% | 82.1% | +3.3 ± 2.5 |
| no | PP1 | 85–90c | 194 | 14 | 87.6% | 86.8% | +0.8 ± 2.7 |
| no | PP1 | 90c+ | 183 | 15 | 91.3% | 92.7% | −1.5 ± 1.8 |
| no | PP2 | 80–85c | 50 | 13 | 88.0% | 82.4% | +5.6 ± 4.4 |
| no | PP2 | 85–90c | 144 | 14 | 84.7% | 87.2% | −2.5 ± 4.0 |
| no | PP2 | 90c+ | 261 | 15 | 93.5% | 92.3% | +1.2 ± 1.5 |
| no | noPP | 90c+ | 93 | 14 | 92.5% | 93.2% | −0.8 ± 3.1 |
| yes | PP1 | 80–85c | 58 | 4 | 93.1% | 82.4% | +10.7 ± 6.5 |
| yes | PP1 | 85–90c | 59 | 7 | 89.8% | 86.9% | +3.0 ± 2.1 |
| yes | PP1 | 90c+ | 19 | 5 | 89.5% | 91.2% | −1.7 ± 5.3 |
| yes | PP2 | 85–90c | 48 | 6 | 81.3% | 87.7% | −6.4 ± 4.8 |
| yes | PP2 | 90c+ | 34 | 6 | 94.1% | 91.0% | +3.1 ± 5.2 |

- No placed-versus-passed difference survives its error bars. Selection added nothing and cost nothing.
- The 80–85c band ran above its ask on both the placed and the passed side (PP1 +3.3 unplaced, +10.7 placed on 4 dates; **[P]** CLA-337: all 80–85c NO +5.0 ± 1.8, same sign in both halves). Those legs hit 85–93% while being priced below the 85c floor. That is the one place where a PP1-adjacent leg clears 85% true hit probability without clearing the price floor. It remains a lead for single-contract paper testing. It is not a ticket rule.

---

## 8. Dabble 16-leg accuracy [V]

### 8.1 NHL Dabble legs by class (445 graded, 32 dates; class from as-of `f` fields)

| Class, side | Legs | Dates | Hit | Model | Brier (model) |
|---|---|---|---|---|---|
| noPP "less" | 66 | 19 | **81.8%** | 72.6% | 0.240 |
| PP2 "less" | 101 | 19 | **76.2%** | 72.8% | 0.198 |
| PP1 "less" | 79 | 18 | 65.8% | 64.8% | 0.250 |
| PP1 "more" | 56 | 9 | 66.1% | 58.2% | 0.218 |
| PP2 "more" | 10 | 5 | 50.0% | 61.0% | 0.254 |
| unknown role "less" | 106 | 14 | 57.5% | 70.9% | 0.291 |
| unknown role "more" | 26 | 7 | 73.1% | 60.1% | 0.193 |
| All | 445 | 32 | 68.8% | 67.3% | 0.244 |

PP1 by stat: points "less" 66.7% (24), shots "less" 59.5% (37), assists "less" 76.5% (17), points "more" 69.7% (33).

Mechanism, PP1 "less" misses against hits: team power-play time 286 s against 244 s; realised share change +0.024 against +0.004. PP1 "more" misses: team PP time 231 s against 299 s, share fell 0.25+ in 5.3% against 2.7%. Both sides fail on the night's team power-play volume, which cannot be forecast (**[P]** r 0.07).

### 8.2 Slips

71 graded 16-leg slips (October 21 – December 11). None hit 16; one hit 15 (November 14, its one miss an NHL leg outside the veto set); mean 8.41 hits. Of 45 slips holding NHL legs, NHL legs hit 70.3% (400) and the other legs 64.6%. The veto set ("less" on PP1 or unknown role, 146 legs) hit 63.0%. Removing it would have cleared every miss on exactly one slip, and that slip had other NHL misses replaced by nothing.

Arithmetic for the ordering rule: 16 independent legs at 78% (the noPP/PP2 "less" pool) all hit 1.9% of the time; at 66% (PP1 either side), 0.13%; at 58% (unknown role "less"), 0.017%. **The fix for Dabble accuracy is to fill NHL slots only from noPP/PP2 "less" after better legs from other sports run out, and never from PP1 "less" or unknown role.** That matches CLA-337 R7. On NHL slates, finalise after goalie and lineup news at about 2:30 PM PT.

---

## 9. Fixes, ranked by what the evidence supports

| # | Fix | Venue | Status | Evidence here | Expected effect on ticket hit rate |
|---|---|---|---|---|---|
| F1 | **Expected-miss budget per ticket.** Σ(1 − `p_use`) ≤ a rung-specific ceiling, NHL block ≤ 0.30 | Kalshi | **[P]** CLA-299/337 policy; Blaine's number | NHL tickets averaged 4.35 expected and 5.65 actual misses; 3 of 232 won | The only lever with a large effect; count caps rescued 16–20 tickets at a kept multiplier of about 0.12 |
| F2 | **One NHL points NO per parlay** (existing coaching cap) | Kalshi | Standing order (Nov 28) | Broken on 114 of 126 tickets; tickets with 6+ carried 2.43 NHL player misses | Mechanical, as F1; enforce in the pre-bet audit |
| F3 | **Team-night exposure cap per wave** (≤ 40% of wave dollars on one game group; switch team, never rung or unit mate) | Kalshi | **[P]** CLA-337 R5 policy | 5.4: one team-night touched up to 18 of 18 tickets | No single-ticket gain; caps the wave loss once tickets are winnable |
| F4 | Assists NO on PP1 veto (`AST_NO_ON_FIRST_UNIT`) | Kalshi | Shadow lead | −8.3 ± 5.9 unique; rung 2 only −2.9; half the misses on Dec 11 | 2 rescues, median multiplier 0.73 |
| F5 | PP1 NO credit cap 0.93 (no PP1 NO leg at 95c+ counted as 0.95+) | Kalshi | Shadow lead | 13 unique legs, −3.3 ± 6.5 | None rescued; bookkeeping only |
| F6 | Dabble NHL slots: noPP/PP2 "less" only, ranked behind other sports | Dabble | Shadow (CLA-337 R7) | 81.8% / 76.2% against 65.8% / 57.5% | Per-leg +10 to +20 points on the slots filled |
| F7 | Post-mortem classifier and ticket attribution (below) | Audit | Spec | §4–6 | None directly; stops false "PP1" attributions |
| F8 | Low-total lead: NHL player NO with closing total < 6.5 as a tie-break | Kalshi | Log-only lead | +4.6 / +8.1, walk-forward Brier loses | Unknown; forward test first |

Not recommended, with the reason:

- PP1 share thresholds, star-share bands or `ROLE_UP` as a probability adjustment or veto: removed legs hit at or above their ask (R08, R10, R12), and offsets lose to the mid on Brier (**[P]** CLA-152, CLA-242, CLA-337; this report §6.1).
- A team-group cap as an accuracy rule: same-team groups hit together more often than independence implies (ratio 1.07 for pairs).
- Tighter rungs on the same player to stay in a team group: forbidden by the standing order; switch players instead.
- NHL player YES legs on Kalshi: blocked, since no NHL `*PROT` series exists (**[P]** CLA-337 §4.1). The Protas ticker trap (`WSHAPROTAS…` contains `PROT`) stays open in `research/live_snipe/preplacement_gate.py:380` and `:943` (**[P]** CLA-337 R1; not re-checked here and not changed).

---

## 10. Prototype specification

### 10.1 Pre-bet ticket attribution (log-only)

```text
for each candidate ticket T (pre-bet fields only):
    legs_nhl = [L in T.legs if L.series startswith "KXNHL"]
    for L in legs_nhl:
        L.kind  = "player" if L.series in {KXNHLPTS, KXNHLGOAL, KXNHLAST} else "game"
        L.team  = team prefix of player code (strip digits; longest of the two matchup teams that prefixes it)
        L.cls, L.sh, L.rc = as-of PP features keyed (slate_date, team, initial+surname)   # CLA-242 stage B/C
        L.p_use = min(mid, cal_p); if L.cls == PP1 and L.side == NO: p_use = min(p_use, 0.93)
        L.flags = []
        if L.series == KXNHLAST and L.side == NO and L.cls == PP1:  flags += AST_NO_PP1        # F4
        if L.kind == player and L.side == YES:                       flags += YES_NOT_PROT      # standing order
        if L.side == NO and L.kind == player and game_total_close < 6.5: flags += LOW_TOTAL_LEAD  # F8, log only
    T.expected_miss      = sum(1 - p_use over all legs, all sports)                            # F1
    T.nhl_expected_miss  = sum(1 - p_use over legs_nhl)
    T.n_pts_no           = count(KXNHLPTS NO)                                                  # F2: > 1 is a violation
    T.team_groups        = group legs_nhl player legs by (date, team) -> {n, sum(1-p_use)}
    T.same_dir_blocks    = team groups with n >= 2 (count as one exposure)
    emit ticket row (schema below), action = LOG_ONLY
for each wave W:
    for game_group g: stake_usd[g] = sum(stake of tickets holding any leg in g)
    over_cap[g] = stake_usd[g] / W.stake_usd > 0.40                                            # F3
```

### 10.2 Post-mortem classifier (after the date is opened for grading)

```text
for each missed NHL player NO leg L:
    if team_goals(L.team) >= 4 and unit_mates_2plus(L.team, excl L) >= 1:  cls = MISS_UNIT_BLOWUP
    elif team_goals(L.team) >= 4:                                        cls = MISS_TEAM_SCORED_4_PLUS
    elif realized_share - L.sh >= 0.25:                                  cls = MISS_ROLE_UP_TONIGHT
    else:                                                                cls = MISS_VARIANCE
for each lost ticket T:
    misses_by_family = count misses by {nhl_player_no, nhl_player_yes, nhl_game, nba_prot_yes, nba_other, nfl, other}
    killer = the family if all misses fall in one family else "MULTI"
    rescuable_by[R] = all misses in legs removed by rule R          # for R in the 17 rules of §5
    pp1_attributable = all misses are PP1-class NHL player legs
```

The two jq stages behind §4–5 (`legs431.jsonl` builder and the rule tagger) are saved in `CLA-431_scripts/README.md`. A Python port was not written: `python3` was refused in this session, and the CLA-337 prototype `CLA-337_scripts/cla337_pp1_rules.py` (29 passing tests on December 27) already implements the leg tiers, ticket flags and wave audit. The new work in 10.1–10.2 is the expected-miss fields, the low-total flag and the ticket attribution, which belong as an extension of `cla337_pp1_rules.ticket_audit` and `postmortem`.

### 10.3 Shadow-output schema `cla431.pm.v1`

**`row_type: "leg"`** (extends `cla337.rules.v1` leg rows)

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | string | `cla431.pm.v1` |
| `slate_date`, `ticker`, `side`, `series`, `kind` | string | Leg identity |
| `team`, `team_group`, `game_group` | string | Exposure keys |
| `ask`, `mid`, `p_use` | number | Pre-bet probability fields |
| `pp_class`, `pp_share_l10`, `pp_role_change`, `feature_age_days` | mixed | As-of role |
| `game_total_close`, `implied_team_goals` | number or null | DraftKings close; `ig` formula in §3 |
| `flags` | list | `AST_NO_PP1`, `PP1_TAIL_CAP`, `YES_NOT_PROT`, `LOW_TOTAL_LEAD`, `STALE_OR_THIN` |
| `result` | 0, 1 or null | Null until the date is opened |
| `pm_class` | string or null | §10.2 class, post-grading only |
| `pm_team_goals`, `pm_unit_mates_2plus`, `pm_realized_share` | number or null | Post-grading only |
| `action`, `applied`, `max_stake_change_usd` | string, bool, number | Always `LOG_ONLY`, `false`, `0` |

**`row_type: "ticket"`**

| Field | Type | Meaning |
|---|---|---|
| `ticket_id`, `slate_date`, `stake_usd`, `max_payout_usd` | mixed | Identity and money |
| `n_legs`, `n_nhl_legs`, `n_nhl_player_no`, `n_pts_no` | int | Counts |
| `expected_miss`, `nhl_expected_miss` | number | Σ(1 − `p_use`) |
| `team_groups` | list of `{team_group, n, expected_miss}` | Same-direction blocks |
| `violations` | list | `NHL_POINTS_NO_OVER_CAP`, `YES_PLAYER_PROP_NOT_PROT`, `EXPECTED_MISS_OVER_BUDGET` |
| `result`, `misses_by_family`, `killer`, `pp1_attributable`, `rescuable_by` | mixed | Post-grading only |
| `action`, `applied` | string, bool | `LOG_ONLY`, `false` |

**`row_type: "wave_group"`**: as `cla337.rules.v1` (`group`, `tickets`, `stake_usd`, `share_of_wave_stake`, `over_cap`), plus post-grading `tickets_with_miss` and `tickets_killed_only_here`.

### 10.4 Pre-bet audit checklist (append to the immutable snapshot)

1. Every NHL player leg has a leg row with class, `p_use`, flags and feature age; a missing row is logged, not treated as a pass.
2. `n_pts_no ≤ 1` per ticket; otherwise `NHL_POINTS_NO_OVER_CAP`.
3. `expected_miss` printed per ticket beside the rung target; tickets over Blaine's budget are flagged.
4. Team groups with n ≥ 2 listed as one exposure; game legs from a game with another leg on the ticket are not labelled independent boosters.
5. Wave table of dollars per game group with the 40% marker.
6. No NHL YES player leg (no `*PROT` series); Protected Picks on every ticket.

### 10.5 Post-mortem checklist (after grading opens)

1. Classify every missed NHL leg (§10.2) and every lost ticket by `killer` family.
2. Report `pp1_attributable` tickets separately; in this review there were 7 of 255 losers.
3. Report concentration: tickets with a miss per team group and tickets killed only by it.
4. Realised fields stay in post-mortem rows and never feed a pre-game feature.

---

## 11. Promotion criteria

Nothing is promoted. For any item to leave shadow:

1. **Ledger first.** Record about 220 looks for CLA-431 (17 rules × leg, unique-leg, half and ticket statistics; 40 class × band cells; 54 mechanism cells; 14 total and implied-goals cells plus 2 walk-forward fits; 30 Dabble cells; 5 group cells) in the multiple-testing ledger, added to CLA-337's ~500.
2. **Pre-registered primary statistic per item**, on dates after December 26, 2026, with the December 28 – February 25 holdout untouched until frozen:

| Item | Primary forward statistic | Cluster | Minimum sample | Bar |
|---|---|---|---|---|
| F4 assists-NO-on-PP1 veto | hit − ask, `KXNHLAST` NO rung 2, PP1, tight quotes | slate date | 250 legs, 20 dates | t ≤ −3.0, same sign both halves |
| F5 PP1 tail cap | hit − ask, PP1 NO at 95c+ | slate date | 200 legs | t ≤ −3.0 |
| F8 low-total lead | hit − ask, NHL player NO with total < 6.5, plus walk-forward Brier vs ask | slate date | 400 legs, 25 dates | t ≥ 3.0 and Brier no worse than the ask |
| F6 Dabble NHL pool | hit, noPP/PP2 "less" minus PP1/unknown "less", matched on model band | slate date | 150 legs each side | t ≥ 3.0 |
| F1–F3 budgets and caps | Policy, not a test: report tickets won and dollars lost with and without them per slate | — | 20 slates | Blaine's call |

3. **Paper test** on single contracts before any ticket use (F4, F5, F8).
4. **Blaine's approval** after he has seen the forward numbers. The gate-code Protas fix needs his go-ahead too.
5. **Kill rule.** A lead whose forward gap has the wrong sign after its minimum sample is withdrawn and stays in the ledger.

---

## 12. Verified, not verified, limits

**Verified here [V]:** every table in §4–8 (programs in `CLA-431_scripts/README.md`); ticket money from fill and settlement rows; the sealed-date filter (all tickets with a leg dated 26DEC27 or later dropped before grading fields were read).

**Taken from earlier reports [P]:** no NHL `*PROT` series and the Protas gate trap (CLA-337); same-unit dependence 1.58× and phi 0.18 (CLA-242, CLA-337); last-game share deviation r 0.25 and expected team PP time r 0.07 (CLA-152); the expected-miss result and the 40% wave cap (CLA-299, CLA-337); `*PROT` YES under 96c failing (CLA-296, CLA-394); the coaching cap line (`BLAINE_STANDING_ORDERS.md:201`, as quoted by CLA-337; whether Blaine later lifted it was not verified).

**Not verified:**

- Real counterfactual payouts. `max_payout × Π(removed asks)` ignores the RFQ haircut and fees; null-ask legs (207 of 2,706 NHL player ticket-legs from Nov 1) count as 1.0.
- The December 15 winner's $0 settlement revenue (cash-out or missing reconciliation).
- Whether Kalshi's player NO asks use the game total (§6.1 says partly; the walk-forward says not enough to beat).

**Limits.**

- 13–16 slate dates carry most of the evidence; date-clustered errors have about 12 degrees of freedom.
- Box scores and PP features are missing for December 12–15 and 18–25 (no ESPN files), so §6 and every class cell skip those dates; legs there have class `none` or the replay-placed class without outcomes.
- The ticket set is dominated by very long tickets (mean 35.6 legs). Results about which legs "killed" a ticket would read differently on the short 2–6-leg tickets the ladder now targets.
- Dabble slips end December 11; graded Dabble legs carry a model probability but no market anchor in this extract.
- Team-of-leg parsing uses the ticker's player code; a player code that begins with both team prefixes falls back to the longer prefix (CLA-242 rule).

---

## 13. Files

All under `research/claude_architect/reports/CLA-431_scripts/`. No other file in the repository was created or changed.

| File | Rows | Content |
|---|---|---|
| `tk_raw.jsonl` | 786 | Leg-grade rows with leg list, leg date token, ticket result |
| `money.jsonl` | — | Stake, max payout, revenue per ticket (fill and settlement rows) |
| `tk_all.jsonl`, `tk_all2.jsonl` | 567 | Latest grade per ticket, dated ≤ Dec 26, finalised; `tk_all2` adds money |
| `lk.jsonl` | 12,258 | As-of PP features and box outcome keyed `date|team|code` (from CLA-242 `shadow_all`) |
| `teamday.jsonl` | 634 | Team goals and PP1 skaters with 2+ points per team-date |
| `legs431.jsonl` | 3,751 | NHL ticket-legs with class, share, role change, outcome, team goals |
| `legs431_rules.jsonl` | 3,185 | Same, Nov 1+, with the 17 rule tags |
| `tickets431.jsonl` | 258 | Ticket rows: expected and actual misses by family |
| `legs_ig.jsonl` | 899 | Unique placed player NO legs with closing total and implied goals |
| `res_rules.jsonl` | 16 | First rule pass (superseded: null asks passed the floors; kept for the record) |
| `res_rules_tickets.jsonl`, `res_rules_legs.jsonl` | 17, 17 | Ticket and leg counterfactuals (§5) |
| `README.md` | — | Run order and program bodies |
