# CLA-346 — Leg-selection rules from bench-depth minutes stability (catalog item NCAAB-03)

Chief Quant and Pre-Live Auditor (Claude, Architect worker 4). Written 2026-12-27, 6:08–6:45 PM PT. Research and specification only: no bet, RFQ, production edit, database, commit or service was touched. Results for games dated December 27 or later were not opened (holdout lock, `CLAUDE_HANDOFF_DEC27_TO_DEC29.md` line 9); tonight's tickets appear below with pre-bet fields only.

## Executive summary

1. **No live rule changes.** The topic yields one shadow veto candidate (NO ceilings on volatile-minutes starters), one shadow lint (two YES legs on one player), and three logged leads. Every output row carries `prob_adjustment: 0`, `stake_shift_usd: 0` and an empty `blocks` list.
2. **Team bench features stay rejected.** CLA-161 and CLA-251 ran about 530 walk-forward tests on bench-minutes SD, rotation size, rotation overlap and starter changes; none beat the Kalshi mid. What is usable is the player's own minutes stability.
3. **Minutes stability does not sort YES floors.** Two tests specified before looking, thresholds from earlier dates only: stable-minutes starters' floors at 90¢+ hit 93.2% of 251 against 92.8¢ (+0.4 ± 1.8 pp); volatile-minutes starters' floors hit 93.6% of 173 against 92.4¢ (+1.3 ± 2.4 pp). Neither lowers Brier. Stable minutes do not make a 90–95¢ Protected floor safe (83.6% of 61). Price does: Protected YES at 96¢+ went 33 of 33 on the panel and 38 of 38 on Dec 26.
4. **Minutes stability does sort NO ceilings on the tracked panel.** Volatile starter (started half or more of his last 10, minutes SD ≥ 6.0), NO legs at 80¢+: 83.3% of 657 against 89.1¢, −5.9 ± 1.5 pp clustered by date and ± 1.7 by team. All four markets are negative, flagged legs did worse than other starters' legs on 12 of 12 test dates, the effect starts at SD 6 and is absent for bench players.
5. **It is not confirmed where it counts.** On legs we bought the flag is neutral (147 of 166, 88.6%, against 90.0% unflagged). The one forward day went 7 of 8. A veto would have rescued no ticket in December: 84 placed tickets held a flagged leg, 17 lost one, and on none was it the only missed NBA player leg. The forward t ≥ 3.0 bar is not met. Shadow.
6. **Mechanism, price-free.** Volatile starters play 8+ minutes over their own mean in 9.9% of games against 2.5–5.5% for other starters. Flagged misses came with 4+ extra minutes 49% of the time (43 of 88) against 37% for other starters. A box-score replica is weaker than the priced result: ceilings set at 1.6 × the 10-game mean were exceeded 15.4% against 13.1% (z = 1.6); ceilings set at the player's own 10-game high showed no gap (6.6% against 7.1%).
7. **Blowout risk for star floors is a spread fact, not a stability fact.** Stars lose 8+ minutes in 4.8% of games at closing spreads under 4 and 11.4% at 12+. By minutes-SD class the rate is flat (8.7 / 7.2 / 6.8 / 7.2%). Real YES 90¢+ star floors: +1.0 ± 1.9 pp at spreads under 4, −4.8 ± 3.7 at 8+. The spread split reverses between the two halves of December, so it is a logged lead.
8. **Independence.** Teammates' minutes move together (ρ = 0.19; 0.39 in blowouts; joint short nights 2.1 times the independent rate). Their legs at these rungs do not: YES ρ = +0.02 ± 0.02, NO +0.00 ± 0.00; opponents the same. One player's two stats are dependent: NO +0.11 ± 0.02, YES +0.16 ± 0.04. On bought tickets same-player NO stacks came home at their ask product (78.8% of 132 against 77.7%); same-player YES stacks did not (60.5% of 43 against 71.1%).
9. **Tonight, pre-bet:** only the four NBA_NO90 tickets ($13.37 of $80.88) carry player NO legs. Each holds 5–9 NO legs on volatile starters, but only 2–4 of those are in the four tested markets (12 of 27 ticket-legs); the other 15 are steals, blocks or double-double ceilings with no priced history. Shadow clean ratio 0.79–0.89. No YES leg is off a Protected series; 9 tickets carry two YES legs on one player.
10. **Dabble:** no rank change. Slips stay at exactly 16 legs.

Evidence labels: **[M]** measured in this brief, **[C]** carried from a named earlier brief, **[P]** proposed and untested.

---

## 1. What to do

### 1.1 Rules at a glance

| # | Rule | Status | Blocks today? |
|---|---|---|---|
| K1 | Every YES player prop is on a `*PROT` series; Protected Picks on | Standing order | Yes (existing audit) |
| K2 | Anchor = `*PROT` YES at ask ≥ 96¢. Minutes-stability class neither promotes a 90–95¢ leg to anchor nor demotes a 96¢+ anchor | [C] gate, [M] class check | No change |
| K3 | Minutes cushions on floors use the blowout-free reference mean (`pmm_nb`), not the raw 10-game mean | [C] CLA-161, CLA-251 | No (projection input) |
| V1 | NO ceiling on a volatile starter (points, rebounds, assists, threes): last leg added, first dropped; if promoted, switch player | [M] shadow | No |
| V2 | Same, for a starter with 2+ short games in his window (`n_short ≥ 2`) | [C] CLA-251, [M] | No |
| V3 | Steals, blocks, double-double and combo NO legs on a volatile starter: information only (no priced test) | [M] gap | No |
| V4 | No veto, haircut or preference on YES floors from minutes SD | [M] | — |
| X1 | One YES leg per player per ticket | [C], [M] | No (lint; proposed hard) |
| X2 | Two NO legs on one player: log only, no cap | [M] | No |
| X3 | At most one V1-flagged NO leg per ticket | [P] shadow | No |
| X4 | One flagged player's NO legs ride on at most 25% of a slate's dollars | [P] shadow | No |
| X5 | No per-team or per-game cap from minutes co-movement; log 4+ NO ceilings on one team | [M] | No |
| R1 | Safer rung at its cap → different player; never a tighter rung on the same player | Standing order | — |
| B1 | Minutes stability sets no tail-total or alt-spread threshold; log overtime-shared games | [C], [M] | No |
| L1–L3 | Logged leads: wide-spread star floor, role-locked close-spread floor, NO rung reached 2+ times in 10 | [M] post hoc | No |
| D1–D4 | Dabble: exactly 16 legs, one leg per player, no rank change, log only | [M]/[C] | No |

### 1.2 Findings worth knowing

- The NO-ceiling shortfall is the only result in three briefs on this catalog row that holds on every walk-forward date. It is also the one that fails on bought legs. Both facts are in §3.3.
- "Role-locked minutes" (item 2 of the Dec 27 mandate) cannot be built from minutes SD alone. Stable-minutes starters are no safer than volatile ones on floors, on the panel or on Protected series [M §3.2].
- A star's short night is mostly a blowout (64% of stable stars' short nights came in games decided by 15+). The pre-game spread carries that information; the minutes window does not [M §3.1].
- Positive dependence between two legs on one ticket does not lower the ticket's chance of coming home clean; it raises it slightly at fixed leg probabilities. The case for X1 is a level effect on stacked YES legs, not the correlation itself [M §3.5].

### 1.3 What the data does not support

