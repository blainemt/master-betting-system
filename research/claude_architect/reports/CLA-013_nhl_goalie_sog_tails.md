# CLA-013: NHL goalie confirmation, B2B fatigue and shot-volume tails

- **Author:** Claude Architect (Worker 3), 2026-12-26 PT. Audit and specification. No production file, database, daemon or git state was changed.
- **Labels:** **[V]** read in this repo; **[C]** computed by hand in this report; **[H]** design proposal; **[P]** assumed value; **[U]** not verified.
- **Not done:** Python execution and web search were both refused in this session, so no backtest ran, no parquet file was read, and no vendor page was checked. Every empirical number below comes from an existing repo artifact. `CLA-013_scripts/q00_inventory.py` was written but never run.

## 0. Verdict

1. **Fix the serving pipeline before any modelling work.** The served NHL prop model is not running on the data it was validated on. The evidence points to two stacked faults: split time-on-ice reports are not fetched, and the prior-season history was offloaded to Drive on Dec 1 (§1). Treat current NHL `model_p` as **uncertified**.
2. **The validated model is already well calibrated in the tail.** On the 2025-26 holdout, the under-side error at 80–99% is under 1 pp (§4.2). That result does not carry over to what is served today.
3. **Goalie swaps are too small to matter for skater legs.** A starter-to-backup swap is worth about 0.1 goals, which is about 0.5–1 pp on a skater points leg **[C]**, less than fee plus half-spread.
4. **The served model has no opposing-goalie input at all** (§1.4). Confirmation status changes nothing in today's probabilities.
5. **Zero inflation is not the missing piece.** Prior hurdle and heterogeneous-dispersion tests found nothing (§3). Exposure (ice time) and the mean matter more than the count family.
6. **The one open goalie question is price behaviour, not outcomes.** Whether the market over-moves on confirmation can be tested with about 70–200 events using price reversion. An outcome-based test would need about 12,500 games **[C]**.
7. **Several requested legs barely exist.** Kalshi had no NHL shots series on Dec 23, and standard Dabble legs break even near 55%, not 80–93% (§2).
8. **Nothing here is an edge claim.**

---

## 1. Serving defects (P0)

### 1.1 What is on disk [V]

| Item | Trained and validated on | Available to the daily build today |
|---|---|---|
| Games | 4,076 (2023-24 to early 2026-27), `models/v2/nhl/results_v2.json` | 482 in `data/raw/nhl_box` (`2026020119`–`…600`); the 39 in `nhl_v2/box` fall inside that range |
| Skater-games | 146,714 | about 2026-27 only, from game 119 on |
| PP/ES/SH time-on-ice | coverage 1.0 | 39 `new_timeonice_*` files (`…178`–`…216`); no season report files |

`core.load()` reads only `data/raw/nhl_box` and `data/raw/nhl_v2/{box,complete_stats}` (`models/v2/nhl/core.py:33-42`).

### 1.2 Cause A: history offloaded (Dec 1)

- `research/backup_bot/BACKUP_LOG.md:77` records the `offload_20261201T1404` pack removing **`nhl_v2` 5,740 files (242 MB)** and **`nhl_box` 119 files**. **[V]**
- `research/ops/DRIVE_OFFLOAD.md:69-71` lists `nhl_v2` as an active tree that is never offloaded. **[V]**
- The fallback ("incumbent") distributions saved beside each forecast show a step at that date. Share with mean below 0.1, counted from `data/predictions/nhl_*.json` **[V counts, C ratios]**:

| Slate file | 11-29 | 11-30 | **12-01** | 12-02 | 12-03 | 12-10 | 12-26 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Near-zero / total | 53/180 | 175/560 | **562/814** | 234/288 | 818/1090 | 870/1008 | 924/982 |
| Share | 29% | 31% | **69%** | 81% | 75% | 86% | 94% |

The 12-01 file was generated at 2026-12-02 04:04 UTC, after the offload.

