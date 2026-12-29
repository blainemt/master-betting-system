# CLA-190 — Walk-forward validation: "A. Modeling & Features" (external-models gap audit, 2026-12-23)

## Executive summary

- The topic is section A of `research/discovery/external_models_gap_audit_2026-12-23.md:23-27`: four external modeling ideas. I ran each one as a chronological walk-forward test in Python on files already on disk (no database, no production code touched). **None of the four improves the hit rate or calibration of 90%+ legs against the Kalshi mid, the ask or production `cal_p`. Nothing is promoted; stake impact is $0.**
- **A1, per-stat decay half-lives (DARKO): reject.** Separate half-lives per stat add nothing over one shared "two-speed" rule (slow per-minute rate, fast minutes): deviance difference +0.003 on points, 0 of 5 weeks better. The two-speed rule itself beats a single half-life by 1–2% of deviance, but on 3,175 real NBA legs at 90c+ it changes nothing (Brier +0.00003 ± 0.00004 against the mid).
- **A2, NHL starting-goalie probability (MoneyPuck): reject as a probability input.** The start model works (Brier 0.198 against 0.250, 3,184 team-games), but even knowing the actual starter does not move tail totals (Over 8.5: Brier −0.0005 ± 0.0004 with the true starter, −0.0002 ± 0.0005 with the forecast; Over 9.5: +0.0001 ± 0.0001 for both).
- **A3, shooting-talent-adjusted xG (MoneyPuck): reject for tail totals and points legs.** Finishing talent persists out of sample (top talent quintile scores 1.12× its xG, bottom 0.89×) and improves anytime-goal probabilities (Brier −0.00046 ± 0.00016), but 2,136 real Kalshi points legs and 315 test games for totals show no gain. Shadow only, for goal-scorer pricing.
- **A4, team-total anchoring (Dimers): reject the "sum of player points = market team total" constraint.** After normalising minutes, the market factor has no player-level value (−0.001 ± 0.005). The useful part is a minutes budget: production lists 276 projected minutes per team against 240 available, and shading each projection by `(240 / listed minutes)^0.25` cuts points deviance by 0.034 ± 0.017 (11 of 12 dates). It still does not beat the mid or `cal_p` on real legs. Shadow only.
- Side finding for the pre-bet audit: every count model tested is over-confident on floors. Rungs it rates 95% hit 90.5% (points floors: 96% rated, 87% realised), whichever half-life scheme feeds it. Half-lives do not fix floor over-confidence.
- Limits: one NBA season (Oct 20–Dec 26, 2026) and one NHL play-by-play season (600 games); real-leg tests cover 10 test dates each; the Kalshi panels contain no `*PROT` tickers, so protected floors are represented by standard YES legs at 90c+; NFL, NCAAB, NCAAF, MLB and Dabble slips were not tested.

---

## 1. Scope, data and method

### 1.1 The four items and how each was tested

| Item (gap audit line) | Test | Sport | Source files | Walk-forward split |
|---|---|---|---|---|
| A1 per-stat half-lives (`:24`) | `t1_nba_halflife.py`, `t1b_nba_halflife_ext.py` | NBA | `data/raw/nba_v2/summary/4019*.json` (344 games), `CLA-053_scripts/box_rows.jsonl`, `CLA-053_scripts/nba_panel_box.jsonl` (13,215 real Kalshi legs, Dec 3–25) | Half-lives chosen on earlier ISO weeks, scored on the next; half-lives frozen before Dec 3 for the leg test |
| A2 goalie-start probability (`:25`) | `t2_nhl_goalie_start.py` | NHL | `CLA-110_scripts/tg.jsonl` (6,448 team-games, 2024-25 to Dec 22 2026, strictly pre-game fields) | Logistic refit each month on all earlier months; first test month Oct 2025 |
| A3 talent-adjusted xG (`:26`) | `t3_nhl_talent_xg.py` | NHL | `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` (600 games), `CLA-157_scripts/mp_all.jsonl` (MoneyPuck 2023–2025 shots and goals), `CLA-120_scripts/gf26.jsonl`, `CLA-157_scripts/kl157.jsonl` (2,136 real Kalshi points legs) | xG model refit every 14 days on earlier shots; talent multiplier from strictly earlier dates |
| A4 team-total anchoring (`:27`) | `t4_…`, `t4b_…`, `t4c_…` | NBA | `CLA-053_scripts/fc_rows.jsonl` (production forecast snapshots), `CLA-058_scripts/box_full.jsonl`, `CLA-078_scripts/nba_2027_ou.jsonl` (market total and spread), `nba_panel_box.jsonl` | Exponent chosen on earlier dates, scored on the next date |

All scripts and result files are in `research/claude_architect/reports/CLA-190_scripts/`. All were executed in this session; every number below comes from their output.

### 1.2 Shared method

