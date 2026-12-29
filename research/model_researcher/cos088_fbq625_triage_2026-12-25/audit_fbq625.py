#!/usr/bin/env python3
"""CoS-088: independent CoS-064 / CoS-087 real-RFQ triage of FBQ-625 (paper only, read-only inputs)."""
import collections
import gc
import importlib.util
import json
import math
import os
import pathlib
import re

import numpy as np
import pandas as pd

REPO = pathlib.Path("/workspace/master-betting")
FR = REPO / "research/freebuff_runs"
OUT = REPO / "research/model_researcher/cos088_fbq625_triage_2026-12-25"
STEM = "fbq625_cos088_ap20261225_1620_cross_sport_exact_containment_sgp"
SEED = 20261225
B = 2000
NOV_EXCL = {"11-28", "11-29"}


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def fee(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-12) / 100.0


def boot_roi(y, cost, clusters, B=B, seed=SEED):
    rng = np.random.default_rng(seed)
    uniq, inv = np.unique(clusters, return_inverse=True)
    nc = len(uniq)
    pnl = y - cost
    point = float(pnl.sum() / cost.sum())
    cp = np.bincount(inv, weights=pnl, minlength=nc)
    cc = np.bincount(inv, weights=cost, minlength=nc)
    idx = rng.integers(0, nc, size=(B, nc))
    br = cp[idx].sum(1) / np.maximum(cc[idx].sum(1), 1e-12)
    lo, hi = np.percentile(br, [2.5, 97.5])
    return {"roi": point, "ci95": [float(lo), float(hi)],
            "p_le0": float((np.sum(br <= 0) + 1) / (B + 1)), "n_clusters": int(nc)}


def boot_mean(v, clusters, B=B, seed=SEED):
    rng = np.random.default_rng(seed)
    uniq, inv = np.unique(clusters, return_inverse=True)
    nc = len(uniq)
    cs = np.bincount(inv, weights=v, minlength=nc)
    cn = np.bincount(inv, minlength=nc).astype(float)
    idx = rng.integers(0, nc, size=(B, nc))
    bm = cs[idx].sum(1) / cn[idx].sum(1)
    lo, hi = np.percentile(bm, [2.5, 97.5])
    return {"mean": float(np.mean(v)), "ci95": [float(lo), float(hi)],
            "p_le0": float((np.sum(bm <= 0) + 1) / (B + 1)), "n_clusters": int(nc)}


def boot_ratio(num, den, clusters, B=B, seed=SEED):
    rng = np.random.default_rng(seed)
    uniq, inv = np.unique(clusters, return_inverse=True)
    nc = len(uniq)
    cn = np.bincount(inv, weights=num, minlength=nc)
    cd = np.bincount(inv, weights=den, minlength=nc)
    idx = rng.integers(0, nc, size=(B, nc))
    br = cn[idx].sum(1) / np.maximum(cd[idx].sum(1), 1e-12)
    lo, hi = np.percentile(br, [2.5, 97.5])
    return {"ratio": float(num.sum() / den.sum()), "ci95": [float(lo), float(hi)], "n_clusters": int(nc)}


def allin(prod_ask, m):
    c = np.clip(prod_ask * m, 1e-5, 0.999)
    return c + fee(c)


def roi_at(y, prod_ask, m):
    c = allin(prod_ask, m)
    return float((y - c).sum() / c.sum())


def breakeven(y, prod_ask):
    lo, hi = 0.3, 4.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if roi_at(y, prod_ask, mid) > 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def boot_breakeven(y, prod_ask, clusters, B=B, seed=SEED):
    rng = np.random.default_rng(seed)
    uniq, inv = np.unique(clusters, return_inverse=True)
    nc = len(uniq)
    idx = rng.integers(0, nc, size=(B, nc))
    vals = []
    for row in idx:
        w = np.bincount(row, minlength=nc)[inv].astype(float)
        lo, hi = 0.3, 4.0
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            c = allin(prod_ask, mid)
            if ((y - c) * w).sum() / (c * w).sum() > 0:
                lo = mid
            else:
                hi = mid
        vals.append(0.5 * (lo + hi))
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


