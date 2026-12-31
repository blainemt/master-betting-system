import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

INP0 = Path(os.environ.get("AGENT37_INPUT_DIR", str(Path(__file__).resolve().parent / "inputs")))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(Path(__file__).resolve().parent / "local_out")))
OUT.mkdir(parents=True, exist_ok=True)
B = 3000
COUNTS_ONLY = "--counts-only" in sys.argv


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
    d["fam"] = d["mtype"]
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


# ---------------------------------------------------------------- NEW prequential features (R6)
def add_prequel(disc, hld):
    """Prequential (strictly-earlier-date) same-family player hit history, days since last prop leg,
    and line relative to the player's own prior median line for that family.
    Holdout features use discovery rows only (no holdout leakage)."""
    disc, hld = disc.copy(), hld.copy()
    pr = disc[disc["is_prop"] & disc["player"].notna()].copy()

    # --- same-family player history (prequential for discovery; discovery totals for holdout)
    daily = pr.groupby(["player", "fam", "date"], as_index=False).agg(dn=("hit", "size"), dh=("hit", "sum"))
    daily = daily.sort_values(["player", "fam", "date"])
    g = daily.groupby(["player", "fam"], sort=False)
    daily["cum_n"] = g["dn"].cumsum()
    daily["cum_h"] = g["dh"].cumsum()
    daily["fam_prior_n"] = daily["cum_n"] - daily["dn"]
    daily["fam_prior_hit"] = np.where(
        daily["fam_prior_n"] > 0, (daily["cum_h"] - daily["dh"]) / daily["fam_prior_n"].replace(0, np.nan), np.nan
    )
    k1 = daily.set_index(["player", "fam", "date"])[["fam_prior_n", "fam_prior_hit"]]
    disc = disc.join(k1, on=["player", "fam", "date"])
    tot = pr.groupby(["player", "fam"]).agg(tn=("hit", "size"), th=("hit", "sum"))
    hld = hld.join(tot, on=["player", "fam"])
    hld["fam_prior_n"] = hld["tn"]
    hld["fam_prior_hit"] = np.where(hld["tn"] > 0, hld["th"] / hld["tn"], np.nan)
    hld = hld.drop(columns=["tn", "th"])

    # --- days since player's last prop leg (any family)
    dd = pr.groupby(["player", "date"], as_index=False).size().rename(columns={"size": "dn"})
    dd = dd.sort_values(["player", "date"])
    dd["prev_date"] = dd.groupby("player")["date"].shift(1)
    dd["gap_days"] = (pd.to_datetime(dd["date"]) - pd.to_datetime(dd["prev_date"])).dt.days
    k2 = dd.set_index(["player", "date"])["gap_days"]
    disc = disc.join(k2, on=["player", "date"])
    last_disc = dd.groupby("player")["date"].max().rename("last_disc_date")
    hld = hld.join(last_disc, on="player")
    hld["gap_days"] = (pd.to_datetime(hld["date"]) - pd.to_datetime(hld["last_disc_date"])).dt.days
    hld = hld.drop(columns=["last_disc_date"])

    # --- player's prior median line for that family (expanding, strictly earlier dates)
    tiles = pr.groupby(["player", "fam", "date"], as_index=False)["line"].median()
    tiles = tiles.sort_values(["player", "fam", "date"])
    recs = []
    for (pl, fm), grp in tiles.groupby(["player", "fam"], sort=False):
        vals = grp["line"].values
        dts = grp["date"].values
        for i, (dte, _lval) in enumerate(zip(dts, vals)):
            recs.append((pl, fm, dte, float(np.median(vals[:i])) if i > 0 else np.nan))
    med = pd.DataFrame(recs, columns=["player", "fam", "date", "prior_med_line"])
    disc = disc.join(med.set_index(["player", "fam", "date"])["prior_med_line"], on=["player", "fam", "date"])
    med_all = pr.groupby(["player", "fam"])["line"].median().rename("prior_med_line_all")
    hld = hld.join(med_all, on=["player", "fam"])
    hld["prior_med_line"] = hld["prior_med_line_all"]
    hld = hld.drop(columns=["prior_med_line_all"])

    for d in (disc, hld):
        d["line_vs_med"] = d["line"] - d["prior_med_line"]
    return disc, hld


u2, hold = add_prequel(u2, hold)

