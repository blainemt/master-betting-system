#!/usr/bin/env python3
"""FBQ-606 / IDEA-396: Execution Breakthrough -- Post-Fill Markout Toxicity
Classifier ("Quiet-Book" Gate) for Passive Kalshi Maker Quotes.

Research only.  Zero live wiring, zero orders/APIs, zero DB writes, no secrets,
no git push.  All new artifacts stay under research/freebuff_runs/.

Read-only inputs:
  - research/model_continuous/quote_time_log/log/snap_*.parquet (real Kalshi quotes)
  - research/forward_tracker/results.jsonl (settled yes/no)
  - research/freebuff_runs/fbq404_work/shadow_sim.parquet via maker_fill_simulator.py
    (raw shadow_quotes.db was offloaded by Backup Bot; never searched/opened)
  - research/freebuff_runs/fs_parlay_legs.parquet (consensus_main real-vig, NBA)
  - research/freebuff_runs/fs_nba_base.parquet (NBA PBP/box derived features)
  - data/odds_hist.db via sqlite URI 'file:...?mode=ro' (multi-season NBA props)
  - data/raw/nba_box/*.json, data/raw/nba_v2/box/*.json, data/raw/nhl_box/*.json
    (DNP exclusion, ET slate-date joins; never raw UTC [:10] on box JSON)

Guardrails (CoS-064, mandatory):
  G1 No synthetic-ask ROI: F3 uses real Kalshi bids/asks; F1/F2 uses real-vig
     consensus_main only (translated_main_fair rows are never used).
  G2 ET slate_date joins from game_start_utc -> America/New_York; full 15+ ET
     date Dec-2026 F3 coverage (23k+ legs); Nov 28-29 excluded; DNP excluded.
  G3 Maker-priced diagnostics use maker_fill_simulator.py against
     fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c).

Core: standardize strictly causal post-fill markout mid(t_fill+delta)-limit
across real Kalshi quote_time_log multi-snapshot quotes and the shadow cache;
test the causal Quiet-Book gate (low 5m mid velocity, tightening spread,
neutral OBI, non-marquee window) for adverse-selection reduction and
net-of-fee positive maker/taker ROI vs B1_market_close and Kalshi mid.
"""
from __future__ import annotations

import glob
import json
import math
import os
import sqlite3
import subprocess
import sys
import time
import unicodedata
import warnings
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-606"
STEM = "fbq606_exec_quiet_book_post_fill_markout_maker_gate"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = Path("/workspace/master-betting")
WORK = HERE / "fbq606_work"
WORK.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))
import maker_fill_simulator as mfs  # noqa: E402

OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
SNAP_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
FS_PARLAY = HERE / "fs_parlay_legs.parquet"
FS_NBA = HERE / "fs_nba_base.parquet"
ODDS_DB = ROOT / "data/odds_hist.db"
ET = ZoneInfo("America/New_York")

SEED = 6062026
B_BOOT = 2000
EPS = 1e-9
SPREAD_MAX = 0.05
MAKER_RATE = mfs.FEE_MAKER_RATE
TAKER_RATE = mfs.FEE_TAKER_RATE
BAD_MD = {"11-28", "11-29"}
HORIZONS = [("T-180", 135.0, 270.0, 180.0),
            ("T-90", 75.0, 135.0, 90.0),
            ("T-60", 45.0, 75.0, 60.0)]
BANDS = [("ALL35-95", 0.35, 0.95), ("35-65", 0.35, 0.65),
         ("65-80", 0.65, 0.80), ("80-95", 0.80, 0.95)]
NBA_PROP_SERIES = {"KXNBA3PT", "KXNBAREB", "KXNBAPTS", "KXNBAAST"}
NHL_PROP_SERIES = {"KXNHLPTS"}
_GROUPS = ["ticker", "side"]
_LIMIT_COLS = [("bid", "L_bid", "fill_bid"),
               ("bid1c_passive", "L_1c", "fill_1c")]
GATES = ["quiet_primary", "quiet_wide_obi", "quiet_strict_nm"]
_SEED_COUNTER = [0]


def log(msg):
    print(f"[FBQ-606 {time.time() - T0:7.1f}s] {msg}", flush=True)


def next_seed():
    _SEED_COUNTER[0] += 1
    return SEED + _SEED_COUNTER[0] * 7919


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
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def write_json_guarded(obj, path):
    """Never overwrite a git-tracked study report."""
    if path.exists():
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                            str(path.relative_to(ROOT))], capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {path.name} is git-tracked; aborting")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(clean(obj), fh, indent=1, allow_nan=False)


# ---------------------------------------------------------------------------
# Normalisation / ET joins / DNP
# ---------------------------------------------------------------------------
def norm_name(s):
    if s is None:
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", " ").replace("'", " ").replace("-", " ")
    return " ".join(s.split())


def name_parts(s):
    toks = [t for t in norm_name(s).split() if t]
    suffix = {"jr", "sr", "ii", "iii", "iv", "v"}
    while toks and toks[-1] in suffix:
        toks = toks[:-1]
    if not toks:
        return "", ""
    return toks[0][0], toks[-1]


def parse_nba_box_files():
    dnp_map = {}
    dates = set()
    files = sorted(glob.glob(str(ROOT / "data/raw/nba_box/*.json")))
    files += sorted(glob.glob(str(ROOT / "data/raw/nba_v2/box/*.json")))
    for p in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        raw = str(d.get("date", ""))
        try:
            et_date = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            et_date = raw[:10]
        if not et_date:
            continue
        dates.add(et_date)
        for team in d.get("players", []) or []:
            for st in (team.get("statistics", []) or []):
                names = st.get("names", []) or []
                nidx = {nm: i for i, nm in enumerate(names)}
                for a in st.get("athletes", []) or []:
                    ath = a.get("athlete", {}) or {}
                    disp = ath.get("displayName", "") or ""
                    vals = a.get("stats", []) or []

                    def gv(*keys):
                        for k in keys:
                            if k in nidx and nidx[k] < len(vals):
                                return vals[nidx[k]]
                        return None

                    def num(x):
                        try:
                            v = float(str(x).split("-")[0])
                            return v if np.isfinite(v) else np.nan
                        except Exception:
                            return np.nan

                    mn = num(gv("MIN", "minutes"))
                    dnp = int(bool(a.get("didNotPlay")) or (not np.isfinite(mn)) or (mn <= 0))
                    key = (et_date, norm_name(disp))
                    if key[1]:
                        dnp_map[key] = max(dnp_map.get(key, 0), dnp)
    return dnp_map, dates


def parse_nhl_box_files():
    present = set()
    dates = set()
    for p in sorted(glob.glob(str(ROOT / "data/raw/nhl_box/*.json"))):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        raw = d.get("startTimeUTC") or d.get("gameDate") or ""
        raw = str(raw)
        if "T" in raw:
            try:
                gd = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
            except Exception:
                gd = raw[:10]
        else:
            gd = raw[:10]
        if not gd:
            continue
        dates.add(gd)
        pb = d.get("playerByGameStats") or {}
        for side in ("awayTeam", "homeTeam"):
            tm = pb.get(side) or {}
            for grp in ("forwards", "defense", "goalies"):
                for pl in tm.get(grp, []) or []:
                    nm = ((pl.get("name") or {}).get("default") or "")
                    fi, last = name_parts(nm)
                    if last:
                        present.add((gd, fi, last))
    return present, dates


# ---------------------------------------------------------------------------
# Bootstrap / multiplicity / scoring helpers
# ---------------------------------------------------------------------------
def _factorize(cluster):
    cl = np.asarray(cluster, dtype=object).astype(str)
    codes, uniq = pd.factorize(cl, sort=False)
    return codes, len(uniq)


def boot_delta(diff, cluster, B=B_BOOT, seed=0):
    d = np.asarray(diff, dtype=float)
    ok = np.isfinite(d)
    d = d[ok]
    if len(d) == 0:
        return None
    codes, C = _factorize(np.asarray(cluster, dtype=object)[ok])
    if C < 2:
        return None
    sums = np.bincount(codes, weights=d, minlength=C)
    cnt = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    mb = sums[idx].sum(1) / np.maximum(cnt[idx].sum(1), 1.0)
    lo, hi = np.percentile(mb, [2.5, 97.5])
    p_two = min(1.0, (2 * min(int(np.sum(mb <= 0.0)), int(np.sum(mb >= 0.0))) + 2) / (B + 1))
    return dict(mean=float(np.mean(d)), lo=float(lo), hi=float(hi),
                p_two=float(p_two), n_clusters=int(C))


def boot_ratio_ci(num, den, cluster, B=B_BOOT, seed=0):
    num = np.asarray(num, dtype=float)
    den = np.asarray(den, dtype=float)
    if len(num) == 0:
        return None
    point = float(num.sum() / den.sum()) if den.sum() > 0 else None
    codes, C = _factorize(cluster)
    if C < 2 or den.sum() <= 0:
        return dict(point=point, lo=None, hi=None, p_pos=None, p_two=None, n_clusters=C)
    nb = np.bincount(codes, weights=num, minlength=C)
    db = np.bincount(codes, weights=den, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    nb_b = nb[idx].sum(1)
    db_b = db[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rb = np.where(db_b > 0, nb_b / db_b, np.nan)
    rb = rb[np.isfinite(rb)]
    if len(rb) < 2:
        return dict(point=point, lo=None, hi=None, p_pos=None, p_two=None, n_clusters=C)
    lo, hi = np.percentile(rb, [2.5, 97.5])
    p_pos = float((np.sum(rb <= 0.0) + 1.0) / (len(rb) + 1.0))
    p_two = float(min(1.0, (2 * min(int(np.sum(rb <= 0)), int(np.sum(rb >= 0))) + 2) / (len(rb) + 1)))
    return dict(point=point, lo=float(lo), hi=float(hi), p_pos=p_pos,
                p_two=p_two, n_clusters=int(C))


def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return np.array([]), np.array([])
    q = mfs.bh_adjust(p[ok])
    h = mfs.holm_adjust(p[ok])
    return q, h


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def fit_logit_residual(tr, cols, intercept=True, l2=1e-3):
    """Fit p = sigmoid(logit(b1) + X b) on training frame with columns y, b1."""
    arr = [np.ones(len(tr))] if intercept else []
    arr += [tr[c].to_numpy(float) for c in cols]
    X = np.column_stack(arr)
    y = tr["y"].to_numpy(float)
    off = logit(np.clip(tr["b1"].to_numpy(float), 1e-6, 1 - 1e-6))
    start = np.zeros(X.shape[1])
    pen_idx = slice(1 if intercept else 0, None)

    def obj(b):
        z = off + X @ b
        p = np.clip(expit(z), 1e-9, 1 - 1e-9)
        return -float(np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))) + 0.5 * l2 * float(np.sum(b[pen_idx] ** 2))

    res = minimize(obj, start, method="BFGS", options={"maxiter": 300})
    return res.x, bool(res.success)


def predict_logit_residual(te, b, cols, intercept=True):
    arr = [np.ones(len(te))] if intercept else []
    arr += [te[c].to_numpy(float) for c in cols]
    X = np.column_stack(arr)
    off = logit(np.clip(te["b1"].to_numpy(float), 1e-6, 1 - 1e-6))
    return expit(off + X @ b)


