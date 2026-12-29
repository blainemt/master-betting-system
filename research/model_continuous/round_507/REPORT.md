# Round 507 — Scout #381 Kalshi NFL alt-spread rungs: favorite "wins by over 3.5+" legs on settled Dec 3–17, 2026 PT chalk_capture legs (exposed, no edge shown)

The strongest counterargument is decisive for interpretation: this is an exposed diagnostic on already-opened outcomes, not held-out OOS. Of the 516 matched ticker-sides, **506 (98.1%) were already scored** for Scout #255's ask-cent question in round 501, and all 29 games settled Dec 3–17 before this preregistration. Only **11 games across 3 dates** carry favorite "wins by over t >= 3.5" YES legs in the chalk band, far below Scout #381's own 40+ game test bar. The chalk capture only records ask 0.88–0.995, so most of Scout's 0.70–0.93 exploration band is missing and the covered slice is higher-confidence legs where any pricing error is smaller in probability points. The primary point estimate is **opposite** Scout's claim (+1.49 pp above ask + fee, not below), but its interval spans −6.7 to +6.2 pp, so it neither confirms nor kills the block. The secondary contrast also points the other way (+1.98 pp) with a very wide interval. Confidence is **high** in the counts, arithmetic and null result; confidence in any general claim about Kalshi NFL spread-rung pricing is **low**.

## What was tried

No OPEN `## CURRENT` item was scoreable with new data this round: CURRENT 9 waits on the unioned historical-tier ledger; CURRENT 10 waits on a live-clock capture (frozen audit stays at 0 eligible snapshots in 0 games and 0 timed asks); CURRENT 13 is under CURRENT 16's no-new-final gate; CURRENT 4/8/14/P1/P3–P5/P6 are BLOCKED or locked; CURRENT 15 is BLOCKED; CURRENT 19 is DONE; P2 is DONE for paper replay with production enable BLOCKED. P1 was not picked. Round 507 had no partial work to finish, and rounds 502–506 are complete. The latest printed Model % reliability refresh already exists (round 503); the frozen live-clock paper test stays WAITING; the November 29 holdout adds **0 qualifying held-out OOS comparisons**; the round 450 sealed CBB capture was not reopened. The chalk_capture archive has Dec 18 and Dec 21 snapshots, but `settled.jsonl` still ends at Dec 18 fetch (Dec 17 games), so **no new settled NFL legs exist since round 506**.

Queue priority 5: an OPEN scout hypothesis scoreable on already-settled real-Kalshi legs. I picked **Scout #381** (`scout-2026-12-16-381`, in `research/scout/FINDINGS.md` #381; snapshot file `research/web_scout/scout381_kalshi_nfl_spread_rungs_snapshot.txt`). Its claim: Kalshi KXNFLSPREAD ladders over-credit "favorite wins by over 3.5+" legs (−2.5 pp at mid, about −5c after fee in a single Dec 16 snapshot of 16 games), while near-ML favorite rungs are least overpriced. Its rule: block "fav by > t" legs with t >= 3.5 unless empirical p >= ask + fee; prefer the near-ML rung. Its stated test/kill: grade logged rung asks over 40+ games; kill the block if fav-by-3.5+ legs hit >= ask + fee. It was not scored in `IDEA_QUEUE.md` or by any prior `model_continuous` round.

Cohort frozen in [PREREG.md](PREREG.md): `research/strategy_lab/chalk_capture/data/snap_*.jsonl.gz` (17 snapshots, Dec 2–21) and `settled.jsonl`; `sport=NFL`, `mtype=SPREAD`, settled ticker, `0 < bid < ask < 1`, ask in `[0.88, 0.995]`, `spread <= 0.05`, `0 < hours_to_occ <= 16`, nearest snapshot to 5.0h before occurrence per `(ticker, side)`, cluster by event. A `side = yes` row in this band can only be the favorite team's "wins by over t" leg; `fav_by = strike`. Near-ML arm = `fav_by` in {1.5, 2.5}; far arm = `fav_by >= 3.5`.

Result: **516 settled real-Kalshi NFL SPREAD chalk legs in 29 games** across 7 PT dates (Dec 3, 5, 6, 7, 10, 12, 13, 17). `yes` 94 (far 68 in 11 games / 3 dates, near 26 in 14 games / 3 dates); `no` 422. **Disclosure:** during schema inspection before the prereg file was frozen, raw settlement labels for three events (KCLAR, PHIARI, SFLAC) were printed while checking ticker structure; no outcome aggregate, contrast or statistic was computed before freezing.

## Results (exposed, real Kalshi quotes vs settlement)

