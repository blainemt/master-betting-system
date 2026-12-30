import json, os
from pathlib import Path

WORK = Path('/workspace/master-betting/research/freebuff_runs/gb200_004_d_corr_work')
OUT = Path('/workspace/master-betting/research/gb200_zero_miss/lane_reports/GB200-004.md')
r = json.load(open(WORK / 'd_corr_result.json'))

def f4(x):
    return 'n/a' if x is None else f'{x:.4f}'
def pp(x):
    return 'n/a' if x is None else f'{x*100:+.2f}'

def row(v):
    d = v['disc']; h = v['hold']
    hn = h.get('n')
    hhit = f4(h.get('hit')) if hn else ('n/a' if v['domain']=='fs_hist' else f4(h.get('hit')))
    hprice = f4(h.get('price')) if hn else ('n/a' if v['domain']=='fs_hist' else f4(h.get('price')))
    fold = v.get('fold_stability', 'n/a')
    return (f"| NBA | {v['rule']} | {d.get('n', 0)} | {f4(d.get('hit'))} | {f4(d.get('price'))} | "
            f"{pp(d.get('edge'))} | {fold} | {hn if hn else ('n/a' if v['domain']=='fs_hist' else 0)} | "
            f"{hhit} | {hprice} | {v['verdict']} |")

real_leg = [v for v in r['variants'] if v['domain']=='real_leg']
real_pair = [v for v in r['variants'] if v['domain']=='real_pair']
fs_hist = [v for v in r['variants'] if v['domain']=='fs_hist']

tix_lines = []
for t in r['ticket_summary']:
    if 'observed_winners' in t:
        tix_lines.append(f"| {t['label']} | {t['n_tickets']} | {t['n_legs_mean']:.1f} | {t['observed_winners']} | "
                         f"{t['expected_winners_independence']:.2f} | {t['observed_all_hit_rate']:.4f} | "
                         f"{t['expected_all_hit_rate_independence']:.4f} | {t['ratio_rate'] if t['ratio_rate'] is not None else 'n/a'} |")