### 1.3 Cause B: split reports never fetched

`models/v2/nhl/predict_daily.py:23-26` downloads the time-on-ice and summary reports only when `data/raw/nhl_box/{gid}.json` is **absent**. Other jobs write that box file, so the reports are skipped. `latest_game_date()` then moves the cursor past those games, so they are never retried. **[V code; causal link inferred]**

Consequence: on Dec 26, **966 of 982** forecast rows carry `split_toi_fallback_used: true` (also noted in `research/nhl/daily_audit_2026-12-26.md:9`). Power-play role features are imputed from fixed shares.

### 1.4 Related facts

- **Kill switch is hazardous.** `NHL_SPLIT_TOI_FALLBACK=0` makes `models/nhl_split_toi.py:18-28` serve the incumbent distributions. On Dec 26, 924 of 982 have a mean below 0.1, so "under" probabilities would be near 100%. **Do not use this switch until §9 C13-01 to 03 are done.**
- **No goalie input.** The served artifact is chosen under `p0_notes`, and `p0_features` omits `goalie_prior_sv` and `goalie_known` (`results.json:2778-2889`). Opponent goaltending enters only through `opp_sv`, a 20-game team save rate that mixes goalie and defence. **[V]**
- **The goalie inputs did not help anyway.** Cross-validated log loss with them (v3) and without (p0 refit): SOG 0.501256 vs 0.501254; points 0.474622 vs 0.474594. This is not a clean ablation, because the dispersion fit also changed, but it used the *actual* starter and still showed no gain. **[V]**

### 1.5 Scope of the claim

Observed: the files on disk today, the offload log, the code path, and the step at Dec 1. **Not verified:** that each build since Dec 1 read exactly this history (no replay was possible), or how far any single probability moved. The directory could have been partly restored and removed again, although `nhl_v2/box` has not changed since Dec 15.

A lead worth testing: the SOG under-1.5 drift in `daily_audit_2026-12-26.md:96-101` is +0.14 pts in discovery (Oct 21–Nov 30), then −4.01 (Dec 1–16) and −5.87 (forward). The first break is Dec 1. The audit attributes it to Dec 9. A replay settles this (§9 C13-04).

The same pack also removed `nfl_v4`, `grading` and `lineups` files (`BACKUP_LOG.md:77`). Their consumers should be checked the same way. **[H]**

---

## 2. Which 80–93% NHL legs exist

| Venue / market | Status | Note |
|---|---|---|
| Kalshi `KXNHLPTS` NO | Exists, main liquid prop | Median volume 357, 9% zero (`cos058:115`) |
| Kalshi `KXNHLAST` NO, `KXNHLGOAL` NO | Exists; current goal availability unverified | `cos058:107-108` |
| Kalshi `KXNHLSOG` | **404 on Dec 23** (`cos058:109`); zero quotes in the Dec store (FBQ-675) | `recorder/kalshi_alt.py:14` and `forward_tracker/logger.py:25` still list it. Re-check |
| Kalshi `KXNHLSPREAD` / `TOTAL` alt rungs | Exists | Spread NO was the worst pocket (24% busts in 45 legs, `cos065`) |
| Dabble standard legs | Break-even 0.53–0.58 **[C]** from `data/dabble_payouts.json` | Model `cal_p ≥ 0.80` on 27 of 11,409 rows (`cos065`) |
| Sportsbook SOG alternates | Being harvested | Useful as a tail benchmark, not a Kalshi price |

So the shot-volume tail work serves sportsbook benchmarking, same-game simulation and any future Kalshi shots series. The Kalshi money question today is **points, assists, goals NO and game rungs**.

**Hurdle.** At price 0.88 the centicent fee is 0.0074 (0.07·P·(1−P); CLA-006 §7). NHL NO at 75–90c returned −1.35% [−3.1, +0.3] over 3,020 sides (`NEGATIVE_RESULTS.md:3591`). A feature must isolate about +2 pp.

---

## 3. What is already settled

