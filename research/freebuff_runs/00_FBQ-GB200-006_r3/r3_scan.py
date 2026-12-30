import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd

INP = Path(os.environ.get("AGENT37_INPUT_DIR", "/workspace/master-betting/research/gb200_zero_miss/inputs"))
OUT = Path(os.environ["AGENT37_OUTPUT_DIR"])
OUT.mkdir(parents=True, exist_ok=True)
B = 3000
RNG = np.random.default_rng(20261230)

k = pd.read_csv(INP / "kalshi_legs_85_95.csv.gz")
u1 = k[k.sport == "NBA"].copy()
u1["date"] = pd.to_datetime(u1["date"]).dt.date
u1["ask_r"] = np.round(u1["ask"].astype(float), 2)
u1["spread_cents"] = np.round(u1["ask"].astype(float) - u1["bid"].astype(float), 2)
u1["game_id"] = u1["game"]
u1["__price"] = u1["ask_r"]
u1["hit"] = u1["outcome_hit"].astype(int)

r = pd.read_parquet(INP / "real_distinct_legs.parquet")
r = r[r.sport == "nba"].copy()
r["date"] = pd.to_datetime(r["placed_date"]).dt.date
r["price_r"] = np.round(r["price"].astype(float), 2)
r["is_prop"] = r["mtype"].str.startswith("prop_")
r["is_game_line"] = r["mtype"].isin(["spread", "total", "team_total", "moneyline"])
band = (r["price_r"] >= 0.80 - 1e-9) & (r["price_r"] <= 0.95 + 1e-9)
u2 = r[(r["is_holdout"] == 0) & band].copy()
hold = r[(r["is_holdout"] == 1) & band].copy()
u2["__price"] = u2["price_r"]
u2["hit"] = u2["hit"].astype(int)
hold["__price"] = hold["price_r"]


def add_folds(df, n_folds=4):
    dates = sorted(df["date"].unique())
    counts = df.groupby("date").size().reindex(dates).fillna(0).values
    cum = np.cumsum(counts)
    total = cum[-1]
    targets = np.linspace(0, total, n_folds + 1)[1:-1]
    mids = cum - counts / 2.0
    fold_map = {d: min(int(np.searchsorted(targets, m, side="right")), n_folds - 1) for d, m in zip(dates, mids)}
    df["fold"] = df["date"].map(fold_map).astype(int)
    return df


u1 = add_folds(u1)
u2 = add_folds(u2)


def wilson(hits, n, z=1.96):
    if n <= 0:
        return (np.nan, np.nan)
    p = hits / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def make_boot(df, cluster_col, seed):
    rng = np.random.default_rng(seed)
    clusters = df[cluster_col].dropna().unique()
    cidx = {c: i for i, c in enumerate(clusters)}
    G = len(clusters)
    row_cluster = df[cluster_col].map(cidx).values
    counts = rng.multinomial(G, np.full(G, 1.0 / G), size=B)
    return dict(G=G, rc=row_cluster, counts=counts.astype(float))


BOOT = {
    ("U1", "date"): make_boot(u1, "date", 11),
    ("U1", "game"): make_boot(u1, "game_id", 12),
    ("U2", "date"): make_boot(u2, "date", 13),
    ("U2", "game"): make_boot(u2, "game_key", 14),
}


def cluster_stats(mask, df, b):
    rows = np.where(mask)[0]
    if len(rows) == 0:
        return None
    rc = b["rc"][rows]
    G, counts = b["G"], b["counts"]
    n_c = np.bincount(rc, minlength=G).astype(float)
    h_c = np.bincount(rc, weights=df["hit"].values[rows].astype(float), minlength=G)
    p_c = np.bincount(rc, weights=df["__price"].values[rows].astype(float), minlength=G)
    nb = counts @ n_c
    with np.errstate(divide="ignore", invalid="ignore"):
        hb = (counts @ h_c) / nb
        pb = (counts @ p_c) / nb
        eb = hb - pb
    ok = np.isfinite(hb) & np.isfinite(pb) & (nb > 0)
    return hb[ok], pb[ok], eb[ok]


def pvals(mask, df, b):
    st = cluster_stats(mask, df, b)
    if st is None:
        return (1.0, 1.0)
    hb, _, eb = st
    p_acc = ((hb <= 0.90).sum() + 1) / (len(hb) + 1)
    p_edge = ((eb <= 0).sum() + 1) / (len(eb) + 1)
    return (float(min(1.0, p_acc)), float(min(1.0, p_edge)))


