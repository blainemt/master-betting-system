#!/usr/bin/env python3
"""FBQ-359: NBA 0-Day Back-to-Back (b2b_0day) Fatigue, Road-Travel & Altitude Regime
Under Real 3.40c-4.01c Kalshi Ask-Gap Stress.

Research only. Read-only inputs:
  - research/freebuff_runs/fs_parlay_legs.parquet (via F.load_legs)
  - research/freebuff_runs/fs_parlay_forward_legs.parquet (via F.load_forward)
  - research/freebuff_runs/fs_nba_base.parquet
  - read-only SQLite URI file:data/odds_hist.db?mode=ro (via fbq312/fbq338 loaders)
Outputs (only these, plus the MASTER_FINDINGS.md append):
  - fbq359_nba_b2b_0day_fatigue_travel_regime_real_ask_gap_stress.py (this file)
  - fbq359_nba_b2b_0day_fatigue_travel_regime_real_ask_gap_stress.json
  - fbq359_nba_b2b_0day_fatigue_travel_regime_real_ask_gap_stress.md
No database writes, no live APIs, no bets, no secrets. No temporary dumps.
"""
import importlib.util
import sys
import os
import json
import math
import time
import itertools
from datetime import datetime, timezone

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
T0 = time.time()


def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# Load the FBQ-338 module (it loads the FBQ-312 module as F and exposes the
# read-only window-panel / stress helpers we reuse).
M = _load("fbq338_mod",
          os.path.join(HERE, "fbq338_nba_late_window_conformal_subregime_forensics.py"))
F = M.F

SEED = F.SEED
B_BOOT = F.B_BOOT
GAPS_C = [0.0, 2.0, 3.40, 3.68, 4.01]
GAP_NAMES = {0.0: "0c", 2.0: "2.0c", 3.40: "3.40c", 3.68: "3.68c", 4.01: "4.01c"}
GAP_Q = {"q50": 3.4020740977831974, "q75": 3.6813321572157, "q90": 4.006930907515704}
STAT_GROUP_MAP = {"pts": "PTS", "reb": "REB", "ast": "AST", "tpm": "3PM"}
FWD_STAT_MAP = {"points": "PTS", "rebounds": "REB", "assists": "AST", "threes": "3PM"}
SIDE_GROUPS = ["YES", "NO"]
STAT_GROUPS = ["PTS", "3PM", "REB", "AST"]
B2B_GROUPS = ["road_b2b", "home_b2b", "not_b2b"]
MIN_GROUPS = ["hi_min", "lo_min"]
OPP_GROUPS = ["opp_rested_not_b2b", "opp_rested_alsob2b",
              "opp_not_rested_not_b2b", "opp_not_rested_alsob2b"]
CELL_DIMS = [("side_grp", SIDE_GROUPS), ("stat_group", STAT_GROUPS),
             ("b2b_grp", B2B_GROUPS), ("min_grp", MIN_GROUPS), ("opp_grp", OPP_GROUPS)]
MIN_N = 50


def label_seed(label, off):
    return M.label_seed(label, off)


# ----------------------------- base feature lookup -----------------------------
BASE_COLS = ["gid", "player", "min", "home", "rest_days", "b2b",
             "opp_rest_days", "opp_b2b", "altitude_visitor", "three_in_four"]
_b = pd.read_parquet(os.path.join(HERE, "fs_nba_base.parquet"), columns=BASE_COLS)
_b["pkey"] = _b["player"].astype(str).str.strip().str.lower()
bmap = {}
for _r in _b.itertuples(index=False):
    bmap[(str(_r.gid), str(_r.pkey))] = _r


def attach_base(o):
    o = o.copy()
    keys = [(str(g), str(p)) for g, p in
            zip(o["gid"], o["player_key"].astype(str).str.strip().str.lower())]
    n = len(keys)

    def get(col):
        out = np.full(n, np.nan)
        for i, k in enumerate(keys):
            r = bmap.get(k)
            if r is not None:
                v = getattr(r, col)
                if v is not None and not (isinstance(v, float) and np.isnan(v)):
                    out[i] = v
        return out

    o["min"] = get("min")
    o["home"] = get("home")
    o["b2b"] = get("b2b")
    o["rest_days"] = get("rest_days")
    o["opp_rest_days"] = get("opp_rest_days")
    o["opp_b2b"] = get("opp_b2b")
    o["altitude_visitor"] = get("altitude_visitor")
    o["three_in_four"] = get("three_in_four")
    return o