Do not rebuild these.

| Idea | Result | Source |
|---|---|---|
| Gradient boosting over GLM for SOG/points | No material gain | `NEGATIVE_RESULTS.md:15` |
| NB2 with dispersion driven by TOI / PP TOI | NO EDGE; no better than constant α; both worse than market | FBQ-126 |
| Hurdle / ZINB for points | NO EDGE; hurdle log loss worse than fair, CI spans 0 | FBQ-603 |
| 5v5 + PP1 hurdle-Poisson convolution | NO EDGE; loses to closing price | FBQ-675 |
| Corsi/xGF proxy with cold shooting% | NO EDGE | FBQ-495 |
| Confirmed or backup goalie on totals/spreads | NO EDGE | FBQ-496, FBQ-346 |
| Backup goalie on props | NO EDGE | FBQ-178, R21-03 (`NEGATIVE_RESULTS.md:3574`) |
| Confirmed-starter quality on skater points | Real in box scores (−4.2% per +1pp sv%), fails full-season WF, null vs Kalshi | `NEGATIVE_RESULTS.md:3603` |
| Road B2B / 3-in-4; goalie workload | NO EDGE | FBQ-497, FBQ-690 |
| Tempo × backup × fatigue composite | NO EDGE | FBQ-528 |
| DFO PP1 flag, line promotion, projected backup at about 2 PM | NOT_GO; do not retest on that data | `NEGATIVE_RESULTS.md:3561-3579` |

**Effect sizes on record** (`cos058` §1.1, 2024-25 to Dec 16 2026) **[V]**:

- Opponent goals when facing a regular backup: +0.071 [+0.002, +0.144].
- Skater points per game against a regular backup: +0.003 [−0.035, +0.042].
- Win rate: about 2–3 pp.

**One live lead.** Own-team B2B *overs* fell 8.3 pts short [−15.6, −1.1] (421 rows, 29 games), with no bias on unders (`b2b_goalie_test_2026-12-08.json`). It is one short window among many slices, and adding a B2B side term did not improve Brier (+0.00041 [−0.00023, +0.00109]). Preregister it for forward testing only (§8).

---

## 4. Skater count distributions

### 4.1 What is served [V + C]

Backed out of the Dec 26 payload:

| Stat | Family | Check |
|---|---|---|
| SOG | NB2, `Var = μ + 0.0632·μ²` | Cirelli μ=1.2767, sd=1.1746 gives α=0.0632 and reproduces P0=0.2930. Jones, Doan and Matthews agree |
| Points | Poisson | Cirelli sd² = 0.497229 = μ |

### 4.2 Holdout calibration of the validated model [V]

2025-26, 47,230 skater-games, `results.json` (SOG lines 1.5/2.5/3.5 plus a pseudo line; points 0.5/1.5 plus pseudo). Under-side values are complements of the over bins.

| Stat | Over bin | Under p (model) | Under hit | Gap | n |
|---|---|---:|---:|---:|---:|
| SOG | 0.0–0.1 | 95.4% | 95.1% | −0.25 pp | 44,919 |
| SOG | 0.1–0.2 | 85.1% | 84.6% | −0.5 pp | 28,414 |
| SOG | 0.8–0.9 (over) | 82.9% over | 83.7% | +0.8 pp | 828 |
| SOG | 0.9–1.0 (over) | 91.0% over | 85.2% | −5.9 pp | 27 (too few) |
| Points | 0.0–0.1 | 95.9% | 95.6% | −0.25 pp | 32,832 |
| Points | 0.1–0.2 | 84.4% | 83.7% | −0.7 pp | 29,177 |

Limits: lines and rows are pooled, rows are not independent, the holdout was examined before, and there is no role or line split.

**Live 2026-27 looks worse.** Points NO rows at p≥0.80 (`cos065_nhl_fattail_spec.md` §1, 12,733 rows) busted 11.1% against 9.5% implied: about −1.6 pp overall and −3.0 pp on the 1+ line. This window overlaps both faults in §1.

