# GB200-007-R2 refill2 — Refill pass 2 (R2): NBA minutes/role, rest, schedule density and blowout on 80–95% legs

**Lane:** G_minutes_rest (NBA only) · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB/API calls, no git push.**

## Summary

- **Scope & data:** NBA only (`sport == "nba"`), real Kalshi ticket legs in the 80–95% band (`0.80 <= price < 0.95`). Discovery (`is_holdout == 0`, 2026-10-21..2026-12-27): **4,208 legs, 263 games, 37 slate dates** (folds F1/F2/F3 = 1,279/1,177/1,752). Holdout (`is_holdout == 1`, 2026-12-28..2026-12-29): **240 legs, 10 games, 2 dates**, scored once after freezing. Independent quote universe: `kalshi_legs_85_95.csv.gz` NBA **13,615 quotes / 393 games / 55 dates (Oct 21–Dec 26 2026; no holdout rows)**. Multi-season synthetic descriptive: `fs_parlay_legs.parquet` NBA **224,180** eligible rows.
- **Variant count:** **107 formal new-variant discovery tests** (110 defined; 3 empty masks skipped) across 6 families (25 triple band×role×rest + 22 role×density + 21 band×density + 18 market×density + 12 spread×situational + 9 meta role×rest). BH q=0.10 passes: **0** (smallest BH q = **0.178**); Bonferroni (alpha=0.05/107 = **0.000467**) passes: **0**; fold-stable: **36/107**. Overlap audit: **3 of 107 are exact re-tests of supervisor-sweep depth≤2 cells** (flagged below) → **104 net-new**; 0 rule-string duplicates vs pass1/pass2 ledgers. Supporting/replication: **21** Kalshi quote-universe variants (of which **3 are labeled pass2 replications** with identical masks → 18 net-new; 0 BH, 6 fold-stable), **14** FS descriptive synthetic-only variants (5 BH-pass *within the descriptive family only*; no edge/ROI claim), **1** real-vig baseline row, **34** red-team diagnostics of pass2 top signals, **10** post-game blowout diagnostic rows. Frozen holdout evaluations: **33 rules** (15 candidates + 18 references), scored once; holdout BH passes: **0/33**.
- **No new candidate is CONFIRMED on holdout.** Of the 15 frozen discovery candidates: **CONFIRMED = 0, NOT CONFIRMED = 1, INCONCLUSIVE = 14**. References: 12 NOT CONFIRMED, 6 INCONCLUSIVE. No discovery variant passed BH/Bonferroni (smallest BH q = 0.178), so under the pre-declared verdict rule no candidate can be CONFIRMED regardless of holdout direction. Holdout disclosure: this is the **3rd lane look** at the Dec 28–29 holdout (pass1, pass2, refill2); candidates were frozen (SHA-256 `6ad5001bc11ff61a9c5cda55f973daf5cd91cbbbf74d5e1ab4729a1263382ee7`) before this stream's single holdout scoring pass.
- **Baseline (80–95% band):** discovery hit **88.19%** vs price **88.52%** (edge **−0.33c**, p_cons=0.570); holdout hit **92.08%** vs **90.27%** (edge **+1.82c**, p_cons=0.587, 10 games).
- **Strongest new discovery signals — all fail multiplicity and/or holdout:**
  - **Unstable/sometimes-starter triples (NEW, dominant pattern):** `P8085 & home & start_sometimes` **59.65%** vs 82.33% (**−22.68c**, n=57, p=0.0017, BH q=0.178, 3/3 folds); `P8085 & start_sometimes & rest2` **−20.14c** (n=58, p=0.011); `props & start_sometimes & rest3+` **−9.49c** (n=160, p=0.013); `rest_diff>=1 & start_sometimes` **−9.93c** (n=117, p=0.019); `abs_spread<=4 & start_sometimes` **−6.93c** (n=229, p=0.046); `P8590 & start_sometimes & rest3+` **−13.16c** (n=50, p=0.052). All fold-stable. **Holdout n=0–5 for every triple → all INCONCLUSIVE.** The single-holdout look for the underlying pass2 atom already reversed (`start_strict` +5.17c, n=23 → NOT CONFIRMED); the red-team month split below shows the effect is December-heavy.
  - **Keep-direction nearest miss:** `min_trend_l10>=3 & b2b` (minutes trend up ≥3 over last 10, on a back-to-back) **+5.02c** (n=116, 23 games, 93.97% vs 88.95%, p=0.101, 3/3 folds) → **holdout +10.25c (n=12, 3 games, same sign)** → **NOT CONFIRMED** (fails discovery BH). This is the **only** candidate whose holdout direction replicated with holdout n≥10 and games≥3.
  - **`abs_spread<=4 & three_in_four`** **+4.03c** (n=292, 22 games, 92.47% vs 88.43%, p=0.038, 3/3 folds) → holdout n=23 but **1 game**, −16.26c (reversed) → **INCONCLUSIVE** by the games≥3 rule. Do not use.
  - **Density/role avoids (smaller):** `prop_pts & away_streak_ge2` −5.39c (n=193, p=0.067); `P8590 & |l5-season|>=5` −5.77c (n=165, p=0.076); `opp_rested3 & start_sometimes` −5.65c (n=161, p=0.129); `props & l5<25 & rest3+` −3.80c (n=232, p=0.139). All fold-stable, all holdout n=2–7 → INCONCLUSIVE.
