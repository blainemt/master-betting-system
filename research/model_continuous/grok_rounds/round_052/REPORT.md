# Round 052 report (paper only)
Prereg bde100bc9, committed before any round 052 scoring. Tenth round under EXPONENTIAL_LOOP.md. The round 050 2-game 50x tickets were rebuilt with the same seeds and checked identical, with chosen legs recorded. Exposed slates Oct 22 – Dec 14 only. Nothing on Dec 15 or later and no frozen rule was scored. No capture started, no live quote, preview or order, no messages, nothing restarted.

VERDICT_SUMMARY: Nothing is SUPPORTED.
- Rung/ask-bucket ask-shift (descriptive): it lifts the first half from 0.31 to 1.63 (ANCH10) and from 0.24 to 1.36 (ANCH10H), and leaves the second half at 2.90 / 2.82. The gap shrinks from about 2.3 to 1.27 / 1.47. The first-half lift is spread across the 2+ buckets, with no single rung dominating. A gap of about 1.3 remains and is not tied to particular rungs.
- Second-half 2-game 50x without Nov 23 and Dec 12: 1.53 [0.62, 2.59] (ANCH10) and 1.35 [0.35, 2.53] (ANCH10H). Every seed is above 1 (1.12–1.68 / 1.18–1.49), but every interval includes 1. Without the remaining top 2 dates (Nov 28, Dec 5) it falls to 0.80 / 0.54. The point estimate stays above 1, but it now leans on Nov 28 and Dec 5.
- 1000x hit dates: ANCH10 hit dates are all low-scoring (Nov 28, Dec 3, Dec 12; ranks 4, 8, 6 of 26). ANCH10H adds Dec 5 (6.67 goals, rank 19), so not all hit dates are low-scoring.
- Pregame features: none separates second-half hit dates from miss dates. Opening slate total, back-to-back share, backup-goalie share, slate mean ask and ask age all have |rho| ≤ 0.17 (permutation p ≥ 0.55).
- Blindspots 159: no forward NHL points + assists capture exists, so no NHL lead can be validated out of sample. Nothing here changes that.

## T1 — rung/ask-bucket ask-shift (descriptive, uses outcomes)
Bucket excess (bust − (1 − ask)), first half vs second half, main buckets:
| bucket | first half | second half |
|---|---|---|
| PTS 2 ≤ .84 | +2.9 pts | −0.5 |
| PTS 2 .84–.90 | +2.7 | −1.0 |
| PTS 2 .90–.93 | +2.8 | +1.7 |
| PTS 2 > .93 | +3.8 | −0.7 |
| PTS 3 > .93 | +4.8 | +1.2 |
| AST 2 ≤ .84 | +10.4 | +6.9 |
| AST 2 .84–.90 | +4.9 | −1.0 |
| AST 2 > .93 | +3.6 | +0.3 |
| AST 1 .90–.93 | −0.9 (n 14, fallback) | +18.8 |
First-half excess is positive in almost every bucket, so it is pool-wide, not a rung effect.

| | raw R_adj | shifted | seeds shifted |
|---|---|---|---|
| ANCH10 first half | 0.31 [0.00, 0.67] | 1.63 [0.00, 3.45] | 0.31–1.63 |
| ANCH10 second half | 2.60 [1.12, 4.34] | 2.90 [1.22, 4.92] | 2.52–3.01 |
| ANCH10H first half | 0.24 [0.00, 0.51] | 1.36 [0.00, 2.91] | 0.46–1.36 |
| ANCH10H second half | 2.55 [0.87, 4.62] | 2.82 [0.95, 5.08] | 2.25–2.82 |
Gap second − first: ANCH10 2.30 raw → 1.27 shifted; ANCH10H 2.31 → 1.47.
The first-half shift is spread out: the six largest buckets each contribute 9–14% of the change in log implied chance, and all are 2+ rungs (PTS 2 and AST 2).
The second-half shift is small and mixed: AST 2 ≤ .84 (+6.9 pts) and AST 1 .90–.93 (+18.8) lower implied chance, while PTS 2 .84–.90 and AST 2 .84–.90 raise it.
Compared with round 051's date-mean shift (first 0.74, second 1.46), the bucket shift lifts the first half more and does not cut the second half. Date-level excess carried date-specific outcome noise; bucket excess by half is smoother.
Reading: rich early asks, spread across 2+ rungs, explain about 45% of the half gap. The remaining gap of about 1.3 is not concentrated in particular rungs and is still unexplained. Descriptive only; the shift uses outcomes.

