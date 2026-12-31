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


# ---------------------------------------------------------------- load & prep
k = pd.read_csv(find_input("kalshi_legs_85_95.csv.gz"))
u1 = k[k.sport == "NBA"].copy()
u1["date"] = pd.to_datetime(u1["date"]).dt.date
u1["ask_r"] = np.round(u1["ask"].astype(float), 2)
u1["bid_r"] = np.round(u1["bid"].astype(float), 2)
u1["spread_cents"] = np.round(u1["ask"].astype(float) - u1["bid"].astype(float), 2)
u1["mid_r"] = np.round((u1["bid"].astype(float) + u1["ask"].astype(float)) / 2.0, 4)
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
              "base_n", "base_start_rate_l10", "base_dnp_l5", "rest_days", "lead_h", "abs_spread",
              "price_r", "model_p", "cal_p"]:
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


# ---------------------------------------------------------------- new U2 features
def add_hist_features(u2, hold):
    """Prequential (strictly-earlier-date) player/team prop hit history.
    Holdout features use discovery rows only (no holdout leakage)."""
    u2 = u2.copy()
    hold = hold.copy()
    pr = u2[u2["is_prop"]].copy()
    pr = pr[pr["player"].notna()]

    # player
    daily = pr.groupby(["player", "date"]).agg(dn=("hit", "size"), dh=("hit", "sum")).reset_index()
    daily = daily.sort_values(["player", "date"])
    g = daily.groupby("player")
    daily["cum_n"] = g["dn"].cumsum()
    daily["cum_h"] = g["dh"].cumsum()
    daily["prior_n"] = daily["cum_n"] - daily["dn"]
    daily["prior_hit"] = np.where(
        daily["prior_n"] > 0, (daily["cum_h"] - daily["dh"]) / daily["prior_n"].replace(0, np.nan), np.nan
    )
    pkey = daily.set_index(["player", "date"])[["prior_n", "prior_hit"]].rename(
        columns={"prior_n": "player_prior_n", "prior_hit": "player_prior_hit"}
    )
    u2 = u2.join(pkey, on=["player", "date"])
    tot = pr.groupby("player").agg(tn=("hit", "size"), th=("hit", "sum"))
    hold = hold.join(tot, on="player")
    hold["player_prior_n"] = hold["tn"]
    hold["player_prior_hit"] = np.where(hold["tn"] > 0, hold["th"] / hold["tn"], np.nan)

    # team (subject_team)
    pt = pr[pr["subject_team"].notna()]
    td = pt.groupby(["subject_team", "date"]).agg(dn=("hit", "size"), dh=("hit", "sum")).reset_index()
    td = td.sort_values(["subject_team", "date"])
    gt = td.groupby("subject_team")
    td["cum_n"] = gt["dn"].cumsum()
    td["cum_h"] = gt["dh"].cumsum()
    td["team_prior_n"] = td["cum_n"] - td["dn"]
    td["team_prior_hit"] = np.where(
        td["team_prior_n"] > 0,
        (td["cum_h"] - td["dh"]) / td["team_prior_n"].replace(0, np.nan),
        np.nan,
    )
    tkey = td.set_index(["subject_team", "date"])[["team_prior_n", "team_prior_hit"]]
    u2 = u2.join(tkey, on=["subject_team", "date"])
    ttot = pt.groupby("subject_team").agg(ttn=("hit", "size"), tth=("hit", "sum"))
    hold = hold.join(ttot, on="subject_team")
    hold["team_prior_n"] = hold["ttn"]
    hold["team_prior_hit"] = np.where(hold["ttn"] > 0, hold["tth"] / hold["ttn"], np.nan)

    # same player-game multi-leg (contemporaneous, no outcome info)
    for df in (u2, hold):
        pp = df[df["is_prop"] & df["player"].notna()]
        cnt = pp.groupby(["player", "date", "game_key"])["market_ticker"].transform("nunique")
        df["pg_multileg"] = False
        df.loc[pp.index, "pg_multileg"] = (cnt >= 2).values
    return u2, hold


u2, hold = add_hist_features(u2, hold)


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


def pvals(mask, df, b, kind="ACC"):
    st = cluster_stats(mask, df, b)
    if st is None:
        return (1.0, 1.0)
    hb, _, eb = st
    p_acc = ((hb <= 0.90).sum() + 1) / (len(hb) + 1)
    # EDGE null: hit <= price; one-sided prob that hit-price > 0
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


# ---------------------------------------------------------------- U1 new features
sp = u1["stat_family"]
qmin = u1["quote_minutes_before_start"]
spread_c = u1["spread_cents"]
yes1 = u1["side"].eq("yes")
prop_mask_u1 = sp.isin(["PTS", "REB", "AST", "3PM"])
u1["prop_line"] = np.nan
u1.loc[prop_mask_u1, "prop_line"] = (
    u1.loc[prop_mask_u1, "kalshi_ticker"].str.extract(r"-(\d+(?:\.\d+)?)$")[0].astype(float).values
)

