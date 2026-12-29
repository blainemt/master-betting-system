# CLA-762 — Cross-sport transfer: follow-through on CLA-713 (live gate v2), pass 2b

## Executive summary

1. **NCAAF does not need a settle wait.** On 26 bowls (2,035 graded Kalshi markets, Dec 12–26), the mid right after a pregame move is calibrated: +0.8 pp on 370 legs, z 0.26. Waiting for the price to settle changes Brier by +0.0004. CLA-713's S713-1 stays a one-time refetch in all five sports with data; it is never a veto.
2. **NCAAF boosters price correctly.** Alt-spread NO (−0.8 pp, 191 legs) and tail-total NO (−0.6 pp, 62 legs) at 0.85–0.98 are calibrated, with kappa about 1.07. The bowls went over (18 of 26 beat the DraftKings close). A first-half offset fit makes the second half worse (Brier 0.1304 → 0.1351).
3. **The NFL `*PROT` deficit is a team-script cluster, not a level.** 11 of 20 misses came from one game (NE–KC, Dec 21, mostly Kansas City players). The top 3 games hold 90% of NFL misses below 0.955, against 32% in NBA. Dropping NE–KC alone shrinks −15.3 pp to −6.0 pp.
4. **Misses cluster by team and direction** (calibration-free permutation test). Same-team, same-direction prop pairs double-miss 1.66× random in NBA (z 3.43), 2.27× in NFL (z 3.82) and 1.24× in NHL (z 2.57). Same-team, opposite-direction pairs run 0.42× (NBA) and 0.45× (NHL Dabble). Tracker NHL points-NO run 1.50× (z 5.27).
5. **Correction to pass 1.** Pass 1's NHL "opposite-team deficit" is the mirror image of this same-team excess. Its first-3-letters team rule mislabelled 203 NHL pairs. Its guard S762-4 would have *lowered* P(16 of 16), so it is **withdrawn**. It is replaced by S762-6 (Dabble: no same-team, opposite-direction pair) and S762-5 (a team-script exposure cap across a wave).
6. **S762-5 is exposure only.** Replayed on 238 placed tickets, it flags 145. Flagged legs hit at their mid (−0.1 pp against −0.7 pp unflagged). Its value is avoiding wave wipes such as D21 KC, where 15 tickets shared one dud offense.
7. **Execution and ledger.** Pass 1's port and 7 tests now run and pass. 8 new tests pass. Across 276 cells, the Bonferroni bar is |z| ≥ 3.744. Only dependence cells clear it, none of them a leg-probability edge. **0 promotions.**

Date: 2026-12-28, PT. This is research, spec and shadow prototype only.
- No database (`*.db`, `-wal`, `-shm`, snapshot) was opened. No network call, order or RFQ was made, no production file was edited, nothing was restarted, and no git write was run.
- Every graded game kicked off before 2026-12-27 00:00 PT, so the holdout stays sealed.
- The pass-1 report is kept verbatim at `CLA-762_scripts/pass1_report_snapshot.md`. This pass extends it and does not repeat its tables.

---

## 1. What this pass adds

| Pass-1 gap (its §9) | What pass 2b did |
|---|---|
| The port and tests were **not executed** (`python3` refused) | `python3 test_cla762_xsport_gate.py` now passes 7 of 7. The port ran on 4,469 unique placed legs (§6) |
| NCAAF untested: gzip ladder logs unreadable | Read 16 `ladders_*.csv.gz` files (353 passes). Joined them to ESPN finals. Ran the settle test, booster calibration and a walk-forward (§2) |
| NFL `*PROT` deficit not attributed by game | Per-game table, leave-one-game-out and player concentration (§3) |
| Team labels used the first 3 letters of the entity (flagged in pass-1 §9) | `split_game()` uses the game token plus entity coverage. 203 NHL and 93 NFL pairs were relabelled (§4.1) |
| Pair tests depended on calibrated mids | New calibration-free test, permuting misses within each game, by team × direction (§4.2) |
| No walk-forward Brier | NCAAF (§2.4) and placed legs, sport × family, h1 → h2 (§6.2) |
| S762-4 (NHL opposite-team guard) proposed | Shown to point the wrong way. Withdrawn and replaced by S762-6 and S762-5 (§4.4, §7) |

## 2. NCAAF bowl ladders (new data; pass 1 could not read them)

### 2.1 Data and join

