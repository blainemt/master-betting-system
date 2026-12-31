#!/usr/bin/env python3
"""GB200-003-R2 C_frontier NBA (refill pass 2) -- shared defs.

Research only. NBA only. Read-only derived extracts. No DB opened.
Holdout rows (is_holdout == 1) must never be touched by discovery code.
"""
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest, norm

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-003-R3_work")
PRIOR_WORK = Path("/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-003-R2_work")
PASS0_WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_003_nba_c_frontier_work")
WORK.mkdir(parents=True, exist_ok=True)
RNG = np.random.default_rng(30033)
B = 2000
SEED = 30033
N_TIE_DRAWS = 25

# ------------------------- statistics helpers -------------------------
def wilson_lo(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return round((c - m) / d, 5)


def bh_q(pvals, q=0.10):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    if n == 0:
        return np.array([]), np.array([], dtype=bool)
    order = np.argsort(p)
    ranked = p[order]
    qv = np.minimum.accumulate((ranked * n / np.arange(1, n + 1))[::-1])[::-1]
    qv = np.minimum(qv, 1.0)
    qout = np.empty(n)
    qout[order] = qv
    passed = ranked <= q * np.arange(1, n + 1) / n
    k = np.max(np.where(passed)[0]) + 1 if passed.any() else 0
    out = np.zeros(n, dtype=bool)
    out[order[:k]] = True
    return qout, out


def fold_of(dt):
    if dt <= "2026-12-01":
        return "F1"
    if dt <= "2026-12-18":
        return "F2"
    return "F3"


def cluster_p_series(df, cluster, ycol):
    """One-sided cluster-robust test of mean(ycol) <= 0 where ycol is a per-date series (float ok)."""
    if len(df) == 0:
        return None
    g = df.groupby(cluster, sort=False).agg(y=(ycol, "sum"), n=(ycol, "size")).reset_index()
    y = g.y.values.astype(float)
    n = g.n.values.astype(float)
    if len(g) < 2 or n.sum() == 0:
        return None
    ratio = y.sum() / n.sum()
    resid = y - ratio * n
    var = (resid ** 2).sum() * len(g) / max(len(g) - 1, 1) / (n.sum() ** 2)
    se = math.sqrt(max(var, 1e-18))
    if se == 0:
        return 1.0 if ratio <= 0 else 0.0
    z = ratio / se
    return round(float(1 - norm.cdf(z)), 6)


def cluster_p(df, cluster, edge_col):
    """One-sided cluster-robust t-test of mean(edge) <= 0 (normal approx)."""
    if len(df) == 0:
        return None
    g = df.groupby(cluster).agg(y=(edge_col, "sum"), n=(edge_col, "size")).reset_index()
    y = g.y.values.astype(float)
    n = g.n.values.astype(float)
    if len(g) < 2 or n.sum() == 0:
        return None
    ratio = y.sum() / n.sum()
    resid = y - ratio * n
    var = (resid ** 2).sum() * len(g) / max(len(g) - 1, 1) / (n.sum() ** 2)
    se = math.sqrt(max(var, 1e-18))
    if se == 0:
        return 1.0 if ratio <= 0 else 0.0
    z = ratio / se
    return round(float(1 - norm.cdf(z)), 6)


# ------------------------- data loading -------------------------
def load_real(which="discovery"):
    """which: 'discovery' -> is_holdout==0; 'holdout' -> is_holdout==1."""
    df = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
    d = df[df.sport == "nba"].copy()
    d = d[d.is_holdout == (1 if which == "holdout" else 0)].copy()
    d = d[d.live != True].copy()  # pregame primary universe
    d["date"] = d["placed_date"].astype(str)
    d["game"] = d["game_key"].astype(str)
    d["price"] = d["price"].astype(float)
    d["hit"] = d["hit"].astype(int)
    add_ranks(d)
    return d


def load_kalshi():
    k = pd.read_csv(BASE / "inputs/kalshi_legs_85_95.csv.gz")
    d = k[k.sport == "NBA"].copy()
    d = d[d.date < "2026-12-28"].copy()  # no NBA holdout rows exist in this extract
    d["date"] = d["date"].astype(str)
    d["game"] = d["game"].astype(str)
    d["price"] = d["ask"].astype(float)
    d["hit"] = d["outcome_hit"].astype(int)
    d["price_rank"] = d["price"]
    d["mtype"] = d["stat_family"].astype(str)
    d["tie"] = d["kalshi_ticker"].astype(str)
    d["quote_early_rank"] = (-d["quote_minutes_before_start"]).astype(float)
    d["quote_late_rank"] = d["quote_minutes_before_start"].astype(float)
    return d


def add_ranks(d):
    """Attach ranking series used by ticket builders (higher = picked first)."""
    d["price_rank"] = d["price"].astype(float)
    d["mp_rank"] = d["cal_p"].fillna(d["model_p"]).fillna(d["price"]).astype(float)
    d["model_p_rank"] = d["model_p"].fillna(-1.0).astype(float)
    d["cal_p_rank"] = d["cal_p"].fillna(-1.0).astype(float)
    d["edge_model_rank"] = (d["model_p"] - d["price"]).fillna(-1.0).astype(float)
    d["edge_cal_rank"] = (d["cal_p"] - d["price"]).fillna(-1.0).astype(float)
    d["n_tickets_rank"] = d["n_tickets"].fillna(0).astype(float)
    d["lead_early_rank"] = (-d["lead_h"]).fillna(-1.0).astype(float)
    d["lead_late_rank"] = d["lead_h"].fillna(-1.0).astype(float)
    # lane-001 definitions for composite keep/avoid and keep cells
    d["mp"] = d["cal_p"].fillna(d["model_p"])
    d["gap"] = d["mp"] - d["price"]
    # NEW pass-3 rank rules (never tested in pass 0 / R2)
    d["rest_high_rank"] = d["rest_days"].fillna(-1.0).astype(float)
    d["l5_min_high_rank"] = d["base_l5_min"].fillna(-1.0).astype(float)
    d["start_rate_high_rank"] = d["base_start_rate_l10"].fillna(-1.0).astype(float)
    d["dnp_low_rank"] = (-d["base_dnp_l5"].fillna(0.0)).astype(float)
    d["spread_small_rank"] = (-d["abs_spread"].fillna(99.0)).astype(float)
    d["spread_large_rank"] = d["abs_spread"].fillna(-1.0).astype(float)
    d["home_first_rank"] = (d["home_away"] == "home").astype(float).where(d["home_away"].notna(), -1.0)
    d["opp_b2b_first_rank"] = (d["opp_b2b"] == True).astype(float).where(d["opp_b2b"].notna(), -1.0)
    d["conservative_rank"] = np.minimum(d["model_p"].fillna(-1.0), d["price"]).astype(float)
    if "market_ticker" in d.columns:
        d["tie"] = d["market_ticker"].astype(str)
    elif "kalshi_ticker" in d.columns:
        d["tie"] = d["kalshi_ticker"].astype(str)
    else:
        d["tie"] = d.index.astype(str)


# ------------------------- leg filters (new, not in pass 0) -------------------------
GAME_LINE_MTYPES = ["total", "team_total", "spread", "moneyline"]


def apply_filter(d, name):
    if name is None or name == "none":
        return d
    if name == "not_prot":
        return d[~(d.prot == True)]
    if name == "no_b2b":
        return d[~(d.b2b == True)]
    if name == "rest_ge3":
        return d[d.rest_days >= 3]
    if name == "lead_ge1":
        return d[d.lead_h >= 1.0]
    if name == "model_cov":
        return d[d.model_p.notna()]
    if name == "cal_cov":
        return d[d.cal_p.notna()]
    if name == "model_confirms":
        return d[d.model_p.notna() & (d.model_p >= d.price)]
    if name == "cal_confirms":
        return d[d.cal_p.notna() & (d.cal_p >= d.price)]
    if name == "ex_prop_pts_ast":
        return d[~d.mtype.isin(["prop_pts", "prop_ast"])]
    if name == "game_lines_only":
        return d[d.mtype.isin(GAME_LINE_MTYPES)]
    if name == "props_only":
        return d[d.mtype.astype(str).str.startswith("prop")]
    if name == "abs_spread_le7":
        return d[d.abs_spread <= 7]
    if name == "abs_spread_ge8":
        return d[d.abs_spread >= 8]
    if name == "side_yes":
        return d[d.side == "yes"]
    if name == "side_no":
        return d[d.side == "no"]
    if name == "period_full":
        return d[d.period == "full"]
    if name == "n_tickets_le1":
        return d[d.n_tickets <= 1]
    if name == "n_tickets_ge2":
        return d[d.n_tickets >= 2]
    if name == "start_rate_ge08":
        return d[d.base_start_rate_l10 >= 0.8]
    if name == "l5_min_ge24":
        return d[d.base_l5_min >= 24]
    if name == "not_prot&model_cov":
        return d[(~(d.prot == True)) & d.model_p.notna()]
    if name == "not_prot&ex_prop_pts_ast":
        return d[(~(d.prot == True)) & (~d.mtype.isin(["prop_pts", "prop_ast"]))]
    # ---------------- NEW pass-3 filters (never tested in pass 0 / R2) ----------------
    if name == "opp_b2b_true":
        return d[d.opp_b2b == True]
    if name == "rest_eq2":
        return d[d.rest_days == 2]
    if name == "dnp0":
        return d[d.base_dnp_l5 == 0]
    if name == "dnp_ge1":
        return d[d.base_dnp_l5 >= 1]
    if name == "start_rate_ge09":
        return d[d.base_start_rate_l10 >= 0.9]
    if name == "spread_le5":
        return d[d.abs_spread <= 5]
    if name == "spread_ge10":
        return d[d.abs_spread >= 10]
    if name == "home_only":
        return d[d.home_away == "home"]
    if name == "away_only":
        return d[d.home_away == "away"]
    if name == "ex_prop_pts":
        return d[d.mtype != "prop_pts"]
    if name == "ex_prop_ast":
        return d[d.mtype != "prop_ast"]
    if name == "no_spread":
        return d[d.mtype != "spread"]
    if name == "composite_avoid_kept":
        mp = d["mp"]
        sr = d["base_start_rate_l10"]
        avoid = ((d.prot == True) |
                 ((sr > 0.001) & (sr < 0.5)) |
                 (d.live == True) |
                 (mp < 0.80) |
                 d.mtype.isin(["prop_pts", "prop_ast"]) |
                 (d.price < 0.85) |
                 ((mp >= 0.90) & (mp < 0.95)) |
                 (d.mtype == "spread"))
        return d[~avoid]
    if name == "lane001_keep1":
        return d[(d.price >= 0.92) & (d.price < 0.95) & (d.mp >= 0.80) & (d.mp < 0.85)]
    if name == "lane001_keep2":
        return d[(d.price >= 0.89) & (d.price < 0.92) & (d.gap >= 0.02) & (d.gap < 0.05)]
    raise ValueError(f"unknown filter {name}")


FILTER_NAMES = [
    "not_prot", "no_b2b", "rest_ge3", "lead_ge1", "model_cov", "cal_cov",
    "model_confirms", "cal_confirms", "ex_prop_pts_ast", "game_lines_only",
    "props_only", "abs_spread_le7", "abs_spread_ge8", "side_yes", "side_no",
    "period_full", "n_tickets_le1", "n_tickets_ge2", "start_rate_ge08",
    "l5_min_ge24", "not_prot&model_cov", "not_prot&ex_prop_pts_ast",
]

NEW_FILTER_NAMES = [
    "opp_b2b_true", "rest_eq2", "dnp0", "dnp_ge1", "start_rate_ge09",
    "spread_le5", "spread_ge10", "home_only", "away_only", "ex_prop_pts",
    "ex_prop_ast", "no_spread", "composite_avoid_kept", "lane001_keep1",
    "lane001_keep2",
]


def apply_filter_kalshi(d, name):
    if name is None or name == "none":
        return d
    if name == "props_only":
        return d[d.leg_type.astype(str).str.startswith("player")]
    if name == "game_only":
        return d[d.leg_type.astype(str).str.startswith("game")]
    if name == "side_yes":
        return d[d.side == "yes"]
    if name == "side_no":
        return d[d.side == "no"]
    if name == "fresh_le30":
        return d[d.quote_minutes_before_start <= 30]
    if name == "fresh_gt60":
        return d[d.quote_minutes_before_start > 60]
    raise ValueError(f"unknown kalshi filter {name}")


KALSHI_NEW_FILTERS = ["props_only", "game_only", "side_yes", "side_no",
                      "fresh_le30", "fresh_gt60"]

# ------------------------- ticket construction -------------------------
def _sorted_group(g, rank_col, price_col, tie_col):
    return g.assign(_rk=g[rank_col].astype(float),
                    _px=g[price_col].astype(float),
                    _tie=g[tie_col].astype(str)) \
            .sort_values(["_rk", "_px", "_tie"], ascending=[False, False, True], kind="mergesort")


def select_legs(g, k=None, rank_col="price_rank", game_col="game", price_col="price",
                hit_col="hit", tie_col="tie", policy="floor_topk", max_per_game=1,
                per_player=False, per_mtype=False, target=None):
    """Return selected legs DataFrame for one slate group (already filtered to pool)."""
    if len(g) == 0:
        return g
    s = _sorted_group(g, rank_col, price_col, tie_col)
    if per_player:
        pkey = g.loc[s.index, "player"].astype("object").where(g.loc[s.index, "player"].notna(), g.loc[s.index, tie_col])
        s = s[~pd.Series(pkey.values, index=s.index).duplicated()]
    elif per_mtype:
        keep = []
        seen_g, seen_m = set(), set()
        for idx, row in s.iterrows():
            gm, mt = row[game_col], row["mtype"]
            if gm in seen_g or mt in seen_m:
                continue
            seen_g.add(gm)
            seen_m.add(mt)
            keep.append(idx)
        s = s.loc[keep]
    else:
        if max_per_game == 1:
            s = s.drop_duplicates(game_col)
        else:
            s = s[s.groupby(game_col).cumcount() < max_per_game]
    if policy == "all_eligible":
        return s
    if policy == "payout_target":
        # greedy: add legs until implied product <= 1/target or pool exhausted
        sel = []
        prodp = 1.0
        for idx, row in s.iterrows():
            sel.append(idx)
            prodp *= float(min(max(row[price_col], 0.01), 0.999))
            if prodp <= (1.0 / float(target)):
                break
        return s.loc[sel]
    # fixed k (floor_topk, band_topk, alt_*)
    k = int(k)
    if len(s) < k:
        return s.iloc[0:0]
    return s.head(k)


def _agg_groups(t, date_col, price_col, hit_col):
    if len(t) == 0:
        return pd.DataFrame(columns=["date", "allhit", "prodp", "k_used", "leghit", "legprice"])
    g = t.groupby(date_col, sort=False)
    out = pd.DataFrame({
        "allhit": g[hit_col].min().astype(int),
        "prodp": g[price_col].apply(lambda x: float(np.prod(np.clip(x.values, 0.01, 0.999)))),
        "k_used": g[price_col].size().astype(int),
        "leghit": g[hit_col].mean(),
        "legprice": g[price_col].mean(),
    }).reset_index().rename(columns={date_col: "date"})
    out["prodp"] = out["prodp"].astype(float)
    return out[["date", "allhit", "prodp", "k_used", "leghit", "legprice"]]


def build_tickets(pool, rank_col="price_rank", k=None, date_col="date", game_col="game",
                  price_col="price", hit_col="hit", tie_col="tie", policy="floor_topk",
                  max_per_game=1, per_player=False, per_mtype=False, target=None):
    """One ticket per slate date (vectorized). Returns date, allhit, prodp, k_used, leghit, legprice."""
    if len(pool) == 0:
        return pd.DataFrame(columns=["date", "allhit", "prodp", "k_used", "leghit", "legprice"])
    s = pool.assign(_rk=pool[rank_col].astype(float),
                    _px=pool[price_col].astype(float),
                    _tie=pool[tie_col].astype(str))
    s = s.sort_values([date_col, "_rk", "_px", "_tie"],
                      ascending=[True, False, False, True], kind="mergesort")
    if per_player:
        pkey = s["player"].astype("object").where(s["player"].notna(), s["_tie"])
        s = s[~pkey.duplicated()]
    elif per_mtype:
        keep = []
        seen_g, seen_m = set(), set()
        for idx, row in s.iterrows():
            gm, mt, dt = row[game_col], row["mtype"], row[date_col]
            mkey = (dt, mt)
            gkey = (dt, gm)
            if gkey in seen_g or mkey in seen_m:
                continue
            seen_g.add(gkey)
            seen_m.add(mkey)
            keep.append(idx)
        s = s.loc[keep]
    else:
        if max_per_game == 1:
            s = s.drop_duplicates([date_col, game_col], keep="first")
        else:
            s = s[s.groupby([date_col, game_col]).cumcount() < max_per_game]
    if policy == "all_eligible":
        return _agg_groups(s, date_col, price_col, hit_col)
    if policy == "payout_target":
        rows = []
        tgt_inv = 1.0 / float(target)
        for date, g in s.groupby(date_col, sort=False):
            px = np.clip(g[price_col].values.astype(float), 0.01, 0.999)
            prodp = 1.0
            nuse = 0
            for p in px:
                prodp *= p
                nuse += 1
                if prodp <= tgt_inv:
                    break
            sub = g.iloc[:nuse]
            rows.append({"date": date, "allhit": int(sub[hit_col].min()), "prodp": prodp,
                         "k_used": nuse, "leghit": float(sub[hit_col].mean()),
                         "legprice": float(sub[price_col].mean())})
        if not rows:
            return pd.DataFrame(columns=["date", "allhit", "prodp", "k_used", "leghit", "legprice"])
        return pd.DataFrame(rows)
    # fixed k: keep only dates with enough distinct legs, take first k per date
    kk = int(k)
    cnt = s.groupby(date_col, sort=False)[price_col].size()
    ok_dates = cnt[cnt >= kk].index
    if len(ok_dates) == 0:
        return pd.DataFrame(columns=["date", "allhit", "prodp", "k_used", "leghit", "legprice"])
    s = s[s[date_col].isin(ok_dates)]
    t = s.groupby(date_col, sort=False).head(kk)
    return _agg_groups(t, date_col, price_col, hit_col)


# ------------------------- variant spec helpers -------------------------
def pool_for_real(d, floor=None, band=None, filter_name=None):
    x = apply_filter(d, filter_name)
    if floor is not None:
        x = x[x.price >= float(floor)]
    if band is not None:
        lo, hi = band
        x = x[(x.price >= float(lo)) & (x.price < float(hi))]
    return x


def pool_for_kalshi(d, floor=None, band=None):
    x = d
    if floor is not None:
        x = x[x.price >= float(floor)]
    if band is not None:
        lo, hi = band
        x = x[(x.price >= float(lo)) & (x.price < float(hi))]
    return x


def band_str(lo, hi):
    return f"[{lo:.2f},{hi:.2f})"


def variant_key(meta):
    """Canonical key for dedup across passes."""
    return (
        str(meta.get("source")),
        str(meta.get("policy")),
        str(meta.get("rank")),
        None if meta.get("floor") is None else round(float(meta["floor"]), 4),
        None if meta.get("band") is None else str(meta.get("band")),
        None if meta.get("k") is None else int(meta["k"]),
        "" if meta.get("filter") in (None, "none") else str(meta.get("filter")),
        "" if meta.get("target") is None else str(meta.get("target")),
        "" if meta.get("alt") in (None, "") else str(meta.get("alt")),
    )


def eval_tickets(a, meta):
    n = len(a)
    hits = int(a.allhit.sum()) if n else 0
    p0 = hits / n if n else float("nan")
    implied = float(a.prodp.mean()) if n else float("nan")
    payout = (1.0 / a.prodp) if n else pd.Series(dtype=float)
    edge = p0 - implied if n else float("nan")
    if n:
        p_binom = float(binomtest(hits, n, min(max(implied, 1e-9), 1 - 1e-9),
                                  alternative="greater").pvalue)
        diff = a.allhit.values.astype(float) - a.prodp.values.astype(float)
        if n >= 3:
            seed_off = int(hashlib.md5(str(meta).encode()).hexdigest()[:8], 16) % 100000
            rng = np.random.default_rng(SEED + seed_off)
            idx = rng.integers(0, n, size=(B, n))
            bs = diff[idx].mean(1)
            p_boot = float((bs <= 0).mean())
        else:
            p_boot = float("nan")
    else:
        p_binom = p_boot = float("nan")
    af = a.copy()
    af["fold"] = af.date.map(fold_of)
    fold_detail = {}
    for f in ["F1", "F2", "F3"]:
        x = af[af.fold == f]
        if len(x) == 0:
            continue
        fold_detail[f] = {
            "n": int(len(x)),
            "p0": round(float(x.allhit.mean()), 4),
            "implied": round(float(x.prodp.mean()), 4),
            "edge": round(float(x.allhit.mean() - x.prodp.mean()), 4),
        }
    folds_tested = len(fold_detail)
    folds_edge_pos = sum(1 for v in fold_detail.values() if v["edge"] > 0)
    min_fold_p0 = min((v["p0"] for v in fold_detail.values()), default=None)
    row = dict(meta)
    row.update({
        "n_tickets": int(n),
        "n_dates": int(a.date.nunique()) if n else 0,
        "hits": int(hits),
        "p_zero_miss": round(p0, 5) if n else None,
        "wilson_lo": wilson_lo(hits, n) if n else None,
        "mean_implied": round(implied, 5) if n else None,
        "median_payout": round(float(payout.median()), 4) if n else None,
        "ev_per_dollar": round(float((a.allhit / a.prodp).mean() - 1), 5) if n else None,
        "edge": round(edge, 5) if n else None,
        "mean_k": round(float(a.k_used.mean()), 3) if n else None,
        "p_binom": round(p_binom, 6) if not math.isnan(p_binom) else None,
        "p_boot_date": round(p_boot, 6) if not math.isnan(p_boot) else None,
        "p_cons": (round(max(p_binom, p_boot), 6) if not (math.isnan(p_binom) or math.isnan(p_boot))
                   else (round(p_binom, 6) if not math.isnan(p_binom) else None)),
        "folds_tested": folds_tested,
        "folds_edge_pos": folds_edge_pos,
        "min_fold_p0": round(min_fold_p0, 4) if min_fold_p0 is not None else None,
        "fold_detail": fold_detail,
    })
    return row


def _prior_keys_from(file):
    keys = set()
    if not Path(file).exists():
        return keys
    L = pd.read_json(file, lines=True)
    for r in L.to_dict("records"):
        keys.add(variant_key({
            "source": r.get("source"), "policy": r.get("policy"), "rank": r.get("rank"),
            "floor": r.get("floor") if pd.notna(r.get("floor")) else None,
            "band": r.get("band") if pd.notna(r.get("band")) else None,
            "k": r.get("k") if pd.notna(r.get("k")) else None,
            "filter": r.get("filter") if pd.notna(r.get("filter")) else None,
            "target": r.get("target") if pd.notna(r.get("target")) else None,
            "alt": r.get("alt") if pd.notna(r.get("alt")) else None,
        }))
    return keys


def load_prior_all():
    """Return (prior ledger df concatenated, prior keys set, prior p-values array, pass0 rows df)"""
    p0 = pd.read_json(PASS0_WORK / "discovery_ledger.jsonl", lines=True)
    r2 = pd.read_json(PRIOR_WORK / "discovery_ledger.jsonl", lines=True)
    keys = set()
    keys |= _prior_keys_from(PASS0_WORK / "discovery_ledger.jsonl")
    keys |= _prior_keys_from(PRIOR_WORK / "discovery_ledger.jsonl")
    # pass-0 / R2 keys had no filter/target/alt on pass-0; variant_key uses those None,'' values.
    # Also register p0 keys with filter None/target None/alt None (already default above).
    L = pd.concat([p0, r2], ignore_index=True)
    return L, keys, p0


# ------------------------- NEW pass-3 construction policies -------------------------
def build_tickets_tieavg(pool, rank_col="price_rank", k=None, date_col="date", game_col="game",
                         price_col="price", hit_col="hit", policy="floor_topk",
                         max_per_game=1, per_player=False, per_mtype=False, target=None,
                         n_draws=N_TIE_DRAWS, seed=30302):
    """Tie-averaged ticket eval: repeat build_tickets over n_draws seeded random tie orders;
    return per-date averaged allhit, prodp, k_used, leghit, legprice (floats).
    """
    if len(pool) == 0 or k is None:
        return pd.DataFrame(columns=["date", "allhit", "prodp", "k_used", "leghit", "legprice"])
    rng = np.random.default_rng(seed)
    acc = {}
    for _ in range(n_draws):
        p = pool.copy()
        p["tie_rand"] = [f"{x:.12f}" for x in rng.random(len(p))]
        a = build_tickets(p, rank_col=rank_col, k=k, date_col=date_col, game_col=game_col,
                          price_col=price_col, hit_col=hit_col, tie_col="tie_rand",
                          policy=policy, max_per_game=max_per_game, per_player=per_player,
                          per_mtype=per_mtype, target=target)
        if len(a) == 0:
            continue
        for _, r in a.iterrows():
            d = r[date_col]
            if d not in acc:
                acc[d] = [0.0, 0.0, 0.0, 0.0, 0.0, 0]
            acc[d][0] += float(r["allhit"])
            acc[d][1] += float(r["prodp"])
            acc[d][2] += float(r["k_used"])
            acc[d][3] += float(r["leghit"])
            acc[d][4] += float(r["legprice"])
            acc[d][5] += 1
    if not acc:
        return pd.DataFrame(columns=["date", "allhit", "prodp", "k_used", "leghit", "legprice"])
    rows = []
    for d, v in acc.items():
        rows.append({"date": d, "allhit": v[0] / v[5], "prodp": v[1] / v[5],
                     "k_used": v[2] / v[5], "leghit": v[3] / v[5], "legprice": v[4] / v[5]})
    return pd.DataFrame(rows)[["date", "allhit", "prodp", "k_used", "leghit", "legprice"]]


def eval_tickets_tieavg(a, meta):
    """eval_tickets for tie-averaged fractional per-date allhit"""
    n = len(a)
    if n == 0:
        return eval_tickets(a, meta)
    p0 = float(a.allhit.mean())
    implied = float(a.prodp.mean())
    edge = p0 - implied
    payout = 1.0 / a.prodp
    diff = a.allhit.values.astype(float) - a.prodp.values.astype(float)
    p_boot = float("nan")
    if n >= 3:
        seed_off = int(hashlib.md5(str(meta).encode()).hexdigest()[:8], 16) % 100000
        rng = np.random.default_rng(SEED + seed_off)
        idx = rng.integers(0, n, size=(B, n))
        bs = diff[idx].mean(1)
        p_boot = float((bs <= 0).mean())
    hits_eff = int(round(p0 * n))
    p_binom = float(binomtest(hits_eff, n, min(max(implied, 1e-9), 1 - 1e-9),
                              alternative="greater").pvalue)
    af = a.copy()
    af["fold"] = af.date.map(fold_of)
    fold_detail = {}
    for f in ["F1", "F2", "F3"]:
        x = af[af.fold == f]
        if len(x) == 0:
            continue
        fold_detail[f] = {
            "n": int(len(x)), "p0": round(float(x.allhit.mean()), 4),
            "implied": round(float(x.prodp.mean()), 4),
            "edge": round(float(x.allhit.mean() - x.prodp.mean()), 4),
        }
    folds_tested = len(fold_detail)
    folds_edge_pos = sum(1 for v in fold_detail.values() if v["edge"] > 0)
    min_fold_p0 = min((v["p0"] for v in fold_detail.values()), default=None)
    row = dict(meta)
    row.update({
        "n_tickets": int(n), "n_dates": int(a.date.nunique()), "hits": None,
        "p_zero_miss": round(p0, 5), "wilson_lo": wilson_lo(round(p0 * n), n),
        "mean_implied": round(implied, 5),
        "median_payout": round(float(payout.median()), 4),
        "ev_per_dollar": round(float((a.allhit / a.prodp).mean() - 1), 5),
        "edge": round(edge, 5), "mean_k": round(float(a.k_used.mean()), 3),
        "p_binom": round(p_binom, 6) if not math.isnan(p_binom) else None,
        "p_boot_date": round(p_boot, 6) if not math.isnan(p_boot) else None,
        "p_cons": (round(max(p_binom, p_boot), 6) if not (math.isnan(p_binom) or math.isnan(p_boot))
                   else (round(p_binom, 6) if not math.isnan(p_binom) else None)),
        "folds_tested": folds_tested, "folds_edge_pos": folds_edge_pos,
        "min_fold_p0": round(min_fold_p0, 4) if min_fold_p0 is not None else None,
        "fold_detail": fold_detail,
    })
    return row


def build_anchor_fill(pool, anchor_floor, k, rank_col="price_rank", date_col="date",
                      game_col="game", price_col="price", hit_col="hit", tie_col="tie"):
    """Anchor+fill: one anchor leg with price >= anchor_floor (best rank), then fill with
    next best legs from pool (max 1 per game) until total k. Dates with < k legs dropped."""
    if len(pool) == 0:
        return pd.DataFrame(columns=["date", "allhit", "prodp", "k_used", "leghit", "legprice"])
    s = pool.assign(_rk=pool[rank_col].astype(float), _px=pool[price_col].astype(float),
                    _tie=pool[tie_col].astype(str))
    s = s.sort_values([date_col, "_rk", "_px", "_tie"], ascending=[True, False, False, True],
                      kind="mergesort")
    rows = []
    kk = int(k)
    for date, g in s.groupby(date_col, sort=False):
        anc = g[g["_px"] >= float(anchor_floor)]
        if len(anc) == 0:
            continue
        anchor = anc.iloc[0]
        sel = [anchor]
        used_games = {anchor[game_col]}
        for _, r in g.iterrows():
            if len(sel) >= kk:
                break
            if r[game_col] in used_games or r.name == anchor.name:
                continue
            sel.append(r)
            used_games.add(r[game_col])
        if len(sel) < kk:
            continue
        t = pd.DataFrame(sel)
        rows.append({"date": date, "allhit": int(t[hit_col].min()),
                     "prodp": float(np.prod(np.clip(t[price_col].values.astype(float), 0.01, 0.999))),
                     "k_used": kk, "leghit": float(t[hit_col].mean()),
                     "legprice": float(t[price_col].mean())})
    if not rows:
        return pd.DataFrame(columns=["date", "allhit", "prodp", "k_used", "leghit", "legprice"])
    return pd.DataFrame(rows)[["date", "allhit", "prodp", "k_used", "leghit", "legprice"]]