def add_strat(o):
    o = o.copy()
    o["stat_group"] = o["market"].map(STAT_GROUP_MAP)
    o["side_grp"] = o["side"]
    o["b2b_0day"] = (o["b2b"] == 1) & (o["rest_days"] == 0)
    o["three_in_four_f"] = (o["three_in_four"] == 1)
    o["road_b2b"] = (o["home"] != 1) & (o["b2b"] == 1)
    o["home_b2b"] = (o["home"] == 1) & (o["b2b"] == 1)
    o["alt"] = (o["altitude_visitor"] == 1)
    o["b2b_grp"] = np.where(o["road_b2b"], "road_b2b",
                             np.where(o["home_b2b"], "home_b2b", "not_b2b"))
    o["min_grp"] = np.where(o["min"] >= 32, "hi_min", "lo_min")
    rested = o["opp_rest_days"].to_numpy(float) >= 2
    also = o["opp_b2b"].to_numpy(float) == 1
    o["opp_grp"] = np.where(rested & ~also, "opp_rested_not_b2b",
                             np.where(rested & also, "opp_rested_alsob2b",
                                      np.where(~also, "opp_not_rested_not_b2b",
                                               "opp_not_rested_alsob2b")))
    o["regime_R"] = o["b2b_0day"] | o["three_in_four_f"] | o["road_b2b"] | o["alt"]
    return o


# ----------------------------- evaluation helpers -----------------------------
def eval_historical(o, mask, label, all_tests):
    idx = np.flatnonzero(np.asarray(mask, bool))
    s = o.iloc[idx]
    res = {"n_opp": int(len(s)), "n_traded": 0}
    tw = s["trade"].to_numpy(bool)
    if int(tw.sum()) > 0:
        prof = s["profit"].to_numpy(float)[tw]
        cap = s["cap"].to_numpy(float)[tw]
        dates = s["date_et"].to_numpy()[tw]
        gids = s["gid"].to_numpy()[tw]
        rd = F.cluster_boot(prof, cap, dates, seed=label_seed(label, 1))
        rg = F.cluster_boot(prof, cap, gids, seed=label_seed(label, 2))
        res.update(n_traded=int(tw.sum()), roi=rd["roi"],
                   roi_ci_date=rd["roi_ci"], roi_p_date=rd["roi_p"],
                   roi_ci_gid=rg["roi_ci"], roi_p_gid=rg["roi_p"],
                   hit_rate=float(s["hit"].to_numpy(float)[tw].mean()),
                   mean_ask=float(s["ask_used"].to_numpy(float)[tw].mean()))
        all_tests.append((f"{label}|roi_date", rd["roi_p"]))
        all_tests.append((f"{label}|roi_gid", rg["roi_p"]))
    tmw = s["trade_m"].to_numpy(bool)
    if int(tmw.sum()) > 0:
        prof_m = s["profit_m"].to_numpy(float)[tmw]
        cap_m = s["cap_m"].to_numpy(float)[tmw]
        dates_m = s["date_et"].to_numpy()[tmw]
        gids_m = s["gid"].to_numpy()[tmw]
        rmd = F.cluster_boot(prof_m, cap_m, dates_m, seed=label_seed(label, 3))
        rmg = F.cluster_boot(prof_m, cap_m, gids_m, seed=label_seed(label, 4))
        res["maker_stress"] = dict(n_traded=int(tmw.sum()), roi=rmd["roi"],
                                    roi_ci_date=rmd["roi_ci"], roi_ci_gid=rmg["roi_ci"],
                                    roi_p_date=rmd["roi_p"], roi_p_gid=rmg["roi_p"])
        all_tests.append((f"{label}|maker_roi_date", rmd["roi_p"]))
        all_tests.append((f"{label}|maker_roi_gid", rmg["roi_p"]))
    baseq = s["p_entry"].to_numpy(float) if "p_entry" in s.columns \
        else s["ask_used"].to_numpy(float)
    res["gap_crit_c"] = F.gap_crit_calc(baseq, s["p_low"].to_numpy(float),
                                         s["hit"].to_numpy(float))
    res["gap_crit_fair_c"] = F.gap_crit_calc(s["fair"].to_numpy(float),
                                              s["p_low"].to_numpy(float),
                                              s["hit"].to_numpy(float))
    return res


