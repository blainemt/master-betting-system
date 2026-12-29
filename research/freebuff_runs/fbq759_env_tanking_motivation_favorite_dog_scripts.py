#!/usr/bin/env python3
"""FBQ-759: Tanking, Motivation & Favorite-vs-Underdog Scripts (NBA walk-forward).

Hypotheses:
  H1 Late-season poor-record teams shorten veteran 4Q minutes in close games;
     tank_vet_close interaction beats a season-wide tanking flag.
  H2 Early-season low-roster-continuity teams have larger favorite/underdog residuals.
  H3 Conversion slumps persist longer than volume slumps; separating them helps.
  H4 Underdogs that kept starters on court in prior close games sustain starter props.

Research only. Read-only SQLite (URI mode=ro), no bets/API/secrets/live wiring.
CoS-064 guardrails: real-vig consensus / real Kalshi asks only (translated_main_fair=0),
ET slate_date joins, full Dec-2026 F3 coverage gate, maker simulation diagnostic only.
"""
import os, sys, json, glob, math, time, re, unicodedata, hashlib, subprocess, sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import duckdb
from scipy.special import expit
from scipy.optimize import minimize

T0 = time.time()
STUDY = "FBQ-759"
HERE = "/workspace/master-betting/research/freebuff_runs"
ROOT = "/workspace/master-betting"
STEM = "fbq759_env_tanking_motivation_favorite_dog_scripts"
WORK = os.path.join(HERE, "_fbq759_work")
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
PREDS_CSV = os.path.join(HERE, STEM + "_preds.csv")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")

NBA_BASE = os.path.join(HERE, "fs_nba_base.parquet")
BOX_ALL = os.path.join(HERE, "fbq491_work/box_all.pkl")
NBA_BOX_RAW = os.path.join(ROOT, "data/raw/nba_v2/box")
NBA_PF = os.path.join(ROOT, "data/nba_factors/player_features.pkl")
PBP_SLIM_GLOB = os.path.join(ROOT, "data/nba_factors/summary_slim/*.json")
PBP_RAW_GLOB = os.path.join(ROOT, "data/raw/nba_v2/summary/*.json")
ODDS_DB = os.path.join(ROOT, "data/odds_hist.db")
QUOTE_GLOB = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
SHADOW = os.path.join(HERE, "fbq404_work/shadow_sim.parquet")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND = os.path.join(HERE, "blind_recompute.py")

ET = ZoneInfo("America/New_York")
SEED = 7592026
B_BOOT = int(os.environ.get("FBQ759_B", "2000"))
TAKER = 0.07
EDGE_MIN = 0.01
NOV_EXCL = {"2026-11-28", "2026-11-29"}
os.makedirs(WORK, exist_ok=True)


def log(msg):
    print(f"[FBQ-759 {time.time()-T0:7.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    return o


def logit_p(p, eps=1e-5):
    p = np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def fee_ceil(a, rate=TAKER):
    a = np.clip(np.asarray(a, dtype=float), 0.0, 1.0)
    return np.ceil(rate * a * (1.0 - a) * 100.0 - 1e-12) / 100.0


def logloss_vec(p, y):
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def fit_offset(Xtr, ytr, off, l2=25.0):
    X = np.asarray(Xtr, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    mu = np.zeros(X.shape[1])
    for j in range(X.shape[1]):
        v = X[:, j]
        fv = v[np.isfinite(v)]
        if len(fv):
            mu[j] = float(fv.mean())
    Xf = np.where(np.isnan(X), mu, X)
    sd = np.nanstd(Xf, axis=0)
    sd = np.where((sd > 0) & np.isfinite(sd), sd, 1.0)
    Z = (Xf - mu) / sd
    y = np.asarray(ytr, dtype=float)
    o = np.asarray(off, dtype=float)

    def f(w):
        z = Z @ w[:-1] + w[-1] + o
        return (np.logaddexp(0, z) - y * z).mean() + 0.5 * l2 * np.sum(w[:-1] ** 2) / len(y)

    def g(w):
        z = Z @ w[:-1] + w[-1] + o
        p = expit(z)
        e = (p - y) / len(y)
        gw = np.empty_like(w)
        gw[:-1] = Z.T @ e + l2 * w[:-1] / len(y)
        gw[-1] = e.sum()
        return gw

    r = minimize(f, np.zeros(Z.shape[1] + 1), jac=g, method="L-BFGS-B", options={"maxiter": 500})
    return r.x, mu, sd


def predict_offset(model, Xnew, off):
    w, mu, sd = model
    X = np.asarray(Xnew, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    Xf = np.where(np.isnan(X), mu, X)
    return expit(((Xf - mu) / sd) @ w[:-1] + w[-1] + np.asarray(off, dtype=float))


def _seed_label(label, seed0):
    h = int(hashlib.md5(str(label).encode()).hexdigest()[:8], 16)
    return (int(seed0) + h) % (2 ** 31 - 1)


def cluster_boot(delta, clusters, label="x", B=None):
    B = B_BOOT if B is None else B
    rng = np.random.default_rng(_seed_label(label, SEED))
    clusters = pd.Series(clusters).astype(str).values
    if len(delta) == 0:
        return [None, None], None
    uc, inv = np.unique(clusters, return_inverse=True)
    sums = np.bincount(inv, weights=np.asarray(delta, float))
    cnts = np.bincount(inv)
    n = len(uc)
    if n < 5:
        return [None, None], None
    idx = rng.integers(0, n, size=(B, n))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(np.mean(delta))
    p = np.mean(bs <= 0) if d0 >= 0 else np.mean(bs >= 0)
    p = min(1.0, 2 * float(p))
    return [float(lo), float(hi)], p


def cluster_boot_diff(vc, vv, cc, cv, label="x", B=None):
    """Cluster bootstrap for difference of two independent means (conv - vol)."""
    B = B_BOOT if B is None else B
    rng = np.random.default_rng(_seed_label(label, SEED))
    vc = np.asarray(vc, float); vv = np.asarray(vv, float)
    cc = pd.Series(cc).astype(str).values; cv = pd.Series(cv).astype(str).values
    if len(vc) == 0 or len(vv) == 0:
        return [None, None], None
    ucl = sorted(set(cc.tolist()) | set(cv.tolist()))
    if len(ucl) < 5:
        return [None, None], None
    cmap = {x: i for i, x in enumerate(ucl)}
    ncl = len(ucl)
    ic = np.array([cmap[x] for x in cc]); iv = np.array([cmap[x] for x in cv])
    sc = np.bincount(ic, weights=vc, minlength=ncl); nc = np.bincount(ic, minlength=ncl)
    sv = np.bincount(iv, weights=vv, minlength=ncl); nv = np.bincount(iv, minlength=ncl)
    idx = rng.integers(0, ncl, size=(B, ncl))
    bs = sc[idx].sum(1) / np.maximum(nc[idx].sum(1), 1) - sv[idx].sum(1) / np.maximum(nv[idx].sum(1), 1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(np.mean(vc) - np.mean(vv))
    p = np.mean(bs <= 0) if d0 >= 0 else np.mean(bs >= 0)
    p = min(1.0, 2 * float(p))
    return [float(lo), float(hi)], p


def bh_q(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v)))
                    for v in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        idx = order[rank - 1]
        val = min(prev, p[idx] * n / rank)
        q[idx] = val
        prev = val
    return q


def holm_adj(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v)))
                    for v in pvals], float)
    n = len(p)
    order = np.argsort(p)
    adj_sorted = np.empty(n)
    running = 0.0
    for rank in range(1, n + 1):
        idx = order[rank - 1]
        running = max(running, min(1.0, p[idx] * (n - rank + 1)))
        adj_sorted[rank - 1] = running
    adj = np.empty(n)
    adj[order] = adj_sorted
    return adj


def norm_name(s):
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+(jr|sr|ii|iii|iv|v)$", "", s.strip())
    return re.sub(r"\s+", " ", s)


def norm_team(s):
    if not isinstance(s, str):
        return ""
    s = s.upper().strip()
    alias = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "NO": "NOP", "UTAH": "UTA", "WSH": "WAS",
             "LA": "LAL", "LV": "VGK", "TB": "TBL", "SJ": "SJS", "NJ": "NJD",
             "LAR": "LA", "LAC": "LAC", "JAX": "JAX", "ARZ": "ARI"}
    return alias.get(s, s)


def _et_date_from_utc(series):
    dt = pd.to_datetime(series, utc=True, errors="coerce")
    return dt.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


def parse_minutes(s):
    try:
        s = str(s)
        if ":" in s:
            a, b = s.split(":")[:2]
            return float(a) + float(b) / 60.0
        return float(s)
    except Exception:
        return 0.0


def parse_split(v):
    try:
        a, b = str(v).split("-")[:2]
        return float(a), float(b)
    except Exception:
        return 0.0, 0.0


def untracked_path(p):
    """No-overwrite guard: never overwrite a git-tracked report/json."""
    rel = os.path.relpath(p, ROOT)
    try:
        r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", rel],
                           capture_output=True, text=True)
        if r.returncode == 0:
            b, e = os.path.splitext(p)
            for suf in ["_v2", "_v3", "_v4"]:
                q = b + suf + e
                r2 = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                                     os.path.relpath(q, ROOT)], capture_output=True, text=True)
                if r2.returncode != 0:
                    return q
            return b + "_vnew" + e
    except Exception:
        pass
    return p


def _parse_clock(s):
    try:
        s = str(s)
        if ":" in s:
            a, b = s.split(":")[:2]
            return float(a) * 60.0 + float(b)
        return float(s)
    except Exception:
        return None


def _play_elapsed(period, clock):
    rem = _parse_clock(clock)
    try:
        p = int(period)
    except Exception:
        p = 1
    if rem is None:
        return None
    if p <= 4:
        return (p - 1) * 720 + (720 - rem)
    return 2880 + (p - 5) * 300 + (300 - rem)


# ---------------------------------------------------------------------------
# Raw 2026-27 box JSON parser (adds games missing from box_all)
# ---------------------------------------------------------------------------
def parse_raw_boxes(known_gids):
    prows, trows = [], []
    seen = set()
    for f in sorted(glob.glob(os.path.join(NBA_BOX_RAW, "*.json"))):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid or gid in seen or gid in known_gids:
            continue
        seen.add(gid)
        try:
            date_et = datetime.fromisoformat(str(d.get("date")).replace("Z", "+00:00")).astimezone(ET).date().isoformat()
        except Exception:
            continue
        comp = ((d.get("header") or {}).get("competitions") or [{}])[0]
        comps = comp.get("competitors") or []
        if len(comps) < 2:
            continue
        info = []
        for c in comps:
            ab = norm_team((c.get("team") or {}).get("abbreviation", ""))
            ha = str(c.get("homeAway", "")).lower()
            sc = float(pd.to_numeric(c.get("score"), errors="coerce") or 0.0)
            ls = c.get("linescores") or []
            info.append({"ab": ab, "home": 1 if ha == "home" else 0, "score": sc,
                         "periods": len(ls) if ls else 4})
        if len(info) != 2:
            continue
        for i in range(2):
            other = info[1 - i]
            trows.append({"gid": gid, "date": date_et, "season": "2026-27", "team": info[i]["ab"],
                          "opp": other["ab"], "home": info[i]["home"], "pts": info[i]["score"],
                          "opp_pts": other["score"], "periods": info[i]["periods"]})
        for pb in d.get("players") or []:
            ab = norm_team((pb.get("team") or {}).get("abbreviation", ""))
            opp = next((x["ab"] for x in info if x["ab"] != ab), "")
            st = None
            for cand in pb.get("statistics") or []:
                if "points" in (cand.get("keys") or []):
                    st = cand
                    break
            if st is None:
                continue
            keys = st.get("keys") or []
            ix = {k: i for i, k in enumerate(keys)}
            for a in st.get("athletes") or []:
                if a.get("didNotPlay"):
                    continue
                vals = a.get("stats") or []
                if len(vals) < len(keys) or not vals:
                    continue
                ath = a.get("athlete") or {}
                name = ath.get("displayName")
                pid = str(ath.get("id", ""))
                if not name or not pid:
                    continue

                def num(key):
                    try:
                        return float(vals[ix[key]])
                    except Exception:
                        return 0.0

                minutes = parse_minutes(vals[ix["minutes"]]) if "minutes" in ix else 0.0
                tpm, tpa = parse_split(vals[ix["threePointFieldGoalsMade-threePointFieldGoalsAttempted"]]) if "threePointFieldGoalsMade-threePointFieldGoalsAttempted" in ix else (0.0, 0.0)
                fgm, fga = parse_split(vals[ix["fieldGoalsMade-fieldGoalsAttempted"]]) if "fieldGoalsMade-fieldGoalsAttempted" in ix else (0.0, 0.0)
                ftm, fta = parse_split(vals[ix["freeThrowsMade-freeThrowsAttempted"]]) if "freeThrowsMade-freeThrowsAttempted" in ix else (0.0, 0.0)
                prows.append({
                    "season": "2026-27", "gid": gid, "date": date_et, "pid": pid,
                    "name": name, "team": ab, "opp": opp, "starter": int(bool(a.get("starter"))),
                    "dnp": 0, "min": minutes, "pts": num("points") if "points" in ix else 0.0,
                    "reb": num("rebounds") if "rebounds" in ix else 0.0,
                    "ast": num("assists") if "assists" in ix else 0.0,
                    "tpm": tpm, "fgm": fgm, "fga": fga, "tpa": tpa,
                    "ftm": ftm, "fta": fta,
                    "tov": num("turnovers") if "turnovers" in ix else 0.0,
                    "stl": num("steals") if "steals" in ix else 0.0,
                    "blk": num("blocks") if "blocks" in ix else 0.0,
                    "oreb": num("offensiveRebounds") if "offensiveRebounds" in ix else 0.0,
                    "dreb": num("defensiveRebounds") if "defensiveRebounds" in ix else 0.0,
                    "pf": num("fouls") if "fouls" in ix else 0.0,
                })
    return pd.DataFrame(trows), pd.DataFrame(prows)


def load_box_and_home():
    log("load box_all + raw 2026-27 boxes")
    bx = pd.read_pickle(BOX_ALL)
    bx = bx[bx["season_label"].isin(["2023-24", "2024-25", "2025-26", "2026-27"])].copy()
    bx = bx.rename(columns={"season_label": "season", "date_et": "date"})
    bx["pid"] = bx["pid"].astype(str)
    bx["gid"] = bx["gid"].astype(str)
    bx["team"] = bx["team"].map(norm_team)
    bx["opp"] = bx["opp"].map(norm_team)
    bx["date"] = bx["date"].astype(str).str[:10]
    for c in ["min", "pts", "reb", "ast", "tpm", "fgm", "fga", "tpa", "ftm", "fta",
              "oreb", "dreb", "pf", "tov", "stl", "blk", "starter", "dnp"]:
        bx[c] = pd.to_numeric(bx[c], errors="coerce").fillna(0.0)
    known = set(bx["gid"].astype(str))
    raw_tg, raw_pg = parse_raw_boxes(known)
    if len(raw_pg):
        raw_pg["season"] = "2026-27"
        raw_pg["date"] = raw_pg["date"].astype(str).str[:10]
        raw_pg["pid"] = raw_pg["pid"].astype(str)
        raw_pg["gid"] = raw_pg["gid"].astype(str)
        raw_pg["team"] = raw_pg["team"].map(norm_team)
        raw_pg["opp"] = raw_pg["opp"].map(norm_team)
        cols = [c for c in bx.columns if c in raw_pg.columns]
        bx = pd.concat([bx[cols], raw_pg[cols]], ignore_index=True)
    bx = bx.drop_duplicates(["gid", "pid", "team"], keep="first").reset_index(drop=True)
    log(f"box rows={len(bx)} seasons={bx['season'].value_counts().sort_index().to_dict()} "
        f"raw_new_games={raw_tg['gid'].nunique() if len(raw_tg) else 0}")
    # home map
    gid_home = {}
    try:
        hb = pd.read_parquet(NBA_BASE, columns=["gid", "season", "h", "home"])
        hb = hb[hb["home"] == 1].drop_duplicates("gid")
        for r in hb.itertuples(index=False):
            gid_home[str(r.gid)] = norm_team(str(r.h))
    except Exception:
        pass
    if len(raw_tg):
        for r in raw_tg.itertuples(index=False):
            if int(r.home) == 1:
                gid_home[str(r.gid)] = norm_team(str(r.team))
    return bx, gid_home


