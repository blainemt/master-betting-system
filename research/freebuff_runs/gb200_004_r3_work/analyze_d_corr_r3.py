#!/usr/bin/env python3
"""GB200-004 R3 (refill pass 3) NBA D_correlation.

New variants and red-team of earlier GB200-004 candidates. Research only.
No bet/order calls, no database access. Reads derived extracts only.
Runs on Agent37 sandbox (AGENT37_INPUT_DIR / AGENT37_OUTPUT_DIR).
"""
import os, sys, json, math
from pathlib import Path
import numpy as np
import pandas as pd

IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
OUT_DIR.mkdir(parents=True, exist_ok=True)
SMOKE = "--smoke" in sys.argv
SEED = 20261230
rng = np.random.default_rng(SEED)
HOLD_DATE = "2026-12-28"
PRICE_LO, PRICE_HI = 0.80, 0.95


def find_input(name):
    cands = [IN_DIR / name, IN_DIR / "input" / name, IN_DIR.parent / "input" / name]
    for c in cands:
        if c.exists():
            return c
    for c in IN_DIR.rglob(name):
        return c
    raise FileNotFoundError(f"{name} not found under {IN_DIR}")


def norm_p(t):
    if not np.isfinite(t):
        return 1.0
    return float(math.erfc(abs(t) / math.sqrt(2.0)))


def cluster_stats(values, clusters):
    v = np.asarray(values, dtype=float)
    n = len(v)
    if n == 0:
        return dict(n=0, mean=None, se=None, t=None, p=1.0, n_clusters=0)
    mean = float(np.mean(v))
    if n < 2:
        return dict(n=n, mean=mean, se=None, t=None, p=1.0, n_clusters=1)
    df = pd.DataFrame({"v": v, "g": np.asarray(clusters)})
    grp = df.groupby("g")["v"].agg(["sum", "count"])
    G = len(grp)
    if G < 2:
        return dict(n=n, mean=mean, se=None, t=None, p=1.0, n_clusters=G)
    resid = grp["sum"].values - mean * grp["count"].values
    var = (G / (G - 1.0)) * np.sum(resid ** 2) / (n ** 2)
    se = float(math.sqrt(max(var, 0.0)))
    if se <= 0:
        t = 0.0 if abs(mean) < 1e-12 else float(np.sign(mean) * 1e6)
        p = 1.0 if abs(mean) < 1e-12 else 0.0
    else:
        t = mean / se
        p = norm_p(t)
    return dict(n=int(n), mean=mean, se=se, t=float(t), p=float(p), n_clusters=int(G))


def cluster_stats_sum(n, total, clusters, group_sums, group_ns):
    group_sums = np.asarray(group_sums, float)
    group_ns = np.asarray(group_ns, float)
    if n == 0:
        return dict(n=0, mean=None, se=None, t=None, p=1.0, n_clusters=0)
    mean = total / n
    G = len(group_sums)
    if G < 2 or n < 2:
        return dict(n=int(n), mean=float(mean), se=None, t=None, p=1.0, n_clusters=int(G))
    resid = group_sums - mean * group_ns
    var = (G / (G - 1.0)) * np.sum(resid ** 2) / (n ** 2)
    se = float(math.sqrt(max(var, 0.0)))
    if se <= 0:
        t = 0.0 if abs(mean) < 1e-12 else float(np.sign(mean) * 1e6)
        p = 1.0 if abs(mean) < 1e-12 else 0.0
    else:
        t = mean / se
        p = norm_p(t)
    return dict(n=int(n), mean=float(mean), se=se, t=float(t), p=float(p), n_clusters=int(G))


def bh_adjust(pvals, q=0.10):
    m = len(pvals)
    if m == 0:
        return [], []
    p = np.asarray(pvals, float)
    order = np.argsort(p)
    ranked = p[order]
    thresh = q * (np.arange(1, m + 1) / m)
    passed = ranked <= thresh
    kmax = 0
    for i in range(m):
        if passed[i]:
            kmax = i + 1
    reject = np.zeros(m, dtype=bool)
    if kmax > 0:
        reject[order[:kmax]] = True
    qadj = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        val = p[order[i]] * m / (i + 1)
        prev = min(prev, val)
        qadj[order[i]] = min(1.0, prev)
    return reject.tolist(), qadj.tolist()


def split_folds(dates_series, n=3):
    counts = pd.Series(dates_series).astype(str).value_counts().sort_index()
    total = counts.sum()
    folds = {}
    cum = 0
    for date, cnt in counts.items():
        idx = min(n - 1, int((cum + cnt / 2.0) / total * n)) if total > 0 else 0
        folds[date] = idx
        cum += cnt
    return folds


def fold_summary(vals, dates, folds_map):
    dd = pd.DataFrame({"date": np.asarray(dates), "v": np.asarray(vals, float)})
    dd["fold"] = dd["date"].map(folds_map)
    folds = []
    for fi in range(3):
        s = dd[dd["fold"] == fi]
        folds.append(dict(fold=fi, n=int(len(s)), mean=float(s["v"].mean()) if len(s) else None))
    return folds


def add_fold_fields(out, folds, primary_mean):
    out["folds"] = folds
    signs = [np.sign(f["mean"]) for f in folds if f.get("n", 0) > 0 and f.get("mean") is not None]
    ds = np.sign(primary_mean) if primary_mean is not None else 0
    same = int(sum(1 for s in signs if s == ds and s != 0))
    out["fold_same_sign"] = same
    out["fold_stability"] = f"{same}/{len(signs)}" if signs else "n/a"
    out["n_folds_nonempty"] = len(signs)
    return out


# ---------------------------------------------------------------------------
# LEAF EVALUATORS
# ---------------------------------------------------------------------------
def eval_leg(d, mask, folds_map):
    m = np.asarray(mask, bool)
    disc_m = (~d["is_holdout"].values) & m
    hold_m = d["is_holdout"].values & m
    out = {}
    for name, mm in [("disc", disc_m), ("hold", hold_m)]:
        n = int(mm.sum())
        if n == 0:
            out[name] = dict(n=0, hit=None, price=None, edge=None, p=1.0, n_clusters=0)
            continue
        sub = d.iloc[np.where(mm)[0]]
        edge = (sub["hit"].values - sub["price"].values).astype(float)
        st = cluster_stats(edge, sub["placed_date"].values)
        out[name] = dict(n=n, hit=float(sub["hit"].mean()), price=float(sub["price"].mean()),
                         edge=float(edge.mean()), p=float(st["p"]), n_clusters=int(st["n_clusters"]),
                         se=st.get("se"))
    disc_sub = d.iloc[np.where(disc_m)[0]]
    folds = []
    if len(disc_sub) > 0:
        fm = fold_summary((disc_sub["hit"].values - disc_sub["price"].values),
                          disc_sub["placed_date"].values, folds_map)
        for f in fm:
            fi = f["fold"]
            fdf = disc_sub[disc_sub["placed_date"].map(folds_map) == fi]
            f["hit"] = float(fdf["hit"].mean()) if len(fdf) else None
            f["price"] = float(fdf["price"].mean()) if len(fdf) else None
            f["edge"] = f["mean"]
        folds = fm
    add_fold_fields(out, folds, out["disc"].get("edge"))
    return out


def eval_pair_frame(p, mask, folds_map):
    m = np.asarray(mask, bool)
    disc_m = (~p["is_holdout"].values) & m
    hold_m = p["is_holdout"].values & m
    out = {}
    for name, mm in [("disc", disc_m), ("hold", hold_m)]:
        n = int(mm.sum())
        if n == 0:
            out[name] = dict(n=0, hit=None, price=None, edge=None, p=1.0, p_price=1.0,
                             p_corr=1.0, corr_excess=None, n_clusters=0, phi=None)
            continue
        sub = p.iloc[np.where(mm)[0]]
        hit_both = sub["hit_both"].values.astype(float)
        price_prod = sub["price_prod"].values.astype(float)
        pe = hit_both - price_prod
        pi = float(sub["hi"].mean())
        pj = float(sub["hj"].mean())
        exp_indep = pi * pj
        ce = hit_both - exp_indep
        stp = cluster_stats(pe, sub["placed_date"].values)
        stc = cluster_stats(ce, sub["placed_date"].values)
        denom = math.sqrt(max(pi * (1 - pi) * pj * (1 - pj), 1e-12))
        phi = (float(hit_both.mean()) - exp_indep) / denom
        out[name] = dict(
            n=n, hit=float(hit_both.mean()), price=float(price_prod.mean()),
            edge=float(pe.mean()), corr_excess=float(ce.mean()),
            expected_indep=float(exp_indep),
            p=float(stc["p"]), p_corr=float(stc["p"]), p_price=float(stp["p"]),
            n_clusters=int(stc["n_clusters"]), se=stc.get("se"), phi=float(phi),
            pi=pi, pj=pj,
            cond_i_given_j=(float(hit_both.mean()) / pj if pj > 0 else None),
            cond_j_given_i=(float(hit_both.mean()) / pi if pi > 0 else None),
        )
    disc_sub = p.iloc[np.where(disc_m)[0]]
    folds = []
    if len(disc_sub) > 0:
        pe = disc_sub["hit_both"].values - disc_sub["price_prod"].values
        fm = fold_summary(pe, disc_sub["placed_date"].values, folds_map)
        for f in fm:
            fi = f["fold"]
            fdf = disc_sub[disc_sub["placed_date"].map(folds_map) == fi]
            if len(fdf):
                fpi = float(fdf["hi"].mean()); fpj = float(fdf["hj"].mean())
                f["hit"] = float(fdf["hit_both"].mean())
                f["price"] = float(fdf["price_prod"].mean())
                f["edge"] = float((fdf["hit_both"] - fdf["price_prod"]).mean())
                f["corr_excess"] = float(fdf["hit_both"].mean() - fpi * fpj)
                f["mean"] = f["corr_excess"]
            else:
                f["hit"] = None; f["price"] = None; f["edge"] = None; f["corr_excess"] = None
        folds = fm
    add_fold_fields(out, folds, out["disc"].get("corr_excess"))
    return out


def eval_ticket_frame(t, mask, folds_map):
    m = np.asarray(mask, bool)
    disc_m = (~t["is_holdout"].values) & m
    hold_m = t["is_holdout"].values & m
    out = {}
    for name, mm in [("disc", disc_m), ("hold", hold_m)]:
        n = int(mm.sum())
        if n == 0:
            out[name] = dict(n=0, hit=None, price=None, edge=None, p=1.0, p_price=1.0,
                             p_corr=1.0, corr_excess=None, n_clusters=0)
            continue
        sub = t.iloc[np.where(mm)[0]]
        obs = sub["all_hit"].values.astype(float)
        pp = sub["price_prod"].values.astype(float)
        mp = sub["marg_prod"].values.astype(float)
        rp = obs - pp
        rm = obs - mp
        stp = cluster_stats(rp, sub["placed_date"].values)
        stc = cluster_stats(rm, sub["placed_date"].values)
        out[name] = dict(
            n=n, hit=float(obs.mean()), price=float(pp.mean()),
            edge=float(rp.mean()), corr_excess=float(rm.mean()),
            marg_prod_mean=float(mp.mean()),
            observed_winners=int(obs.sum()), expected_winners_price=float(pp.sum()),
            expected_winners_marg=float(mp.sum()),
            p=float(stp["p"]), p_price=float(stp["p"]), p_corr=float(stc["p"]),
            n_clusters=int(stp["n_clusters"]), se=stp.get("se"),
        )
    disc_sub = t.iloc[np.where(disc_m)[0]]
    folds = []
    if len(disc_sub) > 0:
        rp = disc_sub["all_hit"].values - disc_sub["price_prod"].values
        fm = fold_summary(rp, disc_sub["placed_date"].values, folds_map)
        for f in fm:
            fi = f["fold"]
            fdf = disc_sub[disc_sub["placed_date"].map(folds_map) == fi]
            f["hit"] = float(fdf["all_hit"].mean()) if len(fdf) else None
            f["price"] = float(fdf["price_prod"].mean()) if len(fdf) else None
            f["edge"] = float((fdf["all_hit"] - fdf["price_prod"]).mean()) if len(fdf) else None
            f["corr_excess"] = float((fdf["all_hit"] - fdf["marg_prod"]).mean()) if len(fdf) else None
        folds = fm
    add_fold_fields(out, folds, out["disc"].get("edge"))
    return out


