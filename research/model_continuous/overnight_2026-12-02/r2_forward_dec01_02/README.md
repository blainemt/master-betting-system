# R2 — forward cohort Dec 1-2 2026: public Kalshi NBA/NHL props + main lines, hit vs ask (paper only)

PREREG: `PREREG.md` (commit 89826c411, before scoring). Scorer `score.py`; outputs `tests.csv` (H1-H8), `ranking_grid.csv` (121 cells), `nov30_exposed.csv`, `sides.parquet`, `meta.json`.
Looks: 130 registered under `r2_fwd_public_dec01_02` (sample now CLOSED). Holm family = 130.

## Data
Primary: 16,888 sides, **31 games (NBA 19, NHL 12), 2 Pacific dates (Dec 1, Dec 2)** — IDEA-56 TOO SHORT. Quote = last hourly candle at or before ESPN scheduled start; YES at yes_ask, NO at 1 - yes_bid.
644 scalar (DNP) settlements excluded and 608 markets with no pre-start candle dropped. No model p exists for these legs (n_model = 0): this is market calibration only. CBB excluded (sealed look). Quote timing differs from Strategy Lab's S-2h candle (ours is closer to tip).

## Pre-declared tests (primary; hit-ask in points; r = fee-adjusted cents per $1 contract)
| test | n | games | hit | ask | hit-ask [95% CI] | r | Holm p |
|---|---:|---:|---:|---:|---|---:|---:|
| H1 all sides ask>=.825 | 3,403 | 31 | .883 | .910 | -2.72 [-4.49, -0.85] | -3.28 | 0.37 |
| H2 NBA PRA ask .70-.98 | 473 | 19 | .751 | .807 | -5.62 [-9.11, -1.91] | -6.68 | 0.28 |
| H3 NBA 3PM NO ask .80-.98 | 343 | 19 | .860 | .905 | -4.48 [-8.51, -0.92] | -5.06 | 1.00 |
| H4 NBA NO pts/3pm/reb/ast ask .85-.98 | 947 | 19 | .880 | .923 | -4.29 [-7.34, -1.23] | -4.78 | 0.73 |
| H5 NHL props NO ask .85-.98 | 597 | 12 | .923 | .928 | -0.46 [-3.60, +2.69] | -0.92 | 1.00 |
| H6 least-wrong set ask>=.80 (NBA pts YES, 3PM YES, reb NO, NHL pts NO) | 712 | 31 | .871 | .887 | -1.61 [-4.29, +1.17] | -2.30 | 1.00 |
| H7 NBA+NHL main lines ask>=.80 | 1,027 | 31 | .874 | .901 | -2.70 [-6.63, +1.13] | -3.30 | 1.00 |
| H8 MR-19 p=ask-0.011 vs raw ask, ask>=.75: dBrier | 4,775 | 31 | | | -0.0004 [-0.0008, -0.0000] | | 1.00 |
| H8 same: dLogloss | 4,775 | 31 | | | -0.0033 [-0.0058, -0.0009] | | 0.81 |

**Nothing survives Holm** (smallest adjusted p among real cells 0.08; one NHL SPREAD NO cell shows Holm p 0 only because 11/11 sides hit, a degenerate bootstrap; ignore it).

## Read (blunt)
- Direction replicates on fresh data: PRA, NBA 3PM NO, and NBA NO chalk all hit **4-6 points under the ask** on Dec 1-2, each unadjusted CI below 0. These match the closed-sample findings (Exp 136, 9df27f079). Two dates and 19 NBA games, so the size is noisy; the sign is what carries.
- Even at the MR-19 floor (ask >= .825) the pooled hit was 2.7 points under the ask, worse than MR-19's ~1 point. The MR-19 correction (ask - 1.1 pts) improved Brier/log loss over the raw ask out of sample (unadjusted CIs exclude 0, Holm does not). So "calibrated p = ask minus 1 to 3 points" holds on forward data; **the 80% floor needs ask >= ~0.83 at minimum**.
- Least-wrong by this forward grid (no cell Holm-significant; n_games 19 NBA, 12 NHL): NBA assists YES .70-.90 (+5 to +6), NBA 3PM YES .825-.90 (+7.7 [-0.4, +14.3]), NBA rebounds YES .70-.825 (+3.8), NBA points YES .825-.90 (+2.4), NHL points NO .70-.98 (+1 to +5), NBA SPREAD/TOTAL NO .90+ (+1.3 / +3.8). YES-side props held up; NO-side chalk did not.
- Worst: NBA PRA NO every band (-4.8 to -13.7), NBA steals NO .90+ (-13.0 [-20.7, -5.7]), rebounds NO .90+ (-7.2 [-12.5, -2.2]), points NO .90+ (-5.9 [-11.1, -0.9]), 3PM NO .825-.90 (-6.0), NBA TEAMTOTAL/TOTAL YES .825-.90 (-12 to -15, wide), NHL goals NO .70-.825 (-7.5).
- Nov 30 (exposed, 13 games, 1 date): H1 -0.43 [-3.50, +2.31]; main lines ask>=.80 +4.6 [-0.9, +9.0]. Night-to-night variance is large.

Confidence: **moderate-high** that PRA and NBA NO chalk underperform the ask (closed-sample evidence plus same sign forward); **low** on any single forward cell size (2 dates); **high** that nothing here is promotable.
