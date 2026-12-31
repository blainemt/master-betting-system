# Shadow Models v2 for Unmodeled Markets (TEAMTOTAL / SPREAD / TOTAL) — Pre-Holdout Validation (2026-12-30)

> **Mode:** SHADOW ONLY (zero live wiring; live config unchanged). **Data boundary:** Strictly pre-holdout (`< 2026-12-28`); sealed holdout (`2026-12-28`–`2027-02-25`) untouched.
> **Addresses Manager Review:** `research/review/REVIEW_2026-12-30_shadow_models.md` (commit `91aa34422`, v1 verdict: FAIL).

## 1. Executive Summary & Honest Verdict vs Market

| Metric (Walk-Forward Ready, n=1,260 legs / 234 games) | Market Ask | Own-Model v2 (Raw) | Own-Model v2 (Beta Cal) | WF 2-Param Blend | WF Residual-vs-Ask |
|---|---:|---:|---:|---:|---:|
| **Brier Score** | **0.08716** | 0.10542 | 0.09135 | 0.08756 | **0.08687** |
| **Brier Diff vs Ask [95% Cluster CI]** | — | +0.01826 | +0.00419 [-0.00083, +0.00937] | +0.00040 [-0.00045, +0.00150] | **-0.00029 [-0.00253, +0.00160]** |
| **Log Loss** | **0.30534** | 0.35806 | 0.32837 | 0.30645 | **0.30246** |
| **Log Loss Diff vs Ask [95% Cluster CI]** | — | +0.05272 | +0.02302 [-0.00002, +0.04456] | +0.00111 [-0.00145, +0.00443] | **-0.00288 [-0.01337, +0.00486]** |

- **Honest Verdict:** **Still SHADOW ONLY — NOT ready for live promotion.**
  - **What genuinely improved:**
    1. **Matching fixed (Step 6):** Recovered **201 of 205** unmatched legs -> **1,918 / 1,922 (99.79%) matched** with **0 outcome mismatches** verified against final scores. Only 4 legs remain unmatched: 2 NBA Oct 16 preseason games (not in regular-season lake) and 2 NCAAB Dec 21 `CLEVPITT` legs.
    2. **Own-model calibration gap shrank ~5–7x:** v1 raw own-model trailed the ask by `+0.0301` Brier / `+0.0893` LL. v2 walk-forward Beta-recalibrated own-model trails by `+0.00419` Brier (CI crosses 0) / `+0.02302` LL, and **beats the ask outright on SPREAD** (own Beta Brier `0.1043` vs ask `0.1098`; LL `0.3613` vs `0.3748`).
    3. **Residual-against-market model beats the ask directionally out-of-sample:** Brier **0.08687 vs 0.08716 (-0.00029)**, Log Loss **0.30246 vs 0.30534 (-0.00288)**, driven by **NBA** (Brier `0.0691` vs `0.0721`, LL `0.2632` vs `0.2757`, especially **NBA SPREAD** LL `0.3150` vs `0.3411`) and **SPREAD** overall (LL `0.3652` vs `0.3748`).
    4. **Ask-band (0.85–0.95) selection lift:** Residual-qualified legs (`p_residual >= 0.85` and `>= ask + fee`) hit **157/167 = 94.01%** (Wilson 89.3–96.7%, **+2.73c/$ EV** after fee) vs **361/394 = 91.62%** (+0.94c/$ EV) for residual-rejected legs in the exact same band (+2.39 pp, nearly 3x realized EV), vs **92.34%** (+1.47c/$) for all 561 band legs.
  - **What did NOT clear the bar yet (be honest):**
    1. **95% game-clustered CIs on the residual model still cross zero** (Brier `[-0.00253, +0.00160]`, LL `[-0.01337, +0.00486]`). Under the review's promotion gate (clustered CI strictly below zero + 7-slate / 300-leg / 50-game forward gate), this does **not** qualify for live promotion.
    2. **Pure 2-param walk-forward blend still puts ~zero/negative weight on the standalone own-model:** last-fit weights `w_model = -0.105` vs `w_ask = +0.993` (blend LL `0.30645` vs ask `0.30534`). Standalone `own_beta`-qualified legs in the 0.85–0.95 band hit `88.64%` (78/88) vs `93.02%` rejected. The signal comes from **causal sports residual features over the ask** (recent form `+0.057`, hot-hand streaks `+0.046`, rest/B2B `+0.044`, pre-tip rotation injuries `-0.033`, NHL pre-tip goalie SV% `+0.012`), not from the raw score-only distribution alone.
    3. **TOTAL, TEAMTOTAL, NCAAB, NHL, NFL, NCAAF** still do not beat the ask in the pooled residual model.

