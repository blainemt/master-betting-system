# CLA-613: Live and sharp-market integration: shot-attempt-to-SOG conversion, blocked and missed shots (NHL-01, tenth brief)

Worker 4, Claude Architect, December 28, 2026, 04:58 to about 05:45 AM PT. Research, specification and prototype only. No bets, RFQs, production edits, daemon restarts or commits. No SQLite database, `-wal`/`-shm` file, parquet file or network source was opened. Every result here uses games played on or before December 26, 2026. The December 27+ holdout stays sealed: the extract filters on Pacific game date below `2026-12-27` before it emits a row.

Run with jq only (python was refused in this runner, as in earlier briefs). Programs and extracts are in `research/claude_architect/reports/CLA-613_scripts/` (README there). The Python prototype `cla613_nhl_live_shot_gate.py` is **unexecuted**.

---

## 0. Verdict (read this first)

1. **Within a game, the conversion ratio carries no information.** After the 1st or 2nd period, a skater's attempts, SOG, blocked count and missed count add almost nothing to a pre-game rate plus a remaining-time clock for predicting his rest-of-game SOG.
   - Walk-forward over 201 test games: every Brier change is between −26 and +53 ×10⁻⁵, against a base Brier of 0.09 to 0.23.
   - Nothing clears 2 game-clustered SE except one: the split-component model (SOG, blocked and missed entered separately) is *worse* after P1 for 3+ SOG (+52 ± 24).
   - Given attempts, an extra on-target shot predicts slightly *fewer* remaining SOG (fitted coefficient −0.08 to −0.12 on SOG). Blocked and missed attempts carry more forward volume (0.09 to 0.30) than SOG does (0.01 to 0.07).
   - This is the in-game version of CLA-520's finding that on-net accuracy is noise and volume persists.
2. **The live error worth acting on is calibration, not features.** Poisson time-decay of the pre-game rate overstates "1+ more SOG" by 3.5 pp after P1 (63.6 rated vs 60.1 hit, n 6,669) and 3.7 pp after P2 (40.6 vs 36.9). The top band is the worst: rated 88.0, hit 81.6 after P1. SOG is over-dispersed, so any live SOG floor needs a negative-binomial tail or an empirical haircut.
3. **One live gate signal survives: the silent shooter.**
   - A skater with 0 attempts (not just 0 SOG) after two periods reaches 1+ SOG well below the decay rate. Residuals by fold: −8.8 / −6.9 / −5.4 pp, against −4.4 / −1.3 / −4.4 for 0-SOG players who did attempt. Pooled gap −4.5 pp, z about 2.4 without clustering.
   - Mechanism: low deployment that night. The silent group's full-game TOI is 0.968 of its prior average, against 0.997 for the others; only 2.8% fall below 60% TOI. It is not an injury signal.
   - Blocked and missed attempts are *not* a bad sign: 0-SOG players with 1–2 attempts are near calibrated (26.3 hit vs 27.7 rated after P2).
4. **Kalshi venues: the shot state adds nothing to points NO, goal NO or game totals.**
   - **Goal NO:** own P1 attempts trim rest-of-game goal Brier by 16 ± 6 ×10⁻⁵ (2.7 SE, about 0.2% of base) and reverse after P2 (+4 ± 4). Economically zero.
   - **Points NO:** team attempts, team SOG and game goals so far are all null.
   - **Game totals:** P1 game shots add nothing to remaining goals (RMSE 1.889 → 1.888, n 317).
   - **In-game Kalshi totals:** at the intermissions the price is calibrated at 85c+ (side rated 0.913, hit 0.943, 35 rungs and 14 games after P1; 24 of 24 after P2). High-shot P1 games show no positive residual (−0.16 vs −0.07, 5 vs 9 games).
5. **The live points-NO clock is calibrated except for low-rate players.** `exp(−r × f)` matches the hit rate within 3 pp in 16 of 20 position × band × period cells (within 2 pp in 11).
   - It overstates NO by 2.1 to 4.8 pp for skaters with a pre-game rate under 0.25 points per game, which is the band that produces 90%+ live NO ratings.
   - A walk-forward OLS-Poisson version rated low-rate P1 defencemen at 92.0% NO; they hit 85.3% (n 286, all three folds below rated).
6. **Steam and injury news.** NHL prop steam stays untestable on readable files: the Odds API archive holds props only at the close (CLA-114), and NHL opens exist for 94 games (CLA-113). The integration is therefore procedural:
   - Re-quote after any line move or lineup news; never shift a probability.
   - Run the goalie-confirmation and T-90 gate (BP-85) before any NHL leg.
   - Run staleness checks on the state tape and the quote (§5).
7. **Promotions: 0. About 112 looks** are counted in §9.
   - Shadow outputs: `NHL_LIVE_SOG_SILENT` (veto and haircut on live SOG or Dabble-style floors), `NHL_LIVE_CLOCK_HAIRCUT` (points NO, low-rate floor), `NHL_LIVE_SHOT_STATE_NULL` (a logged control that should stay null).
   - None may touch live tickets until Blaine signs off and forward t ≥ 3.0.

