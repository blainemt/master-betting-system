#!/usr/bin/env python3
"""GB200-012 D_correlation — NHL same-game / same-player combo correlation vs independence.

Lightweight research-only analysis. Reads derived parquet/csv extracts only (read-only).
Holdout = rows placed on/after 2026-12-28 (is_holdout==1), scored once on frozen rules.
"""
import os, sys, json, math
from pathlib import Path
import numpy as np
import pandas as pd

IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", "/workspace/master-betting/research/gb200_zero_miss/inputs"))
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", "/workspace/master-betting/research/freebuff_runs/gb200_012_nhl_d_corr_work"))
OUT_DIR.mkdir(parents=True, exist_ok=True)
SMOKE = "--smoke" in sys.argv

HOLD_DATE = "2026-12-28"
PRICE_LO, PRICE_HI = 0.80, 0.95
PROP_MTYPES = {"prop_pts", "prop_goal", "prop_ast"}


def norm_p(t):
    if not np.isfinite(t):
        return 1.0
    return float(math.erfc(abs(t) / math.sqrt(2.0)))


def cluster_stats(values, clusters):
    """One-sample cluster-robust test of mean(values)=0 (two-sided p)."""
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
    else:
        t = mean / se
    p = norm_p(t) if se > 0 else (1.0 if abs(mean) < 1e-12 else 0.0)
    return dict(n=int(n), mean=float(mean), se=se, t=float(t), p=float(p), n_clusters=int(G))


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


def price_band(s, lo=PRICE_LO, hi=PRICE_HI):
    return (s >= lo) & (s <= hi)


# ---------------------------------------------------------------------------
# Load real Kalshi legs (NHL only)
# ---------------------------------------------------------------------------
def load_real():
    path = IN_DIR / "real_distinct_legs.parquet"
    d = pd.read_parquet(path)
    all_sports = pd.read_parquet(path, columns=["ticket", "sport"])
    tix_sports = all_sports.groupby("ticket")["sport"].nunique()
    all_nhl_tix = set(tix_sports[tix_sports == 1].index)
    d = d[d["sport"] == "nhl"].copy()
    d["placed_date"] = d["placed_date"].astype(str)
    d["is_holdout"] = d["is_holdout"].astype(int) == 1
    d["all_nhl_ticket"] = d["ticket"].isin(all_nhl_tix)
    d = d.drop_duplicates(["ticket", "market_ticker"]).reset_index(drop=True)
    d["tix_n_nhl"] = d.groupby("ticket")["market_ticker"].transform("size")
    d["n_games_nhl"] = d.groupby("ticket")["game_key"].transform("nunique")
    # valid player prop row (player field is a label on total/spread/moneyline rows)
    d["valid_player"] = d["mtype"].isin(PROP_MTYPES) & d["player"].notna()
    d["player_v"] = d["player"].where(d["valid_player"])
    d["same_game_n"] = d.groupby(["ticket", "game_key"])["market_ticker"].transform("size")
    d["same_player_n"] = d.groupby(["ticket", "player_v", "game_key"])["market_ticker"].transform("size")
    d["same_player_mtype_n"] = d.groupby(["ticket", "player_v", "game_key", "mtype"])["market_ticker"].transform("size")
    d["same_mtype_game_n"] = d.groupby(["ticket", "game_key", "mtype"])["market_ticker"].transform("size")
    d["same_team_game_n"] = d.groupby(["ticket", "game_key", "subject_team"])["market_ticker"].transform("size")
    game_teams = d.groupby(["ticket", "game_key"])["subject_team"].nunique()
    d["game_teams_n"] = d.set_index(["ticket", "game_key"]).index.map(game_teams).values
    d["has_same_game_partner"] = d["same_game_n"] > 1
    d["has_same_player_partner"] = (d["same_player_n"] > 1) & d["valid_player"]
    d["has_same_player_diff_mtype"] = d["has_same_player_partner"] & (d["same_player_n"] > d["same_player_mtype_n"])
    d["has_same_mtype_partner"] = d["same_mtype_game_n"] > 1
    d["has_same_team_partner"] = (d["same_team_game_n"] > 1) & d["subject_team"].notna()
    d["has_opp_team_partner"] = (d["game_teams_n"] >= 2) & d["same_game_n"] > 1
    d["single_game_ticket"] = d["n_games_nhl"] == 1
    tix_min_p = d.groupby("ticket")["price"].transform("min")
    tix_max_p = d.groupby("ticket")["price"].transform("max")
    d["all_ticket_legs_80_95"] = (tix_min_p >= PRICE_LO) & (tix_max_p <= PRICE_HI)
    d["band"] = price_band(d["price"])
    d["band_80_85"] = (d["price"] >= 0.80) & (d["price"] < 0.85)
    d["band_85_90"] = (d["price"] >= 0.85) & (d["price"] < 0.90)
    d["band_90_95"] = (d["price"] >= 0.90) & (d["price"] <= 0.95)
    d["price_95plus"] = d["price"] > 0.95
    d["prot_b"] = d["prot"].fillna(False).astype(bool)
    d["live_b"] = d["live"].fillna(False).astype(bool)
    d["side_no"] = d["side"].astype(str).str.lower() == "no"
    return d


def leg_rules(d):
    b = d["band"]
    rules = [
        ("leg_price_80_85", "NHL leg price 80-85c", d["band_80_85"]),
        ("leg_price_85_90", "NHL leg price 85-90c", d["band_85_90"]),
        ("leg_price_90_95", "NHL leg price 90-95c", d["band_90_95"]),
        ("leg_price_80_95", "NHL leg price 80-95c (band)", b),
        ("leg_band_same_game_partner", "80-95c leg with same-game partner in ticket", b & d["has_same_game_partner"]),
        ("leg_band_no_same_game_partner", "80-95c leg with NO same-game partner in ticket", b & ~d["has_same_game_partner"]),
        ("leg_band_single_game_ticket", "80-95c leg in single-game NHL ticket", b & d["single_game_ticket"]),
        ("leg_band_multi_game_ticket", "80-95c leg in multi-game NHL ticket", b & ~d["single_game_ticket"]),
        ("leg_band_same_player_partner", "80-95c leg with same-player partner in ticket", b & d["has_same_player_partner"]),
        ("leg_band_no_same_player_partner", "80-95c leg with NO same-player partner", b & ~d["has_same_player_partner"]),
        ("leg_band_same_player_diff_mtype", "80-95c leg with same-player diff-market partner", b & d["has_same_player_diff_mtype"]),
        ("leg_band_same_mtype_partner", "80-95c leg with same-mtype same-game partner", b & d["has_same_mtype_partner"]),
        ("leg_band_same_team_partner", "80-95c leg with teammate partner in same game", b & d["has_same_team_partner"]),
        ("leg_band_opp_team_partner", "80-95c leg with opponent-team partner in same game", b & d["has_opp_team_partner"]),
        ("leg_band_tixsize_2_4", "80-95c leg, ticket size 2-4 NHL legs", b & d["tix_n_nhl"].between(2, 4)),
        ("leg_band_tixsize_5_14", "80-95c leg, ticket size 5-14 NHL legs", b & d["tix_n_nhl"].between(5, 14)),
        ("leg_band_tixsize_15plus", "80-95c leg, ticket size 15+ NHL legs", b & (d["tix_n_nhl"] >= 15)),
        ("leg_band_all_ticket_legs_80_95", "80-95c leg, all NHL legs in ticket 80-95c", b & d["all_ticket_legs_80_95"]),
        ("leg_band_all_nhl_ticket", "80-95c leg in all-NHL ticket", b & d["all_nhl_ticket"]),
        ("leg_all_same_game_partner", "any-price NHL leg with same-game partner", d["has_same_game_partner"]),
        ("leg_all_same_player_partner", "any-price NHL leg with same-player partner", d["has_same_player_partner"]),
        ("leg_all_single_game_ticket", "any-price NHL leg in single-game NHL ticket", d["single_game_ticket"]),
        ("leg_band_prot", "80-95c leg, PROT leg", b & d["prot_b"]),
        ("leg_band_live", "80-95c leg, LIVE (placed after start)", b & d["live_b"]),
        ("leg_band_side_no", "80-95c leg, side=NO", b & d["side_no"]),
        ("leg_band_side_yes", "80-95c leg, side=YES", b & ~d["side_no"]),
        ("leg_95plus_same_game_partner", "95c+ leg with same-game partner", d["price_95plus"] & d["has_same_game_partner"]),
    ]
    return rules