- **Red-team of pass2 top signals (discovery robustness, 34 rows):** leave-one-game-out / leave-one-date-out keep the sign of all 6 pass2 signals (worst edges: `start_strict` −5.13/−5.34c; `P8085 & start_strict` −19.09/−20.64c; `sp[6,12) & prop_pts` −6.37/−6.53c; `aws & b2b` +5.72/+5.53c; `min_accel<=−2` +4.09/+4.08c; `RT price<0.85 & low role` −11.36/−11.61c). Threshold sweep: `start_rate in (0,cut]` negative at every cut 0.25/0.4/0.5/0.6/0.75 (−2.04/−4.59/−4.75/−4.07/−3.30c), strongest at 0.4–0.6; the `P8085` cell is −14 to −18c at every cut. Both 80–85 sub-cells negative (`[0.80,0.825)` −18.87c, `[0.825,0.85)` −17.64c) → not one price point. Complement (`start>0.5 or NaN`, n=3,623) **+0.38c ns** → the discovery differential is real. Player concentration: 178 players, top-5 share 15.0%; leave-one-player-out worst −5.09c (Max Strus) → not one player. Within-mtype: negative in all four prop types (pts −8.23c p=0.051, ast −6.03c, reb −2.95c, 3pt −1.73c) → not prop-mix. **Month split caveat:** `start_strict` Oct+Nov −1.70c (p=0.70) vs **Dec −5.37c (p=0.0086)**; `P8085 & start_strict` Oct+Nov −8.91c (n=22) vs **Dec −21.07c (n=75, p=0.003)**; `min_accel<=−2` positive only in Dec (+4.02c) and ~0 in Oct+Nov. So the pass2 role signal is **December-heavy**, which plus the reversed holdout keeps it a **soft risk caution only**.
- **Supporting independent replication — Kalshi 85–95 quote universe (21 variants):** baseline **13,615** quotes, hit 89.18% vs ask 90.35% (−1.17c ask, −0.14c mid). **0/21 pass BH q=0.10; 6 fold-stable.** Strongest new cells: `K: ask>=0.90 & rest_diff>=1` **−2.55pp vs ask / −1.37pp vs mid** (n=963, 50 games, p=0.015, 3/3 folds); `K: quote<60m & rest_diff>=1` **−1.92pp / −0.75pp** (n=1,657, p=0.023, fold-stable); `K: Spread & rest_s==2` −3.92pp / −3.25pp (n=574, p=0.134); `K: Spread & rest_diff>=1` −4.88pp / −4.15pp (n=246); `K: props & rest_diff>=1` −1.42pp (n=1,445, fold-stable). Three rules are **labeled replications of pass2 masks** (identical n/hit/price): `rest_diff>=2` ≡ pass2 `rest_adv2` (n=254, −1.93pp, fold-stable), `away & b2b` ≡ `b2b_road` (n=402, −2.08pp), `Total & game any_b2b_s` ≡ `total & game any_b2b` (n=1,058, −2.50pp). Net: the rest-advantage caution from pass2 echoes across independent quote cells; still no BH pass.
- **FS multi-season descriptive check (synthetic zero-vig gate — NO ROI/edge claim):** in `translated_main_fair` (fair==ask), **5/14** variants BH-pass *within the descriptive family*: `f_n_prior<=15 & f_b2b` **−3.68pp** (n=3,195, p=2.1e-6, 3/3 seasons); `f_tz<=-1 & f_pct_min24<0.5` **−3.38pp** (n=3,478, p=9.3e-5, 3/3); `f_b2b & f_pct_min20<0.5` −1.58pp (n=6,806, p=0.020, 3/3); `f_three_in_four & f_pct_min20<0.5` −1.52pp (n=10,893, p=0.002, 3/3); `f_travel>=500 & f_pct_min24<0.5` −0.86pp (n=27,079, p=0.011, 3/3). Pattern: **thin-history / low-minute roles hit below fair across all 3 seasons** — descriptive structural differences only, no bet sizing.
- **Post-game blowout diagnostic (not a pregame filter):** blowout (20+ margin) incidence by pregame segment: `l5<25` **27.8%** and `start_sometimes` **26.8%** vs all-band **21.1%**; **b2b is LOWER (19.3%)** — rest does not raise blowout rate. Inside blowouts vs outside: `start_sometimes` 79.0% vs 85.7%; `b2b` 80.5% vs 90.3%; `P8085` 71.7% vs 81.9%. Low-minute/unstable roles get hurt most in blowouts, but the **pregame spread still does not cleanly separate them** (consistent with pass2).

## Data and method

