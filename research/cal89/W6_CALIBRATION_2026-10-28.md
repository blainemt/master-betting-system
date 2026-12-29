# W6 calibration / shrink — NOT-READY

Retrospective expanding-window evaluation by PT event-start slate date, separately by source/league. Earliest contract capture precedes threshold and grade filtering. Source cohorts overlap; never pool. Minimum 30 earlier-date train rows (diagnostic only). Ridge Platt prior centered on identity. Shrink alpha in {0,.25,.5,.75,1} chosen by earlier-date log loss; real Kalshi asks only, no imputed Dabble asks. Compare raw/adjusted on identical eligible rows and identical raw >=.89 rows; adjusted >=.89 is a different selected cohort. Historical grade availability timestamps are not reconstructed; this is date-held-out retrospective evidence, not an executable forward replay. Official-list hit_prob may include existing market_blend calibration; no new market probability is presented as a raw model estimate. Wilson intervals are descriptive and ignore game correlation. No prospective locked OOS pass; no default/weight/order changes.

| Cohort | Model bucket | N | Mean model | Hit | Wilson 95% |
|---|---|---:|---:|---:|---|
| official_list/nba | 00-05 | 0 | — | — | — |
| official_list/nba | 05-10 | 0 | — | — | — |
| official_list/nba | 10-15 | 0 | — | — | — |
| official_list/nba | 15-20 | 0 | — | — | — |
| official_list/nba | 20-25 | 0 | — | — | — |
| official_list/nba | 25-30 | 0 | — | — | — |
| official_list/nba | 30-35 | 0 | — | — | — |
| official_list/nba | 35-40 | 0 | — | — | — |
| official_list/nba | 40-45 | 0 | — | — | — |
| official_list/nba | 45-50 | 0 | — | — | — |
| official_list/nba | 50-55 | 0 | — | — | — |
| official_list/nba | 55-60 | 7 | 59.3% | 85.7% | 48.7%–97.4% |
| official_list/nba | 60-65 | 49 | 62.7% | 67.3% | 53.4%–78.8% |
| official_list/nba | 65-70 | 24 | 67.0% | 70.8% | 50.8%–85.1% |
| official_list/nba | 70-75 | 39 | 72.4% | 87.2% | 73.3%–94.4% |
| official_list/nba | 75-80 | 64 | 77.8% | 90.6% | 81.0%–95.6% |
| official_list/nba | 80-85 | 51 | 82.4% | 84.3% | 72.0%–91.8% |
| official_list/nba | 85-90 | 40 | 87.5% | 80.0% | 65.2%–89.5% |
| official_list/nba | 90-95 | 42 | 92.9% | 85.7% | 72.2%–93.3% |
| official_list/nba | 95-100 | 75 | 96.9% | 97.3% | 90.8%–99.3% |
| official_list/nhl | 00-05 | 0 | — | — | — |
| official_list/nhl | 05-10 | 0 | — | — | — |
| official_list/nhl | 10-15 | 0 | — | — | — |
| official_list/nhl | 15-20 | 0 | — | — | — |
| official_list/nhl | 20-25 | 0 | — | — | — |
| official_list/nhl | 25-30 | 1 | 29.4% | 0.0% | 0.0%–79.3% |
| official_list/nhl | 30-35 | 8 | 32.8% | 37.5% | 13.7%–69.4% |
| official_list/nhl | 35-40 | 11 | 37.1% | 54.5% | 28.0%–78.7% |
| official_list/nhl | 40-45 | 6 | 43.0% | 50.0% | 18.8%–81.2% |
| official_list/nhl | 45-50 | 7 | 47.9% | 42.9% | 15.8%–75.0% |
| official_list/nhl | 50-55 | 6 | 51.2% | 66.7% | 30.0%–90.3% |
| official_list/nhl | 55-60 | 14 | 59.3% | 71.4% | 45.4%–88.3% |
| official_list/nhl | 60-65 | 37 | 62.1% | 56.8% | 40.9%–71.3% |
| official_list/nhl | 65-70 | 16 | 67.5% | 56.2% | 33.2%–76.9% |
| official_list/nhl | 70-75 | 5 | 72.4% | 60.0% | 23.1%–88.2% |
| official_list/nhl | 75-80 | 1 | 75.6% | 100.0% | 20.7%–100.0% |
| official_list/nhl | 80-85 | 1 | 81.0% | 100.0% | 20.7%–100.0% |
| official_list/nhl | 85-90 | 0 | — | — | — |
| official_list/nhl | 90-95 | 0 | — | — | — |
| official_list/nhl | 95-100 | 0 | — | — | — |
| pick_log/nba | 00-05 | 14 | 2.3% | 35.7% | 16.3%–61.2% |
| pick_log/nba | 05-10 | 5 | 7.8% | 60.0% | 23.1%–88.2% |
| pick_log/nba | 10-15 | 11 | 12.6% | 54.5% | 28.0%–78.7% |
| pick_log/nba | 15-20 | 27 | 18.2% | 40.7% | 24.5%–59.3% |
| pick_log/nba | 20-25 | 54 | 22.6% | 48.1% | 35.4%–61.1% |
| pick_log/nba | 25-30 | 73 | 27.8% | 52.1% | 40.8%–63.1% |
| pick_log/nba | 30-35 | 96 | 32.8% | 41.7% | 32.3%–51.7% |
| pick_log/nba | 35-40 | 111 | 37.6% | 45.9% | 37.0%–55.2% |
| pick_log/nba | 40-45 | 132 | 42.7% | 53.8% | 45.3%–62.1% |
| pick_log/nba | 45-50 | 189 | 47.6% | 53.4% | 46.3%–60.4% |
| pick_log/nba | 50-55 | 794 | 52.8% | 55.3% | 51.8%–58.7% |
| pick_log/nba | 55-60 | 745 | 57.0% | 57.6% | 54.0%–61.1% |
| pick_log/nba | 60-65 | 403 | 62.4% | 59.1% | 54.2%–63.8% |
| pick_log/nba | 65-70 | 282 | 67.3% | 67.0% | 61.3%–72.2% |
| pick_log/nba | 70-75 | 185 | 72.1% | 65.4% | 58.3%–71.9% |
| pick_log/nba | 75-80 | 126 | 77.3% | 69.0% | 60.5%–76.5% |
| pick_log/nba | 80-85 | 75 | 82.2% | 53.3% | 42.2%–64.2% |
| pick_log/nba | 85-90 | 29 | 87.4% | 65.5% | 47.3%–80.1% |
| pick_log/nba | 90-95 | 29 | 92.5% | 82.8% | 65.5%–92.4% |
| pick_log/nba | 95-100 | 33 | 97.5% | 78.8% | 62.2%–89.3% |
| pick_log/nfl | 00-05 | 0 | — | — | — |
| pick_log/nfl | 05-10 | 0 | — | — | — |
| pick_log/nfl | 10-15 | 0 | — | — | — |
| pick_log/nfl | 15-20 | 0 | — | — | — |
| pick_log/nfl | 20-25 | 0 | — | — | — |
| pick_log/nfl | 25-30 | 0 | — | — | — |
| pick_log/nfl | 30-35 | 1 | 33.5% | 0.0% | 0.0%–79.3% |
| pick_log/nfl | 35-40 | 1 | 39.5% | 100.0% | 20.7%–100.0% |
| pick_log/nfl | 40-45 | 3 | 42.4% | 33.3% | 6.1%–79.2% |
| pick_log/nfl | 45-50 | 3 | 48.2% | 33.3% | 6.1%–79.2% |
| pick_log/nfl | 50-55 | 6 | 53.2% | 66.7% | 30.0%–90.3% |
| pick_log/nfl | 55-60 | 12 | 57.3% | 50.0% | 25.4%–74.6% |
| pick_log/nfl | 60-65 | 6 | 61.8% | 83.3% | 43.6%–97.0% |
| pick_log/nfl | 65-70 | 3 | 68.2% | 0.0% | 0.0%–56.2% |
| pick_log/nfl | 70-75 | 0 | — | — | — |
| pick_log/nfl | 75-80 | 0 | — | — | — |
| pick_log/nfl | 80-85 | 0 | — | — | — |
| pick_log/nfl | 85-90 | 0 | — | — | — |
| pick_log/nfl | 90-95 | 0 | — | — | — |
| pick_log/nfl | 95-100 | 0 | — | — | — |
| pick_log/nhl | 00-05 | 0 | — | — | — |
| pick_log/nhl | 05-10 | 0 | — | — | — |
| pick_log/nhl | 10-15 | 1 | 14.5% | 100.0% | 20.7%–100.0% |
| pick_log/nhl | 15-20 | 2 | 16.7% | 0.0% | 0.0%–65.8% |
| pick_log/nhl | 20-25 | 2 | 20.7% | 50.0% | 9.5%–90.5% |
| pick_log/nhl | 25-30 | 4 | 28.5% | 75.0% | 30.1%–95.4% |
| pick_log/nhl | 30-35 | 5 | 32.8% | 20.0% | 3.6%–62.4% |
| pick_log/nhl | 35-40 | 26 | 38.1% | 50.0% | 32.1%–67.9% |
| pick_log/nhl | 40-45 | 52 | 42.8% | 36.5% | 24.8%–50.1% |
| pick_log/nhl | 45-50 | 65 | 47.5% | 47.7% | 36.0%–59.6% |
| pick_log/nhl | 50-55 | 193 | 52.6% | 53.4% | 46.3%–60.3% |
| pick_log/nhl | 55-60 | 175 | 57.5% | 61.7% | 54.3%–68.6% |
| pick_log/nhl | 60-65 | 136 | 62.3% | 50.0% | 41.7%–58.3% |
| pick_log/nhl | 65-70 | 100 | 67.6% | 70.0% | 60.4%–78.1% |
| pick_log/nhl | 70-75 | 71 | 71.8% | 69.0% | 57.5%–78.6% |
| pick_log/nhl | 75-80 | 15 | 76.4% | 73.3% | 48.0%–89.1% |
| pick_log/nhl | 80-85 | 11 | 82.3% | 72.7% | 43.4%–90.3% |
| pick_log/nhl | 85-90 | 7 | 87.4% | 71.4% | 35.9%–91.8% |
| pick_log/nhl | 90-95 | 1 | 93.5% | 100.0% | 20.7%–100.0% |
| pick_log/nhl | 95-100 | 0 | — | — | — |

