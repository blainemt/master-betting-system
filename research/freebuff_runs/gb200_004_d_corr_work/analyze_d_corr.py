#!/usr/bin/env python3
"""GB200-004 D_correlation — NBA same-game / same-player combo correlation vs independence.

Runs on Agent37 sandbox (reads AGENT37_INPUT_DIR, writes AGENT37_OUTPUT_DIR).
Research only. No bets, no database access. Read-only analysis of derived parquet extracts.
"""
import os, sys, json, math
from pathlib import Path
import numpy as np
import pandas as pd

IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
OUT_DIR.mkdir(parents=True, exist_ok=True)
SMOKE = "--smoke" in sys.argv

HOLD_DATE = "2026-12-28"
PRICE_LO, PRICE_HI = 0.80, 0.95

def norm_p(t):
    if not np.isfinite(t):
        return 1.0
    return float(math.erfc(abs(t) / math.sqrt(2.0)))

def cluster_stats(values, clusters):
    """One-sample cluster-robust test of mean(values)=0. Returns dict."""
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
    return dict(n=n, mean=mean, se=se, t=float(t), p=float(p), n_clusters=int(G))

def cluster_stats_sum(n, total, clusters, group_sums, group_ns):
    """Cluster test from pre-aggregated per-group sums/counts."""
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
    """Benjamini-Hochberg. Returns list of bool pass and adjusted q-values."""
    m = len(pvals)
    if m == 0:
        return [], []
    p = np.asarray(pvals, float)
    order = np.argsort(p)
    ranked = p[order]
    thresh = q * (np.arange(1, m + 1) / m)
    passed = ranked <= thresh
    # largest rank satisfying
    kmax = 0
    for i in range(m):
        if passed[i]:
            kmax = i + 1
    reject = np.zeros(m, dtype=bool)
    if kmax > 0:
        reject[order[:kmax]] = True
    # adjusted q (BH)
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
# Load real Kalshi legs
# ---------------------------------------------------------------------------
def load_real():
    path = IN_DIR / "real_distinct_legs.parquet"
    d = pd.read_parquet(path)
    if SMOKE:
        d = d.sample(frac=0.25, random_state=1)
    d = d[d["sport"] == "nba"].copy()
    d["placed_date"] = d["placed_date"].astype(str)
    d["is_holdout"] = (d["is_holdout"].astype(int) == 1)
    # all-NBA ticket flag
    all_sports = pd.read_parquet(path, columns=["ticket", "sport"])
    tix_sports = all_sports.groupby("ticket")["sport"].nunique()
    all_nba_tix = set(tix_sports[tix_sports == 1].index)
    d["all_nba_ticket"] = d["ticket"].isin(all_nba_tix)
    # dedupe exact duplicate legs within ticket
    d = d.drop_duplicates(["ticket", "market_ticker"]).reset_index(drop=True)
    # derived group counts (NBA legs only within each ticket)
    g_tix = d.groupby("ticket")["market_ticker"].transform("size")
    d["tix_n_nba"] = g_tix
    d["n_games_nba"] = d.groupby("ticket")["game_key"].transform("nunique")
    d["same_game_n"] = d.groupby(["ticket", "game_key"])["market_ticker"].transform("size")
    d["same_player_n"] = d.groupby(["ticket", "player", "game_key"])["market_ticker"].transform("size")
    d["same_player_mtype_n"] = d.groupby(["ticket", "player", "game_key", "mtype"])["market_ticker"].transform("size")
    d["same_mtype_game_n"] = d.groupby(["ticket", "game_key", "mtype"])["market_ticker"].transform("size")
    d["same_team_game_n"] = d.groupby(["ticket", "game_key", "subject_team"])["market_ticker"].transform("size")
    # distinct teams in game within ticket (opponent partner)
    game_teams = d.groupby(["ticket", "game_key"])["subject_team"].nunique()
    d["game_teams_n"] = d.set_index(["ticket", "game_key"]).index.map(game_teams).values
    d["has_same_game_partner"] = d["same_game_n"] > 1
    d["has_same_player_partner"] = (d["same_player_n"] > 1) & d["player"].notna()
    d["has_same_player_diff_mtype"] = d["has_same_player_partner"] & (d["same_player_n"] > d["same_player_mtype_n"])
    d["has_same_mtype_partner"] = d["same_mtype_game_n"] > 1
    d["has_same_team_partner"] = (d["same_team_game_n"] > 1) & d["subject_team"].notna()
    d["has_opp_team_partner"] = (d["game_teams_n"] >= 2) & (d["same_game_n"] > 1)
    d["single_game_ticket"] = d["n_games_nba"] == 1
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
    return d

