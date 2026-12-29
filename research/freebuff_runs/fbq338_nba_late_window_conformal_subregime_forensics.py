#!/usr/bin/env python3
"""FBQ-338: Sub-regime forensics on FBQ-312's NBA <45m conformal-abstain OOS panel."""
import importlib.util
import json
import math
import os
import sqlite3
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DB = "/workspace/master-betting/data/odds_hist.db"
OUT_JSON = os.path.join(HERE, "fbq338_nba_late_window_conformal_subregime_forensics.json")
OUT_MD = os.path.join(HERE, "fbq338_nba_late_window_conformal_subregime_forensics.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
F312_JSON = os.path.join(HERE, "fbq312_late_lineup_conformal_abstain_residual_logit_nba_nhl_port.json")

_spec = importlib.util.spec_from_file_location(
    "fbq312_mod",
    os.path.join(HERE, "fbq312_late_lineup_conformal_abstain_residual_logit_nba_nhl_port.py"))
F = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(F)

SEED = F.SEED
B_BOOT = F.B_BOOT
FOLDS = F.FOLDS
MIN_N = 50
T0 = time.time()

SLICE_GROUPS = {
    "side": ["YES", "NO"],
    "stat_variance": ["high_var_3pm_ast", "low_var_pts_reb"],
    "market": ["tpm", "ast", "pts", "reb"],
    "book_liquidity": ["thin_nbooks_le4", "mid_nbooks_5_6", "liquid_nbooks_ge7"],
    "rest_uncertainty": ["b2b_0day_rest", "one_day_rest", "rested_2plus_days"],
    "b2b": ["b2b", "not_b2b"],
    "late_move_dp_late": ["high_move_ge2pp", "static_lt2pp", "no_open_snapshot"],
    "quote_deviation": ["dev_ge2pp", "dev_lt2pp"],
}

CONTRASTS = [
    ("side_NO_minus_YES", "NO", "YES"),
    ("stat_highvar_minus_lowvar", "high_var_3pm_ast", "low_var_pts_reb"),
    ("book_thin_minus_liquid", "thin_nbooks_le4", "liquid_nbooks_ge7"),
    ("rest_b2b_minus_rested", "b2b_0day_rest", "rested_2plus_days"),
    ("move_high_minus_static", "high_move_ge2pp", "static_lt2pp"),
]

COMBOS = [
    "NO_x_thin", "NO_x_highvar", "NO_x_thin_x_highvar",
    "NO_x_thin_x_b2b", "YES_x_liquid",
]


def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, np.integer)):
        return clean(float(o))
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
        return None
    return o


def stable_seed(label, off):
    return SEED + 17000 + off + (sum(ord(c) for c in label) % 10000)


def label_seed(label, off):
    return stable_seed(label, off)


def assign_regimes(opp):
    o = opp.copy()
    o["stat_variance"] = np.where(o["market"].isin(["tpm", "ast"]),
                                  "high_var_3pm_ast", "low_var_pts_reb")
    o["book_liquidity"] = np.where(o["n_books"] <= 4, "thin_nbooks_le4",
                           np.where(o["n_books"] >= 7, "liquid_nbooks_ge7",
                                    "mid_nbooks_5_6"))
    b2b = (o["f_b2b"].fillna(0) == 1) | (o["f_rest_days"].fillna(99) == 0)
    rd = o["f_rest_days"]
    o["rest_uncertainty"] = np.where(b2b, "b2b_0day_rest",
                             np.where(rd >= 2, "rested_2plus_days",
                             np.where(rd == 1, "one_day_rest", "unknown_rest")))
    o["b2b"] = np.where(b2b, "b2b", "not_b2b")
    dp = o["dp_late"].to_numpy(float)
    o["late_move_dp_late"] = np.where(~np.isfinite(dp), "no_open_snapshot",
                              np.where(np.abs(dp) >= 2.0, "high_move_ge2pp",
                                       "static_lt2pp"))
    dev = np.abs(o["p_entry"].to_numpy(float) - o["fair"].to_numpy(float)) * 100.0
    o["quote_deviation"] = np.where(dev >= 2.0, "dev_ge2pp", "dev_lt2pp")
    masks = {}
    for grp, vals in SLICE_GROUPS.items():
        for v in vals:
            masks[f"{grp}={v}"] = (o[grp].to_numpy() == v)
    thin = o["n_books"].to_numpy() <= 4
    liquid = o["n_books"].to_numpy() >= 7
    hi_var = o["stat_variance"].to_numpy() == "high_var_3pm_ast"
    no = o["side"].to_numpy() == "NO"
    yes = o["side"].to_numpy() == "YES"
    b2b_arr = b2b.to_numpy()
    masks.update({
        "NO_x_thin": no & thin,
        "NO_x_highvar": no & hi_var,
        "NO_x_thin_x_highvar": no & thin & hi_var,
        "NO_x_thin_x_b2b": no & thin & b2b_arr,
        "YES_x_liquid": yes & liquid,
    })
    return o, masks


def trade_frame(o):
    ask = o["ask_w"].to_numpy(float)
    fee = F.taker_fee(ask)
    fee_m = F.maker_fee(ask)
    lo = o["p_low"].to_numpy(float)
    hit = o["hit"].to_numpy(float)
    o["ask_used"] = ask
    o["fee"] = fee
    o["trade"] = (lo - ask - fee) >= 0.0
    o["profit"] = np.where(o["trade"], hit - ask - fee, 0.0)
    o["cap"] = np.where(o["trade"], ask + fee, 0.0)
    o["trade_m"] = (lo - ask - fee_m) >= 0.0
    o["profit_m"] = np.where(o["trade_m"], hit - ask - fee_m, 0.0)
    o["cap_m"] = np.where(o["trade_m"], ask + fee_m, 0.0)
    return o


def eval_mask(o, mask, cell_label, all_tests, seed_off=0, with_gap_crit=True,
              with_maker=True):
    idx = np.flatnonzero(np.asarray(mask, bool))
    s = o.iloc[idx]
    tw = s["trade"].to_numpy(bool)
    n_tr = int(tw.sum())
    dates = s["date_et"].astype(str).to_numpy()
    gids = s["gid"].astype(str).to_numpy()
    res = dict(n_opp=int(len(s)), n_traded=n_tr,
               trade_rate=float(n_tr / max(len(s), 1)))
    if n_tr > 0:
        prof = s["profit"].to_numpy(float)[tw]
        cap = s["cap"].to_numpy(float)[tw]
        rd = F.cluster_boot(prof, cap, dates[tw], seed=label_seed(cell_label, seed_off + 1))
        rg = F.cluster_boot(prof, cap, gids[tw], seed=label_seed(cell_label, seed_off + 2))
        res.update(roi=rd["roi"], roi_ci_date=rd["roi_ci"], roi_p_date=rd["roi_p"],
                   roi_ci_gid=rg["roi_ci"], roi_p_gid=rg["roi_p"],
                   hit_rate=float(s["hit"].to_numpy(float)[tw].mean()),
                   mean_ask=float(s["ask_used"].to_numpy(float)[tw].mean()))
        if rd["roi_p"] is not None:
            all_tests.append((f"{cell_label}|roi_date", rd["roi_p"]))
        if rg["roi_p"] is not None:
            all_tests.append((f"{cell_label}|roi_gid", rg["roi_p"]))
    else:
        res.update(roi=None, roi_ci_date=[None, None], roi_p_date=None,
                   roi_ci_gid=[None, None], roi_p_gid=None,
                   hit_rate=None, mean_ask=None)
    if with_maker and n_tr > 0:
        tmw = s["trade_m"].to_numpy(bool)
        if tmw.sum() > 0:
            rmd = F.cluster_boot(s["profit_m"].to_numpy(float)[tmw],
                                 s["cap_m"].to_numpy(float)[tmw],
                                 dates[tmw], seed=label_seed(cell_label, seed_off + 3))
            rmg = F.cluster_boot(s["profit_m"].to_numpy(float)[tmw],
                                 s["cap_m"].to_numpy(float)[tmw],
                                 gids[tmw], seed=label_seed(cell_label, seed_off + 4))
            res["maker_stress"] = dict(n_traded=int(tmw.sum()), roi=rmd["roi"],
                                       roi_ci_date=rmd["roi_ci"],
                                       roi_ci_gid=rmg["roi_ci"])
        else:
            res["maker_stress"] = dict(n_traded=0, roi=None)
    if with_gap_crit:
        res["gap_crit_c"] = F.gap_crit_calc(s["p_entry"].to_numpy(float),
                                            s["p_low"].to_numpy(float),
                                            s["hit"].to_numpy(float))
    res["mean_n_books"] = float(s["n_books"].mean()) if len(s) else None
    res["mean_abs_dp_late_c"] = (float(np.nanmean(np.abs(s["dp_late"].to_numpy(float))))
                                 if np.isfinite(s["dp_late"].to_numpy(float)).any() else None)
    res["n_has_open"] = int(np.isfinite(s["dp_late"].to_numpy(float)).sum())
    return res