# ---------------------------------------------------------------- U1 new features
u1["prop_line"] = np.nan
prop_mask_u1 = u1["stat_family"].isin(["PTS", "REB", "AST", "3PM"])
u1.loc[prop_mask_u1, "prop_line"] = (
    u1.loc[prop_mask_u1, "kalshi_ticker"].str.extract(r"-(\d+(?:\.\d+)?)$")[0].astype(float).values
)
u1["line_depth"] = np.nan
pp = u1[prop_mask_u1 & u1["player"].notna()]
u1.loc[pp.index, "line_depth"] = (
    pp.groupby(["date", "game", "player", "stat_family"])["prop_line"].transform("nunique").values
)
u1["player_lines"] = np.nan
u1.loc[pp.index, "player_lines"] = (
    pp.groupby(["date", "game", "player"])["kalshi_ticker"].transform("nunique").values
)
u1["game_quotes"] = u1.groupby(["date", "game"])["kalshi_ticker"].transform("nunique")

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


# ---------------------------------------------------------------- predicates
qmin = u1["quote_minutes_before_start"]
U1P88 = lambda d: d["ask_r"].ge(0.88 - 1e-9)
PROPU1 = lambda d: d["stat_family"].isin(["PTS", "REB", "AST", "3PM"])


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


POCKET88 = lambda d: REB(d) & P88(d)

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


# --- Block A: rebound pocket NEW cuts (role / stability / line / protection / combos)
reb_new = [
    ("prop_reb price>=0.88 & start_rate_l10=1.0 (ACC)", lambda d: POCKET88(d) & d["base_start_rate_l10"].eq(1.0)),
    ("prop_reb price>=0.88 & base_l10_min>=30 (ACC)", lambda d: POCKET88(d) & d["base_l10_min"].ge(30)),
    ("prop_reb price>=0.88 & base_l5_min>=30 (ACC)", lambda d: POCKET88(d) & d["base_l5_min"].ge(30)),
    ("prop_reb price>=0.88 & base_n>=10 (ACC)", lambda d: POCKET88(d) & d["base_n"].ge(10)),
    ("prop_reb price>=0.88 & base_dnp_l5=0 (ACC)", lambda d: POCKET88(d) & d["base_dnp_l5"].eq(0)),
    ("prop_reb price>=0.88 & proj_min nonnull (ACC)", lambda d: POCKET88(d) & d["proj_min_logged"].notna()),
    ("prop_reb price>=0.88 & proj_min>=24 (ACC)", lambda d: POCKET88(d) & d["proj_min_logged"].ge(24)),
    ("prop_reb price>=0.88 & abs(l5-l10)<=2.0 (ACC)", lambda d: POCKET88(d) & l5l10(d).le(2.0)),
    ("prop_reb price>=0.88 & abs(l5-l10)<=1.0 (ACC)", lambda d: POCKET88(d) & l5l10(d).le(1.0)),
    ("prop_reb price>=0.88 & abs(l5-l10)<=1.5 & start>=0.9 (ACC)",
     lambda d: POCKET88(d) & l5l10(d).le(1.5) & d["base_start_rate_l10"].ge(0.9)),
    ("prop_reb price>=0.88 & line<=4 (ACC)", lambda d: POCKET88(d) & d["line"].le(4)),
    ("prop_reb price>=0.88 & line 4-8 (ACC)", lambda d: POCKET88(d) & d["line"].ge(4) & d["line"].le(8)),
    ("prop_reb price>=0.88 & protected (ACC)", lambda d: POCKET88(d) & d["prot"].eq(True)),
    ("prop_reb price>=0.88 & protected & side=yes (ACC)",
     lambda d: POCKET88(d) & d["prot"].eq(True) & d["side"].eq("yes")),
    ("prop_reb price>=0.88 & start>=0.9 & n_tickets>=2 (ACC)",
     lambda d: POCKET88(d) & d["base_start_rate_l10"].ge(0.9) & d["n_tickets"].ge(2)),
    ("prop_reb price>=0.88 & start>=0.9 & base_l10>=28 (ACC)",
     lambda d: POCKET88(d) & d["base_start_rate_l10"].ge(0.9) & d["base_l10_min"].ge(28)),
    ("prop_reb price>=0.88 & start>=0.9 & abs_spread>=10 (ACC)",
     lambda d: POCKET88(d) & d["base_start_rate_l10"].ge(0.9) & d["abs_spread"].ge(10)),
    ("prop_reb price>=0.88 & line>prior_med_line (ACC)", lambda d: POCKET88(d) & d["line_vs_med"].gt(0)),
    ("prop_reb price>=0.88 & line<=prior_med_line (ACC)", lambda d: POCKET88(d) & d["line_vs_med"].le(0)),
    ("prop_reb price 0.90-0.95 & start>=0.9 (ACC)",
     lambda d: REB(d) & incl(d, 0.90, 0.95) & d["base_start_rate_l10"].ge(0.9)),
]
for rule, fn in reb_new:
    add_u2(rule, fn)

