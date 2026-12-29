# CLA-007 — Lock-First Parlay Survival Engine (spec + implementation blueprint)

## Executive summary

1. **What broke.** Both Dec 26 busts — Clingan 14+ reb NO (ask 0.76, model 0.825) and Dybantsa 25+ pts NO (ask 0.72, model 0.835) — sat together on the same two tickets, `D26_80_500X` and `D26_80_1000X` ($9.91 staked), in the same game (POR@WAS). Those two tickets had no leg priced at 0.85 or higher.
2. **Five verified holes let them through.** (a) The 2-ticket exposure cap is keyed per rung, so Clingan REB NO went on four tickets (two at 16+, two at 14+); 11 player-stat families did this. (b) The model projected Anthony Davis and Kyshawn George at 34–35 minutes with zero vacancy adjustment while both were Day-To-Day; both were ruled Out. (c) Dybantsa's NO ask fell 10c between the pool snapshot and placement and the gates read that as more edge. (d) Every gate ranks by model edge over ask; none ranks by survival. (e) The pool drops any leg the model rates at 0.95 or higher and the gate demands model ≥ ask, so on Dec 26 only 20 of the 273 pool legs priced between 0.90 and 0.96 could be placed and none of the 88 priced 0.96 or higher: the pipeline is built to pick cheap legs.
3. **The 5pp "trap" is real, but it is a model-overconfidence signal, not a negative-EV signal.** On 423 graded NO legs (ask 0.70–0.85, model ≥ 0.80, gap ≥ 5pp, 17 dates) the hit rate was 79.9% against a mean ask of 77.6% and a mean model of 86.3%. These legs pay roughly what they cost; they are ~80% legs that the model rates as 86% legs. The right action is to strip model credit and bar them from lock tickets.
4. **One rung safer is the strongest lever found.** Across 2,743 same-player pairs, the tight NO rung (ask ≈ 0.77) hit 75.1% and the next rung up (ask ≈ 0.92) hit 91.5%; the safer rung survived 66% of the tight rung's misses.
5. **A 3-leg pruner cannot rescue a value-first ticket.** Simulated 24-leg sub-85c tickets averaged 5.8 misses, and no fragility score picked out the three losers better than random. Pruning only helps as rung substitution (74% → 89% on the swapped legs).
6. **Honest ceiling.** The best NBA prop legs in the tracker realize 92–95%, so a 20-leg lock ticket survives roughly 19–34% of the time and a 40-leg ticket at most ~13%. No selection rule makes 20–40 leg tickets "all win"; lock-first maximizes survival and is at best break-even on EV before the RFQ fill haircut.
7. **The spec** defines one ranking quantity, `p_surv`, and five modules with exact formulas and thresholds: ceiling veto, sharp/trap/steam/vacancy flags, family-level safest-rung cap, weakest-link pruner, and separate `LOCK_FIRST` / `VALUE_FIRST` ticket classes. The code change to the live gate is small (two helper functions, three checks, and pass-through parameters that default to off).
8. **Dec 26 replay.** The family cap alone refuses Clingan 14+ NO on both busted tickets (and 22 leg-placements in total). The steam check flags exactly 2 of 92 placed legs, one of them Dybantsa. No leg on the 250X, 500X or 1000X tickets is lock-eligible.
9. **Ship order.** Fix the family cap first (it is a correctness fix of an existing rule and needs only unit tests and the replay). Everything else goes UNWIRED → SHADOW_PAPER → LIVE behind six pre-registered walk-forward endpoints.
10. **Not verified.** The L20-max and per-36 ceiling veto could not be tested (no game-log data reachable under my rules), sharp-book exact-line coverage is unknown, the final box scores and the cause of the two blow-ups are not confirmed, and every hit-rate number I computed is exploratory on already-seen December data.

---

## 0. Scope, labels and session limits

**Status of this document.** Spec and blueprint only. Nothing here is wired, placed, or committed. The only file written is this report. Code line numbers refer to the working tree at HEAD `51733de8d` on 2026-12-26.

**Evidence labels used throughout.**

| Label | Meaning |
|---|---|
| **[V]** | Verified by reading the cited file or code in this session |
| **[X]** | Exploratory computation I ran in this session on derived files that have already been looked at by other studies. Descriptive only; not out-of-sample |
| **[C]** | Closed-form arithmetic |
| **[H]** | Hypothesis or design choice that must pass the validation in §12 before it is trusted |
| **[P]** | Prior from general knowledge, not checked against repo data |

**Terms.** A *rung* is one threshold of a player-stat ladder ("14+ rebounds"). A *family* is one (player, stat series, side) across all its rungs. For a NO leg on "N+", the leg wins iff the stat is ≤ N−1, and a *safer* rung is a higher N; for YES, safer is a lower N. *Gap* is `model_p − ask` on the side bought. *Ask band* is the range of the side's ask.

**Data used.** Derived files only: the Dec 26 preflight, pool CSV and prediction JSON; `research/loss_autopsy/legs_all.jsonl` (8,440 placed ticket-legs, Dec 1–25); `research/forward_tracker/log.jsonl` and `results.jsonl`; markdown reports. No database, WAL, or box-store snapshot was opened. No service, monitor, or trading API was touched. No environment variable was read.

**Limits and one disclosure.**

- One early search used the repository root as its path with a `*.md` filename filter. It returned four research markdown files and could not match any database file, but it did traverse `data/` for filenames, which is against the spirit of "never run recursive grep over data/". All later searches were restricted to `research/`, `scripts/`, or single files.
- The directory `/workspace/dec26_kalshi` (outside the repo) could not be listed, so any ad-hoc script that built the `D26_80_*` tickets was **not inspected**. I found the pool builder (`scripts/slate_planner.py:991`) and the placement gate, but not the ticket selector.
- `research/loss_autopsy/cache/` holds 26 files; game logs for Clingan and Dybantsa are not among them. The L20-max and per-36 ceiling rules in §6 are therefore untested.
- `data/predictions/nba_2026-12-26.json` was regenerated at 12:45 PT. The POR@WAS entries still carry the 08:45 injury snapshot and reproduce the preflight `model_p` exactly, so the morning state is recoverable for those players only.

---

## 1. What happened on Dec 26

### 1.1 The two busted legs [V]

| | Clingan 14+ reb NO | Dybantsa 25+ pts NO |
|---|---|---|
| Ticker | `KXNBAREB-26DEC26PORWAS-PORDCLINGAN23-14` | `KXNBAPTS-26DEC26PORWAS-WASADYBANTSA4-25` |
| Tickets | `D26_80_500X` leg 4, `D26_80_1000X` leg 4 | `D26_80_500X` leg 22, `D26_80_1000X` leg 24 |
| Ask at preflight | 0.76 | 0.72 (the brief says 73c) |
| Ask in pool CSV | 0.75 | **0.82** |
| `model_p` / `p_cal` | 0.8251 / 0.8222 | 0.8354 / 0.8201 |
| Model mean, sd, projected minutes | 10.07, 4.09, 28.5 | 17.19, 8.19, 34.8 |
| Model q90 / q95 / q99 | 15 / **17** / 23 | 28 / **32** / 43 |
| Tracker detail at 12:33 PT | "reb 14 vs 13.5+", lost | "pts 25 vs 24.5+", lost |

Sources: `research/preflight/2026-12-26_cos089_morning_preflight.md` lines 202, 220, 233, 253; `research/slate_planner/2026-12-26_leg_pool.csv`; `data/predictions/nba_2026-12-26.json`; `research/live_tracker/latest.json`.

- Both tickets filled at 9:20–9:21 AM PT (17:20:31Z and 17:21:07Z), about 40 minutes before the 10:00 AM PT tip. Stakes were $4.92 and $4.99.
- The tracker showed 14 rebounds and 25 points when it marked the legs lost. The game was still in progress, so the final totals may be higher. **Final box scores were not verified.**
- Clingan 16+ reb NO (ask 0.90, model 0.9062) is on `D26_COS089_25` and `D26_COS089_15` and was still open at `live_p` 0.98 in the same tracker snapshot.

### 1.2 The five structural holes

**Hole 1 — the exposure cap is per rung, not per family. [V]**
`canonical_player_market_key` returns `f"{p_norm}|{series}|{l_norm}|{side}"` (`research/live_snipe/preplacement_gate.py:462`). The line is part of the key. `validate_wave_exposure` counts only `leg_key` and that canonical key (`:786-800`). Two rungs of the same player-stat-side are therefore two different keys, each with its own allowance of 2 tickets.

On Dec 26, 11 families appeared at two rungs and were each exposed on four tickets:

| Family | Rungs used | Family | Rungs used |
|---|---|---|---|
| Clingan REB NO | 16, 14 | Sharpe REB NO | 14, 12 |
| Giddey REB NO | 12, 10 | Okongwu REB NO | 12, 10 |
| M. Johnson REB NO | 12, 10 | Kalkbrenner REB NO | 12, 10 |
| Wagler REB NO | 8, 6 | Quickley PTS NO | 30, 25 |
| Porter Jr. PTS NO | 30, 25 | Nembhard PTS NO | 25, 20 |
| da Silva 3PT YES | 1, 2 | | |

In every case the tighter rung went onto the high-multiple tickets after the safer rung had used its two slots. This is exactly the behaviour Blaine's item 3 describes. 25 of the 63 players on the wave were on three or more tickets.

**Hole 2 — the forecast assumed two Day-To-Day starters would play, with no stress case. [V]**
In the prediction file, Anthony Davis (WSH) is "Day-To-Day" with `projected_minutes` 34.9 and Kyshawn George (WSH) is "Day-To-Day" with 33.9. The POR@WAS market entries carry `vacated_adj: 0.0` and the flags `"vacated: Questionable Anthony Davis (no adjustment)"` and `"vacated: Questionable Kyshawn George (no adjustment)"`. `research/availability/2026-12-26.md` (lines 109, 115) records both moving Questionable → Out on the 10:00 AM PT official report.

The pool's injury filter looks only at the leg's own player (`scripts/slate_planner.py:1082-1093`), and so does the afternoon recheck (`:1194-1201`). The preflight's "Selected legs: 0 Q/O/D/DTD" (line 5) was true and irrelevant: the risk was in the teammates and the opposing frontcourt.

