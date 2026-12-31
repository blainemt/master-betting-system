# 00_FBQ-GB200-009-R2 — GB-200 zero-miss refill pass 2: NHL 80–95% band situations

**Lane:** 00_FBQ-GB200-009-R2 (GB200-009 refill 2, A_band_situations, **NHL only**) · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no live-service edits.**

## Summary

- **Scope:** refill pass 2 on the prior GB200-009 / GB200-009-R1 NHL 80–95% lane. Read `GB200-009.md`, `00_FBQ-GB200-009-R1.md`, and the NHL sweep ledgers in `outputs/` (`leg_filter_scan_nhl.csv`, `leg_filter_eval.json`, `leg_filter_stability_discovery.csv`, agent37 wave17–24 T1/T5/T6/T7 NHL ledgers, including the T5 candidates `market=KXNHLGOAL|side=no` and T7 calibration-method cells), then ran (a) **pre-specified red-team checks** on the R1 and GB200-009 candidates and (b) **new discovery variants** on dimensions not tested in the original 445-variant scan or R1's 1,007-variant scan: player-prop threshold/bar (e.g. 2+ vs 3+ points), placement hour ET, slate size (games on the date), exact series, prop vs game market, and ticket size (construction metadata, caveated). Discovery = `is_holdout == 0` (1,013 legs, 168 games, 23 dates, 2026-10-29..12-27). Holdout = `is_holdout == 1` (42 legs, 17 games, 2 dates, 2026-12-28..29) was read once, after 10 R2 rules were frozen on discovery. No holdout outcome was used to pick, tune or drop a rule.
- **Variant count:** **1,091 new real-leg discovery variants** (28 one-way, 964 two-way, 99 targeted three-way; BH q=0.10 → **75 pass**, Bonferroni 0.05/m → **21 pass**, candidate_pass → **42**), plus **310 new supporting variants** (Kalshi NHL 85–95c: 20 one-way + 172 two-way, **0 BH**; role/minutes probe: 24 one-way + 94 two-way, **3 BH**), plus **34 pre-specified red-team checks** across R1 candidates, GB200-009 candidates, avoid-side decompositions, Kalshi and fs_parlay real-vig. Full ledger: `refill2_scan_ledger.csv`, `supporting_scan_ledger.csv`, `redteam_refill2.json`, `extra_checks.json`.
- **No NHL 80–95% filter is CONFIRMED on holdout in this refill.** Of 10 R2 frozen rules: **INCONCLUSIVE = 8, NOT CONFIRMED = 2, CONFIRMED = 0.** The 2-day holdout again contains **no player props** and only 4/42 model rows, so 7 of 8 keep rules and 1 avoid rule have holdout n=0–3. The two holdout-scorable rules (`avoid_game_markets`, `avoid_game_slate5_8`) both went the discovery direction on holdout but were not significant in discovery → NOT CONFIRMED.
- **Strongest new discovery signal — 3+ points player-prop threshold (`KXNHLPTS` suffix 3):** n=114, hit 94.7% vs price 89.6% (**+5.16c**, cluster p=0.013, 61 games, 13 dates, 3/3 folds +10.15c / +3.47c / +5.73c, leave-one-date-out +4.36c..+8.41c, non-fallback n=103 +4.87c, top date share 24%, top ticket share 9%). Combined variants (3+ & no-b2b n=87 +8.34c p=0.0000; 3+ & away n=47 +7.72c p=0.0004; 3+ & rest=2d n=57 +8.74c) pass BH and Bonferroni. **But it is NOT independently corroborated:** the Kalshi NHL 85–95c Points quote universe prices 3+ points at ask 91.1% and they hit only 88.0% (**-3.03c**, n=209, 87 games, p=0.25, Dec 2026 only), and fs_parlay real-vig has only 2 rows at line 2.5. The role probe (overlaps discovery) agrees (+6.73c, n=45, p=0.032). Treat as a forward-test hypothesis only.
- **R1 candidates survive discovery red-team but remain uncorroborated:** the **91c tick** is not a single-ticket artifact (top ticket 11%, top date 16%, excl fallback n=50 all hit, prop n=63 +7.41c, game n=10 10/10); Kalshi ask=91c only +1.75c (p=0.32), Kalshi Points-no 91c +2.91c (p=0.19), fs_parlay ask=0.91 +1.09c (n=25, p=0.85) → small, not significant elsewhere. **`n_tickets=1 & 83–86`** is mostly player-points 2+ NO in single-use tickets (pts2 n=74 +13.16c; game markets n=22 +2.23c p=0.76). **Start 20–21 ET away** is concentrated in one game (UTA @ VAN, 18/105 legs, 17%) and one team (UTA 21%); the home side is still -6.65c (n=113, p=0.077). **Weekend & 86–89** is 84% on two dates (11-28, 11-21). **`n_tickets 2–3 & model 90–95`** is 47% `cal_p==price` fallback (non-fallback n=46 +8.59c, fallback-only n=41 all hit) and 37% on 2026-12-21.
- **Prior GB200-009 red-team:** `prop_pts & model 90–95` survives excluding fallback (+6.79c, n=173) and both thresholds (pts2 +5.42c, pts3 +5.74c), and is stronger in `n_tickets>1` (+7.84c) than `n_tickets=1` (+4.24c) — the opposite split to the 83–86 cell. `prop_pts & 83–86` is entirely `n_tickets=1` (77 +13.29c vs 50 -0.16c). Opponent-b2b is 58% on 2026-11-28 and fragile (LOO +3.42c..+5.46c).
- **Avoid side:** no avoid cell passes BH or Bonferroni in any R2 family. Game-level markets (non-prop) in 80–95% are negative in all 3 folds (-3.37c / -2.37c / -1.26c, pooled -2.23c, p=0.45); game markets on 5–8 game slates -11.57c (n=53, p=0.0675, 7 dates); Kalshi `ask=89c & NHL Points` -10.43c (n=84, p=0.028, not BH); fs_parlay real-vig baseline itself is -3.79c vs ask (p=0.055). These are cautions, not confirmed avoid filters.
- **Bottom line for the 4:30 AM NHL ladder:** no confirmed 80–95% NHL filter. New R2 hypotheses to forward-test: 3+ points props (and their no-b2b / away slices), prop legs at the exact 91c tick, slate-size/model cells (date-concentrated), placed 12–14 ET vs opp-b2b (6 dates), and the construction-metadata `ticket_size 11–25 & gap 0–2c` cell. Unchanged watch-list cautions: spread/alt_spread, 92–95c sub-band, live/after-start, prop_ast, 80–83c, and now game-level markets on small slates. Do not deploy any of these as proven edges.

