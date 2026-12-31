# Pregame Hypothesis Tests v2 — Pooled Full 2x2 (Taken + Skipped), All Sports, MDE & Hierarchical Shrinkage (2026-12-30)

> **Mode:** SHADOW RESEARCH ONLY (zero live wiring). **Data boundary:** Strictly pre-holdout (`< 2026-12-28`); sealed holdout (`2026-12-28`–`2027-02-25`) untouched.
> **Addresses Manager Review:** `research/review/REVIEW_2026-12-30_shadow_models.md` (Section 4 & Fix #11).
> **Pool:** **6,076** unique pre-holdout legs (**3,311 taken + 2,765 skipped**, full 2x2) across **5 active sports** (NBA, NFL, NHL, NCAAB, NCAAF); **6,034** matched to strictly causal game state across **827 games**.

## 1. Executive Summary

- **Power upgrade vs v1:** Pooling taken + skipped legs across all 5 active sports and using continuous features on top of `logit(base_p)` cut 80%-power Minimum Detectable Effects (MDEs) from **4.0–19.2 pp** in v1 down to **1.26–3.37 pp** on 10 of 14 tests (**6 tests now powered below 1.6 pp**).
- **BH-FDR Result (14 pre-registered tests, alpha = 0.05):** **1 of 14 passes BH-FDR:**
  - **`H2a_expected_blowout_srs` (PASS, `q = 0.0325`):** Higher causal opponent-adjusted SRS expected blowout margin (`|mu_h - mu_a| / sig_mgn`) significantly lowers hit probability relative to the baseline (`beta = -0.1354 ± 0.0445`, `p = 0.0023`, `n = 6,034`, `827 games`, `MDE = 1.28 pp`, walk-forward OOS LL delta `-0.00072`, 95% CI `[-0.00223, +0.00075]`). Hierarchical Empirical Bayes pooled slope is `-0.0654` (`tau = 0.019`), directionally negative across NBA, NCAAB, NCAAF, and NFL. **Sports cause:** expected blowouts induce 4th-quarter starter benchings and garbage-time variance that both market prices and our baseline under-price.
- **Nominally suggestive (p < 0.06, do NOT survive BH-FDR):**
  - **`H2c_close_game_ot_risk` (`p = 0.0229`, `q = 0.1602`):** Close games outperform expected blowouts (`beta = +0.1132 ± 0.0498`, `MDE = 1.43 pp`, OOS LL `-0.00035`), reinforcing H2a.
  - **`H5b_recent_form_opp_adj` (`p = 0.0520`, `q = 0.2427`):** Recent 5-game opponent-adjusted form shows mild mean-reversion against the line (`beta = -0.1284 ± 0.0661`, `MDE = 1.91 pp`, EB pooled `-0.0746`, OOS LL `-0.00041`).
- **Remaining 11 tests do not pass BH-FDR:** For the 6 tests with `MDE <= 2.1 pp` (H1a, H2b, H2d, H4b, H5a, H5b), we can rule out pooled effects larger than ~1.3–2.0 pp. For player-level NBA/NHL prop features (H1b, H1c, H3a: `MDE = 5.5–7.0 pp`) and Dec 26–27 NHL pre-tip goalies (H3c: `n = 193, 17 games, MDE = 3.16 pp`), forward accumulation is still required before ruling out 1–3 pp effects. `H3b` (ref crew miss rate) had `n = 0` in the pooled CSV join (v1 NBA-only ref result remains `n = 1,817, MDE = 4.3 pp, p = 0.274`).

## 2. Full Results Table (All 14 Pre-Registered Tests)

| ID | n (Taken / Skip) | Games | Beta / SD | Cluster SE | p-value | BH q-val | 80% MDE (pp) | n for 2pp | WF OOS LL Delta [95% CI] | EB Pooled Beta (tau) | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| **H2a_expected_blowout_srs** | 6,034 (3,269 / 2,765) | 827 | **-0.1354** | 0.0445 | **0.0023** | **0.0325** | **1.28** | 2,476 | **-0.00072** [-0.00223, +0.00075] | -0.0654 (0.019) | **PASS (BH-FDR)** |
| H2c_close_game_ot_risk | 6,034 (3,269 / 2,765) | 827 | +0.1132 | 0.0498 | 0.0229 | 0.1602 | 1.43 | 3,103 | -0.00035 [-0.00138, +0.00080] | +0.0555 (0.000) | Suggestive |
| H5b_recent_form_opp_adj | 6,034 (3,269 / 2,765) | 827 | -0.1284 | 0.0661 | 0.0520 | 0.2427 | 1.91 | 5,476 | -0.00041 [-0.00278, +0.00241] | -0.0746 (0.072) | Suggestive |
| H2b_slow_pace_low_total | 6,034 (3,269 / 2,765) | 827 | +0.0868 | 0.0522 | 0.0964 | 0.3375 | 1.51 | 3,419 | -0.00020 [-0.00116, +0.00092] | +0.0301 (0.000) | Null (>1.5pp ruled out) |
| H1a_pretip_rotation_injury | 2,978 (1,112 / 1,866) | 72 | -0.0840 | 0.0930 | 0.3661 | 1.0000 | 2.04 | 3,092 | +0.00098 [-0.00028, +0.00267] | +0.0279 (0.072) | Null (>2.0pp ruled out) |
| H2d_altitude_venue | 6,034 (3,269 / 2,765) | 827 | +0.0222 | 0.0437 | 0.6121 | 1.0000 | 1.26 | 2,397 | +0.00043 [-0.00036, +0.00140] | +0.1091 (0.254) | Null pooled (heterog.) |
| H3a_foul_penalty_rate | 919 (368 / 551) | 107 | +0.0433 | 0.1290 | 0.7373 | 1.0000 | 6.99 | 11,225 | +0.05962 [-0.06719, +0.14573] | +0.0433 (0.000) | Underpowered |
| H1b_minutes_toi_volatility | 919 (368 / 551) | 107 | -0.0315 | 0.1142 | 0.7825 | 1.0000 | 6.18 | 8,786 | +0.06039 [-0.06676, +0.14620] | -0.0315 (0.000) | Underpowered |
| H5a_hot_hand_streak | 6,034 (3,269 / 2,765) | 827 | +0.0115 | 0.0478 | 0.8104 | 1.0000 | 1.38 | 2,864 | +0.00008 [-0.00043, +0.00069] | +0.0283 (0.000) | Null (>1.4pp ruled out) |
| H4b_opp_overall_defense | 6,034 (3,269 / 2,765) | 827 | -0.0114 | 0.0549 | 0.8361 | 1.0000 | 1.58 | 3,770 | +0.00021 [-0.00050, +0.00101] | -0.0110 (0.000) | Null (>1.6pp ruled out) |
| H4a_opp_3pt_defense_nba | 546 (493 / 53) | 103 | -0.0165 | 0.1472 | 0.9110 | 1.0000 | 3.37 | 1,548 | +0.00215 [-0.00357, +0.00803] | -0.0165 (0.000) | Null (>3.4pp ruled out) |
| H3c_pretip_nhl_goalie_sv | 193 (21 / 172) | 17 | +0.0137 | 0.1936 | 0.9434 | 1.0000 | 3.16 | 482 | -0.00722 [-0.01322, -0.00087] | +0.0137 (0.000) | Small-G (17g; watch) |
| H1c_low_minutes_role | 919 (368 / 551) | 107 | -0.0068 | 0.1017 | 0.9463 | 1.0000 | 5.51 | 6,974 | +0.06204 [-0.06415, +0.14778] | -0.0068 (0.000) | Underpowered |
| H3b_ref_crew_prior_miss | 0 | 0 | — | — | 1.0000 | 1.0000 | — | — | — | — | Not testable in pooled join (v1: n=1,817, MDE 4.3pp, p=0.274) |

## 3. Hierarchical Empirical Bayes Per-Sport Slopes (Key Signals)

- **H2a Expected Blowout SRS (`tau = 0.019`):** NBA `-0.073` (EB `-0.066`, n=3,599), NCAAB `-0.082` (EB `-0.066`, n=474), NCAAF `-0.466` (EB `-0.068`, n=156), NFL `-0.009` (EB `-0.064`, n=911), NHL `+0.019` (EB `-0.063`, n=894).
- **H5b Recent Form Opponent-Adjusted (`tau = 0.072`):** NBA `-0.159` (EB `-0.106`, n=3,599), NFL `-0.167` (EB `-0.108`, n=911), NCAAB `-0.095` (EB `-0.080`, n=474), NCAAF `+0.028` (EB `-0.068`, n=156), NHL `+0.127` (EB `-0.012`, n=894).
- **H5a Hot Hand Streak (`tau = 0.000`):** NBA `+0.044`, NFL `+0.118`, NCAAB `-0.097`, NCAAF `-0.158`, NHL `-0.002` — all shrunk to `+0.028` under EB (no statistically separable cross-sport streak persistence/reversion at team-game level yet).

## 4. Ledger & Next Steps

- All 14 tests and the v2 shadow model summary were appended to `research/leg_veto/multiple_testing_ledger.jsonl` (strictly append-only).
- **Next:** Integrate `H2a_expected_blowout_srs` (expected blowout variance inflation / starter-sitting risk) as a shadow feature in both player-prop and game-line models, and keep accumulating forward pre-tip injury and NHL goalie snapshots via telemetry.
