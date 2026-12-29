# CLA-625: Live and Sharp-Market Integration, Bench-Depth Minutes Stability (catalog NCAAB-03, NBA twin)

Chief Quant / Pre-Live Auditor (Claude) · written 2026-12-28, 05:37 to about 06:05 AM PT · **research, spec and shadow prototype only**

No bets, RFQs, production edits, daemon restarts or commits. I opened no SQLite database or `-wal`/`-shm` file and ran no recursive scan of `data/`. I opened no outcome for a game on or after 2026-12-27; the newest graded outcome used is 2026-12-26 (one forward-day file), and all panel tests stop at 2026-12-25. `python3` ran in this session, so every number below comes from executed scripts in `CLA-625_scripts/`. The shadow gate passed its self-test (11 cases) and was replayed on the Dec 25 slate.

---

## Executive summary

1. **Sharp/Kalshi steam carries no minutes-stability signal.** After a 2c+ move, the last Kalshi mid stays calibrated for volatile starters, deep rotations and 30+ minute players (36 cells, 12,154 graded NBA legs, 109 games, Dec 3–25). DraftKings spread and total moves don't interact with any bench or minutes flag either. **Rule: re-quote after news or steam and use the new mid. Never shift p for bench state.**
2. **The volatile-minutes starter NO flag (start share ≥ 0.5, last-10 minutes SD ≥ 6.0) is really a quiet-book effect.** Overall it runs −5.5 ± 1.7 pp against the last mid (665 legs, 89 games). Where the book stayed flat it is −7.2 ± 1.9; with no teammate Out, −7.5 ± 2.5. When the mid had already moved 2c+, flagged legs hit 93% (+6.7 ± 3.0, 60 legs). Its misses are minutes surges: 36% came with +6 minutes over the window, against 17% for stable starters. It is worse than unflagged legs on 13 of 16 dates, but it shrinks forward (train −7.8, test −3.6 ± 2.2) and the walk-forward Brier t is 0.3. **Shadow only.** NO ceilings are already banned on Kalshi, so this is a Dabble "Less" and audit flag.
3. **One new lead, from injury news: bench "next man up" YES floors.** When rotation teammates with 20+ combined minutes are ruled Out, bench players (start share < 0.5) on YES legs priced 80c+ hit **80.3% against an 86.5% mid (−6.2 ± 3.1, 193 legs, 59 games)**, even though they do get +3.1 minutes. The sign is negative in both date halves, in all four stat markets, and when the Out was known 6+ hours before the quote (−8.6). The mid moves only +0.8c. Starters in the same games are +1.7 ± 1.2. This fits CLA-602 and CLA-609: vacated minutes are not vacated production. It does **not** hold on placed tickets (32 of 34, +4.0 ± 4.1), and the walk-forward t is 1.36. **Shadow down-rank only.**
4. **In-game state: no "minutes budget" at halftime.** Second-half minutes follow first-half minutes (coefficient +0.57), not the remaining budget (`pmm − H1` would imply −1). A budget-style re-price is far worse than the CLA-609 simple re-price (paired t −3.5 YES, −5.3 NO). A fitted-minutes re-price ties it out of sample (t 1.1 / 0.4). Halftime NO re-prices at 90%+ run about 2 pp hot (95.2 vs 97.5 test). The volatile-starter NO effect persists at halftime (−4.4 ± 2.3).
5. **Gates that need no promotion:** re-quote when an Out stamp is newer than the quote; wait 20 minutes after the stamp; skip quotes wider than 5c; refresh injury snapshots older than 20 minutes; block YES for any listed own status. One staleness gap in code: `prewarm_pool.py:576-577,615` accepts sharp **prop** caches up to **720 minutes** old, against 20 for game lines.
6. **Nothing here reaches Holm significance** (about 240 looks; the best pre-registered cell has |z| 3.7). Every research flag carries `p_shift = 0` and `stake_delta_usd = 0`.

---

## 1. Scope, data and constraints

