# CLA-800: Implementation prototype, follow-through on CLA-768 (live and sharp-market integration of CLA-734, sharp-book gates on booster legs), pass 3: the translator refit stage T800

**Worker:** Claude Architect, Worker 3. **Run:** 2026-12-28, 11:27 to about 12:05 PT. **Mode:** research, spec and prototype only. I placed no bets, sent or accepted no RFQs, touched no Dabble slip, edited no production code, restarted nothing, opened no SQLite database, made no network call, and changed no git state.
**Parent:** CLA-768 (`cla-768_live_and_sharp_market_integration_follow_through_on_report_c.md`). CLA-768 found one actionable defect: production's book-to-probability translator uses fixed SDs that mis-state NBA team-total and spread legs by about 3 pp. It proposed `sharp_p_fit` (D1) but approximated production's formulas and covered NBA only. **This pass builds that stage (T800), tests it against an exact replica of production, extends the test to NFL, and checks it on seven of today's live pools.** CLA-768's G768 gate, steam, book-vs-ask and stage-L results are not repeated.
**Holdout:** NBA outcomes are from games on or before **Dec 25**. NFL outcomes are from games before **Dec 27**: the nflverse file already holds Dec 27 results, and I excluded them. The Dec 27–28 pools were read for quotes only. They hold no results.
**Runner note:** `python3` needed approval and was not used. Every number comes from inline `jq`. The Python port and its tests are written but **not executed**. Files are in `research/claude_architect/reports/CLA-800_scripts/` (see its `README.md`).
**Personas:** Devon builds (§5–§7, §11), Maya red-teams (§9), Sora explores (§10).

---

## 0. Verdict

**SHADOW. T800 is ready to run beside the pool build for NBA. It should not be applied to NFL, and it cannot yet be applied to NHL, NCAAF or MLB. Nothing is promoted.**

1. **The NBA defect is real when production's formulas are reproduced exactly.** CLA-768 used the spread as a proxy for production's moneyline path. Here I rebuilt production line for line (moneyline → margin with SD 12; derived team total with the moneyline share heuristic; normal shift for totals) on 134 Dec 1–25 games. I scored every integer strike priced 85–97%, with game-clustered SEs.

   | Leg type | Strike-legs | Production gap (SE) | Walk-forward refit gap (SE) |
   |---|---|---|---|
   | Spread NO | 2,710 | **−1.8 (1.5)** | +1.1 (1.2) |
   | Team total YES | 2,876 | **+3.2 (1.0)** | +1.7 (1.2) |
   | Team total NO | 2,874 | **+2.6 (1.2)** | +1.0 (1.4) |
   | Game total NO | 2,019 | +1.5 (1.7) | +0.7 (1.9) |

   Gap = hit rate − model p, in pp.

2. **The fitted NBA SDs are stable under a strict walk-forward.** Refit at each December cutoff using only earlier games:
   - margin SD **14.0–14.75** (production 12.0);
   - team-total SD **11.5–11.75** (production 12.73);
   - total SD **17.0–17.5** (production 18.0).

   On a common leg set, the refit improves log loss on team totals: YES 0.2060 → 0.1991, NO 0.2221 → 0.2179. Spreads come out even.

3. **Live pools agree, with no outcomes needed.** T800 ran on seven pools from Dec 27 23:50 to Dec 28 11:21 PT. In every one, the refit moves `sharp_p` onto the Kalshi mid:
   - NBA derived team totals: production −1.7c to −2.7c against the mid; refit −0.7c to +0.2c.
   - NBA moneyline-margin spreads: production +1.4c to +1.6c; refit −0.4c to −0.0c.

   The mid is the best single leg probability we have (CLA-284, CLA-643, CLA-768 §3.1). A translator that lands on it is the calibrated one.

4. **NFL fails the same refit.** Expanding season fits (test seasons 2023–2026, 1,085 games) give:
   - margin SD 12.4–12.6 (production 13.5);
   - team-total SD 9.15 (production 9.55);
   - total SD 13.6–13.8 (production 13.5).

   Common-set Brier does not move on any type. Team-total YES is under-priced by **+2.4 pp (SE 0.4)** under production and still by +1.7 pp after the refit, with the same sign in all four seasons. Team-total NO is not under-priced. **That asymmetry is distribution shape (football scores are lumpy and skewed), not SD.** T800 v1 therefore keeps production SDs for NFL. NFL team-total YES is logged as a known conservative bias: legs get dropped, never over-trusted.

5. **The bias reaches selection today.**
   - `best_p` equals `sharp_p` on all 14 NBA team legs in the 11:21 pool.
   - The conviction-rung builder `research/live_snipe/dec28_conv/build_rungs.py:24` admits team boosters on `best_p − ask ≥ +0.015`. Two NBA spread NO legs, BOS 36 and PHX 34, clear that bar only because of the translator: +1.7c and +2.2c under production, −0.6c and −0.4c after the refit. None of the 14 clears it after the refit.
   - Those legs sit above that builder's 0.885 ask ceiling today, so they were not used. Any rung builder or `--min-best-p` floor (`prewarm_pool.py:1184`) that reads `best_p` inherits the error.
