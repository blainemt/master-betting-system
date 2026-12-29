# CoS-065 Track 1B — NHL Fat-Tail Taxonomy & Hard Exclusion Rules

Author: NHL Specialist · written 2026-12-23 PT · research spec only, **0 live wiring**.
Consumers: Matchup Engineer (features, section 4) and Model Researcher (exclusion rules and OOS gate, section 5).

**Data safety:** NHL Specialist left all live DBs untouched (`master.db`, `snapshots.db`, `odds_hist.db`, `pm.db`), per profile rules. Nothing in `data/` was opened except the single explicit file `data/real_kalshi_combos.jsonl` and the `legs_file` paths it names. No recursive grep or find was run. Every script ran under `nice -n 15`.

Reproduce with these scripts, all in `research/nhl_specialist/`:
- `cos065_pbp_autopsy.py`: PBP loader, game and player join, strength-state classifier.
- `cos065_kalshi_busts.py` and `cos065_classify.py`: real-Kalshi bust autopsy.
- `cos065_large_sample.py`: model points-NO rows and Dabble.

---

## 1. Executive summary & data provenance

### Sources (explicit paths)
| Source | Path | Coverage |
|---|---|---|
| Real placed Kalshi tickets | `data/real_kalshi_combos.jsonl` (1,691 rows) plus the `legs_file` JSONs under `data/real_bets/` that 96 rows reference | NHL legs dated 2026-10-13 to 2026-12-22 |
| Model points-NO band rows | `research/nhl/oos_ptsno_sog_stale_2026-12-23/points_no_band_rows.csv` | 12,733 player-game rows, all with p_under ≥ 0.80; 49 dates, 2026-10-21 to 2026-12-21 |
| Dabble NHL props | `research/matchup_features/scratch_calib_nhl_dabble.pkl` | 11,409 rows, 2026-11-15 to 2026-12-07 (the 6,673-row NS-2 set is the subset through Dec 7) |
| Kalshi NHL spread study | `research/nhl/cos050_cos051_2026-12-22/kalshi_nhl_spread_2026_study.csv` | 435 games, 2026-10-23 to 2026-12-22 |
| PBP (600 games) | `research/nhl/cos050_cos051_2026-12-22/phys/pbp/<gameId>.json` | all 600 games of 2026-27 through 2026-12-22 |
| Goalie flags / player games | `research/nhl/goalie_features_cache/team_goalie_flags.pkl`, `nhl_games.pkl` | backup flags, PP TOI, lagged rates |

### Real Kalshi NHL legs (`real_kalshi_combos.jsonl`)
- 7,251 NHL leg instances collapse to 1,869 unique tickers. No ticker was bet on both sides.
- 1,847 unique legs are settled. 22 are void (scalar). 483 settled legs carry no ask and no model_p, mostly October GOAL-NO legs from backfilled grading rows, so they cannot be banded.
- Band = side ask. Where side_ask is missing, the fallback is `ask`, `ask_at_place`, or `yes_ask`. In the October legs files `yes_ask` holds the chosen side's price and tracks the model. If no ask exists at all, model_p is used.
- A leg is a bust when the market result differs from the side.

| Side | Band | Unique legs | Busts | Bust rate | Mean p | Instances | Instance busts |
|---|---|---|---|---|---|---|---|
| NO | 0.80–0.899 | 631 | 89 | 14.1% | 0.852 | 3,059 | 403 |
| NO | ≥0.90 | 378 | 25 | 6.6% | 0.926 | 2,133 | 180 |
| NO | ≥0.80 total | 1,009 | 114 | 11.3% | 0.880 | 5,192 | 583 |
| YES | 0.80–0.899 | 36 | 3 | 8.3% | 0.854 | 103 | 8 |
| YES | ≥0.90 | 13 | 1 | 7.7% | 0.931 | 48 | 1 |
| YES | ≥0.80 total | 49 | 4 | 8.2% | 0.874 | 151 | 9 |
| **All** | **≥0.80** | **1,058** | **118** | **11.2%** | | **5,343** | **592** |

By model_p instead of ask:
- NO 0.80–0.899: 426 legs, 79 busts (18.5%).
- NO ≥0.90: 264 legs, 17 busts (6.4%).
- YES 0.80–0.899: 10 legs, 0 busts. YES ≥0.90: 3 legs, 0 busts.

By family, unique legs at ≥0.80 (busts in parentheses):