- **Sport filter:** NBA only; no other sport pooled. **Band:** `0.80 <= price < 0.95` (0.95 exact excluded), matching GB200-001/007.
- **ET slate-date joins:** the 2026-27 regular-season schedule was converted from UTC to **America/New_York** `slate_date` before deriving team schedule features (same validated `common_r3` pipeline as pass2: derived `rest_s` matched provided `rest_days` 99.06% and `b2b_s` 100.00% on discovery prop legs; `three_in_four` count 954).
- **New pregame-knowable features this pass:** finer role×density composites — start-rate role bands (`start_sometimes` = started some but not most of last 10), minutes-trend atoms (`min_accel = l5−l10`, `min_trend_l10 = l10−season`, `|l5−season|`, `l5<25`, `base_n<=10`), schedule/travel atoms (`away_streak_ge2/3`, `opp_rested3`, `rest_diff`, `next_short`, `three_in_four`, `rest2`/`rest3+`), price×role×rest triples, spread×situational cells (`abs_spread<=4` × rest/role/3-in-4), market×density (`mtype × away_streak / |l5−season| / l5 bands`). All filters pregame-known only; post-game `act_min`, `blowout20`, `game_margin` used only in the blowout diagnostic.
- **Inference & multiplicity:** edge = mean(hit) − mean(price); game-cluster and date-cluster robust t p plus exact binomial p vs mean price; `p_cons` = max of the three. BH q=0.10 and Bonferroni (alpha=0.05/107 = 0.000467) applied across the formal new-variant family; supporting families labelled separately (Kalshi m=21, FS descriptive m=14, red-team diagnostics not in the BH family). Fold-stable requires ≥2 valid folds (n≥5), all same sign, min |edge|≥0.5c.
- **Frozen selection/verdict:** discovery n≥30, games≥8, |edge|≥1c, fold-stable; top 15 by `p_cons` frozen before holdout (SHA-256 `6ad5001bc11ff61a9c5cda55f973daf5cd91cbbbf74d5e1ab4729a1263382ee7`) plus 18 reference rules (pass2/pass1 signals + band baselines + core atoms). Holdout verdict: INCONCLUSIVE if holdout n<10 or games<3; else CONFIRMED only if discovery BH q≤0.10 pass AND fold-stable AND same sign with |holdout edge|≥0.5c AND holdout n≥10 & games≥3; otherwise NOT CONFIRMED.

## Baseline: NBA 80–95% band

| Sport | Sample | n | Games | Dates | Hit | Price | Edge | p_cons |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | Discovery | 4,208 | 263 | 37 | 88.19% | 88.52% | -0.33c | 0.570 |
| NBA | Holdout | 240 | 10 | 2 | 92.08% | 90.27% | +1.82c | 0.587 |

Discovery sub-bands: 80–85 hit 80.15% vs 82.26% (−2.11c, n=786); 85–90 87.41% vs 87.15% (+0.26c, n=1,430); 90–95 91.92% vs 91.98% (−0.06c, n=1,992). Holdout sub-bands: 80–85 n=7 (+17.71c), 85–90 n=70 (+1.10c), 90–95 n=163 (+1.44c).

## Candidate filters (frozen pre-holdout; scored once on holdout)

| Sport | Dir | Rule | Discovery n | Discovery hit | Discovery price | Discovery edge | Fold stability (F1 / F2 / F3) | Holdout n | Holdout hit | Holdout price | Holdout edge | Verdict |
|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| NBA | avoid | `P8085 & home & start_sometimes` | 57 | 59.65% | 82.33% | -22.68c | 3/3 same sign (F1 n=17 -17.65c, F2 n=10 -22.80c, F3 n=30 -25.50c) | 0 | n/a | n/a | n/a | **INCONCLUSIVE** |
| NBA | avoid | `P8085 & start_sometimes & rest2` | 58 | 62.07% | 82.21% | -20.14c | 3/3 same sign (F1 n=18 -20.61c, F2 n=16 -7.88c, F3 n=24 -27.96c) | 0 | n/a | n/a | n/a | **INCONCLUSIVE** |
| NBA | avoid | `props & start_sometimes & rest3+` | 160 | 79.38% | 88.87% | -9.49c | 3/3 same sign (F1 n=32 -9.44c, F2 n=71 -8.32c, F3 n=57 -10.98c) | 2 | 100.00% | 90.50% | +9.50c | **INCONCLUSIVE** |
| NBA | avoid | `rest_diff>=1 & start_sometimes` | 117 | 79.49% | 89.42% | -9.93c | 3/3 same sign (F1 n=29 -11.66c, F2 n=34 -5.03c, F3 n=54 -12.09c) | 5 | 100.00% | 90.80% | +9.20c | **INCONCLUSIVE** |
| NBA | keep | `abs_spread<=4 & three_in_four` | 292 | 92.47% | 88.43% | +4.03c | 3/3 same sign (F1 n=55 +6.98c, F2 n=50 +10.22c, F3 n=187 +1.51c) | 23 | 73.91% | 90.17% | -16.26c | **INCONCLUSIVE** (1 game) |
| NBA | avoid | `abs_spread<=4 & start_sometimes` | 229 | 81.66% | 88.59% | -6.93c | 3/3 same sign (F1 n=49 -0.69c, F2 n=96 -5.98c, F3 n=84 -11.67c) | 3 | 100.00% | 90.33% | +9.67c | **INCONCLUSIVE** |
| NBA | avoid | `P8590 & start_sometimes & rest3+` | 50 | 74.00% | 87.16% | -13.16c | 3/3 same sign (F1 n=12 -12.25c, F2 n=23 -13.26c, F3 n=15 -13.73c) | 1 | 100.00% | 88.00% | +12.00c | **INCONCLUSIVE** |
| NBA | avoid | `prop_pts & away_streak_ge2` | 193 | 82.90% | 88.29% | -5.39c | 3/3 same sign (F1 n=45 -0.84c, F2 n=59 -5.54c, F3 n=89 -7.58c) | 7 | 100.00% | 90.57% | +9.43c | **INCONCLUSIVE** |
| NBA | avoid | `P8590 & |l5-season|>=5` | 165 | 81.21% | 86.98% | -5.77c | 3/3 same sign (F1 n=40 -6.90c, F2 n=43 -3.23c, F3 n=82 -6.55c) | 4 | 100.00% | 87.50% | +12.50c | **INCONCLUSIVE** |
| NBA | keep | `min_trend_l10>=3 & b2b` | 116 | 93.97% | 88.95% | +5.02c | 3/3 same sign (F1 n=18 +10.22c, F2 n=7 +11.29c, F3 n=91 +3.51c) | 12 | 100.00% | 89.75% | +10.25c | **NOT CONFIRMED** (no BH pass) |
| NBA | keep | `P8590 & min_accel<=-2` | 113 | 92.04% | 86.93% | +5.11c | 3/3 same sign (F1 n=24 +9.13c, F2 n=40 +7.55c, F3 n=49 +1.14c) | 1 | 0.00% | 89.00% | -89.00c | **INCONCLUSIVE** |
| NBA | avoid | `opp_rested3 & start_sometimes` | 161 | 83.23% | 88.88% | -5.65c | 3/3 same sign (F1 n=34 -3.35c, F2 n=67 -6.60c, F3 n=60 -5.90c) | 2 | 100.00% | 89.00% | +11.00c | **INCONCLUSIVE** |
| NBA | avoid | `props & l5<25 & rest3+` | 232 | 84.91% | 88.72% | -3.80c | 3/3 same sign (F1 n=58 -8.52c, F2 n=94 -2.85c, F3 n=80 -1.50c) | 4 | 100.00% | 91.25% | +8.75c | **INCONCLUSIVE** |
| NBA | avoid | `|l5-season|>=5 & b2b` | 71 | 84.51% | 89.63% | -5.13c | 3/3 same sign (F1 n=13 -12.08c, F2 n=2 +9.50c, F3 n=56 -4.04c) | 5 | 100.00% | 92.00% | +8.00c | **INCONCLUSIVE** |
| NBA | avoid | `P9095 & start_sometimes & rest3+` | 83 | 86.75% | 92.01% | -5.27c | 3/3 same sign (F1 n=11 -1.36c, F2 n=45 -5.29c, F3 n=27 -6.81c) | 1 | 100.00% | 93.00% | +7.00c | **INCONCLUSIVE** |