fs = r['fs_results']
md = f"""# GB200-004 — NBA D_correlation

**Lane:** GB200-004 (NBA only) — same-game and same-player combo correlation versus independence, and whether combo pricing treats correlated legs as independent.
**Date:** 2026-12-29 (PT). **Research only:** no bets, no orders, no live-system edits, no database writes.
**Compute:** Agent37 Tier 2 sandbox (8 GB), script `research/freebuff_runs/gb200_004_d_corr_work/analyze_d_corr.py`; compact result `research/freebuff_runs/gb200_004_d_corr_work/d_corr_result.json`; variant ledger `research/freebuff_runs/gb200_004_d_corr_work/d_corr_ledger.jsonl`.

## Summary

- **Same-player combo legs are strongly positively correlated.** In the 3-season NBA historical extract (`fs_parlay_legs`, primary lines, real-vig `consensus_main`): same-player different-market pairs hit together **26.69%** of the time vs **22.73%** independent expectation (**+3.96pp**, p=6.2e-74, 3/3 seasons, phi≈0.158; conditional hit 0.560 vs 0.477 unconditional). In the 80-95c band: **76.83% vs 75.86% (+0.97pp**, p=0.0013, 3/3 seasons). Points+threes is the strongest pair (phi≈0.50; +12.29pp main, +4.04pp in band).
- **Same-game different-player legs are near independent.** Historical same-game diff-player pairs: **22.86% vs 22.75% (+0.11pp**, p=0.56, phi≈0.005); 80-95c band: **+0.09pp** (p=0.76). Real Kalshi tickets: same-game pair phi is small (0.019 band overall; 0.003 teammate, 0.031 opponent, 0.040 same-market).
- **Combo all-hit is close to independence overall.** On all-NBA tickets (discovery, 144 tickets with ≥2 legs): **38 winning tickets vs 34.80 expected under independence** (mean residual +0.022, date-clustered p=0.49, ratio 1.09). Single-game all-NBA tickets: 7 vs 5.06 expected (n=9, p=0.20). No significant deviation from independent leg-price products.
- **If combos are priced as independent leg-price products, same-player correlation understates the joint event, but real same-player legs are also overpriced on marginals.** Real Kalshi discovery same-player band pairs: observed both-hit 0.7647 vs empirical independence (pi·pj=0.841×0.872) 0.7334 → **+3.13pp correlation lift**, but leg-price product is 0.8005 → **-6.71pp marginal calibration gap**, net **-3.58pp vs price product**. Same-player combo legs are therefore not a per-leg positive-edge rule in the real tickets; the correlation is real but is more than offset by leg-level overpricing.
- **No per-leg or pair filter is CONFIRMED on the untouched holdout.** In the 80-95c band, discovery mean hit 88.53% vs price 88.76% (edge -0.23pp, p=0.65; holdout 92.00% vs 90.46%, +1.54pp, n=250). Two discovery BH-passing rules flip sign on holdout: no-same-game-partner (+3.02pp discovery → -1.57pp holdout) and PROT (-3.60pp discovery → +2.29pp holdout). Both are **NOT CONFIRMED**.
- **Historical same-player correlation is CONFIRMED across 3 seasons**, but the historical extract has **no 2026-12-28+ holdout**; its holdout columns are n/a. On real Kalshi data, same-player discovery/holdout pair signs disagree (discovery -3.58pp vs holdout +9.89pp, holdout n=20, 1 date-cluster) → **INCONCLUSIVE / NOT CONFIRMED** there.
- **Holdout is small:** 307 NBA legs on 2 dates (2026-12-28, 2026-12-29), 11 all-NBA tickets, 4,281 pair records; 49–250 legs per band filter. Most holdout verdicts are INCONCLUSIVE or NOT CONFIRMED and cannot confirm anything.

## Data and method

- **Sports:** NBA only; no sport pooling. Real Kalshi tickets with non-NBA legs were used only for NBA pair-level analysis (same-game/same-player pairs are same-sport); all-NBA ticket all-hit check uses only tickets whose legs are all NBA (161 tickets total; 149 ≥2 legs: 144 discovery, 5 holdout).
- **Real extract:** `real_distinct_legs.parquet` → 5,782 NBA legs in 374 tickets, placed 2026-10-21 to 2026-12-29; 5,475 discovery legs (38 dates, 2026-10-21 to 2026-12-27), **307 holdout legs** (`is_holdout=1`, placed on/after 2026-12-28: 2026-12-28 and 2026-12-29). Prices are real Kalshi leg asks. 80-95c band defined as 0.80 ≤ price ≤ 0.95. No UTC timestamp slicing was used; dates are `placed_date` from the extract as provided.
- **Historical extract:** `fs_parlay_legs.parquet`, NBA YES legs only. Main-line test uses `alt_dist==0` + `price_source=consensus_main` (73,943 legs, 1,297 games, 19,724 player-games, seasons 2023-24/2024-25/2025-26; real-vig). Band test uses one line per player-market with ask in [0.80, 0.95] (`translated_main_fair`, synthetic/zero-vig asks) — **outcomes used for correlation only; no ROI or EDGE claims are made from these rows**.
- **Independence tests:** pair both-hit rate vs product of leg probabilities. Historical uses season×market empirical marginal q. Real uses mean product of Kalshi leg asks (independence-priced combo) plus phi/conditional diagnostics; phi and conditional hit are reported separately from price calibration.
- **Clustering:** real data by `placed_date` (38 discovery date clusters); historical by `gid` (1,297 game clusters). Holdout has only 2 date clusters, so holdout p-values are not used for decisions.
- **Time folds:** 3 discovery date folds (by leg count) for real rules; 3 seasons for historical tests. Fold stability = number of folds with the same sign as discovery.
- **Multiple testing:** every variant tested is in the ledger; **46 variants total (25 real leg rules, 14 real pair rules, 7 historical tests)**. Benjamini-Hochberg applied across all 46 discovery p-values at q=0.10.
- **Verdict rule (pre-specified):** CONFIRMED = BH pass + 3/3 same-sign folds + holdout n≥20 + same-sign holdout edge. NOT CONFIRMED = BH fail, fold fail, or holdout sign flip. INCONCLUSIVE = small discovery n (<30) or holdout n<20. Historical variants have no holdout in the extract and are judged on BH + 3-season replication.

## Candidate filters — real Kalshi NBA tickets (discovery = placed before 2026-12-28; holdout = placed 2026-12-28/29)

Hit/price are leg hit rate vs mean leg ask for leg rows; for pair rows they are pair both-hit rate vs mean product of the two leg asks. Edge is in percentage points (hit - price).

| Sport | Rule | Discovery n | Discovery hit | Discovery price | Discover edge (pp) | Fold stability | Holdout n | Holdout hit | Holdout price | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
"""
for v in real_leg:
    md += row(v) + "\n"
