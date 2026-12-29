# CLA-416: Failure-mode and post-mortem review of receiver drops, contested targets and route role (NFL-11)

**Worker 4, Claude Architect, December 27, 2026 (9:40–10:00 PM PT). Research and shadow only.**
Blaine's research-only hold (Dec 27, 12:36 PM PT) applies. Nothing here changes live code, places a bet, or sends an RFQ. Every fix below is a proposal that needs Blaine's yes.

Scripts, extracts and every program body are in `research/claude_architect/reports/CLA-416_scripts/` (see `README.md`). All analysis ran as inline `jq`. `python3` needed approval in this runner, so the Python prototype `cla416_receiver_postmortem.py` is **unexecuted**.

---

## 0. Bottom line

1. **Drops and contested catches did not sink our receiving legs.** Of the 46 missed YES receiving floors on real December tickets, 37 (80%) were **target-volume** misses: the player drew at most two-thirds of his as-of targets per game. Only **2** were catch shortfalls (the drop-like class), and 7 were yards-per-catch shortfalls. Of the 10 missed NO ceilings, 8 were target spikes. The NFL-11 topic explains about 4% of receiving misses.
2. **The volume misses could not be forecast from the player's own history.** Hits and misses had the same as-of cushion (median L8 stat ÷ rung 2.02 vs 1.97), the same L8 hit rate at the rung (0.82 vs 0.81) and the same target volatility. Pre-game spread and total barely move the chance of a team-wide target collapse (21% base rate; 27% for 7-point underdogs).
3. **No receiving rule saves a single ticket.** All 66 tickets lost, with a median of 43 legs and 7 misses, and 56 had five or more misses. No ticket's misses were all receiving legs. The levers that matter are leg **price**, **timing** and **leg count**, not receiver micro-stats.
4. **The price region is where the damage was.** Receiving legs with a pre-game ask of 90c or more hit 42 of 45 (93.3%, ask 0.923, Brier 0.063). YES floors bought under 90c hit 41 of 67 (61.2%, ask 0.814, −20.2 pp). `*PROT` YES receiving legs under 96c hit 37 of 61 (60.7%, ask 0.853, −24.7 ± 10.4 pp, 7 games). That repeats the CLA-276/394 YES-floor regime finding, now on receiving legs.
5. **At the 96c bar, the NFL receiving YES lane is nearly empty.** Of 2,210 receiving rungs quoted on Dec 26, 6 had a YES ask of 96c or more, and none of those 6 was under 5c wide. Under the standing order (switch players, never move to a tighter rung), the answer on most NFL slates is **no receiving YES floor**: use another player or sport.
6. **Role flags are tags, not vetoes.** On real tickets, "shallow-role" YES floors hit 15 of 27 against an 85.7% rate for the rest at similar asks. That looks dramatic, but it is six games, and on 1,797 historical 0.90+ YES floors the same flag hit 95.6% against a rated 95.1%. Drop-proxy flags (low catch rate over expected, low relative catch rate) are null on both sets.

**Proposed (pending Blaine):**
- P0: keep the existing `*PROT` YES ≥ 96c bar and apply it to receiving legs.
- P1: receiving legs pre-game only.
- P2: one receiving leg per player per ticket (existing CLA-314/407 rule).
- P3: a pre-bet audit that fails any leg with no recorded ask.
- Tags only: role, drop and team-stack shadow flags.

Nothing reached the forward t ≥ 3.0 promotion bar. There is nothing to promote.

---

## 1. Scope, data and sealing

| Item | Value |
|---|---|
| Ticket set | 66 graded Kalshi combo tickets with at least one NFL receiving leg, legs dated Dec 14–26, 2026 (from `CLA-407_scripts/dec_nfl_legs_v2.jsonl`) |
| Ticket outcomes | 0 won; median 43 legs and 7 misses per ticket; 56 with 5+ misses |
| Stakes | Known on 47 tickets, **$164.23**; the 19 unknown are mostly `U_…`/`untracked_…` tags |
| Receiving ticket-legs | 479 (`KXNFLREC` 80, `KXNFLRECPROT` 100, `KXNFLRECYDS` 179, `KXNFLRECYDSPROT` 120); 472 graded (370 hit, 102 miss), 7 void |
| Distinct legs | 286 graded ticker × side × timing; 181 with a recorded ask, in **8 games** |
| Timing | PRE 296, LIVE 78, UNK 105 ticket-legs (UNK = no placement time; mostly untracked tickets) |
| Sports | NFL only. This topic is NFL-specific; NCAAF receiving legs do not appear on the real tickets. |
| Seal | Ticket legs are filtered by ticker date token ≤ 26DEC26 (the CLA-396 trap). Box scores came only from the four Dec 25–26 ESPN files named in the README. Dec 27–28 quotes were used for **supply counts only**. No Dec 27+ result was opened. |

