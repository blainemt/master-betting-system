"""GB200-031 — NFL G_minutes_rest discovery.

Research only.  Reads derived extracts (read-only); never writes databases.
Writes only under research/freebuff_runs/00_FBQ-GB200-031_work/.
"""
from __future__ import annotations

import json
import math
import os
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
INP = os.path.join(ROOT, "research", "gb200_zero_miss", "inputs")
HERE = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-031_work")
os.makedirs(HERE, exist_ok=True)

QUANT = 0.10  # BH q
ALPHA_BONF = 0.05

# ---------- normal / stats helpers ----------
def norm_cdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def wilson(hits, n, z=1.959963984540054):
    if n <= 0:
        return (float("nan"), float("nan"))
    p = hits / n
    den = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, center - half), min(1.0, center + half))


def binom_p_dir(hits, n, p0, direction):
    """Exact one-sided binomial tail in the direction of the observed edge."""
    if n <= 0 or not (0 < p0 < 1):
        return float("nan")
    hits = int(round(hits))
    logp = math.log(p0)
    log1 = math.log(1 - p0)
    lg_n = math.lgamma(n + 1)
    # direction: +1 -> P(X>=hits), -1 -> P(X<=hits)
    if direction >= 0:
        lo, hi = hits, n
        tail_sum = 0.0
        for k in range(lo, hi + 1):
            lp = lg_n - math.lgamma(k + 1) - math.lgamma(n - k + 1) + k * logp + (n - k) * log1
            tail_sum += math.exp(lp) if lp > -745 else 0.0
    else:
        lo, hi = 0, hits
        tail_sum = 0.0
        for k in range(lo, hi + 1):
            lp = lg_n - math.lgamma(k + 1) - math.lgamma(n - k + 1) + k * logp + (n - k) * log1
            tail_sum += math.exp(lp) if lp > -745 else 0.0
    return min(1.0, max(0.0, tail_sum))


def cluster_p_one_sample(d, value_col, target_col, cluster_col="game"):
    """Cluster-robust two-sided p for mean(value - target) != 0."""
    if len(d) == 0:
        return float("nan"), float("nan"), 0
    y = (d[value_col] - d[target_col]).to_numpy(dtype=float)
    cl = d[cluster_col].to_numpy()
    tmp = pd.DataFrame({"y": y, "c": cl})
    agg = tmp.groupby("c")["y"].agg(["sum", "size"])
    C = len(agg)
    N = len(d)
    if N == 0 or C < 2:
        return float("nan"), float("nan"), C
    s = agg["sum"].to_numpy()
    sbar = s.mean()
    var = (C / (C - 1.0)) * np.sum((s - sbar) ** 2) / (N * N)
    se = math.sqrt(var) if var > 0 else float("nan")
    edge = float(y.mean())
    if not math.isfinite(se) or se <= 0:
        return float("nan"), float("nan"), C
    z = edge / se
    p = 2.0 * (1.0 - norm_cdf(abs(z)))
    return float(p), float(z), C


def cluster_p_two_sample(d, group_mask, value_col="hit", cluster_col="game"):
    """Cluster-robust two-sided p for mean(g1) - mean(g0)."""
    d = d.copy()
    g = group_mask.astype(int).to_numpy()
    y = d[value_col].to_numpy(dtype=float)
    cl = d[cluster_col].to_numpy()
    n1 = int(g.sum())
    n0 = int(len(g) - n1)
    if n1 == 0 or n0 == 0:
        return float("nan"), float("nan"), n1, n0, 0
    m1 = y[g == 1].mean()
    m0 = y[g == 0].mean()
    diff = float(m1 - m0)
    tmp = pd.DataFrame({
        "u": np.where(g == 1, (y - m1) / n1, -(y - m0) / n0),
        "c": cl,
    })
    u = tmp.groupby("c")["u"].sum().to_numpy()
    C = len(u)
    if C < 2:
        return float("nan"), diff, n1, n0, C
    var = (C / (C - 1.0)) * np.sum((u - u.mean()) ** 2)
    se = math.sqrt(var) if var > 0 else float("nan")
    if not math.isfinite(se) or se <= 0:
        return float("nan"), diff, n1, n0, C
    z = diff / se
    p = 2.0 * (1.0 - norm_cdf(abs(z)))
    return float(p), diff, n1, n0, C