*Hypothesis [H]:* the usage vacuum lifted Dybantsa's scoring and the missing Washington big lifted Clingan's rebounding. I did not verify causation, and the exact time the statuses flipped relative to the 9:20 AM fills is unknown (08:45 snapshot = Day-To-Day; 10:00 AM report = Out).

**Hole 3 — a cheaper ask was scored as more edge. [V]**
Of the 92 unique legs placed, 90 moved within ±2c between the pool CSV and the preflight. The two exceptions:

| Leg | Pool ask | Placement ask | Move | Outcome |
|---|---|---|---|---|
| Dybantsa 25+ pts NO | 0.82 | 0.72 | −10c | lost |
| Trae Young 25+ pts NO | 0.84 | 0.78 | −6c | not checked |

The model input did not change, so the gap widened from 1.5pp to 11.5pp and the leg looked better to `validate_negative_edge_legs` (`preplacement_gate.py:834-874`), which only requires `model_p ≥ side_ask` and `p_cal ≥ side_ask`. The market was repricing the Davis/George news; our forecast was not. The pool-snapshot timestamp is not recorded in the CSV, so the lag is unknown.

**Hole 4 — nothing ranks by survival. [V]**
The gates in force were: model floor 0.80 (`:86`), model and calibrated p at or above ask (`:834-874`), ≤ 2 tickets per leg (`:95-96`), fill-to-fair floor (`:121`), and the CoS-094 low-count NO quarantine (`:1806`). All are pass/fail on a single leg. None asks "how likely is this ticket to survive" or "which legs carry the failure mass".

**Hole 5 — the pipeline cannot assemble a lock ticket. [V for code, X for counts]**
Two rules combine:

- `serve_p` (`scripts/slate_planner.py:505-506`) returns nothing for a model probability at or above 0.95, and `build_listed_pool` skips such legs. The highest `model_p` in the Dec 26 pool is 0.9499.
- The negative-edge gate requires `model_p ≥ side_ask` and `p_cal ≥ side_ask` (`preplacement_gate.py:834-874`).

A leg priced at 0.95 or more can therefore never be placed. Below that, the share of pool legs that can pass falls as the price rises:

| Ask band | Pool legs | Mean ask | Mean `model_p` | `model_p ≥ ask` | `p_cal ≥ ask` |
|---|---|---|---|---|---|
| 0.70–0.80 | 32 | 0.770 | 0.837 | 32 | 32 |
| 0.80–0.85 | 72 | 0.824 | 0.848 | 57 | 41 |
| 0.85–0.90 | 172 | 0.872 | 0.869 | 87 | 48 |
| 0.90–0.93 | 147 | 0.910 | 0.886 | 41 | 15 |
| 0.93–0.96 | 126 | 0.939 | 0.918 | 21 | 5 |
| 0.96–0.98 | 48 | 0.966 | 0.930 | 0 | 0 |
| 0.98 and up | 40 | 0.981 | 0.938 | 0 | 0 |

Every sub-0.80 leg passes because it is only in the pool when the model is above the price (the pool floor is `p_cal ≥ 0.80`). In the safest bands almost nothing passes, because there the market is more confident than the model. The gates admit a leg only where the model is more optimistic than the market, which is common among cheap legs and rare among safe ones. A builder that needs many legs is pushed into the band where §2 shows the model is most overconfident.

### 1.3 The wave by ticket [V for inputs, C for products]

| Ticket | Legs | NO legs with ask 0.70–0.85 | Of those, gap ≥ 5pp | Legs with ask < 0.85 | Mean ask | Π ask | Π p_cal | Legs with ask ≥ 0.90 and p_cal ≥ 0.90 |
|---|---|---|---|---|---|---|---|---|
| D26_COS089_25 | 25 | 1 | 0 | 0 | 0.895 | 6.14% | 11.58% | 14 |
| D26_COS089_10 | 10 | 0 | 0 | 0 | 0.920 | 43.39% | 52.67% | 9 |
| D26_COS089_15 | 15 | 1 | 0 | 0 | 0.878 | 14.14% | 22.00% | 5 |
| D26_COS089_20 | 20 | 14 | 6 | 13 | 0.839 | 2.97% | 6.72% | 2 |
| D26_80_100X | 27 | 12 | 3 | 17 | 0.843 | 0.95% | 1.77% | 4 |
| D26_80_250X | 27 | 18 | 9 | 27 | 0.816 | 0.40% | 1.30% | 0 |
| D26_80_500X | 24 | 18 | 13 | 24 | 0.766 | 0.16% | 0.97% | 0 |
| D26_80_1000X | 27 | 20 | 16 | 27 | 0.769 | 0.08% | 0.62% | 0 |

The calibrated-model product on the two busted tickets is 5.9× and 7.6× the ask product. §2 shows the ask product is the better estimate.

---

## 2. Evidence: what the data says about each idea

### 2.1 What the repo already established [V]

| Finding | Source |
|---|---|
| Sub-85c legs are where tickets die. NO ask 0.80–0.85: 77.9% live hit (n=276) and 78.8% in the forward tracker (n=1,335). | `research/blindspots/2026-12-26_cos086-guardrail3-skips-all-sub85-ask-legs-and-optimizers-curse.md` |
| The model's edge over ask does not show up. Legs with `cal_p ≥ 0.80` and `cal_p ≥ ask`: 85.34% hit vs 86.19% ask over 12,441 settled NBA legs. In ask 0.70–0.85, hit is ≈ 80% in every gap bucket while mean model rises from 83% to 87%. | same file |
| Rolling 7-day ask bands: 0.70–0.80 hit 68.9% vs 74.4% ask (n=90); 0.80–0.85 hit 76.9% vs 82.1% (n=333). Rolling 30 days: 12 tickets won, 313 lost. | `research/calibration/2026-12-26.md` |
| Rules that held up out of sample: drop legs under 0.85; keep the safest rung per game line; veto `cal_p − ask > 0.05` (Dec 4: 50.0% on 14 legs vs 82.9%; Dec 8: 72.2% on 18 vs 82.9%). | `research/ticket_arrangement/REPORT.md:44-58` |
| Dec 25: all 28 tickets had at least one miss; 4 of 7 unique NO misses landed exactly on the line; one player sat on 10 tickets. | `research/results_grading/dec25_final_postmortem.md:293-297` |
| Sharp-versus-soft exact-line agreement did **not** pass as a selector for big-gap unders (65 legs, 19 events, BH q = 0.811). No alternate-line proxy passed. | `research/NEGATIVE_RESULTS.md:2148-2154` (W42) |
| L5/L10/L20 hit-history posteriors made Brier and log-loss **worse** than the calibrated blend on every date. | `research/NEGATIVE_RESULTS.md:2156-2161` (W43) |
| Legs with `p_cal < ask` hit 93.3% vs 91.1% ask (n=225); legs with `p_cal ≥ ask` hit 87.0% vs 89.1% (n=77). | `research/calibration/2026-12-17.md:79` (MR-40) |
| The owner already set a stricter bar for auto-placed tickets: every leg 90%+ on both the model and the Kalshi price, and no legs where the model is 95%+ but the ask is far lower "since that bucket hits ~60%". | `BLAINE_STANDING_ORDERS.md:93` |
| The owner already ordered dropping or flagging legs where the model is 8+ points above the market. | `BLAINE_STANDING_ORDERS.md:91` |

W42 and W43 matter for this design. They say that sharp-book agreement and recent hit history have each failed once as *probability replacements*. In this spec they are used only as caps and vetoes that can lower a leg's rating, and each must pass its own pre-registered test (§12) before it is trusted.

### 2.2 New exploratory checks from this session [X]

All numbers below come from the forward tracker (14,341 graded pregame NBA legs, last pre-tip snapshot per ticker and side, 17 tip dates Dec 3–25; 13,690 with spread ≤ 0.05) unless stated. Confidence intervals are date-clustered bootstraps (1,000 resamples). This data has been examined by earlier studies, so treat every result as a hypothesis to confirm.

**(a) NO legs by ask band.**

| Ask band | n | Hit | Mean ask | Hit − ask |
|---|---|---|---|---|
| 0.70–0.75 | 990 | 72.5% | 72.2% | +0.3 |
| 0.75–0.80 | 1,070 | 78.8% | 77.1% | +1.7 |
| 0.80–0.85 | 1,365 | 79.6% | 82.1% | −2.5 (CI −5.1 to −0.0) |
| 0.85–0.90 | 1,776 | 86.1% | 87.1% | −0.9 |
| 0.90–0.95 | 1,870 | 92.1% | 92.0% | +0.1 |
| 0.95–1.00 | 1,174 | 94.7% | 96.6% | −1.9 (CI −3.3 to −0.3) |

The market is close to calibrated everywhere. Hit rate climbs with the ask and tops out near 95%. On the smaller placed-legs panel (`legs_all.jsonl`, 1,115 unique NO prop legs), the 0.75–0.85 band was worse (72% hit vs 81% ask on 112 legs) and the 0.95+ band was on its ask (97.6% on 125 legs).

**(b) The 5pp trap flag.** NO legs, ask 0.70–0.85, model ≥ 0.80.

| Gap (model − ask) | n | Hit | Mean ask | Mean model | Hit − ask | Hit − model |
|---|---|---|---|---|---|---|
| 0 to 0.03 | 280 | 73.9% | 81.7% | — | −7.8 (CI −11.8 to −2.6) | — |
| 0.03 to 0.05 | 179 | 82.7% | 80.6% | — | +2.1 | — |
| 0.05 to 0.08 | 210 | 80.5% | 79.0% | 85.5% | +1.5 | −5.0 |
| 0.08 to 0.12 | 165 | 81.2% | 76.8% | 86.7% | +4.4 (CI +0.7 to +7.0) | −5.5 |
| ≥ 0.12 | 48 | 72.9% | 73.9% | 88.8% | −1.0 | **−15.9** |
| **All ≥ 0.05** | **423** | **79.9%** | **77.6%** | **86.3%** | **+2.3 (CI −1.1 to +4.8)** | **−6.4** |

Three readings:

- Flagged legs do not hit below their price. They hit far below the model.
- A regression of (hit − ask) on gap for NO legs with gap ≥ 0 and ask 0.70–0.95 (n=2,227) gives `−0.020 + 0.51·gap` (slope CI 0.06 to 0.94). About half of the model's claimed edge is real, minus two points.
- Above a 12pp gap the model is simply wrong (n=48, small). The YES mirror is worse: YES legs with ask 0.70–0.85 and gap ≥ 0.08 hit 63.0% against a 76.9% ask (n=46, CI −27.2 to +1.5).

So the trap is the whole 70–85c band for a survival ticket, because each such leg is a ~78% leg regardless of what the model says. The 5pp flag correctly identifies where the model's number is most inflated.

**(c) One rung safer.** Same player, stat and date; tight NO rung at ask 0.70–0.85 paired with the next listed rung up.

| | n pairs | Tight rung ask / hit | Next-safer ask / hit | Safer rung survives a tight miss |
|---|---|---|---|---|
| All | 2,743 | 0.765 / 75.1% | 0.919 / 91.5% | 65.9% of 683 misses |
| Model ≥ 0.80 on tight rung | 492 | 0.792 / 76.0% | 0.928 / 91.3% | 63.6% of 118 |
| Tight rung at ask 0.85–0.92 | 514 | — / 84.8% | — / 94.4% | 62.8% |

The survive rate is 63–71% for every stat (points 67%, rebounds 65%, assists 71%, threes 63%). When a tight NO misses, it usually misses small: on the placed-legs panel, 40% of 114 NO misses landed exactly on the line and 76% were within two units.

**(d) Market tail ratio.** Define `TR = (1 − ask_NO(next rung)) / (1 − ask_NO(this rung))`, the market's own estimate of how often a miss also clears the next rung. For NO legs at ask 0.70–0.85, the top tercile (TR ≥ 0.39, n=915) hit 72.1% against a 75.2% ask: −3.0pp (CI −5.8 to −0.5). The lower two terciles were on their ask. Clingan's TR on Dec 26 was (1 − 0.90)/(1 − 0.76) = 0.42. This was measured only in the 70–85c band and is not normalized for rung spacing.

**(e) Recent reach history is weak.** On the placed-legs panel, NO legs whose player had not reached the line in the last 10 games hit 93.4% vs a 91.5% ask (n=442, +2.0); one reach in ten gave 88.0% vs 89.6% (n=368, −1.5); two gave 84.3% vs 87.1% (n=166, −2.8). Inside the tracker window the pattern was mixed and in the 70–85c band it reversed. Together with W43 this means a reach-history rule may only be used as a pre-registered screen.

**(f) Three builders on the same pools.** 13 dates with at least 24 eligible legs (model ≥ 0.80, model ≥ ask, calibrated p ≥ ask, spread ≤ 0.04, ask 0.70–0.95, one leg per player); one 24-leg ticket per date per builder.

| Builder | Rule | Leg hit rate | Mean ask | Misses per ticket (mean) | Tickets with 0 misses | Tickets with ≤ 1 miss |
|---|---|---|---|---|---|---|
| Value | largest gap, ask < 0.85 | 76.0% (237/312) | 0.774 | 5.77 | 0 of 13 | 0 |
| Ladder (current style) | highest `p_cal` | 90.1% (281/312) | 0.916 | 2.38 | 1 | 4 |
| Lock | highest `ask − 0.02 + 0.5·gap − 0.03·[TR ≥ 0.39]` | 91.7% (286/312) | 0.914 | 2.00 | 2 | 6 |

Lock versus Ladder differs by 5 legs out of 312, which is not a significant difference. The large, clear gap is between both of them and Value.

**(g) Weakest-link pruning on the Value tickets.** Cutting the three "weakest" legs by any score did not find the losers:

| Score used to pick 3 legs to cut | Cut legs' hit rate | Kept legs' hit rate |
|---|---|---|
| Lowest ask | 71.8% | 76.6% |
| Largest gap | 76.9% | 75.8% |
| Lowest `p_cal` | 74.4% | 76.2% |
| Highest tail ratio | 76.9% | 75.8% |
| Random | 76.9% | 75.8% |

Replacing the cut NO legs with the next-safer rung of the same family moved those slots from 74.3% (26/35) to 88.6% (31/35). Pruning works by substitution, not by detection.

**(h) In the lock band, "model above ask" does not pick better legs.** Legs with ask 0.90–0.96, split by where the model sits relative to the ask. No confidence intervals were computed for this cut.