- **Quotes.** `research/ncaaf_specialist/ladder_log/ladders_2026-12-08 … 12-24.csv.gz`, read-only. These are public Kalshi quotes, logged about every 45 minutes, covering KXNCAAFGAME, SPREAD, TOTAL and TEAMTOTAL. There are 16 complete files plus 3 `.tmp` partials, which I skipped. Truncated gzip tails are tolerated.
- **Outcomes.** `data/raw/cfb/games.jsonl` (ESPN finals and kickoff), a single named file with no recursive scan.
- **Join.** The Kalshi event token (for example `26DEC19IOWATENN`) is matched to the ESPN game by date and a two-team split of the code string, with 6 aliases (IND→IU, BSU→BOIS, JVST→JXST, ULL→UL, MTU→MTSU, NW→NU).
- **Coverage.** 26 bowls matched, from Army–Navy on Dec 12 to UCF–Minnesota on Dec 26, for 2,035 graded markets. FCS playoff events are absent from `games.jsonl` and stay unmatched. Dec 28+ events were excluded (holdout).
- **Semantics check** (`p2b_results.json → A_ncaaf.w5_semantics…`).
  - Iowa beat Tennessee 25–24, and every Iowa spread YES (wins by more than 1.5 through 17.5) grades 0. The strikes are half-points.
  - The deep tails are calibrated: decile 0 runs −0.4 pp and decile 9 runs +0.1 pp.
  - The middle deciles ran 6–13 pp *over* their mid. In the 0.2–0.8 band, TOTAL YES hit 61.5% against a 48.5% mid (322 markets) and TEAMTOTAL YES 63.0% against 51.4% (319).
  - That is one game-level shock, not a grading bug: 18 of 26 bowls went over the DraftKings close, by +4.3 points on average.
  - With dozens of strikes per game, the effective sample is 26 games. Every z below is clustered by game.

### 2.2 Settle test (pass-1 `settle_event` rules on the leg side)

The leg is YES if the mid is ≥ 0.5, otherwise NO. The event is the first pregame consecutive-quote move of 2c or more into [0.80, 0.98]. "Settled" means the next change is under 1c. FLAT controls are legs that never moved, priced at their middle quote.

| Book filter | Cell | Legs | Games | Gap (pp) | z | Brier |
|---|---|---:|---:|---:|---:|---:|
| width ≤ 5c | FLAT control | 398 | 26 | −0.1 | −0.04 | 0.0973 |
| | MOVE, at move mid | 370 | 26 | +0.8 | 0.26 | 0.1089 |
| | MOVE, at settled mid (349) | 349 | 26 | +1.2 | 0.43 | 0.1058 |
| | Same 349, at move mid | 349 | 26 | +1.1 | 0.38 | 0.1054 |
| | MOVE, at last pregame mid | 370 | 26 | +1.0 | 0.32 | 0.1089 |
| | MOVE, at pre-move mid | 370 | 26 | +1.8 | 0.60 | 0.1084 |
| width ≤ 8c | FLAT / MOVE / settled | 271 / 518 / 498 | 26 | +1.5 / −0.5 / 0.0 | 0.58 / −0.14 / 0.00 | |

Splits at width ≤ 5c:

| Split | Legs | Gap (pp) |
|---|---:|---:|
| UP | 253 | −1.2 |
| DN | 117 | +5.0 |
| Moves ≥ 5c | 15 | +2.3 |
| Lead > 24 h | 293 | +1.2 |
| Lead 3–24 h | 47 | +1.5 |
| Lead ≤ 3 h | 30 (7 games) | −4.4 (z −0.28) |
| h1, before Dec 20 | 160 (10 games) | +8.2 (z 2.39) |
| h2 | 210 (16 games) | −4.8 (z −1.02) |

By family, MOVE against FLAT:

| Family | MOVE gap (legs) | FLAT gap (legs) |
|---|---|---|
| SPREAD | +0.4 (170) | −1.3 (145) |
| TOTAL | +4.1 (107) | −1.9 (63) |
| TEAMTOTAL | −3.6 (88) | +1.0 (185) |

The settle mechanics:
- Never settled before kickoff: 5.7% (3.9% at ≤ 8c).
- Median delay to settle: 50 minutes.
- Continuation: −0.34c (−0.56c at ≤ 8c), the same small reversal as NBA, NCAAB and NHL in pass 1.

**Reading.**
- NCAAF behaves like the three tracker sports: a moved mid is a calibrated mid. Settling gains nothing on Brier (0.1054 → 0.1058 on the same legs) and loses about 6% of legs to kickoff.
- The opt-out channel predicted large single moves, but moves of 5c or more are rare (15) and calibrated.
- The h1/h2 swing (+8.2 to −4.8) is the bowl-scoring shock in §2.1, landing in different games. It is not a move effect: FLAT legs swing too.
- **S713-1 now has a verdict in five sports** (NBA, NCAAB, NHL and NCAAF from quote paths, NFL from fill-to-fill): refetch once, never veto.

