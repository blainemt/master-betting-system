# CLA-595: Live and sharp-market integration for NFL-05 (opponent blitz rate and QB response)

**Author:** Claude Architect, worker 8. **Date:** Mon Dec 28, 2026 (PT). **Status:** research and spec only. No bets, RFQs, production edits, daemon restarts or commits. No SQLite database was opened.
**Catalog row:** `research/discovery/niche_micro_stats_catalog.md:43` (NFL-05, "FREE PUBLIC API: FTN `n_blitzers`, PFR `times_blitzed`").
**Scripts and extracts:** `research/claude_architect/reports/CLA-595_scripts/`. The README has every program exactly as run. `cla595_blitz_live_gate.py` is a prototype that was **not executed**, because Python script execution was refused in this runner.

Tags: **[M]** = measured here with the saved programs. **[P]** = taken from an earlier brief, cited by ID. **[A]** = my arithmetic or an assumption, not tested.

---

## 0. Verdict

1. **Pre-game, the blitz signal adds nothing when combined with sharp steam. This is the fifth null for the family.** Across 1,674 team-games (2021–23) with Odds API consensus open and close lines, the opponent-blitz tercile does not predict how the implied team total (ITT) moves or how the team scores against the close. The largest gap is 0.9 points at 1.75 SE, and it runs against the hypothesis [M]. On 3,864 walk-forward floor legs, none of the 12 cell recalibrations (blitz, pressure, steam, blitz × steam) beats the uncorrected baseline. All four QB-leg versions are worse, by 2.2–3.1 SE [M].
2. **Live, the in-game blitz state is not a boost either.** On 2026 games (Oct 22 to Dec 26; 118 training and 40 test team-games), first-half sacks of the starting QB *raise* second-half passing yards (+7.4 yd per first-half sack, driven by game script). Adding first-half sacks to a halftime floor model makes test Brier worse (+37 ± 43 ×10⁻⁴). Adding the opponent-blitz flag changes it by −2.2 ± 1.2 ×10⁻⁴, which is negligible [M].
3. **Sharp steam is an identity alarm, not a probability input. I keep CLA-591's rule:** an ITT drop of ≥ 2.5 points from open was a starter change 22 of 32 times [P CLA-591]. Here a high-blitz opponent adds nothing to that alarm. Steam toward a team facing a high-blitz defence has the same leg hit rate as steam elsewhere [M].
4. **Tail-total boosters:** game-level blitz rank (both defences) does not shift ±10-point total tails. Overall 22.5% / 21.7%; high-blitz games 24.6% / 23.8%; low-blitz games 24.5% / 19.1%, against an SE of about 2.5 pp per cell [M]. **Do not use blitz as a booster filter.**
5. **What ships (shadow only):** a pre-placement gate whose blitz fields are descriptive only (`p_used = p_leg` always). It HOLDs on stale lines or stale news, HOLDs a team's passing-game legs on an unconfirmed steam alarm, and BLOCKs every NFL leg bought after kickoff. On real tickets, 51 placed NFL legs bought in-game hit 35 (68.6%) at a mean ask of about 81.3c. Each in-game cell comes from a single game, so this supports the block but does not prove it [M, from CLA-221's timing labels].
6. **Recommendation:** close the NFL-05 *pricing* family (the `hypothesis_families.jsonl` "dead" pivot). Keep only the two zero-cost guards in §5. Real FTN charting would not rescue it: CLA-221's power arithmetic needs about 7,600 legs per bucket to see a 1–2 yard matchup term [P CLA-221].

---

## 1. Scope, standing rules and data hygiene