def paired_contrast(o, mask_a, mask_b, label, all_tests, seed_off=0):
    dates = o["date_et"].astype(str).to_numpy()
    gids = o["gid"].astype(str).to_numpy()
    pa = np.where(mask_a, o["profit"].to_numpy(float), 0.0)
    ca = np.where(mask_a, o["cap"].to_numpy(float), 0.0)
    pb = np.where(mask_b, o["profit"].to_numpy(float), 0.0)
    cb = np.where(mask_b, o["cap"].to_numpy(float), 0.0)
    dd = F.paired_boot(pa, ca, pb, cb, dates, seed=label_seed(label, seed_off + 1))
    dg = F.paired_boot(pa, ca, pb, cb, gids, seed=label_seed(label, seed_off + 2))
    res = dict(n_a=int((mask_a & o["trade"].to_numpy(bool)).sum()),
               n_b=int((mask_b & o["trade"].to_numpy(bool)).sum()),
               roi_diff=dd["roi_diff"], roi_diff_ci_date=dd["roi_diff_ci"],
               roi_diff_p_date=dd["roi_diff_p"],
               roi_diff_ci_gid=dg["roi_diff_ci"], roi_diff_p_gid=dg["roi_diff_p"])
    if dd["roi_diff_p"] is not None:
        all_tests.append((f"{label}|delta_date", dd["roi_diff_p"]))
    if dg["roi_diff_p"] is not None:
        all_tests.append((f"{label}|delta_gid", dg["roi_diff_p"]))
    return res


def stress_ask(o, ask_s, label, fee_fn, all_tests, seed_off=0, register=True):
    ask_s = np.clip(np.asarray(ask_s, float), 0.01, 0.99)
    fee = fee_fn(ask_s)
    trade = (o["p_low"].to_numpy(float) - ask_s - fee) >= 0.0
    dates = o["date_et"].astype(str).to_numpy()
    gids = o["gid"].astype(str).to_numpy()
    n_tr = int(trade.sum())
    res = dict(n_traded=n_tr, label=label)
    if n_tr == 0:
        res.update(roi=None, roi_ci_date=[None, None], roi_p_date=None,
                   roi_ci_gid=[None, None], roi_p_gid=None)
        return res
    prof = o["hit"].to_numpy(float)[trade] - ask_s[trade] - fee[trade]
    cap = ask_s[trade] + fee[trade]
    rd = F.cluster_boot(prof, cap, dates[trade], seed=label_seed(label, seed_off + 1))
    rg = F.cluster_boot(prof, cap, gids[trade], seed=label_seed(label, seed_off + 2))
    res.update(roi=rd["roi"], roi_ci_date=rd["roi_ci"], roi_p_date=rd["roi_p"],
               roi_ci_gid=rg["roi_ci"], roi_p_gid=rg["roi_p"],
               hit_rate=float(o["hit"].to_numpy(float)[trade].mean()),
               mean_ask=float(ask_s[trade].mean()),
               cushion_median_c=float(np.median((o["p_low"].to_numpy(float)[trade]
                                                 - ask_s[trade] - fee[trade]) * 100.0)))
    if register:
        if rd["roi_p"] is not None:
            all_tests.append((f"{label}|roi_date", rd["roi_p"]))
        if rg["roi_p"] is not None:
            all_tests.append((f"{label}|roi_gid", rg["roi_p"]))
    return res


def load_open_consensus():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        pl = pd.read_sql_query(
            "SELECT event_id, commence_time, snapshot_ts, market, player, line, "
            "over_price, under_price FROM prop_lines WHERE sport='basketball_nba' "
            "AND commence_time >= '2023-10-01'", con)
    finally:
        con.close()
    def am(x):
        x = pd.to_numeric(x, errors="coerce").to_numpy(float)
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(x > 0, 100.0 / (x + 100.0), -x / (-x + 100.0))
    pl["po"] = am(pl["over_price"])
    pl["pu"] = am(pl["under_price"])
    pl = pl[np.isfinite(pl["po"]) & np.isfinite(pl["pu"])
            & (pl["po"] > 0) & (pl["pu"] > 0)].copy()
    pl["nv"] = pl["po"] / (pl["po"] + pl["pu"])
    ct = pd.to_datetime(pl["commence_time"], utc=True)
    st = pd.to_datetime(pl["snapshot_ts"], utc=True)
    pl["h"] = (ct - st).dt.total_seconds() / 3600.0
    pl = pl[(pl["h"] >= 0.75) & (pl["h"] < 48.0)].copy()
    pl["player_l"] = pl["player"].astype(str).str.lower().str.strip()
    pl["line_r"] = pl["line"].astype(float).round(3)
    g = pl.groupby(["event_id", "market", "player_l", "line_r", "snapshot_ts"],
                   as_index=False).agg(nv=("nv", "mean"), h=("h", "first"))
    g = g.sort_values("h", ascending=False).drop_duplicates(
        ["event_id", "market", "player_l", "line_r"], keep="first")
    return g[["event_id", "market", "player_l", "line_r", "nv", "h"]].rename(
        columns={"event_id": "wid", "market": "market_op", "nv": "p_open", "h": "h_open"})


def attach_window_ext(legs, ws, open_map):
    w = ws[["sport", "date_et", "market", "player_l", "line_r", "side",
            "p_entry", "h", "n_books", "dispersion_c", "event_id"]].rename(
        columns={"event_id": "wid"})
    j = legs.merge(
        w, left_on=["sport", "date_et", "market_o", "player_l", "line_r", "side"],
        right_on=["sport", "date_et", "market", "player_l", "line_r", "side"],
        how="inner", suffixes=("", "_w"))
    j = j.sort_values("n_books", ascending=False).drop_duplicates(
        ["leg_id"], keep="first")
    j = j.merge(open_map, left_on=["wid", "market_w", "player_l", "line_r"],
                right_on=["wid", "market_op", "player_l", "line_r"], how="left")
    j["dp_late"] = (j["p_entry"].to_numpy(float) - j["p_open"].to_numpy(float)) * 100.0
    markup = np.clip(j["ask"].to_numpy(float) - j["fair"].to_numpy(float), 0.0, 0.25)
    j["markup"] = markup
    j["ask_w"] = np.clip(j["p_entry"].to_numpy(float) + markup, 0.01, 0.99)
    return j.sort_values("leg_id").reset_index(drop=True)


