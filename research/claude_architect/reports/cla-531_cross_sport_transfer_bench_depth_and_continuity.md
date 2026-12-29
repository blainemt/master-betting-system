# CLA-531 — Cross-Sport Transfer: Bench Depth and Continuity

**Worker:** Claude Architect, Worker 3 · **Written:** 2026-12-28, 01:10–01:40 PT
**Status:** research only. No bets, no RFQs, no production code, no database opened, no commits.
**Catalog source:** `research/discovery/niche_micro_stats_catalog.md` row NCAAB-02 (bench depth and continuity; KenPom `Bench`, `Continuity`), with NCAAB-03 (bench-depth minutes stability) as its sibling.
**Scripts and outputs:** `research/claude_architect/reports/CLA-531_scripts/` (README lists every program).
**Holdout:** every input ends before 2026-12-27 (NHL through Dec 22, NFL through 2026 week 15, NCAAF through Dec 26, MLB 2026 legs through Sep 27). No result from Dec 27 or later was opened.

---

## 0. Bottom line

1. **The idea carries over to all six sports as a mechanism, but no version beats the market at the leg level.** Every analog has a real, measurable effect on the *process* (minutes, TOI, batters faced, rushing output). None of them improves walk-forward Brier against the Kalshi mid or against the production/model baseline by a promotable amount. **0 promotions; 0 live changes.**
2. **NBA and NCAAB** are already settled (CLA-160, 161, 250, 346): 301 + about 530 walk-forward tests were null. One NBA shadow lead remains: deep-bench star floors, YES 90c+, −12.7 ± 4.2 pp on the tracker panel. It stays unconfirmed (10 of 11 on the Dec 26 forward day; 13 of 19 misses come from three teams).
3. **MLB (new): bullpen state is the strongest new mechanism, and it is priced.** When yesterday's starter went short, the bullpen is tired and today's starter faces about 0.4 more batters. After an off day the bullpen is rested and the leash is shorter. On synthetic K floors (walk-forward baseline, 12,552 legs), the residual runs from −2.0 ± 0.9 pp after an off day to +1.2 ± 0.8 pp when yesterday's starter went short, in the same order in 2024 and 2025. **Against real 2026 Kalshi K-floor mids (3,887 legs) the gap shrinks to about 1.3 ± 1.7 pp, and Brier does not move (+0.18e-4, z 0.19).** Priced.
4. **NFL (new): offensive-line continuity moves RB rushing floors and nothing else.** With 3 or fewer of the top-5 linemen back, 80–97% rushing floors hit 86.4% against 87.9% rated (−1.5 ± 1.9). With all 5 back they hit 90.0% against 88.0% (+2.0 ± 1.1). The difference has the same sign in 5 of 5 seasons, but every season is small, and the walk-forward Brier gain is −0.72e-4 (z −0.28). It does not appear in team points or margin against the close. Shadow only. The gap is concentrated in underdogs (−4.7 ± 2.5 vs +2.0 ± 1.5), a post hoc slice.
5. **NHL (new): lineup churn and TOI concentration are null against the production pmf.** In 600 games, churn of 3+ skaters on SOG floors was −1.8 ± 2.9 (124 legs), and returning players were −5.8 ± 5.6 (42 legs). The high-churn under-lean on game totals is −0.50 ± 0.30 goals on 56 games, and only 29 games have a quoted total to compare against.
6. **NCAAF (cited CLA-062 plus a new totals pass):** absent production (bowl opt-outs) is priced into the line. The market charges 4.45 points per absent QB1. Absences do not push totals under (top tercile +2.8 ± 1.8 over the total). No power.
7. **Practical rule unchanged.** The Kalshi mid stays the leg probability. `*PROT` YES needs 96c+, NCAAB stays off live tickets, and switching player still beats moving to a tighter rung. Bench and continuity tags go into the pre-bet audit and post-mortem **as log-only fields** (schema §8). They are never used as filters or tie-breakers until a forward t ≥ 3.0 is reached.

---

## 1. What "bench depth and continuity" means in each sport

The catalog idea (NCAAB-02) has two parts:
- **Depth:** how much a team relies on non-core players. Short benches amplify foul trouble and fatigue, and they concentrate usage on stars.
- **Continuity:** how much of tonight's personnel and roles carries over from the reference period. Low continuity means the history behind a projection describes a different team.

| Sport | Depth analog | Continuity analog | Pregame-knowable when | Leg types it should touch |
|---|---|---|---|---|
| NBA | Competitive-game bench minute share; count of 10+ minute players | Starter changes; rotation overlap; player minutes SD | Injury report ~30 min pre-tip; starters at lineup lock | Star PROT points/rebounds floors; NO ceilings (research); totals |
| NCAAB | Bench minute share (KenPom `Bench` twin) | Returning-minutes share (KenPom `Continuity` twin), as-of snapshots | Season-level; injury news is thin | Tail totals, alt spreads (no live tickets) |
| NHL | TOI share of the top 9 skaters; top-6 forward share of forward TOI | Dressed-skater churn vs the previous game; player returning to the lineup | Morning skate and warmup line rushes (~1 h pre-puck) | SOG floors, points floors, tail totals |
| NFL | Snap concentration (already modelled via vacated share) | **Offensive-line continuity**: top-5 linemen by earlier snaps who played 50%+ last week | Friday injury report, Sunday inactives (90 min pre-kick) | RB rushing floors, team totals, spreads |
| NCAAF | Depth chart behind opt-outs | **Absent production share** (bowl opt-outs, portal) | Opt-out news days ahead; game-day scratches unknown | Spreads, totals, skill-position floors |
| MLB | **Bullpen state**: reliever batters faced on the previous 1–2 days, off days | Lineup continuity (not on disk) | Fully known the night before | Starter K floors (via leash), tail totals (NO Over) |

