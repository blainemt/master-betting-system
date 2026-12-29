# Round 506 — Scout #380 Kalshi NFL alt-total rungs: low-total deep unders on settled Dec 3–17, 2026 PT chalk_capture legs (exposed, no edge shown)

The strongest counterargument is decisive for interpretation: this is an exposed diagnostic on already-opened outcomes, not held-out OOS. Of the 349 matched ticker-sides, **343 (98.3%) were already scored** for Scout #255's ask-cent question in round 501, and all 29 games settled Dec 3–17, before this preregistration. Only **29 games** are available, below Scout #380's own 40+ game test bar, and the blocked slice has only **27 legs in 5 games across 3 dates**, so the interval is very wide. The chalk capture only records ask 0.88–0.995, so the lower 0.70–0.88 part of Scout's band is not covered; the covered slice is higher-confidence legs where any mispricing is smaller in probability points. The Kalshi median is derived from the chalk-band ladder mids, not from the full open ladder at quote time. Confidence is **high** in the counts, arithmetic and null secondary contrast; confidence in any general claim about Kalshi NFL total-rung pricing is **low**.

## What was tried

No OPEN `## CURRENT` item was scoreable with new data this round: CURRENT 9 waits on the unioned historical-tier ledger, CURRENT 10 waits on live-clock capture, CURRENT 13 is under CURRENT 16's no-new-final gate, CURRENT 4/8/14/P1/P3–P5/P6 are BLOCKED or locked, CURRENT 15 is BLOCKED, CURRENT 19 is DONE, and P2 is DONE for paper replay with production enable BLOCKED. P1 was not picked. Round 506 had no partial work to finish, and rounds 502–505 are complete. The December 18 printed Model % reliability refresh already exists (round 503); the frozen live-clock audit stays at 0 eligible snapshots in 0 games and 0 timed asks; the November 29 holdout adds **0 qualifying held-out OOS comparisons**; the round 450 sealed CBB capture was not reopened.

Queue priority 5: an OPEN scout hypothesis scoreable on already-settled real-Kalshi legs. I picked **Scout #380** (`scout-2026-12-16-380`, in `research/scout/FINDINGS.md` #380; snapshot file `research/web_scout/scout380_kalshi_nfl_total_rungs_snapshot.txt`). Its claim: Kalshi KXNFLTOTAL ladders look symmetric, so low-total deep unders are rich (single Dec 16 snapshot: ≤41 median under legs −0.025 at mid / −0.047 at ask+fee; high-total deep overs closest to fair). Its rule: block NFL alt-unders with cushion >= 7 when the Kalshi median total <= 41 unless empirical p >= ask + fee. Its stated test/kill: grade logged rung asks over 40+ games; kill the block if low-total deep unders hit >= ask + fee. It was not scored in `IDEA_QUEUE.md` or by any prior `model_continuous` round.

Cohort frozen in [PREREG.md](PREREG.md): `research/strategy_lab/chalk_capture/data/snap_*.jsonl.gz` (16 snapshots, Dec 2–17) and `settled.jsonl`; `sport=NFL`, `mtype=TOTAL`, settled ticker, `0 < bid < ask < 1`, ask in `[0.88, 0.995]`, `spread <= 0.05`, `0 < hours_to_occ <= 16`, nearest snapshot to 5.0h before occurrence per `(ticker, side)`, cluster by event. Per-game Kalshi median `M` from the chalk-band ladder mids; `low = M <= 41`, `deep = |strike − M| >= 7`, `fee = 0.07 * ask * (1 − ask)`. (A metadata-only pre-write count correction is recorded in PREREG: the quick count of 362 legs / 36 blocked legs did not apply the `spread <= 0.05` and `0 < bid < ask < 1` filters; the frozen selection gives 349 legs / 27 blocked legs. No outcome direction was opened before the correction.)

Result: **349 settled real-Kalshi legs in 29 games** across 6 PT dates (Dec 3, 6, 7, 10, 13, 17). Deep under 129 legs (low-total 27, other 102), deep over 140 (low-total 24, other 116), shallow under 42, shallow over 38. Overlap with round 501 rows = **343 of 349**.

## Results (exposed, real Kalshi quotes vs settlement)

