#!/usr/bin/env python3
"""MR-90 independent check of FBQ-769 NFL key-number KEY_GAUSS. See PREREG.md (commit 5076e0628).
Read-only on inputs. Memory-lean."""
import json, math, os
import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = "/workspace/master-betting"
OUT = os.path.dirname(os.path.abspath(__file__))
NFL_KEYS = (2, 3, 4, 6, 7, 8, 10, 11, 13, 14, 17)
B = 2000
SEED = 20261226
EDGE_MIN = 0.01

def fee_ceil(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0

g = pd.read_csv(f"{ROOT}/data/raw/nfl_games.csv")
for c in ["home_score", "away_score", "spread_line", "total_line"]:
    g[c] = pd.to_numeric(g[c], errors="coerce")
g["season"] = pd.to_numeric(g["season"], errors="coerce")
g["date_et"] = g["gameday"].astype(str).str[:10]
x = g[(g["season"].between(2020, 2026)) & (g["game_type"] == "REG") & g["home_score"].notna()
      & g["away_score"].notna() & g["spread_line"].notna() & g["total_line"].notna()].copy()
x = x[~x["date_et"].isin({"2026-11-28", "2026-11-29"})].copy()
x["home_margin"] = x["home_score"] - x["away_score"]
x["espn"] = x["espn"].astype(str)
res = {"nfl_rows_by_season": {str(int(k)): int(v) for k, v in x.groupby("season").size().items()}}

s = x[x["season"].between(2023, 2025)]
res["anchor_sign"] = {
    "n": int(len(s)),
    "sd_margin_minus_spread": float(np.std(s["home_margin"] - s["spread_line"])),
    "sd_margin_plus_spread": float(np.std(s["home_margin"] + s["spread_line"])),
    "corr_spread_home_margin": float(s[["spread_line", "home_margin"]].corr().iloc[0, 1]),
    "corr_spread_home_moneyline": float(s[["spread_line", "home_moneyline"]].corr().iloc[0, 1]),
}

def fit_gauss(tr, sign):
    a = sign * tr["spread_line"].to_numpy(float)
    y = tr["home_margin"].to_numpy(float)
    r = y - a
    return {"bias": float(np.mean(r)), "sigma": max(float(np.std(r, ddof=0)), 0.5)}

def fit_key(tr, sign, alpha=10.0):
    gg = fit_gauss(tr, sign)
    anc = sign * tr["spread_line"].to_numpy(float)
    y = tr["home_margin"].to_numpy(float)
    theta = {}
    for k in NFL_KEYS:
        obs = float(np.sum(np.abs(np.rint(y)) == k))
        e = 0.0
        for m in (k, -k):
            e += float(np.clip(norm.cdf((m + 0.5 - anc - gg["bias"]) / gg["sigma"]) - norm.cdf((m - 0.5 - anc - gg["bias"]) / gg["sigma"]), 0, None).sum())
        theta[k] = float(np.clip(math.log((obs + alpha) / (e + alpha)), -0.6, 0.6))
    return {"gauss": gg, "theta": theta}

def pred(df, sign, models, anchor_override=None):
    line = df["line"].to_numpy(float); d = df["direction"].to_numpy(int)
    anc = anchor_override if anchor_override is not None else sign * df["spread_line"].to_numpy(float)
    gg = models["gauss"]
    mu = d * (anc + gg["bias"])
    b1 = np.clip(norm.sf((line - mu) / gg["sigma"]), 1e-6, 1 - 1e-6)
    grid = np.arange(-80, 81)
    pk = np.empty(len(df))
    for i in range(len(df)):
        a = anc[i] + gg["bias"]
        pmf = norm.cdf((grid + 0.5 - a) / gg["sigma"]) - norm.cdf((grid - 0.5 - a) / gg["sigma"])
        w = np.ones_like(pmf)
        for k in NFL_KEYS:
            if abs(models["theta"].get(k, 0)) > 1e-12:
                w[np.abs(grid) == k] = math.exp(models["theta"][k])
        pmf = np.clip(pmf * w, 0, None); pmf /= max(pmf.sum(), 1e-12)
        pk[i] = pmf[grid > line[i] + 1e-9].sum() if d[i] >= 0 else pmf[(-grid) > line[i] + 1e-9].sum()
    return b1, np.clip(pk, 1e-6, 1 - 1e-6)

def alt_rows(games):
    rows = []
    for r in games.itertuples(index=False):
        for ln in np.arange(0.5, 17.6, 1.0):
            for dd in (1, -1):
                rows.append((str(r.game_id), r.date_et, float(ln), dd, 1.0 if dd * r.home_margin > ln else 0.0, float(r.spread_line)))
    return pd.DataFrame(rows, columns=["gid", "date_et", "line", "direction", "y", "spread_line"])

def brier(y, p):
    return float(np.mean((p - y) ** 2))

def ll(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p))))