# ---------------------------------------------------------------- RFQ audit
EXTRA_CONT_MAP = {
    "KXNBAPRA": {"KXNBAPTS", "KXNBAST", "KXNBAREB", "KXNBA3PT"},
    "KXNBAPTS": {"KXNBA3PT", "KXNBAPRA"},
    "KXNBA3PT": {"KXNBAPTS"},
    "KXNBAST": {"KXNBAPRA"},
    "KXNBAREB": {"KXNBAPRA"},
    "KXNHLPTS": {"KXNHLGOAL", "KXNHLAST", "KXNHLSOG"},
    "KXNHLGOAL": {"KXNHLPTS", "KXNHLSOG"},
    "KXNHLSOG": {"KXNHLPTS", "KXNHLGOAL"},
    "KXNHLAST": {"KXNHLPTS"},
    "KXNFLREC": {"KXNFLRECYDS"},
    "KXNFLRECYDS": {"KXNFLREC"},
    "KXNFLTD": {"KXNFLRECYDS", "KXNFLRSHYDS", "KXNFLREC"},
}


def rfq_audit(F625):
    F = F625.F622
    F.CONT_MAP.update(EXTRA_CONT_MAP)
    rep = F.audit_rfq()  # exact FBQ-625 code path
    raw = [json.loads(l) for l in open(F.COMBOS_JSONL) if l.strip()]
    recs, seen = [], set()
    for idx, r in enumerate(raw):
        price, pk = F.rfq_get_price(r)
        legs = F.rfq_get_legs(r)
        cut, method = None, None
        prod = None
        if price is not None and legs:
            asks = [F.rfq_get_ask(l) for l in legs]
            if all(a is not None for a in asks):
                prod = math.prod(asks)
                if prod > 0:
                    cut, method = price / prod, "price/prod_asks"
        if cut is None and r.get("posted_mult") and r.get("quoted_mult"):
            try:
                cut, method = float(r["posted_mult"]) / float(r["quoted_mult"]), "posted/quoted"
            except Exception:
                pass
        if cut is None:
            continue
        n_legs = len(legs) if legs else (int(r["n_legs"]) if r.get("n_legs") else None)
        if not n_legs or n_legs < 2:
            continue
        date = str(r.get("slate_date") or r.get("date") or r.get("placed_at") or "")[:10]
        mmdd = date[5:10] if len(date) >= 10 else ""
        ingame = bool(r.get("in_game")) or bool(r.get("live")) or bool(r.get("live_ingame")) or (r.get("in_game_legs") or 0) > 0
        src = str(r.get("source") or "") + " " + str(r.get("tag") or "")
        if re.search(r"live|ingame|in_game", src, re.I):
            ingame = True
        sides = [str(l.get("side", "")).lower() for l in legs]
        mix = "YES_YES" if sides and all(s == "yes" for s in sides) else "NO_NO" if sides and all(s == "no" for s in sides) else "MIXED" if sides else "UNK"
        cont = F.rfq_containment(legs) if legs else []
        key = str(r.get("market_ticker") or r.get("rfq_id") or r.get("id") or idx) + "|" + str(round(cut, 6)) + "|" + str(n_legs)
        if key in seen:
            continue
        seen.add(key)
        sports = collections.Counter(F.rfq_ticker_info(l)[0] for l in legs)
        games = set(F.rfq_ticker_info(l)[1] for l in legs)
        recs.append({
            "jsonl_index": idx, "date": date, "mmdd": mmdd, "ingame": ingame, "n_legs": int(n_legs),
            "legs_loaded": len(legs), "price": price, "prod_ask": prod, "raw_cut": float(cut),
            "per_leg_cut": float(cut ** (1.0 / n_legs)), "pair2_cut_rowwise": float(cut ** (2.0 / n_legs)),
            "method": method, "has_containment": bool(cont), "cont_side": cont[0]["side_cat"] if cont else None,
            "overall_mix": mix, "n_cont_pairs": len(cont),
            "cont_types": sorted(set("+".join(sorted((c["pref_a"], c["pref_b"]))) for c in cont)),
            "n_distinct_games": len(games), "series_counts": dict(sports),
            "market_ticker": r.get("market_ticker"),
        })
    pre = [x for x in recs if (not x["ingame"]) and x["mmdd"] not in NOV_EXCL]
    cont = [x for x in pre if x["has_containment"]]
    nl = np.array([x["n_legs"] for x in cont])
    out = {
        "fbq625_codepath_reproduction": {
            "total_rows": rep["total_rows"], "parsed_rows": rep["parsed_rows"], "pregame_rows": rep["pregame_rows"],
            "direct_2leg_pregame_rows": rep["direct_2leg_pregame_rows"], "direct_2leg_detail": rep["direct_2leg_detail"],
            "containment_all": rep["by_subset"]["containment_all"],
            "containment_YES_YES": rep["by_subset"]["containment_YES_YES"],
            "containment_NO_NO": rep["by_subset"]["containment_NO_NO"],
            "empirical_pair_cut_containment_oo": rep["empirical_pair_cut_containment_oo"],
            "empirical_pair_cut_containment_uu": rep["empirical_pair_cut_containment_uu"],
            "constant_canonical_cut": rep["constant_canonical_cut"],
        },
        "independent_recount": {
            "pregame_rows": len(pre), "containment_rows": len(cont),
            "containment_n_legs_min": int(nl.min()), "containment_n_legs_median": float(np.median(nl)),
            "containment_n_legs_max": int(nl.max()),
            "containment_rows_with_n_legs_eq_2": int((nl == 2).sum()),
            "containment_rows_with_n_legs_le_5": int((nl <= 5).sum()),
            "containment_rows_with_n_legs_le_10": int((nl <= 10).sum()),
            "containment_rows_legs_loaded_ne_n_legs": int(sum(x["legs_loaded"] != x["n_legs"] for x in cont)),
            "containment_rows_single_game": int(sum(x["n_distinct_games"] <= 1 for x in cont)),
            "containment_n_legs_sorted": sorted(int(v) for v in nl),
            "containment_raw_cut_median": float(np.median([x["raw_cut"] for x in cont])),
            "pregame_rows_n_legs_le_5": [{"jsonl_index": x["jsonl_index"], "n_legs": x["n_legs"],
                                          "has_containment": x["has_containment"], "date": x["date"]}
                                         for x in pre if x["n_legs"] <= 5],
        },
        "containment_rows": sorted(cont, key=lambda x: x["n_legs"]),
    }
    # Other RFQ logs on disk
    other = {}
    CONT = {"KXNBAPTS": {"KXNBA3PT", "KXNBAPRA"}, "KXNBAPRA": {"KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"},
            "KXNBAREB": {"KXNBAPRA"}, "KXNBAAST": {"KXNBAPRA"}, "KXNBAST": {"KXNBAPRA"},
            "KXNFLREC": {"KXNFLRECYDS", "KXNFLTD"}, "KXNFLRECYDS": {"KXNFLREC", "KXNFLTD"},
            "KXNFLRSHYDS": {"KXNFLTD"}, "KXNFLTD": {"KXNFLRSHYDS", "KXNFLREC", "KXNFLRECYDS"},
            "KXNHLPTS": {"KXNHLGOAL", "KXNHLAST", "KXNHLSOG"}, "KXNHLGOAL": {"KXNHLPTS", "KXNHLSOG"},
            "KXNHLSOG": {"KXNHLPTS", "KXNHLGOAL"}, "KXNHLAST": {"KXNHLPTS"}}

    def cp(a, b):
        a = a[:-4] if a.endswith("PROT") else a
        b = b[:-4] if b.endswith("PROT") else b
        return b in CONT.get(a, set()) or a in CONT.get(b, set())

    def legs_of(r):
        ls = r.get("legs")
        if isinstance(ls, list) and ls and all(isinstance(x, dict) for x in ls):
            return ls
        lf = r.get("legs_file")
        if isinstance(lf, str):
            p = lf if os.path.isabs(lf) else str(REPO / lf)
            if os.path.exists(p):
                x = json.load(open(p))
                if isinstance(x, dict):
                    for k in ("legs", "legs_list", "items"):
                        if isinstance(x.get(k), list):
                            return x[k]
                elif isinstance(x, list):
                    return x
        return []

    def tick(l):
        return str(l.get("ticker") or l.get("market_ticker") or l.get("kalshi_ticker") or "").upper()

    for path in ["data/real_kalshi_combos.jsonl", "data/real_kalshi_combos_backfill.jsonl"]:
        rows = [json.loads(l) for l in open(REPO / path) if l.strip()]
        small, small_cont, two_leg, two_leg_cont = [], 0, 0, 0
        for i, r in enumerate(rows):
            legs = legs_of(r) or (r.get("legs_espn") if isinstance(r.get("legs_espn"), list) else [])
            legs = [l for l in legs if isinstance(l, dict)]
            if not legs or len(legs) > 4:
                continue
            info = []
            for l in legs:
                t = tick(l).split("-")
                info.append((t[0], t[1] if len(t) > 1 else "", t[2] if len(t) > 2 else ""))
            c = 0
            for a in range(len(info)):
                for b in range(a + 1, len(info)):
                    if info[a][1] == info[b][1] and info[a][2] and info[a][2] == info[b][2] and cp(info[a][0], info[b][0]):
                        c += 1
            small.append({"index": i, "n_legs": len(legs), "tickers": [tick(l) for l in legs], "containment_pairs": c})
            small_cont += int(c > 0)
            if len(legs) == 2:
                two_leg += 1
                two_leg_cont += int(c > 0)
        other[path] = {"rows": len(rows), "combos_with_1_to_4_legs_loaded": len(small),
                       "of_which_contain_same_player_containment_pair": small_cont,
                       "two_leg_combos": two_leg, "two_leg_containment_combos": two_leg_cont,
                       "small_combos": small}
    rf = pd.read_csv(REPO / "research/freebuff_runs/rfq_fills.csv")
    nl2 = pd.to_numeric(rf["n_legs"], errors="coerce")
    other["research/freebuff_runs/rfq_fills.csv"] = {
        "rows": int(len(rf)), "min_n_legs": int(nl2.min()),
        "rows_n_legs_le_4": rf.loc[nl2 <= 4, ["slate_date", "tag", "n_legs", "sport_composition"]].to_dict("records"),
    }
    out["other_rfq_logs"] = other
    return out


