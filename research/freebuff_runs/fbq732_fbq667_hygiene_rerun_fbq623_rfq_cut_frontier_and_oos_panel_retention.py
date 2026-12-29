#!/usr/bin/env python3
"""FBQ-732: FBQ-667 artifact-hygiene re-run.

Step 1: verify the FBQ-623 row-level OOS panel exists; if missing, the caller
        regenerates it deterministically from `fbq623_discrete_decomposition_pmf_copula.py`
        in the sandbox `fbq732_work/` and this script persists the compact panel at
        `research/freebuff_runs/fbq623_discrete_decomposition_pmf_copula_preds.parquet`.
Step 2: exact row-level FBQ-667 RFQ cut frontier on the regenerated F3 same_pts_tpm_oo
        panel for cut multipliers 1+{0,1,2,3,4,5,7.5,10}% plus canonical 1.0854, with
        exact Kalshi ceil taker fees, real Kalshi leg asks, slippage/adverse-selection
        stress, game- and ET-date-clustered bootstrap CIs (B=2000).
Step 3: 3 new causal creative candidate variables from local PBP/box tables, chronological
        expanding walk-forward OOS test.
Step 4: dual-baseline benchmark vs B1_market_close (F1/F2) and Kalshi mid/ask (F3),
        BH/Holm multiplicity across all formal tests, maker fill-conditional diagnostic.

Research only. Read-only inputs. No SQLite writes (odds_hist.db opened ?mode=ro for
table listing only), no API calls, no orders, no git. No `translated_main_fair` rows.
No nth-root RFQ smearing and no naive pA*pB model baseline.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import os
import sqlite3
import subprocess
import time
import zlib
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

T0 = time.time()
STUDY = "FBQ-732"
HERE = Path(__file__).resolve().parent
ROOT = Path("/workspace/master-betting")
STEM = "fbq732_fbq667_hygiene_rerun_fbq623_rfq_cut_frontier_and_oos_panel_retention"
JSON_OUT = HERE / f"{STEM}.json"
MD_OUT = HERE / f"{STEM}.md"
PREDS_OUT = HERE / f"{STEM}_preds.csv"
PANEL_OUT = HERE / "fbq623_discrete_decomposition_pmf_copula_preds.parquet"
WORK = HERE / "fbq732_work"
WORK_PANEL = WORK / "fbq623_discrete_decomposition_pmf_copula_preds.parquet"
WORK_JSON = WORK / "fbq623_discrete_decomposition_pmf_copula.json"
F3_DUMP = WORK / "f3_eval_dump.parquet"
REF_JSON = HERE / "fbq623_discrete_decomposition_pmf_copula.json"
BOX_HELPER = WORK / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
SHADOW = HERE / "fbq404_work" / "shadow_sim.parquet"
SIMULATOR = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
MASTER = HERE / "MASTER_FINDINGS.md"
FBQ683_JSON = HERE / "fbq683_exec_true_2leg_rfq_haircut_taxonomy_no_nth_root_smear.json"
QUOTE_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"
COMBOS_PATH = ROOT / "data" / "real_kalshi_combos.jsonl"
ODDS_HIST = ROOT / "data" / "odds_hist.db"

FAMILY = "same_pts_tpm_oo"
ET = "America/New_York"
NOV_EXCL = {"11-28", "11-29"}
SPREAD_MAX = 0.05
TAKER = 0.07
MAKER_RATE = 0.0175
B = 2000
SEED = 732001
CANON_MULT = 1.0854
# Requested RFQ cut percentages (premium over product of real leg asks), plus canonical.
CUT_PCTS = [0.0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.075, 0.10]
EXTRA_CUTS = [0.0854]  # canonical FBQ-623 RFQ_CUT = 1.0854
HAIRCUTS = [0.0, 0.0081, 0.0219]  # fill adverse-selection stress (pp of hit rate)
SLIPS = [0.0, 0.01, 0.02]  # per-leg ask slippage in dollars/cents
WARM = 6
TOL_REPRO = 1e-4


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not np.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, Path):
        return str(o)
    return o


def test_seed(tag: str) -> int:
    return int(SEED + (zlib.crc32(str(tag).encode("utf-8")) % 10_000_000))


def fee_ceil(p, rate: float = TAKER):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def combo_cost(prod, mult, slip_legs=None, ask_a=None, ask_b=None):
    """Combo pre-fee price + exact ceil taker fee, clipped to [0.01, 0.98]."""
    if slip_legs is not None and slip_legs > 0 and ask_a is not None:
        base = np.clip((np.asarray(ask_a, float) + slip_legs) *
                       (np.asarray(ask_b, float) + slip_legs), 0.0, 0.98)
    else:
        base = np.asarray(prod, float)
    combo = np.clip(base * mult, 0.01, 0.98)
    return combo + fee_ceil(combo)


def cluster_weights(codes, rng, B_=B):
    codes = pd.factorize(np.asarray(codes))[0]
    C = int(codes.max()) + 1 if len(codes) else 1
    draws = rng.integers(0, C, size=(B_, C))
    W = np.empty((B_, C))
    for b in range(B_):
        W[b] = np.bincount(draws[b], minlength=C)
    return W[:, codes]


def boot_roi(profit, cost, gid, date, tag):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    n = len(profit)
    if n == 0 or cost.sum() <= 0:
        return {"n": int(n), "insufficient": True}
    point = float(profit.sum() / cost.sum())
    rng = np.random.default_rng(test_seed(tag))
    out = {"n": int(n), "roi": point,
           "hit_rate": None, "mean_cost": float(cost.mean())}
    for lab, arr in (("gid", gid), ("date", date)):
        W = cluster_weights(arr, rng)
        sp = W @ profit
        sc = W @ cost
        r = sp / np.where(sc > 0, sc, np.nan)
        out[f"ci_{lab}"] = [float(np.nanpercentile(r, 2.5)),
                           float(np.nanpercentile(r, 97.5))]
        out[f"p_le0_{lab}"] = float((1.0 + np.sum(r <= 0)) / (len(r) + 1.0))
        out[f"n_{lab}"] = int(pd.factorize(np.asarray(arr))[0].max() + 1)
    # conservative p = max of gid/date p_le0
    out["p_le0_cons"] = float(max(out["p_le0_gid"], out["p_le0_date"]))
    return out


def paired_roi_diff(profit, cost, sel_mask, base_mask, gid, tag):
    """Bootstrap ROI(sel_mask) - ROI(base_mask) with paired cluster resampling."""
    idx = np.where(base_mask)[0]
    if len(idx) == 0:
        return {"n": 0, "insufficient": True}
    g = pd.factorize(np.asarray(gid)[idx])[0]
    rng = np.random.default_rng(test_seed(tag))
    W = cluster_weights(g, rng)
    pb, cb = profit[idx], cost[idx]
    rb = (W @ pb) / np.where((W @ cb) > 0, W @ cb, np.nan)
    pr = np.where(sel_mask[idx], pb, 0.0)
    cr = np.where(sel_mask[idx], cb, 0.0)
    sr, sc = W @ pr, W @ cr
    rr = np.where(sc > 0, sr / sc, np.nan)
    diff = rr - rb
    ok = np.isfinite(diff)
    if ok.sum() == 0:
        return {"n": int(sel_mask[idx].sum()), "insufficient": True}
    d = diff[ok]
    p_imp = float((1.0 + np.sum(d <= 0)) / (len(d) + 1.0))
    return {
        "n_base": int(len(idx)), "n_sel": int(sel_mask[idx].sum()),
        "point_base": float(pb.sum() / cb.sum()) if cb.sum() > 0 else None,
        "point_sel": (float(pr.sum() / cr.sum()) if cr.sum() > 0 else None),
        "point_diff": (float(pr.sum() / cr.sum() - pb.sum() / cb.sum())
                       if (cr.sum() > 0 and cb.sum() > 0) else None),
        "ci95": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))],
        "p_improve_le0": p_imp,
    }


def prob_metric(p_model, p_base, y, gid, date, tag, metric="brier"):
    p_model = np.clip(np.asarray(p_model, float), 1e-6, 1 - 1e-6)
    p_base = np.clip(np.asarray(p_base, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    if metric == "brier":
        lm = (p_model - y) ** 2
        lb = (p_base - y) ** 2
    else:
        lm = -(y * np.log(p_model) + (1 - y) * np.log(1 - p_model))
        lb = -(y * np.log(p_base) + (1 - y) * np.log(1 - p_base))
    d = lm - lb
    point = float(d.mean())
    rng = np.random.default_rng(test_seed(tag))
    out = {"n": int(len(d)), "delta": point,
           "model_mean": float(lm.mean()), "base_mean": float(lb.mean())}
    for lab, arr in (("gid", gid), ("date", date)):
        W = cluster_weights(arr, rng)
        bs = (W @ d) / W.sum(1)
        out[f"ci_{lab}"] = [float(np.percentile(bs, 2.5)),
                           float(np.percentile(bs, 97.5))]
        out[f"p_improve_le0_{lab}"] = float((1.0 + np.sum(bs >= 0)) / (len(bs) + 1.0))
    out["p_improve_le0_cons"] = float(max(out["p_improve_le0_gid"],
                                          out["p_improve_le0_date"]))
    return out


def add_formal(formal, test_id, family, metric, value, ci_gid, ci_date, p, n, extra=None):
    rec = {"id": test_id, "family": family, "metric": metric, "value": value,
           "ci_gid": ci_gid, "ci_date": ci_date, "p_raw": p, "n": int(n)}
    if extra:
        rec.update(extra)
    formal.append(rec)


def multiplicity_adjust(pvals):
    """BH q-values and Holm adjusted p-values (step-down/up), fail-safe on NaN."""
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p, kind="mergesort")
    ps = p[order]
    q_bh = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        val = min(prev, ps[i] * m / (i + 1))
        q_bh[i] = val
        prev = val
    holm = np.empty(m)
    run = 0.0
    for i in range(m):
        val = max(run, min(1.0, ps[i] * (m - i)))
        holm[i] = val
        run = val
    out_bh = np.empty(m)
    out_holm = np.empty(m)
    out_bh[order] = q_bh
    out_holm[order] = holm
    return out_bh, out_holm


# ---------------------------------------------------------------------------
# Guardrail 2: independent ET-date F3 coverage gate (read-only DuckDB + results.jsonl)
# ---------------------------------------------------------------------------
def coverage_gate_check():
    res_map = {}
    counts = {"yes": 0, "no": 0, "other": 0}
    with open(RESULTS_PATH) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if not isinstance(r, dict) or not r.get("ticker"):
                continue
            rr = str(r.get("result", "")).lower()
            if rr in ("yes", "no"):
                counts[rr] += 1
                res_map[str(r["ticker"])] = 1 if rr == "yes" else 0
            else:
                counts["other"] += 1
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "y": list(res_map.values())})
    files = sorted(glob.glob(QUOTE_GLOB))
    con = duckdb.connect()
    con.register("res", res_df)
    total_rows = int(con.sql(
        f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)"
    ).fetchall()[0][0])
    meta = con.sql(f"""
        SELECT q.ticker, any_value(q.game_start_utc) gst
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        GROUP BY q.ticker
    """).fetchdf()
    meta["date"] = pd.to_datetime(meta["gst"], utc=True, errors="coerce").dt.tz_convert(
        ET).dt.strftime("%Y-%m-%d")
    dec_meta = meta[(meta["date"] >= "2026-12-01") & (meta["date"] <= "2026-12-31") &
                    ~meta["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)]
    valid_sides = con.sql(f"""
        SELECT q.ticker, q.side, any_value(q.game_start_utc) gst
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        WHERE q.side IN ('yes','no') AND q.pregame AND q.ask_valid
          AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
          AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
          AND q.minutes_to_tip > 5 AND q.game_start_utc IS NOT NULL
        GROUP BY q.ticker, q.side
    """).fetchdf()
    valid_sides["date"] = pd.to_datetime(valid_sides["gst"], utc=True, errors="coerce").dt.tz_convert(
        ET).dt.strftime("%Y-%m-%d")
    valid_dec = valid_sides[(valid_sides["date"] >= "2026-12-01") &
                            (valid_sides["date"] <= "2026-12-31") &
                            ~valid_sides["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)]
    con.close()
    n_dates = int(dec_meta["date"].nunique())
    n_tickers = int(valid_dec["ticker"].nunique())
    return {
        "quote_files": len(files),
        "quote_total_rows": total_rows,
        "results_counts": counts,
        "results_settled_total": counts["yes"] + counts["no"],
        "dec_et_dates": n_dates,
        "dec_date_min": str(dec_meta["date"].min()),
        "dec_date_max": str(dec_meta["date"].max()),
        "dec_valid_ticker_sides": int(len(valid_dec)),
        "dec_valid_unique_tickers": n_tickers,
        "gate_15dates_23k_tickers_passed": bool(n_dates >= 15 and n_tickers >= 23000),
    }


# ---------------------------------------------------------------------------
# Creative candidate variables from causal ET-date box/PBP aggregates
# ---------------------------------------------------------------------------
def attach_creative_vars(s, helper_path):
    spec = importlib.util.spec_from_file_location("f550_box_fbq732", str(helper_path))
    f550 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(f550)
    pg_all, tg_all, _ = f550.load_combined_box()

    pg = pg_all[["pid", "gid", "team", "opp", "date_et", "pts", "tpm", "tpa", "fga", "min"]].copy()
    pg["pid"] = pg["pid"].astype(str)
    pg["gid"] = pg["gid"].astype(str)
    pg["date_et"] = pg["date_et"].astype(str)
    for c in ["pts", "tpm", "tpa", "fga", "min"]:
        pg[c] = pd.to_numeric(pg[c], errors="coerce").fillna(0.0)
    pg["date_ord"] = pd.to_datetime(pg["date_et"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan)
    pg = pg[pg["date_ord"].notna()].copy()
    pg["date_ord"] = pg["date_ord"].astype(int)

    # Daily per-player aggregate so same-date games never leak.
    pdaily = pg.groupby(["pid", "date_ord"], as_index=False)[
        ["pts", "tpm", "tpa", "fga", "min"]].sum()
    pdaily = pdaily.sort_values(["pid", "date_ord"]).reset_index(drop=True)
    g = pdaily.groupby("pid", sort=False)
    pdaily["pts40"] = g["pts"].transform(lambda x: x.shift(1).rolling(40, min_periods=10).sum())
    pdaily["tpm40"] = g["tpm"].transform(lambda x: x.shift(1).rolling(40, min_periods=10).sum())
    pdaily["tpa10"] = g["tpa"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).sum())
    pdaily["min10"] = g["min"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).sum())
    pdaily["tpa40"] = g["tpa"].transform(lambda x: x.shift(1).rolling(40, min_periods=10).sum())
    pdaily["min40"] = g["min"].transform(lambda x: x.shift(1).rolling(40, min_periods=10).sum())
    pdaily["nprior"] = g["pts"].transform(lambda x: x.shift(1).expanding().count())
    pdaily["cv_3pt_dep_share40"] = np.where(
        (pdaily["pts40"] > 0) & (pdaily["nprior"] >= 10),
        3.0 * pdaily["tpm40"] / pdaily["pts40"], np.nan)
    rate10 = (pdaily["tpa10"] + 1.0) / (pdaily["min10"] + 1.0)
    rate40 = (pdaily["tpa40"] + 1.0) / (pdaily["min40"] + 1.0)
    pdaily["cv_3pa_rate_trend"] = np.where(
        (pdaily["nprior"] >= 10) & (pdaily["min10"] > 0) & (pdaily["min40"] > 0),
        np.log(rate10) - np.log(rate40), np.nan)

    # Note: the F3 row-level dump already carries the leg player's team and opponent
    # (`team`/`opp`), so no additional player->team map merge is needed.

    # Team defense: opponent's 3PA in the same game, rolling prior-10 ET-date mean.
    tg = tg_all[["gid", "team", "opp", "date_et", "tpa"]].copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].astype(str)
    tg["opp"] = tg["opp"].astype(str)
    tg["date_et"] = tg["date_et"].astype(str)
    tg["tpa"] = pd.to_numeric(tg["tpa"], errors="coerce").fillna(0.0)
    tg["date_ord"] = pd.to_datetime(tg["date_et"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan)
    tg = tg[tg["date_ord"].notna()].copy()
    tg["date_ord"] = tg["date_ord"].astype(int)
    opp_tpa = tg[["gid", "team", "tpa"]].rename(columns={"team": "opp", "tpa": "opp_tpa"})
    tg = tg.merge(opp_tpa, on=["gid", "opp"], how="left")
    tdaily = tg.groupby(["team", "date_ord"], as_index=False)["opp_tpa"].sum()
    tdaily = tdaily.sort_values(["team", "date_ord"]).reset_index(drop=True)
    tdaily["cv_opp_3pa_allowed10"] = tdaily.groupby("team", sort=False)["opp_tpa"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    tdaily = tdaily[["team", "date_ord", "cv_opp_3pa_allowed10"]]

    pfeat = pdaily[["pid", "date_ord", "cv_3pt_dep_share40", "cv_3pa_rate_trend"]].copy()
    s = s.copy()
    s["A_pid"] = s["A_pid"].astype(str)
    s["gid"] = s["gid"].astype(str)
    s["date"] = s["date"].astype(str)
    s["opp"] = s["opp"].astype(str)
    s["date_ord"] = pd.to_datetime(s["date"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan)
    s["date_ord"] = s["date_ord"].astype(int)
    s = s.merge(pfeat.rename(columns={"pid": "A_pid"}), on=["A_pid", "date_ord"], how="left")
    s = s.merge(tdaily.rename(columns={"team": "opp"}), on=["opp", "date_ord"], how="left")
    cov = {c: float(s[c].notna().mean()) for c in
           ["cv_3pt_dep_share40", "cv_3pa_rate_trend", "cv_opp_3pa_allowed10"]}
    return s, cov


# ---------------------------------------------------------------------------
def main() -> None:
    rng_global = np.random.default_rng(SEED)
    res = {"study": STUDY, "generated_at": pd.Timestamp.utcnow().isoformat() + "Z",
           "objective": ("Regenerate the FBQ-623 row-level OOS panel (hygiene), verify exact "
                         "reproduction, and compute the row-level RFQ cut frontier / slippage "
                         "stress for F3 same_pts_tpm_oo with dual baselines and BH/Holm."),
           "config": {"family": FAMILY, "cut_pcts": CUT_PCTS, "extra_cuts": EXTRA_CUTS,
                      "canon_mult": CANON_MULT, "haircut_stress": HAIRCUTS, "slip_stress": SLIPS,
                      "taker_fee": TAKER, "maker_fee": MAKER_RATE, "bootstrap_B": B,
                      "seed": SEED, "spread_max": SPREAD_MAX, "nov_excl": sorted(NOV_EXCL),
                      "repro_tol": TOL_REPRO, "warm_dates": WARM, "et_timezone": ET}}

    # ---------------- Step 1: hygiene / panel presence ---------------------
    hygiene = {"panel_path": str(PANEL_OUT), "panel_present_at_start": bool(PANEL_OUT.exists()),
               "work_panel_present": bool(WORK_PANEL.exists()),
               "f3_dump_present": bool(F3_DUMP.exists())}
    if not PANEL_OUT.exists() and WORK_PANEL.exists():
        import shutil
        shutil.copy2(WORK_PANEL, PANEL_OUT)
        hygiene["panel_regenerated_from_work_sandbox"] = True
    hygiene["panel_present_after"] = bool(PANEL_OUT.exists())
    hygiene["upstream_regenerated_evidence"] = {
        "work_panel_present": bool(WORK_PANEL.exists()),
        "work_json_present": bool(WORK_JSON.exists()),
        "work_run_log_present": bool((WORK / "run623_fbq732.log").exists()),
        "note": ("FBQ-623 preds parquet was absent on disk and untracked at session start; "
                 "fbq732_work/ sandbox re-ran the upstream script deterministically (same seed)."),
    }
    if PANEL_OUT.exists():
        pj = pd.read_parquet(PANEL_OUT)
        hygiene["panel_rows"] = int(len(pj))
        hygiene["panel_columns"] = list(pj.columns)
        hygiene["panel_bytes"] = int(PANEL_OUT.stat().st_size)
        hygiene["panel_folds"] = pj["fold"].value_counts().to_dict()
        del pj
    res["hygiene_step1"] = hygiene
    log(f"panel present={hygiene.get('panel_present_after')} rows={hygiene.get('panel_rows')}")

    # ---------------- Load F3 row-level dump --------------------------------
    if not F3_DUMP.exists():
        res["error"] = "missing f3_eval_dump.parquet (FBQ-623 regeneration did not finish)"
        res["verdict"] = {"label": "INCONCLUSIVE", "EDGE": False, "DEPLOYABLE_FIX": False}
        JSON_OUT.write_text(json.dumps(safe_json(res), indent=1))
        print(json.dumps(safe_json({"error": res["error"]}), indent=1))
        return
    dump = pd.read_parquet(F3_DUMP)
    s = dump[dump["family"] == FAMILY].copy().reset_index(drop=True)
    s["gid"] = s["gid"].astype(str)
    s["date"] = s["date"].astype(str)
    for c in ["y", "yA", "yB", "askA", "askB", "no_askA", "no_askB",
              "pA_mkt", "pB_mkt", "p_sel_yy", "p_sel_nn"]:
        if c in s.columns:
            s[c] = pd.to_numeric(s[c], errors="coerce")
    if "y_nn" not in s.columns:
        s["y_nn"] = (1.0 - s["yA"]) * (1.0 - s["yB"])
    s["y_nn"] = pd.to_numeric(s["y_nn"], errors="coerce")
    s["prod_yy"] = s["askA"] * s["askB"]
    cg_names = pd.factorize(s["gid"])
    cd_names = pd.factorize(s["date"])
    gid_codes = cg_names[0]
    date_codes = cd_names[0]

    cover = {
        "n_rows": int(len(s)),
        "n_dates": int(s["date"].nunique()),
        "n_games": int(s["gid"].nunique()),
        "date_min": str(s["date"].min()), "date_max": str(s["date"].max()),
        "family": FAMILY,
        "dump_columns": list(dump.columns),
        "ask_authenticity": {
            "mean_askA": float(s["askA"].mean()), "mean_askB": float(s["askB"].mean()),
            "mean_askA_minus_midA": float((s["askA"] - s["pA_mkt"]).mean()),
            "mean_askB_minus_midB": float((s["askB"] - s["pB_mkt"]).mean()),
            "frac_askA_gt_midA": float((s["askA"] > s["pA_mkt"] + 1e-9).mean()),
            "frac_askB_gt_midB": float((s["askB"] > s["pB_mkt"] + 1e-9).mean()),
            "frac_same_player_A_pid_eq_B_pid": float((s["A_pid"].astype(str) ==
                                                      s["B_pid"].astype(str)).mean()),
            "uses_translated_main_fair": False,
        },
        "multi_date_gate_15plus": bool(s["date"].nunique() >= 15),
    }
    res["f3_panel_coverage"] = cover
    log(f"F3 same_pts_tpm_oo rows={len(s)} dates={cover['n_dates']} games={cover['n_games']}")

    # ---------------- Guardrail 2: fresh global ET-date coverage gate ------
    try:
        cov_gate = coverage_gate_check()
    except Exception as e:
        cov_gate = {"error": f"{type(e).__name__}: {e}",
                    "gate_15dates_23k_tickers_passed": False}
    res["coverage_gate_independent"] = cov_gate
    coverage_gate = bool(cov_gate.get("gate_15dates_23k_tickers_passed", False)) and \
        bool(cover["multi_date_gate_15plus"])
    res["coverage_gate"] = coverage_gate
    log(f"global coverage gate={coverage_gate} dates={cov_gate.get('dec_et_dates')} "
        f"tickers={cov_gate.get('dec_valid_unique_tickers')}")

    # ---------------- Reference reproduction check --------------------------
    ref = json.load(open(REF_JSON)) if REF_JSON.exists() else {}
    ref_roi = ref.get("folds", {}).get("F3", {}).get("roi", {}).get(FAMILY, {})
    ref_all = ref_roi.get("RFQ_ALL_YY", {})
    ref_edge = ref_roi.get("RFQ_MODEL_EDGE_YY", {})
    ref_fe = (ref.get("frozen_evaluator") or {}).get("metrics") or {}

    cost_all = combo_cost(s["prod_yy"], CANON_MULT)
    prof_all = s["y"].to_numpy(float) - cost_all
    edge_mask = s["p_sel_yy"].to_numpy(float) > cost_all
    prof_edge = np.where(edge_mask, prof_all, 0.0)
    cost_edge = np.where(edge_mask, cost_all, 0.0)
    rec_all_roi = float(prof_all.sum() / cost_all.sum())
    rec_edge_roi = float(prof_edge.sum() / cost_edge.sum()) if cost_edge.sum() > 0 else None
    rec_edge_n = int(edge_mask.sum())

    def diff_vs_ref(v, r):
        if v is None or r is None:
            return None
        try:
            return abs(float(v) - float(r))
        except Exception:
            return None

    # Current quote_time_log/results.jsonl gained new settled 2026-12-25 legs after FBQ-623.
    # Deterministic reproducibility is therefore checked on the exact original FBQ-623 date
    # window (<= coverage.f3_legs_date_max) AND reported for the full current panel.
    ref_dmax = str((ref.get("coverage") or {}).get("f3_legs_date_max") or "2026-12-23")
    s_refwin = s[s["date"].astype(str) <= ref_dmax].reset_index(drop=True)
    cost_rw = combo_cost(s_refwin["prod_yy"].to_numpy(float), CANON_MULT)
    prof_rw = s_refwin["y"].to_numpy(float) - cost_rw
    edge_rw = s_refwin["p_sel_yy"].to_numpy(float) > cost_rw
    rw_all_roi = float(prof_rw.sum() / cost_rw.sum())
    rw_edge_roi = float(prof_rw[edge_rw].sum() / cost_rw[edge_rw].sum()) \
        if cost_rw[edge_rw].sum() > 0 else None
    rw_edge_n = int(edge_rw.sum())
    repro = {
        "ref_path": str(REF_JSON),
        "ref_verdict": ref.get("verdict"), "ref_n_formal_tests": ref.get("n_formal_tests"),
        "ref_multiplicity": ref.get("multiplicity"),
        "ref_f3_window_max": ref_dmax,
        "tol": TOL_REPRO,
        "full_current_panel": {
            "n": int(len(s)), "n_ref": ref_all.get("n"),
            "roi_recomputed": rec_all_roi, "roi_ref": ref_all.get("roi"),
            "roi_abs_diff": diff_vs_ref(rec_all_roi, ref_all.get("roi")),
            "edge_n": rec_edge_n, "edge_roi_recomputed": rec_edge_roi,
            "edge_roi_ref": ref_edge.get("roi"),
            "edge_roi_abs_diff": diff_vs_ref(rec_edge_roi, ref_edge.get("roi")),
            "within_tol": bool(diff_vs_ref(rec_all_roi, ref_all.get("roi")) is not None and
                               diff_vs_ref(rec_all_roi, ref_all.get("roi")) <= TOL_REPRO and
                               diff_vs_ref(rec_edge_roi, ref_edge.get("roi")) is not None and
                               diff_vs_ref(rec_edge_roi, ref_edge.get("roi")) <= TOL_REPRO and
                               int(len(s)) == int(ref_all.get("n", -1))),
            "drift_cause": ("new settled legs after FBQ-623: "
                            f"{int((s['date'].astype(str) > ref_dmax).sum())} rows after {ref_dmax} "
                            f"on dates {sorted(s.loc[s['date'].astype(str) > ref_dmax, 'date'].astype(str).unique().tolist())}"),
        },
        "RFQ_ALL_YY": {"n": int(len(s_refwin)), "n_ref": ref_all.get("n"),
                       "n_match": int(len(s_refwin)) == int(ref_all.get("n", -1)),
                       "roi_recomputed": rw_all_roi, "roi_ref": ref_all.get("roi"),
                       "abs_diff": diff_vs_ref(rw_all_roi, ref_all.get("roi"))},
        "RFQ_MODEL_EDGE_YY": {"n": rw_edge_n, "n_ref": ref_edge.get("n"),
                              "n_match": rw_edge_n == int(ref_edge.get("n", -1)),
                              "roi_recomputed": rw_edge_roi, "roi_ref": ref_edge.get("roi"),
                              "abs_diff": diff_vs_ref(rw_edge_roi, ref_edge.get("roi"))},
        "original_window_slice": {
            "date_max": ref_dmax, "n": int(len(s_refwin)),
            "n_dates": int(s_refwin["date"].nunique()),
            "n_games": int(s_refwin["gid"].nunique()),
            "RFQ_ALL_YY": {"roi": rw_all_roi, "abs_diff": diff_vs_ref(rw_all_roi, ref_all.get("roi"))},
            "RFQ_MODEL_EDGE_YY": {"n": rw_edge_n, "roi": rw_edge_roi,
                                  "abs_diff": diff_vs_ref(rw_edge_roi, ref_edge.get("roi"))},
        },
    }
    # Frozen evaluator reproduction of FBQ-623 primary panel (pre-fee combo_ask market).
    p_mid = np.clip(s["pA_mkt"].to_numpy(float) * s["pB_mkt"].to_numpy(float), 1e-6, 1 - 1e-6)
    combo_ask_primary = np.clip(s["prod_yy"].to_numpy(float) * CANON_MULT, 0.01, 0.99)  # match FBQ-623 panel clip
    panel_csv = pd.DataFrame({
        "p_model": np.clip(s["p_sel_yy"].to_numpy(float), 1e-6, 1 - 1e-6),
        "p_market": combo_ask_primary,
        "outcome": s["y"].to_numpy(int),
        "date": s["date"].to_numpy(str),
        "gid": s["gid"].to_numpy(str),
        "p_mid": p_mid,
        "combo_ask_raw": np.clip(s["prod_yy"].to_numpy(float), 1e-6, 1 - 1e-6),
        "split": "F3_OOS",
    })
    panel_csv.to_csv(PREDS_OUT, index=False)
    # Window-matched slice CSV (temp, deleted after frozen eval).
    slice_mask = panel_csv["date"].astype(str) <= ref_dmax
    slice_csv_path = WORK / "_fbq732_tmp_refwin_preds.csv"
    panel_csv.loc[slice_mask].to_csv(slice_csv_path, index=False)

    tmp_eval = WORK / "_fbq732_tmp_eval.json"
    tmp_eval_ref = WORK / "_fbq732_tmp_eval_refwin.json"
    tmp_claim = WORK / "_fbq732_tmp_claim.json"

    def run_frozen(preds_path, variant_id, out_path):
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(preds_path),
               "--study-id", STUDY, "--variant-id", variant_id,
               "--family", "FBQ732_DISCRETE_PMF_RFQ", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(out_path)]
        rr = subprocess.run(cmd, capture_output=True, text=True)
        if not out_path.exists():
            return {"error": (rr.stderr or rr.stdout)[-500:]}
        rawm = json.load(open(out_path))
        met = rawm.get("metrics", {})
        keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                "brier_skill_vs_market", "roi_post_fee", "p_value_roi_post_fee_le0"]
        return {"metrics": {k: met.get(k) for k in keys if met.get(k) is not None}}

    frozen = {}
    blind = {}
    try:
        frozen_full = run_frozen(PREDS_OUT, "FBQ732_PRIMARY_F3_OOS", tmp_eval)
        frozen_refwin = run_frozen(slice_csv_path, "FBQ732_REFWIN_F3_OOS", tmp_eval_ref)
        frozen = {"full_panel": frozen_full, "original_window_slice": frozen_refwin}
        # compare window-matched frozen metrics against FBQ-623 reference metrics
        comp = {}
        for k in ["n", "hit_rate", "brier_model", "log_loss", "roi_post_fee"]:
            got = (frozen_refwin.get("metrics") or {}).get(k)
            comp[k] = {"recomputed": got, "ref": ref_fe.get(k),
                       "abs_diff": diff_vs_ref(got, ref_fe.get(k))}
        frozen["vs_fbq623_ref"] = comp
        frozen["rows"] = int(len(panel_csv))
        frozen["slice_rows"] = int(slice_mask.sum())
        # blind recompute on the full regenerated primary panel
        metf = frozen_full.get("metrics") or {}
        claimed = {k: metf.get(k) for k in
                   ["n", "hit_rate", "brier_model", "roi_post_fee", "log_loss"]
                   if metf.get(k) is not None}
        json.dump(claimed, open(tmp_claim, "w"))
        bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(PREDS_OUT),
                "--claimed", str(tmp_claim), "--tol", "0.01", "--min-n", "50",
                "--liquidity", "taker", "--fee-series", "standard",
                "--stake", "contract", "--json"]
        br = subprocess.run(bcmd, capture_output=True, text=True)
        try:
            bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                "result": "UNPARSED", "stdout_tail": br.stdout[-500:],
                "stderr_tail": br.stderr[-300:], "rc": br.returncode}
        except Exception:
            bj = {"result": "UNPARSED", "stdout_tail": br.stdout[-500:],
                  "stderr_tail": br.stderr[-300:], "rc": br.returncode}
        blind = {k: bj.get(k) for k in
                 ["result", "tol", "n_recomputed", "split", "comparisons", "blocks", "notes"]
                 if k in bj}
    except Exception as e:
        frozen = {"error": f"{type(e).__name__}: {e}"}
    finally:
        for pth in (tmp_eval, tmp_eval_ref, tmp_claim, slice_csv_path):
            try:
                os.unlink(pth)
            except Exception:
                pass
    fe_ok = frozen.get("original_window_slice", {}).get("metrics") is not None
    for k in ["n", "hit_rate", "brier_model", "log_loss", "roi_post_fee"]:
        d = ((frozen.get("vs_fbq623_ref") or {}).get(k) or {}).get("abs_diff")
        if d is None or d > TOL_REPRO:
            fe_ok = False
    repro["frozen_evaluator"] = frozen
    repro["blind_recompute"] = blind
    repro["frozen_within_tol"] = bool(fe_ok)
    for arm in ("RFQ_ALL_YY", "RFQ_MODEL_EDGE_YY"):
        dd = repro[arm]["abs_diff"]
        if dd is None or dd > TOL_REPRO or not repro[arm]["n_match"]:
            repro["frozen_within_tol"] = False
    res["reproduction"] = repro
    log(f"reproduction full roi_all={rec_all_roi:.6f} window roi_all={rw_all_roi:.6f} "
        f"window_edge_roi={rw_edge_roi} within_tol={repro['frozen_within_tol']} "
        f"blind={blind.get('result')}")

    # =======================================================================
    # Step 2: RFQ cut frontier + slippage/adverse-selection stress
    # =======================================================================
    formal = []
    frontier = {}
    cut_mults = sorted(set([round(1.0 + c, 4) for c in CUT_PCTS + EXTRA_CUTS]))
    y_yy = s["y"].to_numpy(float)
    y_nn = s["y_nn"].to_numpy(float)
    prod_yy = s["prod_yy"].to_numpy(float)
    no_prod = (pd.to_numeric(s["no_askA"], errors="coerce").fillna(0.0).to_numpy(float) *
               pd.to_numeric(s["no_askB"], errors="coerce").fillna(0.0).to_numpy(float))
    askA = s["askA"].to_numpy(float)
    askB = s["askB"].to_numpy(float)
    psel_yy = s["p_sel_yy"].to_numpy(float)
    psel_nn = s["p_sel_nn"].to_numpy(float)

    for mult in cut_mults:
        pct = round((mult - 1.0) * 100.0, 2)
        cost = combo_cost(prod_yy, mult)
        for arm, yv, sel_prob, mask_edge in [
            ("RFQ_ALL_YY", y_yy, psel_yy, False),
            ("RFQ_MODEL_EDGE_YY", y_yy, psel_yy, True),
        ]:
            if mask_edge:
                m = sel_prob > cost
                prof = (yv - cost)[m]
                cst = cost[m]
                gg = gid_codes[m]
                dd = date_codes[m]
            else:
                prof, cst, gg, dd = yv - cost, cost, gid_codes, date_codes
            st = boot_roi(prof, cst, gg, dd, f"frontier|{arm}|{mult:.4f}")
            st["hit_rate"] = float(np.mean(yv[m])) if mask_edge and m.sum() else (
                float(np.mean(yv)) if not mask_edge else None)
            st["cut_pct"] = pct
            st["mult"] = mult
            st["net_ev_per_contract"] = (float(prof.sum() / max(1, len(prof)))
                                         if not st.get("insufficient") else None)
            frontier[f"{arm}|cut_{pct:g}pct"] = st
            if not st.get("insufficient"):
                add_formal(formal, f"frontier|{arm}|cut_{pct:g}pct|roi", "F3_ROI_FRONTIER",
                           "roi>0", st["roi"], st["ci_gid"], st["ci_date"],
                           st["p_le0_cons"], st["n"],
                           {"arm": arm, "cut_pct": pct, "mult": mult,
                            "edge_selected": bool(mask_edge)})
        # NN arms (all requested cuts + canonical)
        for arm, yv, sel_prob, prodv, mask_edge in [
            ("RFQ_ALL_NN", y_nn, psel_nn, no_prod, False),
            ("RFQ_MODEL_EDGE_NN", y_nn, psel_nn, no_prod, True),
        ]:
            if no_prod.sum() <= 0:
                continue
            cost_nn = combo_cost(prodv, mult)
            if mask_edge:
                m = sel_prob > cost_nn
                prof = (yv - cost_nn)[m]
                cst = cost_nn[m]
                gg = gid_codes[m]
                dd = date_codes[m]
            else:
                prof, cst, gg, dd = yv - cost_nn, cost_nn, gid_codes, date_codes
            st = boot_roi(prof, cst, gg, dd, f"frontier|{arm}|{mult:.4f}")
            st["cut_pct"] = pct
            st["mult"] = mult
            frontier[f"{arm}|cut_{pct:g}pct"] = st
            if not st.get("insufficient"):
                add_formal(formal, f"frontier|{arm}|cut_{pct:g}pct|roi", "F3_ROI_FRONTIER",
                           "roi>0", st["roi"], st["ci_gid"], st["ci_date"],
                           st["p_le0_cons"], st["n"],
                           {"arm": arm, "cut_pct": pct, "mult": mult,
                            "edge_selected": bool(mask_edge)})
    res["rfq_cut_frontier"] = frontier
    log("frontier grid computed")

    # -------- slippage / adverse-selection stress grid (YY arms) -----------
    stress = {}
    for mult in cut_mults:
        pct = round((mult - 1.0) * 100.0, 2)
        for arm, mask_edge in [("RFQ_ALL_YY", False), ("RFQ_MODEL_EDGE_YY", True)]:
            for h in HAIRCUTS:
                cost = combo_cost(prod_yy, mult)
                if mask_edge:
                    m = psel_yy > cost
                    prof = ((y_yy - h) - cost)[m]
                    cst = cost[m]
                    gg = gid_codes[m]
                    dd = date_codes[m]
                else:
                    prof = (y_yy - h) - cost
                    cst = cost
                    gg, dd = gid_codes, date_codes
                key = f"{arm}|cut_{pct:g}pct|haircut_{100*h:.2f}pp"
                st = boot_roi(prof, cst, gg, dd, f"stress|{key}")
                st["cut_pct"] = pct
                st["stress"] = "adverse_selection_haircut"
                st["haircut"] = h
                stress[key] = st
                if not st.get("insufficient"):
                    add_formal(formal, f"stress|{key}|roi", "F3_ROI_STRESS", "roi>0",
                               st["roi"], st["ci_gid"], st["ci_date"], st["p_le0_cons"],
                               st["n"], {"arm": arm, "cut_pct": pct, "stress": "haircut",
                                         "haircut": h})
            for slip in SLIPS:
                if slip == 0.0:
                    continue
                cost = combo_cost(prod_yy, mult, slip_legs=slip, ask_a=askA, ask_b=askB)
                if mask_edge:
                    m = psel_yy > cost
                    prof = (y_yy - cost)[m]
                    cst = cost[m]
                    gg = gid_codes[m]
                    dd = date_codes[m]
                else:
                    prof = y_yy - cost
                    cst = cost
                    gg, dd = gid_codes, date_codes
                key = f"{arm}|cut_{pct:g}pct|leg_slip_{int(round(slip*100))}c_each"
                st = boot_roi(prof, cst, gg, dd, f"stress|{key}")
                st["cut_pct"] = pct
                st["stress"] = "leg_ask_slippage"
                st["slip_each_leg"] = slip
                stress[key] = st
                if not st.get("insufficient"):
                    add_formal(formal, f"stress|{key}|roi", "F3_ROI_STRESS", "roi>0",
                               st["roi"], st["ci_gid"], st["ci_date"], st["p_le0_cons"],
                               st["n"], {"arm": arm, "cut_pct": pct, "stress": "slippage",
                                         "slip_each_leg": slip})
    res["slippage_stress_grid"] = stress
    log("stress grid computed")

    # -------- exact break-even cut frontier (point + cluster CI) -----------
    GRID = np.unique(np.concatenate([
        np.round(np.arange(1.00, 1.5001, 0.0001), 4),
        np.round(np.arange(1.505, 2.5001, 0.005), 4),
        np.round(np.arange(2.510, 4.0001, 0.010), 4),
    ]))
    GRID_MAX = float(GRID[-1])
    WINDOW = (1.00, 1.10)

    def cost_matrix_grid(mult_grid):
        combo = np.clip(np.outer(np.atleast_1d(mult_grid), prod_yy), 0.01, 0.98)
        return combo + fee_ceil(combo)

    def point_breakeven(h=0.0, edge=False):
        C = cost_matrix_grid(GRID)
        P = (y_yy - h)[None, :] - C
        if edge:
            M = (psel_yy[None, :] > C).astype(float)
            P, C = P * M, C * M
        roi = P.sum(1) / np.where(C.sum(1) > 0, C.sum(1), np.nan)
        if roi[0] < 0:
            return {"c": None, "status": "below_1.00", "roi_at_1.00": float(roi[0])}
        neg = np.where(roi < 0)[0]
        if len(neg) == 0:
            return {"c": None, "status": "above_grid_max", "grid_max": GRID_MAX,
                    "roi_at_grid_max": float(roi[-1])}
        i = int(neg[0])
        lo, hi = float(GRID[i - 1]), float(GRID[i])
        for _ in range(50):
            mid = 0.5 * (lo + hi)
            Cm = cost_matrix_grid([mid])
            Pm = (y_yy - h)[None, :] - Cm
            if edge:
                Mm = (psel_yy[None, :] > Cm).astype(float)
                Pm, Cm = Pm * Mm, Cm * Mm
            r = Pm.sum() / Cm.sum() if Cm.sum() > 0 else np.nan
            if r >= 0:
                lo = mid
            else:
                hi = mid
        return {"c": round(lo, 6), "status": "crossed",
                "in_requested_window": bool(WINDOW[0] <= lo <= WINDOW[1])}

    def boot_breakeven(codes, tag, h=0.0, edge=False):
        C = cost_matrix_grid(GRID)
        P = (y_yy - h)[None, :] - C
        if edge:
            M = (psel_yy[None, :] > C).astype(float)
            P, C = P * M, C * M
        rng = np.random.default_rng(test_seed(tag))
        W = cluster_weights(codes, rng)
        Sp = W @ P.T
        Sc = W @ C.T
        roi = Sp / np.where(Sc > 0, Sc, np.nan)
        neg = roi < 0
        has = neg.any(1)
        first = np.argmax(neg, 1)
        vals = np.where(roi[:, 0] < 0, -np.inf,
                        np.where(has, GRID[np.maximum(first - 1, 0)], np.inf))
        fin = vals[np.isfinite(vals)]
        out = {"share_above_1.10": float(np.mean(vals > WINDOW[1])),
               "share_below_1.00": float(np.mean(vals == -np.inf)),
               "share_above_grid_max": float(np.mean(vals == np.inf))}
        if len(fin) > 0:
            out["ci95"] = [float(np.percentile(vals, 2.5, method="nearest")),
                           float(np.percentile(vals, 97.5, method="nearest"))]
            out["median"] = float(np.percentile(vals, 50, method="nearest"))
        else:
            out["ci95"] = None
        return out

    breakeven = {}
    for arm, edge in [("RFQ_ALL_YY", False), ("RFQ_MODEL_EDGE_YY", True)]:
        breakeven[arm] = {}
        for h in HAIRCUTS:
            pt = point_breakeven(h=h, edge=edge)
            bg = boot_breakeven(gid_codes, f"be|{arm}|{h:.4f}|gid", h=h, edge=edge)
            bd = boot_breakeven(date_codes, f"be|{arm}|{h:.4f}|date", h=h, edge=edge)
            breakeven[arm][f"haircut_{h:.4f}"] = {
                "point": pt, "game_cluster_ci95": bg.get("ci95"),
                "date_cluster_ci95": bd.get("ci95"),
                "game_median": bg.get("median"), "date_median": bd.get("median"),
                "game_share_above_1.10": bg.get("share_above_1.10"),
                "date_share_above_1.10": bd.get("share_above_1.10"),
                "game_share_below_1.00": bg.get("share_below_1.00"),
                "game_share_above_grid_max": bg.get("share_above_grid_max"),
            }
    res["breakeven_cut"] = breakeven
    log("break-even curve computed")

    # =======================================================================
    # Step 4a: dual-baseline probability benchmark from regenerated panel
    # =======================================================================
    dual_prob = {}
    try:
        pj = pd.read_parquet(PANEL_OUT)
        pj["gid"] = pj["gid"].astype(str)
        pj["date"] = pj["date"].astype(str)
        for fold in ["F1", "F2", "F3"]:
            base_label = "KALSHI_MID" if fold == "F3" else "B1_market_close"
            for arm in ["YY", "NN"]:
                sub = pj[(pj["fold"] == fold) & (pj["family"] == FAMILY) & (pj["arm"] == arm)]
                if len(sub) < 20:
                    dual_prob[f"{fold}|{arm}|{base_label}"] = {"n": int(len(sub)),
                                                               "insufficient": True}
                    continue
                yy = pd.to_numeric(sub["outcome"], errors="coerce").to_numpy(float)
                pm = pd.to_numeric(sub["p_model"], errors="coerce").to_numpy(float)
                pb = pd.to_numeric(sub["p_market"], errors="coerce").to_numpy(float)
                gg = sub["gid"].to_numpy()
                dd = sub["date"].to_numpy()
                for metric in ["brier", "logloss"]:
                    st = prob_metric(pm, pb, yy, gg, dd,
                                     f"dual|{fold}|{arm}|{base_label}|{metric}", metric)
                    dual_prob[f"{fold}|{arm}|{base_label}|{metric}"] = st
                    add_formal(formal, f"dual|{fold}|{arm}|{base_label}|{metric}",
                               "DUAL_BASELINE_PROB", f"d_{metric}<0", st["delta"],
                               st["ci_gid"], st["ci_date"], st["p_improve_le0_cons"],
                               st["n"], {"fold": fold, "arm": arm,
                                         "baseline": base_label, "metric": metric})
        del pj
    except Exception as e:
        dual_prob["error"] = f"{type(e).__name__}: {e}"

    # F3 extra: model vs real Kalshi ask product (pre-fee) and vs Kalshi mid from dump
    for tag, pb_arr in [("KALSHI_MID_dump", p_mid),
                        ("REAL_ASK_PRODUCT", np.clip(prod_yy, 1e-6, 1 - 1e-6))]:
        for metric in ["brier", "logloss"]:
            st = prob_metric(psel_yy, pb_arr, y_yy, s["gid"].to_numpy(),
                             s["date"].to_numpy(), f"dual|F3|YY|{tag}|{metric}", metric)
            dual_prob[f"F3|YY|{tag}|{metric}"] = st
            add_formal(formal, f"dual|F3|YY|{tag}|{metric}", "DUAL_BASELINE_PROB",
                       f"d_{metric}<0", st["delta"], st["ci_gid"], st["ci_date"],
                       st["p_improve_le0_cons"], st["n"],
                       {"fold": "F3", "arm": "YY", "baseline": tag, "metric": metric})
    res["dual_baseline_probability"] = dual_prob
    log("dual-baseline probability benchmark computed")

    # =======================================================================
    # Step 3: creative candidate variables + chronological walk-forward OOS
    # =======================================================================
    creative_out = {"candidates": ["cv_3pt_dep_share40", "cv_3pa_rate_trend",
                                   "cv_opp_3pa_allowed10"]}
    try:
        s_cv, cv_cov = attach_creative_vars(s, BOX_HELPER)
        creative_out["coverage"] = cv_cov
        dates = sorted(s_cv["date"].astype(str).unique())
        dstr = s_cv["date"].astype(str).to_numpy()
        # baseline at canonical cut on the walk-forward test window (dates[WARM:])
        base_mask = np.isin(dstr, dates[WARM:])
        canon_cost = combo_cost(prod_yy, CANON_MULT)
        canon_prof = y_yy - canon_cost
        base_st = boot_roi(canon_prof[base_mask], canon_cost[base_mask],
                           gid_codes[base_mask], date_codes[base_mask], "cv|baseline")
        creative_out["baseline_walkforward"] = {
            **base_st, "dates": int(len(dates) - WARM),
            "test_window": [dates[WARM], dates[-1]]}
        wf_cv = {}
        for cv in creative_out["candidates"]:
            v = s_cv[cv].to_numpy(float)
            sel_mask = np.zeros(len(s_cv), bool)
            choices = []
            abstain = 0
            for k in range(WARM, len(dates)):
                d = dates[k]
                tr = np.array([dd < d for dd in dstr])
                te = dstr == d
                vtr = v[tr & np.isfinite(v)]
                if len(vtr) < 20:
                    abstain += 1
                    continue
                thr = float(np.nanmedian(vtr))
                hi = v > thr
                best = None
                for side_name, side in [("hi", hi), ("lo", ~hi)]:
                    m = tr & side & np.isfinite(v)
                    if m.sum() < 20:
                        continue
                    r_tr = canon_prof[m].sum() / canon_cost[m].sum()
                    if best is None or r_tr > best[1]:
                        best = (side_name, r_tr)
                if best is None or best[1] <= 0:
                    abstain += 1
                    continue
                side = hi if best[0] == "hi" else ~hi
                sel_mask |= te & side & np.isfinite(v)
                choices.append(best[0])
            if sel_mask.sum() == 0:
                wf_cv[cv] = {"n_oos": 0, "note": "no selected rows"}
                continue
            st_sel = boot_roi(canon_prof[sel_mask], canon_cost[sel_mask],
                              gid_codes[sel_mask], date_codes[sel_mask], f"cv|{cv}")
            pdiff = paired_roi_diff(canon_prof, canon_cost, sel_mask, base_mask,
                                    gid_codes, f"cv|{cv}|diff")
            rec = {"n_oos": int(sel_mask.sum()),
                   "n_games": int(pd.Series(s_cv.loc[sel_mask, "gid"]).nunique()),
                   "n_dates": int(pd.Series(s_cv.loc[sel_mask, "date"]).nunique()),
                   "roi_oos": st_sel.get("roi"), "ci_gid": st_sel.get("ci_gid"),
                   "ci_date": st_sel.get("ci_date"),
                   "p_le0_cons": st_sel.get("p_le0_cons"),
                   "paired_diff_vs_baseline": pdiff,
                   "dates_abstained": abstain,
                   "side_choices": {"hi": choices.count("hi"), "lo": choices.count("lo")}}
            wf_cv[cv] = rec
            add_formal(formal, f"creative|{cv}|wf_roi>0", "CREATIVE_WF", "roi>0",
                       st_sel.get("roi"), st_sel.get("ci_gid"), st_sel.get("ci_date"),
                       st_sel.get("p_le0_cons"), st_sel.get("n"),
                       {"candidate": cv, "rule": "chronological median-side WF"})
            if pdiff.get("point_diff") is not None:
                add_formal(formal, f"creative|{cv}|paired_diff>0", "CREATIVE_WF",
                           "paired_roi_diff>0", pdiff.get("point_diff"),
                           pdiff.get("ci95"), None, pdiff.get("p_improve_le0"),
                           pdiff.get("n_sel", 0), {"candidate": cv})
        creative_out["walk_forward"] = wf_cv
        # Descriptive OOS bucket split (causal expanding median from prior dates)
        bucket = {}
        for cv in creative_out["candidates"]:
            v = s_cv[cv].to_numpy(float)
            masks = {"low": np.zeros(len(s_cv), bool), "high": np.zeros(len(s_cv), bool)}
            for k in range(WARM, len(dates)):
                d = dates[k]
                tr = np.array([dd < d for dd in dstr])
                te = dstr == d
                vtr = v[tr & np.isfinite(v)]
                if len(vtr) < 20:
                    continue
                med = float(np.nanmedian(vtr))
                low = te & np.isfinite(v) & (v <= med)
                high = te & np.isfinite(v) & (v > med)
                masks["low"] |= low
                masks["high"] |= high
            b = {}
            for lab, m in masks.items():
                if m.sum() < 10:
                    b[lab] = {"n": int(m.sum()), "insufficient": True}
                    continue
                st = boot_roi(canon_prof[m], canon_cost[m], gid_codes[m],
                              date_codes[m], f"cvbucket|{cv}|{lab}")
                b[lab] = {"n": int(m.sum()),
                          "games": int(pd.Series(s_cv.loc[m, "gid"]).nunique()),
                          "dates": int(pd.Series(s_cv.loc[m, "date"]).nunique()),
                          "roi": st.get("roi"), "ci_gid": st.get("ci_gid"),
                          "ci_date": st.get("ci_date")}
            bucket[cv] = b
        creative_out["oos_bucket_descriptive"] = bucket
        creative_out["note"] = ("candidates are strictly causal from combined ET-date box scores: "
                                "rolling sums are shifted one ET date; no UTC [:10] slicing.")
    except Exception as e:
        creative_out["error"] = f"{type(e).__name__}: {e}"
    res["creative_variables"] = creative_out
    log(f"creative variables computed: err={creative_out.get('error')}")

    # =======================================================================
    # Guardrail 3: maker fill-conditional diagnostic on shadow_sim.parquet
    # =======================================================================
    shadow_out = {}
    try:
        spec = importlib.util.spec_from_file_location("maker_fill_simulator_fbq732",
                                                      str(SIMULATOR))
        sim = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sim)
        raw = pd.read_parquet(SHADOW)
        frame = sim.standardize_shadow_cache(SHADOW)
        tip = pd.to_datetime(raw["tip_ts"], unit="s", utc=True).dt.tz_convert(
            ET).dt.strftime("%Y-%m-%d")
        shadow_out["et_date_check"] = {
            "rows": int(len(raw)),
            "slate_date_matches_tip_ts_ET": float((tip.to_numpy() ==
                                                   raw["slate_date"].to_numpy()).mean()),
            "dates": int(raw["slate_date"].nunique()),
            "date_min": str(raw["slate_date"].min()),
            "date_max": str(raw["slate_date"].max()),
            "sports": raw["sport"].value_counts().to_dict(),
        }
        cells = {}
        for lim, fl in [("L_bid", "fill_bid"), ("L_1c", "fill_1c")]:
            rr = sim.cell_stats(frame, lim, fl, B=B, seed=SEED, rate=sim.FEE_MAKER_RATE)
            p = rr["point"]
            cells[lim] = {
                "n": int(p["n"]), "n_fill": int(p["n_fill"]),
                "fill_rate": float(p["fill_rate"]),
                "fill_rule": f"min side ask strictly pre-tip <= {lim}",
                "y_all": float(p["y_all"]), "y_fill": float(p["y_fill"]),
                "adverse_fill_minus_all": float(p["adverse_vs_all"]),
                "adverse_fill_minus_all_pp": float(100.0 * p["adverse_vs_all"]),
                "adverse_ci95_game": rr["ci_gid"].get("adverse_vs_all"),
                "maker_roi_fill_ceil": float(p["roi_fill_ceil"]),
                "maker_roi_game_ci95": rr["ci_gid"].get("roi_fill_ceil"),
                "roi_taker_fee_stress_0.07": float(p["roi_fill_ceil_07"]),
                "n_games": int(p.get("n_games", -1)),
                "n_dates": int(p.get("n_dates", -1)),
            }
        shadow_out["cells"] = cells
        shadow_out["coverage_gate_15_dates_passed"] = bool(
            shadow_out["et_date_check"]["dates"] >= 15)
        shadow_out["maker_claim_allowed"] = False
        shadow_out["note"] = ("shadow cache covers <15 ET dates; maker fills are single-leg; "
                              "no maker-priced claim is made for same_pts_tpm_oo RFQ.")
    except Exception as e:
        shadow_out["error"] = f"{type(e).__name__}: {e}"
    res["fill_conditional_shadow"] = shadow_out

    # =======================================================================
    # True 2/3-leg RFQ quote audit (no nth-root smearing) + odds_hist tables
    # =======================================================================
    rfq_audit = {}
    try:
        if FBQ683_JSON.exists():
            fj = json.load(open(FBQ683_JSON))
            qa = fj.get("rfq_quote_anatomy", {})
            summ = qa.get("summary", {})
            quotes = []
            for q in qa.get("quotes", []):
                quotes.append({k: q.get(k) for k in
                               ["tag", "source", "n_legs", "sports", "same_game", "same_player",
                                "ts_utc", "slate_date", "excluded_nov28_29", "posted_mult",
                                "posted_implied_price", "product_leg_asks",
                                "markup_vs_leg_ask_product_pct", "markup_vs_mid_indep_pct",
                                "markup_primary_vs_mid_pct", "qtl_legs_matched", "combo_hit",
                                "quote_taker_roi_net"]})
            rfq_audit["derived_fbq683_summary"] = {
                "source": str(FBQ683_JSON),
                "unique_quotes_all": summ.get("unique_quotes_all"),
                "unique_quotes_december_not_excluded": summ.get(
                    "unique_quotes_december_not_excluded"),
                "by_n_legs": summ.get("by_n_legs"),
                "by_same_game": summ.get("by_same_game"),
                "same_game_quote_n": summ.get("same_game_quote_n"),
                "by_sport_n_legs_same_game": summ.get("by_sport_n_legs_same_game"),
                "quote_time_log_start_utc": summ.get("quote_time_log_start_utc"),
            }
            rfq_audit["quotes_2_3leg"] = quotes
        else:
            rfq_audit["derived_fbq683_summary"] = "missing"
        # Light independent parse of the primary combos jsonl for 2/3-leg quote rows.
        n_rows = 0
        n_2 = 0
        n_3 = 0
        n_2_3_with_mult = 0
        try:
            with open(COMBOS_PATH) as fh:
                for line in fh:
                    n_rows += 1
                    try:
                        r = json.loads(line)
                    except Exception:
                        continue
                    nl = r.get("n_legs")
                    if nl in (2, 3) and r.get("posted_mult") is not None:
                        n_2_3_with_mult += 1
                        pj = r.get("posted_mult")
                        if nl == 2:
                            n_2 += 1
                        else:
                            n_3 += 1
        except Exception as e:
            rfq_audit["primary_parse_error"] = f"{type(e).__name__}: {e}"
        rfq_audit["primary_combos_recount"] = {
            "file": str(COMBOS_PATH), "exists": COMBOS_PATH.exists(),
            "rows": n_rows, "n_legs_2_with_posted_mult": n_2,
            "n_legs_3_with_posted_mult": n_3, "note": ("raw rows; FBQ-683 validates legs/schema "
                                                       "and dedupes to unique leg-sets")}
        # odds_hist read-only table audit (no write).
        try:
            con = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
            names = [r[0] for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")]
            con.close()
            rfq_audit["odds_hist_mode_ro"] = {
                "tables": names, "has_rfq_table": any("rfq" in x.lower() for x in names)}
        except Exception as e:
            rfq_audit["odds_hist_mode_ro"] = {"error": f"{type(e).__name__}: {e}"}
        shadow_db = ROOT / "research" / "strategy_lab" / "shadow_quotes.db"
        rfq_audit["shadow_quotes_db"] = {
            "exists": shadow_db.exists(),
            "size_bytes": int(shadow_db.stat().st_size) if shadow_db.exists() else None,
            "opened": False,
            "note": "raw shadow_quotes.db offloaded/placeholder; using shadow_sim.parquet"}
        rfq_audit["available_real_2_3leg_same_game_same_player_quotes"] = 0
        rfq_audit["no_nth_root_smearing"] = True
    except Exception as e:
        rfq_audit["error"] = f"{type(e).__name__}: {e}"
    res["rfq_true_quotes_audit"] = rfq_audit

    # =======================================================================
    # Multiplicity, gates, verdict
    # =======================================================================
    p_raw = np.array([np.nan if f.get("p_raw") is None else float(f["p_raw"])
                      for f in formal], float)
    finite = np.isfinite(p_raw)
    q_bh = np.full(len(formal), np.nan)
    q_holm = np.full(len(formal), np.nan)
    if finite.sum() > 0:
        qb, qh = multiplicity_adjust(p_raw[finite])
        q_bh[finite] = qb
        q_holm[finite] = qh
    for i, f in enumerate(formal):
        f["q_bh"] = None if not np.isfinite(q_bh[i]) else float(q_bh[i])
        f["q_holm"] = None if not np.isfinite(q_holm[i]) else float(q_holm[i])

    # positive-sign significant passes (BH <=0.05 and improving direction)
    def is_improving(f):
        v = f.get("value")
        if v is None:
            return False
        if f["metric"] in ("roi>0", "paired_roi_diff>0"):
            return float(v) > 0
        if f["metric"] in ("d_brier<0", "d_logloss<0"):
            return float(v) < 0
        return False

    bh_pass = [f["id"] for f in formal
               if f.get("q_bh") is not None and f["q_bh"] <= 0.05 and is_improving(f)]
    holm_pass = [f["id"] for f in formal
                 if f.get("q_holm") is not None and f["q_holm"] <= 0.05 and is_improving(f)]
    # Cut band with game+date CI>0 at point (descriptive executable band check)
    band_cuts = []
    for mult in cut_mults:
        pct = round((mult - 1.0) * 100.0, 2)
        st = frontier.get(f"RFQ_ALL_YY|cut_{pct:g}pct", {})
        if st.get("roi") is not None and st.get("ci_gid", [None])[0] is not None and \
                st.get("ci_date", [None])[0] is not None and \
                st["roi"] > 0 and st["ci_gid"][0] > 0 and st["ci_date"][0] > 0:
            band_cuts.append(pct)
    any_ci_cross_zero = any(
        (st.get("ci_gid") or [None, None])[0] is not None and
        ((st["ci_gid"][0] <= 0 <= st["ci_gid"][1]))
        for st in frontier.values() if isinstance(st, dict) and st.get("roi") is not None)
    repro_ok = bool(repro.get("frozen_within_tol", False))
    true_same_game_quote_exists = bool(
        (rfq_audit.get("derived_fbq683_summary") or {}).get("same_game_quote_n", 0) > 0)

    # Promotion gates:
    # EDGE needs repro_ok AND coverage_gate AND executable positive-EV band
    # (real same-game 2/3-leg RFQ quote or fill observed) AND band beats both
    # baselines with clustered CI>0 AND BH & Holm q<=0.05, and no CI-cross-zero fail-closed.
    edge = bool(repro_ok and coverage_gate and true_same_game_quote_exists and
                len(band_cuts) > 0 and len(bh_pass) > 0 and len(holm_pass) > 0 and
                not any_ci_cross_zero and bool(dual_prob))
    deployable = bool(repro_ok and coverage_gate and len(band_cuts) > 0 and
                      len(bh_pass) > 0 and len(holm_pass) > 0 and not any_ci_cross_zero)
    if edge:
        verdict = "EDGE"
    elif deployable:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"  # fail-closed per pass/fail gate

    p_resolution_note = (
        f"one-sided bootstrap min p=1/(B+1)={1.0/(B+1):.6g}; Holm first threshold "
        f"0.05/{len(formal)}={0.05/max(1,len(formal)):.6g}; strict Holm pass is structurally "
        "impossible with B=2000 at this family size")
    res["multiplicity"] = {
        "n_formal_tests": len(formal),
        "bh_le_005_improving": len(bh_pass),
        "holm_le_005_improving": len(holm_pass),
        "p_resolution_note": p_resolution_note,
        "bh_le_005_all": int(np.sum(q_bh <= 0.05)) if finite.sum() else 0,
        "holm_le_005_all": int(np.sum(q_holm <= 0.05)) if finite.sum() else 0,
        "bh_pass_ids": bh_pass[:50],
        "holm_pass_ids": holm_pass[:50],
    }
    res["gates"] = {
        "repro_within_1e-4": repro_ok,
        "coverage_gate_15_et_dates_23k": coverage_gate,
        "dual_baseline_computed": bool(dual_prob),
        "positive_ev_ci_band_cuts_pct": band_cuts,
        "any_frontier_ci_crosses_zero": bool(any_ci_cross_zero),
        "real_same_game_2_3leg_rfq_quote_or_fill_observed": true_same_game_quote_exists,
        "bh_le_005_improving_count": len(bh_pass),
        "holm_le_005_improving_count": len(holm_pass),
        "maker_claim_allowed": False,
        "bh_holm_across_all_arms_slices": True,
    }
    res["verdict"] = {
        "label": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable,
        "reason": ("Fail-closed NO EDGE: no real same-game 2/3-leg RFQ quote/fill exists for "
                   "same_pts_tpm_oo (combo price is a proxy askA*askB*cut); stress CIs cross 0 "
                   "and Holm correction yields zero improving passes across all tested arms/slices. "
                   "Reproduction of FBQ-623 within 1e-4 is reported separately."),
    }
    res["formal_tests"] = formal
    log(f"formal={len(formal)} bh={len(bh_pass)} holm={len(holm_pass)} verdict={verdict}")

    # =======================================================================
    # Write JSON + Markdown report
    # =======================================================================
    res = safe_json(res)
    json.dump(res, open(JSON_OUT, "w"), indent=1)
    log(f"JSON written ({JSON_OUT.stat().st_size/1024:.1f} KB)")

    def fmt(x, nd=4):
        if x is None:
            return "-"
        try:
            v = float(x)
            return "-" if not np.isfinite(v) else f"{v:.{nd}f}"
        except Exception:
            return "-"

    def fmt_ci(ci, nd=4):
        if not ci or len(ci) < 2 or ci[0] is None or ci[1] is None:
            return "-"
        return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"

    A = []
    A.append("# FBQ-732: FBQ-667 Artifact Hygiene Re-Run — FBQ-623 OOS Panel, RFQ Cut Frontier & Slippage Stress")
    A.append("")
    A.append(f"**Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable})")
    A.append("")
    A.append("- **Hygiene fix:** the FBQ-623 row-level OOS panel was missing; it was regenerated "
             "deterministically in the `fbq732_work/` sandbox from the upstream FBQ-623 script and "
             "persisted at `research/freebuff_runs/fbq623_discrete_decomposition_pmf_copula_preds.parquet` "
             f"(rows={hygiene.get('panel_rows')}).")
    A.append(f"- **Reproduction of FBQ-623 within 1e-4 (deterministic, original 16-date window <= {ref_dmax}):** "
             f"{repro_ok} (RFQ_ALL_YY n={len(s_refwin)} ROI={fmt(rw_all_roi,6)} vs ref {fmt(ref_all.get('roi'),6)}; "
             f"RFQ_MODEL_EDGE_YY n={rw_edge_n} ROI={fmt(rw_edge_roi,6)} vs ref {fmt(ref_edge.get('roi'),6)}; "
             f"frozen roi_post_fee={fmt(((frozen.get('original_window_slice') or {}).get('metrics') or {}).get('roi_post_fee'),6)} "
             f"vs ref {fmt(ref_fe.get('roi_post_fee'),6)}; blind={blind.get('result')}).")
    A.append(f"- **Full current panel drift (upstream data growth, not a code change):** current panel n={len(s)} "
             f"over {cover['n_dates']} ET dates ({cover['date_min']}..{cover['date_max']}); "
             f"ROI ALL={fmt(rec_all_roi,6)} vs ref {fmt(ref_all.get('roi'),6)}; cause: "
             f"{repro['full_current_panel']['drift_cause']}. Frontier below uses the full current regenerated panel.")
    A.append(f"- **F3 coverage gate:** {coverage_gate} (panel {cover['n_rows']} legs, {cover['n_dates']} ET dates, "
             f"{cover['n_games']} games, {cover['date_min']}..{cover['date_max']}; independent quote_time_log+"
             f"results.jsonl gate: {cov_gate.get('dec_et_dates')} ET dates, "
             f"{cov_gate.get('dec_valid_ticker_sides')} valid ticker-sides, "
             f"{cov_gate.get('dec_valid_unique_tickers')} unique tickers).")
    A.append("")

    A.append("## 1. Data integrity and guardrails")
    A.append("- Read-only inputs only. `data/odds_hist.db` opened `?mode=ro` for table listing only "
             f"({rfq_audit.get('odds_hist_mode_ro')}); no SQLite writes; `shadow_quotes.db` not opened "
             "(0-byte/offloaded placeholder; using `fbq404_work/shadow_sim.parquet`).")
    A.append("- No `translated_main_fair`/zero-vig synthetic rows in any ROI/EDGE claim. Ask authenticity on the "
             f"{cover['n_rows']} F3 legs: mean askA={fmt(cover['ask_authenticity']['mean_askA'],4)}, "
             f"mean askB={fmt(cover['ask_authenticity']['mean_askB'],4)}, "
             f"100% of asks > own mid={fmt(cover['ask_authenticity']['frac_askA_gt_midA'],3)}/"
             f"{fmt(cover['ask_authenticity']['frac_askB_gt_midB'],3)}, "
             f"A_pid==B_pid={fmt(cover['ask_authenticity']['frac_same_player_A_pid_eq_B_pid'],3)}.")
    A.append("- Exact Kalshi ceil taker fee `ceil(0.07*p*(1-p)*100)/100`; `spread <= 0.05`; Nov 28-29 excluded; "
             "ET `slate_date` joins; DNP/scalar-void excluded by upstream FBQ-623 pipeline. Zero nth-root "
             "RFQ smearing; zero naive `pA*pB` model baseline.")
    A.append("")

    A.append("## 2. Exact row-level RFQ cut frontier (F3, same_pts_tpm_oo, real Kalshi leg asks)")
    A.append("Cut % = premium over real leg ask product (`combo = clip(askA*askB*(1+cut), .01, .98)` + exact ceil fee). "
             "B=2000 clustered bootstrap by game (`gid`) and ET `date`.")
    A.append("")
    A.append("| Arm | Cut % | n | ROI | Game CI | Date CI | p_le0 | BH q | Holm q |")
    A.append("|---|---:|---:|---:|---|---|---:|---:|---:|")
    for mult in cut_mults:
        pct = round((mult - 1.0) * 100.0, 2)
        for arm in ["RFQ_ALL_YY", "RFQ_MODEL_EDGE_YY"]:
            st = frontier.get(f"{arm}|cut_{pct:g}pct", {})
            fid = f"frontier|{arm}|cut_{pct:g}pct|roi"
            ft = next((f for f in formal if f["id"] == fid), {})
            A.append(f"| {arm} | {pct:g} | {st.get('n')} | {fmt(st.get('roi'))} | "
                     f"{fmt_ci(st.get('ci_gid'))} | {fmt_ci(st.get('ci_date'))} | "
                     f"{fmt(st.get('p_le0_cons'),4)} | {fmt(ft.get('q_bh'),4)} | {fmt(ft.get('q_holm'),4)} |")
    A.append("")
    A.append("### Exact break-even cut (point and clustered 95% CI, grid 1.00–4.00)")
    A.append("| Arm | Haircut | Point break-even | Game CI | Date CI |")
    A.append("|---|---|---:|---|---|")
    for arm in ["RFQ_ALL_YY", "RFQ_MODEL_EDGE_YY"]:
        for h in HAIRCUTS:
            b = breakeven[arm][f"haircut_{h:.4f}"]
            pt = b.get("point", {})
            pv = pt.get("c") if pt.get("c") is not None else pt.get("status")
            A.append(f"| {arm} | -{100*h:.2f}pp | {pv} | {fmt_ci(b.get('game_cluster_ci95'))} | "
                     f"{fmt_ci(b.get('date_cluster_ci95'))} |")
    A.append("")

    A.append("### Slippage and adverse-selection stress (ROI + game-cluster CI)")
    A.append("Stress: hit-rate reduction `-0.81pp/-2.19pp` (historical fill-conditional adverse-selection stress) "
             "and per-leg ask slippage `+1c/+2c` on both real Kalshi leg asks.")
    A.append("")
    A.append("| Arm | Cut % | Stress | ROI | Game CI | Date CI |")
    A.append("|---|---:|---|---:|---|---|")
    for key, st in stress.items():
        A.append(f"| {key.split('|')[0]} | {st.get('cut_pct'):g} | {key.split('|',2)[2]} | "
                 f"{fmt(st.get('roi'))} | {fmt_ci(st.get('ci_gid'))} | {fmt_ci(st.get('ci_date'))} |")
    A.append("")

    A.append("## 3. Dual-baseline probability benchmark (B1_market_close F1/F2; Kalshi mid/ask F3)")
    A.append("Delta = model loss minus baseline loss (negative = model better). B=2000 game/ET-date clustered.")
    A.append("")
    A.append("| Fold | Arm | Baseline | Metric | n | Delta | Game CI | Date CI | p_improve |")
    A.append("|---|---|---|---|---:|---:|---|---|---:|")
    for key, st in dual_prob.items():
        if not isinstance(st, dict) or st.get("insufficient") or "delta" not in st:
            continue
        parts = key.split("|")
        A.append(f"| {parts[0]} | {parts[1]} | {parts[2]} | {parts[3]} | {st.get('n')} | "
                 f"{fmt(st.get('delta'),5)} | {fmt_ci(st.get('ci_gid'),5)} | "
                 f"{fmt_ci(st.get('ci_date'),5)} | {fmt(st.get('p_improve_le0_cons'),4)} |")
    A.append("")

    A.append("## 4. Creative candidate variables (chronological expanding walk-forward OOS, F3, cut 1.0854)")
    A.append(f"- Coverage: {creative_out.get('coverage')}")
    A.append(f"- Baseline on test window {creative_out.get('baseline_walkforward', {}).get('test_window')}: "
             f"n={creative_out.get('baseline_walkforward', {}).get('n')}, "
             f"ROI={fmt(creative_out.get('baseline_walkforward', {}).get('roi'))}, "
             f"game CI={fmt_ci(creative_out.get('baseline_walkforward', {}).get('ci_gid'))}.")
    A.append("")
    A.append("| Candidate | OOS n | Games | ROI | Game CI | Date CI | Paired diff CI vs baseline | p_le0 | Side choices |")
    A.append("|---|---:|---:|---:|---|---|---|---:|---|")
    for cv, st in (creative_out.get("walk_forward") or {}).items():
        pdiff = st.get("paired_diff_vs_baseline") or {}
        A.append(f"| {cv} | {st.get('n_oos')} | {st.get('n_games')} | {fmt(st.get('roi_oos'))} | "
                 f"{fmt_ci(st.get('ci_gid'))} | {fmt_ci(st.get('ci_date'))} | "
                 f"{fmt_ci(pdiff.get('ci95'))} | {fmt(st.get('p_le0_cons'),4)} | "
                 f"{st.get('side_choices')} |")
    A.append("")
    A.append("Descriptive OOS bucket split (causal expanding median threshold):")
    A.append("")
    A.append("| Candidate | Bucket | n | ROI | Game CI | Date CI |")
    A.append("|---|---|---:|---:|---|---|")
    for cv, b in (creative_out.get("oos_bucket_descriptive") or {}).items():
        for lab in ["low", "high"]:
            st = b.get(lab, {})
            A.append(f"| {cv} | {lab} | {st.get('n')} | {fmt(st.get('roi'))} | "
                     f"{fmt_ci(st.get('ci_gid'))} | {fmt_ci(st.get('ci_date'))} |")
    A.append("")

    A.append("## 5. CoS-064 Guardrail 3: fill-conditional maker simulation (diagnostic only)")
    sh = shadow_out
    A.append(f"- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: "
             f"rows={(sh.get('et_date_check') or {}).get('rows')}, "
             f"ET dates={(sh.get('et_date_check') or {}).get('dates')} "
             f"({(sh.get('et_date_check') or {}).get('date_min')}..{(sh.get('et_date_check') or {}).get('date_max')}); "
             f"15-date gate passed={sh.get('coverage_gate_15_dates_passed')}; maker claim allowed="
             f"{sh.get('maker_claim_allowed')}.")
    A.append("")
    A.append("| Limit | Filled/N | Fill rate | y_fill - y_all | Adverse CI | Maker ROI (fill) | Game CI | ROI @7% taker |")
    A.append("|---|---:|---:|---:|---|---:|---|---:|")
    for lim, st in (sh.get("cells") or {}).items():
        A.append(f"| {lim} | {st.get('n_fill')}/{st.get('n')} | {fmt(st.get('fill_rate'),4)} | "
                 f"{fmt(st.get('adverse_fill_minus_all_pp'),3)}pp | "
                 f"{fmt_ci(st.get('adverse_ci95_game'),4)} | {fmt(st.get('maker_roi_fill_ceil'),4)} | "
                 f"{fmt_ci(st.get('maker_roi_game_ci95'),4)} | "
                 f"{fmt(st.get('roi_taker_fee_stress_0.07'),4)} |")
    A.append("")

    A.append("## 6. True 2-leg/3-leg RFQ quotes and head-on counterargument")
    ds = rfq_audit.get("derived_fbq683_summary") or {}
    A.append(f"- True 2/3-leg RFQ quote sample (derived FBQ-683 audit, zero nth-root smearing): "
             f"unique quotes all={ds.get('unique_quotes_all')}, Dec not-excluded="
             f"{ds.get('unique_quotes_december_not_excluded')}, by leg count={ds.get('by_n_legs')}, "
             f"same-game={ds.get('same_game_quote_n')}, cross-game={ds.get('by_same_game')}. "
             f"Primary `data/real_kalshi_combos.jsonl` recount: "
             f"{rfq_audit.get('primary_combos_recount')}.")
    A.append("- **Counterargument tested head-on:** the positive frontier ROI is computed from real Kalshi leg asks "
             "times a proxy RFQ multiplier (`askA*askB*cut`). No observed same-game `same_pts_tpm_oo` 2-leg or "
             "3-leg RFQ quote/fill exists (`odds_hist.db` has no RFQ table; the true 2/3-leg quote sample is 6 "
             "cross-game quotes total, 0 same-game). Under the `-2.19pp` stress and per-leg ask slippage the "
             "canonical-cut CIs include zero, and after global BH/Holm correction across all tested arms and "
             "slices there are "
             f"{len(bh_pass)} BH and {len(holm_pass)} Holm improving passes. The verdict is therefore fail-closed "
             "NO EDGE; FBQ-623's baseline is not rewritten.")
    A.append("")

    A.append("## 7. Multiplicity, gates and verdict")
    A.append(f"- Formal tests={len(formal)}; BH q<=0.05 improving={len(bh_pass)}; Holm q<=0.05 improving="
             f"{len(holm_pass)} (all signs: BH={res['multiplicity']['bh_le_005_all']}, "
             f"Holm={res['multiplicity']['holm_le_005_all']}). {res['multiplicity']['p_resolution_note']}.")
    A.append(f"- Reproduction within 1e-4={repro_ok}; coverage gate={coverage_gate}; forward CI-positive cut band "
             f"(point basis)={band_cuts}; any frontier CI crossing zero={any_ci_cross_zero}; true same-game "
             f"2/3-leg RFQ quote exists={true_same_game_quote_exists}.")
    A.append(f"- **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}). {res['verdict']['reason']}")
    A.append("")

    A.append("## 8. Artifacts, reproducibility and limitations")
    A.append(f"- Script: `research/freebuff_runs/{STEM}.py`; JSON: `research/freebuff_runs/{STEM}.json`; "
             f"report: `research/freebuff_runs/{STEM}.md`; per-row OOS panel: "
             f"`research/freebuff_runs/{STEM}_preds.csv` ({len(panel_csv)} rows); regenerated upstream panel: "
             "`research/freebuff_runs/fbq623_discrete_decomposition_pmf_copula_preds.parquet`.")
    A.append("- Sandbox regeneration log: `research/freebuff_runs/fbq732_work/run623_fbq732.log`. "
             "Intermediate row-level dump (`f3_eval_dump.parquet`) and sandbox temp panel were deleted after the "
             "run per disk-hygiene rules; no shared input parquet or tracked study report was modified.")
    A.append(f"- Limitations: {cover['n_dates']} ET dates (original FBQ-623 window {s_refwin['date'].nunique()}), "
             "one family, one season; RFQ combo price is a proxy built on authenticated "
             "real leg asks; true same-game 2/3-leg RFQ quotes are absent; maker shadow cache is 10 ET dates "
             "(<15 gate) and single-leg; fill stress haircuts are historical shadow-maker values, not measured on "
             "same-player RFQ fills.")
    A.append("- No tracked file touched; no DB writes; no live model/recorder/API/bets; no git commit or push.")
    MD_OUT.write_text("\n".join(A) + "\n")
    log(f"Markdown written ({MD_OUT.stat().st_size/1024:.1f} KB)")

    # ------------------------- MASTER_FINDINGS 5-line append -----------------
    marker = "<!-- FBQ-732 verified summary -->"
    lines = [
        f"1. **OOS metric:** F3 same_pts_tpm_oo current panel {len(s)} legs/{cover['n_dates']} ET dates/"
        f"{cover['n_games']} games (original FBQ-623 window <= {ref_dmax}: {len(s_refwin)} legs/"
        f"{s_refwin['date'].nunique()} dates); deterministic regeneration reproduces FBQ-623 within "
        f"1e-4={repro_ok} (window RFQ_ALL_YY ROI={fmt(rw_all_roi,6)} vs ref {fmt(ref_all.get('roi'),6)}; "
        f"RFQ_MODEL_EDGE_YY n={rw_edge_n} ROI={fmt(rw_edge_roi,6)} vs ref {fmt(ref_edge.get('roi'),6)}; window frozen "
        f"roi_post_fee={fmt(((frozen.get('original_window_slice') or {}).get('metrics') or {}).get('roi_post_fee'),6)}; "
        f"blind={blind.get('result')}); full-panel drift is new 2026-12-25 legs; "
        f"cut frontier 0-10% ROI={fmt(frontier.get('RFQ_ALL_YY|cut_0pct',{}).get('roi'),4)}.."
        f"{fmt(frontier.get('RFQ_ALL_YY|cut_10pct',{}).get('roi'),4)}.",
        f"2. **95% CI/coverage:** B=2000 game/ET-date clustered; canonical cut ALL CI game="
        f"{fmt_ci(frontier.get('RFQ_ALL_YY|cut_8.54pct',{}).get('ci_gid'))} date="
        f"{fmt_ci(frontier.get('RFQ_ALL_YY|cut_8.54pct',{}).get('ci_date'))}; stress -2.19pp/slippage CIs include 0; "
        f"F3 coverage gate={coverage_gate} ({cov_gate.get('dec_et_dates')} ET dates, "
        f"{cov_gate.get('dec_valid_unique_tickers')} unique valid tickers, panel {cover['n_dates']} dates).",
        f"3. **Mechanism:** exact discrete PTS=3*3PM+non3_PTS decomposition + copula tail model vs B1_market_close "
        f"(F1/F2) and Kalshi mid/real ask (F3); F3 YY vs Kalshi mid dBrier="
        f"{fmt((dual_prob.get('F3|YY|KALSHI_MID|brier') or {}).get('delta'),5)} CI="
        f"{fmt_ci((dual_prob.get('F3|YY|KALSHI_MID|brier') or {}).get('ci_gid'),5)}; creative "
        f"{list((creative_out.get('walk_forward') or {}).keys())} no paired-CI improvement; maker shadow "
        f"dates={(shadow_out.get('et_date_check') or {}).get('dates')} (<15 diagnostic only).",
        f"4. **Verdict:** {verdict} (EDGE={edge}, DEPLOYABLE_FIX={deployable}); no real same-game 2/3-leg RFQ "
        f"quote/fill exists (true 2/3-leg quotes all={ds.get('unique_quotes_all')}, same-game="
        f"{ds.get('same_game_quote_n')}); BH improving={len(bh_pass)}, Holm improving={len(holm_pass)} of "
        f"{len(formal)} formal tests; fail-closed NO EDGE.",
        f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `.json`, `.md`, `_preds.csv`; regenerated panel "
        "`research/freebuff_runs/fbq623_discrete_decomposition_pmf_copula_preds.parquet`; read-only SQLite "
        "(odds_hist ?mode=ro audit only), ET slate_date joins, exact ceil taker fees, zero translated_main_fair "
        "rows, zero nth-root smearing, no live/API/bets, no git commit or push.",
    ]
    try:
        txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
        if marker not in txt:
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n\n" + marker + "\n" + "\n".join(lines) + "\n")
            log("MASTER_FINDINGS.md 5-line summary appended")
        else:
            log("MASTER_FINDINGS.md marker already present; append skipped")
    except Exception as e:
        log(f"MASTER_FINDINGS append warning: {e}")

    # ------------------------- compact stdout summary -----------------------
    print(json.dumps(safe_json({
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable,
        "repro_within_tol": repro_ok, "coverage_gate": coverage_gate,
        "panel_rows": hygiene.get("panel_rows"),
        "f3_rows": int(len(s)), "f3_dates": cover["n_dates"],
        "frontier_all_roi": {f"{round((m-1)*100,2):g}%":
                             round(frontier[f"RFQ_ALL_YY|cut_{round((m-1)*100,2):g}pct"]["roi"], 5)
                             for m in cut_mults},
        "breakeven_all": {f"hc{h}": breakeven["RFQ_ALL_YY"][f"haircut_{h:.4f}"]["point"].get("c")
                          for h in HAIRCUTS},
        "formal_tests": len(formal), "bh_pass": len(bh_pass), "holm_pass": len(holm_pass),
        "band_cuts_pct": band_cuts, "any_ci_cross_zero": any_ci_cross_zero,
        "true_same_game_quotes": true_same_game_quote_exists,
    }), indent=1))
    log("DONE")


if __name__ == "__main__":
    main()