- **Sport:** NFL only, because the catalog row is NFL-specific. Sections 6 and 7 note the analogue fields for the other core sports (NBA, NHL, NCAAB, NCAAF, MLB). No soccer, tennis or UFC.
- **Standing rules embedded in the spec:** every Kalshi parlay keeps Protected Picks on. Every YES player prop must be `*PROT`, and `*PROT YES` needs an ask of 96c or more [P CLA-276/296]. Dabble slips are exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch to another player rather than move to a tighter rung. Leg hit probability and calibration rank above quote EV. Stakes are in dollars.
- **Holdout:** no game on or after Dec 27, 2026 is in any output. The Odds API snapshots end in Feb 2024. The 2026 ESPN files used are exactly the 81 game ids in `CLA-592_scripts/qb_halves.jsonl` (Oct 22 – Dec 26), passed to the extractor explicitly. The placed-leg pass filters `date < "2026-12-27"`.
- **As-of discipline:** the blitz twin (`CLA-131_scripts/bzf.jsonl`) uses only strictly earlier games: an 8- or 16-game window shrunk toward the league rate, ranked within the week. Open lines are the latest snapshot 2–8 days before kickoff. Closes are at most 30 minutes before kickoff [P CLA-591]. The leg probabilities `p` are walk-forward model outputs: CLA-312's line-agnostic QB ratio model, and CLA-081 M2 for receivers, which uses the closing spread and total [P].

| Source | Rows used | Period |
|---|---:|---|
| `CLA-591_scripts/glx.jsonl` (Odds API consensus + Pinnacle open/close ITT) | 1,674 team-games (1,656 with a blitz rank) | 2021-09 to 2024-01 |
| `CLA-131_scripts/bzf.jsonl` (opponent blitz/pressure twins, QB response) | joined | 2020–2026 |
| `CLA-591_scripts/legs_mv.jsonl` (walk-forward floors) | 638 QB passing-yard floors, 1,867 WR/TE reception floors, 1,359 WR/TE receiving-yard floors after one-row-per-player-market dedupe | 2022–2023 |
| `data/raw/nfl_games.csv` | final scores | 2020–2026 |
| 2026 ESPN play files + `qb_halves.jsonl` | 162 team-games (158 with a blitz rank), 395 sacks | 2026-10-22 to 12-26 |
| `CLA-221_scripts/legs221*.jsonl` | 266 placed Kalshi NFL legs | Dec 2026, pre-holdout |

## 2. What earlier briefs already settled

| Brief | Finding | Bearing here |
|---|---|---|
| CLA-131 [P] | Box-score blitz twin: DB QB-hit rate correlates 0.57 with PFF DB rush share; split-half persistence 0.32. 414 walk-forward tests: 1 better at 2 SE, 50 worse. | The twin is a weak proxy. Pre-game it is null. |
| CLA-221 [P] | Prototype and shadow feed `cla221.nfl05.v1`. Re-test on 2,944 floors rated 90%+: best t −1.94. The "high blitz + bad response" flag on placed legs is one game (NE at KC). | The placed-leg panel is one cluster. |
| FTN studies CoS-061 Track B, FBQ-374/521/827 [P] | Real blitz charting is null on mid-band legs. | Better data does not change the verdict. |
| CLA-591 [P] | Accuracy is priced at the open. An ITT drop ≥ 2.5 is a starter-change alarm (22/32). Open- and close-line pricing give the same Brier. Pinnacle `market_last_update` at the close has a median age of 9–10 min (2 of 1,674 over 20 min). | Steam = identity. This sets the staleness thresholds. |
| CLA-114 [P] | Kalshi lags ESPN injury news by 10–20 min. | Sets the news-lag window. |
| CLA-217/407 [P] | In-game NFL legs are the main failure mode of placed tickets. | In-game blocking. |

**New questions in this brief:** (a) does the market move *toward* the blitz signal between open and close, which would mean the open misprices it? (b) does steam combined with blitz predict legs? (c) does live blitz/pressure state at halftime help second-half or full-game floors? (d) do combined-blitz games produce more extreme totals?

## 3. Method