def split_folds(dates, n=3):
    s = pd.Series(list(dates)).astype(str)
    counts = s.value_counts().sort_index()
    total = counts.sum()
    folds = {}
    cum = 0
    for date, cnt in counts.items():
        idx = min(n - 1, int((cum + cnt / 2.0) / total * n)) if total > 0 else 0
        folds[date] = idx
        cum += cnt
    return folds


def eval_rule_mask(d, mask, folds_map=None):
    disc = d[~d["is_holdout"]]
    hold = d[d["is_holdout"]]
    m = pd.Series(np.asarray(mask, dtype=bool), index=d.index)
    dm = m[~d["is_holdout"]].values
    hm = m[d["is_holdout"]].values

    def summ(sub, mm, cluster_col="placed_date"):
        n = int(mm.sum())
        if n == 0:
            return dict(n=0, hit=None, price=None, edge=None, p=1.0, n_clusters=0)
        hit = float(sub.loc[mm, "hit"].mean())
        price = float(sub.loc[mm, "price"].mean())
        edge = hit - price
        st = cluster_stats(sub.loc[mm, "hit"].values - sub.loc[mm, "price"].values,
                           sub.loc[mm, cluster_col].values)
        return dict(n=n, hit=hit, price=price, edge=edge, p=st["p"], n_clusters=st["n_clusters"])

    out = {"disc": summ(disc, dm), "hold": summ(hold, hm)}
    fold_stats = []
    if folds_map is not None:
        dd = disc.loc[dm, ["placed_date", "hit", "price"]].copy()
        dd["fold"] = dd["placed_date"].map(folds_map)
        for fi in range(3):
            sub = dd[dd["fold"] == fi]
            if len(sub) == 0:
                fold_stats.append(dict(fold=fi, n=0, hit=None, price=None, edge=None))
            else:
                fold_stats.append(dict(fold=fi, n=int(len(sub)),
                                       hit=float(sub["hit"].mean()),
                                       price=float(sub["price"].mean()),
                                       edge=float(sub["hit"].mean() - sub["price"].mean())))
    out["folds"] = fold_stats
    signs = [np.sign(f["edge"]) for f in fold_stats if f["n"] > 0 and f["edge"] is not None]
    ds = np.sign(out["disc"]["edge"]) if out["disc"]["edge"] is not None else 0
    out["fold_same_sign"] = int(sum(1 for s in signs if s == ds and s != 0))
    out["fold_stability"] = f"{out['fold_same_sign']}/{len(signs)}" if signs else "n/a"
    return out


# ---------------------------------------------------------------------------
# Real pair-level analysis (within-ticket NHL leg pairs)
# ---------------------------------------------------------------------------
def build_pairs(d):
    rows = []
    for ticket, g in d.groupby("ticket", sort=False):
        n = len(g)
        if n < 2:
            continue
        ii, jj = np.triu_indices(n, k=1)
        gi = g.iloc[ii]
        gj = g.iloc[jj]
        player_i = gi["player"].where(gi["valid_player"])
        player_j = gj["player"].where(gj["valid_player"])
        same_game = gi["game_key"].values == gj["game_key"].values
        same_player = same_game & (player_i.values == player_j.values) & pd.notna(player_i.values) & pd.notna(player_j.values)
        df = pd.DataFrame({
            "ticket": ticket,
            "placed_date": gi["placed_date"].values,
            "is_holdout": gi["is_holdout"].values | gj["is_holdout"].values,
            "hit_both": gi["hit"].values * gj["hit"].values,
            "price_prod": gi["price"].values * gj["price"].values,
            "same_game": same_game,
            "same_player": same_player,
            "same_mtype": gi["mtype"].values == gj["mtype"].values,
            "same_team": same_game & (gi["subject_team"].values == gj["subject_team"].values) & pd.notna(gi["subject_team"].values) & pd.notna(gj["subject_team"].values),
            "opp_team": same_game & pd.notna(gi["subject_team"].values) & pd.notna(gj["subject_team"].values) & (gi["subject_team"].values != gj["subject_team"].values),
            "both_band": gi["band"].values & gj["band"].values,
            "both_90_95": gi["band_90_95"].values & gj["band_90_95"].values,
            "both_80_90": ((gi["price"].values >= 0.80) & (gi["price"].values < 0.90) & (gj["price"].values >= 0.80) & (gj["price"].values < 0.90)),
            "hi": gi["hit"].values,
            "hj": gj["hit"].values,
            "pi": gi["price"].values,
            "pj": gj["price"].values,
        })
        rows.append(df)
    if not rows:
        return pd.DataFrame()
    p = pd.concat(rows, ignore_index=True)
    p["same_game_diff_player"] = p["same_game"] & ~p["same_player"]
    p["same_player_diff_mtype"] = p["same_player"] & ~p["same_mtype"]
    p["cross_game"] = ~p["same_game"]
    p["same_game_same_mtype"] = p["same_game"] & ~p["same_player"] & p["same_mtype"]
    p["same_game_same_team"] = p["same_game"] & ~p["same_player"] & p["same_team"]
    p["same_game_opp_team"] = p["same_game"] & ~p["same_player"] & p["opp_team"]
    return p


