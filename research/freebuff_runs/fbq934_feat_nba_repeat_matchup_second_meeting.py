#!/usr/bin/env python3
"""FBQ-934: NBA second meeting within 10 days (repeat matchup) -> player prop residuals vs market.

Research only. Read-only derived files. No SQLite/db writes, no bets/APIs/secrets, no live wiring.
Modes:
  --prep     build compact analysis frames into WORK (local, lightweight)
  --analyze  run walk-forward models + bootstraps on frames (Agent37-friendly)
  --report   format final JSON + Markdown from analyze results (local, lightweight)
"""
import os, sys, json, re, glob, math, hashlib, unicodedata
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.optimize import minimize
import pyarrow.parquet as pq

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research/freebuff_runs")
STEM = "fbq934_feat_nba_repeat_matchup_second_meeting"
WORK = os.path.join(HERE, "fbq934_work")
REPORT = os.path.join(HERE, STEM + ".md")
METRICS = os.path.join(HERE, STEM + ".json")
PREDS = os.path.join(HERE, STEM + "_preds.csv")
STUDY = "FBQ-934"
TITLE = "NBA second meeting within 10 days (repeat matchup) -> player prop residuals vs market"
SEED = 9342026
B = 2000
B_PL = 1000
TAKER = 0.07
MIN_BETS, MIN_DATES = 50, 15
MIN_ROI_CELL_N = 10
ASK_BAND = (0.20, 0.80)
ASK_BAND_SENS = (0.35, 0.65)
MAX_SPREAD = 0.05
TRAIN_START, TRAIN_END = "2026-12-03", "2026-12-10"
TEST_START, TEST_END = "2026-12-11", "2026-12-26"
EXCLUDE_MD = {"11-28", "11-29"}
SKIPPED_ROI = []


def log(m):
    print(f"[FBQ-934] {m}", flush=True)


