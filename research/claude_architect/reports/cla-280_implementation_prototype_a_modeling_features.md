# CLA-280 — Implementation prototype: A. Modeling & Features

Written December 27, 2026, by Claude (Chief Quant & Pre-Live Auditor). Research, spec and prototype only. No bets, RFQs, databases, production code, daemons or git changes.

## Executive summary

- **What was built.** A runnable, standard-library Python prototype, `research/claude_architect/reports/CLA-280_scripts/cla280_modeling_features.py`. It has 16 unit tests, which all pass. It implements the four "A. Modeling & Features" gaps from `research/discovery/external_models_gap_audit_2026-12-23.md` (lines 22–26) as shadow features:
  - F1: per-stat split half-lives (DARKO).
  - F2: a team minutes budget (Dimers).
  - F3: an NB2 leg probability with walk-forward Platt calibration and a tilt toward the mid.
  - F4: an NHL starting-goalie probability (MoneyPuck).
- **It writes one versioned shadow schema,** `cla280.modeling_features.leg.v1`, that the parlay builder, the Dabble 16-leg builder and the pre-bet audit can join on `leg_id`. A run on today's prewarm pool produced 305 NBA `*PROT` YES records with no schema errors.
- **Headline result: none of the features beats the Kalshi mid on leg hit probability.** On 4,783 tight NBA legs at mid 0.85 or higher (12 walk-forward dates, Dec 8–25):
  - The mid scores a Brier of 0.07839.
  - The calibrated model scores 0.08175, worse by 0.0034 ± 0.0005.
  - The best mid-tilted blend scores 0.07846, a tie at +0.00007 ± 0.00004.
  - The realised hit rate was 91.4% against a mean mid of 90.6%.
- **The raw box-score model is overconfident at the extremes.** Legs it rated 0.96–0.98 hit 91.5% (n 543), and legs it rated 0.98 or higher hit 95.4% (n 349). The walk-forward Platt slope is only 0.37–0.47.
- **The minutes budget makes projections worse.** Minutes error rises from 5.79 to 6.62 RMSE, because production rosters list default 12-minute players. Production's own means still beat our split half-lives (points RMSE 6.40 vs 6.50).
- **Every veto flag failed its holdout:**
  - `MODEL_DISSENT` (threshold 0.10, chosen on the first half): −4.9 ± 1.4 pp against the mid in the first half, then +2.6 ± 2.3 pp in the holdout.
  - `MINUTES_SURGE`: −2.9 pp, then +2.5 pp.
  - `ROTATION_CROWDED`: null.
  - A 90%+ veto changed the holdout hit rate from 93.82% to 93.80%.
- **Dabble.** The model ties the manifest probability (Brier difference −0.0005 ± 0.0054, 237 legs). The four lowest-ranked legs per slip hit more often (64%) than the rest (60%), so it is not usable for choosing the 16 legs.
- **NHL starter prior.** It works as a forecast: Brier 0.198–0.203 against a base rate of 0.243–0.248 across three seasons, which replicates CLA-189. A likely-backup start raises the team's chance of allowing 5+ goals (18.0% vs 13.7%, n 700). It does nothing to NO Over 9.5 game totals (93.0% with no likely backups, 92.4% with one, 94.8% with two). So it is a team-goals veto candidate only, not a filter for tail-total boosters.
- **Recommendation.** Keep every consumer in `log_only` mode. Keep the mid (not `min(model, mid)` and not the model) as the leg probability. Forward-log `*PROT` legs from today, because the backtest panel has no `*PROT` tickers (see §7).

## 1. Scope, safety and what was read

- **Read (all read-only):**
  - JSON/JSONL extracts already in `research/claude_architect/reports/` (table below).
  - `research/discovery/external_models_gap_audit_2026-12-23.md`.
  - The prewarm pool `data/prewarm_pool/latest_pool.json`, read once at 13:37 PT for pregame features only.
