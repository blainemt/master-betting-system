# CLA-289 — Implementation Prototype: BUM (Baseball Umpire Metric)

**Topic:** catalog item 1, r/Sabermetrics thread 1yja7zz (posted 2026-12-12, u/Medium-Green-7282), `research/discovery/reddit_alpha/catalog.md:5-47`; method text in `research/discovery/reddit_alpha/raw/um_methodology.md`.
**Author:** Claude Architect, Worker 5 (parallel runner). **Written:** 2026-12-27, 13:41–14:20 PST.
**Scope:** MLB only. BUM is a baseball home-plate umpire grade; no other sport is touched.
**Status:** research only, consistent with the 2026-12-27 12:36 PT research-only override. No bet, no RFQ, no production edit, no database opened, no daemon touched, no commit.
**Prototype:** `research/claude_architect/reports/CLA-289_scripts/` (stage programs, fixtures, expected outputs, replay outputs, Python port, unit tests, README).

---

## 1. Summary

**What was built.** A four-stage BUM pipeline that runs from pitch-level takes to a print-only line on each leg:

| Stage | File | Input | Output schema |
|---|---|---|---|
| A | `stage_a_bum_games.jq` | takes with signed edge distance, plate-umpire game rows, season difficulty curves | `cla289.bum.game_stats.v1`: one row per game (CALL, SELL, RB, CSAE, surprisal-weighted misses, Zone & Routine pieces, edge CSAE, game BUM and grade) |
| B | `stage_b_asof.jq` | stage A rows (any number of seasons) | `cla289.bum.asof.v1` per game, using only earlier dates; `cla289.bum.ustate.v1` per umpire as of any chosen date (season-decayed, league-centred, shrunk BUM, CALL, SELL, CSAE, edge tilt, grade) |
| C | `stage_c_shadow_games.jq` | umpire state or seed rows, assignment rows, build clock | `cla289.bum.game.v1`: pregame game row with z-score, third, zone lean, information-only K/BB/run shifts and blocking status flags |
| D | `stage_d_shadow_legs.jq` | stage C rows, leg requests (K, BB, OUTS, HITS_ALLOWED, ER, TOTAL, F5_TOTAL, TEAM_TOTAL) | `cla289.bum.leg.v1`: mechanism sign, signed BUM proxy, signed zone lean, information-only shift in points, `applied_shift_pp: 0`, `never_gate: true`, one-line audit text |

Every stage ran in jq on real inputs and on synthetic fixtures. Python is refused in this runner, so the Python port (`bum_shadow.py`, `test_bum_shadow.py`) has **not been executed**. Section 9 lists its tests.

**What the real-leg test says.** The replay used 16,868 real 2026 Kalshi strikeout sides priced 35–70c (2,375 games, 184 dates), each carrying the plate umpire's BUM fitted only on 2023–2025. Results:

1. **BUM does not beat the Kalshi mid.** Adding FBQ-822's fitted BUM shift to the mid changes Brier by −0.000014 (SE 0.000119) on 16,617 sides. Fitted weight 0.40 ± 0.74. A month-ahead refit loses in 3 of 5 months and loses in total (§7.4).
2. **No piece of the BUM family moves hit rate against the mid.** Slopes per umpire SD on correctly signed legs: BUM +0.55 points (SE 0.71), SELL +0.23 (0.66), CALL −0.38 (0.71), the CSAE direction proxy +0.21 (0.66), outside-edge tilt +0.23 (0.65). Every |z| is below 1 (§7.3).
3. **The mechanism-chain shift is too large and must not be applied.** Stage D's information shift, built from umpire CSAE and the framing constants, averages 2.06 points per leg. Its fitted scale is 0.08 (SE 0.25). Applying it at full size rejects at z = 3.6 and makes Brier worse by 0.00056 (SE 0.00034). A month-ahead fit of the scale returns zero in every month (§7.6).
4. **Side picking does nothing.** On 7,597 two-sided contracts, the side BUM favours hit 50.19% against a mid of 50.05% (+0.14 points, SE 0.70). Taking the higher-mid side hits 58.12% (§7.5).
5. **The 85c-and-up tail is null as well.** This comes from FBQ-822, not rerun here: on 10,989 sides from 85 to 99c, high-BUM minus low-BUM success was −0.70 points (CI −2.3 to +0.8) (§7.7).

**Verdict.** Ship the pipeline as a shadow logger and print-only audit line with **weight zero**. It must not gate, veto, select, re-rung, size or boost any leg, Dabble pick or booster. This matches CLA-199, CLA-170, CLA-216 and CLA-260. What is new here is executed: a working as-of BUM implementation, the first leg-level test of isolated BUM and its components against real quotes, and evidence that a full-size mechanism shift would hurt.

**Two implementation findings the next builder needs.**
- **League centring must be done within the season.** On the one day of pitches, scoring 2025 takes with the 2024 difficulty curve puts the average umpire at −4.2 called strikes per game against expectation (14 of 15 negative). With the same-season curve the figure is −1.6. The 2.7-strike gap is 1.2 umpire SDs (the SD across umpires is 2.26 per game) and comes entirely from the league zone moving between seasons, mostly at the top edge. Stage B therefore centres each season on the league's as-of rates from earlier dates (§4.3), and the fixture shows it removes a planted season-wide shift exactly (§6.2).
- **The shrinkage constant is about 220 close calls.** FBQ-822's shrunk table implies a median of 236 for BUM (IQR 203–261) and 272 for SELL. The thread's within-season split-half r of 0.748 implies 202. Stage B uses 220 for BUM and CALL and 270 for SELL (§4.4).

Evidence labels: **[X]** executed here with jq; **[F]** read from FBQ-822 outputs, not rerun; **[R]** from an earlier CLA report; **[T]** from the thread or site, not reproducible; **[A]** assumption.

---

## 2. Scope, rules and what ran

