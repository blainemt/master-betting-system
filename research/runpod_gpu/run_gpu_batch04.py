#!/usr/bin/env python3
"""Runpod GPU Batch 04: Teammate-injury / vacated-usage + blowout-minutes / pace-mismatch
GPU regime modeling, plus a 10M-trial CUDA Kalshi 5x4 Floor-Test Grid & portfolio
correlation optimizer.  Research only.

Reads ONLY safe exported research files (parquet / jsonl) from --data-dir. Never touches
production databases or live models. Core 6 sports only (NBA, NFL, NHL, NCAAB [shadow-only],
NCAAF, MLB).

Stage A  Leak-free regime features (blowout risk, favorite/underdog, total-vs-spread, usage /
         starter proxies, alt-line distance from prior mean, rest / b2b / schedule density,
         teammate-absence / vacated-usage proxies from prior lineup shifts), expanding monthly
         walk-forward: GPU XGBoost, GPU CatBoost, CPU LightGBM (never probes LightGBM CUDA),
         PyTorch residual net (learns correction to market logit; cosine LR + dropout).
         Evaluation by blowout regime x favorite/underdog x YES/NO x PROT/non-PROT on
         walk-forward OOS and the 2026-27 forward holdout; game- & date-clustered t-stats,
         Brier / log-loss deltas vs market ask, EV deltas, hardened promotion gate.
Stage B  10,000,000 CUDA trials: 5 targets (50/100/250/500/1000x) x 5 model floors
         (70/75/80/85/90%) x Batch 03 empirical correlation regimes x Student-t df
         (3, 5, 8, inf) x calibration-mispricing stress (0, -2, -4, -6 pp) x leg-probability
         heterogeneity; ticket sizing, max legs per game, sport-mix diversification,
         drawdown and time-to-hit over 30- and 180-day horizons.
Stage C  batch04_blowout_usage_parlay_opt_report.json / .md
"""
import argparse, json, math, os, sys, time, warnings, traceback, glob
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

T0 = time.time()

def rss():
    try:
        for l in open("/proc/self/status"):
            if l.startswith("VmRSS"): return int(l.split()[1]) // 1024
    except Exception:
        return -1

def log(*a):
    print(f"[{time.time()-T0:8.1f}s] [rss {rss()}MB]", *a, flush=True)

CORE = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
SHADOW = {"NCAAB"}
MARKET_NORM = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"}
PROP_MARKETS = {"pts", "reb", "ast", "tpm", "points", "rebounds", "assists", "threes", "steals", "blocks",
                "steals_blocks", "player_reception_yds", "player_receptions", "player_rush_yds",
                "player_points", "player_shots_on_goal", "goals"}
FEE_K = 0.07

def clip(p, lo=1e-4, hi=1 - 1e-4):
    return np.clip(np.asarray(p, dtype=np.float64), lo, hi)

def logit(p):
    p = clip(p); return np.log(p / (1 - p))

def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.asarray(x, float)))

def brier(y, p):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))

def logloss(y, p):
    p = clip(p); y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def fee_of(ask):
    a = np.asarray(ask, float); return FEE_K * a * (1 - a)

def clustered_t(v, groups):
    """t-stat of mean(v) with cluster-robust SE (cluster sums of residuals)."""
    v = np.asarray(v, float); groups = np.asarray(groups)
    ok = np.isfinite(v)
    v, groups = v[ok], groups[ok]
    n = len(v)
    if n < 3:
        return {"n": int(n), "clusters": 0, "mean": None, "t": None, "p_one": None}
    m = v.mean()
    s = pd.Series(v - m).groupby(pd.Series(groups).astype(str).values).sum().values
    G = len(s)
    if G < 2:
        return {"n": int(n), "clusters": int(G), "mean": round(float(m), 5), "t": None, "p_one": None}
    var = (s ** 2).sum() * (G / (G - 1.0)) / (n ** 2)
    se = math.sqrt(var) if var > 0 else float("nan")
    t = m / se if se and np.isfinite(se) and se > 0 else float("nan")
    from scipy.stats import t as tdist
    p_one = float(tdist.sf(t, G - 1)) if np.isfinite(t) else None
    return {"n": int(n), "clusters": int(G), "mean": round(float(m), 5),
            "se": round(float(se), 5) if np.isfinite(se) else None,
            "t": round(float(t), 3) if np.isfinite(t) else None,
            "p_one": p_one}

def _jd(o):
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.bool_,)): return bool(o)
    if isinstance(o, (pd.Timestamp,)): return str(o)
    if isinstance(o, float) and not np.isfinite(o): return None
    if isinstance(o, np.ndarray): return o.tolist()
    return str(o)

def jdump(obj, path):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1, default=_jd)
    os.replace(tmp, path)

