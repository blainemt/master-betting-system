#!/usr/bin/env python3
"""Render XRES-040 markdown report from the compact JSON."""
from __future__ import annotations

import json
import math
from pathlib import Path

HERE = Path("/workspace/master-betting/research/freebuff_runs")
WORK = HERE / "xres040_work"
STEM = "xres040_clob_microprice_kyle_lambda_entry_gate"
J = json.load(open(HERE / f"{STEM}.json"))


def f(x, nd=4):
    if x is None:
        return "NA"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "NA"
        return f"{v:.{nd}f}"
    except Exception:
        return str(x)


def pct(x, nd=2):
    if x is None:
        return "NA"
    try:
        return f"{100.0 * float(x):.{nd}f}%"
    except Exception:
        return str(x)


def ci(xs, nd=4, pct_=False):
    if not xs or len(xs) < 2 or xs[0] is None or xs[1] is None:
        return "NA"
    if pct_:
        return f"[{100*float(xs[0]):.{nd}f}%, {100*float(xs[1]):.{nd}f}%]"
    return f"[{f(xs[0],nd)}, {f(xs[1],nd)}]"


def intv(x):
    try:
        return int(float(x))
    except Exception:
        return 0


L = []
A = L.append

A("# XRES-040 - CLOB Volume-Weighted Microprice, Kyle's Lambda & Adverse-Selection Entry Gate on Kalshi Pregame vs. Live Sports Books")
A("")
A("Source: https://x.com/0xQuantropic/status/2136860648357122387 | https://x.com/0xOPgg_/status/2136812072361205765")
A("")
A("Mode: research only. Read-only quote/settlement/tape inputs; no SQLite opened or written; no bets, trading APIs, live wiring, recorders, daemons, secrets, or git commit/push. All new files are under `research/freebuff_runs/`.")
A("")
A(f"**VERDICT: {J['verdict']}.** No variant passes the PASS gate. V4 combined cuts candidate volume to 15.2% (starves executable volume by more than 50%) and keeps negative out-of-sample net ROI. The burst-free sub-variant V4_core is +0.10% taker-ask ROI but its cluster t-statistic is 0.05 (below 2.0), it retains only 21.9% of candidates, and its maker adverse-selection improvement is not significant. V1 and V2 significantly reduce taker losses versus the baseline (BH q = 0.003) but net OOS ROI remains negative. The live in-game L2 regime is not estimable from the local archive.")
A("")

# ---------------------------------------------------------------- 1
d = J["data"]
b = d["build"]
A("## 1. Data, coverage and regime availability")
A("")
A(f"- Quote archive: `research/model_continuous/quote_time_log/log/*.parquet`; {b['n_raw_quote_rows']:,} raw rows, 530 snapshots, 2026-12-03 to 2026-12-26. Real Kalshi yes/no quotes only; translated-source rows dropped = {b['n_translated_rows_dropped']}.")
A(f"- Settled pregame panel after filters (ask_valid, 0<bid<=ask<1, spread<=5c for entries, ET slate date from `game_start_utc` via America/New_York, Nov 28-29 excluded, yes/no settlements only): {b['n_settled_rows']:,} rows across {b['settled_et_dates']} ET dates ({b['settled_et_min']} to {b['settled_et_max']}).")
A(f"- Entries selected: {b['n_entries_selected']:,} ticker-sides across 18 ET dates: {b['n_entries_by_regime'].get('pregame_gt30',0):,} Pregame T-180 (>30m) and {b['n_entries_by_regime'].get('late_pregame_0_30',0):,} Late Pregame T-15 (0-30m). Model_p coverage = {pct(b['model_p_coverage'])}; model-positive (model_p > mid) = {pct(b['model_pos_mid_share'])} of selected entries (47,081 candidates).")
A(f"- Universe: {', '.join(f'{k}={v:,}' for k,v in b['n_entries_by_sport_market'].items())}. NBA/NHL game lines and all NFL are not in the settled model_p join; they are not estimable here.")
A(f"- Quote cadence: median gap between entry and next snapshot = {f(d.get('markout_30m_gap_median_min'),1)} min. Entry strata have future snapshots only in Pregame T-180; Late Pregame entries are the last pre-tip snapshot, so maker-fill and post-entry markouts are not estimable there.")
A(f"- Live inventory: quote_time_log live rows = 0 (all rows pregame=True). Joined live ladders exist for {d['live']['n_dates']} dates ({', '.join(d['live']['joined_ladder_dates'])}), {d['live']['n_batches']:,} batches, {d['live']['n_rungs']:,} rungs, but {d['live']['rungs_with_sizes']} rungs carry bid/ask sizes and the live game-line quotes carry no model_p. Live L2 microprice/Kyle/depth-pull entry gate: **NOT ESTIMABLE**.")
A("")
A("### Folds (strict chronological, ET slate dates)")
A("")
A("| Fold | Train | Test dates | Pregame candidates | Late-pregame candidates | Pregame dates | Pregame games |")
A("|---|---|---|---:|---:|---:|---:|")
F = J["by_regime"]
for fold in ["F1", "F2", "F3"]:
    fp = F["pregame_gt30"]["folds"].get(fold, {})
    fl = F["late_pregame_0_30"]["folds"].get(fold, {})
    train = {"F1": "F1 (descriptive)", "F2": "F1", "F3": "F1+F2"}[fold]
    dates = {"F1": "Dec 3-10", "F2": "Dec 11-17", "F3": "Dec 18-25"}[fold]
    A(f"| {fold} | {train} | {dates} | {fp.get('n_candidates',0):,} | {fl.get('n_candidates',0):,} | {fp.get('dates','NA')} | {fp.get('gids','NA')} |")