## 2. As-Of Inputs, Timing & KenPom Status (Steps 3–4)

- **Opponent-Adjusted Ratings (strictly `< game_date`):**
  - **NCAAB:** Exact ESPN `team_id` join to `research/creative/ncaab_dial/adj_ratings_pit.parquet` (`adj_oe`, `adj_de`, `adj_em`, `adj_tempo`, Four Factors) covered **191/202** matched pre-holdout NCAAB legs (3 partial, 8 early-season prior fallback). `data/lake/layer=gold/paid_feeds/kenpom_team_ratings_pit.parquet` is wired for forward games (`qualifies_for_target_date_ge <= game_date`, Dec 27+).
  - **KenPom Archive Check:** `research/org/CREDENTIALS_MAP.md` confirms KenPom has no API key or env var — it is captured daily at 6:15 AM PT via a signed-in browser session (`data/_guardian_paid_feeds/kenpom/2026-12-26` through `2026-12-30`). All 202 pre-holdout NCAAB Kalshi legs occurred on or before Dec 21, 2026, so real KenPom archive backfill for Nov–Dec 21 requires the signed-in browser routine (not available in this headless executor). Forward slates (Dec 27+) automatically use the as-of KenPom gold PIT table.
  - **NBA:** Causal opponent-adjusted SRS + possession-based Pace (`sc_poss`) + eFG% from `nba/team_box`.
  - **NHL, NFL, NCAAF, MLB:** Causal iterative opponent-adjusted Off/Def SRS (ridge shrinkage, date-batched strictly before each game date).
- **Recent Form & Hot Hand (all 6 sports):** Last 3/5/10-game opponent-adjusted margin & total residuals vs season baseline, plus signed consecutive margin-cover and over/under streaks.
- **Pre-Tip Injuries & NHL Goalies (strictly `fetched_at <= cutoff_utc`):**
  - **Injuries (`snapshots.db/injury_snapshot`):** Fixed full-team-name normalization and SQL cutoff `fetched_at <= cutoff_utc` (72h window, no UTC-date mismatch, no LIMIT 5000), weighted by strictly prior-date player minutes/TOI from `player_box`. Attached to **1,019** matched pre-holdout legs (Dec 23–27).
  - **NHL Starting Goalies (`data/nhl_goalie_pretip.sqlite3`):** Strictly `mins_to_tip > 0` and `captured_at <= cutoff_utc`. Attached to **164** matched pre-holdout NHL legs (Dec 26–27).
- **Consistent As-Of Snapshot Timing:** **436** matched legs aligned to pre-tip `kalshi_ladder_snapshot` quotes (`fetched_at <= tip_utc - 30m`, with injuries/goalies cut at `min(asof_ts, tip_utc)`); **929** earlier legs use verified placement-time asks cut at `tip_utc`.
- **Distribution Upgrades:** Correlated discrete joint scores (Sarmanov perturbation matching empirical residual `rho`) for NHL/MLB; Student-t(`df=7`) for NCAAB/NCAAF spreads.

## 3. Per-Sport & Per-Market Results (Walk-Forward Ready, n=1,260 / 234 games)

### By Sport
| Sport | n (Games) | Ask Brier | Own Beta Brier | Blend Brier | Residual Brier (Diff vs Ask [95% CI]) | Ask LL | Own Beta LL | Residual LL (Diff vs Ask [95% CI]) |
|---|---:|---:|---:|---:|---|---:|---:|---|
| **NBA** | 555 (60) | 0.0721 | 0.0751 | 0.0712 | **0.0691** (-0.0029 [-0.0075, +0.0003]) | 0.2757 | 0.2841 | **0.2632** (-0.0124 [-0.0358, +0.0016]) |
| **NFL** | 286 (34) | 0.0778 | **0.0753** | 0.0789 | 0.0788 (+0.0010 [-0.0013, +0.0042]) | 0.2705 | 0.2871 | 0.2715 (+0.0010 [-0.0051, +0.0087]) |
| **NHL** | 220 (48) | 0.0910 | 0.0917 | 0.0922 | 0.0926 (+0.0016 [-0.0002, +0.0034]) | 0.3074 | 0.3261 | 0.3103 (+0.0030 [-0.0020, +0.0078]) |
| **NCAAB** | 182 (87) | 0.1302 | 0.1498 | 0.1313 | 0.1324 (+0.0022 [-0.0018, +0.0062]) | 0.4150 | 0.4869 | 0.4221 (+0.0071 [-0.0038, +0.0195]) |
| **NCAAF** | 17 (5) | 0.2261 | 0.2607 | 0.2370 | 0.2409 (+0.0149 [+0.0032, +0.0394]) | 0.6609 | 0.7987 | 0.7215 (+0.0606 [+0.0090, +0.1618]) |