**Join quality.**
- 430 WR/TE legs joined to CLA-227's as-of twins. The other 49 legs are RBs, whose box lines come from `CLA-137 rp.jsonl`.
- Every graded leg with a box line (463 of 463) reproduces Kalshi's grade from the realised stat and rung.
- Nine legs (Dawson Knox and Tory Horton) have no receiving line.

**As-of discipline.**
- Twins (`adot`, `snsh`, `croe`, `crel`, `yacoe`, `cr`, targets per game) cover the last 8 targeted games strictly before the leg's week.
- Flag cuts are CLA-227's 2026 cuts, computed from 2023–2025 only.
- L8 cushions use only games before the leg week.

---

## 2. Leg-level results (calibration against the ask)

Distinct legs (ticker × side × timing). The hit rate is over all graded legs; ask, gap (hit − ask) and Brier score are over legs that have an ask.

| Class | n | Hits | Hit rate | n with ask | Mean ask | Gap | Brier |
|---|---:|---:|---:|---:|---:|---:|---:|
| All receiving | 286 | 219 | 76.6% | 181 | 0.852 | −6.2 pp | 0.160 |
| NO receptions | 38 | 34 | 89.5% | 38 | 0.870 | +2.4 | 0.086 |
| NO yards | 64 | 55 | 85.9% | 57 | 0.855 | +4.0 | 0.094 |
| YES receptions (std) | 15 | 15 | 100% | 8 | 0.805 | +19.5 | 0.046 |
| YES receptions `*PROT` | 43 | 33 | 76.7% | 30 | 0.885 | −15.2 | 0.202 |
| YES yards (std) | 62 | 39 | 62.9% | 13 | 0.760 | −6.8 | 0.203 |
| YES yards `*PROT` | 64 | 43 | 67.2% | 35 | 0.843 | **−30.1** | 0.321 |

By timing:
- PRE: 124 of 149 (83.2%), ask 0.854, gap −3.0, Brier 0.143.
- LIVE: 36 of 53 (67.9%), ask 0.848, gap −10.8, Brier 0.179.
- UNK: 59 of 84 (70.2%); only 4 have an ask.

By position: WR 135 of 185 (73.0%), TE 55 of 65 (84.6%), RB 29 of 36 (80.6%).

**Ask bands (all timings, legs with an ask):**

| Ask | n | Hit rate | Mean ask | Gap | Brier |
|---|---:|---:|---:|---:|---:|
| < 0.85 | 74 | 67.6% | 0.776 | −10.0 | 0.231 |
| 0.85–0.89 | 46 | 78.3% | 0.873 | −9.1 | 0.178 |
| 0.90–0.95 | 54 | 92.6% | 0.923 | +0.3 | 0.068 |
| ≥ 0.96 | 7 | 100% | 0.966 | +3.4 | 0.001 |

**Pre-game only, by side:**

| Side | Ask | n | Hits | Hit rate | Mean ask | Brier |
|---|---|---:|---:|---:|---:|---:|
| YES | < 0.85 | 28 | 18 | 64.3% | 0.780 | 0.272 |
| YES | 0.85–0.89 | 18 | 14 | 77.8% | 0.872 | 0.183 |
| YES | ≥ 0.90 | 13 | 11 | 84.6% | 0.930 | 0.135 |
| NO | < 0.85 | 25 | 20 | 80.0% | 0.786 | 0.164 |
| NO | 0.85–0.89 | 15 | 14 | 93.3% | 0.877 | 0.063 |
| NO | ≥ 0.90 | 32 | 31 | 96.9% | 0.920 | 0.034 |

Reading:
- At 90c and above the ask is calibrated (+0.3 pp on 54 legs).
- Below 90c, YES receiving floors ran 10–30 points under their asks. This is the Dec 16–26 YES-floor regime CLA-394 found on NBA props, which hit standard and `*PROT` YES alike.
- NO receiving ceilings held up at every band. However, **standing orders bar player NO ceiling legs on live tickets**, so that side is evidence only. This report does not recommend it.

**Chronological split (week 15 → week 16, distinct legs with an ask):**

| Cell | Week 15 | Week 16 |
|---|---|---|
| YES, PRE, ask ≥ 0.90 | 1/2 | 10/11 |
| YES, PRE, ask < 0.90 | 3/6 | 29/40 (72.5%, ask 0.809) |
| YES, not PRE | 53/82 (64.6%, ask 0.805) | 19/26 (73.1%) |
| NO, PRE, ask ≥ 0.90 | 24/25 | 7/7 |
| NO, PRE, ask < 0.90 | 6/6 | 28/34 (82.4%, ask 0.834) |

