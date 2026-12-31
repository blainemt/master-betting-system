# CLA-947 — Walk-forward validation of the "Gap context" claims, pass 4: calibrator drift across seasons

Worker 6, 2026-12-30, 6:28–6:57 AM PT. Research and specification only. No bets, RFQs, database reads, production edits, daemon restarts, commits or pushes. No result for a game dated Dec 27 or later was read.

## 1. Verdict

**Reject every drift fix tested. Promote nothing. Shadow one model-side haircut. One sealed forward test is registered.**

Earlier passes on this topic (CLA-181, CLA-208) scored the "Gap context" paragraph of `research/discovery/2026-12-26_discovery.md` on December 2026 legs. Both listed the same item first under "could not test": the paragraph's fourth gap, **calibrator drift across seasons** (FBQ-043), because only one month of legs was readable. This pass runs that test on multi-season files, adds two cuts of the December tracker panel that no earlier pass made, and freezes predictions for the sealed slates.

| # | Question | Result | Verdict |
|---|---|---|---|
| 1 | Do game-line tail calibrators drift from season to season? (NFL, 24 test seasons, 6,462 games) | No for totals: season-to-season spread of the calibration gap is fully explained by sampling noise (excess SD 0.0 pp in 4 of 4 cells). Small for spread tails (excess SD 0.4–1.4 pp, not significant after 8 cells) | Drift claim **not supported** for tail-total boosters |
| 2 | Does a shorter training window fix it? | No. Three prior seasons: Brier worse by 0.00003 (t 1.6). One prior season: worse by 0.00022 (t 4.9, worse in 20 of 24 seasons) | **Reject** a window change (confirms CLA-181 item 5 at season scale) |
| 3 | Does an in-season base-rate shift fix it? (the discovery note's idea 1) | No. Brier change +0.00002 (t 0.8) at 90–95%, 0.00000 at 95%+ | **Reject** |
| 4 | Does a season-phase calibrator help? (weeks 1–12 against 13+) | No. +0.00001 (t 1.2) overall; better early, worse late | **Reject** |
| 5 | Does a prior-season NBA floor/ceiling calibrator carry into the next season? (2025-26 fit, 2026-27 scored, 4,643 legs at 0.90+, 21 dates) | Yes on average: ceilings −0.2 pp (t −0.6), floors −1.7 pp (t −1.4). The top band is short by 2.6 pp (ceilings) and 8.0 pp (floors) | Carries; top-band miss explained in row 6 |
| 6 | Is the top-band miss season drift? | No. It is a short-history effect that appears identically inside the prior season: floors with 12–16 games of history hit 8.7 pp under their history rate in 2025-26 and 8.5 pp under in 2026-27 | **Not drift.** Shadow a history-length haircut (S947-1) |
| 7 | Do in-season refits, pooling or a base-rate shift beat the frozen prior-season calibrator on NBA? | No. On the pooled rows every paired Brier difference sits between t −1.8 and t +1.9 | **Reject** |
| 8 | Did a model or calibrator version change inside Dec 3–26? | No. One model version per sport for the whole window, so the December gap is a level error of one frozen calibrator, not drift | Closes the "which version drifted" question |
| 9 | Is NCAAB overconfidence a thin-calibration-sample problem? | No. The gap is largest (−5.5 pp) where the calibration sample is largest (over 15,517 rows). The price cap closes every cell to between −1.5 and +1.3 pp | **Reject** a calibration-sample gate; price cap stands |
| 10 | Volume weighting (discovery idea 2) | Still untestable. Neither the tracker nor the pool snapshots record volume or open interest | Data gap; fields specified in section 6 |
| 11 | New forward evidence for the NCAAB price cap | None readable. 6,999 legs on Dec 27–31 are sealed. Their predictions are frozen without outcomes in `reg947_sealed_predictions.jsonl` | **Registered**, not scored |

About 290 cells were examined across 10 families (ledger in `CLA-947_scripts/multiple_testing_ledger.jsonl`). At that count a cell needs |t| near 3.8 to stand. The only cells that clear it are rejections or re-statements: the one-season window losing (t 4.9 and 5.7), raw history rates overstating NBA floors and ceilings (t down to −6.6), and the known NCAAB model gap (t −6.9).

What the owner should take from this:

- **Tail-total and spread boosters do not need a recency window.** A plain all-seasons table of "how far results land from the closing line" was within 0.4 pp at 90–95% and exact at 95%+ over 24 NFL seasons. Recency windows only add noise.
- **The "drift" worth acting on is history length, not season.** A floor that a player has cleared in all of his last 12–16 games is an 83% leg, not a 92% leg, in both seasons. This matters most for Dabble, where there is no Kalshi price to fall back on: sixteen such legs win a slip about 5% of the time, not the 24% the history rates imply (section 4.5).
- **Nothing here changes a live rule.** The standing results still hold: the Kalshi mid is the best leg probability, the ask overstates 95c+ legs, and `min(cal_p, ask)` fixes NCAAB.

## 2. What was tested and why

The paragraph under test:

> Biggest open gaps: real-ask calibration of 90%+ legs (NCAAB overconfidence, FBQ-004/033), proxy-to-ask transfer (FBQ-031), RFQ haircut and leg-count markup (FBQ-005/016, GH-001, XRES-003), and calibrator drift across seasons (FBQ-043). Recent verdicts: every completed study is NO EDGE after fees on executable prices. The only DEPLOYABLE FIX items are the NCAAB ask-or-0.94-0.95 cap and the split-sport RFQ rule.

Status of each gap before this pass:

| Gap in the paragraph | Last tested by | State |
|---|---|---|
| Real-ask calibration of 90%+ legs; NCAAB overconfidence | CLA-181, CLA-208, CLA-781 | Confirmed; `min(cal_p, ask)` promoted for NCAAB |
| Proxy-to-ask transfer | CLA-284, CLA-285 | Book price loses to the Kalshi mid |
| RFQ haircut and leg-count markup | CLA-181, CLA-208, CLA-938 | Additive floor shadowed; per-leg markup rejected; product of mids calibrated |
| **Calibrator drift across seasons** | **Nobody.** CLA-181 section 7: "Only December 2026 legs are readable" | **Open — this pass** |
| Volume weighting (discovery idea 2) | Nobody. CLA-181 section 7: "No volume or depth field" | Open — re-checked here, still blocked |

Terms:

- **Ask, bid, mid, width**: own-side Kalshi quote; mid is the average; width is ask minus bid.
- **`cal_p`**: the production calibrated model probability logged with a quote.
- **Gap**: hit rate minus stated probability, in percentage points (pp). Negative means over-confident.
- **Brier change**: Brier score of an arm minus that of the reference arm on the same legs. Negative is better.
- **History rate `q`**: for a box-score floor or ceiling, the share of the player's earlier same-season games that cleared the rung, shrunk with 8 pseudo-games at 0.875 (the CLA-927 definition).
- **Excess SD**: the season-to-season standard deviation of the calibration gap left after subtracting what binomial sampling alone produces.

## 3. Data, split and method

| Source | Rows used | Span | Supplies |
|---|---:|---|---|
| `data/raw/nfl_games.csv` → `n947.jsonl` | 7,506 games (6,462 in test seasons) | 1999 to Dec 26, 2026 | Closing spread and total, final score |
| `CLA-927_scripts/legs927.jsonl` | 45,193 floor and ceiling legs with `q` of 0.85+ in 2025-26; 7,225 in 2026-27 | Oct 2025–Dec 25, 2026 | Box-score floor and ceiling legs, history rate, history length, outcome |
| `research/forward_tracker/log.jsonl` + `results.jsonl` → `p947.jsonl` | 32,100 settled legs | Game dates Dec 3–26 | Last quote 30+ minutes before tip, `cal_p`, model version, calibration method and sample size, outcome |
| Same log → `reg947_sealed_predictions.jsonl` | 6,999 legs | Game dates Dec 27–31 | Quotes and `cal_p` only; **no outcomes joined** |
| `CLA-785_scripts/w6_rolling_cdf_seasonal.json` | cited, not recomputed | MLB 2024–2025 | Expanding against rolling tail tables |

Method:

- **Chronological splits.** NFL: each season 2003–2026 is scored with tables built only from earlier seasons (1999 onward). In-season arms use only earlier weeks of the same season. NBA: tables are fit on 2025-26 and scored on 2026-27; in-season arms use only earlier 2026-27 dates. Scored NBA dates are Nov 25–Dec 25 so the in-season arms have two weeks behind them.
- **Holdout.** NFL games are filtered to dates before Dec 27 before scores are parsed. Tracker results are joined only to tickers whose date token is Dec 26 or earlier. The NBA table ends Dec 25.
- **Standard errors** are clustered by season (NFL) or slate date (NBA, tracker). NFL rungs are nested within a game, which the season clustering absorbs.
- **Tools.** Python was refused in this runner, so every number comes from inline `jq`. No heavy compute was needed and nothing was offloaded. The Python in `CLA-947_scripts/` is unexecuted.

NFL leg definitions. All are model-side legs measured from the closing line; no Kalshi price is involved. For k in {10.5, 13.5, 16.5, 19.5, 22.5, 25.5}:

| Code | Leg | Ticket analogue |
|---|---|---|
| TU | Total finishes under close + k | NO Over tail-total booster |
| TO | Total finishes over close − k | YES Over floor |
| SU | Favourite does not beat the spread by k or more | Underdog alt-spread booster |
| SO | Favourite does not miss the spread by k or more | Favourite alt-spread booster |

Calibrator arms (NFL): **E** expanding, all earlier seasons; **R3** the three prior seasons; **R1** the prior season; **PS** expanding plus an in-season log-odds shift, δ = Σ(y − p) / (Σ p(1 − p) + 20) per leg class over earlier weeks of the same season, accumulated on the 16.5 rung only so nested rungs are not double counted; **PH** expanding with separate tables for weeks 1–12 and 13 onward. Each table entry is (hits + 1) / (games + 2).

Calibrator arms (NBA), cells of leg family × stat × `q` band (0.85–0.90, 0.90–0.925, 0.925–0.95, 0.95+): **raw** `q`; **A** frozen 2025-26 cell rate; **B** in-season 2026-27 cell rate from earlier dates; **P** both pooled; **S** A plus an in-season log-odds shift per family; **H** 2025-26 cell rate from the same calendar window (Nov 11–Dec 25, 2025); **N** 2025-26 cell rate split by history length (under 25 games, 25 or more).

Coverage by sport: cross-season data readable here exists for NFL (28 seasons) and NBA (2 seasons, box-score legs only; 2025-26 has no closing lines on disk). MLB has a two-season result from CLA-785. NHL, NCAAB and NCAAF have one season on disk, so cross-season drift cannot be tested for them.

## 4. Results

### 4.1 NFL: the all-seasons table is calibrated, and shorter windows are worse

Test seasons 2003–2026. "Brier change" columns are arm minus E, with the season-clustered t in brackets.

| Class | E band | Leg-rows | Hit | E | R3 | R1 | PS | Brier E | R3 change | R1 change | PS change |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| TU (NO Over) | 90–95 | 12,924 | 92.9 | 92.1 | 92.6 | 92.4 | 92.4 | 0.0660 | +0.00006 (1.3) | +0.00028 (3.3) | +0.00001 (0.3) |
| TU | 95+ | 5,661 | 95.6 | 95.5 | 95.7 | 95.4 | 95.7 | 0.0417 | +0.00002 (0.6) | +0.00018 (3.8) | +0.00002 (1.0) |
| TO (YES Over) | 90–95 | 12,924 | 92.5 | 92.4 | 92.3 | 92.2 | 92.4 | 0.0691 | +0.00004 (1.1) | +0.00013 (1.9) | +0.00005 (1.7) |
| TO | 95+ | 12,924 | 97.6 | 97.6 | 97.4 | 97.2 | 97.6 | 0.0237 | +0.00001 (0.5) | +0.00003 (1.3) | +0.00001 (1.7) |
| SU (dog alt) | 90–95 | 12,123 | 93.2 | 92.9 | 93.0 | 92.8 | 93.1 | 0.0628 | −0.00003 (−0.7) | +0.00010 (1.6) | −0.00001 (−0.4) |
| SU | 95+ | 7,263 | 96.5 | 96.5 | 96.5 | 96.3 | 96.6 | 0.0336 | +0.00001 (0.2) | +0.00024 (2.9) | −0.00004 (−2.5) |
| SO (fav alt) | 90–95 | 6,462 | 93.3 | 93.0 | 93.1 | 92.9 | 93.1 | 0.0628 | +0.00007 (1.9) | +0.00051 (2.9) | 0.00000 (0.0) |
| SO | 95+ | 12,924 | 96.3 | 96.3 | 96.1 | 95.9 | 96.3 | 0.0357 | +0.00003 (2.4) | +0.00018 (3.3) | +0.00001 (0.8) |
| **All** | 85–90 | 32,310 | 87.9 | 87.2 | 87.6 | 87.5 | 87.5 | 0.1065 | +0.00008 (1.6) | +0.00048 (3.9) | +0.00006 (1.4) |
| **All** | 90–95 | 44,433 | 92.9 | 92.5 | 92.7 | 92.5 | 92.7 | 0.0655 | +0.00003 (1.6) | +0.00022 (4.9) | +0.00002 (0.8) |
| **All** | 95+ | 38,772 | 96.7 | 96.7 | 96.5 | 96.3 | 96.7 | 0.0322 | +0.00002 (1.7) | +0.00014 (5.7) | 0.00000 (0.3) |

Reading:

- The expanding table is within 0.4 pp at 90–95% and exact at 95%+.
- The one-season window is worse in 20, 20 and 22 of 24 seasons across the three bands. The three-season window is worse in 15–17 of 24.
- The TU 95+ row covers 21 seasons, not 24: in the first three test seasons no NO Over rung reached 95% under the expanding table.
- The in-season shift is a null. Its one negative cell (SU 95+, t −2.5) is 1 of 15 and does not survive the count.

### 4.2 NFL: how much season-to-season drift is there to fix?

One leg per game per class at two rungs, so games are independent. Chi-square is Σ over seasons of (hits − expected)² / variance, on 24 seasons; 36.4 is the 5% point and about 45 the point after correcting for 8 cells.

| Leg | Hit | E | Chi-square (24) | Season SD of gap | Binomial SD | Excess SD | Worst / best season gap | 2022–26 gap (1,369 games) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TU 16.5 | 87.9 | 87.0 | 22.9 | 1.8 | 2.1 | 0.0 | −3.5 / +4.4 | +0.4 |
| TU 22.5 | 93.9 | 93.1 | 27.0 | 1.5 | 1.5 | 0.0 | −1.5 / +3.7 | −0.2 |
| TO 16.5 | 90.7 | 90.6 | 21.6 | 1.7 | 1.8 | 0.0 | −3.8 / +4.0 | +1.6 |
| TO 22.5 | 96.8 | 96.8 | 17.8 | 0.9 | 1.1 | 0.0 | −2.0 / +1.6 | +1.0 |
| SU 16.5 | 88.4 | 87.9 | 36.7 | 2.5 | 2.0 | 1.4 | −3.2 / +5.4 | +1.0 |
| SU 22.5 | 94.7 | 94.6 | 39.5 | 1.8 | 1.4 | 1.2 | −2.7 / +3.3 | +1.0 |
| SO 16.5 | 90.3 | 89.6 | 29.9 | 2.0 | 1.9 | 0.8 | −3.2 / +4.1 | +1.6 |
| SO 22.5 | 95.5 | 95.6 | 25.5 | 1.3 | 1.3 | 0.4 | −2.4 / +2.1 | +0.4 |

For total tails, a season that looks 4 pp off is what 270 games produce by chance. There is nothing for a drift-aware calibrator to learn. The underdog alt-spread tail is the one place with a hint of real movement (two cells just past the uncorrected 5% point).

The era split shows where that hint comes from. Favourite blow-outs past the spread have become rarer: the SU 22.5 gap under the expanding table is −1.4 pp in 2003–10 (t −3.2), +0.7 in 2011–18 and +1.1 in 2019–26 (t 2.4). The three-season table tracks it in the last era (+0.1) but pays for that in noise everywhere else, which is why it does not win on Brier. This is a slow trend of about 1 pp per decade, in the safe direction for an underdog alt-spread leg today.

### 4.3 NFL: season phase

Gap under the expanding table by part of season, 16.5 and 22.5 rungs (season-clustered t):

| Leg | Weeks 1–6 | Weeks 7–12 | Weeks 13–18 | Playoffs (191 games) |
|---|---:|---:|---:|---:|
| TU 16.5 | +1.9 (3.3) | +1.3 (2.2) | −0.2 (−0.3) | −3.3 (−1.4) |
| TU 22.5 | +1.3 (2.8) | +1.2 (2.1) | +0.1 (0.2) | +0.6 (0.3) |
| TO 16.5 | −0.1 | +0.4 | 0.0 | +2.1 (1.2) |
| TO 22.5 | +0.5 | −0.3 | −0.2 | −0.5 |
| SU 16.5 | +1.5 (1.9) | +0.6 | −0.9 (−1.2) | +3.7 (2.1) |
| SU 22.5 | +0.3 | +0.2 | −0.1 | +0.2 |
| SO 16.5 | +0.5 | +1.3 (1.7) | +0.4 | −0.6 |
| SO 22.5 | −0.3 | +0.2 | +0.2 | −2.9 (−1.6) |

NO Over tails run 1.2–1.9 pp better than the table through week 12 and exactly at it from week 13. The best cell (t 3.3) is 1 of 32 and falls short of the corrected bar. Turned into a walk-forward arm (PH), phase tables change Brier by −0.00002 in weeks 1–12 (t −1.7), +0.00007 from week 13 (t 2.4) and +0.00001 overall (t 1.2). **Rejected.** For the current late-December slates the plain table is the right one: the week 13–18 gaps are all within 1 pp.

### 4.4 MLB (cited)

CLA-785's two test seasons agree. Expanding table, NO side: gap −0.1 pp (SE 0.3, 3,993 safest-rung legs); +0.2 in 2024 and −0.5 in 2025. The rolling table was no better (−0.2). Not recomputed here; the raw MLB inputs have since been archived.

### 4.5 NBA: a prior-season calibrator carries over; the miss is history length

2026-27 legs scored Nov 25–Dec 25 (21 dates). Gap is hit minus stated; brackets are date-clustered t.

| Family, `q` band | Legs | Hit | Raw `q` | A (2025-26 cells) | A gap | Raw − A Brier | B − A | P − A | S − A |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Ceiling 0.90–0.925 | 2,426 | 89.7 | 91.2 | 88.8 | +0.9 (2.0) | +0.0004 (1.8) | +0.0001 (0.7) | 0.0000 (−1.0) | +0.0005 (2.9) |
| Ceiling 0.925–0.95 | 614 | 90.1 | 92.9 | 91.6 | −1.5 (−1.2) | +0.0005 (1.1) | +0.0005 (0.8) | 0.0000 (−0.3) | −0.0002 (−0.8) |
| Ceiling 0.95+ | 845 | 90.9 | 95.8 | 93.5 | −2.6 (−3.0) | +0.0017 (3.5) | −0.0003 (−0.5) | −0.0001 (−2.0) | −0.0003 (−1.9) |
| **Ceiling 0.90+** | 3,885 | 90.0 | 92.5 | 90.3 | −0.2 (−0.6) | +0.0007 (4.1) | +0.0001 (0.5) | 0.0000 (−1.8) | +0.0002 (1.6) |
| Floor 0.90–0.925 | 556 | 85.8 | 91.1 | 86.3 | −0.6 (−0.4) | +0.0020 (1.4) | +0.0001 (0.0) | −0.0002 (−0.9) | +0.0008 (0.8) |
| Floor 0.925–0.95 | 83 | 90.4 | 92.9 | 90.3 | 0.0 | +0.0020 (0.5) | +0.0027 (0.7) | +0.0001 (1.0) | +0.0002 (0.1) |
| Floor 0.95+ | 119 | 83.2 | 95.8 | 91.2 | −8.0 (−3.1) | +0.0088 (3.6) | +0.0003 (0.2) | −0.0005 (−1.4) | −0.0029 (−2.8) |
| **Floor 0.90+** | 758 | 85.9 | 92.1 | 87.5 | −1.7 (−1.4) | +0.0031 (2.9) | +0.0004 (0.4) | −0.0002 (−1.1) | +0.0002 (0.3) |

Reading:

- Raw history rates overstate badly in the new season (floors 0.90+: 92.1 stated, 85.9 hit). The table learned on the prior season removes most of that with no in-season data at all.
- In-season refitting (B), pooling (P) and the base-rate shift (S) do not beat the frozen prior-season table. S helps in the top band and hurts the band below it.
- The frozen table is still 2.6 and 8.0 pp high in its most confident band. That looked like season drift until the prior season was split by phase:

| Family, `q` 0.95+ | 2025-26, Nov 11–Dec 25 | 2025-26, Dec 26–Feb 9 | 2025-26, Feb 10 on | 2026-27, Nov 11–Dec 25 |
|---|---:|---:|---:|---:|
| Floor: hit (legs) | 85.6 (291) | 93.2 (293) | 93.3 (327) | 84.7 (177) |
| Ceiling: hit (legs) | 92.6 (1,401) | 94.6 (2,853) | 92.9 (4,539) | 90.6 (1,014) |
| Mean games of history | 17–18 | 35–36 | 53–57 | under 25 |

The same weeks of the prior season show the same shortfall. Sorting by history length instead of calendar makes it exact (`q` 0.90+ legs, gap against raw `q`):

| Games of history | Floors 2025-26 | Floors 2026-27 | Ceilings 2025-26 | Ceilings 2026-27 |
|---|---:|---:|---:|---:|
| 12–16 | −8.7 (t −6.0, 956 legs) | −8.5 (t −5.5, 746) | −3.7 (t −5.6, 3,763) | −2.6 (t −4.3, 3,063) |
| 17–24 | −6.2 (t −4.3, 871) | −4.0 (t −2.4, 261) | −2.2 (t −5.2, 4,574) | −3.2 (t −4.8, 1,600) |
| 25–40 | −2.3 (t −2.7, 1,364) | none yet | −2.0 (t −6.6, 8,315) | none yet |
| 41+ | −3.3 (t −5.1, 1,925) | none yet | −2.4 (t −6.6, 11,215) | none yet |

A floor picked because a player has cleared it in nearly every one of 12–16 games is selected on a short streak, and hits about 83%, not 91–92%. The size is the same in both seasons to within 0.2 pp. That is a property of short histories, not of the season.

Scored as arms on 2026-27, the phase-matched table (H) and the history-length table (N) close the calibration gap but do not yet win on Brier:

| Family | A gap | H gap | N gap | H − A Brier | N − A Brier |
|---|---:|---:|---:|---:|---:|
| Ceiling, all 0.85+ (4,918) | −0.4 (−1.1) | 0.0 (0.1) | +0.3 (0.9) | −0.00005 (−0.6) | +0.00001 (0.2) |
| Floor, all 0.85+ (1,243) | −0.9 (−0.8) | +1.4 (1.1) | +1.6 (1.3) | +0.00003 (0.1) | +0.00045 (0.8) |
| Ceiling 0.95+ (845) | −2.6 (−3.0) | −1.8 (−2.0) | −1.7 (−1.9) | −0.0002 (−0.9) | −0.0003 (−1.8) |
| Floor 0.95+ (119) | −8.0 (−3.1) | −3.5 (−1.3) | −3.0 (−1.1) | −0.0042 (−1.5) | −0.0037 (−1.0) |

**Verdict: shadow (S947-1), do not promote.** The mechanism replicates across two seasons at t −5.5 to −6.0, but the arm built from it has not beaten the plain prior-season table out of sample (best t −1.8), and these are box-score legs with no Kalshi quote. Earlier briefs found that the Kalshi mid already beats box models on quoted legs (CLA-102), so on Kalshi the mid remains the leg probability. Dabble has no such price.

What it means for a Dabble 16-leg slip built from history rates in November and December: sixteen floors stated at 91.5% each imply a 24.1% slip. At the measured 83.0% the slip wins 5.1% of the time. Late in the season (stated 93.1%, measured about 90%) the same slip goes from an implied 31.9% to 18.5%.

### 4.6 December tracker: no version change, and calibration-sample size is not the cause

Model 90%+ legs (`cal_p` 0.90 or higher, two-sided quote), Dec 3–26:

| Sport | Model version | Versions in window | Legs | Dates | Hit | `cal_p` | Mid | `cal_p` gap | Mid gap |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | `nba-p0-cv-selected` | 1 | 3,881 | 18 | 93.3 | 93.5 | 92.7 | −0.1 (t −0.3) | +0.6 (1.7) |
| NCAAB | `cbb_track_travel_v1_2026-11-30` | 1 | 6,004 | 20 | 91.8 | 94.8 | 91.9 | −3.0 (t −6.9) | 0.0 (0.0) |
| NHL | `nhl-p0-cv-selected` | 1 | 708 | 15 | 92.2 | 92.6 | 91.4 | −0.4 (−0.4) | +0.8 (0.8) |

No model or calibrator was swapped during the window. The NCAAB gap is therefore a fixed level error of a calibrator trained on earlier seasons, which is what FBQ-043 described, and nothing inside December can separate "drift" from "always wrong at this level".

NCAAB is the only sport that logs a calibration-sample size (`cal_n`). If thin calibration cells caused the gap, small `cal_n` would be worst. It is the reverse:

| Calibration method, `cal_n` | Legs | Hit | `cal_p` | Mid | `cal_p` gap | Mid gap | Gap after `min(cal_p, ask)` |
|---|---:|---:|---:|---:|---:|---:|---:|
| Moneyline, under 3,000 | 149 | 91.3 | 94.6 | 92.7 | −3.4 (−1.6) | −1.5 | −0.3 |
| Alt spread, under 3,000 | 1,232 | 89.2 | 91.0 | 89.9 | −1.8 (−2.5) | −0.7 | +1.3 |
| Alt spread, 3,000–3,690 | 2,167 | 94.6 | 97.3 | 94.2 | −2.6 (−3.5) | +0.4 | −0.7 |
| Alt total, 3,691–15,517 | 1,659 | 89.5 | 92.5 | 90.0 | −3.0 (−3.8) | −0.5 | −0.8 |
| Alt total, over 15,517 | 797 | 93.2 | 98.7 | 92.2 | −5.5 (−4.7) | +1.0 | −1.5 |

The biggest miss is in the best-populated cell, where the model says 98.7%. A calibration-sample gate would point the wrong way. The price cap brings all five cells inside ±1.5 pp. **Reject** the gate.

### 4.7 Bucket table: tracker legs asked 90c or more, Dec 3–26

Last quote 30+ minutes before tip. Same 32,100-leg panel as CLA-781, rebuilt here from the log; shown for completeness, not as a new forward test.

| Sport, class, ask band | Legs | Dates | Hit | Ask | Mid | Ask gap (t) | Mid gap (t) | Brier mid | Brier `cal_p` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA YES floor 90–95 | 1,003 | 18 | 90.1 | 91.7 | 90.6 | −1.6 (−2.3) | −0.4 (−0.7) | 0.0873 | 0.0884 |
| NBA YES floor 95–99 | 248 | 18 | 91.9 | 96.2 | 91.2 | −4.3 (−2.7) | +0.7 (0.6) | 0.0640 | 0.0698 |
| NBA NO ceiling 90–95 | 2,001 | 18 | 92.1 | 92.0 | 90.9 | +0.1 (0.1) | +1.2 (2.6) | 0.0704 | 0.0723 |
| NBA NO ceiling 95–99 | 1,273 | 18 | 93.4 | 96.5 | 94.5 | −3.1 (−2.6) | −1.1 (−1.4) | 0.0545 | 0.0604 |
| NHL NO ceiling 90–95 | 570 | 15 | 91.9 | 91.9 | 90.9 | +0.1 (0.1) | +1.0 (1.0) | 0.0742 | 0.0740 |
| NHL NO ceiling 95–99 | 137 | 14 | 89.8 | 96.0 | 90.6 | −6.2 (−1.6) | −0.8 (−0.3) | 0.0798 | 0.0857 |
| NCAAB spread 90–95 | 972 | 19 | 91.7 | 92.4 | 91.0 | −0.7 (−0.7) | +0.7 (0.7) | 0.0763 | 0.0852 |
| NCAAB spread 95–99 | 2,739 | 19 | 96.2 | 97.6 | 95.5 | −1.4 (−2.2) | +0.8 (1.2) | 0.0373 | 0.0403 |
| NCAAB total NO 90–95 | 1,057 | 19 | 91.0 | 92.0 | 90.2 | −0.9 (−0.8) | +0.8 (0.7) | 0.0818 | 0.0862 |
| NCAAB total NO 95–99 | 629 | 19 | 94.6 | 97.2 | 94.4 | −2.6 (−2.1) | +0.2 (0.2) | 0.0530 | 0.0543 |
| NCAAB total YES 90–95 | 1,021 | 19 | 90.9 | 92.3 | 90.6 | −1.4 (−1.3) | +0.3 (0.3) | 0.0831 | 0.0846 |
| NCAAB total YES 95–99 | 622 | 19 | 93.1 | 96.7 | 92.9 | −3.6 (−2.6) | +0.2 (0.1) | 0.0599 | 0.0618 |
| NCAAB moneyline 95–99 | 112 | 19 | 100.0 | 97.9 | 97.4 | +2.1 | +2.6 | 0.0009 | 0.0088 |

Two small cells are omitted from the table: NCAAB moneyline 90–95 (47 legs, 85.1% hit) and NHL YES floor 95–99 (12 legs on 4 dates, mean mid 50.7c, which are broken one-sided quotes and not real 95c legs).

The mid has the lower Brier score in 12 of 13 rows (NHL NO ceiling 90–95 is the exception, by 0.0003) and is within 1.2 pp in every row except the 112-leg moneyline cell. The ask is 1.4–6.2 pp high in every 95–99c row except the moneyline. This matches CLA-181, CLA-208 and CLA-781.

**Protected floors.** No unsealed placed protected leg has been added since CLA-208, so there is no new number. The standing figures are: placed protected YES floors asked 90–95c hit 85.2% (291 legs), those asked 96c or more hit 89 of 89 (CLA-208); placed protected YES with own mid of 0.90 or more hit 90.4% against 82.5% below it (CLA-792). Nothing in this pass alters the 96c floor or the own-mid check.

### 4.8 Sealed forward test, registered not scored

`reg947_sealed_predictions.jsonl` holds one row per tracked leg on game dates Dec 27–31, taken from the last quote 30+ minutes before tip, with no outcome field.

| Sport | Legs | Game dates | `cal_p` 0.90+ | Ask 0.90+ | Mid 0.90+ | Asked 0.90+ and 6c+ wide | `cal_p` 0.90+ and above ask (cap binds) |
|---|---:|---|---:|---:|---:|---:|---:|
| NBA | 3,736 | Dec 27–30 | 925 | 1,091 | 866 | 26 | 178 |
| NCAAB | 2,583 | Dec 28–31 | 1,151 | 1,194 | 1,021 | 117 | 726 |
| NHL | 680 | Dec 27–30 | 208 | 216 | 175 | 6 | 95 |

CLA-181 asked for the NCAAB cap to be re-checked on "the next 6 NCAAB dates with at least 1,500 `cal_p` 0.90+ legs". The seal now holds 4 dates and 1,151 such legs (Dec 31 has 27 legs logged so far). The test is two NCAAB dates short of its own bar, and it is the owner's to open.

## 5. Specification

### 5.1 Rules that follow from this pass

| ID | Rule | Status |
|---|---|---|
| R947-1 | Tail-total and alt-spread tables built from closing lines use **all prior seasons**. No rolling window, no in-season shift, no phase table | Keep as is (confirms current practice; no code change) |
| R947-2 | Do not gate or haircut NCAAB legs on `cal_n`. Use `min(cal_p, ask)` | Keep as is |
| S947-1 | History-length haircut on history-rate floor and ceiling estimates (section 5.2) | **Shadow**, model side only: Dabble leg ranking and the pre-bet audit display |
| T947-A | Sealed NCAAB cap re-check (section 6) | **Registered** |

Standing rules are unchanged: Protected Picks stay on for every Kalshi parlay, `*PROT` stays mandatory on YES player props, Dabble slips stay at exactly 16 legs, and a capped safer rung means switching player, not tightening the rung.

### 5.2 S947-1 feature definition

Inputs per candidate leg, all known before tip: `family` (floor or ceiling), `q` (history rate as defined in section 2), `n_hist` (the player's count of earlier same-season games, CLA-927 field `n`; that table admits only players averaging 15+ minutes and starts at 12 games).

```
haircut_pp(family, n_hist), applied only when q >= 0.90, fit on 2025-26 only:
    floor:    12-16 games -> 8.7   17-24 -> 6.2   25-40 -> 2.3   41+ -> 3.3
    ceiling:  12-16 games -> 3.7   17-24 -> 2.2   25-40 -> 2.0   41+ -> 2.4
    under 12 games -> no estimate (leg is not eligible on history alone)

p_shadow = q - haircut_pp / 100
p_leg    = min(p_shadow, kalshi_mid)   if a two-sided Kalshi quote exists
         = p_shadow                    otherwise (Dabble)
```

2026-27 legs to date sit at −8.5 and −4.0 (floors) and −2.6 and −3.2 (ceilings) against those four early entries, so the residual after the haircut is +0.2, +2.2, +1.1 and −1.0 pp.

Prototype: `CLA-947_scripts/cla947_drift_shadow.py` (unexecuted) holds this function, the excess-SD drift statistic of section 4.2, and the scorer for the sealed file.

### 5.3 Shadow output schema `cla947.gap_context_drift.v1`

One JSON row per candidate leg per build, appended to a shadow log; nothing reads it for placement.

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla947.gap_context_drift.v1` |
| `built_at_pt` | string | Build time, Pacific |
| `leg`, `sport`, `market`, `side` | string | Leg key as in the tracker |
| `family` | string | `floor`, `ceiling`, `total_tail`, `spread_tail`, `other` |
| `ask`, `bid`, `mid`, `width_c` | number or null | Own-side quote |
| `volume`, `open_interest`, `top_size` | number or null | **New fields requested from the tracker and pool builder**; null until logged |
| `cal_p`, `model_version`, `cal_method`, `cal_n` | mixed | As logged |
| `q`, `n_hist` | number or null | History rate and history length |
| `haircut_pp` | number | S947-1 table value, 0 when not applicable |
| `p_shadow` | number | `q − haircut_pp/100` |
| `p_cap_ask`, `p_cap_mid` | number or null | `min(cal_p, ask)`, `min(cal_p, mid)` |
| `flags` | list | `SHORT_HISTORY` (`n_hist` under 25 and `q` 0.90+), `WIDE6` (width 6c+), `CAP_BINDS` (`cal_p` above ask) |
| `sealed` | boolean | True when the game date is in the holdout; such rows never receive an outcome from a research job |

The volume fields are the one data request in this report. Without them the discovery note's second idea (calibration error concentrates in thin contracts and flips sign under volume weighting) cannot be tested on our markets; quote width remains the only liquidity measure.

## 6. Promotion criteria

**S947-1 history-length haircut (shadow).** Promote to the Dabble ranking and the audit display only if all of these hold on at least 20 further slate dates that the owner has unsealed:

- paired Brier change against the plain prior-season table at or below −0.0010 with date-clustered t at or below −3.0 (the house forward bar);
- gap within ±1.5 pp in each history-length bucket with 300 or more legs;
- the 25–40 game bucket, which 2026-27 has not reached yet, lands between −4.5 and 0.0 pp for floors (the registered prediction is −2.3);
- on legs with a Kalshi quote it adds nothing once the mid is used as offset — if it does add, that is a separate finding to audit, not a reason to promote faster.

Retire it if the 12–16 game floor gap is above −4 pp on 500 or more new legs.

**T947-A sealed NCAAB cap re-check (registered).** When the owner opens Dec 27 onward and at least 6 NCAAB dates with 1,500 or more `cal_p` 0.90+ legs exist, join outcomes to `reg947_sealed_predictions.jsonl` once and score `p_cap_ask` against `cal_p`. Pass, using CLA-208's revised bar: paired Brier change at or below −0.0015 with date-clustered z at or below −2, and a capped 0.90 screen that out-hits the raw screen on at least 5 of 6 dates. Roll the cap back if the Brier change is positive. The file was built from the tracker log as it stood at 6:09 AM PT Dec 30; later quotes for Dec 30–31 games may be appended as new rows but existing rows must not be edited.

**Rejected, with what would reopen each:**

| Item | Reopen if |
|---|---|
| Rolling season window for tail tables | Excess SD above 2 pp on total tails in any 8-season block, or a rolling arm beats expanding at t ≤ −3 over 10+ seasons |
| In-season base-rate shift | Same bar; it has now failed within a month (CLA-181) and across 24 seasons |
| Season-phase tail table | Weeks 1–12 NO Over gain repeats in 2027 weeks 1–12 at t ≤ −2 without a week 13+ loss |
| In-season refit or pooling of NBA cell rates | A full second season is on disk and the arm beats the frozen table at t ≤ −3 |
| `cal_n` gate | Never on this evidence; the sign is wrong |

## 7. What this run could not test

- **Real prices across seasons.** Kalshi quotes exist for December 2026 only. Every cross-season result here is model-side: it says a line-based or history-based probability does not drift, not that the market's price does not.
- **NHL, NCAAB, NCAAF across seasons.** One season each on disk. For NCAAB the December tracker shows a level error with no version change, which fits FBQ-043 but cannot confirm it.
- **NBA closing-line tails across seasons.** 2025-26 has no closing totals or spreads on disk.
- **MLB.** Cited from CLA-785; inputs are archived.
- **Volume weighting.** No volume, open interest or size field in the tracker log or in the 215 pool snapshots.
- **Protected floors.** No new unsealed placed legs.
- **Dec 27 onward.** Sealed. Section 4.8 counts quotes only.
- **The NBA comparison is one season pair.** 2026-27 covers 21 scored dates and no player has 25 games of history yet, so the two late-season haircut values rest on 2025-26 alone.
- **Post hoc choices.** The NFL week-13 phase split and the NBA history-length buckets were set after seeing the first tables. Both are flagged in the ledger. The phase arm was rejected anyway; the history-length buckets are why S947-1 is a shadow and carries a registered prediction.
- **NFL rungs are offsets from the close, not Kalshi strikes.** A Kalshi strike sits at a fixed number, so the mapping to a real leg goes through the translator audited in CLA-800 and CLA-878.
- **Prototype.** The Python file was not run.

## 8. Reproduction

Everything is in `research/claude_architect/reports/CLA-947_scripts/`:

| File | Rows | What |
|---|---:|---|
| `README.md` | | Programs, definitions and check values |
| `n947.jsonl` | 7,506 | NFL games with closing lines, dates before Dec 27 |
| `nf947.jsonl` | 155,088 | NFL walk-forward leg-rows with arms E, R3, R1, PS |
| `nb947.jsonl` | 7,225 | 2026-27 NBA legs with arms raw, A, B, P, S |
| `q947_last.jsonl` | 39,516 | Last tracker quote 30+ minutes before tip per leg, all December game dates, no outcomes |
| `p947.jsonl` | 32,100 | Settled tracker legs, game dates Dec 3–26 only |
| `reg947_sealed_predictions.jsonl` | 6,999 | Frozen predictions for Dec 27–31 game dates, no outcomes |
| `out_*.jsonl` | | Tables behind sections 4.1–4.7 |
| `cla947_drift_shadow.py` | | Unexecuted prototype |
| `multiple_testing_ledger.jsonl` | 10 families | About 290 cells, 0 promotions |

Nothing outside the reports folder was written.
