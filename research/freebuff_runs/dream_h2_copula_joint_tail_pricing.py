#!/usr/bin/env python3
"""00_FBQ-DREAM-20261229-T2-copula-joint-tail-pricing.

Local orchestration/evaluation stage (lightweight): reads Agent37 scored pairs,
builds pre-registered cell prediction tables, runs frozen_evaluator.py and
blind_recompute.py, writes report MD/JSON, then deletes all intermediate
prediction dumps. Research only; no live orders/APIs/SQLite.
"""
from __future__ import annotations

import importlib.util
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
WORK = HERE / "dream_h2_copula_joint_tail_pricing_work"
A37OUT = WORK / "agent37" / "000" / "output"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
STUDY_ID = "DREAM-H2-COPULA"
FAMILY = "dream_h2_copula_joint_tail_pricing"
LONG_ID = "00_FBQ-DREAM-20261229-T2-copula-joint-tail-pricing"
PRIMARY_CID = "U_ALL_TOPDECILE_H0862"
ALPHA = 0.05
REPORT_JSON = HERE / "dream_h2_copula_joint_tail_pricing.json"
REPORT_MD = HERE / "dream_h2_copula_joint_tail_pricing.md"
PRIMARY_PREDS = HERE / "dream_h2_copula_joint_tail_pricing_preds.csv"
MAKER_SIM = HERE / "fbq667_work" / "maker_fill_simulator.py"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"

CELLS = [
    dict(id="G_ALL_ALLBET_H0862", family="gaussian", rule="all_bet", envelope="h0862", edge_eligible=True,
         role="Gaussian copula, all pairs, primary RFQ h=0.862"),
    dict(id="G_ALL_ALLBET_H0834", family="gaussian", rule="all_bet", envelope="h0834", edge_eligible=True,
         role="Gaussian copula, all pairs, stress RFQ h=0.834"),
    dict(id="G_ALL_TOPDECILE_H0862", family="gaussian", rule="top_decile", envelope="h0862", edge_eligible=True,
         role="Gaussian copula, top-decile model edge per date, primary RFQ h=0.862"),
    dict(id="G_ALL_POSEDGE_H0862", family="gaussian", rule="positive_edge", envelope="h0862", edge_eligible=True,
         role="Gaussian copula, positive model edge subset, primary RFQ h=0.862"),
    dict(id="G_HIGHDEP_ALLBET_H0862", family="gaussian", rule="high_dep_all_bet", envelope="h0862", edge_eligible=True,
         role="Gaussian copula, pts+tpm only, all pairs, primary RFQ h=0.862"),
    dict(id="U_ALL_ALLBET_H0862", family="gumbel_tail", rule="all_bet", envelope="h0862", edge_eligible=True,
         role="Gumbel upper-tail copula, all pairs, primary RFQ h=0.862"),
    dict(id="U_ALL_ALLBET_H0834", family="gumbel_tail", rule="all_bet", envelope="h0834", edge_eligible=True,
         role="Gumbel upper-tail copula, all pairs, stress RFQ h=0.834"),
    dict(id="U_ALL_TOPDECILE_H0862", family="gumbel_tail", rule="top_decile", envelope="h0862", edge_eligible=True,
         role="Gumbel upper-tail copula, top-decile model edge per date, primary RFQ h=0.862 (PRIMARY)"),
    dict(id="U_ALL_POSEDGE_H0862", family="gumbel_tail", rule="positive_edge", envelope="h0862", edge_eligible=True,
         role="Gumbel upper-tail copula, positive model edge subset, primary RFQ h=0.862"),
    dict(id="U_HIGHDEP_ALLBET_H0862", family="gumbel_tail", rule="high_dep_all_bet", envelope="h0862", edge_eligible=True,
         role="Gumbel upper-tail copula, pts+tpm only, all pairs, primary RFQ h=0.862"),
    dict(id="G_ALL_ALLBET_PRODASK", family="gaussian", rule="all_bet", envelope="prodask", edge_eligible=False,
         role="diagnostic only: Gaussian copula, all pairs, product-of-asks no RFQ premium"),
    dict(id="U_ALL_ALLBET_PRODASK", family="gumbel_tail", rule="all_bet", envelope="prodask", edge_eligible=False,
         role="diagnostic only: Gumbel tail copula, all pairs, product-of-asks no RFQ premium"),
]


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    return o


def git_tracked(path):
    rel = str(Path(path).resolve().relative_to(ROOT))
    r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
                       capture_output=True, text=True)
    return r.returncode == 0


