#!/usr/bin/env python3
"""GB200-025-R1 NFL A_band_situations refill pass 1.

Research only. Read-only inputs. NFL only, never pooled with other sports.
New variants + red-team of GB200-025 prior candidates. Holdout
(placed_date >= 2026-12-28) is not read for selection; only frozen new U1
candidates are scored once on holdout at the end.
"""
import json, os, math, re
import numpy as np
import pandas as pd

BASE = "/workspace/master-betting/research/gb200_zero_miss"
INP = os.path.join(BASE, "inputs")
OUT = "/workspace/master-betting/research/freebuff_runs/gb200_025_r1_work/out"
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
    price = n["price"]
    conds = [
        ("side=yes & prot=false", (n["_side"] == "yes") & (~n["_prot"])),
        ("side=yes & price=0.80-0.89", (n["_side"] == "yes") & (price < 0.90)),
        ("side=yes & mtype=prop_recyds", (n["_side"] == "yes") & (n["_mtype"] == "prop_recyds")),
        ("side=yes & mtype=prop_rec", (n["_side"] == "yes") & (n["_mtype"] == "prop_rec")),
        ("side=yes & mtype=prop_passyds", (n["_side"] == "yes") & (n["_mtype"] == "prop_passyds")),
        ("side=yes & mtype=prop_rshyds", (n["_side"] == "yes") & (n["_mtype"] == "prop_rshyds")),
        ("side=yes & model_p missing", (n["_side"] == "yes") & (~n["_has_model"])),
        ("side=yes & model_p present", (n["_side"] == "yes") & n["_has_model"]),
        ("side=yes & live=pregame", (n["_side"] == "yes") & (n["_live"] == "pregame")),
        ("side=yes & live=unknown", (n["_side"] == "yes") & (n["_live"] == "unknown")),
        ("side=yes & n_tickets=1", (n["_side"] == "yes") & (n["_n_tix"] == 1)),
        ("side=yes & n_tickets>=2", (n["_side"] == "yes") & (n["_n_tix"] >= 2)),
        ("prot=true & price<0.90", n["_prot"] & (price < 0.90)),
        ("prot=true & mtype=prop_recyds", n["_prot"] & (n["_mtype"] == "prop_recyds")),
        ("prot=true & mtype!=prop_recyds", n["_prot"] & (n["_mtype"] != "prop_recyds")),
        ("model_p present", n["_has_model"]),
        ("n_tickets=1", n["_n_tix"] == 1),
        ("n_tickets>=2", n["_n_tix"] >= 2),
        ("price=0.80-0.89 & side=no", (price < 0.90) & (n["_side"] == "no")),
        ("price=0.90-0.95 & side=no", (price >= 0.90) & (n["_side"] == "no")),
        ("live=pregame & side=no", (n["_live"] == "pregame") & (n["_side"] == "no")),
        ("side=no & mtype=prop_td", (n["_side"] == "no") & (n["_mtype"] == "prop_td")),
        ("side=yes & mtype=prop_rec_or_recyds", (n["_side"] == "yes") & n["_mtype"].isin(["prop_rec", "prop_recyds"])),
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

    conds = []
    # granular series (prior U2 only had stat_family merging REC+RECYDS)
    conds += [
        ("series=KXNFLREC", k["_series"] == "KXNFLREC"),
        ("series=KXNFLRECYDS", k["_series"] == "KXNFLRECYDS"),
        ("series=KXNFLREC & side=yes", (k["_series"] == "KXNFLREC") & (k["_side"] == "yes")),
        ("series=KXNFLREC & side=no", (k["_series"] == "KXNFLREC") & (k["_side"] == "no")),
        ("series=KXNFLRECYDS & side=yes", (k["_series"] == "KXNFLRECYDS") & (k["_side"] == "yes")),
        ("series=KXNFLRECYDS & side=no", (k["_series"] == "KXNFLRECYDS") & (k["_side"] == "no")),
    ]
    # leg_type and side overall (not tested in prior U2)
    for lt in ["player_yes", "player_no", "game_team", "game_total"]:
        conds.append((f"leg_type={lt}", k["leg_type"] == lt))
    conds.append(("side=yes", k["_side"] == "yes"))
    conds.append(("side=no", k["_side"] == "no"))
    # side=yes interactions (prior only side=no x ask/time/width)
    for ab, lo, hi in [("0.85-0.87", 0.85, 0.8799), ("0.88-0.90", 0.88, 0.9099),
                       ("0.91-0.92", 0.91, 0.9299), ("0.93-0.95", 0.93, 0.9501)]:
        conds.append((f"ask={ab} & side=yes",
                      (k["_side"] == "yes") & (k["_ask"] >= lo) & (k["_ask"] <= hi)))
    conds += [
        ("side=yes & quote_time<=15m", (k["_side"] == "yes") & (qm <= 15)),
        ("side=yes & quote_time>=20m", (k["_side"] == "yes") & (qm >= 20)),
        ("side=yes & quote_width<=1c", (k["_side"] == "yes") & (w <= 1.05)),
        ("side=yes & quote_width>=2c", (k["_side"] == "yes") & (w >= 1.95)),
        ("leg_type=player_yes & quote_width<=1c", (k["leg_type"] == "player_yes") & (w <= 1.05)),
        ("leg_type=player_yes & quote_time<=20m", (k["leg_type"] == "player_yes") & (qm <= 20)),
        ("leg_type=player_yes & ask<=0.90", (k["leg_type"] == "player_yes") & (k["_ask"] <= 0.90)),
        ("leg_type=player_yes & ask>=0.91", (k["leg_type"] == "player_yes") & (k["_ask"] >= 0.91)),
        ("side=yes & ask<=0.90", (k["_side"] == "yes") & (k["_ask"] <= 0.90)),
        ("side=yes & ask>=0.91", (k["_side"] == "yes") & (k["_ask"] >= 0.91)),
    ]
    # exact quote-minute cells (prior used coarse ranges only)
    for v in [5, 15, 20, 25, 30]:
        conds.append((f"quote_at_{v}m", (qm.round(2) == float(v))))
    # month cells
    for m, lab in [("09", "Sep"), ("10", "Oct"), ("11", "Nov"), ("12", "Dec")]:
        conds.append((f"month={lab}", k["_month"] == m))
    # line-magnitude cells parsed from ticker threshold token
    num = k["_num"]
    line_conds = [
        ("series=KXNFLREC & line<=3", (k["_series"] == "KXNFLREC") & (num <= 3)),
        ("series=KXNFLREC & line 4-5", (k["_series"] == "KXNFLREC") & (num > 3) & (num <= 5)),
        ("series=KXNFLREC & line>=6", (k["_series"] == "KXNFLREC") & (num >= 6)),
        ("series=KXNFLRECYDS & line<=30", (k["_series"] == "KXNFLRECYDS") & (num <= 30)),
        ("series=KXNFLRECYDS & line 35-60", (k["_series"] == "KXNFLRECYDS") & (num > 30) & (num <= 60)),
        ("series=KXNFLRECYDS & line>=70", (k["_series"] == "KXNFLRECYDS") & (num >= 70)),
        ("series=KXNFLRSHYDS & line<=25", (k["_series"] == "KXNFLRSHYDS") & (num <= 25)),
        ("series=KXNFLRSHYDS & line 30-50", (k["_series"] == "KXNFLRSHYDS") & (num > 25) & (num <= 50)),
        ("series=KXNFLRSHYDS & line>=60", (k["_series"] == "KXNFLRSHYDS") & (num >= 60)),
        ("series=KXNFLPASSYDS & line<=225", (k["_series"] == "KXNFLPASSYDS") & (num <= 225)),
        ("series=KXNFLPASSYDS & line 250-300", (k["_series"] == "KXNFLPASSYDS") & (num > 225) & (num <= 300)),
        ("series=KXNFLPASSYDS & line>=325", (k["_series"] == "KXNFLPASSYDS") & (num >= 325)),
        ("series=KXNFLTOTAL & line<=58", (k["_series"] == "KXNFLTOTAL") & (num <= 58)),
        ("series=KXNFLTOTAL & line 59-65", (k["_series"] == "KXNFLTOTAL") & (num > 58) & (num <= 65)),
        ("series=KXNFLTOTAL & line>=66", (k["_series"] == "KXNFLTOTAL") & (num >= 66)),
        ("series=KXNFLSPREAD & line<=7", (k["_series"] == "KXNFLSPREAD") & (num <= 7)),
        ("series=KXNFLSPREAD & line 8-14", (k["_series"] == "KXNFLSPREAD") & (num > 7) & (num <= 14)),
        ("series=KXNFLSPREAD & line>=15", (k["_series"] == "KXNFLSPREAD") & (num >= 15)),
    ]
    conds += line_conds
    # red-team sub-cells around prior U2-11 and new Receiving-YDS yes
    conds += [
        ("series=KXNFLRECYDS & side=yes & ask<=0.89",
         (k["_series"] == "KXNFLRECYDS") & (k["_side"] == "yes") & (k["_ask"] <= 0.89)),
        ("series=KXNFLRECYDS & side=yes & ask>=0.90",
         (k["_series"] == "KXNFLRECYDS") & (k["_side"] == "yes") & (k["_ask"] >= 0.90)),
        ("series=KXNFLRECYDS & side=yes & quote_width<=1c",
         (k["_series"] == "KXNFLRECYDS") & (k["_side"] == "yes") & (w <= 1.05)),
        ("series=KXNFLRECYDS & side=yes & line>=50",
         (k["_series"] == "KXNFLRECYDS") & (k["_side"] == "yes") & (num >= 50)),
        ("series=KXNFLRECYDS & side=yes & month>=Nov",
         (k["_series"] == "KXNFLRECYDS") & (k["_side"] == "yes") & (k["_month"] >= "11")),
        ("series=KXNFLRECYDS & side=yes & month<=Oct",
         (k["_series"] == "KXNFLRECYDS") & (k["_side"] == "yes") & (k["_month"] <= "10")),
        ("series=KXNFLPASSYDS & side=yes & ask<=0.90",
         (k["_series"] == "KXNFLPASSYDS") & (k["_side"] == "yes") & (k["_ask"] <= 0.90)),
        ("series=KXNFLPASSYDS & side=yes & ask>=0.91",
         (k["_series"] == "KXNFLPASSYDS") & (k["_side"] == "yes") & (k["_ask"] >= 0.91)),
        ("series=KXNFLPASSYDS & side=yes & quote_width<=1c",
         (k["_series"] == "KXNFLPASSYDS") & (k["_side"] == "yes") & (w <= 1.05)),
        ("series=KXNFLPASSYDS & side=yes & line<=175",
         (k["_series"] == "KXNFLPASSYDS") & (k["_side"] == "yes") & (num <= 175)),
        ("series=KXNFLPASSYDS & side=yes & month>=Nov",
         (k["_series"] == "KXNFLPASSYDS") & (k["_side"] == "yes") & (k["_month"] >= "11")),
        ("series=KXNFLPASSYDS & side=yes & month<=Oct",
         (k["_series"] == "KXNFLPASSYDS") & (k["_side"] == "yes") & (k["_month"] <= "10")),
    ]
    return k, conds


# ---------------- U3: fs_parlay_legs NFL 0.80-0.95 book_contract (supporting) ----------------
def build_u3():
    cols = ["sport", "date", "gid", "market", "side", "ask", "hit", "price_source",
            "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te", "f_wind", "f_temp",
            "f_rest", "f_abs_spread", "f_snap", "f_route", "f_target_share",
            "f_wopr", "f_ewm5_usage", "f_ewm5_stat"]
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

    conds = [
        ("pos=QB", f["f_is_qb"] == 1),
        ("pos=RB", f["f_is_rb"] == 1),
        ("pos=WR", f["f_is_wr"] == 1),
        ("pos=TE", f["f_is_te"] == 1),
        ("wind<=5", f["f_wind"] <= 5),
        ("wind 6-10", (f["f_wind"] > 5) & (f["f_wind"] <= 10)),
        ("wind>10", f["f_wind"] > 10),
        ("temp<=50", f["f_temp"] <= 50),
        ("temp 51-65", (f["f_temp"] > 50) & (f["f_temp"] <= 65)),
        ("temp>65", f["f_temp"] > 65),
        ("pos=WR & market=player_receptions", (f["f_is_wr"] == 1) & (f["_market"] == "player_receptions")),
        ("pos=WR & market=player_reception_yds", (f["f_is_wr"] == 1) & (f["_market"] == "player_reception_yds")),
        ("pos=RB & market=player_rush_yds", (f["f_is_rb"] == 1) & (f["_market"] == "player_rush_yds")),
        ("pos=TE & market=player_receptions", (f["f_is_te"] == 1) & (f["_market"] == "player_receptions")),
        ("pos=WR & side=no", (f["f_is_wr"] == 1) & (f["_side"] == "no")),
        ("pos=RB & side=no", (f["f_is_rb"] == 1) & (f["_side"] == "no")),
        ("pos=WR & side=yes", (f["f_is_wr"] == 1) & (f["_side"] == "yes")),
        ("rest=7d & market=player_rush_yds", (f["f_rest"] == 7) & (f["_market"] == "player_rush_yds")),
        ("rest>=8d & side=no", (f["f_rest"] >= 8) & (f["_side"] == "no")),
        ("abs_spread<=3 & market=player_reception_yds",
         (f["f_abs_spread"] <= 3) & (f["_market"] == "player_reception_yds")),
        ("abs_spread>=7 & market=player_rush_yds",
         (f["f_abs_spread"] >= 7) & (f["_market"] == "player_rush_yds")),
        ("role_snap=high & side=yes", (f["_snap_b"] == "high") & (f["_side"] == "yes")),
        ("role_target_share=high & side=yes", (f["_tgt_b"] == "high") & (f["_side"] == "yes")),
        ("role_route=high & market=player_reception_yds",
         (f["_route_b"] == "high") & (f["_market"] == "player_reception_yds")),
        ("role_ewm5_usage=high & side=yes", (f["_use_b"] == "high") & (f["_side"] == "yes")),
        ("wind>10 & market=player_reception_yds",
         (f["f_wind"] > 10) & (f["_market"] == "player_reception_yds")),
        ("temp<=50 & market=player_reception_yds",
         (f["f_temp"] <= 50) & (f["_market"] == "player_reception_yds")),
        ("role_snap=low & side=no", (f["_snap_b"] == "low") & (f["_side"] == "no")),
    ]
    return f, conds


def score_discovery(df, conds, universe, price_col):
    disc = df[df["_holdout"] == 0].copy()
    rows = []
    for i, (rule, mask) in enumerate(conds, start=1):
        md = mask.reindex(disc.index).fillna(False)
        rec = eval_cell(disc, md, price_col, "_cluster", "_fold")
        rows.append(dict(
            variant_id=f"R1-{universe}-{i:02d}", universe=universe, sport="NFL", rule=rule,
            disc_n=rec["n"], disc_hit=rec.get("hit"), disc_price=rec.get("price"),
            disc_edge=rec.get("edge"), disc_p_boot=rec.get("p_boot"),
            wilson_lo=rec.get("wilson_lo"), wilson_hi=rec.get("wilson_hi"),
            dates=rec.get("dates"), games=rec.get("games"),
            folds_tested=rec.get("folds_tested"), folds_same_sign=rec.get("folds_same_sign"),
        ))
    return rows


def score_holdout(df, conds, price_col, wanted_rules):
    """Score ONLY frozen rules once on holdout. Returns dict rule -> metrics."""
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
    # drop the group with largest positive contribution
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
    # Freeze ONLY new U1 discovery-qualified rules. U2/U3 have no holdout rows.
    led["frozen_candidate"] = qualified & (led["universe"] == "U1")
    led["hold_n"] = np.nan
    led["hold_hit"] = np.nan
    led["hold_price"] = np.nan
    led["hold_edge"] = np.nan
    led["hold_dates"] = np.nan

    # Save discovery-only freeze snapshot BEFORE touching holdout
    disc_cols = [c for c in led.columns if not c.startswith("hold_") and c != "verdict"]
    led[disc_cols].to_csv(os.path.join(OUT, "r1_discovery_ledger.csv"), index=False)

    frozen_rules = led[led["frozen_candidate"]]["rule"].tolist()
    # Score frozen U1 rules once on holdout
    if frozen_rules:
        h1 = score_holdout(u1, c1, "_price", set(frozen_rules))
        for rule, rec in h1.items():
            idx = led.index[led["rule"] == rule][0]
            for kk, vv in rec.items():
                led.at[idx, kk] = vv

    # Verdicts: U1 frozen -> CONFIRMED if hold_n>=10 and same sign; INCONCLUSIVE if hold_n<10.
    # U1 not frozen -> NOT CONFIRMED (discovery failed / not frozen; no holdout scoring).
    # U2/U3 -> INCONCLUSIVE (no holdout rows in supplied extract).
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
    led.to_csv(os.path.join(OUT, "r1_final_ledger.csv"), index=False)

    frozen = led[led["frozen_candidate"]].copy()
    with open(os.path.join(OUT, "r1_frozen_rules.json"), "w") as fh:
        json.dump(dict(
            study="GB200-025-R1", lane="A_band_situations", sport="NFL",
            holdout_start=HOLDOUT_START, variant_count_total=int(N),
            bh_q=BH_Q, disc_min_n=DISC_MIN_N, hold_min_n=HOLD_MIN_N,
            frozen_candidates=frozen.to_dict(orient="records"),
        ), fh, indent=1, default=str)

    univ_summary = {
        "U1": univ_baseline(u1, "_price"),
        "U2": univ_baseline(u2, "_price"),
        "U3": univ_baseline(u3, "_price"),
    }
    vc = led["verdict"].value_counts().to_dict()

    # -------- Red-team diagnostics (discovery only for U1; U2/U3 have no holdout) --------
    u1_disc = u1[u1["_holdout"] == 0].copy()
    c1_map = dict(c1)
    def u1_mask(rule):
        return c1_map[rule]
    diag = {
        "u1_structure": {
            "prot_true_n": int((u1_disc["_prot"]).sum()),
            "prot_true_and_side_yes_n": int((u1_disc["_prot"] & (u1_disc["_side"] == "yes")).sum()),
            "prot_true_and_side_no_n": int((u1_disc["_prot"] & (u1_disc["_side"] == "no")).sum()),
            "prot_true_dates": sorted(u1_disc.loc[u1_disc["_prot"], "_date"].unique().tolist()),
            "prot_true_date_counts": u1_disc.loc[u1_disc["_prot"], "_date"].value_counts().sort_index().to_dict(),
        },
        "u1_loo": {},
        "u1_concentration": {},
        "u2_redteam": {},
        "u3_coverage": {
            "f_b2b_nonnull": 0,
            "f_three_in_four_nonnull": 0,
            "f_travel_nonnull": 0,
            "weather_nonnull": int(u3["f_wind"].notna().sum()),
        },
    }
    # Diagnostics masks include prior GB200-025 candidate rules for red-team only
    u1_diag_masks = dict(c1_map)
    u1_diag_masks["side=yes"] = (u1["_side"] == "yes")
    u1_diag_masks["prot=true"] = u1["_prot"]
    u1_diag_masks["side=no"] = (u1["_side"] == "no")
    # U1 LOO for key red-team rules
    for rule in ["side=yes", "side=yes & prot=false", "prot=true", "side=no"]:
        diag["u1_loo"][rule] = loo_date_diag(u1, u1_diag_masks[rule], "_price")
    # U1 per-date edges for prot=true and side=yes (discovery only)
    for rule in ["prot=true", "side=yes"]:
        m = u1_diag_masks[rule]
        d = u1_disc[m.reindex(u1_disc.index).fillna(False)]
        if len(d):
            recs = []
            for dt in sorted(d["_date"].unique()):
                s = d[d["_date"] == dt]
                recs.append(dict(date=dt, n=int(len(s)),
                                 edge_pp=round(float(s["hit"].mean() - s["_price"].mean()) * 100, 2)))
            diag["u1_concentration"][rule] = recs

    # U2 red-team for key candidates
    u2_disc = u2[u2["_holdout"] == 0].copy()
    c2_map = dict(c2)
    c2_map["stat=Passing & side=yes"] = (u2["stat_family"] == "Passing") & (u2["_side"] == "yes")
    c2_map["stat=Receiving & side=yes"] = (u2["stat_family"] == "Receiving") & (u2["_side"] == "yes")
    for rule in ["stat=Passing & side=yes", "series=KXNFLRECYDS & side=yes", "side=yes",
                 "series=KXNFLREC & side=yes"]:
        m = c2_map.get(rule)
        if m is None:
            continue
        d = u2_disc[m.reindex(u2_disc.index).fillna(False)]
        if len(d) == 0:
            continue
        per_fold = []
        for f in sorted(d["_fold"].dropna().unique()):
            sf = d[d["_fold"] == f]
            per_fold.append(dict(fold=int(f), n=int(len(sf)),
                                 hit=round(float(sf["hit"].mean()), 4),
                                 ask=round(float(sf["_price"].mean()), 4),
                                 edge_pp=round(float(sf["hit"].mean() - sf["_price"].mean()) * 100, 2)))
        per_month = []
        for mo in sorted(d["_month"].unique()):
            sm = d[d["_month"] == mo]
            per_month.append(dict(month=mo, n=int(len(sm)),
                                  edge_pp=round(float(sm["hit"].mean() - sm["_price"].mean()) * 100, 2)))
        loo = []
        for dt in sorted(d["_date"].unique()):
            s2 = d[d["_date"] != dt]
            if len(s2) >= 10:
                loo.append(float(s2["hit"].mean() - s2["_price"].mean()))
        diag["u2_redteam"][rule] = dict(
            n=int(len(d)),
            edge_pp=round(float(d["hit"].mean() - d["_price"].mean()) * 100, 2),
            per_fold=per_fold, per_month=per_month,
            loo_min_pp=round(min(loo) * 100, 2) if loo else None,
            loo_max_pp=round(max(loo) * 100, 2) if loo else None,
            player_concentration=concentration_diag(u2, m, "_price", "player"),
            game_concentration=concentration_diag(u2, m, "_price", "_cluster", top_k=5),
        )

    # Top discovery cells by |edge| n>=20
    dd = led[led["disc_n"] >= 20].copy()
    dd["abs_edge"] = dd["disc_edge"].abs()
    top_cells = dd.sort_values("abs_edge", ascending=False).head(25).to_dict(orient="records")

    out = dict(
        study="GB200-025-R1", lane="A_band_situations", sport="NFL",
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
    with open(os.path.join(OUT, "r1_summary.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=str)

    # concise prints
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
    print("\nTop 20 discovery cells |edge| n>=20:")
    cols = ["variant_id", "universe", "rule", "direction", "disc_n", "disc_hit", "disc_price",
            "disc_edge", "disc_p_boot", "bh_q", "folds_same_sign", "folds_tested", "verdict"]
    print(dd.sort_values("abs_edge", ascending=False).head(20)[cols].round(4).to_string(index=False))
    print("\nU1 structure:", diag["u1_structure"])
    print("\nU2 redteam:")
    for k, v in diag["u2_redteam"].items():
        print(" ", k, "n=", v["n"], "edge=", v["edge_pp"], "loo=", v["loo_min_pp"], v["loo_max_pp"],
              "folds=", v["per_fold"], "months=", v["per_month"])


if __name__ == "__main__":
    main()
