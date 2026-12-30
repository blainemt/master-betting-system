#!/usr/bin/env python3
"""Assemble final compact JSON, CSV copies, and markdown report for FBQ-FS-20261228-2322-0044."""
import json, math, os, shutil, re
from datetime import datetime
from zoneinfo import ZoneInfo
import pandas as pd, numpy as np

ROOT="/workspace/master-betting"
FR=os.path.join(ROOT,"research","freebuff_runs")
W=os.path.join(FR,"fbq_fs_20261228_2322_0044_work")
STUDY="FBQ-FS-20261228-2322-0044"
BASE="FBQ-FS-20261228-2322-0044_goalie_fatigue_alt_totals"
ET=ZoneInfo("America/New_York")

j=json.load(open(os.path.join(W,"results.json")))
ev=json.load(open(os.path.join(W,"evals","eval_f3_primary.json")))
blind=json.load(open(os.path.join(W,"evals","blind_result.json")))
sha=open(os.path.join(W,"preds_sha256.txt")).read().strip()
led=pd.read_csv(os.path.join(W,"ledger.csv"))
vsum=pd.read_csv(os.path.join(W,"variant_summary.csv"))

VARIANT_IDS=[v["id"] for v in j["variants"]]
VDESC={v["id"]:v["description"] for v in j["variants"]}
PRIMARY=j["primary_variant"]

def clean(o):
    if isinstance(o,dict):
        return {str(k):clean(v) for k,v in o.items()}
    if isinstance(o,list):
        return [clean(v) for v in o]
    if isinstance(o,(np.integer,)):
        return int(o)
    if isinstance(o,(np.floating,)):
        v=float(o); return v if math.isfinite(v) else None
    if isinstance(o,float):
        return o if math.isfinite(o) else None
    if isinstance(o,(np.bool_,)):
        return bool(o)
    return o

def pct(x,nd=2):
    if x is None: return "NA"
    try:
        v=float(x)
        if not math.isfinite(v): return "NA"
        return f"{v*100:+.{nd}f}%"
    except Exception: return "NA"
def num(x,nd=3,plus=False):
    if x is None: return "NA"
    try:
        v=float(x)
        if not math.isfinite(v): return "NA"
        return f"{v:+.{nd}f}" if plus else f"{v:.{nd}f}"
    except Exception: return "NA"
def ci(c,nd=3):
    if not c: return "[NA, NA]"
    return f"[{num(c[0],nd)},{num(c[1],nd)}]"
def pv(x):
    if x is None: return "NA"
    try:
        v=float(x)
        if not math.isfinite(v): return "NA"
        return f"{v:.4f}"
    except Exception: return "NA"

