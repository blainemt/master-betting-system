# CLA-534: Cross-sport transfer of possession length and transition frequency (catalog NCAAB-05)

**Author:** Claude Architect, worker 5 · **Date:** December 28, 2026 (01:16 to about 01:55 PT) · **Status:** research only. No bets, no RFQs, no production edits, no SQLite.
**Personas:** Devon built the analogs and tests. Maya red-teamed them (§7). Sora's open-exploration notes are in §10.
**Scripts and outputs:** `research/claude_architect/reports/CLA-534_scripts/`. The `README.md` there holds every program exactly as run.

---

## 1. Verdict

**Zero promotions.** About 125 tests were run in this brief, and they are added to the multiple-testing ledger (§8).

The basketball idea is that possession length and transition share predict the volume of chances. It **transfers as a mechanism in every sport, but not as a pre-bet edge against the market in any of them**:

| Sport | Analog used here | Trait persists? | Mechanism (realised) | Pre-bet vs close / model | Leg verdict |
|---|---|---|---|---|---|
| NBA | Possession length; transition share (from CLA-163/253/347/348) | Yes (split-half 0.88 / 0.60) | Yes | Null on 114 walk-forward Brier tests (CLA-163); 0 of 14 class offsets beat the mid (CLA-348) | Rejected (earlier briefs) |
| NCAAB | Same (CLA-069/164/253/348) | Yes | Yes (overtime is the possession tail) | Null at one leg per game | Rejected (earlier briefs) |
| NFL | Plays per game (nflverse, 2020–2026) and seconds per play (ESPN) | Moderate (slope 0.47, t 7.6) | Strong (+0.49 pts per play, t 20.7) | **Mean null** (+0.05 pts per play, t 0.66). **Dispersion lead:** over-14 tail +0.48 pp per play (t 2.24) | Shadow lead F534-NFL-1 (same family as CLA-533 F533-1); player rungs wrong sign |
| NCAAF | Seconds per play (ESPN 2026) | Yes (r 0.41) | — | Already in the total (r −0.52); residual null (t −0.64, 95 games) | Rejected |
| NHL | Rush attempts (≤ 8 s after a neutral-zone or far-side event); turnover shots | **No** (r 0.07 / 0.10) | Rush attempt worth +0.15 goals (t 3.4) | Null (t 1.03, 230 games) | Rejected; mechanism bound too small |
| MLB | Lineup pitches per PA ("at-bat length") | Yes (slope 0.68, t 12.7) | −3.7 batters faced per extra pitch per PA (t −40) | **Beats the production BF expectation** (t −4.05; walk-forward has the same sign in both seasons, z about −1.7 and −2.3) | Shadow lead F534-MLB-1 for outs/BF; null on K floors |

**What this means for each parlay leg class** (detail in §6):
- **Protected `*PROT` YES star floors:** no change. The CLA-081 rung residual on team pace has the *wrong* sign, at −0.24 pp per play on receptions floors at 80%+ (t −1.97). The NBA and NHL analogs are null.
- **Right-tail breakouts:** no change.
- **Independent extreme tail-total boosters:** one shadow lead. In fast-paced NFL games, the over tail at close + 14 fires more often (17.9% against 11.8% in the slow third). NO Over close + 14 boosters should prefer slow-pace games. It is logged at $0, not promoted.
- **Dabble 16-leg accuracy:** no change. No analog moves single-leg accuracy by more than about 0.5 pp.
- **Combo multiplier efficiency:** no change. CLA-348 already showed pace adds no same-game dependence.
- **Pre-bet and post-mortem audit:** add two shadow fields (NFL pace third, MLB lineup patience) to the audit row, so forward days accumulate (§9).

---

### Reconciliation with sibling briefs that finished during this run

- **CLA-533 (tempo suppression, worker 8)** used the same nflverse join, with the same 1,507 games. It logged shadow lead **F533-1**: NFL as-of pace correlates with the absolute total miss (r +0.074), and a pace-scaled σ beats a constant σ on ±14 alt totals at z −1.46.
- **F534-NFL-1 is therefore the same hypothesis on the same data, not an independent confirmation.** In the ledger it counts as one family with F533-1.
- What this brief adds to it is the **direction**. The extra width is almost all in the over tail (+0.48 pp per play, t 2.24); the under tail is null (t 0.31). A symmetric σ scaling, as in F533-1, would therefore over-penalise NO Under-type legs and under-penalise NO Over legs. The merged lead should be tested as a one-sided over-tail shift.
- CLA-533 listed the MLB opponent P/PA analog as "spec only". It is executed here (§4.5), so **F534-MLB-1 is new**.
- CLA-535 (possession type; index entry only when this was written) also finds NHL rush share from the ESPN feed to be noise, and NFL no-huddle tempo stable but priced. That agrees with §4.3 and §4.4.