def jackknife_cluster(values, clusters):
    v = np.asarray(values, float)
    c = np.asarray(clusters)
    if len(v) == 0:
        return dict(n_clusters=0)
    df = pd.DataFrame({"v": v, "c": c})
    g = df.groupby("c")["v"].agg(["sum", "count"])
    ts, tn = float(g["sum"].sum()), float(g["count"].sum())
    vals = []
    for _, row in g.iterrows():
        nn = tn - row["count"]
        if nn < 20:
            continue
        vals.append((ts - row["sum"]) / nn)
    if not vals:
        return dict(n_clusters=int(len(g)), n_valid=0)
    return dict(n_clusters=int(len(g)), n_valid=int(len(vals)),
                min=float(min(vals)), max=float(max(vals)),
                n_positive=int(sum(x > 0 for x in vals)),
                n_negative=int(sum(x < 0 for x in vals)),
                raw=float(ts / tn))


# ---------------------------------------------------------------------------
# REAL DATA
# ---------------------------------------------------------------------------
def map_mtype_pre(m):
    m = str(m).upper()
    if "TEAMTOTAL" in m:
        return "team_total"
    if "TOTAL" in m:
        return "total"
    if "SPREAD" in m:
        return "spread"
    if m.startswith("KXNBAGAME"):
        return "moneyline"
    if "3PT" in m:
        return "prop_3pt"
    if "PTS" in m:
        return "prop_pts"
    if "REB" in m:
        return "prop_reb"
    if "AST" in m:
        return "prop_ast"
    if "PRA" in m:
        return "prop_pra"
    if "STL" in m:
        return "prop_stl"
    if "BLK" in m:
        return "prop_blk"
    if "STOCK" in m:
        return "prop_stock"
    if "2D" in m:
        return "prop_2d"
    if "3D" in m:
        return "prop_3d"
    return "other"


def parse_line_from_ticker(t):
    seg = str(t).split("-")[-1]
    s = pd.Series([seg]).str.extract(r"(\d+)$")[0]
    try:
        return float(s.iloc[0])
    except Exception:
        return np.nan


def normalize_real_rd():
    path = find_input("real_distinct_legs.parquet")
    allx = pd.read_parquet(path, columns=["ticket", "sport"])
    allx["is_nba"] = allx["sport"].astype(str).str.lower() == "nba"
    gg = allx.groupby("ticket")["is_nba"].agg(["min", "max"])
    all_nba_map = ((gg["min"] == True) & (gg["max"] == True)).to_dict()
    cols = ["ticket", "market_ticker", "side", "sport", "mtype", "prot", "period", "price",
            "player", "game_key", "placed_date", "hit", "is_holdout", "subject_team", "live"]
    d = pd.read_parquet(path, columns=cols)
    if SMOKE:
        d = d.sample(frac=0.30, random_state=1)
    d = d[d["sport"].astype(str).str.lower() == "nba"].copy()
    d["source"] = "rd"
    d["side"] = d["side"].astype(str).str.lower()
    d["is_holdout"] = d["is_holdout"].astype(int) == 1
    d["prot"] = d["prot"].fillna(False).astype(bool)
    d["live"] = d["live"].fillna(False).astype(bool)
    d["period"] = d["period"].astype(str)
    d["placed_date"] = d["placed_date"].astype(str)
    d["player"] = d["player"].where(d["mtype"].astype(str).str.startswith("prop"), np.nan)
    last = d["market_ticker"].str.split("-").str[-1]
    d["line"] = pd.to_numeric(last.str.extract(r"(\d+)$")[0], errors="coerce")
    return d, all_nba_map


def normalize_real_pre():
    path = find_input("real_legs_preholdout.jsonl")
    rows = []
    with open(path) as f:
        for line in f:
            rows.append(json.loads(line))
    pj = pd.json_normalize(rows)
    # all-NBA tickets in the preholdout extract (all sports)
    if "sport" in pj.columns:
        sp = pj[["combo", "sport"]].copy()
        sp["is_nba"] = sp["sport"].astype(str).str.lower() == "nba"
        gg = sp.groupby("combo")["is_nba"].agg(["min", "max"])
        all_nba_map = ((gg["min"] == True) & (gg["max"] == True)).to_dict()
    else:
        all_nba_map = {}
    if SMOKE:
        pj = pj.sample(frac=0.30, random_state=1)
    nba = pj[pj["sport"].astype(str).str.lower() == "nba"].copy()
    nba = nba[pd.to_numeric(nba["ask"], errors="coerce").notna()].copy()
    nba["result"] = nba["result"].astype(str).str.lower()
    nba = nba[nba["result"].isin(["hit", "miss"])].copy()
    nba["ticket"] = nba["combo"]
    nba["market_ticker"] = nba["ticker"]
    nba["side"] = nba["side"].astype(str).str.lower()
    nba["price"] = pd.to_numeric(nba["ask"], errors="coerce").astype(float)
    nba["hit"] = (nba["result"] == "hit").astype(int)
    nba["mtype"] = nba["market"].map(map_mtype_pre)
    nba["period"] = np.where(nba["market"].astype(str).str.upper().str.contains("1H|1Q|2H|2Q"),
                             "period", "full")
    nba["prot"] = nba["protected"].fillna(False).astype(bool) | \
        nba["market"].astype(str).str.upper().str.endswith("PROT")
    nba["live"] = nba["placed_in_game"].fillna(False).astype(bool)
    nba["placed_date"] = nba["date"].astype(str)
    nba["is_holdout"] = False
    nba["source"] = "pre"
    nba["player"] = nba["player"].where(nba["mtype"].astype(str).str.startswith("prop"), np.nan)
    t = nba["market_ticker"].astype(str)
    seg = t.str.split("-").str[-1]
    nba["line"] = pd.to_numeric(seg.str.extract(r"(\d+)$")[0], errors="coerce")
    nba["game_key"] = t.str.split("-").str[1]
    team = seg.str.extract(r"^([A-Z]+)")[0]
    nba["subject_team"] = np.where(
        nba["mtype"].isin(["team_total", "spread", "moneyline"]), team, np.nan)
    return nba, all_nba_map


def prepare_real_features(d, all_nba_map):
    d = d.copy()
    if "sport" in d.columns:
        d = d.drop(columns=["sport"])
    d["is_holdout"] = d["is_holdout"].astype(bool)
    d["all_nba_ticket"] = d["ticket"].map(lambda x: bool(all_nba_map.get(x, False)))
    d["_src_rank"] = (d["source"] != "rd").astype(int)
    d = d.sort_values(["_src_rank"], kind="stable").drop_duplicates(
        ["ticket", "market_ticker", "side"], keep="first").drop(columns=["_src_rank"]).reset_index(drop=True)
    d["mtype"] = d["mtype"].astype(str)
    d["is_prop"] = d["mtype"].str.startswith("prop")
    d["is_game_line"] = ~d["is_prop"]
    d["prot_b"] = d["prot"].fillna(False).astype(bool)
    d["live_b"] = d["live"].fillna(False).astype(bool)
    d["side_yes"] = d["side"].astype(str).str.lower() == "yes"
    d["placed_date"] = d["placed_date"].astype(str)
    d["price"] = d["price"].astype(float)
    d["hit"] = d["hit"].astype(float)
    d["edge"] = d["hit"] - d["price"]
    d["band"] = (d["price"] >= PRICE_LO) & (d["price"] <= PRICE_HI)
    d["band_80_85"] = (d["price"] >= 0.80) & (d["price"] < 0.85)
    d["band_85_90"] = (d["price"] >= 0.85) & (d["price"] < 0.90)
    d["band_90_95"] = (d["price"] >= 0.90) & (d["price"] <= 0.95)
    d["band_85_95"] = (d["price"] >= 0.85) & (d["price"] <= 0.95)
    d = d.reset_index(drop=True)
    d["tix_n_nba"] = d.groupby("ticket")["market_ticker"].transform("size")
    d["n_games_nba"] = d.groupby("ticket")["game_key"].transform("nunique")
    d["same_game_n"] = d.groupby(["ticket", "game_key"])["market_ticker"].transform("size")
    d["same_player_n"] = d.groupby(["ticket", "game_key", "player"], dropna=True)["market_ticker"].transform("size")
    d["same_player_n"] = d["same_player_n"].fillna(0)
    d["same_player_mtype_n"] = d.groupby(["ticket", "game_key", "player", "mtype"], dropna=True)["market_ticker"].transform("size")
    d["same_player_mtype_n"] = d["same_player_mtype_n"].fillna(0)
    d["same_mtype_game_n"] = d.groupby(["ticket", "game_key", "mtype"])["market_ticker"].transform("size")
    d["has_same_game_partner"] = d["same_game_n"] > 1
    d["has_same_player_partner"] = (d["same_player_n"] > 1) & d["player"].notna() & d["is_prop"]
    d["has_same_player_diff_mtype"] = d["has_same_player_partner"] & (d["same_player_n"] > d["same_player_mtype_n"])
    d["single_game_ticket"] = d["n_games_nba"] == 1
    tix_min_p = d.groupby("ticket")["price"].transform("min")
    tix_max_p = d.groupby("ticket")["price"].transform("max")
    d["all_ticket_legs_80_95"] = (tix_min_p >= PRICE_LO) & (tix_max_p <= PRICE_HI)
    d["all_ticket_legs_90_95"] = (tix_min_p >= 0.90) & (tix_max_p <= PRICE_HI)
    d["price_bucket"] = pd.cut(d["price"], [0, 0.5, 0.8, 0.85, 0.90, 0.95, 1.0001],
                               right=False, labels=False).astype(float)
    d["tix_size_bucket"] = np.where(d["tix_n_nba"] <= 4, 0, np.where(d["tix_n_nba"] <= 14, 1, 2))
    disc = d[~d["is_holdout"]]
    qmap = disc.groupby(["mtype", "side", "price_bucket"])["hit"].mean()
    overall_q = float(disc["hit"].mean()) if len(disc) else 0.5
    keys = pd.MultiIndex.from_arrays([d["mtype"], d["side"], d["price_bucket"]])
    q = qmap.reindex(keys).values.astype(float)
    d["q_hat"] = np.where(np.isfinite(q), q, overall_q)
    return d


def build_real_pairs_r3(d, include_cross_ticket=False):
    rows = []
    for ticket, g in d.groupby("ticket", sort=False):
        n = len(g)
        if n < 2:
            continue
        pos = g.index.values
        ii, jj = np.triu_indices(n, k=1)
        gi = g.iloc[ii]
        gj = g.iloc[jj]
        same_game = gi["game_key"].values == gj["game_key"].values
        if not include_cross_ticket:
            same_game = same_game & True
        gi = gi[same_game]
        gj = gj[same_game]
        idx1 = pos[ii][same_game]
        idx2 = pos[jj][same_game]
        if len(gi) == 0:
            continue
        df = pd.DataFrame({
            "idx1": idx1, "idx2": idx2,
            "ticket": ticket,
            "placed_date": gi["placed_date"].values,
            "is_holdout": (gi["is_holdout"].values | gj["is_holdout"].values),
            "hit_both": gi["hit"].values.astype(float) * gj["hit"].values.astype(float),
            "price_prod": gi["price"].values * gj["price"].values,
            "q_prod": gi["q_hat"].values * gj["q_hat"].values,
            "hi": gi["hit"].values.astype(float),
            "hj": gj["hit"].values.astype(float),
            "pi": gi["price"].values,
            "pj": gj["price"].values,
            "same_game": True,
            "same_player": (gi["player"].values == gj["player"].values) & pd.notna(gi["player"].values) & pd.notna(gj["player"].values),
            "same_mtype": gi["mtype"].values == gj["mtype"].values,
            "same_team": (gi["subject_team"].values == gj["subject_team"].values) & pd.notna(gi["subject_team"].values) & pd.notna(gj["subject_team"].values),
            "opp_team": pd.notna(gi["subject_team"].values) & pd.notna(gj["subject_team"].values) & (gi["subject_team"].values != gj["subject_team"].values),
            "both_band": gi["band"].values & gj["band"].values,
            "both_90_95": gi["band_90_95"].values & gj["band_90_95"].values,
            "same_side": gi["side"].values == gj["side"].values,
            "same_period": gi["period"].values == gj["period"].values,
            "mtype1": gi["mtype"].values,
            "mtype2": gj["mtype"].values,
            "period1": gi["period"].values,
            "period2": gj["period"].values,
            "line1": gi["line"].values.astype(float),
            "line2": gj["line"].values.astype(float),
            "is_prop1": gi["is_prop"].values,
            "is_prop2": gj["is_prop"].values,
            "team1": gi["subject_team"].values,
            "team2": gj["subject_team"].values,
        })
        rows.append(df)
    if not rows:
        return pd.DataFrame()
    p = pd.concat(rows, ignore_index=True)
    p["same_player_same_mtype"] = p["same_player"] & p["same_mtype"]
    p["same_player_diff_mtype"] = p["same_player"] & ~p["same_mtype"]
    p["same_game_diff_player"] = p["same_game"] & ~p["same_player"]
    p["cross_game"] = ~p["same_game"]
    p["same_mtype"] = p["same_mtype"].astype(bool)
    # logical-link classifications
    lp1 = p["line1"].notna() & p["line2"].notna()
    total_pair = p["same_mtype"] & p["same_period"] & (p["mtype1"] == "total") & lp1
    tt_pair = p["same_mtype"] & p["same_period"] & (p["mtype1"] == "team_total") & p["same_team"] & lp1
    sp_pair = p["same_mtype"] & p["same_period"] & (p["mtype1"] == "spread") & p["same_team"] & lp1
    pl_pair = p["same_mtype"] & p["same_player_same_mtype"] & p["is_prop1"] & p["is_prop2"] & lp1
    entity = total_pair | tt_pair | sp_pair | pl_pair
    side_yes1 = p["side1"] == "yes" if "side1" in p else None
    # need side1/side2 fields
    if "side1" not in p.columns:
        # reconstructed above did not include side1; add from same_side impossible; rebuild from d
        pass
    lines1 = p["line1"].values
    lines2 = p["line2"].values
    ly = np.where(p["same_side"].values, lines1, lines1)  # placeholder
    return p