# ---------------------------------------------------------------------------
# Real leg-level candidate rules
# ---------------------------------------------------------------------------
def leg_rules(d):
    b = d["band"]
    rules = [
        ("leg_price_80_85", "NBA leg price 80-85c", d["band_80_85"]),
        ("leg_price_85_90", "NBA leg price 85-90c", d["band_85_90"]),
        ("leg_price_90_95", "NBA leg price 90-95c", d["band_90_95"]),
        ("leg_price_80_95", "NBA leg price 80-95c (band)", b),
        ("leg_band_same_game_partner", "80-95c leg with same-game partner in ticket", b & d["has_same_game_partner"]),
        ("leg_band_no_same_game_partner", "80-95c leg with NO same-game partner in ticket", b & ~d["has_same_game_partner"]),
        ("leg_band_single_game_ticket", "80-95c leg in single-game NBA ticket", b & d["single_game_ticket"]),
        ("leg_band_multi_game_ticket", "80-95c leg in multi-game NBA ticket", b & ~d["single_game_ticket"]),
        ("leg_band_same_player_partner", "80-95c leg with same-player partner in ticket", b & d["has_same_player_partner"]),
        ("leg_band_no_same_player_partner", "80-95c leg with NO same-player partner", b & ~d["has_same_player_partner"]),
        ("leg_band_same_player_diff_mtype", "80-95c leg with same-player diff-market partner", b & d["has_same_player_diff_mtype"]),
        ("leg_band_same_mtype_partner", "80-95c leg with same-mtype same-game partner", b & d["has_same_mtype_partner"]),
        ("leg_band_same_team_partner", "80-95c leg with teammate partner in same game", b & d["has_same_team_partner"]),
        ("leg_band_opp_team_partner", "80-95c leg with opponent-team partner in same game", b & d["has_opp_team_partner"]),
        ("leg_band_tixsize_2_4", "80-95c leg, ticket size 2-4 NBA legs", b & d["tix_n_nba"].between(2, 4)),
        ("leg_band_tixsize_5_14", "80-95c leg, ticket size 5-14 NBA legs", b & d["tix_n_nba"].between(5, 14)),
        ("leg_band_tixsize_15plus", "80-95c leg, ticket size 15+ NBA legs", b & (d["tix_n_nba"] >= 15)),
        ("leg_band_all_ticket_legs_80_95", "80-95c leg, all NBA legs in ticket 80-95c", b & d["all_ticket_legs_80_95"]),
        ("leg_band_all_nba_ticket", "80-95c leg in all-NBA ticket", b & d["all_nba_ticket"]),
        ("leg_all_same_game_partner", "any-price NBA leg with same-game partner", d["has_same_game_partner"]),
        ("leg_all_same_player_partner", "any-price NBA leg with same-player partner", d["has_same_player_partner"]),
        ("leg_all_single_game_ticket", "any-price NBA leg in single-game NBA ticket", d["single_game_ticket"]),
        ("leg_band_prot", "80-95c leg, PROT leg", b & d["prot_b"]),
        ("leg_band_live", "80-95c leg, LIVE (placed after start)", b & d["live_b"]),
        ("leg_95plus_same_game_partner", "95c+ leg with same-game partner", d["price_95plus"] & d["has_same_game_partner"]),
    ]
    return rules

def split_folds(disc_dates, n=3):
    """Split sorted discovery dates into n folds by leg count quantile."""
    counts = disc_dates.value_counts().sort_index()
    total = counts.sum()
    folds = {}
    cum = 0
    for date, cnt in counts.items():
        idx = min(n - 1, int((cum + cnt / 2.0) / total * n)) if total > 0 else 0
        folds[date] = idx
        cum += cnt
    return folds

def eval_rule_mask(d, mask, folds_map=None):
    """Return discovery + holdout summary for a boolean mask over rows."""
    disc = d[~d["is_holdout"]]
    hold = d[d["is_holdout"]]
    # mask serialized as full-length boolean aligned to d
    m = pd.Series(np.asarray(mask, dtype=bool), index=d.index)
    dm = m[~d["is_holdout"]].values
    hm = m[d["is_holdout"]].values
    out = {}
    def summ(sub, mm, cluster_col="placed_date"):
        n = int(mm.sum())
        if n == 0:
            return dict(n=0, hit=None, price=None, edge=None, p=1.0, n_clusters=0)
        hit = float(sub.loc[mm, "hit"].mean())
        price = float(sub.loc[mm, "price"].mean())
        edge = hit - price
        st = cluster_stats(edge_arr(sub.loc[mm, "hit"].values, sub.loc[mm, "price"].values),
                           sub.loc[mm, cluster_col].values)
        return dict(n=n, hit=hit, price=price, edge=edge, p=st["p"], n_clusters=st["n_clusters"])
    out["disc"] = summ(disc, dm)
    out["hold"] = summ(hold, hm)
    # folds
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
    if fold_stats:
        signs = [np.sign(f["edge"]) for f in fold_stats if f["n"] > 0 and f["edge"] is not None]
        ds = np.sign(out["disc"]["edge"]) if out["disc"]["edge"] is not None else 0
        out["fold_same_sign"] = int(sum(1 for s in signs if s == ds and s != 0))
        out["fold_stability"] = f"{out['fold_same_sign']}/{len(signs)}"
    else:
        out["fold_same_sign"] = 0
        out["fold_stability"] = "n/a"
    return out

