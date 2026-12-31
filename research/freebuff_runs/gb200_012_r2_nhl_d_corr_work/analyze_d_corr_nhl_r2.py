#!/usr/bin/env python3
"""GB200-012 R2 (refill pass 2) NHL D_correlation.

Research only. Reads derived parquet/csv extracts under research/gb200_zero_miss/inputs/
read-only. No databases, no bets, no live-system edits. Writes compact JSON/JSONL/CSV
results under research/freebuff_runs/gb200_012_r2_nhl_d_corr_work/.

New variants only (no prior GB200-012 or T3-sweep identical cells repeated).
Holdout (placed_date >= 2026-12-28 or is_holdout==1) is scored once after all rules
and discovery tests are frozen; holdout is never used to choose/tune variants.
"""
import os, sys, json, math, itertools
from pathlib import Path
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", "/workspace/master-betting/research/gb200_zero_miss/inputs"))
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", "/workspace/master-betting/research/freebuff_runs/gb200_012_r2_nhl_d_corr_work"))
OUT_DIR.mkdir(parents=True, exist_ok=True)
HOLD_DATE = "2026-12-28"
PRICE_LO, PRICE_HI = 0.80, 0.95
PROP_MTYPES = {"prop_pts", "prop_goal", "prop_ast"}
RNG = np.random.default_rng(20261230)

# ---------------------------------------------------------------------------
# stats helpers
# ---------------------------------------------------------------------------
def norm_p(t):
    if not np.isfinite(t):
        return 1.0
    return float(math.erfc(abs(t) / math.sqrt(2.0)))


def cluster_stats(values, clusters):
    """One-sample cluster-robust test of mean(values)=0 (two-sided normal p)."""
    v = np.asarray(values, dtype=float)
    n = len(v)
    if n == 0:
        return dict(n=0, mean=None, se=None, t=None, p=1.0, n_clusters=0)
    mean = float(np.mean(v))
    if n < 2:
        return dict(n=int(n), mean=mean, se=None, t=None, p=1.0, n_clusters=1)
    df = pd.DataFrame({"v": v, "g": np.asarray(clusters)})
    grp = df.groupby("g", observed=True)["v"].agg(["sum", "count"])
    G = len(grp)
    if G < 2:
        return dict(n=int(n), mean=mean, se=None, t=None, p=1.0, n_clusters=int(G))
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


def cluster_diff_two_groups(values, groups, clusters):
    """Cluster-robust difference in means: group 1 minus group 0 (OLS sandwich)."""
    y = np.asarray(values, dtype=float)
    g = np.asarray(groups, dtype=float)
    cl = np.asarray(clusters)
    n = len(y)
    if n < 4 or len(np.unique(g)) < 2 or len(pd.unique(cl)) < 2:
        return dict(n=int(n), diff=None, se=None, t=None, p=1.0, n_clusters=int(len(pd.unique(cl))))
    X = np.column_stack([np.ones(n), g])
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    resid = y - X @ beta
    df = pd.DataFrame({"c": cl, "e0": resid, "e1": resid * g})
    gsum = df.groupby("c", observed=True)[["e0", "e1"]].sum().values
    G = len(gsum)
    if G < 2:
        return dict(n=int(n), diff=float(beta[1]), se=None, t=None, p=1.0, n_clusters=int(G))
    meat = gsum.T @ gsum
    XtX_inv = np.linalg.inv(X.T @ X)
    cov = XtX_inv @ meat @ XtX_inv
    cov *= (G / (G - 1.0)) * ((n - 1.0) / (n - 2.0))
    se = float(math.sqrt(max(cov[1, 1], 0.0)))
    if se <= 0:
        t = 0.0 if abs(beta[1]) < 1e-12 else float(np.sign(beta[1]) * 1e6)
        p = 1.0 if abs(beta[1]) < 1e-12 else 0.0
    else:
        t = float(beta[1] / se)
        p = norm_p(t)
    return dict(n=int(n), diff=float(beta[1]), se=se, t=float(t), p=float(p), n_clusters=int(G))


def bh_adjust(pvals, q=0.10):
    m = len(pvals)
    if m == 0:
        return [], []
    p = np.asarray(pvals, dtype=float)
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


def split_folds(dates, n=3):
    s = pd.Series(list(dates)).astype(str)
    counts = s.value_counts().sort_index()
    total = counts.sum()
    folds = {}
    cum = 0.0
    for date, cnt in counts.items():
        idx = min(n - 1, int((cum + cnt / 2.0) / total * n)) if total > 0 else 0
        folds[date] = idx
        cum += cnt
    return folds


def fold_summary(disc_sub, fold_vals, metric_vals, hit_vals, price_vals):
    """Build per-fold stat dicts; metric_vals is the primary metric per row."""
    out = []
    fv = np.asarray(fold_vals)
    for fi in sorted(np.unique(fv)):
        if fi < 0:
            continue
        mm = fv == fi
        if not mm.any():
            out.append(dict(fold=int(fi), n=0, hit=None, price=None, edge=None))
        else:
            out.append(dict(
                fold=int(fi), n=int(mm.sum()),
                hit=float(np.mean(np.asarray(hit_vals)[mm])),
                price=float(np.mean(np.asarray(price_vals)[mm])),
                edge=float(np.mean(np.asarray(metric_vals)[mm])),
            ))
    return out


def fold_sign(overall_metric, folds):
    if overall_metric is None:
        return 0, "n/a"
    ds = np.sign(overall_metric)
    valid = [f for f in folds if f["n"] > 0 and f["edge"] is not None]
    same = int(sum(1 for f in valid if np.sign(f["edge"]) == ds and ds != 0))
    return same, (f"{same}/{len(valid)}" if valid else "n/a")


# ---------------------------------------------------------------------------
# REAL KALSHI NHL TICKETS
# ---------------------------------------------------------------------------
def load_real_nhl():
    all_read = pd.read_parquet(IN_DIR / "real_distinct_legs.parquet", columns=["ticket", "sport"])
    tix_sports = all_read.groupby("ticket")["sport"].nunique()
    all_nhl_tix = set(tix_sports[tix_sports == 1].index)
    cols = ["ticket", "market_ticker", "sport", "mtype", "price", "model_p", "cal_p",
            "player", "game_key", "start", "live", "prot", "subject_team", "side",
            "placed_date", "hit", "is_holdout", "n_tickets"]
    d = pd.read_parquet(IN_DIR / "real_distinct_legs.parquet", columns=cols)
    d = d[d["sport"].astype(str).str.lower() == "nhl"].copy()
    d = d.drop_duplicates(["ticket", "market_ticker"]).reset_index(drop=True)
    d["placed_date"] = d["placed_date"].astype(str)
    d["hold"] = (d["placed_date"] >= HOLD_DATE) | (d["is_holdout"].astype(int) == 1)
    d["hit"] = d["hit"].astype(float)
    d["price"] = d["price"].astype(float)
    d["band"] = (d["price"] >= PRICE_LO) & (d["price"] <= PRICE_HI)
    d["band_85_95"] = (d["price"] >= 0.85) & (d["price"] <= 0.95)
    d["band_90_95"] = (d["price"] >= 0.90) & (d["price"] <= 0.95)
    d["band_85_90"] = (d["price"] >= 0.85) & (d["price"] < 0.90)
    d["props"] = d["mtype"].astype(str).str.startswith("prop_")
    d["live_b"] = d["live"].fillna(False).astype(bool)
    d["prot_b"] = d["prot"].fillna(False).astype(bool)
    d["all_nhl"] = d["ticket"].isin(all_nhl_tix)
    d["side_no"] = d["side"].astype(str).str.lower() == "no"
    d["valid_player"] = d["mtype"].isin(PROP_MTYPES) & d["player"].notna()
    d["player_v"] = d["player"].where(d["valid_player"])
    d["price_cents"] = (d["price"] * 100).round().astype(int)
    # ticket meta
    tm = d.groupby("ticket").agg(tix_n=("market_ticker", "size"), tix_ng=("game_key", "nunique"),
                                 minp=("price", "min"), maxp=("price", "max")).reset_index()
    d = d.merge(tm, on="ticket", how="left")
    d["size_bucket"] = np.where(d["tix_n"] <= 4, "2-4", np.where(d["tix_n"] <= 14, "5-14", "15+"))
    d["same_game_n"] = d.groupby(["ticket", "game_key"])["market_ticker"].transform("size")
    d["sg_partners"] = d["same_game_n"] - 1
    d["has_sg"] = d["same_game_n"] > 1
    d["same_player_n"] = d.groupby(["ticket", "game_key", "player_v"], dropna=False)["market_ticker"].transform("size")
    d["has_sp"] = (d["same_player_n"] > 1) & d["valid_player"]
    d["single_game_ticket"] = d["tix_ng"] == 1
    folds_map = split_folds(d.loc[~d["hold"], "placed_date"].values, n=3)
    d["fold"] = d["placed_date"].map(folds_map).fillna(-1).astype(int)
    return d, folds_map, all_nhl_tix


def build_real_pairs(d):
    rows = []
    for ticket, g in d.groupby("ticket", sort=False):
        n = len(g)
        if n < 2:
            continue
        ii, jj = np.triu_indices(n, k=1)
        gi = g.iloc[ii]
        gj = g.iloc[jj]
        sg = gi["game_key"].values == gj["game_key"].values
        sp = sg & (gi["player"].values == gj["player"].values) & pd.notna(gi["player"].values) & pd.notna(gj["player"].values)
        pi_prop = gi["mtype"].astype(str).str.startswith("prop_").values
        pj_prop = gj["mtype"].astype(str).str.startswith("prop_").values
        dfs = pd.DataFrame({
            "ticket": ticket,
            "placed_date": gi["placed_date"].values,
            "fold": gi["fold"].values,
            "hold": gi["hold"].values,
            "hit_both": gi["hit"].values * gj["hit"].values,
            "price_prod": gi["price"].values * gj["price"].values,
            "hi": gi["hit"].values.astype(float),
            "hj": gj["hit"].values.astype(float),
            "same_game": sg,
            "same_player": sp,
            "same_game_diff_player": sg & ~sp,
            "same_mtype": gi["mtype"].values == gj["mtype"].values,
            "mtype_i": gi["mtype"].values,
            "both_band": gi["band"].values & gj["band"].values,
            "both_85_90": gi["band_85_90"].values & gj["band_85_90"].values,
            "both_90_95": gi["band_90_95"].values & gj["band_90_95"].values,
            "props_both": pi_prop & pj_prop,
            "game_both": (~pi_prop) & (~pj_prop),
            "prop_game_mix": pi_prop != pj_prop,
            "same_side": gi["side"].values == gj["side"].values,
            "same_team": sg & pd.notna(gi["subject_team"].values) & pd.notna(gj["subject_team"].values) &
                         (gi["subject_team"].values == gj["subject_team"].values),
            "opp_team": sg & pd.notna(gi["subject_team"].values) & pd.notna(gj["subject_team"].values) &
                        (gi["subject_team"].values != gj["subject_team"].values),
        })
        rows.append(dfs)
    p = pd.concat(rows, ignore_index=True)
    return p