def contrast_p(m_a, m_b, df, b, field="edge"):
    sa, sb = cluster_stats(m_a, df, b), cluster_stats(m_b, df, b)
    if sa is None or sb is None:
        return (np.nan, np.nan)
    da = sa[2] if field == "edge" else sa[0]
    db = sb[2] if field == "edge" else sb[0]
    L = min(len(da), len(db))
    diff = da[:L] - db[:L]
    p_neg = ((diff <= 0).sum() + 1) / (L + 1)
    p_pos = ((diff >= 0).sum() + 1) / (L + 1)
    return (float(min(1.0, 2 * min(p_neg, p_pos))), float(diff.mean()))


def bh_qvalues(p):
    p = np.asarray(p, dtype=float)
    p = np.where(np.isfinite(p), p, 1.0)
    m = len(p)
    order = np.argsort(p)
    ranked = p[order]
    q = ranked * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.minimum(q, 1.0)
    out = np.empty(m)
    out[order] = q
    return out


sp = u1["stat_family"]
qmin = u1["quote_minutes_before_start"]
wide = u1["spread_cents"] >= 0.0299
tight = u1["spread_cents"] <= 0.0101
early = qmin > 120
late = qmin <= 30
yes = u1["side"].eq("yes")
no = u1["side"].eq("no")

b_lo = u1["ask_r"] < 0.90
b_mid = (u1["ask_r"] >= 0.90) & (u1["ask_r"] < 0.93)
b_hi = u1["ask_r"] >= 0.93
bands = [("85-90", b_lo), ("90-93", b_mid), ("93-95", b_hi)]

sp_mask = sp.eq("Spread")
sp_ex = u1.loc[sp_mask, "kalshi_ticker"].str.extract(r"-([A-Z]{3})(\d+(?:\.\d+)?)$")
u1["sp_team"] = pd.Series(pd.NA, index=u1.index, dtype="object")
u1["sp_line"] = np.nan
u1.loc[sp_mask, "sp_team"] = sp_ex[0].astype(str).values
u1.loc[sp_mask, "sp_line"] = sp_ex[1].astype(float).values
u1["sp_anchor"] = u1.groupby(["game_id", "sp_team"])["sp_line"].transform("min")
u1["sp_depth"] = u1["sp_line"] - u1["sp_anchor"]
fav = u1.loc[sp_mask].groupby("game_id").apply(
    lambda d: d.loc[d["sp_anchor"].idxmin(), "sp_team"] if len(d) else None, include_groups=False
)
u1["sp_fav_team"] = u1["game_id"].map(fav)
sp_fav = sp_mask & u1["sp_team"].eq(u1["sp_fav_team"])
sp_dog = sp_mask & ~sp_fav

tot_mask = sp.eq("Total")
u1["tot_line"] = np.nan
u1.loc[tot_mask, "tot_line"] = u1.loc[tot_mask, "kalshi_ticker"].str.extract(r"-(\d+(?:\.\d+)?)$")[0].astype(float).values
tot_anchor = u1.loc[tot_mask & yes].groupby("game_id").apply(
    lambda d: d.loc[d["ask_r"].idxmin(), "tot_line"] if len(d) else np.nan, include_groups=False
)
u1["tot_center"] = u1["game_id"].map(tot_anchor)
tot_over = tot_mask & yes
tot_under = tot_mask & no
tot_above = tot_mask & (u1["tot_line"] > u1["tot_center"])
tot_below = tot_mask & (u1["tot_line"] < u1["tot_center"])

prop_mask = sp.isin(["PTS", "REB", "AST", "3PM"])
u1["prop_line"] = np.nan
u1.loc[prop_mask, "prop_line"] = u1.loc[prop_mask, "kalshi_ticker"].str.extract(r"-(\d+(?:\.\d+)?)$")[0].astype(float).values
u1["prop_grp"] = u1["game_id"].astype(str) + "|" + u1["player"].astype(str) + "|" + sp.astype(str)
p_yes_min = u1.loc[prop_mask & yes].groupby("prop_grp")["prop_line"].min()
p_no_max = u1.loc[prop_mask & no].groupby("prop_grp")["prop_line"].max()
u1["p_yes_min"] = u1["prop_grp"].map(p_yes_min)
u1["p_no_max"] = u1["prop_grp"].map(p_no_max)
prop_tail = prop_mask & ((yes & u1["prop_line"].eq(u1["p_yes_min"])) | (no & u1["prop_line"].eq(u1["p_no_max"])))
prop_interior = prop_mask & ~prop_tail

