# CLA-538: Cross-sport transfer of barrel % and pull-air-ball % vs park and wind (catalog MLB-03)

**Worker:** Claude Architect, worker 6. **Written:** 2026-12-28, 01:19–01:50 PT. **Status:** research only. Nothing here touches live code, bets, RFQs or Dabble slips.
**Runner facts:** `python3` needed approval and was refused, so every number below comes from inline `jq` over JSON/CSV files. No SQLite database was opened. Results for games on or after Dec 27, 2026 are excluded everywhere: NFL data stops at 2025, and the NBA, NCAAB and NHL filters cut at `d < 2026-12-27`.
**Programs and extracts:** `research/claude_architect/reports/CLA-538_scripts/` (README lists every stage verbatim).
**Team roles:** Devon built the tests, Maya red-teamed them (§10), and Sora's contrarian items are in §11.

---

## 0. Verdict

The MLB-03 idea is "a hitter's contact trait (barrels, pulled fly balls) **interacts** with the environment (park, wind toward the pull field)." Read that way, it transfers to **no** core sport as a leg-selection signal. The interaction term is null wherever it can be measured. The only environmental effect that is large and persistent is NFL wind as a **main effect** on passing yards. It does not depend on the passer's depth trait, CLA-026 had already found it, and it is untestable against Kalshi asks because no 2026 weather exists on disk.

| Sport | Analog tested | Data | Result | Verdict |
|---|---|---|---|---|
| **MLB** (origin) | barrel / pull-air × park × wind | six prior studies (CLA-032/167/257/352/446/497, FBQ-530/833) | Team-level wind and park are null beyond the close. The batter pull-side × signed crosswind term is still unmeasured because pitch-level Statcast is archived. | **Settled null at team level.** The one open cell is still blocked on data (§3.6). |
| **NFL** | QB depth trait (as-of aDOT) × game wind on passing yards | 3,374 QB-games 2020–25 | Wind main effect: 15+ mph −25.4 ± 5.9 yd (2021–23) and −32.7 ± 8.5 (2024–25) against a market-scaled baseline. **Depth × wind interaction +1.9 ± 8.3 yd (z 0.2), wrong sign for the hypothesis.** Deep passers do not lose more. | **Interaction KILL.** Main effect real, already known (CLA-026), and pricing against asks is untested. Shadow flag only (§5). |
| **NCAAF** | same as NFL | no weather field in ESPN `gameInfo` (venue and attendance only) | not testable | **Spec only.** Expect the NFL pattern: main effect without interaction. |
| **NBA** | arena three-point "park factor" (home-game minus road-game 3P%) | 1,234 games 2025-26 + 344 games 2026-27 | split-half r 0.13; **cross-season r −0.14** (2P placebo +0.20); SD 1.33 pp, equal to binomial noise | **KILL** |
| **NCAAB** | venue three-point park factor | 2,761 games 2026-27, 140 teams | **split-half r 0.006** (2P placebo 0.07; 3PA-rate 0.09) | **KILL** (and NCAAB is excluded from live tickets anyway) |
| **NHL** | rink "shot-quality recording" factor (inner-slot share of unblocked attempts, home minus road) | 600 games 2026-27, 32 teams | **split-half r −0.11**. Only on-goal share persists (r 0.28), which is the known NHL-03 scorer effect, already priced per CLA-336/430/522. | **KILL** |

**Tests run here:** 21 looks (ledger in §9). **Promotions:** 0. **Dollars at stake from this brief:** $0. Every flag is log-only.

---

## 1. What MLB-03 claims, and what is already settled

The catalog row (`research/discovery/niche_micro_stats_catalog.md:99`) defines two batter features:
- barrels / batted balls (Statcast `launch_speed_angle == 6`);
- pulled fly balls and line drives / batted balls, using handedness and spray angle.

Wind is projected onto the home-plate-to-centre-field axis and onto the batter's pull side, and zeroed for closed roofs. The target uses are 90%+ Protected YES floors, the Blow-Up Veto and Dabble prop edges.

Prior MLB evidence:

