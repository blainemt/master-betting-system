# CLA-532: Cross-sport transfer of bench-depth minutes stability (catalog NCAAB-03)

**Worker:** Claude Architect, worker 6. **Date:** 2026-12-28, about 01:10–01:45 PT. **Status:** research only. No bets, RFQs, production edits, daemon actions, commits or SQLite access.
**Scripts and extracts:** `research/claude_architect/reports/CLA-532_scripts/`. The README has every program and trap.
**Personas:** Devon built the transfers (§3–§5). Maya's red-team is §9. Sora's contrarian and mirror leads are §10.

---

## 0. Verdict

**Do not promote anything. The idea transfers as a mechanism in some sports, but nowhere as a leg edge.** Across all six core sports the same pattern holds:

1. **Playing-time levels persist; playing-time volatility mostly does not.**
   - The correlation between a player's as-of volatility and tonight's absolute deviation is r = 0.06–0.26 in every sport.
   - Levels persist at r = 0.29–0.90.
   - Volatility in a short window is mostly the trace of one earlier odd game, and that game mean-reverts.
2. **Where volatility does carry information, it is already in the price.**
   - **MLB:** starters in the top quintile of pitch-count SD have more short starts in all four seasons: +4.1 to +7.6 pp, z 3.0–4.8. Yet their real 2026 Kalshi strikeout floors at mid 85c+ hit **+1.4 ± 1.4 pp better** than unflagged floors, so the flag points the wrong way for a veto. The walk-forward Brier change is zero (z −0.19).
   - **NFL:** volatile-snap and committee players miss synthetic 50%-of-mean floors by 3–5 pp more (committee yards floor −5.0 ± 1.5, z −3.4). On placed, priced NFL receiving legs, flagged YES legs beat their price instead (+29 ± 6 pp on 14 legs; the market discounts them). The walk-forward Brier gain on the synthetic floors is null (z −0.2 to −0.7).
3. **NHL is null on the production SOG model.**
   - The TOI-volatility flag moves SOG YES 85%+ floors by −0.7 ± 2.4 pp and SOG NO 85%+ ceilings by +0.9 ± 0.7. That is the opposite sign to the NBA volatile-starter NO flag.
   - The walk-forward Brier change is +0.0001 (z +1.1 and +1.7; the shift hurts).
4. **The one cross-sport echo is post hoc and small.** On teams that spread forward ice time most, the top quintile of bottom-six TOI share, star NHL points YES legs at production 60%+ ran **−12.2 ± 6.0 pp** against other stars (49 legs, z −2.0). That is the same direction as the NBA deep-bench star-floor lead (CLA-250 −12.7 ± 4.2; CLA-439 −6.4, z −2.2, U-shaped, 42/42 at 96c+). It fails walk-forward (Brier z +0.82, the shift hurts) and does not appear on NHL SOG floors (+1.1 ± 1.9). **It is a log-only shadow cell, S532-1.**

**Effect on the live rules: none.** The binding rules stay as they are: `*PROT` YES ≥ 96c, no NCAAB on live tickets, switch player rather than drop to a tighter rung, and mid = leg probability. Nothing here belongs in the Dabble 16-leg builder or the booster engine. 61 leg-level versions were tested; log them in the multiple-testing ledger (§8).

---

## 1. Scope, data rules, holdout

- **Sports:** NBA, NFL, NHL, NCAAB, NCAAF and MLB only.
- **Sources:** JSON/JSONL extracts already on disk from earlier briefs (CLA-517, CLA-255, CLA-351, CLA-412), plus ESPN NCAAF summaries.
  - I did not open `data/odds_hist.db` or any other database. None was needed.
- **Holdout:**
  - NHL boxes stop on Dec 22 and legs on Dec 21.
  - NFL 2026 stops at week 15 (Dec 21). Week 16 includes Dec 27, which is sealed.
  - NCAAF is filtered to games before Dec 27.
  - MLB covers the 2023–2026 regular seasons only.
  - No result dated Dec 27, 2026 or later was read.