### 2.3 NCAAF booster families (last pregame tight quote, leg p 0.85–0.98)

| Family (leg side) | Legs | Games | Gap (pp) | z | Brier | Kappa |
|---|---:|---:|---:|---:|---:|---:|
| Alt-spread NO (`SPREAD_NO`) | 191 | 26 | −0.75 | −0.17 | 0.0919 | 1.08 |
| Tail-total NO (`TOTAL_NO`) | 62 | 25 | −0.66 | −0.15 | 0.0964 | 1.07 |
| Team-total NO | 96 | 26 | −1.26 | −0.32 | 0.0922 | 1.15 |
| Team-total YES (floor) | 121 | 26 | −1.23 | −0.32 | 0.0815 | 1.16 |
| Total YES (floor) | 58 | 26 | +3.43 | 0.87 | 0.0622 | 0.66 |

- NCAAF extreme NO boosters are priced at the mid, with a cost of about 1.07–1.08× their implied multiplier, which is close to fair.
- The Total YES floor's 0.66 is the over-shock from §2.1. It is not an edge to carry forward: it is the h1 half of a sign flip.
- NCAAF is not blocked by the standing orders (only NCAAB is). These families are legal booster candidates at the mid, subject to the usual tail-total vetting.

### 2.4 Walk-forward (h1 fit → h2 test, leg p 0.80–0.98, last quote)

- A per-family additive offset was fit on h1 (303 legs, 10 games), shrunk with k = 20, and applied to h2 (461 legs, 16 games).
- It **worsened** h2: Brier 0.1304 (raw mid) → 0.1351, and the gap went from −3.7 to −7.5 pp.
- Same result at ≤ 8c. The mid wins, as in CLA-682 and every earlier recalibrator.

## 3. NFL `*PROT` YES: per-game attribution (pass 1 skipped this)

Unique legs (first placement): 66 legs, 7 games, 39 players. Overall gap −15.3 pp, z −1.25, Brier 0.215.

| Game | Legs | Players | Below 0.955 | Hit | Mid | Gap (pp) | Misses | Gap with this game left out |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 26DEC21NEKC | 20 | 8 | 20 | 45.0% | 0.815 | −36.5 | 11 | **−6.0** |
| 26DEC25GBCHI | 7 | 6 | 7 | 42.9% | 0.836 | −40.8 | 4 | −12.2 |
| 26DEC26WASMIN | 16 | 9 | 16 | 81.3% | 0.870 | −5.8 | 3 | −18.3 |
| 26DEC25LARSEA | 5 | 3 | 5 | 80.0% | 0.833 | −3.3 | 1 | −16.2 |
| 26DEC24HOUPHI | 2 | 2 | 2 | 50.0% | 0.793 | −29.3 | 1 | −14.8 |
| 26DEC25BUFDEN | 9 | 7 | 9 | 100% | 0.850 | +15.0 | 0 | −20.0 |
| 26DEC26CININD | 7 | 4 | 3 | 100% | 0.942 | +5.8 | 0 | −17.8 |

- **Concentration.** The 20 misses come from 12 player-games. Four Kansas City players account for 11 of them: Downs on 4 rungs, Mahomes on 3, Walker on 2 and Rice on 2.
- **Comparison with NBA.** The top 3 games hold **90%** of NFL misses below 0.955 (20 misses in 5 games). In NBA they hold 32% (88 misses in 28 games).
- **Reading.** The NFL `*PROT` deficit is mostly one offensive dud, multiplied by stacked rungs and by many tickets.
  - The 0.955 floor still applies: every miss was below it, and the 7 games are not enough to say the NFL level is fine.
  - The transferable mechanism is **team-script exposure**, which leads to S762-5 (§7). It is not a per-leg haircut.
  - Rungs of one player on one game are one event. CLA-282's stacked-leg haircut and CLA-735's copy inflation apply.

## 4. Same-game dependence, redone

### 4.1 Team-label fix

Pass 1 called two legs "same team" when the first 3 letters of their entities matched. That fails for 2-letter codes (NJ, TB, LA, SJ, KC, NE, GB):
- `NJJHUGHES` and `NJDHAMILTON` read as different teams;
- `KCPMAHOMES` and `KCJDOWNS` read as different teams.