**What this means for winning each leg:**
- No Kalshi NHL shots series exists (CLA-334/428), so the shot-state work lands on: live points/goal NO ratings (clock haircut), Dabble pregame SOG legs (pre-game blocked-share tilt from CLA-520, not live), and post-mortem attribution.
- Protected `*PROT` YES floors are NBA/NFL series only; nothing here changes them.
- Tail-total boosters: in-game shot volume is not a booster signal. Keep the score, the clock and the Kalshi in-game ask.

---

## 1. Scope, data and validation

**Sport scope.** NHL is the only core sport where "shot attempt → SOG, blocked, missed" defines a prop.
- Analogues in the other five sports are covered by sibling briefs and noted in §10: NBA/NCAAB field-goal attempts blocked, NFL/NCAAF targets and completions, MLB batted balls. No soccer, tennis or UFC.

**Source substitution (important).** Every earlier NHL-01 brief used `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` (NHL API play-by-play). That folder no longer exists on disk; the parent holds only `.py` files and it is not tracked in git.
- I used the ESPN game summaries in `data/raw/grading/espn_nhl_*.json` instead: 320 files, 317 games before Dec 27, Oct 28–Dec 26.
- Each holds `plays[]` with `type.text` ∈ {Shot, Goal, Missed, Blocked}, `period.number`, `wallclock`, `participants[]` (shooter/scorer/assister/defender/saver), the box score and a DraftKings `pickcenter` line.
- Player IDs are ESPN athlete IDs, not NHL API IDs. This extract does not join to `data/predictions/nhl_*.json` (production pmf, NHL IDs) or to CLA-520's `nhl_j520.jsonl`, so the baseline here is an as-of empirical-Bayes rate, not the production pmf (§11, Maya item 1).

**Validation.**

| Check | Result |
|---|---|
| Play-by-play SOG (Shot + Goal) = box `S` | 11,406 of 11,412 skater-games |
| Play-by-play missed = box `SM` | 11,409 of 11,412 |
| Play-by-play goals = box `G` | 11,412 of 11,412 |
| Box label `SOG` | matches play-by-play on only 3,139 rows; ESPN's "SOG" column is not shots on goal. Use `S`. |
| In-game Kalshi tape score = ESPN end-of-period score (§3.6 join) | 149 of 149 rows |
| Assists per goal | 3,386 / 2,003 = 1.69 |

**Population totals (skater-games, Oct 28–Dec 26).**

| Pos | n | SOG/g | Attempts/g | On-net share | Blocked share | Goals/g | P1 share of SOG | P3 share | OT share |
|---|---|---|---|---|---|---|---|---|---|
| F | 7,565 | 1.641 | 3.194 | 0.514 | 0.215 | 0.221 | 0.325 | 0.319 | 0.015 |
| D | 3,847 | 1.284 | 3.022 | 0.425 | 0.359 | 0.086 | 0.331 | 0.316 | 0.013 |

Totals: 17,355 SOG, 9,377 blocked and 9,058 missed attempts. These match the CLA-149/520 shares from the NHL API: on-net about 0.49, blocked 0.26, missed 0.25.

**As-of features.** For each player, sorted by date, cumulative sums of games, SOG, attempts, blocked, missed, goals, assists and TOI come from strictly earlier games only. Live models use players with at least 5 prior games.
- `λ = (ps + 5·μ_pos) / (pn + 5)`, with μ_F = 1.641 and μ_D = 1.284 SOG per game.
- `cp = (ps + 20·on_pos) / (pat + 20)`, the shrunk prior conversion.
- Points rate `r = (pg + pa + 5·μ_pos) / (pn + 5)`.
- Trap: the position means are full-sample constants, a mild prior leak with negligible effect at k = 5.

**Walk-forward design.** Three chronological test windows: Nov 16–30, Dec 1–12, Dec 13–26. Each window is fitted on every earlier date (1,079 / 4,357 / 6,961 training rows for SOG). Pooled test: 6,669 player-games in 201 games per state. Brier differences are paired against M0, with SE clustered by game.

---

## 2. What the nine earlier NHL-01 briefs already settled (do not re-test)

| Brief | Settled |
|---|---|
| CLA-149 / CLA-239 | Pre-game conversion-ratio gain is volume; the flag faded on Dec 26 |
| CLA-334 | No venue lists 1+ SOG. 61 of 68 missed 1+ floors had attempts but no SOG. Different-player SOG legs are near independent (+0.016 ± 0.054). Dabble SOG legs hit 60.1% |
| CLA-428 | 0 of 118 losing NHL tickets were rescuable by shot rules; points NO misses are team bursts (team shooting 17.6% vs 10.7%); Dabble Less/More failure modes |
| CLA-520 | Split-half persistence: attempts 0.88; on-net/blocked/missed shares 0.11/0.12/0.08. Only blocked share (forwards) beats production walk-forward (ΔBrier −32 ± 12 for 1+); `f_acc` hurts. Shadow `NHL_BLOCKED_VOLUME_TILT` v2 |
| CLA-075 | In-game Kalshi ask calibrated at 90–99c; confident clock models were wrong (OT and late-run branches) |
| CLA-113 / 114 | Steam passes through about one for one where testable (NBA/NCAAB/MLB); NHL untestable; Kalshi reprices on news 10–20 min after the ESPN stamp, before our archive sees it |