# line depth per player-game-stat (number of distinct lines quoted)
u1["line_depth"] = np.nan
pp = u1[prop_mask_u1 & u1["player"].notna()].copy()
ld = pp.groupby(["date", "game_id", "player", "stat_family"])["prop_line"].transform("nunique")
u1.loc[pp.index, "line_depth"] = ld.values

# total line (last ticker token) and spread margin (trailing digits)
u1["total_line"] = np.nan
mtot = sp.eq("Total")
u1.loc[mtot, "total_line"] = (
    u1.loc[mtot, "kalshi_ticker"].str.split("-").str[-1].astype(float).values
)
u1["spread_margin"] = np.nan
mspr = sp.eq("Spread")
u1.loc[mspr, "spread_margin"] = (
    u1.loc[mspr, "kalshi_ticker"].str.split("-").str[-1].str.extract(r"(\d+(?:\.\d+)?)$")[0].astype(float).values
)

# game slate count (rows / liquidity proxy)
u1["game_slate_n"] = u1.groupby(["date", "game_id"])["kalshi_ticker"].transform("nunique")

# ---------------------------------------------------------------- variant scaffolding
variants = []


def add(universe, rule, kind, u1_mask=None, u2_mask=None, hold_mask=None, hold_note=""):
    variants.append(dict(universe=universe, rule=rule, kind=kind, u1_mask=u1_mask, u2_mask=u2_mask,
                         hold_mask=hold_mask, hold_note=hold_note))


def u2_both(fn):
    return fn(u2).fillna(False).astype(bool), fn(hold).fillna(False).astype(bool)


def add_u2(rule, fn, kind="ACC", hold_note="frozen U2 predicate applied to holdout ticket legs"):
    a, h = u2_both(fn)
    add("U2", rule, kind, u2_mask=a, hold_mask=h, hold_note=hold_note)


def add_u1(rule, fn, kind="ACC", hold_fn=None, hold_note=""):
    a = fn(u1).fillna(False).astype(bool)
    hm = hold_fn(hold).fillna(False).astype(bool) if hold_fn is not None else None
    add("U1", rule, kind, u1_mask=a, hold_mask=hm, hold_note=hold_note)


# ---------------------------------------------------------------- U2 predicates
def P88(d):
    return d["price_r"].ge(0.88 - 1e-9)


def PROP(d):
    return d["is_prop"]


def REB(d):
    return d["mtype"].eq("prop_reb")


def inb(d, lo, hi):
    return d["price_r"].ge(lo - 1e-9) & d["price_r"].lt(hi - 1e-9)


def incl(d, lo, hi):
    return d["price_r"].ge(lo - 1e-9) & d["price_r"].le(hi + 1e-9)


def l5l10(d):
    return (d["base_l5_min"] - d["base_l10_min"]).abs()


def prior_ok(d, thr, minn):
    return d["player_prior_n"].ge(minn) & d["player_prior_hit"].ge(thr)


def team_ok(d, thr, minn):
    return d["team_prior_n"].ge(minn) & d["team_prior_hit"].ge(thr)


def inj_notlisted(d):
    return d["injury_status"].fillna("").str.contains("not listed", case=False, regex=False)


POCKET88 = lambda d: REB(d) & P88(d)

# --- Block 1: red-team / boundaries of the CONFIRMED rebound pocket
reb_rt = [
    ("prop_reb price 0.88-0.90 (ACC)", lambda d: REB(d) & inb(d, 0.88, 0.90)),
    ("prop_reb price 0.89-0.90 (ACC)", lambda d: REB(d) & inb(d, 0.89, 0.90)),
    ("prop_reb price 0.95-1.00 (ACC)", lambda d: REB(d) & incl(d, 0.95, 1.00)),
    ("prop_reb price>=0.88 & abs_spread 6-9 (ACC)", lambda d: POCKET88(d) & d["abs_spread"].ge(6) & d["abs_spread"].le(9)),
    ("prop_reb price>=0.88 & abs_spread>=11 (ACC)", lambda d: POCKET88(d) & d["abs_spread"].ge(11)),
    ("prop_reb price>=0.88 & abs_spread>=12 (ACC)", lambda d: POCKET88(d) & d["abs_spread"].ge(12)),
    ("prop_reb price>=0.88 & opp_b2b=True (ACC)", lambda d: POCKET88(d) & d["opp_b2b"].eq(True)),
    ("prop_reb price>=0.88 & rest_days=1 (ACC)", lambda d: POCKET88(d) & d["rest_days"].eq(1)),
    ("prop_reb price>=0.88 & rest_days>=3 (ACC)", lambda d: POCKET88(d) & d["rest_days"].ge(3)),
    ("prop_reb price>=0.88 & start_rate_l10>=0.9 (ACC)", lambda d: POCKET88(d) & d["base_start_rate_l10"].ge(0.9)),
    ("prop_reb price>=0.88 & abs(l5-l10)<=1.5 (ACC)", lambda d: POCKET88(d) & l5l10(d).le(1.5)),
    ("prop_reb price>=0.88 & abs(l5-l10)>=4 (ACC)", lambda d: POCKET88(d) & l5l10(d).ge(4)),
    ("prop_reb price>=0.88 & base_l10_min>=28 (ACC)", lambda d: POCKET88(d) & d["base_l10_min"].ge(28)),
    ("prop_reb price>=0.88 & base_n missing (ACC)", lambda d: POCKET88(d) & d["base_n"].isna()),
    ("prop_reb price>=0.88 & base_n 1-2 (ACC)", lambda d: POCKET88(d) & d["base_n"].ge(1) & d["base_n"].le(2)),
    ("prop_reb price>=0.88 & n_tickets>=3 (ACC)", lambda d: POCKET88(d) & d["n_tickets"].ge(3)),
    ("prop_reb price>=0.88 & n_tickets>=5 (ACC)", lambda d: POCKET88(d) & d["n_tickets"].ge(5)),
    ("prop_reb price>=0.88 & model_p nonnull (ACC)", lambda d: POCKET88(d) & d["model_p"].notna()),
    ("prop_reb price>=0.88 & model_p>=0.90 (ACC)", lambda d: POCKET88(d) & d["model_p"].ge(0.90)),
    ("prop_reb price>=0.88 & model_p>=price (ACC)", lambda d: POCKET88(d) & d["model_p"].ge(d["price_r"])),
    ("prop_reb price>=0.88 & cal_p>=0.90 (ACC)", lambda d: POCKET88(d) & d["cal_p"].ge(0.90)),
    ("prop_reb price>=0.88 & player_prior_hit>=0.90 (n>=3) (ACC)", lambda d: POCKET88(d) & prior_ok(d, 0.90, 3)),
    ("prop_reb price>=0.88 & player_prior_n>=8 (ACC)", lambda d: POCKET88(d) & d["player_prior_n"].ge(8)),
]
for rule, fn in reb_rt:
    add_u2(rule, fn)