| Item | Value |
|---|---|
| Catalog row | NCAAB-03 "Bench-depth minutes stability" (`research/discovery/niche_micro_stats_catalog.md:88`). Its NBA twin was validated in CLA-161 and turned into rules in CLA-346. Kalshi player legs exist only for NBA in this archive, so NBA carries the live/sharp work. NCAAB is covered on game lines only (§9). **No NCAAB leg goes on a live ticket** |
| Graded legs | 12,154 tracked NBA player legs (points, rebounds, assists, threes), Dec 3–25, 109 games. CLA-161 common filter: panel source, team state present, ≥ 5 window games, quote width < 5c, graded. The panel ask equals the last tracker ask on **12,154 of 12,154** |
| Player and team state | CLA-161 `nba_legs161.jsonl` (team `post` state from the last game before the slate, start share `psr`, minutes mean `pmm` and SD `pmsd`, last 10 appearances) and CLA-346 `legs346.jsonl` (same rows in the same order, plus realised minutes `rmin`, margin `rmar`, start `rst`). The alignment check found 0 mismatches |
| Kalshi quotes | CLA-114 `ft.jsonl`: last pre-tip quote (`ml`, `al`, width, time), the first quote inside T−6h (`me`), the quote at T−90m, the tracker's own injury label and projected minutes `pmn` |
| Injury news | CLA-114 `ev.jsonl`: ESPN status events with item stamps, Nov 25–Dec 26. Kept: Out, prior-10 minutes `b10` ≥ 20, realised minutes 0, stamped before tip. `vm` is the sum of `b10` over Out teammates |
| Sharp lines | CLA-113 `games_nba.jsonl`: DraftKings open and close total and spread, oriented to the player's team (home taken from the tracker's `AWAY@HOME`) |
| Live state | CLA-033 `pq_2026_27.jsonl` (per-quarter points, substitution in/out times) and ESPN line scores in `data/raw/nba_v2/summary/*.json` (344 games). First-half minutes come from substitutions, starting from the starter flag. **Validation: the full-game reconstruction is within 2 minutes of the box on 98.6% of 1,034 player-games (MAE 0.31 min)** |
| *PROT legs | 351 graded *PROT YES legs, Dec 21–25 (CLA-147 via CLA-161). Price = ask. Clustered by slate and team because these rows have no game id |
| Placed / Dabble | CLA-250 `legs250_joined.jsonl` (placed, prot, fwd26 sources, unique by ticker and side) and CLA-161 `dabble_nba161.jsonl` (476 graded Dabble NBA legs) |
| The Odds API "5M" feed | Not readable in this archive at 5-minute resolution. Earlier briefs (CLA-114, CLA-609) report featured lines every 30–60 minutes and props only at the close, so **sharp-book prop latency cannot be measured from disk**. DraftKings game-line open/close is the only sharp input tested. Live code: `prewarm_pool.py:591` polls `h2h,spreads,totals`; prop caches come from files up to 720 minutes old (`:577`, `:615`) |
| Holdout | Dec 27+ sealed and not opened |

Notation: "residual" is hit rate minus mean price, in percentage points (pp). SE is game-clustered.

---

## 2. What earlier briefs settled (not re-derived)

- **CLA-160 / CLA-161:** team bench volatility barely persists (r = 0.09 NBA, 0.12 NCAAB). About 530 slope tests are null, and no team bench arm beats the Kalshi mid on walk-forward Brier. The "bench depth protects minutes floors" result was a biased minutes reference.
- **CLA-161 / CLA-251 / CLA-346:** the volatile-starter NO flag holds on the tracker panel (12 of 12 walk-forward dates) and is neutral on placed tickets once joined by `player_id`. It rescued no placed ticket. Minutes SD does not sort YES floors. A star's short night follows the closing spread, not his minutes SD.
- **CLA-250:** the deep-bench star-floor flag (competitive bench share ≥ 0.38, 30+ minutes, YES ≥ 90c) ran −12.7 ± 4.2 on the panel, went 10 of 11 on Dec 26, and is clustered on three teams.
- **CLA-113 / CLA-114 / CLA-602 / CLA-609:** game-line moves pass through one-for-one to game tails, not to NBA props. Kalshi reprices teammates 10–20 minutes after the ESPN stamp. Vacated rebounds are not inherited, and vacated self-created shots go to creators, not to finishers.

This brief asks: **does bench depth or minutes stability change how news, steam or in-game state should move a leg?**

---

## 3. Baseline (P0)

| Cell | n (games) | hit | price | resid ± SE |
|---|---|---:|---:|---:|
| Volatile starter (VS), NO, ask ≥ 0.80, vs last mid | 665 (89) | 82.9 | 88.3 | **−5.5 ± 1.7** |
| same, vs ask | 665 (89) | 82.9 | 89.2 | −6.3 ± 1.7 |
| Not VS, NO, ask ≥ 0.80 | 4,790 (109) | 88.8 | 88.4 | +0.4 ± 0.6 |
| Deep rotation (team mean 10+ minute players ≥ 9.6), YES, ask ≥ 0.90 | 413 (71) | 88.9 | 91.5 | −2.6 ± 1.7 |
| Not deep, YES, ask ≥ 0.90 | 598 (94) | 93.6 | 91.8 | +1.9 ± 1.2 |

This reproduces CLA-161 (−5.7 ± 1.6 on 532 legs; my filter adds legs that have tracker quotes). The deep-rotation YES 90c+ cell is the CLA-161 lead at a weaker −2.6.

The tracker's projected minutes (`pmn`) did **not** change by 2 or more minutes between the first T−6h quote and the last quote on any of the 10,692 legs at mid ≥ 0.70 that carry both values. So the tracker produces no internal minutes-news signal, as CLA-114 found. Realised minutes average 5.2–5.5 below `pmn`, because DNPs are included and `pmn` is a projection, not a mean.

---

## 4. Steam × minutes stability

### 4.1 Kalshi mid moves, first T−6h quote to last pre-tip quote (P1; 36 cells, mid ≥ 0.70)