def finalize_real_pairs(p, d):
    """Attach side columns after the initial builder, then classify."""
    # side1/side2 need to be supplied; this is done in build_real_pairs_r3_v2 below
    return p


# The builder above needs side columns; define a corrected version replacing it.
def build_real_pairs_r3(d):
    rows = []
    for ticket, g in d.groupby("ticket", sort=False):
        n = len(g)
        if n < 2:
            continue
        pos = g.index.values
        ii, jj = np.triu_indices(n, k=1)
        gi = g.iloc[ii]
        gj = g.iloc[jj]
        same_game = gi["game_key"].values == gj["game_key"].values
        gi = gi[same_game]
        gj = gj[same_game]
        idx1 = pos[ii][same_game]
        idx2 = pos[jj][same_game]
        if len(gi) == 0:
            continue
        df = pd.DataFrame({
            "idx1": idx1, "idx2": idx2,
            "ticket": ticket,
            "placed_date": gi["placed_date"].values,
            "is_holdout": (gi["is_holdout"].values | gj["is_holdout"].values),
            "hit_both": gi["hit"].values.astype(float) * gj["hit"].values.astype(float),
            "price_prod": gi["price"].values * gj["price"].values,
            "q_prod": gi["q_hat"].values * gj["q_hat"].values,
            "hi": gi["hit"].values.astype(float),
            "hj": gj["hit"].values.astype(float),
            "pi": gi["price"].values,
            "pj": gj["price"].values,
            "same_game": True,
            "same_player": (gi["player"].values == gj["player"].values) & pd.notna(gi["player"].values) & pd.notna(gj["player"].values),
            "same_mtype": gi["mtype"].values == gj["mtype"].values,
            "same_team": (gi["subject_team"].values == gj["subject_team"].values) & pd.notna(gi["subject_team"].values) & pd.notna(gj["subject_team"].values),
            "opp_team": pd.notna(gi["subject_team"].values) & pd.notna(gj["subject_team"].values) & (gi["subject_team"].values != gj["subject_team"].values),
            "both_band": gi["band"].values & gj["band"].values,
            "both_90_95": gi["band_90_95"].values & gj["band_90_95"].values,
            "same_side": gi["side"].values == gj["side"].values,
            "same_period": gi["period"].values == gj["period"].values,
            "mtype1": gi["mtype"].values,
            "mtype2": gj["mtype"].values,
            "period1": gi["period"].values,
            "period2": gj["period"].values,
            "side1": gi["side"].values,
            "side2": gj["side"].values,
            "line1": gi["line"].values.astype(float),
            "line2": gj["line"].values.astype(float),
            "is_prop1": gi["is_prop"].values,
            "is_prop2": gj["is_prop"].values,
            "team1": gi["subject_team"].values,
            "team2": gj["subject_team"].values,
            "source1": gi["source"].values,
            "source2": gj["source"].values,
        })
        rows.append(df)
    if not rows:
        return pd.DataFrame()
    p = pd.concat(rows, ignore_index=True)
    p["same_player_same_mtype"] = p["same_player"] & p["same_mtype"]
    p["same_player_diff_mtype"] = p["same_player"] & ~p["same_mtype"]
    p["same_game_diff_player"] = p["same_game"] & ~p["same_player"]
    p["cross_game"] = ~p["same_game"]
    p["same_mtype"] = p["same_mtype"].astype(bool)
    lp = p["line1"].notna() & p["line2"].notna()
    total_pair = p["same_mtype"] & p["same_period"] & (p["mtype1"] == "total") & lp
    tt_pair = p["same_mtype"] & p["same_period"] & (p["mtype1"] == "team_total") & p["same_team"] & lp
    sp_pair = p["same_mtype"] & p["same_period"] & (p["mtype1"] == "spread") & p["same_team"] & lp
    pl_pair = p["same_mtype"] & p["same_player_same_mtype"] & p["is_prop1"] & p["is_prop2"] & lp
    entity = total_pair | tt_pair | sp_pair | pl_pair
    side1_yes = (p["side1"] == "yes").values
    l1 = p["line1"].values
    l2 = p["line2"].values
    ly = np.where(side1_yes, l1, l2)
    ln = np.where(side1_yes, l2, l1)
    side_same = p["same_side"].values
    nested = entity.values & side_same & lp.values & (l1 != l2)
    coherent = entity.values & (~side_same) & lp.values & (ly < ln)
    me = entity.values & (~side_same) & lp.values & (ly > ln)
    p["nested_same_side"] = nested
    p["coherent_interval"] = coherent
    p["mutually_exclusive"] = me
    p["linked_pair"] = nested | coherent
    p["me_pair"] = me
    p["pair_same_game_total_nested"] = (total_pair & p["nested_same_side"]).values
    p["pair_same_game_total_coherent"] = (total_pair & p["coherent_interval"]).values
    p["pair_same_game_total_me"] = (total_pair & p["mutually_exclusive"]).values
    tt_any = p["same_mtype"] & p["same_period"] & (p["mtype1"] == "team_total") & lp
    tt_cross = tt_any & ~p["same_team"]
    p["pair_same_game_team_total_cross_same_side"] = (tt_cross & p["same_side"]).values
    p["pair_same_game_team_total_cross_same_side_over"] = (tt_cross & p["same_side"] & (p["side1"] == "yes") & (p["side2"] == "yes")).values
    p["pair_same_game_team_total_cross_same_side_under"] = (tt_cross & p["same_side"] & (p["side1"] == "no") & (p["side2"] == "no")).values
    p["pair_same_game_team_total_cross_mixed_side"] = (tt_cross & ~p["same_side"]).values
    p["pair_same_game_spread_nested"] = (sp_pair & p["nested_same_side"]).values
    p["pair_same_game_spread_coherent"] = (sp_pair & p["coherent_interval"]).values
    p["pair_same_game_spread_me"] = (sp_pair & p["mutually_exclusive"]).values
    p["pair_same_player_diff_mtype_band_same_side"] = (
        p["same_player_diff_mtype"] & p["both_band"] & p["same_side"]).values
    p["pair_same_player_diff_mtype_same_side_all"] = (
        p["same_player_diff_mtype"] & p["same_side"]).values
    pts_tpm = p["same_player"] & (~p["same_mtype"]) & (
        ((p["mtype1"] == "prop_pts") & (p["mtype2"] == "prop_3pt")) |
        ((p["mtype1"] == "prop_3pt") & (p["mtype2"] == "prop_pts")))
    p["pair_same_player_pts_tpm_same_side"] = (pts_tpm & p["same_side"]).values
    p["pair_same_player_pts_tpm_any"] = pts_tpm.values
    p["pair_same_game_linked_any"] = p["linked_pair"].values
    p["pair_same_game_nested_any"] = p["nested_same_side"].values
    p["pair_same_game_coherent_any"] = p["coherent_interval"].values
    p["pair_same_game_me_any"] = p["me_pair"].values
    p["pre_pair"] = (p["source1"].values == "pre") & (p["source2"].values == "pre")
    return p


def attach_leg_pair_flags(d, pairs):
    d = d.copy()
    def mark(col, mask):
        arr = np.zeros(len(d), dtype=bool)
        if len(pairs):
            idx = pairs["idx1"].values[mask]
            jdx = pairs["idx2"].values[mask]
            arr[idx] = True
            arr[jdx] = True
        d[col] = arr
    if len(pairs):
        mark("has_linked_partner", pairs["linked_pair"].values.astype(bool))
        mark("has_nested_partner", pairs["nested_same_side"].values.astype(bool))
        mark("has_coherent_partner", pairs["coherent_interval"].values.astype(bool))
        mark("has_me_partner", pairs["me_pair"].values.astype(bool))
        mark("has_same_player_diff_mtype", pairs["same_player_diff_mtype"].values)
        mark("has_same_player_pts_tpm", pairs["pair_same_player_pts_tpm_any"].values.astype(bool))
    else:
        for col in ["has_linked_partner", "has_nested_partner", "has_coherent_partner",
                    "has_me_partner", "has_same_player_diff_mtype", "has_same_player_pts_tpm"]:
            d[col] = False
    return d


def real_pair_rules_r3(p):
    rules = [
        ("r3_pair_same_game_total_nested_same_side", "Real ticket same-game total+total nested same-side pair (same period)",
         p["pair_same_game_total_nested"]),
        ("r3_pair_same_game_total_coherent_opp", "Real ticket same-game total+total coherent interval pair (over low + under high)",
         p["pair_same_game_total_coherent"]),
        ("r3_pair_same_game_total_me_opp", "Real ticket same-game total+total mutually exclusive pair (under low + over high)",
         p["pair_same_game_total_me"]),
        ("r3_pair_same_game_team_total_cross_same_side", "Real ticket cross-team team_total pair, same side",
         p["pair_same_game_team_total_cross_same_side"]),
        ("r3_pair_same_game_team_total_cross_same_side_over", "Real ticket cross-team team_total pair, both over (YES+YES)",
         p["pair_same_game_team_total_cross_same_side_over"]),
        ("r3_pair_same_game_team_total_cross_same_side_under", "Real ticket cross-team team_total pair, both under (NO+NO)",
         p["pair_same_game_team_total_cross_same_side_under"]),
        ("r3_pair_same_game_team_total_cross_mixed_side", "Real ticket cross-team team_total pair, mixed side",
         p["pair_same_game_team_total_cross_mixed_side"]),
        ("r3_pair_same_game_spread_nested_same_side", "Real ticket same-team spread nested same-side pair",
         p["pair_same_game_spread_nested"]),
        ("r3_pair_same_game_spread_coherent_opp", "Real ticket same-team spread coherent interval pair",
         p["pair_same_game_spread_coherent"]),
        ("r3_pair_same_game_spread_me_opp", "Real ticket same-team spread mutually exclusive pair",
         p["pair_same_game_spread_me"]),
        ("r3_pair_same_game_linked_any", "Real ticket any logically linked same-game pair (nested same-side or coherent interval)",
         p["pair_same_game_linked_any"]),
        ("r3_pair_same_game_me_any", "Real ticket any mutually exclusive same-game pair",
         p["pair_same_game_me_any"]),
        ("r3_pair_same_player_diff_mtype_band_same_side_expanded", "Same-player diff-market, both 80-95c, same side (expanded discovery incl preholdout extract)",
         p["pair_same_player_diff_mtype_band_same_side"]),
        ("r3_pair_same_player_diff_mtype_same_side_all_expanded", "Same-player diff-market, all prices, same side (expanded discovery incl preholdout extract)",
         p["pair_same_player_diff_mtype_same_side_all"]),
        ("r3_pair_same_player_pts_tpm_same_side", "Same-player points+3PM same-side pair (all prices)",
         p["pair_same_player_pts_tpm_same_side"]),
    ]
    return rules