This brief adds the **in-game** layer the earlier ones lacked: per-period shot state, the rest-of-game target and in-game Kalshi quotes.

---

## 3. Live tests

### 3.1 L1: rest-of-game SOG after P1 (k = 1) and after P2 (k = 2)

Target: `rem = SOG in periods k+1 … OT`. Six OLS mean models were fitted on training dates. Each prediction is turned into Poisson tail probabilities (μ floored at 0.02). Here `f = (3 − k)/3` and `dd` = defenceman.

| Model | Features |
|---|---|
| M0 | 1, λ·f, dd·f (pre-game rate plus clock) |
| M1 | M0 + attempts so far·f |
| M2 | M0 + SOG so far·f |
| M3 | M0 + attempts·f + SOG·f (conversion enters as the SOG term given attempts) |
| M4 | M0 + SOG·f + blocked·f + missed·f (split components) |
| M5 | M0 + attempts·prior conversion·f |

Events: E1 = 1+ more SOG; E2 = reach 2+ total (rows with fewer than 2 so far); E3 = reach 3+ total.

ΔBrier ×10⁻⁵ against M0 (negative = better), game-clustered SE in brackets:

| State | Event | n | Hit | M0 rated | M0 Brier | M1 att | M2 SOG | M3 both | M4 split | M5 att·cp |
|---|---|---|---|---|---|---|---|---|---|---|
| after P1 | 1+ more | 6,669 | 0.601 | 0.636 | 0.2282 | −16 (31) | −12 (11) | −3 (34) | +28 (36) | −7 (25) |
| after P1 | 2+ total | 5,981 | 0.369 | 0.387 | 0.1908 | +10 (26) | −1 (8) | +25 (31) | +53 (34) | +13 (22) |
| after P1 | 3+ total | 6,505 | 0.200 | 0.204 | 0.1262 | +31 (21) | +11 (8) | +28 (23) | **+52 (24)** | +32 (17) |
| after P2 | 1+ more | 6,669 | 0.369 | 0.406 | 0.2236 | −26 (23) | −16 (10) | −15 (25) | −15 (25) | −16 (18) |
| after P2 | 2+ total | 4,830 | 0.218 | 0.235 | 0.1456 | −9 (15) | −4 (5) | −2 (19) | 0 (19) | −3 (12) |
| after P2 | 3+ total | 5,991 | 0.132 | 0.132 | 0.0909 | +1 (12) | +2 (5) | +1 (13) | +6 (14) | +4 (9) |

Fitted coefficients (last fold, Dec 13–26 test, k = 1; per unit of `count·f`):

| Model | λ·f | att·f | SOG·f | blk·f | miss·f |
|---|---|---|---|---|---|
| M1 | 0.995 | 0.055 | | | |
| M3 | 0.997 | 0.097 | −0.084 | | |
| M4 | 0.997 | | 0.012 | 0.093 | 0.100 |

The sign pattern repeats in all six fold × state fits: SOG given attempts is −0.05 to −0.12, and blocked/missed are above SOG. In-game, a shot that reached the net is used-up luck; a shot that did not is a sign of volume that will keep coming. The size is tiny, though: one extra P1 attempt adds about 0.04–0.06 expected SOG over the last two periods, against a remaining mean of about 1.0.

**Reading.** Live conversion is not a gate or a booster. Do not wire `cr`, on-target share or blocked share computed from the current game into any live probability.

### 3.2 L1b: calibration of the clock-decay rule

M0 bands (pooled test, P(1+ more SOG)):

| State | Rated band | n | Rated | Hit |
|---|---|---|---|---|
| after P1 | 0.30–0.45 | 447 | 40.3 | 41.4 |
| after P1 | 0.45–0.60 | 2,241 | 53.4 | 50.1 |
| after P1 | 0.60–0.75 | 2,561 | 67.4 | 62.7 |
| after P1 | 0.75–0.85 | 1,165 | 79.2 | 76.3 |
| after P1 | 0.85+ | 245 | 88.0 | **81.6** |
| after P2 | below 0.30 | 1,252 | 25.2 | 23.8 |
| after P2 | 0.30–0.45 | 3,088 | 37.1 | 33.3 |
| after P2 | 0.45–0.60 | 1,963 | 51.4 | 46.8 |
| after P2 | 0.60–0.75 | 358 | 64.7 | 57.8 |