def bh_qvalues(p):
    p = np.asarray(p, float); n = len(p)
    q = np.full(n, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0: return q
    idx = np.where(ok)[0]; pp = p[idx]; m = len(pp)
    order = np.argsort(pp)
    ranked = pp[order] * m / (np.arange(m) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m); out[order] = np.minimum(ranked, 1.0)
    q[idx] = out
    return q

# ----------------------------------------------------------------------------- loading
BASE_NUM = ["line", "alt_dist", "f_mean", "f_sd", "f_z", "f_min_mean", "f_min_sd", "f_pct_min24",
            "f_pct_min20", "f_prior_over", "f_rest_days", "f_b2b", "f_three_in_four", "f_travel",
            "f_tz", "f_opp_b2b", "f_pace", "f_dvp", "f_p_pf36", "f_blowout", "f_blowout_rate",
            "f_n_prior", "f_line_vs_modal", "f_ewm5_stat", "f_ewm5_usage", "f_target_share", "f_wopr",
            "f_route", "f_snap", "f_spread", "f_total", "f_implied", "f_abs_spread", "f_rest",
            "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te", "f_toi", "f_pp_toi", "f_pp_share", "f_shifts",
            "f_rate_prior", "f_toi_trend", "f_backup", "f_close_ml", "f_close_tot", "f_team_gf10",
            "f_team_ga10", "f_opp_team_gf10", "f_opp_team_ga10", "f_p_model", "f_p_market",
            "f_tempo", "f_pred_tempo", "f_neutral"]
KEEP_ID = ["sport", "season", "date", "gid", "entity", "player_key", "market", "side", "line", "alt_dist",
           "ask", "fair", "hit", "price_source"]

def _std(df):
    for c in ["sport", "market", "side"]:
        if c in df: df[c] = df[c].astype(str)
    df["sport"] = df["sport"].str.upper().replace({"CBB": "NCAAB", "CFB": "NCAAF"})
    df["market"] = df["market"].replace(MARKET_NORM)
    df["side"] = df["side"].str.upper()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    try:
        if df["date"].dt.tz is not None: df["date"] = df["date"].dt.tz_localize(None)
    except Exception:
        pass
    return df

def load_sources(dd):
    import pyarrow.parquet as pq
    src = {}
    p = lambda n: os.path.join(dd, n)
    names = pq.ParquetFile(p("fs_parlay_legs.parquet")).schema.names
    keep = [c for c in names if c in set(BASE_NUM + KEEP_ID)]
    legs = _std(pd.read_parquet(p("fs_parlay_legs.parquet"), columns=keep))
    legs["gid_raw"] = legs["gid"].astype(str)
    legs["gid"] = legs["sport"] + "|" + legs["gid_raw"]
    legs["player_key"] = legs["player_key"].astype(str)
    legs["source"] = "fs_parlay_legs"
    legs["real_ask"] = True
    legs = legs[legs.sport.isin(CORE) & legs.hit.notna() & legs.ask.notna() & legs.date.notna()].copy()
    src["legs"] = legs
    log("fs_parlay_legs", legs.shape, legs.sport.value_counts().to_dict())

    fw = _std(pd.read_parquet(p("fs_parlay_forward_legs.parquet")))
    fw["gid_raw"] = fw["gid"].astype(str)
    fw["gid"] = fw["sport"] + "|F|" + fw["gid_raw"]
    fw["player_key"] = fw["player_key"].astype(str)
    fw["source"] = "forward_2026_27"
    fw["real_ask"] = fw["price_source"].astype(str).eq("kalshi_ask") if "price_source" in fw else True
    fw = fw[fw.sport.isin(CORE) & fw.hit.notna() & fw.ask.notna() & fw.date.notna()].copy()
    src["forward"] = fw
    log("forward", fw.shape, fw.sport.value_counts().to_dict())

    m = pd.read_parquet(p("mlb_wf_legs.parquet"))
    parts = m["g"].astype(str).str.split("|")
    mlb = pd.DataFrame({
        "sport": "MLB", "date": pd.to_datetime(parts.str[0]), "gid": "MLB|" + m["g"].astype(str),
        "gid_raw": m["g"].astype(str), "entity": "mlb_" + m["c"].astype(str), "player_key": "mlb_" + m["c"].astype(str),
        "market": "mlb_" + m["c"].astype(str), "side": "YES", "line": np.nan, "alt_dist": np.nan,
        "ask": m["p0"].astype(float), "fair": m["p0"].astype(float), "hit": m["y"].astype(float),
        "f_p_model": m["p1"].astype(float), "season": m["s"].astype(str),
        "price_source": "mlb_wf_p0_" + m["bk"].astype(str), "source": "mlb_wf_legs", "real_ask": False})
    # NOTE: g encodes the final score (date|team|runs|runs) -> gid only, never a feature (leak).
    src["mlb"] = mlb[mlb.hit.notna() & mlb.ask.notna()].copy()
    log("mlb", src["mlb"].shape)

    n = pd.read_parquet(p("ncaaf_oof.parquet"))
    nc = pd.DataFrame({
        "sport": "NCAAF", "date": pd.to_datetime(n["sd"]), "gid": "NCAAF|" + n["e"].astype(str),
        "gid_raw": n["e"].astype(str), "entity": n["id"].astype(str), "player_key": n["id"].astype(str),
        "market": "ncaaf_" + n["mk"].astype(str) + "_" + n["rg"].astype(str), "side": "YES",
        "line": n["k"].astype(float), "alt_dist": np.nan, "ask": n["p0"].astype(float),
        "fair": n["p0"].astype(float), "hit": n["y"].astype(float), "f_p_model": n["p1"].astype(float),
        "f_mean": n["mu"].astype(float), "season": "2026", "price_source": "ncaaf_oof_p0_" + n["grp"].astype(str),
        "source": "ncaaf_oof", "real_ask": False})
    src["ncaaf"] = nc[nc.hit.notna() & nc.ask.notna()].copy()
    log("ncaaf", src["ncaaf"].shape)

    hp = p("fs_nhl_dataset.parquet")
    cols = ["gid", "pid", "team", "opp", "date", "season", "toi_prior", "n_prior"]
    have = set(pq.ParquetFile(hp).schema.names)
    src["nhl_ds"] = pd.read_parquet(hp, columns=[c for c in cols if c in have])
    src["nhl_ds"]["date"] = pd.to_datetime(src["nhl_ds"]["date"])
    log("nhl_ds", src["nhl_ds"].shape)
    return src

# ----------------------------------------------------------------------------- regime features
def blowout_bucket(x):
    x = np.asarray(x, float)
    out = np.full(len(x), "unknown", dtype=object)
    f = np.isfinite(x)
    out[f & (x < 4)] = "lt4"
    out[f & (x >= 4) & (x < 9)] = "4_8.5"
    out[f & (x >= 9) & (x < 14)] = "9_13.5"
    out[f & (x >= 14)] = "14plus"
    return out

def lineup_vacated(pg, usage_col, group_cols, window=5, min_appear=3):
    """pg: one row per (group, date, player) with a PRIOR-only usage column.
    For each (group, date): regulars = players appearing in >= min_appear of the group's previous
    `window` games; vacated = sum of their prior usage if absent from today's listing.
    Strictly uses games before the current date."""
    pg = pg.dropna(subset=["date"]).copy()
    pg["player"] = pg["player"].astype(str)
    recs = []
    for key, g in pg.groupby(group_cols, sort=False):
        by_date = {d: sub for d, sub in g.groupby("date")}
        dates = sorted(by_date)
        hist = []
        for d in dates:
            sub = by_date[d]
            present = set(sub["player"])
            prev = hist[-window:]
            vac = 0.0; nabs = 0; nreg = 0
            if len(prev) >= 2:
                cnt = {}; us = {}
                for dct in prev:
                    for pl, u in dct.items():
                        cnt[pl] = cnt.get(pl, 0) + 1
                        us.setdefault(pl, []).append(u)
                need = min(min_appear, len(prev))
                for pl, c in cnt.items():
                    if c >= need:
                        nreg += 1
                        if pl not in present:
                            nabs += 1
                            arr = np.asarray(us[pl], float)
                            uu = np.nanmean(arr) if np.isfinite(arr).any() else 0.0
                            vac += float(uu)
            lu = sub[usage_col].astype(float).values if usage_col in sub else np.ones(len(sub))
            listed_usage = float(np.nansum(lu))
            k = key if isinstance(key, tuple) else (key,)
            recs.append(tuple(k) + (d, len(present), vac, nabs, nreg, listed_usage, len(prev)))
            hist.append(dict(zip(sub["player"], lu)))
    cols = list(group_cols) + ["date", "lu_n_listed", "lu_vacated", "lu_n_absent_reg", "lu_n_reg", "lu_listed_usage", "lu_hist_games"]
    return pd.DataFrame(recs, columns=cols)

def lineup_vacated_colisting(pg, usage_col, lookback=8, min_hist=3, frac=0.6):
    """Game listings pool both teams and carry no team labels (NBA/NFL prop legs).
    Teammate proxy: q is a teammate of p if q was co-listed with p in >= frac of p's previous
    `lookback` listed games (>= min_hist). Vacated for a game = prior usage of distinct
    teammate-proxy players of today's listed players who are absent from today's listing.
    Uses only games strictly before the current date. Returns one row per gid."""
    pg = pg.dropna(subset=["date"]).copy()
    pg["player"] = pg["player"].astype(str)
    games = pg.groupby("gid").agg(date=("date", "min")).reset_index().sort_values(["date", "gid"])
    members = {g: dict(zip(sub["player"], sub[usage_col].astype(float))) for g, sub in pg.groupby("gid")}
    hist = {}  # player -> list of sets (chronological)
    recs = []
    for _, r in games.iterrows():
        g = r.gid
        present = members[g]
        pset = set(present)
        absent = {}
        for p in pset:
            h = hist.get(p, [])
            if len(h) < min_hist:
                continue
            recent = h[-lookback:]
            cnt = {}
            for s in recent:
                for q in s:
                    if q != p:
                        cnt[q] = cnt.get(q, 0) + 1
            need = max(2, frac * len(recent))
            recent2 = set().union(*recent[-2:]) if recent else set()
            for q, c in cnt.items():
                # sudden absence: teammate-proxy listed with p in >= frac of recent games AND in one of p's last 2 listings
                if c >= need and q not in pset and q in recent2:
                    absent.setdefault(q, []).append(c)
        # usage of absent players: last known usage from their own history listings
        vac = 0.0
        for q in absent:
            u = last_usage.get(q, np.nan)
            if np.isfinite(u):
                vac += float(u)
        listed_usage = float(np.nansum(np.asarray(list(present.values()), float)))
        recs.append((g, r.date, len(pset), vac, len(absent), listed_usage))
        for p, u in present.items():
            hist.setdefault(p, []).append(pset)
            if np.isfinite(u):
                last_usage[p] = float(u)
    return pd.DataFrame(recs, columns=["gid", "date", "lu_n_listed", "lu_vacated", "lu_n_absent_reg", "lu_listed_usage"])

last_usage = {}

def build_lineup_features(src, cache_path):
    if os.path.exists(cache_path):
        import pickle
        with open(cache_path, "rb") as f:
            out = pickle.load(f)
        log("lineup features loaded from checkpoint", cache_path)
        return out
    out = {}
    legs = src["legs"]
    for sport, ucol in [("NBA", "f_min_mean"), ("NFL", "f_ewm5_usage")]:
        x = legs[legs.sport == sport][["gid", "date", "player_key", ucol]].drop_duplicates(["gid", "player_key"])
        x = x.rename(columns={"player_key": "player"})
        last_usage.clear()
        lf = lineup_vacated_colisting(x, ucol)
        out[sport] = lf
        log(f"lineup proxy {sport}: games {len(lf)}, mean vacated {lf.lu_vacated.mean():.3f}, mean absent regulars {lf.lu_n_absent_reg.mean():.3f}")
    h = src["nhl_ds"].copy()
    h["gid"] = h["gid"].astype(str)
    h = h.rename(columns={"pid": "player"})
    h["player"] = h["player"].astype(str)
    team_lf = lineup_vacated(h[["team", "gid", "date", "player", "toi_prior"]].drop_duplicates(["gid", "player"]), "toi_prior", ["team"], window=6, min_appear=3)
    td = h[["gid", "team", "date"]].drop_duplicates()
    team_lf = team_lf.merge(td, on=["team", "date"], how="left")
    g = team_lf.groupby("gid").agg(nhl_vacated_total=("lu_vacated", "sum"), nhl_absent_reg_total=("lu_n_absent_reg", "sum"),
                                   nhl_vacated_max=("lu_vacated", "max")).reset_index()
    out["NHL_game"] = g
    log(f"lineup NHL: team-games {len(team_lf)}, games {len(g)}, mean vacated TOI total {g.nhl_vacated_total.mean():.2f}")
    import pickle
    with open(cache_path + ".tmp", "wb") as f:
        pickle.dump(out, f)
    os.replace(cache_path + ".tmp", cache_path)
    return out

def attach_lineup(df, lf):
    df = df.copy()
    for c in ["lu_vacated", "lu_n_absent_reg", "lu_n_listed", "lu_listed_usage"]:
        df[c] = np.nan
    for sport in ["NBA", "NFL"]:
        if sport not in lf: continue
        sub = lf[sport].drop_duplicates("gid").set_index("gid")
        m = (df.sport == sport) & df.source.eq("fs_parlay_legs")
        for c in ["lu_vacated", "lu_n_absent_reg", "lu_n_listed", "lu_listed_usage"]:
            df.loc[m, c] = df.loc[m, "gid"].map(sub[c]).astype(float).values
    g = lf["NHL_game"].copy(); g["gid"] = "NHL|" + g["gid"].astype(str)
    g = g.drop_duplicates("gid").set_index("gid")
    m = (df.sport == "NHL") & df.source.eq("fs_parlay_legs")
    df.loc[m, "lu_vacated"] = df.loc[m, "gid"].map(g["nhl_vacated_total"]).astype(float).values
    df.loc[m, "lu_n_absent_reg"] = df.loc[m, "gid"].map(g["nhl_absent_reg_total"]).astype(float).values
    return df

def add_regime_features(df):
    df = df.copy()
    ask = df["ask"].astype(float); df["ask"] = ask
    fair = df["fair"].astype(float) if "fair" in df else ask
    df["fair"] = fair.fillna(ask)
    df["logit_ask"] = logit(ask)
    df["is_yes"] = (df["side"] == "YES").astype(np.float32)
    for c in BASE_NUM:
        if c not in df: df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(np.float32)
    mean = df["f_mean"].astype(float); line = df["line"].astype(float)
    df["line_minus_mean"] = line - mean
    df["alt_dist_from_mean"] = (line - mean).abs()
    df["cushion_sd"] = np.where(df["is_yes"] == 1, mean - line, line - mean) / df["f_sd"].astype(float).replace(0, np.nan)
    df["month"] = df["date"].dt.to_period("M").astype(str)
    df["dstr"] = df["date"].dt.strftime("%Y-%m-%d")
    sp = df["sport"]; mk = df["market"].astype(str)
    em = pd.Series(np.nan, index=df.index, dtype=float)
    m = (sp == "NBA") & df["f_blowout"].notna()
    em[m] = df.loc[m, "f_blowout"]
    m = (sp == "NFL") & df["f_abs_spread"].notna()
    em[m] = df.loc[m, "f_abs_spread"]
    m = (sp == "NHL") & df["f_close_ml"].notna()
    em[m] = (df.loc[m, "f_close_ml"] - 0.5).abs() * 12.0
    m = (sp == "NCAAB") & (mk == "spread") & df["line"].notna()
    em[m] = df.loc[m, "line"].abs()
    m = (sp == "NCAAB") & (mk == "moneyline")
    pm = df.loc[m, "f_p_market"].astype(float)
    pm = pm.fillna(df.loc[m, "ask"].where(df.loc[m, "side"] == "YES", 1 - df.loc[m, "ask"])).clip(0.02, 0.98)
    em[m] = np.abs(logit(pm)) * 4.5
    df["exp_margin"] = em.astype(np.float32)
    df["blowout_regime"] = blowout_bucket(em.values)
    tot = pd.Series(np.nan, index=df.index, dtype=float)
    tot[sp == "NFL"] = df.loc[sp == "NFL", "f_total"]
    tot[sp == "NHL"] = df.loc[sp == "NHL", "f_close_tot"]
    if (sp == "NCAAB").any():
        tt = df[(sp == "NCAAB") & (mk == "total")].groupby("gid")["line"].median()
        mm = (sp == "NCAAB")
        tot[mm] = df.loc[mm, "gid"].map(tt).astype(float)
    df["game_total"] = tot
    df["total_vs_spread_ratio"] = tot / (em + 1.0)
    pace = pd.Series(np.nan, index=df.index, dtype=float)
    pace[sp == "NBA"] = df.loc[sp == "NBA", "f_pace"]
    pace[sp == "NCAAB"] = df.loc[sp == "NCAAB", "f_pred_tempo"]
    pace[sp == "NHL"] = df.loc[sp == "NHL", "f_team_gf10"] + df.loc[sp == "NHL", "f_opp_team_gf10"]
    pace[sp == "NFL"] = df.loc[sp == "NFL", "f_total"]
    df["pace_proxy"] = pace
    # pace mismatch: deviation from sport median pace
    df["pace_dev"] = df["pace_proxy"] - df.groupby("sport")["pace_proxy"].transform("median")
    # favorite / underdog: identifiable pregame only for NCAAB team markets (entity side + market prob)
    fav = pd.Series("unknown", index=df.index, dtype=object)
    ent = df["entity"].astype(str)
    nc = sp == "NCAAB"
    home_side = ent.str.endswith("home_or_over"); away_side = ent.str.endswith("away_or_under")
    pml = df["f_p_market"].astype(float)
    # for moneyline/spread legs, f_p_market ~ prob of the listed side; >0.5 => that side favored
    team_mk = nc & mk.isin(["moneyline", "spread", "game"])
    fav[team_mk & (pml > 0.53)] = "favorite_side"
    fav[team_mk & (pml < 0.47)] = "underdog_side"
    fav[team_mk & (pml >= 0.47) & (pml <= 0.53)] = "pickem"
    # NFL: f_implied is team implied points; compare with total/2 (team perspective unknown -> skip)
    df["fav_dog"] = fav
    us = pd.Series(np.nan, index=df.index, dtype=float)
    us[sp == "NBA"] = df.loc[sp == "NBA", "f_min_mean"]
    us[sp == "NFL"] = df.loc[sp == "NFL", "f_snap"]
    us[sp == "NHL"] = df.loc[sp == "NHL", "f_toi"]
    df["usage_proxy"] = us
    st = pd.Series(np.nan, index=df.index, dtype=float)
    st[sp == "NBA"] = df.loc[sp == "NBA", "f_pct_min24"]
    st[sp == "NFL"] = df.loc[sp == "NFL", "f_snap"]
    nh = sp == "NHL"
    st[nh] = (df.loc[nh, "f_toi"] >= 17).astype(float).where(df.loc[nh, "f_toi"].notna())
    df["starter_proxy"] = st
    df["usage_x_margin"] = df["usage_proxy"] * df["exp_margin"]
    df["starter_x_margin"] = df["starter_proxy"] * df["exp_margin"]
    df["usage_x_yes"] = df["usage_proxy"] * df["is_yes"]
    rest = df["f_rest_days"].astype(float).fillna(df["f_rest"].astype(float))
    df["rest_any"] = rest
    df["sched_density"] = df["f_three_in_four"].astype(float)
    for c in ["lu_vacated", "lu_n_absent_reg", "lu_n_listed", "lu_listed_usage"]:
        if c not in df: df[c] = np.nan
    df["vacated_x_usage"] = df["lu_vacated"] * df["usage_proxy"]
    df["vacated_share"] = df["lu_vacated"] / (df["lu_listed_usage"].fillna(0) + df["lu_vacated"] + 1e-6)
    df["vacated_x_margin"] = df["lu_vacated"] * df["exp_margin"]
    # usage tier for evaluation
    tier = pd.Series("unknown", index=df.index, dtype=object)
    for sport in ["NBA", "NFL", "NHL"]:
        mm = (sp == sport) & df["usage_proxy"].notna()
        if mm.sum() > 100:
            q1, q2 = df.loc[mm, "usage_proxy"].quantile([0.33, 0.67]).values
            tier[mm & (df["usage_proxy"] <= q1)] = "low_usage"
            tier[mm & (df["usage_proxy"] > q1) & (df["usage_proxy"] <= q2)] = "mid_usage"
            tier[mm & (df["usage_proxy"] > q2)] = "high_usage"
    df["usage_tier"] = tier
    vt = pd.Series("unknown", index=df.index, dtype=object)
    hv = df["lu_vacated"].notna()
    vt[hv & (df["lu_n_absent_reg"].fillna(0) == 0)] = "no_regular_absent"
    vt[hv & (df["lu_n_absent_reg"].fillna(0) >= 1)] = "regular_absent"
    df["vacated_tier"] = vt
    # PROT-style proxy (Batch 01/02 definition): player-prop YES, ask >= 0.80, line <= prior mean
    prop = mk.isin(PROP_MARKETS)
    yes = df["side"] == "YES"
    df["prot_style"] = (prop & yes & (ask >= 0.80) & mean.notna() & (line <= mean)).astype(np.int8)
    df["prot_label"] = np.where(df["prot_style"] == 1, "prot_style", "non_prot")
    df.loc[~prop, "prot_label"] = "non_prop"
    return df

def carry_forward_player_state(hist, fw):
    fw = fw.copy()
    h = hist[(hist.sport == "NBA")].sort_values("date")
    cols = ["f_mean", "f_sd", "f_min_mean", "f_pct_min24", "f_blowout_rate", "f_pace", "f_prior_over"]
    last = h.groupby("player_key")[cols].last()
    m = fw.sport == "NBA"
    for c in cols:
        if c not in fw: fw[c] = np.nan
        fw.loc[m, c] = fw.loc[m, "player_key"].map(last[c]).astype(float).values
    fw["fwd_state_matched"] = np.where(m, fw["player_key"].isin(last.index).astype(float), np.nan)
    log("forward NBA player-state matched frac", round(float(fw.loc[m, "fwd_state_matched"].mean()), 3) if m.any() else None)
    return fw

# -----------------------------------------------------------------------------
# Real graded Kalshi legs (legs_all.jsonl): true PROT tickers, realized margins (ex-post
# diagnostics only), real Kalshi asks. Used as an additional 2026-27 forward evaluation set.
# -----------------------------------------------------------------------------
SPORT_MAP = {"nba": "NBA", "nfl": "NFL", "nhl": "NHL", "cbb": "NCAAB", "ncaab": "NCAAB",
             "ncaaf": "NCAAF", "cfb": "NCAAF", "mlb": "MLB"}

def load_legs_all(dd):
    fp = os.path.join(dd, "legs_all.jsonl")
    if not os.path.exists(fp): return pd.DataFrame()
    rows = []
    with open(fp) as f:
        for line in f:
            try: rows.append(json.loads(line))
            except Exception: pass
    d = pd.DataFrame(rows)
    d = d[d.result.isin(["hit", "miss"])].copy()
    d["sport"] = d.sport.astype(str).str.lower().map(SPORT_MAP)
    d = d[d.sport.isin(CORE)]
    series = d["market"].astype(str)
    side = d["side"].astype(str).str.upper()
    ask = pd.to_numeric(d["ask"], errors="coerce")
    out = pd.DataFrame({
        "sport": d["sport"].values, "date": pd.to_datetime(d["slate_date"].fillna(d["date"]), errors="coerce").values,
        "gid": d["sport"].values + "|L|" + d["event_id"].astype(str).where(d["event_id"].notna(), d["ticker"].astype(str).str.split("-").str[1]).values,
        "entity": d["player"].astype(str).values, "player_key": d["player"].astype(str).str.lower().values,
        "market": series.str.replace("KX", "").str.lower().values, "side": side.values,
        "line": pd.to_numeric(d["thr"], errors="coerce").values, "alt_dist": np.nan,
        "ask": ask.values, "fair": ask.values, "hit": (d["result"] == "hit").astype(float).values,
        "f_p_model": pd.to_numeric(d["cal_p"], errors="coerce").fillna(pd.to_numeric(d["model_p"], errors="coerce")).values,
        "season": "2026-27", "price_source": "kalshi_ask", "source": "legs_all_real_kalshi", "real_ask": True,
        "prot_known": series.str.contains("PROT").astype(float).values,
        "realized_margin_abs": pd.to_numeric(d["game_margin_abs"], errors="coerce").values,
        "realized_team_margin": pd.to_numeric(d["team_margin"], errors="coerce").values,
        "l5_min": pd.to_numeric(d["l5_min"], errors="coerce").values,
        "season_min": pd.to_numeric(d["season_min"], errors="coerce").values,
        "starter_known": d["starter"].map({True: 1.0, False: 0.0}).astype(float).values,
        "ticket": d["combo"].astype(str).values,
    })
    out = out[out.ask.notna() & out.date.notna()].copy()
    # de-duplicate repeated legs across tickets (same market graded once)
    out = out.drop_duplicates(["sport", "gid", "entity", "market", "side", "line", "ask"]).reset_index(drop=True)
    log("legs_all real Kalshi legs", out.shape, out.sport.value_counts().to_dict(), "prot", int(out.prot_known.sum()))
    return out

# ----------------------------------------------------------------------------- models
class Feat:
    def __init__(self, cols_num, cols_cat):
        self.cols_num = cols_num; self.cols_cat = cols_cat; self.maps = {}; self.med = None; self.mu = None; self.sd = None
    def fit(self, df):
        for c in self.cols_cat:
            vals = df[c].astype(str).unique().tolist()
            self.maps[c] = {v: i + 1 for i, v in enumerate(sorted(vals))}
        X = self._num(df)
        self.med = np.nanmedian(np.where(np.isfinite(X), X, np.nan), axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        Xi = np.where(np.isfinite(X), X, self.med)
        self.mu = Xi.mean(0); self.sd = Xi.std(0) + 1e-6
        return self
    def _num(self, df):
        return np.column_stack([pd.to_numeric(df[c], errors="coerce").astype(np.float64).values if c in df else np.full(len(df), np.nan) for c in self.cols_num])
    def num(self, df):
        X = self._num(df)
        X = np.where(np.isfinite(X), X, self.med)
        return X.astype(np.float32)
    def num_std(self, df):
        return ((self.num(df) - self.mu) / self.sd).astype(np.float32)
    def cat(self, df):
        return np.column_stack([df[c].astype(str).map(self.maps[c]).fillna(0).astype(np.int64).values for c in self.cols_cat])
    def cards(self):
        return [len(self.maps[c]) + 1 for c in self.cols_cat]
    def tab(self, df):
        return np.hstack([self.num(df), self.cat(df).astype(np.float32)])

def train_resid_torch(F, tr, device, epochs, seed=0, va=None):
    """Residual net: probability = sigmoid(logit_ask + r(x)). Cosine-annealed LR + dropout."""
    import torch, torch.nn as nn
    torch.manual_seed(seed)
    cards = F.cards()
    class ResMLP(nn.Module):
        def __init__(self):
            super().__init__()
            self.embs = nn.ModuleList([nn.Embedding(c, min(8, int(c ** 0.5) + 1)) for c in cards])
            d = len(F.cols_num) + sum(e.embedding_dim for e in self.embs)
            self.net = nn.Sequential(nn.Linear(d, 384), nn.SiLU(), nn.BatchNorm1d(384), nn.Dropout(0.25),
                                     nn.Linear(384, 192), nn.SiLU(), nn.BatchNorm1d(192), nn.Dropout(0.20),
                                     nn.Linear(192, 96), nn.SiLU(), nn.Dropout(0.10),
                                     nn.Linear(96, 1))
            nn.init.zeros_(self.net[-1].weight); nn.init.zeros_(self.net[-1].bias)
        def forward(self, xn, xc):
            e = [emb(xc[:, i]) for i, emb in enumerate(self.embs)]
            return self.net(torch.cat([xn] + e, 1)).squeeze(1)
    model = ResMLP().to(device)
    Xn = torch.tensor(F.num_std(tr), device=device); Xc = torch.tensor(F.cat(tr), device=device)
    LA = torch.tensor(tr["logit_ask"].values.astype(np.float32), device=device)
    Y = torch.tensor(tr["hit"].values.astype(np.float32), device=device)
    opt = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=3e-4)
    n = len(Y); bs = 16384 if n > 50000 else 4096
    steps = max(1, epochs * math.ceil(n / bs))
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=steps, eta_min=1e-5)
    lossf = nn.BCEWithLogitsLoss()
    best = None; best_ll = float("inf"); bad = 0
    for ep in range(epochs):
        model.train()
        perm = torch.randperm(n, device=device)
        for i in range(0, n, bs):
            idx = perm[i:i + bs]
            if len(idx) < 2: continue
            opt.zero_grad()
            r = model(Xn[idx], Xc[idx])
            loss = lossf(LA[idx] + r, Y[idx]) + 1e-3 * (r ** 2).mean()
            loss.backward(); opt.step()
            sched.step()
        if va is not None and len(va) > 0:
            pv = predict_resid_torch(model, F, va, device)
            ll = logloss(va["hit"].values, pv)
            if ll < best_ll - 1e-5:
                best_ll = ll; bad = 0
                best = {k: v.detach().clone() for k, v in model.state_dict().items()}
            else:
                bad += 1
                if bad >= 3: break
    if best is not None: model.load_state_dict(best)
    return model