# --- Block B: early/late lines (lead_h), live, period
tl_new = [
    ("all props price>=0.88 & lead_h 6-12 (ACC)",
     lambda d: PROP(d) & P88(d) & d["lead_h"].gt(6) & d["lead_h"].le(12)),
    ("all props price>=0.88 & lead_h 12-24 (ACC)",
     lambda d: PROP(d) & P88(d) & d["lead_h"].gt(12) & d["lead_h"].le(24)),
    ("all props price 0.80-0.95 & lead_h 12-24 (ACC)",
     lambda d: PROP(d) & d["lead_h"].gt(12) & d["lead_h"].le(24)),
    ("all props price>=0.88 & lead_h<0 (ACC)", lambda d: PROP(d) & P88(d) & d["lead_h"].lt(0)),
    ("prop_reb price>=0.88 & lead_h 6-12 (ACC)",
     lambda d: POCKET88(d) & d["lead_h"].gt(6) & d["lead_h"].le(12)),
    ("prop_reb price>=0.88 & lead_h 12-24 (ACC)",
     lambda d: POCKET88(d) & d["lead_h"].gt(12) & d["lead_h"].le(24)),
    ("prop_reb price>=0.88 & lead_h 2-6 (ACC)",
     lambda d: POCKET88(d) & d["lead_h"].gt(2) & d["lead_h"].le(6)),
    ("prop_reb price>=0.88 & lead_h>6 (ACC)", lambda d: POCKET88(d) & d["lead_h"].gt(6)),
    ("all legs price>=0.88 & live=True (ACC)", lambda d: P88(d) & d["live"].eq(True)),
    ("spread+total+team_total price>=0.88 & live=True (ACC)",
     lambda d: d["mtype"].isin(["spread", "total", "team_total"]) & P88(d) & d["live"].eq(True)),
    ("period=period all legs 0.80-0.95 (ACC)", lambda d: d["period"].eq("period")),
]
for rule, fn in tl_new:
    add_u2(rule, fn)

# --- Block C: prequential same-family history, gap days, line vs player median
prequel = [
    ("all props price>=0.88 & fam_prior_n>=3 (ACC)", lambda d: PROP(d) & P88(d) & d["fam_prior_n"].ge(3)),
    ("all props price>=0.88 & fam_prior_n>=5 (ACC)", lambda d: PROP(d) & P88(d) & d["fam_prior_n"].ge(5)),
    ("all props price>=0.88 & fam_prior_hit>=0.90 (n>=3) (ACC)",
     lambda d: PROP(d) & P88(d) & d["fam_prior_n"].ge(3) & d["fam_prior_hit"].ge(0.90)),
    ("all props price>=0.88 & fam_prior_hit>=0.90 (n>=5) (ACC)",
     lambda d: PROP(d) & P88(d) & d["fam_prior_n"].ge(5) & d["fam_prior_hit"].ge(0.90)),
    ("all props price>=0.88 & gap_days 3-7 (ACC)",
     lambda d: PROP(d) & P88(d) & d["gap_days"].ge(3) & d["gap_days"].le(7)),
    ("all props price>=0.88 & gap_days>=8 (ACC)", lambda d: PROP(d) & P88(d) & d["gap_days"].ge(8)),
    ("all props price>=0.88 & line<=prior_med_line (ACC)",
     lambda d: PROP(d) & P88(d) & d["line_vs_med"].le(0)),
    ("all props price>=0.88 & line>prior_med_line (ACC)",
     lambda d: PROP(d) & P88(d) & d["line_vs_med"].gt(0)),
]
for rule, fn in prequel:
    add_u2(rule, fn)