The cell directions repeat across the two weeks, but each week holds only 3–5 games with asks.

---

## 3. Miss autopsy: what actually failed

A cause class was assigned to each distinct missed leg from its realised box line against as-of expectations (README A2):
- `V_volume`: targets ≤ 0.67 × as-of targets per game.
- `C_catch`: receptions − targets × as-of catch rate ≤ −1.0. This is the drop and contested-catch class.
- `E_eff`: enough catches, but short on yards.
- For NO legs, the mirror classes: `V_spike` (targets ≥ 1.5 ×), `C_catch_up` and `E_eff_up`.

| Missed side | n | Volume | Catch (drop-like) | Efficiency | Median realised ÷ rung |
|---|---:|---:|---:|---:|---:|
| YES floors | 46 | **37** (21 `*PROT`, 14 PRE) | **2** (both `*PROT`) | 7 | 0.50 |
| NO ceilings | 10 | **8** (6 PRE) | 1 | 1 | 1.25 |

Examples:
- Volume: Diggs drew 1 target against 6.3 per game; Higgins 2 against 6.4; Chase 5 against 12.9; Lamb 4 against 12.6; London 1 against 9.5; Downs 2 against 5.5.
- Catch: K. Walker (RB) caught 1 of 3; the other catch-class miss is the same player on a second rung.
- Efficiency: near misses such as Kittle (38 yards vs a 40 rung), Collins (37 vs 40), Jefferson (54 vs 60) and Flowers (44 vs 50).

The median missed YES floor finished at **half its rung**, and only 9 of 46 got within 80% of it. These were not unlucky drops on the margin. The player was not targeted.

This matches CLA-137 on the 2023–2026 model panel, where 63–78% of missed 0.90+ floors were volume failures. It strengthens that finding: on real tickets, the volume share is 80%.

### 3.1 Could the volume misses be forecast? (No)

As-of L8 player history, YES legs, distinct ticker × side:

| | Hits (121) | Misses (46) |
|---|---:|---:|
| Median cushion (L8 mean stat ÷ rung) | 2.02 | 1.97 |
| Mean L8 hit rate at the rung | 0.816 | 0.810 |
| Median target CV (SD ÷ mean, L8) | 0.41 | 0.37 |
| Median as-of targets per game | 6.1 | 6.4 |

None of these separates hits from misses. Cushion below 1.5 (rule R10) hit 12 of 14 with asks, *above* their 0.829 ask.

### 3.2 Team target collapse is the shared factor, and it is mostly unforecastable

`tvr` = a team's targets in the game ÷ its mean over the previous 8 team-games. On the real YES legs, measured after the fact:

| Team `tvr` | YES legs | Misses | Team-games |
|---|---:|---:|---:|
| < 0.8 | 65 | **31** | 9 |
| 0.8–1.0 | 17 | 4 | 8 |
| 1.0–1.2 | 28 | 7 | 8 |
| ≥ 1.2 | 57 | 4 | 12 |

Five team-games carried most of the damage: KC vs NE (tvr 0.74, 9 of 14 legs missed), WAS at MIN (0.64, 6 of 14), CIN at IND (0.61, 5 of 8), CHI vs GB (0.71, 5 of 7) and DAL at LAR (0.72, 4 of 10). Kalshi game codes are away team first.

Over 3,558 team-games (2020–2026) with closing lines, a collapse (tvr < 0.8) happens in **21.2%** of games:
- By spread: 7+ favourite 20.2%, 3–6.5 favourite 21.0%, pick'em 21.1%, 3–6.5 underdog 18.8%, 7+ underdog **27.1%**.
- By implied team total: < 19.5 **26.1%**, 19.5–23 21.0%, 23–26 18.9%, 26+ 19.4%.
- After the fact: teams that won by 14+ collapsed 33.1% of the time, against 18.8% otherwise. That is game script, which is not known before kickoff.

The pre-game market moves the collapse rate by about 5–6 points at the extremes. That cannot turn an 84c floor into a 96c one.

### 3.3 Teammate co-miss: real tickets vs history

- **Real tickets:** player-level YES outcomes within team-games with 2+ players give phi = **0.275** (62 pairs, 22 team-games; 12 joint misses against 8.1 expected).
- **History (2022–2026, rp.jsonl):** with a floor rung at 50% of the L8 mean yards (miss rate 28.9%, similar to the real 36%), teammate phi = **0.045** (8,450 pairs, 2,394 team-games). By season: −0.008, 0.127, 0.024, 0.053, 0.031. At a 30% rung (miss rate 16%) phi = 0.02.
- CLA-313 and CLA-314 found 0.01–0.03 for 0.90+ teammate floors.