### 4.3 How much the family matters [C]

| Player μ (SOG) | Leg | NB α=0.063 | Poisson | NB − Poisson |
|---|---|---:|---:|---:|
| 1.28 | under 2.5 | 85.6% | 86.2% | −0.6 pp |
| 2.05 | under 3.5 | 83.8% | 84.9% | −1.0 pp |
| 2.05 | under 4.5 | 93.2% | 94.3% | −1.1 pp |
| 2.84 | under 4.5 | 82.7% | 84.1% | −1.4 pp |
| 2.84 | under 5.5 | 91.5% | 93.1% | −1.6 pp |

At μ=2.05, under 3.5, a **10% error in the mean moves the leg about 3.5 pp**. Order of work: exposure and mean first, dispersion second, zero inflation last.

### 4.4 Model specification [H]

```
T_i      ~ (1−π_i)·Normal⁺(τ_i, s_i²)  +  π_i·ShortNight      # ice time; π = early-exit / benching risk
S_i | T_i ~ NB2( mean = r_i·T_i·m_opp·m_state ,  α_role )      # SOG
log r_i  = EB rate (half-life chosen in WF, shrunk to position prior)
m_opp    = (opp unblocked-attempts-against/60 ÷ league)^β1     # skater venue and rest terms optional
m_state  = E over simulated score states (trailing teams shoot more)
p_under(L) = Σ_T P(T) · F_NB(⌊L⌋ ; μ(T), α_role)
```

- **Split exposure** into ES and PP once §1 is fixed; each with its own rate.
- **α_role:** at most three groups (D, middle six, top six/PP1). FBQ-126 shows richer α does not pay.
- **Zero handling:** a scratched player settles at last fair price on Kalshi, not as zero (`cos058` §2.2). Never model DNP as a zero. In-game exits belong in the `ShortNight` component. Add an explicit zero mass only if zero-bin reliability fails after the mixture. FBQ-675 found SOG zeros already matched (0.240 observed, 0.242 model).
- **Points:** keep Poisson marginals. Use team goals × on-ice share (thinning) for *joint* simulation only; as a marginal model it was NO EDGE (FBQ-091).
- **Do not** widen all tails globally. §4.2 shows the validated marginals are close already.

### 4.5 Using Odds API ladders

- Where a two-sided sharp main line exists at decision time, **solve μ from the price** and let the model supply only α and the exposure mixture (CLA-006 §6.2).
- Alternate rungs are often one-sided. Do not proportionally de-vig them. Compare them to the model on log loss with the hold stated, or fit hold as a function of price on two-sided main lines. **[H]**

---

## 5. Team process: xGF/xGA and GSAx

### 5.1 Data

| Source | State | Use |
|---|---|---|
| Evolving-Hockey | No files found in the searched folders; export terms, history and revision policy **[U]** | Forward daily snapshots with model version, only if terms allow. Cross-check, never a backfill |
| MoneyPuck shot files | HEAD 200 verified Dec 23 (`cos061:40`) | Rebuild lagged xG from shot rows. Season-summary files are season-to-date, so not point-in-time. xG model revisions still carry over |
| NHL PBP | Coordinates and shot types present (`cos061:46`) | Own frozen xG fit, preferred for any historical claim |

No result may depend on season-to-date Evolving-Hockey tables applied to past games.

### 5.2 Goalie posterior [H]

```
g_raw_j = (xG_faced − goals) / shots_faced             # strictly earlier games; empty net excluded
g_j     = n_j/(n_j + n0) · g_raw_j  + n0/(n_j + n0) · prior_j
Var_j   = σ²_shot / (n_j + n0)
n0      = σ²_shot / τ²_talent  ≈ 0.09 / 0.006² ≈ 2,500 shots      # τ is [P]; fit it in WF
```