A("")

# ---------------------------------------------------------------- 2
A("## 2. Microstructure features and proxies")
A("")
A("- **Volume-weighted microprice**: `P_micro = (Bid*AskSize + Ask*BidSize)/(BidSize+AskSize)` using side-specific top-of-book prices and displayed sizes; `S_micro = P_micro - mid` (cents). V1 requires `model_p - P_micro > 0` and `S_micro > 0` (buy-side upward pressure).")
A("- **L2 VWAP for target sizes ($5, $25, $100, $250)**: the archive stores only top-of-book sizes, so the primary VWAP is exact at the best ask and extrapolates unobserved deeper levels at +1c steps with flat size equal to the displayed top ask size (cap 0.995). Sensitivity uses geometric decay 0.5 per level. Mean VWAP($25) minus ask = 4.98c; median top-of-book fill fraction for $25 = 68.2%; 4.8% of $25 orders hit the 0.995 cap. V2 requires `model_p > VWAP_25 + exact taker fee`.")
A("- **Kyle's lambda (snapshot-cadence proxy)**: per ticker-side, tick-rule signed flow `Q = sign(dmid) * max(dvol,0)/1000` and rolling regression `dmid = lambda*Q + eps` over the last 4 valid snapshot transitions (~2h). Fragile regime = `lambda > train-fold p85` AND `R^2 > 0.15`. Train-only p85 thresholds: Pregame F2 3.333 / F3 3.000; Late Pregame F2 2.425 / F3 2.291. Lambda is non-null for 19.0% of Pregame and 37.5% of Late Pregame model-positive entries (many tickers have fewer than 2 prior transitions).")
A("- **Burst/cascade and depth-pull proxies**: burst flag = snapshot volume increment > 2x trailing 4-snapshot mean OR Fano branching proxy > 0.8; depth-pull = top-of-book depth drop >40% with matching volume change <10% of pulled contracts (top-1 only; top-3 is not in the archive). Rates among pooled OOS candidates: Pregame depth-pull 16.1%, burst 22.5%, fragile lambda 2.6%; Late Pregame 27.9%, 37.2%, 5.5%.")
A("- **Trade-tape diagnostics (`ess001_trades.parquet`)**: 733,561 non-block prints, 596 tickers, 8 series, 2025-04-17 to 2026-12-17. Trade-level 60s/300s Kyle's lambda and Hawkes clustering were computed, but overlap with the Dec-2026 entry universe is only 20 entries across 5 tickers and `lambda_300s` is null on the overlap; tape Hawkes proxies saturate >0.8 (92-100% of tickers per series) because prints are sparse and bursty. Tape features are diagnostic only and are not used in any formal gate.")
A("")