| Side · flag | down 2c+ (n, resid) | flat (n, resid) | up 2c+ (n, resid) |
|---|---|---|---|
| NO · VS | 36, +5.0 ± 5.8 | **746, −5.2 ± 1.9** | 60, +5.4 ± 3.7 |
| NO · not VS | 236, +2.4 ± 2.3 | 5,252, +0.9 ± 0.6 | 528, +1.3 ± 1.7 |
| YES · VS | — | 406, +1.3 ± 2.0 | 35, −8.4 ± 8.9 |
| YES · deep rotation | 82, +8.9 ± 3.6 | 1,380, −0.4 ± 1.3 | 93, −2.5 ± 6.7 |
| NO · 30+ min player | 83, +9.2 ± 3.7 | 2,625, +0.4 ± 0.9 | 237, −0.8 ± 2.7 |

- Moved mids are calibrated in every flag group. The stale early mid is off by about the size of the move (for example NO not-VS up2: +4.8 vs early, +1.3 vs last).
- Two moved cells reach |z| 2.5 (deep-rotation YES dn2 and star NO dn2). Both are "the move was too large", in opposite directions. Out of 36 cells that is the noise rate.
- **The VS NO effect lives entirely in flat books.** When the mid moved 2c+ in either direction, flagged NO legs hit at or above the mid. So the flag marks legs where no information arrived and the book anchored on the window mean.

### 4.2 DraftKings spread and total (P2; 24 cells at mid ≥ 0.80)

- No minutes-stability flag interacts with spread level, spread move ≥ 1.5 or total move ≥ 2. VS NO is −5.0 to −7.9 in every cell: it is not a spread proxy.
- The blowout minutes mechanism is real but small and already priced. With |closing spread| ≥ 10, starters lose about 1.1–1.4 minutes on their window mean, and the share of 8+ minute short nights rises from 7.6–9.5% to 12–15%. Bench players are unaffected (+0.3). 30+ minute YES legs at |spread| ≥ 10: +0.8 ± 2.9.

**Verdict:** steam × bench depth and steam × minutes stability are null. The bench feed adds nothing to steam handling.

---

## 5. Injury news × bench depth

### 5.1 Who absorbs vacated minutes (P3 mechanism; realised minutes minus window mean, player-games)

Depth terciles by team mean 10+ minute count: shallow < 9.0 ≤ mid < 9.6 ≤ deep.

| Role · depth | no Out | 20–40 vacated | 40–60 | 60+ |
|---|---|---|---|---|
| starter · shallow | −1.6 ± 0.6 (98) | +1.3 ± 0.7 (64) | — | −0.1 ± 0.7 (29) |
| starter · deep | +0.6 ± 0.4 (178) | +0.5 ± 0.7 (84) | +2.0 ± 1.4 (18) | +2.9 ± 1.3 (10) |
| bench · deep | +0.8 ± 0.7 (83) | **+3.1 ± 0.7 (44)** | +3.2 ± 1.4 (12) | **+8.5 ± 1.8 (10)** |
| bench · shallow | −0.3 ± 1.1 (44) | −1.2 ± 1.3 (23) | — | +2.2 ± 1.0 (12) |

The expected direction holds: deep rotations hand vacated minutes to bench players, while shallow rotations push them into starters at 20–40 vacated minutes. The sizes are small, and cells beyond 40 vacated minutes have only 10–30 player-games.

### 5.2 Is it priced? (P3 price, 38 cells)

- The **pre-signed** test was set before viewing: shallow-team starters with 40+ vacated minutes should beat YES and lose NO. Result: 0.0 ± 2.5 signed residual (354 legs, 8 games). **Priced.** The deep-team starter mirror is −3.0 ± 4.4.
- Every starter cell lies within ±2 SE apart from one: mid-depth starter NO at 40+ vacated, +5.2 ± 2.2. That is one of 38, at the noise rate.

### 5.3 Lead: bench "next man up" YES floors (P9; pooled after viewing the P3 bench cells)

The P3 bench YES cells were negative in 5 of 6 Out buckets, so I pooled them. **This pooling was done after looking, and the cell counts as post hoc.**

| Bench YES, mid ≥ 0.80 | n (games) | hit | mid | resid ± SE | realised Δmin | mid move T−6h→last |
|---|---|---:|---:|---:|---:|---:|
| no teammate Out | 230 (73) | 88.7 | 85.9 | +2.8 ± 2.5 | −7.1 | 0.0c |
| **vacated ≥ 20** | **193 (59)** | **80.3** | **86.5** | **−6.2 ± 3.1** | **+3.1** | +0.8c |
| · Dec 3–14 / Dec 15–25 | 101 / 92 | 82.2 / 78.3 | | −4.4 ± 3.9 / −8.2 ± 4.7 | | |
| · Out known ≥ 6 h before the quote | 102 (34) | 77.5 | 86.1 | −8.6 ± 4.9 | | |
| · mid flat / moved up 2c+ | 155 / 29 | | | −5.8 ± 3.4 / −0.6 ± 6.1 | | |
| · points / rebounds / assists / threes | 36 / 84 / 29 / 44 | | | −8.6 / −5.3 / −9.1 / −3.9 | | |
| control: starters, vacated ≥ 20 | 812 (66) | 89.4 | 87.7 | +1.7 ± 1.2 | | |
| mirror: bench NO, vacated ≥ 20 | 512 (63) | 88.1 | 89.1 | −1.0 ± 1.7 | | |