# ---------------------------------------------------------------- panels
def build_f3(F625):
    F = F625.F622
    pg_all, tg_all, raw_pg = F625.F550.load_combined_box()
    del pg_all, tg_all
    gc.collect()
    con = F.duckdb.connect()
    entry = F.load_f3_nba_legs(con)
    long, cov = F.match_f3_to_box(entry, raw_pg)
    cells = {}
    for m1, m2, base in [("pts", "reb", "same_pr"), ("pts", "ast", "same_pa"),
                         ("reb", "ast", "same_ra"), ("pts", "tpm", "same_pts_tpm")]:
        for side, suf in [("YES", "oo"), ("NO", "uu")]:
            p = F.build_f3_pair(long, m1, m2, side)
            p = p[(p["askA"] >= 0.05) & (p["askA"] <= 0.95) & (p["askB"] >= 0.05) & (p["askB"] <= 0.95)].copy()
            p = p[(p["prod_ask"] > 0) & (p["prod_ask"] < 0.98)].copy()
            p = p[p["is_main_pair"]].copy().reset_index(drop=True)
            cells[f"{base}_{suf}"] = p
    for side, suf in [("YES", "oo"), ("NO", "uu")]:
        p = F625.build_f3_triple(long, "pts", "reb", "ast", side)
        p = p[(p["askA"] >= 0.05) & (p["askA"] <= 0.95) & (p["askB"] >= 0.05) & (p["askB"] <= 0.95) &
              (p["askC"] >= 0.05) & (p["askC"] <= 0.95)].copy()
        p = p[(p["prod_ask"] > 0) & (p["prod_ask"] < 0.98)].copy()
        p = p[p["is_main_pair"]].copy().reset_index(drop=True)
        cells[f"same_pra_{suf}"] = p
    return cells, cov


