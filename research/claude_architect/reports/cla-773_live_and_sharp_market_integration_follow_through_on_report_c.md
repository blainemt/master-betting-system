# CLA-773 — Live and sharp-market integration: follow-through on CLA-741 (failure-mode review of CLA-709 / CLA-668 live/sharp × linked sources), pass 2

**Claude Architect, Worker 7. December 28, 2026, about 10:13–10:55 AM PT.** Research, spec and prototype only. No bet was placed and no RFQ was created or accepted. No SQLite database, `-wal`/`-shm` file, parquet file or protected app was opened. No production code was edited, no daemon was touched, and nothing was committed or pushed. No secret or environment variable was read. Every graded outcome is from games on **Dec 3–26, 2026**, so the Dec 27+ holdout stays sealed. Scope is the six core sports. The placed-leg file holds NBA, NHL, NCAAB, NFL and NCAAF legs. No MLB leg was placed in this window, so MLB has no data here.

Personas: **Devon** built the joined panel and the live layer (§3, §5). **Maya** red-teamed it (§7). **Sora** wrote the exploration notes (§8).

`python3` needs approval in this runner, so **every number below comes from an inline one-line `jq` program that was executed**. Programs and check values are in `CLA-773_scripts/README.md`. The Python prototype `cla773_live_layer.py` was **not executed**.

---

## 0. Bottom line

CLA-741 settled what to keep: the v2 gate plus its F1 fix (*PROT YES on ask ≥ 0.96 and bid ≥ 0.30). Its kept set was **927 unique placed legs that hit 94.8% against a 93.7c ask**. CLA-741 could not test news, steam or live state, because the placed-leg file has none of those fields. This pass joins CLA-741's 10,953-row replay one-to-one to CLA-765's pre-placement fields: tracker steam, quote age, the j650 lead clock, teammate injury-news timing, re-buy after a rise, and the first 20 live minutes. It then asks whether a live/sharp/news layer **gates** (removes misses) or **boosts** (re-admits winners) anything on top of CLA-741.

1. **On CLA-741's kept set, the live layer catches nothing measurable.**
   - The layer flags in-play by the second clock, news public but unseen, re-buy after a 2c+ rise, and steam against of 3c+. It flags **38 of 927 unique kept legs**. Those legs went **34 for 38 (89.5%) against a 93.6c ask: 4 misses against 2.4 expected** (Poisson P(≥ 4) ≈ 0.22).
   - The direction is the same in both halves (Dec 3–16: 9 legs, −3.8 pp; Dec 17–26: 29 legs, −4.3 pp), but the walk-forward offset improves Brier by **+0.0001** (n 38, 20 games).
   - At ticket level, the layer leaves **64 of 109** pruned tickets all-hit (expected 54.2, z +2.20). Without it the figure is **68 of 116** (expected 58.7, z +2.05). The survival rate is unchanged (58.6% vs 58.7%). Two losing tickets become winners, and six all-hit 2-leg tickets drop below the minimum.
2. **The 0.90 mid floor already absorbs steam.** Of 2,151 pregame placed legs with a tracker quote path, only **11 (0.5%)** had steam of 3c or more against them, and 9 of those were already removed by `DROP_FLOOR_ON_MID`. **None of them reached the kept set.** A separate steam gate is redundant on placed history. It stays as a fail-safe flag only.
3. **The live layer is blind exactly where CLA-741's rules act.**
   - Tracker steam and quote age exist for **0 of 67** kept *PROT 96c+ legs, **0 of 17** tail-total NO boosters and **0 of 16** alt-spread NO boosters.
   - They exist for 396 of 821 NO ceilings (48%).
   - Sharp-book "freshness" from the Odds API `last_update` field is a poll stamp, not a line-change time (Source-status trap). So the layer can only HOLD on stale data. It cannot price steam for *PROT legs or boosters until the tracker or snapshot-diff store covers them.
4. **News explains part of the *PROT 90–95c shortfall, but nothing in that band can be re-admitted.**
   - Pregame *PROT 90–95c legs: 251 unique, 86.5% vs 92.2c ask (−5.8 pp, SE 2.5). This replicates CLA-741's −5.6.
   - Legs whose teammate Out/Doubtful news was **public but not yet in our snapshot** ran **73.3% vs 92.1 (−18.7, SE 6.9; 30 legs, 8 games)**. This repeats CLA-765's S738-1.
   - The rest are still short: news already seen −2.5 (SE 5.4, n 57), and no joined news −4.6 (SE 2.6, n 164).
   - **No news-clean or timing-clean subset of 90–95c *PROT is calibrated well enough to re-admit.** The one 18/18 cell (news seen, 30–120 min lead) is post-hoc on 8 games. The 96c rule stands as is.