# final JSON
final=dict(j)
final["study"]=STUDY
final["finalized"]=datetime.now(ET).isoformat(timespec="seconds")
final["frozen_evaluator"]={
    "preds_rows": ev["metrics"]["n"],
    "variant": f"FBQGFAT2_F3_{PRIMARY}",
    "n_dates": 17,
    "preds_sha256": sha,
    "raw_preds_deleted": True,
    "metrics": {k:ev["metrics"].get(k) for k in ["n","n_priced","hit_rate","roi_pre_fee","roi_post_fee",
        "roi_post_fee_boot95_cluster","p_value_roi_post_fee_le0","brier_model","brier_market",
        "brier_skill_vs_market","log_loss","ece_10bin","avg_clv","label_sanity"]},
    "eval_json": "research/freebuff_runs/fbq_fs_20261228_2322_0044_work/evals/eval_f3_primary.json",
}
final["blind_recompute"]={
    "result": blind.get("result"),
    "reproduction_ok": blind.get("reproduction_ok"),
    "promotion_edge": blind.get("promotion_edge"),
    "tol": blind.get("tol"),
    "n_recomputed": blind.get("n_recomputed"),
    "split": blind.get("split"),
    "preds_sha256": sha,
    "comparisons": [{k:c.get(k) for k in ["claim_path","metric","claimed","recomputed","diff","status"]} for c in blind.get("comparisons",[])],
    "blind_result_json": "research/freebuff_runs/fbq_fs_20261228_2322_0044_work/evals/blind_result.json",
}
final["limitations"]=[
 "Historical F1/F2 have no real Kalshi alt-rung asks/mid; only B1_market_close (real-vig closing totals/over) and real sportsbook alternate_totals best decimal odds/fair consensus are available, so the strict dual-baseline (B1_market_close AND Kalshi mid) cannot be verified and EDGE/DEPLOYABLE_FIX is never certified (fail-closed).",
 "F3 Dec-2026 KXNHLTOTAL real-ask panel is small: 129 games / 17 ET dates; new-variant triggers span 4-48 games (primary N17 has 42 games and 15 ET dates). Above/below-main alt-rung subsets can be very small (10-25 games) and underpowered.",
 "Near-miss ROI rows are an ex-post diagnostic subset (|actual total - line| = 0.5); both over and under ROI are inflated by outcome-dependent line selection and cross-book best-price selection, so those rows are marked formal=False and are NOT tradable or EDGE evidence. Only near-miss shares and hit-rate differences by trigger group are informative.",
 "Historical 2024-25/2025-26 real alt odds came from fbq797_nhl_alts_raw.parquet (4-7 books; latest pre-tip snapshot per book, best price across books, half-integer lines only); 2023-24 has no alt odds so F1 training uses B1 close-anchor residual distribution only.",
 "F3 quote_time_log parquet logs and research/forward_tracker/results.jsonl include files through 2026-12-27..30; all analyses were cut to <= 2026-12-26. Full gate (15+ ET dates, 23k+ legs) passes both full and <= 2026-12-26 audit.",
 "shadow_sim.parquet contains zero KXNHLTOTAL rows; fill-conditional maker adverse selection cannot be evaluated for this target panel and no maker ROI/EDGE claim is made. Diagnostic on available NHL KXNHLPTS shadow legs (6 dates) is not a maker claim.",
 "2023-24 goalie workload uses team_games.pkl goalie/goalie_sa reconstruction (no 2023-24 goalie_games JSON cache); mean goalie_sa and >=35 SA share are somewhat higher than 2024-26 cache, so F1 training sees a wider high-shot tail.",
 "Blind recompute returns PROMOTE_OK mechanically because brier_skill_vs_market vs the ask price is +0.00027 (>0); vs Kalshi mid the model dBrier is +0.000007 with 95% CI crossing 0 (p=0.38) and post-fee ROI is -6.27%, so this is not an economic edge.",
 "No SQLite/database was opened; no translated_main_fair rows used; no live model code edited; no bets or APIs; no git commit/push."
]
final["artifacts"]={
 "report_md": f"research/freebuff_runs/{BASE}.md",
 "results_json": f"research/freebuff_runs/{BASE}.json",
 "ledger_csv": f"research/freebuff_runs/{BASE}_ledger.csv",
 "variant_summary_csv": f"research/freebuff_runs/{BASE}_variant_summary.csv",
 "work_dir": "research/freebuff_runs/fbq_fs_20261228_2322_0044_work/",
 "analysis_script": "research/freebuff_runs/fbq_fs_20261228_2322_0044_work/analysis_goalie_fatigue_alt_totals_v2.py",
 "coverage_script": "research/freebuff_runs/fbq_fs_20261228_2322_0044_work/coverage_audit.py",
 "coverage_json": "research/freebuff_runs/fbq_fs_20261228_2322_0044_work/coverage_audit.json",
 "maker_sim_script": "research/freebuff_runs/fbq_fs_20261228_2322_0044_work/maker_sim_check.py",
 "maker_sim_json": "research/freebuff_runs/fbq_fs_20261228_2322_0044_work/maker_sim.json",
 "evals_dir": "research/freebuff_runs/fbq_fs_20261228_2322_0044_work/evals/",
}
final=clean(final)
with open(os.path.join(FR,BASE+".json"),"w") as fh:
    json.dump(final,fh,indent=2,allow_nan=False,default=str)
shutil.copy2(os.path.join(W,"ledger.csv"), os.path.join(FR,BASE+"_ledger.csv"))
shutil.copy2(os.path.join(W,"variant_summary.csv"), os.path.join(FR,BASE+"_variant_summary.csv"))