The mean is right (OLS), but the Poisson tail is wrong: SOG is over-dispersed, so P(0) is larger than Poisson. Fix it with a negative-binomial tail with dispersion fitted walk-forward, or apply the empirical haircut table above. Do the same check on any pre-game SOG pmf used for Dabble; the CLA-239 calibration table already showed a smaller version of this at the top.

### 3.3 L1c: the silent-shooter flag

Rows with 0 SOG so far. Hit = finished with 1+ SOG; rated = M0 Poisson; M1 adds attempts.

| State | Attempts so far | λ band | n | Hit | M0 | M1 |
|---|---|---|---|---|---|---|
| after P1 | 0 | below 1.2 | 1,043 | 44.2 | 48.6 | 46.2 |
| after P1 | 0 | 1.2–2.0 | 1,251 | 59.5 | 65.2 | 62.9 |
| after P1 | 0 | 2.0–2.8 | 317 | 76.0 | 79.2 | 77.3 |
| after P1 | 1–2 | below 1.2 | 430 | 47.2 | 48.9 | 50.2 |
| after P1 | 1–2 | 1.2–2.0 | 752 | 61.3 | 65.3 | 65.7 |
| after P1 | 1–2 | 2.0–2.8 | 239 | 77.4 | 79.9 | 79.7 |
| after P2 | 0 | below 1.2 | 524 | **18.7** | 27.1 | 24.7 |
| after P2 | 0 | 1.2–2.0 | 494 | **34.2** | 40.5 | 37.8 |
| after P2 | 0 | 2.0–2.8 | 77 | **44.2** | 55.4 | 52.5 |
| after P2 | 1–2 | below 1.2 | 486 | 26.3 | 27.7 | 27.3 |
| after P2 | 1–2 | 1.2–2.0 | 655 | 36.8 | 40.9 | 39.9 |
| after P2 | 1–2 | 2.0–2.8 | 139 | 51.1 | 55.7 | 54.1 |
| after P2 | 3+ | 1.2–2.0 | 109 | 36.7 | 42.0 | 43.6 |

Fold stability, after P2 with 0 SOG (residual = hit − M0, pp):

| Test window | Silent (0 attempts) n | Residual | Attempted n | Residual |
|---|---|---|---|---|
| Nov 16–30 | 545 | −8.8 | 727 | −4.4 |
| Dec 1–12 | 422 | −6.9 | 600 | −1.3 |
| Dec 13–26 | 132 | −5.4 | 179 | −4.4 |

Mechanism (box TOI is look-ahead and is used here only to explain, never as a feature; 0 SOG after P2):

| Group | n | TOI / prior avg | TOI below 60% of prior | P3+OT SOG | P3 zero attempts | Prior SOG/g |
|---|---|---|---|---|---|---|
| silent (0 att) | 1,271 | 0.968 | 2.8% | 0.358 | 54.1% | 1.19 |
| 1–2 att | 1,503 | 0.997 | 1.8% | 0.484 | 44.4% | 1.37 |
| 3+ att | 242 | 1.030 | 0.0% | 0.562 | 33.5% | 1.74 |

The silent shooter is a deployment and usage signal (fewer shifts, a lower line that night), not conversion and mostly not injury. Blocked and missed shots do not hurt a live SOG floor; zero attempts does.

### 3.4 L2: rest-of-game goals and points (the Kalshi NHL venues)

Rows with 0 goals (goal target) or 0 points (points target) so far. M0 = pre-game rate·f + dd·f. ΔBrier ×10⁻⁵ (SE):

| Target | State | n | NO hit | NO rated | Brier | + own att | + own SOG | + team att | + team SOG | + game goals so far |
|---|---|---|---|---|---|---|---|---|---|---|
| goal | after P1 | 6,309 | 88.8 | 89.1 | 0.0965 | **−16 (6)** | −12 (7) | −2 (2) | +9 (8) | +11 (12) |
| goal | after P2 | 5,948 | 94.2 | 94.2 | 0.0541 | +4 (4) | +13 (7) | −5 (5) | +4 (6) | +5 (3) |
| points | after P1 | 5,754 | 73.5 | 74.5 | 0.1843 | −17 (29) | −8 (23) | −3 (11) | +30 (29) | +56 (60) |
| points | after P2 | 4,901 | 86.3 | 86.2 | 0.1151 | +18 (16) | +6 (13) | −11 (20) | +1 (21) | +14 (20) |

High-confidence NO bands (M0 rated NO ≥ 90%):

| Target | State | n | Rated NO | Hit NO |
|---|---|---|---|---|
| goal | after P1 | 2,371 | 95.1 | 94.3 |
| goal | after P2 | 5,485 | 94.7 | 94.7 |
| points | after P1 | 286 | 92.0 | **85.3** |
| points | after P2 | 1,287 | 92.8 | 92.2 |

The points miss after P1 by fold: 85.4 (n 199), 89.6 (67), 70.0 (20), against 91–92 rated. 282 of the 286 rows are defencemen.

### 3.5 L2b: the points-NO clock, `exp(−r·f)`, by pre-game rate band

Rows with 0 points so far. "Silent" = 0 attempts so far.