---

## 2. Data used (all read-only, jq only)

`python3` was refused in this runner, as usual. Every number below comes from inline `jq` over JSONL extracts. No SQLite, parquet decode or network call was used.

| Sport | Source (existing extracts) | Rows | New table built here |
|---|---|---|---|
| NBA | CLA-160 `tg_feat`, `legs_nba`; CLA-161 `nba_bench_state`, `nba_legs161`, `dabble_nba161`; CLA-250 `legs250_joined`; CLA-346 `legs346` | 688 team-games, 13,591 legs, 18,358 joined legs | none (results cited) |
| NCAAB | CLA-160 `tg_feat`, `legs_kal`; CLA-161 `ncaab_legs161`; `data/cbb/roster_continuity_snapshots.json` | 2,746 games, 11,889 legs | none (results cited) |
| NHL | CLA-517 `nhl_sk.jsonl` (21,600 skater-games, 600 games Sep 29–Dec 22); `nhl_joined.jsonl` (12,861 player-games with production v3 SOG/points pmf); CLA-068 `games.jsonl`; CLA-073 `nhl_espn_odds.jsonl` | | `nhl_tg531.jsonl` (1,200 team-games) |
| NFL | CLA-081 `preds.jsonl` (walk-forward rung probabilities, 2022 to 2026 week 15, with `olc`), `feat.jsonl`, `gm.jsonl` | 24,761 pred rows | outputs only |
| NCAAF | CLA-062 `gx.jsonl` (311 games to Dec 26), `att.jsonl` (who-sat shares) | 158 joined games | outputs only |
| MLB | CLA-525 `mlb_sp_games.jsonl` (14,568 starts 2023–25, team-tagged); CLA-063 `games_pp.jsonl`; CLA-517 `mlb_asof.jsonl` (as-of BF and K rate); CLA-255 `pg_2026.jsonl`; CLA-256 `shadow_legs_twin_2026.jsonl` (real 2026 Kalshi K ladders) | 11,124 as-of starts; 3,887 real 80–97c floors | `mlb_bp531.jsonl` (14,568 starts with bullpen state) |

---

## 3. NBA — settled; cited

Prior briefs on this exact catalog row (my reading of their reports and memory notes):

| Brief | Test | Result |
|---|---|---|
| CLA-160 | 301 walk-forward offset-logit tests of as-of bench share and continuity on tails, alt spreads, floors, NO ceilings | 8 improved Brier at z ≤ −2, 25 worsened at z ≥ 2 → **null** |
| CLA-161 | ~530 slope tests of bench-minute volatility | chance rate; no arm beats the raw Kalshi mid → **reject** |
| CLA-161/251/346 | Volatile-minutes starter flag (started ≥ half of last 10, minutes SD ≥ 6.0) on NO legs at 80c+ | Tracker panel 83.5% vs 89.1c ask (−5.7 ± 1.6, 12/12 dates). **Neutral on placed tickets** (147/166 vs 1,175/1,305). Shadow only |
| CLA-160/250 | **Deep-bench star-floor flag** (team competitive bench share ≥ 0.38, player last-10 minutes ≥ 30, YES points/rebounds at ask ≥ 0.90) | Tracker −12.7 ± 4.2 pp; placed 79.4% of 34; `*PROT` Dec 21–26 22 of 26 vs 93.8c; walk-forward Brier 0.1897 → 0.1723, z −1.5; Dec 26 forward 10 of 11. Three teams hold 13 of 19 misses. **Shadow** |
| CLA-346 | Minutes SD as a sorter for YES floors | Null; a star's short night follows the closing spread (8+ minutes short: 4.8% at spreads under 4, 11.4% at 12+) |
| CLA-069 → 160/161 | "Bench depth protects minutes floors" | +1.46 pts/SD (z 5.0) falls to +0.44 (z 1.3) with a non-blowout reference mean. A projection fix, not an edge |

NBA mechanism notes worth keeping: teammates' minutes co-move (ρ 0.19), yet teammates' and opponents' legs at 85c+ are independent against the mid. The as-of competitive bench share forecasts tonight's share with MAE 4.1 points. The raw share is biased by +2.5 points, so any production minutes model should use the competitive-game reference.

**Leg impact:** none promotable. Deep-bench star floors are the only open NBA lead, and they sit in the `*PROT` 90–96c band that the existing rule (`*PROT` YES needs 96c+) already excludes from live tickets. The live rule therefore already captures whatever value this lead has.