## Held-out slate dates

| Cohort | Test date | Train/test | Method | Parameter | Raw ≥89 n | Raw mean / hit | Adjusted mean (same rows) | Raw / adjusted log loss (same ≥89) | Adjusted ≥89 n / hit | Joint raw / adjusted |
|---|---|---|---|---|---:|---|---|---|---|---|
| official_list/nba | 2026-10-22 | 209/16 | platt | [0.5451011825953662, 0.5714786884603401] | 2 | 91.7% / 100.0% | 87.2% | 0.08710174868398265 / 0.1372904998721564 | 0 / — | 0 / 0 |
| official_list/nba | 2026-10-22 | 209/16 | shrink_ask | 0.75 | 2 | 91.7% / 100.0% | 93.4% | 0.08710174868398265 / 0.06811508165327888 | 7 / 100.0% | 0 / 0 |
| official_list/nba | 2026-10-28 | 225/166 | platt | [0.5957392032558942, 0.5529640949300372] | 26 | 91.7% / 100.0% | 87.4% | 0.08676488890114563 / 0.1350986255676159 | 5 / 100.0% | 0 / 0 |
| official_list/nba | 2026-10-28 | 225/166 | shrink_ask | 0.75 | 26 | 91.7% / 100.0% | 95.9% | 0.08676488890114563 / 0.04212773480980568 | 73 / 93.2% | 0 / 0 |
| official_list/nhl | 2026-10-28 | 67/46 | platt | [-0.05455333838398314, 0.8922075806493339] | 0 | — / — | — | None / None | 0 / — | 0 / 0 |
| official_list/nhl | 2026-10-28 | 67/46 | shrink_ask | None | 0 | — / — | — | None / None | 0 / — | 0 / 0 |
| pick_log/nba | 2026-10-22 | 1916/184 | platt | [0.25123727649627847, 0.2911253877022455] | 1 | 94.2% / 100.0% | 74.4% | 0.05923983607051043 / 0.2961048038267752 | 0 / — | 0 / 0 |
| pick_log/nba | 2026-10-22 | 1916/184 | shrink_ask | None | 0 | — / — | — | None / None | 0 / — | 0 / 0 |
| pick_log/nba | 2026-10-28 | 2100/1313 | platt | [0.2506644452531603, 0.30393614889783066] | 18 | 94.2% / 94.4% | 76.1% | 0.19307703439032553 / 0.32970649857589635 | 0 / — | 0 / 0 |
| pick_log/nba | 2026-10-28 | 2100/1313 | shrink_ask | None | 0 | — / — | — | None / None | 0 / — | 0 / 0 |
| pick_log/nhl | 2026-10-22 | 130/584 | platt | [0.17220358521694604, 0.9169788388357348] | 0 | — / — | — | None / None | 0 / — | 0 / 0 |
| pick_log/nhl | 2026-10-22 | 130/584 | shrink_ask | None | 0 | — / — | — | None / None | 0 / — | 0 / 0 |
| pick_log/nhl | 2026-10-28 | 714/152 | platt | [-0.009077903941996254, 0.8495252809973222] | 1 | 89.3% / 100.0% | 85.7% | 0.11362904919102777 / 0.154436421252415 | 0 / — | 0 / 0 |
| pick_log/nhl | 2026-10-28 | 714/152 | shrink_ask | None | 0 | — / — | — | None / None | 0 / — | 0 / 0 |