def build_team_features(bx, gid_home):
    log("build team features")
    p = bx[(bx["min"] > 0) & (bx["dnp"] == 0)].copy()
    agg = p.groupby(["season", "gid", "team"], as_index=False).agg(
        date=("date", "first"), opp=("opp", "first"), pts=("pts", "sum"), fgm=("fgm", "sum"),
        fga=("fga", "sum"), tpm=("tpm", "sum"), tpa=("tpa", "sum"), fta=("fta", "sum"),
        ftm=("ftm", "sum"), ast=("ast", "sum"), tov=("tov", "sum"), pf=("pf", "sum"),
        oreb=("oreb", "sum"), dreb=("dreb", "sum"), min_sum=("min", "sum"))
    st = p[p["starter"] == 1].groupby(["gid", "team"], as_index=False)["min"].sum().rename(columns={"min": "starter_min"})
    agg = agg.merge(st, on=["gid", "team"], how="left")
    agg["starter_min"] = agg["starter_min"].fillna(agg["min_sum"] * 0.8)
    agg["bench_min"] = (agg["min_sum"] - agg["starter_min"]).clip(lower=0)
    agg["home"] = [1 if gid_home.get(str(g), "") == t else 0 for g, t in zip(agg["gid"], agg["team"])]
    agg["margin"] = agg["pts"] - agg["pts"].groupby(agg["gid"]).transform("sum") + agg["pts"]
    # opponent points / totals
    tot = agg[["gid", "team", "pts", "reb_team", "ast_team", "tpm_team"]].copy() if "reb_team" in agg else None
    # compute team totals for reb, ast, tpm (already ast,tpm; reb from box)
    rb = p.groupby(["gid", "team"], as_index=False).agg(reb=("reb", "sum"))
    agg = agg.merge(rb, on=["gid", "team"], how="left")
    tt = agg[["gid", "team", "pts", "reb", "ast", "tpm"]].copy()
    tt = tt.rename(columns={"team": "opp", "pts": "opp_pts", "reb": "opp_reb", "ast": "opp_ast", "tpm": "opp_tpm"})
    agg = agg.merge(tt, on=["gid", "opp"], how="left")
    agg["margin"] = agg["pts"] - agg["opp_pts"]
    agg["win"] = (agg["margin"] > 0).astype(float)
    agg["close_game"] = (agg["margin"].abs() <= 5).astype(float)
    agg["bench_share"] = agg["bench_min"] / agg["min_sum"].replace(0, np.nan)
    agg["tpa_rate"] = agg["tpa"] / agg["fga"].replace(0, np.nan)
    # allowed stats: opponent scoring/reb/ast/tpm in team's games
    agg["allowed_pts"] = agg["opp_pts"]
    agg["allowed_reb"] = agg["opp_reb"]
    agg["allowed_ast"] = agg["opp_ast"]
    agg["allowed_tpm"] = agg["opp_tpm"]
    agg = agg.sort_values(["season", "team", "date", "gid"]).reset_index(drop=True)

    def prior_roll(col, win=10, minp=2):
        s = pd.to_numeric(agg[col], errors="coerce")
        sh = s.groupby([agg["season"], agg["team"]]).shift(1)
        r = sh.groupby([agg["season"], agg["team"]]).rolling(win, min_periods=minp).mean()
        return r.reset_index(level=[0, 1], drop=True).reindex(agg.index)

    grp = agg.groupby(["season", "team"], sort=False)
    agg["tgi"] = grp.cumcount()
    agg["prior_gp"] = agg["tgi"].astype(float)
    prior_win = grp["win"].cumsum() - agg["win"]
    agg["prior_winpct"] = prior_win / agg["prior_gp"].replace(0, np.nan)
    agg["prior_close_rate"] = prior_roll("close_game", 10, 2)
    agg["prior_bench_share"] = prior_roll("bench_share", 10, 2)
    agg["prior_3pa_rate"] = prior_roll("tpa_rate", 10, 2)
    agg["prior_team_margin"] = prior_roll("margin", 10, 2)
    agg["prior_pace"] = prior_roll("pts", 10, 2) + prior_roll("opp_pts", 10, 2)
    agg["prior_foul_rate"] = prior_roll("pf", 10, 2)
    agg["def_allowed_pts_prior"] = prior_roll("allowed_pts", 10, 2)
    agg["def_allowed_reb_prior"] = prior_roll("allowed_reb", 10, 2)
    agg["def_allowed_ast_prior"] = prior_roll("allowed_ast", 10, 2)
    agg["def_allowed_tpm_prior"] = prior_roll("allowed_tpm", 10, 2)
    # prior starter minutes in close games (box proxy for H4)
    csm = pd.to_numeric(agg["starter_min"], errors="coerce").where(agg["close_game"] == 1)
    csm_sh = csm.groupby([agg["season"], agg["team"]]).shift(1)
    r = csm_sh.groupby([agg["season"], agg["team"]]).rolling(10, min_periods=1).mean()
    agg["prior_close_starter_min"] = r.reset_index(level=[0, 1], drop=True).reindex(agg.index)
    fallback = prior_roll("starter_min", 10, 2)
    agg["prior_close_starter_min"] = agg["prior_close_starter_min"].fillna(fallback)
    # rest / b2b / games_last7
    rest, b2b, tif, g7 = [], [], [], []
    for _, sub in agg.groupby(["season", "team"], sort=False):
        dts = pd.to_datetime(sub["date"]).to_list()
        for k, dt in enumerate(dts):
            if k == 0:
                rest.append(-1.0); b2b.append(0.0); tif.append(0.0); g7.append(0.0)
                continue
            dd = (dt - dts[k - 1]).days
            rest.append(float(dd - 1))
            b2b.append(1.0 if dd <= 1 else 0.0)
            recent3 = [x for x in dts[max(0, k - 5):k] if (dt - x).days <= 3]
            tif.append(1.0 if len(recent3) >= 2 else 0.0)
            recent7 = [x for x in dts[max(0, k - 10):k] if (dt - x).days <= 7]
            g7.append(float(len(recent7)))
    # align lists in agg order (agg sorted by season,team,date,gid; groupby preserves order)
    agg["rest_days"] = rest
    agg["b2b"] = b2b
    agg["three_in_four"] = tif
    agg["games_last7"] = g7
    agg["late_season"] = (agg["tgi"] >= 67).astype(float)
    agg["tank_flag"] = ((agg["late_season"] == 1) & (agg["prior_winpct"].fillna(0.5) <= 0.40)).astype(float)
    agg["early_season"] = (agg["tgi"] <= 20).astype(float)
    # causal roster continuity
    prior_min_map = {}
    for (s, t), sub in p.groupby(["season", "team"], sort=False):
        prior_min_map[(s, t)] = sub.groupby("pid")["min"].sum().to_dict()
    prev_season = {"2024-25": "2023-24", "2025-26": "2024-25", "2026-27": "2025-26"}
    pids_by_gid_team = {}
    for (g, t), sub in p.groupby(["gid", "team"], sort=False):
        pids_by_gid_team[(str(g), t)] = set(sub["pid"].astype(str))
    cont = np.full(len(agg), np.nan)
    for (s, t), idx in agg.groupby(["season", "team"], sort=False).groups.items():
        ps = prev_season.get(s)
        if ps is None:
            continue
        pm = prior_min_map.get((ps, t), {})
        total_prior = sum(pm.values())
        if total_prior <= 0:
            continue
        seen = set()
        idxs = list(idx)
        for i in idxs:
            gid = str(agg.at[i, "gid"])
            seen |= pids_by_gid_team.get((gid, t), set())
            returning = sum(pm.get(pid, 0.0) for pid in seen)
            cont[agg.index.get_loc(i)] = returning / total_prior
    agg["roster_continuity"] = cont
    # opponent prior features merged (for favorite proxy and opponent defense)
    opp_cols = ["gid", "team", "prior_winpct", "prior_team_margin", "prior_close_rate",
                "prior_bench_share", "prior_3pa_rate", "def_allowed_pts_prior",
                "def_allowed_reb_prior", "def_allowed_ast_prior", "def_allowed_tpm_prior",
                "prior_foul_rate"]
    ov = agg[opp_cols].rename(columns={c: "opp_" + c for c in opp_cols if c not in ("gid", "team")})
    ov = ov.rename(columns={"team": "opp"})
    agg = agg.merge(ov, on=["gid", "opp"], how="left")
    log(f"team features rows={len(agg)} seasons={agg['season'].value_counts().sort_index().to_dict()} "
        f"cont_nonnull={agg['roster_continuity'].notna().mean():.3f}")
    return agg


def build_player_features(bx, dob_map):
    log("build player causal features")
    p = bx[(bx["min"] > 0) & (bx["dnp"] == 0)].copy()
    p = p.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    for c in ["min", "pts", "reb", "ast", "tpm", "fgm", "fga", "tpm", "tpa", "ftm", "fta",
              "oreb", "dreb", "pf", "tov", "starter"]:
        p[c] = pd.to_numeric(p[c], errors="coerce").fillna(0.0)
    p["fg2m"] = (p["fgm"] - p["tpm"]).clip(lower=0)
    p["fg2a"] = (p["fga"] - p["tpa"]).clip(lower=0)
    p["fg_pct"] = np.where(p["fga"] > 0, p["fgm"] / p["fga"], np.nan)
    p["tp_pct"] = np.where(p["tpa"] > 0, p["tpm"] / p["tpa"], np.nan)
    p["ft_pct"] = np.where(p["fta"] > 0, p["ftm"] / p["fta"], np.nan)
    for s in ["pts", "reb", "ast", "tpm"]:
        p[f"{s}_rate36"] = np.where(p["min"] > 0, p[s] / p["min"] * 36.0, np.nan)
    p["pf36"] = np.where(p["min"] > 0, p["pf"] / p["min"] * 36.0, np.nan)

    g = p.groupby("pid", sort=False)

    def prior_mean(col, win=10, minp=2):
        s = pd.to_numeric(p[col], errors="coerce")
        sh = s.groupby(p["pid"]).shift(1)
        r = sh.groupby(p["pid"]).rolling(win, min_periods=minp).mean()
        return r.reset_index(level=0, drop=True).reindex(p.index)

    def prior_std(col, win=10, minp=2):
        s = pd.to_numeric(p[col], errors="coerce")
        sh = s.groupby(p["pid"]).shift(1)
        r = sh.groupby(p["pid"]).rolling(win, min_periods=minp).std()
        return r.reset_index(level=0, drop=True).reindex(p.index)

    def prior_sum(col):
        return p.groupby("pid")[col].cumsum() - p[col]

    def last(col):
        return p.groupby("pid")[col].shift(1)

    feats = {}
    for c in ["min", "pts", "reb", "ast", "tpm", "fga", "tpa", "fta", "fg_pct", "tp_pct",
              "pts_rate36", "reb_rate36", "ast_rate36", "tpm_rate36", "pf36"]:
        feats["prior_mean_" + c] = prior_mean(c, 10, 2)
        feats["prior_std_" + c] = prior_std(c, 10, 2)
    # prior min pct and starter rate
    for thr in [24, 20]:
        ind = (p["min"] >= thr).astype(float)
        sh = ind.groupby(p["pid"]).shift(1)
        r = sh.groupby(p["pid"]).rolling(10, min_periods=2).mean()
        feats[f"prior_pct_min{thr}"] = r.reset_index(level=0, drop=True).reindex(p.index)
    st = p["starter"].astype(float)
    sh = st.groupby(p["pid"]).shift(1)
    r = sh.groupby(p["pid"]).rolling(5, min_periods=1).mean()
    feats["starter_rate5"] = r.reset_index(level=0, drop=True).reindex(p.index)
    # career smoothed shooting percentages
    n_fg2a, n_fg2m = prior_sum("fg2a"), prior_sum("fg2m")
    n_tpa, n_tpm = prior_sum("tpa"), prior_sum("tpm")
    n_fta, n_ftm = prior_sum("fta"), prior_sum("ftm")
    feats["prior_fg2_pct"] = (n_fg2m + 8 * 0.50) / (n_fg2a + 8)
    feats["prior_fg3_pct"] = (n_tpm + 4 * 0.35) / (n_tpa + 4)
    feats["prior_ft_pct"] = (n_ftm + 5 * 0.77) / (n_fta + 5)
    # last game raw values
    for c in ["min", "pts", "reb", "ast", "tpm", "fgm", "fga", "tpa", "fta", "ftm", "fg_pct",
              "tp_pct", "reb_rate36", "ast_rate36", "pf36"]:
        feats["last_" + c] = last(c)
    for k, v in feats.items():
        p[k] = v
    # xpts / hidden luck
    p["xpts_last"] = (2.0 * (p["last_fga"] - p["last_tpa"]).clip(lower=0) * p["prior_fg2_pct"]
                      + 3.0 * p["last_tpa"] * p["prior_fg3_pct"]
                      + p["last_fta"] * p["prior_ft_pct"])
    p["pts_luck_last"] = p["last_pts"] - p["xpts_last"]
    p["tpm_x_last"] = p["last_tpa"] * p["prior_fg3_pct"]
    p["tpm_luck_last"] = p["last_tpm"] - p["tpm_x_last"]
    for c in ["pts_luck_last", "tpm_luck_last", "xpts_last"]:
        s = p[c].groupby(p["pid"]).shift(1)
        r = s.groupby(p["pid"]).rolling(5, min_periods=2).mean()
        p[c.replace("_last", "_prior5")] = r.reset_index(level=0, drop=True).reindex(p.index)
    p["diet_3pa_last"] = np.where(p["last_fga"] > 0, p["last_tpa"] / (p["last_fga"] + 1e-6), np.nan)
    for w in [5, 15]:
        s = p["diet_3pa_last"].groupby(p["pid"]).shift(1)
        r = s.groupby(p["pid"]).rolling(w, min_periods=2).mean()
        p[f"diet_3pa_prior{w}"] = r.reset_index(level=0, drop=True).reindex(p.index)
    p["diet_shift"] = p["diet_3pa_prior5"] - p["diet_3pa_prior15"]
    # age / veteran
    p["dob"] = p["pid"].map(dob_map)
    p["age"] = (pd.to_datetime(p["date"]) - pd.to_datetime(p["dob"])).dt.days / 365.25
    p["vet"] = (pd.to_numeric(p["age"], errors="coerce") >= 30).astype(float)
    p["star"] = (pd.to_numeric(p["prior_mean_min"], errors="coerce") >= 30).astype(float)
    p["is_starter_prior"] = (pd.to_numeric(p["starter_rate5"], errors="coerce").fillna(0.0) >= 0.5).astype(float)
    # common table
    common_cols = ["season", "gid", "date", "pid", "team", "opp", "min", "starter",
                   "prior_mean_min", "prior_std_min", "prior_pct_min24", "prior_pct_min20",
                   "prior_mean_pts", "prior_std_pts", "prior_mean_reb", "prior_std_reb",
                   "prior_mean_ast", "prior_std_ast", "prior_mean_tpm", "prior_std_tpm",
                   "prior_fg2_pct", "prior_fg3_pct", "prior_ft_pct", "starter_rate5",
                   "is_starter_prior", "star", "vet", "age", "last_min",
                   "pts_luck_prior5", "tpm_luck_prior5", "xpts_prior5",
                   "diet_3pa_prior5", "diet_3pa_prior15", "diet_shift",
                   "prior_mean_pf36", "last_pf36",
                   "prior_mean_fga", "prior_std_fga", "prior_mean_tpa", "prior_std_tpa",
                   "prior_mean_fg_pct", "prior_std_fg_pct", "prior_mean_tp_pct", "prior_std_tp_pct",
                   "prior_mean_pts_rate36", "prior_std_pts_rate36",
                   "prior_mean_reb_rate36", "prior_std_reb_rate36",
                   "prior_mean_ast_rate36", "prior_std_ast_rate36",
                   "last_pts", "last_reb", "last_ast", "last_tpm", "last_fga", "last_fgm",
                   "last_tpa", "last_tpm", "last_fg_pct", "last_tp_pct", "last_reb_rate36",
                   "last_ast_rate36", "last_pts_rate36"]
    common_cols = list(dict.fromkeys([c for c in common_cols if c in p.columns]))
    common = p[common_cols].copy()
    # stat-specific long table
    long_parts = []
    stat_specs = {
        "pts": ("fga", "fg_pct", "pts", "pts_rate36"),
        "tpm": ("tpa", "tp_pct", "tpm", "tpm_rate36"),
        "reb": ("min", None, "reb", "reb_rate36"),
        "ast": ("min", None, "ast", "ast_rate36"),
    }
    for stat, (vol_col, conv_col, stat_col, rate_col) in stat_specs.items():
        d = p[["season", "gid", "date", "pid", "stat_dummy" if False else "team", "min",
               "starter", "is_starter_prior", "vet", "age", "last_min", stat_col]].copy()
        d["stat"] = stat
        # stat prior mean/sd and z
        d["prior_stat_mean"] = p[f"prior_mean_{stat_col}"]
        d["prior_stat_sd"] = p[f"prior_std_{stat_col}"]
        sd_safe = pd.to_numeric(d["prior_stat_sd"], errors="coerce").replace(0, np.nan)
        d["stat_z"] = (pd.to_numeric(p[stat_col], errors="coerce") - d["prior_stat_mean"]) / sd_safe
        d["cv"] = sd_safe / pd.to_numeric(d["prior_stat_mean"], errors="coerce").replace(0, np.nan)
        if conv_col is None:
            # reb/ast: volume = minutes, conversion = rate36
            vol_prior_mean = p["prior_mean_min"]
            vol_prior_sd = p["prior_std_min"].replace(0, np.nan)
            vol_last = p["last_min"]
            d["vol_z"] = (vol_last - vol_prior_mean) / vol_prior_sd
            conv_prior_mean = p[f"prior_mean_{rate_col}"]
            conv_prior_sd = p[f"prior_std_{rate_col}"].replace(0, np.nan)
            conv_last = p[f"last_{rate_col}"]
            d["conv_z"] = (conv_last - conv_prior_mean) / conv_prior_sd
        elif stat == "pts":
            vol_prior_mean = p["prior_mean_fga"]
            vol_prior_sd = p["prior_std_fga"].replace(0, np.nan)
            vol_last = p["last_fga"]
            d["vol_z"] = (vol_last - vol_prior_mean) / vol_prior_sd
            conv_prior_mean = p["prior_mean_fg_pct"]
            conv_prior_sd = p["prior_std_fg_pct"].replace(0, np.nan).clip(lower=0.08)
            conv_last = p["last_fg_pct"]
            d["conv_z"] = (conv_last - conv_prior_mean) / conv_prior_sd
        else:  # tpm
            vol_prior_mean = p["prior_mean_tpa"]
            vol_prior_sd = p["prior_std_tpa"].replace(0, np.nan)
            vol_last = p["last_tpa"]
            d["vol_z"] = (vol_last - vol_prior_mean) / vol_prior_sd
            conv_prior_mean = p["prior_mean_tp_pct"]
            conv_prior_sd = p["prior_std_tp_pct"].replace(0, np.nan).clip(lower=0.12)
            conv_last = p["last_tp_pct"]
            d["conv_z"] = (conv_last - conv_prior_mean) / conv_prior_sd
        d["vol_slump"] = (d["vol_z"] <= -0.8).astype(float)
        d["conv_slump"] = (d["conv_z"] <= -0.8).astype(float)
        # prior-game flags/streaks (shift within pid+stat)
        d = d.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
        d["vol_slump_prior"] = d.groupby("pid")["vol_slump"].shift(1)
        d["conv_slump_prior"] = d.groupby("pid")["conv_slump"].shift(1)
        tmp = pd.DataFrame({"flag": d["vol_slump"].astype(int), "pid": d["pid"]})
        tmp["chg"] = tmp["flag"] != tmp.groupby("pid")["flag"].shift(1)
        tmp["blk"] = tmp.groupby("pid")["chg"].cumsum()
        tmp["streak"] = tmp["flag"] * (tmp.groupby(["pid", "blk"]).cumcount() + 1)
        d["vol_slump_streak"] = tmp.groupby("pid")["streak"].shift(1).fillna(0.0).values
        tmp = pd.DataFrame({"flag": d["conv_slump"].astype(int), "pid": d["pid"]})
        tmp["chg"] = tmp["flag"] != tmp.groupby("pid")["flag"].shift(1)
        tmp["blk"] = tmp.groupby("pid")["chg"].cumsum()
        tmp["streak"] = tmp["flag"] * (tmp.groupby(["pid", "blk"]).cumcount() + 1)
        d["conv_slump_streak"] = tmp.groupby("pid")["streak"].shift(1).fillna(0.0).values
        d["conv_minus_vol_streak"] = d["conv_slump_streak"] - d["vol_slump_streak"]
        d["slump_sep"] = d["conv_slump_prior"] - d["vol_slump_prior"]
        long_parts.append(d[["season", "gid", "date", "pid", "stat", "prior_stat_mean",
                             "prior_stat_sd", "cv", "stat_z", "vol_z", "conv_z",
                             "vol_slump", "conv_slump", "vol_slump_prior", "conv_slump_prior",
                             "vol_slump_streak", "conv_slump_streak",
                             "conv_minus_vol_streak", "slump_sep"]])
    pstat = pd.concat(long_parts, ignore_index=True)
    log(f"player features common={len(common)} pstat={len(pstat)} "
        f"vol_slump_prior_rate={pstat['vol_slump_prior'].mean():.3f} "
        f"conv_slump_prior_rate={pstat['conv_slump_prior'].mean():.3f}")
    return common, pstat