# ---------- markdown
L=[]
L.append(f"# {STUDY} — Goalie fatigue alt totals (new variants, NHL real alt odds + Dec-2026 Kalshi real asks)")
L.append("")
L.append("**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed on strict dual baseline).**")
L.append(f"**Generated:** {final['finalized']}  |  **Seed:** {j['seed']}  |  **Bootstrap B:** {j['bootstrap_B']}  |  **Primary new variant:** `{PRIMARY}`")
L.append("")
L.append("Scope: hypothesis family `goalie_fatigue_alt_totals` (focus sport ALL -> goalie-specific mechanism is NHL only; no other sport has goalies). Research only: no bets/orders/APIs, no live model edits, no SQLite opened, no git commit/push. All new files were written under `research/freebuff_runs/`.")
L.append("")
L.append("## 1. Bottom line")
L.append("- **18 new preregistered variants (N1..N18) plus 2 prior anchor controls (V0, V9) were tested walk-forward** on real sportsbook alternate-total prices (2024-25, 2025-26) and Dec-2026 KXNHLTOTAL real Kalshi asks. Of **840 formal+diagnostic ledger rows (616 formal tests)**, **0** survive BH q<=0.05 by game or date; Holm = 0; family-wise BH = 0. Six formal cells have uncorrected p_gid<0.05, all q_bh=1.0.")
L.append("- **New fatigue interactions and controls add no OOS calibration skill.** Primary `N17_rest_le2_sa25` coefficient estimates are tiny (-0.0538 F1, +0.0004 F2, +0.0039 F3); dBrier vs B1/Kalshi mid is +2.5e-06 (F1), +9.3e-07 (F2), +7.34e-06 (F3), all CIs cross 0 (p>=0.14). The best formal F3 dBrier (N14) is +0.000263 with CI crossing 0, q=1.0.")
L.append("- **ROI is negative or insignificant.** Primary N17 real-price ROI is negative on all over and under cells in F1/F2 and on all/near-main F3 cells. F3 primary all-over: n=369 tickers / 42 games / 15 ET dates, hit 58.8%, post-fee ROI -1.97% (gid CI [-13.11%, +8.91%], p=0.63). F3 near-main over: +4.47% (CI [-14.47%, +23.74%], p=0.32), q=1.0. A few small uncorrected positives (e.g., N16 F3 below-main over +3.95%, p=0.018, q=1.0; V0 F1 below-main over +4.58%, p=0.024, q=1.0) do not survive multiplicity and have wide CIs.")
L.append("- **Near-miss lines and the inverse UNDER side show no fatigue interaction.** Primary trigger vs non-trigger near-miss shares: F1 23.39% vs 23.09% (diff +0.29pp, p=0.40), F2 19.48% vs 19.62% (diff -0.15pp, p=0.52), F3 21.14% vs 19.92% (diff +1.22pp, p=0.29). Near-miss ROI subsets are ex-post selection-biased diagnostics (formal=False) that inflate both sides; the inverse UNDER side is not positive after real prices/fees (F3 near-miss under -0.51%, F3 all-under -6.70%).")
L.append("- **Maker adverse-selection sim was run** (`maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`) but shadow_sim has **zero KXNHLTOTAL rows**; no maker ROI/EDGE claim is made. Diagnostic on available NHL KXNHLPTS shadow legs only (6 dates, 564 rows): fill_rate 0.172, y_all 0.500, y_fill 0.351, adverse_vs_all -0.149, roi_fill_ceil -15.3% (under 15 dates).")
L.append("- **Frozen evaluator + blind recompute:** F3 primary (N17) 2,264 side rows / 17 ET dates: hit 50.0%, post-fee ROI -6.27% (cluster CI [-15.93%, +4.74%], p(ROI<=0)=0.881), Brier model 0.140068 vs ask 0.140106 (skill +0.00027), logloss 0.43402, ECE 0.00919; blind recompute reproduces all 9 claims exactly, split CLEAN, result `PROMOTE_OK` (mechanical promotion-edge PASS only because Brier is 0.000037 below the ask price; vs Kalshi mid dBrier is +0.000007 with CI crossing 0 and ROI is strongly negative -> NO EDGE).")
L.append("")
L.append("## 2. Data and coverage (read-only derived files, all data <= 2026-12-26)")
cov=j["data_coverage"]
hc=cov["hist_coverage"]; fc=cov["f3_panel_coverage"]; qc=cov["quote_time_log_le_2026_12_26"]; rc=cov["results_jsonl_le_2026_12_26"]
L.append(f"- Historical games: **{hc['rows']:,}** regular-season games, seasons {hc['seasons']}, dates {hc['date_min']}..{hc['date_max']}; closing real-vig anchors `close_tot`/`close_p_over` from `games_analysis.pkl`; zero `translated_main_fair` rows loaded.")
L.append(f"- Real sportsbook alternate-total odds (`fbq797_nhl_alts_raw.parquet`, 4-7 books, latest pre-tip snapshot per book, best decimal price across books, half-integer lines only): **{hc['alt_odds_rows']:,} game-line rows / {hc['alt_odds_games']:,} games** in {hc['alt_odds_seasons']} (2023-24 has no alt odds; used for F1 training via close anchors only).")
L.append(f"- F3 Dec-2026 KXNHLTOTAL from `quote_time_log` (ET slate_date, real asks, spread<=0.05): **{fc['total_rows']:,} total tickers / {fc['games']} games / {fc['dates']} ET dates ({fc['date_min']}..{fc['date_max']})**; full panel {fc['rows']:,} rows, markets {fc['market_counts']}. Feature coverage: date_mismatch={fc['feature_coverage']['date_mismatch']}, goalie_merge_ok={fc['feature_coverage']['goalie_merge_ok']}, fatigue_any_share={fc['feature_coverage']['fatigue_any_share']}, conf_ticker_share={fc['feature_coverage']['conf_ticker_share']}.")
L.append(f"- **Global F3 audit <= 2026-12-26:** quote_time_log {qc['rows']:,} rows / {qc['legs']:,} legs / {qc['gids']:,} games / {qc['et_dates']} ET dates; results.jsonl {rc['n_rows']:,} rows / {rc['unique_settled_dates']} settled dates; full 15+ date / 23k+ leg gate = **{cov['full_f3_coverage_gate']}**. (Files after 2026-12-26 excluded from analysis.)")
L.append("")
L.append("### Leakage / validity guards")
L.append("- Workload features are strictly prior starts (sorted by starter,date with shift(1)); no same-game or post-game information.")
L.append("- ET `slate_date` joins everywhere: historical dates from `games_analysis` ET; F3 `sd` from `game_start_utc` converted to America/New_York; alt-odds `et_date` from `commence_time` converted to ET. No raw UTC `[:10]` slicing on box-score JSON; F3 date_mismatch=0.")
L.append("- 2023-24 goalie workload uses `team_games.pkl` goalie/goalie_sa reconstruction (no 2023-24 goalie_games JSON cache), so F1 train sees a somewhat wider high-SA tail (documented limitation).")
L.append("- No `master.db`, `pm.db`, `snapshots.db`, WAL/SHM, or other SQLite opened; no credential files read; no live model code edited; no bets or APIs; no git commit/push.")
L.append("")
L.append("## 3. Variants tested (pre-registered; all counted in ledger)")
L.append("| id | definition | F1/F2/F3 test trigger games |")
L.append("|---|---|---|")
for vid in VARIANT_IDS:
    f1=j["hist_results"]["folds"]["F1"]["variants"][vid]["trigger_test_games"]
    f2=j["hist_results"]["folds"]["F2"]["variants"][vid]["trigger_test_games"]
    f3=j["f3_results"]["variants"][vid]["trigger_games"]
    L.append(f"| `{vid}` | {VDESC[vid]} | {f1}/{f2}/{f3} |")