- **Not opened:** no `*.db`, `*.sqlite`, `-wal`/`-shm` or box-store files, and no recursive scan of `data/`. Results for games on Dec 27 or later were not opened; the shadow records have `y: null`.
- **Sports.** Every legal leg type is a core-six sport. This topic produced NBA leg features and NHL team-game features. The schema validator rejects any sport outside NBA, NFL, NHL, NCAAB, NCAAF and MLB (`validate_leg`, `CORE_SPORTS`).
- **Written:** this report and `research/claude_architect/reports/CLA-280_scripts/{cla280_modeling_features.py, README.md, out/*, out_stdout.json}`.
- **Leftover files I did not write.** `CLA-280_scripts/` already held ten `.jsonl` files (`legs_feat.jsonl`, `rungs.jsonl`, `shadow_legs_fwd_all.jsonl`, …). They are timestamped 09:44–10:11 PT today, apparently from an earlier interrupted run of this brief that left no report. I did not use them, I did not verify how they were built, and I left them untouched.

| Input | Rows | Role | Built by |
|---|---|---|---|
| `CLA-053_scripts/box_rows.jsonl` | 7,606 | NBA player box scores, Oct 20 – Dec 26 (gap Nov 18–30) | CLA-053 |
| `CLA-053_scripts/fc_rows.jsonl` | 31,760 | Production NBA forecast rows per fetch (`pm` minutes, status) | CLA-053 |
| `CLA-053_scripts/nba_panel_box.jsonl` | 13,215 | Kalshi NBA tracker legs Dec 3–25: side-specific ask/bid, result, production mean/sd | CLA-053 |
| `CLA-088_scripts/legs_u.jsonl` | 1,066 (NBA full-game 453) | Graded Dabble legs | CLA-088 |
| `CLA-110_scripts/tg.jsonl` | 6,448 | NHL team-games 2024-25 to Dec 22, 2026, strictly pre-game No.1 goalie fields | CLA-110 |
| `data/prewarm_pool/latest_pool.json` | 305 NBA player-prop legs used | Today's pool (shadow run only) | prewarm_pool.py |

## 2. Feature definitions (exact)

Code references are to `CLA-280_scripts/cla280_modeling_features.py`. Function names are given because line numbers move.

**Notation.** `prior` is a player's games from strictly earlier slate dates with minutes above 0, most recent first, capped at 60 games. The slate date is the tip time minus 8 hours (`slate_date`). Weights are `w_i(h) = 0.5^(i/h)` (`hl_weights`).

### F1 — Per-stat split half-life projection (`split_projection`, `HalfLifeSelector`)

```
proj_min(hm)      = Σ w_i(hm)·min_i / Σ w_i(hm)
rate_s(hr_s)      = Σ w_i(hr_s)·stat_s,i / Σ w_i(hr_s)·min_i          s ∈ {p, r, a, t}
mu_s              = proj_min · rate_s          mu_pra = proj_min · (rate_p + rate_r + rate_a)
```

- **Grid:** `hm ∈ {2, 3, 5}` and `hr ∈ {10, 20, 40, flat}`, with a minimum of 5 prior games.
- **Walk-forward choice per slate date D:** pick `hm` by minimising minutes squared error over all player-games on dates before D. Then pick each `hr_s`, given that `hm`, the same way. While there are fewer than 300 training rows, the defaults are `hm = 3` and `hr = 40`.
- **Choices made across the 19 dates:**
  - `hm` was 2 on 9 dates and 3 on 10.
  - Rates were flat or 40 on almost every date; assists used 20 on 2 dates.
  - Final fold: `hm = 2`; points, rebounds and assists flat; threes 40.
- This replicates CLA-189 ("minutes want 2–3 games, per-minute rates want 40 games or flat").

### F2 — Team minutes budget (`team_budget_c`)

```
c = 241 / Σ_{active players j} own_proj_min_j      (active = production pm > 0 and status not Out;
                                                     players with < 3 prior games contribute production pm)
proj_min_budget = proj_min · clip(c, 0.80, 1.15)
```

- The budget uses the latest production snapshot fetched strictly before tip. 241 is 240 minutes plus an overtime allowance.
- Flag `ROTATION_CROWDED` when `c < 0.85`.

### F3 — Leg probability (`nb2_sf`, `mom_alpha`, `walk_forward_calibrate`)

