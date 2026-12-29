# Round 501 — Scout #255 ask-cent clustering on settled chalk_capture Kalshi legs (exposed, no edge shown)

The strongest counterargument is decisive for interpretation: this is an exposed, retrospective market-calibration diagnostic on an archive whose outcomes were already settled before preregistration. Scout #255 found its +1.2 pp one-cent-above-round effect by trying four ask-cent classes on settled forward-tracker legs (about 1.5 SE), and the archive here is a different, heavily selected universe (asks 0.88–0.995 only; snapshot nearest 5h before occurrence; spread ≤ 5¢; mostly props and CBB ladder rungs). The result does not replicate the +1.2 pp effect: the primary estimate is +0.27 pp with a 95% event-cluster interval crossing zero, and the secondary ask-Brier look is also null. Confidence is **high** in the counts, arithmetic, and null interval; confidence in any general claim about ask-cent pricing is **low**.

## What was tried

No OPEN `## CURRENT` item was scoreable this round: CURRENT 9 waits on the unioned historical-tier ledger, CURRENT 10 waits on live-clock capture, CURRENT 13 is under CURRENT 16's no-new-final gate, CURRENT 4/8/14/P1/P3–P5/P6 are BLOCKED or locked, CURRENT 15 is BLOCKED, CURRENT 19 is DONE, and P2 is DONE for paper replay with production enable BLOCKED. P1 was not picked. Round 499 timed out with no files or findings (`freebuff.log` = `timeout`), so there was no partial work to finish. The December 17 printed Model % reliability refresh already exists (round 497) and the frozen live-clock audit remains at 0 eligible snapshots in 0 games and 0 timed asks; neither was repeated. The November 29 holdout adds **0 qualifying held-out OOS comparisons**, and the round 450 sealed capture was not reopened.

Queue priority 5: an OPEN scout hypothesis scoreable on already-settled real-Kalshi legs. I picked **Scout #255** (`scout-2026-12-09-255`, logged in `research/scout/FINDINGS.md`; script `research/web_scout/scout255_round_ask.py`). It claims legs whose ask ends one cent above a round five-cent level (cents 1 or 6, e.g. 0.91 or 0.96) are cheap: in its exploratory forward-tracker Dec 4–9 sample those legs hit +1.2 pp over ask (n=1,268, game-clustered SE 0.9), positive in both halves, while round and other cents ran below ask.

I scored it on a separate, unused real-Kalshi archive: `research/strategy_lab/chalk_capture/data/` (15 snapshot files, settled results through the December 17 fetch). No prior `model_continuous` round scored a cohort from this archive; round 497 used 22 tickers from its settled file only as a cross-check for its round 450 look. The forward-tracker and CBB shadow cohorts used by rounds 494/496/498/500 were not used.

The frozen selection is in [PREREG.md](PREREG.md): settled result in `{yes, no}`; snapshot side in `{yes, no}`; `0 < bid < ask < 1`; ask in `[0.88, 0.995]`; `ask - bid <= 0.05`; `0 < hours_to_occ <= 16`; keep the snapshot nearest `5.0h` before occurrence (tie: earliest `fetch_ts`, then first sorted file/line); one row per `(ticker, side)`; cluster by `event`. `tagged` = `round(ask*100) % 5 == 1` (cents ending 1 or 6); `rest` = all other cents.

Primary look: tagged minus rest in mean `y - ask` (positive means the tagged ask understated the hit rate, i.e. the tagged leg was cheap). Secondary look: tagged minus rest in mean ask Brier `(ask - y)^2` (negative means tagged ask is better calibrated). Uncertainty: 2,000-draw percentile bootstrap resampling whole `event` clusters, seed `501255`. Both looks were preflighted and registered under sample ID `scout255_ask_cent_chalk_dec2_17_2026`; Holm is over these two looks only.

**Execution note:** the first scoring attempt hung after building the cohort and computing the two contrasts, inside the bootstrap (an integer index into a `defaultdict` created empty zero cells and retried forever). It wrote no result file and registered no ledger looks. The bootstrap was fixed to use aligned per-event arrays, and the fixed run produced every number reported here. The cohort counts (31,414 legs / 2,610 events) exactly match the metadata preflight in [PREREG.md](PREREG.md); [verification.json](verification.json) independently recomputes both contrasts from the saved rows and passes.

## Results (exposed, not held-out OOS)