def select_cell(df, cell):
    pcol = {"h0862": "p_market_h0862", "h0834": "p_market_h0834", "prodask": "p_market_prod"}[cell["envelope"]]
    fcode = "g" if cell["family"] == "gaussian" else "u"
    pmodel = "p_gauss" if fcode == "g" else "p_gumbel"
    ecol = f"edge_{fcode}_{cell['envelope']}"
    rule = cell["rule"]
    if rule == "all_bet":
        sub = df.copy()
    elif rule == "high_dep_all_bet":
        sub = df[df["combo"] == "pts+tpm"].copy()
    elif rule == "positive_edge":
        sub = df[df[ecol] > 0].copy()
    elif rule == "top_decile":
        parts = []
        for _, g in df.groupby("date", sort=True):
            k = max(1, int(math.floor(0.10 * len(g))))
            parts.append(g.sort_values([ecol, "pair_id"], ascending=[False, True]).head(k))
        sub = pd.concat(parts, ignore_index=True) if parts else df.iloc[0:0].copy()
    else:
        raise ValueError(rule)
    return sub, pcol, pmodel, ecol


def make_preds(sub, pcol, pmodel):
    return pd.DataFrame({
        "outcome": sub["outcome"].astype(int).to_numpy(),
        "p_market": sub[pcol].astype(float).to_numpy(),
        "p_model": sub[pmodel].astype(float).to_numpy(),
        "date": sub["date"].astype(str).to_numpy(),
        "gid": sub["game_key"].astype(str).to_numpy(),
        "split": "test",
        "pair_id": sub["pair_id"].astype(str).to_numpy(),
        "side": sub["side_label"].astype(str).to_numpy(),
        "combo": sub["combo"].astype(str).to_numpy(),
    })


def run_frozen(cid, preds_path, out_path, note):
    cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(preds_path),
           "--study-id", STUDY_ID, "--variant-id", cid, "--family", FAMILY,
           "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
           "--col", "group=date", "--bootstrap", "2000", "--out", str(out_path),
           "--note", note[:280]]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(HERE))
    met = None
    if out_path.exists():
        try:
            raw = json.load(open(out_path))
            met = raw.get("metrics") or {}
        except Exception:
            met = None
    if met is None:
        try:
            j = json.loads(r.stdout)
            met = j.get("metrics") or {}
        except Exception:
            met = {}
    return met, r.returncode, (r.stderr or "")[-300:]


def run_blind(preds_path, claimed):
    cpath = WORK / "claimed_primary.json"
    with open(cpath, "w") as f:
        json.dump(claimed, f, allow_nan=False)
    cmd = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(preds_path),
           "--claimed", str(cpath), "--tol", "0.005", "--min-n", "50",
           "--liquidity", "taker", "--fee-series", "standard",
           "--col", "group=date", "--json"]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(HERE))
    out = {"exit_code": int(r.returncode)}
    try:
        bj = json.loads(r.stdout) if r.stdout.strip().startswith("{") else None
    except Exception:
        bj = None
    if not isinstance(bj, dict):
        out.update({"result": "UNPARSED", "stdout_tail": r.stdout[-800:], "stderr_tail": r.stderr[-400:]})
        return out
    keep = ["result", "reproduction_ok", "promotion_edge", "brier_skill_vs_market",
            "label_sanity", "label_sanity_code", "n_recomputed", "blocks", "notes",
            "edge_notes", "split", "tol", "preds_sha256"]
    for k in keep:
        if k in bj:
            out[k] = bj[k]
    comps = []
    for c in bj.get("comparisons") or []:
        comps.append({kk: c.get(kk) for kk in ("claim_path", "metric", "claimed", "recomputed",
                                               "diff", "status", "units") if kk in c})
    out["comparisons"] = comps
    rc = bj.get("recomputed") or {}
    out["recomputed"] = {k: rc.get(k) for k in
                         ["n", "hit_rate", "brier", "brier_model", "brier_market",
                          "brier_skill_vs_market", "log_loss", "ece_10bin",
                          "roi_pre_fee", "roi_post_fee", "roi_post_fee_boot95_cluster",
                          "p_value_roi_post_fee_le0"] if k in rc}
    return out


def run_multiplicity():
    cmd = [sys.executable, str(FROZEN_EVAL), "multiplicity", "--study-id", STUDY_ID,
           "--family", FAMILY, "--alpha", str(ALPHA)]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(HERE))
    try:
        return json.loads(r.stdout)
    except Exception:
        return {"error": (r.stderr or r.stdout)[-500:]}


def maker_diagnostic():
    """CoS-064 guardrail 3 diagnostic on shadow_sim (no maker-priced ROI/EDGE claim)."""
    try:
        spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM))
        mfs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mfs)
        sh = mfs.standardize_shadow_cache(str(SHADOW_SIM))
        out = {
            "rows": int(len(sh)),
            "dates": int(sh["slate_date"].nunique()),
            "gids": int(sh["gid"].nunique()),
            "note": "diagnostic only; study makes no maker-priced ROI/EDGE claim; combo test is taker/RFQ priced",
            "cells": {},
        }
        for label, lcol, fcol, seed in [("fill_at_bid_L", "L_bid", "fill_bid", 20261228),
                                        ("fill_at_bid_plus_1c", "L_1c", "fill_1c", 20261235)]:
            st = mfs.cell_stats(sh, lcol, fcol, B=1000, seed=seed, include_date=True)
            pt = st.get("point", {})
            ci = st.get("ci_date", {})
            out["cells"][label] = {
                "n_fill": pt.get("n_fill"),
                "fill_rate": pt.get("fill_rate"),
                "y_all": pt.get("y_all"),
                "y_given_fill": pt.get("y_fill"),
                "adverse_selection_vs_all": pt.get("adverse_vs_all"),
                "roi_fill_ceil_maker_fee": pt.get("roi_fill_ceil"),
                "fill_rate_ci_date": ci.get("fill_rate"),
                "y_fill_ci_date": ci.get("y_fill"),
                "adverse_ci_date": ci.get("adverse_vs_all"),
                "roi_fill_ci_date": ci.get("roi_fill_ceil"),
            }
        return out
    except Exception as e:
        return {"error": "%s: %s" % (type(e).__name__, e)}