---

## 4. NCAAB — settled; cited

- As-of roster continuity (from `data/cbb/roster_continuity_snapshots.json`) matches KenPom `Continuity` at r = 0.95, and the free bench-share twin matches `Bench` at r = 0.81 (CLA-160). One snapshot receipt (2026-12-03T06Z) is all zeros; filter on the sum before taking the latest.
- Low-continuity pairs are **not** more volatile against the close: total-residual SD is 16.4 / 16.7 / 17.0 by continuity tercile, low to high.
- Shadow lead B (CLA-160): YES Over tail legs where both teams' continuity ≥ 0.22 ran about 2–3 points under the mid (89.5% vs 92.4%, 306 legs). No walk-forward Brier gain. The first forward slate (Dec 28) is inside the sealed holdout.
- **Leg impact:** none. NCAAB is excluded from live tickets anyway. For Dabble, NCAAB player legs with bench tags were null in CLA-161.

---

## 5. NHL — new test

### 5.1 Features (as-of, per team-game)

Built from `nhl_sk.jsonl` → `nhl_tg531.jsonl`:
- `ch` = number of skaters dressed tonight who did not dress in the team's previous game (0–18). **Only knowable at warmups** (projected lines ~1 h pre-puck), so it is a lineup-lock feature.
- `ch5` = mean `ch` over the previous 5 games (strictly earlier).
- `c9a` = mean over the previous 10 games of (TOI of the top 9 skaters ÷ team skater TOI). High means top-heavy, i.e. a short bench.
- `f6a` = the same for the top-6 forwards' share of forward TOI.
- `ret` = player dressed tonight but not in the team's previous game (returning from injury or a scratch).

Distribution of `ch` over 1,200 team-games: 0 → 356, 1 → 506, 2 → 251, 3 → 49, 4 → 6. Mean `c9` = 0.609 (terciles 0.603 / 0.616: a very narrow range, because NHL deployment is structurally similar across teams).

### 5.2 Leg test against the production v3 pmf

Legs are synthetic, built as in CLA-517: the highest SOG YES rung with production pmf ≥ 0.85, the lowest SOG NO ceiling with pmf ≥ 0.85, and a points YES rung with pmf ≥ 0.80 (none qualified: production never rates 1+ points at 80%+). Team-games need n ≥ 5. Residual = hit − pmf, in percentage points, with game-clustered SE.

| Cell | SOG YES floor (n, hit, pmf, resid ± SE) | SOG NO ceiling (n, resid ± SE) |
|---|---|---|
| All | 2,501, 90.2%, 89.4%, **+0.9 ± 0.6** | 12,861, **−1.0 ± 0.3** |
| churn 0 | 760, +0.2 ± 1.1 | 3,813, −1.0 ± 0.5 |
| churn 1 | 1,100, +1.7 ± 0.8 | 5,688, −1.0 ± 0.4 |
| churn 2+ | 641, +0.2 ± 1.3 | 3,360, −1.1 ± 0.6 |
| churn 3+ | 124, −1.8 ± 2.9 | 664, −2.0 ± 1.2 |
| ch5 low (< 0.8) | 540, +0.3 ± 1.5 | 2,609, −1.1 ± 0.6 |
| ch5 high (≥ 1.2) | 907, +0.8 ± 0.9 | 5,062, −1.3 ± 0.5 |
| top-heavy low (c9a < 0.603) | 798, +1.0 ± 1.1 | 4,310, −1.5 ± 0.5 |
| top-heavy high (c9a ≥ 0.616) | 838, +0.8 ± 1.0 | 4,301, −0.7 ± 0.5 |
| returning player | 42, −5.8 ± 5.6 | 663, −0.9 ± 1.1 |

**Reading.** Nothing separates from the overall bias. The NO-ceiling cells all sit at the production pmf's known −1.0 pp overconfidence. The largest gaps (churn 3+, returning player) are on 42–124 legs with SEs of 3–6 pp. Depth concentration has the wrong sign for the "short bench boosts stars" story: top-heavy teams' SOG floors are no better than balanced teams'.

### 5.3 Game totals

From `games.jsonl` joined to both teams' churn (515 games with n ≥ 5; league mean 6.39 goals):

| Combined churn | Games | Goals − mean ± SE | 9+ goals | ≤ 3 goals |
|---|---|---|---|---|
| 0–1 | 178 | +0.16 ± 0.17 | 20.8% | 7.9% |
| 2–3 | 281 | −0.00 ± 0.14 | 18.1% | 12.8% |
| 4+ | 56 | −0.50 ± 0.30 | 16.1% | 14.3% |

Only 29 games have a DraftKings total in `nhl_espn_odds.jsonl`. High churn (combined 3+, 11 games) went −0.59 ± 0.70 against the total, and the other 18 went +0.61 ± 0.70. The lean, that new lineups score less, has the direction you would expect (the same direction as booster NO Over), but its z is about 1.7, it is a post hoc cut, and it has almost no market comparison. **Not a booster input.** At most it is a log-only tag on NHL NO Over 9.5 boosters.