Sanity check **[C, P inputs]**: raw ±0.006 for a starter with 1,800 shots and a backup with 500 shrinks to a gap of about 0.0035 per shot, or about 0.10 goals on 28 shots. That matches the measured +0.07 to +0.1.

### 5.3 Game model

```
log λ_h = c + a·log xGF60_h(5v5, score-adj) + b·log xGA60_a(5v5, score-adj)
            + special-teams term + rest/B2B terms − k·g_j(a)·E[shots]
goals    = bivariate Poisson in regulation, then OT/SO rule, then separate empty-net hazard
starter  = Σ_j π_j · model(goalie j)        before confirmation;  one-hot after
```

Draw `g_j ~ Normal(g_j, Var_j)` per simulation so goalie uncertainty widens the rungs. Where a sharp total and moneyline exist, anchor λ to them and use the features only for rung shape and the confirmation delta. Closing prices beat every in-repo standalone NHL game model (FBQ-126, `nhl_factors/RESULTS.md`).

### 5.4 Size of a goalie swap on skater legs [C]

A 0.1-goal rise on about 3 goals is about +3% on scoring rates.

| Leg | Before | After | Change |
|---|---:|---:|---:|
| Points 1+ NO, μ=0.43 | 65.1% | 64.2% | −0.8 pp |
| Points 2+ NO, μ=0.497 | 91.1% | 90.6% | −0.45 pp |

Shots are not scaled by opposing save skill.

---

## 6. Market over-reaction versus defensive masking

### 6.1 Definitions [H]

- **Surprise.** A confirmation carries information only beyond what was expected. Let `π_b` be the pregame probability the backup starts (fit from rest days, B2B, recent start share). Then `surprise = 1{backup} − π_b`. On the second night of a B2B `π_b` is high, so "backup confirmed" is mostly old news.
- **Fair move.** `Δp_fair = surprise × (p_backup − p_starter)` from §5.3.
- **Over-reaction ratio.** `ORR = Δp_market / Δp_fair`, reported only where |Δp_fair| ≥ 1 pp to avoid dividing by noise.
- **Masking.** Raw save % splits as `GSAx per shot + (expected save % of shots faced − league)`. The second part belongs to the defence. Both goalies on a team share much of it, so it largely cancels in a same-team swap, although schedule and B2B mix do not. It does **not** cancel across opponents, which is where the served `opp_sv` feature mixes the two.

### 6.2 Tests

| ID | Question | Design | Data |
|---|---|---|---|
| O1 | Does the price reverse after confirmation? | Regress `p_close − p_post` on `p_post − p_pre`. Negative slope means over-reaction | Forward: sidecar `t_confirm` plus Kalshi 1-min candles; targeted 5-min Odds API pulls |
| O2 | Does the move follow raw SV% instead of posterior GSAx? | Regress `p_post − p_pre` on Δraw SV%, Δg_j, surprise | Same events |
| O3 | Is open→close drift on backup games biased? | Regress `y − p_close` on `(logit p_close − logit p_open) × backup` | Phase 2 open and close snapshots, 2024-26 |
| M1 | Does separating xSv from GSAx improve on `opp_sv`? | WF ablation on goals, then skater legs | PBP rebuild |

O3 is leak-free as a test of the closing price, because the starter is public by T−1 min. It cannot time the reaction, and the whole open→close drift includes other news.

### 6.3 Power [C, P inputs]

| Test | Assumptions | Needed |
|---|---|---|
| O1 price slope −0.2 | residual sd 1.5 pp, event-move sd 2.5 pp | about 71 events; plan 200 for clustering |
| Outcome slope −0.5 (O3-type) | p≈0.5, sd of logit move 0.10 | about 12,500 games. **Underpowered**; report the CI only |
| Calibration error 1 pp at p=0.88 | independent legs | about 8,300 (2 pp: 2,100) |

### 6.4 Capture constraints [V]