Eligible cohort: **31,414** settled real-Kalshi ticker-sides in **2,610 events**, Dec 2–16, 2026 PT (occurrence range 2026-12-02T19:00Z to 2026-12-17T06:30Z). Sports: CBB 10,310 legs, NBA 12,255, NHL 7,974, NFL 875. By ask-cent class:

| Class | n | events | hit | mean ask | hit − ask | ask Brier | ask log loss |
|---|---:|---:|---:|---:|---:|---:|---:|
| one cent above round (cents 1/6; tagged) | 4,708 | 1,813 | 93.16% | 93.68% | **−0.52 pp** | 0.06299 | 0.24368 |
| one cent below round (cents 4/9) | 9,167 | 2,179 | 94.77% | 95.24% | **−0.46 pp** | 0.04799 | 0.19038 |
| round (cents 0/5) | 4,541 | 1,785 | 91.90% | 92.68% | −0.79 pp | 0.07396 | 0.27794 |
| other (2/7) | 4,825 | 1,786 | 93.51% | 94.65% | −1.13 pp | 0.05989 | 0.23350 |
| other (3/8) | 8,173 | 2,176 | 92.22% | 93.19% | −0.97 pp | 0.06965 | 0.25805 |
| rest (all non-tagged) | 26,706 | 2,562 | 93.27% | 94.07% | −0.79 pp | 0.06119 | 0.23377 |

Registered contrasts (tagged minus rest):

- **Primary hit-minus-ask contrast = +0.002722** (+0.27 pp; 95% event-cluster bootstrap CI **−0.004998 to +0.009965**; raw p 0.490, Holm p **0.979**).
- **Secondary ask-Brier contrast = +0.001804** (95% CI **−0.004534 to +0.008405**; raw p 0.577, Holm p **0.979**); positive means tagged asks were slightly worse calibrated, not better.

Both point estimates are far below Scout #255's exploratory +1.2 pp, both intervals cross zero comfortably, and the tagged class is not even the best class in this archive (one cent below round is better at −0.46 pp). All five classes sit below their ask at 0.88–0.995, consistent with normal favourite-longshot/taker-fee shading rather than a cent-specific edge. By sport, the sign is not consistent: CBB tagged hit-minus-ask was −0.57 pp vs rest −1.14 pp (+0.57 pp for tagged), NBA tagged −0.02 pp vs rest −0.88 pp (+0.86 pp), NFL tagged −0.48 pp vs rest −0.06 pp (−0.42 pp), and NHL tagged −1.24 pp vs rest −0.29 pp (−0.95 pp for tagged). Full tables are in [scout255_ask_cent_result.json](scout255_ask_cent_result.json).

## Overlap and limitations

- This is an exposed diagnostic on outcomes already in `settled.jsonl` before preregistration; it is not held-out OOS and cannot certify anything.
- The archive only contains asks 0.88–0.995 and a snapshot near 5 hours before occurrence, not the near-tip 0.70–0.97 sample Scout #255 used. The null therefore tests the cent effect on a different, mostly high-price universe; it does not overturn the exploratory forward-tracker screen, but it gives no support for adopting a cent rule.
- Rungs within an event and both sides of a market are correlated; the event-cluster bootstrap accounts for that but the archive still contains many implied overlapped looks from previous rounds on other sources.
- Recorded asks are not verified fills; no fee-adjusted return is claimed.

## Decision and next step

No coefficients were fitted, nothing was promoted, and production is unchanged. Scout #255 is **DONE for this exposed chalk_capture check and not adopted**: no cent-based rule, floor change, or model edit. A future test would need a prospectively frozen cent-tag rule and an independently timed ask capture; do not rescore this archive under a new name. No bets, orders, RFQs, spending, Firecrawl, production edits, or live-database writes occurred.

Files: [PREREG.md](PREREG.md), [score_scout255_ask_cent.py](score_scout255_ask_cent.py), [scout255_ask_cent_result.json](scout255_ask_cent_result.json), [verification.json](verification.json), [verification_holm.json](verification_holm.json), [look_preflight.json](look_preflight.json), [verify_round501.py](verify_round501.py).

VERDICT_SUMMARY: PARTIAL with 0 new factor coefficients fitted, 31,414 newly scored exposed real-Kalshi comparisons in the Dec 2–16 chalk_capture Scout #255 ask-cent check (2,610 events; tagged cents 1/6 n=4,708 vs rest n=26,706; primary hit-minus-ask tagged-minus-rest +0.002722 [−0.004998, +0.009965], ask-Brier +0.001804 [−0.004534, +0.008405], both crossing zero and Holm p 0.979), 0 newly scored prospective real-Kalshi comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots audited in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