**NHL verdict: null.** Within a season, NHL lineups are too stable (70% of team-games change 0–1 skaters) for churn to carry information beyond the production pmf's own TOI inputs.

---

## 6. NFL — new test: offensive-line continuity

### 6.1 Feature

`olc` (from CLA-081 `feat.jsonl`; definition in `CLA-081_scripts/README.md`): of the team's top 5 offensive linemen by offensive snaps over the earlier same-season games (excluding the most recent), the number who played at least 50% of snaps in the most recent game. Range 0–5. It is pregame-knowable once the Friday injury report and the 90-minute inactives are out. As an as-of feature it lags one week, since it does not see this week's inactives.

### 6.2 Player floors against the walk-forward rung model

Legs are all rungs where the CLA-081 M2 model (`p1`, which already includes `olc` linearly for rushing) rated 80–97%. Seasons 2022 to 2026 week 15; the 2026 week 16 weekend is sealed.

| Market | olc ≤ 2 | olc 3 | olc 4 | olc 5 |
|---|---|---|---|---|
| RB rushing yards (n / hit / rated / resid) | 83 / 85.5% / 88.0% / −2.5 | 321 / 86.6% / 87.8% / −1.2 | 781 / 89.0% / 87.9% / +1.1 | 866 / 90.0% / 88.0% / +2.0 |
| WR/TE receiving yards (resid) | +2.1 (278) | +0.8 (916) | −0.1 (2,453) | +0.9 (2,284) |
| WR/TE receptions (resid) | +2.1 (295) | +0.6 (981) | −1.1 (2,342) | +0.7 (2,205) |

Rushing contrast, olc ≤ 3 vs olc = 5, game-clustered:
- **Pooled:** −1.5 ± 1.9 (404 legs, 294 games) vs +2.0 ± 1.1 (866 legs, 540 games); difference 3.5 ± 2.2 pp (z ≈ 1.6).
- **By season (lo / hi):** 2022 −0.1 / +0.1; 2023 −5.1 / +2.6; 2024 −0.3 / +0.8; 2025 +0.1 / +3.8; 2026 −0.9 / +2.3. Same sign in 5 of 5 seasons, but no season is individually significant.
- **Spread split (post hoc):** team is the underdog or within 3 points: lo −4.7 ± 2.5 (282) vs hi +2.0 ± 1.5 (490), difference 6.7 ± 2.9 (z 2.3). Team favoured by 3+: lo +6.0 ± 2.1 (122) vs hi +2.0 ± 1.7 (376), opposite sign. The underdog cell overlaps CLA-321's spread effect (underdogs of 3.5+ hit 85.6% vs favourites 92.9%).
- **Walk-forward Brier** (shift by olc class, fitted on earlier seasons only, applied to 2023–2026): 0.09919 → 0.09912, −0.72e-4, z −0.28 (1,712 legs, 838 games). By test season: −1.55, +3.13, −1.77, −3.75 (×1e-4). **Not promotable.**

Pass-catchers show no gradient. That fits the mechanism, since run blocking is more continuity-sensitive than pass protection for WR/TE volume.

### 6.3 Team level against the close (2020 to 2026 week 15, regular season)

| olc | Team-games | Points − implied team total | Margin − spread |
|---|---|---|---|
| ≤ 2 | 174 | −0.30 ± 0.69 | −0.52 ± 0.95 |
| 3 | 579 | +0.69 ± 0.37 | +0.30 ± 0.52 |
| 4 | 1,202 | +0.01 ± 0.26 | −0.51 ± 0.37 |
| 5 | 1,019 | +0.85 ± 0.28 | +0.49 ± 0.38 |

The pattern is not monotone, and the 5 vs ≤ 2 gap (about 1.1 points of team scoring) is within noise. The closing line prices OL continuity at team level. There is no spread or total booster here.

**Real Kalshi rushing legs:** only 39 graded rushing YES legs with an ask exist on disk (CLA-321 `kx_rush_graded_legs.jsonl`), far too few to test a 3.5 pp split. Not run.

**NFL verdict:** a shadow lead only (`LOC-DOG`: RB rushing floors, olc ≤ 3, team not a 3+ favourite). The mechanism is plausible, but the effect lives in a post hoc slice that overlaps the spread effect, and walk-forward Brier is flat.

---

## 7. NCAAF — cited plus a totals pass

CLA-062 (bowl opt-outs) already covers the continuity analog:
- Non-playoff bowl teams were missing 2.25 of 11 tracked starters against 1.07 in an ordinary week (t 5.2), mostly defenders.
- The market moves 4.45 points per absent QB1 (SE 1.45) and about 1.0 per absent top-six tackler. There is no evidence that the close under-adjusts.
- ESPN's "close" is contaminated in at least two bowls (3 points past the last pre-game line).

New pass (`out_ncaaf_abs.json`): each game's combined absent production share (mean of pass-attempt, carry, receiving-yard and tackle shares absent, summed over both teams). 158 games have both teams labelled.