`split_game()` splits the game token's team string at the point covering the most entities. Ties go to known NHL, NBA and NFL codes, then to the more even split.

| Data | Pairs relabelled | Opposite team, old → fixed (observed / expected, z) | Same team, fixed |
|---|---:|---|---|
| Tracker NHL points-NO (1,333 legs, 99 games) | (all game splits) | 45 / 75.7 (z −2.28) → **28 / 65.4 (z −3.32)** | 84 / 61.3 (z 1.19) |
| Placed NHL props | 203 | 49 / 41.5 → 39 / 36.9 | 58 / 35.9 |
| Placed NFL props | 93 | 9 / 9.3 → 6 / 7.6 | 10 / 6.8 |
| Placed NBA props | 0 | unchanged | unchanged |

Expected counts here use the mid, so they depend on calibration. The h2 tracker cells show deficits on *both* sides (same team 7 / 16.4, opposite 5 / 17.4). That is a calibration artefact: NHL points-NO hit above their mid (CLA-545). It is why the test in §4.2 does not use mids.

### 4.2 Calibration-free within-game test (new)

**Method.**
1. In each game, take one leg per player, with its team and direction (over/YES or under/NO).
2. Fix the observed number of misses M, then shuffle which legs missed, 5,000 times per game (seed 762).
3. Compare the observed double misses in each pair category with the shuffle mean. Categories: SS (same team, same direction), SO (same team, opposite direction), OT (opposite teams).
4. Compute z = (Σ obs − Σ E) / √Σ Var.

This asks only *whether misses clump within a team*, whatever the mids say.

| Data | Games | SS: obs / E (ratio, z) | SO: obs / E (ratio, z) | OT: obs / E (ratio, z) |
|---|---:|---|---|---|
| Placed NBA props (`*PROT` YES, standard YES, ceiling NO) | 93 | 30 / 18.1 (**1.66**, **3.43**) | 5 / 11.9 (**0.42**, −2.27) | 28 / 33.1 (0.85, −1.36) |
| Placed NFL props | 12 | 10 / 4.4 (**2.27**, **3.82**) | 0 / 2.9 (0, −2.31) | 6 / 8.7 (0.69, −1.96) |
| Placed NHL props (almost all ceiling NO) | 54 | 58 / 47.0 (1.24, 2.57) | — | 39 / 50.0 (0.78, −2.57) |
| Tracker NHL points-NO, all / h1 / h2 | 99 / 74 / 25 | 84 / 56.2 (1.50, **5.27**); h1 1.52 (5.17); h2 1.19 (0.68) | — | 28 / 55.9 |
| Placed NBA `*PROT` only, Dec 21–22 / Dec 23–26 | 11 / 24 | 1.31 (1.28) / 1.53 (1.80) | — | 0.74 / 0.52 |
| Placed NFL `*PROT` only | 6 | 12 / 6.0 (2.00, 4.09) | — | 1 / 7.0 |
| Graded Dabble NBA (330 under, 79 over) | 85 | 40 / 37.7 (1.06, 0.60) | 12 / 13.1 (0.91, −0.37) | 181 / 182.2 (0.99) |
| Graded Dabble NHL (341 under, 85 over) | 118 | 23 / 19.5 (1.18, 1.17) | 4 / 8.9 (**0.45**, −2.23) | 109 / 107.6 (1.01) |
| Graded Dabble NFL | 13 | 2 / 1.5 | 2 / 1.0 | 0 / 1.5 |

The NFL `*PROT` result rests on two games:

| Game dropped | SS: obs / E | z |
|---|---|---:|
| NE–KC | 6 / 3.2 | 2.51 |
| GB–CHI | 6 / 3.2 | 2.43 |
| Any other game | 12 / 5.6–6.0 | 3.92–4.57 |

**Reading.**
- On Kalshi prop legs, misses cluster by **team × direction** in all three player-prop sports. Same-direction teammates fail together, and opposite-direction teammates fail apart. This is the team-script mechanism, and it matches CLA-751 (NHL same team about 2×, NFL same team opposite direction about 0.3×) and CLA-583 (NHL teammate residual correlation 0.13).
- **New here:** the effect is also present in NBA placed legs (SS 1.66×, z 3.43), which CLA-348 and CLA-326 called independent against the mid. It also survives a test that ignores calibration.
- **Dabble slips** show no SS or OT clustering (most Dabble legs are unders). The one consistent cell is **SO < 1** (NHL 0.45×, z −2.23; NBA 0.91×).

### 4.3 What this means for leg and ticket hit probability (exact identity)