6. **The translator also runs on in-play legs.**
   - At 11:21, 8 legs (NCAAF ARMY–VT, NHL VGK–MIN) are `phase: live` but carry `sharp_p` from the full-game SD model applied to in-play odds.
   - That is invalid by construction: the remaining-game SD is smaller.
   - T800 marks them `INPLAY_INVALID`. G768 already blocks in-play boosters (CLA-768 §3.7).

**Dollars.** T800 does not change the multiplier a ticket can reach, because the ladder probability stays the Kalshi mid (CLA-768 §4). It does change which legs a `best_p`-based filter admits.
- Example: a $2.50, 5-leg NBA booster set built on two spurious "+2c edge" spread legs carries about 4c of phantom edge.
- At fair pricing, the ticket's displayed clean probability is overstated by a factor of about (0.98/0.96)² ≈ 1.04.
- So about $0.10 of the $2.50 stake rests on a translator artefact rather than on the market.

---

## 1. What this pass adds

| Open item from CLA-768 | Test here | Section |
|---|---|---|
| §9.5: the production replica was approximate (spread as the margin mean, no share heuristic) | Exact replica of `prewarm_pool.py:800–905` with DK moneylines and devigged over/under | §3.1 |
| §6: SDs fitted once on Oct 20–Nov 30 and frozen | Expanding walk-forward refit at four December cutoffs | §3.1 |
| §6: "refit other sports the same way" | NFL 2016–2026, four expanding test seasons | §3.2 |
| D1: `sharp_p_fit` beside `sharp_p`, but no way to compute it from the pool | T800 recovers production's implied mean from each pool leg (no extra feed fields) and reprices it | §5 |
| §3.5: sharp vs ask on one pool | Seven pools, refit vs mid by sport and method | §3.3 |
| Who reads `best_p` | Rung builder and pool floor audit | §3.4 |
| In-play sharp legs | Status count on pools | §3.5 |

---

## 2. Data, timing and leakage controls

| Input | Rows | Window | Use |
|---|---|---|---|
| `CLA-768_scripts/nba_book.jsonl` → `nba_g800.jsonl` | 344 games | Oct 20–Dec 25 PT | DK open main total, over/under prices, moneylines, finals |
| `nba_leg800.jsonl` | 65,195 strike-legs | same | Every integer strike, production price 0.70–0.995 |
| `data/raw/nfl_games.csv` → `nfl_g800.jsonl` | 2,998 games (2,760 before 2026 plus 238 in 2026) | 2016 to Dec 26, 2026 | Closing total, spread, moneylines, over/under prices, finals |
| `data/prewarm_pool/pool_20261227T2350.json`, `pool_20261228T{0431,0810,0958,1027,1058,1121}.json` | 86–239 legs each | Dec 28–29 slates | Quotes, `sharp_p`, `sharp_source`, `best_p`, `phase` (no outcomes) |
| `research/live_snipe/prewarm_pool.py`, `dec28_conv/build_rungs.py` | | read only, as of 11:40 PT | Translator code and consumers |

- **Strike semantics.** Pool legs carry half-point lines (a `...-MIN23` ticker has line 22.5), so P(stat > line) = P(stat ≥ N). This matches CLA-768's decode (YES iff stat ≥ N).
- **Prediction timestamp.**
  - NBA uses the DK **open**, which precedes every placement (CLA-768 §2).
  - NFL uses the nflverse **closing** line. It is pre-kickoff, so it is valid for testing the translator given a line, but not for testing timing.
  - Fits use only games before each cutoff (NBA: Dec 1, 8, 15, 22; NFL: seasons before the test season).
- **Fitting criterion.** Brier on training strike-legs whose production p lies in 0.80–0.99, a fixed set. NBA used a grid of 8–20 in 0.25 steps. NFL used a golden-section search over 6–22, because the full grid was too slow in jq.
- **Scoring.**
  - Each model is first scored on its own 85–97% band, which is what a builder would see.
  - Brier and log loss are then compared on a **common** set: the legs in either model's band.
  - SEs are clustered by game, since every strike in a game shares one outcome draw.
  - The NBA halves are H1 = Dec 1–13 and H2 = Dec 14–25.
- **SD-only refit.** The refit keeps production's mean (moneyline-implied margin, share heuristic) and swaps only the SD. That is what T800 can do from a pool leg, so the backtest tests exactly what the prototype applies.
- **Sports.** Outcome tests cover NBA and NFL. NHL has no stored book lines (CLA-768 §2), NCAAF has 336 games with mixed odds layouts (CLA-062 note) and was not fitted, MLB is out of season, and NCAAB is blocked on Kalshi. No other sport appears.

---

## 3. Results

### 3.1 NBA: exact production replica against walk-forward refit

**Walk-forward SD fits (`q1_wf_sd_fits.json`):**

