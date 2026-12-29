# CLA-540: Cross-sport transfer of velocity and spin decline (catalog MLB-05)

Claude Architect, Worker 7. Written Dec 28, 2026, 01:24 to about 02:05 PT. Research only: no bets, no RFQs, no production edits, no SQLite, no daemons, no commits. Every number below came from single-line `jq` programs over JSON/JSONL files already in the repo; the bodies and file list are in `CLA-540_scripts/README.md`. Nothing dated Dec 27, 2026 or later was used.

---

## 1. Verdict

**The idea does not transfer. Nothing is promoted and nothing new goes to shadow except one weak mirror note.**

The MLB-05 idea has two parts: a short-window drop in a physical "stuff" marker against the player's own baseline (1) persists as a real state change and (2) cuts output beyond the as-of rate, through less effectiveness and/or earlier removal. MLB is the only core sport where part (1) is strong. Fastball velocity is measured almost without noise, and its last-3-start window carries 74% of the forecast weight, against 28% if every start counted equally. Even there, part (2) reaches the market only in the mid-ladder, plus one open 85c+ floor tilt (CLA-259/307/354/448, recapped in §4.5).

None of the other five sports has a true velocity or spin feed on disk, so I tested the closest per-opportunity physical-intensity proxies:

| Sport | Proxy tested ("stuff" marker) | Persistence: recent-window weight share (equal-weight share) | Mechanism: next-game output vs as-of mean | Legs vs market or model |
|---|---|---|---|---|
| MLB | Fastball velocity (CLA-259 starts) | **0.74** (0.28), n 13,099 | K rate −1.5 to −1.7 pts after a 1+ mph drop, z −3.6; batters faced flat (CLA-259) | Mid-ladder tilt z −3.5 Brier (2026); 85c+ floor tilt forward z −2.2 (CLA-307); 90c+ null; ticket-level veto dead (CLA-448) |
| NBA | (Rim attempts + FTA) per 36; drives per 36 | 0.35 / 0.37 (0.26), n 2,849 | Points z −0.06, minutes z +0.96, rebounds z −0.67 | 9,947 Kalshi legs: slope z −0.17; 85c+ z +0.09; walk-forward Brier **worse** (+0.0013, z 1.73) |
| NHL | Shot attempts per game; SOG | 0.29 / 0.25 (0.24), n 11,024 | SOG vs production pmf z −0.46; points z +0.99 | 2,115 Kalshi points legs z +1.09; 1+ SOG floors: decliners beat the pmf (wrong sign) |
| NFL | QB air yards/att; RB yards/carry; WR/TE air yards/target | 0.51 / 0.55 / 0.41 (0.33 to 0.34) | QB null; **RB: carries +0.28 per YPC (z 3.3), 6 of 7 seasons**; WR wrong sign z −1.9 | RB vs CLA-081 walk-forward rungs: z +1.16; walk-forward Brier helps 2023–25 by ≤0.0005, hurts 2026 (+0.0010, z 1.92) |
| NCAAB | (2PA + FTA) per 40 | 0.39 (0.29), n 10,434 | Points +0.03 per unit (z 2.2) via minutes (z 3.3); points per minute null | No price panel; 10+ pt floors 78.3% decliners vs 82.2% steady (n 189, z about −1.3), outcome-only |
| NCAAF | (design only) RB yards/carry, QB air yards | not run: 311 summaries, no per-game history long enough | n/a | n/a |

The pattern matches the rest of the cross-sport series (CLA-499 to 532). A per-opportunity *volume* marker persists a little beyond equal weighting, but the persistence is mostly level, not change. Even where the change carries forward, it moves next-game volume by tenths of a unit, and the Kalshi mid or production pmf already prices it. No proxy outside MLB gives a 90c+ veto, a right-tail selector, or a booster input.

**One cross-sport consistency note, shadow only (S540-1):** points NO ceilings at 85c+ on NBA rim-pressure *gainers* hit 88.0% against a 90.2% mid (n 83), while the rest hit 91.2% against 89.8% (n 615). That is the same sign as MLB's velocity-gainer NO-ceiling gap (−5.9 pts on 161 legs, CLA-259; −3.3, CLA-307). But the NBA cell is z about −1.0, NHL shows nothing (gainers 89.7% vs 89.3%), and CLA-448 already killed the MLB gainer tag at ticket level. It goes to the ledger, not to any ticket.

---

## 2. What MLB-05 says and what "transfer" has to mean

Catalog row (`research/discovery/niche_micro_stats_catalog.md:101`):