def nba_gap_distribution():
    b = pd.read_parquet(os.path.join(HERE, "fs_nba_base.parquet"),
                        columns=["season", "po", "pu", "nv_over",
                                 "best_po", "best_pu", "nbooks_all"])
    nv = b["nv_over"].to_numpy(float)
    yes_gap = (b["po"].to_numpy(float) - nv) * 100.0
    no_gap = (b["pu"].to_numpy(float) - (1.0 - nv)) * 100.0
    best_yes = (b["best_po"].to_numpy(float) - nv) * 100.0
    best_no = (b["best_pu"].to_numpy(float) - (1.0 - nv)) * 100.0
    gaps = pd.Series(np.concatenate([yes_gap, no_gap])).replace([np.inf, -np.inf], np.nan).dropna()
    best_gaps = pd.Series(np.concatenate([best_yes, best_no])).replace([np.inf, -np.inf], np.nan).dropna()
    qs = {f"q{int(q*100)}": float(gaps.quantile(q)) for q in [0.25, 0.50, 0.75, 0.90]}
    b["gap_yes"] = yes_gap
    b["gap_no"] = no_gap
    by_season = {}
    for k, grp in b.groupby("season"):
        vals = pd.concat([grp["gap_yes"], grp["gap_no"]]).replace([np.inf, -np.inf], np.nan).dropna()
        by_season[str(k)] = float(vals.mean())
    stat = dict(source="fs_nba_base.parquet consensus book implied probs (po/pu) minus no-vig nv_over",
                n=int(len(gaps)), mean_c=float(gaps.mean()), quantiles_c=qs,
                best_book_quantiles_c={f"q{int(q*100)}": float(best_gaps.quantile(q))
                                       for q in [0.50, 0.75, 0.90]},
                by_season=by_season)
    return stat, qs