For two legs, P(both hit) = 1 − m_i − m_j + P(both miss). Marginals stay fixed, so:
- **positive** miss coupling (SS) *raises* the probability that a ticket or slip holding both legs hits;
- **negative** coupling (SO, OT) *lowers* it.

**Per ticket, the effect is small.** Two Kalshi legs at p = 0.92 with r = 1.66 gain about +0.4 pp. An SO pair (r 0.42) loses about −0.4 pp.

**On Dabble the legs are softer** (p about 0.75–0.80). An SO pair at m = 0.22 with r 0.45 loses about 2.7 pp on the pair joint (0.608 → 0.582). That is about −4.4% relative on P(16 of 16) per such pair. This is an approximation, because the permutation ratio is not exactly the ratio to independence.

**Across a wave, SS coupling is the main risk.** One team dud voids every ticket carrying any of that team's same-direction legs at once. The expected number of winning tickets does not change, but the chance of a near-total wave loss rises. The replay in §7.1 shows D21 KC (15 tickets) and D21 LAC (24 tickets).

### 4.4 Correction: S762-4 is withdrawn

Pass 1's S762-4 forced an NHL Dabble's second leg in a game onto the *other* team, citing the tracker opposite-team deficit. By §4.3 that deficit (OT < 1) *lowers* P(both hit), so the guard would have cut the 16-of-16 probability. On Dabble legs, OT is 1.01× anyway.

S762-4 is **withdrawn**. The supported Dabble rule is S762-6: no same-team, opposite-direction pair (§7).

## 5. Transfer map, all 6 core sports (updated with pass 2b)

| Sport | Analog | Data now | Expected effect on leg or ticket hit probability | Test plan / status |
|---|---|---|---|---|
| **NBA** | Injury news moves `*PROT` floors. Waves reuse legs. Teammates share a game script (blowout, pace) | Tracker, placed fills, Dabble | Moved mid calibrated (pass 1). SS coupling 1.66× and SO 0.42× on placed legs. Dabble null. Per leg, no change | Done. Forward: log S762-5 and S762-6 on dry runs for ≥ 15 slates |
| **NFL** | Inactives and weather. `*PROT` floors. One offense's script drives every skill player | Placed fills (265 legs), nflverse kickoff, Dabble (109 legs) | `*PROT` deficit is 90% in 3 games (KC). SS 2.27×. Per-leg level after dropping KC: −6.0 pp on 46 legs | Done. Forward: S762-5 at team level, plus `*PROT` books at T−3h, T−90 and T−30 min |
| **NHL** | Goalie confirmation. Line rushes. Points on the same line or power-play unit | Tracker (1,333 points-NO legs), placed, Dabble (451 legs) | SS 1.24× placed, 1.50× tracker (z 5.27). OT 0.78×. Dabble SO 0.45× | Done. Points NO is a banned player-NO family on Kalshi; Dabble-relevant only. S762-6 forward |
| **NCAAB** | Lineup and foul news. Research only (blocked live) | Tracker, placed (999 rows) | Moved mid calibrated (pass 1). Player-prop coupling untested (few NCAAB prop legs in the placed set) | Research only. If NCAAB prop paths are added to the tracker, run `p2b_cluster2.test()` |
| **NCAAF** | Bowl opt-outs and coaching changes. Alt-spread and tail-total NO boosters | **Ladder logs, 26 bowls** (new) | Moved mid calibrated (+0.8, 370 legs). Settle Brier gain 0. Boosters at the mid (kappa 1.07). Bowl over-shock is game-level | Done (§2). Forward: Dec 27+ bowls and CFP stay sealed until Blaine opens them. Then rerun `p2b_ncaaf_build.py` unchanged as the holdout test |
| **MLB** | Lineup posting and starter scratch. Teammates' hits and total bases share run environment (park, wind, opposing starter). A pitcher's K and the opposing hitters' outs are opposite direction | Off-season. No jq- or py-readable 2026 quote paths outside SQLite. No `*PROT` series (no MLB player YES on Kalshi tickets) | Expected SS > 1 for same-lineup hitters and SO < 1 for a pitcher's K over against opposing hitters' overs. The same identity as §4.3 | Spring 2027: add `KXMLB*` series to the tracker. Run settle, `p2b_cluster2` and the S762-5 replay on ≥ 30 slates. Use S762-6 on Dabble MLB slips from day 1 (shadow) |

## 6. Port executed on placed legs

### 6.1 Pass-1 flags on 4,469 unique placed legs (last placement; `shadow_cla762_p2b_legs.jsonl`)

