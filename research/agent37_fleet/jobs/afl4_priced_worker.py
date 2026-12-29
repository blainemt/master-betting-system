#!/usr/bin/env python3
"""AFL-3 spec 'priced tail + piecewise calibration' sweep (internal batch AFL-4), 42 shards.
Research only. Core 6 sports only. Safe exported research files only.
Final holdout 2026-12-28..2027-02-25 is excluded everywhere.
Reads AGENT37_INPUT_DIR, writes result.json (+ team_map/join coverage for Track B) to AGENT37_OUTPUT_DIR.
"""
import argparse, json, math, os, time, traceback, glob, unicodedata, re
from pathlib import Path
import numpy as np
import pandas as pd

T0 = time.time()
IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./afl4_out"))
OUT.mkdir(parents=True, exist_ok=True)
CORE = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
SPORT_MAP = {"nba": "NBA", "nfl": "NFL", "nhl": "NHL", "cbb": "NCAAB", "ncaab": "NCAAB",
             "ncaaf": "NCAAF", "cfb": "NCAAF", "mlb": "MLB"}
EPS = 1e-6
HOLDOUT_START = "2026-12-28"
HOLDOUT_END = "2027-02-25"
KNOTS = [0.80, 0.85, 0.90, 0.95]
BANDS = [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.01)]
BOOK_LABEL = "sportsbook implied probabilities (FanDuel/DraftKings/BetMGM/BetRivers/Caesars/Bovada/Fanatics; no Pinnacle), NOT Kalshi asks"

def find_file(name):
    hits = sorted(IN.rglob(name))
    return hits[0] if hits else None

def clip(p):
    return np.clip(np.asarray(p, float), EPS, 1 - EPS)

def logit(p):
    p = clip(p)
    return np.log(p / (1 - p))

def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(x, float), -30, 30)))

def norm_sf(t):
    if t is None or not np.isfinite(t):
        return None
    return float(0.5 * math.erfc(float(t) / math.sqrt(2.0)))

def safe_num(s):
    return pd.to_numeric(s, errors="coerce")

def clustered_t(values, clusters):
    v = np.asarray(values, float)
    c = np.asarray(clusters).astype(str)
    ok = np.isfinite(v)
    v, c = v[ok], c[ok]
    n = int(len(v))
    out = {"n": n, "n_clusters": 0, "mean": None, "se": None, "t": None, "p": None}
    if n == 0:
        return out
    mean = float(v.mean())
    out["mean"] = mean
    g = pd.DataFrame({"v": v, "c": c}).groupby("c", sort=False)["v"].agg(["sum", "count"])
    G = int(len(g))
    out["n_clusters"] = G
    if G < 3:
        return out
    scores = g["sum"].to_numpy() - g["count"].to_numpy() * mean
    var = (G / (G - 1.0)) * float(np.sum(scores ** 2)) / (n ** 2)
    if not np.isfinite(var) or var <= 1e-24:
        out["zero_variance"] = True
        return out
    se = math.sqrt(var)
    out["se"] = se
    out["t"] = float(mean / se)
    out["p"] = norm_sf(mean / se)
    return out

def both_t(values, gids, dates):
    gt = clustered_t(values, gids)
    dt = clustered_t(values, dates)
    tg, td = gt.get("t"), dt.get("t")
    ps = [p for p in (gt.get("p"), dt.get("p")) if p is not None]
    return {"n": gt["n"], "mean": gt["mean"], "t_game": tg, "t_date": td,
            "n_games": gt["n_clusters"], "n_dates": dt["n_clusters"],
            "p": (max(ps) if len(ps) == 2 else None),
            "zero_variance": bool(gt.get("zero_variance") or dt.get("zero_variance"))}

def read_jsonl(path):
    rows = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return pd.DataFrame(rows)

def canon_sport(x):
    s = str(x).strip()
    if s.upper() in CORE:
        return s.upper()
    return SPORT_MAP.get(s.lower())

def in_final_holdout(dates):
    d = pd.Series(dates).astype(str).str[:10]
    return ((d >= HOLDOUT_START) & (d <= HOLDOUT_END)).to_numpy()

def season_from_date(d, sport):
    d = str(d)[:10]
    y, m = int(d[:4]), int(d[5:7])
    if sport in ("NBA", "NHL", "NCAAB"):
        s = y if m >= 8 else y - 1
    elif sport in ("NFL", "NCAAF"):
        s = y if m >= 7 else y - 1
    else:
        s = y
    return f"{s}-{str(s + 1)[2:]}" if sport != "MLB" else str(s)

def norm_name(x):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return None
    s = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", "", s.replace("-", " ").replace(".", ""))
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()