Candidate verdict counts: **CONFIRMED = 0, NOT CONFIRMED = 1, INCONCLUSIVE = 14**. No candidate passed discovery BH q=0.10 (smallest BH q = 0.178), so none can be CONFIRMED under the pre-declared rule. Holdout n<10 or games<3 is INCONCLUSIVE by rule. Reference-rule holdout results: 12 NOT CONFIRMED (incl. `start_strict` +5.17c n=23, `P1 start<=0.5` +7.05c n=37, `three_in_four` −3.21c n=100, `b2b` −2.59c n=56, band 85–90 +1.10c n=70, band 90–95 +1.44c n=163) and 6 INCONCLUSIVE (band 80–85 n=7, `P2 sp[6,12)&pts` n=8, `P2 aws&b2b` n=1 game, `P2 min_accel` n=8, `P2 P8085&start_strict` n=0, `P1 lowband&start05` n=1).

## Key new discovery variants (top by p_cons; all net-new except flagged sweep overlaps)

| Rule | Family | n | Games | Hit | Price | Edge | p_cons | BH q | Fold stable |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| `P8085 & home & start_sometimes` | triple_band_role_rest_r3 | 57 | 40 | 59.65% | 82.33% | -22.68c | 0.0017 | 0.178 | yes |
| `P8085 & start_sometimes & rest2` | triple_band_role_rest_r3 | 58 | 35 | 62.07% | 82.21% | -20.14c | 0.0112 | 0.470 | yes |
| `props & start_sometimes & rest3+` † | meta_role_rest_r3 | 160 | 51 | 79.38% | 88.87% | -9.49c | 0.0132 | 0.470 | yes |
| `rest_diff>=1 & start_sometimes` | role_x_density_r3 | 117 | 45 | 79.49% | 89.42% | -9.93c | 0.0189 | 0.505 | yes |
| `abs_spread<=4 & three_in_four` | spread_situational_r3 | 292 | 22 | 92.47% | 88.43% | +4.03c | 0.0384 | 0.703 | yes |
| `abs_spread<=4 & start_sometimes` | spread_situational_r3 | 229 | 57 | 81.66% | 88.59% | -6.93c | 0.0458 | 0.703 | yes |
| `P8590 & start_sometimes & rest3+` | triple_band_role_rest_r3 | 50 | 33 | 74.00% | 87.16% | -13.16c | 0.0517 | 0.703 | yes |
| `next_short & start_sometimes` | role_x_density_r3 | 60 | 23 | 78.33% | 88.10% | -9.77c | 0.0545 | 0.703 | no (F2 +0.91c) |
| `prop_pts & away_streak_ge2` | mtype_x_density_r3 | 193 | 70 | 82.90% | 88.29% | -5.39c | 0.0665 | 0.703 | yes |
| `P8590 & |l5-season|>=5` | band_x_density_r3 | 165 | 90 | 81.21% | 86.98% | -5.77c | 0.0759 | 0.703 | yes |
| `min_trend_l10>=3 & b2b` | role_x_density_r3 | 116 | 23 | 93.97% | 88.95% | +5.02c | 0.1015 | 0.703 | yes |
| `P8085 & start_sometimes & rest3+` | triple_band_role_rest_r3 | 27 | 18 | 66.67% | 82.37% | -15.70c | 0.1098 | 0.703 | yes |
| `team_b2b_opp_rested & l5<25` | role_x_density_r3 | 76 | 19 | 77.63% | 88.16% | -10.53c | 0.1169 | 0.703 | no |
| `prop_pts & |l5-season|>=5` | mtype_x_density_r3 | 100 | 59 | 82.00% | 88.17% | -6.17c | 0.1218 | 0.703 | no |
| `P8590 & min_accel<=-2` | band_x_density_r3 | 113 | 64 | 92.04% | 86.93% | +5.11c | 0.1240 | 0.703 | yes |
| `opp_rested3 & start_sometimes` | role_x_density_r3 | 161 | 48 | 83.23% | 88.88% | -5.65c | 0.1288 | 0.703 | yes |
| `props & l5<25 & rest3+` | meta_role_rest_r3 | 232 | 58 | 84.91% | 88.72% | -3.80c | 0.1392 | 0.703 | yes |
| `|l5-season|>=5 & b2b` | role_x_density_r3 | 71 | 18 | 84.51% | 89.63% | -5.13c | 0.1864 | 0.703 | yes |

