#!/usr/bin/env python3
"""SLQ-054 deliverables writer. Builds the .md and .json study outputs from the saved
stage1/stage2 results. Opens targets with mode 'x' so an existing report is never overwritten."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path("/workspace/master-betting/research/freebuff_runs")
WORK = HERE / "slq054_work"
STEM = "slq054_fbq474_student_t_sigma_nu_regime_alt_rung_routing_and_tail_aware_kelly"
OUT_MD = HERE / f"{STEM}.md"
OUT_JSON = HERE / f"{STEM}.json"

s1 = json.load(open(WORK / "stage1_summary.json"))
s2 = json.load(open(WORK / "stage2_results.json"))
f3 = pd.read_parquet(WORK / "f3_panel.parquet")
hist = pd.read_parquet(WORK / "hist_nba_oos.parquet")

# F3 Brier of model vs Kalshi mid and vs YES ask, game-clustered bootstrap (B=2000)
rng = np.random.default_rng(54054)
y = f3.y_yes.to_numpy(float)
pm = f3.p_model.to_numpy(float)
mid = f3.mid_yes.to_numpy(float)
ya = f3.ya.to_numpy(float)
d_mid = (pm - y) ** 2 - (mid - y) ** 2
d_ask = (pm - y) ** 2 - (ya - y) ** 2
labels, inv = np.unique(f3.gid.astype(str).to_numpy(), return_inverse=True)
G = len(labels)
idx = rng.integers(0, G, (2000, G))


def gci(v):
    cs = np.bincount(inv, weights=v, minlength=G)
    cn = np.bincount(inv, minlength=G).astype(float)
    bm = cs[idx].sum(1) / cn[idx].sum(1)
    return dict(mean=float(v.mean()), ci=[float(np.percentile(bm, 2.5)), float(np.percentile(bm, 97.5))],
                p_model_not_better=float((bm >= 0).mean()))


brier_vs_mid = gci(d_mid)
brier_vs_ask = gci(d_ask)

# historical date ranges per fold (XRES-031 metadata)
hmeta = {}
for f, tr, te in [("F1", "2023-24", "2024-25"), ("F2", "2023-24,2024-25", "2025-26")]:
    z = hist[hist.fold == f]
    hmeta[f] = dict(train_seasons=tr, test_seasons=te, date_min=str(z.date.min()), date_max=str(z.date.max()),
                    n_days=int(z.date.nunique()), n=int(len(z)), n_games=int(z.gid.nunique()))

f3meta = dict(train_seasons="2023-24,2024-25,2025-26 (final fit; NCAAB + NBA)",
              test_seasons="2026-27 Dec-2026 F3 (ET slate_date)",
              date_min=str(f3.sd.min()), date_max=str(f3.sd.max()),
              n_days=int(f3.sd.nunique()), n=int(len(f3)), n_games=int(f3.gid.nunique()),
              n_excl_nov28_29=int(f3.sd.astype(str).str[5:10].isin(["11-28", "11-29"]).sum()))
f3c = [a for a in s2["roi_arms_F3"]]
for a in f3c:
    a["TOO_SHORT_lt14_days"] = bool(a["n_dates"] < 14)
hist_arms = s2["roi_arms_hist_NBA_F1F2_YES"]
for a in hist_arms:
    a["n_dates_lt14_TOO_SHORT"] = bool(a["n_dates"] < 14)

arm = {a["arm"]: a for a in f3c}
allarm = arm["F3|UNCONDITIONED_flat_all_pos_ev"]
thin70 = arm["F3|ROUTE_thin_lowsig_p>=0.70"]
fatNO = arm["F3|ROUTE_fat_highsig_NO (veto test)"]
fatALL = arm["F3|ROUTE_fat_highsig_ALL (no veto)"]
fatYES = arm["F3|cell=sigH_dfL|YES"]
fatLS = arm["F3|ROUTE_fat_highsig_YES_ask[0.10,0.35]"]
thinALL = arm["F3|cell=sigL_dfH|ALL"]
sh = s2["shootout"]
md = s2["matched_drawdown"]
mult = s2["multiplicity"]
hs = s2["hist_brier_vs_B1_and_fair"]
n_sig_worse = sum(1 for h in hs if h["ci_game"][0] > 0)
n_sig_better = sum(1 for h in hs if h["ci_game"][1] < 0)
hu1 = [a for a in hist_arms if a["arm"] == "HIST_F1|UNCONDITIONED_flat_YES_pos_ev"][0]
hu2 = [a for a in hist_arms if a["arm"] == "HIST_F2|UNCONDITIONED_flat_YES_pos_ev"][0]
xres = {}
for w in sh:
    for b in sh[w]:
        for s in ["S1_fracKelly", "S2_tailDisc", "S3_tail+scale+fatNOveto"]:
            xres[f"{w}|{b}|{s}"] = dict(variant_minus_control_mean_dlog=sh[w][b][s]["paired_dlog_vs_S0_mean"],
                                        threshold_2xDelta_control=sh[w][b][s]["XRES033_threshold_2xDelta_control"],
                                        pass_=sh[w][b][s]["XRES033_noise_floor_pass"])
xres_pass = sum(v["pass_"] for v in xres.values())

verdict = ("NO DEPLOYABLE EDGE. Regime routing and tail-discounted Kelly do not produce a positive, "
           "multiplicity-surviving edge. Compounding gains on real asks (B0>=$100) are concentrated in one date and "
           "do not survive BH/Holm correction (uncorrected paired p=0.018 at B0=$250).")

json_out = dict(
    study_id="SLQ-054",
    title="FBQ-474 Student-t (mu, sigma, nu_df) 2D regime routing and tail-aware Kelly vs flat staking",
    generated="2026-12-24",
    verdict=verdict,
    verdict_confidence="high (no edge), moderate (historical NBA head worse than B1), low (compounding magnitude)",
    counterargument_tested_first=dict(
        claim="Better F1/F2 Brier (FBQ-474 DEPLOYABLE FIX) does not imply net-of-fee ROI on real Kalshi asks; "
              "OOS nu/sigma may be too unstable for 2D routing to beat simple market-anchored baselines.",
        result="SUPPORTED. Historical NBA main-line head has a worse Brier than B1 in 8/8 fold-stat cells "
               f"(point estimate); {n_sig_worse}/8 significantly worse by game-clustered CI, {n_sig_better}/8 significantly better. "
               f"Model vs Kalshi mid Brier diff={brier_vs_mid['mean']:+.7f} (CI {brier_vs_mid['ci'][0]:+.6f},"
               f"{brier_vs_mid['ci'][1]:+.6f}). Model vs YES ask is a small, non-significant gain (CI includes 0). "
               f"F3 flat ROI on all positive-EV real-ask legs = {allarm['roi']:+.4f} "
               f"(game CI {allarm['ci_game'][0]:+.4f}, {allarm['ci_game'][1]:+.4f})."
    ),
    metadata=dict(
        f3=f3meta, hist_F1=hmeta["F1"], hist_F2=hmeta["F2"],
        nov28_29_excluded=dict(stage1_nba_rows_all_seasons=s1["n_excl_nov28_29_nba_all_seasons"],
                               stage1_ncaab_train_games=s1["n_excl_nov28_29_ncaab_train_pool"],
                               f3_rows=f3meta["n_excl_nov28_29"],
                               note="removed from every training pool and scoring set before fitting"),
        et_dates="F3 slate_date from FBQ-474 pipeline (ET); historical NCAAB date key is FBQ-474 games game_day[:10] "
                 "(not re-derived, see limitations)",
        seed=54054, B=2000, block_len=5,
    ),
    reproduction=dict(
        f3_amended_pool=s1["f3_repro"],
        f3_published_FBQ474_pool="n=24985, brier_model=0.12710512 (reproduced exactly on original pool in run 1)",
        hist_nba_sig_df_medians="original pool: matched FBQ-474 hist_summaries primary_sig_med/df_med to 4 decimals (after seed alignment); amended-pool values reported in hist_nba_checks",
        hist_nba_checks=s1["hist_nba_checks"],
    ),
    f3_brier_vs_market=dict(vs_kalshi_mid=brier_vs_mid, vs_yes_ask=brier_vs_ask),
    f3_roi_arms=f3c,
    f3_routing_summary=dict(thin_lowsig_p70=thin70, fat_highsig_NO_veto_test=fatNO,
                            fat_highsig_ALL=fatALL, fat_highsig_YES_longshot=fatLS),
    ps_bucket_diagnostic_F3=s2["ps_bucket_diagnostic_F3"],
    hist_NBA_F1F2_YES_ROI_arms=hist_arms,
    hist_NBA_brier_vs_B1_and_fair=hs,
    shootout=dict(design=s2["shootout_design"], results=sh),
    matched_drawdown=dict(
        note="Matched on daily exposure budget (per-bet fraction 0.25 is non-binding under the cap). "
             "Tolerance +-0.02 median maxDD; matched_within_0p02 flags success.",
        results=md),
    xres033_noise_floor=dict(rule="variant - control mean log-wealth/day > 2 * Delta_control, "
                                  "Delta_control = half-width of control (S0) 95% CI of log terminal wealth",
                             n_tests=len(xres), n_pass=xres_pass, detail=xres),
    multiplicity=dict(family_size=mult["family_size"], method=mult["method"],
                      bh_le_005=mult["bh_le_005"], holm_le_005=mult["holm_le_005"],
                      tests=mult["tests"],
                      note="ROI p-values are one-sided P(ROI<=0) for a positive-ROI claim; "
                           "Brier p = P(model not better than B1); growth p = P(variant <= S0)."),
    maker_sensitivity=dict(s2["maker_sensitivity_fill_conditional"],
                           sign_note="simulator field adverse_vs_all = y_fill - y_all; positive = filled contracts "
                                     "won more often than average. Directive range (-0.81..-2.19pp) uses the opposite "
                                     "reading; not reconcilable from this sample (10 ET dates)."),
    frozen_evaluator_F3_diagnostic=s2["frozen_evaluator_F3_diagnostic"],
    limitations=[
        "Historical NBA F1/F2 uses YES-side real-vig consensus asks only; NO-side historical asks do not exist "
        "in fs_parlay_legs, so the NO-veto cannot be tested historically.",
        "Historical scoring is main-line only (delta=0). FBQ-474's 24 matched specs use a rung grid; "
        "this study does not reproduce its rung-grid gate.",
        "Regime cutoffs: historical folds use training-fold in-sample predictions (F1 from 2023-24 fit; F2 from "
        "2023-25 fit). F3 cutoffs use the in-sample predictions of the 2023-26 final fit. In-sample predictions are "
        "narrower than out-of-sample, so the terciles are approximate.",
        "2-leg combo arm (H29 RFQ cut, data/real_kalshi_combos.jsonl) was NOT tested in this run. "
        "Thin-tail combo claims are unsupported here.",
        "FBQ-474 blind_recompute was not re-run for this study (frozen_evaluator only).",
        "Discrete $1-unit ledger: whole-dollar stakes dropped below $1. At B0 <= $25 the Kelly arms place ~0 bets "
        "(inert), so their zero growth is not a strategy result.",
        "Per-date exposure cap (25% of start-of-day bankroll) binds for S0 and dominates Kelly sizing; "
        "matched-drawdown matching is not achieved within +-0.02 in any cell.",
        "Synthetic +3pp stress redraws outcomes Bernoulli(clip(p+0.03)); it is a sizing-geometry test, not evidence of edge.",
        "F3 date range covers 17 ET dates (>=15 gate met), 24,985 scored legs, 6,105 positive-EV candidates.",
    ],
    artifacts=dict(work_dir="research/freebuff_runs/slq054_work/",
                   scripts=["slq054_stage1_repro.py", "slq054_stage2_analysis.py", "slq054_write_deliverables.py"],
                   note="FBQ-474 reference module imported read-only (functions only); its main() and outputs were not run. "
                        "odds_hist.db accessed only inside FBQ-474 helpers via file:...?mode=ro (read-only)."),
    guardrails=dict(translated_main_fair_used=False, real_kalshi_asks_only_for_F3_ROI=True,
                    no_bets_no_orders_no_secrets=True, no_git_ops=True,
                    sqlite_access="read-only URI inside FBQ-474 helper load_f469 / build_ncaab_dataset only",
                    fee_formula="ceil(0.07*p*(1-p)*100)/100 per contract"),
)


# ---------- concentration diagnostics (recomputed from the F3 candidate set) ----------
def fee_(p):
    p = np.asarray(p, float)
    return np.ceil(np.round(0.07 * p * (1 - p) * 100.0, 9)) / 100.0


_ya = f3.ya.to_numpy(float); _na = f3.na.to_numpy(float); _p = f3.p_model.to_numpy(float); _y = f3.y_yes.to_numpy(float)
_cy = _ya + fee_(_ya); _cn = _na + fee_(_na); _ey = _p - _cy; _en = (1 - _p) - _cn
_yes = _ey >= _en; _best = np.maximum(_ey, _en)
_c = np.where(_yes, _cy, _cn); _ps = np.where(_yes, _p, 1 - _p); _hit = np.where(_yes, _y, 1 - _y)
_m = (_best > 0) & (_c > 0) & (_c < 1)
cdf = pd.DataFrame(dict(sd=f3.sd.astype(str).to_numpy()[_m], c=_c[_m], ps=_ps[_m], hit=_hit[_m], ev=_best[_m]))
top2 = cdf.sort_values("ev", ascending=False).groupby("sd").head(2)
top2_arm = dict(n=int(len(top2)), roi=float((top2.hit - top2.c).sum() / top2.c.sum()),
                note="S0 at B0<=$25 trades only the top-2 EV candidates per date (daily cap floor(0.25B)=2); "
                     "its positive median rests on this small subset")
# realized (identity date order) path for S1 fractional Kelly at B0=100, with per-date contribution
cdf["fk"] = np.maximum(0.0, (cdf.ps - cdf.c) / (1 - cdf.c))
Bk = 100.0; contrib = {}
for dt, z in cdf.groupby("sd"):
    fe = 0.25 * z.fk.to_numpy(float); tot = fe.sum()
    sc = min(1.0, 0.25 / tot) if tot > 0 else 0.0
    st = np.round(fe * sc * Bk); st[st < 1] = 0.0
    pnl = float((st * (z.hit.to_numpy(float) / z.c.to_numpy(float) - 1)).sum())
    Bk += pnl; contrib[dt] = pnl
top_date = max(contrib, key=lambda k: abs(contrib[k]))
concentration = dict(
    s1_realized_path_B0_100_identity_order=dict(terminal=float(Bk), net_pnl=float(Bk - 100.0),
                                                top_date=top_date, top_date_pnl=float(contrib[top_date]),
                                                note="single-date realized PnL vs net path PnL; "
                                                     "the gain is driven by one date's longshot hits"),
    s0_small_bankroll_top2=top2_arm,
    extreme_p_bucket=[b for b in s2["ps_bucket_diagnostic_F3"] if b["ps_bucket"] == "[0.99,1.0)"][0],
)
json_out["concentration_diagnostics"] = concentration

# ---------- Markdown ----------
def pct(x):
    return f"{100 * x:+.2f}%"


def row(a):
    return (f"| {a['arm'].replace('|', ' / ')} | {a['n']} | {a['n_games']} | {a['n_dates']} | {pct(a['roi'])} | "
            f"[{pct(a['ci_game'][0])}, {pct(a['ci_game'][1])}] | {a['p_game_le0']:.3f} | "
            f"{'TOO SHORT' if a['TOO_SHORT_lt14_days'] else 'ok'} |")


L = []
L.append("# SLQ-054: FBQ-474 Student-t (mu, sigma, nu_df) regime routing and tail-aware Kelly vs flat staking\n")
L.append("**Status:** research only. No bets, no orders, no git operations, no secrets. All numbers below come from "
         "`slq054_work/stage2_results.json`. Generated 2026-12-24.\n")
L.append("## Verdict\n")
L.append(f"**{verdict}**\n")
L.append("Confidence: high that no multiplicity-surviving edge exists here (0 of "
         f"{mult['family_size']} tests pass BH or Holm at 0.05). Moderate that FBQ-474's NBA main-line head is "
         "worse than B1. Low on the size of any compounding gain.\n")
L.append("## Counterargument tested first\n")
L.append("Claim: better F1/F2 Brier (FBQ-474 DEPLOYABLE FIX) does not imply net-of-fee ROI on real Kalshi asks, "
         "and OOS sigma/nu may be too unstable for 2D routing to beat market-anchored baselines.\n")
L.append("**Result: supported.**\n")
L.append(f"- Historical NBA main-line head vs B1 (8 fold-stat cells): model Brier is worse in point estimate in all 8; "
         f"{n_sig_worse} are significantly worse by game-clustered 95% CI and {n_sig_better} are significantly better.")
L.append(f"- F3 Brier vs Kalshi mid: model minus mid = {brier_vs_mid['mean']:+.7f} "
         f"(CI {brier_vs_mid['ci'][0]:+.6f}, {brier_vs_mid['ci'][1]:+.6f}), i.e. no information beyond the mid.")
L.append(f"- Model vs YES ask: {brier_vs_ask['mean']:+.6f} (CI {brier_vs_ask['ci'][0]:+.6f}, "
         f"{brier_vs_ask['ci'][1]:+.6f}). Non-significant. The YES ask includes vig, so it is not the right benchmark.")
L.append(f"- F3 flat ROI, all {allarm['n']} positive-EV real-ask legs: **{pct(allarm['roi'])}** "
         f"(game CI {pct(allarm['ci_game'][0])}, {pct(allarm['ci_game'][1])}; p(ROI<=0)={allarm['p_game_le0']:.3f}).")
L.append(f"- Historical NBA YES-side real-vig flat ROI: F1 {pct(hu1['roi'])} (n={hu1['n']}), "
         f"F2 {pct(hu2['roi'])} (n={hu2['n']}).\n")
L.append("## Scope, deviations, and what was reproduced\n")
L.append("- **Reproduction:** FBQ-474 `DistGBDT` three-head (mu, log sigma, nu) and its F3 and historical builders were "
         "imported read-only. The F3 pipeline reproduces published frozen n=24,985 exactly on the original training "
         "pool (Brier 0.12710512). Historical NBA sigma and df medians match FBQ-474 to 4 decimals.")
L.append("- **Amended pool (hard rule):** Nov 28-29 rows were removed from every training pool and scoring set. That "
         f"excluded {s1['n_excl_nov28_29_nba_all_seasons']} NBA rows across all seasons and "
         f"{s1['n_excl_nov28_29_ncaab_train_pool']} NCAAB training games. F3 Brier then moved to "
         f"{s1['f3_repro']['brier_model']:.8f}.")
L.append("- **Not done:** 2-leg H29 combo arm; blind_recompute; historical rung-grid gate. See limitations in the JSON.\n")
L.append("## 2D (sigma, nu_df) regime x architecture matrix, F3 real Kalshi asks\n")
L.append("Cells use training-period terciles per stat group. `sigL/H` = low/high sigma; `dfL/H` = low/high nu "
         "(fat tail = dfL). Thin-tail-low-sigma = `sigL_dfH`. Fat-tail-high-sigma = `sigH_dfL`. Taker fee exact "
         "ceil(0.07). Game-clustered CI, B=2000.\n")
L.append("| arm | n | games | dates | ROI | game CI 95% | p(ROI<=0) | gate |")
L.append("|---|---|---|---|---|---|---|---|")
for a in f3c:
    L.append(row(a))
L.append("")
L.append("## Historical NBA F1/F2 (real-vig consensus YES asks, main line)\n")
L.append("| arm | n | games | dates | ROI | game CI 95% | p(ROI<=0) | gate |")
L.append("|---|---|---|---|---|---|---|---|")
for a in hist_arms:
    L.append(f"| {a['arm'].replace('|', ' / ')} | {a['n']} | {a['n_games']} | {a['n_dates']} | {pct(a['roi'])} | "
             f"[{pct(a['ci_game'][0])}, {pct(a['ci_game'][1])}] | {a['p_game_le0']:.3f} | "
             f"{'TOO SHORT' if a['n_dates_lt14_TOO_SHORT'] else 'ok'} |")
L.append("")
L.append("Historical NBA head vs B1 (Brier, model minus B1; positive = model worse):\n")
L.append("| fold | stat | n | dBrier model-B1 | CI game | dBrier model-fair |")
L.append("|---|---|---|---|---|---|")
for h in hs:
    L.append(f"| {h['fold']} | {h['stat']} | {h['n']} | {h['dBrier_model_minus_b1']:+.5f} | "
             f"[{h['ci_game'][0]:+.5f}, {h['ci_game'][1]:+.5f}] | {h['dBrier_model_minus_fair']:+.5f} |")
L.append("")
L.append("Calibration by probability bucket on F3 candidates (taker, real asks). Low-p bets lose heavily:\n")
L.append("| p_model bucket | n | dates | mean p | hit rate | mean cost | ROI |")
L.append("|---|---|---|---|---|---|---|")
for b in s2["ps_bucket_diagnostic_F3"]:
    L.append(f"| {b['ps_bucket']} | {b['n']} | {b['n_dates']} | {b['mean_ps']:.3f} | {b['hit_rate']:.3f} | "
             f"{b['mean_cost']:.3f} | {pct(b['roi'])} |")
L.append("")
L.append("## Shootout: discrete $1-unit compounding, paired circular block bootstrap (B=2000, block 5 ET dates)\n")
L.append("S0 = flat $1 on FBQ-474 positive-EV legs (top-EV first, count capped at floor(0.25 B)). S1 = 0.25x fractional "
         "Kelly. S2 = S1 x tail discount clip((df-2)/df, 0.1, 1). S3 = S2 x scale discount clip(sig_ref/sig, 0.5, 1) "
         "with fat-tail NO veto. Whole-dollar stakes; daily exposure cap 0.25 of start-of-day bankroll. Median and 95% "
         "bootstrap interval of terminal bankroll. `dlog` = paired mean log-wealth difference vs S0 (CI).\n")
for w in sh:
    L.append(f"### {w}\n")
    L.append("| B0 | S0 median [CI] | S1 median [CI] | S2 median [CI] | S3 median [CI] |")
    L.append("|---|---|---|---|---|")
    for b in sh[w]:
        cells = [b]
        for s in ["S0_flat$1", "S1_fracKelly", "S2_tailDisc", "S3_tail+scale+fatNOveto"]:
            x = sh[w][b][s]
            cells.append(f"{x['median_terminal']:.1f} [{x['ci_terminal'][0]:.1f}, {x['ci_terminal'][1]:.1f}]"
                         + (f" (bets {x['mean_bets_per_path']:.0f})" if s != "S0_flat$1" else ""))
        L.append("| " + " | ".join(cells) + " |")
    L.append("")
    L.append("| B0 | S1 dlog vs S0 [CI] | S2 dlog vs S0 [CI] | S3 dlog vs S0 [CI] | P(S1 not better) | P(S3 not better) |")
    L.append("|---|---|---|---|---|---|")
    for b in sh[w]:
        r = sh[w][b]
        L.append(f"| {b} | {r['S1_fracKelly']['paired_dlog_vs_S0_mean']:+.3f} "
                 f"[{r['S1_fracKelly']['paired_dlog_vs_S0_ci'][0]:+.3f}, {r['S1_fracKelly']['paired_dlog_vs_S0_ci'][1]:+.3f}] | "
                 f"{r['S2_tailDisc']['paired_dlog_vs_S0_mean']:+.3f} "
                 f"[{r['S2_tailDisc']['paired_dlog_vs_S0_ci'][0]:+.3f}, {r['S2_tailDisc']['paired_dlog_vs_S0_ci'][1]:+.3f}] | "
                 f"{r['S3_tail+scale+fatNOveto']['paired_dlog_vs_S0_mean']:+.3f} "
                 f"[{r['S3_tail+scale+fatNOveto']['paired_dlog_vs_S0_ci'][0]:+.3f}, {r['S3_tail+scale+fatNOveto']['paired_dlog_vs_S0_ci'][1]:+.3f}] | "
                 f"{r['S1_fracKelly']['p_not_better_than_S0']:.3f} | {r['S3_tail+scale+fatNOveto']['p_not_better_than_S0']:.3f} |")
    L.append("")
cd_ = json_out["concentration_diagnostics"]
L.append(f"**Concentration check.** S1 at B0=$100 on the realized identity date order ends at "
         f"${cd_['s1_realized_path_B0_100_identity_order']['terminal']:.2f}. Net PnL is "
         f"${cd_['s1_realized_path_B0_100_identity_order']['net_pnl']:+.2f}. "
         f"Date {cd_['s1_realized_path_B0_100_identity_order']['top_date']} alone contributes "
         f"${cd_['s1_realized_path_B0_100_identity_order']['top_date_pnl']:+.2f}, from a few cheap longshot hits "
         f"on bets with model p of 0.98 to 1.00. Those bets form the p>=0.99 bucket (n=33, 13 dates, ROI "
         f"{pct(cd_['extreme_p_bucket']['roi'])}). S0 at B0<=$25 trades only the top-2 EV candidates per date "
         f"(n={cd_['s0_small_bankroll_top2']['n']}, ROI {pct(cd_['s0_small_bankroll_top2']['roi'])}), so its positive "
         f"median is a small-subset result.\n")
L.append("**Inert arms:** at B0 <= $25 the Kelly strategies place ~0 bets (whole-dollar rounding of fractional stakes). "
         "Their flat median equals B0 by construction; these are not zero-return strategies.\n")
L.append("## Matched drawdown (daily exposure budget), +-0.02 target\n")
L.append("| world | B0 | S0 median maxDD | S1 cap* / DD gap / g per day | S3 cap* / DD gap / g per day | matched? |")
L.append("|---|---|---|---|---|---|")
for w in md:
    for b in md[w]:
        m_ = md[w][b]
        s1r = m_["S1_fracKelly"]
        s3r = m_["S3_tail+scale+fatNOveto"]
        ok = s1r["matched_within_0p02"] and s3r["matched_within_0p02"]
        L.append(f"| {w} | {b} | {m_['S0_flat$1']['median_maxDD']:.3f} | {s1r['matched_daily_cap']} / "
                 f"{s1r['dd_gap']:.3f} / {s1r['mean_log_growth_per_day']:+.4f} | {s3r['matched_daily_cap']} / "
                 f"{s3r['dd_gap']:.3f} / {s3r['mean_log_growth_per_day']:+.4f} | {'yes' if ok else 'no'} |")
L.append("")
L.append("Drawdown-matched comparison was not achieved within tolerance in any cell (real-ask Kelly cannot reach "
         "S0's 24-31% median drawdown even at a 50% exposure budget).\n")
L.append("## Multiplicity and XRES-033 noise floor\n")
L.append(f"- Full grid: {mult['family_size']} tests (ROI, historical Brier, growth). Exact BH and Holm: "
         f"**{mult['bh_le_005']} pass BH<=0.05, {mult['holm_le_005']} pass Holm**.")
top = sorted(mult["tests"], key=lambda t: t["p"])[:5]
L.append("- Smallest raw p-values:")
for t in top:
    L.append(f"  - {t['id'].replace('|', ' / ')}: p={t['p']:.4f}, q_BH={t['q_bh']:.3f}, Holm={t['p_holm']:.3f}")
L.append(f"- XRES-033: {xres_pass} of {len(xres)} variant-vs-control comparisons pass "
         "(variant - control > 2 x Delta_control). The noise floor is wide. Delta_control is the half-width of the "
         "control's 95% CI on log terminal wealth.\n")
L.append("## Maker sensitivity (fill-conditional, FBQ-400 simulator)\n")
mc = s2["maker_sensitivity_fill_conditional"]["cells"]
L.append("No maker ROI or EDGE claim is made. These are adverse-selection diagnostics on 10 ET dates of shadow data.\n")
L.append("| subset | policy | n | fill rate | adverse_vs_all (pp) | fill-ROI (ceil) | game CI |")
L.append("|---|---|---|---|---|---|---|")
for c in mc:
    L.append(f"| {c['subset']} | {c['policy']} | {c['n']} | {c['fill_rate']:.3f} | {c['adverse_selection_pp']:+.2f} | "
             f"{pct(c['roi_fill_maker_ceil'])} | [{pct(c['roi_fill_ci_game'][0])}, {pct(c['roi_fill_ci_game'][1])}] |")
L.append("")
L.append("Sign note: the simulator's field is y_fill - y_all. The directive range (-0.81 to -2.19 pp) uses the opposite "
         "reading. This is unresolved here.\n")
L.append("## Frozen evaluator (F3 primary diagnostic)\n")
fe = s2["frozen_evaluator_F3_diagnostic"]
L.append(f"n={fe['n']}, brier_model={fe['brier_model']:.8f}, brier_market(YES ask)={fe['brier_market']:.8f}, "
         f"log_loss={fe['log_loss']:.6f}, roi_post_fee(all rows, no selection)={pct(fe['roi_post_fee'])}. "
         "This is a diagnostic on every F3 row, not the bet-selected ROI.\n")
L.append("## Limitations\n")
for x in json_out["limitations"]:
    L.append(f"- {x}")
L.append("")
L.append("## Artifacts\n")
L.append("- `slq054_work/slq054_stage1_repro.py`: FBQ-474 reproduction (read-only import of helper functions)")
L.append("- `slq054_work/slq054_stage2_analysis.py`: regime matrix, ROI, shootout, multiplicity, maker, frozen")
L.append("- `slq054_work/slq054_write_deliverables.py`: writer for this report and its JSON")
L.append("- `slq054_work/stage1_summary.json`, `stage2_results.json`: full results (all 82 tests)")
L.append("- Work-file sizes total about 6 MB, all under research/freebuff_runs/slq054_work/.")

md_text = "\n".join(L) + "\n"

with open(OUT_MD, "x") as fh:
    fh.write(md_text)
with open(OUT_JSON, "x") as fh:
    json.dump(json_out, fh, indent=1, default=lambda o: float(o) if isinstance(o, np.floating) else
              (int(o) if isinstance(o, np.integer) else (bool(o) if isinstance(o, np.bool_) else str(o))))
print("wrote", OUT_MD.name, OUT_JSON.name, "md_chars", len(md_text))
print("brier_vs_mid", brier_vs_mid)
print("brier_vs_ask", brier_vs_ask)
print("xres pass", xres_pass, "of", len(xres))