def build_real_ticket_tables(d):
    t = d[d["all_nba_ticket"]].copy()
    def agg_tickets(keys, min_n):
        g = t.groupby(keys).agg(
            placed_date=("placed_date", "first"),
            is_holdout=("is_holdout", "first"),
            n_legs=("market_ticker", "size"),
            all_hit=("hit", "min"),
            price_prod=("price", "prod"),
            marg_prod=("q_hat", "prod"),
            n_games=("game_key", "nunique"),
        ).reset_index()
        g = g[g["n_legs"] >= min_n].copy()
        return g
    tix = agg_tickets("ticket", 2)
    tix["single_game"] = tix["n_games"] == 1
    tix["multi_game"] = ~tix["single_game"]
    flags = t.groupby("ticket").agg(
        has_linked_pair=("has_linked_partner", "any"),
        has_nested_pair=("has_nested_partner", "any"),
        has_coherent_pair=("has_coherent_partner", "any"),
        has_me_pair=("has_me_partner", "any"),
        has_same_player_diff_mtype_pair=("has_same_player_diff_mtype", "any"),
        has_pts_tpm_pair=("has_same_player_pts_tpm", "any"),
        min_price=("price", "min"),
        max_price=("price", "max"),
    ).reset_index()
    tix = tix.merge(flags, on="ticket", how="left")
    tix["all_band"] = (tix["min_price"] >= PRICE_LO) & (tix["max_price"] <= PRICE_HI)
    sg = t.groupby(["ticket", "game_key"]).agg(
        placed_date=("placed_date", "first"),
        is_holdout=("is_holdout", "first"),
        n_legs=("market_ticker", "size"),
        all_hit=("hit", "min"),
        price_prod=("price", "prod"),
        marg_prod=("q_hat", "prod"),
        has_linked=("has_linked_partner", "any"),
        min_price=("price", "min"),
        max_price=("price", "max"),
    ).reset_index()
    sg = sg[sg["n_legs"] >= 2].copy()
    sg["all_band"] = (sg["min_price"] >= PRICE_LO) & (sg["max_price"] <= PRICE_HI)
    # same-player clusters with >=2 distinct prop markets
    prop = t[t["player"].notna() & t["is_prop"]]
    sp = prop.groupby(["ticket", "game_key", "player"]).agg(
        placed_date=("placed_date", "first"),
        is_holdout=("is_holdout", "first"),
        n_legs=("market_ticker", "size"),
        n_mtypes=("mtype", "nunique"),
        all_hit=("hit", "min"),
        price_prod=("price", "prod"),
        marg_prod=("q_hat", "prod"),
    ).reset_index()
    sp = sp[sp["n_legs"] >= 2].copy()
    sp_dm = sp[sp["n_mtypes"] >= 2].copy()
    return tix, sg, sp, sp_dm


# ---------------------------------------------------------------------------
# KALSHI 85-95
# ---------------------------------------------------------------------------
def load_kalshi():
    path = find_input("kalshi_legs_85_95.csv.gz")
    k = pd.read_csv(path, compression="gzip")
    if SMOKE:
        k = k.sample(frac=0.30, random_state=1)
    kn = k[k["sport"].astype(str).str.upper() == "NBA"].copy()
    kn = kn.rename(columns={"outcome_hit": "hit"})
    kn["date"] = kn["date"].astype(str)
    kn["placed_date"] = kn["date"]
    kn["hit"] = pd.to_numeric(kn["hit"], errors="coerce")
    kn = kn.dropna(subset=["hit", "ask"]).reset_index(drop=True)
    kn["hit"] = kn["hit"].astype(float)
    kn["ask"] = kn["ask"].astype(float)
    kn["bid"] = pd.to_numeric(kn["bid"], errors="coerce")
    kn["price"] = kn["ask"]
    kn["edge"] = kn["hit"] - kn["ask"]
    kn["is_holdout"] = False
    kn["side"] = kn["side"].astype(str).str.lower()
    kn["is_player"] = kn["leg_type"].astype(str).str.startswith("player")
    seg = kn["kalshi_ticker"].astype(str).str.split("-").str[-1]
    kn["line_num"] = pd.to_numeric(seg.str.extract(r"(\d+)$")[0], errors="coerce")
    kn["team_parsed"] = seg.str.extract(r"^([A-Z]+)")[0]
    kn["quote_minutes"] = pd.to_numeric(kn["quote_minutes_before_start"], errors="coerce")
    kn["width"] = kn["ask"] - kn["bid"]
    q = kn.groupby(["stat_family", "leg_type", "side"])["hit"].transform("mean")
    kn["q_hat"] = q
    return kn


def build_kalshi_pairs(kn):
    rows = []
    for game, g in kn.groupby("game", sort=False):
        n = len(g)
        if n < 2:
            continue
        pos = g.index.values
        ii, jj = np.triu_indices(n, k=1)
        a = g.iloc[ii]
        b = g.iloc[jj]
        df = pd.DataFrame({
            "idx1": pos[ii], "idx2": pos[jj],
            "game": game,
            "placed_date": a["date"].values,
            "is_holdout": False,
            "hit_both": a["hit"].values * b["hit"].values,
            "price_prod": a["ask"].values * b["ask"].values,
            "q_prod": a["q_hat"].values * b["q_hat"].values,
            "hi": a["hit"].values,
            "hj": b["hit"].values,
            "pi": a["ask"].values,
            "pj": b["ask"].values,
            "same_player": (a["player"].values == b["player"].values) & pd.notna(a["player"].values) & pd.notna(b["player"].values),
            "same_stat": a["stat_family"].values == b["stat_family"].values,
            "same_side": a["side"].values == b["side"].values,
            "same_team": (a["team"].values == b["team"].values) & pd.notna(a["team"].values) & pd.notna(b["team"].values),
            "lt1": a["leg_type"].values,
            "lt2": b["leg_type"].values,
            "stat1": a["stat_family"].values,
            "stat2": b["stat_family"].values,
            "side1": a["side"].values,
            "side2": b["side"].values,
            "ask1": a["ask"].values,
            "ask2": b["ask"].values,
            "team1": a["team"].values,
            "team2": b["team"].values,
            "team_parsed1": a["team_parsed"].values,
            "team_parsed2": b["team_parsed"].values,
            "line1": a["line_num"].values,
            "line2": b["line_num"].values,
            "qm1": a["quote_minutes"].values,
            "qm2": b["quote_minutes"].values,
            "width1": a["width"].values,
            "width2": b["width"].values,
            "is_player1": a["is_player"].values,
            "is_player2": b["is_player"].values,
        })
        rows.append(df)
    if not rows:
        return pd.DataFrame()
    p = pd.concat(rows, ignore_index=True)
    p["player_pair"] = (p["is_player1"] == True) & (p["is_player2"] == True)
    p["diff_player"] = p["player_pair"] & ~p["same_player"]
    p["both_game"] = (~p["is_player1"].astype(bool)) & (~p["is_player2"].astype(bool))
    p["player_same_stat"] = p["player_pair"] & p["same_player"] & p["same_stat"]
    p["player_diff_stat"] = p["player_pair"] & p["same_player"] & ~p["same_stat"]
    p["total_pair"] = (p["lt1"] == "game_total") & (p["lt2"] == "game_total")
    p["spread_pair"] = ((p["lt1"] == "game_team") & (p["lt2"] == "game_team") &
                        (p["stat1"] == "Spread") & (p["stat2"] == "Spread"))
    p["spread_same_team"] = p["spread_pair"] & (p["team_parsed1"] == p["team_parsed2"]) & pd.notna(p["team_parsed1"]) & pd.notna(p["team_parsed2"])
    p["spread_cross_team"] = p["spread_pair"] & ~p["spread_same_team"]
    p["gap"] = np.abs(p["line2"].values - p["line1"].values)
    yes1 = (p["side1"] == "yes").values
    l1 = p["line1"].values
    l2 = p["line2"].values
    ly = np.where(yes1, l1, l2)
    ln = np.where(yes1, l2, l1)
    p["coherent_opp"] = (~p["same_side"].values) & (ly < ln)
    p["me_opp"] = (~p["same_side"].values) & (ly > ln)
    p["nested_same_side"] = p["same_side"].values & (l1 != l2)
    # nested/linked flags for legs
    nested_mask = (
        (p["total_pair"].values & p["nested_same_side"].values) |
        (p["spread_same_team"].values & p["nested_same_side"].values) |
        (p["player_same_stat"].values & p["nested_same_side"].values)
    )
    coherent_mask = (
        (p["total_pair"].values & p["coherent_opp"].values) |
        (p["spread_same_team"].values & p["coherent_opp"].values) |
        (p["player_same_stat"].values & p["coherent_opp"].values)
    )
    me_mask = p["spread_same_team"].values & p["me_opp"].values
    p["nested_mask"] = nested_mask
    p["coherent_mask"] = coherent_mask
    p["me_mask"] = me_mask
    return p


def kalshi_leg_context(kn, kp):
    kn = kn.copy()
    def mark(col, mask):
        arr = np.zeros(len(kn), dtype=bool)
        if len(kp):
            arr[kp["idx1"].values[mask]] = True
            arr[kp["idx2"].values[mask]] = True
        kn[col] = arr
    mark("has_nested_partner", kp["nested_mask"].values.astype(bool))
    mark("has_coherent_partner", kp["coherent_mask"].values.astype(bool))
    mark("has_me_partner", kp["me_mask"].values.astype(bool))
    mark("has_same_player_diff_stat", kp["player_diff_stat"].values.astype(bool))
    mark("has_teammate_same_stat", (kp["diff_player"] & kp["same_team"] & kp["same_stat"]).values.astype(bool))
    mark("has_opponent_same_stat", (kp["diff_player"] & ~kp["same_team"].fillna(False) & kp["same_stat"]).values.astype(bool))
    mark("has_total_nested_partner", (kp["total_pair"] & kp["nested_same_side"]).values.astype(bool))
    mark("has_spread_nested_partner", (kp["spread_same_team"] & kp["nested_same_side"]).values.astype(bool))
    mark("has_player_nested_partner", (kp["player_same_stat"] & kp["nested_same_side"]).values.astype(bool))
    # nested pair leg price role
    hi_role = np.zeros(len(kn), dtype=bool)
    lo_role = np.zeros(len(kn), dtype=bool)
    if len(kp):
        nm = kp["nested_mask"].values.astype(bool)
        ask1 = kp["ask1"].values; ask2 = kp["ask2"].values
        idx1 = kp["idx1"].values; idx2 = kp["idx2"].values
        m1 = nm & (ask1 > ask2); hi_role[idx1[m1]] = True; lo_role[idx2[m1]] = True
        m2 = nm & (ask2 > ask1); hi_role[idx2[m2]] = True; lo_role[idx1[m2]] = True
    kn["nested_higher_price_leg"] = hi_role
    kn["nested_lower_price_leg"] = lo_role
    # any same-game partner (leg in a game with >=2 legs in extract)
    game_n = kn.groupby("game")["kalshi_ticker"].transform("size")
    kn["has_any_partner"] = game_n > 1
    kn["has_unlinked_partner"] = kn["has_any_partner"] & ~(kn["has_nested_partner"] | kn["has_coherent_partner"] | kn["has_me_partner"])
    return kn