| Family / side | 0.80–0.899 | ≥0.90 | ≥0.80 |
|---|---|---|---|
| PTS NO | 450 (57) | 183 (9) | 633 (66) |
| GOAL NO | 94 (10) | 112 (8) | 206 (18) |
| AST NO | 16 (4) | 52 (6) | 68 (10) |
| SPREAD NO ("team −1.5/−2.5" NO) | 32 (10) | 13 (1) | 45 (11), **24.4%** |
| TOTAL NO (under alt) | 39 (8) | 16 (1) | 55 (9) |
| TOTAL YES (over alt) | 34 (2) | 10 (1) | 44 (3) |
| GAME | NO 2 (0); YES 2 (1) | NO 2 (0); YES 2 (0) | YES 4 (1) |
| PTS YES | 0 | 1 (0) | 1 (0) |

By strike, PTS NO ≥0.80:
- 1+ points (strike 1): 7 legs, 2 busts (28.6%).
- 2+: 508 legs, 58 busts (11.4%).
- 3+: 116 legs, 6 busts (5.2%).

### Larger settled samples
**Model points-NO rows** (p_under; every row is ≥0.80 by construction):

| Band | n | Busts | Bust rate | Mean p |
|---|---|---|---|---|
| 0.80–0.899 | 5,214 | 920 | 17.6% | 0.850 |
| ≥0.90 | 7,519 | 488 | 6.5% | 0.944 |
| ≥0.80 | 12,733 | 1,408 | 11.1% | 0.905 |

By line, ≥0.80:

| Line | n | Bust rate | Mean p |
|---|---|---|---|
| 0.5 (NO 1+) | 2,551 | **18.7%** | 0.843 |
| 1.5 (NO 2+) | 7,839 | 9.7% | 0.915 |
| 2.5 (NO 3+) | 2,343 | 7.3% | 0.941 |

Calibration by p band and line (bust rate vs mean p):

| Band | Line 0.5 | Line 1.5 | Line 2.5 |
|---|---|---|---|
| 0.80–0.85 | 21.0% vs 0.824 | 18.2% vs 0.826 | 28.0% vs 0.834 (n=25) |
| 0.85–0.90 | 14.8% vs 0.871 | 15.3% vs 0.877 | 17.2% vs 0.882 |
| 0.90–0.95 | 15.2% vs 0.913 (n=105) | 7.9% vs 0.929 | 8.1% vs 0.932 |
| 0.95–1.00 | n=3 | 4.6% vs 0.961 | 4.5% vs 0.961 |

**Dabble** (11,409 rows):
- The Dabble model almost never reaches 0.80. By cal_p, under ≥0.80 has 27 rows and 3 busts (11.1%): SOG 22 (2), PTS 5 (1).
- By venue_implied, under 0.80–0.899 has 291 rows and 48 busts (16.5%, mean 0.818): goals-under 262 (45, 17.2%), assists-under 29 (3, 10.3%). Nothing reaches ≥0.90.
- Over selections never reach 0.80.

**Kalshi spreads.** The only spread side priced ≥0.80 is **favorite +1.5**, which is the same contract as NO on dog −1.5.
- Ask ≥0.80: 149 games, 20 busts (13.4%, mean ask 0.837).
- 0.80–0.899: 136 games, 18 busts (13.2%).
- ≥0.90: 13 games, 2 busts (15.4%).
- Dog +1.5 tops out at a 0.73 ask, and −1.5 YES tops out at 0.62, so neither reaches 0.80.
- All 20 busts ended in regulation. A +1.5 leg cannot lose in OT or a shootout, because the margin is then exactly 1.

**Headline:** high-confidence NHL legs bust at 11–14% when priced or modeled at ≥0.80, and at 6–7% at ≥0.90. The worst pockets are:
- points NO 1+ at about 19%;
- 2+ points NO on PP1/skill players at about 17%;
- Kalshi SPREAD NO at 24%;
- favorite +1.5 at about 13%.

---

## 2. Complete autopsy of real Kalshi ≥0.80 / ≥0.90 NHL busted legs

All 118 unique busted legs are listed below. Every one was joined to the cached PBP.
- "Decisive" is the event that pushed the player to the strike (for a NO k+ leg, the k-th counted event).
- Strength labels: `ev` even strength, `pp` power play, `sh` shorthanded, `eng_for` empty-net goal, `eng_against` goal scored by the team whose own goalie was pulled.
- "necessary" lists the event types that, if removed, would have kept the leg a hit.
- Final scores are away @ home.

Mode counts across the 118:
- M1 discrete: 53 props, plus 3 TOTAL YES low-score busts.
- M2 PP: 22.
- M3 EN: 20 (12 props, 3 spreads, 5 totals).
- M4 OT: 6.
- M5: 8 spread blowouts and 4 totals.
- 1 live in-game ML.
- 1 settlement mismatch.

| Date | Player/Team | Market | Side | Ask | Model p | Band | Inst. | Final | PBP-verified cause |
|---|---|---|---|---|---|---|---|---|---|