# --- Block 2: family / series / protection (new cuts)
fam_rt = [
    ("prop_3pt price>=0.88 & unprotected (ACC)", lambda d: d["mtype"].eq("prop_3pt") & P88(d) & d["prot"].eq(False)),
    ("prop_3pt price>=0.88 & protected (ACC)", lambda d: d["mtype"].eq("prop_3pt") & P88(d) & d["prot"].eq(True)),
    ("prop_pts price>=0.88 & unprotected (ACC)", lambda d: d["mtype"].eq("prop_pts") & P88(d) & d["prot"].eq(False)),
    ("prop_pts price>=0.88 & protected (ACC)", lambda d: d["mtype"].eq("prop_pts") & P88(d) & d["prot"].eq(True)),
    ("prop_ast price>=0.88 & unprotected (ACC)", lambda d: d["mtype"].eq("prop_ast") & P88(d) & d["prot"].eq(False)),
    ("prop_ast price>=0.88 & protected (ACC)", lambda d: d["mtype"].eq("prop_ast") & P88(d) & d["prot"].eq(True)),
    ("obscure props price>=0.88 (ACC)", lambda d: d["mtype"].isin(["prop_pra", "prop_stl", "prop_blk", "prop_2d", "prop_stock", "prop_3d"]) & P88(d)),
    ("moneyline price>=0.88 (ACC)", lambda d: d["mtype"].eq("moneyline") & P88(d)),
    ("spread mtype2=spread anchor price>=0.88 (ACC)", lambda d: d["mtype2"].eq("spread") & P88(d)),
    ("spread mtype2=alt_spread price>=0.88 (ACC)", lambda d: d["mtype2"].eq("alt_spread") & P88(d)),
    ("spread price 0.88-0.90 (ACC)", lambda d: d["mtype"].eq("spread") & inb(d, 0.88, 0.90)),
    ("totals+team_total price>=0.88 (ACC)", lambda d: d["mtype"].isin(["total", "team_total"]) & P88(d)),
    ("team_total price>=0.88 (ACC)", lambda d: d["mtype"].eq("team_total") & P88(d)),
    ("total price>=0.88 (ACC)", lambda d: d["mtype"].eq("total") & P88(d)),
    ("period=period & props price>=0.88 (ACC)", lambda d: d["period"].eq("period") & PROP(d) & P88(d)),
]
for rule, fn in fam_rt:
    add_u2(rule, fn)