Reading:
- Bench players get the minutes (+3.1) but not the production. The book already put them on higher-probability rungs by T−6h. Where it moved again (29 legs) the residual vanishes.
- **The mirror does not hold.** Bench NO ceilings in the same games are calibrated. So this is not a clean "the mean is too high" story. It looks more like YES floors on newly elevated bench players carry fat downside tails: role uncertainty, and blowout-or-closeout minutes that come without usage.
- Walk-forward (fit Dec 3–14, shrink n/(n+100), apply Dec 15–25): shift −2.2 pp, per-game Brier t = **1.36**.
- **Placed tickets disagree.** Placed bench YES 80c+ legs with 20+ vacated minutes went **32 of 34 (94.1% vs 90.1 ask, +4.0 ± 4.1)**. *PROT bench YES with 20+ vacated went 12 of 18 (−22 ± 12, 9 clusters). Dabble "More" on bench players with 20+ vacated went 3 of 7. Tickets have been choosing well within this cell, or the cell is noise. **Shadow down-rank only, no veto** (per the CLA-161 trap: check the placed ledger before proposing a veto).

### 5.4 News after the quote

187 NO 80c+ legs had a teammate Out stamped after their last tracker quote: VS −5.4 ± 8.3 (18), non-VS +1.2 ± 2.2 (169). As in CLA-609, the operational rule concerns the quote, not the probability. **A quote older than the newest relevant injury stamp is stale and must be refreshed.**

---

## 6. The volatile-starter NO flag × news, steam and timing (P4, P10)

| Split (NO, ask ≥ 0.80) | VS: n, resid ± SE | not VS: n, resid ± SE |
|---|---|---|
| no teammate Out | 391, **−7.5 ± 2.5** | 3,091, +0.7 ± 0.7 |
| teammate Out | 274, −2.6 ± 2.4 | 1,699, −0.2 ± 0.9 |
| flat mid (\|move\| < 2c) | 588, **−7.2 ± 1.9** | 4,108, +0.8 ± 0.6 |
| mid moved 2c+ | 60, **+6.7 ± 3.0** | 513, −1.6 ± 1.8 |
| last quote ≤ 60 min before tip | 455, −6.6 ± 1.9 | 3,296, +0.5 ± 0.6 |
| last quote > 120 min before tip | 115, −2.5 ± 3.7 | 805, −1.1 ± 1.3 |
| own status listed (any) | 41, −9.8 ± 6.9 | 71, +6.2 ± 2.5 |
| \|close spread\| ≥ 10 / < 10 | 74, −7.1 ± 5.8 / 472, −4.2 ± 1.9 | |
| **Dec 3–14 / Dec 15–25** | 293, −7.8 ± 2.6 / 372, **−3.6 ± 2.2** | |
| Dec 15–25, flat mid and no Out | 208, −5.8 ± 3.2 | |

- **Mechanism:** 32 of 89 flagged misses (36%) came with realised minutes at least 6 over the window mean. For stable starters the share is 17%. The risk on a volatile starter's NO ceiling is a minutes surge, and the window mean anchors the price.
- **News and steam make the flag weaker, not stronger.** When news arrives (a teammate Out, a mid move), the market re-centres on the new minutes and the flagged legs come home. The flag captures what the book misses when *nothing* happens.
- **Forward decay:** the test half is −3.6 ± 2.2 against −7.8 in the train half. A −5.8 pp walk-forward shift gives a per-game Brier t of **0.3**. Excluding news and moved legs does not help (t 0.39–0.48). The flag is a real ranking signal but too small to be a probability input.
- **Placed tickets** (CLA-251/346): neutral. NO player ceilings are banned on Kalshi anyway. Its use is Dabble "Less" avoidance and post-mortem attribution.

---

## 7. Live in-game state

### 7.1 Second-half minutes (P8; 1,028 player-games, fit Dec 3–14 = 564, test Dec 15–25 = 464)

OLS of second-half minutes on first-half minutes, window mean and a blowout flag (|H1 margin| ≥ 15):

`H2min = 0.04 + 0.573·H1min + 0.219·pmm − 0.78·blow15 − 0.20·blow15·starter`

| Predictor of H2 minutes (test) | MAE (min) |
|---|---:|
| fitted (above) | **3.36** |
| mirror: H2 = H1 | 3.51 |
| half of the window mean | 3.59 |
| budget: H2 = pmm − H1 | **4.50** |

First-half minutes **persist**. A player who logged heavy first-half minutes is playing a bigger role tonight; he has not used up a fixed budget. A blowout at the half costs starters about 1 minute of the second half.