def main():
    with open(F312_JSON) as f:
        f312 = json.load(f)
    d = F.load_legs()
    d = d[d["sport"] == "NBA"].copy()
    ws = F.build_window_panel()
    ws_lt = ws[(ws["sport"] == "NBA") & (ws["win"] == "lt45m")].copy().reset_index(drop=True)
    open_map = load_open_consensus()
    gap_stat, gap_q = nba_gap_distribution()
    log("empirical NBA ask-fair gap quantiles (cents):", gap_q)

    all_tests = []
    fold_out = {}
    repro = {}
    for fi, fold in enumerate(FOLDS):
        fname = fold["name"]
        train = d[d["season"].isin(fold["train"])].copy()
        test = d[d["season"] == fold["test"]].copy().reset_index(drop=True)
        assert len(train) > 0 and len(test) > 0
        assert str(train["date"].max()) < str(test["date"].min())
        assert len(set(train["gid"]) & set(test["gid"])) == 0
        assert not test["date"].str[5:].isin(F.BAD_MD).any()
        predict, diag = F.fit_conformal_model(train, F.FEATURES, SEED + 100 * fi + len("NBA"))
        p_iso, p_low = predict(test)
        test["p_iso"] = p_iso
        test["p_low"] = p_low
        log(f"=== NBA/{fname} model fit done ===")

        base = test.copy()
        base["ask_used"] = base["ask"].to_numpy(float)
        base["fee"] = F.taker_fee(base["ask_used"].to_numpy(float))
        base["trade"] = (base["p_low"].to_numpy(float) - base["ask_used"].to_numpy(float)
                         - base["fee"].to_numpy(float)) >= 0.0
        base["profit"] = np.where(base["trade"],
                                  base["hit"].to_numpy(float) - base["ask_used"].to_numpy(float)
                                  - base["fee"], 0.0)
        base["cap"] = np.where(base["trade"], base["ask_used"].to_numpy(float) + base["fee"], 0.0)
        bm = F.cell_metrics(base, "trade", "profit", "cap", "ask_used", "p_iso",
                            seed=SEED + 1000 * fi + 1)
        bm["gap_crit_c"] = F.gap_crit_calc(base["fair"].to_numpy(float),
                                           base["p_low"].to_numpy(float),
                                           base["hit"].to_numpy(float))
        all_tests.append((f"NBA|{fname}|repro|baseline_all|roi_date", bm["roi_p_date"]))
        all_tests.append((f"NBA|{fname}|repro|baseline_all|roi_gid", bm["roi_p_gid"]))

        opp = attach_window_ext(test, ws_lt, open_map)
        ref_opp = F.attach_window(test, ws_lt, "lt45m")
        assert set(opp["leg_id"]) == set(ref_opp["leg_id"]), "window join mismatch"
        assert np.allclose(opp["ask_w"].to_numpy(float),
                           ref_opp.sort_values("leg_id")["ask_w"].to_numpy(float)), "ask_w mismatch"
        opp = trade_frame(opp)
        opp, masks = assign_regimes(opp)
        full_mask = np.ones(len(opp), bool)
        pooled = eval_mask(opp, full_mask, f"NBA|{fname}|lt45m|pooled", all_tests,
                           seed_off=100)
        all_tests.append((f"NBA|{fname}|repro|lt45m|roi_date", pooled["roi_p_date"]))
        all_tests.append((f"NBA|{fname}|repro|lt45m|roi_gid", pooled["roi_p_gid"]))

        ref_base = f312["fold_results"][f"NBA|{fname}"]["baseline_all_window"]
        ref_lt = f312["fold_results"][f"NBA|{fname}"]["windows"]["lt45m"]
        repro[fname] = dict(
            baseline_expected=dict(n_opp=ref_base["n_opp"], n_traded=ref_base["n_traded"],
                                   roi=ref_base["roi"], roi_ci_date=ref_base["roi_ci_date"],
                                   roi_ci_gid=ref_base["roi_ci_gid"]),
            baseline_recomputed=dict(n_opp=bm["n_opp"], n_traded=bm["n_traded"], roi=bm["roi"],
                                     roi_ci_date=bm["roi_ci_date"],
                                     roi_ci_gid=bm["roi_ci_gid"]),
            lt45m_expected=dict(n_opp=ref_lt["n_opp"], n_traded=ref_lt["n_traded"],
                                roi=ref_lt["roi"], roi_ci_date=ref_lt["roi_ci_date"],
                                roi_ci_gid=ref_lt["roi_ci_gid"]),
            lt45m_recomputed=dict(n_opp=pooled["n_opp"], n_traded=pooled["n_traded"],
                                  roi=pooled["roi"], roi_ci_date=pooled["roi_ci_date"],
                                  roi_ci_gid=pooled["roi_ci_gid"]),
        )
        for k in ["baseline", "lt45m"]:
            e = repro[fname][k + "_expected"]
            r = repro[fname][k + "_recomputed"]
            assert e["n_opp"] == r["n_opp"] and e["n_traded"] == r["n_traded"], f"FBQ-312 {fname} {k} n mismatch"
            assert abs(e["roi"] - r["roi"]) < 1e-8, f"FBQ-312 {fname} {k} ROI mismatch"
        log(f"FBQ-312 {fname} reproduction exact: baseline n_tr={bm['n_traded']} ROI={bm['roi']:.6f}; "
            f"lt45m n_tr={pooled['n_traded']} ROI={pooled['roi']:.6f}")

        slices = {}
        for grp, vals in SLICE_GROUPS.items():
            for v in vals:
                key = f"{grp}={v}"
                cm = eval_mask(opp, masks[key], f"NBA|{fname}|{key}", all_tests,
                               seed_off=200)
                cm["group"] = grp
                cm["value"] = v
                slices[key] = cm
        for key in COMBOS:
            cm = eval_mask(opp, masks[key], f"NBA|{fname}|combo={key}", all_tests,
                           seed_off=300)
            cm["group"] = "combo"
            cm["value"] = key
            slices[f"combo={key}"] = cm

        contrasts = {}
        for cname, a, b in CONTRASTS:
            lab = f"NBA|{fname}|contrast|{cname}"
            contrasts[cname] = paired_contrast(
                opp, masks[f"{SLICE_GROUPS_KEYS[a]}"],
                masks[f"{SLICE_GROUPS_KEYS[b]}"], lab, all_tests, seed_off=400)
        for key in COMBOS:
            lab = f"NBA|{fname}|isolation|{key}|vs_pooled_lt45m"
            cp = paired_contrast(opp, masks[key] & opp["trade"].to_numpy(bool),
                                 opp["trade"].to_numpy(bool), lab, all_tests, seed_off=500)
            test_ids = test["leg_id"].to_numpy()
            opp_ids = opp["leg_id"].to_numpy()
            opp_t = opp["trade"].to_numpy(bool)
            opp_mask = masks[key] & opp_t
            map_cp = dict(zip(opp_ids, np.where(opp_mask, opp["profit"].to_numpy(float), 0.0)))
            map_cc = dict(zip(opp_ids, np.where(opp_mask, opp["cap"].to_numpy(float), 0.0)))
            full_cp = pd.Series(test_ids).map(map_cp).fillna(0.0).to_numpy(float)
            full_cc = pd.Series(test_ids).map(map_cc).fillna(0.0).to_numpy(float)
            lab2 = f"NBA|{fname}|isolation|{key}|vs_allwindow_baseline"
            cfull = paired_contrast_arrays(
                full_cp, full_cc,
                np.where(base["trade"].to_numpy(bool), base["profit"].to_numpy(float), 0.0),
                np.where(base["trade"].to_numpy(bool), base["cap"].to_numpy(float), 0.0),
                test["date_et"].astype(str).to_numpy(),
                test["gid"].astype(str).to_numpy(), lab2, all_tests, seed_off=600)
            cp["vs_allwindow_baseline"] = cfull
            contrasts[f"isolation_{key}_vs_pooled"] = cp

        stress = {}
        pe = opp["p_entry"].to_numpy(float)
        mk = opp["markup"].to_numpy(float)
        for gname in ["q50", "q75", "q90"]:
            gq = gap_q[gname] / 100.0
            for mode in ["replace", "add_extra"]:
                ask_s = pe + gq if mode == "replace" else np.clip(pe + mk + max(0.0, gq - gap_q["q50"] / 100.0), 0.01, 0.99)
                lab = f"NBA|{fname}|stress|pooled|gap_{gname}_{mode}"
                stress[lab] = stress_ask(opp, ask_s, lab, F.taker_fee, all_tests,
                                         seed_off=700 + (0 if mode == "replace" else 20))
        mk_ask = np.clip(pe + gap_q["q50"] / 100.0, 0.01, 0.99)
        lab_m = f"NBA|{fname}|stress|pooled|maker_gap_q50_replace"
        stress[lab_m] = stress_ask(opp, mk_ask, lab_m, F.maker_fee, all_tests,
                                   seed_off=740, register=False)
        stress["pooled_gap_crit_c"] = pooled["gap_crit_c"]
        cush = (opp["p_low"].to_numpy(float) - opp["ask_used"].to_numpy(float)
                - opp["fee"].to_numpy(float)) * 100.0
        cush = cush[opp["trade"].to_numpy(bool)]
        stress["cushion_cents"] = dict(n=int(len(cush)),
                                       median=float(np.median(cush)) if len(cush) else None,
                                       q25=float(np.quantile(cush, .25)) if len(cush) else None,
                                       q75=float(np.quantile(cush, .75)) if len(cush) else None)
        stress["subregime_q50_replace"] = {}
        for key in ["side=NO", "side=YES", "book_liquidity=thin_nbooks_le4",
                    "book_liquidity=liquid_nbooks_ge7", "NO_x_thin",
                    "NO_x_thin_x_highvar"]:
            mask_key = key if key in masks else "combo=" + key
            sub = opp.iloc[np.flatnonzero(masks[mask_key])]
            pe_s = sub["p_entry"].to_numpy(float)
            ask_s = np.clip(pe_s + gap_q["q50"] / 100.0, 0.01, 0.99)
            lab = f"NBA|{fname}|stress|{mask_key}|gap_q50_replace"
            stress["subregime_q50_replace"][key] = stress_ask(
                sub, ask_s, lab, F.taker_fee, all_tests, seed_off=800)
            stress["subregime_q50_replace"][key]["gap_crit_c"] = F.gap_crit_calc(
                pe_s, sub["p_low"].to_numpy(float), sub["hit"].to_numpy(float))

        coverage = dict(
            n_opp=int(len(opp)), n_has_open=int(np.isfinite(opp["dp_late"]).sum()),
            n_high_move=int((opp["late_move_dp_late"] == "high_move_ge2pp").sum()),
            n_static=int((opp["late_move_dp_late"] == "static_lt2pp").sum()),
            n_books_dist={str(int(k)): int(v) for k, v in
                          opp["n_books"].value_counts().sort_index().items()},
            markup_mean_c=float(opp["markup"].mean() * 100.0),
            markup_q50_c=float(np.median(opp["markup"]) * 100.0),
            markup_zero_frac=float((opp["markup"] == 0).mean()),
            entry_minus_fair_by_book={
                "thin_le4": float((opp.loc[opp["n_books"] <= 4, "p_entry"]
                                   - opp.loc[opp["n_books"] <= 4, "fair"]).mean() * 100.0),
                "mid_5_6": float((opp.loc[(opp["n_books"] >= 5) & (opp["n_books"] <= 6), "p_entry"]
                                  - opp.loc[(opp["n_books"] >= 5) & (opp["n_books"] <= 6), "fair"]).mean() * 100.0),
                "liquid_ge7": float((opp.loc[opp["n_books"] >= 7, "p_entry"]
                                     - opp.loc[opp["n_books"] >= 7, "fair"]).mean() * 100.0),
            },
            entry_minus_fair_by_side={str(s): float((opp.loc[opp["side"] == s, "p_entry"]
                                                     - opp.loc[opp["side"] == s, "fair"]).mean() * 100.0)
                                      for s in ["YES", "NO"]},
        )
        fold_out[fname] = dict(model_diag=diag, reproduction=repro[fname],
                               baseline_all=bm, pooled_lt45m=pooled,
                               slices=slices, contrasts=contrasts,
                               stress=stress, coverage=coverage)
        log(f"  {fname}: thin n_tr={slices['book_liquidity=thin_nbooks_le4']['n_traded']} "
            f"liquid n_tr={slices['book_liquidity=liquid_nbooks_ge7']['n_traded']} "
            f"NO n_tr={slices['side=NO']['n_traded']} YES n_tr={slices['side=YES']['n_traded']}")

    fwd = F.load_forward(None, None)
    f3 = run_f3(d, fwd, gap_q, all_tests)

    tests = [(l, p) for l, p in all_tests
             if p is not None and isinstance(p, (int, float, np.floating, np.integer))
             and np.isfinite(p)]
    labels = [t[0] for t in tests]
    pvals = np.array([t[1] for t in tests], float)
    qb = F.bh_q(pvals)
    qh = F.holm_q(pvals)
    mult = {labels[i]: dict(p=float(pvals[i]), q_bh=float(qb[i]), q_holm=float(qh[i]))
            for i in range(len(labels))}
    attach_q(fold_out, f3, mult)

    edge_gate, fix_gate, stress_gate = evaluate_gates(fold_out)
    verdict = "EDGE" if edge_gate else ("DEPLOYABLE FIX" if fix_gate else "NO EDGE")
    log(f"GATES EDGE={edge_gate} DEPLOYABLE_FIX={fix_gate} STRESS_ROBUST={stress_gate} verdict={verdict}")

    out = dict(
        study_id="FBQ-338",
        title=("Diagnosing NBA <45m (+0.73%/+1.49% FBQ-312) vs NFL <1h (+10.8%/+15.3% FBQ-311): "
               "Sub-Regime Forensics on NO-Side, B2B/Line-Uncertainty, High-Variance Stats & Thin Books"),
        timestamp=datetime.now(timezone.utc).isoformat(),
        verdict=verdict, edge=bool(edge_gate), deployable_fix=bool(fix_gate),
        stress_robust_edge=bool(stress_gate),
        stress_robust_cells=stress_gate,
        edge_cells=edge_gate, deployable_fix_cells=fix_gate,
        seeds=dict(seed=SEED, bootstrap_B=B_BOOT),
        data_audit=dict(
            odds_hist_uri=f"file:{DB}?mode=ro",
            inputs=["fs_parlay_legs.parquet", "fs_parlay_part_nba_2023-24_scored.parquet",
                    "fs_parlay_forward_legs.parquet", "fs_nba_base.parquet",
                    "data/odds_hist.db (mode=ro)"],
            folds=FOLDS, excluded_bad_dates=sorted(F.BAD_MD),
            reproduction_source="fbq312_late_lineup_conformal_abstain_residual_logit_nba_nhl_port.json",
            window="0 < hours_to_tip < 0.75 (NBA lt45m)",
            zone_filter=f"p_prior and ask in [{F.P_LO}, {F.P_HI}] (FBQ-312 exact)",
            gate=("FBQ-296 split-conformal one-sided 90% lower bound p_low minus window ask "
                  "(p_entry + leg ask-over-fair markup) minus exact taker fee >= 0"),
            fees=("taker ceil(0.07*p*(1-p)*100)/100; maker stress ceil(0.0175*p*(1-p)*100)/100"),
            slice_definitions=dict(
                side="YES/NO side of leg",
                stat_variance="high_var_3pm_ast={tpm,ast}; low_var_pts_reb={pts,reb}",
                book_liquidity="n_books <=4 thin, 5-6 mid, >=7 liquid from <45m snapshot group",
                rest_uncertainty="b2b_0day_rest=(f_b2b==1)|(f_rest_days==0); rested_2plus_days=f_rest_days>=2; one_day_rest=f_rest_days==1",
                late_move_dp_late="|100*(p_entry(<45m consensus nv) - p_open(earliest >=45m snapshot nv, exact line key))| >= 2pp; no_open_snapshot when absent",
                quote_deviation="full-coverage secondary proxy |100*(p_entry - fair)| >= 2pp",
            ),
            nba_real_gap=gap_stat,
            reproduction_verified=repro,
        ),
        fold_results=fold_out,
        f3_zero_refit=f3,
        multiplicity_family_size=len(labels),
        bh_q_le_05=int(np.sum(qb <= 0.05)),
        holm_q_le_05=int(np.sum(qh <= 0.05)),
        min_bh_q=float(np.min(qb)) if len(qb) else None,
        multiplicity=mult,
        limitations=[
            "Historical entry asks are consensus no-vig snapshot probabilities plus recorded Kalshi ask-over-fair markup, not executable Kalshi order-book asks; thin-book snapshots with zero leg markup have an artificial discount versus fair.",
            "Exact dp_late requires an earlier >=45m snapshot on the same (event_id, market, player, line) key and is available for only ~2.7% of matched opportunities (F1 1079, F2 2134); full-coverage quote_deviation relative to fair is reported separately as a non-strict proxy.",
            "F3 Dec-2026 forward parquet has ask == fair (zero markup), so F3 zero-refit base ROI is optimistic; empirical NBA gap stress is reported on F3 as well.",
            "Costs use exact Kalshi taker fee and maker stress; no liquidity/depth haircut is applied.",
            "BH and Holm are applied across the full family of all tested p-values, not subset-only.",
        ],
    )
    out = clean(out)
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=2)
    write_report(out)
    append_master(out)
    work_dir = os.path.join(HERE, "fbq312_work")
    if os.path.isdir(work_dir) and not os.listdir(work_dir):
        os.rmdir(work_dir)
    log("done. verdict=", verdict)


