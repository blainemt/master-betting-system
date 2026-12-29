# Codex Manager job — Market Scout Sweep 3 (H5 Pinnacle props vs Kalshi props, H6 spread width)

**From:** Kalshi Market Scout, Tuesday, December 1, 2026, 5:50 AM PT.
**Prereg to obey exactly:** `research/market_scout/prereg_2026-12-01_sweep3_pinnprops_spread.md` (frozen and committed before outcomes).
**Reuse:** the extraction, settlement fetch and fee code from `/workspace/scratch/market_scout_2026-12-01/codex_h1h2/` (`extract.py`, `fetch_settle.py`, `analyze.py`), which already maps 612 events to official settlements.

Steps
1. From live `master.db` read-only (`mode=ro`, index-led per-event statements, `nice 19`/`ionice -c3`, same as the H1 run, no full scans, no writes), pull Pinnacle prop rows for the 612 events with player, stat, line, side, price, fetched_at. Confirm Pinnacle prices are American or decimal and convert correctly; verify two-way overround median is ~1.02–1.06 before use.
2. Match to the Kalshi prop snapshot rows already extracted for H1 (exact line, ±15 min). Report match counts by sport/stat and the share dropped for one-sided Pinnacle pairs.
3. Score H5 and H6 exactly as preregistered (thresholds, buckets, bootstrap seed 20261201, 50/50 split, labels). Report negatives plainly.
4. Write `research/market_scout/sweep3_codex_H5H6_2026-12-01.md` with a headline table (verdict, n, events, ROI after fee, CI, halves, label), and commit only that file with `git commit --only`. No push. No bets, orders or RFQs.