## 2. Prior work, and what this brief adds

The basketball row has been tested five times. CLA-163 and CLA-253 covered NBA, CLA-069, CLA-164 and CLA-254 covered NCAAB, and CLA-347 and CLA-348 turned it into leg rules. The facts below are taken from those briefs and were not re-derived:

- NBA transition share (a defensive rebound or steal, then the first action within 8 s) is 15.9% of possessions. Mean possession length is 14.46 s. Split-half reliability is 0.88 for length and 0.60 for transition share.
- Expected possession length correlates −0.76 with the NBA closing total and +0.07 with its residual, so it is **priced**.
- CLA-163 ran 114 walk-forward Brier tests on real NBA legs: none was better by 2 SE and 18 were worse. CLA-348 found 0 of 14 pace or transition class offsets beating the mid, and pace explains 18% (NBA) and 14% (NCAAB) of total misses after the fact.
- Same-game NBA player legs are independent once measured against the mid (|ρ| < 0.02).
- Overtime is the possession tail: 30% of NCAAB totals that finish 25+ over the close went to overtime.

**New here:** executed tests of the analog in NFL (6 seasons), NCAAF, NHL and MLB (3 seasons). Each sport is taken through three steps: persistence, then realised mechanism, then pre-game residual against the close or the production model. There is also a walk-forward step and a player-rung join where a baseline exists.

---

## 3. Data used (all on disk, all before December 27, 2026)

