#!/usr/bin/env python3
"""00_FBQ-DREAM-20261229-C1-minutes-vol-of-vol: Volatility-of-volatility on player minutes.

Read-only on all shared inputs. Writes only dream_c1_minutes-vol-of-vol* artifacts inside
research/freebuff_runs/. Runs frozen_evaluator.py and blind_recompute.py on the pre-registered
taker cells, then removes prediction CSV dumps per disk-hygiene rules.
"""
import importlib.util
import json
import math
import os
import subprocess
import sys

import numpy as np
import pandas as pd
from scipy import stats

ROOT = "/workspace/master-betting"
FB = os.path.join(ROOT, "research/freebuff_runs")
WORK = os.path.join(FB, "dream_c1_minutes-vol-of-vol_work")
STUDY = "dream_c1_minutes-vol-of-vol"
STUDY_ID = "DREAM-C1-MINUTES-VOL-OF-VOL"
STUDY_LABEL = "00_FBQ-DREAM-20261229-C1-minutes-vol-of-vol"
RESULTS_JSON = os.path.join(FB, STUDY + "_results.json")
PREDS_CSV = os.path.join(FB, STUDY + "_preds.csv")
PREREG_JSON = os.path.join(FB, STUDY + "_prereg.json")
BOX_PATH = os.path.join(ROOT, "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet")
PANEL_PATH = os.path.join(FB, "_fbq711_work/f3_panel.parquet")
RESULTS_JSONL = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
SHADOW_PATH = os.path.join(FB, "fbq404_work/shadow_sim.parquet")
MANIFEST_PATH = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/manifest.jsonl")
FROZEN_EVAL = os.path.join(FB, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(FB, "fbq667_work/blind_recompute.py")
MAKER_SIM_PATH = os.path.join(FB, "fbq667_work/maker_fill_simulator.py")
SEED = 20261229
B_BOOT = 2000
FIT_END = "2026-12-02"
TEST_MIN = "2026-12-03"
TEST_MAX = "2026-12-26"
MIN_PRIOR = 5
STAT_MAP = {"prop_points": "pts", "prop_rebounds": "reb", "prop_assists": "ast", "prop_threes": "tpm"}


def load_maker_sim():
    spec = importlib.util.spec_from_file_location("maker_fill_simulator", MAKER_SIM_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def cluster_t_p(clusters, vals):
    d = pd.DataFrame({"cl": np.asarray(clusters), "v": np.asarray(vals, float)})
    d = d[np.isfinite(d["v"])]
    G = d["cl"].nunique()
    if G < 2 or len(d) < 3:
        return None, None, int(G)
    means = d.groupby("cl")["v"].mean()
    se = means.std(ddof=1) / math.sqrt(G)
    if se == 0 or not np.isfinite(se):
        return None, None, int(G)
    t = float(means.mean() / se)
    p = float(2 * stats.t.sf(abs(t), df=G - 1))
    return p, t, int(G)


def date_boot_roi(dates, pnl, cost, B=B_BOOT, seed=SEED):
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


def manifest_coverage():
    files = 0
    rows = 0
    with open(MANIFEST_PATH) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            files += 1
            rows += int(r.get("rows") or 0)
    return files, rows


def build_history(box):
    b = box.copy()
    b["date"] = pd.to_datetime(b["date"]).dt.strftime("%Y-%m-%d")
    b["player_s"] = b["player"].astype(str).str.strip()
    for c in ["minutes", "pts", "reb", "ast", "tpm"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    b = b.sort_values(["player_s", "date"]).reset_index(drop=True)
    g = b.groupby("player_s", sort=False)
    for c in ["minutes", "pts", "reb", "ast", "tpm"]:
        b[c + "_mean20"] = g[c].transform(lambda s: s.rolling(20, min_periods=1).mean())
        b[c + "_std20"] = g[c].transform(lambda s: s.rolling(20, min_periods=2).std())
    b["n_prior_incl"] = g.cumcount() + 1
    return b


def main():
    os.makedirs(WORK, exist_ok=True)
    pytest_ = None  # placeholder
    results_map = load_results()
    manifest_files, manifest_rows = manifest_coverage()

    # ---------- box-score prior features ----------
    box_raw = pd.read_parquet(BOX_PATH)
    box = build_history(box_raw)
    # fit-window median threshold over players with >=4 games through 2026-12-02
    fit_rows = box[box["date"] <= FIT_END]
    fit_last = fit_rows.groupby("player_s").agg(
        count=("minutes", "size"), std=("minutes_std20", "last"))
    fit_last = fit_last[(fit_last["count"] >= 4) & np.isfinite(fit_last["std"])]
    fit_rows_players = int(len(fit_last))
    threshold = float(fit_last["std"].median())
    hist_table = box[["player_s", "date", "n_prior_incl"] +
                     [c + suf for c in ["minutes", "pts", "reb", "ast", "tpm"]
                      for suf in ("_mean20", "_std20")]].copy()
    hist_table["date_dt"] = pd.to_datetime(hist_table["date"])
    hist_table = hist_table.drop_duplicates(["player_s", "date_dt"], keep="last")
    hist_table = hist_table.sort_values("date_dt")

    # ---------- real-ask panel (ET slate_date) ----------
    panel = pd.read_parquet(PANEL_PATH)
    panel = panel[panel["sport"] == "NBA"].copy()
    panel["player_s"] = panel["player"].astype(str).str.strip()
    gst = pd.to_datetime(panel["gsu"], utc=True, errors="coerce")
    panel["slate_date_et"] = gst.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    et_match_rate = float((panel["slate_date_et"] == panel["date"].astype(str)).mean())
    panel["slate_date"] = panel["slate_date_et"]
    panel = panel[(panel["slate_date"] >= TEST_MIN) & (panel["slate_date"] <= TEST_MAX)].copy()
    panel_nba_rows = int(len(panel))
    panel_nba_tickers = int(panel["ticker"].nunique())
    panel_nba_dates = int(panel["slate_date"].nunique())
    panel_nba_date_min = str(panel["slate_date"].min())
    panel_nba_date_max = str(panel["slate_date"].max())

    # all-sport f3 panel coverage
    panel_all = pd.read_parquet(PANEL_PATH, columns=["sport", "date", "side", "ticker", "gsu"])
    gst_all = pd.to_datetime(panel_all["gsu"], utc=True, errors="coerce")
    et_all = gst_all.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    panel_all_rows = int(len(panel_all))
    panel_all_dates = int(et_all.nunique())
    panel_all_date_min = str(et_all.min())
    panel_all_date_max = str(et_all.max())

    # ---------- wide ticker table (one row per ticker side pair) ----------
    yes = panel[panel["side"] == "yes"].copy()
    no = panel[panel["side"] == "no"].copy()
    yes_cols = ["ticker", "player_s", "slate_date", "market_type", "line", "ask", "bid", "hit",
                "game_key", "mt", "snapshot_ts_utc"]
    y = yes[yes_cols].rename(columns={"ask": "yes_ask", "bid": "yes_bid", "hit": "hit_yes"})
    n = no[["ticker", "ask", "bid", "hit"]].rename(
        columns={"ask": "no_ask", "bid": "no_bid", "hit": "hit_no"})
    y = y.drop_duplicates("ticker", keep="last")
    n = n.drop_duplicates("ticker", keep="last")
    tick = y.merge(n, on="ticker", how="left")
    tick = tick[tick["market_type"].isin(STAT_MAP.keys())].copy()
    tick["date_dt"] = pd.to_datetime(tick["slate_date"])
    tick = tick.sort_values("date_dt")
    tick = pd.merge_asof(
        tick,
        hist_table.drop(columns=["date"]),
        on="date_dt", by="player_s", allow_exact_matches=False, direction="backward")
    n_before_hist_filter = int(len(tick))
    tick = tick[tick["n_prior_incl"].notna() & (tick["n_prior_incl"] >= MIN_PRIOR)].copy()
    tick["n_prior"] = tick["n_prior_incl"].astype(int)

    # stat mean/std for the market's stat
    mu_s = np.empty(len(tick), float)
    sd_s = np.empty(len(tick), float)
    for mt, st in STAT_MAP.items():
        m = (tick["market_type"] == mt).to_numpy()
        if m.any():
            mu_s[m] = tick.loc[m, st + "_mean20"].to_numpy(float)
            sd_s[m] = tick.loc[m, st + "_std20"].to_numpy(float)
    tick["mu_stat"] = mu_s
    tick["sd_stat"] = sd_s
    tick["z"] = (pd.to_numeric(tick["line"], errors="coerce") - tick["mu_stat"]) / np.maximum(sd_s, 0.5)
    tick["minutes_std20"] = tick["minutes_std20"].astype(float)
    tick["high_vol"] = tick["minutes_std20"] >= threshold
    tick["tail_side"] = np.where(tick["z"] > 0, "yes", "no")
    tick["tail_ask"] = np.where(tick["z"] > 0, tick["yes_ask"], tick["no_ask"])
    tick["tail_bid"] = np.where(tick["z"] > 0, tick["yes_bid"], tick["no_bid"])
    tick["tail_hit"] = np.where(tick["z"] > 0, tick["hit_yes"], tick["hit_no"])
    tick = tick[np.isfinite(tick["z"]) & np.isfinite(tick["tail_ask"]) &
                (tick["tail_ask"] > 0) & (tick["tail_ask"] < 1) &
                tick["tail_hit"].notna()].copy()
    tick["tail_hit"] = tick["tail_hit"].astype(int)
    tick["gid"] = tick["game_key"].astype(str)
    tick = tick.reset_index(drop=True)

    # verify outcomes against results.jsonl
    tick["res"] = tick["ticker"].map(results_map)
    tick["res_hit"] = (tick["res"] == tick["tail_side"]).astype(int)
    res_match_rate = float((tick["res_hit"] == tick["tail_hit"]).mean())
    res_missing = int(tick["res"].isna().sum())
    n_joined_tickers = int(len(tick))
    joined_dates = int(tick["slate_date"].nunique())

    # ---------- empirical prior-window p_model (Jeffreys smoothed) ----------
    player_arrays = {}
    for p, g in box.groupby("player_s", sort=False):
        player_arrays[p] = {
            "dates": g["date"].to_numpy(),
            "pts": g["pts"].to_numpy(float),
            "reb": g["reb"].to_numpy(float),
            "ast": g["ast"].to_numpy(float),
            "tpm": g["tpm"].to_numpy(float),
        }
    p_model = np.full(len(tick), np.nan, float)
    for (pl, dt, mt), idx in tick.groupby(
            ["player_s", "slate_date", "market_type"], sort=False).groups.items():
        arr = player_arrays.get(pl)
        if arr is None:
            continue
        k = int(np.searchsorted(arr["dates"], dt, side="left"))
        lo = max(0, k - 20)
        vals = arr[STAT_MAP[mt]][lo:k]
        nv = len(vals)
        if nv == 0:
            continue
        idx = np.asarray(list(idx))
        lines = pd.to_numeric(tick.loc[idx, "line"], errors="coerce").to_numpy(float)
        over = tick.loc[idx, "z"].to_numpy(float) > 0
        wins = np.zeros(len(idx), float)
        if over.any():
            wins[over] = (vals[None, :] > lines[over, None]).sum(axis=1)
        if (~over).any():
            wins[~over] = (vals[None, :] < lines[~over, None]).sum(axis=1)
        p_model[idx] = (wins + 0.5) / (nv + 1.0)
    tick["p_model"] = p_model
    tick = tick[np.isfinite(tick["p_model"])].copy().reset_index(drop=True)
    n_used_tickers = int(len(tick))
    n_used_dates = int(tick["slate_date"].nunique())

    # ---------- taker cells ----------
    z1 = tick["z"].abs() >= 1.0
    z15 = tick["z"].abs() >= 1.5
    hi = tick["high_vol"].to_numpy(bool)
    lo = ~hi
    mtype = tick["market_type"].to_numpy()

    t_defs = [
        ("T1", "high_vol |z|>=1.0 all", hi & z1.to_numpy()),
        ("T2", "low_vol |z|>=1.0 all", lo & z1.to_numpy()),
        ("T3", "high_vol |z|>=1.5 all", hi & z15.to_numpy()),
        ("T4", "low_vol |z|>=1.5 all", lo & z15.to_numpy()),
        ("T5", "high_vol |z|>=1.0 prop_points", hi & z1.to_numpy() & (mtype == "prop_points")),
        ("T6", "high_vol |z|>=1.0 prop_rebounds", hi & z1.to_numpy() & (mtype == "prop_rebounds")),
        ("T7", "high_vol |z|>=1.0 prop_assists", hi & z1.to_numpy() & (mtype == "prop_assists")),
        ("T8", "high_vol |z|>=1.0 prop_threes", hi & z1.to_numpy() & (mtype == "prop_threes")),
    ]
    t_cells = []
    t_pred_frames = {}
    for cid, lab, mask in t_defs:
        d = tick[mask].copy()
        n = int(len(d))
        if n == 0:
            t_cells.append(dict(cell=cid, label=lab, n=0, note="no rows"))
            continue
        ask = d["tail_ask"].to_numpy(float)
        hit = d["tail_hit"].to_numpy(float)
        fee = taker_fee(ask)
        pnl = hit - ask - fee
        cost = ask + fee
        p_pnl, t_pnl, g_pnl = cluster_t_p(d["slate_date"], pnl)
        p_rma, t_rma, g_rma = cluster_t_p(d["slate_date"], hit - ask)
        p_gid, t_gid, _ = cluster_t_p(d["gid"], pnl)
        ci_date, p_le0 = date_boot_roi(d["slate_date"], pnl, cost, B=B_BOOT, seed=SEED)
        ev = float(np.mean(pnl))
        ev_pre = float(np.mean(hit - ask))
        roi = float(np.sum(pnl) / np.sum(cost))
        roi_pre = float(np.sum(hit - ask) / np.sum(ask))
        cell = dict(
            cell=cid, label=lab, n=n,
            n_tickers=int(d["ticker"].nunique()),
            n_games=int(d["gid"].nunique()),
            n_dates=int(d["slate_date"].nunique()),
            date_min=str(d["slate_date"].min()),
            date_max=str(d["slate_date"].max()),
            hit_rate=float(np.mean(hit)),
            mean_ask=float(np.mean(ask)),
            median_ask=float(np.median(ask)),
            mean_p_model=float(np.mean(d["p_model"])),
            mean_fee=float(np.mean(fee)),
            ev_per_contract=ev,
            ev_per_contract_pre_fee=ev_pre,
            roi_on_capital_post_fee=roi,
            roi_on_capital_pre_fee=roi_pre,
            realized_minus_ask=float(np.mean(hit - ask)),
            date_cluster_t_pnl=t_pnl,
            date_cluster_p_pnl=p_pnl,
            date_cluster_n_dates=g_pnl,
            date_cluster_t_realized_minus_ask=t_rma,
            date_cluster_p_realized_minus_ask=p_rma,
            gid_cluster_t_pnl=t_gid,
            gid_cluster_p_pnl=p_gid,
            roi_date_boot95=ci_date,
            p_roi_le0_date_boot=p_le0,
        )
        t_cells.append(cell)
        t_pred_frames[cid] = pd.DataFrame({
            "variant": cid, "ticker": d["ticker"].to_numpy(),
            "gid": d["gid"].to_numpy(), "date": d["slate_date"].to_numpy(),
            "outcome": d["tail_hit"].to_numpy(int),
            "p_market": ask, "p_model": d["p_model"].to_numpy(float),
            "side": d["tail_side"].to_numpy(), "market_type": d["market_type"].to_numpy(),
            "line": d["line"].to_numpy(float), "player": d["player_s"].to_numpy(),
            "ask": ask, "bid": d["tail_bid"].to_numpy(float), "fee": fee, "pnl": pnl,
            "z": d["z"].to_numpy(float), "high_vol": d["high_vol"].to_numpy(bool),
            "n_prior": d["n_prior"].to_numpy(int),
            "minutes_std20": d["minutes_std20"].to_numpy(float),
        })

    # ---------- maker cells on shadow_sim (CoS-064 guardrail 3) ----------
    mfs = load_maker_sim()
    shadow = pd.read_parquet(SHADOW_PATH)
    shadow = shadow[shadow["sport"] == "NBA"].copy()
    shadow_tickers = int(shadow["ticker"].nunique())
    shadow_rows = int(len(shadow))
    shadow_dates = int(shadow["slate_date"].nunique())
    jcols = ["ticker", "tail_side", "z", "high_vol", "p_model", "market_type", "minutes_std20",
             "n_prior", "slate_date"]
    shj = shadow.merge(tick[jcols], left_on=["ticker", "side"],
                       right_on=["ticker", "tail_side"], how="inner",
                       suffixes=("", "_tick"))
    # keep shadow's own slate_date, verify equality
    shj["slate_date"] = shj["slate_date"].astype(str)
    if "slate_date_tick" in shj.columns:
        shj = shj[shj["slate_date"] == shj["slate_date_tick"].astype(str)].copy()
    shj["gid"] = shj["gid"].astype(str)
    shj["hit"] = shj["hit"].astype(int)
    shj["model_p"] = shj["p_model"].astype(float)
    tmp_shadow = os.path.join(WORK, "shadow_joined.parquet")
    keep_cols = ["ticker", "side", "gid", "slate_date", "series", "sport", "minutes_to_tip",
                 "bid", "ask", "spread", "hit", "model_p", "min_side_ask_pretip",
                 "z", "high_vol", "market_type", "minutes_std20", "n_prior"]
    shj[keep_cols].to_parquet(tmp_shadow, index=False)
    sh = mfs.standardize_shadow_cache(tmp_shadow)
    shadow_matched = int(len(sh))
    shadow_matched_tickers = int(sh["ticker"].nunique())
    shadow_matched_dates = int(sh["slate_date"].nunique())
    m_shadow = sh["z"].abs() >= 1.0
    m_shadow15 = sh["z"].abs() >= 1.5
    sh_hi = sh["high_vol"].to_numpy(bool)
    sh_lo = ~sh_hi
    m_defs = [
        ("M0_ref", "baseline_all_matched_tail_shadow", np.ones(len(sh), bool), "bid"),
        ("M1", "high_vol |z|>=1.0 all (L=bid)", sh_hi & m_shadow.to_numpy(), "bid"),
        ("M2", "high_vol |z|>=1.5 all (L=bid)", sh_hi & m_shadow15.to_numpy(), "bid"),
        ("M3", "low_vol |z|>=1.0 all (L=bid)", sh_lo & m_shadow.to_numpy(), "bid"),
        ("M4", "high_vol |z|>=1.0 all (L=bid+1c)", sh_hi & m_shadow.to_numpy(), "1c"),
    ]
    m_cells = []
    for cid, lab, mask, lim in m_defs:
        d = sh[mask].copy()
        n = int(len(d))
        if n == 0:
            m_cells.append(dict(cell=cid, label=lab, n=0, note="no shadow rows"))
            continue
        if lim == "bid":
            main = mfs.cell_stats(d, "L_bid", "fill_bid", B=1000, seed=SEED, include_date=True)
            sens = mfs.cell_stats(d, "L_1c", "fill_1c", B=1000, seed=SEED + 7, include_date=True)
            main_col, main_fill, sens_col, sens_fill = "L_bid", "fill_bid", "L_1c", "fill_1c"
        else:
            main = mfs.cell_stats(d, "L_1c", "fill_1c", B=1000, seed=SEED, include_date=True)
            sens = mfs.cell_stats(d, "L_bid", "fill_bid", B=1000, seed=SEED + 7, include_date=True)
            main_col, main_fill, sens_col, sens_fill = "L_1c", "fill_1c", "L_bid", "fill_bid"
        pt = main["point"]
        ci_d = main.get("ci_date", {})
        ci_g = main.get("ci_gid", {})
        m_cells.append(dict(
            cell=cid, label=lab, n=n,
            limit_style=main_col,
            n_tickers=int(d["ticker"].nunique()),
            n_dates=int(d["slate_date"].nunique()),
            n_filled=int(pt["n_fill"]),
            fill_rate=pt["fill_rate"],
            fill_rate_ci_date=ci_d.get("fill_rate"),
            y_all=pt["y_all"],
            y_given_fill=pt["y_fill"],
            y_fill_ci_date=ci_d.get("y_fill"),
            adverse_selection_vs_all=pt["adverse_vs_all"],
            adverse_ci_date=ci_d.get("adverse_vs_all"),
            realized_hit_minus_ask=pt["realized_minus_ask"],
            maker_fee_rate=0.0175,
            ev_fill_floor_vs_L=pt["roi_fill_ceil"] if pt["roi_fill_ceil"] is not None else None,
            roi_fill_ci_date=ci_d.get("roi_fill_ceil"),
            roi_fill_ci_gid=ci_g.get("roi_fill_ceil"),
            p_roi_fill_le0_date_boot=ci_d.get("p_roi_fill_pos"),
            sensitivity_other_limit=dict(
                limit=sens_col,
                n_filled=int(sens["point"]["n_fill"]),
                fill_rate=sens["point"]["fill_rate"],
                y_given_fill=sens["point"]["y_fill"],
                adverse_selection_vs_all=sens["point"]["adverse_vs_all"],
                ev_fill_floor_vs_L=sens["point"]["roi_fill_ceil"],
                roi_fill_ci_date=sens.get("ci_date", {}).get("roi_fill_ceil"),
                p_roi_fill_le0_date_boot=sens.get("ci_date", {}).get("p_roi_fill_pos"),
            ),
        ))
    try:
        os.remove(tmp_shadow)
    except OSError:
        pass

    # ---------- multiplicity across 12 pre-registered cells ----------
    pvals = []
    cell_ids = []
    for c in t_cells:
        cell_ids.append(c["cell"])
        pvals.append(c.get("date_cluster_p_pnl"))
    for c in m_cells:
        if c["cell"] == "M0_ref":
            continue
        cell_ids.append(c["cell"])
        pvals.append(c.get("p_roi_fill_le0_date_boot"))
    pv = np.array([np.nan if p is None else p for p in pvals], float)
    q_all = mfs.bh_adjust(pv)
    fam = {"T": [i for i, c in enumerate(cell_ids) if c.startswith("T")],
           "M": [i for i, c in enumerate(cell_ids) if c.startswith("M")]}
    q_fam = {}
    for k, idxs in fam.items():
        qf = mfs.bh_adjust(pv[idxs])
        for j, i in enumerate(idxs):
            q_fam[cell_ids[i]] = float(qf[j]) if np.isfinite(qf[j]) else None
    multi = {"cells": [], "family_BH_q": q_fam}
    for i, cid in enumerate(cell_ids):
        multi["cells"].append(dict(
            cell=cid,
            p_raw=float(pv[i]) if np.isfinite(pv[i]) else None,
            bh_q_all_12=float(q_all[i]) if np.isfinite(q_all[i]) else None,
            bh_q_family=q_fam.get(cid),
        ))
    q_by = {x["cell"]: x for x in multi["cells"]}
    for c in t_cells + m_cells:
        if c["cell"] in q_by:
            c["bh_q_all_12"] = q_by[c["cell"]]["bh_q_all_12"]
            c["bh_q_family"] = q_by[c["cell"]]["bh_q_family"]

    # ---------- gate evaluation ----------
    t_pass = [c for c in t_cells
              if c.get("n", 0) >= 50 and c.get("date_cluster_t_pnl") is not None
              and c["date_cluster_t_pnl"] >= 3.0
              and c.get("bh_q_all_12") is not None and c["bh_q_all_12"] <= 0.05
              and c.get("ev_per_contract", -1) > 0 and c.get("roi_on_capital_post_fee", -1) > 0]
    m_pass = [c for c in m_cells if c["cell"] != "M0_ref"
              and c.get("n", 0) >= 50
              and c.get("ev_fill_floor_vs_L") is not None and c["ev_fill_floor_vs_L"] > 0
              and c.get("p_roi_fill_le0_date_boot") is not None
              and c["p_roi_fill_le0_date_boot"] <= 0.05
              and c.get("bh_q_all_12") is not None and c["bh_q_all_12"] <= 0.05]
    high_vol_ids = ["T1", "T3", "T5", "T6", "T7", "T8"]
    high_vol_cells = [c for c in t_cells if c["cell"] in high_vol_ids]
    high_vol_signal_cells = [c for c in high_vol_cells
                             if c.get("n", 0) >= 50 and c.get("date_cluster_t_pnl") is not None
                             and c["date_cluster_t_pnl"] >= 2.5]
    high_vol_signal = bool(high_vol_signal_cells)
    m_primary = [c for c in m_cells if c["cell"] in ("M1", "M2", "M3", "M4") and c.get("n", 0) >= 50]
    fill_ev_positive = any((c.get("ev_fill_floor_vs_L") or -1) > 0 and
                           (c.get("p_roi_fill_le0_date_boot") or 1) < 0.5 for c in m_primary)
    if t_pass or m_pass:
        verdict_label = "EDGE"
        edge = True
    else:
        edge = False
        verdict_label = "KILL" if not high_vol_signal else "NO EDGE / INCONCLUSIVE"
    kill_reasons = []
    if not high_vol_signal:
        kill_reasons.append("high-vol bucket did not beat price by date-clustered t >= 2.5 after fee")
    if m_primary and not fill_ev_positive:
        kill_reasons.append("fill-conditional maker EV <= 0 after exact maker fee and adverse-selection sim in every maker cell with n>=50")
    verdict = dict(
        label=verdict_label, EDGE=edge,
        edge_pass_cells=[c["cell"] for c in (t_pass + m_pass)],
        high_vol_post_fee_t_ge_2_5=high_vol_signal,
        high_vol_signal_cells=[c["cell"] for c in high_vol_signal_cells],
        fill_conditional_ev_positive_in_n50_cells=bool(fill_ev_positive),
        kill_reasons=kill_reasons,
    )

    # ---------- assemble results (frozen outputs attached after eval) ----------
    coverage = dict(
        quote_time_log_manifest_files=int(manifest_files),
        quote_time_log_manifest_rows=int(manifest_rows),
        f3_panel_all_rows=int(panel_all_rows),
        f3_panel_all_et_dates=int(panel_all_dates),
        f3_panel_all_date_min=panel_all_date_min,
        f3_panel_all_date_max=panel_all_date_max,
        f3_panel_nba_rows=int(panel_nba_rows),
        f3_panel_nba_tickers=int(panel_nba_tickers),
        f3_panel_nba_et_dates=int(panel_nba_dates),
        f3_panel_nba_date_min=panel_nba_date_min,
        f3_panel_nba_date_max=panel_nba_date_max,
        f3_panel_et_date_match_rate=et_match_rate,
        results_jsonl_settled_tickers=int(len(results_map)),
        panel_nba_ticker_results_match_rate=res_match_rate,
        panel_nba_ticker_results_missing=res_missing,
        tickers_after_history_join=int(n_before_hist_filter),
        tickers_used=int(n_used_tickers),
        tickers_used_dates=int(n_used_dates),
        prior_games_min=int(tick["n_prior"].min()) if len(tick) else 0,
        prior_games_median=float(tick["n_prior"].median()) if len(tick) else None,
        prior_games_max=int(tick["n_prior"].max()) if len(tick) else 0,
        gate_15_et_dates=bool(panel_all_dates >= 15 and panel_nba_dates >= 15),
        gate_23k_legs=bool(panel_all_rows >= 23000 and panel_nba_rows >= 23000),
        f3_gate_pass=bool(panel_all_dates >= 15 and panel_nba_dates >= 15 and
                          panel_all_rows >= 23000 and panel_nba_rows >= 23000),
        shadow_nba_rows=shadow_rows,
        shadow_nba_tickers=shadow_tickers,
        shadow_nba_dates=shadow_dates,
        shadow_matched_rows=shadow_matched,
        shadow_matched_tickers=shadow_matched_tickers,
        shadow_matched_dates=shadow_matched_dates,
    )
    out = {
        "study": STUDY_LABEL,
        "title": "Contrarian prototype: Volatility-of-volatility on player minutes",
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "seed": SEED,
        "verdict": verdict,
        "fixed_split": {
            "fit_calibrate": "box-score games date <= 2026-12-02 ET",
            "walk_forward_test": "2026-12-03..2026-12-26 ET",
            "holdout_sealed": "2026-12-27+",
            "fit_rows_players": fit_rows_players,
            "fit_threshold_minutes_std": threshold,
            "note": "No fitted model coefficients; only the high/low dispersion threshold is calibrated on the fit window. Test features use box games strictly before ET slate_date.",
        },
        "data_coverage": coverage,
        "signal_definition": {
            "history_window": "last 20 box games strictly before ET slate_date, DNP minutes=0 and stats=0",
            "min_prior_games": MIN_PRIOR,
            "minutes_dispersion": "sample std (ddof=1) of prior-window minutes",
            "high_vol_threshold": threshold,
            "line_z": "(line - prior_stat_mean) / max(prior_stat_std, 0.5)",
            "deep_tail_primary": "|z| >= 1.0",
            "deep_tail_stricter": "|z| >= 1.5",
            "trade_side": "z>0 buys YES at real yes ask; z<0 buys NO at real no ask",
            "p_model": "Jeffreys-smoothed empirical prior tail-side win rate (wins+0.5)/(n+1)",
            "fee": "taker ceil(0.07*p*(1-p)*100)/100; maker ceil(0.0175*p*(1-p)*100)/100",
            "injury_tag_note": "reason tags sparse/non-informative (94 non-COACH'S DECISION rows, 99% DNP); DNP=0 carries availability",
        },
        "taker_tail_cells": t_cells,
        "maker_tail_cells": m_cells,
        "multiplicity": multi,
        "guardrails": {
            "real_vig_quotes_only": "f3_panel real Kalshi bid/ask; no translated_main_fair",
            "et_slate_date_from_game_start_utc": True,
            "et_slate_date_match_rate_vs_panel_date": et_match_rate,
            "multi_date_f3_coverage": coverage["f3_gate_pass"],
            "maker_claim_uses_maker_fill_simulator_on_shadow_sim": True,
            "maker_simulator_path": "research/freebuff_runs/fbq667_work/maker_fill_simulator.py",
            "prompt_named_maker_fill_simulator_path": "research/freebuff_runs/maker_fill_simulator.py (absent on disk; reusable FBQ-400 copy at fbq667_work/maker_fill_simulator.py used)",
            "max_date": "2026-12-26",
            "no_live_orders_or_api_calls": True,
            "compute_plane": "local lightweight (<512 MB RAM; inputs 57k panel rows / 6.6k box rows / 9.9k shadow rows); no heavy compute; Agent37 not needed",
            "disk_hygiene": "prediction CSV dumps deleted after frozen_evaluator and blind_recompute",
        },
        "red_team_checklist": {
            "strict_chronological_split": "box features strictly date < ET slate_date; test dates 2026-12-03..2026-12-25; fit <= 2026-12-02; Dec 27+ sealed; no same-day or future data",
            "exact_kalshi_fees": "taker ceil(0.07*p*(1-p)*100)/100; maker ceil(0.0175*p*(1-p)*100)/100",
            "multiplicity_controlled": "12 pre-registered cells, BH q per family and combined",
            "frozen_evaluator_and_blind_recompute": "run on pre-registered taker preds before cleanup; see frozen_evaluator/bind_recompute blocks",
            "maker_adverse_selection_priced": "maker_fill_simulator cell_stats uses fill-conditional E[y | min ask <= L] with strict crossing, date/gid cluster bootstrap; raw shadow_quotes.db offloaded so shadow_sim.parquet used",
        },
        "score": {
            "best_high_vol_t": max([c.get("date_cluster_t_pnl") if c.get("date_cluster_t_pnl") is not None else -99 for c in high_vol_cells]),
            "best_taker_t": max([c.get("date_cluster_t_pnl") if c.get("date_cluster_t_pnl") is not None else -99 for c in t_cells]),
            "best_maker_ev_fill": max([c.get("ev_fill_floor_vs_L") if c.get("ev_fill_floor_vs_L") is not None else -99 for c in m_primary]) if m_primary else None,
        },
    }

    # ---------- write combined preds + run frozen_evaluator / blind_recompute ----------
    combined = pd.concat([f for f in t_pred_frames.values() if len(f)], ignore_index=True)
    combined.to_csv(PREDS_CSV, index=False)

    frozen_dir = WORK
    # train dates file for split verification
    train_dates = sorted(box[box["date"] <= FIT_END]["date"].unique().tolist())
    train_path = os.path.join(WORK, "train_dates.csv")
    pd.DataFrame({"date": train_dates}).to_csv(train_path, index=False)

    edge_ids = set(c["cell"] for c in t_pass)
    for cell in t_cells:
        cid = cell["cell"]
        if cid not in t_pred_frames or len(t_pred_frames[cid]) == 0:
            continue
        tmp_pred = os.path.join(WORK, "preds_%s.csv" % cid)
        t_pred_frames[cid].to_csv(tmp_pred, index=False)
        out_json = os.path.join(frozen_dir, "frozen_%s.json" % cid)
        cmd = [sys.executable, FROZEN_EVAL, "eval", "--preds", tmp_pred,
               "--study-id", STUDY_ID, "--variant-id", cid,
               "--family", "minutes_vol_of_vol",
               "--status", "keep" if cid in edge_ids else "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--stake", "dollar",
               "--bootstrap", "1000", "--out", out_json]
        pv_cell = cell.get("date_cluster_p_pnl")
        if pv_cell is not None and np.isfinite(pv_cell):
            cmd += ["--p-value", "%.10g" % float(pv_cell)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode not in (0,):
            # label sanity FAIL returns 1 but json still written; record stderr
            cell["frozen_evaluator_error"] = (r.stderr or r.stdout)[-500:]
        # attach frozen metrics
        if os.path.exists(out_json):
            fj = json.load(open(out_json))
            m = fj.get("metrics", fj)
            cell["frozen_evaluator"] = {k: m.get(k) for k in (
                "n", "hit_rate", "roi_pre_fee", "roi_post_fee", "roi_one_contract_pre_fee",
                "roi_one_contract_post_fee", "brier", "brier_market", "brier_skill_vs_market",
                "brier_model", "log_loss", "ece_10bin", "avg_clv", "label_sanity",
                "label_sanity_code", "p_value_roi_post_fee_le0", "roi_post_fee_boot95_cluster")}
            cell["frozen_evaluator_path"] = out_json
            if cid == "T1":
                # blind recompute on primary T1 using our reported numbers
                claimed = {
                    "n": int(cell.get("n", 0)),
                    "hit_rate": float(cell.get("hit_rate", 0.0)),
                    "roi_one_contract_post_fee": float(cell.get("roi_on_capital_post_fee", 0.0)),
                    "roi_post_fee": float(m.get("roi_post_fee")) if m.get("roi_post_fee") is not None else None,
                    "brier_skill_vs_market": float(m.get("brier_skill_vs_market")) if m.get("brier_skill_vs_market") is not None else None,
                }
                claimed_path = os.path.join(WORK, "claimed_T1.json")
                with open(claimed_path, "w") as fh:
                    json.dump(json_native(claimed), fh, indent=2)
                br_out = os.path.join(WORK, "blind_T1.json")
                cmd_br = [sys.executable, BLIND_RECOMPUTE, "--preds", tmp_pred,
                          "--claimed", claimed_path, "--train", train_path,
                          "--strict-units", "--tol", "0.005", "--min-n", "50",
                          "--liquidity", "taker", "--fee-series", "standard",
                          "--stake", "dollar", "--bootstrap", "1000", "--json"]
                rb = subprocess.run(cmd_br, capture_output=True, text=True)
                with open(br_out, "w") as fh:
                    fh.write(rb.stdout)
                try:
                    brj = json.loads(rb.stdout)
                except Exception:
                    brj = {"raw": rb.stdout[-1000:], "stderr": rb.stderr[-500:]}
                cell["blind_recompute"] = {
                    "result": brj.get("result"),
                    "split_status": (brj.get("split") or {}).get("status"),
                    "n_recomputed": brj.get("n_recomputed"),
                    "brier_skill_vs_market": brj.get("brier_skill_vs_market"),
                    "path": br_out,
                }
        try:
            os.remove(tmp_pred)
        except OSError:
            pass

    with open(RESULTS_JSON, "w") as fh:
        json.dump(json_native(out), fh, indent=2)
    # disk hygiene: delete combined prediction CSV after evaluation
    try:
        os.remove(PREDS_CSV)
    except OSError:
        pass

    print(json.dumps(json_native({
        "verdict": verdict,
        "coverage": coverage,
        "fit_threshold": threshold,
        "t_cells": [{k: c.get(k) for k in (
            "cell", "n", "n_dates", "hit_rate", "mean_ask", "ev_per_contract",
            "roi_on_capital_post_fee", "date_cluster_t_pnl", "date_cluster_p_pnl",
            "bh_q_all_12")} for c in t_cells],
        "m_cells": [{k: c.get(k) for k in (
            "cell", "n", "n_filled", "fill_rate", "y_all", "y_given_fill",
            "adverse_selection_vs_all", "ev_fill_floor_vs_L",
            "p_roi_fill_le0_date_boot", "bh_q_all_12")} for c in m_cells],
    }), indent=2))


if __name__ == "__main__":
    main()