SLICE_GROUPS_KEYS = {
    "YES": "side=YES", "NO": "side=NO",
    "high_var_3pm_ast": "stat_variance=high_var_3pm_ast",
    "low_var_pts_reb": "stat_variance=low_var_pts_reb",
    "thin_nbooks_le4": "book_liquidity=thin_nbooks_le4",
    "liquid_nbooks_ge7": "book_liquidity=liquid_nbooks_ge7",
    "b2b_0day_rest": "rest_uncertainty=b2b_0day_rest",
    "rested_2plus_days": "rest_uncertainty=rested_2plus_days",
    "high_move_ge2pp": "late_move_dp_late=high_move_ge2pp",
    "static_lt2pp": "late_move_dp_late=static_lt2pp",
}


def paired_contrast_arrays(pa, ca, pb, cb, dates, gids, label, all_tests, seed_off=0):
    dd = F.paired_boot(pa, ca, pb, cb, dates, seed=label_seed(label, seed_off + 1))
    dg = F.paired_boot(pa, ca, pb, cb, gids, seed=label_seed(label, seed_off + 2))
    res = dict(roi_diff=dd["roi_diff"], roi_diff_ci_date=dd["roi_diff_ci"],
               roi_diff_p_date=dd["roi_diff_p"],
               roi_diff_ci_gid=dg["roi_diff_ci"], roi_diff_p_gid=dg["roi_diff_p"])
    if dd["roi_diff_p"] is not None:
        all_tests.append((f"{label}|delta_date", dd["roi_diff_p"]))
    if dg["roi_diff_p"] is not None:
        all_tests.append((f"{label}|delta_gid", dg["roi_diff_p"]))
    return res


def run_f3(d, fwd, gap_q, all_tests):
    train = d.copy()
    test = fwd[fwd["sport"] == "NBA"].copy().reset_index(drop=True)
    assert len(test) > 0
    assert str(train["date"].max()) < str(test["date"].min())
    assert len(set(train["gid"]) & set(test["gid"])) == 0
    predict, diag = F.fit_conformal_model(train, F.COMMON, SEED + 900 + len("NBA"))
    p_iso, p_low = predict(test)
    test["p_iso"] = p_iso
    test["p_low"] = p_low
    test["ask_used"] = test["ask"].to_numpy(float)
    test["fee"] = F.taker_fee(test["ask_used"].to_numpy(float))
    test["trade"] = (p_low - test["ask_used"] - test["fee"]) >= 0.0
    test["profit"] = np.where(test["trade"],
                              test["hit"].to_numpy(float) - test["ask_used"] - test["fee"], 0.0)
    test["cap"] = np.where(test["trade"], test["ask_used"] + test["fee"], 0.0)
    cm = F.cell_metrics(test, "trade", "profit", "cap", "ask_used", "p_iso",
                        seed=SEED + 9000 + len("NBA"))
    cm["gap_crit_c"] = F.gap_crit_calc(test["fair"].to_numpy(float), p_low,
                                       test["hit"].to_numpy(float))
    cm["model_diag"] = diag
    cm["date_min"] = str(test["date"].min())
    cm["date_max"] = str(test["date"].max())
    all_tests.append(("NBA|F3|zero_refit|roi_date", cm["roi_p_date"]))
    all_tests.append(("NBA|F3|zero_refit|roi_gid", cm["roi_p_gid"]))

    stat_map = {"points": "low_var_pts_reb", "rebounds": "low_var_pts_reb",
                "assists": "high_var_3pm_ast", "threes": "high_var_3pm_ast"}
    test["stat_family"] = test["market"].map(stat_map)
    slices = {}
    for side in ["YES", "NO"]:
        s = test[test["side"] == side]
        slices[f"side={side}"] = F.cell_metrics(s, "trade", "profit", "cap", "ask_used",
                                                "p_iso", seed=label_seed(f"F3|{side}", 1))
    for fam in ["high_var_3pm_ast", "low_var_pts_reb"]:
        s = test[test["stat_family"] == fam]
        slices[f"stat_variance={fam}"] = F.cell_metrics(
            s, "trade", "profit", "cap", "ask_used", "p_iso",
            seed=label_seed(f"F3|{fam}", 2))
    stress = {}
    for gname in ["q50", "q75", "q90"]:
        ask_s = np.clip(test["fair"].to_numpy(float) + gap_q[gname] / 100.0, 0.01, 0.99)
        lab = f"NBA|F3|stress|gap_{gname}_replace"
        stress[lab] = stress_ask(test, ask_s, lab, F.taker_fee, all_tests,
                                 seed_off=900 + ["q50", "q75", "q90"].index(gname) * 10)
    cm["slices"] = slices
    cm["stress"] = stress
    cm["ask_minus_fair_max_c"] = float((test["ask"] - test["fair"]).abs().max() * 100.0)
    return cm