def cluster_boot(vals_num, clusters, B=B, seed=SEED):
    """CI for mean of vals_num, resampling clusters. Returns percentile CI and one-sided p (share of boot means >= 0 if observed < 0)."""
    rng = np.random.default_rng(seed)
    uc, inv = np.unique(clusters, return_inverse=True)
    sums = np.bincount(inv, weights=vals_num); cnts = np.bincount(inv)
    n = len(uc)
    out = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, n, n)
        out[b] = sums[idx].sum() / cnts[idx].sum()
    obs = float(np.mean(vals_num))
    p_ge0 = float(np.mean(out >= 0)); p_le0 = float(np.mean(out <= 0))
    return {"d": obs, "ci95": [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))],
            "boot_share_ge0": p_ge0, "boot_share_le0": p_le0, "n_clusters": int(n)}

def cmp(y, pm, pb, gid, date):
    dn = (pm - y) ** 2 - (pb - y) ** 2
    return {"brier_model": brier(y, pm), "brier_base": brier(y, pb), "ll_model": ll(y, pm), "ll_base": ll(y, pb),
            "gid": cluster_boot(dn, gid), "date": cluster_boot(dn, date)}

folds = {}
for fold, trs, tes in (("F1", [2023], 2024), ("F2", [2023, 2024], 2025)):
    tr = x[x["season"].isin(trs)]; te = x[x["season"] == tes]
    alts = alt_rows(te)
    y = alts["y"].to_numpy(float); gid = alts["gid"].to_numpy(); date = alts["date_et"].to_numpy()
    fr = {"n_train": int(len(tr)), "n_test": int(len(te)), "n_alt_rows": int(len(alts))}
    for label, sign in (("as_coded_anchor_neg", -1.0), ("sign_corrected_anchor_pos", 1.0)):
        mk = fit_key(tr, sign)
        b1, pk = pred(alts, sign, mk)
        fr[label] = {"gauss": mk["gauss"], "theta": {str(k): round(v, 4) for k, v in mk["theta"].items()},
                     "brier_B1": brier(y, b1), "brier_KEY": brier(y, pk),
                     "KEY_vs_B1": cmp(y, pk, b1, gid, date)}
    folds[fold] = fr
res["folds"] = folds