The real-ticket correlation comes from a few concentrated games (KC, WAS, CIN, CHI). It is not a structural factor big enough to justify a hard same-team cap. The ticket counterfactual agrees (§4, R3).

### 3.4 Same-game booster interaction

There were 38 ticket pairs of a YES receiving floor with a same-game total leg, across 5 games. All 9 distinct total legs hit (YES at low lines, NO Over at high lines). The receiving legs went 23 of 38. The tail-total boosters were not part of the receiving failure.

---

## 4. Two-sided counterfactuals

### 4.1 Ticket level (every ticket-leg, ask-ordered within the ticket)

Columns:
- **Saved**: tickets whose every miss is removed by the rule.
- **Rec clean**: tickets whose receiving misses are all removed.
- **Mult lost**: median product of 1/ask over the removed hits.

| Rule | Tickets | Legs removed | Misses removed | Hits removed | Miss share | Saved | Rec clean | Mult lost |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| R1 YES ask < 0.85 | 26 | 70 | 21 | 49 | 30.0% | 0 | 9 | 1.42× |
| R1b YES ask < 0.85 or no ask | 37 | 183 | 52 | 131 | 28.4% | 0 | 18 | 1.20× |
| R2 not pre-game | 31 | 178 | 56 | 122 | 31.5% | 0 | 22 | 1.17× |
| R3 one YES per team-game | 46 | 170 | 38 | 132 | 22.4% | 0 | 6 | 1.14× |
| R5 shallow-role YES (post hoc) | 47 | 115 | 47 | 68 | 40.9% | 0 | 20 | 1.15× |
| R6 `*PROT` YES < 0.96 | 41 | 155 | 46 | 109 | 29.7% | 0 | 21 | 1.22× |
| R7 all YES receiving | 61 | 320 | 81 | 239 | 25.3% | 0 | 34 | 1.20× |
| R8 drop-risk YES (low relative or low over-expected catch rate) | 32 | 82 | 22 | 60 | 26.8% | 0 | 3 | 1.18× |
| R9 deep-role NO | 14 | 28 | 0 | 28 | 0% | 0 | 0 | 1.28× |
| R10 cushion < 1.5 | 28 | 48 | 10 | 38 | 20.8% | 0 | 2 | 1.11× |
| R11 one leg per player | 36 | 93 | 20 | 73 | 21.5% | 0 | 3 | 1.15× |

For comparison, the base miss share is 21.6% on all graded receiving ticket-legs, 25.3% on YES and 13.8% on NO.

- **Saved = 0 for every rule.** Every ticket had other misses.
- 49 of 66 tickets had at least one receiving miss. Tickets averaged 7.2 receiving legs and 1.5 receiving misses.
- The removals that concentrate misses are the price and timing rules (R1, R2, R6; 28–32% against a 25% YES base) and the post-hoc shallow flag (R5, 41%, see §5).
- The drop-risk rule R8 removes legs that miss at the base rate. That is the topic's own rule, and it does nothing.

### 4.2 Leg level with game-clustered errors (distinct legs with an ask)

| Cell | n | Hits | Hit rate | Mean ask | Gap | Clustered SE | Games |
|---|---:|---:|---:|---:|---:|---:|---:|
| YES ask < 0.85 | 40 | 23 | 57.5% | 0.775 | −20.0 | 14.9 | 8 |
| YES ask < 0.90 | 67 | 41 | 61.2% | 0.814 | −20.2 | 14.1 | 8 |
| Not pre-game | 50 | 35 | 70.0% | 0.846 | −14.6 | 4.8 | 5 |
| Shallow-role YES | 34 | 15 | 44.1% | 0.824 | −38.2 | 17.6 | 6 |
| `*PROT` YES < 0.96 | 61 | 37 | 60.7% | 0.853 | −24.7 | 10.4 | 7 |
| All YES | 87 | 59 | 67.8% | 0.842 | −16.3 | 11.8 | 8 |
| Drop-risk YES | 16 | 13 | 81.3% | 0.828 | −1.5 | 13.9 | 6 |
| Cushion < 1.5 | 14 | 12 | 85.7% | 0.829 | +2.9 | 13.7 | 6 |
| NO ask < 0.85 | 35 | 28 | 80.0% | 0.779 | +2.1 | 6.1 | 6 |
| **Keep: pre-game, ask ≥ 0.90** | 45 | 42 | **93.3%** | 0.923 | +1.0 | 2.4 | 5 |
| Keep: pre-game YES, ask ≥ 0.90 | 13 | 11 | 84.6% | 0.930 | −8.4 | 7.5 | 5 |

