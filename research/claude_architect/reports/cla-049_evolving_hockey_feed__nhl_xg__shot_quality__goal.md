# CLA-049: Evolving-Hockey feed: NHL xG, shot quality, goalie GSAx and special-teams feature blueprint

## 0. Verdict

**Build the Evolving-Hockey provider as a shadow feature set for team goals and goalie quality. Do not expect it to move the skater legs we actually trade, and do not source power-play roles, individual xG or shot rates from it: the captured files do not contain them.**

1. **The capture is three tables, and none of the brief's headline items is a column in them.** There is skater GAR, goalie GAR and skater even-strength RAPM (1,591 rows, one snapshot, 2026-12-26). There is no individual xG, no shot rate, no on-ice share, no GSAx, no power-play or penalty-kill ice time and no team table (§1.2).
2. **What the files do support, checked against the data:**
   - Team shot suppression. Summed skater RAPM reproduces actual unblocked shots against per 60 across the 32 teams with correlation 0.936 and slope 0.917 (§2.4).
   - Team xG impact for and against, per 60, with a lineup-adjusted version.
   - Goalie quality per unblocked shot, after removing the 0.0059 above-replacement offset. This is the nearest thing to GSAx (§3.2).
   - Goalie workload and share of minutes. In 16 of 32 teams the busiest goalie has under 60% of the minutes.
3. **Power-play and penalty-kill roles cannot be read from these files** (§2.5). The zero flag misses real power-play players (Necas, Hutson, Knies), 218 skaters play both units with no split, and empty-net time is mixed in. Roles stay with NHL time-on-ice data.
4. **Goalie shrinkage should be about 4,200 unblocked shots, not the 1,500 in CLA-010.** The measured goal probability per unblocked even-strength shot is 0.0678, not the assumed 0.058. The spread between goalies is barely above binomial noise, and the plausible range is 2,150 to 17,000 (§3.2).
5. **A goalie swap is worth 0.04 goals for the median team, 0.08 at the upper quartile and 0.18 at most** (St. Louis). That is 0.3 pp on the commonly logged skater leg and 0.7 pp on a moneyline (§4.4).
6. **On the leg we log most (NO on 2+ points, median model probability 0.88), team drivers move the probability by about 1 pp per standard deviation and goalie quality by 0.3 pp**, against a 1-cent fee and before subtracting what the model and the market already hold. Team totals and moneylines move 3 to 4 pp per standard deviation, but no NHL game-line market is served today (§4.1, §4.3).
7. **The plumbing exists.** The CoS-100 crosswalk maps all 824 Evolving-Hockey players to NHL ids by name, and `asof_join` enforces the leak guard. The first eligible slate is 2026-12-27. This report adds five crosswalk checks and nine feed-specific as-of rules (§5, §6).
8. **Serving ignores goalies today** (`goalie=None`), and the matchup layer allows one live term per league. So the provider is shadow-only for now (§7).
9. **No backtest is possible from one season-to-date snapshot, and the forward test is underpowered for skater legs** (detectable effect about 1.0 pp per SD over the whole remaining season; the largest driver is 1.1 pp before the model and market take their share). The only design with power uses prior-season tables on later seasons. It needs a one-off historical capture (§9, §10).
10. **Deliverables:** feature catalogue with formulas (§3), leg mapping with effect sizes (§4), crosswalk and as-of rules (§5, §6), module skeleton (§7), 23 tests with golden values (§8), a ready-to-queue forward job and two follow-ups (§9), seven capture requests and nine tickets (§10).

**No edge is claimed.** Prior repo studies found that Corsi, power-play, pace and opponent-suppression features add nothing over the market, and nothing here overturns that.

---

- **Author:** Claude Architect (Worker 5). Research and specification only, 2026-12-26 PT.
- **Method:** read all three Evolving-Hockey (EH) CSVs in full (1,591 rows) and the manifest. Every statistic marked [C] was computed in this session with `jq` on the raw CSVs. The commands are listed in Appendix A and saved in `CLA-049_scripts/`.
- **Not done:** Python, DuckDB and awk were refused by this worker's sandbox, so no parquet was opened and no model was fitted. No backtest ran. The Python in §7 is a skeleton and was **not executed**. No web page was checked, so statements about what Evolving-Hockey offers beyond the three captured files are from memory and marked [U].
- **Rule notes:** no SQLite database opened, no production file edited, no daemon touched, no network call, nothing pushed. Files written: this report and `CLA-049_scripts/`.
- **Labels:** **[V]** read in this repo; **[C]** computed here from the files; **[H]** design proposal; **[P]** assumed value; **[U]** outside fact from memory, not verified.

## 1. What the feed contains

### 1.1 Inventory [V]

One snapshot exists: `data/_guardian_paid_feeds/evolving_hockey/2026-12-26/`, captured `2026-12-26T17:25:38Z` (09:25 PT), season `26-27` only.

| File | Rows | Grain | Exposure columns | Value columns |
|---|---:|---|---|---|
| `EH_gar_sk_stats_regular_2026-12-26.csv` | 759 | skater × team stint | `GP`, `TOI_All` | `EVO_GAR`, `EVD_GAR`, `PPO_GAR`, `SHD_GAR`, `Take_GAR`, `Draw_GAR`, `Off_GAR`, `Def_GAR`, `Pens_GAR`, `GAR`, `WAR`, `SPAR` |
| `EH_rapm_sk_stats_ev_regular_2026-12-26.csv` | 755 | skater × team stint | `GP`, `TOI` (even strength) | `G±/60`, `xG±/60`, `C±/60`, `GF/60`, `GA/60`, `xGF/60`, `xGA/60`, `CF/60`, `CA/60` |
| `EH_gar_gl_stats_regular_2026-12-26.csv` | 77 | goalie × team stint | `GP`, `TOI_EV`, `TOI_SH`, `FA_EV`, `FA_SH` | `EVD_GAR`, `SHD_GAR`, `Take_GAR`, `Draw_GAR`, `GAR`, `WAR`, `SPAR` |

Profile [C]:

- 32 teams, 21 to 27 skater rows each. Positions: C 238, D 262, L 129, R 130.
- 11 skaters and 1 goalie (Nico Daws) have two rows, one per team stint.
- All 755 RAPM keys `(Player, Team)` exist in the GAR file. Four GAR rows have no RAPM row (Nikita Klepov ANA, Rory Kerins CGY, Sam Lafferty FLA, William Eklund OTT). The RAPM minimum `TOI` is 50.43, so the RAPM export appears to cut at 50 even-strength minutes.
- Skater `GP`: median 32, max 40. `TOI_All/GP`: median 15.7, 10th to 90th percentile 10.7 to 21.0.
- Goalies: 2 or 3 per team. `FA_EV` median 535, max 1,025.

### 1.2 What the brief asks for against what was captured

**None of the five headline items in the brief exists as a direct column.** The exports are impact and value tables (RAPM and GAR). They are not the box-score, on-ice or goalie "standard" tables.

