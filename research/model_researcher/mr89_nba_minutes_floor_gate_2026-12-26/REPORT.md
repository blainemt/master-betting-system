# MR-89 — pick_log 0.80–0.85 overconfidence driver and NBA minutes-floor gate OOS test

Date: 2026-12-26 PT. Paper/research only. **Verdict: KILL for production wiring. Nothing wired, 0 production files changed.**

Prereg: `PREREG.md`, sha256 `2c33c0054f5c3da962d614181a158ed2165f5ef1cd7dd59b0d58669462bea500`, commit `e5f189934`. Disclosure: the descriptive pick_log breakdown was run before the prereg was locked (stated in PREREG section 0), so pick_log gate numbers are exposed/diagnostic. F3 gate scoring ran only after the prereg commit.

## 1. pick_log audit (data/master.db, read-only; p = COALESCE(cal_p, model_prob); game date PT)

Headline reproduced exactly:
- 7d (Dec 19–25) 0.80–0.85: n=78, hit 58.97%, mean p 82.45% (−23.48 pp). Only 2 dates (Dec 23, Dec 25), 17 events, 54 unique leg_keys.
- 30d (Nov 26–Dec 25) 0.80–0.85: n=336, hit 64.29%, mean p 82.08% (−17.79 pp), event-clustered 95% CI [−27.54, −7.27]. 197 unique legs; dedup hit 73.10% (−9.19 pp).
- 7d 0.85–0.90: n=48, hit 77.08% vs 87.63% (−10.54 pp). 30d: n=221, hit 73.76% vs 87.41% (−13.65 pp).
- cal_p equals model_prob on 100% of rows in both bands: calibration did not add the overconfidence; it is in the served model probability.

Driver (high confidence): **Dabble-venue rows, amplified by repeated logging of losing legs. Not minutes.**
- 7d 0.80–0.85 is 100% NBA unders. By venue: Dabble n=44 hit 38.64% (mean fair_prob 55.65%); Underdog n=33 hit 84.85% (fair 80.52%); Kalshi n=1.
- Shortfall attribution (sum of p − win): 7d 0.80–0.85 total 18.31; NBA Dabble 19.28 (105%), Underdog −0.78, Kalshi −0.19. 30d total 59.79; Dabble all sports 61.26 (NBA 44.52, NFL 8.94, NHL 7.80).
- Excluding Dabble, 0.80–0.85 is calibrated: 7d n=34 hit 85.29% vs p 82.46% (+2.84 pp); 30d n=111 hit 83.78% vs 82.45% (+1.33 pp, CI [−5.69, +7.79]).
- Duplication: 7d losing legs were logged on average 2.29 times vs 1.15 for winners. Dedup by leg_key: 7d hit 74.07% (−8.37 pp), 30d 73.10% (−9.19 pp).
- Dabble rows with p in 0.80–0.85 sit on near-coin-flip lines (fair ~0.56–0.59): the model claims ~82% where the market says ~56%. Underdog high-p rows are alt-ladder unders (e.g. rebound under 17.5 vs Pinnacle main 11.5) where fair ~0.80 agrees with the model, and they hit as predicted.
- Rows where p − fair_prob >= 0.15: 7d 0.80–0.85 n=34 hit 23.53%; 30d n=140 hit 44.29%.
- Minutes/role is secondary: 7d Dabble bench n=40 hit 32.5%, but 30d Dabble is poor across minutes bins (L5 min 10–18: 49.1%, 18–24: 46.3%, >24: 51.5%) and Dabble starters hit 60.0% (n=60) in 30d 0.80–0.85.
- 0.85–0.90 7d shortfall comes from NFL Dabble unders (6 rows, 0 wins, 2 unique legs), not NBA (NBA n=42 hit 88.1%). 30d 0.85–0.90: NBA Dabble 62.4% of shortfall, NFL Dabble 26.4%.

Minutes gates on pick_log (diagnostic, exposed):
| window/band/view | base gap | drop R1 L5min<18 | drop R2 L5p10<=18 | drop R3 bench |
|---|---|---|---|---|
| 7d 80–85 rows | −23.48 | −11.83 | −10.73 | +6.60 |
| 7d 80–85 dedup | −8.37 | −2.98 | −1.98 | +5.85 |
| 30d 80–85 rows | −17.79 | −13.96 | −13.99 | −10.14 |
| 30d 80–85 dedup | −9.19 | −6.08 | −6.42 | −3.34 |
| 7d 85–90 rows | −10.54 | −21.98 | −16.66 | −17.09 |
| 30d 85–90 rows | −13.65 | −14.21 | −12.70 | −13.40 |
R1/R2 fail the prereg "halve the gap on both windows" test on 30d, and every minutes rule makes 7d and 30d 0.85–0.90 worse or unchanged (flagged low-minute legs there won 100% in 7d). R3 bench fixes 7d 0.80–0.85 but not 30d rows (−10.14, less than half) and hurts 0.85–0.90.

## 2. Real Kalshi F3 (quote_time_log near-tip + merged results; NBA props; ET slate_date)

Panel: 26,747 graded NBA prop ticker-sides, 105 games, 17 ET dates Dec 3–25. **Dec 25 has only 4 graded NBA rows** (results grading lag), so the holdout (Dec 19–25) is effectively Dec 21–23. L5 minutes matched 99.75%. Zero translated_main_fair rows used. Bootstrap B=2000, game-clustered, seed 42. ROI is per $1 contract after the ceil taker fee (continuous fee in results JSON).