| Brief | Finding |
|---|---|
| CLA-032 / CLA-167 | Park, wind and power-proxy tilts on 15,972 NO-Over ceiling and 11,979 YES-Over floor legs are null against the market-only model. Power × park made ceilings *worse* (z 2.7). |
| CLA-257 | Wind toward a hand's pull line = 0.866 × centre-field wind ∓ 0.5 × sideways wind. The specialist model already carries `wind_out` and unsigned `wind_cross`, so the only new information is batting side × *signed* crosswind. 8+ mph toward a pull field occurs in 10.9% of open-air games. |
| CLA-352 | The wind-out veto and the wind-aware rung both fail. The flag is partly an Oracle Park label. Confirming a 1.35-point shortfall at t ≥ 3 needs about 3,200 flagged games (eleven seasons). |
| CLA-446 / CLA-497 | Post-mortem: one placed MLB ticket (a 9-leg moneyline construction). K park cells reverse under select-on-H1. |
| FBQ-530 / FBQ-833 | True-barrel coefficients are +0.02 to +0.04 runs per SD beyond the close. The 35-feature batter model with barrel × park/wind terms lost to its 17-feature base. |

**Transferable abstraction (what this brief tests):** for each sport, does *(persistent player or venue trait) × (environment)* move a leg's hit probability beyond the main effects the market already prices? Three parts must each hold:

1. **Mechanism:** the environment changes the stat.
2. **Interaction:** the change scales with the player trait. This is the "barrel/pull" part.
3. **Persistence:** the trait or venue factor is stable enough to know in advance.

Indoor sports have no wind, so their only analog is a venue "park factor" on the stat's quality, and part 3 decides it.

---

## 2. Sport-by-sport analog map

| Sport | "Barrel / pull-air" trait | "Park / wind" environment | Leg it would move | Data on disk |
|---|---|---|---|---|
| MLB | barrel %, pulled-air % by hand | park HR factor, wind toward the pull line | batter HR/TB NO ceilings, total NO-Over boosters | team level only; pitch-level Statcast archived |
| NFL | QB aDOT, deep-attempt share, long-completion rate | game wind, roof | QB pass-yard *PROT YES floors, WR yard floors, game-total NO-Over boosters | nflverse weekly player stats + `nfl_games.csv` wind (blank for all of 2026) |
| NCAAF | same | wind | same | no weather in ESPN summaries |
| NBA | 3PA-heavy shooter | arena "shooting background" factor | threes floors (*PROT), points | 2025-26 play text, 2026-27 box |
| NCAAB | same | venue factor | (excluded from live tickets) | 2026-27 ESPN summaries |
| NHL | slot / high-danger shooter | rink coordinate-recording bias | SOG / points floors | CLA-514 slot extract (raw play-by-play folder gone) |

---

## 3. Executed tests

### 3.1 NFL: wind × QB depth on passing yards (the closest physical analog)

**Rows:** 3,374 QB-games with 15+ attempts, 2020–2025 (`nfl_asof.jsonl`). Analysis rows: seasons 2021–25 with 4+ prior games (2,583). Wind buckets: E enclosed (dome or closed), C 0–9 mph, W 10–14, S 15+, U outdoor with blank wind (2022–23 gaps; excluded).

**As-of features (strictly prior games):**
- `adot` = (prior air yards + 200 × league aDOT) / (prior attempts + 200);
- `ypa` with k = 300;
- `ppg` = passing yards per game with k = 4.
- Tercile cuts on `adot`: 7.64 and 8.09.

**3.1.1 Mechanism.** Passing yards against the QB's as-of per-game mean, 2021–25 pooled:

| Bucket | n | Realised aDOT | As-of aDOT | YPA − as-of | **Pass yd − as-of ppg** | Game total − close |
|---|---|---|---|---|---|---|
| E (indoor) | 815 | 7.82 | 7.81 | +0.18 | −1.5 ± 2.6 | +1.5 |
| C (0–9 mph) | 967 | 7.74 | 7.93 | +0.05 | −4.8 ± 2.3 | +1.4 |
| W (10–14) | 356 | 7.84 | 7.91 | −0.13 | **−14.4 ± 3.6** | −1.2 |
| S (15+) | 175 | 7.63 | 7.95 | −0.54 | **−33.1 ± 5.1** | −2.2 |

