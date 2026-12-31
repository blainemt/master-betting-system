#!/usr/bin/env python3
"""GB200-025-R3 NFL A_band_situations refill pass 3.

Research only. Read-only inputs. NFL only, never pooled with other sports.
New variants + red-team of prior GB200-025 candidates.
Holdout (placed_date >= 2026-12-28) is not used for selection; only frozen new
U1 candidates + pre-registered red-team U1 rules are scored once on holdout at the end.
"""
import json, os, math, datetime
import numpy as np
import pandas as pd

BASE = "/workspace/master-betting/research/gb200_zero_miss"
INP = os.path.join(BASE, "inputs")
OUT = "/workspace/master-betting/research/freebuff_runs/gb200_025_r3_work/out"
RNG_SEED = 20261230
B = 2000
HOLDOUT_START = "2026-12-28"
HOLD_MIN_N = 10
DISC_MIN_N = 20
BH_Q = 0.10

os.makedirs(OUT, exist_ok=True)


def wilson(hits, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = hits / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def boot_p(d, clusters, B=B):
    d = np.asarray(d, dtype=float)
    clusters = np.asarray(clusters)
    if len(d) == 0:
        return float("nan")
    uniq, inv = np.unique(clusters, return_inverse=True)
    k = len(uniq)
    if k < 2:
        return float("nan")
    sums = np.bincount(inv, weights=d, minlength=k)
    cnts = np.bincount(inv, minlength=k).astype(float)
    rng = np.random.default_rng(RNG_SEED + k * 1009 + len(d))
    idx = rng.integers(0, k, size=(B, k))
    boot = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    p_lo = (np.sum(boot <= 0) + 1) / (B + 1)
    p_hi = (np.sum(boot >= 0) + 1) / (B + 1)
    return float(min(1.0, 2 * min(p_lo, p_hi)))


def assign_folds(dates, n_folds=3):
    s = pd.Series(dates)
    vc = s.value_counts()
    ud = sorted(vc.index.tolist())
    total = len(s)
    folds, cum = {}, 0
    for d in ud:
        f = min(n_folds - 1, int(cum / total * n_folds))
        folds[d] = f
        cum += vc[d]
    return folds


def eval_cell(df, mask, price_col, cluster_col, fold_col):
    sub = df[mask]
    n = int(len(sub))
    rec = dict(n=n)
    if n == 0:
        return rec
    hits = float(sub["hit"].sum())
    hit = hits / n
    price = float(sub[price_col].mean())
    edge = hit - price
    lo, hi = wilson(hits, n)
    p = boot_p(sub["hit"].values - sub[price_col].values, sub[cluster_col].values)
    rec.update(dict(
        hit=hit, price=price, edge=edge, p_boot=p,
        wilson_lo=lo, wilson_hi=hi,
        dates=int(sub["_date"].nunique()),
        games=int(sub[cluster_col].nunique()),
    ))
    folds_tested = 0
    folds_same = 0
    if fold_col in sub.columns:
        for f in sorted(sub[fold_col].dropna().unique()):
            sf = sub[sub[fold_col] == f]
            if len(sf) >= 10:
                ef = sf["hit"].mean() - sf[price_col].mean()
                folds_tested += 1
                if ef * edge > 0:
                    folds_same += 1
    rec.update(dict(folds_tested=folds_tested, folds_same_sign=folds_same))
    return rec


def bh_adjust(pvals, q=BH_Q):
    n = len(pvals)
    order = np.argsort(pvals, kind="mergesort")
    ps = np.asarray(pvals)[order]
    qs = np.empty(n)
    prev = 1.0
    for i in range(n - 1, -1, -1):
        val = min(prev, ps[i] * n / (i + 1))
        qs[i] = val
        prev = val
    out = np.empty(n)
    out[order] = qs
    return out


# ---------------- U1: real distinct NFL ticket legs 0.80-0.95 ----------------
def build_u1():
    rd = pd.read_parquet(os.path.join(INP, "real_distinct_legs.parquet"))
    n = rd[rd["sport"].astype(str).str.upper() == "NFL"].copy()
    n = n[(n["price"] >= 0.80) & (n["price"] <= 0.95)].copy()
    n["_date"] = n["placed_date"].astype(str)
    n["_price"] = n["price"]
    n["_cluster"] = n["game_key"].fillna(n["market_ticker"].astype(str))
    n["_holdout"] = ((n["is_holdout"] == 1) | (n["_date"] >= HOLDOUT_START)).astype(int)
    assert (n["is_holdout"] == n["_holdout"]).all(), "holdout flag mismatch"

    disc = n[n["_holdout"] == 0].copy()
    folds = assign_folds(disc["_date"].tolist(), 3)
    n["_fold"] = n["_date"].map(folds)

    n["_live"] = np.where(n["live"].isna(), "unknown",
                          np.where(n["live"].astype(str).str.lower() == "true", "live", "pregame"))
    n["_side"] = n["side"].astype(str).str.lower()
    n["_mtype"] = n["mtype"].astype(str)
    n["_prot"] = n["prot"].astype(bool)
    n["_has_model"] = n["model_p"].notna()
    n["_has_cal"] = n["cal_p"].notna()
    n["_gap"] = n["model_p"] - n["price"]
    n["_calgap"] = n["cal_p"] - n["price"]
    n["_cal_ge"] = n["_has_cal"] & (n["_calgap"] >= 0)
    n["_cal_lt"] = n["_has_cal"] & (n["_calgap"] < 0)
    n["_is_prop"] = n["_mtype"].str.startswith("prop")
    n["_tix"] = n["n_tickets"].fillna(1)
    lead = n["lead_h"]
    price = n["price"]
    side = n["_side"]
    live = n["_live"]
    prot = n["_prot"]
    conds = [
        # cal_p situations (new: prior passes only tested cal_gap bands)
        ("cal_p present & side=no", n["_has_cal"] & (side == "no")),
        ("cal_p present & side=yes", n["_has_cal"] & (side == "yes")),
        ("cal_p>=price & side=no", n["_cal_ge"] & (side == "no")),
        ("cal_p<price & side=no", n["_cal_lt"] & (side == "no")),
        ("cal_p>=price & price>=0.90", n["_cal_ge"] & (price >= 0.90)),
        # red-team of pregame NO >= 0.90 lead
        ("live=pregame & side=no & price>=0.90 & prot=false",
         (live == "pregame") & (side == "no") & (price >= 0.90) & (~prot)),
        ("live=pregame & side=no & price>=0.90 & n_tickets>=2",
         (live == "pregame") & (side == "no") & (price >= 0.90) & (n["_tix"] >= 2)),
        ("live=pregame & side=no & price>=0.90 & model_p present",
         (live == "pregame") & (side == "no") & (price >= 0.90) & n["_has_model"]),
        ("live=pregame & side=no & price>=0.90 & mtype=prop",
         (live == "pregame") & (side == "no") & (price >= 0.90) & n["_is_prop"]),
        ("live=pregame & side=yes & prot=false",
         (live == "pregame") & (side == "yes") & (~prot)),
        # red-team of protected YES miss
        ("prot=true & live=pregame & price>=0.90", prot & (live == "pregame") & (price >= 0.90)),
        ("prot=true & live=not_pregame", prot & (live != "pregame")),
        ("prot=true & mtype=prop_recyds & price<0.90",
         prot & (n["_mtype"] == "prop_recyds") & (price < 0.90)),
        # finer price split of pregame NO lead
        ("live=pregame & side=no & price=0.90-0.92",
         (live == "pregame") & (side == "no") & (price >= 0.90) & (price <= 0.92)),
        ("live=pregame & side=no & price>=0.93",
         (live == "pregame") & (side == "no") & (price >= 0.93)),
        # live-state confound check
        ("side=no & prot=false & price>=0.90", (side == "no") & (~prot) & (price >= 0.90)),
        ("model_p missing & side=no & live=pregame",
         (~n["_has_model"]) & (side == "no") & (live == "pregame")),
    ]
    return n, conds


# ---------------- U2: real Kalshi 85-95 pregame NFL ----------------
def build_u2():
    kl = pd.read_csv(os.path.join(INP, "kalshi_legs_85_95.csv.gz"))
    k = kl[kl["sport"].astype(str).str.upper() == "NFL"].copy()
    k = k[(k["ask"] >= 0.85) & (k["ask"] <= 0.95)].copy()
    k["hit"] = k["outcome_hit"].astype(int)
    k["_date"] = k["date"].astype(str)
    k["_price"] = k["ask"]
    k["_cluster"] = k["game"].fillna(k["kalshi_ticker"].astype(str))
    k["_holdout"] = 0
    assert k["_date"].max() < HOLDOUT_START, "U2 unexpectedly has holdout-dated rows"
    folds = assign_folds(k["_date"].tolist(), 3)
    k["_fold"] = k["_date"].map(folds)

    tok = k["kalshi_ticker"].str.split("-").str[0]
    k["_series"] = tok
    k["_side"] = k["side"].astype(str).str.lower()
    k["_leg_type"] = k["leg_type"].astype(str)
    k["_ask"] = k["ask"]
    qm = k["quote_minutes_before_start"]
    w = (k["ask"] - k["bid"]) * 100.0
    k["_width"] = w
    k["_month"] = k["_date"].str[5:7]

    # New crowding / context features (computed within the NFL 85-95 pregame extract)
    k["_game_legs"] = k.groupby("game")["side"].transform("size")
    k["_player_legs"] = k.groupby([k["game"], k["player"].fillna("_")])["side"].transform("size")
    k["_slate_games"] = k.groupby("_date")["game"].transform("nunique")
    k["_game_med_ask"] = k.groupby("game")["ask"].transform("median")
    k["_ask_above_game_med"] = k["ask"] > k["_game_med_ask"]

    ser = k["_series"]
    side = k["_side"]
    ask = k["_ask"]
    lt = k["_leg_type"]
    conds = [
        # ---- red-team zone A: player-YES yardage markets ----
        ("series=KXNFLRECYDS & side=yes & quote_time>20m",
         (ser == "KXNFLRECYDS") & (side == "yes") & (qm > 20)),
        ("series=KXNFLRECYDS & side=yes & quote_time>=15m",
         (ser == "KXNFLRECYDS") & (side == "yes") & (qm >= 15)),
        ("series=KXNFLRECYDS & side=yes & quote_time<=15m",
         (ser == "KXNFLRECYDS") & (side == "yes") & (qm <= 15)),
        ("series=KXNFLRECYDS & side=yes & ask<=0.89 & quote_time>=20m",
         (ser == "KXNFLRECYDS") & (side == "yes") & (ask <= 0.89) & (qm >= 20)),
        ("series=KXNFLRECYDS & side=yes & quote_time>=20m & quote_width<=1c",
         (ser == "KXNFLRECYDS") & (side == "yes") & (qm >= 20) & (w <= 1.05)),
        ("series=KXNFLRECYDS & side=yes & quote_time>=20m & month>=Nov",
         (ser == "KXNFLRECYDS") & (side == "yes") & (qm >= 20) & (k["_month"] >= "11")),
        ("series=KXNFLRECYDS & side=yes & quote_time>=20m & ask<=0.89 & quote_width<=1c",
         (ser == "KXNFLRECYDS") & (side == "yes") & (qm >= 20) & (ask <= 0.89) & (w <= 1.05)),
        ("series=KXNFLPASSYDS & side=yes & quote_time>20m",
         (ser == "KXNFLPASSYDS") & (side == "yes") & (qm > 20)),
        ("series=KXNFLPASSYDS & side=yes & quote_time>=15m",
         (ser == "KXNFLPASSYDS") & (side == "yes") & (qm >= 15)),
        ("series=KXNFLPASSYDS & side=yes & quote_time<=15m",
         (ser == "KXNFLPASSYDS") & (side == "yes") & (qm <= 15)),
        ("series=KXNFLPASSYDS & side=yes & quote_time>=20m & quote_width<=1c",
         (ser == "KXNFLPASSYDS") & (side == "yes") & (qm >= 20) & (w <= 1.05)),
        ("series=KXNFLPASSYDS & side=yes & quote_time>=20m & ask<=0.90",
         (ser == "KXNFLPASSYDS") & (side == "yes") & (qm >= 20) & (ask <= 0.90)),
        ("series=KXNFLPASSYDS & side=yes & quote_time>=20m & month>=Nov",
         (ser == "KXNFLPASSYDS") & (side == "yes") & (qm >= 20) & (k["_month"] >= "11")),
        ("leg_type=player_yes & quote_time>=20m", (lt == "player_yes") & (qm >= 20)),
        ("leg_type=player_yes & quote_time>=20m & quote_width<=1c",
         (lt == "player_yes") & (qm >= 20) & (w <= 1.05)),
        ("leg_type=player_yes & quote_time>=20m & ask<=0.89",
         (lt == "player_yes") & (qm >= 20) & (ask <= 0.89)),
        # ---- red-team zone B: 30m cluster, NO legs, quote-time x side ----
        ("quote_at_30m & side=no", (qm.round(2) == 30.0) & (side == "no")),
        ("quote_at_30m & side=yes", (qm.round(2) == 30.0) & (side == "yes")),
        ("quote_at_30m & side=no & ask>=0.91", (qm.round(2) == 30.0) & (side == "no") & (ask >= 0.91)),
        ("quote_at_30m & ask>=0.91", (qm.round(2) == 30.0) & (ask >= 0.91)),
        ("side=no & quote_time>=20m", (side == "no") & (qm >= 20)),
        ("side=no & quote_time<=10m", (side == "no") & (qm <= 10)),
        ("side=no & ask>=0.90 & quote_time>=20m",
         (side == "no") & (ask >= 0.90) & (qm >= 20)),
        ("side=no & ask>=0.90 & quote_width<=1c",
         (side == "no") & (ask >= 0.90) & (w <= 1.05)),
        ("side=no & ask>=0.90 & quote_width>=2c",
         (side == "no") & (ask >= 0.90) & (w >= 1.95)),
        ("side=no & quote_width>=3c", (side == "no") & (w >= 2.95)),
        ("side=no & ask>=0.91 & quote_time>=20m",
         (side == "no") & (ask >= 0.91) & (qm >= 20)),
        ("side=yes & leg_type=player_yes & quote_width>=2c",
         (side == "yes") & (lt == "player_yes") & (w >= 1.95)),
        ("side=yes & month>=Nov", (side == "yes") & (k["_month"] >= "11")),
        ("side=yes & month<=Oct", (side == "yes") & (k["_month"] <= "10")),
        ("series=KXNFLREC & side=no & quote_time>=20m",
         (ser == "KXNFLREC") & (side == "no") & (qm >= 20)),
        ("series=KXNFLREC & side=no & quote_time<=10m",
         (ser == "KXNFLREC") & (side == "no") & (qm <= 10)),
        ("series=KXNFLRECYDS & side=no & quote_time>=20m",
         (ser == "KXNFLRECYDS") & (side == "no") & (qm >= 20)),
        ("series=KXNFLRSHYDS & side=no & quote_time>=20m",
         (ser == "KXNFLRSHYDS") & (side == "no") & (qm >= 20)),
        # ---- zone C: new crowding / context situations ----
        ("game_legs>=70 & side=no", (k["_game_legs"] >= 70) & (side == "no")),
        ("game_legs<=15 & side=no", (k["_game_legs"] <= 15) & (side == "no")),
        ("game_legs>=70 & side=yes", (k["_game_legs"] >= 70) & (side == "yes")),
        ("player_legs>=6", k["_player_legs"] >= 6),
        ("player_legs<=4 & side=no", (k["_player_legs"] <= 4) & (side == "no")),
        ("slate_games>=4", k["_slate_games"] >= 4),
        ("slate_games>=4 & side=no", (k["_slate_games"] >= 4) & (side == "no")),
        ("ask_above_game_median & side=no", k["_ask_above_game_med"] & (side == "no")),
        ("ask_above_game_median & side=yes", k["_ask_above_game_med"] & (side == "yes")),
    ]
    return k, conds


# ---------------- U3: fs_parlay_legs NFL 0.80-0.95 book_contract (supporting) ----------------
def build_u3():
    cols = ["sport", "season", "date", "gid", "market", "side", "ask", "hit", "price_source",
            "fair", "line", "alt_dist", "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te",
            "f_wind", "f_temp", "f_rest", "f_abs_spread", "f_total", "f_implied",
            "f_snap", "f_route", "f_target_share", "f_wopr", "f_ewm5_usage", "f_ewm5_stat",
            "f_line_vs_modal"]
    fs = pd.read_parquet(os.path.join(INP, "fs_parlay_legs.parquet"), columns=cols)
    f = fs[(fs["sport"].astype(str).str.upper() == "NFL") &
           (fs["ask"] >= 0.80) & (fs["ask"] <= 0.95)].copy()
    del fs
    f["_date"] = f["date"].astype(str)
    f["_price"] = f["ask"]
    f["_cluster"] = f["gid"].astype(str)
    f["_holdout"] = 0
    assert f["_date"].max() < HOLDOUT_START, "U3 unexpectedly has holdout-dated rows"
    folds = assign_folds(f["_date"].tolist(), 3)
    f["_fold"] = f["_date"].map(folds)
    f["_side"] = f["side"].astype(str).str.lower()
    f["_market"] = f["market"].astype(str)

    for col, nm in [("f_snap", "_snap_b"), ("f_route", "_route_b"), ("f_target_share", "_tgt_b"),
                    ("f_wopr", "_wopr_b"), ("f_ewm5_usage", "_use_b"), ("f_ewm5_stat", "_ewm_b")]:
        q1, q2 = f[col].quantile([1 / 3, 2 / 3]).tolist()
        f[nm] = np.where(f[col] <= q1, "low", np.where(f[col] <= q2, "mid", "high"))

    m = f["_market"]
    s = f["_side"]
    conds = [
        ("rest<=6d & side=no", (f["f_rest"] <= 6) & (s == "no")),
        ("rest=7d & side=no", (f["f_rest"] == 7) & (s == "no")),
        ("abs_spread<=3 & side=yes", (f["f_abs_spread"] <= 3) & (s == "yes")),
        ("abs_spread>=7 & side=no", (f["f_abs_spread"] >= 7) & (s == "no")),
        ("abs_spread<=3 & side=yes & market=player_reception_yds",
         (f["f_abs_spread"] <= 3) & (s == "yes") & (m == "player_reception_yds")),
        ("wind<=5 & side=no", (f["f_wind"] <= 5) & (s == "no")),
        ("wind>10 & side=no", (f["f_wind"] > 10) & (s == "no")),
        ("temp<=50 & side=no", (f["f_temp"] <= 50) & (s == "no")),
        ("role_snap=mid & side=no", (f["_snap_b"] == "mid") & (s == "no")),
        ("role_route=high & side=no", (f["_route_b"] == "high") & (s == "no")),
        ("role_wopr=high & side=yes", (f["_wopr_b"] == "high") & (s == "yes")),
        ("role_ewm5_usage=high & side=no", (f["_use_b"] == "high") & (s == "no")),
        ("alt_dist<=2 & side=no", (f["alt_dist"] <= 2) & (s == "no")),
        ("alt_dist>10 & side=no", (f["alt_dist"] > 10) & (s == "no")),
        ("implied>=24.5 & side=no", (f["f_implied"] >= 24.5) & (s == "no")),
        ("line_vs_modal<=1 & side=yes", (f["f_line_vs_modal"] <= 1) & (s == "yes")),
    ]
    return f, conds


def score_discovery(df, conds, universe, price_col):
    disc = df[df["_holdout"] == 0].copy()
    rows = []
    for i, (rule, mask) in enumerate(conds, start=1):
        md = mask.reindex(disc.index).fillna(False)
        rec = eval_cell(disc, md, price_col, "_cluster", "_fold")
        rows.append(dict(
            variant_id=f"R3-{universe}-{i:02d}", universe=universe, sport="NFL", rule=rule,
            disc_n=rec["n"], disc_hit=rec.get("hit"), disc_price=rec.get("price"),
            disc_edge=rec.get("edge"), disc_p_boot=rec.get("p_boot"),
            wilson_lo=rec.get("wilson_lo"), wilson_hi=rec.get("wilson_hi"),
            dates=rec.get("dates"), games=rec.get("games"),
            folds_tested=rec.get("folds_tested"), folds_same_sign=rec.get("folds_same_sign"),
        ))
    return rows


def score_holdout(df, conds, price_col, wanted_rules):
    hold = df[df["_holdout"] == 1].copy()
    out = {}
    for rule, mask in conds:
        if rule not in wanted_rules:
            continue
        mh = mask.reindex(hold.index).fillna(False)
        rec = eval_cell(hold, mh, price_col, "_cluster", "_fold")
        out[rule] = dict(hold_n=rec["n"], hold_hit=rec.get("hit"), hold_price=rec.get("price"),
                         hold_edge=rec.get("edge"), hold_dates=rec.get("dates"))
    return out


def univ_baseline(df, price_col):
    d = df[df["_holdout"] == 0]
    h = df[df["_holdout"] == 1]
    r = dict(
        disc_n=int(len(d)),
        disc_hit=float(d["hit"].mean()) if len(d) else None,
        disc_price=float(d[price_col].mean()) if len(d) else None,
        disc_dates=int(d["_date"].nunique()),
        disc_games=int(d["_cluster"].nunique()),
        hold_n=int(len(h)),
        hold_hit=float(h["hit"].mean()) if len(h) else None,
        hold_price=float(h[price_col].mean()) if len(h) else None,
        hold_dates=int(h["_date"].nunique()),
        hold_games=int(h["_cluster"].nunique()),
    )
    if r["disc_hit"] is not None:
        r["disc_edge"] = r["disc_hit"] - r["disc_price"]
    if r["hold_hit"] is not None:
        r["hold_edge"] = r["hold_hit"] - r["hold_price"]
    return r


def loo_date_diag(df, mask, price_col):
    d = df[df["_holdout"] == 0]
    m = mask.reindex(d.index).fillna(False)
    sub = d[m]
    if len(sub) == 0:
        return {}
    dates = sorted(sub["_date"].unique())
    edges = []
    for dt in dates:
        s2 = sub[sub["_date"] != dt]
        if len(s2) >= 10:
            edges.append((dt, float(s2["hit"].mean() - s2[price_col].mean())))
    if not edges:
        return {}
    vals = [e for _, e in edges]
    return dict(
        loo_min=round(min(vals) * 100, 2), loo_max=round(max(vals) * 100, 2),
        n_dates=len(dates), dates_removed=len(edges),
    )


def concentration_diag(df, mask, price_col, group_col, top_k=5):
    d = df[df["_holdout"] == 0]
    m = mask.reindex(d.index).fillna(False)
    sub = d[m].copy()
    if len(sub) == 0:
        return {}
    sub["_e"] = sub["hit"] - sub[price_col]
    g = sub.groupby(group_col).agg(n=("_e", "size"), edge=("_e", "mean"), contrib=("_e", "sum"))
    g = g.sort_values("n", ascending=False)
    top_players = [dict(name=str(idx), n=int(r.n), edge=round(float(r.edge) * 100, 2))
                   for idx, r in g.head(top_k).iterrows()]
    base = float(sub["_e"].mean())
    if len(g) > 1:
        drop_idx = g["contrib"].idxmax()
        rest = sub[sub[group_col] != drop_idx]
        after = float(rest["_e"].mean()) if len(rest) else float("nan")
        # leave-one-date-out for dates
    else:
        after = float("nan")
    return dict(overall_edge_pp=round(base * 100, 2),
                drop_top_contrib_group_edge_pp=round(after * 100, 2),
                top_groups=top_players)


def main():
    res = []
    u1, c1 = build_u1()
    res += score_discovery(u1, c1, "U1", "_price")
    u2, c2 = build_u2()
    res += score_discovery(u2, c2, "U2", "_price")
    u3, c3 = build_u3()
    res += score_discovery(u3, c3, "U3", "_price")

    # Guard: no identical rule label to prior GB200-025 variants.
    prior_rules = set()
    for p in ["/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-025_work/gb200_025_final_ledger.csv",
              "/workspace/master-betting/research/freebuff_runs/gb200_025_r1_work/out/r1_final_ledger.csv",
              "/workspace/master-betting/research/freebuff_runs/gb200_025_r2_work/out/r2_final_ledger.csv"]:
        prior_rules |= set(pd.read_csv(p)["rule"].astype(str).tolist())
    dupes = sorted({r["rule"] for r in res} & prior_rules)
    assert not dupes, f"duplicate rule labels vs prior ledgers: {dupes}"

    led = pd.DataFrame(res)
    N = len(led)
    p = led["disc_p_boot"].fillna(1.0).values
    led["bh_q"] = bh_adjust(p, BH_Q)
    led["bh_pass"] = led["bh_q"] <= BH_Q
    led["bonf_pass"] = led["disc_p_boot"] <= (0.05 / N)
    led["direction"] = np.where(led["disc_edge"] >= 0, "KEEP", "AVOID")
    qualified = (
        (led["disc_n"] >= DISC_MIN_N) &
        led["bh_pass"] &
        (led["folds_tested"] >= 2) &
        (led["folds_same_sign"] >= 2) &
        (led["folds_same_sign"] >= led["folds_tested"] * 0.5)
    )
    led["disc_qualified"] = qualified
    # Pre-registered U1 red-team rules (fixed before holdout scoring)
    prereg_rules = {
        "live=pregame & side=no & price>=0.90 & prot=false",
        "live=pregame & side=no & price=0.90-0.92",
        "live=pregame & side=no & price>=0.93",
        "side=no & prot=false & price>=0.90",
        "prot=true & live=pregame & price>=0.90",
        "prot=true & live=not_pregame",
    }
    led["prereg_redteam"] = (led["universe"] == "U1") & led["rule"].isin(prereg_rules)
    led["frozen_candidate"] = qualified & (led["universe"] == "U1")
    led["hold_scored"] = led["frozen_candidate"] | led["prereg_redteam"]
    led["hold_n"] = np.nan
    led["hold_hit"] = np.nan
    led["hold_price"] = np.nan
    led["hold_edge"] = np.nan
    led["hold_dates"] = np.nan

    disc_cols = [c for c in led.columns if not c.startswith("hold_") and c != "verdict"]
    led[disc_cols].to_csv(os.path.join(OUT, "r3_discovery_ledger.csv"), index=False)

    to_score = set(led[led["hold_scored"]]["rule"].tolist())
    if to_score:
        h1 = score_holdout(u1, c1, "_price", to_score)
        for rule, rec in h1.items():
            idx = led.index[led["rule"] == rule][0]
            for kk, vv in rec.items():
                led.at[idx, kk] = vv

    def verdict(r):
        if r["universe"] != "U1":
            return "INCONCLUSIVE"
        if not r["hold_scored"]:
            return "NOT CONFIRMED"
        if pd.isna(r["hold_n"]) or r["hold_n"] < HOLD_MIN_N or pd.isna(r["hold_edge"]):
            return "INCONCLUSIVE"
        same = (r["hold_edge"] * r["disc_edge"]) > 0
        return "CONFIRMED" if same else "NOT CONFIRMED"

    led["verdict"] = led.apply(verdict, axis=1)
    led.to_csv(os.path.join(OUT, "r3_final_ledger.csv"), index=False)

    frozen = led[led["hold_scored"]].copy()
    with open(os.path.join(OUT, "r3_frozen_rules.json"), "w") as fh:
        json.dump(dict(
            study="GB200-025-R3", lane="A_band_situations", sport="NFL",
            holdout_start=HOLDOUT_START, variant_count_total=int(N),
            bh_q=BH_Q, disc_min_n=DISC_MIN_N, hold_min_n=HOLD_MIN_N,
            frozen_candidates=frozen[["variant_id", "universe", "rule", "direction",
                                      "disc_n", "disc_edge", "bh_q", "disc_qualified",
                                      "prereg_redteam"]].round(4).to_dict(orient="records"),
        ), fh, indent=1)

    univ_summary = dict(
        U1=univ_baseline(u1, "_price"),
        U2=univ_baseline(u2, "_price"),
        U3=univ_baseline(u3, "_price"),
    )
    vc = led["verdict"].value_counts().to_dict()

    # ---- diagnostics: U2 red-team ----
    diag = {"u2_redteam": {}, "u1_redteam": {}, "u3_check": {}}
    rt_rules = [
        "series=KXNFLRECYDS & side=yes & quote_time>20m",
        "series=KXNFLRECYDS & side=yes & quote_time>=20m",  # not in R3 conds
        "series=KXNFLRECYDS & side=yes & quote_time>=15m",
        "series=KXNFLRECYDS & side=yes & quote_time<=15m",
        "series=KXNFLRECYDS & side=yes & ask<=0.89 & quote_time>=20m",
        "series=KXNFLRECYDS & side=yes & quote_time>=20m & quote_width<=1c",
        "quote_at_30m & side=no",
        "quote_at_30m & side=yes",
        "side=no & quote_time>=20m",
        "side=no & quote_time<=10m",
    ]
    c2map = {r: m for r, m in c2}
    c2map["series=KXNFLRECYDS & side=yes & quote_time>=20m"] = (
        (u2["_series"] == "KXNFLRECYDS") & (u2["_side"] == "yes") &
        (u2["quote_minutes_before_start"] >= 20))
    c2map["leg_type=player_yes & quote_time>=20m"] = (
        (u2["_leg_type"] == "player_yes") & (u2["quote_minutes_before_start"] >= 20))
    rt_rules = rt_rules + ["leg_type=player_yes & quote_time>=20m"]
    for rule in rt_rules:
        if rule not in c2map:
            continue
        m = c2map[rule]
        d = u2[(u2["_holdout"] == 0)].copy()
        md = m.reindex(d.index).fillna(False)
        sub = d[md]
        if len(sub) == 0:
            diag["u2_redteam"][rule] = dict(n=0)
            continue
        per_fold = {}
        for f in sorted(sub["_fold"].dropna().unique()):
            sf = sub[sub["_fold"] == f]
            if len(sf) >= 5:
                per_fold[int(f)] = dict(n=int(len(sf)),
                                        edge_pp=round(float(sf["hit"].mean() - sf["_price"].mean()) * 100, 2))
        per_month = {}
        for mo in sorted(sub["_month"].unique()):
            sm = sub[sub["_month"] == mo]
            if len(sm) >= 5:
                per_month[mo] = dict(n=int(len(sm)),
                                     edge_pp=round(float(sm["hit"].mean() - sm["_price"].mean()) * 100, 2))
        diag["u2_redteam"][rule] = dict(
            n=int(len(sub)),
            edge_pp=round(float(sub["hit"].mean() - sub["_price"].mean()) * 100, 2),
            dates=int(sub["_date"].nunique()), games=int(sub["_cluster"].nunique()),
            players=int(sub["player"].nunique()) if sub["player"].notna().any() else 0,
            per_fold=per_fold, per_month=per_month,
            loo=loo_date_diag(u2, m, "_price"),
            top_player=concentration_diag(u2, m, "_price", "player", top_k=4),
            top_game=concentration_diag(u2, m, "_price", "_cluster", top_k=4),
        )

    # ---- diagnostics: U1 red-team ----
    c1map = {r: m for r, m in c1}
    for rule in ["live=pregame & side=no & price>=0.90",
                 "live=pregame & side=no & price=0.90-0.92",
                 "live=pregame & side=no & price>=0.93",
                 "live=pregame & side=no & price>=0.90 & prot=false",
                 "prot=true & live=pregame & price>=0.90",
                 "prot=true & live=not_pregame",
                 "side=no & prot=false & price>=0.90"]:
        if rule in c1map:
            m = c1map[rule]
        elif rule == "live=pregame & side=no & price>=0.90":
            m = ((u1["_live"] == "pregame") & (u1["_side"] == "no") & (u1["price"] >= 0.90))
        else:
            continue
        d = u1[(u1["_holdout"] == 0)]
        md = m.reindex(d.index).fillna(False)
        sub = d[md]
        if len(sub) == 0:
            continue
        per_date = {}
        for dt, g in sub.groupby("_date"):
            per_date[str(dt)] = dict(n=int(len(g)),
                                     edge_pp=round(float(g["hit"].mean() - g["price"].mean()) * 100, 2))
        diag["u1_redteam"][rule] = dict(
            n=int(len(sub)),
            edge_pp=round(float(sub["hit"].mean() - sub["price"].mean()) * 100, 2),
            dates=int(sub["_date"].nunique()), games=int(sub["_cluster"].nunique()),
            per_date=per_date,
            loo=loo_date_diag(u1, m, "_price"),
            top_game=concentration_diag(u1, m, "_price", "_cluster", top_k=4),
        )

    # ---- U1 structure ----
    d1 = u1[u1["_holdout"] == 0]
    diag["u1_structure"] = dict(
        n=int(len(d1)),
        prot_true=int(d1["_prot"].sum()),
        prot_true_side_yes=int(((d1["_prot"]) & (d1["_side"] == "yes")).sum()),
        prot_true_side_no=int(((d1["_prot"]) & (d1["_side"] == "no")).sum()),
        holdout_n=int((u1["_holdout"] == 1).sum()),
        holdout_dates=sorted(u1[u1["_holdout"] == 1]["_date"].unique().tolist()),
        null_counts={c: int(u1[c].isna().sum()) for c in
                     ["rest_days", "b2b", "opp_b2b", "abs_spread", "base_l5_min",
                      "base_start_rate_l10", "home_away", "act_min", "game_margin"]},
    )

    # ---- U2 crowding summary ----
    diag["u2_context"] = dict(
        game_legs_ge70=int((u2["_game_legs"] >= 70).sum()),
        game_legs_le15=int((u2["_game_legs"] <= 15).sum()),
        player_legs_ge6=int((u2["_player_legs"] >= 6).sum()),
        slate_games_ge4=int((u2["_slate_games"] >= 4).sum()),
        quote_minutes_counts=u2["quote_minutes_before_start"].round(0).astype(int)
            .value_counts().sort_index().to_dict(),
    )

    # ---- U3 sanity: book_contract gap is broad ----
    for nm, m in [("side=no", u3["_side"] == "no"), ("side=yes", u3["_side"] == "yes")]:
        sub = u3[m]
        diag["u3_check"][nm] = dict(
            n=int(len(sub)),
            edge_pp=round(float(sub["hit"].mean() - sub["_price"].mean()) * 100, 2),
            fair_eq_ask_share=round(float((abs(sub["fair"] - sub["ask"]) < 1e-9).mean()), 4),
        )

    dd = led[led["disc_n"] >= 20].copy()
    dd["abs_edge"] = dd["disc_edge"].abs()
    top_cells = dd.sort_values("abs_edge", ascending=False).head(30).to_dict(orient="records")

    table_rows = led[led["bh_pass"] | led["disc_qualified"] | led["hold_scored"]].copy()

    out = dict(
        study="GB200-025-R3", lane="A_band_situations", sport="NFL",
        variant_count_total=int(N),
        variant_counts=led["universe"].value_counts().to_dict(),
        bh_q10_pass=int(led["bh_pass"].sum()),
        bonferroni_05_pass=int(led["bonf_pass"].sum()),
        disc_qualified=int(led["disc_qualified"].sum()),
        frozen_candidates=int(led["frozen_candidate"].sum()),
        prereg_redteam_scored=int((led["prereg_redteam"] & led["hold_scored"]).sum()),
        verdict_counts=vc,
        universes=univ_summary,
        frozen_results=frozen.to_dict(orient="records") if len(frozen) else [],
        top_cells=top_cells,
        diagnostics=diag,
    )
    with open(os.path.join(OUT, "r3_summary.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=str)
    table_rows.to_csv(os.path.join(OUT, "r3_report_table.csv"), index=False)

    print("Variants:", N, led["universe"].value_counts().to_dict())
    print("BH pass:", int(led.bh_pass.sum()), "| Bonf pass:", int(led.bonf_pass.sum()),
          "| qualified:", int(qualified.sum()), "| frozen:", int(led.frozen_candidate.sum()),
          "| scored_on_holdout:", int(led.hold_scored.sum()))
    print("Verdicts:", vc)
    print("\nUniverse baselines:")
    for k, v in univ_summary.items():
        print(" ", k, v)
    print("\nScored on holdout:")
    cols = ["variant_id", "universe", "rule", "direction", "disc_n", "disc_hit", "disc_price",
            "disc_edge", "disc_p_boot", "bh_q", "folds_same_sign", "folds_tested",
            "hold_n", "hold_hit", "hold_price", "hold_edge", "verdict"]
    print(frozen[cols].round(4).to_string(index=False))
    print("\nBH-pass variants:")
    print(table_rows[cols].round(4).to_string(index=False))
    print("\nU1 structure:", diag["u1_structure"])
    print("\nU1 redteam:")
    for k, v in diag["u1_redteam"].items():
        print(" ", k, "n=", v["n"], "edge=", v["edge_pp"], "dates=", v["dates"], "games=", v["games"],
              "loo=", v["loo"], "dropTopGame=", v["top_game"]["drop_top_contrib_group_edge_pp"])
    print("\nU2 redteam:")
    for k, v in diag["u2_redteam"].items():
        if not v.get("n"):
            print(" ", k, v)
            continue
        print(" ", k, "n=", v["n"], "edge=", v["edge_pp"], "dates=", v["dates"], "games=", v["games"],
              "players=", v["players"], "folds=", v["per_fold"], "months=", v["per_month"])
        print("      loo=", v["loo"], "| dropTopPlayer=", v["top_player"].get("drop_top_contrib_group_edge_pp"),
              "dropTopGame=", v["top_game"].get("drop_top_contrib_group_edge_pp"))
    print("\nU2 context:", diag["u2_context"])
    print("\nU3 check:", diag["u3_check"])


if __name__ == "__main__":
    main()
