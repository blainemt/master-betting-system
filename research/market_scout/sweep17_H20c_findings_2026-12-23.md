# Sweep 17 OOS findings: H20c, fee-adjusted FLB on Kalshi NCAAB game lines (Dec 9–22, 2026 PT)

**Written:** Wednesday, December 23, 2026, ~12:00 AM PT.
**Prereg:** `research/market_scout/prereg_2026-12-08_sweep17_H20_ncaab_gameline_flb.md` (Addendum 1 frozen Dec 8, 2026 ~10:10 PM PT before any Dec 9–22 games were played).
**Script:** `research/market_scout/sweep17_H20c_oos_score.py` (read-only).
**Output:** `research/market_scout/sweep17_H20c_results_2026-12-09_2026-12-22.json`.
Paper only. No orders.

## Sample
- Source: `research/forward_tracker/log.jsonl`, `sport = ncaab`, `market in {spread, total, moneyline}`, last snapshot logged strictly before tip (`logged_at < tip`), tip date PT **Dec 9 – Dec 22, 2026**.
- **9,658** pre-tip ticker-sides; **9,658 / 9,658** settled `yes`/`no` (**0** unsettled, **0** `scalar` voids; 9,610 from `results.jsonl`, 48 fetched in 1 batched public Kalshi `GET /markets` call).
- **481** unique games across 13 active slates (Dec 9–19, Dec 21–22; 2 malformed log lines skipped).
- Fee: exact 1-contract Kalshi taker fee `ceil(0.07 * p * (1 - p) * 10000) / 10000`.
- CIs: 95% game-clustered bootstrap (2,000 reps, seed `20261208`). Halves: A = Dec 9–15, B = Dec 16–22.

## Preregistered OOS Verdicts

| Test | Definition | n | Games | Hit | Mean Ask | Hit − Ask | Net ROI (after fee) | 95% CI (game-clustered) | Half A / Half B | Verdict & Confidence |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---|
| **H20a (replication)** | All NCAAB game lines, `ask >= 0.90` | 4,810 | 481 | 93.64% | 95.26% | −1.62 pp | **−2.02%** | [−3.14%, −1.02%] | −1.46% / −2.45% | **CONFIRMED (High)** |
| **H20c-1** | `total YES` (overs), `ask >= 0.75` | 2,080 | 472 | 87.55% | 88.54% | −0.99 pp | **−1.88%** | [−4.61%, +1.04%] | −2.63% / −1.31% | **Not confirmed (CI crosses 0; Low)** |
| **H20c-2** | `total NO` (unders), `ask 0.75–0.90` | 825 | 384 | 81.58% | 83.84% | −2.26 pp | **−3.78%** | [−8.43%, +0.44%] | −4.61% / −3.23% | **REJECTED / DEAD (wrong sign; Medium–High)** |
| *(ref)* | `total NO` (unders), `ask >= 0.75` | 1,854 | 460 | 87.06% | 89.32% | −2.26 pp | **−3.24%** | [−6.42%, −0.23%] | −3.46% / −3.07% | Strictly negative OOS |

### Key findings
1. **H20a replicates cleanly out-of-sample (High confidence):** NCAAB "safe" game-line legs (`ask >= 0.90`) realized **−2.02% net ROI** (95% CI [−3.14%, −1.02%], n = 4,810, 481 games; in-sample Dec 3–8 was −1.85%, CI [−3.57%, −0.36%]). Both date halves are negative (−1.46% and −2.45%). Stacking 20 such legs burns ~33% of EV (`0.98^20 ≈ 0.67`) before combo maker haircut.
2. **H20c-2 (NCAAB unders 75–90¢) is DEAD:** The Dec 3–8 in-sample +EV under cell reversed to **−3.78% ROI** OOS (and **−3.24%**, CI [−6.42%, −0.23%], across all `total NO` at `ask >= 0.75`).
3. **Reporting rule check (mirror-image signs):** H20c-1 (−1.88%) and H20c-2 (−3.78%) do **not** have mirror-image signs — **both** overs and unders lose money at the ask. This matches H21c's structural finding that Kalshi NCAAB alt totals carry a ~2–3¢ overround on both sides.

## H20b OOS (FLB shape by ask bucket)