p2 = u2["price_r"]
p2_lo = p2 < 0.85
p2_85 = (p2 >= 0.85) & (p2 < 0.90)
p2_90 = (p2 >= 0.90) & (p2 < 0.93)
p2_93 = p2 >= 0.93
b2 = [("80-85", p2_lo), ("85-90", p2_85), ("90-93", p2_90), ("93-95", p2_93)]
u2y, u2n = u2["side"].eq("yes"), u2["side"].eq("no")
h_y, h_n = hold["side"].eq("yes"), hold["side"].eq("no")
hp2 = hold["price_r"]
hb = [("80-85", hp2 < 0.85), ("85-90", (hp2 >= 0.85) & (hp2 < 0.90)),
      ("90-93", (hp2 >= 0.90) & (hp2 < 0.93)), ("93-95", hp2 >= 0.93)]


def band_mask(df, bands_list, label):
    for l, m in bands_list:
        if l == label:
            return m.reindex(df.index).fillna(False).astype(bool)
    return pd.Series(False, index=df.index)


def hm(mtype):
    return hold["mtype"].eq(mtype)


h_game = hold["mtype"].isin(["spread", "total", "team_total", "moneyline"])
h_tot = hold["mtype"].isin(["total", "team_total"])
h_prop = hold["is_prop"]
h_obs = hold["mtype"].isin(["prop_pra", "prop_stl", "prop_blk", "prop_2d", "prop_3d", "prop_stock"])

variants = []


def add(vid, universe, rule, kind, mask, hold_mask=None, hold_note=""):
    variants.append(dict(id=vid, universe=universe, rule=rule, kind=kind, mask=mask,
                         hold_mask=hold_mask, hold_note=hold_note))


idx = 0
for fam, hm_type in [("Spread", "spread"), ("Total", "total"), ("3PM", "prop_3pt"),
                     ("REB", "prop_reb"), ("PTS", "prop_pts"), ("AST", "prop_ast")]:
    fm = sp.eq(fam)
    hh = hm(hm_type) if fam in ("Spread", "3PM", "REB", "PTS", "AST") else h_tot
    for bl, bm in bands:
        idx += 1
        add(f"R3-{idx:03d}", "U1", f"{fam} ask {bl} (ACC>=90%)", "ACC", fm & bm,
            hh & band_mask(hold, hb, bl), "holdout proxy: ticket-leg price band")
    for bl, bm in bands:
        idx += 1
        add(f"R3-{idx:03d}", "U1", f"{fam} ask {bl} (EDGE>0)", "EDGE", fm & bm,
            hh & band_mask(hold, hb, bl), "holdout proxy: ticket-leg price band")

for fam, htype, hside in [("Total", "total", None), ("3PM", "3pt", None), ("REB", "reb", None),
                          ("PTS", "pts", None), ("AST", "ast", None)]:
    fm = sp.eq(fam)
    hh = h_tot if fam == "Total" else hm(f"prop_{htype}")
    for side_lbl, sm, hs in [("NO", no, h_n), ("YES", yes, h_y)]:
        idx += 1
        add(f"R3-{idx:03d}", "U1", f"{fam} {side_lbl} ask 0.88-0.94 (ACC>=90%)", "ACC",
            fm & sm & (u1["ask_r"] >= 0.88) & (u1["ask_r"] <= 0.94),
            hh & hs & (hp2 >= 0.88) & (hp2 <= 0.94), "holdout proxy: 0.88-0.94 ticket legs")
        idx += 1
        add(f"R3-{idx:03d}", "U1", f"{fam} {side_lbl} ask 0.88-0.94 (EDGE>0)", "EDGE",
            fm & sm & (u1["ask_r"] >= 0.88) & (u1["ask_r"] <= 0.94),
            hh & hs & (hp2 >= 0.88) & (hp2 <= 0.94), "holdout proxy: 0.88-0.94 ticket legs")