## Candidate filters (R2 frozen rules, scored once on holdout)

Verdict rule (same as prior lanes): **INCONCLUSIVE** if holdout n<10 or games<3 (or n=0); **CONFIRMED** if holdout holds, same sign as discovery, discovery `fold_stable`, and discovery cluster p<0.05; otherwise **NOT CONFIRMED**.

| Sport | Rule | Discovery n / hit / price / edge | Fold stability | Holdout n / hit / price / edge | Verdict |
|---|---|---|---|---|---|
| NHL | KEEP: `series=KXNHLPTS` AND threshold=3 (3+ points) | 114 / 94.7% / 89.6% / +5.16c (p=0.0132) | F1 20 +10.15c, F2 68 +3.47c, F3 26 +5.73c; 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | KEEP: 3+ points AND own team not on back-to-back | 87 / 97.7% / 89.4% / +8.34c (p=0.0000) | F1 20 +10.15c, F2 41 +9.12c, F3 26 +5.73c; 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | KEEP: 3+ points AND away team | 47 / 97.9% / 90.2% / +7.72c (p=0.0004) | F1 11 +9.18c, F2 27 +6.89c, F3 9 +8.44c; 2/2 valid stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | KEEP: prop leg AND exact price 91c | 63 / 98.4% / 91.0% / +7.41c (p=0.0000) | F1 4 +9.00c, F2 28 +9.00c, F3 31 +5.77c; 2/2 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | KEEP: `series=KXNHLPTS` AND exact price 91c | 46 / 100.0% / 91.0% / +9.00c (p=0.0000) | F1 4 +9.00c, F2 28 +9.00c, F3 14 +9.00c; 2/2 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | KEEP: ticket size 11–25 AND model gap 0–2c (strictly >0)** | 47 / 97.9% / 86.7% / +11.19c (p=0.0000) | F1 15 +7.87c, F2 21 +14.00c, F3 11 +10.36c; 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | KEEP: slate ≥9 games AND model 90–95c | 143 / 97.2% / 89.5% / +7.68c (p=0.0000) | F1 21 +7.00c, F2 101 +7.52c, F3 21 +9.10c; 3/3 stable; only 5 dates | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | KEEP: placed 12–14 ET AND opponent on back-to-back | 158 / 95.6% / 87.8% / +7.75c (p=0.0002) | F1 1 +13.00c, F2 129 +8.10c, F3 28 +5.96c; 2/2 valid stable; 6 dates | 3 / 100.0% / 91.0% / +9.00c (g=3) | INCONCLUSIVE |
| NHL | AVOID: game-level market (non-prop) in 80–95% band | 157 / 84.1% / 86.3% / -2.23c (p=0.4546) | F1 62 -3.37c, F2 19 -2.37c, F3 76 -1.26c; 3/3 same sign | 42 / 90.5% / 90.3% / +0.17c (g=17) | NOT CONFIRMED |
| NHL | AVOID: game-level market on a 5–8 game slate | 53 / 73.6% / 85.2% / -11.57c (p=0.0675) | F1 19 -9.53c, F2 0, F3 34 -12.71c; 2/2 valid same sign | 22 / 86.4% / 89.8% / -3.45c (g=7) | NOT CONFIRMED |