- **Terciles:** opponent `bz16r` (16-game DB-hit rank) and `prr` (all-hit rank) split at 1/3 and 2/3. The QB response `r_ypd` uses CLA-131's cut points: bad ≤ −0.342, good ≥ 0.127. The game-level blitz score is the mean of both teams' opponent `bz16r`, split at 0.408 / 0.592 as in CLA-131.
- **Steam bins:** team-level `mv = ITT_close − ITT_open`: down ≤ −1, up ≥ +1, otherwise flat. Totals use ±1.5.
- **Standard errors:** clustered by season-week for team-game means and by team-game for legs (all legs of one offence in one game form one cluster).
- **Walk-forward (pre-game legs):** leave-one-season-out over 2022 and 2023. Each cell's shift is fitted on the other season as Σ(y − p)/(n + 100). The test Brier is compared with the uncorrected `p`, using a paired, team-game-clustered SE. This is the same harness as CLA-591 P8.
- **Walk-forward (live):** train Oct 22 – Nov 30, 2026; test Dec 1–26. OLS of second-half passing yards on [1, H1 yards/100, H1 attempts/10, team spread/7, (total − 44)/7], plus variants that add H1 sacks, a high-blitz flag, or both with their interaction. A full-game rung K ∈ {150, 175, 200, 225, 250, 275} that is still open at halftime gets probability 1 − Φ((K − y1 − 0.5 − μ̂₂)/σ̂), with σ̂ taken from the training residuals. The halftime spread and total come from ESPN pickcenter, which may be a late or closing number [P CLA-592].

## 4. Results

### 4.1 Does the market price the blitz signal? [M] (Q4)

Each cell gives n, mean ± SE in points. `mv` is the open→close ITT move. Residuals are team points minus the close (or open) ITT.

| Opponent bz16 tercile | n | ITT move | pts − close ITT | pts − open ITT |
|---|---:|---:|---:|---:|
| all | 1,674 | −0.09 ± 0.03 | +0.04 ± 0.22 | −0.05 ± 0.23 |
| lo (blitz-light defence) | 571 | −0.12 ± 0.05 | +0.53 ± 0.35 | +0.40 ± 0.36 |
| mid | 529 | −0.17 ± 0.05 | −0.02 ± 0.39 | −0.20 ± 0.39 |
| hi (blitz-heavy defence) | 556 | 0.00 ± 0.04 | −0.36 ± 0.37 | −0.35 ± 0.37 |

| Opponent pressure (prr) tercile | n | ITT move | pts − close | pts − open |
|---|---:|---:|---:|---:|
| lo | 577 | −0.16 ± 0.04 | −0.07 ± 0.38 | −0.23 ± 0.39 |
| mid | 523 | +0.01 ± 0.05 | +0.03 ± 0.43 | +0.04 ± 0.45 |
| hi | 556 | −0.13 ± 0.04 | +0.20 ± 0.38 | +0.07 ± 0.39 |

| QB response (expected starter) | n | ITT move | pts − close | pts − open |
|---|---:|---:|---:|---:|
| bad | 425 | −0.11 ± 0.05 | +0.38 ± 0.44 | +0.28 ± 0.46 |
| mid | 527 | −0.05 ± 0.04 | −0.12 ± 0.38 | −0.17 ± 0.38 |
| good | 423 | −0.09 ± 0.05 | −0.26 ± 0.47 | −0.35 ± 0.48 |
| hi blitz × bad response | 149 | +0.08 ± 0.09 | +0.89 ± 0.69 | +0.96 ± 0.70 |

Reading:
- Against blitz-heavy defences the ITT moved **up** relative to blitz-light ones (+0.12 ± 0.06), and those offences then scored 0.36 points *under* the close. Lo minus hi against the close is +0.89 ± 0.51, or 1.75 SE. If the open had underpriced a real blitz penalty, the close would have moved *down*. The market moved the other way and the residual is within noise. Nothing here can be traded.
- The "bad blitz response" QBs beat the close (+0.38). The hi-blitz × bad-response interaction beats it by +0.89 ± 0.69. The sign is again **against** the mechanism, the same flip CLA-221 found on legs.
- These are 27 descriptive cells. The largest |t| is about 1.9 for a move cell and 1.75 for a residual contrast, which is about what chance produces.

### 4.2 Floor legs by blitz, pressure and steam [M] (Q6)