L.append("")
L.append("Walk-forward folds: **F1** train 2023-24 -> test 2024-25; **F2** train 2023-24+2024-25 -> test 2025-26; **F3** train 2023-24..2025-26 -> test Dec-2026 KXNHLTOTAL real asks. F1/F2 alternative-line probabilities use the B1 market-close empirical residual model; the variant adjustment is a 1-feature L2 logistic offset on logit(B1), fit only on training tickers (fair B1 0.10-0.90). ROI universes: all, near_main (|line-main|<=1.0), above_main (line-main>=1.5), below_main (line-main<=-1.5); both OVER and inverse UNDER sides.")
L.append("")
L.append("## 4. Out-of-sample results")
L.append("### 4a. Descriptive total-goal effect and calibration (all variants)")
L.append("| variant | F1 trig | F1 mean-total diff [CI] p | F2 trig | F2 diff [CI] p | F3 trig | F3 diff [CI] p |")
L.append("|---|---:|---|---:|---|---:|---|")
for vid in VARIANT_IDS:
    cells=[]
    for fold in ["F1","F2","F3"]:
        if fold=="F3":
            v=j["f3_results"]["variants"][vid]; g=v["trigger_games"]
        else:
            v=j["hist_results"]["folds"][fold]["variants"][vid]; g=v["trigger_test_games"]
        d=v["descriptive"]
        cells.append(f"{g} | {num(d.get('diff'),3,True)} {ci(d.get('ci_gid'),2)} p={pv(d.get('p_gid'))}")
    L.append(f"| `{vid}` | "+" | ".join(cells)+" |")