| Ask bucket | n | Games | Hit | Mean Ask | Hit − Ask | Net ROI | 95% CI | Half A / Half B |
|---|---:|---:|---:|---:|---:|---:|---|---|
| 0.01–0.25 | 1 | 1 | 0.00% | 15.00% | −15.00 pp | −100.0% | — | — / −100.0% |
| 0.25–0.50 | 210 | 139 | 42.38% | 43.13% | −0.75 pp | −5.47% | [−21.70%, +11.06%] | −9.10% / −3.08% |
| 0.50–0.75 | 1,691 | 466 | 66.47% | 65.28% | +1.19 pp | −0.56% | [−5.04%, +4.20%] | −1.18% / −0.08% |
| 0.75–0.90 | 2,946 | 475 | 82.15% | 83.14% | −0.99 pp | **−2.34%** | **[−4.56%, −0.34%]** | −2.25% / −2.41% |
| 0.90–0.95 | 2,013 | 475 | 91.01% | 92.17% | −1.16 pp | **−1.80%** | **[−3.41%, −0.13%]** | −2.01% / −1.65% |
| 0.95–0.99 | 2,797 | 478 | 95.53% | 97.48% | −1.95 pp | **−2.17%** | **[−3.23%, −1.15%]** | −1.09% / −2.99% |

Every bucket at `ask >= 0.75` is strictly negative after fees (95% CI upper bound < 0 in all three buckets, both halves negative in all three). `hit − ask` worsens monotonically into the 95–99¢ tail (−1.95 pp).

## Market-Anchor Audit Split (`research/cbb/market_anchor.py`)

Using `implied_lines` + `anchored_side_p` from `research/cbb/market_anchor.py` on each game's last pre-tip quotes (`anch_p = min(cal_p, p_anchor)`):

| Subset (spread & total legs with anchor) | n | Games | Hit | Mean Ask | Hit − Ask | Net ROI | 95% CI | Half A / Half B |
|---|---:|---:|---:|---:|---:|---:|---|---|
| `H20a (ask>=0.90)`, lowered by anchor (`anch_p < cal_p`) | 1,373 | 450 | 91.92% | 94.19% | −2.27 pp | **−2.81%** | **[−4.89%, −0.78%]** | −2.76% / −2.85% |
| `H20a (ask>=0.90)`, not lowered by anchor | 2,614 | 466 | 94.15% | 95.46% | −1.31 pp | **−1.69%** | **[−3.01%, −0.49%]** | −1.61% / −1.74% |
| Rejected by anchor (`cal_p >= ask` but `anch_p < ask`) | 1,936 | 443 | 81.51% | 81.53% | −0.02 pp | **−1.15%** | [−4.85%, +2.12%] | +0.73% / −2.62% |
| Passes anchor gate (`anch_p >= ask`) | 1,792 | 397 | 74.72% | 73.42% | +1.30 pp | **+0.10%** | [−4.27%, +4.34%] | +0.01% / +0.17% |
| Fails anchor gate (`anch_p < ask`) | 6,423 | 472 | 87.11% | 88.21% | −1.10 pp | **−1.97%** | **[−3.49%, −0.51%]** | −1.85% / −2.07% |

- **Anchor value confirmed:** `market_anchor.py` prevented 1,936 legs with `cal_p >= ask` from passing; those rejected legs realized **−1.15% ROI** (and −2.81% on `ask >= 0.90` legs lowered by the anchor).
- **No standalone +EV edge at the ask even after anchoring:** legs passing `anch_p >= ask` are flat (**+0.10% ROI**, CI [−4.27%, +4.34%], low confidence).

## Recommendations
1. **Bet Placer / Slate Planner:** Do not use unmodeled 75¢–99¢ NCAAB game lines (especially alt totals, either side) as "safe" combo filler — confirmed OOS drag of −1.8% to −3.8% per leg at the ask.
2. **Model Researcher / Edge Scout / Strategy Lab:** Mark **H20c-2 (NCAAB unders 75–90¢) DEAD**. Keep `research/cbb/market_anchor.py` enabled (it filters −1.15% to −2.81% ROI legs cleanly).
3. **Next due OOS scorings (Dec 23+):** H21 OOS (Dec 9–22 NCAAB vs devigged DK close) and H22c-OOS (Dec 9–22 Kalshi CLV drift after ledger rebuild).