```
P_yes      = P(X ≥ thr),  X ~ NB2(mean = proj_min_budget·rate, Var = mu + α·mu²)
α_s        = max(0.01, Σ((y−mu)² − mu) / Σ mu²)  over player-games before D       (method of moments)
p_model_raw = P_yes (YES) or 1 − P_yes (NO)
p_cal      = σ(a + b·logit p_model_raw)          Platt, ridge 1 toward (0, 1), fit on tight legs (width < 0.055,
                                                  0.60 ≤ mid ≤ 0.985) from dates before D; needs ≥ 5 dates and ≥ 400 legs
p_blend    = σ(logit mid + β·(logit p_cal − logit mid))   β fit the same way (ridge 1 toward 0)
```

- **Kalshi threshold convention:** YES means `stat ≥ rung`. The pool confirms this with `floor_strike 14.5` for a "15+" rung.
- **Dabble convention:** an x.5 line where More means `value ≥ floor(line) + 1`.
- **Fitted dispersion in the final fold:** α = points 0.159, rebounds 0.085, assists 0.088, threes 0.135, PRA 0.105.
- **Platt fits by test date:** a 0.81–0.94, b 0.37–0.47, β −0.03 to +0.125.

### Display and veto flags (`flags_for`, `shadow_from_pool`)

| Flag | Definition | Intended consumer |
|---|---|---|
| `MODEL_DISSENT` | `p_cal ≤ mid − δ`; δ chosen from {0.04, 0.06, 0.08, 0.10, 0.12} on first-half dates; chosen δ = 0.10 | parlay veto (candidate) |
| `ROTATION_CROWDED` | budget `c < 0.85` | audit note |
| `MINUTES_DROP` | YES leg and `proj_min(hm) < proj_min(flat) − 4` | parlay veto (candidate) |
| `MINUTES_SURGE` | NO leg and `proj_min(hm) > proj_min(flat) + 4` | parlay veto (candidate) |
| `NO_HISTORY` | fewer than 5 prior games | audit note |
| `WIDE_QUOTE` | ask − bid ≥ 0.055 (CLA-125 quote-width trap) | audit note |
| `PROT_REQUIRED_MISSING` | YES player prop that is not `*PROT`/protected | pre-bet audit hard fail (restates a standing order; not a model output) |

Also exported for display only: `l10_side_share`, the share of the last 10 games that cleared the leg. This is the CLA-189 "traffic light" idea; raw hit shares are not probabilities.

### F4 — NHL starting-goalie probability (`nhl_x`, `fit_logit`, `nhl_backtest`)

```
P(No.1 starts) = σ(w · [1, b2b2, n1prev, b2b2·n1prev, n1share, home, rest==1, rest≥3])
```

- The model is a ridge logistic regression (ridge 1, intercept unpenalised), refit every 7 days on dates before D.
- **Flags:** `GOALIE_LIKELY_BACKUP` when p < 0.30; `GOALIE_START_UNCERTAIN` when 0.30 ≤ p < 0.70.
- **Final weights:**

  | Term | Weight |
  |---|---|
  | intercept | −1.55 |
  | n1share | +3.69 |
  | b2b2 | +0.31 |
  | n1prev | −0.91 |
  | b2b2·n1prev | −3.28 |
  | home | +0.27 |

- The main driver is "second night of a back-to-back after the No.1 played the first night".
- **Leak caught and removed.** `tg.jsonl` also carries `stprev` and the `st_*`/`qst` fields. They depend on the realised starter, and a first draft that used `stprev` scored Brier 0.05. They are excluded, with a comment in the code.

### F5 — Shooting-talent-adjusted xG (gap item 3): not built

There is no shot-level NHL table among the readable extracts. CLA-120 already found the existing xG twin fails on tail totals. I list this as not verified, not as a null result.

## 3. Walk-forward design