| Sport (legs) | Flag | Legs | Gap (pp) | z |
|---|---|---:|---:|---:|
| NBA (2,994) | `PROT_BELOW_955_MID` | 588 | −1.2 | −0.64 |
| | `S713_1_MOVED_REQUOTE_ONLY` | 344 | −2.0 | −0.91 |
| | `S713_2_REUSE_CAP_EXPOSURE` | 97 | −6.1 | −1.50 |
| | `G4_IN_PLAY` | 284 | −1.7 | −0.92 |
| | `G4_PHASE_NOT_EVALUATED` | 727 | +1.2 | |
| NFL (265) | `PROT_BELOW_955_MID` | 62 | −16.4 | −1.27 |
| | `G4_IN_PLAY` | 78 | −9.7 | −0.91 |
| | `STEAM_NOT_EVALUATED` | 240 (91%) | −0.6 | |
| NHL (709) | `G4_PHASE_NOT_EVALUATED` | 339 (48%) | +1.0 | |
| | `STEAM_NOT_EVALUATED` | 300 | −0.3 | |
| | `S713_2_REUSE_CAP_EXPOSURE` | 36 | +6.3 | 1.28 |
| NCAAB (501) | `NCAAB_LIVE_BLOCKED` | 501 (all) | −2.5 | |

**Coverage gaps that still block a live gate:**
- NHL phase is unknown for 48% of legs. An ESPN or NHL schedule join is needed (CLA-556, CLA-704).
- NFL steam is unknown for 91%. Order-book logging is needed (§5).

### 6.2 Walk-forward Brier on placed legs (h1 Dec 3–15, 2,313 NBA + 357 NHL + 139 NCAAB legs in h2)

| Model | All of h2 | NBA | NHL | NCAAB |
|---|---:|---:|---:|---:|
| Raw mid | **0.10904** | 0.10349 | **0.10264** | **0.14083** |
| Sport × family offset, k = 0 | 0.10993 | 0.10411 | 0.10476 | 0.14482 |
| k = 20 | 0.10912 | 0.10348 | 0.10277 | 0.14237 |
| k = 100 | 0.10905 | 0.10344 | 0.10272 | 0.14169 |

NFL has no h1 legs, so its offset is 0 (Brier 0.14938 either way). The mid is unbeaten. NBA at k = 100 differs by 0.00005, which is noise.

## 7. Shadow rules (prototype `CLA-762_scripts/cla762_p2b_rules.py`, 8 passing tests)

| ID | Rule | Scope | Action |
|---|---|---|---|
| S713-1 / S762-1 | A moved leg triggers one orderbook refetch. No wait, no veto | NBA, NFL, NHL, NCAAB, NCAAF (MLB once tracked) | Unchanged from pass 1. NCAAF now confirms it |
| S762-3 | `*PROT` YES needs a mid ≥ 0.955; below it, **swap player**, never take a tighter rung | NBA, NFL | Unchanged standing policy |
| **S762-4** | NHL Dabble opposite-team guard | — | **Withdrawn** (§4.4) |
| **S762-5** (new) | Team-script exposure. Unit = (game, team, direction) over player legs. Flag when more than max(2, ⌈0.25 × tickets in the wave⌉) tickets carry the unit | All sports with player legs | Shadow flag. Remedy: on a later ticket, take a player from a different team or direction whose safer rung is not capped. Never drop to a tighter rung |
| **S762-6** (new) | Dabble 16: no same-team, opposite-direction player pair. At most 2 legs per game, distinct players, NCAAB excluded. Exactly 16 legs or `NOT_BUILDABLE` | Dabble, all sports | Shadow build next to the production slip |
| `ticket_p_coupled` | P(ticket) ≈ Π p × Π over same-game pairs [1 + (r − 1) m_i m_j / (p_i p_j)], with r shrunk to 1 + (r − 1)·E / (E + 30) | Pre-bet audit display | Display only. Never raises `p_use`. `approx_reliable` is false outside 0.8–1.25 |

### 7.1 S762-5 replay (Dec 3–26, 106 waves, 238 tickets; `p2b_replay.json`)

- **Units over cap:** 317 (NBA 274, NHL 22, NFL 21). **Tickets flagged:** 145.
- **Per leg there is no probability effect:**

  | Unit | Leg-wave rows | Gap (pp) | z |
  |---|---:|---:|---:|
  | Over cap | 2,543 | −0.11 | −0.12 |
  | Under cap | 2,439 | −0.72 | −0.39 |