Registered look 1 — favorite "wins by over t >= 3.5" YES legs, mean `y − ask − fee` (Scout's kill criterion: kill the block if >= 0):

- **+0.014943** (+1.49 pp), n=**68** legs in **11** games / 3 dates; 95% game-cluster bootstrap CI **[−0.066770, +0.061777]**; raw p 0.720, Holm p **1.000**.
- Hit **95.59%**, mean ask **93.69%**, mean mid **93.01%**; hit−mid +2.58 pp, hit−ask +1.90 pp, hit−ask−fee **+1.49 pp**; Brier ask 0.040251, mid 0.040465; log loss ask 0.159864, mid 0.163451.
- The point estimate is **opposite** Scout's direction (legs hit above ask + fee, so the literal kill test is met at the point estimate), but the interval is huge and crosses zero. The block is not shown either way.

Registered look 2 — far (`fav_by >= 3.5`) minus near-ML (`fav_by` 1.5/2.5) YES legs, mean `y − mid`:

- **+0.019847** (+1.98 pp), n=**68** far vs **26** near (11 vs 14 games); 95% CI **[−0.111852, +0.194568]**; raw p 0.768, Holm p **1.000**.
- Near-ML: hit **92.31%**, mean ask 92.23%, mean mid 91.71%, hit−mid +0.60 pp, hit−ask−fee **−0.42 pp**; Brier ask 0.067546, mid 0.067616. Far numbers above. The claimed near-ML advantage does not appear in this cohort; if anything the far legs beat the mid slightly more.

Descriptive (not additional registered looks):

- All 516 legs: hit **94.19%**, mean ask **93.28%**, mean mid **92.67%**; hit−mid **+1.52 pp**, hit−ask +0.90 pp, hit−ask−fee **+0.47 pp**; Brier ask 0.054447, mid 0.054662; log loss ask 0.219650, mid 0.220422. `no`-side 422 legs have hit−mid +1.24 pp (all − ask − fee −0.25 pp).
- Far slice by strike: `3.5–6.5` n=39/11 games hit 94.87%, hit−ask−fee **+1.18 pp**; `>=7` n=29/9 games hit 96.55%, hit−ask−fee **+1.91 pp**.
- By ask band and event tables are in [scout381_nfl_spread_result.json](scout381_nfl_spread_result.json) under `descriptive.by_ask_band_far`, `by_event_far` and `by_date_far`.

## What this means

- No new factor coefficient fitted; **0 newly scored prospective real-Kalshi comparisons**, **0 qualifying November 29 held-out OOS comparisons**, **exposed_n = 516** (68 in the registered far-favorite arm).
- Both looks are clean nulls with intervals spanning zero: at the chalk band on 29 settled NFL games, far favorite spread legs beat the Kalshi mid/ask by about the same amount as near-ML legs. The point estimates point against Scout #381's claimed overpricing, but 11 games cannot support a direction.
- Scout #381's own kill clause (hit >= ask + fee) is met at the point estimate, but not with a CI below zero; with 11 games and 98% overlap with round 501, do not adopt or kill a production rule on this.
- **Nothing was promoted; production, blends, floors and models are unchanged.**

## Next step

Do not rescore this cohort or its round 501 overlap. To test Scout #381 at its 0.70–0.93 band and 40+ game bar, collect a prospectively frozen multi-slate Kalshi NFL spread capture at a fixed lead time that records the full ladder including 0.70–0.88, the live Kalshi main line at quote time, and at least 40 post-freeze games, then score the same two contrasts with all overlapping looks accounted for. A useful separate question is whether high chalk-band (0.88–0.995) far-favorite rungs on fresh Dec 18+ Kalshi NFL spread legs stay at or above ask + fee once settled; this round's 68 legs in 11 games are too small and too overlapped to answer it.

Files: [PREREG.md](PREREG.md), [preflight_look_capacity.py](preflight_look_capacity.py), [score_scout381_nfl_spread.py](score_scout381_nfl_spread.py), [scout381_nfl_spread_result.json](scout381_nfl_spread_result.json), [look_preflight.json](look_preflight.json), [verify_round507.py](verify_round507.py), [verification.json](verification.json), [score.out](score.out).

VERDICT_SUMMARY: PARTIAL with 0 new factor coefficients fitted, 516 newly scored exposed real-Kalshi NFL KXNFLSPREAD chalk-leg comparisons in the Dec 3–17, 2026 PT Scout #381 fav-by-3.5+ check (29 games; far-favorite slice n=68/11 games hit−ask−fee +0.014943 [−0.066770, +0.061777], Holm p 1.000, opposite Scout's sign but CI crosses zero and Scout's 40+ game bar not met; far-minus-near-ML hit−mid +0.019847 [−0.111852, +0.194568], Holm p 1.000; 506/516 legs overlap round 501 exposed outcomes), 0 newly scored prospective real-Kalshi comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots audited in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