def clean(o):
    """JSON-safe."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating,)):
        o = float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float) and not np.isfinite(o):
        return None
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    return o

# ---------------------------------------------------------------------------
# Calibration legs
# ---------------------------------------------------------------------------
KEEP = ["sport", "season", "date", "gid", "market", "side", "ask", "model_p", "hit", "prot", "source",
        "alt_dist", "price_source", "player_key", "entity", "player", "player_id", "event_id", "line", "split",
        "f_ewm5_usage", "f_target_share", "f_wopr", "f_snap", "f_route", "f_toi", "f_toi_trend", "f_pp_share",
        "f_backup", "f_close_tot", "f_blowout", "f_abs_spread", "f_tempo", "f_pred_tempo", "f_pace", "rg", "class"]

def _keep(df):
    for c in KEEP:
        if c not in df.columns:
            df[c] = np.nan
    return df[KEEP].copy()

def load_fs_hist():
    p = find_file("fs_legs.parquet")
    if p is None:
        return pd.DataFrame(columns=KEEP), ["fs_legs.parquet missing"]
    df = pd.read_parquet(p)
    df["sport"] = df["sport"].map(canon_sport)
    df = df[df["sport"].isin(CORE)].copy()
    df["side"] = df["side"].astype(str).str.upper()
    df["market"] = df["market"].astype(str)
    df["ask"] = safe_num(df["ask"])
    mp = safe_num(df["f_p_model"]) if "f_p_model" in df.columns else pd.Series(np.nan, index=df.index)
    df["model_p"] = mp.where(mp.notna(), safe_num(df["fair"]))
    df["hit"] = safe_num(df["hit"])
    df["gid"] = df["gid"].astype(str)
    df["date"] = df["date"].astype(str).str[:10]
    df["prot"] = df["market"].str.upper().str.contains("PROT")
    df["source"] = "fs_legs"
    df["split"] = "hist"
    return _keep(df), []

def load_fs_forward():
    p = find_file("fs_forward.parquet")
    if p is None:
        return pd.DataFrame(columns=KEEP), ["fs_forward.parquet missing"]
    df = pd.read_parquet(p)
    df["sport"] = df["sport"].map(canon_sport)
    df = df[df["sport"].isin(CORE)].copy()
    df["side"] = df["side"].astype(str).str.upper()
    df["market"] = df["market"].astype(str)
    df["ask"] = safe_num(df["ask"])
    mp = safe_num(df["f_p_model"]) if "f_p_model" in df.columns else pd.Series(np.nan, index=df.index)
    df["model_p"] = mp.where(mp.notna(), safe_num(df["fair"]))
    df["hit"] = safe_num(df["hit"])
    df["gid"] = df["gid"].astype(str)
    df["date"] = df["date"].astype(str).str[:10]
    df["season"] = "2026-27"
    df["prot"] = df["market"].str.upper().str.contains("PROT")
    df["source"] = "fs_forward"
    df["split"] = "forward"
    return _keep(df), []

def load_legs_all():
    p = find_file("legs_all.jsonl")
    if p is None:
        return pd.DataFrame(columns=KEEP), ["legs_all.jsonl missing"]
    df = read_jsonl(p)
    notes = []
    df["sport"] = df["sport"].map(canon_sport)
    before = len(df)
    df = df[df["sport"].isin(CORE)].copy()
    if before - len(df):
        notes.append(f"legs_all dropped {before - len(df)} non-core rows")
    df["side"] = df["side"].astype(str).str.upper()
    df["market"] = df["market"].astype(str)
    df["ask"] = safe_num(df["ask"])
    mp = safe_num(df["model_p"]) if "model_p" in df.columns else pd.Series(np.nan, index=df.index)
    df["model_p"] = mp
    res = df["result"].astype(str).str.lower()
    df = df[res.isin(["hit", "miss"])].copy()
    if "ticker" in df.columns:
        n0 = len(df)
        df = df.sort_values("ask").drop_duplicates(["ticker", "side"], keep="first").copy()  # lowest recorded ask per contract
        notes.append(f"legs_all deduped reused ticket legs on (ticker, side): {n0} -> {len(df)} (kept lowest ask)")
    df["hit"] = (df["result"].astype(str).str.lower() == "hit").astype(float)
    df["gid"] = df["event_id"].astype(str)
    date = df["slate_date"] if "slate_date" in df.columns else df["date"]
    df["date"] = date.astype(str).str[:10]
    df["season"] = "2026-27"
    df["prot"] = df["market"].str.upper().str.contains("PROT") | df["ticker"].astype(str).str.upper().str.contains("PROT")
    df["source"] = "legs_all"
    df["price_source"] = "kalshi_ask"
    df["split"] = "forward"
    return _keep(df), notes

def load_prot_yes():
    p = find_file("prot_yes_joined.jsonl")
    if p is None:
        return pd.DataFrame(columns=KEEP), ["prot_yes_joined.jsonl missing"]
    df = read_jsonl(p)
    out = pd.DataFrame()
    out["sport"] = ["NBA"] * len(df)
    out["market"] = df["tkr"].astype(str).str.split("-").str[0]
    out["side"] = "YES"
    out["ask"] = safe_num(df["ask"])
    out["model_p"] = safe_num(df["p"])
    res = df["res"].astype(str).str.lower()
    out["hit"] = np.where(res == "hit", 1.0, np.where(res == "miss", 0.0, np.nan))
    # ticker like KXNBAASTPROT-26DEC21CHIMIA-...
    ev = df["tkr"].astype(str).str.split("-").str[1]
    out["gid"] = ev
    out["date"] = df["sd"].astype(str).str[:10]
    out["season"] = "2026-27"
    out["prot"] = True
    out["source"] = "prot_yes_joined"
    out["price_source"] = "kalshi_ask"
    out["split"] = "forward"
    out["player_key"] = df["pk"].astype(str)
    out = out[out["hit"].isin([0.0, 1.0])]
    return _keep(out), [f"prot_yes_joined rows kept {len(out)}"]

def load_mlb():
    p = find_file("mlb_wf_legs.parquet") or find_file("mlb_wf_legs.jsonl")
    if p is None:
        return pd.DataFrame(columns=KEEP), ["mlb wf legs missing"]
    df = pd.read_parquet(p) if str(p).endswith("parquet") else read_jsonl(p)
    out = pd.DataFrame()
    out["sport"] = ["MLB"] * len(df)
    out["gid"] = df["g"].astype(str)
    out["date"] = out["gid"].str[:10]
    out["season"] = df["s"].astype(str)
    out["model_p"] = safe_num(df["p1"])
    out["ask"] = np.nan
    out["hit"] = safe_num(df["y"])
    out["class"] = df["c"].astype(str)
    out["market"] = out["class"]
    out["side"] = np.where(out["class"].str.startswith(("A", "R", "F", "D")), "NO", "UNK")
    out["prot"] = False
    out["split"] = np.where(out["season"] == "2025", "latest_holdout", "hist")
    out["source"] = "mlb_wf_legs"
    return _keep(out), ["MLB wf legs unpriced; 2025 latest season used as holdout, not 2026-27 forward"]

def load_ncaaf():
    p = find_file("ncaaf_oof.parquet")
    if p is None:
        return pd.DataFrame(columns=KEEP), ["ncaaf_oof missing"]
    df = pd.read_parquet(p)
    out = pd.DataFrame()
    out["sport"] = ["NCAAF"] * len(df)
    out["gid"] = df["e"].astype(str) if "e" in df.columns else df["id"].astype(str)
    out["date"] = df["sd"].astype(str).str[:10]
    out["season"] = "2026"
    out["model_p"] = safe_num(df["p1"])
    out["ask"] = np.nan
    out["hit"] = safe_num(df["y"])
    out["market"] = df["mk"].astype(str) if "mk" in df.columns else ""
    out["rg"] = df["rg"].astype(str) if "rg" in df.columns else ""
    out["side"] = "UNK"
    out["prot"] = False
    out["alt_dist"] = safe_num(df["k"]) if "k" in df.columns else np.nan
    dates = sorted(out["date"].dropna().unique())
    cut = dates[len(dates) // 2] if len(dates) >= 4 else (dates[-1] if dates else "")
    out["split"] = np.where(out["date"] >= cut, "forward", "hist")
    out["source"] = "ncaaf_oof"
    return _keep(out), [f"NCAAF oof unpriced, no side; within-2026 split at {cut} (not a true 2026-27 priced forward)"]

def sport_frame(sport, include_prot_yes=True):
    notes = []
    parts = []
    if sport in ("NBA", "NFL", "NHL", "NCAAB"):
        for fn in (load_fs_hist, load_fs_forward, load_legs_all):
            d, n = fn()
            notes += n
            if len(d):
                parts.append(d[d["sport"] == sport])
        if sport == "NBA" and include_prot_yes:
            notes.append("prot_yes_joined.jsonl not appended: all 376 of its tickers are already present in legs_all (duplicate check)")
    elif sport == "MLB":
        d, n = load_mlb(); notes += n; parts.append(d)
    elif sport == "NCAAF":
        d, n = load_ncaaf(); notes += n; parts.append(d)
    if not parts:
        return pd.DataFrame(columns=KEEP), notes
    if sport in ("NBA", "NFL", "NHL", "NCAAB") and len(parts) >= 1:
        fw = [x for x in parts if len(x) and (x["source"] == "fs_forward").all()]
        if fw:
            fmax = str(fw[0]["date"].max())
            newparts = []
            for x in parts:
                if len(x) and (x["source"] == "legs_all").all():
                    keep = (x["date"] > fmax) | x["prot"].astype(bool)
                    notes.append(f"legs_all: fs_forward covers through {fmax}; kept legs_all rows after {fmax} plus all *PROT rows ({int(keep.sum())}/{len(x)}) to avoid double counting")
                    x = x[keep]
                newparts.append(x)
            parts = newparts
    df = pd.concat(parts, ignore_index=True, sort=False)
    df = df[df["hit"].isin([0, 1, 0.0, 1.0])].copy()
    df["hit"] = df["hit"].astype(float)
    fh = in_final_holdout(df["date"])
    if fh.any():
        notes.append(f"excluded {int(fh.sum())} rows inside final holdout {HOLDOUT_START}..{HOLDOUT_END}")
    df = df[~fh].copy()
    df["prot"] = df["prot"].fillna(False).astype(bool)
    return df.reset_index(drop=True), notes

def segment_mask(df, sport, segment):
    side = df["side"].astype(str).str.upper()
    ask = safe_num(df["ask"])
    mp = safe_num(df["model_p"])
    prot = df["prot"].astype(bool)
    notes = []
    if segment == "prot_floor_yes":
        if sport in ("NBA", "NFL"):
            floor = (side == "YES") & ((mp >= 0.80) | (ask >= 0.80)) & (~prot)
            return prot & (side == "YES") | floor, [f"*PROT YES rows {int((prot & (side == 'YES')).sum())}; floor YES proxy added {int(floor.sum())}"]
        if sport == "NCAAF":
            m = (df["rg"].astype(str) == "fl") | (mp >= 0.80)
            return m, ["NCAAF no side; floor proxy rg=='fl' or model_p>=0.80"]
        if sport == "MLB":
            return mp >= 0.80, ["MLB floor proxy model_p>=0.80"]
        if sport == "NHL":
            floor = (side == "YES") & ((mp >= 0.70) | (ask >= 0.70))
            return floor, ["NHL floor YES proxy (no *PROT history): NHL historical YES asks rarely reach 0.80 (15 rows), so proxy widened to YES with model or ask >= 0.70"]
        floor = (side == "YES") & ((mp >= 0.80) | (ask >= 0.80))
        return floor, [f"{sport} floor YES proxy (no *PROT history)"]
    if segment == "no_ceilings":
        if sport in ("NCAAF", "MLB"):
            return mp >= 0.80, [f"{sport} NO-ceiling proxy model_p>=0.80"]
        if sport == "NCAAB":
            return (side == "NO") & ((ask >= 0.65) | (mp >= 0.65)), ["NCAAB NO ceilings: historical NCAAB NO asks >= 0.80 number only 8 rows, so shadow ceiling proxy widened to NO with ask or model_p >= 0.65"]
        return (side == "NO") & ((ask >= 0.80) | (mp >= 0.80)), ["NO ceilings = side NO and (ask>=0.80 or model_p>=0.80)"]
    if segment == "prot_yes_model_bands":
        return (prot & (side == "YES")) | ((side == "YES") & (mp >= 0.80)), ["NBA *PROT YES plus floor YES, split by model_p at 0.95"]
    # bands
    return ((ask >= 0.80) & (ask <= 1.0)) | ((mp >= 0.80) & (mp <= 1.0)), ["bands = ask or model_p in [0.80,1]"]

# ---------------------------------------------------------------------------
# Track A calibrators (fit on history only)
# ---------------------------------------------------------------------------
from sklearn.linear_model import LogisticRegression

def _lr_fit(X, y):
    y = np.asarray(y, int)
    if len(y) < 50 or len(np.unique(y)) < 2:
        return None
    lr = LogisticRegression(C=1e4, max_iter=1000)
    lr.fit(X, y)
    return lr

def pw_features(p):
    x = logit(p)
    cols = [x] + [np.maximum(x - logit(k), 0.0) for k in KNOTS]
    return np.column_stack(cols)

def fit_piecewise(p, y):
    ok = np.isfinite(p)
    lr = _lr_fit(pw_features(np.asarray(p)[ok]), np.asarray(y)[ok])
    return lr

def ispline_basis(x, knots, degree=3):
    """I-spline basis (integrals of M-splines) on x with boundary knots repeated. Monotone basis >= 0."""
    from scipy.interpolate import BSpline
    x = np.asarray(x, float)
    lo, hi = knots[0], knots[-1]
    t = np.concatenate([[lo] * degree, knots, [hi] * degree])
    # M-spline of order degree = normalized B-spline of degree degree-1
    k = degree - 1
    n_basis = len(t) - k - 1
    xs = np.linspace(lo, hi, 2001)
    B = np.zeros((len(xs), n_basis))
    for j in range(n_basis):
        c = np.zeros(n_basis); c[j] = 1.0
        B[:, j] = BSpline(t, c, k, extrapolate=False)(xs)
    B = np.nan_to_num(B)
    widths = t[k + 1:k + 1 + n_basis] - t[:n_basis]
    M = B * (k + 1) / np.where(widths > 0, widths, 1.0)
    dx = xs[1] - xs[0]
    integ = np.cumsum((M[1:] + M[:-1]) / 2 * dx, axis=0)
    integ = np.vstack([np.zeros(n_basis), integ])
    total = integ[-1]
    I = integ / np.where(total > 0, total, 1.0)
    xc = np.clip(x, lo, hi)
    out = np.column_stack([np.interp(xc, xs, I[:, j]) for j in range(n_basis)])
    return out

def fit_ispline(p, y, n_knots=4):
    ok = np.isfinite(p)
    p, y = np.asarray(p, float)[ok], np.asarray(y, int)[ok]
    if len(p) < 100 or len(np.unique(y)) < 2:
        return None
    x = logit(p)
    lo, hi = np.percentile(x, 0.5), np.percentile(x, 99.5)
    if hi - lo < 1e-3:
        return None
    inner = [logit(k) for k in KNOTS if lo < logit(k) < hi][:max(n_knots - 2, 1)]
    knots = np.array([lo] + inner + [hi])
    X = ispline_basis(x, knots)
    # monotone: nonnegative slopes via SLSQP on logistic loss
    from scipy.optimize import minimize
    nb = X.shape[1]
    def nll(w):
        z = w[0] + X @ w[1:]
        return float(np.sum(np.logaddexp(0, z) - y * z)) + 1e-4 * float(np.sum(w[1:] ** 2))
    w0 = np.zeros(nb + 1); w0[0] = logit(np.clip(y.mean(), 0.01, 0.99))
    res = minimize(nll, w0, method="L-BFGS-B", bounds=[(None, None)] + [(0, None)] * nb)
    return {"w": res.x, "knots": knots}

def apply_ispline(m, p):
    x = logit(p)
    X = ispline_basis(x, m["knots"])
    return sigmoid(m["w"][0] + X @ m["w"][1:])

def fit_band(p, y):
    """Band-specific intercept/slope logistic on the base probability."""
    models = {}
    p = np.asarray(p, float); y = np.asarray(y, int)
    for lo, hi in BANDS:
        m = np.isfinite(p) & (p >= lo) & (p < hi)
        lr = _lr_fit(logit(p[m]).reshape(-1, 1), y[m]) if m.sum() >= 50 else None
        models[(lo, hi)] = lr
    return models

def apply_band(models, p):
    p = np.asarray(p, float)
    out = p.copy()
    for (lo, hi), lr in models.items():
        m = np.isfinite(p) & (p >= lo) & (p < hi)
        if lr is not None and m.any():
            out[m] = lr.predict_proba(logit(p[m]).reshape(-1, 1))[:, 1]
    return out

def fit_alpha(model_p, ask, y):
    best, ba = None, 1.0
    for a in np.linspace(0, 1, 21):
        q = a * model_p + (1 - a) * ask
        b = float(np.mean((q - y) ** 2))
        if best is None or b < best:
            best, ba = b, float(a)
    return ba

def logloss_rows(y, p):
    p = clip(p)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def reliability(y, p):
    out = []
    p = np.asarray(p, float); y = np.asarray(y, float)
    for lo, hi in [(0.0, 0.80)] + BANDS:
        m = np.isfinite(p) & (p >= lo) & (p < hi)
        if m.sum():
            out.append({"band": f"[{lo:.2f},{hi:.2f})", "n": int(m.sum()), "mean_pred": float(p[m].mean()),
                        "hit": float(y[m].mean()), "gap_hit_minus_pred": float(y[m].mean() - p[m].mean())})
    return out

def score_improvement(fwd, p_new, p_ref, name, ref_name, base_name, extra=None):
    y = fwd["hit"].to_numpy(float)
    p_new = np.asarray(p_new, float); p_ref = np.asarray(p_ref, float)
    ok = np.isfinite(p_new) & np.isfinite(p_ref) & np.isfinite(y)
    row = {"candidate": name, "reference": ref_name, "base": base_name, "metric": "brier_improvement_vs_reference",
           "n_forward_rows": int(ok.sum())}
    if extra:
        row.update(extra)
    if ok.sum() == 0:
        row["effect"] = None
        return row
    d = (p_ref[ok] - y[ok]) ** 2 - (p_new[ok] - y[ok]) ** 2
    st = both_t(d, fwd["gid"].to_numpy()[ok], fwd["date"].to_numpy()[ok])
    dl = logloss_rows(y[ok], p_ref[ok]) - logloss_rows(y[ok], p_new[ok])
    stl = both_t(dl, fwd["gid"].to_numpy()[ok], fwd["date"].to_numpy()[ok])
    row.update({"effect": st["mean"], "t_game": st["t_game"], "t_date": st["t_date"], "p": st["p"],
                "n_games": st["n_games"], "n_dates": st["n_dates"],
                "brier_new": float(np.mean((p_new[ok] - y[ok]) ** 2)), "brier_ref": float(np.mean((p_ref[ok] - y[ok]) ** 2)),
                "logloss_improvement": stl["mean"], "logloss_t_game": stl["t_game"], "logloss_t_date": stl["t_date"],
                "zero_variance": st["zero_variance"],
                "numerical_artifact": bool(st["mean"] is not None and abs(st["mean"]) < 1e-6),
                "reliability_new": reliability(y[ok], p_new[ok])})
    return row

def run_track_a(shard):
    plan = {0: ("NBA", "prot_floor_yes"), 1: ("NBA", "no_ceilings"), 2: ("NBA", "bands"),
            3: ("NFL", "prot_floor_yes"), 4: ("NFL", "no_ceilings"), 5: ("NHL", "prot_floor_yes"),
            6: ("NHL", "no_ceilings"), 7: ("NCAAB", "bands"), 8: ("NCAAB", "no_ceilings"),
            9: ("NCAAF", "prot_floor_yes"), 10: ("MLB", "bands"), 11: ("NBA", "prot_yes_model_bands"),
            12: ("POOLED", "bands"), 13: ("HAIRCUT", "haircut")}
    sport, segment = plan[shard]
    shadow = sport == "NCAAB"
    result = {"shard": shard, "track": "A_piecewise_calibration", "sport": sport, "segment": segment,
              "shadow_only": shadow, "candidates": [], "caveats": [], "knots_fixed": KNOTS}
    if sport == "HAIRCUT":
        return run_haircuts(shard, result)
    if sport == "POOLED":
        parts = []
        for s in ("NBA", "NFL", "NHL", "NCAAB"):
            d, n = sport_frame(s, include_prot_yes=False)
            result["caveats"] += [f"{s}: {x}" for x in n]
            parts.append(d)
        df = pd.concat(parts, ignore_index=True)
        m, n = segment_mask(df, "POOL", "bands")
        df = df[np.asarray(m, bool)].copy()
    else:
        df, n = sport_frame(sport)
        result["caveats"] += n
        m, n = segment_mask(df, sport, segment)
        result["caveats"] += n
        df = df[np.asarray(m, bool)].copy()
    if len(df) == 0:
        result["status"] = "no_data"
        return result
    hist = df[df["split"] == "hist"]
    fwd = df[df["split"].isin(["forward", "latest_holdout"])]
    result["holdout_label"] = "latest_holdout_not_2026_27" if sport == "MLB" else ("within_2026_oof_split" if sport == "NCAAF" else "forward_2026_27")
    ov = len(set(hist["gid"].astype(str)) & set(fwd["gid"].astype(str)))
    result.update({"n_segment": int(len(df)), "n_hist": int(len(hist)), "n_forward": int(len(fwd)),
                   "gid_overlap_train_forward": int(ov),
                   "forward_sources": fwd["source"].value_counts().to_dict(),
                   "forward_price_sources": fwd["price_source"].astype(str).value_counts().to_dict(),
                   "hist_price_sources": hist["price_source"].astype(str).value_counts().to_dict(),
                   "forward_date_range": [str(fwd["date"].min()), str(fwd["date"].max())] if len(fwd) else None})
    min_hist = 50 if sport == "NCAAB" else 100
    if len(hist) < min_hist or len(fwd) == 0:
        result["status"] = "insufficient"
        result["caveats"].append("insufficient hist or forward rows")
        return result
    cands = []
    nan_counts = {}
    for base in ("model_p", "ask"):
        hb = safe_num(hist[base]).to_numpy(float)
        nan_counts[f"hist_nan_{base}"] = int((~np.isfinite(hb)).sum())
        nan_counts[f"forward_nan_{base}"] = int((~np.isfinite(safe_num(fwd[base]).to_numpy(float))).sum())
        h = hist[np.isfinite(hb)]
        if len(h) < min_hist:
            continue
        p_tr = safe_num(h[base]).to_numpy(float); y_tr = h["hit"].to_numpy(float)
        fb = fwd.copy()
        pf = safe_num(fb[base]).to_numpy(float)
        models = {}
        try:
            models["piecewise_logit_knots"] = ("pw", fit_piecewise(p_tr, y_tr))
        except Exception as e:
            result["caveats"].append(f"piecewise fit failed {base}: {e}")
        try:
            models["band_specific_logistic"] = ("band", fit_band(p_tr, y_tr))
        except Exception as e:
            result["caveats"].append(f"band fit failed {base}: {e}")
        for nk in (3, 4, 5):
            try:
                models[f"monotone_ispline_{nk}k"] = ("iso", fit_ispline(p_tr, y_tr, nk))
            except Exception as e:
                result["caveats"].append(f"ispline {nk} fit failed {base}: {e}")
        try:
            lr = _lr_fit(logit(p_tr).reshape(-1, 1), y_tr)
            models["global_platt"] = ("platt", lr)
        except Exception as e:
            result["caveats"].append(f"platt failed {base}: {e}")
        preds = {}
        for nm, (kind, mdl) in models.items():
            if mdl is None:
                continue
            okf = np.isfinite(pf)
            out = np.full(len(pf), np.nan)
            if kind == "pw":
                out[okf] = mdl.predict_proba(pw_features(pf[okf]))[:, 1]
            elif kind == "band":
                out[okf] = apply_band(mdl, pf[okf])
            elif kind == "iso":
                out[okf] = apply_ispline(mdl, pf[okf])
            elif kind == "platt":
                out[okf] = mdl.predict_proba(logit(pf[okf]).reshape(-1, 1))[:, 1]
            preds[nm] = out
        # uniform alpha shrinkage baseline (AFL-2 style) toward ask, only when base is model_p
        if base == "model_p":
            ah = safe_num(h["ask"]).to_numpy(float)
            okh = np.isfinite(ah)
            if okh.sum() >= 100:
                alpha = fit_alpha(p_tr[okh], ah[okh], y_tr[okh])
                af = safe_num(fb["ask"]).to_numpy(float)
                q = alpha * pf + (1 - alpha) * af
                q = np.where(np.isfinite(af), q, pf)
                preds[f"uniform_alpha_shrink_{alpha:.2f}"] = q
        refs = {"raw_" + base: pf}
        other = "ask" if base == "model_p" else "model_p"
        po = safe_num(fb[other]).to_numpy(float)
        if np.isfinite(po).any():
            refs["raw_" + other] = po
        for nm, pn in preds.items():
            for rn, pr in refs.items():
                if nm == rn:
                    continue
                row = score_improvement(fb, pn, pr, f"{sport}|{segment}|{nm}_on_{base}_vs_{rn}", rn, base)
                row.update({"sport": sport, "segment": segment, "shadow_only": shadow, "track": "A",
                            "not_promotable_reason": ("shadow" if shadow else ("no priced 2026-27 forward" if sport in ("MLB", "NCAAF") else None))})
                cands.append(row)
        if segment == "prot_yes_model_bands" and base == "model_p":
            for lo, hi, lab in [(0.0, 0.95, "model_lt_0.95"), (0.95, 1.01, "model_ge_0.95")]:
                mm = np.isfinite(pf) & (pf >= lo) & (pf < hi)
                sub = fb[mm]
                if len(sub):
                    st = both_t(sub["hit"].to_numpy(float) - pf[mm], sub["gid"], sub["date"])
                    result.setdefault("model_band_split", []).append({"band": lab, "n": int(mm.sum()), "hit": float(sub["hit"].mean()),
                        "mean_model": float(pf[mm].mean()), "hit_minus_model": st["mean"], "t_game": st["t_game"], "t_date": st["t_date"],
                        "n_games": st["n_games"], "n_dates": st["n_dates"]})
                    sa = safe_num(sub["ask"]).to_numpy(float)
                    oka = np.isfinite(sa)
                    if oka.any():
                        sta = both_t(sub["hit"].to_numpy(float)[oka] - sa[oka], sub["gid"].to_numpy()[oka], sub["date"].to_numpy()[oka])
                        result["model_band_split"][-1].update({"mean_ask": float(sa[oka].mean()), "hit_minus_ask": sta["mean"], "ask_t_game": sta["t_game"]})
    # pocket diagnostic: ask 0.90-0.95 hit vs ask
    fa = safe_num(fwd["ask"]).to_numpy(float)
    pk = np.isfinite(fa) & (fa >= 0.90) & (fa < 0.95)
    if pk.sum():
        st = both_t(fwd["hit"].to_numpy(float)[pk] - fa[pk], fwd["gid"].to_numpy()[pk], fwd["date"].to_numpy()[pk])
        result["forward_ask_pocket_090_095"] = {"n": int(pk.sum()), "hit": float(fwd["hit"].to_numpy(float)[pk].mean()),
            "mean_ask": float(fa[pk].mean()), "hit_minus_ask": st["mean"], "t_game": st["t_game"], "t_date": st["t_date"],
            "n_games": st["n_games"], "n_dates": st["n_dates"]}
    result["nan_counts"] = nan_counts
    result["candidates"] = cands
    result["status"] = "ok"
    return result

def run_haircuts(shard, result):
    """Shard 013: band-specific ask haircuts and ask caps, all non-shadow sports."""
    cands = []
    diags = {}
    for sport in ("NBA", "NFL", "NHL"):
        df, n = sport_frame(sport, include_prot_yes=True)
        result["caveats"] += [f"{sport}: {x}" for x in n]
        fwd_all = df[df["split"] == "forward"]
        hist_all = df[df["split"] == "hist"]
        ov = len(set(hist_all["gid"].astype(str)) & set(fwd_all["gid"].astype(str)))
        diags[sport] = {"gid_overlap_train_forward": ov, "n_forward": int(len(fwd_all))}
        for segment in ("prot_floor_yes", "no_ceilings"):
            m, _ = segment_mask(df, sport, segment)
            fwd = df[np.asarray(m, bool) & (df["split"] == "forward")].copy()
            fa = safe_num(fwd["ask"]).to_numpy(float)
            fm = safe_num(fwd["model_p"]).to_numpy(float)
            y = fwd["hit"].to_numpy(float)
            if len(fwd) == 0:
                continue
            pk = np.isfinite(fa) & (fa >= 0.90) & (fa < 0.95)
            if pk.sum():
                st = both_t(y[pk] - fa[pk], fwd["gid"].to_numpy()[pk], fwd["date"].to_numpy()[pk])
                diags[f"{sport}|{segment}|ask_090_095"] = {"n": int(pk.sum()), "hit": float(y[pk].mean()), "mean_ask": float(fa[pk].mean()),
                    "hit_minus_ask": st["mean"], "t_game": st["t_game"], "t_date": st["t_date"], "n_games": st["n_games"], "n_dates": st["n_dates"]}
            # haircut on ask inside pocket: shade stated prob (ask) down by h; scored as Brier improvement vs raw ask on pocket rows
            for h in (0.01, 0.02, 0.03, 0.04, 0.05):
                if pk.sum() == 0:
                    break
                sub = fwd[pk]
                pn = np.clip(fa[pk] - h, EPS, 1 - EPS)
                row = score_improvement(sub, pn, fa[pk], f"{sport}|{segment}|ask_haircut_{h:.2f}_in_ask_090_095", "raw_ask", "ask")
                row.update({"sport": sport, "segment": segment, "shadow_only": False, "track": "A", "rule": "haircut"})
                cands.append(row)
            # upward shade for NBA floor YES model_p >= 0.95
            if sport == "NBA" and segment == "prot_floor_yes":
                up = np.isfinite(fm) & (fm >= 0.95)
                if up.sum():
                    st = both_t(y[up] - fm[up], fwd["gid"].to_numpy()[up], fwd["date"].to_numpy()[up])
                    diags["NBA|floor_yes|model_ge_095"] = {"n": int(up.sum()), "hit": float(y[up].mean()), "mean_model": float(fm[up].mean()),
                        "hit_minus_model": st["mean"], "t_game": st["t_game"], "t_date": st["t_date"], "n_games": st["n_games"], "n_dates": st["n_dates"]}
                    for h in (0.01, 0.02, 0.03):
                        sub = fwd[up]
                        pn = np.clip(fm[up] + h, EPS, 1 - EPS)
                        row = score_improvement(sub, pn, fm[up], f"NBA|prot_floor_yes|model_upshade_{h:.2f}_model_ge_095", "raw_model_p", "model_p")
                        row.update({"sport": sport, "segment": segment, "shadow_only": False, "track": "A", "rule": "upshade"})
                        cands.append(row)
            # ask cap: drop legs with ask in [0.90,0.95) from the segment; value = ROI/edge improvement of kept vs all, per leg
            if pk.sum() and segment == "prot_floor_yes":
                ok = np.isfinite(fa)
                pnl = y - fa  # gross hit minus ask per leg (before fees)
                kept = ok & ~pk
                if kept.sum() and ok.sum():
                    # per-leg contribution difference is not paired; report kept edge and dropped edge
                    stk = both_t(pnl[kept], fwd["gid"].to_numpy()[kept], fwd["date"].to_numpy()[kept])
                    sta = both_t(pnl[ok], fwd["gid"].to_numpy()[ok], fwd["date"].to_numpy()[ok])
                    std_ = both_t(-pnl[pk], fwd["gid"].to_numpy()[pk], fwd["date"].to_numpy()[pk])
                    cands.append({"candidate": f"{sport}|{segment}|ask_cap_drop_ask_090_095", "sport": sport, "segment": segment,
                        "track": "A", "rule": "ask_cap", "shadow_only": False, "metric": "ask_minus_hit_on_dropped_legs",
                        "effect": std_["mean"], "t_game": std_["t_game"], "t_date": std_["t_date"], "p": std_["p"],
                        "n_forward_rows": std_["n"], "n_games": std_["n_games"], "n_dates": std_["n_dates"],
                        "kept_hit_minus_ask": stk["mean"], "kept_n": stk["n"], "kept_t_game": stk["t_game"],
                        "all_hit_minus_ask": sta["mean"], "all_n": sta["n"], "zero_variance": std_["zero_variance"],
                        "numerical_artifact": False})
    result["diagnostics"] = diags
    result["candidates"] = cands
    result["status"] = "ok"
    return result

# ---------------------------------------------------------------------------
# Track B: priced tail-total NO boosters
# ---------------------------------------------------------------------------
TEAM_MAP = {
 "NBA": {'Atlanta Hawks': 'ATL', 'Boston Celtics': 'BOS', 'Brooklyn Nets': 'BKN', 'Charlotte Hornets': 'CHA', 'Chicago Bulls': 'CHI',
   'Cleveland Cavaliers': 'CLE', 'Dallas Mavericks': 'DAL', 'Denver Nuggets': 'DEN', 'Detroit Pistons': 'DET', 'Golden State Warriors': 'GS',
   'Houston Rockets': 'HOU', 'Indiana Pacers': 'IND', 'Los Angeles Clippers': 'LAC', 'Los Angeles Lakers': 'LAL', 'Memphis Grizzlies': 'MEM',
   'Miami Heat': 'MIA', 'Milwaukee Bucks': 'MIL', 'Minnesota Timberwolves': 'MIN', 'New Orleans Pelicans': 'NO', 'New York Knicks': 'NY',
   'Oklahoma City Thunder': 'OKC', 'Orlando Magic': 'ORL', 'Philadelphia 76ers': 'PHI', 'Phoenix Suns': 'PHX', 'Portland Trail Blazers': 'POR',
   'Sacramento Kings': 'SAC', 'San Antonio Spurs': 'SA', 'Toronto Raptors': 'TOR', 'Utah Jazz': 'UTAH', 'Washington Wizards': 'WSH'},
 "NHL": {'Anaheim Ducks': 'ANA', 'Arizona Coyotes': 'ARI', 'Boston Bruins': 'BOS', 'Buffalo Sabres': 'BUF', 'Carolina Hurricanes': 'CAR',
   'Columbus Blue Jackets': 'CBJ', 'Calgary Flames': 'CGY', 'Chicago Blackhawks': 'CHI', 'Colorado Avalanche': 'COL', 'Dallas Stars': 'DAL',
   'Detroit Red Wings': 'DET', 'Edmonton Oilers': 'EDM', 'Florida Panthers': 'FLA', 'Los Angeles Kings': 'LAK', 'Minnesota Wild': 'MIN',
   'Montréal Canadiens': 'MTL', 'Montreal Canadiens': 'MTL', 'New Jersey Devils': 'NJD', 'Nashville Predators': 'NSH', 'New York Islanders': 'NYI',
   'New York Rangers': 'NYR', 'Ottawa Senators': 'OTT', 'Philadelphia Flyers': 'PHI', 'Pittsburgh Penguins': 'PIT', 'Seattle Kraken': 'SEA',
   'San Jose Sharks': 'SJS', 'St Louis Blues': 'STL', 'St. Louis Blues': 'STL', 'Tampa Bay Lightning': 'TBL', 'Toronto Maple Leafs': 'TOR',
   'Utah Hockey Club': 'UTA', 'Utah Mammoth': 'UTA', 'Vancouver Canucks': 'VAN', 'Vegas Golden Knights': 'VGK', 'Winnipeg Jets': 'WPG',
   'Washington Capitals': 'WSH'},
 "NFL": {'Arizona Cardinals': 'ARI', 'Atlanta Falcons': 'ATL', 'Baltimore Ravens': 'BAL', 'Buffalo Bills': 'BUF', 'Carolina Panthers': 'CAR',
   'Chicago Bears': 'CHI', 'Cincinnati Bengals': 'CIN', 'Cleveland Browns': 'CLE', 'Dallas Cowboys': 'DAL', 'Denver Broncos': 'DEN',
   'Detroit Lions': 'DET', 'Green Bay Packers': 'GB', 'Houston Texans': 'HOU', 'Indianapolis Colts': 'IND', 'Jacksonville Jaguars': 'JAX',
   'Kansas City Chiefs': 'KC', 'Las Vegas Raiders': 'LV', 'Los Angeles Chargers': 'LAC', 'Los Angeles Rams': 'LA', 'Miami Dolphins': 'MIA',
   'Minnesota Vikings': 'MIN', 'New England Patriots': 'NE', 'New Orleans Saints': 'NO', 'New York Giants': 'NYG', 'New York Jets': 'NYJ',
   'Philadelphia Eagles': 'PHI', 'Pittsburgh Steelers': 'PIT', 'Seattle Seahawks': 'SEA', 'San Francisco 49ers': 'SF', 'Tampa Bay Buccaneers': 'TB',
   'Tennessee Titans': 'TEN', 'Washington Commanders': 'WAS'},
}

def amer_to_prob(o):
    o = np.asarray(o, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(o < 0, -o / (-o + 100.0), 100.0 / (o + 100.0))

def load_alt_odds(sport):
    s = sport.lower()
    compact = find_file(f"alts_{s}.parquet")
    if compact is not None:
        df = pd.read_parquet(compact)
    else:
        dirs = [p for p in IN.rglob(f"sport={s}") if p.is_dir()]
        files = []
        for d in dirs:
            files += sorted(d.rglob("*.parquet"))
        if not files:
            return pd.DataFrame()
        cols = ["kind", "commence_time", "event_id", "home_team", "away_team", "bookmaker", "market", "outcome", "point", "price"]
        tabs = []
        for f in files:
            try:
                t = pd.read_parquet(f, columns=cols)
            except Exception:
                t = pd.read_parquet(f)
                t = t[[c for c in cols if c in t.columns]]
            t = t[t["market"].astype(str) == "alternate_totals"]
            if len(t):
                tabs.append(t)
        df = pd.concat(tabs, ignore_index=True, sort=False) if tabs else pd.DataFrame(columns=cols)
    df = df[df["market"].astype(str) == "alternate_totals"].copy()
    df = df[df["outcome"].isin(["Over", "Under"])]
    df["point"] = safe_num(df["point"])
    df["price"] = safe_num(df["price"])
    df = df[df["point"].notna() & df["price"].notna()]
    ct = pd.to_datetime(df["commence_time"], utc=True, errors="coerce")
    df["et_date"] = ct.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df = df[~in_final_holdout(df["et_date"])]
    # keep close kinds only (close_alts historical, close for Dec 16+)
    if "kind" in df.columns:
        df = df[df["kind"].astype(str).isin(["close_alts", "close"])]
    return df

def price_table(odds):
    """Per event x point: consensus (median across books) implied Under/Over prob, de-vigged, best (lowest) Under implied."""
    o = odds.copy()
    o["imp"] = amer_to_prob(o["price"])
    piv = o.pivot_table(index=["event_id", "bookmaker", "point"], columns="outcome", values="imp", aggfunc="median").reset_index()
    for c in ("Over", "Under"):
        if c not in piv.columns:
            piv[c] = np.nan
    piv["under_dv"] = piv["Under"] / (piv["Under"] + piv["Over"])
    piv["over_dv"] = piv["Over"] / (piv["Under"] + piv["Over"])
    meta = o.groupby("event_id").agg(et_date=("et_date", "first"), home_team=("home_team", "first"), away_team=("away_team", "first"),
                                    kind=("kind", "first")).reset_index()
    g = piv.groupby(["event_id", "point"]).agg(under_imp=("Under", "median"), over_imp=("Over", "median"),
        under_dv=("under_dv", "median"), over_dv=("over_dv", "median"), under_best=("Under", "min"),
        over_best=("Over", "min"), n_books=("bookmaker", "nunique")).reset_index()
    g = g.merge(meta, on="event_id", how="left")
    # derived closing main total: point where median over implied closest to 0.5 (two-sided quotes only)
    two = g[g["over_dv"].notna()].copy()
    two["dist"] = (two["over_dv"] - 0.5).abs()
    main = two.sort_values(["event_id", "dist", "point"]).groupby("event_id").head(1)[["event_id", "point"]].rename(columns={"point": "close_total_derived"})
    g = g.merge(main, on="event_id", how="left")
    return g

def nhl_outcomes():
    parts = []
    for nm in ("feat.jsonl", "g_2026.jsonl"):
        p = find_file(nm)
        if p is not None:
            d = read_jsonl(p)
            parts.append(d)
    if not parts:
        return pd.DataFrame()
    df = pd.concat(parts, ignore_index=True, sort=False)
    df["gid"] = df["gid"].astype(str)
    df = df.drop_duplicates("gid", keep="last")
    df["date"] = df["d"].astype(str).str[:10]
    df["tot"] = safe_num(df["tot"])
    df = df[~in_final_holdout(df["date"])]
    df["season"] = df["date"].map(lambda d: season_from_date(d, "NHL"))
    return df

def nhl_features(games):
    """Attach pregame goalie/rest features; same-game pull/EN outcomes converted to PRIOR-game team rates (no leakage)."""
    notes = []
    g = games.copy()
    tw = find_file("nhl_twin.jsonl")
    if tw is not None:
        t = read_jsonl(tw)
        t["gid"] = safe_num(t["gid"]).astype("Int64").astype(str)
        cols = [c for c in ["rh", "ra", "gq", "sc10"] if c in t.columns]
        t = t[["gid"] + cols].drop_duplicates("gid")
        t = t.rename(columns={c: c + "_twin" for c in cols if c in g.columns})
        g = g.merge(t, on="gid", how="left")
    fs = find_file("fs_nhl_dataset.parquet")
    if fs is not None:
        cols = ["gid", "team", "home", "date", "backup", "goalie_b2b", "g_workload", "pull_secs", "en_ga", "en_gf",
                "opp_backup", "miss_toi_F", "miss_toi_D", "close_tot"]
        f = pd.read_parquet(fs)
        cols = [c for c in cols if c in f.columns]
        f = f[cols].copy()
        f["gid"] = f["gid"].astype(str)
        # prior-game pull tendency per team (strictly earlier games)
        tg = f.groupby(["gid", "team"]).agg(date=("date", "first"), pull_secs=("pull_secs", "max"), en_ga=("en_ga", "max"),
                                          backup=("backup", "max"), goalie_b2b=("goalie_b2b", "max"), g_workload=("g_workload", "max"),
                                          close_tot=("close_tot", "max")).reset_index()
        tg["date"] = tg["date"].astype(str).str[:10]
        tg = tg.sort_values(["team", "date"])
        tg["prior_pull_rate10"] = tg.groupby("team")["pull_secs"].transform(lambda s: (s > 0).astype(float).shift(1).rolling(10, min_periods=3).mean())
        tg["prior_en_ga_rate10"] = tg.groupby("team")["en_ga"].transform(lambda s: (s > 0).astype(float).shift(1).rolling(10, min_periods=3).mean())
        game = tg.groupby("gid").agg(backup_any=("backup", "max"), goalie_b2b_any=("goalie_b2b", "max"), g_workload_max=("g_workload", "max"),
                                   fs_close_tot=("close_tot", "max"), prior_pull_rate10=("prior_pull_rate10", "mean"),
                                   prior_en_ga_rate10=("prior_en_ga_rate10", "mean")).reset_index()
        g = g.merge(game, on="gid", how="left")
        notes.append("same-game pull_secs/en_ga excluded as features; replaced by strictly-prior 10-game team pull / empty-net-against rates")
    return g, notes

def nba_outcomes():
    notes = []
    rows = []
    bp = find_file("box_pg.parquet")
    if bp is not None:
        b = pd.read_parquet(bp, columns=["gid", "date_et", "season_label", "team", "opp", "pts"])
        t = b.groupby(["gid", "team"]).agg(pts=("pts", "sum"), date=("date_et", "first"), opp=("opp", "first"), season=("season_label", "first")).reset_index()
        tot = b.groupby("gid")["pts"].sum().rename("tot")
        t = t.merge(tot, on="gid")
        # home/away unknown in box_pg: store both teams; join on unordered pair
        gg = t.groupby("gid").agg(date=("date", "first"), season=("season", "first"), tot=("tot", "first"),
                                 teams=("team", lambda s: tuple(sorted(s.astype(str))))).reset_index()
        gg["gid"] = gg["gid"].astype(str)
        gg["date"] = gg["date"].astype(str).str[:10]
        rows.append(gg)
        notes.append("NBA final totals reconstructed as sum of player points in fbq828_work/box_pg.parquet (safe research export); verified equal to CLA-085 nba_feat total on overlap")
    if not rows:
        return pd.DataFrame(), notes
    df = pd.concat(rows, ignore_index=True)
    df = df[~in_final_holdout(df["date"])]
    nf = find_file("nba_feat.jsonl")
    if nf is not None:
        n = read_jsonl(nf)
        n["gid"] = n["id"].astype(str)
        keep = n[["gid", "ou", "sp", "H", "A"]].copy()
        keep["pace_home"] = keep["H"].map(lambda x: x.get("pace") if isinstance(x, dict) else None)
        keep["pace_away"] = keep["A"].map(lambda x: x.get("pace") if isinstance(x, dict) else None)
        keep["pace"] = (safe_num(keep["pace_home"]) + safe_num(keep["pace_away"])) / 2
        df = df.merge(keep[["gid", "ou", "sp", "pace"]], on="gid", how="left")
    bt = find_file("box_team.parquet")
    if bt is not None:
        t = pd.read_parquet(bt)
        t["gid"] = t["gid"].astype(str)
        if "team_pace_prior10" in t.columns:
            tp = t.groupby("gid")["team_pace_prior10"].mean().rename("team_pace_prior10").reset_index()
            df = df.merge(tp, on="gid", how="left")
    return df, notes

def nfl_outcomes():
    p = find_file("nfl_feat.jsonl")
    if p is None:
        return pd.DataFrame()
    df = read_jsonl(p)
    df["gid"] = df["g"].astype(str)
    df["date"] = df["d"].astype(str).str[:10]
    df["tot"] = safe_num(df["hs"]) + safe_num(df["as"])
    df = df[df["s"] >= 2024]
    df = df[~in_final_holdout(df["date"])]
    df["season"] = df["date"].map(lambda d: season_from_date(d, "NFL"))
    return df

def join_prices_outcomes(prices, sport, outcomes):
    """Join event price rows to outcomes on (ET date, teams); retry ET date - 1 day."""
    cov = {"sport": sport}
    tm = TEAM_MAP.get(sport, {})
    ev = prices[["event_id", "et_date", "home_team", "away_team"]].drop_duplicates("event_id").copy()
    cov["n_events_priced"] = int(len(ev))
    if sport == "NCAAB" or len(outcomes) == 0:
        cov["n_joined"] = 0
        cov["note"] = "no safe NCAAB outcome export with team names staged; priced-but-unsettled" if sport == "NCAAB" else "no outcomes"
        return pd.DataFrame(), cov, []
    unmapped = sorted(set([x for x in pd.concat([ev["home_team"], ev["away_team"]]).unique() if x not in tm]))
    ev["h"] = ev["home_team"].map(tm)
    ev["a"] = ev["away_team"].map(tm)
    o = outcomes.copy()
    if sport == "NBA":
        o["pair"] = o["teams"].map(lambda t: tuple(sorted(t)))
        ev["pair"] = [tuple(sorted([h, a])) if isinstance(h, str) and isinstance(a, str) else None for h, a in zip(ev["h"], ev["a"])]
        keys = ["pair"]
    else:
        keys = ["h", "a"]
    o["date"] = o["date"].astype(str).str[:10]
    o = o.drop_duplicates(["date"] + keys)
    m1 = ev.merge(o, left_on=["et_date"] + keys, right_on=["date"] + keys, how="left")
    miss = m1["gid"].isna()
    cov["matched_same_date"] = int((~miss).sum())
    if miss.any():
        ev2 = m1.loc[miss, ["event_id", "et_date"] + keys].copy()
        ev2["dm1"] = (pd.to_datetime(ev2["et_date"]) - pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d")
        mm = ev2.merge(o, left_on=["dm1"] + keys, right_on=["date"] + keys, how="left")
        fill = mm.set_index("event_id")
        for c in o.columns:
            if c in fill.columns and c not in ("date",):
                m1.loc[miss, c] = m1.loc[miss, "event_id"].map(fill[c]) if c != "gid" else m1.loc[miss, "event_id"].map(fill[c])
        m1.loc[miss, "date"] = m1.loc[miss, "event_id"].map(fill["date"])
    cov["matched_total"] = int(m1["gid"].notna().sum())
    cov["matched_prev_date"] = cov["matched_total"] - cov["matched_same_date"]
    cov["unmatched"] = cov["n_events_priced"] - cov["matched_total"]
    cov["unmapped_team_names"] = unmapped
    joined = prices.merge(m1.drop(columns=["et_date", "home_team", "away_team"]), on="event_id", how="inner")
    joined = joined[joined["gid"].notna()].copy()
    joined["date"] = joined["date"].astype(str).str[:10]
    return joined, cov, unmapped

def build_priced(sport):
    odds = load_alt_odds(sport)
    if len(odds) == 0:
        return pd.DataFrame(), {"sport": sport, "note": "no alt odds"}, [], []
    prices = price_table(odds)
    notes = []
    if sport == "NHL":
        outc = nhl_outcomes()
        outc, n = nhl_features(outc); notes += n
    elif sport == "NBA":
        outc, n = nba_outcomes(); notes += n
    elif sport == "NFL":
        outc = nfl_outcomes()
    else:
        outc = pd.DataFrame()
    joined, cov, unmapped = join_prices_outcomes(prices, sport, outc)
    if len(joined):
        joined["season"] = joined["season"].astype(str) if "season" in joined.columns else joined["date"].map(lambda d: season_from_date(d, sport))
        joined["split"] = np.where(joined["season"] == "2026-27", "forward", "hist")
        cov["joined_events_by_season"] = joined.drop_duplicates("event_id")["season"].value_counts().to_dict()
        cov["priced_events_by_season"] = prices.drop_duplicates("event_id")["et_date"].map(lambda d: season_from_date(d, sport)).value_counts().to_dict()
    return joined, cov, unmapped, notes

def leg_eval(legs, label, sport, price_side="under", extra=None):
    """legs: one row per game with tot, point, under_imp/over_imp etc. NO Over L wins when tot <= L; NO Under L wins when tot > L."""
    row = {"candidate": label, "sport": sport, "track": "B", "price_label": BOOK_LABEL, "shadow_only": sport == "NCAAB"}
    if extra:
        row.update(extra)
    if len(legs) == 0:
        row.update({"n_forward_rows": 0, "effect": None})
        return row
    tot = safe_num(legs["tot"]).to_numpy(float)
    L = safe_num(legs["point"]).to_numpy(float)
    if price_side == "under":
        hit = (tot <= L).astype(float)
        imp = safe_num(legs["under_imp"]).to_numpy(float)
        dv = safe_num(legs["under_dv"]).to_numpy(float)
        best = safe_num(legs["under_best"]).to_numpy(float)
    else:
        hit = (tot > L).astype(float)
        imp = safe_num(legs["over_imp"]).to_numpy(float)
        dv = safe_num(legs["over_dv"]).to_numpy(float)
        best = safe_num(legs["over_best"]).to_numpy(float)
    ok = np.isfinite(tot) & np.isfinite(imp) & (imp > 0) & (imp < 1)
    legs = legs[ok]; hit = hit[ok]; imp = imp[ok]; dv = dv[ok]; best = best[ok]
    if len(legs) == 0:
        row.update({"n_forward_rows": 0, "effect": None})
        return row
    diff = hit - imp
    st = both_t(diff, legs["gid"], legs["date"])
    roi = np.where(hit == 1, (1 - imp) / imp, -1.0)
    str_ = both_t(roi, legs["gid"], legs["date"])
    row.update({"n_forward_rows": int(len(legs)), "n_games": st["n_games"], "n_dates": st["n_dates"],
                "hit_rate": float(hit.mean()), "mean_book_implied_vs_book_implied": float(imp.mean()),
                "mean_devig_implied": float(np.nanmean(dv)) if np.isfinite(dv).any() else None,
                "mean_best_implied": float(np.nanmean(best)) if np.isfinite(best).any() else None,
                "effect": st["mean"], "metric": "hit_minus_book_implied_vs_book_implied", "t_game": st["t_game"], "t_date": st["t_date"], "p": st["p"],
                "roi_at_implied_vs_book_implied": str_["mean"], "roi_t_game": str_["t_game"],
                "hit_minus_devig": float(np.nanmean(hit - dv)) if np.isfinite(dv).any() else None,
                "degenerate_100pct_hit": bool(hit.mean() >= 0.9999 or hit.mean() <= 0.0001),
                "zero_variance": st["zero_variance"],
                "share_implied_090_094": float(((imp >= 0.90) & (imp <= 0.94)).mean()),
                "seasons": legs["season"].value_counts().to_dict()})
    caps = {}
    for cap in (0.90, 0.91, 0.92, 0.93, 0.94):
        m = imp <= cap
        if m.sum() >= 5:
            s2 = both_t(diff[m], legs["gid"].to_numpy()[m], legs["date"].to_numpy()[m])
            caps[f"cap_{cap:.2f}"] = {"n": int(m.sum()), "hit": float(hit[m].mean()), "mean_implied": float(imp[m].mean()),
                                     "hit_minus_implied": s2["mean"], "t_game": s2["t_game"], "t_date": s2["t_date"]}
    row["implied_caps"] = caps
    bys = {}
    for s, sub in legs.assign(_hit=hit, _imp=imp).groupby("season"):
        bys[str(s)] = {"n": int(len(sub)), "hit": float(sub["_hit"].mean()), "mean_implied": float(sub["_imp"].mean()),
                       "hit_minus_implied": float((sub["_hit"] - sub["_imp"]).mean())}
    row["by_season"] = bys
    return row

def at_point(j, L):
    return j[np.isclose(safe_num(j["point"]).to_numpy(float), L)].drop_duplicates("gid")

def line_relative(j, close_col, offset):
    c = safe_num(j[close_col]).to_numpy(float)
    target = np.floor(c + offset) + 0.5  # next half-point at or above close+offset
    m = np.isfinite(c) & np.isclose(safe_num(j["point"]).to_numpy(float), target)
    return j[m].drop_duplicates("gid")

def fwd_of(legs):
    return legs[legs["split"] == "forward"] if len(legs) else legs

def hist_of(legs):
    return legs[legs["split"] == "hist"] if len(legs) else legs

def add_candidate(cands, legs, label, sport, side="under", extra=None, hist_select=None):
    """Forward evaluation is the candidate; hist summary attached for selection transparency."""
    row = leg_eval(fwd_of(legs), label, sport, side, extra)
    h = leg_eval(hist_of(legs), label + "|hist", sport, side)
    row["hist"] = {k: h.get(k) for k in ("n_forward_rows", "hit_rate", "mean_book_implied_vs_book_implied", "effect", "t_game", "t_date", "by_season")}
    cands.append(row)
    return row

def q_hist(legs, col, q):
    h = hist_of(legs)
    v = safe_num(h[col]).to_numpy(float) if col in h.columns else np.array([])
    v = v[np.isfinite(v)]
    return float(np.quantile(v, q)) if len(v) >= 20 else None

def run_track_b(shard):
    result = {"shard": shard, "track": "B_priced_tail_total_no", "candidates": [], "caveats": [], "price_label": BOOK_LABEL}
    cands = result["candidates"]
    if shard == 26:
        return run_mlb_unpriced(result)
    if shard == 27:
        return run_dispersion(result)
    sport = "NHL" if shard <= 19 else ("NBA" if shard <= 22 else ("NFL" if shard <= 24 else "NCAAB"))
    result["sport"] = sport
    result["shadow_only"] = sport == "NCAAB"
    j, cov, unmapped, notes = build_priced(sport)
    result["join_coverage"] = cov
    result["caveats"] += notes
    team_map = {sport: TEAM_MAP.get(sport, {})}
    (OUT / "team_map.json").write_text(json.dumps({"team_map": team_map, "unmapped": {sport: unmapped}}, indent=1))
    (OUT / "join_coverage.json").write_text(json.dumps(clean(cov), indent=1))
    if sport == "NCAAB":
        # shadow: price distribution only, settlement impossible without team names in outcomes
        odds = load_alt_odds("NCAAB")
        if len(odds):
            pt = price_table(odds)
            result["priced_events"] = int(pt["event_id"].nunique())
            result["priced_date_range"] = [str(pt["et_date"].min()), str(pt["et_date"].max())]
            desc = []
            pt["rel"] = safe_num(pt["point"]) - safe_num(pt["close_total_derived"])
            for off in (15, 20, 25, 30, 35):
                sub = pt[(pt["rel"] >= off - 0.5) & (pt["rel"] < off + 0.5)]
                if len(sub):
                    desc.append({"offset_vs_derived_close": off, "n_events": int(sub["event_id"].nunique()),
                                 "median_under_implied": float(sub["under_imp"].median())})
            result["price_distribution_unsettled"] = desc
        # unpriced hit rates from wf legs (model legs) for context
        p = find_file("ncaab_wf_legs.jsonl")
        if p is not None:
            w = read_jsonl(p)
            w = w[w["fam"] == "no_over"]
            result["wf_leg_hit_rates_unpriced"] = {str(k): {"n": int(len(s)), "hit": float(safe_num(s["y"]).mean()), "mean_p0": float(safe_num(s["p0"]).mean())}
                                                  for k, s in w.groupby("k")}
        result["caveats"].append("NCAAB shadow: alt-total prices exist for 2024-11..12 and 2026-12-15..24 but staged NCAAB outcomes (CLA-061 feat) carry no team names, so priced legs are unsettled; wf legs give unpriced hit rates only")
        result["status"] = "ok"
        return result
    if len(j) == 0:
        result["status"] = "no_data"
        return result
    result["n_joined_games"] = int(j["gid"].nunique())
    result["gid_overlap_train_forward"] = int(len(set(hist_of(j)["gid"].astype(str)) & set(fwd_of(j)["gid"].astype(str))))
    close_col = "close_total_derived"
    if sport == "NHL":
        if "lm" in j.columns:
            j["close_total"] = safe_num(j["lm"]).where(safe_num(j["lm"]).notna(), safe_num(j["close_total_derived"]))
        else:
            j["close_total"] = safe_num(j["close_total_derived"])
    elif sport == "NBA":
        ou = safe_num(j["ou"]) if "ou" in j.columns else pd.Series(np.nan, index=j.index)
        j["close_total"] = ou.where(ou.notna(), safe_num(j["close_total_derived"]))
    else:
        tl = safe_num(j["tl"]) if "tl" in j.columns else pd.Series(np.nan, index=j.index)
        j["close_total"] = tl.where(tl.notna(), safe_num(j["close_total_derived"]))
    result["close_total_note"] = "close total = CLA close total where available else alternate-total ladder point with de-vigged Over prob closest to 0.5"

    if sport == "NHL":
        rung = {14: 9.5, 15: 9.5, 16: 9.5, 17: 9.5, 18: 10.5, 19: 8.5}[shard]
        base = at_point(j, rung)
        if shard == 18:
            result["caveats"].append("NHL 10.5 barely quoted in 2024-25; hist selection uses 2025-26")
        add_candidate(cands, base, f"NHL_NO_over_{rung}_unfiltered", sport, extra={"rung": rung})
        if shard in (14, 18, 19):
            for cap in (0.90, 0.92, 0.94):
                sub = base[safe_num(base["under_imp"]) <= cap]
                add_candidate(cands, sub, f"NHL_NO_over_{rung}_implied_cap_{cap:.2f}", sport, extra={"rung": rung, "cap": cap})
            for lo in (0.85, 0.88):
                sub = base[(safe_num(base["under_imp"]) >= lo)]
                add_candidate(cands, sub, f"NHL_NO_over_{rung}_implied_ge_{lo:.2f}", sport, extra={"rung": rung})
        if shard == 15:
            for col, lab in (("backup_any", "backup_goalie"), ("goalie_b2b_any", "goalie_b2b")):
                if col in base.columns:
                    v = safe_num(base[col])
                    add_candidate(cands, base[v == 1], f"NHL_NO_over_{rung}_{lab}", sport)
                    add_candidate(cands, base[v == 0], f"NHL_NO_over_{rung}_no_{lab}", sport)
            for col in ("g_workload_max", "gq", "n1", "gq_twin"):
                if col in base.columns and safe_num(base[col]).notna().sum() >= 40:
                    q = q_hist(base, col, 0.5)
                    if q is not None:
                        v = safe_num(base[col])
                        add_candidate(cands, base[v >= q], f"NHL_NO_over_{rung}_{col}_ge_histmed", sport, extra={"hist_threshold": q})
                        add_candidate(cands, base[v < q], f"NHL_NO_over_{rung}_{col}_lt_histmed", sport, extra={"hist_threshold": q})
            for col in ("rh", "ra", "rh_twin", "ra_twin"):
                if col in base.columns:
                    for val in sorted(set(base[col].dropna().astype(str)))[:4]:
                        add_candidate(cands, base[base[col].astype(str) == val], f"NHL_NO_over_{rung}_{col}_{val}", sport)
        if shard == 16:
            for col in ("prior_pull_rate10", "prior_en_ga_rate10"):
                if col in base.columns:
                    q = q_hist(base, col, 0.5)
                    if q is not None:
                        v = safe_num(base[col])
                        add_candidate(cands, base[v <= q], f"NHL_NO_over_{rung}_{col}_low", sport, extra={"hist_threshold": q})
                        add_candidate(cands, base[v > q], f"NHL_NO_over_{rung}_{col}_high", sport, extra={"hist_threshold": q})
            for ct in (5.5, 6.0, 6.5):
                add_candidate(cands, base[safe_num(base["close_total"]) <= ct], f"NHL_NO_over_{rung}_close_total_le_{ct}", sport)
            if "eng_x" in base.columns and safe_num(base["eng_x"]).notna().sum() > 0:
                result["caveats"].append("eng_x is same-game empty-net info; not used as a pregame filter")
        if shard == 17:
            if "b2bh" in base.columns:
                bb = (base["b2bh"].astype(str).str.lower() == "true") | (base["b2ba"].astype(str).str.lower() == "true")
                add_candidate(cands, base[bb], f"NHL_NO_over_{rung}_any_b2b", sport)
                add_candidate(cands, base[~bb], f"NHL_NO_over_{rung}_no_b2b", sport)
            for col in ("resth", "resta"):
                if col in base.columns:
                    v = safe_num(base[col])
                    add_candidate(cands, base[v >= 2], f"NHL_NO_over_{rung}_{col}_ge_2", sport)
            if "crew" in base.columns and safe_num(base["crew"]).notna().sum() >= 40:
                q = q_hist(base, "crew", 0.5)
                if q is not None:
                    v = safe_num(base["crew"])
                    add_candidate(cands, base[v >= q], f"NHL_NO_over_{rung}_crew_ge_histmed", sport, extra={"hist_threshold": q})
                    add_candidate(cands, base[v < q], f"NHL_NO_over_{rung}_crew_lt_histmed", sport, extra={"hist_threshold": q})
            if "refs" in base.columns:
                h = hist_of(base).copy()
                h["_bust"] = (safe_num(h["tot"]) > rung).astype(float)
                ex = h[h["refs"].map(lambda s: isinstance(s, str))].assign(ref=lambda d: d["refs"].str.split("|")).explode("ref")
                rr = ex.groupby("ref")["_bust"].agg(["mean", "count"])
                rr = rr[rr["count"] >= 30]
                if len(rr):
                    low = set(rr.sort_values("mean").head(max(3, len(rr) // 4)).index)
                    has_low = base["refs"].map(lambda s: isinstance(s, str) and any(x in low for x in s.split("|")))
                    add_candidate(cands, base[has_low], f"NHL_NO_over_{rung}_low_bust_ref_hist", sport, extra={"refs_selected_on_hist": sorted(low)})
                    result["ref_hist_bust_rates"] = {k: {"bust": float(v["mean"]), "n": int(v["count"])} for k, v in rr.iterrows()}
    elif sport == "NBA":
        if shard == 20:
            for off in (25, 28, 30, 35):
                legs = line_relative(j, "close_total", off)
                add_candidate(cands, legs, f"NBA_NO_over_close_plus_{off}", sport, extra={"offset": off})
                for cap in (0.90, 0.94):
                    add_candidate(cands, legs[safe_num(legs["under_imp"]) <= cap], f"NBA_NO_over_close_plus_{off}_implied_cap_{cap:.2f}", sport)
        elif shard == 21:
            for L in (250.5, 260.5, 270.5):
                legs = at_point(j, L)
                add_candidate(cands, legs, f"NBA_NO_over_{L}", sport, extra={"rung": L})
                pc = "team_pace_prior10" if "team_pace_prior10" in legs.columns else ("pace" if "pace" in legs.columns else None)
                if pc:
                    q = q_hist(legs, pc, 0.5)
                    if q is not None:
                        v = safe_num(legs[pc])
                        add_candidate(cands, legs[v <= q], f"NBA_NO_over_{L}_{pc}_low", sport, extra={"hist_threshold": q})
                if "sp" in legs.columns:
                    v = safe_num(legs["sp"]).abs()
                    add_candidate(cands, legs[v >= 7], f"NBA_NO_over_{L}_spread_ge_7_blowout_risk", sport)
                    add_candidate(cands, legs[v < 7], f"NBA_NO_over_{L}_spread_lt_7", sport)
                add_candidate(cands, legs[safe_num(legs["close_total"]) <= 230], f"NBA_NO_over_{L}_close_le_230", sport)
        elif shard == 22:
            for off in (25, 30, 35):
                c = safe_num(j["close_total"]).to_numpy(float)
                target = np.ceil(c - off) - 0.5
                m = np.isfinite(c) & np.isclose(safe_num(j["point"]).to_numpy(float), target)
                legs = j[m].drop_duplicates("gid")
                add_candidate(cands, legs, f"NBA_NO_under_close_minus_{off}_descriptive", sport, side="over", extra={"offset": -off, "descriptive": True})
    elif sport == "NFL":
        if shard == 23:
            for off in (14, 17, 21, 24, 28):
                legs = line_relative(j, "close_total", off)
                add_candidate(cands, legs, f"NFL_NO_over_TC{off}", sport, extra={"offset": off})
                add_candidate(cands, legs[safe_num(legs["close_total"]) <= 45], f"NFL_NO_over_TC{off}_close_le_45", sport, extra={"offset": off})
        elif shard == 24:
            for L in (55.5, 58.5, 62.5, 65.5):
                legs = at_point(j, L)
                add_candidate(cands, legs, f"NFL_NO_over_{L}", sport, extra={"rung": L})
                if "wind" in legs.columns:
                    w = safe_num(legs["wind"])
                    add_candidate(cands, legs[w >= 10], f"NFL_NO_over_{L}_wind_ge_10", sport)
                if "temp" in legs.columns:
                    t = safe_num(legs["temp"])
                    add_candidate(cands, legs[t <= 40], f"NFL_NO_over_{L}_temp_le_40", sport)
                if "roof" in legs.columns:
                    r_ = legs["roof"].astype(str).str.lower()
                    add_candidate(cands, legs[r_.isin(["dome", "closed"])], f"NFL_NO_over_{L}_dome_or_closed", sport)
                    add_candidate(cands, legs[r_.isin(["outdoors", "open"])], f"NFL_NO_over_{L}_outdoors", sport)
    result["status"] = "ok"
    return result

def run_mlb_unpriced(result):
    result["sport"] = "MLB"
    result["shadow_only"] = False
    p = find_file("mlb_feat.jsonl")
    if p is None:
        result["status"] = "no_data"
        return result
    df = read_jsonl(p)
    df["date"] = df["d"].astype(str).str[:10]
    df = df[~in_final_holdout(df["date"])]
    tot = safe_num(df["tot"]); tl = safe_num(df["tl"])
    out = []
    for off in (3, 4, 5, 6):
        L = np.floor(tl + off) + 0.5
        m = tl.notna() & tot.notna()
        hit = (tot[m] <= L[m]).astype(float)
        st = both_t(hit, df.loc[m, "pk"], df.loc[m, "date"])
        by = df.loc[m].assign(hit=hit.values).groupby("y")["hit"].agg(["mean", "count"])
        out.append({"rung": f"close+{off}", "label": "no_safe_alt_price", "n": int(m.sum()), "hit_rate_no_over": float(hit.mean()),
                    "n_games": st["n_games"], "by_season": {str(k): {"hit": float(v["mean"]), "n": int(v["count"])} for k, v in by.iterrows()}})
    for L in (12.5, 13.5, 14.5, 15.5):
        m = tot.notna()
        hit = (tot[m] <= L).astype(float)
        out.append({"rung": f"abs_{L}", "label": "no_safe_alt_price", "n": int(m.sum()), "hit_rate_no_over": float(hit.mean())})
    result["unpriced_hit_rates"] = out
    result["caveats"].append("MLB has no Odds API alternate_totals export; hit rates only, no EV computed (no_safe_alt_price). No 2026-27 MLB outcomes.")
    result["status"] = "ok"
    return result

def same_night_dispersion(legs, hit):
    sub = pd.DataFrame({"date": legs["date"].astype(str).to_numpy(), "bust": 1.0 - np.asarray(hit, float)})
    g = sub.groupby("date")["bust"].agg(["sum", "count"])
    g2 = g[g["count"] >= 2]
    if len(g2) < 5:
        return {"n_nights": int(len(g)), "n_nights_ge2": int(len(g2)), "note": "too few multi-game nights"}
    p = float(sub["bust"].mean())
    obs = float(g2["sum"].var(ddof=1))
    exp = float(np.mean(g2["count"] * p * (1 - p)))
    return {"n_games": int(len(sub)), "n_nights": int(len(g)), "n_nights_ge2": int(len(g2)), "bust_rate": p,
            "dispersion_ratio": (obs / exp if exp > 0 else None),
            "interpretation": "ratio near 1 supports same-night independence; >>1 clustered busts"}

def run_dispersion(result):
    result["sport"] = "CROSS"
    disp = {}
    covs = {}
    pooled = []
    for sport in ("NHL", "NBA", "NFL"):
        j, cov, unm, notes = build_priced(sport)
        covs[sport] = cov
        if len(j) == 0:
            continue
        if sport == "NHL":
            sets = {"NHL_NO_9.5": at_point(j, 9.5), "NHL_NO_10.5": at_point(j, 10.5)}
            cc = safe_num(j["lm"]) if "lm" in j.columns else safe_num(j["close_total_derived"])
        elif sport == "NBA":
            ou = safe_num(j["ou"]) if "ou" in j.columns else pd.Series(np.nan, index=j.index)
            j["close_total"] = ou.where(ou.notna(), safe_num(j["close_total_derived"]))
            sets = {f"NBA_NO_close+{o}": line_relative(j, "close_total", o) for o in (25, 30)}
        else:
            tl = safe_num(j["tl"])
            j["close_total"] = tl.where(tl.notna(), safe_num(j["close_total_derived"]))
            sets = {f"NFL_NO_TC{o}": line_relative(j, "close_total", o) for o in (17, 21, 28)}
        for k, legs in sets.items():
            if len(legs) == 0:
                continue
            hit = (safe_num(legs["tot"]) <= safe_num(legs["point"])).astype(float)
            disp[k] = {"all": same_night_dispersion(legs, hit)}
            for s, sub in legs.groupby("season"):
                hs = (safe_num(sub["tot"]) <= safe_num(sub["point"])).astype(float)
                disp[k][str(s)] = same_night_dispersion(sub, hs)
            pooled.append(legs.assign(_hit=hit.values, _key=k))
    if pooled:
        P = pd.concat(pooled, ignore_index=True)
        disp["pooled_all_priced_no_legs"] = same_night_dispersion(P, P["_hit"])
    result["dispersion"] = disp
    result["join_coverage"] = covs
    (OUT / "join_coverage.json").write_text(json.dumps(clean(covs), indent=1))
    (OUT / "team_map.json").write_text(json.dumps({"team_map": TEAM_MAP, "unmapped": {}}, indent=1))
    result["status"] = "ok"
    return result

# ---------------------------------------------------------------------------
# Track C: right-tail breakouts and NO-ceiling vetoes with availability features
# ---------------------------------------------------------------------------
BANNED_FEATURES = ["star_absent_actual"]

def nba_feature_table():
    notes = []
    cs = find_file("costar_features.parquet")
    bp = find_file("box_pg.parquet")
    if cs is None or bp is None:
        return None, None, ["costar/box_pg missing"]
    c = pd.read_parquet(cs)
    c = c.drop(columns=[b for b in BANNED_FEATURES if b in c.columns])  # same-game info, never used
    b = pd.read_parquet(bp)
    bcols = [x for x in b.columns if x not in ("team",)]
    f = c.merge(b[bcols], on=["gid", "pid"], how="left")
    pm = find_file("nba_pid_names.parquet")
    if pm is not None:
        m = pd.read_parquet(pm, columns=["pid", "player_name"])
        m["pid"] = m["pid"].astype(str)
        f["pid"] = f["pid"].astype(str)
        mp = m.dropna().drop_duplicates("pid").set_index("pid")["player_name"]
        nm = f["pid"].map(mp)
        f["name"] = f["name"].where(f["name"].notna() & (f["name"].astype(str).str.len() > 0), nm)
        notes.append(f"box_pg name is populated only for 2026-27; historical names filled from pid->name map (coverage {float(f['name'].notna().mean()):.3f})")
    f["gid"] = f["gid"].astype(str)
    f["date_et"] = f["date_et"].astype(str).str[:10]
    bt = find_file("box_team.parquet")
    if bt is not None:
        t = pd.read_parquet(bt)
        t["gid"] = t["gid"].astype(str)
        f = f.merge(t.drop(columns=[x for x in ("date_et",) if x in t.columns]), on=["gid", "team"], how="left")
        # opponent defense allowed
        opp = t[["gid", "team", "def_rim_share_allowed_prior10"]].rename(columns={"team": "opp", "def_rim_share_allowed_prior10": "opp_def_rim_share_allowed_prior10"})
        if "opp" in f.columns:
            f = f.merge(opp, on=["gid", "opp"], how="left")
    pd_ = find_file("pbp_def.parquet")
    if pd_ is not None and "opp" in f.columns:
        t = pd.read_parquet(pd_)
        t["gid"] = t["gid"].astype(str)
        t = t.rename(columns={"team": "opp"})
        f = f.merge(t, on=["gid", "opp"], how="left")
    casc = find_file("casc.jsonl")
    if casc is not None:
        k = read_jsonl(casc)
        k["gid"] = k["g"].astype(str)
        k["pid"] = k["id"].astype(str)
        cols = [x for x in ["vout", "vnew", "vret", "dtd30", "dtd90"] if x in k.columns]
        k = k[["gid", "pid"] + cols].drop_duplicates(["gid", "pid"])
        f["pid"] = f["pid"].astype(str)
        f = f.merge(k, on=["gid", "pid"], how="left")
        notes.append("cascade features limited to pregame vout/vnew/vret/dtd30/dtd90; same-game casc min/pts not used")
    f["nname"] = f["name"].map(norm_name)
    by_gid = f.drop_duplicates(["gid", "pid"])
    by_name = f[f["nname"].notna()].drop_duplicates(["date_et", "nname"])
    return by_gid, by_name, notes

def attach_nba_features(df, by_gid, by_name):
    """Returns df with features and match flag."""
    df = df.copy()
    feat_cols = [c for c in by_gid.columns if c not in ("gid", "pid", "team", "date_et", "season_label", "name", "nk", "nname", "opp")]
    df["_gid"] = df["gid"].astype(str)
    # player identity
    pk = df["player_key"].where(df["player_key"].notna(), df["entity"])
    pk = pk.where(pk.notna(), df["player"])
    df["nname"] = pk.map(norm_name)
    df["_pid"] = safe_num(df["player_id"]).astype("Int64").astype(str).replace("<NA>", None)
    bg = by_gid.copy()
    bg["pid"] = bg["pid"].astype(str)
    out = df.merge(bg[["gid", "pid"] + feat_cols].rename(columns={"gid": "_gid", "pid": "_pid"}).drop_duplicates(["_gid", "_pid"]),
                   on=["_gid", "_pid"], how="left")
    if "co_star_out_prev" in out.columns:
        out["feat_match"] = out["co_star_out_prev"].notna()
    miss0 = ~out["feat_match"].astype(bool)
    if miss0.any():
        bn0 = by_gid[["gid", "nname"] + feat_cols].rename(columns={"gid": "_gid"}).dropna(subset=["nname"]).drop_duplicates(["_gid", "nname"])
        sub = out.loc[miss0, ["_gid", "nname"]].merge(bn0, on=["_gid", "nname"], how="left")
        for c in feat_cols:
            out.loc[miss0, c] = sub[c].to_numpy()
    out["feat_match"] = out["co_star_out_prev"].notna() if "co_star_out_prev" in out.columns else False
    # gid-only fallback not used (player-level features)
    # name/date join for unmatched (forward Kalshi-style gids, legs_all partial)
    bn = by_name[["date_et", "nname"] + feat_cols].rename(columns={"date_et": "date"})
    miss = ~out["feat_match"].astype(bool)
    if miss.any():
        sub = out.loc[miss, ["date", "nname"]].merge(bn, on=["date", "nname"], how="left")
        for c in feat_cols:
            out.loc[miss, c] = sub[c].to_numpy()
        if "co_star_out_prev" in out.columns:
            out["feat_match"] = out["co_star_out_prev"].notna()
    return out, feat_cols

def nhl_player_features():
    fs = find_file("fs_nhl_dataset.parquet")
    if fs is None:
        return None
    f = pd.read_parquet(fs)
    f["gid"] = f["gid"].astype(str)
    nm = f["name"].astype(str).where(f["name"].astype(str).str.len() > 0)
    pm = find_file("nhl_pid_names.parquet")
    if pm is not None and "pid" in f.columns:
        m = pd.read_parquet(pm, columns=["pid", "player"])
        mp = m.dropna().drop_duplicates("pid").assign(pid=lambda d: d["pid"].astype(str)).set_index("pid")["player"]
        nm = nm.where(nm.notna(), f["pid"].astype(str).map(mp))
    f["nname"] = nm.map(norm_name)
    f["date"] = f["date"].astype(str).str[:10]
    cols = [c for c in ["miss_toi_F", "miss_toi_D", "opp_miss_toi_F", "toi_trend", "pp_share_trend", "backup", "opp_backup",
                        "pull_secs", "close_tot", "goalie_b2b"] if c in f.columns]
    return f, cols

def nfl_team_out_counts():
    p = find_file("nfl_injuries_2026.parquet")
    if p is None:
        return None
    d = pd.read_parquet(p)
    d = d[d["report_status"].astype(str).str.lower() == "out"]
    return d.groupby(["season", "week", "team"]).size().rename("team_out_count").reset_index()

def base_masks_c(df, sport, kind):
    side = df["side"].astype(str).str.upper()
    ask = safe_num(df["ask"]); mp = safe_num(df["model_p"]); ad = safe_num(df["alt_dist"])
    if kind == "yes_breakout":
        if sport == "NCAAF":
            return (df["rg"].astype(str) == "up").to_numpy()
        if sport == "MLB":
            return df["class"].astype(str).str.startswith("R").to_numpy()
        m = (side == "YES")
        if ad.notna().any() and sport != "NHL":
            thr = 3 if sport == "NBA" else 2
            m = m & (ad >= thr)
        return m.to_numpy()
    # no ceiling
    if sport in ("NCAAF", "MLB"):
        return (mp >= 0.80).to_numpy()
    return ((side == "NO") & (((ask >= 0.80) & ask.notna()) | ((mp >= 0.80) & mp.notna()))).to_numpy()

def feature_rules(frame, cols_spec, hist_mask):
    """cols_spec: list of (col, direction) direction 'high'/'low'/'pos'. Thresholds from hist rows."""
    rules = []
    for col, direction in cols_spec:
        if col not in frame.columns:
            rules.append((f"{col}_MISSING", None))
            continue
        v = safe_num(frame[col]).to_numpy(float)
        hv = v[hist_mask & np.isfinite(v)]
        if len(hv) < 30:
            hv = v[np.isfinite(v)]
        if len(hv) < 30 or np.nanstd(hv) == 0:
            rules.append((f"{col}_NO_VARIATION_OR_SPARSE", None))
            continue
        if direction == "pos":
            rules.append((f"{col}_gt_0", np.isfinite(v) & (v > 0)))
        elif direction == "high":
            q = float(np.quantile(hv, 0.75))
            rules.append((f"{col}_ge_q75hist_{q:.4g}", np.isfinite(v) & (v >= q)))
        elif direction == "low":
            q = float(np.quantile(hv, 0.25))
            rules.append((f"{col}_le_q25hist_{q:.4g}", np.isfinite(v) & (v <= q)))
        elif direction == "flag":
            rules.append((f"{col}_eq_1", np.isfinite(v) & (v >= 1)))
    return rules

def eval_breakout(base, flag, label, sport, kind_meta):
    row = {"candidate": label, "sport": sport, "track": "C", "kind": "yes_breakout", "shadow_only": sport in ("NCAAB", "NCAAF")}
    row.update(kind_meta)
    ask = safe_num(base["ask"]).to_numpy(float)
    y = base["hit"].to_numpy(float)
    ref = ask.copy()
    price = "ask"
    if not np.isfinite(ref).any():
        ref = safe_num(base["model_p"]).to_numpy(float)
        price = "model_p_unpriced"
    ok = np.isfinite(ref) & np.isfinite(y)
    fl = np.asarray(flag, bool) & ok
    un = (~np.asarray(flag, bool)) & ok
    row["price_basis"] = price
    row["n_forward_rows"] = int(fl.sum())
    if fl.sum() == 0:
        row["effect"] = None
        return row
    edge = y - ref
    st = both_t(edge[fl], base["gid"].to_numpy()[fl], base["date"].to_numpy()[fl])
    base_un = float(edge[un].mean()) if un.sum() else None
    row.update({"hit_rate": float(y[fl].mean()), "mean_price": float(ref[fl].mean()), "effect": st["mean"],
                "metric": f"hit_minus_{price}_on_flagged_yes",
                "unflagged_hit_minus_price": base_un,
                "breakout_value_vs_unflagged": (st["mean"] - base_un) if (base_un is not None and st["mean"] is not None) else None,
                "n_unflagged": int(un.sum()),
                "t_game": st["t_game"], "t_date": st["t_date"], "p": st["p"], "n_games": st["n_games"], "n_dates": st["n_dates"],
                "degenerate_100pct_hit": bool(y[fl].mean() >= 0.9999), "zero_variance": st["zero_variance"]})
    return row

def eval_veto(base, flag, label, sport, kind_meta):
    row = {"candidate": label, "sport": sport, "track": "C", "kind": "no_ceiling_veto", "shadow_only": sport in ("NCAAB", "NCAAF")}
    row.update(kind_meta)
    ask = safe_num(base["ask"]).to_numpy(float)
    y = base["hit"].to_numpy(float)
    ref = ask.copy()
    price = "ask"
    if not np.isfinite(ref).any():
        ref = safe_num(base["model_p"]).to_numpy(float)
        price = "model_p_unpriced"
    ok = np.isfinite(ref) & np.isfinite(y)
    fl = np.asarray(flag, bool) & ok
    kp = (~np.asarray(flag, bool)) & ok
    row["price_basis"] = price
    row["n_forward_rows"] = int(fl.sum())
    if fl.sum() == 0:
        row["effect"] = None
        return row
    val = ref - y
    st = both_t(val[fl], base["gid"].to_numpy()[fl], base["date"].to_numpy()[fl])
    kept = float(val[kp].mean()) if kp.sum() else None
    row.update({"veto_hit": float(y[fl].mean()), "veto_mean_price": float(ref[fl].mean()), "effect": st["mean"],
                "metric": f"{price}_minus_hit_on_vetoed_no",
                "kept_price_minus_hit": kept, "n_kept": int(kp.sum()),
                "veto_value_vs_kept": (st["mean"] - kept) if (kept is not None and st["mean"] is not None) else None,
                "t_game": st["t_game"], "t_date": st["t_date"], "p": st["p"], "n_games": st["n_games"], "n_dates": st["n_dates"],
                "degenerate_100pct_hit": bool(y[fl].mean() >= 0.9999 or y[fl].mean() <= 0.0001), "zero_variance": st["zero_variance"]})
    return row

TRACK_C_PLAN = {
 28: ("NBA", "yes_breakout", [("co_star_out_prev", "flag"), ("star_absent_prev_n", "high"), ("usage_change_when_out", "high"), ("usage_trend", "high"), ("min_trend", "high")]),
 29: ("NBA", "yes_breakout", [("rim_share10", "high"), ("three_share10", "high"), ("fta_p36_10", "high"), ("team_pace_prior10", "high"),
                            ("def_rim_share_allowed_prior10", "high"), ("opp_def_rim_share_allowed_prior10", "high"),
                            ("pbp_def_rim_share_allowed_prior10", "high"), ("pbp_def_three_share_allowed_prior10", "high"),
                            ("f_blowout", "high"), ("f_abs_spread", "low")]),
 30: ("NBA", "yes_breakout", [("vout", "high"), ("vnew", "high"), ("vret", "pos"), ("dtd30", "flag")]),
 31: ("NBA", "no_ceiling_veto", [("co_star_out_prev", "flag"), ("star_absent_prev_n", "high"), ("usage_change_when_out", "high"), ("usage_trend", "high"), ("min_trend", "high")]),
 32: ("NBA", "no_ceiling_veto", [("vout", "high"), ("vnew", "high"), ("vret", "pos"), ("dtd30", "flag"), ("min_trend", "high"), ("rim_share10", "high"),
                               ("team_pace_prior10", "high"), ("opp_def_rim_share_allowed_prior10", "high")]),
 33: ("NBA", "prot_floor_risk", [("co_star_out_prev", "low_flag"), ("vret", "pos"), ("star_absent_prev_n", "low")]),
 34: ("NHL", "yes_breakout", [("miss_toi_F", "high"), ("miss_toi_D", "high"), ("toi_trend", "high"), ("pp_share_trend", "high"), ("backup", "flag"), ("f_toi_trend", "high")]),
 35: ("NHL", "no_ceiling_veto", [("miss_toi_F", "high"), ("miss_toi_D", "high"), ("toi_trend", "high"), ("pp_share_trend", "high"), ("backup", "flag"),
                               ("pull_secs_prior", "high"), ("f_close_tot", "high")]),
 36: ("NFL", "yes_breakout", [("f_ewm5_usage", "high"), ("f_target_share", "high"), ("f_wopr", "high"), ("f_snap", "high"), ("f_route", "high")]),
 37: ("NFL", "no_ceiling_veto", [("f_ewm5_usage", "high"), ("f_target_share", "high"), ("f_wopr", "high"), ("f_snap", "high"), ("f_route", "high")]),
 38: ("NCAAB", "both", [("alt_dist", "high"), ("f_tempo", "high"), ("f_pred_tempo", "high")]),
 39: ("NCAAF", "both", [("alt_dist", "high")]),
 40: ("NBA", "forward_only", [("co_star_out_prev", "flag"), ("star_absent_prev_n", "high"), ("usage_change_when_out", "high"), ("usage_trend", "high"),
                             ("min_trend", "high"), ("vout", "high"), ("vret", "pos")]),
}

def attach_sport_features(df, sport, result):
    if sport == "NBA":
        by_gid, by_name, notes = nba_feature_table()
        result["caveats"] += notes
        if by_gid is None:
            return df
        out, feat_cols = attach_nba_features(df, by_gid, by_name)
        cov = {}
        for src, sub in out.groupby("source"):
            cov[str(src)] = {"n": int(len(sub)), "match_rate": float(sub["feat_match"].astype(bool).mean())}
        result["feature_match_rates"] = cov
        return out
    if sport == "NHL":
        r = nhl_player_features()
        if r is None:
            result["caveats"].append("fs_nhl_dataset missing")
            return df
        f, cols = r
        df = df.copy()
        pk = df["player"].where(df["player"].notna(), df["entity"])
        pk = pk.where(pk.notna(), df["player_key"])
        df["nname"] = pk.map(norm_name)
        fg = f.drop_duplicates(["gid", "nname"])
        out = df.merge(fg[["gid", "nname"] + cols].assign(gid=fg["gid"].astype(str)), on=["gid", "nname"], how="left")
        out["_pid"] = safe_num(out["player_id"]).astype("Int64").astype(str)
        fp = f.drop_duplicates(["gid", "pid"]).assign(pid=lambda d: d["pid"].astype(str))
        miss = out[cols[0]].isna()
        if miss.any():
            sub = out.loc[miss, ["gid", "_pid"]].merge(fp[["gid", "pid"] + cols].rename(columns={"pid": "_pid"}), on=["gid", "_pid"], how="left")
            for c in cols:
                out.loc[miss, c] = sub[c].to_numpy()
        miss = out[cols[0]].isna()
        if miss.any():
            fd = f.dropna(subset=["nname"]).drop_duplicates(["date", "nname"])
            sub = out.loc[miss, ["date", "nname"]].merge(fd[["date", "nname"] + cols], on=["date", "nname"], how="left")
            for c in cols:
                out.loc[miss, c] = sub[c].to_numpy()
        # fs_forward NHL player_key is a Kalshi code (e.g. colcmakar8), not a name: map code -> pid via nhl pid-name map
        miss = out[cols[0]].isna() & (out["source"] == "fs_forward")
        if miss.any():
            pm = find_file("nhl_pid_names.parquet")
            if pm is not None:
                m = pd.read_parquet(pm, columns=["pid", "player"]).dropna().drop_duplicates("pid")
                def code_of(nm):
                    parts = norm_name(nm).split()
                    if len(parts) < 2:
                        return None
                    return parts[0][0] + parts[-1]
                m["code"] = m["player"].map(code_of)
                m = m[m["code"].notna()]
                dup = set(m[m["code"].duplicated(keep=False)]["code"])
                m = m[~m["code"].isin(dup)]
                cmap = m.set_index("code")["pid"].astype(str)
                codes = out.loc[miss, "player_key"].astype(str).str.lower().str.replace(r"\d+$", "", regex=True)
                codes = codes.str[3:]  # strip team abbrev prefix
                pids = codes.map(cmap)
                fp2 = f.drop_duplicates(["date", "pid"]).assign(pid=lambda d: d["pid"].astype(str))
                sub = pd.DataFrame({"date": out.loc[miss, "date"].to_numpy(), "pid": pids.to_numpy()}).merge(fp2[["date", "pid"] + cols], on=["date", "pid"], how="left")
                for c in cols:
                    out.loc[miss, c] = sub[c].to_numpy()
        out["feat_match"] = out[cols[0]].notna()
        # prior pull tendency not derivable per player easily; same-game pull_secs excluded
        if "pull_secs" in out.columns:
            out = out.drop(columns=["pull_secs"])
            result["caveats"].append("same-game pull_secs excluded (in-game outcome)")
        result["feature_match_rates"] = {str(s): {"n": int(len(x)), "match_rate": float(x["feat_match"].mean())} for s, x in out.groupby("source")}
        return out
    return df

def run_track_c(shard):
    if shard == 41:
        return run_coverage_audit(shard)
    sport, kind, spec = TRACK_C_PLAN[shard]
    result = {"shard": shard, "track": "C_right_tail_veto", "sport": sport, "kind": kind, "shadow_only": sport in ("NCAAB", "NCAAF"),
              "candidates": [], "caveats": [], "banned_features_excluded": BANNED_FEATURES + ["CLA-093 feed_players (Dec 26 snapshot)", "ctg_team_2026-12-26 (Dec 26 snapshot)"]}
    df, notes = sport_frame(sport, include_prot_yes=False)
    result["caveats"] += notes
    if len(df) == 0:
        result["status"] = "no_data"
        return result
    if kind == "forward_only":
        df = df[df["source"].isin(["legs_all", "fs_forward"])].copy()
    df = attach_sport_features(df, sport, result)
    hist_mask_all = (df["split"] == "hist").to_numpy()
    fwd_mask_all = df["split"].isin(["forward", "latest_holdout"]).to_numpy()
    result["gid_overlap_train_forward"] = int(len(set(df.loc[hist_mask_all, "gid"].astype(str)) & set(df.loc[fwd_mask_all, "gid"].astype(str))))
    kinds = ["yes_breakout", "no_ceiling_veto"] if kind in ("both", "forward_only") else (["prot_floor_risk"] if kind == "prot_floor_risk" else [kind])
    cands = []
    missing = []
    for kd in kinds:
        if kd == "prot_floor_risk":
            m, n = segment_mask(df, sport, "prot_floor_yes")
            bm = np.asarray(m, bool)
        else:
            bm = base_masks_c(df, sport, kd)
        base = df[bm].copy()
        result[f"n_base_{kd}"] = int(len(base))
        if len(base) == 0:
            continue
        hm = (base["split"] == "hist").to_numpy()
        rules = feature_rules(base, [(c, "flag" if d == "low_flag" else d) for c, d in spec], hm)
        if kd == "prot_floor_risk":
            # co-star present = co_star_out_prev == 0
            rules = []
            if "co_star_out_prev" in base.columns:
                v = safe_num(base["co_star_out_prev"]).to_numpy(float)
                rules.append(("co_star_present_prev", np.isfinite(v) & (v == 0)))
                rules.append(("co_star_out_prev", np.isfinite(v) & (v >= 1)))
            rules += feature_rules(base, [("vret", "pos"), ("star_absent_prev_n", "low")], hm)
        for fname, fm in rules:
            if fm is None:
                missing.append(fname)
                continue
            label = f"{sport}_{kd}_{fname}"
            meta = {"filter": fname, "shard": shard}
            if kind == "forward_only":
                meta["forward_only_shard"] = True
            fwd_base = base[base["split"].isin(["forward", "latest_holdout"])]
            fmf = pd.Series(fm, index=base.index).loc[fwd_base.index].to_numpy()
            hist_base = base[base["split"] == "hist"]
            fmh = pd.Series(fm, index=base.index).loc[hist_base.index].to_numpy()
            fn = eval_veto if kd in ("no_ceiling_veto", "prot_floor_risk") else eval_breakout
            row = fn(fwd_base, fmf, label, sport, meta)
            if kd == "prot_floor_risk":
                row["kind"] = "prot_floor_risk"
            hrow = fn(hist_base, fmh, label + "|hist", sport, meta)
            row["hist"] = {k: hrow.get(k) for k in ("n_forward_rows", "effect", "t_game", "t_date")}
            if sport in ("MLB", "NCAAF"):
                row["not_promotable_reason"] = "no priced 2026-27 forward"
            cands.append(row)
    if sport == "NFL":
        pff = find_file("shadow_rows.jsonl")
        if pff is not None:
            s = read_jsonl(pff)
            result["pff_shadow_rows_descriptive"] = {"n": int(len(s)), "snapshot_dates": sorted(set(s.get("snapshot_date", pd.Series(dtype=str)).astype(str)))[:5],
                "rs_snap_jump": s["rs_snap_jump"].astype(str).value_counts().to_dict() if "rs_snap_jump" in s.columns else None,
                "leagues": s["league"].astype(str).value_counts().to_dict() if "league" in s.columns else None,
                "note": "CLA-092 PFF rows are 2026-12-26 shadow slate rows; descriptive only, not joined to settled legs"}
        if shard == 37:
            oc = nfl_team_out_counts()
            result["nfl_injuries_2026_team_out_counts"] = None if oc is None else {"n_team_weeks": int(len(oc)), "mean_out": float(oc["team_out_count"].mean()),
                "note": "weekly team Out counts available, but fs NFL legs carry no team/week key verified for join; descriptive only"}
    if sport == "NCAAF":
        pff = find_file("shadow_rows.jsonl")
        if pff is not None:
            s = read_jsonl(pff)
            result["pff_shadow_rows_descriptive"] = {"n": int(len(s)), "leagues": s["league"].astype(str).value_counts().to_dict() if "league" in s.columns else None}
    result["missing_or_unusable_features"] = missing
    result["candidates"] = cands
    result["status"] = "ok"
    return result

def run_coverage_audit(shard):
    result = {"shard": shard, "track": "C_feature_coverage_audit", "candidates": [], "caveats": []}
    cs = find_file("costar_features.parquet")
    bp = find_file("box_pg.parquet")
    audit = {}
    if cs is not None and bp is not None:
        c = pd.read_parquet(cs)
        b = pd.read_parquet(bp, columns=["gid", "pid", "season_label", "date_et", "name", "min", "played"])
        c["gid"] = c["gid"].astype(str); b["gid"] = b["gid"].astype(str)
        c["pid"] = c["pid"].astype(str); b["pid"] = b["pid"].astype(str)
        m = c.merge(b, on=["gid", "pid"], how="left")
        per = {}
        for s, sub in m.groupby("season_label"):
            per[str(s)] = {"rows": int(len(sub)),
                           "co_star_out_prev_mean": float(safe_num(sub["co_star_out_prev"]).mean()),
                           "co_star_out_prev_value_counts": {str(k): int(v) for k, v in sub["co_star_out_prev"].value_counts().head(6).items()},
                           "star_absent_prev_n_mean": float(safe_num(sub["star_absent_prev_n"]).mean()),
                           "star_absent_actual_mean_BANNED": float(safe_num(sub["star_absent_actual"]).mean()),
                           "corr_prev_vs_actual": float(safe_num(sub["co_star_out_prev"]).corr(safe_num(sub["star_absent_actual"]))),
                           "date_range": [str(sub["date_et"].min())[:10], str(sub["date_et"].max())[:10]]}
        audit["co_star_by_season"] = per
        # drift diagnostics: is the rise explained by season stage or by definition?
        m["month"] = m["date_et"].astype(str).str[:7]
        audit["co_star_by_month"] = {str(k): float(v) for k, v in m.groupby("month")["co_star_out_prev"].mean().items()}
        # within first 2 months of each season
        early = {}
        for s, sub in m.groupby("season_label"):
            months = sorted(sub["month"].unique())[:2]
            e = sub[sub["month"].isin(months)]
            early[str(s)] = {"months": months, "co_star_out_prev_mean": float(safe_num(e["co_star_out_prev"]).mean()), "rows": int(len(e))}
        audit["co_star_first_two_months_by_season"] = early
        # relation to star_absent_prev_n
        audit["co_star_rate_by_prev_n"] = {str(k): float(v) for k, v in m.groupby(safe_num(m["star_absent_prev_n"]).clip(upper=4))["co_star_out_prev"].mean().items()}
        agree = float((safe_num(m["co_star_out_prev"]) == (safe_num(m["star_absent_prev_n"]) > 0).astype(int)).mean())
        audit["share_costar_equals_prev_n_gt0"] = agree
    # match rates on legs
    by_gid, by_name, notes = nba_feature_table()
    df, n = sport_frame("NBA", include_prot_yes=False)
    if by_gid is not None and len(df):
        out, fc = attach_nba_features(df, by_gid, by_name)
        audit["nba_leg_match_rates"] = {str(s): {"n": int(len(x)), "match_rate": float(x["feat_match"].astype(bool).mean())} for s, x in out.groupby("source")}
        la = out[out["source"] == "legs_all"]
        if len(la):
            audit["legs_all_nba_gid_in_costar_rate"] = float(la["gid"].astype(str).isin(set(by_gid["gid"])).mean())
    # leakage checks
    staged = sorted(str(p.relative_to(IN)) for p in IN.rglob("*") if p.is_file())
    audit["staged_files"] = staged
    audit["leakage_checks"] = {
        "star_absent_actual_dropped_on_load": True,
        "cla093_feed_players_staged": any("feed_players" in s for s in staged),
        "ctg_team_snapshot_staged": any("ctg_team" in s for s in staged),
        "final_holdout_rows_excluded_from": HOLDOUT_START,
    }
    result["audit"] = audit
    result["status"] = "ok"
    return result

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", type=int, required=True)
    shard = ap.parse_args().shard
    try:
        if 0 <= shard <= 13:
            result = run_track_a(shard)
        elif 14 <= shard <= 27:
            result = run_track_b(shard)
        elif 28 <= shard <= 41:
            result = run_track_c(shard)
        else:
            result = {"shard": shard, "status": "bad_shard"}
    except Exception as e:
        result = {"shard": shard, "status": "error", "error": f"{type(e).__name__}: {e}", "traceback": traceback.format_exc()[-5000:]}
    result["elapsed_sec"] = round(time.time() - T0, 3)
    result["core_sports_only"] = True
    result["final_holdout_excluded"] = f"{HOLDOUT_START}..{HOLDOUT_END}"
    (OUT / "result.json").write_text(json.dumps(clean(result), default=str))
    print(json.dumps({"shard": shard, "status": result.get("status"), "elapsed_sec": result["elapsed_sec"],
                      "n_candidates": len(result.get("candidates") or []), "error": result.get("error")}))

if __name__ == "__main__":
    main()