md += """
### Pair-level rules (within-ticket NBA leg pairs)

| Sport | Rule | Discovery n | Discovery hit | Discovery price | Discover edge (pp) | Fold stability | Holdout n | Holdout hit | Holdout price | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
"""
for v in real_pair:
    md += row(v) + "\n"

md += f"""
**Real discovery pair correlation diagnostics (phi = binary correlation; not a price-calibration metric):**

| Pair type (discovery) | n | both-hit | price product | phi | P(i hit \\| j hit) | P(i hit) pooled |
|---|---|---|---|---|---|---|
| Same-game diff-player, 80-95c | 9,952 | 0.7798 | 0.7929 | 0.0187 | 0.884 | 0.881 |
| Same-game same-market, 80-95c | 2,583 | 0.7917 | 0.7972 | 0.0403 | 0.897 | 0.892 |
| Same-game teammate, 80-95c | 4,491 | 0.7751 | 0.7950 | 0.0033 | 0.882 | 0.882 |
| Same-game opponent, 80-95c | 4,812 | 0.7818 | 0.7944 | 0.0309 | 0.887 | 0.883 |
| Same-player diff-market, 80-95c | 341 | 0.7771 | 0.8041 | 0.2878 | 0.886 | 0.848 |
| Same-player same-market (multi-line), 80-95c | 50 | 0.6800 | 0.7757 | 0.0546 | 0.810 | 0.800 |
| Cross-game, 80-95c (baseline) | 55,332 | 0.7907 | 0.7970 | 0.0076 | 0.889 | 0.889 |

Same-player pairs have materially positive correlation (phi 0.25–0.29) versus ~0.02–0.04 for same-game different-player pairs and 0.008 cross-game. However, the same-player pair's observed both-hit (0.7647 band overall, 391 pairs) is below its price product (0.8005) because the same-player legs have low realized marginals relative to price (pi·pj=0.7334 vs price product 0.8005): correlation lift +3.13pp, marginal calibration gap -6.71pp, net -3.58pp.

### All-NBA ticket all-hit versus independence pricing

| Slice | Tickets | Mean legs | Observed winners | Expected winners (prod of leg prices) | Observed all-hit rate | Independence all-hit rate | Obs/Exp ratio |
|---|---|---|---|---|---|---|---|
"""
md += "\n".join(tix_lines) + "\n"
md += """
Discovery all-NBA residual test (clustered by placed_date): all tickets mean residual +0.0222, p=0.485; size 2–4 +0.0888, p=0.183; size 5–14 -0.0591, p=0.333; size 15+ +0.0463, p=0.248. Holdout is only 5 all-NBA tickets (4 winners vs 1.81 expected; +0.437 mean residual), too small to judge.

## Historical replication — `fs_parlay_legs` NBA, 3 seasons (no 2026-12-28+ holdout in this extract)

| Sport | Rule | Discovery n | Discovery hit | Discovery price | Discover edge (pp) | Fold stability | Holdout n | Holdout hit | Holdout price | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
"""
for v in fs_hist:
    md += row(v) + "\n"