# --- Block 3: new all-props price bands and slices
props_new = [
    ("all props price 0.80-0.85 (ACC)", lambda d: PROP(d) & inb(d, 0.80, 0.85)),
    ("all props price 0.85-0.88 (ACC)", lambda d: PROP(d) & inb(d, 0.85, 0.88)),
    ("all props price 0.88-0.90 (ACC)", lambda d: PROP(d) & inb(d, 0.88, 0.90)),
    ("all props price 0.90-0.92 (ACC)", lambda d: PROP(d) & inb(d, 0.90, 0.92)),
    ("all props price 0.92-0.95 (ACC)", lambda d: PROP(d) & incl(d, 0.92, 0.95)),
    ("all props price 0.90-0.93 (ACC)", lambda d: PROP(d) & inb(d, 0.90, 0.93)),
    ("all props price>=0.88 & lead_h 0.5-2 (ACC)", lambda d: PROP(d) & P88(d) & d["lead_h"].gt(0.5) & d["lead_h"].le(2)),
    ("all props price>=0.88 & lead_h 2-6 (ACC)", lambda d: PROP(d) & P88(d) & d["lead_h"].gt(2) & d["lead_h"].le(6)),
    ("all props price>=0.88 & lead_h>6 (ACC)", lambda d: PROP(d) & P88(d) & d["lead_h"].gt(6)),
    ("all props price>=0.88 & rest_days=1 (ACC)", lambda d: PROP(d) & P88(d) & d["rest_days"].eq(1)),
    ("all props price>=0.88 & rest_days>=3 (ACC)", lambda d: PROP(d) & P88(d) & d["rest_days"].ge(3)),
    ("all props price>=0.88 & rest_days missing (ACC)", lambda d: PROP(d) & P88(d) & d["rest_days"].isna()),
    ("all props price>=0.88 & opp_b2b=True (ACC)", lambda d: PROP(d) & P88(d) & d["opp_b2b"].eq(True)),
    ("all props price>=0.88 & b2b & opp_b2b (ACC)", lambda d: PROP(d) & P88(d) & d["b2b"].eq(True) & d["opp_b2b"].eq(True)),
    ("all props price>=0.88 & abs(l5-l10)<=1.5 (ACC)", lambda d: PROP(d) & P88(d) & l5l10(d).le(1.5)),
    ("all props price>=0.88 & abs(l5-l10)>=4 (ACC)", lambda d: PROP(d) & P88(d) & l5l10(d).ge(4)),
    ("all props price>=0.88 & l10-l5>=1 (ACC)", lambda d: PROP(d) & P88(d) & (d["base_l10_min"] - d["base_l5_min"]).ge(1)),
    ("all props price>=0.88 & base_season_min<=18 (ACC)", lambda d: PROP(d) & P88(d) & d["base_season_min"].le(18)),
    ("all props price>=0.88 & base_n missing (ACC)", lambda d: PROP(d) & P88(d) & d["base_n"].isna()),
    ("all props price>=0.88 & base_n 1-2 (ACC)", lambda d: PROP(d) & P88(d) & d["base_n"].ge(1) & d["base_n"].le(2)),
    ("all props price>=0.88 & dnp_l5=0 & start>=0.9 (ACC)", lambda d: PROP(d) & P88(d) & d["base_dnp_l5"].eq(0) & d["base_start_rate_l10"].ge(0.9)),
    ("all props price>=0.88 & proj_min nonnull (ACC)", lambda d: PROP(d) & P88(d) & d["proj_min_logged"].notna()),
    ("all props price>=0.88 & model_p nonnull (ACC)", lambda d: PROP(d) & P88(d) & d["model_p"].notna()),
    ("all props price>=0.88 & model_p null (ACC)", lambda d: PROP(d) & P88(d) & d["model_p"].isna()),
    ("all props price>=0.88 & model_p>=0.90 (ACC)", lambda d: PROP(d) & P88(d) & d["model_p"].ge(0.90)),
    ("all props price>=0.88 & model_p>=price (ACC)", lambda d: PROP(d) & P88(d) & d["model_p"].ge(d["price_r"])),
    ("all props price>=0.88 & model_p<=price-0.05 (ACC)", lambda d: PROP(d) & P88(d) & d["model_p"].le(d["price_r"] - 0.05)),
    ("all props price>=0.88 & cal_p nonnull (ACC)", lambda d: PROP(d) & P88(d) & d["cal_p"].notna()),
    ("all props price>=0.88 & cal_p>=0.92 (ACC)", lambda d: PROP(d) & P88(d) & d["cal_p"].ge(0.92)),
    ("all props price>=0.88 & cal_p>=price+0.02 (ACC)", lambda d: PROP(d) & P88(d) & d["cal_p"].ge(d["price_r"] + 0.02)),
    ("all props price>=0.88 & injury_status nonnull (ACC)", lambda d: PROP(d) & P88(d) & d["injury_status"].notna()),
    ("all props price>=0.88 & injury not listed (ACC)", lambda d: PROP(d) & P88(d) & inj_notlisted(d)),
    ("all props price>=0.88 & player_prior_hit>=0.90 (n>=5) (ACC)", lambda d: PROP(d) & P88(d) & prior_ok(d, 0.90, 5)),
    ("all props price>=0.88 & player_prior_hit>=0.93 (n>=5) (ACC)", lambda d: PROP(d) & P88(d) & prior_ok(d, 0.93, 5)),
    ("all props price>=0.88 & player_prior_hit 0.85-0.90 (n>=5) (ACC)", lambda d: PROP(d) & P88(d) & d["player_prior_n"].ge(5) & d["player_prior_hit"].ge(0.85) & d["player_prior_hit"].lt(0.90)),
    ("all props price>=0.88 & player_prior_hit<0.85 (n>=5) (ACC)", lambda d: PROP(d) & P88(d) & d["player_prior_n"].ge(5) & d["player_prior_hit"].lt(0.85)),
    ("all props price>=0.88 & player_prior_n=0 (ACC)", lambda d: PROP(d) & P88(d) & d["player_prior_n"].eq(0)),
    ("all props price>=0.88 & player_prior_n>=8 (ACC)", lambda d: PROP(d) & P88(d) & d["player_prior_n"].ge(8)),
    ("all props price>=0.88 & player_prior_n 1-4 (ACC)", lambda d: PROP(d) & P88(d) & d["player_prior_n"].ge(1) & d["player_prior_n"].le(4)),
    ("all props price>=0.88 & team_prior_hit>=0.90 (n>=10) (ACC)", lambda d: PROP(d) & P88(d) & team_ok(d, 0.90, 10)),
    ("all props price>=0.88 & same player-game multi-leg (ACC)", lambda d: PROP(d) & P88(d) & d["pg_multileg"].eq(True)),
    ("all props price 0.90-0.93 & side=no (ACC)", lambda d: PROP(d) & inb(d, 0.90, 0.93) & d["side"].eq("no")),
    ("all props price 0.90-0.93 & side=yes (ACC)", lambda d: PROP(d) & inb(d, 0.90, 0.93) & d["side"].eq("yes")),
    ("all props price>=0.88 & abs_spread>=12 (ACC)", lambda d: PROP(d) & P88(d) & d["abs_spread"].ge(12)),
    ("all props price>=0.88 & abs_spread 6-9 (ACC)", lambda d: PROP(d) & P88(d) & d["abs_spread"].ge(6) & d["abs_spread"].le(9)),
    ("all props price>=0.88 & abs_spread<=3 (ACC)", lambda d: PROP(d) & P88(d) & d["abs_spread"].le(3)),
]
for rule, fn in props_new:
    add_u2(rule, fn)