| Cutoff (train on games before) | Train games | Margin SD (prod 12.0) | Team-total SD (prod 12.73) | Total SD (prod 18.0) |
|---|---|---|---|---|
| Dec 1 | 210 | 14.75 | 11.75 | 17.5 |
| Dec 8 | 247 | 14.25 | 11.5 | 17.0 |
| Dec 15 | 288 | 14.25 | 11.5 | 17.5 |
| Dec 22 | 342 | 14.0 | 11.5 | 17.25 |

**Out-of-sample calibration, Dec 1–25, 134 games (`q3_nba_wf_eval.json`).** Each model is scored on its own 85–97% band. Gap = hit − p, in pp (game-clustered SE).

| Type | Production: legs, gap | Frozen (Dec 1 fit) gap | Walk-forward: legs, gap | Production H1 / H2 | Walk-forward H1 / H2 |
|---|---|---|---|---|---|
| Spread NO | 2,710, **−1.8 (1.5)** | +1.5 (1.2) | 3,247, +1.1 (1.2) | −2.4 / −1.3 | +0.4 / +1.7 |
| Team total YES | 2,876, **+3.2 (1.0)** | +1.9 (1.2) | 2,624, +1.7 (1.2) | +2.2 / +4.2 | +0.2 / +3.2 |
| Team total NO | 2,874, **+2.6 (1.2)** | +1.3 (1.4) | 2,622, +1.0 (1.4) | +3.5 / +1.6 | +1.8 / +0.1 |
| Game total NO | 2,019, +1.5 (1.7) | +0.9 (1.8) | 1,922, +0.7 (1.9) | +1.7 / +1.4 | +0.6 / +0.8 |