L.append("")
L.append("Direction is unstable: primary N17 diff is +0.147 (F1), +0.007 (F2), +0.156 (F3), all CIs wide and p>0.95. Anti-controls N12 (fresh after heavy load) and N13 (tired after light load) show no stable opposite effect either.")
L.append("")
L.append("### 4b. Calibration (Brier / log-loss and ECE) — primary and anchors")
L.append("| fold | variant | n tickers | coef b | Brier baseline | Brier model | dBrier | dBrier 95% CI (gid) | p | ECE baseline | ECE model |")
L.append("|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|")
for fold in ["F1","F2"]:
    for vid in ["V0_baseline_ge35_le2","V9_lowsv_rest2",PRIMARY]:
        c=j["hist_results"]["folds"][fold]["variants"][vid]["calibration_ticker"]
        L.append(f"| {fold} | `{vid}` | {c['n']} | {num(c.get('coef_b'),4)} | {num(c.get('brier_b1'),5)} | {num(c.get('brier_model'),5)} | {c.get('dBrier',0):+.6f} | {ci(c.get('dBrier_ci_gid'),5)} | {pv(c.get('p_dBrier_gid'))} | {num(c.get('ece_b1'),4)} | {num(c.get('ece_model'),4)} |")
for vid in ["V0_baseline_ge35_le2","V9_lowsv_rest2",PRIMARY]:
    c=j["f3_results"]["variants"][vid]["calibration_ticker"]
    L.append(f"| F3 | `{vid}` | {c['n']} | {num(c.get('coef_b'),4)} | {num(c.get('brier_market_mid'),5)} | {num(c.get('brier_model'),5)} | {c.get('dBrier',0):+.6f} | {ci(c.get('dBrier_ci_gid'),5)} | {pv(c.get('p_dBrier_gid'))} | {num(c.get('ece_market_mid'),4)} | {num(c.get('ece_model'),4)} |")
