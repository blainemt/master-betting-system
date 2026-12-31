#!/usr/bin/env python3
"""arxiv3_hier_calib: hierarchical calibration by sport x market x side for legs priced 0.85-0.95.
Spec: research/strategy_lab/arxiv3_hier_calib_spec.md (SHA-256 locked before outcomes were joined).
Paper only, read-only inputs. Holdout: slate date >= 2026-12-28 excluded at load.
"""
from __future__ import annotations
import glob, gzip, hashlib, json, math, re, time, resource
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

REPO = Path("/workspace/master-betting")
SL = REPO / "research/strategy_lab"
SPEC = SL / "arxiv3_hier_calib_spec.md"
OUT_JSON = SL / "arxiv3_hier_calib.json"
OUT_MD = SL / "arxiv3_hier_calib.md"
SPEC_SHA = "6852e489195ddced5246b94e7d534b9e7a0793b80587da88862be8f73ccdf432"
ET = ZoneInfo("America/New_York")
HOLDOUT = "2026-12-28"
SEED = 20261230
B = 2000
GRID = [0.02, 0.05, 0.10, 0.20, 0.40, 0.80]
BURNIN = 5
T0 = time.time()

def log(m):
    print(f"[{time.time()-T0:6.1f}s | RSS {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024:6.0f}MB] {m}", flush=True)

MON = {m: i+1 for i, m in enumerate(["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"])}
def ticker_date(t):
    m = re.search(r"-(\d\d)([A-Z]{3})(\d\d)", str(t))
    if not m or m.group(2) not in MON:
        return None
    return f"20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}"

def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))

def sig(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -35, 35)))

def fee_ceil(p):
    p = np.clip(np.asarray(p, float), 0, 1)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0

def sport_of(series):
    s = series.upper()
    if s.startswith("KXNCAAMB"): return "NCAAB"
    if s.startswith("KXNBA"): return "NBA"
    if s.startswith("KXNHL"): return "NHL"
    if s.startswith("KXNFL"): return "NFL"
    return "OTHER"

def family_of(series):
    s = series.upper()
    if s.endswith("PROT"): return "PROT"
    if s.endswith("GAME"): return "game"
    if s.endswith("SPREAD"): return "spread"
    if s.endswith("TOTAL"): return "total"
    return "prop"

def game_of(sport, ticker):
    parts = str(ticker).split("-")
    return f"{sport}|{parts[1]}" if len(parts) > 1 else f"{sport}|{ticker}"

# ---------------------------------------------------------------- outcomes
def load_outcomes():
    res, srcs, conflicts = {}, {}, 0
    def put(t, r, src):
        nonlocal conflicts
        r = str(r or "").lower()
        if r not in ("yes", "no", "scalar", "void_scalar"):
            return
        if r == "void_scalar":
            r = "scalar"
        old = res.get(t)
        if old in ("yes", "no") and r in ("yes", "no") and old != r:
            conflicts += 1
            return
        if old in ("yes", "no"):
            return
        res[t] = r; srcs[t] = src
    def jl(p):
        with open(p) as fh:
            for line in fh:
                try: yield json.loads(line)
                except Exception: continue
    for p in ["research/forward_tracker/results.jsonl", "research/strategy_lab/chalk_capture/data/settled.jsonl",
              "research/results_grading/from_forward_tracker/results.jsonl"]:
        fp = REPO / p
        if fp.exists():
            for d in jl(fp):
                if d.get("ticker"): put(d["ticker"], d.get("result"), p)
    k = pd.read_csv(REPO / "data_pack_for_review/kalshi_contracts.csv", usecols=["dataset", "ticker", "result"])
    for t, r in k[k.dataset == "live_quotes_dec2026"][["ticker", "result"]].itertuples(index=False):
        put(t, r, "kalshi_contracts")
    for f in sorted(glob.glob(str(REPO / "research/data_guardian/backups/exp43_cache_pre_2026-12-29T054408PT/mk_*.json"))):
        for m in json.load(open(f)):
            put(m.get("ticker"), m.get("result"), "exp43_cache")
    for f in glob.glob(str(REPO / "research/**/kalshi_hist/markets/*.json"), recursive=True) + glob.glob(str(REPO / "research/freebuff_runs/ess001_cache/markets/*.json")):
        try: dd = json.load(open(f))
        except Exception: continue
        ms = []
        if isinstance(dd, dict):
            ms = list(dd.get("markets") or [])
            if isinstance(dd.get("event"), dict):
                ms += list(dd["event"].get("markets") or [])
        elif isinstance(dd, list):
            ms = dd
        for m in ms:
            if isinstance(m, dict) and m.get("ticker"):
                put(m["ticker"], m.get("result"), "kalshi_hist_cache")
    return res, conflicts

