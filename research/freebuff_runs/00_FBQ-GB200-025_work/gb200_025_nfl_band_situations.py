#!/usr/bin/env python3
"""GB200-025 NFL A_band_situations: situations inside the 80-95c price band.

Research only. Read-only inputs. NFL only, never pooled with other sports.
Holdout = real distinct NFL legs placed on/after 2026-12-28 (scored once, after
all discovery variants and freeze rules are set).
"""
import json, os, math
import numpy as np
import pandas as pd

BASE = "/workspace/master-betting/research/gb200_zero_miss"
INP = os.path.join(BASE, "inputs")
OUT = "/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-025_work"
RNG_SEED = 20261230
B = 2000
HOLDOUT_START = "2026-12-28"
HOLD_MIN_N = 10          # pre-specified minimum holdout n for a verdict
DISC_MIN_N = 20          # pre-specified minimum discovery n for candidate freeze
BH_Q = 0.10

rng_global = np.random.default_rng(RNG_SEED)


def wilson(hits, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = hits / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def boot_p(d, clusters, B=B):
    """Cluster-bootstrap two-sided p for mean(d)==0. Deterministic seed per call."""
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
    """Split ordered unique dates into folds with roughly equal leg counts."""
    s = pd.Series(dates)
    vc = s.value_counts()
    ud = sorted(vc.index.tolist())
    total = len(s)
    folds, cum = {}, 0
    for i, d in enumerate(ud):
        # put date into fold based on cumulative share before it
        f = min(n_folds - 1, int(cum / total * n_folds))
        folds[d] = f
        cum += vc[d]
    return folds


def eval_cell(df, mask, price_col, cluster_col, fold_col, hold_col="is_holdout"):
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
    # fold stability (discovery rows only)
    folds_tested = 0
    folds_same = 0
    for f in sorted(sub[fold_col].dropna().unique()):
        sf = sub[sub[fold_col] == f]
        if len(sf) >= 10:
            ef = sf["hit"].mean() - sf[price_col].mean()
            folds_tested += 1
            if ef * edge > 0:
                folds_same += 1
    rec.update(dict(folds_tested=folds_tested, folds_same_sign=folds_same))
    return rec


def build_u1():
    rd = pd.read_parquet(os.path.join(INP, "real_distinct_legs.parquet"))
    n = rd[rd["sport"].astype(str).str.upper() == "NFL"].copy()
    n = n[(n["price"] >= 0.80) & (n["price"] <= 0.95)].copy()
    n["_date"] = n["placed_date"].astype(str)
    n["_price"] = n["price"]
    n["_cluster"] = n["game_key"].fillna(n["market_ticker"].astype(str))
    n["_holdout"] = ((n["is_holdout"] == 1) | (n["_date"] >= HOLDOUT_START)).astype(int)
    # sanity: is_holdout matches date rule
    assert (n["is_holdout"] == n["_holdout"]).all(), "holdout flag mismatch"

    disc = n[n["_holdout"] == 0].copy()
    folds = assign_folds(disc["_date"].tolist(), 3)
    n["_fold"] = n["_date"].map(folds)

    # pre-specified feature buckets
    n["_live"] = np.where(n["live"].isna(), "unknown",
                          np.where(n["live"].astype(str).str.lower() == "true", "live", "pregame"))
    n["_lead_b"] = np.where(n["live"] == True, "live_neg",
                    np.where(n["lead_h"].isna(), "unknown",
                    np.where(n["lead_h"] < 0, "live_neg",
                    np.where(n["lead_h"] <= 1, "<=1h",
                    np.where(n["lead_h"] <= 4, "1-4h",
                    np.where(n["lead_h"] <= 12, "4-12h", ">=12h"))))))
    gap = n["model_p"] - n["price"]
    n["_gap"] = np.where(n["model_p"].isna(), "no_model",
                np.where(gap < -0.05, "<-5c",
                np.where(gap < -0.01, "-5..-1c",
                np.where(gap <= 0.01, "~0", ">+1c"))))
    calgap = n["cal_p"] - n["price"]
    n["_cal"] = np.where(n["cal_p"].isna(), "no_cal",
                np.where(calgap < -0.005, "cal_below",
                np.where(calgap > 0.005, "cal_above", "cal_eq")))
    n["_price_b"] = pd.cut(n["price"], bins=[0.7999, 0.8499, 0.8999, 0.9501],
                           labels=["0.80-0.84", "0.85-0.89", "0.90-0.95"]).astype(str)
    n["_injury"] = np.where(n["injury_status"].isna(), "not_listed", n["injury_status"].astype(str))

    conds = []
    for mt in ["prop_recyds", "prop_td", "prop_rec", "prop_rshyds", "prop_passyds", "spread", "total", "team_total"]:
        conds.append((f"mtype={mt}", n["mtype"] == mt))
    for s in ["yes", "no"]:
        conds.append((f"side={s}", n["side"] == s))
    for pb in ["0.80-0.84", "0.85-0.89", "0.90-0.95"]:
        conds.append((f"price={pb}", n["_price_b"] == pb))
    for lv in ["pregame", "live", "unknown"]:
        conds.append((f"live={lv}", n["_live"] == lv))
    for pr in [True, False]:
        conds.append((f"prot={str(pr).lower()}", n["prot"] == pr))
    for lb in ["live_neg", "<=1h", "1-4h", "4-12h", ">=12h", "unknown"]:
        conds.append((f"lead={lb}", n["_lead_b"] == lb))
    for gb in ["<-5c", "-5..-1c", "~0", ">+1c", "no_model"]:
        conds.append((f"model_gap={gb}", n["_gap"] == gb))
    for cb in ["cal_below", "cal_eq", "cal_above", "no_cal"]:
        conds.append((f"cal_gap={cb}", n["_cal"] == cb))
    conds.append(("injury=Active", n["_injury"] == "Active"))
    for m2 in ["prop_recyds", "prop_td", "prop_rec", "alt_spread", "prop_rshyds", "prop_passyds"]:
        conds.append((f"mtype2={m2}", n["mtype2"] == m2))
    # pre-specified composites (defined from situation semantics, not holdout)
    conds += [
        ("pregame & not prot", (n["_live"] == "pregame") & (~n["prot"])),
        ("prot & price>=0.90", n["prot"] & (n["price"] >= 0.90)),
        ("side=no & prop_recyds", (n["side"] == "no") & (n["mtype"] == "prop_recyds")),
        ("side=yes & price>=0.90", (n["side"] == "yes") & (n["price"] >= 0.90)),
        ("model_gap<-1c", (n["model_p"].notna()) & (gap < -0.01)),
        ("unknown live & price<0.85", (n["_live"] == "unknown") & (n["price"] < 0.85)),
    ]
    return n, conds


def build_u2():
    kl = pd.read_csv(os.path.join(INP, "kalshi_legs_85_95.csv.gz"))
    k = kl[kl["sport"].astype(str).str.upper() == "NFL"].copy()
    k = k[(k["ask"] >= 0.85) & (k["ask"] <= 0.95)].copy()
    k["hit"] = k["outcome_hit"].astype(int)
    k["_date"] = k["date"].astype(str)
    k["_price"] = k["ask"]
    k["_cluster"] = k["game"].fillna(k["kalshi_ticker"].astype(str))
    k["_holdout"] = 0  # no rows on/after 2026-12-28
    folds = assign_folds(k["_date"].tolist(), 3)
    k["_fold"] = k["_date"].map(folds)

    k["_ask_b"] = pd.cut(k["ask"], bins=[0.8499, 0.8799, 0.9099, 0.9299, 0.9501],
                         labels=["0.85-0.87", "0.88-0.90", "0.91-0.92", "0.93-0.95"]).astype(str)
    qm = k["quote_minutes_before_start"]
    k["_time_b"] = np.where(qm <= 10, "<=10m",
                   np.where(qm <= 20, "10-20m",
                   np.where(qm <= 30, "20-30m", ">30m")))
    w = (k["ask"] - k["bid"]) * 100.0
    k["_width_b"] = np.where(w <= 1.05, "<=1c",
                    np.where(w <= 2.05, "2c",
                    np.where(w <= 3.05, "3c", ">=4c")))

    conds = []
    for sf in ["Receiving", "Rushing", "Passing", "Spread", "Total"]:
        conds.append((f"stat={sf}", k["stat_family"] == sf))
    for sf, sd in [("Receiving", "no"), ("Receiving", "yes"), ("Rushing", "no"), ("Rushing", "yes"),
                   ("Passing", "no"), ("Passing", "yes"), ("Spread", "no"), ("Total", "no"), ("Total", "yes")]:
        conds.append((f"stat={sf} & side={sd}", (k["stat_family"] == sf) & (k["side"] == sd)))
    for ab in ["0.85-0.87", "0.88-0.90", "0.91-0.92", "0.93-0.95"]:
        conds.append((f"ask={ab}", k["_ask_b"] == ab))
    for tb in ["<=10m", "10-20m", "20-30m", ">30m"]:
        conds.append((f"quote_time={tb}", k["_time_b"] == tb))
    for wb in ["<=1c", "2c", "3c", ">=4c"]:
        conds.append((f"quote_width={wb}", k["_width_b"] == wb))
    for ab in ["0.85-0.87", "0.88-0.90", "0.91-0.92", "0.93-0.95"]:
        conds.append((f"ask={ab} & side=no", (k["_ask_b"] == ab) & (k["side"] == "no")))
    conds += [
        ("stat=Receiving & ask>=0.91", (k["stat_family"] == "Receiving") & (k["ask"] >= 0.91)),
        ("stat=Receiving & ask<=0.90", (k["stat_family"] == "Receiving") & (k["ask"] <= 0.90)),
        ("stat=Rushing & ask>=0.91", (k["stat_family"] == "Rushing") & (k["ask"] >= 0.91)),
        ("stat=Passing & ask>=0.91", (k["stat_family"] == "Passing") & (k["ask"] >= 0.91)),
        ("side=no & quote_time<=15m", (k["side"] == "no") & (k["quote_minutes_before_start"] <= 15)),
        ("side=no & quote_width<=1c", (k["side"] == "no") & (k["_width_b"] == "<=1c")),
        ("stat=Receiving & side=no & ask>=0.91",
         (k["stat_family"] == "Receiving") & (k["side"] == "no") & (k["ask"] >= 0.91)),
    ]
    return k, conds


def build_u3():
    cols = ["sport", "season", "date", "gid", "market", "side", "ask", "fair", "hit",
            "price_source", "line", "alt_dist", "f_rest", "f_abs_spread", "f_total",
            "f_implied", "f_alt_line", "f_line_vs_modal", "f_snap", "f_route",
            "f_target_share", "f_wopr", "f_ewm5_usage", "f_ewm5_stat"]
    fs = pd.read_parquet(os.path.join(INP, "fs_parlay_legs.parquet"), columns=cols)
    f = fs[(fs["sport"].astype(str).str.upper() == "NFL") &
           (fs["ask"] >= 0.80) & (fs["ask"] <= 0.95)].copy()
    f["_date"] = f["date"].astype(str)
    f["_price"] = f["ask"]
    f["_cluster"] = f["gid"].astype(str)
    f["_holdout"] = 0
    folds = assign_folds(f["_date"].tolist(), 3)
    f["_fold"] = f["_date"].map(folds)

    f["_ask_b"] = pd.cut(f["ask"], bins=[0.7999, 0.8499, 0.8999, 0.9501],
                         labels=["0.80-0.84", "0.85-0.89", "0.90-0.95"]).astype(str)
    f["_rest_b"] = np.where(f["f_rest"] <= 6, "<=6d", np.where(f["f_rest"] <= 7, "7d", ">=8d"))
    f["_spread_b"] = np.where(f["f_abs_spread"] <= 3, "<=3", np.where(f["f_abs_spread"] <= 6.5, "3.5-6.5", ">=7"))
    f["_total_b"] = np.where(f["f_total"] <= 40, "<=40", np.where(f["f_total"] <= 45, "41-45", ">=46"))
    f["_implied_b"] = np.where(f["f_implied"] <= 18.5, "<=18.5", np.where(f["f_implied"] <= 24, "19-24", ">=24.5"))
    f["_altline_b"] = np.where(f["f_alt_line"] <= 5, "<=5", np.where(f["f_alt_line"] <= 20, "5.5-20", ">20"))
    f["_lvm_b"] = np.where(f["f_line_vs_modal"] <= 1, "<=1", np.where(f["f_line_vs_modal"] <= 5, "1.5-5", ">5"))
    for col, nm in [("f_snap", "_snap_b"), ("f_route", "_route_b"), ("f_target_share", "_tgt_b"),
                    ("f_wopr", "_wopr_b"), ("f_ewm5_usage", "_use_b"), ("f_ewm5_stat", "_ewm_b")]:
        q1, q2 = f[col].quantile([1/3, 2/3]).tolist()
        f[nm] = np.where(f[col] <= q1, "low", np.where(f[col] <= q2, "mid", "high"))

    conds = []
    for m in ["player_reception_yds", "player_receptions", "player_rush_yds"]:
        conds.append((f"market={m}", f["market"] == m))
    for s in ["NO", "YES"]:
        conds.append((f"side={s.lower()}", f["side"] == s))
    for m in ["player_reception_yds", "player_receptions", "player_rush_yds"]:
        for s in ["NO", "YES"]:
            conds.append((f"market={m} & side={s.lower()}", (f["market"] == m) & (f["side"] == s)))
    for ab in ["0.80-0.84", "0.85-0.89", "0.90-0.95"]:
        conds.append((f"ask={ab}", f["_ask_b"] == ab))
    for rb in ["<=6d", "7d", ">=8d"]:
        conds.append((f"rest={rb}", f["_rest_b"] == rb))
    for sb in ["<=3", "3.5-6.5", ">=7"]:
        conds.append((f"abs_spread={sb}", f["_spread_b"] == sb))
    for tb in ["<=40", "41-45", ">=46"]:
        conds.append((f"total={tb}", f["_total_b"] == tb))
    for ib in ["<=18.5", "19-24", ">=24.5"]:
        conds.append((f"implied={ib}", f["_implied_b"] == ib))
    for ab in ["<=5", "5.5-20", ">20"]:
        conds.append((f"alt_line={ab}", f["_altline_b"] == ab))
    for lb in ["<=1", "1.5-5", ">5"]:
        conds.append((f"line_vs_modal={lb}", f["_lvm_b"] == lb))
    for nm, label in [("_snap_b", "snap"), ("_route_b", "route"), ("_tgt_b", "target_share"),
                      ("_wopr_b", "wopr"), ("_use_b", "ewm5_usage"), ("_ewm_b", "ewm5_stat")]:
        for lvl in ["low", "mid", "high"]:
            conds.append((f"role_{label}={lvl}", f[nm] == lvl))
    conds += [
        ("market=reception_yds & side=no", (f["market"] == "player_reception_yds") & (f["side"] == "NO")),
        ("market=receptions & side=no", (f["market"] == "player_receptions") & (f["side"] == "NO")),
        ("market=rush_yds & side=no", (f["market"] == "player_rush_yds") & (f["side"] == "NO")),
        ("abs_spread<=3 & side=no", (f["_spread_b"] == "<=3") & (f["side"] == "NO")),
        ("role_snap=high & side=no", (f["_snap_b"] == "high") & (f["side"] == "NO")),
        ("role_target_share=high & market=reception_yds",
         (f["_tgt_b"] == "high") & (f["market"] == "player_reception_yds")),
    ]
    return f, conds


def score_universe(df, conds, universe, price_col):
    rows = []
    for i, (rule, mask) in enumerate(conds, start=1):
        d_all = df
        d_disc = df[df["_holdout"] == 0]
        d_hold = df[df["_holdout"] == 1]
        # evaluate discovery
        rec = eval_cell(d_disc, mask.reindex(d_disc.index).fillna(False), price_col, "_cluster", "_fold")
        # holdout (scored after discovery; values reported only)
        hrec = eval_cell(d_hold, mask.reindex(d_hold.index).fillna(False), price_col, "_cluster", "_fold")
        row = {
            "variant_id": f"{universe}-{i:02d}",
            "universe": universe,
            "sport": "NFL",
            "rule": rule,
            "disc_n": rec["n"],
            "disc_hit": rec.get("hit"),
            "disc_price": rec.get("price"),
            "disc_edge": rec.get("edge"),
            "disc_p_boot": rec.get("p_boot"),
            "wilson_lo": rec.get("wilson_lo"),
            "wilson_hi": rec.get("wilson_hi"),
            "dates": rec.get("dates"),
            "games": rec.get("games"),
            "folds_tested": rec.get("folds_tested"),
            "folds_same_sign": rec.get("folds_same_sign"),
            "hold_n": hrec["n"],
            "hold_hit": hrec.get("hit"),
            "hold_price": hrec.get("price"),
            "hold_edge": hrec.get("edge"),
            "hold_dates": hrec.get("dates"),
        }
        rows.append(row)
    return rows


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


def main():
    res = []
    # --- U1: real distinct Kalshi ticket legs NFL 0.80-0.95 ---
    u1, c1 = build_u1()
    res += score_universe(u1, c1, "U1", "_price")
    # --- U2: Kalshi 85-95 pregame NFL ---
    u2, c2 = build_u2()
    res += score_universe(u2, c2, "U2", "_price")
    # --- U3: fs_parlay_legs NFL 0.80-0.95 (book_contract supporting only) ---
    u3, c3 = build_u3()
    res += score_universe(u3, c3, "U3", "_price")

    led = pd.DataFrame(res)
    N = len(led)
    p = led["disc_p_boot"].fillna(1.0).values
    led["bh_q"] = bh_adjust(p, BH_Q)
    led["bh_pass"] = led["bh_q"] <= BH_Q
    led["bonf_pass"] = led["disc_p_boot"] <= (0.05 / N)
    led["direction"] = np.where(led["disc_edge"] >= 0, "KEEP", "AVOID")
    # pre-specified discovery qualification
    qualified = (
        (led["disc_n"] >= DISC_MIN_N) &
        led["bh_pass"] &
        (led["folds_tested"] >= 2) &
        (led["folds_same_sign"] >= 2) &
        (led["folds_same_sign"] >= led["folds_tested"] * 0.5)
    )
    led["disc_qualified"] = qualified
    # Frozen candidates = discovery-qualified and universe has a real holdout (U1)
    led["frozen_candidate"] = qualified & (led["universe"] == "U1")
    # Holdout verdict (pre-specified): only U1 has holdout rows
    def verdict(r):
        if r["universe"] != "U1":
            return "INCONCLUSIVE"
        if r["hold_n"] < HOLD_MIN_N or pd.isna(r["hold_edge"]):
            return "INCONCLUSIVE"
        same = (r["hold_edge"] * r["disc_edge"]) > 0
        if r["frozen_candidate"] and same:
            return "CONFIRMED"
        return "NOT CONFIRMED"
    led["verdict"] = led.apply(verdict, axis=1)
    # For reproducible independent columns, mark holdout rows scored
    led.to_csv(os.path.join(OUT, "gb200_025_final_ledger.csv"), index=False)

    # Discovery-only ledger (freeze snapshot)
    disc_cols = [c for c in led.columns if not c.startswith("hold_") and c != "verdict"]
    led[disc_cols + ["frozen_candidate"]].to_csv(
        os.path.join(OUT, "gb200_025_discovery_ledger.csv"), index=False)

    frozen = led[led["frozen_candidate"]].copy()
    frozen_records = frozen.to_dict(orient="records")
    with open(os.path.join(OUT, "frozen_rules.json"), "w") as fh:
        json.dump(dict(study="GB200-025", lane="A_band_situations", sport="NFL",
                       holdout_start=HOLDOUT_START, variant_count_total=int(N),
                       bh_q=BH_Q, disc_min_n=DISC_MIN_N, hold_min_n=HOLD_MIN_N,
                       frozen_candidates=frozen_records), fh, indent=1, default=str)

    # summary
    def dict_univ(df, name):
        d = df[df["universe"] == name]
        r = {}
        if len(d):
            # baseline from universe table, computed separately below; not needed here
            pass
        return r

    univ_summary = {}
    for name, (price_len, disc_n, hold_n, disc_hit, disc_price, hold_hit, hold_price,
               disc_dates, hold_dates, disc_games, hold_games) in {
        "U1": (None, int((u1._holdout == 0).sum()), int((u1._holdout == 1).sum()),
               float(u1[u1._holdout == 0].hit.mean()), float(u1[u1._holdout == 0]._price.mean()),
               float(u1[u1._holdout == 1].hit.mean()) if (u1._holdout == 1).any() else None,
               float(u1[u1._holdout == 1]._price.mean()) if (u1._holdout == 1).any() else None,
               int(u1[u1._holdout == 0]._date.nunique()),
               int(u1[u1._holdout == 1]._date.nunique()),
               int(u1[u1._holdout == 0]._cluster.nunique()),
               int(u1[u1._holdout == 1]._cluster.nunique())),
        "U2": (None, int(len(u2)), 0, float(u2.hit.mean()), float(u2._price.mean()), None, None,
               int(u2._date.nunique()), 0, int(u2._cluster.nunique()), 0),
        "U3": (None, int(len(u3)), 0, float(u3.hit.mean()), float(u3._price.mean()), None, None,
               int(u3._date.nunique()), 0, int(u3._cluster.nunique()), 0),
    }.items():
        univ_summary[name] = dict(
            disc_n=disc_n, hold_n=hold_n,
            disc_hit=disc_hit, disc_price=disc_price,
            disc_edge=round(disc_hit - disc_price, 6),
            hold_hit=hold_hit, hold_price=hold_price,
            hold_edge=(round(hold_hit - hold_price, 6) if hold_hit is not None else None),
            disc_dates=disc_dates, hold_dates=hold_dates,
            disc_games=disc_games, hold_games=hold_games,
        )

    vc = led["verdict"].value_counts().to_dict()
    summary = dict(
        study="GB200-025", lane="A_band_situations", sport="NFL",
        variant_count_total=int(N),
        universes=univ_summary,
        bh_q10_pass=int(led["bh_pass"].sum()),
        bonferroni_05_pass=int(led["bonf_pass"].sum()),
        disc_qualified=int(led["disc_qualified"].sum()),
        frozen_candidates=int(led["frozen_candidate"].sum()),
        verdict_counts=vc,
        confirmed=led[led["verdict"] == "CONFIRMED"][["variant_id", "universe", "rule", "direction"]].to_dict(orient="records"),
        frozen_results=frozen[["variant_id", "universe", "rule", "direction", "disc_n", "disc_hit",
                               "disc_price", "disc_edge", "disc_p_boot", "bh_q", "folds_same_sign",
                               "folds_tested", "hold_n", "hold_hit", "hold_price", "hold_edge",
                               "verdict"]].to_dict(orient="records"),
        top_discovery_notes=[],
    )
    with open(os.path.join(OUT, "gb200_025_summary.json"), "w") as fh:
        json.dump(summary, fh, indent=1, default=str)

    # print concise summary
    print("Variants:", N, "| BH pass:", int(led.bh_pass.sum()), "| Bonf pass:", int(led.bonf_pass.sum()),
          "| qualified:", int(qualified.sum()), "| frozen:", len(frozen))
    print("Verdicts:", vc)
    print("\nUniverse baselines:")
    for k, v in univ_summary.items():
        print(f"  {k}: disc n={v['disc_n']} hit={v['disc_hit']:.4f} price={v['disc_price']:.4f} edge={v['disc_edge']*100:+.2f}pp "
              f"(dates={v['disc_dates']}, games={v['disc_games']}); hold n={v['hold_n']} hit={v['hold_hit']} price={v['hold_price']} edge={v['hold_edge']}")
    print("\nFrozen candidates (U1):")
    if len(frozen):
        print(frozen[["variant_id", "rule", "direction", "disc_n", "disc_hit", "disc_price", "disc_edge",
                      "disc_p_boot", "bh_q", "folds_same_sign", "folds_tested",
                      "hold_n", "hold_hit", "hold_price", "hold_edge", "verdict"]].round(4).to_string(index=False))
    else:
        print("  none")
    print("\nTop 15 discovery cells by |edge| (n>=20):")
    dd = led[led["disc_n"] >= 20].copy()
    dd["abs_edge"] = dd["disc_edge"].abs()
    print(dd.sort_values("abs_edge", ascending=False).head(15)[
        ["variant_id", "universe", "rule", "direction", "disc_n", "disc_hit", "disc_price",
         "disc_edge", "disc_p_boot", "bh_q", "folds_same_sign", "folds_tested", "verdict"]].round(4).to_string(index=False))
    print("\nHoldout-covered variants (U1, sorted by hold_n):")
    h = led[(led["universe"] == "U1") & (led["hold_n"] >= HOLD_MIN_N)].sort_values("hold_n", ascending=False)
    print(h[["variant_id", "rule", "direction", "disc_n", "disc_edge", "disc_p_boot", "folds_same_sign",
             "folds_tested", "hold_n", "hold_hit", "hold_price", "hold_edge", "verdict"]].round(4).to_string(index=False))


if __name__ == "__main__":
    main()