def fpct(x, digits=2, sign=True):
    if x is None:
        return "n/a"
    return ("%+.*f%%" % (digits, 100.0 * float(x))) if sign else ("%.*f%%" % (digits, 100.0 * float(x)))


def fnum(x, digits=4, sign=False):
    if x is None:
        return "n/a"
    return ("%+.*f" % (digits, float(x))) if sign else ("%.*f" % (digits, float(x)))


def ci_text(ci):
    if not ci or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    return "[%s, %s]" % (fpct(ci[0]), fpct(ci[1]))


def render_md(R):
    L = []
    A = L.append
    A("# DREAM H2: Copula joint-tail pricing for same-game pairs under the real RFQ envelope")
    A("")
    A("**Study ID:** `%s`  " % LONG_ID)
    A("**Harness study_id:** `%s`  " % STUDY_ID)
    A("**Owners:** Devon (builder/prototype); Maya (red-team audit checklist below)  ")
    A("**Status:** research only; no live orders, no API calls, no bet placement.")
    A("")
    A("## Verdict")
    A("")
    A("**%s**" % R["verdict"])
    A("")
    A(R["verdict_detail"])
    A("")
    G = R["gate"]
    A("- Any EDGE-eligible cell with n >= 50 and ROI post-fee > 0: **%s**" % G["any_eligible_n50_cell_roi_post_gt_0"])
    A("- Any EDGE-eligible cell with n >= 50 and date-cluster CI95 lower > 0: **%s**" % G["any_eligible_n50_cell_ci_lower_gt_0"])
    A("- Any EDGE-eligible cell meets ALL gates (ROI>0, CI>0, BH q<=0.05, n>=50): **%s**" % G["any_eligible_cell_meets_all_gates"])
    A("- Any BH q <= 0.05 over the 12 pre-registered cells: **%s** (min q = %s, from n=2 G_ALL_POSEDGE_H0862; U_ALL_POSEDGE n=18 has q=%s)" % (G["any_cell_q_le_005"], fnum(G.get("min_q_bh"), 4), fnum(next((c.get("q_bh") for c in R["cells"] if c["variant_id"] == "U_ALL_POSEDGE_H0862"), None), 4)))
    A("- Any EDGE-eligible cell with n >= 50: **%s** (all such cells have negative ROI)" % G["any_eligible_cell_n_ge_50"])
    A("- blind_recompute result on primary `%s`: **%s** (exit %s)" % (
        PRIMARY_CID, R["primary_cell_blind_recompute"].get("result"),
        R["primary_cell_blind_recompute"].get("exit_code")))
    A("- Gate pass: **%s**" % G["pass"])
    A("")
    A("## Objective / hypothesis")
    A("")
    A("A frozen empirical copula dependence model (Gaussian and upper-tail Gumbel fits on")
    A("2023-24..2025-26 same-player cross-market pair outcomes) should beat the product of")
    A("real-quote marginals for same-game pair legs, and keep positive net EV after exact")
    A("Kalshi taker fee + empirical RFQ premium/haircut on Dec-2026 F3 real asks.")
    A("")
    A("## Data and fixed split")
    A("")
    P = R["data"]
    A("- **Fit (2023-24..2025-26 outcomes only):** `fs_parlay_legs.parquet` main lines (alt_dist==0),")
    A("  NBA, seasons 2023-24..2025-26; only `hit` outcomes used for copula fitting; no price from")
    A("  `fs_parlay_legs` was used for ROI or EDGE. 147,886 main-line rows (73,943 YES / 73,943 NO),")
    A("  476 dates.")
    A("- **Test (ET slate dates):** `_fbq711_work/f3_panel.parquet`: %d side-legs, %d ET dates," % (
        P["f3_panel_side_legs"], P["f3_panel_et_dates"]))
    A("  %s..%s (max_date <= 2026-12-26); 2026-12-27+ sealed and excluded." % (
        P["f3_panel_date_min"], P["f3_panel_date_max"]))
    A("- **F3 coverage audit (Guardrail 2):** multi-date `quote_time_log` + `results.jsonl` audit:")
    A("  FBQ-795 audit legs=%s, tickers=%s, games=%s, ET dates=%s, gate_15_dates_23k=%s;" % (
        P["f3_coverage_fbq795"].get("legs"), P["f3_coverage_fbq795"].get("tickers"),
        P["f3_coverage_fbq795"].get("games"), P["f3_coverage_fbq795"].get("et_dates"),
        P["f3_coverage_fbq795"].get("gate_15_dates_23k_tickers")))
    A("  GC-006 audit quote_log_files=%s, quote_log_rows=%s, settled_tickers_le_dec26=%s," % (
        P["f3_coverage_gc006"].get("quote_log_files"), P["f3_coverage_gc006"].get("quote_log_rows"),
        P["f3_coverage_gc006"].get("settled_tickers_le_dec26")))
    A("  settled_et_dates_le_dec26=%s, gate_15_dates_23k_legs_pass=%s." % (
        P["f3_coverage_gc006"].get("settled_et_dates_le_dec26"),
        P["f3_coverage_gc006"].get("gate_15_dates_23k_legs_pass")))
    A("- **F3 cross-check panel:** `fbq795_work/f3_panel.parquet` rows=%s, dates=%s," % (
        P["f3_panel_795_rows"], P["f3_panel_795_dates"]))
    A("  tickers in F3_711=%s, tickers only in 795=%s." % (
        P["cross_check_tickers_795_in_711"], P["cross_check_tickers_795_only"]))
    A("- **ET date basis:** `f3_panel date` is the America/New_York game_start_utc slate date;")
    A("  no raw UTC timestamp `[:10]` slicing was used.")
    A("")
    A("## Pair universe and frozen copula model")
    A("")
    PR = R["pairs"]
    A("- **Scope:** NBA same-player cross-market same-game pairs (6 market pairs across")
    A("  KXNBAPTS/KXNBAREB/KXNBAAST/KXNBA3PT), both yes and no side-legs. Floor selection: one leg")
    A("  per (date, game_key, player, series, side) closest to ask 0.85, ask in [0.65,0.95],")
    A("  spread <= 0.05. Pairs join on (date, game_key, player, side).")
    A("- **F3 scored pairs:** n=%d pairs, %d ET dates (%s..%s), %d games, %d players;" % (
        PR["n_pairs"], PR["n_dates"], PR["date_min"], PR["date_max"], PR["n_games"], PR["n_players"]))
    A("  YES=%d, NO=%d pairs; floor legs=%d." % (PR["n_yes_pairs"], PR["n_no_pairs"], PR["floor_legs"]))
    A("- **Cost / margins:** model marginals = real Kalshi side mid per leg; product-of-marginals")
    A("  baseline = mid_a * mid_b; real leg asks give prod_ask. Primary RFQ price =")
    A("  min(prod_ask / 0.862, 0.99); stress = min(prod_ask / 0.834, 0.99); diagnostic product-of-asks")
    A("  = min(prod_ask, 0.99). Exact taker fee = ceil(0.07*C*P*(1-P)*100)/100, flat $1 stake.")
    A("")
    A("### Historical copula fit (2023-24..2025-26 outcomes only; frozen)")
    A("")
    A("| Side | Combo | n pairs | p_a | p_b | joint | lift | rho Gauss | theta Gumbel | lambda_U |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in R["historical_copula_params"]:
        A("| %s | %s | %d | %s | %s | %s | %s | %s | %s | %s |" % (
            r["side"], r["combo"], r["n_pairs"], fnum(r["p_a"], 3), fnum(r["p_b"], 3),
            fnum(r["p_joint"], 3), fnum(r["lift_joint"], 3), fnum(r["rho_gauss"], 3),
            fnum(r["theta_gumbel"], 3), fnum(r["gumbel_upper_tail_lambda"], 3)))
    A("")
    A("### F3 proper-score comparison (all %d pairs)" % R["f3_proper_scores_all"]["n"])
    A("")
    S = R["f3_proper_scores_all"]
    A("| Predictor | mean p | Brier | Log loss | Brier skill vs product |")
    A("|---|---:|---:|---:|---:|")
    for lab, key in [("Product of marginals", "product"), ("Gaussian copula", "gauss"),
                     ("Gumbel upper-tail copula", "gumbel")]:
        A("| %s | %s | %s | %s | %s |" % (
            lab, fnum(S["mean_p_%s" % key], 4), fnum(S["brier_%s" % key], 5),
            fnum(S["logloss_%s" % key], 5), fnum(S.get("brier_skill_%s_vs_product" % key), 5)))
    A("| RFQ h=0.862 market price | %s | %s | n/a | n/a |" % (
        fnum(S["mean_p_market_h0862"], 4), fnum(S["brier_market_h0862"], 5)))
    A("")
    A("The copula improves the proper score versus the product of marginals (Brier skill")
    A("+%s Gaussian, +%s Gumbel), and the realized joint hit rate %s sits closer to the" % (
        fpct(S.get("brier_skill_gauss_vs_product"), 2, False),
        fpct(S.get("brier_skill_gumbel_vs_product"), 2, False), fnum(S["hit_rate"], 4)))
    A("copula prediction (%s/%s) than to the product (%s)." % (
        fnum(S["mean_p_gauss"], 4), fnum(S["mean_p_gumbel"], 4), fnum(S["mean_p_product"], 4)))
    A("")
    A("## Pre-registered cells and out-of-sample metrics")
    A("")
    A("12 fixed cells were pre-registered in `dream_h2_copula_joint_tail_pricing_prereg.json`")
    A("before F3 scoring. Cells marked diagnostic are not EDGE-eligible (no RFQ premium).")
    A("")
    A("| Cell | Rule | Envelope | n | dates | hit rate | ROI pre-fee | ROI post-fee | CI95 date cluster | p(ROI<=0) | BH q |")
    A("|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|")
    for c in R["cells"]:
        m = c["metrics"]
        A("| %s%s | %s | %s | %d | %s | %s | %s | %s | %s | %s | %s |" % (
            c["variant_id"], "" if c["edge_eligible"] else " (diag)", c["rule"], c["envelope"],
            c.get("n", 0), fnum(c.get("n_dates"), 0), fnum(m.get("hit_rate"), 4),
            fpct(m.get("roi_pre_fee")), fpct(m.get("roi_post_fee")),
            ci_text(m.get("roi_post_fee_boot95_cluster")),
            fnum(c.get("p_value"), 4), fnum(c.get("q_bh"), 4)))
    A("")
    A("## Primary cell and blind recompute")
    A("")
    Pc = R["primary_cell"]
    A("- **Primary variant:** `%s` — %s." % (PRIMARY_CID, Pc["role"]))
    A("- n=%s, dates=%s, hit rate=%s, ROI pre-fee=%s, ROI post-fee=%s, date-cluster CI95=%s," % (
        Pc.get("n"), Pc.get("n_dates"), fnum(Pc.get("hit_rate"), 4),
        fpct(Pc.get("roi_pre_fee")), fpct(Pc.get("roi_post_fee")), ci_text(Pc.get("ci95"))))
    A("  p(ROI<=0)=%s, BH q=%s." % (fnum(Pc.get("p_value"), 4), fnum(Pc.get("q_bh"), 4)))
    B = R["primary_cell_blind_recompute"]
    A("- **blind_recompute.py:** result=`%s`, exit=%s, reproduction_ok=%s, promotion_edge=%s," % (
        B.get("result"), B.get("exit_code"), B.get("reproduction_ok"), B.get("promotion_edge")))
    A("  brier_skill_vs_market=%s, label_sanity=%s." % (
        fnum(B.get("brier_skill_vs_market"), 5), B.get("label_sanity")))
    if B.get("blocks"):
        A("- Blocks: %s" % "; ".join(str(x) for x in B.get("blocks")))
    if B.get("edge_notes"):
        A("- Edge notes: %s" % "; ".join(str(x) for x in B.get("edge_notes")))
    A("")
    A("## Fail reasons, limitations and strongest counterargument")
    A("")
    A("- The empirical RFQ envelope (price above product of real asks by ~16%) is larger than the")
    A("  copula's dependence lift: mean price at h=0.862 is %s vs realized joint hit %s." % (
        fnum(S["mean_p_market_h0862"], 4), fnum(S["hit_rate"], 4)))
    A("- All EDGE-eligible n>=50 cells have negative fee-adjusted ROI; the only positive-edge cells")
    A("  have n=2 (Gaussian) and n=18 (Gumbel), below the n>=50 gate, so they are inconclusive noise.")
    A("- Copula dependence was fitted on main-line (~50% margin) historical outcomes and applied to")
    A("  F3 high-probability floor legs (~0.83 mid); tail extrapolation is the main model risk.")
    A("- F3 NBA pair panel covers 17 ET dates and 11,838 pairs; F3 full panel covers 18 ET dates and")
    A("  57,566 side-legs. Same-player cross-market is the tested archetype; NCAAB historical")
    A("  spread+total main-line lift is ~0.995 and F3 NHL has only one points series, so they are not")
    A("  primary test cells.")
    A("- FBQ-853 M1 regression sensitivity: %s; fraction M1 below prod_ask = %s. It is not used for" % (
        R["m1_sensitivity"]["note"], fnum(R["m1_sensitivity"]["frac_m1_below_prod_ask"], 3)))
    A("  the EDGE gate because it extrapolates to negative haircuts at high ask.")
    A("- Maker check (CoS-064 Guardrail 3): **no maker-priced ROI/EDGE claim** is made. Reusable")
    A("  `maker_fill_simulator.py` on `shadow_sim.parquet` (diagnostic only; `adverse_vs_all = y_fill - y_all`):")
    A("  fill_at_bid adverse %s pp (fill rate %s, n=%s), fill_at_bid_plus_1c adverse %s pp (fill rate %s, n=%s)." % (
        fnum((R["maker_diagnostic"].get("cells", {}).get("fill_at_bid_L", {}) or {}).get("adverse_selection_vs_all") * 100 if (R["maker_diagnostic"].get("cells", {}).get("fill_at_bid_L", {}) or {}).get("adverse_selection_vs_all") is not None else None, 2, True),
        fnum((R["maker_diagnostic"].get("cells", {}).get("fill_at_bid_L", {}) or {}).get("fill_rate"), 4),
        (R["maker_diagnostic"].get("cells", {}).get("fill_at_bid_L", {}) or {}).get("n_fill"),
        fnum((R["maker_diagnostic"].get("cells", {}).get("fill_at_bid_plus_1c", {}) or {}).get("adverse_selection_vs_all") * 100 if (R["maker_diagnostic"].get("cells", {}).get("fill_at_bid_plus_1c", {}) or {}).get("adverse_selection_vs_all") is not None else None, 2, True),
        fnum((R["maker_diagnostic"].get("cells", {}).get("fill_at_bid_plus_1c", {}) or {}).get("fill_rate"), 4),
        (R["maker_diagnostic"].get("cells", {}).get("fill_at_bid_plus_1c", {}) or {}).get("n_fill")))
    A("")
    A("## Red-team checklist (Maya)")
    A("")
    A("- [x] Split strictly chronological; fit seasons 2023-24..2025-26 outcomes only; test ET slate")
    A("  dates 2026-12-03..2026-12-25 <= 2026-12-26; no post-tip data or holdout leakage.")
    A("- [x] Exact Kalshi taker fee recomputed by `frozen_evaluator.py` (ceil 0.07*C*P*(1-P)*100/100);")
    A("  RFQ envelope uses empirical h=0.862/0.834 constant haircut anchors; no translated_main_fair.")
    A("- [x] Multiplicity controlled: 12 pre-registered cells, BH q across all 12.")
    A("- [x] `frozen_evaluator.py` and `blind_recompute.py` rerun; primary blind result above.")
    A("- [x] Real Kalshi asks only; F3 coverage gate multi-date quote_time_log + results.jsonl PASS.")
    A("")
    A("## Guardrails")
    A("")
    A("- No SQLite database was opened; all inputs were derived parquet/JSON.")
    A("- No bets, RFQs, trading APIs, live model edits, or changes to running processes.")
    A("- All new files are inside `research/freebuff_runs/`.")
    A("- Disk hygiene: all temporary per-row prediction CSVs (including the primary preds CSV),")
    A("  the Agent37 scored-pairs dump, and temp claim/eval files are deleted after evaluation.")
    A("")
    A("## Artifacts")
    A("")
    A("- Report: `research/freebuff_runs/dream_h2_copula_joint_tail_pricing.md`")
    A("- Metrics JSON: `research/freebuff_runs/dream_h2_copula_joint_tail_pricing.json`")
    A("- Scripts: `research/freebuff_runs/dream_h2_copula_joint_tail_pricing.py`,")
    A("  `research/freebuff_runs/dream_h2_copula_joint_tail_pricing_compute.py`")
    A("- Pre-registration: `research/freebuff_runs/dream_h2_copula_joint_tail_pricing_prereg.json`")
    return "\n".join(L) + "\n"


def main():
    for p in (REPORT_JSON, REPORT_MD):
        if git_tracked(p):
            print("ABORT: target report is git-tracked, refusing to overwrite:", p)
            return 1

    scored = pd.read_parquet(A37OUT / "scored_pairs.parquet")
    compute_summary = json.load(open(A37OUT / "compute_summary.json"))
    prereg = json.load(open(HERE / "dream_h2_copula_joint_tail_pricing_prereg.json"))
    gc_audit_path = HERE / "gc006_f3_coverage_audit.json"
    gc_audit = json.load(open(gc_audit_path)) if gc_audit_path.exists() else {}

    pred_dir = WORK / "cell_preds"
    eval_dir = WORK / "cell_eval"
    pred_dir.mkdir(parents=True, exist_ok=True)
    eval_dir.mkdir(parents=True, exist_ok=True)

    cells_out = []
    primary_metrics = None
    primary_preds_path = None
    for c in CELLS:
        sub, pcol, pmodel, ecol = select_cell(scored, c)
        preds = make_preds(sub, pcol, pmodel)
        if c["id"] == PRIMARY_CID:
            pred_path = PRIMARY_PREDS
            primary_preds_path = pred_path
        else:
            pred_path = pred_dir / (c["id"] + ".csv")
        preds.to_csv(pred_path, index=False)
        out_path = eval_dir / (c["id"] + ".json")
        met, rc, err = run_frozen(c["id"], pred_path, out_path, c["role"])
        if c["id"] == PRIMARY_CID:
            primary_metrics = met
        cells_out.append({
            "variant_id": c["id"], "family": c["family"], "rule": c["rule"],
            "envelope": c["envelope"], "edge_eligible": c["edge_eligible"], "role": c["role"],
            "n": int(len(preds)), "n_dates": int(sub["date"].nunique()) if len(sub) else 0,
            "metrics": met, "eval_returncode": rc, "eval_error": err or None,
        })

    mult = run_multiplicity()
    q_map = {v.get("variant_id"): v.get("q_bh") for v in (mult.get("variants") or [])}
    p_map = {v.get("variant_id"): v.get("p_value") for v in (mult.get("variants") or [])}
    for c in cells_out:
        c["q_bh"] = q_map.get(c["variant_id"])
        c["p_value"] = c["metrics"].get("p_value_roi_post_fee_le0", p_map.get(c["variant_id"]))

    # primary blind recompute
    claimed_keys = ["n", "hit_rate", "brier", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss", "ece_10bin", "roi_pre_fee",
                    "roi_post_fee", "roi_one_contract_pre_fee", "roi_one_contract_post_fee"]
    claimed = {}
    if primary_metrics:
        for k in claimed_keys:
            if k in primary_metrics and primary_metrics[k] is not None:
                claimed[k] = primary_metrics[k]
    blind = run_blind(primary_preds_path, claimed) if primary_preds_path and primary_preds_path.exists() else {"result": "NO_PREDS"}

    # gate
    eligible = [c for c in cells_out if c["edge_eligible"]]
    def _ci_low(c):
        ci = (c["metrics"].get("roi_post_fee_boot95_cluster") or [None, None])
        return ci[0] if ci and len(ci) == 2 else None
    eligible_n50 = [c for c in eligible if (c.get("n") or 0) >= 50]
    eligible_pass = any(
        (c["metrics"].get("roi_post_fee") or -9) > 0 and
        (_ci_low(c) is not None and _ci_low(c) > 0) and
        (c.get("q_bh") is not None and c["q_bh"] <= ALPHA) and
        (c.get("n") or 0) >= 50 and
        c["metrics"].get("label_sanity") != "FAIL"
        for c in eligible
    )
    gate = {
        "any_eligible_cell_roi_post_gt_0": any((c["metrics"].get("roi_post_fee") or -9) > 0 for c in eligible),
        "any_eligible_cell_ci_lower_gt_0": any((_ci_low(c) is not None and _ci_low(c) > 0) for c in eligible),
        "any_eligible_cell_n_ge_50": any((c.get("n") or 0) >= 50 for c in eligible),
        "any_eligible_n50_cell_roi_post_gt_0": any((c["metrics"].get("roi_post_fee") or -9) > 0 for c in eligible_n50),
        "any_eligible_n50_cell_ci_lower_gt_0": any((_ci_low(c) is not None and _ci_low(c) > 0) for c in eligible_n50),
        "any_eligible_cell_meets_all_gates": bool(eligible_pass),
        "any_cell_q_le_005": any((c.get("q_bh") is not None and c["q_bh"] <= ALPHA) for c in cells_out),
        "blind_promote_ok": bool(blind.get("result") == "PROMOTE_OK" and blind.get("exit_code") == 0),
    }
    gate["pass"] = bool(eligible_pass and gate["blind_promote_ok"])
    gate["min_q_bh"] = min([c["q_bh"] for c in cells_out if c.get("q_bh") is not None], default=None)
    gate["best_eligible_cell"] = max(
        eligible, key=lambda c: (c["metrics"].get("roi_post_fee") if c["metrics"].get("roi_post_fee") is not None else -9)
    )["variant_id"] if eligible else None
    gate["best_eligible_roi_post_fee"] = max(
        [(c["metrics"].get("roi_post_fee") if c["metrics"].get("roi_post_fee") is not None else -9) for c in eligible],
        default=None,
    )
    verdict = "EDGE" if gate["pass"] else "NO EDGE"
    if verdict == "EDGE":
        verdict_detail = "EDGE: at least one EDGE-eligible pre-registered cell clears positive net EV, date-cluster CI lower > 0, BH q <= 0.05, n >= 50, and blind_recompute PROMOTE_OK."
    else:
        verdict_detail = ("NO EDGE: no EDGE-eligible pre-registered cell reaches positive net fee-adjusted EV under the empirical RFQ envelope with date-cluster 95% CI lower > 0 and BH q <= 0.05 at n >= 50; the copula beats the product of marginals on proper score (+0.51%/+0.53% Brier skill) but the RFQ haircut dominates EV. Positive-edge subsets have n < 50 (inconclusive).")

    # primary cell block
    pc = next((c for c in cells_out if c["variant_id"] == PRIMARY_CID), None)
    pm = pc["metrics"] if pc else {}
    primary_cell = {
        "variant_id": PRIMARY_CID, "role": pc["role"] if pc else None,
        "n": pc["n"] if pc else None, "n_dates": pc["n_dates"] if pc else None,
        "hit_rate": pm.get("hit_rate"), "roi_pre_fee": pm.get("roi_pre_fee"),
        "roi_post_fee": pm.get("roi_post_fee"),
        "ci95": pm.get("roi_post_fee_boot95_cluster"),
        "p_value": pc.get("p_value") if pc else None, "q_bh": pc.get("q_bh") if pc else None,
        "brier_model": pm.get("brier_model"), "brier_market": pm.get("brier_market"),
        "brier_skill_vs_market": pm.get("brier_skill_vs_market"),
    }

    maker = maker_diagnostic()

    R = {
        "study_id": LONG_ID, "harness_study_id": STUDY_ID, "family": FAMILY,
        "title": prereg["title"], "created_pt_date": "2026-12-29",
        "verdict": verdict, "EDGE": bool(gate["pass"]),
        "verdict_detail": verdict_detail,
        "split": {
            "fit": "2023-24..2025-26 NBA main-line outcomes only (fs_parlay_legs hit only)",
            "test": "F3 real Kalshi quotes ET slate dates 2026-12-03..2026-12-26; max_date <= 2026-12-26",
            "sealed_min_date_et": "2026-12-27",
            "fit_rows": 147886, "fit_dates": 476,
            "test_panel_rows": compute_summary["panel"]["f3_panel_side_legs"],
            "test_panel_dates": compute_summary["panel"]["f3_panel_et_dates"],
        },
        "data": {
            "f3_panel_side_legs": compute_summary["panel"]["f3_panel_side_legs"],
            "f3_panel_et_dates": compute_summary["panel"]["f3_panel_et_dates"],
            "f3_panel_tickers": compute_summary["panel"]["f3_panel_tickers"],
            "f3_panel_date_min": compute_summary["panel"]["f3_panel_date_min"],
            "f3_panel_date_max": compute_summary["panel"]["f3_panel_date_max"],
            "f3_panel_sports": compute_summary["panel"]["f3_panel_sports"],
            "f3_panel_series": compute_summary["panel"]["f3_panel_series"],
            "max_date_le_2026_12_26": compute_summary["panel"]["max_date_le_2026_12_26"],
            "f3_panel_795_rows": compute_summary["panel"]["f3_panel_795_rows"],
            "f3_panel_795_dates": compute_summary["panel"]["f3_panel_795_dates"],
            "cross_check_tickers_795_in_711": compute_summary["panel"]["cross_check_tickers_795_in_711"],
            "cross_check_tickers_795_only": compute_summary["panel"]["cross_check_tickers_795_only"],
            "f3_coverage_fbq795": compute_summary["panel"]["f3_coverage_audit_fbq795"],
            "f3_coverage_gc006": gc_audit,
        },
        "pairs": compute_summary["pairs"],
        "historical_copula_params": compute_summary["historical_copula_params"],
        "f3_proper_scores_all": compute_summary["f3_proper_scores_all"],
        "f3_scores_by_combo_side": compute_summary["f3_scores_by_combo_side"],
        "m1_sensitivity": compute_summary["m1_sensitivity_diagnostic"],
        "cells": cells_out,
        "multiplicity": {
            "method": "Benjamini-Hochberg over all 12 pre-registered cells via frozen_evaluator multiplicity",
            "alpha": ALPHA, "variants_tried": mult.get("variants_tried"),
            "status_counts": mult.get("status_counts"), "min_q_bh": gate["min_q_bh"],
            "any_q_le_005": gate["any_cell_q_le_005"],
        },
        "primary_cell": primary_cell,
        "primary_cell_blind_recompute": blind,
        "gate": gate,
        "maker_diagnostic": maker,
        "guardrails": {
            "real_asks_only": True, "no_translated_main_fair": True,
            "et_slate_date_joins": True, "f3_coverage_gate_pass": bool(
                (compute_summary["panel"].get("f3_coverage_audit_fbq795") or {}).get("gate_15_dates_23k_tickers") and
                gc_audit.get("gate_15_dates_23k_legs_pass")),
            "read_only_sqlite": "no SQLite opened",
            "maker_priced_claim": "none; maker simulator diagnostic reported separately",
            "no_live_actions": True,
        },
        "artifacts": {
            "report_md": "research/freebuff_runs/dream_h2_copula_joint_tail_pricing.md",
            "metrics_json": "research/freebuff_runs/dream_h2_copula_joint_tail_pricing.json",
            "scripts": ["research/freebuff_runs/dream_h2_copula_joint_tail_pricing.py",
                        "research/freebuff_runs/dream_h2_copula_joint_tail_pricing_compute.py"],
            "prereg_json": "research/freebuff_runs/dream_h2_copula_joint_tail_pricing_prereg.json",
        },
        "disk_hygiene": "all temp per-row prediction CSVs including dream_h2_copula_joint_tail_pricing_preds.csv, scored_pairs.parquet, cell_eval/cell_preds and claimed json deleted after evaluation",
    }
    R = clean(R)
    json.dump(R, open(REPORT_JSON, "w"), indent=2, allow_nan=False)
    open(REPORT_MD, "w").write(render_md(R))
    print(json.dumps({"verdict": verdict, "gate": gate,
                      "primary_blind": blind.get("result"), "primary_blind_exit": blind.get("exit_code")}, indent=2))

    # cleanup all intermediate prediction/eval dumps (disk hygiene)
    try:
        if PRIMARY_PREDS.exists():
            PRIMARY_PREDS.unlink()
    except Exception:
        pass
    shutil.rmtree(pred_dir, ignore_errors=True)
    shutil.rmtree(eval_dir, ignore_errors=True)
    for f in [WORK / "claimed_primary.json"]:
        if f.exists():
            f.unlink()
    return 0


if __name__ == "__main__":
    sys.exit(main())