# --- Block D: all-props new thresholds & protection cells
props_new2 = [
    ("all props price 0.90-0.95 (ACC)", lambda d: PROP(d) & incl(d, 0.90, 0.95)),
    ("all props price 0.91-0.95 (ACC)", lambda d: PROP(d) & incl(d, 0.91, 0.95)),
    ("all props price 0.90-0.95 & protected (ACC)",
     lambda d: PROP(d) & incl(d, 0.90, 0.95) & d["prot"].eq(True)),
    ("all props price 0.90-0.95 & unprotected (ACC)",
     lambda d: PROP(d) & incl(d, 0.90, 0.95) & d["prot"].eq(False)),
    ("all props price>=0.88 & unprotected (ACC)", lambda d: PROP(d) & P88(d) & d["prot"].eq(False)),
    ("all props price>=0.88 & start_rate_l10=1.0 (ACC)",
     lambda d: PROP(d) & P88(d) & d["base_start_rate_l10"].eq(1.0)),
    ("all props price>=0.88 & base_n>=10 (ACC)", lambda d: PROP(d) & P88(d) & d["base_n"].ge(10)),
    ("all props price>=0.88 & base_l10_min>=30 (ACC)", lambda d: PROP(d) & P88(d) & d["base_l10_min"].ge(30)),
    ("all props price>=0.88 & base_l5_min>=30 (ACC)", lambda d: PROP(d) & P88(d) & d["base_l5_min"].ge(30)),
    ("all props price>=0.88 & proj_min>=24 (ACC)", lambda d: PROP(d) & P88(d) & d["proj_min_logged"].ge(24)),
    ("all props price>=0.88 & protected & start_rate>=0.9 (ACC)",
     lambda d: PROP(d) & P88(d) & d["prot"].eq(True) & d["base_start_rate_l10"].ge(0.9)),
    ("prop_pts price 0.90-0.95 (ACC)", lambda d: d["mtype"].eq("prop_pts") & incl(d, 0.90, 0.95)),
    ("obscure props price 0.90-0.95 (ACC)",
     lambda d: d["mtype"].isin(["prop_pra", "prop_stl", "prop_blk", "prop_2d", "prop_stock", "prop_3d"])
     & incl(d, 0.90, 0.95)),
    ("total+team_total price 0.90-0.95 (ACC)",
     lambda d: d["mtype"].isin(["total", "team_total"]) & incl(d, 0.90, 0.95)),
]
for rule, fn in props_new2:
    add_u2(rule, fn)

# --- Block E: U2 EDGE variants of selected new cuts
edge_new = [
    ("prop_reb price>=0.88 & start_rate_l10=1.0 (EDGE)", lambda d: POCKET88(d) & d["base_start_rate_l10"].eq(1.0)),
    ("prop_reb price>=0.88 & base_l10_min>=30 (EDGE)", lambda d: POCKET88(d) & d["base_l10_min"].ge(30)),
    ("prop_reb price>=0.88 & base_n>=10 (EDGE)", lambda d: POCKET88(d) & d["base_n"].ge(10)),
    ("prop_reb price>=0.88 & line<=4 (EDGE)", lambda d: POCKET88(d) & d["line"].le(4)),
    ("prop_reb price>=0.88 & abs(l5-l10)<=2.0 (EDGE)", lambda d: POCKET88(d) & l5l10(d).le(2.0)),
    ("all props price>=0.88 & line>prior_med_line (EDGE)", lambda d: PROP(d) & P88(d) & d["line_vs_med"].gt(0)),
    ("all props price>=0.88 & gap_days 3-7 (EDGE)",
     lambda d: PROP(d) & P88(d) & d["gap_days"].ge(3) & d["gap_days"].le(7)),
    ("prop_reb price>=0.88 & line<=prior_med_line (EDGE)", lambda d: POCKET88(d) & d["line_vs_med"].le(0)),
]
for rule, fn in edge_new:
    add_u2(rule, fn, kind="EDGE")

