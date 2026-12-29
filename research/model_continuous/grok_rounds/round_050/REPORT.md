# Round 050 report (paper only)
Prereg e062bbd68 (committed before any round 050 build or scoring). Eighth round under EXPONENTIAL_LOOP.md. Exposed slates Oct 22 – Dec 14 only. Nothing on Dec 15 or later was scored, and no frozen rule was scored or created. No live quote, preview or order. No messages.

VERDICT_SUMMARY: Nothing is SUPPORTED.
- Outcome check: second-half hit dates lean toward lower-scoring slates (Spearman slate goals vs per-date R: −0.33 at 100x, −0.25 at 50x). The lowest-scoring half of dates returns 6.94 at 100x vs 2.11 for the highest. But the single lowest-scoring date (Nov 30, 4.83 goals) had 0 hits, and Dec 5 (6.67 goals) was a big hit date. So it is a loose tilt, not a rule.
- Random 20-draw cap: with random caps the upper bands keep most of their lift. 3-game 500x averages 5.69 (range 1.48–8.87; 20/20 caps above 1). 4-game 1000x averages 2.84 (0.00–8.96; 12/20). Round 049's "few-night effect" under the first-20 cap was partly caused by which draws the cap kept.
- 2-game 50x on 6+ game slates, second half, fresh seeds: 2.60 [1.03, 4.37] ANCH10, 2.55 [0.81, 4.51] ANCH10H. Hits on 11 of 14 dates, top date 32%, without top 2 dates 1.53 / 1.34, all seeds above 1. INCONCLUSIVE because the ANCH10H CI includes 1. It is the most spread-out cell so far.
- 2-game vs 3-game at 100x, first half: +$0.34 [+0.00, +1.03], but only 2 vs 0 hits, all on one date. The contrast is uninformative; the first half has almost no hits.
- Forward check: no full placement-time NHL prop ask capture for Dec 15+ was found outside the protected databases. Partial Dec 15 quotes exist only for legs on tracked combo tickets. A frozen-rule proposal for 2-game 50x on 6+ game slates is written (FREEZE_PROPOSAL_G2_50_6PLUS.md), not frozen and not scored.

## Design notes
T1 reused round 048 ANCH10 tickets. T2 and T4 reused round 049 tickets. T3 used fresh seeds 50 + 5001–5005. ANCH10 and ANCH10H as in rounds 048–049. About 15 cells were scored, on slates already scored many hundreds of times.

## T1 — L07 second-half hit dates vs slate goals (outcome check only)
Second-half 6+ game dates by mean slate goals (2-game, ANCH10):
| date | slate goals | games | 100x hits | 100x R | 50x hits | 50x R |
|---|---|---|---|---|---|---|
| Nov 30 | 4.83 | 6 | 0 | 0.00 | 0 | 0.00 |
| Nov 23 | 5.00 | 7 | 12 | 16.36 | 32 | 8.39 |
| Nov 28 | 5.54 | 13 | 4 | 3.37 | 12 | 2.84 |
| Dec 12 | 5.85 | 13 | 38 | 17.68 | 44 | 9.10 |
| Dec 3 | 6.17 | 12 | 0 | 0.00 | 1 | 0.25 |
| Dec 10 | 6.18 | 11 | 0 | 0.00 | 0 | 0.00 |
| Nov 25 | 6.21 | 14 | 0 | 0.00 | 4 | 1.12 |
| Nov 27 | 6.33 | 15 | 0 | 0.00 | 2 | 0.67 |
| Nov 19 | 6.33 | 12 | 0 | 0.00 | 3 | 0.62 |
| Dec 6 | 6.33 | 6 | 6 | 2.48 | 11 | 2.27 |
| Dec 1 | 6.56 | 9 | 0 | 0.00 | 8 | 1.73 |
| Dec 5 | 6.67 | 12 | 14 | 14.96 | 23 | 4.74 |
| Dec 8 | 7.90 | 10 | 0 | 0.00 | 0 | 0.00 |
| Nov 21 | 8.00 | 14 | 0 | 0.00 | 0 | 0.00 |
- 100x: Spearman −0.33. Lowest-scoring half of dates R_adj 6.94 [0.49, 13.71]; highest-scoring half 2.11 [0.00, 5.92].
- 50x: Spearman −0.25. Lowest half 3.33 [0.60, 6.33]; highest half 1.56 [0.38, 2.90].
Reading: the lift leans toward lower-scoring slates, which fits the quiet-night concentration mechanism (L06). It is not clean: Nov 30 was the lowest-scoring date and had no hits, and Dec 5 hit at above-average scoring. This is an outcome check, not a pregame signal (L09 stays parked).