- DFO exposes only `NewsCreatedAt`. Use it as confirmation time only when status is Confirmed and it precedes our fetch; otherwise use our first observation (`cos058:34-37`).
- Observed confirmations were mostly T−400 to T−500 min; two late flips were near T−57 and T−70.
- Sidecar files exist from Dec 16, and not for every slate. The 1-minute lag study was **not run** (`cos058` §2.3).
- Kalshi goalie-save props settle scalar if the goalie does not play.

### 6.5 Decision rule

Proceed only if O1's slope is below 0 with a 95% date-clustered interval excluding 0 **and** the mean reversal at executable asks exceeds fee plus half-spread. Kill if the upper bound of the reversal is under 0.5c. A skater-leg trade on goalie news needs the market to move about 2 pp or more when fair moves about 0.5 pp.

---

## 7. Odds API history

**Coverage as of 12:41 PT** (`manifest.json`, `harvest.log`) **[V]**:

| Set | State |
|---|---|
| NHL Dec 15–26, 65 events | Game snapshots done; 58,013 close rows and 8,267 open rows |
| NHL 2024-25 to Dec 14: game lines open and close (us+eu), alt close | Planned (phase 2), not yet started |
| NHL 2025-26 onward: prop ladders at close, incl. `player_shots_on_goal_alternate` | Planned (phase 3) |
| 2024-25 prop ladders | Not planned |
| `data/odds_hist.db` | 389 NHL events, points and SOG, US books only (PLAN.md; not opened) |

Row contents, books present and Pinnacle prop coverage were **not** inspected.

**Extra pulls for O1 [H]:** featured lines at confirmation −5, +5 and +30 min. At 60 credits per snapshot call and about 1,100 calls a season, that is roughly 65k credits **[C]**. Historical confirmation times do not exist before the sidecar, so this is forward-first.

---

## 8. Walk-forward protocol

**Precondition:** history restored and a replay matching the validated build (§9 C13-01 to 04). No modelling result counts before that.

| Fold | Train | Test | Standing |
|---|---|---|---|
| F1 | 2023-24 | 2024-25 | Development |
| F2 | 2023-25 | 2025-26 | Previously examined; not blind |
| F3 | 2023-26 | 2026-27 through Dec 26 | Exposed; screening only |
| F4 | frozen at prereg | slates after the prereg commit | **Only confirmatory set** |

**Arms:** A0 market (Kalshi mid, or sharp close historically); A1 validated model as built; A2 A1 plus exposure mixture and α_role; A3 A2 plus xSv/GSAx split; A4 market-anchored mean with model dispersion.

**Point-in-time rules**

- `available_ts ≤ decision_ts` for every feature, using our receipt time (CLA-006 §4). Join on `gameId`.
- Starter identity from box scores is retrospective. Use `π_j` or a timestamped confirmation.
- Lineups, referees and PP units without a publication time are excluded, not assumed.
- xG and GSAx fits use earlier seasons only and carry a version.
- Scalar legs keep their settlement value in P&L.

**Endpoints, in order:** count log score; log loss and Brier by stat × side × line; reliability in 0.75–0.95; comparison with A0; ROI at executable ask plus exact fee.

**Inference:** game-clustered and date-clustered bootstrap, 2,000 draws, seeded; both must exclude 0. BH q=0.10 per family, one confirmatory look. Excluded: 2026-11-28/29, as in prior studies.

| Gate | Pass condition | On failure |
|---|---|---|
| G0 integrity | ≥99% of expected games; split coverage ≥98%; no near-zero means for regulars | Abstain |
| G1 replay | Restored build matches validated holdout log loss within 0.001 | Find the difference |
| G2 model | A2/A3 beats A1, CI excluding 0, on F1 and F2; tail gap within 1 pp | Drop the term |
| G3 market | Beats A0 on F4, ≥100 games and ≥14 dates | Display and risk use only |
| G4 money | ROI after fee above 0, CI excluding 0 | No promotion |

