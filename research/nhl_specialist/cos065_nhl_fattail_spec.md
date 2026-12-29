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
| 2026-10-29 | Vancouver ML | GAME | YES | 0.87 |  | 0.80-0.899 | 2 | VAN 2 @ SJS 3 (REG) | live_in_game_ML: live in-game placement (C5_live, 2nd period); VAN lost 2-3 in regulation |
| 2026-10-29 | Mark Jankowski | GOAL 1+ | NO | 0.84 | 0.81 | 0.80-0.899 | 4 | CBJ 2 @ CAR 3 (REG) | M1_discrete: decisive G ev REG; count 1 vs strike 1; necessary: - opp-backup; total 5 |
| 2026-10-29 | Quinn Hughes | GOAL 1+ | NO | 0.85 | 0.81 | 0.80-0.899 | 4 | NYI 4 @ MIN 3 (OT) | M1_discrete: decisive G ev REG; count 1 vs strike 1; necessary: -; total 7 |
| 2026-10-29 | Mikey Anderson | GOAL 1+ | NO | 0.96 | 0.95 | >=0.90 | 2 | OTT 5 @ LAK 6 (OT) | M1_discrete: decisive G ev REG; count 1 vs strike 1; necessary: - opp-backup; total 11 |
| 2026-10-29 | Anthony Cirelli | GOAL 1+ | NO | 0.80 | 0.77 | 0.80-0.899 | 2 | WPG 4 @ TBL 6 (REG) | M2_PP: decisive G pp REG; count 1 vs strike 1; necessary: pp; total 10 |
| 2026-10-29 | Pontus Holmberg | GOAL 1+ | NO | 0.87 | 0.82 | 0.80-0.899 | 2 | WPG 4 @ TBL 6 (REG) | M3_EN: decisive G eng_for REG; count 1 vs strike 1; necessary: en; total 10 |
| 2026-10-29 | St. Louis wins by over 2.5 g | SPREAD -2.5 | NO | 0.82 | 0.85 | 0.80-0.899 | 4 | BOS 1 @ STL 4 (REG) | M5_blowout: STL margin 3 (without EN goals 3), EN goals 0; not EN-dependent; team backup=False |
| 2026-10-29 | Montreal wins by over 1.5 go | SPREAD -1.5 | NO | 0.81 | 0.81 | 0.80-0.899 | 2 | MTL 5 @ DAL 2 (REG) | M5_blowout: MTL margin 3 (without EN goals 2), EN goals 1; not EN-dependent; team backup=True |
| 2026-10-29 | game total | TOTAL U10.5 | NO | 0.82 |  | 0.80-0.899 | 2 | BUF 7 @ ANA 6 (REG) | M5_highscore: total 13 vs line 10.5; EN goals 2 |
| 2026-10-29 | game total | TOTAL U9.5 | NO | 0.87 |  | 0.80-0.899 | 2 | OTT 5 @ LAK 6 (OT) | M5_highscore: total 11 vs line 9.5; EN goals 1 |
| 2026-10-29 | Over 8.5 goals scored | TOTAL U8.5 | NO | 0.84 | 0.86 | 0.80-0.899 | 6 | OTT 5 @ LAK 6 (OT) | M5_highscore: total 11 vs line 8.5; EN goals 1 |
| 2026-10-29 | Over 8.5 goals scored | TOTAL U8.5 | NO | 0.84 | 0.81 | 0.80-0.899 | 2 | WPG 4 @ TBL 6 (REG) | M3_EN: total 10 vs line 8.5; EN goals 2 |
| 2026-11-04 | game total | TOTAL O4.5 | YES | 0.81 |  | 0.80-0.899 | 2 | CGY 1 @ SEA 2 (OT) | M1_lowscore: total 3 vs line 4.5; EN goals 0 |
| 2026-11-04 | game total | TOTAL O3.5 | YES | 0.92 |  | >=0.90 | 1 | OTT 2 @ BUF 1 (REG) | M1_lowscore: total 3 vs line 3.5; EN goals 0 |
| 2026-11-14 | FLA | SPREAD -2.5 | NO | 0.82 | 0.81 | 0.80-0.899 | 1 | FLA 4 @ STL 1 (REG) | M5_blowout: FLA margin 3 (without EN goals 3), EN goals 0; not EN-dependent; team backup=True |
| 2026-11-14 | MIN | SPREAD -2.5 | NO | 0.80 | 0.81 | 0.80-0.899 | 1 | MIN 6 @ BOS 2 (REG) | M5_blowout: MIN margin 4 (without EN goals 3), EN goals 1; not EN-dependent; team backup=False |
| 2026-11-14 | NJD | SPREAD -2.5 | NO | 0.80 | 0.81 | 0.80-0.899 | 1 | NJD 7 @ WSH 4 (REG) | M3_EN: NJD margin 3 (without EN goals 2), EN goals 1; EN necessary; team backup=False |
| 2026-11-14 | game total | TOTAL U8.5 | NO | 0.81 | 0.82 | 0.80-0.899 | 1 | NJD 7 @ WSH 4 (REG) | M5_highscore: total 11 vs line 8.5; EN goals 1 |
| 2026-11-14 | game total | TOTAL U8.5 | NO | 0.81 | 0.81 | 0.80-0.899 | 1 | SJS 6 @ UTA 5 (SO) | M3_EN: total 11 vs line 8.5; EN goals 3 |
| 2026-11-21 | Adam Fantilli | PTS 2+ | NO | 0.80 | 0.85 | 0.80-0.899 | 4 | CBJ 4 @ TOR 3 (REG) | M1_discrete: decisive A1 ev REG; count 2 vs strike 2; necessary: pp opp-backup; total 7 |
| 2026-11-21 | Matthew Knies | PTS 2+ | NO | 0.81 | 0.85 | 0.80-0.899 | 4 | CBJ 4 @ TOR 3 (REG) | M1_discrete: decisive G ev REG; count 2 vs strike 2; necessary: pp opp-backup; total 7 |
| 2026-11-21 | Jake Sanderson | PTS 2+ | NO | 0.80 | 0.82 | 0.80-0.899 | 2 | LAK 2 @ OTT 4 (REG) | M2_PP: decisive A2 pp REG sec.assist; count 2 vs strike 2; necessary: pp opp-backup; total 6 |
| 2026-11-21 | Brock Boeser | PTS 2+ | NO | 0.81 | 0.80 | 0.80-0.899 | 8 | MIN 3 @ VAN 4 (SO) | M1_discrete: decisive A1 ev REG; count 3 vs strike 2; necessary: -; total 7 |
| 2026-11-21 | Jake Neighbours | PTS 2+ | NO | 0.87 | 0.89 | 0.80-0.899 | 4 | NJD 6 @ STL 9 (REG) | M2_PP: decisive A2 pp REG sec.assist; count 5 vs strike 2; necessary: -; total 15 |
| 2026-11-21 | Philip Broberg | PTS 2+ | NO | 0.88 | 0.89 | 0.80-0.899 | 2 | NJD 6 @ STL 9 (REG) | M1_discrete: decisive A2 ev REG sec.assist; count 3 vs strike 2; necessary: -; total 15 |
| 2026-11-21 | Kaapo Kakko | PTS 2+ | NO | 0.88 | 0.90 | 0.80-0.899 | 14 | SEA 3 @ SJS 4 (REG) | SETTLEMENT MISMATCH: Kalshi expiration_value=2 but PBP/box = 1 pt |
| 2026-11-21 | Dmitry Orlov | PTS 2+ | NO | 0.89 | 0.92 | 0.80-0.899 | 12 | SEA 3 @ SJS 4 (REG) | M2_PP: decisive A1 pp REG; count 3 vs strike 2; necessary: pp; total 7 |
| 2026-11-21 | Ivar Stenberg | PTS 2+ | NO | 0.83 | 0.83 | 0.80-0.899 | 6 | SEA 3 @ SJS 4 (REG) | M2_PP: decisive G pp REG; count 2 vs strike 2; necessary: pp; total 7 |
| 2026-11-21 | Tomas Hertl | PTS 2+ | NO | 0.85 | 0.86 | 0.80-0.899 | 4 | VGK 5 @ WPG 4 (SO) | M1_discrete: decisive A1 ev REG; count 2 vs strike 2; necessary: pp; total 9 |
| 2026-11-21 | Charlie McAvoy | PTS 2+ | NO | 0.82 | 0.86 | 0.80-0.899 | 4 | WSH 5 @ BOS 7 (REG) | M1_discrete: decisive A1 ev REG; count 3 vs strike 2; necessary: - opp-backup; total 12 |
| 2026-11-21 | Elias Lindholm | PTS 2+ | NO | 0.82 | 0.85 | 0.80-0.899 | 2 | WSH 5 @ BOS 7 (REG) | M1_discrete: decisive A2 ev REG sec.assist; count 5 vs strike 2; necessary: - opp-backup; total 12 |
| 2026-11-21 | Morgan Geekie | PTS 2+ | NO | 0.80 | 0.85 | 0.80-0.899 | 4 | WSH 5 @ BOS 7 (REG) | M1_discrete: decisive A1 ev REG; count 3 vs strike 2; necessary: - opp-backup; total 12 |
| 2026-11-21 | Dylan Strome | PTS 2+ | NO | 0.81 | 0.85 | 0.80-0.899 | 2 | WSH 5 @ BOS 7 (REG) | M2_PP: decisive A1 pp REG; count 2 vs strike 2; necessary: pp; total 12 |
| 2026-11-22 | Game total | TOTAL U8.5 | NO | 0.80 | 0.82 | 0.80-0.899 | 6 | CHI 6 @ VAN 3 (REG) | M3_EN: total 9 vs line 8.5; EN goals 1 |
| 2026-11-22 | Game total | TOTAL U8.5 | NO | 0.83 | 0.86 | 0.80-0.899 | 2 | EDM 4 @ STL 5 (SO) | M3_EN: total 9 vs line 8.5; EN goals 4 |
| 2026-11-25 | Joel Farabee | PTS 2+ | NO | 0.83 | 0.86 | 0.80-0.899 | 8 | CGY 6 @ PIT 3 (REG) | M1_discrete: decisive A1 ev REG; count 2 vs strike 2; necessary: -; total 9 |
| 2026-11-25 | Brock Nelson | PTS 2+ | NO | 0.84 | 0.86 | 0.80-0.899 | 8 | MTL 0 @ COL 6 (REG) | M1_discrete: decisive A2 ev REG sec.assist; count 2 vs strike 2; necessary: pp; total 6 |
| 2026-11-25 | Devon Toews | PTS 2+ | NO | 0.87 | 0.88 | 0.80-0.899 | 8 | MTL 0 @ COL 6 (REG) | M1_discrete: decisive G ev REG; count 2 vs strike 2; necessary: pp; total 6 |
| 2026-11-25 | Jake Sanderson | PTS 2+ | NO | 0.88 | 0.89 | 0.80-0.899 | 2 | OTT 3 @ FLA 5 (REG) | M1_discrete: decisive A2 ev REG sec.assist; count 2 vs strike 2; necessary: -; total 8 |
| 2026-11-27 | Artturi Lehkonen | PTS 2+ | NO | 0.84 | 0.87 | 0.80-0.899 | 4 | COL 4 @ MIN 3 (SO) | M3_EN: decisive A1 eng_against REG; count 2 vs strike 2; necessary: en; total 7 |
| 2026-11-27 | Blake Coleman | PTS 2+ | NO | 0.92 | 0.92 | >=0.90 | 2 | COL 4 @ MIN 3 (SO) | M1_discrete: decisive A2 ev REG sec.assist; count 2 vs strike 2; necessary: -; total 7 |
| 2026-11-27 | Cole Hutson | PTS 2+ | NO | 0.88 | 0.90 | 0.80-0.899 | 2 | FLA 3 @ WSH 2 (REG) | M1_discrete: decisive G ev REG; count 2 vs strike 2; necessary: pp; total 5 |
| 2026-11-27 | Oliver Moore | PTS 2+ | NO | 0.93 | 0.97 | >=0.90 | 4 | NYR 1 @ CHI 2 (REG) | M2_PP: decisive A2 pp REG sec.assist; count 2 vs strike 2; necessary: pp; total 3 |
| 2026-11-27 | Matty Beniers | PTS 2+ | NO | 0.87 | 0.89 | 0.80-0.899 | 8 | SEA 4 @ EDM 2 (REG) | M1_discrete: decisive A1 ev REG; count 2 vs strike 2; necessary: - opp-backup; total 6 |
| 2026-11-27 | Tyson Foerster | PTS 2+ | NO | 0.85 | 0.88 | 0.80-0.899 | 4 | VAN 2 @ PHI 5 (REG) | M2_PP: decisive A2 pp REG sec.assist; count 2 vs strike 2; necessary: pp; total 7 |
| 2026-11-27 | Gabriel Vilardi | PTS 2+ | NO | 0.80 | 0.83 | 0.80-0.899 | 8 | WPG 3 @ NYI 1 (REG) | M2_PP: decisive A2 pp REG sec.assist; count 2 vs strike 2; necessary: pp opp-backup; total 4 |
| 2026-11-28 | Evan Bouchard | PTS 3+ | NO | 0.90 | 0.90 | >=0.90 | 2 | EDM 3 @ SEA 2 (OT) | M4_OT: decisive A1 ev OT; count 3 vs strike 3; necessary: ot,en; total 5 |
| 2026-11-28 | Jack Eichel | PTS 3+ | NO | 0.89 | 0.90 | 0.80-0.899 | 2 | MTL 2 @ VGK 6 (REG) | M3_EN: decisive A2 eng_for REG sec.assist; count 3 vs strike 3; necessary: en,pp opp-backup; total 8 |
| 2026-11-28 | Brock Nelson | PTS 3+ | NO | 0.92 | 0.96 | >=0.90 | 13 | SJS 3 @ COL 6 (REG) | M1_discrete: decisive G ev REG; count 4 vs strike 3; necessary: - opp-backup; total 9 |
| 2026-11-28 | T.J. Hughes | PTS 2+ | NO | 0.82 | 0.86 | 0.80-0.899 | 2 | SJS 3 @ COL 6 (REG) | M1_discrete: decisive A2 ev REG sec.assist; count 2 vs strike 2; necessary: - opp-backup; total 9 |
| 2026-11-28 | Hendrix Lapierre | PTS 2+ | NO | 0.93 | 0.95 | >=0.90 | 4 | TOR 2 @ PIT 3 (OT) | M4_OT: decisive G ev OT; count 2 vs strike 2; necessary: ot opp-backup; total 5 |
| 2026-11-28 | Darren Raddysh | PTS 2+ | NO | 0.85 | 0.85 | 0.80-0.899 | 4 | TOR 2 @ PIT 3 (OT) | M2_PP: decisive G pp REG; count 2 vs strike 2; necessary: pp; total 5 |
| 2026-11-28 | Jason Robertson | PTS 3+ | NO | 0.89 | 0.92 | 0.80-0.899 | 2 | UTA 4 @ DAL 7 (REG) | M2_PP: decisive A1 pp REG; count 4 vs strike 3; necessary: pp opp-backup; total 11 |
| 2026-11-28 | Miro Heiskanen | PTS 2+ | NO | 0.82 | 0.83 | 0.80-0.899 | 2 | UTA 4 @ DAL 7 (REG) | M2_PP: decisive A2 pp REG sec.assist; count 5 vs strike 2; necessary: - opp-backup; total 11 |
| 2026-12-02 | Anders Lee | PTS 2+ | NO | 0.87 | 0.92 | 0.80-0.899 | 2 | WPG 5 @ UTA 6 (SO) | M3_EN: decisive A1 eng_against REG; count 2 vs strike 2; necessary: en; total 11 |
| 2026-12-02 | Vincent Trocheck | PTS 2+ | NO | 0.82 | 0.87 | 0.80-0.899 | 2 | WPG 5 @ UTA 6 (SO) | M1_discrete: decisive A2 ev REG sec.assist; count 3 vs strike 2; necessary: -; total 11 |
| 2026-12-03 | Kent Johnson | PTS 2+ | NO | 0.86 | 0.86 | 0.80-0.899 | 2 | CBJ 3 @ CAR 2 (REG) | M1_discrete: decisive G ev REG; count 2 vs strike 2; necessary: -; total 5 |
| 2026-12-03 | Jonathan Marchessault | PTS 2+ | NO | 0.86 | 0.89 | 0.80-0.899 | 2 | CHI 0 @ NSH 6 (REG) | M1_discrete: decisive G ev REG; count 2 vs strike 2; necessary: pp; total 6 |
| 2026-12-03 | Mavrik Bourque | PTS 2+ | NO | 0.88 | 0.90 | 0.80-0.899 | 12 | CHI 0 @ NSH 6 (REG) | M1_discrete: decisive A1 ev REG; count 2 vs strike 2; necessary: -; total 6 |
| 2026-12-03 | Vince Dunn | PTS 2+ | NO | 0.88 | 0.92 | 0.80-0.899 | 12 | DAL 3 @ SEA 4 (REG) | M1_discrete: decisive A1 ev REG; count 2 vs strike 2; necessary: - opp-backup; total 7 |
| 2026-12-03 | Arseny Gritsyuk | PTS 2+ | NO | 0.89 | 0.90 | 0.80-0.899 | 2 | NJD 5 @ OTT 1 (REG) | M1_discrete: decisive A1 ev REG; count 2 vs strike 2; necessary: -; total 6 |
| 2026-12-03 | Will Cuylle | PTS 2+ | NO | 0.89 | 0.92 | 0.80-0.899 | 2 | SJS 3 @ NYR 10 (REG) | M1_discrete: decisive G ev REG; count 3 vs strike 2; necessary: - opp-backup; total 13 |
| 2026-12-03 | Alexander Wennberg | PTS 2+ | NO | 0.89 | 0.90 | 0.80-0.899 | 2 | SJS 3 @ NYR 10 (REG) | M1_discrete: decisive G ev REG; count 3 vs strike 2; necessary: - opp-backup; total 13 |
| 2026-12-03 | Vasily Podkolzin | PTS 2+ | NO | 0.86 | 0.85 | 0.80-0.899 | 2 | WSH 2 @ EDM 4 (REG) | M1_discrete: decisive A1 ev REG; count 3 vs strike 2; necessary: -; total 6 |
| 2026-12-03 | Cole Hutson | PTS 2+ | NO | 0.82 | 0.89 | 0.80-0.899 | 8 | WSH 2 @ EDM 4 (REG) | M1_discrete: decisive G ev REG; count 2 vs strike 2; necessary: pp; total 6 |
| 2026-12-04 | Owen Power | PTS 2+ | NO | 0.88 | 0.92 | 0.80-0.899 | 2 | BUF 6 @ VAN 4 (REG) | M1_discrete: decisive A2 ev REG sec.assist; count 3 vs strike 2; necessary: -; total 10 |
| 2026-12-04 | Jonathan Lekkerimäki | PTS 2+ | NO | 0.85 | 0.88 | 0.80-0.899 | 2 | BUF 6 @ VAN 4 (REG) | M1_discrete: decisive G ev REG; count 3 vs strike 2; necessary: - opp-backup; total 10 |
| 2026-12-04 | Alex Killorn | PTS 2+ | NO | 0.89 | 0.93 | 0.80-0.899 | 2 | SEA 4 @ ANA 7 (REG) | M1_discrete: decisive A1 ev REG; count 2 vs strike 2; necessary: -; total 11 |
| 2026-12-04 | Brandon Montour | PTS 2+ | NO | 0.89 | 0.84 | 0.80-0.899 | 2 | SEA 4 @ ANA 7 (REG) | M1_discrete: decisive A1 ev REG; count 2 vs strike 2; necessary: -; total 11 |
| 2026-12-04 | Chandler Stephenson | PTS 2+ | NO | 0.86 | 0.91 | 0.80-0.899 | 2 | SEA 4 @ ANA 7 (REG) | M1_discrete: decisive G ev REG; count 2 vs strike 2; necessary: -; total 11 |
| 2026-12-08 | Collin Graf | AST 2+ | NO | 0.96 |  | >=0.90 | 6 | SEA 4 @ SJS 5 (OT) | M1_discrete: decisive A1 ev REG; count 2 vs strike 2; necessary: - opp-backup; total 9 |
| 2026-12-08 | Macklin Celebrini | AST 3+ | NO | 0.95 |  | >=0.90 | 6 | SEA 4 @ SJS 5 (OT) | M4_OT: decisive A1 ev OT; count 3 vs strike 3; necessary: ot,pp opp-backup; total 9 |
| 2026-12-08 | Jacob Melanson | GOAL 1+ | NO | 0.93 |  | >=0.90 | 6 | SEA 4 @ SJS 5 (OT) | M1_discrete: decisive G ev REG; count 1 vs strike 1; necessary: -; total 9 |
| 2026-12-08 | Vince Dunn | GOAL 1+ | NO | 0.85 |  | 0.80-0.899 | 6 | SEA 4 @ SJS 5 (OT) | M2_PP: decisive G pp REG; count 1 vs strike 1; necessary: pp; total 9 |
| 2026-12-08 | Joel Farabee | PTS 2+ | NO | 0.82 | 0.83 | 0.80-0.899 | 2 | NSH 5 @ CGY 6 (REG) | M2_PP: decisive G pp REG; count 2 vs strike 2; necessary: pp; total 11 |
| 2026-12-08 | Gabriel Vilardi | PTS 2+ | NO | 0.80 | 0.81 | 0.80-0.899 | 2 | PHI 3 @ WPG 4 (REG) | M1_discrete: decisive A2 ev REG sec.assist; count 2 vs strike 2; necessary: pp; total 7 |
| 2026-12-08 | Macklin Celebrini | PTS 3+ | NO | 0.82 | 0.89 | 0.80-0.899 | 2 | SEA 4 @ SJS 5 (OT) | M4_OT: decisive A1 ev OT; count 3 vs strike 3; necessary: ot,pp opp-backup; total 9 |
| 2026-12-08 | Tyler Toffoli | PTS 2+ | NO | 0.85 | 0.93 | 0.80-0.899 | 2 | SEA 4 @ SJS 5 (OT) | M1_discrete: decisive G ev REG; count 2 vs strike 2; necessary: - opp-backup; total 9 |
| 2026-12-08 | Will Smith | PTS 2+ | NO | 0.80 | 0.82 | 0.80-0.899 | 2 | SEA 4 @ SJS 5 (OT) | M4_OT: decisive G ev OT; count 2 vs strike 2; necessary: ot opp-backup; total 9 |
| 2026-12-08 | Victor Olofsson | PTS 2+ | NO | 0.88 | 0.88 | 0.80-0.899 | 2 | VGK 5 @ MTL 3 (REG) | M2_PP: decisive A2 pp REG sec.assist; count 2 vs strike 2; necessary: pp; total 8 |
| 2026-12-08 | Over 7.5 goals scored [CHI @ | TOTAL U7.5 | NO | 0.93 |  | >=0.90 | 2 | CHI 3 @ PIT 5 (REG) | M3_EN: total 8 vs line 7.5; EN goals 1 |
| 2026-12-11 | Adrian Kempe | AST 2+ | NO | 0.92 |  | >=0.90 | 12 | LAK 2 @ SJS 5 (REG) | M1_discrete: decisive A2 ev REG sec.assist; count 2 vs strike 2; necessary: - opp-backup; total 7 |
| 2026-12-11 | Shayne Gostisbehere | AST 2+ | NO | 0.86 |  | 0.80-0.899 | 15 | NYI 2 @ CAR 3 (OT) | M4_OT: decisive A2 ev OT sec.assist; count 2 vs strike 2; necessary: ot,pp opp-backup; total 5 |
| 2026-12-11 | Lucas Raymond | AST 2+ | NO | 0.88 |  | 0.80-0.899 | 18 | NYR 5 @ DET 4 (OT) | M3_EN: decisive A2 eng_against REG sec.assist; count 2 vs strike 2; necessary: en,pp; total 9 |
| 2026-12-11 | Moritz Seider | AST 2+ | NO | 0.91 |  | >=0.90 | 18 | NYR 5 @ DET 4 (OT) | M3_EN: decisive A1 eng_against REG; count 2 vs strike 2; necessary: en; total 9 |
| 2026-12-11 | Alexis Lafreniere | AST 2+ | NO | 0.94 |  | >=0.90 | 15 | NYR 5 @ DET 4 (OT) | M2_PP: decisive A1 pp REG; count 2 vs strike 2; necessary: pp; total 9 |
| 2026-12-11 | Jacob Trouba | GOAL 1+ | NO | 0.93 |  | >=0.90 | 15 | LAK 2 @ SJS 5 (REG) | M1_discrete: decisive G ev REG; count 1 vs strike 1; necessary: -; total 7 |
| 2026-12-11 | Ondrej Palat | GOAL 1+ | NO | 0.92 |  | >=0.90 | 15 | NYI 2 @ CAR 3 (OT) | M1_discrete: decisive G ev REG; count 1 vs strike 1; necessary: - opp-backup; total 5 |
| 2026-12-11 | J.T. Compher | GOAL 1+ | NO | 0.85 |  | 0.80-0.899 | 9 | NYR 5 @ DET 4 (OT) | M1_discrete: decisive G ev REG; count 1 vs strike 1; necessary: -; total 9 |
| 2026-12-11 | Justin Faulk | GOAL 1+ | NO | 0.90 |  | >=0.90 | 21 | NYR 5 @ DET 4 (OT) | M3_EN: decisive G eng_against REG; count 1 vs strike 1; necessary: en; total 9 |
| 2026-12-11 | Adam Fox | GOAL 1+ | NO | 0.87 |  | 0.80-0.899 | 15 | NYR 5 @ DET 4 (OT) | M2_PP: decisive G pp REG; count 1 vs strike 1; necessary: pp; total 9 |
| 2026-12-11 | Vladislav Gavrikov | GOAL 1+ | NO | 0.93 |  | >=0.90 | 18 | NYR 5 @ DET 4 (OT) | M1_discrete: decisive G ev REG; count 1 vs strike 1; necessary: -; total 9 |
| 2026-12-16 | Beckett Sennecke | AST 1+ | NO | 0.89 |  | 0.80-0.899 | 4 | VAN 2 @ ANA 4 (REG) | M3_EN: decisive A1 eng_for REG; count 1 vs strike 1; necessary: en; total 6 |
| 2026-12-16 | Nicolas Roy | PTS 2+ | NO | 0.90 | 0.95 | >=0.90 | 4 | NYI 3 @ COL 5 (REG) | M1_discrete: decisive G ev REG; count 3 vs strike 2; necessary: pp opp-backup; total 8 |
| 2026-12-16 | Ivan Barbashev | PTS 1+ | NO | 0.81 |  | 0.80-0.899 | 2 | SJS 4 @ VGK 3 (SO) | M2_PP: decisive A2 pp REG sec.assist; count 1 vs strike 1; necessary: pp; total 7 |
| 2026-12-16 | Stian Solberg | PTS 1+ | NO | 0.82 |  | 0.80-0.899 | 6 | VAN 2 @ ANA 4 (REG) | M1_discrete: decisive A2 ev REG sec.assist; count 1 vs strike 1; necessary: -; total 6 |
| 2026-12-17 | Marat Khusnutdinov | GOAL 1+ | NO | 0.84 |  | 0.80-0.899 | 4 | STL 5 @ BOS 3 (REG) | M1_discrete: decisive G ev REG; count 1 vs strike 1; necessary: -; total 8 |
| 2026-12-17 | Connor McDavid | PTS 3+ | NO | 0.80 |  | 0.80-0.899 | 6 | DAL 1 @ EDM 5 (REG) | M3_EN: decisive G eng_for REG; count 3 vs strike 3; necessary: en,pp opp-backup; total 6 |
| 2026-12-17 | Detroit wins by over 1.5 goa | SPREAD -1.5 | NO | 0.81 |  | 0.80-0.899 | 2 | DET 4 @ WSH 1 (REG) | M5_blowout: DET margin 3 (without EN goals 2), EN goals 1; not EN-dependent; team backup=True |
| 2026-12-17 | Full Game: Over 4.5 goals sc | TOTAL O4.5 | YES | 0.83 |  | 0.80-0.899 | 4 | CAR 0 @ UTA 1 (REG) | M1_lowscore: total 1 vs line 4.5; EN goals 0 |
| 2026-12-21 | Philip Broberg | AST 2+ | NO | 0.94 |  | >=0.90 | 2 | STL 7 @ FLA 5 (REG) | M2_PP: decisive A1 pp REG; count 2 vs strike 2; necessary: pp; total 12 |
| 2026-12-21 | Braeden Bowman | GOAL 1+ | NO | 0.86 |  | 0.80-0.899 | 6 | CAR 1 @ VGK 4 (REG) | M1_discrete: decisive G ev REG; count 1 vs strike 1; necessary: - opp-backup; total 5 |
| 2026-12-21 | Gustav Forsling | GOAL 1+ | NO | 0.94 |  | >=0.90 | 2 | STL 7 @ FLA 5 (REG) | M1_discrete: decisive G ev REG; count 1 vs strike 1; necessary: - opp-backup; total 12 |
| 2026-12-21 | Jacob Quillan | GOAL 1+ | NO | 0.95 |  | >=0.90 | 2 | UTA 1 @ VAN 5 (REG) | M1_discrete: decisive G ev REG; count 1 vs strike 1; necessary: -; total 6 |
| 2026-12-21 | Christian Dvorak | PTS 2+ | NO | 0.90 |  | >=0.90 | 2 | CBJ 4 @ PHI 3 (OT) | M2_PP: decisive A2 pp REG sec.assist; count 2 vs strike 2; necessary: pp opp-backup; total 7 |
| 2026-12-21 | Connor McMichael | PTS 2+ | NO | 0.93 |  | >=0.90 | 3 | STL 7 @ FLA 5 (REG) | M3_EN: decisive A1 eng_for REG; count 2 vs strike 2; necessary: en; total 12 |
| 2026-12-21 | Dylan Holloway | PTS 2+ | NO | 0.88 |  | 0.80-0.899 | 5 | STL 7 @ FLA 5 (REG) | M1_discrete: decisive G ev REG; count 2 vs strike 2; necessary: -; total 12 |
| 2026-12-21 | Philip Broberg | PTS 2+ | NO | 0.88 |  | 0.80-0.899 | 6 | STL 7 @ FLA 5 (REG) | M2_PP: decisive A1 pp REG; count 2 vs strike 2; necessary: pp; total 12 |
| 2026-12-21 | Pavel Buchnevich | PTS 2+ | NO | 0.90 |  | >=0.90 | 2 | STL 7 @ FLA 5 (REG) | M1_discrete: decisive A1 ev REG; count 3 vs strike 2; necessary: -; total 12 |
| 2026-12-21 | Liam Ohgren | PTS 2+ | NO | 0.89 |  | 0.80-0.899 | 5 | UTA 1 @ VAN 5 (REG) | M2_PP: decisive A2 pp REG sec.assist; count 2 vs strike 2; necessary: pp; total 6 |
| 2026-12-21 | Marco Rossi | PTS 2+ | NO | 0.85 |  | 0.80-0.899 | 6 | UTA 1 @ VAN 5 (REG) | M3_EN: decisive G eng_for REG; count 2 vs strike 2; necessary: en,pp; total 6 |
| 2026-12-21 | Vegas wins by over 2.5 goals | SPREAD -2.5 | NO | 0.87 |  | 0.80-0.899 | 13 | CAR 1 @ VGK 4 (REG) | M3_EN: VGK margin 3 (without EN goals 2), EN goals 1; EN necessary; team backup=True |
| 2026-12-21 | St. Louis wins by over 1.5 g | SPREAD -1.5 | NO | 0.84 |  | 0.80-0.899 | 2 | STL 7 @ FLA 5 (REG) | M3_EN: STL margin 2 (without EN goals 1), EN goals 1; EN necessary; team backup=True |
| 2026-12-21 | Vancouver wins by over 1.5 g | SPREAD -1.5 | NO | 0.86 |  | 0.80-0.899 | 6 | UTA 1 @ VAN 5 (REG) | M5_blowout: VAN margin 4 (without EN goals 3), EN goals 1; not EN-dependent; team backup=False |
| 2026-12-21 | Vancouver wins by over 2.5 g | SPREAD -2.5 | NO | 0.93 |  | >=0.90 | 2 | UTA 1 @ VAN 5 (REG) | M5_blowout: VAN margin 4 (without EN goals 3), EN goals 1; not EN-dependent; team backup=False |
| 2026-12-21 | Washington wins by over 2.5  | SPREAD -2.5 | NO | 0.80 |  | 0.80-0.899 | 2 | WSH 3 @ TOR 0 (REG) | M5_blowout: WSH margin 3 (without EN goals 3), EN goals 0; not EN-dependent; team backup=False |
| 2026-12-22 | Cutter Gauthier | AST 1+ | NO | 0.85 |  | 0.80-0.899 | 8 | VGK 1 @ ANA 3 (REG) | M3_EN: decisive A1 eng_for REG; count 1 vs strike 1; necessary: en opp-backup; total 4 |
| 2026-12-22 | Will Smith | GOAL 1+ | NO | 0.84 |  | 0.80-0.899 | 8 | SJS 5 @ SEA 2 (REG) | M1_discrete: decisive G ev REG; count 1 vs strike 1; necessary: -; total 7 |

## 3. Five-mode NHL fat-tail taxonomy

**Attribution rule.** Each bust goes to the mode of its *decisive* event, in this priority: OT, then EN/pulled-goalie, then PP, else discrete. "Involved" and "necessary" shares are also reported. "Necessary" means that removing that event type would have kept the leg a hit.

### Shares of busts

**A. Real Kalshi prop busts ≥0.80 (94 NO legs: PTS 66, GOAL 18, AST 10)**

| Mode | Decisive share | Involved | Necessary |
|---|---|---|---|
| M1 discrete (EV goal / assist) | 53/94 = **56.4%** | — | — |
| M2 PP (decisive event on PP) | 22/94 = **23.4%** | 46/94 = 48.9% | 38/94 = 40.4% |
| M3 EN / pulled-goalie | 12/94 = **12.8%** | 18/94 = 19.1% | 14/94 = 14.9% |
| M4 3v3 OT | 6/94 = **6.4%** | 6/94 = 6.4% | 7/94 = 7.4% |
| Settlement mismatch | 1/94 = 1.1% | | |
| M5 context: opposing backup starter | 35/94 = 37.2% | | |
| M5 context: game total ≥ 8 | 50/94 = 53.2% | | |

- The decisive event was a secondary assist in 24/94 (25.5%). 44/94 (46.8%) included at least one secondary assist.
- ≥0.90 subset (23 busts): M1 13 (56.5%), M2 4 (17.4%), M3 3 (13.0%), M4 3 (13.0%).
- By family:
  - AST NO: 4 of 10 busts were EN-decisive.
  - GOAL NO: 13 of 18 were plain EV goals.

**B. Model points-NO rows ≥0.80 (1,408 busts, PBP-attributed)**

| Mode | ≥0.80 | 0.80–0.899 | ≥0.90 |
|---|---|---|---|
| M1 discrete | 973 = **69.1%** | 72.8% | 62.1% |
| M2 PP | 231 = **16.4%** | 15.5% | 18.0% |
| M3 EN | 164 = **11.6%** | 9.1% | 16.4% |
| M4 OT | 40 = **2.8%** | 2.5% | 3.5% |

Involved in ≥0.80 busts: secondary assist 46.0%, any PP 33.9%, any EN 16.7%, any OT 3.7%.

By line, ≥0.80:

| Line | M1 | M2 PP | M3 EN | M4 OT | Secondary assist involved |
|---|---|---|---|---|---|
| 0.5 | 93.7% | 3.1% | 3.1% | 0% | 35.0% |
| 1.5 | 60.1% | 22.2% | 13.9% | 3.8% | 49.3% |
| 2.5 | 40.6% | 27.6% | 25.3% | 6.5% | 61.8% |

**C. Spreads and totals**
- Favorite +1.5 busts ≥0.80 (20):
  - EN-necessary (the dog's margin drops below 2 without EN goals): **5/20 = 25%**.
  - Outright blowouts (dog won by 3+): 15/20.
  - Dog started its backup: 13/20.
  - OT/SO: 0/20.
- Real Kalshi SPREAD NO busts ≥0.80 (11): EN-necessary 3, blowout 8.
- Real Kalshi TOTAL NO busts ≥0.80 (9): EN-necessary 5, high-scoring 4.
- TOTAL YES busts (3): low-scoring games, totals of 3, 3 and 1.

### Mechanisms

**Mode 1: Discrete low-count fat tails (56% of real prop busts, 69% of model points-NO busts).**
- Points, goals and assists are small integers. A single EV goal or assist flips a NO leg.
- Secondary assists are the noisiest component. 46–47% of prop busts include one, and the share rises to 62% on 3+ lines.
- 1+ points NO (line 0.5) is the extreme case. 94% of its busts are plain EV points, and it busts 18.7% against a mean p of 0.843.
- It is a *selection* miss when the model prices these at ≥0.80 while the realized rate is 81–85%.

**Mode 2: PP1 / power-play scoring (23% decisive on real props, 16% on model rows; involved in 49%).**
- PP goals and PP assists, including secondary assists from the point, push PP1 skaters over 2+ and 3+ lines.
- Pregame PP role predicts this. Among 2+ points NO rows, bust rate by prior-5-game PP minutes:
  - ≤0.5 min: 4.5%
  - 0.5–1.5: 7.5%
  - 1.5–2.5: 10.5%
  - 2.5–3.5: **17.8%**
  - >3.5: 15.5%
- Diagnostic only: a same-game PP-TOI jump of ≥1 minute over the prior-5 mean occurred in 15.6% of busts vs 12.6% of hits. That is consistent with PP1 promotions and injury line-blend shifts, but it is small.
- Pregame PP role is the usable proxy. Confirmed PP1 promotions need the near-tip lineup sidecar.

**Mode 3: Empty-net / pulled-goalie bursts (13% decisive on real props, 12% on model rows; 25% of fav +1.5 busts).**
- Situation codes `0651`/`1560`, plus any code with a goalie digit of 0.
- EN goals add points for the leading team: McDavid 3+, Rossi 2+, McMichael 2+, Gauthier 1+ assists, Sennecke 1+ assists.
- They also add points for the trailing team with its goalie pulled: Faulk goal, Seider and Raymond assists, Lehkonen 2 points.
- On spreads, an EN goal turns a 1-goal dog win into a 2-goal win. That happened in 5 of 20 fav +1.5 busts: FLA/STL 12-21, WSH/STL 12-19, EDM/SEA 11-27, DAL/NSH 11-25, TB/DET 11-14.
- EN matters more on higher lines: 25% of 3+ points-NO busts are EN-decisive.

**Mode 4: 3v3 OT (6% of real prop busts, 3% of model rows).**
- OT goals and assists count for props. Examples: Celebrini 3+ AST and 3+ PTS, and W. Smith 2+ PTS on 12-08; Bouchard 3+ on 11-28; Lapierre 2+ on 11-28; Gostisbehere 2+ AST on 12-11.
- OT *helps* +1.5 legs, which cannot lose in OT. OT hurts totals-under only when the regulation total sits exactly one below the line. No real Kalshi total-NO bust was decided by an OT goal.

**Mode 5: Backup-goalie / high-scoring environment spikes.**
- Realized game total ≥8 appears in 53% of real prop busts and 48.6% of model points-NO busts, vs 28.3% of all ≥0.80 rows. This is partly mechanical: more goals means more points.
- Pregame, the opposing backup starter does **not** raise points-NO busts overall: 10.9% with a backup vs 11.2% with a starter.
- It does matter on 3+ lines (8.1% vs 6.6%) and on favorite +1.5:
  - dog started its backup: fav +1.5 hit 82.7% (n=75);
  - dog started its starter: 90.5% (n=74).
- A lagged scoring environment (team GF10 + opponent GA10) does not separate busts once the model p is conditioned on. It is already priced.

---

## 4. Causal NHL fat-tail feature specs (for Matchup Engineer)

All features use only games with `game_date < target_date`, or information confirmed before puck drop. Join keys:
- `gameId` (NHL, e.g. 2026020598) and `playerId`.
- Kalshi ticker → (date, teams) → gameId, using the team-code map LA→LAK, SJ→SJS, NJ→NJD, TB→TBL.

| # | Feature | Formula | Source / join |
|---|---|---|---|
| F1 | `pts_no_line` | strike from the ticker suffix (Kalshi) or `line + 0.5` (model rows). Flag `line == 0.5` | ticker `KXNHLPTS-...-<k>`; `points_no_band_rows.csv.line` |
| F2 | `pp_toi_prior5` | mean PP minutes over the player's last 5 games before the target date | `goalie_features_cache/nhl_games.pkl` columns `playerId, date, pp` |
| F3 | `pts_prior10` | mean points over the last 10 games (≥3 games required) | same file, `pts` |
| F4 | `sec_assist_share_prior10` | prior-10 assists / prior-10 points; proxy for secondary-assist exposure (PBP A2 share can replace it) | `nhl_games.pkl` `a`, `pts`; PBP `assist2PlayerId` |
| F5 | `opp_backup_confirmed` | opposing starter is not the team's primary (`opp_backup == 1`), taken from confirmed starters only | `team_goalie_flags.pkl` `opp_backup`, keyed by (`gameId`, `team`) |
| F6 | `dog_backup_for_fav_plus15` | for favorite +1.5 legs: the underdog's confirmed starter is a backup | `team_goalie_flags.pkl` + spread study `fav`/`dog` |
| F7 | `trail_pull_exposure` | team trailing rate entering the 3rd period over the last 10 games × player share of late-game TOI. Proxy for pulled-goalie scoring for and against | PBP `research/nhl/cos050_cos051_2026-12-22/phys/pbp/` (score by period), `nhl_games.pkl.toi` |
| F8 | `ot_skill_exposure` | player share of team 3v3 OT appearances / OT points over prior games; apply to 2+/3+ NO legs | PBP OT goals (`periodDescriptor.periodType == 'OT'`) |
| F9 | `pp1_promotion_flag` (near-tip) | confirmed PP1 today and player not PP1 in prior-5 (pp_toi_prior5 < 2.0) | near-tip sidecar `research/nhl/near_tip/` plus F2 |

Leakage checks:
- `pp` and `pts` in `nhl_games.pkl` are same-game values, so they must be shifted by one game within `playerId`.
- `backup` flags describe the starter of the game. Use them only once the starter is confirmed, or replace them with a projected starter.

---

## 5. Candidate hard exclusion rules (for Model Researcher to OOS-test, 0 live wiring)

Screening results below are **in-sample**. H1 = 2026-10-21 to 11-22 and H2 = 2026-11-23 to 12-21 are shown to check stability. They are not a promotion test.

Points-NO model rows, ≥0.80 (base bust 11.06%; log-loss 0.3311; Brier 0.0951):

| Rule | Definition (boolean, exclude if true) | Excluded share | Bust rate of excluded | Kept bust rate | Busts removed | Kept log-loss / Brier | H1 kept bust | H2 kept bust |
|---|---|---|---|---|---|---|---|---|
| **X1** | points NO with line == 0.5 (NO 1+) | 20.0% | 18.7% | 9.14% | 33.9% | 0.2936 / 0.0809 | 9.64% (base 11.62%) | 8.64% (base 10.46%) |
| **X2** | points NO, line == 1.5, `pp_toi_prior5 ≥ 2.5` | 15.4% | 17.0% | 9.99% | 23.6% | 0.3077 / 0.0867 | 10.35% | 9.60% |
| **X3** | points NO, line == 1.5, `pts_prior10 ≥ 0.9` | 8.2% | 16.6% | 10.56% | 12.4% | 0.3203 / 0.0912 | 11.14% | 9.93% |
| X2 ∪ X3 | PP1 or high-skill 2+ NO | 18.5% | 16.1% | 9.91% | 26.9% | 0.3055 / 0.0860 | 10.30% | 9.49% |
| **X1 ∪ X2** | | 35.4% | 17.9% | **7.28%** | **57.5%** | **0.2540 / 0.0665** | 7.44% | 7.12% |

By band, X1 ∪ X2:
- 0.80–0.899 bust rate: 17.6% → 14.4%.
- ≥0.90 bust rate: 6.5% → 6.0%.
- Cost: the 0.80–0.899 band keeps only 1,303 of 5,214 rows.

Other rules:
- **X4 (spreads): exclude favorite +1.5 when the dog's confirmed starter is a backup.**
  - Fav +1.5 ≥0.80 hit 82.7% with a dog backup vs 90.5% with a starter.
  - 13 of 20 busts had a dog backup.
  - Recall is about 65%, and it removes about half the volume.
- **X5 (spreads): exclude Kalshi SPREAD NO legs on "team wins by over 1.5/2.5" priced 0.80–0.899.**
  - Real Kalshi: 11 busts in 45 legs (24.4%).
  - 3 of the 11 were EN-necessary, and most were outright losses by 3+.
- **X6 (props, confirmation-time): demote 2+/3+ PTS/AST NO legs when F9 `pp1_promotion_flag` is true, or when a top-6 linemate is confirmed out and the player's PP role rises.** Test recall against the M2 share, 16–23%.
- **X7 (props): flag 2+/3+ NO legs on players with high `sec_assist_share_prior10` and high `trail_pull_exposure` (F4, F7).** This targets the secondary-assist and EN tails, which together touch about 46% and 17% of model busts.
- **Not recommended: excluding on opposing backup for points NO.** Bust rates are 10.9% vs 11.2%, so there is no separation. Also not recommended: lagged scoring environment, which shows no separation.

**Tradeoff.**
- X1 and X2 remove legs whose bust rate (17–19%) is far above their price band, so the kept pool improves.
- The cost is volume: X1 ∪ X2 removes 35% of points-NO rows, mostly from the 0.80–0.899 band.
- Prefer a *demote* (lower the leg's effective floor or cap its use to high-floor tickets) over a hard drop if volume falls below the gate.

### Preregistered walk-forward OOS gate
Freeze X1–X7 as written here before the first forward look. Evaluate on forward slates starting 2026-12-23, on settled NHL legs only.

Promote a rule only if all of these hold:
1. At least 300 forward ≥0.80 legs in the affected family, across at least 15 slates.
2. The kept pool's ≥0.80 bust rate is lower than the unfiltered pool's, with the game-clustered bootstrap 95% CI upper bound of the difference below 0.
3. Kept-pool log-loss and Brier improve, with the CI upper bound below 0.
4. Kept-pool ROI at the recorded ask is not worse.
5. The kept volume is at least 60% of the unfiltered ≥0.80 legs. Otherwise test the demote variant.
6. The ≥0.90 band does not get worse by more than 0.5 points.
7. The direction matches in both halves of the forward window.

No rule is wired live by this spec.

---

## Appendix: data notes
- **Settlement mismatch:** `KXNHLPTS-26NOV21SEASJ-SEAKKAKKO84-2` NO (ask 0.88, 14 instances) settled YES with expiration_value 2. PBP and the box score show Kakko with 1 point (1 assist). Treat this as a grading or settlement anomaly, not a model miss.
- **Live leg:** `KXNHLGAME-26OCT29VANSJ-VAN` YES at 0.87 was placed in-game (ticket `kalshi_C5_live_20261029`, second period). It is not a pregame selection.
- **PBP scores:** 47 cached PBP files have team `score` fields that differ from the last goal event because of shootout winners. Final scores were taken from the team fields. Shootout goals are not PBP goal events and do not count toward props.