> MLB-05 | Velocity and spin decline | FREE PUBLIC API | Statcast `release_speed`, `release_spin_rate`, `pitch_type`, `pitch_number`, `inning`. | Fastball velocity/spin change versus the pitcher's prior baseline; warning for early removal and reduced strikeouts. | Blow-Up Veto; Dabble 16-leg prop edge

To transfer, three things must hold in the other sport:

1. **An analog marker**: a per-opportunity physical-output measure that is (a) not an outcome-accuracy stat (shooting %, save %: the cross-sport series shows those are noise) and (b) plausibly drops with fatigue or injury before the box score does.
2. **State persistence**: a recent change against the player's own baseline predicts the next game's marker better than the plain level does. The test is a two-window regression, `next = a + bR·recent3 + bB·base10`. Under a stable level with equal-reliability games, `bR / (bR + bB) ≈ 3 / (3 + n_base)`. A share well above that means recent change is real state.
3. **A leg channel**: the change moves next-game output (rate or exposure) beyond what the as-of mean, the production model and the Kalshi mid already carry.

**Method trap found here.** The obvious persistence check, `(next − base)` regressed on `(recent − base)`, is biased upward because both sides contain the base window's noise. For NBA rim pressure it reads r 0.23, z 12.6, which looks like a strong state. The two-window fit shows the recent window weighs 0.35 against an equal-weight 0.26, so most of that "persistence" is the shared base noise. CLA-259's MLB figure (r 0.56, slope 0.74) is not inflated in the same way: the two-window fit gives a 0.74 share against 0.28, so the MLB state is real.

---

## 3. Data used and what is not on disk

| Sport | Source (read-only) | Window | Rows used |
|---|---|---|---|
| NBA | `CLA-067_scripts/pg.jsonl` (ESPN box + play-by-play: rim attempts, drives, FTA, minutes) | Oct 20 to Dec 25, 2026 (344 games with summaries; schedule gaps exist) | 3,056 player-games with 15+ min in both windows; 9,947 Kalshi legs (`CLA-053_scripts/nba_panel_box.jsonl`, Dec 3–25) |
| NHL | `CLA-068_scripts/games.jsonl` (600 games), production v3 SOG pmf (`CLA-068_scripts/joined.jsonl`), Kalshi points legs (`CLA-511_scripts/nhl_legs511.jsonl`) | Sep 29 to Dec 26, 2026 | 11,024 skater-games; 2,115 Kalshi KXNHLPTS legs |
| NFL | `CLA-066_scripts/pg.jsonl` (nflverse weekly, air yards); CLA-081 walk-forward rush-yard rung predictions | 2020 to 2026 week 15 (week 16+ of 2026 = Dec 24–28 holdout, excluded) | 11,440 player-games; 12,009 RB rung rows |
| NCAAB | `data/cbb/summaries/*.json` boxes (re-extracted with shot and FT attempts) | Nov 3 to Dec 26, 2026 | 11,540 player-games |
| MLB | `CLA-259_scripts/ev.jsonl` (19,174 starts 2023–2026, decoded per-start velocity) | 2023–2026 | 13,099 consecutive same-season start pairs |

**Not on disk, and the reason the transfer stays at proxy level:**
- NBA player tracking (speed, distance, touches): absent (CLA-067).
- NHL Edge (skating speed, shot speed): absent; shift charts absent, so no TOI per game (CLA-068). The NHL marker is therefore per game, not per 60, so a TOI cut and a rate drop cannot be separated.
- NFL Next Gen Stats (ball-carrier max speed, separation, QB time to throw): outside the allowed directory (`/workspace/nfl_cos050_051`, CLA-066/129).
- NCAAB/NCAAF: box score and play-by-play only.
- MLB spin: one day of pitches only (`CLA-070_scripts/sc_slim.jsonl`).

The true analogs (NHL shot speed, NFL top speed, NBA speed/distance) would make a cleaner test. §8 gives the test plan for when one of them lands.

---

## 4. Persistence: is a recent "stuff" drop a real state?

Two-window OLS, `next_marker = a + bR·recent3 + bB·base10`. Equal-weight share = `3 / (3 + mean n_base)`. Excess = share − equal-weight share. Total = bR + bB (how much of the level carries at all).