# ---------------------------------------------------------------------------
# PBP 4Q close-game rotation metrics (2025-26 slim + 2026-27 raw)
# ---------------------------------------------------------------------------
def parse_pbp_metrics(bx, dob_map, gid_season):
    log("parse PBP Q4 close-game rotations (slim 2025-26 + raw 2026-27)")
    cache_t = os.path.join(WORK, "cache_pbp_team.parquet")
    cache_p = os.path.join(WORK, "cache_pbp_player.parquet")
    if os.environ.get("FBQ759_USE_CACHE", "1") == "1" and os.path.exists(cache_t) and os.path.exists(cache_p):
        return pd.read_parquet(cache_t), pd.read_parquet(cache_p)
    p = bx[(bx["min"] > 0) & (bx["dnp"] == 0)].copy()
    starters, played, vet_map = {}, {}, {}
    for r in p.itertuples(index=False):
        key = (str(r.gid), str(r.team))
        pid = str(r.pid)
        played.setdefault(key, []).append(pid)
        if int(r.starter) == 1:
            starters.setdefault(key, set()).add(pid)
        dob = dob_map.get(pid)
        if dob:
            try:
                age = (pd.Timestamp(str(r.date)) - pd.Timestamp(str(dob)[:10])).days / 365.25
            except Exception:
                age = np.nan
        else:
            age = np.nan
        vet_map[(str(r.gid), pid)] = 1.0 if (np.isfinite(age) and age >= 30) else 0.0
    files = [(f, "slim") for f in sorted(glob.glob(PBP_SLIM_GLOB))]
    files += [(f, "raw") for f in sorted(glob.glob(PBP_RAW_GLOB))]
    seen = set()
    team_rows, player_rows = [], []
    n_ok = 0
    for path, kind in files:
        try:
            d = json.load(open(path))
        except Exception:
            continue
        if kind == "slim":
            gid = str(d.get("id", ""))
            date_raw = d.get("date")
            tmap = {}
            for c in d.get("competitors") or []:
                if c.get("id") is not None and c.get("abbr"):
                    tmap[str(c["id"])] = norm_team(str(c["abbr"]))
            plays = d.get("plays") or []
        else:
            hdr = d.get("header") or {}
            gid = str(hdr.get("id", ""))
            comp = ((hdr.get("competitions") or [{}])[0])
            date_raw = comp.get("date")
            tmap = {}
            for c in comp.get("competitors") or []:
                tm = c.get("team") or {}
                if tm.get("id") is not None and tm.get("abbreviation"):
                    tmap[str(tm["id"])] = norm_team(str(tm["abbreviation"]))
            plays = d.get("plays") or []
        if not gid or gid in seen or not tmap or not plays:
            continue
        if any(not starters.get((gid, t)) for t in tmap.values()):
            continue
        try:
            date_et = pd.to_datetime(date_raw, utc=True).tz_convert(ET).strftime("%Y-%m-%d")
        except Exception:
            continue
        if not date_et:
            continue
        season = gid_season.get(gid, "")
        if season not in ("2025-26", "2026-27"):
            continue
        seen.add(gid)
        n_ok += 1
        teams = list(set(tmap.values()))
        oncourt = {t: set(starters.get((gid, t), set())) for t in teams}
        q4_s, q4c_s, q4l6_s = {}, {}, {}
        for t in teams:
            for pid in played.get((gid, t), []):
                q4_s[pid] = 0.0; q4c_s[pid] = 0.0; q4l6_s[pid] = 0.0
        prev_elapsed = 0.0
        prev_p, prev_h, prev_a = 1, 0, 0
        close_dur = {t: 0.0 for t in teams}
        for pl in plays:
            if kind == "slim":
                pno = pl.get("p")
                clk = pl.get("c")
                typ = str(pl.get("t", ""))
                tid = str(pl.get("tm", ""))
                ha = pl.get("h"); aa = pl.get("a")
                ath = pl.get("ath") or []
                in_pid = str(ath[0]) if len(ath) > 0 and ath[0] is not None else ""
                out_pid = str(ath[1]) if len(ath) > 1 and ath[1] is not None else ""
            else:
                per = pl.get("period") or {}
                clk_d = pl.get("clock") or {}
                pno = per.get("number") if isinstance(per, dict) else per
                clk = clk_d.get("displayValue") if isinstance(clk_d, dict) else clk_d
                typ = str((pl.get("type") or {}).get("text", "") or pl.get("shortDescription", ""))
                tm = pl.get("team")
                tid = str((tm or {}).get("id", "") if isinstance(tm, dict) else (tm or ""))
                ha = pl.get("homeScore"); aa = pl.get("awayScore")
                parts = pl.get("participants") or []

                def _ath(x):
                    if isinstance(x, dict):
                        return str((x.get("athlete") or {}).get("id", "") or "")
                    return str(x) if x is not None else ""

                in_pid = _ath(parts[0]) if len(parts) > 0 else ""
                out_pid = _ath(parts[1]) if len(parts) > 1 else ""
            try:
                pno_i = int(pno)
            except Exception:
                pno_i = prev_p
            elapsed = _play_elapsed(pno_i, clk)
            if elapsed is None:
                continue
            try:
                h = float(ha) if ha is not None else prev_h
                a = float(aa) if aa is not None else prev_a
            except Exception:
                h, a = prev_h, prev_a
            if elapsed > prev_elapsed and prev_p == 4:
                lo = max(prev_elapsed, 2160.0)
                hi = min(elapsed, 2880.0)
                if hi > lo:
                    dt = hi - lo
                    close = abs(prev_h - prev_a) <= 8.0
                    last6 = lo >= 2520.0
                    for t, plist in oncourt.items():
                        for pid in plist:
                            if pid in q4_s:
                                q4_s[pid] += dt
                                if close:
                                    q4c_s[pid] += dt
                                    if last6:
                                        q4l6_s[pid] += dt
                        if close:
                            close_dur[t] += dt
            if typ == "Substitution":
                t = tmap.get(tid)
                if t:
                    if out_pid:
                        oncourt[t].discard(out_pid)
                    if in_pid:
                        oncourt[t].add(in_pid)
            prev_elapsed = elapsed; prev_p = pno_i; prev_h = h; prev_a = a
        # player + team rows
        for t in teams:
            plist = played.get((gid, t), [])
            total_s = sum(q4c_s.get(pid, 0.0) for pid in plist)
            starter_s = sum(q4c_s.get(pid, 0.0) for pid in plist if pid in starters.get((gid, t), set()))
            vet_s = sum(q4c_s.get(pid, 0.0) for pid in plist if vet_map.get((gid, pid), 0.0) == 1.0)
            team_rows.append({
                "gid": gid, "date": date_et, "season": season, "team": t,
                "q4_close_dur_min": close_dur[t] / 60.0,
                "q4_starter_share": starter_s / total_s if total_s > 0 else np.nan,
                "q4_vet_share": vet_s / total_s if total_s > 0 else np.nan,
                "q4_starter_close_min": starter_s / 60.0,
                "q4_vet_close_min": vet_s / 60.0,
            })
            for pid in plist:
                player_rows.append({
                    "gid": gid, "date": date_et, "season": season, "team": t, "pid": pid,
                    "q4_secs": q4_s.get(pid, 0.0) / 60.0,
                    "q4_close_min": q4c_s.get(pid, 0.0) / 60.0,
                    "q4_last6_close_min": q4l6_s.get(pid, 0.0) / 60.0,
                    "starter": 1 if pid in starters.get((gid, t), set()) else 0,
                    "vet": vet_map.get((gid, pid), 0.0),
                })
    pbp_team = pd.DataFrame(team_rows)
    pbp_player = pd.DataFrame(player_rows)
    if len(pbp_team):
        pbp_team = pbp_team.drop_duplicates(["gid", "team"]).reset_index(drop=True)
        # causal prior rolling team PBP features
        pbp_team = pbp_team.sort_values(["season", "team", "date", "gid"]).reset_index(drop=True)
        for col, out in [("q4_starter_share", "pbp_prior_starter_share"),
                         ("q4_vet_share", "pbp_prior_vet_share")]:
            s = pd.to_numeric(pbp_team[col], errors="coerce")
            sh = s.groupby([pbp_team["season"], pbp_team["team"]]).shift(1)
            for w in [3, 5, 10]:
                r = sh.groupby([pbp_team["season"], pbp_team["team"]]).rolling(w, min_periods=1).mean()
                pbp_team[f"{out}{w}"] = r.reset_index(level=[0, 1], drop=True).reindex(pbp_team.index)
        pbp_team["pbp_starter_share_trend"] = pbp_team["pbp_prior_starter_share3"] - pbp_team["pbp_prior_starter_share10"]
    if len(pbp_player):
        pbp_player = pbp_player.drop_duplicates(["gid", "pid"]).reset_index(drop=True)
        pbp_player = pbp_player.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
        s = pd.to_numeric(pbp_player["q4_close_min"], errors="coerce")
        sh = s.groupby(pbp_player["pid"]).shift(1)
        r = sh.groupby(pbp_player["pid"]).rolling(3, min_periods=1).mean()
        pbp_player["player_q4_close_min_prior3"] = r.reset_index(level=0, drop=True).reindex(pbp_player.index)
    try:
        pbp_team.to_parquet(cache_t, index=False)
        pbp_player.to_parquet(cache_p, index=False)
    except Exception:
        pass
    log(f"PBP parsed games_ok={n_ok} team_rows={len(pbp_team)} player_rows={len(pbp_player)} "
        f"dates={pbp_team['date'].nunique() if len(pbp_team) else 0}")
    return pbp_team, pbp_player


# ---------------------------------------------------------------------------
# Odds history read-only market microstructure feature
# ---------------------------------------------------------------------------
def build_odds_market_features():
    log("read-only odds_hist.db: closing book line dispersion")
    cache = os.path.join(WORK, "cache_odds_mkt.parquet")
    if os.environ.get("FBQ759_USE_CACHE", "1") == "1" and os.path.exists(cache):
        return pd.read_parquet(cache)
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    try:
        df = pd.read_sql_query(
            "SELECT event_id, market, player, book, snapshot_ts, line, over_price, under_price "
            "FROM prop_lines WHERE sport='basketball_nba' AND market IN "
            "('player_points','player_rebounds','player_assists','player_threes')", con)
    finally:
        con.close()
    if len(df) == 0:
        return pd.DataFrame(columns=["event_id", "market", "player_n", "mkt_line_sd", "mkt_prob_sd", "mkt_n_books"])
    df["player_n"] = df["player"].astype(str).map(norm_name)
    df = df.sort_values("snapshot_ts")
    last = df.groupby(["event_id", "market", "player_n", "book"], as_index=False).tail(1)
    op = pd.to_numeric(last["over_price"], errors="coerce").to_numpy(float)
    up = pd.to_numeric(last["under_price"], errors="coerce").to_numpy(float)
    dec_o = np.where(op > 0, 1 + op / 100.0, 1 + 100.0 / np.abs(op))
    dec_u = np.where(up > 0, 1 + up / 100.0, 1 + 100.0 / np.abs(up))
    last["p_over"] = (1.0 / dec_o) / ((1.0 / dec_o) + (1.0 / dec_u))
    g = last.groupby(["event_id", "market", "player_n"], as_index=False).agg(
        mkt_line_sd=("line", "std"), mkt_prob_sd=("p_over", "std"), mkt_n_books=("book", "nunique"))
    try:
        g.to_parquet(cache, index=False)
    except Exception:
        pass
    log(f"odds market groups={len(g)} n_books_mean={g['mkt_n_books'].mean():.2f}")
    return g


# ---------------------------------------------------------------------------
# Historical panel + fold features + evaluation
# ---------------------------------------------------------------------------
PARENT_FEATS = ["z_mean", "cv", "min_mean", "min_sd", "pct_min24", "pct_min20",
                "rest_days", "b2b", "three_in_four", "games_last7",
                "prior_winpct", "prior_close_rate", "prior_bench_share", "prior_3pa_rate",
                "prior_team_margin", "prior_pace", "opp_allowed_stat_prior"]