- MLB only. BUM has no NBA, NFL, NHL, NCAAB or NCAAF counterpart in this build. The catalog's cross-sport referee analogues were already tested and are null (see the referee memory notes); they are out of scope.
- Every Kalshi parlay keeps Protected Picks on, and every YES player prop must be `*PROT`. Stage D adds a `PROT_REQUIRED_MISSING` flag when a `kalshi_parlay` YES prop arrives without `prot: true`. The flag is informational and duplicates the builder's own check.
- Dabble slips stay at exactly 16 legs. BUM never changes slip composition.
- When a safer ceiling rung is at its exposure cap, switch pitchers; never take a tighter rung on the same pitcher. BUM is worth under half a point and one rung is worth 4 to 14 points [R CLA-170].
- Legs are judged on hit rate and calibration against the mid. Prices appear only as mid and ask. Stakes are in dollars.
- **Ran [X]:** jq stages A–D on real data and fixtures; the adaptor that turns the FBQ-822 prediction CSV into replay inputs; six analysis passes (§7). A fork subagent decoded the zstd parquet `fbq822_work/audit_inputs/prior_ump_f3.parquet` (102 umpires, every column, footer row count matched) with the od+jq decoder from CLA-255.
- **Did not run:** Python, so the port and its tests are unexecuted. There was no new pitch-level pull: the only located takes on disk cover one day (2025-07-04, 15 games, 2,267 takes). The 2023–2026 takes parquet in `fbq822_work/` is 10–15 MB of zstd per season and was not decoded; FBQ-822's Python already ran on it [F].

---

## 3. Data

| Source | Rows | Use |
|---|---:|---|
| `research/freebuff_runs/fbq822_reddit_bum_umpire_skill_mlb_preds.csv`, fold F3 | 16,868 sides (8,330 YES, 8,538 NO), 9,162 contracts, 2,375 games, 184 dates (2026-03-25 to 09-27) | Real pre-game Kalshi strikeout ladder quotes (ask 35–70c, width ≤ 5c) with side outcome, mid, ask, baseline model, isolated BUM model (`p_model_c11_bum`), SELL-chain model and the game's prior-only shrunk BUM (`prior_ump_bum`, 2023–2025 pooled) |
| `CLA-289_scripts/prior_ump_f3.jsonl` (decoded from FBQ-822's parquet) | 102 umpires, 91 qualified | Prior-only (2023–2025) shrunk BUM, SELL, CALL, accuracy, outside tilt, close-call counts. The CSV's `prior_ump_bum` equals `bum100_shrunk` for all 88 distinct values to 1e-5 |
| `CLA-095_scripts/takes_20250704.jsonl` + `ump_games_20250704.jsonl` | 2,267 takes, 15 games | The only located pitch-level takes on disk, with plate umpires. Signed ball-touch edge distance per CLA-095 (plate ± 8.5 in + 1.45 in ball radius, rounded corners, Statcast `sz_top`/`sz_bot`) |
| `fbq822_reddit_bum_umpire_skill_mlb.json` → `bum_rebuild.curve_diagnostics` | 4 seasons × 8 edge-sides × 4 knots | League difficulty curve g at 0.1, 1, 2 and 3 in, by batter-relative edge and true side, 2023–2026 [F]. Saved as `curves_2023_2026.jsonl` |

Coverage: 251 sides have no prior BUM (umpire missing from the 2023–2025 table), leaving 16,617. The component join through the decoded table matched 15,902 sides (84 of 88 umpires): 715 sides fell out because the 1e-5 rounding key missed. That costs 4% of rows and does not bias the result.

**Ten-second picture of the panel [X].** The YES-side mid is calibrated: by decile the buckets read 36.9 vs 36.5, 44.6 vs 44.7, 55.2 vs 54.8 and 64.5 vs 63.6 (mid vs hit, in %). Rung mix does not differ by BUM third (mean strikeout line 5.31, 5.33 and 5.32). Across umpires, shrunk BUM has SD 11.4 BUM-raw points (range −32.0 to +22.2). It correlates −0.64 with SELL and −0.58 with the CSAE proxy, so low-BUM umpires lean toward the pitcher, as CLA-199 found.

---

## 4. Feature definitions (exact)

### 4.1 Per take (stage A)

```
d        signed distance in inches to the ball-touch boundary (d > 0 true strike), batter-relative edge e ∈ {in, out, top, bot}
S        game season; curve season C = max available season < S (curve_rule "prior_season", default)
         or C = S (curve_rule "same_season": look-ahead within the season, diagnostics only)
g        league accuracy at |d| for (C, e, side): piecewise-linear through knots (0.1, g1) (1, g2) (2, g3) (3, g4);
         flat below 0.1 in; above 3 in: 1 − (1 − g4)·exp(−(|d| − 3)) [A]; clipped to [0.005, 0.995]
p        league called-strike probability = g if d > 0 else 1 − g
ok       1 if the call was right ((called strike) == (d > 0)), else 0
close    g < 0.90
w        miss weight = −ln(1 − g)     (a missed 99% pitch costs 4.61 / 0.693 = 6.6 times a missed 50/50 pitch, as the site says)
```

The 0.995 cap holds the largest weight to 5.3. Without it, one blown call on a pitch 10 inches out would swamp a game.

### 4.2 Per game (stage A)

```
CALL      Σ (ok − g)                                      calls above the league line
SELL      Σ (cs − p) over close true balls                 extra strikes on balls just off the plate
RB        Σ (cs − p) over routine true balls (g ≥ 0.90)
CSAE      Σ (cs − p) over all takes                        net called strikes above expectation
          identity: CSAE = CALL + 2·(SELL + RB)            (CALL = S − B, CSAE = S + B)
AW, EW    Σ (1 − ok)·w,  Σ (1 − g)·w                       actual and expected weighted misses
BUM_game  100·(1 − AW/EW)
ZR pieces AW and EW over takes that are not close true balls (Zone & Routine skill)
edge      per edge: takes, close takes, CSAE
grade     game bands: knots (−72, 50) (−36, 60) (−16, 70) (16, 80) (36, 90) (72, 99), linear between, rounded;
          letter A ≥ 90, B ≥ 80, C ≥ 70, D ≥ 60, else F. The −16/+16 and −36/+36 knots are the site's single-game
          band edges [T]; the 50 and 99 end knots are [A]
```

### 4.3 As of a date (stage B)

For umpire u, game date t in season S, using **only games dated before t**:

```
league rates for season s     L_s = sums over all umpires' season-s games before t
  s < S                       full-season L_s ("final")
  s = S                       as-of L_S if it holds ≥ 3,000 close takes ("same_season_asof", about 6 slate days)
                              otherwise the final L_{S−1} ("prior_season_final")
deviation for season s        D_s(x) = u_s.x − (L_s.x / L_s.n_close)·u_s.n_close         for x ∈ {CALL, SELL, CSAE}
                              D_s(miss) = u_s.AW − (L_s.AW / L_s.EW)·u_s.EW
season decay                  weight λ^(S − s);  λ_BUM 0.95, λ_CALL 0.89, λ_SELL 0.73
                              (the thread's year-over-year r divided by within-season r: 0.709/0.748, 0.647/0.725, 0.550/0.751) [T→A]
BUM_c                         −100 · Σ λ^(S−s) D_s(miss) / Σ λ^(S−s) u_s.EW           (0 = league average for that season)
CALL100, SELL100, CSAE100     100 · Σ λ^(S−s) D_s(x) / Σ λ^(S−s) u_s.n_close
shrinkage                     x_shrunk = x · N/(N + k), N = decayed close takes; k_BUM = k_CALL = 220, k_SELL = 270 (§4.4)
CSAE per game                 CSAE100_shrunk · (raw close takes / raw games) / 100
edge CSAE                     per edge, 100 · Σ λ_SELL^(S−s) D_s(edge) / (Σ λ_SELL^(S−s) n_edge + 270)
tilt_out_minus_in             edge CSAE(out) − edge CSAE(in)      (shape of the zone, not its size)
qualified                     raw close takes ≥ 300 (the site's qualification line)
season grade                  knots (−30, 50) (−14, 60) (−5, 70) (5, 80) (14, 90) (30, 99) on BUM_shrunk;
                              inner knots are the site's season bands [T], end knots [A]
```

Centring per season is the important choice. It scores each season against that season's own league line, which removes the between-season zone drift that §5.1 measures.

### 4.4 Shrinkage constant [X]

FBQ-822 shrank toward zero by an empirical-Bayes rule. Inverting its table (`n_close · (raw/shrunk − 1)` on 91 qualified umpires with |shrunk BUM| > 1) gives a median k of 236 close calls (IQR 203–261), and 272 for SELL. The thread's split-half reliability (r = 0.748 on halves of about 600 close calls) gives k = 600 · (1 − 0.748)/0.748 = 202. Stage B's 220 and 270 sit between the two.

### 4.5 Pregame game row (stage C)

```
bum_z               (BUM_shrunk − mean) / SD over qualified umpires in the state table
bum_third           low / mid / high by the floor(n/3) and floor(2n/3) order statistics of qualified BUM_shrunk
csae_z              same for CSAE per game
zone_lean           "pitcher" if CSAE per game ≥ +1.0, "hitter" if ≤ −1.0, else "neutral"
                    (1.0 is 0.44 of the 2.26 umpire SD in the 2026 replay)
bum_direction_proxy −bum_z      (low BUM leans pitcher; r −0.58 with CSAE across umpires)
info_d_k_per_starter   k_per_cs · CSAE_pg · 0.5 · starter_pa_share      (0.21, 0.62 by default)
info_d_bb_per_starter  bb_per_cs · CSAE_pg · 0.5 · starter_pa_share     (−0.20)
info_d_runs_game       runs_per_cs · CSAE_pg                            (−0.125 [A, framing literature])
shadow_weight 0,  role "shadow_log_only"
```

The 0.21 and −0.20 per called strike are CLA-095's count-leverage constants [R]. **§7.6 shows these full-size shifts are about three times too large on real legs.** A production config should pass `k_per_cs 0.074, bb_per_cs −0.07, runs_per_cs −0.044` (scale 0.35, in line with CLA-170's executed 0.04–0.08 strikeouts per starter per SD). Either way the shifts are information only.

