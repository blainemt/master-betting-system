import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd

INP0 = Path(os.environ.get("AGENT37_INPUT_DIR", "/workspace/master-betting/research/gb200_zero_miss/inputs"))
OUT = Path(os.environ["AGENT37_OUTPUT_DIR"])
OUT.mkdir(parents=True, exist_ok=True)
B = 3000


def find_input(name):
    cands = [INP0 / name, INP0 / "inputs" / name]
    if INP0.exists():
        cands += list(INP0.rglob(name))
    for c in cands:
        if c.exists():
            return c
    raise FileNotFoundError(f"{name} not found under {INP0}")


RNG_SEED = 20261231

# ---------------------------------------------------------------- load & prep
k = pd.read_csv(find_input("kalshi_legs_85_95.csv.gz"))
u1 = k[k.sport == "NBA"].copy()
u1["date"] = pd.to_datetime(u1["date"]).dt.date
u1["ask_r"] = np.round(u1["ask"].astype(float), 2)
u1["spread_cents"] = np.round(u1["ask"].astype(float) - u1["bid"].astype(float), 2)
u1["game_id"] = u1["game"]
u1["__price"] = u1["ask_r"]
u1["hit"] = u1["outcome_hit"].astype(int)

r = pd.read_parquet(find_input("real_distinct_legs.parquet"))
r = r[r.sport == "nba"].copy()
r["date"] = pd.to_datetime(r["placed_date"]).dt.date
r["price_r"] = np.round(r["price"].astype(float), 2)
r["is_prop"] = r["mtype"].str.startswith("prop_")

band = (r["price_r"] >= 0.80 - 1e-9) & (r["price_r"] <= 0.95 + 1e-9)
u2 = r[(r["is_holdout"] == 0) & band].copy()
hold = r[(r["is_holdout"] == 1) & band].copy()
u2["__price"] = u2["price_r"]
u2["hit"] = u2["hit"].astype(int)
hold["__price"] = hold["price_r"]


def prep_u2(df):
    d = df.copy()
    d["line"] = np.nan
    pm = d["is_prop"]
    d.loc[pm, "line"] = (
        d.loc[pm, "market_ticker"].str.extract(r"-(\d+(?:\.\d+)?)$")[0].astype(float).values
    )
    for c in ["n_tickets", "proj_min_logged", "base_l5_min", "base_l10_min", "base_season_min",
              "base_n", "base_start_rate_l10", "base_dnp_l5", "rest_days", "lead_h", "abs_spread", "price_r"]:
        if c in d:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    return d


u2 = prep_u2(u2)
hold = prep_u2(hold)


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


def make_boot(df, cluster_col, seed, B=B):
    rng = np.random.default_rng(seed)
    clusters = df[cluster_col].dropna().unique()
    cidx = {c: i for i, c in enumerate(clusters)}
    G = len(clusters)
    row_cluster = df[cluster_col].map(cidx).values
    counts = rng.multinomial(G, np.full(G, 1.0 / G), size=B)
    return dict(G=G, rc=row_cluster, counts=counts.astype(float))