| Sport / marker | n | bR (z) | bB | Share | Equal-weight | Excess | Total |
|---|---|---|---|---|---|---|---|
| MLB fastball velocity | 13,099 | 0.731 (75.3) | 0.258 | **0.739** | 0.284 | **+0.455** | 0.99 |
| NBA (rim + FTA)/36 | 2,849 | 0.313 (11.2) | 0.570 | 0.354 | 0.255 | +0.099 | 0.88 |
| NBA drives/36 | 2,849 | 0.341 (12.4) | 0.578 | 0.371 | 0.255 | +0.116 | 0.92 |
| NHL shot attempts/game | 11,024 | 0.238 (15.8) | 0.585 | 0.289 | 0.237 | +0.052 | 0.82 |
| NHL SOG/game | 11,024 | 0.188 (12.2) | 0.570 | 0.248 | 0.237 | +0.011 | 0.76 |
| NFL QB air yards/att | 1,695 | 0.306 (7.9) | 0.291 | 0.513 | 0.331 | +0.182 | 0.60 |
| NFL RB yards/carry | 2,440 | 0.176 (5.0) | 0.143 | 0.553 | 0.339 | +0.214 | **0.32** |
| NFL WR/TE air yards/target | 7,305 | 0.301 (16.3) | 0.436 | 0.408 | 0.339 | +0.069 | 0.74 |
| NCAAB (2PA + FTA)/40 | 10,434 | 0.342 (23.3) | 0.528 | 0.393 | 0.293 | +0.100 | 0.87 |

How I read it:
- **MLB is in a class of its own.** Total near 1.0 means velocity is almost a pure signal, and the recent window dominates. A velocity drop is a real physical state, as the catalog says.
- **NBA, NHL and NCAAB markers are mostly level.** About 0.05 to 0.12 of extra recent weight is the usual "form" seen in every volume stat (CLA-532: levels persist, volatility is noise). An NHL SOG drop carries essentially nothing beyond equal weighting.
- **The NFL shares look high but stand on short bases.** Within-season bases average about 6 games, and the totals are low. RB yards per carry has a total of 0.32, so two-thirds of a YPC level is noise. The "recent share" there is a share of very little. QB air yards per attempt is the one non-MLB marker with both a sizeable total (0.60) and real recency (+0.18). That fits a game-plan or health state, but §5 shows it does not move passing yards.

---

## 5. Mechanism: does the drop change next-game output?

Outcome residual against the as-of last-10 (NFL last-8) mean, regressed on the change `recent − base`. "Per SD" is the slope times the change's standard deviation.

### 5.1 NBA (n 3,056; change SD 2.80 for rim + FTA, 1.34 for drives)

| Outcome | Rim + FTA change: slope (z) | Per SD | Drives change: slope (z) |
|---|---|---|---|
| Points − last-10 mean | −0.003 (−0.06) | −0.01 pts | +0.052 (0.59) |
| Points − last-10 points/min × minutes | −0.007 (−0.20) | −0.02 | n/a |
| Minutes − last-10 mean | +0.036 (0.96) | +0.10 min | +0.044 (0.56) |
| Rebounds − last-10 mean | −0.011 (−0.67) | −0.03 | n/a |
| Stars (last-10 ≥ 20 pts, n 481), points | −0.041 (−0.34) | −0.11 | n/a |
| Stars, minutes | −0.152 (−2.11) | −0.43 min | n/a |

The bucketed residuals show no dose-response either. Points residual by change bucket: below −4: +0.13; −4 to −1.5: −0.01; ±1.5: +0.40; +1.5 to +4: −0.31; above +4: +0.13. **Early-exit analog** (minutes more than 8 below the last-10 mean): 18 of 254 big decliners (7.1%) against 217 of 2,802 others (7.7%). The star minutes slope has the wrong sign for "early removal": star decliners played *more*. A minutes trend (recent − base minutes) does carry to next-game minutes (slope 0.21, z 8.2), but production minutes models already carry that (CLA-058).

### 5.2 NHL (n 11,024; change SD 1.32 attempts)

| Outcome | Slope (z) | Per SD |
|---|---|---|
| SOG − production v3 pmf mean, all skaters | −0.004 (−0.46) | −0.005 SOG |
| Forwards (n 7,345) | −0.013 (−1.07) | −0.017 |
| Defencemen (n 3,679) | +0.015 (0.95) | +0.020 |
| Points (raw) | +0.006 (0.99) | +0.008 |

The production pmf already carries recent shot volume. Nothing is left.

### 5.3 NFL