**Common-set comparison** (legs in either model's band), with crossings of a 90% probability floor:

| Type | Legs | Hit | Brier prod / WF | Log loss prod / WF | Prod < 0.90 ≤ WF: legs, hit | Prod ≥ 0.90 > WF: legs, hit |
|---|---|---|---|---|---|---|
| Spread NO | 3,914 | 92.3 | 0.0702 / 0.0708 | 0.2651 / 0.2650 | 0 | **816, 90.6%** |
| Team total YES | 3,199 | 94.7 | 0.0505 / **0.0495** | 0.2060 / **0.1991** | **411, 93.4%** | 0 |
| Team total NO | 3,202 | 94.0 | 0.0560 / **0.0554** | 0.2221 / **0.2179** | **403, 92.3%** | 0 |
| Game total NO | 2,089 | 93.3 | 0.0616 / 0.0616 | 0.2365 / 0.2360 | 149, 89.3% | 0 |

Reading:
- **Team totals.** Production drops real 92–93% legs below a 90% floor: 814 strike-legs in 134 games. The refit restores them and improves log loss by 2–3%. Some under-pricing remains after the refit (+1.0 to +1.7 pp), which fits the normal model's known conservatism on far strikes (CLA-768 §3.4).
- **Spreads.** The refit is a **level** repair, not a sharpness gain. Production lifts 816 spread-NO strike-legs over 90% that actually hit 90.6%. Those legs are marginal, not 92%+. Brier is unchanged.
- **Game totals.** Nothing material changes, as CLA-768 found.
- **Exact replica against CLA-768's proxy.** The spread gap shrinks from −2.8 to −1.8 pp once the real moneyline path is used. The team-total gap holds at +2.6 to +3.2. CLA-768's sign and size conclusions survive.

### 3.2 NFL: production SDs are not the problem

**Expanding fits (`q2_nfl_wf_sd_fits.json`; training seasons 2016 to cutoff − 1):**

| Test season | Train games | Margin SD (prod 13.5) | Team-total SD (prod 9.55) | Total SD (prod 13.5) |
|---|---|---|---|---|
| 2023 | 1,905 | 12.43 | 9.17 | 13.56 |
| 2024 | 2,190 | 12.53 | 9.17 | 13.66 |
| 2025 | 2,475 | 12.63 | 9.14 | 13.66 |
| 2026 (to Dec 26) | 2,760 | 12.62 | 9.15 | 13.76 |

**Out of sample, seasons 2023–2026 (1,085 games; `q4_nfl_wf_eval.json`):**

| Type | Production gap (SE) | WF gap (SE) | Production by season, 2023 / 24 / 25 / 26 | WF by season | Brier prod / WF | Log loss prod / WF |
|---|---|---|---|---|---|---|
| Spread NO | +1.0 (0.4) | −0.4 (0.5) | −0.1 / +0.5 / +2.0 / +1.8 | −1.5 / −1.1 / +0.6 / +0.8 | 0.0677 / 0.0677 | 0.2566 / 0.2566 |
| Team total YES | **+2.4 (0.4)** | +1.7 (0.4) | +1.7 / +3.0 / +2.1 / +2.9 | +0.8 / +2.4 / +1.4 / +2.2 | 0.0549 / 0.0545 | 0.2182 / 0.2157 |
| Team total NO | −0.3 (0.5) | −1.0 (0.6) | −0.5 / −0.7 / −0.5 / +0.6 | −1.2 / −1.3 / −1.5 / 0.0 | 0.0756 / 0.0757 | 0.2789 / 0.2797 |
| Game total NO | −1.1 (0.8) | −0.9 (0.8) | −1.5 / −0.5 / −1.4 / −0.9 | −1.4 / −0.2 / −1.1 / −0.7 | 0.0797 / 0.0796 | 0.2939 / 0.2936 |

Reading:
- **The spread refit trades a +1.0 bias for a sign that flips by season.** The legs it lifts over 90% (2,640) hit 90.1%. No gain.
- **Team-total YES is the one real NFL defect.** It is under-priced by about 2.4 pp in every season (z about 6 pooled). Narrowing the SD fixes it only partly and makes team-total NO worse. A low team-total YES line (for example "DET over 10.5") is safer than a normal curve says, because football scores bunch on 3 and 7, and teams rarely finish below about 10 points. **The fix is a shape model (empirical or discrete score distribution), not an SD.** That is Sora hypothesis 1 (§10).
- **Game totals** run slightly over-priced (−1.1, SE 0.8). This is not significant, and nothing changes.
- **Decision for T800 v1:** NFL uses production SDs (`FIT_UNAVAILABLE`, flagged `SHARP_SD_UNFITTED`). The fitted NFL values are recorded here for the record only.

### 3.3 Live pools: refit against the Kalshi mid (quotes only)

T800 with the NBA v1 fit (and, for this check only, the NFL fit) on seven pools (`shadow_t800_pools.jsonl`). The cells are means of (`sharp_p` − mid) and (`sharp_p_fit` − mid), in cents.

| Pool (PT) | NBA derived TT: legs, prod → fit | NBA ML-margin spread: legs, prod → fit | NFL ML-margin spread: prod → fit | Legs with ≥ 2c shift |
|---|---|---|---|---|
| Dec 27 23:50 | 8, −2.6 → −0.7 | 8, +1.4 → −0.4 | −1.1 → +0.1 | 6 |
| Dec 28 04:31 | 6, −2.7 → −0.7 | 8, +1.5 → −0.4 | −1.1 → +0.2 | 7 |
| 08:10 | 7, −2.0 → −0.1 | 8, +1.6 → −0.2 | −0.7 → +0.6 | 6 |
| 09:58 | 7, −2.0 → −0.1 | 8, +1.6 → −0.2 | −1.7 → −0.4 | 6 |
| 10:27 | 7, −2.1 → −0.2 | 8, +1.6 → −0.2 | −1.7 → −0.4 | 6 |
| 10:58 | 6, −1.7 → +0.2 | 8, +1.6 → −0.2 | −1.2 → +0.1 | 3 |
| 11:21 | 6, −1.9 → −0.0 | 8, +1.6 → −0.0 | −1.2 → +0.1 | 3 |

- The NBA refit lands within 0.7c of the mid in every pool and on both methods. The sign of production's error matches §3.1 in every pool.
- The pools overlap heavily: there are about 8 unique NBA spread markets and about 8 team-total markets. This is **one slate's worth of markets seen seven times**, not 100 independent checks.
- NFL has only 2 spread legs per pool. Its fit also moves toward the mid, but §3.2 says the historical evidence does not support switching NFL, so it is not switched.
- **NHL (22 puck-line NO and 32 team-total legs at 11:21) and NCAAF stay unfitted.** CLA-768 measured NHL puck-line NO at +3.6c over the ask. That class is already blocked by G768.

### 3.4 Who reads `best_p` (consumer audit, read only)

| Consumer | Rule | Effect of the translator bias |
|---|---|---|
| `prewarm_pool.py:1027–1035` | `best_p` = `sharp_p` when no model p (all team legs); a 50/50 blend when both exist | The bias passes straight into `best_p` (14 of 14 NBA team legs at 11:21) |
| `prewarm_pool.py:1184` | Drops legs with `best_p < --min-best-p` | NBA team totals at a true 92–93% can be dropped at a 0.90–0.93 floor (§3.1: 814 strike-legs historically) |
| `prewarm_pool.py:1042–1044` (rank probability) | Ranks on `best_p` blended with price | Spreads ranked about 1.7c too high and team totals about 1.9c too low |
| `dec28_conv/build_rungs.py:24` | Team boosters need `best_p − ask ≥ +0.015` | At 11:21, BOS 36 (+1.7c) and PHX 34 (+2.2c) pass only under production; 0 of 14 pass after the refit. The 0.65–0.885 ask band excluded them today, but the rule is band-independent |
| `dec28_conv/assign.py:10` | `edge = best_p − ask` | Same bias |
| `fast_parlay_placer.py` | Price filter on the ask (`--min-price`); probability floor against leg probability | Any check against `best_p` inherits the bias. **T800 proposes `p_floor` = min(mid, `sharp_p_fit`)** (§5) |

### 3.5 In-play legs carry pregame-model sharp prices

- At 11:21, 8 legs with `sharp_p` are `phase: live` (NCAAF ARMY–VT, NHL VGK–MIN), with `sharp_age_min` 0.0.
- The Odds API returns in-play odds for started events. Production then pushes those through the full-game SD.
- `prewarm_pool.py:1170–1173` already notes that pregame `model_p`/`sharp_p` are stale in live play, and uses the live Kalshi price for rank. `best_p` still carries the value.
- T800 sets `INPLAY_INVALID` with `sharp_p_fit` null, and the floor falls back to the mid.

---

## 4. How T800 sits in the CLA-768 integration spec

T800 slots in as **stage S0b**, between the pool build (S0) and the sharp-freshness check (S1) of CLA-768 §4. It needs no new feed fields.

| Stage | Change |
|---|---|
| S0 build | unchanged |
| **S0b translator refit (new)** | For every leg with `sharp_p`: recover production's implied mean, reprice it with the fit table, and write `sharp_p_fit`, `translator_status`, `z_fit` and `p_floor` |
| S1 sharp freshness | unchanged (`SHARP_STALE` > 20 min, `SHARP_THIN` < 3 books) |
| S2 class rules | unchanged (the G768 blocks) |
| Probability-floor checks (Blaine's requested floor) | Use **`p_floor` = min(mid, `sharp_p_fit`)** where status is `REFIT` or `EXACT_PASS`, else the mid. Never use production `sharp_p` alone |
| Edge filters (`best_p − ask`) | Shadow-compare `sharp_p_fit − ask`. Log `FLOOR_FLIP_85/90` and `TRANSLATOR_SHIFT_2C` |
| S8 stage L | unchanged: the ladder probability is the mid |
| S9 post-mortem | Add `sharp_p_fit`, `translator_status` and `z_fit` to the settlement record |

Why min(mid, fit) and not the fit alone:
- The mid beat every book translation on placed legs (CLA-768 §3.1).
- A book number is useful only as a downward veto against a stale or rich Kalshi quote.
- This is the "min(model, mid)" rule that has held across the walk-forward briefs (CLA-181–212).

---

## 5. Prototype T800 (`CLA-800_scripts/t800_translator.jq`, executed)

**Input:** `{legs, prod, fit, floors, fit_version}`, where `legs` is the pool's `legs` array. **Output:** `rows[]` (`cla800.translator_shadow.v1`) and `summary` (`cla800.translator_summary.v1`).

**Fit table v1:**

| Sport | Margin SD `sp` | Team-total SD `tt` | Total SD `to` | Source |
|---|---|---|---|---|
| NBA | 14.0 | 11.5 | 17.25 | Walk-forward, cutoff Dec 22 (342 games) |
| NFL | none (production 13.5 / 9.55 / 13.5) | | | Fitted, rejected (§3.2) |
| NHL, NCAAF, MLB, NCAAB | none | | | No outcome-joined book lines on disk |

**Methods, detected from `sharp_source`, `kind` and `side`.** P = production SD, F = fitted SD, L = line.

| Method | Recover | Reprice |
|---|---|---|
| `ML_MARGIN` (spread NO, `ml_margin_model`) | z_win = L/P.m − Φ⁻¹(sharp_p) | p_fit = Φ(L/F.sp − z_win) |
| `DERIVED_TT` | s = P.t/√2. YES: μ = L − s·Φ⁻¹(1 − sharp_p). NO: μ = L − s·Φ⁻¹(sharp_p) | YES: 1 − Φ((L − μ)/F.tt). NO: Φ((L − μ)/F.tt) |
| `NORMAL_SHIFT` (total NO) | μ = L − P.t·Φ⁻¹(sharp_p); z_u = (main − μ)/P.t, where `main` is parsed from `sharp_source` | p_fit = Φ((L − main)/F.to + z_u) |
| `EXACT` (exact alternate, h2h) | none | passthrough |

Φ⁻¹ is production's Acklam approximation, copied exactly, so the inversion is exact up to the 4-decimal rounding of `sharp_p`.

**Statuses, in order:**

| Status | Rule |
|---|---|
| `NO_SHARP` | no `sharp_p` |
| `INPLAY_INVALID` | phase is not pregame and the method is a model method |
| `EXACT_PASS` | exact line or h2h |
| `FIT_UNAVAILABLE` | the sport or type has no fit |
| `REFIT` | otherwise |

**Flags:**

| Flag | Rule |
|---|---|
| `TRANSLATOR_SHIFT_2C` | \|`sharp_p_fit` − `sharp_p`\| ≥ 0.02 |
| `SHARP_INPLAY_FULLGAME_SD` | status `INPLAY_INVALID` |
| `SHARP_SD_UNFITTED` | status `FIT_UNAVAILABLE` |
| `FLOOR_FLIP_85`, `FLOOR_FLIP_90` | `sharp_p` and `sharp_p_fit` straddle the floor |

**Fixtures** (`t800_fixtures.json` → `t800_fixture_out.json`, 11 legs, executed):

| Fixture | Case | Result |
|---|---|---|
| FX01 | NBA spread NO 22.5, `sharp_p` 0.989 (pool leg MIN 23) | `REFIT` 0.9784 (−1.06c), z_win −0.415 |
| FX02 | NBA team total YES 85.5, 0.9437 (pool leg GSW 86) | `REFIT` 0.9605, implied team mean 105.69 (hand-checked) |
| FX03 | NBA team total NO 137.5, 0.9396 | `REFIT` 0.9570 |
| FX04 | NBA total NO 240.5, main 230.5, 0.709 | `REFIT` 0.7172, implied mean 230.59 (hand-checked) |
| FX05 | NHL team total | `FIT_UNAVAILABLE`, floor = mid |
| FX06 | NCAAF spread, phase live | `INPLAY_INVALID` |
| FX07 | NCAAF moneyline (h2h) | `EXACT_PASS` |
| FX08 | NBA `*PROT` player prop, no sharp | `NO_SHARP` |
| FX09 | NBA team total YES, `sharp_p` 0.885 | `REFIT` 0.908, `FLOOR_FLIP_90`, `TRANSLATOR_SHIFT_2C` |
| FX10 | NBA spread exact alternate | `EXACT_PASS` |
| FX11 | NBA spread, no bid | mid = ask 0.93; `p_floor` = min(0.93, 0.9279) |

**Identity test (executed):** with F set to production's SDs, the refit returns `sharp_p` on all 7 NBA fixture legs (max |diff| 2.1e-10).

**Python port (`t800_translator.py`, not executed)** mirrors the jq. `test_t800.py` has 10 unittest cases:
- parity with the jq golden file, field by field;
- the identity test;
- each status;
- floor flip;
- no-bid mid;
- summary counts.

Run it with `python3 -m unittest .../CLA-800_scripts/test_t800.py`. Core:

```python
def refit(leg, method, P, F):
    sp, L = leg["sharp_p"], leg["line"]
    if method == "ML_MARGIN" and F and F.get("sp"):
        zw = L / P["m"] - phi_inv(sp); dz = L / F["sp"] - zw
        return zw, phi(dz), dz
    if method == "DERIVED_TT" and F and F.get("tt"):
        s = P["t"] / math.sqrt(2)
        mu = L - s * phi_inv(1 - sp) if leg["side"] == "yes" else L - s * phi_inv(sp)
        z = (L - mu) / F["tt"]
        return (mu, 1 - phi(z), -z) if leg["side"] == "yes" else (mu, phi(z), z)
    if method == "NORMAL_SHIFT" and F and F.get("to"):
        main = float(re.search(r"main_([0-9.]+)", leg["sharp_source"]).group(1))
        mu = L - P["t"] * phi_inv(sp); zu = (main - mu) / P["t"]
        dz = (L - main) / F["to"] + zu
        return mu, phi(dz), dz
    return (None, sp, None) if method == "EXACT" else (None, None, None)
```

**Shadow run on the 11:21 PT pool (v1, NBA only; `shadow_t800_pool1121_nbaonly.json`):**

| Item | Value |
|---|---|
| Rows | 239 |
| Statuses | `REFIT` 14, `EXACT_PASS` 2, `FIT_UNAVAILABLE` 63, `INPLAY_INVALID` 8, `NO_SHARP` 152 |
| Flags | `TRANSLATOR_SHIFT_2C` 3, `SHARP_INPLAY_FULLGAME_SD` 8, `SHARP_SD_UNFITTED` 63 |
| NBA derived TT, mean vs mid | −1.87c → −0.01c |
| NBA ML-margin spread, mean vs mid | +1.64c → −0.03c |

---

## 6. Shadow-output schema

**`cla800.translator_shadow.v1`**, one row per pool leg per build. The parlay builder, Dabble builder and pre-bet audit join it on `ticker` + `side`.

```json
{"schema": "cla800.translator_shadow.v1", "fit_version": "cla800_v1_nba_wf_2026-12-22",
 "ticker": "KXNBATEAMTOTAL-26DEC28GSWPHX-GSW86", "side": "yes", "sport": "NBA", "kind": "team_total",
 "game": "26DEC28GSWPHX", "phase": "pregame", "line": 85.5, "method": "DERIVED_TT",
 "translator_status": "REFIT", "mid": 0.96, "sharp_p": 0.9437, "sharp_p_fit": 0.9605,
 "shift": 0.0168, "prod_minus_mid": -0.0163, "fit_minus_mid": 0.0005,
 "implied_mean": 105.6943, "z_fit": 1.756, "p_floor": 0.96, "flags": []}
```

| Field | Meaning |
|---|---|
| `method` | `ML_MARGIN`, `DERIVED_TT`, `NORMAL_SHIFT`, `EXACT` or `NONE` |
| `translator_status` | `REFIT`, `EXACT_PASS`, `FIT_UNAVAILABLE`, `INPLAY_INVALID` or `NO_SHARP` |
| `implied_mean` | The win z-score for `ML_MARGIN`; the stat mean for `DERIVED_TT` and `NORMAL_SHIFT` |
| `z_fit` | Strike distance in fitted SD units (positive = leg side favoured). Use it as a translator-risk feature: legs beyond z ≈ 2 depend most on tail shape |
| `p_floor` | The probability to check against Blaine's floor |

**`cla800.translator_summary.v1`**, one per build: `n_in`, `n_rows`, `status_counts`, `flag_counts`, and `by_method[]` {`k`, `n`, `prod_minus_mid`, `fit_minus_mid`, `mean_shift`}. Example: `summary` in `shadow_t800_pool1121_nbaonly.json`.

**Readers:**
- **Kalshi parlay builder:** use `p_floor` for probability floors, and log `FLOOR_FLIP_*`. `p_count` stays the mid (G768).
- **Dabble 16-leg builder:** NBA team-line legs priced from the book use `sharp_p_fit` in place of `sharp_p` for ranking. Slips stay exactly 16 legs, and the 0.85 floor from CLA-734 stands.
- **Pre-bet audit:** add one REVIEW line per ticket listing legs with `TRANSLATOR_SHIFT_2C`, `FLOOR_FLIP_*` or `SHARP_INPLAY_FULLGAME_SD`.
- **Post-mortem:** append `outcome` beside `sharp_p`, `sharp_p_fit`, `mid` and `z_fit`, for the forward test in §8.

---

## 7. Pseudocode for the wiring (proposal; production untouched)

```text
after attach_sharp(leg) in prewarm_pool build:            # Devon D1, shadow only
    row = t800([leg], PROD_SD, FIT_V1)
    leg["sharp_p_fit"], leg["translator_status"] = row.sharp_p_fit, row.translator_status
    leg["p_floor_t800"] = row.p_floor
    append row to data/prewarm_pool/t800_shadow_<stamp>.jsonl   # research path, not the live pool
# best_p, rank_p and --min-best-p stay on production values until Blaine says yes.
```

---

## 8. Promotion criteria and multiple testing

Nothing goes live without Blaine's explicit yes.

1. **T800 for NBA (a calibration repair):**
   - Shadow it for 10 or more slates.
   - Promote when all three hold:
     - on 300 or more settled NBA team-total and spread legs, |mean(y − `sharp_p_fit`)| ≤ 1.5 pp by type and by half;
     - `sharp_p_fit` has a lower log loss than `sharp_p` on team totals;
     - mean |`fit_minus_mid`| ≤ 1c on at least 8 of 10 slates.
   - The historical team-total YES gap reaches z 3.2 under production (2,876 strike-legs in 134 games). It clears the 3.0 bar, but it comes from one December, so forward confirmation is required.
2. **NFL:** no SD change. A shape model for team-total YES (§10.1) must first beat production on 2023–2026 walk-forward log loss at t ≥ 3.0 (game-clustered) before it can be shadowed.
3. **`INPLAY_INVALID`:** a correctness rule, not an edge. It needs Blaine's yes only. It changes nothing while G768 blocks in-play boosters.
4. **`p_floor` = min(mid, `sharp_p_fit`):** shadow it alongside the current floor. Report legs admitted or dropped and their settled hit rate after 10 slates.
5. **Ledger** (`multiple_testing_ledger.jsonl`): 135 looks across 3 families, so the Bonferroni bar is about |z| ≥ 3.6.
   - The NFL team-total YES level gap (z about 6) clears it. It is a known conservative bias with no proposed change.
   - The NBA team-total YES cell (z 3.2) does not clear it on its own. It agrees in sign with CLA-768's independent proxy test (z about 3.6) and with all seven pools.
   - Nothing is promoted.

---

## 9. Maya (red-team) review

1. **The NBA test is one December: 134 games, 4 weekly refits.** The fits are stable (margin SD within 0.75 points across cutoffs), but early-season scoring variance may differ from late-season. Refit monthly, walk-forward, and never on Dec 27+ results until the seal lifts.
2. **All-strike calibration is not leg calibration.** Strike-legs over-represent games with wide ranges, and Kalshi lists only some strikes. The live-pool check (§3.3) is the leg-level cross-check, and it uses the mid, not outcomes.
3. **"Refit lands on the mid" is circular if the mid is wrong.** It is evidence only because the mid beat the book on placed legs (CLA-768 §3.1, Brier 0.106 vs 0.125). If Kalshi makers price team totals off the same fixed-SD vendor curve, both would be wrong together. They are not: the mid sits about 2c away from production's value.
4. **NBA open lines against the pool's live Odds API consensus.** The historical test uses DK open lines; production uses a multi-book devigged consensus at build time. Open and close agreed within 1 pp in CLA-768 §3.4. Book mix could still move the implied mean, but the SD swap does not depend on it.
5. **The SD-only refit leaves the mean heuristic untested.** Production's share clamp (0.2–0.8) and moneyline-derived margin feed the team mean. The residual +1.0 to +1.7 pp after refit may partly be the mean. A full refit (mean plus SD) needs the raw book inputs at build time; Devon D4 in CLA-768 adds those stamps.
6. **NFL uses closing lines, and the nflverse moneylines are a single consensus.** Calibration given the line is valid. The NFL verdict ("SD is not the problem") is robust to that, because the defect is one-sided across both line types and all seasons.
7. **Pool overlap.** The seven pools share about 16 NBA markets. Do not read §3.3 as 100 confirmations.
8. **The port is unexecuted.** The jq is the reference. Before wiring, run `test_t800.py`. The parity test exists to catch rounding drift: jq `round` is half away from zero, and `r4` mirrors it.
9. **Selection.** `build_rungs.py` is today's ad hoc script, not the placer. The two phantom-edge legs sat outside its ask band. The claim is "the rule admits translator artefacts", not "a placed ticket used one".

---

## 10. Sora (open exploration): three contrarian hypotheses

These are for `research/dreamer/CONTRARIAN_BACKLOG.md`. This worker writes only its report.

1. **Discrete score-lattice translator for NFL team totals.** NFL team-total YES is under-priced by 2.4 pp in every season, and the NO side is not.
   - Test: replace the normal with an empirical team-score distribution conditioned on the implied team mean. Build it from 2016–2022 scores, in mean bins 1 point wide, and smooth across bins.
   - Score it walk-forward on 2023–2026 by log loss on both sides.
   - If it works, it unlocks 90%+ NFL low team-total YES legs that production currently drops. Those are independent, game-level, safe-side boosters.
2. **Hazard-of-blowout framing for NBA spread NO.**
   - A margin SD of 14 against production's 12 says NBA margins have fatter tails than production assumes. Blowouts are a hazard process (garbage time, starters sat), not Gaussian noise.
   - Test: fit P(margin ≥ k) as a two-part model (normal core plus an exponential tail beyond 15 points) on Oct 20–Nov 30. Check whether the 816 "false 90%" spread legs are exactly the tail strikes.
   - If they are, `z_fit` > 1.5 on spread NO becomes a veto feature for blowout-fade boosters.
3. **Translator disagreement as a maker-staleness map.** Kalshi mids sit on the fitted curve, not production's.
   - Test: log `fit_minus_mid` per build. A market where the mid departs from the fitted curve by 2c or more, while the main book line has not moved, is either a stale maker or an informed one.
   - Score forward against outcomes with game clustering, and against mid moves over the next 30 minutes.
   - This turns the translator into a microstructure probe. It is not a probability source.

---

## 11. Devon: build list (proposals for Blaine; nothing is wired)

| # | Item | Where (proposal) | Size |
|---|---|---|---|
| D1 | Run T800 in shadow at every pool build. Write `t800_shadow_<stamp>.jsonl` beside the pool | after `attach_sharp` in `prewarm_pool.py` | small |
| D2 | `p_floor` = min(mid, `sharp_p_fit`) for probability-floor checks, in shadow next to the current floor | placer dry-run summary | small |
| D3 | Do not write `best_p` from `sharp_p` on in-play legs. Set `sharp_status = INPLAY` | `prewarm_pool.py:1027–1035`, `:1170` | small |
| D4 | Log the raw book inputs per team leg (`main`, `p_over_main`, `p_win`) so a full mean-plus-SD refit is possible (CLA-768 D4) | `attach_sharp` | small |
| D5 | Score-lattice NFL team-total model (Sora 1); NHL Poisson/Skellam (CLA-768 D5); NCAAF refit from `data/raw/cfb` after fixing the two odds layouts | research | medium |
| D6 | Monthly walk-forward refit job for the NBA fit table, appending to a versioned `fit_version` | research cron, zero Grok | small |

---

## Appendix: answers to the brief's priority list

| Priority | Finding |
|---|---|
| Protected star floors | Unaffected: `*PROT` YES legs carry no game-line `sharp_p` (FX08 `NO_SHARP`). CLA-768/CLA-734 anchor rules stand (96c+, protected) |
| Right-tail breakouts | Not tested. No right-tail leg uses the team-line translator |
| Independent extreme tail-total and spread boosters | NBA translator fixed in shadow: team totals +2.6/+3.2 → +1.0/+1.7 pp; spreads −1.8 → +1.1. Two NBA spread legs at 11:21 pass a +1.5c edge filter only because of the translator. NFL team-total YES is under-priced 2.4 pp by shape, not SD. NHL stays unfitted and its puck-line NO stays blocked |
| Dabble 16-leg accuracy | Dabble NBA team-line legs should rank on `sharp_p_fit`. Production would drop real 92–93% team-total legs from a 0.90 floor. Slips stay exactly 16 legs |
| Combo multiplier efficiency | No change to reachable multipliers (the ladder uses the mid). It removes about 2c of phantom edge per spread booster from `best_p`-based selection |
| Pre-bet and post-mortem auditing | `cla800.translator_shadow.v1` rows, `p_floor`, REVIEW flags `TRANSLATOR_SHIFT_2C`, `FLOOR_FLIP_*` and `SHARP_INPLAY_FULLGAME_SD`, and settlement fields for the forward test |