def build_real_tickets(d):
    t = d.groupby("ticket").agg(
        placed_date=("placed_date", "first"), hold=("hold", "first"), fold=("fold", "first"),
        n_legs=("market_ticker", "size"), n_games=("game_key", "nunique"),
        all_hit=("hit", "min"), prod_price=("price", "prod"),
        all_nhl=("all_nhl", "first"), minp=("price", "min"), maxp=("price", "max"),
        has_sp=("has_sp", "max"), props_n=("props", "sum"),
    ).reset_index()
    t = t[t["n_legs"] >= 2].reset_index(drop=True)
    t["single_game"] = t["n_games"] == 1
    t["multi_game"] = t["n_games"] > 1
    t["all_band"] = (t["minp"] >= PRICE_LO) & (t["maxp"] <= PRICE_HI)
    t["all_90_95"] = (t["minp"] >= 0.90) & (t["maxp"] <= PRICE_HI)
    t["has_same_game_leg"] = t["n_games"] < t["n_legs"]
    t["no_same_game_leg"] = ~t["has_same_game_leg"]
    t["hit"] = t["all_hit"].astype(float)
    t["price"] = t["prod_price"].astype(float)
    return t


def build_real_clusters(d):
    c = d.groupby(["ticket", "game_key"]).agg(
        placed_date=("placed_date", "first"), hold=("hold", "first"), fold=("fold", "first"),
        n_legs=("market_ticker", "size"), all_hit=("hit", "min"), prod_price=("price", "prod"),
        all_band=("band", "min"), all_props=("props", "min"),
        all_nhl=("all_nhl", "first"),
    ).reset_index()
    c = c[c["n_legs"] >= 2].reset_index(drop=True)
    c["hit"] = c["all_hit"].astype(float)
    c["price"] = c["prod_price"].astype(float)
    dsp = d[d["valid_player"]].copy()
    spc = dsp.groupby(["ticket", "game_key", "player_v"]).agg(
        placed_date=("placed_date", "first"), hold=("hold", "first"), fold=("fold", "first"),
        n_legs=("market_ticker", "size"), all_hit=("hit", "min"), prod_price=("price", "prod"),
    ).reset_index()
    spc = spc[spc["n_legs"] >= 2].reset_index(drop=True)
    spc["hit"] = spc["all_hit"].astype(float)
    spc["price"] = spc["prod_price"].astype(float)
    return c, spc


def build_matched_pairs(d, treated_mask, control_mask, keys=("placed_date", "mtype", "side", "price_bucket", "size_bucket")):
    """1:1 random-within-stratum matched pairs, separately within discovery/holdout."""
    dd = d.copy()
    dd["price_bucket"] = (dd["price"] / 0.05).round().astype(int)  # 5c bucket
    out = []
    for hold_val in (False, True):
        sub = dd[dd["hold"] == hold_val]
        tr = sub[treated_mask[sub.index]].copy()
        ct = sub[control_mask[sub.index]].copy()
        tr["stratum"] = ["|".join(str(x) for x in vals) for vals in tr[list(keys)].itertuples(index=False, name=None)]
        ct["stratum"] = ["|".join(str(x) for x in vals) for vals in ct[list(keys)].itertuples(index=False, name=None)]
        recs = []
        for key, gt in tr.groupby("stratum", sort=False):
            gc = ct[ct["stratum"] == key]
            if len(gc) == 0:
                continue
            idx_t = gt.index.to_numpy().copy()
            idx_c = gc.index.to_numpy().copy()
            RNG.shuffle(idx_t)
            RNG.shuffle(idx_c)
            m = min(len(idx_t), len(idx_c))
            for k in range(m):
                a = dd.loc[idx_t[k]]
                b = dd.loc[idx_c[k]]
                recs.append(dict(
                    placed_date=a["placed_date"], hold=bool(hold_val), fold=a["fold"],
                    y_pair=float((a["hit"] - a["price"]) - (b["hit"] - b["price"])),
                    hit_diff=float(a["hit"] - b["hit"]),
                    treated_hit=float(a["hit"]), treated_price=float(a["price"]),
                    control_hit=float(b["hit"]), control_price=float(b["price"]),
                ))
        out.extend(recs)
    if not out:
        return pd.DataFrame(columns=["placed_date", "hold", "fold", "y_pair", "hit_diff",
                                     "treated_hit", "treated_price", "control_hit", "control_price"])
    return pd.DataFrame(out)


# ---------------------------------------------------------------------------
# KALSHI 85-95 NHL UNIVERSE (supporting, no holdout in extract)
# ---------------------------------------------------------------------------
def load_kalshi_nhl():
    k = pd.read_csv(IN_DIR / "kalshi_legs_85_95.csv.gz")
    nk = k[k["sport"].astype(str).str.upper() == "NHL"].copy().reset_index(drop=True)
    nk["date"] = nk["date"].astype(str)
    nk["hit"] = nk["outcome_hit"].astype(float)
    nk["ask"] = nk["ask"].astype(float)
    nk["price"] = nk["ask"]
    nk["bid"] = nk["bid"].astype(float)
    nk["hold"] = False
    nk["fold_unused"] = -1
    date_folds = split_folds(nk["date"].values, n=3)
    nk["fold"] = nk["date"].map(date_folds).fillna(-1).astype(int)
    # parse spread team from ticker suffix when team missing: KXNHLSPREAD-<game>-<TEAM><line>
    def parse_team(row):
        if pd.notna(row["team"]) and str(row["team"]).strip():
            return str(row["team"])
        if row["leg_type"] == "game_team":
            suf = str(row["kalshi_ticker"]).split("-")[-1]
            letters = "".join(ch for ch in suf if ch.isalpha())
            return letters if letters else None
        return None
    nk["team_parsed"] = nk.apply(parse_team, axis=1)
    nk["is_player"] = nk["leg_type"].astype(str).str.startswith("player")
    nk["side_l"] = nk["side"].astype(str).str.lower()
    return nk, date_folds


def build_kalshi_pairs(nk):
    rows = []
    for (date, game), g in nk.groupby(["date", "game"], sort=False):
        # canonical order: leg_type, ticker, side
        g = g.sort_values(["leg_type", "kalshi_ticker", "side"])
        n = len(g)
        if n < 2:
            continue
        ii, jj = np.triu_indices(n, k=1)
        gi = g.iloc[ii]
        gj = g.iloc[jj]
        lt_i = gi["leg_type"].astype(str).values
        lt_j = gj["leg_type"].astype(str).values
        team_i = gi["team_parsed"].values
        team_j = gj["team_parsed"].values
        same_team = pd.notna(team_i) & pd.notna(team_j) & (team_i == team_j)
        opp_team = pd.notna(team_i) & pd.notna(team_j) & (team_i != team_j)
        player_i = gi["is_player"].values
        player_j = gj["is_player"].values
        same_player = (gi["player"].values == gj["player"].values) & pd.notna(gi["player"].values) & pd.notna(gj["player"].values)
        dfs = pd.DataFrame({
            "date": gi["date"].values,
            "game": game,
            "fold": gi["fold"].values,
            "hit_both": gi["hit"].values * gj["hit"].values,
            "price_prod": gi["ask"].values * gj["ask"].values,
            "hi": gi["hit"].values.astype(float),
            "hj": gj["hit"].values.astype(float),
            "ask_i": gi["ask"].values.astype(float),
            "ask_j": gj["ask"].values.astype(float),
            "same_player": same_player,
            "player_pair": player_i & player_j & ~same_player,
            "same_team": same_team,
            "opp_team": opp_team,
            "same_type": lt_i == lt_j,
            "lt_i": lt_i, "lt_j": lt_j,
            "side_same": gi["side_l"].values == gj["side_l"].values,
            "both_90_95": (gi["ask"].values >= 0.90) & (gi["ask"].values <= 0.95) &
                          (gj["ask"].values >= 0.90) & (gj["ask"].values <= 0.95),
            "both_85_90": (gi["ask"].values >= 0.85) & (gi["ask"].values < 0.90) &
                          (gj["ask"].values >= 0.85) & (gj["ask"].values < 0.90),
        })
        rows.append(dfs)
    p = pd.concat(rows, ignore_index=True)
    p["hit"] = p["hit_both"]
    p["price"] = p["price_prod"]
    p["hold"] = False
    return p


def build_kalshi_cross_baseline(nk, n_sample=100000):
    """Sample cross-game leg pairs for baseline (different game); deterministic seed."""
    arr = nk[["date", "game", "hit", "ask", "fold"]].values
    n = len(arr)
    m = min(n_sample, n * 40)
    ii = RNG.integers(0, n, size=m)
    jj = RNG.integers(0, n, size=m)
    keep = arr[ii, 1] != arr[jj, 1]
    ii, jj = ii[keep], jj[keep]
    hi = arr[ii, 2].astype(float)
    hj = arr[jj, 2].astype(float)
    ai = arr[ii, 3].astype(float)
    aj = arr[jj, 3].astype(float)
    d = pd.DataFrame({
        "date": arr[ii, 0], "fold": arr[ii, 4].astype(int),
        "hit_both": hi * hj, "price_prod": ai * aj, "hi": hi, "hj": hj,
        "hit": hi * hj, "price": ai * aj, "hold": False,
    })
    return d


# ---------------------------------------------------------------------------
# FS HISTORICAL NHL (main lines both sides; alt nested lines; no holdout)
# ---------------------------------------------------------------------------
def load_fs_nhl():
    cols = ["sport", "season", "date", "gid", "player_key", "market", "side",
            "line", "alt_dist", "ask", "fair", "hit", "price_source"]
    df = pq.read_table(IN_DIR / "fs_parlay_legs.parquet", columns=cols,
                       filters=[("sport", "=", "NHL")]).to_pandas()
    df["hit"] = df["hit"].astype(float)
    df["ask"] = df["ask"].astype(float)
    df["fair"] = df["fair"].astype(float)
    df["date"] = df["date"].astype(str)
    df["market"] = df["market"].astype(str)
    df["side"] = df["side"].astype(str)
    seasons = sorted(df["season"].unique().tolist())
    season_map = {s: i for i, s in enumerate(seasons)}
    df["season_code"] = df["season"].map(season_map).astype(int)
    return df, seasons