\*\* `ticket_size` (legs in the ticket the leg belongs to, from the full `real_distinct_legs.parquet`) is ticket-construction metadata, like `n_tickets` in R1 — not a pre-trade market situation. The frozen predicate uses gap strictly >0 (gap == 0 is the `cal_p == price` fallback; including it gave n=108, +1.94c, p=0.49). Treat this cell as a hypothesis only.

Holdout baseline: 42 legs, 17 games, hit 90.5% vs price 90.3% (**+0.17c**, game-cluster p=0.97). Holdout 42 rows are all game-level markets (team_total/alt_spread/total/spread), model coverage 4/42.

## Red-team of earlier candidates (discovery only; new checks)

| Earlier candidate | Prior result | New R2 check | Result |
|---|---|---|---|
| R1 `price=91c` tick | n=73, 98.6% vs 91.0%, +7.63c | decomposition / concentration | prop n=63 +7.41c; game n=10 10/10 hit; non-pts n=27 +5.30c (p=0.17); `n_tickets=1` n=42 42/42 hit vs `>1` n=31 +5.77c (p=0.086); excl fallback n=50 50/50; top ticket 11%, top date 16%, top game 6.8%; LOO date +7.36c..+9.00c. Kalshi ask=91c +1.75c (p=0.32); Kalshi Points-no 91c +2.91c (p=0.19); fs_parlay ask=0.91 +1.09c (n=25, p=0.85) → not a one-ticket artifact, but no significant independent support |
| R1 `n_tickets=1 & 83–86c` | n=104, 95.2% vs 84.1%, +11.08c | market mix | prop n=82 +13.45c (p=0.0000) vs game n=22 +2.23c (p=0.76); mostly PTS2 NO (n=74 +13.16c); non-pts n=27 +4.78c (p=0.44); top date 20%, LOO +9.89c..+11.99c; `n_tickets=1` all bands n=530 +2.27c (p=0.115) → signal is player-points 2+ props in single-use tickets, not game markets |
| R1 `start hour ET 20–21 & away` | n=105, 96.2% vs 88.1%, +8.09c | team/game/date concentration | prop n=100 +7.90c, game n=5; side no n=104 +8.08c; top game 26DEC21UTAVAN 17% (18 legs), top team UTA 21% (22 legs), top date 2026-12-21 17%; home side n=113 -6.65c (p=0.077); all 20–21 starts n=248 +0.52c (p=0.76) → edge is the away side of 20–21 starts, concentrated in one UTA@VAN game |
| R1 `weekend & 86–89c` | n=63, 96.8% vs 87.2%, +9.63c | date mix | only 5 dates: 2026-11-28 (28) + 2026-11-21 (25) = 84%; LOO +7.17c..+12.74c (only drops one date at a time) → date-concentrated, not confirmed |
| R1 `n_tickets 2–3 & model 90–95` | n=87, 98.9% vs 90.6%, +8.28c | fallback split | 47.1% `cal_p==price` fallback; non-fallback n=46 +8.59c (p=0.0009); fallback-only n=41 41/41 hit; 37% on 2026-12-21 → fallback-contaminated + date-concentrated |
| GB200-009 `prop_pts & model 90–95` | n=207, 95.7% vs 90.1%, +5.53c | fallback / threshold / n_tickets | fallback 16.4%; non-fallback n=173 +6.79c (p=0.0000); pts2 n=149 +5.42c (p=0.006), pts3 n=57 +5.74c (p=0.028); `n_tickets=1` n=133 +4.24c (p=0.038) vs `>1` n=74 +7.84c (p=0.0002); 29% on 2026-11-28; LOO +4.99c..+6.80c → survives discovery checks, holdout n=0, Kalshi Points-NO contradicts (-0.90c from R1) |
| GB200-009 `prop_pts & 83–86c` | n=127, 92.1% vs 84.1%, +7.99c | threshold × n_tickets | `n_tickets=1` n=77 +13.29c (pts2 74 +13.16c) vs `>1` n=50 -0.16c (p=0.97); 23% on 2026-12-03; pts3 n=9 9/9 → same ticket-structure dependence as R1 |
| GB200-009 `opp_b2b` / `band86–89 & opp_b2b` | n=204 +4.99c / n=46 +10.72c | date/team concentration | opp_b2b 58.3% on 2026-11-28 (F1 n=1, F2 +6.46c, F3 +1.0c), top team CAR 11%, LOO +3.42c..+5.46c; band86–89 & opp_b2b 56.5% on 11-28, LOO +8.15c..+12.83c, top team PHI 13% → still date-concentrated / fragile |
| GB200-009 AVOID `spread/alt_spread` | n=48, -6.77c, 2/2 folds | side/band split | all side=no; band<86 -7.46c (n=24), band≥86 -6.08c (n=24); folds -12.0c / +14.3c / -9.8c (F2 positive, n=7); LOO -10.39c..+1.78c → unstable, not significant |
| GB200-009 AVOID `92–95c` | n=204, -0.80c | prop/game split | prop n=181 -0.20c (p=0.92), game n=23 -5.57c (p=0.41); 52% fallback; LOO -1.26c..+0.20c → weak/unstable |
| GB200-009 AVOID `live` | n=66, -2.56c | prop/game + LOO | prop n=35 -1.77c, game n=31 -3.45c; top date 12-16 35%; LOO -5.41c..+0.34c → unstable |

