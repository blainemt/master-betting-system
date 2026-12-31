#!/usr/bin/env python3
"""GB200-004 R2 (refill pass 2) NBA D_correlation.

New variants and red-team of prior GB200-004 candidates.
Research only. No bets, no database access. Read-only analysis of derived extracts.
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


def eval_diff_frame(diffs, folds_map):
    out = {}
    if diffs is None or len(diffs) == 0:
        empty = dict(n=0, hit=None, price=None, edge=None, p=1.0, n_clusters=0)
        out["disc"] = dict(empty); out["hold"] = dict(empty)
        add_fold_fields(out, [], None)
        return out
    for name, mm in [("disc", ~diffs["is_holdout"].values), ("hold", diffs["is_holdout"].values)]:
        sub = diffs[mm]
        n = int(len(sub))
        if n == 0:
            out[name] = dict(n=0, hit=None, price=None, edge=None, p=1.0, n_clusters=0)
            continue
        ev = sub["edge"].values.astype(float)
        st = cluster_stats(ev, sub["placed_date"].values)
        out[name] = dict(n=n, hit=float(sub["treat_hit"].mean()) if "treat_hit" in sub else None,
                         price=float(sub["treat_price"].mean()) if "treat_price" in sub else None,
                         edge=float(ev.mean()), p=float(st["p"]), n_clusters=int(st["n_clusters"]),
                         se=st.get("se"))
    dsub = diffs[~diffs["is_holdout"].values]
    folds = []
    if len(dsub) > 0:
        fm = fold_summary(dsub["edge"].values, dsub["placed_date"].values, folds_map)
        for f in fm:
            f["edge"] = f["mean"]
            f["hit"] = None; f["price"] = None
        folds = fm
    add_fold_fields(out, folds, out["disc"].get("edge"))
    return out


# ---------------------------------------------------------------------------
# LOAD DATA
# ---------------------------------------------------------------------------
def load_real():
    path = find_input("real_distinct_legs.parquet")
    allx = pd.read_parquet(path, columns=["ticket", "sport"])
    tix_sports = allx.groupby("ticket")["sport"].nunique()
    all_nba_tix = set(tix_sports[tix_sports == 1].index)
    d = pd.read_parquet(path)
    if SMOKE:
        d = d.sample(frac=0.25, random_state=1)
    d = d[d["sport"] == "nba"].copy()
    d["placed_date"] = d["placed_date"].astype(str)
    d["is_holdout"] = d["is_holdout"].astype(int) == 1
    d["all_nba_ticket"] = d["ticket"].isin(all_nba_tix)
    d = d.drop_duplicates(["ticket", "market_ticker"]).reset_index(drop=True)
    d["tix_n_nba"] = d.groupby("ticket")["market_ticker"].transform("size")
    d["n_games_nba"] = d.groupby("ticket")["game_key"].transform("nunique")
    d["same_game_n"] = d.groupby(["ticket", "game_key"])["market_ticker"].transform("size")
    d["same_player_n"] = d.groupby(["ticket", "player", "game_key"])["market_ticker"].transform("size")
    d["same_player_mtype_n"] = d.groupby(["ticket", "player", "game_key", "mtype"])["market_ticker"].transform("size")
    d["same_mtype_game_n"] = d.groupby(["ticket", "game_key", "mtype"])["market_ticker"].transform("size")
    d["same_team_game_n"] = d.groupby(["ticket", "game_key", "subject_team"])["market_ticker"].transform("size")
    game_teams = d.groupby(["ticket", "game_key"])["subject_team"].nunique()
    d["game_teams_n"] = d.set_index(["ticket", "game_key"]).index.map(game_teams).values
    d["has_same_game_partner"] = d["same_game_n"] > 1
    d["has_same_player_partner"] = (d["same_player_n"] > 1) & d["player"].notna()
    d["has_same_player_diff_mtype"] = d["has_same_player_partner"] & (d["same_player_n"] > d["same_player_mtype_n"])
    d["has_same_mtype_partner"] = d["same_mtype_game_n"] > 1
    d["has_same_team_partner"] = (d["same_team_game_n"] > 1) & d["subject_team"].notna()
    d["has_opp_team_partner"] = (d["game_teams_n"] >= 2) & d["has_same_game_partner"]
    d["single_game_ticket"] = d["n_games_nba"] == 1
    tix_min_p = d.groupby("ticket")["price"].transform("min")
    tix_max_p = d.groupby("ticket")["price"].transform("max")
    d["all_ticket_legs_80_95"] = (tix_min_p >= PRICE_LO) & (tix_max_p <= PRICE_HI)
    d["all_ticket_legs_90_95"] = (tix_min_p >= 0.90) & (tix_max_p <= PRICE_HI)
    d["band"] = (d["price"] >= PRICE_LO) & (d["price"] <= PRICE_HI)
    d["band_80_85"] = (d["price"] >= 0.80) & (d["price"] < 0.85)
    d["band_85_90"] = (d["price"] >= 0.85) & (d["price"] < 0.90)
    d["band_90_95"] = (d["price"] >= 0.90) & (d["price"] <= 0.95)
    d["band_85_95"] = (d["price"] >= 0.85) & (d["price"] <= 0.95)
    d["prot_b"] = d["prot"].fillna(False).astype(bool)
    d["live_b"] = d["live"].fillna(False).astype(bool)
    d["edge"] = d["hit"].astype(float) - d["price"].astype(float)
    d["side_yes"] = d["side"].astype(str).str.lower() == "yes"
    d["is_prop"] = d["mtype"].astype(str).str.startswith("prop")
    d["is_game_line"] = ~d["is_prop"]
    d["price_bucket"] = pd.cut(d["price"], [0, 0.5, 0.8, 0.85, 0.90, 0.95, 1.0001],
                               right=False, labels=False).astype(float)
    d["tix_size_bucket"] = np.where(d["tix_n_nba"] <= 4, 0, np.where(d["tix_n_nba"] <= 14, 1, 2))
    # discovery-fitted marginal q by mtype x side x price bucket (applied to holdout untouched)
    disc = d[~d["is_holdout"]]
    qmap = disc.groupby(["mtype", "side", "price_bucket"])["hit"].mean()
    overall_q = float(disc["hit"].mean()) if len(disc) else 0.5
    keys = pd.MultiIndex.from_arrays([d["mtype"], d["side"], d["price_bucket"]])
    q = qmap.reindex(keys).values.astype(float)
    d["q_hat"] = np.where(np.isfinite(q), q, overall_q)
    return d


# ---------------------------------------------------------------------------
# REAL LEG VARIANTS (new)
# ---------------------------------------------------------------------------
def real_leg_rules(d):
    b = d["band"]
    p3 = d["mtype"] == "prop_3pt"
    pr = d["mtype"] == "prop_reb"
    pp = d["mtype"] == "prop_pts"
    pa = d["mtype"] == "prop_ast"
    pra = d["mtype"] == "prop_pra"
    other_props = d["is_prop"] & ~(p3 | pr | pp | pa | pra)
    sy = d["side_yes"]
    rules = [
        ("r2_band_prop_3pt", "80-95c NBA leg, 3-pointers prop", b & p3),
        ("r2_band_prop_reb", "80-95c NBA leg, rebounds prop", b & pr),
        ("r2_band_prop_pts", "80-95c NBA leg, points prop", b & pp),
        ("r2_band_prop_ast", "80-95c NBA leg, assists prop", b & pa),
        ("r2_band_prop_pra", "80-95c NBA leg, PRA combo prop", b & pra),
        ("r2_band_prop_other", "80-95c NBA leg, other player prop", b & other_props),
        ("r2_band_team_total", "80-95c NBA leg, team total", b & (d["mtype"] == "team_total")),
        ("r2_band_game_total", "80-95c NBA leg, game total", b & (d["mtype"] == "total")),
        ("r2_band_spread", "80-95c NBA leg, spread", b & ((d["mtype"] == "spread") | (d["mtype"] == "alt_spread"))),
        ("r2_band_side_yes", "80-95c NBA leg, side YES (over/yes)", b & sy),
        ("r2_band_side_no", "80-95c NBA leg, side NO (under/no)", b & ~sy),
        ("r2_band_prop_side_yes", "80-95c NBA player prop, side YES", b & d["is_prop"] & sy),
        ("r2_band_prop_side_no", "80-95c NBA player prop, side NO", b & d["is_prop"] & ~sy),
        ("r2_band_player_prop", "80-95c NBA leg, any player prop", b & d["is_prop"]),
        ("r2_band_game_line", "80-95c NBA leg, any game line", b & d["is_game_line"]),
        ("r2_band_period_full", "80-95c NBA leg, full-game period", b & (d["period"].astype(str) == "full")),
        ("r2_band_period_part", "80-95c NBA leg, partial period", b & (d["period"].astype(str) != "full")),
        ("r2_band_prot_not_live", "80-95c NBA leg, PROT and pregame", b & d["prot_b"] & ~d["live_b"]),
        ("r2_band_live_not_prot", "80-95c NBA leg, LIVE and non-PROT", b & d["live_b"] & ~d["prot_b"]),
        ("r2_band_neither_prot_live", "80-95c NBA leg, neither PROT nor LIVE", b & ~d["prot_b"] & ~d["live_b"]),
        ("r2_band_lead_h_ge3", "80-95c NBA leg, lead_h >= 3h", b & (d["lead_h"] >= 3)),
        ("r2_band_lead_h_lt3", "80-95c NBA leg, lead_h < 3h", b & (d["lead_h"] < 3)),
        ("r2_band_same_game_partner_1", "80-95c leg, exactly 1 same-game partner", b & (d["same_game_n"] == 2)),
        ("r2_band_same_game_partner_2plus", "80-95c leg, 2+ same-game partners", b & (d["same_game_n"] >= 3)),
        ("r2_band_no_partner_prop_only", "80-95c prop leg with NO same-game partner", b & d["is_prop"] & ~d["has_same_game_partner"]),
        ("r2_band_no_partner_85_95", "85-95c leg with NO same-game partner", b & d["band_85_95"] & ~d["has_same_game_partner"]),
        ("r2_band_no_partner_excl_live_prot", "80-95c no-partner leg, excluding LIVE and PROT", b & ~d["has_same_game_partner"] & ~d["live_b"] & ~d["prot_b"]),
        ("r2_band_no_partner_live", "80-95c no-partner leg that is LIVE", b & ~d["has_same_game_partner"] & d["live_b"]),
        ("r2_band_no_partner_prot", "80-95c no-partner leg that is PROT", b & ~d["has_same_game_partner"] & d["prot_b"]),
        ("r2_band_prot_and_live", "80-95c PROT leg that is also LIVE", b & d["prot_b"] & d["live_b"]),
        ("r2_band_prot_85_95", "85-95c PROT leg", b & d["prot_b"] & d["band_85_95"]),
        ("r2_band_prot_80_85", "80-85c PROT leg", b & d["prot_b"] & d["band_80_85"]),
    ]
    return rules


# ---------------------------------------------------------------------------
# REAL PAIRS
# ---------------------------------------------------------------------------
def build_real_pairs(d):
    rows = []
    for ticket, g in d.groupby("ticket", sort=False):
        n = len(g)
        if n < 2:
            continue
        ii, jj = np.triu_indices(n, k=1)
        gi = g.iloc[ii]
        gj = g.iloc[jj]
        df = pd.DataFrame({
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
            "same_game": gi["game_key"].values == gj["game_key"].values,
            "same_player": (gi["player"].values == gj["player"].values) & pd.notna(gi["player"].values) & pd.notna(gj["player"].values),
            "same_mtype": gi["mtype"].values == gj["mtype"].values,
            "same_team": (gi["subject_team"].values == gj["subject_team"].values) & pd.notna(gi["subject_team"].values) & pd.notna(gj["subject_team"].values),
            "opp_team": (gi["game_key"].values == gj["game_key"].values) & pd.notna(gi["subject_team"].values) & pd.notna(gj["subject_team"].values) & (gi["subject_team"].values != gj["subject_team"].values),
            "both_band": gi["band"].values & gj["band"].values,
            "both_90_95": gi["band_90_95"].values & gj["band_90_95"].values,
            "both_80_90": (gi["price"].values >= 0.80) & (gi["price"].values < 0.90) & (gj["price"].values >= 0.80) & (gj["price"].values < 0.90),
            "same_side": gi["side"].values == gj["side"].values,
            "mtype1": gi["mtype"].values,
            "mtype2": gj["mtype"].values,
            "is_prop1": gi["is_prop"].values,
            "is_prop2": gj["is_prop"].values,
            "same_player_same_mtype": (gi["player"].values == gj["player"].values) & pd.notna(gi["player"].values) & pd.notna(gj["player"].values) & (gi["mtype"].values == gj["mtype"].values),
        })
        rows.append(df)
    if not rows:
        return pd.DataFrame()
    p = pd.concat(rows, ignore_index=True)
    p["same_game_diff_player"] = p["same_game"] & ~p["same_player"]
    p["cross_game"] = ~p["same_game"]
    p["same_player_diff_mtype"] = p["same_player"] & ~p["same_mtype"]
    p["prop_prop"] = p["is_prop1"] & p["is_prop2"]
    p["pts_pts"] = ((p["mtype1"] == "prop_pts") & (p["mtype2"] == "prop_pts"))
    p["reb_reb"] = ((p["mtype1"] == "prop_reb") & (p["mtype2"] == "prop_reb"))
    p["tpm_tpm"] = ((p["mtype1"] == "prop_3pt") & (p["mtype2"] == "prop_3pt"))
    p["ast_ast"] = ((p["mtype1"] == "prop_ast") & (p["mtype2"] == "prop_ast"))
    p["pair_key"] = [None] * len(p)
    return p


def real_pair_rules(p):
    rules = [
        ("r2_pair_same_game_diff_player_band_mixed_side", "Same-game diff-player, both 80-95c, mixed sides", p["same_game_diff_player"] & p["both_band"] & ~p["same_side"]),
        ("r2_pair_same_game_diff_player_band_same_side", "Same-game diff-player, both 80-95c, same side", p["same_game_diff_player"] & p["both_band"] & p["same_side"]),
        ("r2_pair_same_game_same_mtype_band_same_side", "Same-game diff-player same-market, both 80-95c, same side", p["same_game"] & ~p["same_player"] & p["same_mtype"] & p["both_band"] & p["same_side"]),
        ("r2_pair_same_game_same_mtype_band_mixed_side", "Same-game diff-player same-market, both 80-95c, mixed sides", p["same_game"] & ~p["same_player"] & p["same_mtype"] & p["both_band"] & ~p["same_side"]),
        ("r2_pair_same_game_pts_pts_band", "Same-game diff-player pts+pts, both 80-95c", p["same_game_diff_player"] & p["both_band"] & p["pts_pts"]),
        ("r2_pair_same_game_reb_reb_band", "Same-game diff-player reb+reb, both 80-95c", p["same_game_diff_player"] & p["both_band"] & p["reb_reb"]),
        ("r2_pair_same_game_tpm_tpm_band", "Same-game diff-player 3pt+3pt, both 80-95c", p["same_game_diff_player"] & p["both_band"] & p["tpm_tpm"]),
        ("r2_pair_same_game_ast_ast_band", "Same-game diff-player ast+ast, both 80-95c", p["same_game_diff_player"] & p["both_band"] & p["ast_ast"]),
        ("r2_pair_same_game_teammate_same_mtype_band", "Same-game teammate same-market, both 80-95c", p["same_game"] & ~p["same_player"] & p["same_team"] & p["same_mtype"] & p["both_band"]),
        ("r2_pair_same_game_opponent_same_mtype_band", "Same-game opponent same-market, both 80-95c", p["same_game"] & ~p["same_player"] & p["opp_team"] & p["same_mtype"] & p["both_band"]),
        ("r2_pair_same_game_teammate_90_95", "Same-game teammate, both 90-95c", p["same_game"] & ~p["same_player"] & p["same_team"] & p["both_90_95"]),
        ("r2_pair_same_game_opponent_90_95", "Same-game opponent, both 90-95c", p["same_game"] & ~p["same_player"] & p["opp_team"] & p["both_90_95"]),
        ("r2_pair_same_player_diff_market_band_same_side", "Same-player diff-market, both 80-95c, same side", p["same_player"] & ~p["same_mtype"] & p["both_band"] & p["same_side"]),
        ("r2_pair_same_player_diff_market_band_mixed_side", "Same-player diff-market, both 80-95c, mixed sides", p["same_player"] & ~p["same_mtype"] & p["both_band"] & ~p["same_side"]),
        ("r2_pair_same_player_same_mtype_all", "Same-player same-market multi-line pair (all prices)", p["same_player"] & p["same_mtype"]),
        ("r2_pair_same_player_diff_market_all", "Same-player diff-market pair (all prices)", p["same_player"] & ~p["same_mtype"]),
        ("r2_pair_same_game_diff_player_90_95_same_side", "Same-game diff-player, both 90-95c, same side", p["same_game_diff_player"] & p["both_90_95"] & p["same_side"]),
        ("r2_pair_same_game_diff_player_80_85", "Same-game diff-player, both 80-85c", p["same_game_diff_player"] & ((p["pi"] >= 0.80) & (p["pi"] < 0.85) & (p["pj"] >= 0.80) & (p["pj"] < 0.85))),
    ]
    return rules


# ---------------------------------------------------------------------------
# REAL TICKET ALL-HIT
# ---------------------------------------------------------------------------
def build_ticket_tables(d):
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
    # flags extracted from d
    flags = t.groupby("ticket").agg(
        has_same_game=("has_same_game_partner", "any"),
        has_same_player=("has_same_player_partner", "any"),
        min_price=("price", "min"),
        max_price=("price", "max"),
    ).reset_index()
    tix = tix.merge(flags, on="ticket", how="left")
    tix["all_band"] = (tix["min_price"] >= PRICE_LO) & (tix["max_price"] <= PRICE_HI)
    tix["all_90_95"] = (tix["min_price"] >= 0.90) & (tix["max_price"] <= PRICE_HI)
    # same-game clusters within all-NBA tickets
    sg = t.groupby(["ticket", "game_key"]).agg(
        placed_date=("placed_date", "first"),
        is_holdout=("is_holdout", "first"),
        n_legs=("market_ticker", "size"),
        all_hit=("hit", "min"),
        price_prod=("price", "prod"),
        marg_prod=("q_hat", "prod"),
    ).reset_index()
    sg = sg[sg["n_legs"] >= 2].copy()
    sg3 = sg[sg["n_legs"] >= 3].copy()
    # same-player clusters within all-NBA tickets
    sp = t[t["player"].notna()].groupby(["ticket", "player"]).agg(
        placed_date=("placed_date", "first"),
        is_holdout=("is_holdout", "first"),
        n_legs=("market_ticker", "size"),
        all_hit=("hit", "min"),
        price_prod=("price", "prod"),
        marg_prod=("q_hat", "prod"),
    ).reset_index()
    sp = sp[sp["n_legs"] >= 2].copy()
    return tix, sg, sg3, sp


# ---------------------------------------------------------------------------
# RED-TEAM PAIRED TESTS
# ---------------------------------------------------------------------------
def within_ticket_diffs(d, treat_mask, ctrl_mask):
    t = d[np.asarray(treat_mask, bool)].copy()
    c = d[np.asarray(ctrl_mask, bool)].copy()
    rows = []
    shared = sorted(set(t["ticket"]).intersection(set(c["ticket"])))
    for ticket in shared:
        gt = t[t["ticket"] == ticket]
        gc = c[c["ticket"] == ticket]
        for hold in [False, True]:
            gth = gt[gt["is_holdout"] == hold]
            gch = gc[gc["is_holdout"] == hold]
            if len(gth) > 0 and len(gch) > 0:
                rows.append(dict(ticket=ticket, placed_date=gth.iloc[0]["placed_date"], is_holdout=hold,
                                 edge=float(gth["edge"].mean() - gch["edge"].mean()),
                                 treat_hit=float(gth["hit"].mean()), treat_price=float(gth["price"].mean())))
    return pd.DataFrame(rows)


def matched_diffs(d, treat_mask, ctrl_mask, match_cols):
    t = d[np.asarray(treat_mask, bool)].copy()
    c = d[np.asarray(ctrl_mask, bool)].copy()
    if len(t) == 0 or len(c) == 0:
        return pd.DataFrame()
    c["_key"] = list(zip(*[c[col] for col in match_cols]))
    groups = {k: g for k, g in c.groupby("_key", sort=False)}
    used = set()
    rows = []
    for idx, r in t.iterrows():
        key = tuple(r[col] for col in match_cols)
        g = groups.get(key)
        if g is None or len(g) == 0:
            continue
        cand_idx = None
        cand_row = None
        best = None
        for cidx, cr in g.iterrows():
            if cidx in used:
                continue
            diff = abs(float(cr["price"]) - float(r["price"]))
            if best is None or diff < best:
                best = diff
                cand_idx = cidx
                cand_row = cr
        if cand_idx is None:
            continue
        used.add(cand_idx)
        rows.append(dict(ticket=r["ticket"], placed_date=r["placed_date"], is_holdout=r["is_holdout"],
                         edge=float(r["edge"] - cand_row["edge"]),
                         treat_hit=float(r["hit"]), treat_price=float(r["price"]),
                         ctrl_hit=float(cand_row["hit"]), ctrl_price=float(cand_row["price"])))
    return pd.DataFrame(rows)


def jackknife_dates(d, mask):
    sub = d[np.asarray(mask, bool) & (~d["is_holdout"].values)]
    if len(sub) == 0:
        return dict(n_dates=0)
    g = sub.groupby("placed_date").agg(s=("edge", "sum"), n=("edge", "size"))
    ts, tn = float(g["s"].sum()), float(g["n"].sum())
    vals = []
    for date, row in g.iterrows():
        nn = tn - row["n"]
        if nn < 30:
            continue
        vals.append((ts - row["s"]) / nn)
    if not vals:
        return dict(n_dates=int(len(g)), n_valid=0)
    return dict(n_dates=int(len(g)), n_valid=int(len(vals)),
                min_edge=float(min(vals)), max_edge=float(max(vals)),
                range=float(max(vals) - min(vals)),
                n_positive=int(sum(v > 0 for v in vals)),
                n_negative=int(sum(v < 0 for v in vals)),
                raw_edge=float(ts / tn))


# ---------------------------------------------------------------------------
# KALSHI 85-95
# ---------------------------------------------------------------------------
def load_kalshi():
    path = find_input("kalshi_legs_85_95.csv.gz")
    k = pd.read_csv(path, compression="gzip")
    if SMOKE:
        k = k.sample(frac=0.25, random_state=1)
    kn = k[k["sport"].astype(str).str.upper() == "NBA"].copy()
    kn = kn.rename(columns={"outcome_hit": "hit"})
    kn["date"] = kn["date"].astype(str)
    kn["placed_date"] = kn["date"]
    kn["hit"] = pd.to_numeric(kn["hit"], errors="coerce")
    kn = kn.dropna(subset=["hit", "ask"]).reset_index(drop=True)
    kn["hit"] = kn["hit"].astype(float)
    kn["ask"] = kn["ask"].astype(float)
    kn["price"] = kn["ask"]
    kn["edge"] = kn["hit"] - kn["ask"]
    kn["is_holdout"] = False
    kn["is_player"] = kn["leg_type"].astype(str).str.startswith("player")
    kn["line_suffix"] = kn["kalshi_ticker"].astype(str).str.split("-").str[-1]
    # parse team code + line for game spread tickers
    seg = kn["kalshi_ticker"].astype(str).str.split("-").str[-1]
    kn["team_parsed"] = seg.str.extract(r"^([A-Z]+)")[0]
    kn["line_num"] = pd.to_numeric(seg.str.extract(r"(\d+)$")[0], errors="coerce")
    q = kn.groupby(["stat_family", "leg_type", "side"])["hit"].transform("mean")
    kn["q_hat"] = q
    return kn


def kalshi_leg_rules(kn):
    ask = kn["ask"]
    stat = kn["stat_family"].astype(str)
    lt = kn["leg_type"].astype(str)
    side = kn["side"].astype(str)
    qm = kn["quote_minutes_before_start"].astype(float)
    sp = (ask - kn["bid"].astype(float))
    rules = [
        ("k_leg_all_85_95", "Kalshi 85-95c NBA leg (baseline)", np.ones(len(kn), bool)),
        ("k_leg_ask_85_90", "Kalshi 85-90c NBA leg", (ask >= 0.85) & (ask < 0.90)),
        ("k_leg_ask_90_95", "Kalshi 90-95c NBA leg", (ask >= 0.90) & (ask <= 0.95)),
        ("k_leg_stat_PTS", "Kalshi 85-95c NBA PTS leg", stat == "PTS"),
        ("k_leg_stat_REB", "Kalshi 85-95c NBA REB leg", stat == "REB"),
        ("k_leg_stat_AST", "Kalshi 85-95c NBA AST leg", stat == "AST"),
        ("k_leg_stat_3PM", "Kalshi 85-95c NBA 3PM leg", stat == "3PM"),
        ("k_leg_stat_Total", "Kalshi 85-95c NBA Total leg", stat == "Total"),
        ("k_leg_stat_Spread", "Kalshi 85-95c NBA Spread leg", stat == "Spread"),
        ("k_leg_type_player_yes", "Kalshi 85-95c player YES leg", lt == "player_yes"),
        ("k_leg_type_player_no", "Kalshi 85-95c player NO leg", lt == "player_no"),
        ("k_leg_type_game_total", "Kalshi 85-95c game total leg", lt == "game_total"),
        ("k_leg_type_game_team", "Kalshi 85-95c game team/spread leg", lt == "game_team"),
        ("k_leg_player_yes_PTS", "Kalshi player YES PTS", (lt == "player_yes") & (stat == "PTS")),
        ("k_leg_player_yes_REB", "Kalshi player YES REB", (lt == "player_yes") & (stat == "REB")),
        ("k_leg_player_yes_AST", "Kalshi player YES AST", (lt == "player_yes") & (stat == "AST")),
        ("k_leg_player_yes_3PM", "Kalshi player YES 3PM", (lt == "player_yes") & (stat == "3PM")),
        ("k_leg_player_no_PTS", "Kalshi player NO PTS", (lt == "player_no") & (stat == "PTS")),
        ("k_leg_player_no_REB", "Kalshi player NO REB", (lt == "player_no") & (stat == "REB")),
        ("k_leg_player_no_AST", "Kalshi player NO AST", (lt == "player_no") & (stat == "AST")),
        ("k_leg_player_no_3PM", "Kalshi player NO 3PM", (lt == "player_no") & (stat == "3PM")),
        ("k_leg_game_total_yes", "Kalshi game total YES (over)", (lt == "game_total") & (side == "yes")),
        ("k_leg_game_total_no", "Kalshi game total NO (under)", (lt == "game_total") & (side == "no")),
        ("k_leg_quote_le20", "Kalshi quote <= 20 min before start", qm <= 20),
        ("k_leg_quote_20_60", "Kalshi quote 20-60 min before start", (qm > 20) & (qm <= 60)),
        ("k_leg_quote_gt60", "Kalshi quote > 60 min before start", qm > 60),
        ("k_leg_spread_le02", "Kalshi bid-ask spread <= 2c", sp <= 0.021),
        ("k_leg_spread_gt02", "Kalshi bid-ask spread > 2c", sp > 0.021),
    ]
    return rules


def build_kalshi_pairs(kn):
    rows = []
    for game, g in kn.groupby("game", sort=False):
        n = len(g)
        if n < 2:
            continue
        ii, jj = np.triu_indices(n, k=1)
        a = g.iloc[ii]
        b = g.iloc[jj]
        df = pd.DataFrame({
            "game": game,
            "placed_date": a["date"].values,
            "is_holdout": False,
            "hit_both": a["hit"].values * b["hit"].values,
            "price_prod": a["ask"].values * b["ask"].values,
            "q_prod": a["q_hat"].values * b["q_hat"].values,
            "hi": a["hit"].values,
            "hj": b["hit"].values,
            "is_player1": a["is_player"].values,
            "is_player2": b["is_player"].values,
            "same_player": (a["player"].values == b["player"].values) & pd.notna(a["player"].values) & pd.notna(b["player"].values),
            "same_stat": a["stat_family"].values == b["stat_family"].values,
            "same_side": a["side"].values == b["side"].values,
            "same_team": (a["team"].values == b["team"].values) & pd.notna(a["team"].values) & pd.notna(b["team"].values),
            "lt1": a["leg_type"].values,
            "lt2": b["leg_type"].values,
            "stat1": a["stat_family"].values,
            "stat2": b["stat_family"].values,
            "ask1": a["ask"].values,
            "ask2": b["ask"].values,
            "team_parsed1": a["team_parsed"].values,
            "team_parsed2": b["team_parsed"].values,
            "line1": a["line_num"].values,
            "line2": b["line_num"].values,
        })
        rows.append(df)
    p = pd.concat(rows, ignore_index=True)
    p["player_pair"] = (p["is_player1"] == True) & (p["is_player2"] == True)
    p["diff_player"] = p["player_pair"] & ~p["same_player"]
    p["both_game"] = (~p["is_player1"].astype(bool)) & (~p["is_player2"].astype(bool))
    return p


def kalshi_pair_rules(p):
    pp = p["player_pair"]
    sp = pp & p["same_player"]
    dp = p["diff_player"]
    team = dp & p["same_team"]
    opp = dp & ~p["same_team"]
    game = p["both_game"]
    tt = game & (p["lt1"] == "game_total") & (p["lt2"] == "game_total")
    ss = game & (p["lt1"] == "game_team") & (p["lt2"] == "game_team")
    st = game & (((p["lt1"] == "game_total") & (p["lt2"] == "game_team")) | ((p["lt1"] == "game_team") & (p["lt2"] == "game_total")))
    same_spread_team = ss & (p["team_parsed1"].notna()) & (p["team_parsed1"] == p["team_parsed2"])
    diff_spread_team = ss & (p["team_parsed1"].notna()) & (p["team_parsed2"].notna()) & (p["team_parsed1"] != p["team_parsed2"])
    both_90_95 = (p["ask1"] >= 0.90) & (p["ask2"] >= 0.90)
    both_85_90 = (p["ask1"] < 0.90) & (p["ask2"] < 0.90)
    rules = [
        ("k_pair_all_same_game", "Kalshi all within-game NBA pairs (baseline)", pd.Series(True, index=p.index)),
        ("k_pair_same_player_all", "Kalshi same-player pair (same game, both props)", sp),
        ("k_pair_same_player_same_stat", "Kalshi same-player same-stat pair (different lines)", sp & p["same_stat"]),
        ("k_pair_same_player_same_stat_same_side", "Kalshi same-player same-stat nested same-side pair", sp & p["same_stat"] & p["same_side"]),
        ("k_pair_same_player_same_stat_opp_side", "Kalshi same-player same-stat opposite-side pair", sp & p["same_stat"] & ~p["same_side"]),
        ("k_pair_same_player_diff_stat", "Kalshi same-player different-stat pair", sp & ~p["same_stat"]),
        ("k_pair_same_player_diff_stat_same_side", "Kalshi same-player diff-stat same-side pair", sp & ~p["same_stat"] & p["same_side"]),
        ("k_pair_same_player_diff_stat_mixed_side", "Kalshi same-player diff-stat mixed-side pair", sp & ~p["same_stat"] & ~p["same_side"]),
        ("k_pair_same_player_same_stat_same_side_90_95", "Kalshi same-player same-stat nested same-side, both 90-95c", sp & p["same_stat"] & p["same_side"] & both_90_95),
        ("k_pair_same_game_diff_player_props", "Kalshi same-game different-player prop pair", dp),
        ("k_pair_teammates_all", "Kalshi teammate prop pair", team),
        ("k_pair_teammates_same_stat", "Kalshi teammate same-stat pair", team & p["same_stat"]),
        ("k_pair_teammates_same_stat_same_side", "Kalshi teammate same-stat same-side pair", team & p["same_stat"] & p["same_side"]),
        ("k_pair_opponents_all", "Kalshi opponent prop pair", opp),
        ("k_pair_opponents_same_stat", "Kalshi opponent same-stat pair", opp & p["same_stat"]),
        ("k_pair_opponents_same_stat_same_side", "Kalshi opponent same-stat same-side pair", opp & p["same_stat"] & p["same_side"]),
        ("k_pair_same_game_diff_player_same_stat", "Kalshi same-game diff-player same-stat pair", dp & p["same_stat"]),
        ("k_pair_same_game_diff_player_same_stat_same_side", "Kalshi same-game diff-player same-stat same-side pair", dp & p["same_stat"] & p["same_side"]),
        ("k_pair_gameline_any", "Kalshi same-game game-line pair (any)", game),
        ("k_pair_total_total_same_side", "Kalshi game total+total same-side pair (nested)", tt & p["same_side"]),
        ("k_pair_total_total_opp_side", "Kalshi game total+total opposite-side pair", tt & ~p["same_side"]),
        ("k_pair_total_total_same_side_90_95", "Kalshi game total+total same-side, both 90-95c", tt & p["same_side"] & both_90_95),
        ("k_pair_spread_spread_same_team", "Kalshi spread+spread same-team pair", same_spread_team),
        ("k_pair_spread_spread_diff_team", "Kalshi spread+spread cross-team pair", diff_spread_team),
        ("k_pair_spread_total", "Kalshi spread+total same-game pair", st),
        ("k_pair_player_vs_gameline", "Kalshi player prop + game line same-game pair", p["is_player1"].astype(bool) ^ p["is_player2"].astype(bool)),
        ("k_pair_same_game_diff_player_props_90_95", "Kalshi same-game diff-player props, both 90-95c", dp & both_90_95),
    ]
    return rules


def build_kalshi_cross_pairs(kn, n_sample=120000):
    n = len(kn)
    if n < 10:
        return pd.DataFrame()
    m = min(n_sample, n * 6)
    i = rng.integers(0, n, size=m)
    j = rng.integers(0, n, size=m)
    a = kn.iloc[i].reset_index(drop=True)
    b = kn.iloc[j].reset_index(drop=True)
    keep = a["game"].values != b["game"].values
    a = a[keep].reset_index(drop=True)
    b = b[keep].reset_index(drop=True)
    p = pd.DataFrame({
        "placed_date": a["date"].values,
        "is_holdout": False,
        "hit_both": a["hit"].values * b["hit"].values,
        "price_prod": a["ask"].values * b["ask"].values,
        "q_prod": a["q_hat"].values * b["q_hat"].values,
        "hi": a["hit"].values,
        "hj": b["hit"].values,
    })
    return p


# ---------------------------------------------------------------------------
# HISTORICAL FS
# ---------------------------------------------------------------------------
def pair_agg(df, keys):
    grp = df.groupby(keys)
    a = grp.agg(sum_h=("hit", "sum"), sum_h2=("h2", "sum"),
                sum_q=("q", "sum"), sum_q2=("q2", "sum"), k=("hit", "size")).reset_index()
    a = a[a["k"] >= 2].copy()
    a["obs"] = (a["sum_h"] ** 2 - a["sum_h2"]) / 2.0
    a["exp"] = (a["sum_q"] ** 2 - a["sum_q2"]) / 2.0
    a["n"] = a["k"] * (a["k"] - 1) / 2.0
    out = a.groupby("gid").agg(obs=("obs", "sum"), exp=("exp", "sum"), n=("n", "sum")).reset_index()
    seas = df.groupby("gid")["season"].first()
    out["season"] = out["gid"].map(seas)
    return out


def combine_pair_tables(a, b, sign=-1):
    m = a.merge(b[["gid", "obs", "exp", "n"]], on="gid", how="left", suffixes=("_a", "_b")).fillna(0)
    out = pd.DataFrame({
        "gid": m["gid"].values,
        "obs": m["obs_a"].values + sign * m["obs_b"].values,
        "exp": m["exp_a"].values + sign * m["exp_b"].values,
        "n": m["n_a"].values + sign * m["n_b"].values,
        "season": m["season"].values if "season" in m else a.set_index("gid")["season"].reindex(m["gid"]).values,
    })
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


def run_fs(tests):
    path = find_input("fs_parlay_legs.parquet")
    cols = ["sport", "season", "date", "gid", "player_key", "market", "side", "line",
            "alt_dist", "ask", "fair", "hit", "price_source"]
    fs = pd.read_parquet(path, columns=cols, filters=[("sport", "=", "NBA")])
    if SMOKE:
        fs = fs.sample(frac=0.10, random_state=1)
    fs["hit"] = fs["hit"].astype(float)
    fs["h2"] = fs["hit"] ** 2
    out = []
    # ---- main lines: real-vig consensus_main, both sides ----
    main = fs[(fs["alt_dist"] == 0) & (fs["price_source"] == "consensus_main")].copy()
    main["q"] = main.groupby(["season", "market", "side"])["hit"].transform("mean")
    main["q2"] = main["q"] ** 2
    # all pairs within player-game (both sides, all markets)
    pa_all = pair_agg(main, ["gid", "player_key"])
    pa_same_mkt = pair_agg(main, ["gid", "player_key", "market"])
    pa_same_side = pair_agg(main, ["gid", "player_key", "side"])
    pa_same_mkt_side = pair_agg(main, ["gid", "player_key", "market", "side"])
    tests.append(fs_variant_from_table(
        pa_same_mkt, "fs_main_same_player_same_market_opp_side",
        "FS main lines (real-vig, both sides): same-player same-market YES+NO pair (structural negative control)"))
    tests.append(fs_variant_from_table(
        pa_same_side, "fs_main_same_player_diff_market_same_side",
        "FS main lines (both sides): same-player diff-market same-side pair"))
    # diff-market mixed = total - same_side - same_market_opp
    sm_opp = combine_pair_tables(pa_same_mkt, pa_same_mkt_side, -1)
    tmp = combine_pair_tables(pa_all, pa_same_side, -1)
    mixed = combine_pair_tables(tmp, sm_opp, -1)
    tests.append(fs_variant_from_table(
        mixed, "fs_main_same_player_diff_market_mixed_side",
        "FS main lines (both sides): same-player diff-market mixed-side pair"))
    # same-game diff-player orientation (both sides)
    ga = pair_agg(main, ["gid"])
    gp = pair_agg(main, ["gid", "player_key"])
    dp_all = combine_pair_tables(ga, gp, -1)
    gs = pair_agg(main, ["gid", "side"])
    gps = pair_agg(main, ["gid", "player_key", "side"])
    dp_same_side = combine_pair_tables(gs, gps, -1)
    dp_mixed = combine_pair_tables(dp_all, dp_same_side, -1)
    tests.append(fs_variant_from_table(
        dp_same_side, "fs_main_same_game_diff_player_same_side",
        "FS main lines (both sides): same-game diff-player same-side pair"))
    tests.append(fs_variant_from_table(
        dp_mixed, "fs_main_same_game_diff_player_mixed_side",
        "FS main lines (both sides): same-game diff-player mixed-side pair"))
    # ---- alt lines: translated_main_fair synthetic asks; outcome-only ----
    alt = fs[(fs["alt_dist"] > 0) & (fs["price_source"] == "translated_main_fair")].copy()
    alt["q"] = alt.groupby(["season", "market", "side", "alt_dist"])["hit"].transform("mean")
    alt["q2"] = alt["q"] ** 2
    debug_alt = dict(rows=int(len(alt)), games=int(alt["gid"].nunique()),
                     players=int(alt["player_key"].nunique()))
    a_all = pair_agg(alt, ["gid", "player_key"])
    a_sm = pair_agg(alt, ["gid", "player_key", "market"])
    a_side = pair_agg(alt, ["gid", "player_key", "side"])
    a_sm_side = pair_agg(alt, ["gid", "player_key", "market", "side"])
    tests.append(fs_variant_from_table(
        a_sm_side, "fs_alt_same_player_same_market_same_side",
        "FS alt lines (synthetic ask, outcome-only): same-player same-market same-side nested ladder pair"))
    a_sm_opp = combine_pair_tables(a_sm, a_sm_side, -1)
    tests.append(fs_variant_from_table(
        a_sm_opp, "fs_alt_same_player_same_market_opp_side",
        "FS alt lines (synthetic ask, outcome-only): same-player same-market opposite-side pair"))
    a_diff_side = combine_pair_tables(a_side, a_sm_side, -1)
    tests.append(fs_variant_from_table(
        a_diff_side, "fs_alt_same_player_diff_market_same_side",
        "FS alt lines (synthetic ask, outcome-only): same-player diff-market same-side pair"))
    a_diff_mixed = combine_pair_tables(combine_pair_tables(a_all, a_side, -1), a_sm_opp, -1)
    tests.append(fs_variant_from_table(
        a_diff_mixed, "fs_alt_same_player_diff_market_mixed_side",
        "FS alt lines (synthetic ask, outcome-only): same-player diff-market mixed-side pair"))
    # band-restricted alt lines (synthetic asks 80-95c; outcome-only; no ROI/EDGE claim)
    band = alt[(alt["ask"] >= PRICE_LO) & (alt["ask"] <= PRICE_HI)].copy()
    band["q"] = band.groupby(["season", "market", "side", "alt_dist"])["hit"].transform("mean")
    band["q2"] = band["q"] ** 2
    debug_band = dict(rows=int(len(band)), games=int(band["gid"].nunique()),
                      players=int(band["player_key"].nunique()))
    b_all = pair_agg(band, ["gid", "player_key"])
    b_sm = pair_agg(band, ["gid", "player_key", "market"])
    b_side = pair_agg(band, ["gid", "player_key", "side"])
    b_sm_side = pair_agg(band, ["gid", "player_key", "market", "side"])
    tests.append(fs_variant_from_table(
        b_sm_side, "fs_band_alt_same_player_same_market_same_side",
        "FS 80-95 band alt lines (synthetic ask, outcome-only): same-player same-market same-side nested pair"))
    b_sm_opp = combine_pair_tables(b_sm, b_sm_side, -1)
    tests.append(fs_variant_from_table(
        b_sm_opp, "fs_band_alt_same_player_same_market_opp_side",
        "FS 80-95 band alt lines (synthetic ask, outcome-only): same-player same-market opposite-side pair"))
    b_diff_side = combine_pair_tables(b_side, b_sm_side, -1)
    tests.append(fs_variant_from_table(
        b_diff_side, "fs_band_alt_same_player_diff_market_same_side",
        "FS 80-95 band alt lines (synthetic ask, outcome-only): same-player diff-market same-side pair"))
    b_diff_mixed = combine_pair_tables(combine_pair_tables(b_all, b_side, -1), b_sm_opp, -1)
    tests.append(fs_variant_from_table(
        b_diff_mixed, "fs_band_alt_same_player_diff_market_mixed_side",
        "FS 80-95 band alt lines (synthetic ask, outcome-only): same-player diff-market mixed-side pair"))
    # same-game diff-player band alt lines
    bg_all = pair_agg(band, ["gid"])
    bg_p = pair_agg(band, ["gid", "player_key"])
    bdp_all = combine_pair_tables(bg_all, bg_p, -1)
    bgs = pair_agg(band, ["gid", "side"])
    bgps = pair_agg(band, ["gid", "player_key", "side"])
    bdp_same_side = combine_pair_tables(bgs, bgps, -1)
    bdp_mixed = combine_pair_tables(bdp_all, bdp_same_side, -1)
    tests.append(fs_variant_from_table(
        bdp_all, "fs_band_alt_same_game_diff_player_all",
        "FS 80-95 band alt lines (synthetic ask, outcome-only): same-game diff-player pair all sides"))
    tests.append(fs_variant_from_table(
        bdp_same_side, "fs_band_alt_same_game_diff_player_same_side",
        "FS 80-95 band alt lines (synthetic ask, outcome-only): same-game diff-player same-side pair"))
    tests.append(fs_variant_from_table(
        bdp_mixed, "fs_band_alt_same_game_diff_player_mixed_side",
        "FS 80-95 band alt lines (synthetic ask, outcome-only): same-game diff-player mixed-side pair"))
    meta = dict(main_rows=int(len(main)), main_games=int(main["gid"].nunique()),
                main_players=int(main["player_key"].nunique()),
                main_hit_mean=float(main["hit"].mean()),
                main_by_side=main.groupby("side")["hit"].mean().to_dict(),
                alt=debug_alt, band=debug_band,
                note="alt lines use translated_main_fair synthetic asks; outcomes only, no ROI/EDGE claim")
    return tests, meta


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------
def main():
    print("Input dir:", IN_DIR, "Output dir:", OUT_DIR, "SMOKE:", SMOKE, flush=True)
    d = load_real()
    print("Real NBA legs:", len(d), "holdout:", int(d["is_holdout"].sum()), flush=True)
    folds_leg = split_folds(d.loc[~d["is_holdout"], "placed_date"], 3)

    variants = []
    # ---- real leg new variants ----
    for vid, rule, mask in real_leg_rules(d):
        out = eval_leg(d, mask.values, folds_leg)
        variants.append(dict(variant_id=vid, domain="real_leg", rule=rule, **out))
    print("Real leg variants:", len(variants), flush=True)

    # ---- real pairs ----
    pairs = build_real_pairs(d)
    print("Real pairs:", len(pairs), flush=True)
    if len(pairs):
        folds_pair = split_folds(pairs.loc[~pairs["is_holdout"], "placed_date"], 3)
    else:
        folds_pair = {}
    for vid, rule, mask in real_pair_rules(pairs):
        out = eval_pair_frame(pairs, mask.values, folds_pair)
        variants.append(dict(variant_id=vid, domain="real_pair", rule=rule, **out))
    print("Real pair variants:", len(variants), flush=True)

    # ---- real ticket all-hit ----
    tix, sg, sg3, sp = build_ticket_tables(d)
    ticket_rules = [
        ("r2_tix_size_2_4", "All-NBA ticket >=2 legs, size 2-4", tix["n_legs"] <= 4),
        ("r2_tix_size_5_14", "All-NBA ticket, size 5-14", (tix["n_legs"] >= 5) & (tix["n_legs"] <= 14)),
        ("r2_tix_size_15plus", "All-NBA ticket, size 15+", tix["n_legs"] >= 15),
        ("r2_tix_single_game", "All-NBA single-game ticket", tix["single_game"]),
        ("r2_tix_multi_game", "All-NBA multi-game ticket", tix["multi_game"]),
        ("r2_tix_has_same_game_leg", "All-NBA ticket with same-game legs", tix["has_same_game"]),
        ("r2_tix_no_same_game_leg", "All-NBA ticket with no same-game legs", ~tix["has_same_game"]),
        ("r2_tix_has_same_player_leg", "All-NBA ticket with same-player legs", tix["has_same_player"]),
        ("r2_tix_no_same_player_leg", "All-NBA ticket without same-player legs", ~tix["has_same_player"]),
        ("r2_tix_all_legs_80_95", "All-NBA ticket, all legs 80-95c", tix["all_band"]),
        ("r2_tix_all_legs_90_95", "All-NBA ticket, all legs 90-95c", tix["all_90_95"]),
    ]
    for vid, rule, mask in ticket_rules:
        out = eval_ticket_frame(tix, mask.values, folds_leg)
        variants.append(dict(variant_id=vid, domain="real_ticket", rule=rule, **out))
    for vid, rule, frame in [
        ("r2_cluster_same_game_ge2", "All-NBA same-game cluster >=2 legs", sg),
        ("r2_cluster_same_game_ge3", "All-NBA same-game cluster >=3 legs", sg3),
        ("r2_cluster_same_player_ge2", "All-NBA same-player cluster >=2 legs", sp),
    ]:
        out = eval_ticket_frame(frame, np.ones(len(frame), bool), folds_leg)
        variants.append(dict(variant_id=vid, domain="real_ticket", rule=rule, **out))
    print("Ticket variants:", len(variants), flush=True)

    # ---- red-team prior candidates ----
    b = d["band"]
    base = b & (~d["has_same_game_partner"])
    ctrl_np = b & d["has_same_game_partner"]
    prot = b & d["prot_b"]
    ctrl_prot = b & ~d["prot_b"]
    rt_specs = [
        ("r2_rt_no_partner_within_ticket", "No-same-game-partner: within-ticket paired diff vs partner legs",
         base, ctrl_np, "ticket"),
        ("r2_rt_no_partner_matched", "No-same-game-partner: exact-matched control diff (date/mtype/side/price/tixsize)",
         base, ctrl_np, "matched"),
        ("r2_rt_prot_within_ticket", "PROT: within-ticket paired diff vs non-PROT legs",
         prot, ctrl_prot, "ticket"),
        ("r2_rt_prot_matched", "PROT: exact-matched control diff (date/mtype/side/price/tixsize)",
         prot, ctrl_prot, "matched"),
    ]
    match_cols = ["placed_date", "mtype", "side", "price_bucket", "tix_size_bucket"]
    for vid, rule, tm, cm, kind in rt_specs:
        if kind == "ticket":
            diffs = within_ticket_diffs(d, tm, cm)
        else:
            diffs = matched_diffs(d, tm, cm, match_cols)
        out = eval_diff_frame(diffs, folds_leg)
        variants.append(dict(variant_id=vid, domain="real_rt", rule=rule, **out))
    diag = dict(
        prior_no_partner_jackknife=jackknife_dates(d, base),
        prior_prot_jackknife=jackknife_dates(d, prot),
    )
    # decomposition of prior same-player band pair rule (price vs marginal vs correlation)
    def prior_pair_decomp(dfp, mask, split_hold):
        m = np.asarray(mask, bool) & (dfp["is_holdout"].values == split_hold)
        if m.sum() == 0:
            return dict(n=0)
        sub = dfp.iloc[np.where(m)[0]]
        pe = sub["hit_both"].values - sub["price_prod"].values
        pi = float(sub["hi"].mean()); pj = float(sub["hj"].mean())
        exp_indep = pi * pj
        ce = sub["hit_both"].values - exp_indep
        calib = exp_indep - sub["price_prod"].values  # empirical marginal product minus price product
        stp = cluster_stats(pe, sub["placed_date"].values)
        stc = cluster_stats(ce, sub["placed_date"].values)
        stm = cluster_stats(calib, sub["placed_date"].values)
        return dict(n=int(len(sub)), hit_rate=float(sub["hit_both"].mean()),
                    price_prod_mean=float(sub["price_prod"].mean()),
                    expected_indep=float(exp_indep), pi=pi, pj=pj,
                    price_edge=float(pe.mean()), p_price=float(stp["p"]),
                    marginal_gap=float(calib.mean()), p_marginal=float(stm["p"]),
                    corr_excess=float(ce.mean()), p_corr=float(stc["p"]))
    if len(pairs):
        sp_mask = pairs["same_player"] & pairs["both_band"]
        diag["prior_same_player_pair_decomp"] = dict(
            disc=prior_pair_decomp(pairs, sp_mask, False),
            hold=prior_pair_decomp(pairs, sp_mask, True))
    print("RT variants:", len(variants), flush=True)

    # ---- Kalshi 85-95 ----
    kn = load_kalshi()
    print("Kalshi NBA legs:", len(kn), flush=True)
    kfolds = split_folds(kn["date"], 3)
    for vid, rule, mask in kalshi_leg_rules(kn):
        out = eval_leg(kn, np.asarray(mask, bool), kfolds)
        variants.append(dict(variant_id=vid, domain="kalshi85_leg", rule=rule, **out))
    kp = build_kalshi_pairs(kn)
    print("Kalshi within-game pairs:", len(kp), flush=True)
    for vid, rule, mask in kalshi_pair_rules(kp):
        out = eval_pair_frame(kp, mask.values, kfolds)
        variants.append(dict(variant_id=vid, domain="kalshi85_pair", rule=rule, **out))
    kcross = build_kalshi_cross_pairs(kn)
    if len(kcross):
        out = eval_pair_frame(kcross, np.ones(len(kcross), bool), kfolds)
        variants.append(dict(variant_id="k_pair_cross_game_baseline", domain="kalshi85_pair",
                             rule="Kalshi cross-game NBA pair baseline (sampled)", **out))
    print("Kalshi total variants:", len(variants), flush=True)

    # ---- historical FS ----
    fs_variants, fs_meta = run_fs([])
    print("FS variants:", len(fs_variants), flush=True)

    # ---- BH + Bonferroni + verdicts ----
    m = len(variants)
    pvals = []
    for v in variants:
        pv = v["disc"].get("p", 1.0)
        pvals.append(1.0 if pv is None or not np.isfinite(pv) else float(pv))
    reject, qadj = bh_adjust(pvals, q=0.10)
    bonf10 = 0.10 / m if m else 1.0
    bonf05 = 0.05 / m if m else 1.0
    for v, r, qa, pv in zip(variants, reject, qadj, pvals):
        v["disc"]["bh_pass"] = bool(r)
        v["disc"]["q_bh"] = float(qa)
        v["disc"]["bonf_pass_010"] = bool(pv <= bonf10)
        v["disc"]["bonf_pass_005"] = bool(pv <= bonf05)
        dom = v["domain"]
        disc = v["disc"]; hold = v["hold"]
        n_d = int(disc.get("n", 0) or 0)
        n_h = int(hold.get("n", 0) or 0)
        nfolds = int(v.get("n_folds_nonempty", 0) or 0)
        fsame = int(v.get("fold_same_sign", 0) or 0)
        if dom in ("fs_hist", "kalshi85_leg", "kalshi85_pair"):
            if n_d == 0:
                verdict = "INCONCLUSIVE (no rows)"
            elif not r:
                verdict = "NOT CONFIRMED (BH fail)"
            elif nfolds == 0 or fsame < nfolds:
                verdict = "NOT CONFIRMED (fails fold replication)"
            else:
                verdict = "INCONCLUSIVE (no holdout coverage in extract)"
        elif dom == "real_rt":
            if n_d < 10:
                verdict = "INCONCLUSIVE (small discovery n)"
            elif not r:
                verdict = "NOT CONFIRMED (BH fail)"
            elif nfolds == 0 or fsame < nfolds:
                verdict = "NOT CONFIRMED (fails fold replication)"
            elif n_h < 20:
                verdict = "INCONCLUSIVE (holdout n<20)"
            else:
                dsign = np.sign(disc.get("edge") or 0)
                hsign = np.sign(hold.get("edge") or 0)
                verdict = "CONFIRMED" if (dsign == hsign and dsign != 0) else "NOT CONFIRMED (holdout sign flip)"
        else:
            if n_d < 30 and dom == "real_leg":
                verdict = "INCONCLUSIVE (small discovery n)"
            elif not r:
                verdict = "NOT CONFIRMED (BH fail)"
            elif nfolds == 0 or fsame < nfolds:
                verdict = "NOT CONFIRMED (fails fold replication)"
            elif n_h < 20:
                verdict = "INCONCLUSIVE (holdout n<20)"
            else:
                if dom == "real_pair":
                    dval = disc.get("corr_excess") or 0
                    hval = hold.get("corr_excess") or 0
                elif dom == "real_ticket":
                    dval = disc.get("edge") or 0
                    hval = hold.get("edge") or 0
                else:
                    dval = disc.get("edge") or 0
                    hval = hold.get("edge") or 0
                dsign = np.sign(dval); hsign = np.sign(hval)
                verdict = "CONFIRMED" if (dsign == hsign and dsign != 0) else "NOT CONFIRMED (holdout sign flip)"
        v["verdict"] = verdict

    all_variants = variants + fs_variants
    # recompute BH over all variants including FS (FS added after first pass)
    m_all = len(all_variants)
    pvals_all = []
    for v in all_variants:
        pv = v["disc"].get("p", 1.0)
        pvals_all.append(1.0 if pv is None or not np.isfinite(pv) else float(pv))
    reject2, qadj2 = bh_adjust(pvals_all, q=0.10)
    bonf10_all = 0.10 / m_all if m_all else 1.0
    bonf05_all = 0.05 / m_all if m_all else 1.0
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
        if dom in ("fs_hist", "kalshi85_leg", "kalshi85_pair"):
            if n_d == 0:
                verdict = "INCONCLUSIVE (no rows)"
            elif not r:
                verdict = "NOT CONFIRMED (BH fail)"
            elif nfolds < 3:
                verdict = "NOT CONFIRMED (folds incomplete)"
            elif fsame < nfolds:
                verdict = "NOT CONFIRMED (fails fold replication)"
            else:
                verdict = "INCONCLUSIVE (no holdout coverage in extract)"
        elif dom == "real_rt":
            if n_d < 10:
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
                dsign = np.sign(disc.get("edge") or 0)
                hsign = np.sign(hold.get("edge") or 0)
                verdict = "CONFIRMED" if (dsign == hsign and dsign != 0) else "NOT CONFIRMED (holdout sign flip)"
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

    # ---- outputs ----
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
        lane="GB200-004-R2_nba_D_correlation_refill2",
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
        real_meta=dict(n_legs=int(len(d)), holdout_legs=int(d["is_holdout"].sum()),
                       discovery_legs=int((~d["is_holdout"]).sum()),
                       n_tickets=int(d["ticket"].nunique()),
                       discovery_dates=int(d.loc[~d["is_holdout"], "placed_date"].nunique()),
                       holdout_dates=sorted(d.loc[d["is_holdout"], "placed_date"].unique().tolist()),
                       n_pairs=int(len(pairs)),
                       holdout_pairs=int(pairs["is_holdout"].sum()) if len(pairs) else 0,
                       holdout_band_legs=int((d["band"] & d["is_holdout"]).sum())),
        kalshi_meta=dict(n_legs=int(len(kn)), games=int(kn["game"].nunique()),
                         dates=int(kn["date"].nunique()),
                         date_min=str(kn["date"].min()), date_max=str(kn["date"].max()),
                         n_pairs=int(len(kp)), holdout_rows=0),
        fs_meta=fs_meta,
        diagnostics=diag,
        variants=all_variants,
    ))
    (OUT_DIR / "d_corr_r2_result.json").write_text(json.dumps(summary, indent=1))
    with open(OUT_DIR / "d_corr_r2_ledger.jsonl", "w") as f:
        for v in all_variants:
            f.write(json.dumps(conv(v)) + "\n")
    # compact CSV ledger for report tables
    rows = []
    for v in all_variants:
        disc = v["disc"]; hold = v["hold"]
        row = dict(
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
        )
        rows.append(row)
    pd.DataFrame(rows).to_csv(OUT_DIR / "d_corr_r2_ledger.csv", index=False)

    # console top summary
    print("\n=== REFILL R2 SUMMARY ===")
    print("variants:", m_all, "BH pass:", summary["bh_pass_count"],
          "Bonf10:", summary["bonf_010_pass_count"], "verdicts:", summary["verdict_counts"])
    print("\n--- BH-pass variants ---")
    for v in all_variants:
        if v["disc"].get("bh_pass"):
            disc = v["disc"]; hold = v["hold"]
            print(f"{v['variant_id']:48s} {v['domain']:13s} n={disc.get('n')} edge={disc.get('edge')} "
                  f"corr={disc.get('corr_excess')} q={disc.get('q_bh'):.3f} fold={v.get('fold_stability')} "
                  f"hn={hold.get('n')} hedge={hold.get('edge')} hcorr={hold.get('corr_excess')} | {v['verdict']}")
    print("\n--- red-team variants ---")
    for v in all_variants:
        if v["domain"] == "real_rt":
            print(v["variant_id"], v["disc"], v["hold"], v.get("fold_stability"), v["verdict"])
    print("\n--- diagnostic ---")
    print(json.dumps(conv(diag), indent=1))
    print("\nDONE")


if __name__ == "__main__":
    main()