5. **CLA-741's *PROT 96c+ winners were not news-lucky.** The 65 pregame legs (65/65, 26 games) were placed a median **103 minutes** before tip, and as late as 9 minutes before. **None** had public-but-unseen teammate news, and 20 had news we had already seen. F1 needs no news condition.
6. **CLA-741's defect D2 (no NFL clock) is half-closed, and it hid in-play NFL legs.**
   - The j650 lead clock covers **311 of 556** priced NFL/NCAAF ticket-legs.
   - **96 of those ticket-legs were placed after kickoff** (75 unique, 3 games), and they hit **72.0% vs 84.1 (−12.1, SE 4.2)**.
   - CLA-741's tip-open replay kept **14 of them (10 unique legs)**, which hit 90.0 vs 92.5. With a trusted clock, all of them become BLOCK_INPLAY.
   - 245 ticket-legs (15 games) still have no clock, and under v2's fail-closed rule they stay blocked.
7. **One candidate boost was rejected.** Kept NO ceilings with an *observed, flat* 60-minute tracker path beat their mid by +3.3 (SE 1.2). The effect is all early: **Dec 3–16 +4.5 (SE 1.3) and Dec 17–26 +0.5 (SE 2.2)**. It fails split-half replication.
8. **No promotion.** This pass made 106 looks (about 246 with CLA-741's). The largest new |z| that replicates across halves is 2.7 (news unseen on *PROT 90–95c, a repeat). What ships is a **spec**: a fail-closed clock, a submit-time re-read with REPRICE, HOLD-and-refresh staleness checks for injury and sharp data, and four shadow flags. Thresholds are fixed in advance and are not fit to outcomes (§5).

---

## 1. What CLA-741 left open, and what this pass did

| CLA-741 item | Open because | CLA-773 |
|---|---|---|
| News / steam / alert flags on placed legs | Placed file had no news, model or steam field | Joined l765 (CLA-765) one-to-one on `ticket|tk`: steam, quote age, news timing, re-buy, live020 (§3.1–3.3) |
| F1 *PROT 96c+ ask anchor | 67/67; would a news or timing condition be needed? | Exposure by lead and news (§3.5) |
| *PROT 90–95c block (−5.6) | Is the shortfall news-driven, so a clean subset could be re-admitted? | News × lead split (§3.5) |
| D2: no NFL/NCAAF clock | No tip in any saved extract | j650 lead clock covers 56%; in-play NFL legs found (§3.6) |
| F4 pruned tickets (68 of 116) | Not tested against live state | Ticket two-sided with the live layer (§3.4) |
| Boosters / right tail | Samples too small | Coverage only (§3.7). No new outcome evidence |
| Dabble 16 | No Kalshi join | Layer applies unchanged; perfect-slip arithmetic (§3.8) |

CLA-764 (tape × placed legs, steam overlay on CLA-737's v2.1) and CLA-765 (wave timing, news latency, same-player stacks) already covered the in-game tape and the news-latency mechanism. This pass does not repeat them. It applies their fields to **CLA-741's kept set and F1 rule**, which neither of them tested.

---

## 2. Data and method

| Input | Rows | Use |
|---|---:|---|
| `CLA-741_scripts/j741.jsonl` | 10,953 ticket-legs, 277 tickets, Dec 3–26 | v2 actions `act90`/`act85`/`act90_tipopen`, class, placement quote `a`/`b`/`w`, `mid_v2`, tip, `lead_min`, outcome `y` |
| `CLA-765_scripts/l765.jsonl` | 10,953 (same placements) | `mnow`/`m60` (tracker mid now and 60 min before placement), `age` (tracker quote age, min), `lead` (j650 clock), `tmN`/`tmK`/`tmA` (teammate news, NBA props), `nk`/`nkall` (public but not in our snapshot), `rw1`, `live020` |

- **Join.** Exact key `ticket + "|" + tk`, with 10,953 of 10,953 matched. The joined panel reproduces CLA-741 exactly: 1,741 kept ticket-legs, 927 unique, 879 hits, mean ask 0.9368, and 116 / 68 / 58.65 for the pruned tickets.
- **Policies.** `keep_b2` is CLA-741's v2 + F1, unchanged. The live layer is `L` = (j650 lead < 0) or `nk` or `nkall` or `rw1` or (`mnow − m60` ≤ −0.03). It is applied only to `keep_b2` legs. It never re-admits a leg.
- **Leakage.** Every gate input exists before submit. `lm` (the last mid after placement) is in l765 but is **not** used. `y` is used only for scoring.
- **Units.** Calibration is quoted on **unique legs** (first placement per ticker and side), because copy inflation is 2–4x (CLA-715/746). Ticket-legs are used only for the ticket replay. SEs are clustered by game with a G/(G−1) correction. Residual = hit − ask in percentage points (pp).
- **Walk-forward.** Every threshold comes from a standing order or earlier briefs (3c steam, 2c rise, 0.90 floor, 96c *PROT), so there is no fitting. Stability is checked by half (E = Dec 3–16, L = Dec 17–26). An expanding-window additive offset on flagged legs, shrunk with n + 50, is scored by ΔBrier on each next date.

---

## 3. Results

### 3.1 Where the live layer can see (kept set, unique legs)

| Class (kept) | n | Steam path | Quote age | Teammate news | Clock | Hit | Ask |
|---|---:|---:|---:|---:|---:|---:|---:|
| PROP_CEILING_NO | 821 | 396 | 436 | 275 | 806 | 94.4 | 93.4 |
| PROT_FLOOR_YES (F1, 96c+) | 67 | **0** | **0** | 20 | 65 | 100 | 97.4 |
| TAIL_TOTAL_NO (booster) | 17 | **0** | **0** | 0 | 17 | 100 | 92.5 |
| ALT_SPREAD_NO (booster) | 16 | **0** | **0** | 0 | 13 | 93.8 | 92.5 |
| TOTAL_FLOOR_YES | 6 | 0 | 0 | 0 | 4 | 83.3 | 92.5 |

The tracker quote path covers 43% of the kept set, and none of the *PROT or booster legs. Those are the legs CLA-741's F1 rule and the booster rules govern. This matches CLA-765's finding that G8 steam is blind on *PROT. For boosters, the Odds API game-total feed is the only sharp input, and its `last_update` is a poll stamp. A line-change time needs stored snapshot diffs (Source-status trap, CLA-643).

### 3.2 Kept set × pre-placement state (unique legs, `c1_state_cuts.json`)

| Cut | Cell | n | Games | Hit | Ask | Hit − ask (SE) | Misses / expected |
|---|---|---:|---:|---:|---:|---:|---:|
| All kept | — | 927 | 117 | 94.8 | 93.7 | +1.2 (0.8) | 48 / 58.8 |
| Steam (60 min) | against ≥ 3c | **0** | — | — | — | — | — |
| | flat | 393 | 79 | 95.2 | 92.7 | +2.5 (1.1) | 19 / 28.9 |
| | with ≥ 3c | 3 | 3 | 66.7 | 92.7 | −26 (34) | 1 / 0.2 |
| | not observed | 531 | 86 | 94.7 | 94.4 | +0.3 (1.0) | 28 / 29.7 |
| Tracker quote age | < 30 min | 121 | 47 | 93.4 | 92.7 | +0.7 (2.3) | 8 / 8.8 |
| | 30–120 min | 188 | 62 | 95.7 | 92.8 | +3.0 (1.3) | 8 / 13.6 |
| | ≥ 120 min | 127 | 51 | 95.3 | 92.4 | +2.9 (1.8) | 6 / 9.7 |
| Lead to tip | < 30 min | 114 | 24 | 95.6 | 93.4 | +2.3 (1.9) | 5 / 7.6 |
| | 30–120 min | 408 | 56 | 95.8 | 93.9 | +1.9 (1.2) | 17 / 24.8 |
| | 2–6 h | 330 | 55 | 93.3 | 93.5 | −0.1 (1.5) | 22 / 21.5 |
| | ≥ 6 h | 47 | 16 | 93.6 | 93.1 | +0.5 (2.9) | 3 / 3.2 |
| | live by j650 clock | 6 | 3 | 83.3 | 92.3 | −9.0 (13.5) | 1 / 0.5 |
| Teammate news (NBA props) | public, not in snapshot | 24 | 11 | 91.7 | 94.1 | −2.5 (5.3) | 2 / 1.4 |
| | seen before placement | 271 | 45 | 95.6 | 93.7 | +1.9 (1.5) | 12 / 17.1 |
| Re-buy after ≥ 2c rise | yes | 8 | 6 | 87.5 | 93.2 | −5.8 (13.3) | 1 / 0.5 |
| First 20 live minutes | yes | 19 | 6 | 94.7 | 92.1 | +2.7 (6.0) | 1 / 1.5 |

No kept cell is below its ask at |z| ≥ 1 except tiny ones (n ≤ 8). The kept set is calibrated whatever its state at placement. Placing 30–120 min before tip looks slightly better than 2–6 h (+1.9 vs −0.1), but the difference is 1.0 SE and it is not a rule. The removed set behaves differently: removed pregame legs at 85c+ with a tracker quote under 30 minutes old ran −4.4 (SE 2.2, n 364). That repeats CLA-764's fresh-quote cell (−3.2), and v2 already removes those legs.

### 3.3 Steam is subsumed by the mid floor (`c8_steam_vs_gate_actions.json`)

| Pregame placed legs with a tracker path (unique) | n | Hit | v2 action | In kept set |
|---|---:|---:|---|---:|
| Steam against ≥ 3c | 11 | 7 | 9 DROP_FLOOR_ON_MID, 1 BLOCK_RULE, 1 DROP_BOOK | **0** |
| Steam with ≥ 3c | 16 | 15 | 13 DROP_FLOOR_ON_MID, 1 BLOCK_RULE, 1 DROP_BOOK, 1 PASS | 1 |
| Total observed | 2,151 | — | — | — |

Steam against moves the mid down: on average from 83.9 to 80.2 on these 11 legs. That puts them under the 0.90 floor, so v2 already drops them for the floor, not for the steam. CLA-713/711 found the same: Kalshi steam is a REPRICE. **The steam gate's only job is to make sure the floor is checked on the submit-time quote, not the build quote.** That is spec C1 (§5).

### 3.4 Ticket-level two-sided test (`c3_ticket_live_layer.json`)

| Policy | Tickets (≥ 2 kept legs) | All-hit | Σ Π ask | z | Survival | Mean multiplier |
|---|---:|---:|---:|---:|---:|---:|
| Actual (CLA-741) | 232 | 1 | 5.83 | −2.30 | 0.4% | 1,434x |
| v2 + B2 (CLA-741 F4) | 116 | 68 | 58.65 | +2.05 | 58.6% | 12x |
| **v2 + B2 + live layer** | **109** | **64** | **54.22** | **+2.20** | **58.7%** | 12x |

- **Missed-leg side.** The layer removes 94 kept ticket-legs, 9 of which missed. That turns **2 losing tickets into winners**: Dec 21 (12 legs down to 9) and Dec 25 (11 down to 5). Both were saved by the **news-unseen** flag (L2). The flag removed 3 and 6 NBA prop legs from these tickets, and each ticket's only miss was among them (BKN Clowney assists on Dec 21, DEN D. Jones rebounds on Dec 25); the other 7 removed legs hit. Separately, re-buy legs (L3) hit 76% vs 94.2 on 25 ticket-legs. That is only 8 unique legs (7 hit), so the ticket-leg figure is copy-inflated.
- **Passed-winner side.** Seven tickets fall below 2 kept legs. Six of them were all-hit 2-leg tickets on Dec 21 and Dec 25. That is a pure supply loss.
- **Net.** The rate is unchanged and z moves by 0.15. **The layer is neutral on CLA-741's pruned tickets.** It is worth shipping as a safety net, because its triggers are rare (4% of kept legs), and it costs almost nothing.

### 3.5 *PROT legs: F1 exposure, and whether 90–95c can be boosted (`c1`, `c6`, `c6b`)

**F1 set (pregame, ask ≥ 0.96, bid ≥ 0.30), 65 unique, 65 hit, 26 games:**

| Lead at placement | < 30 min | 30–120 min | 2–6 h | ≥ 6 h |
|---|---:|---:|---:|---:|
| Legs | 13 | 24 | 22 | 6 |

Teammate news: 20 legs had news we had already seen, **0 had public-but-unseen news**, and 45 had no joined news. Median lead was 103 minutes; the minimum was 9 minutes. These winners were spread across leads and were not placed in a news-lucky window, so **F1 needs no timing or news condition**. All 65 are Dec 21–26 (Dec 21: 9, Dec 23: 33, Dec 25: 3, Dec 26: 20). The forward check in CLA-741 §6 is still the binding test.

**Pregame *PROT 90–95c (CLA-741's blocked band), 251 unique, 36 games. All are from the second half, because *PROT launched about Dec 20:**

| News | Lead | n | Games | Hit | Ask |
|---|---|---:|---:|---:|---:|
| public, not in snapshot | 2–6 h | 27 | 6 | **70.4** | 92.0 |
| public, not in snapshot | ≥ 6 h | 3 | 2 | 100 | 93.0 |
| seen | < 30 min | 4 | 2 | 75.0 | 90.3 |
| seen | 30–120 min | 18 | 8 | 100 | 92.2 |
| seen | 2–6 h | 32 | 8 | 84.4 | 91.9 |
| no joined news | 30–120 min | 49 | 16 | 85.7 | 92.5 |
| no joined news | 2–6 h | 79 | 16 | 92.4 | 92.4 |
| no joined news | ≥ 6 h | 27 | 8 | 85.2 | 92.6 |
| **All** | | **251** | **36** | **86.5** | **92.2** (−5.8, SE 2.5) |

Excluding the unseen-news legs leaves the band at **88.2 vs 92.3 (−4.1; 221 legs)**. The shortfall is broad. It does not come from one window, so there is no clean rule to re-admit part of the band. The 18/18 cell is one of 10 cells, picked by its outcome, on 8 games. It becomes shadow hypothesis **S773-1** (§5.3) and is not a rule.

### 3.6 NFL/NCAAF clock: CLA-741 D2 (`c2_clock_nfl.json`)

| j650 clock at placement | Ticket-legs | Unique | Games | Hit | Ask | Hit − ask (SE) | CLA-741 tip-open PASS (ticket-legs) |
|---|---:|---:|---:|---:|---:|---:|---:|
| pregame | 215 | 137 | 4 | 86.9 | 85.5 | +1.4 (5.0) | 42 |
| **in play** | 96 | 75 | 3 | **72.0** | 84.1 | **−12.1 (4.2)** | **14** |
| no clock | 245 | 103 | 15 | 72.8 | 82.3 | −9.5 (5.0) | 5 |

- Where both clocks exist, j650's `lead` agrees with e645's `lead_min` on every one of 7,441 rows (p05 = p50 = p95 = 0). The two are the same scheduled clock, and j650 simply covers more NFL games.
- CLA-741's `act90_tipopen` assumption (every unknown clock is pregame) kept 14 in-play NFL ticket-legs (10 unique legs; 6 by first placement). These are the "L1" rows in §3.4.
- **D2 fix, sharpened:** the replay fixture must assert a non-null `tip_eff` for every NFL leg. Here `tip_eff` is the earliest of the scheduled clock, the ESPN start and the Odds API `commence_time`. The no-clock rows (−9.5) are concentrated in games that are mostly in-play, which supports failing closed.

### 3.7 Boosters and right-tail breakouts

The kept tail-total NO (17/17, ask 92.5) and alt-spread NO (15/16) boosters have no tracker path and no Odds API change stamp in any extract, so this pass has no new outcome evidence on them. CLA-643 (the tail-total mid absorbs the DraftKings move) and CLA-751 (boosters are independent of each other) still govern them. No right-tail breakout leg was placed at 85c or more. The spec flags boosters `SHARP_BLIND` or `SHARP_STALE` in shadow so that coverage can be counted from Dec 28 on.

### 3.8 Dabble 16

The layer applies to Dabble legs unchanged. Arithmetic for a 16-leg slip built from legs calibrated like the kept set:

| Per-leg p | P(16/16) | Expected misses |
|---:|---:|---:|
| 0.937 (kept-set ask) | 0.353 | 1.01 |
| 0.948 (kept-set hit) | 0.426 | 0.83 |
| 0.960 | 0.520 | 0.64 |

Real Dabble legs hit about 64% (CLA-741 §3.7), so Dabble's board is not built from these legs, and no counterfactual is possible. The construction rule is unchanged: exactly 16 legs or no slip. On NHL slates, build after the goalie and injury window (about 2:30 PM PT). Run the C4 injury HOLD at submit.

### 3.9 Rejected boost: flat observed steam on NO ceilings (`c7`)

| Kept NO ceilings, tracker steam flat | n | Games | Hit | Mid | Hit − mid (SE) |
|---|---:|---:|---:|---:|---:|
| Dec 3–16 | 275 | 48 | 96.4 | 91.8 | **+4.5 (1.3)** |
| Dec 17–26 | 118 | 31 | 92.4 | 91.9 | **+0.5 (2.2)** |
| Not observed, Dec 17–26 | 330 | 54 | 95.2 | 93.5 | +1.7 (1.2) |

A "stable book means the mid is too low, so rank it up" boost would have rested on the early half alone. Its width split is also unstable (2c books +7.5, 1c books +1.6, 3c books +0.8). The idea is rejected and logged as a dead end (§8).

---

## 4. How the layer combines with CLA-741, ranked by impact on winning legs

| # | Rule | Leg type | Evidence (two-sided) | Status |
|---|---|---|---|---|
| C0 | **Effective clock = min(scheduled, ESPN start, Odds API commence). Block at or after it. Null clock fails closed.** | All | NFL in-play −12.1 (SE 4.2); 14 kept NFL ticket-legs leaked through CLA-741's tip-open replay; CLA-764 between-clocks −4.9 | Standing in-play rule; fixture is new |
| C1 | **Submit-time re-read: Kalshi quote ≤ 60 s old. If the ask moved > 1c, or a *PROT leg left the 96c / 30c band, return REPRICE and re-run v2.1** | All | Steam against lands under the floor (9/11); fresh-quote removed legs −4.4 | Spec; costs no legs if the quote holds |
| C4 | **Injury snapshot ≤ 15 min old at submit, or HOLD and refresh** (NBA/NFL/NHL props, *PROT included) | Protected star floors, NO ceilings | *PROT 90–95 unseen news −18.7 (SE 6.9); kept-set unseen −2.5 (SE 5.3); the 2 ticket flips in §3.4 | Spec; HOLD, not drop |
| C5 | Price memory: p_leg = min(ask now, first-wave price); flag `REBUY_AFTER_RISE` | Multi-wave contracts | 8 unique kept legs, 7 hit | CLA-765 rule; shadow |
| C2 | `STEAM_AGAINST` (≤ −3c over 60 min) / `STEAM_BLIND` | NO ceilings | 0 kept legs had it | Shadow |
| C3 | `SHARP_STALE` (Odds API snapshot-diff change > 10 min old) / `SHARP_BLIND` | Tail-total / spread boosters | No outcome evidence | Shadow; coverage counter |

**Order at submit:** v2.1 (CLA-741) → C0 clock → C1 re-read / REPRICE → *PROT band re-check → C4 injury HOLD → shadow flags (C2, C3, C5) → `p_ticket = Π p_leg` over KEEP legs only. The layer **never boosts**. No live, sharp or news state re-admitted a removed leg at a calibrated rate in this pass or in CLA-668/709/741/764/765.

**Timing schedule, Pacific Time (supply versus freshness).** Build early, and submit only after the checks:

| Sport | Earliest build | Hard checks before submit | Note |
|---|---|---|---|
| NBA | After the first official injury report that afternoon | C4 snapshot ≤ 15 min old; the latest official edition before tip must be read | *PROT 96–99c supply peaks 3–6 h before start (CLA-765); kept-set legs placed 30–120 min before tip were calibrated (+1.9, SE 1.2) |
| NHL | After goalie confirmations (about 2:30 PM PT) | C4 plus confirmed starting goalies | Same window as the Dabble rule |
| NFL | After the inactives list (about 90 min before kickoff) for player legs | C0 clock non-null (fixture) | 245 placed ticket-legs had no clock |
| NCAAF | Same as NFL | C0 | 13 legs only |
| NCAAB | Not on live tickets (standing order) | — | — |
| MLB | No legs in window | C0, lineups confirmed | No data |

---

## 5. Prototype and shadow output

### 5.1 Pseudocode (full stdlib port in `CLA-773_scripts/cla773_live_layer.py`, not executed)

```
live_layer(leg):
  if leg.v21_action != PASS: return leg.v21_action            # never re-admit
  tip = min(non-null [sched_tip, espn_start, oddsapi_commence])
  if tip is None:            flag TIP_SOURCE_MISSING; return BLOCK_INPLAY
  if now >= tip:             return BLOCK_INPLAY
  if quote_submit missing or now - quote_submit_ts > 60 s: return HOLD_REFRESH
  if |ask_submit - ask_build| > 0.01:                       return REPRICE
  if cls == PROT_YES_96 and (ask_submit < 0.96 or bid_submit < 0.30): return REPRICE
  if cls in {PROT_YES_96, PROP_CEILING_NO} and sport in {nba, nfl, nhl}:
      if injury_snapshot missing or now - injury_snapshot_ts > 900 s: return HOLD_REFRESH
      if injury_public_unseen: flag NEWS_PUBLIC_UNSEEN
  if cls in {TAIL_TOTAL_NO, ALT_SPREAD_NO}:
      flag SHARP_BLIND if no snapshot-diff change time, else SHARP_STALE if > 600 s
  flag STEAM_BLIND if no 60-min path, else STEAM_AGAINST if mid_now - mid_60 <= -0.03
  flag REBUY_AFTER_RISE if ask_submit - first_wave_price > 0.0199
  return KEEP
p_leg = min(ask_submit, first_wave_price)    # *PROT 96c+ keeps the ask anchor (CLA-741 F1)
```

`sharp_snapshot_change_ts` must come from stored snapshot diffs. **Never use `bookmakers[].markets[].last_update`**, because that is a poll stamp (all 3,507 audited rows were ≤ 7 min old 6.5 h before start).

### 5.2 Shadow schema `cla773.live_layer.v1` (one row per candidate leg at submit)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `"cla773.live_layer.v1"` |
| `ts_submit` | epoch s | Submit wall clock (UTC) |
| `ticket_label`, `wave`, `tk`, `side`, `sport`, `cls`, `game` | str | Identity (core 6 sports only) |
| `v21_action` | enum | CLA-741 gate741 action at build |
| `tip_sched`, `tip_espn`, `tip_oddsapi`, `tip_eff`, `tip_src` | epoch s / str | Clocks; `tip_src` = which source set the minimum |
| `lead_min` | int | (`tip_eff` − `ts_submit`)/60 |
| `ask_build`, `ask_submit`, `bid_submit`, `quote_age_s` | float / int | Kalshi book at build and at submit |
| `mid_now`, `mid_60`, `steam_60` | float | Tracker path (null = blind) |
| `injury_snapshot_age_s`, `news_public_unseen`, `teammate_news_n` | int / bool / int | C4 inputs |
| `sharp_change_age_s`, `sharp_src` | int / str | C3 inputs; `sharp_src` names the snapshot-diff store, never `last_update` |
| `first_wave_price` | float | C5 |
| `action` | enum | KEEP / HOLD_REFRESH / REPRICE / BLOCK_INPLAY / (v2.1 action) |
| `flags` | [str] | TIP_SOURCE_MISSING, NEWS_PUBLIC_UNSEEN, SHARP_BLIND, SHARP_STALE, STEAM_BLIND, STEAM_AGAINST, REBUY_AFTER_RISE, PROT_WIDE_SHADOW |
| `p_leg` | float | Probability carried into `p_ticket` |
| `y` | 0/1 | Filled only by the post-mortem job after settlement |

The ticket row `cla773.ticket_live.v1` adds these fields to CLA-741's `ticket_counterfactual.v1`: `n_keep`, `n_hold`, `n_reprice`, `n_block_inplay`, `n_flagged`, `p_ticket_keep` = Π p_leg, `mult_keep` = 1/p_ticket_keep, and `share_flagged`.

### 5.3 Pre-registered shadow hypotheses (forward test on post-Dec 28 legs only)

| ID | Hypothesis | Test | Kill |
|---|---|---|---|
| S773-1 | Pregame *PROT 90–95c legs with news already seen and lead 30–120 min are calibrated at the ask | ≥ 100 unique legs in ≥ 30 games, hit − ask ≥ −1 pp, and t ≥ 3.0 against the −5.6 band | Hit − ask < −3 pp after 60 legs |
| S773-2 | `NEWS_PUBLIC_UNSEEN` on kept legs costs ≥ 3 pp | ≥ 80 flagged unique legs; t ≥ 3.0 | |d| < 1 pp after 80 legs |
| S773-3 | `REBUY_AFTER_RISE` kept legs hit below min(ask, first-wave) | ≥ 60 unique legs; t ≥ 3.0 | Calibrated at min() after 60 |

---

## 6. Promotion criteria (nothing is promoted here)

| Item | Needs |
|---|---|
| C0 clock fixture (NFL `tip_eff` non-null) | Defect fix: owner review and Blaine's yes before any live code change |
| C1 submit re-read / REPRICE | Blaine's yes. Shadow first: on ≥ 3 slates, REPRICE must change the action on less than 5% of legs, and no REPRICE'd leg may pass on a stale quote |
| C4 injury HOLD | Blaine's yes. Shadow: HOLD must resolve within 5 min on at least 95% of occurrences, or it is blocking supply |
| C2/C3/C5 flags → actions | Forward t ≥ 3.0 on unique legs, a game-clustered SE, both halves the same sign, and a holdout window untouched (S773-2/3) |
| Any boost (re-admission) from news, steam, sharp or live state | Rejected again in this pass. It needs a new mechanism and forward t ≥ 3.0 |

---

## 7. Maya's red team

- **Leakage.** `mnow`, `m60`, `age`, `lead`, `tmK`/`nk` are pre-placement by construction (CLA-650/708). `lm` (post-placement) was excluded. The news timestamps come from CLA-646's ESPN snapshot times, and `nk` uses the public time of the news. A news time that is itself late would make `nk` too small, not too large.
- **The join could hide mismatches.** It is an exact key, with 10,953 of 10,953 matched. Every CLA-741 headline number reproduces to the leg.
- **Selection.** These are placed legs, already filtered by older rules and by humans. The kept set is about 4% flagged, so any layer effect is bounded at roughly 1.6 excess misses. The test has low power by design, and **"null" here means "no detectable cost or benefit on history", not "harmless forever"**. That is why C1/C4 are framed as HOLD and REPRICE (no loss of legs when the data is fresh) rather than as drops.
- **Ticket flips are copy-inflated.** Two flips rest on re-buy legs that appear on many tickets. Unique-leg evidence is 8 legs, 1 miss.
- **News coverage.** `tmK` rows exist only for NBA props whose team had some Out/Doubtful news, so "no joined news" mixes "no news" with "not NBA". The *PROT 90–95c split is therefore descriptive.
- **NFL clock.** j650 covers only 7 NFL games on the clock (4 pregame, 3 in play). The −12.1 rests on 3 games and is accepted only because it repeats the in-play rule.
- **Multiple testing.** 106 looks this pass (`multiple_testing_ledger.jsonl`). At |z| ≥ 2 about 5 would be expected by chance. Seen: *PROT 90–95c unseen news −2.7 (repeat), NFL in-play −2.9 (repeat), removed fresh-quote −2.0 (repeat), kept flat steam +2.3, and flat-observed early half +3.5, which fails its own second half. **No new effect is claimed.**
- **Holdout.** No Dec 27+ outcome, fill or settlement was opened.

---

## 8. Exploration log entry (Sora, 15% slot)

For whoever owns `research/alpha_scanner/EXPLORATION_LOG.md` (outside this worker's write scope):

- **Steam is a floor problem, not a signal problem.** On placed history, every leg with 3c of steam against it had already fallen under the 0.90 mid floor. The live value of steam is to re-check the floor on the submit quote. *Testable:* the share of REPRICE events that flip PASS to DROP_FLOOR_ON_MID per slate, from Dec 28 on.
- **The blind spot is structural.** The tracker watches model-selected legs, and *PROT and booster legs are not selected there. *Hypothesis for Maya:* adding the *PROT 96–99c pool rows to the tracker's watch list would give a 60-minute path within one slate. Cost: polling only, no new data vendor.
- **The *PROT 90–95c shortfall is broad, not news-driven.** With unseen-news legs removed, it is still −4.1 pp (221 legs). This fits Sora's CLA-741 hunch that the protected-book bid is the stale side: the ask overstates sub-96c protected legs whatever the news.
- **Dead end:** "stable book → underpriced NO ceiling". It ran +4.5 early and +0.5 late.
- **Clock sources disagree by coverage, not by value.** e645 and j650 agree to the minute wherever both exist. The NFL gap is a missing join, not a wrong clock.

---

## 9. Files

`research/claude_architect/reports/CLA-773_scripts/`: `README.md` (programs, check values, jq traps), `j773.jsonl` (10,953-row joined panel), `c1_state_cuts.json`, `c2_clock_nfl.json`, `c3_ticket_live_layer.json`, `c4_live_layer_components.json`, `c5_walkforward_brier.json`, `c6_prot_timing_news.json` (its `prot96_pre` lead/news counts carry a jq precedence bug; use `c6b`), `c6b_prot96_exposure_fixed.json`, `c7_flat_observed_no_ceiling.json`, `c8_steam_vs_gate_actions.json`, `multiple_testing_ledger.jsonl`, `cla773_live_layer.py` (unexecuted prototype).

Kept-set calibration at the ask, unique legs (`c5`): 90–91c 94.8 vs 91.0 (n 155); 92–94c 93.4 vs 93.0 (n 544); 95–96c 96.4 vs 95.5 (n 84); 97–99c 99.3 vs 98.0 (n 144). Brier at the ask: Dec 3–16 0.0518 (n 387), Dec 17–26 0.0469 (n 540).