† exact re-test of supervisor sweep depth-2 cell `rest_b=3d+|start_b=sometimes` (identical mask); see Overlap audit. Other flagged exact sweep overlaps: `props & start_sometimes & b2b` (n=101 ≡ `rest_b=b2b|start_b=sometimes`, not frozen) and `1Q/1H period leg` (n=48 ≡ `period_s=period`, not frozen).

Fold-stable keep-direction full set (n≥50): `abs_spread<=4 & three_in_four` +4.03c, `min_trend_l10>=3 & b2b` +5.02c, `P8590 & min_accel<=-2` +5.11c, `prop_reb & away_streak_ge2` +2.45c (n=275, p=0.214), `P9095 & min_accel<=-2` +2.82c (n=152, p=0.235), `P8590 & base_n<=10` +4.10c (n=103, p=0.241, F3 reversed). Fold-stable avoid-direction full set (n≥50) additionally includes `P9095 & start_sometimes & rest3+` −5.27c, `prop_3pt & |l5-season|>=5` −5.61c, `abs_spread<=4 & rest3+ & props` −2.21c (n=478), `abs_spread[6,12) & |l5-season|>=5` −4.58c (n=175).

## Red-team of pass2 top signals (discovery robustness — diagnostics, not in the BH family)

**LOGO/LODO (leave-one-game/date-out):** all 6 pass2 signals keep sign under worst-case removal:

| Rule | n | Edge | LOGO worst | LODO worst | Top-date share |
|---|---:|---:|---:|---:|---:|
| `P2: start_rate in (0,0.5] strict` | 585 | -4.75c | -5.13c | -5.34c | 13.5% |
| `P2: P08085 & start_rate in (0,0.5] strict` | 97 | -18.31c | -19.09c | -20.64c | 15.5% |
| `P2: abs_spread [6,12) & prop_pts` | 295 | -5.69c | -6.37c | -6.53c | 16.3% |
| `P2: away_streak_ge2 & b2b` | 225 | +4.30c | +5.72c | +5.53c | 30.7% |
| `P2: min_accel (l5-l10) <= -2` | 314 | +3.39c | +4.09c | +4.08c | 11.1% |
| `P2: RT price<0.85 & low role` | 169 | -10.66c | -11.36c | -11.61c | 15.4% |

**Start-rate threshold sweep:** full band `start_rate in (0,cut]`: cut 0.25 → −2.04c (n=348, ns), 0.4 → −4.59c (n=513, p=0.017), 0.5 → −4.75c (n=585, p=0.009), 0.6 → −4.07c (n=626, p=0.018), 0.75 → −3.30c (n=722, p=0.033). `P8085 & (0,cut]`: −14.15c/−15.29c/−18.31c/−18.19c/−15.61c for the same cuts (all p≤0.063, fold-stable except cut 0.25). **The avoid is robust to where the cut is placed.**

**Price cells:** `P8080-825 & start_sometimes` −18.87c (n=53, not fold-stable) and `P825-85 & start_sometimes` −17.64c (n=44, fold-stable) — both large and negative; atoms alone: `[0.80,0.825)` −0.78c (ns), `[0.825,0.85)` −3.53c (p=0.10). The low-role effect exists inside both 80–85 sub-cells.

**Month split:** `start_strict` Oct+Nov −1.70c (n=99, p=0.70) vs **Dec −5.37c (n=486, p=0.0086)**; `P8085 & start_strict` Oct+Nov −8.91c (n=22) vs **Dec −21.07c (n=75, p=0.0031)**; `sp[6,12)&pts` −9.40c Oct+Nov / −5.06c Dec (both negative); `min_accel<=−2` +0.06c Oct+Nov / +4.02c Dec (positive only in Dec). **The role signal is December-heavy; the accel signal is December-driven.**