Registered look 1 — low-total (median <= 41) deep-under legs, mean `y − ask − fee` (Scout's kill criterion: kill the block if >= 0):

- **−0.056023** (−5.60 pp), n=**27** legs in **5** games / 3 dates; 95% game-cluster bootstrap CI **[−0.365742, +0.062002]**; raw p 0.352, Holm p **0.704**.
- Hit **88.89%**, mean ask **94.11%**, mean mid **93.57%**; hit−mid −4.69 pp, hit−ask −5.22 pp, hit−ask−fee **−5.60 pp**; Brier ask 0.097189, mid 0.096723; log loss ask 0.334642, mid 0.332467.
- The point estimate is negative, in Scout's direction (legs hit below ask + fee), so the literal kill test (hit >= ask + fee) is not met at the point estimate. But the interval is huge and crosses zero, so the block is not shown either.

Registered look 2 — all deep legs (cushion >= 7), deep under minus deep over, mean `y − mid`:

- **−0.002266** (−0.23 pp), n=**129** under vs **140** over, 29 games each; 95% CI **[−0.106271, +0.095350]**; raw p 0.964, Holm p **0.964**.
- Deep under: hit **92.25%**, mean ask 93.06%, mean mid 92.45%, hit−mid **−0.20 pp**, hit−ask−fee **−1.26 pp**; Brier ask 0.069367, mid 0.069404. Deep over: hit **92.86%**, mean ask 93.45%, mean mid 92.83%, hit−mid **+0.03 pp**, hit−ask−fee **−1.01 pp**; Brier ask 0.064012, mid 0.064074.
- The claimed over/under asymmetry does not appear in the chalk band: the contrast is essentially zero.

Descriptive (not additional registered looks):

- All 349 legs: hit **91.98%**, mean ask **93.23%**, mean mid **92.60%**; hit−mid **−0.62 pp**, hit−ask **−1.25 pp**, hit−ask−fee **−1.68 pp**; Brier ask 0.073307, mid 0.073347; log loss ask 0.275986, mid 0.275864.
- Low-total deep legs on **both** sides underperformed in this cohort: low-total deep under n=27 hit **88.89%** vs mean mid 93.57% (hit−ask−fee −5.60 pp) and low-total deep over n=24 hit **87.50%** vs mean ask 93.21%, mean mid 92.50%, hit−ask−fee **−6.14 pp**. So the low-total signal here is not under-specific; it is low-sample noise on 5 games (and not a registered contrast).
- Other cells: other-total deep under n=102 hit 93.14%, hit−ask−fee −0.11 pp; other-total deep over n=116 hit 93.97%, hit−ask−fee +0.05 pp. Both near ask+fee.
- By ask band: `[0.88,0.93)` n=182, hit 90.11%, hit−ask−fee −0.98 pp; `[0.93,0.95)` n=98, hit 92.86%, −1.64 pp; `[0.95,0.995]` n=134, hit 94.78%, −2.19 pp. Full tables are in [scout380_nfl_total_result.json](scout380_nfl_total_result.json) under `descriptive.by_ask_band`, `by_date`, and `by_low_and_side_and_deep`.

## What this means

- No new factor coefficient fitted; **0 newly scored prospective real-Kalshi comparisons**, **0 qualifying November 29 held-out OOS comparisons**, **exposed_n = 349** (27 in the registered blocked slice).
- Look 2 is a clean null: at the chalk band on 29 settled NFL games, deep under and deep over legs beat the Kalshi mid by the same amount (difference −0.23 pp, CI ±10 pp). Look 1 points in Scout's direction but has 27 legs in 5 games and a CI spanning −36.6 pp to +6.2 pp, so it neither confirms nor kills the block at the 40+ game bar Scout set.
- The low-total deep-under deficit is matched by a low-total deep-over deficit (−5.6 pp vs −6.1 pp), which suggests either 5-game noise or a low-total chalk-band rung effect on both sides, not the under-only skew Scout claimed. This is descriptive only.
- **Nothing was promoted; production, blends, floors and models are unchanged.**

## Next step

Do not rescore this cohort or its Dec 2–16 overlap. To test Scout #380 at its 0.70–0.93 band and 40+ game bar, collect a prospectively frozen multi-slate Kalshi NFL total-rung capture at a fixed lead time that records the full ladder including 0.70–0.88, the live Kalshi main line at quote time, and at least 40 post-freeze games, then score the same two contrasts with all overlapping looks accounted for. A useful separate question is whether high chalk-band (0.88–0.995) low-total deep rungs on both sides are rich on fresh Dec 18+ Kalshi NFL total legs once the chalk capture settles them; this round's 27+24 leg sample is too small to answer it.

Files: [PREREG.md](PREREG.md), [preflight_look_capacity.py](preflight_look_capacity.py), [score_scout380_nfl_total.py](score_scout380_nfl_total.py), [scout380_nfl_total_result.json](scout380_nfl_total_result.json), [look_preflight.json](look_preflight.json), [verify_round506.py](verify_round506.py), [verification.json](verification.json), [score.out](score.out).

VERDICT_SUMMARY: PARTIAL with 0 new factor coefficients fitted, 349 newly scored exposed real-Kalshi NFL KXNFLTOTAL chalk-leg comparisons in the Dec 3–17, 2026 PT Scout #380 low-total deep-under check (29 games; blocked low-total deep-under slice n=27/5 games hit−ask−fee −0.056023 [−0.365742, +0.062002], Holm p 0.704, Scout's 40+ game kill bar not met; deep-under minus deep-over hit−mid −0.002266 [−0.106271, +0.095350], Holm p 0.964; 343/349 legs overlap round 501 exposed outcomes), 0 newly scored prospective real-Kalshi comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots audited in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