- **NBA legs.** Every feature for a leg on slate D uses box games from dates before D only, a production snapshot fetched before tip, and half-lives, dispersion, Platt and β fit on dates before D. Test legs are the tight ones (width < 0.055) with mid between 0.60 and 0.985, from Dec 8–25 (12 dates, 10,224 legs). The holdout is the second half of test dates, Dec 17–25 (6 dates); `MODEL_DISSENT` δ was chosen on Dec 8–16 only.
- **Scoring.** Brier score, hit rate, calibration bins, and paired Brier difference against the mid with date-clustered standard errors (`clustered`).
- **Dabble.** Platt is fit on earlier Dabble dates only (ridge 5) and needs at least 60 training legs.
- **NHL.** Expanding window, refit every 7 days, scored by season.
- **Multiple-testing ledger for this brief:** 12 half-life configurations (selected inside the walk-forward), 1 budget, 3 probability variants, 4 flags, a 5-value δ grid, 3 Dabble variants, and 1 NHL model with 2 flags. That is **31 looks, 0 promotions.**

## 4. Results

### 4.1 Projection accuracy (same player-games; legs with a production snapshot)

| Stat | n | Split HL | Split HL + budget | Flat minutes | Production mean |
|---|---|---|---|---|---|
| Points | 1,058 | 6.503 | 6.609 | 6.554 | **6.398** |
| Rebounds | 1,030 | 2.611 | 2.668 | 2.633 | **2.573** |
| Assists | 913 | 2.104 | 2.159 | 2.127 | **2.081** |
| Threes | 906 | 1.401 | 1.406 | 1.409 | **1.391** |
| Minutes | 1,058 | 5.789 | 6.617 | — | **5.678** |

- Split half-lives beat flat minutes on every stat, which replicates CLA-189 on a different subset.
- Production still wins. Production uses injury, lineup and usage inputs that box scores lack.
- **The budget hurts.** Production snapshots list 14–16 "active" players, several at a default `pm = 12.0` (for example Zack Austin and Khalif Diop in the Dec 1 CLE snapshot). So the denominator is too big and `c` falls too low.
- A real rotation list (expected DNPs removed) would be needed before testing the Dimers reconciliation again. CLA-189 found the market team-total anchor null on points legs as well.

### 4.2 NBA leg probability against the market (walk-forward test legs, tight quotes)

| Band | n | Hit | Mean mid | Mean ask | Brier mid | Brier ask | Brier raw | Brier p_cal | Brier p_blend | Δ p_blend − mid (± SE) |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.60–0.985 | 10,224 | 83.28% | 83.05% | 83.91% | 0.13218 | 0.13223 | 0.13856 | 0.13539 | 0.13220 | +0.00002 ± 0.00005 |
| mid ≥ 0.85 | 4,783 | 91.37% | 90.58% | 91.47% | 0.07839 | 0.07838 | 0.08213 | 0.08175 | 0.07846 | +0.00007 ± 0.00004 |
| mid ≥ 0.90 | 2,611 | 93.41% | 93.21% | 94.12% | 0.06134 | 0.06143 | 0.06361 | 0.06490 | 0.06136 | +0.00002 ± 0.00003 |
| mid ≥ 0.90, YES | 660 | 92.12% | 92.46% | 93.28% | 0.07247 | 0.07253 | 0.07868 | 0.07919 | 0.07246 | −0.00001 ± 0.00005 |
| mid ≥ 0.90, NO | 1,951 | 93.85% | 93.46% | 94.40% | 0.05757 | 0.05768 | 0.05851 | 0.06007 | 0.05761 | +0.00004 ± 0.00004 |
| mid ≥ 0.85, holdout Dec 17–25 | 2,494 | 91.38% | 90.69% | 91.62% | 0.07797 | 0.07805 | 0.08244 | 0.08153 | 0.07804 | +0.00007 ± 0.00004 |

- The calibrated model's Brier difference against the mid at mid ≥ 0.85 is +0.0034 ± 0.0005, so it is significantly worse.

**Calibration at mid ≥ 0.85.** Each cell gives the mean claimed probability, then the realised hit rate, then n.

| Bin | mid | p_cal | p_blend | p_model_raw |
|---|---|---|---|---|
| 0.85–0.90 | 0.874 → 0.889 (2,172) | 0.874 → 0.925 (2,083) | 0.875 → 0.891 (2,231) | 0.877 → 0.897 (1,098) |
| 0.90–0.93 | 0.915 → 0.923 (1,395) | 0.913 → 0.917 (700) | 0.914 → 0.922 (1,251) | 0.916 → 0.925 (838) |
| 0.93–0.96 | 0.944 → 0.935 (802) | 0.942 → 0.969 (256) | 0.944 → 0.945 (911) | 0.945 → 0.926 (928) |
| 0.96–0.98 | 0.966 → 0.966 (385) | 0.968 → 0.919 (37) | 0.968 → 0.962 (291) | 0.970 → 0.915 (543) |
| 0.98+ | 0.981 → 1.000 (29) | 0.988 → 1.000 (3) | 0.982 → 1.000 (9) | 0.988 → 0.954 (349) |