With 5–8 game clusters, none of these SEs can be trusted. The "not pre-game" cell (z ≈ −3.0 on 5 clusters) is not promotion-grade evidence.

### 4.3 Passed winners: the Dec 26 quoted universe

The Dec 26, 10:25 AM PT capture holds 448 receiving rungs for CIN–IND and WAS–MIN, both before kickoff. Each rung was graded from the ESPN box; *PROT ticket legs were mapped to the standard ticker, since PROT mid equals standard mid (CLA-303).

| Set | n | Hits | Hit rate | Mean mid | Players |
|---|---:|---:|---:|---:|---:|
| YES sides we **took** (mid ≥ 0.75) | 24 | 17 | 70.8% | 0.838 | 10 |
| YES sides we **passed** (mid ≥ 0.75) | 15 | 10 | 66.7% | 0.819 | 9 |
| NO passed, mid 0.75–0.84 | 53 | 42 | 79.2% | 0.800 | 25 |
| NO passed, mid 0.85–0.89 | 39 | 36 | 92.3% | 0.873 | 24 |
| NO passed, mid 0.90–0.94 | 55 | 53 | 96.4% | 0.928 | 24 |
| NO passed, mid ≥ 0.95 | 58 | 58 | 100% | 0.966 | 25 |

- The YES floors we took were no worse than the YES floors we passed. Selection among YES receiving rungs was not the problem.
- The problem was that **no YES receiving rung in these games was priced where floors are calibrated**: 2 of 448 had a YES mid of 0.90 or more.
- The high-probability side of these ladders was the NO ceilings, which standing orders bar.

**Supply at the standing 96c bar** (YES ask ≥ 0.96 among quoted receiving rungs; quotes only, no outcomes):

| Slate | Rungs | YES ask ≥ 0.96 | ... of which ≤ 5c wide | YES ask ≥ 0.90 | YES mid ≥ 0.90 |
|---|---:|---:|---:|---:|---:|
| Dec 26 | 448 | 0 | 0 | 4 | 2 |
| Dec 27 | 1,653 | 4 | 0 | 29 | 9 |
| Dec 28 | 109 | 2 | 0 | 5 | 2 |

---

## 5. The receiver-role and drop flags on real legs vs the historical universe

YES floors, distinct legs carrying a twin row (157):

| Flag (2026 cuts from 2023–25) | Flag on, real | Flag off, real | Flag on, history 2023–26 (0.90+ floors): hit vs rated |
|---|---|---|---|
| Deep role (WR aDOT ≥ 12.03, TE ≥ 7.42) | 39/50 (78.0%) | 75/107 (70.1%) | 93.0% vs 94.1% (1,099) |
| Shallow role (WR aDOT ≤ 9.44, TE ≤ 5.82) | 27/45 (60.0%) | 87/112 (77.7%) | **95.6% vs 95.1% (1,797)** |
| Part-time (snap share < 10th pct.) | 3/4 | 111/153 | none in the 0.90+ YES set |
| Low relative catch rate | 14/20 (70.0%) | 100/137 (73.0%) | 94.4% vs 93.8% (196) |
| High YAC over expected | 47/68 (69.1%) | 67/89 (75.3%) | 94.4% vs 95.0% (2,074) |
| Low catch rate over expected (drop proxy) | 26/43 (60.5%); with ask 12/15 (80%) | 88/114 (77.2%); with ask 39/54 (72.2%) | not in CLA-227 flag set |

- **Shallow role is the one dramatic real-ticket cell, and it does not survive.** On real legs with an ask it hit 15 of 27 (ask 0.816) against 36 of 42 for the rest (ask 0.850). The cell is six games (Downs and Rice vs NE, Diggs at MIN, Allen at LAC, Burden vs GB, St. Brown at MIN).
  - History contradicts it: shallow-role 0.90+ YES floors hit 95.6% over 1,797 legs, at or above rating in 3 of 4 seasons.
  - In 2026 weeks 14–16 they went 27 of 27, against 116 of 126 for the rest.
  - Classification: **shadow tag only**.
- **The drop proxies are null.** With asks, the low catch-over-expected flag reverses (80% flagged vs 72% unflagged). This matches CLA-137, where the box catch twin shares only 6–8% of variance with PFF drop rate, and CLA-129/219.
- **Deep role on NO ceilings** hit 22 of 22 on real legs. That all-hit cell has a degenerate SE. CLA-227's historical lead (deep-role NO 92.6% vs 94.0%) is not visible here, and NO ceilings are barred live anyway.