Against a market-scaled baseline (`py ~ a + b·ppg·itt/22.6`, fit on E+C games inside each half, `res_nfl_halves.json`):

| Half | C | E | W | S |
|---|---|---|---|---|
| 2021–23 | −1.3 ± 3.2 (489) | +1.4 ± 3.3 (459) | −8.9 ± 4.8 (214) | **−25.4 ± 5.9 (107)** |
| 2024–25 | −2.5 ± 3.2 (478) | +3.3 ± 3.8 (356) | −11.6 ± 5.3 (142) | **−32.7 ± 8.5 (68)** |

The effect has the same sign and size in both halves, and it survives the implied team total. It agrees with CLA-026's −23.2 team passing yards [−32.8, −13.3] for wind ≥ 15. **This is the main effect, not the MLB-03 idea.**

**3.1.2 Transfer interaction: do deep passers lose more?** (`res_nfl_depth_x_wind.json`; residual to the averaged baseline; "windy" = W + S)

| Period | Depth tercile | Calm/indoor resid | Windy resid | Wind drop |
|---|---|---|---|---|
| 2021–23 | hi aDOT | +3.5 ± 3.9 (316) | −13.9 ± 6.7 (112) | −17.5 |
| 2021–23 | lo aDOT | +5.8 ± 3.8 (309) | −14.2 ± 7.2 (88) | −20.0 |
| 2024–25 | hi aDOT | −8.1 ± 4.3 (260) | −26.6 ± 7.6 (83) | −18.5 |
| 2024–25 | lo aDOT | −4.1 ± 3.8 (298) | −23.5 ± 7.7 (76) | −19.4 |
| **Pooled** | **hi − lo interaction** | | | **+1.9 ± 8.3 yd (z 0.2)** |

- Realised aDOT, windy minus calm: hi +0.01, mid −0.08, lo −0.10 air yards per attempt. Wind barely changes *how deep* QBs throw; it lowers completion value across the board.
- Long completions (40+) per game, windy minus calm: hi −0.10, lo −0.07.

**The barrel/pull analog (exposure scales with the trait) is absent in NFL.**

**3.1.3 Mirror check (EE² axis 3): does wind push yards to RB rushing?** From `CLA-081_scripts/feat.jsonl`, RB rows 2021–25, n = 5,396: rush yards against the L8 mean are C −1.4 ± 0.7, E −0.9 ± 0.8, W −0.3 ± 1.2, S −3.1 ± 1.6. Carries are flat (S −0.17 ± 0.29). There is **no mirror booster**: passing yards lost to wind are not reallocated to RB floors. That fits game totals running under.

**3.1.4 Game-total booster check.** Game total minus close (game level):

| Half | 15+ mph | 10–14 mph |
|---|---|---|
| 2021–23 | −4.5 ± 1.5 (58 games) | −1.4 ± 1.1 |
| 2024–25 | +0.7 ± 2.1 (36 games) | −0.2 ± 1.4 |

The under-lean is **unstable**, which matches CLA-086's "wind bucket table did not beat the pooled table."

**3.1.5 Walk-forward floor rungs** (`res_nfl_floor_wf.json`). Train the baseline and its residual quantile on calm/indoor games in the training seasons. Set the rung at the 10th (nominal 90%) or 20th (80%) residual percentile. Score the held-out seasons with a flat probability against a per-bucket probability learned in training.