**Reading:**

1. **The mid is calibrated within about 1 pp at 0.90 and above**, and the ask runs about 0.9 pp above the hit rate. Both repeat CLA-103.
2. **The raw box-score NB2 is overconfident at the far tail by 3–5.5 pp.** This matters for protected star floors: a "97% floor" from a box-score model is about a 92% leg. The Platt slope (about 0.45) also squeezes most legs under 0.90, so `p_cal` cannot rank 90%+ legs.
3. **The tilt β learned walk-forward is small (≤ 0.125), and the blend ties the mid.** No feature here adds information the mid lacks.

### 4.3 Veto flags (legs at mid ≥ 0.85; hit minus mid, date-clustered SE)

| Flag | First half Dec 8–16 | Holdout Dec 17–25 | Verdict |
|---|---|---|---|
| `MODEL_DISSENT` (δ = 0.10, chosen on first half) | n 144, −4.9 ± 1.4 pp (z −3.5) | n 109, **+2.6 ± 2.3 pp** | Fails holdout (in-sample artefact) |
| `ROTATION_CROWDED` | n 992, ≈ +1.3 pp (derived) | n 838, −0.1 ± 1.4 pp | Null |
| `MINUTES_DROP` (YES) | n 3 | n 9, −0.4 ± 11 pp | Too rare to test |
| `MINUTES_SURGE` (NO) | n 122, −2.9 pp | n 217, **+2.5 ± 1.4 pp** | Sign flips |

- On 90%+ holdout legs, removing `MODEL_DISSENT` legs changes the hit rate from 93.82% (n 1,407, mid 93.18%) to 93.80% (n 1,338, mid 93.20%). That is no gain.
- At typical prices, a veto that removes about 5% of legs without raising the survivors' hit rate costs combo multiplier and buys no accuracy.

### 4.4 Dabble (NBA full-game legs, single stats and PRA, x.5 lines)

- **Coverage:** 321 legs scored; 237 test legs over 17 dates with a manifest probability.
- **Skipped:** 83 with short history; double-doubles, steals, pair combos and blocks are unsupported.
- **Brier:** manifest `pm` 0.2429, raw model 0.2459, `p_cal` 0.2423. The difference `p_cal − pm` is −0.0005 ± 0.0054, a tie. The realised hit rate was 59.9%; the manifest claimed 63.3% and `p_cal` 57.0%.
- **Leg selection:** legs with `p_cal ≥ 0.60` hit 61.2% (n 49) against 59.6% for the rest (n 188). Within slips of 8 or more scored legs, the 4 lowest by `p_cal` hit 64.3% (n 56) against 60.0% (n 125).
- **Conclusion:** the model cannot rank legs for the 16-leg slip. Dabble slips stay at exactly 16 legs; this feature would only annotate them.

### 4.5 NHL starting goalie

| Season | Team-games | Brier model | Brier season base rate | No.1 start rate |
|---|---|---|---|---|
| 2024-25 | 2,292 | 0.1992 | 0.2428 | 58.5% |
| 2025-26 | 2,592 | 0.2035 | 0.2484 | 54.0% |
| 2026-27 (to Dec 22) | 1,168 | 0.1983 | 0.2481 | 54.4% |

- The logistic model ties the CLA-189 cell table (0.2018 and 0.1950), so it adds no lift over cells.

| Flag (team-game) | n | No.1 started | Team allowed 5+ | Game total 10+ | Game total 9+ |
|---|---|---|---|---|---|
| `GOALIE_LIKELY_BACKUP` (p < 0.30) | 700 | 8.6% | **18.0%** | 7.1% | 18.1% |
| `GOALIE_START_UNCERTAIN` | 3,716 | 55.1% | 14.6% | 7.1% | 17.4% |
| No flag (p ≥ 0.70) | 1,636 | 77.3% | 13.7% | 7.0% | 16.1% |