## history_n: NOT-YET

{
  "coverage": {
    "history_bearing_rows": 5122,
    "history_bearing_ge89_rows": 635,
    "unique_pregame_ge89_history_contracts": 35,
    "ungraded_or_nonbinary_contracts": 10,
    "joined_binary_contracts": 25
  },
  "strata": {
    "0-9": {
      "n": 25,
      "wins": 25,
      "hit_rate": 1.0,
      "wilson95": [
        0.8668035060468213,
        1.0
      ],
      "mean_model": 0.9173374600279629
    },
    "10-29": {
      "n": 0,
      "wins": 0,
      "hit_rate": null,
      "wilson95": null,
      "mean_model": null
    },
    "30+": {
      "n": 0,
      "wins": 0,
      "hit_rate": null,
      "wilson95": null,
      "mean_model": null
    }
  },
  "methodology": "All freeze versions, earliest history-bearing >=89 pregame capture per contract; exact-contract grades joined across all versions, conflicting/nonbinary grades excluded. Diagnostic selection differs from official lists; not an OOS shrink comparison."
}

Grades are joined across exact contracts and freeze versions; only metadata captured before start is used. Unknown history is not zero history or rookie status. No causal shrink comparison can be inferred from descriptive strata.

## Recommendation without relaxing 89/90

Prioritize better supported alternative strikes with captured calibrated model ≥.89 and executable ask ≤.90, model–ask gap ≤.15, plus pregame confirmed starter/in-lineup evidence for props. Main lines near 50–60 cents paired with ≥89 model estimates are disagreement, not validated value. Game lines avoid player-role gates but still need independent calibration and current prices. Live-only is not justified by the one-night replay: freeze live probabilities, bid/ask, time, state and outcomes on multiple future dates, then evaluate first admission per contract and independent games. Do not use repeated scans as independent trials.

A readiness pass requires a locked method evaluated on multiple later slate dates, adequate distinct games and ≥89 selected legs, paired log-loss/Brier and calibration improvement, game/date clustered uncertainty, and actual surviving joint-filter legs. A downward recalibration can improve calibration while producing zero ≥89 legs. No promotion, orders, production flag or default change is warranted.