def predict_resid_torch(model, F, df, device):
    import torch
    model.eval()
    out = []
    with torch.no_grad():
        Xn = F.num_std(df); Xc = F.cat(df); LA = df["logit_ask"].values.astype(np.float32)
        for i in range(0, len(df), 200000):
            xn = torch.tensor(Xn[i:i + 200000], device=device); xc = torch.tensor(Xc[i:i + 200000], device=device)
            la = torch.tensor(LA[i:i + 200000], device=device)
            out.append(torch.sigmoid(la + model(xn, xc)).float().cpu().numpy())
    return np.concatenate(out) if out else np.zeros(0)

def train_xgb(F, tr, gpu, va=None, rounds=900, seed=0):
    import xgboost as xgb
    params = dict(objective="binary:logistic", eval_metric="logloss", tree_method="hist", max_depth=7,
                  learning_rate=0.04, subsample=0.8, colsample_bytree=0.8, min_child_weight=30, reg_lambda=3.0,
                  seed=seed, nthread=os.cpu_count())
    if gpu: params["device"] = "cuda"
    dtr = xgb.DMatrix(F.tab(tr), label=tr["hit"].values.astype(float))
    dtr.set_base_margin(tr["logit_ask"].values.astype(np.float32))
    if va is not None and len(va) > 50:
        dva = xgb.DMatrix(F.tab(va), label=va["hit"].values.astype(float))
        dva.set_base_margin(va["logit_ask"].values.astype(np.float32))
        return xgb.train(params, dtr, rounds, evals=[(dva, "va")], early_stopping_rounds=50, verbose_eval=False)
    return xgb.train(params, dtr, max(50, rounds // 3), verbose_eval=False)

def predict_xgb(bst, F, df):
    import xgboost as xgb
    if len(df) == 0: return np.zeros(0)
    dm = xgb.DMatrix(F.tab(df)); dm.set_base_margin(df["logit_ask"].values.astype(np.float32))
    bi = getattr(bst, "best_iteration", None)
    if bi is not None:
        return bst.predict(dm, iteration_range=(0, bi + 1))
    return bst.predict(dm)

def train_cat(F, tr, gpu, va=None, iters=1200, seed=0):
    from catboost import CatBoostClassifier, Pool
    kw = dict(iterations=iters, depth=7, learning_rate=0.05, loss_function="Logloss", random_seed=seed,
              verbose=False, allow_writing_files=False, l2_leaf_reg=5.0)
    if gpu: kw.update(task_type="GPU", devices="0")
    else: kw.update(thread_count=os.cpu_count())
    m = CatBoostClassifier(**kw)
    ptr = Pool(F.tab(tr), tr["hit"].values.astype(int), baseline=tr["logit_ask"].values.astype(float))
    if va is not None and len(va) > 50:
        pva = Pool(F.tab(va), va["hit"].values.astype(int), baseline=va["logit_ask"].values.astype(float))
        m.fit(ptr, eval_set=pva, early_stopping_rounds=60)
    else:
        m.set_params(iterations=max(60, iters // 3)); m.fit(ptr)
    return m

def predict_cat(m, F, df):
    from catboost import Pool
    if len(df) == 0: return np.zeros(0)
    return m.predict_proba(Pool(F.tab(df), baseline=df["logit_ask"].values.astype(float)))[:, 1]

def train_lgb_cpu(F, tr, va=None, rounds=900, seed=0):
    """LightGBM on CPU ONLY -- never probes LightGBM CUDA/GPU."""
    import lightgbm as lgb
    params = dict(objective="binary", metric="binary_logloss", learning_rate=0.04, num_leaves=96,
                  feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, min_data_in_leaf=60,
                  lambda_l2=3.0, seed=seed, num_threads=max(4, (os.cpu_count() or 8) // 2), verbose=-1,
                  device_type="cpu")
    dtr = lgb.Dataset(F.tab(tr), label=tr["hit"].values.astype(float), init_score=tr["logit_ask"].values.astype(float))
    if va is not None and len(va) > 50:
        dva = lgb.Dataset(F.tab(va), label=va["hit"].values.astype(float), init_score=va["logit_ask"].values.astype(float), reference=dtr)
        return lgb.train(params, dtr, rounds, valid_sets=[dva], callbacks=[lgb.early_stopping(50, verbose=False)])
    return lgb.train(params, dtr, max(50, rounds // 3))

def predict_lgb(bst, F, df):
    if len(df) == 0: return np.zeros(0)
    raw = bst.predict(F.tab(df), raw_score=True, num_iteration=bst.best_iteration or None)
    return sigmoid(raw + df["logit_ask"].values.astype(float))

BASE_MODELS = ["torch_resid", "xgboost_cuda", "catboost_gpu", "lightgbm_cpu"]
MODELS = ["ask"] + BASE_MODELS + ["ensemble", "ens_shrink"]

def fit_predict_all(F, tr, te, device, gpu, epochs, seed=0):
    tr = tr.sort_values("date")
    cut = tr["date"].quantile(0.9)
    trn = tr[tr.date < cut]; va = tr[tr.date >= cut]
    if len(trn) < 500 or len(va) < 100:
        trn = tr; va = None
    preds = {}; timing = {}
    t = time.time()
    try:
        m = train_resid_torch(F, trn, device, epochs, seed, va)
        preds["torch_resid"] = predict_resid_torch(m, F, te, device)
    except Exception as e:
        log("torch failed", repr(e)); traceback.print_exc(); preds["torch_resid"] = te["ask"].values.astype(float)
    timing["torch_s"] = round(time.time() - t, 1); t = time.time()
    try:
        b = train_xgb(F, trn, gpu, va, seed=seed); preds["xgboost_cuda"] = predict_xgb(b, F, te)
    except Exception as e:
        log("xgb failed", repr(e)); preds["xgboost_cuda"] = preds["torch_resid"]
    timing["xgb_s"] = round(time.time() - t, 1); t = time.time()
    try:
        c = train_cat(F, trn, gpu, va, seed=seed); preds["catboost_gpu"] = predict_cat(c, F, te)
    except Exception as e:
        log("catboost failed", repr(e)); preds["catboost_gpu"] = preds["torch_resid"]
    timing["cat_s"] = round(time.time() - t, 1); t = time.time()
    try:
        l = train_lgb_cpu(F, trn, va, seed=seed); preds["lightgbm_cpu"] = predict_lgb(l, F, te)
    except Exception as e:
        log("lightgbm failed", repr(e)); preds["lightgbm_cpu"] = preds["torch_resid"]
    timing["lgb_cpu_s"] = round(time.time() - t, 1)
    stack = np.mean([np.asarray(preds[k], float) for k in BASE_MODELS], axis=0)
    preds["ensemble"] = stack
    la = te["logit_ask"].values.astype(float)
    preds["ens_shrink"] = sigmoid(la + 0.5 * (logit(stack) - la))
    return preds, timing

# ----------------------------------------------------------------------------- stage A
NUM_FEATS = BASE_NUM + ["logit_ask", "is_yes", "line_minus_mean", "alt_dist_from_mean", "cushion_sd",
    "exp_margin", "game_total", "total_vs_spread_ratio", "pace_proxy", "pace_dev", "usage_proxy",
    "starter_proxy", "usage_x_margin", "starter_x_margin", "usage_x_yes", "rest_any", "sched_density",
    "lu_vacated", "lu_n_absent_reg", "lu_n_listed", "lu_listed_usage", "vacated_x_usage", "vacated_share",
    "vacated_x_margin", "prot_style", "fwd_state_matched", "l5_min", "season_min", "starter_known"]
CAT_FEATS = ["sport", "market", "side", "price_source", "blowout_regime", "fav_dog", "usage_tier", "vacated_tier", "source"]
KEEP_OUT = ["sport", "date", "dstr", "gid", "market", "side", "line", "ask", "hit", "source", "real_ask",
            "blowout_regime", "fav_dog", "usage_tier", "vacated_tier", "prot_label", "prot_known",
            "exp_margin", "lu_vacated", "lu_n_absent_reg", "realized_margin_abs", "month", "f_p_model"]

def prepare_stage_a(src, out):
    ck = os.path.join(out, "ckpt_stage_a_features.parquet")
    if os.path.exists(ck):
        df = pd.read_parquet(ck)
        log("stage A features loaded from checkpoint", df.shape)
        return df
    lf = build_lineup_features(src, os.path.join(out, "ckpt_lineup_v3.pkl"))
    hist = src["legs"].copy()
    fw = carry_forward_player_state(hist, src["forward"])
    parts = [hist, src["mlb"].copy(), src["ncaaf"].copy()]
    la = load_legs_all_cached(src)
    frames = []
    for d in parts:
        frames.append(d)
    df = pd.concat(frames, ignore_index=True, sort=False)
    df = attach_lineup(df, lf)
    df = add_regime_features(df)
    fw = add_regime_features(fw)
    fw["split_hint"] = "forward_2026_27"
    outs = [df, fw]
    if len(la):
        la = add_regime_features(la)
        # realized margin is EX-POST: diagnostic bucket only, never a feature
        la["realized_regime"] = blowout_bucket(la["realized_margin_abs"].values)
        la.loc[la.prot_known == 1, "prot_label"] = "prot_ticker"
        la.loc[(la.prot_known == 0) & (la.prot_label == "prot_style"), "prot_label"] = "prot_style"
        la["split_hint"] = "forward_real_kalshi"
        outs.append(la)
    alld = pd.concat(outs, ignore_index=True, sort=False)
    alld["real_ask"] = alld["real_ask"].fillna(False).astype(bool)
    alld.to_parquet(ck, index=False)
    log("stage A features", alld.shape, alld.groupby(["source"]).size().to_dict())
    return alld

_LEGS_ALL = {}
def load_legs_all_cached(src):
    if "la" not in _LEGS_ALL:
        _LEGS_ALL["la"] = load_legs_all(src["dd"])
    return _LEGS_ALL["la"]

def stage_a(df, out, device, gpu, smoke):
    ckdir = os.path.join(out, "ckpt_stage_a"); os.makedirs(ckdir, exist_ok=True)
    hist = df[df.split_hint.isna()] if "split_hint" in df else df
    fwd = df[df.split_hint.notna()] if "split_hint" in df else df.iloc[:0]
    num_cols = [c for c in NUM_FEATS if c in df.columns]
    cat_cols = [c for c in CAT_FEATS if c in df.columns]
    for c in cat_cols:
        df[c] = df[c].astype(str)
    hist = df[df.split_hint.isna()] if "split_hint" in df else df
    fwd = df[df.split_hint.notna()] if "split_hint" in df else df.iloc[:0]
    months = sorted(hist.month.unique())
    # expanding monthly walk-forward: test months from the 2nd season onward
    test_months = [m for m in months if m >= "2024-09"]
    if smoke:
        test_months = test_months[:2]
    epochs = 3 if smoke else 14
    fold_info = []
    log("stage A months", months, "test", test_months, "features", len(num_cols), "+", len(cat_cols))
    for mth in test_months:
        fp = os.path.join(ckdir, f"fold_{mth}.parquet")
        if os.path.exists(fp):
            fold_info.append({"month": mth, "resumed": True}); log("fold", mth, "resumed from checkpoint"); continue
        tr = hist[hist.month < mth]; te = hist[hist.month == mth]
        if smoke:
            tr = tr.sample(min(len(tr), 150000), random_state=0); te = te.sample(min(len(te), 20000), random_state=0)
        if len(tr) < 2000 or len(te) < 50: continue
        t = time.time()
        F = Feat(num_cols, cat_cols).fit(tr)
        preds, tt = fit_predict_all(F, tr, te, device, gpu, epochs)
        o = te[[c for c in KEEP_OUT if c in te.columns]].copy()
        o["p_ask"] = o["ask"].values
        for k, v in preds.items(): o["p_" + k] = np.asarray(v, np.float32)
        o["split"] = "walkforward_oos"; o["fold"] = mth
        o.to_parquet(fp + ".tmp", index=False); os.replace(fp + ".tmp", fp)
        fold_info.append({"month": mth, "train_rows": int(len(tr)), "test_rows": int(len(te)), "secs": round(time.time() - t, 1), **tt})
        log(f"fold {mth}: train {len(tr)} test {len(te)} in {time.time()-t:.1f}s {tt}")
    # forward holdouts: train on all history strictly before the forward period
    for hint in ["forward_2026_27", "forward_real_kalshi"]:
        te = fwd[fwd.split_hint == hint]
        if len(te) == 0: continue
        fp = os.path.join(ckdir, f"fold_{hint}.parquet")
        if os.path.exists(fp):
            fold_info.append({"month": hint, "resumed": True}); log("fold", hint, "resumed from checkpoint"); continue
        tr = hist[hist.date < te.date.min()]
        if smoke:
            tr = tr.sample(min(len(tr), 150000), random_state=0)
        t = time.time()
        F = Feat(num_cols, cat_cols).fit(tr)
        preds, tt = fit_predict_all(F, tr, te, device, gpu, epochs)
        o = te[[c for c in KEEP_OUT + ["realized_regime"] if c in te.columns]].copy()
        o["p_ask"] = o["ask"].values
        for k, v in preds.items(): o["p_" + k] = np.asarray(v, np.float32)
        o["split"] = hint; o["fold"] = hint
        o.to_parquet(fp + ".tmp", index=False); os.replace(fp + ".tmp", fp)
        fold_info.append({"month": hint, "train_rows": int(len(tr)), "test_rows": int(len(te)), "secs": round(time.time() - t, 1), **tt})
        log(f"{hint}: train {len(tr)} test {len(te)} in {time.time()-t:.1f}s {tt}")
    oos = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(os.path.join(ckdir, "fold_*.parquet")))], ignore_index=True)
    meta = {"folds": fold_info, "features_num": num_cols, "features_cat": cat_cols}
    jdump(meta, os.path.join(out, "ckpt_stage_a_meta.json"))
    oos.to_parquet(os.path.join(out, "batch04_stage_a_oos_predictions.parquet"), index=False)
    return oos, meta

# ----------------------------------------------------------------------------- stage A evaluation
def seg_scores(s):
    y = s.hit.values.astype(float)
    res = {"n": int(len(s)), "hit_rate": round(float(y.mean()), 4), "mean_ask": round(float(s.ask.mean()), 4)}
    ba = brier(y, s.p_ask.values); la = logloss(y, s.p_ask.values)
    res["ask_brier"] = round(ba, 5); res["ask_logloss"] = round(la, 5)
    for m in MODELS[1:]:
        p = s["p_" + m].values.astype(float)
        res[m + "_brier"] = round(brier(y, p), 5)
        res[m + "_brier_delta_vs_ask"] = round(ba - brier(y, p), 5)
        res[m + "_logloss_delta_vs_ask"] = round(la - logloss(y, p), 5)
    return res

def segment_table(oos):
    rows = []
    splits = list(oos.split.unique())
    dims = {
        "all": lambda d: pd.Series("all", index=d.index),
        "blowout": lambda d: "blowout=" + d.blowout_regime.astype(str),
        "side": lambda d: "side=" + d.side.astype(str),
        "prot": lambda d: "prot=" + d.prot_label.astype(str),
        "usage": lambda d: "usage=" + d.usage_tier.astype(str),
        "vacated": lambda d: "vacated=" + d.vacated_tier.astype(str),
        "favdog": lambda d: "favdog=" + d.fav_dog.astype(str),
        "blowout_x_side": lambda d: "blowout=" + d.blowout_regime.astype(str) + "|side=" + d.side.astype(str),
        "blowout_x_side_x_prot": lambda d: "blowout=" + d.blowout_regime.astype(str) + "|side=" + d.side.astype(str) + "|prot=" + d.prot_label.astype(str),
        "vacated_x_side": lambda d: "vacated=" + d.vacated_tier.astype(str) + "|side=" + d.side.astype(str),
        "usage_x_blowout": lambda d: "usage=" + d.usage_tier.astype(str) + "|blowout=" + d.blowout_regime.astype(str),
    }
    for split in splits:
        ds = oos[oos.split == split]
        for sport in ["ALL"] + CORE:
            d = ds if sport == "ALL" else ds[ds.sport == sport]
            if len(d) == 0: continue
            for dname, fn in dims.items():
                lab = fn(d)
                for lv, idx in lab.groupby(lab).groups.items():
                    s = d.loc[idx]
                    if len(s) < 50: continue
                    if dname != "all" and (str(lv).endswith("unknown")) and dname in ("usage", "vacated", "favdog"):
                        continue
                    r = {"split": split, "sport": sport, "dim": dname, "segment": str(lv)}
                    r.update(seg_scores(s))
                    rows.append(r)
        if "realized_regime" in ds and ds.realized_regime.notna().any():
            for sport in ["ALL"] + CORE:
                d = ds if sport == "ALL" else ds[ds.sport == sport]
                for lv, s in d.groupby("realized_regime"):
                    if len(s) < 50: continue
                    r = {"split": split, "sport": sport, "dim": "realized_margin_expost_diagnostic", "segment": "realized=" + str(lv)}
                    r.update(seg_scores(s)); rows.append(r)
    return rows

def candidate_rules(oos):
    """Selection rules evaluated on walk-forward OOS and forward sets."""
    rules = []
    model_rules = ["torch_resid", "xgboost_cuda", "catboost_gpu", "lightgbm_cpu", "ensemble", "ens_shrink"]
    edges = [0.0, 0.02]
    seg_defs = []
    base = oos
    # segments
    seg_defs.append(("all", pd.Series(True, index=base.index)))
    for b in ["lt4", "4_8.5", "9_13.5", "14plus"]:
        seg_defs.append((f"blowout={b}", base.blowout_regime == b))
    for sd in ["YES", "NO"]:
        seg_defs.append((f"side={sd}", base.side == sd))
        for b in ["lt4", "4_8.5", "9_13.5", "14plus"]:
            seg_defs.append((f"blowout={b}|side={sd}", (base.blowout_regime == b) & (base.side == sd)))
    for pl in ["prot_style", "prot_ticker", "non_prot"]:
        seg_defs.append((f"prot={pl}", base.prot_label == pl))
        for b in ["lt4", "4_8.5", "9_13.5", "14plus"]:
            seg_defs.append((f"prot={pl}|blowout={b}", (base.prot_label == pl) & (base.blowout_regime == b)))
    for vt in ["regular_absent", "no_regular_absent"]:
        seg_defs.append((f"vacated={vt}", base.vacated_tier == vt))
        for sd in ["YES", "NO"]:
            seg_defs.append((f"vacated={vt}|side={sd}", (base.vacated_tier == vt) & (base.side == sd)))
    for ut in ["high_usage", "low_usage"]:
        for b in ["9_13.5", "14plus", "lt4"]:
            seg_defs.append((f"usage={ut}|blowout={b}", (base.usage_tier == ut) & (base.blowout_regime == b)))
    seg_defs.append(("floor_yes_ask80plus", (base.side == "YES") & (base.ask >= 0.80)))
    seg_defs.append(("ceiling_no_ask80plus", (base.side == "NO") & (base.ask >= 0.80)))
    return seg_defs, model_rules, edges

def eval_selection(s, model, edge):
    if len(s) == 0:
        return None
    p = s["p_" + model].values.astype(float); a = s.ask.values.astype(float); y = s.hit.values.astype(float)
    fee = fee_of(a)
    sel = (p - a - fee) > edge
    n = int(sel.sum())
    base_ev = float(np.mean(y - a - fee))
    out = {"n_segment": int(len(s)), "n": n, "segment_base_ev_after_fee": round(base_ev, 5)}
    if n < 5:
        return out
    ev = y[sel] - a[sel] - fee[sel]
    out.update({
        "wins": int(y[sel].sum()), "losses": int(n - y[sel].sum()),
        "hit_rate": round(float(y[sel].mean()), 4), "mean_ask": round(float(a[sel].mean()), 4),
        "ev_per_contract_after_fee": round(float(ev.mean()), 5),
        "roi_after_fee": round(float(ev.mean() / np.mean(a[sel] + fee[sel])), 4),
        "ev_delta_vs_segment": round(float(ev.mean()) - base_ev, 5),
    })
    tg = clustered_t(ev, s.gid.values[sel]); td = clustered_t(ev, s.dstr.values[sel])
    out["t_game"] = tg["t"]; out["t_date"] = td["t"]; out["clusters_game"] = tg["clusters"]; out["clusters_date"] = td["clusters"]
    ts = [x for x in [tg["t"], td["t"]] if x is not None]
    out["t_min_clustered"] = min(ts) if ts else None
    ps = [x for x in [tg["p_one"], td["p_one"]] if x is not None]
    out["p_one_max_clustered"] = max(ps) if ps else None
    ys = y[sel]
    out["brier_delta_vs_ask_selected"] = round(brier(ys, a[sel]) - brier(ys, p[sel]), 5)
    out["brier_delta_vs_ask_segment"] = round(brier(y, a) - brier(y, p), 5)
    out["real_ask_share"] = round(float(s.real_ask.values[sel].astype(bool).mean()), 4)
    return out

def stage_a_eval(oos):
    oos = oos.copy()
    oos["real_ask"] = oos["real_ask"].fillna(False).astype(bool)
    seg_rows = segment_table(oos)
    seg_defs, model_rules, edges = candidate_rules(oos)
    wf = oos[oos.split == "walkforward_oos"]
    fw1 = oos[oos.split == "forward_2026_27"]
    fw2 = oos[oos.split == "forward_real_kalshi"]
    cands = []
    sports = ["ALL"] + CORE
    for seg_name, seg_mask in seg_defs:
        for sport in sports:
            sm = seg_mask & ((oos.sport == sport) if sport != "ALL" else True)
            idx = oos.index[sm]
            if len(idx) == 0: continue
            sub = oos.loc[idx]
            for model in model_rules:
                for edge in edges:
                    w = eval_selection(sub[sub.split == "walkforward_oos"], model, edge)
                    if w is None or w.get("n", 0) < 20: continue
                    f1 = eval_selection(sub[sub.split == "forward_2026_27"], model, edge)
                    f2 = eval_selection(sub[sub.split == "forward_real_kalshi"], model, edge)
                    # combined forward = both real-ask forward sets
                    fc = eval_selection(sub[sub.split.isin(["forward_2026_27", "forward_real_kalshi"])], model, edge)
                    cands.append({"segment": seg_name, "sport": sport, "rule": f"{model}|edge>{edge:.2f}", "model": model,
                                  "wf": w, "forward_fs": f1, "forward_real_kalshi": f2, "forward": fc})
    # multiple testing on forward combined p
    ntests = len(cands)
    pf = [c["forward"].get("p_one_max_clustered") if c["forward"] else None for c in cands]
    pf = [np.nan if x is None else x for x in pf]
    q = bh_qvalues(pf)
    promoted = []; shadow = []
    for i, c in enumerate(cands):
        w = c["wf"]; f = c["forward"] or {}
        c["forward_bonf_p"] = (min(1.0, pf[i] * ntests) if np.isfinite(pf[i]) else None)
        c["forward_bh_q"] = (float(q[i]) if np.isfinite(q[i]) else None)
        reasons = []
        fn = f.get("n", 0) or 0; fwin = f.get("wins", 0) or 0; floss = f.get("losses", 0) or 0
        if fn < 50: reasons.append(f"forward_n {fn} < 50")
        if fwin < 3: reasons.append(f"forward_wins {fwin} < 3")
        if floss < 3: reasons.append(f"forward_losses {floss} < 3")
        wt = w.get("t_min_clustered")
        ft = f.get("t_min_clustered")
        if wt is None or wt < 2.0: reasons.append(f"wf min clustered t {wt} < 2.0")
        if ft is None or ft < 3.0: reasons.append(f"forward min clustered t {ft} < 3.0")
        if c["forward_bonf_p"] is None or c["forward_bonf_p"] >= 0.05: reasons.append("forward Bonferroni p >= 0.05")
        if c["forward_bh_q"] is None or c["forward_bh_q"] >= 0.05: reasons.append("forward BH q >= 0.05")
        bd = f.get("brier_delta_vs_ask_segment")
        if bd is None or bd <= 0: reasons.append(f"forward Brier delta vs ask {bd} <= 0")
        if (f.get("ev_per_contract_after_fee") or -1) <= 0: reasons.append("forward EV after fee <= 0")
        if (w.get("ev_per_contract_after_fee") or -1) <= 0: reasons.append("wf EV after fee <= 0")
        shadow_only = c["sport"] == "NCAAB" or (c["sport"] == "ALL" and False)
        if c["sport"] == "NCAAB": reasons.append("NCAAB shadow-only")
        real_share_f = f.get("real_ask_share"); real_share_w = w.get("real_ask_share")
        synthetic = (real_share_f is not None and real_share_f < 0.999) or (real_share_w is not None and real_share_w < 0.999) or c["sport"] in ("MLB", "NCAAF")
        if synthetic: reasons.append("synthetic/p0 baseline prices in selection -> capped at SHADOW")
        if not reasons:
            c["status"] = "PROMOTE"
        elif len([r for r in reasons if not r.startswith("NCAAB") and not r.startswith("synthetic")]) == 0:
            c["status"] = "SHADOW"
        elif (ft is not None and ft >= 2.0 and fn >= 50 and (f.get("ev_per_contract_after_fee") or -1) > 0):
            c["status"] = "SHADOW"
        else:
            c["status"] = "REJECT"
        c["reasons"] = reasons
    return seg_rows, cands, ntests

# ----------------------------------------------------------------------------- stage B
# 10M-trial CUDA Kalshi Floor-Test Grid & portfolio correlation optimizer.
# PRICING CONSISTENCY (fixes Batch 03 bug): a ticket's payout multiple is derived from the
# combined price of its own legs, prod(leg asks), never from an unrelated fixed target.
# A ticket is assigned to target T only if its gross combined multiple 1/prod(asks) lies in
# [T, 1.25*T). Kalshi taker fee 0.07*P*(1-P) on the combined price P, plus fill haircuts.
TARGETS = [50, 100, 250, 500, 1000]
FLOORS = [0.70, 0.75, 0.80, 0.85, 0.90]
DFS = [3.0, 5.0, 8.0, float('inf')]
STRESS = [0.0, -0.02, -0.04, -0.06]
HET = {'homogeneous': 0.0, 'heterogeneous_sd0.04': 0.04}
HAIRCUTS = [1.00, 0.90, 0.80]
TARGET_BAND = 1.25
MAX_LEGS = 90

# Batch 03 empirical residual correlations (ckpt_corr.json)
RHO_EMP = {
    'same_game_dual_props': {'pooled': -0.0019, 'NBA': 0.0018, 'NFL': -0.0074, 'NHL': -0.0125, 'NCAAF': 0.0272},
    'same_game_team_team': {'pooled': 0.1932, 'MLB': 0.3089, 'NCAAB': -0.1989},
    'cross_game_same_slate': {'pooled': 0.0024, 'NBA': 0.0006, 'NFL': -0.003, 'NHL': -0.0163, 'NCAAB': 0.0009, 'NCAAF': 0.0129, 'MLB': 0.0032},
    'cross_sport': {'pooled': -0.0025},
}

REGIMES = {
    'div_props_core':        {'sports': ['NBA', 'NHL', 'NFL'], 'kind': 'player', 'max_per_game': 1, 'desc': 'diversified player props, <=1 leg/game, NBA/NHL/NFL'},
    'props_2pg_core':        {'sports': ['NBA', 'NHL', 'NFL'], 'kind': 'player', 'max_per_game': 2, 'desc': 'player props, <=2 legs/game (same_game_dual_props rho~0)'},
    'props_3pg_core':        {'sports': ['NBA', 'NHL', 'NFL'], 'kind': 'player', 'max_per_game': 3, 'desc': 'player props, <=3 legs/game'},
    'nba_only_div':          {'sports': ['NBA'], 'kind': 'player', 'max_per_game': 1, 'desc': 'NBA props only, <=1 leg/game'},
    'mlb_team_2pg':          {'sports': ['MLB'], 'kind': 'team', 'max_per_game': 2, 'desc': 'MLB team legs, <=2/game (same_game_team_team rho=+0.309)'},
    'ncaab_team_2pg_shadow': {'sports': ['NCAAB'], 'kind': 'team', 'max_per_game': 2, 'desc': 'NCAAB team legs, <=2/game (rho=-0.199) SHADOW-ONLY sport'},
    'mixed_props_team':      {'sports': ['NBA', 'NHL', 'MLB', 'NFL'], 'kind': 'mixed', 'max_per_game': 2, 'desc': 'mixed player props + MLB team legs, <=2 legs/game'},
}

def leg_kind_b(kind, sport):
    if kind == 'mixed':
        return 'team' if sport == 'MLB' else 'player'
    return kind

def pair_rho(si, gi, ki, sj, gj, kj):
    if gi == gj:
        if ki == 'player' and kj == 'player':
            t = 'same_game_dual_props'
        elif ki == 'team' and kj == 'team':
            t = 'same_game_team_team'
        else:
            return 0.0
        d = RHO_EMP[t]
        return d.get(si, d['pooled'])
    if si == sj:
        d = RHO_EMP['cross_game_same_slate']
        return d.get(si, d['pooled'])
    return RHO_EMP['cross_sport']['pooled']

def assign_games(regime, n, rng):
    cfg = REGIMES[regime]
    sports = cfg['sports']; mpg = cfg['max_per_game']
    meta = []
    game = 0; in_game = 0; gsport = None
    for i in range(n):
        if in_game == 0 or in_game >= mpg:
            game += 1; in_game = 0
            gsport = sports[rng.integers(len(sports))]
        in_game += 1
        meta.append((gsport, game, leg_kind_b(cfg['kind'], gsport)))
    return meta

def corr_matrix(meta):
    n = len(meta); C = np.eye(n)
    for i in range(n):
        for j in range(i + 1, n):
            r = pair_rho(*meta[i], *meta[j])
            C[i, j] = C[j, i] = r
    return C

def nearest_pd_chol(C):
    C = np.asarray(C, float)
    w, v = np.linalg.eigh(C)
    w = np.clip(w, 1e-6, None)
    C2 = v @ np.diag(w) @ v.T
    d = np.sqrt(np.diag(C2)); C2 = C2 / np.outer(d, d)
    return np.linalg.cholesky(C2 + 1e-8 * np.eye(len(C)))

class TCdf:
    def __init__(self, df, device):
        import torch
        from scipy.stats import t as tdist
        grid = np.concatenate([-np.geomspace(1e-3, 80, 4000)[::-1], [0.0], np.geomspace(1e-3, 80, 4000)])
        vals = tdist.cdf(grid, df)
        self.x = torch.tensor(grid, dtype=torch.float32, device=device)
        self.y = torch.tensor(vals, dtype=torch.float32, device=device)
    def __call__(self, z):
        import torch
        z = z.clamp(-80, 80)
        idx = torch.searchsorted(self.x, z.contiguous()).clamp(1, len(self.x) - 1)
        x0 = self.x[idx - 1]; x1 = self.x[idx]; y0 = self.y[idx - 1]; y1 = self.y[idx]
        w = (z - x0) / (x1 - x0)
        return y0 + w * (y1 - y0)

def simulate_ticket_wins(C, df, p_legs, trials, device, seed, chunk=500000):
    'Return boolean array [trials]: ticket wins iff all legs hit (Gaussian / Student-t copula).'
    import torch
    n = len(p_legs)
    L = torch.tensor(nearest_pd_chol(C), dtype=torch.float32, device=device)
    p = torch.tensor(np.asarray(p_legs, np.float32), device=device)
    gen = torch.Generator(device=device); gen.manual_seed(seed)
    tcdf = TCdf(df, device) if (df is not None and np.isfinite(df)) else None
    outs = []
    done = 0
    while done < trials:
        b = min(chunk, trials - done)
        z = torch.randn(b, n, generator=gen, device=device)
        x = z @ L.T
        if tcdf is not None:
            w = torch.distributions.Chi2(float(df)).sample((b,)).to(device)
            x = x / torch.sqrt(w / df)[:, None]
            u = tcdf(x)
        else:
            u = torch.special.ndtr(x)
        outs.append((u <= p[None, :]).all(dim=1).cpu().numpy())
        done += b
    return np.concatenate(outs, 0)

def build_ticket(floor, target, het_sd, rng):
    'Leg asks >= floor whose combined gross multiple 1/prod(asks) is inside [target, TARGET_BAND*target).'
    if het_sd > 0:
        base = np.clip(floor + het_sd * 0.5 + rng.normal(0, het_sd, MAX_LEGS), floor, 0.985)
    else:
        base = np.full(MAX_LEGS, floor)
    logp = np.cumsum(np.log(base))
    for n in range(2, MAX_LEGS + 1):
        gross = math.exp(-logp[n - 1])
        if gross >= target:
            if gross < TARGET_BAND * target:
                return base[:n].copy(), gross
            return None, gross
    return None, None

def ticket_economics(asks, gross, haircut):
    P = 1.0 / gross
    fee = FEE_K * P * (1 - P)
    cost = P + fee
    payout_mult_net = haircut / cost
    return P, fee, cost, payout_mult_net

def kelly_fraction(pw, M):
    b = M - 1.0
    if b <= 0: return 0.0
    f = (pw * b - (1 - pw)) / b
    return float(max(0.0, f))

def stage_b(out, device, trials, smoke):
    ckdir = os.path.join(out, 'ckpt_stage_b'); os.makedirs(ckdir, exist_ok=True)
    configs = []; infeasible = []
    for regime in REGIMES:
        for floor in FLOORS:
            for het_name, het_sd in HET.items():
                for T in TARGETS:
                    asks, gross = build_ticket(floor, T, het_sd, np.random.default_rng(int(T * 100 + floor * 1000 + het_sd * 1e4)))
                    if asks is None:
                        infeasible.append({'regime': regime, 'floor': floor, 'het': het_name, 'target': T,
                                           'reason': 'no integer leg count puts combined gross multiple inside [T, 1.25T) with every leg ask >= floor',
                                           'nearest_gross': None if gross is None else round(float(gross), 3)})
                        continue
                    configs.append({'regime': regime, 'floor': floor, 'het': het_name, 'target': T, 'asks': asks, 'gross': gross})
    per = max(200, trials // max(1, len(configs) * len(DFS) * len(STRESS)))
    if smoke: per = min(per, 3000)
    nsim = len(configs) * len(DFS) * len(STRESS)
    log(f'stage B configs {len(configs)} feasible tickets, infeasible {len(infeasible)}, trials/sim {per}, sims {nsim}, planned trials {per*nsim}')
    rows = []; total = 0; k = 0
    t_start = time.time()
    for ci, c in enumerate(configs):
        asks = c['asks']; n = len(asks)
        meta = assign_games(c['regime'], n, np.random.default_rng(1000 + ci))
        C = corr_matrix(meta)
        games = len(set(g for _, g, _ in meta))
        for df in DFS:
            for st in STRESS:
                k += 1
                key = f"{c['regime']}|{c['floor']}|{c['het']}|{c['target']}|{df}|{st}"
                fp = os.path.join(ckdir, f'sim_{ci}_{df}_{st}.json')
                if os.path.exists(fp):
                    with open(fp) as f: rr = json.load(f)
                    rows.extend(rr); total += per; continue
                p_true = np.clip(asks + st, 0.01, 0.995)
                wins = simulate_ticket_wins(C, df, p_true, per, device, seed=k)
                total += per
                pw = float(wins.mean())
                se = math.sqrt(max(pw * (1 - pw), 1e-12) / per)
                p_ind_true = float(np.prod(p_true)); p_ind_ask = float(np.prod(asks))
                rr = []
                for hc in HAIRCUTS:
                    P, fee, cost, M = ticket_economics(asks, c['gross'], hc)
                    ev = pw * M - 1.0
                    kf = kelly_fraction(pw, M)
                    rr.append({
                        'regime': c['regime'], 'regime_desc': REGIMES[c['regime']]['desc'], 'shadow_sport': c['regime'].startswith('ncaab'),
                        'floor': c['floor'], 'het': c['het'], 'target': c['target'], 'copula_df': df, 'stress': st, 'haircut': hc,
                        'n_legs': int(n), 'n_games': int(games), 'max_legs_per_game': REGIMES[c['regime']]['max_per_game'],
                        'mean_leg_ask': round(float(asks.mean()), 4), 'min_leg_ask': round(float(asks.min()), 4),
                        'combined_price': round(P, 6), 'gross_multiple': round(float(c['gross']), 3),
                        'fee_per_contract': round(fee, 6), 'allin_cost': round(cost, 6),
                        'net_payout_multiple': round(M, 3),
                        'p_win': round(pw, 6), 'p_win_se': round(se, 6),
                        'indep_product_true': round(p_ind_true, 6), 'indep_product_ask': round(p_ind_ask, 6),
                        'corr_uplift_vs_indep': round(pw / p_ind_true, 4) if p_ind_true > 0 else None,
                        'ev_per_dollar': round(ev, 4), 'kelly_f': round(kf, 5),
                        'trials': int(per),
                    })
                tmp = fp + '.tmp'
                with open(tmp, 'w') as f: json.dump(rr, f, default=_jd)
                os.replace(tmp, fp)
                rows.extend(rr)
                if k % 50 == 0 or k == nsim:
                    log(f'  [{k}/{nsim}] {key}: legs {n} gross {c["gross"]:.1f} p_win {pw:.5f} cum_trials {total} ({time.time()-t_start:.0f}s)')
    grid = pd.DataFrame(rows)
    grid.to_csv(os.path.join(out, 'batch04_stage_b_floor_grid.csv'), index=False)
    log(f'stage B grid done: rows {len(grid)}, trials simulated {total}')
    port = portfolio_sims(grid, device, smoke)
    return grid, infeasible, port, total

def portfolio_sims(grid, device, smoke):
    'Bankroll paths for the grid (one ticket per cell per slate), sizing rules, 30- and 180-slate horizons.'
    import torch
    res = {'horizons': {}, 'notes': ['haircut 0.90 pricing; tickets priced from their own combined leg price incl. Kalshi fee']}
    if len(grid) == 0: return res
    g = grid[(grid.haircut == 0.90)]
    n_paths = 4000 if smoke else 20000
    bankroll0 = 100.0
    sizing = {'flat_1usd': None, 'pct_0.5': 0.005, 'pct_1': 0.01, 'pct_2': 0.02, 'quarter_kelly_cap2pct': 'qk'}
    for horizon in [30, 180]:
        hres = []
        for (regime, df, st), sub in g.groupby(['regime', 'copula_df', 'stress']):
            cells = sub.sort_values(['target', 'floor'])
            pw = torch.tensor(cells.p_win.values.astype(np.float32), device=device)
            M = torch.tensor(cells.net_payout_multiple.values.astype(np.float32), device=device)
            kf = torch.tensor(cells.kelly_f.values.astype(np.float32), device=device)
            nc = len(cells)
            for sname, sval in sizing.items():
                gen = torch.Generator(device=device); gen.manual_seed(horizon + nc)
                bank = torch.full((n_paths,), bankroll0, device=device)
                peak = bank.clone(); maxdd = torch.zeros(n_paths, device=device)
                first_hit = torch.full((n_paths,), -1.0, device=device)
                hits = torch.zeros(n_paths, device=device)
                ruined = torch.zeros(n_paths, dtype=torch.bool, device=device)
                for day in range(horizon):
                    u = torch.rand((n_paths, nc), generator=gen, device=device)
                    w = u < pw[None, :]
                    if sval is None:
                        stake = torch.ones((n_paths, nc), device=device)
                    elif sval == 'qk':
                        stake = bank[:, None] * torch.clamp(0.25 * kf, max=0.02)[None, :]
                    else:
                        stake = bank[:, None] * sval
                    stake = torch.minimum(stake, bank[:, None] / nc)
                    pnl = torch.where(w, stake * (M[None, :] - 1.0), -stake).sum(1)
                    bank = torch.clamp(bank + pnl, min=0.0)
                    hits += w.sum(1)
                    newly = (first_hit < 0) & (w.any(1))
                    first_hit = torch.where(newly, torch.full_like(first_hit, float(day + 1)), first_hit)
                    peak = torch.maximum(peak, bank)
                    maxdd = torch.maximum(maxdd, (peak - bank) / peak.clamp(min=1e-9))
                    ruined |= bank < 1.0
                fh = first_hit[first_hit > 0]
                hres.append({
                    'horizon_slates': horizon, 'regime': regime, 'copula_df': float(df), 'stress': float(st), 'sizing': sname,
                    'cells': int(nc), 'paths': n_paths,
                    'median_final_bankroll': round(float(bank.median()), 2),
                    'mean_final_bankroll': round(float(bank.mean()), 2),
                    'p05_final_bankroll': round(float(torch.quantile(bank, 0.05)), 2),
                    'p_loss': round(float((bank < bankroll0).float().mean()), 4),
                    'p_ruin_below_1': round(float(ruined.float().mean()), 4),
                    'median_max_drawdown': round(float(maxdd.median()), 4),
                    'p95_max_drawdown': round(float(torch.quantile(maxdd, 0.95)), 4),
                    'mean_grid_hits': round(float(hits.mean()), 3),
                    'p_any_hit': round(float((first_hit > 0).float().mean()), 4),
                    'median_slates_to_first_hit': (round(float(fh.median()), 1) if len(fh) else None),
                })
        res['horizons'][str(horizon)] = hres
        log(f'portfolio sims horizon {horizon}: {len(hres)} rows')
    best = []
    gg = grid[(grid.haircut == 0.90) & (~grid.shadow_sport)]
    cols = ['target', 'floor', 'stress', 'regime', 'copula_df', 'het', 'n_legs', 'gross_multiple', 'net_payout_multiple', 'p_win', 'ev_per_dollar', 'kelly_f']
    for (T, fl, st), sub in gg.groupby(['target', 'floor', 'stress']):
        b = sub.sort_values('ev_per_dollar', ascending=False).iloc[0]
        best.append({k: (float(b[k]) if isinstance(b[k], (float, np.floating)) else (int(b[k]) if isinstance(b[k], (int, np.integer)) else b[k])) for k in cols})
    res['best_by_cell_haircut90'] = best
    return res

# ----------------------------------------------------------------------------- stage C report
def fmt(x, nd=4):
    if x is None: return '-'
    try:
        if isinstance(x, (float, np.floating)) and not np.isfinite(x): return '-'
        if isinstance(x, (int, np.integer)): return str(int(x))
        return f'{float(x):.{nd}f}'
    except Exception:
        return str(x)

def write_md(rep, path):
    A = [].append
    lines: list = []
    A = lines.append
    A('# Runpod GPU Batch 04 - Blowout-Minutes / Vacated-Usage Regime Models + 10M-Trial CUDA Kalshi Floor-Test Grid Optimizer')
    A('')
    A(f"Generated {rep['generated']} PT. Research only; safe exported files only; core 6 sports (NCAAB shadow-only).")
    A('')
    A(f"Device: {rep['env'].get('gpu_name')} | torch {rep['env'].get('torch')} | Stage B trials simulated: {rep['stage_b'].get('trials_simulated')}")
    A('')
    A('## Stage A - regime model scores (Brier delta vs market ask; positive = model better)')
    A('')
    A('| split | sport | dim | segment | n | hit | ask | ask Brier | resid-MLP dBrier | XGB dBrier | CatB dBrier | LGB(cpu) dBrier | Ens dBrier | EnsShrink dBrier |')
    A('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for r in rep['stage_a']['segments']:
        if r['dim'] not in ('all', 'blowout', 'blowout_x_side', 'prot', 'vacated', 'usage', 'realized_margin_expost_diagnostic', 'favdog'): continue
        if r['sport'] not in ('ALL', 'NBA', 'NHL', 'NFL'): continue
        A(f"| {r['split']} | {r['sport']} | {r['dim']} | {r['segment']} | {r['n']} | {fmt(r.get('hit_rate'))} | {fmt(r.get('mean_ask'))} | {fmt(r.get('ask_brier'),5)} | " +
          ' | '.join(fmt(r.get(m + '_brier_delta_vs_ask'), 5) for m in ['torch_resid', 'xgboost_cuda', 'catboost_gpu', 'lightgbm_cpu', 'ensemble', 'ens_shrink']) + ' |')
    A('')
    A('## Promotion gate (hardened)')
    A('')
    A('PROMOTE only if ALL: forward_n >= 50 AND forward_wins >= 3 AND forward_losses >= 3; walk-forward OOS min(game,date)-clustered t >= 2.0 AND forward min(game,date)-clustered t >= 3.0; forward Bonferroni p < 0.05; forward BH q < 0.05; forward Brier delta vs ask > 0; positive EV after fee in both; sport not NCAAB; real market asks only (synthetic/p0 baselines capped at SHADOW).')
    A('')
    cs = rep['stage_a']['candidates']
    cnt = {}
    for c in cs: cnt[c['status']] = cnt.get(c['status'], 0) + 1
    A(f"Candidates evaluated: {len(cs)}; status counts: {json.dumps(cnt)}")
    A('')
    A('| status | segment | sport | rule | WF n | WF EV | WF min t | Fwd n | Fwd W/L | Fwd EV | Fwd min t | Bonf p | BH q | Fwd Brier delta | reasons |')
    A('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    order = {'PROMOTE': 0, 'SHADOW': 1, 'REJECT': 2}
    srt = sorted(cs, key=lambda c: (order.get(c['status'], 3), -((c['forward'] or {}).get('t_min_clustered') or -99)))
    for c in srt[:60]:
        w = c['wf']; f = c['forward'] or {}
        A(f"| {c['status']} | {c['segment']} | {c['sport']} | {c['rule']} | {w.get('n')} | {fmt(w.get('ev_per_contract_after_fee'))} | {fmt(w.get('t_min_clustered'),2)} | " +
          f"{f.get('n', 0)} | {f.get('wins', 0)}/{f.get('losses', 0)} | {fmt(f.get('ev_per_contract_after_fee'))} | {fmt(f.get('t_min_clustered'),2)} | {fmt(c.get('forward_bonf_p'))} | {fmt(c.get('forward_bh_q'))} | {fmt(f.get('brier_delta_vs_ask_segment'),5)} | {'; '.join(c['reasons'])[:220]} |")
    A('')
    A('## Stage B - Floor-Test Grid (payout derived from each ticket combined leg price; Kalshi fee included)')
    A('')
    sb = rep['stage_b']
    A(f"Feasible ticket configs: {sb.get('n_configs')}; infeasible target/floor combos: {len(sb.get('infeasible', []))}.")
    A('')
    A('| target | floor | regime | df | stress | legs | gross mult | net mult (hc .90) | p_win | indep true | corr uplift | EV/$ | Kelly f |')
    A('|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for r in sb.get('grid_view', []):
        A(f"| {r['target']} | {r['floor']} | {r['regime']} | {r['copula_df']} | {r['stress']} | {r['n_legs']} | {fmt(r['gross_multiple'],2)} | {fmt(r['net_payout_multiple'],2)} | {fmt(r['p_win'],5)} | {fmt(r['indep_product_true'],5)} | {fmt(r['corr_uplift_vs_indep'],3)} | {fmt(r['ev_per_dollar'])} | {fmt(r['kelly_f'],4)} |")
    A('')
    A('## Portfolio (best sizing per horizon by median final bankroll, haircut 0.90)')
    A('')
    A('| horizon | regime | df | stress | sizing | median final | p05 final | p(loss) | p(ruin) | median maxDD | p(any hit) | median slates to first hit |')
    A('|---|---|---|---|---|---|---|---|---|---|---|---|')
    for r in sb.get('portfolio_view', []):
        A(f"| {r['horizon_slates']} | {r['regime']} | {r['copula_df']} | {r['stress']} | {r['sizing']} | {fmt(r['median_final_bankroll'],2)} | {fmt(r['p05_final_bankroll'],2)} | {fmt(r['p_loss'])} | {fmt(r['p_ruin_below_1'])} | {fmt(r['median_max_drawdown'])} | {fmt(r['p_any_hit'])} | {fmt(r['median_slates_to_first_hit'],1)} |")
    A('')
    A('## Notes')
    A('')
    for n in rep.get('notes', []): A(f'- {n}')
    with open(path, 'w') as f: f.write('\n'.join(lines) + '\n')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data-dir', default='/root/batch04/data')
    ap.add_argument('--out-dir', default='/root/batch04/out')
    ap.add_argument('--trials', type=int, default=10000000)
    ap.add_argument('--smoke', action='store_true')
    ap.add_argument('--cpu', action='store_true')
    ap.add_argument('--skip-a', action='store_true')
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    import torch
    gpu = torch.cuda.is_available() and not args.cpu
    device = 'cuda' if gpu else 'cpu'
    env = {'torch': torch.__version__, 'cuda_available': torch.cuda.is_available(), 'device_used': device,
           'gpu_name': torch.cuda.get_device_name(0) if torch.cuda.is_available() else None}
    for mod in ['xgboost', 'lightgbm', 'catboost', 'numpy', 'pandas', 'scipy', 'sklearn', 'pyarrow']:
        try: env[mod] = __import__(mod).__version__
        except Exception as e: env[mod] = f'missing: {e}'
    log('env', json.dumps(env))
    notes = [
        'LightGBM runs on CPU only (device_type=cpu); no LightGBM CUDA probing. XGBoost (device=cuda), CatBoost (task_type=GPU) and PyTorch use the GPU.',
        'All Stage A models learn residuals from the market logit (base margin / init score / residual head), so predictions start at the market ask.',
        'Blowout regime uses pregame expected margin only: NBA f_blowout, NFL f_abs_spread, NHL |close_ml-0.5|*12 (scaled), NCAAB spread line or moneyline-prob scaled. Realized margins from legs_all are used only as an ex-post diagnostic bucket.',
        'Vacated-usage proxy: regulars (listed in >=3 of the previous 5 games of the same game-listing group) absent from the current listing, weighted by prior usage. NBA/NFL listings pool both teams (team labels unavailable) so this is a game-level proxy; NHL uses full dressed rosters with team labels from fs_nhl_dataset.',
        'Favorite/underdog is identifiable pregame only for NCAAB team markets; player props lack team labels, so fav_dog=unknown elsewhere.',
        'Forward fs_parlay_forward_legs lacks f_* features: NBA player state (f_mean, minutes, pace) carried from each player final historical state; blowout regime mostly unknown on forward fs rows.',
        'legs_all.jsonl real graded Kalshi legs (Dec 2026) are an additional forward set with true PROT tickers and real Kalshi asks.',
        'MLB (mlb_wf_legs p0) and NCAAF (ncaaf_oof p0) prices are treated as synthetic/p0 baselines: any candidate touching them is capped at SHADOW.',
        'PROT-style proxy on historical legs = player-prop YES, ask >= 0.80, line <= prior player mean (Batch 01/02 definition).',
        'Stage B pricing fix vs Batch 03: payout multiple = haircut / (P + 0.07*P*(1-P)) where P = prod(leg asks); a ticket maps to target T only when 1/P is in [T, 1.25T). No fixed target multiple is paired with unrelated legs.',
        'Stress: true leg hit probability = leg ask + stress (0, -2, -4, -6 pp); -6 pp matches the real PROT pattern of ~82% realized vs ~88% priced.',
        'Kalshi fee approximated as 0.07*P*(1-P) per $1-payout contract on the combined price.',
    ]
    src = load_sources(args.data_dir)
    src['dd'] = args.data_dir
    seg_rows, cands, ntests = [], [], 0
    meta = {}
    if not args.skip_a:
        df = prepare_stage_a(src, args.out_dir)
        oos, meta = stage_a(df, args.out_dir, device, gpu, args.smoke)
        seg_rows, cands, ntests = stage_a_eval(oos)
        log(f'stage A eval: segments {len(seg_rows)}, candidates {len(cands)}, PROMOTE {sum(c["status"]=="PROMOTE" for c in cands)}')
    trials = args.trials
    grid, infeasible, port, total = stage_b(args.out_dir, device, trials, args.smoke)
    grid_view = []
    if len(grid):
        gv = grid[(grid.haircut == 0.90) & (grid.het == 'homogeneous') & (grid.stress.isin([0.0, -0.06])) & (grid.copula_df.isin([3.0, float('inf')]))]
        grid_view = gv.sort_values(['target', 'floor', 'regime', 'stress']).to_dict('records')[:400]
    pview = []
    for hz, rows in port.get('horizons', {}).items():
        pr = pd.DataFrame(rows)
        if len(pr) == 0: continue
        pr = pr[pr.stress.isin([0.0, -0.06]) & pr.copula_df.isin([3.0, float('inf')])]
        for (rg, dfv, st), sub in pr.groupby(['regime', 'copula_df', 'stress']):
            pview.append(sub.sort_values('median_final_bankroll', ascending=False).iloc[0].to_dict())
    rep = {
        'generated': time.strftime('%Y-%m-%d %H:%M:%S'), 'env': env, 'args': vars(args),
        'stage_a': {'meta': meta, 'segments': seg_rows, 'candidates': cands, 'n_tests': ntests,
                    'status_counts': {s: sum(c['status'] == s for c in cands) for s in ['PROMOTE', 'SHADOW', 'REJECT']}},
        'stage_b': {'trials_simulated': total, 'n_configs': int(grid[['regime', 'floor', 'het', 'target']].drop_duplicates().shape[0]) if len(grid) else 0,
                    'infeasible': infeasible, 'grid_view': grid_view, 'portfolio': port, 'portfolio_view': pview,
                    'rho_empirical_batch03': RHO_EMP},
        'notes': notes,
    }
    jdump(rep, os.path.join(args.out_dir, 'batch04_blowout_usage_parlay_opt_report.json'))
    write_md(rep, os.path.join(args.out_dir, 'batch04_blowout_usage_parlay_opt_report.md'))
    with open(os.path.join(args.out_dir, 'batch04.done'), 'w') as f: f.write('ok\n')
    log('DONE', 'status', rep['stage_a']['status_counts'])

if __name__ == '__main__':
    main()