- **As-of discipline:**
  - Each feature uses strictly earlier slate dates; a whole date is featurised before any row on it updates state.
  - Flag cuts are expanding 80th percentiles over earlier dates. Below 300–500 earlier rows, the cut falls back to the date's own feature distribution: feature values only, never outcomes.
  - The NFL placed-leg cut is frozen from 2023–2025.
- **Tooling:** inline `jq`, because `python3` needed approval in this runner. The Python prototype was **not executed**.

## 2. Analog by sport

"Bench-depth minutes stability" (NCAAB-03) means the rolling SD of non-starter minutes, the count of 10+ minute players, and rotation overlap. The working hypothesis is that unstable rotations make individual playing time, and so props, less predictable.

| Sport | Analog (team) | Analog (player) | Data on disk | Legs it could touch |
|---|---|---|---|---|
| NBA | Bench-minute SD, 10+ min count, rotation overlap (CLA-161) | Last-10 minutes SD; volatile starter | ESPN boxes, 688 team-games; 13.6k Kalshi legs | *PROT star floors, NO ceilings, Dabble |
| NCAAB | Same, plus competitive-game bench share and continuity (CLA-160/250) | Same | 5.5k team-games; 11.8k Kalshi game legs | Tail totals (research only; NCAAB is off live tickets) |
| NHL | Bottom-six forward TOI share `b6`, third-pair share `d3`, 11F/7D usage | Last-10 TOI SD and CV | 1,200 team-games, 21.6k skater-games; production SOG/points pmf | SOG floors, points YES, SOG NO ceilings |
| NFL | RB/WR committee: last-6 minimum snap share < 0.40 | Last-6 snap-share SD | nflverse snaps 2023–26 wk15, 6.3k regular player-games; 246 placed priced receiving legs | Yardage/reception floors, alt ceilings |
| NCAAF | RB carry-share committee | Carry-share SD | 311 ESPN summaries, about 5 games per team, no positions | Rushing floors (thin) |
| MLB | Bullpen depth (untested here) | Starter leash: last-6 pitch-count SD and minimum | 16k starts 2023–26; 3,684 Kalshi K ladders joined | K floors, K NO ceilings, F5 vs full totals |

## 3. Mechanism: does volatility persist?

The key column is r(as-of volatility, |tonight − as-of mean|). For a usable "stability" input it should be well above 0.2.

| Sport | Unit | n | Level r | **Volatility r** | Split-half SD reliability | Source |
|---|---|---:|---:|---:|---:|---|
| NBA | Team bench minutes | 688 | — | **0.09** | — | CLA-161 |
| NCAAB | Team bench minutes | 5,514 | — | **0.12** | — | CLA-161 |
| NHL | Team bottom-six share `b6` | 800 | 0.46 | **0.06** | 0.25 (32 teams; mean 0.90) | `out_nhl_mech.json` |
| NHL | Team third-pair share `d3` | 800 | 0.52 | **0.18** | 0.50 (mean 0.88) | same |
| NHL | Skater TOI (s) | 13,040 | 0.81 | **0.095** (CV 0.18) | — | same |
| NFL | Snap share | 6,332 | 0.57 | **0.26** | 0.29 (458 player-seasons) | `out_nfl.json` |
| NCAAF | Lead-back carry share | 195 | 0.29 | **0.17** | — | `out_ncaaf.json` |
| MLB | Starter pitch count | 4,021 / 3,980 / 4,040 / 4,022 | 0.48 / 0.43 / 0.41 / 0.42 | **0.16 / 0.105 / 0.106 / 0.124** | — | `out_mlb.json` |
| MLB | Starter batters faced | same | — | 0.10 / 0.06 / 0.04 / 0.05 | — | same |

**Reading.**
- Team rotation **shape** is a stable trait in hockey (split-half r 0.90 for how much ice the bottom six get).
- Rotation **stability** is not: the split-half SD reliability is 0.25.
- The NFL is the only sport where player volatility persists modestly (0.26). That is because committee backfields and rotational WR3/TE2 roles are structural, not random.
- MLB pitch-count SD carries a small, real signal about the next start's risk of being short:

| Season | Short-start rate (PA ≤ 18) | Top-quintile SD vs rest | z |
|---|---:|---:|---:|
| 2023 | 12.5% | +6.7 ± 1.7 pp | 3.9 |
| 2024 | 10.8% | +4.1 ± 1.3 pp | 3.1 |
| 2025 | 11.1% | +5.1 ± 1.4 pp | 3.8 |
| 2026 | 12.9% | +7.6 ± 1.6 pp | 4.8 |

  Yet the same flagged starters throw **+2.2 to +2.5 more pitches than their as-of mean**. A high SD mostly means one earlier short start dragged the mean down, so tonight's start reverts to the mean.

## 4. Leg results

Columns: n, hit rate, mean reference probability (Kalshi mid, or the production pmf where noted), the flagged-minus-unflagged residual (y − reference) with SE clustered by date, and the walk-forward additive-shift Brier.

### 4.1 NBA and NCAAB (cited, not re-run)

- **CLA-161 / CLA-346:**
  - About 530 slope tests on real legs sit at the chance rate, and no team bench arm beats the raw Kalshi mid on walk-forward Brier.
  - The volatile-minutes starter NO flag (start share ≥ 0.5, minutes SD ≥ 6.0, NO at 80c+) shows −5.7 ± 1.6 on the 532-leg tracked panel, holding on 12 of 12 dates.
  - On placed tickets it is **neutral**: 147/166 (88.6%) against 1,175/1,305 (90.0%).
- **CLA-250 / CLA-439:**
  - The deep-bench star-floor cell (competitive bench share ≥ 0.38, 30+ minutes, YES pts/reb at 90c+) shows −12.7 ± 4.2 on the tracker and −6.4 pp on 251 placed unique legs (z −2.2).
  - The pattern is U-shaped and every flagged miss is below 96c; at 96c+ the cell went 42/42.
  - The Dec 26 forward day did not confirm it, and the walk-forward Brier z is −0.8.
  - It survives only as the log-only cell `BENCH_DEEP_SUB96_YES`, which is moot once YES floors under 96c are gated.
- **NCAAB:** low-continuity pairs are not more volatile against the close (residual SD 16.4 / 16.7 / 17.0 by tercile). Bench depth is not a tail-total input.

### 4.2 NHL (production pmf from `CLA-156 sk26`, 49 dates, Oct 21–Dec 21)

| Cell | n | Hit | Prod cp | Volatile TOI (CV top 20%) | Unstable bottom six (`b6s` top 20%) | Deep rotation, all (`b6m` top 20%) | Deep rotation, stars (TOI ≥ 18:00) | WF Brier b0 → b1 (z) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| SOG YES 85%+ | 2,479 | 90.3% | 89.4% | −0.7 ± 2.4 (173) | −0.6 ± 1.5 (500) | +2.5 ± 1.6 (423) | +1.1 ± 1.9 (207) | vol 0.0871 → 0.0872 (+1.08); deep 0.0871 → 0.0870 (−0.61) |
| SOG NO 85%+ | 12,383 | 89.6% | 90.7% | **+0.9 ± 0.7** (2,623) | −0.5 ± 0.8 | 0.0 ± 0.8 | −1.2 ± 1.3 (750) | vol 0.0920 → 0.0920 (+1.70) |
| Points YES 60%+ | 714 | 71.4% | 65.0% | −7.3 ± 11.4 (18) | −5.2 ± 4.3 (162) | −12.9 ± 5.8 (55) | **−12.2 ± 6.0 (49)** | deep 0.2056 → 0.2058 (+0.82) |

- **Third-pair instability (`d3s`):** SOG YES +1.4 ± 1.7, SOG NO +0.6 ± 0.6, points +7.8 ± 4.1. Null or wrong-signed everywhere.
- **The NBA volatile-starter NO flag does not transfer.** The NHL analog is +0.9 on NO ceilings: Oct–Nov +1.3 ± 0.8, Dec +0.1 ± 1.5.
- **Short nights do not follow volatility.** Volatile-TOI SOG YES floors had fewer 3-minute-short nights than unflagged legs (5.8% vs 10.8%), so the CV mostly records an earlier odd night.
- **Calibration note:** the production points pmf runs 6.5 pp low (71.4% hit against 65.0%). The flag contrasts above are differences, not calibration claims.