**Model universe for passed legs (CLA-227 `wf_legs`, 2026 weeks 14–16):** the 153 YES floors rated 0.90+ hit 143 (93.5%, rated 94.8%). The real YES legs hit 114 of 157 (72.6%). Our tickets took receiving YES floors from a region (asks of 76–88c) that the 0.90+ panel does not even contain.

---

## 6. Proposed fixes (pending Blaine; research-only hold applies)

Ranked by expected effect on per-leg hit probability. None reached promotion grade on this sample.

| ID | Rule | Type | Evidence | Effect on real December legs |
|---|---|---|---|---|
| **P0** | A `*PROT` YES receiving floor needs ask ≥ 0.96 (the existing CLA-276/394 bar, applied to `KXNFLRECPROT` / `KXNFLRECYDSPROT`). If no 96c rung exists for a player, **switch players or sports; never move to a tighter rung.** | BLOCK | 37/61 under 96c, −24.7 ± 10.4 pp (7 games); CLA-394 YES-floor regime | Removes 61 distinct legs (24 misses). Most December NFL slates would carry **zero** receiving YES floors. |
| **P1** | Receiving legs only before kickoff (placement time < kickoff − 5 min). LIVE legs and legs with no placement time are blocked. | BLOCK | 35/50 non-PRE with an ask, −14.6 pp; CLA-407 in-play NFL 30% miss | Removes 178 ticket-legs (56 misses, 122 hits) |
| **P2** | One receiving leg per player per ticket; keep the highest ask (safest rung). | BLOCK | CLA-314 same-player 0.66, CLA-407 0.55 | 93 ticket-legs (20 misses) |
| **P3** | Pre-bet audit: every leg must carry a recorded ask and placement time in the receipt. Otherwise `AUDIT_FAIL`, and the ticket is held. | AUDIT | 122 of 472 graded ticket-legs had no ask (34 misses); 100 had no time | Makes the next post-mortem possible |
| T1 | Tag a ticket when it holds 2+ YES receiving floors from one team-game. | TAG | Real phi 0.28 vs historical 0.02–0.05 | Shadow only. A cap removed legs at the base miss rate (R3: 22.4%). |
| T2 | Role and drop tags: deep, shallow, part-time, low relative catch rate, high YAC, low catch over expected. | TAG | Null on 0.90+ history; real cells are 5–6 games | Shadow only (D0) |
| — | Drop or contested-catch veto | **Rejected** | 2 of 46 YES misses; R8 removes base-rate legs | — |
| — | Same-team hard cap | **Rejected for now** | No historical support | — |
| — | NO receiving ceilings | **Not proposed** | 45/47 at 85c+ pre-game, but barred by standing orders | — |

**Effect on ticket hit probability.** A ticket carrying 7 receiving legs (the December mean) at the realised receiving hit rate (78.4%) completes its receiving block with probability 0.784⁷ ≈ 0.18; only 17 of 66 real tickets (26%) got through theirs clean. At the "pre-game, ask ≥ 0.90" rate (93.3%), the same block clears 0.933⁷ ≈ 0.62. P0 and P1 do not make NFL receiving legs safe. They mostly remove them, and the ticket's remaining legs then decide the outcome. That is the intended result: when no 96c+ receiving floor exists, the right receiving leg count is zero, and the multiplier comes from fewer, safer legs elsewhere. CLA-394 shows over-long tickets waste legs on a 19-tick fill grid.

**Dabble 16-leg slips.** No graded Dabble NFL receiving legs exist on disk (no `receptions` or `receiving yards` rows in any builder ledger; CLA-088 grades only NBA and NHL). The guidance is untested:
- Use a receiving leg only when the matching Kalshi mid is at least 0.90.
- Use at most one per team.
- Never stack two rungs on one player.
- Finalise after the inactive lists (about 90 minutes before kickoff), because 80% of misses are volume.
- Dabble's market price is the calibrated number (CLA-088), so rank by it, not by role flags.

**Combo multiplier efficiency.** The YES receiving legs bought under 90c returned 0.61 per leg against 0.81 implied, so each one cost about 25% of its multiplier contribution in expectation. Dropping them shortens tickets, which by CLA-394 also reduces the tick-rounding waste on long combos.

---

## 7. Implementable spec

### 7.1 Feature definitions (all strictly before the leg's week)