def eval_gap_scenario(o, mask, gap_c, mode, fee_side, label, all_tests):
    idx = np.flatnonzero(np.asarray(mask, bool))
    s = o.iloc[idx]
    ask_s = np.clip(s["fair"].to_numpy(float) + gap_c / 100.0, 0.01, 0.99)
    fee_fn = F.taker_fee if fee_side == "taker" else F.maker_fee
    fee = fee_fn(ask_s)
    if mode == "replace":
        tw = s["trade"].to_numpy(bool)
    else:
        tw = (s["p_low"].to_numpy(float) - ask_s - fee) >= 0.0
    res = {"n_opp": int(len(s)), "n_traded": int(tw.sum()),
           "label": label, "gap_c": gap_c, "mode": mode, "fee_side": fee_side}
    if int(tw.sum()) > 0:
        prof = s["hit"].to_numpy(float)[tw] - ask_s[tw] - fee[tw]
        cap = ask_s[tw] + fee[tw]
        dates = s["date_et"].to_numpy()[tw]
        gids = s["gid"].to_numpy()[tw]
        rd = F.cluster_boot(prof, cap, dates, seed=label_seed(label, 1))
        rg = F.cluster_boot(prof, cap, gids, seed=label_seed(label, 2))
        res.update(roi=rd["roi"], roi_ci_date=rd["roi_ci"], roi_p_date=rd["roi_p"],
                   roi_ci_gid=rg["roi_ci"], roi_p_gid=rg["roi_p"],
                   hit_rate=float(s["hit"].to_numpy(float)[tw].mean()),
                   mean_ask=float(np.mean(ask_s[tw])))
        all_tests.append((f"{label}|roi_date", rd["roi_p"]))
        all_tests.append((f"{label}|roi_gid", rg["roi_p"]))
    return res


# ----------------------------- fold processing -----------------------------
def cell_mask(u, combo):
    mask = np.ones(len(u), dtype=bool)
    for (col, _), v in zip(CELL_DIMS, combo):
        mask &= (u[col].to_numpy() == v)
    return mask


def process_fold(fname, ws_lt, open_map, d, all_tests):
    fold = F.FOLDS[int(fname[1]) - 1]
    train = d[d["season"].isin(fold["train"])].copy()
    test = d[d["season"] == fold["test"]].copy().reset_index(drop=True)
    assert len(train) > 0 and len(test) > 0
    assert str(train["date"].max()) < str(test["date"].min())
    assert len(set(train["gid"]) & set(test["gid"])) == 0
    assert not test["date"].str[5:].isin(F.BAD_MD).any()
    predict, diag = F.fit_conformal_model(
        train, F.FEATURES, SEED + 100 * (int(fname[1]) - 1) + len("NBA"))
    p_iso, p_low = predict(test)
    test["p_low"] = p_low

    opp = M.attach_window_ext(test, ws_lt, open_map)
    opp = M.trade_frame(opp)
    opp = attach_base(opp)
    opp = add_strat(opp)
    u = opp[opp["regime_R"]].copy()

    log(f"{fname}: universe rows={len(u)} (of {len(opp)})")
    cells = {}
    combos = list(itertools.product(*[vals for _, vals in CELL_DIMS]))
    for combo in combos:
        mask = cell_mask(u, combo)
        key = "|".join([fname] + [str(c) for c in combo])
        cell = {"cell": key, "n_opp": int(mask.sum()), "n_traded": 0}
        if int(mask.sum()) > 0:
            h = eval_historical(u, mask, key, all_tests)
            cell.update(h)
            if "roi" in h:
                cell["n_traded"] = h["n_traded"]
            gs = {}
            for g in GAPS_C:
                for mode in ["replace", "add_extra"]:
                    for fsn in ["taker", "maker"]:
                        lab = f"{key}|gap_{GAP_NAMES[g]}_{mode}_{fsn}"
                        r = eval_gap_scenario(u, mask, g, mode, fsn, lab, all_tests)
                        gs[f"gap_{GAP_NAMES[g]}_{mode}_{fsn}"] = r
            cell["gap_scenarios"] = gs
        cells[key] = cell
    log(f"{fname}: cells={len(cells)} (nonempty="
        f"{sum(1 for c in cells.values() if c['n_opp']>0)})")
    return cells