def bh_qvalues(pvals):
    """Benjamini-Hochberg q-values, NaN -> 1.0."""
    p = np.array([1.0 if (v is None or not np.isfinite(v)) else float(v) for v in pvals])
    m = len(p)
    order = np.argsort(p)
    q = np.ones(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        idx = order[rank - 1]
        val = p[idx] * m / rank
        prev = min(prev, val)
        q[idx] = min(1.0, prev)
    return q


# ---------- team / ticker parsing ----------
ALIASES = {
    "ARI": "ARI", "ATL": "ATL", "BAL": "BAL", "BUF": "BUF", "CAR": "CAR",
    "CHI": "CHI", "CIN": "CIN", "CLE": "CLE", "DAL": "DAL", "DEN": "DEN",
    "DET": "DET", "GB": "GB", "HOU": "HOU", "IND": "IND", "JAC": "JAX",
    "JAX": "JAX", "KC": "KC", "LAC": "LAC", "LAR": "LA", "LA": "LA",
    "LV": "LV", "MIA": "MIA", "MIN": "MIN", "NE": "NE", "NO": "NO",
    "NYG": "NYG", "NYJ": "NYJ", "PHI": "PHI", "PIT": "PIT", "SEA": "SEA",
    "SF": "SF", "TB": "TB", "TEN": "TEN", "WAS": "WAS", "WSH": "WAS",
}
ALIAS_KEYS = sorted(ALIASES.keys(), key=len, reverse=True)


def parse_game_teams(gfull: str):
    s = gfull[7:]
    for i in range(1, len(s)):
        a, b = s[:i], s[i:]
        if a in ALIASES and b in ALIASES and ALIASES[a] != ALIASES[b]:
            return ALIASES[a], ALIASES[b]
    return None, None


def parse_ticker_team_prefix(text: str):
    if not isinstance(text, str):
        return None
    t = text.upper()
    for k in ALIAS_KEYS:
        if t.startswith(k):
            return ALIASES[k]
    return None


def load_all():
    # --- 2026 schedule (pregame rest / spread / total; existing raw CSV, read-only) ---
    g = pd.read_csv(
        os.path.join(ROOT, "data", "raw", "nfl_games.csv"),
        usecols=["game_id", "season", "game_type", "week", "gameday", "weekday",
                 "away_team", "home_team", "away_rest", "home_rest",
                 "spread_line", "total_line"],
        low_memory=False,
    )
    g26 = g[(g.season == 2026) & (g.game_type == "REG")].copy()
    g26["gameday"] = pd.to_datetime(g26["gameday"])
    g26 = g26.rename(columns={"gameday": "gdate", "away_team": "away", "home_team": "home"})

    # --- kalshi 85-95 pregame NFL ---
    k = pd.read_csv(os.path.join(INP, "kalshi_legs_85_95.csv.gz"))
    kn = k[k["sport"].astype(str).str.upper() == "NFL"].copy()
    kn["gfull"] = kn["game"].str.replace("NFL:", "", regex=False)
    kn["side"] = kn["side"].astype(str).str.lower()
    kn["price"] = kn["ask"].astype(float)
    kn["hit"] = kn["outcome_hit"].astype(float)
    kn = kn[(kn["price"] >= 0.80) & (kn["price"] < 0.95)].copy()
    kn["source"] = "kalshi85_95"
    kn["is_holdout"] = 0
    kn["prot"] = False
    kn["live"] = False
    kn["lead_h"] = np.nan
    kn["mtype2"] = kn["stat_family"].map({
        "Passing": "prop_pass", "Rushing": "prop_rush", "Receiving": "prop_rec_any",
        "Spread": "spread", "Total": "total", "ML": "moneyline",
    })
    parts = kn["kalshi_ticker"].str.split("-")
    kn["player_code"] = np.where(parts.str.len() == 4, parts.str[2], None)
    kn["line"] = np.where(parts.str.len() == 4, pd.to_numeric(parts.str[3], errors="coerce"), np.nan)
    kn["subject_team"] = kn["team"].map(lambda t: ALIASES.get(str(t).upper()) if pd.notna(t) else None)
    # game_team spread/ML: team column is the opposite side; parse the ticker subject team
    gt_fix = kn["leg_type"].eq("game_team") & kn["kalshi_ticker"].str.split("-").str[-1].str.contains(r"[A-Za-z]", regex=True)
    if gt_fix.any():
        suf = kn.loc[gt_fix, "kalshi_ticker"].str.split("-").str[-1]
        sfx_team = suf.map(parse_ticker_team_prefix)
        kn.loc[gt_fix, "subject_team"] = sfx_team
    kn["stat_family2"] = kn["stat_family"].map({
        "Passing": "Passing", "Rushing": "Rushing", "Receiving": "Receiving",
        "Spread": "Game", "Total": "Game", "ML": "Game",
    })
    kn["is_prop"] = kn["stat_family"].isin(["Passing", "Rushing", "Receiving"])
    kn["leg_type2"] = np.where(kn["leg_type"].isin(["player_yes", "player_no"]), "player_" + kn["side"], kn["leg_type"])
    kn["quote_minutes"] = pd.to_numeric(kn["quote_minutes_before_start"], errors="coerce")

    # --- real distinct NFL band 0.80-0.95 ---
    r = pd.read_parquet(os.path.join(INP, "real_distinct_legs.parquet"))
    rn = r[r["sport"].astype(str).str.lower() == "nfl"].copy()
    rn["gfull"] = rn["market_ticker"].str.split("-").str[1]
    rn = rn[(rn["price"] >= 0.80) & (rn["price"] < 0.95)].copy()
    rn["side"] = rn["side"].astype(str).str.lower()
    rn["hit"] = rn["hit"].astype(float)
    rn["source"] = "real_band"
    rn["is_holdout"] = rn["is_holdout"].astype(int)
    rn["quote_minutes"] = np.nan
    tparts = rn["market_ticker"].str.split("-")
    rn["player_code"] = np.where(rn["mtype2"].str.startswith("prop"), tparts.str[2], None)
    rn["line"] = np.where(rn["mtype2"].str.startswith("prop"), pd.to_numeric(tparts.str[3], errors="coerce"), np.nan)
    fam_map = {
        "prop_recyds": "Receiving", "prop_rec": "Receiving",
        "prop_rshyds": "Rushing",
        "prop_passyds": "Passing", "prop_passtds": "Passing", "prop_passcomp": "Passing",
        "prop_td": "Scoring",
        "team_total": "Game", "spread": "Game", "alt_spread": "Game",
        "total": "Game", "moneyline": "Game",
    }
    rn["stat_family2"] = rn["mtype2"].map(fam_map).fillna("Other")
    rn["is_prop"] = rn["mtype2"].str.startswith("prop")
    rn["leg_type2"] = np.where(rn["is_prop"], "player_" + rn["side"],
                              np.where(rn["mtype2"].isin(["spread", "alt_spread", "moneyline", "team_total"]),
                                       "game_team", "game_total"))
    # subject team for real legs
    def real_team(row):
        m = row["mtype2"]
        tick = row["market_ticker"]
        if str(m).startswith("prop"):
            return parse_ticker_team_prefix(row["player_code"])
        if m in ("spread", "alt_spread", "team_total"):
            suf = tick.split("-")[-1]
            # strip trailing digits
            i = len(suf)
            while i > 0 and suf[i - 1].isdigit():
                i -= 1
            return ALIASES.get(suf[:i], None)
        if m == "moneyline":
            return ALIASES.get(tick.split("-")[-1], None)
        return None
    rn["subject_team"] = rn.apply(real_team, axis=1)
    rn["team"] = np.nan

    # common columns
    keep = ["gfull", "date", "placed_date", "price", "hit", "side", "source", "is_holdout",
            "prot", "live", "lead_h", "mtype2", "stat_family2", "is_prop",
            "leg_type2", "player_code", "line", "subject_team", "quote_minutes"]
    kn["date"] = kn["date"].astype(str)
    rn["date"] = rn["placed_date"].astype(str)
    for c in keep:
        if c not in kn.columns:
            kn[c] = np.nan
        if c not in rn.columns:
            rn[c] = np.nan
    df = pd.concat([kn[keep], rn[keep]], ignore_index=True)

    # game schedule join
    gmap = g26[["gdate", "away", "home", "away_rest", "home_rest", "spread_line", "total_line", "week"]]
    df["gdate"] = pd.to_datetime(df["gfull"].str[:7], format="%y%b%d")
    teams = df["gfull"].map(parse_game_teams)
    df["away"] = [x[0] for x in teams]
    df["home"] = [x[1] for x in teams]
    df = df.merge(gmap, on=["gdate", "away", "home"], how="left")

    df["team"] = df["subject_team"]
    df["is_home"] = np.where(df["team"].notna() & df["home"].notna() & (df["team"] == df["home"]), True,
                             np.where(df["team"].notna() & df["away"].notna() & (df["team"] == df["away"]), False, np.nan))
    df["home_away"] = np.where(df["is_home"] == True, "home", np.where(df["is_home"] == False, "away", "unknown"))
    df["team_rest"] = np.where(df["is_home"] == True, df["home_rest"],
                               np.where(df["is_home"] == False, df["away_rest"], np.nan))
    df["opp_rest"] = np.where(df["is_home"] == True, df["away_rest"],
                              np.where(df["is_home"] == False, df["home_rest"], np.nan))
    df["rest_diff"] = df["team_rest"] - df["opp_rest"]
    df["abs_spread"] = df["spread_line"].abs()
    # nflverse spread_line is HOME team spread (positive = home underdog, negative = home favorite)
    df["team_spread"] = np.where(df["is_home"] == True, df["spread_line"],
                                 np.where(df["is_home"] == False, -df["spread_line"], np.nan))
    df["team_fav"] = df["team_spread"] < 0
    df["team_dog"] = df["team_spread"] > 0
    df["weekday"] = df["gdate"].dt.weekday

    # flags
    df["short_rest"] = df["team_rest"] <= 5
    df["very_short_rest"] = df["team_rest"] <= 4
    df["long_rest"] = df["team_rest"] >= 10
    df["rest_diff_hi"] = df["rest_diff"] >= 3
    df["rest_diff_lo"] = df["rest_diff"] <= -3
    df["thu"] = df["weekday"] == 3
    df["mon"] = df["weekday"] == 0
    df["wed_sat"] = df["weekday"].isin([2, 5])
    df["spread_ge7"] = df["abs_spread"] >= 7
    df["spread_ge10"] = df["abs_spread"] >= 10
    df["spread_le3"] = df["abs_spread"] <= 3
    df["total_ge47"] = df["total_line"] >= 47
    df["total_le41"] = df["total_line"] <= 41
    df["price_band"] = pd.cut(df["price"], [0.80, 0.85, 0.90, 0.95], right=False,
                              labels=["80-85", "85-90", "90-95"]).astype(str)
    df["is_sb_row"] = False
    return df


def add_trailing(df):
    """Strictly-prior-date game player usage/role proxies.

    History uses kalshi85_95 + real_band pre-holdout rows only (all rows from earlier
    dates; no same-date or future outcomes).
    """
    h = df[(df["is_holdout"] == 0) & df["player_code"].notna() &
           df["stat_family2"].isin(["Passing", "Rushing", "Receiving", "Scoring"]) &
           df["line"].notna()].copy()
    h["gdate"] = pd.to_datetime(h["gdate"])
    # per player/family/game aggregation
    agg = h.groupby(["player_code", "stat_family2", "gdate"], as_index=False).agg(
        g_hit=("hit", "mean"), g_line=("line", "mean"), g_n=("hit", "size"))
    agg = agg.sort_values(["player_code", "stat_family2", "gdate"])
    grp = agg.groupby(["player_code", "stat_family2"])
    agg["games_cum"] = grp.cumcount() + 1
    agg["cum_n"] = grp["g_n"].cumsum()
    agg["hit_x_n"] = agg["g_hit"] * agg["g_n"]
    agg["line_x_n"] = agg["g_line"] * agg["g_n"]
    agg["cum_hit"] = grp["hit_x_n"].cumsum()
    agg["cum_line"] = grp["line_x_n"].cumsum()
    hist = agg[["player_code", "stat_family2", "gdate", "games_cum", "cum_n", "cum_hit", "cum_line"]].copy()
    out = df.reset_index(drop=True).copy()
    for c in ["prior_games", "prior_hit_n", "prior_hit", "prior_line"]:
        out[c] = np.nan
    # map hist by (player, family) for fast per-group searchsorted
    hgroups = {k: v.sort_values("gdate") for k, v in hist.groupby(["player_code", "stat_family2"])}
    for (pc, fam), g in out.groupby(["player_code", "stat_family2"], dropna=False):
        hh = hgroups.get((pc, fam))
        if hh is None or len(hh) == 0:
            continue
        dts = hh["gdate"].to_numpy(dtype="datetime64[ns]")
        pos = np.searchsorted(dts, g["gdate"].to_numpy(dtype="datetime64[ns]"), side="left") - 1
        valid = pos >= 0
        if not valid.any():
            continue
        idxs = g.index[valid]
        pv = pos[valid]
        out.loc[idxs, "prior_games"] = hh["games_cum"].to_numpy()[pv]
        pn = hh["cum_n"].to_numpy()[pv]
        out.loc[idxs, "prior_hit_n"] = pn
        with np.errstate(divide="ignore", invalid="ignore"):
            out.loc[idxs, "prior_hit"] = np.where(pn > 0, hh["cum_hit"].to_numpy()[pv] / pn, np.nan)
            out.loc[idxs, "prior_line"] = np.where(pn > 0, hh["cum_line"].to_numpy()[pv] / pn, np.nan)
    out["line_rel"] = np.where(out["prior_line"].notna() & (out["prior_line"] > 0) &
                               out["line"].notna(), out["line"] / out["prior_line"], np.nan)
    out["prior_hit_low"] = out["prior_hit"] < 0.85
    out["prior_hit_high"] = out["prior_hit"] >= 0.95
    out["line_rel_hi"] = out["line_rel"] > 1.15
    out["line_rel_lo"] = out["line_rel"] < 0.85
    out["prior_ge2"] = out["prior_games"] >= 2
    out["prior_eq0"] = out["prior_games"] == 0
    out["has_prior"] = out["prior_games"] >= 1
    return out


def eval_mask(d, mask, name, family, universe):
    sub = d[mask.fillna(False)]
    n = len(sub)
    if n == 0:
        return dict(
            family=family, universe=universe, variant=name, n=0, hits=0, hit=np.nan,
            price=np.nan, edge=np.nan, wilson_lo=np.nan, wilson_hi=np.nan,
            games=0, dates=0, p_cluster=np.nan, z_cluster=np.nan,
            p_binom=np.nan, edge_vs_comp=np.nan, p_comp_cluster=np.nan,
            fold_stable=False, folds="", fold_detail="",
        )
    hits = float(sub["hit"].sum())
    hit = hits / n
    price = float(sub["price"].mean())
    edge = hit - price
    wlo, whi = wilson(hits, n)
    p_cl, z_cl, C = cluster_p_one_sample(sub, "hit", "price", "game")
    direction = 1 if edge >= 0 else -1
    p_bin = binom_p_dir(hits, n, price, direction) if 0 < price < 1 else float("nan")
    row = dict(
        family=family, universe=universe, variant=name, n=n, hits=hits, hit=hit,
        price=price, edge=edge, wilson_lo=wlo, wilson_hi=whi,
        games=int(sub["game"].nunique()), dates=int(sub["date"].nunique()),
        p_cluster=p_cl, z_cluster=z_cl, p_binom=p_bin,
        edge_vs_comp=np.nan, p_comp_cluster=np.nan,
        fold_stable=False, folds="", fold_detail="",
    )
    return row


def add_folds(df, n_folds=3):
    """Assign chronological folds by date to keep a date's legs together."""
    dates = df.groupby("gdate").size().sort_index()
    if len(dates) <= n_folds:
        fold_map = {d: i for i, d in enumerate(dates.index)}
    else:
        total = dates.sum()
        cum = dates.cumsum() / total
        fold_map = {}
        for d, c in cum.items():
            fold_map[d] = min(n_folds - 1, int(math.floor(c * n_folds)))
    return df["gdate"].map(fold_map).astype(int)


def fold_stability(d, mask, base_edge, n_folds=3):
    sub = d[mask.fillna(False)]
    out = []
    valid = []
    for f in range(n_folds):
        s = sub[sub["fold"] == f]
        n = len(s)
        if n >= 5:
            e = float(s["hit"].mean() - s["price"].mean())
            h = float(s["hit"].mean())
            valid.append((f, n, e, h))
            out.append(f"F{f+1} n={n} hit={h:.4f} edge={e*100:+.2f}c")
        else:
            out.append(f"F{f+1} n={n} (skip)")
    stable = False
    if len(valid) >= 2:
        same_sign = all((v[2] >= 0) == (base_edge >= 0) for v in valid)
        min_abs = min(abs(v[2]) for v in valid)
        stable = bool(same_sign and min_abs >= 0.005)
    return stable, len(valid), "; ".join(out)


def main():
    df = load_all()
    df = add_trailing(df)
    df["game"] = df["gfull"]

    # diagnostics
    diag = {
        "rows_total": int(len(df)),
        "kalshi85_95_n": int((df["source"] == "kalshi85_95").sum()),
        "real_band_n": int((df["source"] == "real_band").sum()),
        "real_band_discovery": int(((df["source"] == "real_band") & (df["is_holdout"] == 0)).sum()),
        "real_band_holdout": int(((df["source"] == "real_band") & (df["is_holdout"] == 1)).sum()),
        "schedule_join_missing": int(df["week"].isna().sum()),
        "team_missing": int(df["team"].isna().sum()),
        "rest_missing": int(df["team_rest"].isna().sum()),
        "spread_missing": int(df["spread_line"].isna().sum()),
        "prior_known_share": float(df["has_prior"].mean()),
        "prior_known_share_kalshi": float(df[df["source"] == "kalshi85_95"]["has_prior"].mean()),
        "prior_known_share_real_band": float(df[df["source"] == "real_band"]["has_prior"].mean()),
        "prior_known_share_holdout": float(df[(df["source"] == "real_band") & (df["is_holdout"] == 1)]["has_prior"].mean()),
        "kalshi_team_missing_by_family": df[df["source"] == "kalshi85_95"].groupby("stat_family2")["team"].apply(lambda s: int(s.isna().sum())).to_dict(),
        "kalshi_rest_dist": df[df["source"] == "kalshi85_95"]["team_rest"].value_counts(dropna=False).sort_index().to_dict(),
    }

    # ---------- universes ----------
    A = df[(df["source"] == "real_band") & (df["is_holdout"] == 0)].copy().reset_index(drop=True)
    HOLD = df[(df["source"] == "real_band") & (df["is_holdout"] == 1)].copy().reset_index(drop=True)
    B = df[df["source"] == "kalshi85_95"].copy().reset_index(drop=True)
    A["fold"] = add_folds(A)
    B["fold"] = add_folds(B)
    diag["A_fold_sizes"] = A["fold"].value_counts().sort_index().to_dict()
    diag["B_fold_sizes"] = B["fold"].value_counts().sort_index().to_dict()

    # baseline tables
    def group_table(d, col, bins=False):
        if bins:
            g = d.groupby(pd.cut(d[col], bins), observed=True).agg(
                n=("hit", "size"), hits=("hit", "sum"), hit=("hit", "mean"), price=("price", "mean"))
        else:
            g = d.groupby(col, dropna=False).agg(
                n=("hit", "size"), hits=("hit", "sum"), hit=("hit", "mean"), price=("price", "mean"))
        g["edge"] = g["hit"] - g["price"]
        return {str(k): {"n": int(v["n"]), "hit": round(float(v["hit"]), 4),
                         "price": round(float(v["price"]), 4), "edge_c": round(float(v["edge"]) * 100, 2)}
                for k, v in g.iterrows()}

    diag["A_baseline"] = {
        "n": int(len(A)), "hit": round(float(A["hit"].mean()), 4),
        "price": round(float(A["price"].mean()), 4),
        "edge_c": round(float(A["hit"].mean() - A["price"].mean()) * 100, 2),
        "games": int(A["game"].nunique()), "dates": int(A["date"].nunique()),
    }
    diag["B_baseline"] = {
        "n": int(len(B)), "hit": round(float(B["hit"].mean()), 4),
        "price": round(float(B["price"].mean()), 4),
        "edge_c": round(float(B["hit"].mean() - B["price"].mean()) * 100, 2),
        "games": int(B["game"].nunique()), "dates": int(B["date"].nunique()),
    }
    diag["HOLD_baseline"] = {
        "n": int(len(HOLD)), "hit": round(float(HOLD["hit"].mean()), 4),
        "price": round(float(HOLD["price"].mean()), 4),
        "edge_c": round(float(HOLD["hit"].mean() - HOLD["price"].mean()) * 100, 2),
        "games": int(HOLD["game"].nunique()), "dates": int(HOLD["date"].nunique()),
    }
    diag["A_by_price_band"] = group_table(A, "price_band")
    diag["B_by_family_side"] = group_table(B[B["is_prop"]], "stat_family2") if B["is_prop"].any() else {}
    diag["A_by_mtype2"] = group_table(A, "mtype2")
    diag["A_by_rest"] = group_table(A, "team_rest")
    diag["B_by_rest"] = group_table(B, "team_rest")
    diag["A_by_abs_spread_bins"] = group_table(A, "abs_spread", [0, 3, 6, 10, 30])
    diag["B_by_abs_spread_bins"] = group_table(B, "abs_spread", [0, 3, 6, 10, 30])

    # ---------- variant definitions ----------
    def m_cond(d, expr):
        return eval(expr, {"np": np, "pd": pd, "d": d}).fillna(False).astype(bool)

    A_VARIANTS = [
        ("player_prop", 'd["is_prop"]'),
        ("prop_recyds", 'd["mtype2"]=="prop_recyds"'),
        ("prop_rec", 'd["mtype2"]=="prop_rec"'),
        ("prop_rshyds", 'd["mtype2"]=="prop_rshyds"'),
        ("prop_passyds", 'd["mtype2"]=="prop_passyds"'),
        ("prop_td", 'd["mtype2"]=="prop_td"'),
        ("prop_pass_any", 'd["mtype2"].isin(["prop_passyds","prop_passtds","prop_passcomp"])'),
        ("game_line", '~d["is_prop"]'),
        ("side_yes", 'd["side"]=="yes"'),
        ("side_no", 'd["side"]=="no"'),
        ("prop_yes", 'd["is_prop"] & (d["side"]=="yes")'),
        ("prop_no", 'd["is_prop"] & (d["side"]=="no")'),
        ("Receiving_props", 'd["stat_family2"]=="Receiving"'),
        ("Rushing_props", 'd["stat_family2"]=="Rushing"'),
        ("Passing_props", 'd["stat_family2"]=="Passing"'),
        ("Scoring_props", 'd["stat_family2"]=="Scoring"'),
        ("short_rest_le5", 'd["short_rest"]'),
        ("very_short_rest_le4", 'd["very_short_rest"]'),
        ("long_rest_ge10", 'd["long_rest"]'),
        ("rest_diff_ge3", 'd["rest_diff_hi"]'),
        ("rest_diff_le-3", 'd["rest_diff_lo"]'),
        ("weekday_Thu", 'd["thu"]'),
        ("weekday_Mon", 'd["mon"]'),
        ("weekday_WedSat", 'd["wed_sat"]'),
        ("team_favorite", 'd["team_fav"]'),
        ("team_underdog", 'd["team_dog"]'),
        ("home_team", 'd["is_home"]==True'),
        ("away_team", 'd["is_home"]==False'),
        ("abs_spread_ge7", 'd["spread_ge7"]'),
        ("abs_spread_ge10", 'd["spread_ge10"]'),
        ("abs_spread_le3", 'd["spread_le3"]'),
        ("total_ge47", 'd["total_ge47"]'),
        ("total_le41", 'd["total_le41"]'),
        ("fav_abs_spread_ge7", 'd["team_fav"] & d["spread_ge7"]'),
        ("dog_abs_spread_ge7", 'd["team_dog"] & d["spread_ge7"]'),
        ("prior_hit_lt85", 'd["prior_hit_low"]'),
        ("prior_hit_ge95", 'd["prior_hit_high"]'),
        ("line_rel_gt1.15", 'd["line_rel_hi"]'),
        ("line_rel_lt0.85", 'd["line_rel_lo"]'),
        ("prior_games_ge2", 'd["prior_ge2"]'),
        ("no_prior_history", 'd["prior_eq0"]'),
        ("price_80_85", 'd["price_band"]=="80-85"'),
        ("price_85_90", 'd["price_band"]=="85-90"'),
        ("price_90_95", 'd["price_band"]=="90-95"'),
        ("protected", 'd["prot"]==True'),
        ("live_leg", 'd["live"]==True'),
        ("pregame_leg", 'd["live"]==False'),
        # lane-focused interactions
        ("prop_short_rest_le5", 'd["is_prop"] & d["short_rest"]'),
        ("prop_long_rest_ge10", 'd["is_prop"] & d["long_rest"]'),
        ("prop_abs_spread_ge7", 'd["is_prop"] & d["spread_ge7"]'),
        ("prop_abs_spread_le3", 'd["is_prop"] & d["spread_le3"]'),
        ("prop_favorite", 'd["is_prop"] & d["team_fav"]'),
        ("prop_underdog", 'd["is_prop"] & d["team_dog"]'),
        ("prop_total_ge47", 'd["is_prop"] & d["total_ge47"]'),
        ("prop_total_le41", 'd["is_prop"] & d["total_le41"]'),
        ("yes_abs_spread_ge7", '(d["side"]=="yes") & d["spread_ge7"]'),
        ("no_abs_spread_ge7", '(d["side"]=="no") & d["spread_ge7"]'),
        ("prop_recyds_yes", '(d["mtype2"]=="prop_recyds") & (d["side"]=="yes")'),
        ("prop_recyds_no", '(d["mtype2"]=="prop_recyds") & (d["side"]=="no")'),
        ("prop_rshyds_yes", '(d["mtype2"]=="prop_rshyds") & (d["side"]=="yes")'),
        ("prop_rshyds_no", '(d["mtype2"]=="prop_rshyds") & (d["side"]=="no")'),
        ("prop_passyds_yes", '(d["mtype2"]=="prop_passyds") & (d["side"]=="yes")'),
        ("prop_passyds_no", '(d["mtype2"]=="prop_passyds") & (d["side"]=="no")'),
        ("prop_rec_yes", '(d["mtype2"]=="prop_rec") & (d["side"]=="yes")'),
        ("prop_rec_no", '(d["mtype2"]=="prop_rec") & (d["side"]=="no")'),
        ("price80_85_prop", '(d["price_band"]=="80-85") & d["is_prop"]'),
        ("price80_85_yes", '(d["price_band"]=="80-85") & (d["side"]=="yes")'),
        ("price80_85_prop_recyds", '(d["price_band"]=="80-85") & (d["mtype2"]=="prop_recyds")'),
        ("price80_85_abs_spread_ge7", '(d["price_band"]=="80-85") & d["spread_ge7"]'),
        ("price85_90_prop", '(d["price_band"]=="85-90") & d["is_prop"]'),
        ("price90_95_prop", '(d["price_band"]=="90-95") & d["is_prop"]'),
        ("short_rest_side_no", 'd["short_rest"] & (d["side"]=="no")'),
        ("long_rest_side_no", 'd["long_rest"] & (d["side"]=="no")'),
        ("prop_protected", 'd["is_prop"] & d["prot"]'),
        ("prop_live", 'd["is_prop"] & d["live"]'),
        ("prop_fav_yes", 'd["is_prop"] & d["team_fav"] & (d["side"]=="yes")'),
        ("prop_dog_abs_spread_le3", 'd["is_prop"] & d["team_dog"] & d["spread_le3"]'),
        ("Rushing_props_abs_spread_ge7", '(d["stat_family2"]=="Rushing") & d["spread_ge7"]'),
        ("Receiving_props_abs_spread_ge7", '(d["stat_family2"]=="Receiving") & d["spread_ge7"]'),
        ("Passing_props_yes", '(d["stat_family2"]=="Passing") & (d["side"]=="yes")'),
        ("short_rest_prop_no", 'd["short_rest"] & d["is_prop"] & (d["side"]=="no")'),
        ("long_rest_prop_no", 'd["long_rest"] & d["is_prop"] & (d["side"]=="no")'),
        ("fav_prop_no", 'd["team_fav"] & d["is_prop"] & (d["side"]=="no")'),
        ("dog_prop_no", 'd["team_dog"] & d["is_prop"] & (d["side"]=="no")'),
    ]

    B_VARIANTS = [
        ("Receiving", 'd["stat_family2"]=="Receiving"'),
        ("Rushing", 'd["stat_family2"]=="Rushing"'),
        ("Passing", 'd["stat_family2"]=="Passing"'),
        ("Game_line", 'd["stat_family2"]=="Game"'),
        ("leg_player_no", 'd["leg_type2"]=="player_no"'),
        ("leg_player_yes", 'd["leg_type2"]=="player_yes"'),
        ("leg_game_team", 'd["leg_type2"]=="game_team"'),
        ("leg_game_total", 'd["leg_type2"]=="game_total"'),
        ("side_no", 'd["side"]=="no"'),
        ("side_yes", 'd["side"]=="yes"'),
        ("short_rest_le5", 'd["short_rest"]'),
        ("long_rest_ge10", 'd["long_rest"]'),
        ("very_short_rest_le4", 'd["very_short_rest"]'),
        ("rest_diff_ge3", 'd["rest_diff_hi"]'),
        ("rest_diff_le-3", 'd["rest_diff_lo"]'),
        ("weekday_Thu", 'd["thu"]'),
        ("weekday_Mon", 'd["mon"]'),
        ("home_team", 'd["is_home"]==True'),
        ("away_team", 'd["is_home"]==False'),
        ("team_favorite", 'd["team_fav"]'),
        ("team_underdog", 'd["team_dog"]'),
        ("abs_spread_ge7", 'd["spread_ge7"]'),
        ("abs_spread_ge10", 'd["spread_ge10"]'),
        ("abs_spread_le3", 'd["spread_le3"]'),
        ("total_ge47", 'd["total_ge47"]'),
        ("total_le41", 'd["total_le41"]'),
        ("quote_le10m", 'd["quote_minutes"]<=10'),
        ("quote_10_30m", '(d["quote_minutes"]>10) & (d["quote_minutes"]<=30)'),
        ("quote_gt30m", 'd["quote_minutes"]>30'),
        ("prior_hit_lt85", 'd["prior_hit_low"]'),
        ("prior_hit_ge95", 'd["prior_hit_high"]'),
        ("line_rel_gt1.15", 'd["line_rel_hi"]'),
        ("line_rel_lt0.85", 'd["line_rel_lo"]'),
        ("no_prior_history", 'd["prior_eq0"]'),
        ("prior_games_ge2", 'd["prior_ge2"]'),
        ("Receiving_no", '(d["stat_family2"]=="Receiving") & (d["side"]=="no")'),
        ("Rushing_no", '(d["stat_family2"]=="Rushing") & (d["side"]=="no")'),
        ("Passing_no", '(d["stat_family2"]=="Passing") & (d["side"]=="no")'),
        ("Receiving_short_rest", '(d["stat_family2"]=="Receiving") & d["short_rest"]'),
        ("Rushing_short_rest", '(d["stat_family2"]=="Rushing") & d["short_rest"]'),
        ("Passing_short_rest", '(d["stat_family2"]=="Passing") & d["short_rest"]'),
        ("Receiving_long_rest", '(d["stat_family2"]=="Receiving") & d["long_rest"]'),
        ("Rushing_long_rest", '(d["stat_family2"]=="Rushing") & d["long_rest"]'),
        ("Passing_long_rest", '(d["stat_family2"]=="Passing") & d["long_rest"]'),
        ("Receiving_abs_spread_ge7", '(d["stat_family2"]=="Receiving") & d["spread_ge7"]'),
        ("Rushing_abs_spread_ge7", '(d["stat_family2"]=="Rushing") & d["spread_ge7"]'),
        ("Passing_abs_spread_ge7", '(d["stat_family2"]=="Passing") & d["spread_ge7"]'),
        ("Receiving_abs_spread_le3", '(d["stat_family2"]=="Receiving") & d["spread_le3"]'),
        ("Rushing_abs_spread_le3", '(d["stat_family2"]=="Rushing") & d["spread_le3"]'),
        ("Receiving_total_ge47", '(d["stat_family2"]=="Receiving") & d["total_ge47"]'),
        ("Rushing_total_le41", '(d["stat_family2"]=="Rushing") & d["total_le41"]'),
        ("Passing_total_ge47", '(d["stat_family2"]=="Passing") & d["total_ge47"]'),
        ("Receiving_fav", '(d["stat_family2"]=="Receiving") & d["team_fav"]'),
        ("Receiving_dog", '(d["stat_family2"]=="Receiving") & d["team_dog"]'),
        ("Rushing_fav", '(d["stat_family2"]=="Rushing") & d["team_fav"]'),
        ("player_no_short_rest", '(d["leg_type2"]=="player_no") & d["short_rest"]'),
        ("player_no_long_rest", '(d["leg_type2"]=="player_no") & d["long_rest"]'),
        ("player_no_abs_spread_ge7", '(d["leg_type2"]=="player_no") & d["spread_ge7"]'),
        ("player_yes_short_rest", '(d["leg_type2"]=="player_yes") & d["short_rest"]'),
        ("player_yes_long_rest", '(d["leg_type2"]=="player_yes") & d["long_rest"]'),
        ("Receiving_prior_hit_lt85", '(d["stat_family2"]=="Receiving") & d["prior_hit_low"]'),
        ("Receiving_prior_hit_ge95", '(d["stat_family2"]=="Receiving") & d["prior_hit_high"]'),
        ("Receiving_line_rel_hi", '(d["stat_family2"]=="Receiving") & d["line_rel_hi"]'),
        ("Receiving_line_rel_lo", '(d["stat_family2"]=="Receiving") & d["line_rel_lo"]'),
        ("Rushing_prior_hit_lt85", '(d["stat_family2"]=="Rushing") & d["prior_hit_low"]'),
        ("Rushing_prior_hit_ge95", '(d["stat_family2"]=="Rushing") & d["prior_hit_high"]'),
        ("Passing_prior_hit_lt85", '(d["stat_family2"]=="Passing") & d["prior_hit_low"]'),
        ("Passing_prior_hit_ge95", '(d["stat_family2"]=="Passing") & d["prior_hit_high"]'),
        ("short_rest_side_no", 'd["short_rest"] & (d["side"]=="no")'),
        ("long_rest_side_no", 'd["long_rest"] & (d["side"]=="no")'),
        ("abs_spread_ge10_side_no", 'd["spread_ge10"] & (d["side"]=="no")'),
        ("total_le41_side_no", 'd["total_le41"] & (d["side"]=="no")'),
        ("total_ge47_side_no", 'd["total_ge47"] & (d["side"]=="no")'),
        ("game_team_abs_spread_ge7", '(d["leg_type2"]=="game_team") & d["spread_ge7"]'),
        ("game_total_total_ge47", '(d["leg_type2"]=="game_total") & d["total_ge47"]'),
        ("game_total_total_le41", '(d["leg_type2"]=="game_total") & d["total_le41"]'),
        ("Receiving_no_short_rest", '(d["stat_family2"]=="Receiving") & (d["side"]=="no") & d["short_rest"]'),
        ("Receiving_no_long_rest", '(d["stat_family2"]=="Receiving") & (d["side"]=="no") & d["long_rest"]'),
        ("Rushing_no_short_rest", '(d["stat_family2"]=="Rushing") & (d["side"]=="no") & d["short_rest"]'),
        ("Receiving_no_abs_spread_ge7", '(d["stat_family2"]=="Receiving") & (d["side"]=="no") & d["spread_ge7"]'),
        ("Passing_no_long_rest", '(d["stat_family2"]=="Passing") & (d["side"]=="no") & d["long_rest"]'),
        ("Receiving_no_total_ge47", '(d["stat_family2"]=="Receiving") & (d["side"]=="no") & d["total_ge47"]'),
        ("Rushing_no_total_le41", '(d["stat_family2"]=="Rushing") & (d["side"]=="no") & d["total_le41"]'),
        ("quote_le10_no", '(d["quote_minutes"]<=10) & (d["side"]=="no")'),
        ("quote_gt30_no", '(d["quote_minutes"]>30) & (d["side"]=="no")'),
    ]

    rows = []
    for fam, d, variants in [("A_real_band", A, A_VARIANTS), ("B_kalshi85_95", B, B_VARIANTS)]:
        for name, expr in variants:
            mask = m_cond(d, expr)
            row = eval_mask(d, mask, name, fam, d["source"].iloc[0])
            stable, nvalid, detail = fold_stability(d, mask, row["edge"] if np.isfinite(row["edge"]) else 0.0)
            row["fold_stable"] = stable
            row["folds"] = f"{nvalid}/3 valid"
            row["fold_detail"] = detail
            # also complement-based descriptive for A/B
            rows.append(row)
    ledger = pd.DataFrame(rows)

    # BH within each family and combined confirmatory family
    for fam in ["A_real_band", "B_kalshi85_95"]:
        idx = ledger["family"] == fam
        ledger.loc[idx, "bh_q_family"] = bh_qvalues(ledger.loc[idx, "p_cluster"].tolist())
    confirm_mask = ledger["family"].isin(["A_real_band", "B_kalshi85_95"])
    ledger.loc[confirm_mask, "bh_q_combined"] = bh_qvalues(ledger.loc[confirm_mask, "p_cluster"].tolist())
    M = int(confirm_mask.sum())
    ledger.loc[confirm_mask, "bonf_threshold"] = ALPHA_BONF / M
    ledger.loc[confirm_mask, "bonf_pass"] = ledger.loc[confirm_mask, "p_cluster"] <= (ALPHA_BONF / M)

    # ---------- Family C: fs_parlay_legs NFL 0.80-0.95 (descriptive, no ROI/edge claim) ----------
    cols = ["leg_id", "season", "date", "gid", "player_key", "market", "side", "line",
            "alt_dist", "ask", "fair", "hit", "f_snap", "f_route", "f_target_share",
            "f_wopr", "f_rest", "f_abs_spread", "f_total",
            "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te"]
    fs = pd.read_parquet(os.path.join(INP, "fs_parlay_legs.parquet"),
                         filters=[("sport", "=", "NFL")], columns=cols)
    fs["game"] = fs["gid"].astype(str)
    fs["fold"] = fs["season"].map({"2023-24": 0, "2024-25": 1, "2025-26": 2}).astype(int)
    fs_hi = fs[(fs["ask"] >= 0.80) & (fs["ask"] < 0.95)].copy()
    fs_hi["price"] = fs_hi["ask"]
    fscols = {
        "position_QB": 'd["f_is_qb"]==1', "position_RB": 'd["f_is_rb"]==1',
        "position_WR": 'd["f_is_wr"]==1', "position_TE": 'd["f_is_te"]==1',
        "snap_lt0.5": 'd["f_snap"]<0.5', "snap_0.5_0.7": '(d["f_snap"]>=0.5)&(d["f_snap"]<0.7)',
        "snap_0.7_0.85": '(d["f_snap"]>=0.7)&(d["f_snap"]<0.85)', "snap_ge0.85": 'd["f_snap"]>=0.85',
        "route_lt0.25": 'd["f_route"]<0.25', "route_0.25_0.4": '(d["f_route"]>=0.25)&(d["f_route"]<0.4)',
        "route_0.4_0.55": '(d["f_route"]>=0.4)&(d["f_route"]<0.55)', "route_ge0.55": 'd["f_route"]>=0.55',
        "tgt_lt0.08": 'd["f_target_share"]<0.08', "tgt_0.08_0.15": '(d["f_target_share"]>=0.08)&(d["f_target_share"]<0.15)',
        "tgt_0.15_0.22": '(d["f_target_share"]>=0.15)&(d["f_target_share"]<0.22)', "tgt_ge0.22": 'd["f_target_share"]>=0.22',
        "wopr_lt0.2": 'd["f_wopr"]<0.2', "wopr_0.2_0.4": '(d["f_wopr"]>=0.2)&(d["f_wopr"]<0.4)',
        "wopr_0.4_0.6": '(d["f_wopr"]>=0.4)&(d["f_wopr"]<0.6)', "wopr_ge0.6": 'd["f_wopr"]>=0.6',
        "rest_4_short": 'd["f_rest"]<=4', "rest_le5": 'd["f_rest"]<=5', "rest_7": 'd["f_rest"]==7',
        "rest_ge10": 'd["f_rest"]>=10', "rest_ge13_bye": 'd["f_rest"]>=13',
        "abs_spread_le3": 'd["f_abs_spread"]<=3', "abs_spread_3_6": '(d["f_abs_spread"]>3)&(d["f_abs_spread"]<=6)',
        "abs_spread_6_10": '(d["f_abs_spread"]>6)&(d["f_abs_spread"]<=10)', "abs_spread_ge10": 'd["f_abs_spread"]>10',
        "total_lt42": 'd["f_total"]<42', "total_42_48": '(d["f_total"]>=42)&(d["f_total"]<=48)', "total_gt48": 'd["f_total"]>48',
        "side_NO": 'd["side"]=="NO"', "side_YES": 'd["side"]=="YES"',
        "market_rec_yds": 'd["market"]=="player_reception_yds"',
        "market_receptions": 'd["market"]=="player_receptions"',
        "market_rush_yds": 'd["market"]=="player_rush_yds"',
        "alt_line_gt0": 'd["alt_dist"]>0',
        "rest_le5_side_NO": '(d["f_rest"]<=5)&(d["side"]=="NO")',
        "rest_ge10_side_NO": '(d["f_rest"]>=10)&(d["side"]=="NO")',
        "abs_spread_ge10_NO": '(d["f_abs_spread"]>10)&(d["side"]=="NO")',
        "abs_spread_ge10_YES": '(d["f_abs_spread"]>10)&(d["side"]=="YES")',
        "total_gt48_NO": '(d["f_total"]>48)&(d["side"]=="NO")',
        "total_lt42_NO": '(d["f_total"]<42)&(d["side"]=="NO")',
        "snap_lt0.5_NO": '(d["f_snap"]<0.5)&(d["side"]=="NO")',
        "snap_ge0.85_NO": '(d["f_snap"]>=0.85)&(d["side"]=="NO")',
        "snap_ge0.85_YES": '(d["f_snap"]>=0.85)&(d["side"]=="YES")',
        "tgt_lt0.08_NO": '(d["f_target_share"]<0.08)&(d["side"]=="NO")',
        "tgt_ge0.22_NO": '(d["f_target_share"]>=0.22)&(d["side"]=="NO")',
        "WR_NO": '(d["f_is_wr"]==1)&(d["side"]=="NO")',
        "RB_NO": '(d["f_is_rb"]==1)&(d["side"]=="NO")',
        "TE_NO": '(d["f_is_te"]==1)&(d["side"]=="NO")',
    }
    rows_c = []
    for name, expr in fscols.items():
        mask = m_cond(fs_hi, expr)
        sub = fs_hi[mask]
        n = len(sub)
        if n == 0:
            continue
        hit = float(sub["hit"].mean())
        price = float(sub["ask"].mean())
        p, diff, n1, n0, C = cluster_p_two_sample(fs_hi, mask, "hit", "game")
        # season folds
        fold_parts = []
        valid = []
        for f, season in [(0, "2023-24"), (1, "2024-25"), (2, "2025-26")]:
            s_all = fs_hi[fs_hi["fold"] == f]
            s_g = s_all[mask.loc[s_all.index]]
            if len(s_g) >= 5:
                d_ = float(s_g["hit"].mean() - s_all["hit"].mean())
                valid.append((f, len(s_g), d_))
                fold_parts.append(f"F{f+1} n={len(s_g)} diff={d_*100:+.2f}pp")
            else:
                fold_parts.append(f"F{f+1} n={len(s_g)} (skip)")
        stable = False
        if len(valid) >= 2:
            stable = all((v[2] >= 0) == (diff >= 0) for v in valid) and min(abs(v[2]) for v in valid) >= 0.005
        rows_c.append(dict(
            family="C_fs_hi", universe="fs_parlay_legs_0.80_0.95", variant=name,
            n=n, hits=float(sub["hit"].sum()), hit=hit, price=price,
            edge_vs_comp=diff, wilson_lo=wilson(float(sub["hit"].sum()), n)[0],
            wilson_hi=wilson(float(sub["hit"].sum()), n)[1],
            games=int(sub["game"].nunique()), dates=int(sub["date"].nunique()),
            p_cluster=p, p_binom=np.nan, z_cluster=np.nan,
            fold_stable=stable, folds=f"{len(valid)}/3 valid",
            fold_detail="; ".join(fold_parts),
        ))
    ledger_c = pd.DataFrame(rows_c)
    ledger_c["bh_q_family"] = bh_qvalues(ledger_c["p_cluster"].tolist()) if len(ledger_c) else []

    # ---------- Family D: fs full main-line descriptive support ----------
    fs_all = fs.copy()
    fs_all["game"] = fs_all["gid"].astype(str)
    rows_d = []
    dcols = {
        "position_QB": fscols["position_QB"], "position_RB": fscols["position_RB"],
        "position_WR": fscols["position_WR"], "position_TE": fscols["position_TE"],
        "snap_lt0.5": fscols["snap_lt0.5"], "snap_0.5_0.7": fscols["snap_0.5_0.7"],
        "snap_0.7_0.85": fscols["snap_0.7_0.85"], "snap_ge0.85": fscols["snap_ge0.85"],
        "route_lt0.25": fscols["route_lt0.25"], "route_ge0.55": fscols["route_ge0.55"],
        "tgt_lt0.08": fscols["tgt_lt0.08"], "tgt_ge0.22": fscols["tgt_ge0.22"],
        "wopr_ge0.6": fscols["wopr_ge0.6"], "rest_le5": fscols["rest_le5"],
        "rest_ge10": fscols["rest_ge10"], "abs_spread_le3": fscols["abs_spread_le3"],
        "abs_spread_ge10": fscols["abs_spread_ge10"], "total_lt42": fscols["total_lt42"],
        "total_gt48": fscols["total_gt48"], "side_NO": fscols["side_NO"],
        "side_YES": fscols["side_YES"],
    }
    for name, expr in dcols.items():
        mask = m_cond(fs_all, expr)
        sub = fs_all[mask]
        n = len(sub)
        if n == 0:
            continue
        hit = float(sub["hit"].mean())
        price = float(sub["ask"].mean())
        p, diff, n1, n0, C = cluster_p_two_sample(fs_all, mask, "hit", "game")
        valid = []
        fp = []
        for f, season in [(0, "2023-24"), (1, "2024-25"), (2, "2025-26")]:
            s_all = fs_all[fs_all["fold"] == f]
            s_g = s_all[mask.loc[s_all.index]]
            if len(s_g) >= 5:
                d_ = float(s_g["hit"].mean() - s_all["hit"].mean())
                valid.append((f, len(s_g), d_))
                fp.append(f"F{f+1} n={len(s_g)} diff={d_*100:+.2f}pp")
            else:
                fp.append(f"F{f+1} n={len(s_g)} (skip)")
        stable = False
        if len(valid) >= 2:
            stable = all((v[2] >= 0) == (diff >= 0) for v in valid) and min(abs(v[2]) for v in valid) >= 0.005
        rows_d.append(dict(
            family="D_fs_all", universe="fs_parlay_legs_all", variant=name,
            n=n, hits=float(sub["hit"].sum()), hit=hit, price=price,
            edge_vs_comp=diff, wilson_lo=wilson(float(sub["hit"].sum()), n)[0],
            wilson_hi=wilson(float(sub["hit"].sum()), n)[1],
            games=int(sub["game"].nunique()), dates=int(sub["date"].nunique()),
            p_cluster=p, p_binom=np.nan, z_cluster=np.nan,
            fold_stable=stable, folds=f"{len(valid)}/3 valid",
            fold_detail="; ".join(fp),
        ))
    ledger_d = pd.DataFrame(rows_d)
    ledger_d["bh_q_family"] = bh_qvalues(ledger_d["p_cluster"].tolist()) if len(ledger_d) else []

    # ---------- select frozen candidates ----------
    cand_rows = []
    for fam in ["A_real_band", "B_kalshi85_95"]:
        fl = ledger[ledger["family"] == fam].copy()
        fl = fl[fl["n"] >= 15].copy()
        if fl.empty:
            continue
        fl["abs_edge"] = fl["edge"].abs()
        # union: BH pass + fold stable, OR top 15 by |edge| with fold stable
        top = fl.sort_values("abs_edge", ascending=False).head(15)
        keep = set(top["variant"])
        bh_pass = fl[(fl["bh_q_family"] <= QUANT) & (fl["fold_stable"])]
        keep |= set(bh_pass["variant"])
        sel = fl[fl["variant"].isin(keep)].sort_values("abs_edge", ascending=False)
        for _, r in sel.iterrows():
            cand_rows.append({
                "family": r["family"], "variant": r["variant"],
                "discovery_n": int(r["n"]), "discovery_hit": float(r["hit"]),
                "discovery_price": float(r["price"]), "discovery_edge": float(r["edge"]),
                "discovery_p_cluster": float(r["p_cluster"]) if np.isfinite(r["p_cluster"]) else None,
                "discovery_p_binom": float(r["p_binom"]) if np.isfinite(r["p_binom"]) else None,
                "bh_q_family": float(r["bh_q_family"]) if np.isfinite(r["bh_q_family"]) else None,
                "bh_q_combined": float(r["bh_q_combined"]) if np.isfinite(r.get("bh_q_combined", np.nan)) else None,
                "bh_pass_family": bool(r["bh_q_family"] <= QUANT) if np.isfinite(r["bh_q_family"]) else False,
                "bonf_pass": bool(r.get("bonf_pass", False)),
                "fold_stable": bool(r["fold_stable"]), "folds": r["fold_detail"],
                "direction": "keep" if r["edge"] > 0 else "avoid",
                "rule_expr": dict(A_VARIANTS + B_VARIANTS)[r["variant"]],
            })
    frozen = {"family_M_confirmatory": M, "bh_q": QUANT, "bonferroni_alpha": ALPHA_BONF / M,
              "candidates": cand_rows}

    # save
    ledger_out = ledger.copy()
    for c in ["family", "universe", "variant"]:
        ledger_out[c] = ledger_out[c].astype(str)
    ledger_out.to_csv(os.path.join(HERE, "variant_ledger_real2026.csv"), index=False)
    ledger_c.to_csv(os.path.join(HERE, "variant_ledger_fs_hi.csv"), index=False)
    ledger_d.to_csv(os.path.join(HERE, "variant_ledger_fs_all.csv"), index=False)
    with open(os.path.join(HERE, "discovery_diagnostics.json"), "w") as f:
        json.dump(diag, f, indent=1, default=str)
    with open(os.path.join(HERE, "frozen_rules.json"), "w") as f:
        json.dump(frozen, f, indent=1, default=str)

    # concise print
    print("DIAG", json.dumps({k: diag[k] for k in ['rows_total', 'kalshi85_95_n', 'real_band_n',
          'real_band_discovery', 'real_band_holdout', 'schedule_join_missing', 'team_missing',
          'rest_missing', 'spread_missing', 'prior_known_share', 'prior_known_share_kalshi',
          'prior_known_share_real_band', 'prior_known_share_holdout', 'A_fold_sizes', 'B_fold_sizes']}, default=str))
    print("BASELINES", json.dumps({k: diag[k] for k in ['A_baseline', 'B_baseline', 'HOLD_baseline']}))
    print("M confirmatory", M,
          "BH passes A:", int((ledger[ledger.family=='A_real_band']['bh_q_family']<=QUANT).sum()),
          "B:", int((ledger[ledger.family=='B_kalshi85_95']['bh_q_family']<=QUANT).sum()),
          "combined:", int((ledger.loc[ledger['family'].isin(['A_real_band','B_kalshi85_95']), 'bh_q_combined']<=QUANT).sum()))
    print("C candidates top by |diff|:")
    if len(ledger_c):
        print(ledger_c.reindex(ledger_c['edge_vs_comp'].abs().sort_values(ascending=False).index)[
            ['variant','n','hit','price','edge_vs_comp','p_cluster','fold_stable']].head(12).to_string(index=False))
    print("A/B top by |edge|:")
    print(ledger.reindex(ledger['edge'].abs().sort_values(ascending=False).index)[
        ['family','variant','n','hit','price','edge','p_cluster','bh_q_family','fold_stable']].head(20).to_string(index=False))
    print("Frozen candidates:", len(cand_rows))


if __name__ == "__main__":
    main()