def build_fs_main_pairs(main):
    """All within-game pairs among main-line legs (alt_dist==0, both sides)."""
    main = main.copy()
    main["gid_code"] = pd.factorize(main["gid"])[0]
    main["side_code"] = (main["side"] == "YES").astype(np.int8)
    main["pq"] = main.groupby(["player_key", "season", "market", "side"], observed=True)["hit"].transform("mean")
    rows = []
    # canonical-type sort not needed for same-player diff-market; keep triu order
    for gid_code, g in main.groupby("gid_code", sort=False):
        k = len(g)
        if k < 2:
            continue
        ii, jj = np.triu_indices(k, k=1)
        h = g["hit"].values.astype(np.float32)
        p = g["pq"].values.astype(np.float32)
        f = g["fair"].values.astype(np.float32)
        a = g["ask"].values.astype(np.float32)
        side = g["side_code"].values
        player = g["player_key"].values
        mkt = g["market"].values
        rows.append(pd.DataFrame({
            "gid": np.full(len(ii), gid_code, dtype=np.int64),
            "fold": np.full(len(ii), int(g["season_code"].iloc[0]), dtype=np.int8),
            "side_i": side[ii].astype(np.int8),
            "same_player": player[ii] == player[jj],
            "same_market": mkt[ii] == mkt[jj],
            "same_side": side[ii] == side[jj],
            "both": (h[ii] * h[jj]).astype(np.float32),
            "hi": h[ii], "hj": h[jj],
            "pq_prod": (p[ii] * p[jj]).astype(np.float32),
            "fair_prod": (f[ii] * f[jj]).astype(np.float32),
            "ask_prod": (a[ii] * a[jj]).astype(np.float32),
        }))
    p = pd.concat(rows, ignore_index=True)
    p["gid"] = p["gid"].astype(np.int64)
    p["price_prod"] = p["ask_prod"]
    p["hit"] = p["both"]
    p["hit_both"] = p["both"]
    p["price"] = p["price_prod"]
    return p


def build_fs_alt_nested(alt):
    """Nested same-player same-market alt-line pairs (same-side and opposite-side)."""
    alt = alt.copy()
    alt["gid_code"] = pd.factorize(alt["gid"])[0]
    alt["side_code"] = (alt["side"] == "YES").astype(np.int8)
    rows_same = []
    for (gid_code, pl, mkt, side_code), g in alt.groupby(["gid_code", "player_key", "market", "side_code"], sort=False):
        k = len(g)
        if k < 2:
            continue
        ii, jj = np.triu_indices(k, k=1)
        h = g["hit"].values.astype(np.float32)
        f = g["fair"].values.astype(np.float32)
        a = g["ask"].values.astype(np.float32)
        rows_same.append(pd.DataFrame({
            "gid": np.full(len(ii), int(gid_code), dtype=np.int64),
            "fold": np.full(len(ii), int(g["season_code"].iloc[0]), dtype=np.int8),
            "side_code": np.full(len(ii), int(side_code), dtype=np.int8),
            "market": mkt,
            "same_line": True,
            "both": (h[ii] * h[jj]).astype(np.float32),
            "hi": h[ii], "hj": h[jj],
            "pq_prod": np.nan,
            "fair_prod": (f[ii] * f[jj]).astype(np.float32),
            "ask_prod": (a[ii] * a[jj]).astype(np.float32),
        }))
    ps = pd.concat(rows_same, ignore_index=True) if rows_same else pd.DataFrame()
    rows_opp = []
    for (gid_code, pl, mkt), g in alt.groupby(["gid_code", "player_key", "market"], sort=False):
        gy = g[g["side"] == "YES"]
        gn = g[g["side"] == "NO"]
        if len(gy) == 0 or len(gn) == 0:
            continue
        for a_idx in range(len(gy)):
            x = gy.iloc[a_idx]
            for b_idx in range(len(gn)):
                y = gn.iloc[b_idx]
                rows_opp.append(dict(
                    gid=int(gid_code), fold=int(x["season_code"]), side_code=-1,
                    market=mkt, same_line=bool(x["line"] == y["line"]),
                    both=float(x["hit"] * y["hit"]), hi=float(x["hit"]), hj=float(y["hit"]),
                    pq_prod=np.nan, fair_prod=float(x["fair"] * y["fair"]),
                    ask_prod=float(x["ask"] * y["ask"]),
                ))
    po = pd.DataFrame(rows_opp) if rows_opp else pd.DataFrame()
    for p in (ps, po):
        if len(p):
            p["price_prod"] = p["ask_prod"]
            p["hit"] = p["both"]
            p["hit_both"] = p["both"]
            p["price"] = p["price_prod"]
            p["hold"] = False
    return ps, po


# ---------------------------------------------------------------------------
# eval functions
# ---------------------------------------------------------------------------
def score_simple(table, mask, cluster_col, mode, split):
    """score leg/ticket/cluster (mode='leg', metric=hit-price) or paired (mode='paired', metric=y_pair).
    split: 'disc' or 'hold'.
    Returns dict + folds (folds only populated in disc; hold returns no folds)."""
    mask = np.asarray(mask, dtype=bool)
    if "hold" not in table.columns:
        raise ValueError("table missing hold")
    hold_arr = table["hold"].values.astype(bool)
    if split == "disc":
        sel = mask & (~hold_arr)
    else:
        sel = mask & hold_arr
    n = int(sel.sum())
    if n == 0:
        return dict(n=0, hit=None, price=None, edge=None, p=1.0, n_clusters=0), []
    if mode == "paired":
        metric = table["y_pair"].values[sel].astype(float)
        hit_vals = table["treated_hit"].values[sel].astype(float)
        price_vals = table["treated_price"].values[sel].astype(float)
    else:
        hit_vals = table["hit"].values[sel].astype(float)
        price_vals = table["price"].values[sel].astype(float)
        metric = hit_vals - price_vals
    cl = table[cluster_col].values[sel]
    st = cluster_stats(metric, cl)
    res = dict(n=n, hit=float(np.mean(hit_vals)), price=float(np.mean(price_vals)),
               edge=float(np.mean(metric)), p=float(st["p"]), n_clusters=int(st["n_clusters"]),
               se=st["se"], t=st["t"], mean_metric=st["mean"])
    folds = []
    if split == "disc":
        fv = table["fold"].values[sel]
        folds = fold_summary(pd.DataFrame(), fv, metric, hit_vals, price_vals)
        # fold dict edge = primary metric mean, hit/price are raw means in fold
    return res, folds


def score_pair(table, mask, cluster_col, baseline_col, split):
    """Pair rows. Primary metric = correlation excess vs empirical independence (baseline_col=None)
    or vs row baseline column. Also computes price-product edge and its p."""
    mask = np.asarray(mask, dtype=bool)
    hold_arr = table["hold"].values.astype(bool) if "hold" in table.columns else np.zeros(len(table), dtype=bool)
    sel = mask & ((~hold_arr) if split == "disc" else hold_arr)
    n = int(sel.sum())
    if n == 0:
        return dict(n=0, hit=None, price=None, edge=None, corr_excess=None, p=1.0, p_price=1.0,
                    p_corr=1.0, n_clusters=0, phi=None, pi=None, pj=None), []
    both = table["hit_both"].values[sel].astype(float)
    price_prod = table["price_prod"].values[sel].astype(float)
    hi = table["hi"].values[sel].astype(float)
    hj = table["hj"].values[sel].astype(float)
    cl = table[cluster_col].values[sel]
    hit = float(np.mean(both))
    price_m = float(np.mean(price_prod))
    edge_price = hit - price_m
    st_price = cluster_stats(both - price_prod, cl)
    pi = float(np.mean(hi)); pj = float(np.mean(hj))
    if baseline_col is None:
        emp = pi * pj
        corr_vals = both - emp
        corr_excess = float(np.mean(corr_vals))
        st_corr = cluster_stats(corr_vals, cl)
    else:
        base = table[baseline_col].values[sel].astype(float)
        corr_vals = both - base
        corr_excess = float(np.mean(corr_vals))
        st_corr = cluster_stats(corr_vals, cl)
    denom = math.sqrt(max(pi * (1 - pi) * pj * (1 - pj), 1e-12))
    phi = float((hit - pi * pj) / denom)
    res = dict(
        n=n, hit=hit, price=price_m, edge=float(edge_price),
        corr_excess=corr_excess,
        p=float(st_corr["p"]), p_price=float(st_price["p"]), p_corr=float(st_corr["p"]),
        n_clusters=int(st_corr["n_clusters"]), phi=phi, pi=pi, pj=pj,
        se=st_corr["se"], t=st_corr["t"],
    )
    folds = []
    if split == "disc":
        fv = table["fold"].values[sel]
        # per-fold primary corr excess using fold-specific empirical pi*pj (or row baseline)
        for fi in sorted(np.unique(fv)):
            if fi < 0:
                continue
            mm = fv == fi
            if not mm.any():
                folds.append(dict(fold=int(fi), n=0, hit=None, price=None, edge=None, corr_excess=None))
                continue
            b_f = both[mm]; p_f = price_prod[mm]; hi_f = hi[mm]; hj_f = hj[mm]
            if baseline_col is None:
                ex_f = float(np.mean(b_f) - np.mean(hi_f) * np.mean(hj_f))
            else:
                ex_f = float(np.mean(b_f - table[baseline_col].values[sel][mm].astype(float)))
            folds.append(dict(fold=int(fi), n=int(mm.sum()),
                              hit=float(np.mean(b_f)), price=float(np.mean(p_f)),
                              edge=ex_f, corr_excess=ex_f))
    return res, folds