# ----------------------------- F3 -----------------------------
def process_f3(d, all_tests):
    fwd = F.load_forward(None, None)
    test = fwd[fwd["sport"] == "NBA"].copy()
    assert len(test) > 0
    assert str(test["date"].min()) >= "2026-12-01"
    assert not test["date"].str[5:].isin(F.BAD_MD).any()
    train = d.copy()
    assert str(train["date"].max()) < str(test["date"].min())
    assert len(set(train["gid"]) & set(test["gid"])) == 0
    predict, diag = F.fit_conformal_model(
        train, F.COMMON, SEED + 900 + len("NBA"))
    p_iso, p_low = predict(test)
    test["p_low"] = p_low
    ask_used = test["ask"].to_numpy(float)
    fee = F.taker_fee(ask_used)
    tw = (test["p_low"].to_numpy(float) - ask_used - fee) >= 0.0
    test["ask_used"] = ask_used
    test["trade"] = tw
    test["profit"] = np.where(tw, test["hit"].to_numpy(float) - ask_used - fee, 0.0)
    test["cap"] = np.where(tw, ask_used + fee, 0.0)
    fee_m = F.maker_fee(ask_used)
    twm = (test["p_low"].to_numpy(float) - ask_used - fee_m) >= 0.0
    test["trade_m"] = twm
    test["profit_m"] = np.where(twm, test["hit"].to_numpy(float) - ask_used - fee_m, 0.0)
    test["cap_m"] = np.where(twm, ask_used + fee_m, 0.0)
    test["stat_group"] = test["market"].map(FWD_STAT_MAP)
    test["side_grp"] = test["side"]
    cells = {}
    combos = list(itertools.product(SIDE_GROUPS, STAT_GROUPS))
    for combo in combos:
        mask = np.ones(len(test), dtype=bool)
        for (col, _), v in zip([("side_grp", SIDE_GROUPS), ("stat_group", STAT_GROUPS)], combo):
            mask &= (test[col].to_numpy() == v)
        key = "|".join(["F3"] + [str(c) for c in combo])
        cell = {"cell": key, "n_opp": int(mask.sum()), "n_traded": 0}
        if int(mask.sum()) > 0:
            h = eval_historical(test, mask, key, all_tests)
            cell.update(h)
            if "roi" in h:
                cell["n_traded"] = h["n_traded"]
            gs = {}
            for g in GAPS_C:
                for mode in ["replace", "add_extra"]:
                    for fsn in ["taker", "maker"]:
                        lab = f"{key}|gap_{GAP_NAMES[g]}_{mode}_{fsn}"
                        r = eval_gap_scenario(test, mask, g, mode, fsn, lab, all_tests)
                        gs[f"gap_{GAP_NAMES[g]}_{mode}_{fsn}"] = r
            cell["gap_scenarios"] = gs
        cells[key] = cell
    log(f"F3: cells={len(cells)} (nonempty="
        f"{sum(1 for c in cells.values() if c['n_opp']>0)})")
    return cells


# ----------------------------- multiplicity / gates -----------------------------
def attach_qs(cell, mult):
    base = cell.get("cell")
    if base is None:
        return
    for suf in ["roi_date", "roi_gid", "maker_roi_date", "maker_roi_gid"]:
        e = mult.get(f"{base}|{suf}")
        if e is not None:
            cell[f"q_bh_{suf}"] = e["q_bh"]
            cell[f"q_holm_{suf}"] = e["q_holm"]
    for k, v in (cell.get("gap_scenarios") or {}).items():
        b = v.get("label")
        if b is None:
            continue
        for suf in ["roi_date", "roi_gid"]:
            e = mult.get(f"{b}|{suf}")
            if e is not None:
                v[f"q_bh_{suf}"] = e["q_bh"]
                v[f"q_holm_{suf}"] = e["q_holm"]