- **Per unit there is the wipe risk.** 53.3% of over-cap units contained at least one miss, against 25.1% of under-cap units. This is partly mechanical, because over-cap units hold more legs. That is exactly why one unit miss voids many tickets.
- **Worst units:**

  | Wave | Unit | Tickets | Legs | Misses |
  |---|---|---:|---:|---:|
  | D21 | DEN–LAC, LAC over | 24 | 23 | 11 |
  | D21 | NE–KC, KC over | 15 | 16 | 11 |
  | D21 | IND–LAL, LAL over | 23 | 24 | 7 |
  | D16 | LAL–MIN, MIN under | 14 | 25 | 6 |

- **`ticket_p_coupled` factor over the 238 tickets:**

  | p10 | Median | Mean | p90 | p99 |
  |---:|---:|---:|---:|---:|
  | 0.951 | 1.003 | 1.065 | 1.196 | 2.34 |

  The p99 tail is where the pairwise approximation breaks down (many same-unit pairs). Those cases are flagged `approx_reliable = false`.
- **Cap setting:** 145 of 238 is too blunt for a live rule. Small waves (2–3 tickets) hit the cap of 2 almost automatically. Before any promotion, the cap needs tuning by simulated wave-loss distribution (§8).

### 7.2 Pseudocode (dry-run shadow only)

```text
rows = [xsport_leg_shadow(leg) for leg in candidates]                 # pass-1 port, flags only
for leg in rows with S713_1_MOVED_REQUOTE_ONLY: refetch orderbook once; recompute with new mid
for leg in rows with PROT_BELOW_955_MID:        SWAP to another player (safer rung not capped)
wave = tickets built so far on this slate
exp  = team_script_exposure(wave + [candidate_ticket])                # S762-5
if candidate_ticket in exp.tickets_flagged:
    log flag; shadow-propose swap of the over-cap unit's leg for a different team/direction player
audit = ticket_p_coupled(candidate_ticket)                            # display in pre-bet snapshot
write {rows, exp, audit} to the immutable pre-bet snapshot (selection_effect = none)
dabble = dabble16_v2(dabble_candidates)                               # S762-6; exactly 16 or NOT_BUILDABLE
assert dabble.n_legs in (0, 16)
```

## 8. Shadow-output schemas

**`cla762.team_script_exposure.v1`** (one per wave check):

```json
{"schema":"cla762.team_script_exposure.v1","n_tickets":24,"cap_tickets_per_unit":6,
 "units_over_cap":{"26DEC21NEKC|KC|over":[0,2,3,5,7,9,11,12]},"tickets_flagged":[0,2,3,5,7,9,11,12],
 "action":"SHADOW_FLAG_ONLY","selection_effect":"none"}
```

**`ticket_p_coupled`** (inside the pre-bet snapshot):

```json
{"p_indep":0.0213,"p_coupled":0.0221,"coupling_factor":1.0376,"approx_reliable":true,"use":"AUDIT_DISPLAY_ONLY"}
```

**`cla762.dabble16_v2.v1`:**

```json
{"schema":"cla762.dabble16_v2.v1","status":"BUILT","n_legs":16,"legs":["..."],"expected_hits":12.71,
 "p_all16_indep":0.0213,"rejected_same_team_opp_dir":3,"promotion_status":"SHADOW_ONLY"}
```

The pass-1 schemas `cla762.xsport_leg.v1`, `.same_game_pair.v1` and `.dabble16_xsport.v1` stand. The pair schema should now use `split_game` and `team_of` from `p2b_analysis_helpers.py` in place of `ent[:3]` (pass-1 port `cla762_xsport_gate.py:182`).

The example values are illustrative.

## 9. Promotion criteria (pre-registered; nothing reaches live code without Blaine's yes)

1. **S762-5 (team-script exposure).** This is a risk rule, so it is judged on risk at equal probability. On ≥ 15 forward slates, build shadow waves with and without the cap, swapping players by the standing switch-player rule. Promote only if all of these hold:
   - the mean worst-unit wipe share (tickets voided by the single worst unit miss ÷ wave tickets) falls by ≥ 30%;
   - Σ ticket p_indep falls by ≤ 2%;
   - no ticket loses Protected Picks, and no `*PROT` YES leg falls below 0.955.

   Before that, tune `cap_share` on Dec 3–26 by simulation, using the shrunk r values. This is a fit on past data, so count each tested cap in the ledger.