## T2 — L08 random 20-draw cap per date, second half
| cell | uncapped R_adj | random-cap mean | range | caps > 1 | mean hits per cap |
|---|---|---|---|---|---|
| 3-game 500x ANCH10 | 6.07 [0.65, 13.34] | 5.69 | 1.48–8.87 | 20/20 | 3.9 |
| 3-game 500x ANCH10H | 4.59 [0.50, 10.20] | 5.09 | 0.00–10.32 | 19/20 | 3.5 |
| 4-game 1000x ANCH10 | 3.28 [0.00, 7.46] | 2.84 | 0.00–8.96 | 12/20 | 0.9 |
| 4-game 1000x ANCH10H | 5.36 [0.00, 15.20] | 5.67 | 0.00–14.94 | 18/20 | 1.9 |
Correction to round 049: with random caps, 500x stays above 1 in nearly every cap, so its upper-band point estimate is not simply a few-night effect caused by date weighting. Round 049's first-20 cap dropped hits because the winning draws tended to come later in a date's draw sequence, which is a cap artifact. 1000x is still fragile: only 0.9 hits per cap on average, and 8 of 20 caps at or below 1. All uncapped CIs include 1.

## T3 — L07 2-game 50x on 6+ game slates, second half, fresh seeds
| markup | R_adj | hits / hit dates | build | LOSO min | top date | without top 2 | seeds | first half | weeks (Nov 16 / 23 / 30 / Dec 7) |
|---|---|---|---|---|---|---|---|---|---|
| ANCH10 | 2.60 [1.03, 4.37] | 150 / 11 of 14 | 72% | 1.93 | Dec 12, 32% | 1.53 [0.61, 2.63] | 2.26–2.72 | 0.31 | 0.24, 4.33, 1.77, 3.60 |
| ANCH10H | 2.55 [0.81, 4.51] | 129 / 9 | 60% | 1.73 | 39% | 1.34 [0.37, 2.62] | 2.04–2.50 | 0.24 | 0.00, 3.56, 2.11, 3.83 |
Call: INCONCLUSIVE. The ANCH10 CI is just above 1, but the adverse ANCH10H CI includes 1, and the without-top-2 CIs include 1. It passes the spread checks (top date 32%, hits on 11 dates) better than any earlier cell. It is still second-half only (first half about 0.3).

## T4 — L06 2-game vs 3-game at 100x, first half (contrast)
| markup | 2g − 3g | hits 2g/3g | R_adj 2g | R_adj 3g |
|---|---|---|---|---|
| ANCH10 | +0.34 [+0.00, +1.03] | 2 / 0 | 0.26 [0.00, 1.02] | 0.04 [0.00, 0.11] |
| ANCH10H | −0.05 [−0.16, +0.00] | 0 / 1 | 0.00 | 0.11 |
| ZERO | +0.06 [−0.00, +0.18] | 3 / 2 | 0.21 | 0.14 |
Call: INCONCLUSIVE. The first half has 0–3 hits per arm, so it can't say whether the second-half 2-game lead at 100x (+1.86 [−0.02, +4.36], round 049) is period-specific.