## New discovery variants — real NHL 80–95% legs (1,091 variants, BH/Bonferroni applied)

Family multiple-testing: 1,091 variants with valid cluster p; BH q=0.10 → **75 pass**; Bonferroni alpha 4.58e-05 → **21 pass**; candidate_pass (BH + fold-stable + usable + |edge|≥1.5c + n≥40 + games≥10) → **42**. All 42 candidates are keep cells; **no avoid cell passes BH or Bonferroni**. Top 1-way cells on the new dimensions:

| Rule | n | Hit | Price | Edge | Cluster p | Games | Dates | Folds (same/valid) | BH | Bonf |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| f_prop_bar=3+ (= `f_prop_thr=PTS3`) | 114 | 94.7% | 89.6% | +5.16c | 0.0132 | 61 | 13 | 3/3 stable | N | N |
| f_ticket_size=<=10 | 89 | 91.0% | 86.8% | +4.18c | 0.2217 | 50 | 13 | 2/3 unstable | N | N |
| f_ticket_size=26–45** | 444 | 91.2% | 87.4% | +3.82c | 0.0051 | 120 | 16 | 3/3 stable | Y | N |
| f_placed_hour=12–14 ET | 475 | 91.2% | 87.6% | +3.58c | 0.0417 | 83 | 11 | 2/3 unstable (F3 -0.94c) | N | N |
| f_slate_size=9+ | 568 | 90.0% | 87.0% | +2.93c | 0.0373 | 104 | 9 | 2/3 unstable (F1 -2.60c) | N | N |
| f_series=KXNHLGOAL | 155 | 92.3% | 89.5% | +2.77c | 0.2495 | 21 | 7 | 1/2 unstable | N | N |
| f_prop_thr=GOAL1 | 142 | 91.6% | 89.2% | +2.34c | 0.3713 | 21 | 7 | 1/2 unstable | N | N |
| f_series=KXNHLPTS | 639 | 89.5% | 87.2% | +2.27c | 0.0987 | 106 | 14 | 2/3 unstable | N | N |
| f_is_prop=prop | 856 | 89.8% | 87.9% | +1.89c | 0.1294 | 113 | 16 | 2/3 unstable | N | N |
| f_prop_thr=PTS2 | 516 | 88.6% | 86.8% | +1.82c | 0.2776 | 105 | 13 | 2/3 unstable | N | N |
| f_slate_size=1–4 | 253 | 88.5% | 88.6% | -0.10c | 0.9690 | 29 | 9 | 1/3 unstable | N | N |
| f_slate_size=5–8 | 192 | 86.5% | 88.4% | -1.91c | 0.5057 | 35 | 7 | 2/2 stable (negative) | N | N |
| f_is_prop=game | 157 | 84.1% | 86.3% | -2.23c | 0.4546 | 87 | 16 | 3/3 stable (negative) | N | N |
| f_ticket_size=11–25** | 231 | 84.0% | 86.8% | -2.83c | 0.2291 | 76 | 13 | 2/3 unstable | N | N |
| f_series=KXNHLAST | 62 | 87.1% | 91.3% | -4.21c | 0.4174 | 12 | 5 | 1/1 | N | N |
| f_series=KXNHLSPREAD | 48 | 79.2% | 85.9% | -6.77c | 0.2870 | 42 | 14 | 2/2 stable (negative) | N | N |