def score_did(table, mask, cluster_col, split):
    """Difference-in-differences of pair residual y = hit_both - price_prod: group=1 vs group=0.
    table columns: y_g, group, hold, fold, placed_date/date."""
    mask = np.asarray(mask, dtype=bool)
    hold_arr = table["hold"].values.astype(bool)
    sel = mask & ((~hold_arr) if split == "disc" else hold_arr)
    n = int(sel.sum())
    if n == 0:
        return dict(n=0, nA=0, nB=0, hit=None, price=None, edge=None, p=1.0, n_clusters=0), []
    y = table["y_g"].values[sel].astype(float)
    g = table["group"].values[sel].astype(float)
    cl = table[cluster_col].values[sel]
    cd = cluster_diff_two_groups(y, g, cl)
    nA = int((g == 1).sum()); nB = int((g == 0).sum())
    res = dict(n=int(nA), n_total=int(n), nA=nA, nB=nB,
               hit=float(np.mean(y[g == 1])) if nA else None,
               price=float(np.mean(y[g == 0])) if nB else None,
               edge=float(cd["diff"]) if cd["diff"] is not None else None,
               p=float(cd["p"]), n_clusters=int(cd["n_clusters"]), se=cd["se"], t=cd["t"])
    folds = []
    if split == "disc":
        fv = table["fold"].values[sel]
        for fi in sorted(np.unique(fv)):
            if fi < 0:
                continue
            mm = fv == fi
            if not mm.any() or not np.any(g[mm] == 1) or not np.any(g[mm] == 0):
                folds.append(dict(fold=int(fi), n=int(mm.sum()), hit=None, price=None, edge=None))
                continue
            di = float(np.mean(y[mm][g[mm] == 1]) - np.mean(y[mm][g[mm] == 0]))
            folds.append(dict(fold=int(fi), n=int(mm.sum()), hit=float(np.mean(y[mm][g[mm] == 1])),
                              price=float(np.mean(y[mm][g[mm] == 0])), edge=di))
    return res, folds