**Player concentration / LOO:** `start_sometimes` spans **178 players**, top-5 share **15.0%**; leave-one-player-out worst edge **−5.09c** (base −4.75c, removing Max Strus) → not a one-player artifact.

**Within market type:** `start_sometimes` negative in `prop_pts` −8.23c (n=143, p=0.051, fs), `prop_ast` −6.03c (n=74), `prop_reb` −2.95c (n=204), `prop_3pt` −1.73c (n=133); game-lines n=0 (no start-rate on game lines, expected).

**Complement:** `start>0.5 or NaN` (n=3,623) **+0.38c** (p=0.557) → the discovery differential (−4.75c vs +0.38c) is real, not a band artifact.

## Supporting independent replication: Kalshi 85–95 NBA quote universe (21 variants; 0 BH; 6 fold-stable)

| ID | Rule | n | Games | Hit | Ask | Edge (ask) | Edge (mid) | p_cons | BH q | FS |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| K3R013 | `K: ask>=0.90 & rest_diff>=1` | 963 | 50 | 89.93% | 92.48% | -2.55pp | -1.37pp | 0.015 | 0.239 | yes |
| K3R014 | `K: quote<60m & rest_diff>=1` | 1,657 | 48 | 88.23% | 90.15% | -1.92pp | -0.75pp | 0.023 | 0.239 | yes |
| K3R009 | `K: props & rest_diff>=1` | 1,445 | 48 | 88.58% | 90.01% | -1.42pp | -0.20pp | 0.116 | 0.681 | yes |
| K3R016 | `K: Spread & rest_s==2` | 574 | 81 | 87.11% | 91.03% | -3.92pp | -3.25pp | 0.134 | 0.681 | no |
| K3R020 | `K: Total & game any_b2b_s` *(≡ pass2 `total & game any_b2b`)* | 1,058 | 101 | 88.19% | 90.69% | -2.50pp | -1.44pp | 0.174 | 0.681 | no |
| K3R019 | `K: rest3+ & away_streak_ge2` | 705 | 25 | 91.63% | 90.09% | +1.54pp | +2.59pp | 0.194 | 0.681 | no |
| K3R001 | `K: rest_s==2` | 3,721 | 81 | 89.04% | 90.05% | -1.01pp | +0.10pp | 0.239 | 0.713 | no |
| K3R010 | `K: PTS & rest_s==2` | 800 | 70 | 88.63% | 89.69% | -1.06pp | +0.04pp | 0.335 | 0.713 | no |
| K3R017 | `K: Spread & rest_diff>=1` | 246 | 58 | 86.18% | 91.06% | -4.88pp | -4.15pp | 0.354 | 0.713 | no |
| K3R003 | `K: b2b_home` | 233 | 8 | 87.12% | 90.03% | -2.90pp | -1.87pp | 0.368 | 0.713 | no |
| K3R002 | `K: rest_diff>=2` *(≡ pass2 `rest_adv2`)* | 254 | 11 | 88.19% | 90.12% | -1.93pp | -0.90pp | 0.392 | 0.713 | yes |
| K3R018 | `K: b2b & away_streak_ge2` | 242 | 8 | 87.60% | 90.19% | -2.59pp | -1.51pp | 0.412 | 0.713 | yes |
| K3R015 | `K: side=no & away_streak_ge2` | 1,305 | 60 | 89.81% | 90.36% | -0.55pp | +0.50pp | 0.543 | 0.713 | no |
| K3R008 | `K: props & away_streak_ge2` | 1,523 | 55 | 89.69% | 89.93% | -0.23pp | +0.95pp | 0.779 | 0.861 | no |
| K3R012 | `K: ask<0.90 & rest_s==2` | 1,639 | 81 | 86.58% | 87.04% | -0.46pp | +0.67pp | 0.663 | 0.774 | no |
| K3R011 | `K: REB & rest_s==2` | 893 | 70 | 89.36% | 89.84% | -0.48pp | +0.90pp | 0.647 | 0.774 | no |
| K3R007 | `K: props & rest_s==2` | 3,146 | 70 | 89.38% | 89.87% | -0.49pp | +0.71pp | 0.520 | 0.713 | no |
| K3R004 | `K: away & b2b` *(≡ pass2 `b2b_road`)* | 402 | 13 | 88.06% | 90.14% | -2.08pp | -0.82pp | 0.520 | 0.713 | no |
| K3R021 | `K: props & game any_next_short` | 797 | 14 | 90.59% | 89.84% | +0.75pp | +1.83pp | 0.524 | 0.713 | yes |
| K3R006 | `K: road5_ge3 & rest3+` | 45 | 3 | 88.89% | 89.87% | -0.98pp | -0.29pp | 0.847 | 0.889 | no |
| K3R005 | `K: away_streak>=3` | 800 | 30 | 90.00% | 90.04% | -0.04pp | +0.99pp | 0.978 | 0.978 | no |

Three rules are labeled replications of pass2 masks (identical n/hit/price verified): `rest_diff>=2` ≡ `rest_adv2`, `away & b2b` ≡ `b2b_road`, `Total & game any_b2b_s` ≡ `total & game any_b2b`. 18 are net-new. The rest-advantage cells (`rest_diff>=1` intersections) are the strongest new negatives vs ask but **none passes BH q=0.10** — same soft caution as pass2, not a filter.

## Supporting descriptive: fs_parlay_legs multi-season (SYNTHETIC ZERO-VIG — no edge/ROI claims)