| Fold | Rung | Test hit E / C / W / **S** | Brier flat | Brier wind | Δ (wind − flat) |
|---|---|---|---|---|---|
| A: train 21–23 → test 24–25 | 90% | 90.2 / 87.0 / 86.6 / **73.5 % (n 68)** | 0.11268 | 0.11167 | −0.00102 ± 0.00044 (z −2.3, better) |
| A | 80% | 78.7 / 75.9 / 73.9 / **57.4 %** | 0.18770 | 0.18458 | −0.00312 ± 0.00110 (z −2.8, better) |
| B: train 24–25 → test 21–23 (backward; stability only) | 90% | 91.7 / 90.4 / 88.8 / **88.8 % (n 107)** | 0.08628 | 0.08791 | +0.00163 ± 0.00084 (z +1.9, worse) |
| B | 80% | 84.1 / 82.4 / 79.0 / **70.1 %** | 0.15158 | 0.15182 | +0.00024 ± 0.00164 (null) |

Pooled over both test sets, a nominal-90% floor in 15+ mph wind hit **82.9%** (n 175) against **88.7%** in calm open air (n 967): a 5.8 ± 3.0 pp gap, z ≈ 1.9.
- The forward fold improves Brier at z 2.3–2.8.
- The reverse fold over-corrects, because the 2024–25 bucket estimate (n 68) was too pessimistic for 2021–23.
- **The gate requires t ≥ 3 in a forward fold and agreement in both halves, so it fails.**

The baseline here is a box-score model, not the Kalshi ask, so even the gap that did show up says nothing yet about whether asks price wind.

**3.1.6 Kalshi exposure.** CLA-453's placed-leg table holds 45 unique `KXNFLPASSYDS` / `KXNFLPASSYDSPROT` legs across 13 games, Dec 14–26. `nfl_games.csv` wind is blank for all of 2026, ESPN `gameInfo.weather` is null, and no production forecast cache (`weather_*.json`) exists under `models/` or `research/nfl_specialist/`. **The ask-pricing question cannot be answered on disk.** Production `models/v2/nfl/v4_context.py:64-67` fetches an Open-Meteo forecast at kickoff, but line 123 marks it as explanatory context, not a model column. The incumbent mean therefore does not use wind; whether Kalshi asks do is unknown.

### 3.2 NCAAF

ESPN summaries in `data/raw/cfb/summary/` carry `gameInfo.{venue, attendance}` only. `data/raw/cfb/games.jsonl` has no weather field (checked through CLA-062/528 notes). **Not testable.**

Expected transfer from NFL: a passing-yard main effect, probably larger (more open-air stadiums, more wind exposure at altitude, younger QBs). The depth interaction is expected to be null. Test plan in §6.3.

### 3.3 NBA: arena three-point park factor

The factor is the classic park-factor form. For team t, it is both teams' 3P% in t's home games minus both teams' 3P% in t's road games. This cancels t's own shooting and defence, leaving venue plus noise (`res_nba_venue.json`). 30 teams, about 41 home games in 2025-26 and 11.5 in 2026-27.

| Statistic | r |
|---|---|
| 2025-26 split-half (alternating games), 3P% factor | 0.13 |
| 2025-26 split-half, 3PA-rate factor | 0.12 |
| **Cross-season 3P% factor (2025-26 → 2026-27)** | **−0.14** |
| Cross-season 2P% factor (placebo) | +0.20 |
| Cross-season 3PA-rate factor | +0.16 |

The SD of the 2025-26 factor is 1.33 pp. The binomial SD of a home-minus-road difference with about 2,750 attempts a side is √2 × √(0.36·0.64/2,750) ≈ 1.29 pp. **The whole spread is sampling noise.** The 2025-26 parse undercounts threes by about 10% (play text). That leaves the within-season contrast unbiased but adds a little noise. It cannot explain a negative cross-season r. This agrees with CLA-522 (arena assist factor r 0.08 across seasons). **KILL.**

### 3.4 NCAAB: venue three-point park factor

2,761 games, 2026-27, non-neutral and before Dec 27 PT. 140 teams with 6+ home and 4+ road games (`res_ncaab_venue_split.json`):

| Statistic | Split-half r |
|---|---|
| 3P% venue factor | **0.006** |
| 2P% factor (placebo) | 0.071 |
| 3PA-rate factor | 0.085 |

