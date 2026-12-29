#!/usr/bin/env python3
"""Lightweight local assembly of FBQ-FS-20261228-1733-0021 deliverables."""
import json
import csv
from pathlib import Path
import pandas as pd

FB = Path("/workspace/master-betting/research/freebuff_runs")
W = FB / "fbqfs2026122817330021_work"
V1 = json.loads((W / "agent37_out/000/output/result.json").read_text())
V2 = json.loads((W / "agent37_out_v2b/000/output/result_v2.json").read_text())
LED1 = pd.read_csv(W / "agent37_out/000/output/variant_ledger.csv")

REPORT = FB / "fbqfs2026122817330021_1q_1h_mispricing_report.md"
RESULTS = FB / "fbqfs2026122817330021_1q_1h_mispricing_results.json"
MTL = FB / "fbqfs2026122817330021_multiple_testing_ledger.csv"

rows = []
for _, r in LED1.iterrows():
    rows.append(dict(
        phase="V1_primary_walkforward", family=r["family"],
        variant=r["variant"], sport=r["sport"], period=r["period"],
        mtype=r["mtype"], band=r["band"], side=r["side"],
        early=bool(r["is_early"]), n_oos=int(r["n_oos"]), dates_oos=int(r["dates_oos"]),
        roi_oos=r["roi_oos"], t_oos=r["t_oos"], p_oos=r["p_oos"], bh_q=r["bh_q_oos"],
        roi_full=r["roi_full"], t_full=r["t_full"],
        near_miss_train=bool(r["near_miss_train"]),
        certified_winner=bool(r["certified_winner"]),
        in_primary_bh=True, note="exact Kalshi ask/bid, ceil fee, 3 expanding folds",
    ))
for c in V2["top_cells"]:
    h = c["oos"]; iv = c["exact_inverse"]
    rows.append(dict(
        phase="V2_exact_inverse_pair", family="exact_inverse",
        variant=c["cell"] + " || INVERSE_SAME_TICKER",
        sport=c["sport"], period=c["period"], mtype=c["mtype"],
        band=c["band"], side=c["side"], early=c["early"],
        n_oos=h["n"], dates_oos=h["dates"], roi_oos=h["roi_post_fee"],
        t_oos=h["date_t"], p_oos=h["date_p"], bh_q=c["paired_bh_q"],
        roi_full=None, t_full=None, near_miss_train=c["near_miss_train"],
        certified_winner=False, in_primary_bh=False,
        note=f"exact inverse ROI={iv['roi_post_fee']:.4f}, inverse_price={iv['mean_price']:.3f}, paired_diff={c['paired_roi_diff']:.4f}",
    ))
for f in V2["walk_forward_selector"]["folds"]:
    h = f["hi"] or {}
    iv = f["exact_inverse"] or {}
    rows.append(dict(
        phase="V2_top8_near_miss_selector", family="walk_forward_selector",
        variant=f"top8_near_miss_train_only|{f['fold']}", sport="ALL", period="1Q/1H/1P+",
        mtype="ALL", band="85-95", side="selected", early=True,
        n_oos=h.get("n", 0), dates_oos=h.get("dates", 0), roi_oos=h.get("roi_post_fee"),
        t_oos=h.get("date_t"), p_oos=h.get("date_p"), bh_q=None,
        roi_full=None, t_full=None, near_miss_train=True, certified_winner=False,
        in_primary_bh=False, note=f"exact_inverse_roi={iv.get('roi_post_fee')}",
    ))
for s in V1["sensitivity_95_97c"]:
    rows.append(dict(
        phase="V1_sensitivity", family="95-97c_sensitivity", variant="sens|" + s["cell"],
        sport=s["cell"].split("|")[0], period=s["cell"].split("|")[1],
        mtype=s["cell"].split("|")[2], band="95-97", side=s["cell"].split("|")[3],
        early=s["cell"].split("|")[1] in ("1Q", "1H", "1P"),
        n_oos=s["n"], dates_oos=s["dates"], roi_oos=s["roi_post_fee"],
        t_oos=s["cluster_t_date"], p_oos=s["p_one_sided"], bh_q=None,
        roi_full=None, t_full=None, near_miss_train=False, certified_winner=False,
        in_primary_bh=False, note="outside primary BH family; descriptive only",
    ))