# --- Block 4: EDGE (hit > price) variants for key new cells
edge_new = [
    ("all props price>=0.88 & player_prior_hit>=0.90 (n>=5) (EDGE)", lambda d: PROP(d) & P88(d) & prior_ok(d, 0.90, 5)),
    ("all props price>=0.88 & model_p>=price (EDGE)", lambda d: PROP(d) & P88(d) & d["model_p"].ge(d["price_r"])),
    ("prop_reb price>=0.88 & unprotected (EDGE)", lambda d: POCKET88(d) & d["prot"].eq(False)),
    ("all props price 0.88-0.90 (EDGE)", lambda d: PROP(d) & inb(d, 0.88, 0.90)),
    ("all props price 0.92-0.95 (EDGE)", lambda d: PROP(d) & incl(d, 0.92, 0.95)),
    ("prop_reb price>=0.88 & n_tickets>=3 (EDGE)", lambda d: POCKET88(d) & d["n_tickets"].ge(3)),
]
for rule, fn in edge_new:
    add_u2(rule, fn, kind="EDGE")

# ---------------------------------------------------------------- U1 new variants
U1P88 = lambda d: d["ask_r"].ge(0.88 - 1e-9)
PROPU1 = lambda d: d["stat_family"].isin(["PTS", "REB", "AST", "3PM"])

u1_simple = [
    ("U1 bid>=0.90 & ask>=0.88 (ACC)", lambda d: U1P88(d) & d["bid_r"].ge(0.90)),
    ("U1 bid>=0.92 & ask>=0.88 (ACC)", lambda d: U1P88(d) & d["bid_r"].ge(0.92)),
    ("U1 tight quote<=1c & ask>=0.88 (ACC)", lambda d: U1P88(d) & d["spread_cents"].le(0.0101)),
    ("U1 wide quote>=2c & ask>=0.88 (ACC)", lambda d: U1P88(d) & d["spread_cents"].ge(0.0199)),
    ("U1 very wide quote>=6c & ask>=0.88 (ACC)", lambda d: U1P88(d) & d["spread_cents"].ge(0.0599)),
    ("U1 mid-price 0.90-0.93 (ACC)", lambda d: d["mid_r"].ge(0.90 - 1e-9) & d["mid_r"].le(0.93 + 1e-9)),
    ("U1 mid-price 0.90-0.93 & props (ACC)", lambda d: PROPU1(d) & d["mid_r"].ge(0.90 - 1e-9) & d["mid_r"].le(0.93 + 1e-9)),
    ("U1 quote<=10m & ask>=0.88 (ACC)", lambda d: U1P88(d) & qmin.le(10)),
    ("U1 quote 10-30m & ask>=0.88 (ACC)", lambda d: U1P88(d) & qmin.gt(10) & qmin.le(30)),
    ("U1 quote 30-60m & ask>=0.88 (ACC)", lambda d: U1P88(d) & qmin.gt(30) & qmin.le(60)),
    ("U1 quote 60-120m & ask>=0.88 (ACC)", lambda d: U1P88(d) & qmin.gt(60) & qmin.le(120)),
    ("U1 quote 120-360m & ask>=0.88 (ACC)", lambda d: U1P88(d) & qmin.gt(120) & qmin.le(360)),
    ("U1 quote>=360m & ask>=0.88 (ACC)", lambda d: U1P88(d) & qmin.gt(360)),
    ("U1 props line_depth>=5 & ask>=0.88 (ACC)", lambda d: PROPU1(d) & U1P88(d) & d["line_depth"].ge(5)),
    ("U1 props line_depth<=3 & ask>=0.88 (ACC)", lambda d: PROPU1(d) & U1P88(d) & d["line_depth"].le(3)),
    ("U1 game slate count>=15 & ask>=0.88 (ACC)", lambda d: U1P88(d) & d["game_slate_n"].ge(15)),
    ("U1 game slate count<=8 & ask>=0.88 (ACC)", lambda d: U1P88(d) & d["game_slate_n"].le(8)),
]
for rule, fn in u1_simple:
    add_u1(rule, fn, hold_note="U1 has no holdout quotes (file ends 2026-12-26); no U2 proxy for bid/mid/quote-time/depth")