L.append("")
L.append("Real-price calibration comparison (all variants had near-zero model adjustment):")
L.append("- F1 real alt rows (n=9,989, primary): batch Brier market consensus 0.153546 vs B1 0.153685 vs model 0.153662; logloss market 0.471593 vs B1 0.470615 vs model 0.470604.")
L.append("- F2 real alt rows (n=10,243, primary): batch Brier market consensus 0.148731 vs B1 0.149058 vs model 0.149058; logloss market 0.459431 vs B1 0.459408 vs model 0.459406.")
L.append("- F3 KXNHLTOTAL tickers (n=785, primary): Brier Kalshi mid 0.182978 vs model 0.182970; logloss mid 0.548228 vs model 0.548217; ECE mid 0.02073 vs model 0.02114. Calibration bins for N17 are roughly monotonic (e.g., bin 0.1 mean_p 0.159 vs y 0.168; bin 0.8 mean_p 0.853 vs y 0.857) but no improvement over market mid.")
L.append("")
L.append("### 4c. Out-of-sample real-price ROI (primary N17; OVER and inverse UNDER)")
L.append("Historical F1/F2: real sportsbook best decimal odds, half-integer lines; F3: real Kalshi ask + exact ceil 7% taker fee. `near_main` = |line - main_line| <= 1.0. Cluster bootstrap p is one-sided p(ROI<=0) by game. All cells have BH q=1.0.")
L.append("| fold | universe | side | n | games | dates | hit | ROI | 95% CI (gid) | p (gid) |")
L.append("|---|---|---|---:|---:|---:|---:|---:|---|---:|")
for fold in ["F1","F2","F3"]:
    v=j["f3_results"]["variants"][PRIMARY] if fold=="F3" else j["hist_results"]["folds"][fold]["variants"][PRIMARY]
    for u in ["all","near_main"]:
        for side in ["over","under"]:
            msg=v["roi"].get(f"{u}_{side}")
            if not msg: continue
            L.append(f"| {fold} | {u} | {side} | {msg['n']} | {msg['n_games']} | {msg['n_dates']} | {num(msg.get('hit'),3)} | {pct(msg.get('roi'))} | [{pct(msg['roi_ci_gid'][0])}, {pct(msg['roi_ci_gid'][1])}] | {pv(msg.get('p_gid'))} |")
L.append("")
L.append("Line-regime cells above/below main are in the ledger and JSON. The best formal uncorrected ROI cells are all small-sample F3/F1 rungs that fail multiplicity: N16 F3 below_main over n=75 ROI +3.95% (p=0.018, q=1.0); V0 F1 below_main over n=230 ROI +4.58% (p=0.024, q=1.0); N11 F1 below_main over n=289 ROI +4.11% (p=0.025, q=1.0); N2 F3 above_main under n=75 ROI +10.79% (p=0.042, q=1.0); N9 F2 near_main under n=87 ROI +27.51% (p=0.044, q=1.0). None has CI strictly above 0 and none survives BH/Holm.")
L.append("")
L.append("### 4d. Near-miss lines and inverse side (primary N17; trigger vs non-trigger)")
L.append("| fold | group | n lines | near-miss share | just-miss over | just-make over | near-miss over hit | near-miss over ROI* | near-miss under ROI* |")
L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
for fold in ["F1","F2","F3"]:
    v=j["f3_results"]["variants"][PRIMARY] if fold=="F3" else j["hist_results"]["folds"][fold]["variants"][PRIMARY]
    nm=v["near_miss"]
    for grp in ["trigger","non_trigger"]:
        g=nm.get(grp) or {}
        if not g or g.get("n_lines",0)==0: continue
        L.append(f"| {fold} | {grp} | {g.get('n_lines')} | {pct(g.get('near_miss_share'))} | {pct(g.get('just_miss_over_share'))} | {pct(g.get('just_make_over_share'))} | {pct(g.get('near_miss_over_hit'))} | {pct(g.get('near_miss_over_roi'))} | {pct(g.get('near_miss_under_roi'))} |")