### 4.3 NFL

**Synthetic legs** (2023 through 2026 wk15). `cp` is the expanding hit rate per position and kind; it is not a price.

| Cell | n | Hit | Volatile snaps (SD top 20%) | 2023–24 | 2025–26 | RB | WR | TE | Committee (min < 0.40) | WF z (vol / comm) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Yards floor at 50% of mean | 5,662 | 75.6% | −2.9 ± 1.6 | −2.3 ± 2.6 | −3.6 ± 1.7 | −4.7 ± 2.8 | −3.7 ± 2.2 | +1.6 ± 3.6 | **−5.0 ± 1.5** | −0.18 / −0.47 |
| Touch floor at 50% of mean | 4,916 | 92.2% | **−3.1 ± 1.2** | −2.7 ± 1.6 | −3.6 ± 1.9 | **−6.0 ± 1.7** | −2.4 ± 1.7 | −0.6 ± 2.4 | −3.3 ± 1.3 | −0.68 / −0.62 |
| Yards NO ceiling at 160% | 5,662 | 82.6% | −0.3 ± 1.4 | −1.3 ± 2.1 | +0.9 ± 1.8 | −3.9 ± 2.5 | 0.0 ± 1.9 | +3.4 ± 3.0 | −1.2 ± 1.3 | +1.16 / +0.83 |

Brier: yards floor 0.1828 → 0.1827/0.1826; touch floor 0.0721 → 0.0721.

**Placed, priced NFL receiving legs** (`CLA-412 legs_mech`, unique ticker+side, joined through wk15):

| Side | n | Hit | Mean price | Volatile snaps | Committee |
|---|---:|---:|---:|---:|---:|
| YES | 85 | 76.5% | 78.4c | **+29.4 ± 5.7 (14)** | +23.3 ± 7.9 (10) |
| YES ≥ 85c | 27 | 92.6% | 88.0c | +8.4 ± 4.5 (5) | — |
| NO | 161 | 85.7% | 84.2c | +2.7 ± 6.7 (45) | +0.2 ± 7.7 (40) |

**Reading.**
- The NFL synthetic gap is consistent across eras and real against a naive base rate. It is strongest for RB touches, where committee backfields split carries.
- The market already knows it. Volatile and committee YES legs trade cheap and came home well above price on the small placed sample.
- There is no case for a veto. The walk-forward Brier gain is under 0.0002 even on synthetic legs.

### 4.4 NCAAF

- **Data:** 311 ESPN summaries (Oct–Dec 26) give about 5 games per team, no athlete positions, and no snap counts.
- **Test:** lead backs (as-of carry share ≥ 0.30, 3+ earlier games, 195 rows) show carry-share volatility persistence r 0.17.
- **Result:** the synthetic 50%-of-mean rush floor hits 66.7% in both groups, 39 flagged legs against 150 unflagged. The cut is in-sample, so this is a mechanism table only.
- **Placed legs:** `research/loss_autopsy/legs_all.jsonl` holds no `KXNCAAF` legs, so there is no real-leg panel.
- **Bowl season is the wrong place to look.** Opt-outs change depth charts structurally; that is a role-change question (CLA-524), not volatility.

### 4.5 MLB (real 2026 Kalshi K ladders, 3,684 starts joined, 167 dates)

| Cell | n | Hit | Mid | Unstable leash (pitch SD top 20%) | First half | Second half | Short leash (last-6 min < 70) | WF Brier b0 → b1 (z) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| K tight floor, mid ≥ 0.85 | 1,856 | 93.1% | 91.4% | **+1.4 ± 1.4** (416) | +1.1 ± 2.4 | +1.7 ± 1.7 | +2.2 ± 1.3 (486) | vol 0.0648 → 0.0648 (−0.19); min 0.0648 → 0.0646 (−1.24) |
| K safe floor, mid ≥ 0.85 | 1,856 | 93.1% | 91.5% | +1.4 ± 1.4 | — | — | +2.2 ± 1.3 | vol (−0.11) |
| K NO ceiling, NO mid ≥ 0.85 | 3,407 | 93.2% | 94.0% | −1.3 ± 1.1 (829) | −2.4 ± 1.7 | −0.3 ± 1.4 | 0.0 ± 0.9 | vol 0.0630 → 0.0631 (+0.23) |