### 7.2 Halftime re-price of points legs (P5, P8b; 2,250 legs, L10 points history from CLA-033 play text, which matches the box 89.6% of the time)

| Arm | YES Brier | NO Brier | paired t vs simple |
|---|---:|---:|---:|
| simple (CLA-609: H2 mean = 0.5·L10, SD/√2) | 0.169 | 0.093 | — |
| minutes-budget (H2 min = pmm − H1) | 0.185 | 0.104 | **−3.46 / −5.29** |
| fitted H2 minutes, walk-forward test | 0.186 vs 0.189 | 0.094 vs 0.095 | +1.12 / +0.40 |

- The budget arm fails hardest exactly where it matters: NO legs with first-half minutes 4+ under pace are re-rated 89.6% but hit 97% (simple: 96.7%).
- At the top, the simple re-price runs hot on NO: 90%+ bucket 95.2 hit vs 97.4 rated (−2.2 ± 0.8 all dates; −2.3 ± 1.3 test). CLA-615 saw the same on NHL live NO ceilings (1.6 pp short). **Proposed live haircut: −2 pp on halftime NO re-prices at 90%+** (shadow).
- VS NO legs re-priced 80%+ at halftime: 90.4% vs 94.8% (−4.4 ± 2.3, 156 legs). The pre-game flag persists in-game.
- Deep-rotation YES legs re-priced 80%+: 82.6% vs 89.3% (−6.7 ± 3.5, 109). This echoes the pre-game deep-rotation YES 90c+ cell, so it is not independent.
- **Live rule:** no minutes-budget term. If a minutes term is used at all, it is the fitted persistence model. It ties the simple model, so the simple model stays the reference. Cash-out stays locked OFF; these numbers are for a live research monitor only.

---

## 8. *PROT legs (P11)

351 *PROT YES legs, Dec 21–25 (55 slate-team clusters): 85.2% vs 88.9 ask (−3.7 ± 2.4). VS players −7.0 ± 4.1 (43). Bench players −5.9 ± 6.1 (57). Deep rotation −2.7 ± 3.7 (161). Bench with 20+ vacated (placed-file join): 12 of 18.

The dominant *PROT cost is still pricing below 96c (CLA-296/424), not bench state. None of these cells is large enough to act on.

---

## 9. NCAAB game lines (P12; research only, no live NCAAB)

9,684 real Kalshi NCAAB total and spread legs (CLA-161 `ncaab_legs161`) were joined to DraftKings open and close (CLA-113). Volatile bench = top tercile of non-blowout bench-minute SD (≥ 13.5).

| Market · DK move | volatile bench | other |
|---|---|---|
| total · \|move\| ≥ 3 | +3.3 ± 2.5 (307) | +0.5 ± 1.9 (713) |
| total · \|move\| < 3 | −2.0 ± 1.9 (828) | −0.5 ± 1.2 (1,539) |
| spread · \|move\| ≥ 3 | −1.4 ± 2.6 (258) | −1.2 ± 1.5 (633) |
| spread · \|move\| < 3 | +1.9 ± 1.2 (760) | −0.5 ± 0.9 (1,477) |

All eight cells have |z| ≤ 1.5: null. This repeats CLA-160/161. NCAAB bench stability has no role in tail-total or alt-spread boosters, and NCAAB stays off live tickets.

---

## 10. Impact by leg family

| Family | What this topic does | Action |
|---|---|---|
| **Protected star floors (*PROT YES)** | No steam or news interaction. Deep-rotation YES 90c+ is −2.6 ± 1.7 pre-game and −6.7 at halftime, overlapping CLA-250's flag | Keep the mid as p_leg. `S3_DEEP_ROTATION_YES90_WATCH` is logged only. If the safer rung on a player is at its exposure cap, **switch to a different player**, never a tighter rung |
| **Right-tail breakouts** | Bench players inherit minutes (+3 to +8.5 in deep rotations) but their YES floors underperform (−6.2 pp) | Do not pick a bench "next man up" as a breakout leg on the strength of an Out. `S2` down-ranks in shadow |
| **Player NO ceilings** | VS NO −5.5 pp, concentrated in quiet books | Already banned on Kalshi. Audit flag `S1` |
| **Independent extreme tail-total / spread boosters** | NBA: blowout minutes are priced. NCAAB: bench volatility × DK move is null | No bench input. Re-price boosters at the latest sharp total (20-minute cache, `prewarm_pool.py:576`) |
| **Dabble 16-leg slips** | Dabble lines sit near the mean. VS "Less" went 32 of 46 (+5.7 ± 7.5); bench "More" with 20+ vacated went 3 of 7 | Shadow ranking for Blaine's manual build: avoid "Less" on `S1` players and "More" on `S2` players when alternatives exist. Always exactly 16 legs. On NHL slates wait for goalie and injury reports around 2:30 PM PT |
| **Combo multiplier efficiency** | Teammates' minutes co-move (ρ 0.19, CLA-346), but legs at 85c+ are independent. An Out makes bench-plus-starter pairs from one team share one shock | Keep the per-game cap. Don't pair two `S2` bench players from one team |
| **Pre-bet audit** | Hard gates G0–G3 (§11.2) do the real work | Add `vm`, `n_out`, `news_after_quote`, `vs`, `starter`, `mid_move_6h`, `injury_snapshot_age_min` and `sharp_prop_age_min` to the immutable pre-bet snapshot |
| **Post-mortem** | Miss causes: minutes surge (VS NO), role-without-usage (S2), blowout minutes | Record realised minutes against the window and H1 minutes for every graded leg |