def edge_arr(hit, price):
    return np.asarray(hit, float) - np.asarray(price, float)

# ---------------------------------------------------------------------------
# Real pair-level analysis (within-ticket NBA leg pairs)
# ---------------------------------------------------------------------------
def build_pairs(d):
    rows = []
    for ticket, g in d.groupby("ticket", sort=False):
        n = len(g)
        if n < 2:
            continue
        idx_i, idx_j = np.triu_indices(n, k=1)
        gi = g.iloc[idx_i]
        gj = g.iloc[idx_j]
        df = pd.DataFrame({
            "ticket": ticket,
            "placed_date": gi["placed_date"].values,
            "is_holdout": (gi["is_holdout"].values | gj["is_holdout"].values),
            "hit_both": gi["hit"].values * gj["hit"].values,
            "price_prod": gi["price"].values * gj["price"].values,
            "same_game": (gi["game_key"].values == gj["game_key"].values),
            "same_player": (gi["player"].values == gj["player"].values) & pd.notna(gi["player"].values) & pd.notna(gj["player"].values),
            "same_mtype": (gi["mtype"].values == gj["mtype"].values),
            "same_team": (gi["subject_team"].values == gj["subject_team"].values) & pd.notna(gi["subject_team"].values) & pd.notna(gj["subject_team"].values),
            "opp_team": (gi["game_key"].values == gj["game_key"].values) & pd.notna(gi["subject_team"].values) & pd.notna(gj["subject_team"].values) & (gi["subject_team"].values != gj["subject_team"].values),
            "both_band": (gi["band"].values & gj["band"].values),
            "both_90_95": (gi["band_90_95"].values & gj["band_90_95"].values),
            "both_80_90": ((gi["price"].values >= 0.80) & (gi["price"].values < 0.90) & (gj["price"].values >= 0.80) & (gj["price"].values < 0.90)),
            "pi": gi["price"].values,
            "pj": gj["price"].values,
            "hi": gi["hit"].values,
            "hj": gj["hit"].values,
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
        ("pair_all", "All within-ticket NBA leg pairs", pd.Series(True, index=p.index)),
        ("pair_same_game_diff_player", "Same-game, different-player pair", p["same_game_diff_player"]),
        ("pair_same_game_diff_player_band", "Same-game, diff-player pair, both 80-95c", p["same_game_diff_player"] & p["both_band"]),
        ("pair_same_game_same_mtype_band", "Same-game, diff-player, same-market pair, both 80-95c", p["same_game_same_mtype"] & p["both_band"]),
        ("pair_same_game_same_team_band", "Same-game, teammate pair, both 80-95c", p["same_game_same_team"] & p["both_band"]),
        ("pair_same_game_opp_team_band", "Same-game, opponent pair, both 80-95c", p["same_game_opp_team"] & p["both_band"]),
        ("pair_same_player", "Same-player pair (same game, same ticket)", p["same_player"]),
        ("pair_same_player_band", "Same-player pair, both 80-95c", p["same_player"] & p["both_band"]),
        ("pair_same_player_diff_mtype_band", "Same-player diff-market pair, both 80-95c", p["same_player_diff_mtype"] & p["both_band"]),
        ("pair_same_player_same_mtype_band", "Same-player same-market pair (multi-line), both 80-95c", p["same_player"] & p["same_mtype"] & p["both_band"]),
        ("pair_cross_game", "Cross-game pair, both 80-95c (baseline)", p["cross_game"] & p["both_band"]),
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
        st = cluster_stats(edge_arr(sub.loc[mm, "hit_both"].values, sub.loc[mm, "price_prod"].values),
                           sub.loc[mm, "placed_date"].values)
        # conditional / phi pooled descriptive
        hi = sub.loc[mm, "hi"].values
        hj = sub.loc[mm, "hj"].values
        pi, pj = float(hi.mean()), float(hj.mean())
        p11 = hit
        denom = math.sqrt(max(pi * (1 - pi) * pj * (1 - pj), 1e-12))
        phi = (p11 - pi * pj) / denom
        cond_i_given_j = p11 / pj if pj > 0 else None
        cond_j_given_i = p11 / pi if pi > 0 else None
        return dict(n=n, hit=hit, price=price, edge=edge, p=st["p"], n_clusters=st["n_clusters"],
                    pi=pi, pj=pj, phi=phi, cond_i_given_j=cond_i_given_j, cond_j_given_i=cond_j_given_i)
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
    if fold_stats:
        signs = [np.sign(f["edge"]) for f in fold_stats if f["n"] > 0 and f["edge"] is not None]
        ds = np.sign(out["disc"]["edge"]) if out["disc"]["edge"] is not None else 0
        out["fold_same_sign"] = int(sum(1 for s in signs if s == ds and s != 0))
        out["fold_stability"] = f"{out['fold_same_sign']}/{len(signs)}"
    else:
        out["fold_same_sign"] = 0
        out["fold_stability"] = "n/a"
    return out

# ---------------------------------------------------------------------------
# Ticket-level independence check (all-NBA tickets)
# ---------------------------------------------------------------------------
def ticket_summary(d):
    t = d[d["all_nba_ticket"]].copy()
    g = t.groupby("ticket").agg(
        placed_date=("placed_date", "first"),
        is_holdout=("is_holdout", "first"),
        n_legs=("market_ticker", "size"),
        n_games=("game_key", "nunique"),
        all_hit=("hit", "min"),
        prod_price=("price", "prod"),
        has_same_player=("has_same_player_partner", "any"),
        min_price=("price", "min"),
        max_price=("price", "max"),
    ).reset_index()
    g = g[g["n_legs"] >= 2].copy()
    g["single_game"] = g["n_games"] == 1
    g["all_band"] = (g["min_price"] >= PRICE_LO) & (g["max_price"] <= PRICE_HI)
    def summarize(sub, label):
        if len(sub) == 0:
            return dict(label=label, n_tickets=0)
        return dict(
            label=label, n_tickets=int(len(sub)),
            n_legs_mean=float(sub["n_legs"].mean()),
            observed_winners=int(sub["all_hit"].sum()),
            observed_all_hit_rate=float(sub["all_hit"].mean()),
            expected_winners_independence=float(sub["prod_price"].sum()),
            expected_all_hit_rate_independence=float(sub["prod_price"].mean()),
            ratio_rate=(float(sub["all_hit"].mean() / sub["prod_price"].mean()) if sub["prod_price"].mean() > 0 else None),
        )
    out = []
    for split_name, sub0 in [("discovery", g[~g["is_holdout"]]), ("holdout", g[g["is_holdout"]])]:
        out.append(summarize(sub0, f"{split_name}_all"))
        out.append(summarize(sub0[sub0["single_game"]], f"{split_name}_single_game"))
        out.append(summarize(sub0[~sub0["single_game"]], f"{split_name}_multi_game"))
        out.append(summarize(sub0[sub0["has_same_player"]], f"{split_name}_has_same_player"))
        out.append(summarize(sub0[~sub0["has_same_player"]], f"{split_name}_no_same_player"))
        out.append(summarize(sub0[sub0["all_band"]], f"{split_name}_all_legs_80_95"))
        out.append(summarize(sub0[sub0["n_legs"] <= 4], f"{split_name}_size_2_4"))
        out.append(summarize(sub0[(sub0["n_legs"] >= 5) & (sub0["n_legs"] <= 14)], f"{split_name}_size_5_14"))
        out.append(summarize(sub0[sub0["n_legs"] >= 15], f"{split_name}_size_15plus"))
    return out

# ---------------------------------------------------------------------------
# Historical fs_parlay_legs NBA correlation (3 seasons)
# ---------------------------------------------------------------------------
def load_fs():
    cols = ["sport", "season", "date", "gid", "player_key", "market", "side",
            "line", "alt_dist", "ask", "fair", "hit", "price_source"]
    import pyarrow.parquet as pq
    df = pq.read_table(IN_DIR / "fs_parlay_legs.parquet", columns=cols,
                       filters=[("sport", "=", "NBA"), ("side", "=", "YES")]).to_pandas()
    if SMOKE:
        df = df.sample(frac=0.10, random_state=1)
    df["hit"] = df["hit"].astype(float)
    return df

def fs_game_pair_test(legs, q_map, value_col="hit", cluster_col="gid", fold_col="season"):
    """Same-game different-player pair test using per-game sum formulas.
    legs: one row per (gid, player_key, market) with columns gid, player_key, hit, q, season.
    """
    per_game_sum = []
    per_game_n = []
    per_game_gid = []
    per_game_fold = []
    # same-market subgroup as well
    same_mkt_sum, same_mkt_n = [], []
    all_obs = 0.0
    all_exp = 0.0
    all_n = 0
    same_mkt_obs = 0.0
    same_mkt_exp = 0.0
    same_mkt_tot = 0
    # conditional accumulators (ordered distinct pairs)
    sum_h = 0.0
    sum_h2 = 0.0
    sum_q = 0.0
    sum_q2 = 0.0
    for gid, g in legs.groupby("gid", sort=False):
        h = g["hit"].values.astype(float)
        q = g["q"].values.astype(float)
        k = len(g)
        if k >= 2:
            # unordered pairs i<j
            obs = (h.sum() ** 2 - (h ** 2).sum()) / 2.0
            exp = (q.sum() ** 2 - (q ** 2).sum()) / 2.0
            n = k * (k - 1) / 2.0
            per_game_sum.append(obs - exp)
            per_game_n.append(n)
            per_game_gid.append(gid)
            per_game_fold.append(g["season"].iloc[0])
            all_obs += obs
            all_exp += exp
            all_n += int(n)
            sum_h += h.sum()
            sum_h2 += (h ** 2).sum()
            sum_q += q.sum()
            sum_q2 += (q ** 2).sum()
        # same market pairs
        for mkt, gm in g.groupby("market"):
            hm = gm["hit"].values.astype(float)
            qm = gm["q"].values.astype(float)
            km = len(gm)
            if km >= 2:
                obs = (hm.sum() ** 2 - (hm ** 2).sum()) / 2.0
                exp = (qm.sum() ** 2 - (qm ** 2).sum()) / 2.0
                n = km * (km - 1) / 2.0
                same_mkt_sum.append(obs - exp)
                same_mkt_n.append(n)
                same_mkt_obs += obs
                same_mkt_exp += exp
                same_mkt_tot += int(n)
    res_all = cluster_stats_sum(all_n, all_obs - all_exp,
                                np.asarray(per_game_gid), np.asarray(per_game_sum), np.asarray(per_game_n))
    res_sm = cluster_stats_sum(same_mkt_tot, same_mkt_obs - same_mkt_exp,
                               np.asarray(per_game_gid), np.asarray(same_mkt_sum), np.asarray(same_mkt_n))
    res_sm = dict(res_sm)
    res_sm["observed_both_rate"] = (same_mkt_obs / same_mkt_tot if same_mkt_tot > 0 else None)
    res_sm["expected_indep_rate"] = (same_mkt_exp / same_mkt_tot if same_mkt_tot > 0 else None)
    # conditional probability P(j hit | i hit) over ordered pairs i!=j
    cond = None
    if all_n > 0:
        ordered_both = 2.0 * all_obs
        ordered_i = 0.0
        # recompute ordered denominator sum_{i!=j} h_i = (k-1)*sum h per game
        for gid, g in legs.groupby("gid", sort=False):
            k = len(g)
            if k >= 2:
                ordered_i += (k - 1) * g["hit"].sum()
        uncond = float(legs["hit"].mean())
        cond = dict(p11_unordered=all_obs / all_n,
                    exp_indep=all_exp / all_n,
                    excess=(all_obs - all_exp) / all_n,
                    cond_prob=(ordered_both / ordered_i if ordered_i > 0 else None),
                    uncond_prob=uncond)
    # season folds
    folds = []
    pg = pd.DataFrame({"sum": per_game_sum, "n": per_game_n, "season": per_game_fold})
    for season, sub in pg.groupby("season"):
        folds.append(dict(fold=season, n=int(sub["n"].sum()),
                          edge=float(sub["sum"].sum() / sub["n"].sum()) if sub["n"].sum() > 0 else None))
    return dict(all=res_all, same_market=res_sm, conditional=cond, folds=folds,
                observed_both_rate=(all_obs / all_n if all_n > 0 else None),
                expected_indep_rate=(all_exp / all_n if all_n > 0 else None))

def fs_player_pair_test(legs):
    """Same-player different-market pair test (game x player groups)."""
    pairs = []
    for (gid, pk), g in legs.groupby(["gid", "player_key"], sort=False):
        k = len(g)
        if k < 2:
            continue
        h = g["hit"].values.astype(float)
        q = g["q"].values.astype(float)
        ii, jj = np.triu_indices(k, k=1)
        obs = h[ii] * h[jj]
        exp = q[ii] * q[jj]
        pairs.append(pd.DataFrame({"gid": gid, "season": g["season"].iloc[0],
                                   "excess": obs - exp, "both": obs, "exp": exp,
                                   "same_mtype": g["market"].values[ii] == g["market"].values[jj]}))
    if not pairs:
        return dict(all=dict(n=0, mean=None, p=1.0), folds=[])
    pr = pd.concat(pairs, ignore_index=True)
    res_all = cluster_stats(pr["excess"].values, pr["gid"].values)
    folds = []
    for season, sub in pr.groupby("season"):
        folds.append(dict(fold=season, n=int(len(sub)), edge=float(sub["excess"].mean())))
    out = dict(all=res_all, folds=folds,
               observed_both_rate=float(pr["both"].mean()),
               expected_indep_rate=float(pr["exp"].mean()))
    # per market-pair matrix maybe compact
    return out

def fs_cross_game_baseline(legs, n_sample=200000):
    rng = np.random.default_rng(42)
    arr = legs[["gid", "hit", "q"]].values
    n = len(arr)
    if n < 10:
        return dict(n=0, mean=None, p=1.0)
    m = min(n_sample, n * 5)
    i = rng.integers(0, n, size=m)
    j = rng.integers(0, n, size=m)
    keep = arr[i, 0] != arr[j, 0]
    i, j = i[keep], j[keep]
    obs = arr[i, 1].astype(float) * arr[j, 1].astype(float)
    exp = arr[i, 2].astype(float) * arr[j, 2].astype(float)
    diff = obs - exp
    st = cluster_stats(diff, arr[i, 0])
    return dict(n=int(len(diff)), mean=float(diff.mean()), p=st["p"], observed_both_rate=float(obs.mean()),
                expected_indep_rate=float(exp.mean()))

def run_fs_analysis(fs):
    results = {}
    # ---- Primary main lines: consensus_main, alt_dist==0 (real-vig, only consensus asks) ----
    main = fs[(fs["alt_dist"] == 0) & (fs["price_source"] == "consensus_main")].copy()
    q_main = main.groupby(["season", "market"])["hit"].mean().rename("q")
    main = main.join(q_main, on=["season", "market"])
    results["main_meta"] = dict(n_legs=int(len(main)), n_games=int(main["gid"].nunique()),
                                n_player_games=int(main.groupby(["gid", "player_key"]).ngroups),
                                seasons=sorted(main["season"].unique().tolist()),
                                hit_mean=float(main["hit"].mean()))
    results["main_same_game_diff_player"] = fs_game_pair_test(main, None)
    results["main_same_player"] = fs_player_pair_test(main)
    results["main_cross_game_baseline"] = fs_cross_game_baseline(main)

    # ---- Band 80-95 alt lines: outcome-only correlation, synthetic asks flagged ----
    band = fs[(fs["price_source"] == "translated_main_fair") & (fs["ask"] >= PRICE_LO) & (fs["ask"] <= PRICE_HI)].copy()
    band["ask_dist"] = (band["ask"] - 0.875).abs()
    band = band.sort_values(["gid", "player_key", "market", "ask_dist"]).drop_duplicates(
        ["gid", "player_key", "market"], keep="first")
    q_band = band.groupby(["season", "market"])["hit"].mean().rename("q")
    band = band.join(q_band, on=["season", "market"])
    results["band_meta"] = dict(n_legs=int(len(band)), n_games=int(band["gid"].nunique()),
                                n_player_games=int(band.groupby(["gid", "player_key"]).ngroups),
                                seasons=sorted(band["season"].unique().tolist()),
                                hit_mean=float(band["hit"].mean()),
                                ask_mean=float(band["ask"].mean()),
                                note="translated_main_fair synthetic asks; outcome-only correlation, no ROI/EDGE claim")
    results["band_same_game_diff_player"] = fs_game_pair_test(band, None)
    results["band_same_player"] = fs_player_pair_test(band)
    results["band_cross_game_baseline"] = fs_cross_game_baseline(band)
    return results

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    print("Input dir:", IN_DIR, "Output dir:", OUT_DIR, "SMOKE:", SMOKE, flush=True)
    d = load_real()
    print("Real NBA legs:", len(d), "holdout:", int(d["is_holdout"].sum()), flush=True)

    # folds on discovery dates
    disc_dates = d.loc[~d["is_holdout"], "placed_date"]
    folds_map = split_folds(disc_dates, 3)

    # ---- leg rules ----
    leg_rules_list = leg_rules(d)
    leg_out = []
    for key, desc, mask in leg_rules_list:
        e = eval_rule_mask(d, mask.values, folds_map)
        leg_out.append(dict(variant_id=key, domain="real_leg", rule=desc, **e))
    print("Leg rules:", len(leg_out), flush=True)

    # ---- pair rules ----
    pairs = build_pairs(d)
    print("Real pairs:", len(pairs), flush=True)
    pair_rules_list = pair_rules(pairs)
    pair_out = []
    if len(pairs) > 0:
        pfolds = split_folds(pairs.loc[~pairs["is_holdout"], "placed_date"], 3)
        for key, desc, mask in pair_rules_list:
            e = eval_pair_rule(pairs, mask.values, pfolds)
            pair_out.append(dict(variant_id=key, domain="real_pair", rule=desc, **e))
    print("Pair rules:", len(pair_out), flush=True)

    # ---- ticket summary ----
    tix = ticket_summary(d)

    # ---- historical fs ----
    fs = load_fs()
    print("FS NBA YES rows:", len(fs), flush=True)
    fs_res = run_fs_analysis(fs)

    # ---- flatten historical tests to ledger variants ----
    hist_out = []
    def add_hist(vid, rule, res, meta_note=None):
        st = res["all"] if "all" in res else res
        folds = res.get("folds", [])
        signs = [np.sign(f["edge"]) for f in folds if f.get("edge") is not None and f.get("n", 0) > 0]
        s0 = np.sign(st["mean"]) if st.get("mean") is not None else 0
        same = sum(1 for s in signs if s == s0 and s != 0)
        hist_out.append(dict(variant_id=vid, domain="fs_hist", rule=rule,
                             disc=dict(n=st.get("n", 0), hit=res.get("observed_both_rate"),
                                       price=res.get("expected_indep_rate"),
                                       edge=st.get("mean"), p=st.get("p", 1.0),
                                       n_clusters=st.get("n_clusters")),
                             hold=dict(n=0, hit=None, price=None, edge=None),
                             folds=[dict(fold=f["fold"], n=f.get("n", 0), edge=f.get("edge")) for f in folds],
                             fold_same_sign=same,
                             fold_stability=(f"{same}/{len(signs)}" if signs else "n/a"),
                             note=meta_note))
    add_hist("fs_main_same_game_diff_player", "FS NBA primary main lines: same-game diff-player pair both-hit excess",
             fs_res["main_same_game_diff_player"])
    add_hist("fs_main_same_game_same_market", "FS NBA primary main lines: same-game same-market diff-player pair both-hit excess",
             {"all": fs_res["main_same_game_diff_player"]["same_market"],
              "folds": [],
              "observed_both_rate": fs_res["main_same_game_diff_player"]["same_market"].get("observed_both_rate"),
              "expected_indep_rate": fs_res["main_same_game_diff_player"]["same_market"].get("expected_indep_rate")},
             "same-market subgroup")
    # fix fold for same_market missing: use overall folds absent -> mark
    hist_out[-1]["folds"] = []
    hist_out[-1]["fold_stability"] = "n/a"
    add_hist("fs_main_same_player", "FS NBA primary main lines: same-player diff-market pair both-hit excess",
             {"all": fs_res["main_same_player"]["all"],
              "folds": fs_res["main_same_player"]["folds"],
              "observed_both_rate": fs_res["main_same_player"]["observed_both_rate"],
              "expected_indep_rate": fs_res["main_same_player"]["expected_indep_rate"]})
    add_hist("fs_main_cross_game_baseline", "FS NBA primary main lines: cross-game pair baseline",
             {"all": fs_res["main_cross_game_baseline"],
              "folds": [],
              "observed_both_rate": fs_res["main_cross_game_baseline"].get("observed_both_rate"),
              "expected_indep_rate": fs_res["main_cross_game_baseline"].get("expected_indep_rate")})
    add_hist("fs_band_same_game_diff_player", "FS NBA 80-95 band alt lines (synthetic ask, outcome-only): same-game diff-player pair excess",
             fs_res["band_same_game_diff_player"],
             "translated_main_fair synthetic asks; outcome-only, no ROI/EDGE claim")
    add_hist("fs_band_same_player", "FS NBA 80-95 band alt lines (synthetic ask, outcome-only): same-player diff-market pair excess",
             {"all": fs_res["band_same_player"]["all"],
              "folds": fs_res["band_same_player"]["folds"],
              "observed_both_rate": fs_res["band_same_player"]["observed_both_rate"],
              "expected_indep_rate": fs_res["band_same_player"]["expected_indep_rate"]},
             "translated_main_fair synthetic asks; outcome-only, no ROI/EDGE claim")
    add_hist("fs_band_cross_game_baseline", "FS NBA 80-95 band alt lines (synthetic ask, outcome-only): cross-game baseline",
             {"all": fs_res["band_cross_game_baseline"],
              "folds": [],
              "observed_both_rate": fs_res["band_cross_game_baseline"].get("observed_both_rate"),
              "expected_indep_rate": fs_res["band_cross_game_baseline"].get("expected_indep_rate")},
             "translated_main_fair synthetic asks; outcome-only, no ROI/EDGE claim")

    # ---- combine variants, apply BH q=0.10 across all discovery p-values ----
    all_variants = leg_out + pair_out + hist_out
    m = len(all_variants)
    pvals = [v["disc"].get("p", 1.0) if v["disc"].get("p") is not None else 1.0 for v in all_variants]
    reject, qadj = bh_adjust(pvals, q=0.10)
    for v, r, qa in zip(all_variants, reject, qadj):
        v["disc"]["bh_pass"] = bool(r)
        v["disc"]["q_bh"] = float(qa)
        # verdict
        dom = v["domain"]
        if dom == "fs_hist":
            # no holdout exists; verdict based on discovery BH + seasonal replication
            if v["disc"]["n"] == 0:
                v["verdict"] = "INCONCLUSIVE"
            elif r and v.get("fold_same_sign", 0) == len([f for f in v.get("folds", []) if f.get("n", 0) > 0]) and v.get("fold_same_sign", 0) >= 2:
                v["verdict"] = "CONFIRMED (3-season replication; no holdout in FS extract)"
            elif r:
                v["verdict"] = "NOT CONFIRMED (does not replicate across seasons)"
            else:
                v["verdict"] = "NOT CONFIRMED (BH fail)"
        else:
            disc = v["disc"]; hold = v["hold"]
            n_d = disc.get("n", 0) or 0
            n_h = hold.get("n", 0) or 0
            fs = v.get("fold_stability", "n/a")
            nfolds = len([f for f in v.get("folds", []) if f.get("n", 0) > 0])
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

    # ---- write outputs ----
    summary = dict(
        lane="GB200-004_nba_D_correlation",
        sport="NBA",
        generated_utc=pd.Timestamp.utcnow().isoformat(),
        smoke=SMOKE,
        decision_rule=dict(
            holdout_start=HOLD_DATE,
            band="0.80 <= price <= 0.95",
            bh_q=0.10,
            cluster_unit_real="placed_date",
            cluster_unit_fs="gid",
            folds="3 discovery date folds (by leg count) for real; 3 seasons for FS",
            verdict_rule="CONFIRMED = BH pass + 3/3 same-sign folds + holdout n>=20 + same-sign holdout edge; NOT CONFIRMED = BH fail/fold fail/holdout sign flip; INCONCLUSIVE = small n",
        ),
        variant_count=m,
        variant_counts=dict(real_leg=len(leg_out), real_pair=len(pair_out), fs_hist=len(hist_out)),
        real_meta=dict(n_legs=int(len(d)), holdout_legs=int(d["is_holdout"].sum()),
                       discovery_legs=int((~d["is_holdout"]).sum()),
                       n_tickets=int(d["ticket"].nunique()),
                       discovery_dates=int(disc_dates.nunique()),
                       n_pairs=int(len(pairs)),
                       holdout_pairs=int(pairs["is_holdout"].sum()) if len(pairs) else 0,
                       holdout_dates=sorted(d.loc[d["is_holdout"], "placed_date"].unique().tolist())),
        variants=all_variants,
        ticket_summary=tix,
        fs_results=fs_res,
    )
    # strip fold raw arrays? keep; compact JSON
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
    # ledger jsonl
    with open(OUT_DIR / "d_corr_ledger.jsonl", "w") as f:
        for v in all_variants:
            f.write(json.dumps(v) + "\n")
    # compact console summary
    print("\n=== TOP VARIANTS ===")
    for v in all_variants:
        disc = v["disc"]; hold = v["hold"]
        print(f"{v['variant_id']:42s} {v['domain']:9s} d_n={disc.get('n'):>7} d_edge={disc.get('edge') if disc.get('edge') is None else round(disc['edge'],4)} "
              f"p={disc.get('p'):.2e} bh={disc.get('bh_pass')} fold={v.get('fold_stability')} "
              f"h_n={hold.get('n'):>5} h_edge={hold.get('edge') if hold.get('edge') is None else round(hold['edge'],4)} | {v['verdict']}")
    print("\n=== TICKET SUMMARY ===")
    for r in tix:
        print(r)
    print("\nDONE variants:", m)

if __name__ == "__main__":
    main()