Status flags, in this order: `NO_ASSIGNMENT`, `NO_HISTORY`, `UNQUALIFIED`, `LOOKAHEAD` (state built through the slate date or later), `NO_CLOCK`, `ASSIGNMENT_AFTER_BUILD`, `BUILT_AFTER_FIRST_PITCH`, `BACKFILL_ONLY`, and the non-blocking `ASSIGNMENT_TIME_UNKNOWN`. `usable_prebet` is true only if no blocking flag is present. CLA-260 let a missing clock pass because jq orders null before strings. Here a missing clock blocks.

### 4.6 Leg row (stage D)

```
pays_on        side yes → the contract direction; side no → the opposite
helps          the direction a pitcher-friendly zone helps: K, OUTS → over;  BB, HITS_ALLOWED, ER, TOTAL, F5_TOTAL, TEAM_TOTAL → under
mech_sign      +1 if pays_on == helps else −1
signed_bum_proxy  mech_sign · (−bum_z)          signed_csae_pg  mech_sign · CSAE_pg
P_over         mid if pays_on is over, else 1 − mid
info shift     K, BB: Poisson λ solved from P(X ≥ line) = P_over (bisection on [0.01, 30], 50 steps);
                      ΔP_over = pmf(line − 1; λ) · Δ(K or BB per starter)
               TOTAL: ΔP_over = φ(Φ⁻¹(1 − P_over)) / 4.4 · Δruns          [σ 4.4 runs, A]
               F5_TOTAL: σ 3.0, Δruns · 0.55;  TEAM_TOTAL: σ 3.1, Δruns · 0.5   [A]
               OUTS, HITS_ALLOWED, ER: null (not modelled)
info_shift_pp  100 · ΔP_over if pays over, else −100 · ΔP_over
applied_shift_pp 0,  never_gate true
```

Example audit line (fixture leg L0):

```
BUM shadow | Ump 23 | BUM 5.3282 B z 0.7674 high | zone pitcher 2.5718 cs/g | K yes over 2 pays over | info 0.9521 pp | applied 0 | ok
```