- **Floors:** the short-start mechanism (§3) is priced in, and over-priced at the floor rungs. Flagged K floors beat unflagged floors.
- **NO ceilings:** volatile-leash starters lean slightly under on NO ceilings (−1.3; first half only). NO ceilings are banned live, so this is research context only.
- **Other MLB analogs:** bullpen depth and fatigue (team analog) and its F5-versus-full-game total split are untested here; see the test plan in §7.

## 5. Impact by leg family

| Leg family | Finding | Action |
|---|---|---|
| Protected star floors (`*PROT` YES) | NBA deep-bench star floors under 96c run 6–13 pp low, but 96c+ went 42/42. NHL points echo −12 pp (49 legs); NHL SOG floors null. | None beyond the existing `*PROT` ≥ 96c rule. Log S532-1 |
| Right-tail breakouts | Volatility does not forecast upside: NHL CV vs SOG r ≈ 0; NFL NO-ceiling contrasts are null. A promotion lifts the level (CLA-524), not the variance. | None |
| Extreme tail-total and spread boosters | NCAAB continuity terciles are flat. NBA, NHL and MLB team rotation stability are not a tail-total input on current evidence. | None; MLB leash × total split is in the test plan |
| Dabble 16-leg accuracy | 476 graded Dabble NBA legs null (CLA-161); no sport shows a calibrated flag. | Keep 16 legs; no rotation filter |
| Combo multiplier efficiency | Flagged legs are cheaper but not mispriced. Teammates' minutes co-move (ρ 0.19, NBA), but their 85c+ legs are independent (CLA-346). | No change to caps or correlation |
| Pre-bet and post-mortem audit | Useful as a **label**: "volatile role" explains a miss without predicting one. | Add the `rot_*` tags to post-mortem rows only (§6) |

## 6. Feature definitions, thresholds, shadow output

All windows use games on strictly earlier slate dates and are computed per season.

| Feature | Definition | Window | Flag |
|---|---|---|---|
| `nba_min_sd` | Sample SD of minutes over games played | Last 10 | Volatile starter: start share ≥ 0.5 and SD ≥ 6.0 (CLA-161) |
| `nhl_toi_cv` | SD/mean of TOI seconds | Last 10, n ≥ 5 | Expanding 80th percentile (logging only) |
| `nhl_b6m` | Mean team share of forward TOI by forwards ranked 7+ by TOI | Last 8 team games, n ≥ 5 | ≥ expanding 80th percentile = "deep rotation" |
| `nhl_b6s` | SD of the same | Last 8 | Logging only |
| `nfl_snap_sd` | Sample SD of offensive snap share | Last 6, n ≥ 4, mean ≥ 0.5 | ≥ 0.1622 (frozen 2023–25 80th percentile) |
| `nfl_committee` | Minimum snap share in window < 0.40 | Last 6 | Boolean |
| `ncaaf_carry_sd` | SD of carries / team carries | All earlier games, n ≥ 3, mean ≥ 0.30 | Logging only |
| `mlb_pitch_sd` | SD of pitches over starts of 50+ pitches | Last 6 same-season, n ≥ 3 | ≥ expanding 80th percentile |
| `mlb_pitch_min` | Minimum pitches in window | Same | < 70 |

**Shadow cells (log only; none is a veto or a probability input):**
- **S532-1 `NHL_DEEP_STAR_PTS_YES`:** NHL points YES (Kalshi or production ≥ 60%), player as-of TOI ≥ 18:00, team `nhl_b6m` ≥ the expanding 80th percentile. Measured −12.2 ± 6.0 pp on 49 legs; post hoc.
- **S532-2 `NFL_COMMITTEE_YES`:** NFL YES yards/receptions/rush legs with `nfl_committee`. Synthetic −5.0 ± 1.5; on placed legs it is **reversed** (+23 on 10). Logged only to settle the sign on more priced legs.
- **S532-3 `MLB_UNSTABLE_LEASH`:** starters with `mlb_pitch_sd` in the top quintile. This is a post-mortem label for short starts, not a leg rule. Dormant until spring 2027.