# --- Block F: U1 new liquidity / depth / quote-time cuts
u1_new = [
    ("U1 line_depth=1 & props & ask>=0.88 (ACC)", lambda d: PROPU1(d) & U1P88(d) & d["line_depth"].eq(1)),
    ("U1 line_depth=2 & props & ask>=0.88 (ACC)", lambda d: PROPU1(d) & U1P88(d) & d["line_depth"].eq(2)),
    ("U1 player_lines>=8 & ask>=0.88 (ACC)", lambda d: U1P88(d) & d["player_lines"].ge(8)),
    ("U1 player_lines<=3 & ask>=0.88 (ACC)", lambda d: U1P88(d) & d["player_lines"].le(3)),
    ("U1 game_quotes<=15 & ask>=0.88 (ACC)", lambda d: U1P88(d) & d["game_quotes"].le(15)),
    ("U1 game_quotes<=20 & ask>=0.88 (ACC)", lambda d: U1P88(d) & d["game_quotes"].le(20)),
    ("U1 game_quotes>=80 & ask>=0.88 (ACC)", lambda d: U1P88(d) & d["game_quotes"].ge(80)),
    ("U1 bid>=0.90 & ask 0.90-0.93 (ACC)",
     lambda d: d["ask_r"].ge(0.90 - 1e-9) & d["ask_r"].le(0.93 + 1e-9) & d["bid_r"].ge(0.90)),
    ("U1 tight quote<=1c & ask 0.90-0.93 (ACC)",
     lambda d: d["ask_r"].ge(0.90 - 1e-9) & d["ask_r"].le(0.93 + 1e-9) & d["spread_cents"].le(0.0101)),
    ("U1 bid 0.80-0.86 & ask>=0.88 (ACC)",
     lambda d: U1P88(d) & d["bid_r"].ge(0.80) & d["bid_r"].le(0.86)),
    ("U1 Total quote 30-120m & ask>=0.88 (ACC)",
     lambda d: d["stat_family"].eq("Total") & U1P88(d) & qmin.gt(30) & qmin.le(120)),
    ("U1 Spread quote 30-120m & ask>=0.88 (ACC)",
     lambda d: d["stat_family"].eq("Spread") & U1P88(d) & qmin.gt(30) & qmin.le(120)),
    ("U1 Total quote 240-360m & ask>=0.88 (ACC)",
     lambda d: d["stat_family"].eq("Total") & U1P88(d) & qmin.gt(240) & qmin.le(360)),
    ("U1 Spread quote 240-360m & ask>=0.88 (ACC)",
     lambda d: d["stat_family"].eq("Spread") & U1P88(d) & qmin.gt(240) & qmin.le(360)),
    ("U1 Total quote<=30m & ask>=0.88 (ACC)",
     lambda d: d["stat_family"].eq("Total") & U1P88(d) & qmin.le(30)),
    ("U1 Spread quote<=30m & ask>=0.88 (ACC)",
     lambda d: d["stat_family"].eq("Spread") & U1P88(d) & qmin.le(30)),
    ("U1 game_quotes<=15 & ask 0.90-0.95 (ACC)",
     lambda d: d["ask_r"].ge(0.90 - 1e-9) & d["ask_r"].le(0.95 + 1e-9) & d["game_quotes"].le(15)),
    ("U1 line_depth=1 & ask 0.90-0.93 (ACC)",
     lambda d: d["ask_r"].ge(0.90 - 1e-9) & d["ask_r"].le(0.93 + 1e-9) & d["line_depth"].eq(1)),
    ("U1 bid>=0.90 & props & ask>=0.88 (ACC)",
     lambda d: PROPU1(d) & U1P88(d) & d["bid_r"].ge(0.90)),
]
for rule, fn in u1_new:
    add_u1(rule, fn, hold_note="U1 has no holdout quotes (file ends 2026-12-26); no U2 proxy for bid/mid/quote-time/depth")