L.append("")
L.append("*Near-miss ROI is an ex-post outcome-conditioned subset diagnostic (formal=False): both OVER and UNDER sides are inflated by selecting lines that finished within 0.5 goals of the total and by cross-book best-price selection; it is NOT tradable or EDGE evidence. Near-miss share difference (trigger minus non-trigger): F1 +0.29pp (CI [-0.43,+0.99]pp, p=0.40), F2 -0.15pp (CI [-0.56,+0.27]pp, p=0.52), F3 +1.22pp (CI [-1.05,+3.30]pp, p=0.29) -> no fatigue interaction. Across all variants, the largest diagnostic near-miss share difference is N8 F1 +1.34pp (p=0.004, formal=False); it is not in the formal multiplicity family.")
L.append("")
L.append("### 4e. F3 frozen evaluator + blind recompute")
em=ev["metrics"]
L.append(f"- Frozen evaluator (F3 primary N17, 2,264 side rows / 17 ET dates): hit {pct(em.get('hit_rate'))}, ROI pre-fee {pct(em.get('roi_pre_fee'))}, ROI post-fee {pct(em.get('roi_post_fee'))} (cluster 95% CI [{pct(em.get('roi_post_fee_boot95_cluster',[None,None])[0])}, {pct(em.get('roi_post_fee_boot95_cluster',[None,None])[1])}], p(ROI<=0)={pv(em.get('p_value_roi_post_fee_le0'))}), Brier model {num(em.get('brier_model'),6)} vs ask {num(em.get('brier_market'),6)} (skill {num(em.get('brier_skill_vs_market'),6)}), logloss {num(em.get('log_loss'),5)}, ECE {num(em.get('ece_10bin'),5)}, label_sanity {em.get('label_sanity')}.")
L.append(f"- Blind recompute: **{blind.get('result')}**, reproduction_ok={blind.get('reproduction_ok')}, promotion_edge={blind.get('promotion_edge')}, split {blind.get('split')}, n_recomputed={blind.get('n_recomputed')}; all {len(blind.get('comparisons',[]))} numeric claims MATCH exactly (diff 0). The mechanical PROMOTE_OK only reflects the tiny +0.000037 Brier edge vs the ask price (ask is a cost, not no-vig fair); against Kalshi mid the primary dBrier is +7.34e-06 with 95% CI crossing 0 (p=0.38), and post-fee ROI is strongly negative. No economic edge.")
L.append("")
L.append("## 5. Multiplicity ledger and gates")
mt=j["multiple_testing"]
L.append(f"- Ledger rows: **{mt['n_tests_total']}** (formal **{mt['n_tests_formal']}**; by family: {mt['n_tests_by_family']}). Non-formal rows are low-support cells (n<20 or <10 games) and ex-post near-miss diagnostics.")
L.append(f"- BH q<=0.05 by gid: **{mt['n_q_bh_gid_le05']}**; by date: **{mt['n_q_bh_date_le05']}**; Holm: **{mt['n_holm_gid_le05']}**; family-wise BH: **{mt['n_q_fam_gid_le05']}**. Six formal cells have uncorrected p_gid<0.05 (listed in 4c/4a), all q_bh=1.0.")
L.append("- Gates: **EDGE=False**, **DEPLOYABLE_FIX=False**, verdict **NO EDGE**. Strict gate requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 (clustered 95% CI > 0, BH q<=0.05) AND positive net-of-fee F3 real-ask ROI (15+ ET dates, clustered 95% CI > 0, BH q<=0.05). Historical Kalshi mid is absent locally (quote_time_log starts Dec-2026), so F1/F2 Kalshi-mid baseline is unverifiable and EDGE/DEPLOYABLE_FIX cannot be certified -> NO EDGE (fail-closed).")
L.append("")
L.append("## 6. Maker adverse-selection simulation")
ms=j["maker_sim"]
L.append(f"- Ran `maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`: {ms['n_rows_total']} rows total, {ms['n_rows_nhl']} NHL rows, series {ms['nhl_series_counts']}; zero overlap with the {ms['f3_total_tickers']} KXNHLTOTAL tickers -> **maker_claim_allowed={ms['maker_claim_allowed']}**.")
if ms.get("nhl_pts_fill_diagnostic_bid"):
    d=ms["nhl_pts_fill_diagnostic_bid"]
    L.append(f"- Diagnostic only on available KXNHLPTS shadow legs (bid, fill-conditional): n={d.get('n',0):.0f}, games={d.get('n_games',0):.0f}, dates={d.get('n_dates',0):.0f}, fill_rate={num(d.get('fill_rate'),3)}, y_all={num(d.get('y_all'),3)}, y_fill={num(d.get('y_fill'),3)}, adverse_vs_all={num(d.get('adverse_vs_all'),3)}, roi_fill_ceil={pct(d.get('roi_fill_ceil'))}. Not a maker claim for alt totals; under 15 dates.")