The SD of the half-sample factor is 5.8 pp, as expected from about three games of about 45 attempts per side. Home-minus-road 3P% averages −0.6 pp, which is the buy-game schedule mix CLA-522 flagged. **KILL.** NCAAB legs stay off live tickets in any case.

### 3.5 NHL: rink shot-quality recording factor

The closest NHL analog to "park × batted-ball quality" is the rink-level bias in where shots are *recorded* (the known x/y coordinate bias that MoneyPuck-style xG models correct). Using `CLA-514_scripts/nhl_slot_games.jsonl` (600 games, 32 teams, about 18.8 home games each):

| Factor (home minus road) | Split-half r |
|---|---|
| Inner-slot share of unblocked attempts (mean 27.2%, SD 2.1 pp) | **−0.11** |
| On-goal share of attempts | 0.28 |
| Attempts per game | −0.16 |

Only the on-goal share persists. That is the NHL-03 arena scorer effect, already tested six times (CLA-336, 430, 522: priced, null on Kalshi SOG legs). Slot location recording does not persist within a season. CLA-514 and CLA-120 already found inner-slot share and xG tail features null against the production pmf and the mid. **KILL.**

### 3.6 MLB (origin sport)

There is no new MLB test. Nothing restorable has appeared since CLA-497:
- Pitch-level Statcast with `hc_x`, `hc_y` and `launch_speed_angle` is still archived (one readable day, `samples/sc.csv`).
- There is no 2026 schedule-weather pull.
- There are no batter-row predictions.

The only untested cell is the batter-side NO home-run / total-bases ceiling × signed crosswind toward the pull field (CLA-257 identity). It has no live outlet, because the placer drops every player NO ceiling and MLB has no vetted tail-total NO floors (CLA-352). It stays a spec (§6.1) until the Statcast restore lands.

---

## 4. Impact on winning each parlay leg

| Leg type | Effect of this family | Recommendation |
|---|---|---|
| **Protected star floors (*PROT YES)** | The NFL QB pass-yard floor in 15+ mph wind hit 82.9% against 88.7% calm at a box-model 90% rung. The gap does not clear the gate, and its pricing against the ask is unknown. Other sports: none. | Log-only pre-bet **warning** `W538_NFL_WIND15_PASSFLOOR`. Under the standing switch-player rule, a builder would prefer another game's QB floor over a tighter rung on the same QB. No live change without Blaine's yes. |
| **Right-tail breakouts** | No trait × environment lift anywhere. Deep passers do not gain or lose extra in wind; NBA/NCAAB venues do not lift threes. | None. |
| **Independent extreme tail-total / spread boosters** | NFL 15+ mph game-total under-lean flips sign between halves. The MLB wind-out veto is dead (CLA-352). NHL rink factors are null. | None. Booster vetting stays on the existing line-relative offsets. |
| **Dabble 16-leg accuracy** | The only candidate is avoiding QB passing-yard overs in 15+ forecast-wind games. It is the same unconfirmed main effect, and Dabble lines likely move with wind. | Advisory only, for Blaine's own slips. No research change enters Dabble until Blaine says yes. |
| **Combo multiplier efficiency** | No same-game structure was found. Wind lowers passing yards without lifting RB rushing (mirror null), so there is no "wind stack." | None. |
| **Pre-bet / post-mortem audit** | Useful as a tag. Wind ≥ 15 at kickoff is a cheap, objective explainer for NFL pass-yard misses. | Add `env538` tag fields to the post-mortem schema (§7). Log-only. |

---

## 5. Shadow lead retained (one)

**S538-1, NFL wind-15 passing floor.** The claim is that a QB passing-yard floor YES leg in an open-air game with forecast wind ≥ 15 mph misses more often than its ask implies.

**Evidence for:**
- The main effect is −25 to −33 yd in both halves, survives the implied team total, and agrees with CLA-026.
- The forward-fold Brier gain is z 2.3–2.8.

**Evidence against:**
- The reverse fold is worse (z +1.9).
- The gap is measured against a box model, not the ask.
- The wind used is the game-time observation (a mild look-ahead relative to a pregame forecast).
- n is about 35 qualifying QB-games a season.