def _q(cell, metric):
    return (cell or {}).get(metric)


def attach_q(fold_out, f3, mult):
    def patch(cm, prefix):
        if not isinstance(cm, dict):
            return
        for m in ["roi_date", "roi_gid"]:
            e = mult.get(f"{prefix}|{m}")
            if e is not None:
                cm[f"q_bh_{m}"] = e["q_bh"]
                cm[f"q_holm_{m}"] = e["q_holm"]
    for fn, fr in fold_out.items():
        patch(fr["baseline_all"], f"NBA|{fn}|repro|baseline_all")
        patch(fr["pooled_lt45m"], f"NBA|{fn}|repro|lt45m")
        for key, cm in fr["slices"].items():
            patch(cm, f"NBA|{fn}|{key}")
        for cname, cd in fr["contrasts"].items():
            if cname.startswith("isolation_"):
                k = cname[len("isolation_"):-len("_vs_pooled")]
                for suf, sub in [("vs_pooled_lt45m", cd), ("vs_allwindow_baseline", cd.get("vs_allwindow_baseline", {}))]:
                    for m in ["delta_date", "delta_gid"]:
                        lab = f"NBA|{fn}|isolation|{k}|{suf}|{m}"
                        e = mult.get(lab)
                        if e is not None:
                            sub[f"q_bh_{m}"] = e["q_bh"]
                            sub[f"q_holm_{m}"] = e["q_holm"]
            else:
                for m in ["delta_date", "delta_gid"]:
                    e = mult.get(f"NBA|{fn}|contrast|{cname}|{m}")
                    if e is not None:
                        cd[f"q_bh_{m}"] = e["q_bh"]
                        cd[f"q_holm_{m}"] = e["q_holm"]
        for lab, st in fr["stress"].items():
            if isinstance(st, dict) and "roi_p_date" in st:
                patch(st, lab)
        for key, st in fr["stress"]["subregime_q50_replace"].items():
            patch(st, f"NBA|{fn}|stress|{key}|gap_q50_replace")
    patch(f3, "NBA|F3|zero_refit")
    for lab, st in f3["stress"].items():
        patch(st, lab)


def _cell_pass(cm):
    if cm is None or cm.get("n_traded", 0) < MIN_N or cm.get("roi") is None:
        return False
    dc = cm.get("roi_ci_date") or [None, None]
    gc = cm.get("roi_ci_gid") or [None, None]
    qd = cm.get("q_bh_roi_date")
    qg = cm.get("q_bh_roi_gid")
    if None in (dc[0], gc[0], qd, qg):
        return False
    return dc[0] > 0 and gc[0] > 0 and qd <= 0.05 and qg <= 0.05 and cm["roi"] > 0


def _diff_pass(d):
    if not isinstance(d, dict):
        return False
    dc = d.get("roi_diff_ci_date") or [None, None]
    gc = d.get("roi_diff_ci_gid") or [None, None]
    qd = d.get("q_bh_delta_date")
    qg = d.get("q_bh_delta_gid")
    if None in (dc[0], gc[0], qd, qg):
        return False
    return dc[0] > 0 and gc[0] > 0 and qd <= 0.05 and qg <= 0.05 and d.get("roi_diff", 0) > 0


def evaluate_gates(fold_out):
    edge, fix, stress_robust = [], [], []
    all_keys = set(fold_out["F1"]["slices"]) & set(fold_out["F2"]["slices"])
    for key in sorted(all_keys):
        c1 = fold_out["F1"]["slices"][key]
        c2 = fold_out["F2"]["slices"][key]
        if _cell_pass(c1) and _cell_pass(c2):
            edge.append(dict(slice=key, F1_roi=c1["roi"], F2_roi=c2["roi"],
                             F1_ci_date=c1["roi_ci_date"], F1_ci_gid=c1["roi_ci_gid"],
                             F2_ci_date=c2["roi_ci_date"], F2_ci_gid=c2["roi_ci_gid"],
                             F1_q_bh_date=c1.get("q_bh_roi_date"),
                             F2_q_bh_date=c2.get("q_bh_roi_date"),
                             F1_q_bh_gid=c1.get("q_bh_roi_gid"),
                             F2_q_bh_gid=c2.get("q_bh_roi_gid")))
    for key in COMBOS:
        k = f"combo={key}"
        d1 = fold_out["F1"]["contrasts"].get(f"isolation_{key}_vs_pooled", {})
        d2 = fold_out["F2"]["contrasts"].get(f"isolation_{key}_vs_pooled", {})
        f1 = d1.get("vs_allwindow_baseline", {})
        f2 = d2.get("vs_allwindow_baseline", {})
        if _diff_pass(f1) and _diff_pass(f2):
            fix.append(dict(isolation=k, F1_roi_diff=f1["roi_diff"],
                            F2_roi_diff=f2["roi_diff"],
                            F1_q_bh_date=f1.get("q_bh_delta_date"),
                            F2_q_bh_date=f2.get("q_bh_delta_date"),
                            F1_q_bh_gid=f1.get("q_bh_delta_gid"),
                            F2_q_bh_gid=f2.get("q_bh_delta_gid")))
        if _diff_pass(d1) and _diff_pass(d2):
            fix.append(dict(isolation=k + "|vs_pooled", F1_roi_diff=d1["roi_diff"],
                            F2_roi_diff=d2["roi_diff"],
                            F1_q_bh_date=d1.get("q_bh_delta_date"),
                            F2_q_bh_date=d2.get("q_bh_delta_date"),
                            F1_q_bh_gid=d1.get("q_bh_delta_gid"),
                            F2_q_bh_gid=d2.get("q_bh_delta_gid")))
    for key in all_keys:
        s1 = fold_out["F1"]["stress"]["subregime_q50_replace"].get(key)
        s2 = fold_out["F2"]["stress"]["subregime_q50_replace"].get(key)
        if (s1 and s2 and s1.get("roi") is not None and s2.get("roi") is not None
                and s1["roi"] > 0 and s2["roi"] > 0
                and (s1.get("roi_ci_date") or [None])[0] is not None
                and s1["roi_ci_date"][0] > 0 and s2["roi_ci_date"][0] > 0
                and s1["roi_ci_gid"][0] > 0 and s2["roi_ci_gid"][0] > 0
                and (s1.get("q_bh_roi_date") or 1) <= 0.05
                and (s2.get("q_bh_roi_date") or 1) <= 0.05
                and (s1.get("q_bh_roi_gid") or 1) <= 0.05
                and (s2.get("q_bh_roi_gid") or 1) <= 0.05):
            stress_robust.append(dict(slice=key, F1_roi=s1["roi"], F2_roi=s2["roi"]))
    return edge, fix, stress_robust