**Preregister on F4 now:** (H1) own-team B2B skater overs under-hit; (H2) O1 over-reaction; (H3) SOG under-1.5 drift disappears after restore. Five teams (BOS, CBJ, MTL, NJD, NYI) are on a second night Dec 27, so capture should start at once.

---

## 9. Freebuff implementation plan

IDs are provisional. C13-01 to 03 touch production data or code, so **the owner must approve them**.

| Pri | ID | Task | Acceptance test |
|---|---|---|---|
| P0 | C13-00 | Flag today's NHL forecasts as uncertified for placement | Note visible to placer and lists; no new NHL exposure justified by `model_p` alone |
| P0 | C13-01 | Restore `nhl_v2` and `nhl_box` from the `offload_20261201T1404` misc packs | Verify part sha256 against `BACKUP_LOG.md:74-75`; extract into an empty directory; copy only those two trees without overwriting newer files |
| P0 | C13-02 | Exclude `nhl_v2`, `nhl_box` from offload (match the documented rule) | Dry-run selection lists no file in either tree |
| P0 | C13-03 | Fetch reports by **missing report file**, not missing box; backfill all gaps | Fixture: box present, report absent → report fetched. Every completed 2026-27 game has both |
| P0 | C13-04 | Replay Dec 1–26 into a scratch directory, never `data/predictions/` | Table of Δp by leg for legs actually placed; drift check H3 |
| P0 | C13-05 | Fail-closed guard in the daily build; write `history_games` and `split_coverage` into the payload | Truncated fixture history → nonzero exit, no file written |
| P1 | C13-06 | Re-certify tail bins by stat × side × line × role | Wilson lower bound ≥ claimed p − 2 pp (MODEL_BLUEPRINT Layer 3) |
| P1 | C13-07 | Confirmation and price capture: sidecar on every slate plus 1-min candles | Each event has `t_confirm`, pre and post quotes; missing is recorded as missing |
| P2 | C13-08 | Frozen own-PBP xG; `xGA/60`, `xSv`, GSAx posterior | Perturbing same-day events leaves features unchanged |
| P2 | C13-09 | Exposure mixture and α_role (A2) | G2; baseline must first reproduce α≈0.063 |
| P3 | C13-10 | Start-probability model `π_b`; run O1, O2, O3 | Prereg hash precedes scoring; placebo times null |
| P3 | C13-11 | Game simulator (A3/A4) | Rung probabilities monotone; anchored main line reproduced within 0.5 pp |

**Order:** 00 → 01/02/03 → 04/05 → 06. Start 07 in parallel, since unrecorded confirmations cannot be recovered.

**Guard sketch** (for C13-05):

```python
games, stats, _ = core.load()
prior = [g for g in games if str(g["id"])[:4] < season]
if len(prior) < 3900:                      # three full seasons = 3,936
    raise SystemExit(f"NHL history truncated: {len(prior)} prior-season games")
skaters = [(g["id"], p["playerId"]) for g in games
           for side in ("awayTeam", "homeTeam")
           for grp in ("forwards", "defense")
           for p in g["playerByGameStats"][side].get(grp, [])
           if core.v1.toi_min(p.get("toi", "0:00")) > 0]
coverage = sum(k in stats for k in skaters) / max(len(skaters), 1)
if coverage < 0.98:
    raise SystemExit(f"NHL split-TOI coverage {coverage:.3f}")
```

New research code belongs in `research/nhl_engine/`, with Parquet and in-memory DuckDB, no database files.

---

## 10. Open items

- Size of the probability error from §1 (needs the C13-04 replay).
- Whether other sports' builds lost inputs in the same offload.
- `KXNHLSOG` existence: the Dec 23 check says no; two code lists include it.
- Contents and book coverage of the harvested parquet.
- Evolving-Hockey fields, export terms and revision policy.
- `τ_talent`, residual sd and event-move sd used in §5.2 and §6.3 are assumptions.
- Legs already filled today were priced by the degraded build. This report does not show they are bad, only that their model probability has weaker support than stated. Any hold or exit decision is the owner's.