Stakes: no change. Every shadow row carries `stake_delta_usd = 0.0` (dollars). Ticket stakes stay whatever Blaine requests, passed explicitly with `--stake`.

---

## 11. Implementable specification

### 11.1 Feature definitions (all as of evaluation time `t`; windows use games strictly before the slate)

| Field | Definition | Source |
|---|---|---|
| `psr` | Share of the player's last 10 appearances he started | ESPN box (nightly build, as in CLA-161) |
| `pmm`, `pmsd` | Mean and SD of minutes over those 10 appearances (SD needs ≥ 5 games) | same |
| `starter` | `psr ≥ 0.5` | — |
| `vs` | `starter and pmsd ≥ 6.0` (step found in CLA-346; unchanged here) | — |
| `b_n10m` | Team mean count of 10+ minute players over its last 10 games | team bench state |
| `depth` | shallow < 9.0 ≤ mid < 9.6 ≤ deep (on `b_n10m`) | — |
| `vm` | Σ over teammates with status Out at `t` of their prior-10 minutes average, counting only those with ≥ 20 | official report + ESPN; the newer stamp wins |
| `out_stamps` | Item stamps of those Out statuses | same |
| `mid`, `width` | (bid+ask)/2 and ask−bid of the latest Kalshi quote | Kalshi GET (placer path) |
| `me`, `mid_move_6h` | First mid inside T−6h; `mid − me` | quote log |
| `tsp` | Team closing (latest) spread, negative = favoured | Odds API featured markets |
| `sharp_prop_age_min` | Age of the sharp prop cache used for the leg | `prewarm_pool.py:606-615` (`age_min`) |
| Live: `h1min` | On-court seconds to 24:00 elapsed / 60, from substitution events starting at the starter flag | live play-by-play |
| Live: `h1pts`, `h1mar` | First-half points; team margin at the half | live box / line score |

### 11.2 Timing and staleness

1. Evaluate at every prewarm refresh (`--interval-min 15`, `prewarm_pool.py:1274-1286`) and **again immediately before placement**.
2. Re-evaluate within 5 minutes of each NBA official report edition and each ESPN status change. Kalshi needs 10–20 minutes to reprice teammates (CLA-114). A leg whose team has an Out stamped under 20 minutes ago is placed only after a fresh quote taken at least 20 minutes after the stamp.
3. If the injury snapshot is over 20 minutes old, refresh it before placement. If a sharp **prop** input is older than 60 minutes (the code currently accepts 720), mark `sharp_p` stale and rank by the Kalshi mid only. This is a proposal: it changes `prewarm_pool.py` behaviour, so it needs Blaine's approval.
4. Placement window: prefer the early-placement window after the injury check (standing order). The VS effect is weakest on quotes more than 2 hours before tip (−2.5), but that is not a reason to place earlier. It reflects which legs get quoted late.

### 11.3 Gate and flag table (schema `cla625.bench_minutes.live.v1`)

| Code | Condition | Effect now | Effect if promoted |
|---|---|---|---|
| `I1_PROT_REQUIRED` | YES player prop on a non-*PROT series | Block (standing order) | — |
| `G1_OWN_OUT_BLOCK` | own status Out or Doubtful | Block | — |
| `G1_OWN_LISTED_BLOCK_YES` | any other listed own status, YES side | Block YES | — |
| `G0_WIDE_OR_ONE_SIDED_QUOTE` | width > 5c or missing bid/ask | Skip quote (CLA-125) | — |
| `G0_STALE_QUOTE_REQUOTE` | quote age > 10 min | Re-quote | — |
| `G2_NEWS_AFTER_QUOTE_REQUOTE` | any Out stamp later than the last quote | Re-quote | — |
| `G2_NEWS_UNDER_20MIN_WAIT` | an Out stamp under 20 min old | Wait | — |
| `G3_INJURY_SNAPSHOT_STALE` | snapshot age > 20 min | Refresh | — |
| `S1_VS_NO_CEILING_VETO` | VS, NO, ask ≥ 0.80 | Shadow (Kalshi NO ceilings already banned) | Dabble: avoid "Less" |
| `S1b_VS_BOOK_MOVED` / `S1c_VS_QUIET_BOOK` | with S1: \|mid move\| ≥ 2c / flat and `vm = 0` | Shadow sub-labels | S1 applies only to S1c |
| `S2_BENCH_NEXT_MAN_YES_DOWNRANK` | not starter, YES, `vm ≥ 20`, mid ≥ 0.80 | Shadow | Tie-break down-rank among equal-mid floors; never a p shift |
| `S3_DEEP_ROTATION_YES90_WATCH` | `b_n10m ≥ 9.6`, YES, ask ≥ 0.90 | Shadow | Per CLA-250 criteria |
| `B0_BLOWOUT_SPREAD_MINUTES_INFO` | starter, \|tsp\| ≥ 10 | Info (priced) | — |
| `L1_VS_NO_LIVE_WATCH` | halftime re-price present, VS, NO | Live research monitor | — |
| live NO haircut | halftime NO re-price ≥ 0.90 → −0.02 | Applied inside `p_live_halftime` (research monitor only) | Needs its own forward test |