def pct(x):
    return "NA" if x is None or not np.isfinite(x) else f"{100*x:+.2f}%"


def ci(ci_v):
    if not ci_v or ci_v[0] is None:
        return "NA"
    return f"[{ci_v[0]:+.4f}, {ci_v[1]:+.4f}]"


def q4(x):
    return "NA" if x is None else f"{x:.4g}"


def n2(x):
    return "NA" if x is None else f"{x:.2f}"


def write_report(out):
    L = []
    A = L.append
    A("# FBQ-338: NBA <45m Conformal-Abstain Sub-Regime Forensics\n")
    A(f"- **Verdict:** **{out['verdict']}** (EDGE={out['edge']}, DEPLOYABLE_FIX={out['deployable_fix']}, "
      f"STRESS_ROBUST_EDGE={out['stress_robust_edge']})")
    A(f"- **Timestamp:** {out['timestamp']}")
    A(f"- **Bootstrap/multiplicity:** B={out['seeds']['bootstrap_B']} date- and gid-clustered; "
      f"full family={out['multiplicity_family_size']} tests, BH q<=0.05: {out['bh_q_le_05']}, "
      f"Holm q<=0.05: {out['holm_q_le_05']}, min BH q={q4(out['min_bh_q'])}")
    A("- **Data:** read-only `odds_hist.db?mode=ro`, `fs_parlay_legs.parquet`, "
      "`fs_parlay_part_nba_2023-24_scored.parquet`, `fs_parlay_forward_legs.parquet`, "
      "`fs_nba_base.parquet`; F1/F2 F3 chronological, zero gid/date overlap, Nov 28-29 excluded.\n")

    A("## 1. Exact FBQ-312 reproduction\n")
    A("| Fold | Panel | FBQ-312 n_opp/n_tr/ROI | Recomputed n_opp/n_tr/ROI | Match |")
    A("|---|---|---|---|---|")
    for fn, r in out["data_audit"]["reproduction_verified"].items():
        for k in ["baseline", "lt45m"]:
            e, c = r[k + "_expected"], r[k + "_recomputed"]
            A(f"| {fn} | {k} | {e['n_opp']}/{e['n_traded']}/{pct(e['roi'])} | "
              f"{c['n_opp']}/{c['n_traded']}/{pct(c['roi'])} | EXACT |")
    A("")

    A("## 2. Sub-regime decomposition (FBQ-312 <45m conformal gate, taker fee)\n")
    A("| Fold | Slice | n_opp | n_traded | ROI | Date CI95 | Gid CI95 | BH q date/gid | Hit | gap_crit c | Maker ROI |")
    A("|---|---|---:|---:|---:|---|---|---|---:|---:|---:|")
    for fn in ["F1", "F2"]:
        for key, cm in out["fold_results"][fn]["slices"].items():
            qd, qg = cm.get("q_bh_roi_date"), cm.get("q_bh_roi_gid")
            A(f"| {fn} | {key} | {cm['n_opp']} | {cm['n_traded']} | {pct(cm['roi'])} | "
              f"{ci(cm['roi_ci_date'])} | {ci(cm['roi_ci_gid'])} | {q4(qd)}/{q4(qg)} | "
              f"{n2(cm['hit_rate']) if cm['hit_rate'] is not None else 'NA'} | "
              f"{n2(cm['gap_crit_c'])} | {pct((cm.get('maker_stress') or {}).get('roi'))} |")
    A("")

    A("## 3. Within-fold paired contrasts (ROI difference, same opportunity rows)\n")
    A("| Fold | Contrast | dROI | Date CI95 | Gid CI95 | BH q date/gid |")
    A("|---|---|---:|---|---|---|")
    for fn in ["F1", "F2"]:
        for cname, cd in out["fold_results"][fn]["contrasts"].items():
            if cname.startswith("isolation_"):
                continue
            A(f"| {fn} | {cname} | {pct(cd['roi_diff'])} | "
              f"{ci(cd['roi_diff_ci_date'])} | {ci(cd['roi_diff_ci_gid'])} | "
              f"{q4(cd.get('q_bh_delta_date'))}/{q4(cd.get('q_bh_delta_gid'))} |")
    A("")

    A("## 4. Isolation strategies (trade only sub-regime) vs pooled <45m and all-window baseline\n")
    A("| Fold | Isolation | dROI vs pooled | BH q date/gid | dROI vs all-window | BH q date/gid |")
    A("|---|---|---:|---|---:|---|")
    for fn in ["F1", "F2"]:
        for key in COMBOS:
            cd = out["fold_results"][fn]["contrasts"].get(f"isolation_{key}_vs_pooled", {})
            cf = cd.get("vs_allwindow_baseline", {})
            A(f"| {fn} | {key} | {pct(cd.get('roi_diff'))} | "
              f"{q4(cd.get('q_bh_delta_date'))}/{q4(cd.get('q_bh_delta_gid'))} | "
              f"{pct(cf.get('roi_diff'))} | "
              f"{q4(cf.get('q_bh_delta_date'))}/{q4(cf.get('q_bh_delta_gid'))} |")
    A("")

    g = out["data_audit"]["nba_real_gap"]
    A("## 5. Empirical NBA ask-fair gap and break-even stress\n")
    A(f"- Source: `{g['source']}`, n={g['n']}, mean={n2(g['mean_c'])}c, "
      f"q25/q50/q75/q90={n2(g['quantiles_c']['q25'])}/{n2(g['quantiles_c']['q50'])}/"
      f"{n2(g['quantiles_c']['q75'])}/{n2(g['quantiles_c']['q90'])}c; "
      f"best-book q50/q75/q90={n2(g['best_book_quantiles_c']['q50'])}/"
      f"{n2(g['best_book_quantiles_c']['q75'])}/{n2(g['best_book_quantiles_c']['q90'])}c.")
    A("| Fold | Scenario | n_traded | ROI | Date CI95 | Gid CI95 | BH q date/gid |")
    A("|---|---|---:|---:|---|---|---|")
    for fn in ["F1", "F2"]:
        st = out["fold_results"][fn]["stress"]
        for lab, s in st.items():
            if not isinstance(s, dict) or "roi" not in s:
                continue
            A(f"| {fn} | {lab.split('|', 3)[-1]} | {s['n_traded']} | {pct(s['roi'])} | "
              f"{ci(s['roi_ci_date'])} | {ci(s['roi_ci_gid'])} | "
              f"{q4(s.get('q_bh_roi_date'))}/{q4(s.get('q_bh_roi_gid'))} |")
    A("")

    A("### Break-even gap_crit and cushion (pooled <45m and key sub-regimes at q50 replace)\n")
    A("| Fold | Cell | gap_crit c | q50-replace ROI | q50-replace CI date | q50-replace BH q date |")
    A("|---|---|---:|---:|---|---|")
    for fn in ["F1", "F2"]:
        fr = out["fold_results"][fn]
        st = fr["stress"]
        A(f"| {fn} | pooled_lt45m | {n2(st['pooled_gap_crit_c'])} | NA | NA | NA |")
        for key, s in st["subregime_q50_replace"].items():
            A(f"| {fn} | {key} | {n2(s['gap_crit_c'])} | {pct(s['roi'])} | "
              f"{ci(s['roi_ci_date'])} | {q4(s.get('q_bh_roi_date'))} |")
    A("")

    A("## 6. Coverage / ask-proxy audit\n")
    A("| Fold | n_opp | n_has_open | n_high_move | n_static | markup mean c | markup=0 frac | "
      "entry-fair thin/mid/liquid (c) | entry-fair YES/NO (c) |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---|")
    for fn in ["F1", "F2"]:
        c = out["fold_results"][fn]["coverage"]
        ef = c["entry_minus_fair_by_book"]
        es = c["entry_minus_fair_by_side"]
        A(f"| {fn} | {c['n_opp']} | {c['n_has_open']} | {c['n_high_move']} | {c['n_static']} | "
          f"{n2(c['markup_mean_c'])} | {c['markup_zero_frac']:.3f} | "
          f"{n2(ef['thin_le4'])}/{n2(ef['mid_5_6'])}/{n2(ef['liquid_ge7'])} | "
          f"{n2(es['YES'])}/{n2(es['NO'])} |")
    A("")

    A("## 7. F3 Dec-2026 zero-refit sanity (all-window common features)\n")
    f3 = out["f3_zero_refit"]
    A(f"- n={f3['n_opp']}, traded={f3['n_traded']}, base ROI (ask==fair, 0c gap)={pct(f3['roi'])}, "
      f"CI_date={ci(f3['roi_ci_date'])}, CI_gid={ci(f3['roi_ci_gid'])}, "
      f"Brier={f3['cal_all']['brier']:.6f}, gap_crit={n2(f3['gap_crit_c'])}c, "
      f"max |ask-fair|={n2(f3['ask_minus_fair_max_c'])}c.")
    for lab, s in f3["stress"].items():
        A(f"- {lab.split('|')[-1]}: n_traded={s['n_traded']}, ROI={pct(s['roi'])}, "
          f"CI_date={ci(s['roi_ci_date'])}, CI_gid={ci(s['roi_ci_gid'])}, "
          f"qBH={q4(s.get('q_bh_roi_date'))}/{q4(s.get('q_bh_roi_gid'))}.")
    A("")

    A("## 8. Gate verdicts\n")
    A(f"- **EDGE gate:** {out['edge']}; cells={len(out['edge_cells'])}"
      + (": " + ", ".join(c["slice"] for c in out["edge_cells"]) if out["edge_cells"] else ""))
    A(f"- **DEPLOYABLE_FIX gate:** {out['deployable_fix']}; cells={len(out['deployable_fix_cells'])}")
    A(f"- **STRESS-ROBUST EDGE (q50 gap replace):** {out['stress_robust_edge']}; "
      f"cells={len(out['stress_robust_cells'])}")
    A("- Full-family BH/Holm applied to every registered p-value (reproduction, slices, combos, "
      "paired contrasts, isolation deltas, stress, F3); no subset-only correction.\n")

    A("## Limitations\n")
    for lim in out["limitations"]:
        A(f"- {lim}")
    A("")
    with open(OUT_MD, "w") as f:
        f.write("\n".join(L))