# ---------------------------------------------------------------- contrasts
contrasts = [
    ("R6-C1", "U2", "all props lead_h 12-24 minus 0.5-2 hit (band 0.80-0.95)",
     lambda d: PROP(d) & d["lead_h"].gt(12) & d["lead_h"].le(24),
     lambda d: PROP(d) & d["lead_h"].gt(0.5) & d["lead_h"].le(2), "hit"),
    ("R6-C2", "U2", "all props lead_h 12-24 minus 6-12 hit (band 0.80-0.95)",
     lambda d: PROP(d) & d["lead_h"].gt(12) & d["lead_h"].le(24),
     lambda d: PROP(d) & d["lead_h"].gt(6) & d["lead_h"].le(12), "hit"),
    ("R6-C3", "U2", "prop_reb price>=0.88 start_rate=1.0 minus <1.0 edge",
     lambda d: POCKET88(d) & d["base_start_rate_l10"].eq(1.0),
     lambda d: POCKET88(d) & d["base_start_rate_l10"].lt(1.0), "edge"),
    ("R6-C4", "U2", "prop_reb price>=0.88 base_l10>=30 minus <28 edge",
     lambda d: POCKET88(d) & d["base_l10_min"].ge(30),
     lambda d: POCKET88(d) & d["base_l10_min"].lt(28), "edge"),
    ("R6-C5", "U2", "prop_reb price>=0.88 base_n>=10 minus <10 edge",
     lambda d: POCKET88(d) & d["base_n"].ge(10),
     lambda d: POCKET88(d) & d["base_n"].lt(10), "edge"),
    ("R6-C6", "U2", "prop_reb price>=0.88 line<=4 minus line>=8 hit",
     lambda d: POCKET88(d) & d["line"].le(4),
     lambda d: POCKET88(d) & d["line"].ge(8), "hit"),
    ("R6-C7", "U2", "all props price>=0.88 line>prior_med minus <=prior_med edge",
     lambda d: PROP(d) & P88(d) & d["line_vs_med"].gt(0),
     lambda d: PROP(d) & P88(d) & d["line_vs_med"].le(0), "edge"),
    ("R6-C8", "U2", "all props price>=0.88 gap_days 3-7 minus <=2 edge",
     lambda d: PROP(d) & P88(d) & d["gap_days"].ge(3) & d["gap_days"].le(7),
     lambda d: PROP(d) & P88(d) & d["gap_days"].le(2), "edge"),
    ("R6-C9", "U2", "all props price 0.90-0.95 protected minus unprotected hit",
     lambda d: PROP(d) & incl(d, 0.90, 0.95) & d["prot"].eq(True),
     lambda d: PROP(d) & incl(d, 0.90, 0.95) & d["prot"].eq(False), "hit"),
    ("R6-C10", "U1", "line_depth=1 minus >=2 edge at ask>=0.88",
     lambda d: U1P88(d) & d["line_depth"].eq(1),
     lambda d: U1P88(d) & d["line_depth"].ge(2), "edge"),
    ("R6-C11", "U1", "game_quotes<=15 minus >15 edge at ask>=0.88",
     lambda d: U1P88(d) & d["game_quotes"].le(15),
     lambda d: U1P88(d) & d["game_quotes"].gt(15), "edge"),
    ("R6-C12", "U2", "all props price>=0.88 fam_prior_hit>=0.90 (n>=5) minus <0.85 (n>=5) edge",
     lambda d: PROP(d) & P88(d) & d["fam_prior_n"].ge(5) & d["fam_prior_hit"].ge(0.90),
     lambda d: PROP(d) & P88(d) & d["fam_prior_n"].ge(5) & d["fam_prior_hit"].lt(0.85), "edge"),
]

# ---------------------------------------------------------------- dedup check vs prior ledgers
prior_rules = set()
for fn in ["r3_variant_ledger.csv", "r4_variant_ledger.csv", "r5_variant_ledger.csv"]:
    try:
        prior_rules |= set(pd.read_csv(find_input(fn))["rule"].astype(str))
    except Exception:
        pass
new_rules = [v["rule"] for v in variants] + [c[2] for c in contrasts]
dups = sorted(set(x for x in new_rules if x in prior_rules))

if COUNTS_ONLY:
    print(json.dumps(dict(variants=len(variants), contrasts=len(contrasts), dup_rules=dups,
                          u1_n=len(u1), u2_n=len(u2), hold_n=len(hold)), indent=2))
    for i, v in enumerate(variants, 1):
        if v["universe"] == "U1":
            n = int(v["u1_mask"].reindex(u1.index).fillna(False).sum())
            hn = "n/a"
        else:
            n = int(v["u2_mask"].reindex(u2.index).fillna(False).sum())
            hn = int(v["hold_mask"].reindex(hold.index).fillna(False).sum()) if v["hold_mask"] is not None else "n/a"
        print(f"R6-{i:03d} {v['universe']}/{v['kind']} disc_n={n} hold_n={hn} :: {v['rule']}")
    for c in contrasts:
        df = u1 if c[1] == "U1" else u2
        a = int(c[3](df).reindex(df.index).fillna(False).sum())
        b = int(c[4](df).reindex(df.index).fillna(False).sum())
        print(f"{c[0]} {c[1]} a={a} b={b} :: {c[2]}")
    sys.exit(0)