Every row: `p_leg = mid`, `p_shift = 0.0`, `stake_delta_usd = 0.0`, `action = "NONE"`.

### 11.4 Prototype (executed)

`CLA-625_scripts/cla625_shadow_gate.py`:
- `evaluate(leg)` returns one schema row.
- `halftime_simple(leg)` is the live re-price (CLA-609 form plus the 2 pp NO haircut).
- `--selftest` covers 11 cases: threshold edges at `pmsd` 6.0 and 5.99, moved versus quiet books, non-*PROT YES, news after the quote and within 20 minutes, wide and one-sided quotes, Questionable YES, halftime with the target already reached, and null windows. All pass.

Dec 25 replay (`shadow_cla625_2026-12-25.jsonl`, 717 tracker legs in 5 games):

| Gate or flag | Count |
|---|---:|
| I1 | 260 (standard-series YES legs) |
| G1 listed YES | 13 |
| G0 wide | 39 |
| G2 news-after-quote | 8 |
| S1 | 29 (21 of them S1c) |
| S2 | 7 |
| S3 | 23 |

DraftKings lines for Dec 25 are missing from the CLA-113 extract, so `tsp` is null and B0 cannot fire. In the replay, `out_stamps` are rebuilt from counts and lags, and the snapshot age is unknown. These are tracker legs, not placements.

Example row (abridged):
```
{"schema":"cla625.bench_minutes.live.v1","slate":"2026-12-25","g":"401909099","tm":"PHI","player":"Tyrese Maxey","mk":"player_points","thr":35,"side":"no","ask":0.88,"bid":0.87,"mid":0.875,"mid_move_6h":-0.01,"psr":1,"pmsd":2.69,"pmm":34.9,"vs":false,"starter":true,"vm":0.0,"n_out":0,"tsp":null,"b_n10m":8.6,"gates":[],"flags":[],"blocked_by_gate":false,"p_leg":0.875,"p_live_halftime":null,"p_shift":0.0,"stake_delta_usd":0.0,"action":"NONE"}
```

### 11.5 Pseudocode (pre-placement and live)

```
for leg in candidate_pool:                         # each prewarm refresh, then the final pre-placement pass
    q  = latest_kalshi_quote(leg)                  # GET only
    st = merge(official_report_latest, espn_latest)    # newer stamp wins
    if age(st) > 20 min: refresh(st)
    outs = [p for p in team(leg) if st[p] == Out and p.prior10_min >= 20]
    vm = sum(p.prior10_min for p in outs)
    if any(stamp(p) > q.ts for p in outs) or (outs and now - max(stamp(p)) < 20 min):
        requeue(leg, after = max(stamp(p)) + 20 min); continue     # re-quote, never shift p
    if leg.sharp_prop_age_min > 60: leg.sharp_p = None             # proposal; code allows 720
    row = evaluate(leg | {vm, out_stamps, mid_move_6h, psr, pmsd, b_n10m, tsp})
    write_shadow_row(row)                          # p_leg = mid; selection still sorts by mid

live (research monitor only; cash-out stays locked OFF):
    at halftime: p = halftime_simple(leg)          # no minutes-budget term
    log h1min - pmm/2, h1mar, VS, S2 for the post-mortem
```

---

## 12. Promotion criteria and multiple testing

**Looks in this brief: about 240.** That is P0 5, P1 42, P2 24, P3 57, P4 22, P5 38, P6 5, P7 4, P8/P8b 10, P9 10, P10 3, P11 3, P12 8, P13 about 11. Add them to the multiple-testing ledger under **NCAAB-03 / NBA bench-minutes, live-sharp**. Holm at 5% over 240 looks needs |z| ≈ 3.7.
- Best cells: VS NO flat-mid (z −3.71; the flag was pre-registered in CLA-161, so the flat-mid split is a subset) and VS NO vs ask (−3.66).
- The new S2 lead sits at z −2.0 and was found after looking.