| State | Pos | Rate band | n | NO hit | Clock | Silent hit | Active hit |
|---|---|---|---|---|---|---|---|
| after P1 | D | below 0.25 | 749 | 85.0 | **88.4** | 85.9 | 84.3 |
| after P1 | D | 0.25–0.40 | 781 | 83.9 | 81.3 | 85.2 | 82.8 |
| after P1 | D | 0.40–0.60 | 465 | 72.7 | 72.3 | 77.8 | 69.8 |
| after P1 | F | below 0.25 | 301 | 82.1 | **86.9** | 83.6 | 79.8 |
| after P1 | F | 0.25–0.40 | 1,245 | 79.0 | 80.2 | 79.0 | 78.9 |
| after P1 | F | 0.40–0.60 | 1,431 | 74.5 | 72.6 | 76.4 | 73.1 |
| after P1 | F | 0.60–0.85 | 892 | 62.1 | 62.6 | 65.5 | 60.3 |
| after P1 | F | 0.85+ | 476 | 49.4 | 50.3 | 48.6 | 49.7 |
| after P2 | D | below 0.25 | 694 | 91.8 | **94.1** | 94.5 | 90.9 |
| after P2 | D | 0.25–0.40 | 704 | 93.0 | 90.2 | 94.8 | 92.6 |
| after P2 | F | below 0.25 | 271 | 91.1 | **93.2** | 93.0 | 90.1 |
| after P2 | F | 0.25–0.40 | 1,109 | 88.6 | 89.6 | 88.6 | 88.7 |
| after P2 | F | 0.40–0.60 | 1,245 | 85.6 | 85.2 | 87.8 | 85.1 |
| after P2 | F | 0.60–0.85 | 701 | 79.0 | 79.2 | 81.7 | 78.7 |
| after P2 | F | 0.85+ | 327 | 71.9 | 71.1 | 67.9 | 72.2 |

The cells left out (D 0.60+) run *above* the clock: after P1, +1.6 (n 262) and +3.8 (n 84); after P2, +2.2 (n 206) and +5.8 (n 60). D 0.40–0.60 after P2 is 85.4 vs 85.0 (n 396). Defencemen at 0.25–0.40 also beat the clock (+2.6, +2.8), so the error is confined to the lowest band.

**Rule (shadow):** for live points NO, use `r_eff = max(r, 0.30)` in the clock. A player's low pre-game rate does not protect a NO leg from the team-burst mode CLA-428 found.

Shooter silence moves points NO by +1 to +2 pp in most cells, with mixed signs in the high bands. It is not a points gate.

### 3.6 L3/L4: game totals and in-game Kalshi total quotes

L3, in-sample OLS over 317 games, remaining goals after the period:

| Fit | Coefficients | RMSE |
|---|---|---|
| after P1: 1, DK total, P1 goals | 3.879, 0.032, 0.178 | 1.889 |
| + P1 game SOG | …, −0.009 | 1.888 |
| + P1 game attempts | …, −0.002 | 1.889 |
| + P1 SOG + P1 blocked | …, −0.010, +0.054 | 1.882 |
| after P2: 1, DK total, P1+P2 goals | 1.763, 0.090, −0.010 | 1.336 |
| + P1+P2 attempts | …, +0.015 | 1.330 |

Context: mean final 6.32 against a DK total of 6.22. Finals of 7+ in 145 of 317 games, 8+ in 90, 10+ in 29 (9.1%). The 10+ rate is high for the NHL and is one season, so check it against CLA-560/576 before quoting it as a NO Over 9.5 base.

L4, intermission quotes from `CLA-075_scripts/kq_join.jsonl` (Dec 9–13; first quote per game × rung with time remaining 2,280–2,400 s or 1,080–1,200 s; mid 0.04–0.96):

| State | Rungs | Games | Mean mid | Hit | Brier (mid) | Side ≥ 85c: n / games / rated / hit | High-P1-SOG residual | Low-P1-SOG residual |
|---|---|---|---|---|---|---|---|---|
| P1 intermission | 93 | 14 | 0.466 | 0.366 | 0.140 | 35 / 14 / 0.913 / 0.943 | −0.162 (5 games) | −0.067 (9) |
| P2 intermission | 56 | 11 | 0.442 | 0.393 | 0.085 | 24 / 11 / 0.922 / 1.000 | −0.050 (7) | −0.048 (4) |

The in-game ask already holds the state, and shot volume shows no residual. The sample is far too small (14 games) for anything but "no evidence of under-reaction". It agrees with CLA-075.

---

## 4. Sharp-book steam and injury news: what can and cannot be integrated