Each cell gives n, mean model p %, hit %, hit − p in pp ± team-game-clustered SE.

**QB passing-yard floors** (638; mean p 92.0, hit 92.6)

| Cell | n | p | hit | d ± se |
|---|---:|---:|---:|---:|
| opp bz lo | 219 | 92.0 | 90.9 | −1.1 ± 1.9 |
| opp bz mid | 200 | 91.9 | 95.5 | +3.6 ± 1.5 |
| opp bz hi | 219 | 91.9 | 91.8 | −0.2 ± 1.9 |
| hi bz × steam down | 24 | 91.8 | 83.3 | −8.5 ± 7.8 |
| hi bz × flat | 159 | 92.0 | 92.5 | +0.5 ± 2.1 |
| hi bz × steam up | 36 | 91.8 | 94.4 | +2.6 ± 3.9 |
| rest × steam down | 71 | 91.9 | 94.4 | +2.5 ± 2.7 |
| rest × steam up | 45 | 92.3 | 91.1 | −1.1 ± 4.3 |

**WR/TE reception floors** (1,867; p 89.4, hit 89.2): bz lo +0.3 ± 1.3, mid +0.1 ± 1.3, hi −0.9 ± 1.3. By pressure: lo +0.8, mid −0.9, hi −0.5, each ± 1.2–1.4. Steam cells: hi-bz down +2.1 ± 3.4, flat −1.7 ± 1.7, up +0.6 ± 2.6; rest down −2.6 ± 2.4, flat +1.5 ± 1.0, up −2.8 ± 2.7.

**WR/TE receiving-yard floors** (1,359; p 89.4, hit 91.0): bz lo +3.6 ± 1.2, mid +0.9 ± 1.4, hi +0.4 ± 1.4. Lo minus hi is 3.2 ± 1.8, or 1.7 SE. This is the same direction as CLA-131's uncorrected shadow lead on reception floors against high-pressure defences, and it again fails correction. Steam: hi-bz up +1.4 ± 3.1; rest up −1.4 ± 3.1.

Reading: no cell is outside about 2 SE after allowing for about 36 cells. The one sizeable negative, "QB floor against a blitz-heavy defence with the ITT dropping", is 24 legs at −8.5 ± 7.8. Those are the same games the starter-identity alarm already catches [P CLA-591], so no blitz-specific rule is needed.

**Calibration note:** the model `p` is already calibrated in aggregate on these floors (QB +0.7 ± 1.0; receptions −0.2 ± 0.8). Receiving yards are underconfident by 1.7 ± 0.8 pp, which is a model property and not a blitz effect. Any recalibration should be pooled, not per blitz cell.

### 4.3 Walk-forward recalibration [M] (Q7)

ΔBrier ×10⁻⁴ (positive = worse than uncorrected `p`), with paired team-game-clustered SE. Folds are 2022 → 2023 and 2023 → 2022.

| Leg group | N | Baseline Brier | bz | pr | steam | bz × steam |
|---|---:|---:|---:|---:|---:|---:|
| QB passing-yard floors | 638 | 0.0680 | +10.4 ± 3.9 | +8.8 ± 3.4 | +10.7 ± 3.5 | +5.6 ± 2.5 |
| WR/TE reception floors | 1,867 | 0.0960 | +0.3 ± 0.9 | +0.3 ± 1.1 | +1.8 ± 1.3 | −0.1 ± 2.0 |
| WR/TE receiving-yard floors | 1,359 | 0.0809 | −1.4 ± 2.9 | −0.2 ± 2.4 | +8.4 ± 4.3 | +5.2 ± 4.0 |

All 12 versions fail: none is better by even 1 SE. All four QB versions are worse by 2.2–3.1 SE, because the cell shifts fitted in one season reverse in the other. Steam-only recalibration is worse in all three groups, which matches CLA-591's "open vs close same Brier".

### 4.4 Tail-total boosters [M] (Q8)

830 games with both teams ranked. Close total = sum of both close ITTs. "lo10" means the total landed 10 or more under the close; "hi10" means 10 or more over.