md += """
Historical details:
- Main-line meta: 73,943 legs, 1,297 games, 19,724 player-games; hit mean 0.4769. Same-game diff-player excess +0.00113 (0.2286 vs 0.2275), p=0.56, folds +0.0020 / +0.0003 / +0.0011; same-market subgroup -0.00229, p=0.17; cross-game baseline +0.00251, p=0.066.
- Main-line same-player: excess +0.03956 (0.2669 vs 0.2273), p=6.2e-74, fold edges +0.0414 / +0.0375 / +0.0399, conditional hit 0.560 vs 0.477.
- 80-95 band meta: 51,864 legs (one line per player-market, ask closest to 0.875; `translated_main_fair` synthetic asks — outcome-only, no ROI/EDGE claim); hit mean 0.8716; same-game diff-player +0.00089 (0.7606 vs 0.7597), p=0.76; same-market -0.00007, p=0.98; same-player +0.00973 (0.7683 vs 0.7586), p=0.0013, folds +0.0106 / +0.0104 / +0.0082; cross-game baseline +0.00160, p=0.35.
- Main-line same-player market-pair breakdown (descriptive): pts+tpm phi=0.498, excess +12.29pp (n=17,113); pts+reb phi=0.159, +3.96pp; ast+reb phi=0.107, +2.71pp; ast+pts phi=0.077, +1.94pp; reb+tpm phi=0.073, +1.71pp; ast+tpm phi=0.047, +1.14pp. Band (80-95c): pts+tpm phi=0.457, +4.04pp; pts+reb phi=0.134, +1.12pp.

## Interpretation and limits

1. **Correlation versus independence:** same-player multi-market legs are positively correlated (confirmed across 3 seasons and seen in real Kalshi pairs); same-game different-player legs are effectively independent. Same-game same-market (multiple players on the same stat) is only slightly positive (phi≈0.04).
2. **Combo pricing:** the extracts contain per-leg asks, not the combo ticket ask, so we cannot directly observe whether Kalshi's combo price multiplies leg prices or applies an adjustment. Using the independence-product benchmark: all-NBA ticket all-hit matches independence (38 vs 34.8 winners, p=0.49). For same-player pairs, independence would understate the joint hit by ~+0.97pp to +3.96pp depending on band, but real same-player legs in these tickets are themselves overpriced on marginals (-6.7pp), so realized both-hit is below the leg-price product. No stable cross-filter beats the 80-95c band calibration on the holdout.
3. **Per-leg accuracy in the 80-95c band:** overall band calibration is close to fair (discovery -0.23pp, holdout +1.54pp). Discovery rules passing BH (no-same-game-partner; PROT) fail holdout sign replication, so none are confirmed. Do not use same-player correlation as a standalone per-leg filter; it is a joint/combination effect, not a per-leg hit-rate uplift.
4. **Multiple testing:** 46 variants tested; BH q=0.10 applied across all discovery p-values. The four BH-passing variants are the two real leg rules (which fail holdout) and the two historical same-player tests (3-season confirmed, no holdout available).
5. **Holdout caution:** holdout has 307 NBA legs, 2 dates, 11 all-NBA tickets and 4,281 within-ticket pairs. A single date dominates; sign flips with n≈20–50 are expected noise. A finding that does not replicate on holdout is marked NOT CONFIRMED or INCONCLUSIVE, as required.

**Variant count: 46** (25 real leg rules + 14 real pair rules + 7 historical tests). Ledger: `research/freebuff_runs/gb200_004_d_corr_work/d_corr_ledger.jsonl`.
"""

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(md)
print('wrote', OUT, len(md), 'chars')