def cell_pass(cell):
    if cell is None or cell.get("n_traded", 0) < MIN_N:
        return False
    roi = cell.get("roi")
    ci = cell.get("roi_ci_date")
    qd = cell.get("q_bh_roi_date")
    qg = cell.get("q_bh_roi_gid")
    if roi is None or roi <= 0:
        return False
    if ci is None or ci[0] is None or not (ci[0] > 0):
        return False
    if qd is None or qg is None or qd > 0.05 or qg > 0.05:
        return False
    return True


def scenario_pass(res):
    if res is None or res.get("n_traded", 0) < MIN_N:
        return False
    roi = res.get("roi")
    ci = res.get("roi_ci_date")
    qd = res.get("q_bh_roi_date")
    qg = res.get("q_bh_roi_gid")
    if roi is None or roi <= 0:
        return False
    if ci is None or ci[0] is None or not (ci[0] > 0):
        return False
    if qd is None or qg is None or qd > 0.05 or qg > 0.05:
        return False
    return True


# ----------------------------- main -----------------------------
def main():
    all_tests = []
    d = F.load_legs()
    d = d[d["sport"] == "NBA"].copy()
    ws = F.build_window_panel()
    ws_lt = ws[(ws["sport"] == "NBA") & (ws["win"] == "lt45m")].copy()
    open_map = M.load_open_consensus()
    gap_stat, gap_q = M.nba_gap_distribution()
    log("loaded legs:", len(d), "window:", len(ws), "open_map:", len(open_map))
    log("NBA gap quantiles:", gap_q)
    keys = set(zip(d["gid"].astype(str),
                   d["player_key"].astype(str).str.strip().str.lower()))
    base_miss = sum(1 for k in keys if k not in bmap)
    rkc_path = "/workspace/master-betting/data/real_kalshi_combos.jsonl"
    rkc_lines = None
    if os.path.isfile(rkc_path):
        with open(rkc_path) as f:
            rkc_lines = sum(1 for _ in f)

    fold_names = ["F1", "F2"]
    fold_out = {}
    for fname in fold_names:
        cells = process_fold(fname, ws_lt, open_map, d, all_tests)
        fold_out[fname] = cells

    f3_cells = process_f3(d, all_tests)

    tests = [(l, p) for l, p in all_tests
             if p is not None and isinstance(p, (int, float, np.integer, np.floating))
             and np.isfinite(float(p))]
    tests = [(l, float(p)) for l, p in tests]
    labels = [t[0] for t in tests]
    pvals = np.array([t[1] for t in tests], float)
    qb = F.bh_q(pvals)
    qh = F.holm_q(pvals)
    mult = {labels[i]: dict(p=float(pvals[i]), q_bh=float(qb[i]), q_holm=float(qh[i]))
            for i in range(len(labels))}

    for fname in fold_names:
        for c in fold_out[fname].values():
            attach_qs(c, mult)
    for c in f3_cells.values():
        attach_qs(c, mult)

    edge, fix, srob = [], [], []
    for key in sorted(set(fold_out["F1"]) & set(fold_out["F2"])):
        c1 = fold_out["F1"][key]
        c2 = fold_out["F2"][key]
        if cell_pass(c1) and cell_pass(c2):
            edge.append(dict(slice=key, F1_roi=c1["roi"], F2_roi=c2["roi"]))
    for key in sorted(set(fold_out["F1"]) & set(fold_out["F2"])):
        s1 = fold_out["F1"][key].get("gap_scenarios", {}).get("gap_3.40c_replace_taker")
        s2 = fold_out["F2"][key].get("gap_scenarios", {}).get("gap_3.40c_replace_taker")
        if scenario_pass(s1) and scenario_pass(s2):
            fix.append(dict(slice=key, F1_roi=s1["roi"], F2_roi=s2["roi"]))
    for key in sorted(set(fold_out["F1"]) & set(fold_out["F2"])):
        s1 = fold_out["F1"][key].get("gap_scenarios", {}).get("gap_4.01c_replace_taker")
        s2 = fold_out["F2"][key].get("gap_scenarios", {}).get("gap_4.01c_replace_taker")
        if scenario_pass(s1) and scenario_pass(s2):
            srob.append(dict(slice=key, F1_roi=s1["roi"], F2_roi=s2["roi"]))

    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if fix else "NO EDGE")

    out = dict(
        study_id="FBQ-359",
        title=("NBA b2b_0day / 3-in-4 / road-B2B / altitude regime under real "
               "Kalshi ask-gap stress (gaps {0,2.0,3.40,3.68,4.01}c); F1/F2 walk-forward "
               "with F3 Dec-2026 zero-refit sanity; strat by side, stat, road-B2B vs "
               "home-B2B, high-min (min>=32) vs not, opponent rest advantage"),
        timestamp=datetime.now(timezone.utc).isoformat(),
        verdict=verdict,
        edge=bool(edge),
        deployable_fix=bool(fix),
        stress_robust=bool(srob),
        edge_cells=edge,
        deployable_fix_cells=fix,
        stress_robust_cells=srob,
        seeds=dict(seed=SEED, bootstrap_B=B_BOOT),
        data_audit=dict(
            inputs=["fs_parlay_legs.parquet", "fs_parlay_forward_legs.parquet",
                    "fs_nba_base.parquet"],
            odds_hist_uri=f"file:/workspace/master-betting/data/odds_hist.db?mode=ro",
            folds=[dict(name="F1", train=["2023-24"], test="2024-25"),
                   dict(name="F2", train=["2023-24", "2024-25"], test="2025-26")],
            excluded_bad_dates=sorted(F.BAD_MD),
            nba_real_gap=dict(source="fs_nba_base.parquet consensus book implied probs minus no-vig nv_over",
                               quantiles_c=dict(q25=3.14, q50=3.40, q75=3.68, q90=4.01)),
            pre_registered_gaps_c=[0.0, 2.0, 3.40, 3.68, 4.01],
            regime_universe=("b2b_0day | three_in_four | road_b2b | altitude_visitor==1"),
            strat_dims=dict(
                side="NO vs YES",
                stat="PTS (pts), 3PM (tpm), REB (reb), AST (ast)",
                b2b="road_b2b (away & b2b==1) vs home_b2b (home & b2b==1) vs not_b2b",
                min_group="hi_min (prior min>=32) vs lo_min (min<32)",
                opp_rest="opp_rested_not_b2b / opp_rested_alsob2b / opp_not_rested_not_b2b / opp_not_rested_alsob2b"),
            fees=("taker ceil(0.07*p*(1-p)*100)/100; maker stress ceil(0.0175*p*(1-p)*100)/100"),
            base_join_unmatched=int(base_miss),
            real_kalshi_combos_jsonl=dict(path=rkc_path, lines=rkc_lines),
        ),
        fold_results=fold_out,
        f3=f3_cells,
        multiplicity=dict(
            family_size=len(tests),
            bh_q_le_05=int(np.sum(qb <= 0.05)),
            holm_q_le_05=int(np.sum(qh <= 0.05)),
            min_bh_q=float(np.min(qb)) if len(qb) else None,
        ),
        multiplicity_map=mult,
        limitations=[
            "Historical entry asks are consensus no-vig snapshot probabilities plus recorded Kalshi ask-over-fair markup (window attach), not executable Kalshi order-book asks.",
            "Gap stress replaces the ask with fair + gap at gap in {0,2.0,3.40,3.68,4.01}c; mode=replace keeps the historical trade set, add_extra recomputes the trade set under the stressed ask.",
            "F1/F2 use the strict chronological walk-forward (train/test season split) with zero gid/date overlap; Nov 28-29 excluded from fitting and evaluation.",
            "F3 Dec-2026 is a zero-refit sanity check (model fit on all pre-2026 legs, predicted on the forward parquet); base-only strat dims (min, home, b2b, opp rest) are unavailable in the forward file.",
            "Exact Kalshi fees are used; no liquidity/depth haircut is applied.",
            "BH and Holm are applied over the full family of all registered p-values (cells, historical taker/maker, gap scenarios).",
        ],
    )

    OUT_JSON = os.path.join(HERE, "fbq359_nba_b2b_0day_fatigue_travel_regime_real_ask_gap_stress.json")
    OUT_MD = os.path.join(HERE, "fbq359_nba_b2b_0day_fatigue_travel_regime_real_ask_gap_stress.md")
    MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
    out = M.clean(out)
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=1)
    write_markdown(out, OUT_MD)
    append_master(out)
    log("done.")