# ---------------------------------------------------------------------------
# build variant specs
# ---------------------------------------------------------------------------
def build_specs():
    """Returns (specs, tables, meta) with all variant definitions frozen before holdout scoring."""
    d, folds_map, all_nhl_tix = load_real_nhl()
    p_real = build_real_pairs(d)
    tix = build_real_tickets(d)
    cl, spc = build_real_clusters(d)
    nk, kfolds = load_kalshi_nhl()
    p_ks = build_kalshi_pairs(nk)
    p_ks_cross = build_kalshi_cross_baseline(nk)
    fs, seasons = load_fs_nhl()
    main_fs = fs[fs["alt_dist"] == 0].copy()
    alt_fs = fs[fs["alt_dist"] > 0].copy()
    p_fs = build_fs_main_pairs(main_fs)
    ps_fs, po_fs = build_fs_alt_nested(alt_fs)

    specs = []
    def add(**kw):
        kw.setdefault("sport", "NHL")
        specs.append(kw)

    # ---------------- REAL LEG VARIANTS (13) ----------------
    b = d["band"].values
    leg_masks = [
        ("r2_leg_band_same_game_partner_1", "80-95c leg with exactly 1 same-game partner",
         b & (d["sg_partners"].values == 1)),
        ("r2_leg_band_same_game_partner_2plus", "80-95c leg with 2+ same-game partners",
         b & (d["sg_partners"].values >= 2)),
        ("r2_leg_band_no_partner_prop", "80-95c prop leg with NO same-game partner",
         b & (~d["has_sg"].values) & d["props"].values),
        ("r2_leg_band_no_partner_game", "80-95c game-market leg with NO same-game partner",
         b & (~d["has_sg"].values) & (~d["props"].values)),
        ("r2_leg_band_no_partner_excl_live_prot", "80-95c no-same-game-partner leg, excluding LIVE and PROT",
         b & (~d["has_sg"].values) & (~d["live_b"].values) & (~d["prot_b"].values)),
        ("r2_leg_band_no_partner_85_95", "85-95c leg with NO same-game partner",
         d["band_85_95"].values & (~d["has_sg"].values)),
        ("r2_leg_band_no_partner_90_95", "90-95c leg with NO same-game partner",
         d["band_90_95"].values & (~d["has_sg"].values)),
        ("r2_leg_band_same_game_partner_prop", "80-95c prop leg WITH same-game partner",
         b & d["has_sg"].values & d["props"].values),
        ("r2_leg_band_same_game_partner_85_95", "85-95c leg WITH same-game partner",
         d["band_85_95"].values & d["has_sg"].values),
        ("r2_leg_band_same_game_partner_90_95", "90-95c leg WITH same-game partner",
         d["band_90_95"].values & d["has_sg"].values),
        ("r2_leg_band_no_partner_tix_2_4", "80-95c no-partner leg, ticket size 2-4 NHL legs",
         b & (~d["has_sg"].values) & d["tix_n"].between(2, 4).values),
        ("r2_leg_band_no_partner_tix_5_14", "80-95c no-partner leg, ticket size 5-14 NHL legs",
         b & (~d["has_sg"].values) & d["tix_n"].between(5, 14).values),
        ("r2_leg_band_no_partner_tix_15plus", "80-95c no-partner leg, ticket size 15+ NHL legs",
         b & (~d["has_sg"].values) & (d["tix_n"].values >= 15)),
    ]
    for vid, label, m in leg_masks:
        add(id=vid, domain="real_leg", label=label, table="d", mask=np.asarray(m, bool),
            cluster_col="placed_date", mode="leg", primary_metric="edge_hit_minus_price")

    # ---------------- REAL PAIR VARIANTS (15) ----------------
    sg = p_real["same_game_diff_player"].values
    bb = p_real["both_band"].values
    pair_masks = [
        ("r2_pair_same_game_diff_player_band_props", "Same-game diff-player pair, both 80-95c, both player props",
         sg & bb & p_real["props_both"].values),
        ("r2_pair_same_game_diff_player_band_gamemarket", "Same-game diff-player pair, both 80-95c, both game markets",
         sg & bb & p_real["game_both"].values),
        ("r2_pair_same_game_diff_player_band_prop_game", "Same-game diff-player pair, both 80-95c, one prop + one game market",
         sg & bb & p_real["prop_game_mix"].values),
        ("r2_pair_same_game_diff_player_band_same_side", "Same-game diff-player pair, both 80-95c, same side",
         sg & bb & p_real["same_side"].values),
        ("r2_pair_same_game_diff_player_band_mixed_side", "Same-game diff-player pair, both 80-95c, mixed sides",
         sg & bb & (~p_real["same_side"].values)),
        ("r2_pair_same_game_same_mtype_band_prop_pts", "Same-game diff-player prop_pts+prop_pts pair, both 80-95c",
         sg & bb & p_real["same_mtype"].values & (p_real["mtype_i"].values == "prop_pts")),
        ("r2_pair_same_game_same_mtype_band_prop_goal", "Same-game diff-player prop_goal+prop_goal pair, both 80-95c",
         sg & bb & p_real["same_mtype"].values & (p_real["mtype_i"].values == "prop_goal")),
        ("r2_pair_same_game_same_mtype_band_prop_ast", "Same-game diff-player prop_ast+prop_ast pair, both 80-95c",
         sg & bb & p_real["same_mtype"].values & (p_real["mtype_i"].values == "prop_ast")),
        ("r2_pair_same_game_same_team_band_props", "Same-game teammate prop pair, both 80-95c",
         sg & bb & p_real["props_both"].values & p_real["same_team"].values),
        ("r2_pair_same_game_opp_team_band_props", "Same-game opponent prop pair, both 80-95c",
         sg & bb & p_real["props_both"].values & p_real["opp_team"].values),
        ("r2_pair_same_game_diff_player_85_90", "Same-game diff-player pair, both 85-90c",
         sg & p_real["both_85_90"].values),
        ("r2_pair_cross_game_band_props", "Cross-game pair, both 80-95c, both player props (baseline)",
         (~p_real["same_game"].values) & bb & p_real["props_both"].values),
        ("r2_pair_same_game_diff_player_allprops", "Same-game diff-player pair, both player props, all prices",
         sg & p_real["props_both"].values),
        ("r2_pair_same_game_diff_player_90_95_same_side", "Same-game diff-player pair, both 90-95c, same side",
         sg & p_real["both_90_95"].values & p_real["same_side"].values),
        ("r2_pair_same_game_diff_player_90_95_props", "Same-game diff-player pair, both 90-95c, both player props",
         sg & p_real["both_90_95"].values & p_real["props_both"].values),
    ]
    for vid, label, m in pair_masks:
        add(id=vid, domain="real_pair", label=label, table="p_real", mask=np.asarray(m, bool),
            cluster_col="placed_date", mode="pair", primary_metric="corr_excess_empirical",
            baseline_col=None)

    # ---------------- REAL TICKET VARIANTS (11) ----------------
    tix_masks = [
        ("r2_tix_all_nhl_ge2", "All-NHL ticket (>=2 NHL legs), joint all-hit vs leg-ask product",
         (tix["all_nhl"].values) & (tix["n_legs"].values >= 2)),
        ("r2_tix_single_game_all_band", "Single-game ticket >=2 NHL legs, all legs 80-95c",
         tix["single_game"].values & tix["all_band"].values),
        ("r2_tix_multi_game_all_band", "Multi-game ticket >=2 NHL legs, all legs 80-95c",
         tix["multi_game"].values & tix["all_band"].values),
        ("r2_tix_size_2_4", "Ticket >=2 NHL legs, size 2-4",
         tix["n_legs"].between(2, 4).values),
        ("r2_tix_size_5_14", "Ticket >=2 NHL legs, size 5-14",
         tix["n_legs"].between(5, 14).values),
        ("r2_tix_size_15plus", "Ticket >=2 NHL legs, size 15+",
         (tix["n_legs"].values >= 15)),
        ("r2_tix_all_legs_90_95", "Ticket >=2 NHL legs, all legs 90-95c",
         tix["all_90_95"].values),
        ("r2_tix_multi_game_ge2", "Multi-game ticket >=2 NHL legs (complement of single-game)",
         tix["multi_game"].values),
        ("r2_tix_has_same_game_leg", "Ticket with at least one same-game leg pair",
         tix["has_same_game_leg"].values),
        ("r2_tix_no_same_game_leg", "Ticket with all NHL legs in distinct games (no same-game pair)",
         tix["no_same_game_leg"].values),
        ("r2_tix_has_same_player_leg", "Ticket with same-player pair",
         tix["has_sp"].values),
    ]
    for vid, label, m in tix_masks:
        add(id=vid, domain="real_ticket", label=label, table="tix", mask=np.asarray(m, bool),
            cluster_col="placed_date", mode="leg", primary_metric="edge_hit_minus_price")

    # ---------------- REAL CLUSTER VARIANTS (5) ----------------
    cl_masks = [
        ("r2_cluster_same_game_ge2", "Same-game cluster >=2 NHL legs (within ticket), joint all-hit vs leg-ask product",
         np.ones(len(cl), bool)),
        ("r2_cluster_same_game_ge3", "Same-game cluster >=3 NHL legs (within ticket), joint all-hit vs leg-ask product",
         (cl["n_legs"].values >= 3)),
        ("r2_cluster_same_game_ge2_band", "Same-game cluster >=2 NHL legs, all legs 80-95c",
         cl["all_band"].values.astype(bool)),
        ("r2_cluster_same_game_ge2_props", "Same-game cluster >=2 NHL legs, all legs player props",
         cl["all_props"].values.astype(bool)),
    ]
    for vid, label, m in cl_masks:
        add(id=vid, domain="real_cluster", label=label, table="cl", mask=np.asarray(m, bool),
            cluster_col="placed_date", mode="leg", primary_metric="edge_hit_minus_price")
    add(id="r2_cluster_same_player_ge2", domain="real_cluster",
        label="Same-player cluster >=2 NHL legs (within ticket/game), joint all-hit vs leg-ask product",
        table="spc", mask=np.ones(len(spc), bool), cluster_col="placed_date",
        mode="leg", primary_metric="edge_hit_minus_price")

    # ---------------- REAL RED-TEAM PAIRED VARIANTS (3 paired + 2 DID) ----------------
    treated = d["band"].values & (~d["has_sg"].values)
    control = d["band"].values & d["has_sg"].values
    mt_np = build_matched_pairs(d, treated, control)
    mt_np["hit"] = mt_np["treated_hit"]
    mt_np["price"] = mt_np["treated_price"]
    add(id="r2_rt_no_partner_matched", domain="real_rt",
        label="RED-TEAM: no-partner leg paired residual diff vs 5c-price/ticket-size matched partner leg",
        table="mt_np", mask=np.ones(len(mt_np), bool), cluster_col="placed_date",
        mode="paired", primary_metric="paired_residual_diff")
    treated_a = d["band"].values & d["all_nhl"].values
    control_a = d["band"].values & (~d["all_nhl"].values)
    mt_a = build_matched_pairs(d, treated_a, control_a)
    mt_a["hit"] = mt_a["treated_hit"]
    mt_a["price"] = mt_a["treated_price"]
    add(id="r2_rt_all_nhl_ticket_matched", domain="real_rt",
        label="RED-TEAM: all-NHL-ticket leg paired residual diff vs 5c-price/ticket-size matched mixed-ticket leg",
        table="mt_a", mask=np.ones(len(mt_a), bool), cluster_col="placed_date",
        mode="paired", primary_metric="paired_residual_diff")
    # within-ticket paired diff no-partner vs partner (tickets containing both)
    wrows = []
    tr_leg = d[treated].copy()
    ct_leg = d[control].copy()
    both_tix = set(tr_leg["ticket"]) & set(ct_leg["ticket"])
    for ticket in sorted(both_tix):
        a = tr_leg[tr_leg["ticket"] == ticket]
        b = ct_leg[ct_leg["ticket"] == ticket]
        if len(a) == 0 or len(b) == 0:
            continue
        wrows.append(dict(
            ticket=ticket, placed_date=a["placed_date"].iloc[0], hold=bool(a["hold"].iloc[0]),
            fold=int(a["fold"].iloc[0]),
            y_pair=float((a["hit"].mean() - a["price"].mean()) - (b["hit"].mean() - b["price"].mean())),
            hit_diff=float(a["hit"].mean() - b["hit"].mean()),
            treated_hit=float(a["hit"].mean()), treated_price=float(a["price"].mean()),
            control_hit=float(b["hit"].mean()), control_price=float(b["price"].mean()),
        ))
    mt_wt = pd.DataFrame(wrows)
    if len(mt_wt) == 0:
        mt_wt = pd.DataFrame(columns=["ticket", "placed_date", "hold", "fold", "y_pair", "hit_diff",
                                      "treated_hit", "treated_price", "control_hit", "control_price"])
    mt_wt["hit"] = mt_wt["treated_hit"] if len(mt_wt) else []
    mt_wt["price"] = mt_wt["treated_price"] if len(mt_wt) else []
    add(id="r2_rt_no_partner_within_ticket", domain="real_rt",
        label="RED-TEAM: within-ticket paired residual diff, no-partner vs partner band legs",
        table="mt_wt", mask=np.ones(len(mt_wt), bool), cluster_col="placed_date",
        mode="paired", primary_metric="paired_residual_diff")
    # DID tables: same-game vs cross-game pairs
    def make_did_rows(mask_same, mask_cross):
        a = p_real[mask_same].copy()
        b = p_real[mask_cross].copy()
        a["y_g"] = a["hit_both"] - a["price_prod"]; a["group"] = 1
        b["y_g"] = b["hit_both"] - b["price_prod"]; b["group"] = 0
        cols = ["placed_date", "fold", "hold", "y_g", "group"]
        return pd.concat([a[cols], b[cols]], ignore_index=True)
    did1 = make_did_rows(sg & bb, (~p_real["same_game"].values) & bb)
    add(id="r2_rt_pair_same_game_vs_cross_did", domain="real_rt",
        label="RED-TEAM DID: same-game diff-player band pair vs cross-game band pair price-product residual",
        table="did1", mask=np.ones(len(did1), bool), cluster_col="placed_date",
        mode="did", primary_metric="did_diff")
    did2 = make_did_rows(sg & bb & p_real["props_both"].values,
                         (~p_real["same_game"].values) & bb & p_real["props_both"].values)
    add(id="r2_rt_pair_same_game_props_vs_cross_did", domain="real_rt",
        label="RED-TEAM DID: same-game prop band pair vs cross-game prop band pair price-product residual",
        table="did2", mask=np.ones(len(did2), bool), cluster_col="placed_date",
        mode="did", primary_metric="did_diff")

    # ---------------- KALSHI LEG VARIANTS (5, supporting, no holdout) ----------------
    kl_masks = [
        ("r2_k85_leg_game_total", "Kalshi 85-95c NHL game total leg (both sides)", nk["leg_type"].values == "game_total"),
        ("r2_k85_leg_game_total_yes", "Kalshi 85-95c NHL game total YES leg", (nk["leg_type"].values == "game_total") & (nk["side_l"].values == "yes")),
        ("r2_k85_leg_game_total_no", "Kalshi 85-95c NHL game total NO leg", (nk["leg_type"].values == "game_total") & (nk["side_l"].values == "no")),
        ("r2_k85_leg_game_team_spread", "Kalshi 85-95c NHL team spread leg", nk["leg_type"].values == "game_team"),
        ("r2_k85_leg_player_no", "Kalshi 85-95c NHL player points NO leg", nk["leg_type"].values == "player_no"),
    ]
    for vid, label, m in kl_masks:
        add(id=vid, domain="kalshi_leg", label=label, table="nk", mask=np.asarray(m, bool),
            cluster_col="date", mode="leg", primary_metric="edge_hit_minus_price")

    # ---------------- KALSHI PAIR VARIANTS (21, supporting, no holdout) ----------------
    def ask90(i, j):
        return (p_ks["ask_i"].values >= 0.90) & (p_ks["ask_i"].values <= 0.95) & (p_ks["ask_j"].values >= 0.90) & (p_ks["ask_j"].values <= 0.95)
    def ask8590(i, j):
        return p_ks["both_85_90"].values
    pp = p_ks["player_pair"].values
    lt_i = p_ks["lt_i"].astype(str).values
    lt_j = p_ks["lt_j"].astype(str).values
    player_pair_cols = pp
    game_pair = p_ks["lt_i"].astype(str).str.startswith("game").values & p_ks["lt_j"].astype(str).str.startswith("game").values
    player_game = (pp == False) & (
        (p_ks["lt_i"].astype(str).str.startswith("player").values & p_ks["lt_j"].astype(str).str.startswith("game").values) |
        (p_ks["lt_j"].astype(str).str.startswith("player").values & p_ks["lt_i"].astype(str).str.startswith("game").values)
    )
    pair_specs_k = [
        ("r2_k85_pair_same_game_all", "Kalshi all within-game NHL leg pairs (all leg types)",
         np.ones(len(p_ks), bool)),
        ("r2_k85_pair_same_game_same_type", "Kalshi within-game pairs, same leg type",
         p_ks["same_type"].values),
        ("r2_k85_pair_same_game_cross_type", "Kalshi within-game pairs, different leg types",
         ~p_ks["same_type"].values),
        ("r2_k85_pair_player_same_team", "Kalshi same-game diff-player prop pair, same team",
         pp & p_ks["same_team"].values),
        ("r2_k85_pair_player_opp_team", "Kalshi same-game diff-player prop pair, opponent team",
         pp & p_ks["opp_team"].values),
        ("r2_k85_pair_player_both_90_95", "Kalshi same-game diff-player prop pair, both asks 90-95c",
         pp & ask90(None, None)),
        ("r2_k85_pair_player_both_85_90", "Kalshi same-game diff-player prop pair, both asks 85-90c",
         pp & p_ks["both_85_90"].values),
        ("r2_k85_pair_total_total_all", "Kalshi within-game total+total pair, all sides",
         (lt_i == "game_total") & (lt_j == "game_total")),
        ("r2_k85_pair_total_total_same_side", "Kalshi within-game total+total pair, same side",
         (lt_i == "game_total") & (lt_j == "game_total") & p_ks["side_same"].values),
        ("r2_k85_pair_total_total_opp_side", "Kalshi within-game total+total pair, opposite sides",
         (lt_i == "game_total") & (lt_j == "game_total") & (~p_ks["side_same"].values)),
        ("r2_k85_pair_total_total_same_side_90_95", "Kalshi within-game total+total pair, same side, both 90-95c",
         (lt_i == "game_total") & (lt_j == "game_total") & p_ks["side_same"].values & ask90(None, None)),
        ("r2_k85_pair_spread_spread_all", "Kalshi within-game spread+spread pair, all",
         (lt_i == "game_team") & (lt_j == "game_team")),
        ("r2_k85_pair_spread_spread_same_team", "Kalshi within-game spread+spread pair, same team",
         (lt_i == "game_team") & (lt_j == "game_team") & p_ks["same_team"].values),
        ("r2_k85_pair_spread_spread_diff_team", "Kalshi within-game spread+spread pair, different teams",
         (lt_i == "game_team") & (lt_j == "game_team") & p_ks["opp_team"].values),
        ("r2_k85_pair_spread_total", "Kalshi within-game spread+total pair",
         ((lt_i == "game_team") & (lt_j == "game_total")) | ((lt_i == "game_total") & (lt_j == "game_team"))),
        ("r2_k85_pair_player_game", "Kalshi within-game player prop + game line pair",
         player_game),
        ("r2_k85_pair_player_game_same_side", "Kalshi within-game player prop + game line pair, same side",
         player_game & p_ks["side_same"].values),
        ("r2_k85_pair_player_game_mixed_side", "Kalshi within-game player prop + game line pair, mixed sides",
         player_game & (~p_ks["side_same"].values)),
        ("r2_k85_pair_same_game_all_90_95", "Kalshi all within-game pairs, both asks 90-95c",
         ask90(None, None)),
        ("r2_k85_pair_player_diff_both_90_95", "Kalshi same-game diff-player prop pair, both asks 90-95c (alias check)",
         pp & ask90(None, None)),
    ]
    # drop accidental duplicate alias (player_diff_both_90_95 duplicates player_both_90_95); keep unique only
    seen = set()
    for vid, label, m in pair_specs_k:
        if vid in seen:
            continue
        seen.add(vid)
        add(id=vid, domain="kalshi_pair", label=label, table="p_ks", mask=np.asarray(m, bool),
            cluster_col="date", mode="pair", primary_metric="corr_excess_empirical",
            baseline_col=None)
    add(id="r2_k85_pair_cross_game_all_baseline", domain="kalshi_pair",
        label="Kalshi cross-game NHL pair baseline (sampled, all leg types)",
        table="p_ks_cross", mask=np.ones(len(p_ks_cross), bool), cluster_col="date",
        mode="pair", primary_metric="corr_excess_empirical", baseline_col=None)

    # NOTE: remove duplicate alias variant inserted above by skipping identical id
    # (player_both_90_95 and player_diff_both_90_95 would be identical -> not repeated)
    specs = [s for s in specs if s["id"] != "r2_k85_pair_player_diff_both_90_95"]

    # ---------------- FS HISTORICAL VARIANTS (15, no holdout) ----------------
    def add_fs(vid, label, table_name, mask, baseline_col=None, primary="corr_excess_empirical", cluster_col="gid"):
        add(id=vid, domain="fs_hist", label=label, table=table_name, mask=np.asarray(mask, bool),
            cluster_col=cluster_col, mode="pair", primary_metric=primary,
            baseline_col=baseline_col)

    sp = p_fs["same_player"].values
    sm = p_fs["same_market"].values
    ss = p_fs["same_side"].values
    side_i = p_fs["side_i"].values
    add_fs("r2_fs_yes_same_player_diff_market_player_baseline",
           "FS main YES: same-player diff-market pair both-hit vs player-season-market empirical q product (prior 012 obs, new null)",
           "p_fs", sp & (~sm) & ss & (side_i == 1), baseline_col="pq_prod", primary="corr_excess_player_q")
    add_fs("r2_fs_main_same_player_diff_market_same_side_player_baseline",
           "FS main both sides: same-player diff-market same-side pair both-hit vs player-season-market-side q product",
           "p_fs", sp & (~sm) & ss, baseline_col="pq_prod", primary="corr_excess_player_q")
    add_fs("r2_fs_main_same_player_diff_market_no_side",
           "FS main NO side: same-player diff-market pair both-hit vs player-season-market-side q product",
           "p_fs", sp & (~sm) & ss & (side_i == 0), baseline_col="pq_prod", primary="corr_excess_player_q")
    add_fs("r2_fs_main_same_player_diff_market_mixed_side",
           "FS main both sides: same-player diff-market mixed-side pair both-hit vs player-season-market-side q product",
           "p_fs", sp & (~sm) & (~ss), baseline_col="pq_prod", primary="corr_excess_player_q")
    add_fs("r2_fs_main_same_player_diff_market_same_side_vs_fair",
           "FS main both sides: same-player diff-market same-side pair both-hit vs product of de-vigged fair",
           "p_fs", sp & (~sm) & ss, baseline_col="fair_prod", primary="corr_excess_fair")
    add_fs("r2_fs_main_same_player_same_market_opp_side",
           "FS main both sides: same-player same-market YES+NO pair (structural negative control)",
           "p_fs", sp & sm & (~ss), baseline_col=None, primary="corr_excess_empirical")
    add_fs("r2_fs_main_same_game_diff_player_player_baseline_all",
           "FS main both sides: same-game diff-player pair both-hit vs player-season-market-side q product (all sides)",
           "p_fs", (~sp), baseline_col="pq_prod", primary="corr_excess_player_q")
    add_fs("r2_fs_main_same_game_diff_player_same_side_player_baseline",
           "FS main both sides: same-game diff-player same-side pair both-hit vs player-season-market-side q product",
           "p_fs", (~sp) & ss, baseline_col="pq_prod", primary="corr_excess_player_q")
    add_fs("r2_fs_main_same_game_diff_player_mixed_side_player_baseline",
           "FS main both sides: same-game diff-player mixed-side pair both-hit vs player-season-market-side q product",
           "p_fs", (~sp) & (~ss), baseline_col="pq_prod", primary="corr_excess_player_q")
    add_fs("r2_fs_alt_nested_same_player_same_market_same_side",
           "FS alt lines: nested same-player same-market same-side pair both-hit vs pooled empirical independence",
           "ps_fs", np.ones(len(ps_fs), bool), baseline_col=None, primary="corr_excess_empirical")
    add_fs("r2_fs_alt_nested_same_player_same_market_same_side_yes",
           "FS alt lines: nested same-player same-market same-side YES pair both-hit vs pooled empirical independence",
           "ps_fs", ps_fs["side_code"].values == 1, baseline_col=None, primary="corr_excess_empirical")
    add_fs("r2_fs_alt_nested_same_player_same_market_same_side_no",
           "FS alt lines: nested same-player same-market same-side NO pair both-hit vs pooled empirical independence",
           "ps_fs", ps_fs["side_code"].values == 0, baseline_col=None, primary="corr_excess_empirical")
    add_fs("r2_fs_alt_nested_same_player_same_market_opp_side",
           "FS alt lines: same-player same-market opposite-side pair both-hit vs pooled empirical independence",
           "po_fs", np.ones(len(po_fs), bool), baseline_col=None, primary="corr_excess_empirical")
    add_fs("r2_fs_alt_nested_same_player_same_market_opp_side_diff_line",
           "FS alt lines: same-player same-market opposite-side different-line pair both-hit vs pooled empirical independence",
           "po_fs", (~po_fs["same_line"].values), baseline_col=None, primary="corr_excess_empirical")
    add_fs("r2_fs_alt_nested_same_player_same_market_opp_side_same_line",
           "FS alt lines: same-player same-market opposite-side same-line pair (structural negative control)",
           "po_fs", po_fs["same_line"].values, baseline_col=None, primary="corr_excess_empirical")

    tables = {
        "d": d, "p_real": p_real, "tix": tix, "cl": cl, "spc": spc,
        "mt_np": mt_np, "mt_a": mt_a, "mt_wt": mt_wt, "did1": did1, "did2": did2,
        "nk": nk, "p_ks": p_ks, "p_ks_cross": p_ks_cross,
        "p_fs": p_fs, "ps_fs": ps_fs, "po_fs": po_fs,
    }
    meta = dict(
        real=dict(n_legs=int(len(d)), discovery_legs=int((~d["hold"]).sum()), holdout_legs=int(d["hold"].sum()),
                  n_tickets=int(d["ticket"].nunique()), discovery_tickets=int(d.loc[~d["hold"], "ticket"].nunique()),
                  holdout_tickets=int(d.loc[d["hold"], "ticket"].nunique()), all_nhl_tickets=int(d.loc[d["all_nhl"], "ticket"].nunique()),
                  discovery_dates=int(d.loc[~d["hold"], "placed_date"].nunique()),
                  discovery_date_min=str(d.loc[~d["hold"], "placed_date"].min()),
                  discovery_date_max=str(d.loc[~d["hold"], "placed_date"].max()),
                  holdout_dates=sorted(d.loc[d["hold"], "placed_date"].unique().tolist()),
                  n_pairs=int(len(p_real)), discovery_pairs=int((~p_real["hold"]).sum()), holdout_pairs=int(p_real["hold"].sum()),
                  discovery_band_legs=int((d["band"] & ~d["hold"]).sum()),
                  holdout_band_legs=int((d["band"] & d["hold"]).sum()),
                  holdout_band_hit=float(d.loc[d["hold"] & d["band"], "hit"].mean()) if (d["hold"] & d["band"]).any() else None,
                  holdout_band_price=float(d.loc[d["hold"] & d["band"], "price"].mean()) if (d["hold"] & d["band"]).any() else None,
                  discovery_band_hit=float(d.loc[(~d["hold"]) & d["band"], "hit"].mean()),
                  discovery_band_price=float(d.loc[(~d["hold"]) & d["band"], "price"].mean())),
        kalshi=dict(n_legs=int(len(nk)), n_dates=int(nk["date"].nunique()), n_games=int(nk["game"].nunique()),
                    date_min=str(nk["date"].min()), date_max=str(nk["date"].max()),
                    leg_types=nk["leg_type"].value_counts().to_dict(),
                    stat_families=nk["stat_family"].value_counts().to_dict(),
                    n_pairs=int(len(p_ks)), holdout_rows=0),
        fs=dict(n_rows=int(len(fs)), n_main=int(len(main_fs)), n_alt=int(len(alt_fs)),
                seasons=seasons, markets=sorted(main_fs["market"].unique().tolist()),
                n_games_main=int(main_fs["gid"].nunique()),
                n_players_main=int(main_fs["player_key"].nunique()),
                price_sources=sorted(fs["price_source"].dropna().unique().tolist()),
                main_hit=float(main_fs["hit"].mean()), main_ask=float(main_fs["ask"].mean()),
                main_fair=float(main_fs["fair"].mean()),
                n_pairs_main=int(len(p_fs)), n_nested_same_side=int(len(ps_fs)),
                n_nested_opp_side=int(len(po_fs)),
                note="fs_parlay_legs NHL is book_contract; no 80-95 main band and no 2026-12-28+ holdout. Outcomes/correlation only; no ROI/EDGE claim."),
    )
    return specs, tables, meta