def kalshi_leg_rules(kn):
    ask = kn["ask"]
    b9095 = (ask >= 0.90) & (ask <= 0.95)
    b8590 = (ask >= 0.85) & (ask < 0.90)
    rules = [
        ("k3_leg_has_nested_partner", "Kalshi 85-95c NBA leg with nested same-side partner (same game/entity)",
         kn["has_nested_partner"]),
        ("k3_leg_nested_higher_price_leg", "Kalshi 85-95c NBA leg that is the higher-price leg of a nested same-side pair",
         kn["nested_higher_price_leg"]),
        ("k3_leg_nested_lower_price_leg", "Kalshi 85-95c NBA leg that is the lower-price leg of a nested same-side pair",
         kn["nested_lower_price_leg"]),
        ("k3_leg_has_coherent_partner", "Kalshi 85-95c NBA leg with coherent opposite-side interval partner",
         kn["has_coherent_partner"]),
        ("k3_leg_has_me_partner", "Kalshi 85-95c NBA leg with mutually exclusive same-game partner",
         kn["has_me_partner"]),
        ("k3_leg_has_nested_or_coherent_partner", "Kalshi 85-95c NBA leg with any logically linked (nested or coherent) partner",
         kn["has_nested_partner"] | kn["has_coherent_partner"]),
        ("k3_leg_same_player_diff_stat_partner", "Kalshi 85-95c NBA leg with same-player different-stat partner",
         kn["has_same_player_diff_stat"]),
        ("k3_leg_teammate_same_stat_partner", "Kalshi 85-95c NBA leg with teammate same-stat partner",
         kn["has_teammate_same_stat"]),
        ("k3_leg_opponent_same_stat_partner", "Kalshi 85-95c NBA leg with opponent same-stat partner",
         kn["has_opponent_same_stat"]),
        ("k3_leg_has_unlinked_partner", "Kalshi 85-95c NBA leg with same-game partner but no logical link",
         kn["has_unlinked_partner"]),
        ("k3_leg_solo_no_partner", "Kalshi 85-95c NBA leg alone in game extract",
         ~kn["has_any_partner"]),
        ("k3_leg_total_nested_partner", "Kalshi 85-95c NBA game-total leg with nested same-side total partner",
         kn["has_total_nested_partner"]),
        ("k3_leg_spread_nested_partner", "Kalshi 85-95c NBA spread leg with nested same-side same-team partner",
         kn["has_spread_nested_partner"]),
        ("k3_leg_player_nested_partner", "Kalshi 85-95c NBA player leg with nested same-stat same-side partner",
         kn["has_player_nested_partner"]),
        ("k3_leg_nested_partner_90_95", "Kalshi 90-95c NBA leg with nested same-side partner",
         b9095 & kn["has_nested_partner"]),
        ("k3_leg_nested_partner_85_90", "Kalshi 85-90c NBA leg with nested same-side partner",
         b8590 & kn["has_nested_partner"]),
        ("k3_leg_coherent_partner_90_95", "Kalshi 90-95c NBA leg with coherent interval partner",
         b9095 & kn["has_coherent_partner"]),
        ("k3_leg_coherent_partner_85_90", "Kalshi 85-90c NBA leg with coherent interval partner",
         b8590 & kn["has_coherent_partner"]),
    ]
    return rules


def kalshi_pair_rules(kp):
    gap = kp["gap"]
    same_side = kp["same_side"]
    yes1 = kp["side1"] == "yes"
    yes2 = kp["side2"] == "yes"
    tt = kp["total_pair"]
    sp = kp["spread_pair"]
    spt = kp["spread_same_team"]
    spc = kp["spread_cross_team"]
    pp = kp["player_pair"]
    pss = kp["player_same_stat"]
    pds = kp["player_diff_stat"]
    both9095 = (kp["ask1"] >= 0.90) & (kp["ask2"] >= 0.90)
    both8590 = (kp["ask1"] >= 0.85) & (kp["ask1"] < 0.90) & (kp["ask2"] >= 0.85) & (kp["ask2"] < 0.90)
    both_narrow = (kp["width1"] <= 0.021) & (kp["width2"] <= 0.021)
    both_wide = ~both_narrow
    both_quote_le60 = (kp["qm1"] <= 60) & (kp["qm2"] <= 60)
    both_quote_gt60 = ~both_quote_le60
    # same-player diff-stat market combos (canonical)
    def has_stats(a, b):
        return (((kp["stat1"] == a) & (kp["stat2"] == b)) |
                ((kp["stat1"] == b) & (kp["stat2"] == a)))
    rules = [
        # total pairs: nested same-side side splits, gap splits; opposite coherent gap splits (no ME in 85-95 band)
        ("k3_pair_total_same_side_yes_yes", "Kalshi total+total nested same-side YES+YES (both over)",
         tt & same_side & yes1 & yes2),
        ("k3_pair_total_same_side_no_no", "Kalshi total+total nested same-side NO+NO (both under)",
         tt & same_side & ~yes1 & ~yes2),
        ("k3_pair_total_same_side_gap_le2", "Kalshi total+total nested same-side, line gap <=2",
         tt & same_side & (gap <= 2)),
        ("k3_pair_total_same_side_gap_3_6", "Kalshi total+total nested same-side, line gap 3-6",
         tt & same_side & (gap >= 3) & (gap <= 6)),
        ("k3_pair_total_same_side_gap_ge7", "Kalshi total+total nested same-side, line gap >=7",
         tt & same_side & (gap >= 7)),
        ("k3_pair_total_coherent_opp_gap_le44", "Kalshi total+total coherent opposite-side interval, line gap <=44",
         tt & ~same_side & kp["coherent_opp"] & (gap <= 44)),
        ("k3_pair_total_coherent_opp_gap_45_50", "Kalshi total+total coherent opposite-side interval, line gap 45-50",
         tt & ~same_side & kp["coherent_opp"] & (gap >= 45) & (gap <= 50)),
        ("k3_pair_total_coherent_opp_gap_gt50", "Kalshi total+total coherent opposite-side interval, line gap >50",
         tt & ~same_side & kp["coherent_opp"] & (gap > 50)),
        # spread pairs
        ("k3_pair_spread_same_team_same_side_no_no", "Kalshi spread+spread same-team nested same-side NO+NO",
         spt & same_side & ~yes1 & ~yes2),
        ("k3_pair_spread_same_team_same_side_yes_yes", "Kalshi spread+spread same-team nested same-side YES+YES",
         spt & same_side & yes1 & yes2),
        ("k3_pair_spread_same_team_same_side_gap_le2", "Kalshi spread+spread same-team nested same-side, line gap <=2",
         spt & same_side & (gap <= 2)),
        ("k3_pair_spread_same_team_same_side_gap_3_6", "Kalshi spread+spread same-team nested same-side, line gap 3-6",
         spt & same_side & (gap >= 3) & (gap <= 6)),
        ("k3_pair_spread_same_team_same_side_gap_ge7", "Kalshi spread+spread same-team nested same-side, line gap >=7",
         spt & same_side & (gap >= 7)),
        ("k3_pair_spread_same_team_coherent_opp", "Kalshi spread+spread same-team coherent opposite-side interval",
         spt & ~same_side & kp["coherent_opp"]),
        ("k3_pair_spread_same_team_me_opp", "Kalshi spread+spread same-team mutually exclusive opposite-side",
         spt & ~same_side & kp["me_opp"]),
        ("k3_pair_spread_cross_team_yes_yes", "Kalshi spread+spread cross-team YES+YES (both blowouts)",
         spc & same_side & yes1 & yes2),
        ("k3_pair_spread_cross_team_no_no", "Kalshi spread+spread cross-team NO+NO",
         spc & same_side & ~yes1 & ~yes2),
        ("k3_pair_spread_cross_team_mixed_side", "Kalshi spread+spread cross-team mixed-side",
         spc & ~same_side),
        # player same-stat nested gap splits and coherent interval gap splits (no ME in band)
        ("k3_pair_player_same_stat_same_side_gap1", "Kalshi same-player same-stat nested same-side, adjacent threshold (gap 1)",
         pss & same_side & (gap <= 1)),
        ("k3_pair_player_same_stat_same_side_gap_gt1", "Kalshi same-player same-stat nested same-side, threshold gap >1",
         pss & same_side & (gap > 1)),
        ("k3_pair_player_same_stat_coherent_opp_gap_le6", "Kalshi same-player same-stat coherent interval, line gap <=6",
         pss & ~same_side & (gap <= 6)),
        ("k3_pair_player_same_stat_coherent_opp_gap_gt6", "Kalshi same-player same-stat coherent interval, line gap >6",
         pss & ~same_side & (gap > 6)),
        # same-player diff-stat same-side splits
        ("k3_pair_same_player_diff_stat_same_side_pts_tpm", "Kalshi same-player PTS+3PM same-side pair",
         pds & same_side & has_stats("PTS", "3PM")),
        ("k3_pair_same_player_diff_stat_same_side_pts_reb", "Kalshi same-player PTS+REB same-side pair",
         pds & same_side & has_stats("PTS", "REB")),
        ("k3_pair_same_player_diff_stat_same_side_pts_ast", "Kalshi same-player PTS+AST same-side pair",
         pds & same_side & has_stats("PTS", "AST")),
        ("k3_pair_same_player_diff_stat_same_side_reb_ast", "Kalshi same-player REB+AST same-side pair",
         pds & same_side & has_stats("REB", "AST")),
        ("k3_pair_same_player_diff_stat_same_side_both90_95", "Kalshi same-player diff-stat same-side pair, both 90-95c",
         pds & same_side & both9095),
        ("k3_pair_same_player_diff_stat_same_side_both85_90", "Kalshi same-player diff-stat same-side pair, both 85-90c",
         pds & same_side & both8590),
        ("k3_pair_same_player_diff_stat_same_side_quote_le60", "Kalshi same-player diff-stat same-side pair, both quoted <=60 min",
         pds & same_side & both_quote_le60),
        ("k3_pair_same_player_diff_stat_same_side_quote_gt60", "Kalshi same-player diff-stat same-side pair, quoted >60 min",
         pds & same_side & both_quote_gt60),
        ("k3_pair_same_player_diff_stat_same_side_narrow_le2c", "Kalshi same-player diff-stat same-side pair, both bid-ask <=2c",
         pds & same_side & both_narrow),
        ("k3_pair_same_player_diff_stat_same_side_wide_gt2c", "Kalshi same-player diff-stat same-side pair, bid-ask >2c",
         pds & same_side & both_wide),
        # teammate/opponent same-stat bands
        ("k3_pair_teammates_same_stat_both85_90", "Kalshi teammate same-stat pair, both 85-90c",
         pp & kp["diff_player"] & kp["same_team"] & kp["same_stat"] & both8590),
        ("k3_pair_teammates_same_stat_both90_95", "Kalshi teammate same-stat pair, both 90-95c",
         pp & kp["diff_player"] & kp["same_team"] & kp["same_stat"] & both9095),
        ("k3_pair_opponents_same_stat_both85_90", "Kalshi opponent same-stat pair, both 85-90c",
         pp & kp["diff_player"] & ~kp["same_team"].fillna(False) & kp["same_stat"] & both8590),
        ("k3_pair_opponents_same_stat_both90_95", "Kalshi opponent same-stat pair, both 90-95c",
         pp & kp["diff_player"] & ~kp["same_team"].fillna(False) & kp["same_stat"] & both9095),
    ]
    return rules


def build_kalshi_ladders(kn):
    frames = []
    def agg_ladder(df, keys, kind):
        g = df.groupby(keys).agg(
            placed_date=("date", "first"),
            is_holdout=("is_holdout", "first"),
            n_legs=("market_ticker", "size"),
            all_hit=("hit", "min"),
            price_prod=("ask", "prod"),
            marg_prod=("q_hat", "prod"),
            line_nunique=("line_num", "nunique"),
        ).reset_index()
        g = g[(g["n_legs"] >= 2) & (g["line_nunique"] == g["n_legs"])].copy()
        g["kind"] = kind
        return g
    tt = kn[kn["leg_type"] == "game_total"].copy()
    tt["market_ticker"] = tt["kalshi_ticker"]
    tot = agg_ladder(tt, ["game", "date", "side"], "total")
    tot["side"] = tot["side"].astype(str)
    frames.append(tot)
    sp = kn[(kn["leg_type"] == "game_team") & (kn["stat_family"] == "Spread")].copy()
    sp["market_ticker"] = sp["kalshi_ticker"]
    spr = agg_ladder(sp, ["game", "date", "team_parsed", "side"], "spread")
    spr["side"] = spr["side"].astype(str)
    frames.append(spr)
    lad = pd.concat(frames, ignore_index=True)
    return lad


def kalshi_ladder_rules(lad):
    rules = [
        ("k3_ladder_total_same_side_len2plus", "Kalshi total nested same-side ladder >=2 legs, all-hit vs price product",
         (lad["kind"] == "total") & (lad["n_legs"] >= 2)),
        ("k3_ladder_total_same_side_len3plus", "Kalshi total nested same-side ladder >=3 legs, all-hit vs price product",
         (lad["kind"] == "total") & (lad["n_legs"] >= 3)),
        ("k3_ladder_total_yes_len2plus", "Kalshi total nested YES (over) ladder >=2 legs, all-hit vs price product",
         (lad["kind"] == "total") & (lad["side"] == "yes") & (lad["n_legs"] >= 2)),
        ("k3_ladder_total_no_len2plus", "Kalshi total nested NO (under) ladder >=2 legs, all-hit vs price product",
         (lad["kind"] == "total") & (lad["side"] == "no") & (lad["n_legs"] >= 2)),
        ("k3_ladder_total_no_len4plus", "Kalshi total nested NO (under) ladder >=4 legs, all-hit vs price product",
         (lad["kind"] == "total") & (lad["side"] == "no") & (lad["n_legs"] >= 4)),
        ("k3_ladder_spread_same_team_same_side_len2plus", "Kalshi same-team spread nested same-side ladder >=2 legs, all-hit vs price product",
         (lad["kind"] == "spread") & (lad["n_legs"] >= 2)),
        ("k3_ladder_spread_same_team_same_side_len3plus", "Kalshi same-team spread nested same-side ladder >=3 legs, all-hit vs price product",
         (lad["kind"] == "spread") & (lad["n_legs"] >= 3)),
        ("k3_ladder_spread_same_team_no_len2plus", "Kalshi same-team spread nested NO ladder >=2 legs, all-hit vs price product",
         (lad["kind"] == "spread") & (lad["side"] == "no") & (lad["n_legs"] >= 2)),
    ]
    return rules