def build_hist(F625):
    F = F625.F622
    legs = F.load_nba_hist_legs()
    hist = {}
    for m1, m2, base in [("pts", "reb", "same_pr"), ("pts", "ast", "same_pa"),
                         ("reb", "ast", "same_ra"), ("pts", "tpm", "same_pts_tpm")]:
        for side, suf in [("YES", "oo"), ("NO", "uu")]:
            hist[f"{base}_{suf}"] = F.merge_nba_pair(legs, m1, m2, side)
    # PRA triples
    for side, suf in [("YES", "oo"), ("NO", "uu")]:
        parts = []
        for m, tag in [("pts", "A"), ("reb", "B"), ("ast", "C")]:
            x = legs[(legs["market"] == m) & (legs["side"] == side)][["gid", "pid", "date", "season", "fair", "hit"]].copy()
            parts.append(x.rename(columns={"fair": f"fair{tag}", "hit": f"hit{tag}"}))
        t = parts[0].merge(parts[1], on=["gid", "pid", "date", "season"]).merge(parts[2], on=["gid", "pid", "date", "season"])
        t["p_B1"] = np.clip(t["fairA"], 1e-5, 1) * np.clip(t["fairB"], 1e-5, 1) * np.clip(t["fairC"], 1e-5, 1)
        t["y"] = (t["hitA"] > 0.5).astype(int) * (t["hitB"] > 0.5).astype(int) * (t["hitC"] > 0.5).astype(int)
        hist[f"same_pra_{suf}"] = t
    sport = {}
    for sp, m1, m2, base in [("NHL", "player_shots_on_goal", "player_points", "same_sog_pts"),
                             ("NFL", "player_receptions", "player_reception_yds", "same_rec_yds")]:
        lg = F.load_sport_hist(sp, m1, m2)
        lg = lg.drop_duplicates(["gid", "pid", "market", "side", "line"]) if "pid" in lg.columns else lg
        for side, suf in [("YES", "oo"), ("NO", "uu")]:
            sport[f"{sp}|{base}_{suf}"] = (lg, m1, m2, side)
    return hist, sport