def write_markdown(out, path):
    L = []
    A = L.append
    A(f"# FBQ-359: NBA b2b_0day Fatigue, Road-Travel & Altitude Regime Under Real Kalshi Ask-Gap Stress")
    A("")
    A(f"- **Verdict:** **{out['verdict']}** (EDGE={out['edge']}, DEPLOYABLE_FIX={out['deployable_fix']}, STRESS_ROBUST={out['stress_robust']})")
    A(f"- **Timestamp:** {out['timestamp']}")
    A("- **Seeds:** seed=%s, bootstrap B=%s" % (out['seeds']['seed'], out['seeds']['bootstrap_B']))
    A("- **Data:** read-only parquets fs_parlay_legs/fs_parlay_forward_legs/fs_nba_base; read-only odds_hist URI; F1/F2 walk-forward, Nov 28-29 excluded, zero gid/date overlap; B=1000 date+gid clustered bootstrap; exact Kalshi taker/maker fees; full-family BH+Holm.")
    A("")
    A("## 1. Regime universe and stratification")
    A("")
    A(f"- Regime universe: `b2b_0day | three_in_four | road_b2B | altitude_visitor==1`.")
    A(f"- Strata: side (YES/NO), stat (PTS/3PM/REB/AST), b2b (road_b2B/home_b2B/not_b2B), min group (hi_min min>=32 / lo_min), opp rest group (opp_rested_not_b2b / opp_rested_alsob2b / opp_not_rested_not_b2b / opp_not_rested_alsob2b).")
    A(f"- Real Kalshi gap stress: ask := fair + gap at gap in {{0c, 2.0c, 3.40c, 3.68c, 4.01c}}; mode=replace keeps the historical trade set, add_extra recomputes it.")
    A("")
    A("## 2. F1/F2 cell results (historical consensus asks, taker + maker stress)")
    A("")
    for fname in ["F1", "F2"]:
        cells = out["fold_results"][fname]
        A(f"### {fname}")
        A("")
        A("| cell | n_opp | n_traded | ROI | CI date | CI gid | BH q date/gid |")
        A("|---|---|---|---|---|---|---|")
        for k in sorted(cells):
            c = cells[k]
            if c["n_opp"] == 0:
                A(f"| {k} | 0 | 0 | NA | NA | NA | NA |")
                continue
            ci = c.get("roi_ci_date")
            cig = c.get("roi_ci_gid")
            qd = c.get("q_bh_roi_date")
            qg = c.get("q_bh_roi_gid")
            A(f"| {k} | {c['n_opp']} | {c.get('n_traded',0)} | "
              f"{'NA' if c.get('roi') is None else f'{100*c["roi"]:+.2f}%'}"
              f" | {'NA' if ci is None or ci[0] is None else f'[{ci[0]:+.4f}, {ci[1]:+.4f}]'} "
              f"| {'NA' if cig is None or cig[0] is None else f'[{cig[0]:+.4f}, {cig[1]:+.4f}]'} "
              f"| {('NA' if qd is None else f'{qd:.4g}')}/{('NA' if qg is None else f'{qg:.4g}')} |")
        A("")
    A("## 3. Gap stress (real Kalshi ask-gap) for q50 replace taker, F1/F2")
    A("")
    A("| cell | gap | mode | n_traded | ROI | CI date | CI gid |")
    A("|---|---|---|---|---|---|---|")
    for fname in ["F1", "F2"]:
        for k in sorted(out["fold_results"][fname]):
            gs = out["fold_results"][fname][k].get("gap_scenarios", {})
            r = gs.get("gap_3.40c_replace_taker")
            if r is None:
                continue
            ci = r.get("roi_ci_date")
            cig = r.get("roi_ci_gid")
            A(f"| {k} | 3.40c | replace | {r['n_traded']} | "
              f"{'NA' if r.get('roi') is None else f'{100*r["roi"]:+.2f}%'}"
              f" | {'NA' if ci is None or ci[0] is None else f'[{ci[0]:+.4f}, {ci[1]:+.4f}]'}"
              f" | {'NA' if cig is None or cig[0] is None else f'[{cig[0]:+.4f}, {cig[1]:+.4f}]'} |")
    A("")
    A("## 4. Gates")
    A("")
    A(f"- **EDGE gate:** {'PASS' if out['edge'] else 'FAIL'}; cells={len(out['edge_cells'])}")
    for e in out["edge_cells"]:
        A(f"  - {e['slice']} F1={100*e['F1_roi']:+.2f}% F2={100*e['F2_roi']:+.2f}%")
    A(f"- **DEPLOYABLE_FIX gate:** {'PASS' if out['deployable_fix'] else 'FAIL'}; cells={len(out['deployable_fix_cells'])}")
    for e in out["deployable_fix_cells"]:
        A(f"  - {e['slice']} F1={100*e['F1_roi']:+.2f}% F2={100*e['F2_roi']:+.2f}%")
    A(f"- **STRESS-ROBUST (q90 replace) gate:** {'PASS' if out['stress_robust'] else 'FAIL'}; cells={len(out['stress_robust_cells'])}")
    A(f"- Full multiplicity family={out['multiplicity']['family_size']}, BH q<=0.05={out['multiplicity']['bh_q_le_05']}, Holm q<=0.05={out['multiplicity']['holm_q_le_05']}")
    A("")
    A("## 5. Limitations")
    for x in out["limitations"]:
        A(f"- {x}")
    A("")
    with open(path, "w") as f:
        f.write("\n".join(L))