def pair_rules(p):
    rules = [
        ("pair_all", "All within-ticket NHL leg pairs", pd.Series(True, index=p.index)),
        ("pair_same_game_diff_player", "Same-game, different-player pair", p["same_game_diff_player"]),
        ("pair_same_game_diff_player_band", "Same-game, diff-player pair, both 80-95c", p["same_game_diff_player"] & p["both_band"]),
        ("pair_same_game_same_mtype_band", "Same-game, diff-player, same-market pair, both 80-95c", p["same_game_same_mtype"] & p["both_band"]),
        ("pair_same_game_same_team_band", "Same-game, teammate pair, both 80-95c", p["same_game_same_team"] & p["both_band"]),
        ("pair_same_game_opp_team_band", "Same-game, opponent pair, both 80-95c", p["same_game_opp_team"] & p["both_band"]),
        ("pair_same_player", "Same-player pair (same game, same ticket)", p["same_player"]),
        ("pair_same_player_band", "Same-player pair, both 80-95c", p["same_player"] & p["both_band"]),
        ("pair_same_player_diff_mtype_band", "Same-player diff-market pair, both 80-95c", p["same_player_diff_mtype"] & p["both_band"]),
        ("pair_same_player_same_mtype_band", "Same-player same-market pair (multi-line), both 80-95c", p["same_player"] & p["same_mtype"] & p["both_band"]),
        ("pair_cross_game_band", "Cross-game pair, both 80-95c (baseline)", p["cross_game"] & p["both_band"]),
        ("pair_same_game_diff_player_90_95", "Same-game, diff-player pair, both 90-95c", p["same_game_diff_player"] & p["both_90_95"]),
        ("pair_same_game_diff_player_80_90", "Same-game, diff-player pair, both 80-90c", p["same_game_diff_player"] & p["both_80_90"]),
        ("pair_same_game_same_mtype", "Same-game, diff-player, same-market pair (all prices)", p["same_game_same_mtype"]),
    ]
    return rules


def eval_pair_rule(p, mask, folds_map=None):
    mask = pd.Series(np.asarray(mask, bool), index=p.index)
    disc = p[~p["is_holdout"]]
    hold = p[p["is_holdout"]]
    dm = mask[~p["is_holdout"]].values
    hm = mask[p["is_holdout"]].values

    def summ(sub, mm):
        n = int(mm.sum())
        if n == 0:
            return dict(n=0, hit=None, price=None, edge=None, p=1.0, n_clusters=0)
        hit = float(sub.loc[mm, "hit_both"].mean())
        price = float(sub.loc[mm, "price_prod"].mean())
        edge = hit - price
        st = cluster_stats(sub.loc[mm, "hit_both"].values - sub.loc[mm, "price_prod"].values,
                           sub.loc[mm, "placed_date"].values)
        hi = sub.loc[mm, "hi"].values.astype(float)
        hj = sub.loc[mm, "hj"].values.astype(float)
        pi, pj = float(hi.mean()), float(hj.mean())
        p11 = hit
        denom = math.sqrt(max(pi * (1 - pi) * pj * (1 - pj), 1e-12))
        phi = (p11 - pi * pj) / denom
        return dict(n=n, hit=hit, price=price, edge=edge, p=st["p"], n_clusters=st["n_clusters"],
                    pi=pi, pj=pj, phi=phi,
                    cond_i_given_j=(p11 / pj if pj > 0 else None),
                    cond_j_given_i=(p11 / pi if pi > 0 else None))

    out = {"disc": summ(disc, dm), "hold": summ(hold, hm)}
    fold_stats = []
    if folds_map is not None:
        dd = disc.loc[dm, ["placed_date", "hit_both", "price_prod"]].copy()
        dd["fold"] = dd["placed_date"].map(folds_map)
        for fi in range(3):
            sub = dd[dd["fold"] == fi]
            if len(sub) == 0:
                fold_stats.append(dict(fold=fi, n=0, hit=None, price=None, edge=None))
            else:
                fold_stats.append(dict(fold=fi, n=int(len(sub)),
                                       hit=float(sub["hit_both"].mean()),
                                       price=float(sub["price_prod"].mean()),
                                       edge=float(sub["hit_both"].mean() - sub["price_prod"].mean())))
    out["folds"] = fold_stats
    signs = [np.sign(f["edge"]) for f in fold_stats if f["n"] > 0 and f["edge"] is not None]
    ds = np.sign(out["disc"]["edge"]) if out["disc"]["edge"] is not None else 0
    out["fold_same_sign"] = int(sum(1 for s in signs if s == ds and s != 0))
    out["fold_stability"] = f"{out['fold_same_sign']}/{len(signs)}" if signs else "n/a"
    return out


# ---------------------------------------------------------------------------
# Ticket-level independence check (tickets with >=2 NHL legs; all-NHL subset)
# ---------------------------------------------------------------------------
def ticket_summary(d):
    t = d.copy()
    g = t.groupby("ticket").agg(
        n_legs=("market_ticker", "size"),
        n_games=("game_key", "nunique"),
        all_hit=("hit", "min"),
        prod_price=("price", "prod"),
        has_same_player=("has_same_player_partner", "any"),
        all_nhl=("all_nhl_ticket", "first"),
        is_holdout=("is_holdout", "first"),
        placed_date=("placed_date", "first"),
        min_price=("price", "min"),
        max_price=("price", "max"),
    ).reset_index()
    g = g[g["n_legs"] >= 2].copy()
    g["single_game"] = g["n_games"] == 1
    g["all_band"] = (g["min_price"] >= PRICE_LO) & (g["max_price"] <= PRICE_HI)

    def summarize(sub, label):
        if len(sub) == 0:
            return dict(label=label, n_tickets=0)
        resid = sub["all_hit"].astype(float).values - sub["prod_price"].astype(float).values
        st = cluster_stats(resid, sub["placed_date"].values)
        return dict(
            label=label, n_tickets=int(len(sub)),
            n_legs_mean=float(sub["n_legs"].mean()),
            observed_winners=int(sub["all_hit"].sum()),
            observed_all_hit_rate=float(sub["all_hit"].mean()),
            expected_winners_independence=float(sub["prod_price"].sum()),
            expected_all_hit_rate_independence=float(sub["prod_price"].mean()),
            mean_residual=float(resid.mean()),
            p_cluster=st["p"],
            n_clusters=st["n_clusters"],
            ratio_rate=(float(sub["all_hit"].mean() / sub["prod_price"].mean()) if sub["prod_price"].mean() > 0 else None),
        )

    out = []
    for split_name, sub0 in [("discovery", g[~g["is_holdout"]]), ("holdout", g[g["is_holdout"]])]:
        out.append(summarize(sub0, f"{split_name}_all"))
        out.append(summarize(sub0[sub0["all_nhl"]], f"{split_name}_all_nhl_ticket"))
        out.append(summarize(sub0[sub0["single_game"]], f"{split_name}_single_game"))
        out.append(summarize(sub0[~sub0["single_game"]], f"{split_name}_multi_game"))
        out.append(summarize(sub0[sub0["has_same_player"]], f"{split_name}_has_same_player"))
        out.append(summarize(sub0[~sub0["has_same_player"]], f"{split_name}_no_same_player"))
        out.append(summarize(sub0[sub0["all_band"]], f"{split_name}_all_legs_80_95"))
        out.append(summarize(sub0[sub0["n_legs"] <= 4], f"{split_name}_size_2_4"))
        out.append(summarize(sub0[(sub0["n_legs"] >= 5) & (sub0["n_legs"] <= 14)], f"{split_name}_size_5_14"))
        out.append(summarize(sub0[sub0["n_legs"] >= 15], f"{split_name}_size_15plus"))
    return out, g