# ---------------------------------------------------------------- 3
A("## 3. Walk-forward evaluation and baselines")
A("")
A("- Candidate universe: model_p not null and `model_p > mid` (naive midprice model-positive). Variants are causal gates on the same entry snapshot; no model refit. Thresholds for V3 are fit only on prior folds (F1 -> F2; F1+F2 -> F3).")
A("- **Variants**: B0 baseline (all candidates); V1 microprice fair-edge gate; V2 L2 VWAP($25) net-of-fee gate; V3 lambda+depth-pull+burst adverse-selection veto; V4 = V1 & V2 & not V3; V4_core = V1 & V2 & not (fragile lambda or depth pull), burst veto removed (sensitivity). V2 size sensitivity at $5/$100/$250 is reported separately.")
A("- **Execution models**: (a) taker at real Kalshi ask + exact ceil taker fee (0.07); (b) taker at L2 VWAP($25) + exact taker fee; (c) passive maker at bid, filled only if strict future minimum ask <= bid before tip (`maker_fill_simulator` rule), exact ceil maker fee (0.0175). Fill-conditional ROI, fill rate, unconditional EV and fill adverse selection are reported separately. No synthetic/ask-translated rows are used.")
A("- **Markouts**: +30m and +60m nearest-snapshot mid markouts are computed. 15s/30s/60s/120s/300s markouts are **NOT ESTIMABLE** from the ~30-40 minute quote archive (median next-snapshot gap 39.3 min); the 30m markout is the closest available proxy for the requested 120s adverse-selection markout and is labelled as such. Late Pregame has no post-entry snapshot markout and no maker-fill simulation.")
A("- **Inference**: game- and ET-date-clustered bootstrap (B=1000) for ROI(variant)-ROI(baseline) deltas and ROI<=0; cluster t-statistics; BH and Holm multiplicity over 40 formal OOS tests; pass^2 = improvement in both F2 and F3; log-wealth at f=1% bankroll per trade and peak-to-trough max drawdown.")
A("")

# ---------------------------------------------------------------- 4
A("## 4. Results - Pregame T-180 (>30m), pooled OOS F2+F3")
A("")
pc = F["pregame_gt30"]["pooled_oos"]
A(f"Pooled OOS: {pc['n_candidates']:,} model-positive candidates, {pc['dates']} dates, {pc['gids']} games. Gate rates: V1 {pct(pc['gate_info']['v1_rate'])}, V2 {pct(pc['gate_info']['v2_rate'])}, fragile lambda {pct(pc['gate_info']['fragile_lambda_rate'])}, depth-pull {pct(pc['gate_info']['depth_pull_rate'])}, burst {pct(pc['gate_info']['burst_rate'])}.")
A("")
A("### 4.1 Taker execution (real ask and L2 VWAP25), equal 1 contract per entry")
A("")
A("| Variant | n | Retention | Hit | Ask ROI | Ask dROI CI (game) | p(delta<=0) | t(game) | t(date) | VWAP25 ROI | +30m mid markout (c) |")
A("|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|")
for v in ["B0_baseline", "V1_microprice_gate", "V2_l2_vwap_net_gate", "V3_lambda_depthpull_veto", "V4_combined", "V4_core_no_burst"]:
    ca = pc["variants"][v]["taker_ask"]
    cv = pc["variants"][v]["taker_vwap25"]
    db = ca.get("delta_boot", {}).get("gid", {})
    A(f"| {v} | {ca['n_selected']:,} | {pct(ca['retention'])} | {f(ca['hit_rate'],3)} | {pct(ca['roi'])} | {ci(db.get('ci_delta'),4,True)} | {f(db.get('p_delta_le0'),3)} | {f(ca.get('t_gid'),2)} | {f(ca.get('t_date'),2)} | {pct(cv.get('roi'))} | {f(ca.get('markout30_mid_c'),2)} |")