| Game blitz tercile | n | total − close | lo10 % | hi10 % | mean total move |
|---|---:|---:|---:|---:|---:|
| all | 830 | +0.10 | 22.5 | 21.7 | −0.20 |
| lo | 282 | −0.43 | 24.5 | 19.1 | −0.32 |
| mid | 267 | +0.78 | 18.4 | 22.1 | −0.18 |
| hi | 281 | −0.02 | 24.6 | 23.8 | −0.08 |

Crossed with total steam (±1.5), the cells have n = 23–200. The largest departure is lo-blitz × total up: 34.8% lo10 on n = 23 (SE about 10 pp). The "hi blitz × steam down" cell (n = 44) is 25.0% / 22.7%, the same as baseline. **Blitz-heavy matchups do not make NFL totals more extreme in either direction.** Blitz does not belong in any NFL tail-total booster selector (the NHL NO Over 9.5 style booster logic is separate and untouched).

### 4.5 Live in-game state: halftime passing floors (2026) [M] (Q9–Q10)

The live table has 162 primary-passer team-games and 395 sacks. Mean second-half yards by first-half sacks: 0 sacks 103 yd (n 55), 1 sack 100 (n 47), 2 or more 116 (n 60). First-half yards fall as sacks rise (122 → 116 → 108). The sacked QBs throw *more* after halftime (16.2 vs 14.6 attempts) because their teams trail.

Fitted coefficients (training set; yards per unit):

| Variant | intercept | H1 yds/100 | H1 att/10 | spread/7 | (total−44)/7 | extra terms | σ̂ |
|---|---:|---:|---:|---:|---:|---|---:|
| base | 106.2 | −1.7 | −0.1 | −1.3 | +17.9 | — | 55 |
| + H1 sacks | 91.9 | −1.6 | +2.6 | −1.9 | +17.5 | +7.35 per sack | 55 |
| + hi-blitz flag | 106.4 | −1.6 | −0.1 | −1.4 | +17.9 | −0.5 | 55 |
| + both + interaction | 95.9 | −0.7 | +1.5 | −2.4 | +17.8 | sk +5.3, hi −8.0, sk×hi +5.1 | 55 |

Test: 40 team-games and 209 open full-game rungs.

| Variant | Brier | ΔBrier ×10⁻⁴ vs base (± clustered SE) | legs with p ≥ 0.85: n / mean p / hit |
|---|---:|---:|---|
| base | 0.1450 | — | 34 / 91.6 / 97.1 |
| + H1 sacks | 0.1487 | +37.2 ± 42.9 | 31 / 91.4 / 96.8 |
| + hi-blitz flag | 0.1448 | −2.2 ± 1.2 | 34 / 91.5 / 97.1 |
| + both | 0.1487 | +37.2 ± 40.6 | 31 / 91.5 / 96.8 |

Reading: there is essentially no carry-over from first-half yards (−1.7 yd per 100). The pre-game total does almost all the work (+17.9 yd per 7 points). First-half sacks point toward game script, not suppression. The blitz flag does nothing. **Under-pressure-at-half is not a live veto and not a live boost.** The base halftime model is underconfident at 85%+ (91.6 predicted vs 97.1 hit on 34 legs), but that sample is too small to act on and it is not a blitz finding.

### 4.6 Real placed Kalshi NFL legs (Dec 2026, pre-holdout) [M] (Q11)

266 placed legs, joined to CLA-221's as-of blitz buckets and timing labels:

- **In-game:** 51 legs, 35 hit (68.6%), at a mean ask of about 81.3c [A: count-weighted from the cell means]. In the high-blitz bucket, 23 receiving legs hit 69.6% against an 81.8c ask. Every in-game cell is a single game.
- **Pre-game player legs vs high-blitz opponents:** receiving 36 legs, 86.1% hit vs 89.7c; rushing 8/8 at 89.6c; TD 7/8 at 93.3c. All from one game each. QB pre-game against a high-blitz defence: 0 of 2.
- **Timing unknown:** 130 legs, mostly 96–100% hits. Pre-game legs total 85; 51 + 85 + 130 = 266.

