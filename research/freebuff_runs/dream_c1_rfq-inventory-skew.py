#!/usr/bin/env python3
"""00_FBQ-DREAM-20261227-C1-rfq-inventory-skew: RFQ market-maker inventory/skew contrarian prototype.

Reads the compact streak event tables produced by the Agent37 job
(research/freebuff_runs/dream_c1_rfq-inventory-skew_work/a37_out/000/output/) and
research/freebuff_runs/fbq404_work/shadow_sim.parquet join. Writes results JSON and prints a
concise summary. Read-only on all shared inputs; writes only dream_c1_* artifacts inside
research/freebuff_runs/.
"""
import json
import math
import os
import sys
import importlib.util

import numpy as np
import pandas as pd
from scipy import stats

ROOT = "/workspace/master-betting"
FB = os.path.join(ROOT, "research/freebuff_runs")
WORK = os.path.join(FB, "dream_c1_rfq-inventory-skew_work")
A37 = os.path.join(WORK, "a37_out/000/output")
STUDY = "dream_c1_rfq-inventory-skew"
RESULTS_JSON = os.path.join(FB, STUDY + "_results.json")
RESULTS_JSONL = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
SEED = 20261228
B_BOOT = 2000


def load_maker_sim():
    path = os.path.join(FB, "fbq667_work/maker_fill_simulator.py")
    spec = importlib.util.spec_from_file_location("maker_fill_simulator", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def cluster_t_p(dates, vals):
    d = pd.DataFrame({"date": np.asarray(dates), "v": np.asarray(vals, float)})
    d = d[np.isfinite(d["v"])]
    G = d["date"].nunique()
    if G < 2 or len(d) < 3:
        return None, None, int(G)
    means = d.groupby("date")["v"].mean()
    se = means.std(ddof=1) / math.sqrt(G)
    if se == 0 or not np.isfinite(se):
        return None, None, int(G)
    t = float(means.mean() / se)
    p = float(2 * stats.t.sf(abs(t), df=G - 1))
    return p, t, int(G)


def date_boot_roi(dates, pnl, cost, B=B_BOOT, seed=SEED):
    """Date-cluster bootstrap of ROI = sum(pnl)/sum(cost)."""
    d = pd.DataFrame({"date": np.asarray(dates), "pnl": np.asarray(pnl, float),
                      "cost": np.asarray(cost, float)})
    g = d.groupby("date", sort=False).sum()
    G = len(g)
    if G < 2:
        return [None, None], None
    P = g["pnl"].to_numpy(float)
    C = g["cost"].to_numpy(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    roi = P[idx].sum(axis=1) / np.maximum(C[idx].sum(axis=1), 1e-12)
    p_le0 = float((np.sum(roi <= 0.0) + 1.0) / (B + 1.0))
    return [float(np.percentile(roi, 2.5)), float(np.percentile(roi, 97.5))], p_le0


def taker_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def json_native(o):
    if isinstance(o, dict):
        return {str(k): json_native(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [json_native(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return json_native(o.tolist())
    return o


def load_results():
    out = {}
    with open(RESULTS_JSONL) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if isinstance(r, dict) and r.get("ticker") and r.get("result") in ("yes", "no"):
                out[r["ticker"]] = r["result"]
    return out


def main():
    extract_meta = json.load(open(os.path.join(WORK, "extract_meta.json")))
    comp = json.load(open(os.path.join(A37, "compute_summary.json")))
    ev = pd.read_parquet(os.path.join(A37, "streak_events.parquet"))
    shadow = pd.read_parquet(os.path.join(A37, "shadow_streaks.parquet"))
    results = load_results()

    # ---------- coverage / guardrails ----------
    res_tickers = set(results.keys())
    coverage = {
        "quote_time_log_raw_files": int(extract_meta["raw_files"]),
        "quote_time_log_raw_rows": int(extract_meta["raw_rows"]),
        "quote_time_log_raw_unique_tickers": int(extract_meta["raw_unique_tickers"]),
        "quote_time_log_raw_et_dates": int(extract_meta["raw_et_dates"]),
        "liquid_panel_rows": int(comp["panel_rows"]),
        "liquid_panel_tickers": int(comp["panel_tickers"]),
        "liquid_panel_et_dates": int(comp["panel_et_dates"]),
        "liquid_panel_date_min": comp["panel_date_min"],
        "liquid_panel_date_max": comp["panel_date_max"],
        "results_jsonl_settled_tickers": len(res_tickers),
        "joined_results_tickers_in_quote_log": int(
            len(set(ev["ticker"]) & res_tickers)),
        "gate_15_et_dates": bool(comp["panel_et_dates"] >= 15),
        "gate_23k_legs": bool(extract_meta["raw_rows"] >= 23000),
        "f3_gate_pass": bool(comp["panel_et_dates"] >= 15 and extract_meta["raw_rows"] >= 23000),
        "shadow_rows": int(comp["shadow_rows"]),
        "shadow_match_rate_with_quote_log": float(comp["shadow_match_rate"]),
    }

    # ---------- Q: next-quote reversion ----------
    q_cells = []
    q_defs = [
        ("Q1", "abs_streak_ask_ge2", ev["streak_ask"].abs() >= 2, "rev_mid_ask", "rev_ask_ask", "streak_ask"),
        ("Q2", "abs_streak_ask_ge3", ev["streak_ask"].abs() >= 3, "rev_mid_ask", "rev_ask_ask", "streak_ask"),
        ("Q3", "abs_streak_askonly_ge2", ev["streak_askonly"].abs() >= 2, "rev_mid_askonly", "rev_ask_askonly", "streak_askonly"),
        ("Q4", "abs_streak_askonly_ge3", ev["streak_askonly"].abs() >= 3, "rev_mid_askonly", "rev_ask_askonly", "streak_askonly"),
    ]
    for cid, lab, mask, midcol, askcol, sgncol in q_defs:
        d = ev[mask].copy()
        d = d[np.isfinite(d[midcol])]
        n = len(d)
        if n == 0:
            q_cells.append(dict(cell=cid, label=lab, n=0, note="no events with valid next-quote target"))
            continue
        rev_mid = d[midcol].to_numpy(float)
        rev_ask = d[askcol].to_numpy(float)
        p_mid, t_mid, G = cluster_t_p(d["slate_date"].values, rev_mid)
        p_ask, t_ask, _ = cluster_t_p(d["slate_date"].values, rev_ask)
        _, t_mid_gid, G_gid = cluster_t_p(d["gid"].values, rev_mid)
        g = pd.DataFrame({"date": d["slate_date"].values, "v": rev_mid}).groupby("date")["v"].mean()
        rng = np.random.default_rng(SEED)
        bs = np.array([g.to_numpy()[rng.integers(0, len(g), len(g))].mean() for _ in range(B_BOOT)])
        up = d[d[sgncol] > 0]
        dn = d[d[sgncol] < 0]
        q_cells.append(dict(
            cell=cid, label=lab, n=int(n), n_tickers=int(d["ticker"].nunique()), n_dates=int(G),
            mean_rev_mid_ticks=float(rev_mid.mean()),
            mean_rev_ask_ticks=float(rev_ask.mean()),
            pct_reversion_positive=float((rev_mid > 0).mean()),
            pct_negative=float((rev_mid < 0).mean()),
            pct_zero=float((rev_mid == 0).mean()),
            date_cluster_t_mid=t_mid, date_cluster_p_mid=p_mid,
            gid_cluster_t_mid=t_mid_gid, n_gids=int(G_gid),
            date_cluster_t_ask=t_ask, date_cluster_p_ask=p_ask,
            rev_mid_ci_date=[float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
            mean_rev_mid_ticks_up_streak=float(up[midcol].mean()) if len(up) else None,
            mean_rev_mid_ticks_down_streak=float(dn[midcol].mean()) if len(dn) else None,
            n_up=int(len(up)), n_down=int(len(dn)),
        ))

    # ---------- T: taker fade EV, one bet per ticker, first signal ----------
    t_cells = []
    t_defs = [
        ("T1", "abs_streak_ask_ge2", ev["streak_ask"].abs() >= 2, "streak_ask"),
        ("T2", "abs_streak_ask_ge3", ev["streak_ask"].abs() >= 3, "streak_ask"),
        ("T3", "abs_streak_askonly_ge2", ev["streak_askonly"].abs() >= 2, "streak_askonly"),
        ("T4", "abs_streak_askonly_ge3", ev["streak_askonly"].abs() >= 3, "streak_askonly"),
    ]
    t_pred_rows = []
    for cid, lab, mask, sgncol in t_defs:
        d = ev[mask].sort_values(["ticker", "ts_epoch", "slate_date"])
        d = d.drop_duplicates("ticker", keep="first").copy()
        d["sgn"] = np.sign(d[sgncol])
        # fade: yes ask rose (sgn>0) -> buy NO at no_ask = 1 - yes_bid; yes ask fell -> buy YES at yes_ask
        d["trade_side"] = np.where(d["sgn"] > 0, "no", "yes")
        d["price"] = np.where(d["sgn"] > 0, np.round(1.0 - d["yes_bid"], 2), np.round(d["yes_ask"], 2))
        d["result"] = d["ticker"].map(results)
        d = d[d["result"].notna()].copy()
        n = len(d)
        if n == 0:
            t_cells.append(dict(cell=cid, label=lab, n=0, note="no settled bets"))
            continue
        d["outcome"] = (d["result"] == d["trade_side"]).astype(int)
        d["fee"] = taker_fee(d["price"].to_numpy(float))
        d["cost"] = d["price"] + d["fee"]
        d["pnl"] = d["outcome"] - d["price"] - d["fee"]
        p_t, t_t, G = cluster_t_p(d["slate_date"].values, d["pnl"].to_numpy(float))
        _, t_t_gid, G_gid = cluster_t_p(d["gid"].values, d["pnl"].to_numpy(float))
        roi_ci, p_le0 = date_boot_roi(d["slate_date"].values, d["pnl"].to_numpy(float),
                                      d["cost"].to_numpy(float))
        roi = float(d["pnl"].sum() / d["cost"].sum())
        mean_ask = float(d["price"].mean())
        hit = float(d["outcome"].mean())
        t_cells.append(dict(
            cell=cid, label=lab, n=int(n), n_tickers=int(d["ticker"].nunique()),
            n_dates=int(G),
            hit_rate=hit, mean_price=mean_ask, mean_fee=float(d["fee"].mean()),
            ev_per_contract=float(d["pnl"].mean()),
            roi_on_capital_post_fee=roi,
            date_cluster_t_pnl=t_t, date_cluster_p_pnl=p_t,
            gid_cluster_t_pnl=t_t_gid, n_gids=int(G_gid),
            roi_date_ci=roi_ci, p_roi_le0_date_boot=p_le0,
            hit_minus_price=float(hit - mean_ask),
            n_up_streak=int((d["sgn"] > 0).sum()), n_down_streak=int((d["sgn"] < 0).sum()),
            mean_strategy_side_ask=mean_ask,
        ))
        for r in d.itertuples(index=False):
            t_pred_rows.append(dict(
                variant=cid, ticker=r.ticker, gid=r.gid, date=r.slate_date,
                outcome=int(r.outcome), p_market=float(r.price),
                p_model=float(1.0 - r.price), trade_side=r.trade_side,
                side_ask=float(r.price), fee=float(r.fee), pnl=float(r.pnl),
                streak_ask=float(r.streak_ask), streak_askonly=float(r.streak_askonly),
            ))

    # ---------- M: maker fade EV on shadow_sim (CoS-064 guardrail 3) ----------
    mfs = load_maker_sim()
    sh = mfs.standardize_shadow_cache(os.path.join(A37, "shadow_streaks.parquet"))
    m_cells = []
    m_defs = [
        ("M0", "baseline_all_shadow_rows", np.ones(len(sh), bool)),
        ("M1_2", "side_ask_streak_le_m2", sh["side_ask_streak"].to_numpy(float) <= -2),
        ("M1_3", "side_ask_streak_le_m3", sh["side_ask_streak"].to_numpy(float) <= -3),
        ("M2_2", "side_askonly_streak_le_m2", sh["side_askonly_streak"].to_numpy(float) <= -2),
        ("M2_3", "side_askonly_streak_le_m3", sh["side_askonly_streak"].to_numpy(float) <= -3),
    ]
    for cid, lab, mask in m_defs:
        d = sh[mask].copy()
        n = len(d)
        if n == 0:
            m_cells.append(dict(cell=cid, label=lab, n=0, note="no shadow rows"))
            continue
        st_bid = mfs.cell_stats(d, "L_bid", "fill_bid", B=1000, seed=SEED, include_date=True)
        st_1c = mfs.cell_stats(d, "L_1c", "fill_1c", B=1000, seed=SEED + 7, include_date=True)
        pt = st_bid["point"]
        ci_d = st_bid.get("ci_date", {})
        ci_g = st_bid.get("ci_gid", {})
        p_roi = ci_d.get("p_roi_fill_pos")
        m_cells.append(dict(
            cell=cid, label=lab, n=int(n),
            n_tickers=int(d["ticker"].nunique()),
            n_dates=int(d["slate_date"].nunique()),
            n_filled_bid=int(pt["n_fill"]),
            fill_rate_bid=pt["fill_rate"],
            y_all=pt["y_all"],
            y_given_fill=pt["y_fill"],
            adverse_selection_vs_all=pt["adverse_vs_all"],
            maker_fee_rate=0.0175,
            ev_fill_floor_vs_L=float(pt["roi_fill_ceil"]) if pt["roi_fill_ceil"] is not None else None,
            realized_minus_bid=pt["realized_minus_ask"],
            roi_fill_ci_date=ci_d.get("roi_fill_ceil"),
            roi_fill_ci_gid=ci_g.get("roi_fill_ceil"),
            p_roi_fill_le0_date_boot=p_roi,
            fill_rate_ci_date=ci_d.get("fill_rate"),
            y_fill_ci_date=ci_d.get("y_fill"),
            adverse_ci_date=ci_d.get("adverse_vs_all"),
            sensitivity_1c=dict(
                n_filled=int(st_1c["point"]["n_fill"]),
                fill_rate=st_1c["point"]["fill_rate"],
                y_given_fill=st_1c["point"]["y_fill"],
                adverse_selection_vs_all=st_1c["point"]["adverse_vs_all"],
                ev_fill_floor_vs_L=st_1c["point"]["roi_fill_ceil"],
                roi_fill_ci_date=st_1c.get("ci_date", {}).get("roi_fill_ceil"),
                p_roi_fill_le0_date_boot=st_1c.get("ci_date", {}).get("p_roi_fill_pos"),
            ),
        ))

    # ---------- multiplicity: BH across 12 pre-registered cells ----------
    pvals = []
    cell_ids = []
    for c in q_cells:
        cell_ids.append(c["cell"])
        pvals.append(c.get("date_cluster_p_mid"))
    for c in t_cells:
        cell_ids.append(c["cell"])
        pvals.append(c.get("date_cluster_p_pnl"))
    for c in m_cells:
        if c["cell"] == "M0":
            continue
        cell_ids.append(c["cell"])
        pvals.append(c.get("p_roi_fill_le0_date_boot"))
    pv = np.array([np.nan if p is None else p for p in pvals], float)
    q_all = mfs.bh_adjust(pv)
    # family-level BH
    fam = {"Q": [i for i, c in enumerate(cell_ids) if c.startswith("Q")],
           "T": [i for i, c in enumerate(cell_ids) if c.startswith("T")],
           "M": [i for i, c in enumerate(cell_ids) if c.startswith("M")]}
    q_fam = {}
    for k, idxs in fam.items():
        qf = mfs.bh_adjust(pv[idxs])
        for j, i in enumerate(idxs):
            q_fam[cell_ids[i]] = float(qf[j]) if np.isfinite(qf[j]) else None
    multi = {"cells": [], "family_BH_q": q_fam}
    for i, cid in enumerate(cell_ids):
        multi["cells"].append(dict(cell=cid,
                                   p_raw=float(pv[i]) if np.isfinite(pv[i]) else None,
                                   bh_q_all_12=float(q_all[i]) if np.isfinite(q_all[i]) else None,
                                   bh_q_family=q_fam.get(cid)))
    q_by = {x["cell"]: x for x in multi["cells"]}
    for c in q_cells + t_cells:
        mq = q_by.get(c["cell"], {})
        c["bh_q_all_12"] = mq.get("bh_q_all_12")
        c["bh_q_family"] = mq.get("bh_q_family")
    for c in m_cells:
        if c["cell"] in q_by:
            c["bh_q_all_12"] = q_by[c["cell"]]["bh_q_all_12"]
            c["bh_q_family"] = q_by[c["cell"]]["bh_q_family"]

    # ---------- gate evaluation ----------
    q_sig = [c for c in q_cells if c.get("date_cluster_t_mid") is not None
             and c["date_cluster_t_mid"] >= 2.5 and c.get("n", 0) >= 50]
    rev_signal_any = bool(q_sig)
    t_pass = [c for c in t_cells
              if c.get("n", 0) >= 50 and c.get("date_cluster_t_pnl") is not None
              and c["date_cluster_t_pnl"] >= 3.0
              and (c.get("bh_q_all_12") is not None and c["bh_q_all_12"] <= 0.05)
              and c.get("ev_per_contract", -1) > 0 and c.get("roi_on_capital_post_fee", -1) > 0]
    m_pass = [c for c in m_cells if c["cell"] != "M0"
              and c.get("n", 0) >= 50
              and c.get("ev_fill_floor_vs_L") is not None and c["ev_fill_floor_vs_L"] > 0
              and c.get("p_roi_fill_le0_date_boot") is not None
              and c["p_roi_fill_le0_date_boot"] <= 0.05
              and c.get("bh_q_all_12") is not None and c["bh_q_all_12"] <= 0.05]
    m_primary = [c for c in m_cells if c["cell"] in ("M1_2", "M1_3", "M2_2", "M2_3") and c.get("n", 0) >= 50]
    fill_ev_positive = any((c.get("ev_fill_floor_vs_L") or -1) > 0 and
                           (c.get("p_roi_fill_le0_date_boot") or 1) < 0.5 for c in m_primary)
    if t_pass or m_pass:
        verdict_label = "EDGE"
        edge = True
    else:
        edge = False
        if (m_primary and not fill_ev_positive) or (not rev_signal_any):
            verdict_label = "KILL"
        else:
            verdict_label = "NO EDGE / INCONCLUSIVE"
    kill_reasons = []
    if m_primary and not fill_ev_positive:
        kill_reasons.append("fill-conditional maker EV <= 0 after exact maker fee and adverse-selection sim in every maker cell with n>=50")
    if not rev_signal_any:
        kill_reasons.append("no pre-registered revision-streak reversion signal reached date-cluster t >= 2.5")
    verdict = dict(
        label=verdict_label, EDGE=edge,
        edge_pass_cells=[c["cell"] for c in (t_pass + m_pass)],
        revision_signal_t_ge_2_5=rev_signal_any,
        revision_signal_cells=[c["cell"] for c in q_sig],
        fill_conditional_ev_positive_in_n50_cells=bool(fill_ev_positive),
        kill_reasons=kill_reasons,
    )

    # ---------- assemble & save ----------
    out = {
        "study": "00_FBQ-DREAM-20261227-C1-rfq-inventory-skew",
        "title": "Contrarian prototype: RFQ market-maker inventory/skew exploitation via quote-revision streaks",
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "seed": SEED,
        "verdict": verdict,
        "fixed_split": {
            "fit_calibrate": "slate_date <= 2026-12-02 ET",
            "walk_forward_test": "2026-12-03..2026-12-26 ET",
            "holdout_sealed": "2026-12-27+",
            "fit_rows": 0,
            "note": "quote_time_log begins 2026-12-03; rules are pre-registered with no fitted parameters, so all evaluation is out-of-sample walk-forward.",
        },
        "data_coverage": coverage,
        "signal_definition": {
            "ask_revision_ticks": "round((yes_ask_t - yes_ask_{t-1})/0.01), gap <= 360 min",
            "streak_ask": "signed consecutive same-sign non-zero ask revisions",
            "streak_askonly": "same with bid unchanged on every streak step (lagging opposite-side quote)",
            "shadow_side_streak": "side-specific own ask streak; side=no uses no_ask = 1 - yes_bid",
            "step_max_gap_min": 360,
        },
        "quote_reversion_cells": q_cells,
        "taker_fade_cells": t_cells,
        "maker_fade_cells": m_cells,
        "multiplicity": multi,
        "guardrails": {
            "real_vig_quotes_only": "quote_time_log real Kalshi yes_bid/yes_ask (no translated_main_fair)",
            "et_slate_date_from_game_start_utc": True,
            "multi_date_f3_coverage": coverage["f3_gate_pass"],
            "maker_claim_uses_maker_fill_simulator_on_shadow_sim": True,
            "maker_simulator_path": "research/freebuff_runs/fbq667_work/maker_fill_simulator.py",
            "prompt_named_maker_fill_simulator_path": "research/freebuff_runs/maker_fill_simulator.py (absent on disk; reusable FBQ-400 copy at fbq667_work/maker_fill_simulator.py used)",
            "max_date": "2026-12-26",
            "no_live_orders_or_api_calls": True,
        },
        "red_team_checklist": {
            "strict_chronological_split": "no post-tip or holdout rows; signals use only snapshots up to t; targets/outcomes only after; slate_date <= 2026-12-26",
            "exact_kalshi_fees": "taker ceil(0.07*p*(1-p)*100)/100; maker ceil(0.0175*p*(1-p)*100)/100",
            "multiplicity_controlled": "12 pre-registered cells, BH q reported per family and combined",
            "frozen_evaluator_and_blind_recompute": "run on taker preds; see evaluation section",
            "maker_adverse_selection_priced": "maker_fill_simulator cell_stats uses fill-conditional E[y | min ask <= L] with date and gid cluster bootstrap",
        },
        "score": {
            "best_reversion_t": max([c.get("date_cluster_t_mid") or -99 for c in q_cells]),
            "best_taker_t": max([c.get("date_cluster_t_pnl") or -99 for c in t_cells]),
        },
    }
    # attach canonical frozen_evaluator outputs if already computed for the same preds
    for c in out["taker_fade_cells"]:
        fp = os.path.join(WORK, "frozen_%s.json" % c["cell"])
        if os.path.exists(fp):
            fj = json.load(open(fp))
            m = fj.get("metrics", fj)
            c["frozen_evaluator"] = {k: m.get(k) for k in (
                "n", "hit_rate", "roi_pre_fee", "roi_post_fee", "roi_one_contract_pre_fee",
                "roi_one_contract_post_fee", "brier", "brier_market", "brier_skill_vs_market",
                "brier_model", "log_loss", "ece_10bin", "avg_clv")}
    with open(RESULTS_JSON, "w") as fh:
        json.dump(json_native(out), fh, indent=2)

    # save preds CSV (deleted after frozen_evaluator / blind_recompute per disk hygiene)
    preds_path = os.path.join(FB, STUDY + "_preds.csv")
    if t_pred_rows:
        pd.DataFrame(t_pred_rows).to_csv(preds_path, index=False)

    print(json.dumps(json_native({
        "verdict": verdict,
        "coverage": coverage,
        "q_cells": [{k: c.get(k) for k in ("cell", "n", "n_dates", "mean_rev_mid_ticks",
                                            "mean_rev_ask_ticks", "pct_reversion_positive",
                                            "date_cluster_t_mid", "date_cluster_p_mid",
                                            "bh_q_all_12")} for c in q_cells],
        "t_cells": [{k: c.get(k) for k in ("cell", "n", "n_dates", "hit_rate", "mean_price",
                                            "ev_per_contract", "roi_on_capital_post_fee", "date_cluster_t_pnl",
                                            "date_cluster_p_pnl", "bh_q_all_12")} for c in t_cells],
        "m_cells": [{k: c.get(k) for k in ("cell", "n", "n_filled_bid", "fill_rate_bid",
                                            "y_all", "y_given_fill", "adverse_selection_vs_all",
                                            "ev_fill_floor_vs_L", "roi_fill_ci_date",
                                            "p_roi_fill_le0_date_boot", "bh_q_all_12")} for c in m_cells],
        "preds_rows": len(t_pred_rows),
    }), indent=2))


if __name__ == "__main__":
    main()