| Position / marker (change SD) | Output residual slope (z) | Volume residual slope (z) | Output given volume (z) | n |
|---|---|---|---|---|
| QB air yards/att (1.49) | passing yds +0.11 (0.09) | attempts +0.001 (0.01) | +0.14 (0.15) | 1,695 |
| RB yards/carry (1.28) | rush yds **+1.35 (2.41)** | carries **+0.284 (3.34)** | −0.02 (−0.04) | 2,440 |
| WR/TE air yards/target (3.33) | rec yds −0.22 (−1.92) | targets −0.017 (−1.79) | −0.11 (−1.16) | 7,305 |

The one live-looking mechanism is the **RB "usage cut"**: backs whose yards per carry fell over the last three games get slightly fewer carries the next week, and the yards loss runs entirely through volume (output given volume is null). That is the NFL version of "early removal". It is small: one SD of YPC change is about 0.36 carries and 1.7 rushing yards. The sign held in 6 of 7 seasons (rush-yard slope 1.01, 1.07, 2.09, 2.75, 2.07, 0.43, then **−1.43 in 2026**). By era: 2020–22 carries +0.386 (z 2.81), 2023–26 +0.216 (z 2.00). Cells at a ±1.5 YPC change: decliners −4.1 yards against their last-8 mean (n 270; carries −0.08), gainers −0.7 yards (carries +0.85, n 243), the middle +0.7 (n 1,927). Most of the volume effect is gainers getting more work, not decliners losing it.

QB "arm" decline is a real state (§4) but costs no passing yards. The WR depth drop has the wrong sign for a fatigue story: shallower recent routes are followed by slightly more yards and targets, which looks like a role shift, not decline.

### 5.4 NCAAB (n 11,540; change SD 3.72)

| Outcome | Slope (z) | Per SD |
|---|---|---|
| Points − last-10 mean | +0.032 (2.15) | +0.12 pts |
| Points − last-10 points/min × minutes | +0.011 (0.86) | +0.04 |
| Minutes − last-10 mean | +0.054 (3.27) | +0.20 min |
| Points, Dec 10 onward (n 7,101) | +0.043 (2.24) | n/a |
| Points, before Dec 10 (n 4,439) | +0.016 (0.68) | n/a |

As in the NFL, the channel is exposure (minutes), not efficiency, and it is tiny. Floor cell (10+ points for players whose last-10 mean is 15+): decliners (change ≤ −5) 78.3% (n 189), steady 82.2% (n 1,155), gainers 85.2% (n 135). This is an outcome-only cell with no price, and NCAAB is excluded from live Kalshi tickets anyway.

### 5.5 MLB (recap, not re-run except the persistence fit)

From CLA-259/307/354/448 (memory note `mlb-velocity-decline-evidence-and-stored-velo-defects`):
- Starts after a 1+ mph decline strike out 1.5–1.7 pts fewer batters than the as-of rate (z −3.6). **Batters faced do not move, so the catalog's "early removal" half is not supported.**
- Same-game starters' floors are independent (r 0.02). Velocity class does not move moneyline, totals or tail totals (CLA-354), so there is no blow-up veto and no booster input.

---

## 6. Legs: anything left after the market or model?

### 6.1 NBA Kalshi legs (Dec 3–25, 9,947 legs with 15+ min in both windows)