def eval_ticket_rule(g, mask, folds_map=None):
    g = g.copy()
    g["all_hit_f"] = g["all_hit"].astype(float)
    g["resid"] = g["all_hit_f"] - g["prod_price"].astype(float)
    mask = pd.Series(np.asarray(mask, bool), index=g.index)
    disc = g[~g["is_holdout"]]
    hold = g[g["is_holdout"]]
    dm = mask[~g["is_holdout"]].values
    hm = mask[g["is_holdout"]].values

    def summ(sub, mm):
        n = int(mm.sum())
        if n == 0:
            return dict(n=0, hit=None, price=None, edge=None, p=1.0, n_clusters=0)
        hit = float(sub.loc[mm, "all_hit_f"].mean())
        price = float(sub.loc[mm, "prod_price"].mean())
        st = cluster_stats(sub.loc[mm, "resid"].values, sub.loc[mm, "placed_date"].values)
        return dict(n=n, hit=hit, price=price, edge=hit - price, p=st["p"], n_clusters=st["n_clusters"],
                    observed_winners=int(sub.loc[mm, "all_hit_f"].sum()),
                    expected_winners=float(sub.loc[mm, "prod_price"].sum()))

    out = {"disc": summ(disc, dm), "hold": summ(hold, hm)}
    fold_stats = []
    if folds_map is not None:
        dd = disc.loc[dm, ["placed_date", "all_hit_f", "prod_price"]].copy()
        dd["fold"] = dd["placed_date"].map(folds_map)
        for fi in range(3):
            sub = dd[dd["fold"] == fi]
            if len(sub) == 0:
                fold_stats.append(dict(fold=fi, n=0, hit=None, price=None, edge=None))
            else:
                fold_stats.append(dict(fold=fi, n=int(len(sub)),
                                       hit=float(sub["all_hit_f"].mean()),
                                       price=float(sub["prod_price"].mean()),
                                       edge=float(sub["all_hit_f"].mean() - sub["prod_price"].mean())))
    out["folds"] = fold_stats
    signs = [np.sign(f["edge"]) for f in fold_stats if f["n"] > 0 and f["edge"] is not None]
    ds = np.sign(out["disc"]["edge"]) if out["disc"]["edge"] is not None else 0
    out["fold_same_sign"] = int(sum(1 for s in signs if s == ds and s != 0))
    out["fold_stability"] = f"{out['fold_same_sign']}/{len(signs)}" if signs else "n/a"
    return out


# ---------------------------------------------------------------------------
# Historical fs_parlay_legs NHL correlation (multi-season, YES main lines)
# ---------------------------------------------------------------------------
def load_fs():
    cols = ["sport", "season", "date", "gid", "player_key", "market", "side",
            "line", "alt_dist", "ask", "fair", "hit", "price_source"]
    import pyarrow.parquet as pq
    df = pq.read_table(IN_DIR / "fs_parlay_legs.parquet", columns=cols,
                       filters=[("sport", "=", "NHL"), ("side", "=", "YES")]).to_pandas()
    if SMOKE:
        df = df.sample(frac=0.25, random_state=1)
    df["hit"] = df["hit"].astype(float)
    df["date"] = df["date"].astype(str)
    return df


def build_fs_pairs(legs, q_col):
    """Enumerate within-game pairs for FS legs that already have 'q' column."""
    rows = []
    for gid, g in legs.groupby("gid", sort=False):
        k = len(g)
        if k < 2:
            continue
        ii, jj = np.triu_indices(k, k=1)
        h = g["hit"].values.astype(float)
        q = g["q"].values.astype(float)
        f = g["fair"].values.astype(float) if "fair" in g else q
        a = g["ask"].values.astype(float) if "ask" in g else q
        same_player = g["player_key"].values[ii] == g["player_key"].values[jj]
        same_market = g["market"].values[ii] == g["market"].values[jj]
        rows.append(pd.DataFrame({
            "gid": gid,
            "season": g["season"].values[0],
            "same_player": same_player,
            "same_market": same_market,
            "both": h[ii] * h[jj],
            "hi": h[ii],
            "hj": h[jj],
            "exp_q": q[ii] * q[jj],
            "exp_fair": f[ii] * f[jj],
            "exp_ask": a[ii] * a[jj],
        }))
    if not rows:
        return pd.DataFrame()
    return pd.concat(rows, ignore_index=True)


def eval_fs_mask(pr, mask, cluster_col="gid", fold_col="season"):
    mask = pd.Series(np.asarray(mask, bool), index=pr.index)
    sub = pr[mask].copy()
    n = len(sub)
    if n == 0:
        return dict(disc=dict(n=0), hold=dict(n=0), folds=[], fold_stability="n/a", fold_same_sign=0)
    # primary excess uses empirical q (computed separately for other bases)
    excess = sub["both"].values - sub["exp_q"].values
    st = cluster_stats(excess, sub[cluster_col].values)
    folds = []
    for s, sg in sub.groupby(fold_col):
        e = sg["both"].values - sg["exp_q"].values
        folds.append(dict(fold=str(s), n=int(len(sg)), edge=float(e.mean()),
                          hit=float(sg["both"].mean()), price=float(sg["exp_q"].mean())))
    ds = np.sign(st["mean"]) if st["mean"] is not None else 0
    signs = [np.sign(f["edge"]) for f in folds if f["n"] > 0]
    fs_same = int(sum(1 for s in signs if s == ds and s != 0))
    diag = dict(
        both_rate=float(sub["both"].mean()),
        exp_q_rate=float(sub["exp_q"].mean()),
        exp_fair_rate=float(sub["exp_fair"].mean()),
        exp_ask_rate=float(sub["exp_ask"].mean()),
        excess_vs_q=float((sub["both"] - sub["exp_q"]).mean()),
        excess_vs_fair=float((sub["both"] - sub["exp_fair"]).mean()),
        excess_vs_ask=float((sub["both"] - sub["exp_ask"]).mean()),
    )
    p_fair = cluster_stats(sub["both"].values - sub["exp_fair"].values, sub[cluster_col].values)["p"]
    p_ask = cluster_stats(sub["both"].values - sub["exp_ask"].values, sub[cluster_col].values)["p"]
    diag["p_vs_fair"] = p_fair
    diag["p_vs_ask"] = p_ask
    # conditional / phi pooled
    hi = None
    return dict(disc=dict(n=n, hit=diag["both_rate"], price=diag["exp_q_rate"],
                          edge=diag["excess_vs_q"], p=st["p"], n_clusters=st["n_clusters"]),
                hold=dict(n=0, hit=None, price=None, edge=None, p=1.0, n_clusters=0),
                folds=folds, fold_stability=f"{fs_same}/{len(signs)}" if signs else "n/a",
                fold_same_sign=fs_same, diag=diag,
                fold_col=fold_col)