## T5 — forward-looking check (no scoring)
Placement-time NHL prop asks for Dec 15 onward, outside the protected databases:
- Quote-time log (research/model_continuous/quote_time_log/log, 312 snapshots): NHL points rows stop after the Dec 13 slate. There are no snapshots at all for Dec 15. The 3 snapshots on Dec 16 (UTC) hold NHL game, spread and total rows for Dec 16, but no NHL prop rows.
- research/live_tracker/ot736f_study/recon_legs.json: bid/ask snapshots for 46 unique Dec 15 NHL points/assists legs across 7 games. These are legs from tracked combo tickets, not a full slate.
- research/line_movement/clv/clv_ledger.csv: 47 unique Dec 15 NHL prop legs from real combo tickets, but all unmatched and with no pick_ask.
- research/reset_dec15/since_dec12.json and open_combos.json: 47 Dec 15 NHL prop markets with settled results. Their asks are post-settlement values, not placement-time asks.
- research/risk/leg_results_cache.json: Dec 15 results only.
Conclusion: results for Dec 15 exist outside the protected databases, but placement-time asks for a full Dec 15+ NHL prop slate do not. A held-out score of the proposal can't be done yet.

Frozen-rule proposal: FREEZE_PROPOSAL_G2_50_6PLUS.md. It covers 2-game 50x tier-1-first on 6+ game slates, priced with ANCH10 (ANCH10H adverse), in the 40–64x band. Pass bar: CI > 1 under both markups, without top 2 dates > 1, top date ≤ 50%, at least 10 held-out slates, scored once. It is a proposal only.

## Who missed
Most-damaging busted legs (T3 fresh seeds, main seed, ANCH10 and ANCH10H, second half):
- Dec 6 Wood 1+/2+ (SEA vs BUF, .93, 8 goals): 186
- Dec 1 Barkov 2+ (.88, 9 goals): 168
- Nov 30 Hall 2+ (.95) and Jarvis 2+ (.94), CAR vs NYR: 153, 151
- Dec 6 Barron 1+/2+ (.94, 7 goals): 153
- Dec 8 Aho 2+/3+ (.88): 147
- Dec 6 PIT–SJS: Celebrini, Karlsson and Malkin 2+/3+ (.87–.94): 146 each
- Dec 1 Evangelista 2+ (.93) and Stenberg 2+ (.95): 139, 137
- Dec 6 Caulfield 1+/2+ (.94): 137

Why: high-ask .93–.95 legs, and high-scoring games on Dec 1 and Dec 6. Nov 30 CAR–NYR took out two legs in a 5-goal game.
Pregame signal: none found yet.

## Exposure
These slates have been scored many hundreds of times. Every lift here is exposed and in-sample.

## Ledger changes
- L07 updated: 50x on 6+ game slates, second half, is the most spread-out cell (2.60 [1.03, 4.37]); hit dates lean toward lower-scoring slates.
- L08 updated: round 049's few-night reading was partly a first-20 cap artifact; random caps keep 500x above 1 in 20/20 caps, while 1000x stays fragile.
- L06 updated: the first-half contrast is uninformative (0–3 hits).
- Added L27: no full placement-time NHL prop asks for Dec 15+ outside protected databases; frozen-rule proposal written.

## Next tests (tagged)
1. L07 (50x, halves): check whether the first-half near-zero at 2-game 50x on 6+ game slates comes from first-half scoring levels or from the rich early asks (L24). Split by week inside the first half.
2. L08 (1000x): 4-game 1000x random-cap check on all dates, plus the share of hits from Dec 12.
3. L06 (concentration, outcome): per-date R_adj vs slate goals across all dates and bands, to see whether the quiet-slate tilt holds beyond the second half.
4. L27 (forward): list what a placement-time capture for future slates would need (NHL points and assists, pregame, slate-wide), without restarting anything, so a held-out score becomes possible.