| Field | Definition |
|---|---|
| `player_key` | Kalshi ticker segment 3 with digits stripped (team code + first initial + surname). Map nflverse JAX→JAC, LA→LAR; ESPN WSH→WAS. |
| `tpg_asof` | Targets per game over the player's last 8 targeted games: `tw.T / tw.n` (CLA-227), or the rp.jsonl L8 mean for RBs |
| `cr_asof` | As-of catch rate `tw.cr`; RB default 0.78 |
| `l8_cushion` | L8 mean of the leg's stat (receptions or receiving yards) ÷ rung |
| `deep` / `shallow` | `adot ≥ p67` / `adot ≤ p33` of the earlier seasons' WR or TE distribution (2026: WR 12.028 / 9.44, TE 7.415 / 5.82) |
| `part` | Snap share `snsh` below the 10th percentile (2026: WR 0.502, TE 0.474) |
| `lowrel` / `lowcroe` | Relative catch rate ≤ p10 (WR −0.070, TE −0.048) / catch rate over expected ≤ p33 (WR −0.023, TE −0.005) |
| `hiyac` | YAC over expected ≥ p67 (WR 0.21, TE 0.25) |
| `team_yes_stack` | Count of YES receiving floors on the ticket from the same team-game |
| `timing` | PRE if placement time (fill `ts_pt`, else ledger `placed`, else UUIDv7 order-id time) < kickoff; else LIVE; UNK if no time |

Post-mortem cause classes are defined in §3 (thresholds 0.67×, 1.5× and ±1.0 catch).

### 7.2 Pseudocode (pre-bet lint, shadow mode)

```
for ticket in candidate_tickets:
    legs = sorted(receiving_legs(ticket), key=-ask)
    seen_player, team_yes = set(), Counter()
    for leg in legs:
        v = {}
        if leg.side == "yes" and leg.prot:
            v["P0_prot_yes_96"] = BLOCK if leg.ask is None or leg.ask < 0.96 else PASS
        v["P1_pregame_only"]  = PASS if leg.timing == "PRE" else BLOCK
        v["P2_one_per_player"] = BLOCK if leg.player_key in seen_player else PASS
        seen_player.add(leg.player_key)
        v["P3_prebet_ask_recorded"] = PASS if leg.ask is not None else AUDIT_FAIL
        if leg.side == "yes": team_yes[(leg.game, leg.team)] += 1
        v["T1_team_yes_stack"] = TAG if leg.side == "yes" and team_yes[(leg.game, leg.team)] >= 2 else PASS
        v["T2_role_flags"] = TAG if any(receiver_flags(leg)) else PASS
        emit shadow_row(leg, v)        # schema cla416.rec_pm.v1
    # If P0 removes a player's only rung: replace with a different player's >=96c leg
    # (or another sport), never with a tighter rung on the same player.
```

The full port is in `CLA-416_scripts/cla416_receiver_postmortem.py`: `receiver_flags`, `classify_outcome`, `ticket_verdicts`, `rule_cell`. It is unexecuted, so run it first against `rec_legs_l8.jsonl` and check that it reproduces `a2_miss_autopsy.json` (V 37 / C 2 / E 7; V_spike 8 / C_up 1 / E_up 1) and the §4.2 cells.

### 7.3 Shadow output schema `cla416.rec_pm.v1` (one JSON row per receiving leg)

```
{"schema":"cla416.rec_pm.v1", "slate_date":"YYMMDD", "combo":str, "ticker":str, "side":"yes|no",
 "series":str, "prot":bool, "mk":"rec|recy", "rung":int, "player_key":str, "team":str, "game":str,
 "pos":"WR|TE|RB|null", "ask":float|null, "timing":"PRE|LIVE|UNK",
 "flags":[...], "tpg_asof":float|null, "l8_cushion":float|null, "team_yes_stack":int,
 "verdicts":{"P0_prot_yes_96":..., "P1_pregame_only":..., "P2_one_per_player":...,
             "P3_prebet_ask_recorded":..., "T1_team_yes_stack":..., "T2_role_flags":...},
 "outcome":"hit|miss|void|null", "cause":"V_volume|C_catch|E_eff|Z_no_line|V_spike|C_catch_up|E_eff_up|hit|null"}
```

Write rows before placement with `outcome` and `cause` null. Fill them at settlement from the box line. Never overwrite the pre-bet row; append a settlement row keyed on `combo` + `ticker` + `side`.

### 7.4 Promotion criteria

Any of P0–P3 goes live only after Blaine has seen it and said yes. The evidence bar:
1. **Paper test on single contracts.** Log every NFL receiving rung that P0/P1 would block or admit, pre-game, from the prewarm pool and quote captures. Grade at settlement.
2. **Sample.** At least 300 distinct receiving legs across at least 30 games and 3 slate weekends, so clustered SEs rest on at least 30 clusters.
3. **Test.** For each BLOCK rule, the blocked set's mean (hit − mid) must be negative with a game-clustered forward t ≤ −3.0. The admitted set must be calibrated within ±2 pp.
4. **Holdout.** Keep one untouched holdout of one full NFL weekend (or a CFP/bowl block for NCAAF if receiving legs appear there). It must not reverse the sign.
5. **Ledger.** Count every version tested here (§8) and every future variant in the multiple-testing ledger.