Offset logit `hit ~ logit(mid) + b·x`, with x = change for YES and −change for NO (positive b means decliners' overs miss more than the mid says). SE clustered by slate date.

| Cut | n | b (z), rim + FTA | b (z), drives |
|---|---|---|---|
| All legs | 9,947 | −0.004 (−0.17) | +0.022 (0.82) |
| Assists | 1,974 | −0.025 (−0.75) | +0.027 (0.40) |
| Points | 2,573 | −0.003 (−0.10) | +0.079 (1.40) |
| Rebounds | 2,787 | +0.002 (0.07) | −0.059 (−1.78) |
| Threes | 2,613 | +0.007 (0.25) | +0.040 (1.32) |
| Price 85c+ (either side) | 3,838 | +0.002 (0.09) | n/a |

**Walk-forward Brier** (tilt fitted Dec 3–14, b = −0.05; scored Dec 15–25): mid Brier 0.13008, tilt **+0.00130 worse** (z 1.73, n 4,489); at 85c+, mid 0.07645, tilt +0.00061 worse (z 1.97, n 1,783).

85c+ cells (hit rate vs mid, percentage points):

| Cell | n | Hit | Mid | Gap |
|---|---|---|---|---|
| YES floors, decliners (change ≤ −2.8, about −1 SD) | 172 | 92.4% | 89.5% | **+3.0** |
| YES floors, rest | 871 | 89.3% | 89.5% | −0.2 |
| Star YES floors (last-10 ≥ 20 pts), decliners | 55 | 92.7% | 89.9% | +2.8 |
| Star YES floors, rest | 263 | 88.6% | 89.5% | −0.9 |
| Points YES floors, decliners | 36 | 91.7% | 88.8% | +2.9 |
| Points YES floors, rest | 126 | 84.9% | 88.7% | −3.8 |
| Decliner YES floors, Dec 3–14 | 90 | 97.8% | 89.3% | +8.5 |
| Decliner YES floors, Dec 15–25 | 82 | 86.6% | 89.7% | −3.1 |
| NO ceilings, gainers (change ≥ +2.8) | 315 | 89.5% | 90.1% | −0.6 |
| NO ceilings, decliners | 439 | 92.3% | 90.1% | +2.1 |
| NO ceilings, rest | 2,480 | 91.9% | 90.1% | +1.8 |
| Points NO ceilings, gainers (S540-1) | 83 | 88.0% | 90.2% | −2.2 |
| Points NO ceilings, rest | 615 | 91.2% | 89.8% | +1.4 |

For *PROT star floors the decliner cell runs the wrong way, and its sign flips between halves. A decline veto would have removed winning legs. Right tail: the panel holds only 7 YES legs priced at 30c or under, so a right-tail breakout test is impossible on this panel.

### 6.2 NHL

Production v3 SOG pmf floors at 85%+ model probability:

| Rung | Decliners (attempt change ≤ −1.3): n, hit, model | Rest: n, hit, model |
|---|---|---|
| 1+ SOG | 520, 92.7%, 90.2% | 1,923, 90.1%, 89.5% |
| 2+ SOG | 19, 89.5%, 86.4% | 46, 89.1%, 86.2% |
| 3+ SOG | 0 | 0 |

Decliners beat the pmf by more than the rest do. That is the wrong sign, and it is consistent with the pmf already shading decliners down.

Kalshi KXNHLPTS legs (2,115, Dec 3–26; mid = (bid + ask)/2): offset b +0.043 (z 1.09); at 85c+, +0.028 (z 0.42). NO ceilings at 85c+: decliners 89.0% vs mid 89.7% (n 173), gainers 89.7% vs 89.3% (n 184), rest 89.9% vs 90.0% (n 603). Null. The panel has no YES floors at 85c+ (n 1).

### 6.3 NFL RB rushing yards against the CLA-081 walk-forward model (model 2, seven rungs 25–125 yards plus the line)

| Cut | Rows | b (z) |
|---|---|---|
| All rungs, 2020–2026 | 12,009 | +0.035 (1.16) |
| Model probability 85%+ | 984 | +0.093 (1.19) |
| Seasons before 2026 | 10,261 | +0.061 (1.94) |
| 2026 only | 1,748 | **−0.187 (−1.98)** |

Season walk-forward (fit on all earlier seasons, score the next):

| Test season | b (fit) | n | Model Brier | Brier change with tilt (z) |
|---|---|---|---|---|
| 2023 | 0.045 | 2,602 | 0.15935 | −0.00017 (−0.49) |
| 2024 | 0.060 | 2,489 | 0.16796 | −0.00052 (−1.29) |
| 2025 | 0.078 | 2,726 | 0.17307 | −0.00005 (−0.12) |
| 2026 | 0.061 | 1,748 | 0.16357 | **+0.00102 (+1.92)** |

85%+ floors: decliners (YPC change ≤ −1.5) hit 93.8% vs the model's 90.9% (n 113); the rest hit 92.1% vs 90.5% (n 871). The usage-cut mechanism in §5.3 is real but already in the model through its recent-volume features. It helps at most 0.0005 Brier in old seasons and reverses in the current one. There is no Kalshi NFL rushing-ladder panel with outcomes on disk to score against the mid (the CLA-081 note: pre-game ladders exist in `data/raw/weekend_football/`, but they are not joined to outcomes).

### 6.4 NCAAB and NCAAF

No price panel was used. NCAAB is excluded from live Kalshi tickets, so its only use would be Dabble. A 3.9-point floor gap on 189 outcome legs (z about −1.3) without a price comparison does not justify a Dabble filter. I did not run NCAAF: the 311 ESPN summaries in `data/raw/cfb/summary/` are mostly late season and bowls, which is too little within-season history for a 3-game vs 10-game split. Bowl opt-outs and layoffs (CLA-062) would dominate any decline signal there in any case.

---

## 7. Impact on each leg class

| Leg class | Effect of a "stuff decline" flag | Recommendation |
|---|---|---|
| *PROT YES star floors (85c+/90c+) | NBA: decliners hit **above** the mid (+2.8 pts stars, +3.0 all; flips by half). NHL: wrong sign against the pmf. MLB: 90c+ null; 85c+ continuous tilt open in shadow (CLA-307 gate P6); star decliners the worst MLB quote cell (82.5% at 90.7c, n 114, CLA-354) | No veto in any sport. MLB stays under the existing P6 shadow gate only. The standing rules are untouched: *PROT on every YES prop, 96c+ protected floors, switch player rather than drop to a tighter rung. |
| Right-tail breakouts (YES ≤ 30c) | NBA panel has 7 such legs; NFL gainers get +0.85 carries but −0.7 yards | No selector. A gainer is not a breakout candidate. |
| Independent extreme tail-total/spread boosters | MLB velocity class does not move totals, tail totals or moneyline (CLA-354). Team-aggregate decline was not tested in other sports; with player-level nulls, I expect a team sum to be null too | No booster input. |
| NO player ceilings | S540-1 mirror: NBA points NO ceilings on gainers −2.2 vs mid (z about −1.0); MLB gainer NO ceilings −3.3 to −5.9 (one season, killed at ticket level by CLA-448); NHL null | Shadow ledger only; no tag. NO ceilings remain a class to avoid on live tickets per the standing orders. |
| Dabble 16-leg accuracy | No proxy improves hit rate against the mid or model in any sport. The NCAAB outcome gap is unpriced and z about −1.3 | Dabble stays at exactly 16 legs with no decline filter. |
| Combo multiplier efficiency | No veto means no forced substitution toward cheaper legs. CLA-448 showed the MLB veto swaps in cheaper replacements and moves winners −6 to +3, against a placebo's −2 to +10 | No change. |
| Pre-bet audit | MLB already has a leg-view stage (CLA-307 `stage_f_legview.jq`) | Add the `change_z` column (§9) to pre-bet snapshots as **information only** in all sports, so post-mortems can attribute misses. |
| Post-mortem | Decline is not a cause of misses in NBA/NHL/NFL on this evidence | Log `change_z` on each graded leg; review only if a true tracking feed lands. |

---

## 8. Test plan by sport (what would reopen this)

The proxy family is closed for NBA, NHL, NFL and NCAAB. It reopens only if a true physical feed reaches the repo. Each plan is pre-registered here so the first run counts as a single test.

| Sport | True analog | Data needed | Pre-registered feature | Expected effect (sign, size) | Leg target | Pass bar |
|---|---|---|---|---|---|---|
| MLB | Fastball velocity, spin (as built) | Statcast per pitch (free) for 2027 | `velo_change = mean primary FB velo last 3 starts − mean of the previous 8`, centred on the trailing league mean, by pitch type (fixes the CLA-169 FF+SI pooling defect) | −1.5 pts K rate per −1 mph; batters faced flat | K floors 85c+ (gate P6), mid-ladder (gate P1) | Existing CLA-259/307 gates; no new gate from this brief |
| NHL | Shot speed, skating max speed (NHL Edge) | Per-game Edge data, plus shift charts for TOI | `shot_speed_change = mean shot speed last 3 − previous 10`; `toi_change` separately | Shot speed drop → fewer attempts per 60 (sign −), size unknown; expect under 0.1 SOG | 1+/2+ SOG floors, points NO ceilings | Forward t ≥ 3 against the production pmf **and** the Kalshi mid |
| NFL | Ball-carrier max speed, QB time to throw (NGS) | NGS weekly into the repo (currently outside the allowed dir) | `max_speed_change` (mph) last 3 vs previous 8, RB/WR | Decline → fewer carries/targets, not less efficiency (the §5.3 pattern) | RB/WR yardage floors 85c+ | Same, plus season walk-forward Brier gain in 3 of 4 seasons |
| NBA | Speed and distance per 36 (tracking) | Second Spectrum or NBA.com tracking per game | `dist36_change`, `speed_change` | Expect minutes channel only | *PROT star floors 85c+ | Same; must be the right sign in both halves |
| NCAAB | None available | n/a | (2PA + FTA)/40 change as built here | Minutes channel, +0.2 min per SD | Dabble only (excluded from Kalshi) | Not worth a test slot until a priced NCAAB player panel exists |
| NCAAF | None available | n/a | RB YPC change | As NFL | n/a | Closed: sample and opt-out confounding |

---

## 9. Spec: feature, shadow output and promotion criteria

### 9.1 Feature definitions (exact)

For player *i* before game *g*, using only games with tip before *g*'s prediction timestamp:

- `R3` = the marker over *i*'s last 3 games, weighted by opportunity (sum of numerator / sum of denominator: minutes, attempts, carries, targets, starts).
- `B10` = the same over the 10 games before those (NFL: 8; MLB: 8 starts). Requires `n_base ≥ 5` (NFL ≥ 3).
- `change = R3 − B10`; `change_z = change / SD_sport`, where SD_sport is the pooled SD of `change` in the training window. This run's values: NBA rim + FTA per 36: 2.80; NBA drives per 36: 1.34; NHL attempts per game: 1.32; NFL QB air yards per attempt: 1.49; RB yards per carry: 1.28; WR/TE air yards per target: 3.33; NCAAB (2PA + FTA) per 40: 3.72; MLB velocity: start-to-start SD 0.64 mph (CLA-259).
- Eligibility: NBA/NCAAB 15+ average minutes in both windows; NHL base attempts ≥ 1.5 per game; NFL per-game volume floors QB 15 attempts, RB 5 carries, WR/TE 2 targets; MLB per CLA-259.
- `flag` = `DECLINE` if `change_z ≤ −1`, `GAIN` if `change_z ≥ +1`, `STEADY` otherwise, `MISSING` if not eligible.

### 9.2 Pseudocode / prototype (Python, **not executed**: `python3` is refused in this runner; the jq in `CLA-540_scripts/README.md` is the reference)

```python
from dataclasses import dataclass
from typing import Optional, Sequence

SD_SPORT = {  # pooled SD of change, CLA-540 training windows
    ("NBA", "rimfta36"): 2.80, ("NBA", "drv36"): 1.34,
    ("NHL", "att_pg"): 1.32,
    ("NFL", "qb_ay_att"): 1.49, ("NFL", "rb_ypc"): 1.28, ("NFL", "wr_ay_tgt"): 3.33,
    ("NCAAB", "int40"): 3.72,
    ("MLB", "fb_velo"): 0.64,
}

@dataclass
class Game:
    tip_utc: str      # ISO, strictly before the prediction timestamp
    num: float        # marker numerator (e.g. rim + FTA, air yards, rush yards)
    den: float        # opportunity (minutes, attempts, carries, targets)

def pooled(rate_games: Sequence[Game], scale: float) -> Optional[float]:
    den = sum(g.den for g in rate_games)
    return None if den <= 0 else sum(g.num for g in rate_games) / den * scale

def stuff_change(history: Sequence[Game], asof_utc: str, sport: str, marker: str,
                 scale: float = 1.0, n_recent: int = 3, n_base: int = 10,
                 min_base: int = 5) -> dict:
    past = sorted((g for g in history if g.tip_utc < asof_utc), key=lambda g: g.tip_utc)
    if len(past) < n_recent + min_base:
        return {"flag": "MISSING", "why": "FEW_GAMES"}
    recent = past[-n_recent:]
    base = past[-(n_recent + n_base):-n_recent]
    r3, b10 = pooled(recent, scale), pooled(base, scale)
    if r3 is None or b10 is None:
        return {"flag": "MISSING", "why": "ZERO_OPPORTUNITY"}
    ch = r3 - b10
    z = ch / SD_SPORT[(sport, marker)]
    flag = "DECLINE" if z <= -1 else "GAIN" if z >= 1 else "STEADY"
    return {"recent_value": r3, "base_value": b10, "change": ch,
            "change_z": z, "flag": flag, "recent_n": len(recent), "base_n": len(base)}
```

Shadow writer rule: compute for every candidate leg at pool-build time, write one row, and **never** change a price, rank or selection. `action` is always `"none"`.

### 9.3 Shadow output schema `cla540.xsport.stuff_change.shadow.v1`

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `cla540.xsport.stuff_change.shadow.v1` |
| `asof_utc` | str | Pool-build timestamp; every input game must tip before it |
| `sport` | str | NBA / NHL / NFL / NCAAB / NCAAF / MLB |
| `event_id`, `ticker`, `side`, `rung` | str/str/str/num | Kalshi leg identity (Dabble: slip leg id) |
| `player_id`, `player_name` | str | |
| `price_mid`, `price_ask`, `model_p` | num | Mid is the leg probability (standing finding) |
| `marker` | str | e.g. `rimfta36`, `att_pg`, `rb_ypc`, `fb_velo` |
| `recent_value`, `base_value`, `recent_n`, `base_n` | num/int | |
| `change`, `change_z`, `flag` | num/num/str | §9.1 |
| `mlb_tilt_logodds` | num or null | MLB only: frozen CLA-307 0.16/mph tilt, for gate P6 scoring |
| `action` | str | always `none` |
| `source_files` | list[str] | Paths, no secrets |
| `outcome`, `hit`, `graded_utc` | num/int/str | Filled by the grader after settlement |

### 9.4 Promotion criteria (all required; none is met today)

1. **Forward only:** at least 1,500 graded 85c+ legs per sport collected after the shadow starts (MLB: CLA-307 gate P6's 8,000 quotes in 2027).
2. **Against the market:** offset slope against the Kalshi mid with the pre-registered sign (decline → over legs miss more), date-clustered t ≥ 3.0, and the same sign in both calendar halves.
3. **Placebo:** the same slope with `change_z` shuffled within slate date has |t| < 1.
4. **Calibration:** walk-forward Brier improvement against the mid in the 85c+ zone, and reliability within ±1 point in every 5-point price band from 85c to 100c.
5. **Ticket level:** a date-paired replay of the switch-player rule (never a tighter rung) beats a placebo veto on winning-ticket count (the CLA-448 design), *PROT kept on every YES prop.
6. **Ledger:** counted in the multiple-testing ledger (this brief: about 90 looks, §10), Holm-adjusted across the family, one untouched holdout slate kept.
7. **Blaine has seen it and said yes.**

---

## 10. Multiple-testing ledger entry

Looks in this brief, counted generously: NBA persistence 3, mechanism 12, legs 11 slopes + 13 cells + 2 Brier; NHL persistence 2, mechanism 4, legs 2 slopes + 3 cells + 4 pmf cells; NFL persistence 3, mechanism 9, RB eras/seasons 9, RB vs model 4 slopes + 2 cells + 4 Brier; NCAAB persistence 1, mechanism 5, cells 3; MLB persistence 1. **About 90 looks.** The Holm threshold at 90 looks is |z| ≈ 3.5. The largest non-persistence statistics are mechanism-level (NFL RB carries z 3.34, NCAAB minutes z 3.27). Both fall short of the threshold and neither survives against the model or a market. The largest leg-level |z| is 1.98 (NFL RB 2026, wrong sign). **Nothing passes.**

Hypothesis-family status: `cross_sport_stuff_decline_proxy` = **closed** (NBA, NHL, NFL, NCAAB, NCAAF). `mlb_velocity_decline` = unchanged (shadow under CLA-259 P1 and CLA-307 P6). S540-1 (gainer NO-ceiling mirror) = ledger note, no gate. Sunset: if any true tracking feed lands, run the §8 plan once as a new pre-registered test.

---

## 11. Caveats

- The NBA history has schedule gaps (344 of the games played have summaries), so a "last 3 games" window can span more than three team games. This adds noise; it does not bias toward a null in any obvious way.
- NHL markers are per game, not per 60 (no TOI on disk), so a TOI cut and a rate drop are mixed. The production pmf comparison is still fair because the pmf faces the same limitation.
- `ols` standard errors are iid, not clustered; with player-games spread across many players and dates, clustering would widen them, which strengthens the nulls. Leg slopes are date-clustered.
- The NBA Kalshi panel covers 23 slates in December. The halves split shows sign flips, so these cells are short-sample by construction.
- The NFL RB comparison is against a research walk-forward model (CLA-081), not a market. The market test is blocked until rushing ladders are joined to outcomes.
- The persistence benchmark `3 / (3 + n_base)` assumes equal reliability per game. Opportunity weighting (minutes, carries) shifts it a little. The MLB gap (0.74 against 0.28) is far outside that tolerance, and the others sit within 0.05 to 0.21 of it.

---

## 12. Reproduction

All extracts and exact program bodies: `research/claude_architect/reports/CLA-540_scripts/README.md`. Inputs reused (read-only): `CLA-067_scripts/pg.jsonl`, `CLA-053_scripts/nba_panel_box.jsonl`, `CLA-068_scripts/games.jsonl`, `CLA-068_scripts/joined.jsonl`, `CLA-511_scripts/nhl_legs511.jsonl`, `CLA-066_scripts/pg.jsonl`, `CLA-081_scripts/preds.jsonl`, `CLA-259_scripts/ev.jsonl`, `data/cbb/summaries/*.json`. Related MLB work: `cla-169_…`, `cla-259_…`, `cla-307_…`, `cla-354_…`, `cla-448_…` in this folder.