- The flag sorts starts well: the No.1 started 8.6% of likely-backup games against 77.3% of unflagged ones.
- The 5+ goals-against uplift is about +4.3 pp (z ≈ 3 on n 700), consistent with CLA-189's 17.6% vs 12.2%.
- **No effect on game totals.** NO Over 9.5 (total ≤ 9) hit 93.0% with no likely-backup side (2,401 games), 92.4% with one (539) and 94.8% with both (77). The booster rule for NHL NO Over 9.5 should not use this prior, beyond the goalie confirmation check it already does.

## 5. Shadow-output schema and consumer contract

All records are JSONL with `shadow_only: true`. The file for today's pool is `CLA-280_scripts/out/shadow_legs_pool.jsonl`.

### 5.1 `cla280.modeling_features.leg.v1` (one per leg and side)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `shadow_only`, `built_at`, `promotion_state` | str, bool=true, ISO-UTC, `"shadow"` | Versioning and governance |
| `venue`, `sport`, `slate_date` | `"kalshi"`/`"dabble"`, core-six sport, YYYY-MM-DD | |
| `leg_id`, `ticker`, `side`, `stat`, `threshold` | `TICKER:side`, str, `yes/no/more/less`, `p/r/a/t/pra`, int (YES means stat ≥ threshold) | Join key is `leg_id` |
| `player`, `player_key`, `game_key`, `start_utc`, `phase_at_build` | | `player_key` = letters only, generational suffix dropped |
| `is_prot`, `prot_required`, `prot_ok` | bool | `prot_required` = YES player prop; `prot_ok` false means the audit must fail the ticket |
| `ask`, `bid`, `mid`, `width`, `quote_ok` | float, bool (width < 0.055) | Side-specific quote at build time |
| `production_model_p` | float or null | Pool `model_p`, for side-by-side comparison only |
| `feat.{n_prior, min_hl, rate_hl, proj_min, proj_min_flat, c_budget, proj_min_budget, rate_per_min, mu, mu_budget, alpha, p_yes_raw, p_model_raw, l10_side_share, box_through}` | numbers | F1–F3 internals |
| `p_cal`, `p_blend` | float or null | Calibrated model and mid-tilted blend |
| `flags` | list from the closed set in §2 | Unknown flags fail validation |
| `consumers.{parlay_builder, dabble16, prebet_audit}` | `log_only` / `veto` / `rank` | Must be `log_only` while `promotion_state == "shadow"` |
| `y`, `graded_at` | null until graded | Filled by a later grading job (not built) |

### 5.2 `cla280.modeling_features.nhl_goalie.v1` (one per NHL team-game)

`gid, d, team, opp, n1_goalie_id, p_n1_starts, flag, y_n1_started, gga, tot`. The backtest file is `out/nhl_goalie_wf.jsonl` (6,052 rows).

### 5.3 `cla280.modeling_features.run.v1`

`out/run_report.json` holds every number in this report, the half-life choice per date, the Platt and β fits per date, and the shadow-run counts.

### 5.4 Consumer rules (pseudocode)

```
shadow = index_by(leg_id, read_jsonl(".../out/shadow_legs_pool.jsonl"))
for leg in candidate_legs:                        # parlay builder or Dabble 16
    s = shadow.get(leg.id)
    snapshot.attach("cla280", s)                  # immutable pre-bet snapshot keeps the record
    assert validate_leg(s) == []                  # schema guard
    if s and s.consumers[me] == "log_only":       # always true until promotion
        continue                                  # selection, probability and stake unchanged
prebet_audit:
    print(s.flags, s.p_model_raw, s.p_cal, s.mid) # display only
    fail_ticket if any(leg.side == "yes" and leg.is_player_prop and not leg.is_prot)   # standing order
dabble16: count stays exactly 16; the record only annotates each leg
```

The leg probability for every consumer stays the **mid**. This follows CLA-273/274/265 and the tables above.

## 6. Today's shadow run (pregame features only)