## T2 — second-half 2-game 50x on 6+ game slates without Nov 23 and Dec 12
| markup | main seed | seeds | top date share | without remaining top 2 |
|---|---|---|---|---|
| ANCH10 | 1.53 [0.62, 2.59], 75 hits on 9 of 12 dates | 1.12–1.68, all > 1 | Nov 28 32% | 0.80 (0.59–0.80 by seed) |
| ANCH10H | 1.35 [0.35, 2.53], 57 hits on 7 of 12 dates | 1.18–1.49, all > 1 | Dec 5 40% | 0.54 (0.43–0.77) |
Per date (ANCH10): Nov 28 24 hits (R 5.91, 5.54 goals), Dec 5 19 (3.92, 6.67 goals), Dec 6 10 (2.06), Dec 1 7, Nov 25 and Nov 27 5 each; Nov 21, Nov 30 and Dec 8 had 0 hits.
Call: the point estimate stays above 1 on every seed under both markups, but the interval includes 1 and the pass 158 check fails (0.80 / 0.54). Without Nov 23 and Dec 12, the cell leans on Nov 28 and Dec 5. It stays INCONCLUSIVE and is more date-dependent than round 050 suggested.

## T3 — 1000x hit dates vs slate goals (outcome check)
6+ game slate dates ranked by mean goals, lowest first: Nov 30 4.83, Nov 23 5.00, Nov 10 5.14, Nov 28 5.54, Nov 8 5.83, Dec 12 5.85, … median 6.35 … Dec 5 6.67 …
- ANCH10: 11 hits. Nov 28 4 hits (5.54 goals, rank 4), Dec 3 1 hit (6.17, rank 8), Dec 12 6 hits (5.85, rank 6). All three are in the lower-scoring half. Hit dates average 5.85 goals vs 6.46 for dates with no hits.
- ANCH10H: 18 hits. Nov 28 1 (rank 4), Dec 5 1 (6.67, rank 19), Dec 12 16 (rank 6).
Call: mostly quiet nights, but not all. The ANCH10H Dec 5 hit came on a slate above the median, so 1000x is not strictly quiet-night only. It remains a few-night, second-half effect.

## T4 — pregame features vs hit/miss dates (new angle)
Pregame features are available outside the protected databases:
- slate mean opening game total, from round_025/games.csv (open totals; all 354 pool games covered);
- back-to-back and backup-goalie flags from the round 028 game table;
- slate mean leg ask and ask age from the pool.

Second-half 2-game 50x, 14 dates (11 hit dates under ANCH10, 9 under ANCH10H), Spearman with per-date R_adj:
| feature | ANCH10 rho (perm p) | ANCH10H rho (perm p) | first-half rho (ANCH10) |
|---|---|---|---|
| slate mean opening total | +0.09 (0.75) | +0.02 (0.95) | −0.11 |
| share of games with a back-to-back team | +0.06 (0.86) | +0.09 (0.76) | −0.60 (p 0.07) |
| backup-goalie share | +0.02 (0.93) | +0.00 (0.99) | −0.42 |
| slate mean leg NO ask | −0.17 (0.55) | −0.11 (0.69) | −0.50 |
| slate mean ask age | −0.13 (0.64) | +0.03 (0.92) | −0.31 |
Mean opening total on hit vs no-hit dates: 6.28 vs 6.33. Opening totals are coarse (5.5–6.5) and vary little across slates.
Call: no pregame feature separates second-half hit from miss dates. This agrees with L09 (parked). The first-half back-to-back and ask correlations rest on 2 hit dates and flip sign in the second half.

## Blindspots pass 159
Pass 159 finds that no running process captures NHL points + assists asks going forward:
- the only live NHL prop capture has never written an assists row and has no NHL rows after Dec 12;
- it keeps only contracts with a model probability (about 42%).

So all 4 NHL freezes and the round 050 proposal are unscorable until someone builds a capture. It asks grok rounds to stop opening new NHL in-sample branches.
Effect on these calls: none of the numbers change, but every call here rests on exposed slates. The round 050 proposal and L27 stay blocked on a capture. This round ran the three requested re-slices plus one pregame-feature check, and opens no new NHL branch.

## Who missed
Second half without Nov 23 and Dec 12, main seed:
- Nov 30: Jarvis 2+ (.94) and Hall 2+ (.95), both in a 5-goal game.
- Dec 1: Barkov 2+ (.88, 9-goal game).
- Dec 6: Wood 1+/2+ (.93, 8 goals), Barron 1+/2+ (.94), and Malkin, Karlsson and Celebrini in PIT–SJS.
- Dec 8: Aho 2+/3+ (.88).
Why: high-ask legs, often in games with 7–9 goals. No pregame signal (T4).

## Ledger changes
- L07: bucket ask-shift; second half without Nov 23 and Dec 12.
- L24: first-half richness is pool-wide across 2+ buckets.
- L08: 1000x hit dates mostly low-scoring, with the ANCH10H Dec 5 exception.
- L09: pregame features again fail on the second-half 50x cell.
- L27: Blindspots 159 noted.

## Next tests (tagged)
1. L07 (date dependence): second-half 2-game 50x without Nov 23, Dec 12, Nov 28 and Dec 5, across seeds, to see what is left.
2. L24 + L07 (remaining gap): compare first- and second-half ticket composition (legs, max legs per game, ask mix) after the bucket shift, to see whether build shape explains the remaining gap of about 1.3.
3. L08 (1000x): check whether the ANCH10H Dec 5 1000x hit used games that were individually quiet inside a higher-scoring slate.
4. L27 (forward): held-out scoring waits for a slate-wide pregame NHL points and assists capture; do not start one from here.