| Brief item | In the three files? | Best available today | Proper source |
|---|---|---|---|
| Skater xG (individual, `ixG`) | **No** | None. On-ice `xGF/60` impact only | EH skater standard export [U], or an xG model on our own play-by-play |
| Skater shot rates (`iSF/60`, `iFF/60`) | **No** | NHL box `sog` and time on ice | NHL API box score (already the model's input, CLA-013 §1.1) |
| On-ice shot share (`CF%`, `xGF%`) | **No levels** | RAPM `CF/60`, `CA/60`, `xGF/60`, `xGA/60`: isolated impact per 60 relative to average | EH on-ice export [U] |
| PP/PK unit roles | **Not reliably** (§2.5) | `PPO_GAR ≠ 0`, `SHD_GAR ≠ 0`, and `TOI_All − TOI` as special-teams minutes | NHL API power-play and short-handed time on ice; EH line tool [U] |
| Goalie GSAx | **No** | `EVD_GAR/FA_EV` centred on the league mean: goals saved per unblocked shot relative to average (§3.2) | EH goalie standard export (`GSAx`, `dFSv%`) [U] |
| Goalie workload | **Yes** | `FA_EV`, `FA_SH`, `TOI_EV`, `TOI_SH`, `GP` | Add NHL box for shots on goal and saves |
| Team pace | **No team table** | Actual unblocked shots against per 60 from the goalie file; team sums of skater RAPM | EH team standard export [U] |

Consequence: this blueprint has three tiers.

- **Tier A:** features buildable today from the three files (§3).
- **Tier B:** features that need extra EH exports (§10.1).
- **Tier C:** individual shot and points rates, which come from the NHL box score. EH only supplies context multipliers for them.

## 2. Structure checks on the raw files [C]

These checks decide which formulas are safe. Each becomes a test in §8.

### 2.1 Column identities (all rows)

| Identity | Largest absolute error | Rows |
|---|---:|---:|
| `xG±/60 = xGF/60 − xGA/60` | 0.001 | 755 |
| `C±/60 = CF/60 − CA/60` | 0.01 | 755 |
| `G±/60 = GF/60 − GA/60` | 0.001 | 755 |
| `Off_GAR = EVO_GAR + PPO_GAR` | 0.1 | 759 |
| `Def_GAR = EVD_GAR + SHD_GAR` | 0.1 | 759 |
| `Pens_GAR = Take_GAR + Draw_GAR` | 0.1 | 759 |
| `GAR = Off_GAR + Def_GAR + Pens_GAR` | 0.1 | 759 |
| Goalie `GAR = EVD + SHD + Take + Draw` | 0.1 | 77 |
| RAPM `GP` equals GAR `GP` | 0 mismatches | 755 |
| RAPM `TOI ≤ TOI_All` | 0 violations | 755 |

All errors are rounding. **Sign convention:** `xGA/60` and `CA/60` are signed so that negative is good. Ekblad: `xGF/60 0.064`, `xGA/60 −0.052`, `xG±/60 0.116`.

Scale: `GAR/WAR` is 6.1 to 6.8 and `GAR/SPAR` is 3.2 to 3.4 (rows with |GAR| ≥ 5). `WAR` and `SPAR` carry no extra information.

### 2.2 League totals recovered from the feed

| Quantity | Value | How |
|---|---:|---|
| Team-games | 1,200 (600 games) | Sum over teams of the largest skater `GP` |
| Goalie appearances | 1,263 | Sum of goalie `GP`. 63 more than team-games, so about 5% of team-games used two goalies |
| Even-strength minutes per team-game | 49.6 | 59,540 / 1,200 (goalie `TOI_EV`) |
| Short-handed minutes per team-game | 4.72 | 5,665 / 1,200 (goalie `TOI_SH`) |
| Unblocked shots against at even strength | 33.1 per team-game, **40.02 per 60** | 39,718 `FA_EV` |
| Unblocked shots against short-handed | 5.97 per team-game, **75.89 per 60** | 7,165 `FA_SH` |

The 600-game count matches the highest game id in `data/raw/nhl_box` reported by CLA-013 §1.1 (`2026020600`) [V in that report]. So the snapshot is complete through game 600, the last game played before the Dec 26 slate.

**The feed therefore does carry two league levels** (`fa60_ev = 40.02`, `fa60_sh = 75.89`). CLA-010 §5.3 said all levels must come from our own play-by-play. That holds for goals and xG levels, but not for unblocked shot volume.

### 2.3 What the composite columns actually measure

Skaters with at least 200 even-strength minutes (n = 617):

| Pair | Correlation | Reading |
|---|---:|---|
| `EVO_GAR` per 60 EV minutes vs RAPM `GF/60` | **0.917** | `EVO_GAR` is the goals-based RAPM, rescaled. It is a results measure |
| `EVO_GAR` per 60 vs RAPM `xGF/60` | 0.487 | It is not an expected-goals measure |
| `EVD_GAR` per 60 vs RAPM `xGA/60` | **−0.925** | `EVD_GAR` is the xG-against RAPM, sign flipped |
| `xGF/60` vs `CF/60` | 0.763 | Shot quality adds to volume, but volume dominates |
| `xGF/60` vs `GF/60` | 0.558 | |
| `xGA/60` vs `GA/60` | 0.452 | |

Rules that follow:

1. Do not put `EVD_GAR` and `xGA/60` in the same model. They are the same variable.
2. `EVO_GAR` adds finishing results on top of `xGF/60`. Treat it as a low-weight finishing term, never as an xG term.
3. RAPM values are already ridge-shrunk toward zero at low ice time. The SD of `xGF/60` rises with minutes: 0.067 (under 150 min), 0.097 (150 to 300), 0.117 (300 to 450), 0.137 (450 and over). No extra shrinkage is needed.
4. GAR totals divided by ice time are **not** shrunk. The SD of `EVO_GAR` per 60 is 0.794 under 150 minutes against 0.336 at 450 and over. Any GAR rate needs empirical-Bayes shrinkage, or use the total.
5. RAPM is not centred on zero. The ice-time-weighted league means are `xGF/60 +0.0117`, `xGA/60 −0.0052`, `CF/60 +0.257`, `CA/60 −0.079`. Subtract five times these from every team sum.

### 2.4 Do summed skater RAPM values reproduce real team shot rates?

Yes on the defensive side, and this is the only external validation the feed allows. For each team:

- `d_ca_T = 5 · Σ_i TOI_i · CA/60_i / Σ_i TOI_i` (skater RAPM file);
- `fa60_T = 60 · Σ FA_EV / Σ TOI_EV` (goalie file, actual unblocked shots against).

Across 32 teams: **correlation 0.936, slope 0.917 unblocked shots per unit of summed Corsi impact**, SD of `d_ca` 3.00, SD of `fa60` 2.94. Residual SD is about 1.0 shot per 60.

- Carolina: `d_ca −6.68`, `fa60 33.0` (lowest). Seattle: `d_ca +7.20`, `fa60 47.7` (highest).
- The slope is above the unblocked share of shot attempts (about 0.73 to 0.75 [U]). So summed RAPM understates real team spread by roughly 20%, as expected from ridge shrinkage. **Use 0.917 as the conversion from summed `CA/60` to unblocked shots per 60.**
- Other team-level relations: `d_xga` vs `fa60` 0.708; `d_cf` vs `d_ca` −0.554; `d_xgf` vs `d_cf` 0.863.

Team spread (SD across 32 teams): `d_xgf` 0.214 xG per 60, `d_xga` 0.181, `d_cf` 3.83, `d_ca` 3.00.

### 2.5 Special-teams roles cannot be read from these files

`TOI_All − TOI` (GAR file minus RAPM file) is the skater's non-even-strength time. Per game, by the sign of the two GAR role columns:

| Class | n | 10th | Median | 90th | Max |
|---|---:|---:|---:|---:|---:|
| `PPO_GAR ≠ 0` and `SHD_GAR ≠ 0` | 218 | 1.97 | 3.64 | 6.04 | 7.66 |
| `PPO_GAR ≠ 0` only | 215 | 1.04 | 2.63 | 4.32 | 5.74 |
| `SHD_GAR ≠ 0` only | 205 | 0.80 | 1.94 | 3.13 | 4.78 |
| Both exactly 0 | 117 | 0.04 | 0.30 | 1.72 | 4.26 |

Three defects:

1. **The zero flag misses real power-play players.** `PPO_GAR` is rounded to one decimal, so a player whose power-play value rounds to 0.0 looks like a non-participant. Sixteen "both zero" skaters have at least 1.5 non-even-strength minutes per game, including Martin Necas (4.26), Lane Hutson (4.10), Matthew Knies (3.48) and Dylan Strome (2.92).
2. **The split is unknown for 218 skaters** who play both units. Only the sum is observed.
3. **The remainder includes empty-net time.** League-wide, skater non-EV minutes total 59,444. Nine skaters per penalty-kill minute (five on the power play, four killing) explains 9 × 5,665 = 50,985. The other 8,459 skater-minutes (7.05 per team-game) are six-on-five, five-on-six and other states. Top players absorb most of it.

A team-level power-play estimate is possible: `pp_min_T = (ST_T − 4·TOI_SH_T − 7.05·G_T) / 5`. It gives 3.76 to 5.69 minutes per game with a league mean equal to the penalty-kill mean by construction. It is biased by game state, because trailing teams have more extra-attacker time.

**Decision:** unit roles (PP1, PP2, PK) come from NHL API power-play and short-handed time on ice. The EH columns are used only as a cross-check.

### 2.6 Team penalty-kill minutes are mostly noise at this sample size

`pk_min_pg = Σ TOI_SH / G` ranges from 4.05 (Nashville) to 5.69 (Montreal), SD 0.468 on a mean of 4.72 (CV 9.9%).

With about 1.65 minutes killed per penalty [P], a team has about 107 kills in 37 games. Poisson sampling alone gives CV 1/√107 = 9.7%. **The observed spread is almost exactly what chance produces.** Reliability is near zero in this snapshot (0.05 with these inputs, and it is sensitive to the 1.65 assumption). The correlation between team PK minutes and estimated PP minutes is 0.06.

So "opponent takes many penalties" must be shrunk by 80% or more before it touches a power-play points leg.

### 2.7 League rates from local box scores (needed to turn shots into goals)

The feed has no goals, shots on goal or saves. I took them from `data/raw/nhl_box` (482 games, ids `2026020119` to `2026020600`, 964 team-games) [C]:

| Quantity | Per team-game | Note |
|---|---:|---|
| Goals scored (`score`) | 3.184 | Includes empty-net goals and the shootout credit |
| Goals against goalies | 2.953 | So 0.23 per team-game are empty-net or shootout |
| Shots on goal (`sog`) | 27.52 | |
| Even-strength shots on goal against / goals against | 22.58 / 2.245 | Save percentage .9006 |
| Penalty-kill shots on goal against / goals against | 4.04 / 0.648 | Save percentage .8396 |
| Goalies used | 1,022 in 964 team-games | 6.0% relief rate, close to the feed's 5% |

Combining with §2.2:

- **On-goal share of unblocked shots:** 22.58 / 33.1 = **0.682** at even strength, 4.04 / 5.97 = 0.677 on the penalty kill.
- **Goal probability per unblocked shot:** 2.245 / 33.1 = **0.0678** at even strength, 0.648 / 5.97 = 0.109 on the penalty kill.

Caveat: the box sample covers games 119 to 600 and the feed covers games 1 to 600. The ratios mix the two windows.

## 3. Feature catalogue [H, with constants C]

Names carry the prefix `eh_`. "M" marks a mean feature and "V" a variance feature. Every feature is a mean feature: CLA-010 §6.3 found goalie identity moves total-goals SD by under 1%, and nothing here contradicts it.

### 3.1 Team features

| Feature | Formula | League value and spread | Shrinkage |
|---|---|---|---|
| `eh_team_games` | `max_i GP_i` over the team's skater rows | 34 to 40 | None. Used for the freshness check (§6) |
| `eh_fa60_ev_against` | `60 · Σ FA_EV / Σ TOI_EV` over the team's goalies | 40.02; SD 2.94; 33.0 to 47.7 | Reliability 0.85: Poisson noise SD is 1.14 on about 1,241 shots. Posterior SD 2.50 (6.2%) |
| `eh_fa60_sh_against` | `60 · Σ FA_SH / Σ TOI_SH` | 75.89; SD 8.81 | Reliability 0.67: noise SD 5.07 on about 224 shots |
| `eh_pk_min_pg` | `Σ TOI_SH / eh_team_games` | 4.72; SD 0.468 | Reliability about 0.05 (§2.6). Weight near zero |
| `eh_d_xgf`, `eh_d_xga` | `5 · Σ s_i · xGF/60_i` and likewise `xGA/60`, minus 5× league mean (§2.3 rule 5) | SD 0.214 and 0.181 xG per 60 | Already ridge-shrunk |
| `eh_d_cf`, `eh_d_ca` | Same with `CF/60`, `CA/60` | SD 3.83 and 3.00 | Already ridge-shrunk |
| `eh_pace` | `eh_d_cf + eh_d_ca` | −6.99 (Dallas) to +8.68 (Colorado), median 0.56 | Mostly in the market total already |
| `eh_fa60_ev_against_lineup` | `eh_fa60_ev_against + 0.917 · (eh_d_ca[tonight] − eh_d_ca[season])` | | Uses the §2.4 slope |

`s_i` is the skater's expected share of team even-strength ice time, scaled so the shares sum to 1.

- Season version: `s_i = TOI_i / Σ TOI`.
- Tonight's version: shares from the expected lineup (roster and injury report at `decision_ts`), using `TOI_i / GP_i` as the per-game minutes and renormalising.

The tonight-minus-season difference is the only part of these features that the existing v3 model cannot already see. `models/v2/nhl/core.py:46` already carries rolling team and opponent shots and goals for and against [V, from the repo survey].

### 3.2 Goalie features

| Feature | Formula | Value |
|---|---|---|
| `eh_c_ev` | `Σ EVD_GAR / Σ FA_EV` over all goalies | 0.00590 goals per unblocked shot. This is the above-replacement offset |
| `eh_q_ev_raw` | `EVD_GAR / FA_EV − eh_c_ev` | FA-weighted SD 0.0112 |
| `eh_q_ev_post` | `eh_q_ev_raw · FA_EV / (FA_EV + k)` | `k = 4,200` (below) |
| `eh_gsaa_ev` | `EVD_GAR − eh_c_ev · FA_EV` | Season goals saved above average at even strength. Hofer +13.9, Sorokin +11.0, Binnington −10.5 |
| `eh_fa60_ev_g` | `60 · FA_EV / TOI_EV` | Goalies with ≥ 300 shots: 31.3 to 50.0, median 40.1. A team property, not a goalie one |
| `eh_min_per_gp` | `(TOI_EV + TOI_SH) / GP` | Median 51.8, lower quartile 49.3, minimum 31.6. A full game is about 54.3. Low values mean relief appearances |
| `eh_ev_share` | `TOI_EV_g / Σ TOI_EV` over the team | The busiest goalie has under 60% in **16 of 32 teams** (range 0.43 to 0.80) |

`eh_gsaa_ev` is the nearest thing to GSAx in the capture. It is GAR-derived, so it is not identical to the vendor's GSAx column [U].

**Shrinkage constant `k`.** Method of moments over the 77 goalies, weighted by `FA_EV`:

- observed weighted variance of `q_raw`: 1.245 × 10⁻⁴;
- noise term: `(N − 1) · σ₁² / Σ FA = 76 · σ₁² / 39,718`;
- `τ² = (observed − noise) / (1 − Σ FA² / (Σ FA)²)`, with `Σ FA² / (Σ FA)² = 0.0161`;
- `k = σ₁² / τ²`.

| Per-shot noise variance `σ₁²` | Basis | `τ` per shot | `k` (shots) | Talent SD per game |
|---:|---|---:|---:|---:|
| 0.0525 | CLA-010 §4.3 assumption (goal probability 0.058) | 0.0049 | 2,150 | 0.16 goals |
| **0.058** | Measured 0.0678 × 0.9322 = 0.0632, less about 0.005 for spread in shot quality [U] | **0.0037** | **4,200** | **0.12 goals** |
| 0.0632 | Measured, no shot-quality allowance | 0.0019 | 17,000 | 0.06 goals |

Two conclusions:

1. **The observed spread between goalies is barely above binomial noise.** The sampling error of the observed variance alone (about ±0.23 × 10⁻⁴) covers every row of the table. One snapshot cannot pin `k`.
2. CLA-010 used an assumed goal probability of 0.058. The measured value is 0.0678. That raises the noise share and moves the central `k` from 1,500 to about 4,200. A talent SD of 0.0037 per unblocked shot is 0.0054 in save percentage, close to the usual published range [U].

**Use `k = 4,200` until multi-season data allows a split-half estimate (§9, job B).** At the median starter's 650 shots the reliability is 0.134, so 87% shrinkage.

Penalty-kill quality: the same calculation on `SHD_GAR / FA_SH` gives `k ≈ 760` with an error band that includes zero talent. The correlation between a goalie's even-strength and penalty-kill values is 0.12 (n = 60, `FA_EV ≥ 300`). **Do not build a separate penalty-kill goalie feature.** Apply `eh_q_ev_post × 1.6` to penalty-kill shots (ratio of goal probabilities 0.109 / 0.0678) [H].

### 3.3 Skater features

| Feature | Formula | Notes |
|---|---|---|
| `eh_xgf60`, `eh_xga60`, `eh_cf60`, `eh_ca60` | RAPM columns as given | SD (≥ 200 min): 0.129, 0.114, 1.98, 1.81. Negative `xga60`/`ca60` is good |
| `eh_ev_min_pg` | `TOI / GP` (RAPM file) | Forwards median 12.3, defence 16.5 |
| `eh_nonev_min_pg` | `(TOI_All − TOI) / GP` | Power play + penalty kill + empty net. Not a role (§2.5) |
| `eh_fin_resid` | `EVO_GAR·60/TOI` shrunk with `k = 400` minutes [P], minus its fitted value on `xGF/60` | Finishing results beyond xG. Prior weight 0 |
| `eh_pp_flag_weak` | `PPO_GAR ≠ 0` | Cross-check only. Misses players such as Necas and Hutson |
| Stints | Traded players: team sums use each stint's row; player-level values are TOI-weighted across stints | 11 skaters today |

### 3.4 Tier C: rates the feed cannot supply

| Feature | Source |
|---|---|
| Individual shots on goal per 60, points per 60 by strength | NHL box (`sog`, `points`, `toi`) and `nhl_v2/complete_stats` split time on ice |
| PP1/PP2 rank and power-play share | Already in `v3_features.py` `State.make` (PP rank, split-TOI chains). CLA-013 §1 reports its inputs are currently broken |
| Individual xG | Not available anywhere local. Needs the EH individual export or an own xG model |

## 4. Mapping features to legs

### 4.1 What is actually served and traded [V, from the repo survey; spot-checked]

- The daily NHL model writes two markets only: `player_shots_on_goal` and `player_points` (`models/v2/nhl/predict_daily.py`).
- Serving passes `goalie=None` for every skater (`predict_daily.py`, the `state.make(...)` call). The payload note reads "v3 goalie prior defaults to .900 without a cached pregame confirmation".
- NHL moneyline, totals and team totals are not served: no NHL cell is certified in `research/gamelines_certified_buckets.json`, and puck lines return `None`.
- The forward tracker (`research/forward_tracker/log.jsonl`) holds 11,663 NHL rows, all `player_points`, logged from 2026-12-03 to 2026-12-26: 2,448 distinct tickers over 110 games, or about 11 per team-game [C]:

| Leg | Rows | Tickers | Median model probability | Median ask |
|---|---:|---:|---:|---:|
| **NO 2+ points** | 8,658 | 1,756 | 0.878 | 0.86 |
| NO 3+ points | 1,408 | 281 | 0.933 | 0.92 |
| NO 1+ points | 1,319 | 361 | 0.727 | 0.70 |
| YES 1+ points | 272 | 62 | 0.683 | 0.75 |
| NO 4+ points | 6 | 1 | 0.946 | 0.99 |

- The common leg is NO on 2+ points, a ceiling leg. A model probability of 0.878 corresponds to a Poisson mean of 0.60 points.
- Starting goalies are a placement gate only (`research/live_snipe/preplacement_gate.py`). They do not enter any probability.

### 4.2 Goal model the features feed [H]

For team A against team B with B's goalie `g`:

```
xg60_A     = xg60_lg + eh_d_xgf_A + eh_d_xga_B                      # EV xG per 60; xg60_lg from own play-by-play
fa_ev_A    = (T_EV/60) · [fa60_lg + ρ·eh_d_cf_A + 0.917·eh_d_ca_B]   # unblocked EV shots A takes; fa60_lg = 40.02
fa_pp_A    = pk_min_B · eh_fa60_sh_against_B(post) / 60              # pk_min_B ≈ 4.72 (shrunk)
λ_A,EV     = (T_EV/60) · xg60_A − q_B · fa_ev_A                      # q_B = Σ_g P(g starts) · eh_q_ev_post_g
λ_A,PP     = fa_pp_A · (p_pp_lg − 1.6 · q_B)                         # p_pp_lg = 0.109
λ_A        = λ_A,EV + λ_A,PP + λ_A,EN                                # λ_A,EN from the CLA-030 empty-net state model
```

`T_EV = 49.6`. `ρ` converts offensive Corsi impact to unblocked shots. The feed has no team shots-for level to validate it against, so start at 0.917 by symmetry with the defensive slope [P] and fit it in job B.

Legs:

| Leg | Mean | Feed inputs |
|---|---|---|
| Skater points YES 1+ (floor), NO 2+/3+ (ceiling) | `λ_pts,i = base_i · (λ_A / λ̄_A)^γ`, where `base_i` is the v3 model mean and `λ̄_A` is the team's season goal rate | `eh_d_xga_B`, lineup delta, `q_B`. `γ = 1` [P], fit later |
| Skater shots on goal | `λ_sog,i = base_i · (eh_fa60_ev_against_lineup_B / eh_fa60_ev_against_B)` | Only the lineup delta. The season level is already in v3 |
| Team total | `λ_A` | All of §3.1 and §3.2 |
| Moneyline | `P(A)` from independent Poisson(`λ_A`), Poisson(`λ_B`) with overtime split by strength (or the CLA-002 margin pmf) | All |
| Goalie saves (not served) | `0.682 · fa_ev + 0.677 · fa_pp − goals` | `eh_fa60_*_against`, `q_B` |

### 4.3 How large the effects are [C]

Sensitivity of a Poisson leg to its mean: `∂P(X ≥ n)/∂ln λ = λ · P(X = n − 1)` (the CLA-030 §3 identity).

One-SD moves in team goals, using 3.18 goals per team-game:

| Driver | Goals per game | Change in `ln λ` |
|---|---:|---:|
| Own offence, `eh_d_xgf` (0.214 xG/60 × 49.6/60) | 0.177 | 5.6% |
| Opponent defence, `eh_d_xga` (0.181) | 0.150 | 4.7% |
| Opponent goalie, usable estimate (posterior SD at 650 shots: 0.00136 × 33.1) | 0.045 | 1.4% |
| Goalie swap, median team (§4.4) | 0.043 | 1.4% |
| Goalie swap, largest (St. Louis) | 0.18 | 5.7% |

Resulting probability moves, in percentage points:

| Leg | P | Sensitivity | Offence | Defence | Goalie 1 SD | Swap median | Swap max |
|---|---:|---:|---:|---:|---:|---:|---:|
| Team total over 2.5 (λ 3.18) | 0.616 | 0.669 | 3.7 | 3.1 | 0.9 | 0.9 | 3.8 |
| Points YES 1+ (λ 1.05, star) | 0.650 | 0.367 | 2.1 | 1.7 | 0.5 | 0.5 | 2.1 |
| Points NO 2+ (λ 0.80, top six) | 0.809 | 0.288 | 1.6 | 1.4 | 0.4 | 0.4 | 1.6 |
| **Points NO 2+ (λ 0.60, median logged leg)** | 0.878 | 0.198 | 1.1 | 0.9 | 0.3 | 0.3 | 1.1 |
| Points NO 2+ (λ 0.45, depth skater) | 0.925 | 0.129 | 0.7 | 0.6 | 0.2 | 0.2 | 0.7 |
| Points NO 3+ (λ 1.05, star) | 0.910 | 0.203 | 1.1 | 1.0 | 0.3 | 0.3 | 1.2 |
| Moneyline (0.16 per goal of margin) | 0.50 | | 2.8 | 2.4 | 0.7 | 0.7 | 2.9 |

Shots on goal, driven by opponent suppression (posterior SD 6.2% at even strength, 5.1% of all shots since 82.6% of shots on goal are at even strength):

| Leg | P | Sensitivity | Move per SD |
|---|---:|---:|---:|
| YES 2+ shots (λ 2.8) | 0.769 | 0.477 | 2.4 |
| YES 3+ shots (λ 3.5) | 0.679 | 0.647 | 3.3 |
| NO 4+ shots (λ 2.2) | 0.819 | 0.433 | 2.2 |

Reading the tables:

1. **These are moves against a model with no team context.** The v3 model already has rolling team and opponent shots and goals. The increment from the feed is the xG-versus-goals difference and the lineup delta, which is a fraction of each number.
2. **On the leg that is actually logged (NO 2+ points, median probability 0.88), team drivers are about 1 pp per SD and goalie drivers 0.3 pp.** The Kalshi fee at the median ask is `ceil(7 · 0.86 · 0.14) = 1` cent. After point 1, no single feed feature can pay for itself on that leg.
3. A star's absence moves the team by about as much as a typical goalie swap. Adam Fox: `xGF/60 +0.230`, 17.1 of 49.6 even-strength minutes, so `0.345 × 0.230 = 0.079` xG per 60, or 0.066 goals per game (2.1%), before his replacement's value is counted.
4. Team totals and the moneyline are where the feed has leverage (3 to 4 pp per SD), and those markets are not served today.
5. Prior repo studies found that ice time, Corsi, PP1, penalty and pace features add nothing over the market, and that opponent suppression is NO EDGE (PPA-004, FBQ-207, FBQ-127, as summarised in CLA-030 §2). The prior for §9 is NO EDGE.

### 4.4 Goalie-confirmation adjustment

**Input:** `research/nhl/near_tip/nhl_near_tip_<date>.json`. Each game carries `away_goalie` and `home_goalie` with `name` and `status` (`CONFIRMED`, `LIKELY`, `UNCONFIRMED`, `UNKNOWN`), plus `late_goalie_flip` [V]. The goalie id in that file is DailyFaceoff's, so the join to the feed is by normalised name and team (§5).

**Rule:**

```
P(g starts | status):  CONFIRMED 0.99 · LIKELY 0.90 · UNCONFIRMED 0.70 · UNKNOWN → eh_ev_share prior   [P, calibrate in job C]
q_B        = Σ_g P(g starts) · eh_q_ev_post_g              # goalies missing from the feed get q = 0
Δλ_A       = − q_B · (fa_ev_A + 1.6 · fa_pp_A)             # relative to a league-average goalie
flip:        Δλ_A(new) − Δλ_A(old) = −(q_new − q_old) · (fa_ev_A + 1.6 · fa_pp_A)
dead band:   |Δλ_A| < 0.03 goals → apply nothing
variance:    unchanged
```

The baseline is a league-average goalie because serving uses `goalie=None`. If the v3 `goalie=` argument is later wired to a real prior, the baseline must become that prior to avoid counting the goalie twice.

**Size of a swap between a team's two busiest goalies** at `k = 4,200`, in goals saved per 1,000 unblocked shots (posterior). Hand arithmetic from the q04 output, all 32 teams; the top ten are shown:

| Team | Better goalie (raw → post) | Worse goalie (raw → post) | Gap per 1,000 | Goals per game |
|---|---|---|---:|---:|
| STL | Hofer +13.5 → +2.65 | Binnington −25.6 → −2.28 | 4.93 | 0.18 |
| OTT | Ullmark +20.5 → +2.88 | Ersson −18.5 → −1.48 | 4.36 | 0.13 |
| DET | Tarasov +11.3 → +1.10 | Gibson −19.1 → −2.17 | 3.27 | 0.10 |
| SEA | Grubauer +8.3 → +1.18 | Daccord −15.9 → −2.05 | 3.23 | 0.13 |
| TOR | Stolarz +10.2 → +1.36 | Bobrovsky −12.8 → −1.86 | 3.22 | 0.11 |
| N.J | Hellebuyck +14.6 → +1.96 | Allen −13.0 → −1.25 | 3.21 | 0.10 |
| UTA | Vejmelka +2.4 → +0.38 | Cossa −26.4 → −2.45 | 2.83 | 0.09 |
| DAL | Oettinger +7.3 → +1.13 | Desmith −23.7 → −1.46 | 2.59 | 0.07 |
| CBJ | Talbot +12.9 → +1.72 | Greaves −5.8 → −0.78 | 2.50 | 0.09 |
| MIN | Wallstedt +10.3 → +1.93 | Gustavsson −12.4 → −0.40 | 2.33 | 0.07 |
| Median of 32 | | | **1.31** | **0.04** |

Goals per game uses each team's own even-strength shots against per game (St. Louis 36.8). Eleven teams have a gap under 0.9 per 1,000.

- **Typical swap: 0.04 goals. Upper quartile: about 0.08. Largest: 0.18.** That is 0.3 pp on the median NO 2+ points leg and 0.7 pp on a moneyline for the typical case.
- With CLA-010's `k = 1,500`, every figure is about 2.3 times larger. CLA-013 §0 estimated "about 0.1 goals". All three agree that a goalie swap is not a skater-leg signal.
- Toronto, Seattle, Detroit and New Jersey combine a top-quartile gap with a near-even split of minutes (busiest goalie at 0.46 to 0.53). They are the teams where confirmation carries the most information.

**Where it applies:** team totals and moneyline when those are served; as a logged, zero-weight diagnostic on skater points until job A (§9) says otherwise. **The placement gate stays as it is.**

## 5. Name and team crosswalk

### 5.1 What already exists [V]

The Matchup Engineer's CoS-100 build already maps this feed. Do not rebuild it.

- Files: `research/matchup_features/cos100_paid_feeds/normalized/2026-12-26/crosswalk_players_2026-12-26.csv` and `crosswalk_teams_2026-12-26.csv`, built by `build_crosswalks.py`.
- Evolving-Hockey rows: 836 (759 skater stints + 77 goalie stints), 824 distinct players, **all `mapped`**. `canonical_id` is the NHL `playerId`.
- Match methods, by row: `normalized_name` 816, `alias+normalized_name` 18, `normalized_name+position` 1, `alias+normalized_name+position` 1.
- Teams: 32 of 32. Four codes differ from NHL tricodes: `L.A → LAK`, `N.J → NJD`, `S.J → SJS`, `T.B → TBL`.
- The feed has no vendor player id. Every match is by name.

Rows I checked by hand: the two Vancouver players named Elias Pettersson map to different ids (`8480012` forward, `8483678` defence, split by position); `Daniil Tarasov (G) → 8480193`; `Michael Dipietro → 8480022 (Michael DiPietro)`; `Tim Stützle → 8482116`; Nico Daws and Dylan Larkin each map both stints to one id.

### 5.2 Name hazards seen in this snapshot [C]

| Hazard | Examples | Rule |
|---|---|---|
| Position suffix on namesakes | `Elias Pettersson (D)`, `Erik Gustafsson (D)`, `Daniil Tarasov (G)` | Strip the suffix into a position hint. It is never part of the name |
| Same normalised name on the same team | Elias Pettersson ×2, Vancouver | `(name, team)` is not a key. Position is required |
| Inconsistent capitalisation | `Michael Dipietro`, `Casey Desmith`, `Charle-Edouard D'astous`, `Matias MacCelli`, `Jackson Lacombe` | Compare lowercase only |
| Mixed diacritics | Four names keep accents (`Lafrenière`, `Brandsegg-Nygård`, `Stützle`, `Björck`); the rest are plain ASCII | NFKD-normalise and strip combining marks on both sides |
| Punctuation | `A.J. Greer`, `J.T. Miller`, `K'Andre Miller`, `Jack St. Ivany`, `Ryan Nugent-Hopkins` | Drop `.` and `'`; hyphen to space; collapse spaces |
| Team stints | 11 skaters and Nico Daws have two rows | One `canonical_id`, several rows. The feature key is `(canonical_id, vendor_team)` |

### 5.3 Checks to add [H]

"All mapped" is not "all verified" when the only key is a name. Add these to `test_crosswalks_asof.py`:

1. **Position agreement.** EH `Position` (C, L, R, D, G) must agree with the NHL roster position group (forward, defence, goalie) for every mapped row.
2. **Team agreement.** `team` must be a club the `canonical_id` has dressed for this season in `data/raw/nhl_box`.
3. **Uniqueness.** A `canonical_id` may repeat only across different `vendor_team` values.
4. **Games check.** EH `GP` for a stint must be within 1 of the box-score count for that player and team before `captured_at_utc`. This catches a namesake matched to the wrong person.
5. **New-name alarm.** Any vendor name absent from the previous snapshot is listed in the run log.

### 5.4 Other joins the provider needs

| From | To | Key |
|---|---|---|
| Near-tip goalie (`name`, team tricode; id is DailyFaceoff's) | EH goalie row | Normalised name + team → `canonical_name` in the crosswalk → `canonical_id`. Today's file has `Michael DiPietro`; EH has `Michael Dipietro` |
| NHL box score | EH | `playerId` only. `name.default` is abbreviated (`S. Colangelo`). Full names are in `data/raw/nhl_names.json` (796 entries) |
| Daily prediction payload (`data/predictions/nhl_<date>.json`) | EH | `athlete_id` (NHL id) = `canonical_id` |
| Forward-tracker leg (`player`, `team`, ESPN `game_id`) | EH | Through the prediction payload's `athlete_id`, not through the name |

A goalie named by DailyFaceoff who is missing from the feed (a call-up) gets `q = 0` and the flag `eh_goalie_missing = 1`.

## 6. As-of rules

### 6.1 Adopt the existing rule unchanged [V]

`as_of_join_helper.py` `asof_join(features, targets, decision_ts=None)` enforces, per target game:

```
as_of_date        <  target slate date (ET; games from 00:00 to 05:59 ET belong to the previous slate)
captured_at_utc   <  start_utc
captured_at_utc   <= decision_ts
latest eligible snapshot per (source, dataset); only mapping_status == "mapped"; no carry-forward of an entity from an older snapshot
```

- **First eligible slate for this snapshot: 2026-12-27.** The crosswalk rows carry `qualifies_for_target_date_ge = 2026-12-27`.
- The snapshot was captured at 09:25 PT on Dec 26, before that evening's seven games (starting at id `2026020601` in the near-tip file). The strict day rule still excludes them. Keep the strict rule. The cost is one game of staleness, which changes a 37-game season-to-date value by under 3% [C].

### 6.2 Rules specific to this feed [H]

| # | Rule | Reason |
|---|---|---|
| A1 | **Never join a snapshot to a game that started before `captured_at_utc`.** No backfill, no "as of season end" reuse inside the same season | Every column is season-to-date and includes the game being predicted |
| A2 | Freshness: `eh_team_games(T)` must equal the count of final games for T in the local box scores with `startTimeUTC < captured_at_utc`, or that count minus 1. Greater: reject the snapshot. Lower by 2 or more: set `eh_stale = 1` | Detects a vendor refresh that has not run, and a clock error. Today the league sum is 1,200 = 2 × 600, matching box id `…600` |
| A3 | Age cap: full weight to 3 days, linear to zero at 10 days [P]. Emit `eh_snapshot_age_days` | `asof_join` has no age limit |
| A4 | A player absent from the latest snapshot gets RAPM 0 and `eh_missing = 1` | RAPM omits skaters under about 50 even-strength minutes. Zero is the ridge prior |
| A5 | A player's team tonight comes from the roster at `decision_ts`, not from `vendor_team` | A player traded yesterday still sits under his old club in the feed |
| A6 | Never difference two snapshots of a RAPM or GAR column | The whole regression is re-estimated daily, so every player's value moves. Differencing `TOI` and `GP` is allowed and gives last-game minutes |
| A7 | Goalie status uses the near-tip record with the latest `snapshot_pt ≤ decision_ts`. Store that timestamp on the output row | A late flip after the decision must not leak |
| A8 | Verify each file's `sha256` against `manifest.json` before use | Append-only capture |
| A9 | Prior-season final tables (§9, job B) may be joined to any game of a later season | The season closed before those games |

## 7. Module skeleton [H, not executed]

Location: `research/matchup_features/eh_nhl/` (research tree, next to the CoS-100 code it depends on). Nothing in `models/` or `engine/` changes in this phase.

```
research/matchup_features/eh_nhl/
  __init__.py
  constants.py        # K_GOALIE=4200, SLOPE_CA_TO_FA=0.917, T_EV=49.6, FA60_LG is recomputed per snapshot
  loaders.py          # load_eh(as_of) via as_of_join_helper.load_normalized; sha256 and freshness checks
  team.py             # team_features(), lineup_delta()
  goalie.py           # goalie_features(), start_mix(), confirmation_adjust()
  skater.py           # skater_features(), stint merge
  legs.py             # goal_means(), leg_multipliers()
  shadow.py           # build_for_slate(date) -> research/matchup_features/eh_nhl/out/eh_nhl_<date>.json
  tests/              # or tests/test_eh_nhl_*.py (pytest; pytest.ini sets pythonpath = tests)
```

Normalised column names follow the rule in `build_crosswalks.py:63-66` with a `v_` prefix (`TOI_All → v_toi_all`, `xGF/60 → v_xgf_60`, `FA_EV → v_fa_ev`, `EVD_GAR → v_evd_gar`). I derived them from the rule and did not read the parquet. The loader must assert they exist.

```python
# research/matchup_features/eh_nhl/core_sketch.py  -- SKELETON, NOT RUN
from dataclasses import dataclass
import pandas as pd
from research.matchup_features.cos100_paid_feeds.as_of_join_helper import load_normalized

K_GOALIE, SLOPE_CA_TO_FA, T_EV, DEAD_BAND = 4200.0, 0.917, 49.6, 0.03
P_START = {"CONFIRMED": 0.99, "LIKELY": 0.90, "UNCONFIRMED": 0.70}      # [P]; job C calibrates

@dataclass(frozen=True)
class Snapshot:
    as_of_date: str
    captured_at_utc: pd.Timestamp
    gar: pd.DataFrame      # evolving_hockey__EH_gar_sk_stats_regular.parquet
    rapm: pd.DataFrame     # evolving_hockey__EH_rapm_sk_stats_ev_regular.parquet
    gl: pd.DataFrame       # evolving_hockey__EH_gar_gl_stats_regular.parquet

def load_eh(before_slate: str) -> Snapshot:
    """Latest partition with as_of_date < before_slate. Raises if sha256, widths or identities (§2.1) fail."""
    ...

def league_constants(s: Snapshot) -> dict:
    fa, toi = s.gl.v_fa_ev.sum(), s.gl.v_toi_ev.sum()
    w = s.rapm.v_toi / s.rapm.v_toi.sum()
    return dict(c_ev=s.gl.v_evd_gar.sum() / fa, fa60_lg=60 * fa / toi,
                rapm_mean={c: float((w * s.rapm[c]).sum()) for c in ("v_xgf_60", "v_xga_60", "v_cf_60", "v_ca_60")})

def team_features(s: Snapshot, k: dict) -> pd.DataFrame:
    """One row per team: eh_team_games, eh_fa60_ev_against, eh_fa60_sh_against (shrunk), eh_d_xgf, eh_d_xga, eh_d_cf, eh_d_ca, eh_pace."""
    ...

def lineup_delta(s: Snapshot, k: dict, team: str, expected_skaters: list[str]) -> dict:
    """Tonight minus season for the four RAPM sums. expected_skaters are canonical_ids on the roster at decision_ts.
    Shares: (v_toi / v_gp) renormalised to sum to 1; missing players contribute 0 (rule A4)."""
    ...

def goalie_features(s: Snapshot, k: dict) -> pd.DataFrame:
    g = s.gl.groupby("canonical_id").agg(fa=("v_fa_ev", "sum"), evd=("v_evd_gar", "sum"), toi=("v_toi_ev", "sum"))
    g["eh_q_ev_raw"] = g.evd / g.fa - k["c_ev"]
    g["eh_q_ev_post"] = g.eh_q_ev_raw * g.fa / (g.fa + K_GOALIE)
    g["eh_gsaa_ev"] = g.evd - k["c_ev"] * g.fa
    return g

def start_mix(team: str, near_tip_side: dict | None, goalies: pd.DataFrame, ev_share: pd.Series) -> dict:
    """{canonical_id: P(start)} summing to 1. Named goalie gets P_START[status]; the rest is spread by ev_share.
    UNKNOWN or no record: ev_share alone. Goalie not in the feed: key None, q = 0."""
    ...

def goal_means(team_a, team_b, tf, ld_a, ld_b, mix_b, goalies, k, xg60_lg, lam_en=0.0) -> dict:
    """§4.2. Returns lam_ev, lam_pp, lam, fa_ev, fa_pp and d_lam_goalie (0 inside the dead band)."""
    ...

def leg_multipliers(pred_payload: dict, slate_means: dict, gamma: float = 1.0) -> pd.DataFrame:
    """Per athlete_id and market: base mean from data/predictions/nhl_<date>.json, eh multiplier, adjusted mean.
    player_points: (lam_A / lam_bar_A) ** gamma.  player_shots_on_goal: lineup-delta ratio only."""
    ...

def build_for_slate(date: str, decision_ts: pd.Timestamp) -> dict:
    """Shadow output only. Every row carries as_of_date, captured_at_utc, near_tip_snapshot_pt, eh_snapshot_age_days,
    eh_stale, eh_missing, eh_goalie_missing. Never writes to data/predictions or any database."""
    ...
```

Integration order, each step gated on the one before:

| Step | Hook [V: exists] | Condition |
|---|---|---|
| 1. Shadow file | None. `shadow.py` writes its own JSON | Now |
| 2. Feature store | `engine/feature_store.py` `register_feature(name, func, available_at)`, with `available_at = captured_at_utc` | After the tests in §8 pass |
| 3. Goalie prior | The `goalie=` argument of `State.make` (`models/v2/nhl/v3_features.py`), today always `None` | Needs a v3 retrain and job A or B passing. Then switch the §4.4 baseline |
| 4. Matchup term | `engine/matchup_terms.py`. It fails closed unless exactly one term per league is live, and NHL already has `nhl_b2b_side` and `nhl_points_under_cal` | An EH term can only replace one of them. Not proposed |
| 5. Game lines | `context` argument of `models/gamelines_certified.py` `forecast()` | Only once an NHL cell is certified |

`engine/matchup/nhl_O2_features.py` already defines offline goalie and xG interaction names (`goalie_xg`, `goalie_workload`, `pk_efficiency`, `finishing_residual`) with no production hook. The EH provider should emit the same names where the meaning matches, so the two can be compared.

## 8. Tests

Target: `tests/test_eh_nhl_features.py` (pytest), with a fixture CSV holding only the rows quoted in this report. Golden values are from §2 to §4 [C].

| # | Test | Golden value |
|---|---|---|
| T1 | Row counts and widths | 759 × 18, 755 × 15, 77 × 16; `sha256` equals `manifest.json` |
| T2 | Column identities (§2.1) | Max error ≤ 0.0015 on RAPM, ≤ 0.011 on `C±/60`, ≤ 0.11 on GAR sums |
| T3 | RAPM sign | Ekblad `xG±/60 0.116 = 0.064 − (−0.052)` |
| T4 | League constants | `eh_c_ev = 234.5 / 39,718 = 0.005904`; `fa60_lg = 40.02`; team-games 1,200 |
| T5 | Team shots against | Carolina: `60 × 973 / 1,768.5 = 33.01` |
| T6 | RAPM validation | Across 32 teams, correlation of `eh_d_ca` with `eh_fa60_ev_against` ≥ 0.90 (today 0.936); slope within 0.917 ± 0.10 |
| T7 | RAPM centring | TOI-weighted league mean `xGF/60` is 0.0117 before centring; centred team sums average to 0 ± 0.01 |
| T8 | Goalie posterior | Hofer: `19.9/1,025 − 0.005904 = 0.013511`; `× 1,025/5,225 = 0.002650`. Binnington: `−0.025564 × 412/4,612 = −0.002284` |
| T9 | Goalie GSAA | Hofer `19.9 − 0.005904 × 1,025 = 13.85` |
| T10 | Swap size | St. Louis: `0.004934 × 36.85 = 0.182` goals |
| T11 | Start mix | Sums to 1; `CONFIRMED` gives 0.99 to the named goalie; unknown goalie gets `q = 0` and sets the flag |
| T12 | Dead band | `|Δλ| = 0.029` returns 0; 0.031 returns 0.031 |
| T13 | No double count | If the base model reports `goalie_known`, the baseline is that prior, not league average |
| T14 | Roles | The builder emits no `pp_unit` column. Lane Hutson has `PPO_GAR = 0` with 4.10 non-EV minutes per game, so `eh_pp_flag_weak` is false for a real power-play player |
| T15 | Stints | Dylan Larkin (`8477946`): Detroit and Montreal sums each use their own row; the player-level `xGF/60` is the TOI-weighted mean, about 0.035 |
| T16 | Team codes | `L.A → LAK`, `N.J → NJD`, `S.J → SJS`, `T.B → TBL`; the other 28 unchanged |
| T17 | Namesakes | `Elias Pettersson` (C) → `8480012`; `Elias Pettersson (D)` → `8483678` |
| T18 | Name normalisation | `Tim Stützle → tim stutzle`; `K'Andre Miller → kandre miller`; `Jack St. Ivany → jack st ivany`; DailyFaceoff `Michael DiPietro` matches EH `Michael Dipietro` |
| T19 | As-of | A target starting 2026-12-26T23:00Z is not joined; a 2026-12-27 slate target is; `decision_ts` before `captured_at_utc` is not |
| T20 | Freshness | `eh_team_games` above the box count raises; lower by 2 sets `eh_stale` |
| T21 | Poisson sensitivity | NO 2+ at λ 0.60: `P = 0.8781`, sensitivity 0.1976. NO 2+ at λ 0.45: `P = 0.9246`, sensitivity 0.129. Team total over 2.5 at λ 3.18: `P = 0.616`, sensitivity 0.669 |
| T22 | Crosswalk checks | The five checks in §5.3 |
| T23 | Shadow isolation | `build_for_slate` writes only under `research/matchup_features/eh_nhl/out/` |

## 9. Backtest job specs

### 9.1 What can and cannot be tested [C]

- **No historical backtest is possible from the current capture.** One season-to-date snapshot exists, and rule A1 bars it from every game before Dec 27.
- Remaining schedule: 1,312 − 600 = 712 games, or 1,424 team-games.
- **Forward test on skater ceiling legs is underpowered.** NO 2+ legs at p ≈ 0.878 have outcome SD 0.327. The tracker logs about 8 distinct NO 2+ tickers per team-game (1,756 over 110 games). With an intra-game correlation of 0.05 [P] the design effect is 1.35, so the effective sample over the whole remaining season is `1,424 × 8 / 1.35 ≈ 8,400`. The standard error of a per-SD probability effect is `0.327 / √8,400 = 0.0036`, so the smallest detectable effect (80% power, two-sided 5%) is **1.0 pp per SD**. §4.3 puts the largest driver at 1.1 pp before the model and market take their share. A window ending Feb 28 covers roughly 60% of those games [P] and raises the threshold to about 1.3 pp.
- Team totals: 1,424 observations at p ≈ 0.6 give a detectable effect of `2.8 × 0.49 / √1,424 = 3.6 pp` per SD. The feed's full effect is 3 to 4 pp, and the market already holds most of it.
- **The only design with usable power is prior-season features on later seasons** (rule A9). Two full seasons plus this one give about 6,400 team-games and a detectable effect of 1.7 pp per SD on team totals. It needs a one-off capture of prior-season tables (§10.1) and the box-score history that was moved to Drive (CLA-013 §1.2).

### 9.2 Job A (queue now): forward shadow audit

Queue item, in the `research/freebuff_runs/queue/queue.json` format:

```json
{"id": "FBQ-<next>", "priority": 3, "status": "queued", "pillar": "matchup_features", "domain": "nhl_paid_feed_evolving_hockey",
 "title": "Evolving-Hockey forward shadow: lineup-delta, goalie quality and confirmation terms vs v3 and market (NHL points/SOG)",
 "parent_studies": ["FBQ-127", "FBQ-207", "CLA-049"], "prompt_file": "research/freebuff_runs/queue/FBQ-<next>_nhl_eh_forward_shadow.txt",
 "output_report": "research/freebuff_runs/fbq<next>_nhl_eh_forward_shadow.md", "output_json": "research/freebuff_runs/fbq<next>_nhl_eh_forward_shadow.json",
 "source": "research/claude_architect/reports/cla-049_evolving_hockey_feed__nhl_xg__shot_quality__goal.md", "authored_by": "Claude Architect"}
```

Brief text (the five sections `validate_queue_brief.py` requires, plus the plan):

```
# FBQ-<next>: Evolving-Hockey forward shadow audit (NHL points and shots on goal)

## Objective / Hypothesis
- H1: multiplying the served v3 player_points mean by (lam_A / lam_bar_A), built from Evolving-Hockey team xG impacts,
  the lineup delta and the opposing goalie's shrunk quality (CLA-049 §4.2), lowers OOS log-loss against v3 alone.
- H2: the same adjusted probability beats the Kalshi mid on KXNHLPTS legs after exact fees.
- H3: the goalie-confirmation term alone (CLA-049 §4.4) lowers log-loss on games where the named starter is not the
  team's highest-minute goalie.
- Counter-hypothesis (prior from FBQ-127, FBQ-207, PPA-004): no improvement. Expected verdict: NO EDGE or INCONCLUSIVE.

## Data & Fixed Split
- Features: research/matchup_features/cos100_paid_feeds/normalized/<date>/evolving_hockey__*.parquet, joined with
  as_of_join_helper.asof_join (as_of_date < ET slate date; captured_at_utc < start_utc and <= decision_ts).
- Goalie status: research/nhl/near_tip/nhl_near_tip_<date>.json, latest snapshot_pt <= decision_ts.
- Base model: data/predictions/nhl_<date>.json (markets player_points, player_shots_on_goal; key athlete_id).
- Prices and outcomes: research/forward_tracker/log.jsonl joined by ticker to results.jsonl; research/model_continuous/quote_time_log.
- Fixed split: NO FITTING. All constants frozen at the CLA-049 values (k=4200, slope 0.917, gamma=1, P_START table,
  dead band 0.03). Evaluation window 2026-12-27 through 2027-02-28, declared before the first slate. One interim look
  on 2027-01-24 for data integrity only; no verdict before the end date.
- Minimum coverage: 25 slate dates with a valid snapshot (eh_stale = 0, age <= 3 days) and 3,000 settled legs.

## Concrete Research Plan
1. Build research/matchup_features/eh_nhl/ per CLA-049 §7 and pass tests T1-T23 before the first evaluated slate.
2. Write the shadow file each slate before the decision time. Never alter data/predictions or any live path.
3. Score three probabilities per leg: v3, v3+EH, market mid. Report log-loss and Brier differences with game- and
   date-clustered bootstrap 95% CIs, by threshold (1+, 2+, 3+) and side.
4. Report the calibration slope of realised outcomes on the EH log-multiplier (1.0 means gamma is right; 0 means no signal).
5. H3 subset: list every game where the starter differed from the highest-minute goalie, with d_lam_goalie and the result.
6. Report the per-SD effect with its standard error next to the CLA-049 §9.1 detectable effect (about 1.3 pp for this window).

## Output Artifacts
- Report, metrics JSON and script under research/freebuff_runs/fbq<next>_nhl_eh_forward_shadow.{md,json,py}
- OOS predictions (p_v3, p_v3_eh, p_market, outcome, date, gid, athlete_id, threshold, side, eh_log_mult, d_lam_goalie):
  research/freebuff_runs/fbq<next>_nhl_eh_forward_shadow_preds.csv
- Append a verified 5-line summary to research/freebuff_runs/MASTER_FINDINGS.md.

## Pass/Fail Gate
- Verdict: EDGE, DEPLOYABLE FIX, NO EDGE or INCONCLUSIVE.
- EDGE: log-loss better than both v3 and market, fee-adjusted ROI > 0 with game- and date-clustered 95% CI lower bounds > 0,
  Holm q <= 0.05 across H1-H3, at least 50 bets.
- DEPLOYABLE FIX: log-loss better than v3 with CI excluding 0 and calibration slope CI inside [0.5, 1.5], no ROI claim.
- NO EDGE: slope CI includes 0 and excludes 0.5.
- INCONCLUSIVE: anything else, or coverage below the minimum.

## Hard Limits
- Shadow only. Never place bets or call Kalshi order/RFQ endpoints. Never edit models/, engine/ or data/predictions.
- Never join a snapshot to a game that started before captured_at_utc. No refitting of constants inside the window.
- CoS-064 guardrails: real Kalshi asks only, exact fee ceil(7*p*(1-p))/100, spread <= 0.05, DNP excluded, ET slate dates.
- Never touch master.db, pm.db, snapshots.db or WAL/SHM files. Never print secrets. Local commits only; never git push.
```

### 9.3 Job B (queue after the historical capture): prior-season features

| Item | Specification |
|---|---|
| Hypothesis | Final season N−1 Evolving-Hockey team sums and goalie quality predict season N team goals and results beyond the closing line |
| Features | The same three exports, plus the goalie standard table, for 2023-24, 2024-25 and 2025-26. Rule A9 applies |
| Targets | Team goals, moneyline and totals for 2024-25, 2025-26 and 2026-27 to date. Closing prices from the sources used in CLA-043 |
| Folds | F1: constants from 2023-24 features on 2024-25 games. F2: add 2024-25 features, test 2025-26. F3: frozen, 2026-27 |
| Also estimates | Goalie `k` from the season-to-season correlation of `q_raw` (replaces the one-snapshot value in §3.2); `ρ`, `γ` and the 0.917 slope |
| Gate | House gate: EDGE needs both F1 and F2 better than market with clustered CI lower bounds above 0 |
| Blockers | Historical capture (§10.1 item 1); box-score history restored from Drive (CLA-013 §1.2) |

### 9.4 Job C (small): goalie confirmation

- Calibrate `P(start | status, minutes to puck drop)` from the pre-tip goalie archive written by `scripts/nhl_goalie_pretip.py` against the box-score `starter` flag. The archive is SQLite and must be read with `?mode=ro` by the job, not by this spec.
- Then run the price-reversion test already specified in CLA-013 §0 item 6, using `d_lam_goalie` from §4.4 as the predicted direction.
- Data note for that job: the `starter` flag is true for 936 goalies in 964 team-games in the local box files [C]. The 28 missing flags must be resolved from time on ice first.

## 10. Capture requests and tickets

### 10.1 Extra exports to capture [U for exact vendor table names]

| Priority | Export | Unlocks |
|---|---|---|
| 1 | The current three tables for seasons 2023-24, 2024-25, 2025-26 (one-off, final) | Job B, and a defensible goalie `k` |
| 2 | Goalie standard table with `GSAx`, shots, goals, expected goals and save-percentage columns | Real GSAx; replaces the `EVD_GAR` proxy and the 0.0059 offset |
| 3 | Team standard tables by strength (5v5, power play, penalty kill) | League and team xG levels; removes the dependency on own play-by-play for `xg60_lg` |
| 4 | Skater standard, individual (`iSF`, `iFF`, `ixG`, points by strength) and time on ice by strength | The individual xG and shot-rate items in the brief; true power-play minutes |
| 5 | RAPM power-play offence and penalty-kill defence | Special-teams impacts |
| 6 | Skater on-ice table (`CF%`, `xGF%`) | On-ice shares as levels |
| 7 | Line-combination export | Unit roles without NHL shift data |

Each new header must be registered in `research/matchup_features/cos100_paid_feeds/csv_schema.json` before the first capture.

### 10.2 Tickets

| # | Ticket | Size | Depends on |
|---|---|---|---|
| E1 | Add exports 1 to 3 of §10.1 to the Guardian capture routine | S | Subscription access |
| E2 | Build `research/matchup_features/eh_nhl/` (§7) with tests T1 to T23 | M | None |
| E3 | Add crosswalk checks §5.3 to `test_crosswalks_asof.py` | S | None |
| E4 | Add freshness (A2) and age (A3) columns to the EH loader | S | E2 |
| E5 | Queue job A (§9.2) | S | E2 |
| E6 | Queue job B after E1 and the Drive restore | M | E1, CLA-013 P0 |
| E7 | Queue job C | S | None |
| E8 | Correct the goalie `k` in the CLA-010 `k` table from 1,500 to 4,200, with the range 2,150 to 17,000 | S | None |
| E9 | Fix two stale lines in `SNAPSHOT_SCHEMA.md` (output path at line 19, `asof_join` location at line 149) | S | None |

## 11. Limits of this report

- One snapshot. Nothing here is a stability or predictive result. Every correlation in §2 is cross-sectional and within the feed.
- No model was fitted and no backtest ran. `ρ`, `γ`, the start-probability table, the age cap and the dead band are assumptions.
- Goalie `k` depends on a per-shot noise variance I could only bound (§3.2).
- League rates in §2.7 come from 482 of the 600 games.
- The Poisson sensitivities ignore over-dispersion. The served model uses a negative-binomial family, which lowers them slightly.
- Statements about other Evolving-Hockey tables are from memory. Exact export names must be checked on the site.
- Repo facts about serving, hooks and the forward tracker came from a read-only code survey. I re-read `as_of_join_helper.py`, `predict_daily.py`, the crosswalk CSV, the near-tip file and one queue brief myself. I also recounted the forward-tracker NHL legs. The remaining items (the hooks in `v3_features.py` and `gamelines_certified.py`, the absence of certified NHL game-line cells, and the placement-gate behaviour) were not re-checked.
- **No edge is claimed.**

## Appendix A. Commands

All statistics came from `jq` programs run inline on the raw CSVs and box-score JSON. `jq -f` and `--rawfile` were refused by the sandbox, so the programs were passed as arguments. They are saved in `CLA-049_scripts/COMMANDS.md`. `q01_profile.jq` is the file form of the first program; it needs `jq -f`, so it was not run as a file. The swap table in §4.4, the reliabilities in §3.1 and §2.6, the `k` table in §3.2 and all of §4.3 are hand arithmetic on those outputs.

| Step | Input | Output used in |
|---|---|---|
| q01 profile | Three CSVs | §1.1, §5.2 |
| q02 team aggregates | Three CSVs | §2.2, §2.5 |
| q03 skater roles and correlations | Skater GAR + RAPM | §2.3, §2.5 |
| q04 goalie quality | Goalie GAR | §3.2, §4.4 |
| q05 team validation | Three CSVs | §2.4, §2.6, §3.1 |
| q06 samples and RAPM spread by minutes | Skater GAR + RAPM | §2.3, §2.5, §4.3 |
| q07 identities | Three CSVs | §2.1, §3.2 |
| q08 league rates | `data/raw/nhl_box/*.json` | §2.7 |
| q09 logged NHL legs | `research/forward_tracker/log.jsonl` | §4.1, §9.1 |