# ---------------------------------------------------------------- quotes
def load_quotes():
    cols = ["ticker", "series", "sport", "side", "bid", "ask", "pregame", "minutes_to_tip", "game_start_utc"]
    best = {}
    files = sorted(glob.glob(str(REPO / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    qtl_tickers = set()
    for f in files:
        s = pd.read_parquet(f, columns=cols)
        qtl_tickers.update(s.ticker.unique())
        s = s[s.pregame == True]
        mtt = pd.to_numeric(s.minutes_to_tip, errors="coerce")
        bid = pd.to_numeric(s.bid, errors="coerce"); ask = pd.to_numeric(s.ask, errors="coerce")
        ok = (mtt >= 5) & (ask >= 0.01) & (ask <= 0.99) & (bid >= 0.01) & (bid <= 0.99) & (bid <= ask)
        s = s[ok]
        for r in s.itertuples(index=False):
            key = (r.ticker, str(r.side).lower())
            m = float(r.minutes_to_tip)
            c = best.get(key)
            if c is None or m < c[0]:
                best[key] = (m, r.series, float(r.bid), float(r.ask), r.game_start_utc, "qtl")
    n_qtl = len(best)
    # chalk supplement: tickers never in quote_time_log
    for f in sorted(glob.glob(str(REPO / "research/strategy_lab/chalk_capture/data/snap_*.jsonl.gz"))):
        with gzip.open(f, "rt") as fh:
            for line in fh:
                try: d = json.loads(line)
                except Exception: continue
                t = d.get("ticker")
                if t in qtl_tickers: continue
                try:
                    h = float(d["hours_to_occ"]); ask = float(d["ask"]); bid = float(d["bid"])
                except Exception: continue
                m = (h - 3.0) * 60.0
                if not (m >= 5 and 0.01 <= ask <= 0.99 and 0.01 <= bid <= 0.99 and bid <= ask): continue
                key = (t, str(d.get("side")).lower())
                c = best.get(key)
                if c is None or m < c[0]:
                    occ = pd.Timestamp(d["occ"]) - pd.Timedelta(hours=3)
                    best[key] = (m, t.split("-")[0], bid, ask, occ.isoformat(), "chalk")
    rows = []
    for (t, side), (m, ser, bid, ask, start, src) in best.items():
        if side not in ("yes", "no"): continue
        rows.append((t, side, ser, bid, ask, m, start, src))
    df = pd.DataFrame(rows, columns=["ticker", "side", "series", "bid", "ask", "mtt", "start", "src"])
    log(f"decision quotes: {len(df):,} ticker-sides (qtl {n_qtl:,}, chalk supplement {len(df)-n_qtl:,})")
    return df

def build_panel():
    df = load_quotes()
    df["tdate"] = df.ticker.map(ticker_date)
    st = pd.to_datetime(df.start, utc=True, errors="coerce")
    df["et_start"] = st.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    n0 = len(df)
    df = df[df.tdate.notna()]
    hold = (df.tdate >= HOLDOUT) | (df.et_start.fillna("0000") >= HOLDOUT)
    n_hold = int(hold.sum())
    df = df[~hold].copy()
    df["date"] = df.tdate
    df["sport"] = df.series.map(sport_of)
    df["family"] = df.series.map(family_of)
    df["game"] = [game_of(s, t) for s, t in zip(df.sport, df.ticker)]
    df["spread"] = df.ask - df.bid
    res, conflicts = load_outcomes()
    df["result"] = df.ticker.map(res)
    band = df[(df.ask >= 0.85 - 1e-9) & (df.ask <= 0.95 + 1e-9)].copy()
    info = {"decision_quotes_all": n0, "dropped_holdout_ticker_sides": n_hold, "outcome_conflicts": conflicts,
            "band_rows_preholdout": int(len(band))}
    band["settle"] = np.where(band.result.isin(["yes", "no"]), "binary", np.where(band.result.isna(), "unsettled", "scalar"))
    info["band_settlement"] = band.settle.value_counts().to_dict()
    info["band_unsettled_by_series"] = band[band.settle == "unsettled"].series.value_counts().to_dict()
    b = band[band.settle == "binary"].copy()
    b["y"] = ((b.result == "yes") == (b.side == "yes")).astype(int)
    b["cell"] = b.sport + "|" + b.family + "|" + b.side
    info["prot_rows_in_band"] = int((b.family == "PROT").sum())
    return b, info

# ---------------------------------------------------------------- models
def fit_offset_intercept(y, o, pen=0.0):
    mu = 0.0
    for _ in range(50):
        p = sig(o + mu); w = p * (1 - p)
        g = np.sum(y - p) - pen * mu
        h = np.sum(w) + pen
        step = g / h
        mu += step
        if abs(step) < 1e-10: break
    return mu

def design(df, cols_spec):
    mats = [np.ones((len(df), 1))]
    names = ["mu"]; levels = [0]
    for name, lev in cols_spec:
        vals = df[name].astype(str).to_numpy()
        for u in sorted(pd.unique(vals)):
            mats.append((vals == u).astype(float)[:, None]); names.append(f"{name}={u}"); levels.append(lev)
    return np.hstack(mats), names, np.array(levels)

SPEC_COLS = [("sport", 1), ("family", 1), ("side", 1), ("sm", 2), ("ss", 2), ("ms", 2), ("cell", 3)]

def add_inter(df):
    df = df.copy()
    df["sm"] = df.sport + ":" + df.family
    df["ss"] = df.sport + ":" + df.side
    df["ms"] = df.family + ":" + df.side
    return df

class HierFitter:
    """Penalized offset-logistic on aggregated (design row, ask) groups; identical likelihood to row-level fit."""
    def __init__(self, X, y, o, levels):
        key = np.hstack([X, np.round(o, 10)[:, None]])
        uq, inv = np.unique(key, axis=0, return_inverse=True)
        inv = inv.ravel()
        self.X = uq[:, :-1]
        self.o = uq[:, -1]
        self.n = np.bincount(inv).astype(float)
        self.k = np.bincount(inv, weights=y)
        self.levels = levels
        self.p_ = X.shape[1]

    def fit(self, taus, beta0=None):
        X, o, n, k = self.X, self.o, self.n, self.k
        pen = np.zeros(self.p_)
        for j, lv in enumerate(self.levels):
            if lv > 0: pen[j] = 1.0 / taus[lv - 1] ** 2
        beta = np.zeros(self.p_) if beta0 is None else beta0.copy()
        for _ in range(100):
            p = sig(o + X @ beta)
            w = n * np.clip(p * (1 - p), 1e-9, None)
            g = X.T @ (k - n * p) - pen * beta
            H = (X * w[:, None]).T @ X + np.diag(pen)
            step = np.linalg.solve(H + 1e-10 * np.eye(self.p_), g)
            beta += step
            if np.max(np.abs(step)) < 1e-10: break
        p = np.clip(sig(o + X @ beta), 1e-12, 1 - 1e-12)
        ll = float(np.sum(k * np.log(p) + (n - k) * np.log(1 - p)))
        w = n * np.clip(p * (1 - p), 1e-9, None)
        H = (X * w[:, None]).T @ X + np.diag(pen)
        _, logdet = np.linalg.slogdet(H)
        kk = [int(np.sum(self.levels == lv)) for lv in (1, 2, 3)]
        ml = ll - 0.5 * float(np.sum(pen * beta ** 2)) - 0.5 * logdet + 0.5 * sum(a * math.log(1.0 / t ** 2) for a, t in zip(kk, taus))
        return beta, ml

def select_hier(train):
    X, names, levels = design(train, SPEC_COLS)
    y = train.y.to_numpy(float); o = logit(train.ask.to_numpy(float))
    F = HierFitter(X, y, o, levels)
    best = None; warm = None
    for t1 in GRID:
        for t2 in GRID:
            for t3 in GRID:
                beta, ml = F.fit((t1, t2, t3), warm)
                warm = beta
                if best is None or ml > best[0]:
                    best = (ml, (t1, t2, t3), beta)
    return best, names

def predict_hier(beta, names, test):
    idx = {n: i for i, n in enumerate(names)}
    eta = logit(test.ask.to_numpy(float)) + beta[idx["mu"]]
    t = add_inter(test)
    for name, _ in SPEC_COLS:
        vals = t[name].astype(str).to_numpy()
        eta += np.array([beta[idx[f"{name}={v}"]] if f"{name}={v}" in idx else 0.0 for v in vals])
    return sig(eta)

def fit_unpooled(train, mu):
    out = {}
    for c, g in train.groupby("cell"):
        out[c] = fit_offset_intercept(g.y.to_numpy(float), logit(g.ask.to_numpy(float)))
    return out

def fit_eb(train, mu):
    est = {}
    for c, g in train.groupby("cell"):
        y = g.y.to_numpy(float); o = logit(g.ask.to_numpy(float))
        a = fit_offset_intercept(y, o)
        p = sig(o + a); v = 1.0 / max(np.sum(p * (1 - p)), 1e-9)
        est[c] = (a, v, len(g))
    big = [(a, v) for a, v, n in est.values() if n >= 20]
    if len(big) >= 2:
        aa = np.array([a for a, v in big]); vv = np.array([v for a, v in big])
        tau2 = max(0.0, float(np.var(aa, ddof=1) - np.mean(vv)))
    else:
        tau2 = 0.0
    return {c: mu + (tau2 / (tau2 + v)) * (a - mu) for c, (a, v, n) in est.items()}, tau2

# ---------------------------------------------------------------- inference
def cluster_boot(values, clusters, seed, Bn=B):
    values = np.asarray(values, float)
    clusters = np.asarray(clusters)
    uc, inv = np.unique(clusters, return_inverse=True)
    sums = np.bincount(inv, weights=values, minlength=len(uc))
    cnts = np.bincount(inv, minlength=len(uc)).astype(float)
    rng = np.random.default_rng(seed)
    boots = np.empty(Bn)
    for b in range(Bn):
        pick = rng.integers(0, len(uc), len(uc))
        boots[b] = sums[pick].sum() / cnts[pick].sum()
    return boots

def summarize(values, dates, games, seed):
    values = np.asarray(values, float)
    if len(values) == 0:
        return None
    bd = cluster_boot(values, dates, seed)
    bg = cluster_boot(values, games, seed + 1)
    return {"mean": float(values.mean()),
            "ci_date": [float(np.quantile(bd, 0.025)), float(np.quantile(bd, 0.975))],
            "ci_game": [float(np.quantile(bg, 0.025)), float(np.quantile(bg, 0.975))],
            "p_two_date": float(max(1/(B+1), 2 * min(np.mean(bd <= 0), np.mean(bd >= 0)))),
            "p_one_gt0_date": float((1 + np.sum(bd <= 0)) / (B + 1)),
            "n_dates": int(len(np.unique(dates))), "n_games": int(len(np.unique(games)))}

def bh_holm(pvals):
    m = len(pvals); bh = [None]*m; holm = [None]*m
    order = sorted(range(m), key=lambda i: pvals[i])
    run = 1.0
    for rank in range(m, 0, -1):
        i = order[rank-1]; run = min(run, pvals[i] * m / rank); bh[i] = float(min(1.0, run))
    run = 0.0
    for rank in range(1, m+1):
        i = order[rank-1]; run = max(run, pvals[i] * (m - rank + 1)); holm[i] = float(min(1.0, run))
    return bh, holm

def ll(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def walk_forward(P):
    dates = sorted(P.date.unique())
    scored = []
    fits = []
    for i, d in enumerate(dates):
        if i < BURNIN: continue
        tr = P[P.date < d]; te = P[P.date == d].copy()
        if len(te) == 0: continue
        y = tr.y.to_numpy(float); o = logit(tr.ask.to_numpy(float))
        mu = fit_offset_intercept(y, o)
        unp = fit_unpooled(tr, mu)
        eb, tau2 = fit_eb(tr, mu)
        (ml, taus, beta), names = select_hier(add_inter(tr))
        te["p_ask"] = te.ask.to_numpy(float)
        te["p_flat"] = sig(logit(te.ask.to_numpy(float)) + mu)
        te["p_unpooled"] = sig(logit(te.ask.to_numpy(float)) + te.cell.map(lambda c: unp.get(c, mu)).to_numpy(float))
        te["p_hier"] = predict_hier(beta, names, te)
        te["p_eb"] = sig(logit(te.ask.to_numpy(float)) + te.cell.map(lambda c: eb.get(c, mu)).to_numpy(float))
        scored.append(te)
        fits.append({"date": d, "n_train": int(len(tr)), "n_test": int(len(te)), "mu_flat": float(mu),
                     "taus": list(taus), "eb_tau2": float(tau2),
                     "coef": {n: float(bv) for n, bv in zip(names, beta)}})
        log(f"wf {d}: train {len(tr)} test {len(te)} mu {mu:+.4f} taus {taus}")
    return pd.concat(scored, ignore_index=True), fits, dates

MODELS = ["ask", "flat", "unpooled", "hier", "eb"]

def score_block(S, seed0):
    y = S.y.to_numpy(float)
    out = {"n": int(len(S)), "n_days": int(S.date.nunique()), "n_games": int(S.game.nunique()),
           "date_min": str(S.date.min()), "date_max": str(S.date.max()), "models": {}, "diffs_vs_hier": {}}
    for m in MODELS:
        p = S["p_" + m].to_numpy(float)
        out["models"][m] = {"logloss": float(ll(y, p).mean()), "brier": float(np.mean((p - y) ** 2)),
                            "mean_p": float(p.mean()), "hit": float(y.mean())}
    for j, m in enumerate(["ask", "flat", "unpooled", "eb"]):
        d_ll = ll(y, S["p_" + m].to_numpy(float)) - ll(y, S.p_hier.to_numpy(float))
        d_br = (S["p_" + m].to_numpy(float) - y) ** 2 - (S.p_hier.to_numpy(float) - y) ** 2
        out["diffs_vs_hier"][m] = {"logloss": summarize(d_ll, S.date, S.game, seed0 + 10*j),
                                   "brier": summarize(d_br, S.date, S.game, seed0 + 10*j + 5)}
    return out

def main():
    sha = hashlib.sha256(SPEC.read_bytes()).hexdigest()
    assert sha == SPEC_SHA, f"spec hash mismatch {sha}"
    panel, info = build_panel()
    log(f"panel band settled binary: {len(panel)}; info {info}")
    prim = panel[panel.spread <= 0.02 + 1e-9].copy()
    wide = panel[(panel.spread > 0.02 + 1e-9) & (panel.spread <= 0.05 + 1e-9)].copy()
    log(f"primary spread<=2c: {len(prim)} rows, {prim.date.nunique()} dates; wide 2-5c: {len(wide)}")
    S, fits, dates = walk_forward(prim)
    res = {"spec_sha256": sha, "holdout_rule": "drop ticker date >= 2026-12-28 or ET start date >= 2026-12-28",
           "data_info": info, "primary_rows": int(len(prim)), "primary_dates": dates,
           "primary_src_counts": prim.src.value_counts().to_dict(), "wide_rows": int(len(wide)),
           "max_date_used": str(panel.date.max()), "fits": fits}
    assert panel.date.max() < HOLDOUT
    res["forward"] = score_block(S, SEED)
    # BH/Holm across 3 primary log-loss comparisons
    comps = ["ask", "flat", "unpooled"]
    pv = [res["forward"]["diffs_vs_hier"][m]["logloss"]["p_two_date"] for m in comps]
    bh, holm = bh_holm(pv)
    for m, q, h in zip(comps, bh, holm):
        res["forward"]["diffs_vs_hier"][m]["logloss"]["bh_q"] = q
        res["forward"]["diffs_vs_hier"][m]["logloss"]["holm_p"] = h
    # bins
    S["bin"] = pd.cut(S.ask, [0.85 - 1e-9, 0.88, 0.92, 0.95 + 1e-9], labels=["0.85-0.88", "0.88-0.92", "0.92-0.95"], right=False)
    res["bins"] = {}
    for bname, g in S.groupby("bin", observed=True):
        res["bins"][str(bname)] = score_block(g, SEED + 100)
    # representative rung per (game, cell)
    R = S.assign(dist=(S.ask - 0.90).abs()).sort_values(["game", "cell", "dist", "ticker"]).groupby(["game", "cell"], as_index=False).head(1)
    res["representative_rung"] = score_block(R, SEED + 200)
    # wide spread band scored with models trained on primary history (descriptive)
    res["cells"] = cell_table(S)
    formal = [c for c in res["cells"] if c["formal"]]
    pv = [c["net_fee"]["p_one_gt0_date"] for c in formal]
    bh, holm = bh_holm(pv) if pv else ([], [])
    for c, q, h in zip(formal, bh, holm):
        c["bh_q"] = q; c["holm_p"] = h
    for c in res["cells"]:
        if not c["formal"]:
            c["bh_q"] = None; c["holm_p"] = None
        c["fee_clearing"] = bool(c["formal"] and c["n_days"] >= 14 and c["net_fee"]["mean"] > 0
                                 and c["net_fee"]["ci_date"][0] > 0 and c["net_fee"]["ci_game"][0] > 0
                                 and c["bh_q"] is not None and c["bh_q"] <= 0.05
                                 and c["half1_net"] is not None and c["half2_net"] is not None
                                 and c["half1_net"] > 0 and c["half2_net"] > 0)
    res["N_cells"] = len(formal)
    # wide band descriptive cell gaps (realized), models not refit
    res["wide_band_desc"] = desc_cells(wide)
    res["prot"] = prot_check()
    # verdict
    fa = res["forward"]["diffs_vs_hier"]["ask"]["logloss"]
    ff = res["forward"]["diffs_vs_hier"]["flat"]["logloss"]
    calib = fa["ci_date"][0] > 0 and fa["bh_q"] <= 0.05 and (ff["mean"] >= 0 or ff["ci_date"][0] <= 0 <= ff["ci_date"][1])
    shadow = any(c["fee_clearing"] for c in res["cells"])
    res["verdict"] = "SHADOW_LEAD" if shadow else ("CALIBRATION_FIX" if calib else "NO_EDGE")
    res["verdict_flags"] = {"calibration_fix": bool(calib), "shadow_lead": bool(shadow)}
    OUT_JSON.write_text(json.dumps(res, indent=1, default=str))
    log(f"wrote {OUT_JSON}")
    return res

def cell_table(S):
    out = []
    sdates = sorted(S.date.unique())
    for cell, g in S.groupby("cell"):
        ds = sorted(g.date.unique())
        mid = sdates[len(sdates)//2]
        h1 = g[g.date < mid]; h2 = g[g.date >= mid]
        fee = fee_ceil(g.ask.to_numpy(float))
        net = g.y.to_numpy(float) - g.ask.to_numpy(float) - fee
        sport, fam, side = cell.split("|")
        rec = {"cell": cell, "sport": sport, "family": fam, "side": side, "n": int(len(g)),
               "n_games": int(g.game.nunique()), "date_min": ds[0], "date_max": ds[-1], "n_days": len(ds),
               "too_short": len(ds) < 14, "mean_ask": float(g.ask.mean()), "hit": float(g.y.mean()),
               "mean_fee": float(fee.mean()),
               "realized_gap": summarize(g.y.to_numpy(float) - g.ask.to_numpy(float), g.date, g.game, SEED + 300),
               "net_fee": summarize(net, g.date, g.game, SEED + 400),
               "post_gap_hier": summarize(g.p_hier.to_numpy(float) - g.ask.to_numpy(float), g.date, g.game, SEED + 500),
               "post_gap_eb": summarize(g.p_eb.to_numpy(float) - g.ask.to_numpy(float), g.date, g.game, SEED + 600),
               "half1_net": float((h1.y - h1.ask - fee_ceil(h1.ask.to_numpy(float))).mean()) if len(h1) else None,
               "half2_net": float((h2.y - h2.ask - fee_ceil(h2.ask.to_numpy(float))).mean()) if len(h2) else None,
               "half1_n": int(len(h1)), "half2_n": int(len(h2)),
               "roi_net": float(np.mean(net / (g.ask.to_numpy(float) + fee)))}
        rec["formal"] = rec["n"] >= 30
        out.append(rec)
    return sorted(out, key=lambda r: r["cell"])

def desc_cells(W):
    out = []
    for cell, g in W.groupby("cell"):
        fee = fee_ceil(g.ask.to_numpy(float))
        ds = sorted(g.date.unique())
        out.append({"cell": cell, "n": int(len(g)), "n_games": int(g.game.nunique()), "n_days": len(ds),
                    "date_min": ds[0], "date_max": ds[-1], "mean_ask": float(g.ask.mean()), "hit": float(g.y.mean()),
                    "realized_gap": float((g.y - g.ask).mean()),
                    "net_fee": summarize(g.y.to_numpy(float) - g.ask.to_numpy(float) - fee, g.date, g.game, SEED + 700)})
    return out

def prot_check():
    # PROT only appears in placed-ticket records; count local PROT series rows without using outcomes for fitting.
    n = 0; files = []
    for p in ["research/claude_architect/reports/CLA-766_scripts/prot_asof_legs.jsonl", "research/claude_architect/reports/CLA-659_scripts/e2_prot_legs.jsonl"]:
        fp = REPO / p
        if fp.exists():
            k = sum(1 for line in open(fp) if "PROT" in line.split("-")[0] or "PROT-" in line)
            files.append({"file": p, "prot_rows": k}); n += k
    return {"note": "No unselected PROT quote panel on disk (quote_time_log has no PROT series; chalk PROT hits are player names). PROT rows exist only in placed-ticket records, which are builder-selected.", "files": files}

if __name__ == "__main__":
    main()