composites_u1 = [
    ("Total NO & ask>=0.90 (ACC)", tot_under & (u1["ask_r"] >= 0.90), "ACC",
     h_tot & h_n & (hp2 >= 0.90)),
    ("Total NO & late<=30m (ACC)", tot_under & late, "ACC",
     h_tot & h_n & (hold["lead_h"] <= 0.5)),
    ("Total NO & early>120m (ACC)", tot_under & early, "ACC",
     h_tot & h_n & (hold["lead_h"] > 2)),
    ("Total NO & wide>=3c (ACC)", tot_under & wide, "ACC", None),
    ("Total under-center high under (ACC)", tot_below, "ACC", None),
    ("3PM YES & ask<=0.92 (ACC)", sp.eq("3PM") & yes & (u1["ask_r"] <= 0.92), "ACC",
     hm("prop_3pt") & h_y & (hp2 <= 0.92)),
    ("3PM YES & wide>=3c (ACC)", sp.eq("3PM") & yes & wide, "ACC", None),
    ("3PM YES & prop tail (ACC)", sp.eq("3PM") & yes & prop_tail, "ACC", None),
    ("3PM NO & ask>=0.90 (ACC)", sp.eq("3PM") & no & (u1["ask_r"] >= 0.90), "ACC",
     hm("prop_3pt") & h_n & (hp2 >= 0.90)),
    ("REB NO & ask>=0.90 (ACC)", sp.eq("REB") & no & (u1["ask_r"] >= 0.90), "ACC",
     hm("prop_reb") & h_n & (hp2 >= 0.90)),
    ("Spread favorite & ask>=0.92 (ACC)", sp_fav & (u1["ask_r"] >= 0.92), "ACC",
     hm("spread") & (hp2 >= 0.92)),
    ("Spread deep alternate depth>=4 & ask>=0.92 (ACC)", sp_mask & (u1["sp_depth"] >= 4) & (u1["ask_r"] >= 0.92), "ACC",
     hm("spread") & (hp2 >= 0.92)),
    ("Prop tail NO & ask>=0.90 (ACC)", prop_tail & no & (u1["ask_r"] >= 0.90), "ACC", None),
    ("Prop tail YES & ask>=0.88 (ACC)", prop_tail & yes & (u1["ask_r"] >= 0.88), "ACC", None),
    ("Totals+3PM YES & ask>=0.90 (ACC)", (tot_over | sp.eq("3PM")) & yes & (u1["ask_r"] >= 0.90), "ACC",
     (h_tot | hm("prop_3pt")) & h_y & (hp2 >= 0.90)),
    ("All props extreme tail (EDGE)", prop_tail, "EDGE", None),
    ("Total NO & wide>=3c (EDGE)", tot_under & wide, "EDGE", None),
    ("3PM YES & wide>=3c (EDGE)", sp.eq("3PM") & yes & wide, "EDGE", None),
]
for rule, m, kind, hh in composites_u1:
    idx += 1
    add(f"R3-{idx:03d}", "U1", rule, kind, m, hh,
        "holdout proxy: ticket legs" if hh is not None else "no line/quote field in holdout")

u2_groups = [
    ("prop_reb", u2["mtype"].eq("prop_reb"), hm("prop_reb")),
    ("prop_3pt", u2["mtype"].eq("prop_3pt"), hm("prop_3pt")),
    ("prop_pts", u2["mtype"].eq("prop_pts"), hm("prop_pts")),
    ("prop_ast", u2["mtype"].eq("prop_ast"), hm("prop_ast")),
    ("obscure props", u2["mtype"].isin(["prop_pra", "prop_stl", "prop_blk", "prop_2d", "prop_3d", "prop_stock"]), h_obs),
    ("spread", u2["mtype"].eq("spread"), hm("spread")),
    ("total+team_total", u2["mtype"].isin(["total", "team_total"]), h_tot),

]
for gname, gm, hh in u2_groups:
    for bl, _ in b2:
        idx += 1
        add(f"R3-{idx:03d}", "U2", f"{gname} price {bl} (ACC>=90%)", "ACC",
            gm & band_mask(u2, b2, bl), hh & band_mask(hold, hb, bl))
    for bl, _ in b2:
        idx += 1
        add(f"R3-{idx:03d}", "U2", f"{gname} price {bl} (EDGE>0)", "EDGE",
            gm & band_mask(u2, b2, bl), hh & band_mask(hold, hb, bl))

