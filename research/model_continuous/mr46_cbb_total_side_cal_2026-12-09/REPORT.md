# MR-46 REPORT: side-asymmetric CBB total calibrator (IDEA-284) — KILL (moves toward the mid; no edge at the ask)
Dec 9 2026 ~9:30 PM PT. Paper only. PREREG commit 4c6533331 (committed before scoring). Numbers from results.json (score.py; seed 20261203, 2000 game-clustered draws).

## Counterarguments first
1. Six days, one season, 237 test games; the discovery window and test window are the same week. Walk-forward fits use only earlier tip dates, but the offsets are a one-regime fit. Dec 5 alone is 111 of 237 test games (978 of 2,073 primary legs). Per-day Brier S-C: Dec 5 -.0026, Dec 6 +.0005, Dec 7 +.0006, Dec 8 -.0074, Dec 9 -.0043 (Dec 6-7 are only 33 and 15 games).
2. Legs within a game are one ladder and highly correlated; only the game-clustered CI means anything. Leg counts overstate evidence by roughly 9x.
3. The tracker universe is conditional (max(model_p, cal_p) >= .70) and cal_p >= .75 is the scored set; the last pregame snapshot is a median 0.8 h and p90 2.9 h before tip, so "mid" is not a true close.
4. The anchored baseline A is approximate (line imputed from sub-.5 ladder mids, not the production .5-crossing). It lowers C on 57% of test legs vs 38% in production on the Dec 8 pool, so my A is probably more aggressive than live. Treat S2-vs-A as indicative only.
5. The side offsets mostly just re-centre on the market. The mid beats the current calibrator by a similar amount.

## Data
last-pregame CBB total legs: 3,081; settled yes/no 2,904 (Dec 3-9; Dec 9 only games settled by ~9 PM PT, 36 games). Walk-forward test days Dec 5-9: 2,478 legs, 237 games; primary set P (C >= .75): 2,073 legs (1,121 over/YES in 236 games, 952 under/NO in 236 games). Mid defined for 100%. Offsets (logit, shrunk to 0, fit C>=.75 on earlier days): YES -.14 (Dec 5) to -.43 (Dec 9); NO +.38 to +.57; stable sign, 195-1,146 YES and 168-1,003 NO training legs.

## Scout #271 replication (set P, settled, last pregame)
Over: hit 81.0% vs mean cal_p 88.0% (-7.0pp), hit minus mid -3.9pp, cal_p minus mid +3.1pp (n 1,121, 236 games). Under: hit 91.4% vs 86.4% (+5.0pp), hit minus mid +3.3pp, cal_p minus mid -1.6pp (n 952, 236 games). Matches the scout; most of the gap is shared with the mid, as flagged.

## Results on set P (delta = first minus second; negative = first better; [95% CI])
| comparison | Brier | log loss |
|---|---|---|
| S - C (primary) | -.0030 [-.0055, -.0006] | -.0129 [-.0237, -.0019] |
| S2 - A (live-relevant) | -.0022 [-.0041, -.0001] | -.0085 [-.0171, +.0006] |
| S - A | +.0012 [-.0020, +.0045] | +.0085 [-.0065, +.0249] |
| S - mid | +.0024 [-.0016, +.0064] | +.0125 [-.0040, +.0311] |
| S2 - mid | -.0010 [-.0030, +.0009] | -.0045 [-.0126, +.0036] |
| C - mid | +.0054 [+.0010, +.0099] | +.0254 [+.0061, +.0479] |
| A - mid | +.0012 [-.0008, +.0029] | +.0040 [-.0055, +.0118] |
Holm-adjusted p over the four registered tests: S-C Brier .048, S-C log loss .060, S2-A Brier .082, S2-A log loss .082. By side: over S-C Brier -.0029 [-.0060, -.0000], log loss -.0142 [-.0271, -.0023]; S2-A on overs is nothing (-.0005 [-.0019, +.0007]) because the anchor already corrects the over side. Under S-C -.0032 [-.0064, +.0002]; S2-A -.0041 [-.0079, -.0002] Brier, log loss -.0161 [-.0333, +.0029]. All-legs set: S-C -.0038 [-.0067, -.0009] Brier, S2-A -.0029 [-.0052, -.0004].

## Pass-rule check (PREREG)
- S beats C with CI upper < 0 on both metrics: yes unadjusted (Holm log loss .060 misses .05).
- S2 beats A with CI upper < 0 on both: NO (log loss upper +.0006).
- S not worse than mid (point estimate <= 0): NO (+.0024 Brier, +.0125 log loss; CI includes 0, so no proof either way, but the registered rule fails).
- Betting claim (fee-adjusted return at the ask >= 0 on the S-qualified set): NO.
=> KILL / "moves toward the mid, no edge". Not promoted, nothing changed live.

## Fee-adjusted return at the ask (floor rule min(p,ask)>=.80 and ask>=.825; y - ask - .07*ask*(1-ask); 237 games)
| qualifying set | n | hit | return/contract [95% CI] |
|---|---|---|---|
| C | 1,479 | 89.8% | -2.72% [-5.32, -0.18] |
| A | 1,477 | 89.8% | -2.74% [-5.33, -0.19] |
| S | 1,528 | 90.4% | -2.07% [-4.73, +0.44] |
| S2 | 1,624 | 90.0% | -2.20% [-4.85, +0.22] |
S removes 94 legs vs C (hit 80.9%, -6.9% [-15.7, +1.1]) and adds 143 (hit 90.2%, +1.6% [-5.3, +7.4]). Neither is significant. Every ask >= .825 leg: YES n=809 -5.8% [-10.0, -2.0]; NO n=879 +0.4% [-3.5, +3.6]. So under legs are roughly fair at the ask, over legs lose; S only reshuffles which legs qualify. The over-side offset removes bad legs (consistent with the market-anchor), but the under-side upward offset adds legs priced at the mid with no demonstrated edge.

## By band (set P and below; hit vs mean C; S shifts)
Over: C .73/.78/.82/.88/.925/.987 vs hit .64/.69/.76/.82/.86/.91 in bands .70-.75 ... .95+ (n 188/177/209/241/357/137): over-confident in every band, return -5% to -7% at the ask. Under: hit .81/.87/.89/.94/.94/.935 vs C .73/.78/.82/.88/.925/.987 (n 215/198/196/265/231/62): underconfident through .90, then over-confident at .95+ (93.5% vs 98.7%, n 62, 39 games), where S pushes p up to .992 and would be wrong. This is a reason a single scalar under offset is the wrong form; a band-aware one is not tested here (would be a new prereg).

## Verdict
Kill. Confidence: moderate that the over-side offset only re-centres on the mid; low overall because of the six-day window; unknown whether the under-side lean persists (Scout #270 says the over lean vs close has already decayed). Only the S-C comparison is significant, and only against the weakest baseline. Against the live anchor and against the mid there is no demonstrated gain, and S does not make money at the ask. Optional forward re-check of S2 (NO-side only) on Dec 10-22 legs once more games accumulate; it needs its own prereg and the MR-4 sealed shadow stays unopened.
Files: PREREG.md, fetch_dec9.py (read-only public GET for Dec 9-10 results), score.py, results.json, results_dec9_fetch.json.
