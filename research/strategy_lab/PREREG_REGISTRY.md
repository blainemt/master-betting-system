# Strategy Lab prereg registry (Strategy Lab's OWN preregs only)
Started 2026-12-01 03:10 PT (c89b0f8a6). Paper / research only. Freeze time = the time stated in the prereg (commit time in brackets where it differs).
Status: OPEN-UNGRADED (trigger can still be met) / GRADED (one look done) / KILLED / CLOSED-NO-DATA (trigger can never be met: the
paper-trial nightly build/grade stopped after the 2026-11-29 build; the last leg_grades file covers game date 2026-11-28, and there is no
days/2026-11-30 or later). One-look historical experiments with preregs in their docstrings (Exp 1-62) are graded at commit and are
not listed one by one, except the two with standalone PREREG files. Preregs written by Ideas Bot (e.g. research/ideas/PREREG_NBA750x_LEGS,
PREREG_NFL_NO_LEGS, region_beta_2026-12-01/PREREG_SL.md) and MR's are NOT listed here.

## Policy (from 2026-12-01)
- Close at least as many cohorts as are opened. No new prereg is frozen unless an open one is closed (graded, killed or CLOSED-NO-DATA)
  in the same or an earlier commit, recorded here.
- Every new prereg must name its data source and say what happens if that source stops (the CLOSED-NO-DATA rule and a date).
- Ledger: 2026-12-01 closures 5 (EXP21, IDEA-29, IDEA-35, IDEA-37, IDEA-60) + 1 formalised kill (Scout-97 forward look); opened 2 (IDEA-100, IDEA-101); 04:22 closed 2 more (IDEA-64, IDEA-71 forward looks), opened 1 (IDEA-105). Running total 8 closed / 3 opened; 04:27 opened SAMEGAME-DEC1-7 against the surplus (no further stale SL prereg exists: every remaining open one can still trigger) -> 8 closed / 4 opened; then IDEA-106 -> 8 closed / 5 opened. Surplus 3; no stale prereg left to close, so the next opening needs a real closure (grade or kill).