u2_ctx = [
    ("Core props NO & price>=0.88 (ACC)", u2["mtype"].isin(["prop_reb", "prop_3pt", "prop_pts", "prop_ast"]) & u2n & (p2 >= 0.88),
     h_prop & h_n & (hp2 >= 0.88)),
    ("Core props YES & price>=0.88 (ACC)", u2["mtype"].isin(["prop_reb", "prop_3pt", "prop_pts", "prop_ast"]) & u2y & (p2 >= 0.88),
     h_prop & h_y & (hp2 >= 0.88)),
    ("REB or 3PM & price>=0.88 (ACC)", u2["mtype"].isin(["prop_reb", "prop_3pt"]) & (p2 >= 0.88),
     hold["mtype"].isin(["prop_reb", "prop_3pt"]) & (hp2 >= 0.88)),
    ("Totals+team_total NO & price>=0.88 (ACC)", u2["mtype"].isin(["total", "team_total"]) & u2n & (p2 >= 0.88),
     h_tot & h_n & (hp2 >= 0.88)),
    ("Totals+team_total YES & price>=0.88 (ACC)", u2["mtype"].isin(["total", "team_total"]) & u2y & (p2 >= 0.88),
     h_tot & h_y & (hp2 >= 0.88)),
    ("Totals+team_total & price>=0.90 (ACC)", u2["mtype"].isin(["total", "team_total"]) & (p2 >= 0.90),
     h_tot & (hp2 >= 0.90)),
    ("Wide spread abs>=10 & price>=0.88 (ACC)", (u2["abs_spread"] >= 10) & (p2 >= 0.88),
     (hold["abs_spread"] >= 10) & (hp2 >= 0.88)),
    ("Tight spread abs<=5 & price>=0.88 (ACC)", (u2["abs_spread"] <= 5) & (p2 >= 0.88),
     (hold["abs_spread"] <= 5) & (hp2 >= 0.88)),
    ("Role-locked starter rate>=0.8 & price>=0.88 (ACC)", (u2["base_start_rate_l10"] >= 0.8) & (p2 >= 0.88),
     (hold["base_start_rate_l10"] >= 0.8) & (hp2 >= 0.88)),
    ("High-minute base_l5>=28 & price>=0.88 (ACC)", (u2["base_l5_min"] >= 28) & (p2 >= 0.88),
     (hold["base_l5_min"] >= 28) & (hp2 >= 0.88)),
    ("Rest>=2d & price>=0.88 (ACC)", (u2["rest_days"] >= 2) & (p2 >= 0.88),
     (hold["rest_days"] >= 2) & (hp2 >= 0.88)),
    ("b2b=False & price>=0.88 (ACC)", u2["b2b"].eq(False) & (p2 >= 0.88),
     hold["b2b"].eq(False) & (hp2 >= 0.88)),
    ("Pre-protected PROT & price>=0.88 (ACC)", u2["prot"].eq(True) & (p2 >= 0.88),
     hold["prot"].eq(True) & (hp2 >= 0.88)),
    ("Early lead_h>2h & price>=0.88 (ACC)", (u2["lead_h"] > 2) & (p2 >= 0.88),
     (hold["lead_h"] > 2) & (hp2 >= 0.88)),
    ("Late lead_h<=0.5h & price>=0.88 (ACC)", (u2["lead_h"] <= 0.5) & (p2 >= 0.88),
     (hold["lead_h"] <= 0.5) & (hp2 >= 0.88)),
    ("cal_p - price >= 0.02 (EDGE)", (u2["cal_p"] - u2["price"]) >= 0.02, None),
    ("model_p - price >= 0.02 (EDGE)", (u2["model_p"] - u2["price"]) >= 0.02, None),
]
for rule, m, hh in u2_ctx:
    idx += 1
    add(f"R3-{idx:03d}", "U2", rule, "EDGE" if "(EDGE)" in rule else "ACC", m, hh,
        "" if hh is not None else "no model_p/cal_p in holdout")