def load_hist_panel(base_path, pcommon, pstat, team_feat, odds_mkt):
    log("assemble historical NBA props panel (real-vig nv_over, DNP excluded)")
    cols = ["gid", "pid", "date_et", "season", "market", "player", "team", "opp", "line",
            "nv_over", "po", "pu", "over", "min", "home", "spread_proxy_home", "blowout_proxy",
            "rest_days", "b2b", "three_in_four", "games_last7", "travel_miles", "tz_shift",
            "altitude_visitor", "pace_game", "dvp_stat", "blowout_rate_prior", "has_move",
            "max_span", "open_lead", "nbooks_all", "event_id"]
    b = pd.read_parquet(base_path, columns=cols)
    b = b[b["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date"] = b["date_et"].astype(str).str[:10]
    b["team"] = b["team"].map(norm_team)
    b["opp"] = b["opp"].map(norm_team)
    b["player_n"] = b["player"].astype(str).map(norm_name)
    for c in ["line", "nv_over", "po", "pu", "over", "min", "spread_proxy_home", "blowout_proxy"]:
        b[c] = pd.to_numeric(b[c], errors="coerce")
    b = b[b["over"].notna() & b["nv_over"].between(0.01, 0.99) & (b["min"].fillna(1) > 0)].copy()
    b = b[~b["date"].str.slice(5, 10).isin(["11-28", "11-29"])].copy()
    b["y"] = b["over"].astype(float)
    b["p_market"] = b["nv_over"].astype(float)
    b["ask_yes"] = b["po"].astype(float)
    b["ask_no"] = b["pu"].astype(float)
    mkts = {"player_points": "pts", "player_rebounds": "reb",
            "player_assists": "ast", "player_threes": "tpm"}
    b["stat"] = b["market"].map(mkts)
    b = b[b["stat"].notna()].copy()
    # merge player common
    cc = [c for c in pcommon.columns if c not in ("season", "gid", "date", "pid", "team", "opp", "min", "starter")]
    b = b.merge(pcommon[["gid", "pid"] + cc], on=["gid", "pid"], how="left")
    ps = pstat.drop(columns=["season", "date"], errors="ignore")
    b = b.merge(ps, on=["gid", "pid", "stat"], how="left")
    # team features
    tc = [c for c in team_feat.columns if c not in ("season", "gid", "date", "team", "opp", "home",
                                                    "pts", "fgm", "fga", "tpa", "fta", "ftm", "ast",
                                                    "tov", "pf", "oreb", "dreb", "min_sum",
                                                    "starter_min", "bench_min", "margin", "win",
                                                    "close_game", "bench_share", "tpa_rate",
                                                    "allowed_pts", "allowed_reb", "allowed_ast",
                                                    "allowed_tpm", "opp_pts", "opp_reb", "opp_ast",
                                                    "opp_tpm", "opp_", "prior_gp", "tgi")]
    tcols_keep = ["gid", "team", "season", "date", "rest_days", "b2b", "three_in_four",
                  "games_last7", "tgi", "late_season", "tank_flag", "early_season",
                  "prior_winpct", "prior_close_rate", "prior_bench_share", "prior_3pa_rate",
                  "prior_team_margin", "prior_pace", "prior_foul_rate",
                  "prior_close_starter_min", "roster_continuity",
                  "def_allowed_pts_prior", "def_allowed_reb_prior",
                  "def_allowed_ast_prior", "def_allowed_tpm_prior",
                  "opp_prior_winpct", "opp_prior_team_margin"]
    t2 = team_feat[[c for c in tcols_keep if c in team_feat.columns]].copy()
    b = b.merge(t2, on=["gid", "team"], how="left", suffixes=("", "_tf"))
    # if team features didn't align (gid mismatch), fill rest from fs_nba_base existing? keep base rest
    for c in ["rest_days", "b2b", "three_in_four", "games_last7"]:
        if c + "_tf" in b.columns:
            b[c] = b[c + "_tf"].fillna(b[c])
            b.drop(columns=[c + "_tf"], inplace=True)
    # PBP player prior and team prior (merge by gid/pid, gid/team)
    if "player_q4_close_min_prior3" in pcommon.columns:
        pass
    # odds market microstructure
    b = b.merge(odds_mkt, on=["event_id", "market", "player_n"], how="left")
    b["mkt_line_sd"] = pd.to_numeric(b.get("mkt_line_sd"), errors="coerce")
    b["mkt_prob_sd"] = pd.to_numeric(b.get("mkt_prob_sd"), errors="coerce")
    # opponent allowed stat prior
    stat_col_map = {"pts": "def_allowed_pts_prior", "reb": "def_allowed_reb_prior",
                    "ast": "def_allowed_ast_prior", "tpm": "def_allowed_tpm_prior"}
    # opponent defense belongs to opponent team row; team row already has opp_def_*? build via merge on opp
    # We have def_allowed_*_prior on own team row (what team allows); need opponent's value
    # merge opponent team's def_allowed values
    od = team_feat[["gid", "team", "def_allowed_pts_prior", "def_allowed_reb_prior",
                    "def_allowed_ast_prior", "def_allowed_tpm_prior"]].rename(
        columns={"team": "opp", "def_allowed_pts_prior": "opp_def_pts",
                 "def_allowed_reb_prior": "opp_def_reb", "def_allowed_ast_prior": "opp_def_ast",
                 "def_allowed_tpm_prior": "opp_def_tpm"})
    b = b.merge(od, on=["gid", "opp"], how="left")
    b["opp_allowed_stat_prior"] = [row[stat_col_map_stat] if stat_col_map_stat in row and pd.notna(row[stat_col_map_stat]) else np.nan
                                   for row, stat_col_map_stat in zip(b[["opp_def_pts", "opp_def_reb", "opp_def_ast", "opp_def_tpm"]].to_dict("records"),
                                                                      [{"pts": "opp_def_pts", "reb": "opp_def_reb", "ast": "opp_def_ast", "tpm": "opp_def_tpm"}[s] for s in b["stat"]])]
    # parent feature computed from history/team
    b["z_mean"] = (b["line"] - pd.to_numeric(b["prior_stat_mean"], errors="coerce")) / pd.to_numeric(b["prior_stat_sd"], errors="coerce").replace(0, np.nan)
    b["min_mean"] = pd.to_numeric(b["prior_mean_min"], errors="coerce")
    b["min_sd"] = pd.to_numeric(b["prior_std_min"], errors="coerce")
    b["pct_min24"] = pd.to_numeric(b["prior_pct_min24"], errors="coerce")
    b["pct_min20"] = pd.to_numeric(b["prior_pct_min20"], errors="coerce")
    # market favorite / expected close from fs_nba_base pregame
    sp = pd.to_numeric(b["spread_proxy_home"], errors="coerce")
    b["team_spread"] = np.where(pd.to_numeric(b["home"], errors="coerce") == 1, sp, -sp)
    b["team_fav"] = (b["team_spread"] > 0).astype(float)
    b["dog"] = (b["team_spread"] < 0).astype(float)
    b["expected_close"] = (pd.to_numeric(b["blowout_proxy"], errors="coerce") <= 8.0).astype(float)
    # veteran
    b["veteran"] = pd.to_numeric(b["vet"], errors="coerce").fillna(0.0)
    b["tank_flag"] = pd.to_numeric(b["tank_flag"], errors="coerce").fillna(0.0)
    b["tank_vet"] = b["tank_flag"] * b["veteran"]
    b["tank_vet_close"] = b["tank_flag"] * b["veteran"] * b["expected_close"]
    # extra schedule candidate features
    b["c_sched_min_load7"] = pd.to_numeric(b["games_last7"], errors="coerce") * pd.to_numeric(b["min_mean"], errors="coerce")
    b["c_sched_travel_b2b"] = pd.to_numeric(b["travel_miles"], errors="coerce") * pd.to_numeric(b["b2b"], errors="coerce") / (pd.to_numeric(b["rest_days"], errors="coerce").fillna(0) + 1.0)
    b["c_mkt_line_sd"] = pd.to_numeric(b["mkt_line_sd"], errors="coerce")
    b["c_mkt_prob_sd"] = pd.to_numeric(b["mkt_prob_sd"], errors="coerce")
    b = b.reset_index(drop=True)
    log(f"hist panel rows={len(b)} seasons={b['season'].value_counts().sort_index().to_dict()} "
        f"markets={b['market'].value_counts().to_dict()} team_match={b['prior_winpct'].notna().mean():.3f} "
        f"cont_nonnull={b['roster_continuity'].notna().mean():.3f}")
    return b


def merge_pbp_into(panel, pcommon, pstat, team_feat, pbp_team, pbp_player, key_mode="gid"):
    """Merge PBP prior features into hist or F3 panel; key_mode gid or date."""
    # player PBP prior: pbp_player has gid,date,pid,player_q4_close_min_prior3
    if len(pbp_player):
        pp = pbp_player[["gid", "date", "pid", "player_q4_close_min_prior3"]].copy()
        if key_mode == "gid":
            panel = panel.merge(pp[["gid", "pid", "player_q4_close_min_prior3"]], on=["gid", "pid"], how="left")
        else:
            panel = panel.merge(pp[["date", "pid", "player_q4_close_min_prior3"]], on=["date", "pid"], how="left")
    # team PBP prior features
    if len(pbp_team):
        tcols = [c for c in pbp_team.columns if c.startswith("pbp_")]
        tt = pbp_team[["gid", "date", "team"] + tcols].copy()
        if key_mode == "gid":
            panel = panel.merge(tt[["gid", "team"] + tcols], on=["gid", "team"], how="left")
        else:
            panel = panel.merge(tt[["date", "team"] + tcols], on=["date", "team"], how="left")
    else:
        panel["player_q4_close_min_prior3"] = np.nan
        panel["pbp_prior_starter_share5"] = np.nan
        panel["pbp_prior_vet_share5"] = np.nan
        panel["pbp_starter_share_trend"] = np.nan
    # PBP interactions (computed after merge)
    panel["tank_vet_close_pbp"] = (pd.to_numeric(panel.get("tank_flag"), errors="coerce").fillna(0.0)
                                   * pd.to_numeric(panel.get("veteran"), errors="coerce").fillna(0.0)
                                   * pd.to_numeric(panel.get("expected_close"), errors="coerce").fillna(0.0)
                                   * pd.to_numeric(panel.get("pbp_prior_vet_share5"), errors="coerce"))
    panel["pbp_vet_min_x_tank"] = (pd.to_numeric(panel.get("tank_flag"), errors="coerce").fillna(0.0)
                                   * pd.to_numeric(panel.get("veteran"), errors="coerce").fillna(0.0)
                                   * pd.to_numeric(panel.get("player_q4_close_min_prior3"), errors="coerce"))
    return panel


def add_fold_features(tr, te, team_df, train_seasons):
    """Compute fold thresholds on training data only and add hypothesis features."""
    tr = tr.copy(); te = te.copy()
    # continuity threshold from training team-seasons
    tdf = team_df[team_df["season"].isin(train_seasons)]
    cvals = pd.to_numeric(tdf["roster_continuity"], errors="coerce").dropna()
    cont_thr = float(np.quantile(cvals, 0.333)) if len(cvals) >= 20 else np.nan
    # kept-starters box threshold from training team rows
    kvals = pd.to_numeric(tdf["prior_close_starter_min"], errors="coerce").dropna()
    kept_thr = float(np.nanmedian(kvals)) if len(kvals) >= 20 else np.nan
    # PBP kept threshold from training rows (2025-26 rows available)
    pbp_vals = pd.to_numeric(tr.get("pbp_prior_starter_share5"), errors="coerce").dropna() if "pbp_prior_starter_share5" in tr.columns else pd.Series(dtype=float)
    pbp_thr = float(np.nanmedian(pbp_vals)) if len(pbp_vals) >= 100 else np.nan

    def apply(df):
        df = df.copy()
        cont = pd.to_numeric(df.get("roster_continuity"), errors="coerce")
        early = pd.to_numeric(df.get("early_season"), errors="coerce").fillna(0.0)
        if np.isfinite(cont_thr):
            df["cont_low"] = (cont <= cont_thr).astype(float)
            df.loc[cont.isna(), "cont_low"] = np.nan
        else:
            df["cont_low"] = np.nan
        df["early_low_cont"] = early * df["cont_low"]
        fav = pd.to_numeric(df.get("team_fav"), errors="coerce")
        dog = pd.to_numeric(df.get("dog"), errors="coerce")
        df["early_low_cont_fav"] = df["early_low_cont"] * fav
        df["early_low_cont_dog"] = df["early_low_cont"] * dog
        # H4 box
        csm = pd.to_numeric(df.get("prior_close_starter_min"), errors="coerce")
        if np.isfinite(kept_thr):
            df["kept_high_box"] = (csm >= kept_thr).astype(float)
            df.loc[csm.isna(), "kept_high_box"] = np.nan
        else:
            df["kept_high_box"] = np.nan
        isst = pd.to_numeric(df.get("is_starter_prior"), errors="coerce").fillna(0.0)
        df["h4_dog_kept_starter"] = dog * df["kept_high_box"] * isst
        df["h4_dog_kept_bench"] = dog * df["kept_high_box"] * (1.0 - isst)
        df["h4_dog_x_close_starter_min_starter"] = dog * csm * isst
        # H4 PBP
        pshare = pd.to_numeric(df.get("pbp_prior_starter_share5"), errors="coerce")
        if np.isfinite(pbp_thr):
            df["kept_high_pbp"] = (pshare >= pbp_thr).astype(float)
            df.loc[pshare.isna(), "kept_high_pbp"] = np.nan
        else:
            df["kept_high_pbp"] = np.nan
        df["h4_dog_pbp_kept_starter"] = dog * df["kept_high_pbp"] * isst
        df["h4_dog_pbp_share_starter"] = dog * pshare * isst
        # H1 features (already partly present; ensure)
        df["veteran"] = pd.to_numeric(df.get("veteran"), errors="coerce").fillna(0.0)
        df["tank_flag"] = pd.to_numeric(df.get("tank_flag"), errors="coerce").fillna(0.0)
        df["expected_close"] = pd.to_numeric(df.get("expected_close"), errors="coerce").fillna(0.0)
        df["tank_vet"] = df["tank_flag"] * df["veteran"]
        df["tank_vet_close"] = df["tank_flag"] * df["veteran"] * df["expected_close"]
        df["tank_vet_close_pbp"] = df["tank_flag"] * df["veteran"] * df["expected_close"] * pshare if False else df.get("tank_vet_close_pbp", df["tank_flag"] * df["veteran"] * df["expected_close"] * pd.to_numeric(df.get("pbp_prior_vet_share5"), errors="coerce"))
        # candidates
        df["c_rot_prior_close_starter_min"] = csm
        df["c_rot_pbp_q4_starter_share"] = pshare
        df["c_rot_prior_bench_share"] = pd.to_numeric(df.get("prior_bench_share"), errors="coerce")
        df["c_diet_3pa_rate5"] = pd.to_numeric(df.get("diet_3pa_prior5"), errors="coerce")
        df["c_diet_shift"] = pd.to_numeric(df.get("diet_shift"), errors="coerce")
        df["c_luck_xpts_resid"] = pd.to_numeric(df.get("pts_luck_prior5"), errors="coerce")
        df["c_sched_min_load7"] = pd.to_numeric(df.get("c_sched_min_load7"), errors="coerce")
        df["c_sched_travel_b2b"] = pd.to_numeric(df.get("c_sched_travel_b2b"), errors="coerce")
        df["c_phys_foul_rate"] = pd.to_numeric(df.get("prior_mean_pf36"), errors="coerce")
        df["c_mkt_line_sd"] = pd.to_numeric(df.get("c_mkt_line_sd"), errors="coerce")
        return df

    tr = apply(tr); te = apply(te)
    return tr, te, {"cont_thr": cont_thr, "kept_box_thr": kept_thr, "kept_pbp_thr": pbp_thr}


MODEL_FEATS = {
    "PARENT": PARENT_FEATS,
    "H1_FLAT": PARENT_FEATS + ["tank_flag"],
    "H1_INTER": PARENT_FEATS + ["tank_flag", "tank_vet", "tank_vet_close"],
    "H1_PBP": PARENT_FEATS + ["tank_vet_close_pbp"],
    "H2_INTER": PARENT_FEATS + ["early_low_cont_fav", "early_low_cont_dog"],
    "H3_DECOMP": PARENT_FEATS + ["vol_slump_prior", "conv_slump_prior", "vol_slump_streak", "conv_slump_streak"],
    "H3_CONTRAST": PARENT_FEATS + ["conv_minus_vol_streak", "slump_sep"],
    "H4_BOX": PARENT_FEATS + ["dog", "h4_dog_kept_starter", "h4_dog_kept_bench"],
    "H4_PBP": PARENT_FEATS + ["dog", "h4_dog_pbp_kept_starter"],
    "UNI_tank_flag": ["tank_flag"],
    "UNI_tank_vet": ["tank_vet"],
    "UNI_tank_vet_close": ["tank_vet_close"],
    "UNI_early_low_cont_fav": ["early_low_cont_fav"],
    "UNI_early_low_cont_dog": ["early_low_cont_dog"],
    "UNI_vol_slump": ["vol_slump_prior"],
    "UNI_conv_slump": ["conv_slump_prior"],
    "UNI_vol_streak": ["vol_slump_streak"],
    "UNI_conv_streak": ["conv_slump_streak"],
    "UNI_h4_dog_kept_starter": ["h4_dog_kept_starter"],
    "UNI_h4_dog_close_starter_min": ["h4_dog_x_close_starter_min_starter"],
    "CAND_rot_close_starter_min": PARENT_FEATS + ["c_rot_prior_close_starter_min"],
    "CAND_rot_pbp_q4_starter_share": PARENT_FEATS + ["c_rot_pbp_q4_starter_share"],
    "CAND_rot_bench_share": PARENT_FEATS + ["c_rot_prior_bench_share"],
    "CAND_diet_3pa_rate": PARENT_FEATS + ["c_diet_3pa_rate5"],
    "CAND_diet_shift": PARENT_FEATS + ["c_diet_shift"],
    "CAND_luck_xpts_resid": PARENT_FEATS + ["c_luck_xpts_resid"],
    "CAND_sched_min_load7": PARENT_FEATS + ["c_sched_min_load7"],
    "CAND_sched_travel_b2b": PARENT_FEATS + ["c_sched_travel_b2b"],
    "CAND_phys_foul_rate": PARENT_FEATS + ["c_phys_foul_rate"],
    "CAND_mkt_line_sd": PARENT_FEATS + ["c_mkt_line_sd"],
    "CAND_mkt_prob_sd": PARENT_FEATS + ["c_mkt_prob_sd"],
}
HYPO_MODELS = ["H1_INTER", "H2_INTER", "H3_DECOMP", "H4_BOX"]
CAND_MODELS = [m for m in MODEL_FEATS if m.startswith("CAND_")]
PRIMARY_MODELS = HYPO_MODELS + ["H1_FLAT", "H3_CONTRAST", "H1_PBP", "H4_PBP"] + CAND_MODELS


def fit_predict_by_market(train, test, feats, markets):
    p_pred = np.full(len(test), np.nan)
    f = [x for x in feats if x in train.columns and x in test.columns]
    if not f:
        return p_pred
    for mkt in markets:
        mtr = (train["market"] == mkt).to_numpy() & np.isfinite(train["p_market"].to_numpy(float)) & np.isfinite(train["y"].to_numpy(float))
        mte = (test["market"] == mkt).to_numpy()
        if mtr.sum() < 80 or mte.sum() == 0:
            continue
        Xtr = train.loc[mtr, f].to_numpy(float)
        valid = np.isfinite(Xtr).any(axis=1) | (np.isfinite(Xtr).mean() > 0.01)
        # allow NaN imputation; but require at least some coverage on train for feature columns
        cov = np.isfinite(Xtr).mean(axis=0)
        if cov.max() < 0.01:
            continue
        mdl = fit_offset(Xtr, train.loc[mtr, "y"].to_numpy(float),
                         logit_p(train.loc[mtr, "p_market"].to_numpy(float)), l2=25.0)
        p_pred[mte] = np.clip(predict_offset(mdl, test.loc[mte, f].to_numpy(float),
                                             logit_p(test.loc[mte, "p_market"].to_numpy(float))), 1e-5, 1 - 1e-5)
    return p_pred


def eval_model_vs(test, p_model, p_parent, label, model_name, fold, market_label, sport="NBA"):
    te = test
    ok = np.isfinite(p_model) & np.isfinite(p_parent) & np.isfinite(te["y"].to_numpy(float)) & np.isfinite(te["p_market"].to_numpy(float))
    if ok.sum() < 30:
        return None, None
    sub = te.loc[ok].copy()
    p = p_model[ok]; pp = p_parent[ok]; pb = sub["p_market"].to_numpy(float); y = sub["y"].to_numpy(float)
    db = (pb - y) ** 2 - (p - y) ** 2
    dl = logloss_vec(pb, y) - logloss_vec(p, y)
    dbp = (pp - y) ** 2 - (p - y) ** 2
    dlp = logloss_vec(pp, y) - logloss_vec(p, y)
    datec = sub["date"].astype(str).values
    gidc = sub["gid"].astype(str).values
    ci_d, p_d = cluster_boot(db, datec, label=f"{sport}_{fold}_{model_name}_{market_label}_d")
    ci_g, p_g = cluster_boot(db, gidc, label=f"{sport}_{fold}_{model_name}_{market_label}_g")
    ci_ld, p_ld = cluster_boot(dl, datec, label=f"{sport}_{fold}_{model_name}_{market_label}_ld")
    ci_lg, p_lg = cluster_boot(dl, gidc, label=f"{sport}_{fold}_{model_name}_{market_label}_lg")
    ci_pd, p_pd = cluster_boot(dbp, datec, label=f"{sport}_{fold}_{model_name}_{market_label}_pd")
    ci_pg, p_pg = cluster_boot(dbp, gidc, label=f"{sport}_{fold}_{model_name}_{market_label}_pg")
    rec = {
        "sport": sport, "fold": fold, "model": model_name, "market": market_label,
        "baseline": "B1_market_close", "n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
        "n_games": int(sub["gid"].nunique()),
        "brier_model": float(np.mean((p - y) ** 2)), "brier_market": float(np.mean((pb - y) ** 2)),
        "brier_parent": float(np.mean((pp - y) ** 2)),
        "dBrier_vs_market": float(db.mean()), "dBrier_ci_date": ci_d, "dBrier_p_date": p_d,
        "dBrier_ci_gid": ci_g, "dBrier_p_gid": p_g,
        "dLogLoss_vs_market": float(dl.mean()), "dLogLoss_ci_date": ci_ld, "dLogLoss_p_date": p_ld,
        "dBrier_vs_parent": float(dbp.mean()), "dBrier_parent_ci_date": ci_pd,
        "dBrier_parent_p_date": p_pd, "dBrier_parent_ci_gid": ci_pg,
        "p_value": p_d if p_d is not None else p_g,
        "p_gid": p_g,
    }
    is_hyp = (model_name in HYPO_MODELS or model_name.startswith("UNI_") or model_name in ("H1_FLAT", "H3_CONTRAST", "H1_PBP", "H4_PBP"))
    formal_vs_market = {
        "family": "hist_hypothesis" if is_hyp else "hist_candidate",
        "stage": "hist", "sport": sport, "fold": fold, "model": model_name, "market": market_label,
        "metric": "brier_vs_market", "n": rec["n"], "n_dates": rec["n_dates"],
        "delta": rec["dBrier_vs_market"], "ci_date": ci_d, "ci_gid": ci_g,
        "p_value": rec["p_value"], "p_gid": p_g,
    }
    formal_vs_parent = {
        "family": "hist_vs_parent", "stage": "hist", "sport": sport, "fold": fold,
        "model": model_name, "market": market_label, "metric": "brier_vs_parent",
        "n": rec["n"], "n_dates": rec["n_dates"], "delta": rec["dBrier_vs_parent"],
        "ci_date": ci_pd, "ci_gid": ci_pg, "p_value": p_pd if p_pd is not None else p_pg, "p_gid": p_pg,
    }
    return rec, [formal_vs_market, formal_vs_parent]


def eval_roi_hist(test, p_model, label, model_name, fold, sport="NBA"):
    out, formal = {}, []
    p = np.asarray(p_model, float)
    y = test["y"].to_numpy(float)
    ask = test["ask_yes"].to_numpy(float)
    ask_no = test["ask_no"].to_numpy(float)
    markets = sorted(test["market"].dropna().unique().tolist())

    def add_cell(cell, mask, side="yes"):
        m = mask & np.isfinite(p) & np.isfinite(y) & np.isfinite(ask if side == "yes" else ask_no)
        if m.sum() < 30:
            return
        sub = test.loc[m]
        if side == "yes":
            a = ask[m]; cost = a + fee_ceil(a); hit = y[m]; pm = p[m]
        else:
            a = ask_no[m]; cost = a + fee_ceil(a); hit = 1.0 - y[m]; pm = 1.0 - p[m]
        rr = (hit - cost) / cost
        ci_d, p_d = cluster_boot(rr, sub["date"].astype(str).values, label=f"roi_{fold}_{model_name}_{cell}_{side}_d")
        ci_g, p_g = cluster_boot(rr, sub["gid"].astype(str).values, label=f"roi_{fold}_{model_name}_{cell}_{side}_g")
        out[f"{cell}_{side}"] = {
            "n": int(len(sub)), "dates": int(sub["date"].nunique()),
            "hit_rate": float(hit.mean()), "avg_ask": float(a.mean()),
            "roi_net_fee": float(rr.mean()), "dollar_pl_per_1usd": float((hit - cost).mean()),
            "roi_ci_date": ci_d, "roi_p_date": p_d, "roi_ci_gid": ci_g, "roi_p_gid": p_g,
        }
        formal.append({
            "family": "hist_roi", "stage": "hist", "sport": sport, "fold": fold,
            "model": model_name, "market": cell, "side": side, "metric": "roi",
            "n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
            "delta": float(rr.mean()), "ci_date": ci_d, "ci_gid": ci_g,
            "p_value": p_d if p_d is not None else p_g, "p_gid": p_g,
        })

    add_cell("ALL", np.ones(len(test), bool), "yes")
    add_cell("edge_pos", (p - ask) >= EDGE_MIN, "yes")
    add_cell("edge_2pct", (p - ask) >= 0.02, "yes")
    for mkt in markets:
        base = (test["market"] == mkt).to_numpy()
        add_cell(f"edge_pos::{mkt}", base & ((p - ask) >= EDGE_MIN), "yes")
    add_cell("edge_pos", ((1.0 - p) - ask_no) >= EDGE_MIN, "no")
    return out, formal


def eval_nba_f3_score(panel, p_model, model, markets, label="ALL"):
    score_rows, formal = [], []
    if panel is None or len(panel) == 0:
        return score_rows, formal
    p = np.asarray(p_model, float)
    y = panel["hit"].to_numpy(float)
    mid = panel["mid"].to_numpy(float)
    cells = [("ALL", np.ones(len(panel), bool))]
    if len(markets) > 1:
        cells += [(m, (panel["market"] == m).to_numpy()) for m in markets]
    for mkt, mask in cells:
        m = mask & np.isfinite(p)
        if m.sum() < 50:
            continue
        sub = panel.loc[m]
        pp = p[m]; pb = mid[m]; yy = y[m]
        db = (pb - yy) ** 2 - (pp - yy) ** 2
        dl = logloss_vec(pb, yy) - logloss_vec(pp, yy)
        ci_d, p_d = cluster_boot(db, sub["date"].astype(str).values, label=f"f3sc_{model}_{mkt}_d")
        ci_g, p_g = cluster_boot(db, sub["gid_cluster"].astype(str).values, label=f"f3sc_{model}_{mkt}_g")
        ci_ld, p_ld = cluster_boot(dl, sub["date"].astype(str).values, label=f"f3sc_{model}_{mkt}_ld")
        rec = {
            "model": model, "market": mkt, "baseline": "Kalshi_mid",
            "n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
            "n_games": int(sub["gid_cluster"].nunique()),
            "brier_model": float(np.mean((pp - yy) ** 2)),
            "brier_mid": float(np.mean((pb - yy) ** 2)),
            "dBrier_improve": float(db.mean()), "dBrier_ci_date": ci_d, "dBrier_p_date": p_d,
            "dBrier_ci_gid": ci_g, "dBrier_p_gid": p_g,
            "dLogLoss_improve": float(dl.mean()), "dLogLoss_ci_date": ci_ld, "dLogLoss_p_date": p_ld,
            "p_value": p_d if p_d is not None else p_g,
        }
        score_rows.append(rec)
        formal.append({
            "family": "f3_score", "stage": "f3", "sport": "NBA", "model": model, "market": mkt,
            "metric": "brier", "n": rec["n"], "n_dates": rec["n_dates"],
            "delta": rec["dBrier_improve"], "ci_date": ci_d, "ci_gid": ci_g,
            "p_value": rec["p_value"], "p_gid": p_g,
        })
    return score_rows, formal


def eval_nba_f3_roi(panel, p_model, model, markets):
    roi, formal = {}, []
    if panel is None or len(panel) == 0:
        return roi, formal
    p = np.asarray(p_model, float)
    ask = panel["ask"].to_numpy(float)
    hit = panel["hit"].to_numpy(float)

    def add_cell(label, mask):
        m = mask & np.isfinite(p) & np.isfinite(ask) & np.isfinite(hit)
        if m.sum() < 20:
            return
        a = ask[m]; cost = a + fee_ceil(a); rr = (hit[m] - cost) / cost
        sub = panel.loc[m]
        ci_d, p_d = cluster_boot(rr, sub["date"].astype(str).values, label=f"f3roi_{model}_{label}_d")
        ci_g, p_g = cluster_boot(rr, sub["gid_cluster"].astype(str).values, label=f"f3roi_{model}_{label}_g")
        roi[label] = {
            "n": int(len(sub)), "dates": int(sub["date"].nunique()),
            "hit_rate": float(hit[m].mean()), "avg_ask": float(a.mean()),
            "roi_net_fee": float(rr.mean()), "dollar_pl_per_1usd": float((hit[m] - cost).mean()),
            "roi_ci_date": ci_d, "roi_p_date": p_d, "roi_ci_gid": ci_g, "roi_p_gid": p_g,
        }
        formal.append({
            "family": "f3_roi", "stage": "f3", "sport": "NBA", "model": model, "market": label,
            "metric": "roi", "n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
            "delta": float(rr.mean()), "ci_date": ci_d, "ci_gid": ci_g,
            "p_value": p_d if p_d is not None else p_g, "p_gid": p_g,
        })

    add_cell("ALL", np.ones(len(panel), bool))
    add_cell("edge_pos", (p - ask) >= EDGE_MIN)
    add_cell("edge_2pct", (p - ask) >= 0.02)
    for mkt in markets:
        base = (panel["market"] == mkt).to_numpy()
        add_cell(f"edge_pos::{mkt}", base & ((p - ask) >= EDGE_MIN))
    return roi, formal


def run_maker_sim():
    log("maker fill-conditional simulation on shadow_sim.parquet (diagnostic only)")
    result = {"available": False, "note": "shadow_sim.parquet missing", "cells": [], "tests": []}
    if not os.path.exists(SHADOW):
        return result
    sys.path.insert(0, HERE)
    import maker_fill_simulator as mfs
    sh = mfs.standardize_shadow_cache(SHADOW)
    if "sport" in sh.columns:
        sh = sh[sh["sport"].astype(str).isin(["NBA", "NCAAB", "NHL"])].copy()
    ac = sh[sh["ask_crosses_bid_pretip"] == 1] if "ask_crosses_bid_pretip" in sh.columns else sh.iloc[0:0]
    cells, tests = [], []
    for si, (series, side) in enumerate([("KXNBAPTS", "yes"), ("KXNBAPTS", "no"),
                                         ("KXNBAREB", "yes"), ("KXNBAREB", "no"),
                                         ("KXNCAAMBTOTAL", "yes"), ("KXNCAAMBTOTAL", "no"),
                                         ("KXNCAAMBSPREAD", "yes"), ("KXNCAAMBSPREAD", "no"),
                                         ("KXNHLPTS", "yes"), ("ALL", "yes"), ("ALL", "no")]):
        sub = sh[sh["side"].astype(str).str.lower() == side].copy() if series == "ALL" else \
            sh[(sh["series"] == series) & (sh["side"].astype(str).str.lower() == side)].copy()
        if len(sub) < 10:
            continue
        for variant, limcol, filcol in [("bid", "L_bid", "fill_bid"), ("bid+1c", "L_1c", "fill_1c")]:
            try:
                st = mfs.cell_stats(sub, limcol, filcol, B=min(B_BOOT, 500), seed=SEED + 7000 + 100 * si)
            except Exception:
                continue
            if st is None:
                continue
            pt = st["point"]
            cg = st.get("ci_gid", {}); cd = st.get("ci_date", {})
            rec = {"cell": f"{series}_{side}_{variant}", "series": series, "side": side,
                   "variant": variant, "n": pt.get("n"), "n_fill": pt.get("n_fill"),
                   "fill_rate": pt.get("fill_rate"), "adverse_vs_all": pt.get("adverse_vs_all"),
                   "roi_fill_ceil": pt.get("roi_fill_ceil"), "n_games": pt.get("n_games"),
                   "n_dates": pt.get("n_dates"), "ci_roi_gid": cg.get("roi_fill_ceil"),
                   "ci_roi_date": cd.get("roi_fill_ceil"),
                   "pass_dates_15": bool((pt.get("n_dates") or 0) >= 15)}
            cells.append(rec)
            tests.append({"family": "maker_roi", "cell": rec["cell"], "metric": "roi",
                          "n": rec.get("n"), "n_dates": rec.get("n_dates"),
                          "delta": rec.get("roi_fill_ceil"), "ci_gid": rec.get("ci_roi_gid"),
                          "ci_date": rec.get("ci_roi_date"), "p_value": None, "p_gid": None})
    result.update({
        "available": True, "n_rows": int(len(sh)), "n_games": int(sh["gid"].nunique()),
        "n_dates": int(sh["slate_date"].nunique()),
        "dates": sorted(sh["slate_date"].astype(str).unique().tolist()),
        "ask_crosses_bid_rows": int(len(ac)),
        "ask_crosses_bid_hit_rate": float(ac["hit"].mean()) if len(ac) else None,
        "ask_crosses_bid_mean_ask": float(ac["ask"].mean()) if len(ac) else None,
        "E_y_given_ask_crosses_bid_pretip": float(ac["hit"].mean()) if len(ac) else None,
        "cells": cells, "tests": tests,
        "note": f"shadow_sim covers {sh['slate_date'].nunique()} dates (<15 required); maker gate cannot qualify; diagnostic only",
    })
    return result


# ---------------------------------------------------------------------------
# F3 (Dec-2026) real Kalshi panel + global coverage
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = str(d.get("ticker", ""))
            r = d.get("result")
            if r in ("yes", "no"):
                res[t] = r
    return res


def global_f3_audit():
    con = duckdb.connect()
    fs = sorted(glob.glob(QUOTE_GLOB))
    pf = f"read_parquet({fs}, union_by_name=True)"
    r = con.execute(f"""
      SELECT count(*) rows, count(distinct ticker) legs,
             count(distinct (game_start_utc::TIMESTAMPTZ AT TIME ZONE 'America/New_York')::DATE) et_dates,
             min((game_start_utc::TIMESTAMPTZ AT TIME ZONE 'America/New_York')::DATE) d0,
             max((game_start_utc::TIMESTAMPTZ AT TIME ZONE 'America/New_York')::DATE) d1
      FROM {pf} WHERE pregame
    """).fetchone()
    res_rows = 0; res_dec = 0; res_dates = set()
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                x = json.loads(line)
            except Exception:
                continue
            res_rows += 1
            s = str(x.get("settled", ""))
            if s.startswith("2026-12"):
                if x.get("result") in ("yes", "no"):
                    res_dec += 1
                res_dates.add(s[:10])
    return {
        "quote_files": len(fs), "rows_pregame": int(r[0]), "unique_legs": int(r[1]),
        "et_dates": int(r[2]), "min_et": str(r[3]), "max_et": str(r[4]),
        "results_rows": res_rows, "dec2026_settled_results": int(res_dec),
        "dec2026_settled_dates": len(res_dates),
        "full_f3_coverage_gate": bool(int(r[2]) >= 15 and int(r[1]) >= 23000 and int(res_dec) >= 23000),
    }


def f3_quotes(con, series_list):
    sl = ",".join([f"'{s}'" for s in series_list])
    fs = sorted(glob.glob(QUOTE_GLOB))
    pf = f"read_parquet({fs}, union_by_name=True)"
    q = f"""
    WITH q AS (
      SELECT ticker, side, series, sport, event_ticker, line, team, player, game_id,
             game_start_utc, game_date_pt, snapshot_ts_utc, yes_bid, yes_ask, no_bid, no_ask, mid,
             row_number() OVER (PARTITION BY ticker, side ORDER BY snapshot_ts_utc DESC) rn
      FROM {pf}
      WHERE pregame AND series IN ({sl}) AND game_date_pt >= '2026-12-01'
    )
    SELECT * EXCLUDE (rn) FROM q WHERE rn=1
    """
    df = con.execute(q).fetchdf()
    if len(df) == 0:
        return df
    for c in ["yes_bid", "yes_ask", "no_bid", "no_ask", "mid", "line"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["side_l"] = df["side"].astype(str).str.lower()
    df["side"] = df["side_l"].str.upper()
    df["ask"] = np.where(df["side_l"] == "yes", df["yes_ask"], df["no_ask"])
    df["bid"] = np.where(df["side_l"] == "yes", df["yes_bid"], df["no_bid"])
    df["spread"] = (df["ask"] - df["bid"]).abs()
    # fill mid if missing as bid/ask mid for YES side; use given mid first
    mid_fill = (df["yes_bid"] + df["yes_ask"]) / 2.0
    df["mid"] = df["mid"].where(df["mid"].between(0.001, 0.999), mid_fill)
    dt = pd.to_datetime(df["game_start_utc"], utc=True, errors="coerce")
    df["et_date"] = dt.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    df = df[(df["ask"] > 0) & (df["ask"] < 1) & (df["bid"] > 0) & (df["bid"] < 1) &
            (df["spread"] <= 0.05) & df["mid"].between(0.001, 0.999) &
            df["et_date"].notna() & (~df["et_date"].isin(NOV_EXCL))].copy()
    res = load_results_map()
    df["result"] = df["ticker"].map(res)
    df = df[df["result"].isin(["yes", "no"])].copy()
    df["hit"] = (df["result"] == "yes").astype(float)
    df["gid"] = df["game_id"].astype(str)
    df["date"] = df["et_date"].astype(str)
    return df


def build_nba_f3_panel(con, pcommon, pstat, team_feat, pbp_team, pbp_player):
    log("build F3 NBA Dec-2026 real Kalshi ask panel")
    ser_map = {"KXNBAPTS": ("player_points", "pts"), "KXNBAAST": ("player_assists", "ast"),
               "KXNBAREB": ("player_rebounds", "reb"), "KXNBA3PT": ("player_threes", "tpm")}
    q = f3_quotes(con, list(ser_map.keys()))
    if len(q) == 0:
        return pd.DataFrame(), {}
    q = q[q["side"] == "YES"].copy()
    q["market"] = q["series"].map({k: v[0] for k, v in ser_map.items()})
    q["stat"] = q["series"].map({k: v[1] for k, v in ser_map.items()})
    q["team"] = q["team"].map(norm_team)
    q["nn"] = q["player"].astype(str).map(norm_name)
    # name -> pid map from all box rows 2026-27
    nm_pid = pcommon.drop_duplicates(["pid"]).copy() if "player" in pcommon.columns else None
    # pcommon lacks player name; build from box via direct merge? use pstat/box player names stored in pcommon if present
    if "player" in pcommon.columns:
        tmp = pcommon[["pid", "player"]].dropna().copy()
        tmp["nn"] = tmp["player"].map(norm_name)
        nm_pid = tmp[tmp["nn"] != ""].groupby("nn")["pid"].agg(lambda s: s.value_counts().index[0]).to_dict()
        q["pid"] = q["nn"].map(nm_pid)
    else:
        # fallback: read box_all player names for 2026-27
        bx = pd.read_pickle(BOX_ALL)
        bx = bx[bx["season_label"] == "2026-27"]
        tmp = bx[["pid", "name"]].dropna().copy() if "name" in bx.columns else None
        if tmp is None or len(tmp) == 0:
            bx2 = pd.read_pickle(BOX_ALL)
            tmp = bx2[["pid"]].copy(); tmp["player"] = ""
        tmp["nn"] = tmp["name"].map(norm_name) if "name" in tmp.columns else ""
        nm_pid = tmp[tmp["nn"] != ""].groupby("nn")["pid"].agg(lambda s: s.value_counts().index[0]).to_dict()
        q["pid"] = q["nn"].map(nm_pid)
    pid_match = float(q["pid"].notna().mean())
    log(f"F3 quotes_yes={len(q)} pid_match={pid_match:.3f} pcommon_player_nn={pcommon['player'].notna().mean() if 'player' in pcommon.columns else -1:.3f} nm_pid_n={len(nm_pid) if 'nm_pid' in locals() or 'nm_pid' in globals() else -1}")
    q["pid"] = q["pid"].fillna("").astype(str)
    # merge common/stat features computed on box history (2026-27 rows)
    p26 = pcommon[pcommon["season"] == "2026-27"].copy()
    s26 = pstat[pstat["season"] == "2026-27"].copy()
    cc = [c for c in p26.columns if c not in ("season", "gid", "date", "pid", "team", "opp", "min", "starter", "player")]
    m = q.merge(p26.drop_duplicates(["date", "pid"])[["date", "pid"] + cc], on=["date", "pid"], how="left")
    ss = s26.drop(columns=["gid", "season"], errors="ignore").drop_duplicates(["date", "pid", "stat"])
    m = m.merge(ss, on=["date", "pid", "stat"], how="left")
    # team features 2026-27 by date+team
    t26 = team_feat[team_feat["season"] == "2026-27"].copy()
    tcols = [c for c in t26.columns if c not in ("season", "date", "team", "opp", "gid", "home",
                                                 "pts", "fgm", "fga", "tpa", "fta", "ftm", "ast",
                                                 "tov", "pf", "oreb", "dreb", "min_sum",
                                                 "starter_min", "bench_min", "margin", "win",
                                                 "close_game", "bench_share", "tpa_rate",
                                                 "allowed_pts", "allowed_reb", "allowed_ast",
                                                 "allowed_tpm", "opp_pts", "opp_reb", "opp_ast",
                                                 "opp_tpm", "prior_gp", "tgi", "reb")]
    tkeep = ["date", "team", "rest_days", "b2b", "three_in_four", "games_last7", "tgi",
             "late_season", "tank_flag", "early_season", "prior_winpct", "prior_close_rate",
             "prior_bench_share", "prior_3pa_rate", "prior_team_margin", "prior_pace",
             "prior_foul_rate", "prior_close_starter_min", "roster_continuity",
             "def_allowed_pts_prior", "def_allowed_reb_prior", "def_allowed_ast_prior",
             "def_allowed_tpm_prior", "opp_prior_winpct", "opp_prior_team_margin"]
    t2 = t26[[c for c in tkeep if c in t26.columns]].drop_duplicates(["date", "team"])
    m = m.merge(t2, on=["date", "team"], how="left")
    # opponent defense prior for selected stat: merge opponent team row by date+opp; opponent team name from t26
    team_opp = t26[["date", "team", "opp"]].drop_duplicates(["date", "team"]).rename(columns={"team": "opp", "opp": "team_opp"})
    # Actually get opponent name per player team/date
    m = m.merge(t26[["date", "team", "opp"]].drop_duplicates(["date", "team"]).rename(columns={"opp": "opp_name"}), on=["date", "team"], how="left")
    od = t26[["date", "team", "def_allowed_pts_prior", "def_allowed_reb_prior",
              "def_allowed_ast_prior", "def_allowed_tpm_prior"]].rename(
        columns={"team": "opp_name", "def_allowed_pts_prior": "opp_def_pts",
                 "def_allowed_reb_prior": "opp_def_reb", "def_allowed_ast_prior": "opp_def_ast",
                 "def_allowed_tpm_prior": "opp_def_tpm"}).drop_duplicates(["date", "opp_name"])
    m = m.merge(od, on=["date", "opp_name"], how="left")
    smap = {"pts": "opp_def_pts", "reb": "opp_def_reb", "ast": "opp_def_ast", "tpm": "opp_def_tpm"}
    m["opp_allowed_stat_prior"] = [row.get(smap.get(st, ""), np.nan) for row, st in zip(m.to_dict("records"), m["stat"])]
    # PBP prior features (2026-27)
    if "player_q4_close_min_prior3" in m.columns:
        pass
    elif len(pbp_player):
        pp = pbp_player[pbp_player["season"] == "2026-27"][["date", "pid", "player_q4_close_min_prior3"]].drop_duplicates(["date", "pid"])
        m = m.merge(pp, on=["date", "pid"], how="left")
    else:
        m["player_q4_close_min_prior3"] = np.nan
    if len(pbp_team):
        pt = pbp_team[pbp_team["season"] == "2026-27"].copy()
        ptcols = [c for c in pt.columns if c.startswith("pbp_")]
        m = m.merge(pt[["date", "team"] + ptcols].drop_duplicates(["date", "team"]), on=["date", "team"], how="left")
    else:
        m["pbp_prior_starter_share5"] = np.nan
        m["pbp_prior_vet_share5"] = np.nan
        m["pbp_starter_share_trend"] = np.nan
    # parent features
    m["z_mean"] = (pd.to_numeric(m["line"], errors="coerce") - pd.to_numeric(m["prior_stat_mean"], errors="coerce")) / pd.to_numeric(m["prior_stat_sd"], errors="coerce").replace(0, np.nan)
    m["min_mean"] = pd.to_numeric(m["prior_mean_min"], errors="coerce")
    m["min_sd"] = pd.to_numeric(m["prior_std_min"], errors="coerce")
    m["pct_min24"] = pd.to_numeric(m["prior_pct_min24"], errors="coerce")
    m["pct_min20"] = pd.to_numeric(m["prior_pct_min20"], errors="coerce")
    m["veteran"] = pd.to_numeric(m["vet"], errors="coerce").fillna(0.0)
    m["tank_flag"] = pd.to_numeric(m["tank_flag"], errors="coerce").fillna(0.0)
    # F3 favorite / expected close from prior team strength (causal proxy)
    own_w = pd.to_numeric(m["prior_winpct"], errors="coerce")
    opp_w = pd.to_numeric(m["opp_prior_winpct"], errors="coerce")
    m["team_fav"] = (own_w >= opp_w).astype(float)
    m.loc[own_w.isna() | opp_w.isna(), "team_fav"] = np.nan
    m["dog"] = (1.0 - m["team_fav"]).astype(float)
    own_m = pd.to_numeric(m["prior_team_margin"], errors="coerce")
    opp_m = pd.to_numeric(m["opp_prior_team_margin"], errors="coerce")
    m["expected_close"] = ((own_m - opp_m).abs() <= 8.0).astype(float)
    m.loc[own_m.isna() | opp_m.isna(), "expected_close"] = np.nan
    m["tank_vet"] = m["tank_flag"] * m["veteran"]
    m["tank_vet_close"] = m["tank_flag"] * m["veteran"] * m["expected_close"].fillna(0.0)
    # candidates
    m["c_sched_min_load7"] = pd.to_numeric(m["games_last7"], errors="coerce") * m["min_mean"]
    m["c_sched_travel_b2b"] = np.nan
    m["c_mkt_line_sd"] = np.nan
    m["c_mkt_prob_sd"] = np.nan
    # DNP exclude: require player box row stats nonnull (min>0 in history) -> matched feature rows already played
    n_before = len(m)
    m = m[m["prior_stat_mean"].notna() & m["min_mean"].notna() & m["rest_days"].notna()].copy()
    m["gid_cluster"] = "NBA::" + m["gid"].astype(str)
    m["p_market"] = m["mid"].astype(float)
    # ensure Brier/ROI columns exist
    log(f"F3 NBA panel rows={len(m)}/{n_before} dates={m['date'].nunique()} pid_match={pid_match:.3f} "
        f"markets={m['market'].value_counts().to_dict()}")
    cov = {"rows": int(len(m)), "dates": int(m["date"].nunique()),
           "min_date": str(m["date"].min()) if len(m) else None,
           "max_date": str(m["date"].max()) if len(m) else None,
           "markets": m["market"].value_counts().to_dict() if len(m) else {},
           "gids": int(m["gid"].nunique()) if len(m) else 0,
           "pid_match": pid_match}
    return m, cov


def fit_final_models(hist, model_feats, markets):
    out = {}
    for mname, feats in model_feats.items():
        for mkt in markets:
            tr = hist[(hist["market"] == mkt) & hist["y"].notna() & hist["p_market"].notna()]
            f = [x for x in feats if x in hist.columns]
            if len(tr) < 80 or not f:
                continue
            X = tr[f].to_numpy(float)
            cov = np.isfinite(X).mean(axis=0)
            if cov.max() < 0.01:
                continue
            out[(mname, mkt)] = fit_offset(X, tr["y"].to_numpy(float),
                                           logit_p(tr["p_market"].to_numpy(float)), l2=25.0)
    return out


def predict_f3_models(panel, fits, model_feats, markets):
    preds = {}
    if panel is None or len(panel) == 0:
        return {m: np.array([]) for m in model_feats}
    for mname, feats in model_feats.items():
        p = np.full(len(panel), np.nan)
        f = [x for x in feats if x in panel.columns]
        if not f:
            preds[mname] = np.clip(p, 1e-5, 1 - 1e-5)
            continue
        for mkt in markets:
            mask = (panel["market"] == mkt).to_numpy()
            if not mask.any() or (mname, mkt) not in fits:
                continue
            mdl = fits[(mname, mkt)]
            mid = panel.loc[mask, "mid"].to_numpy(float)
            p[mask] = predict_offset(mdl, panel.loc[mask, f].to_numpy(float), logit_p(mid))
        preds[mname] = np.clip(p, 1e-5, 1 - 1e-5)
    return preds


def run_frozen_verification(panel, p_model, variant_id):
    log("frozen_evaluator + blind_recompute on primary F3 predictions")
    preds_path = os.path.join(WORK, "f3_preds_tmp.csv")
    eval_path = os.path.join(WORK, "f3_eval_tmp.json")
    claimed_path = os.path.join(WORK, "f3_claimed_tmp.json")
    out = pd.DataFrame({
        "ticker": panel["ticker"].astype(str).to_numpy(),
        "gid": panel["gid_cluster"].astype(str).to_numpy(),
        "date": panel["date"].astype(str).to_numpy(),
        "outcome": panel["hit"].astype(float).to_numpy(),
        "p_market": np.clip(panel["mid"].to_numpy(float), 1e-5, 1 - 1e-5),
        "p_model": np.clip(np.asarray(p_model, float), 1e-5, 1 - 1e-5),
    })
    out.to_csv(preds_path, index=False)
    frozen = {"ran": False}; blind = {"ran": False}
    try:
        cmd = [sys.executable, FROZEN_EVAL, "eval", "--preds", preds_path,
               "--study-id", STUDY, "--variant-id", variant_id,
               "--family", "fbq759_env_tanking_motivation", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", eval_path]
        r = subprocess.run(cmd, capture_output=True, text=True)
        frozen["ran"] = (r.returncode == 0)
        frozen["returncode"] = r.returncode
        frozen["stderr_tail"] = r.stderr[-500:]
        if os.path.exists(eval_path):
            with open(eval_path) as fh:
                ej = json.load(fh)
            met = ej.get("metrics", ej) if isinstance(ej, dict) else {}
            frozen["metrics"] = met
            claimed = {"n": met.get("n"), "brier": met.get("brier"),
                       "log_loss": met.get("log_loss"), "roi_post_fee": met.get("roi_post_fee")}
            with open(claimed_path, "w") as fh:
                json.dump(claimed, fh, indent=2)
            cmd2 = [sys.executable, BLIND, "--preds", preds_path, "--claimed", claimed_path,
                    "--tol", "0.01", "--min-n", "40", "--liquidity", "taker",
                    "--fee-series", "standard", "--json"]
            r2 = subprocess.run(cmd2, capture_output=True, text=True)
            blind["ran"] = True
            blind["returncode"] = r2.returncode
            blind["stdout_tail"] = r2.stdout[-3000:]
            blind["stderr_tail"] = r2.stderr[-500:]
            try:
                blind["parsed"] = json.loads(r2.stdout)
            except Exception:
                pass
        else:
            frozen["stdout_tail"] = r.stdout[-1000:]
    finally:
        for p in [preds_path, eval_path, claimed_path]:
            try:
                if os.path.exists(p):
                    os.remove(p)
            except Exception:
                pass
    log(f"frozen ran={frozen['ran']} blind ran={blind['ran']} rc={blind.get('returncode')}")
    return {"frozen": frozen, "blind": blind,
            "tmp_files_deleted": not any(os.path.exists(os.path.join(WORK, f)) for f in
                                         ["f3_preds_tmp.csv", "f3_eval_tmp.json", "f3_claimed_tmp.json"])}


def main():
    res = {"study": STUDY, "generated_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
           "script": STEM + ".py",
           "config": {"seed": SEED, "B_boot": B_BOOT, "taker_fee": TAKER, "edge_min": EDGE_MIN,
                      "nov_excl": sorted(NOV_EXCL),
                      "folds": {"F1": {"train": ["2023-24"], "test": ["2024-25"]},
                                "F2": {"train": ["2023-24", "2024-25"], "test": ["2025-26"]}},
                      "F3": "frozen all-historical fit -> Dec-2026 Kalshi panel"}}
    bx, gid_home = load_box_and_home()
    gid_season = bx.drop_duplicates("gid").set_index("gid")["season"].to_dict()
    dob_map = {}
    try:
        pf = pd.read_pickle(NBA_PF)[["pid", "dob"]].dropna().drop_duplicates("pid")
        dob_map = {str(r.pid): str(r.dob)[:10] for r in pf.itertuples(index=False)}
    except Exception:
        pass
    team_feat = build_team_features(bx, gid_home)
    pcommon, pstat = build_player_features(bx, dob_map)
    pbp_team, pbp_player = parse_pbp_metrics(bx, dob_map, gid_season)
    odds_mkt = build_odds_market_features()
    # merge player PBP prior into pcommon before historical panel build
    if len(pbp_player):
        pp = pbp_player[["gid", "pid", "player_q4_close_min_prior3"]].drop_duplicates(["gid", "pid"])
        pcommon = pcommon.merge(pp, on=["gid", "pid"], how="left")
    else:
        pcommon["player_q4_close_min_prior3"] = np.nan

    hist = load_hist_panel(NBA_BASE, pcommon, pstat, team_feat, odds_mkt)
    if len(pbp_team):
        pt = pbp_team.copy()
        ptcols = [c for c in pt.columns if c.startswith("pbp_")]
        hist = hist.merge(pt[["gid", "team"] + ptcols].drop_duplicates(["gid", "team"]), on=["gid", "team"], how="left")
    else:
        hist["pbp_prior_starter_share5"] = np.nan
        hist["pbp_prior_vet_share5"] = np.nan
        hist["pbp_starter_share_trend"] = np.nan
    # merge player_q4_close_min_prior3 into hist (pcommon already merged before hist build -> check)
    if "player_q4_close_min_prior3" not in hist.columns:
        if "player_q4_close_min_prior3" in pcommon.columns:
            hist = hist.merge(pcommon[["gid", "pid", "player_q4_close_min_prior3"]].drop_duplicates(["gid", "pid"]),
                              on=["gid", "pid"], how="left")
        else:
            hist["player_q4_close_min_prior3"] = np.nan
    # fill pbp interaction columns on hist
    hist["pbp_prior_vet_share5"] = pd.to_numeric(hist.get("pbp_prior_vet_share5"), errors="coerce")
    hist["tank_vet_close_pbp"] = (pd.to_numeric(hist["tank_flag"], errors="coerce").fillna(0.0)
                                  * pd.to_numeric(hist["veteran"], errors="coerce").fillna(0.0)
                                  * pd.to_numeric(hist["expected_close"], errors="coerce").fillna(0.0)
                                  * hist["pbp_prior_vet_share5"])
    # ensure pcommon/team_feat have 2026-27 for F3
    log(f"hist ready rows={len(hist)}")

    # ---------------- historical walk-forward ----------------
    folds = [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])]
    hist_rows, formal, oos_store = [], [], {}
    hist_roi_store = {}
    for fold, tr_s, te_s in folds:
        tr_mask = hist["season"].isin(tr_s)
        te_mask = hist["season"].isin(te_s)
        if tr_mask.sum() < 100 or te_mask.sum() < 30:
            continue
        overlap = len(set(hist.loc[tr_mask, "gid"].astype(str)) & set(hist.loc[te_mask, "gid"].astype(str)))
        tr = hist.loc[tr_mask].copy()
        te = hist.loc[te_mask].copy()
        for c in ["p_market", "y", "ask_yes", "ask_no", "line"]:
            tr[c] = pd.to_numeric(tr[c], errors="coerce")
            te[c] = pd.to_numeric(te[c], errors="coerce")
        tr, te, thr = add_fold_features(tr, te, team_feat, tr_s)
        markets = sorted(te["market"].dropna().unique().tolist())
        log(f"{fold}: train={len(tr)} test={len(te)} overlap={overlap} thresholds={thr}")
        # parent first
        p_parent = fit_predict_by_market(tr, te, MODEL_FEATS["PARENT"], markets)
        p_models = {}
        for mname, feats in MODEL_FEATS.items():
            f = [x for x in feats if x in tr.columns and x in te.columns]
            if not f:
                continue
            # coverage check
            tr_cov = np.isfinite(tr[f].to_numpy(float)).mean() if len(tr) else 0.0
            te_cov = np.isfinite(te[f].to_numpy(float)).mean() if len(te) else 0.0
            # for univariate models, feature coverage; for combined models require at least one added feature coverage
            added = [x for x in feats if x not in PARENT_FEATS]
            if added:
                a_tr = np.isfinite(tr[added].to_numpy(float)).mean() if len(added) else 0.0
                a_te = np.isfinite(te[added].to_numpy(float)).mean() if len(added) else 0.0
                if a_tr < 0.01 or a_te < 0.01:
                    p_models[mname] = None
                    continue
            p = fit_predict_by_market(tr, te, feats, markets)
            p_models[mname] = p
        # evaluate models
        fold_store = {}
        for mname in MODEL_FEATS:
            p = p_models.get(mname)
            if p is None or not np.isfinite(p).any():
                continue
            if mname == "PARENT":
                # evaluate parent vs market; vs parent is 0
                rec, fm = eval_model_vs(te, p, p, f"{fold}_{mname}", mname, fold, "ALL")
                if rec:
                    rec["gid_overlap"] = overlap
                    hist_rows.append(rec); formal += fm
                fold_store[mname] = p
                continue
            rec, fm = eval_model_vs(te, p, p_parent, f"{fold}_{mname}", mname, fold, "ALL")
            if rec:
                rec["gid_overlap"] = overlap
                hist_rows.append(rec); formal += fm
            fold_store[mname] = p
            if mname in HYPO_MODELS or mname in ("H1_FLAT", "H3_CONTRAST", "H1_PBP", "H4_PBP"):
                for mkt in markets:
                    if mkt == "ALL":
                        continue
                    mm = (te["market"] == mkt).to_numpy()
                    if mm.sum() < 50:
                        continue
                    rec2, fm2 = eval_model_vs(te.loc[mm], p[mm], p_parent[mm],
                                              f"{fold}_{mname}_{mkt}", mname, fold, mkt)
                    if rec2:
                        rec2["gid_overlap"] = overlap
                        hist_rows.append(rec2); formal += fm2
        # H1 interaction vs flat comparison
        if fold_store.get("H1_INTER") is not None and fold_store.get("H1_FLAT") is not None:
            p_int = fold_store["H1_INTER"]; p_flat = fold_store["H1_FLAT"]
            ok = np.isfinite(p_int) & np.isfinite(p_flat) & np.isfinite(te["y"].to_numpy(float))
            if ok.sum() >= 30:
                sub = te.loc[ok]; y = sub["y"].to_numpy(float)
                db = (p_flat[ok] - y) ** 2 - (p_int[ok] - y) ** 2
                dl = logloss_vec(p_flat[ok], y) - logloss_vec(p_int[ok], y)
                ci_d, p_d = cluster_boot(db, sub["date"].astype(str).values, label=f"{fold}_H1int_vs_flat_d")
                ci_g, p_g = cluster_boot(db, sub["gid"].astype(str).values, label=f"{fold}_H1int_vs_flat_g")
                rec = {"sport": "NBA", "fold": fold, "model": "H1_INTER_vs_H1_FLAT",
                       "market": "ALL", "baseline": "H1_FLAT", "n": int(len(sub)),
                       "n_dates": int(sub["date"].nunique()), "gid_overlap": overlap,
                       "dBrier_vs_market": float(db.mean()), "dBrier_ci_date": ci_d,
                       "dBrier_p_date": p_d, "dBrier_ci_gid": ci_g, "dBrier_p_gid": p_g,
                       "dLogLoss_vs_market": float(dl.mean()), "p_value": p_d if p_d is not None else p_g}
                hist_rows.append(rec)
                formal.append({"family": "hist_h1_vs_flat", "stage": "hist", "sport": "NBA",
                               "fold": fold, "model": "H1_INTER_vs_H1_FLAT", "market": "ALL",
                               "metric": "brier", "n": rec["n"], "n_dates": rec["n_dates"],
                               "delta": rec["dBrier_vs_market"], "ci_date": ci_d, "ci_gid": ci_g,
                               "p_value": rec["p_value"], "p_gid": p_g})
        # H3 persistence diagnostic: next-game stat z after prior vol vs conv slump
        if fold in ("F1", "F2"):
            te_diag = te.copy()
            # z_stat is current-game stat z relative to prior mean
            vol_only = (pd.to_numeric(te_diag["vol_slump_prior"], errors="coerce") == 1) & (pd.to_numeric(te_diag["conv_slump_prior"], errors="coerce") != 1)
            conv_only = (pd.to_numeric(te_diag["conv_slump_prior"], errors="coerce") == 1) & (pd.to_numeric(te_diag["vol_slump_prior"], errors="coerce") != 1)
            z = pd.to_numeric(te_diag["stat_z"], errors="coerce")
            okv = vol_only & np.isfinite(z); okc = conv_only & np.isfinite(z)
            if okv.sum() >= 20 and okc.sum() >= 20:
                sub_v = te_diag.loc[okv]; sub_c = te_diag.loc[okc]
                mv = float(z[okv].mean()); mc = float(z[okc].mean())
                # stage game-level deltas for cluster bootstrap (conv - vol pair approximation via means on union)
                diff = mc - mv
                nv = int(okv.sum()); nc = int(okc.sum())
                ci_d, p_d = cluster_boot_diff(z[okc].to_numpy(), z[okv].to_numpy(),
                                              sub_c["date"].astype(str).values, sub_v["date"].astype(str).values,
                                              label=f"{fold}_h3persist_d")
                ci_g, p_g = cluster_boot_diff(z[okc].to_numpy(), z[okv].to_numpy(),
                                              sub_c["gid"].astype(str).values, sub_v["gid"].astype(str).values,
                                              label=f"{fold}_h3persist_g")
                rec = {"sport": "NBA", "fold": fold, "model": "H3_PERSISTENCE_CONV_MINUS_VOL",
                       "market": "ALL", "n": nv + nc, "n_vol_only": nv, "n_conv_only": nc,
                       "mean_z_conv_only": mc, "mean_z_vol_only": mv, "delta_conv_minus_vol": diff,
                       "ci_date": ci_d, "ci_gid": ci_g, "p_value": p_d if p_d is not None else p_g}
                hist_rows.append(rec)
                formal.append({"family": "hist_persistence", "stage": "hist", "sport": "NBA",
                               "fold": fold, "model": "H3_PERSISTENCE_CONV_MINUS_VOL",
                               "market": "ALL", "metric": "mean_z_diff", "n": nv + nc,
                               "delta": diff, "ci_date": ci_d, "ci_gid": ci_g,
                               "p_value": rec["p_value"], "p_gid": p_g})
                log(f"{fold} H3 persistence: mean_z vol_only={mv:.3f} conv_only={mc:.3f} diff={diff:.3f}")
        # ROI on key models (hypotheses + candidates)
        for mname in ["PARENT"] + HYPO_MODELS + ["H1_FLAT"] + CAND_MODELS:
            p = fold_store.get(mname)
            if p is None or not np.isfinite(p).any():
                continue
            ro, rf = eval_roi_hist(te, p, f"{fold}_{mname}", mname, fold)
            formal += rf
            for k, v in ro.items():
                v["fold"] = fold; v["model"] = mname
            fold_store[mname + "_roi"] = ro
            hist_roi_store[f"{fold}::{mname}"] = ro
        # store OOS frames for winner later (keep p_parent/predictions in memory)
        oos_store[fold] = {"te": te[["gid", "date", "season", "market", "y", "p_market", "line", "pid", "team", "stat"]].copy(),
                           "preds": fold_store, "p_parent": p_parent, "markets": markets}

    # ---------------- F3 panel + final fits ----------------
    audit = global_f3_audit()
    con = duckdb.connect()
    # add player name to pcommon for pid mapping (2026-27) from bx
    if "player" not in pcommon.columns:
        if "player" in bx.columns:
            nm = bx[bx["season"] == "2026-27"][["pid", "player"]].dropna().drop_duplicates("pid")
        elif "name" in bx.columns:
            nm = bx[bx["season"] == "2026-27"][["pid", "name"]].dropna().drop_duplicates("pid").rename(columns={"name": "player"})
        else:
            nm = pd.DataFrame({"pid": pcommon["pid"].astype(str).unique()})
            nm["player"] = ""
        pcommon = pcommon.merge(nm, on="pid", how="left")
    f3, f3_cov = build_nba_f3_panel(con, pcommon, pstat, team_feat, pbp_team, pbp_player)
    # For F3 features thresholds use all historical seasons
    nba_markets = sorted(hist["market"].dropna().unique().tolist())
    if len(f3):
        # add fold features with thresholds from all historical team table
        f3 = f3.copy()
        # treat f3 as te; tr for threshold = hist all (we only need thresholds, use add_fold_features with dummy tr=hist)
        tr_all, f3_feat, thr_all = add_fold_features(hist, f3, team_feat, ["2023-24", "2024-25", "2025-26"])
        f3 = f3_feat
        # ensure columns from add_fold_features not overwriting F3-specific p_market etc; keep f3 mid etc
        # Note add_fold_features copied and added columns; check market/mid columns preserved
        fits = fit_final_models(tr_all, MODEL_FEATS, nba_markets)
        preds_f3 = predict_f3_models(f3, fits, MODEL_FEATS, nba_markets)
        f3_score_rows, f3_formal = [], []
        f3_roi = {}
        for mname in MODEL_FEATS:
            p = preds_f3.get(mname)
            if p is None or not np.isfinite(p).any():
                continue
            sc, fo = eval_nba_f3_score(f3, p, mname, nba_markets)
            f3_score_rows += sc; formal += fo
        for mname in ["PARENT"] + HYPO_MODELS + ["H1_FLAT"] + CAND_MODELS + ["H1_PBP", "H4_PBP"]:
            p = preds_f3.get(mname)
            if p is None or not np.isfinite(p).any():
                continue
            ro, rf = eval_nba_f3_roi(f3, p, mname, nba_markets)
            f3_roi[mname] = ro; formal += rf
    else:
        f3_score_rows, f3_formal = [], []
        f3_roi = {}
        preds_f3 = {}
        thr_all = {}

    # ---------------- multiplicity ----------------
    formal_summary = {}
    if formal:
        pv = [x.get("p_value") for x in formal]
        qbh = bh_q(pv); qholm = holm_adj(pv)
        for i, x in enumerate(formal):
            x["q_bh"] = float(qbh[i]); x["q_holm"] = float(qholm[i])
            if x.get("p_gid") is not None:
                pass
        # BH/Holm within family? Also global. We report global and family-specific pass counts
        formal_summary = {"n": len(formal),
                          "pass_bh": int(sum((x.get("q_bh") is not None and x["q_bh"] <= 0.05 and x.get("delta", 0) > 0) for x in formal)),
                          "pass_holm": int(sum((x.get("q_holm") is not None and x["q_holm"] <= 0.05 and x.get("delta", 0) > 0) for x in formal)),
                          "by_family": {}}
        for fam in sorted(set(x["family"] for x in formal)):
            sub = [x for x in formal if x["family"] == fam]
            formal_summary["by_family"][fam] = {
                "n": len(sub),
                "pass_bh_pos": int(sum((x.get("q_bh") is not None and x["q_bh"] <= 0.05 and x.get("delta", 0) > 0) for x in sub)),
                "pass_holm_pos": int(sum((x.get("q_holm") is not None and x["q_holm"] <= 0.05 and x.get("delta", 0) > 0) for x in sub)),
            }

    # ---------------- model summary / winners ----------------
    hist_df = pd.DataFrame(hist_rows) if hist_rows else pd.DataFrame()
    model_summary = {}
    if len(hist_df):
        for m in sorted(set(hist_df["model"])):
            sub = hist_df[(hist_df["model"] == m) & (hist_df["market"] == "ALL")]
            if len(sub) and "dBrier_vs_market" in sub:
                model_summary[m] = float(pd.to_numeric(sub["dBrier_vs_market"], errors="coerce").mean())
    winners = {}
    for h in HYPO_MODELS:
        vs = [model_summary.get(h) for _ in [0]]
        winners[h] = model_summary.get(h)
    # best arm by mean dBrier vs market across F1/F2 (ALL), excluding PARENT baseline
    cand_valid = {m: v for m, v in model_summary.items() if m != "PARENT" and np.isfinite(v)}
    best_model = max(cand_valid, key=cand_valid.get) if cand_valid else "H1_INTER"

    # ---------------- gates ----------------
    def get_recs(model, fold, market="ALL", metric_key="dBrier_vs_market"):
        if len(hist_df) == 0:
            return []
        sub = hist_df[(hist_df["model"] == model) & (hist_df["fold"] == fold) & (hist_df["market"] == market)]
        return sub.to_dict("records")

    def hist_gate(model):
        det = {}
        ok_all = True
        for fold in ["F1", "F2"]:
            rs = get_recs(model, fold, "ALL")
            if not rs:
                det[fold] = {"available": False, "pass": False}
                ok_all = False
                continue
            r = rs[0]
            # find formal q for this model/fold/market vs market and vs parent
            f_m = [x for x in formal if x["family"] in ("hist_hypothesis", "hist_candidate") and x.get("model") == model and x.get("fold") == fold and x.get("market") == "ALL"]
            f_p = [x for x in formal if x["family"] == "hist_vs_parent" and x.get("model") == model and x.get("fold") == fold and x.get("market") == "ALL"]
            qm = f_m[0]["q_bh"] if f_m else None
            qp = f_p[0]["q_bh"] if f_p else None
            ci = r.get("dBrier_ci_date"); db = r.get("dBrier_vs_market", 0); dbp = r.get("dBrier_vs_parent", 0)
            sig = bool(db is not None and db > 0 and dbp is not None and dbp > 0 and qm is not None and qm <= 0.05 and ci and ci[0] is not None and ci[0] > 0)
            det[fold] = {"n": r.get("n"), "dBrier_vs_market": db, "dBrier_vs_parent": dbp,
                         "ci_date": ci, "q_bh_vs_market": qm, "q_bh_vs_parent": qp, "pass": sig}
            if not sig:
                ok_all = False
        # H1 interaction vs flat check
        return bool(ok_all), det

    GATE_MODELS = HYPO_MODELS + CAND_MODELS + ["H1_FLAT", "H3_CONTRAST", "H1_PBP", "H4_PBP"] + [m for m in MODEL_FEATS if m.startswith("UNI_")]
    hist_pass = {}; hist_detail = {}
    for h in HYPO_MODELS:
        ok, det = hist_gate(h)
        hist_pass[h] = ok; hist_detail[h] = det
    # other hypothesis/univariate/candidate arms
    cand_hist_pass = {}
    for m in GATE_MODELS:
        if m in HYPO_MODELS:
            continue
        ok, det = hist_gate(m)
        cand_hist_pass[m] = ok
    hist_pass["ANY"] = bool(any(list(hist_pass.values())) or any(list(cand_hist_pass.values())))
    # F3 score pass
    f3_pass = {}; f3_detail = {}
    if f3_score_rows:
        f3df = pd.DataFrame(f3_score_rows)
        for m in sorted(set(f3df["model"])):
            sub = f3df[(f3df["model"] == m) & (f3df["market"] == "ALL")]
            if not len(sub):
                continue
            r = sub.iloc[0].to_dict()
            ft = [x for x in formal if x["family"] == "f3_score" and x.get("model") == m and x.get("market") == "ALL"]
            q = ft[0]["q_bh"] if ft else None
            ok = bool(r.get("dBrier_improve", 0) > 0 and q is not None and q <= 0.05 and
                      r.get("dBrier_ci_date") and r["dBrier_ci_date"][0] is not None and r["dBrier_ci_date"][0] > 0)
            f3_pass[m] = ok
            f3_detail[m] = {"n": r.get("n"), "n_dates": r.get("n_dates"),
                            "dBrier_improve": r.get("dBrier_improve"),
                            "ci_date": r.get("dBrier_ci_date"), "q_bh": q,
                            "dLogLoss_improve": r.get("dLogLoss_improve"), "pass": ok}
    # F3 ROI pass
    f3_roi_pass = {}; f3_roi_best = {}
    for m in ["PARENT"] + HYPO_MODELS + ["H1_FLAT"] + CAND_MODELS + ["H1_PBP", "H4_PBP"]:
        ro = f3_roi.get(m, {})
        best = None; ok = False
        for lab, rec in ro.items():
            ft = [x for x in formal if x["family"] == "f3_roi" and x.get("model") == m and x.get("market") == lab]
            q = ft[0]["q_bh"] if ft else None
            ci_d = rec.get("roi_ci_date"); ci_g = rec.get("roi_ci_gid")
            if (rec.get("n", 0) >= 50 and rec.get("dates", 0) >= 15 and rec.get("roi_net_fee", -1) > 0
                    and ci_d and ci_d[0] is not None and ci_d[0] > 0
                    and ci_g and ci_g[0] is not None and ci_g[0] > 0
                    and q is not None and q <= 0.05):
                ok = True; best = {"cell": lab, **rec, "q_bh": q}
        f3_roi_pass[m] = bool(ok); f3_roi_best[m] = best
    # hist ROI pass for hypotheses/candidates
    hist_roi_pass = {}
    if len(hist_df):
        # look at stored in oos_store fold_store
        for m in GATE_MODELS:
            ok = False; best = None
            for fold in ["F1", "F2"]:
                ro = oos_store.get(fold, {}).get("preds", {}).get(m + "_roi", {})
                for lab, rec in ro.items():
                    # formal q global (family hist_roi)
                    ft = [x for x in formal if x["family"] == "hist_roi" and x.get("model") == m and x.get("fold") == fold and x.get("market", "").split("::")[0] == lab.split("::")[0] and x.get("side", "yes") == (lab.split("_")[-1] if lab.endswith("_no") else "yes")]
                    # simpler match label
                    ft = [x for x in formal if x["family"] == "hist_roi" and x.get("model") == m and x.get("fold") == fold and x.get("market") == lab]
                    q = ft[0]["q_bh"] if ft else None
                    ci_d = rec.get("roi_ci_date"); ci_g = rec.get("roi_ci_gid")
                    if (rec.get("n", 0) >= 50 and rec.get("roi_net_fee", -1) > 0
                            and ci_d and ci_d[0] is not None and ci_d[0] > 0
                            and ci_g and ci_g[0] is not None and ci_g[0] > 0
                            and q is not None and q <= 0.05):
                        ok = True; best = {"fold": fold, "cell": lab, **rec, "q_bh": q}
            hist_roi_pass[m] = bool(ok); 
            if best: hist_roi_best = best if False else None
    # combine ROI pass (either F3 or hist)
    roi_pass = {m: bool(f3_roi_pass.get(m, False) or hist_roi_pass.get(m, False)) for m in set(list(f3_roi_pass) + list(hist_roi_pass))}
    # EDGE: model must pass hist score both folds, F3 score (secondary not strictly gate? require F3 score pass too per parent), and ROI pass, coverage gate
    cov_ok = bool(audit.get("full_f3_coverage_gate")) and len(f3) > 0
    edge_models = []
    for m in GATE_MODELS:
        hp = hist_pass.get(m, cand_hist_pass.get(m, False))
        if hp and f3_pass.get(m, False) and roi_pass.get(m, False) and cov_ok:
            edge_models.append(m)
    edge = bool(len(edge_models) > 0 and cov_ok)
    deployable_models = [m for m in GATE_MODELS
                         if hist_pass.get(m, cand_hist_pass.get(m, False)) and not roi_pass.get(m, False)]
    # DEPLOYABLE FIX requires significant predictive/risk improvement without profitable ROI claim; use hist_pass both folds (and f3 pass if available)
    deployable_ok = bool(len(deployable_models) > 0 and cov_ok)
    if edge:
        verdict = "EDGE"
    elif deployable_ok:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE" if cov_ok else "INCONCLUSIVE"

    # ---------------- maker diagnostic ----------------
    maker = run_maker_sim()
    formal_summary2 = {}
    if formal:
        pv = [x.get("p_value") for x in formal]
        qbh = bh_q(pv); qholm = holm_adj(pv)
        for i, x in enumerate(formal):
            x["q_bh"] = float(qbh[i]); x["q_holm"] = float(qholm[i])
        formal_summary2 = {"n": len(formal),
                           "pass_bh": int(sum((x.get("q_bh") is not None and x["q_bh"] <= 0.05 and x.get("delta", 0) > 0) for x in formal)),
                           "pass_holm": int(sum((x.get("q_holm") is not None and x["q_holm"] <= 0.05 and x.get("delta", 0) > 0) for x in formal)),
                           "by_family": {}}
        for fam in sorted(set(x["family"] for x in formal)):
            sub = [x for x in formal if x["family"] == fam]
            formal_summary2["by_family"][fam] = {
                "n": len(sub),
                "pass_bh_pos": int(sum((x.get("q_bh") is not None and x["q_bh"] <= 0.05 and x.get("delta", 0) > 0) for x in sub)),
                "pass_holm_pos": int(sum((x.get("q_holm") is not None and x["q_holm"] <= 0.05 and x.get("delta", 0) > 0) for x in sub)),
            }
    formal_summary = formal_summary2

    # ---------------- frozen verification on primary F3 ----------------
    primary_model = best_model if best_model in preds_f3 else "H1_INTER"
    frozen = {"frozen": {"ran": False}, "blind": {"ran": False}, "tmp_files_deleted": True, "primary": None}
    if len(f3) and primary_model in preds_f3 and np.isfinite(preds_f3[primary_model]).any():
        fv = run_frozen_verification(f3, preds_f3[primary_model], f"F3_NBA_{primary_model}_ALL_YES")
        fv["primary"] = primary_model
        frozen = fv

    # ---------------- OOS preds CSV (delete if not EDGE per disk hygiene) ----------------
    preds_deleted = False
    try:
        pred_parts = []
        if primary_model in oos_store.get("F1", {}).get("preds", {}):
            for fold in ["F1", "F2"]:
                fs = oos_store.get(fold, {})
                p = fs.get("preds", {}).get(primary_model)
                if p is not None and fs.get("te") is not None:
                    d = fs["te"].copy()
                    d["p_model"] = p
                    d["outcome"] = d["y"]
                    d["fold"] = fold
                    d["stage"] = "hist_OOS"
                    d["model"] = primary_model
                    pred_parts.append(d[["p_model", "p_market", "outcome", "date", "gid", "fold", "stage", "model", "market", "season"]])
        if len(f3) and primary_model in preds_f3:
            d = f3[["ticker", "gid", "date", "hit", "mid", "market"]].copy()
            d["p_model"] = preds_f3[primary_model]
            d["p_market"] = d["mid"]
            d["outcome"] = d["hit"]
            d["fold"] = "F3"
            d["stage"] = "F3_Dec2026"
            d["model"] = primary_model
            d["season"] = "2026-27"
            pred_parts.append(d[["p_model", "p_market", "outcome", "date", "gid", "fold", "stage", "model", "market", "season"]])
        if pred_parts:
            pd.concat(pred_parts, ignore_index=True).to_csv(PREDS_CSV, index=False)
            if verdict != "EDGE":
                os.remove(PREDS_CSV); preds_deleted = True
    except Exception as e:
        log(f"preds CSV handling error: {e}")
        try:
            if os.path.exists(PREDS_CSV) and verdict != "EDGE":
                os.remove(PREDS_CSV); preds_deleted = True
        except Exception:
            pass

    # ---------------- assemble output ----------------
    guardrails = {
        "translated_main_fair_rows_used": 0,
        "real_vig_consensus_or_kalshi_only": True,
        "et_slate_date_joins": True, "utc_date_slicing_used": False,
        "nov28_29_excluded": True,
        "sqlite_read_only_uri": True,
        "f3_global_coverage_gate": cov_ok,
        "maker_diagnostic_only": True,
        "pbp_f1_f2_train_unavailable": True,
        "h2_f1_continuity_unavailable": True,
    }
    res.update({
        "global_coverage": audit, "guardrails": guardrails,
        "hist_counts": {"NBA": int(len(hist))},
        "hist_rows": hist_rows,
        "model_summary": model_summary,
        "best_model": best_model,
        "f3_coverage": {"NBA": f3_cov},
        "f3_score": f3_score_rows,
        "f3_roi": f3_roi,
        "hist_roi": hist_roi_store,
        "maker": maker,
        "formal": formal,
        "formal_summary": formal_summary,
        "gates": {
            "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable_ok,
            "coverage_gate": cov_ok,
            "hist_pass": hist_pass, "hist_detail": hist_detail,
            "cand_hist_pass": cand_hist_pass,
            "f3_pass": f3_pass, "f3_detail": f3_detail,
            "f3_roi_pass": f3_roi_pass, "f3_roi_best": f3_roi_best,
            "hist_roi_pass": hist_roi_pass,
            "roi_pass": roi_pass,
            "edge_models": edge_models, "deployable_models": deployable_models,
            "maker_gate_pass": bool(maker.get("available") and (maker.get("n_dates") or 0) >= 15),
            "thresholds_all": thr_all,
        },
        "frozen": frozen,
        "preds_csv_deleted": preds_deleted,
        "verdict": verdict,
        "artifacts": {"script": STEM + ".py", "report": STEM + ".md", "metrics": STEM + ".json"},
        "strongest_counterargument": {
            "claim": "Tanking/motivation/rotation signals are already in sharp market prices; conditional interactions overfit and fail multiplicity.",
            "test": "Every hypothesis and new candidate is tested with strict chronological F1/F2 OOS, market offset logistic, parent-feature comparison, date/gid clustered bootstrap, global BH/Holm correction, exact ceil taker fees, real-vig/Kalshi asks, and F3 Dec-2026 execution check.",
            "empirical_check": "See gates: hist_pass/hist_detail, f3_pass/f3_detail, f3_roi_pass, hist_roi_pass, formal_summary.",
        },
    })
    res_clean = clean(res)
    out_json = untracked_path(OUT_JSON)
    out_md = untracked_path(OUT_MD)
    with open(out_json, "w") as fh:
        json.dump(res_clean, fh, indent=2)

    # ---------------- markdown report ----------------
    L = []
    A = L.append
    A(f"# FBQ-759 — Tanking, Motivation & Favorite-vs-Underdog Scripts (NBA, t2735u-e)\n")
    A(f"Generated: {res['generated_at']} | Verdict: **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_ok}) | B={B_BOOT} clustered bootstrap\n")
    A("Research only. Zero live wiring, zero bets/API/secrets; read-only SQLite via `?mode=ro`; derived parquet/pkl/json only; `shadow_sim.parquet` maker diagnostic (no maker claim). CoS-064 guardrails: real-vig consensus `nv_over` / real Kalshi asks only (`translated_main_fair` used=0), ET `slate_date` joins everywhere, full Dec-2026 F3 coverage gate, exact ceil taker fees `ceil(7*p*(1-p))/100`, DNP excluded, Nov 28-29 excluded.\n")
    A("## 1. Data, coverage and guardrails")
    A(f"- Global F3 audit: quote files={audit['quote_files']}, pregame rows={audit['rows_pregame']}, unique legs={audit['unique_legs']}, ET dates={audit['et_dates']} ({audit['min_et']}..{audit['max_et']}); Dec-2026 settled results={audit['dec2026_settled_results']} across {audit['dec2026_settled_dates']} dates; full F3 coverage gate={audit['full_f3_coverage_gate']}.")
    A(f"- Historical NBA props panel: rows={len(hist)}, seasons={hist['season'].value_counts().sort_index().to_dict()}; baseline = real-vig devigged consensus `nv_over`; DNP excluded (min>0); Nov 28-29 excluded.")
    A(f"- F3 NBA panel: rows={f3_cov.get('rows')}, ET dates={f3_cov.get('dates')} ({f3_cov.get('min_date')}..{f3_cov.get('max_date')}), games={f3_cov.get('gids')}, markets={f3_cov.get('markets')}; baseline = real Kalshi mid/ask (YES side, ask-bid<=0.05, settled results joined by ticker).")
    A(f"- PBP: slim={len(glob.glob(PBP_SLIM_GLOB))} files (2025-26), raw={len(glob.glob(PBP_RAW_GLOB))} files (2026-27); Q4 close-game rotations available only 2025-26 and 2026-27. F1/F2 training seasons 2023-24/2024-25 have no PBP, so exact PBP arms (H1_PBP/H4_PBP/PBP candidates) are F3-only and marked INCONCLUSIVE for the primary F1/F2 folds. H2 F1 also lacks 2022-23 prior-season roster for continuity (2023-24 continuity is NaN), so H2 is testable in F2 and F3 only.")
    A(f"- Box / team features: box_all + raw 2026-27 boxes (301 files) cover 2023-24..2026-27; odds_hist.db read-only closing book line dispersion joined to {100*float(pd.to_numeric(hist['mkt_n_books'], errors='coerce').notna().mean()):.1f}% of historical rows (multi-book line_sd nonnull {100*float(pd.to_numeric(hist['mkt_line_sd'], errors='coerce').notna().mean()):.1f}%); maker shadow_sim rows={maker.get('n_rows')} dates={maker.get('n_dates')} (diagnostic only, <15 dates -> no maker gate).\n")
    A("## 2. Hypotheses, features and new candidate variables")
    A("- **H1 tanking/rotation:** `tank_flag` = late_season (tgi>=67) & prior_winpct<=0.40; `tank_vet` = tank_flag×veteran(age>=30); `tank_vet_close` = tank_flag×veteran×expected_close(pregame blowout_proxy<=8); PBP version multiplies by team prior Q4-close veteran minute share (2025-26+).")
    A("- **H2 continuity:** causal roster continuity = prior-season team minutes represented by players who have appeared for the team so far this season; low = bottom tercile computed on training folds only; early = tgi<=20; interactions with pregame favorite/underdog (`early_low_cont_fav`, `early_low_cont_dog`).")
    A("- **H3 slump decomposition:** per player-stat, prior-game volume z (`fga` for pts, `tpa` for tpm, minutes for reb/ast) vs conversion z (`fg_pct` for pts, `tp_pct` for tpm, per-36 rate for reb/ast); flags vol<=-0.8 / conv<=-0.8; prior-game flags, consecutive streaks, contrast `conv-minus-vol`; plus persistence diagnostic on next-game stat z after vol-only vs conv-only slumps.")
    A("- **H4 underdog starter retention:** box proxy `prior_close_starter_min` (team prior starter minutes in close games) with high=training median; interactions `dog×kept×starter` and `dog×kept×bench`; PBP version uses team prior Q4-close starter share (2025-26+).")
    A(f"- **New t2735u candidates (>=3, from PBP/box/SQLite/DuckDB):** {', '.join(CAND_MODELS)} spanning coach/rotation microstructure (`c_rot_prior_close_starter_min`, `c_rot_pbp_q4_starter_share`, `c_rot_prior_bench_share`), scheme/shot-diet geometry (`c_diet_3pa_rate5`, `c_diet_shift`), hidden box-score luck/opportunity quality (`c_luck_xpts_resid`), schedule/fatigue/physicality (`c_sched_min_load7`, `c_sched_travel_b2b`, `c_phys_foul_rate`), and market microstructure (`c_mkt_line_sd`, `c_mkt_prob_sd`). All tested with strict WF OOS and global BH/Holm.\n")
    A("## 3. Historical OOS results (F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26)")
    A(f"- Model mean OOS dBrier improvement vs market (ALL): `{ {k: round(v,6) for k,v in sorted(model_summary.items(), key=lambda kv: -(kv[1] if kv[1] is not None else -9))[:15]} }`; best={best_model}.")
    if len(hist_df):
        show = hist_df[hist_df["market"] == "ALL"].sort_values(["fold", "dBrier_vs_market"], ascending=[True, False])
        A("")
        A("| Fold | Model | n | dBrier_vs_market | CI_date | p_date | q_BH | dBrier_vs_parent |")
        A("|---|---|---:|---:|---|---:|---:|---:|")
        for r in show.head(60).itertuples(index=False):
            ci = getattr(r, "dBrier_ci_date", None)
            q = None
            fm = [x for x in formal if x.get("family") in ("hist_hypothesis", "hist_candidate") and x.get("model") == r.model and x.get("fold") == r.fold and x.get("market") == "ALL"]
            if fm: q = fm[0].get("q_bh")
            A(f"| {r.fold} | {r.model} | {getattr(r,'n',None)} | {getattr(r,'dBrier_vs_market',float('nan')):+.6f} | {ci} | {getattr(r,'p_value',None)} | {q} | {getattr(r,'dBrier_vs_parent',float('nan')):+.6f} |")
        A("")
        # per hypothesis summary
        for h in HYPO_MODELS:
            A(f"- **{h}** hist_pass={hist_pass.get(h)} detail={json.dumps(clean(hist_detail.get(h)), separators=(',',':'))}")
    if hist_roi_store:
        A("")
        A("### Historical fee-adjusted ROI (real-vig YES/NO asks, exact ceil taker fee, flat $1 stake)")
        A("| Fold | Model | Cell | n | avg_ask | ROI_net_fee | P/L per $1 | CI_date | CI_gid | q_BH |")
        A("|---|---|---|---:|---:|---:|---:|---|---|---:|")
        for key in sorted(hist_roi_store):
            fold_k, mname = key.split("::", 1)
            if mname not in (["PARENT"] + HYPO_MODELS + ["H1_FLAT"] + CAND_MODELS):
                continue
            for lab, rec in (hist_roi_store[key] or {}).items():
                if mname in ("PARENT",) or mname in HYPO_MODELS:
                    keep = lab in ("ALL_yes", "edge_pos_yes", "edge_2pct_yes", "edge_pos_no") or lab.startswith("edge_pos::")
                else:
                    keep = lab in ("edge_pos_yes", "edge_pos_no")
                if not keep or rec.get("n", 0) < 30:
                    continue
                ft = [x for x in formal if x["family"] == "hist_roi" and x.get("model") == mname and x.get("fold") == fold_k and x.get("market") == lab]
                q = ft[0].get("q_bh") if ft else None
                A(f"| {fold_k} | {mname} | {lab} | {rec.get('n')} | {rec.get('avg_ask'):.4f} | {rec.get('roi_net_fee'):+.4f} | {rec.get('dollar_pl_per_1usd'):+.4f} | {rec.get('roi_ci_date')} | {rec.get('roi_ci_gid')} | {q} |")
    A("\n## 4. F3 Dec-2026 real Kalshi score & ROI (secondary execution check)")
    if f3_score_rows:
        f3df = pd.DataFrame(f3_score_rows)
        for m in ["PARENT"] + HYPO_MODELS + ["H1_FLAT", "H1_PBP", "H4_PBP"] + CAND_MODELS:
            sub = f3df[(f3df["model"] == m) & (f3df["market"] == "ALL")]
            if len(sub):
                r = sub.iloc[0]
                A(f"- {m}: n={int(r['n'])}, dates={int(r['n_dates'])}, dBrier={r['dBrier_improve']:+.6f}, CI_date={r['dBrier_ci_date']}, q_BH={f3_detail.get(m,{}).get('q_bh')}, dLogLoss={r['dLogLoss_improve']:+.6f}, pass={f3_pass.get(m)}")
        A("")
        A("| Model | Cell | n | dates | hit | avg_ask | ROI_net_fee | CI_date | CI_gid | q_BH |")
        A("|---|---|---:|---:|---:|---:|---:|---|---|---:|")
        for m in ["PARENT"] + HYPO_MODELS + ["H1_FLAT", "H1_PBP", "H4_PBP"] + CAND_MODELS:
            for lab, rec in (f3_roi.get(m) or {}).items():
                if lab not in ("ALL", "edge_pos", "edge_2pct") and not lab.startswith("edge_pos::"):
                    continue
                ft = [x for x in formal if x["family"] == "f3_roi" and x.get("model") == m and x.get("market") == lab]
                q = ft[0].get("q_bh") if ft else None
                A(f"| {m} | {lab} | {rec.get('n')} | {rec.get('dates')} | {rec.get('hit_rate'):.4f} | {rec.get('avg_ask'):.4f} | {rec.get('roi_net_fee'):+.4f} | {rec.get('roi_ci_date')} | {rec.get('roi_ci_gid')} | {q} |")
    else:
        A("- F3 panel unavailable/inconclusive.")
    A("\n## 5. Maker fill-conditional adverse-selection simulation (diagnostic only)")
    A(f"- available={maker.get('available')}, rows={maker.get('n_rows')}, games={maker.get('n_games')}, ET dates={maker.get('n_dates')}; ask-crosses-bid pre-tip rows={maker.get('ask_crosses_bid_rows')}, E[y | ask_crosses_bid_pretip]={maker.get('E_y_given_ask_crosses_bid_pretip')}, mean ask={maker.get('ask_crosses_bid_mean_ask')}.")
    A(f"- {maker.get('note')}. Cells={len(maker.get('cells', []))}; no maker-ROI claim made.\n")
    A("## 6. Multiplicity, verification and gates")
    A(f"- Formal tests={formal_summary.get('n')}; BH q<=0.05 positive pass={formal_summary.get('pass_bh')}; Holm pass={formal_summary.get('pass_holm')}; by family={json.dumps(clean(formal_summary.get('by_family')), separators=(',',':'))}")
    A(f"- Verdict gates: {json.dumps(clean({'verdict': verdict, 'EDGE': edge, 'DEPLOYABLE_FIX': deployable_ok, 'coverage_gate': cov_ok, 'hist_pass': hist_pass, 'cand_hist_pass': cand_hist_pass, 'f3_pass': f3_pass, 'f3_roi_pass': f3_roi_pass, 'roi_pass': roi_pass, 'edge_models': edge_models, 'maker_gate_pass': res['gates']['maker_gate_pass']}), separators=(',',':'))}")
    fr = frozen.get("frozen", {}); bl = frozen.get("blind", {})
    A(f"- Frozen evaluator: ran={fr.get('ran')}, primary={frozen.get('primary')}, metrics={json.dumps(clean(fr.get('metrics', {})), separators=(',',':'))[:1200]}; blind_recompute ran={bl.get('ran')}, rc={bl.get('returncode')}; tmp preds deleted={frozen.get('tmp_files_deleted')}; main OOS preds CSV deleted per disk hygiene (verdict!=EDGE)={preds_deleted}.")
    A("\n## 7. Verdict and strongest counterargument")
    A(f"- **{verdict}**. EDGE requires OOS Brier/log-loss improvement over parent and market in both F1/F2, fee-adjusted ROI>0 with both date/gid clustered CI lower bounds>0, BH/Holm q<=0.05, >=50 bets and full F3 coverage. DEPLOYABLE FIX requires a significant predictive/risk improvement without a profitable ROI claim. PBP-specific arms are F3-only (F1/F2 training lacks PBP), so their primary-fold result is INCONCLUSIVE; the proxy versions are the primary testable arms.")
    A(f"- Strongest counterargument: {res['strongest_counterargument']['claim']} Empirical check: {res['strongest_counterargument']['empirical_check']}")
    A(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; intermediate cache/temp prediction files deleted per disk hygiene.")
    with open(out_md, "w") as fh:
        fh.write("\n".join(L) + "\n")

    # ---------------- MASTER_FINDINGS append ----------------
    appended = False
    try:
        marker = f"<!-- {STUDY} {STEM} -->"
        with open(MASTER, "r") as fh:
            txt = fh.read()
        if marker not in txt:
            lines = [
                f"\n{marker}",
                f"## {STUDY} verified summary ({datetime.utcnow().strftime('%Y-%m-%d')})",
                f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_ok}); NBA real-vig `nv_over` only (translated_main_fair=0), DNP excluded, ET joins, Nov 28-29 excluded; F3 coverage gate={cov_ok} (ET dates={audit['et_dates']}, legs={audit['unique_legs']}, Dec settled={audit['dec2026_settled_results']}).",
                f"2. **Historical OOS (F1/F2):** hist panel n={len(hist)}; best model={best_model} mean dBrier_vs_market={model_summary.get(best_model)}; formal tests={formal_summary.get('n')}, positive BH q<=0.05 pass={formal_summary.get('pass_bh')}, Holm pass={formal_summary.get('pass_holm')}; hist_pass={hist_pass}.",
                f"3. **F3 / ROI:** F3 NBA panel rows={f3_cov.get('rows')} dates={f3_cov.get('dates')}; f3_pass={f3_pass}; f3_roi_pass={f3_roi_pass}; fee-adjusted taker ROI reported with both date and gid clustered CIs; no synthetic-ask ROI claim.",
                f"4. **H1-H4 / candidates:** H1 tank_vet_close, H2 early_low_cont favorite/dog, H3 volume-vs-conversion slump separation, H4 underdog starter retention, and {len(CAND_MODELS)} new PBP/box/SQLite candidates tested; PBP-exact arms F3-only (F1/F2 training lacks PBP) and H2 F1 lacks prior roster -> marked INCONCLUSIVE for those folds; maker diagnostic shadow_sim dates={maker.get('n_dates')} (<15) no maker claim.",
                f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `.json`, `.md`; frozen_evaluator ran={fr.get('ran')} blind_recompute ran={bl.get('ran')} rc={bl.get('returncode')}; temp/cache deleted=True; main OOS preds CSV deleted per non-EDGE disk hygiene={preds_deleted}; read-only SQLite, no bets/APIs/secrets/live wiring, no git commit or push.",
            ]
            with open(MASTER, "a") as fh:
                fh.write("\n".join(lines) + "\n")
            appended = True
    except Exception as e:
        log(f"master append failed: {e}")
    res_clean["master_append"] = {"appended": appended}
    with open(out_json, "w") as fh:
        json.dump(res_clean, fh, indent=2)

    # ---------------- cleanup work cache (disk hygiene) ----------------
    try:
        for f in glob.glob(os.path.join(WORK, "*")):
            if os.path.isfile(f) and os.path.basename(f) != "run.log":
                os.remove(f)
    except Exception:
        pass
    log(f"DONE verdict={verdict} EDGE={edge} best_model={best_model} formal={formal_summary.get('n')} "
        f"bh_pass={formal_summary.get('pass_bh')} frozen_ran={fr.get('ran')} blind_ran={bl.get('ran')}")
    print(json.dumps(clean({"verdict": verdict, "EDGE": edge, "best_model": best_model,
                            "model_summary_top": dict(sorted(model_summary.items(), key=lambda kv: -(kv[1] or -9))[:10]),
                            "gates": {"hist_pass": hist_pass, "f3_pass": f3_pass, "f3_roi_pass": f3_roi_pass},
                            "formal_summary": formal_summary,
                            "coverage": {"hist": len(hist), "f3": f3_cov},
                            "frozen_ran": fr.get("ran"), "blind_ran": bl.get("ran"),
                            "maker_dates": maker.get("n_dates"), "preds_deleted": preds_deleted}),
                     indent=2, default=str))


if __name__ == "__main__":
    main()