u1_tier = [
    ("U1 REB line<=6 & ask>=0.88 (ACC)",
     lambda d: d["stat_family"].eq("REB") & d["prop_line"].le(6) & U1P88(d),
     lambda d: d["is_prop"] & d["mtype"].eq("prop_reb") & d["line"].le(6) & P88(d)),
    ("U1 REB line>=9 & ask>=0.88 (ACC)",
     lambda d: d["stat_family"].eq("REB") & d["prop_line"].ge(9) & U1P88(d),
     lambda d: d["is_prop"] & d["mtype"].eq("prop_reb") & d["line"].ge(9) & P88(d)),
    ("U1 3PM line>=4 & ask>=0.88 (ACC)",
     lambda d: d["stat_family"].eq("3PM") & d["prop_line"].ge(4) & U1P88(d),
     lambda d: d["is_prop"] & d["mtype"].eq("prop_3pt") & d["line"].ge(4) & P88(d)),
    ("U1 3PM line<=1 & ask>=0.88 (ACC)",
     lambda d: d["stat_family"].eq("3PM") & d["prop_line"].le(1) & U1P88(d),
     lambda d: d["is_prop"] & d["mtype"].eq("prop_3pt") & d["line"].le(1) & P88(d)),
    ("U1 PTS line<=18 & ask>=0.88 (ACC)",
     lambda d: d["stat_family"].eq("PTS") & d["prop_line"].le(18) & U1P88(d),
     lambda d: d["is_prop"] & d["mtype"].eq("prop_pts") & d["line"].le(18) & P88(d)),
    ("U1 PTS line>=24 & ask>=0.88 (ACC)",
     lambda d: d["stat_family"].eq("PTS") & d["prop_line"].ge(24) & U1P88(d),
     lambda d: d["is_prop"] & d["mtype"].eq("prop_pts") & d["line"].ge(24) & P88(d)),
    ("U1 AST line<=4 & ask>=0.88 (ACC)",
     lambda d: d["stat_family"].eq("AST") & d["prop_line"].le(4) & U1P88(d),
     lambda d: d["is_prop"] & d["mtype"].eq("prop_ast") & d["line"].le(4) & P88(d)),
    ("U1 AST line>=8 & ask>=0.88 (ACC)",
     lambda d: d["stat_family"].eq("AST") & d["prop_line"].ge(8) & U1P88(d),
     lambda d: d["is_prop"] & d["mtype"].eq("prop_ast") & d["line"].ge(8) & P88(d)),
    ("U1 Total line<=220 & ask>=0.88 (ACC)",
     lambda d: d["stat_family"].eq("Total") & d["total_line"].le(220) & U1P88(d),
     lambda d: d["mtype"].eq("total") & P88(d)),
    ("U1 Total line>=230 & ask>=0.88 (ACC)",
     lambda d: d["stat_family"].eq("Total") & d["total_line"].ge(230) & U1P88(d),
     lambda d: d["mtype"].eq("total") & P88(d)),
    ("U1 Spread margin 6-9 & ask>=0.88 (ACC)",
     lambda d: d["stat_family"].eq("Spread") & d["spread_margin"].ge(6) & d["spread_margin"].le(9) & U1P88(d),
     lambda d: d["mtype"].eq("spread") & P88(d)),
    ("U1 Spread margin>=12 & ask>=0.88 (ACC)",
     lambda d: d["stat_family"].eq("Spread") & d["spread_margin"].ge(12) & U1P88(d),
     lambda d: d["mtype"].eq("spread") & P88(d)),
]
for rule, f1, fh in u1_tier:
    add_u1(rule, f1, hold_fn=fh,
           hold_note="U1 has no holdout quotes; U2 ticket-leg proxy (same family/line tier & price>=0.88, total/spread price>=0.88)")