rows = []
for v in variants:
    df = u1 if v["universe"] == "U1" else u2
    bm = v["mask"].reindex(df.index).fillna(False).astype(bool)
    d = df[bm]
    n = len(d)
    hits = int(d["hit"].sum()) if n else 0
    hit = hits / n if n else np.nan
    price = float(d["__price"].mean()) if n else np.nan
    edge = hit - price if n else np.nan
    wlo, whi = wilson(hits, n)
    p_acc_g, p_edge_g = pvals(bm.values, df, BOOT[(v["universe"], "game")])
    p_acc_d, p_edge_d = pvals(bm.values, df, BOOT[(v["universe"], "date")])
    p_acc = max(p_acc_g, p_acc_d)
    p_edge = max(p_edge_g, p_edge_d)
    p_primary = p_acc if v["kind"] == "ACC" else p_edge
    f_hit, f_edge, f_n = [], [], []
    for f in range(4):
        fd = df[bm & df["fold"].eq(f)]
        f_n.append(int(len(fd)))
        f_hit.append(float(fd["hit"].mean()) if len(fd) else np.nan)
        f_edge.append(float(fd["hit"].mean() - fd["__price"].mean()) if len(fd) else np.nan)
    nonempty = sum(1 for x in f_n if x > 0)
    if n >= 20 and nonempty >= 2:
        if v["kind"] == "ACC":
            ok_f = [1 if np.isfinite(h) and h >= 0.90 else 0 for h in f_hit]
            fold_str = f"{sum(ok_f)}/{nonempty} >=90%"
            fold_stable = sum(ok_f) >= max(3, nonempty - 1) and sum(ok_f) >= 3
        else:
            sgn = 1 if edge > 0 else -1
            ok_f = [1 if np.isfinite(e) and ((e > 0 and sgn > 0) or (e < 0 and sgn < 0)) else 0 for e in f_edge]
            fold_str = f"{sum(ok_f)}/{nonempty} {'pos' if sgn > 0 else 'neg'}"
            fold_stable = sum(ok_f) >= max(3, nonempty - 1) and sum(ok_f) >= 3
    else:
        fold_stable = False
        fold_str = "n/a"
    hn = hhits = hhit = hprice = hedge = hlo = hhi = np.nan
    hm = v["hold_mask"]
    if hm is not None:
        hmask = hm.reindex(hold.index).fillna(False).astype(bool).values
        hd = hold[hmask]
        hn = len(hd)
        if hn:
            hhits = int(hd["hit"].sum())
            hhit = hhits / hn
            hprice = float(hd["__price"].mean())
            hedge = hhit - hprice
            hlo, hhi = wilson(hhits, hn)
    rows.append(dict(
        row_type="filter", variant_id=v["id"], universe=v["universe"], kind=v["kind"], sport="NBA",
        rule=v["rule"], disc_n=n, disc_hits=hits, disc_hit=hit, disc_price=price, disc_edge=edge,
        disc_games=int(d["game_id"].nunique() if v["universe"] == "U1" else d["game_key"].nunique()) if n else 0,
        disc_dates=int(d["date"].nunique()) if n else 0, wilson_lo=wlo, wilson_hi=whi,
        p_acc=p_acc, p_edge=p_edge, p_acc_game=p_acc_g, p_acc_date=p_acc_d,
        p_edge_game=p_edge_g, p_edge_date=p_edge_d, p_primary=p_primary,
        fold_hits=";".join(f"{x:.4f}" if np.isfinite(x) else "nan" for x in f_hit),
        fold_edges=";".join(f"{x:+.4f}" if np.isfinite(x) else "nan" for x in f_edge),
        fold_ns=";".join(str(x) for x in f_n), fold_stability=fold_str, fold_stable=fold_stable,
        holdout_n=hn, holdout_hits=hhits, holdout_hit=hhit, holdout_price=hprice,
        holdout_edge=hedge, holdout_wilson_lo=hlo, holdout_wilson_hi=hhi,
        holdout_note=v["hold_note"],
    ))