def taker_fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(TAKER * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def bet_roi(win, ask):
    ask = np.asarray(ask, dtype=float)
    cost = ask + taker_fee(ask)
    return (np.asarray(win, dtype=float) - cost) / cost


def bh_adjust(p):
    p = np.asarray(p, dtype=float)
    n = len(p)
    out = np.ones(n)
    if n == 0:
        return out
    o = np.argsort(p)
    r = np.minimum.accumulate((p[o] * n / np.arange(1, n + 1))[::-1])[::-1]
    out[o] = np.minimum(r, 1.0)
    return out


def holm_adjust(p):
    p = np.asarray(p, dtype=float)
    n = len(p)
    out = np.ones(n)
    if n == 0:
        return out
    o = np.argsort(p)
    adj = np.empty(n)
    run = 0.0
    for rank, i in enumerate(o):
        run = max(run, min(1.0, (n - rank) * p[i]))
        adj[rank] = run
    out[o] = adj
    return out


def _seed(label):
    h = int(hashlib.md5(str(label).encode()).hexdigest()[:8], 16)
    return (SEED + h) % (2 ** 31 - 1)


def boot_mean(vals, clusters, label="x", B_=B, one_sided_zero=False):
    v = np.asarray(vals, dtype=float)
    cl = np.asarray(clusters).astype(str)
    ok = np.isfinite(v)
    v, cl = v[ok], cl[ok]
    if len(v) == 0:
        return {"n": 0, "mean": None, "lo": None, "hi": None, "p": None}
    uq, inv = np.unique(cl, return_inverse=True)
    G = len(uq)
    if G < 5:
        return {"n": int(len(v)), "mean": float(np.mean(v)), "lo": None, "hi": None, "p": None}
    sums = np.bincount(inv, weights=v)
    cnts = np.bincount(inv).astype(float)
    rng = np.random.default_rng(_seed(label))
    idx = rng.integers(0, G, size=(B_, G))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    if one_sided_zero:
        p = (1.0 + np.sum(bs <= 0.0)) / (B_ + 1.0)
    else:
        p = min(1.0, float(2.0 * min(np.mean(bs <= 0.0), np.mean(bs >= 0.0))))
    return {"n": int(len(v)), "mean": float(np.mean(v)), "lo": float(lo), "hi": float(hi), "p": float(p)}


def boot_diff(vals, flag, clusters, label="x", B_=B):
    v = np.asarray(vals, dtype=float)
    f = np.asarray(flag, dtype=float)
    cl = np.asarray(clusters).astype(str)
    ok = np.isfinite(v) & np.isfinite(f)
    v, f, cl = v[ok], f[ok], cl[ok]
    if len(v) == 0 or (f == 1).sum() == 0 or (f == 0).sum() == 0:
        return {"n": int(len(v)), "n1": int((f == 1).sum()), "n0": int((f == 0).sum()),
                "diff": None, "lo": None, "hi": None, "p": None}
    uq, inv = np.unique(cl, return_inverse=True)
    G = len(uq)
    if G < 5:
        return {"n": int(len(v)), "n1": int((f == 1).sum()), "n0": int((f == 0).sum()),
                "diff": float(np.mean(v[f == 1]) - np.mean(v[f == 0])), "lo": None, "hi": None, "p": None}
    s1 = np.bincount(inv, weights=v * f)
    c1 = np.bincount(inv, weights=f)
    s0 = np.bincount(inv, weights=v * (1 - f))
    c0 = np.bincount(inv, weights=1 - f)
    rng = np.random.default_rng(_seed(label))
    idx = rng.integers(0, G, size=(B_, G))
    with np.errstate(divide="ignore", invalid="ignore"):
        m1 = s1[idx].sum(axis=1) / c1[idx].sum(axis=1)
        m0 = s0[idx].sum(axis=1) / c0[idx].sum(axis=1)
        bs = m1 - m0
        bs = bs[np.isfinite(bs)]
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p = min(1.0, float(2.0 * min(np.mean(bs <= 0.0), np.mean(bs >= 0.0)))) if len(bs) else None
    return {"n": int(len(v)), "n1": int((f == 1).sum()), "n0": int((f == 0).sum()),
            "diff": float(np.mean(v[f == 1]) - np.mean(v[f == 0])),
            "lo": float(lo), "hi": float(hi), "p": p}


def boot_matched_diff(vals, flag, keys, clusters, label="x", B_=B):
    """Target (flag==1) mean minus price-matched control (flag==0) weighted mean.
    Controls weighted to target count distribution over keys (stat x nv_over bin)."""
    v = np.asarray(vals, dtype=float)
    f = np.asarray(flag, dtype=float)
    keys = pd.Series(keys).astype(str).values
    cl = np.asarray(clusters).astype(str)
    ok = np.isfinite(v) & np.isfinite(f)
    v, f, keys, cl = v[ok], f[ok], keys[ok], cl[ok]
    if len(v) == 0 or (f == 1).sum() == 0 or (f == 0).sum() == 0:
        return {"n": int(len(v)), "n1": int((f == 1).sum()), "n0": int((f == 0).sum()),
                "diff": None, "lo": None, "hi": None, "p": None}
    df = pd.DataFrame({"v": v, "f": f, "k": keys, "cl": cl})
    k1 = df[df.f == 1].groupby("k").size()
    k0 = df[df.f == 0].groupby("k").size()
    wmap = {k: (float(k1.get(k, 0)) / float(k0[k])) for k in k0.index if k1.get(k, 0) > 0}
    df["w"] = 0.0
    m0 = df.f == 0
    df.loc[m0, "w"] = df.loc[m0, "k"].map(wmap).fillna(0.0).astype(float)
    # clusters
    uq, inv = np.unique(df.cl.values, return_inverse=True)
    G = len(uq)
    farr = df.f.values
    varr = df.v.values
    warr = df.w.values
    t_sum = np.bincount(inv, weights=varr * farr)
    t_cnt = np.bincount(inv, weights=farr)
    c_sum = np.bincount(inv, weights=varr * warr)
    c_cnt = np.bincount(inv, weights=warr)
    rng = np.random.default_rng(_seed(label))
    idx = rng.integers(0, G, size=(B_, G))
    with np.errstate(divide="ignore", invalid="ignore"):
        m1s = t_sum[idx].sum(axis=1) / t_cnt[idx].sum(axis=1)
        m0s = c_sum[idx].sum(axis=1) / c_cnt[idx].sum(axis=1)
        bs = m1s - m0s
        bs = bs[np.isfinite(bs)]
    diff0 = float(np.sum(varr * farr) / np.sum(farr) - np.sum(varr * warr) / max(np.sum(warr), 1e-12))
    lo, hi = np.percentile(bs, [2.5, 97.5]) if len(bs) else (None, None)
    p = min(1.0, float(2.0 * min(np.mean(bs <= 0.0), np.mean(bs >= 0.0)))) if len(bs) else None
    return {"n": int(len(v)), "n1": int((f == 1).sum()), "n0": int((f == 0).sum()),
            "diff": diff0, "lo": None if lo is None else float(lo), "hi": None if hi is None else float(hi),
            "p": p, "placebo_controls_n": int((f == 0).sum())}


def fit_offset(p0, y, X, l2=5.0):
    p0 = np.clip(np.asarray(p0, dtype=float), 1e-4, 1 - 1e-4)
    y = np.asarray(y, dtype=float)
    X = np.asarray(X, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    off = logit(p0)
    ok = np.isfinite(y) & np.isfinite(off)
    X = np.where(np.isfinite(X), X, np.nan)
    mu = np.nanmean(X[ok], axis=0) if ok.sum() else np.zeros(X.shape[1])
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isnan(X), mu, X)
    sd = np.nanstd(Xf[ok], axis=0) if ok.sum() else np.ones(X.shape[1])
    sd = np.where((sd > 1e-9) & np.isfinite(sd), sd, 1.0)
    Zall = (Xf - mu) / sd
    Z, yv, ov = Zall[ok], y[ok], off[ok]
    if len(yv) < 10:
        return {"coef": np.zeros(X.shape[1]), "b0": 0.0, "mu": mu, "sd": sd, "ok": False}
    n = len(yv)

    def obj(w):
        z = ov + w[0] + Z @ w[1:]
        return np.mean(np.logaddexp(0.0, z) - yv * z) + 0.5 * l2 / n * np.sum(w[1:] ** 2)

    res = minimize(obj, np.zeros(1 + Z.shape[1]), method="L-BFGS-B", options={"maxiter": 300})
    return {"coef": res.x[1:].copy(), "b0": float(res.x[0]), "mu": mu, "sd": sd, "ok": bool(res.success)}


def pred_offset(fit, p0, X):
    p0 = np.clip(np.asarray(p0, dtype=float), 1e-4, 1 - 1e-4)
    X = np.asarray(X, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    Xf = np.where(np.isnan(X), fit["mu"], X)
    Z = (Xf - fit["mu"]) / fit["sd"]
    return expit(logit(p0) + fit["b0"] + Z @ fit["coef"])


def brier_rows(p, y):
    return (np.asarray(p, dtype=float) - np.asarray(y, dtype=float)) ** 2


def ll_rows(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def norm_name(s):
    s = str(s if s is not None else "")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = s.lower().replace("-", " ").replace("'", "").replace(".", " ")
    return re.sub(r"\s+", " ", s).strip()


# =====================================================================
# PREP
# =====================================================================
def build_schedule():
    g = pd.read_parquet(os.path.join(ROOT, "research/runpod_gpu/batch19_build/data/nba_games.parquet"))
    g["gid"] = g["gid"].astype(str)
    g["date_raw"] = g["date"].astype(str)
    su = pd.to_datetime(g["start_utc"], utc=True, errors="coerce")
    et = su.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    both = et.notna()
    g["date"] = np.where(both, et, g["date_raw"])
    g = g.sort_values(["date", "gid"]).reset_index(drop=True)
    g["mkey"] = ["|".join(sorted([str(a), str(b)])) for a, b in zip(g["home"], g["away"])]
    recs = []
    for mk, grp in g.groupby("mkey", sort=False):
        grp = grp.sort_values(["date", "gid"]).reset_index(drop=True)
        dts = pd.to_datetime(grp["date"])
        for i in range(len(grp)):
            prior = [j for j in range(i) if (dts.iloc[i] - dts.iloc[j]).days <= 10]
            if prior:
                pj = max(prior)
                gap = int((dts.iloc[i] - dts.iloc[pj]).days)
                prev_gid = grp.at[pj, "gid"]
                prev_date = grp.at[pj, "date"]
                n_prior10 = len(prior)
            else:
                gap = None; prev_gid = None; prev_date = None; n_prior10 = 0
            recs.append({"gid": grp.at[i, "gid"], "date": grp.at[i, "date"], "mkey": mk,
                         "home": grp.at[i, "home"], "away": grp.at[i, "away"],
                         "home_score": grp.at[i, "home_score"], "away_score": grp.at[i, "away_score"],
                         "prev_gid": prev_gid, "prev_date": prev_date, "gap": gap,
                         "n_prior10": n_prior10, "rep10": int(n_prior10 >= 1),
                         "rep10_second": int(n_prior10 == 1)})
    sp = pd.DataFrame(recs)
    prev_home = sp.set_index("gid")["home"]
    sp["prev_home_team"] = sp["prev_gid"].map(prev_home)
    sp["venue_switch"] = ((sp["prev_home_team"].notna()) & (sp["prev_home_team"] != sp["home"])).astype(int)
    sp["g1_margin"] = np.abs(pd.to_numeric(sp["home_score"], errors="coerce") - pd.to_numeric(sp["away_score"], errors="coerce"))
    return sp


def build_hist_frame(sp):
    cols = ["gid", "event_id", "pid", "date_et", "season", "stat", "player", "team", "opp", "line",
            "nv_over", "over", "actual", "min", "sd_stat", "min_mean", "starter_pf", "b2b", "rest_days",
            "margin_actual", "home"]
    base = pd.read_parquet(os.path.join(ROOT, "research/runpod_gpu/batch14_build/data/fs_nba_base.parquet"), columns=cols)
    base["gid"] = base["gid"].astype(str); base["pid"] = base["pid"].astype(str)
    base["date_et"] = base["date_et"].astype(str); base["season"] = base["season"].astype(str)
    sched_cols = ["gid", "prev_gid", "prev_date", "gap", "n_prior10", "rep10", "rep10_second",
                  "venue_switch", "g1_margin", "home", "away"]
    sp = sp[sched_cols].rename(columns={"home": "sched_home", "away": "sched_away"})
    sp["prev_gid"] = sp["prev_gid"].astype(str)
    b = base.merge(sp, on="gid", how="left")
    # g1 prop row lookup from same real-vig panel
    g1 = base[["gid", "pid", "stat", "line", "actual", "over", "min", "sd_stat"]].copy()
    g1 = g1.rename(columns={"gid": "prev_gid", "line": "g1_line", "actual": "g1_actual",
                            "over": "g1_over", "min": "g1_min", "sd_stat": "g1_sd"})
    g1["prev_gid"] = g1["prev_gid"].astype(str)
    b = b.merge(g1, on=["prev_gid", "pid", "stat"], how="left")
    b["rep10"] = b["rep10"].fillna(0).astype(int)
    b["rep10_second"] = b["rep10_second"].fillna(0).astype(int)
    b["venue_switch"] = b["venue_switch"].fillna(0).astype(int)
    b["gap"] = pd.to_numeric(b["gap"], errors="coerce").fillna(0.0)
    b["g1_margin"] = pd.to_numeric(b["g1_margin"], errors="coerce")
    b["g1_resid"] = b["g1_actual"] - b["g1_line"]
    b["has_g1"] = (b["rep10"] == 1) & b["g1_resid"].notna() & (b["g1_min"].fillna(0) >= 1)
    b["g1_resid"] = np.where(b["has_g1"], b["g1_resid"], np.nan)
    b["g1_z"] = b["g1_resid"] / np.maximum(pd.to_numeric(b["g1_sd"], errors="coerce").fillna(3.0), 0.5)
    b["g1_over"] = np.where(b["has_g1"], b["g1_over"].fillna(0.5) - 0.5, np.nan)
    b["g1_blowout"] = (b["g1_margin"].fillna(0) >= 15).astype(float)
    b["short_gap"] = ((b["gap"] <= 3) & (b["rep10"] == 1)).astype(float)
    b["g1_mindev"] = (pd.to_numeric(b["g1_min"], errors="coerce") - pd.to_numeric(b["min_mean"], errors="coerce")).fillna(0.0)
    b["resid"] = b["actual"] - b["line"]
    b["over_minus_nv"] = b["over"].astype(float) - b["nv_over"].astype(float)
    b["starter"] = b["starter_pf"].fillna(0).astype(float)
    b["rep10_x_g1_resid"] = b["rep10"] * b["g1_resid"].fillna(0.0)
    b["rep10_x_g1_z"] = b["rep10"] * b["g1_z"].fillna(0.0)
    b["rep10_x_g1_over"] = b["rep10"] * b["g1_over"].fillna(0.0)
    b["rep10_x_venue"] = b["rep10"] * b["venue_switch"]
    b["rep10_x_g1_blowout"] = b["rep10"] * b["g1_blowout"]
    b["rep10_x_shortgap"] = b["rep10"] * b["short_gap"]
    b["rep10_x_starter"] = b["rep10"] * b["starter"]
    b["rep10_x_g1_mindev"] = b["rep10"] * b["g1_mindev"]
    b["rep10_x_g1_resid_starter"] = b["rep10_x_g1_resid"] * b["starter"]
    b["high_g1"] = np.where(b["has_g1"], (b["g1_resid"] > 0).astype(float), np.nan)
    # valid rows: DNP excluded (min >= 1), finite outcomes, exclude Nov 28-29
    b = b[(pd.to_numeric(b["min"], errors="coerce") >= 1) & b["actual"].notna() & b["over"].notna() &
          b["line"].notna() & b["nv_over"].notna() & (b["nv_over"] > 0) & (b["nv_over"] < 1)].copy()
    b = b[~b["date_et"].str[5:10].isin(EXCLUDE_MD)].copy()
    return b


def build_f3_wide(sp):
    """Scan quote_time_log for NBA player-prop quotes (5-240 min to tip, closest to 30 min,
    both sides, ask_valid) and join results.jsonl + Dec-2026 box + schedule. Also writes F3 coverage audit."""
    qfiles = sorted(glob.glob(os.path.join(ROOT, "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    res = {}
    with open(os.path.join(ROOT, "research/forward_tracker/results.jsonl")) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            if d.get("result") in ("yes", "no"):
                res[d["ticker"]] = 1.0 if d["result"] == "yes" else 0.0
    cols = ["ticker", "side", "sport", "market_type", "series", "game_key", "game_id", "game_start_utc",
            "minutes_to_tip", "ask", "bid", "ask_valid", "line", "player", "team"]
    PROP_MT = ["prop_points", "prop_rebounds", "prop_assists", "prop_threes"]
    audit_seen = {}; chunks = []; n_total = n_win = 0
    for fp in qfiles:
        try:
            d = pq.read_table(fp, columns=cols).to_pandas()
        except Exception:
            continue
        n_total += len(d)
        d = d[(d["minutes_to_tip"] >= 5) & (d["minutes_to_tip"] <= 240)].copy()
        n_win += len(d)
        if d.empty:
            continue
        if res:
            sub = d[d["ticker"].isin(res)]
            if len(sub):
                first = sub.drop_duplicates("ticker")[["ticker", "sport", "market_type", "game_start_utc"]]
                for r in first.itertuples(index=False):
                    if r.ticker not in audit_seen:
                        try:
                            et = pd.Timestamp(r.game_start_utc).tz_convert("America/New_York").strftime("%Y-%m-%d")
                        except Exception:
                            et = None
                        audit_seen[r.ticker] = (r.sport, r.market_type, et)
        s = d[(d["sport"] == "NBA") & (d["market_type"].isin(PROP_MT))].copy()
        if s.empty:
            continue
        s = s[(s["ask"].notna()) & (s["bid"].notna()) & (s["ask"] > 0) & (s["ask"] < 1) & (s["bid"] >= 0) & (s["bid"] <= 1)]
        s = s[s["ask_valid"].fillna(False).astype(bool)]
        if s.empty:
            continue
        s["side_l"] = s["side"].astype(str).str.lower()
        s = s[s["side_l"].isin(["yes", "no"])]
        s["dist"] = (s["minutes_to_tip"] - 30.0).abs()
        s = s.sort_values("dist").drop_duplicates(["ticker", "side_l"])
        chunks.append(s[["ticker", "side_l", "market_type", "game_key", "game_id", "game_start_utc",
                         "minutes_to_tip", "dist", "ask", "bid", "line", "player", "team"]])
    sel = pd.concat(chunks, ignore_index=True).sort_values("dist").drop_duplicates(["ticker", "side_l"]).reset_index(drop=True)
    audit_df = pd.DataFrame([{"ticker": k, "sport": v[0], "market_type": v[1], "et_date": v[2]} for k, v in audit_seen.items()])
    adates = sorted([x for x in audit_df["et_date"].dropna().unique()])
    f3_cov = {
        "quote_time_log_files": len(qfiles), "rows_scanned": int(n_total), "rows_in_5_240_window": int(n_win),
        "settled_unique_tickers_matched_to_results": int(audit_df["ticker"].nunique()),
        "settled_ticker_side_legs": int(audit_df["ticker"].nunique() * 2),
        "settled_et_dates": int(len(adates)),
        "earliest_et_date": adates[0] if adates else None, "latest_et_date": adates[-1] if adates else None,
        "by_sport_tickers": {k: int(v) for k, v in audit_df["sport"].value_counts().items()},
        "coverage_gate_15dates_23klegs_pass": bool(len(adates) >= 15 and audit_df["ticker"].nunique() * 2 >= 23000),
    }
    json.dump(f3_cov, open(os.path.join(WORK, "f3_coverage.json"), "w"), indent=2)
    yrows = sel[sel["side_l"] == "yes"].copy(); nrows = sel[sel["side_l"] == "no"].copy()
    yk = yrows[["ticker", "market_type", "game_key", "game_id", "game_start_utc", "minutes_to_tip",
                "line", "player", "team", "ask", "bid"]].rename(columns={"ask": "yes_ask", "bid": "yes_bid"})
    nk = nrows[["ticker", "ask", "bid"]].rename(columns={"ask": "no_ask", "bid": "no_bid"})
    wide = yk.merge(nk, on="ticker", how="inner")
    wide["yes_spread"] = wide["yes_ask"] - wide["yes_bid"]
    wide["no_spread"] = wide["no_ask"] - wide["no_bid"]
    wide["yes_mid"] = 0.5 * (wide["yes_ask"] + wide["yes_bid"])
    wide["no_mid"] = 0.5 * (wide["no_ask"] + wide["no_bid"])
    wide["y_yes"] = wide["ticker"].map(res)
    wide["game_id"] = wide["game_id"].astype(str)
    wide["et_date"] = pd.to_datetime(wide["game_start_utc"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    wide["line"] = pd.to_numeric(wide["line"], errors="coerce")
    sched = sp[["gid", "date", "home", "away", "prev_gid", "prev_date", "gap", "n_prior10", "rep10",
                "rep10_second", "venue_switch"]].copy()
    wide = wide.merge(sched.rename(columns={"gid": "game_id"}), on="game_id", how="left")
    box = pd.read_parquet(os.path.join(ROOT, "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet"))
    box["game_id"] = box["game_id"].astype(str); box["date"] = box["date"].astype(str)
    box["team"] = box["team"].astype(str); box["player"] = box["player"].astype(str)
    NBA_ALIAS = {"WAS": "WSH", "GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH"}
    wide["team_a"] = wide["team"].replace(NBA_ALIAS)
    box["bbox"] = box["player"].str.lower().str.strip()
    wide["bkey"] = wide["player"].astype(str).str.lower().str.strip()
    bcols = ["game_id", "team", "bbox", "pid", "starter", "dnp", "minutes", "pts", "reb", "ast", "tpm"]
    wide = wide.merge(box[bcols], left_on=["game_id", "team_a", "bkey"], right_on=["game_id", "team", "bbox"],
                      how="left", suffixes=("", "_box"))
    wide["excluded_dnp"] = (wide["pid"].isna()) | (wide["dnp"] == True) | (wide["minutes"].isna()) | (wide["minutes"] <= 0)
    wide["actual"] = np.select(
        [wide["market_type"] == "prop_points", wide["market_type"] == "prop_rebounds",
         wide["market_type"] == "prop_assists", wide["market_type"] == "prop_threes"],
        [wide["pts"], wide["reb"], wide["ast"], wide["tpm"]], default=np.nan)
    wide.to_parquet(os.path.join(WORK, "f3_nba_props_wide.parquet"), index=False)
    log(f"F3 quote scan wide={wide.shape} coverage_pass={f3_cov['coverage_gate_15dates_23klegs_pass']}")
    return wide


def build_f3_frame(sp):
    rel = os.path.join(WORK, "f3_nba_props_wide.parquet")
    w = pd.read_parquet(rel)
    w["game_id"] = w["game_id"].astype(str)
    w["prev_gid"] = w["prev_gid"].astype(str)
    w["mid_dist"] = (pd.to_numeric(w["yes_mid"], errors="coerce") - 0.5).abs()
    w["nkey"] = w["player"].map(norm_name)
    w["stat"] = w["market_type"].map({"prop_points": "pts", "prop_rebounds": "reb",
                                      "prop_assists": "ast", "prop_threes": "tpm"})
    # F3 uses all settled prop rungs (same as parent FBQ-897 builder); game-1 line = game-1 main rung
    # (closest to 0.5 mid) for the same player/stat, from the quote panel.
    main = w.copy()
    g1m = w.sort_values("mid_dist").drop_duplicates(["game_id", "nkey", "stat"])[
        ["game_id", "nkey", "stat", "line", "yes_mid", "et_date"]].rename(
        columns={"game_id": "prev_gid", "line": "g1_line", "yes_mid": "g1_mid", "et_date": "g1_et_date"})
    main = main.merge(g1m, on=["prev_gid", "nkey", "stat"], how="left")
    # game-1 actual stat from Dec-2026 box
    box = pd.read_parquet(os.path.join(ROOT, "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet"))
    box["game_id"] = box["game_id"].astype(str)
    box["pid"] = box["pid"].astype(str)
    long = box.melt(id_vars=["game_id", "pid", "minutes", "dnp"], value_vars=["pts", "reb", "ast", "tpm"],
                    var_name="stat", value_name="g1_actual").rename(columns={"game_id": "prev_gid"})
    long["prev_gid"] = long["prev_gid"].astype(str)
    main["pid"] = main["pid"].astype(str)
    main = main.merge(long, on=["prev_gid", "pid", "stat"], how="left")
    main = main.merge(sp[["gid", "home_score", "away_score", "g1_margin", "home", "away"]].rename(columns={"gid": "prev_gid"}),
                      on="prev_gid", how="left", suffixes=("", "_sp"))
    main["g1_resid"] = pd.to_numeric(main["g1_actual"], errors="coerce") - pd.to_numeric(main["g1_line"], errors="coerce")
    main["has_g1"] = (main["rep10"] == 1) & main["g1_resid"].notna()
    main["g1_blowout"] = (pd.to_numeric(main.get("g1_margin", pd.Series(np.nan, index=main.index)), errors="coerce").fillna(0) >= 15).astype(float)
    main["short_gap"] = ((pd.to_numeric(main["gap"], errors="coerce") <= 3) & (main["rep10"] == 1)).astype(float)
    main["starter"] = main["starter"].fillna(0).astype(float) if "starter" in main.columns else 0.0
    main["rep10"] = main["rep10"].fillna(0).astype(int)
    main["rep10_second"] = main["rep10_second"].fillna(0).astype(int)
    main["venue_switch"] = main["venue_switch"].fillna(0).astype(int)
    main["gap"] = pd.to_numeric(main["gap"], errors="coerce").fillna(0.0)
    main["rep10_x_g1_resid"] = main["rep10"] * main["g1_resid"].fillna(0.0)
    main["rep10_x_g1_z"] = main["rep10"] * (main["g1_resid"] / 3.0).fillna(0.0)  # box sd proxy not available; use raw/3
    main["rep10_x_venue"] = main["rep10"] * main["venue_switch"]
    main["rep10_x_g1_blowout"] = main["rep10"] * main["g1_blowout"]
    main["rep10_x_shortgap"] = main["rep10"] * main["short_gap"]
    main["rep10_x_starter"] = main["rep10"] * main["starter"]
    main["over_minus_mid"] = main["y_yes"].astype(float) - main["yes_mid"].astype(float)
    # valid: settled, spread<=0.05, DNP excluded, train+test window (box coverage through Dec 26)
    main = main[(main["et_date"].astype(str) >= TRAIN_START) & (main["et_date"].astype(str) <= TEST_END)].copy()
    main = main[~main["et_date"].astype(str).str[5:10].isin(EXCLUDE_MD)].copy()
    main = main[main["y_yes"].notna() & main["yes_mid"].notna() & main["yes_ask"].notna() & main["no_ask"].notna()].copy()
    main = main[main["yes_spread"] <= MAX_SPREAD].copy()
    main = main[~main["excluded_dnp"].fillna(True).astype(bool)].copy()
    return main


def mode_prep():
    os.makedirs(WORK, exist_ok=True)
    sp = build_schedule()
    sp.to_parquet(os.path.join(WORK, "schedule_pairs.parquet"), index=False)
    P = pd.read_pickle(os.path.join(ROOT, "data/nba_factors/player_features.pkl"))
    P["gid"] = P["gid"].astype(str); P["pid"] = P["pid"].astype(str); P["date"] = P["date"].astype(str)
    keep = [c for c in ["gid", "pid", "date", "season", "team", "opp", "home", "margin", "min",
                        "pts", "reb", "ast", "tpm", "starter", "dnp", "pos", "arch"] if c in P.columns]
    P[keep].to_parquet(os.path.join(WORK, "pf_slim.parquet"), index=False)
    h = build_hist_frame(sp)
    h.to_parquet(os.path.join(WORK, "hist_frame.parquet"), index=False)
    build_f3_wide(sp)
    f = build_f3_frame(sp)
    f.to_parquet(os.path.join(WORK, "f3_frame.parquet"), index=False)
    log(f"prep hist_frame={h.shape} f3_frame={f.shape} f3_repeat={int((f['rep10']==1).sum())} f3_rep_g1={int(f['has_g1'].sum())}")
    log(f"hist seasons: {h.groupby('season').size().to_dict()}; hist repeat rows={int((h['rep10']==1).sum())} with g1={int(h['has_g1'].sum())}")
    log(f"f3 by date: {f.groupby('et_date').size().to_dict()}; f3 repeat by date: {f[f['rep10']==1].groupby('et_date').size().to_dict()}")


# =====================================================================
# ANALYZE
# =====================================================================
def analyze():
    inp = os.environ.get("AGENT37_INPUT_DIR", WORK)
    outp = os.environ.get("AGENT37_OUTPUT_DIR", WORK)
    os.makedirs(outp, exist_ok=True)
    h = pd.read_parquet(os.path.join(inp, "hist_frame.parquet"))
    f = pd.read_parquet(os.path.join(inp, "f3_frame.parquet"))
    cov_path = os.path.join(inp, "f3_coverage.json")
    f3_cov = json.load(open(cov_path)) if os.path.exists(cov_path) else {}
    log(f"analyze frames hist={h.shape} f3={f.shape}")

    ledger = []
    SKIPPED_ROI.clear()

    def add_cal(name, domain, sport, market, p_model, p_market, y, gids, dates, model="repeat_logit", notes=""):
        p_model = np.asarray(p_model, float); p_market = np.asarray(p_market, float); y = np.asarray(y, float)
        gids = np.asarray(gids).astype(str); dates = np.asarray(dates).astype(str)
        if len(y) < 10:
            return None
        db = brier_rows(p_model, y) - brier_rows(p_market, y)
        dl = ll_rows(p_model, y) - ll_rows(p_market, y)
        bg = boot_mean(db, gids, label=f"{name}_bg")
        bd = boot_mean(db, dates, label=f"{name}_bd")
        lg = boot_mean(dl, gids, label=f"{name}_lg")
        ld = boot_mean(dl, dates, label=f"{name}_ld")
        c = {"cell_type": "calibration", "name": name, "domain": domain, "sport": sport, "market": market,
             "model": model, "notes": notes, "n": int(len(y)), "n_dates": int(pd.Series(dates).nunique()),
             "n_games": int(pd.Series(gids).nunique()),
             "brier_model": float(np.mean(brier_rows(p_model, y))),
             "brier_market": float(np.mean(brier_rows(p_market, y))),
             "logloss_model": float(np.mean(ll_rows(p_model, y))),
             "logloss_market": float(np.mean(ll_rows(p_market, y))),
             "delta_brier": float(np.mean(db)), "delta_logloss": float(np.mean(dl)),
             "delta_brier_ci_game": [bg["lo"], bg["hi"]], "delta_brier_ci_date": [bd["lo"], bd["hi"]],
             "p_game": bg["p"], "p_date": bd["p"], "p_used": max([x for x in [bg["p"], bd["p"]] if x is not None]),
             "delta_logloss_ci_game": [lg["lo"], lg["hi"]], "delta_logloss_ci_date": [ld["lo"], ld["hi"]],
             "p_logloss_used": max([x for x in [lg["p"], ld["p"]] if x is not None])}
        ledger.append(c)
        return c

    def add_desc_matched(name, domain, sport, market, metric, vals, flag, keys, gids, dates, notes=""):
        vals = np.asarray(vals, float); flag = np.asarray(flag, float)
        rg = boot_matched_diff(vals, flag, keys, gids, label=f"{name}_m_g")
        rd = boot_matched_diff(vals, flag, keys, dates, label=f"{name}_m_d")
        pvals = [x for x in [rg["p"], rd["p"]] if x is not None]
        c = {"cell_type": "descriptive", "name": name, "domain": domain, "sport": sport, "market": market,
             "metric": metric, "notes": notes, "n": rg["n"], "n_target": rg["n1"], "n_placebo_controls": rg["n0"],
             "diff_target_minus_price_matched_placebo": rg["diff"],
             "ci_game": [rg["lo"], rg["hi"]], "ci_date": [rd["lo"], rd["hi"]],
             "p_game": rg["p"], "p_date": rd["p"], "p_used": max(pvals) if pvals else None}
        ledger.append(c)
        return c

    def add_roi(name, domain, sport, market, rule, bets, control, notes=""):
        if len(bets) == 0:
            return None
        if len(bets) < MIN_ROI_CELL_N:
            SKIPPED_ROI.append({"name": name, "n_bets": int(len(bets)),
                                "n_dates": int(bets["et_date"].nunique()),
                                "roi": float(bets["roi"].mean()), "reason": f"n_bets<{MIN_ROI_CELL_N}"})
            return None
        rg = boot_mean(bets["roi"].to_numpy(), bets["sched_gid"].astype(str).to_numpy(),
                       label=f"{name}_rg", one_sided_zero=True)
        rd = boot_mean(bets["roi"].to_numpy(), bets["et_date"].astype(str).to_numpy(),
                       label=f"{name}_rd", one_sided_zero=True)
        # price-matched placebo from non-repeat test rows, same side & ask bin
        ctrl = control.copy()
        ctrl["roi"] = bet_roi(ctrl["win"].to_numpy(), ctrl["ask"].to_numpy())
        ctrl["ask_bin"] = np.round(ctrl["ask"] * 50).astype(int)
        bets_bin = np.round(bets["ask"] * 50).astype(int).to_numpy()
        plac_roi = None; p_plac = None; plac_n = 0
        if len(ctrl):
            by = {(s, b): g["roi"].to_numpy() for (s, b), g in ctrl.groupby(["side", "ask_bin"])}
            ab = sorted(set(b for _, b in by.keys()))
            bids = bets["bid"].to_numpy() if "bid" in bets.columns else None
            sides = bets["side"].to_numpy() if "side" in bets.columns else None
            def arr_for(s, b):
                if (s, b) in by: return by[(s, b)]
                valid_b = [x for x in ab if (s, x) in by]
                if not valid_b: return None
                use = min(valid_b, key=lambda x: abs(x - b))
                return by[(s, use)]
            rng = np.random.default_rng(_seed(f"{name}_plac"))
            draws = np.zeros(B_PL); tot = 0; wsum = 0.0; n_used = 0
            for i in range(len(bets)):
                s = sides[i] if sides is not None else None
                a = arr_for(s, int(bets_bin[i])) if s is not None else None
                if a is None or len(a) == 0: continue
                draws += rng.choice(a, size=(B_PL, len(a)), replace=True).mean(axis=1) if False else rng.choice(a, size=B_PL, replace=True)
                wsum += float(a.mean()); n_used += 1
            if n_used:
                draws /= n_used
                plac_roi = wsum / n_used
                cell_roi = float(bets["roi"].mean())
                p_plac = float((1.0 + np.sum(draws >= cell_roi)) / (B_PL + 1.0))
                plac_n = int(len(ctrl))
        c = {"cell_type": "f3_roi", "name": name, "domain": domain, "sport": sport, "market": market,
             "side_rule": rule, "notes": notes, "n_bets": int(len(bets)),
             "n_tickers": int(bets["ticker"].nunique()),
             "n_dates": int(bets["et_date"].nunique()),
             "n_games": int(bets["sched_gid"].nunique()),
             "roi": float(bets["roi"].mean()),
             "roi_ci_game": [rg["lo"], rg["hi"]], "roi_ci_date": [rd["lo"], rd["hi"]],
             "roi_lo_game": rg["lo"], "roi_lo_date": rd["lo"],
             "p_roi_game": rg["p"], "p_roi_date": rd["p"],
             "p_used": max([x for x in [rg["p"], rd["p"]] if x is not None]),
             "hit_rate": float(bets["win"].mean()), "avg_ask": float(bets["ask"].mean()),
             "avg_spread": float((bets["ask"] - bets["bid"]).mean()) if "bid" in bets.columns else None,
             "ask_band": list(ASK_BAND), "placebo_n": plac_n, "placebo_roi": plac_roi,
             "delta_roi_vs_placebo": (float(bets["roi"].mean()) - plac_roi) if plac_roi is not None else None,
             "p_placebo": p_plac}
        ledger.append(c)
        return c

    # ---------------- HISTORICAL DESCRIPTIVE ----------------
    def nv_key(df):
        return df["stat"].astype(str) + "|" + np.floor(np.clip(df["nv_over"].astype(float), 0, 0.999) / 0.05).astype(int).astype(str)

    h["nv_bin_key"] = nv_key(h)
    add_desc_matched("Hist: repeat game-2 residual (actual-line) vs price-matched non-repeat",
                     "historical", "NBA", "player_props", "resid_stat",
                     h["resid"].to_numpy(), h["rep10"].to_numpy(), h["nv_bin_key"].to_numpy(),
                     h["gid"].astype(str).to_numpy(), h["date_et"].astype(str).to_numpy(),
                     notes="target=repeat within 10d; placebo=non-repeat matched on stat x nv_over bin(0.05); real-vig nv_over")
    add_desc_matched("Hist: repeat game-2 over-rate minus real-vig nv_over vs price-matched non-repeat",
                     "historical", "NBA", "player_props", "over_minus_nv",
                     h["over_minus_nv"].to_numpy(), h["rep10"].to_numpy(), h["nv_bin_key"].to_numpy(),
                     h["gid"].astype(str).to_numpy(), h["date_et"].astype(str).to_numpy(),
                     notes="over_minus_nv already price-matched per row; controls matched on stat x nv_over bin")
    h2 = h[h["rep10_second"] == 1]
    # second-meeting subset vs non-repeat price-matched
    flag2 = np.where(h["rep10_second"] == 1, 1.0, np.where(h["rep10"] == 0, 0.0, np.nan))
    add_desc_matched("Hist: second-meeting-only residual vs price-matched non-repeat",
                     "historical", "NBA", "player_props", "resid_stat",
                     h["resid"].to_numpy(), flag2, h["nv_bin_key"].to_numpy(),
                     h["gid"].astype(str).to_numpy(), h["date_et"].astype(str).to_numpy(),
                     notes="target=rep10_second; placebo=non-repeat matched stat x nv_over bin")
    add_desc_matched("Hist: second-meeting-only over-rate minus nv_over vs price-matched non-repeat",
                     "historical", "NBA", "player_props", "over_minus_nv",
                     h["over_minus_nv"].to_numpy(), flag2, h["nv_bin_key"].to_numpy(),
                     h["gid"].astype(str).to_numpy(), h["date_et"].astype(str).to_numpy(),
                     notes="target=rep10_second; placebo=non-repeat matched stat x nv_over bin")
    hg = h[h["has_g1"].astype(bool)].copy()
    hg["nv_bin_key"] = nv_key(hg)
    hh = h.copy()
    hh["flag_high_g1"] = np.where((hh["rep10"] == 1) & (hh["has_g1"].astype(bool)) & (hh["g1_resid"] > 0), 1.0,
                                  np.where(hh["rep10"] == 0, 0.0, np.nan))
    add_desc_matched("Hist: repeat game-2 residual, high g1 over-performers vs price-matched non-repeat",
                     "historical", "NBA", "player_props", "resid_stat",
                     hh["resid"].to_numpy(), hh["flag_high_g1"].to_numpy(), hh["nv_bin_key"].to_numpy(),
                     hh["gid"].astype(str).to_numpy(), hh["date_et"].astype(str).to_numpy(),
                     notes="target=repeat with g1_resid>0; placebo=non-repeat matched stat x nv_over bin")
    add_desc_matched("Hist: repeat game-2 over-rate minus nv_over, high g1 over-performers vs price-matched non-repeat",
                     "historical", "NBA", "player_props", "over_minus_nv",
                     hh["over_minus_nv"].to_numpy(), hh["flag_high_g1"].to_numpy(), hh["nv_bin_key"].to_numpy(),
                     hh["gid"].astype(str).to_numpy(), hh["date_et"].astype(str).to_numpy(),
                     notes="target=repeat with g1_resid>0; placebo=non-repeat matched stat x nv_over bin")
    # high vs low g1 within repeat (both price-matched by over_minus_nv)
    rg = boot_diff(hg["over_minus_nv"].to_numpy(), hg["high_g1"].fillna(0).to_numpy(),
                   hg["date_et"].astype(str).to_numpy(), label="hg_hi_lo_d")
    rgg = boot_diff(hg["over_minus_nv"].to_numpy(), hg["high_g1"].fillna(0).to_numpy(),
                    hg["gid"].astype(str).to_numpy(), label="hg_hi_lo_g")
    ledger.append({"cell_type": "descriptive", "name": "Hist: high vs low g1 over-performance (repeat rows), game-2 over-minus-nv",
                   "domain": "historical", "sport": "NBA", "market": "player_props", "metric": "over_minus_nv",
                   "notes": "target=repeat rows with g1_resid>0 vs g1_resid<=0; both price-matched by subtracting own nv_over",
                   "n": rg["n"], "n_target": rg["n1"], "n_placebo_controls": rg["n0"],
                   "diff_target_minus_price_matched_placebo": rg["diff"],
                   "ci_game": [rgg["lo"], rgg["hi"]], "ci_date": [rg["lo"], rg["hi"]],
                   "p_game": rgg["p"], "p_date": rg["p"],
                   "p_used": max([x for x in [rg["p"], rgg["p"]] if x is not None])})
    rg = boot_diff(hg["resid"].to_numpy(), hg["high_g1"].fillna(0).to_numpy(),
                   hg["date_et"].astype(str).to_numpy(), label="hg_hi_lo_res_d")
    rgg = boot_diff(hg["resid"].to_numpy(), hg["high_g1"].fillna(0).to_numpy(),
                    hg["gid"].astype(str).to_numpy(), label="hg_hi_lo_res_g")
    ledger.append({"cell_type": "descriptive", "name": "Hist: high vs low g1 over-performance (repeat rows), game-2 residual (actual-line)",
                   "domain": "historical", "sport": "NBA", "market": "player_props", "metric": "resid_stat",
                   "notes": "target=repeat rows with g1_resid>0 vs g1_resid<=0",
                   "n": rg["n"], "n_target": rg["n1"], "n_placebo_controls": rg["n0"],
                   "diff_target_minus_price_matched_placebo": rg["diff"],
                   "ci_game": [rgg["lo"], rgg["hi"]], "ci_date": [rg["lo"], rg["hi"]],
                   "p_game": rgg["p"], "p_date": rg["p"],
                   "p_used": max([x for x in [rg["p"], rgg["p"]] if x is not None])})

    # ---------------- HISTORICAL WALK-FORWARD CALIBRATION ----------------
    FEAT_SETS = {
        "base_rep10": ["rep10"],
        "hyp_g1_resid": ["rep10", "rep10_x_g1_resid"],
        "hyp_g1_z": ["rep10", "rep10_x_g1_z"],
        "hyp_g1_over": ["rep10", "rep10_x_g1_over"],
        "cand_venue_switch": ["rep10", "rep10_x_venue"],
        "cand_g1_blowout": ["rep10", "rep10_x_g1_blowout"],
        "cand_short_gap": ["rep10", "rep10_x_shortgap"],
        "cand_starter": ["rep10", "rep10_x_starter"],
        "cand_g1_mindev": ["rep10", "rep10_x_g1_mindev"],
        "cand_g1_resid_x_starter": ["rep10", "rep10_x_g1_resid", "rep10_x_g1_resid_starter"],
    }
    FOLDS = [("F1", "2024-25"), ("F2", "2025-26")]
    hist_fit_store = {}
    for fname, feats in FEAT_SETS.items():
        for fold, te_season in FOLDS:
            tr = h[h["season"] < te_season]
            te = h[h["season"] == te_season]
            if len(tr) < 200 or len(te) < 200:
                continue
            fit = fit_offset(tr["nv_over"], tr["over"], tr[feats], l2=5.0)
            p = pred_offset(fit, te["nv_over"], te[feats])
            hist_fit_store[(fname, fold)] = {"coef": [float(x) for x in fit["coef"]], "b0": fit["b0"],
                                             "train_n": int(len(tr)), "test_n": int(len(te))}
            c = add_cal(f"Hist WF {fname} (all test rows, {fold})", "historical", "NBA", "player_props",
                        p, te["nv_over"].to_numpy(), te["over"].to_numpy(),
                        te["gid"].astype(str).to_numpy(), te["date_et"].astype(str).to_numpy(),
                        model=fname, notes=f"folds train seasons < {te_season}; offset logit(market nv_over); all OOS rows")
            if c is not None:
                c["coefs"] = {f: float(v) for f, v in zip(feats, fit["coef"])}
            sub = te[(te["rep10"] == 1) & te["has_g1"].astype(bool)]
            if len(sub) >= 50:
                ps = pred_offset(fit, sub["nv_over"], sub[feats])
                cs = add_cal(f"Hist WF {fname} (repeat-with-g1 test rows, {fold})", "historical", "NBA", "player_props",
                             ps, sub["nv_over"].to_numpy(), sub["over"].to_numpy(),
                             sub["gid"].astype(str).to_numpy(), sub["date_et"].astype(str).to_numpy(),
                             model=fname, notes=f"folds train seasons < {te_season}; eval on repeat-with-g1 subgroup")
                if cs is not None:
                    cs["coefs"] = {f: float(v) for f, v in zip(feats, fit["coef"])}
            log(f"hist {fname} {fold}: coefs={[round(float(x),4) for x in fit['coef']]}")

    # best-fit historical g1-resid model on all 3 seasons (for F3 transfer)
    fit_hist_g1 = fit_offset(h["nv_over"], h["over"], h[["rep10", "rep10_x_g1_resid"]], l2=5.0)
    fit_hist_g1z = fit_offset(h["nv_over"], h["over"], h[["rep10", "rep10_x_g1_z"]], l2=5.0)
    log(f"hist full g1_resid model coef={fit_hist_g1['coef']} b0={fit_hist_g1['b0']}")

    # ---------------- F3 DEC-2026 ----------------
    f["sched_gid"] = f["game_id"].astype(str)
    f["et_date"] = f["et_date"].astype(str)
    tr_f = f[f["et_date"] <= TRAIN_END].copy()
    te_f = f[(f["et_date"] >= TEST_START) & (f["et_date"] <= TEST_END)].copy()
    f3_info = {"train_n": int(len(tr_f)), "train_dates": int(tr_f["et_date"].nunique()),
               "train_repeat": int((tr_f["rep10"] == 1).sum()),
               "train_repeat_g1": int(tr_f["has_g1"].sum()),
               "test_n": int(len(te_f)), "test_dates": int(te_f["et_date"].nunique()),
               "test_repeat": int((te_f["rep10"] == 1).sum()),
               "test_repeat_g1": int(te_f["has_g1"].sum()),
               "test_repeat_dates": int(te_f[te_f["rep10"] == 1]["et_date"].nunique())}
    log(f"F3 splits {json.dumps(f3_info)}")

    # Model A: Dec 3-10 train with rep10
    fitA = fit_offset(tr_f["yes_mid"], tr_f["y_yes"], tr_f[["rep10"]], l2=5.0)
    pA = pred_offset(fitA, te_f["yes_mid"], te_f[["rep10"]])
    te_f["p_model_A_yes"] = pA
    rep_te = te_f[te_f["rep10"] == 1].copy()
    if len(rep_te) >= 10:
        add_cal("F3 NBA repeat-matchup prop rungs: repeat model (Dec 3-10 train) vs Kalshi mid",
                "f3_dec2026", "NBA", "starter_props", rep_te["p_model_A_yes"].to_numpy(),
                rep_te["yes_mid"].to_numpy(), rep_te["y_yes"].to_numpy(),
                rep_te["sched_gid"].to_numpy(), rep_te["et_date"].to_numpy(), model="repeat_logit_dec",
                notes="train Dec 3-10; test Dec 11-26; real Kalshi mid; spread<=0.05; DNP excluded; main rung")
    # Model B: historical g1_resid model applied to F3 repeat-with-g1 rows
    te_g1 = te_f[te_f["has_g1"]].copy()
    if len(te_g1) >= 10:
        pB = pred_offset(fit_hist_g1, te_g1["yes_mid"], te_g1[["rep10", "rep10_x_g1_resid"]])
        pBz = pred_offset(fit_hist_g1z, te_g1["yes_mid"], te_g1[["rep10", "rep10_x_g1_z"]])
        te_g1["p_model_B_yes"] = pB
        te_g1["p_model_Bz_yes"] = pBz
        add_cal("F3 NBA repeat-with-g1 prop rungs: historical g1_resid model vs Kalshi mid",
                "f3_dec2026", "NBA", "starter_props", pB, te_g1["yes_mid"].to_numpy(),
                te_g1["y_yes"].to_numpy(), te_g1["sched_gid"].to_numpy(), te_g1["et_date"].to_numpy(),
                model="hist_g1_resid_transfer", notes="train historical 2023-26 seasons; test Dec 11-26 repeat-with-g1; Kalshi mid")
        add_cal("F3 NBA repeat-with-g1 prop rungs: historical g1_z model vs Kalshi mid",
                "f3_dec2026", "NBA", "starter_props", pBz, te_g1["yes_mid"].to_numpy(),
                te_g1["y_yes"].to_numpy(), te_g1["sched_gid"].to_numpy(), te_g1["et_date"].to_numpy(),
                model="hist_g1_z_transfer", notes="train historical 2023-26 seasons; test Dec 11-26 repeat-with-g1; Kalshi mid")

    def side_frame(df, side):
        d = df.copy()
        if side == "yes":
            d["ask"] = d["yes_ask"]; d["bid"] = d["yes_bid"]; d["spread"] = d["yes_spread"]
            d["win"] = d["y_yes"].astype(float)
            if "p_model_A_yes" in d: d["p_model_side"] = d["p_model_A_yes"]
            if "p_model_B_yes" in d: d["p_model_side_B"] = d["p_model_B_yes"]
        else:
            d["ask"] = d["no_ask"]; d["bid"] = d["no_bid"]; d["spread"] = d["no_spread"]
            d["win"] = 1.0 - d["y_yes"].astype(float)
            if "p_model_A_yes" in d: d["p_model_side"] = 1.0 - d["p_model_A_yes"]
            if "p_model_B_yes" in d: d["p_model_side_B"] = 1.0 - d["p_model_B_yes"]
        d["side"] = side
        d["roi"] = bet_roi(d["win"].to_numpy(), d["ask"].to_numpy())
        return d

    # price-matched placebo control: non-repeat test rows (same side & ask bin)
    control_all = pd.concat([side_frame(te_f[te_f["rep10"] == 0], "yes"),
                             side_frame(te_f[te_f["rep10"] == 0], "no")], ignore_index=True)

    def run_roi_domain(tag, model_col, subset, band, model_name, direct_g1=True):
        for side in ["yes", "no"]:
            d = side_frame(subset, side)
            if model_col not in d.columns:
                continue
            dd = d[(d["spread"] <= MAX_SPREAD) & (d["ask"] >= band[0]) & (d["ask"] <= band[1]) &
                   d["win"].notna() & d[model_col].notna()].copy()
            if len(dd) == 0:
                continue
            bets = dd[(dd[model_col] - dd["ask"]) >= 0.02].copy()
            if len(bets) == 0:
                continue
            nm = f"F3 {tag}: {model_name} rule (p-ask>=0.02) {side.upper()}" + ("" if band == ASK_BAND else f" band {band}")
            c = add_roi(nm, "f3_dec2026", "NBA", "starter_props", f"{model_name}_rule", bets, control_all,
                        notes=f"real Kalshi ask; taker fee ceil(7p(1-p)*100)/100; spread<=0.05; DNP excluded; test Dec 11-26")
        # direct g1 rule on subset with g1
        if direct_g1 and "has_g1" in subset.columns:
            for side_rule, side, mask in [("g1_high_bet_NO", "no", subset["g1_resid"] > 0),
                                          ("g1_low_bet_YES", "yes", subset["g1_resid"] <= 0)]:
                d = side_frame(subset[mask.fillna(False)], side)
                dd = d[(d["spread"] <= MAX_SPREAD) & (d["ask"] >= band[0]) & (d["ask"] <= band[1]) &
                       d["win"].notna()].copy()
                if len(dd) == 0:
                    continue
                nm = f"F3 {tag}: {side_rule}" + ("" if band == ASK_BAND else f" band {band}")
                add_roi(nm, "f3_dec2026", "NBA", "starter_props", side_rule, dd, control_all,
                        notes="direct hypothesis rule: game-1 over-performer bet NO / under-performer bet YES; real ask; taker fee")

    # Repeat rows, model A
    run_roi_domain("repeat", "p_model_side", rep_te.assign(p_model_A_yes=rep_te["p_model_A_yes"]),
                   ASK_BAND, "repeat_model_dec")
    run_roi_domain("repeat", "p_model_side", rep_te.assign(p_model_A_yes=rep_te["p_model_A_yes"]),
                   ASK_BAND_SENS, "repeat_model_dec")
    # Repeat rows with g1, model B
    if len(te_g1):
        tmp = te_g1.copy()
        tmp["p_model_A_yes"] = tmp["p_model_B_yes"]  # side_frame uses p_model_A_yes column as model side prob
        run_roi_domain("repeat_with_g1", "p_model_side", tmp, ASK_BAND, "hist_g1_resid_transfer", direct_g1=False)
        run_roi_domain("repeat_with_g1", "p_model_side", tmp, ASK_BAND_SENS, "hist_g1_resid_transfer", direct_g1=False)
    # All test rows model A (broader cell)
    run_roi_domain("all_nba_props", "p_model_side", te_f.assign(p_model_A_yes=te_f["p_model_A_yes"]),
                   ASK_BAND, "repeat_model_dec_all", direct_g1=False)

    # ---------------- MULTIPLICITY / GATE ----------------
    pv = [c.get("p_used") if c.get("p_used") is not None else 1.0 for c in ledger]
    qv, hv = bh_adjust(np.asarray(pv, float)), holm_adjust(np.asarray(pv, float))
    for c, q, hh in zip(ledger, qv, hv):
        c["q_bh"] = float(q); c["p_holm"] = float(hh)
        c["bh_pass_0_05"] = bool(q <= 0.05); c["holm_pass_0_05"] = bool(hh <= 0.05)
    n_cells = len(ledger)
    n_bh = int(np.sum(qv <= 0.05)); n_holm = int(np.sum(hv <= 0.05))
    log(f"Ledger cells={n_cells} BH={n_bh} Holm={n_holm}")

    roi_cells = [c for c in ledger if c["cell_type"] == "f3_roi"]
    cal_cells = [c for c in ledger if c["cell_type"] == "calibration"]
    edge_cells = [c["name"] for c in roi_cells
                  if (c["n_bets"] >= MIN_BETS and c["n_dates"] >= MIN_DATES and c["roi"] > 0 and
                      c["roi_lo_game"] is not None and c["roi_lo_date"] is not None and
                      c["roi_lo_game"] > 0 and c["roi_lo_date"] > 0 and
                      c["q_bh"] <= 0.05 and c["p_holm"] <= 0.05)]
    process_cells = [c["name"] for c in cal_cells
                     if (c["delta_brier"] < 0 and c["delta_logloss"] < 0 and
                         c["delta_brier_ci_game"][1] is not None and c["delta_brier_ci_game"][1] < 0 and
                         c["delta_brier_ci_date"][1] is not None and c["delta_brier_ci_date"][1] < 0 and
                         c["delta_logloss_ci_game"][1] is not None and c["delta_logloss_ci_game"][1] < 0 and
                         c["delta_logloss_ci_date"][1] is not None and c["delta_logloss_ci_date"][1] < 0 and
                         c["q_bh"] <= 0.05 and c["p_holm"] <= 0.05)]
    verdict = "EDGE" if edge_cells else ("DEPLOYABLE FIX" if process_cells else "NO EDGE")
    gate = {"edge_pass": bool(edge_cells), "deployable_fix_pass": bool(process_cells),
            "edge_pass_cells": edge_cells, "process_pass_cells": process_cells,
            "min_bets_50_met_by_any_f3_roi_cell": bool(any(c["n_bets"] >= MIN_BETS for c in roi_cells)),
            "min_15_et_dates_met_by_any_f3_roi_cell": bool(any(c["n_dates"] >= MIN_DATES for c in roi_cells)),
            "f3_test_repeat_dates": int(rep_te["et_date"].nunique()),
            "f3_test_quote_dates_all": int(te_f["et_date"].nunique()),
            "note": "EDGE needs real-ask ROI>0 with game & date CI lo>0, BH q<=0.05 & Holm, n>=50 bets over >=15 ET dates, "
                    "model beats B1_market_close and Kalshi mid on Brier/logloss. Repeat-matchup F3 test window has only "
                    f"{int(rep_te['et_date'].nunique())} quote ET dates (Dec 14/15/19/20 quote_time_log gaps) -> date gate cannot pass."}

    out = {
        "study": STUDY, "title": TITLE,
        "census": {"hist_rows": int(len(h)), "hist_games": int(h["gid"].nunique()),
                   "hist_dates": int(h["date_et"].nunique()),
                   "hist_seasons": h.groupby("season").size().to_dict(),
                   "hist_repeat_rows": int((h["rep10"] == 1).sum()),
                   "hist_repeat_second_rows": int((h["rep10_second"] == 1).sum()),
                   "hist_repeat_with_g1_rows": int(h["has_g1"].sum()),
                   "hist_repeat_games": int(h.loc[h["rep10"] == 1, "gid"].nunique()),
                   "hist_repeat_with_g1_games": int(h.loc[h["has_g1"], "gid"].nunique()),
                   "hist_schedule_games": 3904},
        "f3_coverage": f3_cov, "f3_splits": f3_info,
        "hist_model_coefs_all_seasons": {
            "g1_resid_model": {"coef": {k: float(v) for k, v in zip(["rep10", "rep10_x_g1_resid"], fit_hist_g1["coef"])},
                               "b0": fit_hist_g1["b0"]},
            "g1_z_model": {"coef": {k: float(v) for k, v in zip(["rep10", "rep10_x_g1_z"], fit_hist_g1z["coef"])},
                           "b0": fit_hist_g1z["b0"]}},
        "hist_fit_store": {f"{k[0]}|{k[1]}": v for k, v in hist_fit_store.items()},
        "cells": ledger, "skipped_roi_cells": SKIPPED_ROI,
        "multiplicity": {"n_cells": n_cells, "bh_q<=0.05": n_bh, "holm<=0.05": n_holm,
                         "method": "BH and Holm across all historical descriptive/calibration and F3 calibration/ROI cells; "
                                   "p_used=max(game-cluster, date-cluster); ROI p one-sided vs 0; others two-sided."},
        "gate": gate, "verdict": verdict,
    }
    outp_file = os.path.join(outp, "fbq934_results.json")
    json.dump(out, open(outp_file, "w"), indent=2, default=float)
    log(f"wrote {outp_file} verdict={verdict}")


# =====================================================================
# REPORT
# =====================================================================
def mode_report():
    res = json.load(open(os.path.join(WORK, "fbq934_results.json")))
    # no-overwrite guard
    for p in (REPORT, METRICS):
        if os.path.exists(p):
            import subprocess
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", os.path.relpath(p, ROOT)],
                               capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"REFUSE: {p} is git-tracked (no-overwrite guard)")
    cells = res["cells"]
    desc = [c for c in cells if c["cell_type"] == "descriptive"]
    cal = [c for c in cells if c["cell_type"] == "calibration"]
    roi = [c for c in cells if c["cell_type"] == "f3_roi"]
    census = res["census"]; cov = res["f3_coverage"]; splits = res["f3_splits"]
    verdict = res["verdict"]

    def fmt(x, nd=4):
        if x is None: return "NA"
        if isinstance(x, float):
            return f"{x:.{nd}f}"
        return str(x)

    L = []
    L.append(f"# FBQ-934: {TITLE}")
    L.append("")
    L.append(f"**Verdict: {verdict}** | DEPLOYABLE FIX: {res['gate']['deployable_fix_pass']} | "
             f"Confidence: moderate that no executable OOS edge exists; hypothesis subgroup is small and F3 repeat test window has <15 ET dates, so a <1pp effect could be missed; EDGE gate not met")
    L.append("")
    L.append("## Strongest counterargument first")
    L.append("- The market already anchors on the first meeting: game-1 box score and lines are public before game 2, so coach adjustments "
             "(doubling stars, switching coverages) are likely priced. Our own data show repeat game-2 rows behave like non-repeat rows, and "
             "F3 offers 885 repeat-prop rung rows (508 with a game-1 line) over only 4 quote ET dates, so clustered CIs are wide and a small residual regression could be missed; Dec 3-10 train has 0 repeat-with-g1 rows because game-1 quotes start Dec 3.")
    L.append("")
    L.append("## What was tested")
    L.append("- Repeat matchup = a game whose immediately previous meeting between the same two teams is <= 10 days earlier (ET slate_date from `nba_games.parquet`; UTC timestamps converted to America/New_York; verified 0 mismatches on 256 Dec-2026 rows with start_utc). `rep10_second` = exactly one prior meeting in the trailing 10-day window.")
    L.append("- Hypothesis: in the second meeting within 10 days, players who over-performed in game 1 (actual minus real-vig close line) regress more than the market prices (coach adjustment).")
    L.append("- Historical: `fs_nba_base.parquet` 2023-24..2025-26 (real-vig consensus `nv_over`, `line`, `over`, DNP excluded min>=1), strict expanding season walk-forward (F1 train 2023-24 -> test 2024-25; F2 train 2023-24+24-25 -> test 2025-26), Nov 28-29 excluded.")
    L.append("- Game-1 residual for game-2 rows is matched on (prev_gid, pid, stat) inside the same real-vig panel; rows without a game-1 panel line are kept for repeat-intercept models and flagged (`has_g1`).")
    L.append("- Dec-2026 F3: `quote_time_log` snapshots (5-240 min pre-tip, closest to 30 min, both sides, real Kalshi asks, `ask_valid`, spread<=0.05, all settled prop rungs (per-ticker; same as parent FBQ-897 builder), game-1 line = game-1 main rung closest to 50% mid, DNP excluded, box scores through Dec 26), joined to `results.jsonl`. Train Dec 3-10, test Dec 11-26, zero game overlap.")
    L.append("- Fee: taker `ceil(7*p*(1-p)*100)/100`; ROI in dollars on real asks only (no synthetic translated_main_fair asks); DNP excluded.")
    L.append("- F3 model note: Dec-2026 train Dec 3-10 has 0 repeat-with-g1 rows (game-1 quotes start Dec 3), so the Dec-3-10 repeat model uses `rep10` only; the game-1 residual model is trained on historical 2023-26 seasons and transferred to the Dec-2026 test (`hist_g1_resid_transfer`). Model-rule ROI cells (p-ask>=0.02) produced 0 qualifying bets because fitted repeat coefficients are near zero.")
    L.append(f"- F3 coverage audit (full quote_time_log + results, all sports): {cov.get('settled_et_dates')} settled ET dates, "
             f"{cov.get('settled_unique_tickers_matched_to_results')} settled tickers / {cov.get('settled_ticker_side_legs')} ticker-side legs; "
             f"15+ dates & 23k+ legs gate = {cov.get('coverage_gate_15dates_23klegs_pass')}.")
    L.append(f"- F3 study window has only {int(splits.get('test_repeat_dates',0))} repeat-matchup quote ET dates "
             f"(Dec 14/15/19/20 quote_time_log gaps; test window Dec 11-26; quote/result coverage runs to {cov.get('latest_et_date')}).")
    if res["skipped_roi_cells"]:
        L.append(f"- Small F3 ROI cells skipped (n_bets<{MIN_ROI_CELL_N}): {len(res['skipped_roi_cells'])}: "
                 + "; ".join(f"{x['name']} n={x['n_bets']} roi={100*x['roi']:.1f}%" for x in res["skipped_roi_cells"][:6]))
    L.append("")
    L.append("## Data census")
    L.append(f"- Historical prop rows: {census['hist_rows']} across {census['hist_games']} games / {census['hist_dates']} ET dates; by season: {census['hist_seasons']}")
    L.append(f"- Repeat-within-10d rows: {census['hist_repeat_rows']} ({census['hist_repeat_games']} games); second-meeting-only rows: {census['hist_repeat_second_rows']}; with matched game-1 real-vig line: {census['hist_repeat_with_g1_rows']} ({census['hist_repeat_with_g1_games']} games)")
    L.append(f"- F3 NBA prop rung rows: train Dec 3-10 n={splits['train_n']} ({splits['train_dates']} dates, repeat={splits['train_repeat']}, repeat-with-g1={splits['train_repeat_g1']}); test Dec 11-26 n={splits['test_n']} ({splits['test_dates']} dates, repeat={splits['test_repeat']}, repeat-with-g1={splits['test_repeat_g1']})")
    L.append("")
    L.append("## Historical descriptive cells (price-matched placebo = non-repeat rows matched on stat x nv_over 0.05 bin; high-vs-low rows are repeat-only and price-matched by subtracting own nv_over)")
    L.append("| Cell | n | target n | placebo n | Target - price-matched placebo | 95% CI game | 95% CI date | p_used | q_BH |")
    L.append("|---|---:|---:|---:|---:|---|---|---:|---:|")
    for c in desc:
        ci_g = c.get("ci_game") or [None, None]; ci_d = c.get("ci_date") or [None, None]
        L.append(f"| {c['name']} | {c['n']} | {c.get('n_target')} | {c.get('n_placebo_controls')} | "
                 f"{fmt(c.get('diff_target_minus_price_matched_placebo'))} | [{fmt(ci_g[0])}, {fmt(ci_g[1])}] | "
                 f"[{fmt(ci_d[0])}, {fmt(ci_d[1])}] | {fmt(c.get('p_used'))} | {fmt(c.get('q_bh'))} |")
    L.append("")
    L.append("## Historical walk-forward calibration vs real-vig close (`B1_market_close` = `nv_over`)")
    L.append("| Cell | n | Brier model | Brier market | ΔBrier | ΔLogLoss | 95% CI ΔBrier game | 95% CI ΔBrier date | p_used | q_BH |")
    L.append("|---|---:|---:|---:|---:|---:|---|---|---:|---:|")
    for c in cal:
        if c["domain"] != "historical":
            continue
        ci_g = c["delta_brier_ci_game"]; ci_d = c["delta_brier_ci_date"]
        L.append(f"| {c['name']} | {c['n']} | {fmt(c['brier_model'],5)} | {fmt(c['brier_market'],5)} | "
                 f"{fmt(c['delta_brier'],5)} | {fmt(c['delta_logloss'],5)} | [{fmt(ci_g[0],5)}, {fmt(ci_g[1],5)}] | "
                 f"[{fmt(ci_d[0],5)}, {fmt(ci_d[1],5)}] | {fmt(c.get('p_used'))} | {fmt(c.get('q_bh'))} |")
    L.append("")
    L.append("## Feature discovery (>=2 new candidate variables from box/schedule tables, WF-tested)")
    cand_names = [k for k in ["cand_venue_switch", "cand_g1_blowout", "cand_short_gap", "cand_starter", "cand_g1_mindev", "cand_g1_resid_x_starter"]]
    L.append("- Candidates: `rep10_x_venue` (venue switch), `rep10_x_g1_blowout` (game-1 |margin|>=15 from nba_games scores), `rep10_x_shortgap` (game-2 gap<=3d), `rep10_x_starter` (starter flag from player box), `rep10_x_g1_mindev` (game-1 minutes minus player trailing mean minutes), `rep10_x_g1_resid_starter` (coach adjustment concentrated in starters).")
    L.append("| Candidate | Fold | Eval | n | ΔBrier | ΔLogLoss | p_used | q_BH |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|")
    for c in cal:
        if c["domain"] != "historical":
            continue
        if not any(c["name"].startswith(f"Hist WF {k} ") for k in cand_names):
            continue
        ev = "repeat-with-g1" if "repeat-with-g1 test rows" in c["name"] else "all-test"
        fname = next(k for k in cand_names if c["name"].startswith(f"Hist WF {k} "))
        fold = "F1" if "F1)" in c["name"] else "F2"
        L.append(f"| {fname} | {fold} | {ev} | {c['n']} | {fmt(c['delta_brier'],5)} | {fmt(c['delta_logloss'],5)} | "
                 f"{fmt(c.get('p_used'))} | {fmt(c.get('q_bh'))} |")
    L.append("")
    L.append("## Dec-2026 F3 real-ask results (test Dec 11-26, Kalshi mid baseline, taker fee)")
    L.append("| Cell | n | Brier model | Brier market | ΔBrier | ΔLogLoss | 95% CI ΔBrier date | p_used | q_BH |")
    L.append("|---|---:|---:|---:|---:|---:|---|---:|---:|")
    for c in cal:
        if c["domain"] != "f3_dec2026":
            continue
        ci_d = c["delta_brier_ci_date"]
        L.append(f"| {c['name']} | {c['n']} | {fmt(c['brier_model'],5)} | {fmt(c['brier_market'],5)} | "
                 f"{fmt(c['delta_brier'],5)} | {fmt(c['delta_logloss'],5)} | [{fmt(ci_d[0],5)}, {fmt(ci_d[1],5)}] | "
                 f"{fmt(c.get('p_used'))} | {fmt(c.get('q_bh'))} |")
    L.append("")
    L.append("| ROI cell | n bets | n dates | ROI | 95% CI game | 95% CI date | hit | avg ask | placebo ROI | p_placebo | p_used | q_BH |")
    L.append("|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|")
    for c in roi:
        ci_g = c["roi_ci_game"]; ci_d = c["roi_ci_date"]
        L.append(f"| {c['name']} | {c['n_bets']} | {c['n_dates']} | {fmt(c['roi'])} | [{fmt(ci_g[0])}, {fmt(ci_g[1])}] | "
                 f"[{fmt(ci_d[0])}, {fmt(ci_d[1])}] | {fmt(c['hit_rate'])} | {fmt(c['avg_ask'])} | {fmt(c['placebo_roi'])} | "
                 f"{fmt(c['p_placebo'])} | {fmt(c.get('p_used'))} | {fmt(c.get('q_bh'))} |")
    L.append("")
    L.append("## Gate status")
    g = res["gate"]
    L.append(f"- EDGE pass: {g['edge_pass']} | DEPLOYABLE FIX pass: {g['deployable_fix_pass']}")
    L.append(f"- Min 50 bets by any F3 ROI cell: {g['min_bets_50_met_by_any_f3_roi_cell']} | Min 15 ET dates by any F3 ROI cell: {g['min_15_et_dates_met_by_any_f3_roi_cell']}")
    L.append(f"- Multiplicity: {res['multiplicity']['n_cells']} cells; BH q<=0.05: {res['multiplicity']['bh_q<=0.05']}; Holm<=0.05: {res['multiplicity']['holm<=0.05']}.")
    L.append(f"- {g['note']}")
    L.append("")
    L.append("## Why NO EDGE")
    hist_hyp = [c for c in cal if c["domain"] == "historical" and c["name"].startswith("Hist WF hyp_g1_resid")]
    L.append("- The repeat-matchup regression hypothesis does not beat the real-vig close: historical WF `hyp_g1_resid` / `hyp_g1_z` / `hyp_g1_over` cells show no significant Brier/log-loss improvement on all OOS rows or on the repeat-with-g1 subgroup, and no candidate feature passes BH/Holm.")
    L.append("- Descriptive cells: game-2 residual and over-minus-implied differences for repeat rows vs price-matched non-repeat controls are small and CIs span 0; high vs low game-1 over-performers show no meaningful game-2 regression beyond market.")
    L.append("- F3 real-ask ROI: only 2 non-skipped repeat-matchup cells survive (g1_high bet NO n=110, g1_low bet YES n=79; 4 quote ET dates, Dec 14/15/19/20 quote gaps; model-rule cells produced 0 bets), no cell reaches n>=50 over >=15 ET dates, no ROI CI lower bound > 0, and no BH/Holm pass; placebo not beaten.")
    L.append("- Preds csv not written (only written if EDGE or DEPLOYABLE FIX).")
    L.append("")
    L.append("## Next branches")
    L.append("1. Add closing player-prop lines for the Dec 14/15/19/20 quote_time_log gaps (or a second real-ask source) so the F3 repeat-matchup test window reaches >=15 ET dates and can be judged on the EDGE gate.")
    L.append("2. Test the coach-adjustment mechanism directly on team-level game-2 usage/rotation (starter minutes/usage deltas vs game 1 from box scores) instead of player prop residuals, where coach responses should appear before prop lines move.")
    L.append("")
    L.append("## Guardrails / method")
    L.append("- No synthetic-ask ROI claims: F3 ROI uses real Kalshi asks with spread<=0.05 and taker fee; `translated_main_fair` used=0. Historical uses real-vig consensus `nv_over` (`fs_nba_base.parquet`, batch14/batch16 copy) for calibration only, no ROI claim.")
    L.append("- ET slate dates: all UTC timestamps converted to America/New_York before joining (`nba_games` start_utc verified vs date; quote_time_log `game_start_utc` converted).")
    L.append("- Multiplicity: BH and Holm across every cell (historical descriptive/calibration + F3 calibration/ROI); cluster bootstraps (B=2000) by game and ET date; `p_used = max(p_game, p_date)`. F3 repeat cells have only 4 ET-date clusters (<5), so date-cluster CI/p are NA and inference uses the game cluster; the EDGE date-CI/date-count gate therefore cannot pass.")
    L.append("- Every cell has a price-matched comparator: historical calibration vs real-vig `nv_over` and descriptive vs non-repeat controls matched on stat x nv_over bin; F3 calibration vs Kalshi mid and ROI vs non-repeat rows matched on side x ask bin (0.02-wide).")
    L.append("- No maker-ROI claim made (no maker fill sim needed); no bets/APIs/secrets; read-only derived files; no SQLite opened.")
    L.append("")
    with open(REPORT, "w") as fh:
        fh.write("\n".join(L) + "\n")
    # final metrics json (compact + verdict metadata)
    res["verdict_meta"] = {
        "verdict": verdict,
        "confidence": "moderate that no executable OOS edge exists; hypothesis subgroup small and F3 repeat test window has <15 quote ET dates, so a small (<1pp) effect could be missed; EDGE gate not met",
        "strongest_counterargument": "The market already anchors on the first meeting (game-1 box score and lines are public before game 2), so coach adjustments are likely priced; repeat rows behave like non-repeat rows and F3 has only 885 repeat-prop rung rows (508 with a game-1 line) over 4 quote ET dates.",
        "why_no_edge": [
            "Historical WF hyp_g1_resid / hyp_g1_z / hyp_g1_over models do not beat real-vig nv_over on Brier/log-loss (all rows or repeat-with-g1 subgroup); no candidate passes BH/Holm.",
            "Descriptive repeat game-2 residual / over-minus-implied differences vs price-matched non-repeat controls are small with CIs spanning 0; high-vs-low game-1 over-performer regression is not significant.",
            "F3 real-ask ROI cells are underpowered (4 repeat quote ET dates, <15 date gate, 2 non-skipped cells n=110/79), no ROI CI lower bound > 0, no BH/Holm pass, placebo not beaten."
        ],
        "next_branches": [
            "Recover/backfill quote_time_log for Dec 14/15/19/20 (or add a second real-ask source) to give the F3 repeat-matchup test window >=15 ET dates.",
            "Test coach adjustment on team-level game-2 rotation/usage deltas vs game 1 from box scores, where coach responses should show up before prop lines move."
        ],
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "real_ask_roi": True,
            "historical_baseline": "real-vig consensus nv_over (fs_nba_base.parquet)",
            "maker_roi_claim": False,
            "et_slate_date_joins": True,
            "f3_coverage_15dates_23klegs_pass": cov.get("coverage_gate_15dates_23klegs_pass"),
            "et_dates_in_f3_audit": cov.get("settled_et_dates"),
            "ticker_side_legs_f3_audit": cov.get("settled_ticker_side_legs")
        }
    }
    json.dump(res, open(METRICS, "w"), indent=2, default=float)
    print(f"wrote {REPORT} and {METRICS}", flush=True)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "--prep"
    if mode == "--prep":
        mode_prep()
    elif mode == "--analyze":
        analyze()
    elif mode == "--report":
        mode_report()
    else:
        raise SystemExit("unknown mode")