| Input | Readable? | Finding / rule |
|---|---|---|
| Odds API 5M feed, NHL player SOG props | No: the archive holds props only at the close (CLA-114); `odds_hist.db` is a SQLite file and this brief bars all SQLite | Untestable. No prop steam rule. |
| Odds API / DK NHL game lines open → close | 94 NHL games with opens (CLA-113) | Untestable for pass-through; elsewhere moves pass through about one for one. Rule: re-quote, never shift. |
| Kalshi pre-game mid moves | Yes (tracker) | Other sports: a leg hits at the new mid (CLA-602/605). Rule: re-price at the current mid. |
| ESPN injury/status stamps | NBA only in CLA-114 | Kalshi teammate mids are fully moved 10–20 min after the stamp; our capture lags a median 21 min. NHL lineup news (DailyFaceoff, near-tip goalie files) has the same structure. |
| NHL goalie confirmations | `research/nhl/near_tip/*.json`, DFO pages | Backup-goalie effect fading (CLA-110); BP-85 already requires T-90 and both goalies CONFIRMED. Keep. |
| In-game state tape | `research/live_game/capture/*.jsonl` (45 s) | Use for staleness checks (§5). |
| In-game Kalshi quotes | Dec 9–13 totals and spreads only | Calibrated at 85c+ (§3.6, CLA-075). |

How the shot topic combines with news:
1. **Scratch or line-change news before puck drop** moves deployment, which is the only thing that moves SOG volume. The in-game proof is the silent-shooter result in §3.3.
   - A teammate scratch or a demotion to the fourth line should trigger a re-quote of every SOG and points leg on that team.
   - Do not apply a mechanical shift. CLA-114 found shifts lose to re-quoting, and no NHL test exists.
2. **Goalie news** does not touch SOG (shots are taken before the goalie matters). It touches goals and points through save rate, and that effect is fading (CLA-110). The BP-85 gate applies.
3. **Sharp-book total steam (game lines)** goes into tail-total boosters through the effective-line conversion of CLA-113 (NHL totals move in price more than in number). Shot volume adds nothing on top (§3.6).

---

## 5. Timing and staleness checks (live layer spec)

Every live evaluation, and every pre-bet audit of an NHL leg, logs these and refuses to rate when one fails.

| Check | Field | Threshold | Action on fail |
|---|---|---|---|
| State-tape freshness | `now − last tape row ts` | ≤ 90 s (two 45 s cadences) | `STALE_STATE`: no live rating |
| Play freshness | `last_play_age_s` | ≤ 120 s during play; intermission allowed | `STALE_PLAY` |
| Scoreboard and play-by-play agree | `score_mismatch_sb_vs_pbp` | false | `SCORE_MISMATCH`: no rating (CLA-124 stale-score trap) |
| Period boundary | period-end play present with `wallclock` | required for k = 1/2 state rows | rate only at intermission or with per-shot wallclocks |
| Shot-state completeness | play-by-play SOG = box `S` for the player so far | equal, or difference ≤ 1 | `PBP_GAP` |
| Kalshi quote freshness | `now − quote ts` | ≤ 60 s live, ≤ 15 min pregame | re-fetch |
| Quote width | ask − bid | ≤ 5c (CLA-125) | `WIDE_QUOTE`: skip leg |
| Book line freshness | Odds API `book_last_update` | ≤ 10 min pregame | `STALE_BOOK`: no steam input |
| Lineup / goalie | near-tip goalie status | CONFIRMED both, T-90 (BP-85) | hold the NHL ticket |
| News lag | `now − latest ESPN/DFO item stamp` for the team | ≥ 20 min, or a quote refreshed after it | wait and re-quote (CLA-114 move window) |

Timing rule: NHL Kalshi tickets stay **pregame** (standing order and BP-85). The live layer is a shadow and post-mortem instrument until a live NHL rule passes the `LIVE_LEG_STATUS.md` bar (30+ games, 150+ first-observation legs, beating the ask out of sample).

---

## 6. Gate and boost rules by leg class

| Leg class | Effect of this topic | Rule |
|---|---|---|
| Protected `*PROT` YES star floors | None: Protected series are NBA/NFL (CLA-334) | No change |
| NHL points / goal NO (Kalshi) | In-game shot state null; clock overstates low-rate players | Shadow `NHL_LIVE_CLOCK_HAIRCUT`: `r_eff = max(r, 0.30)`. Never rate a live NO above the in-game ask; the ask is calibrated |
| Right-tail breakouts (YES 2+/3+ SOG, points YES) | P1 attempts carry about 0.05 SOG each; the Poisson tail is overconfident | No booster from shot state. Use an NB tail |
| Tail-total / spread boosters (NHL NO Over 9.5 etc.) | P1 shots add nothing (§3.6) | Keep score + clock + in-game ask; no shot-volume tilt. Pregame filters (goalies, xG, referees) are unchanged |
| Dabble 16-leg slips (SOG 1.5/2.5/3.5) | Pregame only; live is irrelevant once locked | Keep the CLA-520 blocked-share tilt as a shadow re-ranker (forwards only, half strength). Dabble stays exactly 16 legs; drop the SOG leg rather than add a weaker one |
| Combo multiplier efficiency | Legs priced near fair; no shot rule rescues tickets (0/118, CLA-428) | Spend leg count on higher-hit legs; reuse caps (CLA-428: 3.3 copies per missed goal NO) |
| Exposure caps | Same-player stacked SOG legs −3.8 pp (CLA-282) | If the safer rung is capped, switch player; never drop to a tighter rung on the same player |
| Pre-bet audit | — | Log the §5 checks plus the pre-game blocked share, attempts/g and `sil_rate` (share of prior games with 0 P1 attempts) per NHL leg |
| Post-mortem | Misses split into zero-attempt (deployment), blocked/missed (volume present), on-net-no-goal (finishing), team burst | Classify every NHL miss with the per-period extract (`pp.jsonl` schema) |