# ---------------------------------------------------------------------------
# HISTORICAL FS
# ---------------------------------------------------------------------------
def pair_agg_gid(df, keys):
    grp = df.groupby(keys)
    a = grp.agg(sum_h=("hit", "sum"), sum_h2=("h2", "sum"),
                sum_q=("q", "sum"), sum_q2=("q2", "sum"), k=("hit", "size")).reset_index()
    a = a[a["k"] >= 2].copy()
    if len(a) == 0:
        return pd.DataFrame(columns=["gid", "obs", "exp", "n", "season"])
    a["obs"] = (a["sum_h"] ** 2 - a["sum_h2"]) / 2.0
    a["exp"] = (a["sum_q"] ** 2 - a["sum_q2"]) / 2.0
    a["n"] = a["k"] * (a["k"] - 1) / 2.0
    out = a.groupby("gid").agg(obs=("obs", "sum"), exp=("exp", "sum"), n=("n", "sum")).reset_index()
    seas = df.groupby("gid")["season"].first()
    out["season"] = out["gid"].map(seas)
    return out


def combine_tables(parts):
    out = None
    for df, sgn in parts:
        if df is None or len(df) == 0:
            continue
        d = df[["gid", "obs", "exp", "n", "season"]].copy()
        d["obs"] = d["obs"] * sgn
        d["exp"] = d["exp"] * sgn
        d["n"] = d["n"] * sgn
        if out is None:
            out = d
        else:
            m = out.merge(d, on="gid", how="outer", suffixes=("", "_r"))
            m["obs"] = m["obs"].fillna(0) + m["obs_r"].fillna(0)
            m["exp"] = m["exp"].fillna(0) + m["exp_r"].fillna(0)
            m["n"] = m["n"].fillna(0) + m["n_r"].fillna(0)
            m["season"] = m["season"].fillna(m["season_r"])
            out = m[["gid", "obs", "exp", "n", "season"]]
    if out is None:
        return pd.DataFrame(columns=["gid", "obs", "exp", "n", "season"])
    out = out[out["n"] > 0.5].copy()
    return out


def fs_variant_from_table(pg, vid, rule, note=None):
    if pg is None or len(pg) == 0:
        return dict(variant_id=vid, domain="fs_hist", rule=rule,
                    disc=dict(n=0, hit=None, price=None, edge=None, p=1.0, n_clusters=0),
                    hold=dict(n=0, hit=None, price=None, edge=None, p=1.0, n_clusters=0),
                    folds=[], fold_stability="n/a", fold_same_sign=0, note=note)
    pg = pg[pg["n"] > 0.5].copy()
    tot_n = float(pg["n"].sum())
    tot_obs = float(pg["obs"].sum())
    tot_exp = float(pg["exp"].sum())
    excess = pg["obs"].values - pg["exp"].values
    st = cluster_stats_sum(int(tot_n), tot_obs - tot_exp, pg["gid"].values, excess, pg["n"].values)
    obs_rate = tot_obs / tot_n if tot_n > 0 else None
    exp_rate = tot_exp / tot_n if tot_n > 0 else None
    fails = []
    sig = []
    for season, sub in pg.groupby("season"):
        s_n = float(sub["n"].sum())
        s_ex = float((sub["obs"] - sub["exp"]).sum())
        if s_n > 0:
            fails.append(dict(fold=str(season), n=int(s_n), mean=float(s_ex / s_n),
                              edge=float(s_ex / s_n), hit=float(sub["obs"].sum() / s_n),
                              price=float(sub["exp"].sum() / s_n)))
            sig.append(np.sign(s_ex / s_n))
        else:
            fails.append(dict(fold=str(season), n=0, mean=None, edge=None))
    ds = np.sign(st["mean"]) if st.get("mean") is not None else 0
    same = int(sum(1 for s in sig if s == ds and s != 0))
    out = dict(
        variant_id=vid, domain="fs_hist", rule=rule,
        disc=dict(n=int(tot_n), hit=obs_rate, price=exp_rate, edge=st.get("mean"),
                  corr_excess=st.get("mean"), p=float(st.get("p", 1.0)),
                  p_corr=float(st.get("p", 1.0)), n_clusters=int(st.get("n_clusters", 0)),
                  se=st.get("se")),
        hold=dict(n=0, hit=None, price=None, edge=None, p=1.0, n_clusters=0, corr_excess=None),
        folds=fails,
        fold_same_sign=same,
        fold_stability=f"{same}/{len(sig)}" if sig else "n/a",
        n_folds_nonempty=len(sig),
        note=note,
    )
    return out


def fs_same_player_market_agg(df, specs):
    """Aggregate explicit within-player same-market pairs by class/gap."""
    acc = {vid: {} for vid, _, _ in specs}
    hit = df["hit"].values.astype(float)
    qv = df["q"].values.astype(float)
    side = df["side"].values
    line = df["line"].values.astype(float)
    gid = df["gid"].values
    season = df["season"].values
    groups = df.groupby(["gid", "player_key", "market"], sort=False).indices
    for key, idx in groups.items():
        n = len(idx)
        if n < 2:
            continue
        ii, jj = np.triu_indices(n, 1)
        a = idx[ii]; b = idx[jj]
        obs = hit[a] * hit[b]
        exp = qv[a] * qv[b]
        s1 = side[a]; s2 = side[b]
        l1 = line[a]; l2 = line[b]
        same = s1 == s2
        y1 = s1 == "YES"
        ly = np.where(y1, l1, l2)
        ln = np.where(y1, l2, l1)
        cls = np.zeros(len(a), dtype=np.int8)
        cls[(~same) & (ly < ln)] = 1
        cls[(~same) & ~(ly < ln)] = 2
        gap = np.abs(l1 - l2)
        gval = gid[idx[0]]; sval = season[idx[0]]
        for vid, _, fn in specs:
            m = fn(cls, gap)
            if m.any():
                d = acc[vid].setdefault(gval, [0.0, 0.0, 0.0, sval])
                d[0] += float(obs[m].sum())
                d[1] += float(exp[m].sum())
                d[2] += float(m.sum())
    out = {}
    for vid, _, _ in specs:
        rows = []
        for gval, vals in acc[vid].items():
            if vals[2] > 0:
                rows.append(dict(gid=gval, obs=vals[0], exp=vals[1], n=vals[2], season=vals[3]))
        out[vid] = pd.DataFrame(rows) if rows else pd.DataFrame(columns=["gid", "obs", "exp", "n", "season"])
    return out