**Status:** shadow, $0. It is the same family as CLA-026's untested "physics real, pricing unknown." It is retained only because the forward test is cheap once a forecast cache exists.

---

## 6. Feature definitions, thresholds and test plans

### 6.1 MLB (origin, still blocked)

- `pull_air_rate_b` = (batter's prior pulled FB+LD) / prior batted balls. Pulled means spray angle `atan2(hc_x − 125.42, 198.27 − hc_y)` in degrees, < −15° for RHB and > +15° for LHB. Shrink k = 150 BBE toward the league hand mean.
- `barrel_rate_b` = prior `launch_speed_angle == 6` / prior BBE, k = 150.
- `w_pull` = 0.866 · w_cf − 0.5 · w_lat (RHB) or 0.866 · w_cf + 0.5 · w_lat (LHB), using CLA-257 `gw.jsonl` conventions; 0 if the roof is closed.
- Flag: `pull_air_rate_b` in the top tercile AND `w_pull ≥ 8 mph`.
- Test: walk-forward by season (2023 → 2024 → 2025) on batter NO HR and TB ceilings priced by the specialist model. Score Brier against model-only and against the Kalshi mid where one exists.
- Needs the Statcast restore and a 2026 schedule-weather pull.

### 6.2 NFL (S538-1)

- `wind_fc_mph`: Open-Meteo forecast `wind_speed_10m` at the kickoff hour, issued at least 2 h before kickoff (`v4_context.py` already builds this URL; the cache must persist). 0 if roof ∈ {dome, closed}.
- `qb_adot_asof`: shrunk prior aDOT, k = 200 attempts (S2). It is retained only for the interaction null re-check.
- Flag `W538_NFL_WIND15_PASSFLOOR` = leg series ∈ {KXNFLPASSYDS, KXNFLPASSYDSPROT}, side YES, `wind_fc_mph ≥ 15`, open air.
- Secondary flag at 10–14 mph (`W538_NFL_WIND10`), log only.
- Forward test against the Kalshi mid on every 2027 regular-season pass-yard rung. Use the last pre-kick mid, and score hit rate, calibration by mid decile, and Brier against the mid.

### 6.3 NCAAF

Same as 6.2, with a per-stadium lat/lon table from the ESPN venue id. The first step is a data pull: Open-Meteo archive for the 2026 season (313 games) to measure the main effect against the ESPN close before any leg work.

### 6.4 NBA / NCAAB / NHL

Closed. Any re-open needs a cross-season r ≥ 0.4 on the venue factor with a placebo below it. None of the three came within 0.3 of that.

---

## 7. Prototype

### 7.1 Annotator (jq, single line; runs on any leg pool with a pre-joined `wind_fc_mph`)
```
jq -c 'select(.sport=="nfl") | . + {env538:{wind_fc_mph:(.wind_fc_mph // null), roof:(.roof // null), flag:(if ((.se // "")|test("^KXNFLPASSYDS")) and (.sd=="yes") and (.roof != "dome") and (.roof != "closed") and ((.wind_fc_mph // 0) > 14.99) then "W538_NFL_WIND15_PASSFLOOR" elif ((.se // "")|test("^KXNFLPASSYDS")) and ((.wind_fc_mph // 0) > 9.99) then "W538_NFL_WIND10" else null end), version:"cla538.env.v1"}}' pool.jsonl
```

### 7.2 Python port (unexecuted; `python3` refused in this runner)
```python
WIND15, WIND10 = 15.0, 10.0
PASS_SERIES = ("KXNFLPASSYDS", "KXNFLPASSYDSPROT")

def env538(leg: dict) -> dict:
    """Log-only environment tag. Never changes selection or price."""
    if leg.get("sport") != "nfl":
        return {"flag": None, "version": "cla538.env.v1"}
    roof = leg.get("roof")
    w = leg.get("wind_fc_mph")
    open_air = roof not in ("dome", "closed")
    is_pass = str(leg.get("se", "")).startswith(PASS_SERIES)
    flag = None
    if is_pass and open_air and w is not None:
        if leg.get("sd") == "yes" and w >= WIND15:
            flag = "W538_NFL_WIND15_PASSFLOOR"
        elif w >= WIND10:
            flag = "W538_NFL_WIND10"
    return {"wind_fc_mph": w, "roof": roof, "flag": flag, "version": "cla538.env.v1"}
```
Test cases to add when Python is available:
- dome at 20 mph → None;
- YES at 15.0 → WIND15;
- NO at 15 → WIND10 (informational);
- missing wind → None;
- non-pass series → None;
- NCAAB → None.

### 7.3 Shadow output schema `cla538.env.v1` (one row per leg, written pre-bet, graded post-game)

| Field | Type | Meaning |
|---|---|---|
| `ts_pre` | ISO-8601 PT | time the row was written (must precede kickoff) |
| `ticker`, `se`, `sd`, `game` | str | Kalshi leg identity |
| `mid_pre`, `ask_pre`, `width_pre` | float | last pre-bet quote |
| `wind_fc_mph`, `wind_fc_issued` | float, ISO | forecast value and issue time |
| `roof` | str | dome / closed / open / outdoors |
| `qb_adot_asof` | float | for the interaction re-check |
| `flag` | str or null | W538_NFL_WIND15_PASSFLOOR / W538_NFL_WIND10 |
| `placed` | bool | was the leg on a live ticket (never because of this flag) |
| `y` | 0/1/null | settled outcome (filled post-game) |
| `wind_obs_mph` | float | game-time observation, for forecast-error audit |

---

## 8. Promotion criteria

All must hold. Then Blaine must see the result and say yes.

1. **Forward t ≥ 3.0** on flagged legs: (mean mid − hit rate) / SE, with SE clustered by game, measured on legs written to the shadow file *before* kickoff in a season not used for design (2027 NFL or later).
2. **Brier against the mid improves** for an adjustment `p = mid − δ` with δ fit on the first half of the forward season and scored on the second half. Both halves must show the same sign.
3. **Placebo:** the same flag on NO-side pass-yard legs must show the mirror sign, and on indoor games it must be null.
4. **Interaction re-check stays null or turns positive.** If deep passers ever show extra loss at z ≥ 2, re-open the MLB-03-style interaction as a separate ledger entry.
5. **Power:** suppose the true gap against the mid equals the box-model gap (5.8 pp at p ≈ 0.9). Then n ≈ (3 · 0.31 / 0.058)² ≈ 260 independent game-level legs are needed. At about 35 qualifying QB-games a season that is about 7 seasons. A 3 pp residual gap needs about 25 seasons. **Realistically this never promotes from leg outcomes.** Its value is as an audit tag, plus a possible rule *if* it shows a large forward gap early (at least 8 pp at n ≥ 130 would pass).

---

## 9. Multiple-testing ledger (this brief)

| # | Sport | Look | Stat | Result |
|---|---|---|---|---|
| 1 | NFL | wind bucket mechanism, pass yards vs as-of | S −33.1 ± 5.1 | real (main effect) |
| 2 | NFL | same vs market-scaled baseline, 2021–23 | S −25.4 ± 5.9 | real |
| 3 | NFL | same, 2024–25 | S −32.7 ± 8.5 | real |
| 4 | NFL | depth × wind interaction, pooled | +1.9 ± 8.3 | null |
| 5 | NFL | interaction 2021–23 | +2.5 | null |
| 6 | NFL | interaction 2024–25 | +0.9 | null |
| 7 | NFL | game total vs close, 15+ mph, two halves | −4.5 / +0.7 | unstable |
| 8–11 | NFL | floor WF, 2 folds × 2 rungs | z −2.3, −2.8, +1.9, +0.1 | mixed, fails |
| 12 | NFL | RB rushing mirror | S −3.1 ± 1.6 | null |
| 13–15 | NCAAB | venue 3P%, 2P placebo, 3PA rate split-half | 0.006 / 0.07 / 0.09 | null |
| 16–19 | NBA | split-half 3P%, 3PA rate; cross-season 3P%, 2P placebo, 3PA rate | 0.13 / 0.12 / −0.14 / 0.20 / 0.16 | null |
| 20–21 | NHL | rink slot share, attempts/game (on-goal share = NHL-03 known) | −0.11 / −0.16 (0.28) | null |

Total: 21 looks. At family-wise α = 0.05 with Bonferroni over 21 looks, the bar is |z| ≥ 3.0. Only the already-known NFL wind main effect clears it (looks 2 and 3 inverse-variance pooled: −27.8 ± 4.9 yd, z −5.7); nothing about the transfer idea does.

---

## 10. Maya's red-team notes (defects and limits found)

1. **Observed, not forecast, wind.** `nfl_games.csv` wind is the game-time report. A pregame forecast is noisier, so the real-time flag would be weaker than §3.1. The forward test must use the forecast (§6.2).
2. **The baseline is not the market.** The implied team total absorbs some wind (it is lower in windy games: 21.8 against 22.5), but QB prop lines may absorb more. Nothing here shows asks misprice wind.
3. **Shrinkage targets use pooled 2020–25 league means** (S2). This is a level leak only; it cannot create a wind contrast.
4. **NBA 2025-26 play-text threes undercount by about 10%.** The contrasts are within-season, so the level bias cancels, but a venue-specific parse failure would add noise. It cannot produce the negative cross-season r on its own.
5. **Fold B is backward in time.** It is reported as a stability check, not as walk-forward evidence.
6. **Two jq bugs were caught and fixed before any number was used.** The first was a `tonumber?` silent row drop that kept only 2,004 of 3,374 QB-games. The second was a tercile index taken from the wrong array, which put 97% of rows in one tercile. Both are documented in the scripts README.
7. **The NHL raw play-by-play folder (`research/nhl/cos050_cos051_2026-12-22/phys/`) no longer exists.** The test used CLA-514's per-player slot extract, which fixes the slot definition at |x| 69–90 and |y| ≤ 10 ft.
8. **Holdout:** no Dec 27+ results were read. The NFL 2026 season (including week 16, Dec 24–28) was not used at all.

---

## 11. Sora's contrarian backlog items (for `research/dreamer/CONTRARIAN_BACKLOG.md`; not written there by this worker)

1. **Wind as a variance shock, not a mean shock.** Wind may widen the passing-yard distribution's left tail more than it moves the median, through drive-killing incompletions. Test the 10th-percentile shift against the median shift by bucket. If the shift lives in the tail, the floor-rung gap (5.8 pp) is larger than a mean-shift pricer would predict, and books that shift the line by the mean leave floor rungs rich.
2. **Kicker survival model.** Hazard of a missed FG by distance × crosswind component (needs stadium orientation, which nflverse `stadium_id` plus a one-time bearing table would supply). The relevant legs are team-total NO-Over and game-total boosters on windy days.
3. **NCAAF altitude × tempo (cross-domain physiology).** High-altitude home teams (AFA, WYO, CSU, BYU, UTAH, NM) against sea-level visitors late in games: a fatigue analog to "park factor" that, unlike arena sightlines, has a physical mechanism. It needs the 2026 ESPN quarter scores (CLA-062 `gx.jsonl`) and a venue elevation table.

---

## 12. Reproducibility

- **Sources (read-only):**
  - `data/raw/nfl_games.csv`, `data/raw/nfl_week_2020..2025.csv`
  - `data/cbb/summaries/*.json`
  - `data/nba_factors/summary_slim/*.json`, `data/raw/nba_v2/summary/*.json`
  - `research/claude_architect/reports/CLA-514_scripts/nhl_slot_games.jsonl`
  - `CLA-081_scripts/feat.jsonl`
  - `CLA-453_scripts/legs453.jsonl` (count only)
  - `models/v2/nfl/v4_context.py` and `core.py` (grep only, not edited)
- **Outputs:** `CLA-538_scripts/` (extracts, `res_*.json`, README with the stage bodies).
- **Not done:** no database opened, no production file edited, no daemon touched, no RFQ, no bet, no commit.
