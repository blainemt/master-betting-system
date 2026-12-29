#!/usr/bin/env python3
"""FBQ-351: Multi-stream two-phase $10->$1M escape engine under stochastic
empirical RFQ haircuts and 4-stream addition of the FBQ-320 NHL Points-NO
stack stream.

Research only. Read-only inputs only:
  - derived parquet files under research/freebuff_runs/
  - data/real_kalshi_combos.jsonl and referenced legs JSON (read-only)
  - data/odds_hist.db via sqlite URI file:...?mode=ro (parent S1 builder)
No writes outside research/freebuff_runs/. No raw prediction dumps written.
No bets/APIs/secrets/live processes/git push.
"""
from __future__ import annotations

import gc
import importlib.util
import itertools
import json
import math
import os
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import ndtr

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = Path("/workspace/master-betting")
COMBOS = ROOT / "data" / "real_kalshi_combos.jsonl"
OUT_JSON = HERE / "fbq351_multi_stream_escape_engine_empirical_rfq_haircut_and_nhl_s4.json"
OUT_MD = HERE / "fbq351_multi_stream_escape_engine_empirical_rfq_haircut_and_nhl_s4.md"
MASTER = HERE / "MASTER_FINDINGS.md"
PARENT336 = HERE / "fbq336_multi_stream_two_phase_10_to_1m_escape_engine.py"

STUDY = "FBQ-351"
SEED = 3512026
B_BOOT = 1000
SMOKE = os.environ.get("FBQ351_SMOKE", "0") == "1"
N_PATHS = 100 if SMOKE else 2000
HORIZON_DAYS = 600
SNAP_DAYS = 200
BLOCK_LEN = 5
BAD_MD = {"11-28", "11-29"}
FOLDS = [dict(name="F1", train=["2023-24"], test="2024-25"),
         dict(name="F2", train=["2023-24", "2024-25"], test="2025-26")]
RUIN = 1.0
B0_GRID = [10.0, 20.0, 50.0, 100.0, 500.0]
CAP_GRID = [50.0, 250.0, 1000.0]
SWITCH_GRID = [25.0, 50.0, 100.0, 250.0]
KELLY_GRID = [0.15, 0.25, 0.35, 0.50]
GOV_GRID = [0, 1]
S1_PRIMARY_GAP = "gap_q90_replace_3.95c"
S2_PRIMARY_MARKUP = 0.02
S3_HS = [0.55, 0.618, 0.70, 0.7705]
S3_PRIMARY_H = 0.7705
S4_H = 0.966
H4_KEY = f"H={S4_H:.4f}"
MAXT = 1

T0 = time.time()


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return round(v, 8) if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def taker_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def maker_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(p):
    p = np.asarray(p, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(p):
    p = np.asarray(p, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def load_parent336():
    spec = importlib.util.spec_from_file_location("fbq336_parent", str(PARENT336))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


p336 = load_parent336()


def cluster_boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    if len(profit) == 0 or np.nansum(cost) <= 0:
        return dict(roi=None, ci=[None, None], p=1.0, n=0, n_clusters=0)
    clusters = np.asarray(clusters).astype(str)
    cs = pd.DataFrame({"cl": clusters, "p": profit, "c": cost}).groupby(
        "cl", sort=False).sum().to_numpy(float)
    nc = len(cs)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc))
    sums = cs[idx].sum(axis=1)
    den = np.where(sums[:, 1] > 0, sums[:, 1], np.nan)
    roi_b = sums[:, 0] / den
    roi_b = roi_b[np.isfinite(roi_b)]
    if len(roi_b) == 0:
        return dict(roi=float(np.nansum(profit) / np.nansum(cost)),
                    ci=[None, None], p=1.0, n=int(len(profit)), n_clusters=int(nc))
    return dict(
        roi=float(np.nansum(profit) / np.nansum(cost)),
        ci=[float(np.percentile(roi_b, 2.5)), float(np.percentile(roi_b, 97.5))],
        p=float((1 + np.sum(roi_b <= 0.0)) / (len(roi_b) + 1)),
        n=int(len(profit)), n_clusters=int(nc),
    )


# =============================================================================
# Empirical RFQ haircut bootstrap from real Kalshi combos ledger (read-only)
# =============================================================================
def calibrate_haircut_empirical():
    recs = []
    n_lines = 0
    if not COMBOS.exists():
        return dict(available=False, H_pool=np.array([], float), note="file missing")
    with open(COMBOS) as fh:
        for line in fh:
            n_lines += 1
            try:
                o = json.loads(line)
            except Exception:
                continue
            price = o.get("yes_price")
            if price is None and o.get("cost") is not None and o.get("contracts"):
                try:
                    price = float(o["cost"]) / float(o["contracts"])
                except Exception:
                    price = None
            if price is None or price <= 0:
                continue
            legs = o.get("legs")
            sources = []
            if isinstance(legs, list) and len(legs) >= 2 and all(isinstance(x, dict) for x in legs):
                sources.append(legs)
            lf = o.get("legs_file")
            if lf:
                p = lf if lf.startswith("/") else os.path.join(ROOT, lf)
                if os.path.exists(p):
                    try:
                        lj = json.load(open(p))
                        if isinstance(lj, list) and len(lj) >= 2 and all(isinstance(x, dict) for x in lj):
                            sources.append(lj)
                    except Exception:
                        pass
            for lg_list in sources:
                asks, players, games = [], [], []
                ok = True
                for lg in lg_list:
                    a = None
                    for k in ("market_ask", "ask", "ask_at_build", "side_ask", "price", "yes_ask"):
                        if lg.get(k) is not None:
                            try:
                                av = float(lg[k])
                            except Exception:
                                continue
                            if 0 < av <= 1:
                                a = av
                                break
                    if a is None:
                        ok = False
                        break
                    asks.append(a)
                    pn = lg.get("player") or lg.get("who") or lg.get("player_key")
                    if pn:
                        players.append(str(pn).strip().lower())
                    gm = lg.get("game") or lg.get("event") or lg.get("gid")
                    if gm:
                        games.append(str(gm))
                if not ok:
                    continue
                prod = 1.0
                for a in asks:
                    prod *= a
                if prod <= 0 or price <= 0:
                    continue
                known = len(players) == len(lg_list)
                same = bool(known and len(set(players)) == 1)
                game_known = len(games) == len(lg_list)
                single = bool(game_known and len(set(games)) == 1)
                recs.append({
                    "n_legs": len(lg_list), "price": float(price),
                    "prod_ask": float(prod), "H": float(prod / price),
                    "known": bool(known), "same": same, "single": single,
                })
                break
    seen = set()
    uniq = []
    for r in recs:
        key = (round(r["price"], 8), round(r["prod_ask"], 12), r["n_legs"])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(r)
    cross = [r for r in uniq if r["known"] and not r["same"]]
    same = [r for r in uniq if r["known"] and r["same"]]
    H_pool = np.array([r["H"] for r in cross], float)
    if len(H_pool) == 0:
        H_pool = np.array([0.618], float)
    stats = dict(
        n_jsonl_lines=int(n_lines), n_usable_records=int(len(uniq)),
        n_cross_player=int(len(cross)), n_same_player=int(len(same)),
        n_legs_median=float(np.median([r["n_legs"] for r in cross])) if cross else None,
        H_median=float(np.median(H_pool)),
        H_q25=float(np.percentile(H_pool, 25)),
        H_q75=float(np.percentile(H_pool, 75)),
        H_q05=float(np.percentile(H_pool, 5)),
        H_q95=float(np.percentile(H_pool, 95)),
        H_min=float(H_pool.min()), H_max=float(H_pool.max()),
        H_mean=float(H_pool.mean()),
        hair_definition="H = product(side leg ask prices) / combo fill price",
    )
    return dict(available=True, H_pool=H_pool, stats=stats)


# =============================================================================
# STREAM 4: FBQ-320 NHL line0.5_K3_low_total_tight Points-NO stacks @ H=0.966
# =============================================================================
def _s4_fee(p):
    return taker_fee(p)