def run_fs(tests):
    path = find_input("fs_parlay_legs.parquet")
    cols = ["sport", "season", "date", "gid", "player_key", "market", "side", "line",
            "alt_dist", "ask", "fair", "hit", "price_source"]
    fs = pd.read_parquet(path, columns=cols, filters=[("sport", "=", "NBA")])
    if SMOKE:
        fs = fs.sample(frac=0.25, random_state=1)
    fs["hit"] = fs["hit"].astype(float)
    fs["h2"] = fs["hit"] ** 2
    diag = {}
    # ---- main lines: real-vig consensus_main, both sides ----
    main = fs[(fs["alt_dist"] == 0) & (fs["price_source"] == "consensus_main")].copy()
    main["q"] = main.groupby(["season", "market", "side"])["hit"].transform("mean")
    main["q2"] = main["q"] ** 2
    m_same_side = pair_agg_gid(main, ["gid", "market", "side"])
    m_all_mkt = pair_agg_gid(main, ["gid", "market"])
    m_same_player_mkt = pair_agg_gid(main, ["gid", "player_key", "market"])
    m_mixed = combine_tables([(m_all_mkt, 1), (m_same_side, -1), (m_same_player_mkt, -1)])
    tests.append(fs_variant_from_table(
        m_same_side, "fs_main_same_game_diff_player_same_market_same_side",
        "FS main lines (real-vig, both sides): same-game diff-player same-market same-side pair"))
    tests.append(fs_variant_from_table(
        m_mixed, "fs_main_same_game_diff_player_same_market_mixed_side",
        "FS main lines (real-vig, both sides): same-game diff-player same-market mixed-side pair"))
    # ---- alt lines: synthetic asks, outcome-only ----
    alt = fs[(fs["alt_dist"] > 0) & (fs["price_source"] == "translated_main_fair")].copy()
    alt["q"] = alt.groupby(["season", "market", "side", "alt_dist"])["hit"].transform("mean")
    alt["q2"] = alt["q"] ** 2
    band = alt[(alt["ask"] >= PRICE_LO) & (alt["ask"] <= PRICE_HI)].copy()
    band["q"] = band.groupby(["season", "market", "side", "alt_dist"])["hit"].transform("mean")
    band["q2"] = band["q"] ** 2
    # explicit same-player same-market pair class/gap aggregation (full alt + band)
    full_specs = [
        ("fs_alt_same_player_same_market_coherent_opp",
         "FS alt lines (synthetic ask, outcome-only): same-player same-market coherent interval opposite-side pair",
         lambda cls, gap: cls == 1),
        ("fs_alt_same_player_same_market_me_opp",
         "FS alt lines (synthetic ask, outcome-only): same-player same-market mutually exclusive opposite-side pair",
         lambda cls, gap: cls == 2),
        ("fs_alt_same_player_same_market_same_side_gap_le1",
         "FS alt lines (synthetic ask, outcome-only): same-player same-market same-side nested gap <=1",
         lambda cls, gap: (cls == 0) & (gap <= 1)),
        ("fs_alt_same_player_same_market_same_side_gap_gt1",
         "FS alt lines (synthetic ask, outcome-only): same-player same-market same-side nested gap >1",
         lambda cls, gap: (cls == 0) & (gap > 1)),
    ]
    full_tables = fs_same_player_market_agg(alt, full_specs)
    for vid, rule, _ in full_specs:
        tests.append(fs_variant_from_table(full_tables[vid], vid, rule))
    band_specs = [
        ("fs_band_alt_same_player_same_market_same_side_gap1",
         "FS 80-95 band alt lines (synthetic ask, outcome-only): same-player same-market same-side nested gap 1",
         lambda cls, gap: (cls == 0) & (gap <= 1)),
        ("fs_band_alt_same_player_same_market_same_side_gap_ge2",
         "FS 80-95 band alt lines (synthetic ask, outcome-only): same-player same-market same-side nested gap >=2",
         lambda cls, gap: (cls == 0) & (gap >= 2)),
        ("fs_band_alt_same_player_same_market_coherent_gap_le8",
         "FS 80-95 band alt lines (synthetic ask, outcome-only): same-player same-market coherent interval gap <=8",
         lambda cls, gap: (cls == 1) & (gap <= 8)),
        ("fs_band_alt_same_player_same_market_coherent_gap_gt8",
         "FS 80-95 band alt lines (synthetic ask, outcome-only): same-player same-market coherent interval gap >8",
         lambda cls, gap: (cls == 1) & (gap > 8)),
    ]
    band_tables = fs_same_player_market_agg(band, band_specs)
    for vid, rule, _ in band_specs:
        tests.append(fs_variant_from_table(band_tables[vid], vid, rule))
    # diagnostics: sanity counts vs R2
    diag["full_pair_counts"] = {v: int(t["n"].sum()) if len(t) else 0 for v, t in full_tables.items()}
    diag["band_pair_counts"] = {v: int(t["n"].sum()) if len(t) else 0 for v, t in band_tables.items()}
    # band same-player diff-market same-side by market pair
    markets = ["pts", "reb", "ast", "tpm"]
    market_tables = []
    for i in range(len(markets)):
        for j in range(i + 1, len(markets)):
            m1, m2 = markets[i], markets[j]
            sub = band[band["market"].isin([m1, m2])]
            side_all = pair_agg_gid(sub, ["gid", "player_key", "side"])
            w1 = pair_agg_gid(sub[sub["market"] == m1], ["gid", "player_key", "side"])
            w2 = pair_agg_gid(sub[sub["market"] == m2], ["gid", "player_key", "side"])
            cross = combine_tables([(side_all, 1), (w1, -1), (w2, -1)])
            vid = f"fs_band_alt_same_player_diff_market_same_side_{m1}_{m2}"
            rule = f"FS 80-95 band alt lines (synthetic ask, outcome-only): same-player diff-market same-side pair {m1}+{m2}"
            tests.append(fs_variant_from_table(cross, vid, rule))
            market_tables.append(cross)
    diag["diff_market_same_side_pair_sum_n"] = int(sum(t["n"].sum() for t in market_tables if len(t)))
    # band same-game diff-player stat/side partitions
    A = pair_agg_gid(band, ["gid", "player_key", "market", "side"])
    all_side = pair_agg_gid(band, ["gid", "side"])
    same_player_side = pair_agg_gid(band, ["gid", "player_key", "side"])
    same_stat_side_all = pair_agg_gid(band, ["gid", "market", "side"])
    C = combine_tables([(same_stat_side_all, 1), (A, -1)])
    B = combine_tables([(same_player_side, 1), (A, -1)])
    D = combine_tables([(all_side, 1), (A, -1), (B, -1), (C, -1)])
    A_m = combine_tables([(pair_agg_gid(band, ["gid", "player_key", "market"]), 1), (A, -1)])
    sp_all = pair_agg_gid(band, ["gid", "player_key"])
    sp_side = pair_agg_gid(band, ["gid", "player_key", "side"])
    B_m = combine_tables([(sp_all, 1), (sp_side, -1), (A_m, -1)])
    same_stat_side_ = pair_agg_gid(band, ["gid", "market", "side"])
    same_stat_all = pair_agg_gid(band, ["gid", "market"])
    C_m = combine_tables([(same_stat_all, 1), (same_stat_side_, -1), (A_m, -1)])
    all_all = pair_agg_gid(band, ["gid"])
    all_m = combine_tables([(all_all, 1), (all_side, -1)])
    D_m = combine_tables([(all_m, 1), (A_m, -1), (B_m, -1), (C_m, -1)])
    tests.append(fs_variant_from_table(
        C, "fs_band_alt_same_game_diff_player_same_stat_same_side",
        "FS 80-95 band alt lines (synthetic ask, outcome-only): same-game diff-player same-stat same-side pair"))
    tests.append(fs_variant_from_table(
        C_m, "fs_band_alt_same_game_diff_player_same_stat_mixed_side",
        "FS 80-95 band alt lines (synthetic ask, outcome-only): same-game diff-player same-stat mixed-side pair"))
    tests.append(fs_variant_from_table(
        D, "fs_band_alt_same_game_diff_player_diff_stat_same_side",
        "FS 80-95 band alt lines (synthetic ask, outcome-only): same-game diff-player diff-stat same-side pair"))
    tests.append(fs_variant_from_table(
        D_m, "fs_band_alt_same_game_diff_player_diff_stat_mixed_side",
        "FS 80-95 band alt lines (synthetic ask, outcome-only): same-game diff-player diff-stat mixed-side pair"))
    diag["band_same_game_diff_player_same_side_partition_sum_n"] = int(D["n"].sum() + C["n"].sum() + B["n"].sum() + A["n"].sum())
    meta = dict(main_rows=int(len(main)), main_games=int(main["gid"].nunique()),
                main_players=int(main["player_key"].nunique()),
                main_hit_mean=float(main["hit"].mean()),
                alt_rows=int(len(alt)), band_rows=int(len(band)),
                diag=diag,
                note="alt lines use translated_main_fair synthetic asks; outcomes only, no ROI/EDGE claim")
    return tests, meta


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------
def main():
    print("Input dir:", IN_DIR, "Output dir:", OUT_DIR, "SMOKE:", SMOKE, flush=True)
    rd, all_nba_rd = normalize_real_rd()
    pre, all_nba_pre = normalize_real_pre()
    all_nba_map = dict(all_nba_pre)
    all_nba_map.update(all_nba_rd)
    combined_raw = pd.concat([rd, pre], ignore_index=True)
    d = prepare_real_features(combined_raw, all_nba_map)
    d_pre = prepare_real_features(pre.copy(), all_nba_pre)
    print("Real combined NBA legs:", len(d), "holdout:", int(d["is_holdout"].sum()),
          "pre-replication legs:", len(d_pre), flush=True)
    folds_leg = split_folds(d.loc[~d["is_holdout"], "placed_date"], 3)

    variants = []
    diag = {}

    # ---- real pairs + leg flags (combined) ----
    pairs = build_real_pairs_r3(d)
    d = attach_leg_pair_flags(d, pairs)
    # pre pair frame / flags
    pairs_pre = build_real_pairs_r3(d_pre)
    d_pre = attach_leg_pair_flags(d_pre, pairs_pre)
    print("Real combined pairs:", len(pairs), "holdout pairs:", int(pairs["is_holdout"].sum()) if len(pairs) else 0, flush=True)
    if len(pairs):
        folds_pair = split_folds(pairs.loc[~pairs["is_holdout"], "placed_date"], 3)
    else:
        folds_pair = {}

    # real leg new variants
    b = d["band"]
    b8595 = d["band_85_95"]
    real_leg_rules = [
        ("r3_leg_band_linked_same_game_partner", "80-95c NBA leg with logically linked same-game partner (nested same-side or coherent interval)",
         b & d["has_linked_partner"]),
        ("r3_leg_band_nested_same_game_partner", "80-95c NBA leg with nested same-side partner",
         b & d["has_nested_partner"]),
        ("r3_leg_band_coherent_interval_partner", "80-95c NBA leg with coherent interval partner",
         b & d["has_coherent_partner"]),
        ("r3_leg_band_me_partner", "80-95c NBA leg with mutually exclusive partner",
         b & d["has_me_partner"]),
        ("r3_leg_band_same_player_diff_mtype_partner", "80-95c NBA leg with same-player diff-market partner",
         b & d["has_same_player_diff_mtype"]),
        ("r3_leg_band_same_player_pts_tpm_partner", "80-95c NBA leg with same-player PTS+3PM partner",
         b & d["has_same_player_pts_tpm"]),
        ("r3_leg_band_unlinked_same_game_partner", "80-95c NBA leg with same-game partner but no logical link",
         b & d["has_same_game_partner"] & ~d["has_linked_partner"]),
        ("r3_leg_8595_linked_same_game_partner", "85-95c NBA leg with logically linked same-game partner",
         b8595 & d["has_linked_partner"]),
    ]
    for vid, rule, mask in real_leg_rules:
        out = eval_leg(d, mask.values, folds_leg)
        variants.append(dict(variant_id=vid, domain="real_leg", rule=rule, **out))
    print("Real leg variants:", len(variants), flush=True)

    for vid, rule, mask in real_pair_rules_r3(pairs):
        out = eval_pair_frame(pairs, mask.values, folds_pair)
        variants.append(dict(variant_id=vid, domain="real_pair", rule=rule, **out))
    print("Real pair variants:", len(variants), flush=True)

    # real tickets
    tix, sg, sp, sp_dm = build_real_ticket_tables(d)
    ticket_rules = [
        ("r3_tix_has_linked_same_game_pair", "All-NBA ticket with >=1 logically linked same-game pair", tix["has_linked_pair"].fillna(False).values),
        ("r3_tix_no_linked_same_game_pair", "All-NBA ticket with no logically linked same-game pair", ~tix["has_linked_pair"].fillna(False).values),
        ("r3_tix_has_me_pair", "All-NBA ticket with >=1 mutually exclusive same-game pair", tix["has_me_pair"].fillna(False).values),
        ("r3_tix_has_same_player_diff_mtype_pair", "All-NBA ticket with >=1 same-player diff-market pair", tix["has_same_player_diff_mtype_pair"].fillna(False).values),
        ("r3_tix_has_pts_tpm_pair", "All-NBA ticket with >=1 same-player PTS+3PM pair", tix["has_pts_tpm_pair"].fillna(False).values),
    ]
    for vid, rule, mask in ticket_rules:
        out = eval_ticket_frame(tix, mask, folds_leg)
        variants.append(dict(variant_id=vid, domain="real_ticket", rule=rule, **out))
    for vid, rule, frame in [
        ("r3_cluster_same_game_linked_ge2", "All-NBA same-game cluster >=2 legs with >=1 logically linked pair", sg[sg["has_linked"].fillna(False)]),
        ("r3_cluster_same_game_all_band_ge2", "All-NBA same-game cluster >=2 legs, all legs 80-95c", sg[sg["all_band"]]),
        ("r3_cluster_same_player_diff_mtype_ge2", "All-NBA same-player cluster >=2 legs and >=2 distinct markets", sp_dm),
    ]:
        out = eval_ticket_frame(frame, np.ones(len(frame), bool), folds_leg)
        variants.append(dict(variant_id=vid, domain="real_ticket", rule=rule, **out))
    print("Real ticket variants:", len(variants), flush=True)

    # preholdout extract replication variants (no holdout)
    folds_pre = split_folds(d_pre["placed_date"], 3)
    pairs_pre_folds = split_folds(pairs_pre.loc[~pairs_pre["is_holdout"], "placed_date"], 3) if len(pairs_pre) else {}
    pb = d_pre["band"]
    pre_leg_rules = [
        ("r3_pre_leg_band_baseline_80_95", "Preholdout extract replication: 80-95c NBA leg baseline", pb),
        ("r3_pre_leg_band_no_partner_excl_live_prot", "Preholdout extract replication: 80-95c no-partner leg, excluding LIVE and PROT",
         pb & ~d_pre["has_same_game_partner"] & ~d_pre["prot_b"] & ~d_pre["live_b"]),
        ("r3_pre_leg_band_prot_not_live", "Preholdout extract replication: 80-95c PROT and pregame leg",
         pb & d_pre["prot_b"] & ~d_pre["live_b"]),
        ("r3_pre_leg_band_prop_pts", "Preholdout extract replication: 80-95c points prop leg",
         pb & (d_pre["mtype"] == "prop_pts")),
    ]
    for vid, rule, mask in pre_leg_rules:
        out = eval_leg(d_pre, mask.values, folds_pre)
        variants.append(dict(variant_id=vid, domain="real_pre", rule=rule, **out))
    for vid, rule, mask in [
        ("r3_pre_pair_same_player_diff_mtype_band_same_side",
         "Preholdout extract replication: same-player diff-market, both 80-95c, same side",
         pairs_pre["pair_same_player_diff_mtype_band_same_side"].values if len(pairs_pre) else np.array([], bool)),
    ]:
        out = eval_pair_frame(pairs_pre, mask, pairs_pre_folds)
        variants.append(dict(variant_id=vid, domain="real_pre", rule=rule, **out))
    print("Pre replication variants:", len(variants), flush=True)

    # diagnostics: real meta
    rd_hold_tickets = set(d.loc[d["is_holdout"], "ticket"].unique())
    diag["real_meta"] = dict(
        combined_legs=int(len(d)),
        rd_legs=int((d["source"] == "rd").sum()),
        pre_new_legs=int((d["source"] == "pre").sum()),
        holdout_legs=int(d["is_holdout"].sum()),
        discovery_legs=int((~d["is_holdout"]).sum()),
        holdout_tickets=int(len(rd_hold_tickets)),
        discovery_dates=int(d.loc[~d["is_holdout"], "placed_date"].nunique()),
        holdout_dates=sorted(d.loc[d["is_holdout"], "placed_date"].unique().tolist()),
        holdout_band_legs=int((d["band"] & d["is_holdout"]).sum()),
        n_pairs=int(len(pairs)),
        holdout_pairs=int(pairs["is_holdout"].sum()) if len(pairs) else 0,
        pre_slice_meta=dict(
            pre_legs=int(len(d_pre)), pre_tickets=int(d_pre["ticket"].nunique()),
            pre_dates=int(d_pre["placed_date"].nunique()),
            pre_band_legs=int(d_pre["band"].sum()),
            pre_pairs=int(len(pairs_pre)),
            overlap_tickets_with_rd=int(len(set(d_pre["ticket"]) & set(d["ticket"]))),
            note="real_legs_preholdout extract (Dec 1-27, no holdout) used as separate replication slice",
        ),
    )
    diag["real_pair_class_counts"] = dict(
        disc=dict(total_nested=int((pairs["pair_same_game_total_nested"] & ~pairs["is_holdout"]).sum()) if len(pairs) else 0,
                  total_coherent=int((pairs["pair_same_game_total_coherent"] & ~pairs["is_holdout"]).sum()) if len(pairs) else 0,
                  total_me=int((pairs["pair_same_game_total_me"] & ~pairs["is_holdout"]).sum()) if len(pairs) else 0,
                  team_total_cross_same_side=int((pairs["pair_same_game_team_total_cross_same_side"] & ~pairs["is_holdout"]).sum()) if len(pairs) else 0,
                  team_total_cross_mixed=int((pairs["pair_same_game_team_total_cross_mixed_side"] & ~pairs["is_holdout"]).sum()) if len(pairs) else 0,
                  spread_nested=int((pairs["pair_same_game_spread_nested"] & ~pairs["is_holdout"]).sum()) if len(pairs) else 0,
                  spread_me=int((pairs["pair_same_game_spread_me"] & ~pairs["is_holdout"]).sum()) if len(pairs) else 0,
                  linked_any=int((pairs["pair_same_game_linked_any"] & ~pairs["is_holdout"]).sum()) if len(pairs) else 0,
                  me_any=int((pairs["pair_same_game_me_any"] & ~pairs["is_holdout"]).sum()) if len(pairs) else 0),
        hold=dict(total_nested=int((pairs["pair_same_game_total_nested"] & pairs["is_holdout"]).sum()) if len(pairs) else 0,
                  total_coherent=int((pairs["pair_same_game_total_coherent"] & pairs["is_holdout"]).sum()) if len(pairs) else 0,
                  total_me=int((pairs["pair_same_game_total_me"] & pairs["is_holdout"]).sum()) if len(pairs) else 0,
                  team_total_cross_same_side=int((pairs["pair_same_game_team_total_cross_same_side"] & pairs["is_holdout"]).sum()) if len(pairs) else 0,
                  team_total_cross_mixed=int((pairs["pair_same_game_team_total_cross_mixed_side"] & pairs["is_holdout"]).sum()) if len(pairs) else 0,
                  spread_nested=int((pairs["pair_same_game_spread_nested"] & pairs["is_holdout"]).sum()) if len(pairs) else 0,
                  spread_me=int((pairs["pair_same_game_spread_me"] & pairs["is_holdout"]).sum()) if len(pairs) else 0,
                  linked_any=int((pairs["pair_same_game_linked_any"] & pairs["is_holdout"]).sum()) if len(pairs) else 0,
                  me_any=int((pairs["pair_same_game_me_any"] & pairs["is_holdout"]).sum()) if len(pairs) else 0),
    )

    # ---- Kalshi 85-95 ----
    kn = load_kalshi()
    print("Kalshi NBA legs:", len(kn), flush=True)
    kfolds = split_folds(kn["date"], 3)
    kp = build_kalshi_pairs(kn)
    print("Kalshi within-game pairs:", len(kp), flush=True)
    kn = kalshi_leg_context(kn, kp)
    for vid, rule, mask in kalshi_leg_rules(kn):
        out = eval_leg(kn, np.asarray(mask, bool), kfolds)
        variants.append(dict(variant_id=vid, domain="kalshi85_leg", rule=rule, **out))
    for vid, rule, mask in kalshi_pair_rules(kp):
        out = eval_pair_frame(kp, mask.values, kfolds)
        variants.append(dict(variant_id=vid, domain="kalshi85_pair", rule=rule, **out))
    lad = build_kalshi_ladders(kn)
    print("Kalshi ladders:", len(lad), flush=True)
    for vid, rule, mask in kalshi_ladder_rules(lad):
        out = eval_ticket_frame(lad, mask.values, kfolds)
        variants.append(dict(variant_id=vid, domain="kalshi85_ladder", rule=rule, **out))
    print("Kalshi variants total:", len(variants), flush=True)

    # diagnostics: structural jackknife by date for key new rules
    def jack_pair(mask):
        sub = kp[np.asarray(mask, bool)]
        if len(sub) == 0:
            return dict(n_clusters=0)
        pi = float(sub["hi"].mean()); pj = float(sub["hj"].mean())
        ce = sub["hit_both"].values - pi * pj
        return jackknife_cluster(ce, sub["placed_date"].values)
    diag["kalshi_structural_jackknife"] = dict(
        total_same_side_all=jack_pair((kp["total_pair"] & kp["same_side"]).values),
        total_coherent_opp_all=jack_pair((kp["total_pair"] & ~kp["same_side"] & kp["coherent_opp"]).values),
        spread_same_team_same_side_all=jack_pair((kp["spread_same_team"] & kp["same_side"]).values),
        spread_same_team_coherent_all=jack_pair((kp["spread_same_team"] & ~kp["same_side"] & kp["coherent_opp"]).values),
        spread_cross_team_mixed_all=jack_pair((kp["spread_cross_team"] & ~kp["same_side"]).values),
        player_same_stat_same_side_all=jack_pair((kp["player_same_stat"] & kp["same_side"]).values),
        player_same_stat_coherent_all=jack_pair((kp["player_same_stat"] & ~kp["same_side"]).values),
        same_player_diff_stat_same_side_all=jack_pair((kp["player_diff_stat"] & kp["same_side"]).values),
    )
    diag["kalshi_meta"] = dict(
        n_legs=int(len(kn)), games=int(kn["game"].nunique()),
        dates=int(kn["date"].nunique()),
        date_min=str(kn["date"].min()), date_max=str(kn["date"].max()),
        n_pairs=int(len(kp)),
        ladders=dict(total_ladders=int((lad["kind"] == "total").sum()),
                     spread_ladders=int((lad["kind"] == "spread").sum()),
                     total_len3plus=int(((lad["kind"] == "total") & (lad["n_legs"] >= 3)).sum())),
        holdout_rows=0,
    )

    # ---- historical FS ----
    fs_variants, fs_meta = run_fs([])
    print("FS variants:", len(fs_variants), flush=True)
    all_variants = variants + fs_variants
    diag["fs_meta"] = fs_meta

    # ---- BH + Bonferroni + verdicts ----
    m_all = len(all_variants)
    pvals_all = []
    for v in all_variants:
        pv = v["disc"].get("p", 1.0)
        pvals_all.append(1.0 if pv is None or not np.isfinite(pv) else float(pv))
    reject2, qadj2 = bh_adjust(pvals_all, q=0.10)
    bonf10_all = 0.10 / m_all if m_all else 1.0
    bonf05_all = 0.05 / m_all if m_all else 1.0
    NO_HOLD = {"fs_hist", "kalshi85_leg", "kalshi85_pair", "kalshi85_ladder", "real_pre"}
    for v, r, qa, pv in zip(all_variants, reject2, qadj2, pvals_all):
        v["disc"]["bh_pass"] = bool(r)
        v["disc"]["q_bh"] = float(qa)
        v["disc"]["bonf_pass_010"] = bool(pv <= bonf10_all)
        v["disc"]["bonf_pass_005"] = bool(pv <= bonf05_all)
        dom = v["domain"]
        disc = v["disc"]; hold = v["hold"]
        n_d = int(disc.get("n", 0) or 0)
        n_h = int(hold.get("n", 0) or 0)
        nfolds = int(v.get("n_folds_nonempty", 0) or 0)
        fsame = int(v.get("fold_same_sign", 0) or 0)
        if dom in NO_HOLD:
            if n_d == 0:
                verdict = "INCONCLUSIVE (no rows)"
            elif not r:
                verdict = "NOT CONFIRMED (BH fail)"
            elif nfolds < 3:
                verdict = "NOT CONFIRMED (folds incomplete)"
            elif fsame < nfolds:
                verdict = "NOT CONFIRMED (fails fold replication)"
            elif dom == "real_pre":
                verdict = "INCONCLUSIVE (no holdout in preholdout extract)"
            else:
                verdict = "INCONCLUSIVE (no holdout coverage in extract)"
        else:
            if n_d < 30:
                verdict = "INCONCLUSIVE (small discovery n)"
            elif not r:
                verdict = "NOT CONFIRMED (BH fail)"
            elif nfolds < 3:
                verdict = "NOT CONFIRMED (folds incomplete)"
            elif fsame < nfolds:
                verdict = "NOT CONFIRMED (fails fold replication)"
            elif n_h < 20:
                verdict = "INCONCLUSIVE (holdout n<20)"
            else:
                if dom == "real_pair":
                    dval = disc.get("corr_excess") or 0
                    hval = hold.get("corr_excess") or 0
                else:
                    dval = disc.get("edge") or 0
                    hval = hold.get("edge") or 0
                dsign = np.sign(dval); hsign = np.sign(hval)
                verdict = "CONFIRMED" if (dsign == hsign and dsign != 0) else "NOT CONFIRMED (holdout sign flip)"
        v["verdict"] = verdict

    def conv(o):
        if isinstance(o, dict):
            return {k: conv(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [conv(v) for v in o]
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.bool_,)):
            return bool(o)
        if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
            return None
        return o

    summary = conv(dict(
        lane="GB200-004-R3_nba_D_correlation_refill3",
        sport="NBA",
        seed=SEED,
        smoke=SMOKE,
        generated_utc=pd.Timestamp.utcnow().isoformat(),
        decision_rule=dict(
            holdout_start=HOLD_DATE,
            band="0.80 <= price <= 0.95",
            bh_q=0.10,
            cluster_unit_real="placed_date",
            cluster_unit_kalshi="date",
            cluster_unit_fs="gid",
            folds="3 discovery date folds (real, Kalshi) or 3 seasons (FS)",
            verdict_rule="CONFIRMED = BH pass + 3/3 same-sign folds + holdout n>=20 + same-sign holdout; NOT CONFIRMED = BH/fold fail or holdout sign flip; INCONCLUSIVE = small n or no holdout coverage",
            pair_primary_metric="correlation excess = both-hit minus product of observed leg marginals in subset; price-product edge reported separately",
        ),
        variant_count=m_all,
        variant_counts=pd.Series([v["domain"] for v in all_variants]).value_counts().to_dict(),
        bh_pass_count=int(sum(1 for v in all_variants if v["disc"].get("bh_pass"))),
        bonf_010_pass_count=int(sum(1 for v in all_variants if v["disc"].get("bonf_pass_010"))),
        bonf_005_pass_count=int(sum(1 for v in all_variants if v["disc"].get("bonf_pass_005"))),
        verdict_counts=pd.Series([v["verdict"].split(" (")[0] for v in all_variants]).value_counts().to_dict(),
        diagnostics=diag,
        variants=all_variants,
    ))
    (OUT_DIR / "d_corr_r3_result.json").write_text(json.dumps(summary, indent=1))
    with open(OUT_DIR / "d_corr_r3_ledger.jsonl", "w") as f:
        for v in all_variants:
            f.write(json.dumps(conv(v)) + "\n")
    rows = []
    for v in all_variants:
        disc = v["disc"]; hold = v["hold"]
        rows.append(dict(
            variant_id=v["variant_id"], domain=v["domain"], rule=v["rule"],
            disc_n=disc.get("n"), disc_hit=disc.get("hit"), disc_price=disc.get("price"),
            disc_edge=disc.get("edge"), disc_corr=disc.get("corr_excess"),
            disc_p=disc.get("p"), disc_q_bh=disc.get("q_bh"),
            disc_bh=disc.get("bh_pass"), disc_bonf010=disc.get("bonf_pass_010"),
            fold_stability=v.get("fold_stability"),
            hold_n=hold.get("n"), hold_hit=hold.get("hit"), hold_price=hold.get("price"),
            hold_edge=hold.get("edge"), hold_corr=hold.get("corr_excess"),
            hold_p=hold.get("p"),
            verdict=v["verdict"],
        ))
    pd.DataFrame(rows).to_csv(OUT_DIR / "d_corr_r3_ledger.csv", index=False)

    print("\n=== REFILL R3 SUMMARY ===")
    print("variants:", m_all, "BH pass:", summary["bh_pass_count"],
          "Bonf10:", summary["bonf_010_pass_count"], "verdicts:", summary["verdict_counts"])
    print("\n--- BH-pass variants ---")
    for v in all_variants:
        if v["disc"].get("bh_pass"):
            disc = v["disc"]; hold = v["hold"]
            print(f"{v['variant_id']:55s} {v['domain']:14s} n={disc.get('n')} edge={disc.get('edge')} "
                  f"corr={disc.get('corr_excess')} q={disc.get('q_bh'):.3f} fold={v.get('fold_stability')} "
                  f"hn={hold.get('n')} hedge={hold.get('edge')} hcorr={hold.get('corr_excess')} | {v['verdict']}")
    print("\n--- structural diagnostic ---")
    print(json.dumps(conv(diag.get("kalshi_structural_jackknife")), indent=1))
    print("\nDONE")


if __name__ == "__main__":
    main()