**Shadow row schema `cla532.rotation.v1`** (one JSON line per candidate leg; written by `cla532_rotation_stability_shadow.py`):
```json
{"schema":"cla532.rotation.v1","sport":"NHL","leg_ticker":"KX...","side":"yes","slate_date":"2026-12-29",
 "player_id":"8478403","team":"VGK",
 "window":{"n":10,"m":1373.0,"s":116.2,"lo":1102.0},
 "team_window":{"n":8,"m":0.376,"s":0.025,"lo":0.351},
 "tags":["NHL_DEEP_STAR_PTS_YES"],"cut_values":{"nhl_b6m":0.41,"nhl_cv":0.19},
 "mid_at_tag":0.71,"result":null}
```
`result` is filled only by the post-mortem job after settlement. The script refuses to read a result dated on or after Dec 27 into a research fit.

**Pseudocode (daily, pre-game):**
```
for leg in candidate_pool(date):
    hist = games(player, season, before=date)        # strictly earlier slates
    pw   = window(hist, sport.window_len)            # n, mean, sd, min
    tw   = team_window(team, before=date)            # NHL b6 / NFL committee
    cuts = expanding_cuts(feature_rows(before=date)) # 80th pct, or frozen NFL cut
    write_shadow(tag_leg(sport, leg, pw, tw, cuts))  # tags only; no veto, no p-shift
after settlement:
    attach result; recompute per-cell (hit - mid) clustered by date; update kill/keep
```

## 7. Test plans and promotion criteria

**Promotion gate (all must hold before Blaine sees a proposal):**
1. Forward real-fee t ≥ 3.0 on Kalshi legs against the **mid**: unique ticker+side, SE clustered by game-date.
2. Walk-forward Brier improvement with z ≤ −2 against the raw mid.
3. The same sign in both halves of the forward window.
4. The mechanism check passes. For S532-1, flagged misses must come from rate, not lost minutes, *and* the effect must survive excluding the top three teams.
5. Every version is counted in the multiple-testing ledger, with a Bonferroni-adjusted |z| ≥ 3.15 at this brief's 61 versions.
6. One untouched holdout window stays sealed.

**Kill rules:**
- S532-1: kill after 150 forward unique legs if t > −2, or at any time if 96c+ legs are clean (that is already covered by the `*PROT` ≥ 96c rule).
- S532-2: kill after 100 priced forward legs unless the sign turns negative with t ≤ −2.
- S532-3: kill if the 2027 K floors at 85c+ again beat unflagged floors over the first 60 dates.

**Per-sport plans:**

| Sport | Next test | n needed | Data gap |
|---|---|---|---|
| NBA | None new; `BENCH_DEEP_SUB96_YES` forward per CLA-439 (kill at about 270 legs) | 270 | — |
| NCAAB | Research only (off live tickets). Continuity Over-tail lead B already reversed on placed legs (CLA-439) | — | — |
| NHL | S532-1 on real Kalshi points YES legs. Join `nhl_team532` state to `legs_all.jsonl` NHL legs by game + player id; test against the mid, not the production pmf | 150 | NHL Kalshi points-leg panel by player id |
| NFL | S532-2 on priced legs from `real_kalshi_combos.jsonl` `leg_grades` (rushing) plus CLA-412 receiving. Week 16+ stays sealed until research is allowed past Dec 27 | 100 | Many placed YES legs carry no price |
| NCAAF | Only if Kalshi NCAAF props appear in the ledger. Needs snap or participation data (none on disk) | — | No positions, no snaps |
| MLB | (a) Spring 2027: S532-3 on K ladders and on pitcher-outs ladders if listed. (b) Mirror: unstable-leash starters' team **full-game minus F5** total residual, to test whether bullpen exposure is priced | 60 dates | Bullpen usage table (relievers' pitches, last 3 days) buildable from `pg_*.jsonl` |