- A live veto on volatile-starter NO ceilings (neutral on bought legs; forward sample of 8).
- A "stable-minutes anchor" tier below 96¢ [M §3.2].
- A haircut on teammates' or opponents' legs because their minutes co-move [M §3.5].
- A cap on NO ceilings per game because of overtime (opponents' NO legs: ρ = −0.009 ± 0.008) [M §3.5].
- Any tail-total or spread rule from bench stability or starter changes [C: CLA-161, CLA-251].
- Any Dabble rank change [M §3.8].
- CLA-345 §4.1 lists the volatile-starter flag as "reversed on placed tickets". That reading came from CLA-161's partial name join. Joined by player id it is neutral (CLA-251 §6; re-derived here as 147 of 166). It is still not a veto.

---

## 2. Scope, data and method

**Sports.** NBA for every rule. NCAAB is where the catalog row came from, but NCAAB legs stay off live tickets (standing order) and the feature is closed there (CLA-161 §5, CLA-251 §12). NFL, NHL, NCAAF and MLB have no bench-rotation counterpart in the box data on disk; no rule is proposed for them. No other sport appears.

**No production consumer reads this feed.** A search of `research/live_snipe/*.py` and `research/dabble_tracking/*.py` for `flag_vol_starter`, `cla251`, `bench_minutes_stability`, `n_short` and `cla346` returned no file [M].

### 2.1 Inputs (JSON or JSONL only; no database, parquet or network source opened)

Paths starting `reports/` are under `research/claude_architect/`.

| File | Use | Rows |
|---|---|---|
| `reports/CLA-161_scripts/nba_bench_state.jsonl` | NBA team-games with player lists (id, started, minutes) | 688 |
| `reports/CLA-161_scripts/nba_legs161.jsonl` | Tracked Kalshi NBA player legs (panel 13,215; Protected 376) with as-of minutes state | 13,591 |
| `reports/CLA-053_scripts/box_rows.jsonl` | NBA player box lines (points, rebounds, assists, threes, minutes) | 7,606 |
| `reports/CLA-085_scripts/nba_feat.jsonl` | NBA games with closing spread and total, overtime marker | 344 |
| `research/loss_autopsy/legs_all.jsonl` | Placed tickets, Dec 1–25, leg-level results | 3,442 NBA player rows |
| `reports/CLA-251_scripts/forward_ledger_2026-12-26.jsonl` | Dec 26 bought legs with frozen flags | 248 |
| `reports/CLA-251_scripts/shadow_nba_2026-12-27.jsonl` | Tonight's minutes-stability feed | 424 player rows |
| `reports/CLA-331_scripts/d27_tickets_prebet.jsonl` | Tonight's 28 tickets, pre-bet fields | 28 |
| `reports/CLA-161_scripts/dabble_nba161.jsonl` | Graded Dabble NBA legs with state | 476 |

Built here, in `reports/CLA-346_scripts/`: `pg346.jsonl` (7,578 player-games with as-of windows), `hist346.json` (per-player history), `legs346.jsonl` (the 13,591 legs with window fields added). Parity with CLA-161: window size and mean minutes agree on all 13,591 legs.

### 2.2 Feature definitions

Frozen from CLA-251 §2 unless marked new.

| Feature | Definition |
|---|---|
| Slate | Tip time (UTC) minus 10 hours. Every feature uses strictly earlier slates |
| Window | The player's last 10 appearances (more than 0 minutes) before the slate |
| `pn`, `psr` | Games in the window; share started |
| `pmm`, `pmsd`, `pmed` | Mean, sample SD and median of minutes |
| `pmm_nb` | Mean minutes over window games decided by under 15; needs 3 |
| `n_short` | Window games at least 8 minutes below `pmm` |
| Starter | `pn ≥ 5` and `psr ≥ 0.5` |
| Star | Starter with `pmm ≥ 30` |
| Volatile starter | Starter with `pmsd ≥ 6.0` (CLA-161's cut, not re-tuned) |
| Stable starter (new) | Starter with `pmsd < 4.0` and `n_short = 0` |
| Short night, long night | Tonight's minutes at least 8 below, or 8 above, `pmm` (6 where stated) |
| `reach10` (new) | Window games in which the player's stat reached the NO leg's rung |
| Spread bucket | Absolute closing spread: under 4, 4–7.5, 8–11.5, 12+ |
| `p_book` | Mid of the side's bid and ask; the ask when no bid is logged |
| Price bands | 90–95¢ = ask 0.90 to 0.95; 96¢+ = ask ≥ 0.96 |

### 2.3 Method

- Gap = hit rate minus mean ask, in percentage points. Standard errors are clustered on slate date unless a team cluster is stated.
- Tracker panel = `src: panel` legs, Dec 3–25, 17 slate dates, quote under 5¢ wide, player with 5+ games, team state present. Exact 5¢ quotes are excluded by rounding, which leaves 657 flagged NO legs where CLA-251 counted 665.
- Walk-forward: chronological; the first four dates are training only; 13 test dates. Percentile cuts and probability shifts come from earlier dates. The shift is the earlier-date mean of (result − mid) in the flagged cell, shrunk by n ÷ (n + 50).
- Pair dependence: one unit per player, date, stat and side (the safest rung at ask ≥ 85¢). ρ = Σ(e_i · e_j) ÷ Σ√(p_i(1−p_i)p_j(1−p_j)), e = result − `p_book`. Standard error from a leave-one-date-out jackknife.
- Price-free rates use box scores only: no quote enters them.
- **What ran:** every [M] number came from single-line inline `jq` programs. `python3` was refused in this session. CLA-251's Python state builder (25 passing tests in its own session) was not re-run.
- About 260 cell estimates were printed. At that count roughly 13 would pass |z| ≥ 2 by chance. Three tests were specified before looking (§3.2, §3.3 replication).

---

## 3. Evidence

### 3.1 Minutes behaviour without prices [M]

2,459 starter-games, Oct 21–Dec 25, from the 344 games on disk. Deviation = tonight's minutes minus `pmm`; its SD is 5.5 minutes.

**By minutes-SD class**

| Last-10 minutes SD | Starter-games | Mean minutes | 8+ short | 8+ long | 6+ short | 6+ long | Short nights that were 15+ point games |
|---|---:|---:|---:|---:|---:|---:|---:|
| Under 3 | 322 | 31.9 | 8.4% | 2.5% | 13.4% | 6.2% | 63% |
| 3 to 4.5 | 852 | 31.2 | 6.6% | 3.3% | 11.9% | 8.3% | 55% |
| 4.5 to 6 | 798 | 28.8 | 6.3% | 5.5% | 10.4% | 14.0% | 48% |
| 6 and over (volatile) | 487 | 26.3 | 11.5% | 9.9% | 17.5% | 19.1% | 32% |
| All | 2,459 | 29.5 | 7.7% | 5.2% | 12.7% | 12.0% | 48% |

- Volatile starters' long-night rate is two to four times the others'. It persists: 8.8% before Dec 1 (227 games), 10.8% after (260).
- `n_short`: 0 → 6.7% short, 4.5% long (1,503); 1 → 8.0%, 5.7% (790); 2+ → 15.1%, 9.0% (166).

**Stars only (30+ minutes)**

| Last-10 minutes SD | Star-games | 8+ short | 8+ long |
|---|---:|---:|---:|
| Under 3 | 252 | 8.7% | 2.0% |
| 3 to 4.5 | 584 | 7.2% | 1.9% |
| 4.5 to 6 | 340 | 6.8% | 2.9% |
| 6 and over | 111 | 7.2% | 0.0% |
| Stable star (SD under 4, no short game) | 607 | 7.7% | 1.6% |

A star's chance of a short night does not depend on how steady his minutes have been.

**Stars by closing spread** (known before tip)

| Absolute closing spread | Star-games | 6+ short | 8+ short |
|---|---:|---:|---:|
| Under 4 | 478 | 9.6% | 4.8% |
| 4 to 7.5 | 399 | 10.8% | 7.3% |
| 8 to 11.5 | 278 | 15.5% | 10.1% |
| 12 and over | 132 | 19.7% | 11.4% |

At 12+ the favourite's stars (20.5% of 78) and the underdog's (18.5% of 54) sit about equally often.

**Overtime and totals.** 11 of 272 lined games went to overtime (4.0%). In them 56.9% of starters played 6+ over their mean (10.1% otherwise) and 35.3% played 8+ over (3.9%). Games that finished 20+ over the closing total (34) were not long-minute games apart from that: 14.0% against 11.7%.

**Volatile starters' long nights by spread:** 13.0% (under 4, 162 games), 8.6%, 10.0%, 4.8% (12+, 63 games).

### 3.2 YES floors by minutes-stability class [M]

Starters' YES legs, quote under 5¢ wide, all dates (frozen classes).

| Source | Ask band | Stable | Middle | Volatile |
|---|---|---|---|---|
| Panel | 90–95¢ | 292 / 92.8% / +0.8 ± 1.6 | 377 / 89.4% / −2.7 ± 1.4 | 122 / 94.3% / +2.1 ± 2.3 |
| Panel | 96¢+ | 47 / 93.6% / −3.5 ± 4.2 | 33 / 100% | 10 / 100% |
| Panel | 80–89¢ | 499 / 83.8% / −1.0 ± 1.3 | 650 / 86.8% / +1.9 ± 1.9 | 179 / 81.0% / −3.1 ± 3.0 |
| Protected | 90–95¢ | 61 / 83.6% / −8.3 ± 4.7 | 48 / 85.4% / −7.1 ± 3.0 | 16 / 87.5% / −4.5 ± 3.8 |
| Protected | 96¢+ | 9 / 100% | 19 / 100% | 5 / 100% |
| Protected | 80–89¢ | 49 / 81.6% / −4.1 ± 3.5 | 54 / 92.6% / +8.0 ± 3.6 | 18 / 72.2% / −13.6 ± 9.9 |

Cells: legs / hit rate / gap to ask. Protected legs cover four dates (Dec 21–25).

No ordering by class holds across bands or sources. Protected 90–95¢ legs run under their ask in every class; Protected 96¢+ legs went 33 of 33.

**Walk-forward, specified before looking.** Cuts are percentiles of earlier dates' starter legs; 13 test dates.

| Test | Cut range | Flagged: legs / hit / ask / mid / gap | Unflagged | Brier, flagged: mid → shifted | Brier change, all legs |
|---|---|---|---|---|---|
| S: stable (SD ≤ 33rd percentile, no short game), YES 90¢+ | 3.74–3.89 | 251 / 93.2% / 92.8 / 92.0 / +0.4 ± 1.8 | 537 / 90.5% / 92.4 / −1.9 ± 1.2 | 0.06317 → 0.06328 | +0.00004 ± 0.00030 |
| VY: volatile (SD ≥ 80th percentile), YES 90¢+ | 5.08–5.60 | 173 / 93.6% / 92.4 / 91.5 / +1.3 ± 2.4 | 615 / 90.7% / 92.6 / −1.9 ± 1.0 | 0.05997 → 0.06047 | +0.00011 ± 0.00019 |
| VY at 80¢+ | 5.43–5.66 | 370 / 87.0% / 87.8 / 87.0 / −0.7 ± 2.2 | 1,573 / 86.8% / 87.9 / −1.1 ± 1.0 | 0.10915 → 0.11045 | +0.00025 ± 0.00018 |

Stable legs beat the rest on 9 of 11 dates by 2.3 pp, which is about one standard error. Volatile legs were also above the rest. Neither arm lowers Brier. **Minutes SD is not an input for YES floors.**

Dec 26, bought YES legs at 90¢+ on starters: SD under 4, 30 of 32; middle, 28 of 31; volatile, 12 of 13. By price: 96¢+ 38 of 38 (ask 98.0¢); 90–95¢ 49 of 56 (87.5% against 92.5¢).

### 3.3 NO ceilings on volatile starters [M, extends C]

**Walk-forward replication** (starters' NO legs at 80¢+, 80th-percentile cut of earlier dates, 5.60–5.83):

| Group | Legs | Hit | Ask | Mid | Shifted | Gap | Brier mid → shifted |
|---|---:|---:|---:|---:|---:|---:|---|
| Flagged | 654 | 83.3% | 89.2 | 88.3 | 84.1 | −5.8 ± 1.5 | 0.13607 → 0.13421 |
| Unflagged starters | 2,776 | 88.7% | 89.0 | 88.2 | 88.2 | −0.3 ± 0.5 | unchanged |
| All | 3,430 | 87.7% | 89.0 | 88.2 | 87.4 | −1.3 ± 0.6 | 0.10425 → 0.10389 (−0.00035 ± 0.00025, z = −1.4) |

Flagged legs did worse than unflagged ones on 12 of 12 test dates with 5+ legs of each. CLA-251 used a cut over a wider population (5.88–6.20, 532 legs, −5.7 ± 1.6); the reading is the same.

**Calibration by ask band** (frozen 6.0 cut, all 17 dates)

| Ask band | Flagged: legs / mid / hit / Brier | Other starters: legs / mid / hit / Brier |
|---|---|---|
| 80–84¢ | 157 / 81.6 / 72.6% / 0.2048 | 764 / 81.3 / 79.5% / 0.1630 |
| 85–89¢ | 181 / 86.4 / 84.0% / 0.1345 | 993 / 86.3 / 86.9% / 0.1132 |
| 90–94¢ | 201 / 90.9 / 86.6% / 0.1177 | 957 / 91.2 / 92.6% / 0.0688 |
| 95¢+ | 118 / 95.7 / 90.7% / 0.0862 | 569 / 95.6 / 96.1% / 0.0367 |
| All | 657 / 88.3 / 83.3% | 3,283 |

**Robustness**

| Check | Result |
|---|---|
| Cluster by team | −5.9 ± 1.7 (27 teams, 54 players) |
| Leave one team out | −6.6 to −4.9 |
| Teams with a negative gap | 17 of 27 |
| Concentration | Six players hold 42 of about 110 misses (Wolf 11 of 32 legs, Adebayo 7 of 34, C. Martin 7 of 28, Gafford 6 of 22, Okoro 6 of 27, Santos 5 of 9) |
| One leg per player, date and stat | 545 units, 86.1% against a 89.3¢ mid; other starters 2,609 units, 89.9% against 89.4¢ |
| Minutes-SD bins (starters) | under 3: +1.0 ± 1.7 (407); 3–4.5: −1.0 ± 0.8 (1,647); 4.5–6: −0.5 ± 1.0 (1,229); 6–8: −5.8 ± 1.5 (511); 8+: −6.0 ± 5.2 (146) |
| Bench players | all: −0.2 ± 1.4 (1,455); with SD ≥ 6: −0.2 ± 2.7 (448) |
| By market, games with a closing line | assists −8.4 ± 2.5 (123), points −4.1 ± 3.1 (150), rebounds −4.1 ± 3.7 (138), threes −4.9 ± 3.5 (132); unflagged −1.4, +0.1, −0.3, +0.1 |
| By `n_short` | 0: −3.7 ± 7.8 (40); 1: −4.0 ± 2.1 (387); 2+: −9.3 ± 3.6 (230) |
| Star against non-star | star −3.0 ± 1.8 (193); under 30 minutes −7.1 ± 1.9 (464) |
| By closing spread | under 4: −10.3 ± 3.2 (239); 4–7.5: +1.8 ± 1.8 (178); 8+: −5.9 ± 5.1 (126). Not monotone |

The effect is a step at SD 6 on starters, not a slope, and it is not a few teams. It is partly a few players.

**Realised minutes on those legs** (legs with a box on disk)

| Group | Misses: legs / mean extra minutes / 4+ extra | Hits: legs / mean extra minutes / 4+ extra |
|---|---|---|
| Flagged | 88 / +3.7 / 43 (49%) | 455 / +0.2 / 113 (25%) |
| Other starters | 300 / +2.4 / 110 (37%) | 2,348 / −0.3 / 510 (22%) |

**Price-free replica.** 1,644 starter-games with 10 earlier games, four stats each. Volatile = minutes SD ≥ 6 over those 10.

| Ceiling definition | Volatile starters | Other starters |
|---|---|---|
| Stat above the player's own 10-game high | 6.6% of 1,168 stat-games (points 6.8, rebounds 5.8, assists 9.2, threes 4.5) | 7.1% of 5,408 (9.2, 6.8, 7.4, 5.2) |
| Stat ≥ 1.6 × the 10-game mean | 15.4% of 716 (points 12.9, rebounds 14.5, assists 14.3, threes 21.2) | 13.1% of 4,255 (9.5, 11.1, 12.0, 20.4) |
| 4+ minutes over the mean | 33.9% of 292 games | 21.5% of 1,352 |

A ceiling anchored on a trailing mean is exceeded 2.3 pp more often by volatile starters (z ≈ 1.6); one anchored on the 10-game high is not. That fits the CLA-161 mechanism (short games in the window pull the mean down) and it is well under half the priced gap. The rest is either how the market sets these rungs or noise.

**Rung against the player's last 10 games** (`reach10`; 5,395 of 5,713 NO legs matched by name)

| Times the rung was reached in the last 10 | Volatile starters | Other starters | Bench players |
|---|---|---|---|
| 0 | 197 / 87.8% / −3.5 ± 1.6 | 1,117 / 91.9% / +0.1 ± 1.0 | 549 / 91.1% / −1.0 ± 1.3 |
| 1 | 208 / 81.3% / −7.8 ± 2.7 | 1,172 / 89.2% / +0.3 ± 0.5 | 494 / 89.3% / −0.2 ± 1.7 |
| 2+ | 252 / 81.3% / −6.1 ± 2.2 | 994 / 83.5% / −2.2 ± 0.8 | 412 / 87.9% / +0.7 ± 2.5 |

- The market prices `reach10` (mean ask 91.9, 89.1, 86.4¢ across the rows). The residual is a lean at 2+ on starters (−2.2 ± 0.8; lead L3).
- The volatile-starter shortfall is smaller but present even where the player had not reached the rung in ten games.

**Where it has not held**

| Sample | Flagged | Unflagged |
|---|---|---|
| Placed NO legs, Dec 1–25, unique, player id join | 147 of 166, 88.6% (ask 89.0¢) | 1,175 of 1,305, 90.0% |
| Dec 26 forward day, NO at 80¢+ | 7 of 8 (ask 85.3¢) | 43 of 49 (ask 87.8¢) |

CLA-251 counted 150 of 170 and 1,166 of 1,296 with a slightly different de-duplication. The two counts give gaps of −1.4 and −1.8 pp, both inside one standard error.

### 3.4 Ticket level [M]

181 placed tickets with graded NBA player legs, Dec 1–25. Flag = NO leg at 80¢+ on a volatile starter, unique legs per ticket.

| Flagged NO legs on ticket | Tickets | With any NBA player leg missed | With a flagged leg missed | Flagged legs the only NBA player misses |
|---|---:|---:|---:|---:|
| 0 | 97 | 79 | — | — |
| 1 | 27 | 25 | 2 | 0 |
| 2 | 20 | 13 | 3 | 0 |
| 3+ | 37 | 37 | 12 | 0 |

A veto would have removed a losing leg from 17 tickets and rescued none. Tickets missed 2.3 to 3.8 NBA player legs on average.

### 3.5 Independence [M]

**Minutes** (starters' deviations from their own mean; 344 games)

| Pair | Pairs | ρ | Both 6+ short (independent rate) | Both 6+ long (independent rate) |
|---|---:|---:|---|---|
| Teammates, all games | 4,624 | +0.19 | 154 (74.4) | 125 (67.0) |
| Teammates, margin under 15 | 3,331 | +0.11 | 45 (53.6) | 121 (48.3) |
| Teammates, margin 15+ | 1,293 | +0.39 | 109 (20.8) | 4 (18.7) |
| Teammates, both stars | 1,262 | +0.27 | 58 (20.3) | 24 (18.3) |
| Opponents, all games | 5,568 | +0.16 | 133 (89.6) | 144 (80.7) |
| Opponents, margin under 15 | 4,021 | +0.08 | 25 (64.7) | 135 (58.3) |

Short nights are shared inside a team in blowouts; long nights are shared by both teams in close games.

**Real legs** (tracker panel, safest rung per player, date, stat and side, ask ≥ 85¢)

| Pair type | NO with NO: pairs / ρ ± SE / both missed (expected) | YES with YES | YES with NO |
|---|---|---|---|
| Teammates | 28,759 / +0.001 ± 0.003 / 240 (239.7) | 6,433 / +0.021 ± 0.016 / 75 (75.6) | 27,212 / +0.009 ± 0.007 |
| Opponents, same game | 34,465 / −0.009 ± 0.008 / 241 (286.8) | 8,064 / −0.008 ± 0.012 / 74 (93.8) | 33,590 / −0.014 ± 0.004 |
| Same player, two stats | 4,333 / +0.110 ± 0.018 / 72 (35.9) | 1,357 / +0.158 ± 0.040 / 32 (15.4) | 5,718 / −0.041 ± 0.014 / 32 (59.1) |
| Different games | 532,713 / −0.001 ± 0.001 | 132,747 / 0.000 ± 0.003 | 531,482 / +0.002 ± 0.001 |

- The minutes co-movement does not reach the legs. At 85¢+ a rung survives a normal blowout or a normal overtime often enough that teammates' and opponents' results are indistinguishable from independent.
- One player's two stats on the same side miss together about twice as often as independent legs would.
- A floor and a ceiling on the same player are negatively dependent: both hit less often than the product of their probabilities (about 1 point at 90¢ each).

**What dependence does to a ticket.** For two legs with probabilities p₁ and p₂, P(both hit) = p₁p₂ + ρ√(p₁q₁p₂q₂). At 90¢ each, ρ = +0.11 gives 0.820 against a product of 0.810. Positive dependence therefore helps a ticket at fixed leg probabilities; negative dependence hurts it. A cap on same-player legs has to rest on something else.

**Bought tickets, same player, two different stats** (Protected and standard series merged; combo markets excluded)

| Side | Unique stacks | Came home clean | Product of asks | Legs in stacks: unique / hit / gap | Other legs: unique / hit / gap |
|---|---:|---:|---:|---|---|
| NO | 132 | 104 (78.8%) | 77.7% | 249 / 88.4% / −0.5 ± 2.9 | 1,286 / 90.0% / +1.0 ± 0.9 |
| YES | 43 | 26 (60.5%) | 71.1% | 78 / 76.9% / −8.7 ± 3.9 | 697 / 85.2% / 0.0 ± 0.9 |

- NO stacks did what the arithmetic says: at or slightly above the product.
- YES stacks fell short because the stacked legs themselves hit 8.7 pp under their ask (78 legs on six dates; t = −2.2). CLA-282 reported the same direction (−3.8 pp). That level effect, not the correlation, is the basis for X1.
- 25 of 175 tickets held a YES stack; 49 held a NO stack.

### 3.6 Spread and role-lock leads [M, post hoc]

Starters' YES legs with a closing line on disk (13 dates).

| Class | Spread under 4 | Spread 4 and over |
|---|---|---|
| Stable starter, 90¢+ | 129 / 94.6% / +2.1 ± 2.2 | 132 / 93.2% / +0.3 ± 2.5 |
| Other starter, 90¢+ | 210 / 93.8% / +1.4 ± 1.8 | 229 / 89.5% / −2.9 ± 2.5 |
| Stable star, 90¢+ | 118 / 94.1% / +1.6 ± 2.4 | 104 / 91.3% / −1.5 ± 3.1 |
| Other star, 90¢+ | 137 / 92.7% / +0.5 ± 2.7 | 138 / 86.2% / −6.2 ± 3.7 |
| All starters, 85¢+ | 603 / 92.4% / +2.3 ± 1.3 | 654 / 89.6% / −0.5 ± 1.5 |

Star floors at 90¢+ by spread: under 4, 255 legs, +1.0 ± 1.9; 4–7.5, 120, −3.6 ± 3.3; 8+, 122, −4.8 ± 3.7.

The direction matches the minutes table in §3.1. It is not stable: before Dec 11 close-spread legs were the weaker group (+0.7 ± 3.8 against +3.1 ± 2.3), after Dec 11 the stronger (+3.0 ± 1.2 against −3.2 ± 1.7). No cell reaches two standard errors against its neighbour. Leads L1 and L2 only.

### 3.7 Protected floors and price [C, M]

- Protected YES legs run 3–5 pp under their ask whatever the bench or the minutes window looks like (CLA-251 §5.3: 351 panel legs, −3.7 ± 1.0; Dec 26: 144 legs, −3.3).
- The split that separates them is price: 96¢+ went 37 of 37 in CLA-251, 33 of 33 among starters here, and 38 of 38 across all YES legs on Dec 26.
- Minutes class adds nothing on top (§3.2).

### 3.8 Dabble [M]

392 graded NBA legs with a minutes state (462 of 476 were on 16-leg slips).

| Side | Stable-SD starter | Middle starter | Volatile starter | Bench player |
|---|---|---|---|---|
| Less | 63 of 94 (67.0%) | 61 of 94 (64.9%) | 31 of 44 (70.5%) | 38 of 66 (57.6%) |
| More | 22 of 31 (71.0%) | 17 of 28 (60.7%) | 4 of 6 | 17 of 29 (58.6%) |

- Less legs on volatile starters did not do worse; the sign is opposite to the Kalshi NO panel. Dabble lines sit near the median, not at an extreme rung, so the ceiling result does not transfer.
- Less on bench players (57.6%) against starters (66.8% of 232): 9 pp, about 1.4 standard errors. Logged.
- One slip of 64 carried the same player twice.

### 3.9 Multiplier efficiency [M arithmetic]

- A leg at ask *a* contributes a factor 1 ÷ *a* to the posted multiple. Swapping a flagged 90¢ NO leg for an unflagged 90¢ NO leg on another player costs no multiple.
- If the panel gap is real, each flagged leg multiplies the ticket's clean probability by about 0.94 (83.3 ÷ 88.8). Two flagged legs: 0.88. Four: 0.77. If the bought-leg gap is the truth (88.6 ÷ 90.0), four legs cost 0.94.
- `reach10` buys nothing: a rung reached 2+ times (ask 86.4¢, hit 84.3%) carries the multiple of 1.73 rungs never reached (ask 91.9¢, hit 91.3%), and 0.913^1.73 = 0.854. The two are within 1.3% of each other.
- Dropping a 90¢ leg without a replacement costs a factor 1.11 of multiple, about one leg.

---

## 4. The rules

### 4.1 Kalshi protected combos (100x, 250x, 500x, 1000x)

**Inclusion thresholds**

1. K1. A YES player prop must be on a `*PROT` series. Protected Picks stays enabled on the ticket.
2. K2. Anchor tier: `*PROT` YES at ask ≥ 96¢. A stable-minutes starter at 90–95¢ is a filler, not an anchor (`I_MIN_CLASS_STABLE`). A volatile starter at 96¢+ stays an anchor (`I_VOL_STARTER_YES`).
3. K3. Any minutes cushion used for a floor (projected minutes against the rung's requirement) uses `pmm_nb`, the blowout-free mean. CLA-161 showed the raw mean turns a projection bias into an apparent bench effect.
4. V1. A NO leg on points, rebounds, assists or threes for a volatile starter whose feed row is `OK` gets `W_VOL_STARTER_NO` and `shadow_p = p_book − 0.05`. In shadow the builder ignores it. If promoted it is the first leg dropped and the last added, and its replacement is a different player (R1).
5. V2. A NO leg in those markets on a starter with `n_short ≥ 2` gets `W_SHORT2_NO`. Judged only alongside V1 (CLA-251 §9.3).
6. V3. A NO leg in steals, blocks, double-double, combos or any other market on a volatile starter gets `I_VOL_STARTER_NO_UNTESTED_MARKET`. The panel holds no such legs; 14 placed ones went 13 of 14 (CLA-251 §6).
7. Data quality: V1 and V2 need the player's own row to be `OK` (his last game within 7 days, same team, 5+ games). Any other status downgrades V1 to `I_VOL_STARTER_STALE`. A `STALE` row or a team window more than 3 days old adds `I_MIN_STATE_STALE` without removing a V1 code, because V1 reads the player's window, not the team's. Thin or missing history gives `I_MIN_PLAYER_THIN`; a changed team gives `W_MIN_TEAM_CHANGED`; no feed row gives `W_MIN_UNMATCHED`; two feed rows sharing one name key give `W_MIN_AMBIGUOUS_KEY`.

**Vetoes.** None live. Candidate: V1 as a hard drop, gated by §7.1. Explicitly not vetoes: volatile or stable minutes on a YES floor; a deep or unstable team rotation; a wide closing spread; `reach10`; a stale or missing feed row.

**Probability.** `p_book` = mid on every leg. `prob_adjustment = 0`.

**Exposure caps**

| Cap | Level | Value | Basis |
|---|---|---|---|
| X1. YES legs per player per ticket | lint, proposed hard | 1 | stacked YES legs −8.7 ± 3.9 on bought tickets; stacks clean 60.5% against 71.1% [M]; [C: CLA-282, CLA-323, CLA-345] |
| X2. NO legs per player per ticket | information | log at 2+ | stacks clean 78.8% against 77.7% [M] |
| X3. V1-flagged NO legs per ticket | shadow lint | 1 | shared risk that the flag is real: 0.94 per leg [P] |
| X4. Slate dollars on tickets holding one flagged player's NO legs | shadow lint | 25% of the slate's dollars | same convention as CLA-345 X3 [P] |
| X5. NO ceilings on one team per ticket | information | log at 4+ | teammates ρ = +0.001 ± 0.003 [M] |

**Independence requirements**

- Different players multiply: teammates, opponents and different games, on both sides.
- Two legs of one player do not multiply. Same side: the product understates the pair. Opposite sides (a floor and a ceiling): the product overstates it by about 1 point; avoid the pairing unless the owner asks for it.
- V1-flagged legs are one model-risk bucket. Count them, cap them (X3, X4) and report `shadow_clean_ratio` = Π(`shadow_p` ÷ `p_book`).
- A tail-total booster must come from a different market family than the player legs it rides with, as today. Minutes stability adds one log: `I_OT_SHARED_GAME` when a ticket holds a NO total or NO team total and a NO player ceiling in the same game. Overtime (4.0% of games) lengthens every starter's night and adds points, but opponents' NO legs show no dependence at leg level, so there is no cap.

**Rungs.** R1. If the safer rung is at its exposure cap, switch to a different player. For a NO ceiling the safer rung is the higher threshold; never move to a lower threshold on the same player. Replacement pool: same market and side, a different player, ask within 2¢, not a volatile starter, not already on the ticket, feed row `OK`. If the pool is empty the leg is dropped. `pick_replacement` in CLA-251's module implements this and is not called by anything.

**Boosters.** B1. No tail-total, team-total or alt-spread threshold comes from bench stability, rotation overlap or starter changes [C: CLA-161 §6–7]. `stchg_game` stays on the game row for the one open cell (NBA YES-over floors in games where both teams have been changing starters: 50 of 50 on box scores, no priced legs).

**Right tail.** No YES right-tail leg is licensed by this feed; the panel has no priced sample. Volatile starters are the players whose long nights are most frequent (9.9%), which is a reason to keep NO ceilings off them, not a reason to buy their overs.

**Logged leads (no action)**

| Lead | Definition | Evidence |
|---|---|---|
| L1 `I_WIDE_SPREAD_STAR_FLOOR` | Star, YES 90–95¢, absolute closing spread ≥ 8 | 122 legs, −4.8 ± 3.7; short nights 10–11% against 5% |
| L2 `I_ROLE_LOCKED_CLOSE` | Stable starter, YES 90¢+, spread under 4 | 129 legs, +2.1 ± 2.2 |
| L3 `I_NO_RUNG_REACHED_2PLUS` | NO leg on a starter, rung reached 2+ times in his last 10 | 1,246 legs, about −3 pp; other starters −2.2 ± 0.8 |

### 4.2 Dabble 16-leg slips

- D1. Exactly 16 legs.
- D2. One leg per player.
- D3. No rank change, no More/Less change and no player swap from any minutes-stability flag.
- D4. Log `I_DABBLE_VOL_STARTER_LESS` and `I_DABBLE_BENCH_LESS` as extra columns. No tie-break is proposed: the volatile-starter sign on Dabble is opposite to Kalshi's.

### 4.3 Pre-bet audit and post-mortem

| Code | Meaning | Blocks? |
|---|---|---|
| `E_YES_NOT_PROT` | YES player prop off a Protected series | Standing order; existing audit |
| `W_VOL_STARTER_NO` | NO ceiling, tested market, volatile starter, fresh row | No |
| `W_SHORT2_NO` | NO ceiling, tested market, starter with 2+ short games | No |
| `W_VOL_NO_STACK` | 2+ `W_VOL_STARTER_NO` legs on one ticket | No |
| `W_VOL_PLAYER_USD_CAP` | One flagged player's NO legs ride on over 25% of slate dollars | No |
| `W_SAME_PLAYER_MULTI_YES` | A player holds 2+ YES legs on one ticket | No in shadow |
| `W_SAME_PLAYER_MULTI_NO` | A player holds 2+ NO legs on one ticket | No |
| `W_MIN_TEAM_CHANGED`, `W_MIN_UNMATCHED`, `W_MIN_AMBIGUOUS_KEY` | Traded since the window; no feed row; two feed rows share the name key | No |
| `I_VOL_STARTER_NO_UNTESTED_MARKET`, `I_VOL_STARTER_STALE`, `I_VOL_STARTER_YES` | Flag context outside the tested cell | No |
| `I_MIN_CLASS_STABLE`, `I_PRICE_BELOW_96` | Class and tier context on YES legs | No |
| `I_TEAM_NO_STACK`, `I_OT_SHARED_GAME` | 4+ NO ceilings on one team; NO total and NO ceiling in one game | No |
| `I_MIN_STATE_STALE`, `I_MIN_PLAYER_THIN` | Old or thin window | No |

`blocks` is always empty for this feed.

**Post-mortem.** For every missed NBA player leg record: the flags at bet time, `pmm`, `pmsd`, `n_short`, tonight's minutes, final margin, overtime, and one tag from CLA-251 §3.3 (`MISS_CEILING_ON_EXTRA_MINUTES` for a missed NO leg with 4+ extra minutes, `MISS_FLOOR_ON_SHORT_MINUTES` for a missed YES leg with 4+ fewer, `BLOWOUT`). A slate line reports flagged NO legs, hits, mean mid and the running forward tally for §7.1. On placed legs so far, 42.9% of missed NO legs carried 4+ extra minutes against 27.6% of hits [C: CLA-251 §8.2].

---

## 5. Worked examples

### 5.1 Tonight's 28 tickets through the lint [M, pre-bet fields only]

Inputs: CLA-251's 15:48 UTC feed and the pre-bet ticket file. No result field was read. The feed is provisional: the NBA box folder has no games for Dec 22–24 or Dec 26, so most team windows end 6–7 days ago (CLA-251 §11).

The rule stage wrote 1,427 NBA player ticket-legs (1,247 YES, 180 NO); 28 are unmatched (five names with accented letters). Only the four NO-ladder tickets carry player NO legs.

| Ticket | Stake | Legs | NO ceilings | Volatile starter, tested market (`W_VOL_STARTER_NO`) | Volatile starter, untested market | `W_SHORT2_NO` | Players with 2+ NO legs | Most NO legs, one game | Most NO legs, one team | Games with a NO total and a NO ceiling | `shadow_clean_ratio` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA_NO90 100x | $3.48 | 49 | 32 | 3 | 3 | 3 | 0 | 6 | 4 | 3 | 0.841 |
| NBA_NO90 250x | $3.42 | 59 | 38 | 4 | 3 | 3 | 0 | 7 | 5 | 3 | 0.794 |
| NBA_NO90 500x | $3.35 | 73 | 48 | 2 | 3 | 1 | 0 | 9 | 5 | 3 | 0.892 |
| NBA_NO90 1000x | $3.12 | 88 | 62 | 3 | 6 | 3 | 11 | 9 | 6 | 4 | 0.841 |

Totals across the 28 tickets ($80.88):

- `E_YES_NOT_PROT`: 0. Every YES NBA player leg is on a Protected series.
- YES tiers: 212 anchors (96¢+), 847 at 90–95¢, 188 under 90¢.
- YES legs by minutes class: stable 501, middle 459, bench 154, volatile 113, unknown 20. By §3.2 the class carries no information on these legs.
- Ticket codes: `W_VOL_NO_STACK` 4, `I_TEAM_NO_STACK` 4, `I_OT_SHARED_GAME` 4, `W_SAME_PLAYER_MULTI_NO` 1, `W_SAME_PLAYER_MULTI_YES` 9, `W_VOL_PLAYER_USD_CAP` 0.
- 1,233 of the 1,427 rows carry `I_MIN_STATE_STALE` (team window older than 3 days). Tonight's flags are a format sample.

Players behind the flagged NO legs:

| Player | Last-10 minutes | Minutes SD | Short games | Market | Code | Tickets | Dollars |
|---|---:|---:|---:|---|---|---:|---:|
| Quentin Grimes | 33.1 | 7.58 | 2 | threes | `W_VOL_STARTER_NO`, `W_SHORT2_NO` | 4 | $13.37 |
| Precious Achiuwa | 24.4 | 10.01 | 2 | rebounds; blocks | `W_VOL_STARTER_NO`, `W_SHORT2_NO`; untested | 4 | $13.37 |
| Isaiah Joe | 26.5 | 9.99 | 2 | threes | `W_VOL_STARTER_NO`, `W_SHORT2_NO` | 3 | $10.02 |
| Dylan Harper | 30.5 | 8.10 | 1 | points | `W_VOL_STARTER_NO` | 2 | $6.77 |
| Kingston Flemings | 29.6 | 7.20 | 2 | steals, double-double | untested market | 4 | $13.37 |
| Matisse Thybulle | 22.3 | 7.70 | 2 | steals | untested market | 3 | $10.02 |
| Ace Bailey | 30.8 | 6.07 | 1 | steals | untested market | 3 | $10.02 |
| Ja Morant | 30.8 | 7.11 | 1 | double-double | untested market | 2 | $6.47 |

Reading:

- X3 (one V1-flagged NO leg per ticket) fires on all four NO tickets. If the panel gap is real those legs cost each ticket 11–21% of its clean probability; if the bought-leg result is the truth, 3–6%.
- X4 does not fire: the largest exposure is $13.37, 16.5% of the slate.
- More than half of the volatile-starter NO legs are in markets this brief cannot judge.

This is a log. It is not a statement about how tonight's tickets will settle, and nothing was changed.

### 5.2 One flagged leg, tested market

`KXNBA3PTPROT-26DEC27MEMLAL-LALQGRIMES5-5`, NO, ask 92¢, bid 90¢.

1. NO leg on a Protected series: K1 does not apply to NO legs. Tier `no_ceiling`. `p_book` 0.91.
2. Quentin Grimes: started his last 10, mean 33.1 minutes, SD 7.58, two short games. Volatile starter, player row `OK`.
3. Threes is a tested market: `W_VOL_STARTER_NO`, `W_SHORT2_NO`, `shadow_p` 0.86.
4. His team's window is over 3 days old: `I_MIN_STATE_STALE`.
5. `prob_adjustment` 0, `blocks` empty. The leg stays on the ticket.

### 5.3 One flagged leg, untested market

`KXNBASTLPROT-26DEC27UTASAC-UTAABAILEY19-3`, NO, ask 90¢, bid 88¢, `p_book` 0.89. Ace Bailey: 30.8 minutes, SD 6.07. Steals has no priced sample, so the row carries `I_VOL_STARTER_NO_UNTESTED_MARKET` and no `shadow_p`.

### 5.4 A same-player stack

The 1000x NO ticket holds two or more NO legs on each of 11 players (for example a blocks ceiling and a rebounds ceiling on Precious Achiuwa). Code: `W_SAME_PLAYER_MULTI_NO`, log only. Bought NO stacks came home at their ask product. The same pattern on the YES side would raise `W_SAME_PLAYER_MULTI_YES`, and X1 would ask the builder for one leg.

### 5.5 Rung at its cap [P decision]

Dylan Harper, NO 35+ points at 90¢, on two tickets. Suppose a 40+ rung existed and had reached its exposure cap. R1: do not go to 30+. Take a different player's points NO within 2¢ of the ask who is not a volatile starter. If none is in the pool, the ticket carries one leg fewer and the builder makes up the multiple elsewhere.

### 5.6 A star floor

A stable-minutes star's Protected points floor at 93¢ and the same player's lower rung at 97¢. K2: the 97¢ leg is an anchor; the 93¢ leg is a filler with `I_PRICE_BELOW_96` and `I_MIN_CLASS_STABLE`. Stable Protected legs at 90–95¢ hit 83.6% of 61; the class does not earn anchor status. If the game closes at a spread of 8 or more, the row also carries `I_WIDE_SPREAD_STAR_FLOOR`.

### 5.7 A booster

A NO-Over tail total and three NO player ceilings in one game: `I_OT_SHARED_GAME`. Overtime is the shared event (4.0% of games; 57% of starters then play 6+ over their mean). Leg-level dependence between opponents' NO legs is nil, so the booster stays.

### 5.8 A ladder in dollars [P]

Tonight's NO ladder is four rungs for $13.37. A flagged player on all four rides on $13.37, 16.5% of the $80.88 slate: under the 25% line ($20.22), so `W_VOL_PLAYER_USD_CAP` does not fire. On a slate made only of that ladder he would ride on 100%, and X4 would ask for his legs on one rung.

### 5.9 Dabble

A 16-leg slip with a Less leg on a volatile starter: no change (31 of 44 such legs hit). A slip of 15 after a scratch is refilled to 16 from the builder's own ranking; this feed has no say in the refill.

### 5.10 Post-mortem

A missed NO rebounds leg on a volatile starter who played 38 minutes against a 29.6 mean: `MISS_CEILING_ON_EXTRA_MINUTES`, `VOL_STARTER`. The forward tally for §7.1 gains one flagged miss.

---

## 6. Prototype

### 6.1 Stages

| Stage | Input | Output | Ran here? |
|---|---|---|---|
| State builder | Box scores | Minutes-stability feed (`cla251.bench_minutes_stability.v1`) | No; CLA-251's Python module, 25 passing tests in its session |
| R1 leg rules | Feed + ticket legs | `cla346.minutes_stability_rules.v1` | Yes, inline `jq`, on tonight's tickets (1,427 rows) and on constructed fixtures |
| R2 ticket lint | R1 rows | `cla346.minutes_stability_ticket.v1` | Yes, inline `jq` (28 ticket rows, 8 slate-player rows) |
| Post-mortem | R1 rows + box scores | CLA-251 `…v1.pm` rows | No |

The two stage programs are saved as `stage_r1_legrules.jq` and `stage_r2_ticketlint.jq`. This runner refuses `jq -f`, so they are run by pasting the body inline. No Python port of the rule stage was written; the pseudocode below is the specification. Every output row was checked: `prob_adjustment` 0, `stake_shift_usd` 0, `blocks` empty, `action` `LOG_ONLY` on all 1,427 leg rows.

### 6.2 Pseudocode

```python
TESTED = {"points", "rebounds", "assists", "threes"}

def leg_rules(leg, row):                      # row = feed row or None
    codes, shadow_p = [], None
    p_book = (leg.ask + leg.bid) / 2 if leg.bid is not None else leg.ask
    if row is None:
        return out(leg, p_book, ["W_MIN_UNMATCHED"], None)
    starter  = row.pn >= 5 and row.psr >= 0.5
    volatile = starter and row.pmsd >= 6.0
    stable   = starter and row.pmsd < 4.0 and row.n_short == 0
    fresh    = row.status == "OK"              # the player's own window
    if row.status in ("THIN_HISTORY", "NO_HISTORY"): codes.append("I_MIN_PLAYER_THIN")
    if row.status == "TEAM_CHANGED":                 codes.append("W_MIN_TEAM_CHANGED")
    if row.status == "STALE" or row.team_stale_days > 3:
        codes.append("I_MIN_STATE_STALE")
    if leg.side == "yes":
        if not (leg.protected or leg.series.endswith("PROT")): codes.append("E_YES_NOT_PROT")
        if leg.ask < 0.955: codes.append("I_PRICE_BELOW_96")
        if volatile:        codes.append("I_VOL_STARTER_YES")
        if stable:          codes.append("I_MIN_CLASS_STABLE")
    else:
        if volatile and leg.market in TESTED and fresh:
            codes.append("W_VOL_STARTER_NO"); shadow_p = round(p_book - 0.05, 4)
        elif volatile and leg.market in TESTED:
            codes.append("I_VOL_STARTER_STALE")
        elif volatile:
            codes.append("I_VOL_STARTER_NO_UNTESTED_MARKET")
        if starter and row.n_short >= 2 and leg.market in TESTED and fresh:
            codes.append("W_SHORT2_NO")
    return out(leg, p_book, codes, shadow_p)   # prob_adjustment 0, blocks []

def ticket_lint(ticket, rows, slate_usd, usd_by_flagged_player):
    codes = []
    vol_no = [r for r in rows if "W_VOL_STARTER_NO" in r.codes]
    if len(vol_no) >= 2:                                  codes.append("W_VOL_NO_STACK")
    if any_player_with(rows, side="yes", n=2):            codes.append("W_SAME_PLAYER_MULTI_YES")
    if any_player_with(rows, side="no", n=2):             codes.append("W_SAME_PLAYER_MULTI_NO")
    if max_no_legs_per_team(rows) >= 4:                   codes.append("I_TEAM_NO_STACK")
    if games_with_no_total_and_no_ceiling(ticket) >= 1:   codes.append("I_OT_SHARED_GAME")
    if any(usd > 0.25 * slate_usd for usd in usd_by_flagged_player.values()):
        codes.append("W_VOL_PLAYER_USD_CAP")
    ratio = prod(r.shadow_p / r.p_book for r in vol_no)   # 1.0 when none
    return dict(codes=codes, shadow_clean_ratio=ratio, blocks=[], action="LOG_ONLY")
```

### 6.3 Shadow-output schema

**Leg row**, `cla346.minutes_stability_rules.v1`, one per ticket-leg:

| Field | Type | Meaning |
|---|---|---|
| `schema`, `slate_date`, `ticket_tag` | string | Fixed id; slate; ticket |
| `ticker`, `side`, `series`, `protected`, `market` | string, bool | Leg identity; `market` from the series prefix |
| `player`, `player_key`, `team`, `game_key` | string | Name, letters-only key, team, game |
| `ask`, `bid`, `p_book` | number | Side quote and mid |
| `tier` | string | `anchor_96`, `filler_90_95`, `sub90`, `no_ceiling` |
| `status`, `pn`, `psr`, `pmm`, `pmsd`, `n_short`, `pmm_nb` | mixed | Feed state (§2.2) |
| `is_starter`, `star`, `min_class` | bool, string | `volatile`, `stable`, `middle`, `non_starter`, `unknown` |
| `codes` | array | §4.3 |
| `shadow_p` | number or null | `p_book − 0.05` on `W_VOL_STARTER_NO` only |
| `prob_adjustment`, `stake_shift_usd` | number | Always 0 |
| `blocks`, `action` | array, string | Always `[]`, `LOG_ONLY` |

Fields to add once sources are wired: `reach10` (needs the stat window), `spread_abs` (needs the closing line at build time), `result` (post-mortem only).

**Ticket row**, `cla346.minutes_stability_ticket.v1`: `schema`, `slate_date`, `ticket_tag`, `stake_usd`, `target_multiple`, `protected_picks`, `n_legs`, `n_nba_player_legs`, `n_unmatched`, `n_yes`, `n_no_ceilings`, `n_vol_no`, `n_vol_no_untested`, `n_short2_no`, `n_vol_yes`, `n_same_player_multi_yes`, `n_same_player_multi_no`, `max_no_per_game`, `max_no_per_team`, `ot_shared_games`, `shadow_clean_ratio`, `codes`, `blocks`, `action`.

### 6.4 Known gaps

- The feed's team windows are stale until a complete nightly box pull exists (CLA-251 §11). Forward counts are invalid on stale slates (§7.4).
- Name join: accented names do not match the letters-only key. Join by player id where the leg has one.
- `reach10` and `spread_abs` were computed in analysis passes, not in the rule stage.
- Steals, blocks and double-double ceilings, which make up much of tonight's NO ladder, have no priced history.
- Stage behaviours found while building fixtures:
  - `max_no_per_game` and `max_no_per_team` count legs, not players.
  - `I_VOL_STARTER_STALE` fires for any status other than `OK`, including a changed team.
  - A leg marked `protected: true` on a series that does not end in `PROT` passes `E_YES_NOT_PROT`, as specified; the production test is the same (CLA-251 §3.4).
  - Points-rebounds-assists combos (26 YES legs tonight) and triple-double (1 NO leg) map to market `other`.
  - `W_VOL_PLAYER_USD_CAP` counts a player whose only flagged leg is in an untested market.
  - A null ask or null minutes SD passes a less-than test in `jq`; both are guarded.
  - Non-ticket rows were filed under a null key in the first version of stage R2; fixed, output unchanged.

---

## 7. Promotion criteria

Standing bar for anything below: forward out-of-sample, cluster-robust t ≥ 3.0, logged in the multiple-testing ledger, paper-tested on single contracts, then Blaine's approval. Nothing here is promoted.

### 7.1 V1, volatile-starter NO ceilings (CLA-161 §11.1 criteria, unchanged)

Sample: forward rows from Dec 26 on; NO legs at 80¢+ in the four tested markets; quote under 5¢ wide where a bid exists; 6.0 cut frozen.

| # | Condition | Status |
|---|---|---|
| 1 | 12+ new slate dates, 300+ flagged legs, 60+ of them placed | 1 date, 8 legs |
| 2 | Flagged gap ≤ −3.0 pp with date-clustered t ≤ −3.0 (raised from −2.0 to the standing bar) | not assessable |
| 3 | Flagged minus unflagged ≤ −3.0 pp | not assessable |
| 4 | Flagged worse than unflagged on 60%+ of dates with 10+ flagged legs | no qualifying date |
| 5 | Placed flagged NO legs 2.0+ pp below placed unflagged NO legs | Dec 1–25: −1.4 to −1.8 |
| 6 | Walk-forward Brier of the shifted probability on flagged legs no higher than the mid's | panel: 0.13421 against 0.13607 |
| 7 (new) | At least one forward ticket on which flagged legs were the only misses, or a replay showing the switch rule changes a ticket result | 0 of 84 in December |

Retire if the forward gap is above −1.5 pp at 300 flagged legs, or if condition 5 has the wrong sign at 100 placed flagged legs. If promoted, the action is the switch-player rule, never a probability shift.

### 7.2 X1, one YES leg per player

Already carried by three briefs. Evidence here: 78 stacked YES legs, −8.7 ± 3.9 (t = −2.2), six dates. Promote to a hard lint on Blaine's approval, or on 150 further stacked YES legs with a gap ≤ −4.0 pp and t ≤ −3.0. Cost: 25 of 175 December tickets would each have lost one leg.

### 7.3 Leads L1–L3 (set now, before forward data)

| Lead | Promote to a shadow tie-break if | Retire if |
|---|---|---|
| L1 wide-spread star floor | 300 forward legs, gap ≤ −3.0 pp, t ≤ −3.0, same sign in both halves | gap above −1.0 at 300 legs |
| L2 role-locked close-spread floor | 300 forward legs, flagged minus rest ≥ +3.0 pp, t ≥ 3.0, Protected legs same sign | difference under +1.0 at 300 legs |
| L3 NO rung reached 2+ | 400 forward legs on starters, gap ≤ −2.0 pp, t ≤ −3.0 | gap above −0.5 at 400 legs |

### 7.4 Data gate

A slate counts toward §7.1–7.3 only if at least 95% of its feed rows have `team_stale_days ≤ 3` and `cutoff_lag_days = 0`. Log every candidate leg, not only bought ones; at about 42 flagged NO legs per slate the 12-date minimum then binds first.

### 7.5 Closed

Team bench-minutes SD, rotation count, overlap, starter changes and the composite: rejected as probability inputs (CLA-161, CLA-251). Stable-minutes and volatile-minutes classes on YES floors: rejected here (§3.2). NCAAB: closed for live use.

---

## 8. Limits and what was not verified

- One season. 17 slate dates on the panel, 13 with a closing line, 4 with Protected legs, 1 forward day.
- The volatile-starter cut (6.0) and the flag came out of CLA-161's search of about 530 tests. A |z| of 3.9 on the panel does not clear that search honestly; that is why the bought-leg and forward results decide.
- The panel is last pre-tip quotes on tracked legs, not fills. Bought legs pass live gates and are priced at placement.
- `legs_all.jsonl` leg-level results were used. Ticket-level win fields there are known to be unreliable and were not used. "Only miss" in §3.4 counts NBA player legs only.
- The replica's 1.6 × mean ceiling is my construction; it is not how Kalshi sets rungs.
- The `reach10` join is by name and matched 94% of NO legs. Its box dates are UTC, which can drop one earlier late-tip game from a window; it cannot add a later one.
- Spread tables use the closing line. A pre-bet rule would see an earlier line.
- The pair-dependence jackknife treats dates as independent.
- Not verified: Kalshi's combo pricing for same-player legs (whether the quote already discounts them); the feed's flags for tonight against a fresh box pull; any line number in production files.
- `python3` was refused, so nothing in Python ran in this session.

---

## 9. Multiple-testing ledger entry

| Field | Value |
|---|---|
| Brief | CLA-346, leg-selection rules, bench-depth minutes stability (NCAAB-03) |
| Run | 2026-12-27, 6:08–6:45 PM PT, Claude Architect worker 4, inline `jq` |
| Data cut-off | Outcomes through 2026-12-26. No result dated 2026-12-27 or later was read |
| Pre-specified tests | T1 stable-minutes YES 90¢+ (null, +0.4 ± 1.8); T2 volatile-minutes YES 90¢+ (null, +1.3 ± 2.4); T3 volatile-minutes NO 80¢+ replication (−5.8 ± 1.5; not new, found in CLA-161) |
| Post hoc cells printed | About 260 (minutes classes, spread buckets, pair types, robustness splits, replica, `reach10`, role-lock table, stacks, Dabble) |
| Expected false positives at \|z\| ≥ 2 | About 13 |
| Leads opened | L1, L2, L3 (shadow fields only) |
| Promotions | 0 |
| Stake impact | $0 |

---

## 10. Files

All under `research/claude_architect/reports/CLA-346_scripts/`.

| File | Content |
|---|---|
| `README.md` | Inputs, run order, which programs ran, stage defects |
| `pg346.jsonl`, `hist346.json`, `legs346.jsonl` | Player-game table with as-of windows; per-player history; the 13,591 legs with window fields |
| `pass_a_build_pg346.jq` … `pass_f_spread_ot.jq` (10 files) | The first ten analysis programs, as run (§3.1, §3.2, §3.4, §3.5, §5.1) |
| `passes_late.md` | The nine later programs, as run (§3.3 robustness, replica, `reach10`, §3.5 stacks, §3.6, §3.8, Dec 26) |
| `stage_r1_legrules.jq`, `stage_r2_ticketlint.jq` | The rule stage |
| `shadow_cla346_legrules_2026-12-27.jsonl` | 1,427 leg rows for tonight, pre-bet fields only |
| `shadow_cla346_ticketlint_2026-12-27.jsonl` | 28 ticket rows and 8 slate-player rows |
| `fixtures_legs.jsonl`, `fixtures_stage_r1.jsonl`, `fixtures_stage_r2.jsonl`, `fixtures_expected.jsonl` | Constructed edge cases and the stage's output on them |
| `ledger_entry_cla346.json` | The §9 ledger entry |