def fs_cross_game_baseline(legs, n_sample=200000):
    rng = np.random.default_rng(42)
    arr = legs[["gid", "season", "hit", "q", "fair", "ask"]].values
    n = len(arr)
    if n < 10:
        return None
    m = min(n_sample, n * 5)
    i = rng.integers(0, n, size=m)
    j = rng.integers(0, n, size=m)
    keep = arr[i, 0] != arr[j, 0]
    i, j = i[keep], j[keep]
    h_i = arr[i, 2].astype(float); h_j = arr[j, 2].astype(float)
    q_i = arr[i, 3].astype(float); q_j = arr[j, 3].astype(float)
    f_i = arr[i, 4].astype(float); f_j = arr[j, 4].astype(float)
    a_i = arr[i, 5].astype(float); a_j = arr[j, 5].astype(float)
    both = h_i * h_j
    exp_q = q_i * q_j
    exp_fair = f_i * f_j
    exp_ask = a_i * a_j
    st = cluster_stats(both - exp_q, arr[i, 0])
    st_fair = cluster_stats(both - exp_fair, arr[i, 0])
    seasons = arr[i, 1]
    folds = []
    for s in np.unique(seasons):
        mm = seasons == s
        folds.append(dict(fold=str(s), n=int(mm.sum()), edge=float((both[mm] - exp_q[mm]).mean()),
                          hit=float(both[mm].mean()), price=float(exp_q[mm].mean())))
    ds = np.sign(st["mean"]) if st["mean"] is not None else 0
    signs = [np.sign(f["edge"]) for f in folds if f["n"] > 0]
    fs_same = int(sum(1 for s in signs if s == ds and s != 0))
    return dict(disc=dict(n=int(len(both)), hit=float(both.mean()), price=float(exp_q.mean()),
                          edge=float((both - exp_q).mean()), p=st["p"], n_clusters=st["n_clusters"]),
                hold=dict(n=0, hit=None, price=None, edge=None, p=1.0, n_clusters=0),
                folds=folds, fold_stability=f"{fs_same}/{len(signs)}" if signs else "n/a",
                fold_same_sign=fs_same,
                diag=dict(both_rate=float(both.mean()), exp_q_rate=float(exp_q.mean()),
                          exp_fair_rate=float(exp_fair.mean()), exp_ask_rate=float(exp_ask.mean()),
                          excess_vs_q=float((both - exp_q).mean()),
                          excess_vs_fair=float((both - exp_fair).mean()),
                          excess_vs_ask=float((both - exp_ask).mean()),
                          p_vs_fair=st_fair["p"]))