with open(MTL, "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

summary = dict(
    study="FBQ-FS-20261228-1733-0021",
    family="1q_1h_mispricing",
    verdict="NO DEPLOYABLE EDGE (WATCH / forward-shadow only)",
    edge=False, deployable_fix=False,
    primary_bh_formal_variants=V1["n_formal_variants"],
    primary_bh_certified_oos_cells=V1["bh_certified_winners"],
    total_logged_variants=len(rows),
    guardrails=V1["guardrails"],
    data_checks=V1["data_checks"],
    calibration_by_band=V1["calibration_by_band"],
    top_oos=V1["top_oos"][:10],
    top_early_oos=V1["top_early_oos"][:10],
    near_miss_exact_inverse=V2["top_near_miss_cells"][:15],
    walk_forward_selector=V2["walk_forward_selector"],
    robustness_targets=V2["robustness_targets"],
    ma01_benchmark_walkforward=V1["ma01_benchmark_walkforward"],
    sensitivity_95_97c=V1["sensitivity_95_97c"],
    artifacts=dict(
        report=str(REPORT.relative_to("/workspace/master-betting")),
        results=str(RESULTS.relative_to("/workspace/master-betting")),
        ledger=str(MTL.relative_to("/workspace/master-betting")),
        scripts=[str(p.relative_to("/workspace/master-betting")) for p in sorted(W.glob("*.py"))],
    ),
)
RESULTS.write_text(json.dumps(summary, indent=2, default=str))

L = []
A = L.append
A("# FBQ-FS-20261228-1733-0021 — 1q 1h mispricing (ALL sports): walk-forward new variants, near-miss lines and inverse side\n\n")
A("**Verdict: NO DEPLOYABLE EDGE (WATCH / forward-shadow only).** EDGE=False, DEPLOYABLE_FIX=False. Research only; no orders, bets, APIs, or live-model edits.\n\n")
A("## 1. Hypothesis and new variants\n")
A("Family `1q_1h_mispricing` had 227 logged versions (97% dead-end), best variant `NBA 1H TEAMTOTAL YES 85-90c (MA-01)` at full-sample t=1.10 / BH q=1.0, and 6 untested audit rows (FBQ-296, FBQ-336, FBQ-381, FBQ-516, FBQ-537, SCOUT-399 — mostly unpriced/no-verdict historical claims or already-redteamed paths). We therefore tested **new predeclared real-ask variants** on the Kalshi period panel (NBA 1Q/1H/2Q/2H/3Q/4Q, NHL 1P/2P/3P), with 1Q/1H/1P as the primary early-period focus:\n")
A("- **V1 fine price-band grid:** 85-87 / 87-90 / 90-93 / 93-95c splits (MA-01 used coarse 85-90 / 90-95), both YES (`ask`) and NO (`1-bid`), 92 base cells.\n")
A("- **V1 microstructure conditionals:** tight-book `spread<=2c` vs `2-5c` (53 cells) and pre-tip quote lag `<=180m` vs `>180m` (35 cells), restricted to early periods (1Q/1H/1P).\n")
A("- **V2 near-miss lines + exact inverse side:** train-only near-miss cells (train ROI>0, train date-t<3.0) evaluated on OOS folds alongside the **exact same-ticker inverse** (YES at ask p ↔ NO at 1-bid on the same contract), plus a strict walk-forward top-8 near-miss selector.\n")
A("- **MA-01 benchmark reproduction:** `NBA 1H TEAMTOTAL YES 85-90c` reproduced at n=305, 34 dates, mean ask .8706, hit .9049 (+3.44pp), ROI +2.77%, date t=1.09, matching published MA-01 (+2.81%, t=1.10).\n\n")
A("## 2. Data, leakage and calibration guardrails\n")
c = V1["data_checks"]
A(f"- Source: real Kalshi period pre-tip top-of-book quotes (`periods/snapshots.json` + `mk_*.json`): {c['raw_rows']:,} tickers, {c['raw_dates']} ET dates ({c['date_min']}..{c['date_max']}), spread<=5c, {c['band_legs']:,} rows in 85-97c bands; {c['band_rows_in_folds']:,} rows in the 3 OOS fold windows.\n")
A("- ET `slate_date` derived from `close_time` UTC → America/New_York (fallback ticker token); no raw UTC date slicing. `max_date=2026-12-26`, Nov 28-29 excluded, `quote_ts < tip_ts` verified on every row, `0<bid<=ask<1` verified.\n")
A("- Real asks/bids only; **no `translated_main_fair` or zero-vig synthetic asks**; exact Kalshi taker fee `ceil(0.07·p·(1−p)·100)/100`; **no maker-fill or ROI claim**.\n")
A("- 3 predeclared expanding ET-date folds: F1 train<=11-30 / test 12-01..12-10; F2 train<=12-10 / test 12-11..12-18; F3 train<=12-18 / test 12-19..12-26. All near-miss labels and selector choices use train-fold data only. No protected DB opened; no Dec 27+ data.\n")
A(f"- **Multiple testing:** {V1['n_formal_variants']} primary formal V1 variants (92 base + 53 spread-conditional + 35 lag-conditional) with BH over all 180 OOS date-cluster p-values; {len(rows)} total rows logged in the multiple-testing ledger including 92 V2 exact-inverse pairs, 3 selector folds and 15 95–97c descriptive sensitivity cells.\n\n")
A("## 3. Out-of-sample results\n")
A(f"- **BH q<=0.05 OOS winners: {V1['bh_certified_winners']} of {V1['n_formal_variants']}** (certification: BH q<=0.05, OOS date-cluster t>=3, n>=50, >=10 dates, OOS ROI>0, >=2/3 positive folds, positive train ROI).\n")
A("- **Early-period (1Q/1H/1P) focus:** best OOS cells are `spread_cond|NBA|1H|TEAMTOTAL|85-87|YES|mid_2to5c` (+7.01%, OOS t=1.96, q=0.511, 3/3 folds positive) and `base|NBA|1H|TEAMTOTAL|85-87|YES` (+6.13%, t=2.66, q=0.199, 3/3 folds positive), plus `spread_cond|NBA|1Q|TOTAL|90-93|YES|tight_le2c` (+6.14%, t=2.98, q=0.199). None clears BH q<=0.05; MA-01's coarse 85-90 band OOS is +2.32% (t=0.24).\n")
A("- **One BH-certified cell is a late-period (3Q) fragility, not an early-period edge:** `base|NBA|3Q|TOTAL|85-87|YES`, OOS n=60 / 23 dates, mean ask .855, hit .9333 (+7.87pp), ROI +7.90%, date-clustered t=4.29, game-clustered t=2.13, date-bootstrap 95% [+1.18%, +13.46%], leave-one-date-out t [4.02, 5.93], BH q=0.0295. **Kill as promotion:** full-sample date t=0.53, F3 (Dec 19-26) test ROI -0.16%, exact same-ticker inverse ROI -60.52% at ~17.7c, single 2026-27 season, and 1 winner from a 180-cell search (expected ~0.9 false positives at p<0.005). Log forward-shadow only.\n")
A("- **Near-miss lines and exact inverse side:** 23 train-near-miss base cells; mean OOS high-price ROI +0.65% (15/23 positive) vs **exact same-ticker inverse mean OOS ROI −32.04%** (e.g. `NBA|3Q|TOTAL|85-87|YES` +7.90% vs inverse −60.52%, paired date t=6.41, BH q=8.7e-05; `NBA|1H|TEAMTOTAL|85-87|YES` +6.07% vs inverse −49.68%, paired t=4.38, q=0.00365). Inverse low-price legs carry ~6–10% fee capital drag plus spread overround, so the inverse side is strictly unattractive; the paired asymmetry is a price-band/vig effect, not a two-way mispricing.\n")
A("- **Strict walk-forward near-miss selector fails:** top-8 train-only near-miss cells lost in every fold (F1 −3.17%, F2 −1.32%, F3 −4.05%); pooled OOS n=794, ROI −2.80%, date-bootstrap 95% [−5.96%, +0.29%], date t=−0.52, exact inverse −10.23%. This captures the hindsight-selection trap in the ER2 near-miss list.\n\n")
A("## 4. Calibration (OOS pooled, exact ask/bid)\n")
A("| early | band | n | mean price | hit | hit−price pp | ROI post-fee | Brier |\n|---|---|---:|---:|---:|---:|---:|---:|\n")
for cc in sorted(V1["calibration_by_band"], key=lambda x: (not x["early"], x["band"])):
    A(f"| {cc['early']} | {cc['band']} | {cc['n']} | {cc['mean_price']:.3f} | {cc['hit']:.4f} | {cc['hit_minus_price_pp']:+.2f} | {cc['roi_post_fee']*100:+.2f}% | {cc['brier']:.4f} |\n")
A("\nEarly 1Q/1H/1P 85-95c legs are close to calibrated in hit rate (−0.00 to +0.28pp gap) but **negative post-fee ROI in every band** (−0.76% to −1.42%): exact Kalshi fees consume the entire small raw edge. Late-period 87-95c bands are worse (−2.20% to −3.32%).\n")
A("## 5. Red-team notes & disposition\n")
A("- V1's initial near-miss pairing compared the same price band's opposite side (a different ladder strike, `paired_n=0`); V2 corrected this to the exact same-ticker inverse and all inverse claims above come from V2.\n")
A("- Date-cluster t on small-n cells is unstable (F2 t=101.9 on one cell); game-clustered t and date bootstrap are therefore reported for the lone BH winner. Single 2026-27 season, T−2h quotes without size, no maker/liquidity claim, no RFQ haircut for combos.\n")
A("- **Disposition:** no variant promoted. Keep `NBA 1H TEAMTOTAL YES 85-87c` and `NBA 3Q TOTAL YES 85-87c` as WATCH forward-shadow candidates on ET dates after 2026-12-26 with pre-registered BH across the full period grid; never quote full-sample ROI without the OOS folds and exact-inverse side.\n")
A("## 6. Files\n")
A("- `research/freebuff_runs/fbqfs2026122817330021_1q_1h_mispricing_report.md` (this report)\n")
A("- `research/freebuff_runs/fbqfs2026122817330021_1q_1h_mispricing_results.json` (consolidated results)\n")
A("- `research/freebuff_runs/fbqfs2026122817330021_multiple_testing_ledger.csv` (all logged variants)\n")
A("- `research/freebuff_runs/fbqfs2026122817330021_work/` (Agent37 scripts and raw outputs)\n")
REPORT.write_text("".join(L))
print("WROTE", REPORT.name, RESULTS.name, MTL.name, "ledger_rows", len(rows))
