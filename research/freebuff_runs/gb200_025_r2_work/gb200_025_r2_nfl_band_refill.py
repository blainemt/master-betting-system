#!/usr/bin/env python3
"""GB200-025-R2 NFL A_band_situations refill pass 2.

Research only. Read-only inputs. NFL only, never pooled with other sports.
New variants + red-team. Holdout (placed_date >= 2026-12-28) is not read for
selection; only frozen new U1 candidates are scored once on holdout at the end.
"""
import json, os, math
import numpy as np
import pandas as pd

BASE = "/workspace/master-betting/research/gb200_zero_miss"
INP = os.path.join(BASE, "inputs")
OUT = "/workspace/master-betting/research/freebuff_runs/gb200_025_r2_work/out"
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
    n["_n_tix"] = n["n_tickets"].fillna(1)
    n["_gap"] = n["model_p"] - n["price"]
    lead = n["lead_h"]
    price = n["price"]
    conds = [
        ("mtype=prop_td & prot=false", (n["_mtype"] == "prop_td") & (~n["_prot"])),
        ("prot=true & model_p present", n["_prot"] & n["_has_model"]),
        ("prot=true & live=pregame", n["_prot"] & (n["_live"] == "pregame")),
        ("n_tickets=2-4", (n["_n_tix"] >= 2) & (n["_n_tix"] <= 4)),
        ("n_tickets>=5", n["_n_tix"] >= 5),
        ("n_tickets>=5 & side=no", (n["_n_tix"] >= 5) & (n["_side"] == "no")),
        ("n_tickets>=5 & prot=false", (n["_n_tix"] >= 5) & (~n["_prot"])),
        ("model_p >= price", n["_has_model"] & (n["_gap"] >= 0)),
        ("model_p < price", n["_has_model"] & (n["_gap"] < 0)),
        ("model_p >= price & side=no", n["_has_model"] & (n["_gap"] >= 0) & (n["_side"] == "no")),
        ("model_p >= price & side=yes", n["_has_model"] & (n["_gap"] >= 0) & (n["_side"] == "yes")),
        ("model_p < price & side=no", n["_has_model"] & (n["_gap"] < 0) & (n["_side"] == "no")),
        ("model_gap<=-5c & side=no", n["_has_model"] & (n["_gap"] <= -0.05) & (n["_side"] == "no")),
        ("model_gap>=+5c", n["_has_model"] & (n["_gap"] >= 0.05)),
        ("model_gap>=+5c & side=no", n["_has_model"] & (n["_gap"] >= 0.05) & (n["_side"] == "no")),
        ("model_gap>=+5c & side=yes", n["_has_model"] & (n["_gap"] >= 0.05) & (n["_side"] == "yes")),
        ("side=no & price=0.80-0.84", (n["_side"] == "no") & (price <= 0.84)),
        ("side=no & price=0.85-0.89", (n["_side"] == "no") & (price >= 0.85) & (price < 0.90)),
        ("side=yes & price=0.80-0.84", (n["_side"] == "yes") & (price <= 0.84)),
        ("side=yes & price=0.85-0.89", (n["_side"] == "yes") & (price >= 0.85) & (price < 0.90)),
        ("live=pregame & side=no & price>=0.90", (n["_live"] == "pregame") & (n["_side"] == "no") & (price >= 0.90)),
        ("live=pregame & side=no & price<0.90", (n["_live"] == "pregame") & (n["_side"] == "no") & (price < 0.90)),
        ("live=live & side=no", (n["_live"] == "live") & (n["_side"] == "no")),
        ("live=unknown & side=no", (n["_live"] == "unknown") & (n["_side"] == "no")),
        ("lead<=1h & side=no", (lead > 0) & (lead <= 1) & (n["_side"] == "no")),
        ("lead>=4h & side=no", (lead >= 4) & (n["_side"] == "no")),
        ("injury=Active & side=yes", (n["injury_status"].astype(str) == "Active") & (n["_side"] == "yes")),
        ("price=0.80-0.84 & prot=false", (price <= 0.84) & (~n["_prot"])),
        ("prot=true & mtype=prop_rec", n["_prot"] & (n["_mtype"] == "prop_rec")),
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
    last_tok = k["kalshi_ticker"].str.split("-").str[-1]
    k["_num"] = pd.to_numeric(last_tok.str.extract(r"(\d+\.?\d*)")[0], errors="coerce")
    k["_side"] = k["side"].astype(str).str.lower()
    k["_ask"] = k["ask"]
    qm = k["quote_minutes_before_start"]
    w = (k["ask"] - k["bid"]) * 100.0
    k["_width"] = w
    k["_month"] = k["_date"].str[5:7]
    k["_weekday"] = pd.to_datetime(k["_date"]).dt.day_name()
    num = k["_num"]
    ser = k["_series"]
    side = k["_side"]
    ask = k["_ask"]
    conds = [
        ("series=KXNFLRSHYDS & side=yes", (ser == "KXNFLRSHYDS") & (side == "yes")),
        ("series=KXNFLRSHYDS & side=no", (ser == "KXNFLRSHYDS") & (side == "no")),
        ("series=KXNFLPASSYDS & side=no", (ser == "KXNFLPASSYDS") & (side == "no")),
        ("series=KXNFLSPREAD & side=no", (ser == "KXNFLSPREAD") & (side == "no")),
        ("series=KXNFLRSHYDS & side=yes & ask<=0.87", (ser == "KXNFLRSHYDS") & (side == "yes") & (ask <= 0.87)),
        ("series=KXNFLRSHYDS & side=yes & ask>=0.88", (ser == "KXNFLRSHYDS") & (side == "yes") & (ask >= 0.88)),
        ("series=KXNFLRSHYDS & side=yes & quote_time<=20m", (ser == "KXNFLRSHYDS") & (side == "yes") & (qm <= 20)),
        ("series=KXNFLRSHYDS & side=yes & quote_time>20m", (ser == "KXNFLRSHYDS") & (side == "yes") & (qm > 20)),
        ("series=KXNFLRSHYDS & side=yes & quote_width<=1c", (ser == "KXNFLRSHYDS") & (side == "yes") & (w <= 1.05)),
        ("series=KXNFLRSHYDS & side=yes & quote_width>=2c", (ser == "KXNFLRSHYDS") & (side == "yes") & (w >= 1.95)),
        ("series=KXNFLRSHYDS & side=yes & line<=25", (ser == "KXNFLRSHYDS") & (side == "yes") & (num <= 25)),
        ("series=KXNFLRSHYDS & side=yes & line>=50", (ser == "KXNFLRSHYDS") & (side == "yes") & (num >= 50)),
        ("series=KXNFLRECYDS & side=yes & quote_time<=10m", (ser == "KXNFLRECYDS") & (side == "yes") & (qm <= 10)),
        ("series=KXNFLRECYDS & side=yes & quote_time>=20m", (ser == "KXNFLRECYDS") & (side == "yes") & (qm >= 20)),
        ("series=KXNFLRECYDS & side=yes & quote_at_5m", (ser == "KXNFLRECYDS") & (side == "yes") & (qm.round(2) == 5.0)),
        ("series=KXNFLRECYDS & side=yes & quote_at_15m", (ser == "KXNFLRECYDS") & (side == "yes") & (qm.round(2) == 15.0)),
        ("series=KXNFLRECYDS & side=yes & quote_at_20m", (ser == "KXNFLRECYDS") & (side == "yes") & (qm.round(2) == 20.0)),
        ("series=KXNFLPASSYDS & side=yes & quote_time<=10m", (ser == "KXNFLPASSYDS") & (side == "yes") & (qm <= 10)),
        ("series=KXNFLPASSYDS & side=yes & quote_time>=20m", (ser == "KXNFLPASSYDS") & (side == "yes") & (qm >= 20)),
        ("series=KXNFLPASSYDS & side=yes & quote_width>=2c", (ser == "KXNFLPASSYDS") & (side == "yes") & (w >= 1.95)),
        ("series=KXNFLPASSYDS & side=yes & quote_at_5m", (ser == "KXNFLPASSYDS") & (side == "yes") & (qm.round(2) == 5.0)),
        ("series=KXNFLPASSYDS & side=yes & quote_at_15m", (ser == "KXNFLPASSYDS") & (side == "yes") & (qm.round(2) == 15.0)),
        ("series=KXNFLPASSYDS & side=yes & quote_at_20m", (ser == "KXNFLPASSYDS") & (side == "yes") & (qm.round(2) == 20.0)),
        ("quote_at_5m & side=no", (qm.round(2) == 5.0) & (side == "no")),
        ("quote_at_15m & side=no", (qm.round(2) == 15.0) & (side == "no")),
        ("quote_at_20m & side=no", (qm.round(2) == 20.0) & (side == "no")),
        ("quote_at_25m & side=no", (qm.round(2) == 25.0) & (side == "no")),
        ("side=no & quote_width>=2c", (side == "no") & (w >= 1.95)),
        ("series=KXNFLREC & side=no & ask<=0.89", (ser == "KXNFLREC") & (side == "no") & (ask <= 0.89)),
        ("series=KXNFLREC & side=no & ask>=0.90", (ser == "KXNFLREC") & (side == "no") & (ask >= 0.90)),
        ("series=KXNFLRECYDS & side=no & ask>=0.91", (ser == "KXNFLRECYDS") & (side == "no") & (ask >= 0.91)),
        ("series=KXNFLRECYDS & side=no & ask<=0.88", (ser == "KXNFLRECYDS") & (side == "no") & (ask <= 0.88)),
        ("series=KXNFLRSHYDS & side=no & ask<=0.88", (ser == "KXNFLRSHYDS") & (side == "no") & (ask <= 0.88)),
        ("series=KXNFLRSHYDS & side=no & ask>=0.91", (ser == "KXNFLRSHYDS") & (side == "no") & (ask >= 0.91)),
        ("weekday=Sun", k["_weekday"] == "Sunday"),
        ("weekday=Thu", k["_weekday"] == "Thursday"),
        ("weekday=Mon", k["_weekday"] == "Monday"),
        ("weekday=Sat", k["_weekday"] == "Saturday"),
        ("quote_at_5m & side=yes", (qm.round(2) == 5.0) & (side == "yes")),
        ("quote_at_15m & side=yes", (qm.round(2) == 15.0) & (side == "yes")),
    ]
    return k, conds


# ---------------- U3: fs_parlay_legs NFL 0.80-0.95 book_contract (supporting) ----------------
def build_u3():
    cols = ["sport", "season", "date", "gid", "market", "side", "ask", "hit", "price_source",
            "line", "alt_dist", "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te",
            "f_wind", "f_temp", "f_rest", "f_abs_spread", "f_total", "f_implied",
            "f_snap", "f_route", "f_target_share", "f_wopr", "f_ewm5_usage", "f_ewm5_stat",
            "f_line_vs_modal"]
    fs = pd.read_parquet(os.path.join(INP, "fs_parlay_legs.parquet"), columns=cols)
    f = fs[(fs["sport"].astype(str).str.upper() == "NFL") &
           (fs["ask"] >= 0.80) & (fs["ask"] <= 0.95)].copy()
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
        ("season=2023-24", f["season"].astype(str) == "2023-24"),
        ("season=2024-25", f["season"].astype(str) == "2024-25"),
        ("alt_dist<=2", f["alt_dist"] <= 2),
        ("alt_dist 3-10", (f["alt_dist"] > 2) & (f["alt_dist"] <= 10)),
        ("alt_dist>10", f["alt_dist"] > 10),
        ("line<=5 & side=no", (f["line"] <= 5) & (s == "no")),
        ("line<=5 & market=player_receptions & side=yes",
         (f["line"] <= 5) & (m == "player_receptions") & (s == "yes")),
        ("pos=TE & market=player_reception_yds",
         (f["f_is_te"] == 1) & (m == "player_reception_yds")),
        ("pos=RB & market=player_receptions",
         (f["f_is_rb"] == 1) & (m == "player_receptions")),
        ("rest<=6d & market=player_reception_yds",
         (f["f_rest"] <= 6) & (m == "player_reception_yds")),
        ("rest>=8d & market=player_rush_yds",
         (f["f_rest"] >= 8) & (m == "player_rush_yds")),
        ("abs_spread 3.5-6.5 & market=player_receptions & side=no",
         (f["f_abs_spread"] >= 3.5) & (f["f_abs_spread"] <= 6.5) &
         (m == "player_receptions") & (s == "no")),
        ("abs_spread<=3 & market=player_receptions & side=no",
         (f["f_abs_spread"] <= 3) & (m == "player_receptions") & (s == "no")),
        ("total>=46 & market=player_receptions & side=no",
         (f["f_total"] >= 46) & (m == "player_receptions") & (s == "no")),
        ("implied>=24.5 & market=player_reception_yds & side=no",
         (f["f_implied"] >= 24.5) & (m == "player_reception_yds") & (s == "no")),
        ("implied<=18.5 & market=player_rush_yds & side=no",
         (f["f_implied"] <= 18.5) & (m == "player_rush_yds") & (s == "no")),
        ("wind<=5 & market=player_rush_yds",
         (f["f_wind"] <= 5) & (m == "player_rush_yds")),
        ("temp>65 & market=player_reception_yds",
         (f["f_temp"] > 65) & (m == "player_reception_yds")),
        ("role_route=high & side=yes", (f["_route_b"] == "high") & (s == "yes")),
        ("role_wopr=high & side=no", (f["_wopr_b"] == "high") & (s == "no")),
        ("role_ewm5_stat=high & side=no", (f["_ewm_b"] == "high") & (s == "no")),
        ("role_snap=mid & market=player_receptions",
         (f["_snap_b"] == "mid") & (m == "player_receptions")),
        ("line_vs_modal<=1 & market=player_receptions & side=no",
         (f["f_line_vs_modal"] <= 1) & (m == "player_receptions") & (s == "no")),
        ("line_vs_modal>5 & market=player_reception_yds & side=no",
         (f["f_line_vs_modal"] > 5) & (m == "player_reception_yds") & (s == "no")),
    ]
    return f, conds