A("")
A("Baseline notation: `dROI` compares the variant with B0 on the same fold/pooled universe; B0 is the reference row. V1 and V2 significantly reduce taker-ask losses (V1 delta +2.10pp, game CI [+0.39, +3.80]pp, p=0.012; V2 delta +2.04pp, p=0.009) and V2's VWAP gate cuts VWAP25 losses from -12.12% to -3.49% (delta +8.63pp, p=0.001), but absolute net OOS ROI stays negative in every case. V3 is worse than baseline. V4 and V4_core improve relative ROI but fail the absolute-ROI, t-stat and volume-retention gates. Taker-ask log-wealth (f=1% per selected trade) and max drawdown: B0 -13.95 / 100.0%; V1 -3.73 / 99.1%; V2 -5.17 / 99.7%; V3 -9.90 / 100.0%; V4 -0.84 / 67.0%; V4_core -0.37 / 69.3%.")
A("")
A("### 4.2 Passive maker at bid (strict pre-tip future min ask <= bid hair-cut, maker fee 0.0175)")
A("")
A("| Variant | n | Fills | Fill rate | y_all | y_fill | ROI fill | Uncond EV (c/entry) | AS hit vs all (pp) | AS markout30 (c) | t fill (game) | log growth | max drawdown |")
A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for v in ["B0_baseline", "V1_microprice_gate", "V2_l2_vwap_net_gate", "V3_lambda_depthpull_veto", "V4_combined", "V4_core_no_burst"]:
    cm = pc["variants"][v]["maker_bid"]
    w = cm.get("wealth", {})
    A(f"| {v} | {cm['n_known']:,} | {cm['n_fills']:,} | {pct(cm['fill_rate'])} | {f(cm['hit_all'],3)} | {f(cm['hit_fill'],3)} | {pct(cm['roi_fill'])} | {f(cm['uncond_ev_cents_per_entry'],2)} | {f(cm['adverse_hit_vs_all_pp'],2)} | {f(cm['adverse_markout30_c'],2)} | {f(cm.get('t_fill_gid'),2)} | {f(w.get('log_growth'),3)} | {pct(w.get('max_drawdown'),1)} |")