These are one-game clusters, so they give no evidence for or against a blitz rule. The only robust lesson again concerns timing: **in-game NFL buys are the leak**, consistent with CLA-217/407.

## 5. Integration spec (shadow only)

### 5.1 Timing ladder for an NFL slate (PT)

| When | Action | Feed |
|---|---|---|
| Tue 7:00 AM (≈ 15:00Z) | Record **open** ITT per team: latest Odds API featured snapshot 2–8 days before kickoff, consensus median and Pinnacle. Build blitz rows from the previous week's box scores (`asof_utc` = Tue). | Odds API `/odds` (h2h, spreads, totals); nflverse weekly |
| Wed–Sat | Poll featured lines every 60 min. Log `itt_move` and `steam_flag`. No action unless the alarm fires. | Odds API |
| Game day, T − 6 h → T − 90 min | Poll featured lines every **5 min**. Poll ESPN injuries/inactives every 5 min. Re-run the gate on each candidate leg at every poll. | Odds API (5M plan), ESPN |
| T − 90 min (inactives) | Confirm starters. Clear or keep HOLDs. This is the earliest placement time for NFL QB and receiving legs on any team that ever had a steam alarm that week. | ESPN |
| T − 90 → T − 5 min | Placement window. After any confirmed starter change, wait out the **Kalshi lag (20 min)** before trusting a Kalshi ask on that team's legs. | — |
| T ≥ kickoff | **BLOCK** all NFL player legs (no in-play buys). Live state is logged for post-mortem only. | ESPN play-by-play |

**Odds API credit arithmetic [A, from `research/FREE_ODDS_SOURCES.md:225-243`; not verified against a live key].** Featured odds cost markets × regions per call, and up to ten named books count as one region. One all-events NFL call with 3 markets is 3 credits. Game-day polling every 5 min for 6 h is 72 × 3 = 216 credits per slate day, and the hourly Wed–Sat polling adds about 4 × 24 × 3 = 288. NFL player props are per-event: 4 markets × 16 events = 64 credits per poll; every 15 min for 6 h is about 1,500 credits. A full NFL week is about 2,000–2,500 credits, about 0.05% of the 5M plan's 5,000,000. Credits do not constrain this. The constraint is the 30 calls/s burst cap, which needs backoff.

### 5.2 Staleness checks (all HOLD on failure)

