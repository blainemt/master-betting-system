# FBQ-AC1230-1 — V11 depth+cushion certification/kill

**Verdict: CANDIDATE / NOT CERTIFIED (KILL for deployment now).** V11 (T-75, favorite alt-spread cushion, `main_line>=21`, real YES ask 85-95c, CBB) replicates directionally on full Dec-2026 sample but fails certification: late-window collapse, entry-time fragility, degenerate early all-hit run, and no out-of-sample/depth-confirmed evidence. No cross-sport real-ask replication possible from local derived data.

## Scope / constraints (hard rules honored)
- Research only. No bets/orders, no trading APIs, no live model/recorder/port/process changes, no git commit/push.
- DBs treated read-only; no SQLite opens/writes. Inputs were derived parquet/json/csv only.
- Real Kalshi asks only for any ROI/edge claim (`entry_panel.parquet` + `quote_time_log` bands). **No synthetic `translated_main_fair` / no synthetic-ask ROI.**
- ET slate-date joins from existing panel construction (`America/New_York` from game_start_utc); no raw UTC `[:10]` slicing.
- CBB coverage: 17 ET dates, 7,873 T60 graded rows + 7,334 T75 + 7,260 T105 + 7,672 T18 (total 30,139 graded rows, 17 dates, max 2026-12-23 <= 2026-12-26 cutoff). Satisfies “15+ dates / 23k+ legs” F3 coverage gate for CBB.
- NFL/NBA/NCAAF/NHL: **INCONCLUSIVE** for V11 real-ask replication — no historical alt-spread ladder real-ask panels/derived files found locally (only CBB alt ladder real-ask panel exists). `oos_synthetic_alts.parquet` exists but is synthetic fair p/y only (no ask, no main-line/fav-cushion mapping) => banned for ROI and unusable for V11.
- Maker adverse-selection sim: **NOT RUN**. `research/freebuff_runs/fbq404_work/shadow_sim.parquet` exists, but CoS-064 requires maker-fill simulation against bid/ask-cross dynamics (raw `shadow_quotes.db` offloaded); no maker ROI/EDGE claimed.

## Test 1 — V11 exact replication (CBB, real asks, flat $1 taker, exact ceil fee)

Clustered by ET slate date (primary) and by game; 2000x date-cluster bootstrap CIs. BH/Holm over the predeclared ROI-test ledger (`fbq_ac1230_1_v11_depth_cushion_ledger.csv`, 45 rows total incl. depth/placebo).

| slice | n | games | dates | hit | ask | ROI post-fee | 95% date CI | t_date | p_date | BH q | t_game |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| T75 main>=21 ask85-95 (V11) | 164 | 117 | 16 | 0.9634 | 0.9087 | +0.0504 | [+0.0163,+0.0794] | 2.923 | 0.0105 | 0.0501 | 2.840 |
| T60 main>=21 ask85-95 | 189 | 129 | 16 | 0.9524 | 0.9088 | +0.0383 | [-0.0078,+0.0889] | 1.397 | 0.1828 | 0.3144 | 1.531 |
| T105 main>=21 ask85-95 | 161 | 115 | 16 | 0.9627 | 0.9074 | +0.0511 | [+0.0104,+0.0848] | 2.819 | 0.0129 | 0.0557 | 2.865 |
| T18 main>=21 ask85-95 | 193 | 127 | 16 | 0.9482 | 0.9087 | +0.0335 | [-0.0126,+0.0881] | 1.234 | 0.2363 | 0.3629 | 1.282 |
| T75 V11 early <=2026-12-13 | 85 | 59 | 11 | 1.0000 | 0.9104 | +0.0885 | [+0.0837,+0.0947] | 33.181 | 0.0000 | 0.0000 | 37.936 |
| T75 V11 late >=2026-12-16 | 79 | 58 | 5 | 0.9241 | 0.9070 | +0.0095 | [-0.0763,+0.0600] | 0.316 | 0.7677 | 0.8253 | 0.229 |
| T75 V11 one-rung/game (closest 90c) | 118 | 118 | 16 | 0.9576 | 0.9107 | +0.0424 | [-0.0050,+0.0912] | 1.811 | 0.0902 | 0.1924 | 1.940 |
| T75 inverse (NO) main>=21 | 164 | 117 | 16 | 0.0366 | 0.1125 | -0.6624 | [-1.0000,-0.3251] | -4.270 | 0.0007 | 0.0036 | -3.963 |
| Underdog mirror main>=21 ask85-95 | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA |

**Read:** full-sample V11 is positive but misses the predeclared certification bar (`t_date>=3.0`, BH q<0.05, stable). It is **not stable**: early window is a degenerate 85/85 all-hit run (zero variance, drives t); late window is +0.95% ROI, t=0.32, p=0.77 (5 dates, n=79). Entry-time fragility: T105 similar point estimate but also borderline; T60/T18 materially weaker. One-rung-per-game drops significance. Inverse NO is catastrophically negative (confirms direction, not an edge). Underdog mirror had no qualifying rows.

## Test 2 — Bench/depth/physicality (S2D, leak-free)

Features computed from CBB player/team box parquets (`player_box_2026/2027`, `team_box_2026/2027`) as **season-to-date expanding means shifted by 1 game** (prior games only; no same-game leakage). Joined to V11 rows by mapping `main_team` name -> canonical CBB `team_id` on ET slate date.

Coverage on V11 T75 rows: n=164, fav_team mapped 67.7%, depth feature available 65.2% (107 rows). This limits power.

| V11 depth tertile (T75, main>=21) | n | hit | ask | ROI | 95% date CI | t | p | BH q |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bench_min_share diff T1 (fav less bench) | 36 | 0.9722 | 0.9125 | +0.0564 | [-0.0271,+0.0922] | 1.82 | 0.0985 | 0.192 |
| bench_min_share diff T2 | 35 | 0.9143 | 0.9100 | -0.0053 | [-0.1341,+0.0929] | -0.09 | 0.9343 | 0.957 |
| bench_min_share diff T3 (fav deeper bench) | 36 | 1.0000 | 0.9067 | +0.0927 | [+0.0839,+0.0999] | 22.96 | 0.0000 | 0.000 |
| top5_min_share diff T1 (fav more distributed) | 36 | 1.0000 | 0.9064 | +0.0928 | [+0.0836,+0.1001] | 23.10 | 0.0000 | 0.000 |
| top5_min_share diff T2 | 36 | 0.8889 | 0.9136 | -0.0360 | [-0.1379,+0.0844] | -0.64 | 0.5370 | 0.618 |
| top5_min_share diff T3 (fav concentrated) | 35 | 1.0000 | 0.9091 | +0.0896 | [+0.0817,+0.0995] | 19.74 | 0.0000 | 0.000 |
| reb_margin diff T1 | 36 | 0.9167 | 0.9083 | -0.0004 | [-0.1185,+0.0931] | -0.00 | 0.9967 | 0.997 |
| reb_margin diff T2 | 36 | 1.0000 | 0.9117 | +0.0865 | [+0.0790,+0.0956] | 21.13 | 0.0000 | 0.000 |
| reb_margin diff T3 | 35 | 0.9714 | 0.9091 | +0.0596 | [-0.0197,+0.0953] | 1.89 | 0.0889 | 0.192 |
| bench_pts_margin diff T1 | 36 | 0.9167 | 0.9119 | -0.0053 | [-0.1052,+0.0907] | -0.10 | 0.9266 | 0.957 |
| bench_pts_margin diff T2 | 35 | 0.9714 | 0.9097 | +0.0592 | [-0.0220,+0.0949] | 1.86 | 0.0929 | 0.192 |
| bench_pts_margin diff T3 | 36 | 1.0000 | 0.9075 | +0.0917 | [+0.0843,+0.0987] | 25.69 | 0.0000 | 0.000 |

**Depth read (honest): NOT CONFIRMED.** The “significant” tertiles are degenerate/all-hit or near-all-hit pockets (same failure mode as V11 overall), not a smooth monotone depth effect. T2 is often worst (non-monotone). Top5-minute-share is contradictory (both tails look “good” because both contain all-hit pockets). Shuffled-depth placebo (permute depth within V11, 300x): real delta(top-bottom bench_min_share)=+0.0363, p=0.457 (not significant). With 65% mapping coverage and 35 rows/tertile, this is underpowered and unstable. **No deployable depth gate.**

## Test 3 — Prospective forward shadow (required)