# ---------------------------------------------------------------------------
# scoring phases
# ---------------------------------------------------------------------------
def score_all(specs, tables):
    for spec in specs:
        table = tables[spec["table"]]
        if spec["mode"] == "leg":
            disc, folds = score_simple(table, spec["mask"], spec["cluster_col"], "leg", "disc")
            # score_simple in leg mode uses table['hit']-table['price']; for paired tables mode paired
        elif spec["mode"] == "paired":
            disc, folds = score_simple(table, spec["mask"], spec["cluster_col"], "paired", "disc")
        elif spec["mode"] == "pair":
            disc, folds = score_pair(table, spec["mask"], spec["cluster_col"], spec.get("baseline_col"), "disc")
        elif spec["mode"] == "did":
            disc, folds = score_did(table, spec["mask"], spec["cluster_col"], "disc")
        else:
            raise ValueError(spec["mode"])
        spec["disc"] = disc
        spec["folds"] = folds
        # primary metric value used for fold sign / verdict
        if spec["mode"] == "pair":
            primary_val = disc.get("corr_excess")
        else:
            primary_val = disc.get("edge")
        spec["primary_val_disc"] = primary_val
        fsame, fstab = fold_sign(primary_val, folds)
        spec["fold_same_sign"] = fsame
        spec["fold_stability"] = fstab
    return specs, tables