# ---------------------------------------------------------------- evaluate
rows = []
for i, v in enumerate(variants, 1):
    vid = f"R6-{i:03d}"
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
led.to_csv(OUT / "r6_variant_ledger.csv", index=False)

# combined BH with R3 + R4 + R5
combined = {}
try:
    r3 = pd.read_csv(find_input("r3_variant_ledger.csv"))
    r4 = pd.read_csv(find_input("r4_variant_ledger.csv"))
    r5 = pd.read_csv(find_input("r5_variant_ledger.csv"))
    allp = np.concatenate([r3["p_primary"].astype(float).values,
                           r4["p_primary"].astype(float).values,
                           r5["p_primary"].astype(float).values,
                           led["p_primary"].astype(float).values])
    qall = bh_qvalues(allp)
    nprev = len(r3) + len(r4) + len(r5)
    led["combined_bh_q"] = qall[nprev:]
    led["combined_bonf_p"] = np.minimum(1.0, led["p_primary"].values * len(allp))
    led["combined_bh_pass"] = led["combined_bh_q"] <= 0.10
    # R5-011 recheck in the updated combined family
    r5_11 = r5.loc[r5["variant_id"] == "R5-011"]
    r511 = {}
    if len(r5_11):
        idx = r5.index.get_indexer([r5_11.index[0]]) if False else None
        p511 = float(r5_11["p_primary"].iloc[0])
        # position in combined allp for R5-011
        pos = len(r3) + len(r4) + int(r5_11.index[0])
        r511 = dict(p_primary=p511, combined_bh_q_after_r6=float(qall[pos]),
                    combined_bonf_p_after_r6=float(min(1.0, p511 * len(allp))))
    combined = dict(r3_tests=len(r3), r4_tests=len(r4), r5_tests=len(r5), r6_tests=len(led),
                    total_tests=len(allp),
                    r6_combined_bh_pass=led.loc[led["combined_bh_pass"], "variant_id"].tolist(),
                    r6_combined_bonf05_pass=led.loc[led["combined_bonf_p"] <= 0.05, "variant_id"].tolist(),
                    r5_011_combined_recheck=r511)
    led.to_csv(OUT / "r6_variant_ledger.csv", index=False)
except Exception as e:
    combined = dict(error=str(e))

# ---------------------------------------------------------------- red-team audit of prior candidates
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
    "R5-010 prop_reb>=0.88 & start_rate>=0.9": lambda d: POCKET88(d) & d["base_start_rate_l10"].ge(0.9),
    "R5-013 prop_reb>=0.88 & base_l10>=28": lambda d: POCKET88(d) & d["base_l10_min"].ge(28),
    "R5-011 prop_reb>=0.88 & abs(l5-l10)<=1.5": lambda d: POCKET88(d) & l5l10(d).le(1.5),
    "R5-043 all props 0.92-0.95": lambda d: PROP(d) & incl(d, 0.92, 0.95),
    "R5-059 props>=0.88 & dnp_l5=0 & start>=0.9": lambda d: PROP(d) & P88(d) & d["base_dnp_l5"].eq(0) & d["base_start_rate_l10"].ge(0.9),
    "R5-087 prop_reb>=0.88 & unprotected (EDGE)": lambda d: POCKET88(d) & d["prot"].eq(False),
    "R5-037 total price>=0.88": lambda d: d["mtype"].eq("total") & P88(d),
}
audit = {}
for name, fn in rt_rules.items():
    dm = fn(u2)
    hm = fn(hold)
    info = dict(discovery=cell(u2, dm), holdout=cell(hold, hm))
    hs = hold[hm.reindex(hold.index).fillna(False).astype(bool)]
    if len(hs):
        info["holdout_by_date"] = {
            str(d): dict(n=int(len(g)), hits=int(g["hit"].sum()), hit=round(float(g["hit"].mean()), 4),
                         price=round(float(g["__price"].mean()), 4))
            for d, g in hs.groupby("date")
        }
        info["holdout_prot_share"] = float(hs["prot"].mean())
        info["holdout_side_yes_share"] = float(hs["side"].eq("yes").mean())
        info["holdout_by_prot_side"] = {
            f"prot={p}|side={s}": cell(hs, hs["prot"].eq(p) & hs["side"].eq(s))
            for p in [True, False] for s in ["yes", "no"]
        }
    ds = u2[dm.reindex(u2.index).fillna(False).astype(bool)]
    if len(ds):
        loo = []
        for dte, g in ds.groupby("date"):
            rest = ds[ds["date"] != dte]
            loo.append((str(dte), int(len(rest)), round(float(rest["hit"].mean()), 4)))
        info["discovery_loo_date_range"] = [min(x[2] for x in loo), max(x[2] for x in loo)]
    audit[name] = info