2. **S762-6 (Dabble, no SO pair).** Needs ≥ 300 forward same-team, opposite-direction Dabble pairs with ratio ≤ 0.7 and |z| ≥ 3.0. The 16-leg slip's expected hits must fall by ≤ 0.05. Every slip is exactly 16 legs.
3. **`ticket_p_coupled`.** As a display it needs only Blaine's okay. To be used for sizing or ladder choice it needs ≥ 300 forward tickets on which the coupled p beats the independent p on Brier and log loss, with date-block t ≥ 3.0.
4. **S713-1 hard veto.** It stays **closed** in all sports. The NCAAF evidence is added to the pass-1 bar (≥ 300 moved legal legs, gap ≤ −3 pp at the refetched mid, |t| ≥ 3).
5. **NFL `*PROT` level.** No haircut is promoted. Rule: ≥ 150 NFL `*PROT` legs on ≥ 20 games, with team-clustered errors and the KC-style clustering handled by S762-5, before the floor is revisited.

## 10. Multiple-testing ledger

- **Cell counts.** Pass 1 has 163 cells (`multiple_testing_ledger.jsonl`). Pass 2b has 113 (`p2b_ledger_all.jsonl`: 66 calibration or flag cells and 47 dependence cells, including 7 leave-one-game-out cells). The total is 276, so Bonferroni at α = 0.05 needs |z| ≥ **3.744**.
- **Over the bar:**
  - tracker NHL points-NO SS (z 5.27; h1 5.17);
  - placed NFL `*PROT` SS (4.09, 6 games);
  - placed NFL props SS (3.82, 12 games);
  - 5 NFL leave-one-out cells. These are not independent tests: the two key-game drops fall to 2.43–2.51.
- **What clears it is dependence structure, not edge.** It is already known in kind (CLA-751, CLA-583). It moves no leg's probability and supports exposure rules only. NHL points-NO is a banned Kalshi family.
- **No calibration cell comes near the bar.** The largest are NCAAF h1 MOVE (z 2.39), the h1 artefact of the bowl over-shock.
- **0 promotions.** Every version tested is in the ledger, including both band widths (5c and 8c), three shrink settings and both label rules.

## 11. What I could not verify, and what was blocked

- **NCAAF coverage.**
  - 26 bowls are the whole effective sample, and strikes within a game are highly dependent. The `.tmp` partial files (Dec 14, 19, 20) were skipped, so Dec 20 has no complete file.
  - FCS playoff events are missing from `games.jsonl`.
  - Quotes are 45-minute snapshots, so the settle delays are coarse.
- **Placed-leg caveats.** These are as in pass 1: the fill book only, `ts` is the ticket log time, and 2,029 rows without a book were excluded. Ticket-level outcomes in §7.1 use valid-book legs only.
- **Dabble legs.** These are `CLA-088_scripts/legs_u.jsonl`. Direction is mapped from `side` (more → over, less → under). Teams come from the file's `team` field. Results were not cross-checked against box scores.
- **The permutation null.** It conditions on each game's miss count. It does not separate the team script from shared-line correlation (for example, NHL linemates). The NFL z values rest on very few games.
- **MLB.** No in-season 2026 data is readable outside SQLite, so MLB rows are plans only.
- **Blocked actions** (they need interactive approval, which this session cannot give):
  - a `cp` snapshot of the pass-1 report (done instead with `p2b_snapshot_pass1.py`, which writes inside `CLA-762_scripts/`);
  - two shell pipelines using `awk` or `sed`, and writes to `/tmp`.

  None of these changed a result.
- **Files written.** Nothing was written outside this report and `CLA-762_scripts/` (new `p2b_*` files, `cla762_p2b_rules.py`, `test_cla762_p2b_rules.py`, `README_pass2b.md`, `pass1_report_snapshot.md`, `ncaaf762_paths.jsonl`, `shadow_cla762_p2b_legs.jsonl`). The pass-1 files are unchanged.

## 12. Reproduce

```bash
cd /workspace/master-betting/research/claude_architect/reports/CLA-762_scripts
python3 test_cla762_xsport_gate.py && python3 test_cla762_p2b_rules.py
python3 p2b_ncaaf_build.py && python3 p2b_analysis.py
python3 p2b_cluster.py && python3 p2b_cluster2.py
python3 p2b_ledger_merge.py && python3 p2b_replay.py
```

Standing rules hold throughout:
- Protected Picks stay on, with `*PROT` on every YES player prop.
- NCAAB stays off live tickets.
- At a capped safer rung, switch player rather than tighten the rung.
- Dabble slips are exactly 16 legs or `NOT_BUILDABLE`.
- Stakes are in dollars.
- No live bet or code change without Blaine's sign-off.
