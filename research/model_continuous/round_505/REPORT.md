# Round 505 — Scout #395 Kalshi NBA alt-rung sigma: KXNBASPREAD vs KXNBATOTAL on settled Dec 2–17, 2026 PT chalk_capture legs (exposed)

The strongest counterargument is decisive for interpretation: this is an exposed diagnostic on already-opened outcomes, not held-out OOS. Of the 3,256 matched ticker-sides, 3,160 (97.1%) were already scored for Scout #255's ask-cent question in round 501 (Dec 2–16 archive); only the new Dec 17 snapshot file adds 96 legs. Scout #395 itself looked at one Dec 17 live snapshot (3 near-tip + overnight games, 142 spread legs) and is exploratory. The chalk capture only records ask 0.88–0.995, so Scout's 0.70–0.88 band is not covered and the registered test band (ask 0.88–0.93) is a narrower, higher-confidence slice where any sigma mispricing is smaller in probability points. Reference lines are ESPN closing spread/total, not the live Kalshi main line. Confidence is **high** in the counts, arithmetic, and near-zero contrasts; confidence in any general claim about Kalshi NBA spread-vs-total pricing is **low**.

## What was tried

No OPEN `## CURRENT` item was scoreable with new data this round: CURRENT 9 waits on the unioned historical-tier ledger, CURRENT 10 waits on live-clock capture, CURRENT 13 is under CURRENT 16's no-new-final gate, CURRENT 4/8/14/P1/P3–P5/P6 are BLOCKED or locked, CURRENT 15 is BLOCKED, CURRENT 19 is DONE, and P2 is DONE for paper replay with production enable BLOCKED. P1 was not picked. Round 505 had no partial work to finish, and rounds 501–504 are complete.

`research/forward_tracker/results.jsonl` is stale (last settlement fetched Dec 19 02:04 PT); after excluding ticker-sides scored in rounds 494/496/498/500/502/503 only 2 Dec 18 NCAAB near-tip legs and 3 Dec 18 NBA legs remain, so it gives no scoreable cohort.

Queue priority 5: an OPEN scout hypothesis scoreable on already-settled real-Kalshi legs. I picked **Scout #395** (`scout-2026-12-17-395`, in `research/scout/FINDINGS.md` #395; script `research/web_scout/scout395_kalshi_nba_rungs_snapshot.py`), the newest untested price-side scout item. Claim: KXNBASPREAD implied sigma falls with |spread| at about one third the empirical slope, so KXNBASPREAD 0.70–0.93 legs are rich at mid while KXNBATOTAL is near fair; small-spread spread legs are richer than large-spread ones; rule to prefer KXNBATOTAL when |spread| < 9.

Cohort (frozen in [PREREG.md](PREREG.md)): `research/strategy_lab/chalk_capture/data/snap_*.jsonl.gz` (16 snapshots, Dec 2–17) joined to `settled.jsonl`; `sport=NBA`, `mtype` in `{SPREAD, TOTAL}`, `0 < bid < ask < 1`, ask in `[0.88, 0.995]`, `spread <= 0.05`, `0 < hours_to_occ <= 16`, nearest snapshot to 5.0h before occurrence per `(ticker, side)`, event matched to ESPN `data/raw/nba_v2/summary/*.json` closing spread/total by PT date (or +1d) and team codes. Result: **3,256 settled real-Kalshi legs in 76 games** across 14 PT dates (Dec 2–17); all 178 events matched, 0 unmatched. Registered band ask `[0.88, 0.93]`: **1,520 legs** = 683 SPREAD (76 games) + 837 TOTAL (76 games); SPREAD split 530 small-|spread| (<9, 59 games) vs 153 large-|spread| (>=9, 17 games). Overlap with round 501 rows = **3,160 of 3,256**.

## Results (exposed, real Kalshi quotes vs settlement)

Registered look 1 — SPREAD minus TOTAL, mean `(y − mid)`, ask 0.88–0.93:

- **−0.009764** (−0.98 pp), n=**683** vs **837**, 76 vs 76 games; 95% game-cluster bootstrap CI **[−0.055875, +0.034952]**; raw p 0.669, Holm p **1.000**.
- Direction matches Scout #395 (spread legs beat the mid by less than total legs), but the interval is wide and crosses zero; not significant.
- Descriptive SPREAD band: hit **89.75%**, mean ask **90.43%**, mean mid **89.67%**; hit−mid **+0.08 pp**, hit−ask **−0.68 pp**, hit−ask−fee **−1.29 pp**; Brier ask 0.092059, mid 0.091940; log loss ask 0.331163, mid 0.330361.
- Descriptive TOTAL band: hit **90.56%**, mean ask **90.48%**, mean mid **89.51%**; hit−mid **+1.06 pp**, hit−ask **+0.08 pp**, hit−ask−fee **−0.52 pp**; Brier ask 0.084993, mid 0.085148; log loss ask 0.309571, mid 0.310655.