def score_holdout(specs, tables):
    for spec in specs:
        table = tables[spec["table"]]
        if spec["domain"] in ("kalshi_leg", "kalshi_pair", "fs_hist"):
            spec["hold"] = dict(n=0, hit=None, price=None, edge=None, corr_excess=None, p=1.0, n_clusters=0)
            continue
        if spec["mode"] == "leg":
            hold, _ = score_simple(table, spec["mask"], spec["cluster_col"], "leg", "hold")
        elif spec["mode"] == "paired":
            hold, _ = score_simple(table, spec["mask"], spec["cluster_col"], "paired", "hold")
        elif spec["mode"] == "pair":
            hold, _ = score_pair(table, spec["mask"], spec["cluster_col"], spec.get("baseline_col"), "hold")
        elif spec["mode"] == "did":
            hold, _ = score_did(table, spec["mask"], spec["cluster_col"], "hold")
        if spec["mode"] == "pair":
            hold_primary = hold.get("corr_excess")
        else:
            hold_primary = hold.get("edge")
        spec["hold"] = hold
        spec["primary_val_hold"] = hold_primary
    return specs


def apply_multiplicity_and_verdicts(specs, n_prior_family=54):
    m = len(specs)
    pvals = [spec["disc"].get("p", 1.0) if spec["disc"].get("p") is not None else 1.0 for spec in specs]
    bh_pass, qvals = bh_adjust(pvals, q=0.10)
    bonf10 = 0.10 / m if m else 1.0
    bonf05 = 0.05 / m if m else 1.0
    # price-edge p family
    pp_idx = []
    pp_vals = []
    for i, spec in enumerate(specs):
        if "p_price" in spec["disc"] and spec["disc"]["p_price"] is not None:
            pp_idx.append(i); pp_vals.append(spec["disc"]["p_price"])
    pp_pass, pp_q = bh_adjust(pp_vals, q=0.10) if pp_vals else ([], [])
    pp_map = {i: (bool(a), float(b)) for i, a, b in zip(pp_idx, pp_pass, pp_q)}
    # correlation p family
    pc_idx = []
    pc_vals = []
    for i, spec in enumerate(specs):
        if "p_corr" in spec["disc"] and spec["disc"]["p_corr"] is not None:
            pc_idx.append(i); pc_vals.append(spec["disc"]["p_corr"])
    pc_pass, pc_q = bh_adjust(pc_vals, q=0.10) if pc_vals else ([], [])
    pc_map = {i: (bool(a), float(b)) for i, a, b in zip(pc_idx, pc_pass, pc_q)}
    for i, spec in enumerate(specs):
        disc = spec["disc"]; hold = spec["hold"]
        p = pvals[i]
        disc["p_primary"] = float(p)
        disc["q_bh"] = float(qvals[i])
        disc["bh_pass"] = bool(bh_pass[i])
        disc["bonferroni_pass_10"] = bool(p <= bonf10)
        disc["bonferroni_pass_05"] = bool(p <= bonf05)
        spec["q_bh"] = float(qvals[i])
        spec["bh_pass"] = bool(bh_pass[i])
        spec["bonferroni_pass"] = bool(p <= bonf10)
        spec["bonferroni_05_pass"] = bool(p <= bonf05)
        spec["bonferroni_threshold"] = float(bonf10)
        if i in pp_map:
            spec["bh_price_pass"], spec["q_bh_price"] = pp_map[i]
        else:
            spec["bh_price_pass"], spec["q_bh_price"] = None, None
        if i in pc_map:
            spec["bh_corr_pass"], spec["q_bh_corr"] = pc_map[i]
        else:
            spec["bh_corr_pass"], spec["q_bh_corr"] = None, None
        # verdict
        n_d = disc.get("n", 0) or 0
        n_h = hold.get("n", 0) or 0
        nfolds = len([f for f in spec["folds"] if f.get("n", 0) > 0])
        fold_ok = (spec["fold_same_sign"] >= nfolds) and nfolds > 0
        dom = spec["domain"]
        if n_d < 30:
            verdict = "INCONCLUSIVE (small discovery n)"
        elif not spec["bh_pass"]:
            verdict = "NOT CONFIRMED (BH fail)"
        elif not fold_ok:
            verdict = "NOT CONFIRMED (fails fold replication)"
        elif dom in ("kalshi_leg", "kalshi_pair", "fs_hist"):
            verdict = "INCONCLUSIVE (no holdout coverage in extract)"
        elif n_h < 20:
            verdict = "INCONCLUSIVE (holdout n<20)"
        else:
            dv = spec.get("primary_val_disc")
            hv = spec.get("primary_val_hold")
            if dv is not None and hv is not None and dv != 0 and np.sign(hv) == np.sign(dv):
                verdict = "CONFIRMED"
            else:
                verdict = "NOT CONFIRMED (holdout sign flip)"
        spec["verdict"] = verdict
    return specs