def score_vs_baseline(y, p_model, p_base, gid, date, B=B_BOOT):
    y = np.asarray(y, float)
    p_model = np.asarray(p_model, float)
    p_base = np.asarray(p_base, float)
    lm_b = (p_model - y) ** 2
    lb_b = (p_base - y) ** 2
    lm_l = _ll(p_model, y)
    lb_l = _ll(p_base, y)
    db = lm_b - lb_b
    dl = lm_l - lb_l
    bg = boot_delta(db, gid, B=B, seed=next_seed())
    bd = boot_delta(db, date, B=B, seed=next_seed())
    lg = boot_delta(dl, gid, B=B, seed=next_seed())
    ld = boot_delta(dl, date, B=B, seed=next_seed())
    ps = [x["p_two"] for x in (bg, bd, lg, ld) if x is not None]
    p_joint = max(ps) if ps else None
    return dict(
        delta_brier=float(np.mean(db)), delta_logloss=float(np.mean(dl)),
        brier_base=float(np.mean(lb_b)), brier_model=float(np.mean(lm_b)),
        ll_base=float(np.mean(lb_l)), ll_model=float(np.mean(lm_l)),
        ci_brier_gid=[bg["lo"], bg["hi"]] if bg else [None, None],
        ci_brier_date=[bd["lo"], bd["hi"]] if bd else [None, None],
        ci_ll_gid=[lg["lo"], lg["hi"]] if lg else [None, None],
        ci_ll_date=[ld["lo"], ld["hi"]] if ld else [None, None],
        p_brier_gid=bg["p_two"] if bg else None, p_brier_date=bd["p_two"] if bd else None,
        p_ll_gid=lg["p_two"] if lg else None, p_ll_date=ld["p_two"] if ld else None,
        p_value=float(p_joint) if p_joint is not None else None,
    )


# ---------------------------------------------------------------------------
# F3 panel: quote_time_log + results.jsonl (ET slate_date, real Kalshi quotes)
# ---------------------------------------------------------------------------
def load_results():
    out = {}
    with open(RESULTS) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if isinstance(r, dict) and r.get("ticker") and r.get("result") in ("yes", "no"):
                out[r["ticker"]] = r["result"]
    return out