Pooled ask >= 0.80, YES+NO (the preregistered primary population):
| rule | split | flagged n / games | flagged hit vs ask | flagged ROI ceil [CI] | retained − ungated ROI ceil [CI] |
|---|---|---|---|---|---|
| R1 L5 min<18 | holdout | 461 / 27 | −0.24 pp [−3.15, +2.51] | −1.33% [−4.24, +1.44] | −0.11% [−0.82, +0.76] |
| R1 | full | 1593 / 101 | −1.06 pp [−2.51, +0.37] | −2.15% | −0.10% [−0.48, +0.27] |
| R2 L5 p10<=18 | holdout | 394 / 26 | −0.74 pp [−3.92, +2.51] | −1.82% | +0.09% [−0.62, +0.92] |
| R2 | full | 1349 / 98 | −1.22 pp | −2.31% | −0.04% [−0.38, +0.29] |
| R3 bench | holdout | 540 / 26 | −0.83 pp [−4.11, +2.12] | −1.91% | +0.18% [−0.73, +1.59] |
| R3 | full | 1981 / 99 | −1.41 pp | −2.51% | +0.02% [−0.47, +0.57] |
| R4 proj_minutes<=18 | holdout | 120 / 19 | −4.08 pp [−8.00, +0.88] | −5.16% [−9.08, −0.14] | +0.31% [−0.06, +0.62] |
| R4 | full | 412 / 57 | −4.77 pp [−7.69, −1.90] | −5.86% [−8.78, −2.98] | +0.23% [+0.04, +0.44] |
| R5 proj<=18 YES only | holdout | 14 / 7 | −37.93 pp [−55.9, −12.2] | −39.14% | +0.35% [+0.06, +0.67] |
| R5 | full | 55 / 28 | −12.33 pp [−24.2, −0.8] | −13.64% [−25.5, −2.1] | +0.09% [−0.01, +0.21] |

YES side only, ask >= 0.80 (diagnostic; the overnight −8.58 pp trap was YES, ask >= 75c):
- R1 holdout flagged n=81 / 13 games: −10.89 pp [−21.4, −1.5]; full n=297: −6.83 pp [−12.2, −1.7]. Retained−ungated ROI full +1.03% [+0.09, +2.00].
- R2 holdout n=66: −12.79 pp; full n=233: −7.56 pp.
- R3 holdout n=94: −8.15 pp [−16.8, −0.5]; full n=364: −3.67 pp [−8.2, +1.0].
- NO side flagged legs are not overpriced (R1 holdout NO flagged +2.03 pp; R4 holdout NO 95c+ flagged hit 100%, n=60), so a side-blind minutes gate removes good NO legs. R4 holdout NO >=95c retained−ungated ROI −0.43% [−0.83, −0.17].

Equal-ask bands: see `bands_table.txt`. No band shows the retained set getting worse by >1 pp after gating on YES; the failure is on pooled/NO legs and on sample size.

Shrinkage (legs with model_p >= 0.80):
- S1 proj<=18 shrink 50% to ask: holdout dBrier −0.000041 [−0.000279, +0.000236]; full −0.000112 [−0.000400, +0.000111]. Fails.
- S2 bench shrink 50% to ask: holdout dBrier −0.000894 [−0.002049, +0.000033] (CI crosses 0); full −0.000601 [−0.001015, −0.000215]. Fails holdout criterion.

## 3. Decision against preregistered criteria
- R1, R2, R3: KILL. Pooled flagged legs are not <= −3 pp below ask, and retained ROI does not improve.
- R4: KILL. Holdout flagged CI crosses 0 ([−8.00, +0.88]); holdout retained ROI improvement CI crosses 0.
- R5 (proj_minutes<=18, YES only): HOLD / INCONCLUSIVE, not promoted. Holdout flagged n=14 in 7 games (< 30 legs, < 8 games). Direction agrees with the overnight diagnostic, but Dec 25 is essentially ungraded and the full-sample pooled retained ROI gain CI includes 0. Candidate for a prospective re-score once Dec 25+ results are graded; it would need its own prereg as a YES-only rule.
- S1, S2: KILL.
- The pick_log 0.80–0.85 problem is a Dabble model-vs-market disagreement plus duplicate logging, so an NBA minutes gate would not be the right fix even if it passed on Kalshi.

## 4. Dec 25 causal tags (context only)
legs_causal_tags.jsonl, decided legs, ask 0.80–0.85, unique contracts: NBA YES bench (starter=False) n=7 hit 57.1% vs ask 81.0%; NBA YES starters n=14 hit 92.9% vs 83.4%; NBA NO n=14 hit 100%. Consistent with a bench YES issue on that slate, tiny n.

## 5. FBQ-704
Self-labelled `EDGE / PROMOTE` only as risk-control architecture. Realized ROI-after-fee lift for M=2: −0.08132 [−0.59729, +0.48342]; M=1: −0.66990 [−1.01814, −0.32035]. Edge Scout ledger (commit f33820a1a) records it as not passed OOS. MASTER_FINDINGS.md has no FBQ-704 entry; child FBQ-705 is NO EDGE. The FBQ-704 report file is untracked.