BOOT = {
    ("U1", "date"): make_boot(u1, "date", 21),
    ("U1", "game"): make_boot(u1, "game_id", 22),
    ("U2", "date"): make_boot(u2, "date", 23),
    ("U2", "game"): make_boot(u2, "game_key", 24),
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


# ---------------------------------------------------------------- U1 derived fields
sp = u1["stat_family"]
qmin = u1["quote_minutes_before_start"]
yes1 = u1["side"].eq("yes")
no1 = u1["side"].eq("no")
wide3 = u1["spread_cents"] >= 0.0299
wide4 = u1["spread_cents"] >= 0.0399
wide5 = u1["spread_cents"] >= 0.0499
early120 = qmin > 120
early240 = qmin > 240
late30 = qmin <= 30
late15 = qmin <= 15
prop_mask_u1 = sp.isin(["PTS", "REB", "AST", "3PM"])
u1["prop_line"] = np.nan
u1.loc[prop_mask_u1, "prop_line"] = (
    u1.loc[prop_mask_u1, "kalshi_ticker"].str.extract(r"-(\d+(?:\.\d+)?)$")[0].astype(float).values
)
u1["prop_grp"] = u1["game_id"].astype(str) + "|" + u1["player"].astype(str) + "|" + sp.astype(str)
p_yes_min = u1.loc[prop_mask_u1 & yes1].groupby("prop_grp")["prop_line"].min()
p_no_max = u1.loc[prop_mask_u1 & no1].groupby("prop_grp")["prop_line"].max()
u1["p_yes_min"] = u1["prop_grp"].map(p_yes_min)
u1["p_no_max"] = u1["prop_grp"].map(p_no_max)
u1_tail_yes = prop_mask_u1 & yes1 & u1["prop_line"].eq(u1["p_yes_min"])
u1_tail_no = prop_mask_u1 & no1 & u1["prop_line"].eq(u1["p_no_max"])

# ---------------------------------------------------------------- variant scaffolding
variants = []


def add(universe, rule, kind, u1_mask=None, u2_mask=None, hold_mask=None, hold_note=""):
    variants.append(dict(universe=universe, rule=rule, kind=kind, u1_mask=u1_mask, u2_mask=u2_mask,
                         hold_mask=hold_mask, hold_note=hold_note))


# helpers for U2/hold predicates
def u2_both(fn):
    return fn(u2).fillna(False).astype(bool), fn(hold).fillna(False).astype(bool)


def u1_only(fn):
    return fn(u1).fillna(False).astype(bool)


# ================================================================ SECTION 1: red-team R3-077 pocket
P_REB = lambda d: d["mtype"].eq("prop_reb")
P_PRICE90 = lambda d: d["price_r"].ge(0.90) & d["price_r"].lt(0.93)
POCKET = lambda d: P_REB(d) & P_PRICE90(d)


def inb(df, lo, hi):
    return df["price_r"].ge(lo - 1e-9) & df["price_r"].lt(hi - 1e-9)


def incl(df, lo, hi):
    return df["price_r"].ge(lo - 1e-9) & df["price_r"].le(hi + 1e-9)


reb_rt = [
    ("prop_reb price 0.90-0.93 & side=yes (ACC)", lambda d: POCKET(d) & d["side"].eq("yes")),
    ("prop_reb price 0.90-0.93 & side=no (ACC)", lambda d: POCKET(d) & d["side"].eq("no")),
    ("prop_reb price 0.90-0.91 (ACC)", lambda d: P_REB(d) & inb(d, 0.90, 0.91)),
    ("prop_reb price 0.91-0.93 (ACC)", lambda d: P_REB(d) & inb(d, 0.91, 0.93)),
    ("prop_reb price 0.92-0.93 (ACC)", lambda d: P_REB(d) & inb(d, 0.92, 0.93)),
    ("prop_reb price 0.90-0.92 (ACC)", lambda d: P_REB(d) & inb(d, 0.90, 0.92)),
    ("prop_reb price 0.89-0.93 (ACC)", lambda d: P_REB(d) & inb(d, 0.89, 0.93)),
    ("prop_reb price 0.90-0.95 (ACC)", lambda d: P_REB(d) & incl(d, 0.90, 0.95)),
    ("prop_reb 0.90-0.93 & n_tickets=1 (ACC)", lambda d: POCKET(d) & d["n_tickets"].eq(1)),
    ("prop_reb 0.90-0.93 & n_tickets>=2 (ACC)", lambda d: POCKET(d) & d["n_tickets"].ge(2)),
    ("prop_reb 0.90-0.93 & home (ACC)", lambda d: POCKET(d) & d["home_away"].eq("home")),
    ("prop_reb 0.90-0.93 & away (ACC)", lambda d: POCKET(d) & d["home_away"].eq("away")),
    ("prop_reb 0.90-0.93 & base_l5_min>=25 (ACC)", lambda d: POCKET(d) & d["base_l5_min"].ge(25)),
    ("prop_reb 0.90-0.93 & base_l5_min<25 (ACC)", lambda d: POCKET(d) & d["base_l5_min"].lt(25)),
    ("prop_reb 0.90-0.93 & start_rate_l10>=0.8 (ACC)", lambda d: POCKET(d) & d["base_start_rate_l10"].ge(0.8)),
    ("prop_reb 0.90-0.93 & start_rate_l10<0.8 (ACC)", lambda d: POCKET(d) & d["base_start_rate_l10"].lt(0.8)),
    ("prop_reb 0.90-0.93 & lead_h>2 (ACC)", lambda d: POCKET(d) & d["lead_h"].gt(2)),
    ("prop_reb 0.90-0.93 & lead_h<=2 (ACC)", lambda d: POCKET(d) & d["lead_h"].le(2)),
    ("prop_reb 0.90-0.93 & b2b=False (ACC)", lambda d: POCKET(d) & d["b2b"].eq(False)),
    ("prop_reb 0.90-0.93 & rest_days>=2 (ACC)", lambda d: POCKET(d) & d["rest_days"].ge(2)),
    ("prop_reb 0.90-0.93 & abs_spread>=10 (ACC)", lambda d: POCKET(d) & d["abs_spread"].ge(10)),
    ("prop_reb 0.90-0.93 & abs_spread<=5 (ACC)", lambda d: POCKET(d) & d["abs_spread"].le(5)),
    ("prop_reb 0.90-0.93 & unprotected (ACC)", lambda d: POCKET(d) & d["prot"].eq(False)),
    ("prop_reb 0.90-0.93 & protected (ACC)", lambda d: POCKET(d) & d["prot"].eq(True)),
    ("prop_reb 0.90-0.93 & proj_min>=20 (ACC)", lambda d: POCKET(d) & d["proj_min_logged"].ge(20)),
    ("prop_reb 0.90-0.93 & proj_min<20 (ACC)", lambda d: POCKET(d) & d["proj_min_logged"].lt(20)),
    ("prop_reb 0.90-0.93 & base_dnp_l5=0 (ACC)", lambda d: POCKET(d) & d["base_dnp_l5"].eq(0)),
    ("prop_reb 0.90-0.93 & base_dnp_l5>=1 (ACC)", lambda d: POCKET(d) & d["base_dnp_l5"].ge(1)),
    ("prop_reb 0.90-0.93 & minutes_ramp>=2 (ACC)", lambda d: POCKET(d) & (d["base_l5_min"] - d["base_season_min"]).ge(2)),
    ("prop_reb 0.90-0.93 & minutes_drop>=-2 (ACC)", lambda d: POCKET(d) & (d["base_l5_min"] - d["base_season_min"]).le(-2)),
    ("prop_reb 0.90-0.93 & period=full (ACC)", lambda d: POCKET(d) & d["period"].eq("full")),
]
for rule, fn in reb_rt:
    hm, hh = u2_both(fn)
    add("U2", rule, "ACC", u2_mask=hm, hold_mask=hh)

u1_reb_rt = [
    ("U1 REB ask 0.90-0.93 & side=yes (ACC)", lambda d: d["stat_family"].eq("REB") & d["ask_r"].ge(0.90) & d["ask_r"].lt(0.93) & d["side"].eq("yes"),
     lambda d: d["mtype"].eq("prop_reb") & d["price_r"].ge(0.90) & d["price_r"].lt(0.93) & d["side"].eq("yes")),
    ("U1 REB ask 0.90-0.93 & side=no (ACC)", lambda d: d["stat_family"].eq("REB") & d["ask_r"].ge(0.90) & d["ask_r"].lt(0.93) & d["side"].eq("no"),
     lambda d: d["mtype"].eq("prop_reb") & d["price_r"].ge(0.90) & d["price_r"].lt(0.93) & d["side"].eq("no")),
    ("U1 REB ask 0.91-0.93 (ACC)", lambda d: d["stat_family"].eq("REB") & d["ask_r"].ge(0.91) & d["ask_r"].lt(0.93),
     lambda d: d["mtype"].eq("prop_reb") & d["price_r"].ge(0.91) & d["price_r"].lt(0.93)),
    ("U1 REB ask 0.90-0.91 (ACC)", lambda d: d["stat_family"].eq("REB") & d["ask_r"].ge(0.90) & d["ask_r"].lt(0.91),
     lambda d: d["mtype"].eq("prop_reb") & d["price_r"].ge(0.90) & d["price_r"].lt(0.91)),
]
for rule, f1, fh in u1_reb_rt:
    add("U1", rule, "ACC", u1_mask=f1(u1), hold_mask=fh(hold), hold_note="holdout proxy: ticket-leg prop_reb matching band/side")

# ================================================================ SECTION 2: new U2 dimensions
PROP = lambda d: d["is_prop"]
P88 = lambda d: d["price_r"].ge(0.88)
u2_new = [
    ("all legs price>=0.88 & n_tickets=1 (ACC)", lambda d: P88(d) & d["n_tickets"].eq(1)),
    ("all legs price>=0.88 & n_tickets 2-3 (ACC)", lambda d: P88(d) & d["n_tickets"].ge(2) & d["n_tickets"].le(3)),
    ("all legs price>=0.88 & n_tickets>=4 (ACC)", lambda d: P88(d) & d["n_tickets"].ge(4)),
    ("all props price>=0.88 & n_tickets=1 (ACC)", lambda d: PROP(d) & P88(d) & d["n_tickets"].eq(1)),
    ("all props price>=0.88 & n_tickets>=2 (ACC)", lambda d: PROP(d) & P88(d) & d["n_tickets"].ge(2)),
    ("prop_reb price>=0.88 & n_tickets=1 (ACC)", lambda d: P_REB(d) & P88(d) & d["n_tickets"].eq(1)),
    ("prop_reb price>=0.88 & n_tickets>=2 (ACC)", lambda d: P_REB(d) & P88(d) & d["n_tickets"].ge(2)),
    ("all legs price>=0.88 & period=period (ACC)", lambda d: P88(d) & d["period"].eq("period")),
    ("all props price>=0.88 & live=True (ACC)", lambda d: PROP(d) & P88(d) & d["live"].eq(True)),
    ("all props price>=0.88 & base_dnp_l5>=1 (ACC)", lambda d: PROP(d) & P88(d) & d["base_dnp_l5"].ge(1)),
    ("all props price>=0.88 & base_dnp_l5=0 (ACC)", lambda d: PROP(d) & P88(d) & d["base_dnp_l5"].eq(0)),
    ("all props price>=0.88 & l5_min-proj_min>=3 (ACC)", lambda d: PROP(d) & P88(d) & d["proj_min_logged"].notna() & (d["base_l5_min"] - d["proj_min_logged"]).ge(3)),
    ("all props price>=0.88 & l5_min<=proj_min (ACC)", lambda d: PROP(d) & P88(d) & d["proj_min_logged"].notna() & d["base_l5_min"].le(d["proj_min_logged"])),
    ("all props price>=0.88 & base_n<=3 (ACC)", lambda d: PROP(d) & P88(d) & d["base_n"].le(3)),
    ("all props price>=0.88 & base_n>=5 (ACC)", lambda d: PROP(d) & P88(d) & d["base_n"].ge(5)),
    ("all props price>=0.88 & minutes_ramp>=2 (ACC)", lambda d: PROP(d) & P88(d) & (d["base_l5_min"] - d["base_season_min"]).ge(2)),
    ("all props price>=0.88 & minutes_drop<=-2 (ACC)", lambda d: PROP(d) & P88(d) & (d["base_l5_min"] - d["base_season_min"]).le(-2)),
    ("all props abs_spread>=10 (ACC)", lambda d: PROP(d) & d["abs_spread"].ge(10)),
    ("all props abs_spread<=5 (ACC)", lambda d: PROP(d) & d["abs_spread"].le(5)),
    ("all props price>=0.88 & abs_spread>=10 (ACC)", lambda d: PROP(d) & P88(d) & d["abs_spread"].ge(10)),
    ("all props price>=0.88 & abs_spread<=5 (ACC)", lambda d: PROP(d) & P88(d) & d["abs_spread"].le(5)),
    ("prop_reb price>=0.88 & abs_spread>=10 (ACC)", lambda d: P_REB(d) & P88(d) & d["abs_spread"].ge(10)),
    ("prop_reb price>=0.88 & abs_spread<=5 (ACC)", lambda d: P_REB(d) & P88(d) & d["abs_spread"].le(5)),
    ("all props price>=0.88 & side=no (ACC)", lambda d: PROP(d) & P88(d) & d["side"].eq("no")),
    ("all props price>=0.88 & side=yes (ACC)", lambda d: PROP(d) & P88(d) & d["side"].eq("yes")),
    ("prop_reb price>=0.88 & side=yes (ACC)", lambda d: P_REB(d) & P88(d) & d["side"].eq("yes")),
    ("prop_reb price>=0.88 & side=no (ACC)", lambda d: P_REB(d) & P88(d) & d["side"].eq("no")),
    ("prop_3pt price>=0.88 & side=yes (ACC)", lambda d: d["mtype"].eq("prop_3pt") & P88(d) & d["side"].eq("yes")),
    ("prop_3pt price>=0.88 & side=no (ACC)", lambda d: d["mtype"].eq("prop_3pt") & P88(d) & d["side"].eq("no")),
    ("all props price>=0.88 & home (ACC)", lambda d: PROP(d) & P88(d) & d["home_away"].eq("home")),
    ("all props price>=0.88 & away (ACC)", lambda d: PROP(d) & P88(d) & d["home_away"].eq("away")),
    ("all props price>=0.88 & lead_h>2 (ACC)", lambda d: PROP(d) & P88(d) & d["lead_h"].gt(2)),
    ("all props price>=0.88 & lead_h<=0.5 (ACC)", lambda d: PROP(d) & P88(d) & d["lead_h"].le(0.5)),
    ("all props price>=0.88 & b2b=True (ACC)", lambda d: PROP(d) & P88(d) & d["b2b"].eq(True)),
    ("all props price>=0.88 & rest_days>=2 (ACC)", lambda d: PROP(d) & P88(d) & d["rest_days"].ge(2)),
    ("all props price>=0.88 & protected (ACC)", lambda d: PROP(d) & P88(d) & d["prot"].eq(True)),
    ("all props price>=0.88 & start_rate_l10>=0.8 (ACC)", lambda d: PROP(d) & P88(d) & d["base_start_rate_l10"].ge(0.8)),
    ("all props price>=0.88 & base_l5_min>=28 (ACC)", lambda d: PROP(d) & P88(d) & d["base_l5_min"].ge(28)),
    ("all props price>=0.88 & base_l5_min<20 (ACC)", lambda d: PROP(d) & P88(d) & d["base_l5_min"].lt(20)),
    ("prop_reb price>=0.88 & line>=8 (ACC)", lambda d: P_REB(d) & P88(d) & d["line"].ge(8)),
    ("prop_reb price>=0.88 & line<=5 (ACC)", lambda d: P_REB(d) & P88(d) & d["line"].le(5)),
    ("prop_3pt price>=0.88 & line>=3 (ACC)", lambda d: d["mtype"].eq("prop_3pt") & P88(d) & d["line"].ge(3)),
    ("prop_3pt price>=0.88 & line<=1 (ACC)", lambda d: d["mtype"].eq("prop_3pt") & P88(d) & d["line"].le(1)),
    ("prop_pts price>=0.88 & line>=25 (ACC)", lambda d: d["mtype"].eq("prop_pts") & P88(d) & d["line"].ge(25)),
    ("prop_pts price>=0.88 & line<=15 (ACC)", lambda d: d["mtype"].eq("prop_pts") & P88(d) & d["line"].le(15)),
    ("prop_ast price>=0.88 & line>=8 (ACC)", lambda d: d["mtype"].eq("prop_ast") & P88(d) & d["line"].ge(8)),
    ("prop_ast price>=0.88 & line<=4 (ACC)", lambda d: d["mtype"].eq("prop_ast") & P88(d) & d["line"].le(4)),
    ("prop_pra price 0.90-0.95 (ACC)", lambda d: d["mtype"].eq("prop_pra") & incl(d, 0.90, 0.95)),
    ("prop_stl price 0.85-0.95 (ACC)", lambda d: d["mtype"].eq("prop_stl") & incl(d, 0.85, 0.95)),
    ("prop_blk price 0.85-0.95 (ACC)", lambda d: d["mtype"].eq("prop_blk") & incl(d, 0.85, 0.95)),
    ("team_total price 0.90-0.95 (ACC)", lambda d: d["mtype"].eq("team_total") & incl(d, 0.90, 0.95)),
    ("total price 0.90-0.95 (ACC)", lambda d: d["mtype"].eq("total") & incl(d, 0.90, 0.95)),
    ("prop_ast price 0.90-0.95 (ACC)", lambda d: d["mtype"].eq("prop_ast") & incl(d, 0.90, 0.95)),
    ("prop_3pt price 0.90-0.95 (ACC)", lambda d: d["mtype"].eq("prop_3pt") & incl(d, 0.90, 0.95)),
]
for rule, fn in u2_new:
    hm, hh = u2_both(fn)
    add("U2", rule, "ACC", u2_mask=hm, hold_mask=hh)

# ================================================================ Section 2b: new U1 dimensions
u1_new = []
for fam, ht in [("REB", "prop_reb"), ("3PM", "prop_3pt"), ("PTS", "prop_pts"), ("AST", "prop_ast")]:
    u1_new.append((f"U1 {fam} lowest-line YES & ask>=0.88 (ACC)",
                   lambda d, fam=fam: u1_tail_yes.reindex(d.index).fillna(False) & d["stat_family"].eq(fam) & d["ask_r"].ge(0.88),
                   lambda d, ht=ht: d["mtype"].eq(ht) & d["price_r"].ge(0.88),
                   "holdout proxy: family & price>=0.88 (tail not reconstructable)"))
    u1_new.append((f"U1 {fam} highest-line NO & ask>=0.88 (ACC)",
                   lambda d, fam=fam: u1_tail_no.reindex(d.index).fillna(False) & d["stat_family"].eq(fam) & d["ask_r"].ge(0.88),
                   lambda d, ht=ht: d["mtype"].eq(ht) & d["price_r"].ge(0.88),
                   "holdout proxy: family & price>=0.88 (tail not reconstructable)"))

for rule, f1, fh, note in u1_new:
    add("U1", rule, "ACC", u1_mask=f1(u1), hold_mask=fh(hold), hold_note=note)

fam_side = [("Total", "total"), ("Spread", "spread"), ("3PM", "prop_3pt"), ("REB", "prop_reb"),
            ("PTS", "prop_pts"), ("AST", "prop_ast")]
for fam, ht in fam_side:
    for sl, sv in [("yes", "yes"), ("no", "no")]:
        # REB ask 0.90-0.93 side=yes/no was already added in the red-team block above
        if fam == "REB":
            continue
        if fam == "Total":
            hm = hold["mtype"].isin(["total", "team_total"])
        elif fam == "Spread":
            hm = hold["mtype"].eq("spread")
        else:
            hm = hold["mtype"].eq(ht)
        add("U1", f"U1 {fam} ask 0.90-0.93 & side={sl} (ACC)", "ACC",
            u1_mask=u1["stat_family"].eq(fam) & u1["ask_r"].ge(0.90) & u1["ask_r"].lt(0.93) & u1["side"].eq(sv),
            hold_mask=hm & hold["price_r"].ge(0.90) & hold["price_r"].lt(0.93) & hold["side"].eq(sv),
            hold_note=f"holdout proxy: ticket-leg {ht} matching band/side")

u1_misc = [
    ("U1 all props wide>=4c & ask>=0.88 (ACC)", lambda d: d["spread_cents"].ge(0.0399) & prop_mask_u1.reindex(d.index).fillna(False) & d["ask_r"].ge(0.88), None, "no quote width in holdout"),
    ("U1 all props wide>=5c & ask>=0.88 (ACC)", lambda d: d["spread_cents"].ge(0.0499) & prop_mask_u1.reindex(d.index).fillna(False) & d["ask_r"].ge(0.88), None, "no quote width in holdout"),
    ("U1 REB wide>=3c & ask 0.90-0.93 (ACC)", lambda d: d["stat_family"].eq("REB") & wide3.reindex(d.index).fillna(False) & d["ask_r"].ge(0.90) & d["ask_r"].lt(0.93), None, "no quote width in holdout"),
    ("U1 3PM wide>=3c & ask 0.90-0.93 (ACC)", lambda d: d["stat_family"].eq("3PM") & wide3.reindex(d.index).fillna(False) & d["ask_r"].ge(0.90) & d["ask_r"].lt(0.93), None, "no quote width in holdout"),
    ("U1 Total early>240m (ACC)", lambda d: d["stat_family"].eq("Total") & early240.reindex(d.index).fillna(False), lambda d: d["mtype"].isin(["total", "team_total"]) & d["lead_h"].gt(4), "holdout proxy: lead_h>4h"),
    ("U1 Total early>240m & OVER (ACC)", lambda d: d["stat_family"].eq("Total") & early240.reindex(d.index).fillna(False) & d["side"].eq("yes"), lambda d: d["mtype"].isin(["total", "team_total"]) & d["lead_h"].gt(4) & d["side"].eq("yes"), "holdout proxy: lead_h>4h"),
    ("U1 Total early>240m & UNDER (ACC)", lambda d: d["stat_family"].eq("Total") & early240.reindex(d.index).fillna(False) & d["side"].eq("no"), lambda d: d["mtype"].isin(["total", "team_total"]) & d["lead_h"].gt(4) & d["side"].eq("no"), "holdout proxy: lead_h>4h"),
    ("U1 Spread early>240m (ACC)", lambda d: d["stat_family"].eq("Spread") & early240.reindex(d.index).fillna(False), lambda d: d["mtype"].eq("spread") & d["lead_h"].gt(4), "holdout proxy: lead_h>4h"),
    ("U1 Total late<=15m (ACC)", lambda d: d["stat_family"].eq("Total") & late15.reindex(d.index).fillna(False), lambda d: d["mtype"].isin(["total", "team_total"]) & d["lead_h"].le(0.25), "holdout proxy: lead_h<=0.25h"),
    ("U1 Spread late<=15m (ACC)", lambda d: d["stat_family"].eq("Spread") & late15.reindex(d.index).fillna(False), lambda d: d["mtype"].eq("spread") & d["lead_h"].le(0.25), "holdout proxy: lead_h<=0.25h"),
]
for rule, f1, fh, note in u1_misc:
    add("U1", rule, "ACC", u1_mask=f1(u1), hold_mask=fh(hold) if fh is not None else None, hold_note=note)

# ================================================================ Section 3: contrasts
contrasts = [
    ("R4-C1", "U2", "prop_reb hit minus non-REB props hit at price 0.90-0.93",
     lambda d: P_REB(d) & P_PRICE90(d), lambda d: PROP(d) & ~P_REB(d) & P_PRICE90(d), "hit"),
    ("R4-C2", "U2", "n_tickets=1 minus n_tickets>=2 edge at price>=0.88",
     lambda d: P88(d) & d["n_tickets"].eq(1), lambda d: P88(d) & d["n_tickets"].ge(2), "edge"),
    ("R4-C3", "U2", "props abs_spread>=10 minus <=5 edge at price>=0.88",
     lambda d: PROP(d) & P88(d) & d["abs_spread"].ge(10), lambda d: PROP(d) & P88(d) & d["abs_spread"].le(5), "edge"),
    ("R4-C4", "U2", "prop_reb 0.90-0.93 side=yes minus side=no edge",
     lambda d: POCKET(d) & d["side"].eq("yes"), lambda d: POCKET(d) & d["side"].eq("no"), "edge"),
    ("R4-C5", "U1", "REB ask 0.90-0.93 side=yes minus side=no edge",
     lambda d: d["stat_family"].eq("REB") & d["ask_r"].ge(0.90) & d["ask_r"].lt(0.93) & d["side"].eq("yes"),
     lambda d: d["stat_family"].eq("REB") & d["ask_r"].ge(0.90) & d["ask_r"].lt(0.93) & d["side"].eq("no"), "edge"),
    ("R4-C6", "U2", "props base_l5_min>=28 minus <20 edge at price>=0.88",
     lambda d: PROP(d) & P88(d) & d["base_l5_min"].ge(28), lambda d: PROP(d) & P88(d) & d["base_l5_min"].lt(20), "edge"),
    ("R4-C7", "U2", "props protected minus unprotected edge at price>=0.88",
     lambda d: PROP(d) & P88(d) & d["prot"].eq(True), lambda d: PROP(d) & P88(d) & d["prot"].eq(False), "edge"),
    ("R4-C8", "U2", "props side=no minus side=yes edge at price>=0.88",
     lambda d: PROP(d) & P88(d) & d["side"].eq("no"), lambda d: PROP(d) & P88(d) & d["side"].eq("yes"), "edge"),
]

# ================================================================ evaluate
rows = []
for i, v in enumerate(variants, 1):
    vid = f"R4-{i:03d}"
    if v["universe"] == "U1":
        df = u1
        bm = v["u1_mask"].reindex(df.index).fillna(False).astype(bool)
        hold_hm = v["hold_mask"]
    else:
        df = u2
        bm = v["u2_mask"].reindex(df.index).fillna(False).astype(bool)
        hold_hm = v["hold_mask"]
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
    if hold_hm is not None:
        hmask = hold_hm.reindex(hold.index).fillna(False).astype(bool).values
        hd = hold[hmask]
        hn = len(hd)
        if hn:
            hhits = int(hd["hit"].sum())
            hhit = hhits / hn
            hprice = float(hd["__price"].mean())
            hedge = hhit - hprice
            hlo, hhi = wilson(hhits, hn)
    if v["universe"] == "U1":
        n_games = int(d["game_id"].nunique()) if n else 0
    else:
        n_games = int(d["game_key"].nunique()) if n else 0
    rows.append(dict(
        row_type="filter", variant_id=vid, universe=v["universe"], kind=v["kind"], sport="NBA",
        rule=v["rule"], disc_n=n, disc_hits=hits, disc_hit=hit, disc_price=price, disc_edge=edge,
        disc_games=n_games, disc_dates=int(d["date"].nunique()) if n else 0,
        wilson_lo=wlo, wilson_hi=whi,
        p_acc=p_acc, p_edge=p_edge, p_acc_game=p_acc_g, p_acc_date=p_acc_d,
        p_edge_game=p_edge_g, p_edge_date=p_edge_d, p_primary=p_primary,
        fold_hits=";".join(f"{x:.4f}" if np.isfinite(x) else "nan" for x in f_hit),
        fold_edges=";".join(f"{x:+.4f}" if np.isfinite(x) else "nan" for x in f_edge),
        fold_ns=";".join(str(x) for x in f_n), fold_stability=fold_str, fold_stable=fold_stable,
        holdout_n=hn, holdout_hits=hhits, holdout_hit=hhit, holdout_price=hprice,
        holdout_edge=hedge, holdout_wilson_lo=hlo, holdout_wilson_hi=hhi,
        holdout_note=v["hold_note"],
    ))

for cid, univ, rule, fa, fb, field in contrasts:
    df = u1 if univ == "U1" else u2
    ma = fa(df).reindex(df.index).fillna(False).astype(bool).values
    mb = fb(df).reindex(df.index).fillna(False).astype(bool).values
    pg, dg = contrast_p(ma, mb, df, BOOT[(univ, "game")], field=field)
    pd_, dd = contrast_p(ma, mb, df, BOOT[(univ, "date")], field=field)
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
    # stated R3 rule: INCONCLUSIVE requires BH pass AND fold stability,
    # but holdout n < 20 (or no holdout field). Tiny / unstable cells stay NOT CONFIRMED.
    if not row["fold_stable"]:
        return "NOT CONFIRMED"
    in_n = row["holdout_n"]
    if not np.isfinite(in_n) or in_n < 20:
        return "INCONCLUSIVE"
    if row["kind"] == "ACC":
        ok = (row["holdout_hit"] >= 0.90)
    else:
        ok = (row["holdout_edge"] > 0)
    return "CONFIRMED" if ok else "NOT CONFIRMED"


led["candidate_eligible"] = (led["row_type"] == "filter") & (led["disc_n"] >= 20) & (led["disc_games"] >= 5) & (led["disc_dates"] >= 2)
led["verdict"] = led.apply(verdict, axis=1)
led.to_csv(OUT / "r4_variant_ledger.csv", index=False)

# combined BH with R3 family (if ledger supplied)
combined = {}
try:
    r3p = find_input("r3_variant_ledger.csv")
    r3 = pd.read_csv(r3p)
    allp = np.concatenate([r3["p_primary"].astype(float).values, led["p_primary"].astype(float).values])
    qall = bh_qvalues(allp)
    n3 = len(r3)
    led["combined_bh_q"] = qall[n3:]
    led["combined_bonf_p"] = np.minimum(1.0, led["p_primary"].values * len(allp))
    led["combined_bh_pass"] = led["combined_bh_q"] <= 0.10
    led.to_csv(OUT / "r4_variant_ledger.csv", index=False)
    combined = dict(
        r3_tests=n3, r4_tests=len(led), total_tests=len(allp),
        r4_combined_bh_pass=led.loc[led["combined_bh_pass"], "variant_id"].tolist(),
        r4_combined_bonf05_pass=led.loc[led["combined_bonf_p"] <= 0.05, "variant_id"].tolist(),
    )
except Exception as e:
    combined = dict(error=str(e))

# ================================================================ R3-077 audit (red-team)
def cell(df, mask):
    s = df[mask]
    n = len(s)
    if n == 0:
        return dict(n=0)
    hits = int(s["hit"].sum())
    return dict(n=n, hits=hits, hit=hits / n, price=float(s["__price"].mean()),
                edge=hits / n - float(s["__price"].mean()),
                games=int(s["game_key"].nunique()), dates=int(s["date"].nunique()),
                wilson95=list(wilson(hits, n)))


audit = {}
p_reb_disc = u2["mtype"].eq("prop_reb") & u2["price_r"].ge(0.90 - 1e-9) & u2["price_r"].lt(0.93 - 1e-9)
p_reb_hold = hold["mtype"].eq("prop_reb") & hold["price_r"].ge(0.90 - 1e-9) & hold["price_r"].lt(0.93 - 1e-9)
audit["r3_077_discovery"] = cell(u2, p_reb_disc)
audit["r3_077_holdout"] = cell(hold, p_reb_hold)
sub = u2[p_reb_disc]
audit["duplicate_market_ticker_side"] = int(sub.duplicated(["market_ticker", "side"]).sum())
audit["unique_market_ticker_side"] = int(sub.drop_duplicates(["market_ticker", "side"]).shape[0])
audit["by_price"] = {str(k): cell(sub, sub["price_r"].eq(k)) for k in sorted(sub["price_r"].unique())}
audit["by_side"] = {str(k): cell(sub, sub["side"].eq(k)) for k in sorted(sub["side"].unique())}
audit["by_series"] = {str(k): cell(sub, sub["series"].eq(k)) for k in sorted(sub["series"].unique())}
audit["by_n_tickets"] = {
    "1": cell(sub, sub["n_tickets"].eq(1)),
    "2-3": cell(sub, sub["n_tickets"].ge(2) & sub["n_tickets"].le(3)),
    "4+": cell(sub, sub["n_tickets"].ge(4)),
}
audit["by_month"] = {str(k): cell(sub, sub["date"].map(lambda x: x.strftime("%Y-%m")).eq(k))
                      for k in sorted(set(sub["date"].map(lambda x: x.strftime("%Y-%m"))))}
# leave-one-date-out and leave-one-game-out
lodo = {}
for dt in sorted(sub["date"].unique()):
    s = sub[sub["date"] != dt]
    if len(s):
        lodo[str(dt)] = round(float(s["hit"].mean()), 4)
audit["leave_one_date_out"] = dict(min=min(lodo.values()), min_date=min(lodo, key=lodo.get),
                                   max=max(lodo.values()), max_date=max(lodo, key=lodo.get))
logo = {}
for gk in sub["game_key"].unique():
    s = sub[sub["game_key"] != gk]
    if len(s):
        logo[str(gk)] = round(float(s["hit"].mean()), 4)
audit["leave_one_game_out"] = dict(min=min(logo.values()), max=max(logo.values()))
# remove top/bottom contributing dates
date_hits = sub.groupby("date")["hit"].agg(["sum", "size", "mean"])
for k in [1, 2, 3]:
    drop_top = date_hits.sort_values("sum", ascending=False).index[:k]
    s = sub[~sub["date"].isin(drop_top)]
    audit[f"drop_top{k}_dates_by_hits"] = dict(n=len(s), hit=float(s["hit"].mean()) if len(s) else None)
audit["per_date"] = {str(d): dict(n=int(g["hit"].size), hit=round(float(g["hit"].mean()), 4),
                                  price=round(float(g["price_r"].mean()), 4))
                     for d, g in sub.groupby("date")}
# fresh-seed bootstrap for R3-077
audit["fresh_seed_p"] = {
    "p_acc_game_seed4242": float(pvals(p_reb_disc.values, u2, make_boot(u2, "game_key", 4242))[0]),
    "p_acc_date_seed4243": float(pvals(p_reb_disc.values, u2, make_boot(u2, "date", 4243))[0]),
    "p_edge_game_seed4244": float(pvals(p_reb_disc.values, u2, make_boot(u2, "game_key", 4244))[1]),
    "p_edge_date_seed4245": float(pvals(p_reb_disc.values, u2, make_boot(u2, "date", 4245))[1]),
}
# U1 REB band cells
u1_reb = u1[u1["stat_family"].eq("REB")]
u1_reb_cells = {}
for lo, hi in [(0.90, 0.93), (0.91, 0.93), (0.90, 0.91)]:
    for sv in ["yes", "no", "both"]:
        msk = u1_reb["ask_r"].ge(lo - 1e-9) & u1_reb["ask_r"].lt(hi - 1e-9)
        if sv != "both":
            msk &= u1_reb["side"].eq(sv)
        s = u1_reb[msk]
        u1_reb_cells[f"{lo}-{hi}|{sv}"] = dict(
            n=len(s), hit=round(float(s["hit"].mean()), 4) if len(s) else None,
            ask=round(float(s["ask_r"].mean()), 4) if len(s) else None)
audit["u1_reb_cells"] = u1_reb_cells
audit["holdout_structure"] = dict(
    games=int(hold[p_reb_hold]["game_key"].nunique()),
    dates=int(hold[p_reb_hold]["date"].nunique()),
    per_date={str(k): int(v) for k, v in hold[p_reb_hold].groupby("date").size().to_dict().items()},
)

(OUT / "r4_audit.json").write_text(json.dumps(audit, indent=2, default=str))
led.to_csv(OUT / "r4_variant_ledger.csv", index=False)

f = led[led.row_type == "filter"]
summary = dict(
    formal_tests=len(led), filters=len(f), contrasts=int((led.row_type == "contrast").sum()),
    bh_pass_ids=led.loc[led.bh_pass, "variant_id"].tolist(),
    bonf05_ids=led.loc[led.bonf_pass_05, "variant_id"].tolist(),
    verdict_counts={str(k): int(v) for k, v in f["verdict"].value_counts().to_dict().items()},
    disc_acc_over90=int((f["disc_hit"] >= 0.90).sum()),
    disc_edge_pos=int((f["disc_edge"] > 0).sum()),
    u1_n=len(u1), u1_hit=float(u1.hit.mean()), u1_price=float(u1["__price"].mean()),
    u2_n=len(u2), u2_hit=float(u2.hit.mean()), u2_price=float(u2["__price"].mean()),
    hold_n=len(hold), hold_hit=float(hold.hit.mean()), hold_price=float(hold["__price"].mean()),
    combined_with_r3=combined,
)
(OUT / "r4_summary.json").write_text(json.dumps(summary, indent=2))
print(json.dumps(summary, indent=2))
cols = ["variant_id", "universe", "kind", "rule", "disc_n", "disc_hit", "disc_price", "disc_edge",
        "p_primary", "bh_q", "fold_stability", "holdout_n", "holdout_hit", "holdout_price", "verdict"]
print("\nBH-passing filters:")
print(f[f.bh_pass][cols].to_string(index=False))
print("\nTop 20 discovery accuracy filters (n>=30):")
print(f[f.disc_n >= 30].sort_values("disc_hit", ascending=False)[cols].head(20).to_string(index=False))
print("\nAudit R3-077:")
print(json.dumps(audit, indent=2, default=str)[:4000])