| Check | Threshold | Basis |
|---|---|---|
| Our latest line snapshot age at decision | ≤ 10 min | 5-min polling + one missed poll [A] |
| Pinnacle `market_last_update` age | ≤ 20 min | 2 of 1,674 closes exceeded it [P CLA-591] |
| Blitz row age (built after the team's previous game) | ≤ 8 days; logged only, since the blitz term is not a price input | — |
| Starter confirmation age | ≤ 90 min before decision | Inactives at T − 90 [A] |
| Starter change inside the Kalshi lag | HOLD for 20 min after an ESPN change | Kalshi lags ESPN 10–20 min [P CLA-114] |
| Open snapshot window | 2–8 days before kickoff; else `itt_open = null` and no steam flag | [P CLA-591] |
| Rescheduled event | take kickoff from the latest row | [P CLA-591 trap] |

### 5.3 Gate table (actions are shadow labels; nothing changes `p`)

| Condition | Legs affected | Action |
|---|---|---|
| `mins_to_kick ≤ 0` | all NFL player and game legs | **BLOCK** |
| YES `*PROT` leg with ask < 0.96 | that leg | **BLOCK** (standing rule) |
| line snapshot missing, > 10 min old, or book update > 20 min old | all legs of that game | **HOLD** |
| `itt_move ≤ −2.5` and starter not confirmed | team's QB passing, receiving, rushing, TD legs | **HOLD** |
| `itt_move ≤ −2.5`, starter confirmed | same | **WATCH** (log; allow) |
| `−2.5 < itt_move ≤ −1.5` | same | **WATCH** |
| starter change confirmed < 20 min ago | same | **HOLD** |
| opponent blitz bucket hi / lo; QB response bad / good | any | **log only**: `p_used = p_leg` |
| first-half sacks, live pressure | any | **log only** (post-mortem) |

**Pseudocode** (the full prototype is `cla595_blitz_live_gate.py`):

```
for leg in nfl_candidates:
    ls = line_state(open = latest snapshot 2-8 d out, now = latest <= now)
    act = PASS
    if mins_to_kick <= 0:                          act = max(act, BLOCK)   # no in-play
    if leg.yes and leg.prot and leg.ask < 0.96:    act = max(act, BLOCK)
    if ls.age > 10 or ls.book_age > 20:            act = max(act, HOLD)
    if leg.market in PASSING_GAME:
        if ls.move <= -2.5 and not starter_confirmed: act = max(act, HOLD)
        elif ls.move <= -1.5:                         act = max(act, WATCH)
        if starter_changed and starter_age < 20:      act = max(act, HOLD)
    write shadow_row(leg, ls, blitz_fields, p_used = leg.p_leg, act)
```

### 5.4 Shadow-output schema `cla595.nfl05.live.v1` (one JSONL row per candidate leg per decision)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla595.nfl05.live.v1` |
| `decided_utc` | ISO | decision time (poll time) |
| `ticker`, `side`, `market`, `prot` | str/bool | Kalshi leg identity |
| `game_id`, `team` | str | join keys (nflverse spelling; map `JAC↔JAX`, `LAR↔LA`, `WSH↔WAS`) |
| `p_leg`, `p_used`, `ask` | float | incoming probability; `p_used == p_leg` always; ask at decision |
| `mins_to_kick` | float | negative means in-game |
| `opp_bz16r`, `opp_prr`, `qb_r_ypd`, `blitz_bucket` | float/str | descriptors from `bzf.jsonl` logic |
| `itt_open`, `itt_now`, `itt_move`, `steam_flag` | float/str | `none`/`watch`/`alarm` |
| `line_snapshot_age_min`, `book_update_age_min`, `blitz_asof_age_days` | float | staleness |
| `starter_confirmed`, `starter_age_min` | bool/float | identity |
| `action`, `reasons[]` | str/list | PASS / WATCH / HOLD / BLOCK and why |

Post-game fields to append at grading time: `y` (0/1), `void` (bool), `realized_stat`, `h1_sacks`, `h2_pass_yds`. These let the post-mortem check whether any HOLD would have saved a ticket.

## 6. Impact on winning each kind of leg

| Leg type | Effect of this brief | Rule |
|---|---|---|
| **Protected star floors** (`*PROT YES` QB/WR/TE) | Blitz bucket gives no lift or cut, pre-game or live. Steam alarm protects against starter-change voids and misses. | Keep the 96c floor. Run the HOLD on unconfirmed alarms. Place after inactives for any team with an alarm that week. |
| **Right-tail breakouts** | Nothing here selects ceilings. Ceilings were 95.8–96.7% in every blitz bucket in CLA-131 [P]. | No blitz-driven ceilings. Keep "switch player, not tighter rung" when a safer ceiling rung is capped. |
| **Independent extreme tail-total / spread boosters** | Game blitz tercile does not move ±10-point total tails (§4.4). | Do not add blitz to NFL booster filters. NFL boosters stay vetted on their own evidence. |
| **Dabble 16-leg accuracy** | No blitz selection value. The in-game ban and the identity HOLD apply to Dabble NFL legs as well (Blaine places Dabble himself, so the gate output is advisory). | A Dabble NFL leg flagged HOLD is swapped for the next-safest leg, keeping exactly 16 legs. |
| **Combo multiplier efficiency** | A void on a starter change wastes multiplier [P source-status line in MEMORY]. Blitz gives no reason to add or drop a leg. | Spend legs on 96c+ `*PROT` floors. Do not spend a slot on a blitz-justified leg. |
| **Pre-bet audit** | Adds staleness and identity checks to the immutable pre-bet snapshot. | Store the shadow row next to the snapshot. |
| **Post-mortem** | Logs `h1_sacks` and the blitz bucket to attribute misses. Expect about 0 attributable misses, given the nulls above. | Count misses whose `action` was HOLD or WATCH; a HOLD that would have saved 3+ tickets in 4 weeks re-opens the identity rule (not the blitz rule). |

**Cross-sport analogues (spec only; untested here):** the same identity-alarm pattern applies to NHL starting goalies (CLA-110: goalie confirmation around 2:30 PM PT), MLB openers and probable-pitcher scratches, and NBA or NCAAB star scratches (`ESPN tier predicts voids`, MEMORY). Blitz has no direct analogue in those sports. NCAAB legs stay off live tickets.

## 7. Promotion and kill criteria

- **The blitz term as a price input is closed.** Re-opening it needs a new data source: real per-dropback blitz charting from FTN or participation data, readable in-runner. It would also need a pre-registered single test on an untouched season with forward t ≥ 3.0 on ΔBrier, and at least 7,600 legs per bucket by CLA-221's power arithmetic. This dataset gets nowhere near that.
- **Gate guards (in-game BLOCK, staleness HOLD, steam identity HOLD):** promote to the live pre-placement gate only after Blaine reviews them. First paper-test for 4 NFL weeks in shadow and count every HOLD/BLOCK against outcomes. Required for promotion: HOLD-flagged legs hit at least 5 pp below PASS legs at forward t ≥ 3.0, **or** zero false HOLDs on starters confirmed in time. If neither holds after 4 weeks, keep only the in-game BLOCK, which already has real-ticket support.
- **Multiple-testing ledger entries for this brief:** 15 walk-forward versions (12 in §4.3 + 3 in §4.5), 0 passed. About 75 descriptive cells (§4.1 27, §4.2 36, §4.4 12), largest |t| ≈ 1.9. The untouched holdout (Dec 27, 2026 onward) was not opened.

## 8. Maya's red-team on this brief

1. **Leakage:** the receiver model uses the *closing* spread and total, so steam is partly inside `p` already. That biases the steam cells toward null for receivers. QB legs use a line-agnostic model and are also null, so the conclusion stands. The halftime spread and total come from ESPN pickcenter and may be a closing number. That would favour the model, and it is still null for the blitz terms.
2. **Proxy quality:** the box-score blitz twin correlates only 0.57 with charted DB rush share [P CLA-131]. A real effect could be attenuated. But the four FTN-based studies [P] were null too, and the market residual (§4.1) has the wrong sign.
3. **Multiple testing:** about 90 looks in all. The two near-2-SE contrasts (§4.1 residual, §4.2 receiving yards) are what chance predicts. Neither survives a Bonferroni bar (|t| ≈ 3.3).
4. **Sample illusions:** every placed-leg blitz cell is one game. The −8.5 pp "hi blitz × steam down" QB cell is 24 legs and overlaps the starter-change channel.
5. **Join traps fixed:** the home-team opponent key (documented in the README) and season-week clustering, so one week's slate does not count as independent. Odds API spread sign follows CLA-591.
6. **What could still be wrong:** the 2026 live sample is small (40 test team-games). Sack attribution uses the passer's short name from play text, so a two-QB game can misattribute sacks; only primary passers are kept.

## 9. Reproduction

All programs are in `CLA-595_scripts/README.md` (Q1–Q11), run with inline `jq` and absolute paths. Inputs are sibling extracts (CLA-081, CLA-131, CLA-221, CLA-591, CLA-592) and `data/raw/nfl_games.csv`, plus 81 explicit 2026 ESPN grading files. Outputs: `sc.jsonl`, `gb.jsonl`, `lb.jsonl`, `sk_halves.jsonl`, `live26.jsonl`. The prototype `cla595_blitz_live_gate.py` (stdlib, CLI `--legs --lines --blitz --starters --now --out`) has **not been executed**. Its first run should be against fixtures built from `live26.jsonl` and `glx.jsonl`, with the thresholds in §5.2.