- **Inputs:** box scores through Dec 26 and the final-fold selector (hm 2; rates flat, threes 40; trained on 5,221 player-games). The calibration fit is the Dec 25 fold.
- **Coverage:** 305 records, all NBA `*PROT` YES legs. The pool's NBA player props were all protected YES. 295 legs were scored and 10 had no history.
- **Phase:** 299 were pregame at build time and 6 were live. Features use pregame information only.
- **Flags:** `WIDE_QUOTE` 22, `MODEL_DISSENT` 16, `NO_HISTORY` 10, `MINUTES_DROP` 7. Tight legs at mid ≥ 0.85: 201 records, 14 with `MODEL_DISSENT`.
- **Schema:** 0 validation errors.
- **Example record:** `KXNBAPRAPROT-26DEC27OKCHOU-HOUJSMITH10-15:yes`.
  - Mid 0.98, `p_model_raw` 0.66, `p_cal` 0.755, `p_blend` 0.976.
  - Flags `MODEL_DISSENT` and `MINUTES_DROP`; 10-game share 0.9.
  - `box_through` is 2026-12-20, so recent games may be missing from the box extract. Treat this as a data-gap warning, not a signal.
- Given §4.3, these flags are **not** reasons to drop legs.

## 7. Promotion criteria (all required; none met today)

1. **Forward and untouched.** Grade the shadow records from Dec 27 onward only after the games settle, and keep one untouched holdout block. Promotion needs forward paired Brier `p_blend − mid` < 0 with t ≤ −3.0 (date-clustered). That requires at least 1,500 tight legs at mid ≥ 0.85 over at least 10 new slate dates, and no calibration bin off by more than 1 pp.
2. **`*PROT`-specific evidence.** At least 300 graded `*PROT` YES legs, because the backtest panel has no `*PROT` tickers (CLA-189 trap). CLA-205/210/269 found that `*PROT` YES legs under 96c hit about 85–87%, so a 6c protection haircut must be measured on these records before any probability is used.
3. **Veto flags.** In the holdout, flagged legs must hit at least 3 pp below their mid with t ≤ −3.0 and n ≥ 150, with the same sign in both halves. Ticket-level replay must also show the survivors hit more than the full set at equal leg count. Swapping in a different player is allowed; tightening a rung is not.
4. **NHL goalie flag.** Use it only as a veto on team-goals-against or opponent-scoring legs, and only after the 5+ GA uplift repeats on Dec 23 onward data with t ≥ 3. Never use it as a tail-total booster filter (null in §4.5).
5. **Paper first, Blaine approves.** Paper-test any winner on single contracts first, record all 31 looks from §3 in the multiple-testing ledger, and get Blaine's explicit yes before any live use.

## 8. Verified vs hypotheses vs not verified

- **Verified** (re-runnable, numbers in `out/run_report.json`):
  - Every table in §4.
  - The 16 unit tests.
  - No look-ahead in features: `test_leg_features_no_lookahead` is a unit test, and every join is by slate date strictly before the leg.
  - The `stprev` leak.
  - The pool's YES-means-at-least-rung convention.
- **Hypotheses (not tested):**
  - A true rotation list would rescue the minutes budget.
  - Platt fitted only on mid ≥ 0.85 legs would calibrate the tail better. It still could not beat a calibrated mid without new information.
  - Shooting-talent xG (F5).
- **Not verified:**
  - Whether `fc_rows` fetch stamps marked `Z` are truly UTC. I trusted the `Z`; CLA-189 used the same reading.
  - Why some pool players have `box_through` well before Dec 26 (injury or a box-extract gap).
  - How the leftover CLA-280 files from the earlier run were built.

## 9. How to run

```
cd /workspace/master-betting
python3 research/claude_architect/reports/CLA-280_scripts/cla280_modeling_features.py selftest      # 16 tests, < 1 s
python3 research/claude_architect/reports/CLA-280_scripts/cla280_modeling_features.py backtest      # ~1 min
python3 research/claude_architect/reports/CLA-280_scripts/cla280_modeling_features.py shadow --pool data/prewarm_pool/latest_pool.json
```

The prototype uses the standard library only. It makes no network calls, opens no databases and reads no environment variables. It writes only to `CLA-280_scripts/out/`, using an atomic temp-file-then-rename for JSONL.