# early-line buckets (props, band 0.80-0.95) discovery vs holdout
lb = []
for lo, hi in [(-99, 0), (0, 0.5), (0.5, 2), (2, 6), (6, 12), (12, 24), (24, 999)]:
    for label, df in [("disc", u2), ("hold", hold)]:
        msk = PROP(df) & df["lead_h"].gt(lo) & df["lead_h"].le(hi)
        s = df[msk]
        lb.append(dict(period=label, bucket=f"{lo}-{hi}", n=int(len(s)),
                       hit=round(float(s["hit"].mean()), 4) if len(s) else None,
                       price=round(float(s["__price"].mean()), 4) if len(s) else None))
audit["lead_h_buckets_props"] = lb

# REB line composition discovery vs holdout
rlc = {}
for label, df in [("disc", u2), ("hold", hold)]:
    s = df[REB(df)]
    rlc[label] = {
        str(int(k)) if float(k).is_integer() else str(k): dict(
            n=int(len(g)), hit=round(float(g["hit"].mean()), 4), price=round(float(g["__price"].mean()), 4))
        for k, g in s.groupby(s["line"].fillna(-1))
    }
audit["reb_line_composition"] = rlc

# holdout composition summary
hc = {}
for dte, g in hold.groupby("date"):
    hc[str(dte)] = dict(
        n=int(len(g)), hits=int(g["hit"].sum()), hit=round(float(g["hit"].mean()), 4),
        price=round(float(g["__price"].mean()), 4),
        props=int(g["is_prop"].sum()), protected=int(g["prot"].sum()),
        side_yes=int(g["side"].eq("yes").sum()), reb=int(REB(g).sum()),
        games=int(g["game_key"].nunique()),
    )
audit["holdout_composition"] = hc

(OUT / "r6_audit.json").write_text(json.dumps(audit, indent=2, default=str))
led.to_csv(OUT / "r6_variant_ledger.csv", index=False)

f = led[led.row_type == "filter"]
summary = dict(
    formal_tests=len(led), filters=len(f), contrasts=int((led.row_type == "contrast").sum()),
    duplicate_rules_vs_prior=dups,
    universes=dict(
        U1=dict(n=len(u1), hit=float(u1["hit"].mean()), price=float(u1["__price"].mean()),
                dates=int(u1["date"].nunique()), games=int(u1["game_id"].nunique())),
        U2_disc=dict(n=len(u2), hit=float(u2["hit"].mean()), price=float(u2["__price"].mean()),
                     dates=int(u2["date"].nunique()), games=int(u2["game_key"].nunique())),
        U2_hold=dict(n=len(hold), hit=float(hold["hit"].mean()), price=float(hold["__price"].mean()),
                     dates=int(hold["date"].nunique()), games=int(hold["game_key"].nunique())),
    ),
    verdict_counts={str(k): int(v) for k, v in f["verdict"].value_counts().to_dict().items()},
    bh_pass_filters=int(f.loc[f["bh_pass"], "row_type"].size),
    bh_pass_q10_ids=led.loc[(led["bh_pass"]) & (led.row_type == "filter"), "variant_id"].tolist(),
    bonf05_ids=led.loc[(led["bonf_pass_05"]) & (led.row_type == "filter"), "variant_id"].tolist(),
    confirmed_ids=f.loc[f["verdict"] == "CONFIRMED", "variant_id"].tolist(),
    inconclusive_ids=f.loc[f["verdict"] == "INCONCLUSIVE", "variant_id"].tolist(),
    combined_with_r3_r4_r5=combined,
)
(OUT / "r6_summary.json").write_text(json.dumps(summary, indent=2, default=str))
print(json.dumps(summary, indent=2, default=str))
