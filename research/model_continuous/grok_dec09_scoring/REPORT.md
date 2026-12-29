# Dec 9 2026 scoring (done by Grok, no Codex) — written ~9:41 PM PT

All numbers below come from files in this folder. Paper only. Forward-tracker legs are EXPOSED comparisons (selected rows, last pre-tip snapshot), not held-out OOS. I did not run `forward_tracker/grader.py` (it appends to the shared `results.jsonl`); I used my own read-only fetch of Kalshi's public market results (`dec09_results.json`, fetched 9:34 PM PT).

## 1. DEC09A (the only Dec 9 Kalshi ticket) — `dec09a_legs.json`
7-leg CBB alt-spread NO parlay, stake $1.0476, would have paid $2.11 (2.01x). **Lost: 6 of 7 legs hit, -$1.0476.** The ledger at 7:15 PM PT showed 5 legs unfinalized; all 7 are now finalized on Kalshi (public API).
| leg (all NO) | ask | model p (anchored / pre-anchor) | result |
|---|---|---|---|
| Cal State Northridge wins by 10.5+ | .85 | .862 / .866 | hit (settled value 14) |
| **Marquette wins by 49.5+** | .89 | .929 / .957 | **MISS (Marquette won by 51)** |
| BYU wins by 20.5+ | .90 | .912 / .957 | hit (13) |
| Gonzaga wins by 57.5+ | .93 | .957 / .957 | hit (33) |
| Utah wins by 31.5+ | .93 | .949 / .957 | hit (3) |
| Xavier wins by 48.5+ | .93 | .957 / .957 | hit (40) |
| Murray St. wins by 67.5+ | .94 | .957 / .957 | hit (36) |
Product of asks 0.515, product of anchored p 0.607, product of pre-anchor p 0.666. Ticket Brier: asks 0.1204, anchored p 0.1283, pre-anchor p 0.1347 (6 hits, 1 miss; one miss decides it, so this says nothing about the model by itself). The Marquette leg had the largest model-minus-ask gap on the ticket (anchored p .929 vs ask .89 = +4.0pp; the other six legs were +1.2 to +2.7pp). MR-47 (research/model_continuous/mr47_cbb_blowout_spread_no_2026-12-09/) attributes that gap mostly to the anchor's spread sd (11.17) being narrower than the Kalshi ladder's (~13.4).

## 2. Forward-tracker legs, tip date Dec 9 (PT) — `dec09_scoring_results.json`, `segments_table.md`
811 legs in the log; 773 finalized yes/no and scored (41 games), 37 unfinalized (23 SJ@LA NHL points, 14 Hawaii Hilo@Hawaii CBB) and 1 scalar void excluded. Delta = model p minus ask; negative = model better; 95% CIs are game-clustered bootstrap (2,000 draws, seed 20261203), none computed under 5 games.
- **All 773:** hit 86.0%, mean model p 85.4%, mean ask 85.6%; model-ask Brier +0.0067 [-0.0042, +0.0189], LL +0.0234 [-0.0206, +0.0675].
- **CBB total (379 legs / 39 games):** hit 85.5% vs p 84.8% vs ask 85.4%; Brier -0.0021 [-0.0123, +0.0081]. YES (216): hit 80.1% vs p 85.9% vs ask 83.9% (the over side again fell short). NO (163): hit 92.6% vs p 83.3% vs ask 87.4%.
- **CBB spread (335 / 39):** hit 87.5% vs p 86.6% vs ask 86.5%; Brier **+0.0162 [-0.0037, +0.0412]**, LL **+0.0645 [+0.0010, +0.1464]** (model worse than ask on log loss). Spread YES (72): hit 80.6% vs p 82.4% vs ask 82.9%, Brier +0.0353 [+0.0032, +0.0785] (model worse). Spread NO (263 / 38): hit 89.4% vs p 87.7% vs ask 87.5%, Brier +0.0109 [-0.0108, +0.0415].
- **CBB moneyline (23 / 23):** hit 82.6% vs p 83.4% vs ask 82.3%; Brier +0.0170 [-0.0222, +0.0686]. Too small to say anything; the Dec 3-8 alert (model worse than ask) is neither confirmed nor refuted.
- **NHL player points (36 legs / 2 games finalized; DET@NJ and TOR@DAL only):** NO 35 legs hit 80.0% vs p 83.1% vs ask 81.6%. SJ@LA legs are pending.
- **By model-p band (all sports):** .85-.90: hit 93.6% vs p 88.0% (94 legs); .90-.95: 88.9% vs p 91.9% (153); .95+: 95.2% vs p 97.6% (146). By ask band: .90-.95: hit 91.8% vs ask 92.2%; .95+: 96.0% vs ask 97.5%.
Reading: on Dec 9 the model was not better than the ask anywhere significant; spreads were mildly worse than ask (log loss CI above 0), totals were a wash, and the top reliability buckets (p >= .90) hit 1-3 points below the stated p. Dec 9 was a *good* day for the asks themselves (hit 86% vs ask 85.6%) compared to Dec 4-8 (see grok_rounds/round_001). Exposed only; nothing promoted.

## 3. Dabble slips (feed-only, NOT placed) graded from final ESPN box scores — `dabble1216_grade.json` (+1053, 1351)
Current slip 2026-12-09_dabble16_1216 (16 NHL legs): **10 hit, 6 missed.** Misses: Siegenthaler points Under 0.5 (had 2 points; this leg is likely unavailable in the app), DeBrincat points Over 0.5 (0), Heiskanen SOG Over 1.5 (1), Matthews points Over 0.5 (0), Raddysh assists Over 0.5 (0), Clarke SOG Over 1.5 (1). Hedge table (standard picks, data/dabble_payouts.json): 16 legs with 6 misses = 0.5x; if the Siegenthaler leg were void (15 legs, 5 misses) the table also gives 0.5x. The slip had 13 shielded and 2 boosted picks, so the real app payout would differ; the table value is a reference, and nothing was placed. Not-adopted 1351: 9 hit / 7 missed (table gives no payout at 7 misses); superseded 1053: 9 / 7. The replacement slip typed into chat earlier was not saved as a repo manifest, so I did not grade it.
Every hit/miss is from ESPN's final NHL box scores (events 401892891/2/3, all STATUS_FINAL).

## Not done / caveats
- The forward-tracker 6:20 AM grader was left to run on its schedule. My Dec 9 tracker numbers are an independent re-computation from the log; they will differ slightly if the grader's snapshot rule differs.
- 37 tracker legs (SJ@LA points, Hawaii Hilo) not finalized at 9:34 PM PT; re-run `fetch_results.py` then `score_dec09.py` after they finalize.
- No master.db / odds_hist.db / pm.db / snapshots.db read or written.

## Addendum ~9:58 PM PT (re-run via grok_rounds/score_day.py --date 2026-12-09)
More legs had finalized: 796 legs / 42 games scored (15 unfinalized or void). Same headline: hit 85.8%, p 85.3%, ask 85.5%, model-minus-ask Brier +0.0063. CBB lines are unchanged from section 2. NHL player-points NO now has 57 legs in 3 games: hit 78.9% vs p 83.3% vs ask 81.9% (Brier −0.0008); NHL YES 2 legs both hit. By ask band (hit vs ask): .80-.86 81.6% vs 83.0%; .86-.90 89.4% vs 87.3%; .90-.93 91.4% vs 91.1%; .93-.95 91.7% vs 93.4%; .95+ 95.5% vs 97.4%. Details: grok_rounds/daily/2026-12-09/REPORT.md. The Dabble slip grades in section 3 were already final.