# ---- Real Kalshi F3 quotes ----
import duckdb
con = duckdb.connect()
con.execute("SET threads=2")
q = """
WITH base AS (
  SELECT *,
    CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
    ROW_NUMBER() OVER (PARTITION BY ticker, side
      ORDER BY ABS(minutes_to_tip - 30), minutes_to_tip DESC, snapshot_ts_utc) AS rn
  FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet')
  WHERE series='KXNFLSPREAD' AND pregame=true AND ask_valid=true
    AND minutes_to_tip BETWEEN 5 AND 240
), q AS (
  SELECT ticker, MAX(event_ticker) event_ticker, MAX(kalshi_title) kalshi_title,
         MAX(line) line, MAX(sd) sd, MAX(game_id) game_id, MAX(game_start_utc) game_start_utc,
         MAX(CASE WHEN side='yes' THEN yes_bid END) yes_bid,
         MAX(CASE WHEN side='yes' THEN yes_ask END) yes_ask,
         MAX(CASE WHEN side='yes' THEN no_bid END) no_bid,
         MAX(CASE WHEN side='yes' THEN no_ask END) no_ask
  FROM base WHERE rn=1 GROUP BY ticker
) SELECT * FROM q
"""
import os as _os
_os.chdir(ROOT)
df = con.execute(q).df(); con.close()
for c in ["yes_bid", "yes_ask", "no_bid", "no_ask", "line"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")
raw = len(df)
df = df[((df["yes_ask"] - df["yes_bid"]) <= 0.05 + 1e-9) & ((df["no_ask"] - df["no_bid"]) <= 0.05 + 1e-9)].copy()
for c in ["yes_bid", "yes_ask", "no_bid", "no_ask"]:
    df = df[df[c].notna() & (df[c] > 0) & (df[c] < 1)]
df["mid_yes"] = (df["yes_bid"] + df["yes_ask"]) / 2.0
df["ds"] = pd.to_datetime(df["sd"]).dt.strftime("%Y-%m-%d")
df["game_id"] = df["game_id"].astype(str)
ng = x.copy()
df = df.merge(ng[["espn", "home_team", "away_team", "home_margin", "spread_line"]].drop_duplicates("espn"),
              left_on="game_id", right_on="espn", how="left")
alias = {"LA": ["LAR", "LA"], "WSH": ["WAS", "WSH"], "JAX": ["JAC", "JAX"]}
def side_from_row(r):
    code = "".join(ch for ch in str(r.ticker).split("-")[-1] if ch.isalpha())
    ht, at = str(r.home_team), str(r.away_team)
    if code in alias.get(ht, [ht]):
        return 1
    if code in alias.get(at, [at]):
        return -1
    return 0
df["direction"] = df.apply(side_from_row, axis=1)
df["y"] = np.where(df["direction"].to_numpy() * df["home_margin"].to_numpy(float) > df["line"].to_numpy(float), 1.0, 0.0)
df.loc[~np.isfinite(pd.to_numeric(df["home_margin"], errors="coerce")), "y"] = np.nan
df = df[df["direction"] != 0].copy()
df = df[df["spread_line"].notna() & df["y"].notna() & ~df["ds"].isin({"2026-11-28", "2026-11-29"})].copy()
df = df[df["ds"] < "2026-12-26"].copy()
f3 = {"raw_rows": int(raw), "rows": int(len(df)), "games": int(df["game_id"].nunique()), "dates": int(df["ds"].nunique()),
      "date_min": str(df["ds"].min()), "date_max": str(df["ds"].max())}

train = x[x["season"].between(2023, 2025)]
y = df["y"].to_numpy(float); gid = df["game_id"].to_numpy(); date = df["ds"].to_numpy()
mid = df["mid_yes"].to_numpy(float)
preds = {"KALSHI_MID": mid}
for label, sign in (("as_coded", -1.0), ("sign_corrected", 1.0)):
    mk = fit_key(train, sign)
    b1, pk = pred(df, sign, mk)
    preds[f"B1_{label}"] = b1; preds[f"KEY_{label}"] = pk
    f3[f"fit_{label}"] = {"gauss": mk["gauss"], "theta": {str(k): round(v, 4) for k, v in mk["theta"].items()}}
f3["scores"] = {k: {"brier": brier(y, p), "logloss": ll(y, p)} for k, p in preds.items()}
f3["comparisons"] = {}
for m, b in (("KEY_as_coded", "KALSHI_MID"), ("KEY_sign_corrected", "KALSHI_MID"), ("B1_sign_corrected", "KALSHI_MID"),
             ("KEY_sign_corrected", "B1_sign_corrected"), ("KEY_as_coded", "B1_as_coded"), ("B1_as_coded", "KALSHI_MID")):
    f3["comparisons"][f"{m} vs {b}"] = cmp(y, preds[m], preds[b], gid, date)

# market-anchored variant: use Kalshi-implied? not preregistered; skip.

def roi(p, ya, na, y):
    fy = fee_ceil(ya); fn = fee_ceil(na)
    ey = p - ya - fy; en = (1 - p) - na - fn
    cy = ey >= en
    edge = np.where(cy, ey, en)
    m = np.isfinite(edge) & (edge > EDGE_MIN)
    price = np.where(cy, ya, na)[m]; fee = np.where(cy, fy, fn)[m]
    won = np.where(cy, y, 1 - y)[m]
    prof = won - price - fee; cost = price + fee
    return m, prof, cost, won

ya = df["yes_ask"].to_numpy(float); na = df["no_ask"].to_numpy(float)
f3["roi"] = {}
for k in ("B1_as_coded", "KEY_as_coded", "B1_sign_corrected", "KEY_sign_corrected"):
    m, prof, cost, won = roi(preds[k], ya, na, y)
    if m.sum() == 0:
        f3["roi"][k] = {"n_trades": 0}; continue
    r_obs = float(prof.sum() / cost.sum())
    # clustered bootstrap of ROI by game
    rng = np.random.default_rng(SEED)
    gg = gid[m]; uc, inv = np.unique(gg, return_inverse=True)
    ps = np.bincount(inv, weights=prof); cs = np.bincount(inv, weights=cost)
    bs = []
    for b in range(B):
        idx = rng.integers(0, len(uc), len(uc))
        bs.append(ps[idx].sum() / cs[idx].sum())
    f3["roi"][k] = {"n_trades": int(m.sum()), "n_games": int(len(uc)), "roi": r_obs,
                    "ci95_gid": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
                    "win_rate": float(np.mean(won))}
res["f3"] = f3
json.dump(res, open(os.path.join(OUT, "fbq769_check_results.json"), "w"), indent=1)
print(json.dumps(res, indent=1))