---

## 7. Feature definitions (exact)

Per skater-game `i`, period `p ∈ {1, 2, 3, 4=OT}`, from ESPN plays:
- `s[p]` = count of plays with `type.text ∈ {Shot, Goal}` whose shooter/scorer is the player; `g[p]` = Goal plays; `b[p]` = `Blocked` with the player as shooter; `m[p]` = `Missed`; `ap[p]` = Goal plays listing the player as assister.
- State after period `k`: `x_k = Σ_{p≤k} s[p]`, `a_k = Σ_{p≤k}(s+b+m)[p]`, `bl_k`, `ms_k`, `pts_k = Σ(g+ap)`.
- `f_k = (3 − k)/3` (OT is folded into the remainder).
- `silent_k = (a_k == 0)`.
- As-of (strictly earlier dates): `pn`, `ps`, `pat`, `pb`, `pm`, `pg`, `ppa`, `ptoi`. `λ` and `r` are shrunk as in §1.
- Live SOG mean (M0): `μ_rem = β0 + β1·λ·f + β2·dd·f`, fitted walk-forward. Last-fold values: after P1 −0.004 / 1.029 / −0.010; after P2 −0.039 / 1.088 / −0.009.
- Live NB tail: `P(rem ≥ j) = 1 − NBcdf(j−1; μ_rem, θ)`, with `θ` fitted walk-forward by position (not yet fitted; Poisson is the logged baseline).
- `NHL_LIVE_SOG_SILENT`: if `silent_2` and `x_2 == 0`, multiply `P(1+ more)` by 0.80 (from −7.7 pp on a 0.33 base, rounded conservatively); after P1, by 0.92.
- `NHL_LIVE_CLOCK_HAIRCUT`: `P_NO = exp(−max(r, 0.30)·f_k)` for live points NO with `pts_k = 0`.

---

## 8. Prototype and shadow-output schema

`CLA-613_scripts/cla613_nhl_live_shot_gate.py` (unexecuted, stdlib only) implements:
- `period_state(plays, pid, k)`, the same counting rules as the jq extract.
- `staleness_checks(...)`, the §5 table.
- `live_sog_prob(...)`, M0 mean plus NB or Poisson tail plus the silent multiplier.
- `live_points_no(...)`, the clock with the low-rate floor.
- `gate(...)`, which returns `PASS / HOLD / VETO` with reasons and never a probability above the in-game ask (`min(model, mid)` per CLA-184).
- `shadow_row(...)`.

Pseudocode:

```
for each NHL leg L on a watched game at state k (intermission or fresh tape):
    S = staleness_checks(tape, quote, book, lineup)
    if S.fail: emit shadow(L, verdict="NO_RATE", reasons=S.reasons); continue
    st = period_state(pbp, L.player, k)
    if L.kind == "SOG_FLOOR":            # Dabble-style or future venue
        p = live_sog_prob(lam, st, k, dispersion)
        if st.silent and st.x == 0: p *= SILENT_MULT[k]; flag SILENT
    elif L.kind in {"POINTS_NO", "GOAL_NO"}:
        p = live_points_no(r, k) if POINTS else exp(-gl * f_k)
    p_used = min(p, L.mid)               # never above the calibrated ask
    verdict = VETO if p_used < L.floor else PASS
    emit shadow(L, st, p, p_used, verdict)
```

Shadow row (proposed write path for a future runner, not created here: `research/live_game/shadow/nhl613_YYYY-MM-DD.jsonl`):

| Field | Type | Meaning |
|---|---|---|
| `ts_utc` | string | evaluation time |
| `event_id` / `nhl_game_id` | string | ESPN id / NHL API id (join key) |
| `ticker` | string | Kalshi market or Dabble leg id |
| `player_id`, `player`, `pos` | string | |
| `leg_kind` | enum | SOG_FLOOR, POINTS_NO, GOAL_NO, TOTAL_NO, SPREAD |
| `state_k`, `sec_remaining` | int | |
| `x_k`, `a_k`, `bl_k`, `ms_k`, `pts_k`, `silent_k` | int/bool | |
| `lam`, `r`, `blk_share_pre`, `sil_rate_pre` | float | as-of |
| `p_model`, `p_used`, `mid`, `ask`, `width` | float | |
| `checks` | object | each §5 check: pass/fail + value |
| `flags` | array | SILENT, CLOCK_FLOOR, STALE_*, WIDE_QUOTE |
| `verdict` | enum | PASS, HOLD, VETO, NO_RATE |
| `version` | string | `nhl613-v1` |
| `outcome` | int/null | filled by the grader after settlement only |