---

## 5. Does it compute correctly? (real day and fixtures) [X]

### 5.1 Stage A on the one real day

| Curve rule | Close takes | Misses / expected | Pooled BUM | CSAE per game | CALL per game | SELL per game | Max identity residual |
|---|---:|---:|---:|---:|---:|---:|---:|
| prior season (2024 curve, as-of) | 551 of 2,267 (24.3%) | 160 / 167.1 | +9.5 | −4.23 | +0.47 | −1.94 | 0 |
| same season (2025 curve, look-ahead) | 520 (22.9%) | 160 / 159.0 | +7.1 | −1.55 | −0.07 | −0.45 | 0 |

- The identity CSAE = CALL + 2·(SELL + RB) holds to rounding in all 15 games.
- The close-take share (23–24%) matches the thread's "about 75% of takes are routine" [T].
- Under the as-of 2024 curve, 14 of 15 umpires show negative CSAE. The 2025 top-edge curve sits far below 2024's (true strikes 0.1 in inside the top edge were called 23% of the time in 2025 against 37% in 2024 [F]). So a prior-season curve on its own makes every umpire look like a squeezer. Stage B's within-season centring removes this, and it is why the stage-A rows are never used without stage B.
- One game shows the surprisal weighting at work: Mike Estabrook's 17 misses against 11.4 expected give a game BUM of −86.8 (F). The same miss count is a C for Willie Traynor (−9.2), because Traynor's 17 misses came on 54 close takes, against 38 for Estabrook.

### 5.2 Stage B on the synthetic two-season fixture

The fixture has 24 umpires, 2 seasons × 60 days × 6 games, and 3 malformed rows. True BUM skill is planted at {−12, −6, 0, 6, 12}, plus a SELL bias, an outside-minus-inside tilt, and a league-wide −1.0 SELL shift in season 2.

| Check | Result |
|---|---|
| corr(BUM_shrunk, planted skill) at 2027-03-26 | 1.000; slope 0.82 (the shrinkage) |
| corr(SELL100_shrunk, planted bias), corr(tilt, planted tilt) | 1.000, 1.000 |
| Mean BUM, SELL, CSAE per game across umpires after the season-2 shift | 0, 0, 0 (the shift is removed) |
| Rows built from same-date or later games | 0 of 720 |
| First-day rows | null (no history) |
| First qualified as-of date in season 1 | 2025-05-07, the umpire's 9th game (300 close takes at 36 per game) |
| Malformed rows (null umpire, null close count) | skipped |

### 5.3 Stage C and D fixtures

Eleven assignment cases (OK pitcher lean, OK hitter lean, OK mid, no assignment, no history, unqualified seed, assignment after build, built after first pitch, backfill, look-ahead, assignment time unknown) each produce their flag, and only the three OK cases plus time-unknown are `usable_prebet`. Fourteen leg cases cover every market branch, both sides, NOT_MLB, UNSUPPORTED_MARKET, NO_UMP_ROW, an unusable game and PROT_REQUIRED_MISSING. Every sign agrees with the mechanism:

| Leg | Umpire lean | Info shift (pp) |
|---|---|---:|
| K YES 2+ at 93c | pitcher (+2.57 cs/g) | +0.95 |
| K NO 9+ at 95c | pitcher | −0.90 |
| Total NO over 13.5 at 94c | pitcher | +0.87 |
| K YES 2+ at 93c | hitter (−2.79 cs/g) | −1.03 |
| BB YES 3+ at 30c | hitter | +4.67 |
| F5 total YES under 6.5 at 80c | pitcher | +1.65 |
| Team total YES over 3.5 at 55c | pitcher | −2.05 |

These are full-size shifts for umpires about 1.2 SD from average. §7.6 shows the real-leg scale is at most about a third of this.

### 5.4 Stage C on the real 2026 replay

2,375 games, seeded with the 2023–2025 prior table: 2,163 rows carry a usable umpire, 135 have no assignment and 77 are unqualified. Every row carries `NO_CLOCK` and `BACKFILL_ONLY`, because no file records when assignments were posted. Zone lean splits 726 pitcher, 736 neutral and 778 hitter; the umpire CSAE-per-game SD is 2.26. The seed CSAE is a proxy (CALL + 2·SELL; RB is not in the table), labelled `csae_proxy` on every seed row.

---

## 6. Pipeline

```
nightly, after the last game of date t−1 (season S):
  takes(t−1) with plate_x, plate_z, sz_top, sz_bot, description, ORIGINAL call (pre-challenge), batter side  ─┐
  plate umpire per game (statsapi officials)                                                                ├─ stage A → game_stats(t−1)
  difficulty curves for season S−1 (or the current season's as-of curve once refit)                        ─┘
  stage B over all game_stats → asof rows + ustate rows "as of t"
pregame, slate t (each build):
  assignments with first_seen_utc (poll statsapi; keep the first time each umpire appears)  + clock row
  stage C(ustate as of t, assignments, clock) → shadow_game rows
  stage D(shadow_game, leg requests from prewarm / placer / Dabble board) → shadow_leg rows
  pre-bet audit prints audit_line for MLB legs; nothing else reads the fields
post-game:
  join shadow_leg rows to results for the forward ledger (§10)
```

Off-season: build `ustate` with `final_as_of` set to Opening Day. The first two weeks of 2027 then use the decayed 2023–2026 state and the 2026 final league line. Following the thread, treat second-half 2026 behaviour as the best guide for an umpire under the challenge system: umpires opened 2026 calling their 2025 edge (r 0.608), then reshuffled after the All-Star break (r 0.393) [T]. The λ values above do not model that break, which is one reason the weight stays zero.

---

## 7. Walk-forward backtest on real legs [X unless marked]

### 7.1 Design