- **Leg-level test.** For a signed feature `s` (positive = favours the leg's side), fit one coefficient on all earlier dates in `logit(hit) = logit(p0) + β·s`, score the next date, and compare Brier with `p0` alone. `p0` is the mid, the ask, or production `cal_p` (`cp`). A negative difference means the feature helps.
- **Errors.** Standard errors are clustered by date (or by week for projection deviance). "Better on x of y" counts dates or weeks where the summed difference is negative.
- **Buckets.** Terciles of the signed feature, with realised hit rate beside mean ask, mid and `cp`.
- **Leg classes.** "YES floor 90c+" = YES legs with ask ≥ 0.90; "NO ceiling 90c+" = NO legs with ask ≥ 0.90. The panels carry no `*PROT` series (checked this session: zero matches in the NBA panel; the 12 `PROT` substring matches in the NHL panel are a player code inside `KXNHLPTS` NO tickers), so protected floors are proxied by standard YES legs.
- **Baseline levels in the NBA panel** (legs with features, 10,532 of 13,215): at 90c+, 3,175 legs hit 92.1% against ask 93.5c, mid 91.9c, `cp` 92.9%. YES floors 90c+: 861 legs, 90.6% against ask 92.5c, mid 90.6c. NO ceilings 90c+: 2,314 legs, 92.6% against ask 93.8c, mid 92.3c. The mid is calibrated; ask and `cp` run about 1 point high.

---

## 2. A1 — Per-stat decay half-lives

### 2.1 What production does now

`engine/matchup_feed.py:19` sets `HALFLIFE = 3.0`, and `ewm_last` (`:101-105`) is a 3-game exponential average of the raw stat over prior box scores. It feeds one gated term, `x_ewm`, in `engine/matchup_terms.py:19-20`. So the "one global recency scheme" in the gap audit is accurate for this feature. I did not trace recency weighting inside the main projection model.

### 2.2 Feature definitions tested

For player `i` before game `t`, with prior played games `j = 1..n` (most recent first, `a_j` = games ago):

```
w_j(h)      = 0.5 ** ((a_j - 1) / h)
rate_s(h)   = (Σ w_j(h)·stat_j + 60·league_rate_s) / (Σ w_j(h)·min_j + 60)     # per-minute, 60 prior minutes at league rate
minutes(h)  = Σ w_j(h)·min_j / Σ w_j(h)
proj_s      = rate_s(h_rate) · minutes(h_min)
```

Grid `h ∈ {1, 2, 3, 5, 8, 12, 20, 40, 80}` for rate and minutes separately. Four schemes are compared:

- **per-stat**: `(h_rate, h_min)` chosen separately for each stat (the DARKO idea);
- **split**: one shared `(h_rate, h_min)` for all stats (two-speed);
- **single**: one half-life for both rate and minutes;
- **e3**: a twin of production's 3-game average of the raw stat.

Scored by Poisson deviance on 2,806 player-games (five test weeks, players with 8+ prior games).

### 2.3 Chosen half-lives

| Stat | Best rate half-life (games) | Best minutes half-life | Deviance at rate h = 3 / 12 / 80 (minutes h = 2) |
|---|---|---|---|
| Points | 80 (grid maximum) | 3 | 3.770 / 3.700 / 3.694 |
| Rebounds | 80 | 3 | 1.684 / 1.624 / 1.615 |
| Assists | 80 | 2 | 1.464 / 1.415 / 1.409 |
| Threes made | 80 | 3 | 1.291 / 1.247 / 1.240 |
| FGA, 3PA, off. rebounds | 80 | 2 | — |
| FTA, def. rebounds | 40 | 3–5 | — |
| Steals | 8 | 3 | 1.192 / 1.189 / 1.193 |
| Blocks | 12 | 8 | 0.990 / 0.976 / 0.979 |
| Turnovers | 8 | 2 | 1.167 / 1.156 / 1.159 |

Minutes: mean absolute error 4.63 at h = 2, 4.78 at h = 12, 4.86 at h = 80.

Reading: minutes decay fast (about 2–3 games, matching DARKO's "minutes role halves in about 2 games"). Per-minute rates want the longest memory the season allows; with at most about 30 games per player, 40, 80 and "season to date" cannot be told apart. Steals, blocks and turnovers prefer 8–12 games, the opposite of DARKO's 41–75, but their curves are flat (0.3–0.4% between h = 8 and h = 80), so this is not evidence of a real difference.

### 2.4 Walk-forward projection accuracy (Poisson deviance, lower is better)

| Stat | per-stat | split (80, 3) | single (12) | e3 twin | per-stat − split | split − single | split − e3 |
|---|---|---|---|---|---|---|---|
| Points | 3.685 | 3.683 | 3.731 | 3.813 | +0.003 ± 0.003 (0 of 5 weeks) | −0.048 ± 0.032 (4 of 5) | −0.130 ± 0.070 (5 of 5) |
| Rebounds | 1.639 | 1.636 | 1.665 | 1.673 | +0.004 ± 0.004 (0 of 5) | −0.030 ± 0.021 (4 of 5) | −0.038 ± 0.020 (5 of 5) |
| Assists | 1.389 | 1.389 | 1.409 | 1.475 | −0.0001 ± 0.0002 (1 of 5) | −0.020 ± 0.016 (4 of 5) | −0.086 ± 0.048 (5 of 5) |
| Threes | 1.205 | 1.203 | 1.216 | 1.218 | +0.002 ± 0.002 (1 of 5) | −0.013 ± 0.008 (5 of 5) | −0.015 ± 0.015 (3 of 5) |
| Steals | 1.190 | 1.189 | 1.191 | 1.280 | +0.001 ± 0.005 | −0.001 ± 0.003 | −0.091 ± 0.050 |
| Blocks | 0.954 | 0.954 | 0.951 | 1.029 | −0.000 ± 0.004 | +0.003 ± 0.003 | −0.075 ± 0.044 |

- **Per-stat half-lives add nothing over the shared split** on any of twelve stats (largest gain 0.0008; four main stats slightly worse).
- **The split beats a single half-life** by 1.1–1.8% of deviance on points, rebounds, assists and threes, each about 1.5 standard errors, same sign on 11 of 12 stats (blocks is the exception).
- The 3-game raw average is the weakest stand-alone projection (3.4% worse on points, 5.8% on assists). It is only one gated feature in production, so this is not a claim that production projections are that weak. One exception: on three-point attempts the e3 twin wins (1.242 against 1.292), because my league-rate prior pulls non-shooters toward the league average; a position-aware prior would be needed there.

### 2.5 Floors and ceilings on identical events

Events are fixed in advance per player-game: floor = at least the player's 10th-percentile prior game (minimum 1), ceiling = below his 90th-percentile prior game plus one. Probabilities use a negative binomial with dispersion fitted on earlier weeks. 11,224 events of each kind (points, rebounds, assists, threes), 24 dates.

| Kind | Scheme | Brier | Rungs rated ≥ 90%: n | Predicted | Hit | Rungs rated ≥ 95%: n | Predicted | Hit |
|---|---|---|---|---|---|---|---|---|
| Floor | split | 0.13976 | 4,225 | 95.2% | 90.5% | 2,246 | 97.4% | 91.9% |
| Floor | single | 0.14054 | 4,058 | 95.0% | 90.7% | 2,062 | 97.3% | 91.6% |
| Floor | e3 twin | 0.13977 | 4,038 | 95.0% | 91.1% | 2,063 | 97.5% | 92.6% |
| Ceiling | split | 0.08720 | 6,451 | 94.6% | 92.9% | 2,874 | 97.1% | 94.6% |
| Ceiling | single | 0.08780 | 6,682 | 94.4% | 92.6% | 2,861 | 97.0% | 94.3% |
| Ceiling | e3 twin | 0.08873 | 6,985 | 95.5% | 92.2% | 3,994 | 97.6% | 93.1% |

Brier differences: split − single −0.00078 ± 0.00034 on floors (15 of 24 dates) and −0.00060 ± 0.00021 on ceilings (17 of 24); split − e3 −0.00002 ± 0.00073 on floors and −0.00154 ± 0.00051 on ceilings (18 of 24); per-stat − split +0.00003 and +0.00002.

By stat, rungs rated ≥ 90% under the split: points floors 96.3% predicted, **87.1% hit** (n 1,907); rebounds floors 94.5% / 93.0%; assists floors 93.9% / 94.4%; points ceilings 94.7% / 90.4%; rebounds ceilings 94.4% / 92.1%; assists ceilings 94.5% / 93.9%; threes ceilings 94.7% / 94.4%.

Reading: the split gives a small, statistically visible Brier gain, but the **realised hit rate of the 90%+ bucket is the same under every scheme** (floors 90.5–91.1%, ceilings 92.2–92.9%). The over-confidence, worst on points floors at 9 points, comes from the left tail of the count model (short-minute games), not from the recency scheme.

### 2.6 Real Kalshi NBA legs

Feature `s_prod = side_sign · (proj_split − production_mean) / production_sd`, half-lives frozen with data before Dec 3 (rate 80, minutes 2). 10 test dates.

| Segment | n | Hit | Hit by tercile of `s_prod` (against / middle / for) | Mid by tercile | Brier change vs mid | vs ask | vs `cp` |
|---|---|---|---|---|---|---|---|
| All legs | 10,532 | 82.6% | 81.9 / 82.9 / 83.1 | 81.2 / 82.5 / 82.7 | +0.00015 ± 0.00014 | +0.00013 | +0.00015 |
| 90c+ | 3,175 | 92.1% | 91.9 / 92.0 / 92.3 | 91.4 / 91.9 / 92.3 | +0.00003 ± 0.00004 | +0.00001 | +0.00002 |
| YES floors 90c+ | 861 | 90.6% | 89.5 / 93.0 / 89.2 | 89.7 / 91.4 / 90.8 | +0.00031 ± 0.00020 | +0.00025 | +0.00027 |
| NO ceilings 90c+ | 2,314 | 92.6% | 92.9 / 91.3 / 93.6 | 92.0 / 92.1 / 92.9 | +0.00007 ± 0.00005 | +0.00007 | +0.00009 |

The per-stat-versus-single increment (`s_inc`) is also null: 90c+ +0.00004 ± 0.00014; YES floors −0.00013 ± 0.00048. By market at 90c+ (points 711, rebounds 910, assists 745, threes 809) every Brier change against the mid is between +0.00005 and +0.00051.

### 2.7 Verdict A1

- **Per-stat half-lives: REJECT.** No gain over one shared two-speed rule on any stat, and one season cannot identify half-lives beyond about 20 games.
- **Two-speed rate/minutes split: SHADOW ONLY.** It is a better stand-alone projection (1–2% deviance, Brier −0.0006 to −0.0008 on fixed rungs) but adds nothing against the mid, ask or `cal_p` on real 90c+ legs and does not change 90%+ bucket hit rates.

---

## 3. A2 — NHL starting-goalie probability

### 3.1 Model

Target: the team's rolling No.1 (most starts in its previous 10 games) starts tonight. Rows with 10+ team games: 5,488; test rows 3,184 (Oct 27 2025 – Dec 22 2026). Base rate 53.8%.

Full-sample coefficients (for the prototype; the walk-forward refits each month):

```
logit P(No.1 starts) = -1.803 + 3.57·n1share + 0.586·b2b2 - 0.204·b2b1 - 0.919·n1prev
                       - 3.095·(b2b2·n1prev) - 0.375·(b2b1·(1 - n1prev)) + 0.267·home
                       + 0.149·min(rest_days, 5) + 0.44·dq
```

`n1share` = No.1's share of the last 10 starts; `b2b2` = played yesterday; `b2b1` = plays tomorrow; `n1prev` = No.1 started the previous game; `dq` = alternate minus No.1 shrunk goals against per 100 shots. All are known before listing.

### 3.2 Forecast quality (walk-forward)

Brier 0.1975 for the model, 0.2497 for the base rate (difference ± 0.0053), 0.2445 for the naive rule "No.1 unless second night after starting the first".

| Predicted band | n | Predicted | Actual |
|---|---|---|---|
| 0.0–0.2 | 336 | 8.8% | 8.6% |
| 0.2–0.4 | 369 | 33.0% | 31.4% |
| 0.4–0.6 | 873 | 50.4% | 45.2% |
| 0.6–0.8 | 1,193 | 70.1% | 69.3% |
| 0.8–0.9 | 369 | 84.3% | 84.0% |
| 0.9–1.0 | 44 | 91.7% | 79.5% |

Only 6.1% of team-games reach 85%+ confidence (86% correct) and 11.7% fall at 25% or below (8.8% start). The prior is informative but never a substitute for confirmation.

### 3.3 Value for tail totals

Game feature `qexp = Σ_sides [p·q_No.1 + (1−p)·q_alt]` (expected goals-against rate of the pair), against `qact` (the actual starters' rates, an oracle that is not available at listing). 1,576 games, 1,338 in the walk-forward test. Baseline is the running base rate.

| Event | Rate | Brier change, forecast mix `qexp` | Brier change, actual starters `qact` | P(both backups) | Actual count of non-No.1 starters |
|---|---|---|---|---|---|
| Total ≥ 7 | 47.6% | −0.0004 ± 0.0009 | −0.0008 ± 0.0011 | +0.0005 ± 0.0003 | +0.0011 ± 0.0007 |
| Total ≥ 8 | 26.5% | −0.0006 ± 0.0010 | −0.0008 ± 0.0009 | +0.0003 ± 0.0006 | +0.0004 ± 0.0002 |
| Total ≥ 9 | 18.9% | −0.0002 ± 0.0005 | −0.0005 ± 0.0004 | +0.0004 ± 0.0004 | +0.0006 ± 0.0004 |
| Total ≥ 10 (NO Over 9.5 loses) | 7.8% | +0.0001 ± 0.0001 | +0.0001 ± 0.0001 | +0.0002 ± 0.0001 | +0.0001 ± 0.0001 |
| Total ≥ 4 (Over 3.5 floor) | 88.0% | −0.0005 ± 0.0005 | −0.0002 ± 0.0003 | — | — |

| Bucket | n | NO Over 7.5 | NO Over 8.5 | NO Over 9.5 | Over 3.5 | Mean total |
|---|---|---|---|---|---|---|
| Strong expected pair (`qexp` low third) | 526 | 78.3% | 84.2% | 93.0% | 84.2% | 6.09 |
| Middle | 525 | 72.0% | 80.0% | 92.8% | 88.8% | 6.37 |
| Weak expected pair | 525 | 72.2% | 80.6% | 92.2% | 89.5% | 6.40 |
| Actual: both No.1s start | 452 | 73.0% | 79.2% | 91.2% | 87.6% | 6.31 |
| Actual: one non-No.1 | 791 | 75.7% | 83.3% | 93.1% | 87.2% | 6.25 |
| Actual: two non-No.1s | 333 | 72.1% | 80.8% | 93.7% | 88.0% | 6.34 |

NO Over 9.5 hit 91.2% with both No.1s in net and 93.7% with neither. Starter identity does not move the tail, so a forecast of it cannot either. The strong-pair third shows 6.1 points more NO Over 7.5 hits, but it is not a tail-rung effect (0.8 points at 9.5) and the Brier gain is inside one standard error. This agrees with CLA-110 and CLA-120. Skater legs were not re-run here; CLA-110 found no backup effect on points 1+/2+ legs.

### 3.4 Verdict A2

**REJECT as a probability input** for tail-total boosters, NO ceilings and skater legs. The no-market baseline makes this conservative: against a closing total the bar is higher. **Keep the forecast as a shadow audit field** (`p_n1_start`, `goalie_confirmed`), useful for logging whether a leg was bought before confirmation. Incidental: `research/live_snipe/tail_total_boosters.py:43` sets `NHL_BACKUP_GP_SHARE = 0.50` while its comment says "GP < 40%"; the code at `:494` uses 0.50.

---

## 4. A3 — Shooting-talent-adjusted xG

### 4.1 Definitions

- **xG model**: logistic regression on distance, log distance, angle, angle², offensive-zone flag, power play, short-handed, rebound (same team, same period, within 3 s) and seven shot-type flags. Unblocked shots only; empty-net, penalty-shot and shootout attempts excluded. 49,572 shots; refit every 14 days on earlier shots; the first 21 days are in-sample (burn-in, not scored). Test: 38,057 shots, 2,732 goals, 2,692 xG; log loss 0.2331 against 0.2583 for the base rate.
- **Talent multiplier**, strictly from earlier dates:

```
mult_i = (0.5-weighted prior goals + goals_this_season + K) / (prior expected + xG_this_season + K)
prior goals    = Σ_seasons w_se · goals          (MoneyPuck "all", w = 1.0 / 0.7 / 0.5 for 2025 / 2024 / 2023)
prior expected = Σ_seasons w_se · shots_on_goal · position_rate   (F 12.5%, D 5.6%)
```

The 2026 MoneyPuck file is a Dec 24 snapshot and is not used. The prior has no location adjustment (the extract carries shots and goals, not xG) and includes empty-net goals; both are flagged limits.

### 4.2 Shot level (walk-forward)

| Variant | Log loss change vs plain xG | Dates better |
|---|---|---|
| K = 10 | +0.00015 ± 0.00025 | 29 of 62 |
| K = 20 | −0.00006 ± 0.00020 | 31 of 62 |
| K = 40 | −0.00019 ± 0.00015 | 34 of 62 |
| Prior seasons only | +0.00009 ± 0.00018 | 27 of 62 |
| This season only | −0.00012 ± 0.00017 | 36 of 62 |

| Talent quintile (K = 20) | Shots | Mean multiplier | Goals | xG | Goals ÷ xG |
|---|---|---|---|---|---|
| 1 (weakest) | 7,614 | 0.85 | 453 | 508.5 | 0.89 |
| 2 | 7,610 | 0.95 | 504 | 509.8 | 0.99 |
| 3 | 7,610 | 1.02 | 529 | 536.9 | 0.99 |
| 4 | 7,617 | 1.09 | 592 | 551.8 | 1.07 |
| 5 (strongest) | 7,606 | 1.23 | 654 | 585.5 | 1.12 |

Talent persists (about 60% of the indicated spread shows up), but per shot the log-loss gain is not significant; heavier shrinkage (K = 40) is best.

### 4.3 Anytime goal, all dressed skaters

14,046 skater-games with 10+ prior games; goal rate 16.3%. `P(goal) = 1 − exp(−λ)`.

| Rate λ | Mean P | Brier | Log loss |
|---|---|---|---|
| Plain xG per game | 15.1% | 0.12810 | 0.41357 |
| Talent-adjusted xG | 15.5% | 0.12764 | 0.41224 |
| Goals per game, this season | 15.9% | 0.12977 | 0.42210 |
| Goals per game with prior seasons | 16.1% | 0.12783 | 0.41339 |

Adjusted minus plain: −0.00046 ± 0.00016 (37 of 62 dates). The adjusted rate is also slightly ahead of raw goals with history.

| Bucket | Model | n | Predicted "no goal" | Actual |
|---|---|---|---|---|
| NO goal 95%+ | plain / adjusted | 1,350 / 1,492 | 95.9% / 96.1% | 95.5% / 95.7% |
| NO goal 90–95% | plain / adjusted | 2,897 / 2,906 | 92.7% / 92.7% | 93.2% / 92.8% |
| NO goal 85–90% | plain / adjusted | 3,075 / 2,988 | 87.4% / 87.6% | 87.1% / 87.0% |
| YES goal 30%+ | plain / adjusted | 662 / 962 | 67.3% / 65.5% | 60.6% / 63.1% |

Where the two disagree most: talent raises P(goal) (top 10%, n 1,405): plain 24.0%, adjusted 28.9%, actual 30.2%. Talent cuts it (bottom 10%): plain 19.3%, adjusted 16.3%, actual 18.3% (overshoots downward). NO-goal buckets at 90%+ are calibrated either way; the gain is on the right tail (likely scorers).

### 4.4 Real Kalshi NHL points legs

2,136 legs (Dec 3–21, 14 dates, 2,082 NO), all matched to a player id. Feature `s = side_sign · ln(mult)`.

| Segment | n | Hit | Ask | Mid | Hit by tercile (against / middle / for) | Brier change vs mid | vs ask | vs `cp` |
|---|---|---|---|---|---|---|---|---|
| All | 2,136 | 82.4% | 83.1c | 81.6c | 81.2 / 83.7 / 82.3 | +0.00015 ± 0.00017 | +0.00020 | +0.00014 |
| 90c+ | 634 | 89.4% | 92.8c | 90.0c | 89.2 / 90.5 / 88.6 | +0.00055 ± 0.00034 | +0.00040 | +0.00053 |
| NO ceilings 90c+ | 622 | 90.5% | 92.7c | 90.7c | 89.9 / 90.8 / 90.8 | +0.00056 ± 0.00032 | +0.00046 | +0.00058 |

No gain. The tracker holds no real Kalshi goal-scorer legs (only `KXNHLPTS` for NHL in `CLA-054_scripts/ft_last_pretip.jsonl`), so the one place the feature works (4.3) could not be scored against an ask.

### 4.5 Tail totals

431 games with both teams at 10+ games; 315 in the walk-forward test. Game feature = both teams' as-of xG for and against per game, plain or with talent-adjusted xG for. The talent tilt has a standard deviation of 0.09 goals against 2.4 for the game total.

| Event | Rate | Plain xG | Talent-adjusted | Plain + tilt |
|---|---|---|---|---|
| Total ≥ 7 | 47.9% | −0.0011 ± 0.0011 | −0.0001 ± 0.0011 | −0.0006 ± 0.0013 |
| Total ≥ 8 | 25.1% | +0.0001 ± 0.0005 | +0.0007 ± 0.0006 | +0.0008 ± 0.0007 |
| Total ≥ 9 | 17.8% | −0.0002 ± 0.0007 | +0.0000 ± 0.0010 | +0.0012 ± 0.0014 |
| Total ≥ 10 | 9.2% | +0.0002 ± 0.0004 | +0.0003 ± 0.0005 | +0.0004 ± 0.0005 |

| Finishing-talent tercile | n | Mean total | NO Over 7.5 | NO Over 8.5 | NO Over 9.5 | Over 3.5 |
|---|---|---|---|---|---|---|
| Low | 144 | 6.54 | 70.1% | 79.2% | 90.3% | 88.9% |
| Middle | 143 | 6.49 | 75.5% | 81.1% | 91.6% | 90.2% |
| High | 144 | 6.19 | 72.2% | 80.6% | 92.4% | 85.4% |

High-talent matchups did not score more (6.19 against 6.54). Null, in the wrong direction.

### 4.6 Verdict A3

**REJECT for tail-total boosters and points legs. SHADOW ONLY for anytime-goal probabilities**, where it improves Brier by 0.00046 (about 2.9 standard errors) and fixes under-prediction of likely scorers, but has not been scored against any real ask.

---

## 5. A4 — Team-total anchoring and usage-surge recalibration

### 5.1 How far production is from a team total

Last production forecast snapshot before tip (median 52 minutes before), listed players who are not Out and have projected minutes above zero; 107 events, 214 team-games, Dec 2–26.

| Quantity | Value |
|---|---|
| Sum of projected player points per team | 127.5 |
| Market team total (total ÷ 2 ± spread ÷ 2) | 111.7 |
| Actual team points | 111.9 |
| Sum of projected minutes per team | 275.9 (240 available) |
| Listed active players who actually played | 68.1% |
| Projected minutes sitting on players who did not play | 18.8% |
| Projected minus actual minutes, players who played | −0.19 |
| Mean absolute error vs actual team points: raw sum / minutes-normalised sum / market | 19.6 / 9.3 / 8.8 |

The raw gap `k = market ÷ sum` averages 0.889 and correlates −0.90 with the team's projected-minutes sum. It measures roster crowding, not a disagreement about scoring. I therefore split it:

```
c    = 240 / Σ projected minutes (listed, not Out)        # minutes budget, mean 0.883, SD 0.112
k240 = market_team_total / (Σ projected points · c)        # pure market factor, mean 1.008, SD 0.048
k    = k240 · c
```

### 5.2 Player level (2,156 players who played; Poisson deviance vs production)

| Scaling of the production mean | Points | Dates better |
|---|---|---|
| `k^1` (full anchoring to the market total) | +0.097 ± 0.047 (worse) | 6 of 17 |
| `k^0.25` | −0.035 ± 0.013 | 14 of 17 |
| `k`, exponent chosen walk-forward (always 0.25) | −0.042 ± 0.018 | 11 of 12 |
| `k240^0.5` (market factor only) | −0.004 ± 0.006 | 8 of 17 |
| `k240`, exponent chosen walk-forward | −0.001 ± 0.005 | 4 of 12 |
| `c^0.25` (minutes budget only) | −0.029 ± 0.013 | 15 of 17 |
| `c`, exponent chosen walk-forward (always 0.25) | **−0.034 ± 0.017** | 11 of 12 |

Minutes budget on other stats (walk-forward): rebounds −0.018 ± 0.008 (9 of 12 dates), assists −0.006 ± 0.004 (8 of 12). Applying `c` to projected minutes themselves makes them worse (error 4.68 → 4.73 at exponent 0.25), because minutes of players who do play are already unbiased.

| Rotation tercile | n | Mean `c` | Projected / actual minutes | Actual ÷ projected: points | rebounds | assists |
|---|---|---|---|---|---|---|
| Crowded (many listed) | 721 | 0.77 | 23.1 / 22.0 | 0.950 | 0.929 | 0.952 |
| Middle | 721 | 0.86 | 22.7 / 22.3 | 0.949 | 0.933 | 0.962 |
| Thin (minutes sum near 240) | 714 | 1.01 | 20.9 / 23.0 | 1.067 | 1.065 | 1.082 |

Market-factor terciles (`k240` 0.96 / 1.01 / 1.06): actual ÷ projected points 0.968 / 0.990 / 1.003. Right direction, about a third of the indicated size, not significant.

Reading: the Dimers-style constraint "player points sum to the market team total" does not help once minutes are normalised. What helps is the usage-surge half of the idea: on thin rotations the remaining players get about 2 more minutes than projected and beat their projections by 6.5–8%, while on crowded and middle rotations projections run about 5% high.

### 5.3 Real Kalshi legs

Minutes-budget feature `s = side_sign · (c − 1) · mean / sd`, four markets, 10,685 legs, 10 test dates.

| Segment | n | Hit | Mid | Hit − mid by tercile (against / middle / for) | Brier change vs mid | vs ask | vs `cp` |
|---|---|---|---|---|---|---|---|
| All | 10,685 | 82.6% | 82.1c | +0.4 ± 0.6 / +1.3 ± 1.0 / −0.2 ± 0.8 | +0.00005 ± 0.00009 | +0.00008 | +0.00007 |
| 90c+ | 3,218 | 92.0% | 91.8c | +0.1 ± 0.7 / +0.7 ± 1.1 / −0.2 ± 0.8 | +0.00008 ± 0.00005 | +0.00012 | +0.00011 |
| YES floors 90c+ | 872 | 90.6% | 90.5c | +1.3 ± 1.4 / −0.9 ± 1.8 / −0.1 ± 1.6 | +0.00028 ± 0.00023 | +0.00025 | +0.00027 |
| NO ceilings 90c+ | 2,346 | 92.5% | 92.3c | +1.2 ± 1.0 / −0.5 ± 1.0 / +0.0 ± 0.8 | +0.00008 ± 0.00005 | +0.00026 | +0.00015 |
| YES floors 80c+ | 2,326 | 86.6% | 86.1c | +2.1 ± 1.5 / −2.0 ± 1.4 / +1.4 ± 1.4 | +0.00014 ± 0.00021 | +0.00013 | +0.00016 |
| NO ceilings 80c+ | 4,746 | 87.8% | 88.0c | +0.7 ± 1.3 / −1.1 ± 1.2 / −0.1 ± 0.5 | +0.00002 ± 0.00003 | −0.00002 | +0.00001 |

Market-factor feature (`k240`) on 2,798 points legs: 90c+ +0.00056 ± 0.00027 against the mid (worse); YES floors 90c+ (n 142, 6 test dates) −0.0012 ± 0.0016; NO ceilings 90c+ (n 583) +0.00026 ± 0.00033. Raw `k` on points legs: every segment between +0.00007 and +0.0013.

No segment improves. The market, and `cal_p` which leans on it, already carry the rotation effect.

### 5.4 Verdict A4

- **Team-total anchoring of player points: REJECT.** Full anchoring makes points projections worse; the pure market factor is null at player and leg level. Note the market value used is ESPN's closing number, later than the forecast it corrects, so this test was tilted in the idea's favour and it still failed.
- **Minutes-budget scaling `c^0.25`: SHADOW ONLY** as a projection repair (points −0.034 ± 0.017, rebounds −0.018 ± 0.008). It does not improve any leg class against mid, ask or `cal_p`.

---

## 6. What this means for the program's priorities

| Priority | Finding |
|---|---|
| Protected star floors (YES 90c+, `*PROT` mandatory) | No feature here raises floor hit rate. Standard YES floors at 90c+ hit 90.6% against a 92.5c ask; count-model floors rated 95% hit 90.5%. Keep pricing floors off the mid, not off a model probability. `*PROT` tickers themselves were not in the panel. |
| Right-tail breakouts | Two leads, neither validated on asks: thin rotations (`c` near 1) beat projections by 6.5–8%, and high finishing talent lifts anytime-goal probability (24.0% → 28.9% modelled, 30.2% actual). NO ceilings on thin-rotation players still hit 93.4% against a 92.2c mid, so no veto is justified. |
| NO ceilings | Unchanged by all four features (tercile gaps against the mid stay within about ±1.2 points, each inside 1.2 standard errors). |
| Tail-total and spread boosters | Goalie-start prior and talent-adjusted xG both null on NHL totals at 7.5 to 9.5. No change to BP-88 thresholds. |
| Dabble 16-leg accuracy | Not tested directly. Since no feature moves 90%+ hit rates on Kalshi legs, there is no basis to change Dabble leg selection; slips stay at exactly 16 legs. |
| Combo multiplier efficiency | No new leg class or exclusion comes out of this brief, so ticket composition and multipliers are unaffected. The exposure-cap rule (switch player, never tighten the rung) is untouched. |
| Pre-bet and post-mortem audit | Add three logged fields (section 7.3): team projected-minutes sum, goalie-start probability with confirmation state, and the model-versus-mid gap on floors. |

---

## 7. Implementable output

### 7.1 Feature definitions and thresholds

| Field | Definition | Proposed thresholds (untested as gates) |
|---|---|---|
| `proj_split_<stat>` | `rate_s(80) · minutes(3)` from section 2.2; needs 5+ prior games | none |
| `s_split` | `side_sign · (proj_split − production_mean) / max(production_sd, 0.5)` | log only |
| `team_proj_min_sum`, `c_minutes_budget` | Σ projected minutes of listed, not-Out players; `c = 240 / sum` | flag `ROTATION_THIN` at `c ≥ 0.95`, `ROTATION_CROWDED` at `c ≤ 0.80` |
| `proj_budget_<stat>` | `production_mean · c^0.25` (points, rebounds, assists) | none |
| `k240` | `market_team_total / (Σ projected points · c)` | log only |
| `p_n1_start` | logistic in 3.1 | `GOALIE_UNCONFIRMED_LIKELY_BACKUP` when not confirmed and `p ≤ 0.25` |
| `q_exp_pair` | `Σ_sides p·q_No.1 + (1−p)·q_alt` | log only |
| `talent_mult` | section 4.1 with K = 40 | log only |
| `p_goal_adj` | `1 − exp(−xG_per_game_asof · talent_mult)` | log only |

### 7.2 Prototype code

The executed scripts are the prototypes. Core functions:

```python
def ew_rate_minutes(stat, mins, h_rate=80, h_min=3, league_rate=0.0, prior_min=60.0):
    """stat, mins: arrays of the player's prior played games, oldest first."""
    n = len(mins); ago = np.arange(n, 0, -1, dtype=float)
    wr = 0.5 ** ((ago - 1) / h_rate); wm = 0.5 ** ((ago - 1) / h_min)
    rate = ((wr * stat).sum() + prior_min * league_rate) / ((wr * mins).sum() + prior_min)
    return rate * (wm * mins).sum() / wm.sum()

def minutes_budget(team_rows):
    """team_rows: listed players with status and projected minutes from the last pre-tip snapshot."""
    live = [r for r in team_rows if 'out' not in r['status'].lower() and r['proj_min'] > 0]
    c = 240.0 / sum(r['proj_min'] for r in live)
    return c, {r['player']: r['mean'] * c ** 0.25 for r in live}

def p_n1_start(n1share, b2b2, b2b1, n1prev, home, rest_days, dq):
    z = (-1.803 + 3.57 * n1share + 0.586 * b2b2 - 0.204 * b2b1 - 0.919 * n1prev
         - 3.095 * b2b2 * n1prev - 0.375 * b2b1 * (1 - n1prev) + 0.267 * home
         + 0.149 * min(rest_days, 5) + 0.44 * dq)
    return 1 / (1 + math.exp(-z))

def talent_mult(prior_goals_w, prior_expected_w, goals_cur, xg_cur, K=40.0):
    return (prior_goals_w + goals_cur + K) / (prior_expected_w + xg_cur + K)
```

### 7.3 Shadow-output schema (one JSON line per candidate leg, written before tip, graded after)

```json
{
  "ts_pred": "2026-12-28T17:05:00-08:00", "sport": "NBA", "event_id": "4019…", "player_id": "…",
  "ticker": "KXNBAPTS…", "is_prot": false, "market": "player_points", "threshold": 25, "side": "no",
  "ask": 0.94, "bid": 0.92, "mid": 0.93, "cal_p": 0.9366,
  "feat": {"proj_split": 13.9, "s_split": -0.05, "team_proj_min_sum": 278.0, "c_minutes_budget": 0.863,
           "proj_budget": 13.8, "k240": 1.01, "p_n1_start": null, "goalie_confirmed": null,
           "q_exp_pair": null, "talent_mult": null, "p_goal_adj": null},
  "flags": ["ROTATION_CROWDED"],
  "p_shadow": {"mid_plus_split": 0.931, "mid_plus_budget": 0.930},
  "source_asof": {"forecast_fetch": "…", "box_through": "2026-12-27"},
  "result": null, "actual": null, "graded_at": null
}
```

Shadow rows never change `cal_p`, gates, sizing or ticket construction.

### 7.4 Promotion criteria (all must hold, on shadow rows written before tip)

1. At least 30 slate dates and 2,000 graded legs at ask ≥ 0.90 for the feature's sport, including at least 300 `*PROT` YES legs for any NBA floor claim.
2. Brier with the feature beats the same-timestamp mid by at least 0.0005, date-clustered z ≥ 2, better on at least 60% of dates.
3. In the 90%+ bucket, realised hit rate within 1.5 points of the adjusted probability, and no worse than the mid's own gap.
4. No protected segment (YES `*PROT` floors, NO ceilings, tail totals) worse by more than one standard error.
5. For a veto flag: flagged legs under-hit the mid by at least 3 points on n ≥ 300, and the result holds in both halves of the sample.
6. Coefficients frozen before the shadow window; no refit on the evaluation rows.

On today's evidence the nearest candidate (minutes budget) misses criterion 2 on every segment.

---

## 8. Verified facts, hypotheses, and what could not be verified

**Verified (script output this session)**
- All numbers in sections 2–5.
- `engine/matchup_feed.py:19` `HALFLIFE = 3.0`; `:101-105` `ewm_last`; `engine/matchup_terms.py:19-20` uses `f_ewm3` in `x_ewm`.
- `research/live_snipe/tail_total_boosters.py:43`, `:463-494` (goalie role by games-played share, 0.50 cut; comment says 40%).
- The stored NBA spread in `nba_2027_ou.jsonl` is the home line (correlation with home margin −0.44).

**Hypotheses**
- Floor over-confidence comes from short-minute games in the left tail (not tested directly).
- Thin-rotation outperformance is the teammate-out usage surge under-projected by production; an alternative is selection (thin lists appear when the snapshot is late and cleaner).
- Per-minute rate half-lives longer than a season would win with multi-season data, as DARKO reports.

**Not verified**
- Recency weighting inside the main production projection model.
- Any effect on `*PROT` tickers, Dabble slips, NFL, NCAAB, NCAAF or MLB.
- Talent-adjusted goal probabilities against real goal-scorer asks (none on disk in the tracker extract).
- External claims about DARKO, MoneyPuck and Dimers (web access was not used; taken from the gap audit).

**Caveats**
- Leg tests cover 10 test dates each; tercile hit rates carry about ±1 point of error at 90c+.
- A4 uses ESPN's closing total and spread, later than the forecast snapshot.
- A3's first 21 days of xG are in-sample; the MoneyPuck prior is shots-on-goal based and includes empty-net goals.
- A1 selects half-lives on one two-month sample; grid edges (rate 80, minutes 2–3) were chosen.
- About 25 comparisons were run; the isolated 2–3 standard-error results (two-speed rung Brier, minutes budget, anytime goal) should be read with that in mind.

---

## 9. Files

`research/claude_architect/reports/CLA-190_scripts/`

| File | Content |
|---|---|
| `t1_nba_halflife.py`, `res_t1_halflife.json`, `nba_legs_hl.jsonl` | Four-stat half-life grid, real-leg test, 10,532 legs with features |
| `t1b_nba_halflife_ext.py`, `res_t1b_halflife_ext.json` | Twelve stats, per-stat vs split vs single vs e3 twin, common-rung calibration |
| `t2_nhl_goalie_start.py`, `res_t2_goalie_start.json`, `nhl_goalie_start_wf.jsonl` | Goalie-start model, calibration, tail totals, 3,184 scored team-games |
| `t3_nhl_talent_xg.py`, `res_t3_talent_xg.json` | xG model, talent multiplier, shot / goal / points-leg / totals tests |
| `t4_nba_team_total_anchor.py`, `res_t4_team_anchor.json`, `nba_team_anchor.jsonl` | Raw team-total anchor, 214 team-games |
| `t4b_nba_anchor_variants.py`, `res_t4b_anchor_variants.json` | Minutes-normalised market factor and relative factor |
| `t4c_nba_minutes_budget.py`, `res_t4c_minutes_budget.json` | Minutes-budget factor on three stats and 10,685 legs |

Each script is read-only on its inputs and writes only into this folder. Run as `python3 <script>`; the longest takes about 20 seconds.