| Sport | Source | Sample | Notes |
|---|---|---|---|
| NFL (long) | `data/raw/nfl_games.csv` (close spread and total, scores) + `data/raw/nfl_v2/v3/pbp_teams.csv` (`plays` per offense) | 1,921 games 2020 – Dec 25 2026; **1,507 regular-season games with 3+ prior games for both teams** | `plays` includes non-offensive snaps (about 82 per team against ESPN's 63 offensive plays). It works as a pace index, not a box count |
| NFL / NCAAF (ESPN) | `data/raw/grading/espn_nfl_*.json`, `data/raw/cfb/summary/4*[0-9].json` → `drives.previous[]` (`offensivePlays`, `timeElapsed`, `result`) | 81 NFL and 314 NCAAF games (Oct 22 – Dec 26) | NFL ESPN files skip Dec 13–15 and 19–21, so only 54 NFL rows have 3+ priors |
| NFL rungs | `CLA-081_scripts/preds.jsonl` (walk-forward M2 rung probabilities, 2022–2026) | 156,328 rung rows, 1,075 games | Production-like baseline for rush yards, receiving yards and receptions |
| NHL | `data/raw/grading/espn_nhl_*.json` → `plays[]` with rink coordinates, elapsed clock and strength | 320 games (Oct 28 – Dec 26 after the seal); 230 games with 5+ priors on both sides | `research/nhl/cos050_cos051_2026-12-22/phys/` (the NHL API play-by-play used by CLA-514) is gone from disk |
| MLB | `CLA-525_scripts/mlb_sp_games.jsonl` (starter lines tagged with the batting team) + `mlb_wd.jsonl` (production `bf_exp`, `k_s`, opponent K drawing) | 11,109 starts 2023–2025 with 300+ prior lineup PA | No 2026 batting-team tags exist on disk, so the 2026 Kalshi K legs (`CLA-351 starters351`) could not be joined |
| NBA / NCAAB | Earlier extracts (`CLA-163_scripts`, `CLA-253_scripts`, `CLA-069_scripts`) | 344 NBA and about 5,500 NCAAB team-games | Not re-run |

---

## 4. Results by sport

### 4.1 NBA and NCAAB (reference; from earlier briefs)

See §2. Both rows are closed. The open shadow items are CLA-347 L1 (YES floors in pace-mismatch games, 86.6% against an 89.5c mid, z about −2.3, one of 14 contrasts) and CLA-163's NBA points lean against high-transition-allowing opponents. On the CLA-253 forward day it scored z 0.6, which does not confirm it. This brief adds nothing to them.

### 4.2 NFL: plays per game (nflverse, 1,507 games)

Feature definitions:
- `x_ho` = home offense's season-to-date plays per game, shrunk by 3 pseudo-games to the running league mean `m` and centred.
- `x_hd` = plays the home defence has allowed, built the same way.
- The game-level feature is `x = x_ho + x_ad + x_ao + x_hd`, with SD 4.56 plays. Standard errors are clustered by season-week.

| Step | Estimate | t | Reading |
|---|---:|---:|---|
| Persistence: realised game plays (centred) on `x` | 0.466 plays per play (r 0.18) | 7.56 | Real but shrinks by half |
| Market awareness: r(`x`, closing total) | 0.186 | — | Partly priced |
| Mechanism: total − close on realised plays | +0.487 pts per play | 20.71 | Plays drive points after the fact |
| Bound if unpriced: 0.466 × 0.487 | 0.23 pts per unit of x (about 1.0 pt per SD) | — | — |
| **Pre-game: total − close on `x`** | **+0.049 pts per unit** (0.22 per SD) | **0.66** | **Mostly priced** |
| By season, the same slope | 2020 0.25, 2021 −0.76, 2022 −0.65, 2023 0.54, 2024 −0.72, 2025 **3.75**, 2026 0.45 (t) | — | One season of seven |
| Home team points − implied team total on team-side `xh` | −0.029 | −0.46 | Null |

**Tail table by pace third** (one row per game):

| Third | n | Mean residual | Over +10 | Under −10 | Over +14 | Under −14 |
|---|---:|---:|---:|---:|---:|---:|
| Slow | 502 | +0.49 | 19.5% | 18.1% | **11.8%** | 10.0% |
| Middle | 502 | +1.04 | 24.5% | 20.9% | 16.7% | 12.5% |
| Fast | 503 | +0.99 | 25.0% | 21.5% | **17.9%** | 12.5% |

The two tails behave differently. Pace barely moves the mean, but **fast games spread wider**, and the effect shows mostly in the over tail.

**Dispersion with a closing-total control** (two-regressor OLS, week-clustered):

| Outcome | Pace coefficient | t |
|---|---:|---:|
| \|total − close\| | +0.095 pts per play | 1.89 |
| (total − close)² | +1.74 | 1.06 |
| Over close + 14 (0/1) | **+0.48 pp per play** (+2.2 pp per SD) | **2.24** |
| Under close − 14 (0/1) | +0.05 pp per play | 0.31 |
| \|residual\|, 2020–22 / 2023–26 | +0.098 / +0.096 | 1.46 / 1.30 |

**Walk-forward** (train on earlier seasons, test 2022 to 2026):
- A mean shift on `x` gives no gain: MSE 172.9 → 172.8, 174.0 → 174.4, 162.7 → 162.6, 164.9 → 165.6, 163.6 → 163.4. The normal-tail Brier at ±10 is unchanged to the fourth decimal.
- A linear-probability over-14 model on `x` against the training base rate gives a slope of +0.39 to +0.66 pp per play in every fold. Brier is better in 3 of 5 folds, but the n-weighted ΔBrier is only −0.00008.
- **Verdict:** a stable-sign dispersion lead, F534-NFL-1, that does not yet beat the base rate out of sample in any useful amount.

**Player rungs (CLA-081 M2 walk-forward probabilities joined to the team-side pace `xh`/`xa`):**

| Market | Region | n | Hit | Model p | Slope of (y − p) on pace | t |
|---|---|---:|---:|---:|---:|---:|
| Receptions | floor (p ≥ 0.80) | 5,807 | 88.9% | 89.1% | −0.24 pp per play | −1.97 |
| Receptions | tail (p ≤ 0.30) | 35,193 | 9.1% | 9.1% | −0.14 | −2.18 |
| Receiving yards | floor | 5,937 | 88.1% | 87.8% | −0.15 | −1.16 |
| Receiving yards | tail | 33,594 | 11.7% | 11.4% | −0.10 | −1.51 |
| Rushing yards | floor | 2,128 | 88.3% | 87.5% | +0.03 | 0.14 |
| Rushing yards | mid | 10,422 | 51.9% | 51.9% | −0.44 | −2.35 |
| Rushing yards | tail | 20,514 | 10.9% | 11.2% | −0.24 | −1.89 |

All nine slopes are flat or negative. The mechanism would predict positive slopes (more team plays should mean more player volume). My reading is that the model's volume, total and favourite features already carry pace, and that high-play teams regress. A season-to-date pace offset would *hurt* floors slightly, so it must not be added. Rungs within one player-game share an outcome, and only the week clustering covers that.

### 4.3 NFL and NCAAF: seconds per play (ESPN drives, 2026)

Raw rates: NFL 28.4 game-clock seconds per offensive play, 63.5 plays and 11.0 drives per team-game. NCAAF 26.8 s, 67.0 plays and 11.6 drives. Drives that start right after an opponent turnover average 1.20 (NFL) and 1.04 (NCAAF) per team-game.

| | NCAAF (190 team rows; 95 games) | NFL (54 team rows; 27 games) |
|---|---:|---:|
| r(as-of own s/play, realised) | 0.381 | 0.065 |
| r(as-of own + opponent-allowed, realised) | 0.408 | 0.072 |
| r(as-of plays, realised plays) | 0.145 (sum 0.266) | −0.024 |
| r(as-of post-turnover drives, realised) | −0.052 | −0.017 |
| r(game pace sum, closing total) | **−0.519** | −0.044 |
| Total − close on game pace sum | −0.22 pts per s (t −0.64) | −0.35 (t −0.13) |
| \|residual\| on game pace sum | −0.01 (t −0.11) | +0.21 (t 0.18) |

- In NCAAF, seconds per play persists and the total already prices it (r −0.52). The residual is null.
- Turnover-driven "transition" drives are noise in both leagues: about 1 per game, with r near 0.
- The ESPN NFL sample is too small to read, which is why §4.2 uses nflverse.
- NCAAF terciles (31 to 32 games each) swing in both directions with no order: over-14 is 29% / 22% / 19% and under-14 is 10% / 22% / 19%. I do not read them.

### 4.4 NHL: rush attempts and turnover shots (ESPN play-by-play, 230 games)

Definitions:
- A rush attempt is an unblocked attempt whose preceding coordinate event is at most 8 s earlier, in the same period, and in the neutral zone or past the red line.
- A turnover shot is an attempt within 6 s of a giveaway or takeaway.
- The 8 s window was fixed after a 4 s window gave an implausible 1.5% share, and before any outcome test.

Raw:
- Rush attempts are 6.8% of unblocked attempts, 2.77 per team-game. They score 8.13% against 7.50% for other attempts.
- Turnover shots run 2.76 per team-game and score 8.52%.

| Step | Estimate | t |
|---|---:|---:|
| Persistence r: as-of rush (own + opponent-allowed) vs realised | **0.068** (own 0.085, allowed 0.007) | — |
| Persistence r: turnover shots / rush share / all unblocked attempts | 0.097 / 0.051 / **0.381** | — |
| Mechanism: team goals on realised rush attempts | +0.150 per attempt | 3.43 |
| Mechanism: team goals on other attempts | +0.017 per attempt | 2.39 |
| r(game rush feature, closing total) | 0.064 | — |
| Game total − close on rush feature (SD 0.65) | +0.257 goals per unit (+0.17 per SD) | 1.03 |
| Same on the turnover-shot feature / attempt feature | −0.02 / +0.025 | −0.07 / 0.43 |
| \|residual\| on rush feature | −0.128 | −0.85 |

| Rush third | n | Close | Residual | NO Over 8.5 | NO Over 9.5 | ≤ 3 goals |
|---|---:|---:|---:|---:|---:|---:|
| Low | 76 | 6.16 | −0.12 | 85.5% | 92.1% | 17.1% |
| Middle | 77 | 6.27 | +0.02 | 79.2% | 90.9% | 15.6% |
| High | 77 | 6.21 | +0.45 | 77.9% | 87.0% | 7.8% |

Maya's bound settles it. Persistence of 0.07 means a pre-game rush feature moves expected rush attempts by well under 0.1 per team. At +0.15 goals per attempt, that is under 0.02 goals per game, about 10 times smaller than the observed +0.17 per SD. The tercile spread (NO Over 9.5 at 92.1% against 87.0%, z about 1.1 on 76 to 77 games) is noise or a proxy for team quality. As in every other NHL brief, volume persists and type and conversion do not. **Rejected.** This also matches CLA-347's flat NO Over 9.5 table by shot-event third (90.9 / 92.4 / 90.7%).

### 4.5 MLB: lineup pitches per PA (2023–2025, 11,109 starts)

Feature: `lppr` = the batting lineup's as-of pitches per PA against opposing starters (same season, strictly earlier dates, shrunk with 150 pseudo-PA) ÷ the league rate on earlier dates. Quantiles: 5% 0.967, median 1.002, 95% 1.028 (SD about 0.0185). The baseline is the production `bf_exp` (expected batters faced) and `k_s × kdr` (the CLA-525 K mean with opponent K drawing). SEs are clustered by date.

| Step | Estimate | t / z |
|---|---:|---:|
| Persistence: tonight's P/PA ÷ the pitcher's own P/PA, on `lppr` | slope 0.677 (r 0.116) | t 12.67 |
| r(`lppr`, opponent K drawing `kdr`) | 0.348 | — |
| Mechanism: BF − `bf_exp` on realised P/PA | −3.73 BF per pitch | t −40.3 |
| **Pre-game: BF − `bf_exp` on `lppr`** | **−7.63 BF per unit ratio** (−0.14 BF per SD) | **t −4.05** |
| By season | 2023 −4.60 (t −1.29), 2024 −7.71 (t −2.43), 2025 −10.21 (t −3.33) | — |
| Pitches thrown on `lppr` | +25.8 per unit | t 3.93 |
| K − K mean on `lppr` | −2.12 per unit | t −1.88 |
| Top quintile (`lppr` ≥ 1.0168): BF residual | −0.20 BF against the rest | z −2.16 |
| Bottom quintile (`lppr` ≤ 0.9830): BF residual | **+0.39 BF** against the rest | **z 4.50** |
| Top quintile: short start (≤ 18 BF) | +0.5 pp | z 0.69 |
| Top quintile: K floor at the 85% rung (hit − p) | −1.1 pp | z −1.43 |
| Bottom quintile: K floor | −0.2 pp | z −0.30 |

K floors overall hit 89.4% against a model 90.4%, the known CLA-525 over-confidence.

**Walk-forward** (slope fitted on earlier seasons, intercept on earlier seasons in both arms):

| Test season | n | Slope | MSE base → with feature | ΔMSE (SE) | Dates better |
|---|---:|---:|---|---|---|
| 2024 | 3,693 | −4.60 | 13.087 → 13.067 | −0.020 (0.012) | 99 of 168 |
| 2025 | 3,782 | −6.29 | 12.195 → 12.163 | −0.032 (0.014) | 98 of 167 |

The sign is stable and the effect is growing, and it beats the **production** BF expectation, not only climatology. The combined z is about −2.8, which is below the 3.0 bar. It is also economically small. Against aggressive lineups (the bottom quintile), starters face +0.39 extra batters, about 0.3 extra outs. That moves an outs or BF floor by about 1 to 2 pp and a K floor by under 0.5 pp (0.39 × 0.23 K per BF ≈ 0.09 K). Logged as **F534-MLB-1** (shadow, $0) for pitcher outs and BF ladders only. It has not been priced against Kalshi, because no 2026 batting-team tags exist on disk.

---

## 5. The analog, per sport: definitions and data

| Sport | Possession-length analog | Transition analog | Data on disk | Free source to add |
|---|---|---|---|---|
| NBA | Seconds per possession, rebuilt from ESPN play-by-play (CLA-163 `nba_poss`) | Shot within 8 s of a defensive rebound or steal | 344 games of 2026-27 | `nba_api` play-by-play for back seasons |
| NCAAB | Same (CLA-069 `pbp_game_2027`) | Same | 2,757 summaries | SportsDataverse back seasons |
| NFL | Plays per game (nflverse `pbp_teams.csv`); game-clock seconds per play (ESPN drives) | Drives after a takeaway; TD drives of 4 or fewer plays | 2020–2026 plays; ESPN drives for 81 games | nflverse play-by-play parquet (`no_huddle`, `game_seconds_remaining`) for true seconds-per-snap; it is zstd and needs the CLA-255 decoder |
| NCAAF | Seconds per play (ESPN drives) | Same | 314 games | CFBD `drives` endpoint (key needed) for back seasons |
| NHL | No possessions; attempt volume is the only persistent "length" trait | Rush attempt (≤ 8 s after a neutral-zone or far-side event); turnover shot (≤ 6 s after a giveaway or takeaway) | 320 ESPN games with coordinates | NHL API play-by-play (`api-web.nhle.com/v1/gamecenter/{id}/play-by-play`) for zone codes; NHL Edge for true rush tags |
| MLB | Lineup pitches per PA (at-bat length) | Quick-strike PA (≤ 2 pitches). **Not built:** no per-PA pitch counts on disk beyond the one-day Statcast sample | 2023–2025 starter lines with batting team | Statcast `pitch_number` per PA; Stats API schedule for 2026 team tags |

---

## 6. Expected effect on leg hit probability, by leg class

| Leg class | Sport where the analog could matter | Measured effect | Action |
|---|---|---|---|
| **Protected `*PROT` YES star floors** | NFL receptions and yards; NBA points; MLB outs | NFL rungs −0.15 to −0.24 pp per play (wrong sign); NBA null (CLA-163/347); MLB K floors null (z −1.43 / −0.30) | **No change.** Never raise a floor probability for a fast-pace team. *PROT stays mandatory on every YES player prop |
| Right-tail breakouts (YES upper rungs) | NFL, NBA | NFL tail rungs −0.10 to −0.24 pp per play | No change |
| **Independent extreme tail-total boosters** (NO Over far above the close) | NFL, NHL, NCAAB | NFL fast third over +14: 17.9% against 11.8% slow (NO Over +14: 82.1% against 88.2%). NHL: noise. NCAAB: CLA-348 overtime tail | **Shadow only (F534-NFL-1).** When the booster engine offers an NFL NO Over at close + 14 or wider, log the pace third. Do not filter live until the criteria in §8 pass |
| Dabble 16-leg accuracy | All | Every effect is under 0.5 pp per leg except the NFL tail (not a Dabble prop) | No change. Slips stay exactly 16 legs |
| Combo multiplier efficiency | NBA same-game | CLA-348: pace adds no same-game dependence (|ρ| < 0.02) | No change. No need to split same-game legs for pace |
| Pre-bet audit | NFL, MLB | — | Add shadow fields `pace_third_nfl` and `lppr_mlb` to the pre-bet snapshot (§9) |
| Post-mortem | NFL, NHL | Realised plays explain the residual well after the fact (t 20.7), but that is hindsight | Tag missed NFL total legs with realised pace surprise, `tpl − 2m − 0.466·x`, so misses are not blamed on pace that was never predictable |

Exposure rule (unchanged and restated): if the safer ceiling or floor rung is at its exposure cap, switch to a different player rather than moving to a tighter rung on the same player.

---

## 7. Red-team (Maya)

1. **Multiple rungs per game.** Every game-level tail table here uses one row per game. The NFL rung table uses week clusters, which cover rungs within a player-game.
2. **Tercile illusion.** The NFL over-14 contrast was rechecked as a continuous slope with the closing total as a control (t 2.24), and in two halves of the sample (t 1.46 and 1.30). It holds in sign. In size it fails the 3.0 bar and adds only −0.00008 Brier out of sample.
3. **Mechanism bound.** NHL: the observed pre-game slope is about 10 times the persistence × mechanism bound, so the reading is noise or confounding. NFL mean: the observed 0.22 per SD is under the 1.0 bound, consistent with the market pricing most of it. NFL dispersion has no bound computed: Devon has no variance mechanism model, which is a gap.
4. **Proxy trap.** nflverse `plays` counts all snaps, special teams included, and drifts with penalty and kick volume. A team that punts often has more plays but not more offense. The test should be repeated with offensive plays only once the nflverse parquet is decoded.
5. **Pooled quintile cut (MLB).** The quintile cut points use all three seasons. The slope tests and the walk-forward use no pooled cut, and they carry the conclusion.
6. **Look-ahead.** Every as-of feature uses strictly earlier dates. NFL 2026 data stop at Dec 25 (week 16 games played Dec 27–28 are excluded), and ESPN rows dated Dec 27 PT or later are dropped. The NFL league mean `m` is a running mean of earlier games only.
7. **Production overlap (MLB).** `bf_exp` may already use the pitcher's own pitch efficiency (CLA-517 found pitcher `ppa` correlates with the BF residual). `lppr` is the *opponent* side, and its r with opponent K drawing is 0.35. The residual effect could be the opponent K drawing that `bf_exp` lacks. Run a joint test with `kdr` before any promotion.
8. **Holdout.** Nothing from December 27, 2026 onward was opened.

---

## 8. Multiple-testing ledger and promotion criteria

**Count for this brief:** about 125 tests. That breaks down as NFL (nflverse) about 57, ESPN football 18, NHL 24 and MLB 26. Two survive as shadow leads and none meets t ≥ 3.0 out of sample.

| ID | Statement | Evidence now | Promote only if (all of these) |
|---|---|---|---|
| **F534-NFL-1** (same family as CLA-533 F533-1; same data, one-sided refinement) | NFL games in the fast third of as-of plays have a fatter over tail at close + 14 | +0.48 pp per play (t 2.24, total-controlled); fast vs slow third 17.9% against 11.8%; walk-forward 3 of 5 folds better, ΔBrier −0.00008 | (a) Re-run on 2014–2019 nflverse seasons as an untouched holdout, slope > 0 with t ≥ 2. (b) Forward 2027 regular season: NO Over close + 14 legs in the fast third under-hit the slow third, t ≥ 3.0 with one leg per game. (c) Compared with Kalshi NO Over asks, not with the close. (d) Blaine signs off |
| **F534-MLB-1** | Lineups with low pitches per PA let starters face more batters than `bf_exp` | t −4.05 in sample; walk-forward z about −1.7 (2024) and −2.3 (2025) | (a) Joint model with `kdr` keeps `lppr` at t ≥ 3. (b) 2026 starts joined to Kalshi outs or BF ladders, with residual against the **mid** at t ≥ 3.0 over 30+ dates. (c) Effect ≥ 1 pp on 85c+ floors. (d) Blaine signs off |
| (closed) NHL rush / turnover-shot features | — | Persistence r 0.07 / 0.10 | Do not re-queue unless NHL Edge true rush tags appear on disk |
| (closed) NCAAF seconds per play | — | Priced (r −0.52), residual null | Closed |
| (closed) NFL pace offset on player floors | — | Wrong sign in all nine rung cells | Closed. Never add a positive pace offset |

Stake for every lead: **$0** until promotion.

---

## 9. Shadow output schema and prototype

**Schema `cla534.poss_xsport.v1`**: one JSONL row per candidate leg per slate, written only into a research folder.

```json
{
  "schema": "cla534.poss_xsport.v1",
  "slate_date": "YYYY-MM-DD",
  "asof_utc": "ISO8601, must precede the game start",
  "sport": "NFL|NCAAF|NHL|MLB|NBA|NCAAB",
  "game_id": "string",
  "ticker": "Kalshi ticker or null",
  "side": "yes|no",
  "leg_class": "prot_floor|tail_rung|total_no_over|total_yes_under|bf_floor|k_floor|other",
  "features": {
    "nfl_pace_x": "float|null  (sum of four shrunk as-of plays terms, centred)",
    "nfl_pace_third": "slow|mid|fast|null  (cut points from seasons before this one)",
    "mlb_lppr": "float|null  (batting lineup as-of P/PA ratio)",
    "mlb_lppr_quintile": "1..5|null  (cut points from earlier dates only)",
    "nhl_rush_x": "float|null  (logged for audit only; closed family)"
  },
  "baseline_p": "float  (Kalshi mid, or production p if there is no quote)",
  "shadow_flag": "F534-NFL-1|F534-MLB-1|null",
  "shadow_note": "string",
  "result": "null until graded, then 0|1"
}
```

**Thresholds (frozen now):**
- NFL thirds use cut points from all earlier seasons' regular-season `x`. On 2020–2026 they are the 33rd and 67th percentiles of the stored `x` (compute them from `nfl_asof534.jsonl` excluding the current season).
- MLB quintile 1 is `lppr` ≤ 0.9830 and quintile 5 is ≥ 1.0168, as measured in 2023–2025. Re-cut each season on earlier dates.
- Both teams need at least 3 prior games (NFL) and the lineup at least 300 prior PA (MLB).

**Prototype (Python, unexecuted, because the runner refused `python3`).** It mirrors programs N2 and M1 in the README.

```python
"""cla534_poss_xsport.py -- shadow feature writer (research only; never imported by live code)."""
import json
from collections import defaultdict

K_NFL = 3        # pseudo-games
K_MLB = 150      # pseudo-PA
LP_DEFAULT = 3.88

def nfl_asof(games):
    """games: dicts with y, d, gt, ht, at, hpl, apl, tl (sorted or not). Yields game + features."""
    out = []
    for season in sorted({g["y"] for g in games}):
        rows = sorted([g for g in games if g["y"] == season], key=lambda g: g["d"])
        T = defaultdict(lambda: {"o": 0.0, "df": 0.0, "n": 0})
        L = {"s": 0.0, "n": 0}
        for g in rows:   # one game at a time, as in N2
            m = L["s"] / L["n"] if L["n"] > 30 else 82.0
            def a(team, key):
                h = T[team]
                return (h[key] + K_NFL * m) / (h["n"] + K_NFL) - m
            feat = dict(m=m, nh=T[g["ht"]]["n"], na=T[g["at"]]["n"],
                        x_ho=a(g["ht"], "o"), x_hd=a(g["ht"], "df"),
                        x_ao=a(g["at"], "o"), x_ad=a(g["at"], "df"))
            feat["x"] = feat["x_ho"] + feat["x_ad"] + feat["x_ao"] + feat["x_hd"]
            feat["xh"] = feat["x_ho"] + feat["x_ad"]
            feat["xa"] = feat["x_ao"] + feat["x_hd"]
            out.append({**g, **feat})
            for team, own, opp in ((g["ht"], g["hpl"], g["apl"]), (g["at"], g["apl"], g["hpl"])):
                T[team]["o"] += own; T[team]["df"] += opp; T[team]["n"] += 1
            L["s"] += g["hpl"] + g["apl"]; L["n"] += 2
    return out

def nfl_third(x, cuts):
    c1, c2 = cuts
    return "slow" if x < c1 else ("mid" if x < c2 else "fast")

def mlb_lppr(starts):
    """starts: dicts with y, d, pk, pid, bat, pa, pi. Same-date games never see each other (M1)."""
    out = []
    for season in sorted({s["y"] for s in starts}):
        T = defaultdict(lambda: {"pa": 0, "pi": 0, "n": 0})
        L = {"pa": 0, "pi": 0}
        by_date = defaultdict(list)
        for s in starts:
            if s["y"] == season:
                by_date[s["d"]].append(s)
        for d in sorted(by_date):
            lp = L["pi"] / L["pa"] if L["pa"] > 2000 else LP_DEFAULT
            for s in by_date[d]:
                h = T[str(s["bat"])]
                lpp = (h["pi"] + K_MLB * lp) / (h["pa"] + K_MLB)
                out.append({**s, "lnpa": h["pa"], "lns": h["n"], "lpp": lpp, "lppr": lpp / lp, "lp": lp})
            for s in by_date[d]:
                h = T[str(s["bat"])]
                h["pa"] += s["pa"]; h["pi"] += s["pi"]; h["n"] += 1
                L["pa"] += s["pa"]; L["pi"] += s["pi"]
    return out

def shadow_row(slate_date, asof_utc, sport, game_id, ticker, side, leg_class, feats, baseline_p):
    flag, note = None, ""
    if sport == "NFL" and leg_class == "total_no_over" and feats.get("nfl_pace_third") == "fast":
        flag, note = "F534-NFL-1", "fast-pace game: over tail fatter in backtest (shadow, $0)"
    if sport == "MLB" and leg_class == "bf_floor" and feats.get("mlb_lppr_quintile") == 1:
        flag, note = "F534-MLB-1", "aggressive lineup: +0.39 BF vs bf_exp in backtest (shadow, $0)"
    return {"schema": "cla534.poss_xsport.v1", "slate_date": slate_date, "asof_utc": asof_utc,
            "sport": sport, "game_id": game_id, "ticker": ticker, "side": side,
            "leg_class": leg_class, "features": feats, "baseline_p": baseline_p,
            "shadow_flag": flag, "shadow_note": note, "result": None}

def write_jsonl(rows, path):
    with open(path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
```

Parity checks for whoever first runs it: `nfl_asof` on `nfl_games_pl.jsonl` must reproduce `nfl_asof534.jsonl` field for field, and `mlb_lppr` on `mlb_sp_games.jsonl` must reproduce the `lppr` column of `mlb_lp534.jsonl`. The jq versions are the reference.

---

## 10. Test plan going forward, by sport

1. **NFL (F534-NFL-1).** Decode the nflverse play-by-play parquet with the CLA-255 zstd decoder and rebuild pace as offensive snaps and seconds per snap, with no-huddle share as the purest "possession length" trait. Re-run N3 to N6 on 2014–2019 as the holdout. Then shadow-log every NFL NO Over at close + 14 or wider that the booster engine offers in the 2027 season.
2. **MLB (F534-MLB-1).** Build 2026 batting-team tags (a Stats API schedule for 2026 is not on disk; pulling it needs Blaine's approval). Join to the `starters351` Kalshi K ladders and any outs ladders. Run the joint `lppr` + `kdr` model, then compare against the mid.
3. **NHL.** Closed unless NHL Edge true rush tags or NHL API zone codes return to disk. If they do, the only worthwhile test is rush share against the production SOG pmf for forwards, measured as a volume trait.
4. **NCAAF.** Closed. Pace is in the total.
5. **NBA / NCAAB.** Closed (five earlier briefs). The overtime tail (CLA-348) remains the only possession-tail mechanism worth carrying into booster sizing.

**Sora's open-exploration notes** (for `research/alpha_scanner/EXPLORATION_LOG.md`; this brief writes only its own report, so the log line is left to the queue owner):
- Variance, not mean, may be the transferable part of "pace" for tail boosters: NFL fast games widen the over tail while barely moving the mean. Hypothesis: the dispersion of game totals scales with the square root of expected possessions, so NO Over boosters should be sized by pace-adjusted SD, not by distance from the close in points. Send to Maya.
- The mirror case is a dead end: pace did not fatten the NFL *under* tail (t 0.31). Low-scoring blowouts come from turnovers and field position (CLA-528), not from slow clocks.
- MLB at-bat length is the one "possession" trait with a clean, persistent opponent-side signal. The outs and BF ladder is where it would show, not the K ladder.

---

## 11. Limitations

- The NFL long sample measures plays per game, not seconds per play. The ESPN seconds-per-play sample is only 2026 and too thin for NFL.
- The NHL rush definition relies on the preceding recorded event. ESPN does not record zone entries, so true rush chances are undercounted, and some cycle plays after a neutral-zone hit are overcounted.
- No Kalshi price was compared directly in NFL, NHL or MLB here. The NFL and NHL baselines are DraftKings closes, and the MLB baseline is the production BF expectation. NBA and NCAAB were compared with Kalshi mids in the earlier briefs.
- The Python port in §9 was never executed.