## 8. Multiple-testing ledger entry

- **Brief:** CLA-532.
- **Versions tested:** 61 leg-level contrasts or walk-forward fits.
  - NHL: 15 contrasts + 9 walk-forward fits.
  - NFL synthetic: 15 + 6.
  - NFL placed: 5.
  - MLB: 6 + 4.
  - NCAAF: 1.
- **Mechanism tables (not counted):** NHL/NFL/MLB/NCAAF persistence and the MLB per-season short-start effect.
- **|z| ≥ 2 contrasts:**
  - NFL committee yards floor (−3.4) and RB touch floor (−3.4), both synthetic, against base rates.
  - NFL touch-floor volatile (−2.6) and committee (−2.6).
  - NHL deep points (−2.2) and deep-star points (−2.0).
  - NFL placed YES volatile (+5.2, n = 14, opposite sign) and committee (+3.0, n = 10).
- **Promotions:** 0.

## 9. Maya red-team

1. **Synthetic-floor illusion (NFL).** A floor at 50% of an as-of mean is the wrong comparator. Books set lines from projections that already discount committee roles. The only priced check reverses the sign, so the synthetic −5 pp is a base-rate artefact, not an edge. *Upheld:* no veto.
2. **Volatility as a trace of the past.** In MLB and NHL a high window SD usually means one earlier odd game. The flagged players' means are depressed, so tonight's result reverts upward (MLB +2.2 pitches; NHL fewer short nights). Any "volatile → under" rule will over-fire. *Upheld.*
3. **Proxy price (NHL).** The NHL legs are rated by the production pmf, not by Kalshi mids. The pmf runs 6.5 pp low on points, so the S532-1 contrast is between flagged and unflagged legs under a miscalibrated reference. It must be re-run against real mids before it means anything. *Upheld:* shadow only.
4. **Garden of forking paths.** S532-1 was found by looking for the NBA pattern in a new sport. With 61 versions, about three |z| ≥ 2 results are expected by chance, and the 49-leg cell is one of them until it replicates forward. *Upheld.*
5. **Holdout.** Week 16 NFL (Dec 24–28) is excluded entirely because Sunday Dec 27 is sealed. The NHL legs end Dec 21. *Checked.*
6. **Placed-leg join.** The NFL placed legs were joined on week + display name within 2026, and unique ticker+side removes ticket reuse. Name collisions in one week are possible but rare. 85 YES legs is a small panel, and the +29 pp is direction evidence only.

## 10. Sora: mirrors and contrarian leads (for the backlog)

- **Mirror of S532-1 (NHL):** when stars on deep-rotation teams under-run on points, their bottom-six teammates may over-run on cheap points/SOG YES ladders at 30–60c. Test the bottom-six points rate against the mid on the same teams. That is ranking-only, and those legs are not 85c+ legs anyway.
- **Hazard framing (MLB):** model the starter's exit as a hazard on pitch count, with a per-pitcher shrunk leash parameter. The test is whether the hazard's tail adds to K NO-ceiling calibration beyond the mid; it is research only because NO ceilings are banned live. The +2.2-pitch mean reversion says to shrink hard.
- **Rotation shape, not stability:** across sports the **level** traits persist (NHL `b6m` split-half 0.90; NBA competitive bench share MAE 4 points). Any future work in this family should use shape, such as how much ice or minutes the depth players get, and drop stability. Stability is closed as a family in all six sports.

## 11. Reproducibility

Every input and output is listed in `CLA-532_scripts/README.md` with its row count and the program as run. To reproduce:
1. NHL: run the builder over `CLA-517_scripts/nhl_sk.jsonl`, then the mechanism program, then the leg join with `nhl_joined.jsonl`.
2. NFL: run the builder over `CLA-517_scripts/nfl_wk.jsonl` + `nfl_snap.jsonl`, then the synthetic legs, then the placed join.
3. MLB: run the builder over `CLA-255_scripts/pg_2023..2026.jsonl`, then join it to `CLA-351_scripts/starters351.jsonl`.
4. NCAAF: run the ESPN summary extract.

Every run is a single `jq` call of under a minute.