Baseline (fair==ask): n=224,180, hit 86.94% vs synthetic fair 87.69%. 5/14 BH-pass within the descriptive family only:

| Rule | n | Hit | Fair | Diff vs comp | p (game-cluster) | Seasons same sign | BH q (desc) |
|---|---:|---:|---:|---:|---:|---|---:|
| `f_n_prior<=15 & f_b2b==1` | 3,195 | 83.32% | 87.90% | -3.68pp | 2.1e-6 | 3/3 | 2.9e-5 |
| `f_tz<=-1 & f_pct_min24<0.5` | 3,478 | 83.61% | 87.69% | -3.38pp | 9.3e-5 | 3/3 | 6.5e-4 |
| `f_three_in_four==1 & f_pct_min20<0.5` | 10,893 | 85.50% | 87.86% | -1.52pp | 0.0022 | 3/3 | 0.010 |
| `f_b2b==1 & f_pct_min20<0.5` | 6,806 | 85.41% | 87.84% | -1.58pp | 0.020 | 3/3 | 0.055 |
| `f_travel>=500 & f_pct_min24<0.5` | 27,079 | 86.18% | 87.76% | -0.86pp | 0.011 | 3/3 | 0.039 |

Non-passing rows (direction only): `f_rest_days>=4` +0.62pp (ns), `f_rest_days==2 & f_pct_min24<0.5` −0.69pp, `f_opp_b2b & f_pct_min24<0.5` −0.75pp, `f_opp_b2b & f_pct_min20<0.5` −0.90pp, `f_b2b & f_min_sd>=6` −0.71pp, `f_n_prior<=15 & f_pct_min20<0.5` −1.70pp (2/3 seasons), `f_blowout_rate>=0.4 & f_pct_min24<0.5` −3.40pp (2/3, ns), `f_three_in_four & f_min_mean>=30` −0.09pp, `f_b2b & f_min_mean>=30` +0.19pp. **Descriptive structural hit-rate differences only — eligible_for_edge_claim = False on every row.**

Real-vig baseline (consensus_main, eligible_for_edge_claim = True): band 0.80–0.95, n=206 legs / 190 games, hit **77.67%** vs ask **82.71%** → **−5.04pp** vs ask (this is the real-vig reference band, not a new filter).

## Post-game blowout diagnostic (not a pregame filter)

| Segment | n | Blowout rate | Hit | Price | Edge | Hit in blowout | Hit non-blowout | Mean act min |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| all band legs | 4,208 | 21.1% | 88.19% | 88.52% | -0.33c | 86.23% | 88.71% | 29.2 |
| b2b | 636 | **19.3%** | 88.36% | 88.58% | -0.21c | 80.49% | 90.25% | 29.6 |
| rest3+ | 1,107 | 22.9% | 87.35% | 88.71% | -1.35c | 84.19% | 88.29% | 29.1 |
| three_in_four | 954 | 22.3% | 89.62% | 88.38% | +1.25c | 88.73% | 89.88% | 28.9 |
| l5<25 | 771 | **27.8%** | 88.07% | 88.72% | -0.65c | 84.11% | 89.59% | 22.7 |
| start_sometimes | 585 | **26.8%** | 83.93% | 88.68% | -4.75c | 78.98% | 85.75% | 25.1 |
| P8085 | 786 | 17.6% | 80.15% | 82.26% | -2.11c | 71.74% | 81.94% | 29.3 |
| props | 3,628 | 24.4% | 88.12% | 88.78% | -0.66c | 86.23% | 88.73% | 29.2 |
| props & b2b | 541 | 22.7% | 87.25% | 88.75% | -1.51c | 80.49% | 89.23% | 29.6 |
| props & rest3+ | 1,036 | 24.4% | 87.16% | 88.77% | -1.61c | 84.19% | 88.12% | 29.1 |

Read: low-minute (`l5<25`) and unstable-role (`start_sometimes`) segments play in materially more 20+ point blowouts (27–27% vs 21% base) and hit much worse inside them (79–84% vs 86–90% outside); **b2b does not raise blowout rate** (19.3%). Pregame spread size remains a poor blowout proxy (pass2 conclusion unchanged). Post-game only — not usable as a pregame filter.

## Overlap audit (no-repeat rule vs supervisor sweep and prior passes)

- **Supervisor sweep (`leg_filter_scan_nba.csv`, all depth≤2 cells over 16 dimensions):** rebuilt every sweep cell mask (n≥30, 1,317 cells) and packbits-compared against all 107 discovery masks → **3 exact identical masks**: `props & start_sometimes & b2b` (n=101 ≡ `rest_b=b2b|start_b=sometimes`), `props & start_sometimes & rest3+` (n=160 ≡ `rest_b=3d+|start_b=sometimes`, frozen as candidate), `1Q/1H period leg` (n=48 ≡ `period_s=period`, not frozen). **0 near-overlaps at Jaccard≥0.9.** → **104/107 net-new**; the 3 re-tests are reported as such and carry no independent confirmatory weight.
- **Pass1 (146 rules) / pass2 (184 rules) discovery ledgers:** 0 exact rule-string duplicates. Kalshi: 3 of 21 are labeled same-mask replications of pass2 (verified by identical n/hit/price): `rest_diff>=2`≡`rest_adv2`, `away & b2b`≡`b2b_road`, `Total & game any_b2b_s`≡`total & game any_b2b` → **18 net-new Kalshi tests**.
- **Empty masks skipped (3):** `total & rest_diff>=1`, `game lines & |l5-season|>=5`, `1Q/1H & start_always` (structurally zero rows).

