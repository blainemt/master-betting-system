# Sweep 17 findings: H20, fee-adjusted FLB on Kalshi NCAAB game lines (in-sample Dec 3–8)

**Written:** Tuesday, December 8, 2026, ~10:10 PM PT. Prereg: `prereg_2026-12-08_sweep17_H20_ncaab_gameline_flb.md` (commit 5f1f11dc3, before settlements). Scripts: `sweep17_H20_score.py` (preregistered), `sweep17_H20_posthoc.py` (**post-hoc**). Outputs: `sweep17_H20_results_2026-12-03_2026-12-08.json`, `sweep17_H20_posthoc.json`, settlement cache `sweep17_settlements.jsonl` (public Kalshi GET /markets, 9 batched calls). Paper only. No orders.

## Sample
research/forward_tracker/log.jsonl, NCAAB spread/total/moneyline, YES and NO. The price used is the last ask logged before tip. 4,733 ticker-sides; 4,732 settled yes/no and 1 unsettled (excluded). 243 games, tips Dec 3–8 PT. The fee is the exact 1-contract taker fee.

## H20a (primary): legs at ask ≥ 90¢ lose about 2% at the ask
- **ROI after fee −1.85%**, 95% game-clustered CI **−3.57% to −0.36%**. n = 2,251 sides, 243 games. Hit .936 vs ask .950 (hit − ask −1.4 pp). Halves: −2.4% (Dec 3–5) and −1.0% (Dec 6–8).
- Bar: CI excludes 0, there are ≥ 50 games, and both halves are negative, so **high** confidence that NCAAB "safe" game-line legs are **not** +EV at the ask. Each one costs about 1.9% of its price. Like props (sweep 14, −2.5%), the drag compounds across a stack: 0.98^20 ≈ 0.67.

## H20b: no favorite-longshot shape
| ask bucket | n | games | hit − ask | ROI after fee | 95% CI |
|---|---|---|---|---|---|
| 0.25–0.50 | 52 | 36 | +5.8 pp | +9.2% | −28% to +44% |
| 0.50–0.75 | 767 | 239 | −1.9 pp | −5.1% | −12.0% to +1.2% |
| 0.75–0.90 | 1,661 | 243 | −0.6 pp | −1.9% | −4.5% to +0.7% |
| 0.90–0.95 | 1,035 | 242 | −0.8 pp | −1.5% | −3.6% to +0.8% |
| 0.95–0.99 | 1,216 | 243 | −2.0 pp | −2.2% | −3.9% to −0.6% |
The prediction that favorites are underpriced is **not supported**. The drag is roughly flat at −1.5% to −2% from 75¢ up. The 95–99¢ bucket is slightly worse: hit .954 vs ask .973. Confidence: low–medium. There are almost no sub-25¢ legs in the tracker.

## Descriptive and POST-HOC (cells chosen after viewing; not confirmatory)
- **Total YES (overs) at ask ≥ 75¢:** n 1,076, 243 games, hit .839 vs ask .884, **ROI −5.8%** (post-hoc CI −10.7% to −1.4%), both halves negative. The high-priced alt-total overs were the worst leg type.
- **Total NO (unders) at 75–90¢:** n 480, 226 games, hit − ask +4.8 pp, ROI +4.5% (post-hoc CI −1.0% to +9.3%), halves +5.0% / +3.7%. **Not shown.** The CI includes 0.
- Spreads ≥ 90¢: −1.3% (CI −3.1% to +0.3%). Totals ≥ 90¢: −2.3% (CI −5.2% to +0.3%).
- **Main caveat:** overs and unders on one game are close to mirror images. Six days in which NCAAB scoring ran below Kalshi's totals would produce exactly this split without any structural bias. Forward data from more slates is the only test.

## Verdict (blunt)
1. There is no NCAAB game-line edge at the ask. Safe legs cost about 1.9% each. Confidence: high.
2. Avoid alt-total **overs** as safe legs. Candidate only (post-hoc, low–medium confidence).
3. Unders at 75–90¢ are a forward candidate, not an edge. Low confidence.
4. Caveat: the last pre-tip logger ask may be stale and was not verified as fillable.

## Forward
Addendum H20c is in the prereg, frozen now: Dec 9–22 OOS, scored on or after Dec 23 PT.