def sport_pairs(F625, lg, m1, m2, side):
    p = F625.build_sport_pairs_local(lg, m1, m2, side, [])
    return p


def hist_summary(df):
    out = {}
    for s, g in df.groupby("season"):
        out[str(s)] = {"n": int(len(g)), "hit": float(g["y"].mean()), "mean_p_B1": float(g["p_B1"].mean()),
                       "ratio": float(g["y"].mean() / g["p_B1"].mean())}
    return out


def main():
    F625 = load_mod("fbq625", FR / f"{STEM}.py")
    J = json.loads((FR / f"{STEM}.json").read_text())
    res = {"study": "CoS-088 FBQ-625 triage", "fbq625_claim": {
        "verdict": J["verdict"], "EDGE": J["EDGE"], "DEPLOYABLE_FIX": J["DEPLOYABLE_FIX"],
        "primary_f3_cell": J["primary_f3_cell"], "multiplicity": J["multiplicity"],
        "b1_historical": J["data_audit"]["b1_historical"], "b1_f3": J["data_audit"]["b1_f3"],
        "translated_main_fair_used": J["data_audit"]["translated_main_fair_used"],
        "translated_main_fair_rows_banned": J["data_audit"]["translated_main_fair_rows_banned"],
    }}
    ft = J["formal_tests"]
    minp = min(t["p_raw"] for t in ft)
    res["holm_check"] = {
        "n_tests": len(ft), "min_p_raw": minp, "bootstrap_p_floor_B2000": 1 / 2001,
        "holm_first_step_threshold": 0.05 / len(ft),
        "holm_mechanically_impossible_at_B2000": bool(1 / 2001 > 0.05 / len(ft)),
        "baselines_in_formal_tests": dict(collections.Counter(str(t.get("baseline")) for t in ft)),
    }
    print("RFQ audit...", flush=True)
    res["rfq_audit"] = rfq_audit(F625)

    print("F3 panels...", flush=True)
    f3, cov = build_f3(F625)
    res["f3_coverage_rebuilt"] = cov
    print("hist panels...", flush=True)
    hist, sport = build_hist(F625)

    # translated_main_fair check
    import duckdb
    con = duckdb.connect()
    res["hygiene"] = {
        "translated_main_fair_rows_in_fs_parlay_legs": int(con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{FR / 'fs_parlay_legs.parquet'}') WHERE price_source='translated_main_fair'").fetchone()[0]),
        "consensus_main_fair_eq_ask_rate": float(con.execute(
            f"SELECT AVG(CASE WHEN abs(CAST(fair AS DOUBLE)-CAST(ask AS DOUBLE))<1e-9 THEN 1.0 ELSE 0.0 END) FROM read_parquet('{FR / 'fs_parlay_legs.parquet'}') WHERE price_source='consensus_main'").fetchone()[0]),
        "nba_hist_loader_filter": "F622.load_nba_hist_legs: price_source='consensus_main' only",
        "sport_hist_loader_filter": "F622.load_sport_hist: price_source='book_contract' only",
    }

    panels = {}
    for cell, p in f3.items():
        jc = J["nba_f3_cells"][cell]
        y = p["y"].to_numpy(float)
        pa = p["prod_ask"].to_numpy(float)
        pm = p["p_mid"].to_numpy(float)
        gid = p["gid"].astype(str).to_numpy()
        dt = p["date"].astype(str).to_numpy()
        if "lineC" in p.columns:
            R = np.array(jc["corr_matrix"], float)
            pmod = F625.gauss3_surv(p["midA"].to_numpy(float), p["midB"].to_numpy(float), p["midC"].to_numpy(float), R)
        else:
            pmod = F625.cop_predict(p["midA"].to_numpy(float), p["midB"].to_numpy(float), float(jc["tau_hist_fit"]), "t4")
        h = hist[cell]
        hs = hist_summary(h)
        tr = h[h["season"].isin(["2023-24", "2024-25", "2025-26"])]
        M_train = float(tr["y"].mean() / tr["p_B1"].mean())
        pcorr = np.clip(M_train * pm, 1e-6, 1 - 1e-6)
        repro = {
            "n_json": jc["n"], "n_rebuilt": int(len(p)),
            "hit_json": jc["hit_rate"], "hit_rebuilt": float(y.mean()),
            "mean_mid_json": jc["mean_p_mid"], "mean_mid_rebuilt": float(pm.mean()),
            "mean_prod_ask_json": jc["mean_prod_ask"], "mean_prod_ask_rebuilt": float(pa.mean()),
            "mean_model_json": jc["mean_p_model_mid"], "mean_model_rebuilt": float(np.mean(pmod)),
            "roi_const_json": jc["roi"]["RFQ_CONST_ALL"]["roi"], "roi_const_rebuilt": roi_at(y, pa, 1.0854),
            "roi_emp_json": jc["roi"]["RFQ_EMP_ALL"]["roi"], "roi_emp_rebuilt": roi_at(y, pa, float(jc["cut_emp"])),
            "cut_emp": float(jc["cut_emp"]),
        }
        mfair_emp = float(y.mean() / pm.mean())
        mfair_model = float(np.mean(pmod) / pm.mean())
        mfair_train = M_train
        mbe = breakeven(y, pa)
        grid = {}
        arms = [("emp_pair2_smear", float(jc["cut_emp"])), ("const_SLQ028_1.0854", 1.0854),
                ("M_breakeven", mbe), ("fair_train_M", mfair_train), ("fair_train_M_plus5pct", 1.05 * mfair_train),
                ("fair_model_M", mfair_model), ("fair_model_M_plus5pct", 1.05 * mfair_model),
                ("fair_empirical_F3_M", mfair_emp), ("fair_empirical_F3_M_plus5pct", 1.05 * mfair_emp)]
        for name, m in arms:
            c = allin(pa, m)
            grid[name] = {"M": float(m), "mean_allin_cost": float(c.mean()),
                          "roi_gid": boot_roi(y, c, gid, seed=SEED + 1),
                          "roi_date": boot_roi(y, c, dt, seed=SEED + 2)}
        db_ind = (pmod - y) ** 2 - (pm - y) ** 2
        db_cor = (pmod - y) ** 2 - (pcorr - y) ** 2
        ll = lambda q: -(y * np.log(np.clip(q, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(q, 1e-6, 1 - 1e-6)))
        dl_ind = ll(pmod) - ll(pm)
        dl_cor = ll(pmod) - ll(pcorr)
        panels[cell] = {
            "reproduction": repro,
            "n": int(len(p)), "n_games": int(p["gid"].nunique()), "n_dates": int(p["date"].nunique()),
            "date_min": str(p["date"].min()), "date_max": str(p["date"].max()),
            "hist_by_season": hs, "M_train_all_hist": M_train,
            "M_fair_empirical_F3_hit_over_mid": mfair_emp,
            "M_fair_empirical_F3_ci_date": boot_ratio(y, pm, dt, seed=SEED + 3),
            "M_fair_model": mfair_model,
            "M_breakeven": mbe, "M_breakeven_ci_gid": boot_breakeven(y, pa, gid, seed=SEED + 4),
            "M_breakeven_ci_date": boot_breakeven(y, pa, dt, seed=SEED + 5),
            "roi_grid": grid,
            "brier": {
                "indep_mid_product": float(np.mean((pm - y) ** 2)),
                "const_corr_Mtrain": float(np.mean((pcorr - y) ** 2)),
                "fbq625_model": float(np.mean((pmod - y) ** 2)),
                "dBrier_model_vs_indep_date": boot_mean(db_ind, dt, seed=SEED + 6),
                "dBrier_model_vs_indep_gid": boot_mean(db_ind, gid, seed=SEED + 7),
                "dBrier_model_vs_const_corr_date": boot_mean(db_cor, dt, seed=SEED + 8),
                "dBrier_model_vs_const_corr_gid": boot_mean(db_cor, gid, seed=SEED + 9),
                "dLL_model_vs_indep_date": boot_mean(dl_ind, dt, seed=SEED + 10),
                "dLL_model_vs_const_corr_date": boot_mean(dl_cor, dt, seed=SEED + 11),
            },
        }
        print(cell, "n", len(p), "Mbe", round(mbe, 4), "Mtrain", round(M_train, 4), flush=True)
        gc.collect()
    res["nba_f3_panels"] = panels

    # historical constant-correlation baseline check on F2 (train 2023-24+2024-25 -> 2025-26) is covered by M_train;
    # NFL/NHL: historical only, no F3 real asks.
    sp_out = {}
    for key, (lg, m1, m2, side) in sport.items():
        p = sport_pairs(F625, lg, m1, m2, side)
        hs = hist_summary(p)
        y = p["y"].to_numpy(float)
        pb = p["p_B1"].to_numpy(float)
        dt = p["date"].astype(str).str[:10].to_numpy()
        seasons = sorted(hs)
        first = p[p["season"].astype(str) == seasons[0]]
        rest = p[p["season"].astype(str) != seasons[0]]
        M_tr = float(first["y"].mean() / first["p_B1"].mean()) if len(first) else None
        entry = {"by_season": hs, "n": int(len(p)),
                 "ratio_all": float(y.mean() / pb.mean()),
                 "ratio_all_ci_date": boot_ratio(y, pb, dt, seed=SEED + 12)}
        if M_tr is not None and len(rest):
            yr = rest["y"].to_numpy(float)
            pr = rest["p_B1"].to_numpy(float)
            pc = np.clip(M_tr * pr, 1e-6, 1 - 1e-6)
            dtr = rest["date"].astype(str).str[:10].to_numpy()
            entry["oos_later_seasons_const_corr"] = {
                "train_season": seasons[0], "M_train": M_tr, "n_test": int(len(rest)),
                "brier_indep": float(np.mean((pr - yr) ** 2)), "brier_const_corr": float(np.mean((pc - yr) ** 2)),
                "dBrier_const_corr_vs_indep_date": boot_mean((pc - yr) ** 2 - (pr - yr) ** 2, dtr, seed=SEED + 13),
            }
        # hypothetical taker ROI if combo ask = M * fairA*fairB (book fair product; NOT a Kalshi ask)
        hyp = {}
        for nm, m in [("const_1.0854", 1.0854), ("fair_all", float(y.mean() / pb.mean())),
                      ("fair_all_plus5pct", 1.05 * float(y.mean() / pb.mean()))]:
            c = allin(pb, m)
            hyp[nm] = {"M": m, "roi_date": boot_roi(y, c, dt, seed=SEED + 14)}
        entry["hypothetical_bookfair_product_roi_not_kalshi"] = hyp
        sp_out[key] = entry
    res["nfl_nhl_hist_panels"] = sp_out

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(res, indent=2, default=str))
    print("wrote", OUT / "results.json")


if __name__ == "__main__":
    main()