Tags T1 and T2 promote only if a forward walk-forward Brier gain at t ≥ 3.0 appears inside the ≥ 0.90 region. CLA-137 and CLA-227 make that unlikely.

---

## 8. Multiple-testing ledger (looks taken in this brief)

| Block | Looks |
|---|---:|
| Leg class, timing, position and ask-band tables (descriptive) | 4 |
| Flag × side cells on real legs (6 flags × 2 sides) | 12 |
| Flags on the historical YES panel | 5 |
| L8 cushion, rung hit rate and target CV (hits vs misses) | 3 |
| Team collapse vs spread and vs implied total | 2 |
| Ticket counterfactual rules R1–R11 | 11 |
| Distinct-leg rule cells (§4.2) | 13 |
| Week split | 1 |
| Dec 26 taken vs passed | 1 |
| Teammate phi (real, historical at 2 rungs) | 3 |
| Same-game total pairing | 1 |
| **Total** | **56** |

At 56 looks, a Bonferroni two-sided 5% family-wise error rate needs a nominal |z| ≈ 3.3, and the cluster counts here (3–8 games) do not support z at all. **Zero promotions.** Everything in §6 rests on prior briefs (CLA-276/394 for P0, CLA-407 for P1, CLA-314/407 for P2) plus descriptive confirmation here.

---

## 9. Cross-references and what this changes

- **CLA-137 / CLA-227 (NFL-11 twins and prototype):** confirmed. The twins are null on 90%+ legs, and floor misses are volume. New here: on real tickets the volume share is 80% and catch shortfalls are 4%. The shallow-role real-ticket cell is noise against 1,797 historical legs.
- **CLA-407 (NFL direction post-mortem, same tickets):** same conclusion. No topic rule saves a ticket. In-play legs and same-player stacking are the real failure modes, and receiving legs show both.
- **CLA-394 (YES-floor regime):** receiving YES floors under 90c ran −20 pp in Dec 14–26, the same regime. The 96c bar leaves almost no NFL receiving YES supply (6 of 2,210 rungs, none tight).
- **CLA-408 (catchable-target post-mortem, finished during this run; 130 parlays, Oct 25–Dec 26):** independent and consistent. It finds no rescue rule, volume collapse as the main miss mode and null catch proxies, and it proposes a `*PROT` YES receiving floor of ≥ 0.90.
  - **Catch shortfall share.** CLA-408 puts catch shortfalls at 18% of missed YES player-games; this brief puts them at 4% of missed YES legs. The difference is definitional. Here a miss counts as volume first (targets ≤ 0.67 × as-of), and catch requires at least one full catch below targets × as-of catch rate. CLA-408 classifies player-games, not legs. Under either definition, catch shortfalls are a minority, and no pre-game catch signal sees them.
  - **Price floor.** The ≥ 0.90 floor fits this brief's data too: pre-game receiving legs at ≥ 0.90 hit 42 of 45. The P0 bar here (96c) is the existing standing-research bar. Which one applies is Blaine's call.
  - **Team-code split trap.** CLA-408 found that splitting ticker segments by team code misreads `SFKALLEN`-type segments. It does not affect this brief: legs join on the whole segment (team code + initial + surname), and the `team` field comes from CLA-407's game-code prefix check.
- **CLA-313/314:** historical teammate correlation of 0.01–0.05 is reproduced (0.045 at a 71% rung). The real 0.28 comes from concentrated games.
- **Standing-order compliance (lint, not blame):** 74 distinct non-`*PROT` YES receiving contracts (105 graded ticket-legs, Dec 14–26) sat on these December tickets, some placed under older bot rules that blocked `*PROT` YES. The Dec 27 standing order makes `*PROT` mandatory on every YES player prop, so the P0 lint should also flag any non-PROT YES receiving leg as `BLOCK`.

## 10. Limits

- 66 tickets and 286 distinct legs, but only 8 games carry asks. Every rate here is descriptive.
- UNK-timing legs (84 distinct) are mostly from untracked tickets with no ask.
- `rp.jsonl` omits zero-target games, so L8 means and historical miss rates are slightly optimistic for part-timers.
- The historical teammate test uses synthetic rungs (30% and 50% of L8 mean yards), not quoted rungs.
- No graded Dabble NFL receiving legs exist.
- The Python port is unexecuted.