contrasts = [
    ("R3-C1", "U1", "3PM YES edge minus 3PM NO edge", sp.eq("3PM") & yes, sp.eq("3PM") & no),
    ("R3-C2", "U1", "Total NO edge minus Total YES edge", tot_under, tot_over),
    ("R3-C3", "U1", "Prop tail edge minus interior edge", prop_tail, prop_interior),
    ("R3-C4", "U1", "Ask 0.93-0.95 hit minus 0.85-0.90 hit", b_hi, b_lo),
    ("R3-C5", "U2", "Core props price 0.90-0.95 hit minus 0.80-0.90 hit",
     u2["mtype"].isin(["prop_reb", "prop_3pt", "prop_pts", "prop_ast"]) & (p2 >= 0.90),
     u2["mtype"].isin(["prop_reb", "prop_3pt", "prop_pts", "prop_ast"]) & (p2 < 0.90)),
    ("R3-C6", "U2", "Totals price 0.90-0.95 hit minus 0.80-0.90 hit",
     u2["mtype"].isin(["total", "team_total"]) & (p2 >= 0.90),
     u2["mtype"].isin(["total", "team_total"]) & (p2 < 0.90)),
]
for cid, univ, rule, ma, mb in contrasts:
    df = u1 if univ == "U1" else u2
    ma = ma.reindex(df.index).fillna(False).astype(bool).values
    mb = mb.reindex(df.index).fillna(False).astype(bool).values
    pg, dg = contrast_p(ma, mb, df, BOOT[(univ, "game")])
    pd_, dd = contrast_p(ma, mb, df, BOOT[(univ, "date")])
    rows.append(dict(
        row_type="contrast", variant_id=cid, universe=univ, kind="CONTRAST", sport="NBA", rule=rule,
        disc_n=int(ma.sum()), disc_n_b=int(mb.sum()), disc_diff=dd,
        p_primary=max(pg, pd_) if np.isfinite(pg) and np.isfinite(pd_) else 1.0,
        p_game=pg, p_date=pd_,
    ))

led = pd.DataFrame(rows)
led["bh_q"] = bh_qvalues(led["p_primary"].values)
m = len(led)
led["bonf_p"] = np.minimum(1.0, led["p_primary"] * m)
led["bh_pass"] = led["bh_q"] <= 0.10
led["bonf_pass_10"] = led["bonf_p"] <= 0.10
led["bonf_pass_05"] = led["bonf_p"] <= 0.05


def verdict(row):
    if row["row_type"] == "contrast":
        return "N/A (contrast)"
    if not row["bh_pass"]:
        return "NOT CONFIRMED"
    in_n = row["holdout_n"]
    if not np.isfinite(in_n) or in_n < 20:
        return "INCONCLUSIVE"
    if row["kind"] == "ACC":
        ok = (row["holdout_hit"] >= 0.90) and row["fold_stable"]
    else:
        ok = (row["holdout_edge"] > 0) and row["fold_stable"]
    return "CONFIRMED" if ok else "NOT CONFIRMED"


led["verdict"] = led.apply(verdict, axis=1)
led.to_csv(OUT / "r3_variant_ledger.csv", index=False)

f = led[led.row_type == "filter"]
summary = dict(
    formal_tests=m, filters=len(f), contrasts=len(led) - len(f),
    bh_pass_ids=led.loc[led.bh_pass, "variant_id"].tolist(),
    bonf05_ids=led.loc[led.bonf_pass_05, "variant_id"].tolist(),
    verdict_counts={str(k): int(v) for k, v in f["verdict"].value_counts().to_dict().items()},
    disc_acc_over90=f[f.disc_hit >= 0.90].shape[0],
    disc_edge_pos=int((f.disc_edge > 0).sum()),
    u1_n=len(u1), u1_hit=float(u1.hit.mean()), u1_price=float(u1["__price"].mean()),
    u2_n=len(u2), u2_hit=float(u2.hit.mean()), u2_price=float(u2["__price"].mean()),
    hold_n=len(hold), hold_hit=float(hold.hit.mean()), hold_price=float(hold["__price"].mean()),
)
(OUT / "r3_summary.json").write_text(json.dumps(summary, indent=2))
print(json.dumps(summary, indent=2))
print("\nBH-passing filters:")
cols = ["variant_id", "universe", "kind", "rule", "disc_n", "disc_hit", "disc_price", "disc_edge",
        "p_primary", "bh_q", "fold_stability", "holdout_n", "holdout_hit", "holdout_price", "verdict"]
print(led[(led.bh_pass) & (led.row_type == "filter")][cols].to_string(index=False))
print("\nTop 12 discovery accuracy pockets with n>=150:")
print(f[f.disc_n >= 150].sort_values("disc_hit", ascending=False)[cols].head(12).to_string(index=False))
print("\nTop 12 discovery edge pockets with n>=150:")
print(f[f.disc_n >= 150].sort_values("disc_edge", ascending=False)[cols].head(12).to_string(index=False))