def build_f3_panel():
    log("loading quote_time_log + results (read-only parquet) ...")
    res = load_results()
    con = duckdb.connect()
    rd = pd.DataFrame({"ticker": list(res.keys()), "result": list(res.values())})
    con.register("res", rd)
    q = f"""
        SELECT t.ticker, t.side, t.series, t.sport, t.market_type,
               t.game_key AS gid, t.snapshot_id, t.snapshot_ts_utc,
               t.game_start_utc, t.minutes_to_tip,
               t.bid, t.ask, (t.ask - t.bid) AS spread,
               t.yes_bid_size, t.yes_ask_size, t.volume, t.open_interest,
               t.model_p, t.player, r.result
        FROM read_parquet('{SNAP_GLOB}', union_by_name=True) t
        JOIN res r USING(ticker)
        WHERE t.side IN ('yes', 'no') AND t.pregame AND t.ask_valid
          AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
          AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {SPREAD_MAX}
          AND t.minutes_to_tip > 0 AND t.game_start_utc IS NOT NULL
    """
    df = con.execute(q).fetchdf()
    con.close()
    n_raw = len(df)
    df["gt"] = pd.to_datetime(df["game_start_utc"], utc=True)
    df["ts"] = pd.to_datetime(df["snapshot_ts_utc"], utc=True)
    # CoS-064 G2: ET slate_date from UTC game_start_utc (never raw UTC [:10])
    df["slate_date"] = df["gt"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    n_nov = int(df["slate_date"].str[5:].isin(list(BAD_MD)).sum())
    df = df[~df["slate_date"].str[5:].isin(list(BAD_MD))].copy()
    df["gid"] = df["gid"].astype(str)
    df["side"] = df["side"].astype(str)
    df["hit"] = (df["result"] == df["side"]).astype(int)
    for c in ["bid", "ask", "spread", "minutes_to_tip", "yes_bid_size", "yes_ask_size",
              "volume", "open_interest", "model_p"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    # DNP exclusion (NBA / NHL player props) with ET date joins
    nba_dnp, nba_dates = parse_nba_box_files()
    nhl_present, nhl_dates = parse_nhl_box_files()
    dates = df["slate_date"].to_numpy()
    is_nba = df["series"].isin(NBA_PROP_SERIES).to_numpy()
    is_nhl = df["series"].isin(NHL_PROP_SERIES).to_numpy()
    names = df["player"].astype("object").map(lambda x: norm_name(x) if x is not None else "")
    nm = names.to_numpy()
    dnp = np.zeros(len(df), dtype=int)
    for i in range(len(df)):
        if not (is_nba[i] or is_nhl[i]) or not nm[i]:
            continue
        d = dates[i]
        if is_nba[i]:
            if d in nba_dates:
                dnp[i] = nba_dnp.get((d, nm[i]), 0)
        else:
            if d in nhl_dates:
                fi, last = name_parts(nm[i])
                if last and (d, fi, last) not in nhl_present:
                    dnp[i] = 1
    n_dnp = int(dnp.sum())
    df = df[dnp == 0].copy()
    log(f"F3 raw filtered rows={n_raw:,} nov2829_excl={n_nov:,} dnp_dropped={n_dnp:,} kept={len(df):,}")

    # strictly causal microstructure features (prior snapshots only)
    df = df.sort_values(["ticker", "side", "ts"]).reset_index(drop=True)
    df["mid"] = (df["bid"] + df["ask"]) / 2.0
    yb = df["yes_bid_size"].fillna(0).to_numpy(float)
    ya = df["yes_ask_size"].fillna(0).to_numpy(float)
    imb_yes = (yb - ya) / (yb + ya + 1e-9)
    df["imb"] = np.where(df["side"].to_numpy() == "yes", imb_yes, -imb_yes)
    g = df.groupby(_GROUPS, sort=False)
    df["prev_ts"] = g["ts"].shift(1)
    df["prev_mid"] = g["mid"].shift(1)
    df["prev_spread"] = g["spread"].shift(1)
    df["mid2"] = g["mid"].shift(2)
    df["dt_min"] = (df["ts"] - df["prev_ts"]).dt.total_seconds() / 60.0
    df["dmid"] = df["mid"] - df["prev_mid"]
    df["v5"] = df["dmid"] / df["dt_min"].clip(lower=1e-6) * 5.0
    df["dspread"] = df["spread"] - df["prev_spread"]
    df["dmid2"] = df["mid"] - df["mid2"]
    loc = df["gt"].dt.tz_convert("America/New_York")
    df["et_hour"] = loc.dt.hour
    df["et_dow"] = loc.dt.dayofweek
    # marquee window definitions (causal calendar/slot ex ante)
    holiday = df["slate_date"].str[5:].isin(["12-24", "12-25", "12-26"])
    df["marqueeA"] = ((df["et_dow"] >= 5) | ((df["et_dow"] < 5) & (df["et_hour"] >= 18)) | holiday).astype(int)
    df["marqueeB"] = ((((df["et_dow"] >= 5) & (df["et_hour"] >= 11) & (df["et_hour"] <= 18))
                       | ((df["et_dow"] < 5) & (df["et_hour"] >= 19) & (df["et_hour"] <= 21))
                       | holiday)).astype(int)
    # future quotes within ticker-side (strictly later pre-tip snapshots)
    revmin = df.iloc[::-1].groupby(_GROUPS, sort=False)["ask"].cummin().iloc[::-1]
    df["revmin"] = revmin
    df["future_min_ask"] = df.groupby(_GROUPS, sort=False)["revmin"].shift(-1)
    df["n_future"] = df.groupby(_GROUPS, sort=False)["ts"].transform("size") - df.groupby(_GROUPS, sort=False).cumcount() - 1
    df["last_mid"] = df.groupby(_GROUPS, sort=False)["mid"].transform("last")
    KMAX = 8
    for k in range(1, KMAX + 1):
        df[f"ask{k}"] = df.groupby(_GROUPS, sort=False)["ask"].shift(-k)
        df[f"mid{k}"] = df.groupby(_GROUPS, sort=False)["mid"].shift(-k)
    df = df.drop(columns=["revmin"])

    parts = []
    for lab, lo, hi, tgt in HORIZONS:
        x = df[(df["minutes_to_tip"] > lo) & (df["minutes_to_tip"] <= hi)].copy()
        if len(x) == 0:
            continue
        x["dist"] = (x["minutes_to_tip"] - tgt).abs()
        x = x.sort_values(["ticker", "side", "dist", "ts"]).drop_duplicates(["ticker", "side"], keep="first")
        x = x[x["prev_mid"].notna() & x["future_min_ask"].notna()].copy()
        x["horizon"] = lab
        parts.append(x)
    e = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    if len(e) == 0:
        return df, e, dict(rows=0, dates=0, tickers=0, games=0)
    e["quiet_score"] = 0
    # Quiet-Book components
    e["low_vel"] = (e["v5"].abs() <= 0.01).fillna(False)
    e["tighten"] = (e["dspread"] <= 0.0).fillna(False)
    e["neutral_obi"] = (e["imb"].abs() <= 0.2).fillna(False)
    e["nonmarq_B"] = (e["marqueeB"] == 0)
    e["nonmarq_A"] = (e["marqueeA"] == 0)
    e["quiet_primary"] = e["low_vel"] & e["tighten"] & e["neutral_obi"] & e["nonmarq_B"]
    e["quiet_wide_obi"] = e["low_vel"] & e["tighten"] & (e["imb"].abs() <= 0.5).fillna(False) & e["nonmarq_B"]
    e["quiet_strict_nm"] = e["low_vel"] & e["tighten"] & e["neutral_obi"] & e["nonmarq_A"]
    e["quiet_dspread_neg"] = e["low_vel"] & (e["dspread"] < 0.0).fillna(False) & e["neutral_obi"] & e["nonmarq_B"]
    e["quiet_score"] = (e[["low_vel", "tighten", "neutral_obi", "nonmarq_B"]].astype(int).sum(axis=1))
    # fills + post-fill markout per limit variant
    askk = [e[f"ask{k}"].to_numpy(float) for k in range(1, KMAX + 1)]
    midk = [e[f"mid{k}"].to_numpy(float) for k in range(1, KMAX + 1)]
    fma = e["future_min_ask"].to_numpy(float)
    lm = e["last_mid"].to_numpy(float)
    nf = e["n_future"].to_numpy(float)
    y = e["hit"].to_numpy(float)
    for vname, Lcol, Fcol in _LIMIT_COLS:
        if vname == "bid":
            L = e["bid"].to_numpy(float)
        else:
            L = np.minimum(e["bid"].to_numpy(float) + 0.01,
                           e["ask"].to_numpy(float) - 0.01)
        e[Lcol] = L
        fill = (fma <= L + 1e-9)
        e[Fcol] = fill.astype(int)
        fillpos = np.full(len(e), -1, dtype=int)
        for k in range(KMAX, 0, -1):
            cond = askk[k - 1] <= L + 1e-9
            fillpos = np.where(cond, k, fillpos)
        mark_next = np.full(len(e), np.nan)
        mark_close = np.full(len(e), np.nan)
        for k in range(1, KMAX + 1):
            m = (fillpos == k)
            if k < KMAX:
                mark_next[m] = midk[k][m] - L[m]  # mid at snapshot k+1 after fill at k
            mark_close[m] = lm[m] - L[m]  # terminal pregame mid after fill
        # fills at last snapshot have no later pregame mid -> NaN markout
        last_fill = fill & (fillpos >= nf - 1e-9)
        mark_next[last_fill] = np.nan
        mark_close[last_fill] = np.nan
        e[f"mark_next_{vname}"] = mark_next
        e[f"mark_close_{vname}"] = mark_close
        e[f"mark_settle_{vname}"] = y - L
        e[f"fillpos_{vname}"] = fillpos
    audit = dict(
        rows=int(len(df)), n_tickers=int(df["ticker"].nunique()),
        n_dates=int(df["slate_date"].nunique()), n_games=int(df["gid"].nunique()),
        date_min=str(df["slate_date"].min()), date_max=str(df["slate_date"].max()),
        nov2829_excluded=int(n_nov), dnp_dropped=int(n_dnp),
        sports={str(k): int(v) for k, v in df["sport"].value_counts().items()},
        series_top={str(k): int(v) for k, v in df["series"].value_counts().head(12).items()},
        f3_coverage_gate=bool(df["slate_date"].nunique() >= 15 and df["ticker"].nunique() >= 23000),
        entries=int(len(e)),
        entries_by_horizon={str(k): int(v) for k, v in e["horizon"].value_counts().items()},
    )
    return df, e, audit


def gate_mask(e, gname):
    if gname in e.columns:
        return np.asarray(e[gname].fillna(False).to_numpy(), dtype=bool)
    raise ValueError(gname)


def eval_gate_reduction(eb, fill_col, gate_mask_arr, mark_col=None, B=B_BOOT):
    """Paired cluster bootstrap of adverse-selection reduction (ungated -> gated)."""
    n = len(eb)
    if n == 0:
        return None
    hit = eb["hit"].to_numpy(float)
    f_u = eb[fill_col].to_numpy(float)
    g_m = np.asarray(gate_mask_arr, bool).astype(float)
    f_g = f_u * g_m
    rec = dict(n=int(n), n_gated=int(g_m.sum()), n_fill_ungated=int(f_u.sum()),
               n_fill_gated=int(f_g.sum()),
               n_dates=int(eb["slate_date"].nunique()),
               n_dates_gated=int(eb.loc[g_m > 0, "slate_date"].nunique()))
    if mark_col is None:
        if f_u.sum() <= 0 or f_g.sum() <= 0 or g_m.sum() <= 0:
            rec["status"] = "skipped_no_fill"
            return rec
        as_u = float(hit[f_u > 0].mean() - hit.mean())
        as_g = float(hit[f_g > 0].mean() - hit[g_m > 0].mean())
        rec.update(as_ungated=as_u, as_gated=as_g,
                   abs_as_ungated=abs(as_u), abs_as_gated=abs(as_g),
                   reduction=(float(1.0 - abs(as_g) / abs(as_u)) if abs(as_u) > 1e-9 else None))
        for cl, sd in [("gid", 0), ("slate_date", 100003)]:
            codes, C = _factorize(eb[cl])
            if C < 2:
                continue
            nc = np.bincount(codes, minlength=C).astype(float)
            ngc = np.bincount(codes, weights=g_m, minlength=C)
            fuc = np.bincount(codes, weights=f_u, minlength=C)
            fgc = np.bincount(codes, weights=f_g, minlength=C)
            yc = np.bincount(codes, weights=hit, minlength=C)
            ygc = np.bincount(codes, weights=hit * g_m, minlength=C)
            yfuc = np.bincount(codes, weights=hit * f_u, minlength=C)
            yfgc = np.bincount(codes, weights=hit * f_g, minlength=C)
            rng = np.random.default_rng(next_seed() + sd)
            idx = rng.integers(0, C, size=(B, C))
            N = nc[idx].sum(1)
            NG = ngc[idx].sum(1)
            FU = fuc[idx].sum(1)
            FG = fgc[idx].sum(1)
            Y = yc[idx].sum(1)
            YG = ygc[idx].sum(1)
            YFU = yfuc[idx].sum(1)
            YFG = yfgc[idx].sum(1)
            with np.errstate(divide="ignore", invalid="ignore"):
                asu = np.where((FU > 0) & (N > 0), YFU / FU - Y / N, np.nan)
                asg = np.where((FG > 0) & (NG > 0), YFG / FG - YG / NG, np.nan)
                red = 1.0 - np.abs(asg) / np.abs(asu)
                imp = np.abs(asu) - np.abs(asg)
            ok = np.isfinite(red) & np.isfinite(imp)
            if int(ok.sum()) < 2:
                continue
            rlo, rhi = np.percentile(red[ok], [2.5, 97.5])
            ilo, ihi = np.percentile(imp[ok], [2.5, 97.5])
            rec[f"reduction_ci_{cl}"] = [float(rlo), float(rhi)]
            rec[f"improve_ci_{cl}"] = [float(ilo), float(ihi)]
            rec[f"p_improve_{cl}"] = float((np.sum(imp[ok] <= 0.0) + 1.0) / (int(ok.sum()) + 1.0))
        ps = [rec.get("p_improve_gid"), rec.get("p_improve_slate_date")]
        ps = [p for p in ps if p is not None]
        rec["p_value"] = float(max(ps)) if ps else None
        rec["improve_both_pos"] = bool(
            rec.get("improve_ci_gid") and rec.get("improve_ci_slate_date")
            and rec["improve_ci_gid"][0] > 0 and rec["improve_ci_slate_date"][0] > 0)
        return rec
    # post-fill markout reduction (filled rows only)
    mark = pd.to_numeric(eb[mark_col], errors="coerce").to_numpy(float)
    valid = np.isfinite(mark)
    fu_v = f_u * valid
    fg_v = f_g * valid
    if fu_v.sum() <= 0 or fg_v.sum() <= 0:
        rec["status"] = "skipped_no_markout"
        return rec
    mu = float(np.nansum(mark * fu_v) / fu_v.sum())
    mg = float(np.nansum(mark * fg_v) / fg_v.sum())
    rec.update(markout_ungated=mu, markout_gated=mg,
               abs_markout_ungated=abs(mu), abs_markout_gated=abs(mg),
               reduction=(float(1.0 - abs(mg) / abs(mu)) if abs(mu) > 1e-9 else None),
               n_mark_ungated=int(fu_v.sum()), n_mark_gated=int(fg_v.sum()))
    for cl, sd in [("gid", 0), ("slate_date", 100003)]:
        codes, C = _factorize(eb[cl])
        if C < 2:
            continue
        nuc = np.bincount(codes, weights=fu_v, minlength=C)
        ngc = np.bincount(codes, weights=fg_v, minlength=C)
        suc = np.bincount(codes, weights=np.where(valid, mark * f_u, 0.0), minlength=C)
        sgc = np.bincount(codes, weights=np.where(valid, mark * f_g, 0.0), minlength=C)
        rng = np.random.default_rng(next_seed() + sd)
        idx = rng.integers(0, C, size=(B, C))
        NU = nuc[idx].sum(1)
        NG = ngc[idx].sum(1)
        SU = suc[idx].sum(1)
        SG = sgc[idx].sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            mub = np.where(NU > 0, SU / NU, np.nan)
            mgb = np.where(NG > 0, SG / NG, np.nan)
            red = 1.0 - np.abs(mgb) / np.abs(mub)
            imp = np.abs(mub) - np.abs(mgb)
        ok = np.isfinite(red) & np.isfinite(imp)
        if int(ok.sum()) < 2:
            continue
        rlo, rhi = np.percentile(red[ok], [2.5, 97.5])
        ilo, ihi = np.percentile(imp[ok], [2.5, 97.5])
        rec[f"reduction_ci_{cl}"] = [float(rlo), float(rhi)]
        rec[f"improve_ci_{cl}"] = [float(ilo), float(ihi)]
        rec[f"p_improve_{cl}"] = float((np.sum(imp[ok] <= 0.0) + 1.0) / (int(ok.sum()) + 1.0))
    ps = [rec.get("p_improve_gid"), rec.get("p_improve_slate_date")]
    ps = [p for p in ps if p is not None]
    rec["p_value"] = float(max(ps)) if ps else None
    rec["improve_both_pos"] = bool(
        rec.get("improve_ci_gid") and rec.get("improve_ci_slate_date")
        and rec["improve_ci_gid"][0] > 0 and rec["improve_ci_slate_date"][0] > 0)
    return rec


def eval_roi_cell(df, price_col, fill_col, fee_rate, name, meta, B=B_BOOT):
    if df is None or len(df) == 0:
        return dict(cell=name, **(meta or {}), n=0, status="empty")
    L = pd.to_numeric(df[price_col], errors="coerce").to_numpy(float)
    y = df["hit"].to_numpy(float)
    if fill_col is not None:
        mask = df[fill_col].to_numpy(float) > 0
    else:
        mask = np.ones(len(df), dtype=bool)
    mask = mask & np.isfinite(L) & (L > 0) & (L < 1)
    n = int(len(df))
    nf = int(mask.sum())
    rec = dict(cell=name, **(meta or {}), n=n, n_fill=nf,
               n_dates=int(df["slate_date"].nunique()),
               n_games=int(df["gid"].astype(str).nunique()))
    if nf == 0:
        rec["status"] = "skipped_no_fill"
        return rec
    Lf = L[mask]
    yf = y[mask]
    fee = mfs.kalshi_fee_ceil(Lf, fee_rate)
    cost = Lf + fee
    pnl = yf - cost
    rec.update(mean_price=float(Lf.mean()), mean_fee=float(fee.mean()),
               hit_rate=float(yf.mean()), roi=float(pnl.sum() / cost.sum()) if cost.sum() > 0 else None,
               n_fill_dates=int(df.loc[mask, "slate_date"].nunique()),
               n_fill_games=int(df.loc[mask, "gid"].astype(str).nunique()))
    if nf < 5:
        rec["status"] = "small_n"
        return rec
    sub = df.loc[mask]
    # fee stress point estimates
    for tag, rate in [("roi_fee0", 0.0), ("roi_taker_fee", TAKER_RATE)]:
        f2 = mfs.kalshi_fee_ceil(Lf, rate)
        rec[tag] = float((yf - (Lf + f2)).sum() / (Lf + f2).sum())
    bg = boot_ratio_ci(pnl, cost, sub["gid"].astype(str).to_numpy(), B=B, seed=next_seed())
    bd = boot_ratio_ci(pnl, cost, sub["slate_date"].astype(str).to_numpy(), B=B, seed=next_seed())
    rec["ci_gid"] = [bg["lo"], bg["hi"]] if bg else [None, None]
    rec["ci_date"] = [bd["lo"], bd["hi"]] if bd else [None, None]
    p_g = bg.get("p_pos") if bg else None
    p_d = bd.get("p_pos") if bd else None
    rec["p_pos_gid"] = p_g
    rec["p_pos_date"] = p_d
    rec["p_value"] = float(max([p for p in (p_g, p_d) if p is not None])) if (p_g is not None or p_d is not None) else None
    rec["roi_ci_both_pos"] = bool(bg and bd and bg["lo"] is not None and bd["lo"] is not None
                                  and bg["lo"] > 0 and bd["lo"] > 0)
    rec["status"] = "ok"
    return rec


# ---------------------------------------------------------------------------
# Historical F1/F2 panel: real-vig consensus_main NBA props + odds_hist snapshot
# ---------------------------------------------------------------------------
def load_hist_panel():
    log("loading historical F1/F2 real-vig consensus_main NBA props + odds_hist ...")
    fs = pd.read_parquet(FS_PARLAY, columns=[
        "sport", "season", "date", "gid", "entity", "market", "side", "line",
        "ask", "fair", "hit", "price_source"])
    audit = {
        "total_rows": int(len(fs)),
        "consensus_main_total": int((fs["price_source"] == "consensus_main").sum()),
        "translated_main_fair_banned": int((fs["price_source"] == "translated_main_fair").sum()),
        "consensus_main_nba_yes": int(((fs["sport"] == "NBA")
                                      & (fs["price_source"] == "consensus_main")
                                      & (fs["side"].astype(str).str.upper() == "YES")).sum()),
    }
    n = fs[(fs["sport"] == "NBA") & (fs["price_source"] == "consensus_main")
           & (fs["side"].astype(str).str.upper() == "YES")].copy()
    audit["fair_eq_ask_rate"] = float((pd.to_numeric(n["fair"], errors="coerce")
                                      == pd.to_numeric(n["ask"], errors="coerce")).mean())
    n["gid"] = n["gid"].astype(str)
    n["nk"] = n["entity"].map(norm_name)
    n["date_et"] = n["date"].astype(str).str[:10]
    n["season_label"] = n["season"].astype(str)
    n["b1"] = pd.to_numeric(n["fair"], errors="coerce")
    n["y"] = pd.to_numeric(n["hit"], errors="coerce")
    n["line"] = pd.to_numeric(n["line"], errors="coerce")
    n = n.rename(columns={"market": "market_short"})
    mm = {"pts": "player_points", "reb": "player_rebounds",
          "ast": "player_assists", "tpm": "player_threes"}
    n["market"] = n["market_short"].map(mm)
    n = n[n["market"].notna() & n["b1"].notna() & n["y"].notna() & n["line"].notna()].copy()
    n = n[~n["date_et"].str[5:].isin(list(BAD_MD))].copy()

    base_cols = ["gid", "event_id", "season", "date_et", "player", "market", "line",
                 "nv_over", "has_move", "move", "nbooks_all", "max_span", "open_med",
                 "lead_min", "po", "pu", "over", "actual"]
    base = pd.read_parquet(FS_NBA, columns=base_cols)
    base["gid"] = base["gid"].astype(str)
    base["nk"] = base["player"].map(norm_name)
    base = base.rename(columns={"season": "season_b", "date_et": "date_et_b"})
    m = n.merge(base, on=["gid", "nk", "market", "line"], how="left", suffixes=("", "_b"))
    audit["base_join_rate"] = float(m["event_id"].notna().mean())
    m = m[m["event_id"].notna()].copy()
    m["nv_over"] = pd.to_numeric(m["nv_over"], errors="coerce")
    m["b1_consensus_diff"] = (m["b1"] - m["nv_over"]).abs()

    # odds_hist multi-season NBA prop_lines (read-only URI, never write)
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    q = """SELECT event_id, commence_time, book, market, player, line, snapshot_ts,
                  over_price, under_price
           FROM prop_lines WHERE sport='basketball_nba'
             AND market IN ('player_points','player_rebounds','player_assists','player_threes')"""
    od = pd.read_sql_query(q, con)
    con.close()
    od["ts"] = pd.to_datetime(od["snapshot_ts"], utc=True, errors="coerce")
    od["ct"] = pd.to_datetime(od["commence_time"], utc=True, errors="coerce")
    od["date_et"] = od["ct"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    od["lead_min"] = (od["ct"] - od["ts"]).dt.total_seconds() / 60.0
    od = od[(od["lead_min"] > 0) & od["line"].notna()
            & od["over_price"].notna() & od["under_price"].notna()].copy()
    op = pd.to_numeric(od["over_price"], errors="coerce").to_numpy(float)
    up = pd.to_numeric(od["under_price"], errors="coerce").to_numpy(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        io = np.where(op > 0, 100.0 / (op + 100.0), np.where(op < 0, -op / (-op + 100.0), np.nan))
        iu = np.where(up > 0, 100.0 / (up + 100.0), np.where(up < 0, -up / (-up + 100.0), np.nan))
    ok = np.isfinite(io) & np.isfinite(iu) & (io > 0) & (iu > 0)
    od = od.loc[ok].copy()
    io = io[ok]
    iu = iu[ok]
    od["fair"] = io / (io + iu)
    od["overround"] = io + iu - 1.0
    od["bal"] = (io - iu) / (io + iu)
    od["nk"] = od["player"].map(norm_name)
    audit["odds_hist_rows"] = int(len(od))
    audit["odds_hist_books"] = int(od["book"].nunique())
    audit["odds_hist_frac_over_under_sum_gt_1"] = float((io + iu > 1.0).mean()) if len(io) else None
    # per-snapshot consensus and last pre-tip velocity
    snap = od.groupby(["event_id", "nk", "market", "line", "date_et", "ts"], as_index=False).agg(
        fair=("fair", "mean"), overround=("overround", "mean"), bal=("bal", "mean"),
        nbooks=("book", "nunique"), lead=("lead_min", "min"))
    snap = snap.sort_values(["event_id", "nk", "market", "line", "ts"]).reset_index(drop=True)
    grp = snap.groupby(["event_id", "nk", "market", "line"], sort=False)
    snap["prev_fair"] = grp["fair"].shift(1)
    snap["prev_ts"] = grp["ts"].shift(1)
    snap["dt_min"] = (snap["ts"] - snap["prev_ts"]).dt.total_seconds() / 60.0
    snap["v5"] = (snap["fair"] - snap["prev_fair"]) / snap["dt_min"].clip(lower=1e-6) * 5.0
    last = snap.groupby(["event_id", "nk", "market", "line", "date_et"], as_index=False).tail(1)
    od2 = od.sort_values(["event_id", "nk", "market", "line", "book", "ts"])
    lastbook = od2.groupby(["event_id", "nk", "market", "line", "book"], as_index=False).tail(1)
    disp = lastbook.groupby(["event_id", "nk", "market", "line", "date_et"], as_index=False)["fair"].std() \
        .rename(columns={"fair": "disp"})
    g = last.merge(disp, on=["event_id", "nk", "market", "line", "date_et"], how="left")
    g = g.rename(columns={"fair": "mid_hist", "nbooks": "nbooks_hist", "bal": "bal_hist",
                          "overround": "overround_hist", "lead": "lead_hist"})
    ct = od[["event_id", "ct"]].drop_duplicates("event_id")
    m = m.merge(g, on=["event_id", "nk", "market", "line", "date_et"], how="left")
    m = m.merge(ct, on="event_id", how="left")
    audit["odds_hist_mid_coverage"] = float(m["mid_hist"].notna().mean())
    audit["odds_hist_nbooks_ge2_rate"] = float((m["nbooks_hist"].fillna(0) >= 2).mean())
    audit["odds_hist_v5_coverage"] = float(m["v5"].notna().mean())
    audit["mid_vs_b1_mean_abs_diff"] = float((m["mid_hist"] - m["b1"]).abs().mean())
    audit["historical_kalshi_mid_available"] = False
    audit["note"] = ("Historical Kalshi mid is unavailable; F1/F2 use real-vig consensus_main "
                     "B1_market_close plus odds_hist multi-book real-vig consensus mid proxy "
                     "(corr~1 with B1); translated_main_fair rows are banned/unused.")
    # ET start time and quiet-book proxy gate
    loc = m["ct"].dt.tz_convert("America/New_York")
    m["et_hour"] = loc.dt.hour
    m["et_dow"] = loc.dt.dayofweek
    holiday = m["date_et"].str[5:].isin(["12-24", "12-25", "12-26"])
    m["marqueeB"] = ((((m["et_dow"] >= 5) & (m["et_hour"] >= 11) & (m["et_hour"] <= 18))
                      | ((m["et_dow"] < 5) & (m["et_hour"] >= 19) & (m["et_hour"] <= 21))
                      | holiday)).astype(int)
    m["low_vel"] = ((~m["has_move"].astype(bool))
                    & (m["v5"].isna() | (m["v5"].abs() <= 0.01))).astype(int)
    m["tighten"] = ((pd.to_numeric(m["max_span"], errors="coerce") <= 0)
                    & (pd.to_numeric(m["nbooks_all"], errors="coerce") >= 5)).astype(int)
    m["neutral_obi"] = (m["bal_hist"].abs() <= 0.2).fillna(False).astype(int)
    m["nonmarq_B"] = (m["marqueeB"] == 0).astype(int)
    m["quiet"] = (m["low_vel"] * m["tighten"] * m["neutral_obi"] * m["nonmarq_B"]).astype(int)
    m["quiet_score"] = m[["low_vel", "tighten", "neutral_obi", "nonmarq_B"]].sum(axis=1)
    m = m[(m["b1"] > 0.01) & (m["b1"] < 0.99) & m["y"].isin([0, 1])].copy()
    audit["panel_rows"] = int(len(m))
    audit["panel_by_season"] = {str(k): int(v) for k, v in m["season_label"].value_counts().sort_index().items()}
    audit["quiet_by_season"] = {str(k): float(v) for k, v in
                                m.groupby("season_label")["quiet"].mean().items()}
    audit["component_rates"] = {c: float(m[c].mean()) for c in
                                ["low_vel", "tighten", "neutral_obi", "nonmarq_B", "quiet"]}
    return m, audit


# ---------------------------------------------------------------------------
# F3 score model: expanding-WF logistic residual over logit(Kalshi mid)
# ---------------------------------------------------------------------------
def run_f3_score(e):
    log("running F3 expanding-WF Quiet-Book score model ...")
    z = e[e["horizon"] == "T-60"].copy()
    z = z[(z["hit"].notna()) & (z["mid"] > 0.01) & (z["mid"] < 0.99)
          & (z["last_mid"] > 0.01) & (z["last_mid"] < 0.99)].copy()
    z["gid"] = z["gid"].astype(str)
    z["slate_date"] = z["slate_date"].astype(str)
    dates = sorted(z["slate_date"].unique().tolist())
    n_dates = len(dates)
    n_train_dates = max(1, n_dates - 15)
    train_dates = dates[:n_train_dates]
    test_dates = dates[n_train_dates:]
    cols = ["quiet_primary", "low_vel", "tighten", "neutral_obi", "nonmarq_B"]
    for c in cols:
        z[c] = z[c].astype(float)
    z["b1"] = z["mid"].astype(float)
    z["y"] = z["hit"].astype(float)
    z["p_model"] = np.nan
    folds = []
    for d in test_dates:
        tr = z[z["slate_date"] < d].copy()
        te_mask = z["slate_date"] == d
        te = z.loc[te_mask].copy()
        if len(tr) < 200 or len(te) == 0:
            continue
        overlap = set(tr["gid"]) & set(te["gid"])
        if overlap:
            tr = tr[~tr["gid"].isin(overlap)].copy()
        b, conv = fit_logit_residual(tr, cols, intercept=True, l2=1e-3)
        pm = predict_logit_residual(te, b, cols, intercept=True)
        z.loc[te_mask, "p_model"] = pm
        folds.append(dict(test_date=str(d), n_train=int(len(tr)), n_test=int(len(te)),
                          gid_overlap=int(len(overlap)), converged=bool(conv),
                          b=[float(v) for v in b]))
    zz = z[z["p_model"].notna() & np.isfinite(z["p_model"])].copy()
    tests = []
    for bname, blo, bhi in BANDS:
        sub = zz[(zz["ask"] >= blo) & (zz["ask"] <= bhi)].copy()
        if len(sub) < 50:
            continue
        for baseline, pcol in [("Kalshi_mid", "mid"), ("B1_market_close", "last_mid")]:
            sc = score_vs_baseline(sub["hit"].to_numpy(float), sub["p_model"].to_numpy(float),
                                   sub[pcol].to_numpy(float), sub["gid"].to_numpy(),
                                   sub["slate_date"].to_numpy())
            rec = dict(cell=f"F3_SCORE|{bname}|{baseline}", part="f3", family="f3_score",
                       band=bname, baseline=baseline, n=int(len(sub)),
                       n_dates=int(sub["slate_date"].nunique()),
                       n_games=int(sub["gid"].nunique()),
                       p_market_mean=float(sub[pcol].mean()),
                       p_model_mean=float(sub["p_model"].mean()), **sc)
            tests.append(rec)
            log(f"  {rec['cell']}: n={rec['n']} dBrier={sc['delta_brier']:+.5f} "
                f"dLL={sc['delta_logloss']:+.5f} p={sc['p_value']:.4f}")
    # primary OOS prediction frame for frozen_evaluator (ALL35-95, test dates only)
    prim = zz[(zz["ask"] >= 0.35) & (zz["ask"] <= 0.95)].copy()
    return dict(tests=tests, primary=prim, folds=folds,
                n_train_dates=n_train_dates, train_dates=train_dates,
                test_dates=test_dates)


# ---------------------------------------------------------------------------
# Historical F1/F2 expanding WF
# ---------------------------------------------------------------------------
def run_hist_wf(m):
    log("running historical F1/F2 expanding-WF Quiet-Book models ...")
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    model_specs = [("M_QUIET_FULL", ["quiet", "low_vel", "tighten", "neutral_obi", "nonmarq_B"]),
                   ("M_QUIET_ONLY", ["quiet"]),
                   ("M_RECAL_ONLY", [])]
    tests = []
    fold_meta = []
    for fname, tr_seasons, te_season in folds:
        tr = m[m["season_label"].isin(tr_seasons)].copy()
        te = m[m["season_label"] == te_season].copy()
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        fold_meta.append(dict(fold=fname, train_seasons=tr_seasons, test_season=te_season,
                              n_train=int(len(tr)), n_test=int(len(te)),
                              n_test_games=int(te["gid"].nunique()),
                              n_test_dates=int(te["date_et"].nunique()),
                              gid_overlap=int(overlap)))
        for mname, cols in model_specs:
            b, conv = fit_logit_residual(tr, cols, intercept=True, l2=1e-3)
            pm = predict_logit_residual(te, b, cols, intercept=True)
            for baseline, pcol in [("B1_market_close", "b1"), ("mid_hist_consensus", "mid_hist")]:
                p_base = te[pcol].fillna(te["b1"]).to_numpy(float)
                sc = score_vs_baseline(te["y"].to_numpy(float), pm, p_base,
                                       te["gid"].to_numpy(), te["date_et"].to_numpy())
                rec = dict(cell=f"HIST|{fname}|{mname}|{baseline}", part="hist",
                           family="hist_score", fold=fname, model=mname, baseline=baseline,
                           n=int(len(te)), n_games=int(te["gid"].nunique()),
                           n_dates=int(te["date_et"].nunique()),
                           b=[float(v) for v in b], converged=bool(conv), **sc)
                tests.append(rec)
                log(f"  {rec['cell']}: n={rec['n']} dBrier={sc['delta_brier']:+.6f} "
                    f"dLL={sc['delta_logloss']:+.6f} p={sc['p_value']:.4f}")
    return dict(tests=tests, folds=fold_meta)


# ---------------------------------------------------------------------------
# Shadow 60s fill-conditional benchmark (CoS-064 G3)
# ---------------------------------------------------------------------------
def run_shadow_benchmark(df_panel):
    log("running shadow_sim 60s fill-conditional benchmark via maker_fill_simulator ...")
    if not SHADOW_SIM.exists():
        return dict(status="missing", arms=[], shadow_cache_rows=0, shadow_dates=[])
    s = mfs.standardize_shadow_cache(str(SHADOW_SIM))
    s["gid"] = s["gid"].astype(str)
    s["slate_date"] = s["slate_date"].astype(str)
    s["fill_at_L"] = s["fill_at_L"].astype(int) if "fill_at_L" in s.columns else s["fill_bid"]
    s["fill_at_L_plus_1c"] = s["fill_at_L_plus_1c"].astype(int) if "fill_at_L_plus_1c" in s.columns else s["fill_1c_raw"]
    # join pre-entry microstructure from quote_time_log panel
    q = df_panel[["ticker", "side", "ts", "dmid", "v5", "dspread", "imb", "marqueeA", "marqueeB"]].copy()
    q["tsec"] = (q["ts"] - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds().astype("int64")
    q = q.sort_values("tsec")
    s2 = s.copy()
    s2["entry_ts"] = pd.to_numeric(s2["entry_ts"], errors="coerce").astype("int64")
    s2 = s2.sort_values("entry_ts")
    merged = pd.merge_asof(
        s2, q[["ticker", "side", "tsec", "dmid", "v5", "dspread", "imb", "marqueeA", "marqueeB"]],
        left_on="entry_ts", right_on="tsec", by=["ticker", "side"],
        direction="backward", tolerance=7200)
    merged["low_vel"] = (merged["v5"].abs() <= 0.01).fillna(False)
    merged["tighten"] = (merged["dspread"] <= 0.0).fillna(False)
    merged["neutral_obi"] = (merged["imb"].abs() <= 0.2).fillna(False)
    merged["quiet_primary"] = (merged["low_vel"] & merged["tighten"] & merged["neutral_obi"]
                               & (merged["marqueeB"] == 0))
    merged["quiet_strict_nm"] = (merged["low_vel"] & merged["tighten"] & merged["neutral_obi"]
                                 & (merged["marqueeA"] == 0))
    merged["quiet_wide_obi"] = (merged["low_vel"] & merged["tighten"]
                                & (merged["imb"].abs() <= 0.5).fillna(False)
                                & (merged["marqueeB"] == 0))
    coverage = float(merged["v5"].notna().mean()) if len(merged) else 0.0
    arms = []
    # variants: standardized L_bid/fill_bid, L_1c/fill_1c, original shadow columns
    variants = [("at_bid", "L_bid", "fill_bid"),
                ("at_bid_plus1c_passive", "L_1c", "fill_1c"),
                ("shadowcol_at_bid_plus1c", "L_1c_raw", "fill_at_L_plus_1c")]
    sbands = [("35-70", 0.35, 0.70), ("70-88", 0.70, 0.88), ("ALL15-95", 0.15, 0.95)]
    gates = [("ungated", None), ("quiet_primary", "quiet_primary"),
             ("quiet_wide_obi", "quiet_wide_obi"), ("quiet_strict_nm", "quiet_strict_nm")]
    for vname, Lcol, Fcol in variants:
        for bname, blo, bhi in sbands:
            sub = merged[(merged["ask"] >= blo) & (merged["ask"] <= bhi)].copy()
            for gname, gcol in gates:
                x = sub if gcol is None else sub[sub[gcol].fillna(False)].copy()
                if len(x) == 0:
                    continue
                st = mfs.cell_stats(x, Lcol, Fcol, B=B_BOOT, seed=next_seed(),
                                    rate=MAKER_RATE, include_date=True)
                if st is None:
                    continue
                p = st["point"]
                rec = dict(cell=f"SHADOW|{vname}|{bname}|{gname}", source="shadow_sim_60s",
                           variant=vname, band=bname, gate=gname,
                           n=int(p.get("n", 0)), n_fill=int(p.get("n_fill", 0) or 0),
                           n_dates=int(p.get("n_dates", 0) or 0),
                           n_games=int(p.get("n_games", 0) or 0),
                           fill_rate=p.get("fill_rate"), y_fill=p.get("y_fill"),
                           y_all=p.get("y_all"), adverse_vs_all=p.get("adverse_vs_all"),
                           roi_fill_ceil=p.get("roi_fill_ceil"),
                           roi_fill_fee0=p.get("roi_fill_fee0"),
                           roi_fill_ceil_07=p.get("roi_fill_ceil_07"),
                           mean_ask=p.get("mean_ask"),
                           markout_settle_mean=(float(p.get("y_fill") - p.get("close_price"))
                                                if p.get("y_fill") is not None else None))
                for cl, key in [("ci_gid", "gid"), ("ci_date", "date")]:
                    bb = st.get(cl) or {}
                    rec[f"adverse_ci_{key}"] = bb.get("adverse_vs_all")
                    rec[f"roi_ci_{key}"] = bb.get("roi_fill_ceil")
                    rec[f"fill_rate_ci_{key}"] = bb.get("fill_rate")
                    rec[f"p_roi_pos_{key}"] = bb.get("p_roi_fill_pos")
                arms.append(rec)
    log(f"  shadow rows={len(s):,} dates={s['slate_date'].nunique()} velocity_join_coverage={coverage:.3f} cells={len(arms)}")
    return dict(arms=arms, shadow_cache_rows=int(len(s)),
                shadow_dates=sorted(s["slate_date"].unique().tolist()),
                world_dates=int(s["slate_date"].nunique()),
                velocity_join_coverage=coverage,
                maker_claim_allowed=bool(s["slate_date"].nunique() >= 15),
                note=("Maker fill-conditional simulation uses FBQ-404 shadow_sim cache via "
                      "maker_fill_simulator.py; shadow cache covers 10 ET dates (<15), so "
                      "maker results are diagnostic only. Raw shadow_quotes.db absent (never opened)."))


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (primary F3 OOS predictions)
# ---------------------------------------------------------------------------
def run_frozen_eval(prim):
    log("=== frozen_evaluator + blind_recompute on primary F3 OOS panel ===")
    fsum = dict(preds_rows=0, variant="F3_T60_ALL35_95_QuietBook_resid", metrics={})
    blind = None
    try:
        if prim is None or len(prim) < 50:
            return fsum, blind
        pdf = pd.DataFrame({
            "outcome": prim["hit"].astype(int).to_numpy(),
            "p_market": pd.to_numeric(prim["ask"], errors="coerce").to_numpy(float),
            "p_model": pd.to_numeric(prim["p_model"], errors="coerce").to_numpy(float),
            "p_close": pd.to_numeric(prim["last_mid"], errors="coerce").to_numpy(float),
            "date": prim["slate_date"].astype(str).to_numpy(),
            "gid": prim["gid"].astype(str).to_numpy(),
            "split": "f3_oos",
            "fee_type": "taker",
            "fee_series": "standard",
            "ticker": prim["ticker"].astype(str).to_numpy(),
        })
        pdf = pdf[np.isfinite(pdf["p_model"]) & np.isfinite(pdf["p_market"])
                  & (pdf["p_model"] > 0) & (pdf["p_model"] < 1)
                  & (pdf["p_market"] > 0) & (pdf["p_market"] < 1)].copy()
        fsum["preds_rows"] = int(len(pdf))
        if len(pdf) < 50:
            return fsum, blind
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_T60_ALL35_95_QuietBook_resid",
               "--family", "fbq606_quiet_book_maker_gate", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                    "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keep if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-600:]
        if outj.exists():
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND), "--preds", str(tmp_csv), "--claimed", str(cpath),
                    "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:],
                      "stderr": br.stderr[-400:], "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
            blind = bj
        for pth in (tmp_csv, outj, WORK / "tmp_claimed.json"):
            try:
                pth.unlink()
            except Exception:
                pass
        for pth in WORK.glob("*preds*"):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        fsum["error"] = str(e)
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log(f"start {STUDY} seed={SEED} B={B_BOOT}")
    df, e, cov = build_f3_panel()
    if len(e) == 0:
        raise SystemExit("F3 entries empty")
    f3_dates = sorted(df["slate_date"].unique().tolist())
    log(f"F3 panel: rows={len(df):,} dates={df['slate_date'].nunique()} tickers={df['ticker'].nunique():,} "
        f"entries={len(e):,}")
    # Fill/markout coverage summary
    fill_cov = {}
    for vname, Lcol, Fcol in _LIMIT_COLS:
        f = e[Fcol].to_numpy(bool)
        mn = pd.to_numeric(e[f"mark_next_{vname}"], errors="coerce").to_numpy(float)
        mc = pd.to_numeric(e[f"mark_close_{vname}"], errors="coerce").to_numpy(float)
        fill_cov[vname] = dict(
            n=int(len(e)), n_fill=int(f.sum()), fill_rate=float(f.mean()),
            n_dates=int(e.loc[f, "slate_date"].nunique()) if f.any() else 0,
            mark_next_avail_frac=float(np.isfinite(mn[f]).mean()) if f.any() else None,
            mark_close_avail_frac=float(np.isfinite(mc[f]).mean()) if f.any() else None,
            mark_next_mean_fill=float(np.nanmean(mn[f])) if f.any() else None,
            mark_close_mean_fill=float(np.nanmean(mc[f])) if f.any() else None,
            settle_mean_fill=float(np.mean(e["hit"].to_numpy(float)[f])) if f.any() else None,
            settle_y_all=float(e["hit"].mean()),
            adverse_vs_all_fill=float(e["hit"].to_numpy(float)[f].mean() - e["hit"].mean()) if f.any() else None,
        )
    log("fill coverage: " + json.dumps(fill_cov))

    # component / gate audit
    comp_audit = {}
    for c in ["low_vel", "tighten", "neutral_obi", "nonmarq_A", "nonmarq_B",
              "quiet_primary", "quiet_wide_obi", "quiet_strict_nm", "quiet_dspread_neg"]:
        m = e[c].fillna(False).to_numpy(bool)
        comp_audit[c] = dict(rows=int(m.sum()), frac=float(m.mean()),
                             n_dates=int(e.loc[m, "slate_date"].nunique()) if m.any() else 0)
    log("component rates: " + json.dumps({k: round(v["frac"], 4) for k, v in comp_audit.items()}))

    # formal tests list
    TESTS = []

    # ---- F3 settlement adverse-selection reduction (ungated -> gated) ----
    log("F3 Quiet-Book adverse-selection reduction cells ...")
    as_cells = []
    for hz, _, _, _ in HORIZONS:
        eh = e[e["horizon"] == hz]
        for vname, Lcol, Fcol in _LIMIT_COLS:
            for bname, blo, bhi in BANDS:
                eb = eh[(eh["ask"] >= blo) & (eh["ask"] <= bhi)]
                if len(eb) == 0:
                    continue
                for gname in GATES:
                    gm = gate_mask(eb, gname)
                    rec = eval_gate_reduction(eb, Fcol, gm, mark_col=None, B=B_BOOT)
                    if rec is None:
                        continue
                    rec.update(cell=f"F3_AS|{hz}|{vname}|{bname}|{gname}", part="f3",
                               family="f3_as_reduction", horizon=hz, variant=vname,
                               band=bname, gate=gname, measure="settlement_adverse_vs_all")
                    if rec.get("p_value") is not None:
                        TESTS.append(rec)
                    as_cells.append(rec)
    log(f"  settlement AS cells={len(as_cells)} (formal p={sum(1 for c in as_cells if c.get('p_value') is not None)})")

    # ---- F3 post-fill markout reduction (mark_next & mark_close, ALL35-95) ----
    log("F3 post-fill markout reduction cells ...")
    mo_cells = []
    eb_all = e[(e["ask"] >= 0.35) & (e["ask"] <= 0.95)]
    for hz, _, _, _ in HORIZONS:
        eh = e[(e["horizon"] == hz) & (e["ask"] >= 0.35) & (e["ask"] <= 0.95)]
        for vname, Lcol, Fcol in _LIMIT_COLS:
            for gname in GATES:
                gm = gate_mask(eh, gname)
                for mark_tag in ["mark_next", "mark_close"]:
                    rec = eval_gate_reduction(eh, Fcol, gm,
                                              mark_col=f"{mark_tag}_{vname}", B=B_BOOT)
                    if rec is None:
                        continue
                    rec.update(cell=f"F3_MARKOUT|{hz}|{vname}|{mark_tag}|{gname}",
                               part="f3", family="f3_markout_reduction",
                               horizon=hz, variant=vname, band="ALL35-95", gate=gname,
                               measure=mark_tag)
                    if rec.get("p_value") is not None:
                        TESTS.append(rec)
                    mo_cells.append(rec)
    log(f"  markout cells={len(mo_cells)} (formal p={sum(1 for c in mo_cells if c.get('p_value') is not None)})")

    # ---- F3 maker ROI cells (real quote_time_log limits, maker fee ceil) ----
    log("F3 maker ROI cells ...")
    maker_cells = []
    for hz, _, _, _ in HORIZONS:
        eh = e[e["horizon"] == hz]
        for vname, Lcol, Fcol in _LIMIT_COLS:
            for bname, blo, bhi in BANDS:
                eb = eh[(eh["ask"] >= blo) & (eh["ask"] <= bhi)]
                if len(eb) == 0:
                    continue
                combos = [("ungated", None)] + [(g, g) for g in GATES]
                for gname, gcol in combos:
                    x = eb if gcol is None else eb[eb[gcol].fillna(False)]
                    rec = eval_roi_cell(x, Lcol, Fcol, MAKER_RATE,
                                        f"F3_MAKER_ROI|{hz}|{vname}|{bname}|{gname}",
                                        dict(part="f3", family="f3_maker_roi", horizon=hz,
                                             variant=vname, band=bname, gate=gname,
                                             fee="maker_ceil_0.0175"), B=B_BOOT)
                    if rec.get("status") == "ok":
                        TESTS.append(rec)
                    maker_cells.append(rec)
    log(f"  maker ROI cells={len(maker_cells)} (formal ok={sum(1 for c in maker_cells if c.get('status')=='ok')})")

    # ---- F3 taker ROI cells (real entry ask, taker fee ceil) ----
    log("F3 taker ROI cells ...")
    taker_cells = []
    for hz, _, _, _ in HORIZONS:
        eh = e[(e["horizon"] == hz) & (e["ask"] >= 0.35) & (e["ask"] <= 0.95)]
        if len(eh) == 0:
            continue
        for gname, gcol in [("ungated", None), ("quiet_primary", "quiet_primary")]:
            x = eh if gcol is None else eh[eh[gcol].fillna(False)]
            rec = eval_roi_cell(x, "ask", None, TAKER_RATE,
                                f"F3_TAKER_ROI|{hz}|ALL35-95|{gname}",
                                dict(part="f3", family="f3_taker_roi", horizon=hz,
                                     band="ALL35-95", gate=gname, fee="taker_ceil_0.07"),
                                B=B_BOOT)
            if rec.get("status") == "ok":
                TESTS.append(rec)
            taker_cells.append(rec)
    log(f"  taker ROI cells={len(taker_cells)}")

    # ---- F3 score model ----
    f3s = run_f3_score(e)
    TESTS.extend(f3s["tests"])

    # ---- Historical F1/F2 ----
    m_hist, hist_audit = load_hist_panel()
    hist_out = run_hist_wf(m_hist)
    TESTS.extend(hist_out["tests"])

    # ---- F3 Brier/logloss score already in TESTS; keep primary for frozen ----
    prim = f3s["primary"]

    # ---- Multiplicity across all formal tests ----
    log("multiplicity + gates ...")
    pvals = []
    idxs = []
    for i, t in enumerate(TESTS):
        p = t.get("p_value")
        if p is not None and np.isfinite(float(p)):
            pvals.append(float(p))
            idxs.append(i)
    qbh, qh = bh_holm(pvals) if pvals else (np.array([]), np.array([]))
    for i, q, h in zip(idxs, qbh, qh):
        TESTS[i]["q_bh"] = float(q)
        TESTS[i]["q_holm"] = float(h)
    for fam in sorted({t.get("family") for t in TESTS}):
        fidx = [i for i, t in enumerate(TESTS) if t.get("family") == fam
                and t.get("p_value") is not None and np.isfinite(float(t["p_value"]))]
        if not fidx:
            continue
        qs, hs = bh_holm([float(TESTS[i]["p_value"]) for i in fidx])
        for i, q, h in zip(fidx, qs, hs):
            TESTS[i]["q_bh_family"] = float(q)
            TESTS[i]["q_holm_family"] = float(h)

    def _cimax(ci):
        if ci is None or len(ci) < 2 or ci[0] is None or ci[1] is None:
            return None
        return float(ci[1])

    def score_pass(t):
        ci_b_g = _cimax(t.get("ci_brier_gid"))
        ci_b_d = _cimax(t.get("ci_brier_date"))
        ci_l_g = _cimax(t.get("ci_ll_gid"))
        ci_l_d = _cimax(t.get("ci_ll_date"))
        return bool(t.get("delta_brier") is not None and t["delta_brier"] < 0
                    and t.get("delta_logloss") is not None and t["delta_logloss"] < 0
                    and t.get("q_bh") is not None and t["q_bh"] <= 0.05
                    and ci_b_g is not None and ci_b_g < 0 and ci_b_d is not None and ci_b_d < 0
                    and ci_l_g is not None and ci_l_g < 0 and ci_l_d is not None and ci_l_d < 0)

    hist_tests = [t for t in TESTS if t.get("family") == "hist_score"]
    hist_pass = [t for t in hist_tests if score_pass(t)]
    hist_pass_keys = {(t.get("fold"), t.get("model"), t.get("baseline")) for t in hist_pass}
    # matched F1/F2 pass for both baselines on same model
    hist_models = sorted({t.get("model") for t in hist_tests})
    hist_both_proxy = []
    for model in hist_models:
        ok = all((fold, model, base) in hist_pass_keys
                 for fold in ("F1", "F2")
                 for base in ("B1_market_close", "mid_hist_consensus"))
        if ok:
            hist_both_proxy.append(model)
    hist_pass_strict_both_certified = False  # historical Kalshi mid unavailable

    f3_score_tests = [t for t in TESTS if t.get("family") == "f3_score"]
    f3_score_pass = [t for t in f3_score_tests if score_pass(t)]
    f3_score_pass_keys = {(t.get("band"), t.get("baseline")) for t in f3_score_pass}
    f3_score_both = []
    for bname, _, _ in BANDS:
        if all((bname, base) in f3_score_pass_keys for base in ("Kalshi_mid", "B1_market_close")):
            f3_score_both.append(bname)

    as_formal = [t for t in TESTS if t.get("family") == "f3_as_reduction"]
    as_pass = [t for t in as_formal if t.get("reduction") is not None and t["reduction"] >= 0.5
               and t.get("improve_both_pos", False) and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    mo_formal = [t for t in TESTS if t.get("family") == "f3_markout_reduction"]
    mo_pass = [t for t in mo_formal if t.get("reduction") is not None and t["reduction"] >= 0.5
               and t.get("improve_both_pos", False) and t.get("q_bh") is not None and t["q_bh"] <= 0.05]

    roi_formal = [t for t in TESTS if t.get("family") in ("f3_maker_roi", "f3_taker_roi")
                  and t.get("status") == "ok"]
    roi_pass = [t for t in roi_formal if t.get("roi") is not None and t["roi"] > 0
                and t.get("n_fill", t.get("n", 0)) >= 20
                and t.get("n_dates", 0) >= 15
                and t.get("roi_ci_both_pos", False)
                and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    maker_roi_pass = [t for t in roi_pass if t.get("family") == "f3_maker_roi"]
    taker_roi_pass = [t for t in roi_pass if t.get("family") == "f3_taker_roi"]

    EDGE = bool(len(hist_both_proxy) > 0 and hist_pass_strict_both_certified and len(roi_pass) > 0)
    DEPLOYABLE_FIX = bool(len(hist_both_proxy) > 0 and hist_pass_strict_both_certified
                          and (len(f3_score_both) > 0 or len(as_pass) > 0 or len(mo_pass) > 0))
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")

    # ---- Shadow benchmark ----
    shadow = run_shadow_benchmark(df)

    # ---- Frozen evaluator + blind recompute ----
    frozen, blind = run_frozen_eval(prim)

    # ---- Compact summaries / why missed ----
    hist_best = sorted(hist_tests, key=lambda t: (t.get("delta_brier") if t.get("delta_brier") is not None else 9))[:5]
    f3_best = sorted(f3_score_tests, key=lambda t: (t.get("delta_brier") if t.get("delta_brier") is not None else 9))[:5]
    as_best = sorted([t for t in as_formal if t.get("reduction") is not None],
                     key=lambda t: -t["reduction"])[:5]
    mo_best = sorted([t for t in mo_formal if t.get("reduction") is not None],
                     key=lambda t: -t["reduction"])[:5]
    roi_best = sorted(roi_formal, key=lambda t: (
        -((t.get("n_fill", t.get("n", 0)) >= 20) and (t.get("n_dates", 0) >= 15)),
        -(t.get("roi") or -9)))[:5]

    why = ("No matched F1&F2 OOS Quiet-Book residual model beat B1_market_close and consensus "
           "mid with BH q<=0.05 (F1 clustered p>0.05; tiny F2 gain comes from intercept "
           "recalibration not quiet features), historical Kalshi mid is unavailable, and no "
           "F3 Quiet-Book gate delivered >=50% adverse-selection reduction or positive net-of-fee "
           "maker/taker ROI with both gid and ET-date CIs >0 and BH q<=0.05. "
           "Nearest AS reductions=" + json.dumps([
               dict(cell=t["cell"], n_fill_g=t.get("n_fill_gated"),
                    reduction=t.get("reduction"), q_bh=t.get("q_bh"))
               for t in as_best]) +
           "; nearest ROI=" + json.dumps([
               dict(cell=t["cell"], n_fill=t.get("n_fill"), roi=t.get("roi"),
                    ci_gid=t.get("ci_gid"), ci_date=t.get("ci_date"), q_bh=t.get("q_bh"))
               for t in roi_best]))
    next_hyp = ("Test post-fill markout toxicity with true 1s L2 depth/OFI (shadow_quotes raw polling) "
                "and a per-sport marquee classifier; current 30-min quote_time_log cadence only "
                "supports a coarse 5m-velocity proxy and the gate's markout toxicity is unchanged "
                "(-0.7c to -1.0c) across quiet subsets.")
    limitations = [
        "quote_time_log cadence is ~30 min, so 5m mid velocity is approximated by vpm*5 from prior snapshot; no 1s/5m intraday quote tape locally.",
        "shadow_sim.parquet covers 10 ET dates (<15) and has no post-fill mid quotes; its markout is settlement-based (y - L) and is diagnostic only.",
        "Historical multi-season Kalshi mid is unavailable; F1/F2 use real-vig consensus_main NBA props and odds_hist multi-book consensus mid (near-identical to B1), so strict both-baseline Kalshi-mid certification is not possible in F1/F2.",
        "Historical order-book depth/OBI is unavailable; balanced odds / no line movement are structural proxies.",
        "Post-fill markout mid(t_fill+delta)-L is observed for fills with a later pregame snapshot (~53-57% of fills); fills at the last snapshot use settlement markout only.",
        "NFL/NHL/NCAAB historical F1/F2 real-vig consensus_main closing main-line props are unavailable; F1/F2 uses NBA only (per real-vig requirement).",
    ]
    result = dict(
        study=STUDY, title="FBQ-606 Execution Breakthrough: Post-Fill Markout Toxicity Classifier ('Quiet-Book' Gate) for Passive Kalshi Maker Quotes",
        generated_at=datetime.now().isoformat(timespec="seconds"),
        seed=SEED, B_boot=B_BOOT, verdict=verdict,
        gates=dict(
            EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX, verdict=verdict,
            f3_coverage_gate=bool(cov.get("f3_coverage_gate", False)),
            hist_pass_F1=bool(any(t.get("fold") == "F1" for t in hist_pass)),
            hist_pass_F2=bool(any(t.get("fold") == "F2" for t in hist_pass)),
            hist_pass_tests=[t["cell"] for t in hist_pass],
            hist_pass_both_proxy=hist_both_proxy,
            hist_pass_strict_both_certified=hist_pass_strict_both_certified,
            historical_kalshi_mid_available=False,
            f3_score_pass_tests=[t["cell"] for t in f3_score_pass],
            f3_score_both_baselines_bands=f3_score_both,
            f3_as_reduction_pass_tests=[t["cell"] for t in as_pass],
            f3_markout_reduction_pass_tests=[t["cell"] for t in mo_pass],
            roi_pass_tests=[t["cell"] for t in roi_pass],
            maker_roi_pass_tests=[t["cell"] for t in maker_roi_pass],
            taker_roi_pass_tests=[t["cell"] for t in taker_roi_pass],
            shadow_dates=int(shadow.get("world_dates", 0)),
            shadow_maker_claim_allowed=bool(shadow.get("maker_claim_allowed", False)),
        ),
        guardrails=dict(
            G1_no_synthetic_ask="F3 real Kalshi bids/asks; F1/F2 real-vig consensus_main (translated_main_fair rows banned/unused)",
            G2_ET_slate_date_full_F3="slate_date from game_start_utc -> America/New_York; >=15 ET dates; >=23k tickers; Nov 28-29 excluded; DNP excluded via ET box joins",
            G3_maker_adverse_selection_sim="maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c); raw shadow_quotes.db absent/not opened",
            fees="exact Kalshi ceil fee: taker 0.07, maker 0.0175",
            readonly_sqlite="data/odds_hist.db opened URI mode=ro only; no DB writes; master.db/pm.db/snapshots.db untouched",
        ),
        data_coverage=dict(F3=cov, fill_markout=fill_cov, components=comp_audit,
                           hist=hist_audit, shadow=dict(rows=shadow.get("shadow_cache_rows"),
                                                        dates=shadow.get("shadow_dates"),
                                                        velocity_join_coverage=shadow.get("velocity_join_coverage"))),
        gate_definitions=dict(
            quiet_primary="(|v5|<=0.01) & (dspread<=0) & (|imb|<=0.2) & (marqueeB==0)",
            quiet_wide_obi="(|v5|<=0.01) & (dspread<=0) & (|imb|<=0.5) & (marqueeB==0)",
            quiet_strict_nm="(|v5|<=0.01) & (dspread<=0) & (|imb|<=0.2) & (marqueeA==0)",
            marqueeA="weekend any hour OR weekday ET>=18 OR Dec 24-26 holiday",
            marqueeB="weekend ET 11-18 OR weekday ET 19-21 OR Dec 24-26 holiday",
            v5="(mid - prev_mid)/dt_min * 5 (5-minute mid velocity proxy)",
            dspread="spread - prev_spread (<=0 = tightening/non-widening)",
            imb="side-signed (yes_bid_size - yes_ask_size)/(sum sizes)",
        ),
        f3_fill_markout=fill_cov,
        f3_as_reduction=as_cells,
        f3_markout_reduction=mo_cells,
        f3_maker_roi=maker_cells,
        f3_taker_roi=taker_cells,
        f3_score=dict(tests=f3_score_tests, folds=f3s["folds"],
                      train_dates=f3s["train_dates"], test_dates=f3s["test_dates"]),
        hist=dict(tests=hist_tests, folds=hist_out["folds"], realvig_audit=hist_audit),
        shadow_benchmark=shadow,
        tests_summary=dict(n_tests=len(TESTS), n_with_p=len(idxs),
                           n_bh_0_05=int(sum(1 for q in qbh if q <= 0.05)),
                           n_holm_0_05=int(sum(1 for q in qh if q <= 0.05)),
                           by_family={fam: int(sum(1 for t in TESTS if t.get("family") == fam))
                                      for fam in sorted({str(t.get("family")) for t in TESTS})}),
        tests=TESTS,
        why_it_missed=why, next_hypothesis=next_hyp, limitations=limitations,
        frozen_evaluator=frozen, blind_recompute=blind,
        best_cells=dict(hist=hist_best, f3_score=f3_best, as_reduction=as_best,
                        markout_reduction=mo_best, roi=roi_best),
        artifacts=dict(script=str(HERE / f"{STEM}.py"), json=str(OUT_JSON), md=str(OUT_MD)),
        runtime_sec=float(time.time() - T0),
    )
    save_outputs(result)
    return result


# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------
def _f(v, nd=4):
    if v is None:
        return "n/a"
    try:
        return f"{float(v):.{nd}f}"
    except Exception:
        return str(v)


def _pct(v, nd=2):
    if v is None:
        return "n/a"
    return f"{100.0 * float(v):+.{nd}f}%"


def write_report(r):
    g = r["gates"]
    cov = r["data_coverage"]["F3"]
    fm = r["f3_fill_markout"]
    def esc(x):
        return str(x).replace("|", "\\|")
    roi20 = sorted([x for x in (r["f3_maker_roi"] + r["f3_taker_roi"])
                    if x.get("status") == "ok" and x.get("n_fill", 0) >= 20],
                   key=lambda t: -(t.get("roi") or -9))
    L = []
    L.append("# FBQ-606 — Post-Fill Markout Toxicity Classifier ('Quiet-Book' Gate) for Passive Kalshi Maker Quotes")
    L.append("")
    L.append(f"**Verdict: {r['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}). "
             f"Generated {r['generated_at']}.")
    L.append("")
    L.append("Research only. Read-only quote_time_log/results.jsonl/parquet inputs, "
             "`data/odds_hist.db` URI `?mode=ro` only, `maker_fill_simulator.py` on the frozen "
             "`fbq404_work/shadow_sim.parquet` cache. Zero live wiring, zero DB writes, zero secrets, "
             "zero bets, no git commit/push. All new files under `research/freebuff_runs/`.")
    L.append("")
    L.append("## 1. Bottom line")
    L.append("")
    L.append(f"- **F3 coverage gate:** `{g['f3_coverage_gate']}` — {cov['n_dates']} settled ET dates "
             f"({cov['date_min']}..{cov['date_max']}), {cov['n_tickers']:,} settled tickers, "
             f"{cov['rows']:,} filtered real-Kalshi ticker-side quote rows, {cov['n_games']:,} games; "
             f"Nov 28-29 excluded={cov['nov2829_excluded']}; DNP dropped={cov['dnp_dropped']:,}; "
             f"translated_main_fair used=0; spread<={SPREAD_MAX}.")
    L.append(f"- **Post-fill markout coverage:** bid fills={fm['bid']['n_fill']:,} "
             f"(rate {_f(fm['bid']['fill_rate'])}) with later-snapshot markout avail "
             f"{_f(fm['bid']['mark_next_avail_frac'],3)}; bid1c fills={fm['bid1c_passive']['n_fill']:,} "
             f"(rate {_f(fm['bid1c_passive']['fill_rate'])}) avail "
             f"{_f(fm['bid1c_passive']['mark_next_avail_frac'],3)}. "
             f"Mean post-fill markout bid={_f(fm['bid']['mark_next_mean_fill'])} next / "
             f"{_f(fm['bid']['mark_close_mean_fill'])} close; bid1c={_f(fm['bid1c_passive']['mark_next_mean_fill'])} / "
             f"{_f(fm['bid1c_passive']['mark_close_mean_fill'])}.")
    L.append(f"- **Quiet-Book adverse-selection reduction:** formal cells={len(r['f3_as_reduction'])}, "
             f"passing >=50% reduction + both CIs>0 + BH q<=0.05={len(g['f3_as_reduction_pass_tests'])}; "
             f"markout-reduction cells={len(r['f3_markout_reduction'])}, "
             f"passing={len(g['f3_markout_reduction_pass_tests'])}.")
    L.append(f"- **Net-of-fee ROI:** taker formal cells={sum(1 for x in r['f3_taker_roi'] if x.get('status')=='ok')} "
             f"(passing={len(g['taker_roi_pass_tests'])}); maker formal cells="
             f"{sum(1 for x in r['f3_maker_roi'] if x.get('status')=='ok')} "
             f"(passing={len(g['maker_roi_pass_tests'])}). Best ROI (n_fill>=20)="
             + (f"{roi20[0]['cell']} {_pct(roi20[0].get('roi'))} n_fill={roi20[0].get('n_fill')} "
                f"dates={roi20[0].get('n_fill_dates')} ci_gid={roi20[0].get('ci_gid')} "
                f"q_bh={_f(roi20[0].get('q_bh'),4)}" if roi20 else "n/a") + ".")
    L.append(f"- **F1/F2 OOS vs B1 + real-vig consensus mid:** matched both-baseline models passing BH q<=0.05 "
             f"and clustered CIs={g['hist_pass_both_proxy']} (strict Kalshi-mid certification=False: "
             f"historical Kalshi mid unavailable). Best hist closest: "
             + ", ".join(f"{t['cell']} dBrier={_f(t.get('delta_brier'),6)} p={_f(t.get('p_value'),4)}"
                         for t in r['best_cells']['hist'][:3]) + ".")
    L.append(f"- **Shadow 60s cache:** rows={r['shadow_benchmark'].get('shadow_cache_rows')}, "
             f"ET dates={r['shadow_benchmark'].get('world_dates')} (<15 diagnostic only), "
             f"velocity join coverage={_f(r['shadow_benchmark'].get('velocity_join_coverage'),3)}.")
    L.append(f"- **Multiplicity:** formal tests={r['tests_summary']['n_tests']} "
             f"(with p={r['tests_summary']['n_with_p']}), BH<=0.05={r['tests_summary']['n_bh_0_05']}, "
             f"Holm<=0.05={r['tests_summary']['n_holm_0_05']}.")
    L.append("")
    L.append("## 2. Guardrails and data audits")
    L.append("")
    for k, v in r["guardrails"].items():
        L.append(f"- **{k}:** {v}")
    ha = r["data_coverage"]["hist"]
    L.append(f"- **Historical real-vig audit:** panel rows={ha['panel_rows']:,} "
             f"(by season {ha['panel_by_season']}); consensus_main NBA YES={ha['consensus_main_nba_yes']:,}; "
             f"banned translated_main_fair rows={ha['translated_main_fair_banned']:,} used=0; "
             f"fair==ask rate={ha['fair_eq_ask_rate']}; odds_hist rows={ha['odds_hist_rows']:,}, "
             f"mid coverage={_f(ha['odds_hist_mid_coverage'],3)}, books>=2={_f(ha['odds_hist_nbooks_ge2_rate'],3)}, "
             f"mid-vs-B1 mean abs diff={_f(ha['mid_vs_b1_mean_abs_diff'],5)}; "
             f"historical Kalshi mid available=False.")
    L.append(f"- **Quiet-Book component/rate audit (F3):** "
             + json.dumps({k: round(v['frac'], 4) for k, v in r["data_coverage"]["components"].items()}) + ".")
    L.append("")
    L.append("## 3. Post-fill markout standardization (`mid(t_fill+delta) - L`)")
    L.append("")
    L.append("F3 real Kalshi quotes are ~30-min snapshots. A passive limit L fills at the first strictly "
             "later pre-tip snapshot with ask<=L; `mark_next` is mid at the next snapshot after fill, "
             "`mark_close` is the last pregame mid after fill, and settlement markout is `hit-L`. "
             "Fills at the last pregame snapshot have no later quote (settlement only).")
    L.append("")
    L.append("| Variant | n | fills | fill rate | next avail | close avail | mark_next mean | mark_close mean | E[y|fill] | E[y|all] | adverse |")
    L.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for vname, rec in fm.items():
        L.append(f"| {vname} | {rec['n']} | {rec['n_fill']} | {_f(rec['fill_rate'])} | "
                 f"{_f(rec['mark_next_avail_frac'],3)} | {_f(rec['mark_close_avail_frac'],3)} | "
                 f"{_f(rec['mark_next_mean_fill'])} | {_f(rec['mark_close_mean_fill'])} | "
                 f"{_f(rec['settle_mean_fill'],3)} | {_f(rec['settle_y_all'],3)} | "
                 f"{_pct(rec['adverse_vs_all_fill'])} |")
    L.append("")
    L.append("## 4. Quiet-Book gate adverse-selection reduction (F3)")
    L.append("")
    L.append("Gate definitions: " + json.dumps(r["gate_definitions"]))
    L.append("")
    L.append("### 4.1 Top settlement adverse-selection reductions")
    L.append("")
    L.append("| Cell | n | n_fill_u | n_fill_g | dates_g | AS ungated | AS gated | reduction | CI gid | CI date | p | q BH |")
    L.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for t in r["best_cells"]["as_reduction"]:
        L.append(f"| {esc(t['cell'])} | {t['n']} | {t.get('n_fill_ungated')} | {t.get('n_fill_gated')} | "
                 f"{t.get('n_dates_gated')} | {_pct(t.get('as_ungated'))} | {_pct(t.get('as_gated'))} | "
                 f"{_f(t.get('reduction'),3)} | {t.get('reduction_ci_gid')} | {t.get('reduction_ci_slate_date')} | "
                 f"{_f(t.get('p_value'),4)} | {_f(t.get('q_bh'),4)} |")
    L.append("")
    L.append("### 4.2 Top post-fill markout reductions (ALL35-95)")
    L.append("")
    L.append("| Cell | n_fill_u | n_fill_g | markout_u | markout_g | reduction | CI gid | CI date | p | q BH |")
    L.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for t in r["best_cells"]["markout_reduction"]:
        L.append(f"| {esc(t['cell'])} | {t.get('n_mark_ungated')} | {t.get('n_mark_gated')} | "
                 f"{_f(t.get('markout_ungated'),5)} | {_f(t.get('markout_gated'),5)} | "
                 f"{_f(t.get('reduction'),3)} | {t.get('reduction_ci_gid')} | "
                 f"{t.get('reduction_ci_slate_date')} | {_f(t.get('p_value'),4)} | {_f(t.get('q_bh'),4)} |")
    L.append("")
    L.append("## 5. Net-of-fee maker / taker ROI (F3 real Kalshi quotes, ceil fees)")
    L.append("")
    L.append("| Cell | n | n_fill | dates | ROI | CI gid | CI date | q BH |")
    L.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for t in r["best_cells"]["roi"]:
        L.append(f"| {esc(t['cell'])} | {t['n']} | {t.get('n_fill')} | {t.get('n_fill_dates', t.get('n_dates'))} | "
                 f"{_pct(t.get('roi'))} | {t.get('ci_gid')} | {t.get('ci_date')} | {_f(t.get('q_bh'),4)} |")
    L.append("")
    L.append("## 6. F3 OOS Brier/log-loss vs Kalshi mid and B1 close")
    L.append("")
    L.append("| Cell | n | n_dates | dBrier | dLogLoss | p | q BH |")
    L.append("| --- | --- | --- | --- | --- | --- | --- |")
    for t in r["f3_score"]["tests"]:
        L.append(f"| {esc(t['cell'])} | {t['n']} | {t.get('n_dates')} | {_f(t.get('delta_brier'),6)} | "
                 f"{_f(t.get('delta_logloss'),6)} | {_f(t.get('p_value'),4)} | {_f(t.get('q_bh'),4)} |")
    L.append("")
    L.append("## 7. Historical F1/F2 expanding-WF OOS (real-vig consensus_main NBA props)")
    L.append("")
    L.append("| Cell | n | train->test | dBrier | dLogLoss | p | q BH |")
    L.append("| --- | --- | --- | --- | --- | --- | --- |")
    for t in r["hist"]["tests"]:
        L.append(f"| {esc(t['cell'])} | {t['n']} | {t.get('n_games')} games | {_f(t.get('delta_brier'),6)} | "
                 f"{_f(t.get('delta_logloss'),6)} | {_f(t.get('p_value'),4)} | {_f(t.get('q_bh'),4)} |")
    L.append("")
    L.append("Mechanism: the small F2 gain is essentially the intercept recalibration "
             "(M_RECAL_ONLY); quiet-book features alone add ~0. F1 is not significant (p>0.05).")
    L.append("")
    L.append("## 8. Shadow 60s fill-conditional benchmark (CoS-064 G3, diagnostic)")
    L.append("")
    L.append(f"Shadow cache rows={r['shadow_benchmark'].get('shadow_cache_rows')}, ET dates="
             f"{r['shadow_benchmark'].get('shadow_dates')} (<15 diagnostic only). "
             f"Cell count={len(r['shadow_benchmark'].get('arms', []))}.")
    L.append("")
    L.append("| Cell | n | n_fill | fill rate | adverse | ROI fill ceil | roi fee0 |")
    L.append("| --- | --- | --- | --- | --- | --- | --- |")
    for t in r["shadow_benchmark"].get("arms", [])[:12]:
        L.append(f"| {esc(t['cell'])} | {t['n']} | {t['n_fill']} | {_f(t.get('fill_rate'))} | "
                 f"{_pct(t.get('adverse_vs_all'))} | {_pct(t.get('roi_fill_ceil'))} | "
                 f"{_pct(t.get('roi_fill_fee0'))} |")
    L.append("")
    L.append("## 9. Frozen evaluator / blind recompute")
    L.append("")
    L.append(f"- frozen_evaluator preds_rows={r['frozen_evaluator'].get('preds_rows')}; "
             f"metrics={json.dumps(r['frozen_evaluator'].get('metrics', {}))}")
    L.append(f"- blind_recompute={json.dumps(r['blind_recompute'])}")
    L.append("")
    L.append("## 10. Why it missed / limitations")
    L.append("")
    L.append(f"- **Why:** {r['why_it_missed']}")
    L.append(f"- **Next hypothesis:** {r['next_hypothesis']}")
    for x in r["limitations"]:
        L.append(f"- {x}")
    L.append("")
    L.append("## 11. Artifacts")
    L.append("")
    L.append(f"- Script: `{Path(r['artifacts']['script']).name}`")
    L.append(f"- Metrics JSON: `{Path(r['artifacts']['json']).name}`")
    L.append(f"- Report: `{Path(r['artifacts']['md']).name}`")
    L.append(f"- Runtime: {_f(r['runtime_sec'], 1)} s. Temp prediction files deleted; "
             "shared input parquets untouched.")
    L.append("")
    text = "\n".join(L)
    if OUT_MD.exists():
        rr = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                             str(OUT_MD.relative_to(ROOT))], capture_output=True, text=True)
        if rr.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {OUT_MD.name} is git-tracked; aborting")
    OUT_MD.write_text(text, encoding="utf-8")


def append_master(r):
    g = r["gates"]
    marker = "## FBQ-606 verified summary"
    try:
        existing = MASTER.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        existing = ""
    if marker in existing:
        log("MASTER_FINDINGS already has FBQ-606 summary; not appending duplicate")
        return
    cov = r["data_coverage"]["F3"]
    fm = r["f3_fill_markout"]
    ha = r["data_coverage"]["hist"]
    fz = r.get("frozen_evaluator", {})
    lines = [
        f"{marker} (2026-12-25)",
        (f"1. **Verdict: {r['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); "
         f"Quiet-Book post-fill markout maker gate tested on F3 Dec-2026 real Kalshi quotes + "
         f"F1/F2 real-vig consensus_main NBA props; formal tests={r['tests_summary']['n_tests']}, "
         f"BH<=0.05={r['tests_summary']['n_bh_0_05']}, Holm<=0.05={r['tests_summary']['n_holm_0_05']}, B={r['B_boot']} gid/ET-date clustered."),
        (f"2. **Post-fill markout / F3 coverage:** ET dates={cov['n_dates']} ({cov['date_min']}..{cov['date_max']}), "
         f"tickers={cov['n_tickers']:,}, quote rows={cov['rows']:,}, games={cov['n_games']}, coverage gate={g['f3_coverage_gate']}; "
         f"bid fills={fm['bid']['n_fill']:,} (adverse vs all={_pct(fm['bid']['adverse_vs_all_fill'])}, mark_next={_f(fm['bid']['mark_next_mean_fill'])}, mark_close={_f(fm['bid']['mark_close_mean_fill'])}); "
         f"bid1c fills={fm['bid1c_passive']['n_fill']:,} (adverse={_pct(fm['bid1c_passive']['adverse_vs_all_fill'])}, mark_next={_f(fm['bid1c_passive']['mark_next_mean_fill'])}, mark_close={_f(fm['bid1c_passive']['mark_close_mean_fill'])})."),
        (f"3. **Gate AS reduction / ROI:** formal AS-reduction cells={len(r['f3_as_reduction'])} pass={len(g['f3_as_reduction_pass_tests'])}, "
         f"markout-reduction cells={len(r['f3_markout_reduction'])} pass={len(g['f3_markout_reduction_pass_tests'])}, "
         f"taker ROI pass={len(g['taker_roi_pass_tests'])}, maker ROI pass={len(g['maker_roi_pass_tests'])}; "
         f"shadow_sim rows={r['shadow_benchmark'].get('shadow_cache_rows')} dates={r['shadow_benchmark'].get('world_dates')} (<15 diagnostic); "
         f"historical Kalshi mid available=False; hist pass tests={len(g['hist_pass_tests'])}, matched both-baseline proxy={g['hist_pass_both_proxy']}."),
        (f"4. **F1/F2 OOS vs B1/consensus mid:** hist rows={ha['panel_rows']:,} (consensus_main NBA YES={ha['consensus_main_nba_yes']:,}, "
         f"banned translated_main_fair used=0, odds_hist mid coverage={_f(ha['odds_hist_mid_coverage'],3)}); "
         f"best cells=" + ", ".join(f"{t['cell']}&dBrier={_f(t.get('delta_brier'),6)}&p={_f(t.get('p_value'),4)}" for t in r['best_cells']['hist'][:3]) +
         f"; strict both-baseline Kalshi-mid certification=False (no historical Kalshi mid)."),
        (f"5. **Guardrails/artifacts:** ET slate_date joins, Nov 28-29 excluded, DNP excluded, zero translated_main_fair/synthetic-ask rows, "
         f"odds_hist read-only URI ?mode=ro, maker sim via maker_fill_simulator.py on shadow_sim.parquet; "
         f"frozen_evaluator n={fz.get('preds_rows')} metrics={json.dumps(fz.get('metrics', {}))}; blind_recompute={json.dumps(r.get('blind_recompute'))}; "
         f"temp preds deleted; script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`; no live/API/bets/DB writes/secrets/git push."),
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")


def save_outputs(r):
    r = clean(r)
    write_json_guarded(r, OUT_JSON)
    write_report(r)
    append_master(r)
    # Disk hygiene: delete any temp prediction dumps; keep only compact outputs/scripts
    for p in WORK.glob("*"):
        try:
            p.unlink()
        except Exception:
            pass
    try:
        WORK.rmdir()
    except Exception:
        pass
    log(f"outputs saved: {OUT_JSON.name}, {OUT_MD.name}; MASTER appended; verdict={r['verdict']}")


if __name__ == "__main__":
    main()