\*\* Ticket size is non-monotonic (≤10 +4.18c, 11–25 -2.83c, 26–45 +3.82c, 46+ -0.57c) → construction-metadata pattern, not a clean situation effect.

Top BH/Bonferroni-passing cells (all keep; underlying ideas collapse to 5 clusters):

| Rule | n | Hit | Price | Edge | p | Dates | Folds (same/valid) | BH | Bonf |
|---|---:|---:|---:|---:|---:|---:|---|---|---|
| `f_ticket_size=11–25 AND f_gap=0..2c` (strict gap) | 47 | 97.9% | 86.7% | +11.19c | 0.0000 | 7 | 3/3 | Y | Y |
| `f_series=KXNHLTOTAL AND f_ticket_size=26–45` | 42 | 97.6% | 87.0% | +10.60c | 0.0002 | 9 | 2/2 | Y | Y |
| `f_prop_thr=PTS3 AND f_start_et=18–19` | 45 | 100.0% | 90.1% | +9.93c | 0.0000 | 10 | 1/1 | Y | Y |
| `f_series=KXNHLPTS AND f_price_cent=91c` | 46 | 100.0% | 91.0% | +9.00c | 0.0000 | 8 | 2/2 | Y | Y |
| `f_prop_thr=PTS3 AND f_rest=2d` | 57 | 98.2% | 89.5% | +8.74c | 0.0000 | 10 | 3/3 | Y | Y |
| `f_prop_thr=PTS3 AND f_b2b=no_b2b` | 87 | 97.7% | 89.4% | +8.34c | 0.0000 | 13 | 3/3 | Y | Y |
| `f_ticket_size=11–25 AND f_gap=2..5c` (AVOID hint) | 33 | 69.7% | 86.9% | -17.21c | 0.0434 | 5 | 2/2 | N | N |
| `f_prop_bar=game AND f_slate_size=5–8` (AVOID hint) | 53 | 73.6% | 85.2% | -11.57c | 0.0675 | 7 | 2/2 | N | N |