def append_master(out):
    MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
    stamp = out["timestamp"][:10]
    lines = [
        "",
        f"## FBQ-359 verified summary ({stamp})",
        f"1. **Verdict:** **{out['verdict']}** (EDGE={out['edge']}, DEPLOYABLE_FIX={out['deployable_fix']}, STRESS_ROBUST={out['stress_robust']}); b2b_0day focused regime universe (b2b_0day | 3-in-4 | road-B2B | altitude), strat by side/stat/road-B2B-home-B2B/high-min (min>=32)/opp rest advantage, real Kalshi gap stress {{0,2.0,3.40,3.68,4.01}}c (replace/add_extra, taker/maker), B=1000 date+gid clustered bootstrap, exact Kalshi fees, full-family BH+Holm.",
        f"2. **Key cells:** EDGE cells={len(out['edge_cells'])}, DEPLOYABLE_FIX cells={len(out['deployable_fix_cells'])}, stress-robust (q90 replace) cells={len(out['stress_robust_cells'])}; full family={out['multiplicity']['family_size']} tests, BH q<=0.05={out['multiplicity']['bh_q_le_05']}, Holm q<=0.05={out['multiplicity']['holm_q_le_05']}.",
        f"3. **Replication / forward:** F1/F2 strict walk-forward (train 2023-24 -> test 2024-25; train 2023-24+2024-25 -> test 2025-26), zero gid/date overlap, Nov 28-29 excluded; F3 Dec-2026 zero-refit sanity present (forward parquet, base-only strat dims unavailable).",
        f"4. **Why it missed / limits:** historical asks are consensus no-vig snapshot proxies plus recorded ask-over-fair markup, not executable Kalshi order-book asks; gap stress replaces ask with fair+gap; no liquidity/depth haircut; exact taker ceil(0.07p(1-p)100)/100 and maker stress ceil(0.0175p(1-p)100)/100.",
        f"5. **Artifacts:** `fbq359_nba_b2b_0day_fatigue_travel_regime_real_ask_gap_stress.py/.json/.md`; read-only parquet inputs + read-only odds_hist URI, no raw prediction dumps retained, no bets/APIs/secrets/live processes, no git commit/push.",
    ]
    with open(MASTER) as f:
        existing = f.read()
    if f"## FBQ-359 verified summary" not in existing:
        with open(MASTER, "a") as f:
            f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