# ---------------------------------------------------------------- contrasts
contrasts = [
    ("R5-C1", "U2", "props price>=0.88 player_prior_hit>=0.90 minus <0.85 (n>=5) edge",
     lambda d: PROP(d) & P88(d) & prior_ok(d, 0.90, 5),
     lambda d: PROP(d) & P88(d) & d["player_prior_n"].ge(5) & d["player_prior_hit"].lt(0.85), "edge"),
    ("R5-C2", "U2", "prop_reb price>=0.88 unprotected minus protected edge",
     lambda d: POCKET88(d) & d["prot"].eq(False), lambda d: POCKET88(d) & d["prot"].eq(True), "edge"),
    ("R5-C3", "U2", "props price>=0.88 stable minutes <=1.5 minus volatile >=4 edge",
     lambda d: PROP(d) & P88(d) & l5l10(d).le(1.5), lambda d: PROP(d) & P88(d) & l5l10(d).ge(4), "edge"),
    ("R5-C4", "U2", "props price>=0.88 lead_h 0.5-2 minus <=0.5 edge",
     lambda d: PROP(d) & P88(d) & d["lead_h"].gt(0.5) & d["lead_h"].le(2),
     lambda d: PROP(d) & P88(d) & d["lead_h"].le(0.5), "edge"),
    ("R5-C5", "U2", "all props price 0.90-0.92 minus 0.92-0.95 hit",
     lambda d: PROP(d) & inb(d, 0.90, 0.92), lambda d: PROP(d) & incl(d, 0.92, 0.95), "hit"),
    ("R5-C6", "U2", "prop_reb price 0.88-0.90 minus 0.90-0.93 edge",
     lambda d: REB(d) & inb(d, 0.88, 0.90), lambda d: REB(d) & inb(d, 0.90, 0.93), "edge"),
    ("R5-C7", "U1", "bid>=0.90 minus bid<0.90 edge at ask>=0.88",
     lambda d: U1P88(d) & d["bid_r"].ge(0.90), lambda d: U1P88(d) & d["bid_r"].lt(0.90), "edge"),
    ("R5-C8", "U1", "quote<=30m minus quote>120m edge at ask>=0.88",
     lambda d: U1P88(d) & qmin.le(30), lambda d: U1P88(d) & qmin.gt(120), "edge"),
    ("R5-C9", "U1", "props line_depth>=5 minus <=3 edge at ask>=0.88",
     lambda d: PROPU1(d) & U1P88(d) & d["line_depth"].ge(5),
     lambda d: PROPU1(d) & U1P88(d) & d["line_depth"].le(3), "edge"),
    ("R5-C10", "U2", "props price>=0.88 model_p>=price minus model_p<price edge",
     lambda d: PROP(d) & P88(d) & d["model_p"].ge(d["price_r"]),
     lambda d: PROP(d) & P88(d) & d["model_p"].lt(d["price_r"]), "edge"),
]

# ---------------------------------------------------------------- dedup check vs prior ledgers
prior_rules = set()
for fn in ["r3_variant_ledger.csv", "r4_variant_ledger.csv"]:
    try:
        prior_rules |= set(pd.read_csv(find_input(fn))["rule"].astype(str))
    except Exception:
        pass
new_rules = [v["rule"] for v in variants] + [c[2] for c in contrasts]
dups = [x for x in new_rules if x in prior_rules]

# ---------------------------------------------------------------- evaluate
rows = []
for i, v in enumerate(variants, 1):
    vid = f"R5-{i:03d}"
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
led.to_csv(OUT / "r5_variant_ledger.csv", index=False)

# combined BH with R3 + R4
combined = {}
try:
    r3 = pd.read_csv(find_input("r3_variant_ledger.csv"))
    r4 = pd.read_csv(find_input("r4_variant_ledger.csv"))
    allp = np.concatenate([r3["p_primary"].astype(float).values,
                           r4["p_primary"].astype(float).values,
                           led["p_primary"].astype(float).values])
    qall = bh_qvalues(allp)
    n34 = len(r3) + len(r4)
    led["combined_bh_q"] = qall[n34:]
    led["combined_bonf_p"] = np.minimum(1.0, led["p_primary"].values * len(allp))
    led["combined_bh_pass"] = led["combined_bh_q"] <= 0.10
    combined = dict(r3_tests=len(r3), r4_tests=len(r4), r5_tests=len(led), total_tests=len(allp),
                    r5_combined_bh_pass=led.loc[led["combined_bh_pass"], "variant_id"].tolist(),
                    r5_combined_bonf05_pass=led.loc[led["combined_bonf_p"] <= 0.05, "variant_id"].tolist())
    led.to_csv(OUT / "r5_variant_ledger.csv", index=False)
except Exception as e:
    combined = dict(error=str(e))

# ---------------------------------------------------------------- red-team audit of R4 confirmed rules
def cell(df, mask):
    s = df[mask.reindex(df.index).fillna(False).astype(bool)]
    n = len(s)
    if n == 0:
        return dict(n=0)
    hits = int(s["hit"].sum())
    return dict(n=n, hits=hits, hit=hits / n, price=float(s["__price"].mean()),
                edge=hits / n - float(s["__price"].mean()),
                games=int(s["game_key"].nunique()), dates=int(s["date"].nunique()),
                wilson95=list(wilson(hits, n)))