The 5 underlying new ideas: (1) **3+ points threshold** (prop_thr=PTS3 / prop_bar=3+; folds 3/3 and LOO stable but Kalshi Points quotes contradict); (2) **exact 91c tick refinement** (prop 91c, KXNHLPTS 91c — carries R1's 91c signal); (3) **ticket size cells** (construction metadata; non-monotonic; caveat); (4) **slate ≥9 games with model 90–95** (n=143 +7.68c, 3/3 folds, but only 5 dates); (5) **placed hour 12–14 ET with opponent b2b** (n=158 +7.75c, 6 dates; 1-way placed hour itself fails F3).

## Supporting universes (reported separately; never pooled with real ticket legs)

**Kalshi NHL 85–95c quote universe** (`kalshi_legs_85_95.csv.gz`, 2,203 quotes, 373 games, Oct 21–Dec 26 2026, no holdout). New R2 cells: 20 one-way + 172 two-way on exact ask tick, quotes-per-game, day-of-week, mid-price band. **0 BH pass**; 0 Bonferroni. One-way: tick 87c +2.20c (p=0.31), 91c +1.75c (p=0.32), 94c -4.24c (p=0.078), qpg 4–5 +2.84c (p=0.14), weekend -0.13c. Top uncorrected 2-way: weekend & Spread +6.64c (n=102, p=0.0028), tick 87c & Spread +8.83c (n=48, p=0.0040), qpg 4–5 & Spread +7.06c (n=98, p=0.0064); avoid hint tick 89c & NHL Points -10.43c (n=84, p=0.028, thr2 -9.27c, thr3 -19.0c). **Threshold check:** Kalshi Points `suffix=3` (3+ points NO) n=209, hit 88.0% vs ask 91.1% = **-3.03c** (p=0.25, 87 games, Dec 2026); `suffix=2` n=848 -0.28c. This does **not** corroborate the real-leg 3+ points keep signal (direction is opposite, not significant).

**Role/minutes probe** (`real_legs_preholdout.jsonl`, 621 legs, 71 games, Dec 2–27; **overlaps discovery, NOT independent, no holdout**). New dims: `l10_reach`, `season_min`, position, ticket reuse, p_source, prop bar. 118 variants; 3 BH (all 2-way): `l10_reach 0.2 & 90–95c` (n=31, 100%, +8.35c), `season_min 15–18 & 80–85c` (n=41, +15.39c), `prop_bar 2+ & 80–85c` (n=74, +9.58c). One-way: prop bar 3+ n=45, 95.6% vs 88.8%, **+6.73c** (p=0.032, 27 games) — agrees with the real-leg 3+ points direction but is not independent; position L -5.09c (p=0.25); season_min 21+ -5.59c (p=0.33); p_source fallback -1.27c.

**Historical real-vig check** (`fs_parlay_legs.parquet`, NHL 80–95, `price_source=book_contract`, `fair < ask`, NOT Kalshi, mostly 2023-24; n=427, 88 games; 14 rows 2024-25+). Baseline 84.3% vs ask 88.1% = **-3.79c** (p=0.055), vs fair +1.65c. New checks: ask=0.91 exact n=25 +1.09c (p=0.85); ask=0.93 n=61 -1.27c; line 0.5 n=28 -13.07c (p=0.18); line 1.5 n=391 -2.74c (p=0.17); line 2.5 n=2 (0/2 hit) — **too few rows to test the 3+ points line**. No independent support for the R2 keep candidates; consistent mild overpricing of 80–95% NO props vs book ask.

## Data traps and caveats

1. **Tiny, game-market-only holdout:** 42 legs / 17 games / 2 dates; zero player props; model coverage 4/42. All 3+ points and 91c-prop rules have holdout n=0. Their INCONCLUSIVE verdict is structural, not evidence against them.
2. **Prop threshold from ticker suffix:** `KXNHLPTS` suffix 2 = 2+ points, 3 = 3+ points (1 = 7 rows, 4 = 2 rows); `KXNHLGOAL` 1/2 = 1+/2+ goals; `KXNHLAST` 1/2. 3+ points is n=114 discovery and only 3+ suffix is 114; the same player population priced at 2+ vs 3+ is not directly comparable across prices — but the 3+ legs hit 94.7% at mean price 89.6% while 2+ legs hit 88.6% at 86.8%.
3. **Fallback contamination (`cal_p == price`):** 274/1,013 discovery rows have gap=0. `n_tickets 2–3 & model 90–95` is 47% fallback; `92–95c` is 52% fallback; `ticket_size 11–25 & gap 0–2c` only works with gap strictly >0; the frozen predicate excludes gap=0.
4. **Construction metadata:** `n_tickets` (R1) and `ticket_size` (R2) are ticket-construction fields, not pre-trade market situations. `ticket_size` is non-monotonic and cannot be used as a pre-trade filter without a proxy.
5. **Date/game concentration:** weekend & 86–89 (84% two dates), start 20–21 away (17% one game, 17% one date), `n_tickets 2–3 & model` (37% one date), slate ≥9 (5 dates), b2b/opp_b2b (58% 2026-11-28), 91c (16% top date). Leave-one-date-out is necessary but not sufficient when folds align with dominant dates.
6. **No avoid signal survives multiple testing:** all R2 avoid cells are uncorrected; `avoid_game_markets` and `avoid_game_slate5_8` failed on holdout (NOT CONFIRMED).
7. **No synthetic-ask / maker ROI claims:** no ROI/EDGE=True claim is made; all numbers are mean(hit − price) on real ticket legs or real-vig `fs_parlay` rows (`fair < ask` gated). Kalshi quote-universe edges are mean(hit − ask).
8. **No sport pooling:** every analysis is NHL only; Kalshi, fs_parlay and role-probe universes are reported separately and never pooled with real ticket legs.
9. **Protected flag / period / spread size** remain untestable in NHL real legs (`prot` all False, `period` all full, `abs_spread` almost constant 1.5).
10. **Sweep ledgers read, not re-run:** agent37 wave17–24 NHL T1/T5/T6/T7 ledgers and the GB200-009 outputs (`leg_filter_scan_nhl.csv`, `leg_filter_eval.json`, `leg_filter_stability_discovery.csv`) were read for coverage. Their only NHL candidates are T5 `market=KXNHLGOAL|side=no` (real, n=102, +3.02c in confirm window) and T7 calibration-method cells on hist; neither was re-tested identically here. R2's `KXNHLGOAL` 1-way (+2.77c, n=155, p=0.25) is directionally consistent but not significant.

## Evidence / files

Work directory: `research/freebuff_runs/gb200_009_refill2_nhl_band_situations_work/`

| File | Content |
|---|---|
| `scan_refill2.py`, `refill2_scan_ledger.csv`, `refill2_scan_meta.json`, `refill2_scan.out` | New discovery scan: 1,091 variants, cluster p, date p, folds, BH/Bonferroni; new features (prop threshold/bar, placed hour ET, slate size, series, ticket size) |
| `scan_refill2.py` (red-team section), `redteam_refill2.json` | Pre-specified red-team checks on R1/GB200-009 candidates, avoid decompositions, new-feature checks, Kalshi and fs_parlay checks |
| `extra_checks.py`, `extra_checks.json`, `extra_checks.out` | 3+ points detail; Kalshi Points threshold 2 vs 3 and tick tables; role-probe bar detail |
| `supporting_scan_ledger.csv`, `supporting_meta.json` | Supporting new variants: Kalshi (192) + role probe (118), BH per family |
| `freeze_holdout_refill2.py`, `frozen_refill2_rules.json`, `holdout_refill2_eval.json`, `holdout_refill2.out` | 10 R2 rules frozen on discovery; single holdout scoring pass |

Inputs read (read-only): `inputs/real_distinct_legs.parquet`, `inputs/kalshi_legs_85_95.csv.gz`, `inputs/fs_parlay_legs.parquet`, `inputs/real_legs_preholdout.jsonl` (NHL rows only). Prior reports `GB200-009.md`, `00_FBQ-GB200-009-R1.md` read; no `.db` files opened; no live services or running processes touched; no bets/orders; no commits; no existing report overwritten. Existing reports `GB200-009.md` and `00_FBQ-GB200-009-R1.md` are unchanged.

## Recommended next steps

1. Forward-test the 3+ points threshold (`KXNHLPTS` suffix 3) on fresh slates and on the Kalshi quote universe when it includes enough 3+ points quotes; the current Kalshi edge is negative (-3.03c, not significant), so do not deploy without reconciliation.
2. Keep 91c tick and 3+ points as hypothesis filters only; require multi-week replication before any ladder use.
3. Extend the holdout to slates that actually contain player props and fresh model coverage before judging prop-dependent rules.
4. Track the hit rates of `slate ≥9 & model 90–95` and `placed 12–14 ET & opp_b2b` forward (both are date-limited) and re-check after multi-week data.
5. Keep game-level markets, 5–8 game slates, spread/alt_spread, 92–95c, live/after-start, prop_ast and 80–83c as watch-list cautions only; none is confirmed.