def build_stream4():
    log("S4: building FBQ-320 NHL line0.5_K3_low_total_tight Points-NO stacks")
    contracts = HERE / "fs_nhl_contracts_features.parquet"
    dataset = HERE / "fs_nhl_dataset.parquet"
    need = ["gid", "pid", "stat", "line", "date", "season", "y", "market_p",
            "under_decimal", "toi_prior", "home", "close_p_ml", "close_tot"]
    c = pd.read_parquet(contracts, columns=need)
    c = c[c["stat"].astype(str).str.lower().str.strip() == "points"].copy()
    c = c[c["line"].isin([0.5, 1.5])].copy()
    c["date"] = pd.to_datetime(c["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    c["season"] = c["season"].astype(str)
    c = c[~c["date"].astype(str).str[5:].isin(BAD_MD)].copy()
    for col in ["line", "y", "market_p", "under_decimal", "toi_prior", "home",
                "close_p_ml", "close_tot"]:
        c[col] = pd.to_numeric(c[col], errors="coerce")
    c = c.dropna(subset=["gid", "pid", "date", "season", "y", "market_p",
                         "under_decimal", "toi_prior", "home", "close_p_ml", "close_tot"])
    c["y_yes"] = c["y"].clip(0, 1).astype(int)
    c["y_no"] = 1 - c["y_yes"]
    c["market_p"] = c["market_p"].clip(0.01, 0.99)
    c["m_no"] = (1.0 - c["market_p"]).clip(0.01, 0.99)
    c["ask_no"] = (1.0 / c["under_decimal"].where(c["under_decimal"] > 1.0)).clip(0.01, 0.99)
    roster = pd.read_parquet(dataset, columns=["gid", "pid", "team", "opp"])
    roster = roster.rename(columns={"team": "team_ds", "opp": "opp_ds"}).drop_duplicates(["gid", "pid"])
    c = c.merge(roster, on=["gid", "pid"], how="left", validate="many_to_one")
    c = c.dropna(subset=["team_ds"]).rename(columns={"team_ds": "team", "opp_ds": "opp"})
    d = pd.read_parquet(dataset, columns=["gid", "team", "y_goals"])
    tg = d.groupby(["gid", "team"], sort=False)["y_goals"].sum().rename("team_goals").reset_index()
    c = c.merge(tg, on=["gid", "team"], how="left", validate="many_to_one")
    c["team_goals"] = c["team_goals"].fillna(-1)
    c["team_shutout"] = (c["team_goals"] == 0).astype(int)
    c = c.sort_values(["line", "gid", "team", "toi_prior", "pid"],
                      ascending=[True, True, True, False, True], kind="mergesort")
    c["usage_rank"] = c.groupby(["line", "gid", "team"]).cumcount() + 1
    c["reg_all"] = True
    c["reg_road_underdog"] = (c["home"] == 0) & (c["close_p_ml"] > 0.5)
    c["reg_low_total_tight"] = (c["close_tot"] <= 5.5)

    def build_stacks(line, k):
        s = c[(c["line"] == line) & (c["usage_rank"] <= 3)].copy()
        rows = []
        for (gid, team), g in s.groupby(["gid", "team"], sort=False):
            if len(g) < 3:
                continue
            g = g.sort_values(["usage_rank", "pid"], kind="mergesort").reset_index(drop=True)
            for comb in itertools.combinations(range(3), k):
                r = g.iloc[list(comb)]
                rec = {
                    "gid": str(gid), "date": r["date"].iloc[0], "season": r["season"].iloc[0],
                    "line": float(line), "k": int(k), "team": team,
                    "team_shutout": int(r["team_shutout"].iloc[0]),
                    "reg_all": True,
                    "reg_road_underdog": bool(r["reg_road_underdog"].iloc[0]),
                    "reg_low_total_tight": bool(r["reg_low_total_tight"].iloc[0]),
                }
                yj = 1
                pa = 1.0
                pm = 1.0
                for j, letter in enumerate("abc"[:k]):
                    rec[f"y_{letter}"] = int(r["y_no"].iloc[j])
                    rec[f"m_{letter}"] = float(r["m_no"].iloc[j])
                    rec[f"ask_{letter}"] = float(r["ask_no"].iloc[j])
                    yj *= int(r["y_no"].iloc[j])
                    pa *= float(r["ask_no"].iloc[j])
                    pm *= float(r["m_no"].iloc[j])
                rec["y_joint"] = int(yj)
                rec["prod_ask"] = float(pa)
                rec["prod_m_row"] = float(pm)
                rows.append(rec)
        return pd.DataFrame(rows)

    all_k3 = build_stacks(0.5, 3)
    cell = all_k3[all_k3["reg_low_total_tight"]].copy()
    out, audit = {}, {"base_cell": "line0.5_K3_low_total_tight", "H": S4_H,
                      "lift_source_rule": "train-season cell lift if train n>=50 else pre-registered line0.5_K3 all-games train lift"}
    specs = [
        ("F1", ["2023-24"], "2024-25"),
        ("F2", ["2023-24", "2024-25"], "2025-26"),
    ]
    for fn, tr_seasons, te_season in specs:
        train_cell = cell[cell["season"].isin(tr_seasons)]
        train_all = all_k3[all_k3["season"].isin(tr_seasons)]
        test = cell[cell["season"] == te_season].copy()
        assert str(train_cell["date"].max()) < str(test["date"].min())
        assert len(set(train_cell["gid"]) & set(test["gid"])) == 0
        assert not test["date"].astype(str).str[5:].isin(BAD_MD).any()
        if len(train_cell) >= 50:
            lift = float(train_cell["y_joint"].mean() / max(train_cell["prod_m_row"].mean(), 1e-12))
            src = "cell_train"
        else:
            lift = float(train_all["y_joint"].mean() / max(train_all["prod_m_row"].mean(), 1e-12))
            src = "all_games_k3_fallback"
        price = np.clip(test["prod_ask"].to_numpy(float) / S4_H, 0.01, 0.99)
        fee = _s4_fee(price)
        cost = price + fee
        p = np.clip(test["prod_m_row"].to_numpy(float) * lift, 1e-6, 0.9999)
        hit = test["y_joint"].to_numpy(float)
        score = p - cost
        df = pd.DataFrame({
            "date": test["date"].to_numpy(), "gid": test["gid"].astype(str).to_numpy(),
            "cost": cost, "p": p, "p_kelly": p, "hit": hit, "score": score,
            "prod_ask": test["prod_ask"].to_numpy(float),
            "prod_m_row": test["prod_m_row"].to_numpy(float),
        })
        out[fn] = df
        base_roi = float((hit.sum() - cost.sum()) / cost.sum())
        audit[fn] = dict(
            n_base=int(len(df)), n_games=int(test["gid"].nunique()), n_dates=int(test["date"].nunique()),
            joint_hit_rate=float(hit.mean()), mean_cost=float(cost.mean()),
            roi_base_taker_H0966=base_roi,
            n_traded_score_pos=int((score > 0).sum()),
            n_dates_score_pos=int(test.loc[score > 0, "date"].nunique()),
            lift_train=float(lift), lift_source=src,
            gid_overlap=int(len(set(train_cell["gid"]) & set(test["gid"]))),
            train_date_max=str(train_cell["date"].max()), test_date_min=str(test["date"].min()),
            test_date_max=str(test["date"].max()),
        )
        log(f"S4 {fn}: base_n={len(df)} base_roi={base_roi:.4f} traded_score_pos={audit[fn]['n_traded_score_pos']}")
    # F3 zero-refit early 2026-27
    tr3 = cell[cell["season"].isin(["2023-24", "2024-25", "2025-26"])]
    te3 = cell[cell["season"] == "2026-27"].copy()
    lift3 = float(tr3["y_joint"].mean() / max(tr3["prod_m_row"].mean(), 1e-12))
    price3 = np.clip(te3["prod_ask"].to_numpy(float) / S4_H, 0.01, 0.99)
    cost3 = price3 + _s4_fee(price3)
    hit3 = te3["y_joint"].to_numpy(float)
    roi3 = float((hit3.sum() - cost3.sum()) / cost3.sum()) if len(te3) else None
    out["F3"] = dict(
        n=int(len(te3)), n_games=int(te3["gid"].nunique()) if len(te3) else 0,
        date_min=str(te3["date"].min()) if len(te3) else None,
        date_max=str(te3["date"].max()) if len(te3) else None,
        lift_train=float(lift3), joint_hit_rate=float(hit3.mean()) if len(te3) else None,
        mean_cost=float(cost3.mean()) if len(te3) else None,
        roi_taker_H0966=roi3,
        note="zero-refit early 2026-27 proxy (2026-10-07..2026-10-20); no Dec-2026 NHL player-scale full-feature contracts in verified parquet",
    )
    log(f"S4 F3: n={out['F3']['n']} roi={roi3}")
    return out, audit


# =============================================================================
# Stream ticket tables
# =============================================================================
def make_tables(s1, s2, s3, s4):
    tables = {}
    for fn in ["F1", "F2"]:
        d1 = s1[fn]
        for mode in ["baseline_markup", S1_PRIMARY_GAP]:
            if mode == "baseline_markup":
                ask = d1["ask_base"].to_numpy(float)
            else:
                ask = np.clip(d1["p_entry"].to_numpy(float) + 0.0395, 0.01, 0.99)
            cost = ask + taker_fee(ask)
            p = d1["p_low"].to_numpy(float)
            hit = d1["hit"].to_numpy(float)
            score = p - cost
            df = pd.DataFrame({"date": d1["date"].to_numpy(), "gid": d1["gid"].to_numpy(),
                               "cost": cost, "p": p, "p_kelly": d1["p_iso"].to_numpy(float),
                               "hit": hit, "score": score}).query("cost > 0 and score >= 0")
            tables[("S1", mode, fn)] = df.reset_index(drop=True)
        d2 = s2[fn]
        for mk in [0.0, 0.02, 0.03]:
            ask = np.clip(d2["ask"].to_numpy(float) + mk, 0.01, 0.99)
            cost = ask + taker_fee(ask)
            p = d2["p_model"].to_numpy(float)
            hit = d2["hit"].to_numpy(float)
            score = p - cost
            df = pd.DataFrame({"date": d2["date"].to_numpy(), "gid": d2["gid"].to_numpy(),
                               "cost": cost, "p": p, "p_kelly": p, "hit": hit,
                               "score": score}).query("cost > 0 and score > 0")
            tables[("S2", f"markup={mk:.2f}", fn)] = df.reset_index(drop=True)
        d3 = s3[fn]
        for H in S3_HS:
            price = np.clip(d3["prod_ask"].to_numpy(float) / H, 0.01, 0.99)
            fee = taker_fee(price)
            cost = price + fee
            p = np.clip(d3["prod_p"].to_numpy(float) * d3["lift_train"].to_numpy(float),
                        1e-6, 0.9999)
            hit = d3["hit"].to_numpy(float)
            score = p - cost
            df = pd.DataFrame({"date": d3["date"].to_numpy(), "gid": d3["gid"].to_numpy(),
                               "cost": cost, "p": p, "p_kelly": p, "hit": hit,
                               "score": score}).query("cost > 0 and score > 0")
            tables[("S3", f"H={H:.4f}", fn)] = df.reset_index(drop=True)
        d4 = s4[fn]
        df4 = pd.DataFrame({
            "date": d4["date"].to_numpy(), "gid": d4["gid"].to_numpy(),
            "cost": d4["cost"].to_numpy(float), "p": d4["p"].to_numpy(float),
            "p_kelly": d4["p_kelly"].to_numpy(float), "hit": d4["hit"].to_numpy(float),
            "score": d4["score"].to_numpy(float),
        }).query("cost > 0 and score > 0")
        tables[("S4", H4_KEY, fn)] = df4.reset_index(drop=True)
    return tables


def cluster_boot_roi_emp_s3(df3, H_pool, cluster, B=B_BOOT, seed=SEED):
    if df3 is None or len(df3) == 0:
        return dict(roi=None, ci=[None, None], p=1.0, n=0, n_clusters=0,
                    median_H=float(np.median(H_pool)))
    clusters = df3[cluster].astype(str).to_numpy()
    cl_codes, uniq_cl = pd.factorize(clusters)
    k = len(uniq_cl)
    hit_vec = df3["hit"].to_numpy(float)
    uniq = np.unique(H_pool)
    pa = df3["prod_ask"].to_numpy(float)
    pv = np.clip(df3["prod_p"].to_numpy(float) * df3["lift_train"].to_numpy(float),
                 1e-6, 0.9999)
    cost_cl = np.zeros((k, len(uniq)), float)
    hit_cl = np.zeros((k, len(uniq)), float)
    for j, H in enumerate(uniq):
        price = np.clip(pa / H, 0.01, 0.99)
        cost = price + taker_fee(price)
        score = pv - cost
        mask = score > 0
        cost_cl[:, j] = np.bincount(cl_codes[mask], weights=cost[mask], minlength=k)
        hit_cl[:, j] = np.bincount(cl_codes[mask], weights=hit_vec[mask], minlength=k)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    h_draw = H_pool[rng.integers(0, len(H_pool), size=B)]
    uidx = np.searchsorted(uniq, h_draw)
    hit_d = hit_cl[idx, uidx[:, None]].sum(axis=1)
    cost_d = cost_cl[idx, uidx[:, None]].sum(axis=1)
    roi_d = np.where(cost_d > 0, (hit_d - cost_d) / np.where(cost_d > 0, cost_d, 1.0), np.nan)
    roi_d = roi_d[np.isfinite(roi_d)]
    Hmed = float(np.median(H_pool))
    price0 = np.clip(pa / Hmed, 0.01, 0.99)
    cost0 = price0 + taker_fee(price0)
    mask0 = (pv - cost0) > 0
    if mask0.any():
        roi0 = float((hit_vec[mask0].sum() - cost0[mask0].sum()) / cost0[mask0].sum())
        n0 = int(mask0.sum())
    else:
        roi0, n0 = None, 0
    if len(roi_d) == 0:
        return dict(roi=roi0, ci=[None, None], p=1.0, n=n0, n_clusters=int(k),
                    median_H=Hmed, stochastic_mean_roi=None)
    return dict(
        roi=roi0,
        ci=[float(np.percentile(roi_d, 2.5)), float(np.percentile(roi_d, 97.5))],
        p=float((1 + np.sum(roi_d <= 0.0)) / (len(roi_d) + 1)),
        n=n0, n_clusters=int(k), median_H=Hmed,
        stochastic_mean_roi=float(np.mean(roi_d)),
        stochastic_median_roi=float(np.median(roi_d)),
    )


def hcrit_post_fee(prod_ask, hit):
    sy = float(np.sum(hit))
    if sy <= 0 or len(prod_ask) == 0:
        return None

    def f(H):
        cp = np.clip(prod_ask / H, 0.01, 0.99)
        cost = cp + taker_fee(cp)
        return float(np.sum(cost) - sy)

    lo, hi = 0.05, 5.0
    if f(lo) <= 0:
        return lo
    if f(hi) > 0:
        return None
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
    return float(0.5 * (lo + hi))


# =============================================================================
# Simulation engine
# =============================================================================
def make_path_dates(n_dates, N, days=HORIZON_DAYS, block=BLOCK_LEN, seed=SEED):
    rng = np.random.default_rng(seed)
    n_blocks = int(math.ceil(days / block))
    starts = rng.integers(0, n_dates, size=(N, n_blocks))
    offsets = np.arange(block)[None, None, :]
    seq = ((starts[:, :, None] + offsets) % n_dates).reshape(N, n_blocks * block)[:, :days]
    return seq.astype(np.int32)


def build_config_grid():
    rows = []
    for b0 in B0_GRID:
        for cap in CAP_GRID:
            for sw in SWITCH_GRID:
                for k in KELLY_GRID:
                    for gv in GOV_GRID:
                        rows.append((b0, cap, sw, k, gv))
    arr = np.array(rows, float)
    return dict(B0=arr[:, 0], cap=arr[:, 1], switch=arr[:, 2], kelly=arr[:, 3],
                gov=arr[:, 4].astype(bool), rows=rows, C=len(rows))


def build_opp_arrays(df, date_to_idx, ndates):
    cost_arr = np.zeros(ndates, float)
    hit_arr = np.zeros(ndates, float)
    p_arr = np.zeros(ndates, float)
    score_arr = np.zeros(ndates, float)
    if df is None or len(df) == 0:
        return dict(cost=cost_arr, hit=hit_arr, p=p_arr, score=score_arr)
    df = df[df["score"] > 0].copy()
    if len(df) == 0:
        return dict(cost=cost_arr, hit=hit_arr, p=p_arr, score=score_arr)
    top = df.sort_values(["date", "score"], ascending=[True, False]).groupby("date", sort=False).head(1)
    for _, r in top.iterrows():
        di = date_to_idx.get(str(r["date"]))
        if di is None:
            continue
        cost_arr[di] = float(r["cost"])
        hit_arr[di] = float(r["hit"])
        p_arr[di] = float(r["p_kelly"])
        score_arr[di] = float(r["score"])
    return dict(cost=cost_arr, hit=hit_arr, p=p_arr, score=score_arr)


def build_s3_arrays_for_H(df3, H, date_to_idx, ndates):
    if df3 is None or len(df3) == 0:
        z = np.zeros(ndates, float)
        return dict(cost=z, hit=z, p=z, score=z)
    price = np.clip(df3["prod_ask"].to_numpy(float) / H, 0.01, 0.99)
    fee = taker_fee(price)
    cost = price + fee
    p = np.clip(df3["prod_p"].to_numpy(float) * df3["lift_train"].to_numpy(float),
                1e-6, 0.9999)
    hit = df3["hit"].to_numpy(float)
    df = pd.DataFrame({"date": df3["date"].to_numpy(), "gid": df3["gid"].to_numpy(),
                       "cost": cost, "p": p, "p_kelly": p, "hit": hit,
                       "score": p - cost})
    return build_opp_arrays(df, date_to_idx, ndates)


def build_s3_emp_path_arrays(df3, H_draw, date_to_idx, ndates):
    N = len(H_draw)
    uniq, inv = np.unique(H_draw, return_inverse=True)
    cost_p = np.zeros((N, ndates), np.float32)
    hit_p = np.zeros((N, ndates), np.float32)
    p_p = np.zeros((N, ndates), np.float32)
    for j, H in enumerate(uniq):
        arr = build_s3_arrays_for_H(df3, H, date_to_idx, ndates)
        sel = inv == j
        cost_p[sel] = arr["cost"].astype(np.float32)
        hit_p[sel] = arr["hit"].astype(np.float32)
        p_p[sel] = arr["p"].astype(np.float32)
    return dict(cost_path=cost_p, hit_path=hit_p, p_path=p_p, path_specific=True)


def _simulate_chunk(stream_arrays_list, cfg, path_dates, share_each, weight_mode="equal",
                    collect_paths=False):
    C = cfg["C"]
    P = path_dates.shape[0]
    D = path_dates.shape[1]
    B = np.broadcast_to(cfg["B0"][:, None], (C, P)).astype(np.float64).copy()
    peak = B.copy()
    ruin = np.zeros((C, P), dtype=bool)
    first100 = np.full((C, P), -1, dtype=np.int16)
    first1k = np.full((C, P), -1, dtype=np.int16)
    first10k = np.full((C, P), -1, dtype=np.int16)
    first100k = np.full((C, P), -1, dtype=np.int16)
    first1m = np.full((C, P), -1, dtype=np.int16)
    snaps = {}
    for sday in [SNAP_DAYS, HORIZON_DAYS]:
        snaps[sday] = dict(B=np.zeros((C, P), np.float32), ruin=np.zeros((C, P), bool),
                           hit100=np.zeros((C, P), bool), hit1k=np.zeros((C, P), bool),
                           hit10k=np.zeros((C, P), bool), hit100k=np.zeros((C, P), bool),
                           hit1m=np.zeros((C, P), bool),
                           days100=np.full((C, P), -1, np.int16),
                           days1k=np.full((C, P), -1, np.int16),
                           days10k=np.full((C, P), -1, np.int16),
                           days100k=np.full((C, P), -1, np.int16),
                           days1m=np.full((C, P), -1, np.int16))
    ar = np.arange(P)
    kelly = cfg["kelly"][:, None]
    cap = cfg["cap"][:, None]
    switch = cfg["switch"][:, None]
    gov = cfg["gov"][:, None]
    multi = len(stream_arrays_list) > 1
    use_dynamic = bool(weight_mode == "dynamic" and multi)
    for t in range(D):
        idx = path_dates[:, t]
        day_data = []
        for arr in stream_arrays_list:
            if arr.get("path_specific", False):
                c = arr["cost_path"][ar, idx].astype(float)
                h = arr["hit_path"][ar, idx].astype(float)
                p = arr["p_path"][ar, idx].astype(float)
            else:
                c = arr["cost"][idx].astype(float)
                h = arr["hit"][idx].astype(float)
                p = arr["p"][idx].astype(float)
            valid = c > 0
            c_safe = np.where(valid, c, 1.0)
            f = np.where(valid & (p > c), (p - c) / np.maximum(1.0 - c_safe, 1e-9), 0.0)
            day_data.append((c, h, p, valid, c_safe, f))
        if use_dynamic:
            sum_f = np.zeros(P, float)
            for d in day_data:
                sum_f += np.maximum(d[5], 0.0)
            weights = [np.where(sum_f > 1e-15, np.maximum(d[5], 0.0) / np.maximum(sum_f, 1e-15), 0.0)
                       for d in day_data]
        else:
            weights = None
        for si, (c, h, p, valid, c_safe, f) in enumerate(day_data):
            if not np.any(valid):
                continue
            if use_dynamic:
                w = weights[si][None, :]
                target_p2 = B * (kelly * w) * f[None, :]
            else:
                target_p2 = B * (kelly * share_each) * f[None, :]
            phase1 = B < switch
            if np.any(gov):
                dd = 1.0 - B / np.maximum(peak, 1e-9)
                mult = np.where(gov, np.where(dd >= 0.50, 0.0,
                                              np.where(dd >= 0.25, 0.50, 1.0)), 1.0)
            else:
                mult = 1.0
            target_p2 = target_p2 * mult
            target = np.where(phase1, 1.0, target_p2)
            target = np.where(phase1, target, np.where(f[None, :] > 0.0, target, 0.0))
            want = (target > 0.0) & valid[None, :]
            contracts = np.floor(target / c_safe[None, :])
            min_ct = np.ceil(1.0 / c_safe)
            contracts = np.where(want, np.maximum(contracts, min_ct[None, :]), 0.0)
            cap_ct = np.floor(cap / c_safe[None, :])
            contracts = np.minimum(contracts, cap_ct)
            afford = np.floor(B / c_safe[None, :])
            contracts = np.minimum(contracts, afford)
            contracts = np.where(ruin, 0.0, contracts)
            contracts = np.floor(contracts)
            active = contracts >= 1.0
            if np.any(active):
                cost_tot = contracts * c_safe[None, :]
                payout = contracts * h[None, :]
                B = np.where(active, B - cost_tot + payout, B)
                new_ruin = (B < RUIN) & (~ruin)
                ruin |= new_ruin
                B = np.where(ruin, 0.0, B)
                peak = np.maximum(peak, B)
                h100 = B >= 100.0
                first100 = np.where(h100 & (first100 < 0), t + 1, first100)
                h1k = B >= 1000.0
                first1k = np.where(h1k & (first1k < 0), t + 1, first1k)
                h10k = B >= 10000.0
                first10k = np.where(h10k & (first10k < 0), t + 1, first10k)
                h100k = B >= 100000.0
                first100k = np.where(h100k & (first100k < 0), t + 1, first100k)
                h1m = B >= 1000000.0
                first1m = np.where(h1m & (first1m < 0), t + 1, first1m)
        day = t + 1
        if day in snaps:
            sn = snaps[day]
            sn["B"] = B.astype(np.float32).copy()
            sn["ruin"] = ruin.copy()
            sn["hit100"] = first100 >= 0
            sn["hit1k"] = first1k >= 0
            sn["hit10k"] = first10k >= 0
            sn["hit100k"] = first100k >= 0
            sn["hit1m"] = first1m >= 0
            sn["days100"] = first100.copy()
            sn["days1k"] = first1k.copy()
            sn["days10k"] = first10k.copy()
            sn["days100k"] = first100k.copy()
            sn["days1m"] = first1m.copy()
    metrics = []
    path_out = {} if collect_paths else None
    if collect_paths:
        for hz in [SNAP_DAYS, HORIZON_DAYS]:
            path_out[f"log_{hz}"] = np.log(np.maximum(snaps[hz]["B"].astype(np.float64), 0.01)).astype(np.float32)
            path_out[f"hit1m_{hz}"] = snaps[hz]["hit1m"]
            path_out[f"hit1k_{hz}"] = snaps[hz]["hit1k"]
            path_out[f"hit100k_{hz}"] = snaps[hz]["hit100k"]
    for hz in [SNAP_DAYS, HORIZON_DAYS]:
        sn = snaps[hz]
        Bm = sn["B"].astype(np.float64)
        p_ruin = sn["ruin"].mean(axis=1)
        p100 = sn["hit100"].mean(axis=1)
        p1k = sn["hit1k"].mean(axis=1)
        p10k = sn["hit10k"].mean(axis=1)
        p100k = sn["hit100k"].mean(axis=1)
        p1m = sn["hit1m"].mean(axis=1)
        med_term = np.median(Bm, axis=1)
        med_log = np.median(np.log(np.maximum(Bm, 0.01)), axis=1)
        mean_log = np.mean(np.log(np.maximum(Bm, 0.01)), axis=1)

        def med_days(field):
            arr = sn[field]
            return np.array([np.median(arr[i][arr[i] > 0]) if np.any(arr[i] > 0) else np.nan
                             for i in range(C)])
        md100, md1k = med_days("days100"), med_days("days1k")
        md10k, md100k, md1m = med_days("days10k"), med_days("days100k"), med_days("days1m")
        for ci in range(C):
            b0, capv, swv, kv, gv = cfg["rows"][ci]
            metrics.append(dict(
                horizon_days=hz, B0=b0, cap=capv, B_switch=swv, kelly=kv,
                governor=bool(gv), p_ruin=float(p_ruin[ci]),
                p_survival=float(1.0 - p_ruin[ci]), p_100=float(p100[ci]),
                p_1k=float(p1k[ci]), p_10k=float(p10k[ci]), p_100k=float(p100k[ci]),
                p_1m=float(p1m[ci]), median_terminal=float(med_term[ci]),
                median_log_wealth=float(med_log[ci]), mean_log_wealth=float(mean_log[ci]),
                median_days_to_100=(None if not np.isfinite(md100[ci]) else float(md100[ci])),
                median_days_to_1k=(None if not np.isfinite(md1k[ci]) else float(md1k[ci])),
                median_days_to_10k=(None if not np.isfinite(md10k[ci]) else float(md10k[ci])),
                median_days_to_100k=(None if not np.isfinite(md100k[ci]) else float(md100k[ci])),
                median_days_to_1m=(None if not np.isfinite(md1m[ci]) else float(md1m[ci])),
                n_paths=P,
            ))
    return metrics, path_out, cfg


def simulate(stream_arrays_list, cfg, path_dates, share_each, weight_mode="equal",
             collect_paths=False, chunk=144):
    C = cfg["C"]
    if C <= chunk:
        return _simulate_chunk(stream_arrays_list, cfg, path_dates, share_each, weight_mode, collect_paths)
    all_metrics = []
    merged_path = {} if collect_paths else None
    for st in range(0, C, chunk):
        en = min(C, st + chunk)
        sl = slice(st, en)
        subcfg = dict(B0=cfg["B0"][sl], cap=cfg["cap"][sl], switch=cfg["switch"][sl],
                      kelly=cfg["kelly"][sl], gov=cfg["gov"][sl],
                      rows=cfg["rows"][st:en], C=en - st)
        mets, pout, _ = _simulate_chunk(stream_arrays_list, subcfg, path_dates,
                                        share_each, weight_mode, collect_paths)
        all_metrics.extend(mets)
        if collect_paths and pout:
            for k, v in pout.items():
                merged_path.setdefault(k, []).append(v)
    if collect_paths:
        merged_path = {k: np.concatenate(v, axis=0) for k, v in merged_path.items()}
    return all_metrics, merged_path, cfg


def single_config(B0=10.0, cap=250.0, switch=100.0, kelly=0.25, gov=False):
    rows = [(float(B0), float(cap), float(switch), float(kelly), int(bool(gov)))]
    arr = np.array(rows, float)
    return dict(B0=arr[:, 0], cap=arr[:, 1], switch=arr[:, 2], kelly=arr[:, 3],
                gov=arr[:, 4].astype(bool), rows=rows, C=1)


# =============================================================================
# MAIN
# =============================================================================
def main():
    log(f"start smoke={SMOKE} N_PATHS={N_PATHS} B_boot={B_BOOT}")
    log("S1/S2/S3: calling verified parent FBQ-336 builders (strict OOS)")
    s1, a1 = p336.build_stream1()
    s2, a2 = p336.build_stream2()
    s3, a3 = p336.build_stream3()
    s4, a4 = build_stream4()

    hc = calibrate_haircut_empirical()
    H_pool = hc["H_pool"]
    log(f"RFQ empirical H n={hc['stats']['n_cross_player']} median={hc['stats']['H_median']:.4f}")

    tables = make_tables(s1, s2, s3, s4)

    # ---------------- Stream ROI tests (full family) ----------------
    roi_tests = []
    seed_counter = 0
    for fn in ["F1", "F2"]:
        # S1
        for mode in ["baseline_markup", S1_PRIMARY_GAP]:
            df = tables[("S1", mode, fn)]
            for cl in ["date", "gid"]:
                seed_counter += 1
                res = cluster_boot_roi(df["hit"].to_numpy(float) - df["cost"].to_numpy(float),
                                       df["cost"].to_numpy(float), df[cl].astype(str).to_numpy(),
                                       B=B_BOOT, seed=SEED + seed_counter) if len(df) else \
                    dict(roi=None, ci=[None, None], p=1.0, n=0, n_clusters=0)
                roi_tests.append(dict(stream="S1", stress=mode, fold=fn, cluster=cl,
                                      n=res["n"], n_clusters=res["n_clusters"], roi=res["roi"],
                                      ci95=res["ci"], p=res["p"], primary=(mode == S1_PRIMARY_GAP),
                                      mean_cost=float(df["cost"].mean()) if len(df) else None,
                                      hit_rate=float(df["hit"].mean()) if len(df) else None))
        # S2
        for mk in [0.0, 0.02, 0.03]:
            key = f"markup={mk:.2f}"
            df = tables[("S2", key, fn)]
            for cl in ["date", "gid"]:
                seed_counter += 1
                res = cluster_boot_roi(df["hit"].to_numpy(float) - df["cost"].to_numpy(float),
                                       df["cost"].to_numpy(float), df[cl].astype(str).to_numpy(),
                                       B=B_BOOT, seed=SEED + seed_counter) if len(df) else \
                    dict(roi=None, ci=[None, None], p=1.0, n=0, n_clusters=0)
                roi_tests.append(dict(stream="S2", stress=key, fold=fn, cluster=cl,
                                      n=res["n"], n_clusters=res["n_clusters"], roi=res["roi"],
                                      ci95=res["ci"], p=res["p"], primary=(abs(mk - S2_PRIMARY_MARKUP) < 1e-9),
                                      mean_cost=float(df["cost"].mean()) if len(df) else None,
                                      hit_rate=float(df["hit"].mean()) if len(df) else None))
        # S3 fixed H
        for H in S3_HS:
            key = f"H={H:.4f}"
            df = tables[("S3", key, fn)]
            for cl in ["date", "gid"]:
                seed_counter += 1
                res = cluster_boot_roi(df["hit"].to_numpy(float) - df["cost"].to_numpy(float),
                                       df["cost"].to_numpy(float), df[cl].astype(str).to_numpy(),
                                       B=B_BOOT, seed=SEED + seed_counter) if len(df) else \
                    dict(roi=None, ci=[None, None], p=1.0, n=0, n_clusters=0)
                roi_tests.append(dict(stream="S3", stress=key, fold=fn, cluster=cl,
                                      n=res["n"], n_clusters=res["n_clusters"], roi=res["roi"],
                                      ci95=res["ci"], p=res["p"], primary=(abs(H - S3_PRIMARY_H) < 1e-9),
                                      mean_cost=float(df["cost"].mean()) if len(df) else None,
                                      hit_rate=float(df["hit"].mean()) if len(df) else None))
        # S3 empirical bootstrap
        df3raw = s3[fn]
        for cl in ["date", "gid"]:
            seed_counter += 1
            res = cluster_boot_roi_emp_s3(df3raw, H_pool, cl, B=B_BOOT, seed=SEED + seed_counter)
            roi_tests.append(dict(stream="S3", stress="empirical_bootstrap",
                                  fold=fn, cluster=cl, n=res["n"],
                                  n_clusters=res["n_clusters"], roi=res["roi"],
                                  ci95=res["ci"], p=res["p"], primary=False,
                                  empirical_test=True,
                                  median_H=res.get("median_H"),
                                  stochastic_mean_roi=res.get("stochastic_mean_roi"),
                                  mean_cost=None, hit_rate=None))
        # S4
        df4 = tables[("S4", H4_KEY, fn)]
        for cl in ["date", "gid"]:
            seed_counter += 1
            res = cluster_boot_roi(df4["hit"].to_numpy(float) - df4["cost"].to_numpy(float),
                                   df4["cost"].to_numpy(float), df4[cl].astype(str).to_numpy(),
                                   B=B_BOOT, seed=SEED + seed_counter) if len(df4) else \
                dict(roi=None, ci=[None, None], p=1.0, n=0, n_clusters=0)
            roi_tests.append(dict(stream="S4", stress=H4_KEY, fold=fn, cluster=cl,
                                  n=res["n"], n_clusters=res["n_clusters"], roi=res["roi"],
                                  ci95=res["ci"], p=res["p"], primary=True,
                                  mean_cost=float(df4["cost"].mean()) if len(df4) else None,
                                  hit_rate=float(df4["hit"].mean()) if len(df4) else None))
    log(f"stream ROI tests: {len(roi_tests)}")

    # ---------------- Date universes / empirical H draws ----------------
    date_universes = {}
    H_draws = {}
    for fi, fn in enumerate(["F1", "F2"]):
        ds = set()
        for dff in [s1[fn], s2[fn], s3[fn], s4[fn]]:
            if dff is not None and len(dff):
                ds |= set(dff["date"].astype(str))
        ds = sorted(ds)
        date_universes[fn] = (ds, {d: i for i, d in enumerate(ds)}, len(ds))
        rng = np.random.default_rng(SEED + 7000 + 1000 * fi)
        H_draws[fn] = H_pool[rng.integers(0, len(H_pool), size=N_PATHS)]
        log(f"{fn}: active date universe n={len(ds)}, H_draw median={np.median(H_draws[fn]):.4f}")

    cfg = build_config_grid()
    log(f"config grid C={cfg['C']}")

    def build_arrays_for_spec(fn, spec):
        ds, dmap, nd = date_universes[fn]
        if spec["kind"] == "single":
            stream = spec["stream"]
            if stream == "S1":
                arr = build_opp_arrays(tables[("S1", spec.get("S1_GAP", S1_PRIMARY_GAP), fn)], dmap, nd)
            elif stream == "S2":
                arr = build_opp_arrays(tables[("S2", f"markup={spec.get('S2_MARKUP', S2_PRIMARY_MARKUP):.2f}", fn)], dmap, nd)
            elif stream == "S3":
                if spec.get("S3_H") == "empirical":
                    arr = build_s3_emp_path_arrays(s3[fn], H_draws[fn], dmap, nd)
                else:
                    H = float(spec.get("S3_H", S3_PRIMARY_H))
                    arr = build_s3_arrays_for_H(s3[fn], H, dmap, nd)
            else:
                arr = build_opp_arrays(tables[("S4", H4_KEY, fn)], dmap, nd)
            return [arr], 1.0, "equal"
        else:
            streams_spec = spec["streams"]
            arrs = []
            for stream in streams_spec:
                if stream == "S1":
                    arrs.append(build_opp_arrays(tables[("S1", S1_PRIMARY_GAP, fn)], dmap, nd))
                elif stream == "S2":
                    arrs.append(build_opp_arrays(tables[("S2", f"markup={S2_PRIMARY_MARKUP:.2f}", fn)], dmap, nd))
                elif stream == "S3":
                    if spec.get("S3_H") == "empirical":
                        arrs.append(build_s3_emp_path_arrays(s3[fn], H_draws[fn], dmap, nd))
                    else:
                        H = float(spec.get("S3_H", S3_PRIMARY_H))
                        arrs.append(build_s3_arrays_for_H(s3[fn], H, dmap, nd))
                else:
                    arrs.append(build_opp_arrays(tables[("S4", H4_KEY, fn)], dmap, nd))
            return arrs, 1.0 / len(streams_spec), spec.get("weight", "equal")

    full_specs = {
        "S1": dict(kind="single", stream="S1", S1_GAP=S1_PRIMARY_GAP),
        "S2": dict(kind="single", stream="S2", S2_MARKUP=S2_PRIMARY_MARKUP),
        "S3_077": dict(kind="single", stream="S3", S3_H=S3_PRIMARY_H),
        "S4": dict(kind="single", stream="S4"),
        "C4_EQ_077": dict(kind="combined", streams=("S1", "S2", "S3", "S4"),
                          S3_H=S3_PRIMARY_H, weight="equal"),
        "C4_EQ_EMP": dict(kind="combined", streams=("S1", "S2", "S3", "S4"),
                          S3_H="empirical", weight="equal"),
        "C3_EQ_DROP": dict(kind="combined", streams=("S1", "S2", "S4"), weight="equal"),
        "C4_DYN_077": dict(kind="combined", streams=("S1", "S2", "S3", "S4"),
                           S3_H=S3_PRIMARY_H, weight="dynamic"),
        "C4_DYN_EMP": dict(kind="combined", streams=("S1", "S2", "S3", "S4"),
                           S3_H="empirical", weight="dynamic"),
        "C3_DYN_DROP": dict(kind="combined", streams=("S1", "S2", "S4"), weight="dynamic"),
    }
    extra_runs = [
        ("S1", "baseline_markup", dict(kind="single", stream="S1", S1_GAP="baseline_markup")),
        ("S2", "markup=0.00", dict(kind="single", stream="S2", S2_MARKUP=0.0)),
        ("S2", "markup=0.03", dict(kind="single", stream="S2", S2_MARKUP=0.03)),
        ("S3", "H=0.5500", dict(kind="single", stream="S3", S3_H=0.55)),
        ("S3", "H=0.6180", dict(kind="single", stream="S3", S3_H=0.618)),
        ("S3", "H=0.7000", dict(kind="single", stream="S3", S3_H=0.70)),
        ("S3", "empirical_bootstrap", dict(kind="single", stream="S3", S3_H="empirical")),
        ("C4_EQ", "H=0.5500", dict(kind="combined", streams=("S1", "S2", "S3", "S4"),
                                   S3_H=0.55, weight="equal")),
        ("C4_EQ", "H=0.6180", dict(kind="combined", streams=("S1", "S2", "S3", "S4"),
                                   S3_H=0.618, weight="equal")),
        ("C4_EQ", "H=0.7000", dict(kind="combined", streams=("S1", "S2", "S3", "S4"),
                                   S3_H=0.70, weight="equal")),
        ("C4_DYN", "H=0.5500", dict(kind="combined", streams=("S1", "S2", "S3", "S4"),
                                    S3_H=0.55, weight="dynamic")),
        ("C4_DYN", "H=0.6180", dict(kind="combined", streams=("S1", "S2", "S3", "S4"),
                                    S3_H=0.618, weight="dynamic")),
        ("C4_DYN", "H=0.7000", dict(kind="combined", streams=("S1", "S2", "S3", "S4"),
                                    S3_H=0.70, weight="dynamic")),
    ]

    sim_results = {}
    dominance_inputs = {}
    for fn in ["F1", "F2"]:
        ds, dmap, nd = date_universes[fn]
        path_dates = make_path_dates(nd, N_PATHS, days=HORIZON_DAYS, block=BLOCK_LEN,
                                     seed=SEED + (0 if fn == "F1" else 1000))
        dominance_inputs[fn] = {}
        for subject, spec in full_specs.items():
            log(f"primary sim {fn} {subject}")
            arrs, share, wm = build_arrays_for_spec(fn, spec)
            metrics, path_out, _ = simulate(arrs, cfg, path_dates, share, weight_mode=wm,
                                            collect_paths=True)
            stress_label = ("gap_q90_replace_3.95c" if subject == "S1" else
                            "markup=0.02" if subject == "S2" else
                            "H=0.7705" if subject == "S3_077" else
                            "H=0.9660" if subject == "S4" else "primary")
            for m in metrics:
                m["fold"] = fn
                m["streamset"] = subject
                m["stress"] = stress_label
            sim_results[(fn, subject, "primary")] = metrics
            dominance_inputs[fn][subject] = path_out
        base_idx = [i for i, r in enumerate(cfg["rows"])
                    if abs(r[2] - 100.0) < 1e-9 and abs(r[3] - 0.25) < 1e-9 and int(r[4]) == 0]
        bcfg = dict(B0=cfg["B0"][base_idx], cap=cfg["cap"][base_idx],
                    switch=cfg["switch"][base_idx], kelly=cfg["kelly"][base_idx],
                    gov=cfg["gov"][base_idx], rows=[cfg["rows"][i] for i in base_idx],
                    C=len(base_idx))
        for subject, label, spec in extra_runs:
            log(f"stress sim {fn} {subject} {label}")
            arrs, share, wm = build_arrays_for_spec(fn, spec)
            metrics, _, _ = simulate(arrs, bcfg, path_dates, share, weight_mode=wm,
                                     collect_paths=False)
            for m in metrics:
                m["fold"] = fn
                m["streamset"] = subject
                m["stress"] = label
                m["baseline_policy_only"] = True
            sim_results[(fn, subject, label)] = metrics

    # ---------------- Portfolio H_crit sweep ----------------
    log("S3 H_crit sweep inside multi-stream portfolio")
    hgrid = np.round(np.arange(0.30, 1.101, 0.02), 4)
    hcrit_out = {}
    hcfg = single_config(B0=10.0, cap=250.0, switch=100.0, kelly=0.25, gov=False)
    for fn in ["F1", "F2"]:
        ds, dmap, nd = date_universes[fn]
        path_dates = make_path_dates(nd, N_PATHS, days=HORIZON_DAYS, block=BLOCK_LEN,
                                     seed=SEED + (0 if fn == "F1" else 1000))
        arrs_drop, share3, wm3 = build_arrays_for_spec(
            fn, dict(kind="combined", streams=("S1", "S2", "S4"), weight="equal"))
        m_drop, _, _ = simulate(arrs_drop, hcfg, path_dates, share3, weight_mode=wm3)
        drop_row = [m for m in m_drop if m["horizon_days"] == HORIZON_DAYS][0]
        rows = []
        for H in hgrid:
            arrs4, share4, wm4 = build_arrays_for_spec(
                fn, dict(kind="combined", streams=("S1", "S2", "S3", "S4"),
                         S3_H=float(H), weight="equal"))
            m4, _, _ = simulate(arrs4, hcfg, path_dates, share4, weight_mode=wm4)
            r4 = [m for m in m4 if m["horizon_days"] == HORIZON_DAYS][0]
            rows.append(dict(H=float(H),
                             delta_mean_log=r4["mean_log_wealth"] - drop_row["mean_log_wealth"],
                             delta_median_log=r4["median_log_wealth"] - drop_row["median_log_wealth"],
                             delta_p_survival=r4["p_survival"] - drop_row["p_survival"],
                             delta_p_1m=r4["p_1m"] - drop_row["p_1m"],
                             delta_p_1k=r4["p_1k"] - drop_row["p_1k"],
                             c4_p_survival=r4["p_survival"],
                             c4_p_1k=r4["p_1k"], c4_p_10k=r4["p_10k"],
                             c4_p_100k=r4["p_100k"], c4_p_1m=r4["p_1m"],
                             c4_median_log=r4["median_log_wealth"]))
        pos = [r["H"] for r in rows if r["delta_mean_log"] > 1e-9]
        hcrit_port = float(min(pos)) if pos else None
        # stream-level h_crit from raw S3 gate tickets on all rows
        df3raw = s3[fn]
        hcrit_stream_all = hcrit_post_fee(df3raw["prod_ask"].to_numpy(float),
                                          df3raw["hit"].to_numpy(float))
        hcrit_out[fn] = dict(
            portfolio_hcrit_headline_policy=hcrit_port,
            grid=rows,
            stream_hcrit_all_tickets=hcrit_stream_all,
            stream_hcrit_note="h_crit computed on raw S3 gate-cell tickets with clipped price/fee; traded-table h_crit requires prod_ask join and is reported in parent",
            headline_policy=dict(B0=10.0, cap=250.0, B_switch=100.0, kelly=0.25, governor=False),
        )
        log(f"H_crit {fn}: portfolio={hcrit_port} stream_all={hcrit_stream_all}")

    # ---------------- Dominance paired tests (paths) ----------------
    log("dominance paired path tests")
    pairs = [
        ("C4_EQ_077", "S1"), ("C4_EQ_077", "S2"), ("C4_EQ_077", "S3_077"),
        ("C4_EQ_077", "S4"), ("C4_EQ_077", "C3_EQ_DROP"),
        ("C4_DYN_077", "S1"), ("C4_DYN_077", "S2"), ("C4_DYN_077", "S3_077"),
        ("C4_DYN_077", "S4"), ("C4_DYN_077", "C3_EQ_DROP"), ("C4_DYN_077", "C3_DYN_DROP"),
        ("C4_EQ_EMP", "C3_EQ_DROP"),
        ("C4_DYN_EMP", "C3_EQ_DROP"), ("C4_DYN_EMP", "C4_EQ_EMP"),
    ]
    dom_store = {}
    key_order = []
    P = N_PATHS
    top_rows = []
    for fn in ["F1", "F2"]:
        for hz in [SNAP_DAYS, HORIZON_DAYS]:
            for metric in ["mean_log", "hit1m"]:
                for a, b in pairs:
                    if metric == "mean_log":
                        A = dominance_inputs[fn][a][f"log_{hz}"].astype(np.float64)
                        B = dominance_inputs[fn][b][f"log_{hz}"].astype(np.float64)
                    else:
                        A = dominance_inputs[fn][a][f"hit1m_{hz}"].astype(np.float64)
                        B = dominance_inputs[fn][b][f"hit1m_{hz}"].astype(np.float64)
                    d = A - B
                    mean_d = d.mean(axis=1)
                    se = d.std(axis=1, ddof=1) / math.sqrt(P)
                    z = np.divide(mean_d, se, out=np.where(mean_d > 0, 1e6, -1e6),
                                  where=se > 1e-15)
                    p_pos = 1.0 - ndtr(z)
                    p_pos = np.where(se > 1e-15, p_pos, np.where(mean_d > 0, 1e-12, 1.0))
                    p_pos = np.clip(p_pos, 1e-300, 1.0)
                    ci_lo = mean_d - 1.96 * se
                    ci_hi = mean_d + 1.96 * se
                    key = (fn, hz, metric, f"{a}_vs_{b}")
                    key_order.append(key)
                    dom_store[key] = dict(diff=mean_d, ci_lo=ci_lo, ci_hi=ci_hi, p=p_pos)
                    # keep a few top candidates per key
                    order = np.argsort(-mean_d)[:2]
                    for ci in order:
                        top_rows.append(dict(fold=fn, horizon_days=hz, metric=metric,
                                             comparator=f"{a}_vs_{b}",
                                             B0=cfg["rows"][ci][0], cap=cfg["rows"][ci][1],
                                             B_switch=cfg["rows"][ci][2], kelly=cfg["rows"][ci][3],
                                             governor=bool(cfg["rows"][ci][4]),
                                             diff=float(mean_d[ci]), ci95=[float(ci_lo[ci]), float(ci_hi[ci])],
                                             p=float(p_pos[ci])))
    # full-family multiplicity: stream ROI tests + dominance tests
    stream_p = np.array([r["p"] for r in roi_tests], float)
    parts = [stream_p]
    offsets = {}
    off = len(stream_p)
    for key in key_order:
        arr = dom_store[key]["p"]
        offsets[key] = off
        parts.append(arr)
        off += len(arr)
    all_p = np.concatenate(parts)
    all_q_bh = bh_adjust(all_p)
    all_q_holm = holm_adjust(all_p)
    for i, r in enumerate(roi_tests):
        r["q_bh"] = float(all_q_bh[i])
        r["q_holm"] = float(all_q_holm[i])
    for key in key_order:
        st_off = offsets[key]
        ln = len(dom_store[key]["p"])
        dom_store[key]["q_bh"] = all_q_bh[st_off:st_off + ln]
        dom_store[key]["q_holm"] = all_q_holm[st_off:st_off + ln]
    for r in top_rows:
        # attach q for the top cell if desired later; recompute by matching is costly, skip
        pass
    log(f"multiplicity tests={len(all_p)} BH<=0.05={int(np.sum(all_q_bh<=0.05))} Holm<=0.05={int(np.sum(all_q_holm<=0.05))}")

    # ---------------- EDGE gate ----------------
    def check_stream_edge(stream, primary_only=True):
        rows = [r for r in roi_tests if r["stream"] == stream and
                (r.get("primary") if primary_only else True)]
        detail = {}
        ok_both = True
        for fn in ["F1", "F2"]:
            for cl in ["date", "gid"]:
                cand = [r for r in rows if r["fold"] == fn and r["cluster"] == cl]
                if not cand:
                    ok_both = False
                    continue
                r = cand[0]
                cond = (r["roi"] is not None and r["roi"] > 0 and
                        r["ci95"][0] is not None and r["ci95"][0] > 0 and
                        r["q_bh"] is not None and r["q_bh"] <= 0.05)
                detail[f"{fn}_{cl}"] = dict(roi=r["roi"], ci95=r["ci95"], q_bh=r["q_bh"],
                                           n=r["n"], ok=bool(cond))
                ok_both = ok_both and cond
        return ok_both, detail

    edge_cells = []
    for stream in ["S1", "S2", "S3", "S4"]:
        ok, detail = check_stream_edge(stream, primary_only=True)
        if ok:
            edge_cells.append(dict(stream=stream, detail=detail))
    edge_gate = len(edge_cells) > 0
    # S3 empirical status (diagnostic)
    s3_emp_ok = True
    s3_emp_detail = {}
    for fn in ["F1", "F2"]:
        for cl in ["date", "gid"]:
            cand = [r for r in roi_tests if r["stream"] == "S3" and
                    r["stress"] == "empirical_bootstrap" and r["fold"] == fn and r["cluster"] == cl]
            if not cand:
                s3_emp_ok = False
                continue
            r = cand[0]
            cond = (r["roi"] is not None and r["roi"] > 0 and
                    r["ci95"][0] is not None and r["ci95"][0] > 0 and
                    r["q_bh"] is not None and r["q_bh"] <= 0.05)
            s3_emp_detail[f"{fn}_{cl}"] = dict(roi=r["roi"], ci95=r["ci95"],
                                               q_bh=r["q_bh"], n=r["n"], ok=bool(cond))
            s3_emp_ok = s3_emp_ok and cond
    if s3_emp_ok:
        edge_cells.append(dict(stream="S3_empirical_bootstrap", detail=s3_emp_detail))

    # ---------------- DEPLOYABLE_FIX gate ----------------
    def dom_ok(fn, comp, ci_idx):
        key = (fn, HORIZON_DAYS, "mean_log", comp)
        if key not in dom_store:
            return False, None
        st = dom_store[key]
        cond = (st["diff"][ci_idx] > 0 and st["ci_lo"][ci_idx] > 0 and
                st["q_bh"][ci_idx] <= 0.05)
        return bool(cond), dict(diff=float(st["diff"][ci_idx]),
                                ci95=[float(st["ci_lo"][ci_idx]), float(st["ci_hi"][ci_idx])],
                                q_bh=float(st["q_bh"][ci_idx]), ok=bool(cond))

    def deploy_cells_for(strategy, require_all_singles=True):
        out = []
        for ci in range(cfg["C"]):
            ok = True
            det = {}
            for fn in ["F1", "F2"]:
                comps = [f"{strategy}_vs_{s}" for s in ["S1", "S2", "S3_077", "S4"]
                         if f"{strategy}_vs_{s}" in {p[0] + "_vs_" + p[1] for p in pairs}]
                comps.append(f"{strategy}_vs_C3_EQ_DROP")
                if strategy == "C4_DYN_077":
                    comps.append(f"{strategy}_vs_C3_DYN_DROP")
                for comp in comps:
                    c_ok, c_det = dom_ok(fn, comp, ci)
                    if comp.endswith("_vs_C3_DYN_DROP") and c_det is None:
                        continue
                    det[f"{fn}_{comp}"] = c_det
                    ok = ok and c_ok
            if ok:
                b0, capv, swv, kv, gv = cfg["rows"][ci]
                out.append(dict(strategy=strategy, B0=b0, cap=capv, B_switch=swv,
                                kelly=kv, governor=bool(gv), detail=det))
        return out

    deploy_cells_eq = deploy_cells_for("C4_EQ_077")
    deploy_cells_dyn = deploy_cells_for("C4_DYN_077")
    deploy_cells = deploy_cells_eq + deploy_cells_dyn
    deploy_gate = len(deploy_cells) > 0
    # empirical robustness
    emp_drop_eq_ok = 0
    emp_drop_dyn_ok = 0
    for ci in range(cfg["C"]):
        ok1 = all(dom_ok(fn, "C4_EQ_EMP_vs_C3_EQ_DROP", ci)[0] for fn in ["F1", "F2"])
        ok2 = all(dom_ok(fn, "C4_DYN_EMP_vs_C3_EQ_DROP", ci)[0] for fn in ["F1", "F2"])
        emp_drop_eq_ok += int(ok1)
        emp_drop_dyn_ok += int(ok2)
    verdict = ("EDGE + DEPLOYABLE FIX" if (edge_gate and deploy_gate) else
               "EDGE" if edge_gate else "DEPLOYABLE FIX" if deploy_gate else "NO EDGE")

    # ---------------- F3 Dec-2026 zero-refit sanity ----------------
    f3 = dict(
        S1=dict(status="unavailable",
                note="FBQ-311/313: odds_hist.db has no NFL prop snapshots after 2026-01-04; fs_parlay_forward_legs.parquet has no NFL rows."),
        S2=dict(status="parent_forward_descriptive",
                note="FBQ-316 F3 Dec-2026 zero-refit NBA/NHL forward real-ask sanity reported in parent JSON."),
        S3=dict(status="parent_forward_descriptive",
                note="FBQ-308 F3 Dec-2026 NBA real-ask same-player NO cells: high-band ROI negative at H=0.7705; no EDGE claim."),
        S4=dict(status="zero_refit_early_2026_27_and_parent_desc", metrics=s4["F3"],
                note="S4 F3 zero-refit early 2026-27 proxy; Dec-2026 NHL forward rows in fs_parlay_forward_legs use Kalshi ticker codes without player/team/TOI mapping so full-feature S4 forward evaluation unavailable."),
    )
    try:
        d316 = json.load(open(HERE / "fbq316_monotonic_quantile_gbdt_calibrator_head_to_head_residual_logit.json"))
        f3rows = []
        for grp, v in d316.get("f3_forward_reduced", {}).items():
            for r in v.get("roi_tests", []):
                if (r.get("model") == "m2_monotonic_lgbm" and r.get("band") == "all" and
                        r.get("fee_schedule") == "taker" and r.get("cluster") == "date" and
                        r.get("calibration") in ("temperature", "beta")):
                    f3rows.append(dict(group=grp, calibration=r.get("calibration"),
                                       roi=r.get("roi"), selected_n=r.get("selected_n"),
                                       ci95=[r.get("ci95_lo"), r.get("ci95_hi")], q_bh=r.get("bh_q")))
        f3["S2"]["parent_f3_m2_roi_rows"] = f3rows
    except Exception as e:
        f3["S2"]["parent_note_error"] = str(e)
    try:
        d308 = json.load(open(HERE / "fbq308_shooting_coupled_same_player_archetype_k2_k4_no_hcrit.json"))
        f3["S3"]["parent_f3_cells_summary"] = dict(
            total=len(d308.get("f3_cells", [])),
            insufficient=sum(1 for r in d308.get("f3_cells", []) if r.get("insufficient")),
            stages=sorted(set(r.get("stage") for r in d308.get("f3_cells", []))),
            note="FBQ-308 md: high-band F3 ROI negative across K=2..4 at H=0.7705.")
    except Exception as e:
        f3["S3"]["parent_note_error"] = str(e)
    try:
        d320 = json.load(open(HERE / "fbq320_nhl_focused_preregistered_same_team_points_no_shutout_stacks.json"))
        f3["S4"]["parent_headline_f3"] = d320.get("results", {}).get("line0.5_K3_low_total_tight", {}).get("F3")
    except Exception as e:
        f3["S4"]["parent_note_error"] = str(e)

    # ---------------- Headline rows for report ----------------
    def pick_metrics(fn, subject, label, full=True):
        rows = sim_results[(fn, subject, label)]
        out = []
        for r in rows:
            if r["horizon_days"] not in (SNAP_DAYS, HORIZON_DAYS):
                continue
            if r["B0"] not in (10.0, 50.0, 100.0, 500.0):
                continue
            if r["cap"] not in (50.0, 250.0, 1000.0):
                continue
            if abs(r["B_switch"] - 100.0) > 1e-9 or abs(r["kelly"] - 0.25) > 1e-9 or r["governor"]:
                continue
            out.append(r)
        out.sort(key=lambda x: (x["horizon_days"], x["B0"], x["cap"]))
        return out

    headline = []
    for fn in ["F1", "F2"]:
        for subject in ["S1", "S2", "S3_077", "S4", "C4_EQ_077", "C4_EQ_EMP",
                        "C3_EQ_DROP", "C4_DYN_077", "C4_DYN_EMP", "C3_DYN_DROP"]:
            headline.extend(pick_metrics(fn, subject, "primary"))
        for subject, label, _ in extra_runs:
            if subject in ("S1", "S2"):
                continue
            headline.extend(pick_metrics(fn, subject, label))
    # compact default-policy table
    default_policy_rows = []
    for fn in ["F1", "F2"]:
        for subject, label in ([(s, "primary") for s in full_specs] +
                               [(s, l) for s, l, _ in extra_runs if s in ("S3", "C4_EQ", "C4_DYN")]):
            rows = sim_results[(fn, subject, label)]
            for r in rows:
                if (r["horizon_days"] == HORIZON_DAYS and r["B0"] == 10.0 and
                        r["cap"] == 250.0 and abs(r["B_switch"] - 100.0) < 1e-9 and
                        abs(r["kelly"] - 0.25) < 1e-9 and not r["governor"]):
                    row = dict(r)
                    row.update(dict(fold=fn, streamset=subject, stress=label))
                    default_policy_rows.append(row)

    # ---------------- JSON payload ----------------
    payload = dict(
        study=STUDY,
        generated_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        seed=SEED, smoke=SMOKE, N_paths=N_PATHS, B_boot=B_BOOT,
        horizon_days=dict(short=SNAP_DAYS, long=HORIZON_DAYS), block_len=BLOCK_LEN,
        fee_formula=dict(taker="ceil(0.07*p*(1-p)*100)/100",
                         maker_stress="ceil(0.0175*p*(1-p)*100)/100"),
        excluded_dates=["11-28", "11-29"],
        folds=[dict(name="F1", train="2023-24", test="2024-25"),
               dict(name="F2", train="2023-24+2024-25", test="2025-26")],
        streams=dict(
            S1=dict(description="FBQ-311/313 NFL <1h conformal-abstain weekly stream",
                    gap_grid=["baseline_markup", S1_PRIMARY_GAP], primary_gap=S1_PRIMARY_GAP, audit=a1),
            S2=dict(description="FBQ-316 M2_monotonic_lgbm + Temperature/Beta NBA/NHL daily stream",
                    markup_grid=[0.0, 0.02, 0.03], primary_markup=S2_PRIMARY_MARKUP, audit=a2),
            S3=dict(description="FBQ-308 shooting-coupled same-player NO clusters (verified EDGE cells)",
                    H_grid=S3_HS, primary_H=S3_PRIMARY_H,
                    empirical_bootstrap=dict(source="data/real_kalshi_combos.jsonl (read-only)",
                                             stats=hc["stats"]), audit=a3),
            S4=dict(description="FBQ-320 NHL line0.5_K3_low_total_tight Points-NO stacks",
                    H=S4_H, primary_H4=S4_H, audit=a4),
        ),
        config_grid=dict(B0=B0_GRID, cap=CAP_GRID, B_switch=SWITCH_GRID, kelly=KELLY_GRID,
                         governor=GOV_GRID, n_configs=cfg["C"]),
        stream_roi_tests=roi_tests,
        default_policy_simulation=default_policy_rows,
        headline_simulation=headline,
        simulation=dict(
            primary_full_grid={f"{fn}|{subject}": [m for m in sim_results[(fn, subject, "primary")]
                                                   if m["horizon_days"] == HORIZON_DAYS]
                               for fn in ["F1", "F2"] for subject in full_specs},
            stress_baseline_policy={f"{fn}|{subject}|{label}": sim_results[(fn, subject, label)]
                                    for fn in ["F1", "F2"] for (subject, label, _) in extra_runs},
        ),
        dominance=dict(
            n_tests=int(sum(len(dom_store[k]["p"]) for k in key_order)),
            n_sig_positive=int(sum(int(np.sum((dom_store[k]["q_bh"] <= 0.05) &
                                             (dom_store[k]["ci_lo"] > 0))) for k in key_order)),
            min_q_bh=float(np.min([dom_store[k]["q_bh"].min() for k in key_order])),
            top_tests=sorted(top_rows, key=lambda r: -r["diff"])[:30],
            note="Paired path-level differences on identical date-block-bootstrap paths; full test family in multiplicity counts.",
        ),
        multiplicity=dict(
            n_tests=int(len(all_p)),
            n_stream_roi_tests=len(roi_tests),
            n_dominance_tests=int(sum(len(dom_store[k]["p"]) for k in key_order)),
            bh_le_0_05=int(np.sum(all_q_bh <= 0.05)),
            holm_le_0_05=int(np.sum(all_q_holm <= 0.05)),
            min_bh_q=float(np.nanmin(all_q_bh)),
            min_holm_p=float(np.nanmin(all_q_holm)),
            min_raw_p=float(np.nanmin(all_p)),
        ),
        gates=dict(
            edge_gate=bool(edge_gate),
            deployable_fix_gate=bool(deploy_gate),
            verdict=verdict,
            edge_cells=edge_cells,
            s3_empirical_edge_ok=bool(s3_emp_ok),
            s3_empirical_detail=s3_emp_detail,
            deployable_fix_cells_count=len(deploy_cells),
            deployable_fix_cells_eq_077=len(deploy_cells_eq),
            deployable_fix_cells_dyn_077=len(deploy_cells_dyn),
            deployable_fix_examples=deploy_cells[:8],
            empirical_drop_s3_eq_cells=int(emp_drop_eq_ok),
            empirical_drop_s3_dyn_cells=int(emp_drop_dyn_ok),
            definitions=dict(
                EDGE="Primary-stress stream has post-fee ROI>0 in both F1/F2 with date- and gid-clustered 95% CI>0 and full-family BH q<=0.05.",
                DEPLOYABLE_FIX="Exists policy cell where 4-stream combined (equal or dynamic Kelly) beats each single stream and S1+S2+S4 drop-S3 on paired 3-year mean log-wealth in both folds with paired 95% CI>0 and full-family BH q<=0.05."),
        ),
        h_crit_analysis=hcrit_out,
        f3_dec2026=f3,
        limitations=[
            "Date-block bootstrap resamples each fold's active test-season dates in circular blocks of 5; 600-day paths are horizon stress paths repeating the same season distribution, not new seasons.",
            "4-stream combined portfolio allocates equal 1/K sizing share per active stream per day (max K tickets/day) or dynamic edge-weighted Kelly w_i*f_i with w_i=f_i/sum_j f_j; top-1 highest-edge opportunity per stream/day.",
            "$1 minimum stake enforced by minimum contracts ceil(1/cost) when desired stake>0 (fractional Kelly overbet friction at small bankrolls).",
            "Historical asks are proxy/consensus plus recorded markup; real executable order-book quotes are not available historically. Stress grids cover ask-gap/markup/RFQ haircut risk.",
            "S3 empirical bootstrap draws H per path from the 61 cross-player fills in real_kalshi_combos.jsonl (median 0.6177, wide range 0.0005-1.4255; mostly cross-game long combos), an imperfect proxy for same-game same-player K=2-4 combos.",
            "S4 F1 causal train-only cell lift is unstable (n=32); pre-registered line0.5_K3 all-games train lift fallback is used for F1 positive-edge gating and documented in audit; S4 F1/F2 base ROI matches FBQ-320 exactly.",
            "F3 Dec-2026 zero-refit is descriptive only where data exists (S2/S3 parent artifacts; S4 early 2026-27 proxy; S1 unavailable).",
            "Read-only inputs only; no SQLite writes; no bets/RFQ/trading APIs; no secrets; no live processes touched; no raw prediction dumps retained.",
        ],
    )
    OUT_JSON.write_text(json.dumps(sanitize(payload), indent=1))
    log(f"wrote {OUT_JSON} ({OUT_JSON.stat().st_size/1e6:.2f} MB)")

    # ---------------- Markdown report ----------------
    L = []
    A = L.append
    A("# FBQ-351 — Multi-Stream Two-Phase $10->$1M Escape Engine Under Stochastic Empirical RFQ Haircuts & 4-Stream Addition of FBQ-320 NHL Points-NO Stacks")
    A("")
    A(f"**Verdict: {verdict}** — EDGE={edge_gate}, DEPLOYABLE_FIX={deploy_gate}. Generated {payload['generated_utc']}. Smoke={SMOKE}, N_paths={N_PATHS}, B_boot={B_BOOT}.")
    A("")
    A("## 1. Design")
    A("- Exact $1 minimum/integer-contract, cent-rounded Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`, maker stress `ceil(0.0175*p*(1-p)*100)/100`, per-ticket liquidity cap, dynamic bankroll ledger.")
    A("- Strict chronological OOS folds: F1 2023-24->2024-25, F2 2023-24+2024-25->2025-26; Nov 28-29 excluded; zero gid/date overlap asserted; strict date order.")
    A("- Streams:")
    A("  - **S1** FBQ-311/313 NFL <1h conformal-abstain, primary +3.95c gap.")
    A("  - **S2** FBQ-316 M2_monotonic_lgbm + Temperature/Beta NBA/NHL, primary +2c markup.")
    A("  - **S3** FBQ-308 verified-EDGE shooting-NO same-player clusters; H grid {0.55, 0.618, 0.70, 0.7705} plus empirical bootstrap from real_kalshi_combos.jsonl.")
    A("  - **S4** FBQ-320 NHL line0.5_K3_low_total_tight Points-NO stacks at observed H=0.966, train-only lift.")
    A("- Policy grid: caps {50,250,1000} x B0 {10,20,50,100,500} x B_switch {25,50,100,250} x Kelly {0.15,0.25,0.35,0.50} x governor {off,on}.")
    A("- Multi-stream weighting: equal 1/K per active stream vs dynamic edge-weighted Kelly `w_i*f_i`, `w_i=f_i/sum_j f_j`; plus drop-S3 S1+S2+S4 comparison.")
    A("- N=2000 paired date-block bootstrap paths (block=5) over 200/600 active days.")
    A("")
    A("## 2. Stream reconstruction & empirical RFQ haircut")
    A(f"- Empirical RFQ cross-player fills: n={hc['stats']['n_cross_player']}, median H={hc['stats']['H_median']:.4f}, q25-q75={hc['stats']['H_q25']:.4f}-{hc['stats']['H_q75']:.4f}, range {hc['stats']['H_min']:.4f}-{hc['stats']['H_max']:.4f}; same-player fills={hc['stats']['n_same_player']}.")
    A("")
    A("| Stream | Fold | Audit |")
    A("|---|---|---|")
    for fn in ["F1", "F2"]:
        A(f"| S1 | {fn} | n_opp_1h={a1[fn]['n_opp_1h']}, n_traded_base={a1[fn]['n_traded']}, hit={a1[fn]['hit_rate']}, gid_overlap={a1[fn]['gid_overlap']} |")
        A(f"| S2 | {fn} | n_selected_base={a2[fn]['n_selected']}, roi_base={a2[fn]['roi_base']} |")
        A(f"| S3 | {fn} | tickets={a3[fn]['n_tickets']}, dates={a3[fn]['n_dates']}, gids={a3[fn]['n_gids']} |")
        A(f"| S4 | {fn} | base_n={a4[fn]['n_base']}, base_roi_H0.966={a4[fn]['roi_base_taker_H0966']:.4f}, traded_score_pos={a4[fn]['n_traded_score_pos']}, lift={a4[fn]['lift_train']:.4f} ({a4[fn]['lift_source']}) |")
    A("")
    A("## 3. Stream ROI tests (post-fee taker, B=1000 clustered bootstrap, full-family BH/Holm)")
    A("| Stream | Stress | Fold | n | ROI | date CI95 | date q_BH | gid CI95 | gid q_BH |")
    A("|---|---|---|---:|---:|---|---:|---|---:|")
    for r in roi_tests:
        if r["cluster"] != "date":
            continue
        g = [x for x in roi_tests if x["stream"] == r["stream"] and x["stress"] == r["stress"] and
             x["fold"] == r["fold"] and x["cluster"] == "gid"]
        g = g[0] if g else None
        def pct(x):
            return "NA" if x is None else f"{100*x:+.2f}%"
        def ci(c):
            return "NA" if not c or c[0] is None else f"[{100*c[0]:+.2f}%, {100*c[1]:+.2f}%]"
        g_ci = ci(g["ci95"]) if g else "NA"
        g_q = f"{g['q_bh']:.4g}" if g else "NA"
        A(f"| {r['stream']} | {r['stress']} | {r['fold']} | {r['n']} | {pct(r['roi'])} | {ci(r['ci95'])} | {r['q_bh']:.4g} | "
          f"{g_ci} | {g_q} |")
    A("")
    A("## 4. Headline simulation (default policy B0=$10, cap=$250, switch=$100, Kelly=0.25x, governor=off; 600d horizon)")
    A("| Fold | Streamset | Stress | P(survive) | P($1k) | P($10k) | P($100k) | P($1M) | median lnW | mean lnW |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for r in default_policy_rows:
        A(f"| {r['fold']} | {r['streamset']} | {r['stress']} | {r['p_survival']:.4f} | {r['p_1k']:.4f} | "
          f"{r['p_10k']:.4f} | {r['p_100k']:.4f} | {r['p_1m']:.4f} | {r['median_log_wealth']:.4f} | {r['mean_log_wealth']:.4f} |")
    A("")
    A("## 5. Breakeven H_crit for S3 inside the multi-stream portfolio")
    for fn in ["F1", "F2"]:
        h = hcrit_out[fn]
        A(f"- **{fn}:** portfolio H_crit (headline policy, 600d incremental mean log-wealth vs S1+S2+S4) = **{h['portfolio_hcrit_headline_policy']}**; stream-level h_crit on raw S3 gate tickets = {h['stream_hcrit_all_tickets']}.")
        grid = h["grid"]
        pts = [g for g in grid if g["H"] in (0.55, 0.618, 0.70, 0.7705, 0.90, 1.00)]
        if pts:
            A("  - " + "; ".join(f"H={g['H']}: dMeanLnW={g['delta_mean_log']:+.4f}, dSurv={g['delta_p_survival']:+.4f}, dP1M={g['delta_p_1m']:+.4f}" for g in pts))
    A("")
    A("## 6. Multiplicity, gates and verdict")
    m = payload["multiplicity"]
    A(f"- Full family: **{m['n_tests']}** tests ({m['n_stream_roi_tests']} stream-ROI + {m['n_dominance_tests']} paired dominance); BH q<=0.05: **{m['bh_le_0_05']}**; Holm<=0.05: **{m['holm_le_0_05']}**; min BH q={m['min_bh_q']:.4g}, min raw p={m['min_raw_p']:.4g}.")
    A(f"- **EDGE gate:** **{edge_gate}** ({len(edge_cells)} passing primary stream cells: {[e['stream'] for e in edge_cells]}).")
    A(f"- S3 empirical-bootstrap edge check: {s3_emp_ok} ({s3_emp_detail}).")
    A(f"- **DEPLOYABLE_FIX gate:** **{deploy_gate}** ({len(deploy_cells)} policy cells: eq-077={len(deploy_cells_eq)}, dyn-077={len(deploy_cells_dyn)}; empirical drop-S3 robustness cells eq={emp_drop_eq_ok}, dyn={emp_drop_dyn_ok}).")
    A(f"- **Verdict: {verdict}**.")
    A("")
    A("## 7. F3 Dec-2026 zero-refit sanity check")
    A(f"- S1: {f3['S1']['note']}")
    A(f"- S2: {f3['S2']['note']}")
    A(f"- S3: {f3['S3']['note']}")
    A(f"- S4: {f3['S4']['note']} | F3 metrics: {f3['S4']['metrics']}")
    if f3["S4"].get("parent_headline_f3"):
        A(f"- S4 parent FBQ-320 F3 headline: {f3['S4']['parent_headline_f3']}")
    A("")
    A("## 8. Limitations")
    for x in payload["limitations"]:
        A(f"- {x}")
    A("- Read-only inputs only; no SQLite writes; no bets/RFQ/trading APIs; no secrets; no live processes touched; no raw prediction dumps retained.")
    A("- Artifacts: `fbq351_multi_stream_escape_engine_empirical_rfq_haircut_and_nhl_s4.py/.json/.md`.")
    OUT_MD.write_text("\n".join(L) + "\n")
    log(f"wrote {OUT_MD}")

    # ---------------- Append 5-line verified summary to MASTER_FINDINGS ----------------
    marker = "## FBQ-351 verified summary"
    try:
        existing = MASTER.read_text()
    except Exception:
        existing = ""
    if marker not in existing and not SMOKE:
        bykey_roi = {(r["stream"], r["stress"], r["fold"], r["cluster"]): r for r in roi_tests}
        def sfmt(stream, stress, fn, cl="date"):
            r = bykey_roi.get((stream, stress, fn, cl))
            if not r or r["roi"] is None:
                return f"{stream} {fn} NA"
            return (f"{stream} {fn} ROI={100*r['roi']:+.2f}% "
                    f"CI=[{100*r['ci95'][0]:+.2f}%,{100*r['ci95'][1]:+.2f}%] qBH={r['q_bh']:.4g}")
        def dfmt(fn, subject, label="primary"):
            rows = [r for r in sim_results[(fn, subject, label)]
                    if r["horizon_days"] == HORIZON_DAYS and r["B0"] == 10.0 and
                    r["cap"] == 250.0 and abs(r["B_switch"] - 100.0) < 1e-9 and
                    abs(r["kelly"] - 0.25) < 1e-9 and not r["governor"]]
            if not rows:
                return f"{fn} {subject} {label}: NA"
            r = rows[0]
            return (f"{fn} {subject} {label}: surv={r['p_survival']:.4f} P1k={r['p_1k']:.4f} "
                    f"P10k={r['p_10k']:.4f} P100k={r['p_100k']:.4f} P1M={r['p_1m']:.4f} "
                    f"medLnW={r['median_log_wealth']:.4f}")
        lines = [
            "",
            f"{marker} ({time.strftime('%Y-%m-%d')})",
            f"1. **Verdict:** **{verdict}** (EDGE={edge_gate}, DEPLOYABLE_FIX={deploy_gate}); strict OOS F1/F2 4-stream ledger S1 NFL<1h (+3.95c gap), S2 M2 monotonic-LGBM (+2c markup), S3 shooting-NO H grid + empirical bootstrap, S4 FBQ-320 NHL line0.5_K3_low_total_tight H=0.966; Nov 28-29 excluded, zero gid overlap; full-family BH+Holm over {m['n_tests']} tests (BH<=0.05={m['bh_le_0_05']}, Holm<=0.05={m['holm_le_0_05']}).",
            f"2. **Stream ROI (B=1000 date/gid clustered):** " + "; ".join([
                sfmt("S1", S1_PRIMARY_GAP, "F1"), sfmt("S1", S1_PRIMARY_GAP, "F2"),
                sfmt("S2", "markup=0.02", "F1"), sfmt("S2", "markup=0.02", "F2"),
                sfmt("S3", f"H={S3_PRIMARY_H:.4f}", "F1"), sfmt("S3", f"H={S3_PRIMARY_H:.4f}", "F2"),
                sfmt("S3", "empirical_bootstrap", "F1"), sfmt("S3", "empirical_bootstrap", "F2"),
                sfmt("S4", H4_KEY, "F1"), sfmt("S4", H4_KEY, "F2")]) + "; empirical RFQ cross-player H median=" + f"{hc['stats']['H_median']:.4f} (n={hc['stats']['n_cross_player']}).",
            f"3. **Ledger (N={N_PATHS}, 600d default policy B0=$10 cap=$250):** " + "; ".join([
                dfmt("F1", "C4_EQ_077"), dfmt("F2", "C4_EQ_077"),
                dfmt("F1", "C3_EQ_DROP"), dfmt("F2", "C3_EQ_DROP"),
                dfmt("F1", "C4_DYN_077"), dfmt("F2", "C4_DYN_077")]) + "; portfolio S3 H_crit F1=" + f"{hcrit_out['F1']['portfolio_hcrit_headline_policy']}, F2={hcrit_out['F2']['portfolio_hcrit_headline_policy']}.",
            f"4. **Gates / F3:** EDGE={edge_gate} ({len(edge_cells)} cells), DEPLOYABLE_FIX={deploy_gate} ({len(deploy_cells)} cells; eq={len(deploy_cells_eq)}, dyn={len(deploy_cells_dyn)}; empirical drop-S3 robust eq={emp_drop_eq_ok}, dyn={emp_drop_dyn_ok}); F3 Dec-2026 descriptive only where available (S2/S3 parent; S4 early-2026-27 proxy; S1 unavailable).",
            f"5. **Artifacts:** `fbq351_multi_stream_escape_engine_empirical_rfq_haircut_and_nhl_s4.py/.json/.md`; read-only derived parquets + read-only odds_hist URI + read-only real_kalshi_combos.jsonl; no raw prediction dumps retained, no bets/APIs/secrets/live processes, no git push.",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n".join(lines) + "\n")
        log("appended summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS.md already contains FBQ-351 summary; skipped append")
    log("DONE")


if __name__ == "__main__":
    main()