def append_master(out):
    g = out["data_audit"]["nba_real_gap"]["quantiles_c"]
    f1 = out["fold_results"]["F1"]["slices"]
    f2 = out["fold_results"]["F2"]["slices"]
    s1 = out["fold_results"]["F1"]["stress"]["subregime_q50_replace"]
    s2 = out["fold_results"]["F2"]["stress"]["subregime_q50_replace"]
    lines = [
        "",
        "## FBQ-338 verified summary (2026-12-23)",
        f"1. **Verdict:** **{out['verdict']}** (EDGE={out['edge']}, DEPLOYABLE_FIX={out['deployable_fix']}, "
        f"STRESS_ROBUST_EDGE={out['stress_robust_edge']}); exact FBQ-312 NBA <45m OOS reproduction "
        "(F1 37476/4502/+0.73%, F2 42594/6486/+1.49%) followed by side/variance/book-count/rest/"
        "late-move sub-regime decomposition under B=1000 date+gid clustered bootstrap and full-family "
        f"BH+Holm over {out['multiplicity_family_size']} tests (BH<=0.05: {out['bh_q_le_05']}, Holm<=0.05: {out['holm_q_le_05']}).",
        f"2. **Nominal sub-regimes:** NO F1/F2={pct(f1['side=NO']['roi'])}/{pct(f2['side=NO']['roi'])} "
        f"(n_tr={f1['side=NO']['n_traded']}/{f2['side=NO']['n_traded']}), YES="
        f"{pct(f1['side=YES']['roi'])}/{pct(f2['side=YES']['roi'])}; thin nbooks<=4="
        f"{pct(f1['book_liquidity=thin_nbooks_le4']['roi'])}/{pct(f2['book_liquidity=thin_nbooks_le4']['roi'])} "
        f"vs liquid nbooks>=7 n_tr={f1['book_liquidity=liquid_nbooks_ge7']['n_traded']}/"
        f"{f2['book_liquidity=liquid_nbooks_ge7']['n_traded']}; b2b_0day="
        f"{pct(f1['rest_uncertainty=b2b_0day_rest']['roi'])}/{pct(f2['rest_uncertainty=b2b_0day_rest']['roi'])}; "
        f"high-dp_late>=2pp coverage n_opp={out['fold_results']['F1']['coverage']['n_high_move']}/"
        f"{out['fold_results']['F2']['coverage']['n_high_move']}.",
        f"3. **Ask-proxy forensics:** entry_minus_fair thin/liquid = "
        f"{out['fold_results']['F2']['coverage']['entry_minus_fair_by_book']['thin_le4']:+.2f}c/"
        f"{out['fold_results']['F2']['coverage']['entry_minus_fair_by_book']['liquid_ge7']:+.2f}c, "
        f"markup=0 fraction={out['fold_results']['F2']['coverage']['markup_zero_frac']:.3f}; "
        f"gap_crit pooled={n2(out['fold_results']['F1']['stress']['pooled_gap_crit_c'])}c/"
        f"{n2(out['fold_results']['F2']['stress']['pooled_gap_crit_c'])}c vs real NBA gap "
        f"q50/q75/q90={n2(g['q50'])}/{n2(g['q75'])}/{n2(g['q90'])}c; q50-replace NO_x_thin ROI="
        f"{pct(s1.get('NO_x_thin', {}).get('roi'))}/{pct(s2.get('NO_x_thin', {}).get('roi'))}.",
        f"4. **F3 / gates:** F3 Dec-2026 zero-refit (ask==fair 0c gap) n={out['f3_zero_refit']['n_opp']}, "
        f"traded={out['f3_zero_refit']['n_traded']}, ROI={pct(out['f3_zero_refit']['roi'])}, "
        f"gap q50 replace ROI={pct(out['f3_zero_refit']['stress']['NBA|F3|stress|gap_q50_replace']['roi'])}; "
        f"EDGE cells={len(out['edge_cells'])}, DEPLOYABLE_FIX cells={len(out['deployable_fix_cells'])}, "
        f"STRESS_ROBUST cells={len(out['stress_robust_cells'])}.",
        "5. **Artifacts:** `fbq338_nba_late_window_conformal_subregime_forensics.py/.json/.md`; "
        "read-only parquets + read-only odds_hist URI, no raw prediction dumps, no bets/APIs/secrets/"
        "live processes, no git commit/push.",
    ]
    with open(MASTER) as f:
        existing = f.read()
    if "## FBQ-338 verified summary" in existing:
        return
    with open(MASTER, "a") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