# ---------------------------------------------------------------------------
# Supporting: Kalshi 85-95c NHL universe (no holdout; dates <= 2026-12-26)
# ---------------------------------------------------------------------------
def supporting_kalshi85():
    try:
        k = pd.read_csv(IN_DIR / "kalshi_legs_85_95.csv.gz")
    except Exception:
        return None, []
    kn = k[k["sport"].astype(str).str.lower() == "nhl"].copy()
    kn["date"] = kn["date"].astype(str)
    kn["hit"] = kn["outcome_hit"].astype(float)
    kn["ask"] = kn["ask"].astype(float)
    kn["band_edge"] = kn["hit"] - kn["ask"]
    # overall marginal calibration variant
    st_all = cluster_stats(kn["band_edge"].values, kn["date"].values)
    # time folds (3) by date
    dates = sorted(kn["date"].unique())
    folds3 = split_folds(kn["date"].values, n=3) if len(dates) >= 3 else {}
    fstats = []
    for fi in range(3):
        fd = [d for d in dates if folds3.get(d, -1) == fi]
        sub = kn[kn["date"].isin(fd)]
        fstats.append(dict(fold=fi, n=int(len(sub)), edge=float(sub["band_edge"].mean()) if len(sub) else None,
                           hit=float(sub["hit"].mean()) if len(sub) else None,
                           price=float(sub["ask"].mean()) if len(sub) else None))
    ds = np.sign(st_all["mean"]) if st_all["mean"] is not None else 0
    signs = [np.sign(f["edge"]) for f in fstats if f["n"] > 0 and f["edge"] is not None]
    fs_same = int(sum(1 for s in signs if s == ds and s != 0))
    overall = dict(disc=dict(n=int(len(kn)), hit=float(kn["hit"].mean()), price=float(kn["ask"].mean()),
                             edge=float(kn["hit"].mean() - kn["ask"].mean()), p=st_all["p"],
                             n_clusters=st_all["n_clusters"]),
                   hold=dict(n=0, hit=None, price=None, edge=None, p=1.0, n_clusters=0),
                   folds=fstats, fold_stability=f"{fs_same}/{len(signs)}" if signs else "n/a",
                   fold_same_sign=fs_same)

    # pair-level same-game player pairs: use player legs only, different players
    pl = kn[kn["player"].notna()].copy()
    rows = []
    for (date, game), g in pl.groupby(["date", "game"], sort=False):
        n = len(g)
        if n < 2:
            continue
        ii, jj = np.triu_indices(n, k=1)
        same_player = g["player"].values[ii] == g["player"].values[jj]
        rows.append(pd.DataFrame({
            "date": g["date"].values[0],
            "game": game,
            "same_player": same_player,
            "same_stat": g["stat_family"].values[ii] == g["stat_family"].values[jj],
            "both": g["hit"].values[ii] * g["hit"].values[jj],
            "price_prod": g["ask"].values[ii] * g["ask"].values[jj],
        }))
    pr = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()

    def eval_pair(mask, name):
        if len(pr) == 0:
            return dict(variant_id=name, label=name, disc=dict(n=0), hold=dict(n=0), folds=[], fold_stability="n/a", fold_same_sign=0)
        sub = pr[np.asarray(mask)]
        n = len(sub)
        if n == 0:
            return dict(variant_id=name, label=name, disc=dict(n=0), hold=dict(n=0), folds=[], fold_stability="n/a", fold_same_sign=0)
        edge = sub["both"].values - sub["price_prod"].values
        st = cluster_stats(edge, sub["date"].values)
        fstats = []
        for fi in range(3):
            fd = [d for d in dates if folds3.get(d, -1) == fi]
            sg = sub[sub["date"].isin(fd)]
            if len(sg):
                fstats.append(dict(fold=fi, n=int(len(sg)),
                                   hit=float(sg["both"].mean()), price=float(sg["price_prod"].mean()),
                                   edge=float(sg["both"].mean() - sg["price_prod"].mean())))
            else:
                fstats.append(dict(fold=fi, n=0, hit=None, price=None, edge=None))
        ds2 = np.sign(st["mean"]) if st["mean"] is not None else 0
        signs2 = [np.sign(f["edge"]) for f in fstats if f["n"] > 0 and f["edge"] is not None]
        fs_same2 = int(sum(1 for s in signs2 if s == ds2 and s != 0))
        return dict(variant_id=name, label=name,
                    disc=dict(n=int(n), hit=float(sub["both"].mean()), price=float(sub["price_prod"].mean()),
                              edge=float(edge.mean()), p=st["p"], n_clusters=st["n_clusters"]),
                    hold=dict(n=0, hit=None, price=None, edge=None, p=1.0, n_clusters=0),
                    folds=fstats, fold_stability=f"{fs_same2}/{len(signs2)}" if signs2 else "n/a",
                    fold_same_sign=fs_same2)

    pairs_out = []
    if len(pr):
        pairs_out.append(eval_pair(pr["same_player"].values == False, "k85_same_game_diff_player_player_pairs"))
        # cross-game baseline: random samples of player legs from different games
        rng = np.random.default_rng(7)
        arr = pl[["date", "game", "hit", "ask"]].values
        m = min(200000, len(arr) * 5)
        ii = rng.integers(0, len(arr), size=m)
        jj = rng.integers(0, len(arr), size=m)
        keep = arr[ii, 1] != arr[jj, 1]
        ii, jj = ii[keep], jj[keep]
        both = arr[ii, 2].astype(float) * arr[jj, 2].astype(float)
        prod = arr[ii, 3].astype(float) * arr[jj, 3].astype(float)
        st = cluster_stats(both - prod, arr[ii, 0])
        fstats = []
        for fi in range(3):
            fd = [d for d in dates if folds3.get(d, -1) == fi]
            mm = np.isin(arr[ii, 0], fd)
            fstats.append(dict(fold=fi, n=int(mm.sum()),
                               hit=float(both[mm].mean()) if mm.sum() else None,
                               price=float(prod[mm].mean()) if mm.sum() else None,
                               edge=float((both[mm] - prod[mm]).mean()) if mm.sum() else None))
        ds2 = np.sign(st["mean"]) if st["mean"] is not None else 0
        signs2 = [np.sign(f["edge"]) for f in fstats if f["n"] > 0 and f["edge"] is not None]
        fs_same2 = int(sum(1 for s in signs2 if s == ds2 and s != 0))
        pairs_out.append(dict(variant_id="k85_cross_game_player_pairs_baseline", label="k85_cross_game_player_pairs_baseline",
                              disc=dict(n=int(len(both)), hit=float(both.mean()), price=float(prod.mean()),
                                        edge=float((both - prod).mean()), p=st["p"], n_clusters=st["n_clusters"]),
                              hold=dict(n=0, hit=None, price=None, edge=None, p=1.0, n_clusters=0),
                              folds=fstats, fold_stability=f"{fs_same2}/{len(signs2)}" if signs2 else "n/a",
                              fold_same_sign=fs_same2))
    return overall, pairs_out, kn


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    d = load_real()
    disc_dates = d.loc[~d["is_holdout"], "placed_date"].value_counts().sort_index()
    folds_map = split_folds(d.loc[~d["is_holdout"], "placed_date"].values, n=3)
    pairs = build_pairs(d)
    pair_folds = folds_map

    all_variants = []
    # --- real leg rules ---
    leg_out = []
    for vid, label, mask in leg_rules(d):
        res = eval_rule_mask(d, mask.values, folds_map)
        res.update(variant_id=vid, domain="real_leg", sport="NHL", label=label)
        leg_out.append(res)
        all_variants.append(res)
    # --- real pair rules ---
    pair_out = []
    for vid, label, mask in pair_rules(pairs):
        res = eval_pair_rule(pairs, mask.values, pair_folds)
        res.update(variant_id=vid, domain="real_pair", sport="NHL", label=label)
        pair_out.append(res)
        all_variants.append(res)
    # --- ticket-level rules ---
    tix, tix_g = ticket_summary(d)
    ticket_rules = [
        ("ticket_all_ge2_nhl_legs", "Ticket joint all-hit (>=2 NHL legs) vs product of NHL leg prices", pd.Series(True, index=tix_g.index)),
        ("ticket_single_game", "Single-game ticket joint all-hit vs product of NHL leg prices", tix_g["single_game"]),
        ("ticket_all_legs_80_95", "Ticket joint all-hit (all NHL legs 80-95c) vs price product", tix_g["all_band"]),
        ("ticket_no_same_player", "Ticket joint all-hit, no same-player legs", ~tix_g["has_same_player"]),
    ]
    ticket_out = []
    tix_folds = folds_map
    for vid, label, mask in ticket_rules:
        res = eval_ticket_rule(tix_g, mask.values, tix_folds)
        res.update(variant_id=vid, domain="real_ticket", sport="NHL", label=label)
        ticket_out.append(res)
        all_variants.append(res)

    # --- FS historical ---
    fs = load_fs()
    main_fs = fs[fs["alt_dist"] == 0].copy()
    q_main = main_fs.groupby(["season", "market"])["hit"].mean().rename("q")
    main_fs = main_fs.join(q_main, on=["season", "market"])
    fs_pr = build_fs_pairs(main_fs, "q")
    fs_out = []
    fs_variants = [
        ("fs_main_same_game_diff_player", "FS NHL main lines: same-game diff-player pair both-hit excess (vs season-market q)",
         (fs_pr["same_player"] == False)),
        ("fs_main_same_game_same_market", "FS NHL main lines: same-game diff-player same-market pair excess (vs q)",
         (fs_pr["same_player"] == False) & fs_pr["same_market"]),
        ("fs_main_same_player_diff_market", "FS NHL main lines: same-player diff-market (points+shots) pair excess (vs q)",
         fs_pr["same_player"] & ~fs_pr["same_market"]),
        ("fs_main_same_player_same_market", "FS NHL main lines: same-player same-market pair excess (multi-line)",
         fs_pr["same_player"] & fs_pr["same_market"]),
    ]
    for vid, label, mask in fs_variants:
        res = eval_fs_mask(fs_pr, mask.values)
        res.update(variant_id=vid, domain="fs_hist", sport="NHL", label=label)
        fs_out.append(res)
        all_variants.append(res)
    base = fs_cross_game_baseline(main_fs)
    if base is not None:
        base.update(variant_id="fs_main_cross_game_baseline",
                    domain="fs_hist", sport="NHL",
                    label="FS NHL main lines: cross-game pair baseline (vs q)")
        fs_out.append(base)
        all_variants.append(base)

    # FS fair/ask basis diagnostics (reported, not separate multiplicity variants except same-player vs fair/ask)
    fs_basis = {}
    for name, mask in [
        ("same_player_diff_market", (fs_pr["same_player"] & ~fs_pr["same_market"]).values),
        ("same_game_diff_player", (fs_pr["same_player"] == False).values),
    ]:
        sub = fs_pr[mask]
        pi_m = float(sub["hi"].mean()); pj_m = float(sub["hj"].mean())
        phi_m = float((sub["both"].mean() - pi_m * pj_m) / math.sqrt(max(pi_m * (1 - pi_m) * pj_m * (1 - pj_m), 1e-12)))
        fs_basis[name] = dict(
            n=int(len(sub)),
            both_rate=float(sub["both"].mean()),
            exp_q_rate=float(sub["exp_q"].mean()),
            exp_fair_rate=float(sub["exp_fair"].mean()),
            exp_ask_rate=float(sub["exp_ask"].mean()),
            excess_vs_q=float((sub["both"] - sub["exp_q"]).mean()),
            excess_vs_fair=float((sub["both"] - sub["exp_fair"]).mean()),
            excess_vs_ask=float((sub["both"] - sub["exp_ask"]).mean()),
            p_vs_q=cluster_stats(sub["both"].values - sub["exp_q"].values, sub["gid"].values)["p"],
            p_vs_fair=cluster_stats(sub["both"].values - sub["exp_fair"].values, sub["gid"].values)["p"],
            phi=phi_m,
            p_hit_given_j=float(sub["both"].mean() / pj_m) if pj_m > 0 else None,
            uncond_hit=float(sub["hi"].mean()),
        )
        # per-season folds vs fair
        folds = []
        for s, sg in sub.groupby("season"):
            folds.append(dict(fold=str(s), n=int(len(sg)),
                              excess_vs_q=float((sg["both"] - sg["exp_q"]).mean()),
                              excess_vs_fair=float((sg["both"] - sg["exp_fair"]).mean())))
        fs_basis[name]["folds"] = folds
    # add same-player vs fair as ledger variant (distinct test)
    mask_sp = (fs_pr["same_player"] & ~fs_pr["same_market"]).values
    if mask_sp.sum() > 0:
        sub = fs_pr[mask_sp]
        st = cluster_stats(sub["both"].values - sub["exp_fair"].values, sub["gid"].values)
        folds = []
        for s, sg in sub.groupby("season"):
            folds.append(dict(fold=str(s), n=int(len(sg)),
                              edge=float((sg["both"] - sg["exp_fair"]).mean()),
                              hit=float(sg["both"].mean()), price=float(sg["exp_fair"].mean())))
        ds = np.sign(st["mean"]) if st["mean"] is not None else 0
        signs = [np.sign(f["edge"]) for f in folds if f["n"] > 0]
        fs_same = int(sum(1 for s in signs if s == ds and s != 0))
        v = dict(variant_id="fs_main_same_player_vs_fair",
                 domain="fs_hist", sport="NHL",
                 label="FS NHL main lines: same-player diff-market pair both-hit vs product of de-vigged fair",
                 disc=dict(n=int(len(sub)), hit=float(sub["both"].mean()), price=float(sub["exp_fair"].mean()),
                           edge=float((sub["both"] - sub["exp_fair"]).mean()), p=st["p"], n_clusters=st["n_clusters"]),
                 hold=dict(n=0, hit=None, price=None, edge=None, p=1.0, n_clusters=0),
                 folds=folds, fold_stability=f"{fs_same}/{len(signs)}" if signs else "n/a", fold_same_sign=fs_same)
        fs_out.append(v)
        all_variants.append(v)

    # --- supporting Kalshi 85-95 ---
    sup = supporting_kalshi85()
    sup_out = []
    if sup[0] is not None:
        overall, pairs_out, kn85 = sup
        overall.update(variant_id="k85_marginal_band", domain="supporting_k85", sport="NHL",
                       label="Kalshi 85-95c NHL legs: marginal hit vs ask (supporting; no holdout)")
        sup_out.append(overall)
        all_variants.append(overall)
        for v in pairs_out:
            v = dict(v)
            v.update(domain="supporting_k85", sport="NHL")
            sup_out.append(v)
            all_variants.append(v)
    else:
        kn85 = None

    # --- Multiple testing across all variants ---
    pvals = [v["disc"].get("p", 1.0) if v["disc"].get("p") is not None else 1.0 for v in all_variants]
    m = len(all_variants)
    bh_pass, qvals = bh_adjust(pvals, q=0.10)
    bonf_thresh = 0.10 / m if m else 1.0
    for v, p, bp, qv in zip(all_variants, pvals, bh_pass, qvals):
        v["disc"]["bh_pass"] = bool(bp)
        v["disc"]["q_bh"] = float(qv)
        v["disc"]["bonferroni_pass"] = bool(p <= bonf_thresh)
        v["disc"]["p_two_sided"] = float(p)
    # verdict
    for v in all_variants:
        dom = v["domain"]
        r = v["disc"].get("bh_pass", False)
        disc = v["disc"]; hold = v["hold"]
        n_d = disc.get("n", 0) or 0
        n_h = hold.get("n", 0) or 0
        fst = v.get("fold_stability", "n/a")
        nfolds = len([f for f in v.get("folds", []) if f.get("n", 0) > 0])
        if dom in ("fs_hist",):
            if n_d < 30:
                v["verdict"] = "INCONCLUSIVE (small discovery n)"
            elif not r:
                v["verdict"] = "NOT CONFIRMED (BH fail)"
            elif v.get("fold_same_sign", 0) < nfolds or nfolds == 0:
                v["verdict"] = "NOT CONFIRMED (fails fold replication)"
            else:
                v["verdict"] = "CONFIRMED (3-season replication; no holdout in FS extract)"
        elif dom == "supporting_k85":
            if n_d < 30:
                v["verdict"] = "INCONCLUSIVE (small n)"
            elif not r:
                v["verdict"] = "NOT CONFIRMED (BH fail)"
            elif v.get("fold_same_sign", 0) < nfolds or nfolds == 0:
                v["verdict"] = "NOT CONFIRMED (fails fold replication)"
            else:
                v["verdict"] = "INCONCLUSIVE (no holdout in supporting extract)"
        else:
            if n_d < 30:
                v["verdict"] = "INCONCLUSIVE (small discovery n)"
            elif not r:
                v["verdict"] = "NOT CONFIRMED (BH fail)"
            elif v.get("fold_same_sign", 0) < nfolds or nfolds == 0:
                v["verdict"] = "NOT CONFIRMED (fails fold replication)"
            elif n_h < 20:
                v["verdict"] = "INCONCLUSIVE (holdout n<20)"
            else:
                same_sign = (np.sign(hold.get("edge", 0) or 0) == np.sign(disc.get("edge", 0) or 0)) and disc.get("edge") not in (None, 0)
                if same_sign:
                    v["verdict"] = "CONFIRMED"
                else:
                    v["verdict"] = "NOT CONFIRMED (holdout sign flip)"

    # domain counts
    variant_counts = dict(
        real_leg=sum(1 for v in all_variants if v["domain"] == "real_leg"),
        real_pair=sum(1 for v in all_variants if v["domain"] == "real_pair"),
        real_ticket=sum(1 for v in all_variants if v["domain"] == "real_ticket"),
        fs_hist=sum(1 for v in all_variants if v["domain"] == "fs_hist"),
        supporting_k85=sum(1 for v in all_variants if v["domain"] == "supporting_k85"),
    )

    # pair correlation diagnostics table (discovery, band and all)
    pair_diag = []
    for vid, label, mask in pair_rules(pairs):
        mask = pd.Series(np.asarray(mask, bool), index=pairs.index)
        for split_name, sub in [("discovery", pairs[~pairs["is_holdout"]]), ("holdout", pairs[pairs["is_holdout"]])]:
            mm = mask[~pairs["is_holdout"]].values if split_name == "discovery" else mask[pairs["is_holdout"]].values
            n = int(mm.sum())
            if n == 0:
                continue
            hit = float(sub.loc[mm, "hit_both"].mean())
            price = float(sub.loc[mm, "price_prod"].mean())
            hi = sub.loc[mm, "hi"].values.astype(float)
            hj = sub.loc[mm, "hj"].values.astype(float)
            pi, pj = float(hi.mean()), float(hj.mean())
            denom = math.sqrt(max(pi * (1 - pi) * pj * (1 - pj), 1e-12))
            pair_diag.append(dict(
                split=split_name, variant_id=vid, label=label, n=n,
                both_hit=hit, price_prod=price, edge=hit - price,
                phi=float((hit - pi * pj) / denom),
                p_hit_given_j=float(hit / pj) if pj > 0 else None,
                p_hit_i=pi, p_hit_j=pj,
                mean_price_i=float(sub.loc[mm, "pi"].mean()),
                mean_price_j=float(sub.loc[mm, "pj"].mean()),
            ))

    summary = dict(
        lane="GB200-012_nhl_D_correlation",
        sport="NHL",
        generated_utc=pd.Timestamp.utcnow().isoformat(),
        smoke=SMOKE,
        decision_rule=dict(
            holdout_start=HOLD_DATE,
            band="0.80 <= price <= 0.95",
            bh_q=0.10,
            cluster_unit_real="placed_date",
            cluster_unit_fs="gid",
            folds="3 discovery date folds (by leg count) for real/ticket; 3 seasons for FS; 3 date folds for supporting",
            verdict_rule="CONFIRMED = BH pass + 3/3 same-sign folds + holdout n>=20 + same-sign holdout edge; NOT CONFIRMED = BH fail/fold fail/holdout sign flip; INCONCLUSIVE = small n; FS confirmed only on 3-season replication (no holdout in extract)",
        ),
        variant_count=m,
        bonferroni_threshold=bonf_thresh,
        variant_counts=variant_counts,
        real_meta=dict(
            n_legs=int(len(d)),
            discovery_legs=int((~d["is_holdout"]).sum()),
            holdout_legs=int(d["is_holdout"].sum()),
            n_tickets=int(d["ticket"].nunique()),
            discovery_tickets=int(d.loc[~d["is_holdout"], "ticket"].nunique()),
            holdout_tickets=int(d.loc[d["is_holdout"], "ticket"].nunique()),
            all_nhl_tickets=int(d.loc[d["all_nhl_ticket"], "ticket"].nunique()),
            discovery_dates=int(disc_dates.shape[0]),
            discovery_date_min=str(disc_dates.index.min()),
            discovery_date_max=str(disc_dates.index.max()),
            holdout_dates=sorted(d.loc[d["is_holdout"], "placed_date"].unique().tolist()),
            n_pairs=int(len(pairs)),
            discovery_pairs=int((~pairs["is_holdout"]).sum()) if len(pairs) else 0,
            holdout_pairs=int(pairs["is_holdout"].sum()) if len(pairs) else 0,
            discovery_band_legs=int((d.loc[~d["is_holdout"], "band"]).sum()),
            holdout_band_legs=int((d.loc[d["is_holdout"], "band"]).sum()),
            holdout_band_hit=float(d.loc[d["is_holdout"] & d["band"], "hit"].mean()) if (d["is_holdout"] & d["band"]).any() else None,
            holdout_band_price=float(d.loc[d["is_holdout"] & d["band"], "price"].mean()) if (d["is_holdout"] & d["band"]).any() else None,
            discovery_band_hit=float(d.loc[(~d["is_holdout"]) & d["band"], "hit"].mean()),
            discovery_band_price=float(d.loc[(~d["is_holdout"]) & d["band"], "price"].mean()),
        ),
        fs_meta=dict(
            n_legs_yes=int(len(fs)),
            n_main_legs=int(len(main_fs)),
            n_games=int(main_fs["gid"].nunique()),
            seasons=sorted(main_fs["season"].unique().tolist()),
            markets=sorted(main_fs["market"].unique().tolist()),
            main_hit=float(main_fs["hit"].mean()),
            main_ask=float(main_fs["ask"].mean()),
            main_fair=float(main_fs["fair"].mean()),
            main_pairs=int(len(fs_pr)),
            main_band_80_95_count=int(fs_pr.shape[0] and main_fs["fair"].between(0.80, 0.95).sum()),
            main_fair_max=float(main_fs["fair"].max()),
            price_source=sorted(main_fs["price_source"].dropna().unique().tolist()),
            note="fs_parlay_legs NHL is book_contract (real-vig) points + shots_on_goal; no 80-95 band rows and no 2026-12-28+ holdout.",
        ),
        fs_basis=fs_basis,
        ticket_summary=tix,
        pair_diag=pair_diag,
        supporting_meta=dict(
            n_legs=int(len(kn85)) if kn85 is not None else 0,
            dates=[str(kn85["date"].min()), str(kn85["date"].max())] if kn85 is not None and len(kn85) else None,
            n_dates=int(kn85["date"].nunique()) if kn85 is not None else 0,
            leg_types=(kn85["leg_type"].value_counts().to_dict() if kn85 is not None else {}),
            stat_families=(kn85["stat_family"].value_counts().to_dict() if kn85 is not None else {}),
        ),
        variants=all_variants,
    )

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

    summary = conv(summary)
    (OUT_DIR / "d_corr_result.json").write_text(json.dumps(summary, indent=1))
    with open(OUT_DIR / "d_corr_ledger.jsonl", "w") as f:
        for v in all_variants:
            f.write(json.dumps(conv(v)) + "\n")

    # compact console summary
    print("META", json.dumps(conv(summary["real_meta"])))
    print("FS_META", json.dumps(conv(summary["fs_meta"])))
    print("SUP_META", json.dumps(conv(summary["supporting_meta"])))
    print("VARIANT COUNTS", json.dumps(conv(variant_counts)), "TOTAL", m, "BONF", bonf_thresh)
    print("\n=== VARIANTS ===")
    for v in all_variants:
        disc = v["disc"]; hold = v["hold"]
        de = disc.get("edge"); he = hold.get("edge")
        print(f"{str(v.get('variant_id')):44s} {v['domain']:13s} dn={str(disc.get('n')):>6} dhit={disc.get('hit') if disc.get('hit') is None else round(disc['hit'],4)} "
              f"dedge={de if de is None else round(de,4)} p={disc.get('p',1.0):.2e} bh={disc.get('bh_pass')} fold={v.get('fold_stability')} "
              f"hn={str(hold.get('n')):>4} hhit={hold.get('hit') if hold.get('hit') is None else round(hold['hit'],4)} "
              f"hedge={he if he is None else round(he,4)} | {v['verdict']}")
    print("\n=== PAIR DIAG ===")
    for r in pair_diag:
        print(r)
    print("\nDONE")


if __name__ == "__main__":
    main()