- Shadow schema template: `research/freebuff_runs/fbq_ac1230_1_v11_depth_shadow_template.csv` (169 historical qualifying T75 rows; outcomes populated historically, prospective rows must be logged going forward with `PENDING` outcome).
- Logging spec (next slate onward, no bets): log every V11-qualifying leg (CBB/NBA/NFL/NCAAF when alt ladders exist) at T-75 ±15m: `logged_at_utc, slate_date_et, sport, game_key, ticker, team, is_favorite, main_line, alt_line, cushion_pts, yes_ask, no_ask, minutes_to_tip, snapshot_id, diff_bench_min_share_s2d, diff_bench_pts_margin_s2d, diff_reb_margin_s2d, diff_reb_margin_s2d, outcome_y, settled_ts`.
- **n needed for certification:** >=120 graded legs / >=12 dates just to re-estimate after removing early all-hit artifact; >=300 graded legs / >=30 dates including late-season/slate-diverse windows for promotion-grade stability; require date-cluster 95% CI width < 4pp and late-window ROI > 0 with p<0.05. Current sample fails stability (late window n=79/5 dates, ROI +0.95%, p=0.77).

## Test 4 — Placebos / robustness

- Underdog mirror (real ask, main>=21, ask85-95): no qualifying rows in CBB panel.
- Inverse NO: strongly negative (ROI -66%, q=0.0036) — confirms favorite-cushion direction, not tradable edge.
- Entry-time sensitivity: T75/T105 borderline positive; T60/T18 weaker; effect is timing-fragile.
- Shuffled-depth placebo: p=0.457 (null).
- One-rung-per-game: ROI +4.24%, t=1.81, p=0.090 (not significant).

## Proxy season replication (NO ASK / NO ROI)

Closing-line main-spread cover proxy only (DraftKings explicit_close; no alt ladder, no ask). **Directional cover-rate context, NOT ROI/edge.**

| season | main>= | cushion pts | n | cover rate |
|---:|---:|---:|---:|---:|
| 2024 | 10 | 5 | 1505 | 0.680 |
| 2025 | 10 | 5 | 1621 | 0.659 |
| 2026 | 10 | 5 | 1680 | 0.669 |
| 2027 | 10 | 5 | 1021 | 0.686 |
| 2024 | 21 | 5 | 270 | 0.551 |
| 2025 | 21 | 5 | 369 | 0.614 |
| 2026 | 21 | 5 | 447 | 0.611 |
| 2027 | 21 | 5 | 495 | 0.818 |
| 2024 | 21 | 10 | 270 | 0.813 |
| 2025 | 21 | 10 | 369 | 0.747 |
| 2026 | 21 | 10 | 447 | 0.683 |
| 2027 | 21 | 10 | 495 | 0.891 |

Proxy shows large season heterogeneity (2027 partial-season looks very high; 2024/2026 lower at main>=21 cushion 10). This reinforces “not certifiable from one Dec window”.

## Verdict / next branch

- **KILL for deployment now; keep as shadow candidate only.** V11 fails certification gates (stability, entry-time robustness, depth confirmation, prospective OOS, cross-sport replication).
- Why it might appear to work (hypothesis, unproven): big-fav alt cushions can benefit when favorites keep starters/rotation quality high late; but observed effect is dominated by an early all-hit pocket and disappears in late window.
- Next branch 1 (named): `FBQ-AC1230-2_prospective_v11_shadow_logger` — prospective T-75 logger for V11-qualifying legs across CBB+NBA (real ask + depth fields), no bets, evaluate after 120+ legs/12+ dates with late-window coverage.
- Next branch 2: `FBQ-AC1230-3_v11_late_window_refit` — refit on late-window only (>=Dec-16 equivalent) with stricter gates (main>=25, ask>=88c, depth top-tertile) as shadow-only; expect tiny n.

## Artifacts
- `research/freebuff_runs/fbq_ac1230_1_v11_depth_cushion.md` (this report)
- `research/freebuff_runs/fbq_ac1230_1_v11_depth_cushion_ledger.csv` (45 tests, BH/Holm)
- `research/freebuff_runs/fbq_ac1230_1_v11_depth_shadow_template.csv` (shadow schema/template)
- `research/freebuff_runs/fbq_ac1230_1_work/cbb_panel_enriched.parquet` (intermediate enriched panel)
- `research/freebuff_runs/fbq_ac1230_1_work/proxy_closing_cover_by_season.csv`
- `research/freebuff_runs/fbq_ac1230_1_work/summary2.json`