def score_discovery(df, conds, universe, price_col):
    disc = df[df["_holdout"] == 0].copy()
    rows = []
    for i, (rule, mask) in enumerate(conds, start=1):
        md = mask.reindex(disc.index).fillna(False)
        rec = eval_cell(disc, md, price_col, "_cluster", "_fold")
        rows.append(dict(
            variant_id=f"R2-{universe}-{i:02d}", universe=universe, sport="NFL", rule=rule,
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
        loo_max_drop=round((float(sub["hit"].mean() - sub[price_col].mean()) - min(vals)) * 100, 2),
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
              "/workspace/master-betting/research/freebuff_runs/gb200_025_r1_work/out/r1_final_ledger.csv"]:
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
    led["frozen_candidate"] = qualified & (led["universe"] == "U1")
    led["hold_n"] = np.nan
    led["hold_hit"] = np.nan
    led["hold_price"] = np.nan
    led["hold_edge"] = np.nan
    led["hold_dates"] = np.nan

    disc_cols = [c for c in led.columns if not c.startswith("hold_") and c != "verdict"]
    led[disc_cols].to_csv(os.path.join(OUT, "r2_discovery_ledger.csv"), index=False)

    frozen_rules = led[led["frozen_candidate"]]["rule"].tolist()
    if frozen_rules:
        h1 = score_holdout(u1, c1, "_price", set(frozen_rules))
        for rule, rec in h1.items():
            idx = led.index[led["rule"] == rule][0]
            for kk, vv in rec.items():
                led.at[idx, kk] = vv

    def verdict(r):
        if r["universe"] != "U1":
            return "INCONCLUSIVE"
        if not r["frozen_candidate"]:
            return "NOT CONFIRMED"
        if pd.isna(r["hold_n"]) or r["hold_n"] < HOLD_MIN_N or pd.isna(r["hold_edge"]):
            return "INCONCLUSIVE"
        same = (r["hold_edge"] * r["disc_edge"]) > 0
        return "CONFIRMED" if same else "NOT CONFIRMED"

    led["verdict"] = led.apply(verdict, axis=1)
    led.to_csv(os.path.join(OUT, "r2_final_ledger.csv"), index=False)

    frozen = led[led["frozen_candidate"]].copy()
    with open(os.path.join(OUT, "r2_frozen_rules.json"), "w") as fh:
        json.dump(dict(
            study="GB200-025-R2", lane="A_band_situations", sport="NFL",
            holdout_start=HOLDOUT_START, variant_count_total=int(N),
            bh_q=BH_Q, disc_min_n=DISC_MIN_N, hold_min_n=HOLD_MIN_N,
            frozen_candidates=frozen[["variant_id", "universe", "rule", "direction",
                                      "disc_n", "disc_edge", "bh_q"]].round(4).to_dict(orient="records"),
        ), fh, indent=1)

    univ_summary = dict(
        U1=univ_baseline(u1, "_price"),
        U2=univ_baseline(u2, "_price"),
        U3=univ_baseline(u3, "_price"),
    )
    vc = led["verdict"].value_counts().to_dict()

    # U2 red-team diagnostics on new candidate slices.
    diag = {"u2_redteam": {}}
    rt_rules = [
        "series=KXNFLRSHYDS & side=yes",
        "series=KXNFLRSHYDS & side=yes & ask<=0.87",
        "series=KXNFLRSHYDS & side=yes & ask>=0.88",
        "series=KXNFLRECYDS & side=yes & quote_time>=20m",
        "series=KXNFLRECYDS & side=yes & quote_time<=10m",
        "series=KXNFLPASSYDS & side=yes & quote_time>=20m",
        "series=KXNFLPASSYDS & side=yes & quote_time<=10m",
        "quote_at_5m & side=no",
        "quote_at_15m & side=no",
        "quote_at_20m & side=no",
        "quote_at_25m & side=no",
    ]
    for rule in rt_rules:
        pairs = [(r, m) for r, m in c2 if r == rule]
        if not pairs:
            continue
        m = pairs[0][1]
        d = u2[(u2["_holdout"] == 0)].copy()
        md = m.reindex(d.index).fillna(False)
        sub = d[md]
        if len(sub) == 0:
            continue
        per_fold = {}
        for f in sorted(sub["_fold"].dropna().unique()):
            sf = sub[sub["_fold"] == f]
            if len(sf) >= 10:
                per_fold[int(f)] = round(float(sf["hit"].mean() - sf["_price"].mean()) * 100, 2)
        per_month = {}
        for mo in sorted(sub["_month"].unique()):
            sm = sub[sub["_month"] == mo]
            if len(sm) >= 10:
                per_month[mo] = round(float(sm["hit"].mean() - sm["_price"].mean()) * 100, 2)
        loo = []
        for dt in sorted(sub["_date"].unique()):
            s2 = sub[sub["_date"] != dt]
            if len(s2) >= 10:
                loo.append(float(s2["hit"].mean() - s2["_price"].mean()))
        diag["u2_redteam"][rule] = dict(
            n=int(len(sub)),
            edge_pp=round(float(sub["hit"].mean() - sub["_price"].mean()) * 100, 2),
            per_fold=per_fold, per_month=per_month,
            loo_min_pp=round(min(loo) * 100, 2) if loo else None,
            loo_max_pp=round(max(loo) * 100, 2) if loo else None,
            player_concentration=concentration_diag(u2, m, "_price", "player"),
            game_concentration=concentration_diag(u2, m, "_price", "_cluster", top_k=5),
        )

    # U1 availability / cross-tab diagnostics.
    d1 = u1[u1["_holdout"] == 0]
    diag["u1_structure"] = dict(
        n=int(len(d1)),
        prot_true=int(d1["_prot"].sum()),
        prot_true_side_yes=int(((d1["_prot"]) & (d1["_side"] == "yes")).sum()),
        prot_true_side_no=int(((d1["_prot"]) & (d1["_side"] == "no")).sum()),
        holdout_n=int((u1["_holdout"] == 1).sum()),
        null_counts={c: int(u1[c].isna().sum()) for c in
                     ["rest_days", "b2b", "opp_b2b", "abs_spread", "base_l5_min",
                      "base_start_rate_l10", "home_away", "act_min", "game_margin"]},
    )

    dd = led[led["disc_n"] >= 20].copy()
    dd["abs_edge"] = dd["disc_edge"].abs()
    top_cells = dd.sort_values("abs_edge", ascending=False).head(30).to_dict(orient="records")

    out = dict(
        study="GB200-025-R2", lane="A_band_situations", sport="NFL",
        variant_count_total=int(N),
        variant_counts=led["universe"].value_counts().to_dict(),
        bh_q10_pass=int(led["bh_pass"].sum()),
        bonferroni_05_pass=int(led["bonf_pass"].sum()),
        disc_qualified=int(led["disc_qualified"].sum()),
        frozen_candidates=int(led["frozen_candidate"].sum()),
        verdict_counts=vc,
        universes=univ_summary,
        frozen_results=frozen.to_dict(orient="records") if len(frozen) else [],
        top_cells=top_cells,
        diagnostics=diag,
    )
    with open(os.path.join(OUT, "r2_summary.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=str)

    print("Variants:", N, led["universe"].value_counts().to_dict())
    print("BH pass:", int(led.bh_pass.sum()), "| Bonf pass:", int(led.bonf_pass.sum()),
          "| qualified:", int(qualified.sum()), "| frozen:", int(led.frozen_candidate.sum()))
    print("Verdicts:", vc)
    print("\nUniverse baselines:")
    for k, v in univ_summary.items():
        print(" ", k, v)
    print("\nFrozen candidates:")
    if len(frozen):
        cols = ["variant_id", "universe", "rule", "direction", "disc_n", "disc_hit", "disc_price",
                "disc_edge", "disc_p_boot", "bh_q", "folds_same_sign", "folds_tested",
                "hold_n", "hold_hit", "hold_price", "hold_edge", "verdict"]
        print(frozen[cols].round(4).to_string(index=False))
    else:
        print("  none")
    print("\nTop 25 discovery cells |edge| n>=20:")
    cols = ["variant_id", "universe", "rule", "direction", "disc_n", "disc_hit", "disc_price",
            "disc_edge", "disc_p_boot", "bh_q", "folds_same_sign", "folds_tested", "verdict"]
    print(dd.sort_values("abs_edge", ascending=False).head(25)[cols].round(4).to_string(index=False))
    print("\nU1 structure:", diag["u1_structure"])
    print("\nU2 redteam:")
    for k, v in diag["u2_redteam"].items():
        print(" ", k, "n=", v["n"], "edge=", v["edge_pp"], "loo=", v["loo_min_pp"], v["loo_max_pp"],
              "folds=", v["per_fold"], "months=", v["per_month"])


if __name__ == "__main__":
    main()