## Multiple-testing ledger and variant count

- **Formal discovery family:** m=**107** (BH q=0.10, Bonferroni alpha=0.05/107=0.000467). Passes: **0 BH / 0 Bonferroni**; fold-stable 36; smallest BH q=0.178.
- **Supporting families (labeled separately):** Kalshi m=21 (0 BH), FS descriptive m=14 (5 BH within family, synthetic no-edge), real-vig baseline 1 row, red-team diagnostics 34 rows (not in any BH family), blowout diagnostics 10 rows (not a filter family).
- **Holdout evaluations:** 33 (15 candidates + 18 references), 0 holdout BH passes.
- **Total logged tests this pass: 220** (107 discovery + 34 red-team + 10 blowout + 14 FS + 1 real-vig + 21 Kalshi + 33 holdout).
- **Ledger file:** `research/freebuff_runs/00_FBQ-GB200-007-R2_refill2_work/multiple_testing_ledger_007r2_refill2.jsonl` (220 rows, one row per test, no duplicates).
- **Frozen rules:** `frozen_rules.json` SHA-256 `6ad5001bc11ff61a9c5cda55f973daf5cd91cbbbf74d5e1ab4729a1263382ee7` (15 candidates + 18 references, written before holdout scoring).

## Bottom line for the 4:30 AM ladder

1. **No new filter to add — 0/15 candidates CONFIRMED.** The ladder keeps its existing rules; nothing from this pass clears BH + fold-stability + holdout replication.
2. **Band baseline is approximately fair in discovery (−0.33c, p=0.57) and positive on holdout (+1.82c, p=0.59).** No band-level tilt to exploit or avoid from this lane.
3. **Soft risk cautions (discovery-robust, holdout-unconfirmed — tilt awareness, not filters):**
   - **Unstable/sometimes-starter roles** (`start_rate in (0,0.5]`): strongest in the 80–85 sub-band (−14 to −22c cells), consistent across every threshold, both sub-cells, all prop types, LOGO/LODO, and player LOO — but **December-heavy** and the pass2 holdout look reversed (+5.17c, n=23). Treat 80–85 legs on players who started only some of the last 10 with extra skepticism; do not auto-avoid.
   - **Rest-advantage cells vs price** (`rest_diff>=1/2`): negative in ticket legs (pass2) and re-echoed here across independent Kalshi quote cells (−1.4 to −2.6pp vs ask, fold-stable) — no BH pass in either universe. Caution only.
   - **Thin-history + b2b / low-minute roles** in the multi-season synthetic (−1.5 to −3.7pp, 3/3 seasons): descriptive structure, no ROI claim.
4. **Keep-direction watchlist (NOT for use):** `min_trend_l10>=3 & b2b` is the only candidate whose holdout direction replicated at usable n (12 legs, 3 games, +10.25c) — but it fails discovery multiplicity (p=0.101, q=0.703). Re-test on a fresh future holdout before any use. `abs_spread<=4 & three_in_four` (+4.03c discovery) reversed in its single holdout game — do not use.
5. **Blowout:** do not use pregame spread as a blowout proxy; low-minute/unstable roles are the segments that suffer in blowouts (post-game fact, not a pregame edge).

## Evidence / files

- **This report:** `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-007-R2_refill2.md` (new file; pass2 report `00_FBQ-GB200-007-R2.md` untouched).
- **Work dir (all scripts + outputs):** `research/freebuff_runs/00_FBQ-GB200-007-R2_refill2_work/`
  - Scripts: `common_r3.py`, `variants_r3.py`, `discovery_r3.py`, `freeze_r3.py`, `holdout_r3.py`, `supporting_r3.py`.
  - Discovery: `discovery_ledger.csv` (107), `redteam_ledger.csv` (34), `blowout_incidence.csv` (10), `discovery_summary.json`.
  - Freeze/holdout: `frozen_rules.json` (+ `.sha256`), `holdout_ledger.csv` (33), `eval_frozen_holdout.json`.
  - Supporting: `kalshi_replication_ledger.csv` (21), `fs_descriptive_ledger.jsonl` (14), `real_vig_band_ledger.jsonl` (1), `supporting_summary.json`.
  - **Combined multiple-testing ledger:** `multiple_testing_ledger_007r2_refill2.jsonl` (220 rows).
- **Inputs (read-only):** `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`, `fs_parlay_legs.parquet`, `kalshi_legs_85_95.csv.gz`; supervisor sweep `outputs/leg_filter_scan_nba.csv`; prior passes `research/freebuff_runs/gb200_007_nba_minutes_rest/discovery_ledger.csv` (pass1, 146), `research/freebuff_runs/00_FBQ-GB200-007-R2_work/discovery_ledger.csv` (pass2, 184).
- **Compliance:** all DBs read via read-only paths (parquet/csv only in this pass); no bets, no trading API calls, no recorder/stallwatchdog/loop interaction, no git commit/push, no secrets read/written; work dir 476 KB (<200 MB limit); compute local (lightweight pandas, no offload needed).