A("")
A("Baseline maker fills are adverse-selected: fill rate 17.2%, hit rate on fills 43.1% vs 45.4% all entries (AS hit -2.24pp); filled trades earn -5.33% net of maker fee. V4's point estimates look better on fills (fill rate 13.0%, y_fill 57.0%, AS hit +1.19pp) but only 228 fills, ROI_fill -0.73%, t_fill(game) -0.12, and its markout30 AS improvement (-0.75c vs baseline -0.84c) is small and not significant. V4_core has 399 fills, ROI_fill +0.69%, t_fill 0.14 and AS markout30 -0.79c; it fails the volume and t-stat gates.")
A("")
A("### 4.3 Fold consistency (pass^2)")
A("")
A("| Variant | Taker ask ROI F1 | F2 | F3 | Pass^2 ask | Taker VWAP25 ROI F1 | F2 | F3 | Maker ROI fill F1 | F2 | F3 | Maker AS markout30 F1 | F2 | F3 |")
A("|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for v in ["B0_baseline", "V1_microprice_gate", "V2_l2_vwap_net_gate", "V3_lambda_depthpull_veto", "V4_combined", "V4_core_no_burst"]:
    f1 = F["pregame_gt30"]["folds"]["F1"]["variants"][v]
    f2 = F["pregame_gt30"]["folds"]["F2"]["variants"][v]
    f3 = F["pregame_gt30"]["folds"]["F3"]["variants"][v]
    a2 = f2["taker_ask"].get("roi"); a3 = f3["taker_ask"].get("roi")
    b2 = F["pregame_gt30"]["folds"]["F2"]["variants"]["B0_baseline"]["taker_ask"].get("roi")
    b3 = F["pregame_gt30"]["folds"]["F3"]["variants"]["B0_baseline"]["taker_ask"].get("roi")
    pass2 = "yes" if (a2 is not None and a3 is not None and b2 is not None and b3 is not None and a2 > b2 and a3 > b3) else "no"
    A(f"| {v} | {pct(f1['taker_ask'].get('roi'))} | {pct(a2)} | {pct(a3)} | {pass2} | {pct(f1['taker_vwap25'].get('roi'))} | {pct(f2['taker_vwap25'].get('roi'))} | {pct(f3['taker_vwap25'].get('roi'))} | {pct(f1['maker_bid'].get('roi_fill'))} | {pct(f2['maker_bid'].get('roi_fill'))} | {pct(f3['maker_bid'].get('roi_fill'))} | {f(f1['maker_bid'].get('adverse_markout30_c'),2)} | {f(f2['maker_bid'].get('adverse_markout30_c'),2)} | {f(f3['maker_bid'].get('adverse_markout30_c'),2)} |")
A("")
A("Fold-level deltas (variant - baseline) in both F2 and F3 are positive in taker-ask ROI for V1, V2 and V4/V4_core, but F2/F3 net ROI stays negative for V1/V2 and the pooled cluster t-statistics are not >= 2.0. V4's maker default final fold is positive but F1/F2 are negative, and the F2/F3 maker fill counts are small (127 and 101 fills).")
A("")

A("### 4.4 Late Pregame (0-30m) pooled OOS F2+F3")
A("")
pl = F["late_pregame_0_30"]["pooled_oos"]
A(f"Pooled OOS: {pl['n_candidates']:,} model-positive candidates, {pl['dates']} dates, {pl['gids']} games. Maker-fill and +30m markouts are not estimable here (last pre-tip snapshot).")
A("")
A("| Variant | n | Retention | Hit | Ask ROI | Ask dROI CI (game) | p(delta<=0) | t(game) | t(date) | VWAP25 ROI |")
A("|---|---:|---:|---:|---:|---|---:|---:|---:|---:|")
for v in ["B0_baseline", "V1_microprice_gate", "V2_l2_vwap_net_gate", "V3_lambda_depthpull_veto", "V4_combined", "V4_core_no_burst"]:
    ca = pl["variants"][v]["taker_ask"]; cv = pl["variants"][v]["taker_vwap25"]
    db = ca.get("delta_boot", {}).get("gid", {})
    A(f"| {v} | {ca['n_selected']:,} | {pct(ca['retention'])} | {f(ca['hit_rate'],3)} | {pct(ca.get('roi'))} | {ci(db.get('ci_delta'),4,True)} | {f(db.get('p_delta_le0'),3)} | {f(ca.get('t_gid'),2)} | {f(ca.get('t_date'),2)} | {pct(cv.get('roi'))} |")
A("")
A("Late Pregame mirrors Pregame: V2 improves both ask and VWAP25 ROI relative to baseline (ask delta +1.60pp, p=0.010; VWAP25 delta +13.04pp, p=0.001) but net OOS ROI stays negative; V4 retention is only 8.6% (86% volume starvation). No late-pregame variant passes the gate, and the V4_core taker ROI is -2.45%.")
A("")
A("### 4.5 V2 target-size sensitivity (Pregame T-180 pooled OOS)")
A("")
A("| V2 size | n | Retention | Ask ROI | VWAP25 ROI | p(delta ask) | p(delta VWAP25) |")
A("|---|---:|---:|---:|---:|---:|---:|")
for label, v in [("$5", "S_V2_5"), ("$25 (primary)", "V2_l2_vwap_net_gate"), ("$100", "S_V2_100"), ("$250", "S_V2_250")]:
    c = pc["variants"][v]["taker_ask"]; cv = pc["variants"][v]["taker_vwap25"]
    A(f"| {label} | {c['n_selected']:,} | {pct(c['retention'])} | {pct(c.get('roi'))} | {pct(cv.get('roi'))} | {f(c.get('delta_boot',{}).get('gid',{}).get('p_delta_le0'),3)} | {f(cv.get('delta_boot',{}).get('gid',{}).get('p_delta_le0'),3)} |")
A("")
A("Larger target sizes keep fewer candidates (retention 42% at $100, 33% at $250); all sizes remain net-negative on OOS ROI.")
A("")

# ---------------------------------------------------------------- 5
A("## 5. Multiplicity, frozen evaluator, blind recompute and sanctioned maker audit")
A("")
mt = J["multiplicity_tests"]
A(f"- Multiplicity over {mt['n_tests']} formal OOS tests (regime x variant x execution): minimum BH q = {f(mt['min_q_bh'],4)}; the lowest-q tests are the V2/V4/V4_core/V2-size taker-VWAP25 delta-ROI improvements (all p_cons=0.001, q=0.0033, Holm=0.040). These are improvements relative to the negative baseline, not positive absolute ROI; no test supports an EDGE claim.")
A("- Frozen evaluator (canonical flat-$1 taker-ask, exact fees; OOS Pregame F2+F3). Flat-$1 stake weights low-priced entries more heavily than the equal-1-contract ROI above, so absolute ROI is more negative: ")
A("")
A("| Variant | n | Hit | Brier | Log-loss | ROI post-fee | Cluster 95% CI | p(ROI<=0) |")
A("|---|---:|---:|---:|---:|---:|---|---:|")
for v in ["B0_baseline", "V1_microprice_gate", "V2_l2_vwap_net_gate", "V3_lambda_depthpull_veto", "V4_combined"]:
    fe = J["frozen_eval"].get(v, {})
    if fe.get("status") == "ok":
        A(f"| {v} | {fe.get('n')} | {f(fe.get('hit_rate'),3)} | {f(fe.get('brier'),4)} | {f(fe.get('log_loss'),4)} | {pct(fe.get('roi_post_fee'))} | {ci(fe.get('roi_post_fee_boot95_cluster'),4,True)} | {f(fe.get('p_value_roi_post_fee_le0'),3)} |")
A("")
bl = J.get("blind_recompute", {})
A(f"- Blind recompute on V4 OOS predictions: **{bl.get('result')}** (exit {bl.get('exit_code')}). Metrics reproduce exactly; the blind gate notes `brier_skill_vs_market = -0.062` (model does not beat market price on Brier), so the study is not promotable.")
A("- Guardrail 3: `maker_fill_simulator.py` was run against `fbq404_work/shadow_sim.parquet` (9,989 rows, 10 ET dates; ET slate_date recomputed from tip_ts, 9 rows differ; 10 dates < 15-date coverage gate, diagnostic only):")
A("")
sh = J["shadow_maker_audit"]
A("| Ask band | Policy | n | Fills | Fill rate | y_fill | AS hit vs all (pp) | AS game CI (pp) | ROI fill (maker fee) | ROI game CI |")
A("|---|---|---:|---:|---:|---:|---:|---|---:|---|")
for band, cell in sh["cells"].items():
    for pol in ["bid", "bid1c"]:
        x = cell.get(pol)
        if not x:
            continue
        A(f"| {band} | {pol} | {x['n']:,} | {x['n_fill']:,} | {pct(x['fill_rate'])} | {f(x['y_fill'],3)} | {f(x['adverse_vs_all_pp'],2)} | {ci(x['adverse_vs_all_pp_ci_gid'],2)} | {pct(x['roi_fill_ceil'])} | {ci(x['roi_fill_ci_gid'],4,True)} |")
A("")
A("Shadow ALL/bid fill rate 12.6%, E[y|fill] 0.527, AS vs all +2.13pp (game CI [-1.56, +5.21]pp), ROI fill -0.97%. Our panel's strict future-min-ask rule on Pregame T-180 gives baseline fill rate 17.2%, E[y|fill] 0.431 vs E[y|all] 0.454 (AS -2.24pp) and 30m fill markout AS -0.84c. The fill haircut and adverse selection are therefore priced explicitly; no maker ROI/EDGE claim is made.")
A("")

# ---------------------------------------------------------------- 6
A("## 6. PASS/FAIL promotion verdict")
A("")
A("Gate (predeclared): PASS only if V4 or a sub-variant (a) improves net OOS ROI versus baseline in both F2 and F3 and pooled with cluster p<=0.05 and conservative t>=2.0 after realistic fill-rate/fee haircut, (b) reduces 120s adverse-selection markout (proxy: 30m fill markout AS) across folds, (c) retains >=50% of executable candidate volume, and (d) clears BH q<=0.05. 120s markout and live L2 are not estimable from the local archive; the 30m proxy is used and live is excluded from any pass.")
A("")
A("| Variant | Fail reasons | Pass? |")
A("|---|---|---|")
A("| V1 microprice gate | Taker ask ROI -2.36% (t -1.56); maker fill ROI -0.62% (t -0.16); retention 48.5% (<50% by a small margin); delta vs baseline significant but absolute ROI negative | NO |")
A("| V2 L2 VWAP net gate | Taker ask ROI -2.42% (t -1.56); VWAP25 ROI -3.49% (t -2.28); maker fill ROI -2.59%; retention 54.5%; absolute ROI negative | NO |")
A("| V3 lambda+depth-pull veto | Taker ask ROI -5.45% (worse than baseline); maker fill ROI -7.03%; AS markout not improved across folds | NO |")
A("| V4 combined | Retention 15.2% (starves volume by 84.8%); taker ask ROI -2.27% (delta-ROI CI [-1.13, +5.62]pp vs baseline, p=0.106/0.138; t -1.06); maker fill ROI -0.73% (t -0.12, 228 fills); AS markout improvement not significant | NO |")
A("| V4_core (no burst) | Taker ask ROI +0.10% with cluster t 0.05 (<2.0); retention 21.9% (<50%); maker fill ROI +0.69% (t 0.14, 399 fills) | NO |")
A("| Any late-pregame variant | All ask/VWAP25 ROI negative; V4 retention 8.6%; maker not estimable | NO |")
A("| Live in-game L2 | Not estimable (0 live quote rows; joined live ladders have no sizes and no model_p) | NOT ESTIMABLE |")
A("")
A("**Final verdict: NO EDGE.** The microstructure gates demonstrably improve execution quality versus naive midprice entry (V1/V2 reduce taker losses; V2's VWAP net-of-fee gate removes the worst depth-cost entries), but none turns net OOS ROI positive with statistical significance while keeping executable volume. The combined V4 gate is too selective and starves volume, and the live regime cannot be tested on the local archive.")
A("")

# ---------------------------------------------------------------- 7
A("## 7. Caveats and limitations")
A("")
for x in d["not_estimable"]:
    A(f"- {x}")
A("- The quote archive is ~30-40 minute snapshots (median next-snapshot gap 39.3 min), not an L2 tick stream; queue position, cancels, and top-3 depth are not observable. L2 VWAP and depth-pull are therefore explicit proxies, and all snapshot-level lambda/R^2 values use tick-rule signed volume over ~2h windows rather than 60s/300s trade regressions.")
A("- The shadow maker audit covers 10 ET dates (<15-date guardrail coverage); it is secondary and is not used for any claim. The 9 slate_date rows that differed from the original UTC-derived date were recomputed in ET.")
A("- The model_p signal is from the archive serving adapter; `model_p` is side-specific. Its mean calibration matches realized hit rates (yes 0.3848 vs 0.3852; no 0.6152 vs 0.6148), but the model does not beat the market on Brier in the frozen evaluator.")
A("- No NBA/NHL game lines, NFL, or live in-game model_p are available; results apply to NBA/NHL player props and NCAAB game lines in Dec 2026.")
A("- All results are paper simulation only; no orders were placed and no trading APIs were called.")
A("")

# ---------------------------------------------------------------- 8
A("## 8. Reproduction and artifacts")
A("")
A(f"- Scripts: `research/freebuff_runs/xres040_work/build_panel.py`, `tape_micro.py`, `analysis.py`, `make_report.py`.")
A(f"- Compact outputs: `research/freebuff_runs/{STEM}.md`, `research/freebuff_runs/{STEM}.json`, `research/freebuff_runs/xres040_work/eval/*.eval.json`, `build_summary.json`, `tape_summary.json`.")
A("- Raw prediction CSVs and intermediate panel parquets were deleted after the frozen evaluator/blind recompute completed; no shared input parquet/database or other-study file was modified.")
A("- Safety: no SQLite database/WAL opened or written; no live processes touched; no bets or trading APIs; no credentials read; no git commit/push.")
A("")

out = HERE / f"{STEM}.md"
with open(out, "w") as fh:
    fh.write("\n".join(L))
print("wrote", out, len(L), "lines")