rt_rules = {
    "R3-077/R4-031 prop_reb 0.90-0.93": lambda d: REB(d) & inb(d, 0.90, 0.93),
    "R4-007 prop_reb 0.89-0.93": lambda d: REB(d) & inb(d, 0.89, 0.93),
    "R4-008 prop_reb 0.90-0.95": lambda d: REB(d) & incl(d, 0.90, 0.95),
    "R4-042 prop_reb>=0.88 & n_tickets>=2": lambda d: POCKET88(d) & d["n_tickets"].ge(2),
    "R4-055 props>=0.88 & abs_spread>=10": lambda d: PROP(d) & P88(d) & d["abs_spread"].ge(10),
    "R4-065 props>=0.88 & home": lambda d: PROP(d) & P88(d) & d["home_away"].eq("home"),
    "R4-070 props>=0.88 & rest_days>=2": lambda d: PROP(d) & P88(d) & d["rest_days"].ge(2),
}
audit = {}
for name, fn in rt_rules.items():
    dm = fn(u2)
    hm = fn(hold)
    info = dict(discovery=cell(u2, dm), holdout=cell(hold, hm))
    hs = hold[hm]
    if len(hs):
        info["holdout_by_date"] = {
            str(d): dict(n=int(len(g)), hit=round(float(g["hit"].mean()), 4))
            for d, g in hs.groupby("date")
        }
        info["holdout_prot_share"] = float(hs["prot"].mean())
        info["holdout_side_yes_share"] = float(hs["side"].eq("yes").mean())
        info["holdout_by_prot_side"] = {
            f"prot={p}|side={s}": cell(hs, pd.Series(True, index=hs.index) & hs["prot"].eq(p) & hs["side"].eq(s))
            for p in [True, False] for s in ["yes", "no"]
        }
        info["holdout_by_family"] = {
            str(mt): dict(n=int(len(g)), hit=round(float(g["hit"].mean()), 4), price=round(float(g["price_r"].mean()), 4))
            for mt, g in hs.groupby("mtype")
        }
    # leave-one-date-out on discovery
    ds = u2[dm]
    if len(ds):
        loo = []
        for dte, g in ds.groupby("date"):
            rest = ds[ds["date"] != dte]
            loo.append((str(dte), int(len(rest)), round(float(rest["hit"].mean()), 4)))
        info["discovery_loo_date_range"] = [min(x[2] for x in loo), max(x[2] for x in loo)]
    audit[name] = info

# new R5 boundary sensitivity for R4-055 (spread threshold)
spread_sens = {}
for lo, hi in [(0, 3), (4, 5), (6, 9), (10, 11), (12, 14), (15, 100)]:
    msk_d = PROP(u2) & P88(u2) & u2["abs_spread"].ge(lo) & u2["abs_spread"].le(hi)
    msk_h = PROP(hold) & P88(hold) & hold["abs_spread"].ge(lo) & hold["abs_spread"].le(hi)
    spread_sens[f"abs_spread {lo}-{hi}"] = dict(discovery=cell(u2, msk_d), holdout=cell(hold, msk_h))
audit["R4-055_spread_boundary_sensitivity"] = spread_sens

# new R5 player-history sanity: correlation with hit and holdout coverage
try:
    pr_audit = {}
    for lbl, cond in [
        ("prior_hit>=0.90 n>=5", lambda d: PROP(d) & P88(d) & prior_ok(d, 0.90, 5)),
        ("prior_hit<0.85 n>=5", lambda d: PROP(d) & P88(d) & d["player_prior_n"].ge(5) & d["player_prior_hit"].lt(0.85)),
    ]:
        pr_audit[lbl] = dict(discovery=cell(u2, cond(u2)), holdout=cell(hold, cond(hold)))
    audit["player_history_cells"] = pr_audit
except Exception as e:
    audit["player_history_cells_error"] = str(e)

(OUT / "r5_audit.json").write_text(json.dumps(audit, indent=2, default=str))
led.to_csv(OUT / "r5_variant_ledger.csv", index=False)

f = led[led.row_type == "filter"]
summary = dict(
    formal_tests=len(led), filters=len(f), contrasts=int((led.row_type == "contrast").sum()),
    duplicate_rules_vs_prior=dups,
    bh_pass_ids=led.loc[led.bh_pass, "variant_id"].tolist(),
    bonf05_ids=led.loc[led.bonf_pass_05, "variant_id"].tolist(),
    verdict_counts={str(k): int(v) for k, v in f["verdict"].value_counts().to_dict().items()},
    disc_acc_over90=int((f["disc_hit"] >= 0.90).sum()),
    disc_edge_pos=int((f["disc_edge"] > 0).sum()),
    u1_n=len(u1), u1_hit=float(u1.hit.mean()), u1_price=float(u1["__price"].mean()),
    u2_n=len(u2), u2_hit=float(u2.hit.mean()), u2_price=float(u2["__price"].mean()),
    hold_n=len(hold), hold_hit=float(hold.hit.mean()), hold_price=float(hold["__price"].mean()),
    combined_with_r3_r4=combined,
)
(OUT / "r5_summary.json").write_text(json.dumps(summary, indent=2))
print(json.dumps(summary, indent=2))
cols = ["variant_id", "universe", "kind", "rule", "disc_n", "disc_hit", "disc_price", "disc_edge",
        "p_primary", "bh_q", "fold_stability", "holdout_n", "holdout_hit", "holdout_price", "verdict"]
print("\nBH-passing filters:")
print(f[f.bh_pass][cols].to_string(index=False))
print("\nTop 15 discovery accuracy filters (n>=30):")
print(f[f.disc_n >= 30].sort_values("disc_hit", ascending=False)[cols].head(15).to_string(index=False))
print("\nAudit R4 confirmed:")
print(json.dumps(audit, indent=2, default=str)[:5000])