---

## 9. Promotion criteria and multiple-testing ledger

Looks counted in this brief: L1 30 (2 states × 3 events × 5 models), L1b 9 bands, L1c 13 cells + 6 fold cells, L2 20, L2 bands 4, L2b 20, L3 6, L4 8. **Total about 116** (round 112–116; the L1c cells are descriptive). **0 promotions.**

| Shadow | Forward test registered | Pass bar |
|---|---|---|
| `NHL_LIVE_SOG_SILENT` (F613-1) | Dec 28 onward; first-observation rows at each intermission | Silent residual − attempted residual ≤ −3 pp with game-clustered t ≥ 3.0 over 150+ silent rows and 30+ games; same sign in two windows |
| `NHL_LIVE_CLOCK_HAIRCUT` (F613-2) | Dec 28 onward; live points NO with rate below 0.30 | Haircut Brier better than unfloored clock, t ≥ 3.0, on 150+ legs and 30+ games; **and** better than the in-game Kalshi ask where one exists. If it does not beat the ask, it stays a cap only |
| `NHL_LIVE_SHOT_STATE_NULL` (F613-3, control) | log only | Expected null; a significant gain would indicate a leak in the runner |
| NB tail (F613-4) | walk-forward dispersion fit | Top-band calibration within 2 pp on 1,000+ rows |

All four stay research-only. Nothing goes into live parlays, Dabble slips or live model code until Blaine has seen it and said yes. The Dec 27+ holdout is untouched here; F613 runs only on data opened after approval.

---

## 10. Cross-sport mapping (core 6)

| Sport | Analogue | Status |
|---|---|---|
| NHL | this brief | done |
| NCAAB | blocked FGA share; defensive block rate → fewer 15+ unders lead (CLA-520, z 1.9) | pregame only; live halves untested here |
| NBA | blocked/missed FGA vs made; threes H1 openness null for H2 (CLA-605) | same shape as §3.1: volume carries, accuracy does not |
| NFL / NCAAF | targets → catches (CLA-601), YBC (CLA-600) | sibling briefs |
| MLB | batted-ball contact → hits | no in-game tape on disk |

---

## 11. Red team (Maya) and next steps (Devon, Sora)

**Maya:**
1. *Baseline is weaker than production.* An EB rate rather than the production SOG pmf may leave room for in-game features that production would already absorb, or the reverse. The null result is robust to that direction (a better baseline only shrinks gains). The calibration haircut must be re-checked against production's pmf once an ESPN → NHL id map exists (name + date join).
2. *Poisson overstatement could be an OLS-mean artifact.* No: band means match within 1 pp at the low end and diverge only in the tail, which is the dispersion signature.
3. *The silent flag partly selects low-usage players.* The residual already controls λ; the fold signs are stable. z 2.4 is not clustered and not promotion grade.
4. *The points-NO high-band failure is a model-form issue* (linear mean, D dummy); the clock table (§3.5) separates that from the market. There are no readable in-game Kalshi points quotes, so whether the ask has the same bias is untested.
5. *Shootout goals are excluded from finals in §3.6* (end-of-OT score). This affects few games and only the 10+ tail marginally.
6. *ESPN `SOG` box label trap:* only `S` matches. Any future feed must re-verify.

**Devon:** build the ESPN↔NHL id map, re-run L1b against production pmfs, fit NB dispersion walk-forward, and log F613-1..4 from the live tape.

**Sora (contrarian, for `CONTRARIAN_BACKLOG.md` if accepted):**
- (a) Treat a blocked shot as a *deferred* SOG: in a hazard model, blocks raise the next-shift shot hazard. The M4 blocked coefficient (0.09–0.30) exceeds SOG's.
- (b) Use the opponent's P1 *blocked-for* count as a fatigue proxy for the P3 tail-total (shot-blocking defencemen tire).
- (c) Combine the silent-shooter rate with coach-specific line-shortening in trailing games as a pregame Dabble Less re-ranker.

---

## 12. Reproduction

All from the repo root; full programs in `CLA-613_scripts/README.md`.
1. `pp.jsonl`: per-period skater extract from `data/raw/grading/espn_nhl_*.json` (11,412 rows, 317 games).
2. `asof.jsonl`, then `asof2.jsonl`: as-of cumulatives, assists, team per-period attempts/SOG, team and opponent score.
3. `live_pred.jsonl` (L1, 13,338 test rows) and `res_L1_brier.jsonl`.
4. `live_gp_pred.jsonl` (L2) and `res_L2_goal_points.jsonl`.
5. `gm.jsonl`: game table for L3/L4; L4 joins `CLA-075_scripts/kq_join.jsonl`.
6. `goals.jsonl`: goal plays with assisters and wallclocks; period start/end wallclocks.
