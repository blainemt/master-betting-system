# CLA-561 — Cross-Sport Transfer: A. Modeling & Features

**Worker:** Claude Architect, Worker 3 · **Date:** 2026-12-28, 02:16 to about 02:50 AM PT
**Source heading:** `research/discovery/external_models_gap_audit_2026-12-23.md`, section "A. Modeling & Features" (gaps 1–4)
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Research only. No bets, no RFQs, no SQLite, no production edits, no commits.
**Personas:** Devon built the transfers; Maya's audit notes are marked **[Maya]**.
**Scripts and extracts:** `research/claude_architect/reports/CLA-561_scripts/` (see its `README.md`)
**Holdout:** no game on or after 2026-12-27 was read. NFL 2026 week 16 (Dec 24–28) is excluded.
**Sibling:** CLA-560 is running the parent heading ("Top gaps we are NOT doing yet") at the same time. This brief covers section A only and does not reuse CLA-560's unfinished outputs.

---

## 0. Bottom line

Section A lists four ideas from external models: per-stat decay half-lives (DARKO), a starting-goalie probability model (MoneyPuck), shooter-talent-adjusted xG (MoneyPuck), and anchoring player projections to the team total (Dimers). CLA-189 tested all four on NBA, plus the NHL goalie prior. This brief carries them to the other five sports and runs walk-forward tests wherever jq-readable data exists. That covers 4 sports for half-lives, 3 for anchoring, NHL against both production and the Kalshi mid, and NCAAB for the starter prior.