| Side | Model versus ask | n | Hit | Mean ask | Hit − ask |
|---|---|---|---|---|---|
| NO | At or above ask (what today's gate keeps) | 331 | 92.1% | 91.7% | +0.5 |
| NO | Up to 4pp below ask | 1,214 | 93.2% | 93.1% | +0.1 |
| NO | More than 4pp below ask | 920 | 91.4% | 92.9% | −1.5 |
| YES | At or above ask | 164 | 92.1% | 91.4% | +0.7 |
| YES | Up to 4pp below ask | 498 | 90.0% | 92.4% | −2.5 |
| YES | More than 4pp below ask | 381 | 92.1% | 92.1% | +0.1 |

For NO legs, today's gate keeps the smallest group (13% of the band) and it is no better than the group just below the ask. For YES legs the group just below the ask did worse, so the agreement window in §10 is proposed for NO legs only.

Above the band, NO legs at ask 0.96–0.99 hit 96.2% against a 97.7% ask (n=579, −1.5pp). The tracker's `model_p` never exceeds 0.95, so nothing can be said about legs the model rates higher.

---

## 3. The arithmetic of 20–40 leg tickets [C]

**Ticket survival if every leg has the same independent hit rate p.**

| p per leg | 10 legs | 15 legs | 20 legs | 24 legs | 30 legs | 40 legs |
|---|---|---|---|---|---|---|
| 0.76 | — | — | 0.4% | 0.1% | — | — |
| 0.80 | — | — | 1.2% | 0.5% | 0.1% | 0.0% |
| 0.85 | — | — | 3.9% | 2.0% | 0.8% | 0.2% |
| 0.90 | 34.9% | 20.6% | 12.2% | 8.0% | 4.2% | 1.5% |
| 0.93 | — | — | 23.4% | 17.5% | 11.3% | 5.5% |
| 0.95 | 59.9% | 46.3% | 35.8% | 29.2% | 21.5% | 12.9% |
| 0.97 | — | — | 54.4% | 48.1% | 40.1% | 29.6% |
| 0.99 | — | — | 81.8% | 78.6% | 74.0% | 66.9% |

**Per-leg hit rate needed for a target ticket survival.**

| Target | 20 legs | 24 legs | 30 legs | 40 legs |
|---|---|---|---|---|
| 25% | 0.933 | 0.944 | 0.955 | 0.966 |
| 33% | 0.946 | 0.955 | 0.964 | 0.973 |
| 50% | 0.966 | 0.972 | 0.977 | 0.983 |

**What one fragile leg costs.** Swapping a 0.93 leg for a 0.76 leg multiplies ticket survival by 0.82. Three such swaps multiply it by 0.55. Swapping a 0.95 leg for a 0.80 leg costs ×0.84 per leg and ×0.60 for three. This is the whole case for lock-first on long tickets: two or three sub-80% legs halve a ticket that the other twenty legs earned.

**Where that leaves the mandate.**

- Observed leg hit rates top out at 92.1% (ask 0.90–0.95) and 94.7% (ask 0.95+) [X]. At those rates a 20-leg ticket survives 19% and 34% of the time; a 40-leg ticket 4% and 11%.
- A 50% ticket at 20 legs needs 96.6% legs. Nothing in the data realizes that.
- Lock tickets are close to fairly priced. Twenty legs in the 0.90–0.95 band hit about 19.3% at a fair multiple near 5.3×, an expected return of about 1.02 per dollar at a 100% fill-to-fair ratio, 0.87 at 85%, and 0.61 at 60% [X-based]. Twenty legs at 0.95+ asks hit about 33.7% at roughly 2.0×, about 0.67 per dollar.
- The fill-to-fair ratio therefore decides the economics. `ABSOLUTE_MIN_FILL_TO_FAIR` is 0.60 (`preplacement_gate.py:121`), and `BLAINE_STANDING_ORDERS.md:515` records that the floor was relaxed to 40% and `D26_80_1000X` filled at 54.7% of fair.

Lock-first is a way to stop losing tickets to avoidable legs. On current evidence it is not a way to make long parlays profitable.

---

## 4. Architecture

### 4.1 Data flow

```
data/predictions/nba_<date>.json ─┐
quote-log snapshot (ask, bid)     ├─► scripts/slate_planner.py:build_listed_pool      (existing, unchanged)
injury snapshot                   ─┘          │  research/slate_planner/<date>_leg_pool.csv
                                              ▼
                         parlay_lab/lockfirst/pool.py                                  (new)
                         adds family key, rung safety, p_surv parts, flags
                                              │  research/lock_first/<date>_survival_pool.csv
                         ┌────────────────────┴────────────────────┐
                         ▼                                         ▼
               builder.py: LOCK_FIRST tickets            builder.py: VALUE_FIRST tickets
                         └────────────────────┬────────────────────┘
                                              ▼
                         pruner.py: rung substitution, invariants
                                              ▼
                         preflight markdown with ticket_class and survival columns
                                              ▼
       research/live_snipe/preplacement_gate.py   (existing gate + family cap, safest rung, steam, vacancy, class rules)
                                              ▼
                         scripts/place_combo.py   (existing; three pass-through parameters only)
```

### 4.2 Proposed package (additive; nothing existing is edited until §12 gates pass)

| File | Responsibility |
|---|---|
| `parlay_lab/lockfirst/config.py` | Every threshold in Appendix A as one frozen dataclass, versioned |
| `parlay_lab/lockfirst/keys.py` | Family key, rung safety, next-safer-rung lookup |
| `parlay_lab/lockfirst/survival.py` | `p_mkt`, `p_shrunk`, `p_emp`, `p_surv` |
| `parlay_lab/lockfirst/ceiling.py` | L20 features, per-36 ceiling, stress multiplier, `p_stress`, veto V1–V3 |
| `parlay_lab/lockfirst/flags.py` | TRAP, BLIND, STEAM, VACANCY, sharp unanimity |
| `parlay_lab/lockfirst/pool.py` | Joins pool CSV, prediction JSON and features into the survival pool |
| `parlay_lab/lockfirst/builder.py` | `LOCK_FIRST` and `VALUE_FIRST` ticket construction |
| `parlay_lab/lockfirst/pruner.py` | Weakest-link pruner |
| `parlay_lab/lockfirst/replay.py` | Replays a preflight against the rules; drives the acceptance tests |

`parlay_lab/` already exists (`calib.py`, `corr_v1.py`, `dependence.py`, `tickets.py`, …) [V, directory listing]. Ticket-level joint probability comes from the CLA-002 engine (`parlay_lab/cx/`, proposed in `research/claude_architect/reports/CLA-002_copula_correlation_spec.md` §12) when it exists, and from the independent product otherwise.

**Design rules.** Pure functions. No network, no database, no service. Inputs are derived files. Every module ships as UNWIRED and writes only under `research/lock_first/`.

---

## 5. Survival probability `p_surv` — the one ranking quantity

Every selection, ranking and pruning step uses `p_surv`. Per-leg edge (`model_p − ask`) is never a ranking key in the Lock class.

### 5.1 Formula

Inputs are for the side being bought. Quotes must have `ask − bid ≤ 0.04` (the existing `OOS_MAX_SPREAD`, `preplacement_gate.py:107`).

```
p_mkt    = (ask + bid) / 2
p_shrunk = p_mkt + clip( b * (p_cal - p_mkt), -c_dn, +c_up )
              b = 0.5        c_dn = 0.03        c_up = 0.03 (LOCK_FIRST) or 0.05 (VALUE_FIRST)

p_emp    = 1 - (R_emp + 1) / (n_emp + 2)
              n_emp = min(40, games this season with minutes >= 10, strictly before tip)
              R_emp = number of those games in which the leg would have lost
              if n_emp < 10: p_emp is undefined and the leg is not lock-eligible

p_stress = stressed side probability, §6.4

pen_TR   = 0.03 if (side == NO and ask < 0.85 and TR >= 0.39) else 0

p_surv   = min(p_shrunk, p_emp, p_stress) - pen_TR
```

### 5.2 Why each term

| Term | Reason | Evidence |
|---|---|---|
| Anchor on `p_mkt` | Realized hit rate tracks the ask in every band | §2.2 (a) [X]; blindspots pass 180 [V] |
| `b = 0.5` | About half of the model's claimed edge is realized | Regression slope 0.51, CI 0.06–0.94 [X] |
| `c_up = 0.03 / 0.05` | Caps the credit a large gap can earn; 0.05 matches CLA-002 §4.4 | Gap ≥ 0.12 legs realize ask − 1pp [X] |
| `c_dn = 0.03` | A model well below the market is mild bad news | NO ask 0.90–0.96, model < ask − 0.04: hit − ask = −1.5pp (n=920) [X] |
| `p_emp` (Laplace cap) | A leg that lost R times in the last n games cannot be rated above the empirical rate | [H]; W43 says history is a poor replacement probability, so it is used only as a cap |
| `p_stress` | The base forecast assumes every listed player plays his projected minutes | Dec 26 Davis/George [V] |
| `pen_TR` | Fat market tail predicts under-performance versus ask in the 70–85c band | −3.0pp, CI −5.8 to −0.5 [X]; not measured above 0.85, so not applied there |

Values of the Laplace cap [C]: with n = 20 it is 0.955 / 0.909 / 0.864 for R = 0 / 1 / 2; with n = 30, 0.969 / 0.938 / 0.906; with n = 40 and R = 0, 0.976.

`p_surv` is deliberately a conservative ranking score, not an unbiased estimate. Every preflight should print three ticket numbers side by side: `Π p_surv`, `Π p_mkt`, and the current `Π p_cal`.

### 5.3 Worked values for Dec 26 [C from V inputs]

`p_stress` and `p_emp` are not available for these legs (no game logs), so only `p_shrunk` is shown. `p_mkt` uses the preflight ask and spread.

| Leg | Ask | `p_cal` | `p_shrunk` (c_up = 0.03) | Regression form `ask − 0.02 + 0.5·gap` |
|---|---|---|---|---|
| Clingan 14+ reb NO | 0.76 | 0.822 | 0.785 | 0.773 |
| Dybantsa 25+ pts NO | 0.72 | 0.820 | 0.745 | 0.758 |
| Trae Young 25+ pts NO | 0.78 | — | 0.803 | 0.793 |
| Clingan 16+ reb NO | 0.90 | 0.903 | 0.899 | 0.883 |

Twenty-four legs at the model's 86% multiply to 2.9%; at the realized 80% they multiply to 0.46%. That 6× overstatement is what `p_shrunk` removes.

`b`, `c_up`, `c_dn` and the intercept are priors from exposed data. They are refit walk-forward per sport × side × ask band in ticket FB-LF-2 and judged by endpoint E1.

---

## 6. Module 1 — the 95th-percentile blow-up veto

The veto asks one question of a NO leg on "N+": *is N − 1 at or above every independent estimate of this player's 95th-percentile outcome tonight?* It uses three estimates, because each fails in a different way.

### 6.1 Empirical ceiling from the last 20 games

Let L20 be the player's last 20 games with at least 10 minutes, strictly before tonight, and `n20` their count.

```
M20        = max of the stat over L20
R20(N)     = number of L20 games with stat >= N
NM20(N)    = number of L20 games with stat >= N - delta_s        delta: points 3, rebounds 1, assists 1, threes 1
```

If tonight were exchangeable with those 20 games, the chance of exceeding `M20` would be exactly 1/(n20 + 1) = 4.8% [C]. That is a distribution-free 95.2% bound and needs no model. It fails when the player's role changes, which is what the next two estimates cover.

The near-miss count exists because NO legs miss small: 40% of misses landed exactly on the line and 76% within two units (§2.2 c).

### 6.2 Structural ceiling from per-36 rate and high minutes

```
r36_k   = 36 * stat_k / minutes_k          for L20 games with minutes_k >= 15
r36_hi  = empirical 0.90 quantile of r36_k (numpy quantile, method "higher")
m_hi    = min( 42, max( projected_minutes + 6, 0.90 quantile of L20 minutes ) )
C36     = r36_hi * m_hi / 36

I_pace  = clip( expected game possessions / mean possessions in the player's L20 games, 0.95, 1.10 )
I_match = clip( opponent's allowed stat to the player's position over its last 15 games / league average, 0.90, 1.15 )

C_struct = floor( C36 * I_pace * I_match )
```

This is what the player produces on a good-rate night with a starter's extended minutes against a favourable opponent. It catches the case L20 cannot: a role that is about to get bigger. The clips are priors [P] and are estimated in FB-LF-7.

### 6.3 Stress multiplier

```
k_min  = clip( m_hi / projected_minutes, 1.00, 1.25 )

k_vac  = mean_out / mean_base                      preferred: re-run the forecast with every teammate who is
                                                   Questionable / Doubtful / Day-To-Day / GTD and projected >= 20 minutes set to OUT
       = min(1.25, 1.10 ** u)                      fallback: u = number of such unresolved teammates (points, assists, threes)
       = min(1.20, 1.10 ** u_big)                  fallback for rebounds: u_big = unresolved >= 20-minute bigs on either team

k_star = min( 1.35, k_vac * max( k_min, I_pace * I_match ) )
```

The forecast file already supports forcing a status ("OUT zeroed" in its notes) [V], so the preferred `k_vac` is a second forecast run, not a guess. The fallback constants are priors [P].

`k_vac` multiplies the larger of the other two because an unresolved injury is a known state of the world, not a tail event.

### 6.4 Stressed probability, with overtime

A pure scale stress needs no distributional assumption: if the stat is multiplied by k, then P(k·X ≥ N) = P(X ≥ ⌈N / k⌉), read straight from the base pmf.

```
fail_reg  = P_base( X >= ceil(N / k_star) )
fail_ot   = P_base( X >= ceil(N / (k_star * 53/48)) )
pi_ot     = clip( 0.062 - 0.004 * abs(closing_spread), 0.01, 0.07 )                 [P]
p_stress  = 1 - ( (1 - pi_ot) * fail_reg + pi_ot * fail_ot )                        NO side
```

Overtime is handled as a probability mixture and not added to the ceiling. It is a roughly 6% event that adds about 10% of playing time; folding a full 10% into the ceiling would count a 6% event as certain. The overtime rate and its spread dependence are priors to be estimated from box scores (FB-LF-7).

### 6.5 The veto

```
CEIL = max( M20,  C_struct,  q_veto quantile of the stressed pmf )

A NO leg on "N+" is lock-eligible only if all hold:
  V1  N - 1 >= CEIL + beta_s            beta: points 1, rebounds 0, assists 0, threes 0
  V2  R20(N) == 0  and  NM20(N) <= 1
  V3  n20 >= 12
```

`q_veto` is the quantile level applied to the model's own stressed pmf. Its value is the one open design choice in this module; see §6.8.

A leg that fails the veto is not deleted. It keeps its `p_surv`, stays available to Value tickets, and records `lock_reject_reason`.

**YES legs** use the mirror image: floor `FLOOR = min(m20, 5th-percentile of the pmf under a low-minutes stress)`, where `m20` is the L20 minimum and the low-minutes stress uses `k = max(0.70, (projected_minutes − 8) / projected_minutes)`. A YES leg on "N+" is lock-eligible only if `N ≤ FLOOR`, the player cleared N in all of L20, and `n20 ≥ 12`.

### 6.6 What the veto says about Dec 26

| Leg | Model q95 (base pmf) [V] | V1 on the model quantile alone | Reach history available [X] |
|---|---|---|---|
| Clingan 14+ reb NO | 17 | Fails: needs N ≥ 18 | Reached 14+ in 1 of 7 tracked games → fails V2 |
| Clingan 16+ reb NO | 17 | Fails: needs N ≥ 18 | — |
| Dybantsa 25+ pts NO | 32 | Fails: needs N ≥ 34 | Reached 25+ in 1 of 8 tracked games → fails V2 |
| Trae Young 25+ pts NO | 31 | Fails: needs N ≥ 33 | — |

Stressed fail probabilities under a normal approximation (illustrative only, not from the pmf): Dybantsa 25+ goes from 18.6% at base to 25.8% with the mean scaled 1.10 and 33.3% at 1.20. Clingan 14+ goes 20.1% → 28.6% → 37.6%. Clingan 16+ goes 9.2% → 15.1% → 22.3%. With two unresolved 34-minute teammates, a 1.20 stress is the fallback value, which puts Dybantsa's NO near 66%, not 83.5%.

The veto also removes winners. Clingan 16+ NO fails V1 and was at 0.98 live when last checked. That cost is the point of §12, endpoint E2.

### 6.7 Where it plugs in

- The pmf-to-probability function is `pmf_side_p` (`scripts/slate_planner.py:861-868`), called at `:1052`. `ceiling.py` adds `pmf_quantile(pmf, q)` and `stress_fail_p(pmf, N, k)` with a parity test against `pmf_side_p` at k = 1.
- L20 features need a flat box-score file. None is reachable today: `research/loss_autopsy/cache/` has 26 files. FB-LF-1 builds it.
- `k_vac` by re-forecast needs a second, offline forecast run with statuses forced. This is an OpenCode task (OC-LF-4) and does not touch the live model.

### 6.8 A conflict that must be decided: the model's serve cap

`serve_p` (`scripts/slate_planner.py:505-506`) returns nothing for any model probability at or above 0.95, and `build_listed_pool` drops such legs. The highest `model_p` in the Dec 26 pool is 0.9499 and the highest in 13,690 graded tracker legs is 0.95 [X].

Requiring N − 1 ≥ the model's 95th percentile is the same statement as "model probability ≥ 0.95". So with `q_veto = 0.95`, the set of legs that pass the model part of V1 and the set of legs that reach the pool do not overlap. On Dec 26 the count is zero.

Options:

| Option | Effect | Cost |
|---|---|---|
| **A (recommended for shadow)** — `q_veto = 0.90` on the *stressed* pmf; the 95% level comes from `M20` (a 95.2% bound) and `C_struct` | Feasible inside today's pool. For Clingan, the stressed 90th percentile is about where the unstressed 95th is | The model part is a 90% test, not 95% |
| B — `q_veto = 0.95`, and the Lock pool reads the prediction JSON directly so legs above the serve cap are admitted when the market agrees (ask ≥ 0.93) | A true 95% model test | Bypasses a production serving rule; those legs are priced 0.96+ where hit − ask is −1.5pp (§2.2 h) |
| C — `q_veto = 0.95` inside today's pool | Zero lock legs | Not usable |

Run A and B side by side in shadow and let endpoint E2 choose.

---

## 7. Module 2 — disagreement, steam, vacancy and sharp-book flags

### 7.1 TRAP and BLIND — the model is alone

```
gap      = model_p - ask                                    (side being bought)

TRAP_NO  = side == NO  and 0.70 <= ask <= 0.85 and gap >= 0.05
TRAP_YES = side == YES and 0.70 <= ask <= 0.85 and gap >= 0.08
BLIND    = gap >= 0.12                                      (either side, any band)
```

Both Dec 26 busts are TRAP_NO: Clingan's gap was 6.5pp and Dybantsa's 11.5pp. Dybantsa sits just under BLIND.

What the flag means, stated carefully: a TRAP leg is expected to hit at about its ask plus two points, not at the model's number (§2.2 b). It is not a claim that the leg loses money against its price. BLIND and TRAP_YES are the two places where the data shows the model being plainly wrong (72.9% against a model of 88.8% on 48 legs; 63.0% against a 76.9% ask on 46 legs). The YES threshold of 8pp matches the standing order at `BLAINE_STANDING_ORDERS.md:91`.

### 7.2 STEAM — the price moved against us and the forecast did not

```
drift = ask_at_pool_snapshot - ask_at_placement             positive = our side got cheaper
STEAM = drift >= 0.04
        and the forecast's injury_source_file is not newer than the pool snapshot
```

A STEAM leg is refused for the wave. It becomes eligible again only after the forecast is re-run on a newer injury snapshot and the new `model_p` still clears every rule.

On Dec 26 this flags 2 of 92 unique placed legs: Dybantsa (−10c, lost) and Trae Young (−6c, outcome not checked). Two legs on one day is an anecdote, not a validation. The rule is cheap because it encodes something that needs no backtest: a cheaper ask with an unchanged forecast is information the forecast does not have.

Implementation needs two fields the pool CSV does not carry today: the per-leg quote timestamp and the forecast's injury-snapshot timestamp.

### 7.3 VACANCY — an unresolved starter in the game

```
VACANCY(leg) = some other player q in the leg's game (either team) has
               status in {Questionable, Doubtful, Day-To-Day, GTD}
               and projected_minutes >= 20
               as of the newest injury snapshot
```

- With a re-forecast available: the flag is cleared by `p_stress`. The leg competes on its stressed probability.
- Without one: Lock excludes the leg. Value uses the fallback `k_vac`.

On Dec 26 this flags every POR@WAS leg (14 leg-placements across seven tickets), because Davis (34.9 projected minutes) and George (33.9) were both Day-To-Day. Other games were not counted.

This is a per-game *information* gate, not a per-game leg cap. Rule 7 (`BLAINE_STANDING_ORDERS.md:22`) is untouched.

### 7.4 Sharp-book unanimity

For a leg (player, stat, N, side), collect book quotes **at the exact same line** from the alternate-ladder files under `data/odds_api_historical/event_odds/sport=<s>/kind=<k>/` and from the live odds feed.

```
two-sided quote:   p_k = (1/o_side) / (1/o_over + 1/o_under)
one-sided (over only), for a NO leg:   p_k = 1 - 1/o_over          (biased low by the hold; conservative)

K       = number of books with an exact-line quote
p_med   = median of p_k        p_min = min of p_k        rng = max - min

U = PASS  if K >= 3 and at least one sharp book is among them
             and p_min >= class floor (0.90 for Lock)
             and rng <= 0.04
             and abs(p_mkt - p_med) <= 0.03
U = FAIL  if K >= 2 and ( p_med <= ask - 0.03          Kalshi is charging more than the books' fair price
                          or p_cal - p_med >= 0.05     the model is alone above the consensus
                          or rng > 0.06 )              the books disagree with each other
U = NA    otherwise
```

Rules:

- A line translated or interpolated from a different threshold may set FAIL. It may never set PASS. W42 found that no alternate-line proxy passed.
- The sharp set is configuration: `{pinnacle, circa, betonlineag, bookmaker}` is a prior [P]. Which books actually quote exact alternate prop lines in the harvested data is **not verified**; I did not open the parquet files. FB-LF-4 enumerates them.
- Because W42 failed a related selector, U starts as a logged column. Lock requires only `U != FAIL` until endpoint E3 shows that PASS legs beat NA legs.

### 7.5 What each flag does

| Flag | `LOCK_FIRST` | `VALUE_FIRST` |
|---|---|---|
| TRAP_NO / TRAP_YES | Excluded (already implied by the ask floor; stated so the rule survives if the floor moves) | Allowed. Ticket probability uses `p_shrunk`. The ticket prints its TRAP count |
| BLIND | Excluded | Excluded |
| STEAM | Refused until re-forecast | Refused until re-forecast |
| VACANCY | Excluded unless the stressed leg still passes §6.5 | Allowed at `p_stress` |
| U = FAIL | Excluded | Allowed; counts as a TRAP for display |
| TR ≥ 0.39 | Logged only (not measured in this band) | `pen_TR = 0.03` when ask < 0.85 |

---

## 8. Module 3 — safest-rung-only rule and the family cap

### 8.1 The rule

1. **One family, one cap.** A family (player, stat series, side) may appear on at most 2 tickets per slate, counted across all of its rungs.
2. **Never tighter.** A leg may not be tighter than any rung of its family already on the wave.
3. **One rung per family per class at build time.** The pool builder keeps, for each family, the single safest rung whose ask lies inside the class band. The builder never sees the tighter rungs, so it cannot fall back to them when the safer one is used up.
4. **No duplicates on a ticket.** Two rungs of one family on the same ticket are refused.

Rules 1, 2 and 4 are enforced in the placement gate, so they hold no matter which script built the ticket. Rule 3 is enforced in the builder and makes the result independent of placement order.

### 8.2 Gate change (proposed diff, `research/live_snipe/preplacement_gate.py`)

New helpers, placed after `canonical_player_market_key` (which ends at line 462):

```python
DEFAULT_MAX_WAVE_EXPOSURE_PER_FAMILY = None      # None = current behaviour. Proposed live value: 2


def canonical_player_family_key(leg):
    """(player_norm, base_series, side): canonical_player_market_key with the line removed."""
    ck = canonical_player_market_key(leg)
    if ck is None:
        return None
    parts = ck.split("|")
    if len(parts) != 4:
        return None
    p_norm, series, _line, side = parts
    return f"{p_norm}|{series}|{side}"


def leg_rung_safety(leg):
    """Signed line; larger is safer. NO on 'N+' is safer at a higher N, YES at a lower N."""
    ck = canonical_player_market_key(leg)
    if ck is None:
        return None
    parts = ck.split("|")
    line = _num(parts[2]) if len(parts) == 4 else None
    if line is None:
        return None
    return line if parts[3] == "no" else -line
```

Changes inside `validate_wave_exposure` (lines 680–829):

| Where | Change |
|---|---|
| Signature, after line 690 | Add `max_wave_exposure_per_family: Optional[int] = DEFAULT_MAX_WAVE_EXPOSURE_PER_FAMILY` and `enforce_safest_rung: bool = False` |
| Prior-ticket loop, lines 738–748 | Collect a per-ticket set of family keys; after the loop add each to `fam_counts`. Track `fam_min_safety[fk] = min(existing, leg_rung_safety(x))` |
| Flat prior-legs loop, lines 769–776 | Same for `flat_fam_counts` and `fam_min_safety` |
| Current-ticket loop, after line 800 | The three checks below |

```python
        fk = canonical_player_family_key(leg)
        if fk:
            if fk in seen_families_this_ticket:
                res.fail(f"family_duplicate_on_ticket ({fk})")
            seen_families_this_ticket.add(fk)

            if max_wave_exposure_per_family is not None:
                prior_f = max(fam_counts.get(fk, 0), flat_fam_counts.get(fk, 0))
                if prior_f + 1 > int(max_wave_exposure_per_family):
                    res.fail(
                        f"wave_family_exposure_cap_exceeded "
                        f"({fk}: {prior_f + 1} > {int(max_wave_exposure_per_family)})"
                    )

            if enforce_safest_rung:
                s, anchor = leg_rung_safety(leg), fam_min_safety.get(fk)
                if s is not None and anchor is not None and s < anchor:
                    res.fail(f"family_tighter_rung_than_wave ({fk}: {s} < {anchor})")
```

Pass-through:

- `validate_pregame_ticket` (signature at lines 2010–2047) gains the same two parameters and forwards them in its call to `validate_wave_exposure` at line 2193.
- `scripts/place_combo.py` gains them next to `max_wave_exposure_per_game` in its own signature (line 1492) and in the `_ppg_pregame(...)` call (lines 1698–1706).

With both defaults off, behaviour is identical to today, so every existing test in `tests/test_preplacement_gate.py` and `tests/test_preplacement_gate_bp59.py` must pass unchanged.

Two things OpenCode must confirm before relying on the helpers: that `_norm_line_token` (line 413) returns a string `_num` can parse, and that `_base_series` (line 422) maps the protected and regular series of one stat to the same value (its docstring says it does).

### 8.3 Optional player-level cap [H]

Minutes drive points, rebounds and assists together, so several families of one player fail together. Dec 25 had one player on 10 tickets (`dec25_final_postmortem.md:293`). Proposal: at most 3 tickets per player per slate across all of that player's families, warning-only at first. This is a new restriction, not a repair of an existing one, so it is an owner decision (§14).

---

## 9. Module 4 — weakest-link pruner

### 9.1 What it can and cannot do

The exploratory test in §2.2 (g) is the design constraint. On tickets built from sub-85c legs, no score found the three legs that would lose, because every leg on such a ticket is about equally fragile and the ticket averages 5.8 misses. Deleting three legs from that ticket changes nothing.

The pruner earns its keep in two narrower jobs:

- On a ticket that is mostly lock legs, find the few legs that carry most of the failure mass and replace them.
- Replace a fragile leg with the **next-safer rung of the same family**, which converted 74% slots into 89% slots.

### 9.2 Algorithm

```
inputs: ticket legs with p_surv, the survival pool, the wave's family/player counts, the class config

floor   = class floor on p_surv            (0.90 LOCK_FIRST, 0.75 VALUE_FIRST)
W       = the k legs with the lowest p_surv,  k = max(3, number of legs with p_surv < floor)

for w in W, weakest first:
    c1 = the next-safer listed rung of w's family whose ask is inside the class band and which passes the class rules
    c2 = the highest-p_surv unused pool leg from the game with the fewest legs on this ticket,
         subject to family, player and ticket rules
    r  = whichever of c1, c2 has the higher p_surv (c1 wins ties)

    if r exists and ln(p_surv[r]) - ln(p_surv[w]) >= 0.02:   replace w with r
    elif p_surv[w] < floor:                                    drop w (the ticket gets one leg shorter)
    else:                                                      keep w

after the loop, the ticket must satisfy:
    I1   min p_surv >= floor
    I2   max(1 - p_surv) / mean(1 - p_surv) <= 2.0          no leg carries more than twice the average failure mass
    I3   every §8 rule still holds
if I1 or I2 cannot be met, the ticket is not built. "No ticket" is a valid output.
```

The 0.02 log threshold means a swap must raise ticket survival by at least 2% in relative terms. Swapping a 0.80 leg for a 0.82 leg just clears it.

When the CLA-002 joint engine is available, replace `1 − p_surv` in the ranking and in I2 with that report's sole-killer mass (the probability that this leg is the only miss, CLA-002 §8). That is the quantity "weakest link" actually refers to once correlation is counted.

### 9.3 What a swap costs [C from X]

Using the realized rates in §2.2 (c): the tight rung hit 75.1% at an ask of 0.765 and the safer rung hit 91.5% at 0.919.

- Ticket survival is multiplied by 0.915 / 0.751 = 1.22 per swapped leg.
- The fair payout multiple is multiplied by 0.765 / 0.919 = 0.83 per swapped leg.
- Expected return is multiplied by 1.01. The swap is close to free in expectation and buys 22% more survival.

Three swaps turn a ticket that survives 10% of the time into one that survives 18%, and cut its multiple by 42%.

### 9.4 Interface

```
python -m parlay_lab.lockfirst.pruner --ticket <ticket.json> --pool <survival_pool.csv> --class LOCK_FIRST
```

It prints a proposal (legs out, legs in, before and after `Π p_surv`, multiple, and invariant status). It never places anything and never edits the ticket file.

---

## 10. Module 5 — two ticket classes

### 10.1 Definitions

| | `LOCK_FIRST` | `VALUE_FIRST` |
|---|---|---|
| Objective | Maximize the probability that every leg hits | Reach a payout target (100× … 1000×) |
| Ranking key | `p_surv`, descending | `p_surv`, descending, within the legs needed to reach the target |
| Ask band | 0.90 ≤ ask ≤ 0.96 | 0.75 ≤ ask ≤ 0.96 |
| Model requirement | `p_cal ≥ 0.90`. NO legs: `abs(model_p − ask) ≤ 0.04`. YES legs: `ask ≤ model_p ≤ ask + 0.04`. Until decision D1 is made, NO legs also keep today's `model_p ≥ ask` | `p_cal ≥ 0.80` (Rule 8) and the existing model-at-or-above-ask gate |
| Floor on `p_surv` | 0.90 | 0.75 |
| Ceiling veto (§6) | Required | Not required; `p_stress` still feeds `p_surv` |
| Flags (§7) | No TRAP, BLIND, STEAM, unresolved VACANCY, or U = FAIL | No BLIND or STEAM; TRAP allowed and counted |
| Family rules (§8) | Family cap 2, never tighter, one rung per family, one leg per player per ticket | Same |
| Ticket length | An output: the longest ticket with `Π p_surv ≥ 0.15`, capped at 40 legs | Whatever the target needs |
| Payout multiple | An output | A target |
| Probability printed on the preflight | `Π p_surv` and `Π p_mkt` | `Π p_shrunk` and `Π p_mkt`; `Π p_cal` shown only as "model claim" |
| Pruner | Always run | Run for rung substitution only |

The Lock leg bar is the owner's own Nov 28 rule for auto-placed tickets (90%+ on both the model and the price, `BLAINE_STANDING_ORDERS.md:93`) plus the agreement window and the veto.

With the 15% survival floor, ticket length follows from leg quality [C]: legs averaging 0.92 support 22 legs, 0.93 support 26, 0.95 support 36. A 40-leg lock ticket needs legs averaging 0.954.

### 10.2 Separation rules

1. Every ticket carries `ticket_class`. A ticket without one is refused.
2. A `LOCK_FIRST` ticket that contains any leg failing the Lock column is refused with `lock_ticket_contains_nonlock_leg`. There is no partial credit.
3. Lock tickets are built first each slate and get first call on family slots. Value tickets use what remains.
4. A Value ticket may contain lock legs. A Lock ticket may never contain a value leg.
5. Results are graded and reported per class. A blended hit rate hides both.

### 10.3 Gate and receipt changes

- `validate_pregame_ticket` gains `ticket_class: Optional[str] = None`. When set, a new `validate_ticket_class(legs, ticket_class, cfg)` stage applies the column above. When `None`, behaviour is unchanged.
- Each leg dict gains `p_surv`, `p_shrunk`, `p_stress`, `p_emp`, `flags`, `family_key`, `pool_ask`, `lock_reject_reason`.
- The preflight header gains `ticket_class`, `p_ticket_surv`, `p_ticket_mkt`, `min_p_surv`, `n_trap`, `n_vacancy`, `fragility_ratio` (invariant I2), and `family_cap_ok`.

### 10.4 What each class is worth [X-based, C]

Realized NO-leg rates from the tracker, applied to a 20-leg ticket, or 24 legs for Value:

| Leg source | n legs | Leg hit | Mean ask | Ticket survival | Fair multiple | Return per $1 at 100% / 85% / 60% fill-to-fair |
|---|---|---|---|---|---|---|
| Lock band: ask 0.90–0.96, model at or above ask − 0.04 | 1,545 | 93.0% | 0.928 | 23.4% | 4.5× | 1.04 / 0.89 / 0.63 |
| Chalk: ask 0.96–0.99 | 579 | 96.2% | 0.977 | 46.1% | 1.6× | 0.73 / 0.62 / 0.44 |
| Value: ask 0.70–0.85, model ≥ 0.80, gap ≥ 5pp (24 legs) | 423 | 79.9% | 0.776 | 0.46% | 440× | 2.0 / 1.7 / 1.2 |
| Value as simulated in §2.2 (f) (24 legs) | 312 | 76.0% | 0.774 | 0.14% | 470× | 0.65 / 0.55 / 0.39 |

Readings:

- A lock ticket at realized rates is a one-in-four ticket paying about 4.5×. It is roughly break-even at a perfect fill and loses at the fill ratios actually obtained.
- Chalk above 0.96 survives twice as often and loses 27% in expectation, because each leg costs 1.5pp more than it pays and that compounds over 20 legs. Pure survival maximization would choose it; I recommend against it (§14, D3).
- A value ticket's expected return swings from 0.65 to 2.0 depending on which sample is used. The uncertainty is the finding. Its survival is 0.14–0.46%, one cash in 200 to 700 tickets. The rolling 30-day record of 12 won and 313 lost (`research/calibration/2026-12-26.md`) is consistent with a book made mostly of such tickets.

---

## 11. Dec 26 replayed under the spec

Inputs are the preflight and pool files [V]; the replay itself is [X].

### 11.1 Leg by leg

| Rule | Clingan 14+ reb NO | Dybantsa 25+ pts NO |
|---|---|---|
| Family cap 2, never tighter (§8) | **Refused** on 500X and 1000X: the family was already on two tickets at 16+ | Not caught: one rung, two tickets |
| STEAM (§7.2) | No (ask moved +1c) | **Refused**: −10c |
| TRAP (§7.1) | Flagged, 6.5pp | Flagged, 11.5pp |
| BLIND (§7.1) | No | No (11.5pp is under the 12pp line) |
| VACANCY (§7.3) | Flagged (Davis, George) | Flagged (Davis, George) |
| Ceiling veto on the model quantile (§6) | Fails | Fails |
| Lock eligibility (§10) | No: ask 0.76 | No: ask 0.72 |

Each bust is stopped by at least one hard rule that does not depend on any untested threshold: the family cap for Clingan and the steam check for Dybantsa.

### 11.2 Wave level

- **Family cap.** 22 leg-placements are refused: Wagler REB 6+ NO on 100X and 250X, and ten legs on each of 500X and 1000X. The count is independent of placement order (11 families × 2 excess placements). Which rung survives does depend on order, which is why §8.1 rule 3 fixes the rung at build time.
- **Lock eligibility.** Legs meeting ask ≥ 0.90 and `p_cal` ≥ 0.90, by ticket: 14 of 25, 9 of 10, 5 of 15, 2 of 20, 4 of 27, 0 of 27, 0 of 24, 0 of 27. No ticket placed on Dec 26 was a lock ticket. `D26_COS089_10` was one leg short.
- **Would the busted tickets have won without those two legs?** Unknown. The slate had not finished when I last read the tracker (17 tickets alive, 2 busted at 12:33 PT), and after refusing ten legs each the tickets would have been rebuilt with different legs.

### 11.3 How big is a lock pool? Dec 26 as a sizing example [X]

The Dec 26 pool has 638 legs (460 NBA, 178 NHL).

| Filter, applied cumulatively | Legs | Players | Games |
|---|---|---|---|
| ask ≥ 0.90 and `p_cal` ≥ 0.90 | 162 | 139 | 19 |
| ask ≤ 0.96 | 112 | 96 | 19 |
| `p_cal − ask` ≤ 0.04 | 112 | 96 | 19 |
| today's gate as well: `model_p ≥ ask` and `p_cal ≥ ask` | **20** | 20 | 12 |

Under today's gates the whole slate supports one 20-leg lock ticket (each leg may be used twice). With the agreement window in place of "model at or above ask", the same slate offers up to 112 legs across 96 players before the ceiling veto and flags are applied. Their effect on pool size is not known and is the first output of FB-LF-1.

---

## 12. Walk-forward out-of-sample validation

### 12.1 Design

The fold structure is the one already queued in `research/freebuff_runs/queue/00_FBQ-746_*.txt`:

| Fold | Fit on | Test on | Prices |
|---|---|---|---|
| F1 | 2023-24 | 2024-25 | Sportsbook alternate ladders, exact lines only |
| F2 | 2023-24 and 2024-25 | 2025-26 | Same |
| F3 | Frozen from F2, no refit | December 2026 onward, at least 15 ET slate dates | Real Kalshi asks from the forward tracker |

Guardrails, all from FBQ-746 unless marked:

- Slates are keyed by ET date. Nov 28–29 are excluded.
- Every parameter (`b`, `c_up`, `c_dn`, clips, `k_vac`, `pi_ot`, quantile levels) is fit inside the training fold only.
- Rows priced from a translated main line are banned. Spread ≤ 0.05.
- Fees use the exact `ceil(7·p·(1−p))` cents per contract. Whether that schedule applies to combo RFQ fills is not verified.
- Features are strictly pre-tip. L20 excludes the game being predicted.
- (New) The thresholds in Appendix A are frozen at the commit that starts the backtest. Any later change restarts the clock.
- (New) F1 and F2 have no Kalshi prices. They can validate the ceiling veto, the rung rule and the pruner on outcomes; they cannot validate anything that depends on the Kalshi ask. Those endpoints rest on F3 and on the shadow period.

Uncertainty: bootstrap over slate dates (2,000 resamples). Multiplicity: Holm across the six primary endpoints at 0.05; Benjamini–Hochberg at q = 0.10 across secondary cuts.

### 12.2 Pre-registered primary endpoints

| ID | Question | Metric | Pass | Legs needed [C] |
|---|---|---|---|---|
| E1 | Is `p_surv` calibrated where it matters? | In the Lock band: mean(hit) − mean(`p_surv`); Brier of `p_surv` versus `p_cal` and versus ask | Overstatement ≤ 1.5pp with the CI upper bound ≤ 2.5pp; Brier below `p_cal` and within 0.0005 of the ask | 2,567 for a 1.5pp one-sample test at 0.92 |
| E2 | Does the ceiling veto pick better legs? | Hit rate of veto-pass versus veto-fail legs among legs meeting the price and model bars; exceedance rate of `M20` | Pass − fail ≥ +2pp with a CI excluding 0; pass legs hit ≥ ask − 0.5pp; `M20` exceeded in ≤ 7% of games | 3,213 per arm for 0.92 vs 0.90; 1,498 for 0.92 vs 0.89 |
| E3 | Are the flags informative? | (a) TRAP: hit − model; (b) BLIND: hit − ask; (c) STEAM: hit − placement ask versus matched unflagged legs; (d) U = PASS versus NA; (e) agreement window versus model-at-or-above-ask in the Lock band | (a) ≤ −4pp; (b) ≤ −2pp; (c) ≤ −3pp; (d) ≥ +1.5pp; (e) window legs not worse than gate legs by more than 1pp | 1,094 per arm for a 5pp difference at 0.80 |
| E4 | Does one rung safer save tickets? | Share of tight-rung misses survived by the next rung; share of tickets killed by a family placed at two rungs | Survive share ≥ 55% with a CI above 50%; family cap reduces the largest number of tickets killed by one family | 143 pairs detects 0.76 vs 0.886 |
| E5 | Does the pruner help? | Ticket survival and return with the pruner on versus off, and versus a random-swap control | Lock: + 3pp absolute survival on 20-leg tickets, return not worse by more than 2%; must beat the random control | Ticket-level; needs F1 and F2 |
| E6 | Do the classes separate? | Share of tickets with zero misses and misses per ticket: Lock versus the current ladder builder versus Value | Lock zero-miss share exceeds the ladder's by ≥ 5pp with a CI excluding 0 | About 300 slate-tickets per arm |

The sample sizes assume independent legs. Legs within a slate are correlated, so plan on 1.5–2× those numbers [P].

The tracker yields about 145 graded NO legs per date in the Lock band. F3's 15 dates give roughly 2,200, enough for E1 and not enough for E2. E2, E5 and E6 are decided on F1 and F2.

### 12.3 Kill rules

| If this fails | Then |
|---|---|
| E1 | `p_surv` is replaced by `p_mkt` alone for ranking; the model contributes nothing to Lock selection |
| E2 | The veto stays a logged column and is not an eligibility rule; record it in `research/NEGATIVE_RESULTS.md` next to W43 |
| E3 (d) | Sharp unanimity is dropped; record next to W42 |
| E3 (e) | Lock keeps today's model-at-or-above-ask gate and accepts the small pool |
| E5 | The pruner is reduced to rung substitution on request |
| E6 | Lock is not a separate product; keep the ladder builder with the §8 rules |

Variants of W42, W43 and the MR-40 leg-level `p_cal > ask` gate are not to be re-tested as selectors.

### 12.4 Rollout

| Stage | Entry condition | What runs |
|---|---|---|
| UNWIRED | Now | Code, unit tests, replay |
| SHADOW_PAPER | Unit tests green; Dec 26 replay reproduces §11 | Survival pool and class columns printed on every preflight; no effect on placement. At least 10 slate dates and 1,500 graded lock-eligible legs |
| LIVE_DEPLOYED | Primary endpoints pass after Holm; owner sign-off | Class rules enforced in the gate |

**One exception, recommended for immediate review:** the family cap and never-tighter checks of §8. They repair an existing rule whose intent (two tickets per player-market) the rung split defeats. They need the unit tests and the Dec 26 replay, not a backtest. The steam check can go live as warning-only at the same time.

---

## 13. Implementation tickets

These refine the already-queued FBQ-746; they do not replace it. All use derived files. FBQ-746 allows Freebuff read-only database access; I did not use any and none of these tickets requires it.

### 13.1 Freebuff (data and backtests)

| ID | Deliverable | Acceptance |
|---|---|---|
| FB-LF-1 | `research/lock_first/panel/legs.parquet`: one row per leg-date with L20 features (`M20`, `R20`, `NM20`, `n20`, `r36_hi`, minutes quantiles), raw pmf quantiles (q90, q95, q99, read from prediction JSON so the serve cap does not hide them), ask and bid at the pool snapshot and at T−15, next-rung ask and TR, unresolved ≥ 20-minute players in the game, outcome and final stat. Requires a flat box-score export | Row counts by fold; null rate per column; a leak test proving every feature timestamp precedes tip; lock-pool size per slate under each filter of §11.3 |
| FB-LF-2 | Walk-forward fit of `b`, `c_up`, `c_dn` by sport × side × ask band; endpoint E1 | Reliability table and Brier comparison per fold; frozen parameter file |
| FB-LF-3 | Ceiling veto backtest for `q_veto` 0.90 and 0.95; `M20` exceedance by stat and by minutes trend; endpoint E2 | Pass/fail hit rates with slate-clustered CIs; exceedance table |
| FB-LF-4 | Flags: TRAP, BLIND, STEAM, agreement window, sharp unanimity; list of books with exact alternate prop lines and their coverage; endpoint E3 | One table per flag; coverage count per book; no translated lines used for PASS |
| FB-LF-5 | Rung substitution and family-cap ticket simulation; endpoint E4 | Pair table by stat; tickets-killed-per-family distribution with and without the cap |
| FB-LF-6 | Builder and pruner simulation for both classes with a random-swap control; endpoints E5 and E6 | Per-class ticket survival, misses per ticket, return at 100/85/60% fill |
| FB-LF-7 | Estimate the priors: overtime rate by closing spread, overtime stat multiplier, usage uplift when a ≥ 20-minute teammate is out, rebound uplift when an opposing big is out, pace and matchup clips | Fitted values with CIs replacing every [P] in Appendix A |

### 13.2 OpenCode (implementation)

| ID | Deliverable | Acceptance |
|---|---|---|
| OC-LF-1 | §8.2 diff: `canonical_player_family_key`, `leg_rung_safety`, the three checks, pass-through in `validate_pregame_ticket` and `scripts/place_combo.py`. Delivered as a patch for owner review, not applied | All existing gate tests pass unchanged with defaults off. New tests: a 14+ NO leg is refused when 16+ NO of the same player is on two prior tickets; a 16+ leg is accepted after a 14+ leg and the family then closes at two; protected and regular series share a family; YES safety is reversed; a Dec 26 fixture refuses exactly 22 leg-placements |
| OC-LF-2 | `parlay_lab/lockfirst/` (`config`, `keys`, `survival`, `ceiling`, `flags`) as pure functions | Unit tests reproduce the table in §5.3 and the Laplace values in §5.2; `stress_fail_p` at k = 1 matches `pmf_side_p` on 1,000 random pmfs |
| OC-LF-3 | `pool.py` and the shadow columns in the preflight | Dec 26 run reproduces the counts in §11.2 and §11.3 |
| OC-LF-4 | Steam and vacancy checks in the gate (warning-only), plus an offline re-forecast with forced statuses to produce `k_vac` | Dec 26 fixture flags exactly Dybantsa and Trae Young for steam and all POR@WAS legs for vacancy; the re-forecast never writes to the live prediction file |
| OC-LF-5 | `ticket_class` in tickets, receipts and `validate_ticket_class` | A Lock ticket with one sub-0.90 leg is refused; a ticket with no class is refused once the flag is on; `None` keeps today's behaviour |
| OC-LF-6 | `builder.py`, `pruner.py`, `replay.py` and the CLI of §9.4 | Invariants I1–I3 hold on every output; the pruner never writes to its inputs |

---

## 14. Conflicts with standing orders, and decisions for the owner

| # | Decision | Why it is a decision | Recommendation |
|---|---|---|---|
| D1 | Let Lock legs have a model up to 4pp **below** the ask | The gate today demands `model_p ≥ ask` and `p_cal ≥ ask` with "zero exceptions" (`preplacement_gate.py:2070-2076`). In the Lock band that keeps 20 of the 112 legs with `p_cal ≥ 0.90` on Dec 26 (§11.3), and the NO legs it rejects hit as well as the ones it keeps (93.2% vs 92.1%) [X]. MR-40 found the same direction | Test as E3 (e) in shadow; relax for the Lock class only if it passes |
| D2 | `q_veto` and the serve cap (§6.8) | A true model-95% veto needs legs the serve cap removes | Option A in shadow, Option B logged alongside |
| D3 | Top of the Lock band | Asks above 0.96 survive best and lose 27% per 20-leg ticket | Keep 0.96 |
| D4 | A price floor of 0.75 for Value legs | Rule 8 mentions 75c as an acceptable Kalshi price; the 500X and 1000X tickets carried legs at 0.70. No price floor exists in the gate constants I read (`:80-121`) | Adopt 0.75 |
| D5 | Player-level cap of 3 tickets | New restriction (§8.3) | Warning-only first |
| D6 | Print `Π p_shrunk` or `Π p_surv` as the ticket's probability | Rule 9 says bets come from the model and not the Kalshi price. The same document (line 68) keeps book prices as inputs when they improve out-of-sample accuracy, which is what E1 tests | Print all three numbers; switch the headline after E1 |
| D7 | Ticket length as an output with a 15% survival floor | Rule 7 says not to stop at 20 legs. Length here is limited by arithmetic, not by a cap | Adopt; the owner may lower the floor |

Three things this spec does **not** change: the $5 stake per slip, the absence of a per-game leg cap, and the CoS-094 low-count NO quarantine.

The Dec 23 order to keep NO legs to extreme tail thresholds for active scorers (`BLAINE_STANDING_ORDERS.md:461`) already covered Dybantsa 25+, whose line was less than one standard deviation above his projected mean (25 against 17.2 ± 8.2). §6.5 turns that order into a number.

---

## 15. Not verified, and other risks

- **Final box scores** for Clingan and Dybantsa. The tracker showed 14 and 25 while the game was live.
- **Cause** of the two blow-ups. The Davis/George link is a hypothesis.
- **Timing.** When the pool asks were captured, and when the statuses flipped relative to the 9:20 AM fills.
- **The ticket selector.** I did not see the code that chose the `D26_80_*` legs.
- **L20 max, per-36 ceiling, pace and matchup inflation.** Specified, not tested. No game-log data was reachable.
- **Sharp books.** Exact-line coverage of alternate player props is unknown; I did not open the harvested parquet files.
- **All [P] constants**: overtime rate, vacancy multipliers, clips, the sharp-book set.
- **Every [X] number.** Seventeen December dates, already examined by other studies, with thresholds chosen after looking. The tercile cut at 0.39, the 4pp agreement window and the 0.5 shrink slope are the most exposed.
- **Tracker versus placed legs.** The tracker says 75–80c NO legs hit their ask; the smaller placed-legs panel says they hit 8–9pp under it. Selection by our own builder may be the difference. This is unresolved and argues for the conservative side.
- **Model probabilities in the tracker are capped at 0.95**, so no statement here covers legs the model rates above that.
- **Fee schedule and fill ratio** for combo RFQs. The economics in §10.4 are fair-value figures.
- **Correlation.** Ticket probabilities here are independent products. CLA-002 covers the joint.
- **Helper behaviour** of `_norm_line_token` and `_base_series` as assumed in §8.2.

---

## Appendix A — every threshold in one place

| Symbol | Value | Used in | Status |
|---|---|---|---|
| Max spread | 0.04 | §5.1 | [V] existing `OOS_MAX_SPREAD` |
| `b` | 0.5 | `p_shrunk` | [X] slope 0.51, CI 0.06–0.94 |
| `c_up` | 0.03 Lock, 0.05 Value | `p_shrunk` | [H]; 0.05 from CLA-002 §4.4 |
| `c_dn` | 0.03 | `p_shrunk` | [X] weak |
| `n_emp` window | 10 to 40 games | `p_emp` | [H] |
| `pen_TR`, TR cut | 0.03 at TR ≥ 0.39, ask < 0.85 | `p_surv` | [X] |
| L20 minimum minutes | 10 (15 for per-36) | §6.1, §6.2 | [H] |
| Near-miss `delta` | points 3; rebounds, assists, threes 1 | V2 | [H], motivated by [X] overshoot |
| `r36_hi` quantile | 0.90 | §6.2 | [H] |
| `m_hi` | min(42, max(projected + 6, L20 minutes q90)) | §6.2 | [H] |
| `I_pace`, `I_match` clips | [0.95, 1.10], [0.90, 1.15] | §6.2 | [P] |
| `k_min` clip | [1.00, 1.25] | §6.3 | [H] |
| `k_vac` fallback | 1.10 per unresolved player; caps 1.25 and 1.20 | §6.3 | [P] |
| `k_star` cap | 1.35 | §6.3 | [H] |
| `pi_ot` | clip(0.062 − 0.004·abs(spread), 0.01, 0.07) | §6.4 | [P] |
| Overtime scale | 53/48 | §6.4 | [C] |
| `q_veto` | 0.90 (Option A) or 0.95 (Option B) | V1 | Open, D2 |
| `beta` | points 1, others 0 | V1 | [H] |
| V2 | `R20 = 0`, `NM20 ≤ 1` | §6.5 | [H]; weak [X] support |
| V3 | `n20 ≥ 12` | §6.5 | [H] |
| TRAP_NO | NO, ask 0.70–0.85, gap ≥ 0.05 | §7.1 | Owner's rule; [X] as model overconfidence |
| TRAP_YES | YES, ask 0.70–0.85, gap ≥ 0.08 | §7.1 | [V] standing order line 91; [X] n=46 |
| BLIND | gap ≥ 0.12 | §7.1 | [X] n=48 |
| STEAM | adverse move ≥ 0.04 | §7.2 | [X] n=2, one day |
| VACANCY | other player Q/D/DTD/GTD with ≥ 20 projected minutes | §7.3 | [H] |
| Unanimity | K ≥ 3 with a sharp book, range ≤ 0.04, within 0.03 of Kalshi mid | §7.4 | [H]; W42 is adverse |
| Family cap | 2 tickets per slate across rungs | §8 | Repair of existing cap [V] |
| Player cap | 3 tickets per slate | §8.3 | [H], D5 |
| Pruner `k` | max(3, legs below floor) | §9.2 | Owner's "3-leg" plus [H] |
| Swap threshold | 0.02 in log `p_surv` | §9.2 | [H] |
| Fragility ratio | ≤ 2.0 | §9.2 | [H] |
| Lock ask band | 0.90 to 0.96 | §10.1 | 0.90 [V] standing order line 93; 0.96 [X] |
| Lock agreement window | NO: abs(model_p − ask) ≤ 0.04; YES: model at or above ask, by at most 0.04 | §10.1 | [X], no CI; D1 |
| Lock `p_surv` floor | 0.90 | §10.1 | [H] |
| Lock ticket survival floor | 0.15 | §10.1 | [H], D7 |
| Value ask floor | 0.75 | §10.1 | D4 |
| Value `p_surv` floor | 0.75 | §10.1 | [H] |

## Appendix B — how the exploratory numbers were produced

- **Forward-tracker panel.** `research/forward_tracker/log.jsonl` joined to `results.jsonl`; NBA rows; the last pre-tip snapshot per (ticker, side); 14,341 graded legs over 17 tip dates, 13,690 with spread ≤ 0.05. Bands, gaps, rung pairs, tail ratios and the three-builder simulation all come from this panel.
- **Placed-legs panel.** `research/loss_autopsy/legs_all.jsonl`, de-duplicated to 1,636 unique graded NBA prop legs over 9 slate dates. Used for the overshoot counts and the L10 reach table.
- **Dec 26 replay.** Parsed from `research/preflight/2026-12-26_cos089_morning_preflight.md` and `research/slate_planner/2026-12-26_leg_pool.csv`; quantiles from the pmf in `data/predictions/nba_2026-12-26.json`.
- **Confidence intervals.** Bootstrap over tip dates, 1,000 resamples, percentile method.
- **Scratch files.** Two pickles under `/tmp` (`cla007_ft_nba.pkl`, `cla007_lad.pkl`). Nothing was written inside the repository except this report.