# ---------------------------------------------------------------------------
# red-team diagnostics (discovery only except where noted; holdout reported separately)
# ---------------------------------------------------------------------------
def redteam_diagnostics(specs, tables, meta):
    d = tables["d"]
    out = {}
    # prior candidate no-same-game-partner diagnostics on discovery
    def leave_one_date(mask):
        disc = d[~d["hold"]]
        mm = mask[~d["hold"]]
        rows = []
        dates = sorted(disc.loc[mm, "placed_date"].unique())
        for dt in dates:
            sel = mm & (disc["placed_date"].values != dt)
            y = disc.loc[sel, "hit"].values - disc.loc[sel, "price"].values
            rows.append(float(np.mean(y)) if len(y) else None)
        return dict(loo_min=min(rows) if rows else None, loo_max=max(rows) if rows else None,
                    n_dates=len(dates), positive_dates=int(sum(1 for r in rows if r is not None and r > 0)))
    mask_np = d["band"].values & (~d["has_sg"].values)
    disc_np = d[~d["hold"] & mask_np]
    out["prior_leg_band_no_same_game_partner"] = dict(
        disc_n=int(len(disc_np)), disc_hit=float(disc_np["hit"].mean()), disc_price=float(disc_np["price"].mean()),
        disc_edge=float((disc_np["hit"] - disc_np["price"]).mean()),
        top_date_share=float(disc_np["placed_date"].value_counts().max() / len(disc_np)) if len(disc_np) else None,
        top_ticket_share=float(disc_np["ticket"].value_counts().max() / len(disc_np)) if len(disc_np) else None,
        prop_share=float(disc_np["props"].mean()) if len(disc_np) else None,
        leave_one_date=leave_one_date(mask_np),
    )
    mask_an = d["band"].values & d["all_nhl"].values
    disc_an = d[~d["hold"] & mask_an]
    out["prior_leg_band_all_nhl_ticket"] = dict(
        disc_n=int(len(disc_an)), disc_hit=float(disc_an["hit"].mean()) if len(disc_an) else None,
        disc_price=float(disc_an["price"].mean()) if len(disc_an) else None,
        disc_edge=float((disc_an["hit"] - disc_an["price"]).mean()) if len(disc_an) else None,
        top_date_share=float(disc_an["placed_date"].value_counts().max() / len(disc_an)) if len(disc_an) else None,
        top_ticket_share=float(disc_an["ticket"].value_counts().max() / len(disc_an)) if len(disc_an) else None,
        prop_share=float(disc_an["props"].mean()) if len(disc_an) else None,
        leave_one_date=leave_one_date(mask_an),
    )
    # FS same-player prior CONFIRMED red-team: season-market q, player-specific q, fair, ask
    p_fs = tables["p_fs"]
    # rebuild small player-keyed yes-only dataset for player clustering/LOO
    # from main pairs mask yes same-player diff-market (we need player id; rebuild from FS quickly via tables? 
    # Use p_fs for means/p but player cluster p n/a here; compute player-level via separate load? 
    # p_fs lacks player string; we compute player-level LOO/cluster in a compact helper using fs input.
    fs, seasons = load_fs_nhl()
    main = fs[(fs["alt_dist"] == 0) & (fs["side"] == "YES")].copy()
    # season-market q (prior null) and player-season-market q
    q_sm = main.groupby(["season", "market"], observed=True)["hit"].transform("mean")
    q_psm = main.groupby(["player_key", "season", "market"], observed=True)["hit"].transform("mean")
    main["q_sm"] = q_sm; main["q_psm"] = q_psm
    rows = []
    for gid, g in main.groupby("gid", sort=False):
        if len(g) < 2:
            continue
        ii, jj = np.triu_indices(len(g), k=1)
        same_player = g["player_key"].values[ii] == g["player_key"].values[jj]
        same_market = g["market"].values[ii] == g["market"].values[jj]
        mm = same_player & (~same_market)
        if not mm.any():
            continue
        gi = g.iloc[ii[mm]]; gj = g.iloc[jj[mm]]
        rows.append(pd.DataFrame(dict(
            gid=gid, season=g["season"].values[0], player=gi["player_key"].values,
            both=gi["hit"].values * gj["hit"].values,
            exp_q=gi["q_sm"].values * gj["q_sm"].values,
            exp_pq=gi["q_psm"].values * gj["q_psm"].values,
            exp_fair=gi["fair"].values * gj["fair"].values,
            exp_ask=gi["ask"].values * gj["ask"].values,
            hi=gi["hit"].values, hj=gj["hit"].values,
        )))
    pf = pd.concat(rows, ignore_index=True)
    pi, pj = float(pf["hi"].mean()), float(pf["hj"].mean())
    phi = float((pf["both"].mean() - pi * pj) / math.sqrt(max(pi * (1 - pi) * pj * (1 - pj), 1e-12)))
    def cp(vals, cl):
        return cluster_stats(vals, cl)
    top_players = pf.groupby("player").size().sort_values(ascending=False)
    loo = []
    for pl in top_players.index[:20]:
        s = pf[pf["player"] != pl]
        loo.append(float((s["both"] - s["exp_fair"]).mean()))
    per_season = []
    for s, g in pf.groupby("season"):
        per_season.append(dict(season=s, n=int(len(g)),
                               both=float(g["both"].mean()),
                               excess_vs_q=float((g["both"] - g["exp_q"]).mean()),
                               excess_vs_pq=float((g["both"] - g["exp_pq"]).mean()),
                               excess_vs_fair=float((g["both"] - g["exp_fair"]).mean()),
                               excess_vs_ask=float((g["both"] - g["exp_ask"]).mean())))
    out["prior_fs_main_same_player_diff_market"] = dict(
        n=int(len(pf)), players=int(pf["player"].nunique()), games=int(pf["gid"].nunique()),
        both=float(pf["both"].mean()), exp_season_market_q=float(pf["exp_q"].mean()),
        exp_player_season_market_q=float(pf["exp_pq"].mean()),
        exp_fair=float(pf["exp_fair"].mean()), exp_ask=float(pf["exp_ask"].mean()),
        excess_vs_q=float((pf["both"] - pf["exp_q"]).mean()),
        excess_vs_pq=float((pf["both"] - pf["exp_pq"]).mean()),
        excess_vs_fair=float((pf["both"] - pf["exp_fair"]).mean()),
        excess_vs_ask=float((pf["both"] - pf["exp_ask"]).mean()),
        p_vs_q_gid=float(cp(pf["both"] - pf["exp_q"], pf["gid"])["p"]),
        p_vs_pq_gid=float(cp(pf["both"] - pf["exp_pq"], pf["gid"])["p"]),
        p_vs_pq_player=float(cp(pf["both"] - pf["exp_pq"], pf["player"])["p"]),
        p_vs_fair_gid=float(cp(pf["both"] - pf["exp_fair"], pf["gid"])["p"]),
        p_vs_fair_player=float(cp(pf["both"] - pf["exp_fair"], pf["player"])["p"]),
        phi=phi,
        top5_player_share=float(top_players.head(5).sum() / len(pf)),
        top10_player_share=float(top_players.head(10).sum() / len(pf)),
        loo_top20_player_excess_vs_fair_min=min(loo) if loo else None,
        loo_top20_player_excess_vs_fair_max=max(loo) if loo else None,
        per_season=per_season,
    )
    # real pair diagnostics: same-game vs cross-game band all & props
    p_real = tables["p_real"]
    def pair_diag(mask, label):
        sub = p_real[mask & (~p_real["hold"].values)]
        n = len(sub)
        if n == 0:
            return dict(label=label, n=0)
        pi = float(sub["hi"].mean()); pj = float(sub["hj"].mean())
        hit = float(sub["hit_both"].mean()); price = float(sub["price_prod"].mean())
        return dict(label=label, n=int(n), hit=hit, price=price, edge=float(hit - price),
                    corr_excess=float(hit - pi * pj), phi=float((hit - pi * pj) / math.sqrt(max(pi * (1 - pi) * pj * (1 - pj), 1e-12))),
                    p_price=float(cp(sub["hit_both"] - sub["price_prod"], sub["placed_date"])["p"]),
                    p_corr=float(cp(sub["hit_both"] - pi * pj, sub["placed_date"])["p"]))
    sg = p_real["same_game_diff_player"].values; bb = p_real["both_band"].values
    out["real_pair_diagnostics"] = [
        pair_diag(sg & bb, "same_game_diff_player_band"),
        pair_diag((~p_real["same_game"].values) & bb, "cross_game_band"),
        pair_diag(sg & bb & p_real["props_both"].values, "same_game_diff_player_band_props"),
        pair_diag((~p_real["same_game"].values) & bb & p_real["props_both"].values, "cross_game_band_props"),
    ]
    # matched counts
    out["matched_counts"] = dict(
        no_partner_discovery=int((~tables["mt_np"]["hold"].astype(bool)).sum()) if len(tables["mt_np"]) else 0,
        all_nhl_discovery=int((~tables["mt_a"]["hold"].astype(bool)).sum()) if len(tables["mt_a"]) else 0,
        within_ticket_discovery=int((~tables["mt_wt"]["hold"].astype(bool)).sum()) if len(tables["mt_wt"]) else 0,
    )
    return out


def conv(o):
    if isinstance(o, dict):
        return {k: conv(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [conv(v) for v in o]
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
        return None
    if isinstance(o, (np.ndarray,)):
        return o.tolist()
    return o


def main():
    specs, tables, meta = build_specs()
    specs, tables = score_all(specs, tables)
    n_prior = 54
    # freeze rules here (all discovery metrics + variant list + masks fixed before holdout scoring)
    specs = score_holdout(specs, tables)
    specs = apply_multiplicity_and_verdicts(specs, n_prior_family=n_prior)
    rtd = redteam_diagnostics(specs, tables, meta)
    m = len(specs)
    variant_counts = {}
    for s in specs:
        variant_counts[s["domain"]] = variant_counts.get(s["domain"], 0) + 1
    summary = dict(
        lane="GB200-012_nhl_D_correlation_R2",
        sport="NHL",
        generated_utc=pd.Timestamp.utcnow().isoformat(),
        decision_rule=dict(
            holdout_start=HOLD_DATE,
            band="0.80 <= price <= 0.95 for leg/ticket rules; pair rules use stated masks",
            bh_q=0.10,
            cluster_unit_real="placed_date",
            cluster_unit_kalshi="date",
            cluster_unit_fs="gid",
            folds="3 discovery date folds (by leg count) for real/Kalshi; 3 seasons for FS",
            verdict_rule=(
                "CONFIRMED = discovery n>=30 + BH q=0.10 pass + all valid folds same sign + "
                "holdout n>=20 + same-sign holdout primary metric; NOT CONFIRMED = BH fail, fold fail, or holdout sign flip; "
                "INCONCLUSIVE = small discovery n, holdout n<20, or no holdout coverage (FS/Kalshi). "
                "Pair primary metric = correlation excess vs empirical independence (or stated baseline); "
                "leg/ticket/paired primary = hit-price edge or paired residual diff."
            ),
        ),
        variant_count=m,
        variant_counts=variant_counts,
        prior_lane_variant_count=n_prior,
        cumulative_lane_variant_count=n_prior + m,
        bonferroni_threshold_10=0.10 / m if m else None,
        bonferroni_threshold_05=0.05 / m if m else None,
        cumulative_bonferroni_threshold_10=0.10 / (n_prior + m) if (n_prior + m) else None,
        meta=meta,
        redteam_diagnostics=rtd,
        variants=specs,
    )
    summary = conv(summary)
    for v in summary["variants"]:
        v.pop("mask", None)
    (OUT_DIR / "d_corr_r2_result.json").write_text(json.dumps(summary, indent=1))
    with open(OUT_DIR / "d_corr_r2_ledger.jsonl", "w") as f:
        for v in summary["variants"]:
            f.write(json.dumps(v) + "\n")
    # compact CSV summary
    rows = []
    for v in summary["variants"]:
        d = v["disc"]; h = v["hold"]
        rows.append(dict(
            variant_id=v["id"], domain=v["domain"], sport=v["sport"], label=v["label"],
            primary_metric=v.get("primary_metric"),
            disc_n=d.get("n"), disc_hit=d.get("hit"), disc_price=d.get("price"),
            disc_edge=d.get("edge"), disc_corr_excess=d.get("corr_excess"),
            disc_p=d.get("p"), disc_q_bh=v.get("q_bh"), bh_pass=v.get("bh_pass"),
            bonferroni_pass=v.get("bonferroni_pass"),
            fold_stability=v.get("fold_stability"),
            hold_n=h.get("n"), hold_hit=h.get("hit"), hold_price=h.get("price"),
            hold_edge=h.get("edge"), hold_corr_excess=h.get("corr_excess"),
            hold_p=h.get("p"), verdict=v.get("verdict"),
        ))
    pd.DataFrame(rows).to_csv(OUT_DIR / "d_corr_r2_ledger.csv", index=False)

    # compact console summary only
    print("VARIANT_COUNTS", json.dumps(variant_counts), "TOTAL", m)
    print("REAL_META", json.dumps(summary["meta"]["real"]))
    print("KALSHI_META", json.dumps(summary["meta"]["kalshi"]))
    print("FS_META", json.dumps(summary["meta"]["fs"]))
    vc = {}
    for v in summary["variants"]:
        key = v["verdict"].split(" (")[0]
        vc[key] = vc.get(key, 0) + 1
    print("VERDICT_COUNTS", vc)
    print("BH_PASS", sum(1 for v in summary["variants"] if v.get("bh_pass")),
          "BONF_10", sum(1 for v in summary["variants"] if v.get("bonferroni_pass")),
          "BONF_05", sum(1 for v in summary["variants"] if v.get("bonferroni_05_pass")))
    print("\nTOP VARIANTS BY DISCOVERY P (primary):")
    for v in sorted(summary["variants"], key=lambda x: (x["disc"].get("p") is None, x["disc"].get("p") or 1))[:25]:
        d = v["disc"]; h = v["hold"]
        pv = d.get("p")
        pstr = "None" if pv is None else format(pv, ".2e")
        hv = d.get("hit"); ed = d.get("edge"); co = d.get("corr_excess")
        qv = v.get("q_bh")
        print(f"{v['id']:56s} {v['domain']:13s} n={str(d.get('n')):>6} hit={hv if hv is None else round(hv,4)} "
              f"edge={ed if ed is None else round(ed,4)} corr={co if co is None else round(co,4)} "
              f"p={pstr} q={qv if qv is None else round(qv,3)} "
              f"fold={v.get('fold_stability')} hn={h.get('n')} | {v['verdict']}")
    print("\nREDTEAM_DIAG", json.dumps(summary["redteam_diagnostics"], indent=1)[:6000])
    print("DONE")


if __name__ == "__main__":
    main()