L.append("")
L.append("## 7. Why it missed / Next hypothesis")
L.append("- **Why it missed:** goalie workload fatigue and short-rest interactions are either already embedded in the total/alt-total price or their effect on total goals is tiny relative to hockey variance (~2.3 goal residual sd). Point estimates flip sign across seasons; real-price ROI is negative after vig/fee; F3 trigger samples (4-48 games; primary 42) cannot power a 15-date/50-bet conclusion; near-miss shares do not differ by trigger; near-miss ROI is selection-biased; inverse UNDER is not positive.")
L.append("- **Next hypothesis:** (1) combine goalie fatigue with opponent high-danger chance quality / confirmed backup surprise in a larger forward multi-month alt-total panel, tested against real Kalshi asks and shadow maker fill sim once KXNHLTOTAL shadow rows exist; (2) test cross-market relative value between KXNHLTOTAL and KXNHLSPREAD when a fatigue/backup starter is confirmed, rather than a directional total trigger; (3) the small below_main OVER rung cells (e.g., N16 F3 +3.95%, p=0.018) are not multiplicity survivors but merit a powered preregistered follow-up with a longer F3 window.")
L.append("")
L.append("## 8. Limitations")
for x in final["limitations"]:
    L.append(f"- {x}")
L.append("")
L.append("## 9. Artifacts and reproducibility")
L.append("All new files are inside `research/freebuff_runs/`:")
L.append("")
L.append(f"- Report: `research/freebuff_runs/{BASE}.md`")
L.append(f"- Compact results JSON: `research/freebuff_runs/{BASE}.json`")
L.append(f"- Ledger CSV: `research/freebuff_runs/{BASE}_ledger.csv`")
L.append(f"- Variant summary CSV: `research/freebuff_runs/{BASE}_variant_summary.csv`")
L.append("- Work dir: `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/`")
L.append("  - `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/analysis_goalie_fatigue_alt_totals_v2.py` (Agent37 main analysis)")
L.append("  - `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/coverage_audit.py`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/coverage_audit.json`")
L.append("  - `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/maker_sim_check.py`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/maker_sim.json`")
L.append("  - `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/results.json`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/ledger.csv`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/variant_summary.csv`")
L.append("  - `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/agent37_run.log`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/agent37_run2.log`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/preds_sha256.txt`")
L.append("  - `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/evals/eval_f3_primary.json`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/evals/blind_claims.json`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/evals/blind_result.json`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/evals/frozen_eval_stdout.json`")
L.append("  - `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/inputs/hist_games.parquet`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/inputs/hist_alt_totals.parquet`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/inputs/f3_panel.parquet`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/inputs/coverage_audit.json`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/inputs/maker_sim.json`")
L.append("- Commands:")
L.append("  - Coverage audit: `python3 research/freebuff_runs/fbq_fs_20261228_2322_0044_work/coverage_audit.py`")
L.append("  - Full compute on Agent37: `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261228_2322_0044_work/analysis_goalie_fatigue_alt_totals_v2.py --input research/freebuff_runs/fbq_fs_20261228_2322_0044_work/inputs --pip numpy --pip pandas --pip pyarrow --memory 8 --type performance --timeout 1800 --output-dir research/freebuff_runs/fbq_fs_20261228_2322_0044_work/a37_out2`")
L.append("  - Frozen eval (primary): `python3 research/freebuff_runs/frozen_evaluator.py eval --preds <temporary f3 side-level dump> --study-id FBQ-FS-20261228-2322-0044 --variant-id FBQGFAT2_F3_N17_rest_le2_sa25 --family goalie_fatigue_alt_totals --status discard --liquidity taker --stake dollar --bootstrap 2000 --out research/freebuff_runs/fbq_fs_20261228_2322_0044_work/evals/eval_f3_primary.json`")
L.append("  - Blind recompute: `python3 research/freebuff_runs/blind_recompute.py --preds <temporary f3 side-level dump> --claimed research/freebuff_runs/fbq_fs_20261228_2322_0044_work/evals/blind_claims.json --json`")
L.append("  - Raw canonical prediction dump was deleted after frozen_evaluator and blind_recompute per disk hygiene (sha256 recorded in `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/preds_sha256.txt`); no raw prediction parquet/CSV retained.")
L.append("")
open(os.path.join(FR,BASE+".md"),"w").write("\n".join(L)+"\n")
print("WROTE", os.path.join(FR,BASE+".md"), len(L), "lines")