Registered look 2 — within SPREAD, small-|spread| (<9) minus large-|spread| (>=9), mean `(y − mid)`, ask 0.88–0.93:

- **−0.023356** (−2.34 pp), n=**530** (59 games) vs **153** (17 games); 95% CI **[−0.101461, +0.063879]**; raw p 0.600, Holm p **1.000**.
- Direction matches Scout #394/#395 (small-spread spread legs beat the mid less), but the interval is wide and crosses zero; not significant.
- Descriptive small: hit **89.25%**, mean mid **89.69%**, hit−mid **−0.44 pp**, hit−ask−fee **−1.81 pp**. Large: hit **91.50%**, mean mid **89.61%**, hit−mid **+1.89 pp**, hit−ask−fee **+0.54 pp**.

Descriptive (all matched legs, ask 0.88–0.995): hit **93.06%**, mean ask **93.67%**, mean mid **92.80%**, hit−mid **+0.26 pp**, hit−ask **−0.61 pp**, hit−ask−fee **−1.01 pp**; Brier ask 0.063690, mid 0.063599. SPREAD by |closing spread| across all ask bands: <4.5 n=772 hit−mid **−1.73 pp** / hit−ask−fee **−2.87 pp**; 4.5–8.5 n=571 **+0.85 pp** / **−0.34 pp**; >=9 n=372 **+2.77 pp** / **+1.57 pp**. That monotonic pattern is consistent with Scout #394/#395's direction, but it is descriptive and not a registered contrast.

## What this means

- No new factor coefficient fitted; **0 newly scored prospective real-Kalshi comparisons**, **0 qualifying November 29 held-out OOS comparisons**, **exposed_n = 3,256** (1,520 in the registered band).
- Point estimates go in Scout #395's predicted direction (spread worse than total; small-spread spread legs worse than large-spread), and the descriptive monotonic pattern by |spread| is consistent with #394. But both registered intervals are wide and cross zero (Holm p 1.000), the band is narrower than Scout's 0.70–0.93, the reference spread is ESPN close, and 97% of outcomes were already exposed in round 501. This does not replicate or refute #395 at adoptable precision.
- Spread legs lag the ask after fee in the 0.88–0.93 band (−1.29 pp) while total legs lag less (−0.52 pp), and small-spread spread legs lag −1.81 pp vs +0.54 pp for large-spread — normal favourite shading plus a possible small sigma effect, not an edge.
- **Nothing was promoted; production, blends, floors and models are unchanged.**

## Assigned checks this date

- Reliability refresh already written this date: `research/model_continuous/reliability_2026-11-29/2026-12-18_REFRESH.md` (round 503); not repeated.
- Frozen live-clock paper test: still WAITING at 0 eligible snapshots in 0 games and 0 timed asks; source scan not repeated.
- November 29 holdout: 0 qualifying held-out OOS; round 450 CBB capture not opened or re-scored.
- No Firecrawl use, no bets/orders/RFQs, no live-DB writes, no production changes.

## Next step

Do not rescore this cohort or its Dec 2–16 overlap. To test Scout #395 at its stated 0.70–0.93 band, collect a prospectively frozen multi-date Kalshi NBA spread/total capture that records the full ladder including 0.70–0.88, the live Kalshi main line at quote time, and at least 50 post-freeze games, then score the same two contrasts with all overlapping looks accounted for. A useful separate check is whether the descriptive |spread| gradient (<4.5: −1.73 pp, >=9: +2.77 pp) replicates on fresh Dec 18+ Kalshi NBA spread rungs once the chalk capture and forward tracker settle them.

Files: [PREREG.md](PREREG.md), [preflight_look_capacity.py](preflight_look_capacity.py), [score_scout395_nba_sigma.py](score_scout395_nba_sigma.py), [scout395_nba_sigma_result.json](scout395_nba_sigma_result.json), [look_preflight.json](look_preflight.json), [verify_round505.py](verify_round505.py), [verification.json](verification.json).

VERDICT_SUMMARY: PARTIAL with 0 new factor coefficients fitted, 3,256 newly scored exposed real-Kalshi NBA spread/total chalk-leg comparisons in the Dec 2–17, 2026 PT Scout #395 sigma check (76 games; 1,520 in the registered ask 0.88–0.93 band; SPREAD minus TOTAL hit−mid −0.009764 [−0.055875, +0.034952], Holm p 1.000; small-spread minus large-spread SPREAD −0.023356 [−0.101461, +0.063879], Holm p 1.000; 3,160/3,256 legs overlap round 501 exposed outcomes), 0 newly scored prospective real-Kalshi comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots audited in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