| Absent-share tercile | Games | Total − close ± SE |
|---|---|---|
| low (< 0.237) | 52 | +0.50 ± 2.00 |
| mid | 53 | +2.25 ± 1.79 |
| high (≥ 0.392) | 53 | +2.78 ± 1.78 |

Absences do not push totals under. If anything, games with absent defenders go slightly over. On margin, the home team with more absences covers by −0.06 ± 2.84 (24 games), and the away team with more absences by +3.88 ± 3.02 (29 games). The direction is as expected, but z is about 1. The labels are realised ("did not appear in the box"), so they include game-day scratches the close could not know. **No power, no lead.**

---

## 8. MLB — new test: bullpen state as "bench depth"

### 8.1 Feature definitions

For each team-game in 2023–2025 (`mlb_bp531.jsonl`):
- `bp` = bullpen batters faced, estimated as `max(0, 4.25 × innings_defended − starter_BF)`. `innings_defended` = `inn` for the home team, and `inn − 0.6` for the away team when the home team won (to allow for the unplayed or partial bottom of the last inning).
- `F1` = sum of `bp` over the team's games on the previous calendar day.
- `F2` = sum over the previous 2 days.
- `g2` = number of team games in the previous 2 days.
- `gap` = days since the team's previous game.
- **State class** for tonight's starter: `offday` (gap ≥ 2), `prev_deep` (F1 < 10: yesterday's starter faced about 28+), `prev_mid` (10 ≤ F1 < 20), `prev_short` (F1 ≥ 20: yesterday's starter faced about 18 or fewer).

All of these are known the night before the game.

### 8.2 Mechanism: does a tired bullpen lengthen today's starter?

Residual = starter BF − as-of expected BF (`bf_exp` from `mlb_asof`), clustered by date.
- Teams with 2 games in the previous 2 days: F2 < 26 → +0.12 ± 0.10 (1,544); 26–34 → +0.39 ± 0.06 (4,025); 34+ → **+0.51 ± 0.08** (2,435).
- F1 ≥ 20 vs F1 < 10, by year: 2023 +0.70 vs −0.04; 2024 +0.49 vs +0.12; 2025 +0.30 vs +0.09. The effect is the same sign every year and is shrinking.
- **Runs allowed** (relative to the team-season mean, leave-one-out): F2 < 26 −0.08 ± 0.07, 26–34 −0.03 ± 0.05, 34+ −0.03 ± 0.06. A tired bullpen does **not** leak runs, so there is no tail-total booster.

### 8.3 K floors: synthetic walk-forward

Baseline P(K ≥ r) for r ∈ {2, 3, 4} comes from the empirical rate in the same expected-K half-strikeout bin (`floor(2 × bf_exp × k_s)`), estimated on **earlier seasons only** with at least 100 rows per bin. Legs are kept where the baseline is 80–97%. Test seasons are 2024 and 2025; 12,552 legs in all.

| State | Legs | Hit | Baseline | Resid ± SE (pp) | BF resid | 2024 resid | 2025 resid |
|---|---|---|---|---|---|---|---|
| offday | 1,819 | 88.2% | 90.2% | **−2.0 ± 0.9** | +0.08 | −1.4 | −2.7 |
| prev_deep | 799 | 88.7% | 90.3% | −1.6 ± 1.3 | +0.06 | −2.6 | −0.4 |
| prev_mid | 8,277 | 89.8% | 90.3% | −0.4 ± 0.4 | +0.24 | −0.3 | −0.6 |
| prev_short | 1,657 | 91.4% | 90.3% | **+1.2 ± 0.8** | +0.38 | +0.8 | +1.5 |

The order is monotone in bullpen load. The spread from offday to prev_short is 3.2 ± 1.2 pp (z ≈ 2.6) and repeats in both test years. **Walk-forward Brier** (2024 class shifts applied to 2025): 0.09513 → 0.09504, −0.93e-4, z ≈ −1.1. That is a real but small gain against a weak baseline.

### 8.4 Against the real Kalshi mid (2026)

The 2026 starter boxes have no team tag. I mapped each pitcher to his 2025 team (from `mlb_sp_games`), took each team-day's starter to be its highest-BF mapped pitcher in `pg_2026`, and set `F1 = 38 − yesterday's starter BF`. Legs are all real Kalshi K YES rungs with mid 0.80–0.97 (`shadow_legs_twin_2026.jsonl`, Mar 25–Sep 27): 3,887 legs on 1,910 starts. 3,003 of them (77%) had a mapped previous-day game.

| State | Legs | Starts | Hit | Mid | Resid ± SE (pp) |
|---|---|---|---|---|---|
| all | 3,887 | 1,910 | 87.9% | 87.6% | +0.3 ± 0.6 |
| prev_short (F1 ≥ 20) | 862 | 593 | 88.5% | 87.9% | +0.7 ± 1.3 |
| prev_mid | 2,090 | 1,221 | 88.1% | 87.6% | +0.5 ± 0.7 |
| prev_deep (F1 < 10) | 51 | 40 | 86.3% | 87.6% | −1.3 ± 5.0 |
| no previous-day record (off day or unmapped) | 884 | 581 | 86.9% | 87.5% | −0.6 ± 1.1 |

- prev_short by half: +2.8 ± 1.4 (Mar–Jun), −1.1 ± 2.0 (Jul–Sep). The sign flips.
- **Brier, mid vs mid plus the frozen 2023–25 shift:** 0.10477 → 0.10479 (+0.18e-4, z 0.19). **No gain.**
- The direction matches §8.3, but the size is about 1.3 pp, against about 3.2 pp on the synthetic baseline. The Kalshi mid already absorbs most of the bullpen state, much as CLA-517 found for the as-of short-start rate (flagged and unflagged mids equal at 0.914).
- Caveats: pitchers traded since 2025 are mis-tagged, the "no record" class mixes true off days with unmapped starters, and the 4.25 BF per inning constant is a league average.

**Power bound.** To reach t = 3 on a 1.3 pp effect with the observed SE (1.7 pp at about 860 vs 880 legs) needs about 16× the sample, i.e. about 28,000 flagged legs. That is far more than one season of Kalshi K ladders.

**MLB verdict:** the mechanism is real (z about 3 on starter BF, z about 2.6 on synthetic floors), and it is priced by the Kalshi mid. It is a shadow tag (`RPK`, rested-pen K floor) for pre-bet logging when MLB resumes in March 2027. No filter.

---

## 9. Cross-sport summary

| Sport | Analog | Mechanism measurable? | Against the market/baseline (walk-forward) | Leg classes affected | Verdict |
|---|---|---|---|---|---|
| NBA | Competitive bench share; starter churn; minutes SD | Yes (minutes MAE 4.1; raw share biased +2.5) | Null in about 830 tests; deep-bench star floor −12.7 ± 4.2 tracker, z −1.5 WF | PROT star floors (90–96c) | Shadow `DBSF` |
| NCAAB | Bench share; returning-minutes continuity | Yes (r 0.81 / 0.95 vs KenPom) | Null in 301 tests; continuity Over-tail −2–3 pts, no WF gain | Tail totals (not live) | Shadow only |
| NHL | Skater churn; top-9 TOI share; returning player | Weak (70% of games change 0–1 skaters) | Null vs production pmf; totals lean −0.5 goals on 56 games | SOG floors, NO Over boosters | Null; optional log tag |
| NFL | OL continuity (`olc`) | Yes on RB floors (5/5 seasons same sign) | WF Brier −0.72e-4, z −0.28; team points/margin null vs close | RB rushing floors | Shadow `LOC-DOG` |
| NCAAF | Absent production share (opt-outs) | Yes on line moves (4.45 pts per QB1) | Priced; totals no under lean; z about 1 on margin | Spreads, totals | Null |
| MLB | Bullpen state (off day, previous-day bullpen BF) | Yes (+0.4 BF, z about 3; synthetic K floors 3.2 pp spread) | **Priced**: Kalshi mid Brier +0.18e-4, z 0.19 | Starter K floors | Shadow `RPK` |

The common pattern matches the rest of the cross-sport sub-index. Volume and role mechanisms (minutes, BF, rushing volume) are real and persistent, and the market prices them about as well as our baselines do. Bench depth and continuity changes **who plays how long**. That is a projection input, and the market has it.

---

## 10. Effect on each priority

| Priority | Effect of this brief |
|---|---|
| Protected star floors (`*PROT` YES) | None new. The NBA deep-bench star-floor lead sits at 90–96c, already excluded by the 96c+ rule. Log `DBSF` on any `*PROT` NBA floor for post-mortems. |
| Right-tail breakouts | Not supported. Short-bench or top-heavy teams do not lift star SOG (NHL) or minutes beyond the projection (NBA). |
| Independent extreme tail-total / spread boosters | None. NHL high churn under-lean (−0.5 goals, 56 games) and MLB tired-bullpen runs (null) do not qualify. NFL/NCAAF continuity is priced into the close. |
| Dabble 16-leg accuracy | No change. CLA-161's Dabble NBA bench tags were null. Do not use these tags to choose among Dabble legs. |
| Combo multiplier efficiency | None. Teammate minutes co-move (ρ 0.19) without leg dependence, so no correlation haircut or boost is warranted. |
| Pre-bet audit / post-mortem | Add the log-only tags in §11 so misses can be attributed ("hook after off day", "OL churn underdog", "deep-bench star"). These tags are evidence collection, not gates. |

---

## 11. Implementable output (shadow only)

### 11.1 Feature definitions

```text
NBA  comp_bench_share(team, asof) = mean over team's last 10 games with |margin| <= 12, strictly before slate date,
                                   of (sum minutes of non-starters) / (team minutes)
     DBSF(leg) = sport==NBA and side==yes and stat in {points, rebounds} and ask >= 0.90
                 and comp_bench_share >= 0.38 and player_min_l10 >= 30
NCAAB cont(team) = latest nonzero roster_continuity snapshot fetched before tip (filter receipts with sum(values)==0)
NHL  churn_last(team, game) = |dressed_tonight - dressed_prev_game|  (needs confirmed lineup; else null)
     churn_l5 = mean churn over previous 5 games; c9a = mean top-9 TOI share over previous 10
NFL  olc(team, week) = #{top-5 OL by snaps in earlier same-season games (excl. last game) with snap_pct >= 0.5 in last game}
     LOC-DOG(leg) = market==rush_yds and side==yes and olc <= 3 and team_spread_fav < 3
MLB  bp(team, game) = max(0, 4.25 * innings_defended - starter_BF)
     F1(team, d) = sum bp over team games on d-1;  gap = days since last team game
     RPK class = offday if gap >= 2; prev_deep if F1 < 10; prev_mid if F1 < 20; else prev_short
NCAAF abs_share(team) = mean of absent shares (pass att, carries, rec yds, tackles) of players announced out pregame
                        (realised box-based labels must NOT be used pregame)
```

### 11.2 Shadow-writer pseudocode

```python
def shadow_depth_rows(slate_date, legs, team_state, player_state, asof_ts):
    """Log-only. Never modifies leg probability, ranking, or ticket construction."""
    out = []
    for leg in legs:                      # legs from the existing pool (ticker, side, rung, ask, mid, sport)
        if leg.start_utc <= asof_ts:      # pre-game only
            continue
        t = team_state.get((leg.sport, leg.team, slate_date))     # strictly-earlier games only
        p = player_state.get((leg.sport, leg.player_id, slate_date))
        tags = []
        if leg.sport == "NBA" and leg.side == "yes" and leg.stat in ("points", "rebounds") \
           and leg.ask >= 0.90 and t and t.comp_bench_share >= 0.38 and p and p.min_l10 >= 30:
            tags.append("DBSF")
        if leg.sport == "NFL" and leg.stat == "rush_yds" and leg.side == "yes" \
           and t and t.olc is not None and t.olc <= 3 and (t.fav_pts or 0) < 3:
            tags.append("LOC-DOG")
        if leg.sport == "MLB" and leg.stat == "strikeouts" and leg.side == "yes" and t:
            tags.append("RPK:" + t.rpk_class)          # offday / prev_deep / prev_mid / prev_short
        if leg.sport == "NHL" and t and t.churn_last is not None and t.churn_last >= 3:
            tags.append("NHL-CHURN3")
        out.append({
            "schema": "cla531.depth.v1", "slate_date": slate_date, "asof_utc": asof_ts,
            "sport": leg.sport, "ticker": leg.ticker, "side": leg.side, "rung": leg.rung,
            "ask": leg.ask, "mid": leg.mid, "prot": leg.ticker.split("-")[0].endswith("PROT"),
            "features": {**(t.as_dict() if t else {}), **(p.as_dict() if p else {})},
            "tags": tags, "shadow_delta_pp": 0.0,      # logging only
            "source_receipts": t.receipts if t else [],
        })
    return out
```

The jq stage that builds the NHL and MLB team-state tables is in `CLA-531_scripts/README.md`. For NBA and NCAAB use CLA-250's `stage_b_asof.jsonl` builder. For NFL use CLA-081's `olc` builder.

### 11.3 Shadow-output schema `cla531.depth.v1`

| Field | Type | Notes |
|---|---|---|
| `schema` | string | `cla531.depth.v1` |
| `slate_date`, `asof_utc` | string | as-of must be before the leg's start (use the corrected start, see CLA-303 pool +3 h trap) |
| `sport`, `ticker`, `side`, `rung` | string/num | from the pool |
| `ask`, `mid`, `prot` | num/bool | `prot` = series ends with `PROT` |
| `features` | object | NBA `comp_bench_share`, `min_l10`, `min_sd10`; NCAAB `cont`, `bench_share`; NHL `churn_last`, `churn_l5`, `c9a`, `ret`; NFL `olc`, `fav_pts`; MLB `F1`, `F2`, `gap`, `rpk_class`; NCAAF `abs_share_pregame` |
| `tags` | array | `DBSF`, `LOC-DOG`, `RPK:<class>`, `NHL-CHURN3` |
| `shadow_delta_pp` | num | always 0.0 in v1 |
| `result` | 0/1/null | filled by the grader after settlement (holdout rules apply) |
| `source_receipts` | array | file + fetch time of every input |

### 11.4 Promotion criteria (any tag, any sport)

A tag can move from "log" to "veto" or "shift" only if **all** of these hold:
1. **Pre-registered:** the cell definition is frozen above before the forward window opens. No re-cutting thresholds.
2. **Forward t ≥ 3.0** (game-clustered) on legs settled after the freeze, against the **Kalshi mid** (not the model, not the ask).
3. **Walk-forward Brier improvement** of the shifted mid vs the raw mid, with z ≤ −2 on the same forward legs.
4. **Breadth:** no single team supplies more than 30% of the flagged misses (DBSF currently fails this: three teams hold 13 of 19), and the effect has the same sign in both halves of the forward window.
5. **Placed-ticket check:** on `research/loss_autopsy/legs_all.jsonl` (joined by `player_id`, not by name), the flagged legs must under-hit their ask on placed tickets too. CLA-161's flag failed exactly here.
6. **Multiple testing:** count this brief's ~100 looks (below) in the ledger; keep the Dec 27+ holdout untouched until the forward test is closed.
7. **Blaine's explicit yes** before any live use.

Minimum forward samples for t = 3 at the observed effect sizes: DBSF (−12.7 pp, SE about 4.2 on 93 legs) about 100 more flagged `*PROT`-eligible legs; LOC-DOG (−6.7 pp, SE 2.9 on 282) about 500 flagged legs, roughly 2 NFL seasons; RPK (−1.3 pp vs mid) about 28,000 legs, which is not reachable, so RPK stays a post-mortem tag only.

### 11.5 Test plans (what to run next, by sport)

| Sport | Next test | Data needed | Effort |
|---|---|---|---|
| NBA | DBSF forward count on `*PROT` floors Dec 27+, once the holdout is formally opened by the backtest-05 owner | grader rows | low |
| NCAAB | none (sport excluded live; 301 tests null) | — | — |
| NHL | Re-test churn with **confirmed** lineups (Daily Faceoff/NHL warmup) rather than realised dressers; add goalie-change interplay | lineup archive (not on disk) | medium |
| NFL | LOC-DOG on real Kalshi rushing ladders in `data/raw/weekend_football/` (bid/ask per rung), 2026 weeks 1–15, with this week's inactives instead of last week's snap shares | weekend_football ladders + inactives | medium |
| NCAAF | none until a timed pregame opt-out feed exists (realised labels leak) | — | — |
| MLB | Mirror test (EE² inverse): NO K ceilings after off days (research only; NO ceilings stay banned live); proper 2026 team tags from a Stats API schedule to clean the "no record" class | 2026 schedule JSON | low |

---

## 12. Multiple-testing ledger entry

| Family | Looks in this brief | Best cell | Verdict |
|---|---|---|---|
| NHL churn / concentration / returning (2 leg kinds × 10 cells) + totals (8) | 28 | returning SOG YES −5.8 ± 5.6 | null |
| NFL OL continuity (12 market × class cells, 10 season cells, 4 spread splits, 8 team-level, 1 WF) | 35 | dog_lo vs dog_hi 6.7 ± 2.9 | shadow |
| MLB bullpen state (mechanism 12, runs 6, synthetic floors 12, Kalshi 9, 2 WF Brier) | 41 | offday vs prev_short 3.2 ± 1.2 synthetic; 1.3 ± 1.7 vs mid | priced |
| NCAAF absent share (3 tercile + 2 post + 2 margin) | 7 | away-more-absent +3.9 ± 3.0 | null |
| **Total** | **≈ 111** | | **0 promotions** |

At about 111 looks, one or two |z| ≥ 2.5 cells are expected by chance. The NFL underdog cell (z 2.3) and the MLB synthetic spread (z 2.6) are both within that envelope. The MLB one is stronger because it is monotone and repeats in both test years, but it fails against the mid.

---

## 13. Maya's red-team notes

- **Fee/price trap:** none of the cells was scored against the ask, except as cited from earlier briefs. The mid is the probability, so quote EV is not claimed anywhere.
- **Leakage:** NHL `churn_last` uses realised dressers. That is acceptable only as a lineup-lock proxy, and it would need a timed lineup feed in production. The NCAAF absent labels are realised (CLA-062's caveat). MLB 2026 team tags come from 2025, which mis-tags traded pitchers; the error biases toward "no record", not toward either flagged class. NFL `olc` uses last week's snaps only. All baselines are fitted on strictly earlier seasons or dates.
- **Sample-size illusion:** NHL returning (42 legs), NHL churn 3+ (124), MLB prev_deep on Kalshi (51) and NFL olc ≤ 2 (83) are all too small to read.
- **Proxy-price trap:** the MLB "3.2 pp" is against a weak half-strikeout-bin baseline. Against the Kalshi mid it is 1.3 pp. Report the mid number.
- **Cutpoint look-ahead:** NHL terciles were computed over the full panel (only mild, since the range is 0.603–0.616). The NFL and MLB classes used fixed integer cuts.

---

## 14. Reproduction

Every program is a one-line inline `jq` call, listed in `CLA-531_scripts/README.md` with its input and output.

| Output | Contents |
|---|---|
| `nhl_tg531.jsonl` | NHL team-game churn/concentration table (1,200 rows) |
| `out_nhl_cells.json`, `out_nhl_totals.json` | §5 tables |
| `out_nfl_olc.json`, `out_nfl_olc_se.json`, `out_nfl_team.json`, `out_nfl_wf_brier.json` | §6 tables |
| `out_ncaaf_abs.json` | §7 table |
| `mlb_bp531.jsonl` | MLB starts with bullpen state (14,568 rows) |
| `out_mlb_mech.json`, `out_mlb_runs.json`, `out_mlb_kfloor.json`, `out_mlb_kfloor_cat.json`, `out_mlb_wf_brier.json` | §8.2–8.3 |
| `out_mlb_kalshi.json`, `out_mlb_kalshi_brier.json` | §8.4 |

The Python pseudocode in §11.2 was not executed (`python3` refused in this runner).