- **Feature timing.** Each game's BUM comes from 2023–2025 seasons only (FBQ-822 F3 prior), so it is strictly pregame for every 2026 leg. It is not updated within 2026: this tests the season-opening value, which is what a 2027 builder would hold in April.
- **Baseline.** The side's Kalshi mid at quote time. Earlier work found the mid calibrated in this band, and it is again here (§3).
- **Leg signing.** A pitcher-friendly umpire helps YES strikeout overs and hurts NO sides, so every slope is reported per SD in the leg-favouring direction.
- **Errors.** Standard errors are clustered by date (184 clusters). YES and NO sides of one contract are near mirror images; pooled rows are reported with that clustering, and YES-only rows as the clean single-sided number.

### 7.2 Hit rate against mid and ask, by BUM third (16,617 sides)

| Side | Third | n | Games | Hit | Mid | Ask | Hit − mid (pp) | SE | Hit − ask (pp) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| YES | low BUM (pitcher-leaning) | 2,682 | 769 | 51.60 | 51.27 | 52.03 | +0.33 | 1.07 | −0.43 |
| YES | mid | 2,693 | 758 | 49.68 | 51.06 | 51.81 | −1.37 | 1.23 | −2.13 |
| YES | high BUM | 2,829 | 815 | 50.94 | 51.01 | 51.75 | −0.08 | 1.27 | −0.81 |
| NO | low BUM | 2,752 | 769 | 51.74 | 51.86 | 52.61 | −0.11 | 1.07 | −0.87 |
| NO | mid | 2,782 | 758 | 52.73 | 52.03 | 52.78 | +0.71 | 1.22 | −0.05 |
| NO | high BUM | 2,879 | 815 | 52.07 | 52.00 | 52.73 | +0.07 | 1.27 | −0.67 |

The pattern does not order with BUM. The middle third has the largest deviations on both sides, in opposite directions, which is what noise on mirrored sides looks like. Every cell loses to the ask.

### 7.3 Slopes per umpire SD, leg-favouring direction

| Feature (2023–2025 prior, shrunk) | Rows | Slope (pp per SD) | SE | z |
|---|---:|---:|---:|---:|
| BUM (−z), all sides | 16,617 | +0.44 | 0.70 | 0.63 |
| BUM, YES only | 8,204 | +0.58 | 0.70 | 0.83 |
| BUM, NO only | 8,413 | +0.27 | 0.69 | 0.39 |
| BUM, March–June | 8,501 | −0.58 | 1.01 | −0.57 |
| BUM, July–September | 8,116 | +1.50 | 0.94 | 1.59 |
| BUM, YES with \|z\| ≥ 1 | 2,705 | +1.29 | 0.76 | 1.69 |
| Joined panel: BUM | 15,902 | +0.55 | 0.71 | 0.77 |
| SELL (+z) | 15,902 | +0.23 | 0.66 | 0.36 |
| CALL (+z) | 15,902 | −0.38 | 0.71 | −0.54 |
| CSAE proxy, CALL + 2·SELL (+z) | 15,902 | +0.21 | 0.66 | 0.32 |
| Outside-edge tilt (+z) | 15,902 | +0.23 | 0.65 | 0.36 |

Nothing reaches z = 2. The two halves of the season have opposite signs. The July–September slope (z 1.6) is the period when, according to the thread, umpires had reshuffled their zones under the challenge system. That makes it the most interesting cell for 2027, but it is one of eleven looks here and does not survive any correction.

### 7.4 Brier score and log loss: mid against mid plus FBQ-822's isolated BUM shift

FBQ-822's C11 model adds a BUM term fitted on 2023–2025 outcomes. Its shift correlates −0.995 with BUM on YES rows and +0.995 on NO rows (correctly sign-flipped) and moves probability by 0.64 points on average. Applied to the mid as a log-odds shift:

| Measure | Value |
|---|---|
| Rows | 16,617 |
| Brier, mid | 0.239655 (SE 0.000793) |
| Brier, mid + BUM shift | 0.239669 (SE 0.000798) |
| Δ Brier (positive favours BUM) | −0.000014 (SE 0.000119) |
| Δ log loss (positive favours BUM) | −0.000033 (SE 0.000250) |
| YES only, Δ Brier | +0.000012 (SE 0.000122) |
| Fitted weight on the shift, full sample (1 = FBQ-822's size) | 0.40 (SE 0.74) |

Month-ahead walk-forward (weight refit on all earlier months, scored on the next):

| Month | Weight trained | n | Δ Brier |
|---|---:|---:|---:|
| 2026-05 | −0.50 | 2,826 | +0.000228 |
| 2026-06 | −1.79 | 2,711 | −0.000716 |
| 2026-07 | −0.71 | 2,621 | −0.000363 |
| 2026-08 | +0.13 | 3,026 | +0.000005 |
| 2026-09 | +0.18 | 2,469 | +0.000046 |

The refit loses in total, and through July it carries the wrong sign. For comparison, CLA-260 found the same null for the SELL-chain term: −0.000019 [R].

### 7.5 Dabble-style side pick (7,597 two-sided contracts)

| Rule | n | Hit | Mid | Hit − mid (pp) | SE |
|---|---:|---:|---:|---:|---:|
| Take the side BUM favours | 7,597 | 50.19 | 50.05 | +0.14 | 0.70 |
| Take the side BUM favours, \|z\| ≥ 1 | 2,502 | 51.88 | 50.18 | +1.70 | 1.18 |
| Take the higher-mid side | 7,597 | 58.12 | 58.33 | −0.22 | 0.36 |

BUM picks a coin flip. The higher-mid side wins 8 points more often. For a 16-leg Dabble slip, side choice should follow the price. BUM may be printed next to a pick but never chosen from.

### 7.6 Stage D's information shift on real legs (15,902 sides)

Stage D's full-size shift comes from the seed CSAE proxy and the framing constants. It averages 2.06 points in absolute value (largest 9.6). If it were the right size, regressing hit − mid on it would give a slope of 1.

| Test | Value |
|---|---|
| Slope of (hit − mid) on the shift, all sides | 0.08 (SE 0.25) → full size rejected at z = (1 − 0.08)/0.25 = 3.6 |
| YES only | 0.09 (SE 0.26) |
| March–June / July–September | −0.30 (0.35) / +0.47 (0.37) |
| Hit − mid where the lean favours the leg / opposes it | +0.24 (SE 0.85) / −0.54 (0.85) |
| Δ Brier from applying the shift at scale 1 | −0.000561 (SE 0.000339): worse |
| at scale 0.5 / 0.35 / 0.2 / 0.1 | −0.000113 / −0.000044 / −0.000005 / +0.000004 |
| Month-ahead fitted scale (clamped at 0) | 0 in each of May to September |

The "neutral" group's hit − mid of +0.09 (SE 0.18) means nothing: both sides of a neutral contract fall in that group, so they cancel by construction.

Reading: the mechanism chain (umpire called strikes × strikeouts per called strike) overstates the effect on real 2026 legs by a factor of at least 2 and probably 3 or more. Plausible reasons are prior-season SELL decaying faster than assumed (year-over-year r 0.43–0.54 in the rebuild [F]), the 2026 challenge system overturning extra strikes, and the proxy missing RB. A scale of 0.35 or below is statistically indistinguishable from zero, so the honest default is zero.

### 7.7 Floors and ceilings at 85c and above [F]

The replay panel stops at 70c, so the 90%+ question rests on FBQ-822's own tail check (`fbq822_f3_market_audit/FBQ822_F3_market_audit.md`). On 10,989 strikeout sides priced 85–99c (2,301 games, 184 dates), prior-only BUM thirds give these bust rates:

| Group | High-BUM bust | Low-BUM bust | High − low success (pp) | 95% CI |
|---|---:|---:|---:|---|
| All | 10.33% | 9.63% | −0.70 | −2.3 to +0.8 |
| YES floors | 10.82% | 10.40% | −0.43 | −3.2 to +2.3 |
| NO ceilings | 10.10% | 9.27% | −0.83 | −2.7 to +1.2 |

The direction matches the mechanism (low-BUM umpires lean pitcher, which helps floors), and the size is within noise. The YES-floor rows are `*PROT` candidates. For them, the CLA-205/210/276 finding that `*PROT YES` under 96c misses its price matters far more than any umpire term [R].

### 7.8 What a true effect would take to see

- At FBQ-822's fitted size (about 0.6 points per SD on mid-band YES legs) and this season's SE of 0.70, z = 2.5 needs about (2.5 · 0.70 / 0.6)² ≈ 8 seasons of mid-band quotes.
- On 90%+ floors the shift shrinks with the density, to about 0.25 points per SD, while the SE falls only to about 0.5 per season. That needs about 25 seasons, consistent with CLA-199's 45 for the BUM contrast at 2027 size.
- Leg-level proof is therefore out of reach. Promotion has to go through the mechanism chain (§10).

### 7.9 Dollars

Take a 4-leg Kalshi parlay of 90% legs at $5. A 0.3-point improvement on one leg (the most the scale-0.35 shift gives a 1-SD umpire on a floor) raises ticket hit probability from 65.61% to 65.83%. At a fair payout of $7.62 that is worth about $0.02 per ticket. Section 7.6 shows the realised value is indistinguishable from $0 and the full-size shift is negative.

### 7.10 Multiple-testing ledger entry

This report made 44 looks at outcome data: 6 third cells, 11 slopes, 2 Brier/log-loss comparisons plus 5 month-ahead months, 3 side-pick rules, 4 information-shift slopes, 5 scale points, 5 month-ahead scale fits, 2 lean groups and the YES Brier. There were 0 promotions and 0 cells at |z| ≥ 2 in the favourable direction; the one |z| > 2 result is the rejection of the full-size shift (§7.6). Add 44 tested versions under "BUM / umpire skill (MLB)".

---

## 8. Shadow-output schemas and consumer contract

### 8.1 `cla289.bum.game_stats.v1` (stage A, one per game)

`kind, schema, pk, d, hp_id, hp, dn, curve_rule, curve_season, curve_in_season, n_take, n_close, sell_n, call, sell, rb, csae, identity_resid, aw, ew, zr_aw, zr_ew, misses, exp_misses, extra_strikes, squeezed, edge_csae{in,out,top,bot: {n, n_close, csae}}, bum_raw_game, bum_grade_game, bum_letter_game`

### 8.2 `cla289.bum.asof.v1` / `cla289.bum.ustate.v1` (stage B)

`kind, schema, pk (asof) | as_of_date (ustate), d, hp_id, hp, season, close_prior, games_prior, close_w_bum, qualified, through, league_src_current, bum_raw_c, bum_shrunk, bum_grade, bum_letter, zr_bum_shrunk, call100_shrunk, sell100_shrunk, csae100_shrunk, close_per_game, csae_pg_shrunk, edge_csae100_{in,out,top,bot}_shrunk, tilt_out_minus_in_shrunk`

`through` is the last game date used. A row with `through >= slate_date` is a look-ahead and stage C flags it.

### 8.3 `cla289.bum.game.v1` (stage C, one per scheduled game)

`kind, schema, pk, slate_date, away, home, first_pitch_utc, hp_id, hp, assign_src, first_seen_utc, generated_at_utc, state_kind, state_through, close_prior, games_prior, qualified, bum_shrunk, bum_grade, bum_letter, bum_z, bum_third, zr_bum_shrunk, call100_shrunk, sell100_shrunk, csae100_shrunk, csae_pg_shrunk, csae_z, tilt_out_minus_in_shrunk, zone_lean, bum_direction_proxy, info_d_k_per_starter, info_d_bb_per_starter, info_d_runs_game, dist_n_qualified, dist_bum_mean, dist_bum_sd, flags[], usable_prebet, shadow_weight (=0), role (="shadow_log_only")`

### 8.4 `cla289.bum.leg.v1` (stage D, one per leg request)

`kind, schema, leg_id, pk, ticker, product, market, direction, side, line, pays_on, mid, ask, prot, hp, bum_shrunk, bum_letter, bum_z, bum_third, csae_pg_shrunk, zone_lean, mech_sign, signed_bum_proxy, signed_csae_pg, info_shift_pp, applied_shift_pp (=0), usable_prebet, flags[], never_gate (=true), audit_line`

Leg request format (what a consumer sends): `{kind: "leg", leg_id, pk, market, direction: "over"|"under", side: "yes"|"no", line, mid, ask, prot, product: "kalshi_parlay"|"dabble"|..., sport?, ticker?}`. For Kalshi strikeout ladders, `line` is the k in "k+" and `direction` is `over`.

### 8.5 Who reads what

| Consumer | Reads | May do | Must not do |
|---|---|---|---|
| Kalshi parlay builder (`prewarm_pool.py`, `fast_parlay_placer.py`) | `cla289.bum.leg.v1` for MLB legs | copy `bum_shrunk`, `bum_third`, `zone_lean`, `signed_csae_pg`, `info_shift_pp`, `flags` into the immutable pre-bet snapshot | filter, rank, re-rung, size, or treat `PROT_REQUIRED_MISSING` as anything but a duplicate of its own `*PROT` rule |
| Booster builder (`tail_total_boosters.py`, BP-88; no MLB branch today) | the same, for TOTAL / F5 / TEAM_TOTAL legs | print `signed_csae_pg` next to the booster | veto or confirm a tail total; CLA-216 found 0 of 16 umpire veto tests passing |
| Dabble 16-leg builder | `cla289.bum.leg.v1` | print the audit line beside each MLB pick | choose sides (§7.5), change leg count, swap legs |
| Pre-bet audit | `audit_line`, `usable_prebet`, `flags` | print one line per MLB leg; print the first blocking flag when `usable_prebet` is false | block a ticket or change a price |
| Post-mortem | `cla289.bum.leg.v1` joined to results | tag a missed leg "zone against" when `signed_csae_pg ≤ −1` and count it in the forward ledger | propose a rule from post-mortem tags (the CLA-098 post-mortem bias) |

---

## 9. Unit-test examples

The executed reference values are the jq outputs in `CLA-289_scripts/` and `CLA-289_scripts/tests/`. `test_bum_shadow.py` asserts the Python port against them; it has never been run. Hand-checkable examples:

| # | Input | Expected |
|---|---|---|
| 1 | 2024 top-edge strike knots (0.1, 0.3717) (1, 0.7161) (2, 0.8269) (3, 0.8942); \|d\| = 0.55 in | g = 0.3717 + (0.7161 − 0.3717)·0.45/0.9 = 0.5439 |
| 2 | same knots, \|d\| = 4.0 | g = 1 − 0.1058·e^(−1) = 0.9611 |
| 3 | miss weights at g 0.5 and 0.99 | 0.6931 and 4.6052; ratio 6.64 (the site's "6.6×") |
| 4 | toy game: strike d +0.5 called ball (g 0.6), ball d −0.5 called strike (g 0.6), ball d −3 called ball (g 0.95), strike d +3 called strike (g 0.95) | CALL = (0 − 0.6) + (0 − 0.6) + (1 − 0.95) + (1 − 0.95) = −1.1; SELL = 1 − 0.4 = 0.6; RB = 0 − 0.05 = −0.05; CSAE = (0 − 0.6) + 0.6 − 0.05 + 0.05 = 0; identity: −1.1 + 2·(0.6 − 0.05) = 0 ✓ |
| 5 | season grade at BUM −14 / 0 / +14 / +40 / −40 | 60 / 75 / 90 / 99 / 50 |
| 6 | game grade at +16 / +36 / −16 | 80 / 90 / 70 |
| 7 | shrink: raw BUM 4.475 on 3,550 close calls, k 220 | 4.475 · 3550/3770 = 4.214 (FBQ-822 table: 4.215) |
| 8 | stage C without a clock row | every row flagged `NO_CLOCK`, `usable_prebet` false |
| 9 | stage D sign table (pitcher lean): K YES over +, K NO over −, TOTAL NO over +, BB YES over (hitter lean) + | as in §5.3 |
| 10 | stage B first-day rows | `bum_shrunk` null, `close_prior` 0 |

---

## 10. Promotion criteria and kill rule

Promotion means moving from weight 0 to any nonzero use. It needs Blaine's explicit approval after he has seen the evidence, and a forward t ≥ 3.0 on single-contract paper tests, with this report's 44 looks counted.

### 10.1 Implementation gates (before any 2027 leg result is read)

- **I1.** Stage A on 2027 pitch data grades the original pre-challenge call. If challenge logs are unavailable, carry a `CALL_SOURCE_FINAL` flag and keep weight 0.
- **I2.** Stage B centring holds on the live season: the mean of qualified umpires' BUM, SELL and CSAE per game is within ±0.1 SD of zero on every as-of date after day 7. This is the check the FBQ-801 uncentred index failed [R CLA-216].
- **I3.** Assignment capture records `first_seen_utc` for at least 95% of games, and `ASSIGNMENT_AFTER_BUILD` is under 5% of games across the first 30 slate days.
- **I4.** The Python port passes `test_bum_shadow.py` and matches jq stage outputs on one real 2027 slate to 1e-4.
- **I5.** Stability replication: shrunk BUM's 2026→2027 first-half correlation is at least 0.5. The thread's ABS-era figure is 0.393 post-break [T], so this may fail.

### 10.2 Response gates (pre-registered, mechanism first)

- **R1, mechanism.** On 2027 games through July 31, regress the starters' strikeouts minus a pregame expectation on as-of `csae_pg_shrunk`. The slope must be positive with z ≥ 3 and between 0.03 and 0.10 strikeouts per called strike per starter. The same test on walks must come out negative.
- **R2, scale.** On real 2027 Kalshi strikeout sides, the fitted scale on `info_shift_pp` must be at least 0.3 with z ≥ 3, and month-ahead Brier must beat the mid in at least 4 of 6 months.
- **R3, both tails.** At 85c and up, floors and ceilings must move in opposite directions in line with `mech_sign`. A same-sign result, as in CLA-216's totals, means the signal is not a zone effect.

### 10.3 What passing buys

At most an additive log-odds shift capped at ±0.5 points on MLB strikeout and walk legs, with BUM printed in the audit. Never a gate, veto, selector, rung choice, stake change or Dabble side pick.

### 10.4 Kill rule

Retire the logger on 2027-11-15 if R1 has z < 1.5. Retire it at once if I2 fails for 14 consecutive days.

---

## 11. Reading by priority area

- **Protected star floors (`*PROT` YES strikeout 2+/3+).** The effect is a fraction of a point (§7.7–7.8), and the price-anchor and protected-haircut issues dominate [R]. Log only.
- **Right-tail breakouts (high strikeout rungs).** The mid-band slope is +0.58 points per SD (SE 0.70), not usable. Never use an umpire to justify a higher rung.
- **Independent extreme tail-total boosters.** This replay has no MLB totals quotes. CLA-216's 16 out-of-sample veto tests all failed [R]. Print only.
- **Dabble 16-leg accuracy.** The side pick is a coin flip (§7.5). Keep 16 legs chosen by price and model.
- **Combo multiplier efficiency.** No effect. BUM does not change leg correlation; all of a game's legs share the same umpire, and the same-game pricing rules already govern that.
- **Pre-bet and post-mortem auditing.** This is the real deliverable: one audit line per MLB leg with explicit "not usable" reasons, and a forward ledger that will accumulate the 2027 evidence for §10.

---

## 12. Tickets (research-side; production hooks need Blaine's yes)

| # | Ticket | Owner | Blocking? |
|---|---|---|---|
| T1 | Nightly 2027 pitch-level take pull with original calls and plate umpire; stage A/B job writing `ustate` | research | needed for any 2027 use |
| T2 | Officials poller storing `first_seen_utc` per game (statsapi) | research | needed for `usable_prebet` |
| T3 | Wire stage D into the pre-bet audit as a print-only MLB line | production; needs Blaine's approval | no |
| T4 | Run `python3 -m unittest test_bum_shadow -v` wherever Python runs; fix any parity break | any Python-enabled worker | before T3 |
| T5 | Re-run §7.3–7.6 on 2027 data at the All-Star break with in-season as-of state (stage B), not only the season-opening prior | research | gate R2 |
| T6 | Decode `fbq822_work/takes_2023..2026.parquet` (zstd, od+jq decoder) to run stages A/B over four real seasons and check the centring gate I2 on history | research, fork job, about 30–60 min | no |

---

## 13. Limits

- The replay's BUM is a single 2023–2025 pooled prior, frozen for all of 2026. It tests the Opening Day value, not stage B's in-season updates.
- 2026 takes include calls later overturned by challenge (FBQ-822 had no challenge logs) [F]. That does not touch the 2023–2025 prior, but it matters for any 2026-based seed for 2027.
- Assignment posting times are not recorded anywhere on disk. The replay assumes the umpire was known before each quote. CLA-260 made the same assumption.
- The replay covers asks from 35 to 70c only; the 85c+ evidence is FBQ-822's [F].
- The seed CSAE is a proxy (CALL + 2·SELL). The true CSAE needs RB, which stage A computes from pitches but the public and FBQ tables lack.
- The curve extrapolation beyond 3 in and the grade end knots are assumptions. They affect routine-pitch weights and extreme grades, not the betting tests.
- One day of located pitches cannot validate stage A against the site's published grades. That needs the T6 decode.
- On malformed input the jq and the Python port differ. The jq errors where the port returns nulls or zero: a game with no routine takes in stage A, and a leg with a null `market`, or a null `mid` on an under-paying side, in stage D. Production should validate inputs before stage A and stage D rather than rely on either behaviour.
- The saved `.jq` copies of the extract, adaptor, analysis and fixture programs could not be re-run from file, because `jq -f` is refused. They were copied verbatim from the commands that produced the outputs.

---

## 14. Files (`research/claude_architect/reports/CLA-289_scripts/`)

| File | Rows | What |
|---|---:|---|
| `stage_a_bum_games.jq`, `stage_b_asof.jq`, `stage_c_shadow_games.jq`, `stage_d_shadow_legs.jq` | | stage programs, run inline (`jq -s -c '<body>'`) |
| `stage_x0_legs_extract.jq`, `stage_x1_replay_adaptor.jq`, `analysis_*.jq`, `gen_fixture_*.jq` | | extract, adaptor, the analysis passes of §7, fixture generators |
| `curves_2023_2026.jsonl` | 32 | FBQ-822 season difficulty-curve knots |
| `cfg_same_season.json` | 1 | stage A config for the look-ahead diagnostic |
| `stage_a_out_20250704.jsonl`, `stage_a_out_20250704_same_season.jsonl` | 15, 15 | stage A on the real day under both curve rules (the first file predates the `curve_rule` field) |
| `prior_ump_f3.jsonl` (+ `DECODE_NOTES.md`, `prior_ump_f3.check.json`, page files) | 102 | decoded FBQ-822 prior umpire table |
| `legs2026.jsonl` | 16,868 | replay leg panel from the FBQ-822 CSV |
| `replay2026_inputs.jsonl`, `replay2026_legreq.jsonl` | 19,345, 16,868 | seeds, assignments, leg requests |
| `replay2026_games.jsonl` | 2,375 | stage C on the replay |
| `shadow_bum_legs_replay2026.jsonl` | 16,868 | stage D on the replay, with outcome carried for analysis |
| `out_a_terciles_slopes.json`, `out_b_brier.json`, `out_c_sidepick.json`, `out_d_components.json`, `out_e_info_shift.json`, `out_f_kappa.json` | | §7 results |
| `tests/fixture_b_games.jsonl`, `tests/expected_b.jsonl` | 723, 744 | stage B fixture and output |
| `tests/fixture_c_ustate.jsonl`, `tests/fixture_c_clock.json`, `tests/fixture_c_assign.jsonl`, `tests/expected_c.jsonl` | 24, 1, 12, 11 | stage C fixture and output |
| `tests/fixture_d_legs.jsonl`, `tests/expected_d.jsonl` | 14, 14 | stage D fixture and output |
| `bum_shadow.py`, `test_bum_shadow.py` | | Python port and unittest file; **never executed** |
| `README.md` | | exact command lines and notes |