| prereg (file) | commit | frozen (PT) | trigger condition | data source | status |
|---|---|---|---|---|---|
| PREREG_IDEA29_ARM_2026-11-29.md | 25d44484a | 11-29 02:37 | >= 10 scored nights after freeze, on real ticket legs AND paper-trial market universe | paper-trial leg_grades >= 11-29 + real legs | **CLOSED-NO-DATA** (market-universe arm can never exist; support needs both arms) |
| PREREG_IDEA35_NHL_FORWARD.md | b8cd05109 | 11-29 06:26 | >= 10 forward NHL nights (>= 11-28) and >= 300 top-bucket legs | paper-trial leg_grades | **CLOSED-NO-DATA** (at most 2 nights exist: 11-28 grades, 11-29 via exp39 grade; Nov 28-29 are barred anyway) |
| PREREG_IDEA37_NFL_UNDER_50_70.md | b8cd05109 (+ amendment 11-29 08:30) | 11-29 06:26 | >= 6 forward NFL slates at the ~11 AM paper-trial snapshot | paper-trial candidates + leg_grades | **CLOSED-NO-DATA** (prereg forbids substituting another price source) |
| PREREG_EXP21_NBA3PT_HIGHRUNG_FORWARD.md | fe043b143 | 11-29 14:20 | >= 10 forward nights (>= 11-30) and >= 200 NO legs | paper-trial leg_grades | **CLOSED-NO-DATA** (one shadow night, 11-30, 54 legs, is descriptive only) |
| PREREG_IDEA60_HIGHASK_MODEL_GAP.md | c4a48fccf | 11-30 ~20:15 | both arms >= 40 distinct games at one daily refresh | forward paper legs (stopped) or exact reproduction of paper model_p on Exp 43 snapshots | **CLOSED-NO-DATA** (forward arm stopped; reproduction condition not met — not lookable) |
| exp33_scout75_nfl_late_away_fav.py (docstring) | 882ae3351 | 11-30 08:16 | 2026 NFL weeks 15-18 + playoffs complete | public Kalshi candles (last pre-kick ask) | OPEN-UNGRADED (earliest look after the 2026-27 playoffs, ~Feb 2027; expected n 30-45, likely INCONCLUSIVE) |
| exp40_PREREG.md (Scout #86) | ef39a3c7d | 11-30 18:20 | one historical look | Kalshi in-game candles Oct-Nov 2026 | GRADED — KILL |
| exp44_PREREG.md (Scout #93) | 9ff72688a | 11-30 20:08 | one historical look | Kalshi NFL candles | GRADED — KILL |
| exp53 IDEA-64 forward look (docstring) | 39dfc2738 | 11-30 21:39 | starts after a new custody date, n_days >= 14 and n_games >= 300 per family | research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet (one-off build 11-28 14:41, no rebuild scheduled; SL may not run the builder) | **CLOSED-NO-DATA** (12-01 04:22: no new custody can occur) |
| exp54 IDEA-71 forward look (docstring) | e5d5e5a2e | 11-30 22:03 | same, n_games >= 150 per family | same one-off parquet | **CLOSED-NO-DATA** (12-01 04:22: same reason) |
| exp55_scout97_wdnc.py forward look (docstring) | 62adab9ee | 11-30 22:08 | n_days >= 14, n_games >= 150 heavy games | public Kalshi candles | **KILLED** (the historical look was KILLED; forward look closed, will not be run) |
| PREREG_IDEA97_CBB_FAV_FILLER.md | ab68b2e5f | 11-30 ~22:20 | first date with forward CBB set n_days >= 14 AND n_games >= 300; TOO SHORT if not by 2027-02-15 | public Kalshi candles/results | OPEN-UNGRADED |
| PREREG_IDEA96_REB_STL_BLK_EXCLUSION.md | 57d0f3ae3 | 11-30 ~22:25 | first score96 run after the EXCLUDED set reaches n_days >= 14 (script refuses earlier) | public Kalshi GETs (exp56 fetch) | OPEN-UNGRADED |
| PREREG_IDEA100_LPG_MARKUP.md | c89b0f8a6 | 12-01 03:10 (fill cutoff 03:12) | >= 40 forward fills over >= 10 nights and >= 10 SPARSE + >= 10 DENSE in one shared bucket; CLOSED-NO-DATA if unmet by 2027-01-31 | data/real_kalshi_combos.jsonl fills after cutoff | OPEN-UNGRADED (count at freeze: 0 fills) |
| PREREG_IDEA101_KEYNUM_FORWARD.md (adopts Ideas Bot spec be5951931 Test 1) | a98caf653 | 12-01 03:19 | first date with >= 6 qualifying NFL week-slates after 12-01 03:06 PT; CLOSED-NO-DATA if capture stops 2 weeks or < 6 slates by 2027-10-31 | data/master.db quotes (Kalshi NFL SPREAD/TOTAL/ML, ask field, stamp 15-120 min pre-kick; recorder not SL's) | OPEN-UNGRADED |
| PREREG_IDEA105_PROP_VS_GAMELINE.md | 0a643265b | 12-01 04:22 | pooled n_days >= 14 and >= 30 asked legs per type, tickets placed >= 12-02; CLOSED-NO-DATA after 2027-02-28 | real ticket legs files + public settlement | OPEN-UNGRADED |
| PREREG_SAMEGAME_NO_ALLHIT_LIFT_DEC1_7.md (Blindspots ask) | 168f0b24b | 12-01 04:27 | first score run >= 12-09 PT with all Dec 1-7 legsets settled (one look; TOO SHORT label, 7 nights) | jsonl Dec 1-7 KXMVE tickets + public mve_selected_legs / results / 1-min candles | OPEN-UNGRADED |
| PREREG_IDEA106_CFB_TT_KEYNUM.md | 2fd71c13b | 12-01 04:27 | one look on/after 2027-01-25 PT; CLOSED-NO-DATA if < 30 games scored | public KXNCAAFTEAMTOTAL hourly candles fetched post-settlement (S−2h rule); frozen rungs exp70 | OPEN-UNGRADED |
| exp24 PART C "PREREG_NHL_PTS_NO_FORWARD_2026-11-29.md" | — | — | — | — | never frozen (file does not exist; Exp 24b killed the lead, "no forward prereg") |

Open: 8 (exp33, IDEA-97, IDEA-96, IDEA-100, IDEA-101, IDEA-105, SAMEGAME-DEC1-7, IDEA-106). IDEA-102/103 PARKED, not opened (no stamped live asks). Next new prereg must close one of these first.