1. **The DARKO pattern holds in every sport with a volume/rate split: role or volume decays fast, conversion decays slowly.** Walk-forward half-life picks: NBA minutes 2–3 games against rates of 40 games or flat (CLA-189). NCAAB minutes 3, per-minute rates 10–20. NFL targets 5 and carries 3, against yards per target 10 and yards per carry 5. MLB batters faced 5 starts, K per BF 20 starts. NHL per-game SOG and points want season-to-date (flat); shorter half-lives make them worse.
2. **The gain in the stat itself is small, and it disappears against a market or a production model.** Per-stat against one global half-life: NCAAB points +0.01% (z +0.45, null), MLB Ks −0.05% (z −0.81), NFL receiving yards −0.21% (z −3.16), NFL rushing yards −0.30% (z −2.57). On NHL SOG the production mean beats every half-life blend (z +0.37 to +6.37 worse). On 2,126 Kalshi NHL points legs the mid has Brier 0.1351 against 0.1399–0.1447 for the half-life Poisson projections, and all four walk-forward tilts add error.
3. **Team-total anchoring is a large effect in NCAAB, null in NFL, and redundant in NBA.** In NCAAB, scaling a form-only player points projection by (market team total ÷ team's prior scoring)^0.75 cuts player RMSE 0.82% (z −7.35, both halves significant, β = 0.75 on 20 of 22 folds). The realised-roster version gives −1.25% (z −10.0). Stars whose team the market marks down (lowest tercile, ratio 0.61–0.90) miss 60% of their projection 27.6% of the time, against 21.1% in the top tercile. In NFL the walk-forward picks β of 0 or 0.25 and RMSE is unchanged for WR, TE and RB (z −0.2, +1.13, −0.1). A full β = 1 is worse by 2.5–2.8%. The reason: NCAAB schedules are so lopsided that form numbers carry the opponent mix; NFL and NBA forms (and production models) already carry most of it.
4. **The starter-probability analog is real everywhere but works as an availability/variance flag, not a leg edge.** In NCAAB, "swing" players (started 20–80% of prior games) start 51% of the time. Their minutes error is 0.35× their projection, against 0.25× for regular starters, and their points floor misses run 23.2% against 17.6%. NHL's cell prior (CLA-189) has Brier 0.195–0.202 against 0.248 and predicts 5+ goals against, not 10+ totals. NBA, NFL and NCAAF availability is either priced or acts only as a void predictor (CLA-524, CLA-553, CLA-531).
5. **Talent-adjusted finishing transfers as one rule: shrink conversion hard.** Conversion rates want 2–8× longer memory than volume in every sport. That matches the cross-sport finding that volume traits persist and accuracy traits are noise (CLA-508, CLA-512, CLA-515). None of it beats the Kalshi mid.

**Promotions: 0.** This brief made 27 new tested versions for the multiple-testing ledger (§9). Three shadow items are specified (§7): **S561-1**, the NCAAB points anchor, stat-level only; NCAAB stays off live tickets and Kalshi tracks no NCAAB player legs. **S561-2**, a low-anchor star-floor audit tag. **S561-3**, a volume-shock post-mortem attribution field. Nothing changes for Kalshi tickets, Dabble slips, or boosters.

---

## 1. What section A says, and the prior result

| # | External idea | CLA-189 NBA/NHL verdict (Dec 27) |
|---|---|---|
| A1 | DARKO per-stat half-lives (minutes about 2 games; blocks and steals 40–75 games) | Minutes want 2–3 games (RMSE 6.15 vs 6.44 flat, z −5.9); rates want 40/flat. Stat RMSE gain 0.1–0.7%. On 90c+ YES floors the per-stat projection beats a global one (Brier −0.0013, z −3.2) and still loses to the mid (+0.0052) |
| A2 | MoneyPuck starting-goalie probability | Cell prior Brier 0.195–0.202 vs 0.248; low P(No.1) goes with 5+ goals against (17.6% vs 12.2%), not with 10+ totals |
| A3 | Shooter-talent-adjusted xG / GSAx | Not tested directly; FBQ-207 goalie features NO EDGE; CLA-120 xG twin fails on tail totals |
| A4 | Dimers team-total anchoring plus usage-surge recalibration | Market team total beats the player sum (RMSE 10.8 vs 11.7, slope 0.81); anchoring changes nothing on NBA points legs (`fr` +0.00046 ± 0.00026) |

The transfer question in each case: does the mechanism exist in the other five sports? Is it already in the market price? Does it move the hit probability of a leg we can actually place?

---

## 2. Data and method

### 2.1 Sources (all jq-readable sibling extracts; no SQLite)

| Sport | File | Rows used | Span | Volume / rate split |
|---|---|---|---|---|
| NBA | CLA-189 results (`CLA-189_scripts/`) | 4,256 test player-games; 13,215 legs | 2026-27 to Dec 25 | minutes × per-minute rate |
| NCAAB | `CLA-540_scripts/ncaab_pg540.jsonl` (ESPN box); `CLA-061_scripts/feat.jsonl` (DraftKings close) | 39,128 projected player-games; 2,874 lined team-games | Nov 3–Dec 24, 2026 | minutes × points/rebounds per minute |
| NFL | `CLA-066_scripts/pg.jsonl` (nflverse weekly); `CLA-081_scripts/feat.jsonl` (closing spread and total) | 28,522 WR/TE/RB player-games; 19,908 with lines | 2020 to 2026 wk 15 | targets × yards/target; carries × yards/carry |
| MLB | `CLA-525_scripts/mlb_sp_games.jsonl` (Stats API starts) | 12,940 starts | 2023–2025 | batters faced × K/BF |
| NHL | `CLA-068_scripts/games_sorted.jsonl` (box); `CLA-540_scripts/nhl_join.jsonl` (production v3 SOG pmf); `CLA-264_scripts/panel_cls.jsonl` (Kalshi tracker legs); `CLA-509_scripts/nhl_ou.jsonl` (totals) | 19,161 player-games; 11,889 production rows; 2,126 legs | 2026-27 to Dec 22 | none on disk (no TOI in the box extract): per-game counts only |
| NCAAF | `data/raw/cfb/summary` (311 ESPN summaries) | — | 2026 | too few games per player; not tested |

### 2.2 Projection and selection (identical in every sport)

For player *p* before game *t*, with prior games ordered newest first (*g* = 0, 1, …, capped at 40–60 games), weights are *w_g* = 0.5^(*g*/*h*) for half-lives *h* ∈ {1, 2, 3, 5, 10, 20, 40, flat}:

```
V_h   = Σ w_g · volume_g / Σ w_g                       (minutes, targets, carries, BF)
R_h   = Σ w_g · stat_g   / Σ w_g · volume_g            (per-minute, per-target, per-carry, per-BF)
proj(i, j) = R_{h_i} · V_{h_j}
```

Error matrices *SSE[i][j]* are summed by slate date (NFL: by season-week). Starting at test date *T0* (NCAAB/NHL 8 dates, NFL 17 weeks, MLB 30 dates), each date is predicted with the choices that minimised the summed error of **strictly earlier** dates:
- **flat:** (flat, flat);
- **global:** one *h* for rate and volume, chosen as the minimiser of Σ_stat *SSE[h][h]/SSE[flat][flat]*;
- **per-stat:** the best (*i*, *j*) pair for each stat (DARKO);
- **fixed DARKO rule:** rate 40, volume 2, no fitting.

z values compare squared error with date-clustered sandwich standard errors. Rows need at least 5 prior games.

**[Maya]** "Flat" in NFL and MLB spans up to 48 or 60 games across seasons, so per-stat-versus-flat partly measures multi-season drift. Per-stat versus global is the DARKO-specific claim, and it is the column to read.

---

## 3. A1 — per-stat half-lives across sports

### 3.1 Stat-level walk-forward

| Sport | Stat | Test rows / dates | RMSE flat | global | per-stat | per vs flat (z) | per vs global (z) | Last picks (rate h, volume h) | Volume RMSE flat → best (z) |
|---|---|---|---|---|---|---|---|---|---|
| NBA (CLA-189) | points | 4,256 / 32 | 6.0340 | 6.0203 | 6.0066 | −0.45% | −0.23% | 40 / 3 | minutes 6.442 → 6.147 (z −5.9), h 2–3 |
| NCAAB | points | 28,470 / 34 | 5.3247 | 5.3202 | 5.3207 | −0.08% (−2.63) | +0.01% (+0.45) | 10 / 40 | minutes 6.680 → 6.558 (−8.46), h 3 |
| NCAAB | rebounds | 28,470 / 34 | 2.3419 | 2.3387 | 2.3385 | −0.15% (−2.68) | −0.01% (−0.42) | 20 / 5 | (same) |
| NFL WR/TE | receiving yards | 17,537 / 124 | 29.314 | 28.745 | 28.683 | −2.15% (−11.3) | −0.21% (−3.16) | 10 / 5 | targets 2.632 → 2.504 (−16.2), h 5 |
| NFL RB | rushing yards | 7,339 / 124 | 31.325 | 29.833 | 29.743 | −5.05% (−9.05) | −0.30% (−2.57) | 5 / 3 | carries 5.519 → 5.030 (−14.8), h 3 |
| MLB SP | strikeouts | 11,540 / 494 | 2.3198 | 2.3122 | 2.3111 | −0.37% (−4.03) | −0.05% (−0.81) | 20 / 5 | BF 3.705 → 3.646 (−7.29), h 5 |
| NHL | SOG (no TOI split) | 16,425 / 65 | 1.3290 | — | 1.3289 (best) | −0.01% (−1.49) | — | flat on 41/65 dates | h 10 worse (z +2.88) |
| NHL | points | 16,425 / 65 | 0.7053 | — | 0.7056 (best) | +0.04% (+2.17 worse) | — | flat | h 10 worse (z +3.08) |
| NCAAF | — | — | — | — | — | not tested | — | — | — |

The fixed DARKO rule (rate 40, volume 2) is worse than flat on NCAAB points (z +5.13). NCAAB is only about 13 games into its season and wants minutes at 3 games or more. The rule is neutral on MLB Ks (z −0.81) and helps NFL (z −2.84 receiving, −7.68 rushing) only because the flat window spans seasons.

**What transfers.** The ordering transfers: volume half-life is shorter than rate half-life in all five sports with a split (NBA, NCAAB, NFL ×2, MLB). The size of the gain does not. Against one well-chosen global half-life, per-stat decay buys 0.01–0.3% RMSE. In NHL, where no TOI is on disk to separate role from rate, per-game counts are pure season-to-date quantities.

### 3.2 Against production and the market (the leg question)

| Test | n | Baseline | Arm | Result |
|---|---|---|---|---|
| NHL SOG, production v3 mean vs flat EW mean | 10,339 player-games, 41 dates | production 1.3084 | flat EW 1.3240 | production better (z +6.37) |
| NHL SOG, production + walk-forward weight × (flat − production) | same | 1.3084 | 1.3087 (w = 0.28 at last fold) | null (z +0.37) |
| NHL SOG, production + w × (h3 − production) | same | 1.3084 | 1.3098 (w = 0.09) | worse (z +2.12) |
| NHL points legs, Brier: mid vs Poisson at flat / h10 / h3 | 2,126 legs, 14 dates (Dec 3–21), 97% NO | **mid 0.1351** | 0.1399 / 0.1404 / 0.1447 | mid wins; shorter is worse |
| NHL points legs 85c+: hit vs mid | 965 legs | mid 89.78c | hit 89.64% | calibrated |
| NBA 90c+ YES floors, per-stat projection (CLA-189) | 7,939 legs | mid | +0.0052 Brier | mid wins |

Walk-forward one-parameter tilts on logit(mid), refit before each date (NHL points legs; test n 1,384, 10 dates; 85c+ test n 605):

| Feature | Definition (side probability) | ΔBrier vs mid, all | ΔBrier vs mid, 85c+ |
|---|---|---|---|
| `frec` | P(h3) − P(flat) | +0.00030 ± 0.00051 | +0.00023 ± 0.00022 |
| `f10` | P(h10) − P(flat) | +0.00037 ± 0.00038 | +0.00024 ± 0.00013 |
| `fdis` | P(flat) − mid | +0.00050 ± 0.00044 | +0.00002 ± 0.00014 |
| `fdis10` | P(h10) − mid | +0.00042 ± 0.00025 | −0.00005 ± 0.00011 |

Every tilt adds error or ties. Recent form beyond season-to-date does not move NHL points hit probability once the mid is known. The same holds for NBA (CLA-189 `fps`/`fpg`: +0.00006 and +0.00010).

**[Maya]** The NHL leg join matches 2,126 of 2,429 tracker legs (87.5%) on team + initial + surname and slate date. The unmatched 12.5% are mostly traded or renamed players and late-start date shifts; their removal is not outcome-dependent. Poisson is too narrow for points at k = 1, which handicaps the projection arms in absolute Brier. The tilt test does not depend on that, because it only uses the feature's direction.

---

## 4. A4 — team-total anchoring across sports

### 4.1 Team level: does the sum of player projections beat the market total?

| Sport | n team-games | Market team total RMSE | Player-sum RMSE | Slope of (actual − sum) on (market − sum) |
|---|---|---|---|---|
| NBA (CLA-189) | 214 | 10.81 | 11.65 (minutes-scaled) | 0.81 ± 0.14 |
| NCAAB | 2,874 | **10.25** | 13.34 (minutes-scaled to 200) | **0.96** |
| NFL, NHL, MLB, NCAAF | — | not built: no projected player sums in team units on disk | — | — |

The market team total is the better team forecast in both basketball sports. In NCAAB it absorbs almost all of the gap (slope 0.96). **Booster implication:** never build or check an extreme tail-total booster from summed player projections. The market total is the anchor and summed players are a noisier copy.

### 4.2 Player level: does anchoring the player to the market move the player error?

`proj_anchored = proj × r^β`, with β chosen walk-forward from a grid on strictly earlier dates.

| Sport / stat | r | Test rows / dates | RMSE β = 0 | Walk-forward | z | β picks |
|---|---|---|---|---|---|---|
| NCAAB points (realised roster) | T ÷ (Σ proj × 200/Σ projected minutes) | 24,723 / 33 | 5.2479 | 5.1821 (−1.25%) | −10.03 | 0.75 × 33 |
| NCAAB points, stars (proj ≥ 12) | same | 4,984 | 6.8225 | 6.6921 (−1.91%) | — | — |
| **NCAAB points (leak-free)** | T ÷ team's prior mean points | 15,510 / 22 | 5.1814 | **5.1387 (−0.82%)** | **−7.35** | 0.75 × 20, 0.5 × 2 |
| NCAAB leak-free, Nov 21–Dec 9 / Dec 10–24 | same | 4,720 / 10,790 | — | — | −3.68 / −6.27 | — |
| NFL WR receiving yards | implied team points ÷ 22.5 | 8,435 / 124 | 34.295 | 34.291 | −0.20 | 0 × 42, 0.25 × 82 |
| NFL TE receiving yards | same | 3,232 / 124 | 26.672 | 26.686 | +1.13 | 0 × 109 |
| NFL RB rushing yards | same | 6,072 / 124 | 31.706 | 31.703 | −0.10 | 0 / 0.25 split |
| NFL RB rushing yards, spread script | 1 + γ · spread/10 | 6,072 / 124 | 31.706 | 31.667 | −0.79 | γ = 0.1 × 124 |
| NFL, forced β = 1 | — | — | — | WR +2.6%, TE +2.8%, RB +2.5% | +8.3 / +5.0 / +5.7 | — |
| NHL SOG (production) × (game total ÷ 6)^β | — | 138 / 3 | 1.3720 | 1.3720 | 0 | 0 × 3 (under-powered: `nhl_ou` covers 8 dates) |
| NBA points legs (CLA-189) | T ÷ minutes-scaled sum | 2,086 legs | mid | +0.00046 ± 0.00026 Brier | — | — |

**Floor and tail shape, NCAAB stars (proj ≥ 12, realised-roster r, terciles of r; mean projection 15.1–15.3 in all three):**

| Tercile of r | n | r range | Mean actual | Miss < 60% of proj | Miss < 75% | Over 140% |
|---|---|---|---|---|---|---|
| low | 1,793 | 0.61–0.90 | 13.28 | **27.6%** | 41.4% | 10.8% |
| mid | 1,793 | 0.90–0.98 | 14.33 | 23.6% | 36.0% | 14.5% |
| high | 1,794 | 0.98–1.31 | 14.65 | 21.1% | 32.8% | **17.3%** |

**Why NCAAB and not NFL or NBA.** The anchor brings in the opponent and pace information that the market already knows. NCAAB has 360 teams, mismatched schedules and 20-point spreads, so a season-to-date scoring rate is heavily schedule-biased and the market corrects it. NFL form windows span similar-strength opponents, and the half-life volume already tracks role, so the implied total adds nothing (β = 0 or 0.25). NBA production already uses the market total. **In every sport where we can place player legs, the anchor is already in the price.**

**[Maya]** (1) The realised-roster version uses who actually played to build the minutes scale, which is a look-ahead on availability. The leak-free r2 uses only the market and the team's prior scoring, and it keeps 66% of the gain. That r2 version is the one specified for shadow. (2) The baseline is form-only; it has no opponent, home or pace term. So the NCAAB result says the market total is a strong opponent/pace feature. It does not say anchoring beats a proper opponent-adjusted model, and none exists for NCAAB players in production. (3) NCAAB has no Kalshi player legs in the tracker panel (14,626 NCAAB tracker legs, all GAME/SPREAD/TOTAL), and NCAAB is excluded from live tickets, so there is no leg-level test and no live use.

---

## 5. A2 — starting-goalie probability, transferred as "who starts / how much role"

| Sport | Analog | Data on disk | Measured | Leg effect |
|---|---|---|---|---|
| NHL | P(No.1 goalie starts) at listing time | `CLA-189_scripts/goalie_wf.jsonl` (6,352 team-games) | Brier 0.195–0.202 vs 0.248; low P → 5+ GA 17.6% vs 12.2% | Not on 10+ totals (6.8% vs 6.9%); goalie tail effect fading (CLA-110). Booster veto only |
| NCAAB | P(player starts) from prior starter share | this brief, `starter_bands_ncaab.json` | see table below | NCAAB excluded live; floor-variance flag only |
| NBA | Rest / starter-change probability | CLA-524 starters, CLA-553 status tiers | Starter change priced; availability predicts voids only | Void, not hit-rate |
| NFL | QB1 / RB1 starter probability; target-share role | CLA-539 `nfl_qb539.jsonl`; this brief (targets h 5, carries h 3) | Role shifts carry 64% (CLA-524 snap jump); volume half-life 3–5 weeks | Priced on placed legs (CLA-532 committee −5 reverses on priced legs) |
| MLB | Probable-pitcher scratch / opener / leash | CLA-532 `mlb532.jsonl`, CLA-539 hooks; this brief (BF h 5) | BF half-life 5 starts; leash SD predicts short starts | K floors priced (CLA-532) |
| NCAAF | Opt-out / starter availability (bowls) | CLA-531, CLA-062 `gx.jsonl` | Opt-outs priced | No YES prop legs (*PROT only NBA/NFL, CLA-542) |

**NCAAB starter bands** (prior starter share; rows with ≥ 5 prior games, 29,611 player-games; floor columns use projections of 10+ points):

| Band | n | Start rate | Minutes RMSE | Minutes error ÷ projection | n (proj ≥ 10) | Miss < 50% of proj | Miss < 70% | Over 150% | Mean (actual − proj) |
|---|---|---|---|---|---|---|---|---|---|
| bench (< 0.2) | 11,593 | 9.0% | 6.37 | 0.49 | 594 | 28.3% | 41.4% | 9.9% | −1.82 |
| swing (0.2–0.8) | 5,758 | 50.9% | 6.97 | 0.35 | 1,154 | 23.2% | 37.6% | 13.0% | −1.17 |
| starter (≥ 0.8) | 12,260 | 93.2% | 6.57 | 0.25 | 7,135 | 17.6% | 31.6% | 13.1% | −0.78 |

The MoneyPuck logic carries over: uncertain role widens the distribution of a volume-driven stat. Swing players with a 10+ projection miss half their projection 5.6 points more often than regular starters. **[Maya]** Part of the bench row is selection: a bench player projecting 10+ has usually had a hot stretch, hence the −1.82 bias. The swing-versus-starter gap is the cleaner contrast. Nothing here is tested against a price.

---

## 6. A3 — shooter-talent-adjusted xG, transferred as "how much to trust finishing"

MoneyPuck adjusts xG for finishing talent, which means shrinking observed conversion toward a stable prior. The cross-sport version is the rate half-life from §3:

| Sport | Volume half-life | Conversion half-life | Ratio | Prior cross-sport evidence |
|---|---|---|---|---|
| NBA | 2–3 games | 40 / flat | ≥ 13× | Threes luck null vs mid (CLA-520) |
| NCAAB | 3 | 10–20 (whole season so far) | 3–7× | Hot conversion never carries (CLA-509) |
| NFL receiving | 5 weeks | 10 weeks | 2× | Volume r 0.7–0.93, conversion 0.3–0.5 (CLA-508) |
| NFL rushing | 3 | 5 | 1.7× | YBC stop-share decides sign (CLA-507) |
| MLB | 5 starts | 20 starts | 4× | Per-trial dominance persists but legs null (CLA-536) |
| NHL | (no TOI on disk) | SOG and points flat | — | f_acc hurts; only blocked share beats production (CLA-520) |

**Rule that transfers:** project volume on a short memory and conversion on a long, shrunk memory. Never let a short-window shooting, catch or K rate move a leg. The rule is already implicit in the mid. It improves our own projections slightly and adds nothing to leg selection against the price.

---

## 7. Shadow specification (research only; nothing feeds live tickets)

### 7.1 Feature definitions

| ID | Sports | Definition | Threshold / use |
|---|---|---|---|
| `vol_short` | NBA, NCAAB, NFL, MLB | EW mean of volume (minutes, targets, carries, BF) at h_vol: NBA 3, NCAAB 3, NFL rec 5, NFL rush 3, MLB 5 | — |
| `vol_long` | same | EW mean of the same volume at 20 games (MLB 20 starts, NFL 20 weeks) | — |
| `vol_shock` | same | `vol_short / vol_long` | Tag `VSHOCK_DOWN` if < 0.80, `VSHOCK_UP` if > 1.25 (post-mortem attribution only) |
| `rate_long` | same | EW conversion at h_rate: NBA 40, NCAAB 20, NFL rec 10, NFL rush 5, MLB 20 | — |
| `proj_ds` | same | `rate_long × vol_short` | Logged next to the mid; never used to pick legs |
| `anchor_r2` | NCAAB (and NBA log only) | market team total ÷ team's prior mean points (≥ 3 prior lined games) | — |
| `proj_anchor` | NCAAB | `proj_ds × anchor_r2^0.75` | S561-1 |
| `anchor_low` | NCAAB, NBA | `anchor_r2 < 0.90` on a player projecting 12+ | Tag `ANCHOR_LOW` (S561-2) |
| `start_share` | NBA, NCAAB, NFL (snap-based), NHL goalie | prior starter share; bands bench < 0.2, swing 0.2–0.8, starter ≥ 0.8 | Tag `ROLE_SWING` (audit only) |

### 7.2 Pseudocode

```
for each slate S (built at the pregame snapshot time, never after first puck/tip/kick):
    for each candidate player leg L in the pool (NBA/NFL *PROT YES, NHL/NBA NO, any sport):
        H = player games with end time < snapshot(S)            # strictly prior
        if len(H) < 5: emit row with status = "THIN"; continue
        vs = ew_mean(H.volume, h_vol[sport]); vl = ew_mean(H.volume, 20)
        rl = ew_rate(H.stat, H.volume, h_rate[sport])
        proj_ds = rl * vs
        if sport == NCAAB and team_total(S) and len(team_prior(S)) >= 3:
            r2 = team_total / mean(team_prior.points); proj_anchor = proj_ds * r2 ** 0.75
        tags = []
        if vs / vl < 0.80: tags += ["VSHOCK_DOWN"]
        if vs / vl > 1.25: tags += ["VSHOCK_UP"]
        if r2 and r2 < 0.90 and proj_ds >= 12: tags += ["ANCHOR_LOW"]
        if 0.2 <= start_share < 0.8: tags += ["ROLE_SWING"]
        emit shadow row (schema 7.3); never modify the pool, the order or the stake
after settlement: join outcomes; score Brier(mid) vs Brier(tilted mid) per feature
```

An unexecuted Python port is in `CLA-561_scripts/cla561_feature_shadow.py`. Python was refused in this runner, so the jq programs in the README are the reference implementation.

### 7.3 Shadow-output schema (`cla561.feat.v1`, JSONL, one row per leg per snapshot)

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `"cla561.feat.v1"` |
| `snapshot_utc` | str | pool build time; must precede event start |
| `sport` | str | one of NBA, NFL, NHL, NCAAB, NCAAF, MLB |
| `ticker`, `side` | str | Kalshi ticker and side; Dabble legs use `dabble:<event>:<player>:<stat>:<line>` |
| `is_prot` | bool | true for `*PROT` markets |
| `mid`, `ask`, `width` | float | quote at snapshot |
| `n_prior` | int | games used |
| `vol_short`, `vol_long`, `vol_shock` | float | §7.1 |
| `rate_long`, `proj_ds` | float | §7.1 |
| `anchor_r2`, `proj_anchor` | float/null | NCAAB only for `proj_anchor` |
| `start_share`, `role_band` | float, str | |
| `p_ds_side` | float | side probability from `proj_ds` under the sport's production dispersion |
| `tags` | list[str] | `VSHOCK_DOWN`, `VSHOCK_UP`, `ANCHOR_LOW`, `ROLE_SWING`, `THIN` |
| `status` | str | `OK`, `THIN`, `NO_MATCH` |
| `outcome` | int/null | filled after settlement (1 = side won) |

### 7.4 Shadow items

| ID | Status | What it is | Why it is not a lead for live tickets |
|---|---|---|---|
| **S561-1** | Shadow, stat-level | NCAAB player-points anchor `proj × r2^0.75` (z −7.35 walk-forward, both halves) | No Kalshi NCAAB player legs; NCAAB excluded on live tickets; baseline was form-only |
| **S561-2** | Audit tag | `ANCHOR_LOW`: star floors on a team the market marks down (27.6% vs 21.1% 60%-floor misses in NCAAB) | Descriptive, not against a price; in NBA the mid already carries the total |
| **S561-3** | Post-mortem attribution | `VSHOCK_DOWN` / `VSHOCK_UP` on every placed leg | CLA-058: minutes-shock flags predict shocks, yet flagged YES legs still beat the ask. Attribution only |

---

## 8. Per-sport transfer card

| Sport | A1 half-lives | A2 starter prior | A3 finishing | A4 anchor | Expected effect on leg hit probability | Test plan to close |
|---|---|---|---|---|---|---|
| **NBA** | Transfers (CLA-189); loses to mid | Priced/void (CLA-524, CLA-553) | Shrink; null vs mid | Redundant (production uses market) | 0 pp on *PROT floors; NO ceilings unchanged | None; family closed for legs |
| **NFL** | Transfers (targets 5, carries 3; −0.2 to −0.3% vs global) | Role shifts priced | Shrink ypt/ypc (h 10/5) | Null (β 0–0.25) | ≤ 0.3 pp on rushing/receiving floors; no evidence vs ask | Score `p_ds_side` on Kalshi NFL ladder legs from `data/raw/weekend_football` at the week-17 snapshot (forward, shadow) |
| **NHL** | Counts want flat; production wins | Goalie cell prior real, booster veto only | xG talent adjustment untested; f_acc hurts | Under-powered (138 rows) | 0 pp on points NO (tilts all ≥ 0 Brier vs mid) | Re-run the goalie prior on unconfirmed-goalie slates once `nhl_ou` has 30+ dates |
| **NCAAB** | Transfers weakly (season 13 games) | Swing-role variance +5.6 pp floor misses | Shrink (h 10–20) | **Large stat effect** (z −7.35) | Not measurable (no player legs); game lines: market total wins | Shadow S561-1 on Dabble NCAAB props, if Blaine ever wants NCAAB research; live stays excluded |
| **NCAAF** | No depth (≤ 13 games, 311 summaries) | Opt-outs priced (CLA-531) | — | Plausibly large (spreads 20+), as NCAAB | No YES prop legs (CLA-542) | Data gap: need a per-player NCAAF box history across two seasons before any test |
| **MLB** | Transfers (BF 5, K/BF 20) | Leash/opener real, K floors priced | Shrink K% (h 20) | Not built (no MLB totals on disk) | 0 pp (season over; K floors priced, CLA-531/532) | Opening Day 2027: log `proj_ds` against K ladders; anchor to opponent implied runs |

**Leg families from the brief:**
- **Protected star floors (*PROT YES, NBA/NFL):** no change. The per-stat projection loses to the mid. Keep the 96c+ *PROT rule and the "switch player, never a tighter rung" rule as they are.
- **Right-tail breakouts:** the NCAAB high-anchor tercile has more over-140% games (17.3% vs 10.8%), but there are no NCAAB player legs. In NFL and NBA the anchor adds nothing, so there is no new breakout selector.
- **Independent extreme tail-total/spread boosters:** the market team total beats summed player projections in NBA and NCAAB. Never source a booster from summed players. The existing tail-total NO lead (CLA-550 F550-1) is unaffected.
- **Dabble 16-leg accuracy:** no change for NBA or NFL legs. The slip stays at exactly 16 legs, and NHL slates wait for goalie reports. On NHL slates the goalie cell prior stays the right veto input, and it is already in use.
- **Combo multiplier efficiency:** not affected. None of these features changes leg dependence.
- **Pre-bet and post-mortem audit:** add `VSHOCK_*`, `ANCHOR_LOW` and `ROLE_SWING` as attribution fields only (S561-2, S561-3).

---

## 9. Multiple-testing ledger and promotion criteria

**New tested versions in this brief: 27.**
- Half-life selection: 8 stat cells (NCAAB pts, reb; NFL rec, rush; MLB K; NHL SOG, pts) plus the fixed DARKO rule on 5 cells, counted as 8 + 5 = 13.
- NHL against production: 3 arms.
- NHL leg tilts: 4 features × 2 regions = 8.
- NCAAB anchor: 2. NFL anchor: 3 positions + RB spread = 4. NHL anchor: 1.

The starter bands and terciles are descriptive. Together with CLA-189's section-A looks, the family "external model features A1–A4" now holds about 45 versions and 0 promotions.

**Promotion criteria for any S561 item** (all must hold; Blaine must sign off before live use):
1. Forward shadow on post-Dec 27 legs, opened only after Backtest 05 and with one untouched holdout slate set.
2. At least 300 settled legs on at least 10 dates in a market we can trade (Kalshi or Dabble, core 6 sports, NCAAB excluded for Kalshi).
3. Forward t ≥ 3.0 on paired Brier improvement against the mid, with date-clustered errors and Bonferroni-style adjustment for the ledger count.
4. The same sign in both halves of the forward window and in every sport where it is applied.
5. No worsening of 85c+ calibration (hit rate within 1 pp of the mid).
6. The shadow writer must show `snapshot_utc` < event start on 100% of rows.

---

## 10. Reproduction

All programs are single-line jq, run from the repository root. Bodies are in `CLA-561_scripts/README.md`. Files:

| File | Rows | Contents |
|---|---|---|
| `ew_ncaab.jsonl` | 39,128 | NCAAB player-game EW minutes and per-minute points/rebounds at 8 half-lives, starter share |
| `ew_nfl.jsonl` | 28,522 | NFL WR/TE/RB EW targets, yards/target, carries, yards/carry |
| `ew_mlb.jsonl` | 12,940 | MLB starts EW BF and K/BF |
| `ew_nhl.jsonl` | 19,161 | NHL EW SOG and points per game |
| `hl_ncaab.json`, `hl_nfl_rec.json`, `hl_nfl_rush.json`, `hl_mlb.json`, `hl_nhl.json` | 1 each | walk-forward selection results (§3.1) |
| `nhl_vs_prod.json` | 1 | §3.2 production comparison |
| `nhl_legs_raw.jsonl`, `nhl_legs_hl.jsonl`, `nhl_legs_tilt.json` | 2,429 / 2,126 / 1 | Kalshi NHL points legs, joined features, tilt results |
| `anchor_ncaab.jsonl`, `anchor_ncaab_wf.json`, `anchor_ncaab_wf_r2.json`, `anchor_ncaab_terciles.json` | 2,874 team-games / 1 / 1 / 1 | §4 NCAAB |
| `nfl_anchor_rows.jsonl`, `nfl_anchor_wf.jsonl`, `nfl_rb_spread_wf.json` | 19,908 / 3 / 1 | §4 NFL |
| `nhl_anchor_wf.json` | 1 | §4 NHL (under-powered) |
| `starter_bands_ncaab.json` | 1 | §5 |
| `cla561_feature_shadow.py` | — | unexecuted Python port of §7 |

**Traps met:**
- NCAAB tracker legs are game lines only, so there is no NCAAB player-leg test.
- `CLA-061_scripts/feat.jsonl` has no team ids. The favourite was identified by matching box-score team points to `(tot ± fm)/2`. `sp` is the favourite's margin, positive: mean `sp` 11.76 against mean final favourite margin 11.38. Of 2,112 lined games (4,224 team-games, Nov 3–Dec 23), 2,874 team-games (68%) were kept. The rest have no box in `ncaab_pg540`, no player with 5 prior games (early November), or a failed points match. These drops do not depend on the outcome.
- `nhl_ou.jsonl` starts Nov 27 and matches only 8 dates, so the NHL anchor is under-powered.
- Kalshi NHL leg codes carry a jersey number (`BUFJDOAN91`); strip digits before joining.
- A `cd` plus `>` redirect in one call is refused; use absolute paths.