### By Market
| Market | n (Games) | Ask Brier | Own Beta Brier | Blend Brier | Residual Brier (Diff vs Ask [95% CI]) | Ask LL | Own Beta LL | Residual LL (Diff vs Ask [95% CI]) |
|---|---:|---:|---:|---:|---|---:|---:|---|
| **SPREAD** | 567 (185) | 0.1098 | **0.1043** | 0.1098 | **0.1080** (-0.0018 [-0.0067, +0.0021]) | 0.3748 | **0.3613** | **0.3652** (-0.0096 [-0.0314, +0.0060]) |
| **TEAMTOTAL** | 373 (53) | 0.0499 | 0.0654 | 0.0500 | 0.0500 (+0.0001 [-0.0003, +0.0007]) | 0.1891 | 0.2596 | 0.1900 (+0.0009 [-0.0009, +0.0031]) |
| **TOTAL** | 320 (193) | 0.0905 | 0.0986 | 0.0920 | 0.0924 (+0.0019 [+0.0003, +0.0037]) | 0.3178 | 0.3502 | 0.3224 (+0.0046 [+0.0004, +0.0089]) |

### Key Sport × Market Highlights
- **NBA SPREAD (n=270, 54g):** Residual Brier **0.0857** vs Ask **0.0920**; Residual LL **0.3150** vs Ask **0.3411** (own Beta LL **0.3148**).
- **NHL TOTAL (n=69, 44g):** Own Beta Brier **0.0783** vs Ask **0.0870**; Own Beta LL **0.2868** vs Ask **0.3082**.
- **NFL SPREAD (n=122, 26g):** Own Beta Brier **0.0964** vs Ask **0.1103**; Own Beta LL **0.3571** vs Ask **0.3735**; Residual LL **0.3715**.
- **NFL TOTAL (n=36, 15g):** Own Beta Brier **0.0394** vs Ask **0.0497**; Own Beta LL **0.1874** vs Ask **0.2092**.

## 4. Pool Widening Analysis (0.85–0.95 Ask Band, WF-Ready)

| Group (0.85 <= ask <= 0.95) | n (Games / Dates) | Hit % [Wilson 95% CI] | Mean Ask | Realized EV/$ after fee | Legs/Date (across 12 band dates) |
|---|---:|---|---:|---:|---:|
| **All Band (price-only baseline)** | 561 (154 / 12) | 92.34% [89.8–94.3%] | 0.9025 | +1.47c | 46.8 |
| **Residual-Qualified (`p_res >= 0.85 & >= ask+fee`)** | **167 (82 / 10)** | **94.01% [89.3–96.7%]** | 0.9070 | **+2.73c** | **13.9** (16.7 on active dates) |
| Residual-Rejected | 394 (138 / 11) | 91.62% [88.5–94.0%] | 0.9006 | +0.94c | 32.8 |
| Own-Beta Qualified (`p_own >= 0.85 & >= ask+fee`) | 88 (62 / 7) | 88.64% [80.3–93.7%] | 0.8897 | -1.01c | 7.3 |
| Own-Beta Rejected | 473 (141 / 12) | 93.02% [90.4–95.0%] | 0.9049 | +1.93c | 39.4 |

**Interpretation:** If the residual model's NBA/SPREAD edge holds forward and clears the clustered CI < 0 + 7-slate / 300-leg / 50-game forward gate, it would widen the pool by **~13.9 legs/band-date** (with a +2.39 pp hit-rate lift and +1.79c/$ EV lift over rejected band legs). Until forward shadow tracking clears the CI gate, **zero live changes** are made.