**S2 (bench next man up) → ranking tie-break, never a p shift:**
1. Forward data only, opened after Blaine approves (Dec 27+ stays sealed until then). Keep one untouched holdout of 10 slates.
2. At least 150 forward flagged legs at mid ≥ 0.80, from at least 40 games and 15 teams.
3. Residual vs the last mid < 0 with a game-clustered **forward t ≤ −3.0**, and a walk-forward Brier gain with a 95% interval above 0.
4. Same sign in both forward halves and on Outs known ≥ 6 h before the quote (rules out latency).
5. **Placed and *PROT legs must not contradict it:** flagged placed legs forward at or below their ask. The current placed sample (32 of 34) contradicts it.
6. Maya sign-off, then Blaine's yes.

Expected volume: about 11 flagged legs per slate date (193 over 17 dates), so roughly 2–3 weeks of slates to reach criterion 2. The 40-game requirement will probably bind first. **Sunset:** close the flag if the forward t is above −1.0 after 100 legs, or by February 28, 2027.

**S1 (VS NO):** keep as an audit and Dabble flag. Promoting it to a p input needs a walk-forward Brier t ≥ 3.0. The current t of 0.3 is far off, and the effect is decaying (−7.8 → −3.6).

**Live NO haircut (−2 pp at 90%+):** promote to the research live monitor once 300 forward halftime NO re-prices at 90%+ show hit − rated < 0 with forward t ≤ −3.0. Never wire it into cash-out (locked OFF).

**Hard gates G0–G3** restate CLA-114/125/609 rules and the standing injury check. They need no research promotion, but wiring them (and the 60-minute prop-cache cap) into the placer or prewarm is a production change that needs Blaine's approval.

---

## 13. Other core sports

| Sport | Analogue | Status |
|---|---|---|
| NHL | Depth-line TOI stability, and the goalie and injury report around 2:30 PM PT | Not tested here. CLA-617 found books never reprice on PP1 class. Re-quote after the report; no shift |
| NCAAB | Catalog row itself | Game lines null (§9). Player legs untestable on Kalshi. **No NCAAB legs on live tickets** |
| NFL / NCAAF | Snap-share stability (CLA-105: late-season floors fail; CLA-321: rushing floors are script legs) | Spec only: same G2 re-quote rule after inactives (about 90 min before kickoff) |
| MLB | Lineup-slot stability | Off-season; N/A |

No soccer, tennis or UFC was considered.

---

## 14. Red-team (Maya) checklist

- **Leakage.** `vm` counts only Outs that held (realised minutes 0), so a live gate sees some Outs that later flip and the live effect should shrink. Windows use games strictly before the slate. The halftime re-price uses H1 information only, and the starter flag comes from the box (known at tip). The realised minutes in §5.1 and §6 are mechanism checks, never features.
- **Selection.** Panel legs are standard-series tracker quotes. *PROT legs cover only 4 dates. Placed legs are what tickets chose, so they are selected on price.
- **Proxy price.** Residuals are against the last mid (panel) or the ask (*PROT, placed, Dabble decimals implied). Fills on *PROT run above the mid.
- **Sample.** 109 games, 17 slate dates. The S2 cell has 59 games. The 40+ vacated mechanism cells have 10–30 player-games.
- **Clustering.** By game for panel legs; by slate and team for *PROT, placed and Dabble.
- **Multiple testing.** About 240 looks; nothing passes Holm. S2 was pooled after viewing.
- **Data quality.** First-half minutes are reconstructed from substitutions (98.6% within 2 minutes on full games). Halftime points come from play text (89.6% box match). There are no NBA summaries for Dec 22, 23 and 26, and DraftKings lines are missing for Dec 25.
- **Fee.** None involved: shadow flags change no prices or stakes.

---

## 15. Files (`research/claude_architect/reports/CLA-625_scripts/`)

| File | What it is |
|---|---|
| `p0_build.py` | Builds `j625.jsonl` (13,591 legs: window + team state + realised minutes + quotes + teammate Outs + DraftKings lines + H1 minutes, points and margin) |
| `p1_analysis.py` | P0–P7 → `p0.json` … `p7.json`, `p2_mech.json`, `p3_mech.json`, `p1b.json`, `p5_rows.jsonl`, `looks.json`, `all_out.json` |
| `p2_extra.py` | P8–P12 → `p8_p12.json` |
| `p4_placed.py` | P13 placed, *PROT, fwd26 and Dabble checks → `p13_placed_dabble.json` |
| `cla625_shadow_gate.py` | Executed shadow gate with `--selftest` and `--replay` |
| `shadow_cla625_2026-12-25.jsonl` | 717-row Dec 25 replay, schema `cla625.bench_minutes.live.v1` |

Re-run order: `python3 p0_build.py`, `python3 p1_analysis.py > all_out.json`, `python3 p2_extra.py`, `python3 p4_placed.py`, `python3 cla625_shadow_gate.py --selftest`. Reused inputs: CLA-161 `nba_legs161`, `nba_bench_state`, `ncaab_legs161`, `dabble_nba161`; CLA-346 `legs346`; CLA-114 `ft`, `ev`; CLA-113 `games_nba`, `games_ncaab`; CLA-033 `pq_2026_27`; CLA-250 `legs250_joined`; ESPN `data/raw/nba_v2/summary/*.json` (line scores only).
